#!/usr/bin/env python3
"""Dados da página "Comissões e blocos": bancadas de 2027, comissões permanentes das duas Casas, regra de
proporcionalidade de cada regimento, cenários de blocos, apoio esperado por partido (do simulador) e histórico.
Entradas (todas públicas): dados/bruto/comissoes/ (Dados Abertos da Câmara e do Senado, Ato da Mesa nº 11/2023),
dados/proc/camara_2027.csv, saida/coalizoes_dados.js e taxas_simulador.json (lido da própria página do simulador).
Saída: saida/comissoes_dados.js (window.__APL_COMISSOES__)."""
import json, math, os, collections, datetime
import pandas as pd
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BR = os.path.join(RAIZ, "dados", "bruto", "comissoes"); SAI = os.path.join(RAIZ, "saida")
lej = lambda *p: json.load(open(os.path.join(*p), encoding="utf-8"))


def aloca(tam, vagas, total=None):
    """Quociente e maiores sobras (RICD, art. 27, caput e § 1º). Devolve vagas por bancada e se houve empate na última sobra."""
    total = total or sum(tam.values())
    q = {k: v * vagas / total for k, v in tam.items()}
    r = {k: int(math.floor(x + 1e-9)) for k, x in q.items()}
    sobra = vagas - sum(r.values())
    ordem = sorted(tam, key=lambda k: (-(q[k] - r[k]), -tam[k]))
    empate = 0 < sobra < len(ordem) and abs((q[ordem[sobra - 1]] - r[ordem[sobra - 1]]) - (q[ordem[sobra]] - r[ordem[sobra]])) < 1e-9
    for k in ordem[:max(0, sobra)]: r[k] += 1
    return r, empate


# ---------- partidos, federações e bancadas de 2027 ----------
t = open(os.path.join(SAI, "coalizoes_dados.js"), encoding="utf-8").read(); D = json.loads(t[t.index("{"):t.rindex("}") + 1])
TX = lej(BR, "taxas_simulador.json")
num = lambda s: float(s.replace(".", "").replace(",", ".")) if s and s not in ("–", "-") else None
curto = {l["p"]: l["t"][0] for l in TX["lula3"]["linhas"]}
cam = pd.read_csv(os.path.join(RAIZ, "dados", "proc", "camara_2027.csv"))
banc_c = cam.partido.value_counts().to_dict()
banc_s = {}
for l in TX["lula3"]["linhas"]:
    if " de " in l["t"][2]: banc_s[l["p"]] = int(l["t"][2].split(" de ")[1])
assert sum(banc_c.values()) == 513 and sum(banc_s.values()) == 81, (sum(banc_c.values()), sum(banc_s.values()))
FED = {"FE Brasil": ("Federação Brasil da Esperança", ["PT", "PCdoB", "PV"]), "União Progressista": ("Federação União Progressista", ["UNIÃO", "PP"]),
       "PSDB/Cidadania": ("Federação PSDB-Cidadania", ["PSDB"]), "PSOL/Rede": ("Federação PSOL-Rede", ["PSOL", "REDE"]),
       "Renovação Solidária": ("Federação Renovação Solidária", ["PRD", "SOLIDARIEDADE"])}
for p, v in D["partidos"].items():                      # confere com o cadastro do simulador
    if v["fed"]: assert p in FED[v["fed"]][1], (p, v["fed"])
de_fed = {p: f for f, (_, ps) in FED.items() for p in ps}
partidos = {}
for p in sorted(set(banc_c) | set(banc_s)):
    m = D["partidos"].get(p, {})
    partidos[p] = dict(nome=m.get("nome", "Sem partido" if p == "S/PART" else p), curto=curto.get(p, p), cor=m.get("cor", "#9aa39d"), fed=de_fed.get(p, ""), campo=m.get("campo", ""))


