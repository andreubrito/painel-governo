"""Coletor das notícias das agências oficiais: Agência Câmara, Agência Senado, Agência Gov, Agência Brasil e, sobre o Supremo, a Advocacia-Geral da União.

Serviços (testados em 29/12/2026; todos permitem a leitura no robots.txt):
  www.camara.leg.br/noticias/ultimas?pagina=N               lista da Agência Câmara, 10 por página, com título, hora e tema
  www.camara.leg.br/noticias/{id}-{titulo}                  a notícia, com a ligação oficial para a ficha do projeto de que trata
  www12.senado.leg.br/noticias/ultimas/N                    lista da Agência Senado, 25 por página
  www12.senado.leg.br/noticias/materias/{data}/{titulo}     a notícia, com as proposições e as etiquetas que a agência dá, senador inclusive
  agenciagov.ebc.com.br/RSS                                 as 15 mais novas da Agência Gov; a página de cada uma diz de que ministério veio ("Via MEC")
  agenciabrasil.ebc.com.br/rss/{editoria}/feed.xml          as 10 mais novas de cada editoria da Agência Brasil, com o texto
  www.gov.br/agu/pt-br/search_rss?SearchableText=STF        as 15 notícias mais novas da Advocacia-Geral da União que citam o Supremo (testado em 30/12/2026)
A página de notícias de cada deputado (/deputados/{id}/todas-noticias) fica fechada a robô no robots.txt da Câmara: não é usada.

Cada canal guarda poucas notícias, e a lista anda: por isso a coleta acumula. A cada execução lê o que saiu desde a última e, no tempo que
sobra, volta no passado até completar `DIAS_GUARDA`. Do texto ficam só as citações que ligam a notícia a uma ficha do site (nome, partido e
estado do parlamentar, projeto, cidade e ministério); o texto não é guardado nem publicado. Quem casa a citação com a ficha é
tratamento/manchetes.py, por regra fixa.
"""
import datetime as dt
import email.utils
import html
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

from .http import FalhaDeColeta, baixar, gravar_json, porque, resta_do_prazo

