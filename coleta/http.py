"""Acesso HTTP com espera e nova tentativa, só com a biblioteca padrão."""
import collections
import gzip
import http.client
import json
import os
import re
import shutil
import ssl
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

AGENTE = "PainelDeGoverno/0.1 (coleta de dados abertos; uso institucional)"
_CTX = None


def _contexto():
    global _CTX
    if _CTX is None:
        cafile = os.environ.get("SSL_CERT_FILE") or os.environ.get("REQUESTS_CA_BUNDLE")
        _CTX = ssl.create_default_context(cafile=cafile) if cafile and os.path.exists(cafile) else ssl.create_default_context()
    return _CTX


class FalhaDeColeta(Exception):
    pass


def porque(erros):
    """O motivo mais comum entre as falhas de uma fonte lida em muitos pedidos, com o endereço de um deles.

    Vai no fim da mensagem da falha: a Saúde dos dados diz o que houve com o servidor, e não só quantos pedidos ficaram sem resposta.
    """
    textos = [e if isinstance(e, str) else str(e) if isinstance(e, FalhaDeColeta) else f"{type(e).__name__}: {e}" for e in erros]
    if not textos:
        return "motivo sem registro"
    comum = collections.Counter(re.sub(r"^https?:\S+: ", "", t) for t in textos).most_common(1)[0][0]
    return next(t for t in textos if t.endswith(comum))[:300]


# Prazo da fonte em coleta: um serviço que para de responder não pode prender a rotina inteira.
# Passado o prazo, nenhuma requisição nova sai e a fonte é dada como falha (vale o dado anterior).
_PRAZO = {"fim": None, "esgotado": False}


def definir_prazo(segundos):
    """Começa (segundos) ou encerra (None) o prazo da fonte em coleta."""
    _PRAZO["fim"] = None if segundos is None else time.time() + segundos
    _PRAZO["esgotado"] = False


def resta_do_prazo(padrao=None):
    """Segundos que faltam para o prazo da fonte, sem interromper nada. Sem prazo definido, devolve `padrao`."""
    return padrao if _PRAZO["fim"] is None else _PRAZO["fim"] - time.time()


def prazo_esgotado():
    return _PRAZO["esgotado"]


def _restante(url, ultimo):
    """Segundos que restam no prazo; passado o prazo, interrompe a requisição."""
    if _PRAZO["fim"] is None:
        return float("inf")
    resta = _PRAZO["fim"] - time.time()
    if resta <= 0:
        _PRAZO["esgotado"] = True
        raise FalhaDeColeta(f"{url}: prazo da fonte esgotado" + (f" (último erro: {ultimo})" if ultimo else ""))
    return resta


def baixar(url, tentativas=6, espera=2.0, tempo=90, aceita=(200,), cabecalhos=None):
    """Devolve os bytes da resposta. Tenta de novo em erro de rede ou 5xx/429."""
    ultimo = None
    compacta = "gzip"
    for n in range(tentativas):
        resta = _restante(url, ultimo)
        req = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept": "application/json", "Accept-Encoding": compacta, **(cabecalhos or {})})
        try:
            with urllib.request.urlopen(req, timeout=min(tempo, max(5, resta)), context=_contexto()) as r:
                corpo = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    corpo = gzip.decompress(corpo)
                if r.status not in aceita:
                    raise FalhaDeColeta(f"{url}: HTTP {r.status}")
                return corpo
        except urllib.error.HTTPError as e:
            ultimo = f"HTTP {e.code}"
            if e.code < 500 and e.code != 429:
                # o nosso site, quando fechado, só abre para as tarefas com a chave de leitura (CONTEXTO.md, "Login")
                raise FalhaDeColeta(f"{url}: {ultimo}" + (" (pede entrada; se é o próprio site, falta a chave de leitura no ambiente do Claude)" if e.code == 401 else "")) from e
            if e.code == 429:  # limite de requisições: espera o que o serviço pedir (Retry-After), no mínimo 5 s
                try:
                    pausa = max(5.0, float(e.headers.get("Retry-After") or 0))
                except ValueError:
                    pausa = 5.0
                print(f"  aviso: limite de requisições (429) em {url[:140]}; nova tentativa em {pausa:.0f} s", file=sys.stderr, flush=True)
                time.sleep(min(min(pausa, 60) + espera * n, max(0, _restante(url, ultimo))))
                continue
        except Exception as e:  # rede, tempo esgotado, TLS
            ultimo = f"{type(e).__name__}: {e}"
            if isinstance(e, http.client.IncompleteRead):
                # o serviço de vetos do Senado corta a resposta compactada (26/11/2026); sem compactação ela vem inteira
                compacta = "identity"
        print(f"  aviso: tentativa {n + 1} de {tentativas} falhou em {url[:140]}: {ultimo}", file=sys.stderr, flush=True)
        if n + 1 < tentativas:
            time.sleep(min(espera * (2 ** n), max(0, _restante(url, ultimo))))
    raise FalhaDeColeta(f"{url}: {ultimo}")


