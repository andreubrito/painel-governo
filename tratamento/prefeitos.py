"""Quem está no cargo de prefeito hoje, município por município, juntando as fontes pelo código do IBGE.

Não existe cadastro público que diga isso. O TSE diz quem foi ELEITO; o resto sai do cruzamento:

  leitura      caso em dúvida lido um a um, com a fonte (textos/prefeitos/, uma rodada por mês)
  diário       quem assinou como prefeito no diário oficial, com a data (coleta/diarios_municipais.py)
  CadSUAS      prefeito informado pela prefeitura ao MDS, com o mandato (coleta/cadsuas.py)
  saúde        prefeito que aparece no relatório de gestão da saúde, com a data (coleta/digisus.py). Só entra na conta quando traz
               alguém diferente do eleito em 2024: perde metade das trocas, e repetir o eleito não prova que ele continua
  site         nome que o site da prefeitura mostra (coleta/sites_prefeituras.py)
  TSE 2026     prefeito que concorreu a outro cargo teve de renunciar (coleta/prefeitos_tse.py)
  manchete     notícia de troca (coleta/noticias_prefeitos.py): avisa e põe na fila de leitura, não troca o nome

A regra é errar para o lado da dúvida. O nome só sai como "em exercício" se ao menos uma fonte além da eleição o confirma e
nenhuma mais nova o contradiz; senão sai "a confirmar", com o motivo e o eleito à vista. Cada nome leva a fonte, a data e o
grau de prova (docs/12_PROTOCOLO_PREFEITOS.md):

  A   prova datada: ato assinado no diário oficial, ou notícia ou ato lido, com endereço
  B   dois ou mais registros públicos independentes trazem o mesmo nome (CadSUAS e site da prefeitura; o relatório da saúde, nas trocas)
  C   um registro só

O partido sai da prova mais nova com data, nesta ordem de força (`_partido`):

  notícia ou ato     filiação publicada, com endereço
  lista do TSE       relação de filiados do TSE, com a data da lista (textos/prefeitos/filiados/). Vale mais que os outros registros
  registro do TSE    posto de direção no partido, em vigor ou já vencido, ou contribuição lançada como de filiado (coleta/prefeitos_tse.py)
  eleição            sigla em que concorreu, quando não há nada mais novo

Quando o TSE registra a sigla antiga depois da matéria, a matéria segue valendo, com o aviso à vista (`partido_duvida`) e o caso na
fila de leitura: o cadastro do partido costuma demorar a sair do lugar, mas também pode ser a matéria que não se confirmou.
Posto que só repete um de antes da eleição ("posto antigo") confirma a sigla em que a pessoa concorreu, mas não prova que ela trocou:
a lei exigia estar no partido da candidatura desde abril de 2024, e a lista do outro partido já estava velha ali.
A lista de filiados também demora: filiação publicada e ainda ausente da lista continua valendo, com aviso; filiação da lista mais
nova que a matéria passa por cima dela.
"""
import collections
import datetime as dt
import json
import os
import re

import duckdb

from .modelo import partido as sigla_do_partido
from .nomes import citada, consertar, mesma_pessoa, partes, simples

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEITURAS = os.path.join(RAIZ, "textos", "prefeitos")

# Por quantos dias cada prova vale
VALE = {"leitura": 60, "diario": 60, "cadsuas": 45, "saude": 150, "site": 75}     # o relatório da saúde sai a cada quatro meses
DIAS_ALERTA = 45
DIAS_SUBSTITUICAO = {"vice": 21, "outro": 7}      # substituto assinando há mais que isso, sem o titular, é quem está no cargo
DIAS_POSSE = 35             # entre a eleição suplementar e a posse passam de três a cinco semanas
MANDATO_CURTO = 100         # mandato de semanas no CadSUAS é férias ou licença do titular
ELEICAO_2024 = "2024-10-06"
RENUNCIA_2026 = "2026-04-04"   # seis meses antes do primeiro turno de 04/10/2026
# Partido que mudou de nome depois da eleição de 2024: o mandato segue nele, com o nome novo
NOME_NOVO = {"PMB": "DEMOCRATA"}      # TSE, sessão de 02/12/2025; é a sigla do registro de candidaturas de 2026

# Como cada registro do TSE aparece na ficha: (em vigor, vencido)
REGISTRO_TSE = {"direção": ("dirige o partido, segundo o TSE", "assumiu posto de direção no partido, segundo o TSE"),
                "posto antigo": ("dirige o partido, segundo o TSE", "assumiu posto de direção no partido, segundo o TSE"),
                "contribuição": ("contribui como filiado, segundo as contas do partido no TSE",) * 2}
DESDE_ANTES = "dirige o partido desde antes da eleição, segundo o TSE"

NOME_FONTE = {"leitura": "Leitura de notícia ou ato", "diario": "Diário oficial dos municípios", "cadsuas": "CadSUAS (MDS)",
              "saude": "Relatório de gestão da saúde (DigiSUS)", "site": "Site da prefeitura"}
ORDEM_FONTE = ("diario", "cadsuas", "saude", "site")
SITUACAO = {
    "eleito": "eleito em 2024", "suplementar": "eleito em eleição suplementar", "vice": "vice que assumiu",
    "vice_exercicio": "vice em exercício, com o titular afastado", "interino": "interino, por vaga ou afastamento do prefeito e do vice",
    "outro": "assumiu o cargo", "a_confirmar": "a confirmar",
}

# ---------------------------------------------------------------- manchetes
_POSSE = r"(ASSUME|ASSUMIU|ASSUMIRA|VAI ASSUMIR|TOMA POSSE|TOMOU POSSE|E EMPOSSAD[OA]|EMPOSSAD[OA])"
# "Justiça autoriza volta do prefeito", "TJ determina retorno de Fulano à Prefeitura": quem volta é o titular
_VOLTA = (r"\b(AUTORIZA|DETERMINA|MANDA|GARANTE|CONSEGUE|OBTEM|ORDENA|DECIDE)\b.{0,40}\b(RETORNO|VOLTA|RECONDUCAO|VOLTAR|RETORNAR)\b.{0,50}\bPREFEIT(O|A|URA)\b|"
          r"\bSUSPENDE (O )?AFASTAMENTO D[EOA] PREFEIT[OA]\b|\bPREFEIT[OA]\b.{0,60}\bCONSEGUE .{0,30}\b(VOLTAR|RETORNAR) AO CARGO\b|"
          # "TSE suspende cassação e reconduz prefeito", "garante direito de reassumir a prefeitura"
          r"\bSUSPENDE (A )?CASSACAO\b.{0,60}\bPREFEIT[OA]\b.{0,40}\b(DEVE RETORNAR|DEVE VOLTAR|RETORNA|VOLTA|REASSUME)\b|\bRECONDUZ (O |A )?PREFEIT[OA]\b|"
          r"\bDIREITO DE (REASSUMIR|VOLTAR|RETORNAR)\b.{0,20}\bPREFEITURA\b")
VOLTA = re.compile(_VOLTA + r"|\bPREFEIT[OA]\b.{0,60}\b(REASSUME|(RETORNAR?|VOLTAR?) AO CARGO|RECONDUZID[OA])\b")
ENTRA = [re.compile(x) for x in (
    rf"\b(VICE|PRESIDENTE D[AEO] CAMARA|VEREADORA?)\b.{{0,70}}\b{_POSSE}\b.{{0,50}}\b(PREFEIT(O|A|URA)|EXECUTIVO|COMANDO|CARGO|INTERIN[OA])\b",
    # "Prefeito de Campo Limpo Paulista tem mandato cassado; vice assume": o fim da frase já diz quem entrou
    rf"\bPREFEIT[OA]\b.{{0,90}}\b(CASSAD[OA]|AFASTAD[OA]|PRES[OA]|MORRE|MORREU|RENUNCIA|RENUNCIOU)\b.{{0,40}}\bVICE (PREFEIT[OA] )?{_POSSE}\b",
    rf"\b{_POSSE} (INTERINAMENTE |OFICIALMENTE |DEFINITIVAMENTE )?(A |O )?(COMANDO D[AEO] |CARGO D[EOA] |COMO |GESTAO D[AE] )?(NOV[OA] )?PREFEIT(O|A|URA)\b",
    r"\bNOV[OA] PREFEIT[OA]\b", r"\bPREFEIT[OA] (EM EXERCICIO|INTERIN[OA])\b",
    r"\bPREFEIT[OA]\b.{0,60}\b(REASSUME|(RETORNAR?|VOLTAR?) AO CARGO|RECONDUZID[OA])\b", _VOLTA)]
