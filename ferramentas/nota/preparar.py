"""Baixa os fatos de hoje e a última nota, e mostra tudo a quem vai escrever.

Uso: python3 -m ferramentas.nota.preparar
Os dois vêm do que a rotina guarda no GitHub (artefatos nota-fatos e nota-publicada), e não do site, que pode pedir login. Precisa do gh.
Grava dados/nota/fatos.json (os fatos, com o começo do texto de cada notícia) e dados/nota/ontem.json (a última nota publicada).
Sai com código 2, sem nada a escrever, quando os dados da manhã ainda não são de hoje, quando não há fato ou quando a nota de hoje já está no ar.
"""
import datetime as dt
import io
import json
import os
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor

from ferramentas.nota.noticias import agencia, texto

FUSO = dt.timezone(dt.timedelta(hours=-3))
PASTA, REPO = "dados/nota", "andreubrito/painel-governo"


def gh(caminho):
    r = subprocess.run(["gh", "api", caminho], capture_output=True)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).decode("utf-8", "replace").strip()[:300])
    return r.stdout


def do_pacote(zipado):
    """{nome do arquivo: conteúdo} dos JSON de um artefato."""
    with zipfile.ZipFile(io.BytesIO(zipado)) as z:
        return {os.path.basename(n): json.loads(z.read(n)) for n in z.namelist() if n.endswith(".json")}


def guardado(nome, execucao=None):
    """Os arquivos do artefato mais novo com esse nome, deixado por uma rotina da main (ou por uma execução certa)."""
    onde = f"repos/{REPO}/actions/runs/{execucao}/artifacts" if execucao else f"repos/{REPO}/actions/artifacts"
    l = [x for x in json.loads(gh(f"{onde}?name={nome}&per_page=20"))["artifacts"] if not x["expired"] and (x.get("workflow_run") or {}).get("head_branch") == "main"]
    return do_pacote(gh(f"repos/{REPO}/actions/artifacts/{max(l, key=lambda x: x['created_at'])['id']}/zip")) if l else {}


def mais_nova(*notas):
    return max((n for n in notas if n and n.get("dia")), key=lambda n: (n["dia"], n.get("hora") or ""), default={})


def gravar(nome, d):
    os.makedirs(PASTA, exist_ok=True)
    with open(os.path.join(PASTA, nome), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def abrir(fatos):
    for f in fatos:
        try:
            f["noticia"] = texto(f["url"])
        except Exception as e:       # sem o texto, a notícia sai da lista: o título sozinho engana
            f["fora"] = f"{type(e).__name__}: {e}"


def main():
    hoje = dt.datetime.now(FUSO).date().isoformat()
    da_rotina = guardado("nota-fatos")
    doc, ultima = da_rotina.get("fatos.json") or {}, mais_nova(da_rotina.get("nota.json"), guardado("nota-publicada").get("nota.json"))
    if doc.get("dia") != hoje:
        print(f"PARE: os fatos da última rotina são de {doc.get('dia')}, e hoje é {hoje}. A rotina da manhã não terminou ou falhou.")
        return 2
    if not doc.get("fatos"):
        print(f"PARE: a rotina não deixou fatos para hoje. {doc.get('erro') or ''}")
        return 2
    if ultima.get("dia") == hoje and "--de-novo" not in sys.argv:
        print("PARE: a nota de hoje já está no ar.")
        return 2
    por = {}
    for f in doc["fatos"]:
        if agencia(f["url"]):
            por.setdefault(agencia(f["url"]), []).append(f)
    with ThreadPoolExecutor(4) as ex:   # uma fila por agência: a pausa que uma pede não atrasa as outras
        list(ex.map(abrir, por.values()))
    fora = [f for f in doc["fatos"] if f.get("fora")]
    doc["fatos"] = [f for f in doc["fatos"] if not f.get("fora")]
    gravar("fatos.json", doc)
    gravar("ontem.json", ultima)
    print(f"DIA {doc['dia']}. Novo é o que saiu desde {doc['desde']}.\n")
    for f in doc["fatos"]:
        print(f"[{f['id']}] {'NOVO' if f['novo'] else 'em curso'}{', já está no quadro Hoje' if f['quadro'] else ''}\n  {f['texto']}")
        for nome, k in (("O que faz", "faz"), ("Regra", "regra"), ("Começo da notícia", "noticia")):
            if f.get(k):
                print(f"  {nome}: {f[k]}")
    if fora:
        print("\nNotícias que não abriram e ficaram de fora: " + "; ".join(f["id"] for f in fora))
    if ultima.get("frases"):
        print(f"\nÚLTIMA NOTA PUBLICADA ({ultima['dia']}), para não repetir: " + " ".join("".join(p if isinstance(p, str) else p[0] for p in f) for f in ultima["frases"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
