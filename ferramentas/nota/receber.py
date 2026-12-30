"""Recebe a nota do dia no GitHub (.github/workflows/nota.yml), confere outra vez contra os dados da manhã e a deixa pronta para o site.

Uso: NOTA='{"dia": ...}' python -m ferramentas.nota.receber
Lê dados/recortes/nota/fatos.json (da rotina, trazido do cache) e grava dados/nota/nota.json, que scripts/montar_site.py leva ao site.
Se a nota reprovar ou não for de hoje, sai com código 1 e nada é publicado: a capa segue sem nota, com o resto no lugar.
"""
import datetime as dt
import json
import os
import sys

from ferramentas.nota.conferir import conferir, ler, publicavel, textos_das_noticias

FUSO = dt.timezone(dt.timedelta(hours=-3))


def main():
    agora = dt.datetime.now(FUSO)
    try:
        nota = json.loads(os.environ.get("NOTA") or "")
    except ValueError as e:
        print(f"::error::A nota não veio em JSON: {e}")
        return 1
    doc = ler("dados/recortes/nota/fatos.json") or {}
    if doc.get("dia") != agora.date().isoformat():
        print(f"::error::Os fatos guardados são de {doc.get('dia')}, e hoje é {agora.date()}.")
        return 1
    erros = conferir(nota, doc, ontem=ler("dados/nota/nota.json"), textos=textos_das_noticias(nota, doc))
    if erros:
        print("::error::Nota reprovada: " + "; ".join(erros).replace("\n", " "))
        return 1
    os.makedirs("dados/nota", exist_ok=True)
    with open("dados/nota/nota.json", "w", encoding="utf-8") as f:
        json.dump(publicavel(nota, doc, agora.strftime("%H:%M")), f, ensure_ascii=False)
    print("nota conferida")
    return 0


if __name__ == "__main__":
    sys.exit(main())
