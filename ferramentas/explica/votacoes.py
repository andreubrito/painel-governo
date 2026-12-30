"""O que estava em jogo na votação: monta a fonte do redator para os destaques e as emendas.

Uso:
  python -m ferramentas.explica.votacoes preparar [--ids ...] [--parte 1/3]   acha o texto votado e grava a fonte de cada uma
  python -m ferramentas.explica.votacoes contar                               quantas têm fonte, e de que tamanho

As outras votações (urgência, requerimento, texto principal, turnos, autoridade) não passam por aqui: o que o sim e o não
queriam dizer sai de regra fixa, em recortes/em_jogo.py. Também no destaque e na emenda o sentido do voto é regra, nunca do
redator: no destaque para votação em separado o sim mantém o trecho e o não retira; na emenda o sim inclui e o não
rejeita. O redator só diz o que o trecho faz.

Serviços: Câmara /proposicoes/{id}/relacionadas e /proposicoes/{id}; Senado /processo/documento, testados em 30/12/2026.
"""
import argparse
import glob
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RAIZ)
from coleta.http import baixar, em_paralelo  # noqa: E402
from ferramentas.explica.textos import PASTA, artigos, chave_txt, gravar, ler, limpar, parte_normativa, texto  # noqa: E402
from ferramentas.resumos.preparar import camara, candidatos, data_br, legivel, recortar, senado  # noqa: E402

API = "https://dadosabertos.camara.leg.br/api/v2"
MAXIMO = 6000           # caracteres do trecho votado; acima disso, vai o começo e a fonte avisa
# O que a Câmara põe em votação, do mais ao menos provável: subemenda substitutiva, substitutivo, emenda aglutinativa e
# parecer de Plenário, que traz o substitutivo no fim
DO_PLENARIO = {"SSP": 5, "SBT": 4, "EMA": 4, "EMS": 4, "PRLE": 3, "PEP": 3, "PRLP": 3, "PPP": 3, "PPR": 2, "PLV": 4, "PAR": 2}


def _guardado(nome, funcao):
    arq = os.path.join(PASTA, "votacoes", "api", nome + ".json")
    d = ler(arq)
    if d is None:
        d = funcao()
        if d is not None:
            gravar(arq, d)
    return d


def _dados(caminho):
    return _guardado(re.sub(r"\W+", "_", caminho).strip("_"), lambda: json.loads(baixar(API + caminho, tentativas=4, tempo=60))["dados"])


def _url_teor(idprop):
    return (_dados(f"/proposicoes/{idprop}") or {}).get("urlInteiroTeor")


def _metadados(chave):
    """As versões que mudancas.py já baixou; as que faltam (tipos sem resumo), baixa agora."""
    d = ler(os.path.join(PASTA, "api", chave + ".json"))
    if d:
        return d
    tipo, num, ano = chave.split("-")
    return _guardado("versoes_" + chave, lambda: {"cam": camara(tipo, num, ano) if tipo not in ("PRS", "PLS") else None, "sen": senado(tipo, num, ano)})


# ------------------------------------------------------------------ o que foi votado
# 5, 5º, 156-A, 30A, 3°-F e 359-M-A
_NUM = r"\d[\d.]*(?:\s?[ºo]\b|°)?(?:(?:\s?-)?[A-Z]{1,2}\b)?(?:-[A-Z]{1,2}\b)*"
_ARTS = re.compile(rf"\bart(?:igo)?s?\b\.?,?\s*({_NUM}(?:(?:\s*,\s*|\s+e\s+){_NUM})*)", re.I)
_CAPITULO = re.compile(r"\bcap[íi]tulo\s+([IVXLC]+|\d+)\b", re.I)
_LEIS = re.compile(r"(?:lei(?: complementar)?|decreto(?:-lei)?|mp|medida provis[óo]ria|constitui[çc][ãa]o)[^\d]{0,14}(\d{1,3}(?:\.\d{3})+|\d{3,5})", re.I)


def _n(x):
    """'156-A', '30A', '5º' e '359 -M-A' na mesma forma: 156-a, 30-a, 5, 359-m-a."""
    m = re.match(r"\s*(\d[\d.]*)\s?[º°ª]?(?:o\b)?((?:\s?-?\s?[A-Za-z]{1,2}\b)*)", x)
    if not m:
        return x.lower()
    letras = [y for y in re.findall(r"[A-Za-z]{1,2}", m[2])]
    if len(letras) == 1 and letras[0] in ("o", "a", "e"):
        letras = []
    return "-".join([m[1].replace(".", "")] + [y.lower() for y in letras])


