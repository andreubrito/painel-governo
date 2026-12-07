"""Base de dados dos discursos, das leituras do tom e da análise, num arquivo SQLite (com cópia em CSV).

Uso: python3 -m ferramentas.tom.base [--saida pasta] [--recortes dados/recortes] [--piloto pasta]

Junta o que hoje fica espalhado:
  - o registro oficial de cada discurso (dados/base/discursos, da coleta do painel);
  - o texto integral baixado para a leitura (dados/tom/trabalho/<noite>/fontes.json);
  - cada leitura, A e B, com rótulo, trecho e se passou no teste do trecho literal (leituras/a e leituras/b);
  - o rótulo final (as pastas de "tom.pastas" em config/site.json) e o método (_metodo.json);
  - a análise: resumo por parlamentar e por partido, com as mesmas regras do site (recortes/discursos.py).

Tabelas: parlamentares, discursos, leituras, rotulos, resumo_parlamentar, resumo_partido, metodo. A base é refeita
inteira a cada execução, numa pasta local, e só então copiada para --saida (padrão dados/tom/base). Os arquivos CSV
(rotulos.csv, parlamentares.csv, partidos.csv) vão para a mesma pasta. Nada disso entra no git.

--piloto: pasta do piloto de 05/12/2026 (discursos.json e leituras/), cujas chaves da Câmara eram por ordem; aqui elas
são trocadas pelas chaves estáveis (C<deputado>-<AAAAMMDDHHMM>) pela data e pela hora.
"""
import argparse
import csv
import glob
import json
import os
import shutil
import sqlite3
import tempfile
from collections import defaultdict

from ferramentas.tom.conferir import conferir
from ferramentas.tom.preparar import RAIZ, cfg, pastas_rotulos
from recortes import discursos as disc

ESQUEMA = """
CREATE TABLE parlamentares (pid TEXT PRIMARY KEY, nome TEXT, casa TEXT, partido TEXT, uf TEXT, em_exercicio INTEGER,
  composicao_2027 TEXT, voto_com_governo REAL, votos_com_orientacao INTEGER);
CREATE TABLE discursos (chave TEXT PRIMARY KEY, pid TEXT, casa TEXT, data TEXT, hora TEXT, tipo TEXT, fase TEXT,
  resumo TEXT, indexacao TEXT, comeco TEXT, url_texto TEXT, url_video TEXT, texto TEXT, texto_noite TEXT);
CREATE TABLE leituras (chave TEXT, noite TEXT, leitura TEXT, lote TEXT, rotulo TEXT, trecho TEXT, alvo TEXT,
  passou INTEGER, PRIMARY KEY (chave, noite, leitura));
CREATE TABLE rotulos (chave TEXT PRIMARY KEY, pid TEXT, data TEXT, rotulo TEXT, trecho TEXT, alvo TEXT,
  leituras INTEGER, lido_em TEXT);
CREATE TABLE resumo_parlamentar (pid TEXT PRIMARY KEY, discursos INTEGER, rotulados INTEGER, lidos INTEGER,
  apoia INTEGER, critica INTEGER, misto INTEGER, cita INTEGER, nao_trata INTEGER, sem_consenso INTEGER,
  sem_texto INTEGER, avaliam INTEGER, apoio_nos_discursos REAL, voto_com_governo REAL, lidos_de TEXT, lidos_ate TEXT);
CREATE TABLE resumo_partido (partido TEXT, casa TEXT, parlamentares INTEGER, com_porcentagem INTEGER,
  media_apoio_nos_discursos REAL, media_voto_com_governo REAL, lidos INTEGER, apoia INTEGER, critica INTEGER,
  misto INTEGER, cita INTEGER, nao_trata INTEGER, sem_consenso INTEGER, PRIMARY KEY (partido, casa));
CREATE TABLE metodo (chave TEXT PRIMARY KEY, valor TEXT);
CREATE INDEX discursos_pid ON discursos (pid, data);
CREATE INDEX rotulos_pid ON rotulos (pid, rotulo);
"""
CONTAGENS = ("apoia", "critica", "misto", "cita", "nao_trata", "sem_consenso", "sem_texto")


def _json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def parlamentares(recortes):
    d = _json(os.path.join(recortes, "parlamentares_dica.json"))
    i = {c: n for n, c in enumerate(d["campos"])}
    for pid, v in d["itens"].items():
        yield (pid, v[i["nome"]], v[i["casa"]], v[i["partido"]], v[i["uf"]], int(bool(v[i["em_exercicio"]])),
               v[i["composicao_2027"]], v[i["governismo"]], v[i["votos_com_orientacao"]])


