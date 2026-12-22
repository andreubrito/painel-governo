"""Coletor do resultado oficial das eleições por município: eleitos de 2024 e votos de 2026 (TSE, dados abertos).

Serviços (cdn.tse.jus.br/estatistica/sead/odsele, testados em 22/12/2026):
  consulta_cand/consulta_cand_2024.zip                              prefeito, vice e vereadores eleitos
  votacao_candidato_munzona/votacao_candidato_munzona_2026.zip      votos por candidato, município e zona (469 MB)

Só contexto de ficha (decisão do André de 22/12/2026): nada de pesquisa, projeção ou análise de campanha.

O arquivo de 2024 já traz as eleições suplementares feitas depois (2025 e 2026), com a data de cada uma. Ele diz quem foi
ELEITO, não quem está no cargo hoje: posse, morte, renúncia, cassação e afastamento não aparecem.
Do arquivo de 2026 saem presidente, governador, senador e deputado federal; deputado estadual fica de fora.

O TSE regrava os arquivos todo dia sem mudar o resultado, então o dado anterior vale por uma semana (`DIAS_VALIDADE`).
"""
import datetime as dt
import os
import shutil
import zipfile

import duckdb

from .arquivos import cabecalho, copiar_anterior, dias_desde, resumo_anterior
from .http import baixar_arquivo, em_paralelo

RAIZ = "https://cdn.tse.jus.br/estatistica/sead/odsele"
CAND_2024 = f"{RAIZ}/consulta_cand/consulta_cand_2024.zip"
VOTOS_2026 = f"{RAIZ}/votacao_candidato_munzona/votacao_candidato_munzona_2026.zip"
DIAS_VALIDADE = 7
UFS = "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split()


def _ler(csv):
    return f"read_csv('{csv}', delim=';', header=true, all_varchar=true, quote='\"', encoding='latin-1')"


def _eleitos_2024(con, tmp, destino):
    zipf = os.path.join(tmp, "cand2024.zip")
    baixar_arquivo(CAND_2024, zipf, tempo=600)
    with zipfile.ZipFile(zipf) as z:
        nome = next(n for n in z.namelist() if n.endswith("_BRASIL.csv"))   # já reúne os 26 estados
        z.extract(nome, tmp)
    csv = os.path.join(tmp, nome)
    con.execute(f"""copy (
        select lpad(SG_UE, 5, '0') as tse, SG_UF as uf, cast(CD_CARGO as integer) as cargo, NM_CANDIDATO as nome, NM_URNA_CANDIDATO as urna,
               SG_PARTIDO as partido, strptime(DT_ELEICAO, '%d/%m/%Y')::date as data, NM_TIPO_ELEICAO ilike '%suplementar%' as suplementar
        from {_ler(csv)} where DS_SIT_TOT_TURNO like 'ELEITO%' and CD_CARGO in ('11', '12', '13')
        ) to '{destino}/eleitos_2024.parquet' (format parquet, compression zstd)""")
    os.remove(csv)
    os.remove(zipf)
    return con.execute(f"""select count(distinct tse) filter (cargo = 11), count(*) filter (cargo = 13), count(distinct tse) filter (cargo = 11 and suplementar)
                           from read_parquet('{destino}/eleitos_2024.parquet')""").fetchone()


