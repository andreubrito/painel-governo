#!/usr/bin/env python3
"""Orçamento por órgão e ano (2000–2026) e dimensões de peso das pastas em 2026.
Entrada: dados/proc/orcamento_uo.csv (SIOP). Valores: dotação inicial (LOA) — evita créditos extraordinários do exercício.
Saídas: dados/proc/orcamento_orgao_ano.csv, pesos_pastas_2026.csv, segundo_escalao_2026.csv"""
import os, pandas as pd, numpy as np
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PR = os.path.join(RAIZ, "dados", "proc")
o = pd.read_csv(os.path.join(PR, "orcamento_uo.csv"), dtype={"orgao": str, "uo": str, "esfera": str, "gnd": str, "rp": str})
o = o[o.esfera.isin(["10", "20"])]
V = "dotacao_inicial"
def agrega(g):
    return pd.Series({"total": g[V].sum(), "primario": g[g.rp != "0"][V].sum(), "discricionario": g[g.rp.isin(["2", "3"])][V].sum(),
                      "emendas": g[g.rp.isin(["6", "7", "8", "9"])][V].sum(), "investimento": g[(g.gnd == "4") & g.rp.isin(["2", "3"])][V].sum(),
                      "pessoal": g[g.gnd == "1"][V].sum(), "n_uos": (g.uo.nunique() if "uo" in g else 1), "dotacao_atual": g.dotacao_atual.sum(), "pago": g.pago.sum(),
                      "disc_atual": g[g.rp.isin(["2", "3"])].dotacao_atual.sum()})
t = o.groupby(["ano", "orgao", "orgao_nome"]).apply(agrega).reset_index()
NAO_EXEC = {"01000", "02000", "03000", "29000", "34000", "59000", "71000", "72000", "73000", "74000", "75000", "90000"}
t["executivo"] = (~t.orgao.isin(NAO_EXEC)) & ~t.orgao.between("10000", "17999")
t.to_csv(os.path.join(PR, "orcamento_orgao_ano.csv"), index=False)
# ---- pesos 2026
p = t[(t.ano == 2026) & t.executivo].copy()
REG = {"32000": "ANEEL, ANP, ANM", "41000": "Anatel", "36000": "Anvisa, ANS", "53000": "ANA", "39000": "ANTT", "68000": "Antaq, Anac", "42000": "Ancine", "30000": "ANPD, Cade",
       "25000": "CVM, Susep", "33000": "Previc"}
p["regulatorio"] = p.orgao.isin(REG).astype(int); p["agencias"] = p.orgao.map(REG).fillna("")
for c in ["total", "primario", "discricionario", "emendas", "investimento", "pessoal", "n_uos", "regulatorio"]:
    p["sh_" + c] = p[c] / p[c].sum()
p.to_csv(os.path.join(PR, "pesos_pastas_2026.csv"), index=False)
# ---- segundo escalão: unidades orçamentárias selecionadas (LOA 2026)
u = o[o.ano == 2026].groupby(["orgao", "orgao_nome", "uo", "uo_nome"]).apply(agrega).reset_index()
PAD = r"Fundo Nacional de Desenvolvimento da Educação|Departamento Nacional de Infraestrutura|Fundo Nacional de Desenvolvimento Cient|Coordenação de Aperfeiçoamento|Oswaldo Cruz|Instituto Nacional do Seguro Social|Companhia Nacional de Abastecimento|Colonização e Reforma|Recursos Naturais Renováveis|Chico Mendes|Pesquisa Agropecuária|Fundação Nacional de Saúde|Povos Indígenas - FUNAI|Fundação Nacional dos Povos|Patrimônio Histórico|VALEC|Vales do São Francisco|Obras Contra as Secas|Desenvolvimento do Nordeste|Desenvolvimento da Amazônia|Desenvolvimento do Centro-Oeste|Desenvolvimento Científico e Tecnológico|Serviços Hospitalares|Trens Urbanos|Trensurb|Fundação Nacional de Artes|Hospital de Clínicas de Porto Alegre|Grupo Hospitalar Conceição"
s = u[u.uo_nome.str.contains(PAD, regex=True) & ~u.uo_nome.str.contains("Agência Nacional")].copy()
s.to_csv(os.path.join(PR, "segundo_escalao_2026.csv"), index=False)
x = p.sort_values("discricionario", ascending=False)
print("ministérios/órgãos do Executivo em 2026:", len(p), "| discricionário (LOA inicial) R$ bi:", round(p.discricionario.sum() / 1e9, 1), "| emendas:", round(p.emendas.sum() / 1e9, 1))
print(" ; ".join(f"{r.orgao_nome.replace('Ministério d', 'M.d')[:26]} {r.discricionario/1e9:.1f}|{r.investimento/1e9:.1f}|{r.emendas/1e9:.1f}" for r in x.head(24).itertuples()))
print("2º escalão:", len(s), " ; ".join(f"{r.uo_nome[:30]} {r.discricionario/1e9:.2f}" for r in s.sort_values('discricionario', ascending=False).itertuples()))
print("série: órgãos executivos por ano:", t[t.executivo].groupby("ano").size().to_dict())
