"""Monta o site estático em publico/: páginas, estilo, scripts, recortes e simuladores.

Uso: python scripts/montar_site.py [--dados dados] [--saida publico]
O nome, o selo e o endereço vêm de config/site.json. Com login.fechado falso, o site é montado aberto, e o rodapé avisa.
"""
import argparse
import glob
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(RAIZ, "site")


def ler(c):
    with open(c, encoding="utf-8") as f:
        return f.read()


def gravar(c, txt):
    os.makedirs(os.path.dirname(c), exist_ok=True)
    with open(c, "w", encoding="utf-8") as f:
        f.write(txt)


def hash_de(c):
    return hashlib.sha1(open(c, "rb").read()).hexdigest()[:10]


# o símbolo do site: scripts/gerar_icones.js faz os outros três a partir do SVG
ICONES = ("favicon.svg", "favicon.ico", "icone-180.png", "icone-512.png")


def versao_icones():
    """O navegador guarda o ícone da aba por semanas: o endereço leva a versão do desenho, e o ícone novo aparece logo."""
    return hash_de(os.path.join(SITE, "favicon.svg"))


def links_icones():
    """O ícone da aba (o .ico é o do Safari e de quem não lê SVG) e o da tela inicial do celular. Vale também para os simuladores."""
    v = versao_icones()
    return (f'<link rel="icon" href="/favicon.ico?v={v}" sizes="32x32">\n'
            f'<link rel="icon" href="/favicon.svg?v={v}" type="image/svg+xml">\n'
            f'<link rel="apple-touch-icon" href="/icone-180.png?v={v}">')


def cabecalho(topo, busca=True, menu=True):
    """O cabeçalho comum (site/parciais/topo.html). Os trechos entre <!--busca--> e <!--menu--> saem quando a página
    não os usa: a de login não tem menu nem busca, e a de resultados da busca tem a sua própria caixa."""
    for nome, fica in (("busca", busca), ("menu", menu)):
        if not fica:
            topo = re.sub(rf"<!--{nome}-->.*?<!--/{nome}-->", "", topo, flags=re.S)
    return re.sub(r"<!--/?(?:busca|menu)-->", "", topo)


# área da página: o item marcado no menu e as abas do alto
AREAS = {"congresso", "governo", "emendas", "cidades", "simuladores", "briefing", "geral"}
ABAS_GERAL = '<li><a href="/sobre">Fontes e método</a></li><li><a href="/dados">Saúde dos dados</a></li>'
# o que há em cada página, em poucas palavras: a linha pequena embaixo do nome da aba, em tela larga
NOTAS_ABAS = {"/congresso": "O resumo do dia", "/congresso/pauta": "Sessões e reuniões", "/congresso/prazos": "MPs, sanção e vetos",
              "/congresso/semana": "Semana a semana", "/congresso/votacoes": "Quem votou como", "/congresso/proposicoes": "Projetos do Executivo",
              "/congresso/bancadas": "Partidos e comissões", "/congresso/supremo": "O que caiu e o que ficou",
              "/governo": "Quem comanda e quanto tem", "/governo?aba=convocacoes": "Ministros chamados", "/governo?aba=requerimentos": "Respostas que faltam",
              "/governo?aba=agenda": "Quem os ministros recebem", "/governo?aba=viagens": "Para onde vão", "/governo?aba=indicacoes": "Quem o Presidente indicou", "/governo?aba=publicacoes": "Estudos e relatórios"}

NOMES_ABAS = {"/congresso/bancadas": "Bancadas"}   # o nome curto, só na aba: com oito, a fila inteira cabe em 1.280 pixels


def abas(topo, area):
    """As páginas da área, em abas logo abaixo do título: a mesma lista do menu de site/parciais/topo.html."""
    if area == "geral":
        nome, itens = "Sobre o painel", ABAS_GERAL
    else:
        m = re.search(rf'<li data-ar="{area}"><a [^>]*>(.*?)</a>\s*<ul class="cs-nav__sub">(.*?)</ul>', topo, re.S)
        nome, itens = m.group(1), m.group(2)
    links = re.findall(r'<a href="([^"]+)">(.*?)</a>', itens)
    notas = all(u in NOTAS_ABAS for u, _ in links)   # ou todas as abas da área têm a linha pequena, ou nenhuma
    return (f'<nav class="abas abas--area" aria-label="{nome}">'
            + "".join(f'<a href="{u}"><span>{NOMES_ABAS.get(u, t)}</span>' + (f"<small>{NOTAS_ABAS[u]}</small>" if notas else "") + "</a>" for u, t in links) + "</nav>")


