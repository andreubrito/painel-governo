"""Confere uma leitura do tom contra o lote: python3 -m ferramentas.tom.conferir <leitura.json> <lote.json>

Reprova rótulo fora da lista, número errado de trechos, trecho que não está no texto oficial letra por letra
(com aspas, travessões e espaços normalizados), alvo fora da regra e chave faltando, repetida ou de fora do lote.
"""
import json
import re
import sys
import unicodedata

ROTULOS = {"apoia", "critica", "misto", "cita", "nao_trata"}


def c1(s):
    """Troca os caracteres de controle C1 (U+0080 a U+009F), sobra de texto do Windows lido como Latin-1, pelo
    caractere que o Windows queria (U+0097 vira travessão, U+0093 e U+0094 viram aspas). Os sem equivalente saem."""
    def um(m):
        try:
            return bytes([ord(m.group())]).decode("cp1252")
        except UnicodeDecodeError:
            return ""
    return re.sub("[\x80-\x9f]", um, s or "")


def norm(s):
    s = unicodedata.normalize("NFC", c1(s))
    s = s.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    s = s.replace("–", "-").replace("—", "-").replace(" ", " ")
    return re.sub(r"\s+", " ", s).strip()


def conferir(leitura, lote):
    if not isinstance(leitura, list):
        return ["o arquivo deve ser uma lista"]
    erros, vistos = [], set()
    textos = {d["chave"]: norm(d["texto"]) for d in lote}
    for r in leitura:
        c = r.get("chave")
        if c not in textos:
            erros.append(f"{c}: chave fora do lote")
            continue
        if c in vistos:
            erros.append(f"{c}: chave repetida")
        vistos.add(c)
        rot, tr, alvo = r.get("rotulo"), r.get("trechos"), r.get("alvo") or ""
        if rot not in ROTULOS:
            erros.append(f"{c}: rótulo '{rot}' fora da lista")
            continue
        if not isinstance(tr, list):
            erros.append(f"{c}: 'trechos' deve ser lista")
            continue
        quer = 0 if rot == "nao_trata" else 2 if rot == "misto" else 1
        if len(tr) != quer:
            erros.append(f"{c}: '{rot}' pede {quer} trecho(s), veio {len(tr)}")
        for t in tr:
            t2 = norm(t)
            if not 30 <= len(t2) <= 300:
                erros.append(f"{c}: trecho com {len(t2)} caracteres (30 a 300)")
            if t2 not in textos[c]:
                erros.append(f"{c}: trecho não está no texto, letra por letra: {t2[:80]}")
        if rot == "nao_trata" and alvo:
            erros.append(f"{c}: 'alvo' deve ficar vazio em nao_trata")
        if rot != "nao_trata" and not (alvo and len(alvo.split()) <= 6):
            erros.append(f"{c}: 'alvo' com 1 a 6 palavras")
    for c in textos:
        if c not in vistos:
            erros.append(f"{c}: faltou no arquivo")
    return erros


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        lei = json.load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        lote = json.load(f)
    e = conferir(lei, lote)
    if e:
        print(f"{len(e)} problema(s):")
        for x in e:
            print(" -", x)
        sys.exit(1)
    print(f"passou: {len(lei)} discursos")
