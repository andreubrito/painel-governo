#!/usr/bin/env python3
"""Baixa o wikitexto das listas de membros de gabinete (pt.wikipedia) — fonte auxiliar para a base de ministros."""
import os, sys, json, time, urllib.request, urllib.parse
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DEST = os.path.join(RAIZ, "dados", "bruto", "wiki"); os.makedirs(DEST, exist_ok=True)
UA = "panorama-coalizoes/1.0 (pesquisa academica; panoramaeleitoral.com.br)"
def api(params):
    url = "https://pt.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
    for t in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=200) as r:
                return json.loads(r.read())
        except Exception as e:
            time.sleep(6 * (t + 1))
    return None
TITULOS = sys.argv[1:] or [
 "Lista de membros do gabinete de Fernando Henrique Cardoso", "Lista de membros do gabinete de Lula (2003–2011)",
 "Lista de membros do gabinete de Dilma Rousseff", "Lista de membros do gabinete de Michel Temer",
 "Lista de membros do gabinete de Jair Bolsonaro", "Lista de membros do gabinete de Lula (2023–presente)"]
for t in TITULOS:
    d = api({"action": "parse", "page": t, "prop": "wikitext", "format": "json", "redirects": 1})
    time.sleep(3)
    if not d or "parse" not in d:
        s = api({"action": "query", "list": "search", "srsearch": t, "srlimit": 5, "format": "json"})
        print("NÃO ACHEI:", t, "| sugestões:", [x["title"] for x in (s or {}).get("query", {}).get("search", [])]); time.sleep(3); continue
    w = d["parse"]["wikitext"]["*"]
    nome = d["parse"]["title"].replace(" ", "_").replace("/", "-")
    open(os.path.join(DEST, nome + ".wiki"), "w", encoding="utf-8").write(w)
    print("ok:", d["parse"]["title"], len(w))