def unidades(banc):
    """Bancadas regimentais: a federação conta como um partido só; senador sem partido não forma bancada."""
    u = collections.OrderedDict()
    for p, n in banc.items():
        if p == "S/PART": continue
        k = de_fed.get(p, p)
        u.setdefault(k, dict(id=k, nome=(FED[k][0] if k in FED else partidos[p]["nome"]), curto=(k if k in FED else partidos[p]["curto"]), partidos={}, fed=k in FED))
        u[k]["partidos"][p] = n
    for v in u.values():
        v["n"] = sum(v["partidos"].values())
        if v["fed"] and len(v["partidos"]) == 1: v["curto"] = partidos[list(v["partidos"])[0]]["curto"]
        ordp = sorted(v["partidos"], key=lambda p: -(banc_c.get(p, 0) + banc_s.get(p, 0))); v["cor"] = partidos[ordp[0]]["cor"]
        if v["fed"] and len(ordp) > 1: v["curto"] = "-".join("SD" if p == "SOLIDARIEDADE" else partidos[p]["curto"] for p in ordp); v["nome"] += " (" + ", ".join(partidos[p]["curto"] for p in ordp) + ")"
    return sorted(u.values(), key=lambda v: -v["n"])


# ---------- apoio esperado por partido em cada cenário de coalizão (votação de dificuldade mediana, maioria absoluta) ----------
cen = []
for cid, c in TX.items():
    tc, ts, coal = {}, {}, []
    for l in c["linhas"]:
        vc, vs = l["t"][1], l["t"][2]
        if " de " in vc: tc[l["p"]] = round(num(vc.split(" de ")[0]) / int(vc.split(" de ")[1]), 4)
        if " de " in vs: ts[l["p"]] = round(num(vs.split(" de ")[0]) / int(vs.split(" de ")[1]), 4)
        if l["grupo"].startswith("Na coalizão"): coal.append(l["p"])
    cen.append(dict(id=cid, nome=c["nome"], coalizao=coal, taxa_c=tc, taxa_s=ts))

# ---------- comissões ----------
ato = lej(BR, "cam_ato11_2023.json"); orgs = {o["sigla"]: o for o in lej(BR, "cam_orgaos.json")}
PESO_C = ["CCJC", "CFT", "CFFC", "CREDN", "CSAUDE", "CE", "CAPADR", "CME", "CSPCCO", "CVT", "CTRAB", "CCTI"]
com_c = []
for s, v in ato["anexo1"].items():
    if s == "MESA": continue
    com_c.append(dict(sigla=s, nome=orgs[s]["nome"].replace("Comissão de ", "").replace("Comissão da ", "").replace("Comissão do ", ""), vagas=v["vagas"], cumulativa=bool(v["cum"])))
com_c.sort(key=lambda c: (PESO_C.index(c["sigla"]) if c["sigla"] in PESO_C else 99, -c["vagas"], c["sigla"]))
sen = lej(BR, "sen_resumo.json")
ORD_S = ["CCJ", "CAE", "CI", "CAS", "CE", "CRE", "CDH", "CSP", "CMA", "CDR", "CRA", "CCT", "CTFC", "CCDD", "CEsp", "CDD"]
com_s = [dict(sigla=s, nome=sen[s]["nome"].replace("Comissão de ", ""), vagas=int(sen[s]["q"]["SenadoresTitulares"])) for s in ORD_S]
assert len(com_c) == 30 and len(com_s) == 16

# ---------- histórico: Senado 2025-2026 (composição no ar) ----------
AB = {"Bloco Parlamentar Democracia": "Democracia", "Bloco Parlamentar da Resistência Democrática": "Resistência Democrática", "Bloco Parlamentar Vanguarda": "Vanguarda",
      "Bloco Parlamentar Pelo Brasil": "Pelo Brasil", "Bloco Parlamentar Aliança": "Aliança"}
# bancadas em 1º/2/2025 (Agência Senado, 5/2/2025) e blocos registrados em 18/2/2025 (Dados Abertos do Senado)
B25 = {"Democracia": dict(partidos={"MDB": 11, "UNIÃO": 7, "PODE": 4, "PSDB": 3}), "Resistência Democrática": dict(partidos={"PSD": 14, "PSB": 4}),
       "Vanguarda": dict(partidos={"PL": 14, "NOVO": 1}), "Pelo Brasil": dict(partidos={"PT": 10, "PDT": 3}), "Aliança": dict(partidos={"PP": 6, "REPUBLICANOS": 4})}
