"""Coletor da Câmara dos Deputados (API v2 e arquivos anuais).

Grava em dados/base/camara/:
  deputados_atuais.json, deputados_legislatura.json, historico.json, cadastro.parquet, historico_antigos.json (de quem já deixou a Câmara)
  partidos.json, blocos.json, lideres.json, mesa.json, comissoes.json
  votacoes.parquet, votos.parquet, orientacoes.parquet, votacoes_proposicoes.parquet
  proposicoes.parquet, autores.parquet, temas.parquet
  eventos.json, tramitacoes.json, orgaos_citados.json, votacoes_recentes.json
  objetos_votacao.json: o que pedia cada requerimento votado, que o registro da votação não diz
  numeros_anteriores.json: os outros números da proposição, de antes de a Câmara renumerar e o do Senado
  convocacoes.parquet, informacoes.parquet (com os autores de cada um) e informacoes_abertas.json: o que a Câmara cobra dos ministros

coletar() é a coleta completa (madrugada); coletar_rapida() refaz só o que muda durante o dia.
"""
import datetime as dt
import json
import os
import re
import shutil
import tempfile
import urllib.parse
import xml.etree.ElementTree as ET

import duckdb

from .fontes import CAMARA_API as API, CAMARA_ARQ as ARQ, CAMARA_WS as WS
from .http import baixar, baixar_arquivo, em_paralelo, gravar_json, guardar_anterior, json_de, porque

TIPOS_PROP = ("PL", "PLP", "PEC", "MPV", "PLN", "PDL", "PLV")
TIPOS_EXECUTIVO = ("PL", "PLP", "PEC", "MPV", "PLN")
MESA = 4   # a Mesa Diretora em /orgaos?sigla=MESA


def _paginado(url, itens=100):
    sep = "&" if "?" in url else "?"
    prox = f"{url}{sep}itens={itens}"
    saida = []
    while prox:
        d = json_de(prox)
        saida.extend(d.get("dados", []))
        prox = next((l["href"] for l in d.get("links", []) if l.get("rel") == "next"), None)
    return saida


# As colunas dos arquivos anuais que o tratamento lê; a proposição buscada à parte entra com as mesmas.
COLUNAS_PROP = ("id", "siglaTipo", "numero", "ano", "descricaoTipo", "ementa", "keywords", "dataApresentacao", "urlInteiroTeor",
                "ultimoStatus_dataHora", "ultimoStatus_uriRelator", "ultimoStatus_siglaOrgao", "ultimoStatus_regime",
                "ultimoStatus_descricaoTramitacao", "ultimoStatus_descricaoSituacao", "ultimoStatus_despacho",
                "ultimoStatus_apreciacao", "uriPropPrincipal")
COLUNAS_AUTOR = ("idProposicao", "idDeputadoAutor", "codTipoAutor", "tipoAutor", "nomeAutor", "siglaPartidoAutor", "siglaUFAutor",
                 "ordemAssinatura", "proponente")
# com página no site quando vão a voto: também a representação contra deputado, a sustação de ação penal, a medida cautelar e a mensagem
TIPOS_VOTADAS = ("PL", "PLP", "PEC", "MPV", "PLN", "PDL", "PDC", "PRC", "REP", "SAP", "CMC", "MSC")
SITUACOES_FINAIS = ("Transformado em Norma Jurídica", "Transformado em nova proposição", "Arquivada", "Vetado totalmente", "Perdeu a Eficácia",
                    "Retirado pelo(a) Autor(a)", "Tramitação Finalizada")
TIPOS_DAS_DUAS = ("PL", "PLP", "PEC", "PDL")   # desde 2019, o mesmo número nas duas Casas
CONVOCACAO = "Requerimento de Convocação de Ministro"   # o tipo que a Câmara dá ao pedido, "na Comissão" ou "no Plenário" (testado em 29/12/2026)
INFORMACAO = "RIC"                        # requerimento de informação a ministro (Constituição, art. 50, § 2º)
ESPERA_RESPOSTA = "Aguardando Resposta"   # a situação do que já foi ao ministério


def _linha_da_api(d):
    """A proposição como o serviço devolve, nas colunas do arquivo anual."""
    s = d.get("statusProposicao") or {}
    da_api = {"ultimoStatus_dataHora": "dataHora", "ultimoStatus_uriRelator": "uriUltimoRelator", "ultimoStatus_siglaOrgao": "siglaOrgao",
              "ultimoStatus_regime": "regime", "ultimoStatus_descricaoTramitacao": "descricaoTramitacao", "ultimoStatus_apreciacao": "apreciacao",
              "ultimoStatus_descricaoSituacao": "descricaoSituacao", "ultimoStatus_despacho": "despacho"}
    linha = {c: s.get(da_api[c]) if c in da_api else d.get(c) for c in COLUNAS_PROP}
    return [None if v is None else str(v) for v in linha.values()]


def _autor_da_api(pid, a):
    dep = re.search(r"/deputados/(\d+)", a.get("uri") or "")
    return [str(pid), dep and dep[1], str(a.get("codTipo") or ""), a.get("tipo"), a.get("nome"), None, None,   # o serviço não diz o partido
            str(a.get("ordemAssinatura") or ""), "" if a.get("proponente") is None else str(a["proponente"])]


def _com_pagina_pelo_congresso(base):
    """(tipo, número, ano) do que tem página no site pelo que houve fora daqui: voto no Plenário do Senado, prazo, veto, mensagem da
    Presidência. Lê a última coleta do Senado e a do Congresso."""
    def le(arquivo):
        try:
            with open(os.path.join(base, arquivo), encoding="utf-8") as f:
                return json.load(f)
        except OSError:   # na primeira coleta de todas ainda não há
            return {}
    nums = [(v.get("sigla"), v.get("numero"), v.get("ano")) for v in le("senado/votacoes.json")]
    nums += [(i.get("siglaMateria"), i.get("numeroMateria"), i.get("anoMateria")) for mes in le("senado/resultados_plenario.json").values() for s in mes for i in s["itens"]]
    nums += [k.split("-") for k in le("congresso/processos_citados.json")]
    nums += [m.groups() for m in (re.match(r"(\w+) (\d+)/(\d{4})", x.get("identificacao") or "") for x in le("congresso/processos_presidencia.json")) if m]
    return {(t, int(n), int(a)) for t, n, a in nums if t in TIPOS_DAS_DUAS and str(n or "").isdigit() and str(a or "").isdigit()}


