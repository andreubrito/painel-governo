"""Coletor das emendas parlamentares: arquivo diário do Portal da Transparência (CGU).

Serviço (página "Download de dados > Emendas parlamentares" do Portal, testado em 15/12/2026):
  https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares/UNICO
  redireciona para o arquivo único dadosabertos-download.cgu.gov.br/.../EmendasParlamentares.zip
  (47 MB, seis tabelas CSV em latin-1 com ";" e vírgula decimal; o Portal refaz o arquivo uma vez por dia).
A página e a API do Portal ficam atrás de um desafio do AWS WAF e pedem chave; o arquivo não.

Grava em dados/base/emendas/ (Parquet):
  emendas.parquet       uma linha por emenda, localidade e ação, de 2014 em diante (como no arquivo)
  convenios.parquet     convênios ligados a emendas (convenente, objeto, número, valor)
  parcerias.parquet     parcerias (fundo a fundo e outras) ligadas a emendas
  favorecidos.parquet   quem recebeu, por mês, de 2023 em diante; pessoa física só somada, sem nome nem CPF
  plano_te.parquet      planos de trabalho das transferências especiais (beneficiário, objeto, situação), 2023 em diante
  movimentos.parquet    o que mudou de um arquivo para o seguinte (empenhado e pago a mais), dos últimos 120 dias

Se o arquivo do Portal não mudou desde a coleta anterior (mesma data de modificação), o dado anterior é copiado.
"""
import datetime as dt
import email.utils
import os
import shutil
import urllib.request
import zipfile

import duckdb

from .http import AGENTE, _contexto, baixar_arquivo

URL = "https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares/UNICO"
PAGINA = "https://portaldatransparencia.gov.br/emendas"
DESDE_DETALHE = 2023          # ano a partir do qual favorecidos e planos de trabalho são guardados
DIAS_MOVIMENTOS = 120

ARQ = {
    "emendas": "EmendasParlamentares.csv",
    "convenios": "EmendasParlamentares_Convenios.csv",
    "parcerias": "EmendasParlamentares_Parcerias.csv",
    "favorecidos": "EmendasParlamentares_PorFavorecido.csv",
    "plano_te": "EmendasParlamentares_PlanodeTrabalhoTransferenciasEspeciais.csv",
}


def _v(col):
    """Valor em reais do arquivo ("1.234,56") como número."""
    return f"""coalesce(try_cast(replace(replace(nullif(trim("{col}"), ''), '.', ''), ',', '.') as double), 0)"""


def _t(col):
    """Texto limpo; "Sem informação" e "S/I" da fonte viram nulo."""
    return f"""nullif(nullif(nullif(trim("{col}"), ''), 'Sem informação'), 'S/I')"""