def citados(frase):
    """Os artigos e as leis que a frase da votação cita, e a expressão entre aspas, quando é ela que se vota."""
    frase = re.sub(r"\(\s*(?:art\.? ?)?161[^)]*\)", " ", frase).replace("“", '"').replace("”", '"')
    arts = [_n(y) for x in _ARTS.findall(frase) for y in re.split(r"\s*,\s*|\s+e\s+", x) if y]
    cap = _CAPITULO.search(frase)
    return {"capitulo": cap[1].upper() if cap else None, "arts": list(dict.fromkeys(arts)), "leis": [x.replace(".", "") for x in _LEIS.findall(frase)],
            "aspas": [x.strip(" .,;") for x in re.findall(r'"([^"]{6,400})"', frase)], "cf": bool(re.search(r"constitui[çc][ãa]o federal|\bCF\b|da constitui[çc][ãa]o", frase, re.I))}


def _rot(x):
    m = re.search(r"\d[\d.]*[º°oª]?(?:-?[A-Z]{1,2}\b)*", x or "")
    return _n(m[0]) if m else ("unico" if x else None)


def acha_trecho(corpo, q):
    """(nota, artigos) que a frase da votação cita. Nota 3: artigo da lei dentro do artigo do projeto, ou a expressão entre
    aspas no artigo citado; 2: um artigo só, do projeto ou de lei que o projeto muda; 0: não achou."""
    if q["capitulo"] and not q["arts"]:
        return _acha_capitulo(corpo, q["capitulo"])
    A = artigos(corpo)
    if not A or not (q["arts"] or q["aspas"]):
        return 0, []
    asp = [chave_txt(a) for a in q["aspas"]]
    tem = lambda x: any(a and a in chave_txt(" ".join(x["unid"])) for a in asp)
    dentro = [x for x in A if x["dentro"] and _rot(x["rot"]) in q["arts"] and _rot(x["dentro"]) in q["arts"] and _rot(x["rot"]) != _rot(x["dentro"])]
    letra = [a for a in q["arts"] if "-" in a]      # "art. 7º-D": é ele que se vota, e não o art. 3º citado junto
    if letra:
        dentro = [x for x in dentro if _rot(x["rot"]) in letra]
    if dentro:
        return 3, dentro
    um = [x for x in A if _rot(x["rot"]) in (letra or q["arts"])]
    if asp and any(tem(x) for x in um or A):
        return 3, [x for x in um or A if tem(x)][:2]
    if not um:
        return 0, []
    lei = q["leis"] or q["cf"]
    if lei:   # cita artigo de outra lei: vale o que está dentro do artigo do projeto que muda essa lei
        tops = {x["rot"]: " ".join(x["unid"]).replace(".", "") for x in A if not x["dentro"]}
        certos = [x for x in um if x["dentro"] and (any(n in tops.get(x["dentro"], "") for n in q["leis"]) or q["cf"])]
        if certos:
            return 2, certos[:3]
    if len(q["arts"]) == 1 or not lei:
        certos = [x for x in um if not x["dentro"]] or (um if len(um) == 1 else [])
        if certos:
            # o artigo do projeto que muda uma lei traz junto os artigos dela
            rots = {x["rot"] for x in certos}
            return 2, certos + [x for x in A if x["dentro"] in rots]
    return (1, um[:1]) if len(um) == 1 else (0, [])


def _acha_capitulo(corpo, n):
    if n.isdigit():
        n = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"][min(int(n), 12)]
    m = re.search(rf"(?:^|\n)\s*CAP[ÍI]TULO\s+{n}\b(.*?)(?=\n\s*(?:CAP[ÍI]TULO|T[ÍI]TULO)\s+[IVXLC]+\b|\Z)", corpo, re.S | re.I)
    linhas = [re.sub(r"\s+", " ", x).strip() for x in re.split(r"\n(?=\s*(?:Art\.|§|Par[áa]grafo|[IVXLC]+ ?[-–]))", m[1])] if m else []
    return (2, [{"rot": f"Capítulo {n}", "dentro": None, "unid": [f"Capítulo {n}"] + [x for x in linhas if x]}]) if len(linhas) > 1 else (0, [])


def _corta(blocos):
    t = "\n".join((f"(dentro do {x['dentro']} do projeto)\n" if x["dentro"] and i == 0 else "") + "\n".join(x["unid"]) for i, x in enumerate(blocos))
    return (t, False) if len(t) <= MAXIMO else (t[:MAXIMO].rsplit(" ", 1)[0] + " [trecho cortado]", True)


