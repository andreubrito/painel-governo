#!/usr/bin/env python3
"""Monta o arquivo de dados do simulador (saida/coalizoes_dados.js -> window.__APL_COALIZOES__)."""
import os, re, json, datetime, unicodedata, numpy as np, pandas as pd
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PR = os.path.join(RAIZ, "dados", "proc"); REF = os.path.join(RAIZ, "dados", "ref"); BR = os.path.join(RAIZ, "dados", "bruto"); SAI = os.path.join(RAIZ, "saida"); os.makedirs(SAI, exist_ok=True)
def sa(s): return re.sub(r"\s+", " ", "".join(c for c in unicodedata.normalize("NFD", s if isinstance(s, str) else "") if unicodedata.category(c) != "Mn").upper()).strip()
r3 = lambda x: None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 3)
par = json.load(open(os.path.join(PR, "modelo_parametros.json")))
REG = {"AC": "N", "AP": "N", "AM": "N", "PA": "N", "RO": "N", "RR": "N", "TO": "N", "AL": "NE", "BA": "NE", "CE": "NE", "MA": "NE", "PB": "NE", "PE": "NE", "PI": "NE", "RN": "NE", "SE": "NE",
       "DF": "CO", "GO": "CO", "MT": "CO", "MS": "CO", "ES": "SE", "MG": "SE", "RJ": "SE", "SP": "SE", "PR": "S", "RS": "S", "SC": "S"}
# ---------------- partidos
cp = pd.read_csv(os.path.join(REF, "classificacao_partidos.csv")).fillna("")
ideo = pd.read_csv(os.path.join(REF, "ideologia_brc2023.csv")).set_index("partido").ideologia.to_dict()
IDEO = {"PL": ideo["PR"], "PT": ideo["PT"], "UNIÃO": 8.27, "PSD": ideo["PSD"], "PP": ideo["PP"], "REPUBLICANOS": ideo["PRB"], "MDB": ideo["MDB"], "PODE": ideo["PODE"], "PSB": ideo["PSB"], "PSOL": ideo["PSOL"],
        "PCdoB": ideo["PCdoB"], "PSDB": ideo["PSDB"], "NOVO": ideo["NOVO"], "PV": ideo["PV"], "PDT": ideo["PDT"], "AVANTE": ideo["AVANTE"], "PRD": 8.06, "SOLIDARIEDADE": 6.92, "REDE": ideo["REDE"],
        "MISSÃO": ideo["NOVO"], "CIDADANIA": ideo["PPS"], "S/PART": 7.0}
NOMES = {"PL": "Partido Liberal", "PT": "Partido dos Trabalhadores", "UNIÃO": "União Brasil", "PSD": "Partido Social Democrático", "PP": "Progressistas", "REPUBLICANOS": "Republicanos", "MDB": "Movimento Democrático Brasileiro",
         "PODE": "Podemos", "PSB": "Partido Socialista Brasileiro", "PSOL": "Partido Socialismo e Liberdade", "PCdoB": "Partido Comunista do Brasil", "PSDB": "Partido da Social Democracia Brasileira", "NOVO": "Partido Novo",
         "PV": "Partido Verde", "PDT": "Partido Democrático Trabalhista", "AVANTE": "Avante", "PRD": "Partido Renovação Democrática", "SOLIDARIEDADE": "Solidariedade", "REDE": "Rede Sustentabilidade", "MISSÃO": "Missão",
         "CIDADANIA": "Cidadania", "S/PART": "Sem partido"}
FED = {"PT": "FE Brasil", "PCdoB": "FE Brasil", "PV": "FE Brasil", "PSOL": "PSOL/Rede", "REDE": "PSOL/Rede", "PSDB": "PSDB/Cidadania", "CIDADANIA": "PSDB/Cidadania", "UNIÃO": "União Progressista", "PP": "União Progressista",
       "PRD": "Renovação Solidária", "SOLIDARIEDADE": "Renovação Solidária"}
cpk = {sa(r.partido).replace(" ", ""): r for r in cp.itertuples()}
CAMPO = {"Base de Lula": "Núcleo", "Centro": "Centro", "Oposição": "Oposição", "Outros": "Outros"}
def pinfo(p):
    r = cpk.get(sa(p).replace(" ", "").replace("UNIAO", "UNIÃO") if False else sa(p).replace(" ", ""))
    return {"nome": NOMES.get(p, p), "cor": (r.cor if r is not None else "#9e9e9e"), "ideo": IDEO.get(p), "campo": CAMPO.get(r.grupo, "Centro") if r is not None else "Centro", "fed": FED.get(p, "")}
