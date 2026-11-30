#!/usr/bin/env python3
"""Extrai ministros (titulares) das listas de gabinete da Wikipédia (FHC, Dilma, Temer, Bolsonaro, Lula 3)
e do PDF oficial da Biblioteca da Presidência (Lula 1 e 2).
Saída: dados/proc/gabinetes_bruto.csv (governo, ministerio, nome, partido_raw, inicio, fim, fonte)"""
import os, re, csv, datetime, unicodedata
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
W = os.path.join(RAIZ, "dados", "bruto", "wiki"); PR = os.path.join(RAIZ, "dados", "proc")
MES = {"janeiro": 1, "fevereiro": 2, "marco": 3, "março": 3, "abril": 4, "maio": 5, "junho": 6, "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12}
def limpa(c):
    c = re.sub(r"<ref[^>]*/>", "", c); c = re.sub(r"<ref.*?</ref>", "", c, flags=re.S); c = re.sub(r"<ref.*", "", c, flags=re.S)
    c = re.sub(r"\[\[(?:Ficheiro|Imagem|File|Image|Arquivo):[^\]]*\]\]", "", c, flags=re.I)
    c = re.sub(r"\{\{(?:dtlink|dtext)\|([^}]*)\}\}", lambda m: " de ".join(x for x in m.group(1).split("|") if x and "=" not in x), c, flags=re.I)
    c = re.sub(r"\{\{[^{}]*\}\}", "", c); c = re.sub(r"\{\{[^{}]*\}\}", "", c)
    c = re.sub(r"\[\[[^\]|]*\|([^\]]*)\]\]", r"\1", c); c = re.sub(r"\[\[([^\]]*)\]\]", r"\1", c)
    c = c.replace("&nbsp;", " ").replace("\xa0", " ")
    c = re.sub(r"<br\s*/?>", " / ", c); c = re.sub(r"<[^>]+>", "", c); c = c.replace("'''", "").replace("''", "")
    return re.sub(r"\s+", " ", c).strip()
def data(s):
    s = s.lower().replace("º", "").replace("°", "").replace("1.", "1").replace("  ", " ")
    m = re.search(r"(\d{1,2})\s*(?:de\s+)?([a-zç]+)\s*(?:de\s+)?(\d{4})", s)
    if m and m.group(2) in MES: return datetime.date(int(m.group(3)), MES[m.group(2)], int(m.group(1)))
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m: return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    return None
def tabelas(txt):
    for m in re.finditer(r"\{\|.*?\n\|\}", txt, flags=re.S):
        yield m.group(0)
def grade(tab):
    """Expande rowspan/colspan e devolve as linhas como listas de células cruas."""
    linhas = re.split(r"\n\|-[^\n]*", tab); out = []; pend = {}
    for ln in linhas[1:]:
        cells = []
        for raw in re.split(r"\n[|!]", "\n" + ln.strip("\n")):
            if not raw.strip() or raw.startswith("}"): continue
            for part in re.split(r"\|\||!!", raw):
                cells.append(part)
        if not cells: continue
        row = []; ci = 0; it = iter(cells)
        while True:
            if ci in pend and pend[ci][0] > 0:
                row.append(pend[ci][1]); pend[ci][0] -= 1; ci += 1; continue
            try: c = next(it)
            except StopIteration: break
            rs = cs = 1; conteudo = c
            if "|" in c and re.match(r"^[^\[\{]*?(rowspan|colspan|style|align|bgcolor|class|width|scope|valign|data-sort-value)\s*=", c, flags=re.I):
                attr, conteudo = c.split("|", 1)
                m = re.search(r"rowspan\s*=\s*\"?(\d+)", attr, flags=re.I); rs = int(m.group(1)) if m else 1
                m = re.search(r"colspan\s*=\s*\"?(\d+)", attr, flags=re.I); cs = int(m.group(1)) if m else 1
            for k in range(cs):
                row.append(conteudo)
                if rs > 1: pend[ci] = [rs - 1, conteudo]
                ci += 1
        # células pendentes à direita
        while ci in pend and pend[ci][0] > 0:
            row.append(pend[ci][1]); pend[ci][0] -= 1; ci += 1
        out.append(row)
    return out
def extrai(arq, governo):
    txt = open(os.path.join(W, arq), encoding="utf-8").read()
    txt = txt.split("== Nomeações para outros órgãos")[0]
    res = []; ti = -1
    for tab in tabelas(txt):
        cab = tab[:1500].lower()
        if "partido" not in cab or not ("titular" in cab or "ministro" in cab or "nome" in cab or "incumbente" in cab): continue
        ult_min = None; ti += 1
        for row in grade(tab):
            brutas = row; cel = [limpa(c) for c in row]
            idx_d = [i for i, c in enumerate(cel) if data(c) and len(c) < 60]
            if not idx_d: continue
            i0 = idx_d[0]
            ini = data(cel[i0]); fim = data(cel[i0 + 1]) if i0 + 1 < len(cel) else None
            partido = cel[i0 - 1] if i0 >= 1 else ""
            # nome: última célula com link de pessoa antes do partido
            nome = ""
            for j in range(i0 - 2, -1, -1):
                if cel[j] and not re.search(r"\.(jpg|jpeg|png|svg)", brutas[j], flags=re.I) or (cel[j] and "[[" in brutas[j] and cel[j]):
                    nome = cel[j]; nj = j; break
            if not nome: continue
            minist = ""
            for j in range(0, nj):
                if cel[j]: minist = cel[j]; break
            if not minist: minist = ult_min or ""
            ult_min = minist
            fimtxt = cel[i0 + 1].lower() if i0 + 1 < len(cel) else ""
            res.append({"governo": governo, "ministerio": minist, "nome": nome, "partido_raw": partido, "inicio": ini.isoformat(),
                        "fim": fim.isoformat() if fim else "", "fim_txt": fimtxt[:40], "tabela": ti, "fonte": "pt.wikipedia: " + arq.replace(".wiki", "").replace("_", " ")})
    return res
linhas = []
for arq, gov in [("Lista_de_membros_do_gabinete_de_Fernando_Henrique_Cardoso.wiki", "FHC"), ("Lista_de_membros_do_gabinete_de_Dilma_Rousseff.wiki", "Dilma"),
                 ("Lista_de_membros_do_gabinete_de_Michel_Temer.wiki", "Temer"), ("Lista_de_membros_do_gabinete_de_Jair_Bolsonaro.wiki", "Bolsonaro"),
                 ("Lista_de_membros_do_gabinete_de_Lula_(2023–presente).wiki", "Lula 3")]:
    r = extrai(arq, gov); linhas += r
    print(gov, len(r), "registros;", len(set(x["ministerio"] for x in r)), "pastas")
# ---- Lula 1 e 2: PDF oficial
t = open(os.path.join(RAIZ, "dados", "bruto", "presidencia", "ministerios-lula.txt"), encoding="utf-8").read().split("\n")
pasta = None; modo = None; nome = None; n = 0
for i, ln in enumerate(t):
    s = ln.strip()
    if not s: continue
    if re.match(r"^(Ministério|Secretaria|Casa Civil|Gabinete|Advocacia|Controladoria|Banco Central|Núcleo|Assessoria)", s) and "Período" not in s and not s.isupper():
        pasta = s; modo = None; continue
    if s in ("Ministro", "Ministra", "Ministro-Chefe", "Ministra-Chefe", "Secretário Especial", "Secretária Especial", "Secretário", "Secretária", "Advogado-Geral", "Presidente", "Ministro Chefe", "Ministra Chefe", "Ministro de Estado Chefe", "Chefe"):
        modo = "titular"; continue
    if s.startswith("Interin") or s.startswith("Substitut"):
        modo = "interino"; continue
    if s.isupper() or re.match(r"^[A-ZÁÉÍÓÚÂÊÔÃÕÇ \.\-']+,\s*interinamente", s):
        nome = s; continue
    m = re.match(r"Período:\s*(.*)", s)
    if m and nome and pasta:
        per = m.group(1); k = i + 1
        while k < len(t) and re.match(r"^\s+\d", t[k]) and "Nascimento" not in t[k]: per += " ; " + t[k].strip(); k += 1
        if modo == "titular" and "interinamente" not in nome.lower():
            for trecho in per.split(";"):
                ds = re.findall(r"\d{1,2}/\d{1,2}/\d{4}", trecho)
                if len(ds) >= 1:
                    a = data(ds[0]); b = data(ds[1]) if len(ds) > 1 else None
                    linhas.append({"governo": "Lula 1-2", "ministerio": pasta, "nome": nome.title(), "partido_raw": "", "inicio": a.isoformat(), "fim": b.isoformat() if b else "",
                                   "fim_txt": trecho.strip()[-30:], "fonte": "Biblioteca da Presidência: ministerios-lula.pdf"}); n += 1
        nome = None
print("Lula 1-2", n, "registros")
with open(os.path.join(PR, "gabinetes_bruto.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["governo", "ministerio", "nome", "partido_raw", "inicio", "fim", "fim_txt", "tabela", "fonte"]); w.writeheader(); w.writerows(linhas)
import collections
for g in ["FHC", "Lula 1-2", "Dilma", "Temer", "Bolsonaro", "Lula 3"]:
    c = collections.Counter(x["partido_raw"][:28] for x in linhas if x["governo"] == g)
    print(g, "| partidos:", dict(c.most_common(14)))
