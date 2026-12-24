"""Coletor do perfil de cada município, de cada estado e do país: quem mora, como vive, de que vive e de onde vem o dinheiro da prefeitura.

Serviços (documentação lida e serviços testados em 24/12/2026):
  servicodados.ibge.gov.br/api/v3/agregados/<tabela>/periodos/-1/variaveis/<v>?localidades=N1[all]|N3[all]|N6[all]
      Censo 2022: idade mediana, envelhecimento e razão de sexo (9515), população por sexo e idade (9514), alfabetização (9543), situação
      urbana (9923), esgoto (6805), água (6803), lixo (6892), internet (9936), renda por pessoa (10295), ensino superior (10061) e
      crescimento desde 2010 (4709); PIB por setor (5938)
  servicodados.ibge.gov.br/api/v1/pesquisas/-/indicadores/<ids>/resultados/<localidades>
      Ideb (Inep), mortalidade infantil (Ministério da Saúde), receitas da prefeitura (Siconfi, Tesouro Nacional) e gentílico
  www.ipeadata.gov.br/api/odata4/ValoresSerie(SERCODIGO='<série>')
      IDHM do Atlas do Desenvolvimento Humano (PNUD, Ipea e Fundação João Pinheiro): municípios em 1991, 2000 e 2010; estados e Brasil até 2024

Grava perfil.parquet, uma linha por número (loc, chave, ano, valor), com loc = código do IBGE do município (7 dígitos), do estado (2) ou "BR", e
gentilico.json. O que a fonte não informa ("..." e "X") não vira linha.

As tabelas do IBGE são pedidas uma de cada vez: com três ao mesmo tempo a proteção do serviço devolveu 403 (24/12/2026). O serviço das
pesquisas recusa mais de umas centenas de localidades por pedido e responde uma página de erro com o código 200, por isso o lote é de 180.

Quase tudo aqui muda uma vez por ano ou menos: o dado anterior vale por 30 dias (`DIAS_VALIDADE`).
"""
import json
import os
import time

import duckdb

from .arquivos import copiar_anterior, dias_desde, resumo_anterior
from .http import FalhaDeColeta, em_paralelo, json_de

IBGE = "https://servicodados.ibge.gov.br/api"
IPEA = "https://www.ipeadata.gov.br/api/odata4/ValoresSerie(SERCODIGO='{}')?$select=SERCODIGO,VALDATA,VALVALOR,NIVNOME,TERCODIGO"
DIAS_VALIDADE = 30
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
             28144: "rec", 165603: "rec_imp", 165612: "rec_transf", 60048: "dep"}
GENTILICO = 60409
IDHM = {"ADH_IDHM": "idhm", "ADH_IDHM_E": "idhm_e", "ADH_IDHM_L": "idhm_l", "ADH_IDHM_R": "idhm_r"}              # municípios
IDHM_UF = {"IDHM": "idhm", "IDHMED": "idhm_e", "IDHMLO": "idhm_l", "IDHMRE": "idhm_r"}                           # estados e Brasil, ano a ano


def _pedir(url):
    """Uma chamada ao IBGE; se a proteção do serviço responder 403, espera e tenta de novo duas vezes."""
    for espera in (20, 60, None):
        try:
            return json_de(url, tempo=180)
        except (FalhaDeColeta, ValueError) as e:
            if espera is None or (isinstance(e, FalhaDeColeta) and "HTTP 403" not in str(e)):
                raise
            time.sleep(espera)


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
    for var in _pedir(url.replace("|", "%7C").replace("[", "%5B").replace("]", "%5D")):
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
    """Ideb, mortalidade infantil, receitas e gentílico, em lotes de localidades. Devolve {ibge: gentílico}."""
    sete = {i[:6]: i for i in municipios} | {"0": "BR"} | {i[:2]: i[:2] for i in municipios}
    locais = sorted(sete)
    ids = "%7C".join(map(str, [*PESQUISAS, GENTILICO]))
    lotes = [locais[k:k + LOTE] for k in range(0, len(locais), LOTE)]
    gent = {}

    def um(lote):
        d = _pedir(f"{IBGE}/v1/pesquisas/-/indicadores/{ids}/resultados/{'%7C'.join(lote)}")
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


def _idhm(linhas):
    """Os municípios vêm da série do Atlas (Censos); os estados e o Brasil, da série revista em 2026, que vai até 2024 com a Pnad Contínua."""
    for series, niveis in ((IDHM, {"Municípios"}), (IDHM_UF, {"Estados", "Brasil"})):
        for serie, chave in series.items():
            n = 0
            for x in json_de(IPEA.format(serie).replace(" ", "%20"), tempo=180)["value"]:
                if x["NIVNOME"] in niveis and x["VALVALOR"] is not None:
                    n += 1
                    linhas.append(("BR" if x["NIVNOME"] == "Brasil" else x["TERCODIGO"], chave, int(x["VALDATA"][:4]), round(float(x["VALVALOR"]), 3)))
            if n < (16000 if "Municípios" in niveis else 400):
                raise FalhaDeColeta(f"Ipeadata, série {serie}: só {n} números")


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    ant = resumo_anterior(base_anterior)
    if ant.get("municipios") and dias_desde(ant.get("consultado_em"), hoje) < DIAS_VALIDADE and copiar_anterior(base_anterior, destino, ["perfil.parquet", "gentilico.json"]):
        log(f"  perfil: lido em {ant['consultado_em']}; o dado vale por {DIAS_VALIDADE} dias")
        return ant | {"sem_mudanca": True}
    municipios = [str(x["municipio-id"]) for x in _pedir(f"{IBGE}/v1/localidades/municipios?view=nivelado")]
    linhas = []
    _censo_e_pib(linhas)
    _idhm(linhas)
    gent = _pesquisas(linhas, municipios)
    con = duckdb.connect()
    con.execute("create table p(loc varchar, chave varchar, ano integer, valor double)")
    con.execute("insert into p select unnest($1::varchar[]), unnest($2::varchar[]), unnest($3::integer[]), unnest($4::double[])", [list(c) for c in zip(*linhas)])
    con.execute(f"copy (select distinct * from p order by chave, loc, ano) to '{destino}/perfil.parquet' (format parquet, compression zstd)")
    with open(os.path.join(destino, "gentilico.json"), "w", encoding="utf-8") as f:
        json.dump(gent, f, ensure_ascii=False)
    anos = dict(con.execute("select chave, max(ano) from p where length(loc) = 7 group by 1").fetchall())
    anos_uf = dict(con.execute("select chave, max(ano) from p where length(loc) = 2 and loc <> 'BR' group by 1").fetchall())
    por = dict(con.execute("select chave, count(distinct loc) from p where length(loc) = 7 group by 1").fetchall())
    resumo = {"municipios": con.execute("select count(distinct loc) from p where length(loc) = 7 and chave = 'idade'").fetchone()[0], "numeros": len(linhas),
              "com_idhm": por.get("idhm", 0), "com_ideb": por.get("ideb_ai", 0), "com_receita": por.get("rec", 0), "gentilicos": len(gent),
              "anos": anos, "anos_uf": {"idhm": anos_uf.get("idhm"), "mort": anos_uf.get("mort")}, "consultado_em": hoje.isoformat() if hoje else None, "avisos": []}
    log(f"  perfil: {resumo['numeros']} números de {resumo['municipios']} municípios; IDHM de {resumo['com_idhm']}, Ideb de {resumo['com_ideb']} (até {anos.get('ideb_ai')}), "
        f"receitas de {resumo['com_receita']} (até {anos.get('rec')})")
    return resumo
