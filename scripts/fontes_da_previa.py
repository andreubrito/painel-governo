"""Diz à montagem da prévia, na Vercel, que fontes coletar: a que o cache não tem, a que teve o coletor alterado desde a última montagem
e a de dado com mais de três dias. As outras valem como estão no cache, e a prévia só refaz os recortes com o código do ramo.

Por quê: a conta da Vercel monta um site por vez. Com a coleta inteira a prévia levava 20 minutos, e a publicação da produção esperava na
fila atrás de cada envio a um pedido de revisão (24/12/2026).

Uso: python scripts/fontes_da_previa.py CACHE             escreve as fontes a coletar, separadas por vírgula (nada, se o cache serve)
     python scripts/fontes_da_previa.py CACHE --guardar   depois da rotina: registra com que coletor cada fonte foi lida
"""
import datetime as dt
import hashlib
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
DIAS = 3


def ler(caminho, padrao):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return padrao


def coletores():
    """{fonte: resumo do arquivo do coletor}"""
    from pipeline import FONTES, SIMPLES
    saida = {}
    for f in FONTES:
        modulo = SIMPLES[f].__module__ if f in SIMPLES else f"coleta.{f}"
        with open(os.path.join(RAIZ, *modulo.split(".")) + ".py", "rb") as a:
            saida[f] = hashlib.sha256(a.read()).hexdigest()[:16]
    return saida


def a_coletar(base, lidos, atuais, agora):
    """As fontes sem dado, com dado velho ou lidas por outra versão do coletor, na ordem da rotina."""
    saida = []
    for f, assinatura in atuais.items():
        em = ler(os.path.join(base, f, "_coleta.json"), {}).get("atualizado_em")
        if not em or lidos.get(f) != assinatura or agora - dt.datetime.fromisoformat(em) > dt.timedelta(days=DIAS):
            saida.append(f)
    return saida


def lidos_agora(lidos, atuais, historico):
    """A fonte lida nesta montagem passa a valer com o coletor de agora; a que falhou continua com o de antes, e é tentada de novo na próxima."""
    fontes = (historico or [{}])[-1].get("fontes") or {}
    return {f: atuais[f] if (fontes.get(f) or {}).get("ok") else lidos.get(f) for f in atuais if (fontes.get(f) or {}).get("ok") or lidos.get(f)}


def principal():
    cache, arquivo = sys.argv[1], os.path.join(sys.argv[1], "coletores.json")
    lidos, atuais = ler(arquivo, {}), coletores()
    if "--guardar" in sys.argv:
        with open(arquivo, "w", encoding="utf-8") as f:
            json.dump(lidos_agora(lidos, atuais, ler(os.path.join(RAIZ, "dados", "historico.json"), [])), f)
    else:
        print(",".join(a_coletar(os.path.join(cache, "base"), lidos, atuais, dt.datetime.now(dt.timezone.utc))))


if __name__ == "__main__":
    principal()
