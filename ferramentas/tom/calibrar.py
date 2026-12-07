"""Calibração de outro leitor (por exemplo, o Gemini) contra rótulos já confirmados.

Uso:
  python3 -m ferramentas.tom.calibrar montar [--noite 2026-12-07] [--avaliam 300] [--outros 300] [--nome calibra-gemini]
  python3 -m ferramentas.tom.calibrar comparar [--nome calibra-gemini] [--leituras teste-G01/argon --so-lidos]

montar: sorteia discursos já rotulados numa noite (sem "sem_consenso" nem "sem_texto"), metade que avalia o governo
(apoia, critica, misto) e metade que não avalia (cita, nao_trata), e grava em dados/tom/trabalho/<nome>/ os lotes G01,
G02... no mesmo formato dos lotes A (texto e chave, sem rótulo), mais o gabarito.json com o rótulo final de cada um.
O gabarito fica só nesta pasta: não vai para o leitor que está sendo calibrado.

comparar: lê dados/tom/trabalho/<nome>/leituras/a/G*.json (ou a pasta de --leituras) e compara com o gabarito. Com
--so-lidos, só entram os discursos dos lotes lidos: serve para o teste de modelos num lote só (07/12/2026). Imprime a concordância por grupo
e no todo (com o peso que cada grupo tem na noite de origem), o kappa, o sinal trocado (apoia contra critica), as
avaliações que o leitor deixou passar e as que inventou, e se o trecho literal passou no teste. A meta do protocolo
(ferramentas/tom/GEMINI.md): concordância de 90% ou mais e sinal trocado de 1% ou menos dos que avaliam.
"""
import argparse
import glob
import json
import os
import random
from collections import Counter

from ferramentas.tom.conferir import conferir
from ferramentas.tom.preparar import RAIZ, lotes, pastas_rotulos

AVALIAM = ("apoia", "critica", "misto")
OUTROS = ("cita", "nao_trata")
ROTULOS = AVALIAM + OUTROS


def _json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _grava(p, obj):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def sortear(grupo, n, rnd):
    """Sorteio proporcional aos rótulos do grupo (cada rótulo com ao menos um, se houver)."""
    por = {}
    for d in grupo:
        por.setdefault(d["rotulo"], []).append(d)
    total = len(grupo)
    if n >= total:
        return list(grupo)
    out = []
    for r, itens in sorted(por.items()):
        q = max(1, round(n * len(itens) / total))
        out += rnd.sample(itens, min(q, len(itens)))
    rnd.shuffle(out)
    return out[:n]


def montar(a):
    trab_origem = os.path.join(RAIZ, "dados", "tom", "trabalho", a.noite)
    arq = next(os.path.join(p, f"{a.noite}.json") for p in pastas_rotulos() if os.path.exists(os.path.join(p, f"{a.noite}.json")))
    rot = {r["k"]: r for r in _json(arq)["rotulos"]}
    fontes = {d["k"]: d for d in _json(os.path.join(trab_origem, "fontes.json")) if d.get("texto")}
    validos = [dict(fontes[k], rotulo=r["rotulo"]) for k, r in rot.items() if k in fontes and r["rotulo"] in ROTULOS]
    rnd = random.Random(f"calibra-{a.noite}")
    av = sortear([d for d in validos if d["rotulo"] in AVALIAM], a.avaliam, rnd)
    ou = sortear([d for d in validos if d["rotulo"] in OUTROS], a.outros, rnd)
    seq = av + ou
    rnd.shuffle(seq)
    trab = os.path.join(RAIZ, "dados", "tom", "trabalho", a.nome)
    nomes = lotes(seq, "G", os.path.join(trab, "lotes"))
    peso = Counter("avaliam" if d["rotulo"] in AVALIAM else "outros" for d in validos)
    _grava(os.path.join(trab, "gabarito.json"), {
        "origem": a.noite, "peso": dict(peso),
        "rotulos": {d["k"]: d["rotulo"] for d in seq}})
    print(json.dumps({"nome": a.nome, "discursos": len(seq), "avaliam": len(av), "outros": len(ou),
                      "rotulos": dict(Counter(d["rotulo"] for d in seq)), "lotes": nomes,
                      "caracteres": sum(len(d["texto"]) for d in seq)}, ensure_ascii=False))


def kappa(pares):
    n = len(pares)
    if not n:
        return None
    po = sum(1 for x, y in pares if x == y) / n
    cx, cy = Counter(x for x, _ in pares), Counter(y for _, y in pares)
    pe = sum(cx[r] * cy[r] for r in set(cx) | set(cy)) / (n * n)
    return round((po - pe) / (1 - pe), 3) if pe < 1 else 1.0


