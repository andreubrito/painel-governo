"""Mapa desenhado da ficha do município e do estado: o lugar na região, com rodovias, águas, área urbana e as cidades em volta.

Substitui a imagem de satélite (pedido do André de 24/12/2026: "Satélite fica ruim"). O desenho é todo de linhas e áreas, feito no navegador
a partir de quadros que várias fichas dividem, como num mapa da internet: cada quadro sai uma vez só, e a ficha guarda apenas a sua janela.

Grava em recortes/:
  carta/<z>/<coluna>-<linha>.json   um quadro de 1024 × 1024 unidades, com as camadas que existirem nele:
      m  [[ibge, d]]               municípios (quadros usados por fichas de cidade)
      s  [[uf, d]]                 estados (quadros usados por fichas de estado)
      p, a, u, e, f                países vizinhos, águas, áreas urbanas, rodovias estaduais e rodovias principais, um traçado cada
      c  [[ibge, nome, x, y, pop]] sedes, da mais para a menos populosa
      b  [[sigla, quanto anda no quadro, x, y, x, y...]]   as placas das rodovias, com os lugares em que cabem
e devolve a janela de cada lugar (`vistas`): "v" {"z", "k", "x", "y"}, "d" (contorno) e "div" (quem faz divisa, com o ponto do número).

Projeção Web Mercator. A janela tem 392 × 240 pontos, e o desenho vai em meio ponto, de 0 a 784 por 0 a 480.
"""
import gzip
import json
import math
import os

from coleta.carta import area, simplifica

LARG, ALT = 392, 240          # a janela, em pontos da tela
CENTRO = 0.41                 # o lugar fica um pouco à esquerda: o canto direito de baixo é do encarte
Z_MAX = 10
LADO = 512                    # lado do quadro em pontos do mosaico; o desenho dele vai de 0 a 1024
MARGEM = 12                   # quanto o desenho passa da borda do quadro: a página corta ali, e o corte não aparece
TOL = 1.1                     # menor detalhe que se guarda, em unidades do desenho (meio ponto da tela)
TOL_DIVISA = 2                # nas divisas, um ponto: são metade do peso dos quadros
AREA_MIN = {"a": 170, "u": 80, "p": 40}
Z_ESTADUAIS = 8               # abaixo disso (estado inteiro ou município enorme), só as rodovias federais e as estaduais compridas
PAIS_MIN = 9000               # pedaço de outro país que merece o nome, no quadrado do desenho
KM_TRONCO = 300               # comprida: a partir de quantos quilômetros, somando os trechos pavimentados
KM_TRACO = 50                 # e com pelo menos um traço seguido deste tamanho: "MG-900" junta 113 acessos espalhados, 979 km ao todo
PLACAS = {True: (12, 55), False: (4, 120)}   # em quantos pontos do quadro a placa de uma rodovia pode ficar e o vão entre eles: no do estado, mais perto
Z_SEDES = 7                   # até este nível o quadro cobre centenas de cidades: vão as maiores de cada estado, com um vão entre elas
N_SEDES, VAO_SEDES = 24, 14   # quantas por estado e a menor distância entre duas, em unidades do desenho


def _mundo(x, y):
    """Décimos de milésimo de grau → posição no mundo, de 0 a 1 (Web Mercator)."""
    return (x / 1e4 + 180) / 360, (1 - math.asinh(math.tan(math.radians(y / 1e4))) / math.pi) / 2


def janela(aneis, larg=0.46, alt=0.72, kmax=1.0, kmin=0.55):
    """Nível do mosaico, escala (pontos da tela por pixel do mosaico) e canto da janela que enquadra o lugar, dado em posições no mundo."""
    n = 256 * 2 ** Z_MAX
    xs, ys = [p[0] * n for a in aneis for p in a], [p[1] * n for a in aneis for p in a]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    z, k = Z_MAX, min(kmax, larg * LARG / max(x1 - x0, 1e-6), alt * ALT / max(y1 - y0, 1e-6))
    while k < kmin and z > 4:
        z, k = z - 1, k * 2
    f = 2 ** (z - Z_MAX)
    return {"z": z, "k": round(k, 3), "x": round((x0 + x1) / 2 * f - LARG * CENTRO / k, 1), "y": round((y0 + y1) / 2 * f - ALT / 2 / k, 1)}


