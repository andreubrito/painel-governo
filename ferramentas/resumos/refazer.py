"""Separa os resumos reprovados em lotes para reescrever, com o motivo de cada reprovação.

Uso: python3 -m ferramentas.resumos.refazer [--tamanho 25] [--chaves MPV-1389-2026 ...] [--outra-vez]

Lê dados/resumos/relatorio.json (gerado por montar.py). Para cada resumo reprovado no teste ou na
segunda leitura que ainda não foi reescrito, grava:
- dados/resumos/lotes/refazer-NN.txt: as chaves, uma por linha;
- dados/resumos/refazer/refazer-NN.json: o texto anterior e o motivo, para o redator corrigir.
Com --chaves, entram também essas chaves: as que tiveram a fonte oficial refeita, que são reescritas a partir
da fonte nova mesmo que já tenham sido reescritas antes.
Fora isso, cada chave é reescrita uma vez só: se reprovar de novo, a tela mostra a ementa oficial.
Com --outra-vez, as reprovadas que já foram reescritas ganham mais uma reescrita, com o motivo da última reprovação.
"""
import argparse
import glob
import json
import os

LOTES = "dados/resumos/lotes"
PASTA = "dados/resumos/refazer"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tamanho", type=int, default=25)
    ap.add_argument("--chaves", nargs="*", default=[])
    ap.add_argument("--outra-vez", action="store_true", help="reescreve de novo as reprovadas que já foram reescritas")
    a = ap.parse_args()
    rel = {i["chave"]: i for i in json.load(open("dados/resumos/relatorio.json", encoding="utf-8"))}
    ja = set()
    for f in glob.glob(os.path.join(LOTES, "refazer-*.txt")):
        ja |= set(open(f).read().split())
    fila = [c for c, i in rel.items() if i["situacao"] in ("reprovado no teste", "reprovado na segunda leitura")]
    forcar = [c for c in a.chaves if c in rel]
    fila = [c for c in fila if (a.outra_vez or c not in ja) and c not in forcar] + forcar
    os.makedirs(PASTA, exist_ok=True)
    n0 = len(glob.glob(os.path.join(LOTES, "refazer-*.txt")))
    feitos = []
    for k in range(0, len(fila), a.tamanho):
        parte = fila[k:k + a.tamanho]
        nome = f"refazer-{n0 + len(feitos) + 1:02d}"
        open(os.path.join(LOTES, nome + ".txt"), "w").write("\n".join(parte) + "\n")
        itens = []
        for c in parte:
            i = rel[c]
            motivo = "; ".join(i["erros"]) if i["erros"] else (i.get("motivo") or "")
            if c in forcar:
                motivo = ("a fonte oficial foi refeita: o texto anterior foi escrito sobre um inteiro teor ilegível, de outro ato "
                          "ou de uma versão superada; reescreva a partir da fonte nova") + (f" (antes: {motivo})" if motivo else "")
            itens.append({"chave": c, "dica_anterior": i["dica"], "ficha_anterior": i["ficha"], "motivo": motivo})
        json.dump(itens, open(os.path.join(PASTA, nome + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        feitos.append(nome)
    print("lotes para reescrever:", feitos, "| chaves:", len(fila))


if __name__ == "__main__":
    main()
