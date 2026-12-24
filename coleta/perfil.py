"""Coletor do perfil de cada município, de cada estado e do país: quem mora, como vive, de que vive e de onde vem o dinheiro da prefeitura.

Serviços (documentação lida e serviços testados em 24/12/2026):
  servicodados.ibge.gov.br/api/v3/agregados/<tabela>/periodos/-1/variaveis/<v>?localidades=N1[all]|N3[all]|N6[all]
      Censo 2022: idade mediana, envelhecimento e razão de sexo (9515), população por sexo e idade (9514), alfabetização (9543), situação
      urbana (9923), esgoto (6805), água (6803), lixo (6892), internet (9936), renda por pessoa (10295), ensino superior (10061) e
      crescimento desde 2010 (4709); PIB por setor (5938)
  servicodados.ibge.gov.br/api/v1/pesquisas/-/indicadores/<ids>/resultados/<localidades>
      Ideb (Inep), mortalidade infantil (Ministério da Saúde), receitas da prefeitura (Siconfi, Tesouro Nacional), PIB por habitante dos
      municípios (a pesquisa não traz o dos estados), gentílico e IDHM do Atlas do Desenvolvimento Humano (PNUD, Ipea e Fundação João
      Pinheiro): municípios em 1991, 2000 e 2010 (pesquisa 10111) e estados até 2021 (pesquisa 37)
  www.ipeadata.gov.br/api/odata4/ValoresSerie(SERCODIGO='<série>')
      do mesmo Atlas, o que o IBGE não traz: a escola, o tempo de vida e a renda que formam o IDHM de cada município, e a série dos estados e
      do Brasil revista em 2026, até 2024. Nos municípios, o IDHM das duas fontes é igual nas 5.564 cidades que o Ipea tem (24/12/2026)

Grava perfil.parquet, uma linha por número (loc, chave, ano, valor), com loc = código do IBGE do município (7 dígitos), do estado (2) ou "BR", e
gentilico.json. O que a fonte não informa ("..." e "X") não vira linha.

As tabelas do IBGE são pedidas uma de cada vez: com três ao mesmo tempo a proteção do serviço devolveu 403 (24/12/2026). O serviço das
pesquisas recusa mais de umas centenas de localidades por pedido e responde uma página de erro com o código 200, por isso o lote é de 180.

O Ipeadata nem sempre responde às máquinas do GitHub, que publicam o site: em 24/12/2026, 16 tentativas em quatro horários ficaram sem conexão
e a das 15h14 leu tudo. Por isso é lido por último, com pouco tempo por tentativa: sem ele, valem o que ele já tinha dado antes e o IDHM do IBGE.

Quase tudo aqui muda uma vez por ano ou menos: o dado anterior vale por 30 dias (`DIAS_VALIDADE`). O que falta do Ipeadata é pedido de novo a
cada rodada completa.
"""
import json
import os

import duckdb

from .arquivos import copiar_anterior, dias_desde, resumo_anterior
from .http import FalhaDeColeta, em_paralelo, json_de, json_do_ibge, resta_do_prazo