def quadros(v):
    """Os quadros que a janela usa: (z, coluna, linha)."""
    x1, y1 = v["x"] + LARG / v["k"], v["y"] + ALT / v["k"]
    n = 2 ** (v["z"] - 1)
    return {(v["z"], x, y) for x in range(int(v["x"] // LADO), int(x1 // LADO) + 1) for y in range(int(v["y"] // LADO), int(y1 // LADO) + 1) if 0 <= x < n and 0 <= y < n}


# ---------------------------------------------------------------------- traçados
def _n(v, primeiro=False):
    return str(v) if v < 0 or primeiro else " " + str(v)


def _d(ps, fecha):
    """Atributo `d` do SVG com passos relativos e inteiros; "" se não sobra desenho."""
    r = []
    for x, y in ps:
        p = (round(x), round(y))
        if not r or r[-1] != p:
            r.append(p)
    if fecha and len(r) > 1 and r[0] == r[-1]:
        r.pop()
    if len(r) < (3 if fecha else 2):
        return ""
    x, y = r[0]
    return f"M{x} {y}l" + "".join(_n(b[0] - a[0], i == 0) + _n(b[1] - a[1]) for i, (a, b) in enumerate(zip(r, r[1:]))) + ("z" if fecha else "")


def _recorta(ps, eixo, limite, maior):
    """Um lado do recorte de Sutherland-Hodgman."""
    saida = []
    for i, p in enumerate(ps):
        q = ps[i - 1]
        dp, dq = (p[eixo] >= limite) == maior, (q[eixo] >= limite) == maior
        if dp != dq:
            t = (limite - q[eixo]) / (p[eixo] - q[eixo])
            saida.append((q[0] + (p[0] - q[0]) * t, q[1] + (p[1] - q[1]) * t))
        if dp:
            saida.append(p)
    return saida


def _no_quadro(ps, larg, alt, folga=MARGEM):
    """O polígono cortado na moldura de 0 a larg por 0 a alt, com a folga."""
    for eixo, lim, m in ((0, -folga, True), (0, larg + folga, False), (1, -folga, True), (1, alt + folga, False)):
        if any((p[eixo] >= lim) != m for p in ps):
            ps = _recorta(ps, eixo, lim, m)
            if not ps:
                return ps
    return ps


def tracado(aneis, v):
    """Contorno na janela `v`: (d, maior pedaço)."""
    d, maior, e = "", None, 512 * 2 ** v["z"] * v["k"]
    ox, oy = 2 * v["x"] * v["k"], 2 * v["y"] * v["k"]
    for a in aneis:
        ps = _no_quadro([(x * e - ox, y * e - oy) for x, y in a], 2 * LARG, 2 * ALT)
        t = _d(ps, True)
        if t:
            d += t
            ar = area(ps)
            if maior is None or ar > maior[0]:
                maior = (ar, ps)
    return d, maior


def _folga(r, x, y):
    """Distância do ponto à divisa ou à borda da janela, a que for menor; negativa quando ele cai fora do pedaço."""
    fora, perto = True, 1e12
    for (x1, y1), (x2, y2) in zip(r[-1:] + r[:-1], r):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            fora = not fora
        dx, dy = x2 - x1, y2 - y1
        t = max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy))) if dx or dy else 0
        perto = min(perto, (x - x1 - t * dx) ** 2 + (y - y1 - t * dy) ** 2)
    perto = min(math.sqrt(perto), x, y, 2 * LARG - x, 2 * ALT - y)
    return -perto if fora else perto


