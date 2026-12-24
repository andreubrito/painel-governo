"""Acentos e maiúsculas de nomes que a fonte manda sem acento e em maiúsculas (Portal da Transparência, Cidades, TSE).

A lista de acentos não é escrita à mão: sai das ementas da Câmara e dos resumos de discurso já coletados, que são texto
oficial com acento. A palavra só ganha acento quando ele aparece em pelo menos 90% dos usos dela nesses textos."""
import collections
import json
import os
import re
import unicodedata

PALAVRA = re.compile(r"[^\W\d_]+")
ROMANOS = {"ii", "iii", "iv", "vi", "vii", "viii", "ix", "xi", "xii", "xiii", "xiv", "xv"}
UFS = set("AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split())
ABREVIADAS = {"dr", "drs", "sr", "srs", "jr", "pr", "prf", "prfª", "st", "sgt", "cb", "cmte", "bpo", "vl", "jd", "pq", "ltda"}
# siglas com vogal, que se escrevem inteiras em maiúsculas. As que se leem como palavra ficam como estão: Samu, Apae, Cras
COM_VOGAL = {"aabb", "acm", "acs", "inss", "oab", "ong", "pac", "pco", "psol", "sos", "sus", "ubs", "upa", "uti"}

# deslizes de digitação da fonte: espaço antes do sinal ("São Paulo , a", "os destaques . Sim: 210") e sinal repetido ("Febre Zika..", "de 2019. . Sim: 461")
_ANTES_DO_SINAL = re.compile(r"(?<=[\w)\]”\"%]) +(?=[.,;](?:\s+(?![.,;])|\s*$))")
_REPETIDO = re.compile(r"(?<![.,;])(?<![.,;] )([.,;]) ?\1(?![.,;]| [.,;])")


def pontuacao(s):
    """O texto da fonte sem o espaço antes do ponto e da vírgula e sem o sinal repetido. Reticências ficam."""
    return _ANTES_DO_SINAL.sub("", _REPETIDO.sub(r"\1", s))


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _textos(base):
    p = os.path.join(base, "camara", "proposicoes.parquet")
    if os.path.exists(p):
        import duckdb
        for (e,) in duckdb.connect().execute("select ementa from read_parquet(?) where ementa is not null", [p]).fetchall():
            yield e
    p = os.path.join(base, "discursos", "senado.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            for x in json.load(f).values():
                for d in x.get("itens", []):
                    yield d.get("r") or ""


def vocabulario(base):
    """{palavra sem acento: palavra com acento}, em minúsculas."""
    usos = collections.defaultdict(collections.Counter)
    for t in _textos(base):
        if t.isupper():
            continue          # ementa inteira em maiúsculas costuma vir sem acento
        for w in PALAVRA.findall(t):
            w = w.lower()
            if len(w) > 2:
                usos[sem_acento(w)][w] += 1
    out = {}
    for k, c in usos.items():
        w, n = c.most_common(1)[0]
        if w != k and n >= 3 and n >= 0.9 * sum(c.values()):
            out[k] = w
    return out


def siglas(s):
    """Em nome já com iniciais maiúsculas: algarismos romanos (II), siglas (JHC, ACM) e a UF depois de barra ou hífen."""
    if not s:
        return s

    def ajusta(m):
        w = m.group(0)
        b = w.lower()
        if b in ROMANOS or b in COM_VOGAL or (2 <= len(b) <= 5 and b not in ABREVIADAS and not re.search(r"[aeiouyáéíóúâêôãõ]", b)):
            return w.upper()
        return w
    uf = lambda m: m.group(0).upper() if m.group(0).strip().upper() in UFS else m.group(0)
    return re.sub(r"(?<=[/-])[A-Za-z]{2}\b|(?<=[/-]) [A-Za-z]{2}$", uf, PALAVRA.sub(ajusta, s))


class Acentos:
    def __init__(self, base):
        self.voc = vocabulario(base)

    def texto(self, s):
        """Põe os acentos que faltam, sem mexer em maiúsculas nem em palavra que já tem acento."""
        if not s:
            return s

        def troca(m):
            w = m.group(0)
            a = self.voc.get(w.lower())
            if a is None:
                # terminações que em português sempre têm til
                if len(w) > 5 and w.endswith("cao"):
                    return w[:-3] + "ção"
                if len(w) > 6 and w.endswith("coes"):
                    return w[:-4] + "ções"
                return w
            return a.upper() if w.isupper() and len(w) > 1 else a[:1].upper() + a[1:] if w[:1].isupper() else a
        return PALAVRA.sub(troca, s)

    def nome(self, s):
        """Nome de entidade ou de obra já com iniciais maiúsculas: acentos, algarismos romanos e siglas."""
        return siglas(self.texto(s))