def _aparta(blocos, frase):
    """Artigo comprido com o parágrafo ou o inciso citado: fica o caput e o que vem a partir do dispositivo votado."""
    if sum(len(u) for x in blocos for u in x["unid"]) <= MAXIMO:
        return blocos
    alvo = [("§ ?" + n) for n in re.findall(r"(?:§|par[áa]grafo)\s*(\d+)", frase, re.I)] or [n + " ?[-–—]" for n in re.findall(r"\binciso\s+([IVXLC]+)\b", frase)]
    if not alvo:
        return blocos
    saida = []
    for x in blocos:
        onde = [i for i, u in enumerate(x["unid"]) if re.match(r'"?\s*(?:' + "|".join(alvo) + r")(?!\d)", u)]
        saida.append(dict(x, unid=x["unid"][:1] + [u for i in onde for u in x["unid"][max(1, i):i + 14]]) if onde else x)
    return saida


# ------------------------------------------------------------------ Câmara
def _textos_votados(v, chave):
    """Os textos que podiam estar em votação naquele dia, do mais ao menos provável: [(descrição, data, url)]."""
    dia, api, r = v["data"], _metadados(chave), []
    if v["casa"] == "camara":
        raiz, saida = v["id"].split("-")[1], []
        for i in dict.fromkeys([raiz, str((api.get("cam") or {}).get("id") or raiz)]):
            for d in _dados(f"/proposicoes/{i}/relacionadas") or []:
                data = (d.get("dataApresentacao") or "")[:10]
                if d["siglaTipo"] in DO_PLENARIO and data and data <= dia:
                    saida.append((data, DO_PLENARIO[d["siglaTipo"]], d))
        saida.sort(key=lambda x: x[:2], reverse=True)
        r = [(f"{d['siglaTipo']} {d['numero']}", data, ("id", d["id"])) for data, _, d in saida[:12]]
    else:   # no Senado, o texto votado é o substitutivo do parecer mais novo ou, sem ele, o que veio da Câmara
        docs = [d for d in (api.get("sen") or {}).get("documentos") or [] if (d.get("data") or "9") <= dia
                and re.search(r"PARECER|RELATORIO|SUBSTITUTIVO|TEXTO", d.get("tipo") or "")]
        docs.sort(key=lambda d: d["data"], reverse=True)
        r = [(d["identificacao"] or d["tipo"], d["data"], ("url", d["url"])) for d in docs[:8]]
    tipo, num, ano = chave.split("-")
    vs = candidatos(tipo, api.get("cam"), api.get("sen"), num, ano)
    r += [(c["desc"], c["data"], ("url", c["url"])) for c in sorted(vs, key=lambda c: (c["data"] > dia, abs(_dias(c["data"], dia))))[:6]]
    for lado in ("cam", "sen"):
        u = (api.get(lado) or {}).get("url_teor")
        if u:
            r.append(("texto inicial", (api[lado].get("apresentacao") or "")[:10], ("url", u)))
    return r


def _aprovado_depois(v, chave):
    """O texto que a mesma Casa aprovou depois da votação: é onde o trecho mantido tem de estar."""
    tipo, num, ano = chave.split("-")
    api = _metadados(chave)
    casa = {"camara": "Câmara", "senado": "Senado"}[v["casa"]]
    vs = [c for c in candidatos(tipo, api.get("cam"), api.get("sen"), num, ano)
          if c["nivel"] >= 4 and 0 <= _dias(c["data"], v["data"]) <= 200 and (c["casa"] == casa or c["nivel"] == 5)]
    for c in sorted(vs, key=lambda c: (c["casa"] != casa, c["data"]))[:3]:
        corpo, _ = _le(("url", c["url"]))
        if corpo:
            return corpo
    return ""


def _dias(a, b):
    import datetime as dt
    try:
        return (dt.date.fromisoformat(a) - dt.date.fromisoformat(b)).days
    except ValueError:
        return 9999


def _le(ref):
    u = ref[1] if ref[0] == "url" else _url_teor(ref[1])
    if not u:
        return "", None
    t = texto(u)
    if not t or not legivel(t, 8):
        return "", u
    s = recortar(t, "substitutivo") if re.search(r"substitutiv", t[:200000], re.I) else ""
    return parte_normativa(s if s and legivel(s, 8) else t), u


def _esta_em(blocos, depois):
    """O trecho está no texto aprovado? Confere o maior artigo achado, dispositivo por dispositivo: a numeração pode mudar."""
    if not depois:
        return None
    alvo = chave_txt(depois)
    us = [chave_txt(re.sub(r"\(\.\.\.\)", " ", u)) for x in blocos for u in x["unid"]]
    us = [u for u in us if len(u) > 40]
    return sum(u[:120] in alvo for u in us) >= max(1, len(us) * 0.5) if us else None


