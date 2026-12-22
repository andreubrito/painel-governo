"""Quem está no cargo de prefeito hoje, município por município, juntando as fontes pelo código do IBGE.

Não existe cadastro público que diga isso. O TSE diz quem foi ELEITO; o resto sai do cruzamento:

  leitura      caso em dúvida lido um a um, com a fonte (textos/prefeitos/, uma rodada por mês)
  diário       quem assinou como prefeito no diário oficial, com a data (coleta/diarios_municipais.py)
  CadSUAS      prefeito informado pela prefeitura ao MDS, com o mandato (coleta/cadsuas.py)
  site         nome que o site da prefeitura mostra (coleta/sites_prefeituras.py)
  TSE 2026     prefeito que concorreu a outro cargo teve de renunciar (coleta/prefeitos_tse.py)
  manchete     notícia de troca (coleta/noticias_prefeitos.py): avisa e põe na fila de leitura, não troca o nome

A regra é errar para o lado da dúvida. O nome só sai como "em exercício" se ao menos uma fonte além da eleição o confirma e
nenhuma mais nova o contradiz; senão sai "a confirmar", com o motivo e o eleito à vista. Cada nome leva a fonte e a data.
"""
import collections
import datetime as dt
import json
import os
import re

import duckdb

from .nomes import citada, mesma_pessoa, partes, simples

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEITURAS = os.path.join(RAIZ, "textos", "prefeitos")

# Por quantos dias cada prova vale
VALE = {"leitura": 60, "diario": 60, "cadsuas": 45, "site": 75}
DIAS_ALERTA = 45
DIAS_SUBSTITUICAO = 21      # substituto assinando há mais que isso, sem o titular, deixa de ser férias ou viagem
RENUNCIA_2026 = "2026-04-04"   # seis meses antes do primeiro turno de 04/10/2026

NOME_FONTE = {"leitura": "Leitura de notícia ou ato", "diario": "Diário oficial dos municípios", "cadsuas": "CadSUAS (MDS)", "site": "Site da prefeitura"}
SITUACAO = {
    "eleito": "eleito em 2024", "suplementar": "eleito em eleição suplementar", "vice": "vice que assumiu",
    "vice_exercicio": "vice em exercício, com o titular afastado", "interino": "interino, por vaga ou afastamento do prefeito e do vice",
    "outro": "assumiu o cargo", "a_confirmar": "a confirmar",
}

# ---------------------------------------------------------------- manchetes
_POSSE = r"(ASSUME|ASSUMIU|ASSUMIRA|VAI ASSUMIR|TOMA POSSE|TOMOU POSSE|E EMPOSSAD[OA]|EMPOSSAD[OA])"
ENTRA = [re.compile(x) for x in (
    rf"\b(VICE|PRESIDENTE D[AEO] CAMARA|VEREADORA?)\b.{{0,70}}\b{_POSSE}\b.{{0,50}}\b(PREFEIT(O|A|URA)|EXECUTIVO|COMANDO|CARGO)\b",
    rf"\b{_POSSE} (INTERINAMENTE |OFICIALMENTE |DEFINITIVAMENTE )?(A |O )?(COMANDO D[AEO] |CARGO D[EOA] |COMO |GESTAO D[AE] )?(NOV[OA] )?PREFEIT(O|A|URA)\b",
    r"\bNOV[OA] PREFEIT[OA]\b", r"\bPREFEIT[OA] (EM EXERCICIO|INTERIN[OA])\b",
    r"\bPREFEIT[OA]\b.{0,40}\b(REASSUME|RETORNA AO CARGO|VOLTA AO CARGO|RECONDUZID[OA])\b")]
