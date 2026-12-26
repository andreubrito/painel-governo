"""Coletor do histórico eleitoral de cada município: prefeitos desde 2004 e votos do PT para presidente no 2º turno desde 2002 (TSE, dados abertos).

Serviços (cdn.tse.jus.br/estatistica/sead/odsele, testados em 26/12/2026):
  votacao_candidato_munzona/votacao_candidato_munzona_<ano>.zip     votos por candidato, município e zona: 2004 a 2020 (prefeito) e 2002 a 2022 (presidente)
  consulta_cand/consulta_cand_<ano>.zip                             candidaturas: 2004 a 2024 (prefeito e vice) e 2006 a 2022 (gerais)
  consulta_cand_complementar/consulta_cand_complementar_<ano>.zip   2020 e 2024: quem disse concorrer à reeleição (antes, a resposta está no próprio consulta_cand)

Pedido do André de 26/12/2026: "quem foi o prefeito e o partido na cidade desde 2004, uma espécie de histórico", e "a votação do PT pra
presidente nesse município no segundo turno desde 2002". Só contexto de ficha, com o resultado oficial. Os eleitos de 2024 e os votos de 2026
vêm da fonte `eleicoes`, que é relida.

O TSE diz quem foi eleito, não quem governou. Quando quem disputa a eleição seguinte já é o prefeito sem ter sido o eleito, as próprias
candidaturas mostram, e isso entra em `no_cargo.parquet`:
  o vice da chapa eleita que declarou a ocupação de prefeito, ou que disse concorrer à reeleição depois de o eleito se candidatar a outro cargo
  no meio do mandato (para isso ele teve de renunciar);
  quem não era o vice, ou o vice que disputou contra o próprio eleito, só com as duas marcas, a ocupação e a reeleição.
"Concorre à reeleição" sozinho não basta: há vice que marca sem ter assumido, ou por ter ficado só uns dias no cargo. Quem assumiu e não
se candidatou a prefeito na eleição seguinte não aparece: o arquivo não tem como mostrar.

Resultado antigo não muda: a leitura (cerca de 600 MB) se repete quando `FORMATO` muda ou a cada 180 dias, para pegar correção do TSE. CPF não é
lido, e o título de eleitor, que liga a mesma pessoa em duas eleições, some com os arquivos de trabalho.
"""
import datetime as dt
import os
import shutil

import duckdb

from .arquivos import copiar_anterior, dias_desde, extrair_do_zip, resumo_anterior
from .carreiras import _norm, _tenta
from .eleicoes import RAIZ, _ler
from .http import em_paralelo

MUNICIPAIS = (2004, 2008, 2012, 2016, 2020)      # a de 2024 vem da fonte `eleicoes`; aqui, dela só as candidaturas
PRESIDENCIAIS = (2002, 2006, 2010, 2014, 2018, 2022)
COMPLEMENTAR = (2020, 2024)
DIAS_VALIDADE = 180
FORMATO = 1                   # some 1 ao mudar o que se guarda ou a regra de quem chegou à eleição no cargo
ARQUIVOS = ["prefeitos.parquet", "no_cargo.parquet", "presidente_pt.parquet"]
TITULO = "case when regexp_matches(NR_TITULO_ELEITORAL_CANDIDATO, '^[0-9]{10,12}$') then lpad(NR_TITULO_ELEITORAL_CANDIDATO, 12, '0') end"
DATA = "strptime(DT_ELEICAO, '%d/%m/%Y')::date"
# a mesma eleição nos dois arquivos: em 2008 o de candidaturas traz o eleito do 2º turno com a data do 1º
JUNTAS = "{0}.ano = {1}.ano and {0}.suplementar = {1}.suplementar and (not {0}.suplementar or {0}.data = {1}.data)"
MESMA = "(a.titulo = b.titulo or a.chave = b.chave or jaro_winkler_similarity(a.chave, b.chave) > 0.95)"      # "Barboza" e "Barbosa"


def _con():
    con = duckdb.connect()
    con.execute("set threads=2; set preserve_insertion_order=false")
    return con


