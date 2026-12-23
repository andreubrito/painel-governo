"""Candidaturas e cargos de cada parlamentar, para o histórico embaixo da foto (dados/base/carreiras).

Sai em `trajetoria` de parlamentar/<pid>.json:
  c   candidaturas, da mais antiga à mais nova: [ano, cargo, lugar, uf, partido, resultado, votos, suplementar]
      resultado: e (eleito), s (suplente), n (não eleito)
  k   cargos fora do Congresso, do mais novo ao mais antigo: [título, lugar, uf, ano de início, ano de fim]
Candidatura sem resultado na fonte (renúncia, registro negado, substituição) não entra: a pessoa não chegou à urna.
"""
import json
import os
import re

import duckdb

from tratamento.emendas import UF_NOME, sem_acento

from .emendas import nome_proprio

CARGOS = {"PRESIDENTE": "Presidente", "VICE PRESIDENTE": "Vice-presidente", "GOVERNADOR": "Governador", "VICE GOVERNADOR": "Vice-governador", "SENADOR": "Senador",
          "SUPLENTE": "Suplente de senador", "SUPLENTE SENADOR": "Suplente de senador", "DEPUTADO FEDERAL": "Deputado federal", "DEPUTADO ESTADUAL": "Deputado estadual",
          "DEPUTADO DISTRITAL": "Deputado distrital", "PREFEITO": "Prefeito", "VICE PREFEITO": "Vice-prefeito", "VEREADOR": "Vereador"}
ELEITO = ("ELEITO", "ELEITO POR QP", "ELEITO POR MÉDIA", "MÉDIA")
# das ocupações que o deputado informou à Câmara, só entra cargo de comando no Executivo
TITULO = re.compile(r"^(ministr[oa]\b|secretári[oa]( |$))", re.I)
PUBLICO = re.compile(r"secretaria|governo|prefeitura|estado|munic|minist|presid|casa civil|cidade", re.I)
FORA = re.compile(r"particular|parlamentar|escolar|sindicat|partido|diretório|conselho|federação|associação|igreja|gabinete|bilíngue|junta", re.I)


def _cargos(reg):
    saida = []
    for titulo, entidade, uf, ini, fim in (reg or {}).get("ocupacoes") or []:
        tudo = f"{titulo} {entidade or ''}"
        if not TITULO.match(titulo or "") or FORA.search(tudo) or not ini:
            continue
        # "Secretária", sozinho, só vale com o órgão público ao lado
        if not PUBLICO.search(entidade or "") and not re.search(r"municipal|estad|ministr|nacional", titulo, re.I):
            continue
        saida.append([titulo, entidade, uf, ini, fim])
    return sorted(saida, key=lambda x: (-(x[4] or x[3]), -x[3]))[:6]


def trajetorias(base, acentos=None):
    arq = os.path.join(base, "carreiras", "candidaturas.parquet")
    if not os.path.exists(arq):
        return {}
    with open(os.path.join(base, "carreiras", "cargos.json"), encoding="utf-8") as f:
        cargos = json.load(f)
    saida = {}
    for pid, ano, cargo, lugar, uf, partido, sit, votos, sup in duckdb.connect().execute(
            f"select pid, ano, cargo, lugar, uf, partido, situacao, votos, suplementar from read_parquet('{arq}') order by pid, ano, suplementar, turno").fetchall():
        cargo = CARGOS.get((cargo or "").strip(), nome_proprio(cargo))
        res = "e" if sit in ELEITO else "s" if sit == "SUPLENTE" else "n" if sit == "NÃO ELEITO" else None
        if res is None:
            continue
        lugar = UF_NOME.get(sem_acento(lugar or "").upper()) and None or (nome_proprio(lugar) if cargo in ("Prefeito", "Vice-prefeito", "Vereador") else None)
        # a votação é da chapa: vice e suplente não têm voto próprio
        saida.setdefault(pid, {"c": [], "k": []})["c"].append([ano, cargo, lugar, uf, partido, res, votos if votos and not cargo.startswith(("Vice", "Suplente")) else None, bool(sup)])
    for pid, reg in cargos.items():
        k = _cargos(reg)
        if k:
            saida.setdefault(pid, {"c": [], "k": []})["k"] = k
    return saida
