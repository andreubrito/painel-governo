"""Lotes, teste automático, montagem e reescrita dos textos de "O que mudou no projeto" e "O que estava em jogo".

Uso, na ordem de RODADA.md:
  python -m ferramentas.explica.rodada lotes --tipo mudancas --limite 60 --nome bloco-1   separa os que faltam, em lotes para os agentes
  python -m ferramentas.explica.rodada conferir dados/explica/rascunhos/LOTE.json          teste automático (sai com erro se reprovar)
  python -m ferramentas.explica.rodada montar                                              grava em textos/ o que passou nas duas leituras
  python -m ferramentas.explica.rodada refazer                                             separa os reprovados para uma reescrita só

Lote de projeto começa com "m-" e o de votação com "v-". Tudo em dados/explica/ fica fora do git; o que vai ao repositório é
textos/mudancas/<chave>.json e textos/votacoes/<votação>.json, com a conferência de cada um, e a lista dos que ficaram sem texto.
"""
import argparse
import datetime as dt
import glob
import hashlib
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RAIZ)
from ferramentas.explica.textos import PASTA, gravar, ler  # noqa: E402
from ferramentas.resumos.conferir import conferir_texto, numeros_da_fonte  # noqa: E402
from ferramentas.resumos.preparar import BRASILIA  # noqa: E402

TIPOS = {"m": "mudancas", "v": "votacoes"}
SAIDA = {t: os.path.join(RAIZ, "textos", t) for t in TIPOS.values()}
SEM = "sem-texto.json"
LIMITES = {"texto": (3, 450), "titulo": (1, 80), "trecho": (1, 260), "contexto": (2, 300)}
POR_LOTE, POR_LOTE_CARACTERES = {"mudancas": 28, "votacoes": 45}, 175000     # o lote para no que chegar primeiro; cada agente gasta uns 120 mil tokens só para começar, e lote pequeno sai caro
_PASSADO = re.compile(r"^(?:[A-ZÀ-Ý][\wÀ-ÿ]*(?:ou|eu|iu|uiu|ôs|ez|oi|ve|is)|Pôs|Deu|Fez)\b")
_VEDADAS = {"texto": r"\b(?:o relator|a relatora|o texto|a vers[ãa]o|o substitutivo|art\.|artigo \d|inciso [IVX]|§)",
            "titulo": r"\b(?:destaque|trecho|art\.|inciso|emendas? (?:n[º°o.]|de plen|do relator|do senado|da c[âa]mara|aglutinativa))|§",
            "trecho": r"\b(?:vot(?:ar|ou|o) (?:sim|n[ãa]o)|destaque|DTQ|(?<!emenda de )(?<!emendas de )bancadas?)\b",
            "contexto": r"\b(?:vot(?:ar|ou|o) (?:sim|n[ãa]o)|destaque|DTQ|(?<!emenda de )(?<!emendas de )bancadas?)\b"}


def id_de(r):
    return r.get("chave") or r.get("id")


def tipo_do_lote(nome):
    return TIPOS[os.path.basename(nome).replace("refazer-", "")[0]]