# ---------------- Câmara
c27 = pd.read_csv(os.path.join(PR, "camara_2027.csv"), dtype=str).fillna("")
el = pd.read_csv(os.path.join(PR, "eleitos_2026_camara.csv"), dtype=str).fillna("")
c27["agr"] = c27.sqcand.map(el.set_index("sqcand").agremiacao)
md = pd.read_csv(os.path.join(PR, "modelo_camara_deputados.csv"), dtype={"dep_id": str}); md["reg"] = md.uf.map(REG)
mp = md.groupby("partido").agg(th=("theta", "mean"), sd=("theta", "std"), pr=("presenca", "mean"), n=("theta", "size"))
K = 3.0
def th_grupo(p, uf):
    if p not in mp.index: return float(md.theta.mean())
    g = md[(md.partido == p) & (md.uf == uf)]; rg = md[(md.partido == p) & (md.reg == REG[uf])]
    base = (rg.theta.sum() + K * mp.th[p]) / (len(rg) + K)
    return float((g.theta.sum() + K * base) / (len(g) + K))
thPU = {p: {uf: r3(th_grupo(p, uf)) for uf in REG} for p in sorted(set(c27.partido))}
mdi = md.set_index("dep_id")
assentos = []
for r in c27.itertuples():
    if r.dep_id and r.dep_id in mdi.index and mdi.n_votos[r.dep_id] >= 25:
        x = mdi.loc[r.dep_id]; assentos.append([r.uf, r.nome_urna.title(), r.partido, r3(x.theta), r3(x.presenca), 1, r.agr, r3(x.gov_pct)])
    else:
        assentos.append([r.uf, r.nome_urna.title(), r.partido, thPU[r.partido][r.uf], r3(mp.pr.get(r.partido, md.presenca.mean())), 0, r.agr, None])
cand = pd.read_csv(os.path.join(PR, "candidatos_2026_depfed.csv"), dtype=str).fillna("")
cand["v"] = pd.to_numeric(cand.votos, errors="coerce").fillna(0)
sup = {}
for (uf, agr), g in cand[cand.situacao.str.contains("Suplente", case=False)].groupby(["uf", "agremiacao"]):
    sup[f"{uf}|{agr}"] = [[x.nome_urna.title(), {"PCDOB": "PCdoB"}.get(x.partido, x.partido)] for x in g.sort_values("v", ascending=False).head(6).itertuples()]
mv = pd.read_csv(os.path.join(PR, "modelo_camara_votacoes.csv"), low_memory=False)
REFC = [("2357053-47", "Arcabouço fiscal (PLP 93/2023), texto-base"), ("2196833-326", "Reforma tributária (PEC 45/2019), 1º turno"), ("2345493-41", "MP da organização dos ministérios (MPV 1154/2023)"),
        ("2310837-8", "Urgência do PL das Fake News (PL 2630/2020)"), ("345311-276", "Marco temporal (PL 490/2007), destaque"), ("2355135-49", "Sustação dos decretos do saneamento (PDL 98/2023)"),
        ("2430143-140", "Regulamentação da reforma tributária (PLP 68/2024)"), ("2473389-58", "Pacote fiscal: PLP 210/2024, substitutivo"), ("2473375-78", "Pacote fiscal: BPC e salário mínimo (PL 4614/2024), destaque"),
        ("347421-200", "PEC do pacote fiscal (PEC 31/2007 e apensadas), 1º turno"), ("2515648-44", "Derrubada do decreto do IOF (PDL 214/2025)"), ("2454495-144", "PEC dos precatórios (PEC 66/2023), 1º turno"),
        ("2562149-7", "Urgência do PL da anistia (PL 2162/2023)"), ("2358548-89", "PL 2162/2023 (anistia/dosimetria), substitutivo"), ("2579832-62", "PL 5582/2025 (organizações criminosas), substitutivo")]
