"""Desenho dos mapas a partir da malha do IBGE (coleta/mapas.py).

Grava em recortes/mapa/:
  <UF>.json      o estado com todos os municípios: contorno, nome e os números que colorem o mapa
  BR.json        o contorno dos 27 estados, para o mapa clicável do país
  municipios.json  o país por município, um contorno para cada um: o mapa de /municipios, que o navegador pinta na medida escolhida
  repasse.webp   o país por município, em cinco tons conforme o repasse da União por habitante

Projeção equirretangular com o fator do paralelo médio de cada desenho: para um estado, a deformação não se nota. Os pontos
caem numa grade inteira, a mesma para vizinhos, então a divisa comum continua comum depois de arredondar.

Ilhas longe da costa saem do quadro (Trindade, Atol das Rocas) para o estado não encolher; Fernando de Noronha, que tem ficha,
vai para um canto do mapa de Pernambuco, ampliada, e a página diz isso.
"""
import gzip
import json
import math
import os
import re

NORONHA = "2605459"
LADO = 1000                 # maior lado do desenho do estado, em unidades do SVG
PONTOS_MAX = 14000          # acima disso o estado usa a malha mínima do IBGE, para a página não pesar
FAIXAS = 5
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ler(base):
    p = os.path.join(base, "mapas", "malha.json.gz")
    if not os.path.exists(p):
        return None
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return json.load(f)


def _caixa(aneis):
    xs = [v for a in aneis for v in a[0::2]]
    ys = [v for a in aneis for v in a[1::2]]
    return min(xs), min(ys), max(xs), max(ys)


def _area(anel):
    n = len(anel) // 2
    return abs(sum(anel[2 * i] * anel[2 * ((i + 1) % n) + 1] - anel[2 * ((i + 1) % n)] * anel[2 * i + 1] for i in range(n))) / 2


def _continente(aneis):
    """Sem as ilhas afastadas: fica o que está a menos de meio grau da caixa do maior pedaço (Trindade está a mais de 1.000 km)."""
    x0, y0, x1, y1 = _caixa([max(aneis, key=_area)])
    m = 5000
    return [a for a in aneis if (c := _caixa([a]))[2] >= x0 - m and c[0] <= x1 + m and c[3] >= y0 - m and c[1] <= y1 + m]


class Quadro:
    """Converte décimos de milésimo de grau em unidades do desenho."""

    def __init__(self, caixa, lado):
        x0, y0, x1, y1 = caixa
        self.k = math.cos(math.radians((y0 + y1) / 2 / 1e4))
        self.x0, self.y1 = x0, y1
        self.e = lado / max((x1 - x0) * self.k, y1 - y0)
        self.w, self.h = math.ceil((x1 - x0) * self.k * self.e), math.ceil((y1 - y0) * self.e)

    def ponto(self, x, y):
        return round((x - self.x0) * self.k * self.e), round((self.y1 - y) * self.e)

    def anel(self, a):
        saida = []
        for i in range(0, len(a), 2):
            p = self.ponto(a[i], a[i + 1])
            if not saida or saida[-1] != p:
                saida.append(p)
        if len(saida) > 1 and saida[0] == saida[-1]:
            saida.pop()
        return saida


def _num(v, primeiro=False):
    return str(v) if v < 0 or primeiro else " " + str(v)


def caminho(quadro, aneis, dx=0, dy=0):
    """Atributo `d` do SVG, com passos relativos e inteiros. Um município menor que um ponto da grade vira um losango."""
    partes = []
    for a in aneis:
        ps = quadro.anel(a)
        if len(ps) < 3:
            continue
        x, y = ps[0]
        d = f"M{x + dx}{_num(y + dy)}l"
        for i, (px, py) in enumerate(ps[1:]):
            d += _num(px - x, i == 0) + _num(py - y)
            x, y = px, py
        partes.append(d + "z")
    if not partes and aneis:
        x, y = quadro.ponto(aneis[0][0], aneis[0][1])
        partes.append(f"M{x + dx - 2}{_num(y + dy)}l2-2 2 2-2 2z")
    return "".join(partes)


def encarte(malha, uf, ids, lado=240):
    """O estado pequeno, sem as divisas, para o canto do mapa da ficha: ({"w", "h", "d"}, {ibge: (x, y)} com o meio de cada município)."""
    aneis = _continente(malha["uf"][uf])
    q = Quadro(_caixa(aneis), lado)
    centros = {}
    for i in ids:
        ls = malha["min"].get(i)
        if ls:
            x0, y0, x1, y1 = _caixa([max(ls, key=_area)])
            x, y = q.ponto((x0 + x1) / 2, (y0 + y1) / 2)
            centros[i] = (min(max(x, 0), q.w), min(max(y, 0), q.h))
    return {"w": q.w, "h": q.h, "d": caminho(q, aneis)}, centros


