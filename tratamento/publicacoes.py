"""O que, entre os arquivos do site de um ministério, é publicação: estudo, relatório, cartilha, boletim, livro ou plano.

O site de cada ministério no gov.br guarda, na mesma lista, o estudo e a ata, a cartilha e o edital (coleta/publicacoes.py). A escolha é por regra
fixa, escrita para o leitor em /sobre#publicacoes, e olha só o título e a pasta em que o ministério pôs o arquivo:
  1. fica de fora o que está em pasta de licitação, contrato, seleção, reunião, consulta pública, legislação ou currículo, e o que o título diz
     ser edital, ata, portaria, extrato, modelo ou anexo;
  2. do resto, entra o que o título, o nome do arquivo ou a pasta chama de estudo, relatório, cartilha, guia, boletim, livro ou plano, e também o que está
     numa pasta de publicações;
  3. edições da mesma série (o boletim de cada mês, a cartilha de cada estado) ficam numa linha só, com a mais nova à frente.
"""
import html
import math
import re
import unicodedata
from collections import Counter, defaultdict
from urllib.parse import unquote

from .acentos import sem_acento

# tipo: o nome no filtro e as palavras que o dizem, sem acento. Num título com duas, vale a que vem primeiro ("Guia de elaboração de planos")
TIPOS = {
    "estudo": ("Estudos e pesquisas", r"estudos?|pesquisas?|diagnosticos?|panoramas?|mapeamentos?|atlas|censo|retratos?|levantamentos?|analises?|textos? para discussao|artigos?|indicadores|avaliacao de impacto|study|research"),
    "nota": ("Notas técnicas", r"notas? tecnicas?|notas? informativas?|notas? para discussao|notas? metodologicas?|policy brief"),
    "relatorio": ("Relatórios", r"relatorios?|balancos?|sumarios? executivos?|report|informes? anua(?:l|is)|prestacao de contas"),
    "guia": ("Cartilhas, guias e manuais", r"cartilhas?|guias?|manua(?:l|is)|cadernos?|orientacoes|protocolos?|passo a passo|perguntas e respostas|folders?|folhetos?|livretos?|e-?books?|guidelines|guide|handbook|apostilas?|kit"),
    "boletim": ("Boletins", r"boletim|boletins|informativos?|informes?|newsletters?|conjuntura|resenhas?|bulletin|carta mensal|monitor"),
    "livro": ("Livros e revistas", r"livros?|coletaneas?|revistas?|anuarios?|almanaques?|catalogos?|colecao|compendio|glossarios?|yearbook"),
    "plano": ("Planos e estratégias", r"planos?|estrategias?|diretrizes|politica nacional|marco referencial|agenda (?:nacional|transversal|estrategica)"),
}
OUTRO = "Outros documentos"
POR_MINISTERIO = 60           # publicações de cada ministério na página; uma série conta uma vez
DESDE = "2023-01-01"          # a organização atual dos ministérios é de 2023; o que é anterior é acervo de outra
_TIPO = {k: re.compile(rf"(?<![a-z])(?:{r})(?![a-z])") for k, (_, r) in TIPOS.items()}

# pasta que não é de publicação, no endereço do arquivo
_FORA_PASTA = re.compile(
    r"corregedoria|/correg/|comunicacao-?interna|controle-interno|restrito|licitac|contrat|convenio|\bedita(?:l|is)|chamament|chamada|selec(?:ao|oes)|seletiv|concurso|quem-e-quem|curricul|perfi(?:l|s)-profissiona|/perfis|agenda-d|/atas?\b|-atas?\b|/atas-|reuni(?:ao|oes)|pregao|pregoes|"
    r"dispensa|inexigib|concorrencia|/teds?\b|termos?-de|-ted\b|acordos?-|/acts?\b|portarias?|legislac|resoluc|normativ|backup|lixeira|audiencia|consultas?-publica|consulta-publica|sancionador|/processos|autoriza|"
    r"suprimento|remunerac|terceirizad|sigilo|classificad|passagens|diarias|bens-imoveis|desfazimento|manual-d[ae]-marca|marcas?-e|/marcas?/|identidade-visual|logo(?:s|marca|tipo)|campanhas?|acesse-as-pecas|pecas|releases?-|cadastro-de|"
    r"acordos/|vagas?-de-consultoria|consultoria-tecnica|tutoria(?:l|is)|treinamento|referencias-bibliograficas|enunciados?|folha-de-pagamento|bloqueio|plantao|certames?|"
    r"formulario|modelos?\b|requerimento|despacho|pautas?\b|votos?/|deliberac|inscric|pdtic?\b|demonstrac(?:ao|oes)-contab|tomada-de-contas|rol-de|plano-de-dados-abertos|inventario|calendario|clipping|discursos?")
