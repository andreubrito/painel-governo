"""Fotos, desenhos dos mapas e capas das publicações num segundo projeto da Vercel, servidos pelo mesmo endereço do site.

O plano gratuito aceita 100 MB por envio, e as fotos e os mapas, que quase não mudam, ocupavam 30 dos 97 MB do pacote de cada rotina.
Eles ficam em outro projeto gratuito, publicado só quando muda o bastante. O navegador não percebe a diferença: pede /recortes/fotos/...
/recortes/carta/... e /recortes/capas/... ao site, e o que não está no pacote do site a Vercel busca no outro projeto (rewrites do vercel.json; o arquivo que
está no pacote vem antes).

Uso: python scripts/imagens.py PASTA [--tirar]
  PASTA    onde estão fotos/, carta/ e capas/: dados/recortes ou .vercel/output/static/recortes
  --tirar  apaga da PASTA o que já está no ar, igual. O que é novo ou mudou fica: a foto do prefeito que assumiu hoje sai no pacote do site

1. Lê no outro projeto a lista do que está no ar (lista.json: o caminho e o começo do sha1 de cada arquivo).
2. Se o que falta lá passa de LIMITE bytes, publica tudo de novo e espera a lista nova.
3. Baixa uma amostra e compara com o arquivo daqui. Só então tira da PASTA.
Sai com código 1 se algo falha, sem tirar nada: o pacote do site vai inteiro, como antes.

Para publicar, precisa da linha de comando da Vercel e de VERCEL_TOKEN e VERCEL_ORG_ID no ambiente.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PROJETO = "prj_FztK2XR0KhNGNQ9IdMdgU0YXfldk"   # o segundo projeto na Vercel (identificador, não é segredo)
PASTAS = ("fotos", "carta", "capas")
LIMITE = 3_000_000      # até aqui, o que mudou vai no pacote do site; acima disso, o segundo projeto é publicado de novo
AMOSTRA = 8
PRAZO_ENVIO, PRAZO_LISTA = 1200, 180            # segundos: a publicação pode esperar outra terminar, porque a Vercel monta uma por vez
CONFIG = json.loads((RAIZ / "vercel.json").read_text(encoding="utf-8"))
# o endereço do segundo projeto é o dos rewrites, e os cabeçalhos dele (cache, fora dos buscadores) são os mesmos do site
ENDERECO = os.environ.get("PAINEL_IMAGENS") or next(r["destination"] for r in CONFIG["rewrites"] if r["source"].startswith("/recortes/fotos/")).split("/recortes/")[0]
ROTAS = [{"src": f"^{r['source']}$", "headers": {h["key"]: h["value"] for h in r["headers"]}, "continue": True}
         for r in CONFIG["headers"] if r["source"] == "/(.*)" or r["source"].startswith("/recortes/")] + [{"handle": "filesystem"}]


def marca(conteudo):
    return hashlib.sha1(conteudo).hexdigest()[:12]


def arquivos(pasta):
    return {f.relative_to(pasta).as_posix(): f for p in PASTAS for f in sorted((pasta / p).rglob("*")) if f.is_file()}


def baixar(url):
    pedido = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; rotina de publicacao)"})
    with urllib.request.urlopen(pedido, timeout=30) as r:
        return r.read()


def no_ar(base):
    """O que o segundo projeto tem no ar, ou None se ele ainda não existe ou não respondeu."""
    try:
        return json.loads(baixar(f"{base}/lista.json?t={int(time.time())}"))["arquivos"]
    except Exception as e:  # noqa: BLE001  sem a lista, nada sai do pacote
        print(f"  lista do que está no ar: não veio ({type(e).__name__}: {str(e)[:120]})")
        return None


def publicar(aqui, marcas, base):
    """Publica todas as imagens no segundo projeto e espera a lista nova aparecer."""
    with tempfile.TemporaryDirectory() as tmp:
        saida = Path(tmp) / ".vercel" / "output"
        for caminho, f in aqui.items():
            destino = saida / "static" / "recortes" / caminho
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(f.read_bytes())
        (saida / "config.json").write_text(json.dumps({"version": 3, "routes": ROTAS}), encoding="utf-8")
        (saida / "static" / "lista.json").write_text(json.dumps({"gerado_em": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "arquivos": marcas}, separators=(",", ":")), encoding="utf-8")
        (saida / "static" / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
        try:
            r = subprocess.run(["vercel", "deploy", "--prebuilt", "--prod", "--archive=tgz", "--yes", f"--token={os.environ['VERCEL_TOKEN']}"],
                               cwd=tmp, env={**os.environ, "VERCEL_PROJECT_ID": PROJETO}, capture_output=True, text=True, timeout=PRAZO_ENVIO)
        except (KeyError, OSError, subprocess.TimeoutExpired) as e:   # só o tipo: a mensagem traria o comando inteiro, com o token
            print(f"  a publicação das imagens não terminou: {type(e).__name__}")
            return None
    if r.returncode:
        print("  a Vercel recusou a publicação das imagens:\n" + (r.stdout + r.stderr)[-1500:])
        return None
    fim = time.monotonic() + PRAZO_LISTA
    while (la := no_ar(base)) != marcas and time.monotonic() < fim:
        time.sleep(10)
    return la


def conferir(aqui, iguais, base):
    """Baixa uma amostra do que sairia do pacote e compara com o arquivo daqui."""
    for caminho in random.sample(iguais, min(AMOSTRA, len(iguais))):
        try:
            conteudo = baixar(f"{base}/recortes/{caminho}")
        except Exception as e:  # noqa: BLE001
            print(f"  {caminho}: não veio ({type(e).__name__}: {str(e)[:120]})")
            return False
        if conteudo != aqui[caminho].read_bytes():
            print(f"  {caminho}: o que está no ar é diferente do que a lista diz")
            return False
    return True


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta", type=Path)
    ap.add_argument("--tirar", action="store_true")
    ap.add_argument("--limite", type=int, default=LIMITE)
    a = ap.parse_args(argv)
    base, aqui = ENDERECO, arquivos(a.pasta)
    if not aqui:
        print(f"sem fotos nem mapas em {a.pasta}")
        return 1
    marcas = {c: marca(f.read_bytes()) for c, f in aqui.items()}
    peso = lambda cs: sum(aqui[c].stat().st_size for c in cs)
    la = no_ar(base)
    faltam = [c for c, m in marcas.items() if (la or {}).get(c) != m]
    print(f"imagens: {len(aqui)} arquivos, {peso(aqui) / 1e6:.1f} MB; {len(faltam)} novas ou mudadas, {peso(faltam) / 1e6:.1f} MB")
    if la is None or peso(faltam) > a.limite:
        la = publicar(aqui, marcas, base)
        if la is None:
            return 1
        print("  publicadas no segundo projeto")
    iguais = [c for c, m in marcas.items() if la.get(c) == m]
    if not iguais or not conferir(aqui, iguais, base):
        return 1
    if a.tirar:
        quanto = peso(iguais)
        for c in iguais:
            aqui[c].unlink()
        print(f"  {len(iguais)} saem do pacote do site, {quanto / 1e6:.1f} MB; {len(aqui) - len(iguais)} ficam nele")
    else:
        print(f"  {len(iguais)} de {len(aqui)} no ar, iguais às daqui")
    return 0


if __name__ == "__main__":
    sys.exit(main())