def _pelo_numero(con, prop, base_anterior, resumo):
    """Os identificadores daqui do que só tinha o registro do Senado. O serviço aceita vários números do mesmo tipo e ano num pedido só;
    o que a coleta anterior já achou não é procurado de novo. Em 24/12/2026: 303 sem registro, 212 achadas; as outras têm aqui o número
    de antes de 2019."""
    chaves = lambda arq: {(t, int(n), int(a)): i for i, t, n, a in con.execute(f"select id, siglaTipo, numero, ano from read_parquet('{arq}')").fetchall() if n and a}
    falta = _com_pagina_pelo_congresso(os.path.dirname(base_anterior)) - set(chaves(prop))
    antes = os.path.join(base_anterior, "proposicoes.parquet")
    conhecidas = {x: i for x, i in (chaves(antes) if os.path.exists(antes) else {}).items() if x in falta}
    grupos, sem = {}, 0
    for t, n, a in sorted(falta - set(conhecidas)):
        grupos.setdefault((t, a), []).append(str(n))
    lotes = [(t, a, ns[i:i + 40]) for (t, a), ns in grupos.items() for i in range(0, len(ns), 40)]
    achadas = set(conhecidas.values())
    for _x, r in em_paralelo(lambda x: json_de(f"{API}/proposicoes?siglaTipo={x[0]}&ano={x[1]}&numero={','.join(x[2])}&itens=100")["dados"], lotes, 4, desiste=6):
        if r is None or isinstance(r, Exception):
            sem += 1
        else:
            achadas |= {str(d["id"]) for d in r}
    if sem:
        resumo["avisos"].append(f"busca pelo número das proposições votadas no Senado: {sem} de {len(lotes)} consultas sem resposta; a página delas fica só com o registro de lá")
    return achadas


def _votadas_de_antes(p, cfg, base_anterior, resumo, log):
    """As proposições de antes do ano inicial que têm página no site e que os arquivos anuais, um por ano do número, não trazem.

    São as que foram a voto no Plenário, aqui ou no Senado, e as que esperam prazo ou veto. Sem elas, a votação do PL 2630/2020 ou da
    PEC 39/2022 não tinha página para abrir: eram 787 em 24/12/2026. Vale também a que a descrição da votação cita, porque a Câmara
    registra o voto na proposição mais antiga entre as apensadas. Dois pedidos por proposição na primeira vez; depois, um, só das que
    ainda tramitam. Sem resposta, vale a linha da coleta anterior."""
    from recortes.leitura import proposicao_citada
    con, prop, aut = duckdb.connect(), p("proposicoes.parquet"), p("autores.parquet")
    ids = {}      # (tipo, número, ano) -> identificador, de toda proposição que alguma votação cita
    for i, t, n, a in con.execute(f"select distinct proposicao_id, proposicao_siglaTipo, proposicao_numero, proposicao_ano from read_parquet('{p('votacoes_proposicoes.parquet')}')").fetchall():
        if i and t in TIPOS_VOTADAS and n and a:
            ids[(t, int(n), int(a))] = i
    alvos = {r[0] for r in con.execute(f"""select distinct proposicao_id from read_parquet('{p('votacoes_proposicoes.parquet')}')
        where proposicao_siglaTipo in {TIPOS_VOTADAS} and idVotacao in (select id from read_parquet('{p('votacoes.parquet')}') where siglaOrgao = 'PLEN')""").fetchall()}
    for (desc,) in con.execute(f"select distinct descricao from read_parquet('{p('votacoes.parquet')}') where siglaOrgao = 'PLEN'").fetchall():
        alvos.add(ids.get(proposicao_citada(desc)))
    if base_anterior:
        alvos |= _pelo_numero(con, prop, base_anterior, resumo)
    alvos -= {r[0] for r in con.execute(f"select id from read_parquet('{prop}')").fetchall()} | {None}
    antes, autores = {}, {}
    if base_anterior and all(os.path.exists(os.path.join(base_anterior, n)) for n in ("proposicoes.parquet", "autores.parquet")):
        con.execute("create temp table alvo (id varchar)")
        con.executemany("insert into alvo values (?)", [[i] for i in alvos] or [[""]])
        antes = {r[0]: list(r) for r in con.execute(f"select {', '.join(COLUNAS_PROP)} from read_parquet('{base_anterior}/proposicoes.parquet') where id in (select id from alvo)").fetchall()}
        for r in con.execute(f"select {', '.join(COLUNAS_AUTOR)} from read_parquet('{base_anterior}/autores.parquet') where idProposicao in (select id from alvo)").fetchall():
            autores.setdefault(r[0], []).append(list(r))
    situacao = COLUNAS_PROP.index("ultimoStatus_descricaoSituacao")

    def pergunta(i):
        quem = autores.get(i) or [_autor_da_api(i, a) for a in json_de(f"{API}/proposicoes/{i}/autores")["dados"]]
        return _linha_da_api(json_de(f"{API}/proposicoes/{i}")["dados"]), quem

    linhas, falhas = {i: r for i, r in antes.items() if r[situacao] in SITUACOES_FINAIS and autores.get(i)}, 0
    for i, r in em_paralelo(pergunta, sorted(alvos - set(linhas), key=int), 8, desiste=12):
        if r is None or isinstance(r, Exception):
            falhas += 1
            if i in antes:
                linhas[i] = antes[i]
        else:
            linhas[i], autores[i] = r
    if falhas:
        resumo["avisos"].append(f"proposições de antes de {cfg['ano_inicial']} com página no site: {falhas} de {len(alvos)} sem resposta; vale o dado da coleta anterior, se houver")
    for arq, colunas, novas in ((prop, COLUNAS_PROP, list(linhas.values())), (aut, COLUNAS_AUTOR, [a for i in linhas for a in autores.get(i) or []])):
        if novas:
            con.execute(f"create or replace temp table novas ({', '.join(f'{c} varchar' for c in colunas)})")
            con.executemany(f"insert into novas values ({', '.join('?' for _ in colunas)})", novas)
            con.execute(f"copy (select * from read_parquet('{arq}') union all by name select * from novas) to '{arq}.novo' (format parquet)")
            os.replace(f"{arq}.novo", arq)
    resumo["votadas_de_antes"] = len(linhas)
    log(f"  câmara: {len(linhas)} proposições de antes de {cfg['ano_inicial']} que têm página no site")


