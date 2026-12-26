"""Quando e por que o prefeito eleito em 2024 deixou o cargo, nas cidades em que hoje governa outra pessoa.

Os cadastros que a base lê não trazem o motivo. Ele sai de dois lugares:

  textos/prefeitos/saidas.json   caso lido em notícia ou ato, com o endereço e a data da fonte (campos em textos/prefeitos/LEIA-ME.md)
  regra do TSE                   o prefeito que disputou outro cargo em 2026 teve de renunciar até 04/04/2026 (Constituição, art. 14, § 6º).
                                 Só vale se quem o sucedeu começou entre março e maio de 2026, ou se não há data da posse. Fora desses meses a
                                 saída teve outra causa ou outra data, e o caso vai para a leitura: em Embu-Guaçu (SP) o eleito concorreu em
                                 2026, mas tinha perdido o mandato um ano antes, por condenação criminal

Cidade em que o eleito voltou não entra: afastamento desfeito não é troca. A cidade sem motivo encontrado entra, dita como tal.
"""
import datetime as dt
import json
import os

from .prefeitos import LEITURAS, RENUNCIA_2026

ARQUIVO = os.path.join(LEITURAS, "saidas.json")
MOTIVOS = {             # substantivos: servem para prefeito e prefeita
    "renuncia_eleicao": "renúncia para concorrer em 2026",
    "renuncia": "renúncia por outro motivo",
    "morte": "morte",
    "cassacao_eleitoral": "cassação pela Justiça Eleitoral",
    "registro": "candidatura barrada pela Justiça Eleitoral",
    "cassacao_camara": "cassação pela Câmara Municipal",
    "condenacao": "perda do mandato por condenação na Justiça",
    "afastamento_judicial": "afastamento pela Justiça",
    "licenca": "licença",
    "nao_encontrado": "motivo não encontrado",
}
TEMPORARIAS = ("afastamento_judicial", "licenca")       # quem saiu ainda pode voltar
POSSE_DA_RENUNCIA = ("2026-03-01", "2026-05-31")
FONTE_TSE = ("Candidatura registrada no TSE", "https://dadosabertos.tse.jus.br/")
DIAS_DE_FOLGA = 60          # quem assumiu bem depois da última saída anotada talvez tenha substituído outra pessoa


def ler_saidas(arquivo=ARQUIVO):
    """{ibge: [saídas lidas, da mais antiga para a mais nova]}; a sem data fica no fim."""
    with open(arquivo, encoding="utf-8") as f:
        d = json.load(f)
    por = {}
    for x in d["saidas"]:
        por.setdefault(x["ibge"], []).append(x)
    return {k: sorted(v, key=lambda x: x["em"] or "9999") for k, v in por.items()}


def fora_do_eleito(n):
    return n["situacao"] not in ("eleito", "a_confirmar")


def _pela_regra(m, n):
    """A renúncia para concorrer, tirada do TSE, ou None quando a data de quem assumiu não combina com ela."""
    e, desde = m["eleito"] or {}, n["desde"]
    if not e.get("cand_2026") or desde and not POSSE_DA_RENUNCIA[0][:len(desde)] <= desde <= POSSE_DA_RENUNCIA[1]:
        return None
    ate = min(desde, RENUNCIA_2026) if desde and len(desde) == 10 else RENUNCIA_2026
    return {"nome": e["nome"], "partido": e["partido"], "motivo": "renuncia_eleicao", "em": None, "ate": ate, "fonte": FONTE_TSE[0], "url": FONTE_TSE[1], "fonte_data": None}


def saidas(p, lidas=None):
    """{ibge: [saída, ...]} das cidades fora do eleito. A primeira é a de quem venceu em 2024; cidade sem registro nenhum fica com a lista vazia."""
    lidas, r = ler_saidas() if lidas is None else lidas, {}
    for ibge, n in p.no_cargo.items():
        if not fora_do_eleito(n):
            continue
        m = p.municipios[ibge]
        cargo = ((m["eleito"] or {}).get("cand_2026") or {}).get("cargo")
        casos = lidas.get(ibge) or [x for x in [_pela_regra(m, n)] if x]
        r[ibge] = [{"nome": x["nome"], "partido": x["partido"], "motivo": x["motivo"], "rotulo": MOTIVOS[x["motivo"]], "temporaria": x["motivo"] in TEMPORARIAS, "em": x["em"], "ate": x.get("ate"),
                    "tomou_posse": x.get("tomou_posse", True), "fonte": x["fonte"], "url": x["url"], "fonte_data": x["fonte_data"],
                    "detalhe": x.get("detalhe") or (f"Concorreu a {cargo.lower()}." if cargo and x["motivo"] == "renuncia_eleicao" else None)} for x in casos]
    return r


def a_ler(p, por_cidade):
    """[(ibge, porquê)]: cidade sem o motivo da saída, ou em que quem assumiu entrou bem depois da última saída anotada."""
    r = []
    for ibge, casos in por_cidade.items():
        n = p.no_cargo[ibge]
        if not casos:
            r.append((ibge, "Falta anotar quando e por que o prefeito eleito saiu."))
        elif casos[-1]["motivo"] == "nao_encontrado":
            r.append((ibge, "O motivo da saída do prefeito eleito ainda não foi encontrado."))
        elif n["situacao"] in ("vice", "vice_exercicio") and len(n["desde"] or "") == len(casos[-1]["em"] or "") == 10 \
                and (dt.date.fromisoformat(n["desde"]) - dt.date.fromisoformat(max(casos[-1]["em"], "2025-01-01"))).days > DIAS_DE_FOLGA:
            r.append((ibge, "Quem está no cargo assumiu bem depois da última saída anotada: pode ter havido outra troca."))
    return r


def contagem(por_cidade):
    """{motivo: cidades}, pelo que tirou do cargo quem venceu em 2024, na ordem de MOTIVOS; "sem registro" conta o que falta ler."""
    primeiro = [casos[0]["motivo"] if casos else "sem registro" for casos in por_cidade.values()]
    return {m: primeiro.count(m) for m in (*MOTIVOS, "sem registro") if m in primeiro}
