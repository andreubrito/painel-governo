"""Coletor das manchetes que falam de prefeito ou de filiação a partido, para avisar de troca no cargo ou de partido antes de os cadastros mudarem.

Serviço (testado em 22/12/2026):
  data.gdeltproject.org/gdeltv3/gal/AAAAMMDDHHMMSS.gal.json.gz     lista de matérias do projeto GDELT, um arquivo por minuto (título e endereço)

O GDELT acompanha a imprensa do mundo e deixa a lista aberta a qualquer uso, inclusive de governo, desde que citado
(www.gdeltproject.org/about.html). O Google Notícias e o Bing não servem aqui: as regras deles não permitem consulta por robô.

Os arquivos saem nos minutos seguintes a cada quarto de hora; um dia inteiro soma uns 130 MB e é lido em poucos segundos.
Guarda só data, título e endereço das matérias em português com "prefeito" ou "prefeita" no título e, desde 24/12/2026, das que falam
de filiação a partido, por `DIAS_GUARDA` dias: "Leo Bezerra se filia ao PSDB na Paraíba" não diz que ele é prefeito, e foi assim que a base
ficou quatro meses com a sigla velha do prefeito de João Pessoa.
Manchete serve de aviso e aponta o que reler; ela sozinha não troca o nome de ninguém.
"""
import datetime as dt
import gzip
import json
import os
import re
import urllib.error
import urllib.request
from concurrent.futures import ProcessPoolExecutor

from .http import AGENTE, _contexto, gravar_json, porque

RAIZ = "https://data.gdeltproject.org/gdeltv3/gal"
DIAS_GUARDA = 120
DIAS_PRIMEIRA = int(os.environ.get("PAINEL_NOTICIAS_DIAS", "45"))   # na primeira execução; depois, só o que falta
PREFEITO = re.compile(r"\bprefeit", re.I)
_SIGLAS = (r"PL|PT|PSD|PP|MDB|UB|PSB|PSDB|PDT|PV|PRD|DC|PSOL|PCdoB|Uni[aã]o( Brasil)?|Republicanos|Podemos|Avante|Solidariedade|Cidadania|Agir|Mobiliza|"
           r"Progressistas|Miss[aã]o|Democrata")        # Novo e Rede são palavras comuns: entram só pela filiação
FILIACAO = re.compile(rf"\b(des|re)?fili(a|ar|ou|am|ad[oa]s?|a[cç][aã]o|a[cç][oõ]es|[ao]u?-se)\b|"
                      rf"\b(troca|trocou|muda|mudou|deixa|deixou|deixam|sai|saiu|abandona|ingressa|migra|migrou|assume)\b.{{0,40}}\b(partido|sigla|legenda|(d?[oa]|para o|no|pelo) ({_SIGLAS}))\b", re.I)


def _minuto(quando):
    """(bytes lidos, matérias em português, manchetes com prefeito ou filiação, motivo da falha); 0 bytes se não há arquivo, -1 se o servidor falhou."""
    erro = None
    for _ in range(3):
        try:
            req = urllib.request.Request(f"{RAIZ}/{quando}00.gal.json.gz", headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(req, timeout=40, context=_contexto()) as r:
                corpo = r.read()
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return 0, 0, [], None
            erro = f"{req.full_url}: HTTP {e.code}"
        except Exception as e:
            erro = f"{RAIZ}/{quando}00.gal.json.gz: {type(e).__name__}: {e}"
    else:
        return -1, 0, [], erro
    portugues, achadas = 0, []
    for linha in gzip.decompress(corpo).split(b"\n"):
        if b'"pt"' not in linha:
            continue
        try:
            x = json.loads(linha)
        except ValueError:
            continue
        if x.get("lang") != "pt":
            continue
        portugues += 1
        titulo = " ".join((x.get("title") or "").split())
        if (PREFEITO.search(titulo) or FILIACAO.search(titulo)) and (x.get("url") or "").startswith("http"):
            achadas.append([(x.get("date") or "")[:10], titulo[:300], x["url"], x.get("domain") or ""])
    return len(corpo), portugues, achadas, None


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    agora = dt.datetime.now(dt.timezone.utc).replace(second=0, microsecond=0, tzinfo=None)
    d = {"ate": None, "manchetes": []}
    if base_anterior and os.path.exists(os.path.join(base_anterior, "manchetes.json")):
        with open(os.path.join(base_anterior, "manchetes.json"), encoding="utf-8") as f:
            d = json.load(f)
    fim = agora - dt.timedelta(minutes=20)    # o arquivo aparece uns dois minutos depois; a folga cobre atraso
    ini = dt.datetime.fromisoformat(d["ate"]) if d["ate"] else fim - dt.timedelta(days=DIAS_PRIMEIRA)
    ini = max(ini, fim - dt.timedelta(days=DIAS_PRIMEIRA))
    quarto = ini.replace(minute=ini.minute - ini.minute % 15)
    minutos = []
    while quarto <= fim:
        minutos += [f"{quarto + dt.timedelta(minutes=m):%Y%m%d%H%M}" for m in (1, 2, 3)]
        quarto += dt.timedelta(minutes=15)
    por_url = {x[2]: x for x in d["manchetes"]}
    lidos = volume = portugues = 0
    erros = []
    with ProcessPoolExecutor(min(12, 4 * (os.cpu_count() or 2))) as ex:
        for n, pt, achadas, erro in ex.map(_minuto, minutos, chunksize=8):
            erros += [erro] if erro else []
            lidos += n > 0
            volume += max(n, 0)
            portugues += pt
            for x in achadas:
                por_url.setdefault(x[2], x)
    if not lidos and minutos and (fim - ini).total_seconds() > 3 * 3600:
        raise RuntimeError(f"notícias: nenhum arquivo do GDELT entre {ini.isoformat()} e {fim.isoformat()}")
    if len(erros) > max(6, 0.1 * len(minutos)):
        raise RuntimeError(f"notícias: {len(erros)} de {len(minutos)} arquivos do GDELT sem resposta; {porque(erros)}")
    corte = (fim.date() - dt.timedelta(days=DIAS_GUARDA)).isoformat()
    manchetes = sorted((x for x in por_url.values() if x[0] >= corte), reverse=True)
    gravar_json(os.path.join(destino, "manchetes.json"), {"ate": fim.isoformat(), "desde": min((x[0] for x in manchetes), default=None), "manchetes": manchetes})
    resumo = {"manchetes": len(manchetes), "arquivos_lidos": lidos, "sem_resposta": len(erros), "materias_em_portugues": portugues, "megabytes": round(volume / 1e6),
              "ate": fim.isoformat(), "consultado_em": (hoje or fim.date()).isoformat(), "avisos": []}
    log(f"  notícias: {lidos} arquivos ({resumo['megabytes']} MB), {portugues} matérias em português; {len(manchetes)} manchetes de prefeito ou de filiação guardadas")
    return resumo
