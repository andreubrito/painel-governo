"""Coletor das candidaturas e dos cargos de cada parlamentar, para o histórico que aparece embaixo da foto.

Serviços (testados em 23/12/2026):
  cdn.tse.jus.br/estatistica/sead/odsele/consulta_cand/consulta_cand_<ano>.zip                             candidaturas, de 1994 a 2026
  cdn.tse.jus.br/estatistica/sead/odsele/votacao_candidato_munzona/votacao_candidato_munzona_<ano>.zip     votos de cada uma
  dadosabertos.camara.leg.br/api/v2/deputados/<id>/mandatosExternos e /ocupacoes                           cargos informados à Câmara

Resultado de eleição passada não muda. A primeira leitura percorre os 17 arquivos (cerca de 2 GB, um ano por vez, sem guardar) e
depois só há leitura nova quando entra parlamentar que ainda não foi lido, no máximo uma vez por semana. Os votos vêm da eleição mais
nova para a mais antiga; o que passar do prazo da rodada fica em pendente.parquet e entra na seguinte, e até lá a eleição aparece sem os votos.

Como se liga a pessoa: o nome civil e a data de nascimento do cadastro da Casa apontam o título de eleitor nas candidaturas recentes, e o
título acha as antigas, mesmo com outro nome. Nos anos em que o TSE não publica o título (1994, 1996 e 2018), vale o nome civil idêntico com a
mesma data de nascimento ou no mesmo estado. Título e CPF são usados só na leitura e não ficam guardados.
"""
import datetime as dt
import json
import os
import re
import shutil
import time

import duckdb

from .arquivos import copiar_anterior, dias_desde, extrair_do_zip, resumo_anterior
from .eleicoes import RAIZ, _ler
from .http import em_paralelo, gravar_json, json_de, resta_do_prazo

ANOS = range(1994, 2027, 2)
CAMARA = "https://dadosabertos.camara.leg.br/api/v2/deputados"
ESPERA_DIAS = 7               # parlamentar novo entra na próxima leitura, no máximo uma por semana
CARGOS_VALIDADE = 60          # dias até perguntar de novo os cargos à Câmara
CARGOS_POR_VEZ = 40
SEGUNDOS = int(os.environ.get("PAINEL_CARREIRAS_SEGUNDOS", "900"))   # para os votos; o ano que já começou vai até o fim
LIGADAS = "pid, ano, turno, ue, uf, lugar, cargo, numero, partido, situacao, suplementar, sq"
CAMPOS = "pid, ano, turno, cargo, lugar, uf, partido, situacao, votos, suplementar"


def _tenta(con, csv, sql):
    """Alguns arquivos antigos trazem bytes de controle que não existem em latin-1 e o leitor recusa: viram espaço, e a leitura se repete."""
    try:
        return con.execute(sql)
    except duckdb.InvalidInputException as e:
        if "latin-1" not in str(e):
            raise
    tabela = bytes(32 if 0x7F <= b <= 0x9F else b for b in range(256))
    with open(csv, "rb") as f, open(csv + ".limpo", "wb") as g:
        while parte := f.read(16 << 20):
            g.write(parte.translate(tabela))
    os.replace(csv + ".limpo", csv)
    return con.execute(sql)


def _norm(c):
    return f"trim(regexp_replace(upper(strip_accents({c})), '[^A-Z ]+', ' ', 'g'))"


def _lugar(ano):
    """Onde se disputa: o município nas eleições municipais e o estado (ou o Brasil) nas gerais. Em 2002 e 2010 o arquivo de votos traz o
    município da apuração no lugar do estado, por isso nas gerais o lugar sai do cargo e da UF, igual nos dois arquivos."""
    return "SG_UE" if ano % 4 == 0 else "case when upper(DS_CARGO) like '%PRESIDENTE' then 'BR' else SG_UF end"


