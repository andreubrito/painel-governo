"""O que os coletores de arquivo têm em comum: data de modificação sem baixar, reaproveitar o dado anterior e ler os
CSV do Portal da Transparência com aspas soltas no meio do texto."""
import datetime as dt
import email.utils
import io
import json
import os
import shutil
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
import zlib

from .http import AGENTE, FalhaDeColeta, _contexto, _restante, em_paralelo

BRASILIA = dt.timezone(dt.timedelta(hours=-3))


def quando_mudou(last_modified):
    """A data do cabeçalho Last-Modified, em Brasília; None se o servidor não informa."""
    return email.utils.parsedate_to_datetime(last_modified).astimezone(BRASILIA).isoformat(timespec="seconds") if last_modified else None


def cabecalho(url, tentativas=4, tempo=60, desiste=()):
    """(data de modificação em Brasília, bytes) do arquivo no servidor, sem baixar. (None, None) se ele não existe (403 e 404).

    `desiste`: códigos HTTP em que não se insiste; o erro sai como urllib.error.HTTPError."""
    ultimo = None
    for n in range(tentativas):
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(req, timeout=tempo, context=_contexto()) as r:
                lm, tam = r.headers.get("Last-Modified"), r.headers.get("Content-Length")
            return quando_mudou(lm), int(tam) if tam else None
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return None, None
            if e.code in desiste:
                raise
            ultimo = f"HTTP {e.code}"
        except Exception as e:
            ultimo = f"{type(e).__name__}: {e}"
        time.sleep(2 ** n)
    raise FalhaDeColeta(f"{url}: {ultimo}")


class OutraVersao(FalhaDeColeta):
    """O servidor entregou um pedaço de outra versão do arquivo."""


class _Remoto(io.RawIOBase):
    """Arquivo no servidor lido aos pedaços (HTTP Range), para tirar de um .zip só o que interessa.

    Quando o TSE troca um arquivo, por algumas horas os servidores dele entregam ora a versão velha, ora a nova (visto em
    23/12/2026 com consulta_cand_2000.zip): pedaço de tamanho total diferente é de outra versão e é pedido de novo.
    O TSE também às vezes ignora o pedaço pedido e manda o arquivo todo (HTTP 200; visto em 23/12/2026). Na segunda vez seguida o painel
    aceita: grava num arquivo temporário, que some no fim, e passa a ler dele."""

    INTEIRO_ATE = 1 << 30

    def __init__(self, url, tamanho):
        self.url, self.tamanho, self.pos, self.copia = url, tamanho, 0, None

    def readable(self):
        return True

    def seekable(self):
        return True

    def seek(self, pos, de=0):
        self.pos = max(0, pos + (0 if de == 0 else self.pos if de == 1 else self.tamanho))
        return self.pos

    def tell(self):
        return self.pos

    def _da_copia(self, b, ate):
        self.copia.seek(self.pos)
        d = self.copia.read(ate - self.pos + 1)
        b[:len(d)] = d
        self.pos += len(d)
        return len(d)

    def readinto(self, b):
        if not len(b) or self.pos >= self.tamanho:
            return 0
        ate, ultimo, falhas, outra = min(self.pos + len(b), self.tamanho) - 1, None, 0, False
        if self.copia:
            return self._da_copia(b, ate)
        for n in range(10):
            resta = _restante(self.url, ultimo)
            try:
                req = urllib.request.Request(self.url, headers={"User-Agent": AGENTE, "Range": f"bytes={self.pos}-{ate}"})
                with urllib.request.urlopen(req, timeout=min(120, max(5, resta)), context=_contexto()) as r:
                    if r.status == 200 and falhas and self.tamanho <= self.INTEIRO_ATE:
                        copia = tempfile.TemporaryFile()
                        while pedaco := r.read(1 << 20):
                            copia.write(pedaco)
                            _restante(self.url, "arquivo inteiro")
                        if copia.tell() != self.tamanho:
                            raise FalhaDeColeta(f"arquivo inteiro incompleto: {copia.tell()} de {self.tamanho} bytes")
                        self.copia = copia
                        return self._da_copia(b, ate)
                    if r.status != 206:
                        raise FalhaDeColeta(f"o servidor não entrega o arquivo em partes (HTTP {r.status})")
                    veio, _, total = (r.headers.get("Content-Range") or "").partition("/")
                    if total.isdigit() and int(total) != self.tamanho:
                        raise OutraVersao(f"arquivo de {total} bytes no lugar do de {self.tamanho}")
                    veio = veio.split()[-1:]
                    d = r.read()
                if veio and veio[0] != f"{self.pos}-{ate}":
                    raise FalhaDeColeta(f"parte trocada: pedido {self.pos}-{ate}, veio {veio[0]}")
                if len(d) != ate - self.pos + 1:
                    raise FalhaDeColeta(f"parte incompleta: {len(d)} bytes")
                b[:len(d)] = d
                self.pos += len(d)
                return len(d)
            except Exception as e:
                ultimo = f"{type(e).__name__}: {e}"
                outra = isinstance(e, OutraVersao)
                falhas += not outra
                if falhas == 4:
                    break
                time.sleep(min(1 if outra else 2 ** falhas, max(0, _restante(self.url, ultimo))))
        raise (OutraVersao if outra else FalhaDeColeta)(f"{self.url}: {ultimo}")


