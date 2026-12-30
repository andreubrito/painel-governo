"""O começo do texto de uma notícia oficial que a nota do dia cita: a rotina guarda só o título (coleta/manchetes.py).

Quem escreve a nota lê esse começo para dizer do que se trata, e a conferência (conferir.py) lê de novo, na hora de publicar, para comparar
números e nomes. O texto não é guardado nem publicado.
"""
import re
import time

from coleta.http import baixar
from coleta.manchetes import PAGINA, PAUSA_BRASIL, _sem_legenda, paragrafos
from tratamento.manchetes import AGENCIAS

TAMANHO = 1500
# onde o texto começa e acaba na página de cada agência (conferido em 30/12/2026)
TRECHO = {"camara": ('class="materia"', "materia__disclaimer"), "senado": ('id="materia"', "Reprodução autorizada mediante"),
          "gov": ('id="data-publicacao"', "A reprodução é gratuita"), "brasil": ('class="conteudo-noticia"', 'class="footer-noticia"'),
          "agu": ('id="parent-fieldname-text"', "Assessoria Especial de Comunicação Social da AGU")}
_ULTIMA = {"brasil": 0.0}


def agencia(url):
    return next((v for v, p in AGENCIAS.items() if url.startswith(p)), None)


def texto(url):
    """Os primeiros parágrafos da notícia, até TAMANHO caracteres. Página sem texto é erro: a nota não pode citar o que não se abre."""
    v = agencia(url)
    if not v:
        raise ValueError(f"endereço fora das agências oficiais: {url}")
    if v == "brasil":            # o robots.txt da Agência Brasil pede dez segundos entre um pedido e outro
        time.sleep(max(0, _ULTIMA[v] + PAUSA_BRASIL - time.time()))
        _ULTIMA[v] = time.time()
    h = re.sub(r"(?is)<(script|style|svg)\b.*?</\1>", " ", baixar(url, tentativas=3, tempo=40, cabecalhos=PAGINA).decode("utf-8", "replace"))
    ini, fim = TRECHO[v]
    a = h.find(ini)
    b = h.find(fim, a)
    if a < 0:
        raise ValueError(f"{url}: página sem o texto da notícia")
    corpo = h[a:b if b > a else None]
    if v == "camara":
        corpo = corpo.split("materia__links", 1)[-1].split("</aside>", 1)[-1]
    if v == "gov":
        corpo = re.sub(r'(?is)<div class="foto-com-creditos">.*?</div>\s*</div>', " ", corpo)
    out = []
    for p in _sem_legenda(corpo):
        if len(p) > 60:
            out.append(p)
        if sum(map(len, out)) > TAMANHO:
            break
    if not out:
        raise ValueError(f"{url}: página sem o texto da notícia")
    return " ".join(out)[:TAMANHO].rsplit(" ", 1)[0]
