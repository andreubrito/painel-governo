#!/usr/bin/env python3
"""Modelo de apoio ao governo no Senado, Lula 3 (fev/2023–nov/2026). Mesma estrutura do modelo da Câmara.
Posição do governo: orientação registrada da liderança do Governo; na falta, voto do Líder do Governo; na falta, maioria do PT.
Saídas: dados/proc/modelo_senado_senadores.csv, modelo_senado_votacoes.csv, modelo_senado_partidos.csv"""
import os, json, numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PR = os.path.join(RAIZ, "dados", "proc")
vot = pd.read_csv(os.path.join(PR, "senado_votacoes.csv"), parse_dates=["data"])
vv = pd.read_parquet(os.path.join(PR, "senado_votos.parquet"))
vot = vot[(vot.data >= "2023-02-01") & vot.nominal_aberta].copy()
base = vot[vot.gov.isin(["S", "N"]) & (vot.minoria_pct >= 10)].copy()
print("nominais abertas 2023–2026:", len(vot), "| com posição do governo:", vot.gov.isin(["S", "N"]).sum(), "| contestadas:", len(base), "| fonte:", base.fonte_gov.value_counts().to_dict())
b = vv[vv.id_votacao.isin(set(base.id))].merge(base[["id", "data", "gov"]], left_on="id_votacao", right_on="id").drop(columns="id")
tod = b.copy()
b = b[b.v.isin(["S", "N", "A", "O"])].copy(); b["y"] = (b.v == b.gov).astype(float)
sens = tod.sen_id.unique(); ult = tod.sort_values("data").groupby("sen_id").agg(partido=("partido", "last"), uf=("uf", "last"), nome=("nome", "last"))
di = {s: i for i, s in enumerate(sens)}; vi = {v: j for j, v in enumerate(base.id)}
I = b.sen_id.map(di).values; J = b.id_votacao.map(vi).values; Y = b.y.values
pcod, plabs = pd.factorize(ult.loc[sens, "partido"]); nD, nV, nP = len(sens), len(vi), len(plabs); LAM = 0.5
def perda(x):
    th, d, mu = x[:nD], x[nD:nD + nV], x[nD + nV:]
    p = expit(th[I] - d[J]); r = th - mu[pcod]; g = p - Y
    f = -(Y * np.log(p + 1e-12) + (1 - Y) * np.log(1 - p + 1e-12)).sum() + 0.5 * LAM * (r ** 2).sum() + 0.01 * (mu ** 2).sum() + 0.01 * (d ** 2).sum()
    return f, np.concatenate([np.bincount(I, g, nD) + LAM * r, -np.bincount(J, g, nV) + 0.02 * d, -LAM * np.bincount(pcod, r, nP) + 0.02 * mu])
res = minimize(perda, np.zeros(nD + nV + nP), jac=True, method="L-BFGS-B", options={"maxiter": 3000, "maxfun": 6000})
th, d = res.x[:nD], res.x[nD:nD + nV]
ph = expit(th[I] - d[J]); print("obs:", len(Y), "| senadores:", nD, "| acerto:", round(((ph > .5) == (Y > .5)).mean() * 100, 1), "% | Brier:", round(((ph - Y) ** 2).mean(), 4), "| taxa-base:", round(Y.mean() * 100, 1), "%")
s = ult.loc[sens].copy(); s["theta"] = th
s["n_votos"] = b.groupby("sen_id").size().reindex(sens).fillna(0).values; s["gov_pct"] = (b.groupby("sen_id").y.mean() * 100).reindex(sens).values
s["n_listado"] = tod.groupby("sen_id").size().reindex(sens).values
pm = s.groupby("partido").apply(lambda g: g.n_votos.sum() / max(g.n_listado.sum(), 1))
s["presenca"] = (s.n_votos + 10 * s.partido.map(pm)) / (s.n_listado + 10)
s.index.name = "sen_id"; s.reset_index().to_csv(os.path.join(PR, "modelo_senado_senadores.csv"), index=False)
base["d"] = base.id.map(lambda v: d[vi[v]]); gs = b.groupby("id_votacao").y.agg(["sum", "count"])
base["com_gov"] = base.id.map(gs["sum"]); base["votantes"] = base.id.map(gs["count"]); base["gov_venceu"] = np.where(base.gov == "S", base.n_S > base.n_N, base.n_N > base.n_S)
base.to_csv(os.path.join(PR, "modelo_senado_votacoes.csv"), index=False)
pt = s.groupby("partido").agg(n=("theta", "size"), theta=("theta", "mean"), theta_dp=("theta", "std"), gov_pct=("gov_pct", "mean"), presenca=("presenca", "mean")).reset_index()
pt.to_csv(os.path.join(PR, "modelo_senado_partidos.csv"), index=False)
print(pt.sort_values("theta", ascending=False).round(2).to_string(index=False))
print("d_v quartis:", np.round(np.percentile(d, [10, 25, 50, 75, 90]), 2), "| governo venceu em", round(base.gov_venceu.mean() * 100, 1), "%")