def extrair_do_zip(url, destino, nomes, trabalhadores=4, parte=8 << 20):
    """Baixa só os membros pedidos de um .zip remoto e os grava descompactados em `destino`, conferindo o CRC de cada um."""
    tamanho = cabecalho(url)[1]
    if not tamanho:
        raise FalhaDeColeta(f"{url}: arquivo não encontrado")
    os.makedirs(destino, exist_ok=True)

    def abrir(tentativa):
        # O tamanho é relido a cada nova tentativa: se veio de outra versão do arquivo, insistir com ele não adianta.
        return zipfile.ZipFile(io.BufferedReader(_Remoto(url, (tentativa and cabecalho(url)[1]) or tamanho), parte))

    def um(nome):
        for tentativa in range(4):   # o servidor às vezes devolve um pedaço trocado: a leitura recomeça do zero
            try:
                with abrir(tentativa) as z:
                    return z.extract(nome, destino)
            except (zipfile.BadZipFile, zlib.error, EOFError, OutraVersao) as e:
                if tentativa == 3:
                    raise FalhaDeColeta(f"{url}: {type(e).__name__}: {e}")
                time.sleep(3 * (tentativa + 1))
    saida = {}
    for nome, r in em_paralelo(um, nomes, trabalhadores):
        if isinstance(r, Exception):
            raise r
        saida[nome] = r
    return saida


class _ComFim(_Remoto):
    """O mesmo arquivo com o último megabyte já na memória. O índice de um .zip fica no fim: assim ele sai num pedido só, e não em três."""

    def __init__(self, url, tamanho, fim=1 << 20):
        super().__init__(url, tamanho)
        self.fim, self.corte = None, self.seek(-fim, 2)
        self.fim = self.read(fim)

    def readinto(self, b):
        if self.fim is None or self.pos < self.corte:
            return super().readinto(b)
        d = self.fim[self.pos - self.corte:][:len(b)]
        b[:len(d)] = d
        self.pos += len(d)
        return len(d)


def indice_do_zip(url, tamanho):
    """O que há num .zip do servidor, sem baixá-lo: {nome: ZipInfo}. O CRC de cada arquivo diz se ele mudou desde a última leitura."""
    with zipfile.ZipFile(_ComFim(url, tamanho)) as z:
        return {i.filename: i for i in z.infolist()}