def refs(m, lista, idcol="id"):
    out = []
    m = m.set_index(idcol)
    for vid, rot in lista:
        if vid not in m.index: print("  ref ausente:", vid); continue
        x = m.loc[vid]; gov = str(x.get("orient_gov", x.get("gov", "")))[0]
        out.append({"id": str(vid), "rot": rot, "data": str(x.data)[:10], "gov": "Sim" if gov == "S" else "Não", "sim": int(x.n_S), "nao": int(x.n_N), "com_gov": int(x.com_gov), "votantes": int(x.votantes),
                    "d": r3(x.d), "venceu": bool(x.gov_venceu), "ementa": str(x.get("pementa", x.get("ementa", "")))[:220]})
    return out
ms = pd.read_csv(os.path.join(PR, "modelo_senado_votacoes.csv"))
REFS = [(6714, "Arcabouço fiscal (PLP 93/2023)"), (6773, "Reforma tributária (PEC 45/2019), 1º turno"), (6781, "PEC 8/2021 (decisões monocráticas), 1º turno"), (6824, "PEC 45/2023 (porte de drogas), 1º turno"),
        (6873, "PEC 9/2023 (partidos), 1º turno"), (6914, "PEC 54/2024 (pacote fiscal), 1º turno"), (7013, "PLP 108/2024 (comitê gestor do IBS)"), (7032, "PEC 48/2023 (marco temporal), 1º turno"),
        (7095, "PLP 73/2025"), (7109, "PEC 18/2025, requerimentos do relator")]
hg = pd.read_csv(os.path.join(PR, "hist_governismo_camara.csv")); c0 = (hg[hg.mandato == "Lula 3"].set_index("fam").no_gab_pct / 100).round(3).to_dict()
c0 = {k: v for k, v in c0.items() if k in NOMES}
c0["PV"] = c0.get("PT", 1.0)      # o PV integra a federação do PT e esteve na base durante todo o mandato
def choques(casa):
    ch = par[casa]["choque_partido_logit"]; g = par[casa]["choque_logit_geral"]
    return {**{k: r3(min(max(v, 0.2), 1.2)) for k, v in ch.items() if k in NOMES}, "_": r3(g)}
camara = {"assentos": assentos, "thPU": thPU, "presP": {p: r3(v) for p, v in mp.pr.items() if p in NOMES}, "sup": sup, "ref": refs(mv, REFC),
          "dq": {str(q): r3(np.percentile(mv.d, q)) for q in (10, 25, 50, 75, 90)}, "choque": choques("camara"), "beta": r3(par["camara"]["beta_logit"]), "beta_ic90": par["camara"]["ic90"],
          "n_votacoes": int(len(mv)), "total": 513}
# ---------------- Senado
s27 = pd.read_csv(os.path.join(PR, "senado_2027.csv"), dtype=str).fillna("")
msn = pd.read_csv(os.path.join(PR, "modelo_senado_senadores.csv"), dtype={"sen_id": str}).set_index("sen_id")
sp = msn.groupby("partido").agg(th=("theta", "mean"), pr=("presenca", "mean"), n=("theta", "size"))
com = [p for p in sp.index if p in mp.index and sp.n[p] >= 2]
b_, a_ = np.polyfit(mp.th[com], sp.th[com], 1, w=np.sqrt(sp.n[com]))
def th_part_sen(p): return float(sp.th[p]) if (p in sp.index and sp.n[p] >= 2) else float(a_ + b_ * (mp.th[p] if p in mp.index else 0.0))
cad = pd.read_csv(os.path.join(BR, "camara", "deputados.csv"), sep=";", dtype=str, encoding="utf-8-sig"); cad["id"] = cad.uri.str.extract(r"/(\d+)$"); cad["k"] = cad.nomeCivil.map(sa)
kid = cad[pd.to_numeric(cad.idLegislaturaFinal, errors="coerce") >= 57].drop_duplicates("k").set_index("k").id.to_dict()
def th_sen(sen_id, partido, nome_civil=""):
    if sen_id and sen_id in msn.index and msn.n_votos[sen_id] >= 12: return float(msn.theta[sen_id]), float(msn.presenca[sen_id]), 1
    d = kid.get(sa(nome_civil)) if nome_civil else None
    if d and d in mdi.index and mdi.n_votos[d] >= 25:
        pc = mdi.partido[d]; dev = mdi.theta[d] - (mp.th[pc] if pc in mp.index else 0)
        return th_part_sen(partido) + b_ * dev, float(sp.pr.get(partido, msn.presenca.mean())), 2
    return th_part_sen(partido), float(sp.pr.get(partido, msn.presenca.mean())), 0
