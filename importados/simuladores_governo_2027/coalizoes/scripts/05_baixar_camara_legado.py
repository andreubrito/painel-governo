#!/usr/bin/env python3
"""Baixa do serviço legado da Câmara (SitCamaraWS) as votações nominais de Plenário com votos e
orientações de bancada (inclui a do Governo), por proposição votada em cada ano.
Uso: python3 05_baixar_camara_legado.py [ano_ini] [ano_fim]
Saída: dados/bruto/camara_legado/lista_<ano>.xml e vot_<TIPO>_<NUM>_<ANO>.xml (incremental)."""
import os, re, sys, time, urllib.request, urllib.parse, concurrent.futures as cf
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DEST = os.path.join(RAIZ, "dados", "bruto", "camara_legado"); os.makedirs(DEST, exist_ok=True)
WS = "https://www.camara.leg.br/SitCamaraWS/Proposicoes.asmx"
args = [a for a in sys.argv[1:] if a.isdigit()]
a0 = int(args[0]) if len(args) > 0 else 1991
a1 = int(args[1]) if len(args) > 1 else 2018
def get(url, timeout=240, tent=5):
    for t in range(tent):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "panorama-coalizoes/1.0 (pesquisa academica)"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                b = r.read()
            if b.strip().startswith(b"<"): return b
        except Exception as e:
            pass
        time.sleep(5 * (t + 1))
    return None
props = {}
for ano in range(a0, a1 + 1):
    dest = os.path.join(DEST, f"lista_{ano}.xml")
    if not os.path.exists(dest):
        b = get(f"{WS}/ListarProposicoesVotadasEmPlenario?ano={ano}&tipo=")
        if b is None: print("lista", ano, "FALHOU", flush=True); continue
        open(dest, "wb").write(b)
    t = open(dest, encoding="utf-8", errors="replace").read()
    for nome in re.findall(r"<nomeProposicao>([^<]+)</nomeProposicao>", t):
        m = re.match(r"\s*([A-Za-zÀ-ú]+)\s+(\d+)\s*/\s*(\d{4})", nome)
        if m: props[(m.group(1).upper(), m.group(2), m.group(3))] = ano
    print("lista", ano, len(props), flush=True)
def baixa(p):
    tipo, num, ano = p
    dest = os.path.join(DEST, f"vot_{tipo}_{num}_{ano}.xml")
    if os.path.exists(dest) and os.path.getsize(dest) > 200: return "já"
    b = get(f"{WS}/ObterVotacaoProposicao?tipo={urllib.parse.quote(tipo)}&numero={num}&ano={ano}")
    if b is None: return "FALHOU"
    open(dest, "wb").write(b); return len(b)
print("proposições:", len(props), flush=True)
ok = fal = 0
ordem = list(props)[::-1] if "rev" in sys.argv else list(props)
with cf.ThreadPoolExecutor(4) as ex:
    for p, r in zip(ordem, ex.map(baixa, ordem)):
        if r == "FALHOU": fal += 1; print("FALHOU", p, flush=True)
        else: ok += 1
        if (ok + fal) % 100 == 0: print("andamento", ok + fal, "de", len(props), "falhas", fal, flush=True)
print("FIM ok", ok, "falhas", fal, flush=True)
