"""Coletor da base do mapa das fichas: rodovias, águas, áreas urbanas e sedes dos municípios.

Serviço (documentação lida e serviço testado em 24/12/2026): GeoServer do IBGE, WFS 2.0.0, saída em GeoJSON, sem chave
  geoservicos.ibge.gov.br/geoserver/ows?service=WFS&request=GetFeature&typeNames=CCAR:<camada>&propertyName=...&CQL_FILTER=...
Camadas da Base Cartográfica Contínua do Brasil na escala 1:250.000, versão 2025 (BC250), e, para os países vizinhos, a de 1:1.000.000 (BCIM):
  rod_trecho_rodoviario_l            rodovias federais e estaduais pavimentadas (sigla e jurisdição)
  hid_massa_dagua_a                  rios largos, lagos, represas e mar perto da costa; os rios de um traço só ficam fora
  lml_area_densamente_edificada_a    manchas urbanas
  lml_cidade_p                       sede de cada município
  BCIM_Pais_A                        contorno dos países vizinhos, para a fronteira não parecer costa

Grava carta.json.gz: `sede` {ibge: [x, y]}, `rod` [[1 federal ou 2 estadual, sigla, [x, y, x, y...]]], `agua` e `urb`, listas de polígonos (o
primeiro anel é o de fora, os outros são furos), e `pais` [[nome, polígono]]. As coordenadas vão em décimos de milésimo de grau, como as de
coleta/mapas.py, já sem os pontos que não mudam o desenho (`TOLERANCIA`). Quem corta e desenha é recortes/regiao.py.

O atributo de pista dupla (canteirodivisorio) não serve para escolher as rodovias principais: no Rio Grande do Sul, em Santa Catarina e no Rio de
Janeiro, quase toda rodovia estadual vem marcada (conferido em 24/12/2026). O mapa do estado escolhe pelo comprimento.

O IBGE troca essa base uma vez por ano: o dado anterior vale por 60 dias (`DIAS_VALIDADE`).
"""
import gzip
import json
import os
import urllib.parse

from .arquivos import copiar_anterior, dias_desde, resumo_anterior
from .http import FalhaDeColeta, json_do_ibge

WFS = "https://geoservicos.ibge.gov.br/geoserver/ows?service=WFS&version=2.0.0&request=GetFeature&outputFormat=application%2Fjson"
DIAS_VALIDADE = 60
FORMATO = 1   # some 1 ao mudar o que a coleta guarda: o dado anterior deixa de valer, mesmo dentro do prazo
TOLERANCIA = 5          # décimos de milésimo de grau, uns 55 metros: meio ponto da tela na maior aproximação do mapa
AREA_MIN = 40           # no quadrado da mesma unidade, uns 0,5 hectare vezes cem: menor que isso não aparece
PAISES = {"Bolivia": "Bolívia", "Colombia": "Colômbia", "Ecuador": "Equador", "Guyana": "Guiana", "Guyane": "Guiana Francesa", "Paraguay": "Paraguai", "Perú": "Peru",
          "Uruguay": "Uruguai"}       # o serviço dá o nome na língua de cada país
# camada: (nome no serviço, atributos, filtro, mínimo de feições que se espera)
CAMADAS = {
    "rod": ("BC250_2025_rod_trecho_rodoviario_l", "geom,sigla,jurisdicao", "revestimento='Pavimentado' AND jurisdicao IN ('Federal','Estadual/Distrital')", 30000),
    "urb": ("BC250_2025_lml_area_densamente_edificada_a", "geom", "", 7000),
    "sede": ("BC250_2025_lml_cidade_p", "geom,geocodigo", "", 5500),
    "agua": ("BC250_2025_hid_massa_dagua_a", "geom", "area(geom)>0.00004", 5000),
    "pais": ("BCIM_Pais_A", "geom,nome", "nome<>'Brasil'", 5),
}


def _camada(nome):
    camada, campos, filtro, minimo = CAMADAS[nome]
    url = f"{WFS}&typeNames=CCAR:{camada}&propertyName={campos}" + (f"&CQL_FILTER={urllib.parse.quote(filtro)}" if filtro else "")
    fs = json_do_ibge(url, tentativas=4, espera=5.0, tempo=300)["features"]
    if len(fs) < minimo:
        raise FalhaDeColeta(f"base cartográfica do IBGE, {camada}: só {len(fs)} feições")
    return fs