GOVS = {"Sergio Moro": ("Luis Felipe Cunha", "UNIÃO"), "Cleitinho": ("Alex Diniz", "PL"), "Omar Aziz": ("Cheila Moreira", "PT")}
sen = []
for r in s27.itertuples():
    p = r.partido if r.partido != "S/PARTIDO" else "S/PART"
    th, pr, h = th_sen(r.sen_id, p, getattr(r, "nome_civil", ""))
    s1p = r.s1_partido or p; s2p = r.s2_partido or p
    s1t, s1pr, _ = th_sen(getattr(r, "s1_id", ""), s1p); s2t, s2pr, _ = th_sen(getattr(r, "s2_id", ""), s2p)
    ex = 0; nota = ""
    if r.nome in GOVS: ex = 1; s1p = GOVS[r.nome][1]; s1t, s1pr, _ = th_sen("", s1p); nota = "Eleito governador em 2026: a cadeira passa ao 1º suplente."
    if r.nome == "Jussara Lima": nota = "1ª suplente em exercício; o titular é Wellington Dias (PT), licenciado como ministro."
    if r.nome == "Ana Paula Lobato": nota = "Assumiu em definitivo a vaga de Flávio Dino."
    sen.append([r.uf, r.nome, p, r3(th), r3(pr), 0 if r.origem.startswith("mandato") else 1, h, r.s1_nome, s1p, r3(s1t), r.s2_nome, s2p, r3(s2t), ex, nota])
senado = {"assentos": sen, "ref": refs(ms, REFS), "dq": {str(q): r3(np.percentile(ms.d, q)) for q in (10, 25, 50, 75, 90)}, "choque": choques("senado"), "beta": r3(par["senado"]["beta_logit"]),
          "beta_ic90": par["senado"]["ic90"], "n_votacoes": int(len(ms)), "total": 81, "thP": {p: r3(th_part_sen(p)) for p in NOMES if p != "S/PART"}}
# ---------------- pastas e pesos
pe = pd.read_csv(os.path.join(PR, "pesos_pastas_2026.csv"), dtype={"orgao": str})
g = pd.read_csv(os.path.join(PR, "gabinetes.csv")).fillna(""); g3 = g[g.governo == "Lula 3"]
def snap(d): return g3[(g3.inicio <= d) & ((g3.fim == "") | (g3.fim > d))]
MAPA = {"22000": "Agricultura", "24000": "Ciência", "25000": "Fazenda", "26000": "Educação", "28000": "Desenvolvimento, Indústria", "30000": "Justiça", "32000": "Minas", "33000": "Previdência", "35000": "Relações Exteriores",
        "36000": "Saúde", "37000": "Controladoria", "39000": "Transportes", "40000": "Trabalho", "41000": "^Comunicações", "42000": "Cultura", "44000": "Meio Ambiente", "46000": "Gestão", "47000": "Planejamento",
        "49000": "Desenvolvimento Agrário", "51000": "Esporte", "52000": "Defesa", "53000": "Integração", "54000": "Turismo", "55000": "Desenvolvimento e Assistência", "56000": "Cidades", "58000": "Pesca",
        "63000": "Advocacia", "65000": "Mulheres", "67000": "Igualdade Racial", "68000": "Portos", "69000": "Empreendedorismo", "81000": "Direitos Humanos", "84000": "Povos Indígenas"}
PRESID = [("P1", "Casa Civil", "Casa Civil"), ("P2", "Secretaria de Relações Institucionais", "Relações Institucionais"), ("P3", "Secretaria-Geral da Presidência", "Secretaria-Geral"),
          ("P4", "Secretaria de Comunicação Social", "Comunicação Social"), ("P5", "Gabinete de Segurança Institucional", "Segurança Institucional")]
COTA = {"53000": "UNIÃO", "41000": "UNIÃO"}       # pastas contadas pela imprensa na cota do União Brasil, embora o titular não seja filiado
CURTO = {"28000": "Desenvolvimento, Indústria, Comércio e Serviços", "55000": "Desenvolvimento e Assistência Social", "46000": "Gestão e Inovação", "49000": "Desenvolvimento Agrário", "53000": "Integração e Desenvolvimento Regional",
         "44000": "Meio Ambiente e Mudança do Clima", "69000": "Empreendedorismo e Microempresa", "81000": "Direitos Humanos e Cidadania", "24000": "Ciência, Tecnologia e Inovação", "30000": "Justiça e Segurança Pública"}
