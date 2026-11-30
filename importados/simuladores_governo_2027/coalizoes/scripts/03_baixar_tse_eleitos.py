#!/usr/bin/env python3
"""Baixa do servidor de divulgação do TSE o resultado oficial de 2026 para Senador (cargo 5) e
Deputado Federal (cargo 6) nas 27 UFs e grava os eleitos (com suplentes, no Senado).
Saída: dados/proc/eleitos_2026_camara.csv, eleitos_2026_senado.csv, candidatos_2026_depfed.csv"""
import os, json, gzip, csv, time, urllib.request
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BR = os.path.join(RAIZ, "dados", "bruto", "tse"); PR = os.path.join(RAIZ, "dados", "proc")
os.makedirs(BR, exist_ok=True); os.makedirs(PR, exist_ok=True)
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
UFS = "ac al ap am ba ce df es go ma mt ms mg pa pb pr pe pi rj rn rs ro rr sc se sp to".split()
ELE = 6259
def baixar(uf, cargo):
    dest = os.path.join(BR, f"{uf}-c{cargo:04d}.json")
    url = f"https://resultados.tse.jus.br/oficial/ele2026/{ELE}/dados/{uf}/{uf}-c{cargo:04d}-e{ELE:06d}-u.json"
    for t in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
                if r.headers.get("Content-Encoding") == "gzip": b = gzip.decompress(b)
            open(dest, "wb").write(b); return json.loads(b)
        except Exception as e:
            time.sleep(2 * (t + 1))
    raise SystemExit(f"falhou {url}")
dep, sen, todos = [], [], []
for uf in UFS:
    for cargo in (5, 6):
        d = baixar(uf, cargo)
        carg = d["carg"][0]
        for a in carg["agr"]:
            for p in a["par"]:
                for c in p["cand"]:
                    lin = {"uf": uf.upper(), "sqcand": c["sqcand"], "numero": c["n"], "nome": c["nm"], "nome_urna": c["nmu"],
                           "nascimento": c.get("dt", ""), "partido": p["sg"], "federacao": p.get("nfed", ""),
                           "agremiacao": a["nm"], "tipo_agr": a.get("tp"), "composicao": a.get("com"),
                           "situacao": c.get("st", ""), "eleito": c.get("e", ""), "votos": c.get("vap", ""),
                           "gerado_em": d.get("dg", "") + " " + d.get("hg", "")}
                    if cargo == 6:
                        todos.append(lin)
                        if c.get("e") == "s": dep.append(lin)
                    elif c.get("e") == "s":
                        for s in c.get("vs", []):
                            lin[f"{s['tp']}_nome"] = s["nm"]; lin[f"{s['tp']}_urna"] = s["nmu"]; lin[f"{s['tp']}_partido"] = s.get("sgp", "")
                        sen.append(lin)
def grava(nome, linhas):
    cols = []
    for l in linhas:
        for k in l:
            if k not in cols: cols.append(k)
    with open(os.path.join(PR, nome), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(linhas)
grava("eleitos_2026_camara.csv", dep); grava("eleitos_2026_senado.csv", sen); grava("candidatos_2026_depfed.csv", todos)
import collections
print("deputados eleitos:", len(dep), "| senadores eleitos:", len(sen))
print("situações (dep):", collections.Counter(l["situacao"] for l in dep))
print("Câmara por partido:", sorted(collections.Counter(l["partido"] for l in dep).items(), key=lambda x: -x[1]))
print("Senado por partido:", sorted(collections.Counter(l["partido"] for l in sen).items(), key=lambda x: -x[1]))
print("gerado_em min/max:", min(l["gerado_em"] for l in dep), max(l["gerado_em"] for l in dep))
