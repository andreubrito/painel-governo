"""A capa de um PDF que está na rede, sem baixar o arquivo inteiro.

Um relatório de ministério passa fácil de 20 MB, e do arquivo interessam a primeira página, o número de páginas e a data em que foi feito. O PDF guarda
no fim o índice do que tem dentro: com o pedido de um trecho (cabeçalho Range), lê-se o índice e só os pedaços da primeira página. Num teste de
30/12/2026, a capa de um relatório de 21 MB saiu com 0,5 MB lidos. Servidor que não aceita trecho manda o arquivo inteiro, e aí vale o limite de tamanho.

O PDFium não pode ser usado por duas linhas de execução ao mesmo tempo, e a rede é a parte lenta. Por isso a leitura vai em voltas: abre com os pedaços
que tem, anota o que faltou, busca fora da trava e tenta de novo.
"""
import ctypes
import datetime as dt
import io
import re
import threading
import time
import urllib.error
import urllib.request

import pypdfium2 as pdfium
import pypdfium2.raw as cru

from .http import AGENTE, FalhaDeColeta, _contexto, _restante

BLOCO = 1 << 18                 # 256 KB por pedido
VOLTAS = 14                     # idas à rede por arquivo
INTEIRO = 1_500_000             # até este tamanho, baixa de uma vez
LIMITE = 30_000_000             # maior que isto, só pelos trechos
TRECHOS = 14_000_000            # quanto se lê de um arquivo grande antes de desistir
SEGUNDOS = 75                   # por arquivo: um portal lento não prende a fila dos outros
LARGURA = 280                   # pixels da capa no site; aparece com a metade disto, para tela de alta definição
_trava = threading.Lock()


class _Pedacos(io.RawIOBase):
    """O arquivo visto pelo PDFium: responde com o que já veio e anota o primeiro pedaço que faltou."""

    def __init__(self, tamanho, blocos):
        self.tamanho, self.blocos, self.pos, self.falta = tamanho, blocos, 0, None

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, onde, de=0):
        self.pos = {0: 0, 1: self.pos, 2: self.tamanho}[de] + onde
        return self.pos

    def readinto(self, saida):
        n = min(len(saida), self.tamanho - self.pos)
        feito = 0
        while feito < n:
            i, a = divmod(self.pos, BLOCO)
            bloco = self.blocos.get(i)
            if bloco is None:
                if self.falta is None:
                    self.falta = i
                return feito
            parte = bloco[a:a + n - feito]
            if not parte:
                break
            saida[feito:feito + len(parte)] = parte
            feito += len(parte)
            self.pos += len(parte)
        return feito


def _ler(r, limite, ate):
    partes, n = [], 0
    while n < limite and (p := r.read(min(BLOCO, limite - n))):
        partes.append(p)
        n += len(p)
        if time.monotonic() > ate:
            raise FalhaDeColeta(f"{r.url}: o portal demorou demais para mandar o arquivo")
    return b"".join(partes)


def _pedir(url, ate, trecho=None, tempo=30, limite=None):
    """(bytes, tamanho total ou None). Uma tentativa a mais em erro de rede; código HTTP de erro sobe como FalhaDeColeta. ate = o relógio em que desiste."""
    erro, recusas = None, 0
    for vez in range(4):
        if vez > recusas + 1:
            break
        resta = min(_restante(url, erro), ate - time.monotonic())
        if resta <= 0:
            break
        cab = {"User-Agent": AGENTE, "Accept": "application/pdf,*/*;q=0.5"}
        if trecho:
            cab["Range"] = f"bytes={trecho[0]}-{trecho[1]}"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=cab), timeout=min(tempo, max(5, resta)), context=_contexto()) as r:
                total = re.search(r"/(\d+)$", r.headers.get("Content-Range") or "")
                if trecho and r.status == 206 and total:
                    corpo = _ler(r, trecho[1] - trecho[0] + 1, ate)
                    if len(corpo) < min(trecho[1], int(total[1]) - 1) - trecho[0] + 1:
                        raise OSError("trecho incompleto")
                    return corpo, int(total[1])
                tam = int(r.headers.get("Content-Length") or 0)
                # uma parte dos servidores do gov.br ignora o trecho e manda tudo; o pedido seguinte costuma cair em outro que o respeita (30/12/2026)
                if trecho and tam > INTEIRO and recusas < 2:
                    recusas += 1
                    continue
                if limite and tam > limite:
                    raise FalhaDeColeta(f"{url}: arquivo de {tam / 1e6:.0f} MB, e o servidor não manda trecho")
                corpo = _ler(r, (limite or 1 << 30) + 1, ate)
                if limite and len(corpo) > limite:
                    raise FalhaDeColeta(f"{url}: arquivo grande demais, e o servidor não manda trecho")
                if tam and len(corpo) < tam:
                    raise OSError("arquivo incompleto")
                return corpo, None
        except urllib.error.HTTPError as e:
            erro = f"HTTP {e.code}"
            if e.code < 500 and e.code != 429:
                break
        except FalhaDeColeta:
            raise
        except Exception as e:  # noqa: BLE001  rede, tempo esgotado, resposta cortada
            erro = f"{type(e).__name__}: {e}"
    raise FalhaDeColeta(f"{url}: {erro or 'o portal demorou demais para mandar o arquivo'}")


def _data(texto):
    """A data que o programa gravou no PDF ("D:20261215190117Z"), ou None se não é uma data possível."""
    m = re.match(r"(?:D:)?((?:19|20)\d\d)(\d\d)(\d\d)", texto or "")
    try:
        d = dt.date(*map(int, m.groups())) if m else None
    except ValueError:
        return None
    return d.isoformat() if d and dt.date(1995, 1, 1) <= d <= dt.date.today() + dt.timedelta(days=1) else None


