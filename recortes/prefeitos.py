"""Quem está no cargo de prefeito, no formato que as páginas leem (a decisão é de tratamento/prefeitos.py).

Grava em recortes/:
  prefeitos_cobertura.json   quantos municípios estão confirmados, com que grau de prova, e o acerto medido (página /dados)
  prefeitos_mudancas.json    trocas de prefeito e de partido registradas de uma rotina para a outra (página /dados)
  prefeitos_base.json        a base inteira, uma linha por município, de onde sai a edição do mês (ferramentas/prefeitos/edicao.py)
  prefeitos_saidas.json      quando e por que saiu quem venceu em 2024, nas cidades em que governa outra pessoa (tratamento/saidas.py)
  prefeitos_fila.json        os casos que a leitura do mês precisa olhar, com as manchetes, e a amostra da auditoria (ferramentas/prefeitos/)

O último nome confirmado de cada município fica em base/_prefeitos_registro/, que passa de uma rotina para a outra: é dele que sai o histórico.

Devolve {ibge: no_cargo} para a ficha, a lista de municípios e a ficha do partido.
"""
import json
import os
import random

from coleta.http import gravar_json
from tratamento.candidaturas import CARGO, de_quem_governa
from tratamento.nomes import mesma_pessoa, simples
from tratamento.prefeitos import SITUACAO, Prefeitos, conferir_com_diarios
from tratamento.saidas import MOTIVOS, a_ler, contagem, saidas

# Municípios confirmados, sorteados a cada mês, que a leitura confere sem ver a resposta do painel. Metade vai para o grau C, o mais fraco
AUDITORIA = {"A": 8, "B": 12, "C": 20}
REGISTRO = "_prefeitos_registro"
CAMPOS = ["ibge", "municipio", "uf", "populacao", "prefeito", "nome_de_urna", "situacao", "desde", "grau_de_prova", "conferido_em", "fontes", "motivo_da_duvida",
          "partido", "partido_prova", "partido_fonte", "partido_data", "partido_endereco", "eleito", "partido_do_eleito", "eleito_em", "vice_da_chapa", "partido_do_vice",
          "sq_candidato", "candidatura_ano", "candidatura_cargo", "candidatura_data", "partido_duvida"]
CAMPOS_SAIDA = ["ibge", "municipio", "uf", "saiu", "partido", "motivo", "pode_voltar", "saiu_em", "saiu_ate", "tomou_posse", "detalhe", "fonte", "endereco", "fonte_data"]


def _linha(ibge, m, n, nome_proprio):
    e, v, c = m["eleito"] or {}, m["vice"] or {}, n["candidatura"] or {}
    prova = None if not n["partido"] else "eleição" if not n["partido_atual"] else "notícia ou ato" if n["partido_url"] else "registro do TSE"
    return [ibge, m["nome"], m["uf"], m["pop"], n["nome_completo"], n["nome"], n["rotulo"], n["desde"], n["grau"], n["conferido_em"],
            [[f["nome"], f["data"], f["url"]] for f in n["fontes"]], n["motivo"], n["partido"], prova, n["partido_fonte"], n["partido_data"], n["partido_url"],
            nome_proprio(e["nome"]) if e.get("nome") else None, e.get("partido"), e.get("data"), nome_proprio(v["nome"]) if v.get("nome") else None, v.get("partido"),
            c.get("sq"), c.get("ano"), CARGO.get(c.get("cargo")), c.get("data"), n["partido_duvida"]]