for b in B25.values(): b["n"] = sum(b["partidos"].values())
assert sum(b["n"] for b in B25.values()) == 81
tam25 = {k: b["n"] for k, b in B25.items()}; hs = []; iguais = 0
for s in ORD_S:
    real = {AB[k]: b["tit"] for k, b in sen[s]["blocos"].items() if k in AB}
    calc, emp = aloca(tam25, int(sen[s]["q"]["SenadoresTitulares"]), 81)
    dif = sum(abs(calc[k] - real.get(k, 0)) for k in tam25)
    ok = dif == 0 or (emp and dif == 2)                 # no empate, a sobra pode ir para qualquer um dos empatados
    iguais += ok
    pres = sen[s]["cargos"][0] if sen[s]["cargos"] else None
    hs.append(dict(sigla=s, vagas=int(sen[s]["q"]["SenadoresTitulares"]), real=real, calc=calc, empate=bool(emp), ok=bool(ok),
                   pres=(pres[1].replace("Senadora ", "").replace("Senador ", "") if pres else ""), pres_banc=(pres[2].strip("()") if pres else "")))
print("Senado 2025: comissões reproduzidas pelo cálculo:", iguais, "de", len(hs), "| empates:", [h["sigla"] for h in hs if h["empate"]])
PRES_S23 = {"CCJ": ("Davi Alcolumbre", "UNIÃO"), "CAE": ("Vanderlan Cardoso", "PSD"), "CRE": ("Renan Calheiros", "MDB"), "CI": ("Confúcio Moura", "MDB"),
            "CDH": ("Paulo Paim", "PT"), "CMA": ("Leila Barros", "PDT"), "CE": ("Flávio Arns", "PSB"), "CTFC": ("Omar Aziz", "PSD")}

# ---------- histórico: Câmara 2023 (Ato da Mesa nº 11/2023) ----------
E22 = {"PL": 99, "FE Brasil": 80, "UNIÃO": 59, "PP": 47, "MDB": 42, "PSD": 42, "REPUBLICANOS": 41, "PODE": 18, "PSDB-CIDADANIA": 18, "PDT": 17, "PSB": 14,
       "AVANTE": 7, "SOLIDARIEDADE": 7, "MAIS BRASIL": 5}            # eleitos em 2022, já com as fusões de 2023 (PSC no Podemos, Pros no Solidariedade, Patriota e PTB)
assert sum(E22.values()) + 14 + 3 == 513
hc = []; n1 = n2 = 0; dif_tot = 0
for c in com_c:
    s = c["sigla"]; a1 = ato["anexo1"][s]; a2 = ato["anexo2"][s]
    c1, _ = aloca({"bloco": sum(E22.values()), "psol_rede": 14, "novo": 3}, a1["vagas"], 513)
    ok1 = all(c1[k] == a1[k] for k in ("bloco", "psol_rede", "novo")); n1 += ok1
    c2, e2 = aloca(E22, a2["total"])
    dif = sum(abs(c2[k] - a2[k]) for k in E22); n2 += dif == 0; dif_tot += dif
    hc.append(dict(sigla=s, vagas=a1["vagas"], n1_real=[a1["bloco"], a1["psol_rede"], a1["novo"]], n1_calc=[c1["bloco"], c1["psol_rede"], c1["novo"]],
                   real={k: a2[k] for k in E22}, calc=c2, dif=dif))
