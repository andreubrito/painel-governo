"""Monta os lotes da segunda leitura: só os discursos que a primeira leitura marcou como apoia, critica ou misto.

Uso: python3 -m ferramentas.tom.segunda --noite AAAA-MM-DD

A segunda leitura não sabe o rótulo da primeira: os discursos vão embaralhados (semente fixa pela noite), em lotes
diferentes dos da primeira. Os que a primeira leitura marca como cita ou nao_trata ficam com uma leitura só: no
piloto de 05/12/2026 isso não mudou nenhum número do gráfico e custou 0,66 das duas leituras completas.
Grava dados/tom/trabalho/<noite>/lotes/B<nn>.json e .txt.
"""
import argparse
import glob
import json
import os
import random

from ferramentas.tom.preparar import RAIZ, lotes

AVALIAM = {"apoia", "critica", "misto"}


def principal():
    ap = argparse.ArgumentParser()
    ap.add_argument("--noite", required=True)
    a = ap.parse_args()
    trab = os.path.join(RAIZ, "dados", "tom", "trabalho", a.noite)
    with open(os.path.join(trab, "fontes.json"), encoding="utf-8") as f:
        fontes = {d["k"]: d for d in json.load(f)}
    av = []
    for arq in sorted(glob.glob(os.path.join(trab, "leituras", "a", "*.json"))):
        with open(arq, encoding="utf-8") as f:
            av += [r["chave"] for r in json.load(f) if r.get("rotulo") in AVALIAM]
    seq = [fontes[k] for k in sorted(set(av)) if k in fontes and fontes[k].get("texto")]
    random.Random(a.noite).shuffle(seq)
    nomes = lotes(seq, "B", os.path.join(trab, "lotes"))
    print(json.dumps({"noite": a.noite, "segunda_leitura": len(seq), "lotes_b": nomes}, ensure_ascii=False))


if __name__ == "__main__":
    principal()