def meio(r):
    """Ponto para o número do vizinho: o centro da caixa do pedaço que aparece ou, se ele cai fora do município ou rente à divisa,
    o ponto de dentro mais longe dela (em 24/12/2026, um em cada três municípios tinha um número por cima da cidade errada)."""
    xs, ys = [min(max(x, 0), 2 * LARG) for x, _ in r], [min(max(y, 0), 2 * ALT) for _, y in r]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    nota = lambda x, y: (round(_folga(r, x, y)), -abs(x - cx) - abs(y - cy), x, y)      # no empate, o mais perto do centro
    melhor = nota(cx, cy)
    if melhor[0] < 14:
        # em linhas que cortam o pedaço, o meio de cada trecho de dentro; depois, passos cada vez menores em volta do melhor
        for k in range(1, 12):
            y = y0 + (y1 - y0) * k / 12
            cortes = sorted((b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0] for a, b in zip(r[-1:] + r[:-1], r) if (a[1] > y) != (b[1] > y))
            for a, b in zip(cortes[0::2], cortes[1::2]):
                melhor = max(melhor, nota((max(a, 0) + min(b, 2 * LARG)) / 2, y))
        passo = max(x1 - x0, y1 - y0) / 16
        while passo > 1:
            x, y = melhor[2:]
            melhor = max(melhor, *(nota(x + dx * passo, y + dy * passo) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))))
            passo /= 2
    return round(melhor[2]), round(melhor[3])


# ---------------------------------------------------------------------- divisas
class Divisas:
    """Contornos em cada nível do mapa, sem os pontos que não mudam o desenho e sem fresta entre vizinhos: cada divisa é simplificada uma vez só,
    do mesmo jeito para os dois lados. `aneis`: {id: [[x, y, x, y...]]} em décimos de milésimo de grau."""

    def __init__(self, aneis):
        self.donos, self.cheia = {}, {}        # quem passa por cada ponto: o mesmo ponto em dois contornos é divisa
        for i, ls in aneis.items():
            self.cheia[i] = []
            for a in ls:
                ps = list(zip(a[0::2], a[1::2]))
                if ps[0] == ps[-1]:
                    ps.pop()
                if len(ps) >= 3:
                    self.cheia[i].append(ps)
                    for p in ps:
                        self.donos.setdefault(p, set()).add(i)
        self.leve, self.mundo = {Z_MAX + 1: self.cheia}, {}
        self.vizinhos = {}
        for s in self.donos.values():
            if len(s) > 1:
                for i in s:
                    self.vizinhos.setdefault(i, set()).update(s - {i})

    def _nivel(self, z):
        if z not in self.leve:
            self.leve[z] = self._simplifica(self._nivel(z + 1), TOL_DIVISA * 360 / (512 * 2 ** z) * 1e4)
        return self.leve[z]

    def nivel(self, z):
        """{id: [[(x, y), ...]]} em posições no mundo, com o detalhe que cabe no nível z."""
        if z not in self.mundo:
            onde = {}
            self.mundo[z] = {i: [[onde.get(p) or onde.setdefault(p, _mundo(*p)) for p in a] for a in ls] for i, ls in self._nivel(z).items()}
        return self.mundo[z]

    def _simplifica(self, aneis, tol):
        feitos, saida, donos = {}, {}, self.donos

        def arco(ps):
            direto = (ps[0], ps[1]) <= (ps[-1], ps[-2])
            ps = ps if direto else ps[::-1]
            chave = (ps[0], ps[1], ps[-1], len(ps))
            if chave not in feitos:
                feitos[chave] = simplifica(ps, tol)
            return feitos[chave] if direto else feitos[chave][::-1]
        for i, ls in aneis.items():
            saida[i] = []
            for ps in ls:
                n, quem = len(ps), [donos[p] for p in ps]
                # os cantos em que muda quem divide o traço ficam sempre; ilha e enclave começam no mesmo ponto para os dois lados
                nos = [k for k in range(n) if len(quem[k]) > 2 or quem[k] != quem[k - 1] or quem[k] != quem[(k + 1) % n]] or [min(range(n), key=lambda k: ps[k])]
                anel = []
                for a, b in zip(nos, nos[1:] + [nos[0] + n]):
                    anel += arco([ps[k % n] for k in range(a, b + 1)])[:-1]
                saida[i].append(anel if len(anel) >= 3 else ps)
        return saida


def contornos(malha, lista):
    """(divisas dos municípios da lista, divisas dos estados), sem as ilhas afastadas da costa."""
    from recortes.mapas import NORONHA, _continente
    return (Divisas({i: (a if i == NORONHA else _continente(a)) for i, a in malha["med"].items() if i in lista}),
            Divisas({uf: _continente(a) for uf, a in malha["uf"].items()}))