def registrar(base, hoje, p, fichas):
    """Compara com o último estado confirmado e anota o que mudou: [registrada em, ibge, "prefeito", "partido" ou "correção do nome", antes, depois, desde, grau, fonte, endereço].

    O registro novo só vira o oficial se a conferência final aprovar os recortes (guardar_registro, chamado por pipeline.py)."""
    try:
        with open(os.path.join(base, REGISTRO, "registro.json"), encoding="utf-8") as f:
            r = json.load(f)
    except (OSError, ValueError):
        r = {"desde": hoje.isoformat(), "atual": {}, "mudancas": []}
    for ibge, n in fichas.items():
        if n["situacao"] == "a_confirmar":
            continue            # sem confirmação, vale como referência o último nome confirmado
        antes, fonte = r["atual"].get(ibge), n["fontes"][0]
        agora = [n["nome_completo"], n["partido"], n["partido_atual"]]
        if antes and not mesma_pessoa(antes[0], agora[0]):
            leitura = p.leituras.get(ibge) or {}
            tipo = "correção do nome" if leitura.get("corrige") and mesma_pessoa(leitura["nome"], agora[0]) else "prefeito"      # erro da base, e não troca no cargo
            r["mudancas"].append([hoje.isoformat(), ibge, tipo, antes[0], agora[0], n["desde"], n["grau"], fonte["nome"], fonte["url"]])
        elif antes and antes[1] and agora[1] and agora[2] and simples(antes[1]) != simples(agora[1]):
            r["mudancas"].append([hoje.isoformat(), ibge, "partido", antes[1], agora[1], n["partido_data"], None, n["partido_fonte"], n["partido_url"]])
        r["atual"][ibge] = agora
    gravar_json(os.path.join(base, REGISTRO, "novo.json"), r)
    return {"desde": r["desde"], "linhas": [x[:2] + [p.municipios[x[1]]["nome"], p.municipios[x[1]]["uf"]] + x[2:] for x in reversed(r["mudancas"]) if x[1] in p.municipios]}


def guardar_registro(base):
    """Depois de aprovados os recortes: o registro desta rotina passa a ser a referência da próxima."""
    novo = os.path.join(base, REGISTRO, "novo.json")
    if os.path.exists(novo):
        os.replace(novo, os.path.join(base, REGISTRO, "registro.json"))


def _fonte(c):
    return {"nome": c[0], "data": c[1] if c[1] and len(c[1]) >= 10 else None, "url": c[2]}


