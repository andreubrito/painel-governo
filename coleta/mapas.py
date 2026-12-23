"""Coletor do contorno dos municípios e dos estados: malhas territoriais do IBGE.

Serviço (testado em 22 e 23/12/2026), uma chamada por estado e qualidade, mais uma do país:
  servicodados.ibge.gov.br/api/v3/malhas/estados/<código>?intrarregiao=municipio&qualidade=minima|intermediaria
  servicodados.ibge.gov.br/api/v3/malhas/paises/BR?intrarregiao=UF&qualidade=intermediaria
  com formato=application/vnd.geo+json

Grava malha.json.gz com três partes: `min` e `med` (código do município → anéis) e `uf` (sigla → anéis). Cada anel é uma lista
de coordenadas em décimos de milésimo de grau (cerca de 11 metros), [lon, lat, lon, lat...]. O desenho dos mapas, com a
projeção e as cores, fica em recortes/mapas.py.

São 55 chamadas, uma de cada vez: com quatro ao mesmo tempo, a proteção do IBGE devolveu 403 (23/12/2026). Se o 403 vier assim
mesmo, o coletor espera e tenta de novo duas vezes; depois disso a fonte falha e vale o dado anterior.

A divisão territorial muda uma vez por ano: o dado anterior vale por 60 dias (`DIAS_VALIDADE`).
"""
import gzip
import json
import os
import time

from .arquivos import copiar_anterior, dias_desde, resumo_anterior
from .http import FalhaDeColeta, json_de

API = "https://servicodados.ibge.gov.br/api/v3/malhas"
GEO = "formato=application/vnd.geo%2Bjson"
DIAS_VALIDADE = 60
CODIGOS = {"RO": 11, "AC": 12, "AM": 13, "RR": 14, "PA": 15, "AP": 16, "TO": 17, "MA": 21, "PI": 22, "CE": 23, "RN": 24, "PB": 25, "PE": 26, "AL": 27,
           "SE": 28, "BA": 29, "MG": 31, "ES": 32, "RJ": 33, "SP": 35, "PR": 41, "SC": 42, "RS": 43, "MS": 50, "MT": 51, "GO": 52, "DF": 53}
NOME_QUALIDADE = {"min": "minima", "med": "intermediaria"}


def _pedir(url):
    for espera in (30, 60, None):
        try:
            return json_de(url)
        except FalhaDeColeta as e:
            if "HTTP 403" not in str(e) or espera is None:
                raise
            time.sleep(espera)


def _aneis(geometria):
    """GeoJSON Polygon ou MultiPolygon → lista de anéis em inteiros. O anel de dentro (buraco) entra também: o SVG usa evenodd."""
    partes = geometria["coordinates"] if geometria["type"] == "MultiPolygon" else [geometria["coordinates"]]
    saida = []
    for p in partes:
        for anel in p:
            ls = []
            for lon, lat in anel:
                x, y = round(lon * 1e4), round(lat * 1e4)
                if ls[-2:] != [x, y]:
                    ls += [x, y]
            if len(ls) >= 6:
                saida.append(ls)
    return saida


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    ant = resumo_anterior(base_anterior)
    if ant.get("municipios") and dias_desde(ant.get("consultado_em"), hoje) < DIAS_VALIDADE and copiar_anterior(base_anterior, destino, ["malha.json.gz"]):
        log(f"  mapas: malha do IBGE lida em {ant['consultado_em']}; o dado vale por {DIAS_VALIDADE} dias")
        return ant | {"sem_mudanca": True}
    malha = {"min": {}, "med": {}, "uf": {}}

    for uf in CODIGOS:
        for q, qualidade in NOME_QUALIDADE.items():
            for x in _pedir(f"{API}/estados/{CODIGOS[uf]}?{GEO}&intrarregiao=municipio&qualidade={qualidade}")["features"]:
                aneis = _aneis(x["geometry"])
                if not aneis:
                    raise FalhaDeColeta(f"malha do município {x['properties']['codarea']} veio sem contorno")
                malha[q][str(x["properties"]["codarea"])] = aneis
    sigla = {str(c): uf for uf, c in CODIGOS.items()}
    for x in _pedir(f"{API}/paises/BR?{GEO}&intrarregiao=UF&qualidade=intermediaria")["features"]:
        malha["uf"][sigla[str(x["properties"]["codarea"])]] = _aneis(x["geometry"])
    with gzip.open(os.path.join(destino, "malha.json.gz"), "wt", encoding="utf-8") as f:
        json.dump(malha, f, separators=(",", ":"))
    resumo = {"municipios": len(malha["med"]), "municipios_min": len(malha["min"]), "ufs": len(malha["uf"]),
              "pontos": sum(len(a) // 2 for ls in malha["med"].values() for a in ls), "consultado_em": hoje.isoformat() if hoje else None, "avisos": []}
    log(f"  mapas: contorno de {resumo['municipios']} municípios e {resumo['ufs']} estados, {resumo['pontos']} pontos")
    return resumo
