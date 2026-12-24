"""Coletor das candidaturas e dos cargos de cada parlamentar, para o histórico que aparece embaixo da foto.

Serviços (testados em 23/12/2026):
  cdn.tse.jus.br/estatistica/sead/odsele/consulta_cand/consulta_cand_<ano>.zip                             candidaturas, de 1994 a 2026
  cdn.tse.jus.br/estatistica/sead/odsele/votacao_candidato_munzona/votacao_candidato_munzona_<ano>.zip     votos de cada uma
  dadosabertos.camara.leg.br/api/v2/deputados/<id>/mandatosExternos e /ocupacoes                           cargos informados à Câmara

Resultado de eleição passada não muda. A primeira leitura percorre os 17 arquivos (cerca de 2 GB, um ano por vez, sem guardar) e
depois só há leitura nova quando entra parlamentar que ainda não foi lido, no máximo uma vez por semana. Os votos vêm da eleição mais
nova para a mais antiga; o que passar do prazo da rodada fica em pendente.parquet e entra na seguinte, e até lá a eleição aparece sem os votos.

Como se liga a pessoa: o nome civil e a data de nascimento do cadastro da Casa apontam o título de eleitor nas candidaturas recentes, e o
título acha as antigas, mesmo com outro nome. Quando a Câmara abrevia ou troca o nome ("Pedro Henrique de A. L. C. Campos"), vale quem
disputou a vaga de deputado federal no mesmo estado, com o mesmo primeiro nome e a mesma data de nascimento, se só houver um. Nos anos em
que o TSE não publica o título (1994 e 1996), vale o nome civil idêntico com a mesma data de nascimento; sem a data, no mesmo estado, se
ninguém mais de lá se candidatou com esse nome ou se o partido é um dos que a pessoa teve. Título e CPF são usados só na leitura e não ficam
guardados.

Em 24/12/2026 a regra mudou (`FORMATO` 2). Quem está nas duas listas, como deputado de hoje e senador de antes, perdia o histórico (a
Gleisi e a Lídice da Mata ficavam sem nenhum, o Aécio só com 1994), 10 candidaturas de 1996 eram de pessoas de mesmo nome e uma de 2002, de
quem tem no arquivo do TSE o título de outro. Quando a regra muda, todos são ligados de novo e os votos já lidos continuam valendo.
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
from .http import em_paralelo, gravar_json, json_de, porque, resta_do_prazo

ANOS = range(1994, 2027, 2)
CAMARA = "https://dadosabertos.camara.leg.br/api/v2/deputados"
ESPERA_DIAS = 7               # parlamentar novo entra na próxima leitura, no máximo uma por semana
CARGOS_VALIDADE = 60          # dias até perguntar de novo os cargos à Câmara
CARGOS_POR_VEZ = 40
FORMATO = 2                   # some 1 ao mudar a regra que liga a pessoa às candidaturas
SEGUNDOS = int(os.environ.get("PAINEL_CARREIRAS_SEGUNDOS", "900"))   # para os votos; o ano que já começou vai até o fim
LIGADAS = "pid, ano, turno, ue, uf, lugar, cargo, numero, partido, situacao, suplementar, sq"
CAMPOS = "pid, ano, turno, cargo, lugar, uf, partido, situacao, votos, suplementar"
# a votação é da chapa (vice e suplente não têm voto próprio), e quem não chegou à urna não tem votos para ler
TEM_VOTO = "cargo not like 'VICE%' and cargo not like 'SUPLENTE%' and not coalesce(starts_with(situacao, '#'), true)"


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
    return f"trim(regexp_replace(upper(strip_accents({c})), '[^A-Z]+', ' ', 'g'))"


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
    con.execute("""create table a as select distinct g.pid, g.nome, c.titulo from g join c on c.nome = g.nome and c.titulo is not null
                   where (g.nasc is not null and c.nasc = g.nasc) or (g.nasc is null and c.uf in (g.uf, 'BR') and c.ano >= 2010
                          and (c.cargo like '%SENADOR' or c.cargo like '%SUPLENTE' or c.cargo like 'DEPUTADO%' or c.cargo like '%GOVERNADOR'))""")
    # o mesmo título em duas fichas é a mesma pessoa, na Câmara e no Senado, se o nome é o mesmo
    con.execute("""create table tit as select titulo, pid from a where titulo in (select titulo from a group by 1 having count(distinct nome) = 1)
        union all
        select any_value(c.titulo), g.pid from g join c on c.nasc = g.nasc and c.uf = g.uf and split_part(c.nome, ' ', 1) = split_part(g.nome, ' ', 1)
        where c.ano >= 2018 and c.cargo = 'DEPUTADO FEDERAL' and c.titulo is not null and g.pid not in (select pid from a)
        group by g.pid having count(distinct c.titulo) = 1""")
    # o TSE repete título por engano (o do Rollemberg está também numa candidata de 2002): a candidatura tem de trazer ainda a data de nascimento
    # ou o primeiro nome da pessoa
    con.execute("create table t as select tit.pid, c.* from c join tit using (titulo)")
    con.execute("""create table minhas as
        with eu as (select pid, nome, nasc from g union select t.pid, t.nome, t.nasc from t join g using (pid) where t.nome = g.nome or t.nasc = g.nasc)
        select distinct * from t where exists (select 1 from eu where eu.pid = t.pid and (eu.nasc = t.nasc or split_part(eu.nome, ' ', 1) = split_part(t.nome, ' ', 1)))""")
    # todos os nomes e datas de nascimento que a pessoa já usou, para os anos sem título, e quais desses nomes outra pessoa do estado também usa
    con.execute("create table nomes as select distinct pid, nome, nasc from minhas union select pid, nome, nasc from g")
    con.execute("""create table comuns as select distinct n.pid, c.nome, c.uf from c join (select distinct pid, nome from nomes) n using (nome)
        where c.titulo is not null and not exists (select 1 from tit t where t.titulo = c.titulo and t.pid = n.pid)""")
    con.execute("""create table l as
        select * from minhas
        union
        select n.pid, c.* from c join nomes n on n.nome = c.nome join g on g.pid = n.pid
        where c.titulo is null and (c.nasc = n.nasc or (c.nasc is null and c.uf in (g.uf, 'BR')
              and (not exists (select 1 from comuns o where o.pid = n.pid and o.nome = c.nome and o.uf = c.uf)
                   or exists (select 1 from minhas m where m.pid = n.pid and m.partido = c.partido))))""")


def _arquivos_de_votos(ano, ufs, tmp):
    """Os votos do ano: um arquivo por estado quando a leitura é de poucos (o do país chega a 315 MB comprimidos)."""
    zip_, nome = f"{RAIZ}/votacao_candidato_munzona/votacao_candidato_munzona_{ano}.zip", f"votacao_candidato_munzona_{ano}_{{}}.csv".format
    if len(ufs) <= 15:
        try:
            return list(extrair_do_zip(zip_, tmp, [nome(u) for u in ufs]).values())
        except KeyError:        # até 2000 não há um só de presidente
            pass
    return list(extrair_do_zip(zip_, tmp, [nome("BRASIL")]).values())


def _ja_lidos(con, arq, sem_votos):
    """Depois de ligar todos de novo: `l` fica com uma linha por eleição, `v` recebe os votos que a leitura anterior já tinha e `falta`, o
    que entrou agora."""
    con.execute("create table u as select * from l qualify row_number() over (partition by pid, ano, cargo, ue, suplementar order by coalesce(starts_with(situacao, '#'), true), turno desc, sq desc) = 1")
    con.execute("drop table l")
    con.execute("alter table u rename to l")
    con.execute(f"create table sabe as select distinct pid, ano, turno, cargo, lugar, votos from read_parquet('{arq}') where ano not in ({', '.join(map(str, sem_votos)) or '0'})")
    con.execute("insert into v select distinct l.ano, l.turno, l.ue, l.cargo, l.numero, s.votos from l join sabe s using (pid, ano, turno, cargo, lugar) where s.votos is not null")
    con.execute(f"""create table falta as select * from l where {TEM_VOTO}
                    and not exists (select 1 from sabe s where s.pid = l.pid and s.ano = l.ano and s.turno = l.turno and s.cargo = l.cargo and s.lugar = l.lugar)""")


def _votos(con, tmp, fim, log, de_2026=None):
    """Põe na tabela `v` os votos das candidaturas de `falta`. A chave é o número na urna, que só um candidato tem em cada cargo, lugar e
    turno. Os de 2026 vêm do que o coletor de eleições já leu (o arquivo tem 2 GB). Devolve os anos que ficaram para a próxima rodada."""
    anos = [a for a, in con.execute("select distinct ano from falta order by 1 desc").fetchall()]
    for i, ano in enumerate(anos):
        if i and time.time() > fim:
            log(f"  carreiras: votos lidos até {anos[i - 1]}; {len(anos) - i} eleições ficam para a próxima rodada")
            return anos[i:]
        if ano == 2026 and de_2026 and os.path.exists(de_2026):
            con.execute(f"insert into v select distinct 2026, l.turno, l.ue, l.cargo, l.numero, coalesce(nullif(e.votos, 0), e.nominais) from falta l join read_parquet('{de_2026}') e on e.sq = l.sq and e.turno = l.turno where l.ano = 2026")
            continue
        for csv in _arquivos_de_votos(ano, [u for u, in con.execute(f"select distinct uf from falta where ano = {ano} order by 1").fetchall()], tmp):
            with open(csv, "rb") as f:
                cols = f.readline()
            validos = "coalesce(nullif(try_cast(QT_VOTOS_NOMINAIS_VALIDOS as bigint), 0), try_cast(QT_VOTOS_NOMINAIS as bigint))" if b"QT_VOTOS_NOMINAIS_VALIDOS" in cols else "try_cast(QT_VOTOS_NOMINAIS as bigint)"
            _tenta(con, csv, f"""insert into v select {ano}, try_cast(NR_TURNO as integer) as t, {_lugar(ano)} as lg, {_norm('DS_CARGO')} as cg, NR_CANDIDATO, sum({validos})
                            from {_ler(csv)} where NR_CANDIDATO in (select numero from falta where ano = {ano}) and lg in (select ue from falta where ano = {ano}) group by all""")
            os.remove(csv)
    log(f"  carreiras: votos de {con.execute('select count(*) from falta').fetchone()[0]} candidaturas conferidos")
    return []


def _gravar(con, destino, faltam, ficam=None):
    """Junta `l` e `v` ao que já havia (`ficam`: quais das linhas de antes continuam): uma linha por eleição, a do último turno disputado. Quando
    o TSE traz dois registros da mesma disputa, um anulado (#NULO) e um com resultado, vale o que tem resultado. Os anos sem voto lido vão para
    pendente.parquet."""
    lista = ", ".join(map(str, faltam)) or "0"
    con.execute("create or replace table v as select ano, turno, ue, cargo, numero, max(votos) as votos from v group by all")
    con.execute("""create table novas as select l.pid, l.ano, l.turno, l.cargo, l.lugar, l.uf, l.partido, l.situacao, v.votos, l.suplementar
                    from l left join v using (ano, turno, ue, cargo, numero)
                    qualify row_number() over (partition by l.pid, l.ano, l.cargo, l.ue, l.suplementar
                                               order by coalesce(starts_with(l.situacao, '#'), true), l.turno desc, v.votos desc nulls last, l.sq desc) = 1""")
    velhas = f"union all select {CAMPOS} from read_parquet('{destino}/candidaturas.parquet') as a where {ficam}" if ficam else ""
    con.execute(f"copy (select {CAMPOS} from novas {velhas} order by pid, ano, cargo) to '{destino}/novo.parquet' (format parquet, compression zstd)")
    os.replace(f"{destino}/novo.parquet", f"{destino}/candidaturas.parquet")
    pendente = os.path.join(destino, "pendente.parquet")
    if faltam:
        con.execute(f"copy (select {LIGADAS} from l where ano in ({lista}) and (pid, ano) in (select pid, ano from falta)) to '{destino}/novo.parquet' (format parquet, compression zstd)")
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
    falhas = []
    for pid, r in em_paralelo(um, novos + velhos, 6):
        if isinstance(r, Exception):
            falhas.append(r)
        else:
            guardado[pid] = r
    if len(falhas) > len(novos + velhos) / 2:
        raise RuntimeError(f"cargos: {len(falhas)} de {len(novos + velhos)} consultas à Câmara falharam; {porque(falhas)}")
    log(f"  carreiras: cargos de {len(guardado)} deputados, {len(novos + velhos) - len(falhas)} consultados agora" + (f", {len(falhas)} falhas" if falhas else ""))
    return guardado


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    ant = resumo_anterior(base_anterior)
    gente = pessoas(os.path.dirname(base_anterior or destino))
    if not gente:
        raise RuntimeError("cadastro da Câmara e do Senado ainda não coletado")
    tem = copiar_anterior(base_anterior, destino, ["candidaturas.parquet", "cargos.json"])
    mudou = tem and ant.get("formato", 1) != FORMATO        # outra regra de ligação: todos são ligados de novo
    lidos = set(ant.get("lidos") or []) if tem and not mudou else set()
    novos = [p for p in gente if p[0] not in lidos]
    pendente = tem and not mudou and copiar_anterior(base_anterior, destino, ["pendente.parquet"])
    ler = not pendente and bool(novos) and (not tem or mudou or dias_desde(ant.get("lido_em"), hoje) >= ESPERA_DIAS)
    sem_votos = []
    if pendente or ler:
        tmp = os.path.join(destino, "_arquivo")
        os.makedirs(tmp, exist_ok=True)
        con = duckdb.connect()
        con.execute("set preserve_insertion_order=false")
        con.execute("create table v(ano integer, turno integer, ue varchar, cargo varchar, numero varchar, votos bigint)")
        ficam = "true" if tem else None
        if pendente:            # já estavam na lista, sem os votos
            con.execute(f"create table l as select * from read_parquet('{destino}/pendente.parquet')")
            ficam = "not exists (select 1 from novas b where b.pid = a.pid and b.ano = a.ano)"
        else:
            _candidaturas(con, tmp, log)
            _ligar(con, novos)
            lidos |= {p[0] for p in novos}
        if mudou:
            _ja_lidos(con, os.path.join(destino, "candidaturas.parquet"), ant.get("sem_votos") or [])
            ficam = "a.pid not in (select pid from g)"
        else:
            con.execute(f"create table falta as select * from l where {TEM_VOTO}")
        resta = resta_do_prazo()
        sem_votos = _votos(con, tmp, time.time() + min(SEGUNDOS, SEGUNDOS if resta is None else resta - 240), log,
                           os.path.join(os.path.dirname(base_anterior or destino), "eleicoes", "candidatos_2026.parquet"))
        _gravar(con, destino, sem_votos, ficam)
        shutil.rmtree(tmp, ignore_errors=True)
    anterior = {}
    if tem:
        with open(os.path.join(destino, "cargos.json"), encoding="utf-8") as f:
            anterior = json.load(f)
    cargos = _cargos(gente, anterior, hoje, log)
    gravar_json(os.path.join(destino, "cargos.json"), cargos)
    n, com = duckdb.connect().execute(f"select count(*), count(distinct pid) from read_parquet('{destino}/candidaturas.parquet')").fetchone()
    log(f"  carreiras: {n} candidaturas de {com} parlamentares, {len(lidos)} procurados")
    return {"candidaturas": n, "parlamentares": com, "procurados": len(lidos), "cargos": len(cargos), "lidos": sorted(lidos), "sem_votos": sem_votos, "formato": FORMATO,
            "lido_em": hoje.isoformat() if ler else ant.get("lido_em"), "consultado_em": hoje.isoformat()}
