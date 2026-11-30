#!/usr/bin/env python3
"""Baixa do Senado (Dados Abertos): votações nominais por ano, orientações de bancada por mês,
lideranças (histórico) e listas de senadores por legislatura.
Saída: dados/bruto/senado/ (incremental; o ano corrente é sempre refeito)."""
import os, sys, json, time, datetime, urllib.request, calendar
BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "dados", "bruto", "senado")
os.makedirs(BASE, exist_ok=True)
API = "https://legis.senado.leg.br/dadosabertos"
HOJE = datetime.date.today()
def get(url, tent=5):
    for t in range(tent):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "panorama-coalizoes/1.0"})
            with urllib.request.urlopen(req, timeout=240) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 404): return None
            time.sleep(4 * (t + 1))
        except Exception:
            time.sleep(4 * (t + 1))
    return None
def salvar(nome, url, refazer=False):
    dest = os.path.join(BASE, nome)
    if os.path.exists(dest) and not refazer: return "já"
    b = get(url)
    if b is None: return "FALHOU"
    open(dest, "wb").write(b); return len(b)
a0 = int(sys.argv[1]) if len(sys.argv) > 1 else 1991
for ano in range(a0, HOJE.year + 1):
    # semestres para não estourar o limite do serviço
    for s, (m0, m1) in enumerate([(1, 6), (7, 12)], 1):
        d1 = f"{ano}-{m1:02d}-{calendar.monthrange(ano, m1)[1]:02d}"
        r = salvar(f"votacao_{ano}_s{s}.json", f"{API}/votacao?dataInicio={ano}-{m0:02d}-01&dataFim={d1}", refazer=(ano == HOJE.year))
        print("votacao", ano, s, r, flush=True)
for ano in range(max(a0, 2011), HOJE.year + 1):
    for mes in range(1, 13):
        if datetime.date(ano, mes, 1) > HOJE: break
        ult = calendar.monthrange(ano, mes)[1]
        r = salvar(f"orient_{ano}_{mes:02d}.json", f"{API}/plenario/votacao/orientacaoBancada/{ano}{mes:02d}01/{ano}{mes:02d}{ult:02d}", refazer=(ano == HOJE.year and mes >= HOJE.month - 1))
        print("orient", ano, mes, r, flush=True)
print("lid N", salvar("liderancas_hist.json", f"{API}/composicao/lideranca?casa=SF&vigente=N", True))
print("lid S", salvar("liderancas_vig.json", f"{API}/composicao/lideranca?casa=SF&vigente=S", True))
print("lid CN", salvar("liderancas_cn_hist.json", f"{API}/composicao/lideranca?casa=CN&vigente=N", True))
for leg in range(49, 58):
    print("leg", leg, salvar(f"senadores_leg{leg}.json", f"{API}/senador/lista/legislatura/{leg}", leg >= 57))
print("atual", salvar("senadores_atual.json", f"{API}/senador/lista/atual", True))
print("afast", salvar("senadores_afastados.json", f"{API}/senador/afastados", True))
