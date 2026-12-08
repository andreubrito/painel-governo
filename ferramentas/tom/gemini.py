"""Leitura do tom por outro modelo, pela linha de comando dele (Antigravity CLI `agy` ou Gemini CLI `gemini`).

Roda no computador de quem tem a assinatura, sem chave de API: o programa chama o modelo em modo automático
(`-p`, saída JSON), um pedido por lote, com as mesmas instruções (INSTRUCOES.md) e os mesmos lotes que o Sonnet lê.
Lote grande vai em mais de um pedido (até 110 mil bytes cada, abaixo do teto da linha de comando).
Cada resposta passa pelo mesmo teste do trecho literal (conferir.py); o que reprova ou falta volta ao modelo, só
esses discursos, até duas vezes. O que ainda reprovar fica fora do arquivo e volta à fila no bloco seguinte.

Uso (na pasta do repositório, ou numa pasta com gemini.py, conferir.py e INSTRUCOES.md lado a lado):
  python3 gemini.py --lotes PASTA/lotes --saida PASTA/leituras/a [--so G01,G02] [--comando agy] [--modelo NOME]
                    [--paralelo 2] [--teste]

--teste lê só o primeiro lote, para conferir a instalação e o login.
Grava <saida>/<lote>.json (lista na ordem do lote, cada item com "modelo") e <saida>/_registro.jsonl (tempo,
tentativas e uso de cada pedido). Lote já lido e aprovado não é lido de novo.
Funciona com o Python 3.9 do macOS, sem pacote extra.
"""
import argparse
import concurrent.futures
import glob
import json
import os
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
try:
    from ferramentas.tom.conferir import c1, conferir
except ImportError:  # rodando solto, ao lado de conferir.py
    sys.path.insert(0, AQUI)
    from conferir import c1, conferir  # noqa: E402

ABERTURA = (
    "Você vai rotular discursos de parlamentares. Não use ferramentas, não leia nem grave arquivos e não rode "
    "comandos: tudo o que precisa está nesta mensagem. Responda só com a lista JSON descrita em \"Saída\", um "
    "objeto por discurso, na ordem do lote, sem nenhum texto antes ou depois e sem cercas de código.\n\n")


def instrucoes(caminho):
    with open(caminho, encoding="utf-8") as f:
        t = f.read()
    # o passo de rodar conferir.py é do programa, não do modelo
    return t.split("Depois rode `python3 -m ferramentas.tom.conferir")[0].rstrip() + "\n"


def texto_lote(itens):
    partes = [f"Lote com {len(itens)} discursos. Rotule cada um.\n"]
    for d in itens:
        # c1: o modelo não devolve os caracteres de controle do texto do Windows (U+0097 etc.); vai o travessão
        # e as aspas que o texto queria, e conferir.py compara os dois lados já limpos
        partes.append(f"=== chave: {d['chave']} | data: {d['data']} | tipo: {d.get('tipo') or ''} ===\n{c1(d['texto'])}\n")
    return "\n".join(partes)


def pedacos(itens, limite):
    """Divide o lote em pedidos de até `limite` bytes de texto (a linha de comando tem teto de tamanho)."""
    out, cur, tam = [], [], 0
    for d in itens:
        n = len(d["texto"].encode("utf-8")) + 200
        if cur and tam + n > limite:
            out.append(cur)
            cur, tam = [], 0
        cur.append(d)
        tam += n
    return out + ([cur] if cur else [])


def extrair_lista(s):
    s = (s or "").strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[1] if "\n" in s else ""
        s = s.rsplit("```", 1)[0]
    i, j = s.find("["), s.rfind("]")
    if i < 0 or j < i:
        raise ValueError("a resposta não tem uma lista JSON")
    return json.loads(s[i:j + 1])


def chamar(comando, modelo, prompt, tempo_max):
    cmd = [comando, "-p", prompt, "--output-format", "json"]
    if modelo:
        cmd += ["--model", modelo]
    ini = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=tempo_max)
    seg = round(time.time() - ini, 1)
    saida = (r.stdout or "").strip()
    try:
        env = json.loads(saida)
    except ValueError:
        env = {"response": saida}
    if r.returncode != 0 or env.get("error"):
        raise RuntimeError(f"saída {r.returncode}: {env.get('error') or (r.stderr or '')[-500:]}")
    uso = env.get("usage") or env.get("stats") or {}
    return env.get("response") or "", seg, uso