DIAS_GUARDA = 365
SEGUNDOS = int(os.environ.get("PAINEL_MANCHETES_SEGUNDOS", "240"))     # para as listas e as notícias de uma execução; o que faltar fica para a próxima
LEITURA = 1               # muda quando a leitura do texto muda: a notícia lida pela regra antiga é lida de novo
TENTATIVAS = 3            # notícia que não abre em três execuções sai da fila
LEITORES = 4              # pedidos ao mesmo tempo a cada casa
FUSO = dt.timezone(dt.timedelta(hours=-3))
PAGINA = {"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}
CAMARA, SENADO = "https://www.camara.leg.br", "https://www12.senado.leg.br"
GOV = "https://agenciagov.ebc.com.br/RSS"
BRASIL = "https://agenciabrasil.ebc.com.br/rss/{}/feed.xml"
AGU = "https://www.gov.br/agu/pt-br/search_rss?SearchableText=STF&portal_type=collective.nitf.content&sort_on=Date&sort_order=reverse"
EDITORIAS = ("politica", "economia", "justica", "geral", "saude", "educacao", "direitos-humanos", "ultimasnoticias")
PAUSA_BRASIL = 10         # segundos entre um pedido e outro, como pede o robots.txt da Agência Brasil
VEICULOS = {"camara": "Agência Câmara", "senado": "Agência Senado", "gov": "Agência Gov", "brasil": "Agência Brasil", "agu": "Advocacia-Geral da União"}
POR_PAGINA = {"camara": 10, "senado": 25}
UFS = "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split()

# "deputado Lucas Redecker (PSD-RS)": as agências escrevem partido e estado na primeira citação. Guarda as palavras antes do parêntese
_PESSOA = re.compile(r"([^()\n]{2,90}?)\s*\(\s*([A-Za-zÀ-ÿ. ]{2,24}?)\s*[-–—/]\s*(" + "|".join(UFS) + r")\s*\)")
_CIDADE = re.compile(r"([^()\n]{2,70}?)\s*\(\s*(" + "|".join(UFS) + r")\s*\)")
_TIPOS = (("projeto de lei complementar", "PLP"), ("projeto de lei do congresso nacional", "PLN"), ("projeto de lei do congresso", "PLN"), ("projeto de lei", "PL"),
          ("proposta de emenda à constituição", "PEC"), ("proposta de emenda constitucional", "PEC"), ("medida provisória", "MPV"), ("projeto de decreto legislativo", "PDL"),
          ("plp", "PLP"), ("pln", "PLN"), ("pl", "PL"), ("pec", "PEC"), ("mpv", "MPV"), ("mp", "MPV"), ("pdl", "PDL"), ("prs", "PRS"), ("veto", "VET"), ("vet", "VET"))
_PROPOSICAO = re.compile(r"\b(" + "|".join(t for t, _ in _TIPOS) + r")\s*(?:\([A-Z]+\)\s*)?(?:n[ºo°.]*\s*)?(\d{1,3}(?:\.\d{3})+|\d{1,5})\s*(?:/|,? de )\s*(\d{4}|\d{2})\b", re.I)
# as normas que uma notícia cita: "Lei Complementar (LC) nº 214/2025", "Emenda Constitucional nº 141, de 5 de agosto de 2026"
_LEI = re.compile(r"\b(Lei Complementar|Lei|Emenda Constitucional|LC|EC)\s*(?:\([A-Z]+\)\s*)?n?[ºo°.]*\s*(\d{1,3}(?:\.\d{3})+|\d{2,5})\s*(?:/|,? de (?:\d{1,2}º? de [a-zç]+ de )?)(\d{4})\b")
_LEIS = {"LC": "Lei Complementar", "EC": "Emenda Constitucional"}
_SUPREMO = re.compile(r"\b(?:STF|Supremo)\b")
# "ex-ministro da Saúde" fala por si, e não pelo ministério
_MINISTERIO = re.compile(r"(?<![Ee]x-)(?<![Ee]x )\b((?:[Mm]inist(?:ério|ro|ra)s?\s+d[aeo]s?\s+[A-ZÀ-Ý]|Casa Civil|Advocacia-Geral da União|Controladoria-Geral da União|Secretaria-Geral|"
                         r"Secretaria de (?:Relações|Comunicação)|Gabinete de Segurança)[^.;:!?()\n]{0,60})")


def _agora():
    return dt.datetime.now(FUSO).replace(second=0, microsecond=0, tzinfo=None)


def paragrafos(h):
    """O texto de um trecho de página, um parágrafo por linha."""
    h = re.sub(r"(?is)<(script|style|svg|iframe|figure|template)\b.*?</\1>|<!--.*?-->", " ", h or "")
    h = re.sub(r"(?i)</(?:p|li|h\d|div|tr|td|blockquote|ul|ol|section|article|aside|em)>|<br\s*/?>|<(?:p|div|li|h\d)\b[^>]*>", "\n", h)
    h = html.unescape(re.sub(r"<[^>]+>", "", h)).replace("\xa0", " ").replace("\u200b", "")
    return [x for x in (re.sub(r"\s+", " ", l).strip() for l in h.split("\n")) if x]


def proposicoes(texto):
    """As proposições que um texto cita, na chave do site: "Projeto de Lei 570/25" e "PL 570/2025" dão "PL-570-2025"."""
    out = []
    for t, n, ano in _PROPOSICAO.findall(texto):
        sigla = dict(_TIPOS)[re.sub(r"\s+", " ", t.lower())]
        if len(ano) == 2:
            ano = ("19" if int(ano) > 50 else "20") + ano
        if 1988 <= int(ano) <= _agora().year + 1:
            out.append(f"{sigla}-{int(n.replace('.', ''))}-{ano}")
    return list(dict.fromkeys(out))


def leis(texto):
    """As leis e emendas à Constituição que um texto cita, como o site as escreve: "Lei Complementar 214/2025"."""
    return list(dict.fromkeys(f"{_LEIS.get(t, t)} {int(n.replace('.', '')):,}/{a}".replace(",", ".") for t, n, a in _LEI.findall(texto)))


def citacoes(titulo, apoio, corpo):
    """O que liga a notícia a uma ficha. Cada pessoa e cada cidade leva onde aparece primeiro: 1 na linha de apoio ou no primeiro parágrafo, 2 no resto."""
    abre = [x for x in [apoio] if x] + corpo[:1]
    pessoas, cidades, projetos = {}, {}, {}
    for i, p in enumerate(abre + corpo[1:]):
        onde = 1 if i < len(abre) else 2
        for antes, _, uf in _PESSOA.findall(p):
            pessoas.setdefault((" ".join(re.split(r"[,;:!?“”\"]\s*", antes)[-1].split()[-7:]), uf), onde)
        for antes, uf in _CIDADE.findall(p):
            cidades.setdefault((" ".join(re.split(r"[,;:!?“”\"]\s*", antes)[-1].split()[-6:]), uf), onde)
        for x in proposicoes(p):
            projetos.setdefault(x, onde)
    for x in proposicoes(titulo):
        projetos[x] = 0
    return {"p": [[n, u, o] for (n, u), o in pessoas.items() if n], "c": [[n, u, o] for (n, u), o in cidades.items() if n], "x": [[k, o] for k, o in projetos.items()],
            "g": list(dict.fromkeys(m.strip() for p in [titulo, *abre] for m in _MINISTERIO.findall(p)))[:8]}


# ---------------------------------------------------------------------------------------------------- Câmara e Senado
def lista_camara(n):
    h = baixar(f"{CAMARA}/noticias/ultimas?pagina={n}", tentativas=3, tempo=40, cabecalhos=PAGINA).decode("utf-8", "replace")
    out = []
    for item in h.split('class="l-lista-noticias__item"')[1:]:
        a = re.search(r'<a href="(https://www\.camara\.leg\.br/noticias/\d+-[^"]*)"[^>]*>(.*?)</a>', item, re.S)
        q = re.search(r"(\d\d)/(\d\d)/(\d{4}) (\d\d):(\d\d)", item)
        r = re.search(r'g-chamada__retranca">(.*?)<', item, re.S)
        if a and q:
            out.append([f"{q[3]}-{q[2]}-{q[1]}T{q[4]}:{q[5]}", html.unescape(a[1]), " ".join(paragrafos(a[2])), html.unescape((r[1] if r else "")).strip()])
    if not out:
        raise FalhaDeColeta(f"{CAMARA}/noticias/ultimas?pagina={n}: a lista veio sem notícia")
    return out


def lista_senado(n):
    h = baixar(f"{SENADO}/noticias/ultimas/{n}", tentativas=3, tempo=40, cabecalhos=PAGINA).decode("utf-8", "replace")
    out = []
    for item in h.split('<div class="border-bottom-d d-flow-root">')[1:]:
        a = re.search(r'<a href="(/noticias/[^"]+)">\s*<span class="eta[^"]*">(.*?)</span>', item, re.S)
        q = re.search(r"(\d\d)/(\d\d)/(\d{4}) (\d\d)h(\d\d)", item)
        if a and q:
            out.append([f"{q[3]}-{q[2]}-{q[1]}T{q[4]}:{q[5]}", SENADO + html.unescape(a[1]), " ".join(paragrafos(a[2])), ""])
    if not out:
        raise FalhaDeColeta(f"{SENADO}/noticias/ultimas/{n}: a lista veio sem notícia")
    return out


def ler_camara(url):
    h = baixar(url, tentativas=2, tempo=40, cabecalhos=PAGINA).decode("utf-8", "replace")
    h = re.sub(r"(?is)<(script|style|svg)\b.*?</\1>", " ", h)
    a = h.find('class="materia"')
    fim = h.find("materia__disclaimer", a)
    if a < 0 or fim < 0:
        raise FalhaDeColeta(f"{url}: página sem o texto da notícia")
    apoio = re.search(r'class="materia__subtitulo">(.*?)</div>', h[a:fim], re.S)
    titulo = re.search(r'class="materia__titulo">(.*?)</h\d>', h[a:fim], re.S)
    corpo = h[a:fim].split("materia__links", 1)[-1]
    corpo = corpo.split("</aside>", 1)[-1]
    oficiais = list(dict.fromkeys(re.findall(r"fichadetramitacao\?idProposicao=(\d+)", html.unescape(h[a:h.find('class="veja-tambem', fim)]))))
    return {**citacoes(" ".join(paragrafos(titulo[1])) if titulo else "", " ".join(paragrafos(apoio[1])) if apoio else "", _sem_legenda(corpo)), "o": oficiais}


def _sem_legenda(corpo):
    """Os parágrafos do texto, sem o crédito e a legenda das fotos, que abrem a página e tomariam o lugar do primeiro parágrafo."""
    corpo = re.sub(r'(?is)<div class="midia-(?:creditos|legenda)">.*?</div>', " ", corpo)
    return [p for p in paragrafos(corpo) if len(p) > 25]


def ler_senado(url):
    h = baixar(url, tentativas=2, tempo=40, cabecalhos=PAGINA).decode("utf-8", "replace")
    h = re.sub(r"(?is)<(script|style|svg)\b.*?</\1>", " ", h)
    a, fim = h.find('id="materia"'), h.find("Reprodução autorizada mediante")
    if a < 0:
        raise FalhaDeColeta(f"{url}: página sem o texto da notícia")
    titulo = re.search(r"<h1[^>]*>(.*?)</h1>", h[a:], re.S)
    corpo = h[a:fim if fim > a else None]
    corpo = re.sub(r'(?is)^.*?<div class="clearfix"></div>', " ", corpo, count=1)
    corpo = re.sub(r'(?is)<div class="carousel-materia.*?(?=<p\b)', " ", corpo, count=1)
    depois = h[fim if fim > a else a:]
    etiquetas = [html.unescape(x).strip() for x in re.findall(r'/noticias/tags/[^"]*">([^<]+)</a>', depois)]
    bloco = re.search(r"Proposi[çc][õo]es legislativas</h4>(.*?)</ul>", h, re.S)
    oficiais = proposicoes(" ; ".join(paragrafos(bloco[1]))) if bloco else []
    return {**citacoes(" ".join(paragrafos(titulo[1])) if titulo else "", "", [p for p in paragrafos(corpo) if len(p) > 25]),
            "o": oficiais, "e": [x for x in dict.fromkeys(etiquetas) if re.match(r"(?:Senador|Senadora|Deputad[oa](?: Federal)?|Minist[eé]rio|Ministr[oa]) ", x, re.I)]}


LISTA = {"camara": lista_camara, "senado": lista_senado}
LER = {"camara": ler_camara, "senado": ler_senado}
SERVE = {"camara": lambda u: True, "senado": lambda u: "/noticias/materias/" in u}      # áudio e vídeo do Senado repetem a notícia escrita


def casa(nome, d, corte, fim, log):
    """Lê a lista de uma casa do ponto em que parou, dos dois lados, e depois as notícias, da mais nova para a mais velha, até `fim`."""
    e = d["casas"].setdefault(nome, {"ate": None, "fundo": None, "listadas": 0})
    fila = {x[1]: x for x in d["fila"] if x[4] == nome}
    lidas = {x["l"]: x for x in d["noticias"] if x["v"] == nome}
    novas = {}

    def junta(itens):
        for q, url, titulo, tema in itens:
            if url in lidas:
                lidas[url].update(q=q, t=titulo)              # a agência corrige título depois de publicar
            if SERVE[nome](url) and q[:10] >= corte and (url not in lidas or lidas[url].get("n") != LEITURA):
                novas[url] = [q, url, titulo, tema, nome, (fila.get(url) or [0] * 6)[5]]

    # 1. o que saiu desde a última leitura
    ate, vistas, n = e["ate"], [], 1
    while True:
        pagina = LISTA[nome](n)
        junta(pagina)
        vistas += [x for x in pagina if not ate or x[0] > ate]
        if not ate or pagina[-1][0] <= ate or time.time() > fim:
            break
        n += 1
    e["listadas"] += len({x[1] for x in vistas})
    e["ate"] = max([x[0] for x in vistas] + [ate or ""])
    if not e["fundo"]:
        e["fundo"] = vistas[-1][0]
    fila.update(novas)
    # 2. o passado, até um ano: lista só o que dá para ler nesta execução
    meta = time.time() + 0.25 * max(0, fim - time.time())
    with ThreadPoolExecutor(LEITORES) as ex:
        while e["fundo"][:10] > corte and len(fila) < 2000 and time.time() < meta:
            n = e["listadas"] // POR_PAGINA[nome] + 1
            novas.clear()
            for pagina in ex.map(LISTA[nome], range(n, n + LEITORES)):
                junta(pagina)
                mais = {x[1] for x in pagina if x[0] <= e["fundo"]}
                e["listadas"] += len(mais) if mais else len(pagina)
                e["fundo"] = min(e["fundo"], pagina[-1][0])
            fila.update(novas)

        # 3. as notícias
        def ler(x):
            if time.time() > fim:
                return x, None
            try:
                return x, LER[nome](x[1])
            except Exception as erro:
                return x, erro
        erros, n = [], 0
        for x, r in ex.map(ler, sorted(fila.values(), reverse=True)):
            if r is None:
                continue
            if isinstance(r, Exception):
                erros.append(r)
                x[5] += 1
                if x[5] >= TENTATIVAS:
                    fila.pop(x[1])
                continue
            fila.pop(x[1])
            lidas[x[1]] = {"v": nome, "q": x[0], "t": x[2], "l": x[1], "r": x[3], "n": LEITURA, **r}
            n += 1
    log(f"  manchetes, {VEICULOS[nome]}: {n} notícias lidas, {len(lidas)} guardadas desde {min((x['q'] for x in lidas.values()), default='—')[:10]}, {len(fila)} na fila")
    if erros and not n:
        raise FalhaDeColeta(f"nenhuma notícia abriu; {porque(erros)}")
    return list(lidas.values()), list(fila.values()), len(erros)


# ---------------------------------------------------------------------------------------------------- Agência Gov e Agência Brasil
def _itens(url):
    raiz = ET.fromstring(baixar(url, tentativas=3, tempo=40, cabecalhos=PAGINA))
    out = []
    for i in raiz.iter():
        if i.tag.split("}")[-1] == "item":
            x = {}
            for c in i:
                x.setdefault(c.tag.split("}")[-1], []).append((c.text or "").strip())
            out.append(x)
    if not out:
        raise FalhaDeColeta(f"{url}: canal sem notícia")
    return out


def gov(d, corte, log):
    lidas = {x["l"]: x for x in d["noticias"] if x["v"] == "gov"}
    novas = [x for x in _itens(GOV) if x["link"][0] not in lidas or lidas[x["link"][0]].get("n") != LEITURA]
    erros = []

    def ler(x):
        url = x["link"][0]
        try:
            h = baixar(url, tentativas=2, tempo=40, cabecalhos=PAGINA).decode("utf-8", "replace")
        except Exception as e:
            erros.append(e)
            return None
        via = re.search(r'assinatura-noticia-conteudo">\s*(.*?)\s*</div>', h, re.S)
        a = h.find('id="data-publicacao"')
        fim = h.find("A reprodução é gratuita", a)
        corpo = [p for p in paragrafos(re.sub(r'(?is)<div class="foto-com-creditos">.*?</div>\s*</div>', " ", h[a:fim if fim > 0 else None])) if len(p) > 60]
        q = dt.datetime.fromisoformat(x["date"][0].replace("Z", "+00:00")).astimezone(FUSO)
        titulo, apoio = html.unescape(x["title"][0]), " ".join(paragrafos((x.get("description") or [""])[0]))
        via = re.sub(r"^.*?\bvia\b\s*", "", " ".join(paragrafos(via[1])), flags=re.I) if via and re.search(r"\bvia\b", via[1], re.I) else ""
        return {"v": "gov", "q": q.strftime("%Y-%m-%dT%H:%M"), "t": titulo, "l": url, "r": "", "n": LEITURA, **citacoes(titulo, apoio, corpo), "o": [], "via": via}
    with ThreadPoolExecutor(LEITORES) as ex:
        achadas = [x for x in ex.map(ler, novas) if x]
    if novas and not achadas:
        raise FalhaDeColeta(f"nenhuma notícia abriu; {porque(erros)}")
    lidas.update({x["l"]: x for x in achadas})
    log(f"  manchetes, Agência Gov: {len(achadas)} notícias lidas, {len(lidas)} guardadas")
    return list(lidas.values()), [], len(erros)


def brasil(d, corte, log):
    lidas = {x["l"]: x for x in d["noticias"] if x["v"] == "brasil"}
    erros, n = [], 0
    for i, ed in enumerate(EDITORIAS):
        if i:
            time.sleep(PAUSA_BRASIL)
        try:
            itens = _itens(BRASIL.format(ed))
        except Exception as e:
            erros.append(e)
            continue
        for x in itens:
            url, cats = x["link"][0], [c for c in x.get("category") or [] if c]
            if url in lidas and lidas[url].get("n") == LEITURA:
                continue
            q = email.utils.parsedate_to_datetime(x["pubDate"][0]).astimezone(FUSO)
            titulo = html.unescape(x["title"][0])
            texto = re.sub(r"(?is)<h3>\s*Not[ií]cias relacionadas:?\s*</h3>\s*<ul>.*?</ul>", " ", x["description"][0])
            lidas[url] = {"v": "brasil", "q": q.strftime("%Y-%m-%dT%H:%M"), "t": titulo, "l": url, "r": cats[0] if cats else "", "n": LEITURA,
                          **citacoes(titulo, "", [p for p in paragrafos(texto) if len(p) > 25]), "o": []}
            n += 1
    if len(erros) == len(EDITORIAS):
        raise FalhaDeColeta(f"nenhuma editoria respondeu; {porque(erros)}")
    log(f"  manchetes, Agência Brasil: {n} notícias novas, {len(lidas)} guardadas")
    return list(lidas.values()), [], len(erros)


def agu(d, corte, log):
    """As da Advocacia-Geral da União que falam do Supremo no título, na linha de apoio ou no primeiro parágrafo (a busca do portal traz também a que
    só o cita no fim). `lei` guarda as normas citadas, com onde cada uma aparece, como nos projetos."""
    lidas = {x["l"]: x for x in d["noticias"] if x["v"] == "agu"}
    novas = [x for x in _itens(AGU) if "/comunicacao/noticias/" in x["link"][0] and (x["link"][0] not in lidas or lidas[x["link"][0]].get("n") != LEITURA)]
    erros = []

    def ler(x):
        url = x["link"][0]
        try:
            h = baixar(url, tentativas=2, tempo=40, cabecalhos=PAGINA).decode("utf-8", "replace")
            a = h.find('id="parent-fieldname-text"')
            if a < 0:
                raise FalhaDeColeta(f"{url}: página sem o texto da notícia")
            fim = h.find("Assessoria Especial de Comunicação Social da AGU", a)
            corpo = [p for p in paragrafos(h[h.find(">", a) + 1:fim if fim > 0 else h.find("Compartilhe", a)]) if len(p) > 60]
        except Exception as e:
            erros.append(e)
            return None
        q = dt.datetime.strptime(x["date"][0][:16], "%Y/%m/%d %H:%M")
        titulo, apoio = html.unescape(x["title"][0]), " ".join(paragrafos((x.get("description") or [""])[0]))
        onde = {}
        for i, p in enumerate([titulo, apoio, *corpo]):
            for n in leis(p):
                onde.setdefault(n, 0 if i == 0 else 1 if i <= 2 else 2)
        return {"v": "agu", "q": q.strftime("%Y-%m-%dT%H:%M"), "t": titulo, "l": url, "r": "", "n": LEITURA, **citacoes(titulo, apoio, corpo), "o": [], "via": "AGU",
                "lei": [[n, o] for n, o in onde.items()], "stf": bool(_SUPREMO.search(" ".join([titulo, apoio, *corpo[:1]])))}
    with ThreadPoolExecutor(2) as ex:
        achadas = [x for x in ex.map(ler, novas) if x]
    if novas and not achadas:
        raise FalhaDeColeta(f"nenhuma notícia abriu; {porque(erros)}")
    lidas.update({x["l"]: x for x in achadas})
    log(f"  manchetes, Advocacia-Geral da União: {len(achadas)} notícias lidas, {len(lidas)} guardadas")
    return list(lidas.values()), [], len(erros)


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    d = {"casas": {}, "fila": [], "noticias": []}
    if base_anterior and os.path.exists(os.path.join(base_anterior, "noticias.json")):
        with open(os.path.join(base_anterior, "noticias.json"), encoding="utf-8") as f:
            d = json.load(f)
    agora = _agora()
    corte = (agora.date() - dt.timedelta(days=DIAS_GUARDA)).isoformat()
    fim = time.time() + min(SEGUNDOS, max(30, resta_do_prazo(600) - 60))
    canais = {"camara": lambda: casa("camara", d, corte, fim, log), "senado": lambda: casa("senado", d, corte, fim, log),
              "gov": lambda: gov(d, corte, log), "brasil": lambda: brasil(d, corte, log),
              "agu": lambda: agu(d, corte, log)}
    noticias, fila, avisos, sem_resposta = [], [], [], 0
    with ThreadPoolExecutor(len(canais)) as ex:
        tarefas = {k: ex.submit(f) for k, f in canais.items()}
    for k, t in tarefas.items():
        try:
            lidas, falta, erros = t.result()
            sem_resposta += erros
        except Exception as e:       # canal fora do ar: valem as notícias já guardadas dele
            avisos.append(f"{VEICULOS[k]}: sem resposta; valem as notícias já guardadas ({porque([e])[:160]})")
            lidas, falta = [x for x in d["noticias"] if x["v"] == k], [x for x in d["fila"] if x[4] == k]
        noticias += lidas
        fila += falta
    if len(avisos) == len(canais):
        raise FalhaDeColeta("nenhuma das agências respondeu; " + avisos[0])
    noticias = sorted((x for x in noticias if x["q"][:10] >= corte), key=lambda x: (x["q"], x["l"]), reverse=True)
    gravar_json(os.path.join(destino, "noticias.json"), {"em": agora.isoformat(timespec="minutes"), "casas": d["casas"], "fila": sorted(fila, reverse=True), "noticias": noticias})
    por = {k: [x["q"] for x in noticias if x["v"] == k] for k in VEICULOS}
    return {"noticias": len(noticias), "na_fila": len(fila), "sem_resposta": sem_resposta, "consultado_em": (hoje or agora.date()).isoformat(),
            "por_veiculo": {k: len(v) for k, v in por.items()}, "desde": {k: min(v)[:10] for k, v in por.items() if v}, "ate": {k: max(v) for k, v in por.items() if v}, "avisos": avisos}
