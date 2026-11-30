#!/usr/bin/env python3
"""Panorama histórico 1995–2026: coalizões (derivadas da base de ministros), bancadas, governismo por partido,
coalescência, heterogeneidade ideológica, necessidade de coalizão e efeito de estar no ministério sobre o voto.
Saídas em dados/proc/: hist_partido_votacao_{camara,senado}.parquet, hist_governismo_{camara,senado}.csv,
hist_coalizoes.csv, hist_gabinete_partido_ano.csv, hist_sucesso_ano.csv, hist_efeito_ministerio.json"""
import os, json, numpy as np, pandas as pd
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PR = os.path.join(RAIZ, "dados", "proc"); REF = os.path.join(RAIZ, "dados", "ref")
FAM = {"PMDB": "MDB", "PFL": "DEM", "PPB": "PP", "PR": "PL", "PRB": "REPUBLICANOS", "PPS": "CIDADANIA", "PTN": "PODE", "PSDC": "DC", "PTdoB": "AVANTE", "PEN": "PATRIOTA", "PMR": "REPUBLICANOS",
       "PRONA": "PL", "PAN": "PTB"}
fam = lambda p: FAM.get(p, p)
MAND = [("FHC 1", "1995-01-01", "PSDB"), ("FHC 2", "1999-01-01", "PSDB"), ("Lula 1", "2003-01-01", "PT"), ("Lula 2", "2007-01-01", "PT"), ("Dilma 1", "2011-01-01", "PT"), ("Dilma 2", "2015-01-01", "PT"),
        ("Temer", "2016-05-12", "MDB"), ("Bolsonaro", "2019-01-01", "PSL"), ("Lula 3", "2023-01-01", "PT"), ("fim", "2027-01-01", "")]
def mandato(d):
    m = None
    for n, a, _ in MAND:
        if d >= a: m = n
    return m
PPRES = {n: p for n, a, p in MAND}
# ---------------- gabinetes
g = pd.read_csv(os.path.join(PR, "gabinetes.csv")).fillna("")
g["fam"] = g.partido.map(fam); g["fim2"] = g.fim.where(g.fim != "", "2026-12-31")
gp = g[g.tipo.isin(["ministério", "Presidência/status ministerial"])]
def gab_em(d):
    x = gp[(gp.inicio <= d) & (gp.fim2 > d)]
    return x
datas_mud = sorted(set(gp.inicio) | set(gp.fim2))
datas_mud = [d for d in datas_mud if "1995-01-01" <= d <= "2026-11-09"]
per = []; ant = None
for d in datas_mud:
    x = gab_em(d); s = frozenset(x.fam[x.fam != ""])
    if s != ant: per.append([d, s]); ant = s
# funde períodos com menos de 45 dias no seguinte, e corta nas trocas de mandato
cortes = [a for _, a, _ in MAND[:-1]]
per2 = []
for i, (d, s) in enumerate(per):
    fim = per[i + 1][0] if i + 1 < len(per) else "2026-11-09"
    dur = (pd.Timestamp(fim) - pd.Timestamp(d)).days
    if per2 and dur < 45 and mandato(d) == mandato(per2[-1][0]): continue
    per2.append([d, s])
for c in cortes:
    if not any(p[0] == c for p in per2):
        s = frozenset(gab_em(c).fam[gab_em(c).fam != ""]); per2.append([c, s])
per2 = sorted(per2, key=lambda p: p[0])
dedup = []
for d, s in per2:
    if dedup and dedup[-1][1] == s and mandato(d) == mandato(dedup[-1][0]): continue
    dedup.append([d, s])
per2 = dedup
# ---------------- votos: partido × votação
def carrega_camara():
    lv = pd.read_csv(os.path.join(PR, "legado_votacoes.csv")); lr = pd.read_parquet(os.path.join(PR, "legado_votos.parquet"))
    lv = lv[(lv.ano >= 1995) & (lv.ano <= 2018)]; lr = lr[lr.id_votacao.isin(set(lv.id))]
    lv["gov"] = lv.orient_gov.map({"Sim": "S", "Não": "N"}); lv["fonte_gov"] = np.where(lv.gov.notna(), "orientacao", None)
    bv = pd.read_csv(os.path.join(PR, "camara_votacoes.csv"), low_memory=False); br = pd.read_parquet(os.path.join(PR, "camara_votos.parquet"))
    bv = bv[bv.ano >= 2019]; br = br[br.id_votacao.isin(set(bv.id))]
    bv["gov"] = bv.orient_gov.map({"Sim": "S", "Não": "N"}); bv["fonte_gov"] = np.where(bv.gov.notna(), "orientacao", None)
    bv["data"] = bv.data.astype(str).str[:10]
    cols = ["id", "data", "gov", "fonte_gov", "n_S", "n_N", "minoria_pct"]
    v = pd.concat([lv[cols], bv[cols]], ignore_index=True); r = pd.concat([lr[["id_votacao", "dep_id", "partido", "v"]], br[["id_votacao", "dep_id", "partido", "v"]]], ignore_index=True)
    return v, r