def ler_mudancas():
    """O que mudou em cada projeto de uma versão oficial para a outra, de textos/mudancas/<chave>.json (ferramentas/explica): entra o que
    passou no teste automático e na segunda leitura, e o "ficou igual", que é da comparação feita por programa, sem redator."""
    itens = {}
    for a in sorted(glob.glob(os.path.join(RAIZ, "textos", "mudancas", "*-*-*.json"))):
        r = json.loads(ler(a))
        c = r.get("conferencia") or {}
        if c.get("comparacao") or (c.get("teste_automatico") == "aprovado" and c.get("segunda_leitura") == "aprovado" and c.get("leitura_humana") != "reprovado"):
            itens[r["chave"]] = r["etapas"]
    return itens


FATIAS_RESUMO = 64   # recortes/resumos/<número % 64>.json: a ficha baixa só a fatia da proposição


def ler_resumos(cfg):
    """Os resumos que vão ao site, de textos/resumos/<chave>.json. Entra só o que passou no teste automático e na
    segunda leitura (ferramentas/resumos). Com resumos.exige_leitura_humana em config/site.json, entra só o que o
    André aprovou; o que a leitura humana reprovou nunca entra."""
    pasta = os.path.join(RAIZ, "textos", "resumos")
    exige = bool((cfg.get("resumos") or {}).get("exige_leitura_humana"))
    itens = {}
    if not os.path.isdir(pasta):
        return itens
    for a in sorted(os.listdir(pasta)):
        if not re.fullmatch(r"[A-Z]+-\d+-\d{4}\.json", a):   # sem-resumo.json e LEIA-ME.md ficam de fora
            continue
        r = json.loads(ler(os.path.join(pasta, a)))
        c = r.get("conferencia") or {}
        humana = c.get("leitura_humana")
        if c.get("teste_automatico") != "aprovado" or c.get("segunda_leitura") != "aprovado" or humana == "reprovado":
            continue
        if humana != "aprovado" and exige:
            continue
        if not r.get("dica") or not re.fullmatch(r"[A-Z]+-\d+-\d{4}", r.get("chave") or ""):
            continue
        # sem inteiro teor (resumo feito da ementa), a fonte aponta para a página oficial da proposição
        itens[r["chave"]] = {"dica": r["dica"], "ficha": r.get("ficha") or r["dica"],
                             "texto_lido": r.get("texto_lido") or next(iter(r.get("fontes") or []), None),
                             "fonte_lida_em": r.get("fonte_lida_em"),
                             # qual texto foi resumido (texto inicial, aprovado pela Câmara, enviado à sanção...) e a data
                             # dele; os resumos de antes de 11/12/2026 não guardam isso e ficam com "texto oficial"
                             "texto_desc": r.get("texto_lido_desc"), "texto_data": r.get("texto_lido_data")}
    return itens


