"""Coletor do que o TSE sabe dos prefeitos depois da eleição: quem foi eleito, quem saiu para concorrer em 2026 e quem dirige partido hoje.

Serviços (cdn.tse.jus.br/estatistica/sead/odsele, testados em 22/12/2026):
  consulta_cand/consulta_cand_2024.zip             prefeitos e vices eleitos, com as eleições suplementares feitas depois
  consulta_cand/consulta_cand_2026.zip             candidatos de 2026
  orgao_partidario/orgao_partidario.zip            dirigentes dos partidos, no país, nos estados e nos municípios (220 MB)

Prefeito que concorre a outro cargo renuncia até seis meses antes da eleição (Constituição, art. 14, § 6º): quem aparece
candidato a outro cargo em 2026 deixou a prefeitura. O partido atual sai do cargo de direção: o TSE não publica mais a lista
de filiados com nome, mas publica os dirigentes, e boa parte dos prefeitos dirige o partido na própria cidade.

As três listas se ligam pelo título de eleitor, que não sai da coleta: ficam gravados nome, partido, datas e o número público de cada
candidatura (SQ_CANDIDATO), que não identifica documento nenhum e é a chave dos outros arquivos do TSE (votos, bens, foto).

Grava também candidaturas.parquet: cada candidato a prefeito, vice e vereador de 2024 e, quando ele concorreu de novo depois (suplementar ou
2026), a última candidatura. Quem procura a de cada prefeito em exercício é tratamento/candidaturas.py.
O dado anterior vale por uma semana (`DIAS_VALIDADE`), porque o arquivo de dirigentes é refeito aos domingos.
"""
import csv
import datetime as dt
import io
import os
import shutil
import zipfile
from concurrent.futures import ProcessPoolExecutor

import duckdb

from .arquivos import cabecalho, copiar_anterior, dias_desde, resumo_anterior
from .http import baixar_arquivo, gravar_json

RAIZ = "https://cdn.tse.jus.br/estatistica/sead/odsele"
CAND_2024 = f"{RAIZ}/consulta_cand/consulta_cand_2024.zip"
CAND_2026 = f"{RAIZ}/consulta_cand/consulta_cand_2026.zip"
ORGAOS = f"{RAIZ}/orgao_partidario/orgao_partidario.zip"
DIAS_VALIDADE = 7
FORMATO = 2           # muda quando o que se guarda muda: o dado anterior no formato velho não serve (2: candidaturas.parquet)
# Cargos de 2026 que obrigam o prefeito a renunciar (todos os outros cargos em disputa)
SEM_TITULO = ("", "-1", "-4", "#NULO", "#NULO#", "#NE", "#NE#")


def data_iso(s):
    try:
        return dt.datetime.strptime((s or "").strip()[:10], "%d/%m/%Y").date().isoformat()
    except ValueError:
        return None


def titulo(s):
    s = (s or "").strip()
    return None if s in SEM_TITULO else s.zfill(12)


def _linhas(zipf, nome):
    with zipfile.ZipFile(zipf) as z, z.open(nome) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, "latin-1", newline=""), delimiter=";")


def _nacional(zipf):
    with zipfile.ZipFile(zipf) as z:
        return next(n for n in z.namelist() if n.endswith("_BRASIL.csv"))


def eleitos(linhas):
    """({código TSE: {"prefeito": pessoa, "vice": pessoa}} da última eleição com eleito em cada município,
    {código TSE: [[nome, nome de urna, partido, data]]} dos candidatos onde o arquivo não traz eleito, por candidatura em julgamento)"""
    por, disputa = {}, {}
    for r in linhas:
        if r["CD_CARGO"] not in ("11", "12"):
            continue
        if not r["DS_SIT_TOT_TURNO"].startswith("ELEITO"):
            disputa.setdefault(r["SG_UE"].zfill(5), []).append([r["NM_CANDIDATO"].strip(), r["NM_URNA_CANDIDATO"].strip(), r["SG_PARTIDO"].strip(), data_iso(r["DT_ELEICAO"])])
            continue
        papel = "prefeito" if r["CD_CARGO"] == "11" else "vice"
        p = {"nome": r["NM_CANDIDATO"].strip(), "urna": r["NM_URNA_CANDIDATO"].strip(), "partido": r["SG_PARTIDO"].strip(),
             "data": data_iso(r["DT_ELEICAO"]), "suplementar": "SUPLEMENTAR" in r["NM_TIPO_ELEICAO"].upper(),
             "_titulo": titulo(r["NR_TITULO_ELEITORAL_CANDIDATO"])}
        m = por.setdefault(r["SG_UE"].zfill(5), {})
        if papel not in m or (p["data"] or "") > (m[papel]["data"] or ""):
            m[papel] = p
    for m in por.values():   # suplementar só para prefeito não acontece: a chapa é uma só; vice de outra data não vale
        if "vice" in m and "prefeito" in m and m["vice"]["data"] != m["prefeito"]["data"] and m["prefeito"]["suplementar"]:
            del m["vice"]
    return por, {k: v for k, v in disputa.items() if "prefeito" not in por.get(k, {})}


