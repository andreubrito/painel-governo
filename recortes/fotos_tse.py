"""Fotos de candidatos publicadas pelo TSE: prefeitos no cargo, governadores eleitos, vereadores e candidatos a deputado de 2026.

Fonte: dados abertos do TSE (dadosabertos.tse.jus.br, conjuntos "Candidatos - 2024" e "Candidatos - 2026", licença Creative Commons
Atribuição), um .zip por estado:
  cdn.tse.jus.br/estatistica/sead/eleicoes/eleicoes2024/fotos/foto_cand2024_<UF>_div.zip   (testado em 22 e 23/12/2026)
  cdn.tse.jus.br/estatistica/sead/eleicoes/eleicoes2026/fotos/foto_cand2026_<UF>_div.zip   (testado em 23/12/2026)
Dentro, F<UF><número da candidatura>_div.jpg, 161 × 225 px. O de São Paulo tem 2,3 GB, mas o servidor entrega o arquivo em
partes: o painel lê o índice do .zip e depois só a foto de quem precisa.

Grava em recortes/:
  fotos/pref/<ibge>.avif     quem está no cargo de prefeito
  fotos/gov/<UF>.avif        quem foi eleito governador em 2026
  fotos/ver/<ibge>.avif      folha com todos os vereadores eleitos, na ordem da ficha (do mais votado ao menos votado)
  fotos/cand/<UF>.avif       folha com os candidatos a deputado de 2026 que alguma ficha do estado mostra, na ordem de uf/<UF>.json
A folha junta fotos pequenas em linhas de COLUNAS: a página mostra só o quadradinho de cada um, e o navegador baixa um arquivo.

Regra do prefeito: a foto tem de ser da pessoa que a ficha dá como prefeito hoje. Vale a candidatura do município com o mesmo nome
(prefeito eleito, vice que assumiu, vereador que está de interino). Sem prefeito confirmado, sem candidatura com o nome ou com mais de
uma possível, a ficha sai sem foto.

A primeira execução baixa cerca de 71 mil fotos, das cidades maiores para as menores; depois, só as de quem mudou. O que passar do
prazo fica para a próxima. Uma falha aqui só tira a foto.
"""
import datetime as dt
import hashlib
import io
import json
import os
import re
import shutil
import struct
import time
import urllib.request
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor

import duckdb

from coleta.arquivos import _Remoto, cabecalho
from coleta.http import AGENTE, _contexto
from tratamento.nomes import mesma_pessoa

ENDERECO = "https://cdn.tse.jus.br/estatistica/sead/eleicoes/eleicoes{ano}/fotos/foto_cand{ano}_{uf}_div.zip"
RETRATO = (156, 208)          # a foto do alto da ficha aparece com 120 × 160 pontos
QUADRO = 56                   # a do ranking, com 28 a 36 pontos
COLUNAS = 16
PRAZO_RETRATOS = int(os.environ.get("PAINEL_FOTOS_SEGUNDOS", "600"))
PRAZO_FOLHAS = int(os.environ.get("PAINEL_FOLHAS_SEGUNDOS", "1800"))
TRABALHADORES = 32
TENTA_DE_NOVO_DIAS = 30       # candidatura sem foto no arquivo do TSE
CARGOS_DA_SITUACAO = {"eleito": (11,), "suplementar": (11,), "vice": (12,), "vice_exercicio": (12,)}


class _Zip:
    """O índice de um .zip do servidor e a leitura de um arquivo de dentro com um pedido só."""

    def __init__(self, uf, ano):
        self.url = ENDERECO.format(uf=uf, ano=ano)
        tamanho = cabecalho(self.url)[1]
        if not tamanho:
            raise RuntimeError(f"arquivo de fotos de {uf} não encontrado")
        with zipfile.ZipFile(io.BufferedReader(_Remoto(self.url, tamanho), 1 << 20)) as z:
            self.itens = {m.group(1): i for i in z.infolist() if (m := re.search(r"F[A-Z]{2}(\d+)_div\.", i.filename))}

    def ler(self, sq):
        i = self.itens[sq]
        fim = i.header_offset + 30 + len(i.filename.encode()) + 256 + i.compress_size     # 256: folga para o campo extra do cabeçalho
        ultimo = None
        for n in range(3):
            try:
                req = urllib.request.Request(self.url, headers={"User-Agent": AGENTE, "Range": f"bytes={i.header_offset}-{fim}"})
                with urllib.request.urlopen(req, timeout=40, context=_contexto()) as r:
                    b = r.read() if r.status == 206 else b""
                nome, extra = struct.unpack("<HH", b[26:30])
                d = b[30 + nome + extra:30 + nome + extra + i.compress_size]
                d = zlib.decompress(d, -15) if i.compress_type == zipfile.ZIP_DEFLATED else d
                if zlib.crc32(d) != i.CRC:
                    raise ValueError("a foto veio incompleta")
                return d
            except Exception as e:
                ultimo = e
                time.sleep(1.5 * (n + 1))
        raise ultimo


