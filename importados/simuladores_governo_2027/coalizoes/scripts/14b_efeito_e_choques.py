#!/usr/bin/env python3
"""(1) Efeito de estar no ministério em escala logit, no nível do deputado (Lula 3, até 02/04/2026):
    P(com o governo) = logística(theta_i + beta·no_ministério(partido, data) − d_v)   [dif-em-dif com efeitos fixos de deputado e votação]
(2) Choques partido×votação: desvio-padrão do resíduo da taxa de apoio de cada partido em cada votação (incerteza sistemática).
Saída: dados/proc/modelo_parametros.json"""
import os, json, numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PR = os.path.join(RAIZ, "dados", "proc")
FAM = {"PMDB": "MDB", "PFL": "DEM", "PPB": "PP", "PR": "PL", "PRB": "REPUBLICANOS", "PPS": "CIDADANIA"}
g = pd.read_csv(os.path.join(PR, "gabinetes.csv")).fillna(""); g = g[g.tipo.isin(["ministério", "Presidência/status ministerial"])]
g["fam"] = g.partido.map(lambda p: FAM.get(p, p)); g["fim2"] = g.fim.where(g.fim != "", "2026-12-31")
cache = {}
def gab(d):
    if d not in cache: cache[d] = set(g[(g.inicio <= d) & (g.fim2 > d)].fam) - {""}
    return cache[d]
out = {}
def roda(casa):
    if casa == "camara":
        base = pd.read_csv(os.path.join(PR, "modelo_camara_votacoes.csv"), low_memory=False); vv = pd.read_parquet(os.path.join(PR, "camara_votos.parquet"))
        base["gov"] = base.orient_gov.map({"Sim": "S", "Não": "N"}); idc = "dep_id"
    else:
        base = pd.read_csv(os.path.join(PR, "modelo_senado_votacoes.csv")); vv = pd.read_parquet(os.path.join(PR, "senado_votos.parquet")); idc = "sen_id"
    base["data"] = base.data.astype(str).str[:10]
    b = vv[vv.id_votacao.isin(set(base.id))].merge(base[["id", "data", "gov"]], left_on="id_votacao", right_on="id")
    b = b[b.v.isin(["S", "N", "A", "O"])].copy(); b["y"] = (b.v == b.gov).astype(float)
    b["x"] = [float(p in gab(d)) for p, d in zip(b.partido, b.data)]
    b["pres"] = b.partido.isin(["PT"])
    deps = b[idc].unique(); di = {d: i for i, d in enumerate(deps)}; vi = {v: j for j, v in enumerate(base.id)}
    def fit(sub, com_beta=True):
        I = sub[idc].map(di).values; J = sub.id_votacao.map(vi).values; Y = sub.y.values; X = sub.x.values; nD, nV = len(deps), len(vi)
        def f(z):
            th, d, be = z[:nD], z[nD:nD + nV], (z[-1] if com_beta else 0.0)
            p = expit(th[I] + be * X - d[J]); r = p - Y
            val = -(Y * np.log(p + 1e-12) + (1 - Y) * np.log(1 - p + 1e-12)).sum() + 0.05 * (th ** 2).sum() + 0.01 * (d ** 2).sum()
            return val, np.concatenate([np.bincount(I, r, nD) + 0.1 * th, -np.bincount(J, r, nV) + 0.02 * d, [(r * X).sum() if com_beta else 0.0]])
        res = minimize(f, np.zeros(nD + nV + 1), jac=True, method="L-BFGS-B", options={"maxiter": 4000, "maxfun": 8000})
        return res.x, I, J, Y, X
    sub = b[(b.data < "2026-04-03") & ~b.pres]
    z, I, J, Y, X = fit(sub)
    beta = z[-1]
    # erro-padrão por reamostragem de partidos (bootstrap em bloco, 60 réplicas)
    rng = np.random.default_rng(11); parts = sub.partido.unique(); bs = []
    for _ in range(40):
        esc = rng.choice(parts, len(parts)); s2 = pd.concat([sub[sub.partido == p] for p in esc], ignore_index=True)
        try: bs.append(fit(s2)[0][-1])
        except Exception: pass
    out[casa] = {"beta_logit": float(beta), "ep_bootstrap": float(np.std(bs)) if bs else None, "ic90": [float(np.percentile(bs, 5)), float(np.percentile(bs, 95))] if bs else None,
                 "n_obs": int(len(sub)), "partidos_com_mudanca": sorted(p for p in parts if sub[sub.partido == p].x.nunique() > 1)}
    # choques partido×votação (modelo sem beta, amostra toda)
    z0, I0, J0, Y0, X0 = fit(b, com_beta=False)
    b["p"] = expit(z0[:len(deps)][I0] - z0[len(deps):len(deps) + len(vi)][J0])
    a = b.groupby(["partido", "id_votacao"]).agg(n=("y", "size"), y=("y", "sum"), p=("p", "sum"), v=("p", lambda s: (s * (1 - s)).sum())).reset_index()
    a = a[a.n >= (5 if casa == "camara" else 3)]; a["res"] = (a.y - a.p) / a.n
    ch = {}
    for p_, x in a.groupby("partido"):
        tot = np.average(x.res ** 2, weights=x.n); amostral = np.average(x.v / x.n ** 2, weights=x.n)
        ch[p_] = float(np.sqrt(max(tot - amostral, 0.0004)))
    out[casa]["choque_partido_dp"] = ch
    a2 = a[a.v > 0.5].copy(); a2["rl"] = (a2.y - a2.p) / a2.v; cl = {}
    for p_, x in a2.groupby("partido"):
        cl[p_] = float(np.sqrt(max(np.average(x.rl ** 2, weights=x.v) - np.average(1 / x.v, weights=x.v), 0.04)))
    out[casa]["choque_partido_logit"] = cl
    out[casa]["choque_logit_geral"] = float(np.sqrt(max(np.average(a2.rl ** 2, weights=a2.v) - np.average(1 / a2.v, weights=a2.v), 0.04)))
    out[casa]["choque_medio"] = float(np.sqrt(np.average((a.res ** 2) - a.v / a.n ** 2, weights=a.n).clip(0.0004)))
    print(casa, "| beta (logit):", round(beta, 3), "| EP:", out[casa]["ep_bootstrap"], "| IC90:", out[casa]["ic90"], "| mudaram:", out[casa]["partidos_com_mudanca"])
    print("  choques (logit):", {k: round(v, 2) for k, v in sorted(cl.items(), key=lambda kv: -kv[1])[:16]}, "| geral:", round(out[casa]["choque_logit_geral"], 2))
roda("camara"); roda("senado")
json.dump(out, open(os.path.join(PR, "modelo_parametros.json"), "w"), ensure_ascii=False, indent=1)