def fonte_de(tipo, i):
    try:
        with open(os.path.join(PASTA, tipo, "fontes", i + ".txt"), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def assinatura(tipo, reg):
    """O que o texto leu: se a versão oficial muda, a assinatura muda e o item volta à fila."""
    x = [[e["onde"], e["de"][2], e["para"][2]] for e in reg.get("etapas") or []] if tipo == "mudancas" else [reg.get("url"), reg.get("frase")]
    return hashlib.sha1(json.dumps(x).encode()).hexdigest()[:12]


def indice(tipo):
    return {os.path.basename(f)[:-5]: ler(f) for f in glob.glob(os.path.join(PASTA, tipo, "indice", "*.json"))}


# ------------------------------------------------------------------ lotes
def fila(tipo):
    """Os que têm fonte e ainda não têm texto (ou têm de uma versão superada), do mais recente para o mais antigo."""
    sem, saida = ler(os.path.join(SAIDA[tipo], SEM), {}), []
    for i, reg in indice(tipo).items():
        if reg.get("erro") or not reg.get("fonte_tam"):
            continue
        a, pronto = assinatura(tipo, reg), ler(os.path.join(SAIDA[tipo], i + ".json"), {})
        if pronto.get("assinatura") == a or (sem.get(i) or {}).get("assinatura") == a:
            continue
        data = max(e["para"][1] or "" for e in reg["etapas"]) if tipo == "mudancas" else reg["data"]
        saida.append((data, i, reg["fonte_tam"]))
    return sorted(saida, reverse=True)


def _cestos(alvo, tipo):
    """Divide [(…, id, caracteres)] em lotes que respeitam os dois limites: itens e caracteres de fonte."""
    n = -(-len(alvo) // POR_LOTE[tipo])
    # os maiores primeiro, cada um no lote mais vazio: os agentes terminam juntos
    while alvo:
        cestos = [[] for _ in range(n)]
        for x in sorted(alvo, key=lambda x: -x[2]):
            min((c for c in cestos if len(c) < POR_LOTE[tipo]), key=lambda c: sum(y[2] for y in c)).append(x)
        if max(sum(y[2] for y in c) for c in cestos) <= POR_LOTE_CARACTERES or n >= len(alvo):
            return cestos
        n += 1
    return []


def lotes(tipo, limite, nome):
    ja = {k for f in glob.glob(os.path.join(PASTA, "lotes", "*.txt")) for k in open(f, encoding="utf-8").read().split()}
    alvo = [x for x in fila(tipo) if x[1] not in ja][:limite]
    saida = []
    for k, c in enumerate(_cestos(alvo, tipo), 1):
        lote = f"{tipo[0]}-{nome}-{k:02d}"
        gravar(os.path.join(PASTA, "lotes", lote + ".txt"), "\n".join(x[1] for x in c) + "\n")
        saida.append(lote)
        print(lote, len(c), "itens,", sum(x[2] for x in c), "caracteres")
    print(f"{len(alvo)} itens em {len(saida)} lotes, {sum(x[2] for x in alvo)} caracteres; faltam na fila {len(fila(tipo))}")
    return saida


# ------------------------------------------------------------------ teste automático
def _campo(campo, texto, fonte):
    erros = conferir_texto(campo, texto, fonte, *numeros_da_fonte(fonte), limite=LIMITES[campo])
    m = re.search(_VEDADAS[campo], texto or "", re.I)
    return erros + ([f"{campo}: não use '{m[0]}'"] if m else [])


def _antes_e_depois(texto, fonte):
    """"de 1 para 2 anos": o primeiro número tem de estar no que era ou saiu, e o segundo no que ficou ou entrou."""
    era = " ".join(re.findall(r"^\s*(?:ERA|SAIU): (.*)$", fonte, re.M) + re.findall(r"^\[SAIU\][^\n]*\n((?:  .*\n?)*)", fonte, re.M))
    ficou = " ".join(re.findall(r"^\s*(?:FICOU|ENTROU): (.*)$", fonte, re.M) + re.findall(r"^\[ENTROU\][^\n]*\n((?:  .*\n?)*)", fonte, re.M))
    erros = []
    for a, b in re.findall(r"\bde (?:R\$ ?)?(\d[\d.,]*)[^.;,]{0,40}? para (?:R\$ ?)?(\d[\d.,]*)", texto or ""):
        for x, onde, nome in ((a, era, "ERA nem em SAIU"), (b, ficou, "FICOU nem em ENTROU")):
            if re.sub(r"\D", "", x).lstrip("0") not in {re.sub(r"\D", "", t).lstrip("0") for t in re.findall(r"\d[\d.,]*", onde)}:
                erros.append(f"texto: '{x}' em 'de {a} para {b}' não está em {nome}")
    return erros


def conferir_item(tipo, r):
    i, erros = id_de(r), []
    fonte = fonte_de(tipo, i)
    if not fonte:
        return ["fonte ausente"]
    if tipo == "mudancas":
        partes = re.split(r"(?m)^=== ETAPA (\d+): .*===$", fonte)
        por = {int(n): t for n, t in zip(partes[1::2], partes[2::2])}
        dadas = {e.get("n"): e for e in r.get("etapas") or []}
        if set(dadas) != set(por):
            return [f"etapas {sorted(str(x) for x in dadas)} no texto e {sorted(por)} na fonte"]
        for n, e in dadas.items():
            t = e.get("texto")
            if e.get("so_redacao"):
                continue
            if not t:
                erros.append(f"etapa {n}: sem texto")
                continue
            es = _campo("texto", t, por[n]) + _antes_e_depois(t, por[n])
            if not _PASSADO.match(t):
                es.append("texto: não começa por verbo no passado")
            if not t.rstrip().endswith("."):
                es.append("texto: sem ponto no fim")
            erros += [f"etapa {n}, {x}" for x in es]
        return erros
    if r.get("trecho") is None:
        return [] if r.get("sem_base") else ["sem texto e sem explicação em 'sem_base'"]
    for c in ("titulo", "trecho", "contexto"):
        if c != "contexto" and not r.get(c):
            erros.append(f"{c}: vazio")
        elif r.get(c):
            erros += _campo(c, r[c], fonte)
    if (r.get("titulo") or "x").endswith("."):
        erros.append("titulo: ponto no fim")
    if not re.match(r"[a-zà-ÿ]", r.get("trecho") or "x") or (r.get("trecho") or "").endswith("."):
        erros.append("trecho: tem de começar com verbo em minúscula e terminar sem ponto")
    return erros


def conferir(arquivos):
    ruim = 0
    for f in arquivos:
        tipo, lote = tipo_do_lote(f), ler(f)
        if lote is None:
            print(f, "não é JSON válido")
            return 1
        esperado = open(os.path.join(PASTA, "lotes", os.path.basename(f)[:-5] + ".txt"), encoding="utf-8").read().split()
        falta = [k for k in esperado if k not in {id_de(r) for r in lote}]
        if falta:
            ruim += len(falta)
            print("FALTAM", " ".join(falta))
        for r in lote:
            erros = conferir_item(tipo, r)
            if erros:
                ruim += 1
                print("REPROVADO", id_de(r))
                for e in erros:
                    print("  -", e)
    print("tudo aprovado" if not ruim else f"{ruim} com problema")
    return 1 if ruim else 0


# ------------------------------------------------------------------ montagem
def _lidos(pasta):
    """{(lote, item): registro}, e o lote mais novo de cada item: a reescrita substitui a primeira versão."""
    todos, novo = {}, {}
    for f in sorted(glob.glob(os.path.join(PASTA, pasta, "*.json")), key=lambda f: (os.path.getmtime(f), "refazer" in f)):
        lote = os.path.basename(f)[:-5]
        for r in ler(f) or []:
            todos[(lote, id_de(r))] = r
            novo[id_de(r)] = lote
    return todos, novo


def montar():
    rasc, novo = _lidos("rascunhos")
    segunda, _ = _lidos("segunda_leitura")
    hoje, relatorio = dt.datetime.now(BRASILIA).date().isoformat(), []
    for tipo in TIPOS.values():
        regs, pasta = indice(tipo), SAIDA[tipo]
        sem = ler(os.path.join(pasta, SEM), {})
        for i, lote in novo.items():
            if tipo_do_lote(lote) != tipo or i not in regs:
                continue
            if tipo == "mudancas" and not any(e.get("n") for e in regs[i].get("etapas") or []):
                continue      # a comparação de agora não acha mudança a contar: quem diz isso é a regra, em sem_ia()
            r, reg, s = rasc[(lote, i)], regs[i], segunda.get((lote, i)) or {}
            erros, veredito = conferir_item(tipo, r), s.get("veredito") or "pendente"
            sit = ("reprovado no teste" if erros else "sem base" if tipo == "votacoes" and r.get("trecho") is None else
                   {"aprovado": "aprovado", "reprovado": "reprovado na segunda leitura"}.get(veredito, "sem segunda leitura"))
            relatorio.append({"id": i, "tipo": tipo, "lote": lote, "situacao": sit, "erros": erros, "motivo": s.get("motivo"), "texto": r})
            a = assinatura(tipo, reg)
            if sit != "aprovado":
                if sit == "sem base" or (sit.startswith("reprovado") and lote.startswith("refazer")):
                    sem[i] = {"situacao": sit, "motivo": r.get("sem_base") or "; ".join(erros) or s.get("motivo") or "", "assinatura": a, "em": hoje}
                continue
            sem.pop(i, None)
            destino = os.path.join(pasta, i + ".json")
            base = {"feito_por": "IA, a partir do texto oficial", "assinatura": a,
                    "conferencia": {"teste_automatico": "aprovado", "segunda_leitura": "aprovado", "leitura_humana": "pendente"}}
            if tipo == "mudancas":
                dadas, etapas = {e["n"]: e for e in r["etapas"]}, []
                for e in reg["etapas"]:
                    x = {"onde": e["onde"], "de": e["de"], "para": e["para"]}
                    if e.get("sem_tabela"):
                        x["sem_tabela"] = True
                    t = dadas.get(e.get("n")) or {}
                    etapas.append(x | ({"texto": t["texto"].strip()} | ({"parte": True} if e.get("cortou") else {}) if t.get("texto")
                                       else {"igual": True} if e["tipo"] == "igual" else {"redacao": True}))
                novo_txt = {"chave": i, "etapas": etapas, "fonte_lida_em": reg.get("lido_em")}
            else:
                novo_txt = {"id": i, "prop": reg["prop"], "titulo": r["titulo"].strip(), "trecho": r["trecho"].strip(), "contexto": (r.get("contexto") or "").strip() or None,
                            "fonte": [reg["de"], reg["de_data"], reg["url"]]}
            antes = ler(destino, {})
            igual = all(antes.get(k) == v for k, v in novo_txt.items() if k != "fonte_lida_em")
            if igual and antes:
                base["conferencia"] = antes["conferencia"]
            gravar(destino, json.dumps(novo_txt | {"escrito_em": antes["escrito_em"] if igual and antes else hoje} | base, ensure_ascii=False, indent=1) + "\n")
        if tipo == "mudancas":
            sem_ia(regs, hoje)
        if sem or os.path.exists(os.path.join(pasta, SEM)):
            gravar(os.path.join(pasta, SEM), json.dumps(dict(sorted(sem.items())), ensure_ascii=False, indent=1) + "\n")
    gravar(os.path.join(PASTA, "relatorio.json"), relatorio)
    conta = {}
    for x in relatorio:
        conta.setdefault(x["tipo"], {}).setdefault(x["situacao"], []).append(x["id"])
    for t, c in conta.items():
        print(t, {k: len(v) for k, v in c.items()})
    return relatorio


def sem_ia(regs, hoje):
    """O projeto que passou sem mudança nenhuma não vai ao redator: a página diz isso por regra."""
    for i, reg in regs.items():
        es = reg.get("etapas") or []
        if es and all(e["tipo"] == "igual" for e in es) and not os.path.exists(os.path.join(SAIDA["mudancas"], i + ".json")):
            gravar(os.path.join(SAIDA["mudancas"], i + ".json"), json.dumps(
                {"chave": i, "etapas": [{"onde": e["onde"], "de": e["de"], "para": e["para"], "igual": True} | ({"sem_tabela": True} if e.get("sem_tabela") else {}) for e in es], "fonte_lida_em": reg.get("lido_em"),
                 "escrito_em": hoje, "feito_por": "regra: a comparação não achou diferença", "assinatura": assinatura("mudancas", reg),
                 "conferencia": {"comparacao": "por programa, sem IA"}}, ensure_ascii=False, indent=1) + "\n")


def refazer():
    rel = ler(os.path.join(PASTA, "relatorio.json"), [])
    ja = {k for f in glob.glob(os.path.join(PASTA, "lotes", "refazer-*.txt")) for k in open(f, encoding="utf-8").read().split()}   # uma reescrita só
    for tipo in TIPOS.values():
        ruins = [x for x in rel if x["tipo"] == tipo and x["situacao"].startswith("reprovado") and x["id"] not in ja]
        for c in _cestos([(x, x["id"], len(fonte_de(tipo, x["id"]) or "")) for x in ruins], tipo):
            n = len(glob.glob(os.path.join(PASTA, "lotes", f"refazer-{tipo[0]}-*.txt"))) + 1
            nome = f"refazer-{tipo[0]}-{n:02d}"
            gravar(os.path.join(PASTA, "lotes", nome + ".txt"), "\n".join(i for _, i, _ in c) + "\n")
            gravar(os.path.join(PASTA, "refazer", nome + ".json"),
                   [{"id": i, "anterior": x["texto"], "motivo": "; ".join(x["erros"]) or x["motivo"]} for x, i, _ in c])
            print(nome, len(c), "itens,", sum(t for _, _, t in c), "caracteres")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("acao", choices=["lotes", "conferir", "montar", "refazer"])
    ap.add_argument("arquivos", nargs="*")
    ap.add_argument("--tipo", choices=list(TIPOS.values()))
    ap.add_argument("--limite", type=int, default=25)
    ap.add_argument("--nome", default=dt.date.today().isoformat())
    a = ap.parse_args()
    if a.acao == "lotes":
        lotes(a.tipo, a.limite, a.nome)
    elif a.acao == "conferir":
        sys.exit(conferir(a.arquivos))
    elif a.acao == "montar":
        montar()
    else:
        refazer()


if __name__ == "__main__":
    main()