_ABERTOS = {}


def _abrir(uf, ano):
    """O índice do estado, lido uma vez por execução. Um de cada vez: o servidor devolve pedaços trocados quando vários são lidos juntos."""
    if (uf, ano) not in _ABERTOS:
        for n in range(3):
            try:
                _ABERTOS[uf, ano] = _Zip(uf, ano)
                break
            except Exception as e:
                _ABERTOS[uf, ano] = e
                time.sleep(2 * (n + 1))
    return _ABERTOS[uf, ano]


def _reduzir(conteudo, tamanho):
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(conteudo))).convert("RGB")
    return ImageOps.fit(im, tamanho, method=Image.Resampling.LANCZOS, centering=(0.5, 0.2))


def _gravar(im, caminho, qualidade):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    im.save(caminho + ".tmp", "AVIF", quality=qualidade, speed=4)
    os.replace(caminho + ".tmp", caminho)


def escolher(situacao, nome, chapa):
    """Número da candidatura de quem está no cargo, ou None. `chapa`: [(cargo, número, nome)] dos eleitos do município."""
    for cargo in CARGOS_DA_SITUACAO.get(situacao, (11, 12, 13)):
        iguais = {sq for c, sq, n in chapa if c == cargo and mesma_pessoa(nome, n)}
        if iguais:
            return iguais.pop() if len(iguais) == 1 else None
    return None


def candidaturas(base, no_cargo, lista):
    """{ibge: (número, mulher)}: a candidatura de 2024 de quem está no cargo; `mulher` é o gênero declarado ao TSE.

    `no_cargo`: {ibge: ficha de recortes/prefeitos.py}; `lista`: {ibge: {"uf", "tse", "pop"}}."""
    eleitos = os.path.join(base, "eleicoes", "eleitos_2024.parquet")
    con = duckdb.connect()
    if not os.path.exists(eleitos) or "mulher" not in [c[0] for c in con.execute(f"describe select * from read_parquet('{eleitos}')").fetchall()]:
        return {}
    chapas, genero = {}, {}
    # do mais novo para o mais velho: numa eleição suplementar, o eleito dela vem antes do que saiu
    for tse, cargo, sq, nome, mulher in con.execute(f"select tse, cargo, sq, nome, mulher from read_parquet('{eleitos}') order by data desc").fetchall():
        chapas.setdefault(tse, []).append((cargo, sq, nome))
        genero[sq] = bool(mulher)
    alvo = {}
    for i, n in no_cargo.items():
        if n and n.get("nome_completo") and i in lista:
            sq = escolher(n["situacao"], n["nome_completo"], chapas.get(lista[i].get("tse"), []))
            if sq:
                alvo[i] = (sq, genero[sq])
    return alvo


