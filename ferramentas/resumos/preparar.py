"""Prepara a fila de proposições para resumo e reúne o texto oficial de cada uma.

Uso: python -m ferramentas.resumos.preparar [--limite N] [--pular N] [--indice arquivo] [--chaves MPV-1389-2026 ...]

Lê os recortes já publicados no painel (Hoje, carteira do Executivo, prazos, pauta e votações), monta a fila
em ordem de prioridade e, para cada proposição, junta num arquivo de texto a ementa, as
palavras-chave e o começo do inteiro teor (Câmara e, quando houver, Senado/Congresso).
Esse arquivo é a única fonte que o redator do resumo pode usar. Fica em dados/, fora do git.
"""
import argparse
import datetime as dt
from zoneinfo import ZoneInfo
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from coleta.http import baixar, em_paralelo, json_de  # noqa: E402

BRASILIA = ZoneInfo("America/Sao_Paulo")   # a data de leitura e a do lote são as de Brasília, não a do servidor

SITE = "https://painel-governo.vercel.app/recortes/"
CAMARA = "https://dadosabertos.camara.leg.br/api/v2"
SENADO = "https://legis.senado.leg.br/dadosabertos"
EM_ANDAMENTO = {"Câmara", "Senado", "Em tramitação", "Congresso", "Sanção"}
LIMITE_TEOR = 9000       # caracteres do começo do inteiro teor
LIMITE_JUSTIF = 3500     # caracteres da justificação ou exposição de motivos


def fila():
    """Chaves em ordem de prioridade, com o que o painel já sabe de cada uma."""
    props = json_de(SITE + "proposicoes.json")["proposicoes"]
    pauta = json_de(SITE + "pauta.json")
    vot = json_de(SITE + "votacoes.json")["votacoes"]
    info, ordem = {}, []

    def por(chave, prioridade, **meta):
        if chave not in info:
            info[chave] = {"chave": chave, "prioridade": prioridade, **meta}
            ordem.append(chave)

    prazos = json_de(SITE + "prazos.json")
    dia = json_de(SITE + "hoje.json")

    def de_ficha(k):
        # veto (VET-...) leva à página do Congresso, não à ficha: o resumo é do projeto vetado
        return k and not k.startswith("VET-")

    hoje = dt.datetime.now(BRASILIA).date().isoformat()
    # 1. página Hoje (prazos da semana e andamentos de peso) e carteira do Executivo ainda em tramitação
    for it in (dia.get("prazos_7") or []) + (dia.get("andamentos") or []):
        if de_ficha(it.get("chave")):
            por(it["chave"], 1, ementa=it.get("ementa"))
    for it in dia.get("vetos_novos") or []:
        if de_ficha(it.get("materia")):
            por(it["materia"], 1)
    for p in sorted(props, key=lambda p: p.get("ult") or "", reverse=True):
        if p.get("fase") in EM_ANDAMENTO:
            por(p["chave"], 1, ementa=p.get("ementa"), fase=p.get("fase"), sit=p.get("sit"), executivo=True)
    # 2. página Prazos: sanção, medidas provisórias, outros prazos e o projeto de cada veto
    for g in ("sancao", "mpvs", "outros"):
        for it in prazos.get(g) or []:
            if de_ficha(it.get("chave")):
                por(it["chave"], 2, ementa=it.get("ementa"))
    for it in prazos.get("vetos") or []:
        if de_ficha(it.get("materia_vetada")):
            por(it["materia_vetada"], 2)
    # 2. pauta desta semana em diante; 3. pauta das semanas anteriores
    eventos = sorted(pauta.get("eventos", []), key=lambda e: e.get("data") or "")
    for futuro in (True, False):
        for e in (eventos if futuro else list(reversed(eventos))):
            if ((e.get("data") or "") >= hoje) != futuro:
                continue
            for it in e.get("itens") or []:
                if it.get("chave") and it.get("existe", True):
                    por(it["chave"], 2 if futuro else 3, ementa=it.get("ementa"), executivo=bool(it.get("executivo")))
    # 4. votadas, das mais recentes para as mais antigas
    for v in sorted(vot, key=lambda v: (v.get("data") or "", v.get("hora") or ""), reverse=True):
        if v.get("prop"):
            por(v["prop"], 4, ementa=v.get("ementa"))
    # 5. resto da carteira
    for p in sorted(props, key=lambda p: p.get("ult") or "", reverse=True):
        por(p["chave"], 5, ementa=p.get("ementa"), fase=p.get("fase"), sit=p.get("sit"), executivo=True)
    return [info[c] for c in ordem]


