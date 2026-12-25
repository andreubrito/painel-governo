"""Relê as manchetes antigas atrás de troca de partido de prefeito e compara com a base.

A rotina do painel só guarda as manchetes dos últimos meses. Quem trocou de partido antes disso fica com a sigla velha se nenhuma outra
fonte avisou. Esta ferramenta lê a lista do Projeto GDELT dia por dia, de hoje para trás, e mostra, por município, as manchetes de
filiação mais novas que a prova do partido na base. Um dia são uns 130 MB, lidos em dois segundos; nada fica guardado além dos títulos.

    python3 ferramentas/prefeitos/retrospectiva.py --de 2024-10-07 --ate 2026-12-24 --base dados/base --pasta /tmp/retrospectiva

--base é a pasta da coleta (a mesma do pipeline). O dia já lido não é pedido de novo. A saída, `candidatos.json`, é lista de pistas:
manchete não troca o partido de ninguém. Cada caso se confere na matéria e entra em `textos/prefeitos/DIA.json`, na lista `partidos`.
"""
import argparse
import datetime as dt
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, RAIZ)
from coleta.noticias_prefeitos import _minuto  # noqa: E402
import tratamento.prefeitos as tp  # noqa: E402


def ler_dia(dia, pasta, ex):
    arq = os.path.join(pasta, f"{dia}.json")
    if os.path.exists(arq):
        with open(arq, encoding="utf-8") as f:
            return json.load(f)["m"]
    minutos = [f"{dia:%Y%m%d}{h:02d}{q + m:02d}" for h in range(24) for q in (0, 15, 30, 45) for m in (1, 2, 3)]
    lidos = list(ex.map(_minuto, minutos, chunksize=6))
    falhas = [e for n, _, _, e in lidos if n < 0]
    if len(falhas) > len(minutos) / 10:
        raise SystemExit(f"{dia}: {len(falhas)} arquivos sem resposta ({falhas[0]}). Rode de novo mais tarde: o que já foi lido vale.")
    achadas = [x for _, _, xs, _ in lidos for x in xs]
    with open(arq, "w", encoding="utf-8") as f:
        json.dump({"ok": sum(n > 0 for n, *_ in lidos), "m": achadas}, f, ensure_ascii=False)
    print(f"{dia}: {len(achadas)} manchetes", flush=True)
    return achadas


def comparar(base, manchetes, hoje):
    """(por município, sem cidade): as manchetes de filiação mais novas que a prova do partido, com o que a base mostra."""
    p = tp.Prefeitos(base, hoje).montar()
    p.alertas.clear()
    p.sem_cidade.clear()
    p._manchetes({"manchetes": manchetes}, dias=10 ** 6)
    casos = []
    for ibge, n in p.no_cargo.items():
        vistos, novas = set(), []
        for a in sorted(p.alertas[ibge], key=lambda a: a["data"], reverse=True):
            chave = tp.simples(a["titulo"])[:60]
            if a["tipo"] == "partido" and (not a["cita"] or n["papel"] in a["cita"]) and a["data"] > (n["partido_data"] or "") and chave not in vistos:
                vistos.add(chave)
                novas.append([a["data"], a["titulo"], a["url"]])
        if novas:
            m = p.municipios[ibge]
            casos.append({"ibge": ibge, "uf": m["uf"], "municipio": m["nome"], "pop": m["pop"], "nome": n["nome"], "partido": n["partido"], "partido_fonte": n["partido_fonte"],
                          "partido_data": n["partido_data"], "manchetes": novas})
    return sorted(casos, key=lambda x: -(x["pop"] or 0)), sorted(p.sem_cidade, reverse=True)


def principal():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--de", type=dt.date.fromisoformat, required=True)
    ap.add_argument("--ate", type=dt.date.fromisoformat, default=dt.date.today())
    ap.add_argument("--base", required=True)
    ap.add_argument("--pasta", required=True, help="onde ficam os títulos já lidos e o resultado, fora do git")
    a = ap.parse_args()
    os.makedirs(a.pasta, exist_ok=True)
    manchetes, dia = [], a.ate
    with ProcessPoolExecutor(12) as ex:
        while dia >= a.de:
            manchetes += ler_dia(dia, a.pasta, ex)
            dia -= dt.timedelta(days=1)
    casos, soltas = comparar(a.base, manchetes, a.ate)
    with open(os.path.join(a.pasta, "candidatos.json"), "w", encoding="utf-8") as f:
        json.dump({"de": a.de.isoformat(), "ate": a.ate.isoformat(), "casos": casos, "sem_cidade": soltas}, f, ensure_ascii=False, indent=1)
    print(f"{len(manchetes)} manchetes; {len(casos)} municípios com filiação noticiada depois da prova da base; {len(soltas)} manchetes sem cidade")


if __name__ == "__main__":
    principal()
