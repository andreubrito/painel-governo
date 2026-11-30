#!/usr/bin/env python3
"""Lê, da própria página do simulador de coalizões, a taxa de apoio esperada de cada partido em cada cenário pronto
(votação de dificuldade mediana) e grava dados/bruto/comissoes/taxas_simulador.json, que 20_comissoes.py usa para a
coluna "apoio esperado" das comissões. Assim a página de comissões repete exatamente as contas do simulador.
Requer Playwright com Chromium (pip install playwright; playwright install chromium). Rodar depois de 19_montar_site.py."""
import json, os
from playwright.sync_api import sync_playwright
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PAG = os.path.abspath(os.path.join(RAIZ, "saida", "Simulador_de_Coalizoes_2027.html"))
SAI = os.path.join(RAIZ, "dados", "bruto", "comissoes", "taxas_simulador.json")
LINHAS = """() => { let grupo = ''; const o = [];
  for (const r of document.querySelectorAll('#coPartidos table tbody tr')) {
    const t = [...r.children].map(c => c.innerText.replace(/\\s+/g, ' ').trim());
    if (r.children.length < 3) { grupo = t.join(' '); continue; }
    o.push({ p: r.getAttribute('data-p') || r.getAttribute('data-sigla') || '', grupo, t }); }
  return o; }"""
out = {}
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1500, "height": 1000})
    pg.goto("file://" + PAG); pg.wait_for_timeout(1500)
    pg.click("#coBtnCols"); pg.wait_for_timeout(300)          # abre todas as colunas da tabela de partidos
    for v, nome in pg.evaluate("[...document.querySelector('#coCenSel').options].map(o => [o.value, o.textContent])"):
        if not v or "não salvo" in nome: continue
        pg.select_option("#coCenSel", v); pg.wait_for_timeout(500)
        out[v] = dict(nome=nome, linhas=pg.evaluate(LINHAS))
    b.close()
json.dump(out, open(SAI, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print({k: len(x["linhas"]) for k, x in out.items()})