# o que é da casa, e não do assunto dela: só vale na parte de transparência do site, porque para a Controladoria ouvidoria e integridade são o assunto
_CASA = re.compile(r"^(?:acesso-a-informacao|canais[-_]d?e?-?atendimento|composicao|institucional)/.*(?:auditoria|ouvidoria|corregedoria|correi[cç]|integridade|lgpd|dados-pessoais|conflito-de-interesse|governanca|gestao-de-riscos?|servidor|sic\b|comissao-de-etica|etica|capacitacao|logistica-sustentavel)")
_FORA_TITULO = re.compile(
    r"^(?:\W|\d|_)*(?:(?:\d+[ªºao.]*\s*)?(?:edita(?:l|is)|extratos?|portarias?|atas?|avisos?|resoluc(?:ao|oes)|retificac(?:ao|oes)|erratas?|termos?|contratos?|convenios?|teds?|acts?|anexos?|apendices?|decretos?|leis?(?= (?:n|\d|complementar|federal|ordinaria|estadual))|leis?$|instruc(?:ao|oes) normativas?|"
    r"despachos?|oficios?|memorandos?|parecer(?:es)?|pautas?|curriculos?|cv|listas?|listagem|formularios?|modelos?|minutas?|convites?|proposta|cronogramas?|comunicados?|justificativas?|certidao|certidoes|declarac(?:ao|oes)|requerimentos?|processos?|"
    r"sei|dou|publicac(?:ao|oes) (?:do|no|n|dou|d|pncp|jornal|extrato)|apresentac(?:ao|oes)|slides?|nota de empenho|documento de formalizacao|dfd|etp|estudo tecnico preliminar|estudos tecnicos preliminares|projeto basico|mapa de risco|gabarito|"
    r"recibo|comprovante|ordem de servico|plano de trabalho|planilhas?|tabelas?|resultados? (?:preliminar|provis|final|definit|da|do)|homologac|adjudicac|recurso|contrarraz|ato |autorizac|programac|calendario|cartaz|banner|card|post|logo|release|"
    r"voto|sumula|acordao|acordo|protocolo de intenc|plano de dados abertos|registro de prec|catalogo de peritos|guia de recolhimento|gru|boletim (?:interno|de pessoal|de servico|de ocorrencia)|boletins (?:internos|de pessoal|de servico)|"
    r"enunciados?|relacao d|tutorial|tela |ficha |folha |nota de esclarecimento|perfil d|minicurriculo|mini curriculo|organograma|agenda d|resposta a|solicitacao|relatorio (?:de )?(?:viagem|visita|auditoria)|manual d[oe] (?:usuario|sistema)|relatorio (?:preliminar|final) de auditoria|"
    r"roteiro de viagem|certificado|nota fiscal|laudo|inventario|orcamento|empenho|carta (?:convite|compromisso)|cartao|mapa d|alvara|licenca|programa (?:do|da) (?:evento|seminario|reuniao)|programacao))\b")
_FORA_MEIO = re.compile(r"\b(?:sei[ _]\d|pregao|licitacao|chamamento|processo seletivo|extrato d|edital|assinad[oa]|termo de (?:referencia|execucao|adesao)|plano de trabalho|estudo tecnico preliminar|curriculo|pesquisa de precos?|relatorio de viagem|pdtic|plano diretor de tecnologia|"
                        r"ouvid(?:oria|oira)\w*|agraciad[oa]s?|corregedoria|correicional|e-?sic|plano anual de contratac|rol de responsaveis|cartaz|marca|minuta|intranet|manual do usuario|usuario (?:externo|sei)|resultado preliminar|analise curricular|gestao (?:da etica|correcional)|autoridade de monitoramento|relatorio fotografico|apresentacao (?:a|para a? ?)?imprensa|retificad|anexo [ivx\d]+|protocolo de inte\w*|acordo de (?:cooperacao|resultados)|plano de dados abertos|pda|boletim (?:interno|de pessoal|de servico)|relatorio de auditoria|orientacao consultiva|tomada de contas|certificado de auditoria|parecer|condutas vedadas|"
                        r"lista de (?:presenca|participantes)|ata d[aeo]|portaria n?|relacao de|integra d[ao]|manual da marca|(?:manual|guia) d[aeo] identidade visual|guia de uso|contrato)\b")