SAI = [re.compile(x) for x in (
    r"\bPREFEIT[OA]\b[^,:]{0,45}\b(E|FOI|SAO|SERA) (NOVAMENTE )?(AFASTAD[OA]|PRES[OA]|DESTITUID[OA]|MORT[OA]|ASSASSINAD[OA])\b",
    r"\bPREFEIT[OA]\b[^,:]{0,45}\b(RENUNCIA|RENUNCIOU|MORRE|MORREU|FALECE|FALECEU|SE LICENCIA|SE AFASTA|PEDE LICENCA)\b",
    r"\b(AFASTA|AFASTOU|AFASTAMENTO D[EOA]|DESTITUI)\b.{0,20}\bPREFEIT[OA]\b", r"\bCOM PREFEIT[OA] (PRES[OA]|AFASTAD[OA])\b",
    r"\b(MORRE|MORREU|FALECE|RENUNCIA D[EOA])\b (O |A )?PREFEIT[OA]\b", r"\b(MORTE|EXECUCAO|ASSASSINATO) D[OA] PREFEIT[OA]\b")]
# Cassação costuma ter recurso, e eleito em suplementar ainda toma posse: entra na fila de leitura, sem pôr o nome em dúvida
PROCESSO = [re.compile(x) for x in (
    r"\b(CASSA|CASSAM|CASSOU|CASSACAO D[EOA])\b.{0,30}\b(MANDATOS?|DIPLOMAS?|PREFEIT[OA]|CHAPA)\b", r"\bPREFEIT[OA]\b[^,:]{0,45}\bCASSAD[OA]\b",
    r"\bELEICA?O(ES)? SUPLEMENTAR(ES)?\b", r"\bE? ?ELEIT[OA] PREFEIT[OA]\b")]
NAO_TROCA = re.compile(r"\b(EX (VICE )?PREFEIT|SUSPEIT|FILH[OA] D|NET[OA] D|ESPOSA|MARIDO D|MAE D|PAI D|CARRO (D|COM)|CONTRA (O |A )?(CARRO|PREFEIT)|FERIAS|VIAGEM|VIAJA|"
                       r"DURANTE|AUSENCIA|CANDIDAT|HA \d+ ANOS|(19\d\d|20[01]\d|202[0-4])\b|SECRETARI[AO]|DIRETORIA|COORDENADORIA|RESPONSABILIDADE|"
                       r"VICE PREFEIT[OA]( D[EOA]S? [A-Z ]{3,30})? (E|FOI|SE|RENUNCIA|MORRE|PEDE)\b|(AFASTAMENTO|CASSACAO|RENUNCIA|MORTE|PRISAO) D[OA] VICE|"
                       r"(MANTEM|REJEITA|NEGA|ARQUIVA|ARQUIVAD[OA]|DERRUBA|REVERTE|ANULA|SUSPENDE|ENCERRA|PEDE|PEDEM|PEDIDOS? DE|TENTA)\b.{0,40}\b(CASSACAO|AFASTAMENTO|CASSAR|"
                       r"AFASTAR|PRES[OA]|PRISAO)|CASSACAO .{0,40}\b(E |FOI )?(ARQUIVAD|SUSPENS|REJEITAD|ANULAD)A)")
_SIGLAS = "PL|PT|PSD|PP|MDB|UNIAO|PSB|PSDB|PDT|REPUBLICANOS|PODEMOS|AVANTE|SOLIDARIEDADE|PCDOB|PV|CIDADANIA|NOVO|PRD|MOBILIZA|DC|AGIR|PSOL|REDE|MISSAO"
PARTIDO = [re.compile(x) for x in (
    rf"\bPREFEIT[OA]\b.{{0,60}}\b(SE FILIA|FILIA SE|FILIOU SE|SE FILIOU|TROCA|TROCOU|DEIXA|DEIXOU|MIGRA|MIGROU|ANUNCIA (FILIACAO|SAIDA|IDA))( D?AO?| D?O| PARA O| PELO)? (PARTIDO|{_SIGLAS})\b",
    r"\bFILIACAO D[OA] PREFEIT[OA]\b")]


