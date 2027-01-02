"""Orçamento de cada ministério e órgão federal, por programa e ação, um arquivo por ano, da Secretaria de Orçamento Federal (Ministério do
Planejamento e Orçamento).

Serviço (testado em 29/12/2026): "Despesa do Orçamento Federal (LOA)", nos dados abertos do Siop, o sistema em que o orçamento é feito
  https://www1.siop.planejamento.gov.br/downloads/rdf/loaAAAA.parquet   (1,9 MB)
  https://www1.siop.planejamento.gov.br/downloads/rdf/loaAAAA.sha256    (para conferir se o arquivo veio íntegro)
  dicionário: https://www1.siop.planejamento.gov.br/siopdoc/doku.php/acesso_publico:dados_abertos_loa
O arquivo do ano corrente é refeito de segunda a sábado.

Por que esta fonte e não o Portal da Transparência: o Portal soma no "órgão superior" o que passa pela conta dele. Em 2026, isso põe em
Fazenda os repasses obrigatórios aos estados (R$ 508 bilhões), em Meio Ambiente os empréstimos do Fundo Clima (R$ 42 bilhões) e na Presidência
os do Fundo Social (R$ 45 bilhões). Aqui vale a divisão da lei do orçamento, em que esses valores ficam em órgãos à parte ("Transferências a
Estados, Distrito Federal e Municípios", "Operações Oficiais de Crédito", "Encargos Financeiros da União"). A lei também separa, em cada
ministério, a despesa obrigatória, a discricionária, a do PAC e a que vem de emendas parlamentares ("resultado primário").

Grava em dados/base/orcamento/AAAA.parquet, uma linha por unidade, função, programa, ação, grupo de despesa e resultado primário:
"atualizado" é o orçamento do ano com os créditos e os cortes já feitos; "empenhado", o que foi reservado; "pago", o que saiu no ano, sem os
restos a pagar de anos anteriores.
"""
import datetime as dt
import hashlib
import os
import shutil

import duckdb

from .arquivos import cabecalho, copiar_anterior, resumo_anterior
from .http import FalhaDeColeta, baixar, baixar_arquivo, em_paralelo

URL = "https://www1.siop.planejamento.gov.br/downloads/rdf/loa{}"
DIVIDA = ("2", "6")          # grupos de despesa: juros e encargos da dívida; amortização e refinanciamento da dívida
CAMPOS = (("orgao", "orgao"), ("unidade", "unidade_orcamentaria"), ("funcao", "funcao"), ("programa", "programa"), ("acao", "acao"), ("grupo", "grupo_natureza_despesa"))
VALORES = (("inicial", "valor_dotacao_inicial"), ("atualizado", "valor_lei_mais_creditos"), ("empenhado", "valor_empenhado"), ("pago", "valor_pago"))

_LIMPO = "trim(regexp_replace(replace({}, chr(8203), ''), '\\s+', ' ', 'g'))"     # há nome de unidade com espaço invisível no meio
SQL = f"""
    select {', '.join(f"{c}_codigo as {k}, {_LIMPO.format(f'any_value({c}_descricao)')} as {k}_nome" for k, c in CAMPOS)}, resultado_primario_codigo as resultado,
           {', '.join(f"sum({c})::double as {k}" for k, c in VALORES)}
    from read_parquet(?) group by {', '.join(f"{c}_codigo" for _, c in CAMPOS)}, resultado_primario_codigo
    having {' or '.join(f"sum({c}) <> 0" for _, c in VALORES)}"""


def _confere(arquivo, ano):
    """O código SHA-256 que a fonte publica junto com o arquivo."""
    lista = dict(reversed(x.split()) for x in baixar(URL.format(ano) + ".sha256", tempo=60).decode().splitlines() if len(x.split()) == 2)
    with open(arquivo, "rb") as f:
        return lista.get(f"loa{ano}.parquet") == hashlib.file_digest(f, "sha256").hexdigest()


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    antes = resumo_anterior(base_anterior).get("arquivos") or {}
    anos = [str(a) for a in range(cfg.get("ano_inicial", 2023), hoje.year + 1)]
    arquivos, trazer = {}, []
    for ano, r in em_paralelo(lambda x: cabecalho(URL.format(x) + ".parquet"), anos, 4):
        if isinstance(r, Exception):
            raise r
        if r[1] is None:
            if ano == str(hoje.year) and hoje.month <= 4:   # a lei do orçamento pode atrasar, e o arquivo do ano novo com ela
                continue
            raise FalhaDeColeta(f"o Siop não tem o orçamento de {ano}")
        a = antes.get(ano) or {}
        arquivos[ano] = {"modificado_em": r[0], "bytes": r[1]}
        if a.get("modificado_em") == r[0] and a.get("bytes") == r[1] and copiar_anterior(base_anterior, destino, [f"{ano}.parquet"]):
            arquivos[ano] = a
        else:
            trazer.append(ano)
    tmp = os.path.join(destino, "_arquivo")

    def um(ano):
        arq = os.path.join(tmp, f"loa{ano}.parquet")
        for _ in range(2):          # o arquivo do dia pode ser trocado entre um pedido e o outro
            baixar_arquivo(URL.format(ano) + ".parquet", arq, tempo=300)
            if _confere(arq, ano):
                break
        else:
            raise FalhaDeColeta(f"orçamento de {ano}: o arquivo não bate com o código de conferência da fonte")
        con = duckdb.connect()
        con.execute("set threads=2")
        con.execute(f"create table t as {SQL}", [arq])
        con.execute(f"copy t to '{destino}/{ano}.parquet' (format parquet, compression zstd)")
        r = con.execute(f"select count(*), count(distinct orgao), sum(atualizado), sum(empenhado), sum(pago), sum(atualizado) filter (grupo in {DIVIDA}) from t").fetchall()[0]
        os.remove(arq)
        return dict(zip(("linhas", "orgaos", "atualizado", "empenhado", "pago", "divida"), r))

    avisos = []
    for ano, r in em_paralelo(um, trazer, 2):
        if isinstance(r, Exception):
            raise r
        if not r["linhas"]:     # o arquivo do ano novo sai antes da lei, com as linhas e os valores zerados (visto em 02/01/2027, no de 2027)
            os.remove(os.path.join(destino, f"{ano}.parquet"))
            if ano == str(hoje.year) and hoje.month <= 4:
                del arquivos[ano]
                avisos.append(f"o Siop já tem o arquivo de {ano}, mas sem valores; o orçamento de {ano} entra quando a lei sair")
                continue
            raise FalhaDeColeta(f"o orçamento de {ano} veio sem valores")
        arquivos[ano].update(r)
    shutil.rmtree(tmp, ignore_errors=True)
    ultimo = max(arquivos)
    resumo = {"arquivos": arquivos, "baixados": len(trazer), "ultimo_ano": int(ultimo), "orgaos": arquivos[ultimo]["orgaos"],
              "arquivo_modificado_em": arquivos[ultimo]["modificado_em"], "avisos": avisos}
    log(f"  orçamento: {min(arquivos)} a {ultimo} ({len(trazer)} arquivos baixados agora); em {ultimo}, {resumo['orgaos']} órgãos e "
        f"R$ {arquivos[ultimo]['atualizado'] / 1e9:.0f} bilhões, R$ {arquivos[ultimo]['divida'] / 1e9:.0f} bilhões de dívida pública")
    return resumo