def _ler_indice(pasta):
    try:
        with open(os.path.join(pasta, "_indice.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _gravar_indice(pasta, indice):
    c = os.path.join(pasta, "_indice.json")
    with open(c + ".tmp", "w", encoding="utf-8") as f:
        json.dump(indice, f, separators=(",", ":"))
    os.replace(c + ".tmp", c)


def _copiar(pasta, ids, saida, sub):
    destino = os.path.join(saida, "fotos", sub)
    os.makedirs(destino, exist_ok=True)
    for i in ids:
        shutil.copyfile(os.path.join(pasta, f"{i}.avif"), os.path.join(destino, f"{i}.avif"))


def folhas(base, saida, sub, ano, alvo, uf_de, ordem, hoje, log=print, prazo=None, tamanho=(QUADRO, QUADRO), colunas=COLUNAS, qualidade=36):
    """Garante uma imagem por item de `alvo` ({id: [números de candidatura]}) e copia para o site as que existem.

    A folha só é refeita quando a lista muda ou quando faltou foto há mais de TENTA_DE_NOVO_DIAS. Devolve {id: [posições sem foto]}."""
    pasta = os.path.join(base, f"_fotos_{sub}")
    os.makedirs(pasta, exist_ok=True)
    indice, limite = _ler_indice(pasta), (hoje - dt.timedelta(days=TENTA_DE_NOVO_DIAS)).isoformat()
    marca = {i: hashlib.md5(",".join(map(str, sqs)).encode()).hexdigest()[:12] for i, sqs in alvo.items() if sqs}
    arq = lambda i: os.path.join(pasta, f"{i}.avif")

    def falta(i):
        x = indice.get(i) or {}
        return x.get("m") != marca[i] or bool(x.get("falha")) or (bool(x.get("sem")) and x["em"] < limite) or (not x.get("vazia") and not os.path.exists(arq(i)))
    pedir = sorted((i for i in marca if falta(i)), key=ordem)
    prazo = PRAZO_FOLHAS if prazo is None else prazo
    fim, feitas, baixadas, falhas = time.time() + prazo, 0, 0, []
    if pedir and prazo > 0:
        from PIL import Image
        larg, alt = tamanho

        def foto(x):
            uf, sq = x
            z = _ABERTOS.get((uf, ano))
            if isinstance(z, Exception):
                return None, f"{type(z).__name__}: {z}"
            if sq not in z.itens:
                return None, None                       # o TSE não publicou a foto
            try:
                return _reduzir(z.ler(sq), tamanho), None
            except Exception as e:
                return None, f"{type(e).__name__}: {str(e)[:120]}"
        for uf in sorted({uf_de(i) for i in pedir}):
            _abrir(uf, ano)
        with ThreadPoolExecutor(TRABALHADORES) as ex:
            k = 0
            while k < len(pedir) and time.time() < fim:
                lote, n = [], 0
                while k < len(pedir) and (not lote or n < 400):
                    lote.append(pedir[k])
                    n += len(alvo[pedir[k]])
                    k += 1
                fila = [(uf_de(i), sq) for i in lote for sq in alvo[i]]
                achadas = iter(ex.map(foto, fila))
                for i in lote:
                    ls = [next(achadas) for _ in alvo[i]]
                    sem, erros = [j for j, (im, _) in enumerate(ls) if im is None], [e for _, e in ls if e]
                    falhas += [(i, e) for e in erros]
                    baixadas += len(ls) - len(sem)
                    x = {"m": marca[i], "em": hoje.isoformat()}
                    if sem:
                        x["sem"] = sem
                    if erros:
                        x["falha"] = len(erros)
                    if len(sem) == len(ls):
                        x["vazia"] = 1
                    else:
                        c = min(colunas, len(ls))
                        folha = Image.new("RGB", (c * larg, -(-len(ls) // c) * alt), (236, 238, 240))
                        for j, (im, _) in enumerate(ls):
                            if im:
                                folha.paste(im, (j % c * larg, j // c * alt))
                        _gravar(folha, arq(i), qualidade)
                    indice[i] = x
                    feitas += 1
                _gravar_indice(pasta, indice)
    prontas = {i: indice[i].get("sem") or [] for i in marca if (indice.get(i) or {}).get("m") == marca[i] and not indice[i].get("vazia") and os.path.exists(arq(i))}
    _copiar(pasta, prontas, saida, sub)
    log(f"  fotos ({sub}, {ano}): {len(prontas)} de {len(marca)} imagens no painel; {baixadas} fotos baixadas agora em {feitas} imagens"
        + (f"; {len(falhas)} falhas (ex.: {falhas[0][0]}: {falhas[0][1]})" if falhas else "") + (f"; {len(pedir) - feitas} ficam para a próxima execução" if len(pedir) > feitas else ""))
    return prontas


def retratos(base, saida, sub, ano, alvo, uf_de, ordem, hoje, log=print):
    """Uma foto por pessoa, para o alto da ficha. `alvo`: {id: número da candidatura}. Devolve o conjunto dos que têm foto."""
    return set(folhas(base, saida, sub, ano, {i: [sq] for i, sq in alvo.items()}, uf_de, ordem, hoje, log, PRAZO_RETRATOS, RETRATO, 1, 46))


def governadores(base, saida, hoje, log=print):
    """{uf}: os estados com foto de quem foi eleito governador em 2026, pela candidatura."""
    arq = os.path.join(base, "eleicoes", "candidatos_2026.parquet")
    if not os.path.exists(arq):
        return set()
    alvo = dict(duckdb.connect().execute(f"select uf, any_value(sq) from read_parquet('{arq}') where cargo = 3 and situacao like 'ELEITO%' group by uf having count(distinct sq) = 1").fetchall())
    return retratos(base, saida, "gov", 2026, alvo, lambda uf: uf, lambda uf: uf, hoje, log)
