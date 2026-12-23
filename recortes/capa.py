"""Recorte da capa (capa.json): o que os três campos de cor da primeira página mostram.

Não calcula nada novo: junta números que os outros recortes já gravaram nesta mesma rodada, para a capa abrir com um arquivo só.
Cada parte é independente: se faltar a de uma área, a capa abre com as outras.
"""
import json
import os
import unicodedata

DESDE = 2019        # as colunas de emendas da capa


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
    b = _ler(saida, "bancadas.json")
    if b:
        fs = [b[casa].get("fonte") or {} for casa in ("camara", "senado")]
        c["congresso"] = {casa: [[p["sigla"], p["atual"]] for p in b[casa]["partidos"] if p["atual"]] for casa in ("camara", "senado")}
        c["congresso"]["fonte"] = {"fontes": [n for f in fs for n in f.get("fontes", [])], "atualizado_em": min((f["atualizado_em"] for f in fs if f.get("atualizado_em")), default=None)}
    e = _ler(saida, "emendas/painel.json")
    if e:
        anos = {}
        for ano, _tipo, _n, _emendas, emp, _liq, pago, rap in e["serie"]:
            x = anos.setdefault(ano, [0, 0])
            x[0] += emp
            x[1] += pago + rap                      # o que já foi pago das emendas daquele ano, no próprio ano ou depois
        c["emendas"] = {"serie": [[a, round(v[0]), round(v[1])] for a, v in sorted(anos.items()) if a >= DESDE], "arquivo": e.get("arquivo_modificado_em"), "fonte": e["fonte"]}
    m, ref = _ler(saida, "municipios.json"), _ler(saida, "municipios_ref.json")
    if m and ref:
        j = m["campos_estados"].index("municipios")
        c["cidades"] = {"municipios": len(m["linhas"]), "estados": sorted([[x[0], x[1], x[j]] for x in m["estados"]], key=lambda x: sem_acento(x[1])),
                        "ano_repasse": (ref.get("rep") or {}).get("ano_cheio"), "fonte": (ref.get("fontes") or {}).get("transferencias")}
        c["cidades"]["mapa"] = _ler(saida, "mapa/BR.json")
    gravar(saida, "capa.json", c)
    return c
