"""Miniaturas das fotos oficiais dos parlamentares, para a dica que abre sobre o nome (site/js/painel.js).

A foto vem do endereço que o cadastro de cada Casa informa: `urlFoto` em /api/v2/deputados (Câmara) e
`UrlFotoParlamentar` em /dadosabertos/senador/lista/atual (Senado). Medido em 04/12/2026: o original tem de 20 a
50 KB na Câmara (354 × 472 px) e de 230 a 280 KB no Senado (480 × 600 px, depois de um redirecionamento). Abrir o
original a cada passada do cursor seria lento no Senado; por isso a rotina guarda uma miniatura de 108 × 144 px em
WebP (de 3 a 5 KB) em dados/base/fotos/, e o site serve a miniatura em /recortes/fotos/<id>.webp.

Chamadas às Casas: a primeira execução baixa todas as fotos (cerca de mil, entre deputados e senadores da
legislatura); depois disso, só a que falta, a que mudou de endereço e as mais antigas que passam de 30 dias, até 40
por execução. Falha numa foto não derruba nada: o site mostra as iniciais (sem_miniatura) e a próxima execução tenta de novo.
"""
import datetime as dt
import io
import json
import os
import shutil
import time
from concurrent.futures import ThreadPoolExecutor

LARGURA, ALTURA = 108, 144        # 3:4, mostrada a 54 × 72 px (o dobro, para tela de alta densidade)
VALIDADE_DIAS = 30                # foto mais velha que isso é baixada de novo
RENOVAR_POR_EXECUCAO = 40         # no máximo tantas renovações por execução (as que faltam não têm limite)
PRAZO_SEGUNDOS = 240              # tempo máximo do passo inteiro; o que sobrar fica para a próxima execução
TRABALHADORES = 6


def sem_miniatura(recortes):
    """Ids de parlamentares.json sem arquivo em fotos/. O site recebe a lista em window.PAINEL e mostra as iniciais, em vez de
    pedir uma foto que não existe (em 24/12/2026, no teste do PR 69, o servidor de fotos do Senado não respondeu)."""
    try:
        with open(os.path.join(recortes, "parlamentares.json"), encoding="utf-8") as f:
            ids = [p["id"] for p in json.load(f)["parlamentares"]]
    except (OSError, ValueError, KeyError):
        return []
    return [i for i in ids if not os.path.exists(os.path.join(recortes, "fotos", f"{i}.webp"))]


def miniatura(conteudo):
    """Bytes de uma foto oficial → bytes da miniatura em WebP. O rosto fica no terço de cima das fotos oficiais."""
    from PIL import Image, ImageOps
    im = Image.open(io.BytesIO(conteudo))
    im = ImageOps.exif_transpose(im).convert("RGB")
    im = ImageOps.fit(im, (LARGURA, ALTURA), method=Image.Resampling.LANCZOS, centering=(0.5, 0.35))
    saida = io.BytesIO()
    im.save(saida, "WEBP", quality=74, method=6)
    return saida.getvalue()


def atualizar(parl, dados, saida, hoje=None, log=print, baixar=None):
    """Garante a miniatura de cada parlamentar com foto e copia as miniaturas para <saida>/fotos/.

    parl: {id: {"foto": url, ...}} do modelo. Devolve o conjunto de ids com miniatura publicada e um resumo.
    """
    hoje = hoje or dt.date.today()
    pasta = os.path.join(dados, "base", "fotos")
    os.makedirs(pasta, exist_ok=True)
    c_indice = os.path.join(pasta, "_indice.json")
    try:
        with open(c_indice, encoding="utf-8") as f:
            indice = json.load(f)
    except (OSError, ValueError):
        indice = {}
    arq = lambda pid: os.path.join(pasta, f"{pid}.webp")
    alvo = {pid: p["foto"] for pid, p in parl.items() if p.get("foto")}
    try:
        import PIL  # noqa: F401
    except ImportError:
        log("  fotos: biblioteca de imagens (Pillow) ausente; a dica sai sem foto")
        alvo_baixar = []
    else:
        falta = [pid for pid, u in alvo.items() if (indice.get(pid) or {}).get("url") != u or not os.path.exists(arq(pid))]
        limite = (hoje - dt.timedelta(days=VALIDADE_DIAS)).isoformat()
        velhas = sorted((pid for pid in alvo if pid not in falta and (indice[pid].get("em") or "") < limite),
                        key=lambda pid: indice[pid].get("em") or "")[:RENOVAR_POR_EXECUCAO]
        alvo_baixar = falta + velhas
    if baixar is None:
        from coleta.http import baixar as _b
        baixar = lambda u: _b(u, tentativas=2, espera=1.0, tempo=20, cabecalhos={"Accept": "image/*"})

    fim = time.time() + PRAZO_SEGUNDOS
    def um(pid):
        if time.time() > fim:
            return pid, None, "prazo"
        try:
            return pid, miniatura(baixar(alvo[pid])), None
        except Exception as e:  # rede, foto ausente na Casa, imagem que não abre
            return pid, None, f"{type(e).__name__}: {str(e)[:120]}"
    novas, falhas, adiadas = 0, [], 0
    if alvo_baixar:
        with ThreadPoolExecutor(TRABALHADORES) as ex:
            for pid, mini, erro in ex.map(um, alvo_baixar):
                if mini:
                    with open(arq(pid), "wb") as f:
                        f.write(mini)
                    indice[pid] = {"url": alvo[pid], "em": hoje.isoformat(), "bytes": len(mini)}
                    novas += 1
                elif erro == "prazo":
                    adiadas += 1
                else:
                    falhas.append((pid, erro))
        tmp = c_indice + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(indice, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, c_indice)

    destino = os.path.join(saida, "fotos")
    os.makedirs(destino, exist_ok=True)
    publicadas = set()
    for pid in alvo:
        if os.path.exists(arq(pid)):
            shutil.copyfile(arq(pid), os.path.join(destino, f"{pid}.webp"))
            publicadas.add(pid)
    resumo = {"com_foto": len(alvo), "publicadas": len(publicadas), "baixadas": novas, "falhas": len(falhas), "adiadas": adiadas}
    log(f"  fotos: {len(publicadas)} de {len(alvo)} miniaturas publicadas; {novas} baixadas agora"
        + (f", {len(falhas)} falhas (a dica sai sem foto; ex.: {falhas[0][0]}: {falhas[0][1]})" if falhas else "")
        + (f", {adiadas} ficam para a próxima execução" if adiadas else ""))
    return publicadas, resumo