def _temas(p, tmp, anos, hoje, base_anterior, resumo, log):
    """O tema que o Centro de Documentação e Informação da Câmara dá a cada proposição que tem página no site (temas.parquet).

    Um arquivo por ano do número e, para as de antes do ano inicial, um pedido por proposição, só das que a coleta anterior não achou.
    Uma proposição pode ter mais de um tema. Requerimento e projeto do Orçamento (PLN) não recebem nenhum. Uma falha aqui não derruba
    a coleta: vale o tema da coleta anterior."""
    con, props, antes = duckdb.connect(), p("proposicoes.parquet"), os.path.join(base_anterior or "", "temas.parquet")
    con.execute("create table tema (id varchar, cod varchar, nome varchar)")
    res = em_paralelo(lambda a: baixar_arquivo(f"{ARQ}/proposicoesTemas/csv/proposicoesTemas-{a}.csv", os.path.join(tmp, f"proposicoesTemas-{a}.csv"), desiste=(404,)), anos, 4)
    sem = {}
    for a, r in res:
        if isinstance(r, Exception):
            if not (a == hoje.year and hoje.month <= 2 and getattr(r, "code", None) == 404):   # o arquivo do ano novo só nasce com o primeiro registro
                sem[a] = r
            continue
        con.execute(f"""insert into tema select distinct regexp_extract(uriProposicao, '([0-9]+)$', 1), codTema, tema
            from read_csv('{os.path.join(tmp, f"proposicoesTemas-{a}.csv")}', all_varchar=true, header=true, delim=';', quote='"')
            where codTema is not null and regexp_extract(uriProposicao, '([0-9]+)$', 1) in (select id from read_parquet('{props}'))""")
    if sem:
        resumo["avisos"].append(f"temas das proposições de {', '.join(map(str, sorted(sem)))} sem resposta ({porque(sem.values())}); valem os da coleta anterior")
    if base_anterior and os.path.exists(antes):
        con.execute(f"""insert into tema select t.* from read_parquet('{antes}') t join read_parquet('{props}') q on q.id = t.id
            where t.id not in (select id from tema) and (try_cast(q.ano as int) < {anos[0]} or try_cast(q.ano as int) in ({', '.join(map(str, sem)) or 'null'}))""")
    faltam = [r[0] for r in con.execute(f"select id from read_parquet('{props}') where try_cast(ano as int) < {anos[0]} and siglaTipo <> 'PLN' and id not in (select id from tema) order by try_cast(id as bigint)").fetchall()]
    falhas = 0
    for i, r in em_paralelo(lambda i: json_de(f"{API}/proposicoes/{i}/temas")["dados"], faltam, 8, desiste=12):
        if r is None or isinstance(r, Exception):
            falhas += 1
        elif r:
            con.executemany("insert into tema values (?, ?, ?)", [[i, str(t["codTema"]), t["tema"]] for t in r if t.get("codTema")])
    if falhas:
        resumo["avisos"].append(f"tema de {falhas} de {len(faltam)} proposições antigas sem resposta: elas ficam sem tema até a próxima coleta")
    con.execute(f"copy (select distinct id, cod, nome from tema order by id, cod) to '{p('temas.parquet')}' (format parquet)")
    resumo["com_tema"], temas = con.execute("select count(distinct id), count(distinct cod) from tema").fetchall()[0]
    log(f"  câmara: {temas} temas em {resumo['com_tema']} proposições; {len(faltam)} antigas perguntadas uma a uma")


def numeros_antigos(numero, nome, origem):
    """Os outros números da mesma proposição, do mais novo ao mais antigo.

    A Câmara escreve o anterior no nome e, na que veio do Senado, o de lá na origem: "PL 5631/2026 (Nº Anterior: PL 3661/2012)" e
    "PLS 26/2008". O de lá às vezes chega sem o tipo ("332/2018") ou com o da Câmara ("PL 8/2018"): até 2018, os projetos de lei
    do Senado, complementares também, eram PLS, e os de decreto legislativo, PDS."""
    anterior, saida = re.search(r"Nº Anterior: *((?:[A-Z]+ +)?\d+/\d{4})", nome or ""), []
    for texto, do_senado in ((anterior and anterior[1], False), (origem, True)):
        m = re.match(r"(?:(PLP|PLS|PLC|PL|PEC|PDL|PDC|PDS) +)?(\d+)/(\d{4})", (texto or "").strip())
        if m:   # a origem também pode ser um ofício ("OF 50/2026"): aí não há outro número
            tipo = m[1] or numero.split(" ")[0]
            if (do_senado or not m[1]) and int(m[3]) <= 2018:
                tipo = {"PL": "PLS", "PLP": "PLS", "PDL": "PDS"}.get(tipo, tipo)
            saida.append(f"{tipo} {int(m[2])}/{m[3]}")
    return [n for n in dict.fromkeys(saida) if n != numero]