SAI = [re.compile(x) for x in (
    r"\bPREFEIT[OA]\b[^,:]{0,45}\b(E|FOI|SAO|SERA) (NOVAMENTE )?(AFASTAD[OA]|PRES[OA]|DESTITUID[OA]|MORT[OA]|ASSASSINAD[OA])\b",
    r"\bPREFEIT[OA]\b[^,:]{0,45}\b(RENUNCIA|RENUNCIOU|MORRE|MORREU|FALECE|FALECEU|SE LICENCIA|SE AFASTA|DEVE SE AFASTAR|PEDE LICENCA)\b",
    r"\b(AFASTA|AFASTOU|AFASTAMENTO (IMEDIATO |CAUTELAR )?D[EOA]|DESTITUI)\b.{0,20}\bPREFEIT[OA]\b", r"\bCOM PREFEIT[OA] (PRES[OA]|AFASTAD[OA])\b",
    # cassação pela Câmara vale na hora (Decreto-Lei 201/1967, art. 5º); a da Justiça Eleitoral costuma esperar recurso
    r"\bCAMARA\b.{0,40}\bAPROVA (A )?CASSACAO D[EOA]\b.{0,20}\bPREFEIT[OA]\b", r"(?<!VICE )\bPREFEIT[OA]\b[^,:]{0,45}\bAFASTAD[OA] (PELA|PELO|POR|DO CARGO|APOS|EM)\b",
    r"\b(CAMARA|VEREADORES)\b.{0,30}\b(CASSA|CASSAM|CASSOU|CASSARAM)\b.{0,30}\bPREFEIT[OA]\b", r"\bPREFEIT[OA]\b.{0,60}\bCASSAD[OA] (PELA CAMARA|PELOS VEREADORES)\b",
    r"\b(MORRE|MORREU|FALECE|RENUNCIA D[EOA])\b (O |A )?PREFEIT[OA]\b", r"\b(MORTE|EXECUCAO|ASSASSINATO) D[OA] PREFEIT[OA]\b")]
# Cassação costuma ter recurso, e eleito em suplementar ainda toma posse: entra na fila de leitura, sem pôr o nome em dúvida
PROCESSO = [re.compile(x) for x in (
    r"\b(CASSA|CASSAM|CASSOU|CASSACAO D[EOA])\b.{0,30}\b(MANDATOS?|DIPLOMAS?|PREFEIT[OA]|CHAPA)\b", r"\bPREFEIT[OA]\b[^,:]{0,45}\bCASSAD[OA]\b",
    r"\bELEICA?O(ES)? SUPLEMENTAR(ES)?\b", r"\bE? ?ELEIT[OA] PREFEIT[OA]\b")]
# a decisão que suspende ou derruba a saída não diz, no título, se o prefeito já tinha deixado o cargo: também vai para a leitura
SUSPENSA = re.compile(r"\b(TSE|TRE|STF|STJ|TJ|JUSTICA|LIMINAR|DESEMBARGADORA?|MINISTR[OA]|JUIZA?)\b.{0,60}\b(SUSPENDE|DERRUBA|REVERTE|ANULA)\b.{0,30}\b(CASSACAO|AFASTAMENTO)\b(?! D[OA] VICE)")
# a investigação de um crime continua depois de o vice já ter assumido: "Polícia prende segundo suspeito pela execução do prefeito"
_CRIME = r"\b(PRENDE|PRENDEM|PRES[OA]S?|INVESTIGAD[OA]S?|ACUSAD[OA]S?|CONFESSA|DENUNCIAD[OA]S?|INDICIAD[OA]S?|CONDENAD[OA]S?|MANDANTES?|INQUERITO)\b.{0,60}\b(EXECUCAO|ASSASSINATO|MORTE|HOMICIDIO) D[OA] PREFEIT"
NAO_TROCA = re.compile(_CRIME + r"|\b(EX (VICE )?PREFEIT|SUSPEIT|ENVOLVID[OA]S? (NA|NO|EM)|FILH[OA] D|NET[OA] D|ESPOSA|MARIDO D|MAE D|PAI D|CARRO (D|COM)|CONTRA (O |A )?(CARRO|PREFEIT)|(SOBRINH|IRM|ENTEAD|CUNHAD|PRIM|AV)(O|A|AO) D[EOA] PREFEIT|HOMENAGEIA|NOVA YORK|FERIAS|VIAGEM|VIAJA|"
                       r"DURANTE|AUSENCIA|CANDIDAT|HA \d+ ANOS|(19\d\d|20[01]\d|202[0-4])\b|SECRETARI[AO]|DIRETORIA|COORDENADORIA|RESPONSABILIDADE|"
                       r"VICE PREFEIT[OA]( D[EOA]S? [A-Z ]{3,30})? (E|FOI|SE|RENUNCIA|MORRE|PEDE)\b|(AFASTAMENTO|CASSACAO|RENUNCIA|MORTE|PRISAO) D[OA] VICE|"
                       r"(MANTEM|REJEITA|NEGA|ARQUIVA|ARQUIVAD[OA]|DERRUBA|REVERTE|ANULA|SUSPENDE|ENCERRA|PEDE|PEDEM|PEDIDOS? DE|TENTA)\b.{0,40}\b(CASSACAO|AFASTAMENTO|CASSAR|"
                       r"AFASTAR|PRES[OA]|PRISAO)|CASSACAO .{0,40}\b(E |FOI )?(ARQUIVAD|SUSPENS|REJEITAD|ANULAD)A)")
_SIGLAS = "PL|PT|PSD|PP|MDB|UNIAO|PSB|PSDB|PDT|REPUBLICANOS|PODEMOS|AVANTE|SOLIDARIEDADE|PCDOB|PV|CIDADANIA|NOVO|PRD|MOBILIZA|DC|AGIR|PSOL|REDE|MISSAO"
PARTIDO = [re.compile(x) for x in (
    rf"(?<!VICE )(?<!EX )\bPREFEIT[OA]\b.{{0,60}}\b(SE FILIA|FILIA SE|FILIOU SE|SE FILIOU|TROCA|TROCOU|DEIXA|DEIXOU|MIGRA|MIGROU|ANUNCIA (FILIACAO|SAIDA|IDA))( D?AO?| D?O| PARA O| PELO)? (PARTIDO|{_SIGLAS})\b",
    r"\bFILIACAO D[OA] PREFEIT[OA]\b")]
# O jeito largo de falar de filiação, com ou sem o nome da cidade: "PSD filia cinco prefeitos no Piauí", "Leo Bezerra se filia ao PSDB na Paraíba",
# "PT comunica desfiliação do prefeito". Só põe na fila de leitura. Na leitura de 24/12/2026, a regra estreita via 3 das manchetes de quatro meses
_MUITAS = _SIGLAS + "|UNIAO BRASIL|UB|PC DO B|PROGRESSISTAS|PODE|DEMOCRATA"
_COMUNS = r"(?!NOVO|REDE)"        # "deixa o novo hospital" e "sai da rede" não são de partido
FILIACAO = re.compile(rf"\b(DES|RE)?FILI(A|AM|AR|OU|AD[OA]S?|ACAO|ACOES)\b|\b(TROCA|TROCAM|TROCOU|MUDA|MUDAM|MUDOU|MUDANCA)\b.{{0,40}}\b{_COMUNS}(PARTIDO|SIGLA|LEGENDA|{_MUITAS})\b|"
                      rf"\b(DEIXA|DEIXAM|DEIXOU|SAI|SAIU|SAEM|ABANDONA|MIGRA|MIGROU|MIGRAM|INGRESSA|INGRESSOU|SAIDA|DEBANDADA)\b.{{0,14}}\b{_COMUNS}(PARTIDO|SIGLA|LEGENDA|{_MUITAS})\b|"
                      rf"\bNOV[OA] (PARTIDO|SIGLA|LEGENDA)\b|\bASSUME\b.{{0,40}}\b(PRESIDENCIA|COMANDO|DIRETORIO|DIRECAO)\b.{{0,30}}\b{_COMUNS}({_MUITAS})\b|"
                      rf"\b{_COMUNS}({_MUITAS})\b.{{0,20}}\b(GANHA|ATRAI|RECEBE|CONQUISTA|PERDE)\b.{{0,30}}\bPREFEIT[OA]S?\b")
