"""Coletor do resultado oficial das eleições por município: eleitos de 2024, votos dos prefeitos e vereadores e votos de 2026 (TSE, dados abertos).

Serviços (cdn.tse.jus.br/estatistica/sead/odsele, testados em 22 e 23/12/2026):
  consulta_cand/consulta_cand_2024.zip                              prefeito, vice e vereadores eleitos, com o número de cada candidatura
  votacao_candidato_munzona/votacao_candidato_munzona_2024.zip      votos por candidato, município e zona (48 MB; vem só o arquivo do país, 25 MB)
  votacao_candidato_munzona/votacao_candidato_munzona_2026.zip      votos por candidato, município e zona (398 MB; vem só a parte por estado, 184 MB)

Só contexto de ficha (decisão do André de 22/12/2026): nada de pesquisa, projeção ou análise de campanha.

O arquivo de 2024 já traz as eleições suplementares feitas depois (2025 e 2026), com a data de cada uma. Ele diz quem foi
ELEITO, não quem está no cargo hoje: posse, morte, renúncia, cassação e afastamento não aparecem.
Do arquivo de 2026 saem presidente, governador, senador, deputado federal e deputado estadual (distrital, no Distrito Federal).

O TSE regrava os arquivos todo dia sem mudar o resultado, então o dado anterior vale por uma semana no de 2024, que recebe
eleições suplementares, e por um mês no de 2026 (`DIAS_VALIDADE`). Cada .zip repete tudo num arquivo do país inteiro: o
coletor lê do servidor só os membros que usa.
"""
import datetime as dt
import os
import shutil

import duckdb

from .arquivos import cabecalho, copiar_anterior, dias_desde, extrair_do_zip, resumo_anterior
from .http import em_paralelo

RAIZ = "https://cdn.tse.jus.br/estatistica/sead/odsele"
CAND_2024 = f"{RAIZ}/consulta_cand/consulta_cand_2024.zip"
VOTOS_2024 = f"{RAIZ}/votacao_candidato_munzona/votacao_candidato_munzona_2024.zip"
VOTOS_2026 = f"{RAIZ}/votacao_candidato_munzona/votacao_candidato_munzona_2026.zip"
DIAS_VALIDADE = {"2024": 7, "2026": 30}
FORMATO_2024 = 4      # muda quando o que se guarda de 2024 muda: o dado anterior no formato velho não serve (3: gênero declarado, para escrever "prefeita"; 4: votos de quem se elegeu prefeito)
ARQUIVOS_2024 = ["eleitos_2024.parquet", "vereadores_2024.parquet", "prefeitos_2024.parquet"]
FORMATO_2026 = 3      # 2: entram deputado estadual e distrital; 3: o total de presidente soma o voto no exterior, que não tem município
UFS = "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split()


def _ler(csv):
    return f"read_csv('{csv}', delim=';', header=true, all_varchar=true, quote='\"', encoding='latin-1')"


def _eleitos_2024(con, tmp, destino):
    nome = "consulta_cand_2024_BRASIL.csv"      # já reúne os 26 estados
    csv = extrair_do_zip(CAND_2024, tmp, [nome])[nome]
    con.execute(f"""copy (
        select lpad(SG_UE, 5, '0') as tse, SG_UF as uf, cast(CD_CARGO as integer) as cargo, SQ_CANDIDATO as sq, NM_CANDIDATO as nome, NM_URNA_CANDIDATO as urna,
               SG_PARTIDO as partido, strptime(DT_ELEICAO, '%d/%m/%Y')::date as data, NM_TIPO_ELEICAO ilike '%suplementar%' as suplementar,
               CD_GENERO = '4' as mulher
        from {_ler(csv)} where DS_SIT_TOT_TURNO like 'ELEITO%' and CD_CARGO in ('11', '12', '13')
        ) to '{destino}/eleitos_2024.parquet' (format parquet, compression zstd)""")
    os.remove(csv)
    # votos de cada vereador: a soma das zonas do município, só dos candidatos a vereador (o total serve para a proporção)
    nome = "votacao_candidato_munzona_2024_BRASIL.csv"
    csv = extrair_do_zip(VOTOS_2024, tmp, [nome])[nome]
    con.execute(f"""copy (
        select lpad(CD_MUNICIPIO, 5, '0') as tse, SQ_CANDIDATO as sq, sum(cast(QT_VOTOS_NOMINAIS_VALIDOS as bigint))::bigint as votos,
               any_value(DS_SIT_TOT_TURNO) as situacao
        from {_ler(csv)} where CD_CARGO = '13' group by all order by tse, votos desc, sq
        ) to '{destino}/vereadores_2024.parquet' (format parquet, compression zstd)""")
    # votos de cada prefeito eleito, no turno em que se elegeu, e o total válido, também nas eleições suplementares
    con.execute(f"""copy (
        with c as (select lpad(SG_UE, 5, '0') as tse, strptime(DT_ELEICAO, '%d/%m/%Y')::date as data, cast(NR_TURNO as integer) as turno, SQ_CANDIDATO as sq,
                          any_value(DS_SIT_TOT_TURNO) as situacao, sum(cast(QT_VOTOS_NOMINAIS_VALIDOS as bigint))::bigint as votos
                   from {_ler(csv)} where CD_CARGO = '11' group by all)
        select tse, data, turno, sq, votos, sum(votos) over (partition by tse, data, turno)::bigint as total from c qualify situacao like 'ELEITO%' order by tse, data
        ) to '{destino}/prefeitos_2024.parquet' (format parquet, compression zstd)""")
    os.remove(csv)
    return con.execute(f"""with e as (select * from read_parquet('{destino}/eleitos_2024.parquet')), v as (select * from read_parquet('{destino}/vereadores_2024.parquet'))
                           select (select count(distinct tse) from e where cargo = 11), (select count(*) from e where cargo = 13),
                                  (select count(distinct tse) from e where cargo = 11 and suplementar),
                                  (select count(*) from e join v using (tse, sq) where cargo = 13 and votos > 0),
                                  (select count(distinct tse) from e join read_parquet('{destino}/prefeitos_2024.parquet') using (tse, sq) where cargo = 11 and votos > 0)""").fetchone()