def estado(malha, uf, ids, dados):
    """O estado com os municípios. `dados`: {ibge: [nome, ...números]}, que vão junto de cada contorno."""
    med = {i: malha["med"][i] for i in ids if i in malha["med"]}
    pontos = sum(len(a) // 2 for ls in med.values() for a in ls)
    fonte = med if pontos <= PONTOS_MAX else {i: malha["min"][i] for i in ids if i in malha["min"]}
    dentro = {i: _continente(a) for i, a in fonte.items() if i != NORONHA}
    q = Quadro(_caixa([a for ls in dentro.values() for a in ls]), LADO)
    saida = {"uf": uf, "w": q.w, "h": q.h, "m": [[i, caminho(q, a)] + dados[i] for i, a in sorted(dentro.items())]}
    if NORONHA in fonte:
        ilha = Quadro(_caixa(fonte[NORONHA]), 70)
        saida["m"].append([NORONHA, caminho(ilha, fonte[NORONHA], q.w - ilha.w - 6, 6)] + dados[NORONHA])
        saida["ampliada"] = NORONHA
    return saida


def brasil(malha, lado=LADO):
    """Contorno dos estados e o quadro do desenho, o mesmo da imagem por município."""
    q = Quadro(_caixa([a for ls in malha["uf"].values() for a in _continente(ls)]), lado)
    return q, {"w": q.w, "h": q.h, "uf": [[uf, caminho(q, _continente(malha["uf"][uf]))] for uf in sorted(malha["uf"])]}


def pontos(malha, saida, gravar, lista, novos, periodo):
    """mapa/novos.json: um ponto por município (o centro do contorno) e os que receberam empenho novo, do maior para o menor.

    novos: [[ibge, nome, uf, valor, n]]; periodo: {"de", "ate", "com", "sem", "municipios"}. O desenho é o mesmo de BR.json."""
    q, br = brasil(malha)
    onde = {}
    for i in sorted(lista):
        ls = _continente(malha["min"].get(i) or [])
        if i == NORONHA or not ls:
            continue
        a = max(ls, key=_area)
        xs, ys, area = 0, 0, 0
        for k in range(0, len(a), 2):
            x0, y0, x1, y1 = a[k], a[k + 1], a[(k + 2) % len(a)], a[(k + 3) % len(a)]
            z = x0 * y1 - x1 * y0
            xs, ys, area = xs + (x0 + x1) * z, ys + (y0 + y1) * z, area + z
        onde[i] = q.ponto(xs / (3 * area), ys / (3 * area)) if area else q.ponto(a[0], a[1])
    gravar(saida, "mapa/novos.json", {"w": br["w"], "h": br["h"], "pontos": [v for i in sorted(onde) for v in onde[i]],
                                      "novos": [[*onde[i], round(v), nome, uf, i] for i, nome, uf, v, _ in novos if i in onde], **periodo})


def tons():
    """Os tons do mapa, lidos dos tokens de site/estilo/painel.css (--mapa-1 a --mapa-5): a cor não se escreve aqui."""
    with open(os.path.join(RAIZ, "site", "estilo", "painel.css"), encoding="utf-8") as f:
        t = dict(re.findall(r"--(mapa-\d):(#[0-9A-Fa-f]{6})\b", f.read()))
    return [t[f"mapa-{k}"] for k in range(1, FAIXAS + 1)]


def _do_maior(malha):
    """(ibge, anel) de todos os municípios, do maior anel para o menor: quem é cercado por outro (São Caetano, Águas de São Pedro) fica por cima."""
    return [(i, a) for _, i, a in sorted(((_area(a), i, a) for i, ls in malha["min"].items() if i != NORONHA for a in _continente(ls)), key=lambda x: (-x[0], x[1]))]


def municipios(malha, saida, gravar, lado=1400):
    """mapa/municipios.json: {"w", "h", "uf": [[uf, contorno]], "m": [[ibge, contorno]]}, na ordem em que se pinta."""
    q, br = brasil(malha, lado)
    aneis = {}
    for i, a in _do_maior(malha):
        aneis.setdefault(i, []).append(a)
    gravar(saida, "mapa/municipios.json", br | {"m": [[i, caminho(q, ls)] for i, ls in aneis.items()]})


def faixas(valores):
    """Limites que dividem os municípios em cinco grupos com o mesmo número de municípios."""
    vs = sorted(v for v in valores if v is not None)
    return [vs[len(vs) * k // FAIXAS] for k in range(1, FAIXAS)] if vs else []


def imagem(malha, valores, arquivo, largura=1000, escala=3):
    """O país por município, em WebP com fundo transparente. Devolve os limites das faixas."""
    from PIL import Image, ImageDraw
    q, _ = brasil(malha)
    e = largura / q.w * escala
    lim, cor = faixas(valores.values()), tons()
    im = Image.new("RGBA", (round(q.w * e), round(q.h * e)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    q.e *= e
    for i, a in _do_maior(malha):
        ps, v = q.anel(a), valores.get(i)
        if len(ps) >= 3:
            c = cor[0 if v is None else sum(v >= x for x in lim)]
            d.polygon(ps, fill=c, outline=c)
    im = im.resize((largura, round(q.h * largura / q.w)), Image.Resampling.LANCZOS)
    os.makedirs(os.path.dirname(arquivo), exist_ok=True)
    im.save(arquivo, "WEBP", quality=82, method=6)
    return lim


def gerar(malha, saida, gravar, lista, numeros, repasse_hab):
    """lista: {ibge: {"nome", "uf"}}; numeros: {ibge: [...]}, gravados com cada contorno; repasse_hab: {ibge: reais por habitante}."""
    por_uf = {}
    for i, x in lista.items():
        por_uf.setdefault(x["uf"], []).append(i)
    dados = {i: [x["nome"]] + numeros[i] for i, x in lista.items()}
    for uf, ids in por_uf.items():
        gravar(saida, f"mapa/{uf}.json", estado(malha, uf, ids, dados))
    lim = imagem(malha, repasse_hab, os.path.join(saida, "mapa", "repasse.webp"))
    gravar(saida, "mapa/BR.json", brasil(malha)[1] | {"faixas": [round(x) for x in lim]})
    municipios(malha, saida, gravar)
    return lim
