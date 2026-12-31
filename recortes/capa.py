"""Recorte da capa (capa.json): o que os blocos da primeira página mostram (o do Briefing vem de scripts/montar_site.py).

Não calcula nada novo: junta números que os outros recortes já gravaram nesta mesma rodada, para a capa abrir com um arquivo só.
Cada parte é independente: se faltar a de uma área, a capa abre com as outras.
"""
import json
import os
import unicodedata

ANOS = 7            # quantas colunas de emendas a capa mostra: os anos mais novos
MINISTERIOS = 6     # quantos ministérios o bloco Governo Federal mostra


def sem_acento(t):
    return "".join(ch for ch in unicodedata.normalize("NFD", t) if not unicodedata.combining(ch)).lower()


def _governo(g):
    """O dinheiro livre dos ministérios no ano, os maiores e a troca de ministros: os mesmos números da página Governo (site/js/paginas/governo.js)."""
    ano = g["ano"]
    com = sorted((p for p in g["pastas"] if (p.get("livre") or {}).get(ano)), key=lambda p: -p["livre"][ano][0])
    if not com:
        return None
    anunciados = [p["anuncio"] for p in g["pastas"] if p.get("anuncio")]
    return {"ano": ano, "livre": [sum(p["livre"][ano][i] for p in com) for i in range(3)], "pastas": len(g["pastas"]),
            "maiores": [[p["slug"], p["curto"], p["livre"][ano][0], p["livre"][ano][2]] for p in com[:MINISTERIOS]],
            "trocas": sum(1 for a in anunciados if not a.get("fica")), "assume": g.get("assume"), "fonte": (g.get("fontes") or {}).get("orc") or g.get("fonte")}


def _supremo(s):
    """As ações julgadas no ano mais novo e o que se decidiu: a conta da página Leis no Supremo, por ação e não por julgamento."""
    ano = max(j["d"][:4] for j in s["itens"])
    por = {}
    for j in s["itens"]:
        if j["d"][:4] == ano:
            por[j["r"]] = por.get(j["r"], 0) + len(j["a"])
    return {"ano": ano, "acoes": sum(por.values()), "por": sorted(por.items(), key=lambda x: (x[0] == "outro", -x[1])), "fonte": s["fonte"]}


def _ler(saida, nome):
    try:
        with open(os.path.join(saida, nome), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def gerar(saida, gravar):
    c = {}
    p = _ler(saida, "parlamentares.json")
    if p:
        # deputados em exercício e a parte das votações em que cada um acompanhou o governo; sem votações bastantes, fica fora do gráfico e é contado
        em = [x for x in p["parlamentares"] if x["casa"] == "camara" and x["ex"]]
        com = [[x["id"], x["nome"], x["partido"], x["uf"], x["gov"]] for x in em if x["gov"] is not None and x["nv"] >= p["minimo_votos"]]
        c["congresso"] = {"deputados": com, "total": len(em), "minimo": p["minimo_votos"], "fonte": p["fonte"]}
    e = _ler(saida, "emendas/painel.json")
    if e:
        anos = {}
        for ano, _tipo, _n, _emendas, emp, _liq, pago, rap in e["serie"]:
            x = anos.setdefault(ano, [0, 0])
            x[0] += emp
            x[1] += pago + rap                      # o que já foi pago das emendas daquele ano, no próprio ano ou depois
        c["emendas"] = {"serie": [[a, round(v[0]), round(v[1])] for a, v in sorted(anos.items())[-ANOS:]], "ano": e["ano"], "arquivo": e.get("arquivo_modificado_em"), "fonte": e["fonte"]}
    m, ref = _ler(saida, "municipios.json"), _ler(saida, "municipios_ref.json")
    if m and ref:
        j = m["campos_estados"].index("municipios")
        c["cidades"] = {"municipios": len(m["linhas"]), "estados": sorted([[x[0], x[1], x[j]] for x in m["estados"]], key=lambda x: sem_acento(x[1])),
                        "fonte": (ref.get("fontes") or {}).get("transferencias")}
    g, s = _ler(saida, "governo.json"), _ler(saida, "supremo.json")
    if g and g.get("pastas") and _governo(g):
        c["governo"] = _governo(g)
    if s and s.get("itens"):
        c["supremo"] = _supremo(s)
    gravar(saida, "capa.json", c)
    return c
