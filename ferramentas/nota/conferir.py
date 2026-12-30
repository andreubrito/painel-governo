"""Confere a nota do dia contra os fatos que ela cita e a deixa na forma em que vai ao site.

Uso: python3 -m ferramentas.nota.conferir dados/nota/rascunho.json      (compara com dados/nota/fatos.json, deixado pelo preparar)
Sai com código 1 e a lista de problemas se reprovar. A mesma conferência roda de novo no GitHub, antes de publicar (receber.py).

A nota: {"dia": "AAAA-MM-DD", "frases": [{"t": "texto com [âncora](id-do-fato)", "f": ["id-do-fato", ...]}]}. O endereço da ligação nunca vem
de quem escreve: sai do fato. Número, data, quantidade por extenso, nome próprio e sigla só passam se estiverem nos fatos que a frase cita.
"""
import datetime as dt
import difflib
import json
import re
import sys

from ferramentas.resumos.conferir import EXCECOES, EXTENSO, LIVRES, PROIBIDAS, SIGLAS_LIVRES, confere_numero, numeros_da_fonte, sem_acento
from tratamento.manchetes import AGENCIAS

FRASES, TAMANHO, MENOR = 3, 380, 60
LINK = re.compile(r"\[([^\[\]()]+)\]\(([a-z0-9A-Z-]+)\)")
MESES = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
SEMANA = "segunda terça quarta quinta sexta sábado domingo".split()
_MES = "|".join(MESES)
_DIA_MES = re.compile(rf"(?<![\d.,])(\d{{1,2}})º?(?: de ({_MES})|/(\d{{1,2}})(?![\d.]))(?:(?: de |/)(\d{{4}}))?", re.I)
_SO_MES = re.compile(rf"(?<![\wÀ-ÿ])({_MES})(?![\wÀ-ÿ])(?: de (\d{{4}}))?", re.I)
_DIA_SEMANA = re.compile(r"(?<![\wÀ-ÿ])(segunda|terça|quarta|quinta|sexta)-feira|(?<![\wÀ-ÿ])(sábado|domingo)(?![\wÀ-ÿ])", re.I)
_SEMANA_DIA = re.compile(r"(?<![\wÀ-ÿ])(segunda|terça|quarta|quinta|sexta|sábado|domingo)(?:-feira)?,? \((\d{1,2})\)", re.I)
_RELATIVO = re.compile(r"(?<![\wÀ-ÿ])(hoje|ontem|anteontem|amanhã|depois de amanhã)(?![\wÀ-ÿ])", re.I)
RELATIVO = {"hoje": 0, "ontem": -1, "anteontem": -2, "amanhã": 1, "depois de amanhã": 2}
POR_EXTENSO = {x: str(i) for i, x in enumerate("dois três quatro cinco seis sete oito nove dez onze doze treze catorze quinze dezesseis dezessete dezoito dezenove vinte".split(), 2)} | {"duas": "2", "quatorze": "14"}
# o que a nota não diz: juízo, previsão, conta feita por quem escreve, assunto eleitoral e conversa sobre si mesma
FORA = [r"deve(?:m|rá|rão|ria|riam)?", r"pode(?:rá|rão|ria|riam) ", r"mais de", r"menos de", r"cerca de", r"quase", r"aproximadamente", r"em torno de", r"a maioria", r"vitória", r"derrota", r"crise", r"impasse",
        r"pressão", r"embate", r"disputa", r"surpre", r"infelizmente", r"felizmente", r"aliad", r"oposição", r"eleiç", r"eleitor", r"campanha", r"candidat", r"intelig[êe]ncia artificial", r"esta nota", r"segundo o painel",
        r"vale (?:lembrar|destacar|notar)", r"destaque", r"chama a atenção", r"em meio a", r"sinaliza", r"marco", r"avanço", r"retrocesso"]
