"""Os números das cidades somados por região do IBGE, dentro de cada estado (pedido do André de 30/12/2026).

São os dois níveis da divisão regional em vigor, a de 2017: as regiões geográficas imediatas, que tomaram o lugar das microrregiões, e as
intermediárias, que tomaram o das mesorregiões (coleta/municipios.py). Cada imediata fica inteira numa intermediária.

Grava em recortes/:
  regioes/<UF>.json   {"campos", "imediata": [linha por região], "intermediaria": [...], "de": {ibge: [posição na imediata, na intermediária]},
                       "autor": {nível: {tipo de autor: [[empenhado, pago] por região]}}, "mapa": {nível: [[contorno, x, y, largura]]}}

As regiões vão da mais para a menos populosa, e "autor" e "mapa" seguem essa ordem. O contorno usa o mesmo quadro de mapa/<UF>.json, e o ponto
é onde cabe o nome, com a largura livre ali.

O que cada número é:
- dinheiro, famílias, moradias, médicos e votos: a soma das cidades. O valor por habitante é essa soma dividida pela população somada, na página,
  e nunca a média dos valores das cidades;
- renda por pessoa: a média das cidades pesada pelos moradores do Censo. Feita com o estado inteiro, dá o número do IBGE, com até R$ 2 de diferença;
- idade mediana: a idade que divide ao meio os moradores da região, pelas faixas de cinco anos do Censo. Com o estado inteiro, dá a do IBGE em 26 dos
  27, e no outro (São Paulo) um ano a mais;
- IDH: ninguém o calcula por região, e ele não se soma: vai o da cidade do meio.
O Distrito Federal é uma cidade só e não tem o arquivo.
"""
import statistics
from collections import defaultdict

from recortes import mapas

NIVEIS = ("imediata", "intermediaria")
CAMPOS = ["cod", "nome", "n", "pop", "emp", "pago", "rep", "bf", "mcmv", "mcmv_ent", "pac_v", "mm", "pres1", "pres", "idh", "renda", "idade", "pib"]
SOMAS = ["emp", "pago", "rep", "bf", "mcmv", "mcmv_ent", "pac_v", "mm"]


def _parte(votos, ids):
    """Votos no candidato em cada 100 válidos, na soma das cidades. `votos`: {ibge: (votos nele, votos válidos)}."""
    v = [votos[i] for i in ids if i in votos]
    total = sum(t for _, t in v)
    return round(100 * sum(x or 0 for x, _ in v) / total, 2) if total else None


def _renda(ids, renda, censo):
    v = [(renda[i], censo[i]) for i in ids if renda.get(i) is not None and censo.get(i)]
    return round(sum(r * p for r, p in v) / sum(p for _, p in v)) if v else None


def idade_mediana(faixas):
    """A idade, em anos completos, que divide ao meio as pessoas de `faixas` (0 a 4, 5 a 9, ...), supondo-as espalhadas por igual em cada faixa."""
    meio, antes = sum(faixas) / 2, 0
    for k, x in enumerate(faixas):
        if x and antes + x >= meio:
            return int(5 * k + 5 * (meio - antes) / x)
        antes += x
    return None


def _pib(ids, pib, hab):
    """PIB da região dividido pela população que o IBGE usou em cada cidade, que é a que sai do PIB e do PIB por habitante publicados."""
    v = [(pib[i], pib[i] / hab[i]) for i in ids if pib.get(i) and hab.get(i)]
    return round(sum(x for x, _ in v) / sum(p for _, p in v)) if v else None


def linha(cod, nome, ids, d):
    """Uma região, na ordem de CAMPOS. `d`: {medida: {ibge: número}}; medida que a coleta não trouxe vale None e vai como nula."""
    soma = lambda k: None if d.get(k) is None else round(sum(d[k].get(i) or 0 for i in ids))
    idh = [v for i in ids if (v := (d.get("idh") or {}).get(i)) is not None]
    faixas = [sum(x) for x in zip(*[d["faixas"][i] for i in ids if i in d.get("faixas", {})])]
    return [cod, nome, len(ids), sum(d["pop"].get(i) or 0 for i in ids)] + [soma(k) for k in SOMAS] + [
        _parte(d.get("votos1") or {}, ids), _parte(d.get("votos") or {}, ids), round(statistics.median(idh), 3) if idh else None,
        _renda(ids, d.get("renda") or {}, d["censo"]), idade_mediana(faixas) if faixas else None, _pib(ids, d["pib"], d.get("pib_hab") or {})]


def do_estado(cidades, d, autor=None):
    """O arquivo de um estado, sem o mapa. `cidades`: {ibge: ficha da lista do IBGE}; `autor`: {tipo: {ibge: [empenhado, pago]}}."""
    saida, pos = {"campos": CAMPOS, "autor": {}}, {i: [] for i in cidades}
    for nivel in NIVEIS:
        grupos = defaultdict(list)
        for i, x in cidades.items():
            grupos[(x.get(nivel + "_id"), x[nivel])].append(i)
        ls = sorted(((g, ids) for g, ids in grupos.items()), key=lambda z: (-sum(d["pop"].get(i) or 0 for i in z[1]), z[0][1]))
        for k, (_, ids) in enumerate(ls):
            for i in ids:
                pos[i].append(k)
        saida[nivel] = [linha(*g, ids, d) for g, ids in ls]
        saida["autor"][nivel] = {t: [[round(sum(por[i][j] for i in ids if i in por)) for j in (0, 1)] for _, ids in ls] for t, por in (autor or {}).items()}
    return saida | {"de": pos}


def gerar(lista, d, autor, malha, saida, gravar):
    """`lista`: {ibge: ficha da lista do IBGE}; `d` e `autor` como em do_estado, com o país inteiro. Devolve quantas regiões gravou de cada nível."""
    por_uf, n = defaultdict(dict), dict.fromkeys(NIVEIS, 0)
    for i, x in lista.items():
        por_uf[x["uf"]][i] = x
    for uf, cidades in por_uf.items():
        if len(cidades) < 2:
            continue
        r = do_estado(cidades, d, {t: {i: v for i, v in por.items() if i in cidades} for t, por in autor.items()})
        if malha:
            grupos = {nivel: [[i for i in cidades if r["de"][i][k] == j] for j in range(len(r[nivel]))] for k, nivel in enumerate(NIVEIS)}
            r["mapa"] = mapas.regioes(malha, list(cidades), grupos)
        for nivel in NIVEIS:
            n[nivel] += len(r[nivel])
        gravar(saida, f"regioes/{uf}.json", r)
    return n