def texto_pdf(url):
    """Texto de um PDF (ou HTML) oficial; vazio se não der."""
    try:
        dados = baixar(url, tentativas=3, tempo=90)
    except Exception:
        return ""
    if dados[:4] == b"%PDF":
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            f.write(dados)
            f.flush()
            r = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", f.name, "-"], capture_output=True, timeout=120)
            txt = r.stdout.decode("utf-8", "replace")
    else:
        txt = re.sub(r"<[^>]+>", " ", dados.decode("utf-8", "replace"))
    txt = re.sub(r"[ \t]+", " ", txt)
    return re.sub(r"\n\s*\n+", "\n", txt).strip()


COMUNS = {"de", "a", "o", "que", "e", "do", "da", "em", "para", "no", "na", "os", "as", "dos", "das", "por", "com",
          "ao", "se", "lei", "art"}


def teor_confere(txt, tipo, num, ano):
    """Nota do texto: 0 = ilegível ou de outra proposição; 1 = legível; 2 = legível e com o ano da proposição.
    PDF com fonte embutida às vezes sai como lixo; a Câmara já serviu o texto de uma MP no lugar de outra e,
    para projetos apensados, o texto do projeto principal (de outro ano)."""
    toks = re.findall(r"[A-Za-zÀ-ÿ]+", txt[:4000].lower())
    if len(toks) < 40 or sum(t in COMUNS for t in toks) / len(toks) < 0.12:
        return 0
    if tipo == "MPV":  # o texto da MP traz "MEDIDA PROVISÓRIA Nº 1.389" no começo
        n = int(num)
        if not any(re.search(r"(?<![\d.])" + re.escape(x) + r"(?!\d)", txt[:5000]) for x in {str(n), f"{n:,}".replace(",", ".")}):
            return 0
    return 2 if re.search(r"(?<!\d)" + ano + r"(?!\d)", txt[:6000]) else 1


def recorte_do_teor(txt):
    """Começo do texto e, se houver, o começo da justificação ou da exposição de motivos."""
    corpo = txt[:LIMITE_TEOR]
    m = re.search(r"\n\s*(JUSTIFICA[ÇC][ÃA]O|EXPOSI[ÇC][ÃA]O DE MOTIVOS|E\.?M\.? n[ºo°])", txt[LIMITE_TEOR:], re.I)
    if m:
        ini = LIMITE_TEOR + m.start()
        corpo += "\n[...]\n" + txt[ini:ini + LIMITE_JUSTIF]
    return corpo


def camara(tipo, num, ano):
    q = urllib.parse.urlencode({"siglaTipo": tipo, "numero": num, "ano": ano})
    achou = json_de(f"{CAMARA}/proposicoes?{q}", tentativas=3)["dados"]
    if not achou:
        return None
    d = json_de(f"{CAMARA}/proposicoes/{achou[0]['id']}", tentativas=3)["dados"]
    return {
        "id": d["id"],
        "ementa": d.get("ementa"),
        "ementa_detalhada": d.get("ementaDetalhada"),
        "palavras_chave": d.get("keywords"),
        "url_teor": d.get("urlInteiroTeor"),
        "url_pagina": f"https://www.camara.leg.br/propostas-legislativas/{d['id']}",
        "situacao": (d.get("statusProposicao") or {}).get("descricaoSituacao"),
    }


def senado(tipo, num, ano):
    q = urllib.parse.urlencode({"sigla": tipo, "numero": num, "ano": ano})
    achou = json_de(f"{SENADO}/processo?{q}", tentativas=3, cabecalhos={"Accept": "application/json"})
    if not achou:
        return None
    a = achou[0]
    return {
        "codigo_materia": a.get("codigoMateria"),
        "ementa": a.get("ementa"),
        "apelido": a.get("apelido"),
        "situacao": a.get("situacaoAtual"),
        "url_teor": a.get("urlDocumento"),
        "url_pagina": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{a.get('codigoMateria')}",
    }