def _numeros_anteriores(p, base_anterior, resumo, log):
    """O projeto antigo ganha número novo quando segue para o Senado (o PL 490/2007, do marco temporal, é o PL 2903/2023), e o do
    Senado, quando chega à Câmara (o PLS 8/2018 é o PL 2142/2025). O arquivo anual só traz o novo.

    Pergunta uma vez por proposição, só das que podem ter mudado: as apresentadas antes do ano do número e as do Senado (565 em
    24/12/2026). Uma falha aqui não derruba a coleta: sem a resposta, a página fica sem o número antigo até a próxima."""
    arq, lidos = os.path.join(base_anterior or "", "numeros_anteriores.json"), {}
    if base_anterior and os.path.exists(arq):
        with open(arq, encoding="utf-8") as f:
            lidos = json.load(f)
    alvos = duckdb.connect().execute(f"""select p.id, p.siglaTipo || ' ' || p.numero || '/' || p.ano, bool_or(coalesce(a.nomeAutor, '') like 'Senado Federal%')
        from read_parquet('{p('proposicoes.parquet')}') p left join read_parquet('{p('autores.parquet')}') a on a.idProposicao = p.id
        where p.siglaTipo in ('PL', 'PLP', 'PEC', 'PDL') group by all
        having substr(any_value(p.dataApresentacao), 1, 4) < any_value(p.ano) or bool_or(a.nomeAutor like 'Senado Federal%')""").fetchall()

    def pergunta(alvo):
        x = ET.fromstring(baixar(f"{WS}/Proposicoes.asmx/ObterProposicaoPorID?IdProp={alvo[0]}", tentativas=3))
        nome = re.sub(r"\s+", " ", x.findtext("nomeProposicao") or "").strip()
        if not nome:
            raise ValueError("resposta sem o nome da proposição")
        return {"numero": alvo[1], "antes": numeros_antigos(alvo[1], nome, x.findtext("nomeProposicaoOrigem")), "senado": alvo[2]}

    saida, falhas = {i: lidos[i] for i, n, _s in alvos if (lidos.get(i) or {}).get("numero") == n}, 0
    for (i, _n, _s), r in em_paralelo(pergunta, [a for a in alvos if a[0] not in saida], 8, desiste=8):
        if r is None or isinstance(r, Exception):
            falhas += 1
        else:
            saida[i] = r
    if falhas:
        resumo["avisos"].append(f"número anterior de {falhas} de {len(alvos)} proposições renumeradas sem resposta: a página delas fica sem ele")
    gravar_json(p("numeros_anteriores.json"), saida)
    resumo["renumeradas"] = sum(1 for x in saida.values() if x["antes"])
    log(f"  câmara: outros números de {resumo['renumeradas']} proposições, entre {len(alvos)} que podiam ter mudado")


_PLACAR = re.compile(r"Sim:?\s*(\d+)[;,.]?\s*n[ãa]o:?\s*(\d+)", re.I)


def objeto_do_requerimento(tramitacoes, sim, nao):
    """O pedido que o Plenário votou com este placar, pelo andamento da proposição: a votação só diz "Rejeitado o Requerimento.", e o andamento
    traz, logo antes do resultado, "Votação do Requerimento do Dep. X, que solicita a retirada de pauta deste Projeto de Lei."."""
    plen = sorted((t for t in tramitacoes if t.get("siglaOrgao") == "PLEN"), key=lambda t: t.get("sequencia") or 0)
    for i, t in enumerate(plen):
        m = _PLACAR.search(t.get("despacho") or "")
        if m and (int(m[1]), int(m[2])) == (sim, nao):
            for u in reversed(plen[max(0, i - 6):i + 1]):
                frase = re.sub(r"\b(Deps?|Srs?|Sras?|n)\.", r"\1", u.get("despacho") or "")   # o ponto da abreviação não acaba a frase
                m = re.search(r"Requerimento[^.]*?\b(?:solicitam?|para que|de retirada|de adiamento)\b[^.]*", frase)
                if m:
                    return re.sub(r"\s+", " ", m[0]).strip()
            return ""
    return ""


