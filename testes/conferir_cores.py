"""Confere a regra de cores do painel (identidade Brasília, escolhida pelo André em 22/12/2026).

1. Toda cor vive nos tokens de `site/estilo/painel.css` (bloco `:root`): nenhuma cor escrita solta no estilo,
   nas páginas, no cabeçalho ou no JavaScript. Gráfico lê o token com `P.cor` e `P.tons`. Fica de fora o ícone do
   site (arquivo SVG solto).
   Os simuladores recebem os mesmos tokens na montagem: as folhas de `ferramentas/` (`paleta.css`, `no_site.css`)
   também não podem escrever cor. As cores do pacote original, em `importados/`, ficam como vieram; a troca das que
   vão para os gráficos é a tabela `CORES_JS` de `ferramentas/montar.py`, que aponta para os tokens.
2. Todo token que o JavaScript pede existe.
3. Os pares de texto e fundo que o site usa passam do contraste mínimo de leitura (4,5 para 1). Cada área (Congresso,
   Emendas, Estados e municípios, e a geral) tem a sua cor: os pares que usam a cor da área são medidos nas quatro.

Uso: python testes/conferir_cores.py
"""
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
ESTILO = RAIZ / "site" / "estilo" / "painel.css"
COR = re.compile(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(")
MINIMO = 4.5

# (texto, fundo, onde aparece)
PARES = [
    ("ink", "fundo", "texto corrido"),
    ("ink", "tinta", "cabeçalho de tabela, faixa de filtros, linha sob o cursor"),
    ("ink", "branco", "campos e botões"),
    ("marca", "fundo", "títulos, marca, aba ativa"),
    ("marca", "branco", "selo e botões"),
    ("branco", "marca", "botão cheio, faixa de demonstração"),
    ("sec", "fundo", "texto de apoio"),
    ("sec", "tinta", "rótulo de filtro"),
    ("ter", "fundo", "rótulo de grupo do menu"),
    ("ter", "branco", "texto de exemplo dos campos"),
    ("sec", "branco", "descrição nas sugestões da busca"),
    ("marca", "tinta", "sugestão escolhida na busca"),
    ("branco", "camara", "placa da Câmara no simulador"),
    ("branco", "senado", "placa do Senado no simulador"),
    ("camara", "fundo", "número e nome da Câmara"),
    ("camara", "camara-lav", "faixa e etiqueta da Câmara"),
    ("senado", "fundo", "número e nome do Senado"),
    ("senado", "senado-lav", "faixa e etiqueta do Senado"),
    ("congresso", "fundo", "nome do Congresso"),
    ("congresso", "congresso-lav", "faixa e etiqueta do Congresso"),
    ("ok", "fundo", "estado em dia"),
    ("atencao", "fundo", "estado de atenção"),
    ("atencao", "atencao-lav", "prazo próximo com fundo"),
    ("ruim", "fundo", "estado de falha"),
    ("ruim", "ruim-lav", "prazo vencendo com fundo, mensagem de erro"),
]
# medidos em cada área (data-area no <html>), com o valor que o token --area tem nela
PARES_AREA = [
    ("branco", "area", "título e texto no campo de cor"),
    ("branco", "area-escura", "aba do campo de cor e texto sobre o quarto de círculo"),
    ("area", "branco", "botão sob o cursor no campo de cor, ligação das fichas"),
    ("ink", "area-lav", "faixa de números"),
    ("ink", "area-lav2", "faixa de números, colunas alternadas"),
    ("sec", "area-lav", "segunda linha da faixa de números"),
    ("sec", "area-lav2", "segunda linha da faixa de números, colunas alternadas"),
]


def luminancia(cor):
    cor = cor.lstrip("#")
    if len(cor) == 3:
        cor = "".join(c * 2 for c in cor)
    canais = [int(cor[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    r, g, b = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canais]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a, b):
    la, lb = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def main():
    falhas = []
    css = ESTILO.read_text(encoding="utf-8")
    ini = css.index(":root{")
    fim = css.index("}", ini)
    tokens = dict(re.findall(r"--([a-z0-9-]+):(#[0-9A-Fa-f]{3,8})\b", css[ini:fim]))
    areas = {"geral": css[ini:fim], **dict(re.findall(r'^\[data-area="([a-z]+)"\]\{(.*)\}$', css, re.M))}
    if set(areas) != {"geral", "congresso", "emendas", "cidades"}:
        falhas.append(f"painel.css: áreas esperadas e áreas achadas não batem: {sorted(areas)}")
    # token que aponta para outro (--area:var(--azul)): vale a cor do apontado
    por_area = {a: {n: tokens[v] for n, v in re.findall(r"--(area[a-z0-9-]*):var\(--([a-z0-9-]+)\)", regra) if v in tokens} for a, regra in areas.items()}
    for a, t in por_area.items():
        faltam = set(por_area["geral"]) - set(t)
        if faltam or not t:
            falhas.append(f"painel.css: a área {a} não define {sorted(faltam) or 'cor nenhuma'}")

    # 1. nenhuma cor fora dos tokens
    sem_raiz = css[:ini] + css[fim:]
    for n, linha in enumerate(sem_raiz.splitlines(), 1):
        if COR.search(linha) and "data:image" not in linha:
            falhas.append(f"painel.css: cor escrita fora dos tokens: {linha.strip()[:110]}")
    for arq in sorted([*(RAIZ / "site" / "js").rglob("*.js"), *(RAIZ / "site" / "paginas").rglob("*.html"), *(RAIZ / "site" / "parciais").rglob("*.html")]):
        for n, linha in enumerate(arq.read_text(encoding="utf-8").splitlines(), 1):
            if COR.search(linha):
                falhas.append(f"{arq.relative_to(RAIZ)}:{n}: cor escrita no código; use o token (P.cor): {linha.strip()[:90]}")

    for arq in sorted((RAIZ / "ferramentas").glob("*.css")):
        for n, linha in enumerate(arq.read_text(encoding="utf-8").splitlines(), 1):
            if COR.search(linha):
                falhas.append(f"{arq.relative_to(RAIZ)}:{n}: cor escrita na folha dos simuladores; use o token: {linha.strip()[:90]}")
    # a troca de cores dos gráficos dos simuladores só pode apontar para tokens que existem
    montar = (RAIZ / "ferramentas" / "montar.py").read_text(encoding="utf-8")
    bloco = montar[montar.index("CORES_JS = ["):montar.index("]\n", montar.index("CORES_JS = ["))]
    for nome in sorted(set(re.findall(r"\{([a-z0-9-]+)\}", bloco))):
        if nome not in tokens:
            falhas.append(f"ferramentas/montar.py troca uma cor do simulador pelo token --{nome}, que não existe em painel.css")

    # 2. tokens pedidos pelo JavaScript
    pedidos = set()
    for arq in (RAIZ / "site" / "js").rglob("*.js"):
        pedidos |= set(re.findall(r"\bP\.cor\('([a-z0-9-]+)'\)", arq.read_text(encoding="utf-8")))
    pedidos |= {"ink"} | {f"{b}{s}" for b in ("area", "camara", "senado") for s in ("", "-2", "-3", "-4")}
    for nome in sorted(pedidos):
        if nome not in tokens and nome not in por_area["geral"]:
            falhas.append(f"o JavaScript pede o token --{nome}, que não existe em painel.css")

    # 3. contraste
    for texto, fundo, onde in PARES:
        if texto not in tokens or fundo not in tokens:
            falhas.append(f"par {texto} sobre {fundo}: token ausente")
            continue
        c = contraste(tokens[texto], tokens[fundo])
        marca = "ok  " if c >= MINIMO else "BAIXO"
        print(f"{marca} {c:5.2f}  --{texto} sobre --{fundo}  ({onde})")
        if c < MINIMO:
            falhas.append(f"contraste {c:.2f} abaixo de {MINIMO} em --{texto} sobre --{fundo} ({onde})")

    for a, t in por_area.items():
        for texto, fundo, onde in PARES_AREA:
            c = contraste({**tokens, **t}[texto], {**tokens, **t}[fundo])
            print(f"{'ok  ' if c >= MINIMO else 'BAIXO'} {c:5.2f}  --{texto} sobre --{fundo}  ({a}: {onde})")
            if c < MINIMO:
                falhas.append(f"contraste {c:.2f} abaixo de {MINIMO} em --{texto} sobre --{fundo} na área {a} ({onde})")

    if falhas:
        print("\n" + "\n".join("FALHA: " + f for f in falhas))
        sys.exit(1)
    print(f"\ncores conferidas: {len(tokens)} tokens, {len(PARES) + 4 * len(PARES_AREA)} pares de contraste, nenhuma cor fora dos tokens")


if __name__ == "__main__":
    main()