def carrega_senado():
    v = pd.read_csv(os.path.join(PR, "senado_votacoes.csv")); r = pd.read_parquet(os.path.join(PR, "senado_votos.parquet"))
    v = v[v.nominal_aberta & (v.data >= "1995-01-01")].copy(); v["gov"] = v.gov.where(v.gov.isin(["S", "N"]))
    r = r[r.id_votacao.isin(set(v.id))].rename(columns={"sen_id": "dep_id"})
    return v[["id", "data", "gov", "fonte_gov", "n_S", "n_N", "minoria_pct"]], r[["id_votacao", "dep_id", "partido", "v"]]
def painel(v, r, casa):
    v = v.copy(); v["data"] = v.data.astype(str).str[:10]; v["mandato"] = v.data.map(mandato)
    r = r.copy(); r["fam"] = r.partido.map(fam)
    # posição do governo pela maioria do partido do presidente quando não há orientação (FHC 1 na Câmara)
    sem = v[v.gov.isna()]
    if len(sem):
        x = r[r.id_votacao.isin(set(sem.id)) & r.v.isin(["S", "N"])].merge(sem[["id", "mandato"]], left_on="id_votacao", right_on="id")
        x = x[x.fam == x.mandato.map(PPRES)]
        m = x.groupby(["id_votacao", "v"]).size().unstack(fill_value=0)
        for c in "SN":
            if c not in m: m[c] = 0
        maj = pd.Series(np.where(m.S > 2 * m.N, "S", np.where(m.N > 2 * m.S, "N", None)), index=m.index)   # exige maioria de 2 para 1
        falt = v.gov.isna(); v.loc[falt, "gov"] = v.loc[falt, "id"].map(maj); v.loc[falt & v.gov.notna(), "fonte_gov"] = "partido_pres"
    v = v[v.gov.notna()].copy(); v["contestada"] = v.minoria_pct >= 10
    r = r[r.id_votacao.isin(set(v.id))].merge(v[["id", "gov", "data", "mandato", "contestada"]], left_on="id_votacao", right_on="id")
    r["vot"] = r.v.isin(["S", "N", "A", "O"]); r["y"] = (r.v == r.gov) & r.vot
    a = r.groupby(["id_votacao", "data", "mandato", "contestada", "fam"]).agg(n_lista=("dep_id", "count"), n_vot=("vot", "sum"), n_gov=("y", "sum")).reset_index()
    a["casa"] = casa
    return v, a
vc, rc = carrega_camara(); vs, rs = carrega_senado()
vC, aC = painel(vc, rc, "camara"); vS, aS = painel(vs, rs, "senado")
# está no ministério na data da votação?
cab_cache = {}
def no_gab(d):
    if d not in cab_cache: cab_cache[d] = set(gab_em(d).fam) - {""}
    return cab_cache[d]
for a in (aC, aS):
    a["no_gab"] = [f in no_gab(d) for f, d in zip(a.fam, a.data)]
    a["pres"] = [f == PPRES[m] or (m == "Bolsonaro" and f in ("PSL", "PL")) for f, m in zip(a.fam, a.mandato)]
aC.to_parquet(os.path.join(PR, "hist_partido_votacao_camara.parquet"), index=False); aS.to_parquet(os.path.join(PR, "hist_partido_votacao_senado.parquet"), index=False)
ORD = [m[0] for m in MAND[:-1]]
def resumo(a, casa):
    x = a[a.contestada]
    t = x.groupby(["mandato", "fam"]).apply(lambda g_: pd.Series({"votos": g_.n_vot.sum(), "gov_pct": g_.n_gov.sum() / max(g_.n_vot.sum(), 1) * 100, "no_gab_pct": np.average(g_.no_gab, weights=np.maximum(g_.n_vot, 1)) * 100,
                                                                 "bancada_media": g_.n_lista.mean(), "votacoes": g_.id_votacao.nunique()})).reset_index()
    t["casa"] = casa; t["ord"] = t.mandato.map(ORD.index); return t.sort_values(["ord", "votos"], ascending=[True, False]).drop(columns="ord")
