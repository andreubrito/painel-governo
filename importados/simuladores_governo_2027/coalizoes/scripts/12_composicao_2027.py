#!/usr/bin/env python3
"""Composição do Congresso em 2027.
Câmara: 513 eleitos (TSE), casados com o cadastro da Câmara (id do deputado) por nome civil + nascimento.
Senado: 54 eleitos em 2026 (TSE, com suplentes) + 27 com mandato até 2031 (API do Senado, com suplentes).
Saídas: dados/proc/camara_2027.csv, senado_2027.csv"""
import os, json, csv, re, time, unicodedata, urllib.request, pandas as pd
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PR = os.path.join(RAIZ, "dados", "proc"); BR = os.path.join(RAIZ, "dados", "bruto")
def sa(s): return re.sub(r"\s+", " ", "".join(c for c in unicodedata.normalize("NFD", s if isinstance(s, str) else "") if unicodedata.category(c) != "Mn").upper()).strip()
FED = {"PT": "FE Brasil (PT/PCdoB/PV)", "PCDOB": "FE Brasil (PT/PCdoB/PV)", "PV": "FE Brasil (PT/PCdoB/PV)", "PSOL": "PSOL/Rede", "REDE": "PSOL/Rede", "PSDB": "PSDB/Cidadania", "CIDADANIA": "PSDB/Cidadania",
       "UNIÃO": "União Progressista (União/PP)", "PP": "União Progressista (União/PP)", "PRD": "Renovação Solidária (PRD/Solidariedade)", "SOLIDARIEDADE": "Renovação Solidária (PRD/Solidariedade)"}
def np_(p): return {"PCDOB": "PCdoB", "PC do B": "PCdoB"}.get(p, p)
# ---------------- Câmara
e = pd.read_csv(os.path.join(PR, "eleitos_2026_camara.csv"), dtype=str)
cad = pd.read_csv(os.path.join(BR, "camara", "deputados.csv"), sep=";", dtype=str, encoding="utf-8-sig")
cad["id"] = cad.uri.str.extract(r"/(\d+)$"); cad["k"] = cad.nomeCivil.map(sa); cad["nasc"] = cad.dataNascimento.fillna("").str[:10]
cad["legf"] = pd.to_numeric(cad.idLegislaturaFinal, errors="coerce").fillna(0)
cad = cad[cad.legf >= 50]
e["k"] = e.nome.map(sa); e["nasc"] = pd.to_datetime(e.nascimento, format="%d/%m/%Y", errors="coerce").dt.strftime("%Y-%m-%d")
idx = {}
for r in cad.itertuples(): idx.setdefault(r.k, []).append(r)
ids, como = [], []
for r in e.itertuples():
    c = idx.get(r.k, [])
    if len(c) == 1: ids.append(c[0].id); como.append("nome civil")
    elif len(c) > 1:
        c2 = [x for x in c if x.nasc == r.nasc]
        ids.append(c2[0].id if c2 else c[-1].id); como.append("nome civil + nascimento" if c2 else "nome civil (ambíguo)")
    else:
        c3 = cad[(cad.nasc == r.nasc) & cad.k.map(lambda k: k.split(" ")[0] == r.k.split(" ")[0] and k.split(" ")[-1] == r.k.split(" ")[-1])]
        if len(c3) == 1: ids.append(c3.iloc[0].id); como.append("nascimento + 1º e último nome")
        else: ids.append(""); como.append("")
e["dep_id"] = ids; e["casamento"] = como
e["partido"] = e.partido.map(np_); e["federacao"] = e.partido.map(lambda p: FED.get(p.upper() if p != "PCdoB" else "PCDOB", p))
e[["uf", "nome", "nome_urna", "partido", "federacao", "situacao", "votos", "nascimento", "dep_id", "casamento", "sqcand"]].to_csv(os.path.join(PR, "camara_2027.csv"), index=False)
print("Câmara 2027:", len(e), "| com id na Câmara (já exerceram mandato):", (e.dep_id != "").sum(), "|", e.casamento.value_counts().to_dict())
# ---------------- Senado
S = json.load(open(os.path.join(BR, "senado", "senadores_atual.json"), encoding="utf-8"))["ListaParlamentarEmExercicio"]["Parlamentares"]["Parlamentar"]
def partido_de(cod):
    cache = os.path.join(BR, "senado", f"sen_{cod}.json")
    if not os.path.exists(cache):
        try:
            req = urllib.request.Request(f"https://legis.senado.leg.br/dadosabertos/senador/{cod}", headers={"Accept": "application/json", "User-Agent": "panorama-coalizoes/1.0"})
            open(cache, "wb").write(urllib.request.urlopen(req, timeout=60).read()); time.sleep(0.3)
        except Exception: return ""
    try:
        i = json.load(open(cache, encoding="utf-8"))["DetalheParlamentar"]["Parlamentar"]["IdentificacaoParlamentar"]
        return i.get("SiglaPartidoParlamentar", "") or ""
    except Exception: return ""
linhas = []
for p in S:
    m = p["Mandato"]; seg = (m.get("SegundaLegislaturaDoMandato") or {}).get("NumeroLegislatura")
    if seg != "58": continue
    i = p["IdentificacaoParlamentar"]; sup = (m.get("Suplentes") or {}).get("Suplente") or []
    if isinstance(sup, dict): sup = [sup]
    l = {"uf": i["UfParlamentar"], "origem": "mandato até 2031", "sen_id": i["CodigoParlamentar"], "nome": i["NomeParlamentar"], "partido": i.get("SiglaPartidoParlamentar", ""),
         "participacao": m.get("DescricaoParticipacao", "")}
    for s in sup:
        k = "s1" if s["DescricaoParticipacao"].startswith("1") else "s2"
        l[k + "_nome"] = s["NomeParlamentar"]; l[k + "_id"] = s["CodigoParlamentar"]; l[k + "_partido"] = partido_de(s["CodigoParlamentar"])
    linhas.append(l)
print("Senado: cadeiras com mandato até 2031:", len(linhas))
t = pd.read_csv(os.path.join(PR, "eleitos_2026_senado.csv"), dtype=str).fillna("")
atual = {sa(p["IdentificacaoParlamentar"]["NomeCompletoParlamentar"]): p["IdentificacaoParlamentar"]["CodigoParlamentar"] for p in S}
for r in t.itertuples():
    linhas.append({"uf": r.uf, "origem": "eleito em 2026", "sen_id": atual.get(sa(r.nome), ""), "nome": r.nome_urna.title(), "nome_civil": r.nome, "partido": np_(r.partido), "participacao": "Titular",
                   "s1_nome": r.s1_urna.title(), "s1_partido": np_(r.s1_partido), "s2_nome": r.s2_urna.title(), "s2_partido": np_(r.s2_partido), "votos": r.votos})
s = pd.DataFrame(linhas).fillna("")
s["partido"] = s.partido.map(lambda p: {"PODEMOS": "PODE", "PCDOB": "PCdoB"}.get(p.upper(), p.upper()) if p else "S/PART")
s.to_csv(os.path.join(PR, "senado_2027.csv"), index=False)
print("Senado 2027:", len(s), "|", s.groupby("origem").size().to_dict()); print(s.partido.value_counts().to_dict())
print("reeleitos (em exercício hoje e eleitos em 2026):", (s[s.origem == "eleito em 2026"].sen_id != "").sum())
print(s[s.origem == "mandato até 2031"][["uf", "nome", "partido", "participacao", "s1_nome", "s1_partido"]].to_string(index=False, header=False))