def candidaturas(arquivos, destino):
    """Grava em `destino` os candidatos municipais de 2024 com a última candidatura de cada um (colunas u_*, vazias quando é a própria).

    `arquivos`: os .csv de candidatos. O ano é o do arquivo do TSE: eleição suplementar feita em 2025 ou 2026 está no de 2024.
    Na mesma data vale a que elegeu; sem ela, a que não foi anulada (quem trocou de cargo antes da eleição tem dois registros)."""
    con = duckdb.connect()
    con.execute(f"""create table c as select distinct cast(ANO_ELEICAO as integer) as ano, lpad(SG_UE, 5, '0') as tse, cast(CD_CARGO as integer) as cargo,
            SQ_CANDIDATO as sq, trim(NM_CANDIDATO) as nome, trim(NM_URNA_CANDIDATO) as urna, strptime(DT_ELEICAO, '%d/%m/%Y')::date as data,
            DS_SIT_TOT_TURNO like 'ELEITO%' as eleito, DS_SIT_TOT_TURNO like '#%' as nula, CD_GENERO = '4' as mulher,
            case when regexp_full_match(trim(NR_TITULO_ELEITORAL_CANDIDATO), '[0-9]{{8,}}') then lpad(trim(NR_TITULO_ELEITORAL_CANDIDATO), 12, '0') end as titulo
        from read_csv({arquivos!r}, delim=';', header=true, all_varchar=true, quote='"', encoding='latin-1', union_by_name=true)""")
    con.execute(f"""copy (
        with u as (select * from c where titulo is not null qualify row_number() over (partition by titulo order by data desc, eleito desc, nula, sq desc) = 1)
        select c.tse, c.cargo, c.eleito, c.nome, c.urna, c.mulher, c.ano, c.sq, c.data,
               case when u.sq <> c.sq then u.sq end as u_sq, case when u.sq <> c.sq then u.ano end as u_ano, case when u.sq <> c.sq then u.cargo end as u_cargo,
               case when u.sq <> c.sq then u.data end as u_data, case when u.sq <> c.sq then u.nome end as u_nome
        from c left join u using (titulo) where c.cargo in (11, 12, 13)
        qualify row_number() over (partition by c.sq order by c.data desc, c.eleito desc) = 1
        order by c.tse, c.cargo, c.nome, c.sq) to '{destino}' (format parquet, compression zstd)""")
    return con.execute(f"select count(*) from read_parquet('{destino}')").fetchone()[0]


