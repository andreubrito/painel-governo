"""Leitura dos textos oficiais do Congresso: baixa com cache, limpa, separa em artigos e compara duas versões.

É a base das duas ferramentas desta pasta: o que mudou no projeto (mudancas.py) e o que estava em jogo na votação
(votacoes.py). Nada aqui usa IA: a comparação entre duas versões é feita por programa, artigo por artigo, e o redator
só recebe o que mudou.
"""
import hashlib
import json
import os
import re
import time
import unicodedata

from ferramentas.resumos.preparar import legivel, recortar, texto_pdf

PASTA = os.environ.get("EXPLICA_DADOS", "dados/explica")


def gravar(caminho, obj):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho + ".tmp", "w", encoding="utf-8") as f:
        f.write(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, indent=1))
    os.replace(caminho + ".tmp", caminho)


def ler(caminho, padrao=None):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return padrao


def texto(url):
    """Texto de um documento oficial, guardado em dados/explica/textos. Vazio se o documento não abre."""
    arq = os.path.join(PASTA, "textos", hashlib.sha1(url.encode()).hexdigest()[:20] + ".txt")
    if os.path.exists(arq):
        with open(arq, encoding="utf-8") as f:
            return f.read()
    vazio = arq[:-4] + ".vazio"   # o que não abriu é tentado de novo no dia seguinte, e não a cada leitura
    if os.path.exists(vazio) and time.time() - os.path.getmtime(vazio) < 86400:
        return ""
    t = texto_pdf(url)
    gravar(arq if t else vazio, t or "não abriu")
    return t


# ------------------------------------------------------------------ limpeza
# Carimbos, cabeçalhos e rodapés que a Câmara e o Senado põem em cada página e que não são do texto.
_LIXO = re.compile(
    r"^\s*(?:\*[A-Z]{2}\d{6,}\*?.*|Apresenta[çc][ãa]o: .*|.*=>\s*(?:PL|PLP|PEC|MPV|PDL|PLN|PRC|PLV).*|(?:C[ÂA]MARA DOS DEPUTADOS|SENADO FEDERAL|CONGRESSO NACIONAL)|"
    r"(?:\d+ )?Autenticado Eletronicamente, ap[óo]s confer[êe]ncia.*|.*aspose-convert\S*\.tmp.*|\w*\.tmp|Gabinete d.*|LexEdit|\d{1,4}|\d{7,8}|Data do Documento: ?\d.*|P[áa]gina \d+.*|Para verificar a? ?assinatura.*|Assinado (?:eletronicamente|por chancela).*|Avulso d[oa] .*|"
    r"\(?[A-Z]{2,5} ?n\.? ?\d+(?:/\d{4})?\)?|Infoleg.*|.*infoleg-autenticidade.*|.*sdleg-getter.*|.*prop_mostrarintegra.*|.*CodArquivoTeor.*|"
    r"Barcode.*|SF[/ ]?\d{5}\.\d{5}-\d{2}.*|.*Pra[çc]a dos Tr[êe]s Poderes.*|Tel(?:efone|s?)?[.:].*|e-?mail:.*)\s*$", re.I)
# O título que encerra a parte normativa vem sozinho na linha e com inicial maiúscula: "justificativa", no meio de um artigo que
# quebrou de linha, não encerra nada.
_FIM = re.compile(r"\n\s*(?:(?-i:JUSTIFICA[ÇCT][^\n]{0,40}|Justifica(?:ção|cao|tivas?)[ \t]*[:.]?[ \t]*|EXPOSI[ÇC][ÃA]O DE MOTIVOS[^\n]{0,40}|Exposição de [Mm]otivos[ \t]*|"
                  r"LEGISLA[ÇC][ÃA]O CITADA[^\n]{0,40}|Legislação [Cc]itada[ \t]*)(?=\n|$)|Sala d(?:as?|e) (?:Sess|Comiss|Reuni)[^\n]*|"
                  r"C[ÂA]MARA DOS DEPUTADOS, (?:em )?\d|(?-i:C[ÂA]MARA DOS DEPUTADOS), ?(?:em |na data d|de |\d)|Senado Federal, em \d|Congresso Nacional, em \d|"
                  r"Bras[íi]lia, ?(?:\d|na data d|de +de |\s*(?-i:EXM|EMI?|aspose|PL-CR[ÉE]D)\b|\s*$)|(?-i:EXM|EMI?) n[ºo°] ?\d+/\d{4})", re.I)
