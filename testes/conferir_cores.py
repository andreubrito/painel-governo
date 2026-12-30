"""Confere a regra de cores do painel (identidade do modelo Ficha, aprovada pelo André em 23/12/2026).

1. Toda cor vive nos tokens de `site/estilo/painel.css` (bloco `:root`): nenhuma cor escrita solta no estilo (nem nas
   folhas de uma página só, como `dossie.css`), nas páginas, no cabeçalho ou no JavaScript. Gráfico lê o token com `P.cor` e `P.tons`. Fica de fora o ícone do
   site (arquivo SVG solto).
   Os simuladores recebem os mesmos tokens na montagem: as folhas de `ferramentas/` (`paleta.css`, `no_site.css`)
   também não podem escrever cor. As cores do pacote original, em `importados/`, ficam como vieram; a troca das que
   vão para os gráficos é a tabela `CORES_JS` de `ferramentas/montar.py`, que aponta para os tokens.
2. Todo token que o JavaScript ou uma dessas folhas pede existe.
3. Os pares de texto e fundo que o site usa passam do contraste mínimo de leitura (4,5 para 1).
4. O sublinhado com traço, cor ou espessura vai por extenso (text-decoration-line, -style, -color, -thickness): o atalho com mais de uma
   palavra só vale no Safari a partir do 26.2, e o iPhone anterior a ele ficava sem o sublinhado.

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
    ("branco", "area", "botão cheio"),
    ("branco", "area-escura", "botão cheio sob o cursor"),
    ("area", "fundo", "link das fichas, área atual do menu"),
    ("area", "tinta", "link nos painéis da capa e nos filtros"),
    ("area", "area-lav", "opção marcada"),
    ("ink", "area-lav", "opção marcada, texto"),
    ("sec", "area-lav", "opção marcada, segunda linha"),
    ("atencao", "tinta", "prazo próximo em faixa cinza"),
    ("area-lav", "area", "texto de apoio no quadro pintado da Hoje"),
    ("ink", "area-4", "calendário de prazos, dia com até três"),
    ("ink", "area-3", "calendário de prazos, dia com quatro a nove"),
    ("dos-azul", "fundo", "dossiê, título e número do assunto"),
    ("dos-azul", "dos-azul-lav", "dossiê, título e número do assunto"),
    ("dos-ocre", "fundo", "dossiê, título e número do assunto"),
    ("dos-ocre", "dos-ocre-lav", "dossiê, título e número do assunto"),
    ("dos-verde", "fundo", "dossiê, título e número do assunto"),
    ("dos-verde", "dos-verde-lav", "dossiê, título e número do assunto"),
    ("dos-ameixa", "fundo", "dossiê, título e número do assunto"),
    ("dos-ameixa", "dos-ameixa-lav", "dossiê, título e número do assunto"),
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
    # 1. nenhuma cor fora dos tokens
    sem_raiz = css[:ini] + css[fim:]
    for n, linha in enumerate(sem_raiz.splitlines(), 1):
        if COR.search(linha) and "data:image" not in linha:
            falhas.append(f"painel.css: cor escrita fora dos tokens: {linha.strip()[:110]}")
    for arq in sorted([*(RAIZ / "site" / "js").rglob("*.js"), *(RAIZ / "site" / "paginas").rglob("*.html"), *(RAIZ / "site" / "parciais").rglob("*.html")]):
        for n, linha in enumerate(arq.read_text(encoding="utf-8").splitlines(), 1):
            if COR.search(linha):
                falhas.append(f"{arq.relative_to(RAIZ)}:{n}: cor escrita no código; use o token (P.cor): {linha.strip()[:90]}")

    outras = [a for a in sorted((RAIZ / "site" / "estilo").glob("*.css")) if a != ESTILO]
    for arq in [*outras, *sorted((RAIZ / "ferramentas").glob("*.css"))]:
        for n, linha in enumerate(arq.read_text(encoding="utf-8").splitlines(), 1):
            if COR.search(linha):
                falhas.append(f"{arq.relative_to(RAIZ)}:{n}: cor escrita na folha de estilo; use o token: {linha.strip()[:90]}")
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
        if nome not in tokens:
            falhas.append(f"o JavaScript pede o token --{nome}, que não existe em painel.css")

    # estas folhas também usam medida e letra do painel e o que uma define para a outra (as duas do dossiê vão juntas no mesmo arquivo)
    todos = set(re.findall(r"--([a-z0-9-]+):", css + "".join(a.read_text(encoding="utf-8") for a in outras)))
    for arq in outras:
        txt = arq.read_text(encoding="utf-8")
        for nome in sorted(set(re.findall(r"var\(--([a-z0-9-]+)", txt)) - todos - {"k", "px"}):
            falhas.append(f"{arq.name} pede o token --{nome}, que não existe em painel.css")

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

    # 4. o atalho do sublinhado
    for linha in (l for a in [ESTILO, *outras] for l in re.findall(r"[^{}]*\{[^{}]*(?<![\w-])text-decoration:\s*\w+\s+[^;}]+", a.read_text(encoding="utf-8"))):
        falhas.append(f"folha de estilo: sublinhado no atalho, que o iPhone anterior ao iOS 26.2 não entende: {' '.join(linha.split())[-110:]}")

    if falhas:
        print("\n" + "\n".join("FALHA: " + f for f in falhas))
        sys.exit(1)
    print(f"\ncores conferidas: {len(tokens)} tokens, {len(PARES)} pares de contraste, nenhuma cor fora dos tokens")


if __name__ == "__main__":
    main()
