"""Monta textos/prefeitos/filiados/AAAA-MM-DD.json: em que partido estava, na lista de filiados do TSE, quem está no cargo de prefeito.

A lista é do TSE, que só a divulga em período eleitoral (Resolução 23.596/2019, art. 26), e vem da cópia datada que a Base dos Dados publica
(https://basedosdados.org/dataset/e68b1cfd-ca29-4bdc-b687-424d9c59760e). A consulta abaixo roda no BigQuery, sem custo, numa conta Google;
testada em 25/12/2026, quando a extração grátis mais nova era a de 01/04/2026. O título de eleitor liga as duas tabelas dentro da
consulta e não sai dela.

    python3 -m ferramentas.prefeitos.filiados --consulta                       # mostra a consulta
    python3 -m ferramentas.prefeitos.filiados RESULTADO.csv [OUTRO.csv ...]    # grava o arquivo, só com quem está no cargo
"""
import argparse
import csv
import datetime as dt
import json
import os

from tratamento.prefeitos import LEITURAS, RAIZ

CONSULTA = """WITH ultima AS (
  SELECT MAX(data_extracao) AS dia FROM `basedosdados.br_tse_filiacao_partidaria.microdados` WHERE data_extracao >= '2026-01-01'
),
gente AS (
  SELECT DISTINCT sequencial, cargo, id_municipio, nome, LPAD(titulo_eleitoral, 12, '0') AS titulo
  FROM `basedosdados.br_tse_eleicoes.candidatos`
  WHERE ano = 2024 AND titulo_eleitoral IS NOT NULL AND LOWER(cargo) IN ('prefeito', 'vice-prefeito')
),
ativas AS (
  SELECT LPAD(titulo_eleitor, 12, '0') AS titulo, sigla_partido, data_filiacao
  FROM `basedosdados.br_tse_filiacao_partidaria.microdados`
  WHERE data_extracao = (SELECT dia FROM ultima)
    AND data_desfiliacao IS NULL AND data_cancelamento IS NULL AND data_exclusao IS NULL
)
SELECT g.sequencial, g.cargo, g.id_municipio, g.nome, a.sigla_partido, a.data_filiacao, (SELECT dia FROM ultima) AS data_extracao
FROM gente AS g LEFT JOIN ativas AS a USING (titulo)
ORDER BY g.id_municipio, g.cargo, g.nome;"""


def montar(linhas, prefeitos):
    """[[ibge, nome, sigla ou None, data da filiação ou None]] de quem está no cargo e concorreu em 2024. Com duas filiações ativas, fica a mais nova."""
    por = {}
    for x in linhas:
        atual = por.get(x["sequencial"])
        if atual is None or (x["data_filiacao"] or "") > (atual["data_filiacao"] or ""):
            por[x["sequencial"]] = x
    saida = []
    for p in prefeitos:
        x = por.get(p["sq_candidato"]) if p["prefeito"] and p["candidatura_ano"] == "2024" else None
        if x:
            saida.append([p["ibge"], p["prefeito"], x["sigla_partido"] or None, x["data_filiacao"] or None])
    return sorted(saida)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("csv", nargs="*")
    a.add_argument("--consulta", action="store_true")
    a.add_argument("--edicao", help="CSV da edição da base, de onde saem quem está no cargo e o número da candidatura")
    a.add_argument("--saida", default=os.path.join(LEITURAS, "filiados"))
    a = a.parse_args()
    if a.consulta:
        return print(CONSULTA)
    ler = lambda c, sep: list(csv.DictReader(open(c, encoding="utf-8-sig"), delimiter=sep))
    linhas = [x for c in a.csv for x in ler(c, ",")]
    dias = {x["data_extracao"] for x in linhas}
    if len(dias) != 1:
        raise SystemExit(f"As linhas são de extrações diferentes: {sorted(dias)}")
    dia, pessoas = dias.pop(), montar(linhas, ler(a.edicao, ";"))
    os.makedirs(a.saida, exist_ok=True)
    destino = os.path.join(a.saida, f"{dia}.json")
    with open(destino, "w", encoding="utf-8") as f:
        f.write('{"lista_em": "%s", "consultado_em": "%s",\n "fonte": "TSE, lista de filiados, copiada pela Base dos Dados",\n '
                '"url": "https://basedosdados.org/dataset/e68b1cfd-ca29-4bdc-b687-424d9c59760e",\n "campos": ["ibge", "nome", "partido", "filiado_em"],\n "linhas": [\n'
                % (dia, dt.date.today().isoformat()) + ",\n".join(json.dumps(x, ensure_ascii=False) for x in pessoas) + "\n]}\n")
    print(f"{os.path.relpath(destino, RAIZ)}: {len(pessoas)} prefeitos, {sum(not x[2] for x in pessoas)} sem partido na lista")


if __name__ == "__main__":
    main()