tot_vagas = sum(h["vagas"] for h in hc)
print(f"Câmara 2023: 1º nível igual em {n1} de 30; dentro do blocão, {n2} de 30 idênticas; vagas fora do lugar: {dif_tot // 2} de {tot_vagas}")
PRES_C25 = {"CASP": "AVANTE", "CAPADR": "PL", "CCTI": "PP", "CPOVOS": "PV", "CCOM": "REPUBLICANOS", "CCJC": "UNIÃO", "CCULT": "PT", "CDC": "PCdoB", "CMULHER": "PSOL",
            "CIDOSO": "SOLIDARIEDADE", "CPD": "PSB", "CDE": "REPUBLICANOS", "CDU": "MDB", "CDHMIR": "PT", "CE": "UNIÃO", "CESPO": "PSD", "CFT": "PT", "CFFC": "PV",
            "CICS": "PSDB", "CINDRE": "UNIÃO", "CLP": "PRD", "CMADS": "MDB", "CME": "PSD", "CPASF": "PODE", "CREDN": "PL", "CSAUDE": "PL", "CSPCCO": "PL",
            "CTRAB": "PDT", "CTUR": "PL", "CVT": "PP"}                   # Agência Câmara, 19/3/2025
assert set(PRES_C25) == {c["sigla"] for c in com_c}
U22 = {"PL": "PL", "PT": "FE Brasil", "PV": "FE Brasil", "PCdoB": "FE Brasil", "UNIÃO": "UNIÃO", "PP": "PP", "MDB": "MDB", "PSD": "PSD", "REPUBLICANOS": "REPUBLICANOS",
       "PODE": "PODE", "PSDB": "PSDB-CIDADANIA", "PDT": "PDT", "PSB": "PSB", "AVANTE": "AVANTE", "SOLIDARIEDADE": "SOLIDARIEDADE", "PRD": "MAIS BRASIL", "PSOL": "PSOL-REDE"}
real25 = collections.Counter(U22[p] for p in PRES_C25.values())
calc25, _ = aloca({**E22, "PSOL-REDE": 14, "NOVO": 3}, 30, 513)
pres25 = [dict(banc=k, n=({**E22, "PSOL-REDE": 14, "NOVO": 3})[k], calc=calc25[k], real=real25.get(k, 0)) for k in sorted(calc25, key=lambda k: -({**E22, "PSOL-REDE": 14, "NOVO": 3})[k])]
print("Câmara 2025, presidências (cálculo × real):", [(p["banc"], p["calc"], p["real"]) for p in pres25])

saida = dict(
    meta=dict(gerado_em=datetime.datetime.now().strftime("%d/%m/%Y %H:%M"), simulador_gerado_em=D["meta"].get("gerado_em", "")),
    partidos=partidos, cenarios=cen,
    camara=dict(total=513, minimo_bloco=16, bancadas=unidades(banc_c), comissoes=com_c, n_pres=30, cpi=171, mesa=7),
    senado=dict(total=81, minimo_bloco=9, bancadas=unidades(banc_s), sem_partido=banc_s.get("S/PART", 0), comissoes=com_s, n_pres=16, cpi=27, mesa=7),
    hist=dict(senado25=dict(blocos=B25, comissoes=hs, iguais=iguais, pres23=PRES_S23),
              camara23=dict(bancadas=E22, fora=dict(psol_rede=14, novo=3), comissoes=hc, n1=n1, n2=n2, fora_do_lugar=dif_tot // 2, total_vagas=tot_vagas),
              camara25=dict(pres=PRES_C25, quadro=pres25, ccj=[["2023", "PT", "Rui Falcão"], ["2024", "PL", "Caroline de Toni"], ["2025", "UNIÃO", "Paulo Azi"]])))
txt = "window.__APL_COMISSOES__ = " + json.dumps(saida, ensure_ascii=False, separators=(",", ":")) + ";\n"
open(os.path.join(SAI, "comissoes_dados.js"), "w", encoding="utf-8").write(txt)
print("comissoes_dados.js:", round(len(txt.encode()) / 1024, 1), "KB |", len(saida["camara"]["bancadas"]), "bancadas na Câmara,", len(saida["senado"]["bancadas"]), "no Senado")
print("Câmara:", [(u["curto"], u["n"]) for u in saida["camara"]["bancadas"]]); print("Senado:", [(u["curto"], u["n"]) for u in saida["senado"]["bancadas"]])
