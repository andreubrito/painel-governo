"""Recebe a edição do briefing no GitHub (.github/workflows/briefing.yml), confere outra vez e a deixa pronta para o site.

Uso: EDICAO=<gzip em base64> python -m ferramentas.briefing.receber
Grava dados/briefing/<dia>.json, que scripts/montar_site.py leva ao site, e guarda as últimas edições. Se reprovar, sai com código 1 e nada é
publicado: o site segue com a edição anterior.
"""
import base64
import datetime as dt
import glob
import io
import json
import os
import sys
import zlib

from ferramentas.briefing.conferir import FUSO, conferir

PASTA, GUARDA, TETO = "dados/briefing", 14, 2_000_000


def abrir(envio):
    d = zlib.decompressobj(31)
    t = d.decompress(base64.b64decode(envio, validate=True), TETO)
    if d.unconsumed_tail or not d.eof:
        raise ValueError("edição grande demais ou cortada")
    return json.load(io.BytesIO(t))


def main():
    try:
        rascunho = abrir(os.environ.get("EDICAO") or "")
    except (ValueError, zlib.error) as e:
        print(f"::error::A edição não chegou inteira: {e}")
        return 1
    ed, erros, avisos = conferir(rascunho, dt.datetime.now(FUSO).date().isoformat())
    if erros:
        print("::error::Edição reprovada: " + "; ".join(erros).replace("\n", " "))
        return 1
    os.makedirs(PASTA, exist_ok=True)
    with open(os.path.join(PASTA, ed["dia"] + ".json"), "w", encoding="utf-8") as f:
        json.dump(ed, f, ensure_ascii=False, separators=(",", ":"))
    for velha in sorted(glob.glob(os.path.join(PASTA, "20??-??-??.json")))[:-GUARDA]:
        os.remove(velha)
    # quem publica lê daqui que edição está no ar
    with open(os.path.join(PASTA, "briefing.json"), "w", encoding="utf-8") as f:
        json.dump({k: ed[k] for k in ("dia", "hora", "n", "veiculos")}, f)
    print(f"edição conferida: {ed['n']} notícias de {ed['veiculos']} veículos, {len(avisos)} avisos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