# em outra língua: a versão em inglês ou espanhol do que o ministério já publicou em português. "ES" no fim também é Espírito Santo: só vale com palavra em espanhol
_LINGUA = re.compile(r"^eng |\d{4} eng\b|(?:^|[^a-z])(?:en|eng|ing|ingles|english|esp|espanhol|espanol|spanish|frances|francais|french|english version)\W*$|\b(?:los|las|el|del|informe) .*\bes\W*$|(?:dad|cion|ciones)\b.*\bes\W*$|"
                     r"\bversao em (?:ingles|espanhol|frances)|\b(?:y|los|las|del|derechos?|[a-z]{3,}cion(?:es)?)\b")
_INGLES = set("the and of for with through from on by report reports guide guidelines outlook monthly yearly annual december november october september august july june april march february january climate action energy brazil brazilian experiences case study "
              "finance book women children human right rights food policy policies management development countries companies government health".split())
_PUBLICACOES = re.compile(r"/(?:[a-z0-9-]*publicac(?:ao|oes)(?:-(?!no-dou|dou|do-|no-)[a-z0-9-]+)?|biblioteca[a-z0-9-]*|livros?|e-?books?|cartilhas?[a-z0-9-]*|estudos?[a-z0-9-]*|cadernos?[a-z0-9-]*|revistas?|boletins[a-z0-9-]*|relatorios?|guias?[a-z0-9-]*|manuais[a-z0-9-]*|anuarios?[a-z0-9-]*)/")
_NOTICIA = re.compile(r"/noticias?/|/noticias-")
_FORMATO = re.compile(r"\.(?:pdf|docx?|pptx?|xlsx?|odt|epub|zip)\b", re.I)


def caminho(url):
    """O endereço do arquivo dentro do site do ministério, sem o que o Plone põe no fim."""
    c = unquote(url).split("/pt-br/", 1)[-1]
    return re.sub(r"/(?:view|@@download/file)$", "", c)


def _plano(s):
    return re.sub(r"[_\s]+", " ", sem_acento(html.unescape(s or "")).lower()).strip()


def _palavras(s):
    return re.sub(r"[^a-z0-9.-]+", " ", _plano(_FORMATO.sub(" ", s))).replace("-", " ").strip()


def fora(texto):
    """True se o título diz que não é publicação (edital, ata, contrato, documento da casa), ou que está em outra língua."""
    t = _plano(texto)
    sem_fim = re.sub(r"(?:\W|\bv?\d+)+$", "", t)
    return bool(_FORA_TITULO.search(t) or _FORA_MEIO.search(t) or _LINGUA.search(sem_fim) or len(_INGLES & set(re.findall(r"[a-z]+", sem_fim))) > 1)


def tipo(titulo, url):
    """O tipo da publicação, "outro" para o que só a pasta diz ser publicação, ou None para o que não é."""
    c = "/" + sem_acento(caminho(url)).lower()
    pasta = c.rpartition("/")[0] + "/"
    t, a = _plano(_JUNTAS.sub(" ", _FORMATO.sub("", titulo))), _palavras(_JUNTAS.sub(" ", caminho(url).rsplit("/", 1)[-1]))       # "CartilhaDoPescador.pdf"
    if _FORA_PASTA.search(pasta) or _CASA.search(pasta[1:]) or "/english" in pasta or "/en/" in pasta or fora(t) or fora(a):
        return None
    t = re.sub(r"[^a-z0-9]+", " ", t.replace("e-book", "ebook"))
    for texto in (t, a):
        achados = sorted((m.start(), k) for k, r in _TIPO.items() if (m := r.search(texto)))
        if achados:
            return achados[0][1]
    if _NOTICIA.search(pasta) or not _PUBLICACOES.search(pasta):
        return None
    for parte in reversed(pasta.strip("/").split("/")):       # o título não diz: vale a pasta mais próxima que diz
        achados = sorted((m.start(), k) for k, r in _TIPO.items() if (m := r.search(parte.replace("-", " "))))
        if achados:
            return achados[0][1]
    return "outro"


# ---------------------------------------------------------------------------------------------------- título e série
_MESES = "janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro|jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez"
_UFS = ("acre|alagoas|amapa|amazonas|bahia|ceara|distrito federal|espirito santo|goias|maranhao|mato grosso do sul|mato grosso|minas gerais|paraiba|parana|para|pernambuco|piaui|"
        "rio de janeiro|rio grande do norte|rio grande do sul|rondonia|roraima|santa catarina|sao paulo|sergipe|tocantins")