def _votos_2026(tmp, destino):
    zipf = os.path.join(tmp, "votos2026.zip")
    baixar_arquivo(VOTOS_2026, zipf, tempo=600)

    def um(sigla):
        nome = f"votacao_candidato_munzona_2026_{sigla}.csv"
        with zipfile.ZipFile(zipf) as z:
            z.extract(nome, tmp)
        csv = os.path.join(tmp, nome)
        con = duckdb.connect()
        con.execute("set threads=2; set preserve_insertion_order=false")
        con.execute(f"""create table t as
            select lpad(CD_MUNICIPIO, 5, '0') as tse, SG_UF as uf, cast(CD_CARGO as integer) as cargo, cast(NR_TURNO as integer) as turno,
                   SQ_CANDIDATO as sq, any_value(NM_CANDIDATO) as nome, any_value(NM_URNA_CANDIDATO) as urna, any_value(SG_PARTIDO) as partido,
                   any_value(DS_SIT_TOT_TURNO) as situacao, sum(cast(QT_VOTOS_NOMINAIS_VALIDOS as bigint)) as votos,
                   sum(cast(QT_VOTOS_NOMINAIS as bigint)) as nominais
            from {_ler(csv)} where CD_CARGO in ('1', '3', '5', '6') and SG_UF <> 'ZZ' group by all""")
        con.execute(f"copy (select tse, cargo, turno, sq, votos from t where votos > 0) to '{tmp}/v_{sigla}.parquet' (format parquet)")
        con.execute(f"""copy (select sq, cargo, turno, case when cargo = 1 then 'BR' else any_value(uf) end as uf, any_value(nome) as nome,
                              any_value(urna) as urna, any_value(partido) as partido, any_value(situacao) as situacao,
                              sum(votos)::bigint as votos, sum(nominais)::bigint as nominais
                              from t group by sq, cargo, turno) to '{tmp}/c_{sigla}.parquet' (format parquet)""")
        os.remove(csv)

    # os maiores primeiro, para os dois trabalhadores terminarem juntos
    ordem = ["SP", "MG", "RS", "BA", "PR", "RJ"]
    for sigla, r in em_paralelo(um, ordem + ["BR"] + [u for u in UFS if u not in ordem], 2):
        if isinstance(r, Exception):
            raise r
    con = duckdb.connect()
    con.execute(f"copy (select * from read_parquet('{tmp}/v_*.parquet') order by cargo, sq, tse) to '{destino}/votos_2026.parquet' (format parquet, compression zstd)")
    con.execute(f"copy (select * from read_parquet('{tmp}/c_*.parquet') order by cargo, uf, turno, votos desc) to '{destino}/candidatos_2026.parquet' (format parquet, compression zstd)")
    linhas, municipios = con.execute(f"select count(*), count(distinct tse) from read_parquet('{destino}/votos_2026.parquet')").fetchone()
    eleitos = dict(con.execute(f"select cargo, count(*) from read_parquet('{destino}/candidatos_2026.parquet') where situacao like 'ELEITO%' group by 1").fetchall())
    presid = con.execute(f"select sum(votos)::bigint from read_parquet('{destino}/candidatos_2026.parquet') where cargo = 1 and turno = 1").fetchone()[0]
    return linhas, municipios, eleitos, presid


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    ant = resumo_anterior(base_anterior)
    if ant.get("linhas_votos") and dias_desde(ant.get("consultado_em"), hoje) < DIAS_VALIDADE and copiar_anterior(base_anterior, destino):
        log(f"  eleições: arquivos do TSE lidos em {ant['consultado_em']}; o dado vale por {DIAS_VALIDADE} dias")
        return ant | {"sem_mudanca": True}
    tmp = os.path.join(destino, "_arquivo")
    os.makedirs(tmp, exist_ok=True)
    mod24, mod26 = cabecalho(CAND_2024)[0], cabecalho(VOTOS_2026)[0]
    con = duckdb.connect()
    prefeitos, vereadores, suplementares = _eleitos_2024(con, tmp, destino)
    linhas, municipios, eleitos, presid = _votos_2026(tmp, destino)
    shutil.rmtree(tmp, ignore_errors=True)
    resumo = {"municipios_com_prefeito_eleito": prefeitos, "vereadores_2024": vereadores, "suplementares": suplementares,
              "linhas_votos": linhas, "municipios_2026": municipios, "eleitos_2026": {str(k): v for k, v in eleitos.items()},
              "votos_presidente_1t": presid, "arquivo_2024_em": mod24, "arquivo_2026_em": mod26, "consultado_em": hoje.isoformat(), "avisos": []}
    log(f"  eleições: prefeito eleito em {prefeitos} municípios ({suplementares} em eleição suplementar) e {vereadores} vereadores de 2024; "
        f"votos de 2026 em {municipios} municípios, {linhas} linhas")
    return resumo
