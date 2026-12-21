"""Monta o lote da rodada com as proposições que têm link no painel e ainda não têm resumo.

Uso: python3 -m ferramentas.resumos.faltam [--limite 25] [--nome noite-AAAA-MM-DD]

Lê a fila de preparar.py (Hoje, carteira do Executivo, prazos, pauta e votações já publicados), tira as que já
têm resumo em textos/resumos/ e as de textos/resumos/sem-resumo.json (sem base ou reprovadas depois da reescrita),
e grava as primeiras, em ordem de prioridade, em dados/resumos/lotes/<nome>.txt. Imprime as chaves numa linha,
para passar a `preparar.py --chaves`; sem nada a fazer, não imprime nada. O passo a passo está em RODADA.md.

Antes das que não têm resumo vêm as que têm resumo de um texto que ficou velho (desde 11/12/2026): proposições com
andamento na Câmara nos últimos dias (serviço /proposicoes com dataInicio e dataFim, "intervalo em que tenha havido
tramitação", lido na especificação e testado em 11/12/2026) ou votadas no painel depois da leitura, cujo texto mais
novo (preparar.candidatos) é outro e mais novo que o resumido.
"""
import argparse
import datetime as dt
from zoneinfo import ZoneInfo
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from ferramentas.resumos.preparar import CAMARA, SITE, camara, candidatos, fila, senado  # noqa: E402
from coleta.http import em_paralelo, json_de  # noqa: E402

BRASILIA = ZoneInfo("America/Sao_Paulo")   # a data de leitura e a do lote são as de Brasília, não a do servidor

TEXTOS = "textos/resumos"
LOTES = "dados/resumos/lotes"


def com_andamento(desde):
    """Ids da Câmara das proposições com tramitação desde a data (inclusive)."""
    ids, pagina = set(), 1
    while True:
        d = json_de(f"{CAMARA}/proposicoes?dataInicio={desde}&dataFim={dt.date.today().isoformat()}&itens=100&pagina={pagina}",
                    tentativas=3)
        ids |= {x["id"] for x in d["dados"]}
        if not any(l["rel"] == "next" for l in d.get("links") or []) or pagina >= 200:
            return ids
        pagina += 1


def velhos(dias):
    """Resumos publicados cujo texto mais novo é outro e mais novo que o resumido."""
    desde = (dt.datetime.now(BRASILIA).date() - dt.timedelta(days=dias)).isoformat()
    ids = com_andamento(desde)
    votadas = {v.get("prop"): v.get("data") or "" for v in json_de(SITE + "votacoes.json")["votacoes"] if v.get("prop")}
    suspeitos = {}
    for f in os.listdir(TEXTOS):
        if not re.fullmatch(r"[A-Z]+-\d+-\d{4}\.json", f):
            continue
        r = json.load(open(os.path.join(TEXTOS, f), encoding="utf-8"))
        lido = r.get("fonte_lida_em") or ""
        idc = next((m.group(1) for u in r.get("fontes") or [] for m in [re.search(r"propostas-legislativas/(\d+)", u)] if m), None)
        if (idc and int(idc) in ids) or votadas.get(r["chave"], "") >= lido:
            suspeitos[r["chave"]] = r

    def confere(k):
        tipo, num, ano = k.split("-")
        r = suspeitos[k]
        c = candidatos(tipo, camara(tipo, num, ano), senado(tipo, num, ano), num, ano)
        # o texto mais novo já foi lido: como texto, ou como as emendas juntadas ao texto-base (fica em "fontes")
        if not c or c[0]["url"] == r.get("texto_lido") or c[0]["url"] in (r.get("fontes") or []):
            return False
        # documento de antes da leitura já estava na lista quando o preparar leu, e foi descartado por não trazer o
        # texto (parecer que só adota o substitutivo de outra comissão, por exemplo); sem isto, a mesma proposição
        # voltava todas as noites (PL 1000/2025 e PL 1186/2026, em 19 e 20/12/2026). Dois dias de folga para o
        # documento que entra na lista da Câmara depois da data dele.
        lido = r.get("fonte_lida_em") or ""
        if lido and c[0]["data"] < (dt.date.fromisoformat(lido) - dt.timedelta(days=2)).isoformat():
            return False
        atual = (r.get("texto_lido_data") or r.get("fonte_lida_em") or "")
        # o mesmo texto aprovado pela Câmara, servido de novo pelo Senado ao recebê-lo, não conta como mudança
        if c[0]["desc"] == "texto aprovado pela Câmara" and "Câmara" in (r.get("texto_lido_desc") or ""):
            return False
        return c[0]["data"] >= atual
    trocar = [k for k, ok in em_paralelo(confere, sorted(suspeitos), 6) if ok is True]
    print(f"resumos com andamento desde {desde}: {len(suspeitos)}; com texto mais novo: {len(trocar)}", file=sys.stderr)
    return trocar


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limite", type=int, default=25)
    ap.add_argument("--nome", default="noite-" + dt.datetime.now(BRASILIA).date().isoformat())
    ap.add_argument("--dias", type=int, default=3, help="andamentos dos últimos N dias para achar resumo velho (0: não procura)")
    a = ap.parse_args()
    feitos = {f[:-5] for f in os.listdir(TEXTOS) if re.fullmatch(r"[A-Z]+-\d+-\d{4}\.json", f)}
    sem = os.path.join(TEXTOS, "sem-resumo.json")
    pular = set(json.load(open(sem, encoding="utf-8"))) if os.path.exists(sem) else set()
    itens = fila()
    faltam = [i["chave"] for i in itens if i["chave"] not in feitos and i["chave"] not in pular]
    try:
        refazer = velhos(a.dias) if a.dias else []
    except Exception as e:   # sem a Câmara, fica só a fila das que não têm resumo
        print("não deu para procurar resumos velhos:", str(e)[:150], file=sys.stderr)
        refazer = []
    faltam = refazer + [k for k in faltam if k not in refazer]
    print(f"fila: {len(itens)}; com resumo: {len(feitos)}; sem resumo de propósito: {len(pular)}; "
          f"faltam: {len(faltam)}", file=sys.stderr)
    if not faltam:
        return
    lote = faltam[:a.limite]
    os.makedirs(LOTES, exist_ok=True)
    with open(os.path.join(LOTES, a.nome + ".txt"), "w") as f:
        f.write("\n".join(lote) + "\n")
    print(f"lote {a.nome}: {len(lote)} chaves", file=sys.stderr)
    print(" ".join(lote))


if __name__ == "__main__":
    main()