COMECO = set("""a o as os um uma em no na nos nas ao aos com sem sob por para pelo pela pelos pelas ate desde entre apos antes depois durante enquanto quando se ja ainda tambem agora hoje ontem amanha so nao nenhum nenhuma
ha esta este estes estas esse essa seguem segue continua continuam falta faltam comeca comecam termina terminam acaba acabam vence vencem volta voltam entra entram toma tomam fica ficam virou viraram vira viram vai vao saiu sairam
foi foram cabe cada quem outro outra outros outras mais todos todas lei decreto projeto veto vetos congresso camara senado governo presidente ministros ministro""".split())


def datas_do_texto(texto, dia):
    """As datas escritas por extenso ou com barra num texto. Sem ano, vale o mais perto do dia da nota."""
    base, out = dt.date.fromisoformat(dia), []
    for m in _DIA_MES.finditer(texto):
        mes = MESES.index(m[2].lower()) + 1 if m[2] else int(m[3])
        anos = [int(m[4])] if m[4] else [base.year - 1, base.year, base.year + 1]
        perto = []
        for a in anos:
            try:
                perto.append(dt.date(a, mes, int(m[1])))
            except ValueError:
                pass
        out.append((m, min(perto, key=lambda d: abs((d - base).days)).isoformat() if perto else None))
    return out


def datas_da_agencia(texto, dia):
    """As datas no jeito das agências, "nesta terça-feira (29)": o dia do mês mais perto da nota, se cair naquele dia da semana."""
    base, out = dt.date.fromisoformat(dia), set()
    for m in _SEMANA_DIA.finditer(texto):
        perto = [d for n in range(-15, 16) if (d := base + dt.timedelta(days=n)).day == int(m[2]) and SEMANA[d.weekday()] == m[1].lower()]
        out |= {d.isoformat() for d in perto}
    return out


def visivel(t):
    return LINK.sub(r"\1", t)


def fonte_do(fato, textos):
    return " ".join(x for x in (fato["texto"], fato.get("faz"), fato.get("regra"), textos.get(fato["id"])) if x)