def pessoas(base):
    """[(id, nome civil, nascimento, uf)] de quem exerceu mandato nesta legislatura, do último cadastro das duas Casas."""
    saida = []
    con = duckdb.connect()
    atuais = os.path.join(base, "camara", "deputados_legislatura.json")
    if os.path.exists(atuais):
        with open(atuais, encoding="utf-8") as f:
            deps = {str(d["id"]): d.get("siglaUf") for d in json.load(f)}
        for uri, nome, nasc in con.execute(f"select uri, nomeCivil, dataNascimento from read_parquet('{base}/camara/cadastro.parquet')").fetchall():
            i = uri.rsplit("/", 1)[-1]
            if i in deps and nome:
                saida.append((f"camara-{i}", nome, (nasc or "")[:10] or None, deps[i]))
    sen = os.path.join(base, "senado", "senadores_legislaturas.json")
    if os.path.exists(sen):
        with open(sen, encoding="utf-8") as f:
            for s in json.load(f):
                ip, md = s["IdentificacaoParlamentar"], (s.get("Mandatos") or {}).get("Mandato") or []
                md = md if isinstance(md, list) else [md]
                nome = ip.get("NomeCompletoParlamentar")
                if nome:
                    saida.append((f"senado-{ip['CodigoParlamentar']}", nome, None, (md[0].get("UfParlamentar") if md else None) or ip.get("UfParlamentar")))
    return saida


def _candidaturas(con, tmp, log):
    """Tabela `c` com todas as candidaturas de todos os anos, só com o que serve para ligar e mostrar."""
    con.execute("""create table c(ano integer, turno integer, ue varchar, uf varchar, lugar varchar, cargo varchar, numero varchar, nome varchar, nasc date,
                                  titulo varchar, partido varchar, situacao varchar, suplementar boolean, sq varchar)""")
    for ano in ANOS:
        nome = f"consulta_cand_{ano}_BRASIL.csv"
        csv = extrair_do_zip(f"{RAIZ}/consulta_cand/consulta_cand_{ano}.zip", tmp, [nome])[nome]
        _tenta(con, csv, f"""insert into c select {ano}, try_cast(NR_TURNO as integer), {_lugar(ano)}, SG_UF, NM_UE, {_norm('DS_CARGO')}, NR_CANDIDATO, {_norm('NM_CANDIDATO')},
                        try_strptime(DT_NASCIMENTO, '%d/%m/%Y')::date, case when regexp_matches(NR_TITULO_ELEITORAL_CANDIDATO, '^[0-9]{{10,12}}$') then lpad(NR_TITULO_ELEITORAL_CANDIDATO, 12, '0') end,
                        SG_PARTIDO, DS_SIT_TOT_TURNO, NM_TIPO_ELEICAO ilike '%suplementar%', SQ_CANDIDATO from {_ler(csv)}""")
        os.remove(csv)
    log(f"  carreiras: {con.execute('select count(*) from c').fetchone()[0]} candidaturas de {ANOS[0]} a {ANOS[-1]} lidas")


def _ligar(con, gente):
    """Tabela `l`: as candidaturas de cada pessoa."""
    con.execute("create table g(pid varchar, nome varchar, nasc date, uf varchar)")
    con.executemany(f"insert into g select ?, {_norm('?')}, try_cast(? as date), ?", gente)
    con.execute("""create table tit as
        with a as (select distinct g.pid, c.titulo from g join c on c.nome = g.nome and c.titulo is not null
                   where (g.nasc is not null and c.nasc = g.nasc) or (g.nasc is null and c.uf in (g.uf, 'BR') and c.ano >= 2010
                          and (c.cargo like '%SENADOR' or c.cargo like '%SUPLENTE' or c.cargo like 'DEPUTADO%' or c.cargo like '%GOVERNADOR')))
        select titulo, any_value(pid) as pid from a group by 1 having count(distinct pid) = 1""")
    # todos os nomes e datas de nascimento que a pessoa já usou, para os anos sem título
    con.execute("create table nomes as select distinct tit.pid, c.nome, c.nasc from tit join c using (titulo) union select pid, nome, nasc from g")
    con.execute("""create table l as
        select distinct tit.pid, c.* from c join tit using (titulo)
        union
        select distinct n.pid, c.* from c join nomes n on n.nome = c.nome join g on g.pid = n.pid
        where c.titulo is null and (c.nasc = n.nasc or (c.nasc is null and c.uf in (g.uf, 'BR')))""")


