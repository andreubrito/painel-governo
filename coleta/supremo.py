"""Coletor das decisões do Supremo Tribunal Federal sobre normas federais.

Os sites do Supremo recusam a leitura automática (testado em 30/12/2026: HTTP 403), e o painel respeita. A fonte é a base de legislação do Senado
Federal, que registra cada acórdão publicado no Diário Oficial da União e o liga, artigo por artigo, à norma de que ele trata.

Serviços do Senado (testados em 30/12/2026, sem chave; https://legis.senado.leg.br/dadosabertos):
  /legislacao/lista?tipo=ADI&ano=2026     os acórdãos de um tipo de ação (ADI, ADPF, ADO, ADCon) assinados no ano
  /legislacao/{id}                        o acórdão: texto oficial, publicações e, em `edivs`, cada norma atingida, o artigo, o efeito e a nota do registro;
                                          o mesmo serviço dá a norma, com a ementa e o nome de uso ("Código de Processo Civil")
  /processo?sigla=PL&numero=1&ano=2026    a situação do projeto que trata de um prazo dado pelo Supremo (textos/supremo/prazos.json)

Grava em dados/base/supremo/:
  decisoes.json     um acórdão por ação, do mais novo ao mais antigo
  normas.json       {id: [nome oficial, nome de uso, ementa]} das normas citadas
  projetos.json     {"PL 1915/2019": situação no Senado}

O registro muda depois de feito (nota, efeito, republicação): a cada leitura o coletor relê os acórdãos dos últimos doze meses e, aos domingos, todos.
A lista de cada ano é sempre lida inteira. O que a base não traz: a ação declaratória de constitucionalidade (ADCon volta vazia), a decisão de um só
ministro e a ação que ainda vai a julgamento.
"""
import datetime as dt
import json
import os
import re

from .fontes import SENADO_API as API
from .http import FalhaDeColeta, em_paralelo, gravar_json, json_de, porque

ANO_INICIAL = 2023
TIPOS = ("ADI", "ADPF", "ADO", "ADCon")
DIAS_RELEITURA = 365
LEITORES = 4          # o serviço aceita até dez pedidos por segundo
TEXTOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "textos", "supremo")


def _lista(x):
    return [] if x is None else x if isinstance(x, list) else [x]


def _iso(d):
    return f"{d[6:10]}-{d[3:5]}-{d[:2]}" if d and re.match(r"\d\d/\d\d/\d{4}", d) else None


def _liso(t):
    return re.sub(r"\s+", " ", t or "").strip()


def lista(tipo, ano):
    """Os acórdãos do tipo no ano. O serviço, sem resultado, responde sem a lista; o tipo é conferido, porque ele já devolveu parecidos."""
    d = json_de(f"{API}/legislacao/lista?tipo={tipo}&ano={ano}", tempo=60)
    docs = _lista(((d.get("ListaDocumento") or {}).get("documentos") or {}).get("documento"))
    return [x for x in docs if x.get("tipo") == tipo and (_iso(x.get("dataassinatura")) or "")[:4] == str(ano)]


def _documento(id_):
    d = _lista(((json_de(f"{API}/legislacao/{id_}", tempo=60).get("DetalheDocumento") or {}).get("documentos") or {}).get("documento"))
    if not d:
        raise FalhaDeColeta(f"{API}/legislacao/{id_}: resposta sem o documento")
    return d[0]


def acordao(d):
    """O registro de um acórdão, só com o que o painel usa."""
    i = d["identificacao"]
    pub = [_iso(p.get("data")) for p in _lista((d.get("publicacoes") or {}).get("publicacao")) if p.get("tipo") == "PUB"]
    normas = [{"id": e.get("codnormaAnterior"), "nome": _liso(e.get("nomeNormaAnterior")), "efeito": _liso(e.get("comentario")), "nota": _liso(e.get("nota")),
               "itens": [[_liso(q.get("dispositivo")), _liso(q.get("comentario"))] for q in _lista((e.get("itens") or {}).get("item"))]}
              for e in _lista((d.get("edivs") or {}).get("ediv"))]
    return {"id": d["id"], "tipo": i["tipo"], "numero": i["numero"], "data": _iso(i["dataassinatura"]), "publicado": min([p for p in pub if p], default=None), "texto": _liso(d.get("ementa")),
            "url": i.get("urlDocumento"), "registro": (d.get("dataAtualizacao") or "")[:10] or None, "normas": normas}


def norma(d):
    """[nome oficial, nome de uso, ementa]. O apelido vem com o código na frente: "LEI-13105-2015-03-16 , Código de Processo Civil (2015) (CPC)"."""
    i = d["identificacao"]
    uso = [x.strip() for x in (i.get("apelido") or "").split(" , ")[1:]]
    return [_liso(i.get("normaNome")), _liso(uso[0]) if uso else None, _liso(d.get("ementa")) or None]


