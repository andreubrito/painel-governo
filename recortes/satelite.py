"""Mapa de satélite simples da ficha do município e do estado: o lugar na região, com o contorno por cima.

Imagem: EOX, "Sentinel-2 cloudless 2016" (contém dados Copernicus Sentinel modificados de 2016 e 2017), licença CC BY 4.0, com o
crédito embaixo de cada mapa. Os anos seguintes são de uso não comercial e não entram.
  tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/<z>/<linha>/<coluna>.jpg      (testado em 22 e 23/12/2026)

O painel guarda só os quadros que alguma ficha usa, em 512 × 512 pixels (quatro do serviço), uma vez: a imagem não muda. O que passar
do prazo da rodada fica para a próxima, e a ficha abre com o contorno sem a imagem.

Grava em recortes/:
  sat/<z>/<coluna>-<linha>.avif      os quadros
e devolve a vista de cada lugar: {"z", "k", "x", "y"} (a janela de 392 × 240 pontos sobre o mosaico), "d" (contorno) e "viz"
(municípios que aparecem na janela). As coordenadas do desenho vão em meio ponto, de 0 a 784 por 0 a 480.
"""
import io
import math
import os
import shutil
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from coleta.http import _contexto

SERVICO = "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg"
AGENTE = "painel-dados/1.0"
LARG, ALT = 392, 240          # a janela, em pontos da tela
CENTRO = 0.41                 # o lugar fica um pouco à esquerda: o canto direito de baixo é do encarte
Z_MAX = 10
LADO = 512
QUALIDADE = 25
TRABALHADORES = 8
PRAZO_SEGUNDOS = int(os.environ.get("PAINEL_SATELITE_SEGUNDOS", "600"))


def _px(x, y, z):
    """Décimos de milésimo de grau → pixel do mosaico no nível z (Web Mercator)."""
    n = 256 * 2 ** z
    return (x / 1e4 + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(y / 1e4))) / math.pi) / 2 * n


def _caixa(aneis, z):
    ps = [_px(a[i], a[i + 1], z) for a in aneis for i in range(0, len(a), 2)]
    xs, ys = [p[0] for p in ps], [p[1] for p in ps]
    return min(xs), min(ys), max(xs), max(ys)


def janela(aneis, larg=0.46, alt=0.72, kmax=1.0, kmin=0.55):
    """Nível do mosaico, escala (pontos da tela por pixel do mosaico) e canto da janela que enquadra o lugar."""
    x0, y0, x1, y1 = _caixa(aneis, Z_MAX)
    z, k = Z_MAX, min(kmax, larg * LARG / max(x1 - x0, 1e-6), alt * ALT / max(y1 - y0, 1e-6))
    while k < kmin and z > 4:
        z, k = z - 1, k * 2
    f = 2 ** (z - Z_MAX)
    return {"z": z, "k": round(k, 3), "x": round((x0 + x1) / 2 * f - LARG * CENTRO / k, 1), "y": round((y0 + y1) / 2 * f - ALT / 2 / k, 1)}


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


def tracado(aneis, v, folga=12, passo=2):
    """Atributo `d` do contorno na janela `v`, em meio ponto, com passos relativos. Devolve (d, maior pedaço)."""
    d, maior = "", None
    for a in aneis:
        ps = []
        for i in range(0, len(a), 2):
            x, y = _px(a[i], a[i + 1], v["z"])
            ps.append((2 * (x - v["x"]) * v["k"], 2 * (y - v["y"]) * v["k"]))
        for eixo, lim, m in ((0, -folga, True), (0, 2 * LARG + folga, False), (1, -folga, True), (1, 2 * ALT + folga, False)):
            ps = _recorta(ps, eixo, lim, m)
            if not ps:
                break
        r = []
        for x, y in ps:
            p = (round(x), round(y))
            if not r or abs(p[0] - r[-1][0]) + abs(p[1] - r[-1][1]) >= passo:
                r.append(p)
        if len(r) < 3:
            continue
        x, y = r[0]
        d += f"M{x} {y}l" + "".join(_n(b[0] - c[0], i == 0) + _n(b[1] - c[1]) for i, (c, b) in enumerate(zip(r, r[1:]))) + "z"
        ar = abs(sum(r[i - 1][0] * p[1] - p[0] * r[i - 1][1] for i, p in enumerate(r))) / 2
        if maior is None or ar > maior[0]:
            maior = (ar, r)
    return d, maior


def _n(v, primeiro=False):
    return str(v) if v < 0 or primeiro else " " + str(v)


def meio(r):
    """Ponto para o rótulo: o centro da caixa do pedaço que aparece."""
    dentro = [(min(max(x, 0), 2 * LARG), min(max(y, 0), 2 * ALT)) for x, y in r]
    return round((min(p[0] for p in dentro) + max(p[0] for p in dentro)) / 2), round((min(p[1] for p in dentro) + max(p[1] for p in dentro)) / 2)


