"""Teste automático dos resumos: reprova número, sigla ou nome que não esteja na fonte.

Uso: python3 -m ferramentas.resumos.conferir dados/resumos/rascunhos/lote-01.json [...]
Sai com código 1 se algum resumo reprovar. A fonte de cada proposição é
dados/resumos/fontes/<chave>.txt (ver INSTRUCOES.md).
"""
import json
import os
import re
import sys
import unicodedata

FONTES = os.environ.get("RESUMOS_FONTES", "dados/resumos/fontes")
LIMITES = {"dica": (2, 300), "ficha": (4, 700)}
ESCALA = {"mil": 1e3, "milhão": 1e6, "milhões": 1e6, "bilhão": 1e9, "bilhões": 1e9, "trilhão": 1e12, "trilhões": 1e12}
PROIBIDAS = [
    "importante", "fundamental", "essencial", "histórico", "histórica", "polêmic", "crucial", "relevante",
    "inovador", "ambicios", "benéfic", "prejudic", "controvers", "acertad",
    "o governo defende", "a oposição", "base aliada", "governista", "deve ser aprovad", "deverá ser aprovad",
    "provavelmente", "promete", "espera-se", "é esperado", "você", "nós ", "!", "?",
]
# Usos descritivos de palavras proibidas, que não são juízo de valor ("ensino fundamental", "patrimônio histórico").
EXCECOES = [
    "ensino fundamental", "educação fundamental", "direito fundamental", "patrimônio histórico", "centro histórico",
    "sítio histórico", "acervo histórico", "conjunto histórico", "histórico escolar", "histórico de ", "histórico do ",
    "histórico da ", "relevante interesse", "preceito fundamental", "direitos fundamentais",
]
# Palavras com maiúscula que podem aparecer sem estar na fonte (nomes genéricos de instituições e atos).
LIVRES = {
    "câmara", "senado", "congresso", "nacional", "federal", "união", "brasil", "executivo", "legislativo",
    "judiciário", "presidente", "presidência", "república", "constituição", "lei", "leis", "código",
    "estado", "estados", "municípios", "distrito", "governo", "poder", "medida", "provisória", "projeto",
    "proposta", "emenda", "decreto", "orçamento", "deputados", "senadores", "tesouro", "previdência",
}
SIGLAS_LIVRES = {"MP", "MPS", "MPV", "PL", "PLP", "PEC", "PLN", "PDL", "PLV", "CF", "RS", "R"}
# Quantidade por extenso também é número: "três leis" só vale se a fonte diz "três" (contar itens não vale).
EXTENSO = re.compile(
    r"(?<![\wÀ-ÿ])(dois|duas|três|quatro|cinco|seis|sete|oito|nove|dez|onze|doze|treze|catorze|quatorze|quinze|"
    r"dezesseis|dezessete|dezoito|dezenove|vinte|trinta|quarenta|cinquenta|sessenta|setenta|oitenta|noventa|cem|"
    r"cento|duzentos|duzentas|trezentos|trezentas|quatrocentos|quinhentos|seiscentos|setecentos|oitocentos|"
    r"novecentos|dobro|triplo|metade)(?![\wÀ-ÿ])", re.I)


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


def valor(tok):
    """'11.012.000.000,00' -> 11012000000.0; '11,012' -> 11.012; '1.363' -> 1363.0."""
    t = tok.strip(".,")
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")
    try:
        return float(t)
    except ValueError:
        return None


def numeros_da_fonte(txt):
    toks = re.findall(r"\d[\d.,]*\d|\d", txt)
    digitos = {re.sub(r"\D", "", t).lstrip("0") or "0" for t in toks}
    valores = {v for v in (valor(t) for t in toks) if v is not None}
    return digitos, valores


def confere_numero(tok, depois, digitos, valores):
    d = re.sub(r"\D", "", tok).lstrip("0") or "0"
    if d in digitos:
        return True
    v = valor(tok)
    if v is None:
        return False
    if v in valores:
        return True
    m = re.match(r"\s*(mil|milhão|milhões|bilhão|bilhões|trilhão|trilhões)\b", depois)
    if m:
        # só conversão exata: "R$ 11,012 bilhões" vale para 11.012.000.000,00; arredondar não vale
        alvo = v * ESCALA[m.group(1)]
        return any(abs(alvo - s) < 0.005 for s in valores)
    return False


def frases(t):
    return [f for f in re.split(r"(?<=[.;:])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ])", t.strip()) if f]


