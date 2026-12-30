"""Coletor das publicações dos ministérios: estudos, relatórios, cartilhas, boletins, livros e planos, com a capa de cada um.

Serviços (testados em 30/12/2026):
  www.gov.br/{site}/pt-br/search_rss?portal_type=File&sort_on=created&sort_order=reverse&b_start=N
      a busca do portal de cada ministério, em RSS: os arquivos do mais novo para o mais velho, 15 por página
  www.gov.br/{site}/++api++/pt-br/@search?portal_type=File&sort_on=created&sort_order=descending&b_size=200&b_start=N&metadata_fields=...
      a mesma busca nos portais que já passaram para a versão nova do gov.br (eram 11 de 37), em JSON. Só se pedem os campos usados: a resposta
      completa traz dados de quem publicou, que não interessam aqui e não são lidos
  {arquivo}/@@display-file/file                             o arquivo, aberto no navegador, nas duas versões
  funag.gov.br/biblioteca-nova/produto/1-{número}           a biblioteca da Fundação Alexandre de Gusmão, ligada ao Itamaraty
O robots.txt do gov.br permite tudo isso, menos no portal do Itamaraty (/mre), que fecha a robô a busca e os PDFs. Por isso as publicações dele vêm da
Funag, que as edita. O Ministério da Segurança Pública, criado em 03/12/2026, ainda não tem portal: o que ele publica está no da Justiça, em
"assuntos/sua-seguranca". O portal de cada ministério está em textos/governo/pastas.json (`site` e `trecho`).
Os portais publicam sob licença Creative Commons Atribuição-SemDerivações 3.0: a capa sai inteira, reduzida, com o nome de quem publicou e o endereço.

O que é publicação, o tipo e a série são regras fixas de tratamento/publicacoes.py. Aqui:
  1. lê-se a lista de arquivos de cada portal. Na primeira vez, inteira; depois, só o que entrou desde a última leitura;
  2. abre-se a edição mais nova de cada série, só nos pedaços que interessam (coleta/pdf.py), para tirar a capa, o número de páginas e a data, até completar
     `POR_MINISTERIO`. A data que vale é a mais antiga entre a do PDF e a do portal: na eleição e na troca de versão do gov.br, os portais
     republicaram o acervo com a data do dia;
  3. confere-se, um pouco por dia, se o que está no site ainda abre no portal.
O que não couber no tempo de uma execução fica para a próxima.
"""
import datetime as dt
import hashlib
import html
import io
import json
import os
import re
import shutil
import time
import urllib.parse
import warnings
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

from tratamento.publicacoes import DESDE, POR_MINISTERIO, anos, arquivo_ou_vago, diz_pouco, limpo, fora, pasta_com_nome, rotulo, rotulo_serve, serie, tipo

from .http import FalhaDeColeta, baixar, gravar_json, porque, resta_do_prazo
from .pdf import LARGURA, em_branco, primeira_pagina

TEXTOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "textos", "governo", "pastas.json")
SEGUNDOS = int(os.environ.get("PAINEL_PUBLICACOES_SEGUNDOS", "1200"))   # de uma execução. A primeira usa tudo; as seguintes acabam em um ou dois minutos
POR_TIPO = 24              # de um tipo só, enquanto houver outros: sem isso, as notas técnicas tomariam a lista da Saúde
ABERTURAS = 220            # arquivos abertos por ministério, no máximo, à procura dos que servem
PAGINAS = {"boletim": 2, "guia": 2, "nota": 2}    # mínimo de páginas; o resto, 4. Abaixo disso é folheto, quadro ou infográfico solto
MINIMO_PAGINAS = 4
CONFERIR = 200             # endereços conferidos por execução
RELER = 45                 # dias até reler a lista inteira de um portal: título corrigido e arquivo apagado
LEITORES = 16
LEITURA = 2                # muda quando a leitura do acervo tem de recomeçar em todos os portais
QUEDAS = 4                 # quantas vezes um portal pode cair numa execução antes de ficar para a próxima
VEZ = 40                   # segundos de cada portal, no máximo, antes de passar a vez: na primeira leitura, todos avançam juntos
GOV = "https://www.gov.br"
FUNAG = "https://funag.gov.br/biblioteca-nova/produto/1-{}"
FUNAG_INICIO = 1500        # acima do maior número em uso (1378 em 30/12/2026)
FUSO = dt.timezone(dt.timedelta(hours=-3))
warnings.simplefilter("ignore", Image.DecompressionBombWarning)        # o tamanho é conferido antes de abrir
PAGINA = {"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}


def _hoje():
    return dt.datetime.now(FUSO).date().isoformat()


# ---------------------------------------------------------------------------------------------------- as listas dos portais
def _data(texto):
    """AAAA-MM-DD, ou "" se a data não é possível: arquivo sem data de publicação vem com 1969 ou vazio."""
    m = re.match(r"(20\d\d)[-/](\d\d)[-/](\d\d)", texto or "")
    return "-".join(m.groups()) if m and "-".join(m.groups()) <= _hoje() else ""


def pagina_rss(site, n):
    """(itens, tem mais) de uma página da busca, na versão antiga dos portais. Item: [endereço, título, descrição, data no portal]."""
    x = baixar(f"{GOV}/{site}/pt-br/search_rss?portal_type=File&sort_on=created&sort_order=reverse&b_start={n}", tentativas=3, tempo=45, cabecalhos=PAGINA).decode("utf-8", "replace")
    if "<rdf:RDF" not in x[:2000] and "<rss" not in x[:2000]:
        raise FalhaDeColeta(f"{GOV}/{site}: a busca não respondeu em RSS")
    out = []
    for item in re.findall(r"<item\b.*?</item>", x, re.S):
        def g(t):
            m = re.search(rf"<{t}>(.*?)</{t}>", item, re.S)
            return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(html.unescape(m[1])))).strip() if m else ""
        if g("link").startswith(f"{GOV}/"):
            out.append([re.sub(r"/view$", "", g("link")), g("title"), g("description"), _data(g("dc:date"))])
    return out, len(out) >= 15


def pagina_volto(site, n):
    """O mesmo, na versão nova. O que não é PDF já sai aqui."""
    campos = "".join(f"&metadata_fields={c}" for c in ("effective", "created", "mime_type"))
    x = json.loads(baixar(f"{GOV}/{site}/++api++/pt-br/@search?portal_type=File&sort_on=created&sort_order=descending&b_size=200&b_start={n}{campos}", tentativas=3, tempo=60).decode("utf-8"))
    out = []
    for i in x["items"]:
        quando = [d for d in (_data(i.get("effective")), _data(i.get("created"))) if d]
        serve = i.get("mime_type") in ("application/pdf", None, "") and str(i.get("@id")).startswith(f"{GOV}/")
        out.append([i["@id"] if serve else None, re.sub(r"\s+", " ", i.get("title") or "").strip(), re.sub(r"\s+", " ", i.get("description") or "").strip(), min(quando, default="")])
    return out, n + len(out) < x["items_total"] and bool(out)


PAGINA_DE = {"rss": pagina_rss, "volto": pagina_volto}
PASSO = {"rss": 15, "volto": 200}


def versao(site):
    """Qual das duas buscas o portal tem. Os portais vêm passando de uma para a outra."""
    try:
        if pagina_volto(site, 0)[0]:
            return "volto"
    except (FalhaDeColeta, ValueError, KeyError):
        pass
    pagina_rss(site, 0)
    return "rss"


def candidato(x):
    """[endereço, título, descrição, data, tipo] do que pode ser publicação, ou None."""
    url, titulo, descricao, quando = x
    if not url:
        return None
    arquivo = urllib.parse.unquote(url.rsplit("/", 1)[-1])
    ext = re.search(r"\.([a-z0-9]{2,5})$", arquivo.lower())
    if ext and ext[1] in ("doc", "docx", "xls", "xlsx", "ods", "odt", "csv", "ppt", "pptx", "zip", "rar", "jpg", "jpeg", "png", "gif", "svg", "mp3", "mp4", "kml", "kmz", "json", "xml", "txt", "epub", "ai", "cdr", "psd", "eps", "ttf", "html"):
        return None
    titulo = titulo or arquivo
    ditos = anos(f"{titulo} {arquivo}")
    if ditos and max(ditos) < int(DESDE[:4]) - 1:
        return None
    t = tipo(titulo, url)
    return [url, titulo[:300], descricao[:400], quando, t] if t else None