def comparar(a):
    trab = os.path.join(RAIZ, "dados", "tom", "trabalho", a.nome)
    gab = _json(os.path.join(trab, "gabarito.json"))
    pasta = a.leituras if os.path.isabs(a.leituras) else os.path.join(trab, a.leituras)
    arqs = sorted(glob.glob(os.path.join(pasta, "G*.json")))
    certo = gab["rotulos"]
    if a.so_lidos:  # teste com parte dos lotes: só os discursos dos lotes lidos entram na conta
        dos_lotes = {d["chave"] for arq in arqs for d in _json(os.path.join(trab, "lotes", os.path.basename(arq)))}
        certo = {k: v for k, v in certo.items() if k in dos_lotes}
    lido, reprovados, modelos = {}, [], Counter()
    for arq in arqs:
        lote = _json(os.path.join(trab, "lotes", os.path.basename(arq)))
        lei = _json(arq)
        ruins = {e.split(":")[0] for e in conferir(lei, lote)}
        reprovados += sorted(ruins)
        for r in lei if isinstance(lei, list) else []:
            if isinstance(r, dict) and r.get("chave") in certo and r["chave"] not in ruins:
                lido[r["chave"]] = r["rotulo"]
                modelos[r.get("modelo") or "?"] += 1
    pares = [(certo[k], lido[k]) for k in certo if k in lido]
    grupos = {"avaliam": [p for p in pares if p[0] in AVALIAM], "outros": [p for p in pares if p[0] in OUTROS]}
    conc = {g: round(100 * sum(x == y for x, y in ps) / len(ps), 1) if ps else None for g, ps in grupos.items()}
    peso = gab.get("peso") or {}
    tot = sum(peso.get(g, 0) for g in grupos if conc[g] is not None)
    ponderada = round(sum(conc[g] * peso.get(g, 0) for g in grupos if conc[g] is not None) / tot, 1) if tot else None
    trocado = sum(1 for x, y in pares if {x, y} == {"apoia", "critica"})
    deixou = sum(1 for x, y in pares if x in AVALIAM and y in OUTROS)
    inventou = sum(1 for x, y in pares if x in OUTROS and y in AVALIAM)
    n_av = len(grupos["avaliam"])
    res = {
        "discursos": len(certo), "lidos_que_passaram": len(pares), "reprovados_no_teste": len(set(reprovados)),
        "faltaram": len([k for k in certo if k not in lido and k not in set(reprovados)]),
        "modelos": dict(modelos),
        "concordancia": {"avaliam": conc["avaliam"], "outros": conc["outros"],
                         "no_todo_como_na_noite": ponderada,
                         "simples": round(100 * sum(x == y for x, y in pares) / len(pares), 1) if pares else None},
        "kappa": kappa(pares),
        "sinal_trocado": trocado, "sinal_trocado_pct_dos_que_avaliam": round(100 * trocado / n_av, 1) if n_av else None,
        "deixou_passar_avaliacao": deixou, "inventou_avaliacao": inventou,
        "matriz": {f"{x}->{y}": n for (x, y), n in sorted(Counter(pares).items())},
        "leituras": os.path.relpath(pasta, trab),
    }
    meta_ok = (ponderada or 0) >= 90 and (res["sinal_trocado_pct_dos_que_avaliam"] or 0) <= 1 \
        and len(pares) >= 0.95 * len(certo)
    res["meta"] = "passou" if meta_ok else "não passou"
    _grava(os.path.join(pasta, "_resultado.json") if a.so_lidos else os.path.join(trab, "resultado.json"), res)
    print(json.dumps(res, ensure_ascii=False, indent=1))


def principal():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("montar")
    m.add_argument("--noite", default="2026-12-07")
    m.add_argument("--avaliam", type=int, default=300)
    m.add_argument("--outros", type=int, default=300)
    m.add_argument("--nome", default="calibra-gemini")
    c = sub.add_parser("comparar")
    c.add_argument("--nome", default="calibra-gemini")
    c.add_argument("--leituras", default=os.path.join("leituras", "a"), help="pasta das leituras, dentro da pasta da calibração")
    c.add_argument("--so-lidos", action="store_true", help="conta só os discursos dos lotes lidos (teste com parte dos lotes)")
    a = ap.parse_args()
    (montar if a.cmd == "montar" else comparar)(a)


if __name__ == "__main__":
    principal()
