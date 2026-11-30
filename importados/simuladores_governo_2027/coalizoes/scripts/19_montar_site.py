#!/usr/bin/env python3
"""Monta as duas versões da página do simulador (modelo A · Dois plenários):
(1) saida/Simulador_de_Coalizoes_2027.html — arquivo único, abre sem internet;
(2) saida/site/ — coalizoes.html + coalizoes.css + coalizoes.js + data/coalizoes_dados.js, para o repositório do site.
A letra (Archivo, licença OFL) vai embutida na folha de estilo, para a página não depender de outro servidor.
Uso: python3 19_montar_site.py [--nav arquivo_com_o_nav_do_site.html] [--echarts endereço_do_echarts]"""
import base64, hashlib, os, sys
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SITE = os.path.join(RAIZ, "site"); SAI = os.path.join(RAIZ, "saida"); DEST = os.path.join(SAI, "site"); os.makedirs(os.path.join(DEST, "data"), exist_ok=True)
le = lambda *p: open(os.path.join(*p), encoding="utf-8").read()
tpl = le(SITE, "coalizoes.template.html"); js = le(SITE, "coalizoes.js"); dados = le(SAI, "coalizoes_dados.js"); ech = le(SITE, "vendor", "echarts.min.js")
letra = base64.b64encode(open(os.path.join(SITE, "vendor", "archivo-variable.woff2"), "rb").read()).decode()
css = ('@font-face{font-family:"Archivo";src:url(data:font/woff2;base64,' + letra + ') format("woff2");font-weight:100 900;font-stretch:62% 125%;font-display:swap}\n' + le(SITE, "coalizoes.css"))
h = lambda s: hashlib.sha256(s.encode()).hexdigest()[:16]
fecha = lambda s: s.replace("</script", "<\\/script")


def monta(head, auth, nav, scripts, irma=""):
    return tpl.replace("<!--HEAD-->", head).replace("<!--AUTH-->", auth).replace("<!--NAV-->", nav).replace("<!--SCRIPTS-->", scripts).replace("<!--IRMA-->", irma)


# (1) arquivo único
unico = monta("<style>\n" + css + "</style>", "", "", "<script>" + fecha(ech) + "</script>\n<script>" + fecha(dados) + "</script>\n<script>" + fecha(js) + "</script>")
open(os.path.join(SAI, "Simulador_de_Coalizoes_2027.html"), "w", encoding="utf-8").write(unico)
# (2) versão do site
nav = le(SITE, "nav_site.html")
if "--nav" in sys.argv: nav = le(sys.argv[sys.argv.index("--nav") + 1])
ech_url = "https://cdn.jsdelivr.net/npm/echarts@5.5.1/dist/echarts.min.js"
if "--echarts" in sys.argv: ech_url = sys.argv[sys.argv.index("--echarts") + 1]
head = ('  <link rel="icon" type="image/x-icon" href="assets/favicon.ico" />\n  <link rel="stylesheet" href="styles.css" />\n'
        f'  <link rel="stylesheet" href="coalizoes.css?v={h(css)}" />')
site = monta(head, '  <script src="auth.js"></script>', nav,
             f'<script src="{ech_url}"></script>\n<script src="data/coalizoes_dados.js?v={h(dados)}"></script>\n<script src="coalizoes.js?v={h(js)}"></script>',
             ' Veja também: <a href="comissoes.html" style="font-weight:700;text-decoration:underline;text-underline-offset:3px">Comissões e blocos</a>.')
open(os.path.join(DEST, "coalizoes.html"), "w", encoding="utf-8").write(site)
open(os.path.join(DEST, "coalizoes.css"), "w", encoding="utf-8").write(css); open(os.path.join(DEST, "coalizoes.js"), "w", encoding="utf-8").write(js)
open(os.path.join(DEST, "data", "coalizoes_dados.js"), "w", encoding="utf-8").write(dados)
print("arquivo único:", round(len(unico.encode()) / 1024), "KB | site: coalizoes.html", round(len(site.encode()) / 1024), "KB, coalizoes.css", round(len(css.encode()) / 1024), "KB, coalizoes.js", round(len(js.encode()) / 1024), "KB; nav do site:", "sim" if nav else "não")