def _dvs(v, chave, frase):
    """O artigo votado em separado. O trecho mantido tem de estar no texto que a Casa aprovou; se não está, a versão lida era
    outra, e vale a seguinte. Sem nenhuma confirmada, fica a melhor, marcada para conferir."""
    q, melhor = citados(frase), None
    mantido = v["s"] >= (v.get("min") or v["n"]) and v["s"] > v["n"]
    depois = _aprovado_depois(v, chave) if mantido else ""
    for ordem, (desc, data, ref) in enumerate(_textos_votados(v, chave)):
        corpo, u = _le(ref)
        if not corpo:
            continue
        nota, bl = acha_trecho(corpo, q)
        if not nota:
            continue
        bl = _aparta(bl, frase)
        ok = _esta_em(bl, depois)
        velho = desc != "texto inicial" and _dias(v["data"], data or "") > 400
        achado = ((ok is True, not velho, nota >= 2, -ordem), bl, (desc, data, u), nota, ok)
        if melhor is None or achado[0] > melhor[0]:
            melhor = achado
        if nota >= 2 and not velho and (ok or not depois):
            break
    if melhor is None:
        return None
    t, cortou = _corta(melhor[1])
    return {"trecho": t, "cortou": cortou, "de": melhor[2], "nota": melhor[3], "confere": melhor[4]}


_EMENDA = re.compile(r"\b(sub)?emenda(?P<agl> aglutinativa)?[^\d]{0,60}?(?P<n>\d[\d.]*)", re.I)


def _emenda(v, chave, frase):
    m = _EMENDA.search(re.sub(r"DTQ\s*\d+|\b[Aa]rt\.? ?\d+(?:-[A-Z])?", "", frase))
    if not m:
        return None
    n = m["n"].replace(".", "")
    tipos = ("EMA",) if m["agl"] else ("ERD",) if re.search(r"emendas? de reda", frase, re.I) else ("EMP", "EMC", "EMR", "EMA")
    api, achadas = _metadados(chave), []
    if v["casa"] == "camara":
        raiz = v["id"].split("-")[1]
        for i in dict.fromkeys([raiz, str((api.get("cam") or {}).get("id") or raiz)]):
            achadas += [(tipos.index(d["siglaTipo"]), f"{d['siglaTipo']} {n}", (d.get("dataApresentacao") or "")[:10], ("id", d["id"]))
                        for d in _dados(f"/proposicoes/{i}/relacionadas") or [] if d["siglaTipo"] in tipos and str(d["numero"]) == n]
    for d in (api.get("sen") or {}).get("documentos") or []:   # emenda à medida provisória ou de senador: está no Senado
        if re.match(rf"EMENDA {n}(?: |$)", d.get("identificacao") or ""):
            achadas.append((9, d["identificacao"], d.get("data") or "", ("url", d["url"])))
    achadas = sorted((a for a in achadas if not a[2] or a[2] <= v["data"]), key=lambda a: a[0])
    for _, desc, data, ref in achadas[:3]:
        u = ref[1] if ref[0] == "url" else _url_teor(ref[1])
        t = limpar(texto(u)) if u else ""
        if not t or not legivel(t, 5):
            continue
        j = re.search(r"\n\s*(?:JUSTIFICA(?:[ÇC][ÃA]O|TIVA)|Justifica(?:ção|tiva)[ \t]*[:.]?[ \t]*(?=\n))", t)
        corpo, just = (t[:j.start()], t[j.end():]) if j else (t, "")
        cortou = len(corpo) > MAXIMO
        return {"trecho": corpo[:MAXIMO].strip() + (" [trecho cortado]" if cortou else ""), "justifica": re.sub(r"\s+", " ", just[:1500]).strip(),
                "cortou": cortou, "de": (desc, data, u), "nota": 3, "confere": True}
    return None


# ------------------------------------------------------------------ comum
def frases():
    """{id: frase com que a Mesa abriu a votação}. Câmara: arquivo anual de votações; Senado: a descrição da própria votação."""
    import duckdb
    arq = os.path.join(RAIZ, "dados", "base", "camara", "votacoes.parquet")
    return {f"camara-{i}": f for i, f in duckdb.connect().execute(f"select id, ultimaAberturaVotacao_descricao from read_parquet('{arq}')").fetchall() if f}