def simplifica(ps, tol):
    """Douglas-Peucker: da lista de pontos, tira os que ficam a menos de `tol` da reta entre os que sobram."""
    n = len(ps)
    if n < 3:
        return ps
    fica = bytearray(n)
    fica[0] = fica[-1] = 1
    pilha, t2 = [(0, n - 1)], tol * tol
    while pilha:
        a, b = pilha.pop()
        ax, ay = ps[a]
        dx, dy = ps[b][0] - ax, ps[b][1] - ay
        c, k = dx * dx + dy * dy, 0
        if c:
            maior = tol * c ** .5
            for i in range(a + 1, b):
                x, y = ps[i]
                e = abs((x - ax) * dy - (y - ay) * dx)
                if e > maior:
                    maior, k = e, i
        else:
            maior = t2
            for i in range(a + 1, b):
                x, y = ps[i]
                e = (x - ax) ** 2 + (y - ay) ** 2
                if e > maior:
                    maior, k = e, i
        if k:
            fica[k] = 1
            if k - a > 1:
                pilha.append((a, k))
            if b - k > 1:
                pilha.append((k, b))
    return [p for p, f in zip(ps, fica) if f]


def area(ps):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ps, ps[1:] + ps[:1]))) / 2


def _inteiros(coords):
    """[[lon, lat], ...] em graus → pontos inteiros, sem repetição seguida."""
    ps = []
    for lon, lat in coords:
        p = (round(lon * 1e4), round(lat * 1e4))
        if not ps or ps[-1] != p:
            ps.append(p)
    return ps


def _plano(ps):
    return [v for p in ps for v in p]


def poligonos(feicoes, tol=TOLERANCIA, minimo=AREA_MIN):
    saida = []
    for f in feicoes:
        g = f["geometry"]
        for p in [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]:
            fora = simplifica(_inteiros(p[0]), tol)
            if len(fora) < 4 or area(fora) < minimo:
                continue
            furos = [a for a in (simplifica(_inteiros(x), tol) for x in p[1:]) if len(a) >= 4 and area(a) >= minimo]
            saida.append([_plano(a) for a in [fora, *furos]])
    return saida


def rodovias(feicoes):
    """Junta os trechos da mesma rodovia que se tocam: os 38 mil trechos viram uns 10 mil traços."""
    grupos = {}
    for f in feicoes:
        p, g = f["properties"], f["geometry"]
        chave = (1 if p["jurisdicao"] == "Federal" else 2, (p["sigla"] or "").strip())
        for linha in [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]:
            ps = _inteiros(linha)
            if len(ps) > 1:
                grupos.setdefault(chave, []).append(ps)
    saida = []
    for (classe, sigla), ls in sorted(grupos.items()):
        pontas, livre = {}, [True] * len(ls)
        for i, l in enumerate(ls):
            pontas.setdefault(l[0], []).append(i)
            pontas.setdefault(l[-1], []).append(i)
        for i in range(len(ls)):
            if not livre[i]:
                continue
            livre[i], atual = False, list(ls[i])
            for _ in (0, 1):                # cresce por uma ponta, vira e cresce pela outra
                while (j := next((j for j in pontas[atual[-1]] if livre[j]), None)) is not None:
                    livre[j] = False
                    atual += (ls[j] if ls[j][0] == atual[-1] else ls[j][::-1])[1:]
                atual.reverse()
            saida.append([classe, sigla, _plano(simplifica(atual, TOLERANCIA))])
    return saida


def montar(ler):
    """As cinco camadas prontas. `ler(nome)` devolve as feições em GeoJSON."""
    carta = {"sede": {str(f["properties"]["geocodigo"]): [round(v * 1e4) for v in f["geometry"]["coordinates"]] for f in ler("sede")}, "rod": rodovias(ler("rod"))}
    for k in ("agua", "urb"):
        carta[k] = poligonos(ler(k))
    carta["pais"] = [[PAISES.get(f["properties"]["nome"], f["properties"]["nome"]), p] for f in ler("pais") for p in poligonos([f], 40, 2000)]
    return carta


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    ant = resumo_anterior(base_anterior)
    if ant.get("sedes") and ant.get("formato", 1) == FORMATO and dias_desde(ant.get("consultado_em"), hoje) < DIAS_VALIDADE and copiar_anterior(base_anterior, destino, ["carta.json.gz"]):
        log(f"  carta: base cartográfica do IBGE lida em {ant['consultado_em']}; o dado vale por {DIAS_VALIDADE} dias")
        return ant | {"sem_mudanca": True}
    carta = montar(_camada)
    with gzip.open(os.path.join(destino, "carta.json.gz"), "wt", encoding="utf-8") as f:
        json.dump(carta, f, separators=(",", ":"))
    resumo = {"sedes": len(carta["sede"]), "rodovias": len(carta["rod"]), "aguas": len(carta["agua"]), "areas_urbanas": len(carta["urb"]), "paises": len(carta["pais"]),
              "pontos": sum(len(x[2]) // 2 for x in carta["rod"]) + sum(len(a) // 2 for p in carta["agua"] + carta["urb"] + [x[1] for x in carta["pais"]] for a in p),
              "consultado_em": hoje.isoformat() if hoje else None, "formato": FORMATO, "avisos": []}
    log(f"  carta: {resumo['sedes']} sedes, {resumo['rodovias']} traços de rodovia, {resumo['aguas']} águas e {resumo['areas_urbanas']} áreas urbanas, {resumo['pontos']} pontos")
    return resumo
