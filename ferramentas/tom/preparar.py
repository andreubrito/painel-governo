"""Escolhe os discursos da noite, baixa o texto oficial de cada um e monta os lotes da primeira leitura.

Uso: python3 -m ferramentas.tom.preparar --noite AAAA-MM-DD [--limite 400] [--por-parlamentar 50]
                                        [--parlamentares seguem_2027|saem_2027|todos] [--recortes URL ou pasta]
                                        [--prioridade camara-204436,...] [--desde AAAA-MM-DD]

Lista de discursos: os recortes do painel (discursos/<pid>.json), que trazem o registro oficial de cada um. Ficam
de fora os já lidos (qualquer rótulo nas pastas de config/site.json, "tom.pastas"). Com --por-parlamentar N, só
os N discursos mais recentes de cada parlamentar entram na fila. A ordem é um rodízio: o mais recente ainda não
lido de cada parlamentar, depois o segundo, e assim por diante, para a leitura cobrir todos por igual. Os
parlamentares de --prioridade (padrão: "tom.prioridade" de config/site.json) vêm antes de todos, com todos os
discursos ainda não lidos, sem o limite por parlamentar. Com --desde (padrão: "tom.desde" de config/site.json), só
entram os discursos dessa data em diante.

Texto oficial: Câmara, transcrição da API de discursos do deputado (consulta do dia, discurso pela hora);
Senado, página do pronunciamento (UrlTexto), do bloco "texto-integral" até o aviso "Este texto não substitui".

Grava em dados/tom/trabalho/<noite>/: fila.json, fontes.json e lotes/A<nn>.json e .txt (por parlamentar e data).
"""
import argparse
import html
import json
import os
import re
import sys
import textwrap
import urllib.parse
from collections import defaultdict

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RAIZ)
from coleta.fontes import CAMARA_API  # noqa: E402
from coleta.http import baixar, em_paralelo, json_de, porque  # noqa: E402

ORCAMENTO, MAXIMO = 170_000, 60       # caracteres e discursos por lote (os do piloto de 05/12/2026)
CABECALHO = re.compile(r"^(?:O SR\.|A SRA\.)[^()]{0,200}\([^()]{0,200}\)\s*[-–—]\s*")


def cfg():
    with open(os.path.join(RAIZ, "config", "site.json"), encoding="utf-8") as f:
        return json.load(f)


def pastas_rotulos(c=None):
    c = c or cfg()
    out = []
    for p in (c.get("tom") or {}).get("pastas") or ["dados/tom"]:
        out.append(p if os.path.isabs(p) else os.path.join(RAIZ, p))
    return out


def lidos(c=None):
    """Chaves que já têm rótulo em alguma pasta de rótulos."""
    ks = set()
    for pasta in pastas_rotulos(c):
        if not os.path.isdir(pasta):
            continue
        for n in os.listdir(pasta):
            if n.endswith(".json") and not n.startswith("_"):
                with open(os.path.join(pasta, n), encoding="utf-8") as f:
                    d = json.load(f)
                ks |= {r["k"] for r in (d.get("rotulos", []) if isinstance(d, dict) else d) if r.get("k")}
    return ks


def ler_recorte(origem, nome):
    if origem.startswith("http"):
        return json_de(origem + nome)
    with open(os.path.join(origem, nome), encoding="utf-8") as f:
        return json.load(f)


def alvos(origem, quem):
    """Parlamentares em exercício; com seguem_2027, só os que estão na composição de 2027 (TSE); com saem_2027, só os outros."""
    d = ler_recorte(origem, "parlamentares_dica.json")
    i = {c: n for n, c in enumerate(d["campos"])}
    out = []
    for pid, v in d["itens"].items():
        if not v[i["em_exercicio"]]:
            continue
        comp = v[i["composicao_2027"]] or ""
        segue = comp.startswith("Eleit") or comp.startswith("No Senado")
        if (quem == "seguem_2027" and not segue) or (quem == "saem_2027" and segue):
            continue
        out.append((pid, v[i["nome"]]))
    return sorted(out)