def gravar_resumos(saida, itens):
    pasta = os.path.join(saida, "recortes", "resumos")
    os.makedirs(pasta, exist_ok=True)
    # dicas.json: [dica, data em que o texto oficial foi lido, qual texto, data do texto], para o cursor e o botão Resumo
    dicas = {k: [r["dica"], r["fonte_lida_em"]] + ([r["texto_desc"], r["texto_data"]] if r.get("texto_desc") else [])
             for k, r in itens.items()}
    gravar(os.path.join(pasta, "dicas.json"), json.dumps({"itens": dicas}, ensure_ascii=False, separators=(",", ":")))
    # um arquivo por página que mostra o resumo na lista, só com as proposições que ela cita: {chave: resumo}
    for nome, arquivos in (("hoje", ("hoje.json", "prazos.json")), ("votacoes", ("votacoes.json",)), ("pauta", ("pauta.json",)), ("governo", ("governo/*.json",)), ("supremo", ("supremo.json",))):
        citadas = set()
        for arq in arquivos:
            for caminho in glob.glob(os.path.join(saida, "recortes", arq)):
                citadas |= set(re.findall(r'"([A-Z]+-\d+-\d{4})"', ler(caminho)))
        gravar(os.path.join(pasta, f"{nome}.json"), json.dumps({k: itens[k]["dica"] for k in sorted(citadas & itens.keys())}, ensure_ascii=False, separators=(",", ":")))
    fatias, mudou = {}, ler_mudancas()
    for k, r in itens.items():
        if mudou.get(k):
            r = r | {"mudou": mudou[k]}
        fatias.setdefault(int(k.split("-")[1]) % FATIAS_RESUMO, {})[k] = r
    for n, d in fatias.items():
        gravar(os.path.join(pasta, f"{n}.json"), json.dumps(d, ensure_ascii=False, separators=(",", ":")))


def chave_situacao(casa, nome):
    """A mesma chave de P.semAcento no navegador: sem acento, minúsculas, espaços juntos."""
    t = unicodedata.normalize("NFD", str(nome or ""))
    t = "".join(c for c in t if not "\u0300" <= c <= "\u036f").lower()
    return casa + "|" + " ".join(t.split())


