"""Coletor do Senado Federal (Dados Abertos Legislativos, serviços vigentes).

Grava em dados/base/senado/:
  senadores.json, detalhes.json (filiações, mandatos, comissões por senador)
  blocos.json, liderancas.json, mesa.json, comissoes.json
  votacoes.json (votos nominais por ano), orientacoes.json
  agenda_plenario.json, agenda_comissoes.json, processos_pl.json
  processos_senado.json (situação, lei gerada, apelido e autoria de cada proposição que passou pelo Senado desde 2019)
  resultados_plenario.json (o que o Plenário do Senado e as sessões conjuntas decidiram, mês a mês, com o texto oficial)
  indicacoes.json (autoridades e embaixadores que o Presidente indicou e que dependem do Senado)
  convocacoes.json (requerimentos de convocação apresentados nas comissões e no Plenário do Senado)
  informacoes.json (requerimentos de informação a ministro)

coletar() é a coleta completa (madrugada); coletar_rapida() refaz só o que muda durante o dia.
"""
import datetime as dt
import json
import os
import re
import shutil

import duckdb

from .fontes import SENADO_API as API
from .http import em_paralelo, gravar_json, guardar_anterior, json_de, porque
from .processo import CASAS, detalhe


TIPOS_AUTORIA = ("PL", "PLP", "PEC", "PDL")