def registro():
    """Discursos do registro oficial: chave -> linha, e (pid, data, hora) -> chaves na ordem da Casa."""
    out, por_hora = {}, defaultdict(list)
    for casa in ("camara", "senado"):
        p = os.path.join(RAIZ, "dados", "base", "discursos", f"{casa}.json")
        if not os.path.exists(p):
            continue
        for pid, v in _json(p).items():
            for it in v.get("itens", []):
                out[it["k"]] = {"chave": it["k"], "pid": pid, "casa": casa, "data": it.get("d"), "hora": it.get("h"),
                                "tipo": it.get("t"), "fase": it.get("f"), "resumo": it.get("r"), "indexacao": it.get("i"),
                                "comeco": it.get("a"), "url_texto": it.get("u"), "url_video": it.get("v")}
                por_hora[(pid, it.get("d"), it.get("h"))].append(it["k"])
    return out, por_hora


def chaves_do_piloto(piloto, por_hora):
    """Chave antiga do piloto -> chave estável. Câmara pela data e hora (na ordem, se repetir); Senado já é estável."""
    m, usados = {}, defaultdict(int)
    for d in sorted(_json(os.path.join(piloto, "discursos.json")), key=lambda x: (x["pid"], x["data"], x.get("hora") or "", x["chave"])):
        if not d["chave"].startswith("C"):
            m[d["chave"]] = d["chave"]
            continue
        lista = por_hora.get((d["pid"], d["data"], d.get("hora")), [])
        n = usados[(d["pid"], d["data"], d.get("hora"))]
        if n < len(lista):
            m[d["chave"]] = lista[n]
            usados[(d["pid"], d["data"], d.get("hora"))] += 1
    return m


def leituras_da_pasta(pasta_leituras, pasta_lotes, noite, troca=None):
    """Cada leitura (a e b), com 'passou' = passou no teste do trecho literal contra o próprio lote."""
    for quem in ("a", "b"):
        for arq in sorted(glob.glob(os.path.join(pasta_leituras, quem, "*.json"))):
            lote = os.path.splitext(os.path.basename(arq))[0]
            lei = _json(arq)
            ruins = set()
            lp = os.path.join(pasta_lotes, f"{lote}.json") if pasta_lotes else None
            if lp and os.path.exists(lp):
                ruins = {e.split(":")[0] for e in conferir(lei, _json(lp))}
            for r in lei if isinstance(lei, list) else []:
                if not isinstance(r, dict) or not r.get("chave"):
                    continue
                k = (troca or {}).get(r["chave"], None if troca else r["chave"])
                if not k:
                    continue
                yield (k, noite, quem, lote, r.get("rotulo"), (r.get("trechos") or [r.get("trecho") or ""])[0],
                       r.get("alvo") or "", 0 if r["chave"] in ruins else 1)