def _baixar(pasta, nome, membro, tmp):
    return extrair_do_zip(f"{RAIZ}/{pasta}/{nome}.zip", tmp, [membro])[membro]


def _votos_prefeito(ano, tmp):
    csv = _baixar("votacao_candidato_munzona", f"votacao_candidato_munzona_{ano}", f"votacao_candidato_munzona_{ano}_BRASIL.csv", tmp)
    # o arquivo chama a suplementar de "extraordinária" desde 2016: vale o código
    validos = "QT_VOTOS_NOMINAIS_VALIDOS" if ano >= 2016 else "QT_VOTOS_NOMINAIS"      # até 2014 só há a segunda coluna, que já traz os votos que valeram
    _tenta(_con(), csv, f"""copy (
        with c as (select lpad(SG_UE, 5, '0') as tse, {DATA} as data, cast(NR_TURNO as integer) as turno, NR_CANDIDATO as numero, NM_CANDIDATO as nome,
                          any_value(NM_URNA_CANDIDATO) as urna, any_value(SG_PARTIDO) as partido, any_value(DS_SIT_TOT_TURNO) as situacao,
                          bool_or(CD_TIPO_ELEICAO = '1') as suplementar, sum(cast({validos} as bigint))::bigint as votos
                   from {_ler(csv)} where CD_CARGO = '11' group by all)
        select {ano} as ano, *, sum(votos) over (partition by tse, data, turno)::bigint as total from c qualify situacao like 'ELEITO%'
        ) to '{tmp}/v{ano}.parquet' (format parquet)""")
    os.remove(csv)


def _candidatos_prefeito(ano, tmp):
    csv = _baixar("consulta_cand", f"consulta_cand_{ano}", f"consulta_cand_{ano}_BRASIL.csv", tmp)
    _tenta(_con(), csv, f"""copy (
        select {ano} as ano, lpad(SG_UE, 5, '0') as tse, cast(CD_CARGO as integer) as cargo, {DATA} as data, cast(NR_TURNO as integer) as turno, NR_CANDIDATO as numero,
               NM_CANDIDATO as nome, {_norm('NM_CANDIDATO')} as chave, NM_URNA_CANDIDATO as urna, SG_PARTIDO as partido, {TITULO} as titulo, SQ_CANDIDATO as sq,
               CD_SITUACAO_CANDIDATURA = '12' as apta, DS_SIT_TOT_TURNO as situacao, NM_TIPO_ELEICAO ilike '%suplementar%' as suplementar,
               DS_OCUPACAO in ('PREFEITO', 'PREFEITA/PREFEITO') as ocupacao, {"false" if ano in COMPLEMENTAR else "ST_REELEICAO = 'S'"} as reeleicao, CD_GENERO = '4' as mulher
        from {_ler(csv)} where CD_CARGO in ('11', '12')) to '{tmp}/c{ano}.parquet' (format parquet)""")
    os.remove(csv)


def _reeleicao(ano, tmp):
    csv = _baixar("consulta_cand_complementar", f"consulta_cand_complementar_{ano}", f"consulta_cand_complementar_{ano}_BRASIL.csv", tmp)
    _tenta(_con(), csv, f"copy (select {ano} as ano, SQ_CANDIDATO as sq from {_ler(csv)} where ST_REELEICAO = 'S') to '{tmp}/r{ano}.parquet' (format parquet)")
    os.remove(csv)


def _gerais(ano, tmp):
    csv = _baixar("consulta_cand", f"consulta_cand_{ano}", f"consulta_cand_{ano}_BRASIL.csv", tmp)
    _tenta(_con(), csv, f"copy (select distinct {ano} as ano, {TITULO} as titulo, {_norm('NM_CANDIDATO')} as chave from {_ler(csv)}) to '{tmp}/g{ano}.parquet' (format parquet)")
    os.remove(csv)


