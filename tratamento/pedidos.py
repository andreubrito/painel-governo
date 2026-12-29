"""Pedidos de convocação de ministro, na Câmara e no Senado: o assunto de cada um e em que situação parou.

As duas Casas escrevem a situação de muitas formas: na Câmara são quase quinhentos despachos diferentes em 1.253 pedidos (29/12/2026), e no
Senado, treze situações. Aqui elas viram oito. A Câmara guarda só a última: um pedido aprovado e depois arquivado aparece como arquivado, e por
isso a página não soma quantos foram aprovados. O texto oficial vai junto no CSV.
"""
import difflib
import re
import unicodedata

from .modelo import chave_busca, partido, sem_acento

SITUACOES = {"espera": "À espera", "aprovado": "Aprovado", "convite": "Aprovado como convite", "realizado": "Reunião realizada",
             "arquivado": "Arquivado", "prejudicado": "Prejudicado", "retirado": "Retirado ou devolvido", "rejeitado": "Rejeitado"}


def _casado(s):
    """O texto sem acento e em minúsculas, letra por letra: a posição de um trecho nele é a mesma no original."""
    return "".join(unicodedata.normalize("NFD", c)[0] for c in s).lower()


# o que vem depois disto é o assunto do pedido, na ordem de preferência
_SOBRE = [re.compile(x) for x in (
    r"\b(?:sobre|acerca d[aeo]s?|a respeito d[aeo]s?|a proposito d[aeo]s?|referentes? (?:ao?s?|a)|relativ[oa]s? (?:ao?s?|a)|relacionad[oa]s? (?:ao?s?|a|com)|"
    r"quanto (?:ao?s?|a)|em face d[aeo]s?|diante d[aeo]s?|(?:em|com) relacao (?:ao?s?|a)|relativamente (?:ao?s?|a)|no que (?:tange|diz respeito|se refere) (?:ao?s?|a)|"
    r"em (?:razao|virtude|funcao|decorrencia) d[aeo]s?|a respeito(?: que)?)\s+",
    r"\b(?:com (?:o )?(?:objetivo|intuito|fim|proposito|finalidade) de|a fim de(?: que)?|afim de|visando|para que|para)\s+"
    r"(?!comparec|que comparec|a esta|prestar depoimento|(?:que )?(?:prest\w+|apresent\w+|dar|de) (?:os )?(?:devidos )?(?:esclarecimentos|informacoes|explicacoes)\b|(?:prestar )?esclarecimentos\W*$)",
    r"\b(?:esclarecimentos|informacoes|explicacoes) (?:d[aeo]s?|pel[ao]s?)\s+|\bpor (?=(?:suas?|seus?|supost[oa]s?|ter|haver)\b)",
    r"\bprest\w+ (?:os )?(?:devidos )?(?:esclarecimentos|informacoes|explicacoes),?\s+(?!nesta|neste|perante|junto|a esta|no plenario)")]


def assunto(ementa):
    """O que o pedido quer saber, sem a abertura que se repete em todos ("Requer a convocação do Ministro da Saúde para prestar esclarecimentos
    sobre"). Quando a ementa não diz o assunto, volta vazio, e a página mostra a ementa como está."""
    e = re.sub(r"\s+", " ", re.split(r"\bNOVA EMENTA\b", ementa or "")[0]).strip()      # a Câmara acrescenta a nova no fim da antiga
    t = _casado(e)
    c = max(t.find("convoca"), 0)
    for r in _SOBRE:
        for m in r.finditer(t, c):
            resto = re.sub(r"^(?:sobre|acerca d[aeo]s?|quanto (?:ao?s?|à|às))\s+", "", e[m.end():].strip(" .,;:"), flags=re.I)
            if len(resto) > 15:
                for a, f in ('""', "“”", "''"):
                    if resto[0] == a and resto.count(a) + (resto.count(f) if f != a else 0) == (2 if resto[-1] == f else 1):   # aspas em volta de tudo, ou que não fecham
                        resto = resto.strip(a + f)
                return resto[:1].upper() + resto[1:]
    return ""


_NAO_HOUVE = re.compile(r"\bnao (?:foi )?(?:realizad|cumprid|atendid)")
_HOUVE = re.compile(r"(?:reuniao|audiencia|evento|comparecimento|seminario|debate)\b.{0,400}?\brealizad[ao]\b(?! por)|cumprimento d[oe] (?:seu )?objeto|realizacao do objeto|"
                    r"objeto (?:foi )?(?:cumprid|realizad|atendid)|(?:tendo em vista|em vista d[ao]) o? ?(?:realizacao|comparecimento)")


def situacao_camara(situacao, tramitacao, despacho):
    """Uma chave de SITUACOES, da última linha da tramitação que o arquivo da Câmara guarda."""
    s, t, d = (re.sub(r"\s+", " ", sem_acento(x or "").lower()).strip() for x in (situacao, tramitacao, despacho))
    if t.startswith("apresentacao") or d.startswith("apresentacao do"):      # o despacho repete a ementa do pedido
        d = ""
    if _NAO_HOUVE.search(d):
        return "arquivado"
    if _HOUVE.search(d):
        return "realizado"
    if t == "aprovacao de proposicao interna":
        return "convite" if re.search(r"convit|convid", d) else "aprovado"
    if "rejeic" in t or d.startswith("rejeitad"):
        return "rejeitado"
    if "retirada pelo" in t or "retirado pelo" in s or "devolv" in s or "devoluc" in t or re.search(r"\bdevolv|\bretirad[ao] (?:de tramitacao|o req)|a pedido d[oa] autor|solicitacao d[oa] autor", d) and "pauta" not in d:
        return "retirado"
    if s == "pronta para pauta":
        return "espera"
    if t == "prejudicado" or re.search(r"\bprejudicad|prejudicialidade", d):
        return "prejudicado"
    return "arquivado" if "arquivad" in s or "arquiv" in t or "finalizad" in s else "espera"


