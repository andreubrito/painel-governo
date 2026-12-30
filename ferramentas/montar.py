"""Monta os dois simuladores dentro do site do painel: /coalizoes e /comissoes.

As páginas, estilos, scripts e dados vêm do pacote original (ORIGEM), sem cópia. O que muda é o que vinha do site
hospedeiro (cabeçalho, login, folha de estilo base, ECharts e o nome do site no título) e a paleta:

- cabeçalho: o mesmo do painel (site/parciais/topo.html), com o estilo dele (trecho marcado em site/estilo/painel.css)
  e o script comum (/js/painel.js), que cuida do menu, da busca e do que fica fixo ao rolar;
- identidade Ficha: os tokens e a letra do painel mais ferramentas/paleta.css, e as cores dos gráficos trocadas
  pelos tokens.

Também gera os dois arquivos únicos, com a mesma identidade, para baixar e compartilhar. Eles não levam
o cabeçalho do site: abrem sozinhos, sem internet.

Uso: python ferramentas/montar.py --saida publico
Rodado pelo scripts/montar_site.py, depois de copiar site/js para a saída. Quando a migração do pacote for conferida,
só ORIGEM muda.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from scripts.montar_site import links_icones  # noqa: E402
ORIGEM = os.path.join(RAIZ, "importados", "simuladores_governo_2027", "coalizoes")
SITE = os.path.join(ORIGEM, "site")
DADOS = os.path.join(ORIGEM, "saida")
PASTA = "ferramentas"  # pasta dos arquivos dentro de publico/

UNICOS = {"coalizoes": "Simulador_de_Coalizoes_2027.html", "comissoes": "Comissoes_e_Blocos_2027.html"}

# Cores escritas nos scripts do pacote (gráficos e legendas), trocadas pelos tokens do painel na montagem.
# (texto no pacote, texto novo com o nome do token entre chaves, quantas vezes aparece). A contagem é conferida:
# se o pacote mudar, a montagem para em vez de publicar gráfico com cor antiga.
CORES_JS = [
    ('txt: "#101513"', 'txt: "{ink}"', 1),
    ('mut: "#55605A"', 'mut: "{sec}"', 1),
    ('lin: "#D5D9D4"', 'lin: "{line}"', 1),
    ('backgroundColor: "#101513"', 'backgroundColor: "{ink}"', 1),
    ('color: "#111"', 'color: "{ink}"', 1),
    # quem vota com o governo: laranja contra, petróleo a favor, nas duas Casas
    ('casaHist === "camara" ? ["#D9705E", "#EDB5A8", "#F4F5F2", "#A6D0BA", "#4FA27A"] : ["#D9705E", "#EDB5A8", "#F4F5F2", "#A9BDE2", "#5B82C4"]', '["{critica-2}", "{tinta}", "{area-2}"]', 1),
    ('casaHist === "camara" ? "#0E6B45" : "#1B4B9B"', '"{area}"', 1),
    ('#0E6B45', '{camara}', 5),
    ('#1B4B9B', '{senado}', 2),
    ('#101513', '{marca}', 6),
    ('"700 13px', '"500 13px', 1),
    ('border-radius:0;box-shadow:none', 'border-radius:8px;box-shadow:none', 1),
]

# a letra escrita nos scripts do pacote (gráficos)
LETRA_JS = [('fontFamily: "Archivo, Arial, sans-serif"', 2), ('px Archivo, Arial', 1)]

# Acertos nos scripts do pacote, com a mesma conferência das cores: o desenho dos gráficos passa por ferramentas/graficos.js,
# e o nome de partido sai como no resto do painel, sem CAIXA ALTA
ACERTOS_JS = {
    "coalizoes.js": [
        ('CH[id].setOption(opt, true);', 'CO_GRAFICO(CH[id], id, opt, el);', 1),
        ('CH[id] = echarts.init(el, null, { renderer: "canvas" });', 'CH[id] = CO_GRAFICO.novo(el);', 1),
        # a dica do hemiciclo no telão: o cursor vem em pixels da tela, e o estilo escreve em pixels da página (graficos.js)
        ('const w = TIP.offsetWidth, h = TIP.offsetHeight;', 'const w = TIP.offsetWidth, h = TIP.offsetHeight, z = document.documentElement.currentCSSZoom || 1, X = e.clientX / z, Y = e.clientY / z;', 1),
        ('Math.max(8, Math.min(window.innerWidth - w - 8, e.clientX + 14))', 'Math.max(8, Math.min(window.innerWidth / z - w - 8, X + 14))', 1),
        ('Math.max(8, e.clientY + 16 + h > window.innerHeight ? e.clientY - h - 12 : e.clientY + 16)', 'Math.max(8, Y + 16 + h > window.innerHeight / z ? Y - h - 12 : Y + 16)', 1),
        ('"S/PART": "Sem partido" };', '"S/PART": "Sem partido", CIDADANIA: "Cidadania", "sem partido": "Sem partido", outros: "Outros" };', 1),
        ('data: ps, axisLabel: { color: t.txt }', 'data: ps, axisLabel: { color: t.txt, formatter: nomeP }', 1),
        ('<b>${ps[p.value[1]]}</b>', '<b>${nomeP(ps[p.value[1]])}</b>', 1),
        ('</span> ${r[0]}</td>', '</span> ${nomeP(r[0])}</td>', 1),
        ('${esc(c.partidos)}', '${esc(c.partidos.split(" ").map(nomeP).join(", "))}', 1),
        ('({ name: p, type: "bar"', '({ name: nomeP(p), type: "bar"', 1),
        ('(barrar ? "contra, de " : "de ")', '(barrar ? "contra, precisa de " : "precisa de ")', 1),            # "270 de 257" parecia erro
    ],
    "comissoes.js": [
        ('fica verde quando', 'fica em destaque quando', 1),
        ('<span class="co-mini">de ${x.maioria}</span>', '<span class="co-mini">maioria ${x.maioria}</span>', 1),   # "15 de 14" parecia erro
        ('background:${m.cor}" title="${esc(m.curto)}: ${x.u[m.id]}"', 'background:${m.cor};color:${CO_LETRA(m.cor)}" title="${esc(m.curto)}: ${x.u[m.id]}"', 1),
    ],
}


def le(*p):
    with open(os.path.join(*p), encoding="utf-8") as f:
        return f.read()


def grava(c, txt):
    os.makedirs(os.path.dirname(c), exist_ok=True)
    with open(c, "w", encoding="utf-8") as f:
        f.write(txt)


def h(s):
    return hashlib.sha256(s.encode()).hexdigest()[:16]


def fecha(s):
    return s.replace("</script", "<\\/script")


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def do_painel():
    """O que os simuladores tomam do painel: as letras (@font-face), os tokens de cor (bloco :root), o estilo do cabeçalho
    (trecho marcado) e o próprio cabeçalho."""
    css = le(RAIZ, "site", "estilo", "painel.css")
    ini = css.index(":root{")
    letras = "\n".join(re.findall(r"^@font-face\{.*\}$", css[:ini], re.M)) + "\n"
    assert letras.count("@font-face") >= 2, "não achei as letras do painel em painel.css"
    raiz = css[ini:css.index("}", ini) + 1]
    tokens = dict(re.findall(r"--([a-z0-9-]+):(#[0-9A-Fa-f]{3,8})\b", raiz))
    fim = "/* <<< cabeçalho */"
    estilo = css[css.index("/* >>> cabeçalho"):css.index(fim) + len(fim)]
    topo = re.sub(r"<!--/?(?:busca|menu)-->", "", le(RAIZ, "site", "parciais", "topo.html"))
    return letras, raiz, tokens, estilo, topo


def suaviza(css):
    """A folha do pacote na identidade do painel: letra de no máximo peso médio e sem esticar, fio fino e cinza no lugar
    do traço preto. Cor, canto e medida própria ficam em ferramentas/paleta.css."""
    css = re.sub(r"font-stretch:[0-9.]+%;?", "", css)
    css = re.sub(r"font-weight:(\d{3})", lambda m: "font-weight:" + ("500" if int(m.group(1)) >= 600 else "400"), css)
    css = re.sub(r"(border(?:-(?:top|bottom|left|right))?:)[0-9.]+px solid var\(--ink\)", r"\1 1px solid var(--line-2)", css)
    return css.replace(": 1px", ":1px").replace("#fff", "var(--branco)").replace("#2A322E", "var(--sec)").replace("#8A938D", "var(--ter)").replace("#aab2ad", "var(--ponto)")


def acerta(nome):
    js = le(SITE, nome)
    for velho, novo, n in ACERTOS_JS[nome]:
        assert js.count(velho) == n, f"acerto {velho!r}: esperava {n} em {nome}, achei {js.count(velho)}"
        js = js.replace(velho, novo)
    return js


def cores_js(js, tokens):
    for velho, novo, n in CORES_JS:
        assert js.count(velho) == n, f"cor {velho!r}: esperava {n} no script do pacote, achei {js.count(velho)}"
        js = js.replace(velho, novo.format(**tokens))
    for velho, n in LETRA_JS:
        assert js.count(velho) == n, f"letra {velho!r}: esperava {n} no script do pacote, achei {js.count(velho)}"
        js = js.replace(velho, velho.replace("Archivo", "Geist"))
    assert not re.search("#101513|#55605A|#0E6B45|#1B4B9B", js), "sobrou cor do modelo antigo no script do simulador"
    return js


def adapta(tpl, cfg):
    """Troca o que é do site hospedeiro: nome do site no título e texto do selo."""
    tpl = re.sub(r"(<title>[^<]*?) — Panorama Eleitoral</title>", lambda m: f"{m.group(1)} · {esc(cfg['nome'])}</title>", tpl)
    assert "Panorama Eleitoral" not in tpl, "o modelo ainda cita o Panorama Eleitoral"
    tpl = tpl.replace('<span class="selo" title="Ferramenta em validação: números, textos e layout podem mudar">Versão de teste</span>',
                      f'<span class="selo" title="Ferramenta em validação: números, textos e layout podem mudar">{esc(cfg["selo"])}</span>')
    tpl, n = re.subn(r'(<div class="marca">)<svg .*?</svg>', lambda m: f'{m.group(1)}<b class="marca__nome">{esc(cfg["nome"])}</b>', tpl, count=1, flags=re.S)
    assert n == 1, "não achei a marca do modelo"
    assert tpl.count('<html lang="pt-BR" data-theme="light">') == 1
    tpl = tpl.replace('<html lang="pt-BR" data-theme="light">', '<html lang="pt-BR" data-area="simuladores">')
    # para o leitor de tela, a página toda é o conteúdo principal, e o cabeçalho do pacote é só o começo dela
    for velho, novo in (('<div class="co-wrap pg', '<div role="main" class="co-wrap pg'), ('<header class="topo">', '<div class="topo">'), ('</header>', '</div>')):
        assert tpl.count(velho) == 1, f"esperava um {velho!r} no modelo"
        tpl = tpl.replace(velho, novo)
    return tpl


def no_site(tpl):
    """Na página do site, o conteúdo do simulador é o alvo do atalho "Pular para o conteúdo" do cabeçalho."""
    return tpl.replace('<div role="main"', '<div role="main" id="conteudo" tabindex="-1"')


def monta(tpl, head, nav, scripts, irma):
    for marca in ("<!--HEAD-->", "<!--AUTH-->", "<!--NAV-->", "<!--SCRIPTS-->", "<!--IRMA-->"):
        assert tpl.count(marca) == 1, f"marcador {marca} ausente ou repetido no modelo"
    return (tpl.replace("<!--HEAD-->", head).replace("<!--AUTH-->", "").replace("<!--NAV-->", nav)
            .replace("<!--SCRIPTS-->", scripts).replace("<!--IRMA-->", irma))


def config_do_painel(cfg, demo, saida):
    """O que o script comum do painel (painel.js) espera em window.PAINEL. Igual ao que scripts/montar_site.py grava."""
    fatias, sem_foto = 512, []
    try:
        import sys
        sys.path.insert(0, RAIZ)
        from recortes.fotos import sem_miniatura
        sem_foto = sem_miniatura(os.path.join(saida, "recortes"))
        from recortes.gerar import N_FATIAS
        fatias = N_FATIAS
    except Exception:
        pass
    return {"nome": cfg["nome"], "selo": cfg["selo"], "endereco": cfg["endereco"], "antigos": cfg["enderecos_antigos"], "demo": demo, "fatias": fatias, "legislatura": cfg["legislatura_atual"], "sem_foto": sem_foto}


def montar(saida):
    cfg = json.loads(le(RAIZ, "config", "site.json"))
    demo = not cfg["login"]["fechado"]
    dest = os.path.join(saida, PASTA)
    letras, raiz, tokens, css_cab, topo = do_painel()
    def embute(m):
        with open(os.path.join(RAIZ, "site", "vendor", m.group(1)), "rb") as f:
            return "url('data:font/woff2;base64," + base64.b64encode(f.read()).decode() + "')"
    letras_unico = re.sub(r"url\('/vendor/([a-z-]+\.woff2)'\)", embute, letras)
    assert "/vendor/" not in letras_unico
    paleta = "\n/* tokens do painel */\n" + raiz + "\n" + le(RAIZ, "ferramentas", "paleta.css")
    css_base = suaviza(le(SITE, "coalizoes.css")) + paleta          # vale para a página do site e para o arquivo único
    css_cm = suaviza(le(SITE, "comissoes.css"))
    ech = le(SITE, "vendor", "echarts.min.js")
    acesso = le(RAIZ, "ferramentas", "acesso.js") + "\n"
    arquivos = {
        "coalizoes.css": letras + css_base + "\n" + css_cab + "\n" + le(RAIZ, "ferramentas", "no_site.css"),
        "comissoes.css": css_cm,
        "coalizoes.js": acesso + le(RAIZ, "ferramentas", "graficos.js") + "\n" + cores_js(acerta("coalizoes.js"), tokens),
        "comissoes.js": acesso + acerta("comissoes.js"),
        "coalizoes_dados.js": le(DADOS, "coalizoes_dados.js"),
        "comissoes_dados.js": le(DADOS, "comissoes_dados.js"),
    }
    for nome, txt in arquivos.items():
        grava(os.path.join(dest, nome), txt)
    v = {n: h(t) for n, t in arquivos.items()}
    url = lambda n: f"/{PASTA}/{n}?v={v[n]}"
    comum = os.path.join(saida, "js", "painel.js")
    assert os.path.exists(comum), "falta js/painel.js na saída: rode scripts/montar_site.py, que copia o site antes de chamar este script"
    cabeca = (f'{links_icones()}\n'
              '  <link rel="preload" href="/vendor/geist.woff2" as="font" type="font/woff2" crossorigin>\n'
              f'<script>window.PAINEL={json.dumps(config_do_painel(cfg, demo, saida), ensure_ascii=False)};if(!("currentCSSZoom" in document.documentElement))document.documentElement.classList.add("sem-zoom")</script>\n')
    if cfg["enderecos_antigos"]:
        cabeca += f"<script>\n{le(RAIZ, 'site', 'parciais', 'endereco.js')}</script>\n"
    painel = f'<script src="/js/painel.js?v={h(le(comum))}" defer></script>\n'
    cab = topo.replace("{{NOME}}", esc(cfg["nome"])).replace("{{SELO}}", esc(cfg["selo"]))
    # o nome vai escrito no link: a Vercel desvia o endereço .html para o limpo, e o arquivo chegava sem a extensão (24/12/2026)
    baixar = lambda chave, rot: (f' <a href="/{PASTA}/{UNICOS[chave]}" download="{UNICOS[chave]}">Baixar {rot} em arquivo único</a>, '
                                 'que abre sem internet.')

    # Simulador de coalizões
    tpl = adapta(le(SITE, "coalizoes.template.html"), cfg)
    html = monta(no_site(tpl),
                 cabeca + f'  <link rel="stylesheet" href="{url("coalizoes.css")}">',
                 cab,
                 painel + f'<script src="/vendor/echarts.min.js"></script>\n<script src="{url("coalizoes_dados.js")}"></script>\n<script src="{url("coalizoes.js")}"></script>',
                 ' Veja também: <a href="/comissoes">Comissões e blocos</a>.'
                 + baixar("coalizoes", "o simulador"))
    grava(os.path.join(saida, "coalizoes.html"), html)
    unico = monta(tpl, "<style>\n" + letras_unico + css_base + "</style>", "",
                  "<script>" + fecha(ech) + "</script>\n<script>" + fecha(arquivos["coalizoes_dados.js"]) + "</script>\n<script>" + fecha(arquivos["coalizoes.js"]) + "</script>", "")
    grava(os.path.join(dest, UNICOS["coalizoes"]), unico)

    # Comissões e blocos
    tpl = adapta(le(SITE, "comissoes.template.html"), cfg)
    html = monta(no_site(tpl),
                 cabeca + f'  <link rel="stylesheet" href="{url("coalizoes.css")}">\n  <link rel="stylesheet" href="{url("comissoes.css")}">',
                 cab,
                 painel + f'<script src="{url("comissoes_dados.js")}"></script>\n<script src="{url("comissoes.js")}"></script>',
                 ' <span class="cm-irma">Página irmã do <a href="/coalizoes">Simulador de coalizões</a>.' + baixar("comissoes", "esta página") + '</span>')
    grava(os.path.join(saida, "comissoes.html"), html)
    unico = monta(tpl, "<style>\n" + letras_unico + css_base + "\n" + css_cm + "</style>", "",
                  "<script>" + fecha(arquivos["comissoes_dados.js"]) + "</script>\n<script>" + fecha(arquivos["comissoes.js"]) + "</script>", "")
    grava(os.path.join(dest, UNICOS["comissoes"]), unico)
    print(f"simuladores montados em {saida}: /coalizoes e /comissoes, mais os dois arquivos únicos em /{PASTA}/")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", required=True)
    a = ap.parse_args()
    montar(os.path.abspath(a.saida))