_INICIO = re.compile(r"(?i)(?:o congresso nacional|a c[âa]mara dos deputados|o senado federal)\s+(?:decreta|resolve|promulga)\s*:?|"
                     r"(?:com for[çc]a de lei|adota a seguinte medida provis[óo]ria)[^\n]*:?|promulgam a seguinte emenda[^\n]*:?")


def limpar(txt):
    linhas = [l.strip() for l in txt.split("\n") if not _LIXO.match(l)]
    txt = "\n".join(linhas)
    txt = re.sub(r"[“”„«»]", '"', txt).replace("’", "'").replace("‘", "'")
    txt = re.sub(r"\.{4,}", " (...) ", txt)
    txt = re.sub(r"(?:\(\.\.\.\)\s*){2,}", "(...) ", txt)
    return re.sub(r"[ \t]+", " ", txt)


def parte_normativa(txt):
    """Do "decreta" até a assinatura: sem relatório, voto, justificação nem anexo de legislação citada."""
    txt = limpar(txt)
    m = None
    for x in _INICIO.finditer(txt):   # o último "decreta" que ainda tem artigo 1º depois dele
        if re.search(r"\bArt(?:igo)?\.? ?(?:1(?!\d)|[úu]nico)", txt[x.end():x.end() + 600], re.I):
            m = x
            break
    corpo = txt[m.end():] if m else txt
    if not m:
        a = re.search(r"(?:^|\n)\s*(?-i:A(?:rt(?:igo)?|RT(?:IGO)?))\.? ?(?:1(?!\d)|[úu]nico)", corpo, re.I)
        corpo = corpo[a.start():] if a else corpo
    f = _FIM.search(corpo)
    return (corpo[:f.start()] if f else corpo).strip()