def ler_portal(site, e, fim):
    """Atualiza em `e` a lista de candidatos de um portal: o que entrou desde a última leitura e, no tempo que sobra, o resto do acervo.

    `topo`: os primeiros endereços da última leitura, para saber onde parar. `listados`: até que posição o acervo já foi lido. `fim`: chegou ao fim.
    O portal que cai no meio não perde o que já tinha dado: a lista guarda as páginas lidas, e a próxima vez continua dali."""
    if e.get("leitura") != LEITURA:                                 # a leitura anterior saltava as páginas lidas antes de uma queda: começa outra, sem perder a lista
        e.update(leitura=LEITURA, topo=[], listados=0, fim=False)
        e.pop("vistos", None)
    if not e.get("versao"):
        e["versao"] = versao(site)
    if e.get("fim") and (dt.date.fromisoformat(_hoje()) - dt.date.fromisoformat(e["desde"])).days > RELER:
        e.update(topo=[], listados=0, fim=False, desde=_hoje(), vistos=[])
    e.setdefault("desde", _hoje())
    passo, ler = PASSO[e["versao"]], PAGINA_DE[e["versao"]]
    topo, primeiros, novos, acervo, n, mais = set(e.get("topo") or []), [], {}, {}, 0, True
    achou = not topo
    leu, queda = False, None
    try:
        while topo and mais and not achou and time.time() < fim:        # 1. o que entrou desde a última leitura
            itens, mais = ler(site, n)
            leu = True
            for x in itens:
                if (x[0] or x[1]) in topo:
                    achou = True
                    break
                primeiros.append(x[0] or x[1])
                novos[x[0]] = x
            n += passo
            if not achou and (not mais or n > 100 * passo):             # nada do que se conhecia: o acervo mudou de endereço, e começa outra leitura
                e.update(listados=n, fim=not mais)
                topo, achou = set(), True
        if topo and achou:
            e["listados"] = e.get("listados", 0) + len(primeiros)
        if achou:
            e["topo"] = (primeiros + list(e.get("topo") or []))[:40]
        n = max(0, e.get("listados", 0) - passo)
        while achou and not e.get("fim") and time.time() < fim:         # 2. o acervo, de onde parou
            itens, mais = ler(site, n)
            leu = True
            acervo.update((x[0], x) for x in itens)
            if not e["topo"]:
                e["topo"] = [x[0] or x[1] for x in itens[:40]]
            n += len(itens)
            e["listados"], e["fim"] = n, not mais
            if "vistos" in e:
                e["vistos"] += [x[0] for x in itens if x[0]]
    except Exception as erro:  # noqa: BLE001  o que se leu até aqui vale; a queda segue adiante depois de guardado
        queda = erro
    antes = {c[0]: n for c in e.get("itens", []) if (n := candidato(c[:4]))}      # a regra do que é publicação pode ter mudado
    if "vistos" in e and e["fim"]:                                  # a lista inteira foi relida: o que não apareceu saiu do portal
        vivos = set(e.pop("vistos")) | set(novos)
        antes = {u: c for u, c in antes.items() if u in vivos}
    lista = {u: c for u, x in novos.items() if (c := candidato(x))}
    velhos = {u: c for u, x in acervo.items() if (c := candidato(x))}
    for u, c in [*antes.items(), *velhos.items()]:
        lista.setdefault(u, velhos.get(u, c))
    e["itens"] = list(lista.values())
    if leu and achou:                                               # o que há de mais novo foi lido hoje
        e["em"] = _hoje()
    if queda:
        raise queda
    if leu:
        e.pop("erro", None)
    return e


