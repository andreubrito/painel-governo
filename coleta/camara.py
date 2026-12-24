"""Coletor da Câmara dos Deputados (API v2 e arquivos anuais).

Grava em dados/base/camara/:
  deputados_atuais.json, deputados_legislatura.json, historico.json, cadastro.parquet
  partidos.json, blocos.json, lideres.json, comissoes.json
  votacoes.parquet, votos.parquet, orientacoes.parquet, votacoes_proposicoes.parquet
  proposicoes.parquet, autores.parquet
  eventos.json, tramitacoes.json, orgaos_citados.json, votacoes_recentes.json

coletar() é a coleta completa (madrugada); coletar_rapida() refaz só o que muda durante o dia.
"""
import datetime as dt
import json
import os
import shutil
import tempfile
import urllib.parse

import duckdb

from .fontes import CAMARA_API as API, CAMARA_ARQ as ARQ
from .http import baixar_arquivo, em_paralelo, gravar_json, json_de

TIPOS_PROP = ("PL", "PLP", "PEC", "MPV", "PLN", "PDL", "PLV")
TIPOS_EXECUTIVO = ("PL", "PLP", "PEC", "MPV", "PLN")


def _paginado(url, itens=100):
    sep = "&" if "?" in url else "?"
    prox = f"{url}{sep}itens={itens}"
    saida = []
    while prox:
        d = json_de(prox)
        saida.extend(d.get("dados", []))
        prox = next((l["href"] for l in d.get("links", []) if l.get("rel") == "next"), None)
    return saida


def coletar(destino, cfg, hoje=None, log=print):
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
    historico, falhas = {}, 0
    for i, r in res:
        if isinstance(r, Exception):
            falhas += 1
        else:
            historico[str(i)] = r
    if falhas > len(ids) * 0.05:
        raise RuntimeError(f"histórico de deputados: {falhas} falhas em {len(ids)}")
    if falhas:
        resumo["avisos"].append(f"histórico indisponível para {falhas} deputados")
    gravar_json(p("historico.json"), historico)

    with tempfile.TemporaryDirectory() as tmp:
        cad = os.path.join(tmp, "deputados.csv")
        baixar_arquivo(f"{ARQ}/deputados/csv/deputados.csv", cad)
        duckdb.sql(f"""copy (select * from read_csv('{cad}', all_varchar=true, header=true, delim=';', quote='"', strict_mode=false))
                     to '{p("cadastro.parquet")}' (format parquet)""")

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
        erros = [f"{t[0]}-{t[1]}" for t, r in res if isinstance(r, Exception) and f"{t[0]}-{t[1]}" not in novos]
        if erros:
            raise RuntimeError("arquivos anuais indisponíveis: " + ", ".join(erros))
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
        con.sql(f"""copy (select id, siglaTipo, numero, ano, descricaoTipo, ementa, keywords, dataApresentacao, urlInteiroTeor,
                            ultimoStatus_dataHora, ultimoStatus_uriRelator, ultimoStatus_siglaOrgao, ultimoStatus_regime,
                            ultimoStatus_descricaoTramitacao, ultimoStatus_descricaoSituacao, ultimoStatus_despacho,
                            ultimoStatus_apreciacao, uriPropPrincipal
                     from {rc('proposicoes')} where siglaTipo in ({tipos})) to '{p('proposicoes.parquet')}' (format parquet)""")
        con.sql(f"""copy (select a.idProposicao, a.idDeputadoAutor, a.codTipoAutor, a.tipoAutor, a.nomeAutor, a.siglaPartidoAutor,
                            a.siglaUFAutor, a.ordemAssinatura, a.proponente
                     from {rc('proposicoesAutores')} a
                     where a.idProposicao in (select id from read_parquet('{p('proposicoes.parquet')}')))
                     to '{p('autores.parquet')}' (format parquet)""")
        n = con.execute(f"select count(*) from read_parquet('{p('votacoes.parquet')}')").fetchall()[0][0]
        nv = con.execute(f"select count(*) from read_parquet('{p('votos.parquet')}')").fetchall()[0][0]
        npr = con.execute(f"select count(*) from read_parquet('{p('proposicoes.parquet')}')").fetchall()[0][0]
        resumo.update(votacoes=n, votos=nv, proposicoes=npr)
        log(f"  câmara: arquivos {anos[0]}–{anos[-1]}: {n} votações, {nv} votos, {npr} proposições")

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

    # 6 e 7. Eventos e pauta; votações nominais dos últimos dias
    _eventos_e_pauta(p, hoje, resumo, log)
    _votacoes_recentes(p, hoje, resumo)
    return resumo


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