def ler_lote(arq, a, instr):
    nome = os.path.splitext(os.path.basename(arq))[0]
    destino = os.path.join(a.saida, f"{nome}.json")
    with open(arq, encoding="utf-8") as f:
        lote = json.load(f)
    if os.path.exists(destino):
        with open(destino, encoding="utf-8") as f:
            if not conferir(json.load(f), lote):
                return {"lote": nome, "situacao": "já lido"}
    rotulo_modelo = f"{os.path.basename(a.comando)}:{a.modelo or 'padrao'}"
    por_chave, faltam, problemas, registro = {}, list(lote), [], []
    for tentativa in range(1, a.tentativas + 1):
        for parte in pedacos(faltam, a.max_bytes - len((ABERTURA + instr).encode("utf-8"))):
            prompt = ABERTURA + instr + "\n# Lote\n\n" + texto_lote(parte)
            quer = {d["chave"] for d in parte}
            meus = [e for e in problemas if e.split(":")[0] in quer]
            if meus:
                prompt += ("\n# Atenção\n\nNuma leitura anterior destes discursos o teste apontou os problemas abaixo. "
                           "Corrija-os (o trecho tem de ser cópia letra por letra do texto, de 30 a 300 caracteres):\n- "
                           + "\n- ".join(meus[:60]) + "\n")
            try:
                resp, seg, uso = chamar(a.comando, a.modelo, prompt, a.tempo_max)
                lista = extrair_lista(resp)
            except Exception as e:  # noqa: BLE001 — falha de um pedido não derruba os outros
                registro.append({"tentativa": tentativa, "discursos": len(parte), "erro": str(e)[:500]})
                continue
            registro.append({"tentativa": tentativa, "discursos": len(parte), "segundos": seg, "uso": uso})
            for r in lista if isinstance(lista, list) else []:
                if isinstance(r, dict) and r.get("chave") in quer:
                    por_chave[r["chave"]] = dict(r, modelo=rotulo_modelo)
        atual = [por_chave[d["chave"]] for d in lote if d["chave"] in por_chave]
        erros = conferir(atual, lote)
        ruins = {e.split(":")[0] for e in erros}
        problemas = [e for e in erros if "faltou no arquivo" not in e]
        for c in ruins:
            por_chave.pop(c, None)
        faltam = [d for d in lote if d["chave"] not in por_chave]
        if not faltam:
            break
    final = [por_chave[d["chave"]] for d in lote if d["chave"] in por_chave]
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(final, f, ensure_ascii=False, indent=1)
    res = {"lote": nome, "discursos": len(lote), "aprovados": len(final), "sem_leitura": len(lote) - len(final),
           "tentativas": registro}
    with open(os.path.join(a.saida, "_registro.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(dict(res, quando=time.strftime("%Y-%m-%d %H:%M:%S")), ensure_ascii=False) + "\n")
    return res


def principal():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lotes", required=True, help="pasta com os lotes (.json)")
    ap.add_argument("--saida", required=True, help="pasta das leituras")
    ap.add_argument("--so", default="", help="só estes lotes, separados por vírgula")
    ap.add_argument("--comando", default="agy", help="agy (Antigravity CLI) ou gemini (Gemini CLI)")
    ap.add_argument("--modelo", default="")
    ap.add_argument("--instrucoes", default="")
    ap.add_argument("--paralelo", type=int, default=2)
    ap.add_argument("--tentativas", type=int, default=3)
    ap.add_argument("--tempo-max", type=int, default=1200)
    ap.add_argument("--max-bytes", type=int, default=110000, help="tamanho máximo de cada pedido")
    ap.add_argument("--teste", action="store_true")
    a = ap.parse_args()
    instr_arq = a.instrucoes or next(p for p in (os.path.join(AQUI, "INSTRUCOES.md"),
                                                 os.path.join(os.getcwd(), "ferramentas", "tom", "INSTRUCOES.md"))
                                     if os.path.exists(p))
    instr = instrucoes(instr_arq)
    os.makedirs(a.saida, exist_ok=True)
    arqs = sorted(glob.glob(os.path.join(a.lotes, "*.json")))
    so = {x.strip() for x in a.so.split(",") if x.strip()}
    if so:
        arqs = [p for p in arqs if os.path.splitext(os.path.basename(p))[0] in so]
    if a.teste:
        arqs = arqs[:1]
    print(f"{len(arqs)} lote(s) com {a.comando}{' ' + a.modelo if a.modelo else ''}", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, a.paralelo)) as ex:
        for res in ex.map(lambda p: ler_lote(p, a, instr), arqs):
            print(json.dumps({k: v for k, v in res.items() if k != "tentativas"}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    principal()