def vistas(municipios, estados, paises=()):
    """A janela de cada município e de cada estado, o contorno e quem faz divisa, com o ponto para o número ou a sigla.

    `paises`: [[nome, polígono]] de coleta/carta.py. Devolve {ibge: {"v", "d", "div": [[ibge, x, y]], "pais": [[nome, x, y]]}} e
    {uf: {"v", "d", "div": [[uf, x, y]], "pais": ...}}; "pais" só existe onde a janela pega outro país."""
    fora = []
    for nome, p in paises:
        ps = _pontos(p[0])
        fora.append((nome, ps, (min(x for x, _ in ps), min(y for _, y in ps), max(x for x, _ in ps), max(y for _, y in ps))))
    saida = []
    for divisas, moldura in ((municipios, {}), (estados, {"larg": 0.62, "alt": 0.8, "kmin": 0.5})):
        por = {}
        for i, ls in divisas.nivel(Z_MAX).items():
            v = janela(ls, **moldura)
            aqui, solto = divisas.nivel(v["z"]), divisas.nivel(max(v["z"] - 3, 4))      # para achar o meio do vizinho basta o contorno mais solto
            pedacos = [(j, tracado(solto[j], v)[1]) for j in (sorted(divisas.vizinhos.get(i, ())) if divisas is municipios else [o for o in sorted(aqui) if o != i])]
            por[i] = {"v": v, "d": tracado(aqui[i], v)[0], "div": [[j, *meio(m[1])] for j, m in pedacos if m]}
            e = 512 * 2 ** v["z"]
            x0, y0, x1, y1 = 2 * v["x"] / e, 2 * v["y"] / e, 2 * (v["x"] + LARG / v["k"]) / e, 2 * (v["y"] + ALT / v["k"]) / e
            maior = {}
            for nome, ps, c in fora:
                if c[0] < x1 and c[2] > x0 and c[1] < y1 and c[3] > y0 and (m := tracado([ps], v)[1]) and m[0] > maior.get(nome, (PAIS_MIN,))[0]:
                    maior[nome] = m
            if maior:
                por[i]["pais"] = [[nome, *meio(m[1])] for nome, m in sorted(maior.items())]
        saida.append(por)
    return saida


# ---------------------------------------------------------------------- quadros
def ler(base):
    """A base cartográfica de coleta/carta.py; sem ela, o mapa sai só com as divisas."""
    p = os.path.join(base, "carta", "carta.json.gz")
    if not os.path.exists(p):
        return {"sede": {}, "rod": [], "agua": [], "urb": [], "pais": []}
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return json.load(f)


def _km(l):
    """Comprimento de um traço [x, y, x, y...] em décimos de milésimo de grau."""
    return sum(math.hypot((x2 - x1) * math.cos(math.radians(y1 / 1e4)), y2 - y1) for x1, y1, x2, y2 in zip(l[0::2], l[1::2], l[2::2], l[3::2])) * 111.2 / 1e4


def _pontos(a):
    """[x, y, x, y...] em décimos de milésimo de grau → [(x, y)] no mundo."""
    return [_mundo(x, y) for x, y in zip(a[0::2], a[1::2])]


class _Camada:
    """Feições no mundo de 0 a 1, achadas pela célula em que caem. `itens`: [(o que é, [anéis ou traços])]."""
    N = 720

    def __init__(self, itens):
        self.itens, self.celula = [], {}
        for quem, aneis in itens:
            xs, ys = [p[0] for p in aneis[0]], [p[1] for p in aneis[0]]
            cx = (min(xs), min(ys), max(xs), max(ys))
            k = len(self.itens)
            self.itens.append((quem, aneis, cx))
            for i in range(int(cx[0] * self.N), int(cx[2] * self.N) + 1):
                for j in range(int(cx[1] * self.N), int(cx[3] * self.N) + 1):
                    self.celula.setdefault((i, j), []).append(k)

    def em(self, x0, y0, x1, y1):
        achados = {k for i in range(int(x0 * self.N), int(x1 * self.N) + 1) for j in range(int(y0 * self.N), int(y1 * self.N) + 1) for k in self.celula.get((i, j), ())}
        for k in sorted(achados):
            quem, aneis, c = self.itens[k]
            if c[0] <= x1 and c[2] >= x0 and c[1] <= y1 and c[3] >= y0:
                yield quem, aneis


