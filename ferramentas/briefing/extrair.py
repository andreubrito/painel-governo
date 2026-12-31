"""Lê a página do briefing diário e devolve só o que ela diz, em dados: título, veículo, hora, link e resumo de cada notícia.

Uso: python3 -m ferramentas.briefing.extrair pagina.html [--saida dados/briefing/rascunho.json]
Nada é escrito nem resumido aqui: cada texto sai igual ao da página. As fotos dos jornais ficam de fora. A página é de outro projeto do André;
se ela mudar de desenho, o que faltar aparece em ferramentas/briefing/conferir.py, que não deixa publicar pela metade.
"""
import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser

SEM_FIM = {"img", "br", "hr", "meta", "link", "input", "source"}
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]


class No:
    def __init__(self, tag, attrs, pai=None):
        self.tag, self.attrs, self.pai, self.filhos = tag, dict(attrs), pai, []
        self.classes = (self.attrs.get("class") or "").split()

    def todos(self):
        for f in self.filhos:
            if isinstance(f, No):
                yield f
                yield from f.todos()

    def acha(self, seletor):
        """Os nós de uma etiqueta, classe (.x), número (#x) ou etiqueta com classe (p.x)."""
        m = re.fullmatch(r"([a-z0-9]*)(?:\.([\w-]+))?(?:#([\w-]+))?", seletor)
        tag, classe, ident = m.groups()
        return [x for x in self.todos() if (not tag or x.tag == tag) and (not classe or classe in x.classes) and (not ident or x.attrs.get("id") == ident)]

    def um(self, seletor):
        return next(iter(self.acha(seletor)), None)

    def texto(self, fora=()):
        partes = []
        for f in self.filhos:
            if isinstance(f, str):
                partes.append(f)
            elif f.attrs.get("aria-hidden") != "true" and f.tag not in fora:
                partes.append(f.texto(fora))
        return re.sub(r"\s+", " ", "".join(partes)).strip()


