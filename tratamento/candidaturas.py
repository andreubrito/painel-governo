"""A última candidatura registrada no TSE de quem está no cargo de prefeito: o número (SQ_CANDIDATO), o ano do arquivo, o cargo e a data.

O número é a chave dos arquivos do TSE (votos, bens, foto) e só é único dentro do arquivo de um ano: por isso o ano vai sempre junto.

A pessoa é achada entre os candidatos de 2024 do próprio município, no cargo que a situação dela indica: o prefeito eleito entre os
candidatos a prefeito, o vice que assumiu entre os candidatos a vice, o interino entre os vereadores. Nome com folga de grafia só vale
entre os eleitos; entre os demais, só nome igual, porque sobrenome de família se repete na cidade. Sem ninguém ou com mais de um, fica
vazio. Dali se chega à candidatura mais nova pelo título de eleitor, já resolvido em coleta/prefeitos_tse.py.
"""
import os

import duckdb

from .nomes import mesma_pessoa, simples

CARGO = {1: "presidente", 2: "vice-presidente", 3: "governador", 4: "vice-governador", 5: "senador", 6: "deputado federal", 7: "deputado estadual",
         8: "deputado distrital", 9: "1º suplente de senador", 10: "2º suplente de senador", 11: "prefeito", 12: "vice-prefeito", 13: "vereador"}
CARGOS_DA_SITUACAO = {"eleito": (11,), "suplementar": (11,), "vice": (12,), "vice_exercicio": (12,)}


def escolher(situacao, nome, chapa):
    """A candidatura de quem está no cargo, ou None. `chapa`: os candidatos de 2024 do município, como em candidaturas.parquet."""
    cargos = CARGOS_DA_SITUACAO.get(situacao, (11, 12, 13))
    igual = lambda a, b: simples(a) == simples(b)
    for eleito, compara in ((True, igual), (True, mesma_pessoa), (False, igual)):
        achadas = {}
        for c in chapa:
            if c["cargo"] in cargos and c["eleito"] == eleito and compara(nome, c["nome"]):
                nova = c["u_sq"] and mesma_pessoa(c["nome"], c["u_nome"])        # título digitado errado no registro liga pessoas diferentes
                x = {k: c["u_" + k if nova else k] for k in ("sq", "ano", "cargo", "data")} | {"urna": c["urna"], "mulher": bool(c["mulher"])}
                achadas[x["ano"], x["sq"]] = x
        if achadas:
            return next(iter(achadas.values())) if len(achadas) == 1 else None
    return None


def de_quem_governa(base, no_cargo):
    """{ibge: {"sq", "ano", "cargo", "data", "urna", "mulher"}}; nome de urna e gênero são os de 2024. `no_cargo`: {ibge: (situação, nome completo)}, só dos confirmados."""
    arq = os.path.join(base, "prefeitos_tse", "candidaturas.parquet")
    if not os.path.exists(arq) or not no_cargo:
        return {}
    con, chapas = duckdb.connect(), {}
    todos = [i for i, (situacao, _) in no_cargo.items() if situacao not in CARGOS_DA_SITUACAO]      # só para eles interessam os vereadores
    r = con.execute(f"""select m.ibge, c.* replace (cast(c.data as varchar) as data, cast(c.u_data as varchar) as u_data)
                        from read_parquet('{arq}') c join read_parquet('{base}/municipios/municipios.parquet') m using (tse)
                        where c.cargo in (11, 12) or list_contains(?, m.ibge)""", [todos])
    campos = [d[0] for d in r.description]
    for linha in r.fetchall():
        c = dict(zip(campos, linha))
        chapas.setdefault(c["ibge"], []).append(c)
    achadas = {i: escolher(situacao, nome, chapas.get(i, [])) for i, (situacao, nome) in no_cargo.items()}
    return {i: x for i, x in achadas.items() if x}