class Quadros:
    """Desenha os quadros: as divisas (de `contornos`) e as camadas da base cartográfica (`carta`)."""

    def __init__(self, carta, municipios, estados, lista):
        self.lista, self.municipios, self.estados, self.nivel = lista, municipios, estados, {}
        rod = [(sigla, classe, _pontos(l)) for classe, sigla, l in carta["rod"]]
        km, maior = {}, {}
        for classe, sigla, l in carta["rod"]:
            d = _km(l)
            km[sigla], maior[sigla] = km.get(sigla, 0) + d, max(maior.get(sigla, 0), d)
        comprida = lambda s: s and km[s] >= KM_TRONCO and maior[s] >= KM_TRACO
        # o que vai escrito na placa. Trecho com duas siglas ("BR-451/MG-451") é estrada estadual no caminho de uma federal que não saiu do
        # papel: só leva o nome da BR se ela existe de verdade em outro lugar, como a BR-101 ("BR-101/PE-101")
        def rotulo(s):
            br, *outras = s.split("/")
            if s.startswith("BR-"):
                return br if all(o.startswith("BR-") for o in outras) or km.get(br, 0) >= KM_TRONCO else None
            return s if len(s) == 6 and s[2] == "-" and (km[s] < KM_TRONCO or maior[s] >= KM_TRACO) else None
        self.placa = {s: rotulo(s) for s in km}
        # traço comprido vai em pedaços, para o quadro não percorrer a rodovia inteira
        pedacos = lambda l: [l[k:k + 41] for k in range(0, len(l) - 1, 40)]
        self.f = _Camada([(sigla, [p]) for sigla, classe, l in rod if classe == 1 for p in pedacos(l)])
        self.e = _Camada([(sigla, [p]) for sigla, classe, l in rod if classe == 2 for p in pedacos(l)])
        self.tronco = _Camada([(sigla, [p]) for sigla, classe, l in rod if classe == 1 or comprida(sigla) for p in pedacos(l)])
        self.poligono = {k: _Camada([(None, [_pontos(a) for a in p]) for p in ps]) for k, ps in (("a", carta["agua"]), ("u", carta["urb"]), ("p", [x[1] for x in carta["pais"]]))}
        pop = lambda i: lista[i].get("pop") or 0
        self.sedes = sorted(((i, *_mundo(*p)) for i, p in carta["sede"].items() if i in lista), key=lambda x: (-pop(x[0]), x[0]))

    def _divisas(self, z, divisas):
        chave = (z, divisas is self.estados)
        if chave not in self.nivel:
            self.nivel[chave] = _Camada([(i, parte) for i, ls in divisas.nivel(z).items() for parte in _soltos(ls)])
        return self.nivel[chave]

    def quadro(self, z, cx, cy, cidades, estados):
        e = 1024 * 2 ** (z - 1)                      # unidades do desenho no mundo inteiro
        ox, oy = 1024 * cx, 1024 * cy
        moldura = ((ox - MARGEM) / e, (oy - MARGEM) / e, (ox + 1024 + MARGEM) / e, (oy + 1024 + MARGEM) / e)
        aqui = lambda ps: [(x * e - ox, y * e - oy) for x, y in ps]
        q = {}

        def areas(camada, minimo, tol):
            por = {}
            for quem, aneis in camada.em(*moldura):
                d = ""
                for k, a in enumerate(aneis):
                    ps = _no_quadro(aqui(a), 1024, 1024)
                    if len(ps) < 3 or area(ps) < minimo:
                        if k == 0:
                            break
                        continue
                    d += _d(simplifica(ps, tol) if tol else ps, True)
                if d:
                    por[quem] = por.get(quem, "") + d
            return por
        if cidades:
            q["m"] = [[i, d] for i, d in areas(self._divisas(z, self.municipios), 0, 0).items()]
        if estados:
            q["s"] = [[i, d] for i, d in areas(self._divisas(z, self.estados), 0, 0).items()]
        for k, camada in self.poligono.items():
            d = areas(camada, AREA_MIN[k], TOL).get(None)
            if d:
                q[k] = d
        for k, camada in (("e", self.e if z >= Z_ESTADUAIS else None), ("f", self.f if z >= Z_ESTADUAIS else self.tronco)):
            d, placas = self._tracos(camada, moldura, aqui, *PLACAS[z < Z_ESTADUAIS]) if camada else ("", [])
            if d:
                q[k] = d
            if placas:
                q["b"] = q.get("b", []) + placas
        sedes, por = [], {}
        for i, x, y in self.sedes:
            x, y = x * e - ox, y * e - oy
            if 0 <= x < 1024 and 0 <= y < 1024:
                if z <= Z_SEDES:
                    do_estado = por.setdefault(i[:2], [])
                    if len(do_estado) >= N_SEDES or any(math.hypot(x - a, y - b) < VAO_SEDES for a, b in do_estado):
                        continue
                    do_estado.append((x, y))
                sedes.append([i, self.lista[i]["nome"], round(x), round(y), self.lista[i].get("pop") or 0])
        if sedes:
            q["c"] = sedes
        return q

    def _tracos(self, camada, moldura, aqui, quantas, vao):
        """As rodovias do quadro e as placas: [o que vai escrito, quanto a rodovia anda no quadro, x, y, x, y...], com os lugares em que cabe."""
        d, por = "", {}
        for sigla, (l,) in camada.em(*moldura):
            ps, r = aqui(l), []
            for a, b in zip(ps, ps[1:]):
                dentro = max(a[0], b[0]) >= -MARGEM and min(a[0], b[0]) <= 1024 + MARGEM and max(a[1], b[1]) >= -MARGEM and min(a[1], b[1]) <= 1024 + MARGEM
                if dentro and r and r[-1][-1] == a:
                    r[-1].append(b)
                elif dentro:
                    r.append([a, b])
            for t in r:
                t = simplifica(t, TOL)
                d += _d(t, False)
                if self.placa.get(sigla):
                    por.setdefault(self.placa[sigla], []).append(t)
        placas = []
        for sigla, ls in sorted(por.items()):
            pontos = [p for l in ls for p in l + [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(l, l[1:])] if 20 < p[0] < 1004 and 20 < p[1] < 1004]
            anda = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for l in ls for a, b in zip(l, l[1:]))
            if not pontos or anda < 60:
                continue
            # lugares espalhados: o do meio do quadro e, um a um, o mais longe dos já escolhidos
            vai = [min(pontos, key=lambda p: (p[0] - 512) ** 2 + (p[1] - 512) ** 2)]
            while len(vai) < quantas:
                p = max(pontos, key=lambda p: min((p[0] - a) ** 2 + (p[1] - b) ** 2 for a, b in vai))
                if min((p[0] - a) ** 2 + (p[1] - b) ** 2 for a, b in vai) < vao ** 2:
                    break
                vai.append(p)
            placas.append([sigla, round(anda), *(round(v) for p in vai for v in p)])
        return d, placas