hC = resumo(aC, "camara"); hS = resumo(aS, "senado")
hC.to_csv(os.path.join(PR, "hist_governismo_camara.csv"), index=False); hS.to_csv(os.path.join(PR, "hist_governismo_senado.csv"), index=False)
# sucesso do governo e apoio médio por ano
def suc(v, a, casa):
    v = v.copy(); v["ano"] = v.data.str[:4].astype(int); c = v[v.contestada]
    c["venceu"] = np.where(c.gov == "S", c.n_S > c.n_N, c.n_N > c.n_S)
    x = a[a.contestada].copy(); x["ano"] = x.data.str[:4].astype(int)
    ap = x.groupby("ano").apply(lambda g_: g_.n_gov.sum() / g_.n_vot.sum() * 100)
    t = c.groupby("ano").agg(contestadas=("id", "count"), vitorias_pct=("venceu", lambda s: s.mean() * 100)).join(ap.rename("apoio_medio_pct")).reset_index(); t["casa"] = casa
    t["todas_com_posicao"] = t.ano.map(v.groupby("ano").size()); return t
pd.concat([suc(vC, aC, "camara"), suc(vS, aS, "senado")]).to_csv(os.path.join(PR, "hist_sucesso_ano.csv"), index=False)
# ---------------- bancadas por data (média das listas por votação no entorno) e coalizões
ideo = pd.read_csv(os.path.join(REF, "ideologia_brc2023.csv")).set_index("partido").ideologia.to_dict()
ideo.update({"CIDADANIA": ideo["PPS"], "REPUBLICANOS": ideo["PRB"], "PL": ideo["PR"], "UNIÃO": 8.27, "PRD": 8.06})
def bancadas(a, d0, d1, total):
    x = a[(a.data >= d0) & (a.data < d1)]
    if x.empty: return {}
    if total == 513 and x.n_lista.sum() < 400 * x.id_votacao.nunique(): pass
    b = x.groupby("fam").n_lista.sum(); b = b / b.sum() * total
    return b.to_dict()
linhas = []
for i, (d, s) in enumerate(per2):
    fim = per2[i + 1][0] if i + 1 < len(per2) else "2026-11-09"
    x = gab_em(d if i else "1995-01-02"); m = mandato(d)
    # composição no meio do período
    meio = (pd.Timestamp(d) + (pd.Timestamp(fim) - pd.Timestamp(d)) / 2).strftime("%Y-%m-%d"); x = gab_em(meio)
    cont = x.fam.value_counts(); n = len(x); semp = cont.get("", 0)
    bc = bancadas(aC, d, fim, 513); bs = bancadas(aS, d, fim, 81)
    partidos = sorted(set(x.fam) - {""})
    def coalesc(b):
        tot = sum(b.get(p, 0) for p in partidos)
        if not tot or not n: return np.nan
        return (1 - 0.5 * (sum(abs(cont.get(p, 0) / n - b.get(p, 0) / tot) for p in partidos) + semp / n)) * 100
    def enp(b):
        t = sum(b.values()); return 1 / sum((v / t) ** 2 for v in b.values()) if t else np.nan
    ids = [ideo[p] for p in partidos if p in ideo]
    pp = PPRES[m] if m != "Bolsonaro" else ("PSL" if d < "2019-11-19" else "PL")
    linhas.append({"inicio": d, "fim": fim, "dias": (pd.Timestamp(fim) - pd.Timestamp(d)).days, "mandato": m, "partidos": " ".join(partidos), "n_partidos": len(partidos), "n_pastas": n,
                   "sem_partido_pct": semp / n * 100 if n else np.nan, "pastas_partido_pres_pct": cont.get(pp, 0) / n * 100 if n else np.nan,
                   "cadeiras_camara": sum(bc.get(p, 0) for p in partidos), "cadeiras_camara_pct": sum(bc.get(p, 0) for p in partidos) / 513 * 100 if bc else np.nan,
                   "cadeiras_senado": sum(bs.get(p, 0) for p in partidos), "cadeiras_senado_pct": sum(bs.get(p, 0) for p in partidos) / 81 * 100 if bs else np.nan,
                   "coalescencia_camara": coalesc(bc), "nep_camara": enp(bc), "nep_senado": enp(bs),
                   "necessidade_coalizao": enp(bc) * (100 - bc.get(pp, 0) / 513 * 100) / 10 if bc else np.nan,
                   "ideologia_cv": (np.std(ids) / np.mean(ids) * 100) if len(ids) > 1 else 0, "ideologia_min": min(ids) if ids else np.nan, "ideologia_max": max(ids) if ids else np.nan,
                   "partido_pres_camara_pct": bc.get(pp, 0) / 513 * 100 if bc else np.nan})
