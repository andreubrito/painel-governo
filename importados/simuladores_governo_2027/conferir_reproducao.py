#!/usr/bin/env python3
"""Confere se o que foi refeito é igual ao original do pacote.

Uso, na raiz do pacote:
    python3 conferir_reproducao.py            compara coalizoes/dados/proc e coalizoes/saida com MANIFESTO.json
    python3 conferir_reproducao.py --gravar   regrava o MANIFESTO.json com o estado atual (use só se quiser um novo ponto de referência)

A data de geração gravada nos arquivos e o sufixo ?v= dos endereços mudam a cada montagem.
O conferidor separa "idêntico", "igual, fora a data de geração" e "DIFERENTE"."""
import hashlib, json, os, re, sys
RAIZ = os.path.dirname(os.path.abspath(__file__)); MAN = os.path.join(RAIZ, "MANIFESTO.json")
PASTAS = ["coalizoes/dados/proc", "coalizoes/saida"]

def assinaturas(caminho):
    b = open(caminho, "rb").read(); bruto = hashlib.md5(b).hexdigest(); norm = bruto
    if caminho.endswith((".js", ".html", ".json")):
        t = b.decode("utf-8", errors="replace")
        t = re.sub(r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}", "DATA", t); t = re.sub(r"\?v=[0-9a-f]{16}", "?v=H", t)
        norm = hashlib.md5(t.encode("utf-8")).hexdigest()
    return {"md5": bruto, "md5_sem_data": norm, "bytes": len(b)}

def varre():
    out = {}
    for p in PASTAS:
        for raiz, _, arqs in os.walk(os.path.join(RAIZ, p)):
            for a in sorted(arqs):
                if a.startswith(".") or a.endswith(".pyc"): continue
                c = os.path.join(raiz, a); out[os.path.relpath(c, RAIZ).replace(os.sep, "/")] = assinaturas(c)
    return dict(sorted(out.items()))

if "--gravar" in sys.argv:
    m = varre(); json.dump(m, open(MAN, "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(f"MANIFESTO.json gravado: {len(m)} arquivos"); sys.exit(0)

ref = json.load(open(MAN, encoding="utf-8")); agora = varre()
iguais = so_data = 0; problemas = []
for rel, r in ref.items():
    a = agora.get(rel)
    if a is None: problemas.append(f"faltando:  {rel}")
    elif a["md5"] == r["md5"]: iguais += 1
    elif a["md5_sem_data"] == r["md5_sem_data"]: so_data += 1
    else: problemas.append(f"DIFERENTE: {rel} ({r['bytes']} -> {a['bytes']} bytes)")
novos = [rel for rel in agora if rel not in ref]
print(f"{len(ref)} arquivos de referência: {iguais} idênticos, {so_data} iguais fora a data de geração, {len(problemas)} com problema.")
for p in problemas: print("  " + p)
if novos: print("arquivos que não estavam no pacote: " + ", ".join(novos))
print("RESULTADO: " + ("reprodução conferida" if not problemas else "há diferenças"))
sys.exit(1 if problemas else 0)