def _vao(a):
    xs, ys = [p[0] for p in a], [p[1] for p in a]
    return (max(xs) - min(xs)) * (max(ys) - min(ys))


def _soltos(ls):
    """Separa as partes que não se tocam (ilhas) dos furos, para cada parte ter a sua caixa: anel cuja caixa cabe na de outro vai junto dele."""
    caixa = lambda a: (min(p[0] for p in a), min(p[1] for p in a), max(p[0] for p in a), max(p[1] for p in a))
    partes = []
    for a in sorted(ls, key=lambda a: -_vao(a)):
        c = caixa(a)
        dono = next((p for p in partes if p[0][0] <= c[0] and p[0][1] <= c[1] and p[0][2] >= c[2] and p[0][3] >= c[3]), None)
        if dono:
            dono[1].append(a)
        else:
            partes.append((c, [a]))
    return [p[1] for p in partes]


def gerar(carta, municipios, estados, lista, janelas, saida, gravar, log=print):
    """Os quadros que as janelas usam. `janelas`: o que `vistas` devolveu. Devolve quantos."""
    de_cidade, de_estado = (set().union(*(quadros(x["v"]) for x in por.values())) for por in janelas)
    Q = Quadros(carta, municipios, estados, lista)
    todos = sorted(de_cidade | de_estado)
    for q in todos:
        gravar(saida, "carta/{}/{}-{}.json".format(*q), Q.quadro(*q, q in de_cidade, q in de_estado))
    log(f"  mapa das fichas: {len(todos)} quadros")
    return len(todos)
