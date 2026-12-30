"""Coletor dos dados gerais dos 5.571 municípios: IBGE e a tabela de códigos do TSE.

Serviços (testados em 22/12/2026):
  servicodados.ibge.gov.br/api/v1/localidades/municipios?view=nivelado          nomes, UF e regiões, com os códigos (30/12/2026)
  servicodados.ibge.gov.br/api/v3/agregados/6579/periodos/-1/variaveis/9324     população estimada, ano mais recente
  servicodados.ibge.gov.br/api/v3/agregados/4714/periodos/-1/variaveis/93|6318|614   Censo 2022, área e densidade
  servicodados.ibge.gov.br/api/v3/agregados/5938/periodos/-1/variaveis/37|497    PIB e participação no PIB do estado
  cdn.tse.jus.br/.../municipio_tse_ibge.zip                                      código do TSE e código do IBGE

As regiões dentro de cada estado são as geográficas imediatas (510) e intermediárias (133): a divisão de 2017, que tomou o lugar das micro e
das mesorregiões. O Quadro Geográfico de Referência do IBGE de 2025 a dá como a vigente e prevê a próxima entre 2027 e 2029 (lido em 30/12/2026:
ibge.gov.br/apps/quadrogeografico/pdf/qg_2025_110_120_reggeog.pdf).

Boa Esperança do Norte (MT), instalado em 2025, não tem Censo nem PIB: esses campos ficam nulos, sem valor inventado.
O IBGE troca essas tabelas uma vez por ano, então o dado anterior vale por uma semana (`DIAS_VALIDADE`).
"""
import csv
import io
import json
import os
import unicodedata
import zipfile

import duckdb

from .arquivos import copiar_anterior, dias_desde, resumo_anterior
from .http import baixar, json_de

IBGE = "https://servicodados.ibge.gov.br/api"
TSE = "https://cdn.tse.jus.br/estatistica/sead/odsele/municipio_tse_ibge/municipio_tse_ibge.zip"
DIAS_VALIDADE = 7


def _serie(agregado, variaveis, nivel="N6"):
    """{variável: {"ano": período, "v": {código IBGE: número ou None}}} do período mais recente da tabela."""
    d = json_de(f"{IBGE}/v3/agregados/{agregado}/periodos/-1/variaveis/{'%7C'.join(map(str, variaveis))}?localidades={nivel}%5Ball%5D")
    saida = {}
    for var in d:
        valores, ano = {}, None
        for s in var["resultados"][0]["series"]:
            (ano, bruto), = s["serie"].items()
            try:
                valores[s["localidade"]["id"]] = float(bruto)
            except ValueError:   # "...", "-" e "X" do IBGE: não disponível, zero ou sigiloso
                valores[s["localidade"]["id"]] = 0.0 if bruto == "-" else None
        saida[int(var["id"])] = {"ano": int(ano), "v": valores}
    return saida


def _codigos_tse():
    with zipfile.ZipFile(io.BytesIO(baixar(TSE, cabecalhos={"Accept": "*/*"}))) as z:
        nome = next(n for n in z.namelist() if n.endswith(".csv"))
        linhas = csv.DictReader(io.StringIO(z.read(nome).decode("latin-1")), delimiter=";")
        return {r["CD_MUNICIPIO_IBGE"]: r["CD_MUNICIPIO_TSE"].zfill(5) for r in linhas}