OUTRO_CARGO = re.compile(r"\b(EX|VICE) PREFEIT|\bCANDIDAT[OA]S? A PREFEIT|\b(FILH[OA]|ESPOSA|MARIDO|IRMAO?|MAE|PAI|SOBRINH[OA]) D[OA] PREFEIT")
NO_CARGO = re.compile(r"\bPREFEIT[OA]S?\b")


def sigla(s):
    """A sigla num jeito só: o TSE escreve "PC do B" na eleição e "PCDOB" no cadastro de dirigentes."""
    return sigla_do_partido(s) if s else s


def quem_entra(titulo, pessoas, municipio):
    """Chaves das {chave: (nome, urna)} que são o sujeito da posse: o nome vem logo antes do verbo, sem vírgula no meio.
    Em "Com Fulano preso, Beltrana assume a prefeitura", só Beltrana."""
    if VOLTA.search(simples(titulo)):
        return ["eleito"] if "eleito" in pessoas else []
    m = re.search(r"(?i)\b(assume|assumiu|assumirá|vai assumir|toma posse|tomou posse|é empossad[oa]|empossad[oa]|reassume|retorna|volta)\b", titulo)
    if not m:
        return []
    antes = simples(re.split(r"[,:;]", titulo[:m.start()])[-1]).split()[-7:]
    return [k for k, (nome, urna) in pessoas.items() if citada(antes, nome, urna, municipio)]


def tipo_manchete(titulo):
    """O que a manchete avisa sobre o cargo de prefeito: "entra", "sai", "processo", "partido" ou None."""
    t = simples(titulo)
    if any(r.search(t) for r in PARTIDO):
        return "partido"
    return _tipo_no_cargo(t) or ("partido" if fala_de_filiacao(t) and NO_CARGO.search(t) else None)


def fala_de_filiacao(t):
    """`t` já sem acento. Título de filiação que pode ser de prefeito em exercício, não de vice, de ex-prefeito ou de parente."""
    return bool(FILIACAO.search(t)) and not OUTRO_CARGO.search(t)


def _tipo_no_cargo(t):
    if VOLTA.search(t) and not re.search(r"\b(NEGA|BARRA|IMPEDE|PEDE|TENTA|EX PREFEIT[OA]|VICE|FERIAS|VIAGEM|(19\d\d|20[01]\d|202[0-4]))\b", t):
        return "entra"
    if SUSPENSA.search(t) and not re.search(r"\bEX (VICE )?PREFEIT", t):
        return "processo"
    if NAO_TROCA.search(t):
        return None
    for tipo, regras in (("entra", ENTRA[:2]), ("sai", SAI), ("entra", ENTRA), ("processo", PROCESSO)):
        if any(r.search(t) for r in regras):
            return tipo
    return None


class Lugares:
    """Acha o município de que a manchete fala: o nome precisa vir depois de "de", "em" ou "prefeitura", ou abrir a frase."""
    ESTADOS = {"AC": "ACRE", "AL": "ALAGOAS", "AM": "AMAZONAS", "AP": "AMAPA", "BA": "BAHIA", "CE": "CEARA", "ES": "ESPIRITO SANTO", "GO": "GOIAS", "MA": "MARANHAO",
               "MG": "MINAS GERAIS", "MS": "MATO GROSSO DO SUL", "MT": "MATO GROSSO", "PA": "PARA", "PB": "PARAIBA", "PE": "PERNAMBUCO", "PI": "PIAUI", "PR": "PARANA",
               "RJ": "RIO DE JANEIRO", "RN": "RIO GRANDE DO NORTE", "RO": "RONDONIA", "RR": "RORAIMA", "RS": "RIO GRANDE DO SUL", "SC": "SANTA CATARINA",
               "SE": "SERGIPE", "SP": "SAO PAULO", "TO": "TOCANTINS"}

    def __init__(self, municipios):
        self.por_nome = collections.defaultdict(list)
        for ibge, m in municipios.items():
            self.por_nome[simples(m["nome"])].append(ibge)
        self.por_primeira = collections.defaultdict(list)
        for n in self.por_nome:
            self.por_primeira[n.split()[0]].append(n)
        self.m = municipios

    def ufs(self, titulo, url):
        """Estados que o título ou o endereço da matéria indicam."""
        t = f" {simples(titulo)} "
        achados = {uf for uf in self.ESTADOS if re.search(rf"[(/\-–,]\s*{uf}\b|\b(no|na|em|de|do) {uf}\b", titulo)}
        achados |= {uf for uf, n in self.ESTADOS.items() if n not in ("PARA", "SAO PAULO", "RIO DE JANEIRO") and re.search(rf" (NO|NA|EM|DO|DA|DE|INTERIOR D[OAE]) {n} ", t)}
        g1 = re.search(r"g1\.globo\.com/([a-z]{2})/", url)
        gov = re.search(r"\.([a-z]{2})\.(gov|leg|jus)\.br", url)
        return achados | {x[1].upper() for x in (g1, gov) if x and x[1].upper() in self.ESTADOS}

    def achar(self, titulo, url):
        """[ibge] do município da manchete: um só se deu para decidir, vários se há cidades de mesmo nome, nenhum se não achou."""
        titulo = re.split(r" [|–-] (?=[^|–-]{2,40}$)", titulo)[0]
        t = " " + simples(titulo) + " "
        achados = []
        for w in dict.fromkeys(t.split()):
            for n in self.por_primeira.get(w, ()):
                if re.search(rf"( (DE|DO|DA|DOS|DAS|EM|NO|NA|PREFEITURA|PREFEIT[OA]) |^ ){re.escape(n)} ", t):
                    achados.append(n)
        achados = [n for n in achados if not any(n != o and f" {n} " in f" {o} " for o in achados)]
        if len(achados) > 1:   # "Prefeito de Bocaina é preso em Teresina": fica o que vem junto do cargo
            junto = [n for n in achados if re.search(rf"PREFEIT(O|A|URA|O INTERINO|A INTERINA|O EM EXERCICIO|A EM EXERCICIO)( ELEITO| ELEITA)? D[EOA]S? {re.escape(n)} ", t)]
            achados = junto or achados
        if len(achados) != 1:
            return []
        ks = self.por_nome[achados[0]]
        if achados[0] in self.ESTADOS.values() and not re.search(rf"PREFEIT(O|A|URA) D[EOA]S? {achados[0]} ", t):
            return []         # "no Rio de Janeiro", "em Mato Grosso": é o estado
        ufs = self.ufs(titulo, url)
        if len(ks) > 1 and ufs:
            return [k for k in ks if self.m[k]["uf"] in ufs] or []
        if len(ks) == 1 and ufs and self.m[ks[0]]["uf"] not in ufs and len(achados[0].split()) == 1:
            return []     # uma palavra só, em matéria de outro estado: não é o município
        return ks


def _ler(caminho, padrao=None):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return padrao


def _br(iso):
    return f"{iso[8:10]}/{iso[5:7]}/{iso[:4]}" if iso and len(iso) >= 10 else iso