def _objetos_votacao(p, hoje, base_anterior, resumo, log):
    """O que pedia cada requerimento votado no Plenário (/proposicoes/{id}/tramitacoes, testado em 30/12/2026: acha 240 de 242). O passado não muda, e cada
    votação é lida uma vez; a que ainda não tem o andamento publicado é tentada de novo por dez dias. Uma falha aqui não derruba a coleta."""
    arq, lidos = os.path.join(base_anterior or "", "objetos_votacao.json"), {}
    if base_anterior and os.path.exists(arq):
        with open(arq, encoding="utf-8") as f:
            lidos = json.load(f)
    alvos = [(i, d, int(s or 0), int(n or 0)) for i, d, s, n in duckdb.connect().execute(f"""select id, data, votosSim, votosNao from read_parquet('{p('votacoes.parquet')}')
        where siglaOrgao = 'PLEN' and try_cast(votosSim as int) + try_cast(votosNao as int) > 0 and descricao ilike '%requerimento%' and not descricao ilike '%urg_ncia%'
        and not descricao ilike '%interst_cio%'""").fetchall()]
    velho = (hoje - dt.timedelta(days=10)).isoformat()
    saida = {i: lidos[i] for i, d, _s, _n in alvos if lidos.get(i) or (i in lidos and (d or "") < velho)}
    porprop = {}
    for x in alvos:
        if x[0] not in saida:
            porprop.setdefault(x[0].split("-")[0], []).append(x)
    falhas = 0
    for prop, r in em_paralelo(lambda i: json_de(f"{API}/proposicoes/{i}/tramitacoes")["dados"], list(porprop), 8, desiste=8):
        if r is None or isinstance(r, Exception):
            falhas += len(porprop[prop])
            continue
        for i, _d, s, n in porprop[prop]:
            saida[i] = objeto_do_requerimento(r, s, n)
    if falhas:
        resumo["avisos"].append(f"o pedido de {falhas} de {len(alvos)} requerimentos votados ficou sem resposta: a página deles diz só que era um requerimento")
    gravar_json(p("objetos_votacao.json"), saida)
    resumo["requerimentos_votados"] = sum(1 for x in saida.values() if x)
    log(f"  câmara: o pedido de {resumo['requerimentos_votados']} de {len(alvos)} requerimentos votados")


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    hoje = hoje or dt.date.today()
    leg = cfg["legislatura_atual"]
    anos = list(range(cfg["ano_inicial"], hoje.year + 1))
    os.makedirs(destino, exist_ok=True)
    resumo = {"avisos": []}
    p = lambda n: os.path.join(destino, n)

    # 1. Deputados
    atuais = _paginado(f"{API}/deputados?ordem=ASC&ordenarPor=nome", 1000)
    gravar_json(p("deputados_atuais.json"), atuais)
    da_leg = _paginado(f"{API}/deputados?idLegislatura={leg}&ordem=ASC&ordenarPor=nome", 1000)
    gravar_json(p("deputados_legislatura.json"), da_leg)
    resumo["deputados_em_exercicio"] = len(atuais)
    log(f"  câmara: {len(atuais)} deputados em exercício, {len(da_leg)} na legislatura {leg}")

    ids = sorted({d["id"] for d in da_leg} | {d["id"] for d in atuais})
    res = em_paralelo(lambda i: json_de(f"{API}/deputados/{i}/historico")["dados"], ids, 10)
    historico, falhas = {}, []
    for i, r in res:
        if isinstance(r, Exception):
            falhas.append(r)
        else:
            historico[str(i)] = r
    if len(falhas) > len(ids) * 0.05:
        raise RuntimeError(f"histórico de deputados: {len(falhas)} de {len(ids)} sem resposta; {porque(falhas)}")
    if falhas:
        resumo["avisos"].append(f"histórico indisponível para {len(falhas)} deputados")
    gravar_json(p("historico.json"), historico)

    with tempfile.TemporaryDirectory() as tmp:
        cad = os.path.join(tmp, "deputados.csv")
        baixar_arquivo(f"{ARQ}/deputados/csv/deputados.csv", cad)
        duckdb.sql(f"""copy (select * from read_csv('{cad}', all_varchar=true, header=true, delim=';', quote='"', strict_mode=false))
                     to '{p("cadastro.parquet")}' (format parquet)""")
    _historico_antigos(p, historico, base_anterior, resumo, log)

    # 2. Partidos, blocos, líderes
    partidos = _paginado(f"{API}/partidos?idLegislatura={leg}&ordem=ASC&ordenarPor=sigla")
    det = em_paralelo(lambda x: json_de(f"{API}/partidos/{x['id']}")["dados"], partidos, 8)
    partidos = [r for _, r in det if not isinstance(r, Exception)]
    gravar_json(p("partidos.json"), partidos)
    blocos = _paginado(f"{API}/blocos?idLegislatura={leg}")
    for b, r in em_paralelo(lambda b: json_de(f"{API}/blocos/{b['id']}/partidos")["dados"], blocos, 6):
        b["partidos"] = [] if isinstance(r, Exception) else r
    gravar_json(p("blocos.json"), blocos)
    lideres = [l for l in _paginado(f"{API}/legislaturas/{leg}/lideres") if not l.get("dataFim")]
    gravar_json(p("lideres.json"), lideres)
    # A Mesa Diretora é um órgão da Casa como os outros. Uma falha aqui não derruba a fonte
    try:
        mesa = [m for m in _paginado(f"{API}/orgaos/{MESA}/membros?dataInicio={hoje.isoformat()}", 100) if not m.get("dataFim")]
        if not any(m.get("titulo") == "Presidente" for m in mesa):
            raise ValueError("sem presidente na resposta")
        gravar_json(p("mesa.json"), mesa)
    except Exception as e:
        guardar_anterior(p("mesa.json"), base_anterior, "Mesa Diretora", e, resumo)
    resumo["partidos"] = len(partidos)
    log(f"  câmara: {len(partidos)} partidos, {len(blocos)} blocos e federações, {len(lideres)} lideranças vigentes")

    # 3. Comissões permanentes e membros
    orgaos = _paginado(f"{API}/orgaos?codTipoOrgao=2&ordem=ASC&ordenarPor=sigla")
    orgaos = [o for o in orgaos if o.get("sigla")]
    for o, r in em_paralelo(lambda o: _paginado(f"{API}/orgaos/{o['id']}/membros?dataInicio={hoje.isoformat()}", 100), orgaos, 6):
        o["membros"] = [] if isinstance(r, Exception) else [m for m in r if not m.get("dataFim")]
    gravar_json(p("comissoes.json"), orgaos)
    resumo["comissoes"] = len(orgaos)
    log(f"  câmara: {len(orgaos)} comissões permanentes")

    # 4. Arquivos anuais: votações e proposições
    with tempfile.TemporaryDirectory() as tmp:
        tarefas = []
        for ano in anos:
            for c in ("votacoes", "votacoesVotos", "votacoesOrientacoes", "votacoesProposicoes", "proposicoes", "proposicoesAutores"):
                tarefas.append((c, ano))
        res = em_paralelo(lambda t: baixar_arquivo(f"{ARQ}/{t[0]}/csv/{t[0]}-{t[1]}.csv", os.path.join(tmp, f"{t[0]}-{t[1]}.csv"), desiste=(404,)), tarefas, 6)
        # o arquivo do ano novo só nasce com o primeiro registro (em 24/12/2026 os de 2027 davam 404), e janeiro é recesso
        novos = [f"{t[0]}-{t[1]}" for t, r in res if t[1] == hoje.year and hoje.month <= 2 and getattr(r, "code", None) == 404]
        erros = {f"{t[0]}-{t[1]}": r for t, r in res if isinstance(r, Exception) and f"{t[0]}-{t[1]}" not in novos}
        if erros:
            raise RuntimeError(f"arquivos anuais indisponíveis: {', '.join(erros)}; {porque(erros.values())}")
        if novos:
            log("  câmara: arquivos do ano ainda sem registro: " + ", ".join(novos))
        rc = lambda c: f"read_csv('{tmp}/{c}-*.csv', all_varchar=true, header=true, delim=';', quote='\"', union_by_name=true, strict_mode=false, escape='\"', max_line_size=20000000)"
        con = duckdb.connect()
        con.sql(f"copy (select * from {rc('votacoes')}) to '{p('votacoes.parquet')}' (format parquet)")
        con.sql(f"""copy (select idVotacao, dataHoraVoto, voto, deputado_id, deputado_nome, deputado_siglaPartido, deputado_siglaUf
                     from {rc('votacoesVotos')}) to '{p('votos.parquet')}' (format parquet)""")
        con.sql(f"copy (select idVotacao, siglaOrgao, siglaBancada, orientacao from {rc('votacoesOrientacoes')}) to '{p('orientacoes.parquet')}' (format parquet)")
        con.sql(f"copy (select * from {rc('votacoesProposicoes')}) to '{p('votacoes_proposicoes.parquet')}' (format parquet)")
        tipos = ",".join(f"'{t}'" for t in TIPOS_PROP)
        con.sql(f"copy (select {', '.join(COLUNAS_PROP)} from {rc('proposicoes')} where siglaTipo in ({tipos})) to '{p('proposicoes.parquet')}' (format parquet)")
        con.sql(f"""copy (select {', '.join(COLUNAS_AUTOR)} from {rc('proposicoesAutores')}
                     where idProposicao in (select id from read_parquet('{p('proposicoes.parquet')}'))) to '{p('autores.parquet')}' (format parquet)""")
        # os pedidos de convocação de ministro (Constituição, art. 50): são requerimentos, sem página no site, e entram na área Governo
        con.sql(f"copy (select {', '.join(COLUNAS_PROP)} from {rc('proposicoes')} where siglaTipo = 'REQ' and descricaoTipo like '{CONVOCACAO}%') to '{p('convocacoes.parquet')}' (format parquet)")
        con.sql(f"""copy (select {', '.join(COLUNAS_AUTOR)} from {rc('proposicoesAutores')}
                     where idProposicao in (select id from read_parquet('{p('convocacoes.parquet')}'))) to '{p('convocacoes_autores.parquet')}' (format parquet)""")
        resumo["convocacoes"] = con.execute(f"select count(*) from read_parquet('{p('convocacoes.parquet')}')").fetchall()[0][0]
        # e os requerimentos de informação, que a Mesa manda ao ministro, com prazo de 30 dias para a resposta
        con.sql(f"copy (select {', '.join(COLUNAS_PROP)} from {rc('proposicoes')} where siglaTipo = '{INFORMACAO}') to '{p('informacoes.parquet')}' (format parquet)")
        con.sql(f"""copy (select {', '.join(COLUNAS_AUTOR)} from {rc('proposicoesAutores')}
                     where idProposicao in (select id from read_parquet('{p('informacoes.parquet')}'))) to '{p('informacoes_autores.parquet')}' (format parquet)""")
        n = con.execute(f"select count(*) from read_parquet('{p('votacoes.parquet')}')").fetchall()[0][0]
        nv = con.execute(f"select count(*) from read_parquet('{p('votos.parquet')}')").fetchall()[0][0]
        npr = con.execute(f"select count(*) from read_parquet('{p('proposicoes.parquet')}')").fetchall()[0][0]
        resumo.update(votacoes=n, votos=nv, proposicoes=npr)
        log(f"  câmara: arquivos {anos[0]}–{anos[-1]}: {n} votações, {nv} votos, {npr} proposições")
        _votadas_de_antes(p, cfg, base_anterior, resumo, log)
        _temas(p, tmp, anos, hoje, base_anterior, resumo, log)

        # 5. Tramitação das proposições do Executivo
        execs = con.execute(f"""select distinct p.id from read_parquet('{p('proposicoes.parquet')}') p
                             join read_parquet('{p('autores.parquet')}') a on a.idProposicao = p.id
                             where a.codTipoAutor = '30000' and p.siglaTipo in ({",".join(f"'{t}'" for t in TIPOS_EXECUTIVO)})""").fetchall()
    execs = [r[0] for r in execs]
    tram = {}
    for i, r in em_paralelo(lambda i: json_de(f"{API}/proposicoes/{i}/tramitacoes")["dados"], execs, 8):
        if not isinstance(r, Exception):
            tram[str(i)] = r
    if len(tram) < len(execs) * 0.9:
        raise RuntimeError(f"tramitações: só {len(tram)} de {len(execs)}")
    gravar_json(p("tramitacoes.json"), tram)
    resumo["executivo"] = len(execs)
    log(f"  câmara: tramitação de {len(tram)} proposições do Executivo")
    _orgaos_citados(p, tram, resumo, log)
    _numeros_anteriores(p, base_anterior, resumo, log)
    _objetos_votacao(p, hoje, base_anterior, resumo, log)
    _informacoes_abertas(p, base_anterior, resumo, log)

    # 6 e 7. Eventos e pauta; votações nominais dos últimos dias
    _eventos_e_pauta(p, hoje, resumo, log)
    _votacoes_recentes(p, hoje, resumo)
    return resumo