def gravar_glossario(saida):
    """recortes/glossario.json: os termos do glossário (textos/glossario/termos.json), com a fonte de cada um por
    extenso, e o dicionário das situações (textos/glossario/situacoes.json), com o índice pela chave da situação."""
    pasta = os.path.join(RAIZ, "textos", "glossario")
    if not os.path.isdir(pasta):
        return 0
    g = json.loads(ler(os.path.join(pasta, "termos.json")))
    s = json.loads(ler(os.path.join(pasta, "situacoes.json")))
    fontes = g["fontes"]
    termos = []
    for t in g["termos"]:
        fs = []
        for f in t.get("fonte", []):
            base = fontes[f["de"]]
            fs.append({"nome": base["nome"], "url": base["url"].replace("{id}", f.get("id", "")), **({"ref": f["ref"]} if f.get("ref") else {})})
        termos.append({k: v for k, v in t.items() if k != "fonte"} | {"fontes": fs})
    ids = {t["id"] for t in termos}
    indice = {}
    for i, x in enumerate(s["situacoes"]):
        faltam = [t for t in x["termos"] if t not in ids]
        if faltam:
            raise SystemExit(f"situação {x['nomes'][0]} cita termo que não existe: {faltam}")
        for n in x["nomes"]:
            indice[chave_situacao(x["casa"], n)] = i
    doc = {"conferido_em": g["conferido_em"], "conferido_ate": g.get("conferido_ate"), "grupos": g["grupos"], "termos": termos,
           "situacoes": s["situacoes"], "indice": indice,
           "fonte_situacoes": s["fonte"], "situacoes_conferidas_em": s["conferido_em"]}
    gravar(os.path.join(saida, "recortes", "glossario.json"), json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    return len(termos)


def gravar_briefing(origem, recortes):
    """As últimas edições do briefing (ferramentas/briefing), uma por arquivo, e briefing.json, com a mais nova em poucas linhas para a capa."""
    dias = sorted(os.path.basename(a)[:-5] for a in glob.glob(os.path.join(origem, "20??-??-??.json")))
    for d in dias:
        gravar(os.path.join(recortes, "briefing", d + ".json"), ler(os.path.join(origem, d + ".json")))
    ed = json.loads(ler(os.path.join(origem, dias[-1] + ".json"))) if dias else {}
    gravar(os.path.join(recortes, "briefing.json"), json.dumps({"dias": dias} | {k: ed[k] for k in ("dia", "hora", "n", "veiculos") if k in ed} | ({"t": ed["abre"]["t"], "v": ed["abre"]["v"]} if ed else {}), ensure_ascii=False))


def descricao(meta, corpo):
    """A descrição da página: a do cabeçalho dela ou o texto fixo logo abaixo do título."""
    m = re.search(r'<p class="cab__sub"[^>]*>(.*?)</p>', corpo, re.S)
    return meta.get("descricao") or (html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else "")


def partidos_com_pagina(recortes):
    """As siglas que têm página. As outras (partido só com prefeito, ou que já não existe) aparecem no site sem link."""
    caminho = os.path.join(recortes, "partidos.json")
    if not os.path.exists(caminho):
        return []
    d = json.loads(ler(caminho))
    return [x[d["campos"].index("sigla")] for x in d["linhas"]]


# como se entra no site, em /sobre#acesso: aberto (True) ou fechado pelo login (False)
ACESSO = {
    True: ("Aberto por enquanto; visitas contadas sem cookie; a lista de acompanhamento fica só no seu navegador",
           "O painel foi feito para as pessoas de uma lista de acesso, com entrada por link enviado ao e-mail. Por enquanto o endereço principal está aberto, só com dado público e fora dos buscadores, e o rodapé diz isso."),
    False: ("Só para quem está na lista de acesso; visitas contadas sem cookie de rastreio; a lista de acompanhamento fica só no seu navegador",
            "Entra quem está numa lista de acesso, por um link enviado ao e-mail, que vale por 7 dias, como a sessão que ele abre. Um cookie, só deste site, guarda a sessão."),
}


def montar(dados, saida):
    cfg = json.loads(ler(os.path.join(RAIZ, "config", "site.json")))
    demo = not cfg["login"]["fechado"]
    shutil.rmtree(saida, ignore_errors=True)
    os.makedirs(saida)
    for pasta in ("estilo", "js", "vendor", "bandeiras"):
        shutil.copytree(os.path.join(SITE, pasta), os.path.join(saida, pasta))
    for icone in ICONES:
        shutil.copy(os.path.join(SITE, icone), os.path.join(saida, icone))
    gravar(os.path.join(saida, "robots.txt"), "User-agent: *\nDisallow: /\n")
    versoes = {c: hash_de(os.path.join(saida, c)) for c in ("estilo/painel.css", "js/painel.js")}
    topo = ler(os.path.join(SITE, "parciais", "topo.html"))
    rodape = ler(os.path.join(SITE, "parciais", "rodape.html"))
    icones, v_icones = links_icones(), versao_icones()
    fatias = 512
    try:
        from recortes.gerar import N_FATIAS
        fatias = N_FATIAS
    except Exception:
        pass
    resumos = ler_resumos(cfg)
    falha = ler(os.path.join(SITE, "parciais", "falha.js"))
    from recortes.fotos import sem_miniatura
    painel = {"nome": cfg["nome"], "selo": cfg["selo"], "endereco": cfg["endereco"], "antigos": cfg["enderecos_antigos"], "demo": demo, "fatias": fatias, "legislatura": cfg["legislatura_atual"],
              "resumos": {"n": len(resumos), "fatias": FATIAS_RESUMO}, "sem_foto": sem_miniatura(os.path.join(dados, "recortes")),
              "partidos": partidos_com_pagina(os.path.join(dados, "recortes"))}
    mudou = f"<script>\n{ler(os.path.join(SITE, 'parciais', 'endereco.js'))}</script>\n" if cfg["enderecos_antigos"] else ""
    selo_min = cfg["selo"][:1].lower() + cfg["selo"][1:]
    sub = lambda t: t.replace("{{NOME}}", cfg["nome"]).replace("{{SELO}}", cfg["selo"]).replace("{{SELO_MIN}}", selo_min).replace("{{ACESSO}}", ACESSO[demo][0]).replace("{{ACESSO_TEXTO}}", ACESSO[demo][1])
    paginas = 0
    for raiz, _, arqs in os.walk(os.path.join(SITE, "paginas")):
        for a in sorted(arqs):
            if not a.endswith(".html"):
                continue
            origem = os.path.join(raiz, a)
            rel = os.path.relpath(origem, os.path.join(SITE, "paginas"))
            txt = ler(origem)
            m = re.match(r"<!--(\{.*?\})-->\s*", txt, re.S)
            meta = json.loads(m.group(1)) if m else {}
            corpo = txt[m.end():] if m else txt
            area = meta.get("area", "geral")
            if area not in AREAS:
                raise SystemExit(f"{rel}: área desconhecida: {area}")
            corpo = corpo.replace("<!--abas-->", abas(topo, area))
            menu = f' data-menu="{meta["menu"]}"' if meta.get("menu") else ""   # item do alto que não é o da área: a página do Supremo tem as abas do Congresso
            scripts = []
            scripts.append(f'<script src="/js/painel.js?v={versoes["js/painel.js"]}" defer></script>')
            for js in meta.get("js", []):
                scripts.append(f'<script src="/js/{js}?v={hash_de(os.path.join(SITE, "js", js))}" defer></script>')
            estilos = "".join(f'<link rel="stylesheet" href="/estilo/{e}?v={hash_de(os.path.join(SITE, "estilo", e))}">\n' for e in meta.get("css", []))   # só da página
            cab = cabecalho(topo, busca=not (meta.get("simples") or meta.get("sem_busca")), menu=not meta.get("simples"))
            titulo = f"{meta['titulo']} · {cfg['nome']}" if meta.get("titulo") else cfg["nome"]
            # o que aparece quando alguém manda o endereço por mensagem: o título, a descrição da página e o ícone
            sobre = html.escape(sub(descricao(meta, corpo) or cfg["descricao"]), quote=True)
            pagina = f"""<!DOCTYPE html>
<html lang="pt-BR" data-area="{area}"{menu}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{titulo}</title>
<meta name="description" content="{sobre}">
<meta property="og:type" content="website">
<meta property="og:locale" content="pt_BR">
<meta property="og:site_name" content="{cfg['nome']}">
<meta property="og:title" content="{meta.get('titulo') or cfg['nome']}">
<meta property="og:description" content="{sobre}">
<meta property="og:image" content="{cfg['endereco']}/icone-512.png?v={v_icones}">
<meta name="twitter:card" content="summary">
{icones}
<link rel="preload" href="/vendor/geist.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/estilo/painel.css?v={versoes['estilo/painel.css']}">
{estilos}<script>window.PAINEL={json.dumps(painel, ensure_ascii=False)};if(!("currentCSSZoom" in document.documentElement))document.documentElement.classList.add("sem-zoom")</script>
{mudou}<script>
{falha}</script>
{chr(10).join(scripts)}
</head>
<body>
{sub(cab)}
<main id="conteudo" class="pg" tabindex="-1">
{sub(corpo)}
</main>
{sub(rodape)}
</body>
</html>
"""
            gravar(os.path.join(saida, rel), pagina)
            paginas += 1
    rec = os.path.join(dados, "recortes")
    if os.path.isdir(rec):
        shutil.copytree(rec, os.path.join(saida, "recortes"))
        # a última nota do dia (ferramentas/nota). Vai como está, com a data: é a capa que só a mostra no dia dela (site/js/paginas/capa.js)
        nota = os.path.join(dados, "nota", "nota.json")
        gravar(os.path.join(saida, "recortes", "nota.json"), ler(nota) if os.path.isfile(nota) else "{}")
        gravar_briefing(os.path.join(dados, "briefing"), os.path.join(saida, "recortes"))
    if resumos:
        gravar_resumos(saida, resumos)
    termos = gravar_glossario(saida)
    # Ferramentas (simuladores migrados): montadas pelo próprio pacote
    sim = os.path.join(RAIZ, "ferramentas", "montar.py")
    if os.path.exists(sim):
        r = subprocess.run([sys.executable, sim, "--saida", saida], cwd=RAIZ)
        if r.returncode:
            raise SystemExit("falha ao montar os simuladores")
    print(f"site montado em {saida}: {paginas} páginas, {'aberto' if demo else 'fechado pelo login'}, recortes {'incluídos' if os.path.isdir(rec) else 'AUSENTES'}, {len(resumos)} resumos, {termos} termos no glossário")


if __name__ == "__main__":
    sys.path.insert(0, RAIZ)
    ap = argparse.ArgumentParser()
    ap.add_argument("--dados", default=os.path.join(RAIZ, "dados"))
    ap.add_argument("--saida", default=os.path.join(RAIZ, "publico"))
    a = ap.parse_args()
    montar(os.path.abspath(a.dados), os.path.abspath(a.saida))