def ler_leituras(pasta=LEITURAS):
    """({ibge: leitura mais recente}, [resultados da auditoria]) de todas as rodadas."""
    por, auditoria = {}, []
    for a in sorted(os.listdir(pasta)) if os.path.isdir(pasta) else []:
        if not re.fullmatch(r"\d{4}-\d\d-\d\d(-\d{4})?\.json", a):
            continue
        d = _ler(os.path.join(pasta, a))
        for x in d["leituras"]:
            por[x["ibge"]] = x | {"lido_em": d["lido_em"]}
        auditoria += [x | {"lido_em": d["lido_em"]} for x in d.get("auditoria") or []]
    return por, auditoria


def ler_partidos(pasta=LEITURAS):
    """{ibge: [filiações lidas em matéria com data, da mais nova para a mais velha]}. Servem só ao partido, nunca de prova de quem está no cargo."""
    por = collections.defaultdict(list)
    for a in sorted(os.listdir(pasta)) if os.path.isdir(pasta) else []:
        if re.fullmatch(r"\d{4}-\d\d-\d\d(-\d{4})?\.json", a):
            for x in _ler(os.path.join(pasta, a)).get("partidos") or []:
                por[x["ibge"]].append(x | {"partido": sigla(x["partido"])})
    return {k: sorted(v, key=lambda x: x["fonte_data"], reverse=True) for k, v in por.items()}


def ler_filiados(base=None, pasta=os.path.join(LEITURAS, "filiados")):
    """{ibge: [{nome, partido, filiado_em, lista_em}]} da lista de filiados mais nova: a guardada no repositório ou a que a rotina buscou (coleta/filiados.py).

    A do repositório traz quem estava no cargo; a da rotina, o prefeito e o vice eleitos. Partido vazio: a pessoa não estava em nenhum na data da lista."""
    listas = [_ler(os.path.join(pasta, a)) for a in (os.listdir(pasta) if os.path.isdir(pasta) else []) if re.fullmatch(r"\d{4}-\d\d-\d\d\.json", a)]
    buscada = _ler(os.path.join(base, "prefeitos_tse", "filiados.json")) if base else None
    d = max(listas + ([buscada] if buscada else []), key=lambda x: x["lista_em"], default={"linhas": []})
    por = collections.defaultdict(list)
    for ibge, nome, partido, filiado_em in d["linhas"]:
        por[ibge].append({"nome": nome, "partido": NOME_NOVO.get(sigla(partido), sigla(partido)), "filiado_em": filiado_em, "lista_em": d["lista_em"]})
    return dict(por)


def ler_migracoes(pasta=LEITURAS):
    """Idas em grupo de um partido a outro, num estado, em que a imprensa deu o número e não os nomes. Não mudam a sigla de ninguém: só avisam."""
    por = {}
    for a in sorted(os.listdir(pasta)) if os.path.isdir(pasta) else []:
        if re.fullmatch(r"\d{4}-\d\d-\d\d(-\d{4})?\.json", a):
            for x in _ler(os.path.join(pasta, a)).get("migracoes") or []:
                por[(x["uf"], x["de"], x["para"])] = x        # a leitura mais nova da mesma ida substitui a anterior; `encerrada` tira o aviso
    return [x for x in por.values() if not x.get("encerrada")]


