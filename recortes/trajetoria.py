"""Candidaturas e cargos de cada parlamentar, para o histórico embaixo da foto (dados/base/carreiras).

Sai em `trajetoria` de parlamentar/<pid>.json:
  c   candidaturas, da mais antiga à mais nova: [ano, cargo, lugar, uf, partido, resultado, votos, suplementar]
      resultado: e (eleito), s (suplente), n (não eleito)
  k   cargos fora do Congresso, do mais novo ao mais antigo: [título, lugar, uf, ano de início, ano de fim]. O fim é nulo para quem segue no
      cargo e 0 quando não se sabe
Candidatura sem resultado na fonte (renúncia, registro negado, substituição) não entra: a pessoa não chegou à urna.
"""
import json
import os
import re
from collections import defaultdict
from datetime import date

import duckdb

from tratamento.emendas import sem_acento

from .emendas import nome_proprio

CARGOS = {"PRESIDENTE": "Presidente", "VICE PRESIDENTE": "Vice-presidente", "GOVERNADOR": "Governador", "VICE GOVERNADOR": "Vice-governador", "SENADOR": "Senador",
          "SUPLENTE": "Suplente de senador", "SUPLENTE SENADOR": "Suplente de senador", "DEPUTADO FEDERAL": "Deputado federal", "DEPUTADO ESTADUAL": "Deputado estadual",
          "DEPUTADO DISTRITAL": "Deputado distrital", "PREFEITO": "Prefeito", "VICE PREFEITO": "Vice-prefeito", "VEREADOR": "Vereador"}
ELEITO = ("ELEITO", "ELEITO POR QP", "ELEITO POR MÉDIA", "MÉDIA")
# das ocupações que o deputado informou à Câmara, só entra cargo de comando no Executivo
TITULO = re.compile(r"^(ministr[oa]\b|secretári[oa]( |$))", re.I)
PUBLICO = re.compile(r"secretaria|governo|prefeitura|estado|munic|minist|presid|casa civil|cidade", re.I)
FORA = re.compile(r"particular|parlamentar|escolar|sindicat|partido|diretório|conselho|federação|associação|igreja|gabinete|bilíngue|junta|departamento|assembleia|câmara", re.I)
# palavras que não dizem a área do cargo: "Secretário Municipal de Fazenda" e "Secretário Municipal, Secretaria de Fazenda" são o mesmo
GERAL = set("MINISTRO MINISTRA MINISTERIO SECRETARIO SECRETARIA MUNICIPAL ESTADUAL ESTADO PREFEITURA CIDADE DE DA DO DAS DOS E EM".split())


def _area(texto):
    return set(re.findall(r"[A-Z]+", sem_acento(texto or "").upper())) - GERAL


def _sem_repetir(cargos):
    """O mesmo cargo que o deputado informou duas vezes, com outras palavras: fica o que diz a área no título, com o órgão e o estado."""
    nota = lambda c: (bool(_area(c[0])), bool(c[1]), bool(c[2]), -len(c[1] or ""))
    saida = []
    for c in sorted(cargos, key=nota, reverse=True):
        area = _area(c[0]) or _area(c[1])
        if not any(c[3:] == o[3:] and ((_area(o[0]) or _area(o[1])) <= _area(f"{c[0]} {c[1]}") or area and area <= _area(f"{o[0]} {o[1]}")) for o in saida):
            saida.append(c)
    return saida


def _cargos(reg):
    saida = []
    for titulo, entidade, uf, ini, fim in (reg or {}).get("ocupacoes") or []:
        tudo = f"{titulo} {entidade or ''}"
        if not TITULO.match(titulo or "") or FORA.search(tudo) or not ini:
            continue
        # "Secretária", sozinho, só vale com o órgão público ao lado
        if not PUBLICO.search(entidade or "") and not re.search(r"municipal|estad|ministr|nacional", titulo, re.I):
            continue
        saida.append([titulo, entidade and entidade.replace("Sáude", "Saúde"), uf, ini, fim])
    return sorted(_sem_repetir(saida), key=lambda x: (-(x[4] or x[3]), -x[3]))[:6]


def com_saida(cargos, p):
    """Os cargos com o ano da saída, que o deputado quase nunca informa à Câmara. Quem exerce o mandato não está em cargo do Executivo
    (Constituição, art. 56): sem a data, a saída de cargo assumido nesta legislatura é o ano em que a pessoa voltou por mais de um mês, porque
    ministro reassume por uns dias só para votar. Segue no cargo só quem está de licença, e no mais novo desta legislatura. No resto, a saída
    vai como 0."""
    ex, licenca, saida = p.get("exercicio") or [], p.get("situacao") == "Licença", []
    comeco = int(ex[0][0][:4]) if ex else 0
    voltas = [int(a[:4]) for a, b in ex[1:] if not b or (date.fromisoformat(b) - date.fromisoformat(a)).days > 30]
    for titulo, entidade, uf, ini, fim in cargos:
        if not fim:
            fim = next((a for a in voltas if a >= ini), None) if ini >= comeco else None
            if not fim:
                fim, licenca = (None if licenca and ini >= comeco else 0), False
        saida.append([titulo, entidade, uf, ini, fim])
    return saida


def _cidades(base):
    """Devolve a função que troca o nome da cidade como o TSE escreve pelo nome do IBGE. Os arquivos antigos do TSE trazem
    "MACEIO", "JI PARANA" e "JABOATAO": vale a cidade de mesmo nome no estado ou, sem ela, a única que começa por ele."""
    arq = os.path.join(base, "municipios", "municipios.parquet")
    chave = lambda s: re.sub(r"[^A-Z]+", " ", sem_acento(s or "").upper()).strip()
    ibge = defaultdict(dict)
    if os.path.exists(arq):
        for n, uf in duckdb.connect().execute(f"select nome, uf from read_parquet('{arq}')").fetchall():
            ibge[uf][chave(n)] = n

    def nome(lugar, uf):
        k, l = chave(lugar), ibge[uf]
        perto = [n for c, n in l.items() if c.startswith(k + " ")] if k not in l else []
        return l.get(k) or (perto[0] if len(perto) == 1 else nome_proprio(lugar))
    return nome


def trajetorias(base):
    arq = os.path.join(base, "carreiras", "candidaturas.parquet")
    if not os.path.exists(arq):
        return {}
    with open(os.path.join(base, "carreiras", "cargos.json"), encoding="utf-8") as f:
        cargos = json.load(f)
    saida, cidade = {}, _cidades(base)
    for pid, ano, cargo, lugar, uf, partido, sit, votos, sup in duckdb.connect().execute(
            f"select pid, ano, cargo, lugar, uf, partido, situacao, votos, suplementar from read_parquet('{arq}') order by pid, ano, suplementar, turno").fetchall():
        cargo = CARGOS.get((cargo or "").strip(), nome_proprio(cargo))
        res = "e" if sit in ELEITO else "s" if sit == "SUPLENTE" else "n" if sit == "NÃO ELEITO" else None
        if res is None:
            continue
        # só a disputa municipal leva o nome da cidade; nas outras, basta o estado
        lugar = cidade(lugar, uf) if cargo in ("Prefeito", "Vice-prefeito", "Vereador") else None
        # a votação é da chapa: vice e suplente não têm voto próprio
        saida.setdefault(pid, {"c": [], "k": []})["c"].append([ano, cargo, lugar, uf, partido, res, votos if votos and not cargo.startswith(("Vice", "Suplente")) else None, bool(sup)])
    for pid, reg in cargos.items():
        k = _cargos(reg)
        if k:
            saida.setdefault(pid, {"c": [], "k": []})["k"] = k
    return saida
