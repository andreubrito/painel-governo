"""Recorte da capa (capa.json): o que os três painéis da primeira página mostram.

Não calcula nada novo: junta números que os outros recortes já gravaram nesta mesma rodada, para a capa abrir com um arquivo só.
Cada parte é independente: se faltar a de uma área, a capa abre com as outras.
"""
import json
import os
import unicodedata

ANOS = 7            # quantas colunas de emendas a capa mostra: os anos mais novos


def sem_acento(t):
    return "".join(ch for ch in unicodedata.normalize("NFD", t) if not unicodedata.combining(ch)).lower()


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
    gravar(saida, "capa.json", c)
    return c
