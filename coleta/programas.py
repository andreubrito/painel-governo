"""Coletores dos programas federais por município. Cada programa é uma fonte à parte: se uma cai, as outras seguem.

Serviços (testados em 22/12/2026):
  Bolsa Família e Cadastro Único   aplicacoes.mds.gov.br/sagi/servicos/misocial (consulta pública do MDS, mensal)
  Minha Casa, Minha Vida           planilhas da página "Bases de dados" do Ministério das Cidades (link muda todo mês)
  Mais Médicos                     arquivo do Ministério da Saúde no OpenDataSUS
  Novo PAC Seleções                api-publica.transferegov.gestao.gov.br/discricionarias (propostas selecionadas)

Cuidados aprendidos no teste:
- no Bolsa Família, `pbf_qtd_benef_familiares_i` conta benefícios variáveis, não famílias; as famílias estão em
  `qtd_familias_beneficiarias_bolsa_familia_i`;
- o cadastro de proponentes do Transferegov traz e-mail, telefone e endereço: só o município, o estado e a natureza ficam.
"""
import csv
import datetime as dt
import io
import json
import os
import re
import shutil
import time
import urllib.parse
import zipfile

import duckdb

from .arquivos import cabecalho, copiar_anterior, dias_desde, reais, resumo_anterior
from .http import FalhaDeColeta, baixar, baixar_arquivo, em_paralelo, gravar_json, json_de, resta_do_prazo

# ---------------------------------------------------------------------------------------------- Bolsa Família (MDS)
MISOCIAL = "https://aplicacoes.mds.gov.br/sagi/servicos/misocial"
CAMPOS_BF = ("codigo_ibge", "anomes_s", "qtd_familias_beneficiarias_bolsa_familia_i", "qtd_pessoas_beneficiarias_bolsa_familia_i",
             "valor_repassado_bolsa_familia_f", "pbf_vlr_medio_benef_f", "cadun_qtd_familias_cadastradas_i")


