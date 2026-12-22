"""O que os coletores de arquivo têm em comum: data de modificação sem baixar, reaproveitar o dado anterior e ler os
CSV do Portal da Transparência com aspas soltas no meio do texto."""
import datetime as dt
import email.utils
import json
import os
import shutil
import time
import urllib.error
import urllib.request

from .http import AGENTE, FalhaDeColeta, _contexto

BRASILIA = dt.timezone(dt.timedelta(hours=-3))


def cabecalho(url, tentativas=4, tempo=60):
    """(data de modificação em Brasília, bytes) do arquivo no servidor, sem baixar. (None, None) se ele não existe (403 e 404)."""
    ultimo = None
    for n in range(tentativas):
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(req, timeout=tempo, context=_contexto()) as r:
                lm, tam = r.headers.get("Last-Modified"), r.headers.get("Content-Length")
            quando = email.utils.parsedate_to_datetime(lm).astimezone(BRASILIA).isoformat(timespec="seconds") if lm else None
            return quando, int(tam) if tam else None
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return None, None
            ultimo = f"HTTP {e.code}"
        except Exception as e:
            ultimo = f"{type(e).__name__}: {e}"
        time.sleep(2 ** n)
    raise FalhaDeColeta(f"{url}: {ultimo}")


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