def _votos_2026(tmp, destino):
    def um(sigla):
        nome = f"votacao_candidato_munzona_2026_{sigla}.csv"
        csv = extrair_do_zip(VOTOS_2026, tmp, [nome])[nome]
        con = duckdb.connect()
        con.execute("set threads=2; set preserve_insertion_order=false")
        con.execute(f"""create table t as
            select lpad(CD_MUNICIPIO, 5, '0') as tse, SG_UF as uf, cast(CD_CARGO as integer) as cargo, cast(NR_TURNO as integer) as turno,
                   SQ_CANDIDATO as sq, any_value(NM_CANDIDATO) as nome, any_value(NM_URNA_CANDIDATO) as urna, any_value(SG_PARTIDO) as partido,
                   any_value(DS_SIT_TOT_TURNO) as situacao, sum(cast(QT_VOTOS_NOMINAIS_VALIDOS as bigint)) as votos,
                   sum(cast(QT_VOTOS_NOMINAIS as bigint)) as nominais
            from {_ler(csv)} where CD_CARGO in ('1', '3', '5', '6', '7', '8') group by all""")
        con.execute(f"copy (select tse, cargo, turno, sq, votos from t where votos > 0 and uf <> 'ZZ') to '{tmp}/v_{sigla}.parquet' (format parquet)")
        con.execute(f"""copy (select sq, cargo, turno, case when cargo = 1 then 'BR' else any_value(uf) end as uf, any_value(nome) as nome,
                              any_value(urna) as urna, any_value(partido) as partido, any_value(situacao) as situacao,
                              sum(votos)::bigint as votos, sum(nominais)::bigint as nominais
                              from t group by sq, cargo, turno) to '{tmp}/c_{sigla}.parquet' (format parquet)""")
        os.remove(csv)

    # os maiores primeiro, para os trabalhadores terminarem juntos
    ordem = ["SP", "MG", "RS", "BA", "PR", "RJ"]
    for sigla, r in em_paralelo(um, ordem + ["BR"] + [u for u in UFS if u not in ordem], 4):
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

    def vale(ano, arquivos):
        lido = ant.get(f"lido_{ano}_em") or ant.get("consultado_em")
        return dias_desde(lido, hoje) < DIAS_VALIDADE[ano] and copiar_anterior(base_anterior, destino, arquivos)
    tmp = os.path.join(destino, "_arquivo")
    os.makedirs(tmp, exist_ok=True)
    resumo = {k: v for k, v in ant.items() if k != "sem_mudanca"} | {"consultado_em": hoje.isoformat(), "avisos": []}
    tem24, tem26 = ant.get("formato_2024") == FORMATO_2024 and vale("2024", ARQUIVOS_2024), ant.get("formato_2026") == FORMATO_2026 and vale("2026", ["votos_2026.parquet", "candidatos_2026.parquet"])
    for ano, tem in (("2024", tem24), ("2026", tem26)):
        resumo[f"lido_{ano}_em"] = (ant.get(f"lido_{ano}_em") or ant.get("consultado_em")) if tem else hoje.isoformat()
    if not tem24:
        prefeitos, vereadores, suplementares, com_votos, pref_votos = _eleitos_2024(duckdb.connect(), tmp, destino)
        resumo |= {"municipios_com_prefeito_eleito": prefeitos, "vereadores_2024": vereadores, "vereadores_com_votos": com_votos, "prefeitos_com_votos": pref_votos, "suplementares": suplementares,
                   "formato_2024": FORMATO_2024, "arquivo_2024_em": cabecalho(CAND_2024)[0]}
    if not tem26:
        linhas, municipios, eleitos, presid = _votos_2026(tmp, destino)
        resumo |= {"linhas_votos": linhas, "municipios_2026": municipios, "eleitos_2026": {str(k): v for k, v in eleitos.items()},
                   "formato_2026": FORMATO_2026,
                   "votos_presidente_1t": presid, "arquivo_2026_em": cabecalho(VOTOS_2026)[0]}
    shutil.rmtree(tmp, ignore_errors=True)
    log(f"  eleições: prefeito eleito em {resumo['municipios_com_prefeito_eleito']} municípios ({resumo['suplementares']} em eleição suplementar) e "
        f"{resumo['vereadores_2024']} vereadores de 2024, lidos em {resumo['lido_2024_em']}; votos de 2026 em {resumo['municipios_2026']} municípios, "
        f"lidos em {resumo['lido_2026_em']}")
    return resumo | ({"sem_mudanca": True} if tem24 and tem26 else {})