def _dirigentes(args):
    """Dirigentes em exercício, de órgãos em vigor, cujo título está na lista. Telefone, e-mail e endereço nem são lidos."""
    zipf, nome, procurados = args
    saida = []
    with zipfile.ZipFile(zipf) as z, z.open(nome) as f:
        r = csv.reader(io.TextIOWrapper(f, "latin-1", newline=""), delimiter=";")
        col = {c: i for i, c in enumerate(next(r))}
        t, s1, s2 = col["NR_TITULO_ELEITORAL_MEMBRO"], col["DS_SITU_EXERC_MEMBRO"], col["DS_SITU_EXERC_ORGAO_PARTIDARIO"]
        campos = [col[c] for c in ("SG_PARTIDO", "DS_TIPO_ABRANGENCIA", "DS_CARGO_MEMBRO", "DT_INICIO_EXERCICIO_MEMBRO")]
        lidas = 0
        for x in r:
            lidas += 1
            if x[s1] == "VIGENTE" and x[s2] == "VIGENTE" and titulo(x[t]) in procurados:
                saida.append((titulo(x[t]), *[x[i].strip() for i in campos]))
    return lidas, saida


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    ant = resumo_anterior(base_anterior)
    if ant.get("municipios") and ant.get("formato") == FORMATO and dias_desde(ant.get("consultado_em"), hoje) < DIAS_VALIDADE and copiar_anterior(base_anterior, destino):
        log(f"  prefeitos no TSE: arquivos lidos em {ant['consultado_em']}; o dado vale por {DIAS_VALIDADE} dias")
        return ant | {"sem_mudanca": True}
    tmp = os.path.join(destino, "_arquivo")
    os.makedirs(tmp, exist_ok=True)
    z24, z26, zorg = (os.path.join(tmp, n) for n in ("c24.zip", "c26.zip", "org.zip"))
    baixar_arquivo(CAND_2024, z24, tempo=600)
    baixar_arquivo(CAND_2026, z26, tempo=600)
    baixar_arquivo(ORGAOS, zorg, tempo=600)
    por, sem_eleito = eleitos(_linhas(z24, _nacional(z24)))
    pessoas = {p["_titulo"]: p for m in por.values() for p in m.values() if p["_titulo"]}

    for r in _linhas(z26, _nacional(z26)):
        p = pessoas.get(titulo(r["NR_TITULO_ELEITORAL_CANDIDATO"]))
        if p is not None:
            p["cand_2026"] = {"cargo": r["DS_CARGO"].strip().capitalize(), "uf": r["SG_UF"], "partido": r["SG_PARTIDO"].strip(),
                              "situacao": r["DS_SIT_TOT_TURNO"].strip().capitalize()}

    csvs = []
    for zipf in (z24, z26):
        with zipfile.ZipFile(zipf) as z:
            csvs.append(z.extract(_nacional(zipf), tmp))
    candidatos = candidaturas(csvs, os.path.join(destino, "candidaturas.parquet"))
    for c in csvs:
        os.remove(c)

    with zipfile.ZipFile(zorg) as z:
        csvs = sorted((i for i in z.infolist() if i.filename.endswith(".csv") and "BRASIL" not in i.filename), key=lambda i: -i.file_size)
        csvs = [i.filename for i in csvs] or [i.filename for i in z.infolist() if i.filename.endswith(".csv")]
    lidas, dirigentes = 0, 0
    with ProcessPoolExecutor(os.cpu_count() or 2) as ex:
        for n, achados in ex.map(_dirigentes, [(zorg, c, frozenset(pessoas)) for c in csvs]):
            lidas += n
            for tit, partido, abrangencia, cargo, inicio in achados:
                dirigentes += 1
                pessoas[tit].setdefault("direcao", []).append([data_iso(inicio), partido, abrangencia.capitalize(), cargo.capitalize()])
    for p in pessoas.values():
        if "direcao" in p:
            p["direcao"].sort(key=lambda d: d[0] or "", reverse=True)
            p["direcao"] = p["direcao"][:4]
    for m in por.values():
        for p in m.values():
            p.pop("_titulo")
    gravar_json(os.path.join(destino, "eleitos.json"), por)
    gravar_json(os.path.join(destino, "candidatos.json"), sem_eleito)
    prefeitos = [m["prefeito"] for m in por.values() if "prefeito" in m]
    resumo = {"municipios": len(prefeitos), "suplementares": sum(p["suplementar"] for p in prefeitos),
              "concorreram_2026": sum("cand_2026" in p for p in prefeitos), "dirigentes": sum("direcao" in p for p in prefeitos),
              "candidaturas": candidatos, "formato": FORMATO, "linhas_orgaos": lidas, "arquivo_orgaos_em": cabecalho(ORGAOS)[0], "consultado_em": hoje.isoformat(), "avisos": []}
    shutil.rmtree(tmp, ignore_errors=True)
    log(f"  prefeitos no TSE: {resumo['municipios']} eleitos ({resumo['suplementares']} em suplementar); {resumo['concorreram_2026']} concorreram em 2026; "
        f"{resumo['dirigentes']} dirigem partido hoje")
    return resumo