IBGE = "https://servicodados.ibge.gov.br/api"
IPEA = "https://www.ipeadata.gov.br/api/odata4/ValoresSerie(SERCODIGO='{}')?$select=SERCODIGO,VALDATA,VALVALOR,NIVNOME,TERCODIGO"
DIAS_VALIDADE = 30
FORMATO = 2   # some 1 ao mudar o que a coleta guarda: o dado anterior deixa de valer, mesmo dentro do prazo
LOTE = 180
FAIXAS = [93070, 93084, 93085, 93086, 93087, 93088, 93089, 93090, 93091, 93092, 93093, 93094, 93095, 93096, 93097, 93098, 49108, 49109, 60040, 60041, 6653]
# (tabela, {variável: chave} ou {(variável, categoria): chave}, classificação pedida)
TABELAS = [
    (9515, {10613: "idade", 10612: "envelhecimento", 8845: "razao_sexo"}, ""),
    (4709, {10605: "cresc"}, ""),
    (9543, {2513: "alfab"}, "2[6794]|86[95251]|287[100362]"),
    (9923, {1000093: "urb"}, "1[1]"),
    (6805, {(1000381, "46290"): "esg_rede", (1000381, "72112"): "esg_fossa", (1000381, "72113"): "esg_rud"}, "11558[46290,72112,72113]"),
    (6803, {1000381: "agua"}, "1821[72144]"),
    (6892, {1000381: "lixo"}, "67[2520]"),
    (9936, {1000381: "internet"}, "2072[77585]|63[95826]|125[2932]"),
    (10295, {13431: "renda", 13534: "renda_med"}, "2[6794]|86[95251]|58[95253]"),
    (10061, {1002667: "superior"}, "1568[99713]|58[95253]|2[6794]|86[95251]"),
]
SETORES = {513: "pib_agro", 517: "pib_ind", 6575: "pib_serv", 525: "pib_adm", 543: "pib_imp"}       # tabela 5938, em mil reais
# indicadores das pesquisas do IBGE Cidades: rede municipal (cidade e Brasil) e rede pública (estado e Brasil) no Ideb do ensino fundamental
PESQUISAS = {78187: "ideb_ai_pub", 78188: "ideb_ai", 78192: "ideb_af_pub", 78193: "ideb_af", 78199: "ideb_em", 30279: "mort", 78159: "nasc", 78160: "obit",
             28144: "rec", 165603: "rec_imp", 165612: "rec_transf", 60048: "dep", 47001: "pib_pc", 329756: "idhm", 30255: "idhm"}
GENTILICO = 60409
IDHM = {"ADH_IDHM_E": "idhm_e", "ADH_IDHM_L": "idhm_l", "ADH_IDHM_R": "idhm_r"}                                  # municípios
IDHM_UF = {"IDHM": "idhm", "IDHMED": "idhm_e", "IDHMLO": "idhm_l", "IDHMRE": "idhm_r"}                           # estados e Brasil, ano a ano


def _numero(bruto, traco=0.0):
    """"-" é zero nas tabelas do Censo e "sem nota" no Ideb; "...", ".." e "X" são dado que não existe ou é sigiloso."""
    try:
        return float(bruto)
    except (TypeError, ValueError):
        return traco if bruto == "-" else None


def _loc(codigo):
    return "BR" if codigo == "1" else codigo


def _tabela(tabela, variaveis, classificacao="", periodo=-1, locais="N1[all]|N3[all]|N6[all]"):
    """[(variável, categorias pedidas, localidade, ano, valor)] do período (-1 é o mais recente)."""
    q = f"&classificacao={classificacao}" if classificacao else ""
    url = f"{IBGE}/v3/agregados/{tabela}/periodos/{periodo}/variaveis/{'|'.join(map(str, variaveis))}?localidades={locais}{q}"
    for var in json_do_ibge(url.replace("|", "%7C").replace("[", "%5B").replace("]", "%5D"), tempo=180):
        for r in var["resultados"]:
            cat = tuple(next(iter(c["categoria"])) for c in r["classificacoes"])
            for s in r["series"]:
                for ano, bruto in s["serie"].items():
                    yield int(var["id"]), cat, _loc(s["localidade"]["id"]), int(ano), _numero(bruto)


def _censo_e_pib(linhas):
    """As tabelas do Censo 2022 e a divisão do PIB por setor."""
    for tabela, chaves, classe in TABELAS:
        n = len(linhas)
        for var, cat, loc, ano, v in _tabela(tabela, sorted({k[0] if isinstance(k, tuple) else k for k in chaves}), classe):
            chave = chaves.get(var) or chaves[(var, cat[0])]
            if v is not None:
                linhas.append((loc, chave, ano, v))
        if len(linhas) - n < 5000:
            raise FalhaDeColeta(f"tabela {tabela} do IBGE: só {len(linhas) - n} números")
    # o PIB total sai antes da divisão por setor (em 24/12/2026, total até 2023 e setores até 2021): vale o último ano que tem os setores
    ano = next(a for _, _, _, a, _ in _tabela(5938, [513], locais="N1[all]"))
    while not any(v for *_, v in _tabela(5938, [513], periodo=ano, locais="N1[all]")):
        ano -= 1
        if ano < 2015:
            raise FalhaDeColeta("tabela 5938 do IBGE sem o PIB por setor")
    linhas += [(loc, SETORES[var], ano, v * 1000) for var, _, loc, ano, v in _tabela(5938, list(SETORES), periodo=ano) if v is not None]
    # população por sexo e idade, em três pedidos de sete faixas: o serviço recusa mais de 100 mil valores de uma vez
    for k in range(0, len(FAIXAS), 7):
        parte = FAIXAS[k:k + 7]
        for _, cat, loc, ano, v in _tabela(9514, [93], f"2[4,5]|287[{','.join(map(str, parte))}]|286[113635]"):
            if v is not None:
                linhas.append((loc, f"{'h' if cat[0] == '4' else 'm'}{FAIXAS.index(int(cat[1])):02d}", ano, v))