def conferir_frase(t, ids, fatos, textos, dia):
    erros, citados = [], [fatos[i] for i in ids]
    fonte = " ".join(fonte_do(f, textos) for f in citados)
    fonte_sa, v = sem_acento(fonte), visivel(t)
    datas = {d for f in citados for d in f["datas"]} | {d for f in citados for _, d in datas_do_texto(fonte_do(f, textos), dia) if d} | datas_da_agencia(fonte, dia)
    dias = {d: dt.date.fromisoformat(d) for d in datas}

    # datas: cada uma tem de ser a de um dos fatos citados
    resto, das_frases = v, datas_do_texto(v, dia)
    for m, d in das_frases:
        if d not in datas:
            erros.append(f"data '{m[0]}' não é de nenhum fato citado")
        antes = _DIA_SEMANA.search(v[max(0, m.start() - 20):m.start()])
        if antes and d and SEMANA[dt.date.fromisoformat(d).weekday()] != (antes[1] or antes[2]).lower():
            erros.append(f"'{antes[0]}' não é o dia da semana de {m[0]}")
    for m, _ in reversed(das_frases):
        resto = resto[:m.start()] + " " * len(m[0]) + resto[m.end():]
    for m in _SO_MES.finditer(resto):
        if not any(MESES[d.month - 1] == m[1].lower() and (not m[2] or int(m[2]) == d.year) for d in dias.values()) and sem_acento(m[0]) not in fonte_sa:
            erros.append(f"mês '{m[0]}' não é de nenhum fato citado")
        resto = resto[:m.start()] + " " * len(m[0]) + resto[m.end():]
    base = dt.date.fromisoformat(dia)
    for m in _RELATIVO.finditer(v):
        alvo = base + dt.timedelta(days=RELATIVO[m[1].lower()])
        if alvo.isoformat() not in datas:
            erros.append(f"'{m[0]}' seria {alvo:%d/%m/%Y}, que não é a data de nenhum fato citado")
    for m in _DIA_SEMANA.finditer(v):
        if not any(SEMANA[d.weekday()] == (m[1] or m[2]).lower() and abs((d - base).days) <= 7 for d in dias.values()):
            erros.append(f"'{m[0]}' não é o dia de nenhum fato citado nos sete dias em volta")

    # números, por algarismo e por extenso
    digitos, valores = numeros_da_fonte(fonte)
    for m in re.finditer(r"\d[\d.,]*\d|\d", resto):
        if not confere_numero(m[0], resto[m.end():], digitos, valores):
            erros.append(f"número '{m[0]}' não está nos fatos citados")
    for m in EXTENSO.finditer(v):
        p = m[0].lower()
        if not re.search(rf"(?<![a-z]){sem_acento(p)}(?![a-z])", fonte_sa) and POR_EXTENSO.get(p) not in digitos:
            erros.append(f"quantidade '{m[0]}' não está nos fatos citados (não conte itens)")

    # nomes e siglas
    siglas = set(re.findall(r"\b[A-ZÁÉÍÓÚÂÊÔÃÕÇ]{2,}\b", fonte))
    for i, w in enumerate(re.findall(r"\b[\wÀ-ÿ][\wÀ-ÿ-]*\b", v)):
        s = sem_acento(w)
        na_fonte = re.search(rf"(?<![a-z0-9]){re.escape(s)}", fonte_sa)
        if re.fullmatch(r"[A-ZÁÉÍÓÚÂÊÔÃÕÇ]{2,}s?", w):
            if w.rstrip("s") not in siglas | SIGLAS_LIVRES | {"SUS"} and w not in siglas:
                erros.append(f"sigla '{w}' não está nos fatos citados")
        elif i == 0:
            if s not in COMECO and s not in {sem_acento(x) for x in LIVRES} and not na_fonte:
                erros.append(f"a frase começa com '{w}', que não está nos fatos citados: comece com palavra comum ou com um nome do fato")
        elif w[0].isupper() and len(w) >= 3 and s not in {sem_acento(x) for x in LIVRES} and not na_fonte:
            erros.append(f"nome '{w}' não está nos fatos citados")

    # palavras fora do lugar. O que o próprio fato diz passa: o título de uma lei pode ter "eleitoral"
    baixo = v.lower()
    for e in EXCECOES:
        baixo = baixo.replace(e, " ")
    for p in [re.escape(p.strip()) for p in PROIBIDAS if p.strip()] + FORA:
        m = re.search((r"(?<![\wÀ-ÿ])" if p[0].isalpha() else "") + p + (r"(?![\wÀ-ÿ])" if p in ("marco", FORA[0]) else ""), baixo)
        if m and not (len(m[0]) > 3 and re.search(rf"(?<![a-z]){re.escape(sem_acento(m[0].strip()))}", fonte_sa)):
            erros.append(f"expressão fora do lugar: '{m[0].strip()}'")
    for q in re.findall(r"[“\"]([^”\"]+)[”\"]", v):
        if sem_acento(q.strip(" .,")) not in fonte_sa:
            erros.append(f"entre aspas só cabe o que está no fato, letra por letra: '{q}'")
    if re.search(r"[—–<>{}|*_#`]|https?:|www\.|\s[-]\s", v) or "  " in v or re.search(r"\s[,.;:]", v):
        erros.append("travessão, marca de formatação, endereço ou espaço sobrando")
    if not re.search(r"[.]$", v):
        erros.append("a frase não termina em ponto")
    return erros