def json_de(url, **kw):
    return json.loads(baixar(url, **kw).decode("utf-8-sig"))


def json_do_ibge(url, esperas=(20, 60), **kw):
    """Uma chamada ao IBGE. A proteção dos serviços dele responde 403 a mais de um pedido por vez e, de vez em quando, a um pedido sozinho
    (24/12/2026), e o serviço das pesquisas troca a resposta por uma página de erro com o código 200: nos dois casos, espera e tenta de novo."""
    for espera in (*esperas, None):
        try:
            return json_de(url, **kw)
        except (FalhaDeColeta, ValueError) as e:
            if espera is None or (isinstance(e, FalhaDeColeta) and "HTTP 403" not in str(e)):
                raise
            time.sleep(espera)


def baixar_arquivo(url, destino, tentativas=4, tempo=300, desiste=(), resposta=None):
    """Baixa um arquivo grande direto para o disco.

    `desiste`: códigos HTTP em que não adianta (ou não se deve) insistir; o erro sai como urllib.error.HTTPError.
    `resposta`: dicionário que recebe os cabeçalhos da resposta (tamanho, data de modificação).
    """
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    ultimo = None
    for n in range(tentativas):
        resta = _restante(url, ultimo)
        req = urllib.request.Request(url, headers={"User-Agent": AGENTE})
        try:
            with urllib.request.urlopen(req, timeout=min(tempo, max(5, resta)), context=_contexto()) as r, open(destino + ".parcial", "wb") as f:
                esperado = r.headers.get("Content-Length")
                shutil.copyfileobj(r, f, 1 << 20)
                if resposta is not None:
                    resposta.update(r.headers.items())
            recebido = os.path.getsize(destino + ".parcial")
            if esperado and int(esperado) != recebido:
                raise FalhaDeColeta(f"download incompleto: {recebido} de {esperado} bytes")
            if destino.endswith(".csv") and recebido:
                with open(destino + ".parcial", "rb") as f:   # arquivo cortado no meio de uma linha
                    f.seek(-1, os.SEEK_END)
                    if f.read(1) not in (b"\n", b"\r"):
                        raise FalhaDeColeta("download incompleto: arquivo termina no meio de uma linha")
            os.replace(destino + ".parcial", destino)
            return os.path.getsize(destino)
        except Exception as e:
            if isinstance(e, urllib.error.HTTPError) and e.code in desiste:
                raise
            ultimo = f"{type(e).__name__}: {e}"
            print(f"  aviso: tentativa {n + 1} de {tentativas} falhou em {url[:140]}: {ultimo}", file=sys.stderr, flush=True)
            if n + 1 < tentativas:
                time.sleep(min(2 * (2 ** n), max(0, _restante(url, ultimo))))
    raise FalhaDeColeta(f"{url}: {ultimo}")


def em_paralelo(funcao, itens, trabalhadores=8, desiste=None):
    """Aplica funcao a cada item; devolve lista de (item, resultado ou exceção).

    `desiste`: quantas falhas seguidas dão o serviço como fora do ar. Daí em diante nada mais é pedido e o resultado é None,
    para uma fonte parada não gastar o tempo das outras (o CadSUAS, na madrugada de 24/12/2026, levava 7 minutos por tentativa).
    """
    seguidas = 0

    def um(i):
        nonlocal seguidas
        if desiste and seguidas >= desiste:
            return i, None
        try:
            r = funcao(i)
        except Exception as e:  # registra e segue
            seguidas += 1
            return i, e
        if r is not None:
            seguidas = 0
        return i, r
    with ThreadPoolExecutor(max_workers=trabalhadores) as ex:
        return list(ex.map(um, itens))


def gravar_json(caminho, obj):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(caminho + ".tmp", caminho)


def guardar_anterior(caminho, base_anterior, nome, erro, resumo):
    """Um pedido pequeno que falhou dentro de uma fonte: vale o arquivo da coleta anterior, e o motivo vai aos avisos da Saúde dos dados."""
    anterior = os.path.join(base_anterior or "", os.path.basename(caminho))
    tem = bool(base_anterior) and os.path.exists(anterior)
    if tem:
        shutil.copy(anterior, caminho)
    resumo["avisos"].append(f"{nome}: sem resposta ({type(erro).__name__}); {'vale a lista anterior' if tem else 'fica de fora até a próxima coleta'}")