def quadros(v):
    """Os quadros de 512 que a janela usa: (z, coluna, linha)."""
    x1, y1 = v["x"] + LARG / v["k"], v["y"] + ALT / v["k"]
    n = 2 ** (v["z"] - 1)
    return {(v["z"], x, y) for x in range(int(v["x"] // LADO), int(x1 // LADO) + 1) for y in range(int(v["y"] // LADO), int(y1 // LADO) + 1) if 0 <= x < n and 0 <= y < n}


def _baixar(z, x, y):
    ultimo = None
    for n in range(3):
        try:
            req = urllib.request.Request(SERVICO.format(z=z, x=x, y=y), headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(req, timeout=40, context=_contexto()) as r:
                return r.read()
        except Exception as e:
            ultimo = e
            time.sleep(2 * (n + 1))
    raise ultimo


def garantir(base, saida, precisa, log=print):
    """Baixa os quadros que faltam até o prazo e copia para o site os que existem. Devolve o conjunto dos disponíveis."""
    from PIL import Image
    pasta = os.path.join(base, "_satelite")
    arq = lambda q: os.path.join(pasta, str(q[0]), f"{q[1]}-{q[2]}.avif")
    faltam = sorted(q for q in precisa if not os.path.exists(arq(q)))
    fim, novos, falhas = time.time() + PRAZO_SEGUNDOS, 0, []

    def um(q):
        if time.time() > fim:
            return q, "prazo"
        z, x, y = q
        try:
            im = Image.new("RGB", (LADO, LADO))
            for dx in (0, 1):
                for dy in (0, 1):
                    im.paste(Image.open(io.BytesIO(_baixar(z, 2 * x + dx, 2 * y + dy))).convert("RGB"), (256 * dx, 256 * dy))
            os.makedirs(os.path.dirname(arq(q)), exist_ok=True)
            im.save(arq(q) + ".tmp", "AVIF", quality=QUALIDADE, speed=4)
            os.replace(arq(q) + ".tmp", arq(q))
            return q, None
        except Exception as e:
            return q, f"{type(e).__name__}: {str(e)[:100]}"
    if faltam and PRAZO_SEGUNDOS > 0:
        with ThreadPoolExecutor(TRABALHADORES) as ex:
            for q, erro in ex.map(um, faltam):
                if erro is None:
                    novos += 1
                elif erro != "prazo":
                    falhas.append((q, erro))
    tem = {q for q in precisa if os.path.exists(arq(q))}
    for q in tem:
        destino = os.path.join(saida, "sat", str(q[0]), f"{q[1]}-{q[2]}.avif")
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        shutil.copyfile(arq(q), destino)
    log(f"  satélite: {len(tem)} de {len(precisa)} quadros no painel, {novos} baixados agora" + (f", {len(falhas)} falhas (ex.: {falhas[0]})" if falhas else ""))
    return tem


def vistas(malha, lista):
    """Para cada município: a janela, o contorno, quem aparece em volta e quem faz divisa.

    `lista`: {ibge: {"nome", "uf", ...}}. Devolve {ibge: {"v", "d", "viz": [[ibge, d]], "div": [[ibge, x, y]]}} e {uf: {"v", "d", "viz"}}."""
    from recortes.mapas import NORONHA, _continente
    cont = {i: (a if i == NORONHA else _continente(a)) for i, a in malha["min"].items() if i in lista}
    med = malha["med"]
    caixas = {i: (min(min(a[0::2]) for a in ls), min(min(a[1::2]) for a in ls), max(max(a[0::2]) for a in ls), max(max(a[1::2]) for a in ls)) for i, ls in cont.items()}
    # divisa: dois municípios que têm pontos em comum na mesma malha
    donos = {}
    for i, ls in cont.items():
        for a in ls:
            for k in range(0, len(a), 2):
                donos.setdefault((a[k], a[k + 1]), set()).add(i)
    div = {}
    for s in donos.values():
        if len(s) > 1:
            for i in s:
                div.setdefault(i, set()).update(s - {i})
    # índice por célula de meio grau, para achar quem cai na janela
    celula = {}
    for i, (x0, y0, x1, y1) in caixas.items():
        for cx in range(x0 // 5000, x1 // 5000 + 1):
            for cy in range(y0 // 5000, y1 // 5000 + 1):
                celula.setdefault((cx, cy), []).append(i)
    saida = {}
    for i, ls in cont.items():
        fino = med.get(i) or ls
        fino = fino if i == NORONHA else _continente(fino)
        v = janela(fino)
        n = 256 * 2 ** v["z"]
        lon = lambda x: ((x / n) * 360 - 180) * 1e4
        lat = lambda y: math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n)))) * 1e4
        jx0, jx1, jy1, jy0 = lon(v["x"]), lon(v["x"] + LARG / v["k"]), lat(v["y"]), lat(v["y"] + ALT / v["k"])
        perto = {j for cx in range(int(jx0 // 5000), int(jx1 // 5000) + 1) for cy in range(int(jy0 // 5000), int(jy1 // 5000) + 1) for j in celula.get((cx, cy), ())}
        viz, rot = [], []
        for j in sorted(perto - {i}):
            c = caixas[j]
            if c[0] > jx1 or c[2] < jx0 or c[1] > jy1 or c[3] < jy0:
                continue
            d, m = tracado(cont[j], v, passo=4)
            if d:
                viz.append([j, d])
                if j in div.get(i, ()):
                    rot.append([j, *meio(m[1])])
        saida[i] = {"v": v, "d": tracado(fino, v)[0], "viz": viz, "div": rot}
    ufs = {}
    for uf, ls in malha["uf"].items():
        a = _continente(ls)
        v = janela(a, larg=0.62, alt=0.8, kmin=0.5)
        ufs[uf] = {"v": v, "d": tracado(a, v)[0], "viz": [d for o, x in sorted(malha["uf"].items()) if o != uf and (d := tracado(_continente(x), v, passo=3)[0])]}
    return saida, ufs
