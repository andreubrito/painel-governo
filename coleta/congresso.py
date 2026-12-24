"""Coletor do Congresso Nacional (serviços do Senado): MPs, vetos, prazos e sessões conjuntas.

Grava em dados/base/congresso/:
  mpv.json, prazos.json, vetos.json, agenda_cn.json, processos_presidencia.json
  processos_executivo.json: as medidas provisórias e os projetos do Executivo, com o desfecho e a lei gerada
  processos_prazos.json: de cada prazo, a proposição, a situação dela e quem a apresentou
  processos_citados.json: o registro no Senado das proposições antigas que um prazo ou um veto cita
  vetos_totais.json: os vetos totais desde o ano anterior ao inicial e como cada um terminou
  vetos_saidos.json: os vetos que estavam na coleta anterior e saíram da lista, com a situação de cada um no
  serviço de processos do Senado (a validação só aceita uma queda grande de vetos quando a fonte confirma que
  os que saíram não tramitam mais: deliberados numa sessão conjunta, prejudicados etc.)
"""
import datetime as dt
import json
import os
import re

from .fontes import SENADO_API as API
from .http import em_paralelo, gravar_json, json_de


def _lista(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def _chave_veto(v):
    m = v.get("Materia") or {}
    return f"VET {m.get('Numero')}/{m.get('Ano')}"


def _conferir_saidos(vetos, base_anterior, log):
    """Vetos da coleta anterior que não estão na lista nova, com a situação de cada um no serviço de processos.

    Uma sessão conjunta pode deliberar dezenas de vetos de uma vez (17/12/2026: 34 de uma vez, e a lista caiu de
    118 para 82). Uma resposta cortada da fonte também derruba o número. A diferença está no processo de cada
    veto que saiu: deliberado ou prejudicado não tramita mais; numa resposta cortada, ele continua tramitando."""
    arq = os.path.join(base_anterior or "", "vetos.json")
    if not base_anterior or not os.path.exists(arq):
        return None
    with open(arq, encoding="utf-8") as f:
        antes = json.load(f)
    agora = {_chave_veto(v) for v in vetos}
    saidos = [v for v in antes if _chave_veto(v) not in agora]

    def situacao(v):
        m = v["Materia"]
        r = json_de(f"{API}/processo?sigla=VET&numero={m['Numero']}&ano={m['Ano']}")
        r = [x for x in r if x.get("identificacao") == _chave_veto(v)]
        if len(r) != 1:
            raise ValueError(f"{len(r)} processos com a identificação {_chave_veto(v)}")
        return r[0]

    lista = []
    for v, r in em_paralelo(situacao, saidos, 4):
        item = {"veto": _chave_veto(v), "codigo": (v.get("Materia") or {}).get("Codigo"), "assunto": v.get("Assunto")}
        if isinstance(r, Exception):
            item["erro"] = f"{type(r).__name__}: {r}"[:200]
        else:
            item.update(tramitando=r.get("tramitando"), situacao=r.get("situacaoAtual"), atualizado=r.get("dataUltimaAtualizacao"))
        lista.append(item)
    encerrados = sum(1 for x in lista if x.get("tramitando") == "Não")
    if lista:
        log(f"  congresso: {len(lista)} vetos saíram da lista desde a coleta anterior; {encerrados} sem tramitação no processo do Senado")
    return lista


PRESIDENCIA = "autor=Presid%C3%AAncia%20da%20Rep%C3%BAblica"


def _executivo(cfg, hoje, base_anterior, resumo):
    """O que o Executivo mandou desde o ano inicial, com o desfecho (lei gerada, perda da eficácia, retirada).

    A Câmara deixa de atualizar o registro dela quando a matéria sai de lá. Um pedido por ano ou por tipo; testado em
    23/12/2026. Uma consulta que falha não derruba os prazos e os vetos: vale, com aviso, o que a coleta anterior trouxe."""
    pedidos = [f"sigla={s}&ano={a}" for s in ("MPV", "PLN") for a in range(cfg["ano_inicial"], hoje.year + 1)] + [f"sigla={s}&{PRESIDENCIA}" for s in ("PL", "PLP", "PEC")]
    respostas = [r for _, r in em_paralelo(lambda q: json_de(f"{API}/processo?{q}"), pedidos, 4)]
    lidos = {m["id"]: m for r in respostas if not isinstance(r, Exception) for m in r}
    falhas = sum(isinstance(r, Exception) for r in respostas)
    if falhas:
        arq = os.path.join(base_anterior or "", "processos_executivo.json")
        if base_anterior and os.path.exists(arq):
            with open(arq, encoding="utf-8") as f:
                lidos = {**{m["id"]: m for m in json.load(f)}, **lidos}
        resumo["avisos"].append(f"desfecho das proposições do Executivo: {falhas} de {len(pedidos)} consultas sem resposta; vale a da coleta anterior, se houver")
    return list(lidos.values())


def _iniciativa(processo):
    """Quem apresentou a proposição, como a lista de processos escreve: "Senador Paulo Paim (PT/RS)".

    No registro da segunda Casa, a autoria é só "Câmara dos Deputados"; o nome vem no detalhe do processo."""
    nomes = []
    for a in processo.get("autoriaIniciativa") or []:
        cargo = {"DEPUTADO": ("Deputado", "Deputada"), "SENADOR": ("Senador", "Senadora")}.get(a.get("siglaTipo"))
        onde = "/".join(x for x in (a.get("siglaPartido"), a.get("uf")) if x)
        nomes.append(f"{cargo[a.get('sexo') == 'F']} {a.get('autor')}" + (f" ({onde})" if onde else "") if cargo else a.get("autor"))
    return [n for n in nomes if n]


def _outros_numeros(processo):
    """Os outros números da mesma proposição: "PLS 284/2012" é também o "PL 2269/2026", número que ganhou ao voltar da Câmara."""
    nums = [f"{x['sigla']} {int(x['numero'])}/{x['ano']}" for x in processo.get("outrosNumeros") or [] if x.get("sigla") and x.get("numero")]
    return list(dict.fromkeys(nums))


NAS_LISTAS = ("PL", "PLP", "PEC", "PDL", "MPV", "PLN")   # pedidas por tipo e ano: aqui, em _executivo; no Senado, em _processos_senado
CAMPOS_CITADA = ("id", "codigoMateria", "identificacao", "objetivo", "autoria", "apelido", "dataApresentacao", "situacaoAtual",
                 "dataSituacaoAtual", "tramitando", "normaGerada")


def _citados(cfg, proc, vetos, base_anterior, resumo):
    """O registro no Senado das proposições que um prazo ou um veto cita e que nenhuma lista por ano traz.

    São as de antes do ano inicial e as de tipo antigo (PLS, PLC). Sem ele, o link do prazo de sanção ou do veto levava a uma
    página vazia: em 24/12/2026 eram 46, entre elas a primeira da capa. Dois pedidos por proposição, no serviço de processos;
    a que já virou lei vem da coleta anterior."""
    citadas = [x.get("inicial") or x.get("identificacao") for x in proc.values()]
    citadas += [f"{m['Sigla']} {m['Numero']}/{m['Ano']}" for m in ((v.get("MateriaVetada") or {}) for v in vetos) if m.get("Sigla")]
    alvos = {}
    for ident in citadas:
        mm = re.match(r"([A-Z]+) (\d+)/(\d{4})", ident or "")
        if mm and (int(mm.group(3)) < cfg["ano_inicial"] or mm.group(1) not in NAS_LISTAS):
            alvos[f"{mm.group(1)}-{int(mm.group(2))}-{mm.group(3)}"] = f"sigla={mm.group(1)}&numero={int(mm.group(2))}&ano={mm.group(3)}"
    arq, antes = os.path.join(base_anterior or "", "processos_citados.json"), {}
    if base_anterior and os.path.exists(arq):
        with open(arq, encoding="utf-8") as f:
            antes = json.load(f)

    def registro(k):
        sigla, _, ano = k.split("-")
        lst = [{c: x[c] for c in CAMPOS_CITADA if x.get(c)} for x in json_de(f"{API}/processo?{alvos[k]}")]
        for x in lst:   # desde 2019 o número é o mesmo nas duas Casas; o de antes pode ter sido trocado
            if x.get("autoria") in ("Câmara dos Deputados", "Senado Federal") or sigla in ("PLS", "PLC") or int(ano) < 2019:
                d = json_de(f"{API}/processo/{x['id']}")
                x.update(iniciativa=_iniciativa(d), outros=_outros_numeros(d))
        return lst

    lidos = {k: antes[k] for k in alvos if any(x.get("normaGerada") for x in antes.get(k) or [])}
    falhas = 0
    for k, r in em_paralelo(registro, [k for k in alvos if k not in lidos], 6):
        if isinstance(r, Exception):
            falhas += 1
            r = antes.get(k) or []
        lidos[k] = r
    if falhas:
        resumo["avisos"].append(f"registro das proposições antigas com prazo ou veto: {falhas} de {len(alvos)} consultas sem resposta; vale o da coleta anterior, se houver")
    return lidos


def _vetos_totais(anos, base_anterior, resumo):
    """Os vetos totais de cada ano e como cada um terminou, na lista anual de vetos e no processo de cada veto.

    Sem isso, a página do projeto parava no que cada Casa anotou. Em 24/12/2026 a Câmara ainda dava como "Aguardando Sanção" o
    PL 4497/2024, vetado em janeiro, e como "Aguardando Apreciação do Veto" o PL 715/2023, cujo veto o Congresso derrubou em
    17/12. Nos dias seguintes à sessão o processo diz só "VETO DELIBERADO PELO PLENÁRIO"; o resultado está no registro da sessão."""
    lidos, erros = [], []
    for a, r in em_paralelo(lambda a: (json_de(f"{API}/materia/vetos/{a}"), json_de(f"{API}/processo?sigla=VET&ano={a}")), anos, 3):
        if isinstance(r, Exception):
            erros.append(str(a))
            continue
        proc = {x.get("identificacao"): x for x in r[1]}
        for v in _lista(((r[0].get("ListaVetosAnoCN") or {}).get("Vetos") or {}).get("Veto")):
            mv, x = v.get("MateriaVetada") or {}, proc.get(_chave_veto(v)) or {}
            if v.get("Total") != "Sim" or not mv.get("Sigla") or not x:
                continue
            lidos.append({"veto": _chave_veto(v), "codigo": v.get("Codigo"), "materia": f"{mv['Sigla']} {mv['Numero']}/{mv['Ano']}", "id": x.get("id"),
                          "ementa": (v.get("Materia") or {}).get("Ementa"),
                          "tramitando": x.get("tramitando"), "situacao": x.get("situacaoAtual"), "data": x.get("dataDeliberacao") or x.get("dataSituacaoAtual"),
                          "deliberacao": x.get("siglaTipoDeliberacao"), "norma": x.get("normaGerada")})
    for x, r in em_paralelo(lambda x: json_de(f"{API}/processo/{x['id']}"), [x for x in lidos if x["tramitando"] == "Não" and not x["deliberacao"]], 4):
        if not isinstance(r, Exception):
            sessoes = [i.get("descricao") or "" for a in r.get("autuacoes") or [] for i in a.get("informesLegislativos") or []]
            x["sessao"] = next((re.sub(r"\s+", " ", t).strip() for t in reversed(sessoes) if t.lstrip().startswith("(Sess")), None)
    arq = os.path.join(base_anterior or "", "vetos_totais.json")
    if erros and base_anterior and os.path.exists(arq):
        with open(arq, encoding="utf-8") as f:
            lidos += [x for x in json.load(f) if x["veto"].split("/")[-1] in erros]
    if erros:
        resumo["avisos"].append(f"vetos totais de {', '.join(sorted(erros))}: sem resposta; valem os da coleta anterior, se houver")
    return sorted(lidos, key=lambda x: (x["veto"].split("/")[-1], int(x["veto"].split()[1].split("/")[0])))


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    hoje = hoje or dt.date.today()
    os.makedirs(destino, exist_ok=True)
    p = lambda n: os.path.join(destino, n)
    resumo = {"avisos": []}

    mpv = json_de(f"{API}/processo?sigla=MPV&tramitando=S")
    # recentes também (inclui as que perderam eficácia ou viraram lei nos últimos 30 dias)
    rec = json_de(f"{API}/processo?sigla=MPV&numdias=30")
    vistos = {m["id"] for m in mpv}
    mpv += [m for m in rec if m["id"] not in vistos]
    gravar_json(p("mpv.json"), mpv)
    executivo = _executivo(cfg, hoje, base_anterior, resumo)
    gravar_json(p("processos_executivo.json"), executivo)

    prazos = json_de(f"{API}/processo/prazo?dataReferencia={hoje}")
    gravar_json(p("prazos.json"), prazos)
    # identificação de cada processo com prazo (o serviço de prazos traz só o idProcesso)
    ids = sorted({x["idProcesso"] for x in prazos if x.get("idProcesso")})
    proc = {}
    for i, r in em_paralelo(lambda i: json_de(f"{API}/processo/{i}"), ids, 8):
        if isinstance(r, Exception):
            continue
        proc[str(i)] = {"identificacao": r.get("identificacao"), "codigoMateria": r.get("codigoMateria"), "situacao": r.get("situacaoAtual"),
                        "ementa": (r.get("conteudo") or {}).get("ementa"), "casaIniciadora": r.get("siglaCasaIniciadora"),
                        "inicial": r.get("identificacaoProcessoInicial"), "tipo": r.get("descricaoSigla"), "tramitando": r.get("tramitando"),
                        "dataSituacao": r.get("dataSituacaoAtual"), "apresentacao": (r.get("documento") or {}).get("dataApresentacao"),
                        "iniciativa": _iniciativa(r), "outros": _outros_numeros(r)}
    if len(proc) < len(ids) * 0.9:
        resumo["avisos"].append(f"identificação de processos com prazo: {len(proc)} de {len(ids)}")
    gravar_json(p("processos_prazos.json"), proc)

    vet = json_de(f"{API}/materia/vetos/aposrcn")
    vetos = _lista(((vet.get("VetosAposRcnTramitandoCN") or {}).get("Vetos") or {}).get("Veto"))
    gravar_json(p("vetos.json"), vetos)
    citados = _citados(cfg, proc, vetos, base_anterior, resumo)
    gravar_json(p("processos_citados.json"), citados)
    resumo["citados"] = len(citados)
    totais = _vetos_totais(range(cfg["ano_inicial"] - 1, hoje.year + 1), base_anterior, resumo)
    gravar_json(p("vetos_totais.json"), totais)
    resumo["vetos_totais"] = len(totais)
    saidos = _conferir_saidos(vetos, base_anterior, log)
    if saidos is not None:
        gravar_json(p("vetos_saidos.json"), saidos)
        situacoes = {}
        for x in saidos:
            if x.get("tramitando") == "Não":
                situacoes[x["situacao"] or "sem situação"] = situacoes.get(x["situacao"] or "sem situação", 0) + 1
        resumo["vetos_saidos"] = {"total": len(saidos), "sem_tramitacao": sum(situacoes.values()), "situacoes": situacoes,
                                  "ainda_tramitando": [x["veto"] for x in saidos if x.get("tramitando") == "Sim"][:10],
                                  "sem_resposta": [x["veto"] for x in saidos if "erro" in x][:10]}

    ini = hoje - dt.timedelta(days=hoje.weekday() + 7)
    fim = hoje + dt.timedelta(days=60)
    a = json_de(f"{API}/plenario/agenda/cn/{ini:%Y%m%d}/{fim:%Y%m%d}")
    gravar_json(p("agenda_cn.json"), _lista(((a.get("AgendaPlenarioCN") or {}).get("Sessoes") or {}).get("Sessao")))

    pres = json_de(f"{API}/processo?{PRESIDENCIA}&tramitando=S")
    gravar_json(p("processos_presidencia.json"), pres)

    em_vigor = [m for m in mpv if m.get("tramitando") == "Sim" and "ANTES DA EC 32" not in (m.get("situacaoAtual") or "") and (m.get("situacaoAtual"))]
    resumo.update(mpv_tramitando=len(em_vigor), prazos=len(prazos), vetos=len(vetos), processos_presidencia=len(pres), processos_executivo=len(executivo))
    log(f"  congresso: {len(em_vigor)} MPs em tramitação, {len(vetos)} vetos, {len(prazos)} prazos vigentes")
    return resumo