def _pesquisas(linhas, municipios):
    """Ideb, mortalidade infantil, receitas, IDHM e gentílico, em lotes de localidades. Devolve {ibge: gentílico}."""
    sete = {i[:6]: i for i in municipios} | {"0": "BR"} | {i[:2]: i[:2] for i in municipios}
    locais = sorted(sete)
    ids = "%7C".join(map(str, [*PESQUISAS, GENTILICO]))
    lotes = [locais[k:k + LOTE] for k in range(0, len(locais), LOTE)]
    gent = {}

    def um(lote):
        d = json_do_ibge(f"{IBGE}/v1/pesquisas/-/indicadores/{ids}/resultados/{'%7C'.join(lote)}", tempo=180)
        if not isinstance(d, list) or not d:
            raise FalhaDeColeta(f"pesquisas do IBGE: resposta vazia para {lote[0]} a {lote[-1]}")
        return d
    for lote, d in em_paralelo(um, lotes, trabalhadores=2):
        if isinstance(d, Exception):
            raise FalhaDeColeta(f"pesquisas do IBGE, localidades {lote[0]} a {lote[-1]}: {d}")
        for ind in d:
            for r in ind["res"]:
                loc = sete.get(r["localidade"])
                if not loc:
                    continue
                if ind["id"] == GENTILICO:
                    t = next((v for _, v in sorted(r["res"].items(), reverse=True) if v and v not in ("-", "...")), None)
                    if t and len(loc) == 7:
                        gent[loc] = t.strip()
                    continue
                chave = PESQUISAS[ind["id"]]
                for ano, bruto in r["res"].items():
                    v = _numero(bruto, 0.0 if chave in ("mort", "nasc", "obit") else None)      # sem óbito no ano, a fonte escreve "-"
                    if v is not None:
                        linhas.append((loc, chave, int(ano), v))
    return gent