SQL = {
    "emendas": f"""
        select {_t('Código da Emenda')} as codigo, cast("Ano da Emenda" as integer) as ano, trim("Tipo de Emenda") as tipo,
               {_t('Código do Autor da Emenda')} as cod_autor, {_t('Nome do Autor da Emenda')} as autor,
               {_t('Número da emenda')} as numero, {_t('Possui Apoiador/Solicitante?')} as apoiador,
               {_t('Localidade de aplicação do recurso')} as localidade, {_t('Código Município IBGE')} as ibge_mun,
               {_t('Município')} as municipio, {_t('Código UF IBGE')} as ibge_uf, {_t('UF')} as uf_nome, {_t('Região')} as regiao,
               {_t('Código Função')} as cod_funcao, {_t('Nome Função')} as funcao,
               {_t('Código Subfunção')} as cod_subfuncao, {_t('Nome Subfunção')} as subfuncao,
               {_t('Código Programa')} as cod_programa, {_t('Nome Programa')} as programa,
               {_t('Código Ação')} as cod_acao, {_t('Nome Ação')} as acao,
               {_t('Código Plano Orçamentário')} as cod_po, {_t('Nome Plano Orçamentário')} as po,
               {_v('Valor Empenhado')} as empenhado, {_v('Valor Liquidado')} as liquidado, {_v('Valor Pago')} as pago,
               {_v('Valor Restos A Pagar Inscritos')} as rap_inscrito, {_v('Valor Restos A Pagar Cancelados')} as rap_cancelado,
               {_v('Valor Restos A Pagar Pagos')} as rap_pago
        from src""",
    "convenios": f"""
        select {_t('Código da Emenda')} as codigo, {_t('Localidade do gasto')} as localidade,
               {_t('Data Publicação Convênio')} as data_publicacao, {_t('Convenente')} as convenente,
               {_t('Objeto Convênio')} as objeto, {_t('Número Convênio')} as numero, {_v('Valor Convênio')} as valor
        from src""",
    "parcerias": f"""
        select {_t('Emenda Parlamentar')} as codigo, {_t('Código da Parceria')} as parceria, {_t('Situação da Parceria')} as situacao,
               {_t('Ente Repassador')} as repassador, {_t('Beneficiário (Ente Recebedor)')} as beneficiario,
               {_t('CNPJ Beneficiário (Ente Recebedor)')} as cnpj, {_t('UF')} as uf, {_t('Município')} as municipio,
               {_t('Objeto')} as objeto, {_t('Início Período Execução')} as inicio, {_t('Fim Período Execução')} as fim,
               {_v('Valor (R$)')} as valor
        from src""",
    # Pessoa física: o Portal publica o nome com o CPF mascarado. O painel guarda só a soma, sem nome nem CPF.
    "favorecidos": f"""
        select {_t('Código da Emenda')} as codigo, {_t('Ano/Mês')} as ano_mes,
               case when "Tipo Favorecido" = 'Pessoa Fisica' then null else {_t('Código do Favorecido')} end as cod_favorecido,
               case when "Tipo Favorecido" = 'Pessoa Fisica' then 'Pessoas físicas (somadas)' else {_t('Favorecido')} end as favorecido,
               case when "Tipo Favorecido" = 'Pessoa Fisica' then null else {_t('Natureza Jurídica')} end as natureza,
               {_t('Tipo Favorecido')} as tipo_favorecido, {_t('UF Favorecido')} as uf, {_t('Município Favorecido')} as municipio,
               sum({_v('Valor Recebido')}) as valor
        from src
        where try_cast(substr("Código da Emenda", 1, 4) as integer) >= {DESDE_DETALHE}
        group by all""",
    "plano_te": f"""
        select {_t('Emenda Parlamentar')} as codigo, {_t('Programa do Plano de Trabalho')} as programa,
               {_t('Situação do Plano de Trabalho')} as situacao_plano, {_t('CNPJ do Beneficiário')} as cnpj,
               {_t('Beneficiário')} as beneficiario, {_t('UF do Beneficiário')} as uf, {_t('Plano de Ação')} as plano_acao,
               {_t('Situação do Plano de Ação')} as situacao, {_t('Detalhamento do Objeto')} as objeto, {_v('Valor')} as valor
        from src
        where try_cast(substr("Emenda Parlamentar", 1, 4) as integer) >= {DESDE_DETALHE}""",
}


def modificado_em():
    """Data de modificação do arquivo no servidor (cabeçalho Last-Modified), sem baixar o arquivo."""
    req = urllib.request.Request(URL, method="HEAD", headers={"User-Agent": AGENTE})
    with urllib.request.urlopen(req, timeout=60, context=_contexto()) as r:
        lm = r.headers.get("Last-Modified")
        tam = r.headers.get("Content-Length")
    if not lm:
        return None, tam
    quando = email.utils.parsedate_to_datetime(lm).astimezone(dt.timezone(dt.timedelta(hours=-3)))
    return quando.isoformat(timespec="seconds"), tam


def _converter(con, csv, sql, destino):
    con.execute(f"""create or replace temp view src as
                    select * from read_csv('{csv}', delim=';', header=true, all_varchar=true, quote='"', escape='"',
                                           encoding='latin-1', strict_mode=false)""")
    con.execute(f"copy ({sql}) to '{destino}' (format parquet, compression zstd)")
    return con.execute(f"select count(*) from read_parquet('{destino}')").fetchone()[0]


