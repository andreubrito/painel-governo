"""Confere a edição do briefing antes de ir ao site: é a de hoje, está inteira e só tem texto e endereço de reportagem.

Uso: python3 -m ferramentas.briefing.conferir [dados/briefing/rascunho.json]
O que falta ou veio torto num item (sem título, endereço que não é https) tira só aquele item e vira aviso. O que mostra que a página mudou de
desenho (sem data, sem destaque, menos notícias do que ela mesma diz ter) reprova a edição inteira: o site segue com a anterior, com a data dela.
"""
import datetime as dt
import json
import re
import sys

FUSO = dt.timezone(dt.timedelta(hours=-3))
RASCUNHO = "dados/briefing/rascunho.json"
URL = re.compile(r"https://[\w-]+(\.[\w-]+)+(:\d+)?(/[^\s\"'<>\\]*)?(\?[^\s\"'<>\\]*)?(#[^\s\"'<>\\]*)?")
HORA = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")
INVISIVEL = re.compile("[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]")   # controle, largura zero e troca de direção
MINIMO = 10              # notícias: menos que isso é página pela metade
TEXTO, TITULO = 2500, 300


def _texto(v, teto):
    """O texto numa linha só, sem caractere de controle. Quem mostra é a página, que escapa tudo."""
    v = re.sub(r"\s+", " ", INVISIVEL.sub(" ", v)).strip() if isinstance(v, str) else ""
    return v if len(v) <= teto else v[:teto].rsplit(" ", 1)[0] + "…"


def _item(x, avisos, onde, titulo=True):
    if not isinstance(x, dict):
        return None
    y = {"t": _texto(x.get("t"), TITULO), "u": x.get("u") if isinstance(x.get("u"), str) and URL.fullmatch(x["u"]) and len(x["u"]) < 900 else "", "v": _texto(x.get("v"), 80),
         "h": x["h"] if isinstance(x.get("h"), str) and HORA.fullmatch(x["h"]) else "", "a": _texto(x.get("a"), 120), "c": x["c"] if re.fullmatch(r"@\w{1,30}", str(x.get("c") or "")) else "",
         "ctx": _texto(x.get("ctx"), 400), "x": [p for p in (_texto(p, TEXTO) for p in x.get("x") or []) if p]}
    if (titulo and not y["t"]) or not y["u"] or not y["v"] or (not titulo and not y["x"]):
        avisos.append(f"{onde}: saiu um item sem título, veículo ou endereço ({(x.get('t') or x.get('v') or '?')[:60]})")
        return None
    return {k: v for k, v in y.items() if v}


def conferir(d, hoje):
    """(a edição pronta para o site, os erros que a reprovam, os avisos)."""
    erros, avisos = [], []
    if not isinstance(d, dict):
        return None, ["o rascunho não é uma edição"], []
    itens = lambda l, onde, **k: [y for y in (_item(x, avisos, onde, **k) for x in l or []) if y]
    r = {"dia": d.get("dia") or "", "hora": d.get("hora") if re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(d.get("hora") or "")) else ""}
    if r["dia"] != hoje:
        erros.append(f"a edição é de {r['dia'] or 'data desconhecida'}, e hoje é {hoje}")
    if not r["hora"]:
        erros.append("sem a hora da edição")
    r["abre"] = (itens([d.get("abre")], "destaque") or [None])[0]
    if not r["abre"] or not r["abre"].get("x"):
        erros.append("sem o destaque do dia")
    r["segundos"] = itens(d.get("segundos"), "destaques")
    r["secoes"] = [{"id": s["id"], "t": _texto(s.get("t"), 60), "n": n} for s in d.get("secoes") or [] if re.fullmatch(r"[a-z][a-z-]{1,30}", str(s.get("id") or "")) and (n := itens(s.get("n"), s["id"]))]
    if len(r["secoes"]) < 2:
        erros.append("menos de duas seções")
    todas = [x for x in [r["abre"], *r["segundos"], *(x for s in r["secoes"] for x in s["n"])] if x]
    # o que o site diz ter é o que ele mostra: a conta é refeita aqui
    r["n"], r["veiculos"], dito = len(todas), len({x["v"] for x in todas}), d.get("n") or 0
    if r["n"] < max(MINIMO, .8 * dito):
        erros.append(f"{r['n']} notícias lidas, e a página diz ter {dito}")
    elif r["n"] != dito:
        avisos.append(f"{r['n']} notícias lidas, e a página diz ter {dito}")
    if sum(1 for x in todas if not x.get("x")) > .2 * len(todas):
        erros.append("muitas notícias sem resumo")
    t = d.get("tempo")
    if isinstance(t, dict) and all(isinstance(t.get(k), int) and -10 <= t[k] <= 50 for k in ("max", "min")):
        r["tempo"] = {"max": t["max"], "min": t["min"], "x": _texto(t.get("x"), 500)}
    r["mercado"] = [[_texto(a, 30), _texto(b, 30), _texto(c, 12), s if s in ("sobe", "cai") else ""] for a, b, c, s in (x for x in d.get("mercado") or [] if isinstance(x, list) and len(x) == 4) if a and re.search(r"\d", str(b))]
    for k in ("colunas", "substack", "ouvir"):
        r[k] = itens(d.get(k), k)
    r["posts"] = itens(d.get("posts"), "posts", titulo=False)
    r["agenda"] = [[_texto(a, 30), _texto(b, 400)] for a, b in (x for x in d.get("agenda") or [] if isinstance(x, list) and len(x) == 2) if a and b]
    r["agencias"] = [{"t": _texto(c.get("t"), 60), "n": n} for c in d.get("agencias") or [] if (n := itens(c.get("n"), "agências"))]
    for k in ("tempo", "mercado", "colunas", "agenda", "posts", "agencias"):
        if not r.get(k):
            avisos.append(f"sem {k}")
    return r, erros, avisos


def main():
    try:
        with open(sys.argv[1] if len(sys.argv) > 1 else RASCUNHO, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        print(f"REPROVADA: não li o rascunho ({e})")
        return 1
    r, erros, avisos = conferir(d, dt.datetime.now(FUSO).date().isoformat())
    for a in avisos:
        print(f"aviso: {a}")
    if erros:
        print("REPROVADA: " + "; ".join(erros))
        return 1
    print(f"certa: {r['dia']}, {r['hora']}, {r['n']} notícias de {r['veiculos']} veículos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
