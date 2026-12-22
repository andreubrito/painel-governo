"""Quem está no cargo de prefeito, no formato que as páginas leem (a decisão é de tratamento/prefeitos.py).

Grava em recortes/:
  prefeitos_cobertura.json   quantos municípios estão confirmados, por quantas fontes, e o resultado da auditoria (página /dados)
  prefeitos_fila.json        os casos que a leitura do mês precisa olhar, com as manchetes, e a amostra da auditoria (ferramentas/prefeitos/)

Devolve {ibge: no_cargo} para a ficha, a lista de municípios e a ficha do partido.
"""
import os
import random

from tratamento.prefeitos import SITUACAO, Prefeitos

N_AUDITORIA = 40        # municípios confirmados, sorteados a cada mês, que a leitura confere sem ver a resposta do painel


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
        datado = any(c[0] != "CadSUAS (MDS)" and c[0] != "Site da prefeitura" for c in n["confirmado_por"])
        fichas[ibge] = {
            "situacao": n["situacao"], "rotulo": SITUACAO[n["situacao"]],
            "nome": (nome_urna(n["urna"]) or nome) if confirmado else None, "nome_completo": nome if confirmado else None,
            "desde": n["desde"] if confirmado else None, "partido": n["partido"] if confirmado else None,
            "partido_fonte": n["partido_fonte"] if confirmado else None, "partido_data": n["partido_data"] if confirmado else None,
            "partido_url": n["partido_url"] if confirmado else None,
            "partido_atual": bool(confirmado and n["partido"] and n["partido_fonte"] and not n["partido_fonte"].startswith("partido na eleição")),
            "mudou": confirmado and n["papel"] != "eleito",       # não é quem a última eleição elegeu
            "fontes": [_fonte(c) for c in n["confirmado_por"]] if confirmado else [],
            "so_cadastro": confirmado and not datado and len(n["confirmado_por"]) < 2,
            "conferido_em": n["conferido_em"] if confirmado else None,
            "motivo": n["motivo"], "obs": n["obs"],
            "substituto": n["substituto"] and {k: n["substituto"][k] for k in ("nome", "desde", "data", "url")} if confirmado else None,
            "processo": n["processo"] and {k: n["processo"][k] for k in ("titulo", "data", "url")} if confirmado else None}
    cobertura = p.cobertura() | {"calculado_em": hoje.isoformat(), "leitura_em": max((x["lido_em"] for x in p.leituras.values()), default=None)}
    gravar(saida, "prefeitos_cobertura.json", cobertura)
    sorteio = random.Random(hoje.strftime("%Y-%m"))       # a mesma amostra o mês todo
    certos = sorted(k for k, n in p.no_cargo.items() if n["situacao"] != "a_confirmar")
    amostra = sorted(sorteio.sample(certos, min(N_AUDITORIA, len(certos))))
    gravar(saida, "prefeitos_fila.json", {
        "gerado_em": hoje.isoformat(), "fila": p.fila,
        "auditoria": [{"ibge": k, "municipio": p.municipios[k]["nome"], "uf": p.municipios[k]["uf"]} for k in amostra]})
    return fichas, cobertura