_chave = lambda s: "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def _regiao(nome, cidades):
    """O nome da região com a grafia das cidades que ela cita. A fonte erra em alguns (30/12/2026): nove vêm com o traço estragado ("Ilhéus ¿ Itabuna"),
    cinco sem espaço em volta dele e três com o acento ou a maiúscula trocados ("Juíz de Fora"). `cidades`: {_chave(nome): nome} do estado."""
    partes = []
    for p in nome.replace("¿", "-").split(" - "):
        soltas = p.split("-")
        partes += soltas if _chave(p) not in cidades and all(_chave(x) in cidades for x in soltas) else [p]
    return " - ".join(cidades.get(_chave(p), p) for p in partes)


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    ant = resumo_anterior(base_anterior)
    if ant.get("municipios") and ant.get("imediatas") and dias_desde(ant.get("consultado_em"), hoje) < DIAS_VALIDADE and copiar_anterior(base_anterior, destino):
        log(f"  municípios: IBGE consultado em {ant['consultado_em']}; o dado vale por {DIAS_VALIDADE} dias")
        return ant | {"sem_mudanca": True}
    loc = json_de(f"{IBGE}/v1/localidades/municipios?view=nivelado")
    pop, censo, pib = _serie(6579, [9324]), _serie(4714, [93, 6318, 614]), _serie(5938, [37, 497])
    pop_uf, pib_uf = _serie(6579, [9324], "N3"), _serie(5938, [37], "N3")
    area_uf = _serie(4714, [93, 6318], "N3")
    tse = _codigos_tse()
    linhas, sem_tse, grafia = [], [], {}
    for x in loc:
        grafia.setdefault(x["UF-sigla"], {})[_chave(x["municipio-nome"])] = x["municipio-nome"]
    inteiro = lambda x: None if x is None else int(x)
    for x in loc:
        i = str(x["municipio-id"])
        if i not in tse:
            sem_tse.append(f"{x['municipio-nome']} ({x['UF-sigla']})")
        mil = pib[37]["v"].get(i)
        linhas.append((i, i[:6], x["municipio-nome"], x["UF-sigla"], x["UF-nome"], x["regiao-nome"], _regiao(x["regiao-imediata-nome"], grafia[x["UF-sigla"]]),
                       _regiao(x["regiao-intermediaria-nome"], grafia[x["UF-sigla"]]), tse.get(i), inteiro(pop[9324]["v"].get(i)), inteiro(censo[93]["v"].get(i)),
                       censo[6318]["v"].get(i), censo[614]["v"].get(i), None if mil is None else mil * 1000, pib[497]["v"].get(i),
                       str(x["regiao-imediata-id"]), str(x["regiao-intermediaria-id"])))
    con = duckdb.connect()
    con.execute("""create table m(ibge varchar, ibge6 varchar, nome varchar, uf varchar, uf_nome varchar, regiao varchar, imediata varchar,
                   intermediaria varchar, tse varchar, pop bigint, censo bigint, area double, densidade double, pib double, pib_part_uf double,
                   imediata_id varchar, intermediaria_id varchar)""")
    con.executemany(f"insert into m values ({','.join('?' * 17)})", linhas)
    con.execute(f"copy (select * from m order by ibge) to '{destino}/municipios.parquet' (format parquet, compression zstd)")
    ufs = {}
    for x in loc:
        c = str(x["UF-id"])
        ufs[x["UF-sigla"]] = {"nome": x["UF-nome"], "regiao": x["regiao-nome"], "pop": inteiro(pop_uf[9324]["v"].get(c)),
                              "pib": (pib_uf[37]["v"].get(c) or 0) * 1000 or None, "censo": inteiro(area_uf[93]["v"].get(c)),
                              "area": area_uf[6318]["v"].get(c)}
    with open(os.path.join(destino, "ufs.json"), "w", encoding="utf-8") as f:
        json.dump(ufs, f, ensure_ascii=False)
    resumo = {"municipios": len(linhas), "ufs": len(ufs), "imediatas": len({x[15] for x in linhas}), "intermediarias": len({x[16] for x in linhas}),
              "ano_populacao": pop[9324]["ano"], "ano_censo": censo[93]["ano"], "ano_pib": pib[37]["ano"],
              "populacao": sum(x[9] or 0 for x in linhas), "sem_pib": sum(1 for x in linhas if x[13] is None),
              "sem_codigo_tse": sem_tse, "consultado_em": hoje.isoformat() if hoje else None, "avisos": []}
    log(f"  municípios: {len(linhas)} municípios; população de {resumo['ano_populacao']}, PIB de {resumo['ano_pib']} "
        f"({resumo['sem_pib']} sem PIB), {len(sem_tse)} sem código do TSE")
    return resumo
