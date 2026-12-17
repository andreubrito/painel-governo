"""Junta rascunhos, teste automático e segunda leitura nos arquivos finais de textos/resumos/.

Uso: python3 -m ferramentas.resumos.montar [--pagina caminho.html]

- Rascunhos: dados/resumos/rascunhos/lote-*.json (do redator) e refazer-*.json (reescritos depois de
  reprovados; substituem a primeira versão).
- Segunda leitura: dados/resumos/segunda_leitura/<mesmo nome>.json, lista de {chave, veredito, motivo}.
- Fonte e metadados: dados/resumos/fontes/<chave>.txt e dados/resumos/indice*.json.
Só entra em textos/resumos/ o resumo aprovado no teste e não reprovado na segunda leitura.
A leitura humana começa "pendente"; um resumo que não mudou guarda a leitura humana e a data em que foi escrito.
O que vai ao site depende de resumos.exige_leitura_humana em config/site.json (ver scripts/montar_site.py).
"""
import argparse
import datetime as dt
from zoneinfo import ZoneInfo
import glob
import html
import json
import os
import re

from ferramentas.resumos.conferir import FONTES, conferir_texto, numeros_da_fonte

BRASILIA = ZoneInfo("America/Sao_Paulo")   # a data de leitura e a do lote são as de Brasília, não a do servidor

SAIDA = "textos/resumos"
SEM_RESUMO = os.path.join(SAIDA, "sem-resumo.json")   # chaves que ficam com a ementa oficial, e por quê
GRUPOS = {1: "Hoje e carteira do Executivo em tramitação", 2: "Prazos e pauta das próximas sessões", 3: "Pauta das últimas semanas",
          4: "Votadas recentemente", 5: "Demais proposições da carteira"}


def _ordem(f):
    """Vale o rascunho gravado por último: a reescrita substitui a primeira versão, e o lote de uma noite nova
    substitui a reescrita de uma noite anterior (antes de 16/12/2026 a ordem era pelo nome, e um refazer-NN
    antigo vencia o resumo novo de uma proposição que ganhou outro texto). No empate, lote-07 antes de refazer-01."""
    nome = os.path.basename(f)
    return (os.path.getmtime(f), nome.startswith("refazer"), nome)


def carregar():
    # indice.json, depois os índices de rodadas paralelas (indice-3.json) e o das fontes refeitas
    indice = {}
    for f in sorted(glob.glob("dados/resumos/indice*.json"), key=lambda f: ("refeito" in f, f)):
        indice.update(json.load(open(f, encoding="utf-8")))
    rasc, segunda = {}, {}
    for f in sorted(glob.glob("dados/resumos/rascunhos/*.json"), key=_ordem):
        lote = os.path.basename(f)[:-5]
        try:
            for r in json.load(open(f, encoding="utf-8")):
                rasc[r["chave"]] = {**r, "lote": lote}
        except Exception as e:
            print("rascunho ilegível", f, e)
    # a segunda leitura vale só para o texto que ela leu: mesmo arquivo, mesma chave
    for f in glob.glob("dados/resumos/segunda_leitura/*.json"):
        lote = os.path.basename(f)[:-5]
        try:
            for r in json.load(open(f, encoding="utf-8")):
                segunda[(lote, r["chave"])] = r
        except Exception as e:
            print("segunda leitura ilegível", f, e)
    return indice, rasc, segunda


def meta_da_fonte(fonte):
    """Quando o índice da rodada ainda não foi gravado, lê o essencial do próprio arquivo da fonte."""
    rot = re.search(r"^PROPOSIÇÃO: (.+)$", fonte, re.M)
    em = re.search(r"^EMENTA OFICIAL: (.+)$", fonte, re.M)
    teor = re.search(r"^INTEIRO TEOR .*?, de (https?://\S+):$", fonte, re.M)
    lido = re.search(r"^TEXTO LIDO: (.+) \(([^,]+), (\d\d)/(\d\d)/(\d{4})\)$", fonte, re.M)
    return {"rotulo": rot.group(1) if rot else None, "ementa": em.group(1) if em else None,
            "url_teor": teor.group(1) if teor else None, "fontes": [teor.group(1)] if teor else [],
            "texto_lido_desc": lido.group(1) if lido else None,
            "texto_lido_data": f"{lido.group(5)}-{lido.group(4)}-{lido.group(3)}" if lido else None}


def sem_resumo(relatorio, hoje):
    """Guarda no repositório as proposições que ficam sem resumo: sem base na fonte ou reprovadas de novo depois
    da reescrita. A rodada seguinte (ferramentas/resumos/faltam.py) não as tenta outra vez; uma aprovada sai da lista."""
    lista = json.load(open(SEM_RESUMO, encoding="utf-8")) if os.path.exists(SEM_RESUMO) else {}
    for i in relatorio:
        if i["situacao"] in ("aprovado nas duas", "aprovado no teste"):
            lista.pop(i["chave"], None)
        elif i["situacao"] == "sem base" or i["lote"].startswith("refazer"):
            motivo = i["sem_base"] if i["situacao"] == "sem base" else "; ".join(i["erros"]) or i.get("motivo") or ""
            lista[i["chave"]] = {"situacao": i["situacao"], "motivo": motivo, "em": lista.get(i["chave"], {}).get("em") or hoje}
    with open(SEM_RESUMO, "w", encoding="utf-8") as f:
        json.dump(dict(sorted(lista.items())), f, ensure_ascii=False, indent=1)
        f.write("\n")


