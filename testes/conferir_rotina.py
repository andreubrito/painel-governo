"""Confere a ordem em que a rotina lê as fontes, sem ler nenhuma.

Uso: python testes/conferir_rotina.py
Sai com código 1 se alguma regra falhar.

1. A rápida só vale sobre uma completa feita desde as 5h.
2. As fontes são lidas ao mesmo tempo sem dois pedidos ao mesmo servidor, e cada uma depois das de que precisa.
3. A leitura que cai ou que trava no meio não leva as outras: vale o dado anterior, e a falha fica registrada.
"""
import datetime as dt
import json
import os
import random
import sys
import tempfile
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import pipeline  # noqa: E402

RAPIDA = [  # última completa, momento da rápida, a rápida vale?
    ("2026-12-01T06:12:00-03:00", "2026-12-01T13:07:00-03:00", True),
    ("2026-11-30T17:22:06-03:00", "2026-12-01T06:51:00-03:00", False),  # 01/12: rápida às 6h51 sem completa do dia
    ("2026-11-30T06:12:00-03:00", "2026-12-01T02:30:00-03:00", True),   # 18h07 atrasada até a madrugada
    ("2026-12-01T04:59:00-03:00", "2026-12-01T13:07:00-03:00", False),  # completa antes das 5h não conta
    (None, "2026-12-01T13:07:00-03:00", False),
]


class AoAbrir:
    """No lugar da data: roda `funcao` quando o processo da leitura recebe os argumentos."""
    def __init__(self, funcao, *args):
        self.chamada = (funcao, args)

    def __reduce__(self):
        return self.chamada


def ordem(lista, trilhas):
    """Lê fontes de mentira e devolve quando cada uma começou e terminou."""
    tempos = {}

    def ler(f):
        ini = time.monotonic()
        time.sleep(random.uniform(0.001, 0.02))
        tempos[f] = (ini, time.monotonic())
        return f
    saida = pipeline.ao_mesmo_tempo(lista, ler, trilhas)
    assert list(saida) == list(lista) and all(f == r for f, r in saida.items()), "toda fonte é lida uma vez, e o resultado sai na ordem da lista"
    servidores = lambda f: set(pipeline.SERVIDORES.get(f, f).split())
    juntas = 1
    for f, (ini, fim) in tempos.items():
        for g in pipeline.PRECISA.get(f, ()):
            assert g not in tempos or tempos[g][1] <= ini, f"{f} começou antes de {g} terminar"
        ao_lado = [g for g, (i, _) in tempos.items() if g != f and i <= ini < tempos[g][1]]
        assert not any(servidores(f) & servidores(g) for g in ao_lado), f"{f} e {ao_lado} no mesmo servidor ao mesmo tempo"
        juntas = max(juntas, 1 + len(ao_lado))
    assert juntas <= trilhas, f"{juntas} leituras de uma vez, com {trilhas} trilhas"
    return juntas


def main():
    t = dt.datetime.fromisoformat
    for ultima, momento, esperado in RAPIDA:
        assert pipeline.completa_em_dia(ultima, t(momento)) is esperado, (ultima, momento)
    conhecidas = set(pipeline.FONTES)
    assert set(pipeline.SERVIDORES) | set(pipeline.PRECISA) | {g for x in pipeline.PRECISA.values() for g in x} <= conhecidas, "fonte que não existe em SERVIDORES ou PRECISA"
    listas = [pipeline.ORDEM, pipeline.fontes_da_vez(pipeline.FONTES, True, []), ["senado"], ["discursos", "senado", "camara"]]
    juntas = [ordem(l, n) for l in listas for n in (1, 3, 5) for _ in range(5)]
    assert max(juntas) > 1, "nenhuma leitura ao mesmo tempo"
    pipeline.FOLGA = 1
    with tempfile.TemporaryDirectory() as dados:
        os.makedirs(os.path.join(dados, "base", "tse"))
        with open(os.path.join(dados, "base", "tse", "_coleta.json"), "w", encoding="utf-8") as f:
            json.dump({"ok": True, "atualizado_em": "2026-12-24T06:20:00-03:00"}, f)
        for funcao, args, trecho in ((os._exit, (9,), "caiu (código 9)"), (time.sleep, (60,), "não terminou")):
            r = pipeline.coletar_num_processo("tse", dados, {}, AoAbrir(funcao, *args), 1, False)
            assert r["ok"] is False and trecho in r["mensagem"] and r["vale_anterior"] and r["anterior_em"], r
    print(f"rotina conferida: {len(RAPIDA)} casos da rápida, {len(juntas)} ordens de leitura, até {max(juntas)} fontes de uma vez, e a leitura que cai ou trava")


if __name__ == "__main__":
    main()
