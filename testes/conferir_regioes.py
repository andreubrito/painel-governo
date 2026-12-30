"""Confere a soma das cidades por região do IBGE (recortes/regioes.py e a junção de contornos de recortes/mapas.py), com um estado fictício.

Uso: python testes/conferir_regioes.py [--recortes dados/recortes]
Sai com código 1 se alguma conta der resposta diferente da esperada.

1. O valor de uma região é a soma das cidades, e a ordem é da mais para a menos populosa. Medida que a coleta não trouxe vai nula, e não zero.
2. A parte dos votos é a soma dos votos sobre a soma dos válidos; a renda pesa pelos moradores do Censo; a idade mediana sai das faixas somadas; o IDH é o
   da cidade do meio. Nenhum deles é a média simples das cidades.
3. O contorno de uma região é o das cidades sem as divisas entre elas, com o buraco de uma cidade de outra região no meio.
4. Com --recortes: nos arquivos gravados, a população e os votos de cada região batem com os das cidades dela, uma a uma, e cada estado fecha.
"""
import argparse
import glob
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from coleta.municipios import _chave, _regiao  # noqa: E402
from recortes import mapas, regioes  # noqa: E402

# quatro cidades, três imediatas (Alfa, Beta, Gama) e duas intermediárias (Alfa junta Alfa e Beta)
CIDADES = {i: {"uf": "XX", "imediata": im, "imediata_id": c, "intermediaria": it, "intermediaria_id": d}
           for i, im, c, it, d in (("1", "Alfa", 11, "Alfa", 21), ("2", "Alfa", 11, "Alfa", 21), ("3", "Beta", 12, "Alfa", 21), ("4", "Gama", 13, "Gama", 22))}
FAIXAS = {"1": [10, 0, 0, 0], "2": [0, 0, 0, 90], "3": [0, 50, 50, 0], "4": [0, 0, 0, 0]}
D = {"pop": {"1": 1000, "2": 9000, "3": 20000, "4": 500}, "censo": {"1": 1000, "2": 9000, "3": 20000, "4": None}, "pib": {"1": 5000, "2": 90000, "3": 100000, "4": None},
     "pib_hab": {"1": 5, "2": 10, "3": 5}, "emp": {"1": 100.4, "2": 900, "3": 50}, "pago": {"1": 60, "2": 0}, "rep": None, "bf": {"1": 10, "2": 20, "3": 30, "4": 5},
     "votos": {"1": (90, 100), "2": (100, 900), "3": (500, 1000)}, "idh": {"1": 0.5, "2": 0.7, "3": 0.8, "4": None}, "renda": {"1": 2000, "2": 1000, "3": 1500}, "faixas": FAIXAS}


