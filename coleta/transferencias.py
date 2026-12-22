"""Coletor dos recursos que a União transfere a estados, municípios e entidades: arquivos mensais do Portal da Transparência.

Serviço (página "Download de dados > Recursos transferidos", testado em 22/12/2026):
  https://portaldatransparencia.gov.br/download-de-dados/transferencias/AAAAMM
  redireciona para https://dadosabertos-download.cgu.gov.br/PortalDaTransparencia/saida/transferencias/AAAAMM_Transferencias.zip
  (um CSV de ~120 MB por mês). Mês não publicado responde 403.

São os pagamentos do mês, pela data de emissão da ordem bancária. O mês corrente entra parcial e o Portal corrige meses
passados.

Limite da CGU (medido nas máquinas do GitHub e da Vercel em 22/12/2026): com cerca de 30 pedidos em meio minuto, o
servidor passa a responder 405, e a recusa dura uns cinco minutos. Por isso a coleta respeita um ritmo:
  - um pedido por vez, no máximo 18 a cada cinco minutos e meio; a primeira leitura, de 48 arquivos, leva uns 12 minutos;
  - no 405, espera a recusa acabar sem pedir nada e volta com metade do ritmo; na terceira recusa, para;
  - depois da primeira vez, consulta o tamanho dos 4 meses mais novos todo dia e de um sétimo dos outros por dia, e só
    baixa o que mudou;
  - o que já veio fica em dados/base/_parcial_transferencias até a lista fechar, e a próxima rotina continua dali.
Nunca sai repasse pela metade: enquanto faltar mês, a fonte falha e vale o dado anterior.

Grava em dados/base/transferencias/:
  AAAAMM.parquet     soma por tipo, recebedor, município (código do Tesouro, SIAFI), função, ação e modalidade; sem nome de recebedor
  codigos.parquet    código SIAFI, UF e nome de cada município citado (a ligação com o IBGE é feita no tratamento)
"""
import datetime as dt
import json
import os
import shutil
import time
import urllib.error
import zipfile

import duckdb

from .arquivos import cabecalho, copiar_anterior, ler_portal, quando_mudou, reais, resumo_anterior, texto
from .http import FalhaDeColeta, baixar_arquivo, gravar_json, resta_do_prazo

URL = "https://dadosabertos-download.cgu.gov.br/PortalDaTransparencia/saida/transferencias/{}_Transferencias.zip"
MESES_RECENTES = 4      # conferidos todo dia; os anteriores, um sétimo por dia
PEDIDOS, JANELA = 18, 330   # no máximo 18 pedidos a cada 330 segundos
RECUSAS = 3
DIAS_PARCIAL = 7        # validade do que ficou guardado de uma leitura interrompida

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


