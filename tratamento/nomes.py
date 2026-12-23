"""Comparar nomes de pessoas entre fontes que os escrevem de modo diferente (registro do TSE, cadastro, diário oficial, site).

O erro caro é dizer que dois nomes são a mesma pessoa quando não são: sobrenomes de família se repetem na mesma cidade.
Por isso o primeiro nome precisa bater, ou então quase todos os outros.
"""
import difflib
import re
import unicodedata

LIGACAO = {"DE", "DA", "DO", "DOS", "DAS", "E", "D", "DR", "DRA"}
PARENTESCO = {"JUNIOR", "JR", "FILHO", "NETO", "SOBRINHO", "SEGUNDO"}
# Tratamentos e nomes comuns demais para identificar alguém sozinhos
COMUNS = {"DR", "DRA", "PROF", "PROFESSOR", "PROFESSORA", "PREFEITO", "PREFEITA", "DELEGADO", "DELEGADA", "PASTOR", "DOUTOR", "DOUTORA", "SILVA", "SANTOS",
          "SOUZA", "SOUSA", "OLIVEIRA", "JOSE", "MARIA", "JOAO", "ANTONIO", "FRANCISCO", "CARLOS", "LUIZ", "PAULO"}


def simples(s):
    """Texto sem acento, em maiúsculas, só com letras e números separados por um espaço."""
    s = unicodedata.normalize("NFD", (s or "").upper()).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9]+", " ", s).strip()


def partes(s):
    return [t for t in simples(s).split() if t not in LIGACAO and t not in PARENTESCO and not t.isdigit()]


def _som(t):
    """Grafias que variam no mesmo nome: Luiz e Luís, Thiago e Tiago, Wagner e Vagner, Izac e Isaac."""
    for a, b in (("PH", "F"), ("TH", "T"), ("Z", "S"), ("Y", "I"), ("W", "V"), ("K", "C")):
        t = t.replace(a, b)
    return re.sub(r"(.)\1", r"\1", t)


def _casa(x, y):
    """Duas palavras do mesmo lugar do nome: iguais, uma inicial da outra ou com uma letra trocada."""
    if len(x) == 1 or len(y) == 1:
        return x[0] == y[0]
    return x == y or (min(len(x), len(y)) >= 5 and difflib.SequenceMatcher(None, x, y).ratio() >= 0.8)


def mesma_pessoa(a, b):
    """True se os dois nomes completos são da mesma pessoa, com folga para abreviação, sobrenome a menos e erro de digitação."""
    pa, pb = [_som(t) for t in partes(a)], [_som(t) for t in partes(b)]
    if not pa or not pb:
        return False
    sa, sb = set(pa), set(pb)
    if sa == sb or "".join(pa) == "".join(pb):      # o cadastro às vezes cola dois nomes
        return True
    comuns, menor = len(sa & sb), min(len(sa), len(sb))
    if pa[0] == pb[0] and comuns >= 2 and comuns >= menor - 1:
        return True
    if comuns >= 3 and comuns >= menor - 1 and max(len(sa), len(sb)) - comuns <= 2:
        return True
    if len(pa) == len(pb) >= 3 and pa[0] == pb[0] and comuns >= 2 and all(_casa(x, y) for x, y in zip(pa, pb)):
        return True
    if difflib.SequenceMatcher(None, pa[0], pb[0]).ratio() < 0.75:
        return False
    return difflib.SequenceMatcher(None, "".join(pa), "".join(pb)).ratio() >= 0.88


def consertar(nome, conhecidos):
    """Há serviço público que perde as letras acentuadas ("JO¿O"). Cada palavra furada vira a palavra dos nomes conhecidos do
    município que cabe nela; sem nenhuma, o furo some."""
    if "¿" not in (nome or "") and "\ufffd" not in (nome or ""):
        return nome
    palavras = {t for c in conhecidos if c for t in simples(c).split()}
    saida = []
    for t in re.sub("\ufffd", "¿", nome).upper().split():
        if "¿" in t:
            molde = re.compile(".".join(re.escape(simples(x)) for x in t.split("¿")))
            t = next((q for q in sorted(palavras) if molde.fullmatch(q)), t.replace("¿", ""))
        saida.append(t)
    return " ".join(saida)


def citada(palavras, nome, urna, municipio=""):
    """True se um trecho curto (lista de palavras em ordem, sem acento) cita a pessoa pelo nome de urna inteiro ou pelo
    primeiro nome mais um sobrenome próprio. O nome do município não conta: "Santa Helena" não é a prefeita Helena."""
    cidade = set(simples(municipio).split())
    tem = set(palavras)
    ur = [t for t in simples(urna).split() if t not in LIGACAO]
    if ur and all(t in tem for t in ur) and any(t not in COMUNS and t not in cidade for t in ur):
        texto = " " + " ".join(t for t in palavras if t not in LIGACAO) + " "
        if len(ur) == 1 or f" {' '.join(ur)} " in texto:
            return True
    pn = partes(nome)
    if len(pn) < 2 or pn[0] not in tem:
        return False
    outros = [t for t in pn[1:] if t in tem and t not in cidade and len(t) > 2]
    return any(t not in COMUNS for t in outros) or len(outros) >= 2
