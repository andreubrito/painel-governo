#!/usr/bin/env python3
"""Monta a página "Comissões e blocos" (mesma identidade do simulador de coalizões):
(1) saida/Comissoes_e_Blocos_2027.html — arquivo único, abre sem internet;
(2) saida/site/ — comissoes.html + comissoes.css + comissoes.js + data/comissoes_dados.js, para o repositório do site.
A folha de estilo do simulador (coalizoes.css, com a letra embutida) é reaproveitada; comissoes.css só acrescenta o que é da página.
Rodar depois de 20_comissoes.py e de 19_montar_site.py."""
import base64, hashlib, os
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SITE = os.path.join(RAIZ, "site"); SAI = os.path.join(RAIZ, "saida"); DEST = os.path.join(SAI, "site"); os.makedirs(os.path.join(DEST, "data"), exist_ok=True)
le = lambda *p: open(os.path.join(*p), encoding="utf-8").read()
tpl = le(SITE, "comissoes.template.html"); js = le(SITE, "comissoes.js"); dados = le(SAI, "comissoes_dados.js"); css_p = le(SITE, "comissoes.css")
letra = base64.b64encode(open(os.path.join(SITE, "vendor", "archivo-variable.woff2"), "rb").read()).decode()
css_base = ('@font-face{font-family:"Archivo";src:url(data:font/woff2;base64,' + letra + ') format("woff2");font-weight:100 900;font-stretch:62% 125%;font-display:swap}\n' + le(SITE, "coalizoes.css"))
h = lambda s: hashlib.sha256(s.encode()).hexdigest()[:16]
fecha = lambda s: s.replace("</script", "<\\/script")
monta = lambda head, auth, nav, scripts, irma: tpl.replace("<!--HEAD-->", head).replace("<!--AUTH-->", auth).replace("<!--NAV-->", nav).replace("<!--SCRIPTS-->", scripts).replace("<!--IRMA-->", irma)
# (1) arquivo único
unico = monta("<style>\n" + css_base + "\n" + css_p + "</style>", "", "", "<script>" + fecha(dados) + "</script>\n<script>" + fecha(js) + "</script>", "")
open(os.path.join(SAI, "Comissoes_e_Blocos_2027.html"), "w", encoding="utf-8").write(unico)
# (2) versão do site: o menu é o mesmo do simulador, com o item desta página marcado
nav = le(SITE, "nav_site.html")
a, b = '<a href="coalizoes.html" class="ativa">', '<a href="comissoes.html">'
assert nav.count(a) == 1 and nav.count(b) == 1
nav = nav.replace(a, '<a href="coalizoes.html">').replace(b, '<a href="comissoes.html" class="ativa">')
head = ('  <link rel="icon" type="image/x-icon" href="assets/favicon.ico" />\n  <link rel="stylesheet" href="styles.css" />\n'
        f'  <link rel="stylesheet" href="coalizoes.css?v={h(css_base)}" />\n  <link rel="stylesheet" href="comissoes.css?v={h(css_p)}" />')
site = monta(head, '  <script src="auth.js"></script>', nav, f'<script src="data/comissoes_dados.js?v={h(dados)}"></script>\n<script src="comissoes.js?v={h(js)}"></script>',
             '<span class="cm-irma">Página irmã do <a href="coalizoes.html">Simulador de coalizões</a>.</span>')
open(os.path.join(DEST, "comissoes.html"), "w", encoding="utf-8").write(site)
open(os.path.join(DEST, "comissoes.css"), "w", encoding="utf-8").write(css_p); open(os.path.join(DEST, "comissoes.js"), "w", encoding="utf-8").write(js)
open(os.path.join(DEST, "data", "comissoes_dados.js"), "w", encoding="utf-8").write(dados)
print("arquivo único:", round(len(unico.encode()) / 1024), "KB | site: comissoes.html", round(len(site.encode()) / 1024), "KB, comissoes.css", round(len(css_p.encode()) / 1024, 1), "KB, comissoes.js", round(len(js.encode()) / 1024), "KB, dados", round(len(dados.encode()) / 1024), "KB")