def conferir(nota, doc, textos=None, ontem=None):
    """Lista de problemas; vazia, a nota pode ir ao site. `textos` são os começos das notícias citadas, por id do fato."""
    textos, fatos = textos or {}, {f["id"]: f for f in doc.get("fatos") or []}
    if not isinstance(nota, dict) or not isinstance(nota.get("frases"), list):
        return ["a nota não está no formato combinado"]
    if nota.get("dia") != doc.get("dia"):
        return [f"a nota é de {nota.get('dia')} e os fatos são de {doc.get('dia')}"]
    if not 1 <= len(nota["frases"]) <= FRASES:
        return [f"{len(nota['frases'])} frases (de 1 a {FRASES})"]
    erros, usados = [], []
    for n, fr in enumerate(nota["frases"], 1):
        if not isinstance(fr, dict) or not isinstance(fr.get("t"), str) or not isinstance(fr.get("f"), list) or not fr["f"]:
            erros.append(f"frase {n}: sem texto ou sem fato")
            continue
        fora = [i for i in fr["f"] if i not in fatos]
        ligados = LINK.findall(fr["t"])
        if fora:
            erros.append(f"frase {n}: fato que não existe: {', '.join(map(str, fora))}")
            continue
        usados += fr["f"]
        if not ligados:
            erros.append(f"frase {n}: sem ligação para a página que a comprova")
        for ancora, i in ligados:
            if i not in fr["f"]:
                erros.append(f"frase {n}: a ligação '{ancora}' aponta para {i}, que não está entre os fatos da frase")
            if not 3 <= len(ancora) <= 90 or ancora != ancora.strip():
                erros.append(f"frase {n}: ligação com tamanho fora do comum: '{ancora}'")
        if re.search(r"[\[\]]", visivel(fr["t"])):
            erros.append(f"frase {n}: ligação malfeita")
            continue
        erros += [f"frase {n}: {e}" for e in conferir_frase(fr["t"], fr["f"], fatos, textos, nota["dia"])]
    inteira = " ".join(visivel(f["t"]) for f in nota["frases"] if isinstance(f, dict) and isinstance(f.get("t"), str))
    if not MENOR <= len(inteira) <= TAMANHO:
        erros.append(f"{len(inteira)} caracteres (de {MENOR} a {TAMANHO})")
    if usados and all(fatos[i]["quadro"] for i in usados) and any(not f["quadro"] for f in fatos.values()):
        erros.append("a nota só repete o que o quadro Hoje já mostra logo abaixo: use ao menos um fato com quadro=false")
    antes = " ".join(p if isinstance(p, str) else p[0] for f in (ontem or {}).get("frases") or [] for p in f)
    if antes and ontem.get("dia") != nota["dia"] and difflib.SequenceMatcher(None, antes, inteira, autojunk=False).ratio() > 0.8:
        erros.append("é quase a mesma nota de " + ontem["dia"])
    return erros


def publicavel(nota, doc, hora):
    """A forma que o site lê: cada frase é uma lista de pedaços, texto ou [âncora, endereço]. O endereço sai do fato, e só do site ou de agência oficial."""
    fatos, frases = {f["id"]: f for f in doc["fatos"]}, []
    for fr in nota["frases"]:
        pedacos, i = [], 0
        for m in LINK.finditer(fr["t"]):
            url = fatos[m[2]]["url"]
            if not (re.match(r"/(?!/)", url) or url.startswith(tuple(AGENCIAS.values()))):
                raise ValueError(f"endereço fora do site e das agências: {url}")
            pedacos += [fr["t"][i:m.start()]] * (m.start() > i) + [[m[1], url]]
            i = m.end()
        frases.append(pedacos + [fr["t"][i:]] * (i < len(fr["t"])))
    return {"dia": nota["dia"], "hora": hora, "frases": frases}


def textos_das_noticias(nota, doc):
    """O começo de cada notícia que a nota cita, lido agora na página da agência."""
    from ferramentas.nota.noticias import agencia, texto
    citados = {i for f in nota.get("frases") or [] if isinstance(f, dict) for i in f.get("f") or []}
    return {f["id"]: texto(f["url"]) for f in doc.get("fatos") or [] if f["id"] in citados and agencia(f["url"])}


def ler(caminho):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except OSError:
        return None


def main(caminho="dados/nota/rascunho.json"):
    doc = ler("dados/nota/fatos.json")
    erros = conferir(ler(caminho), doc, {f["id"]: f["noticia"] for f in doc["fatos"] if f.get("noticia")}, ler("dados/nota/ontem.json"))
    print("\n".join(["REPROVADA"] + [f"- {e}" for e in erros]) if erros else "aprovada no teste automático")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
