"""Leva a edição do briefing ao site: lê a página baixada, confere, envia ao GitHub (.github/workflows/briefing.yml) e espera a publicação.

Uso: python3 -m ferramentas.briefing.publicar pagina.html
Não há commit: a edição vai comprimida como argumento da rotina, que confere de novo. Precisa do programa gh com acesso ao repositório.
"""
import base64
import datetime as dt
import gzip
import json
import sys
import time

from ferramentas.briefing.conferir import FUSO, conferir
from ferramentas.briefing.extrair import extrair
from ferramentas.nota.preparar import REPO, guardado
from ferramentas.nota.publicar import ESPERA, api, execucoes, fila_ocupada

TETO = 60000          # caracteres: o GitHub recusa argumento com mais de 65.535


def comprimir(d):
    return base64.b64encode(gzip.compress(json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0)).decode()


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    fim = time.time() + ESPERA
    with open(sys.argv[1], encoding="utf-8") as f:
        ed, erros, avisos = conferir(extrair(f.read()), dt.datetime.now(FUSO).date().isoformat())
    for a in avisos:
        print(f"aviso: {a}")
    if erros:
        print("PARE: " + "; ".join(erros))
        return 1
    ja = guardado("briefing-publicado").get("briefing.json") or {}
    if (ja.get("dia"), ja.get("hora")) == (ed["dia"], ed["hora"]):
        print(f"já no ar: a edição de {ed['dia']}, {ed['hora']}")
        return 0
    envio = comprimir(ed)
    if len(envio) > TETO:
        print(f"PARE: a edição comprimida tem {len(envio)} caracteres; o teto é {TETO}.")
        return 1
    while fila_ocupada():
        if time.time() > fim:
            print("ESPERE: há uma rotina em andamento. Rode este comando de novo quando ela acabar.")
            return 3
        time.sleep(20)
    antes = {r["id"] for r in execucoes("briefing.yml")}
    api("-X", "POST", f"repos/{REPO}/actions/workflows/briefing.yml/dispatches", "--input", "-", entrada=json.dumps({"ref": "main", "inputs": {"edicao": envio}}))
    print(f"enviada: {ed['n']} notícias de {ed['veiculos']} veículos; esperando a publicação")
    while time.time() < fim:
        time.sleep(15)
        nova = next((r for r in execucoes("briefing.yml") if r["id"] not in antes), None)
        if nova and nova["status"] == "completed":
            if nova["conclusion"] != "success":
                print(f"FALHOU: execução {nova['id']} terminou como {nova['conclusion']}. O motivo está em {nova['html_url']}")
                return 1
            print(f"no ar: a edição de {ed['dia']}, {ed['hora']}. Destaque: {ed['abre']['t']}")
            return 0
    print("ESPERE: a publicação ainda não terminou. Rode este comando de novo daqui a pouco.")
    return 3


if __name__ == "__main__":
    sys.exit(main())