def montar(con, recortes, piloto):
    con.executescript(ESQUEMA)
    parl = list(parlamentares(recortes))
    con.executemany("INSERT INTO parlamentares VALUES (?,?,?,?,?,?,?,?,?)", parl)
    reg, por_hora = registro()
    textos = {}
    troca = chaves_do_piloto(piloto, por_hora) if piloto else {}
    if piloto:
        for d in _json(os.path.join(piloto, "discursos.json")):
            if d["chave"] in troca and d.get("texto"):
                textos[troca[d["chave"]]] = (d["texto"], "2026-12-05")
    for fontes in sorted(glob.glob(os.path.join(RAIZ, "dados", "tom", "trabalho", "*", "fontes.json"))):
        noite = os.path.basename(os.path.dirname(fontes))
        for d in _json(fontes):
            if d.get("texto"):
                textos[d["k"]] = (d["texto"], noite)
    linhas = []
    for k, r in reg.items():
        t, n = textos.get(k, (None, None))
        linhas.append(tuple(r[c] for c in ("chave", "pid", "casa", "data", "hora", "tipo", "fase", "resumo", "indexacao",
                                            "comeco", "url_texto", "url_video")) + (t, n))
    con.executemany("INSERT INTO discursos VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", linhas)

    lei = []
    if piloto:
        lei += leituras_da_pasta(os.path.join(piloto, "leituras"), None, "2026-12-05", troca)
    for trab in sorted(glob.glob(os.path.join(RAIZ, "dados", "tom", "trabalho", "*"))):
        lei += leituras_da_pasta(os.path.join(trab, "leituras"), os.path.join(trab, "lotes"), os.path.basename(trab))
    con.executemany("INSERT OR REPLACE INTO leituras VALUES (?,?,?,?,?,?,?,?)", lei)

    rot, metodo = {}, {}
    for pasta in pastas_rotulos():
        for arq in sorted(glob.glob(os.path.join(pasta, "*.json"))):
            if os.path.basename(arq).startswith("_"):
                metodo.update(_json(arq))
                continue
            d = _json(arq)
            for r in d.get("rotulos", []) if isinstance(d, dict) else d:
                if r.get("k") in reg and (not r.get("d") or r["d"] == reg[r["k"]]["data"]):
                    rot[r["k"]] = (r["k"], reg[r["k"]]["pid"], reg[r["k"]]["data"], r["rotulo"], r.get("trecho"),
                                   r.get("alvo"), r.get("leituras"), r.get("lido_em") or (d.get("lido_em") if isinstance(d, dict) else None))
    con.executemany("INSERT INTO rotulos VALUES (?,?,?,?,?,?,?,?)", list(rot.values()))
    con.executemany("INSERT INTO metodo VALUES (?,?)", [(k, json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v)
                                                       for k, v in metodo.items()])

    # Análise, com as mesmas regras do site.
    por_pid = defaultdict(list)
    for k, r in sorted(reg.items(), key=lambda kv: (kv[1]["data"] or "", kv[1]["hora"] or "", kv[0])):
        x = {"d": r["data"]}
        if k in rot:
            x["tom"] = rot[k][3]
        por_pid[r["pid"]].append(x)
    info = {p[0]: p for p in parl}
    resumos, linhas = {}, []
    for pid, itens in por_pid.items():
        s = disc.resumo(itens)
        resumos[pid] = s
        c = s["cont"]
        voto = info.get(pid, [None] * 9)[7]
        linhas.append((pid, s["n"], s["rotulados"], s["lidos"]) + tuple(c.get(r, 0) for r in CONTAGENS)
                      + (s["avaliam"], s["apoio"], voto, s["lidos_de"], s["lidos_ate"]))
    con.executemany("INSERT INTO resumo_parlamentar VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", linhas)
    grupos = defaultdict(list)
    for pid, p in info.items():
        if p[5] and pid in resumos and resumos[pid]["rotulados"]:
            grupos[(p[3], p[2])].append(pid)
    linhas = []
    for (sigla, casa), pids in sorted(grupos.items()):
        m = disc.media_partido([resumos[p] for p in pids])
        votos = [info[p][7] for p in pids if info[p][7] is not None]
        linhas.append((sigla, casa, len(pids), m["n"], m["media"], round(sum(votos) / len(votos), 1) if votos else None,
                       m["lidos"]) + tuple(m["cont"].get(r, 0) for r in CONTAGENS[:6]))
    con.executemany("INSERT INTO resumo_partido VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", linhas)
    con.commit()


def csvs(con, pasta):
    consultas = {
        "rotulos.csv": """SELECT d.data, p.nome AS parlamentar, p.partido, p.uf, p.casa, d.tipo, r.rotulo, r.trecho, r.alvo,
                          r.leituras, r.lido_em, d.resumo, d.url_texto, r.chave
                          FROM rotulos r JOIN discursos d USING (chave) LEFT JOIN parlamentares p ON p.pid = r.pid
                          ORDER BY p.nome, d.data""",
        "parlamentares.csv": """SELECT p.nome, p.partido, p.uf, p.casa, p.em_exercicio, p.composicao_2027, s.*
                                FROM resumo_parlamentar s JOIN parlamentares p USING (pid) ORDER BY p.casa, p.nome""",
        "partidos.csv": "SELECT * FROM resumo_partido ORDER BY casa, partido",
    }
    for nome, q in consultas.items():
        cur = con.execute(q)
        with open(os.path.join(pasta, nome), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow([c[0] for c in cur.description])
            w.writerows(cur)


def principal():
    c = cfg()
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", default=(c.get("tom") or {}).get("base_em") or "dados/tom/base")
    ap.add_argument("--recortes", default="dados/recortes")
    ap.add_argument("--piloto", default=None)
    a = ap.parse_args()
    saida = a.saida if os.path.isabs(a.saida) else os.path.join(RAIZ, a.saida)
    recortes = a.recortes if os.path.isabs(a.recortes) else os.path.join(RAIZ, a.recortes)
    with tempfile.TemporaryDirectory() as tmp:
        db = os.path.join(tmp, "discursos.sqlite")
        con = sqlite3.connect(db)
        montar(con, recortes, a.piloto)
        csvs(con, tmp)
        conta = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                 for t in ("parlamentares", "discursos", "leituras", "rotulos", "resumo_parlamentar", "resumo_partido")}
        conta["com_texto"] = con.execute("SELECT COUNT(*) FROM discursos WHERE texto IS NOT NULL").fetchone()[0]
        con.close()
        os.makedirs(saida, exist_ok=True)
        for n in ("discursos.sqlite", "rotulos.csv", "parlamentares.csv", "partidos.csv"):
            shutil.copyfile(os.path.join(tmp, n), os.path.join(saida, n))
    print(json.dumps(dict(conta, saida=saida), ensure_ascii=False))


if __name__ == "__main__":
    principal()