def _votos(con, tmp, fim, log, de_2026=None):
    """Tabela `v`: votos das candidaturas de `l`. A chave é o número na urna, que só um candidato tem em cada cargo, lugar e turno.
    Os de 2026 vêm do que o coletor de eleições já leu (o arquivo tem 2 GB). Devolve os anos que ficaram para a próxima rodada."""
    con.execute("create table v(ano integer, turno integer, ue varchar, cargo varchar, numero varchar, votos bigint)")
    anos = [a for a, in con.execute("select distinct ano from l order by 1 desc").fetchall()]
    for i, ano in enumerate(anos):
        if i and time.time() > fim:
            log(f"  carreiras: votos lidos até {anos[i - 1]}; {len(anos) - i} eleições ficam para a próxima rodada")
            return anos[i:]
        if ano == 2026 and de_2026 and os.path.exists(de_2026):
            con.execute(f"insert into v select distinct 2026, l.turno, l.ue, l.cargo, l.numero, coalesce(nullif(e.votos, 0), e.nominais) from l join read_parquet('{de_2026}') e on e.sq = l.sq and e.turno = l.turno where l.ano = 2026")
            continue
        nome = f"votacao_candidato_munzona_{ano}_BRASIL.csv"
        csv = extrair_do_zip(f"{RAIZ}/votacao_candidato_munzona/votacao_candidato_munzona_{ano}.zip", tmp, [nome])[nome]
        with open(csv, "rb") as f:
            cols = f.readline()
        validos = "coalesce(nullif(try_cast(QT_VOTOS_NOMINAIS_VALIDOS as bigint), 0), try_cast(QT_VOTOS_NOMINAIS as bigint))" if b"QT_VOTOS_NOMINAIS_VALIDOS" in cols else "try_cast(QT_VOTOS_NOMINAIS as bigint)"
        _tenta(con, csv, f"""insert into v select {ano}, try_cast(NR_TURNO as integer) as t, {_lugar(ano)} as lg, {_norm('DS_CARGO')} as cg, NR_CANDIDATO, sum({validos})
                        from {_ler(csv)} where NR_CANDIDATO in (select numero from l where ano = {ano}) and lg in (select ue from l where ano = {ano}) group by all""")
        os.remove(csv)
    log(f"  carreiras: votos de {con.execute('select count(*) from l').fetchone()[0]} candidaturas conferidos")
    return []


def _gravar(con, destino, tem, faltam, trocar):
    """Junta `l` e `v` ao que já havia: uma linha por eleição, a do último turno disputado. Quando o TSE
    traz dois registros da mesma disputa, um anulado (#NULO) e um com resultado, vale o que tem resultado. Os anos sem voto lido vão para pendente.parquet."""
    lista = ", ".join(map(str, faltam)) or "0"
    con.execute("""create table novas as select l.pid, l.ano, l.turno, l.cargo, l.lugar, l.uf, l.partido, l.situacao, v.votos, l.suplementar
                    from l left join v using (ano, turno, ue, cargo, numero)
                    qualify row_number() over (partition by l.pid, l.ano, l.cargo, l.ue, l.suplementar
                                               order by coalesce(starts_with(l.situacao, '#'), true), l.turno desc, v.votos desc nulls last, l.sq desc) = 1""")
    velhas = f"union all select {CAMPOS} from read_parquet('{destino}/candidaturas.parquet')" if tem else ""
    if trocar:   # as pendentes já estavam na lista, sem os votos
        velhas += " as a where not exists (select 1 from novas b where b.pid = a.pid and b.ano = a.ano)"
    con.execute(f"copy (select {CAMPOS} from novas {velhas} order by pid, ano, cargo) to '{destino}/novo.parquet' (format parquet, compression zstd)")
    os.replace(f"{destino}/novo.parquet", f"{destino}/candidaturas.parquet")
    pendente = os.path.join(destino, "pendente.parquet")
    if faltam:
        con.execute(f"copy (select {LIGADAS} from l where ano in ({lista})) to '{destino}/novo.parquet' (format parquet, compression zstd)")
        os.replace(f"{destino}/novo.parquet", pendente)
    elif os.path.exists(pendente):
        os.remove(pendente)


