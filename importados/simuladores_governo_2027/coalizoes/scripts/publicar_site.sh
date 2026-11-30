#!/bin/bash
# Publica o simulador de coalizões no site (repositório andreubrito/panorama-eleitoral, projeto Vercel "plataforma").
# Rodar NO MAC (o git do Mac tem as credenciais). Uso:
#   bash publicar_site.sh --simular   -> clona, aplica e mostra o que mudaria, sem commit nem push
#   bash publicar_site.sh             -> clona, aplica, commita e faz push
#   COALIZOES_MSG="..." bash publicar_site.sh  -> o mesmo, com outra mensagem de commit
set -e
export PATH=/opt/homebrew/bin:/usr/local/bin:$PATH
AQUI="$(cd "$(dirname "$0")" && pwd)"; ORIGEM="$AQUI/../saida/site"
CLONE="$HOME/panorama_tmp/clone_coalizoes_pub"
rm -rf "$CLONE"; git clone --quiet --depth 1 https://github.com/andreubrito/panorama-eleitoral.git "$CLONE"
cp "$ORIGEM/coalizoes.html" "$ORIGEM/coalizoes.css" "$ORIGEM/coalizoes.js" "$CLONE/"
cp "$ORIGEM/data/coalizoes_dados.js" "$CLONE/data/"
# página "Comissões e blocos" (irmã do simulador), quando já montada
if [ -f "$ORIGEM/comissoes.html" ]; then cp "$ORIGEM/comissoes.html" "$ORIGEM/comissoes.css" "$ORIGEM/comissoes.js" "$CLONE/"; cp "$ORIGEM/data/comissoes_dados.js" "$CLONE/data/"; fi
cd "$CLONE"
python3 - <<'PY'
import json, re, math
v = json.load(open("vercel.json", encoding="utf-8"))
if not any(r.get("source") == "/coalizoes" for r in v.get("rewrites", [])):
    v.setdefault("rewrites", []).append({"source": "/coalizoes", "destination": "/coalizoes.html"})
    open("vercel.json", "w", encoding="utf-8").write(json.dumps(v, indent=2, ensure_ascii=False) + "\n")
h = open("inteligencia.html", encoding="utf-8").read()
if "coalizoes.html" not in h:
    cores = ["#c62828"] * 9 + ["#e65100", "#43a047", "#fbc02d", "#1e88e5", "#5c6bc0", "#90a4ae", "#90a4ae", "#1a237e", "#1a237e", "#1a237e", "#1a237e"]
    pts = []
    for lin, n in enumerate([14, 18, 22]):
        r = 52 + lin * 16
        for j in range(n):
            a = math.pi - math.pi * j / (n - 1); k = int(j / n * len(cores))
            pts.append(f'<circle cx="{170 + r * math.cos(a):.1f}" cy="{104 - r * math.sin(a):.1f}" r="5" fill="{cores[k]}"/>')
    card = ('        <a href="coalizoes.html" class="mod-card">\n          <div class="mod-card__preview">\n            <svg viewBox="0 0 340 120" aria-hidden="true">' + "".join(pts) + '</svg>\n          </div>\n'
            '          <div class="mod-card__body">\n            <div class="mod-card__label mod-card__label--red">Governo 2027 &middot; minist&eacute;rios e Congresso</div>\n'
            '            <div class="mod-card__title">Simulador de coaliz&otilde;es</div>\n'
            '            <div class="mod-card__desc">Monte a Esplanada, partido a partido, e veja o apoio esperado na <b>C&acirc;mara</b> e no <b>Senado</b> eleitos em 2026: votos por qu&oacute;rum, chance de aprovar ou barrar, proporcionalidade e o hist&oacute;rico das coaliz&otilde;es de 1995 a 2026.</div>\n'
            '            <div class="mod-card__meta"><span class="status"><i></i>dados p&uacute;blicos</span> &middot; C&acirc;mara, Senado, TSE e SIOP &middot; n&atilde;o &eacute; previs&atilde;o de vota&ccedil;&atilde;o</div>\n'
            '            <div class="mod-card__cta">Abrir simulador <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M12 5l7 7-7 7"/></svg></div>\n'
            '          </div>\n        </a>\n')
    i = h.index('<nav class="modules__grid">'); f = h.index("</nav>", i)
    h = h[:f].rstrip(" ") + card + "      " + h[f:]
    h = h.replace('<a href="pesquisas-institutos.html">Pesquisas e Institutos</a></span>', '<a href="pesquisas-institutos.html">Pesquisas e Institutos</a><a href="coalizoes.html">Coaliz&otilde;es</a></span>', 1)
    h = h.replace("Cinco ferramentas", "Seis ferramentas", 1)
    open("inteligencia.html", "w", encoding="utf-8").write(h)
