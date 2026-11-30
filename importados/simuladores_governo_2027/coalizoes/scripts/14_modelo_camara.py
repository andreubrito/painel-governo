#!/usr/bin/env python3
"""Modelo de apoio ao governo na Câmara, Lula 3 (fev/2023–nov/2026).
Unidade: deputado × votação nominal de Plenário com orientação do Governo (Sim/Não) e contestada (minoria ≥ 10%).
  P(vota com o governo | presente) = logística(theta_i − d_v)      [modelo de Rasch com encolhimento para a média do partido]
  P(presente) = taxa individual de comparecimento nas votações contestadas (encolhida para a média do partido)
Saídas: dados/proc/modelo_camara_deputados.csv, modelo_camara_votacoes.csv, modelo_camara_partidos.csv, modelo_camara_backtest.json"""
import os, json, numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PR = os.path.join(RAIZ, "dados", "proc")
INI, FIM = "2023-02-01", "2026-12-31"
vot = pd.read_csv(os.path.join(PR, "camara_votacoes.csv"), parse_dates=["data"], low_memory=False)
vv = pd.read_parquet(os.path.join(PR, "camara_votos.parquet"))
vot = vot[(vot.data >= INI) & (vot.data <= FIM)].copy()
vv = vv[vv.id_votacao.isin(set(vot.id))].copy()
vv = vv.merge(vot[["id", "data", "orient_gov"]], left_on="id_votacao", right_on="id").drop(columns="id")
# --- elenco em exercício por votação: quem votou em algum momento na janela de ±14 dias
dias = vv.groupby("dep_id").data.apply(lambda s: np.sort(s.unique())).to_dict()
def ativo(dep, dt):
    a = dias[dep]; i = np.searchsorted(a, dt - np.timedelta64(14, "D")); return i < len(a) and a[i] <= dt + np.timedelta64(14, "D")
base = vot[vot.orient_gov.isin(["Sim", "Não"]) & (vot.minoria_pct >= 10)].copy()
print("votações 2023–2026:", len(vot), "| com orientação Sim/Não:", vot.orient_gov.isin(["Sim", "Não"]).sum(), "| contestadas com orientação:", len(base))
b = vv[vv.id_votacao.isin(set(base.id))].copy()
alvo = b.orient_gov.map({"Sim": "S", "Não": "N"})
b["y"] = np.where(b.v == "P", np.nan, (b.v == alvo).astype(float))     # Art. 17 (presidente) fora; abstenção/obstrução = não acompanhou
b = b[b.y.notna()]
# ausências
deps = b.dep_id.unique(); pres = {}
datas = base.set_index("id").data
part_ult = b.sort_values("data").groupby("dep_id").agg(partido=("partido", "last"), uf=("uf", "last"), nome=("nome", "last"))
votou = b.groupby("id_votacao").dep_id.apply(set).to_dict()
n_at = dict.fromkeys(deps, 0); n_vt = dict.fromkeys(deps, 0)
for vid, dt in datas.items():
    dt64 = np.datetime64(dt); S = votou.get(vid, set())
    for d_ in deps:
        if d_ in S: n_at[d_] += 1; n_vt[d_] += 1
        elif ativo(d_, dt64): n_at[d_] += 1
# --- Rasch com encolhimento
di = {d_: i for i, d_ in enumerate(deps)}; vi = {v: j for j, v in enumerate(base.id)}
I = b.dep_id.map(di).values; J = b.id_votacao.map(vi).values; Y = b.y.values
pcod, plabs = pd.factorize(part_ult.loc[deps, "partido"]); nD, nV, nP = len(deps), len(vi), len(plabs)
LAM = 0.5       # precisão do encolhimento de theta para a média do partido (≈ desvio de 1,0 logit)
def perda(x, I=I, J=J, Y=Y):
    th, d, mu = x[:nD], x[nD:nD + nV], x[nD + nV:]
    eta = th[I] - d[J]; p = expit(eta)
    ll = -(Y * np.log(p + 1e-12) + (1 - Y) * np.log(1 - p + 1e-12)).sum()
    r = th - mu[pcod]
    pen = 0.5 * LAM * (r ** 2).sum() + 0.5 * 0.02 * (mu ** 2).sum() + 0.5 * 0.02 * (d ** 2).sum()
    g = p - Y
    gth = np.bincount(I, g, nD) + LAM * r; gd = -np.bincount(J, g, nV) + 0.02 * d; gmu = -LAM * np.bincount(pcod, r, nP) + 0.02 * mu
    return ll + pen, np.concatenate([gth, gd, gmu])
