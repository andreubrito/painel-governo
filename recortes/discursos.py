"""Discursos de cada parlamentar e o tom deles em relação ao governo.

O registro de cada discurso vem das Casas (coleta/discursos.py). O tom vem de rótulos lidos fora do site
(ferramentas/tom): cada discurso lido recebe apoia, critica, misto, cita (cita o governo sem avaliar) ou
nao_trata, com um trecho literal do texto oficial; sem_consenso quando as duas leituras discordam e sem_texto
quando a Casa não publicou o texto. O site só conta os rótulos: nenhum número é escrito pela leitura.

Grava discursos/<pid>.json e devolve, por parlamentar, o resumo que vai na ficha e na página do partido.
"""
import html
import re
from collections import Counter, defaultdict

from tratamento.acentos import pontuacao

ROTULOS = ("apoia", "critica", "misto", "cita", "nao_trata")
AVALIAM = ("apoia", "critica", "misto")
MINIMO_AVALIAM = 5   # com menos discursos que avaliam o governo, a ficha mostra a contagem, sem a porcentagem
MINIMO_PARTIDO = 3   # média do partido só com ao menos 3 parlamentares com porcentagem


def trimestre(data):
    return f"{data[:4]}-{(int(data[5:7]) - 1) // 3 + 1}" if data and len(data) >= 7 else "?"


def _tipo(t):
    return (t[:1].upper() + t[1:].lower()) if t and t.isupper() else (t or "")


def _texto(t):
    """Texto da fonte com as entidades trocadas; o travessão do Windows (byte 0x96) chega como caractere de controle."""
    return pontuacao(re.sub("[\x80-\x9f]", lambda m: bytes([ord(m.group())]).decode("cp1252", "ignore"), html.unescape(t or "")))


def _fala(t):
    """Começo da fala. O discurso entregue por escrito às vezes chega como o arquivo do Word lido como texto: isso não se mostra."""
    return None if "[Content_Types].xml" in (t or "") else _texto(t)


def item(it, tom):
    """Linha da lista de discursos. O rótulo só vale se a data bate com a do registro oficial."""
    r = tom.get(it["k"])
    if r and r.get("d") and r["d"] != it.get("d"):
        r = None
    tipo, fase = _tipo(it.get("t")), it.get("f") or ""
    o = {"k": it["k"], "d": it.get("d"), "h": it.get("h"), "t": tipo,
         "f": fase if fase and fase.lower() != tipo.lower() and it["k"].startswith("C") else None,
         "r": _texto(it.get("r")), "a": None if it.get("r") else _fala(it.get("a")),   # começo da fala só sem resumo
         "u": it.get("u"), "v": it.get("v")}
    if r:
        o.update(tom=r["rotulo"], tr=r.get("trecho"), al=r.get("alvo"), nl=r.get("leituras"))
    return {c: v for c, v in o.items() if v not in (None, "", [])}


def apoio(c):
    """Apoio nos discursos que avaliam o governo: apoia vale 1, misto vale meio, critica vale 0."""
    av = sum(c.get(r, 0) for r in AVALIAM)
    return round(100 * (c.get("apoia", 0) + c.get("misto", 0) / 2) / av, 1) if av >= MINIMO_AVALIAM else None


def resumo(itens):
    c = Counter(x["tom"] for x in itens if x.get("tom"))
    lidos = [x for x in itens if x.get("tom") in ROTULOS]
    tri = defaultdict(Counter)
    for x in lidos:
        tri[trimestre(x["d"])][x["tom"]] += 1
    datas = [x["d"] for x in itens if x.get("tom")]
    return {"n": len(itens), "de": itens[0]["d"] if itens else None, "ate": itens[-1]["d"] if itens else None,
            "rotulados": sum(c.values()), "lidos": len(lidos), "cont": dict(c), "avaliam": sum(c.get(r, 0) for r in AVALIAM),
            "apoio": apoio(c), "lidos_de": min(datas) if datas else None, "lidos_ate": max(datas) if datas else None,
            "trimestres": [dict({"t": t}, **{r: tri[t][r] for r in ROTULOS if tri[t][r]}) for t in sorted(tri)]}


def media_partido(resumos):
    """Média do partido: a média simples das porcentagens dos parlamentares (cada um pesa igual)."""
    vals = [r["apoio"] for r in resumos if r and r.get("apoio") is not None]
    soma = Counter()
    for r in resumos:
        soma.update((r or {}).get("cont") or {})
    return {"media": round(sum(vals) / len(vals), 1) if len(vals) >= MINIMO_PARTIDO else None, "n": len(vals),
            "lidos": sum((r or {}).get("lidos", 0) for r in resumos), "cont": {k: soma[k] for k in ROTULOS + ("sem_consenso",) if soma[k]}}