class Prefeitos:
    def __init__(self, base, hoje=None, leituras=None, nomear=str.title, partidos=None, sem_diario=False, migracoes=None, filiados=None):
        self.base, self.nomear, self.sem_diario = base, nomear, sem_diario
        self.migracoes = migracoes if migracoes is not None else ler_migracoes() if leituras is None else []
        self.hoje = hoje or dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date()
        self.leituras, self.auditoria = ler_leituras() if leituras is None else leituras
        self.partidos = partidos if partidos is not None else ler_partidos() if leituras is None else {}
        self.filiados = filiados if filiados is not None else ler_filiados(base) if leituras is None else {}
        self.municipios, self.no_cargo, self.fila = {}, {}, []
        self.provas = collections.defaultdict(list)       # ibge -> provas de quem está no cargo
        self.alertas = collections.defaultdict(list)      # ibge -> manchetes de troca ou de partido
        self.sem_cidade = []         # manchetes de filiação de prefeito em que não deu para saber qual: "PSD filia cinco prefeitos no Piauí"

    def _dias(self, iso):
        return (self.hoje - dt.date.fromisoformat(iso[:10])).days

    # ------------------------------------------------------------ montagem
    def montar(self):
        self._eleitos()
        self._cadsuas()
        self._saude()
        if not self.sem_diario:
            self._diarios()
        self._sites()
        self._manchetes()
        for ibge in self.municipios:
            self.no_cargo[ibge] = self._decidir(ibge)
        self._montar_fila()
        return self

    def _eleitos(self):
        tse = _ler(os.path.join(self.base, "prefeitos_tse", "eleitos.json"), {})
        candidatos = _ler(os.path.join(self.base, "prefeitos_tse", "candidatos.json"), {})
        filiacoes = _ler(os.path.join(self.base, "prefeitos_tse", "filiacoes.json"), {})
        con, interinos = duckdb.connect(), {}
        for ibge, cod, nome, uf, pop in con.execute(
                f"select ibge, tse, nome, uf, pop from read_parquet('{self.base}/municipios/municipios.parquet') where uf <> 'DF'").fetchall():
            if ibge == "2605459":      # Fernando de Noronha é distrito estadual e não elege prefeito
                continue
            e = tse.get(cod or "") or {}
            for p in filter(None, (e.get("prefeito"), e.get("vice"))):
                p["partido"] = sigla(p["partido"])
                p["direcao"] = [[d[0], NOME_NOVO.get(sigla(d[1]), sigla(d[1])), *d[2:]] for d in p.get("direcao") or []]
                if p.get("cand_2026"):
                    p["cand_2026"]["partido"] = sigla(p["cand_2026"]["partido"])
            if (self.leituras.get(ibge) or {}).get("situacao") in ("interino", "outro"):     # quase sempre o presidente da Câmara
                interinos[cod] = ibge
            self.municipios[ibge] = {"nome": nome, "uf": uf, "pop": pop, "eleito": e.get("prefeito"), "vice": e.get("vice"),
                                     "candidatos": [[c[0], c[1], sigla(c[2]), c[3]] for c in candidatos.get(cod or "") or []],
                                     "filiacoes": [[n, [[r[0], NOME_NOVO.get(sigla(r[1]), sigla(r[1])), r[2], r[3]] for r in rs]] for n, rs in filiacoes.get(cod or "") or []]}
        vereadores = os.path.join(self.base, "eleicoes", "eleitos_2024.parquet")
        if interinos and os.path.exists(vereadores):
            for cod, *c in con.execute(f"select tse, nome, urna, partido, cast(data as varchar) from read_parquet('{vereadores}') where cargo = 13 and list_contains(?, tse)",
                                       [list(interinos)]).fetchall():
                self.municipios[interinos[cod]]["candidatos"].append([c[0], c[1], sigla(c[2]), c[3]])

    def quem(self, ibge, nome):
        """"eleito", "vice" ou "outro": de quem é este nome no município."""
        m = self.municipios[ibge]
        for papel in ("eleito", "vice"):
            if m[papel] and mesma_pessoa(nome, m[papel]["nome"]):
                return papel
        return "outro"

    def _prova(self, ibge, fonte, nome, data, **mais):
        papel = mais.pop("papel", None) or self.quem(ibge, nome)
        self.provas[ibge].append({"fonte": fonte, "papel": papel, "nome": nome, "data": data, "subst": False, "desde": None, "url": None} | mais)

    def _cadsuas(self):
        d = _ler(os.path.join(self.base, "cadsuas", "mandatos.json"), {})
        h = self.hoje.isoformat()
        for ibge, v in (d.get("visto") or {}).items():
            if ibge not in self.municipios or self._dias(v["em"]) > VALE["cadsuas"]:
                continue
            vigentes = [x for x in v["m"] if x[1] <= h and (x[2] or "9") >= h]
            if vigentes:        # com dois mandatos abertos, vale o que começou por último
                nome, desde, fim = max(vigentes, key=lambda x: x[1])
                curto = bool(fim) and (dt.date.fromisoformat(fim) - dt.date.fromisoformat(desde)).days < MANDATO_CURTO
                self._prova(ibge, "cadsuas", nome, v["em"], desde=desde, subst=curto,
                            url="https://aplicacoes.mds.gov.br/cadsuas/visualizarConsultaExterna.html")

    def _saude(self):
        for ibge, v in (_ler(os.path.join(self.base, "digisus", "gestores.json"), {}).get("visto") or {}).items():
            if ibge not in self.municipios or not v.get("nome") or self._dias(v["consulta"]) > VALE["saude"]:
                continue
            m = self.municipios[ibge]
            conhecidos = [m[p]["nome"] for p in ("eleito", "vice") if m[p]] + [(self.leituras.get(ibge) or {}).get("nome")] + [p["nome"] for p in self.provas[ibge]]
            nome = consertar(v["nome"], conhecidos)
            if m["eleito"] and not m["eleito"]["suplementar"] and mesma_pessoa(nome, m["eleito"]["nome"]):
                continue            # só repete a eleição de 2024
            self._prova(ibge, "saude", nome, v["consulta"], url=v["url"])

    def _diarios(self):
        d = _ler(os.path.join(self.base, "diarios_municipais", "assinaturas.json"), {"assinaturas": []})
        cidade = {(m["uf"], simples(m["nome"])): k for k, m in self.municipios.items()}
        por_uf = collections.defaultdict(lambda: collections.defaultdict(list))     # UF -> primeiro nome -> [(ibge, nome)]
        for k, m in self.municipios.items():
            nomes = [m[p]["nome"] for p in ("eleito", "vice") if m[p]]
            nomes += [p["nome"] for p in self.provas[k] if p["papel"] == "outro"]
            if (self.leituras.get(k) or {}).get("nome"):
                nomes.append(self.leituras[k]["nome"])
            for n in dict.fromkeys(nomes):
                if partes(n):
                    por_uf[m["uf"]][partes(n)[0]].append((k, n))
        for x in d["assinaturas"]:
            if self._dias(x["data"]) > VALE["diario"] or not partes(x["nome"]):
                continue
            ibge = cidade.get((x["uf"], simples(x["municipio"]))) if x.get("municipio") else None
            if not ibge:
                ks = {k for k, n in por_uf[x["uf"]].get(partes(x["nome"])[0], ()) if mesma_pessoa(x["nome"], n)}
                if len(ks) != 1:
                    continue        # nome de fora da lista, ou de duas cidades: não dá para dizer de quem é
                ibge = ks.pop()
            url = "https://diariomunicipal.sc.gov.br/" if x["assoc"] == "sc" else f"https://www.diariomunicipal.com.br/{x['assoc']}/"
            self._prova(ibge, "diario", x["nome"], x["data"], subst=x["subst"], desde=x.get("primeira"), url=url)

    def _sites(self):
        for ibge, v in (_ler(os.path.join(self.base, "sites_prefeituras", "sites.json"), {})).items():
            if ibge not in self.municipios or not v.get("visto") or self._dias(v["em"]) > VALE["site"]:
                continue
            m = self.municipios[ibge]
            for papel, url in v["visto"].items():
                if papel != "outro" and m[papel]:
                    self._prova(ibge, "site", m[papel]["nome"], v["em"], papel=papel, url=url, sozinho=len(v["visto"]) == 1)

    def _manchetes(self, d=None, dias=DIAS_ALERTA):
        d = d or _ler(os.path.join(self.base, "noticias_prefeitos", "manchetes.json"), {"manchetes": []})
        lugares = Lugares(self.municipios)
        nomes = None
        for data, titulo, url, veiculo in d["manchetes"]:
            if self._dias(data) > dias:
                continue
            t = simples(titulo)
            tipo = tipo_manchete(titulo) or ("partido" if fala_de_filiacao(t) else None)
            if not tipo:
                continue
            ks = lugares.achar(titulo, url) if NO_CARGO.search(t) or tipo != "partido" else []
            if len(ks) > 1:     # cidades de mesmo nome: o nome do prefeito no título desempata
                ks = [k for k in ks if any(self.municipios[k][p] and citada(t.split(), self.municipios[k][p]["nome"], self.municipios[k][p]["urna"], self.municipios[k]["nome"])
                                           for p in ("eleito", "vice"))]
            if tipo == "partido" and not ks:        # "Leo Bezerra se filia ao PSDB": sem a cidade, vale o nome, quando é de uma pessoa só
                nomes = nomes or self._nomes_de_urna()
                achados = {x for w in set(t.split()) for x in nomes.get(w, ()) if f" {x[0]} " in f" {t} "}
                if len({x[1] for x in achados}) == 1:
                    ibge = next(iter(achados))[1]
                    self.alertas[ibge].append({"tipo": tipo, "data": data, "titulo": titulo, "url": url, "veiculo": veiculo, "cita": sorted({x[2] for x in achados})})
                elif NO_CARGO.search(t):
                    self.sem_cidade.append([data, titulo, url])
            elif len(ks) == 1:
                m = self.municipios[ks[0]]
                cita = quem_entra(titulo, {p: (m[p]["nome"], m[p]["urna"]) for p in ("eleito", "vice") if m[p]}, m["nome"])
                self.alertas[ks[0]].append({"tipo": tipo, "data": data, "titulo": titulo, "url": url, "veiculo": veiculo, "cita": cita})

    def _nomes_de_urna(self):
        """{primeira palavra: [(nome de urna de duas palavras ou mais, ibge, papel)]} dos eleitos e vices; nome repetido no país fica para quem chama decidir."""
        por = collections.defaultdict(set)
        for ibge, m in self.municipios.items():
            for p in ("eleito", "vice"):
                for n in {simples(m[p]["urna"] or ""), simples(m[p]["nome"])} if m[p] else ():
                    if len(n.split()) > 1 and len(n) >= 9:
                        por[n.split()[0]].add((n, ibge, p))
        return por

    # ------------------------------------------------------------ decisão
    def _pessoa(self, ibge, papel, nome=None):
        p = self.municipios[ibge].get(papel)
        if p:
            return p
        return {"nome": nome, "urna": None, "partido": None}

    def _registros_tse(self, ibge, papel, nome):
        """O que o TSE registra da filiação da pessoa depois que ela foi eleita, do mais novo para o mais velho: [data, sigla, tipo, em vigor]."""
        m = self.municipios[ibge]
        p, gente = m.get(papel) or {}, m.get("filiacoes") or []
        iguais = [rs for n, rs in gente if simples(n) in (simples(nome), simples(p.get("nome") or ""))]
        if not iguais:          # nome com folga de grafia só vale quando é de uma pessoa só: sobrenome de família se repete na cidade
            iguais = [rs for n, rs in gente if mesma_pessoa(nome, n)]
        corte = max(ELEICAO_2024, p.get("data") or "")
        return sorted((r for r in iguais[0] if r[0] > corte), key=lambda r: (r[0], r[3]), reverse=True) if len(iguais) == 1 else []

    def _partido(self, ibge, papel, nome, leitura):
        """(sigla, de onde veio, data, endereço da matéria, dúvida) do partido atual, ou o da eleição, dito como tal."""
        p = self.municipios[ibge].get(papel) or {}
        da_eleicao = NOME_NOVO.get(p.get("partido"), p.get("partido"))
        mesma = lambda a, b: simples(a) == simples(b)
        tse = self._registros_tse(ibge, papel, nome)
        concorreu = da_eleicao or next((c[2] for c in self.municipios[ibge].get("candidatos") or [] if mesma_pessoa(nome, c[0])), None)
        velho = next((r for r in tse if r[2] == "posto antigo" and concorreu and not mesma(r[1], concorreu)), None)
        tse = [r for r in tse if r[2] != "posto antigo" or concorreu and mesma(r[1], concorreu)]
        repete = velho and f"O TSE registra a pessoa em posto do {velho[1]} desde antes da candidatura pelo {concorreu}. O partido renovou a lista, e isso não prova troca."
        novo = tse[0] if tse else None
        if novo and novo[2] != "contribuição" and not novo[3]:       # posto já vencido num partido e outro em vigor: vale o que está em vigor
            novo = next((r for r in tse if r[3]), novo)
        lidas = [x for x in self.partidos.get(ibge) or [] if mesma_pessoa(nome, x["nome"])] + ([leitura] if leitura and leitura.get("partido") else [])
        lista = next((x for x in self.filiados.get(ibge) or [] if mesma_pessoa(nome, x["nome"])), None)
        if lista and (p.get("data") or "") > lista["lista_em"]:       # eleita depois da lista
            lista = None
        if lista and lista["partido"] and concorreu and not mesma(lista["partido"], concorreu) and lista["filiado_em"] <= ELEICAO_2024:
            # filiação de antes da eleição em partido que não é o da candidatura: registro que ficou para trás, não prova troca
            repete = repete or f"A lista de filiados do TSE de {_br(lista['lista_em'])} traz a pessoa no {lista['partido']} desde antes da candidatura pelo {concorreu}."
            lista = None
        em, filiado = (lista["lista_em"], lista["partido"]) if lista else ("", None)
        da_lista = filiado and (filiado, f"filiação de {_br(lista['filiado_em'])}, na lista do TSE de {_br(em)}", em, None)
        if lidas:
            x = max(lidas, key=lambda x: x["fonte_data"])
            if da_lista and not mesma(filiado, x["partido"]) and lista["filiado_em"] > x["fonte_data"]:       # filiou-se depois da matéria
                return self._com_posto_novo(da_lista, lista["filiado_em"], tse)
            depois = novo and novo[0] > x["fonte_data"] and not mesma(novo[1], x["partido"])
            # o registro do TSE costuma guardar a sigla velha; só vale mais que a matéria quando é mais novo e traz uma terceira
            if not depois or mesma(novo[1], da_eleicao):
                visto = depois and novo[0] <= (x.get("conferido_em") or "")        # quem leu o caso já comparou a matéria com este registro
                duvida = f"Depois da matéria, em {_br(novo[0])}, o TSE ainda registra a pessoa em posto do {novo[1]}." if depois and x["partido"] and not visto else None
                if em > x["fonte_data"] and em > (x.get("conferido_em") or ""):
                    if da_lista and mesma(filiado, x["partido"]):
                        duvida = None if not depois or em > novo[0] else duvida
                    elif da_lista:
                        duvida = f"Depois da matéria, a lista de filiados do TSE de {_br(em)} ainda trazia a pessoa no {filiado}."
                    elif x["partido"]:
                        duvida = f"Depois da matéria, a lista de filiados do TSE de {_br(em)} não trazia a pessoa em partido nenhum."
                return x["partido"], f"segundo {x['fonte']}" if x["partido"] else f"deixou o {x['deixou']}, segundo {x['fonte']}", x["fonte_data"], x["url"], duvida
        cand = p.get("cand_2026")
        if da_lista and not cand and (not novo or novo[0] <= em or mesma(novo[1], da_eleicao) and not mesma(filiado, da_eleicao)):
            return self._com_posto_novo(da_lista, lista["filiado_em"], tse)
        if lista and not filiado and not cand and (not novo or novo[0] <= em):
            repete = f"A lista de filiados do TSE de {_br(em)} não trazia a pessoa em partido nenhum."
        if novo and not (cand and novo[0] < RENUNCIA_2026 and not mesma(cand["partido"], novo[1])):
            outra = next((r for r in tse if not mesma(r[1], novo[1]) and (r[3] or r[0] > novo[0])), None)      # em posto de outro partido, ou mais novo que este
            duvida = outra and (f"O TSE também registra a pessoa em posto do {outra[1]}, desde {_br(outra[0])}." if outra[3] else
                                f"O TSE também registra a pessoa no {outra[1]} em {_br(outra[0])}.")
            if lista and not filiado and novo[0] <= em:
                duvida = repete
            return novo[1], REGISTRO_TSE[novo[2]][not novo[3]], novo[0], None, duvida
        if cand:
            return cand["partido"], "partido na eleição de 2026", "2026-10-04", None, None
        antiga = next((d for d in p.get("direcao") or [] if d[0] and mesma(d[1], da_eleicao)), None)
        if antiga:
            return antiga[1], DESDE_ANTES, antiga[0], None, repete
        if p.get("partido"):
            return da_eleicao, ("partido na eleição suplementar" if p.get("suplementar") else "partido na eleição de 2024") + (
                f", quando se chamava {p['partido']}" if da_eleicao != p["partido"] else ""), p["data"], None, repete
        for c in self.municipios[ibge].get("candidatos") or []:   # interino, ou município sem eleito no arquivo do TSE: o partido em que a pessoa concorreu
            if mesma_pessoa(nome, c[0]) or simples(nome) == simples(c[1]):
                return c[2], "partido na eleição de 2024", c[3], None, repete
        return (None,) * 5

    @staticmethod
    def _com_posto_novo(da_lista, filiado_em, tse):
        """A filiação da lista, com aviso quando um posto em vigor no TSE, mais novo que ela, traz outra sigla."""
        outro = next((r for r in tse if r[3] and r[0] > filiado_em and simples(r[1]) != simples(da_lista[0])), None)
        return *da_lista, outro and f"O TSE também registra a pessoa em posto do {outro[1]}, desde {_br(outro[0])}."

    def _migracao(self, ibge, partido, data):
        """Aviso de que a sigla pode ter mudado numa ida em grupo noticiada sem os nomes, para quem não tem prova mais nova que a notícia."""
        for x in self.migracoes:
            if partido and x["uf"] == self.municipios[ibge]["uf"] and simples(x["de"]) == simples(partido) and (data or "") < x["fonte_data"]:
                return f"{x['aviso']} ({x['fonte']}, {_br(x['fonte_data'])})."
        return None

    def _decidir(self, ibge):
        m, L = self.municipios[ibge], self.leituras.get(ibge)
        provas = sorted(self.provas[ibge], key=lambda p: p["data"], reverse=True)
        eleito, vice = m["eleito"], m["vice"]
        if L and L["situacao"] in ("vice", "vice_exercicio", "interino", "suplementar") and eleito and eleito["suplementar"] and (eleito["data"] or "") > (L["fonte_data"] or ""):
            L = None       # houve eleição depois da leitura
        motivo, desde = None, None

        # 1. ponto de partida: a leitura; senão a renúncia para concorrer; senão a eleição
        if L and L["situacao"] != "a_confirmar":
            papel, nome, sit, desde = self.quem(ibge, L["nome"]), L["nome"], L["situacao"], L["desde"]
        elif L and L.get("eleito_saiu"):       # morreu ou foi afastado, e ainda não se sabe quem assumiu
            papel, nome, sit = None, None, None
        elif eleito and eleito.get("cand_2026") and vice:
            papel, nome, sit, desde = "vice", vice["nome"], "vice", None
        elif eleito:
            papel, nome, sit, desde = "eleito", eleito["nome"], "suplementar" if eleito["suplementar"] else "eleito", None
        else:
            papel, nome, sit = None, None, None

        # quem assina ora "prefeito em exercício", ora só "prefeito", é substituto
        subst = [p for p in provas if p["fonte"] == "diario" and p["subst"]]
        provas = [p | {"subst": True} if p["fonte"] == "diario" and not p["subst"] and p["papel"] != "eleito" and any(
                      mesma_pessoa(p["nome"], q["nome"]) and self._dias(p["data"]) - self._dias(q["data"]) >= -30 for q in subst) else p for p in provas]

        desde_leitura = (L or {}).get("fonte_data") or ""
        mesmo = lambda p: nome and (p["papel"] == papel if papel in ("eleito", "vice") else mesma_pessoa(p["nome"], nome))
        titular = sit != "vice_exercicio"
        a_favor = [p for p in provas if mesmo(p) and not (p["subst"] and papel == "eleito")]
        contra = []
        ult_favor_ato = max((p["data"] for p in a_favor if p["fonte"] == "diario"), default="")
        for p in provas:
            if mesmo(p) or L and L.get("eleito_saiu") and p["papel"] == "eleito" and p["fonte"] != "diario":
                continue
            marca = p["desde"] or p["data"] if p["fonte"] == "cadsuas" else p["data"]
            if p["subst"] or p["fonte"] == "diario" and p["data"] <= ult_favor_ato:
                continue            # substituto assina junto com o titular; ato mais velho que o último do titular não conta
            if p["fonte"] == "site" and (not p["sozinho"] or a_favor):
                continue            # site atrasa: só pesa quando mostra um nome só e nada confirma o outro
            if L and marca <= desde_leitura and L["situacao"] != "a_confirmar":
                continue            # a leitura já levou isso em conta
            if p["fonte"] == "saude" and a_favor and p["papel"] != "vice":
                continue            # esse cadastro atrasa e às vezes guarda o prefeito do mandato passado; o vice ali é que é novidade
            if p["fonte"] in ("site", "saude") and L and L["situacao"] != "a_confirmar":
                continue
            if p["fonte"] in ("cadsuas", "saude") and ult_favor_ato > marca:
                continue            # cadastro mais velho que o ato assinado
            if p["fonte"] == "diario" and p["papel"] == "outro" and self._dias(p["desde"] or p["data"]) - self._dias(p["data"]) < 3:
                continue            # nome desconhecido numa assinatura só costuma ser erro de leitura do diário
            contra.append(p)

        # 2. duas fontes diferentes apontam a mesma outra pessoa, ou uma aponta e a eleição não ajuda: troca aceita
        outros = collections.defaultdict(set)
        for p in contra:
            outros[p["papel"] if p["papel"] != "outro" else "outro:" + " ".join(partes(p["nome"])[:1] + partes(p["nome"])[-1:])].add(p["fonte"])
        # Uma fonte só nunca troca o nome: em Nhandeara (SP) a prefeitura fechou o mandato do eleito no CadSUAS e ele voltou três meses depois
        forte = [k for k, f in outros.items() if len(f) >= 2]
        renunciou = bool(eleito and eleito.get("cand_2026"))
        unico = [k for k, f in outros.items() if f != {"saude"}] if not nome else []
        unico = unico if len(unico) == 1 else []
        if len(forte) == 1 and not a_favor or unico:
            escolhido = [p for p in contra if (forte or unico)[0] in (p["papel"], "outro:" + " ".join(partes(p["nome"])[:1] + partes(p["nome"])[-1:]))]
            papel, nome = escolhido[0]["papel"], max((p["nome"] for p in escolhido), key=len)
            sit = {"vice": "vice", "eleito": "eleito"}.get(papel, "outro")
            desde = next((p["desde"] for p in escolhido if p["fonte"] == "cadsuas"), None)
            a_favor, contra = escolhido, []
        if sit == "vice" and not desde:
            desde = next((p["desde"] for p in a_favor if p["fonte"] == "cadsuas" and (p["desde"] or "") > "2025-01-01"), None)

        # 3. substituto: nos primeiros dias é férias ou viagem e fica só anotado; depois disso, é ele quem está no cargo
        substituto, nota = None, None
        subs = [p for p in provas if p["subst"] and not mesmo(p) and p["data"] >= ult_favor_ato and self._dias(p["data"]) <= 30]
        if subs and titular and nome and not (L and L["situacao"] != "a_confirmar" and subs[0]["data"] <= desde_leitura):
            s = next((p for p in subs if p["fonte"] == "diario"), subs[0])
            dele = [p for p in subs if p["fonte"] == s["fonte"] and mesma_pessoa(p["nome"], s["nome"])]
            inicio = max(min(p["desde"] or p["data"] for p in dele), ult_favor_ato)
            dias = (dt.date.fromisoformat(s["data"]) - dt.date.fromisoformat(inicio)).days
            substituto = {"nome": self._nome(ibge, s), "papel": s["papel"], "desde": inicio, "data": s["data"], "url": s["url"], "dias": dias}
            if s["fonte"] == "diario" and s["papel"] != "eleito" and dias >= DIAS_SUBSTITUICAO[s["papel"]]:
                nota = f"Assina como prefeito em exercício no diário oficial desde {_br(inicio)}, pelo menos."
                papel, nome, sit, desde = s["papel"], max((p["nome"] for p in dele), key=len), "vice_exercicio" if s["papel"] == "vice" else "interino", None
                a_favor, contra, substituto = dele, [], None
                if L and L["situacao"] == "a_confirmar":
                    L = None

        # o interino que venceu a eleição suplementar segue interino até a posse
        if sit == "suplementar" and papel == "eleito" and not L and self._dias(eleito["data"]) <= DIAS_POSSE:
            antes = next((p["desde"] for p in a_favor if p["fonte"] == "cadsuas" and "2025-01-01" < (p["desde"] or "") < eleito["data"]), None)
            if antes:
                sit, desde, nota = "interino", antes, f"Venceu a eleição suplementar de {_br(eleito['data'])}; falta confirmar a posse."

        # 4. notícia de troca mais nova que a última prova datada
        prova_datada = max([p["data"] for p in a_favor if p["fonte"] == "diario"] + [desde_leitura] + ([RENUNCIA_2026] if renunciou else []), default="")
        recentes = sorted(self.alertas[ibge], key=lambda a: a["data"], reverse=True)
        posse = next((a for a in recentes if a["tipo"] == "entra" and papel in a["cita"]), None)
        if posse:                   # a notícia é da posse de quem já aparece aqui: confirma em vez de contradizer
            prova_datada = max(prova_datada, posse["data"])
        aviso = next((a for a in recentes if a["tipo"] in ("entra", "sai") and a["data"] > prova_datada), None)
        if aviso and L and L["situacao"] != "a_confirmar" and aviso["data"] <= L["lido_em"]:
            aviso = None            # quem leu o caso já tinha essa notícia

        # `so_situacao`: a leitura diz como a pessoa chegou ao cargo, em fonte antiga, e não prova que ela continua nele
        lido = L and L["situacao"] != "a_confirmar" and not L.get("so_situacao") and self._dias(L["lido_em"]) <= VALE["leitura"]
        confirmado = [[NOME_FONTE[p["fonte"]], p["data"], p["url"]] for p in sorted(a_favor, key=lambda p: ORDEM_FONTE.index(p["fonte"]))]
        if lido:
            confirmado.insert(0, [L["fonte"] or NOME_FONTE["leitura"], L["fonte_data"] or L["lido_em"], L["url"]])
        if posse:
            confirmado.insert(0, [posse["veiculo"], posse["data"], posse["url"]])
        vistos, unicos = set(), []
        for c in confirmado:
            if c[0] not in vistos and (c[0] in NOME_FONTE.values() or c[2] not in vistos):      # a mesma matéria não conta duas vezes
                vistos |= {c[0], c[2]}
                unicos.append(c)

        if not nome:
            motivo = (L or {}).get("obs") or "O arquivo do TSE não traz prefeito eleito e nenhuma outra fonte diz quem está no cargo."
        elif L and L["situacao"] == "a_confirmar" and not any(p["fonte"] == "diario" and p["data"] > L["lido_em"] for p in a_favor) and self._dias(L["lido_em"]) <= VALE["leitura"]:
            motivo = L["obs"]
        elif contra:
            p = contra[0]
            motivo = {"cadsuas": f"O CadSUAS, cadastro do MDS, traz {self._nome(ibge, p)}, desde {_br(p['desde'])}; falta uma segunda fonte.",
                      "diario": f"No diário oficial, {self._nome(ibge, p)}, assinou como prefeito em {_br(p['data'])}; falta uma segunda fonte.",
                      "saude": f"O relatório de gestão da saúde consultado em {_br(p['data'])} traz {self._nome(ibge, p)}; falta uma segunda fonte.",
                      "site": f"O site da prefeitura mostra {self._nome(ibge, p)}; falta uma segunda fonte."}[p["fonte"]]
            if renunciou and p["papel"] == "eleito":
                motivo = f"{self.nomear(eleito['urna'])} concorreu a {eleito['cand_2026']['cargo'].lower()} em 2026, o que obriga a renunciar, mas outra fonte ainda traz o nome."
        elif aviso:
            motivo = f"Notícia de {_br(aviso['data'])} fala em troca no cargo."
        elif not unicos:
            motivo = "Nenhuma fonte além da eleição confirmou o nome nos últimos meses." if not renunciou else \
                     "O eleito concorreu em 2026 e deixou o cargo; falta uma fonte que confirme a posse do vice."

        partido, partido_fonte, partido_data, partido_url, partido_duvida = self._partido(ibge, papel, nome, L if nome and L and L.get("nome") and mesma_pessoa(nome, L["nome"]) else None) if nome else (None,) * 5
        em_grupo = None if partido_duvida else self._migracao(ibge, partido, partido_data)
        partido_duvida = partido_duvida or em_grupo
        troca_partido = next((a for a in recentes if a["tipo"] == "partido" and (not a["cita"] or papel in a["cita"]) and a["data"] > (partido_data or "")), None)      # mais nova que a prova do partido
        processo = next((a for a in recentes if a["tipo"] == "processo" and a["data"] > max(prova_datada, (L or {}).get("lido_em") or "")), None)
        pessoa = self._pessoa(ibge, papel, nome) if nome else {}
        registros = {p["fonte"] for p in a_favor} - {"diario"}
        grau = None if motivo else "A" if lido or posse or any(p["fonte"] == "diario" for p in a_favor) else "B" if len(registros) >= 2 else "C"
        return {"nome": nome, "urna": pessoa.get("urna"), "papel": papel, "situacao": "a_confirmar" if motivo else sit, "sit_provavel": sit, "desde": desde,
                "partido": partido, "partido_fonte": partido_fonte, "partido_data": partido_data, "partido_url": partido_url, "partido_duvida": partido_duvida, "partido_em_grupo": bool(em_grupo), "confirmado_por": unicos,
                "conferido_em": max((c[1] for c in unicos if c[1]), default=None), "grau": grau, "motivo": motivo, "aviso": aviso, "aviso_partido": troca_partido, "processo": processo,
                "substituto": substituto, "obs": nota or ((L.get("obs") or None) if L and L["situacao"] != "a_confirmar" else None)}

    def _nome(self, ibge, p):
        q = self.municipios[ibge].get(p["papel"]) if p["papel"] in ("eleito", "vice") else None
        return self.nomear(q["urna"] if q else p["nome"]) + {"vice": ", eleito vice", "eleito": ", o eleito"}.get(p["papel"], "") * bool(q)

    # ------------------------------------------------------------ fila de leitura e cobertura
    def _montar_fila(self):
        """O que a leitura mensal precisa olhar: as dúvidas, os afastamentos (que mudam) e as notícias de troca de partido."""
        for ibge, n in self.no_cargo.items():
            m = self.municipios[ibge]
            por = "dúvida" if n["situacao"] == "a_confirmar" else "temporário" if n["situacao"] in ("vice_exercicio", "interino") else \
                  "substituição" if n["substituto"] and n["substituto"]["dias"] >= 7 else "processo" if n["processo"] else "partido" if n["aviso_partido"] or n["partido_duvida"] and not n["partido_em_grupo"] else None
            if por:
                self.fila.append({"ibge": ibge, "municipio": m["nome"], "uf": m["uf"], "pop": m["pop"], "por": por, "motivo": n["motivo"] or (por == "partido" and n["partido_duvida"]) or None, "nome": n["nome"],
                                  "eleito": (m["eleito"] or {}).get("nome"), "vice": (m["vice"] or {}).get("nome"),
                                  "manchetes": [[a["data"], a["titulo"], a["url"]] for a in self.alertas[ibge][:4]]})
        ordem = {"dúvida": 0, "temporário": 1, "substituição": 2, "processo": 3, "partido": 4}
        self.fila.sort(key=lambda x: (ordem[x["por"]], -(x["pop"] or 0)))

    def cobertura(self):
        n = list(self.no_cargo.values())
        conf = [x for x in n if x["situacao"] != "a_confirmar"]
        aud = [a for a in self.auditoria if a.get("resultado") in ("certo", "errado")]
        ultima = [a for a in aud if a["lido_em"] == max(x["lido_em"] for x in aud)]
        partido = lambda x: "nenhum" if not x["partido"] else "eleicao" if x["partido_fonte"].startswith("partido na eleição") else "tse" if x["partido_url"] is None else "lido"
        return {"municipios": len(n), "confirmados": len(conf), "a_confirmar": len(n) - len(conf),
                "graus": {g: sum(x["grau"] == g for x in conf) for g in "ABC"}, "partidos_por": dict(collections.Counter(map(partido, conf))),
                "auditoria_graus": {g: [sum(a["resultado"] == "certo" for a in aud if a.get("grau") == g), sum(a.get("grau") == g for a in aud)] for g in "ABC"},
                "duas_fontes": sum(len(x["confirmado_por"]) >= 2 for x in conf), "fora_do_eleito": sum(x["situacao"] != "eleito" for x in conf),
                "confirmados_30_dias": sum(bool(x["conferido_em"]) and len(x["conferido_em"]) >= 10 and self._dias(x["conferido_em"]) <= 30 for x in conf),
                "partido_atual": sum(bool(x["partido"]) and not x["partido_fonte"].startswith("partido na eleição") for x in conf),
                "partido_depois_da_eleicao": sum(bool(x["partido"]) and (x["partido_data"] or "") > ELEICAO_2024 for x in conf),
                "partido_em_duvida": sum(bool(x["partido_duvida"]) for x in conf), "partido_em_grupo": sum(x["partido_em_grupo"] for x in conf),
                "partido_mudou": sum(1 for k, x in self.no_cargo.items() if x["papel"] in ("eleito", "vice") and x["partido"] and self.municipios[k][x["papel"]]
                                     and simples(x["partido"]) != simples(NOME_NOVO.get(self.municipios[k][x["papel"]]["partido"], self.municipios[k][x["papel"]]["partido"]))),
                "auditados": len(aud), "auditados_certos": sum(a["resultado"] == "certo" for a in aud), "auditado_em": max((a["lido_em"] for a in aud), default=None),
                "auditoria_ultima": [sum(a["resultado"] == "certo" for a in ultima), len(ultima)],
                "lista_filiados": max((x["lista_em"] for xs in self.filiados.values() for x in xs), default=None),
                "auditoria_partido": [sum(a.get("partido_resultado") == r for a in self.auditoria) for r in ("certo", "errado")]}


def conferir_com_diarios(p):
    """Acerto dos graus B e C onde há ato assinado para comparar: {grau: [certos, conferidos]} e os casos diferentes.

    Refaz a decisão sem os diários e sem as leituras, só com os registros, e compara o nome com o de quem assinou como prefeito."""
    so_registros = Prefeitos(p.base, p.hoje, ({}, []), p.nomear, sem_diario=True).montar()
    conta, diferentes = {"B": [0, 0], "C": [0, 0]}, []
    for ibge, n in p.no_cargo.items():
        r = so_registros.no_cargo[ibge]
        if r["grau"] not in conta or n["situacao"] == "a_confirmar" or NOME_FONTE["diario"] not in {c[0] for c in n["confirmado_por"]}:
            continue
        certo = mesma_pessoa(n["nome"], r["nome"])
        conta[r["grau"]][0] += certo
        conta[r["grau"]][1] += 1
        if not certo:
            diferentes.append([ibge, r["grau"], r["nome"], n["nome"], n["situacao"], n["desde"]])
    return conta, diferentes