def valores_do_anexo(txt):
    """Os números das tabelas do anexo, que nem sempre vêm antes da assinatura: servem só para saber se a tabela mudou."""
    txt = limpar(txt)
    a = re.search(r"\n\s*ANEXO\b", txt)
    if not a:
        return None
    corpo = txt[a.start():]
    f = re.search(r"\n\s*(?:JUSTIFICA[ÇCT]|EXPOSI[ÇC][ÃA]O DE MOTIVOS|LEGISLA[ÇC][ÃA]O CITADA|(?:EXM|EMI?) n[ºo°])", corpo)
    return sorted(re.findall(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+,\d+", corpo[:f.start()] if f else corpo))


# ------------------------------------------------------------------ artigos
# Só com inicial maiúscula: "art. 2º desta Lei" no começo da linha é citação que quebrou de linha, não artigo
_ART = re.compile(r'(?:^|\n)\s*(?P<asp>"?)\s*(?P<art>(?-i:A(?:rt(?:igo)?|RT(?:IGO)?))\.? ?(?P<n>\d[\d.]*(?:-[A-Z]{1,2})*|[úu]nico)[º°oª]?(?:-[A-Z]{1,2}\b)?)', re.I)
_UNID = re.compile(r'\n\s*(?="?(?:§ ?\d+|Par[áa]grafo [úu]nico|[IVXLC]{1,7}(?:-[A-Z])? ?[-–—]|[a-z]\) |ANEXO|CAP[ÍI]TULO|SE[ÇC][ÃA]O|T[ÍI]TULO))')


def artigos(corpo):
    """Lista de {rot, dentro, txt}: os artigos do projeto e, entre aspas, os das leis que ele muda ("dentro" é o artigo do
    projeto que os traz). O texto vem numa linha só por dispositivo (caput, parágrafo, inciso, alínea)."""
    ms, saida, fora, ult = list(_ART.finditer(corpo)), [], None, 0
    for i, m in enumerate(ms):
        fim = ms[i + 1].start() if i + 1 < len(ms) else len(corpo)
        t = corpo[m.start():fim].strip()
        n = re.sub(r"\D", "", m["n"].split("-")[0])
        # artigo do projeto: sem aspas e na sequência; o de outra lei costuma vir entre aspas ou fora da sequência
        do_projeto = not m["asp"] and (m["n"].lower().startswith(("ú", "u")) or (n.isdigit() and int(n) == ult + 1 and "-" not in m["n"]))
        if do_projeto:
            ult = int(n) if n.isdigit() else ult
            fora = re.sub(r"\s+", " ", m["art"]).strip()
        unid = [re.sub(r"\s+", " ", u).strip() for u in _UNID.split("\n" + t) if u.strip()]
        saida.append({"rot": re.sub(r"\s+", " ", m["art"]).strip(), "dentro": None if do_projeto else fora, "unid": unid})
    return saida


# ------------------------------------------------------------------ comparação
def chave_txt(t):
    """O texto sem acento, caixa, pontuação nem numeração do próprio dispositivo: renumerar não é mudar."""
    t = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn").lower()
    t = re.sub(r'^"?\s*(?:art(?:igo)?\.? ?[\d.]+(?:-[a-z]{1,2})*[ºo°]?|§ ?\d+[ºo°]?(?:-[a-z])?|[ivxlc]{1,7}(?:-[a-z])? ?[-–—]|[a-z]\))', " ", t)
    return " ".join(re.findall(r"[a-z0-9%$]+", t.replace("(nr)", " ")))


def _gramas(t):
    p = t.split()
    return set(zip(p, p[1:])) if len(p) > 1 else {(t, "")}


def parecenca(a, b):
    """0 a 1: pares de palavras em comum, sobre o total dos dois."""
    ga, gb = _gramas(a), _gramas(b)
    return 2 * len(ga & gb) / (len(ga) + len(gb)) if ga or gb else 1.0


def _casar(A, B, minimo):
    """Pares (i, j) mais parecidos entre duas listas de textos, um para um, do mais parecido para o menos."""
    ga, gb = [_gramas(x) for x in A], [_gramas(x) for x in B]
    onde = {}
    for j, g in enumerate(gb):
        for x in g:
            onde.setdefault(x, []).append(j)
    notas = []
    for i, g in enumerate(ga):
        comum = {}
        for x in g:
            js = onde.get(x, ())
            if len(js) < 200:
                for j in js:
                    comum[j] = comum.get(j, 0) + 1
        for j, c in comum.items():
            n = 2 * c / (len(g) + len(gb[j]))
            if n >= minimo:
                notas.append((n, -abs(i - j), i, j))
    notas.sort(reverse=True)
    ui, uj, pares = set(), set(), {}
    for n, _, i, j in notas:
        if i not in ui and j not in uj:
            ui.add(i)
            uj.add(j)
            pares[j] = (i, n)
    return pares


# Palavras de fórmula: trocar uma por outra ("É aprovado o ato constante da" por "Fica aprovado o ato previsto na") não muda o
# conteúdo. As que mudam (não, salvo, poderá, deverá, será, vedado, autorizado) ficam de fora desta lista de propósito.
_NEUTRAS = set("""a o as os um uma uns umas de do da dos das em no na nos nas ao aos pelo pela pelos pelas por para com e que se sua seu suas seus este esta estes
    estas esse essa isso ha foi fica ficam sao ser constante constantes previsto prevista previstos previstas localizado localizada situado situada realizado realizada
    denominado denominada referido referida seguinte seguintes redacao vigorar vigora passa passam acrescido acrescida nr caput art artigo lei projeto anualmente
    conferido conferida concedido concedida instituido instituida reconhecido reconhecida declarado declarada nacional brasil brasileiro brasileira
    ministerio ciencia tecnologia inovacoes comunicacoes comunicacao portaria decreto municipio estado federativa republica termos comemorado comemorada celebrado
    celebrada data qual como nº n o""".split())
_OBJETO = re.compile(r"^(?:esta|este|a presente|o presente) (?:lei|decreto|resolucao|medida|emenda)\b(?: \w+){0,3} (?:altera|dispoe|institui|cria|estabelece|acrescenta|"
                     r"autoriza|regulamenta|modifica|inclui|trata|define|visa|tem por|fixa|reconhece|declara|confere|denomina|insere|assegura|garante|disciplina|regula)")


def so_redacao(a, b):
    """As duas versões dizem o mesmo com palavras de fórmula trocadas? Rigorosa: sobrou uma palavra de conteúdo ou um número
    diferente, já é mudança e vai ao redator."""
    def nucleo(t):
        return sorted(w[:6] for w in set(re.sub(r"(?<=\d)[.,](?=\d)", "", chave_txt(re.sub(r"(?<=\d)\.\s?(?=\d{3})", "", t))).split())
                      if w not in _NEUTRAS and not re.fullmatch(r"0+", w) and len(w.lstrip("0")) > 0)
    na, nb = nucleo(a), nucleo(b)
    return [w.lstrip("0") for w in na] == [w.lstrip("0") for w in nb]


_FORMULA = re.compile(r"^(?:esta lei|este decreto|esta resolucao|esta lei complementar|esta emenda|esta medida provisoria)\b.{0,60}\bentra em vigor\b", re.I)


def comparar(antes, depois):
    """O que mudou de uma versão para a outra: {novos, tirados, mudados, iguais}. Compara os artigos pelo conteúdo, não pelo
    número, e dentro do artigo que mudou mostra só os dispositivos diferentes."""
    A, B = artigos(antes), artigos(depois)
    ta, tb = [chave_txt(" ".join(chave_txt(u) for u in x["unid"])) for x in A], [chave_txt(" ".join(chave_txt(u) for u in x["unid"])) for x in B]
    pares = _casar(ta, tb, 0.34)
    r = {"novos": [], "tirados": [], "mudados": [], "iguais": 0, "n_antes": len(A), "n_depois": len(B)}
    usados = set()
    for j, b in enumerate(B):
        if j not in pares:
            r["novos"].append(b)
            continue
        i, _ = pares[j]
        usados.add(i)
        if ta[i] == tb[j]:
            r["iguais"] += 1
            continue
        ua, ub = A[i]["unid"], b["unid"]
        ka, kb = [chave_txt(x) for x in ua], [chave_txt(x) for x in ub]
        dif, sa, resto = [], set(), []
        livres = {}
        for x, k in enumerate(ka):
            livres.setdefault(k, []).append(x)
        for y, k in enumerate(kb):
            if livres.get(k):
                sa.add(livres[k].pop(0))
            else:
                resto.append(y)
        falta = [x for x in range(len(ua)) if x not in sa]
        p2 = _casar([ka[x] for x in falta], [kb[y] for y in resto], 0.3)
        for q, y in enumerate(resto):
            if q in p2:
                dif.append(("mudou", ua[falta[p2[q][0]]], ub[y]))
            elif kb[y]:
                dif.append(("entrou", None, ub[y]))
        dif = [d for d in dif if d[0] != "mudou" or not so_redacao(d[1], d[2])]
        com = {falta[v[0]] for v in p2.values()}
        dif += [("saiu", ua[x], None) for x in falta if x not in com and ka[x]]
        if dif:
            r["mudados"].append({"rot": b["rot"], "dentro": b["dentro"], "era": A[i]["rot"], "caput": ub[0], "dif": dif})
        else:
            r["iguais"] += 1
    r["tirados"] = [a for i, a in enumerate(A) if i not in usados and ta[i]]
    return r


def tamanho(r):
    """Caracteres do que mudou: mede quanto o redator vai ler."""
    return sum(len(u) for x in r["novos"] + r["tirados"] for u in x["unid"]) + sum(len(a or "") + len(b or "") for x in r["mudados"] for _, a, b in x["dif"])


def so_formula(r):
    """Só mudou a cláusula de vigência, o artigo que anuncia o objeto da lei ou nada."""
    return all(_OBJETO.match(chave_txt(x["caput"])) and not x["dentro"] for x in r["mudados"]) and all(_FORMULA.match(chave_txt(" ".join(x["unid"]))) for x in r["novos"] + r["tirados"])