def _historico_antigos(p, historico, base_anterior, resumo, log):
    """O histórico de quem serviu desde a 56ª legislatura, a de janeiro de 2023, e já deixou a Câmara (/deputados/{id}/historico, testado em 29/12/2026):
    a agenda dos ministros conta quem estava no exercício do mandato no dia, e a troca de legislatura não pode mudar os anos passados. O passado não
    muda, e cada um é lido uma vez. Uma falha aqui não derruba a coleta: de quem faltar, valem as legislaturas do cadastro."""
    alvos = {u.rsplit("/", 1)[-1]: leg for u, leg in duckdb.connect().execute(
        f"select uri, cast(idLegislaturaFinal as int) from read_parquet('{p('cadastro.parquet')}') where try_cast(idLegislaturaFinal as int) >= 56").fetchall()}
    arq, lidos = os.path.join(base_anterior or "", "historico_antigos.json"), {}
    if base_anterior and os.path.exists(arq):
        with open(arq, encoding="utf-8") as f:
            lidos = json.load(f)
    saida = {i: lidos[i] for i, leg in alvos.items() if i not in historico and i in lidos and lidos[i]["legislatura"] == leg}
    faltam, falhas = [i for i in alvos if i not in historico and i not in saida], []
    for i, r in em_paralelo(lambda i: json_de(f"{API}/deputados/{i}/historico")["dados"], faltam, 8, desiste=12):
        if isinstance(r, list):
            saida[i] = {"legislatura": alvos[i], "eventos": [{k: e.get(k) for k in ("dataHora", "situacao")} for e in r if e.get("situacao")]}
        else:
            falhas.append(r or "o serviço parou de responder")
    if falhas:
        resumo["avisos"].append(f"histórico indisponível para {len(falhas)} de {len(alvos)} ex-deputados; {porque(falhas)}")
    gravar_json(p("historico_antigos.json"), saida)
    log(f"  câmara: histórico de {len(saida)} ex-deputados, {len(faltam) - len(falhas)} lidos agora")