class Ritmo:
    """Um pedido por vez à CGU, dentro do limite de pedidos. No 405, espera a recusa acabar e segue com metade do ritmo."""

    def __init__(self, log):
        self.log, self.pedidos, self.maximo, self.recusas = log, [], PEDIDOS, 0

    def _esperar(self, segundos):
        resta = resta_do_prazo(float("inf"))
        if segundos > resta - 60:
            raise FalhaDeColeta("o tempo desta rotina acabou antes do ritmo aceito pela CGU; a próxima continua")
        time.sleep(max(0, segundos))

    def pedir(self, fazer):
        """O resultado de fazer(), que faz um único pedido e deixa sair o HTTPError."""
        while True:
            if self.recusas >= RECUSAS:
                raise FalhaDeColeta("a CGU limitou as requisições (HTTP 405); a próxima rotina continua")
            agora = time.monotonic()
            self.pedidos = [t for t in self.pedidos if agora - t < JANELA]
            if len(self.pedidos) >= self.maximo:
                self._esperar(self.pedidos[-self.maximo] + JANELA - agora)
            self.pedidos.append(time.monotonic())
            try:
                return fazer()
            except urllib.error.HTTPError as e:
                if e.code != 405:
                    raise
                self.recusas += 1
                self.maximo = max(6, self.maximo // 2)
                self.log(f"  transferências: a CGU limitou as requisições (HTTP 405, recusa {self.recusas}) depois de {len(self.pedidos)} pedidos em {JANELA} s")
                if self.recusas < RECUSAS:
                    self._esperar(JANELA)
                    self.pedidos = []


def _ler_mes(zipf, tmp, saida):
    """Soma o arquivo do mês em `saida` (parquet); devolve (códigos de município, linhas, total em reais)."""
    con = duckdb.connect()
    con.execute("set preserve_insertion_order=false")
    with zipfile.ZipFile(zipf) as z:
        nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        z.extract(nome, tmp)
    csv = os.path.join(tmp, nome)
    ler_portal(con, csv)
    con.execute(f"create table t as {SQL}")
    con.execute(f"copy t to '{saida}' (format parquet, compression zstd)")
    cods = con.execute("""select distinct lpad(nullif(trim("CÓDIGO MUNICÍPIO SIAFI"), ''), 4, '0'), trim("UF"), trim("NOME MUNICÍPIO") from src
                          where nullif(trim("CÓDIGO MUNICÍPIO SIAFI"), '') is not null""").fetchall()
    n, total = con.execute("select sum(linhas), sum(valor) from t").fetchone()
    os.remove(csv)
    return cods, int(n), round(total, 2)


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    antes = resumo_anterior(base_anterior).get("arquivos") or {}
    meses = list(_meses(cfg.get("ano_inicial", 2023), hoje))
    parcial = os.path.join(os.path.dirname(os.path.abspath(base_anterior or destino)), "_parcial_transferencias")
    tmp = os.path.join(destino, "_arquivo")
    ritmo = Ritmo(log)
    arquivos, conferir, baixar, avisos, codigos = {}, [], [], [], set()
    for i, mes in enumerate(meses):
        if not (antes.get(mes) and copiar_anterior(base_anterior, destino, [f"{mes}.parquet"])):
            baixar.append(mes)
            continue
        arquivos[mes] = antes[mes]
        if i >= len(meses) - MESES_RECENTES or (hoje.toordinal() + i) % 7 == 0:
            conferir.append(mes)
    sem_resposta = []
    for mes in reversed(conferir):      # do mais novo para o mais antigo: se parar no meio, o que importa mais já foi visto
        try:
            tamanho = ritmo.pedir(lambda: cabecalho(URL.format(mes), tentativas=1, desiste=(405,)))[1]
        except Exception as e:
            sem_resposta.append((mes, e))
            continue
        if tamanho and tamanho != antes[mes].get("bytes"):
            baixar.append(mes)
    if sem_resposta and len(sem_resposta) == len(conferir):
        raise sem_resposta[0][1]
    if sem_resposta:
        avisos.append(f"{len(sem_resposta)} meses de repasses sem conferência hoje; vale o arquivo anterior")

    def um(mes):
        """Lê o mês e o deixa guardado em `parcial`. None se o Portal ainda não publicou o arquivo."""
        guardado, ficha = os.path.join(parcial, f"{mes}.parquet"), os.path.join(parcial, f"{mes}.json")
        if os.path.exists(ficha) and mes not in antes:
            with open(ficha, encoding="utf-8") as f:
                r = json.load(f)
            if 0 <= (hoje - dt.date.fromisoformat(r["lido_em"])).days <= DIAS_PARCIAL:
                return r | {"guardado": True}
        zipf, resposta = os.path.join(tmp, f"{mes}.zip"), {}
        try:
            tamanho = ritmo.pedir(lambda: baixar_arquivo(URL.format(mes), zipf, tentativas=3, tempo=300, desiste=(403, 404, 405), resposta=resposta))
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return None
            raise
        os.makedirs(parcial, exist_ok=True)
        cods, linhas, total = _ler_mes(zipf, tmp, guardado)
        os.remove(zipf)
        modificado = quando_mudou({k.lower(): v for k, v in resposta.items()}.get("last-modified"))
        r = {"lido_em": hoje.isoformat(), "codigos": cods, "arquivo": {"modificado_em": modificado, "bytes": tamanho, "linhas": linhas, "total": total}}
        gravar_json(ficha, r)
        return r

    ant = os.path.join(base_anterior or "", "codigos.parquet")
    if base_anterior and os.path.exists(ant):
        codigos.update(duckdb.connect().execute(f"select * from read_parquet('{ant}')").fetchall())
    erro, faltam, guardados, baixados = None, [], 0, 0
    for mes in baixar:
        try:
            r = um(mes)
        except Exception as e:
            if mes in arquivos:         # o tamanho antigo continua anotado e a próxima rotina tenta de novo
                avisos.append(f"{mes[4:]}/{mes[:4]}: o arquivo novo não veio; vale o anterior")
            else:
                erro = erro or e
            continue
        if r is None:
            faltam.append(mes)
            continue
        if r.get("guardado"):
            guardados += 1
        else:
            baixados += 1
        shutil.copy(os.path.join(parcial, f"{mes}.parquet"), os.path.join(destino, f"{mes}.parquet"))
        codigos.update(tuple(c) for c in r["codigos"])
        arquivos[mes] = r["arquivo"]
    if erro:
        raise FalhaDeColeta(f"{len(arquivos)} de {len(meses)} meses de repasses lidos: {erro}")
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
    resumo = {"arquivos": arquivos, "meses": [min(arquivos), ultimo], "baixados": baixados, "codigos": len({c[0] for c in codigos}),
              "linhas": sum(a["linhas"] for a in arquivos.values()), "arquivo_modificado_em": arquivos[ultimo]["modificado_em"], "avisos": avisos}
    log(f"  transferências: {len(arquivos)} meses, de {resumo['meses'][0]} a {ultimo} ({len(conferir)} conferidos, {baixados} baixados agora"
        + (f" e {guardados} da leitura interrompida" if guardados else "") + f"), {resumo['linhas']} pagamentos, {resumo['codigos']} códigos de município")
    return resumo