def baixar_membro(url, info, destino, tentativas=4, tempo=300):
    """Um arquivo só de um .zip do servidor, num pedido só: a CGU limita os pedidos, e extrair_do_zip faz um a cada 8 MB."""
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    ate, ultimo = info.header_offset + info.compress_size + 30 + 4096, None      # a folga cobre o nome e os campos extras do cabeçalho
    for n in range(tentativas):
        resta = _restante(url, ultimo)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Range": f"bytes={info.header_offset}-{ate}"})
            with urllib.request.urlopen(req, timeout=min(tempo, max(5, resta)), context=_contexto()) as r, open(destino, "wb") as f:
                if r.status != 206:
                    raise FalhaDeColeta(f"o servidor não entrega o arquivo em partes (HTTP {r.status})")
                cab = r.read(30)
                if cab[:4] != b"PK\x03\x04":
                    raise FalhaDeColeta("o arquivo mudou no servidor durante a leitura")
                r.read(int.from_bytes(cab[26:28], "little") + int.from_bytes(cab[28:30], "little"))
                falta, crc = info.compress_size, 0
                solta = zlib.decompressobj(-15) if info.compress_type == zipfile.ZIP_DEFLATED else None
                while falta and (pedaco := r.read(min(falta, 1 << 20))):
                    falta -= len(pedaco)
                    d = solta.decompress(pedaco) if solta else pedaco
                    crc = zlib.crc32(d, crc)
                    f.write(d)
                d = solta.flush() if solta else b""
                f.write(d)
                if falta or zlib.crc32(d, crc) != info.CRC:
                    raise FalhaDeColeta("arquivo incompleto ou trocado")
            return destino
        except Exception as e:
            ultimo = f"{type(e).__name__}: {e}"
            time.sleep(min(2 * 2 ** n, max(0, _restante(url, ultimo))))
    raise FalhaDeColeta(f"{url} ({info.filename}): {ultimo}")


def resumo_anterior(base_anterior):
    """O resumo da última coleta validada desta fonte, ou {}."""
    p = os.path.join(base_anterior or "", "_coleta.json")
    if not base_anterior or not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        c = json.load(f)
    return c.get("resumo") or {}


def dias_desde(quando, hoje=None):
    """Dias inteiros desde uma data ISO; um número enorme se não há data."""
    try:
        return ((hoje or dt.datetime.now(BRASILIA).date()) - dt.date.fromisoformat((quando or "")[:10])).days
    except ValueError:
        return 10 ** 6


def copiar_anterior(base_anterior, destino, nomes=None):
    """Copia os arquivos do dado anterior. Devolve False se faltar algum dos pedidos."""
    if not base_anterior or not os.path.isdir(base_anterior):
        return False
    nomes = nomes or [a for a in os.listdir(base_anterior) if a != "_coleta.json"]
    if not nomes or any(not os.path.exists(os.path.join(base_anterior, a)) for a in nomes):
        return False
    os.makedirs(destino, exist_ok=True)
    for a in nomes:
        shutil.copy(os.path.join(base_anterior, a), os.path.join(destino, a))
    return True


def ler_portal(con, csv, visao="src"):
    """Cria a visão `visao` com um CSV do Portal da Transparência (latin-1, ";").

    Alguns arquivos têm aspas soltas dentro do texto, o que quebra a leitura comum. Todos os campos vêm entre aspas, então
    a separação é por `";"` inteiro, e as aspas que sobram na primeira e na última coluna saem depois. Campo vazio vira nulo.
    """
    with open(csv, encoding="latin-1") as f:
        nomes = [x.strip().strip('"') for x in f.readline().rstrip("\r\n").split('";"')]
    lista = ", ".join("'" + n.replace("'", "''") + "'" for n in nomes)
    ult, pri = nomes[-1], nomes[0]
    con.execute(f"""create or replace temp view {visao} as
        select * replace (ltrim("{pri}", '"') as "{pri}", rtrim("{ult}", '"\r') as "{ult}")
        from read_csv('{csv}', delim='";"', header=false, skip=1, all_varchar=true, quote='', escape='',
                      encoding='latin-1', names=[{lista}])""")
    return nomes


def reais(col):
    """Expressão SQL: valor "1.234,56" como número; o que não é número vira 0."""
    return f"""coalesce(try_cast(replace(replace(nullif(trim("{col}"), ''), '.', ''), ',', '.') as double), 0)"""


def texto(col):
    """Expressão SQL: texto limpo; os vazios da fonte viram nulo."""
    return f"""nullif(nullif(nullif(nullif(trim("{col}"), ''), 'Sem informação'), 'S/I'), '-1')"""