def _presidente(ano, tmp):
    """Votos do PT e de todos no 2º turno, por município. O exterior (`ZZ`) e o voto em trânsito de 2010 (`VT`), que não têm município, entram
    só no total do país, que é o que se confere com o resultado oficial."""
    csv = _baixar("votacao_candidato_munzona", f"votacao_candidato_munzona_{ano}", f"votacao_candidato_munzona_{ano}_BR.csv", tmp)
    validos = "QT_VOTOS_NOMINAIS_VALIDOS" if ano >= 2016 else "QT_VOTOS_NOMINAIS"
    _tenta(_con(), csv, f"""copy (
        select {ano} as ano, SG_UF as uf, lpad(CD_MUNICIPIO, 5, '0') as tse, coalesce(sum(cast({validos} as bigint)) filter (NR_CANDIDATO = '13'), 0)::bigint as votos,
               sum(cast({validos} as bigint))::bigint as total, any_value(NM_URNA_CANDIDATO) filter (NR_CANDIDATO = '13') as urna
        from {_ler(csv)} where CD_CARGO = '1' and NR_TURNO = '2' group by all) to '{tmp}/p{ano}.parquet' (format parquet)""")
    os.remove(csv)


def _eleitos(con, tmp, destino):
    """Tabela `e`: os eleitos de cada eleição, a de outubro e as suplementares. O arquivo de votos é a base; o de candidaturas completa as poucas que ele não traz."""
    con.execute(f"""create table e as
        select ano, tse, data, turno, suplementar, numero, nome, {_norm('nome')} as chave, urna, partido, votos, total from read_parquet('{tmp}/v*.parquet')""")
    con.execute(f"""insert into e select ano, tse, data, any_value(turno), any_value(suplementar), any_value(numero), any_value(nome), any_value(chave), any_value(urna), any_value(partido), null, null
        from c where cargo = 11 and ano <= 2020 and situacao like 'ELEITO%' and not exists (select 1 from e where e.tse = c.tse and {JUNTAS.format('e', 'c')})
        group by ano, tse, data having count(distinct chave) = 1""")
    # suplementar em que só o eleito tem voto e o TSE não traz a lista de candidatos (Coari, 2009): não dá para saber se faltam os outros, e o percentual não sai
    con.execute(f"update e set total = null where suplementar and votos = total and not exists (select 1 from c where c.cargo = 11 and c.tse = e.tse and {JUNTAS.format('e', 'c')})")
    con.execute(f"create table t as select e.*, (select any_value(c.titulo) from c where c.cargo = 11 and c.tse = e.tse and {JUNTAS.format('c', 'e')} and c.numero = e.numero and c.chave = e.chave) as titulo from e")
    con.execute(f"""copy (select ano, tse, data, turno, suplementar, nome, urna, partido, votos, total from e order by tse, data)
                    to '{destino}/prefeitos.parquet' (format parquet, compression zstd)""")


