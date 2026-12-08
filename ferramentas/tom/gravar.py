"""Junta as leituras da noite e grava os rótulos.

Uso: python3 -m ferramentas.tom.gravar --noite AAAA-MM-DD[-HHMM] [--destino pasta]

Mais de um bloco no mesmo dia (mutirão): cada um com o seu nome, AAAA-MM-DD-HHMM; a data de leitura é só AAAA-MM-DD.

Rótulo final: cita ou nao_trata da primeira leitura valem sozinhos; apoia, critica e misto valem só se a segunda
leitura der o mesmo rótulo; se der outro, fica sem_consenso (não entra em nenhuma conta). Discurso sem texto
oficial fica sem_texto. Discurso sem leitura que passou no teste (conferir.py) não ganha rótulo e volta à fila.
Os rótulos vão para <destino>/<noite>.json (destino padrão: "tom.gravar_em" de config/site.json). A concordância
da segunda leitura de cada noite fica em <destino>/_metodo.json, com a soma de todas, que o site mostra na nota do
método. Gravar de novo a mesma noite (por exemplo, depois de ler mais lotes) refaz os rótulos e a conta dela.
"""
import argparse
import glob
import json
import os
from collections import Counter

from ferramentas.tom.conferir import c1, conferir
from ferramentas.tom.preparar import RAIZ, cfg

AVALIAM = {"apoia", "critica", "misto"}


def ler(trab, quem):
    """Leituras que passam no teste, cada uma contra o próprio lote."""
    out, reprovadas = {}, []
    for arq in sorted(glob.glob(os.path.join(trab, "leituras", quem, "*.json"))):
        lote = os.path.join(trab, "lotes", os.path.basename(arq))
        with open(arq, encoding="utf-8") as f:
            lei = json.load(f)
        with open(lote, encoding="utf-8") as f:
            erros = conferir(lei, json.load(f))
        ruins = {e.split(":")[0] for e in erros}
        reprovadas += sorted(ruins)
        out.update({r["chave"]: r for r in lei if isinstance(r, dict) and r.get("chave") not in ruins})
    return out, reprovadas


def principal():
    c = cfg()
    ap = argparse.ArgumentParser()
    ap.add_argument("--noite", required=True)
    ap.add_argument("--destino", default=((c.get("tom") or {}).get("gravar_em") or "dados/tom"))
    a = ap.parse_args()
    destino = a.destino if os.path.isabs(a.destino) else os.path.join(RAIZ, a.destino)
    trab = os.path.join(RAIZ, "dados", "tom", "trabalho", a.noite)
    with open(os.path.join(trab, "fontes.json"), encoding="utf-8") as f:
        fontes = json.load(f)
    A, ra = ler(trab, "a")
    B, rb = ler(trab, "b")
    rot, comp = [], Counter()
    for d in fontes:
        k = d["k"]
        base = {"k": k, "pid": d["pid"], "d": d["d"], "lido_em": a.noite[:10]}
        if not d.get("texto"):
            rot.append(dict(base, rotulo="sem_texto", leituras=0))
            continue
        x = A.get(k)
        if not x:
            continue
        if x["rotulo"] not in AVALIAM:
            rot.append(dict(base, rotulo=x["rotulo"], trecho=c1((x.get("trechos") or [""])[0]), alvo=x.get("alvo") or "", leituras=1))
            continue
        y = B.get(k)
        if not y:
            continue
        comp["comparados"] += 1
        comp["iguais"] += x["rotulo"] == y["rotulo"]
        comp["sinal_trocado"] += {x["rotulo"], y["rotulo"]} == {"apoia", "critica"}
        if x["rotulo"] == y["rotulo"]:
            rot.append(dict(base, rotulo=x["rotulo"], trecho=c1((x.get("trechos") or [""])[0]), alvo=x.get("alvo") or y.get("alvo") or "", leituras=2))
        else:
            rot.append(dict(base, rotulo="sem_consenso", leituras=2))
    rot = [{c2: v for c2, v in r.items() if v not in ("", None)} for r in rot]
    os.makedirs(destino, exist_ok=True)
    with open(os.path.join(destino, f"{a.noite}.json"), "w", encoding="utf-8") as f:
        json.dump({"lote": a.noite, "lido_em": a.noite[:10], "rotulos": rot}, f, ensure_ascii=False)
    mp = os.path.join(destino, "_metodo.json")
    metodo = {}
    if os.path.exists(mp):
        with open(mp, encoding="utf-8") as f:
            metodo = json.load(f)
    noites = metodo.get("segunda_leitura_noites") or {}
    noites[a.noite] = dict(comp)            # gravar de novo a mesma noite troca a conta dela, sem somar duas vezes
    acc = Counter()
    for v in noites.values():
        acc.update(v)
    metodo["segunda_leitura_noites"] = noites
    metodo["segunda_leitura"] = dict(acc, desde=min(noites))
    with open(mp, "w", encoding="utf-8") as f:
        json.dump(metodo, f, ensure_ascii=False, indent=1)
    cont = Counter(r["rotulo"] for r in rot)
    print(json.dumps({"noite": a.noite, "gravados": len(rot), "rotulos": dict(cont), "segunda_leitura": dict(comp),
                      "reprovados_a": len(ra), "reprovados_b": len(rb), "sem_rotulo": len(fontes) - len(rot),
                      "arquivo": os.path.join(destino, f"{a.noite}.json")}, ensure_ascii=False))


if __name__ == "__main__":
    principal()