def principal():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recortes")
    a = ap.parse_args()
    erros, feitos = [], 0

    def confere(rotulo, veio, esperado):
        nonlocal feitos
        feitos += 1
        if veio != esperado:
            erros.append(f"{rotulo}: veio {veio!r}, esperado {esperado!r}")

    r = regioes.do_estado(CIDADES, D, {"*": {"1": [100.4, 60], "2": [900, 0], "3": [50, 0]}, "dep": {"2": [900, 0]}})
    im = [dict(zip(regioes.CAMPOS, x)) for x in r["imediata"]]
    it = [dict(zip(regioes.CAMPOS, x)) for x in r["intermediaria"]]
    confere("ordem das imediatas", [x["nome"] for x in im], ["Beta", "Alfa", "Gama"])
    confere("ordem das intermediárias", [x["nome"] for x in it], ["Alfa", "Gama"])
    confere("a que região cada cidade pertence", r["de"], {"1": [1, 0], "2": [1, 0], "3": [0, 0], "4": [2, 1]})
    alfa = im[1]
    confere("cidades, habitantes e código", (alfa["n"], alfa["pop"], alfa["cod"]), (2, 10000, 11))
    confere("emendas somadas", (alfa["emp"], alfa["pago"]), (1000, 60))
    confere("medida sem coleta", [x["rep"] for x in im], [None, None, None])
    confere("medida coletada, sem registro na cidade", im[2]["emp"], 0)
    confere("votos: 190 de 1.000, e não a média de 90% e 11%", alfa["pres"], 19.0)
    confere("votos sem apuração", (im[2]["pres"], alfa["pres1"]), (None, None))
    confere("renda pesada pelos moradores, e não 1.500", alfa["renda"], 1100)
    confere("IDH da cidade do meio", (alfa["idh"], it[0]["idh"], im[2]["idh"]), (0.6, 0.7, None))
    confere("PIB sobre a população que o IBGE usou", alfa["pib"], round(95000 / (1000 + 9000)))
    confere("idade: 50 das 100 pessoas têm até 17 anos", alfa["idade"], 17)
    confere("idade no limite de duas faixas", regioes.idade_mediana([0, 50, 50, 0]), 10)
    confere("idade sem moradores", regioes.idade_mediana([0, 0, 0]), None)
    confere("emendas por tipo de autor", r["autor"]["imediata"], {"*": [[50, 0], [1000, 60], [0, 0]], "dep": [[0, 0], [900, 0], [0, 0]]})
    confere("a intermediária soma as imediatas dela", [it[0][k] for k in ("n", "pop", "emp", "bf")], [sum(x[k] for x in im[:2]) for k in ("n", "pop", "emp", "bf")])

    # os nomes que a fonte traz com erro
    cidades = {_chave(x): x for x in ("Ilhéus", "Itabuna", "Juiz de Fora", "Mirassol d'Oeste", "Soure", "Salvaterra", "Embu-Guaçu")}
    for veio, certo in (("Ilhéus ¿ Itabuna", "Ilhéus - Itabuna"), ("Juíz de Fora", "Juiz de Fora"), ("Mirassol D'oeste", "Mirassol d'Oeste"), ("Soure-Salvaterra", "Soure - Salvaterra"),
                        ("Embu-Guaçu", "Embu-Guaçu"), ("Santana do Livramento", "Santana do Livramento")):
        confere(f"nome da região {veio}", _regiao(veio, cidades), certo)

    # contornos: quadrados de lado 10 numa grade
    qd = lambda x, y, t=10: [(x, y), (x + t, y), (x + t, y + t), (x, y + t)]
    area = lambda ps: abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(ps, ps[1:] + ps[:1]))) / 2
    dois = mapas._juntos([qd(0, 0), qd(10, 0)])
    confere("dois vizinhos viram um contorno", (len(dois), area(dois[0]), (10, 5) in dois[0]), (1, 200.0, False))
    confere("a reta não guarda o ponto do meio", mapas._traco(dois[0]).count("z"), 1)
    confere("separados continuam dois", len(mapas._juntos([qd(0, 0), qd(30, 0)])), 2)
    volta = mapas._juntos([qd(x, y) for x in (0, 10, 20) for y in (0, 10, 20) if (x, y) != (10, 10)])
    confere("o buraco de outra região no meio fica", [area(x) for x in volta], [900.0, 100.0])
    x, y, largura = mapas._cabe(qd(0, 0, 100))
    confere("o nome no meio do quadrado", (x, abs(y - 50) <= 4, largura), (50, True, 100))

    if a.recortes:
        ler = lambda c: json.load(open(os.path.join(a.recortes, c), encoding="utf-8"))
        total = {"imediata": 0, "intermediaria": 0}
        for arq in sorted(glob.glob(os.path.join(a.recortes, "regioes", "*.json"))):
            uf = os.path.basename(arq)[:2]
            r, u = ler(f"regioes/{uf}.json"), ler(f"uf/{uf}.json")
            c, m = {k: j for j, k in enumerate(r["campos"])}, {x[0]: dict(zip(u["campos"], x)) for x in u["mun"]}
            confere(f"{uf}: as cidades das regiões são as do estado", set(r["de"]), set(m))
            for j, nivel in enumerate(total):
                total[nivel] += len(r[nivel])
                for k, x in enumerate(r[nivel]):
                    ids = [i for i, p in r["de"].items() if p[j] == k]
                    confere(f"{uf} {x[1]}: cidades e habitantes", (x[c["n"]], x[c["pop"]]), (len(ids), sum(m[i]["pop"] or 0 for i in ids)))
                    # o que se divide pelos habitantes ou pelos votos fica entre o menor e o maior valor das cidades
                    for campo, valor in (("pres", x[c["pres"]]), ("renda", x[c["renda"]])):
                        v = [m[i][campo] for i in ids if m[i].get(campo) is not None]
                        confere(f"{uf} {x[1]}: {campo} entre o menor e o maior das cidades", valor is None or min(v) - 1 <= valor <= max(v) + 1, True)
        confere("regiões gravadas, sem as do Distrito Federal", total, {"imediata": 509, "intermediaria": 132})

    for e in erros[:40]:
        print("ERRO", e)
    print(f"{feitos - len(erros)} de {feitos} conferências certas")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(principal())