def fila(origem, quem, por_parl, limite, ja, prioridade=(), desde=""):
    por, quais, falhas = {}, alvos(origem, quem), []

    def um(pn):
        try:
            return ler_recorte(origem, f"discursos/{pn[0]}.json")["itens"]   # do mais recente ao mais antigo
        except Exception as e:
            if not (isinstance(e, FileNotFoundError) or "HTTP 404" in str(e)):   # sem arquivo: não tem discurso
                falhas.append(e)
            return []
    for (pid, nome), itens in em_paralelo(um, quais, 8):
        if isinstance(itens, Exception):
            falhas.append(itens)
            itens = []
        itens = itens[:por_parl] if por_parl and pid not in prioridade else itens
        por[pid] = [dict(it, pid=pid, nome=nome) for it in itens
                    if it["k"] not in ja and not it.get("tom") and (not desde or (it.get("d") or "") >= desde)]
    # fila vazia por falha de leitura não pode parecer fila vazia de verdade
    if falhas:
        print(f"aviso: {len(falhas)} de {len(quais)} listas de discursos não foram lidas: {porque(falhas)}", file=sys.stderr)
    if len(falhas) * 5 > len(quais):
        raise SystemExit("PARE: o site não entregou a lista de discursos de boa parte dos parlamentares.")
    escolhidos, rodada = [], 0
    for pid in prioridade:
        escolhidos += por.pop(pid, [])[:limite - len(escolhidos)]
    while len(escolhidos) < limite and any(len(v) > rodada for v in por.values()):
        vez = sorted((v[rodada] for v in por.values() if len(v) > rodada), key=lambda it: it["d"], reverse=True)
        escolhidos += vez[:limite - len(escolhidos)]
        rodada += 1
    return escolhidos, sum(len(v) for v in por.values())


def _limpo(t):
    from ferramentas.tom.conferir import c1
    return re.sub(r"\s+", " ", c1(t)).strip()


def textos_camara(grupo):
    """grupo: discursos do mesmo deputado no mesmo dia. Casa cada um pela hora (e pela ordem, se repetir)."""
    cod = grupo[0]["pid"].split("-")[1]
    d = grupo[0]["d"]
    q = urllib.parse.urlencode({"dataInicio": d, "dataFim": d, "ordenarPor": "dataHoraInicio", "ordem": "ASC", "itens": 100})
    api = json_de(f"{CAMARA_API}/deputados/{cod}/discursos?{q}").get("dados", [])
    vistos, por_chave = defaultdict(int), {}
    for x in api:
        dh = x.get("dataHoraInicio") or ""
        base = f"C{cod}-{dh[:10].replace('-', '')}{dh[11:16].replace(':', '')}"
        vistos[base] += 1
        k = base if vistos[base] == 1 else f"{base}-{vistos[base]}"
        por_chave[k] = _limpo(x.get("transcricao"))
    return {it["k"]: por_chave.get(it["k"], "") for it in grupo}


def texto_senado(url):
    h = baixar(url, cabecalhos={"Accept": "text/html"}).decode("utf-8", "replace")
    i = h.find('class="texto-integral"')
    if i < 0:
        return ""
    seg = h[i:]
    j = seg.find("Este texto não substitui")
    seg = seg[:j if j > 0 else 80000]
    return _limpo(html.unescape(re.sub(r"<[^>]+>", " ", seg[seg.find(">") + 1:])))


def baixar_textos(itens):
    grupos = defaultdict(list)
    for it in itens:
        grupos[(it["pid"], it["d"]) if it["k"].startswith("C") else it["k"]].append(it)

    def um(chave):
        g = grupos[chave]
        if g[0]["k"].startswith("C"):
            return textos_camara(g)
        return {g[0]["k"]: texto_senado(g[0]["u"]) if g[0].get("u") else ""}
    textos, falhas = {}, []
    for chave, r in em_paralelo(um, list(grupos), 4):
        if isinstance(r, Exception):
            falhas.append(f"{chave}: {r}")
        else:
            textos.update(r)
    return textos, falhas