# ---------------------------------------------------------------------------------------------------- as séries e os arquivos
def series(itens):
    """[[edições da série, da mais nova para a mais velha], ...], na ordem em que o ministério publicou."""
    grupos = defaultdict(list)
    for pos, c in enumerate(itens):
        grupos[serie(c[1], c[0], c[2])].append((pos, c))
    out = []
    for g in grupos.values():
        def quando(x):
            pos, c = x
            ditos = anos(f"{c[1]} {c[0].rsplit('/', 1)[-1]}")
            ano = min(max(ditos), int(_hoje()[:4]) + 1) if ditos else int(c[3][:4] or 0)
            return (-ano, pos)
        g.sort(key=quando)
        out.append((min(p for p, _ in g), [c for _, c in g]))
    return [g for _, g in sorted(out, key=lambda x: x[0])]


def abrir(url, capas):
    """O que se guarda de um arquivo: {"p": páginas, "d": data, "t": bytes, "c": arquivo da capa, "a": altura, "h": a assinatura da imagem, "y": o que a capa traz em letra grande, "i": título gravado no PDF}; ou {"x": motivo} se não serve."""
    try:
        r = primeira_pagina(url + "/@@display-file/file")
    except ValueError:
        return {"x": "não é PDF"}
    except FalhaDeColeta as e:
        if re.search(r"HTTP 4\d\d$", str(e)):
            return {"x": "não abre"}
        raise
    out = {"p": r["paginas"], "d": r["data"] or "", "t": r["tamanho"], **{k: r[v] for k, v in (("y", "capa"), ("i", "nome")) if r.get(v)}}
    if not em_branco(r["imagem"]):
        out |= gravar_capa(r["imagem"], url, capas)
    return out


def gravar_capa(im, url, capas):
    saida = io.BytesIO()
    im.save(saida, "WEBP", quality=58, method=6)
    corpo = saida.getvalue()
    nome = hashlib.sha1(url.encode() + corpo).hexdigest()[:14] + ".webp"      # capa trocada muda de nome, e o navegador não mostra a antiga
    with open(os.path.join(capas, nome), "wb") as f:
        f.write(corpo)
    return {"c": nome, "a": round(im.height / im.width, 3), "h": hashlib.sha1(corpo).hexdigest()[:10]}


def data_do(c, lido):
    """A data do documento: a mais antiga entre a do PDF e a do portal. PDF feito sobre um modelo antigo, com ano mais novo no título, fica com a do portal."""
    titulo, portal, pdf = f"{c[1]} {c[0].rsplit('/', 1)[-1]}", c[3], lido.get("d") or ""
    ditos = [a for a in anos(titulo) if a <= int(_hoje()[:4])]
    if pdf and portal and ditos and max(ditos) > int(pdf[:4]):
        return portal
    return min((d for d in (pdf, portal) if d), default="")


def serve(c, lido):
    return "p" in lido and lido["p"] >= PAGINAS.get(c[4], MINIMO_PAGINAS) and data_do(c, lido) >= DESDE


def escolher(itens, lidos):
    """(as publicações do ministério, os endereços que ainda é preciso abrir, em ordem). Cada publicação: (série, a edição que a representa)."""
    prontas, abrir_ = [], []
    for g in series(itens):
        for c in g[:3]:                       # a mais nova; se ela não abre, a seguinte
            l = lidos.get(c[0])
            if l is None:
                abrir_.append(c[0])
                break
            if "x" not in l:
                if serve(c, l):
                    prontas.append((g, c))
                break
    por, fica, sobra, unicas, vistas = Counter(), [], [], [], {}
    for g, c in sorted(prontas, key=lambda x: data_do(x[1], lidos[x[1][0]]), reverse=True):
        l = lidos[c[0]]                       # o mesmo arquivo com dois nomes: fica o de título mais claro
        chaves = [(l["p"], l[k]) for k in ("t", "h") if k in l]
        igual = next((vistas[k] for k in chaves if k in vistas), None)
        if igual is None:
            igual = len(unicas)
            unicas.append((g, c))
        elif diz_pouco(limpo(unicas[igual][1][1])) and not diz_pouco(limpo(c[1])):
            unicas[igual] = (g, c)
        vistas.update((k, igual) for k in chaves)
    for g, c in unicas:
        (fica if por[c[4]] < POR_TIPO else sobra).append((g, c))
        por[c[4]] += 1
    return (fica + sobra)[:POR_MINISTERIO], abrir_