def _no_cargo(con, destino):
    """Quem disputou a eleição de outubro já como prefeito sem ser o eleito daquele mandato. A regra está no começo do arquivo."""
    con.execute("create table u as select * from t qualify row_number() over (partition by ano, tse order by data desc) = 1")      # o último eleito do mandato
    con.execute("""create table d as select ano - 4 as ano, tse, chave, any_value(nome) as nome, any_value(urna) as urna, any_value(partido) as partido, any_value(titulo) as titulo,
                          any_value(mulher) as mulher, bool_or(ocupacao) as ocupacao, bool_or(reeleicao or exists (select 1 from r where r.ano = c.ano and r.sq = c.sq)) as reeleicao
                   from c where cargo = 11 and not suplementar and ano > 2004 group by all""")
    con.execute(f"""create table x as select a.*,
            exists (select 1 from u join c b on b.cargo = 12 and b.apta and b.tse = u.tse and {JUNTAS.format('b', 'u')} and b.numero = u.numero where u.ano = a.ano and u.tse = a.tse and {MESMA}) as vice,
            exists (select 1 from u a2 join d b on b.ano = a2.ano and b.tse = a2.tse where a2.ano = a.ano and a2.tse = a.tse and {MESMA.replace('a.', 'a2.')}) as contra_o_eleito,
            exists (select 1 from u join g on g.ano = u.ano + 2 and u.data < make_date(u.ano + 2, 6, 1) and g.titulo = u.titulo and split_part(g.chave, ' ', 1) = split_part(u.chave, ' ', 1)
                    where u.ano = a.ano and u.tse = a.tse) as eleito_saiu
        from d a where (ocupacao or reeleicao) and not exists (select 1 from t b where b.ano = a.ano and b.tse = a.tse and {MESMA})""")
    con.execute(f"""copy (select ano, tse, nome, urna, partido, mulher, vice from x
        where (ocupacao and reeleicao) or (vice and not contra_o_eleito and (ocupacao or eleito_saiu))
        qualify count(*) over (partition by ano, tse) = 1 order by tse, ano) to '{destino}/no_cargo.parquet' (format parquet, compression zstd)""")


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    ant = resumo_anterior(base_anterior)
    if ant.get("formato") == FORMATO and dias_desde(ant.get("lido_em"), hoje) < DIAS_VALIDADE and copiar_anterior(base_anterior, destino, ARQUIVOS):
        log(f"  histórico: vale a leitura de {ant['lido_em']}")
        return ant | {"consultado_em": hoje.isoformat(), "sem_mudanca": True}
    tmp = os.path.join(destino, "_arquivo")
    os.makedirs(tmp, exist_ok=True)
    # os maiores primeiro, para os trabalhadores terminarem juntos
    tarefas = [(_candidatos_prefeito, a) for a in (2016, 2012, 2020, 2024, 2004, 2008)] + [(_votos_prefeito, a) for a in reversed(MUNICIPAIS)]
    tarefas += [(_reeleicao, a) for a in COMPLEMENTAR] + [(_gerais, a) for a in range(2006, 2023, 4)] + [(_presidente, a) for a in PRESIDENCIAIS]
    for _, r in em_paralelo(lambda t: t[0](t[1], tmp), tarefas, 3):
        if isinstance(r, Exception):
            raise r
    con = duckdb.connect()
    for tabela in "crg":
        con.execute(f"create table {tabela} as select * from read_parquet('{tmp}/{tabela}*.parquet')")
    _eleitos(con, tmp, destino)
    _no_cargo(con, destino)
    con.execute(f"create table p as select * from read_parquet('{tmp}/p*.parquet')")
    con.execute(f"copy (select ano, tse, votos, total from p where uf not in ('ZZ', 'VT') and total > 0 order by tse, ano) to '{destino}/presidente_pt.parquet' (format parquet, compression zstd)")
    pt = {str(a): {"nome": urna, "votos": v, "total": t, "municipios": n} for a, urna, v, t, n in con.execute(
        "select ano, any_value(urna), sum(votos)::bigint, sum(total)::bigint, count(distinct tse) filter (uf not in ('ZZ', 'VT') and total > 0) from p group by 1 order by 1").fetchall()}
    eleitos = {str(a): [n, s] for a, n, s in con.execute("select ano, count(distinct tse) filter (not suplementar), count(*) filter (suplementar) from e group by 1 order by 1").fetchall()}
    chegaram = {str(a): n for a, n in con.execute(f"select ano, count(*) from read_parquet('{destino}/no_cargo.parquet') group by 1 order by 1").fetchall()}
    repetidos = con.execute("select count(*) from (select 1 from e group by tse, data having count(*) > 1)").fetchone()[0]
    con.close()
    shutil.rmtree(tmp, ignore_errors=True)
    log(f"  histórico: eleitos em {', '.join(f'{a}: {n} municípios' for a, (n, _) in eleitos.items())}; {sum(chegaram.values())} chegaram à eleição seguinte no cargo sem ter sido eleitos; "
        f"PT no 2º turno de {', '.join(pt)}")
    return {"formato": FORMATO, "lido_em": hoje.isoformat(), "consultado_em": hoje.isoformat(), "prefeitos": eleitos, "chegaram_no_cargo": chegaram, "dois_eleitos_no_dia": repetidos, "pt": pt}