# o que o arquivo traz no nome e não diz nada a quem lê: "_compressed", "- versão digital", "copy of"
_SOBRA_ANTES = re.compile(r"^(?:\s*(?:copy\d* of|c[oó]pia de|defeso|web(?=_)|job[ _]\d+(?=[ _])|\d{6,}|[-–_.]+)\s*[-–_]*\s*)+", re.I)
_SOBRA = (r"compress(?:ed|ado)?|compactad[oa]|comprimid[oa]|c[oó]pia|vers[aã]o (?:final|digital|web|online|defeso|impress(?:a|[aã]o)|atualizada|preliminar|revisada|final)(?: eleitoral)?|vf\d*|final|revisad[oa]|atualizad[oa](?:[ _]\d)?|paginad[oa]|low|impress[aã]o(?:[ _]v\d+)?|durante defeso(?: eleitoral)?|rev\d*|sem sangria|sem logo|defeso(?: eleitoral)?|"
          r"v ?\d+(?:\.\d+)*|\d{1,2}|web|site|diagramad[oa]|online|alta|baixa|a4|pdf|assinad[oa]|acess[ií]vel|otimizad[oa]|publicac[aã]o digital")
_SOBRA_DEPOIS = re.compile(rf"(?:\s*[-–_(\[]+\s*(?:{_SOBRA}|digital)|\s+(?:compress(?:ed|ado)|compactad[oa]|vf|vers[aã]o (?:final|digital|web|defeso(?: eleitoral)?)|defeso(?: eleitoral)?(?: 20\d\d)?|v\d+(?:\.\d+)*|pdf|web|low))[\])]?\s*$", re.I)
_SOBRA_SUBLINHADO = re.compile(rf"_+(?:{_SOBRA.replace("|" + chr(92) + "d{1,2}|", "|")}|digital)\)?$", re.I)
_RUIDO = set(("de da do das dos e em no na nos nas o a os as para por com ao um uma n no numero vol volume ed edicao versao final digital web copy copy2 copy3 copia of compressed compactado compactada comprimido defeso eleitoral vf rev site online "
              "ano semestre trimestre bimestre quadrimestre mes mensal anual sem trim eng esp en es ingles espanhol english spanish espanol portugues ptbr pt br i ii iii iv v vi vii viii ix x xi xii parte tomo capitulo atualizado atualizada nova novo").split())
_GENERICA = re.compile(r"^(?:arquivos?|documentos?|publicac(?:ao|oes)|pdfs?|midias?|media|materia(?:l|is)|imagens|images|anexos?|downloads?|\d{4}|\d{1,2}|outras?-publicacoes[a-z-]*|centra(?:l|is)-de-conteudos?|assuntos(?:-\d)?)$")


def limpo(titulo):
    """O título sem extensão, sublinhado e sobra de nome de arquivo."""
    t = unicodedata.normalize("NFC", html.unescape(titulo or "")).replace("\u200b", "").strip()
    t = re.sub(r"(?:\.(?:pdf|docx?|pptx?|xlsx?|odt|epub|zip|indd?))+\s*$", "", t, flags=re.I)
    t = re.sub(r"\.docx?\b.*$|^vers[ãa]o final d[aeo] ", "", t, flags=re.I)
    t = re.sub(r"^\d{1,2}\.\s?(?=[^\W\d])", "", re.sub(r"_{2,}\d{1,2}_?$|\s*\((?:com|sem) logo\)$", "", t))       # "12.Direito", "cartilha__1_"
    if "_" in t:                     # a sobra depois do sublinhado sai antes que ele vire espaço; número solto fica: pode ser o do volume
        antes = None
        while antes != t:
            antes, n = t, _SOBRA_SUBLINHADO.sub("", t)
            t = n if len(n) > 8 else t
    if " " not in t:
        t = re.sub(r"(?<=\w)-(?=\w)", " ", t) if t.count("-") > 1 else t
    elif t.count("-") > max(1, t.count(" ")):
        t = re.sub(r"(?<=[^\W\d_])-(?=\w)", " ", t)
    t = re.sub(r"\s+", " ", t.replace("_", " ").replace("|", " | ")).strip()
    antes = None
    while antes != t:
        antes = t
        n = _SOBRA_ANTES.sub("", _SOBRA_DEPOIS.sub("", t)).strip(" -–.,;:")
        t = n if len(n) > 5 else t
    t = re.sub(r"(?<=\w{4})[\s,(–-]+(?:em |vers[ãa]o (?:em )?)?portugu[êe]s\)?$", "", t, flags=re.I)     # "Relatório português": as outras línguas já ficam de fora
    return re.sub(r"\b([Ee]) book(?=s?\b)", r"\1-book", t)