def especie(frase):
    """"dvs" (o sim mantém o trecho), "emenda" (o sim inclui) ou None, quando a regra não serve (bloco de emendas, preferência)."""
    if re.match(r"\s*Vota[çc][ãa]o (?:nominal )?das? emendas\b", frase, re.I):
        return None
    if re.search(r"vota[çc][ãa]o em separado", frase, re.I):
        return "dvs"
    if re.search(r"\b(?:sub)?emenda\b", frase, re.I):
        return "emenda"
    return "dvs" if re.search(r"destacad[oa]s?\b", frase, re.I) else None


def preparar(v, frase):
    e, r = especie(frase), None
    if e and v.get("prop"):
        r = (_dvs if e == "dvs" else _emenda)(v, v["prop"], frase)
        # "Art. 5º da Emenda de Plenário nº 3", "§ 11 constante da Emenda nº 1": o pedaço está na emenda
    reg = {"id": v["id"], "prop": v["prop"], "data": v["data"], "especie": e, "frase": frase}
    if not r:
        return reg | {"erro": "sem regra" if not e else "trecho não achado"}
    res = ler(os.path.join(RAIZ, "textos", "resumos", v["prop"] + ".json"), {})
    linhas = [f"VOTAÇÃO: {v['id']}, {'Câmara' if v['casa'] == 'camara' else 'Senado'}, {data_br(v['data'])}, {v['rot']}",
              f"PROJETO (só para situar): {res.get('dica') or v.get('ementa')}",
              f"O QUE A MESA PÔS EM VOTAÇÃO: {frase}",
              f"TIPO: {'trecho do texto, votado em separado' if e == 'dvs' else 'emenda, que propõe mudar o texto'}",
              f"TEXTO LIDO: {r['de'][0]}, de {data_br(r['de'][1]) if r['de'][1] else 'data não informada'}", "",
              "TRECHO VOTADO:" if e == "dvs" else "TEXTO DA EMENDA:", r["trecho"]]
    if r.get("justifica"):
        linhas += ["", "JUSTIFICAÇÃO DO AUTOR DA EMENDA (só para entender; não repetir a opinião dele):", r["justifica"]]
    fonte = "\n".join(linhas)
    gravar(os.path.join(PASTA, "votacoes", "fontes", v["id"] + ".txt"), fonte)
    return reg | {"url": r["de"][2], "de": r["de"][0], "de_data": r["de"][1], "nota": r["nota"], "confere": r["confere"], "cortou": r["cortou"], "fonte_tam": len(fonte)}


def lista(arq=None):
    """As votações nominais com destaque ou emenda, da publicação (dados/recortes/votacoes.json)."""
    arq = arq or os.environ.get("EXPLICA_VOTACOES") or os.path.join(RAIZ, "dados", "recortes", "votacoes.json")
    fr = frases()
    return [(v, fr.get(v["id"]) or v["desc"]) for v in ler(arq)["votacoes"] if v["tp"] in ("destaque", "emenda", "outro")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("acao", choices=["preparar", "contar"])
    ap.add_argument("--ids", nargs="*")
    ap.add_argument("--parte", default="1/1")
    ap.add_argument("--de-novo", action="store_true")
    a = ap.parse_args()
    pasta = os.path.join(PASTA, "votacoes", "indice")
    if a.acao == "preparar":
        k, de = (int(x) for x in a.parte.split("/"))
        xs = [x for x in lista() if (not a.ids or x[0]["id"] in a.ids) and (a.de_novo or a.ids or not os.path.exists(os.path.join(pasta, x[0]["id"] + ".json")))][k - 1::de]

        def um(x):
            gravar(os.path.join(pasta, x[0]["id"] + ".json"), preparar(*x))
        for x, r in em_paralelo(um, xs, 6):
            if isinstance(r, Exception):
                print("falhou", x[0]["id"], type(r).__name__, str(r)[:160])
        print("prontas", len(xs))
    else:
        rs = [ler(f) for f in glob.glob(os.path.join(pasta, "*.json"))]
        ok = [r for r in rs if not r.get("erro")]
        tam = sorted(r["fonte_tam"] for r in ok)
        print(f"lidas {len(rs)}; com fonte {len(ok)}; sem regra {sum(r.get('erro') == 'sem regra' for r in rs)}; "
              f"trecho não achado {sum(r.get('erro') == 'trecho não achado' for r in rs)}; notas", {n: sum(r['nota'] == n for r in ok) for n in (3, 2, 1)},
              "; está no texto aprovado:", {str(n): sum(r['confere'] is n for r in ok) for n in (True, False, None)})
        if tam:
            print("fonte (caracteres): mediana", tam[len(tam) // 2], "p90", tam[int(len(tam) * .9)], "maior", tam[-1], "soma", sum(tam))


if __name__ == "__main__":
    main()