def titular(rx, d):
    x = snap(d); x = x[x.pasta.str.contains(rx, regex=True)]
    return (x.iloc[0].nome, x.iloc[0].partido) if len(x) else ("", "")
pastas = []
for r in pe.sort_values("discricionario", ascending=False).itertuples():
    if r.orgao in ("60000", "20000"): continue
    nome = CURTO.get(r.orgao, re.sub(r"^Ministério (da|do|de|das|dos) ", "", r.orgao_nome)); tipo = "controle" if r.orgao in ("37000", "63000", "83000") else "ministerio"
    t25 = titular(MAPA[r.orgao], "2025-07-01") if r.orgao in MAPA else ("Gabriel Galípolo", ""); t26 = titular(MAPA[r.orgao], "2026-10-15") if r.orgao in MAPA else ("Gabriel Galípolo", "")
    pastas.append({"id": "O" + r.orgao, "nome": nome, "tipo": tipo, "orgao": r.orgao, "d": {"total": r.total, "disc": r.discricionario, "inv": r.investimento, "emend": r.emendas, "pessoal": r.pessoal, "uos": int(r.n_uos), "reg": int(r.regulatorio)},
                   "ag": r.agencias if isinstance(r.agencias, str) else "", "t25": t25[0], "p25": COTA.get(r.orgao, t25[1]), "f25": t25[1], "t26": t26[0], "p26": t26[1]})
pr_ = pe[pe.orgao == "20000"].iloc[0]
for pid, nome, rx in PRESID:
    t25 = titular(rx, "2025-07-01"); t26 = titular(rx, "2026-10-15")
    pastas.append({"id": pid, "nome": nome, "tipo": "presidencia", "orgao": "20000", "d": {"total": pr_.total / 5, "disc": pr_.discricionario / 5, "inv": pr_.investimento / 5, "emend": 0, "pessoal": pr_.pessoal / 5, "uos": 1, "reg": 0},
                   "ag": "", "t25": t25[0], "p25": t25[1], "f25": t25[1], "t26": t26[0], "p26": t26[1]})
se = pd.read_csv(os.path.join(PR, "segundo_escalao_2026.csv"), dtype={"orgao": str, "uo": str})
se = se[se.discricionario > 5e7]
esc2 = [{"id": "U" + r.uo, "nome": re.sub(r"\s+", " ", r.uo_nome).strip(), "pasta": "O" + r.orgao, "d": {"total": r.total, "disc": r.discricionario, "inv": r.investimento, "emend": r.emendas, "pessoal": r.pessoal, "uos": 0, "reg": 0}, "orc": 1}
        for r in se.sort_values("discricionario", ascending=False).itertuples()]
for i, (n, pasta) in enumerate([("Caixa Econômica Federal", "O25000"), ("Banco do Brasil", "O25000"), ("BNDES", "O28000"), ("Banco do Nordeste", "O25000"), ("Banco da Amazônia", "O25000"), ("Petrobras", "O32000"),
                                ("Itaipu Binacional", "O32000"), ("Correios", "O41000"), ("Telebras", "O41000"), ("Infraero", "O68000"), ("Serpro", "O25000"), ("Dataprev", "O46000"), ("Finep", "O24000"),
                                ("Embratur", "O54000"), ("ApexBrasil", "O28000"), ("Sebrae", "O69000")]):
    esc2.append({"id": f"X{i+1:02d}", "nome": n, "pasta": pasta, "d": None, "orc": 0})
legis = [{"id": "L01", "nome": "Presidência da Câmara", "casa": "C"}, {"id": "L02", "nome": "1ª Vice-Presidência da Câmara", "casa": "C"}, {"id": "L03", "nome": "1ª Secretaria da Câmara", "casa": "C"},
         {"id": "L04", "nome": "Liderança do Governo na Câmara", "casa": "C"}, {"id": "L05", "nome": "Presidência da CCJ da Câmara", "casa": "C"}, {"id": "L06", "nome": "Presidência do Senado", "casa": "S"},
         {"id": "L07", "nome": "1ª Vice-Presidência do Senado", "casa": "S"}, {"id": "L08", "nome": "1ª Secretaria do Senado", "casa": "S"}, {"id": "L09", "nome": "Liderança do Governo no Senado", "casa": "S"},
         {"id": "L10", "nome": "Presidência da CCJ do Senado", "casa": "S"}, {"id": "L11", "nome": "Presidência da CAE do Senado", "casa": "S"}, {"id": "L12", "nome": "Liderança do Governo no Congresso", "casa": "CN"},
         {"id": "L13", "nome": "Relatoria-geral do Orçamento (CMO)", "casa": "CN"}, {"id": "L14", "nome": "Presidência da CMO", "casa": "CN"}]
