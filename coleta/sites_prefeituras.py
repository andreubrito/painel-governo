"""Leitor dos sites oficiais das prefeituras: que nome cada site mostra como prefeito.

Endereço: www.<município>.<uf>.gov.br, o padrão do domínio .gov.br municipal (testado em 22/12/2026 com 473 municípios).
Em cada site, a página inicial e até `PAGINAS` páginas sobre a prefeitura (gabinete, governo, estrutura). O nome só conta se vier
ao lado da palavra "prefeito" e for de alguém que o TSE registra como eleito ou vice, ou que outra fonte já apontou; o leitor não
descobre nome novo. Na medição de 22/12/2026, cerca de 40% dos sites mostravam o nome e, em 114 cidades com troca conhecida, só
três exibiam apenas o nome antigo.

Quando nenhuma outra fonte confirma o prefeito, a busca vai mais fundo (`PAGINAS_FUNDO`): entram galeria de prefeitos, história,
administração e notícias. Notícia só vale se a própria página declarar a data de publicação, com até `DIAS_NOTICIA` dias.

Site que recusa o acesso automático (erro 403 ou regra do robots.txt) ou não existe fica de fora, sem insistência. Um lote por dia (`SEGUNDOS`): primeiro quem não
tem confirmação de outra fonte, depois quem foi visto há mais tempo.
"""
import datetime as dt
import html
import json
import os
import re
import time
import urllib.error
import urllib.request
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import duckdb

from tratamento.nomes import citada, simples

from .http import _contexto, em_paralelo, gravar_json

AGENTE = "Mozilla/5.0 (compatible; PainelDeGoverno/0.1; coleta de dados abertos)"
SEGUNDOS = int(os.environ.get("PAINEL_SITES_SEGUNDOS", "150"))
TRABALHADORES = 24
PAGINAS, PAGINAS_FUNDO = 8, 20
TEMPO_SITE, TEMPO_FUNDO = 30, 60
DIAS_NOTICIA = 60
NOTICIA = re.compile(r"NOTICIA|\bNEWS\b|\bPOST\b|LEGISLACAO|DECRETO|PORTARIA|IMPRENSA|\bLEI(S)?\b")
PUBLICADA = re.compile(r"""(?:article:published_time["'][^>]*content=["']|datePublished["']\s*:\s*["']|itemprop=["']datePublished["'][^>]*(?:content|datetime)=["'])(\d{4}-\d{2}-\d{2})""")
# sites fora do endereço padrão, achados na leitura de 22/12/2026
OUTROS = {("São Caitano", "PE"): "https://www.saocaetano.pe.gov.br/"}
ANTES = re.compile(r"(VICE|EX|SUB)\s*$")
CORTE = re.compile(r"\b(VICE|EX PREFEIT[OA]|SECRETARI[OA]S?|CHEFE DE GABINETE)\b")
CARGO = re.compile(r"\bPREFEIT[OA]\b")


