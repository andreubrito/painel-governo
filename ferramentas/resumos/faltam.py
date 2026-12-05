"""Monta o lote da rodada com as proposições que têm link no painel e ainda não têm resumo.

Uso: python3 -m ferramentas.resumos.faltam [--limite 25] [--nome noite-AAAA-MM-DD]

Lê a fila de preparar.py (Hoje, carteira do Executivo, prazos, pauta e votações já publicados), tira as que já
têm resumo em textos/resumos/ e as de textos/resumos/sem-resumo.json (sem base ou reprovadas depois da reescrita),
e grava as primeiras, em ordem de prioridade, em dados/resumos/lotes/<nome>.txt. Imprime as chaves numa linha,
para passar a `preparar.py --chaves`; sem nada a fazer, não imprime nada. O passo a passo está em RODADA.md.
"""
import argparse
import datetime as dt
from zoneinfo import ZoneInfo
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from ferramentas.resumos.preparar import fila  # noqa: E402

BRASILIA = ZoneInfo("America/Sao_Paulo")   # a data de leitura e a do lote são as de Brasília, não a do servidor

TEXTOS = "textos/resumos"
LOTES = "dados/resumos/lotes"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limite", type=int, default=25)
    ap.add_argument("--nome", default="noite-" + dt.datetime.now(BRASILIA).date().isoformat())
    a = ap.parse_args()
    feitos = {f[:-5] for f in os.listdir(TEXTOS) if re.fullmatch(r"[A-Z]+-\d+-\d{4}\.json", f)}
    sem = os.path.join(TEXTOS, "sem-resumo.json")
    pular = set(json.load(open(sem, encoding="utf-8"))) if os.path.exists(sem) else set()
    itens = fila()
    faltam = [i["chave"] for i in itens if i["chave"] not in feitos and i["chave"] not in pular]
    print(f"fila: {len(itens)}; com resumo: {len(feitos)}; sem resumo de propósito: {len(pular)}; "
          f"faltam: {len(faltam)}", file=sys.stderr)
    if not faltam:
        return
    lote = faltam[:a.limite]
    os.makedirs(LOTES, exist_ok=True)
    with open(os.path.join(LOTES, a.nome + ".txt"), "w") as f:
        f.write("\n".join(lote) + "\n")
    print(f"lote {a.nome}: {len(lote)} chaves", file=sys.stderr)
    print(" ".join(lote))


if __name__ == "__main__":
    main()
