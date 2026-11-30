#!/usr/bin/env python3
"""Baixa os arquivos anuais de votações da Câmara (Dados Abertos).
Uso: python3 01_baixar_camara.py [ano_ini] [ano_fim]
Saída: dados/bruto/camara/<conjunto>-<ano>.csv (incremental: pula o que já existe, salvo o ano corrente)."""
import sys, os, urllib.request, time, datetime
BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dados", "bruto", "camara")
os.makedirs(BASE, exist_ok=True)
CONJ = ["votacoes", "votacoesVotos", "votacoesOrientacoes", "votacoesObjetos", "votacoesProposicoes"]
a0 = int(sys.argv[1]) if len(sys.argv) > 1 else 2001
a1 = int(sys.argv[2]) if len(sys.argv) > 2 else datetime.date.today().year
def baixar(url, dest, tent=4):
    for t in range(tent):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "panorama-coalizoes/1.0"})
            with urllib.request.urlopen(req, timeout=300) as r, open(dest + ".part", "wb") as f:
                while True:
                    b = r.read(1 << 20)
                    if not b: break
                    f.write(b)
            os.replace(dest + ".part", dest); return True
        except urllib.error.HTTPError as e:
            if e.code == 404: return False
            time.sleep(3 * (t + 1))
        except Exception as e:
            time.sleep(3 * (t + 1))
    return False
for ano in range(a0, a1 + 1):
    for c in CONJ:
        dest = os.path.join(BASE, f"{c}-{ano}.csv")
        if os.path.exists(dest) and ano < datetime.date.today().year: continue
        ok = baixar(f"https://dadosabertos.camara.leg.br/arquivos/{c}/csv/{c}-{ano}.csv", dest)
        print(ano, c, "ok" if ok else "AUSENTE", os.path.getsize(dest) if ok else 0, flush=True)
for nome in ["deputados", "legislaturas"]:
    dest = os.path.join(BASE, f"{nome}.csv")
    print(nome, baixar(f"https://dadosabertos.camara.leg.br/arquivos/{nome}/csv/{nome}.csv", dest), flush=True)
