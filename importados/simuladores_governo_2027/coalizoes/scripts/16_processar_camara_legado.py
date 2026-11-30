#!/usr/bin/env python3
"""Consolida as votações nominais de Plenário do serviço legado da Câmara (1991–2022), com a orientação do Governo.
Saídas: dados/proc/legado_votacoes.csv, legado_votos.parquet"""
import os, re, glob, html, pandas as pd, numpy as np
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BR = os.path.join(RAIZ, "dados", "bruto", "camara_legado"); PR = os.path.join(RAIZ, "dados", "proc")
RV = re.compile(r"<Votacao\s+([^>]*)>(.*?)</Votacao>", re.S)
RA = re.compile(r'(\w+)="([^"]*)"')
RB = re.compile(r'<bancada\s+Sigla="([^"]*)"\s+orientacao="([^"]*)"')
RD = re.compile(r"<Deputado\s+([^>]*)/>")
MV = {"sim": "S", "não": "N", "nao": "N", "abstenção": "A", "abstencao": "A", "obstrução": "O", "obstrucao": "O", "art. 17": "P", "-": "F", "": "F", "branco": "B"}
def npart(p):
    q = p.strip().upper().replace(" ", "")
    return {"PCDOB": "PCdoB", "PTDOB": "PTdoB", "SOLIDARIED": "SOLIDARIEDADE", "SDD": "SOLIDARIEDADE", "SD": "SOLIDARIEDADE", "PODEMOS": "PODE", "REPUBLICAN": "REPUBLICANOS",
            "S.PART.": "S/PART", "SEMPARTIDO": "S/PART", "PATRI": "PATRIOTA", "UNIAO": "UNIÃO"}.get(q, q)
V, R, vistos = [], [], set()
for f in sorted(glob.glob(os.path.join(BR, "vot_*.xml"))):
    t = open(f, encoding="utf-8", errors="replace").read()
    m = re.match(r"vot_(.+)_(\d+)_(\d{4})\.xml", os.path.basename(f)); prop = f"{m.group(1)} {m.group(2)}/{m.group(3)}"
    for attrs, corpo in RV.findall(t):
        a = dict(RA.findall(attrs))
        dmy = a.get("Data", "").strip().split("/")
        if len(dmy) != 3: continue
        data = f"{int(dmy[2]):04d}-{int(dmy[1]):02d}-{int(dmy[0]):02d}"
        chave = (data, a.get("Hora", "").strip(), a.get("codSessao", "").strip(), html.unescape(a.get("ObjVotacao", "")).strip()[:120])
        if chave in vistos: continue
        vistos.add(chave); vid = f"L{len(vistos):05d}"
        gov = None
        for sg, o in RB.findall(corpo):
            if "GOV" in sg.upper(): gov = o.strip()
        cont = dict.fromkeys("SNAOPFB", 0)
        for da in RD.findall(corpo):
            x = dict(RA.findall(da)); v = MV.get(html.unescape(x.get("Voto", "")).strip().lower(), "?")
            cont[v] = cont.get(v, 0) + 1
            R.append((vid, x.get("ideCadastro", "").strip(), html.unescape(x.get("Nome", "")).strip(), npart(html.unescape(x.get("Partido", ""))), x.get("UF", "").strip(), v))
        V.append({"id": vid, "data": data, "hora": chave[1], "prop": prop, "tipo_prop": m.group(1), "obj": chave[3], "resumo": html.unescape(a.get("Resumo", "")).replace("\r", " ").replace("\n", " ")[:300],
                  "orient_gov": gov, **{"n_" + k: v for k, v in cont.items()}})
vot = pd.DataFrame(V); vv = pd.DataFrame(R, columns=["id_votacao", "dep_id", "nome", "partido", "uf", "v"])
sn = vot.n_S + vot.n_N; vot["minoria_pct"] = np.where(sn > 0, np.minimum(vot.n_S, vot.n_N) / sn * 100, np.nan)
vot["ano"] = vot.data.str[:4].astype(int)
vot = vot[(vot.n_S + vot.n_N) >= 100].sort_values(["data", "hora"]).reset_index(drop=True)
vv = vv[vv.id_votacao.isin(set(vot.id))]
vot.to_csv(os.path.join(PR, "legado_votacoes.csv"), index=False); vv.to_parquet(os.path.join(PR, "legado_votos.parquet"), index=False)
print("arquivos:", len(glob.glob(os.path.join(BR, "vot_*.xml"))), "| votações:", len(vot), "| votos:", len(vv), "| rótulos de voto:", vv.v.value_counts().to_dict())
r = vot.groupby("ano").agg(n=("id", "count"), gov=("orient_gov", lambda s: s.isin(["Sim", "Não"]).sum()), cont=("minoria_pct", lambda s: (s >= 10).sum()))
print(r.T.to_string())