def _lista(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def coletar(destino, cfg, hoje=None, log=print, base_camara=None, base_anterior=None):
    hoje = hoje or dt.date.today()
    anos = list(range(cfg["ano_inicial"], hoje.year + 1))
    os.makedirs(destino, exist_ok=True)
    p = lambda n: os.path.join(destino, n)
    resumo = {"avisos": []}

    # 1. Senadores em exercício e detalhes
    d = json_de(f"{API}/senador/lista/atual")
    sen = _lista(d["ListaParlamentarEmExercicio"]["Parlamentares"]["Parlamentar"])
    gravar_json(p("senadores.json"), sen)
    resumo["senadores_em_exercicio"] = len(sen)
    codigos = [s["IdentificacaoParlamentar"]["CodigoParlamentar"] for s in sen]

    def det(c):
        out = {}
        for k in ("filiacoes", "mandatos", "comissoes"):
            out[k] = json_de(f"{API}/senador/{c}/{k}")
        # Autoria (serviço /processo, testado em 26/11/2026): só projetos e propostas de emenda
        aut = json_de(f"{API}/processo?codigoParlamentarAutor={c}&tramitouLegislaturaAtual=S")
        out["autorias"] = [{k: x.get(k) for k in ("id", "identificacao", "ementa", "dataApresentacao", "situacaoAtual", "dataSituacaoAtual",
                                                  "tramitando", "codigoMateria", "casaIdentificadora", "normaGerada")}
                           | {"autoria": (x.get("autoria") or "")[:160]}
                           for x in aut if (x.get("identificacao") or "").split(" ")[0] in TIPOS_AUTORIA]
        return out
    detalhes, falhas = {}, []
    for c, r in em_paralelo(det, codigos, 8):
        if isinstance(r, Exception):
            falhas.append(r)
        else:
            detalhes[c] = r
    if len(falhas) > 4:
        raise RuntimeError(f"detalhes de {len(falhas)} senadores sem resposta; {porque(falhas)}")
    if falhas:
        resumo["avisos"].append(f"detalhes indisponíveis para {len(falhas)} senadores")
    gravar_json(p("detalhes.json"), detalhes)
    log(f"  senado: {len(sen)} senadores em exercício")

    # 1b. Senadores das três últimas legislaturas, com os períodos de exercício (serviço testado em 15/12/2026): liga o
    # autor de uma emenda parlamentar ao senador, inclusive quem já saiu. Uma falha aqui não derruba a fonte.
    leg = cfg["legislatura_atual"]
    try:
        d = json_de(f"{API}/senador/lista/legislatura/{leg - 2}/{leg}", tempo=180)
        todos = _lista(d["ListaParlamentarLegislatura"]["Parlamentares"]["Parlamentar"])
        gravar_json(p("senadores_legislaturas.json"), todos)
        resumo["senadores_legislaturas"] = len(todos)
    except Exception as e:
        anterior = os.path.join(base_anterior or "", "senadores_legislaturas.json")
        if base_anterior and os.path.exists(anterior):
            shutil.copy(anterior, p("senadores_legislaturas.json"))
        resumo["avisos"].append(f"senadores das legislaturas {leg - 2} a {leg} indisponíveis ({type(e).__name__}); vale a lista anterior")

    # 2. Blocos, lideranças, comissões
    gravar_json(p("blocos.json"), _lista(json_de(f"{API}/composicao/lista/blocos")["ListaBlocoParlamentar"]["Blocos"]["Bloco"]))
    gravar_json(p("liderancas.json"), json_de(f"{API}/composicao/lideranca?vigente=S"))
    try:   # a Mesa (Comissão Diretora). Uma falha aqui não derruba a fonte
        mesa = [x for c in _lista(json_de(f"{API}/composicao/mesaSF")["MesaSenado"]["Colegiados"]["Colegiado"]) for x in _lista(c["Cargos"]["Cargo"])]
        if not any("PRESIDENTE" in _lista(x.get("Cargo")) for x in mesa):
            raise ValueError("sem presidente na resposta")
        gravar_json(p("mesa.json"), mesa)
    except Exception as e:
        guardar_anterior(p("mesa.json"), base_anterior, "Mesa do Senado", e, resumo)
    col = json_de(f"{API}/comissao/lista/colegiados")
    colegiados = _lista(col["ListaColegiados"]["Colegiados"]["Colegiado"])
    perm = [c for c in colegiados if c.get("SiglaCasa") == "SF" and (c.get("DescricaoTipoColegiado") or "").startswith("Comissão Permanente")]
    comissoes = []
    for c, r in em_paralelo(lambda c: json_de(f"{API}/comissao/{c['Codigo']}"), perm, 6):
        if isinstance(r, Exception):
            resumo["avisos"].append(f"comissão {c.get('Sigla')}: sem composição")
            continue
        comissoes.append({"lista": c, "detalhe": r})
    gravar_json(p("comissoes.json"), comissoes)
    resumo["comissoes"] = len(comissoes)
    log(f"  senado: {len(comissoes)} comissões permanentes")

    # 3. Votações nominais e orientações, ano a ano (limite do serviço: um ano por consulta)
    votacoes, orient = [], []
    for ano in anos:
        ini, fim = dt.date(ano, 1, 1), min(dt.date(ano, 12, 31), hoje)
        votacoes += json_de(f"{API}/votacao?dataInicio={ini}&dataFim={fim}", tempo=180)
        orient += json_de(f"{API}/plenario/votacao/orientacaoBancada/{ini:%Y%m%d}/{fim:%Y%m%d}", tempo=180).get("votacoes", [])
    gravar_json(p("votacoes.json"), votacoes)
    gravar_json(p("orientacoes.json"), orient)
    resumo.update(votacoes=len(votacoes), orientacoes=len(orient))
    log(f"  senado: {len(votacoes)} votações nominais e {len(orient)} com orientação ({anos[0]}–{anos[-1]})")

    # 4 e 5. Agenda; resultado do Plenário (inclui o que se decidiu sem votação nominal)
    _agenda(p, hoje, log)
    _resultados(p, hoje, log, resumo, base_anterior, cfg["ano_inicial"])
    # 6. Situação de cada proposição no Senado: as remetidas pela Câmara e todas as que passaram por lá, com as votadas acima
    _processos_camara(p, resumo, log, base_camara, base_anterior)
    _processos_senado(p, cfg, hoje, resumo, log, base_camara, base_anterior)
    _indicacoes(p, cfg, hoje, resumo, log, base_anterior)
    _convocacoes(p, cfg, hoje, resumo, log, base_anterior)
    return resumo


CAMPOS_INDICACAO = ("identificacao", "codigoMateria", "ementa", "tipoConteudo", "dataApresentacao", "situacaoAtual", "dataSituacaoAtual", "siglaTipoDeliberacao",
                    "dataDeliberacao", "tramitando", "urlDocumento")


def _indicacoes(p, cfg, hoje, resumo, log, base_anterior):
    """As pessoas que o Presidente indicou e que precisam da aprovação do Senado: tribunais, agências reguladoras, Banco Central, CVM,
    Procuradoria-Geral e embaixadas (serviço /processo?sigla=MSF&ano=, testado em 29/12/2026). A mensagem de indicação (MSF) diz o nome, o cargo
    e a situação. Uma falha aqui não derruba a coleta: vale a lista anterior."""
    try:
        lista = []
        for ano in range(cfg["ano_inicial"], hoje.year + 1):
            lista += [{k: x.get(k) for k in CAMPOS_INDICACAO} for x in json_de(f"{API}/processo?sigla=MSF&ano={ano}", tempo=120)
                      if (x.get("tipoConteudo") or "").startswith("Indicação")]
        if not lista:
            raise ValueError("nenhuma indicação na resposta")
        gravar_json(p("indicacoes.json"), lista)
        resumo["indicacoes"] = len(lista)
        log(f"  senado: {len(lista)} indicações de autoridades e embaixadores desde {cfg['ano_inicial']}, {sum(1 for x in lista if x['tramitando'] == 'Sim')} à espera")
    except Exception as e:
        guardar_anterior(p("indicacoes.json"), base_anterior, "indicações de autoridades", e, resumo)


CAMPOS_CONVOCACAO = ("identificacao", "codigoMateria", "ementa", "autoria", "dataApresentacao", "situacaoAtual", "dataSituacaoAtual", "tramitando", "urlDocumento")
INFORMACOES = "Informações"      # o tipo de conteúdo que o Senado dá ao requerimento de informação a ministro
ESPERA_RESPOSTA = "AGUARDANDO INFORMAÇÕES"
_PRAZO = re.compile(r"prazo para resposta\W{0,3}(\d\d)/(\d\d)/(\d{4})", re.I)


def prazo_de_resposta(processo):
    """O último dia que o ministro tem para responder: o Senado o escreve no andamento quando manda o ofício ("Prazo para resposta: 17/05/2024.").
    Vale o do andamento mais novo; None se nenhum trouxer."""
    ditos = [(i.get("data") or "", "-".join(reversed(m.groups()))) for a in processo.get("autuacoes") or [] for i in a.get("informesLegislativos") or [] for m in _PRAZO.finditer(i.get("descricao") or "")]
    return max(ditos)[1] if ditos else None


def _prazos(lista, base_anterior, resumo):
    """Põe o prazo nos requerimentos de informação que esperam resposta (/processo/{id}, testado em 29/12/2026). Se o serviço falhar, vale o prazo
    lido antes."""
    esperam = {str(x["id"]): x for x in lista if x["situacaoAtual"] == ESPERA_RESPOSTA and x["tramitando"] == "Sim"}
    lidos = em_paralelo(lambda i: json_de(f"{API}/processo/{i}"), list(esperam), 4, desiste=6)
    falhas = [r or "o serviço parou de responder" for _, r in lidos if not isinstance(r, dict)]
    antes = {}
    if falhas:
        resumo["avisos"].append(f"prazo de {len(falhas)} de {len(esperam)} requerimentos de informação do Senado sem resposta: vale o da leitura anterior; {porque(falhas)}")
        arq = os.path.join(base_anterior or "", "informacoes.json")
        if base_anterior and os.path.exists(arq):
            with open(arq, encoding="utf-8") as f:
                antes = {x["codigoMateria"]: x.get("prazo") for x in json.load(f)}
    for i, r in lidos:
        esperam[i]["prazo"] = prazo_de_resposta(r) if isinstance(r, dict) else antes.get(esperam[i]["codigoMateria"])


def _convocacoes(p, cfg, hoje, resumo, log, base_anterior):
    """Os pedidos de convocação apresentados no Senado (Constituição, art. 50): requerimentos de comissão (REQ) e de Plenário (RQS), no mesmo
    serviço das indicações (testado em 29/12/2026). O serviço não separa a convocação dos outros requerimentos: vale a palavra na ementa, e quem
    decide se o convocado é ministro, e de que pasta, é tratamento/pastas.py. Os requerimentos de informação saem das mesmas respostas, e esses o
    serviço separa pelo tipo de conteúdo; dos que esperam resposta, lê também o prazo. Uma falha aqui não derruba a coleta."""
    try:
        lista, informacoes = [], []
        for (sigla, ano), r in em_paralelo(lambda x: json_de(f"{API}/processo?sigla={x[0]}&ano={x[1]}", tempo=120),
                                           [(s, a) for a in range(cfg["ano_inicial"], hoje.year + 1) for s in ("REQ", "RQS")], 4):
            if isinstance(r, Exception):
                raise r
            lista += [{k: x.get(k) for k in CAMPOS_CONVOCACAO} for x in r if re.search(r"\bconvoca", x.get("ementa") or "", re.I)]
            informacoes += [{k: x.get(k) for k in ("id", *CAMPOS_CONVOCACAO)} for x in r if x.get("tipoConteudo") == INFORMACOES]
        if not lista or not informacoes:
            raise ValueError("nenhuma convocação na resposta" if not lista else "nenhum requerimento de informação na resposta")
        _prazos(informacoes, base_anterior, resumo)
        gravar_json(p("convocacoes.json"), lista)
        gravar_json(p("informacoes.json"), informacoes)
        resumo.update(convocacoes=len(lista), informacoes=len(informacoes))
        log(f"  senado: {len(lista)} requerimentos com convocação e {len(informacoes)} de informação desde {cfg['ano_inicial']}")
    except Exception as e:
        guardar_anterior(p("convocacoes.json"), base_anterior, "requerimentos de convocação", e, resumo)
        guardar_anterior(p("informacoes.json"), base_anterior, "requerimentos de informação", e, resumo)


def _agenda(p, hoje, log):
    """Agenda: Plenário (mês atual e seguinte) e comissões (janela de 30 dias)."""
    ini = hoje - dt.timedelta(days=hoje.weekday() + 7)
    prox_mes = (hoje.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
    sessoes = []
    for ref in (ini.replace(day=1) if ini.month != hoje.month else None, hoje.replace(day=1), prox_mes):
        if ref is None:
            continue
        a = json_de(f"{API}/plenario/agenda/mes/{ref:%Y%m%d}")
        sessoes += _lista(((a.get("AgendaPlenario") or {}).get("Sessoes") or {}).get("Sessao"))
    gravar_json(p("agenda_plenario.json"), sessoes)
    fim_com = ini + dt.timedelta(days=29)
    com = json_de(f"{API}/comissao/agenda/{ini:%Y%m%d}/{fim_com:%Y%m%d}", tempo=180)
    gravar_json(p("agenda_comissoes.json"), com)
    log(f"  senado: agenda com {len(sessoes)} sessões de Plenário")


CAMPOS_ITEM = ("codigoMateria", "siglaMateria", "numeroMateria", "anoMateria", "identificacao", "ementaPapeleta", "autorMateria",
               "DescricaoObjetivoProcesso", "indicadorDeliberacao", "descricaoDeliberacao", "descricaoTipoApreciacao",
               "descricaoTipoPauta", "sequencialItem", "textoResultado")


def _resultados(p, hoje, log, resumo, base_anterior, ano_inicial):
    """Resultado do Plenário do Senado e das sessões conjuntas do Congresso, mês a mês (serviço
    /plenario/resultado/mes/{AAAAMMDD}, testado em 15/12/2026). Traz o que cada sessão decidiu, com o texto oficial do
    resultado, inclusive o que se aprovou sem votação nominal.

    Grava {"AAAA-MM": [sessões]} só com os itens que a sessão apreciou (aprovados, rejeitados, retirados ou com
    apreciação não concluída); o que ficou só na pauta sai. Mês passado não muda: refaz o mês atual e o anterior e
    busca os meses que faltam; os demais vêm da coleta anterior. Se o serviço falha, vale o que já se tinha e o
    aviso vai à página de saúde, sem derrubar o resto do Senado.
    """
    nome = "resultados_plenario.json"
    guardado = {}
    for origem in (p(nome), os.path.join(base_anterior or "", nome)):
        if os.path.exists(origem):
            with open(origem, encoding="utf-8") as f:
                guardado = json.load(f)
            break
    meses, m = [], dt.date(ano_inicial, 1, 1)
    while m <= hoje:
        meses.append(m)
        m = (m + dt.timedelta(days=32)).replace(day=1)
    recentes = {f"{x:%Y-%m}" for x in meses[-2:]}
    buscar = [x for x in meses if f"{x:%Y-%m}" in recentes or f"{x:%Y-%m}" not in guardado]

    def mes(ref):
        d = json_de(f"{API}/plenario/resultado/mes/{ref:%Y%m%d}", tempo=120)
        sessoes = []
        for s in _lista(((d.get("ResultadoPlenario") or {}).get("Sessoes") or {}).get("Sessao")):
            itens = [{k: i.get(k) for k in CAMPOS_ITEM} for i in _lista((s.get("Itens") or {}).get("Item"))
                     if i.get("indicadorDeliberacao") not in (None, "", "N")]
            if itens:
                sessoes.append({k: s.get(k) for k in ("codigoSessao", "dataSessao", "horaSessao", "descricaoTipoSessao", "siglaCasa")}
                               | {"itens": itens})
        return sessoes
    falhas = []
    for ref, r in em_paralelo(mes, buscar, 4):
        if isinstance(r, Exception):
            falhas.append(f"{ref:%m/%Y}")
        else:
            guardado[f"{ref:%Y-%m}"] = r
    gravar_json(p(nome), {k: guardado[k] for k in sorted(guardado)})
    n = sum(len(i["itens"]) for v in guardado.values() for i in v)
    resumo["resultados_plenario"] = n
    if falhas:
        resumo["avisos"].append(f"resultado do Plenário do Senado indisponível para {len(falhas)} mês(es) ({', '.join(falhas[:4])}); vale o da coleta anterior")
    log(f"  senado: resultado do Plenário com {n} itens apreciados ({len(buscar)} mês(es) consultados)")


def _processos_camara(p, resumo, log, base_camara, base_anterior):
    """Situação no Senado das proposições da Câmara já remetidas (mesmo tipo, número e ano desde 2019).

    Depende do dado da Câmara: sem ele, o Senado segue e mantém a ligação da coleta anterior, se houver.
    """
    pq = os.path.join(base_camara or "", "proposicoes.parquet")
    aut = os.path.join(base_camara or "", "autores.parquet")
    if base_camara and not (os.path.exists(pq) and os.path.exists(aut)):
        antigo = os.path.join(base_anterior or "", "processos_pl.json")
        if base_anterior and os.path.exists(antigo):
            shutil.copy(antigo, p("processos_pl.json"))
            with open(antigo, encoding="utf-8") as f:
                resumo["processos_ligados"] = len(json.load(f))
            log("  senado: sem dado da Câmara; mantida a ligação com as proposições da coleta anterior")
        else:
            log("  senado: sem dado da Câmara; ligação com as proposições da Câmara fica para a próxima coleta")
    elif base_camara:
        import duckdb
        alvos = duckdb.execute(f"""select distinct siglaTipo, numero, ano from read_parquet('{pq}') p
            join read_parquet('{aut}') a on a.idProposicao = p.id
            where a.codTipoAutor = '30000' and siglaTipo in ('PL','PLP','PEC')
              and (ultimoStatus_descricaoSituacao ilike '%Senado%' or ultimoStatus_descricaoSituacao ilike '%Norma Jur%'
                   or ultimoStatus_descricaoSituacao ilike '%Sanção%')""").fetchall()
        proc = {}
        for (t, n, a), r in em_paralelo(lambda x: json_de(f"{API}/processo?sigla={x[0]}&numero={x[1]}&ano={x[2]}"), alvos, 6):
            if not isinstance(r, Exception) and r:
                proc[f"{t}-{n}-{a}"] = r
        gravar_json(p("processos_pl.json"), proc)
        resumo["processos_ligados"] = len(proc)


# Situação de cada proposição no Senado, com a lei gerada e o nome de uso. Um pedido por tipo e ano desde 2019, quando o número
# passou a ser o mesmo nas duas Casas (testado em 24/12/2026: 40 listas, 10 MB), e um por proposição mais antiga, ou de outro tipo.
TIPOS_LISTA = ("PL", "PLP", "PEC", "PDL", "PRS")
TIPOS_VOTADOS = TIPOS_LISTA + ("PLC", "PLS", "PDS", "SCD")   # indicação de autoridade e requerimento se decidem no voto
CAMPOS_PROCESSO = ("id", "codigoMateria", "identificacao", "objetivo", "autoria", "apelido", "ementa", "dataApresentacao", "situacaoAtual",
                   "dataSituacaoAtual", "tramitando", "normaGerada")


def _numeros_de_la(base_camara):
    """O número que os projetos do Senado que estão na Câmara tinham lá: o PLS 8/2018 é o PL 2142/2025 (numeros_anteriores.json)."""
    arq = os.path.join(base_camara or "", "numeros_anteriores.json")
    if not base_camara or not os.path.exists(arq):
        return set()
    with open(arq, encoding="utf-8") as f:
        nums = [re.match(r"(\w+) (\d+)/(\d{4})", n).groups() for x in json.load(f).values() if x["senado"] for n in x["antes"]]
    return {(t, int(n), int(a)) for t, n, a in nums if t in ("PLS", "PDS", "PEC")}


def _na_camara(base_camara):
    """(tipo, número, ano) do que a coleta da Câmara traz."""
    arq = os.path.join(base_camara or "", "proposicoes.parquet")
    if not base_camara or not os.path.exists(arq):
        return set()
    return {(t, int(n), int(a)) for t, n, a in duckdb.connect().execute(f"select siglaTipo, numero, ano from read_parquet('{arq}')").fetchall() if n and a}


def _processos_senado(p, cfg, hoje, resumo, log, base_camara, base_anterior):
    """Grava processos_senado.json: {"PL-2023": [...], "PLC-29-2017": [...]}, cada lista com os processos no Senado.

    Sem isto, a que não é do Executivo só tinha a situação da Câmara, que para no envio ao Senado, ou nem isso: em 23/12/2026
    o painel dava a reforma tributária (PEC 45/2019), promulgada em 2023, como parada no Senado.

    Da votada no Plenário que veio da outra Casa, a lista só diz "Câmara dos Deputados": quem apresentou está no detalhe do
    processo, lido uma vez. Só das de antes do ano inicial, das de tipo antigo e das que a Câmara guarda com o número de antes de 2019,
    como o PL 4932/2024, dos celulares na escola, que lá é o PL 104/2015."""
    with open(p("votacoes.json"), encoding="utf-8") as f:
        votadas = {(v["sigla"], v["numero"], v["ano"]) for v in json.load(f) if v.get("numero")}
    with open(p("resultados_plenario.json"), encoding="utf-8") as f:
        votadas |= {(i["siglaMateria"], i["numeroMateria"], i["anoMateria"]) for sessoes in json.load(f).values() for s in sessoes for i in s["itens"]}
    ini = cfg["ano_inicial"]
    votadas = {(t, int(n), int(a)) for t, n, a in votadas if t in TIPOS_VOTADOS and str(n).isdigit() and str(a).isdigit()}
    antigas, na_camara = {x for x in votadas if x[0] not in TIPOS_LISTA or x[2] < ini}, _na_camara(base_camara)
    pedidos = {f"{t}-{a}": f"sigla={t}&ano={a}" for t in TIPOS_LISTA for a in range(2019, hoje.year + 1)}
    pedidos |= {f"{t}-{n}-{a}": f"sigla={t}&numero={n}&ano={a}" for t, n, a in sorted(antigas | _numeros_de_la(base_camara)) if t not in TIPOS_LISTA or a < 2019}
    caminho, antes = os.path.join(base_anterior or "", "processos_senado.json"), {}
    if base_anterior and os.path.exists(caminho):
        with open(caminho, encoding="utf-8") as f:
            antes = json.load(f)
    # a proposição avulsa que já virou lei não é pedida de novo
    proc = {k: antes[k] for k in pedidos if k.count("-") == 2 and any(x.get("normaGerada") for x in antes.get(k) or [])}
    falhas = 0
    for k, r in em_paralelo(lambda k: json_de(f"{API}/processo?{pedidos[k]}", tempo=180), [k for k in pedidos if k not in proc], 6):
        if isinstance(r, Exception):
            falhas += 1
            r = antes.get(k) or []
        proc[k] = [{c: x[c] for c in CAMPOS_PROCESSO if x.get(c)} for x in r]
    if falhas:
        resumo["avisos"].append(f"situação das proposições no Senado: {falhas} de {len(pedidos)} consultas sem resposta; vale a da coleta anterior")

    lidos = {x["id"]: {c: x[c] for c in ("iniciativa", "outros")} for lst in antes.values() for x in lst if "iniciativa" in x}
    faltam, chaves = [], {f"{t} {n}/{a}" for t, n, a in antigas | (votadas - na_camara if na_camara else set())}
    for x in (x for lst in proc.values() for x in lst if x.get("autoria") in CASAS and "iniciativa" not in x and (x.get("identificacao") or "").split(" (")[0] in chaves):
        x.update(lidos.get(x["id"], {}))
        if "iniciativa" not in x:
            faltam.append(x)
    sem = 0
    for x, r in em_paralelo(lambda x: detalhe(x["id"]), faltam, 6, desiste=8):
        if r is None or isinstance(r, Exception):
            sem += 1
        else:
            x.update(r)
    if sem:
        resumo["avisos"].append(f"quem apresentou {sem} de {len(faltam)} proposições votadas no Senado: sem resposta; a página diz só a Casa")
    gravar_json(p("processos_senado.json"), proc)
    resumo["processos_senado"] = sum(len(x) for x in proc.values())
    log(f"  senado: situação de {resumo['processos_senado']} processos de lei e autoria de {len(faltam) - sem} que vieram da outra Casa")


def coletar_rapida(destino, cfg, base_anterior, resumo_anterior, hoje=None, log=print, base_camara=None):
    """Coleta rápida, para os horários do dia: parte do último dado completo e refaz só o que muda durante o dia.

    Refaz as votações nominais e as orientações dos últimos sete dias, a agenda do Plenário e das comissões, a
    situação das proposições no Senado e o resultado do Plenário do mês. Senadores, blocos, lideranças e comissões ficam como na coleta completa da madrugada.
    """
    hoje = hoje or dt.date.today()
    shutil.copytree(base_anterior, destino, ignore=shutil.ignore_patterns("_coleta.json"))
    p = lambda n: os.path.join(destino, n)
    resumo = {k: v for k, v in (resumo_anterior or {}).items() if k != "avisos"} | {"avisos": []}
    # Votações dos últimos 7 dias (o serviço aceita no máximo um ano por consulta; a janela não cruza o ano)
    ini = max(hoje - dt.timedelta(days=7), dt.date(hoje.year, 1, 1))
    novas = json_de(f"{API}/votacao?dataInicio={ini}&dataFim={hoje}", tempo=180)
    orient = json_de(f"{API}/plenario/votacao/orientacaoBancada/{ini:%Y%m%d}/{hoje:%Y%m%d}", tempo=180).get("votacoes", [])
    with open(p("votacoes.json"), encoding="utf-8") as f:
        votacoes = [v for v in json.load(f) if (v.get("dataSessao") or "")[:10] < ini.isoformat()] + novas
    with open(p("orientacoes.json"), encoding="utf-8") as f:
        orientacoes = [o for o in json.load(f) if (o.get("dataInicioVotacao") or "")[:10] < ini.isoformat()] + orient
    gravar_json(p("votacoes.json"), votacoes)
    gravar_json(p("orientacoes.json"), orientacoes)
    resumo.update(votacoes=len(votacoes), orientacoes=len(orientacoes))
    log(f"  senado (rápida): {len(novas)} votações nominais desde {ini}")
    _agenda(p, hoje, log)
    _resultados(p, hoje, log, resumo, None, cfg["ano_inicial"])
    _processos_camara(p, resumo, log, base_camara, base_anterior)
    _processos_senado(p, cfg, hoje, resumo, log, base_camara, base_anterior)
    _indicacoes(p, cfg, hoje, resumo, log, base_anterior)
    return resumo