def preparar(item, saida):
    tipo, num, ano = item["chave"].split("-")
    try:
        cam = camara(tipo, num, ano)
    except Exception as e:
        cam = {"erro": str(e)[:200]}
    try:
        sen = senado(tipo, num, ano)
    except Exception as e:
        sen = {"erro": str(e)[:200]}
    cam = cam if cam and "erro" not in cam else None
    sen = sen if sen and "erro" not in sen else None
    teor, url_teor, nota, descartados = "", None, 0, []
    # Câmara primeiro; o Senado só se o da Câmara não tiver nota máxima. Com "NOVA EMENTA", o inteiro teor da
    # Câmara é a versão original do projeto, e o do Senado é o texto que a Câmara aprovou: o Senado vem primeiro.
    nova = tipo != "MPV" and "NOVA EMENTA" in ((cam or {}).get("ementa") or "")
    for fonte in ((sen, cam) if nova else (cam, sen)):
        if fonte and fonte.get("url_teor") and nota < 2:
            txt = texto_pdf(fonte["url_teor"])
            n = teor_confere(txt, tipo, num, ano) if txt else 0
            if nova and fonte is sen and n:
                n = 2  # o texto que a Câmara aprovou não traz o número nem o ano do projeto de origem
            if n > nota:
                if url_teor:
                    descartados.append(url_teor)
                teor, url_teor, nota = txt, fonte["url_teor"], n
            elif txt:
                descartados.append(fonte["url_teor"])
    ementa = (cam or {}).get("ementa") or (sen or {}).get("ementa") or item.get("ementa") or ""
    meta = {
        "chave": item["chave"], "rotulo": f"{tipo} {num}/{ano}", "prioridade": item["prioridade"],
        "ementa": ementa, "executivo": item.get("executivo", False),
        "fontes": [u for u in [(cam or {}).get("url_pagina"), (sen or {}).get("url_pagina"), url_teor] if u],
        "url_teor": url_teor, "tem_teor": bool(teor), "teor_descartado": descartados,
        "lido_em": dt.datetime.now(BRASILIA).date().isoformat(),
    }
    partes = [f"PROPOSIÇÃO: {meta['rotulo']}", f"EMENTA OFICIAL: {ementa}"]
    if (cam or {}).get("ementa_detalhada"):
        partes.append(f"EMENTA DETALHADA (Câmara): {cam['ementa_detalhada']}")
    if (cam or {}).get("palavras_chave"):
        partes.append(f"PALAVRAS-CHAVE (Câmara): {cam['palavras_chave']}")
    if (sen or {}).get("apelido"):
        partes.append(f"APELIDO OFICIAL (Senado/Congresso): {sen['apelido']}")
    partes.append(f"INTEIRO TEOR (começo{' e justificação' if '[...]' in recorte_do_teor(teor) else ''}), de {url_teor or 'não obtido'}:")
    partes.append(recorte_do_teor(teor) if teor else
                  "(inteiro teor ilegível ou de outro ato: resuma só a partir da ementa)" if descartados else
                  "(inteiro teor não obtido: resuma só a partir da ementa)")
    with open(os.path.join(saida, item["chave"] + ".txt"), "w", encoding="utf-8") as f:
        f.write("\n\n".join(partes))
    return meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limite", type=int, default=200)
    ap.add_argument("--pular", type=int, default=0)
    ap.add_argument("--saida", default="dados/resumos/fontes")
    ap.add_argument("--indice", help="arquivo do índice (padrão: indice.json ao lado da saída)")
    ap.add_argument("--chaves", nargs="*", help="prepara de novo só estas chaves (ex.: MPV-1389-2026)")
    a = ap.parse_args()
    os.makedirs(a.saida, exist_ok=True)
    itens = fila()
    if a.chaves:
        itens = [i for i in itens if i["chave"] in set(a.chaves)]
    print(f"fila: {len(itens)} proposições; prioridade 1: {sum(i['prioridade'] == 1 for i in itens)}, "
          f"2: {sum(i['prioridade'] == 2 for i in itens)}, 3: {sum(i['prioridade'] == 3 for i in itens)}, "
          f"4: {sum(i['prioridade'] == 4 for i in itens)}, 5: {sum(i['prioridade'] == 5 for i in itens)}")
    alvo = itens[a.pular:a.pular + a.limite]
    indice_p = a.indice or os.path.join(os.path.dirname(a.saida), "indice.json")
    indice = json.load(open(indice_p)) if os.path.exists(indice_p) else {}
    for item, r in em_paralelo(lambda i: preparar(i, a.saida), alvo, 6):
        if isinstance(r, Exception):
            print("falhou", item["chave"], str(r)[:120])
        else:
            indice[item["chave"]] = r
    json.dump(indice, open(indice_p, "w"), ensure_ascii=False, indent=1)
    print(f"prontas: {len(indice)}; sem inteiro teor: {sum(not m['tem_teor'] for m in indice.values())}")


if __name__ == "__main__":
    main()