# página Comissões e blocos: rota /comissoes e item no menu de Inteligência
import os
if os.path.exists("comissoes.html"):
    v = json.load(open("vercel.json", encoding="utf-8"))
    if not any(r.get("source") == "/comissoes" for r in v.get("rewrites", [])):
        v.setdefault("rewrites", []).append({"source": "/comissoes", "destination": "/comissoes.html"})
        open("vercel.json", "w", encoding="utf-8").write(json.dumps(v, indent=2, ensure_ascii=False) + "\n")
    h = open("inteligencia.html", encoding="utf-8").read()
    alvo = '<a href="coalizoes.html">Coaliz&otilde;es</a></span>'
    if "comissoes.html" not in h and h.count(alvo) == 1:
        h = h.replace(alvo, '<a href="coalizoes.html">Coaliz&otilde;es</a><a href="comissoes.html">Comiss&otilde;es</a></span>')
        # card no painel de Inteligência: as bancadas de 2027 em duas barras (Senado e Câmara), lidas do arquivo de dados
        d = json.loads(re.search(r"=\s*(\{.*\})\s*;?\s*$", open("data/comissoes_dados.js", encoding="utf-8").read(), re.S).group(1))
        def barra(casa, y, rot):
            B = d[casa]["bancadas"]; tot = d[casa]["total"]; x = 20.0
            s = f'<text x="20" y="{y - 7}" font-size="10" font-weight="700" fill="currentColor" opacity=".72" font-family="system-ui,sans-serif">{rot}</text>'
            for bb in B:
                w = 300 * bb["n"] / tot; s += f'<rect x="{x:.1f}" y="{y}" width="{max(w - 1, .6):.1f}" height="24" fill="{bb["cor"]}"/>'; x += w
            return s
        svg = barra("senado", 26, "Senado &middot; 81 cadeiras") + barra("camara", 82, "C&acirc;mara &middot; 513 cadeiras")
        card = ('        <a href="comissoes.html" class="mod-card">\n          <div class="mod-card__preview">\n            <svg viewBox="0 0 340 120" aria-hidden="true">' + svg + '</svg>\n          </div>\n'
                '          <div class="mod-card__body">\n            <div class="mod-card__label mod-card__label--green">Congresso 2027 &middot; regimentos das duas Casas</div>\n'
                '            <div class="mod-card__title">Comiss&otilde;es e blocos</div>\n'
                '            <div class="mod-card__desc">Quantas vagas cada bancada leva em cada comiss&atilde;o da <b>C&acirc;mara</b> e do <b>Senado</b> eleitos em 2026, conforme os blocos que se formarem: a conta dos regimentos, as presid&ecirc;ncias, a maioria da coaliz&atilde;o em cada comiss&atilde;o e o que aconteceu de 2023 a 2026.</div>\n'
                '            <div class="mod-card__meta"><span class="status"><i></i>dados p&uacute;blicos</span> &middot; regimentos, C&acirc;mara, Senado e TSE &middot; cen&aacute;rios, n&atilde;o previs&atilde;o</div>\n'
                '            <div class="mod-card__cta">Abrir comiss&otilde;es <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M12 5l7 7-7 7"/></svg></div>\n'
                '          </div>\n        </a>\n')
        i = h.index('<nav class="modules__grid">'); f = h.index("</nav>", i)
        h = h[:f].rstrip(" ") + card + "      " + h[f:]
        h = h.replace("Seis ferramentas", "Sete ferramentas", 1)
        open("inteligencia.html", "w", encoding="utf-8").write(h)
PY
git add -A
echo "== alterações =="; git status --short
if [ "$1" = "--simular" ]; then echo "(simulação: nada foi commitado nem enviado)"; exit 0; fi
# mensagem do commit: variável COALIZOES_MSG (arquivo de texto em COALIZOES_MSG_ARQ tem precedência)
MSG="${COALIZOES_MSG:-feat: simulador de coalizões (página /coalizoes e card em Inteligência)}"
if [ -n "$COALIZOES_MSG_ARQ" ] && [ -f "$COALIZOES_MSG_ARQ" ]; then MSG="$(cat "$COALIZOES_MSG_ARQ")"; fi
if git diff --cached --quiet; then echo "nada a publicar: o site já está com estes arquivos"; exit 0; fi
GIT_COMMITTER_NAME="Andre Brito" GIT_COMMITTER_EMAIL="andre.ubrito@gmail.com" git commit --quiet --author="Andre Brito <andre.ubrito@gmail.com>" -m "$MSG"
git fetch --quiet origin main && git rebase --quiet origin/main
git push --quiet origin HEAD:main
echo "publicado: $(git rev-parse --short HEAD)"
