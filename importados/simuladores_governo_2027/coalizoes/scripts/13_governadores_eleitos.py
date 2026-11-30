#!/usr/bin/env python3
"""Governadores eleitos em 2026 (TSE, 1º e 2º turnos) — usado para identificar senadores com mandato até 2031
que deixam a cadeira para o suplente. Saída: dados/proc/governadores_2026.csv"""
import os, json, gzip, csv, time, urllib.request
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BR = os.path.join(RAIZ, "dados", "bruto", "tse"); PR = os.path.join(RAIZ, "dados", "proc")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"   # mesmo cabeçalho do pipeline de apuração
UFS = "ac al ap am ba ce df es go ma mt ms mg pa pb pr pe pi rj rn rs ro rr sc se sp to".split()
def baixar(ele, uf):
    url = f"https://resultados.tse.jus.br/oficial/ele2026/{ele}/dados/{uf}/{uf}-c0003-e{ele:06d}-u.json"
    for t in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
                if r.headers.get("Content-Encoding") == "gzip": b = gzip.decompress(b)
            open(os.path.join(BR, f"{uf}-c0003-e{ele}.json"), "wb").write(b); return json.loads(b)
        except Exception: time.sleep(2)
    return None
out = []
for ele in (6259, 6260):
    for uf in UFS:
        d = baixar(ele, uf)
        if not d: continue
        for a in d["carg"][0]["agr"]:
            for p in a["par"]:
                for c in p["cand"]:
                    if c.get("e") == "s":
                        out.append({"uf": uf.upper(), "turno": 1 if ele == 6259 else 2, "nome": c["nm"], "nome_urna": c["nmu"], "partido": p["sg"], "situacao": c.get("st", ""), "pct": c.get("pvap", "")})
with open(os.path.join(PR, "governadores_2026.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
print(len(out), "eleitos |", " ; ".join(f"{o['uf']} {o['nome_urna'].title()} ({o['partido']}, {o['turno']}ºt)" for o in sorted(out, key=lambda o: o['uf'])))