def _pagina(url, tempo=8):
    """(código HTTP ou 0, endereço final, texto da página); lê no máximo 1,5 MB."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept": "text/html", "Accept-Language": "pt-BR"})
        with urllib.request.urlopen(req, timeout=tempo, context=_contexto()) as r:
            corpo, charset = r.read(1_500_000), r.headers.get_content_charset()
            try:
                return r.status, r.url, corpo.decode(charset or "utf-8")
            except (UnicodeDecodeError, LookupError):
                return r.status, r.url, corpo.decode("latin-1")
    except urllib.error.HTTPError as e:
        return e.code, url, ""
    except Exception:
        return 0, url, ""


def enderecos(nome, uf):
    junto = re.sub(r"[^a-z0-9]", "", simples(nome.replace("'", "").replace("’", "")).lower())
    padrao = [f"{p}{junto}.{uf.lower()}.gov.br/" for p in ("https://www.", "https://", "http://www.", "http://")]
    return ([OUTROS[nome, uf]] if (nome, uf) in OUTROS else []) + padrao


def permissao(endereco):
    """Função que diz se o robots.txt do site deixa ler um endereço. Sem robots.txt, tudo é permitido; se ele próprio recusa, nada é."""
    codigo, _, corpo = _pagina(urljoin(endereco, "/robots.txt"), 6)
    if codigo in (401, 403, 429):
        return lambda url: False
    regras = RobotFileParser()
    regras.parse(corpo.splitlines() if codigo == 200 and "<html" not in corpo[:500].lower() else [])
    return lambda url: regras.can_fetch(AGENTE, url)


def pagina_do_vice(url, rotulo=""):
    """Página só do vice-prefeito: o nome ali vem ao lado de "Prefeito" no menu e enganaria a leitura."""
    s = simples(url.replace("-", " ").replace("_", " ") + " " + rotulo)
    return bool(re.search(r"\bVICE\b|\bVICEPREFEIT", s)) and not re.search(r"PREFEIT[OA] E VICE|PREFEIT[OA]\b.{0,12}\bE\b.{0,12}\bVICE", s)


def texto(pagina):
    t = re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<!--.*?-->", " ", pagina)
    return simples(html.unescape(re.sub(r"<[^>]+>", " ", t)))


def mostrados(txt, pessoas, municipio):
    """Quais das pessoas {chave: (nome, urna)} aparecem ao lado da palavra prefeito, com o trecho que mostra."""
    achados = {}
    for m in CARGO.finditer(txt):
        if ANTES.search(txt[max(0, m.start() - 6):m.start()]):
            continue
        depois = CORTE.split(txt[m.end():m.end() + 80])[0]
        antes = CORTE.split(txt[max(0, m.start() - 45):m.start()])[-1]
        for k, (nome, urna) in pessoas.items():
            if k not in achados and (citada(depois.split(), nome, urna, municipio) or citada(antes.split(), nome, urna, municipio)):
                achados[k] = txt[max(0, m.start() - 45):m.end() + 80].strip()
    return achados


def noticia_recente(pagina, hoje, exige_data):
    """A data de publicação declarada na página tem até `DIAS_NOTICIA` dias? Sem data declarada, só passa se `exige_data` for falso."""
    m = PUBLICADA.search(pagina)
    if not m:
        return not exige_data
    try:
        return -1 <= (hoje - dt.date.fromisoformat(m[1])).days <= DIAS_NOTICIA
    except ValueError:
        return False


def ler_site(municipio, uf, pessoas, fim=float("inf"), fundo=False, hoje=None):
    """{"url", "visto": {pessoa: endereço da página}} ou {"motivo"} se o site não abriu. `fundo`: abre mais páginas, notícias inclusive."""
    hoje = hoje or dt.date.today()
    limite = min(time.time() + (TEMPO_FUNDO if fundo else TEMPO_SITE), fim + 5)
    for u in enderecos(municipio, uf):
        codigo, final, pagina = _pagina(u)
        if codigo == 200 and len(pagina) > 1500:
            break
        if codigo in (401, 403, 429):
            return {"motivo": "recusa o acesso automático"}
    else:
        return {"motivo": "sem site no endereço padrão"}
    pode = permissao(final)
    if not pode(final):
        return {"motivo": "recusa o acesso automático"}
    dominio = urlparse(final).netloc.lower().removeprefix("www.")
    if not dominio.endswith(".gov.br"):
        return {"motivo": "sem site no endereço padrão"}
    visto = {k: final for k in mostrados(texto(pagina), pessoas, municipio)}
    links = {}
    for href, rotulo in re.findall(r'(?is)<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', pagina):
        try:
            l = urljoin(final, html.unescape(href.strip()))
        except ValueError:
            continue
        if not l.startswith("http") or dominio not in urlparse(l).netloc.lower() or re.search(r"\.(pdf|jpe?g|png|zip|docx?|xlsx?)$", l, re.I):
            continue
        rotulo = re.sub(r"<[^>]+>", " ", rotulo)
        if pagina_do_vice(l, rotulo) or not pode(l):
            continue
        s = simples(l + " " + rotulo)
        pontos = 5 * bool(re.search(r"\bPREFEIT[OA]\b", s)) + 3 * bool(re.search(r"GABINETE|AUTORIDADE|ESTRUTURA|GESTOR|GOVERNO|QUEM E QUEM|ORGANOGRAMA", s))
        if fundo and not pontos:
            pontos = 2.5 if re.search(r"PREFEITURA\b|GESTAO|ADMINISTRACAO|HISTORIA|MUNICIPIO|GALERIA|INSTITUCIONAL", s) else 2.2 if len(l) > len(final) + 25 else 0
        if pontos:
            noticia = bool(NOTICIA.search(s))
            links[l] = max((pontos - 2 * noticia, noticia or pontos < 2.5), links.get(l, (0, False)))
    for l in sorted(links, key=lambda x: -links[x][0])[:PAGINAS_FUNDO if fundo else PAGINAS]:
        if time.time() > limite or len(visto) == len(pessoas):
            break
        codigo, f2, pagina = _pagina(l)
        if codigo == 200 and not pagina_do_vice(f2) and (not links[l][1] or noticia_recente(pagina, hoje, fundo)):
            for k in mostrados(texto(pagina), pessoas, municipio):
                visto.setdefault(k, f2)
    return {"url": final, "visto": visto}


def _alvos(base):
    """[(ibge, município, UF, {"eleito": (nome, urna), "vice": ...}, sem confirmação de outra fonte)]"""
    from tratamento.prefeitos import Prefeitos   # a mesma leitura das outras fontes que o site publica
    p = Prefeitos(base).montar()
    saida = []
    for ibge, m in p.municipios.items():
        pessoas = {k: (x["nome"], x["urna"]) for k, x in (("eleito", m["eleito"]), ("vice", m["vice"])) if x}
        atual = p.no_cargo.get(ibge) or {}
        if atual.get("nome") and atual.get("papel") not in ("eleito", "vice"):
            pessoas["outro"] = (atual["nome"], atual["nome"])
        if pessoas:
            saida.append((ibge, m["nome"], m["uf"], pessoas, not atual.get("confirmado_por")))
    return saida


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    d = {}
    if base_anterior and os.path.exists(os.path.join(base_anterior, "sites.json")):
        with open(os.path.join(base_anterior, "sites.json"), encoding="utf-8") as f:
            d = json.load(f)
    alvos = _alvos(os.path.dirname(os.path.abspath(base_anterior or destino)))
    if not alvos:
        raise RuntimeError("sites das prefeituras: nenhum prefeito eleito na base do TSE para procurar")
    idade = lambda k: (hoje - dt.date.fromisoformat(d[k]["em"])).days if k in d else 999
    # quem não tem outra confirmação volta a cada 10 dias; os demais, a cada 45
    fila = sorted((a for a in alvos if idade(a[0]) >= (10 if a[4] else 45)), key=lambda a: (not a[4], -idade(a[0]), a[0]))
    fim = time.time() + SEGUNDOS

    def um(a):
        return ler_site(a[1], a[2], a[3], fim, fundo=a[4], hoje=hoje) if time.time() < fim else None

    lidos = 0
    for a, r in em_paralelo(um, fila, TRABALHADORES):
        if r is None or isinstance(r, Exception):
            continue
        lidos += 1
        d[a[0]] = r | {"em": hoje.isoformat()}
    d = {k: v for k, v in d.items() if (hoje - dt.date.fromisoformat(v["em"])).days <= 120}
    gravar_json(os.path.join(destino, "sites.json"), d)
    com = sum(1 for v in d.values() if v.get("visto"))
    resumo = {"sites_vistos": len(d), "com_nome": com, "recusam": sum(v.get("motivo", "").startswith("recusa") for v in d.values()),
              "sem_site": sum(v.get("motivo", "").startswith("sem site") for v in d.values()), "lidos_agora": lidos, "fila": len(fila) - lidos,
              "consultado_em": hoje.isoformat(), "avisos": []}
    log(f"  sites das prefeituras: {lidos} lidos agora; {com} de {len(d)} mostram o nome do prefeito; {resumo['recusam']} recusam o acesso automático")
    return resumo