def situacao_senado(situacao, tramitando):
    s = sem_acento(situacao or "").upper().strip()
    if s in ("REQUERIMENTO APROVADO", "AGUARDANDO AUDIENCIA PUBLICA", "APROVADA"):
        return "aprovado"
    if "REALIZADA" in s:
        return "realizado"
    if "PREJUDICAD" in s:
        return "prejudicado"
    if "RETIRAD" in s:
        return "retirado"
    if "REJEITAD" in s:
        return "rejeitado"
    if "ARQUIVAD" in s or sem_acento(tramitando or "").lower().startswith("n"):
        return "arquivado"
    return "espera"


# ---------------------------------------------------------------------------------------------------- requerimentos de informação
RESPONDIDO, RETIRADO = "Aguardando Remessa ao Arquivo", "Retirado pelo(a) Autor(a)"      # conferido em 29/12/2026 no histórico de 24 pedidos: todos com a resposta registrada
_AUTOR = re.compile(r"(?:(?P<sen>Senadora?)|(?P<dep>Deputad[oa])(?: Federal)?|(?P<lider>L[íi]der)) (?P<nome>.+?)(?: \((?P<part>[^/)]+)/(?P<uf>\w\w)\))?(?= e outros|,|$)")


def autoria_senado(texto, fichas):
    """(ficha, nome, partido, UF), quantos assinam junto. O Senado escreve a autoria numa frase só, com senador, deputado, líder ("Líder do PP Fulana (PP/MS)"),
    comissão e "e outros", que não diz quantos são: aí a conta é True. `fichas` = {(casa, chave do nome): ficha}."""
    m = _AUTOR.match(texto or "")
    if not m:
        return (None, texto if texto and "não registrada" not in texto else None, None, None), 0
    nome, casa = m["nome"], "camara" if m["dep"] else "senado"
    if m["lider"]:                                  # o nome vem depois do cargo: "do PP Tereza Cristina", "do Governo no Senado Fulano"
        ps = nome.split()
        nome = next((" ".join(ps[k:]) for k in range(1, len(ps)) if (casa, chave_busca(" ".join(ps[k:]))) in fichas), " ".join(ps[2:]) or nome)
    mais = len(re.findall(r"Senador|Deputad|L[íi]der", texto)) - 1
    return (fichas.get((casa, chave_busca(nome))), nome, partido(m["part"]) if m["part"] else None, m["uf"]), mais or (True if " e outros" in texto else 0)


_ABRE_INFORMACAO = re.compile(r"^(?:as? seguintes? (?:informac\w+|dados|questoes|questionamentos)\s*[:,]?\s*)?(?:(?:sobre|acerca d[aeo]s?|a respeito d[aeo]s?|relativ[oa]s? (?:ao?s?|a)|referentes? (?:ao?s?|a))\s+)?")
_LUGAR = re.compile(r"municipios? d[eoa]s? [^,/;.()]+(?:/[a-z]{2}\b)?(?:\s*[-–,]?\s*(?:n?o estado )?d[eoa]s? (?:estado d[eoa]s? )?[^,;.()]+)?")
PARECIDOS = .8            # quanto do texto precisa ser igual para dois pedidos do mesmo autor à mesma pasta ficarem numa linha só


def assunto_informacao(ementa):
    """O que o pedido quer saber: "Requer informações ao Ministro da Fazenda sobre a renegociação da dívida" → "A renegociação da dívida"."""
    e = re.sub(r"\s+", " ", re.split(r"\bNOVA EMENTA\b", ementa or "")[0]).strip()
    m = _SOBRE[0].search(_casado(e))
    if not m:
        return ""
    resto = e[m.end():].strip(" .,;:")
    resto = resto[_ABRE_INFORMACAO.match(_casado(resto)).end():].strip(" .,;:")
    if len(resto) > 1 and resto[0] in '"“' and resto[-1] in '"”' and sum(c in '"“”' for c in resto) == 2:
        resto = resto[1:-1].strip()
    return resto[:1].upper() + resto[1:] if len(resto) > 15 else ""


def molde(texto):
    """O texto sem o que muda de um pedido para outro do mesmo autor: o município e os números."""
    return re.sub(r"\d[\d.,/]*", "#", _LUGAR.sub("municipio *", _casado(texto)))


def juntar_parecidos(pedidos, chave, texto):
    """[[pedido, ...], ...]: os do mesmo autor à mesma pasta (chave) que só trocam o município ou os números, na ordem em que chegam. São comuns os
    pedidos em série, um para cada cidade do estado."""
    grupos, por = [], {}
    for p in pedidos:
        t = molde(texto(p))
        for g, base in por.setdefault(chave(p), []):
            m = difflib.SequenceMatcher(None, base, t, autojunk=False)
            if base == t or (m.real_quick_ratio() >= PARECIDOS and m.quick_ratio() >= PARECIDOS and m.ratio() >= PARECIDOS and base[:12] == t[:12]):
                g.append(p)
                break
        else:
            grupos.append([p])
            por[chave(p)].append((grupos[-1], t))
    return grupos