def _ipeadata():
    """O que o IBGE não traz do IDHM. A série dos estados e do Brasil é a revista em 2026, que vai até 2024 com a Pnad Contínua."""
    linhas = []
    for series, niveis, minimo in ((IDHM_UF, {"Estados", "Brasil"}, 400), (IDHM, {"Municípios"}, 16000)):
        for serie, chave in series.items():
            if resta_do_prazo(600) < 120:       # passar do prazo da fonte derrubaria também o que já veio do IBGE
                raise FalhaDeColeta("Ipeadata: não houve tempo de ler nesta rodada")
            ls = [("BR" if x["NIVNOME"] == "Brasil" else x["TERCODIGO"], chave, int(x["VALDATA"][:4]), round(float(x["VALVALOR"]), 3))
                  for x in json_de(IPEA.format(serie).replace(" ", "%20"), tempo=45, tentativas=2)["value"] if x["NIVNOME"] in niveis and x["VALVALOR"] is not None]
            if len(ls) < minimo:
                raise FalhaDeColeta(f"Ipeadata, série {serie}: só {len(ls)} números")
            linhas += ls
    return linhas


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    ant = resumo_anterior(base_anterior)
    if ant.get("municipios"):       # a primeira versão guardava o mesmo, só gravava com o Ipeadata inteiro e não dizia o formato nem a data dele
        ant = {"formato": 2, "ipeadata": ant.get("consultado_em")} | ant
    tem = ant.get("municipios") and ant["formato"] == FORMATO and copiar_anterior(base_anterior, destino, ["perfil.parquet", "gentilico.json"])
    vale = tem and dias_desde(ant.get("consultado_em"), hoje) < DIAS_VALIDADE
    if vale and ant.get("ipeadata"):
        log(f"  perfil: lido em {ant['consultado_em']}; o dado vale por {DIAS_VALIDADE} dias")
        return ant | {"sem_mudanca": True}
    parquet, dia = os.path.join(destino, "perfil.parquet"), hoje.isoformat() if hoje else None
    con = duckdb.connect()
    con.execute(f"create table antes as select * from read_parquet('{parquet}')" if tem else "create table antes(loc varchar, chave varchar, ano integer, valor double)")
    con.execute("create table p as select * from antes" + ("" if vale else " limit 0"))
    por_linhas = lambda ls: con.execute("insert into p select unnest($1::varchar[]), unnest($2::varchar[]), unnest($3::integer[]), unnest($4::double[])", [list(c) for c in zip(*ls)])
    if not vale:
        municipios = [str(x["municipio-id"]) for x in json_do_ibge(f"{IBGE}/v1/localidades/municipios?view=nivelado", tempo=180)]
        linhas = []
        _censo_e_pib(linhas)
        gent = _pesquisas(linhas, municipios)
        por_linhas(linhas)
        with open(os.path.join(destino, "gentilico.json"), "w", encoding="utf-8") as f:
            json.dump(gent, f, ensure_ascii=False)
    # do Ipeadata vêm as partes do IDHM de cada cidade e toda a série dos estados e do Brasil, que substitui a do IBGE
    do_ipea, ipeadata, avisos = "(length(loc) = 2 and chave like 'idhm%') or chave like 'idhm\\_%' escape '\\'", dia, []
    try:
        linhas = _ipeadata()
        con.execute(f"delete from p where {do_ipea}")
        por_linhas(linhas)
    except (FalhaDeColeta, KeyError, TypeError, ValueError) as e:      # sem resposta ou com resposta que não é a série
        ipeadata = ant.get("ipeadata") if tem else None
        if ipeadata:
            con.execute(f"delete from p where {do_ipea}")
            con.execute(f"insert into p select * from antes where {do_ipea}")
        avisos.append(f"O Ipeadata não respondeu nesta coleta: o IDH dos estados e as partes do IDH das cidades são os lidos em {'/'.join(reversed(ipeadata.split('-')))}." if ipeadata
                      else "O Ipeadata não respondeu: o IDH dos estados é o que o IBGE publica, até 2021, e o das cidades sai sem a divisão entre escola, tempo de vida e renda.")
        log(f"  perfil: sem o Ipeadata ({str(e)[:160]})")
    con.execute(f"copy (select distinct * from p order by chave, loc, ano) to '{destino}/novo.parquet' (format parquet, compression zstd)")
    os.replace(f"{destino}/novo.parquet", parquet)
    anos = dict(con.execute("select chave, max(ano) from p where length(loc) = 7 group by 1").fetchall())
    anos_uf = dict(con.execute("select chave, max(ano) from p where length(loc) = 2 and loc <> 'BR' group by 1").fetchall())
    por = dict(con.execute("select chave, count(distinct loc) from p where length(loc) = 7 group by 1").fetchall())
    with open(os.path.join(destino, "gentilico.json"), encoding="utf-8") as f:
        gentilicos = len(json.load(f))
    resumo = {"municipios": con.execute("select count(distinct loc) from p where length(loc) = 7 and chave = 'idade'").fetchone()[0], "numeros": con.execute("select count(*) from p").fetchone()[0],
              "com_idhm": por.get("idhm", 0), "com_ideb": por.get("ideb_ai", 0), "com_receita": por.get("rec", 0), "gentilicos": gentilicos,
              "anos": anos, "anos_uf": {"idhm": anos_uf.get("idhm"), "mort": anos_uf.get("mort")}, "consultado_em": ant["consultado_em"] if vale else dia, "ipeadata": ipeadata, "formato": FORMATO, "avisos": avisos}
    log(f"  perfil: {resumo['numeros']} números de {resumo['municipios']} municípios; IDHM de {resumo['com_idhm']} (estados até {anos_uf.get('idhm')}), Ideb de {resumo['com_ideb']} (até {anos.get('ideb_ai')}), "
        f"receitas de {resumo['com_receita']} (até {anos.get('rec')})")
    return resumo