co = pd.DataFrame(linhas); co.to_csv(os.path.join(PR, "hist_coalizoes.csv"), index=False)
# pastas por partido e ano (1º de julho)
L = []
for ano in range(1995, 2027):
    x = gab_em(f"{ano}-07-01"); c = x.fam.replace("", "sem partido").value_counts()
    for p, k in c.items(): L.append({"ano": ano, "partido": p, "pastas": k, "pct": k / len(x) * 100})
pd.DataFrame(L).to_csv(os.path.join(PR, "hist_gabinete_partido_ano.csv"), index=False)
# ---------------- efeito de estar no ministério (painel partido × votação, efeitos fixos de partido×mandato e de votação)
def efeito(a, rot, filtro=None):
    x = a[a.contestada & (a.n_vot >= 3) & ~a.pres].copy()
    if filtro is not None: x = x[filtro(x)]
    x["g"] = x.n_gov / x.n_vot; x["pm"] = x.fam + "|" + x.mandato; x["w"] = x.n_vot
    var = x.groupby("pm").no_gab.transform(lambda s: s.nunique())
    def dm(col):
        z = x[col].astype(float).values.copy(); w = x.w.values
        for _ in range(60):
            for k in ("pm", "id_votacao"):
                gr = x[k].values; s = pd.Series(z * w).groupby(gr).sum() / pd.Series(w).groupby(gr).sum(); z = z - s.reindex(gr).values
        return z
    yy, xx = dm("g"), dm("no_gab"); w = x.w.values
    beta = (w * xx * yy).sum() / (w * xx * xx).sum(); e = yy - beta * xx
    cl = pd.DataFrame({"c": x.pm.values, "s": w * xx * e}).groupby("c").s.sum()
    se = np.sqrt((cl ** 2).sum()) / (w * xx * xx).sum() * np.sqrt(len(cl) / (len(cl) - 1))
    return {"amostra": rot, "beta_pp": beta * 100, "ep_pp": se * 100, "ic95": [(beta - 1.96 * se) * 100, (beta + 1.96 * se) * 100], "n_partido_votacao": int(len(x)), "n_partido_mandato": int(x.pm.nunique()),
            "partido_mandato_com_mudanca": int((x.groupby("pm").no_gab.nunique() > 1).sum()),
            "media_no_ministerio": float(np.average(x.g[x.no_gab], weights=x.w[x.no_gab]) * 100), "media_fora": float(np.average(x.g[~x.no_gab], weights=x.w[~x.no_gab]) * 100)}
res = [efeito(aC, "Câmara, 1995–2026"), efeito(aC, "Câmara, 1995–2014", lambda x: x.data < "2015-01-01"), efeito(aC, "Câmara, 2015–2026", lambda x: x.data >= "2015-01-01"),
       efeito(aC, "Câmara, Lula 3", lambda x: x.mandato == "Lula 3"), efeito(aS, "Senado, 1995–2026"), efeito(aS, "Senado, 2015–2026", lambda x: x.data >= "2015-01-01")]
json.dump(res, open(os.path.join(PR, "hist_efeito_ministerio.json"), "w"), ensure_ascii=False, indent=1)
print("períodos de coalizão:", len(co)); print(co[["inicio", "mandato", "n_partidos", "n_pastas", "cadeiras_camara_pct", "cadeiras_senado_pct", "coalescencia_camara", "necessidade_coalizao"]].round(1).to_string(index=False))
for r_ in res: print(r_["amostra"], "| efeito:", round(r_["beta_pp"], 1), "p.p. ±", round(r_["ep_pp"], 1), "| no min.:", round(r_["media_no_ministerio"], 1), "fora:", round(r_["media_fora"], 1), "| mudanças:", r_["partido_mandato_com_mudanca"])
print("fonte da posição do governo (Câmara):", vC.fonte_gov.value_counts().to_dict())