# ---------------------------------------------------------------------------------------------------- a biblioteca da Funag
def _capa_do_livro(imagem, pdf, url, capas):
    """A imagem da loja; sem ela, ou quando ela vem no tamanho de impressão (há uma de 94 milhões de pixels), a primeira página do PDF."""
    try:
        im = Image.open(io.BytesIO(baixar(imagem, tentativas=2, tempo=40, cabecalhos={"Accept": "image/*"})))
        if im.width * im.height > 40_000_000:
            raise ValueError("imagem grande demais")
        im = im.convert("RGB")
        im = im.resize((LARGURA, round(LARGURA * im.height / im.width)), Image.LANCZOS)
    except Exception:  # noqa: BLE001  livro sem imagem no servidor
        try:
            im = primeira_pagina(pdf)["imagem"]
        except Exception:  # noqa: BLE001  nem PDF: o livro entra sem capa
            return {}
    return {} if em_branco(im) else gravar_capa(im, url, capas)


def livro_funag(n, capas):
    """Um livro da biblioteca, ou None se o número não existe (o servidor manda para a página inicial)."""
    url = FUNAG.format(n)
    h = baixar(url, tentativas=2, tempo=40, cabecalhos=PAGINA).decode("utf-8", "replace")
    def campo(r):
        m = re.search(r, h, re.S)
        return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(m[1])))).strip() if m else ""
    titulo, ano = campo(r'product-detail-name[^>]*>(.*?)</h4>'), campo(r"<th>Ano</th>\s*<td[^>]*>(.*?)</td>")
    if not titulo or not re.match(r"(19|20)\d\d", ano):
        return None
    out = {"u": url, "t": titulo, "r": campo(r'id="cadernos"[^>]*>(.*?)</div>')[:400], "ano": int(ano[:4]), "p": int(re.sub(r"\D", "", campo(r"<th>N[ºo°]? ?p[áa]ginas</th>\s*<td[^>]*>(.*?)</td>")) or 0)}
    pdf = re.search(r'href="(https://funag\.gov\.br/biblioteca-nova/pdf/mostraPdfCache/[\d/]+)"', h)
    capa = re.search(r'src="https?://(funag\.gov\.br/loja/assets-teste/arquivos/capa/[^"]+)"', h)
    if pdf:
        out["pdf"] = pdf[1]
    if out["ano"] >= int(DESDE[:4]):
        out |= _capa_do_livro(capa and "https://" + urllib.parse.quote(capa[1]), pdf and pdf[1], url, capas)
    return out


def funag(e, capas, fim):
    """Os livros mais novos da biblioteca, do maior número para o menor: na primeira vez, até completar a lista; depois, só os números novos."""
    livros = {int(k): v for k, v in (e.get("livros") or {}).items()}
    topo = max(livros, default=0)
    numeros = range(topo + 25, topo, -1) if topo else range(FUNAG_INICIO, 0, -1)
    velhos = 0
    with ThreadPoolExecutor(4) as ex:
        for i in range(0, len(numeros), 8):
            if time.time() > fim or velhos > 24 or not topo and sum(1 for v in livros.values() if v["ano"] >= int(DESDE[:4])) >= POR_MINISTERIO:
                break
            for n, r in zip(numeros[i:i + 8], ex.map(lambda n: livro_funag(n, capas), numeros[i:i + 8])):
                if r:
                    livros[n] = r
                    velhos += r["ano"] < int(DESDE[:4])
    if not livros:
        raise FalhaDeColeta("a biblioteca da Funag não respondeu com nenhum livro")
    e["livros"] = {str(n): livros[n] for n in sorted(livros, reverse=True)[:400]}
    e["em"] = _hoje()
    e.pop("erro", None)
    return e


# ---------------------------------------------------------------------------------------------------- as páginas em que os arquivos estão
def _endereco(href, pagina):
    """O endereço de um arquivo do portal como a busca o dá, a partir de um link de página."""
    u = urllib.parse.urljoin(pagina + "/", html.unescape(href)).split("#")[0].split("?")[0]
    return urllib.parse.unquote(re.sub(r"/(?:view|@@.*)?$", "", u))