def lotes(seq, pref, pasta, inicio=1):
    out, cur, tam = [], [], 0
    for d in seq:
        if cur and (tam + len(d["texto"]) > ORCAMENTO or len(cur) >= MAXIMO):
            out.append(cur)
            cur, tam = [], 0
        cur.append(d)
        tam += len(d["texto"])
    if cur:
        out.append(cur)
    os.makedirs(pasta, exist_ok=True)
    for n, lote in enumerate(out, inicio):
        nome = f"{pref}{n:02d}"
        with open(os.path.join(pasta, f"{nome}.json"), "w", encoding="utf-8") as f:
            json.dump([{"chave": d["k"], "data": d["d"], "tipo": d.get("t") or "", "texto": d["texto"]} for d in lote], f, ensure_ascii=False)
        with open(os.path.join(pasta, f"{nome}.txt"), "w", encoding="utf-8") as f:
            f.write(f"Lote {nome}: {len(lote)} discursos. Rotule cada um. Datas no formato AAAA-MM-DD.\n\n")
            for d in lote:
                f.write(f"=== chave: {d['k']} | data: {d['d']} | tipo: {d.get('t') or ''} ===\n")
                f.write("\n".join(textwrap.wrap(d["texto"], 150, break_long_words=False, break_on_hyphens=False)) + "\n\n")
    return [f"{pref}{n:02d}" for n in range(inicio, inicio + len(out))]


def principal():
    c = cfg()
    t = c.get("tom") or {}
    ap = argparse.ArgumentParser()
    ap.add_argument("--noite", required=True)
    ap.add_argument("--limite", type=int, default=t.get("por_noite") or 400)
    ap.add_argument("--por-parlamentar", type=int, default=t.get("por_parlamentar"))
    ap.add_argument("--parlamentares", default=t.get("parlamentares") or "seguem_2027", choices=["seguem_2027", "saem_2027", "todos"])
    ap.add_argument("--recortes", default=cfg()["endereco"] + "/recortes/")
    ap.add_argument("--prioridade", default=",".join(t.get("prioridade") or []))
    ap.add_argument("--desde", default=t.get("desde") or "")
    a = ap.parse_args()
    origem = a.recortes if a.recortes.startswith("http") else os.path.abspath(a.recortes) + os.sep
    trab = os.path.join(RAIZ, "dados", "tom", "trabalho", a.noite)
    ja = lidos(c)
    prioridade = [p.strip() for p in a.prioridade.split(",") if p.strip()]
    itens, na_fila = fila(origem, a.parlamentares, a.por_parlamentar, a.limite, ja, prioridade, a.desde)
    textos, falhas = baixar_textos(itens)
    for it in itens:
        it["texto"] = textos.get(it["k"], "")
    com = [it for it in itens if it["texto"]]
    os.makedirs(trab, exist_ok=True)
    with open(os.path.join(trab, "fontes.json"), "w", encoding="utf-8") as f:
        json.dump(itens, f, ensure_ascii=False)
    nomes = lotes(sorted(com, key=lambda d: (d["pid"] not in prioridade, d["pid"], d["d"], d.get("h") or "", d["k"])), "A",
                  os.path.join(trab, "lotes"))
    info = {"noite": a.noite, "na_fila": na_fila, "escolhidos": len(itens), "com_texto": len(com), "sem_texto": len(itens) - len(com),
            "caracteres": sum(len(d["texto"]) for d in com), "lotes_a": nomes, "falhas": falhas[:20], "ja_lidos": len(ja)}
    with open(os.path.join(trab, "fila.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print(json.dumps(info, ensure_ascii=False))


if __name__ == "__main__":
    principal()
