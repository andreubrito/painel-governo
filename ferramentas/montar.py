"""Monta os dois simuladores dentro do site do painel: /coalizoes e /comissoes.

As páginas, estilos, scripts e dados vêm do pacote original (ORIGEM), sem cópia: o que muda é só o que vinha do
site hospedeiro (menu, login, folha de estilo base, ECharts e o nome do site no título). Também gera os dois
arquivos únicos, com o nome do painel, para baixar e compartilhar.

Uso: python ferramentas/montar.py --saida publico
Rodado pelo scripts/montar_site.py. Quando a migração do pacote for conferida, só ORIGEM muda.
"""
import argparse
import base64
import hashlib
import json
import os
import re

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIGEM = os.path.join(RAIZ, "importados", "simuladores_governo_2027", "coalizoes")
SITE = os.path.join(ORIGEM, "site")
DADOS = os.path.join(ORIGEM, "saida")
PASTA = "ferramentas"  # pasta dos arquivos dentro de publico/

UNICOS = {"coalizoes": "Simulador_de_Coalizoes_2027.html", "comissoes": "Comissoes_e_Blocos_2027.html"}

# Menu do painel no desenho da página dos simuladores (classes site-nav, já estilizadas em coalizoes.css)
MENU = [
    ("/", "Hoje"),
    ("/congresso/bancadas", "Bancadas"),
    ("/congresso/votacoes", "Votações"),
    ("/congresso/proposicoes", "Proposições"),
    ("/congresso/pauta", "Pauta"),
    ("/congresso/prazos", "Prazos"),
    ("/coalizoes", "Coalizões"),
    ("/comissoes", "Comissões"),
    ("/dados", "Saúde dos dados"),
    ("/sobre", "Método"),
]

# O que a folha base do site hospedeiro dava ao menu e que coalizoes.css não repete
CSS_MENU = """.site-nav{display:flex;align-items:center;justify-content:space-between}
.site-nav__back{text-decoration:none;font-size:14px;letter-spacing:-.005em;white-space:nowrap}
.site-nav__back:hover{text-decoration:underline}
.site-nav__links{display:flex}
.site-nav__link{text-decoration:none;font-size:13px}
.demo{background:#8A5A00;color:#fff;font:600 13px/1.4 'Archivo',Arial,sans-serif;padding:6px clamp(20px,3.4vw,48px);text-align:center}
.unico{font-weight:600;text-decoration:underline;text-underline-offset:3px}
@media (max-width:640px){.site-nav{flex-direction:column;align-items:flex-start}.site-nav__links{width:100%;flex-wrap:wrap!important;overflow-x:visible}.site-nav__links a{flex:0 1 auto}}"""

LETRA_SITE = '@font-face{font-family:"Archivo";src:url(/vendor/archivo-variable.woff2) format("woff2");font-weight:100 900;font-stretch:62% 125%;font-display:swap}\n'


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


def menu(ativo, cfg, demo):
    itens = ""
    for u, t in MENU:
        marca = ' site-nav__link--active" aria-current="page' if u == ativo else ""
        itens += f'<a href="{u}" class="site-nav__link{marca}">{esc(t)}</a>'
    sair = "" if demo else '<a href="/api/auth/logout" class="site-nav__sair" title="Sair">sair</a>'
    faixa = ('<div class="demo" role="note">Modo de demonstração: o login ainda não foi configurado. '
             'Até lá, o endereço principal fica aberto, só com dado público.</div>') if demo else ""
    return (f'{faixa}<nav class="site-nav" aria-label="Navegação do painel">'
            f'<a href="/" class="site-nav__back">&larr; {esc(cfg["nome"])}</a>'
            f'<div class="site-nav__links">{itens}{sair}</div></nav>')


def adapta(tpl, cfg):
    """Troca o que é do site hospedeiro: nome do site no título e texto do selo."""
    tpl = re.sub(r"(<title>[^<]*?) — Panorama Eleitoral</title>", lambda m: f"{m.group(1)} · {esc(cfg['nome'])}</title>", tpl)
    assert "Panorama Eleitoral" not in tpl, "o modelo ainda cita o Panorama Eleitoral"
    tpl = tpl.replace('<span class="selo" title="Ferramenta em validação: números, textos e layout podem mudar">Versão de teste</span>',
                      f'<span class="selo" title="Ferramenta em validação: números, textos e layout podem mudar">{esc(cfg["selo"])}</span>')
    return tpl