def bolsa_familia(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    ant = resumo_anterior(base_anterior)
    if ant.get("ultimo_mes") and dias_desde(ant.get("consultado_em"), hoje) < 1 and copiar_anterior(base_anterior, destino):
        return ant | {"sem_mudanca": True}
    tmp = os.path.join(destino, "_arquivo")
    os.makedirs(tmp, exist_ok=True)

    def ano(a):
        q = urllib.parse.urlencode({"q": "*:*", "fq": f"anomes_s:[{a}01 TO {a}12]", "rows": 100000, "wt": "csv", "fl": ",".join(CAMPOS_BF)})
        corpo = baixar(f"{MISOCIAL}?{q}", tempo=120, cabecalhos={"Accept": "text/csv"})
        if not corpo.startswith(b"codigo_ibge"):
            raise FalhaDeColeta(f"MDS: resposta inesperada para {a}")
        with open(os.path.join(tmp, f"{a}.csv"), "wb") as f:
            f.write(corpo)
    for a, r in em_paralelo(ano, range(cfg["ano_inicial"], hoje.year + 1), 2):
        if isinstance(r, Exception) and not (a == hoje.year and hoje.month <= 2 and "resposta inesperada" in str(r)):     # em janeiro o ano novo ainda não tem mês
            raise r
    con = duckdb.connect()
    con.execute(f"""create table t as select codigo_ibge as ibge6, cast(anomes_s as integer) as mes,
        try_cast(qtd_familias_beneficiarias_bolsa_familia_i as integer) as familias, try_cast(qtd_pessoas_beneficiarias_bolsa_familia_i as integer) as pessoas,
        try_cast(valor_repassado_bolsa_familia_f as double) as valor, try_cast(cadun_qtd_familias_cadastradas_i as integer) as cadunico
        from read_csv('{tmp}/*.csv', header=true, all_varchar=true) where length(codigo_ibge) = 6""")
    # um mês só entra quando o MDS já preencheu as famílias do Bolsa Família nele
    meses = con.execute("select mes, count(familias), sum(familias)::bigint, sum(valor) from t group by 1 having count(familias) > 5000 order by 1").fetchall()
    if not meses:
        raise FalhaDeColeta("MDS: nenhum mês com famílias do Bolsa Família")
    con.execute(f"""copy (select * from t where mes in ({','.join(str(m[0]) for m in meses)}) and familias is not null order by ibge6, mes)
                    to '{destino}/bolsa_familia.parquet' (format parquet, compression zstd)""")
    shutil.rmtree(tmp, ignore_errors=True)
    u = meses[-1]
    log(f"  Bolsa Família: {len(meses)} meses até {u[0]}, {u[2]} famílias e R$ {u[3] / 1e9:.2f} bi no último mês")
    return {"meses": len(meses), "ultimo_mes": u[0], "municipios": u[1], "familias": u[2], "valor": u[3], "consultado_em": hoje.isoformat(), "avisos": []}


# ---------------------------------------------------------------------------------- Minha Casa, Minha Vida (Cidades)
MCMV = ("https://www.gov.br/cidades/pt-br/acesso-a-informacao/acoes-e-programas/habitacao/programa-minha-casa-minha-vida/"
        "bases-de-dados-do-programa-minha-casa-minha-vida")
QUALQUER = {"Accept": "*/*"}


def mcmv(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    ant = resumo_anterior(base_anterior)
    pagina = baixar(MCMV, tempo=60, cabecalhos=QUALQUER).decode("utf-8", "replace")

    def ultimo(tipo):
        achados = re.findall(rf'https://www\.gov\.br/[^"\s<>]*view_dados_abertos_{tipo}_(\d{{8}})\.zip', pagina)
        if not achados:
            raise FalhaDeColeta(f"Cidades: a página não traz o arquivo {tipo}")
        data = max(achados)
        return data, re.search(rf'https://www\.gov\.br/[^"\s<>]*view_dados_abertos_{tipo}_{data}\.zip', pagina).group(0)
    (d_ogu, u_ogu), (d_fgts, u_fgts) = ultimo("ogu"), ultimo("fgts_sintetico")
    if ant.get("arquivo_ogu") == d_ogu and ant.get("arquivo_fgts") == d_fgts and copiar_anterior(base_anterior, destino):
        log(f"  Minha Casa, Minha Vida: sem arquivo novo desde {d_ogu}")
        return ant | {"sem_mudanca": True}
    tmp = os.path.join(destino, "_arquivo")
    os.makedirs(tmp, exist_ok=True)
    csvs = {}
    for tipo, u in (("ogu", u_ogu), ("fgts", u_fgts)):
        corpo = baixar(u, tempo=120, cabecalhos=QUALQUER)
        with zipfile.ZipFile(io.BytesIO(corpo)) as z:
            nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
            csvs[tipo] = os.path.join(tmp, f"{tipo}.csv")
            with z.open(nome) as a, open(csvs[tipo], "wb") as b:
                shutil.copyfileobj(a, b)
    con = duckdb.connect()

    def ler(tipo):
        return f"read_csv('{csvs[tipo]}', delim=';', header=true, all_varchar=true, quote='\"', encoding='latin-1', ignore_errors=true)"
    con.execute(f"""create table ogu as select replace(cod_ibge, '.', '') as ibge6, trim(txt_nome_empreendimento) as nome, txt_modalidade as modalidade,
        txt_situacao_empreendimento as situacao, try_strptime(dt_assinatura, '%d/%m/%Y')::date as assinatura,
        {_inteiro('qtd_uh')} as uh, {_inteiro('qtd_uh_entregues')} as entregues, {_inteiro('qtd_uh_vigentes')} as vigentes,
        {_inteiro('qtd_uh_distratadas')} as distratadas, {reais('val_contratado_total')} as contratado, {reais('val_desembolsado')} as desembolsado,
        try_strptime(data_referencia, '%d/%m/%Y')::date as referencia from {ler('ogu')}""")
    con.execute(f"""create table fgts as select replace(cod_ibge, '.', '') as ibge6, try_cast(num_ano_financiamento as integer) as ano,
        {_inteiro('qtd_uh_financiadas')} as uh, {reais('vlr_financiamento')} as financiamento, {reais('vlr_subsidio')} as subsidio,
        try_cast(data_referencia as date) as referencia from {ler('fgts')}""")
    con.execute(f"copy (select * from ogu order by ibge6, assinatura) to '{destino}/ogu.parquet' (format parquet, compression zstd)")
    con.execute(f"copy (select * from fgts order by ibge6, ano) to '{destino}/fgts.parquet' (format parquet, compression zstd)")
    o = con.execute("select count(*), sum(uh)::bigint, sum(entregues)::bigint, max(referencia), count(distinct ibge6) from ogu").fetchone()
    f = con.execute("select count(*), sum(uh)::bigint, max(referencia), count(distinct ibge6) from fgts").fetchone()
    shutil.rmtree(tmp, ignore_errors=True)
    log(f"  Minha Casa, Minha Vida: {o[0]} empreendimentos com subsídio ({o[1]} moradias, {o[2]} entregues) até {o[3]}; {f[1]} moradias financiadas pelo FGTS até {f[2]}")
    return {"empreendimentos": o[0], "uh_ogu": o[1], "uh_entregues": o[2], "referencia_ogu": str(o[3]), "linhas_fgts": f[0], "uh_fgts": f[1],
            "referencia_fgts": str(f[2]), "arquivo_ogu": d_ogu, "arquivo_fgts": d_fgts, "consultado_em": hoje.isoformat(), "avisos": []}


def _inteiro(col):
    return f"""coalesce(try_cast(replace(trim("{col}"), '.', '') as integer), 0)"""


# ------------------------------------------------------------------------------------------------ Mais Médicos (Saúde)
MAIS_MEDICOS = "https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/MaisMedicos/csv/ppf_mais_medicos.csv.zip"


def mais_medicos(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    modificado, tamanho = cabecalho(MAIS_MEDICOS)
    ant = resumo_anterior(base_anterior)
    if modificado and ant.get("arquivo_em") == modificado and copiar_anterior(base_anterior, destino):
        log(f"  Mais Médicos: sem arquivo novo desde {modificado}")
        return ant | {"sem_mudanca": True}
    corpo = baixar(MAIS_MEDICOS, tempo=60, cabecalhos=QUALQUER)
    with zipfile.ZipFile(io.BytesIO(corpo)) as z:
        linhas = z.read(next(n for n in z.namelist() if n.lower().endswith(".csv"))).decode("utf-8-sig", "replace").splitlines()
    # cada linha é um texto entre aspas com as colunas separadas por vírgula, seguido de ";;;"; o cabeçalho usa ";"
    cab = [c.strip().strip('"') for c in linhas[0].split(";")]
    con, saida = duckdb.connect(), []
    for bruta in linhas[1:]:
        bruta = bruta.rstrip(";").strip()
        if not bruta:
            continue
        dentro = next(csv.reader([bruta]))
        campos = next(csv.reader([dentro[0]])) if len(dentro) == 1 else dentro
        if len(campos) != len(cab):
            continue
        r = dict(zip(cab, campos))
        saida.append((r["nivel"], r["uf"], r["co_ibge"], r["municipio_dsei"], int(r["total_vagas_ativas"] or 0), int(r["total_ocupadas"] or 0),
                      int(r["total_desocupadas"] or 0), r["dt_referencia"]))
    if len(saida) < 0.98 * (len(linhas) - 1):
        raise FalhaDeColeta(f"Mais Médicos: só {len(saida)} de {len(linhas) - 1} linhas no formato esperado")
    con.execute("create table t(nivel varchar, uf varchar, codigo varchar, nome varchar, vagas integer, ocupadas integer, desocupadas integer, referencia varchar)")
    con.executemany("insert into t values (?, ?, ?, ?, ?, ?, ?, ?)", saida)
    con.execute(f"copy (select * from t order by nivel, codigo) to '{destino}/mais_medicos.parquet' (format parquet)")
    mun, vagas, ocup, ref = con.execute("select count(*) filter (nivel = 'MUNICIPAL'), sum(vagas)::bigint, sum(ocupadas)::bigint, max(referencia) from t").fetchone()
    log(f"  Mais Médicos: {vagas} vagas ativas e {ocup} ocupadas, {mun} municípios, referência {ref}")
    return {"municipios": mun, "vagas": vagas, "ocupadas": ocup, "referencia": ref, "arquivo_em": modificado, "bytes": tamanho,
            "consultado_em": hoje.isoformat(), "avisos": []}


# --------------------------------------------------------------------------------------- Novo PAC Seleções (Transferegov)
DISCRICIONARIAS = "https://api-publica.transferegov.gestao.gov.br/discricionarias"
UFS = "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split()
MUNICIPAL = "Administração Pública Municipal"
DIAS_PAC = 7            # a lista inteira leva alguns minutos e muda pouco: é refeita uma vez por semana
POR_PAGINA = 200
TEMPO_PAC = int(os.environ.get("PAINEL_TEMPO_PAC", "420"))   # segundos por execução; o que faltar entra na próxima, sem reler o que já veio
CAMPOS_PAC = ("id_proposta_selecao_pac", "nr_proposta_selecao_pac", "id_programa", "id_proponente", "objeto_proposta_selecao_pac",
              "valor_total_proposta_selecao_pac", "data_evento_atual_historico_proposta_selecao_pac", "ano_prop_selecao_pac")


def _transferegov(recurso, **filtros):
    # uma em cada sete respostas fica presa uns 20 s; desistir em 8 s e repetir é bem mais rápido
    return json_de(f"{DISCRICIONARIAS}/{recurso}?{urllib.parse.urlencode(filtros)}", tempo=8, tentativas=3, espera=0.5)


def novo_pac(destino, cfg, hoje=None, log=print, base_anterior=None):
    """Lista das propostas selecionadas no Novo PAC Seleções, com o programa e o município de quem propôs.

    O serviço responde devagar. Cada execução tem um tempo (`TEMPO_PAC`): o que não coube fica anotado e entra na próxima.
    Enquanto faltar página da lista ou cadastro de quem propôs, o site não mostra número nenhum do Novo PAC. Na releitura
    semanal, vale a lista anterior até a nova ficar inteira.
    """
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    ant = resumo_anterior(base_anterior)
    nova = not ant or dias_desde(ant.get("lista_de"), hoje) >= DIAS_PAC
    if not nova and ant.get("completa") and not ant.get("proponentes_pendentes") and copiar_anterior(base_anterior, destino):
        log(f"  Novo PAC: lista lida em {ant['lista_de']}; é refeita a cada {DIAS_PAC} dias")
        return ant | {"sem_mudanca": True}
    # termina 40 s antes do prazo da fonte: passar dele jogaria fora o que já veio
    fim = time.time() + min(TEMPO_PAC, resta_do_prazo(TEMPO_PAC + 40) - 40)

    def guardado(nome, padrao):
        p = os.path.join(base_anterior or "", nome)
        if base_anterior and os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        return padrao
    programas, proponentes = guardado("programas.json", {}), guardado("proponentes.json", {})
    lista = {} if nova else guardado("propostas.json", {})

    def tenta(funcao, itens, trabalhadores=5):
        """Aplica a função aos itens até acabar o tempo. Devolve o que veio e o que ficou para depois."""
        feitos, faltam = {}, []
        for i, r in em_paralelo(lambda i: funcao(i) if time.time() < fim else None, itens, trabalhadores):
            if r is None or isinstance(r, Exception):
                faltam.append(i)
            else:
                feitos[i] = r
        return feitos, faltam

    def pagina(p):
        return _transferegov("propostas-selecao-pac", situacao_proposta_selecao_pac="SELECIONADA", pagina=p, tamanho_da_pagina=POR_PAGINA)
    um = pagina(1)
    total = um["total_items"]
    paginas = {1: um}
    faltam = [p for p in (ant.get("paginas_pendentes") or [])] if not nova else list(range(2, um["total_pages"] + 1))
    for _ in range(4):
        if not faltam:
            break
        feitos, faltam = tenta(pagina, faltam)
        paginas |= feitos
    for d in paginas.values():
        for x in d["data"]:
            lista[str(x["id_proposta_selecao_pac"])] = [x[c] for c in CAMPOS_PAC]
    completa = not faltam and len(lista) >= 0.99 * total
    if nova and not completa and ant.get("completa") and copiar_anterior(base_anterior, destino):
        log(f"  Novo PAC: releitura incompleta ({len(faltam)} páginas sem resposta); vale a lista de {ant['lista_de']}")
        return ant | {"avisos": [f"Novo PAC: a releitura da lista não terminou; vale a de {ant['lista_de'][8:10]}/{ant['lista_de'][5:7]}/{ant['lista_de'][:4]}"]}

    def programa(i):
        d = _transferegov("todos-programas", id_programa=i, pagina=1, tamanho_da_pagina=1)["data"]
        return {"nome": d[0]["nome_programa"], "orgao": d[0]["desc_orgao_sup_programa"], "ano": d[0]["ano_programa"]} if d else {"nome": None, "orgao": None, "ano": None}
    programas |= tenta(programa, sorted({str(x[2]) for x in lista.values()} - set(programas)))[0]

    def entra(d):   # só o que situa o proponente; contato, endereço e CNPJ não ficam
        proponentes[str(d["id_proponente"])] = {"ibge": d["cod_municipio_ibge"], "uf": d["uf_proponente"], "municipal": d["natureza_juridica_proponente"] == MUNICIPAL,
                                                "nome": d["nm_proponente"]}
    precisa = {str(x[3]) for x in lista.values()}
    if len(precisa - set(proponentes)) > 500:       # primeira vez: os municipais de cada estado, página por página
        filtro = lambda u, p: _transferegov("proponentes", natureza_juridica_proponente=MUNICIPAL, uf_proponente=u, pagina=p, tamanho_da_pagina=POR_PAGINA)
        primeiras, _ = tenta(lambda u: filtro(u, 1), UFS)
        outras, _ = tenta(lambda k: filtro(*k), [(u, p) for u, d in primeiras.items() for p in range(2, d["total_pages"] + 1)])
        for d in list(primeiras.values()) + list(outras.values()):
            for x in d["data"]:
                if str(x["id_proponente"]) in precisa:
                    entra(x)
    um_a_um, _ = tenta(lambda i: _transferegov("proponentes", id_proponente=i, pagina=1, tamanho_da_pagina=1)["data"], sorted(precisa - set(proponentes)))
    for i, r in um_a_um.items():
        if r:
            entra(r[0])
        else:       # o serviço respondeu que não tem esse cadastro: a proposta fica sem município
            proponentes[i] = {"ibge": None, "uf": None, "municipal": False, "nome": None}
    pendentes = len(precisa - set(proponentes)) + len({str(x[2]) for x in lista.values()} - set(programas))
    if nova and pendentes and ant.get("completa") and not ant.get("proponentes_pendentes") and copiar_anterior(base_anterior, destino):
        # guarda os cadastros já lidos, para a próxima rotina terminar; a lista de propostas continua sendo a anterior
        gravar_json(os.path.join(destino, "programas.json"), programas)
        gravar_json(os.path.join(destino, "proponentes.json"), proponentes)
        log(f"  Novo PAC: releitura incompleta ({pendentes} cadastros sem resposta); vale a lista de {ant['lista_de']}")
        return ant | {"avisos": [f"Novo PAC: a releitura da lista não terminou; vale a de {ant['lista_de'][8:10]}/{ant['lista_de'][5:7]}/{ant['lista_de'][:4]}"]}
    gravar_json(os.path.join(destino, "programas.json"), programas)
    gravar_json(os.path.join(destino, "proponentes.json"), proponentes)
    gravar_json(os.path.join(destino, "propostas.json"), lista)
    con = duckdb.connect()
    con.execute("""create table t(id bigint, numero varchar, id_programa varchar, programa varchar, orgao varchar, objeto varchar, valor double,
                   selecionada varchar, ano integer, proponente varchar, municipal boolean, ibge integer, uf varchar)""")
    linhas = []
    for i, numero, prog, prop, objeto, valor, data, ano in lista.values():
        g, q = programas.get(str(prog)) or {}, proponentes.get(str(prop)) or {}
        linhas.append((i, numero, str(prog), g.get("nome"), g.get("orgao"), re.sub(r"\s+", " ", objeto or "").strip()[:400], float(valor or 0),
                       (data or "")[:10] or None, ano, q.get("nome"), q.get("municipal"), q.get("ibge"), q.get("uf")))
    con.executemany("insert into t values (" + ",".join("?" * 13) + ")", linhas)
    con.execute(f"copy (select * from t order by ibge, selecionada, id) to '{destino}/novo_pac.parquet' (format parquet, compression zstd)")
    n, valor, mun, nmun = con.execute("select count(*), sum(valor), count(*) filter (municipal), count(distinct ibge) filter (municipal) from t").fetchone()
    log(f"  Novo PAC: {n} de {total} propostas selecionadas, R$ {valor / 1e9:.1f} bi; {mun} de prefeituras em {nmun} municípios; {len(faltam)} páginas e {pendentes} cadastros para a próxima")
    avisos = [f"Novo PAC: faltam {len(faltam)} páginas da lista; a leitura continua na próxima rotina e, até lá, o site não mostra o programa"] if not completa else \
        [f"Novo PAC: falta o cadastro de quem fez parte das propostas ({pendentes}); a leitura continua na próxima rotina e, até lá, o site não mostra o programa"] if pendentes else []
    return {"propostas": n, "propostas_na_fonte": total, "valor": valor, "de_prefeituras": mun, "municipios": nmun, "programas": len(programas), "completa": completa,
            "paginas_pendentes": faltam, "proponentes_pendentes": pendentes, "lista_de": hoje.isoformat() if nova else ant["lista_de"],
            "consultado_em": hoje.isoformat(), "avisos": avisos}