def pagina_da_pasta(url):
    """(o nome da pasta, {arquivo: o texto do link que leva a ele}). O nome é o título da página, sem o do ministério."""
    h = baixar(url, tentativas=2, tempo=30, cabecalhos=PAGINA).decode("utf-8", "replace")
    limpa = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()
    m = re.search(r'<h1[^>]*class="[^"]*documentFirstHeading[^"]*"[^>]*>(.*?)</h1>', h, re.S) or re.search(r"<title>(.*?)</title>", h, re.S)
    links = {}
    for href, texto in re.findall(r'<a\b[^>]*?\bhref="([^"]+)"[^>]*>(.*?)</a>', h, re.S):
        u, t = _endereco(href, url), rotulo(limpa(texto))
        if u.startswith(GOV + "/") and rotulo_serve(t) and len(t) > len(links.get(u, "")):
            links[u] = t
    return re.split(r"\s+[—–|]\s+|\s+- (?=Minist|Secretaria|Gov)", limpa(m[1]) if m else "")[0][:120], links


# ---------------------------------------------------------------------------------------------------- a coleta
def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    capas = os.path.join(destino, "capas")
    os.makedirs(capas, exist_ok=True)
    with open(TEXTOS, encoding="utf-8") as f:
        pastas = {p["slug"]: p for p in json.load(f).values()}
    d = {}
    if base_anterior and os.path.exists(os.path.join(base_anterior, "publicacoes.json")):
        with open(os.path.join(base_anterior, "publicacoes.json"), encoding="utf-8") as f:
            d = json.load(f)
        for nome in os.listdir(os.path.join(base_anterior, "capas")):
            shutil.copy(os.path.join(base_anterior, "capas", nome), capas)
    portais, lidos, nomes, rotulos, conferidos = (d.get(k, {}) for k in ("portais", "lidos", "pastas", "rotulos", "conferidos"))
    comeco = time.time()
    fim = comeco + min(SEGUNDOS, max(30, resta_do_prazo(SEGUNDOS + 90) - 60))
    avisos = []

    # 1. as listas
    sites = sorted({p["site"] for p in pastas.values() if p.get("site")})
    meta = comeco + 0.5 * (fim - comeco)

    quedas = Counter()

    def ler(site):
        e = portais.setdefault(site, {})
        try:
            if site == "funag":
                funag(e, capas, meta)
            else:
                ler_portal(site, e, min(meta, time.time() + cada))
        except Exception as erro:  # noqa: BLE001  um portal fora do ar não derruba os outros: vale o que já se tinha dele
            e["erro"] = porque([erro])[:200]
            quedas[site] += 1
            if e.get("em") and (dt.date.fromisoformat(_hoje()) - dt.date.fromisoformat(e["em"])).days >= 3:
                e.pop("versao", None)       # pode ter passado para a versão nova
        return site
    vez, cada = sites, min(VEZ, max(6, 0.8 * (meta - comeco) * LEITORES / len(sites)))      # com pouco tempo, a vez de cada um encurta
    with ThreadPoolExecutor(LEITORES) as ex:
        while vez and time.time() < meta:
            list(ex.map(ler, vez))
            vez = [s for s in vez if s != "funag" and quedas[s] < QUEDAS and (portais[s].get("erro") or not portais[s].get("fim"))]
    falhas = [s for s in sites if portais[s].get("erro") and portais[s].get("em") != _hoje()]
    if len(falhas) > len(sites) / 2:
        raise FalhaDeColeta(f"{len(falhas)} de {len(sites)} portais sem resposta; {portais[falhas[0]]['erro']}")
    avisos += [f"{GOV}/{s}: sem resposta; vale a lista anterior ({portais[s]['erro']})" for s in falhas]
    log(f"  publicações: {sum(len(portais[s].get('itens', [])) for s in sites)} candidatas em {len(sites)} portais, {sum(1 for s in sites if s != 'funag' and not portais[s].get('fim'))} com acervo por ler, {time.time() - comeco:.0f} s")

    # 2. os arquivos
    itens = {}
    for slug, p in pastas.items():
        if p.get("site") and p["site"] != "funag":
            alheios = [q["trecho"] for q in pastas.values() if q.get("trecho") and q["site"] == p["site"] and q is not p]
            dentro = lambda c: c[0].split("/pt-br/", 1)[-1]
            itens[slug] = [c for c in portais[p["site"]].get("itens", []) if (dentro(c).startswith(p["trecho"]) if p.get("trecho") else not any(dentro(c).startswith(a) for a in alheios))]
    erros, abertos, tentados = [], Counter(), set()

    def um(slug_url):
        slug, url = slug_url
        if time.time() > fim:
            return url, None
        try:
            return url, abrir(url, capas)
        except Exception as erro:  # noqa: BLE001
            return url, erro
    lidas = 0
    with ThreadPoolExecutor(LEITORES) as ex:
        while time.time() < fim:
            rodada = []
            for slug, l in itens.items():
                prontas, falta = escolher(l, lidos)
                falta = [u for u in falta if u not in tentados][:max(0, ABERTURAS - sum(1 for c in l if c[0] in lidos))]
                quantas = min(12, max(3, POR_MINISTERIO - len(prontas))) if len(prontas) < POR_MINISTERIO else 0
                # lista completa: só se abre o que é mais novo que a última publicação dela
                if not quantas and falta:
                    corte = data_do(prontas[-1][1], lidos[prontas[-1][1][0]])
                    quando = {c[0]: c[3] for c in l}
                    falta, quantas = [u for u in falta if quando[u] > corte], 6
                rodada += [(n, slug, u) for n, u in enumerate(falta[:quantas])]
            if not rodada:
                break
            for url, r in ex.map(um, [x[1:] for x in sorted(rodada)]):      # um de cada ministério por vez
                if r is None:
                    continue
                tentados.add(url)
                if isinstance(r, Exception):
                    erros.append(r)
                    e = lidos.get(url) or {}
                    conferidos[url] = conferidos.get(url) if e else None
                    falhou = d.setdefault("tentativas", {})
                    falhou[url] = falhou.get(url, 0) + 1
                    if falhou[url] >= 3:           # três execuções sem abrir: não se tenta mais
                        lidos[url] = {"x": "não abriu em três leituras"}
                        falhou.pop(url)
                    continue
                lidos[url] = r
                conferidos[url] = _hoje()
                lidas += 1
    log(f"  publicações: {lidas} arquivos abertos, {len(erros)} sem resposta, {time.time() - comeco:.0f} s")

    # 3. o que está no site ainda abre no portal? Começa por quem foi conferido há mais tempo
    escolhidas = {slug: escolher(l, lidos)[0] for slug, l in itens.items()}
    uso = {c[0] for l in escolhidas.values() for _, c in l}
    for url, r in map(um, [("", u) for u in uso if lidos[u].get("fora")]):     # voltou à lista: a capa, que tinha saído, é feita de novo
        if isinstance(r, dict):
            lidos[url] = r
    fila = sorted((u for u in uso if (conferidos.get(u) or "") < _hoje()), key=lambda u: conferidos.get(u) or "")[:CONFERIR]

    def abre(url):
        if time.time() > fim:
            return url, None
        try:
            baixar(url + "/@@display-file/file", tentativas=1, tempo=30, aceita=(200, 206), cabecalhos={"Range": "bytes=0-99", "Accept": "*/*", "Accept-Encoding": "identity"})
            return url, True
        except FalhaDeColeta as erro:
            return url, False if re.search(r"HTTP (?:404|410|401|403)$", str(erro)) else None
    sumidas = 0
    with ThreadPoolExecutor(LEITORES) as ex:
        for url, r in ex.map(abre, fila):
            if r:
                conferidos[url] = _hoje()
            elif r is False:
                lidos[url] = {"x": "saiu do portal"}
                sumidas += 1

    # 4. a página em que o arquivo está: o texto do link até ele, que costuma ser o título de verdade, e o nome dela, para o título que não diz nada ("Cartilha")
    saida, faltam = {}, defaultdict(set)
    escolhidas = {slug: escolher(l, lidos)[0] for slug, l in itens.items()}
    uso |= {c[0] for l in escolhidas.values() for _, c in l}
    for l in escolhidas.values():
        for _, c in l:
            if c[0] not in rotulos and arquivo_ou_vago(c[1]):
                faltam[c[0].rsplit("/", 1)[0]].add(c[0])
                if (u := pasta_com_nome(c[0])) and u not in nomes:
                    faltam[u].add(c[0])
    mais = max(30, 0.05 * (fim - comeco))

    def pagina(u):
        try:
            return u, pagina_da_pasta(u) if time.time() < fim + mais else None
        except Exception:  # noqa: BLE001  pasta sem página: o título fica como está
            return u, ("", {})
    with ThreadPoolExecutor(LEITORES) as ex:
        for u, r in ex.map(pagina, list(faltam)):
            if r:
                nomes[u] = r[0]
                for arq in faltam[u]:
                    rotulos[arq] = r[1].get(urllib.parse.unquote(arq)) or rotulos.get(arq, "")
    for u in [u for u, t in rotulos.items() if t and u in uso and fora(t)]:        # "relatorio.pdf" que a página chama de inventário
        lidos[u] = {"x": "a página do portal diz que não é publicação"}
    escolhidas = {slug: escolher(l, lidos)[0] for slug, l in itens.items()}

    # 5. o que vai para o site
    for slug, l in escolhidas.items():
        saida[slug] = [{"u": c[0], "t": c[1], "r": c[2], "k": c[4], "d": data_do(c, lidos[c[0]]), "n": len(g), **{k: lidos[c[0]][k] for k in ("p", "c", "a", "y", "i") if k in lidos[c[0]]},
                        "mb": round(lidos[c[0]]["t"] / 1e6, 1), **({"pasta": nomes[u]} if (u := pasta_com_nome(c[0])) and nomes.get(u) else {}), **({"l": rotulos[c[0]]} if rotulos.get(c[0]) else {})} for g, c in l]
    for slug, p in pastas.items():
        if p.get("site") == "funag":
            livros = [v for v in portais["funag"].get("livros", {}).values() if v["ano"] >= int(DESDE[:4])][:POR_MINISTERIO]
            saida[slug] = [{"u": v["u"], "t": v["t"], "r": v["r"], "k": "livro", "d": str(v["ano"]), "n": 1, "p": v["p"], **{k: v[k] for k in ("c", "a", "pdf") if k in v}} for v in livros]
    em_uso = {x["c"] for l in saida.values() for x in l if x.get("c")} | {v["c"] for v in portais.get("funag", {}).get("livros", {}).values() if v.get("c")}
    for arq in os.listdir(capas):                # capa de arquivo aberto que não entrou: a leitura fica guardada, a imagem não
        if arq not in em_uso:
            os.remove(os.path.join(capas, arq))
    for l in lidos.values():
        if l.get("c") and l["c"] not in em_uso:
            l["fora"] = l.pop("c")
    vivos = {c[0] for l in itens.values() for c in l}
    gravar_json(os.path.join(destino, "publicacoes.json"), {
        "em": _hoje(), "portais": portais, "lidos": {u: v for u, v in lidos.items() if u in vivos}, "conferidos": {u: v for u, v in conferidos.items() if u in uso and v},
        "pastas": nomes, "rotulos": {u: v for u, v in rotulos.items() if u in uso}, "tentativas": d.get("tentativas", {}), "ministerios": saida})
    datas = [x["d"] for l in saida.values() for x in l if len(x["d"]) == 10]
    return {"publicacoes": sum(map(len, saida.values())), "com_publicacao": sum(1 for l in saida.values() if l), "capas": len(em_uso), "por_ministerio": {k: len(v) for k, v in sorted(saida.items())},
            "candidatas": sum(map(len, itens.values())), "acervo_por_ler": sum(1 for s in sites if s != "funag" and not portais[s].get("fim")), "arquivos_abertos": lidas, "sem_resposta": len(erros),
            "sairam_do_portal": sumidas, "consultado_em": (hoje.isoformat() if hoje else _hoje()), "ate": max(datas, default=None), "avisos": avisos}