def quem_entra(titulo, pessoas, municipio):
    """Chaves das {chave: (nome, urna)} que são o sujeito da posse: o nome vem logo antes do verbo, sem vírgula no meio.
    Em "Com Fulano preso, Beltrana assume a prefeitura", só Beltrana."""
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
    if NAO_TROCA.search(t):
        return None
    for tipo, regras in (("sai", SAI), ("entra", ENTRA), ("processo", PROCESSO)):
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


class Prefeitos:
    def __init__(self, base, hoje=None, leituras=None):
        self.base = base
        self.hoje = hoje or dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date()
        self.leituras, self.auditoria = ler_leituras() if leituras is None else leituras
        self.municipios, self.no_cargo, self.fila = {}, {}, []
        self.provas = collections.defaultdict(list)       # ibge -> provas de quem está no cargo
        self.alertas = collections.defaultdict(list)      # ibge -> manchetes de troca ou de partido

    def _dias(self, iso):
        return (self.hoje - dt.date.fromisoformat(iso[:10])).days

    # ------------------------------------------------------------ montagem
    def montar(self):
        self._eleitos()
        self._cadsuas()
        self._diarios()
        self._sites()
        self._manchetes()
        for ibge in self.municipios:
            self.no_cargo[ibge] = self._decidir(ibge)
        self._montar_fila()
        return self

    def _eleitos(self):
        tse = _ler(os.path.join(self.base, "prefeitos_tse", "eleitos.json"), {})
        con = duckdb.connect()
        for ibge, cod, nome, uf, pop in con.execute(
                f"select ibge, tse, nome, uf, pop from read_parquet('{self.base}/municipios/municipios.parquet') where uf <> 'DF'").fetchall():
            if ibge == "2605459":      # Fernando de Noronha é distrito estadual e não elege prefeito
                continue
            e = tse.get(cod or "") or {}
            self.municipios[ibge] = {"nome": nome, "uf": uf, "pop": pop, "eleito": e.get("prefeito"), "vice": e.get("vice")}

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
                nome, desde, _ = max(vigentes, key=lambda x: x[1])
                self._prova(ibge, "cadsuas", nome, v["em"], desde=desde, url="https://aplicacoes.mds.gov.br/cadsuas/visualizarConsultaExterna.html")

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

    def _manchetes(self):
        d = _ler(os.path.join(self.base, "noticias_prefeitos", "manchetes.json"), {"manchetes": []})
        lugares = Lugares(self.municipios)
        for data, titulo, url, veiculo in d["manchetes"]:
            tipo = tipo_manchete(titulo) if self._dias(data) <= DIAS_ALERTA else None
            if not tipo:
                continue
            ks = lugares.achar(titulo, url)
            if len(ks) > 1:     # cidades de mesmo nome: o nome do prefeito no título desempata
                t = simples(titulo).split()
                ks = [k for k in ks if any(self.municipios[k][p] and citada(t, self.municipios[k][p]["nome"], self.municipios[k][p]["urna"], self.municipios[k]["nome"])
                                           for p in ("eleito", "vice"))]
            if len(ks) == 1:
                m = self.municipios[ks[0]]
                cita = quem_entra(titulo, {p: (m[p]["nome"], m[p]["urna"]) for p in ("eleito", "vice") if m[p]}, m["nome"])
                self.alertas[ks[0]].append({"tipo": tipo, "data": data, "titulo": titulo, "url": url, "veiculo": veiculo, "cita": cita})

    # ------------------------------------------------------------ decisão
    def _pessoa(self, ibge, papel, nome=None):
        p = self.municipios[ibge].get(papel)
        if p:
            return p
        return {"nome": nome, "urna": None, "partido": None}

    def _partido(self, ibge, papel, leitura):
        """(sigla, de onde veio, data) do partido atual, ou o da eleição, dito como tal."""
        if leitura and leitura.get("partido"):
            return leitura["partido"], f"{leitura['fonte']}", leitura["fonte_data"]
        p = self.municipios[ibge].get(papel) or {}
        direcao = [d for d in p.get("direcao") or [] if d[0] and (d[0] >= "2025" or simples(d[1]) == simples(p["partido"]))]
        cand = p.get("cand_2026")
        if direcao and not (cand and direcao[0][0] < "2026-04" and simples(cand["partido"]) != simples(direcao[0][1])):
            return direcao[0][1], "dirige o partido, segundo o TSE", direcao[0][0]
        if cand:
            return cand["partido"], "partido na eleição de 2026", "2026-10-04"
        if p.get("partido"):
            return p["partido"], "partido na eleição suplementar" if p.get("suplementar") else "partido na eleição de 2024", p["data"]
        return None, None, None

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
        elif eleito and eleito.get("cand_2026") and vice:
            papel, nome, sit, desde = "vice", vice["nome"], "vice", None
        elif eleito:
            papel, nome, sit, desde = "eleito", eleito["nome"], "suplementar" if eleito["suplementar"] else "eleito", None
        else:
            papel, nome, sit = None, None, None

        desde_leitura = (L or {}).get("fonte_data") or ""
        mesmo = lambda p: nome and (p["papel"] == papel if papel in ("eleito", "vice") else mesma_pessoa(p["nome"], nome))
        titular = sit != "vice_exercicio"
        a_favor = [p for p in provas if mesmo(p) and not (p["subst"] and papel == "eleito")]
        contra = []
        ult_favor_ato = max((p["data"] for p in a_favor if p["fonte"] == "diario"), default="")
        for p in provas:
            if mesmo(p):
                continue
            marca = p["desde"] or p["data"] if p["fonte"] == "cadsuas" else p["data"]
            if p["fonte"] == "diario" and (p["subst"] or p["data"] <= ult_favor_ato):
                continue            # substituto assina junto com o titular; ato mais velho que o último do titular não conta
            if p["fonte"] == "site" and (not p["sozinho"] or a_favor):
                continue            # site atrasa: só pesa quando mostra um nome só e nada confirma o outro
            if L and marca <= desde_leitura and L["situacao"] != "a_confirmar":
                continue            # a leitura já levou isso em conta
            if p["fonte"] == "site" and L and L["situacao"] != "a_confirmar":
                continue
            if p["fonte"] == "cadsuas" and ult_favor_ato > marca:
                continue            # cadastro mais velho que o ato assinado
            if p["fonte"] == "diario" and p["papel"] == "outro" and self._dias(p["desde"] or p["data"]) - self._dias(p["data"]) < 3:
                continue            # nome desconhecido numa assinatura só costuma ser erro de leitura do diário
            contra.append(p)

        # 2. duas fontes diferentes apontam a mesma outra pessoa, ou uma aponta e a eleição não ajuda: troca aceita
        outros = collections.defaultdict(set)
        for p in contra:
            outros[p["papel"] if p["papel"] != "outro" else "outro:" + " ".join(partes(p["nome"])[:1] + partes(p["nome"])[-1:])].add(p["fonte"])
        forte = [k for k, f in outros.items() if len(f) >= 2 and "site" not in f or len(f) >= 3]
        renunciou = bool(eleito and eleito.get("cand_2026"))
        if len(forte) == 1 and not a_favor or (not nome and len(outros) == 1):
            escolhido = [p for p in contra if (forte or list(outros))[0] in (p["papel"], "outro:" + " ".join(partes(p["nome"])[:1] + partes(p["nome"])[-1:]))]
            papel, nome = escolhido[0]["papel"], max((p["nome"] for p in escolhido), key=len)
            sit = {"vice": "vice", "eleito": "eleito"}.get(papel, "outro")
            desde = next((p["desde"] for p in escolhido if p["fonte"] == "cadsuas"), None)
            a_favor, contra = escolhido, []
        if sit == "vice" and not desde:
            desde = next((p["desde"] for p in a_favor if p["fonte"] == "cadsuas" and (p["desde"] or "") > "2025-01-01"), None)

        # 3. substituto assinando há semanas, sem o titular: não é férias
        substituto = None
        subs = [p for p in provas if p["fonte"] == "diario" and p["subst"] and not mesmo(p) and p["data"] >= ult_favor_ato]
        if subs and titular and sit != "a_confirmar":
            s = subs[0]
            inicio = min(p["desde"] or p["data"] for p in subs if mesma_pessoa(p["nome"], s["nome"]))
            tempo = (dt.date.fromisoformat(s["data"]) - dt.date.fromisoformat(max(inicio, ult_favor_ato or inicio))).days
            substituto = {"nome": self._nome(ibge, s), "desde": inicio, "data": s["data"], "url": s["url"], "dias": tempo}

        # 4. notícia de troca mais nova que a última prova datada
        prova_datada = max([p["data"] for p in a_favor if p["fonte"] == "diario"] + [desde_leitura] + ([RENUNCIA_2026] if renunciou else []), default="")
        recentes = sorted(self.alertas[ibge], key=lambda a: a["data"], reverse=True)
        posse = next((a for a in recentes if a["tipo"] == "entra" and papel in a["cita"]), None)
        if posse:                   # a notícia é da posse de quem já aparece aqui: confirma em vez de contradizer
            prova_datada = max(prova_datada, posse["data"])
        aviso = next((a for a in recentes if a["tipo"] in ("entra", "sai") and a["data"] > prova_datada), None)
        if aviso and L and L["situacao"] != "a_confirmar" and aviso["data"] <= L["lido_em"]:
            aviso = None            # quem leu o caso já tinha essa notícia

        lido = L and L["situacao"] != "a_confirmar" and self._dias(L["lido_em"]) <= VALE["leitura"]
        confirmado = [[NOME_FONTE[p["fonte"]], p["data"], p["url"]] for p in sorted(a_favor, key=lambda p: ("diario", "cadsuas", "site").index(p["fonte"]))]
        if lido:
            confirmado.insert(0, [L["fonte"] or NOME_FONTE["leitura"], L["fonte_data"] or L["lido_em"], L["url"]])
        if posse:
            confirmado.insert(0, [posse["veiculo"], posse["data"], posse["url"]])
        vistos, unicos = set(), []
        for c in confirmado:
            if c[0] not in vistos:
                vistos.add(c[0])
                unicos.append(c)

        if not nome:
            motivo = (L or {}).get("obs") or "O arquivo do TSE não traz prefeito eleito e nenhuma outra fonte diz quem está no cargo."
        elif L and L["situacao"] == "a_confirmar" and not any(p["fonte"] == "diario" and p["data"] > L["lido_em"] for p in a_favor) and self._dias(L["lido_em"]) <= VALE["leitura"]:
            motivo = L["obs"]
        elif contra:
            p = contra[0]
            motivo = {"cadsuas": f"O cadastro do MDS traz {self._nome(ibge, p)} desde {_br(p['desde'])}.",
                      "diario": f"{self._nome(ibge, p)} assinou como prefeito em {_br(p['data'])}.",
                      "site": f"O site da prefeitura mostra {self._nome(ibge, p)}."}[p["fonte"]]
            if renunciou and p["papel"] == "eleito":
                motivo = f"{eleito['urna'].title()} concorreu a {eleito['cand_2026']['cargo'].lower()} em 2026, o que obriga a renunciar, mas outra fonte ainda traz o nome."
        elif aviso:
            motivo = f"Notícia de {_br(aviso['data'])} fala em troca no cargo."
        elif substituto and substituto["dias"] >= DIAS_SUBSTITUICAO:
            motivo = f"{substituto['nome']} assina como prefeito em exercício desde {_br(substituto['desde'])}."
        elif not unicos:
            motivo = "Nenhuma fonte além da eleição confirmou o nome nos últimos meses." if not renunciou else \
                     "O eleito concorreu em 2026 e deixou o cargo; falta uma fonte que confirme a posse do vice."

        partido, partido_fonte, partido_data = self._partido(ibge, papel, L if nome and L and L.get("nome") and mesma_pessoa(nome, L["nome"]) else None) if nome else (None,) * 3
        troca_partido = next((a for a in recentes if a["tipo"] == "partido"), None)
        processo = next((a for a in recentes if a["tipo"] == "processo" and a["data"] > max(prova_datada, (L or {}).get("lido_em") or "")), None)
        pessoa = self._pessoa(ibge, papel, nome) if nome else {}
        return {"nome": nome, "urna": pessoa.get("urna"), "papel": papel, "situacao": "a_confirmar" if motivo else sit, "sit_provavel": sit, "desde": desde,
                "partido": partido, "partido_fonte": partido_fonte, "partido_data": partido_data, "confirmado_por": unicos,
                "conferido_em": max((c[1] for c in unicos if c[1]), default=None), "motivo": motivo, "aviso": aviso, "aviso_partido": troca_partido, "processo": processo,
                "substituto": substituto, "obs": (L or {}).get("obs") or None if L and L["situacao"] != "a_confirmar" else None}

    def _nome(self, ibge, p):
        q = self.municipios[ibge].get(p["papel"]) if p["papel"] in ("eleito", "vice") else None
        return f"{(q['urna'] if q else p['nome']).title()}" + {"vice": ", eleito vice,", "eleito": ", o eleito,"}.get(p["papel"], ",").rstrip(",") * bool(q)

    # ------------------------------------------------------------ fila de leitura e cobertura
    def _montar_fila(self):
        """O que a leitura mensal precisa olhar: as dúvidas, os afastamentos (que mudam) e as notícias de troca de partido."""
        for ibge, n in self.no_cargo.items():
            m = self.municipios[ibge]
            por = "dúvida" if n["situacao"] == "a_confirmar" else "temporário" if n["situacao"] in ("vice_exercicio", "interino") else \
                  "substituição" if n["substituto"] and n["substituto"]["dias"] >= 7 else "processo" if n["processo"] else "partido" if n["aviso_partido"] else None
            if por:
                self.fila.append({"ibge": ibge, "municipio": m["nome"], "uf": m["uf"], "pop": m["pop"], "por": por, "motivo": n["motivo"], "nome": n["nome"],
                                  "eleito": (m["eleito"] or {}).get("nome"), "vice": (m["vice"] or {}).get("nome"),
                                  "manchetes": [[a["data"], a["titulo"], a["url"]] for a in self.alertas[ibge][:4]]})
        ordem = {"dúvida": 0, "temporário": 1, "substituição": 2, "processo": 3, "partido": 4}
        self.fila.sort(key=lambda x: (ordem[x["por"]], -(x["pop"] or 0)))

    def cobertura(self):
        n = list(self.no_cargo.values())
        conf = [x for x in n if x["situacao"] != "a_confirmar"]
        aud = [a for a in self.auditoria if a.get("resultado") in ("certo", "errado")]
        return {"municipios": len(n), "confirmados": len(conf), "a_confirmar": len(n) - len(conf),
                "duas_fontes": sum(len(x["confirmado_por"]) >= 2 for x in conf), "fora_do_eleito": sum(x["papel"] != "eleito" for x in conf),
                "confirmados_30_dias": sum(bool(x["conferido_em"]) and len(x["conferido_em"]) >= 10 and self._dias(x["conferido_em"]) <= 30 for x in conf),
                "partido_atual": sum(bool(x["partido_fonte"]) and not x["partido_fonte"].startswith("partido na eleição") for x in conf),
                "partido_mudou": sum(1 for k, x in self.no_cargo.items() if x["papel"] in ("eleito", "vice") and x["partido"] and self.municipios[k][x["papel"]]
                                     and simples(x["partido"]) != simples(self.municipios[k][x["papel"]]["partido"])),
                "auditados": len(aud), "auditados_certos": sum(a["resultado"] == "certo" for a in aud), "auditado_em": max((a["lido_em"] for a in aud), default=None)}