# ---------------- cenários prontos
ids = [p["id"] for p in pastas]; TEC = "—"
c_l3 = {p["id"]: (p["p25"] or TEC) for p in pastas}
def com(base, **mud):
    d = dict(base); d.update({k.replace("_", ""): v for k, v in mud.items()}); return d
NUC = {"P1": "PT", "P2": "PT", "P3": "PT", "P4": TEC, "P5": TEC, "O25000": "PT", "O26000": "PT", "O36000": "PT", "O55000": "PT", "O40000": "PT", "O49000": "PT", "O65000": "PT", "O67000": "PT", "O81000": "PT", "O63000": "PT",
       "O52000": TEC, "O35000": TEC, "O30000": TEC, "O46000": TEC, "O42000": TEC, "O37000": TEC, "O83000": TEC, "O28000": "PSB", "O69000": "PSB", "O33000": "PDT", "O24000": "PCdoB", "O84000": "PSOL", "O44000": "REDE"}
c_not = com(NUC, O56000="MDB", O39000="MDB", O47000="MDB", O22000="PSD", O32000="PSD", O53000="UNIÃO", O54000="UNIÃO", O51000="PP", O41000="PP", O68000="REPUBLICANOS", O58000="REPUBLICANOS", O58="x")
c_not.pop("O58", None); c_not["O58000"] = "PODE"; c_not["O24000"] = "REPUBLICANOS"; c_not["O33000"] = "PDT"; c_not["O44000"] = "REDE"; c_not["O84000"] = "PSOL"
c_not["O49000"] = "PCdoB"
c_min = com(NUC, O56000="MDB", O39000="MDB", O47000="MDB", O22000="PSD", O32000="PSD", O58000="PSD", O68000="REPUBLICANOS", O51000="REPUBLICANOS", O54000="PODE", O53000="PT", O41000=TEC)
c_amp = com(NUC, O56000="MDB", O39000="MDB", O47000="MDB", O22000="PSD", O32000="PSD", O58000="PSD", O53000="UNIÃO", O54000="UNIÃO", O41000="UNIÃO", O51000="PP", O49000="PP", O68000="REPUBLICANOS", O24000="REPUBLICANOS",
            O42000="PODE", O69000="PSDB", O67000="AVANTE", O65000="SOLIDARIEDADE", O46000="PCdoB")
c_nuc = com(NUC, O56000="PT", O39000="PT", O47000=TEC, O22000=TEC, O32000="PT", O58000="PT", O53000="PT", O54000="PSB", O41000="PT", O51000="PCdoB", O68000="PSB")
for c in (c_not, c_min, c_amp, c_nuc):
    for i in ids: c.setdefault(i, TEC)
cenarios = [
 {"id": "lula3", "nome": "Continuidade de Lula 3", "desc": "Repete a distribuição de meados de 2025, o auge da coalizão do terceiro mandato. Integração e Comunicações entram na cota do União Brasil, como a imprensa as contava.", "aloc": c_l3},
 {"id": "noticiado", "nome": "Desenho noticiado (nov/2026)", "desc": "A imprensa noticiou apenas o número de pastas por partido: MDB 3; Republicanos, União, PP e PSD 2 cada; Podemos 1. A escolha das pastas é hipotética, feita aqui só para permitir o teste.", "aloc": c_not},
 {"id": "minima", "nome": "Coalizão mínima", "desc": "Esquerda e centro-esquerda mais MDB, PSD, Republicanos e Podemos: 271 cadeiras nominais na Câmara, o menor arranjo acima de 257 que não depende da federação União–PP.", "aloc": c_min},
 {"id": "ampla", "nome": "Coalizão ampla (PEC)", "desc": "Todo o centro dentro do governo: MDB, PSD, União, PP, Republicanos, Podemos, PSDB, Avante e Solidariedade, em busca de 308 votos na Câmara e 49 no Senado.", "aloc": c_amp},
 {"id": "nucleo", "nome": "Governo de minoria", "desc": "Só os partidos da coligação eleitoral ocupam pastas. Serve de piso: mostra quanto do apoio independe da partilha de ministérios.", "aloc": c_nuc}]
