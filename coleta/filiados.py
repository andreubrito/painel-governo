"""Lista de filiados do TSE, pela cópia que a Base dos Dados publica no BigQuery: em que partido está cada prefeito e vice eleito.

Serviço: API do BigQuery (https://docs.cloud.google.com/bigquery/docs/reference/rest/v2/jobs/query), tabelas
basedosdados.br_tse_filiacao_partidaria.microdados e basedosdados.br_tse_eleicoes.candidatos (consulta testada em 25/12/2026).
A Base dos Dados tira uma cópia por semana e libera cada uma seis meses depois. Por isso a rotina pergunta qual é a mais nova
que está livre e só a lê quando ela é posterior à que o painel já usa.

O acesso é o de uma conta que só pode rodar consultas. O GitHub se identifica para o Google a cada execução e recebe uma
permissão que vence em uma hora (GOOGLE_TOKEN, passo "Permissão do Google" da rotina). Não há senha guardada. Sem ela, a
coleta segue com a lista anterior.

    python -m coleta.filiados      # confere a ligação: compara a lista em uso no repositório com a mesma extração lida no BigQuery (filiados.yml)

O título de eleitor liga as duas tabelas dentro da consulta e não sai dela. Ficam guardados só município, nome, sigla e data de filiação.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from .http import AGENTE, FalhaDeColeta, _contexto, resta_do_prazo

API = "https://bigquery.googleapis.com/bigquery/v2/projects/{}/queries"
TABELA = "`basedosdados.br_tse_filiacao_partidaria.microdados`"
TETO_DE_LEITURA = 50 * 10**9        # a consulta para se passar de 50 GB; a cota grátis é de 1 TB por mês
MAIS_NOVA = f"SELECT CAST(MAX(data_extracao) AS STRING) AS dia FROM {TABELA} WHERE data_extracao >= DATE '{{desde}}'"
CONSULTA = f"""WITH gente AS (
  SELECT DISTINCT sequencial, id_municipio, nome, LPAD(titulo_eleitoral, 12, '0') AS titulo
  FROM `basedosdados.br_tse_eleicoes.candidatos`
  WHERE ano = 2024 AND titulo_eleitoral IS NOT NULL AND LOWER(cargo) IN ('prefeito', 'vice-prefeito')
),
ativas AS (
  SELECT LPAD(titulo_eleitor, 12, '0') AS titulo, sigla_partido, data_filiacao
  FROM {TABELA}
  WHERE data_extracao = DATE '{{dia}}' AND data_desfiliacao IS NULL AND data_cancelamento IS NULL AND data_exclusao IS NULL
)
SELECT g.sequencial, g.id_municipio, g.nome, a.sigla_partido, CAST(a.data_filiacao AS STRING) AS data_filiacao, '{{dia}}' AS data_extracao
FROM gente AS g LEFT JOIN ativas AS a USING (titulo)"""
MINIMO = 0.95        # dos eleitos têm de aparecer com partido: abaixo disso, a cópia veio incompleta e não vale


def _pedir(url, permissao, corpo=None):
    ultimo = None
    for n in range(4):
        req = urllib.request.Request(url, data=json.dumps(corpo).encode() if corpo else None, method="POST" if corpo else "GET",
                                     headers={"User-Agent": AGENTE, "Authorization": f"Bearer {permissao}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=min(120, max(5, resta_do_prazo(120))), context=_contexto()) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            ultimo = f"HTTP {e.code}"
            if e.code < 500 and e.code != 429:
                raise FalhaDeColeta(f"BigQuery: {ultimo}") from e
        except (OSError, ValueError) as e:
            ultimo = type(e).__name__
        time.sleep(3 * 2 ** n)
    raise FalhaDeColeta(f"BigQuery: {ultimo}")


def consultar(sql, projeto, permissao):
    """[{coluna: texto ou None}] de uma consulta."""
    url = API.format(projeto)
    r = _pedir(url, permissao, {"query": sql, "useLegacySql": False, "location": "US", "timeoutMs": 60000, "maxResults": 20000, "maximumBytesBilled": str(TETO_DE_LEITURA)})
    pagina = f"{url}/{r['jobReference']['jobId']}?location=US&maxResults=20000&timeoutMs=60000"
    for _ in range(20):
        if r.get("jobComplete"):
            break
        r = _pedir(pagina, permissao)
    else:
        raise FalhaDeColeta("BigQuery: a consulta não terminou em 20 minutos")
    colunas, linhas = [c["name"] for c in r["schema"]["fields"]], []
    while True:
        linhas += [dict(zip(colunas, (v["v"] for v in l["f"]))) for l in r.get("rows") or []]
        if not r.get("pageToken"):
            break
        r = _pedir(f"{pagina}&pageToken={urllib.parse.quote(r['pageToken'], safe='')}", permissao)
    if len(linhas) != int(r["totalRows"]):
        raise FalhaDeColeta(f"BigQuery: {len(linhas)} linhas de {r['totalRows']}")
    return linhas


def montar(linhas, eleitos):
    """[[ibge, nome, sigla ou None, data da filiação ou None]] dos eleitos (números de candidatura). Com duas filiações ativas, fica a mais nova."""
    por = {}
    for x in linhas:
        if x["sequencial"] in eleitos and (x["sequencial"] not in por or (x["data_filiacao"] or "") > (por[x["sequencial"]]["data_filiacao"] or "")):
            por[x["sequencial"]] = x
    return sorted(([x["id_municipio"], x["nome"], x["sigla_partido"] or None, x["data_filiacao"] or None] for x in por.values()), key=lambda x: (x[0], x[1]))


def ligacao():
    """A função que roda uma consulta com a permissão da rotina. None fora dela, onde não há projeto do Google."""
    permissao, projeto = os.environ.get("GOOGLE_TOKEN"), os.environ.get("GOOGLE_PROJETO")
    if projeto and not permissao:
        raise FalhaDeColeta("BigQuery: a rotina ficou sem a permissão do Google")
    return (lambda sql: consultar(sql, projeto, permissao)) if projeto else None


def mais_nova(desde, consulta):
    """Data da extração livre mais nova."""
    dia = consulta(MAIS_NOVA.format(desde=desde))[0]["dia"]
    if not dia:
        raise FalhaDeColeta(f"BigQuery: nem a lista de {desde} está livre")
    return dia


def nova(em_uso, eleitos, hoje, consulta=None, log=print):
    """A lista livre mais nova, se for posterior à que está em uso; se não for, None. Fora da rotina, sem projeto do Google, também None."""
    consulta = consulta or ligacao()
    if not consulta:
        return None
    dia = mais_nova(em_uso, consulta)
    if dia <= em_uso:
        log(f"  lista de filiados: a livre mais nova segue a de {dia}")
        return None
    linhas = montar(consulta(CONSULTA.format(dia=dia)), eleitos)
    com = sum(bool(x[2]) for x in linhas)
    if com < MINIMO * len(eleitos):
        raise FalhaDeColeta(f"lista de filiados de {dia}: só {com} de {len(eleitos)} eleitos com partido")
    return {"lista_em": dia, "consultado_em": hoje.isoformat(), "linhas": linhas}


def conferir():
    """Lê de novo, no BigQuery, a extração em uso no repositório e compara pessoa a pessoa. Só escreve contagens."""
    pasta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "textos", "prefeitos", "filiados")
    with open(os.path.join(pasta, max(a for a in os.listdir(pasta) if a.endswith(".json"))), encoding="utf-8") as f:
        lista = json.load(f)
    consulta = ligacao()
    if not consulta:
        sys.exit("Falta GOOGLE_PROJETO: esta conferência só roda no GitHub (filiados.yml).")
    print(f"extração livre mais nova: {mais_nova(lista['lista_em'], consulta)}; em uso no repositório: {lista['lista_em']}")
    linhas = consulta(CONSULTA.format(dia=lista["lista_em"]))
    lidas = {tuple(x) for x in montar(linhas, {x["sequencial"] for x in linhas})}
    chaves = {(ibge, sigla, data) for ibge, _, sigla, data in lidas}
    iguais = sum((ibge, sigla, data) in chaves for ibge, _, sigla, data in lista["linhas"])
    print(f"{len(lidas)} candidatos a prefeito e vice lidos; {iguais} de {len(lista['linhas'])} prefeitos com a mesma sigla e a mesma data de filiação")
    sys.exit(iguais < 0.99 * len(lista["linhas"]))


if __name__ == "__main__":
    conferir()