def _letras_grandes(pagina):
    """O que está escrito em letra grande na página, que na capa é o título, ou "" se ela é uma imagem ou não tem título."""
    texto, linhas = pagina.get_textpage(), []
    try:
        largura, atual, corpos = pagina.get_width(), [], []
        for i in range(min(texto.count_chars(), 4000) + 1):
            c = chr(cru.FPDFText_GetUnicode(texto, i)) if i < texto.count_chars() else "\n"
            if c in "\r\n":
                linha = re.sub(r"\s+", " ", "".join(atual)).strip()
                if linha and corpos:
                    linhas.append((linha, sorted(corpos)[len(corpos) // 2]))
                atual, corpos = [], []
                continue
            atual.append(c)
            if c.strip():
                m = cru.FS_MATRIX()
                cru.FPDFText_GetMatrix(texto, i, ctypes.byref(m))
                corpos.append(cru.FPDFText_GetFontSize(texto, i) * (m.c ** 2 + m.d ** 2) ** .5 / largura)
    finally:
        texto.close()
    maior = max((n for t, n in linhas if len(re.findall(r"[^\W\d_]", t)) > 3), default=0)
    if maior < .024:                 # nada maior que o corpo do texto
        return ""
    out = []
    for t, n in linhas:
        t = re.sub(r"^(.{6,}?) \1$", r"\1", t)             # letra com sombra vem escrita duas vezes
        diz = any(not re.fullmatch(r"[IVXivx]+", p) for p in re.findall(r"[^\W\d_]{2,}", t)) or re.search(r"\d{4}", t)      # "1.", "II" e o número da edição, sozinhos, não
        if diz and .72 * maior <= n <= 1.01 * maior and t not in out and len(" ".join(out)) + len(t) < 150:
            out.append(t)
    return " ".join(out)


def _desenhar(arquivo):
    """{"paginas", "data", "capa", "nome", "imagem"} da primeira página: `capa` é o que ela traz em letra grande; `nome`, o título gravado no arquivo. A trava é da linha que chama."""
    doc = pdfium.PdfDocument(arquivo, autoclose=False)
    try:
        dados = doc.get_metadata_dict()
        out = {"paginas": len(doc), "data": _data(dados.get("CreationDate")), "nome": re.sub(r"\s+", " ", dados.get("Title") or "").strip()[:200]}
        for n in range(min(2, out["paginas"])):          # primeira página em branco: vale a segunda
            pagina = doc[n]
            w, h = pagina.get_size()
            if not (w > 0 and h > 0) or w / h > 4 or h / w > 4:
                raise ValueError("página fora de proporção")
            im = pagina.render(scale=LARGURA / w).to_pil().convert("RGB")
            out["capa"] = _letras_grandes(pagina)
            pagina.close()
            if not em_branco(im):
                break
    finally:
        doc.close()
    if im.height > 2 * LARGURA:
        im = im.crop((0, 0, im.width, 2 * LARGURA))
    return out | {"imagem": im}


def em_branco(im):
    """True se a página saiu quase de uma cor só: capa vazia, ou imagem que o arquivo não trouxe."""
    baixo, alto = im.convert("L").resize((40, 56)).getextrema()
    return alto - baixo < 12


def _inteiro(corpo):
    with _trava:
        return _desenhar(corpo) | {"tamanho": len(corpo)}


def primeira_pagina(url):
    """{"paginas", "data", "capa", "nome", "tamanho", "imagem" (PIL)} do PDF no endereço. FalhaDeColeta se não abre; ValueError se não é PDF."""
    ate = time.monotonic() + SEGUNDOS
    corpo, total = _pedir(url, ate, (0, BLOCO - 1), limite=LIMITE)
    if b"%PDF-" not in corpo[:1024]:
        raise ValueError("não é PDF")
    if total and total > BLOCO and total <= INTEIRO:
        corpo, total = _pedir(url, ate, limite=LIMITE)[0], None
    if total is None or total <= BLOCO:
        return _inteiro(corpo)
    blocos = {0: corpo}
    buscar = (total - 1) // BLOCO
    erro = None
    for _ in range(VOLTAS):
        quantos = 1 if buscar + 1 in blocos or (buscar + 1) * BLOCO >= total else 2      # o que falta costuma continuar no pedaço seguinte
        parte, veio = _pedir(url, ate, (buscar * BLOCO, min(total, (buscar + quantos) * BLOCO) - 1), limite=LIMITE)
        if veio is None:             # veio o arquivo inteiro
            return _inteiro(parte)
        for i in range(quantos):
            blocos[buscar + i] = parte[i * BLOCO:(i + 1) * BLOCO]
        f = _Pedacos(total, blocos)
        try:
            with _trava:
                r = _desenhar(f)
            if f.falta is None:
                return r | {"tamanho": total}
        except Exception as e:  # noqa: BLE001  o PDFium só diz que não abriu; o que faltou está anotado
            erro = e
            if f.falta is None:
                break
        buscar = f.falta
        if len(blocos) * BLOCO > TRECHOS:
            break
    if total <= LIMITE:          # arquivo espalhado demais: sai mais barato inteiro
        return _inteiro(_pedir(url, ate, limite=LIMITE)[0])
    raise FalhaDeColeta(f"{url}: o PDF não abriu pelos trechos ({type(erro).__name__ if erro else 'pedaços demais'})")