# ---------------- histórico
co = pd.read_csv(os.path.join(PR, "hist_coalizoes.csv")).round(1)
hs = pd.read_csv(os.path.join(PR, "hist_governismo_senado.csv"))
def hg_(h, minv): 
    h = h[h.votos >= minv]; return [[r.mandato, r.fam, round(r.gov_pct, 1), round(r.no_gab_pct), round(r.bancada_media, 1)] for r in h.itertuples()]
su = pd.read_csv(os.path.join(PR, "hist_sucesso_ano.csv")).round(1)
ga = pd.read_csv(os.path.join(PR, "hist_gabinete_partido_ano.csv"))
ef = json.load(open(os.path.join(PR, "hist_efeito_ministerio.json")))
oo = pd.read_csv(os.path.join(PR, "orcamento_orgao_ano.csv"), dtype={"orgao": str}); oo = oo[oo.executivo]
oo["sh"] = oo.discricionario / oo.groupby("ano").discricionario.transform("sum") * 100
TOP = ["36000", "26000", "39000", "56000", "52000", "53000", "55000", "24000", "22000", "25000"]
orc = {o: [[int(r.ano), round(r.sh, 2)] for r in oo[oo.orgao == o].itertuples()] for o in TOP}
bt = json.load(open(os.path.join(PR, "modelo_camara_backtest.json")))
mpt = pd.read_csv(os.path.join(PR, "modelo_camara_partidos.csv")); mst = pd.read_csv(os.path.join(PR, "modelo_senado_partidos.csv"))
hist = {"coalizoes": co.where(co.notna(), None).to_dict("records"), "gov_camara": hg_(hg, 300), "gov_senado": hg_(hs, 40),
        "sucesso": [[r.casa, int(r.ano), int(r.contestadas), r.vitorias_pct, r.apoio_medio_pct] for r in su.itertuples()],
        "gabinete": [[int(r.ano), r.partido, int(r.pastas)] for r in ga.itertuples()], "efeito": ef, "orc": orc,
        "lula3_camara": [[r.partido, int(r.n), round(r.gov_pct, 1), round(r.theta, 2), round(r.presenca * 100)] for r in mpt.sort_values("theta", ascending=False).itertuples()],
        "lula3_senado": [[r.partido, int(r.n), round(r.gov_pct, 1), round(r.theta, 2), round(r.presenca * 100)] for r in mst.sort_values("theta", ascending=False).itertuples()], "backtest": bt}
todos = sorted(set(c27.partido) | {s[2] for s in sen} | {s[8] for s in sen})
D = {"meta": {"gerado_em": datetime.datetime.now().strftime("%d/%m/%Y %H:%M"), "versao": "1.0", "orcamento_ref": "LOA 2026, dotação inicial (SIOP)", "periodo_modelo": "fev/2023 a nov/2026",
              "discricionario_total": float(pe.discricionario.sum())},
     "partidos": {p: pinfo(p) for p in todos}, "c0": c0, "camara": camara, "senado": senado, "pastas": pastas, "esc2": esc2, "legis": legis, "cenarios": cenarios, "hist": hist}
js = "window.__APL_COALIZOES__ = " + json.dumps(D, ensure_ascii=False, separators=(",", ":")) + ";\n"
open(os.path.join(SAI, "coalizoes_dados.js"), "w", encoding="utf-8").write(js)
print("coalizoes_dados.js:", round(len(js.encode()) / 1024), "KB | pastas:", len(pastas), "| 2º escalão:", len(esc2), "| assentos:", len(assentos), len(sen), "| com histórico (Câmara):", sum(a[5] for a in assentos),
      "| Senado histórico próprio/Câmara/partido:", [sum(1 for s in sen if s[6] == k) for k in (1, 2, 0)])
print("mapa Senado~Câmara: a=%.2f b=%.2f | c0:" % (a_, b_), c0)
print("Lula 3 (2025):", pd.Series(c_l3).value_counts().to_dict())
print("sem titular 2025:", [p["nome"] for p in pastas if not p["t25"]])