_PRAZO = re.compile(r"\((?:de )?(\d\d)/(\d\d)/(\d{4}) a (\d\d)/(\d\d)/(\d{4})\)")
_CHEGOU = re.compile(r"Recebimento de Resposta|Comunicação de resposta")
_MAIS_PRAZO = "Dilatação de Prazo"


def espera_resposta(passos):
    """O que o andamento de um requerimento de informação diz: o ofício que o levou ao ministério, o prazo da resposta e se ela já chegou.

    O andamento é mais novo que o arquivo anual, que sai de madrugada: em 29/12/2026, 16 dos 410 requerimentos "aguardando resposta" já tinham
    a resposta registrada. O prazo que vale é o último aberto. Sem prazo aberto, devolve None."""
    passos = sorted(passos, key=lambda t: (t.get("dataHora") or "", t.get("sequencia") or 0))
    aberto = max((i for i, t in enumerate(passos) if t.get("descricaoTramitacao") == "Abertura de Prazo" and _PRAZO.search(t.get("despacho") or "")), default=None)
    if aberto is None:
        return None
    a, b, c, d, e, f = _PRAZO.search(passos[aberto]["despacho"]).groups()
    oficio = [t for t in passos if t.get("descricaoTramitacao") == "Remessa a Ministério"]
    dia = lambda ls: ls[0]["dataHora"][:10] if ls else None
    return {"inicio": f"{c}-{b}-{a}", "prazo": f"{f}-{e}-{d}", "oficio": re.sub(r"\s+", " ", oficio[-1].get("despacho") or "").strip() if oficio else None, "remessa": dia(oficio[-1:]),
            "resposta": dia([t for t in passos[aberto + 1:] if _CHEGOU.search(t.get("descricaoTramitacao") or "")]),
            "mais_prazo": dia([t for t in passos[aberto + 1:] if _MAIS_PRAZO in (t.get("descricaoTramitacao") or "")])}


def _informacoes_abertas(p, base_anterior, resumo, log):
    """O andamento de cada requerimento de informação à espera de resposta (/proposicoes/{id}/tramitacoes, testado em 29/12/2026): o arquivo
    anual guarda só a última linha, que muitas vezes não é a do prazo. Uma falha aqui não derruba a coleta: o requerimento sem resposta do
    serviço fica com o que se leu antes."""
    alvos = [str(r[0]) for r in duckdb.connect().execute(f"select id from read_parquet('{p('informacoes.parquet')}') where trim(ultimoStatus_descricaoSituacao) = '{ESPERA_RESPOSTA}'").fetchall()]
    arq, lidos = os.path.join(base_anterior or "", "informacoes_abertas.json"), {}
    if base_anterior and os.path.exists(arq):
        with open(arq, encoding="utf-8") as f:
            lidos = json.load(f)
    saida, falhas = {}, []
    for i, r in em_paralelo(lambda i: json_de(f"{API}/proposicoes/{i}/tramitacoes", tentativas=4)["dados"], alvos, 8, desiste=12):
        if isinstance(r, list):
            r = espera_resposta(r)
        else:
            falhas.append(r or "o serviço parou de responder")
            r = lidos.get(i)
        if r:
            saida[i] = r
    if falhas:
        resumo["avisos"].append(f"andamento de {len(falhas)} de {len(alvos)} requerimentos de informação sem resposta: vale o da leitura anterior; {porque(falhas)}")
    gravar_json(p("informacoes_abertas.json"), saida)
    resumo["informacoes_abertas"] = sum(1 for x in saida.values() if not x["resposta"])
    log(f"  câmara: {resumo['informacoes_abertas']} requerimentos de informação à espera de resposta, entre {len(alvos)} com andamento lido")