def _cargos(gente, anterior, hoje, log):
    """Mandatos fora da Câmara e ocupações que o deputado informou à Casa."""
    guardado = {k: v for k, v in anterior.items() if k in {p for p, *_ in gente}}
    ids = [p for p, *_ in gente if p.startswith("camara-")]
    novos = [p for p in ids if p not in guardado]
    velhos = sorted((p for p in ids if p in guardado and dias_desde(guardado[p].get("em"), hoje) > CARGOS_VALIDADE), key=lambda p: guardado[p]["em"])[:CARGOS_POR_VEZ]

    def um(pid):
        u = f"{CAMARA}/{pid.split('-')[1]}"
        m, o = (json_de(f"{u}/{k}", tentativas=4)["dados"] for k in ("mandatosExternos", "ocupacoes"))
        limpa = lambda x: re.sub(r"\s+", " ", str(x)).strip() if x else None
        return {"em": hoje.isoformat(),
                "mandatos": [[limpa(x.get("cargo")), limpa(x.get("municipio")), x.get("siglaUf"), limpa(x.get("anoInicio")), limpa(x.get("anoFim")), limpa(x.get("siglaPartidoEleicao"))] for x in m if x.get("cargo")],
                "ocupacoes": [[limpa(x.get("titulo")), limpa(x.get("entidade")), limpa(x.get("entidadeUF")), x.get("anoInicio"), x.get("anoFim")] for x in o if x.get("titulo")]}
    falhas = 0
    for pid, r in em_paralelo(um, novos + velhos, 6):
        if isinstance(r, Exception):
            falhas += 1
        else:
            guardado[pid] = r
    if falhas and falhas > len(novos + velhos) / 2:
        raise RuntimeError(f"cargos: {falhas} de {len(novos + velhos)} consultas à Câmara falharam")
    log(f"  carreiras: cargos de {len(guardado)} deputados, {len(novos + velhos) - falhas} consultados agora" + (f", {falhas} falhas" if falhas else ""))
    return guardado


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    ant = resumo_anterior(base_anterior)
    gente = pessoas(os.path.dirname(base_anterior or destino))
    if not gente:
        raise RuntimeError("cadastro da Câmara e do Senado ainda não coletado")
    tem = copiar_anterior(base_anterior, destino, ["candidaturas.parquet", "cargos.json"])
    lidos = set(ant.get("lidos") or []) if tem else set()
    novos = [p for p in gente if p[0] not in lidos]
    pendente = tem and copiar_anterior(base_anterior, destino, ["pendente.parquet"])
    ler = not pendente and bool(novos) and (not tem or dias_desde(ant.get("lido_em"), hoje) >= ESPERA_DIAS)
    sem_votos = []
    if pendente or ler:
        tmp = os.path.join(destino, "_arquivo")
        os.makedirs(tmp, exist_ok=True)
        con = duckdb.connect()
        con.execute("set preserve_insertion_order=false")
        if pendente:
            con.execute(f"create table l as select * from read_parquet('{destino}/pendente.parquet')")
        else:
            _candidaturas(con, tmp, log)
            _ligar(con, novos)
            lidos |= {p[0] for p in novos}
        resta = resta_do_prazo()
        sem_votos = _votos(con, tmp, time.time() + min(SEGUNDOS, SEGUNDOS if resta is None else resta - 240), log,
                           os.path.join(os.path.dirname(base_anterior or destino), "eleicoes", "candidatos_2026.parquet"))
        _gravar(con, destino, tem, sem_votos, bool(pendente))
        shutil.rmtree(tmp, ignore_errors=True)
    anterior = {}
    if tem:
        with open(os.path.join(destino, "cargos.json"), encoding="utf-8") as f:
            anterior = json.load(f)
    cargos = _cargos(gente, anterior, hoje, log)
    gravar_json(os.path.join(destino, "cargos.json"), cargos)
    n, com = duckdb.connect().execute(f"select count(*), count(distinct pid) from read_parquet('{destino}/candidaturas.parquet')").fetchone()
    log(f"  carreiras: {n} candidaturas de {com} parlamentares, {len(lidos)} procurados")
    return {"candidaturas": n, "parlamentares": com, "procurados": len(lidos), "cargos": len(cargos), "lidos": sorted(lidos), "sem_votos": sem_votos,
            "lido_em": hoje.isoformat() if ler else ant.get("lido_em"), "consultado_em": hoje.isoformat()}
