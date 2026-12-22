"""Coletor dos recursos que a União transfere a estados, municípios e entidades: arquivos mensais do Portal da Transparência.

Serviço (página "Download de dados > Recursos transferidos", testado em 22/12/2026):
  https://portaldatransparencia.gov.br/download-de-dados/transferencias/AAAAMM
  redireciona para https://dadosabertos-download.cgu.gov.br/PortalDaTransparencia/saida/transferencias/AAAAMM_Transferencias.zip
  (um CSV de ~120 MB por mês). São 48 meses: o coletor usa o servidor de arquivos direto, para não pesar na página do Portal,
  que passa a recusar pedidos (HTTP 405) depois de algumas dezenas seguidas. Mês não publicado responde 403.

São os pagamentos do mês, pela data de emissão da ordem bancária. O mês corrente entra parcial e o Portal corrige meses
passados, por isso a rotina consulta o cabeçalho de todos os arquivos e baixa de novo só o que mudou de tamanho.

Grava em dados/base/transferencias/:
  AAAAMM.parquet     soma por tipo, recebedor, município (código do Tesouro, SIAFI), função, ação e modalidade; sem nome de recebedor
  codigos.parquet    código SIAFI, UF e nome de cada município citado (a ligação com o IBGE é feita no tratamento)
"""
import datetime as dt
import os
import shutil
import zipfile

import duckdb

from .arquivos import cabecalho, copiar_anterior, ler_portal, reais, resumo_anterior, texto
from .http import baixar_arquivo, em_paralelo

URL = "https://dadosabertos-download.cgu.gov.br/PortalDaTransparencia/saida/transferencias/{}_Transferencias.zip"

SQL = f"""
    select {texto('TIPO TRANSFERÊNCIA')} as tipo, {texto('TIPO FAVORECIDO')} as recebedor, {texto('UF')} as uf,
           lpad({texto('CÓDIGO MUNICÍPIO SIAFI')}, 4, '0') as siafi, {texto('NOME FUNÇÃO')} as funcao,
           {texto('AÇÃO')} as acao, {texto('NOME AÇÃO')} as nome_acao, {texto('LINGUAGEM CIDADÃ')} as popular,
           {texto('CÓDIGO MODALIDADE APLICAÇÃO DESPESA')} as modalidade, sum({reais('VALOR TRANSFERIDO')}) as valor, count(*) as linhas
    from src group by all"""


def _meses(desde, hoje):
    a, m = desde, 1
    while (a, m) <= (hoje.year, hoje.month):
        yield f"{a}{m:02d}"
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    antes = resumo_anterior(base_anterior).get("arquivos") or {}
    meses = list(_meses(cfg.get("ano_inicial", 2023), hoje))
    arquivos, baixar, faltam = {}, [], []
    for mes, r in em_paralelo(lambda x: cabecalho(URL.format(x)), meses, 6):
        if isinstance(r, Exception):
            raise r
        if r[1] is None:      # o Portal ainda não publicou o mês
            faltam.append(mes)
            continue
        arquivos[mes] = {"modificado_em": r[0], "bytes": r[1]}
        a = antes.get(mes) or {}
        if a.get("bytes") == r[1] and copiar_anterior(base_anterior, destino, [f"{mes}.parquet"]):
            arquivos[mes].update(linhas=a.get("linhas"), total=a.get("total"))
        else:
            baixar.append(mes)
    if [x for x in faltam if x < meses[-1]]:
        raise RuntimeError("meses sem arquivo no Portal: " + ", ".join(x for x in faltam if x < meses[-1]))
    tmp = os.path.join(destino, "_arquivo")

    def um(mes):
        zipf = os.path.join(tmp, f"{mes}.zip")
        baixar_arquivo(URL.format(mes), zipf, tempo=300)
        con = duckdb.connect()
        con.execute("set threads=2; set preserve_insertion_order=false")
        with zipfile.ZipFile(zipf) as z:
            nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
            z.extract(nome, tmp)
        csv = os.path.join(tmp, nome)
        ler_portal(con, csv)
        con.execute(f"create table t as {SQL}")
        con.execute(f"copy t to '{destino}/{mes}.parquet' (format parquet, compression zstd)")
        cods = con.execute("""select distinct lpad(nullif(trim("CÓDIGO MUNICÍPIO SIAFI"), ''), 4, '0'), trim("UF"), trim("NOME MUNICÍPIO") from src
                              where nullif(trim("CÓDIGO MUNICÍPIO SIAFI"), '') is not null""").fetchall()
        n, total = con.execute("select sum(linhas), sum(valor) from t").fetchone()
        os.remove(csv)
        os.remove(zipf)
        return cods, int(n), round(total, 2)

    codigos = set()
    ant = os.path.join(base_anterior or "", "codigos.parquet")
    if base_anterior and os.path.exists(ant):
        codigos.update(duckdb.connect().execute(f"select * from read_parquet('{ant}')").fetchall())
    avisos = []
    for mes, r in em_paralelo(um, baixar, 3):
        if isinstance(r, Exception):
            if not (antes.get(mes) and copiar_anterior(base_anterior, destino, [f"{mes}.parquet"])):
                raise r
            arquivos[mes] = antes[mes]      # vale o mês como estava; o tamanho antigo faz a próxima rotina tentar de novo
            avisos.append(f"{mes[4:]}/{mes[:4]}: o arquivo novo não veio; vale o anterior")
            continue
        codigos.update(r[0])
        arquivos[mes].update(linhas=r[1], total=r[2])
    shutil.rmtree(tmp, ignore_errors=True)
    con = duckdb.connect()
    con.execute("create table c(siafi varchar, uf varchar, nome varchar)")
    if codigos:
        con.executemany("insert into c values (?, ?, ?)", sorted(codigos))
    con.execute(f"copy c to '{destino}/codigos.parquet' (format parquet, compression zstd)")
    ultimo = max(arquivos)
    resumo = {"arquivos": arquivos, "meses": [min(arquivos), ultimo], "baixados": len(baixar), "codigos": len({c[0] for c in codigos}),
              "linhas": sum(a["linhas"] for a in arquivos.values()), "arquivo_modificado_em": arquivos[ultimo]["modificado_em"], "avisos": avisos}
    log(f"  transferências: {len(arquivos)} meses, de {resumo['meses'][0]} a {ultimo} ({len(baixar)} baixados agora), "
        f"{resumo['linhas']} pagamentos, {resumo['codigos']} códigos de município")
    return resumo
