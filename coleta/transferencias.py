"""Coletor dos recursos que a União transfere a estados, municípios e entidades: arquivos mensais do Portal da Transparência.

Serviço (página "Download de dados > Recursos transferidos", testado em 22/12/2026):
  https://portaldatransparencia.gov.br/download-de-dados/transferencias/AAAAMM
  redireciona para https://dadosabertos-download.cgu.gov.br/PortalDaTransparencia/saida/transferencias/AAAAMM_Transferencias.zip
  (um CSV de ~120 MB por mês). Mês não publicado responde 403.

São os pagamentos do mês, pela data de emissão da ordem bancária. O mês corrente entra parcial e o Portal corrige meses
passados.

Limite da CGU: depois de umas 70 a 80 requisições em cinco minutos, o servidor passa a responder 405 por alguns minutos
(medido nos testes do GitHub em 22/12/2026). Por isso a coleta pede pouco e não insiste:
  - vai direto ao arquivo, sem passar pela página do Portal, e na primeira vez não consulta o cabeçalho antes de baixar;
  - depois, consulta todo dia só os últimos 13 meses e, dos mais antigos, um sétimo por dia; baixa o que mudou de tamanho;
  - no primeiro 405, para. O que já veio fica guardado para a segunda tentativa da mesma rotina.

Grava em dados/base/transferencias/:
  AAAAMM.parquet     soma por tipo, recebedor, município (código do Tesouro, SIAFI), função, ação e modalidade; sem nome de recebedor
  codigos.parquet    código SIAFI, UF e nome de cada município citado (a ligação com o IBGE é feita no tratamento)
"""
import datetime as dt
import json
import os
import shutil
import threading
import time
import urllib.error
import zipfile

import duckdb

from .arquivos import cabecalho, copiar_anterior, ler_portal, quando_mudou, reais, resumo_anterior, texto
from .http import FalhaDeColeta, baixar_arquivo, em_paralelo, gravar_json

URL = "https://dadosabertos-download.cgu.gov.br/PortalDaTransparencia/saida/transferencias/{}_Transferencias.zip"
MESES_RECENTES = 13     # conferidos todo dia; os anteriores, um sétimo por dia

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
    parcial = os.path.join(os.path.dirname(os.path.abspath(destino)), "_parcial_transferencias")
    arquivos, conferir, baixar, faltam, avisos, codigos = {}, [], [], [], [], set()
    for i, mes in enumerate(meses):
        if not (antes.get(mes) and copiar_anterior(base_anterior, destino, [f"{mes}.parquet"])):
            baixar.append(mes)
            continue
        arquivos[mes] = antes[mes]
        if i >= len(meses) - MESES_RECENTES or (hoje.toordinal() + i) % 7 == 0:
            conferir.append(mes)
    respostas = em_paralelo(lambda x: cabecalho(URL.format(x), tentativas=2), conferir, 4)
    sem_resposta = [mes for mes, r in respostas if isinstance(r, Exception)]
    if sem_resposta and len(sem_resposta) == len(conferir):
        raise next(r for _, r in respostas)
    if sem_resposta:
        avisos.append(f"{len(sem_resposta)} meses de repasses sem conferência hoje; vale o arquivo anterior")
    for mes, r in respostas:
        if mes not in sem_resposta and r[1] and r[1] != antes[mes].get("bytes"):
            baixar.append(mes)
    tmp = os.path.join(destino, "_arquivo")
    recusado = threading.Event()        # a CGU pediu para parar: nenhum pedido novo sai

    def um(mes):
        guardado, ficha = os.path.join(parcial, f"{mes}.parquet"), os.path.join(parcial, f"{mes}.json")
        if os.path.exists(ficha) and time.time() - os.path.getmtime(ficha) < 7200:     # veio na tentativa anterior desta rotina
            shutil.copy(guardado, os.path.join(destino, f"{mes}.parquet"))
            with open(ficha, encoding="utf-8") as f:
                return json.load(f)
        if recusado.is_set():
            raise FalhaDeColeta(f"{mes}: não pedido, porque a CGU limitou as requisições (HTTP 405)")
        zipf, resposta = os.path.join(tmp, f"{mes}.zip"), {}
        try:
            tamanho = baixar_arquivo(URL.format(mes), zipf, tempo=300, desiste=(403, 404, 405), resposta=resposta)
        except urllib.error.HTTPError as e:
            if e.code == 405:
                recusado.set()
                raise FalhaDeColeta(f"{mes}: a CGU limitou as requisições (HTTP 405)") from e
            return None                 # o Portal ainda não publicou o mês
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
        r = {"codigos": cods, "arquivo": {"modificado_em": quando_mudou({k.lower(): v for k, v in resposta.items()}.get("last-modified")), "bytes": tamanho,
                                          "linhas": int(n), "total": round(total, 2)}}
        os.makedirs(parcial, exist_ok=True)
        shutil.copy(os.path.join(destino, f"{mes}.parquet"), guardado)
        gravar_json(ficha, r)
        return r

    ant = os.path.join(base_anterior or "", "codigos.parquet")
    if base_anterior and os.path.exists(ant):
        codigos.update(duckdb.connect().execute(f"select * from read_parquet('{ant}')").fetchall())
    erro = None
    for mes, r in em_paralelo(um, baixar, 3):
        if isinstance(r, Exception):
            if antes.get(mes) and copiar_anterior(base_anterior, destino, [f"{mes}.parquet"]):
                avisos.append(f"{mes[4:]}/{mes[:4]}: o arquivo novo não veio; vale o anterior")     # o tamanho antigo faz a próxima rotina tentar de novo
            else:
                erro = erro or r
        elif r is None:
            faltam.append(mes)
        else:
            codigos.update(tuple(c) for c in r["codigos"])
            arquivos[mes] = r["arquivo"]
    if erro:
        raise FalhaDeColeta(f"{len(arquivos)} de {len(meses)} meses de repasses lidos; {erro}")
    if [x for x in faltam if x < meses[-1]]:
        raise RuntimeError("meses sem arquivo no Portal: " + ", ".join(sorted(x for x in faltam if x < meses[-1])))
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(parcial, ignore_errors=True)
    con = duckdb.connect()
    con.execute("create table c(siafi varchar, uf varchar, nome varchar)")
    if codigos:
        con.executemany("insert into c values (?, ?, ?)", sorted(codigos))
    con.execute(f"copy c to '{destino}/codigos.parquet' (format parquet, compression zstd)")
    arquivos = dict(sorted(arquivos.items()))
    ultimo = max(arquivos)
    resumo = {"arquivos": arquivos, "meses": [min(arquivos), ultimo], "baixados": len(baixar) - len(faltam), "codigos": len({c[0] for c in codigos}),
              "linhas": sum(a["linhas"] for a in arquivos.values()), "arquivo_modificado_em": arquivos[ultimo]["modificado_em"], "avisos": avisos}
    log(f"  transferências: {len(arquivos)} meses, de {resumo['meses'][0]} a {ultimo} ({len(conferir)} conferidos e {resumo['baixados']} baixados agora), "
        f"{resumo['linhas']} pagamentos, {resumo['codigos']} códigos de município")
    return resumo