def _orgaos_citados(p, tram, resumo, log):
    """Nome dos órgãos citados na tramitação do Executivo e na situação atual de todas as proposições.

    A tramitação traz só a sigla (PLEN, SECAP(SGM), PL233823) e o endereço do órgão. O serviço /orgaos devolve nome,
    apelido e tipo, e aceita vários identificadores ou várias siglas de uma vez (parâmetros id e sigla). O que já foi
    buscado fica guardado: a rotina rápida só pergunta pelo que apareceu de novo. Uma falha aqui não derruba a
    coleta: sem o nome, a tela mostra a sigla.
    """
    arq = p("orgaos_citados.json")
    conhecidos = []
    if os.path.exists(arq):
        with open(arq, encoding="utf-8") as f:
            conhecidos = json.load(f)
    por_id = {str(o["id"]): o for o in conhecidos}
    ids, siglas = set(), set()
    for passos in tram.values():
        for t in passos:
            oid = (t.get("uriOrgao") or "").rstrip("/").rsplit("/", 1)[-1]
            if t.get("siglaOrgao") and oid.isdigit():
                ids.add(oid)
                siglas.add(t["siglaOrgao"])
    try:
        da_situacao = {r[0] for r in duckdb.connect().execute(
            f"select distinct ultimoStatus_siglaOrgao from read_parquet('{p('proposicoes.parquet')}')").fetchall() if r[0]}
        novos = []
        faltam = sorted(ids - set(por_id), key=int)
        for i in range(0, len(faltam), 80):
            novos += _paginado(f"{API}/orgaos?id={','.join(faltam[i:i + 80])}", 100)
        tem_sigla = {o["sigla"] for o in conhecidos + novos}
        so_sigla = sorted(da_situacao - siglas - tem_sigla)
        for i in range(0, len(so_sigla), 40):
            achados, vistos = _paginado(f"{API}/orgaos?sigla={urllib.parse.quote(','.join(so_sigla[i:i + 40]))}", 100), set()
            for o in achados:      # uma sigla pode ter mais de um órgão ao longo do tempo: fica o primeiro
                if o["sigla"] not in vistos:
                    vistos.add(o["sigla"])
                    novos.append(o)
        conhecidos += [{k: o.get(k) for k in ("id", "sigla", "nome", "apelido", "tipoOrgao")} for o in novos]
    except Exception as e:  # noqa: BLE001 - o nome do órgão é acabamento: a coleta segue com a sigla
        resumo["avisos"].append(f"nome dos órgãos não atualizado ({str(e)[:120]}): a tela mostra a sigla")
    gravar_json(arq, conhecidos)
    resumo["orgaos_citados"] = len(conhecidos)
    log(f"  câmara: nome de {len(conhecidos)} órgãos citados na tramitação e na situação das proposições")


def _eventos_e_pauta(p, hoje, resumo, log):
    """Eventos e pauta: da semana passada até três semanas à frente."""
    ini = hoje - dt.timedelta(days=hoje.weekday() + 7)
    fim = ini + dt.timedelta(days=34)
    eventos = _paginado(f"{API}/eventos?dataInicio={ini}&dataFim={fim}&ordem=ASC&ordenarPor=dataHoraInicio", 100)
    delib = [e for e in eventos if "eliberativ" in (e.get("descricaoTipo") or "") and e.get("situacao") != "Cancelada"]
    for e, r in em_paralelo(lambda e: json_de(f"{API}/eventos/{e['id']}/pauta")["dados"], delib, 8):
        e["pauta"] = None if isinstance(r, Exception) else r
    gravar_json(p("eventos.json"), {"inicio": ini.isoformat(), "fim": fim.isoformat(), "eventos": eventos})
    resumo["eventos"] = len(eventos)
    log(f"  câmara: {len(eventos)} eventos de {ini} a {fim}, {len(delib)} com pauta")


def _votacoes_recentes(p, hoje, resumo):
    """Votações nominais do Plenário nos últimos dias, pela API (os arquivos anuais saem uma vez por dia)."""
    rec = _paginado(f"{API}/votacoes?idOrgao=180&dataInicio={hoje - dt.timedelta(days=3)}&dataFim={hoje}&ordem=DESC&ordenarPor=dataHoraRegistro", 200)
    def det_vot(v):
        votos = json_de(f"{API}/votacoes/{v['id']}/votos")["dados"]
        orient = json_de(f"{API}/votacoes/{v['id']}/orientacoes")["dados"] if votos else []
        return {"votos": votos, "orientacoes": orient}
    for v, r in em_paralelo(det_vot, rec, 6):
        v.update({"votos": [], "orientacoes": []} if isinstance(r, Exception) else r)
    gravar_json(p("votacoes_recentes.json"), rec)
    resumo["votacoes_recentes"] = len(rec)


def coletar_rapida(destino, cfg, base_anterior, resumo_anterior, hoje=None, log=print):
    """Coleta rápida, para os horários do dia: parte do último dado completo e refaz só o que muda durante o dia.

    Refaz agenda e pauta, votações nominais dos últimos dias e a tramitação das proposições do Executivo que
    andaram ontem ou hoje. Deputados, partidos, comissões e arquivos anuais ficam como na coleta completa,
    que roda de madrugada, depois que a Câmara refaz os arquivos (entre 1h e 4h10, medido em 30/11/2026).
    """
    hoje = hoje or dt.date.today()
    shutil.copytree(base_anterior, destino, ignore=shutil.ignore_patterns("_coleta.json"))
    p = lambda n: os.path.join(destino, n)
    resumo = {k: v for k, v in (resumo_anterior or {}).items() if k != "avisos"} | {"avisos": []}
    _eventos_e_pauta(p, hoje, resumo, log)
    _votacoes_recentes(p, hoje, resumo)
    # Tramitação: o serviço de proposições filtra pelo período de tramitação (dataInicio e dataFim)
    with open(p("tramitacoes.json"), encoding="utf-8") as f:
        tram = json.load(f)
    andaram = _paginado(f"{API}/proposicoes?dataInicio={hoje - dt.timedelta(days=1)}&dataFim={hoje}&ordem=ASC&ordenarPor=id", 100)
    alvo = sorted({str(x["id"]) for x in andaram} & set(tram))
    falhas = 0
    for i, r in em_paralelo(lambda i: json_de(f"{API}/proposicoes/{i}/tramitacoes")["dados"], alvo, 6):
        if isinstance(r, Exception):
            falhas += 1
        else:
            tram[i] = r
    if falhas:
        resumo["avisos"].append(f"tramitação não atualizada para {falhas} proposições do Executivo (vale a da coleta completa)")
    gravar_json(p("tramitacoes.json"), tram)
    _orgaos_citados(p, tram, resumo, log)
    resumo["tramitacoes_atualizadas"] = len(alvo) - falhas
    log(f"  câmara (rápida): {resumo['votacoes_recentes']} votações recentes; tramitação refeita para {len(alvo) - falhas} proposições do Executivo")
    return resumo