class Arvore(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.raiz = self.eu = No("raiz", [])

    def handle_starttag(self, tag, attrs):
        # a foto vem dentro da página, em texto: não há por que guardá-la
        n = No(tag, [(k, v if tag != "img" else "") for k, v in attrs], self.eu)
        self.eu.filhos.append(n)
        if tag not in SEM_FIM:
            self.eu = n

    def handle_startendtag(self, tag, attrs):
        self.eu.filhos.append(No(tag, attrs, self.eu))

    def handle_endtag(self, tag):
        x = self.eu
        while x.pai and x.tag != tag:
            x = x.pai
        if x.pai:
            self.eu = x.pai

    def handle_data(self, d):
        if self.eu.tag not in ("script", "style"):
            self.eu.filhos.append(d)


def _t(no, sel=None, **k):
    x = no.um(sel) if sel and no else no
    return x.texto(**k) if x else ""


def _hora(no):
    x = no.um("time") if no else None
    return (x.attrs.get("datetime") or "")[:16] if x else ""


def _link(no, titulo):
    for h in no.acha(titulo):
        a = h.um("a")
        if a:
            return a.texto(), a.attrs.get("href") or ""
    return "", ""


def _limpo(d):
    return {k: v for k, v in d.items() if v not in ("", [], None)}


def noticia(no):
    t, u = _link(no, "h3")
    corpo = no.um(".corpo")
    return _limpo({"t": t, "u": u, "v": _t(no, ".veiculo"), "h": _hora(no), "x": [p.texto() for p in corpo.acha("p")] if corpo else []})


def painel(secao):
    """Colunas, Substack e podcasts: título com link, veículo, quem assina e uma linha."""
    r = []
    for li in secao.acha("li") if secao else []:
        t, u = _link(li, "h4")
        r.append(_limpo({"t": t, "u": u, "v": _t(li, ".veiculo"), "h": _hora(li), "a": _t(li, ".assina"), "x": [y for y in [_t(li, ".linha")] if y]}))
    return r


def extrair(pagina):
    a = Arvore()
    a.feed(pagina)
    r = a.raiz
    cab = r.um(".cabeca")
    linhas = [_t(x) for x in (cab.um(".data").filhos if cab and cab.um(".data") else []) if isinstance(x, No)]
    cab_txt = " · ".join(linhas)
    m = re.search(r"(\d{1,2})º? de (\w+) de (\d{4})", cab_txt)
    dia = f"{m.group(3)}-{MESES.index(m.group(2).lower()) + 1:02d}-{int(m.group(1)):02d}" if m and m.group(2).lower() in MESES else ""
    h = re.search(r"[Aa]tualizado às (\d{1,2})h(\d{2})?", cab_txt)
    q = re.search(r"(\d+) not[íi]cias? de (\d+) ve[íi]culos?", cab_txt)

    tempo = r.um(".tempo")
    prev = []
    for li in tempo.acha("li") if tempo else []:
        prev.append([_t(li, "span"), _t(li, "b"), _t(li, "i"), _t(li, "small")])
    g = re.search(r"(-?\d+)°\s*/\s*(-?\d+)°", _t(tempo, ".graus")) if tempo else None
    merc = r.um(".mercado")
    cots = []
    for c in merc.acha(".cot") if merc else []:
        var = c.um(".var")
        quanto = re.sub(r"^[▲▼+−-]\s*", "", _t(var))
        cots.append([_t(c, ".rot"), _t(c, "b"), quanto, "" if not var or not re.search("[1-9]", quanto) else "cai" if "cai" in var.classes else "sobe" if "sobe" in var.classes else ""])

    secoes = []
    for s in r.acha("section.secao"):
        ident = s.attrs.get("id") or ""
        if "agencias" in s.classes:
            continue
        secoes.append({"id": ident, "t": _t(s, "h2"), "n": [noticia(x) for x in s.acha("article")]})
    posts = []
    for li in r.acha("li.post"):
        nome, ler = li.um(".nome"), li.um("a.ler")
        conta = re.search(r"@\w+", _t(nome, "small"))
        posts.append(_limpo({"v": _t(nome, "b"), "c": conta.group(0) if conta else "", "h": _hora(li), "x": [_t(li, "blockquote")], "ctx": _t(li, ".ctx"), "u": ler.attrs.get("href") if ler else ""}))
    agencias = []
    for col in r.acha(".ag-col"):
        itens = []
        for li in col.acha("li"):
            x = next((y for y in li.acha("a")), None)
            itens.append(_limpo({"t": x.texto() if x else "", "u": x.attrs.get("href") if x else "", "v": _t(li, ".veiculo"), "h": _hora(li)}))
        agencias.append({"t": _t(col, ".ag-tit"), "n": itens})
    agenda = r.um("#agenda")
    abre = r.um("article.abre")
    return {
        "dia": dia, "hora": f"{int(h.group(1)):02d}:{h.group(2) or '00'}" if h else "", "n": int(q.group(1)) if q else 0, "veiculos": int(q.group(2)) if q else 0,
        "tempo": {"max": int(g.group(1)), "min": int(g.group(2)), "x": _t(tempo, ".resumo"), "prev": prev} if g else None,
        "mercado": cots, "abre": noticia(abre) if abre else None, "segundos": [noticia(x) for x in r.acha("article.segundo")], "secoes": secoes,
        "colunas": painel(r.um("#colunas")), "agenda": [[_t(li, ".quando"), " ".join(_t(x) for x in li.filhos if isinstance(x, No) and "quando" not in x.classes)] for li in (agenda.acha("li") if agenda else [])],
        "posts": posts, "substack": painel(r.um("#substack")), "ouvir": painel(r.um("#ouvir")), "agencias": agencias}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pagina")
    ap.add_argument("--saida", default="dados/briefing/rascunho.json")
    a = ap.parse_args()
    with open(a.pagina, encoding="utf-8") as f:
        d = extrair(f.read())
    os.makedirs(os.path.dirname(a.saida) or ".", exist_ok=True)
    with open(a.saida, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print(f"{a.saida}: edição de {d['dia'] or '?'}, {d['hora'] or '?'}, {d['n']} notícias")
    return 0


if __name__ == "__main__":
    sys.exit(main())
