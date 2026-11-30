#!/usr/bin/env python3
"""Consolida as votações nominais do Plenário da Câmara (Dados Abertos, 2003+).
Entradas: dados/bruto/camara/*.csv
Saídas:   dados/proc/camara_votacoes.csv   (uma linha por votação nominal de Plenário)
          dados/proc/camara_votos.parquet  (uma linha por deputado × votação)
          dados/proc/camara_orientacoes.parquet"""
import os, glob, re, pandas as pd, numpy as np
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BR = os.path.join(RAIZ, "dados", "bruto", "camara"); PR = os.path.join(RAIZ, "dados", "proc"); os.makedirs(PR, exist_ok=True)
def le(conj, cols=None):
    out = []
    for f in sorted(glob.glob(os.path.join(BR, f"{conj}-*.csv"))):
        try:
            d = pd.read_csv(f, sep=";", dtype=str, usecols=cols, encoding="utf-8-sig")
        except Exception as e:
            print("  aviso", os.path.basename(f), e); continue
        out.append(d)
    return pd.concat(out, ignore_index=True)
vot = le("votacoes", ["id", "data", "dataHoraRegistro", "siglaOrgao", "aprovacao", "votosSim", "votosNao", "votosOutros", "descricao",
                      "ultimaApresentacaoProposicao_descricao", "ultimaApresentacaoProposicao_idProposicao"]).drop_duplicates("id")
vot = vot[vot.siglaOrgao == "PLEN"].copy()
votos = le("votacoesVotos", ["idVotacao", "dataHoraVoto", "voto", "deputado_id", "deputado_nome", "deputado_siglaPartido", "deputado_siglaUf", "deputado_idLegislatura"])
votos = votos[votos.idVotacao.isin(set(vot.id))].drop_duplicates(["idVotacao", "deputado_id"], keep="last")
ori = le("votacoesOrientacoes", ["idVotacao", "siglaOrgao", "siglaBancada", "orientacao"])
ori = ori[ori.idVotacao.isin(set(vot.id))].copy()
obj = le("votacoesObjetos", None)
print("colunas objetos:", list(obj.columns))
# --- votos: normalização
MAPA_VOTO = {"Sim": "S", "Não": "N", "Abstenção": "A", "Obstrução": "O", "Artigo 17": "P", "Branco": "B", "Secreto": "X"}
votos["v"] = votos.voto.map(MAPA_VOTO).fillna("?")
print("rótulos de voto:", votos.voto.value_counts().to_dict())
def norm_partido(p):
    if not isinstance(p, str): return "S/PART"
    q = p.strip().upper().replace(" ", "")
    q = {"PCDOB": "PCdoB", "PTDOB": "PTdoB", "SOLIDARIED": "SOLIDARIEDADE", "SDD": "SOLIDARIEDADE", "SD": "SOLIDARIEDADE", "PODEMOS": "PODE",
         "REPUBLICAN": "REPUBLICANOS", "REPUBLIC": "REPUBLICANOS", "CIDADANIA": "CIDADANIA", "S.PART.": "S/PART", "SEMPARTIDO": "S/PART", "S/PARTIDO": "S/PART",
         "PATRI": "PATRIOTA", "UNIÃO": "UNIÃO", "UNIAO": "UNIÃO", "PMDB": "PMDB", "PP**": "PP", "PPS": "PPS", "PRONA": "PRONA", "PATRIOTA": "PATRIOTA"}.get(q, q)
    return q
votos["partido"] = votos.deputado_siglaPartido.map(norm_partido)
print("partidos (rótulos):", votos.partido.value_counts().to_dict())
vot["data"] = pd.to_datetime(vot.data)
# --- orientação do governo
ori["banc"] = ori.siglaBancada.fillna("").str.strip()
gov = ori[ori.banc.str.upper().isin(["GOV.", "GOVERNO"])].drop_duplicates("idVotacao", keep="last").set_index("idVotacao").orientacao
vot["orient_gov"] = vot.id.map(gov)
# --- contagens a partir dos votos nominais
cont = votos.pivot_table(index="idVotacao", columns="v", values="deputado_id", aggfunc="count", fill_value=0)
for c in "SNAOPB?X":
    if c not in cont: cont[c] = 0
