#!/usr/bin/env python3
"""Orçamento federal por órgão, unidade orçamentária, esfera, GND e resultado primário (SIOP, dados abertos/SPARQL).
Uso: python3 08_baixar_orcamento_siop.py [ano_ini] [ano_fim]
Saída: dados/bruto/siop/orcamento_<ano>.csv e dados/proc/orcamento_uo.csv (empilhado)."""
import os, sys, io, csv, time, datetime, urllib.request, urllib.parse
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
BR = os.path.join(RAIZ, "dados", "bruto", "siop"); PR = os.path.join(RAIZ, "dados", "proc")
os.makedirs(BR, exist_ok=True); os.makedirs(PR, exist_ok=True)
EP = "https://www1.siop.planejamento.gov.br/sparql/"
a0 = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
a1 = int(sys.argv[2]) if len(sys.argv) > 2 else datetime.date.today().year
Q = """PREFIX loa: <http://vocab.e.gov.br/2013/09/loa#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?orgao ?orgao_nome ?uo ?uo_nome ?esfera ?gnd ?rp
       (SUM(?pl) AS ?projeto_lei) (SUM(?di) AS ?dotacao_inicial) (SUM(?da) AS ?dotacao_atual)
       (SUM(?em) AS ?empenhado) (SUM(?li) AS ?liquidado) (SUM(?pg) AS ?pago)
WHERE { GRAPH <http://orcamento.dados.gov.br/%d/> {
  ?i a loa:ItemDespesa ; loa:temUnidadeOrcamentaria ?u ; loa:temEsfera ?e ; loa:temGND ?g ; loa:temResultadoPrimario ?r ;
     loa:valorProjetoLei ?pl ; loa:valorDotacaoInicial ?di ; loa:valorLeiMaisCredito ?da ;
     loa:valorEmpenhado ?em ; loa:valorLiquidado ?li ; loa:valorPago ?pg .
  ?u loa:codigo ?uo ; rdfs:label ?uo_nome ; loa:temOrgao ?o . ?o loa:codigo ?orgao ; rdfs:label ?orgao_nome .
  ?e loa:codigo ?esfera . ?g loa:codigo ?gnd . ?r loa:codigo ?rp . } }
GROUP BY ?orgao ?orgao_nome ?uo ?uo_nome ?esfera ?gnd ?rp"""
def roda(ano):
    url = EP + "?" + urllib.parse.urlencode({"query": Q % ano, "format": "text/csv"})
    for t in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "panorama-coalizoes/1.0"}), timeout=600) as r:
                b = r.read().decode("utf-8")
            if b.startswith('"orgao"') and b.count("\n") > 50: return b
        except Exception as e:
            print("  tentativa", t, ano, str(e)[:80], flush=True)
        time.sleep(10 * (t + 1))
    return None
tudo = []
for ano in range(a0, a1 + 1):
    dest = os.path.join(BR, f"orcamento_{ano}.csv")
    if not os.path.exists(dest) or ano >= datetime.date.today().year - 1:
        b = roda(ano)
        if b is None: print(ano, "FALHOU", flush=True); continue
        open(dest, "w", encoding="utf-8").write(b)
    rows = list(csv.DictReader(open(dest, encoding="utf-8")))
    for r in rows: r["ano"] = ano
    tudo += rows
    print(ano, len(rows), "linhas; dotação atual total R$ bi:", round(sum(float(r["dotacao_atual"] or 0) for r in rows) / 1e9, 1), flush=True)
if tudo:
    cols = ["ano"] + [c for c in tudo[0] if c != "ano"]
    with open(os.path.join(PR, "orcamento_uo.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(tudo)