def conferir_texto(campo, texto, fonte, digitos, valores, limite=None):
    """Erros do texto contra a fonte. limite = (frases, caracteres); sem ele, o do campo em LIMITES."""
    erros = []
    if texto is None:
        return erros
    maxf, maxc = limite or LIMITES[campo]
    if len(texto) > maxc:
        erros.append(f"{campo}: {len(texto)} caracteres (máximo {maxc})")
    if len(frases(texto)) > maxf:
        erros.append(f"{campo}: {len(frases(texto))} frases (máximo {maxf})")
    baixo = texto.lower()
    for e in EXCECOES:
        baixo = baixo.replace(e, " ")
    for p in PROIBIDAS:
        if (p in baixo) if not p[0].isalpha() else re.search(r"(?<![\wÀ-ÿ])" + re.escape(p), baixo):
            erros.append(f"{campo}: expressão proibida '{p.strip()}'")
    for m in re.finditer(r"\d[\d.,]*\d|\d", texto):
        if not confere_numero(m.group(), texto[m.end():], digitos, valores):
            erros.append(f"{campo}: número '{m.group()}' não está na fonte")
    fonte = re.sub(r"-\s*\n\s*|(?<=\w)-\s+", "-", fonte)  # palavra com hífen quebrada no fim da linha do PDF ("Centro- Oeste")
    fonte_sa = sem_acento(fonte)
    for m in EXTENSO.finditer(texto):
        if not re.search(r"(?<![a-z])" + sem_acento(m.group()) + r"(?![a-z])", fonte_sa):
            erros.append(f"{campo}: quantidade '{m.group()}' não está na fonte (não conte itens)")
    fonte_siglas = set(re.findall(r"\b[A-ZÁÉÍÓÚÂÊÔÃÕÇ]{2,}\b", fonte))
    for f in frases(texto):
        palavras = re.findall(r"\b[\wÀ-ÿ][\wÀ-ÿ-]*\b", f)
        for i, w in enumerate(palavras):
            if re.fullmatch(r"[A-ZÁÉÍÓÚÂÊÔÃÕÇ]{2,}s?", w):
                base = w[:-1] if w.endswith("s") and w[:-1].isupper() else w
                if base not in SIGLAS_LIVRES and base not in fonte_siglas and sem_acento(base) not in fonte_sa:
                    erros.append(f"{campo}: sigla '{w}' não está na fonte")
            elif i > 0 and w[0].isupper() and len(w) >= 3 and w.lower() not in LIVRES:
                if sem_acento(w) not in fonte_sa:
                    erros.append(f"{campo}: nome '{w}' não está na fonte")
    return erros


CABECALHO = re.compile(r"^(EMENTA OFICIAL|EMENTA DETALHADA \(Câmara\)|PALAVRAS-CHAVE \(Câmara\)|APELIDO OFICIAL[^:]*): (.*)$", re.M)


def so_na_ementa(texto, fonte):
    """Palavras do resumo (6 letras ou mais) que a fonte só traz na ementa, na ementa detalhada ou nas palavras-chave,
    e não no texto lido. Foi assim que o PL 5809/2025 virou "peixe ornamental": a ementa detalhada era a do projeto
    de 2003. Três ou mais viram aviso para conferir à mão; não reprovam, porque o texto lido vem cortado."""
    cab = " ".join(m.group(2) for m in CABECALHO.finditer(fonte))
    corpo = sem_acento(CABECALHO.sub(" ", fonte))
    if len(corpo) < 1500:   # sem texto lido (resumo da ementa): não há com o que comparar
        return []
    palavras = {sem_acento(w) for w in re.findall(r"[A-Za-zÀ-ÿ]{6,}", texto or "")}
    return sorted(w for w in palavras if w in sem_acento(cab) and not re.search(r"(?<![a-z])" + w[:-1], corpo))


def conferir_lote(caminho):
    lote = json.load(open(caminho, encoding="utf-8"))
    resultado = {}
    for r in lote:
        chave = r.get("chave")
        fp = os.path.join(FONTES, f"{chave}.txt")
        if not os.path.exists(fp):
            resultado[chave] = [f"fonte {fp} não encontrada"]
            continue
        fonte = open(fp, encoding="utf-8").read()
        digitos, valores = numeros_da_fonte(fonte)
        erros = []
        if r.get("dica") is None and r.get("ficha") is None:
            if not r.get("sem_base"):
                erros.append("sem texto e sem explicação em 'sem_base'")
        for campo in ("dica", "ficha"):
            erros += conferir_texto(campo, r.get(campo), fonte, digitos, valores)
        resultado[chave] = erros
        so = so_na_ementa(f"{r.get('dica') or ''} {r.get('ficha') or ''}", fonte)
        if len(so) >= 3:
            AVISOS[chave] = f"palavras só na ementa, não no texto lido: {', '.join(so)}"
    return resultado


AVISOS = {}


def main(args):
    ruim = 0
    for caminho in args:
        for chave, erros in conferir_lote(caminho).items():
            if erros:
                ruim += 1
                print(f"REPROVADO {chave}")
                for e in erros:
                    print(f"  - {e}")
        print(f"{caminho}: conferido")
    for chave, aviso in AVISOS.items():
        print(f"AVISO {chave}: {aviso} (não reprova; quem monta confere à mão)")
    print("tudo aprovado" if not ruim else f"{ruim} resumo(s) reprovado(s)")
    return 1 if ruim else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
