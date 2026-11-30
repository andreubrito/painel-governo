#!/usr/bin/env python3
"""Consolida as votações nominais do Plenário do Senado (API /dadosabertos/votacao), 1991+.
Posição do governo, em ordem de preferência: (1) orientação registrada da liderança do Governo;
(2) voto do Líder do Governo no Senado; (3) maioria do partido do presidente da República.
Saídas: dados/proc/senado_votacoes.csv, senado_votos.parquet"""
import os, glob, json, re, unicodedata, pandas as pd, numpy as np
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BR = os.path.join(RAIZ, "dados", "bruto", "senado"); PR = os.path.join(RAIZ, "dados", "proc")
def semac(s): return "".join(c for c in unicodedata.normalize("NFD", s if isinstance(s, str) else "") if unicodedata.category(c) != "Mn").upper().strip()
V, R = [], []
for f in sorted(glob.glob(os.path.join(BR, "votacao_*.json"))):
    try: d = json.load(open(f, encoding="utf-8"))
    except Exception: continue
    for v in d:
        vid = v["codigoSessaoVotacao"]
        V.append({"id": vid, "data": v["dataSessao"], "seq": v.get("sequencialVotacao"), "secreta": v.get("votacaoSecreta"), "resultado": v.get("resultadoVotacao"),
                  "tipo_prop": v.get("sigla"), "num_prop": v.get("numero"), "ano_prop": v.get("ano"), "identificacao": v.get("identificacao"),
                  "descricao": (v.get("descricaoVotacao") or "").strip(), "ementa": (v.get("ementa") or "").strip()[:400]})
        for x in v.get("votos") or []:
            R.append((vid, x.get("codigoParlamentar"), x.get("nomeParlamentar"), x.get("siglaPartidoParlamentar"), x.get("siglaUFParlamentar"), x.get("siglaVotoParlamentar")))
vot = pd.DataFrame(V).drop_duplicates("id"); vot["data"] = pd.to_datetime(vot.data)
vv = pd.DataFrame(R, columns=["id_votacao", "sen_id", "nome", "partido_raw", "uf", "voto_raw"]).drop_duplicates(["id_votacao", "sen_id"])
def cod(v):
    s = semac(v)
    if s == "SIM": return "S"
    if s in ("NAO",): return "N"
    if s.startswith("ABSTEN"): return "A"
    if s.startswith("P-OD") or "OBSTRU" in s: return "O"
    if s.startswith("PRESIDENTE"): return "P"
    if s == "VOTOU": return "X"                     # voto secreto
    if s in ("P-NRV", "P-NRV "): return "R"         # presente, não registrou voto
    return "F"                                       # ausente/licença/missão/atividade parlamentar
vv["v"] = vv.voto_raw.map(cod)
def normp(p):
    q = semac(p).replace(" ", "")
    return {"PCDOB": "PCdoB", "PODEMOS": "PODE", "REPUBLICA": "REPUBLICANOS", "PROGRES": "PP", "PROGRESSISTAS": "PP", "UNIAO": "UNIÃO", "S/PARTIDO": "S/PART", "-": "S/PART", "": "S/PART",
            "SEMPARTIDO": "S/PART", "SD": "SOLIDARIEDADE", "SOLIDARIED": "SOLIDARIEDADE", "MISSAO": "MISSÃO", "PATRI": "PATRIOTA"}.get(q, q)
vv["partido"] = vv.partido_raw.map(normp)
cont = vv.pivot_table(index="id_votacao", columns="v", values="sen_id", aggfunc="count", fill_value=0)
for c in "SNAOPXRF":
    if c not in cont: cont[c] = 0
vot = vot.merge(cont[list("SNAOPXRF")].add_prefix("n_"), left_on="id", right_index=True, how="inner")
vot["nominal_aberta"] = (vot.secreta != "S") & ((vot.n_S + vot.n_N) >= 20)
sn = vot.n_S + vot.n_N
vot["minoria_pct"] = np.where(sn > 0, np.minimum(vot.n_S, vot.n_N) / sn * 100, np.nan)
# (1) orientação registrada do Governo
og = {}
for f in sorted(glob.glob(os.path.join(BR, "orient_*.json"))):
    try: d = json.load(open(f, encoding="utf-8"))
    except Exception: continue
    for v in d.get("votacoes", []):
        for o in v.get("orientacoesLideranca") or []:
            if semac(o.get("partido")) in ("GOVERNO", "GOV", "GOV."):
                og[(v.get("sequencialVotacao"), (v.get("dataInicioVotacao") or "")[:10])] = semac(o.get("voto"))
def o1(r):
    x = og.get((r.seq, r.data.strftime("%Y-%m-%d")))
    return {"SIM": "S", "NAO": "N", "LIVRE": "L", "OBSTRUCAO": "O"}.get(x)