def montar():
    indice, rasc, segunda = carregar()
    os.makedirs(SAIDA, exist_ok=True)
    hoje = dt.datetime.now(BRASILIA).date().isoformat()
    relatorio = []
    for chave, r in rasc.items():
        fp = os.path.join(FONTES, f"{chave}.txt")
        fonte = open(fp, encoding="utf-8").read() if os.path.exists(fp) else ""
        meta = indice.get(chave) or meta_da_fonte(fonte)
        dig, val = numeros_da_fonte(fonte)
        erros = [] if fonte else ["fonte ausente"]
        for campo in ("dica", "ficha"):
            erros += conferir_texto(campo, r.get(campo), fonte, dig, val)
        sem_texto = r.get("dica") is None
        s = segunda.get((r["lote"], chave), {})
        veredito = (s.get("veredito") or "pendente").lower()
        situacao = ("sem base" if sem_texto else "reprovado no teste" if erros
                    else "reprovado na segunda leitura" if veredito == "reprovado" else
                    "aprovado nas duas" if veredito == "aprovado" else "aprovado no teste")
        item = {
            "chave": chave, "rotulo": meta.get("rotulo", chave.replace("-", " ", 1).replace("-", "/")),
            "prioridade": meta.get("prioridade"), "ementa_oficial": meta.get("ementa"),
            "dica": r.get("dica"), "ficha": r.get("ficha"), "sem_base": r.get("sem_base"),
            "fontes": meta.get("fontes", []), "texto_lido": meta.get("url_teor"), "fonte_lida_em": meta.get("lido_em"),
            "texto_lido_desc": meta.get("texto_lido_desc"), "texto_lido_data": meta.get("texto_lido_data"),
            "erros": erros, "segunda_leitura": veredito, "motivo": s.get("motivo"), "situacao": situacao, "lote": r["lote"],
        }
        relatorio.append(item)
        destino = os.path.join(SAIDA, f"{chave}.json")
        if situacao in ("aprovado nas duas", "aprovado no teste"):
            antes = json.load(open(destino, encoding="utf-8")) if os.path.exists(destino) else {}
            igual = antes.get("dica") == item["dica"] and antes.get("ficha") == item["ficha"]
            humana = {k: v for k, v in (antes.get("conferencia") or {}).items() if k.startswith("leitura_humana")} if igual else {}
            json.dump({
                "chave": chave, "rotulo": item["rotulo"], "dica": item["dica"], "ficha": item["ficha"],
                "fontes": item["fontes"], "texto_lido": item["texto_lido"], "fonte_lida_em": item["fonte_lida_em"],
                **({"texto_lido_desc": item["texto_lido_desc"], "texto_lido_data": item["texto_lido_data"]}
                   if item["texto_lido_desc"] else {}),
                "escrito_em": antes.get("escrito_em") if igual and antes.get("escrito_em") else hoje,
                "feito_por": "IA, a partir do texto oficial",
                "conferencia": {"teste_automatico": "aprovado", "segunda_leitura": veredito,
                                "leitura_humana": "pendente", **humana},
            }, open(destino, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            open(destino, "a").write("\n")
        elif os.path.exists(destino):
            os.remove(destino)
    sem_resumo(relatorio, hoje)
    relatorio.sort(key=lambda i: (i["prioridade"] or 9, i["lote"]))
    json.dump(relatorio, open("dados/resumos/relatorio.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    cont = {}
    for i in relatorio:
        cont[i["situacao"]] = cont.get(i["situacao"], 0) + 1
    print(f"{len(relatorio)} rascunhos: {cont}")
    return relatorio, cont


ESTILO = """
:root{--papel:#F5F8F7;--texto:#0D2027;--petroleo:#0E3A46;--fio:#C9D3D1;--suave:#4A5C61;--alerta:#8A4B08;--problema:#A3242B;--camara:#0E6B45;--senado:#1B4B9B}
*{box-sizing:border-box}body{margin:0;background:var(--papel);color:var(--texto);font:16px/1.5 Archivo,system-ui,sans-serif}
main{max-width:980px;margin:0 auto;padding:24px 16px 64px}h1{color:var(--petroleo);font-size:28px;margin:0 0 4px}
h2{color:var(--petroleo);font-size:20px;margin:40px 0 8px;border-bottom:2px solid var(--petroleo);padding-bottom:4px}
.sub{color:var(--suave);margin:0 0 16px}.nums{display:flex;flex-wrap:wrap;gap:8px 24px;margin:16px 0;padding:12px 0;border-top:1px solid var(--fio);border-bottom:1px solid var(--fio)}
.nums b{font-size:22px;display:block;color:var(--petroleo)}input{width:100%;font:inherit;padding:10px 12px;border:1px solid var(--fio);background:#fff;min-height:44px}
article{padding:16px 0;border-bottom:1px solid var(--fio)}article h3{margin:0;font-size:17px}article h3 a{color:var(--petroleo)}
.ementa{color:var(--suave);font-size:14px;margin:4px 0 8px}.dica{font-size:17px;margin:8px 0}.ficha{margin:8px 0}
.rot{font-size:13px;color:var(--suave);text-transform:uppercase;letter-spacing:.04em;margin-top:8px}
.selo{font-size:13px;color:var(--suave)}.selo a{color:var(--suave)}.prob{color:var(--problema)}.aten{color:var(--alerta)}
details{margin:8px 0}summary{cursor:pointer;min-height:44px;display:flex;align-items:center;color:var(--petroleo)}
@media(max-width:860px){body{font-size:16px}h1{font-size:24px}}
"""


def pagina(relatorio, cont, caminho):
    agora = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).strftime("%d/%m/%Y às %Hh%M")
    bons = [i for i in relatorio if i["situacao"] in ("aprovado nas duas", "aprovado no teste")]
    ruins = [i for i in relatorio if i not in bons]
    partes = [f"<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
              f"<title>Resumos para leitura</title><link href='https://fonts.googleapis.com/css2?family=Archivo:wght@400;600&display=swap' rel='stylesheet'>"
              f"<style>{ESTILO}</style></head><body><main>",
              "<h1>Resumos das proposições: rascunho para leitura</h1>",
              f"<p class='sub'>Escritos por IA a partir do texto oficial em {agora} (Brasília). Nada disto está no site: cada resumo espera a sua leitura. "
              "Os números e nomes passaram pelo teste automático contra a fonte; a segunda leitura confere o sentido de cada frase.</p>",
              "<div class='nums'>" + "".join(f"<div><b>{n}</b>{html.escape(k)}</div>" for k, n in sorted(cont.items(), key=lambda x: -x[1])) + "</div>",
              "<input id='q' type='search' placeholder='Filtrar por sigla, número ou palavra' aria-label='Filtrar'>"]

    def bloco(i):
        links = " · ".join(f"<a href='{html.escape(u)}'>{'texto oficial' if u == i['texto_lido'] else 'página oficial'}</a>" for u in i["fontes"])
        sl = i["segunda_leitura"]
        sl_txt = {"aprovado": "segunda leitura: aprovado", "reprovado": "segunda leitura: reprovado", "pendente": "segunda leitura: pendente"}.get(sl, sl)
        s = [f"<article data-t='{html.escape((i['rotulo'] + ' ' + (i['ementa_oficial'] or '') + ' ' + (i['dica'] or '')).lower())}'>",
             f"<h3>{html.escape(i['rotulo'])}</h3><p class='ementa'>Ementa oficial: {html.escape(i['ementa_oficial'] or '')}</p>"]
        if i["dica"]:
            s.append(f"<div class='rot'>Na dica</div><p class='dica'>{html.escape(i['dica'])}</p>")
            s.append(f"<details><summary>Na ficha</summary><p class='ficha'>{html.escape(i['ficha'] or '')}</p></details>")
        if i["sem_base"]:
            s.append(f"<p class='aten'>Sem base para resumir: {html.escape(i['sem_base'])}</p>")
        if i["erros"]:
            s.append("<p class='prob'>Reprovado no teste: " + html.escape("; ".join(i["erros"])) + "</p>")
        if sl == "reprovado" and i.get("motivo"):
            s.append(f"<p class='prob'>Segunda leitura: {html.escape(i['motivo'])}</p>")
        s.append(f"<p class='selo'>{html.escape(i['situacao'])} · {sl_txt} · {links}</p></article>")
        return "".join(s)

    for g, nome in GRUPOS.items():
        itens = [i for i in bons if (i["prioridade"] if i["prioridade"] in GRUPOS else 5) == g]
        if itens:
            partes.append(f"<h2>{nome} ({len(itens)})</h2>")
            partes += [bloco(i) for i in itens]
    if ruins:
        partes.append(f"<h2>Fora do ar: voltam à ementa oficial ({len(ruins)})</h2>")
        partes += [bloco(i) for i in ruins]
    partes.append("</main><script>const q=document.getElementById('q');q.addEventListener('input',()=>{const t=q.value.toLowerCase();"
                  "document.querySelectorAll('article').forEach(a=>{a.hidden=t&&!a.dataset.t.includes(t)})})</script></body></html>")
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    open(caminho, "w", encoding="utf-8").write("".join(partes))
    print("página:", caminho)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pagina")
    a = ap.parse_args()
    rel, cont = montar()
    if a.pagina:
        pagina(rel, cont, a.pagina)