def gerar(base, hoje, saida, gravar, nome_urna, nome_proprio):
    """({ibge: no_cargo}, cobertura) ou ({}, None) se faltar o arquivo dos eleitos."""
    if not os.path.exists(os.path.join(base, "prefeitos_tse", "eleitos.json")):
        return {}, None
    p = Prefeitos(base, hoje, nomear=lambda s: nome_urna(s.upper())).montar()
    fichas = {}
    for ibge, n in p.no_cargo.items():
        nome = nome_proprio(n["nome"]) if n["nome"] and n["nome"].isupper() else n["nome"]
        confirmado = n["situacao"] != "a_confirmar"
        fichas[ibge] = {
            "situacao": n["situacao"], "rotulo": SITUACAO[n["situacao"]],
            "nome": (nome_urna(n["urna"]) or nome) if confirmado else None, "nome_completo": nome if confirmado else None,
            "desde": n["desde"] if confirmado else None, "partido": n["partido"] if confirmado else None,
            "partido_fonte": n["partido_fonte"] if confirmado else None, "partido_data": n["partido_data"] if confirmado else None,
            "partido_url": n["partido_url"] if confirmado else None, "partido_duvida": n["partido_duvida"] if confirmado else None, "partido_em_grupo": bool(confirmado and n["partido_em_grupo"]),
            "partido_atual": bool(confirmado and n["partido"] and n["partido_fonte"] and not n["partido_fonte"].startswith("partido na eleição")),
            "mudou": confirmado and n["papel"] != "eleito",       # não é quem a última eleição elegeu
            "fontes": [_fonte(c) for c in n["confirmado_por"]] if confirmado else [],
            "grau": n["grau"],
            "conferido_em": n["conferido_em"] if confirmado else None,
            "motivo": n["motivo"], "obs": n["obs"],
            "substituto": n["substituto"] and {k: n["substituto"][k] for k in ("nome", "desde", "data", "url")} if confirmado else None,
            "processo": n["processo"] and {k: n["processo"][k] for k in ("titulo", "data", "url")} if confirmado else None}
    confirmados = {k: (n["situacao"], p.no_cargo[k]["nome"]) for k, n in fichas.items() if n["situacao"] != "a_confirmar"}
    ultimas = de_quem_governa(base, confirmados)
    for ibge, n in fichas.items():
        n["candidatura"] = c = ultimas.get(ibge)
        if c and not p.no_cargo[ibge]["urna"]:        # interino e quem o arquivo do TSE não traz como eleito
            n["nome"] = nome_urna(c["urna"]) or n["nome"]
    if ultimas:         # quase todo prefeito em exercício concorreu em 2024: sem número, ou o nome está escrito de outro jeito ou a pessoa nunca concorreu
        p.fila += [{"ibge": k, "municipio": p.municipios[k]["nome"], "uf": p.municipios[k]["uf"], "pop": p.municipios[k]["pop"], "por": "candidatura", "nome": nome,
                    "motivo": "Nome sem candidatura em 2024 no TSE.", "eleito": (p.municipios[k]["eleito"] or {}).get("nome"),
                    "vice": (p.municipios[k]["vice"] or {}).get("nome"), "manchetes": []} for k, (_, nome) in confirmados.items() if k not in ultimas]
    fora = saidas(p)
    for ibge, casos in fora.items():
        for x in casos:
            x["nome"] = nome_proprio(x["nome"]) if x["nome"].isupper() else x["nome"]
        fichas[ibge]["saidas"] = casos
    p.fila += [{"ibge": k, "municipio": p.municipios[k]["nome"], "uf": p.municipios[k]["uf"], "pop": p.municipios[k]["pop"], "por": "saída", "nome": p.no_cargo[k]["nome"], "motivo": porque,
                "eleito": (p.municipios[k]["eleito"] or {}).get("nome"), "vice": (p.municipios[k]["vice"] or {}).get("nome"),
                "manchetes": [[a["data"], a["titulo"], a["url"]] for a in p.alertas[k][:4]]} for k, porque in a_ler(p, fora)]
    diarios, diferentes = conferir_com_diarios(p)
    cobertura = p.cobertura() | {"com_candidatura": len(ultimas), "diarios_graus": diarios, "calculado_em": hoje.isoformat(), "leitura_em": max((x["lido_em"] for x in p.leituras.values()), default=None),
                               "saidas_por": contagem(fora)}
    gravar(saida, "prefeitos_cobertura.json", cobertura)
    gravar(saida, "prefeitos_base.json", {"calculado_em": hoje.isoformat(), "campos": CAMPOS, "linhas": [_linha(k, p.municipios[k], fichas[k], nome_proprio) for k in sorted(fichas)]})
    gravar(saida, "prefeitos_mudancas.json", registrar(base, hoje, p, fichas))
    gravar(saida, "prefeitos_saidas.json", {"calculado_em": hoje.isoformat(), "motivos": MOTIVOS, "campos": CAMPOS_SAIDA, "linhas": [
        [k, p.municipios[k]["nome"], p.municipios[k]["uf"], x["nome"], x["partido"], x["rotulo"], x["temporaria"], x["em"], x["ate"], x["tomou_posse"], x["detalhe"], x["fonte"], x["url"], x["fonte_data"]]
        for k in sorted(fora) for x in fora[k]]})
    sorteio, amostra = random.Random(hoje.strftime("%Y-%m")), []       # a semente é o mês: qualquer pessoa refaz o sorteio
    for grau, quantos in AUDITORIA.items():
        do_grau = sorted(k for k, n in p.no_cargo.items() if n["grau"] == grau)
        amostra += [{"ibge": k, "municipio": p.municipios[k]["nome"], "uf": p.municipios[k]["uf"], "grau": grau} for k in sorted(sorteio.sample(do_grau, min(quantos, len(do_grau))))]
    gravar(saida, "prefeitos_fila.json", {
        "gerado_em": hoje.isoformat(), "fila": p.fila, "auditoria": amostra, "filiacoes_sem_cidade": p.sem_cidade, "migracoes": p.migracoes,
        "diferentes_do_diario": [dict(zip(("ibge", "grau", "nome_nos_registros", "nome_no_diario", "situacao", "desde"), x)) for x in diferentes]})
    return fichas, cobertura