vot["gov_orient"] = [o1(r) for r in vot.itertuples()]
# (2) voto do Líder do Governo
L = json.load(open(os.path.join(BR, "liderancas_hist.json"), encoding="utf-8")) + json.load(open(os.path.join(BR, "liderancas_vig.json"), encoding="utf-8"))
lid = [(pd.Timestamp(x["dataDesignacao"]), pd.Timestamp(x["dataTermino"]) if x.get("dataTermino") else pd.Timestamp("2100-01-01"), x["codigoParlamentar"], x["nomeParlamentar"])
       for x in L if "Governo" in (x.get("descricaoTipoUnidadeLideranca") or "") and x.get("siglaTipoLideranca") == "L" and x.get("dataDesignacao")]
pd.DataFrame(lid, columns=["inicio", "fim", "sen_id", "nome"]).sort_values("inicio").to_csv(os.path.join(PR, "senado_lideres_governo.csv"), index=False)
def lider(dt):
    for a, b, c, n in lid:
        if a <= dt <= b: return c
    return None
vot["lider_id"] = vot.data.map(lider)
voto_de = vv.set_index(["id_votacao", "sen_id"]).v
def o2(r):
    if r.lider_id is None or pd.isna(r.lider_id): return None
    x = voto_de.get((r.id, int(r.lider_id)))
    return x if x in ("S", "N") else None
vot["gov_lider"] = [o2(r) for r in vot.itertuples()]
# (3) maioria do partido do presidente
PRES = [("1990-03-15", "PRN"), ("1992-10-02", "PMDB"), ("1995-01-01", "PSDB"), ("2003-01-01", "PT"), ("2016-05-12", "PMDB"), ("2019-01-01", "PSL"), ("2019-11-19", None), ("2021-11-30", "PL"), ("2023-01-01", "PT")]
def ppres(dt):
    p = None
    for d0, s in PRES:
        if dt >= pd.Timestamp(d0): p = s
    return p
vot["partido_pres"] = vot.data.map(ppres)
vv = vv.merge(vot[["id", "partido_pres"]], left_on="id_votacao", right_on="id", how="inner").drop(columns="id")
vv["do_pres"] = (vv.partido == vv.partido_pres) | ((vv.partido_pres == "PMDB") & (vv.partido == "MDB"))
m = vv[vv.do_pres & vv.v.isin(["S", "N"])].groupby(["id_votacao", "v"]).size().unstack(fill_value=0)
for c in "SN":
    if c not in m: m[c] = 0
maj = pd.Series(np.where(m.S > m.N, "S", np.where(m.N > m.S, "N", None)), index=m.index)
vot["gov_partido"] = vot.id.map(maj)
vot["gov"] = vot.gov_orient.where(vot.gov_orient.isin(["S", "N"]))
vot["fonte_gov"] = np.where(vot.gov.notna(), "orientacao", None)
m2 = vot.gov.isna() & vot.gov_orient.isna() & vot.gov_lider.notna()
vot.loc[m2, "gov"] = vot.loc[m2, "gov_lider"]; vot.loc[m2, "fonte_gov"] = "lider"
m3 = vot.gov.isna() & vot.gov_orient.isna() & vot.gov_partido.notna()
vot.loc[m3, "gov"] = vot.loc[m3, "gov_partido"]; vot.loc[m3, "fonte_gov"] = "partido_pres"
vot.loc[vot.gov_orient == "L", "fonte_gov"] = "liberado"
vot["ano"] = vot.data.dt.year
vot = vot.sort_values(["data", "id"]).reset_index(drop=True)
vot.to_csv(os.path.join(PR, "senado_votacoes.csv"), index=False)
vv[["id_votacao", "sen_id", "nome", "partido", "uf", "v"]].to_parquet(os.path.join(PR, "senado_votos.parquet"), index=False)
ab = vot[vot.nominal_aberta]
print("votações:", len(vot), "| nominais abertas:", len(ab), "| com posição do governo:", ab.gov.notna().sum(), "| contestadas (≥10%) com posição:", ((ab.minoria_pct >= 10) & ab.gov.notna()).sum())
print("fonte:", ab.fonte_gov.value_counts(dropna=False).to_dict())
r = ab.groupby(ab.ano // 4 * 4).agg(n=("id", "count"), gov=("gov", lambda s: s.notna().sum()), contest=("minoria_pct", lambda s: (s >= 10).sum()))
print(r.T.to_string())
both = ab[ab.gov_orient.isin(["S", "N"]) & ab.gov_lider.notna()]; print("concordância orientação × líder:", round((both.gov_orient == both.gov_lider).mean() * 100, 1), "% em", len(both))
both = ab[ab.gov_orient.isin(["S", "N"]) & ab.gov_partido.notna()]; print("concordância orientação × partido do presidente:", round((both.gov_orient == both.gov_partido).mean() * 100, 1), "% em", len(both))
both = ab[ab.gov_lider.notna() & ab.gov_partido.notna()]; print("concordância líder × partido do presidente:", round((both.gov_lider == both.gov_partido).mean() * 100, 1), "% em", len(both))
print("rótulos de voto:", vv.voto_raw.value_counts().head(16).to_dict())