def _uteis(texto):
    """As palavras que dizem de que o documento trata: sem número, mês, estado, preposição e sobra de nome de arquivo."""
    t = re.sub(r"[^a-z0-9]+", " ", _plano(_FORMATO.sub(" ", texto)))
    t = re.sub(rf"\b(?:{_UFS})\b", " ", re.sub(rf"\b(?:{_MESES})(?:\d\d(?:\d\d)?)?\b", " ", t))
    return [p for p in t.split() if p not in _RUIDO and not re.search(r"\d", p)]


def _de_tipo(p):
    return any(r.fullmatch(p) for r in _TIPO.values()) or p in ("nota", "notas", "conjunta", "tecnica", "tecnicas", "informativa", "tecnico", "execucao", "executivo", "sumario", "caderno", "versao", "publicacao", "documento", "arquivo", "texto")


def diz_pouco(titulo):
    """True se o título não diz de que o documento trata: "Cartilha", "Relatório outubro 2026", "NT 12"."""
    return len([p for p in _uteis(titulo) if not _de_tipo(p) and len(p) > 3]) < 2


def serie(titulo, url, descricao=""):
    """A chave da série: o que sobra do título sem número, mês, ano e estado. Título que só tem isso conta com a pasta."""
    c = sem_acento(caminho(url)).lower()
    pasta = "/".join(p for p in (re.sub(r"[^a-z]+", " ", x).strip() for x in c.split("/")[:-1]) if p and not re.fullmatch(_MESES, p))
    if re.match(r"\W*(?:\d{6,}\W+)?notas? tecnicas?\b|\W*nt\W*\d", _plano(titulo)):
        # "Nota Técnica nº 12/2026 - CGAFAE/DAF/SCTIE/MS": sigla de setor não é assunto. Com a descrição do portal, cada nota é uma publicação
        resto = [p for p in re.sub(r"[^A-Za-zÀ-ÿ0-9/_]+", " ", limpo(titulo)).split() if not re.search(r"[\d/_]", p) and not (p.isupper() and len(p) < 9)]
        if len(_uteis(descricao)) > 5:
            return "nota " + " ".join(_uteis(descricao)[:14])
        if len([p for p in _uteis(" ".join(resto)) if not _de_tipo(p) and len(p) > 3]) < 2:
            return "nota " + pasta
        return "nota " + " ".join(p for p in _uteis(" ".join(resto)) if not _de_tipo(p))
    uteis = _uteis(limpo(titulo))
    return " ".join(uteis) + (" @" + pasta if diz_pouco(titulo) else "")


def pasta_com_nome(url):
    """O endereço da pasta mais próxima cujo nome diz alguma coisa ("arquivos", "documentos" e "2026" não dizem), ou None."""
    base, _, resto = url.partition("/pt-br/")
    partes = re.sub(r"/(?:view|@@.*)$", "", resto).split("/")[:-1]
    while partes and _GENERICA.match(sem_acento(unquote(partes[-1])).lower()):
        partes.pop()
    return f"{base}/pt-br/{'/'.join(partes)}" if partes else None


def anos(texto):
    """Os anos escritos num título ou endereço."""
    return [int(a) for a in re.findall(r"(?<!\d)(20[0-4]\d|19[89]\d)(?!\d)", texto or "")]


_PALAVRA = re.compile(r"[^\W\d_]+")
_JUNTAS = re.compile(r"(?<=[a-zà-ú])(?=[A-ZÀ-Ú][a-zà-ú])|(?<=[a-zà-ú]{3})(?=[A-Z]{3})|(?<=[A-Z])(?=[A-ZÀ-Ú][a-zà-ú]{3})")       # "GuiaPratico", "SECGuia"
_MINUSCULAS = set("a o e as os de da do das dos em no na nos nas para por com ao à às aos um uma sobre sem entre ou que se".split())