cont = cont[list("SNAOPB?X")].add_prefix("n_")
vot = vot.merge(cont, left_on="id", right_index=True, how="inner")   # só votações com voto nominal registrado
vot["n_votantes"] = vot[["n_S", "n_N", "n_A", "n_O", "n_P", "n_B", "n_?", "n_X"]].sum(axis=1)
vot = vot[vot.n_votantes >= 100].copy()      # descarta registros residuais (verificações com poucos nomes)
sn = vot.n_S + vot.n_N
vot["minoria_pct"] = np.where(sn > 0, np.minimum(vot.n_S, vot.n_N) / sn * 100, np.nan)
# --- proposição principal (do texto da descrição / objeto)
def prop(desc):
    m = re.search(r"\b(PEC|PLP|PL|MPV|PDL|PDC|PRC|PLN|PLV|MSC|REQ|RCP|VET|TVR|PDS|PLS|SBT)[\s\-\.Nnº°]*?(\d+)\s*/\s*(\d{2,4})", desc or "")
    return (m.group(1), m.group(2), m.group(3)) if m else (None, None, None)
ob = obj.rename(columns={c: c.replace("proposicao_", "") for c in obj.columns}) if len(obj) else obj
if "idVotacao" in ob and "siglaTipo" in ob:
    ob1 = ob.drop_duplicates("idVotacao").set_index("idVotacao")
    vot["tipo_prop"] = vot.id.map(ob1.siglaTipo); vot["num_prop"] = vot.id.map(ob1.numero); vot["ano_prop"] = vot.id.map(ob1.ano)
    vot["ementa"] = vot.id.map(ob1.ementa) if "ementa" in ob1 else None
    vot["titulo_prop"] = vot.id.map(ob1.titulo) if "titulo" in ob1 else None
else:
    vot["tipo_prop"] = None
falt = vot.tipo_prop.isna()
tr = vot.loc[falt, "ultimaApresentacaoProposicao_descricao"].fillna("").map(prop)
vot.loc[falt, "tipo_prop"] = [t[0] for t in tr]; vot.loc[falt, "num_prop"] = [t[1] for t in tr]; vot.loc[falt, "ano_prop"] = [t[2] for t in tr]
vot["ano"] = vot.data.dt.year
vot = vot.sort_values(["data", "dataHoraRegistro", "id"]).reset_index(drop=True)
vot.to_csv(os.path.join(PR, "camara_votacoes.csv"), index=False)
vv = votos[votos.idVotacao.isin(set(vot.id))][["idVotacao", "deputado_id", "deputado_nome", "partido", "deputado_siglaUf", "deputado_idLegislatura", "v"]].rename(
    columns={"idVotacao": "id_votacao", "deputado_id": "dep_id", "deputado_nome": "nome", "deputado_siglaUf": "uf", "deputado_idLegislatura": "leg"})
vv.to_parquet(os.path.join(PR, "camara_votos.parquet"), index=False)
ori[ori.idVotacao.isin(set(vot.id))][["idVotacao", "banc", "orientacao"]].rename(columns={"idVotacao": "id_votacao"}).to_parquet(os.path.join(PR, "camara_orientacoes.parquet"), index=False)
print("votações nominais de Plenário:", len(vot), "| votos:", len(vv))
r = vot.groupby("ano").agg(n=("id", "count"), com_orient_gov=("orient_gov", lambda s: s.notna().sum()), contestadas=("minoria_pct", lambda s: (s >= 10).sum()))
print(r.T.to_string())
print("orientação do governo:", vot.orient_gov.value_counts(dropna=False).to_dict())
print("tipos de proposição:", vot.tipo_prop.value_counts(dropna=False).head(14).to_dict())
