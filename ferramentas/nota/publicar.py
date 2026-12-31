"""Envia a nota conferida ao GitHub, que confere de novo e publica (.github/workflows/nota.yml), e espera a publicação terminar.

Uso: python3 -m ferramentas.nota.publicar            (dados/nota/rascunho.json, com a segunda leitura em dados/nota/segunda-leitura.json)
Não há commit nem pedido de revisão: o texto vai como argumento da rotina. Precisa do programa gh com acesso ao repositório.
"""
import json
import subprocess
import sys
import time

from ferramentas.nota import conferir
from ferramentas.nota.preparar import REPO, guardado

FILA = ("rotina.yml", "nota.yml", "briefing.yml")     # o mesmo grupo no GitHub (rotina-producao)
ESPERA = 540          # segundos; a publicação leva de 3 a 4 minutos, e a rotina da manhã pode estar no fim


def api(*args, entrada=None):
    r = subprocess.run(["gh", "api", *args], input=entrada, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip()[:300])
    return json.loads(r.stdout) if r.stdout.strip() else {}


def execucoes(arquivo, n=5):
    return api(f"repos/{REPO}/actions/workflows/{arquivo}/runs?per_page={n}")["workflow_runs"]


def fila_ocupada():
    """Uma das rotinas que publicam o site está em andamento. Um pedido novo na fila do GitHub derruba o que já espera nela: só se envia com ela vazia."""
    return any(r["status"] != "completed" for a in FILA for r in execucoes(a))


def main():
    fim = time.time() + ESPERA
    rascunho, leitura = conferir.ler("dados/nota/rascunho.json"), conferir.ler("dados/nota/segunda-leitura.json") or {}
    if conferir.main():
        return 1
    if leitura.get("veredito") != "aprovada" or leitura.get("frases") != [f["t"] for f in rascunho["frases"]]:
        print("PARE: falta a segunda leitura aprovar exatamente este texto (dados/nota/segunda-leitura.json).")
        return 1
    while fila_ocupada():
        if time.time() > fim:
            print("ESPERE: há uma rotina em andamento. Rode este comando de novo quando ela acabar.")
            return 3
        time.sleep(20)
    antes = {r["id"] for r in execucoes("nota.yml")}
    corpo = {"ref": "main", "inputs": {"nota": json.dumps(rascunho, ensure_ascii=False, separators=(",", ":"))}}
    api("-X", "POST", f"repos/{REPO}/actions/workflows/nota.yml/dispatches", "--input", "-", entrada=json.dumps(corpo))
    print("enviada; esperando a publicação")
    while time.time() < fim:
        time.sleep(15)
        nova = next((r for r in execucoes("nota.yml") if r["id"] not in antes), None)
        if nova and nova["status"] == "completed":
            if nova["conclusion"] != "success":
                print(f"FALHOU: execução {nova['id']} terminou como {nova['conclusion']}. O motivo está em {nova['html_url']}")
                return 1
            # a execução só guarda a nota depois de publicar o site com ela
            n = guardado("nota-publicada", nova["id"]).get("nota.json") or {}
            if n.get("dia") == rascunho["dia"]:
                print(f"no ar, escrita às {n['hora']}: " + " ".join("".join(p if isinstance(p, str) else p[0] for p in f) for f in n["frases"]))
                return 0
            print(f"FALHOU: a execução {nova['id']} terminou sem guardar a nota de hoje.")
            return 1
    print("ESPERE: a publicação ainda não terminou. Confira daqui a pouco com python3 -m ferramentas.nota.preparar.")
    return 3


if __name__ == "__main__":
    sys.exit(main())
