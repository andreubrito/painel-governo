"""Coletor dos documentos de despesa das emendas (empenhos e pagamentos), um arquivo por ano, do Portal da Transparência.

Serviço (página "Download de dados > Emendas parlamentares por Documentos de Despesa", testado em 22/12/2026):
  https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares-documentos/AAAA
  redireciona para dadosabertos-download.cgu.gov.br/.../AAAA_EmendasParlamentaresPorDocumento.zip (15 MB; CSV de ~370 MB)

É a única fonte aberta que diz, para cada nota de empenho de emenda, o município em que o recurso é aplicado. O arquivo
principal das emendas (coleta/emendas.py) só traz município em 16% das linhas.

O que o arquivo não faz: descontar anulações de empenho. Uma nota anulada e refeita aparece duas vezes, e a soma das notas
passa um pouco do empenhado do ano no arquivo principal. A validação mede essa diferença e a página a mostra.

Grava em dados/base/empenhos/AAAA.parquet, uma linha por documento de empenho ou pagamento. Pessoa física vira
"Pessoa física", sem nome nem CPF; as liquidações ficam de fora (vêm sem valor no arquivo).
"""
import datetime as dt
import os
import shutil
import zipfile

import duckdb

from .arquivos import cabecalho, copiar_anterior, ler_portal, reais, resumo_anterior, texto
from .http import baixar_arquivo, em_paralelo

URL = "https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares-documentos/{}"

SQL = f"""
    select {texto('Código da Emenda')} as codigo, try_cast("Ano da Emenda" as integer) as ano_emenda,
           {texto('Código do Autor da Emenda')} as cod_autor, {texto('Nome do Autor da Emenda')} as autor, {texto('Tipo de Emenda')} as tipo,
           try_strptime("Data Documento", '%d/%m/%Y')::date as data, {texto('Código Documento')} as documento,
           lower(left("Fase da despesa", 3)) as fase,
           {texto('Localidade de aplicação do recurso')} as localidade, {texto('Código IBGE do município de aplicação do recurso')} as ibge,
           {texto('UF de aplicação do recurso')} as uf,
           case when "Tipo Favorecido" = 'Pessoa Jurídica' then {texto('Código favorecido')} end as cnpj,
           case when "Tipo Favorecido" like 'Pessoa F%' then 'Pessoa física' else {texto('Favorecido')} end as favorecido,
           {texto('Código Modalidade Aplicação Despesa')} as modalidade, {texto('Órgão Superior')} as orgao, {texto('Função')} as funcao,
           {texto('Ação')} as acao, {reais('Valor Empenhado')} as empenhado, {reais('Valor Pago')} as pago
    from src where "Fase da despesa" in ('Empenho', 'Pagamento')"""


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    antes = resumo_anterior(base_anterior).get("arquivos") or {}
    anos = [str(a) for a in range(cfg.get("ano_inicial", 2023), hoje.year + 1)]
    arquivos, baixar = {}, []
    for ano, r in em_paralelo(lambda x: cabecalho(URL.format(x)), anos, 4):
        if isinstance(r, Exception):
            raise r
        if r[1] is None:
            if ano == str(hoje.year) and hoje.month <= 2:   # o arquivo do ano novo demora a aparecer
                continue
            raise RuntimeError(f"o Portal não tem o arquivo de {ano}")
        a = antes.get(ano) or {}
        arquivos[ano] = {"modificado_em": r[0], "bytes": r[1]}
        if a.get("modificado_em") == r[0] and a.get("bytes") == r[1] and copiar_anterior(base_anterior, destino, [f"{ano}.parquet"]):
            arquivos[ano] = a
        else:
            baixar.append(ano)
    tmp = os.path.join(destino, "_arquivo")

    def um(ano):
        zipf = os.path.join(tmp, f"{ano}.zip")
        baixar_arquivo(URL.format(ano), zipf, tempo=300)
        with zipfile.ZipFile(zipf) as z:
            nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
            z.extract(nome, tmp)
        con = duckdb.connect()
        con.execute("set threads=2; set preserve_insertion_order=false")
        ler_portal(con, os.path.join(tmp, nome))
        con.execute(f"copy ({SQL}) to '{destino}/{ano}.parquet' (format parquet, compression zstd)")
        r = con.execute(f"""select count(*) filter (fase = 'emp'), count(*) filter (fase = 'pag'), sum(empenhado), sum(pago),
                                   sum(empenhado) filter (ibge is not null), max(data)::varchar, count(*) filter (data is null)
                            from read_parquet('{destino}/{ano}.parquet')""").fetchone()
        os.remove(os.path.join(tmp, nome))
        return dict(zip(("empenhos", "pagamentos", "empenhado", "pago", "empenhado_municipio", "ate", "sem_data"), r))

    for ano, r in em_paralelo(um, baixar, 2):
        if isinstance(r, Exception):
            raise r
        arquivos[ano].update(r)
    shutil.rmtree(tmp, ignore_errors=True)
    ultimo = max(arquivos)
    resumo = {"arquivos": arquivos, "baixados": len(baixar), "empenhos": sum(a["empenhos"] for a in arquivos.values()),
              "ate": arquivos[ultimo]["ate"], "arquivo_modificado_em": arquivos[ultimo]["modificado_em"], "avisos": []}
    log(f"  empenhos: {resumo['empenhos']} notas de empenho de emendas de {min(arquivos)} a {ultimo} ({len(baixar)} arquivos baixados agora), "
        f"até {resumo['ate']}; {100 * arquivos[ultimo]['empenhado_municipio'] / max(arquivos[ultimo]['empenhado'], 1):.0f}% do valor de {ultimo} com município")
    return resumo