def _movimentos(con, novo, anterior, data_arquivo, data_anterior, destino):
    """O que mudou entre o arquivo anterior e o novo, por emenda: empenhado e pago (do ano e de restos a pagar) a mais.
    Junta ao registro anterior e guarda os últimos DIAS_MOVIMENTOS dias."""
    partes = []
    ant_mov = os.path.join(anterior, "movimentos.parquet") if anterior else None
    if ant_mov and os.path.exists(ant_mov):
        corte = (dt.date.fromisoformat(data_arquivo[:10]) - dt.timedelta(days=DIAS_MOVIMENTOS)).isoformat()
        partes.append(f"select * from read_parquet('{ant_mov}') where data_arquivo >= '{corte}'")
    ant_em = os.path.join(anterior, "emendas.parquet") if anterior else None
    n = 0
    if ant_em and os.path.exists(ant_em) and data_anterior:
        soma = lambda arq: f"""select codigo, any_value(ano) as ano, sum(empenhado) as emp, sum(pago) + sum(rap_pago) as pago
                                from read_parquet('{arq}') where codigo is not null group by codigo"""
        dif = f"""select '{data_arquivo}' as data_arquivo, '{data_anterior}' as data_anterior, n.codigo, n.ano,
                         round(n.emp - coalesce(a.emp, 0), 2) as d_empenhado, round(n.pago - coalesce(a.pago, 0), 2) as d_pago,
                         a.codigo is null as nova
                  from ({soma(novo)}) n left join ({soma(ant_em)}) a using (codigo)
                  where abs(n.emp - coalesce(a.emp, 0)) >= 0.01 or abs(n.pago - coalesce(a.pago, 0)) >= 0.01"""
        n = con.execute(f"select count(*) from ({dif})").fetchone()[0]
        partes.append(dif)
    if not partes:
        partes.append("""select ''::varchar as data_arquivo, ''::varchar as data_anterior, ''::varchar as codigo, 0::integer as ano,
                                0::double as d_empenhado, 0::double as d_pago, false as nova where false""")
    con.execute(f"copy ({' union all by name '.join(partes)}) to '{destino}' (format parquet, compression zstd)")
    return n


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    resumo = {"avisos": []}
    anterior = None
    if base_anterior and os.path.exists(os.path.join(base_anterior, "_coleta.json")):
        import json
        with open(os.path.join(base_anterior, "_coleta.json"), encoding="utf-8") as f:
            anterior = (json.load(f).get("resumo") or {})
    mod, tam = modificado_em()
    resumo["arquivo_modificado_em"] = mod
    if anterior and mod and anterior.get("arquivo_modificado_em") == mod and os.path.exists(os.path.join(base_anterior, "emendas.parquet")):
        for a in os.listdir(base_anterior):
            if a.endswith(".parquet"):
                shutil.copy(os.path.join(base_anterior, a), os.path.join(destino, a))
        log(f"  emendas: o arquivo do Portal não mudou desde {mod[:16].replace('T', ' ')}; vale o dado anterior")
        return {k: v for k, v in anterior.items() if k != "avisos"} | {"avisos": [], "sem_mudanca": True}

    tmp = os.path.join(destino, "_arquivo")
    zipf = os.path.join(tmp, "EmendasParlamentares.zip")
    baixar_arquivo(URL, zipf, tempo=600)
    resumo["arquivo_bytes"] = os.path.getsize(zipf)
    con = duckdb.connect()
    con.execute("set preserve_insertion_order=false")
    with zipfile.ZipFile(zipf) as z:
        nomes = set(z.namelist())
        faltam = [a for a in ARQ.values() if a not in nomes]
        if faltam:
            raise RuntimeError("tabelas ausentes no arquivo do Portal: " + ", ".join(faltam))
        for nome, arq in ARQ.items():
            z.extract(arq, tmp)
            n = _converter(con, os.path.join(tmp, arq), SQL[nome], os.path.join(destino, f"{nome}.parquet"))
            os.remove(os.path.join(tmp, arq))
            resumo[nome] = n
    p = os.path.join(destino, "emendas.parquet")
    por_ano = con.execute(f"select ano, count(*) from read_parquet('{p}') group by 1 order by 1").fetchall()
    resumo["por_ano"] = {str(a): n for a, n in por_ano}
    resumo["anos"] = [por_ano[0][0], por_ano[-1][0]] if por_ano else []
    resumo["codigos"] = con.execute(f"select count(distinct codigo) from read_parquet('{p}')").fetchone()[0]
    resumo["movimentos"] = _movimentos(con, p, base_anterior, mod or "", (anterior or {}).get("arquivo_modificado_em"),
                                       os.path.join(destino, "movimentos.parquet"))
    shutil.rmtree(tmp, ignore_errors=True)
    log(f"  emendas: {resumo['emendas']} linhas de {resumo['anos'][0]} a {resumo['anos'][-1]}, {resumo['codigos']} emendas com código, "
        f"{resumo['convenios']} convênios, {resumo['parcerias']} parcerias, {resumo['favorecidos']} pagamentos a favorecidos "
        f"(arquivo de {(mod or '?')[:16].replace('T', ' ')}; {resumo['movimentos']} emendas mudaram desde o arquivo anterior)")
    return resumo