# título gravado no PDF que é nome de arquivo ou de programa
_PROGRAMA = re.compile(r"\.(?:indd?|docx?|pptx?|pdf|ai|cdr|xlsx?|odt|psd)\b|microsoft|powerpoint|canva|untitled|sem t[ií]tulo|_|[\x00-\x1f\ue000-\uf8ff\ufffd]", re.I)
_ORGAO = re.compile(r"(?:minist[ée]rio d[aeo]s? [\w, ]+|governo (?:federal|do brasil)|presid[êe]ncia da rep[úu]blica|secretaria (?:de|da|do|nacional|especial|geral|executiva) [\w, ]+)", re.I)      # a capa só tem o nome da casa


class Titulos:
    """O título e a linha de apoio como vão para a tela. O texto é o do portal: sai a sobra de nome de arquivo, o que está inteiro em maiúsculas passa a
    minúsculas, o nome de arquivo sem acento ganha os que faltam (tratamento/acentos.py), e as palavras coladas se separam. Quando o que o portal traz é só
    um nome de arquivo com as palavras coladas, vale o texto do link na página do portal ou o título escrito na capa. Nenhuma palavra é inventada."""

    def __init__(self, textos, acentos):
        self.voc = dict(acentos.voc)
        usos, frase = Counter(), Counter()  # como cada palavra se escreve no que não está em maiúsculas; e, à parte, no que não põe maiúscula em toda palavra
        for t in textos:
            t = unicodedata.normalize("NFC", html.unescape(t or ""))
            if _gritado(t) or " " not in t.strip() or _de_arquivo(t) and not re.search(r"[À-ÿ]", t):
                continue
            palavras = _PALAVRA.findall(t)
            usos.update(w for w in palavras if len(w) > 1 or w in "aeo")
            longas = [w for w in palavras[1:] if len(w) > 3]
            if sum(w.islower() for w in longas) > .6 * len(longas):
                frase.update(palavras[1:])
        self.siglas = {w for w, n in usos.items() if w.isupper() and n > usos[w.lower()] + usos[w.capitalize()]}
        self.comuns = {w.lower() for w, n in usos.items() if not w.isupper()}
        self.proprios = {w.lower() for w, n in frase.items() if w.istitle() and n > 1 and n > 3 * frase[w.lower()]}
        formas = defaultdict(Counter)
        for w, n in usos.items():
            if len(w) > 2:
                formas[sem_acento(w).lower()][w.lower()] += n
        for sem, c in formas.items():       # o acento que os próprios títulos usam em pelo menos 90% das vezes
            w, n = c.most_common(1)[0]
            if w != sem and n > 1 and n >= .9 * sum(c.values()):
                self.voc.setdefault(sem, w)
        # "Relatrio" e "Orientao": o portal tirou do nome do arquivo a letra acentuada
        self.mutilada = {m: w for w in [*self.voc.values(), *self.comuns] if len(m := re.sub(r"[^a-z]", "", w)) > 3 and m != w and m not in self.comuns}
        self.acentuadas = [w for w, _ in Counter({w: n for c in formas.values() for w, n in c.items() if not w.isascii()}).most_common()]
        self.peso = Counter()               # quantas vezes cada palavra aparece, sem acento: separa as que o nome do arquivo juntou
        for w, n in usos.items():
            if not w.isupper() and (len(w) > 3 or w.lower() in _MINUSCULAS or len(w) == 3 and n > 3):
                self.peso[sem_acento(w).lower()] += n
        for m, w in self.mutilada.items():
            self.peso[m] = self.peso[sem_acento(w)] or 1
        self.total = sum(self.peso.values()) + 1

    def _baixa(self, t):
        """Título todo em maiúsculas: fica maiúscula a sigla, o algarismo romano e o que nenhum outro título escreve em minúsculas."""
        def troca(m):
            w = m.group(0)
            b = w.lower()
            if b in _MINUSCULAS:
                return b
            if len(w) == 1 or w in self.siglas or re.fullmatch(r"[ivx]+", b) and b not in ("vi",) or not self._conhecida(b) and sem_acento(b) == b and len(b) < 8:
                return w
            return b.capitalize() if b in self.proprios else b
        return maiuscula(_PALAVRA.sub(troca, t))

    def _conhecida(self, b):
        b = sem_acento(b)
        return b in self.peso or b in self.comuns or b in self.voc

    def _acentua(self, t):
        def troca(m):
            w = m.group(0)
            b = w.lower()
            n = self.voc.get(b) or (self.mutilada.get(b) if b not in self.comuns else None)
            if not n or w.isupper() and w in self.siglas:
                return w
            return n.upper() if w.isupper() else n.capitalize() if w[0].isupper() else n
        return _PALAVRA.sub(troca, t)

    def _sublinhada(self, m):
        """"Atua____o": cada letra acentuada virou dois sublinhados."""
        r = re.compile(re.sub(r"(?:__)+", lambda x: "[^\\x00-\\x7f]{%d}" % (len(x.group(0)) // 2), m.group(0).lower()))
        w = next((w for w in self.acentuadas if r.fullmatch(w)), None)
        return m.group(0) if not w else w.capitalize() if m.group(0)[0].isupper() else w

    def _grito(self, w):
        """Palavra comum em maiúsculas no meio de um título que não está: "Relatório ESGOTO 2026"."""
        b = w.lower()
        return w if not w.isupper() or w in self.siglas or not self._conhecida(b) else b.capitalize()

    def _separa(self, w, minimo=9):
        """"Guiaconceitualda" vira "Guia conceitual da", se todas as partes são palavras que os títulos usam; senão, fica como está."""
        b = sem_acento(w).lower()
        if len(b) < (18 if w.isupper() else minimo) or self._conhecida(b):
            return w
        melhor = [(0.0, 0)] + [None] * len(b)
        for j in range(1, len(b) + 1):
            for i in range(max(0, j - 20), j):
                n = self.peso.get(b[i:j], 0)
                if melhor[i] and n:
                    custo = melhor[i][0] + math.log(self.total / n)
                    if not melhor[j] or custo < melhor[j][0]:
                        melhor[j] = (custo, i)
        if not melhor[-1]:
            return w
        partes, j = [], len(b)
        while j:
            i = melhor[j][1]
            partes.insert(0, w[i:j])
            j = i
        return " ".join(partes) if max(map(len, partes)) > 3 else w

    def _descola(self, m):
        w = m.group(0)
        partes = _JUNTAS.sub(" ", w).split()
        if len(partes) < 2 or len(w) < 12 and not all(len(p) > 2 and self._conhecida(p.lower()) for p in partes):      # "SPUnet" e "MCom" ficam como estão
            return self._separa(w)
        return " ".join(self._separa(p, 5) for p in partes)

    def limpo(self, titulo):
        arquivo = _de_arquivo(titulo)
        t = unicodedata.normalize("NFC", titulo or "")
        if arquivo:
            t = re.sub(r"[A-Za-z]+(?:(?:__)+[A-Za-z]+)+", self._sublinhada, t)
            t = re.sub(r"(?<=[^\W_])-{2,}(?=[^\W\d_])", "–", re.sub(r"^\d\d_+(?=[^\W\d])", "", t))
        t = limpo(t)
        if arquivo:
            t = re.sub(r"(?<=[a-zà-ú]{3})(?=(?:19|20)\d\d(?!\d))|(?<=(?<!\d)20\d\d)(?=[A-Za-zÀ-ú]{3})", " ", t)
            t = re.sub(r"^(\d{1,2})(?=[a-zà-ú]{4})", r"\1 ", _PALAVRA.sub(self._descola, t))
            t = limpo(re.sub(r"(?<=[^\W\d_]{3})[vV]\d$", "", re.sub(r"(?<=\w)–(?=\w)", " – ", t)))
            t = re.sub(r"[^\W\d_]{5,}", lambda m: self._grito(m.group(0)), t) if not _gritado(t) else t
            t = t.upper() if re.fullmatch(r"[a-z]{2,5}", t) else re.sub(r"(?<![^\W_])[a-z]{2,7}(?![^\W_])", lambda m: m.group(0).upper() if m.group(0).upper() in self.siglas and not self._conhecida(m.group(0)) else m.group(0), t)
        t = re.sub(r"\b(\d{1,2})[oO] (?=[Ss]emestre|[Tt]rimestre|[Qq]uadrimestre|[Bb]imestre|SEM|TRI|QUA)", r"\1º ", t)
        t = self._acentua(t)
        if _gritado(t):
            t = self._baixa(t)
        return maiuscula(re.sub(r"\s+([,;:.])", r"\1", t))

    def capa(self, titulo, capa):
        """("título" ou "apoio", o que a capa diz), ou (None, None).

        Nome de arquivo com as palavras coladas dá lugar ao título da capa, se ele repete as palavras do nome. Título que não diz de que o documento trata
        ("Relatório Anual 2025") continua, com o da capa na linha de apoio."""
        t, original = self.limpo(titulo), limpo(titulo)
        coladas = _de_arquivo(titulo) and any(_JUNTAS.search(p) or len(p) > 17 for p in _PALAVRA.findall(original))
        vago = diz_pouco(" ".join(p for p in t.split() if not re.fullmatch(r"\W*[A-Z]{2,7}\W*", p)))
        if not coladas and not vago:
            return None, None
        letras = re.sub(r"[^a-z]", "", sem_acento(titulo).lower())
        for origem, x in enumerate(capa or ()):
            x = re.sub(r"\s+", " ", x or "").strip(" -–.,;:")
            palavras = [p for p in _PALAVRA.findall(x) if len(p) > 3]
            if not 10 < len(x) <= 160 or _PROGRAMA.search(x) or _ORGAO.fullmatch(x) or diz_pouco(x) or sum(self._conhecida(p.lower()) for p in palavras) < .7 * len(palavras):
                continue
            iguais = sum(sem_acento(p).lower() in letras or re.sub(r"[^a-z]", "", p.lower()) in letras for p in palavras)
            x = maiuscula(self._acentua(self._baixa(x) if _gritado(x) else x))
            if coladas and iguais >= .6 * len(palavras):
                return "título", x
            if vago and not origem and set(_uteis(x)) - set(_uteis(t)):       # o gravado no PDF pode ser o de um modelo antigo: não serve de apoio
                return "apoio", x
        return None, None

    def par(self, titulo, descricao, pasta=None, capa=None, link=None):
        """(título, linha de apoio). A linha é a descrição do portal, quando diz mais que o título; senão, o que a capa ou a página em que o arquivo está dizem."""
        if link and arquivo_ou_vago(titulo) and rotulo_serve(link) and len(_uteis(link)) >= .75 * len(_uteis(limpo(titulo))):
            titulo = re.sub(r"[_]+", " ", link)          # o texto do link na página do portal é o título que o ministério deu
        onde, dito = self.capa(titulo, capa)
        t, r = dito if onde == "título" else self.limpo(titulo), re.sub(r"\s+", " ", html.unescape(descricao or "")).strip()
        novas = {p for p in _uteis(r) if len(p) > 3 and not _de_tipo(p)} - set(_uteis(t))
        if len(novas) > 1:
            r = self._baixa(r) if _gritado(r) else r
            return t, (r[:170].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…") if len(r) > 180 else r
        if onde == "apoio":
            return t, dito
        if diz_pouco(t) and pasta and not re.fullmatch(r"[\w-]*-[\w-]*", pasta) and _plano(pasta) not in _plano(t):
            return t, f"Em “{pasta}”"
        return t, None


def arquivo_ou_vago(titulo):
    """True se o título do portal é nome de arquivo, ou não diz de que o documento trata: vale procurar outro na página em que ele está."""
    return _de_arquivo(titulo) or diz_pouco(limpo(titulo))


def rotulo(texto):
    """O texto de um link sem o que fala do arquivo e não do documento: "(PDF, 17 MB)", "Acesse"."""
    t = re.sub(r"\s*[-–]?\s*\(?\b(?:PDF|\d+(?:[.,]\d+)? ?[KMG]B)\b.*$|\W+(?:acesse|acessar|baixe|baixar|clique|saiba mais|download)\b.*$", "", re.sub(r"\s+", " ", texto or ""), flags=re.I)
    return re.sub(r"^[^\w“\"(]+|[^\w”\")?!]+$", "", t)


def rotulo_serve(t):
    """True se o texto de um link diz qual é o documento: "Clique aqui" e "Baixar PDF (3 MB)" não dizem."""
    t = (t or "").strip()
    return 8 < len(t) <= 220 and " " in t and not next(c for c in t + "A" if c.isalnum()).islower() and not _de_arquivo(t) and not diz_pouco(t) and not re.match(r"\W*(?:clique|acesse|acessar|baixe|baixar|leia|veja|confira|download|abrir|aqui|saiba|https?:|www\.)", _plano(t))


def _de_arquivo(titulo):
    return bool(_FORMATO.search(titulo or "") or "_" in (titulo or "") or " " not in (titulo or "").strip())


def _gritado(t):
    letras = [c for c in t or "" if c.isalpha()]
    return len(letras) > 8 and " " in t.strip() and sum(c.isupper() for c in letras) > .75 * len(letras)


def maiuscula(t):
    return t if t[1:2].isupper() else t[:1].upper() + t[1:]          # "eSocial" fica como está