def monta(tpl, head, nav, scripts, irma):
    for marca in ("<!--HEAD-->", "<!--AUTH-->", "<!--NAV-->", "<!--SCRIPTS-->", "<!--IRMA-->"):
        assert tpl.count(marca) == 1, f"marcador {marca} ausente ou repetido no modelo"
    return (tpl.replace("<!--HEAD-->", head).replace("<!--AUTH-->", "").replace("<!--NAV-->", nav)
            .replace("<!--SCRIPTS-->", scripts).replace("<!--IRMA-->", irma))


def montar(saida, demo):
    cfg = json.loads(le(RAIZ, "config", "site.json"))
    dest = os.path.join(saida, PASTA)
    letra64 = base64.b64encode(open(os.path.join(SITE, "vendor", "archivo-variable.woff2"), "rb").read()).decode()
    letra_unico = ('@font-face{font-family:"Archivo";src:url(data:font/woff2;base64,' + letra64 +
                   ') format("woff2");font-weight:100 900;font-stretch:62% 125%;font-display:swap}\n')
    css_base = le(SITE, "coalizoes.css")
    css_cm = le(SITE, "comissoes.css")
    ech = le(SITE, "vendor", "echarts.min.js")
    arquivos = {
        "coalizoes.css": LETRA_SITE + css_base + "\n" + CSS_MENU + "\n",
        "comissoes.css": css_cm,
        "coalizoes.js": le(SITE, "coalizoes.js"),
        "comissoes.js": le(SITE, "comissoes.js"),
        "coalizoes_dados.js": le(DADOS, "coalizoes_dados.js"),
        "comissoes_dados.js": le(DADOS, "comissoes_dados.js"),
    }
    for nome, txt in arquivos.items():
        grava(os.path.join(dest, nome), txt)
    v = {n: h(t) for n, t in arquivos.items()}
    url = lambda n: f"/{PASTA}/{n}?v={v[n]}"
    icone = '  <link rel="icon" href="/favicon.svg" type="image/svg+xml">\n'
    baixar = lambda chave, rot: (f' <a class="unico" href="/{PASTA}/{UNICOS[chave]}" download>Baixar {rot} em arquivo único</a>, '
                                 'que abre sem internet.')

    # Simulador de coalizões
    tpl = adapta(le(SITE, "coalizoes.template.html"), cfg)
    html = monta(tpl,
                 icone + f'  <link rel="stylesheet" href="{url("coalizoes.css")}">',
                 menu("/coalizoes", cfg, demo),
                 f'<script src="/vendor/echarts.min.js"></script>\n<script src="{url("coalizoes_dados.js")}"></script>\n<script src="{url("coalizoes.js")}"></script>',
                 ' Veja também: <a href="/comissoes" style="font-weight:700;text-decoration:underline;text-underline-offset:3px">Comissões e blocos</a>.'
                 + baixar("coalizoes", "o simulador"))
    grava(os.path.join(saida, "coalizoes.html"), html)
    unico = monta(tpl, "<style>\n" + letra_unico + css_base + "</style>", "",
                  "<script>" + fecha(ech) + "</script>\n<script>" + fecha(arquivos["coalizoes_dados.js"]) + "</script>\n<script>" + fecha(arquivos["coalizoes.js"]) + "</script>", "")
    grava(os.path.join(dest, UNICOS["coalizoes"]), unico)

    # Comissões e blocos
    tpl = adapta(le(SITE, "comissoes.template.html"), cfg)
    html = monta(tpl,
                 icone + f'  <link rel="stylesheet" href="{url("coalizoes.css")}">\n  <link rel="stylesheet" href="{url("comissoes.css")}">',
                 menu("/comissoes", cfg, demo),
                 f'<script src="{url("comissoes_dados.js")}"></script>\n<script src="{url("comissoes.js")}"></script>',
                 '<span class="cm-irma">Página irmã do <a href="/coalizoes">Simulador de coalizões</a>.' + baixar("comissoes", "esta página") + '</span>')
    grava(os.path.join(saida, "comissoes.html"), html)
    unico = monta(tpl, "<style>\n" + letra_unico + css_base + "\n" + css_cm + "</style>", "",
                  "<script>" + fecha(arquivos["comissoes_dados.js"]) + "</script>\n<script>" + fecha(arquivos["comissoes.js"]) + "</script>", "")
    grava(os.path.join(dest, UNICOS["comissoes"]), unico)
    print(f"simuladores montados em {saida}: /coalizoes e /comissoes, mais os dois arquivos únicos em /{PASTA}/")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", required=True)
    a = ap.parse_args()
    montar(os.path.abspath(a.saida), demo=not os.environ.get("AUTH_JWT_SECRET"))