x0 = np.zeros(nD + nV + nP)
res = minimize(perda, x0, jac=True, method="L-BFGS-B", options={"maxiter": 3000, "maxfun": 6000})
th, d, mu = res.x[:nD], res.x[nD:nD + nV], res.x[nD + nV:]
print("ajuste:", res.message if isinstance(res.message, str) else res.message.decode(), "| obs:", len(Y), "| deputados:", nD, "| votações:", nV)
p_hat = expit(th[I] - d[J]); print("acerto (classificação a 0,5):", round(((p_hat > .5) == (Y > .5)).mean() * 100, 1), "% | Brier:", round(((p_hat - Y) ** 2).mean(), 4), "| taxa-base:", round(Y.mean() * 100, 1), "%")
dep = part_ult.loc[deps].copy(); dep["theta"] = th
dep["n_votos"] = pd.Series(b.groupby("dep_id").size()).reindex(deps).values
dep["gov_pct"] = pd.Series(b.groupby("dep_id").y.mean() * 100).reindex(deps).values
dep["n_ativas"] = [n_at[d_] for d_ in deps]; dep["n_presente"] = [n_vt[d_] for d_ in deps]
pm = dep.groupby("partido").apply(lambda g: g.n_presente.sum() / max(g.n_ativas.sum(), 1))
K = 20
dep["presenca"] = (dep.n_presente + K * dep.partido.map(pm)) / (dep.n_ativas + K)
dep.index.name = "dep_id"; dep.reset_index().to_csv(os.path.join(PR, "modelo_camara_deputados.csv"), index=False)
base["d"] = base.id.map(lambda v: d[vi[v]])
gs = b.groupby("id_votacao").y.agg(["sum", "count"])
base["com_gov"] = base.id.map(gs["sum"]); base["votantes"] = base.id.map(gs["count"])
base["gov_venceu"] = np.where(base.orient_gov == "Sim", base.n_S > base.n_N, base.n_N > base.n_S)
# proposição principal de cada votação (proposições afetadas), para rotular as votações de referência
import glob
pp = pd.concat([pd.read_csv(f, sep=";", dtype=str, encoding="utf-8-sig") for f in sorted(glob.glob(os.path.join(RAIZ, "dados", "bruto", "camara", "votacoesProposicoes-202[3-6].csv")))])
pp = pp[pp.idVotacao.isin(set(base.id))]; pp["pri"] = pp.proposicao_siglaTipo.map({"PEC": 0, "PLP": 1, "MPV": 2, "PL": 3, "PDL": 4, "PLN": 5, "PRC": 6}).fillna(9)
p1 = pp.sort_values("pri").drop_duplicates("idVotacao").set_index("idVotacao")
base["prop"] = base.id.map(p1.proposicao_titulo); base["ptipo"] = base.id.map(p1.proposicao_siglaTipo); base["pementa"] = base.id.map(p1.proposicao_ementa)
base.to_csv(os.path.join(PR, "modelo_camara_votacoes.csv"), index=False)
pt = dep.groupby("partido").agg(n=("theta", "size"), theta=("theta", "mean"), theta_dp=("theta", "std"), gov_pct=("gov_pct", "mean"), presenca=("presenca", "mean")).reset_index()
pt.to_csv(os.path.join(PR, "modelo_camara_partidos.csv"), index=False)
print(pt.sort_values("theta", ascending=False).round(2).to_string(index=False))
print("dificuldade d_v: quartis", np.round(np.percentile(d, [10, 25, 50, 75, 90]), 2), "| governo venceu em", round(base.gov_venceu.mean() * 100, 1), "% das contestadas")
# --- backtest fora da amostra: treina até 2024, prevê 2025–2026 (theta dos deputados fixos; d_v da votação estimado só pelo placar? não: usa-se d_v ajustado
#     com metade dos deputados e prevê-se a outra metade) -> valida a estrutura theta_i − d_v
rng = np.random.default_rng(7); meio = rng.random(nD) < 0.5
tr = (b.data.values < np.datetime64("2025-01-01"))
r1 = minimize(lambda x: perda(x, I[tr], J[tr], Y[tr]), x0, jac=True, method="L-BFGS-B", options={"maxiter": 3000, "maxfun": 6000})
th1, mu1 = r1.x[:nD], r1.x[nD + nV:]
te = ~tr; It, Jt, Yt = I[te], J[te], Y[te]
visto = np.bincount(I[tr], minlength=nD) >= 20
# para cada votação de teste: estima d_v com os deputados da metade A e prevê o total de votos com o governo na metade B
linhas = []
for j in np.unique(Jt):
    m = Jt == j; ii, yy = It[m], Yt[m]; ok = visto[ii]
    A = ok & meio[ii]; B = ok & ~meio[ii]
    if A.sum() < 60 or B.sum() < 60: continue
    f = lambda dd: ((expit(th1[ii[A]] - dd).sum() - yy[A].sum()) ** 2)
    grid = np.linspace(-8, 8, 321); dj = grid[np.argmin([f(g_) for g_ in grid])]
    linhas.append((j, yy[B].sum(), expit(th1[ii[B]] - dj).sum(), B.sum()))
bt = pd.DataFrame(linhas, columns=["j", "real", "previsto", "n"])
erro = bt.previsto - bt.real
out = {"n_votacoes_teste": int(len(bt)), "erro_medio": float(erro.mean()), "erro_abs_medio": float(erro.abs().mean()), "rmse": float(np.sqrt((erro ** 2).mean())),
       "n_medio_deputados_previstos": float(bt.n.mean()), "correlacao": float(np.corrcoef(bt.real, bt.previsto)[0, 1]),
       "rmse_em_pct_do_grupo": float(np.sqrt(((erro / bt.n) ** 2).mean()) * 100)}
json.dump(out, open(os.path.join(PR, "modelo_camara_backtest.json"), "w"), indent=1)
print("backtest (treino 2023–24, teste 2025–26; d_v pela metade A, previsão na metade B):", {k: round(v, 2) for k, v in out.items()})