def _guardado(base_anterior, nome, padrao):
    arq = os.path.join(base_anterior or "", nome)
    if base_anterior and os.path.exists(arq):
        with open(arq, encoding="utf-8") as f:
            return json.load(f)
    return padrao


def _projetos(resumo, base_anterior):
    """A situação de cada projeto do Senado citado em textos/supremo/prazos.json. Sem resposta, vale a leitura anterior."""
    with open(os.path.join(TEXTOS, "prazos.json"), encoding="utf-8") as f:
        pedidos = [p for x in json.load(f)["prazos"] for p in x.get("no_senado") or []]
    antes, out = _guardado(base_anterior, "projetos.json", {}), {}

    def ler(p):
        sigla, numero, ano = re.match(r"(\w+) (\d+)/(\d{4})$", p).groups()
        return next(x for x in json_de(f"{API}/processo?sigla={sigla}&numero={numero}&ano={ano}", tempo=60) if x["identificacao"].startswith(p))
    for p, r in em_paralelo(ler, pedidos, 2):
        if isinstance(r, Exception):
            resumo["avisos"].append(f"{p}: o Senado não informou a situação ({type(r).__name__}); {'vale a leitura anterior' if p in antes else 'fica sem ela até a próxima coleta'}")
            r = antes.get(p)
        else:
            r = {k: r.get(k) for k in ("codigoMateria", "ementa", "situacaoAtual", "dataSituacaoAtual", "tramitando", "normaGerada")}
        if r:
            out[p] = r
    return out


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    hoje = hoje or dt.date.today()
    os.makedirs(destino, exist_ok=True)
    resumo = {"avisos": []}
    antes = {x["id"]: x for x in _guardado(base_anterior, "decisoes.json", [])}
    ids, falhas = {}, []
    for (tipo, ano), r in em_paralelo(lambda x: lista(*x), [(t, a) for t in TIPOS for a in range(ANO_INICIAL, hoje.year + 1)], LEITORES):
        if isinstance(r, Exception):
            falhas.append(r)
        else:
            ids.update({x["id"]: _iso(x["dataassinatura"]) for x in r})
    if falhas:
        raise FalhaDeColeta(f"{len(falhas)} listas de acórdãos sem resposta; {porque(falhas)}")
    corte = (hoje - dt.timedelta(days=DIAS_RELEITURA)).isoformat()
    ler = [i for i, d in ids.items() if i not in antes or d >= corte or hoje.weekday() == 6]
    lidos, falhas = {}, []
    for i, r in em_paralelo(lambda i: acordao(_documento(i)), ler, LEITORES, desiste=8):
        if isinstance(r, dict):
            lidos[i] = r
        else:
            falhas.append(r or FalhaDeColeta("o serviço parou de responder"))
    decisoes = [x for x in (lidos.get(i) or antes.get(i) for i in ids) if x]
    if len(decisoes) < len(ids):
        raise FalhaDeColeta(f"{len(ids) - len(decisoes)} de {len(ids)} acórdãos sem resposta e sem leitura anterior; {porque(falhas)}")
    if falhas:
        resumo["avisos"].append(f"{len(falhas)} de {len(ler)} acórdãos não abriram: vale a leitura anterior; {porque(falhas)}")
    decisoes.sort(key=lambda x: (x["data"], x["publicado"] or "", x["tipo"], int(x["numero"])), reverse=True)
    gravar_json(os.path.join(destino, "decisoes.json"), decisoes)

    # as normas atingidas: a ementa e o nome de uso não mudam, e cada uma é lida uma vez
    citadas = sorted({n["id"] for x in decisoes for n in x["normas"] if n["id"]})
    normas = {k: v for k, v in _guardado(base_anterior, "normas.json", {}).items() if k in citadas}
    falhas = []
    for i, r in em_paralelo(lambda i: norma(_documento(i)), [i for i in citadas if i not in normas], LEITORES, desiste=8):
        if isinstance(r, list):
            normas[i] = r
        else:
            falhas.append(r or FalhaDeColeta("o serviço parou de responder"))
    if falhas:
        resumo["avisos"].append(f"{len(falhas)} de {len(citadas)} normas citadas ficam sem a ementa até a próxima leitura; {porque(falhas)}")
    gravar_json(os.path.join(destino, "normas.json"), normas)
    projetos = _projetos(resumo, base_anterior)
    gravar_json(os.path.join(destino, "projetos.json"), projetos)
    resumo.update(decisoes=len(decisoes), com_norma=sum(1 for x in decisoes if x["normas"]), normas_citadas=len(citadas), acordaos_lidos=len(lidos), projetos=len(projetos),
                  tipos={t: sum(1 for x in decisoes if x["tipo"] == t) for t in TIPOS}, ultima_publicacao=max((x["publicado"] or "" for x in decisoes), default="") or None)
    log(f"  supremo: {len(decisoes)} acórdãos desde {ANO_INICIAL} sobre {len(citadas)} normas, {len(lidos)} lidos agora; o mais novo saiu em {resumo['ultima_publicacao']}")
    return resumo
