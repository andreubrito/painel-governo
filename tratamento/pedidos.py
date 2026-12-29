"""Pedidos de convocação de ministro, na Câmara e no Senado: o assunto de cada um e em que situação parou.

As duas Casas escrevem a situação de muitas formas: na Câmara são quase quinhentos despachos diferentes em 1.253 pedidos (29/12/2026), e no
Senado, treze situações. Aqui elas viram oito. A Câmara guarda só a última: um pedido aprovado e depois arquivado aparece como arquivado, e por
isso a página não soma quantos foram aprovados. O texto oficial vai junto no CSV.
"""
import re
import unicodedata

from .modelo import sem_acento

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
