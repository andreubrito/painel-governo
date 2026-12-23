"""Foto de quem está no cargo de prefeito, para o alto da ficha do município, e de quem foi eleito governador em 2026, para a do estado.

A foto é a da candidatura de 2024, publicada pelo TSE nos dados abertos (portal dadosabertos.tse.jus.br, conjunto
"Candidatos - 2024", licença Creative Commons Atribuição), um .zip por estado:
  cdn.tse.jus.br/estatistica/sead/eleicoes/eleicoes2024/fotos/foto_cand2024_<UF>_div.zip   (testado em 22 e 23/12/2026)
  cdn.tse.jus.br/estatistica/sead/eleicoes/eleicoes2026/fotos/foto_cand2026_<UF>_div.zip   (testado em 23/12/2026)
Dentro, F<UF><número da candidatura>_div.jpg, 161 × 225 px. O de São Paulo tem 2,3 GB, mas o servidor entrega o arquivo em
partes: o painel lê o índice do .zip e depois só a foto de quem precisa.

Regra: a foto tem de ser da pessoa que a ficha dá como prefeito hoje. Vale a candidatura do município com o mesmo nome (prefeito
eleito, vice que assumiu, vereador que está de interino). Sem prefeito confirmado, sem candidatura com o nome ou com mais de uma
possível, a ficha sai sem foto.

A primeira execução baixa cerca de 5.500 fotos, das cidades maiores para as menores; depois, só as de quem mudou. O que passar do
prazo fica para a próxima. Uma falha aqui só tira a foto.
"""
import base64
import datetime as dt
import io
import json
import os
import re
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
LARGURA, ALTURA = 161, 225
PRAZO_SEGUNDOS = int(os.environ.get("PAINEL_FOTOS_SEGUNDOS", "600"))
TRABALHADORES = 8
TENTA_DE_NOVO_DIAS = 30       # candidatura sem foto no arquivo do TSE
CARGOS_DA_SITUACAO = {"eleito": (11,), "suplementar": (11,), "vice": (12,), "vice_exercicio": (12,)}


def miniatura(conteudo):
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(conteudo))).convert("RGB")
    im = ImageOps.fit(im, (LARGURA, ALTURA), method=Image.Resampling.LANCZOS, centering=(0.5, 0.3))
    saida = io.BytesIO()
    im.save(saida, "WEBP", quality=80, method=6)
    return saida.getvalue()


def escolher(situacao, nome, chapa):
    """Número da candidatura de quem está no cargo, ou None. `chapa`: [(cargo, número, nome)] dos eleitos do município."""
    for cargo in CARGOS_DA_SITUACAO.get(situacao, (11, 12, 13)):
        iguais = {sq for c, sq, n in chapa if c == cargo and mesma_pessoa(nome, n)}
        if iguais:
            return iguais.pop() if len(iguais) == 1 else None
    return None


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


def atualizar(base, quem, no_cargo, lista, hoje, log=print):
    """Garante a foto de cada prefeito confirmado. Devolve {ibge: "data:image/webp;base64,..."}. `quem`: o que candidaturas() devolve."""
    return _garantir(os.path.join(base, "_fotos_prefeitos"), 2024, {i: sq for i, (sq, _) in quem.items()}, lambda i: lista[i]["uf"],
                     lambda i: -(lista[i]["pop"] or 0), hoje, log, f"prefeitos ({len(no_cargo)} municípios)")


def governadores(base, hoje, log=print):
    """{uf: foto} de quem foi eleito governador em 2026, pela candidatura."""
    arq = os.path.join(base, "eleicoes", "candidatos_2026.parquet")
    if not os.path.exists(arq):
        return {}
    alvo = dict(duckdb.connect().execute(f"select uf, any_value(sq) from read_parquet('{arq}') where cargo = 3 and situacao like 'ELEITO%' group by uf having count(distinct sq) = 1").fetchall())
    return _garantir(os.path.join(base, "_fotos_governadores"), 2026, alvo, lambda uf: uf, lambda uf: uf, hoje, log, "governadores eleitos em 2026")


def _garantir(pasta, ano, alvo, uf_de, ordem, hoje, log, nome):
    """Baixa as fotos que faltam de `alvo` ({id: número da candidatura}), na ordem dada e até o prazo, e devolve as que existem."""
    if not alvo:
        return {}
    os.makedirs(pasta, exist_ok=True)
    c_indice = os.path.join(pasta, "_indice.json")
    try:
        with open(c_indice, encoding="utf-8") as f:
            indice = json.load(f)
    except (OSError, ValueError):
        indice = {}
    arq = lambda i: os.path.join(pasta, f"{i}.webp")
    limite = (hoje - dt.timedelta(days=TENTA_DE_NOVO_DIAS)).isoformat()

    def falta(i):
        x = indice.get(i) or {}
        if x.get("sq") != alvo[i]:
            return True
        return (x.get("em") or "") < limite if x.get("sem") else not os.path.exists(arq(i))
    pedir = sorted((i for i in alvo if falta(i)), key=ordem)
    fim, novas, sem, falhas = time.time() + PRAZO_SEGUNDOS, 0, 0, []
    if pedir:
        zips = {}

        def abrir(uf):
            try:
                return uf, _Zip(uf, ano)
            except Exception as e:
                return uf, e
        with ThreadPoolExecutor(TRABALHADORES) as ex:
            for uf, z in ex.map(abrir, sorted({uf_de(i) for i in pedir})):
                zips[uf] = z

            def um(i):
                z = zips[uf_de(i)]
                if time.time() > fim:
                    return i, None, "prazo"
                if isinstance(z, Exception):
                    return i, None, f"{type(z).__name__}: {z}"
                if alvo[i] not in z.itens:
                    return i, None, "sem"
                try:
                    return i, miniatura(z.ler(alvo[i])), None
                except Exception as e:
                    return i, None, f"{type(e).__name__}: {str(e)[:120]}"
            for i, foto, erro in ex.map(um, pedir):
                if foto:
                    with open(arq(i), "wb") as f:
                        f.write(foto)
                    indice[i] = {"sq": alvo[i], "em": hoje.isoformat()}
                    novas += 1
                elif erro == "sem":
                    indice[i] = {"sq": alvo[i], "em": hoje.isoformat(), "sem": True}
                    sem += 1
                elif erro != "prazo":
                    falhas.append((i, erro))
        with open(c_indice + ".tmp", "w", encoding="utf-8") as f:
            json.dump(indice, f, separators=(",", ":"))
        os.replace(c_indice + ".tmp", c_indice)
    saida = {}
    for i, sq in alvo.items():
        if (indice.get(i) or {}).get("sq") == sq and not indice[i].get("sem") and os.path.exists(arq(i)):
            with open(arq(i), "rb") as f:
                saida[i] = "data:image/webp;base64," + base64.b64encode(f.read()).decode()
    log(f"  fotos de {nome}: {len(saida)} no painel; {novas} baixadas agora, {sem} sem foto no arquivo do TSE"
        + (f", {len(falhas)} falhas (ex.: {falhas[0][0]}: {falhas[0][1]})" if falhas else "")
        + (f", {len(pedir) - novas - sem - len(falhas)} ficam para a próxima execução" if len(pedir) > novas + sem + len(falhas) else ""))
    return saida
