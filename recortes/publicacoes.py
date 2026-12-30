"""Aba Publicações, na ficha de cada ministério e na página Governo: estudos, relatórios, cartilhas, boletins, livros e planos, com a capa e o endereço.

Recortes:
  governo/publicacoes.json          todas, da mais nova à mais antiga, para a página Governo
  governo/publicacoes/<slug>.json   as de um ministério, para a ficha dele
  capas/<nome>.webp                 a primeira página de cada uma, reduzida (coleta/publicacoes.py)
Publicação: {p: ministério, t: título, s: o que o portal diz dela, k: tipo, d: data, g: páginas, m: MB, c: capa, a: altura sobre largura, u: endereço do
arquivo, o: a página do portal em que ela está, n: edições da mesma série}.
"""
import json
import os
import shutil
from collections import Counter

from tratamento.publicacoes import DESDE, OUTRO, POR_MINISTERIO, TIPOS, Titulos

PORTAL = "https://www.gov.br/{}/pt-br"


def _situacao(site, portal, quantas):
    """O que a página diz quando a lista está vazia ou incompleta: "falha", "lendo", "nenhuma" ou None."""
    if not portal or not portal.get("em"):
        return "falha"
    if site != "funag" and not portal.get("fim"):
        return "lendo"
    return None if quantas else "nenhuma"


def gerar(r, pastas, acentos, gravar):
    """Escreve os recortes e devolve {slug: {"n", "ate", "tipos"}} para as fichas."""
    m = r.m
    base = os.path.join(m.base, "publicacoes")
    with open(os.path.join(base, "publicacoes.json"), encoding="utf-8") as f:
        d = json.load(f)
    titulos = Titulos((t for p in d["portais"].values() for x in p.get("itens", []) for t in x[1:3]), acentos)
    fonte, itens, por, portais = r._fonte("publicacoes"), [], {}, {}
    os.makedirs(os.path.join(r.saida, "capas"), exist_ok=True)
    for p in pastas.lista:
        s, site = p["slug"], p.get("site")
        meus = []
        par = lambda x, link: titulos.par(x["t"], x["r"], x.get("pasta"), (x.get("y"), x.get("i")), link)
        vezes = Counter(par(x, x.get("l"))[0] for x in d["ministerios"].get(s, []))
        for x in d["ministerios"].get(s, []):
            t, sub = par(x, x.get("l"))
            if vezes[t] > 1:         # o link dos dois volumes diz a mesma coisa: o nome do arquivo os separa
                t, sub = par(x, None)
            capa = x.get("c") if x.get("c") and os.path.exists(os.path.join(base, "capas", x["c"])) else None
            if capa:
                shutil.copy(os.path.join(base, "capas", capa), os.path.join(r.saida, "capas", capa))
            gov = x["u"].startswith("https://www.gov.br/")
            meus.append({k: v for k, v in {"p": s, "t": t, "s": sub, "k": x["k"], "d": x["d"], "g": x.get("p"), "m": x.get("mb"), "c": capa, "a": x.get("a") if capa else None,
                                           "u": x["u"] + "/@@display-file/file" if gov else x.get("pdf") or x["u"], "o": x["u"].rsplit("/", 1)[0] if gov else x["u"], "n": x["n"] if x["n"] > 1 else None}.items() if v})
        if site:
            portal = d["portais"].get(site) or {}
            portais[s] = {k: v for k, v in {"url": "https://funag.gov.br/biblioteca-nova/" if site == "funag" else PORTAL.format(site), "em": portal.get("em"), "sit": _situacao(site, portal, len(meus)), "atraso": bool(portal.get("erro")) and portal.get("em") != d["em"],
                                            "de": "funag" if site == "funag" else "justica" if p.get("trecho") else None}.items() if v}
        if site:                    # pasta recém-criada, sem portal em textos/governo/pastas.json: a ficha fica sem a aba
            por[s] = {"n": len(meus), "ate": meus[0]["d"] if meus else None, "tipos": Counter(x["k"] for x in meus).most_common()}
        gravar(r.saida, f"governo/publicacoes/{s}.json", {"itens": meus, "portal": portais.get(s), "tipos": _nomes(meus), "desde": int(DESDE[:4]), "limite": POR_MINISTERIO, "fonte": fonte})
        itens += meus
    itens.sort(key=lambda x: x["d"], reverse=True)
    gravar(r.saida, "governo/publicacoes.json", {"itens": itens, "tipos": _nomes(itens), "desde": int(DESDE[:4]), "limite": POR_MINISTERIO, "pastas": {p["slug"]: p["curto"] for p in pastas.lista}, "portais": portais, "fonte": fonte})
    r.cont.update(publicacoes=len(itens), publicacoes_capas=sum(1 for x in itens if x.get("c")), publicacoes_pastas=sum(1 for x in por.values() if x["n"]))
    return por


def vazio(r, gravar):
    """Sem a fonte: a aba da página Governo diz que falta, e as fichas ficam sem a delas."""
    gravar(r.saida, "governo/publicacoes.json", {"itens": [], "tipos": {}, "pastas": {}, "portais": {}, "fonte": None})
    return {}


def _nomes(itens):
    """{tipo: nome}, só dos que aparecem, na ordem do filtro."""
    ha = {x["k"] for x in itens}
    return {k: v for k, v in [*((k, v[0]) for k, v in TIPOS.items()), ("outro", OUTRO)] if k in ha}
