"""Prepara a fila de proposições para resumo e reúne o texto oficial de cada uma.

Uso: python -m ferramentas.resumos.preparar [--limite N] [--pular N] [--indice arquivo] [--chaves MPV-1389-2026 ...]

Lê os recortes já publicados no painel (Hoje, carteira do Executivo, prazos, pauta e votações), monta a fila
em ordem de prioridade e, para cada proposição, junta num arquivo de texto a ementa e o começo do texto mais
novo que ela tem (Câmara e Senado/Congresso). Esse arquivo é a única fonte que o redator do resumo pode usar.
Fica em dados/, fora do git.

Qual texto (desde 11/12/2026, depois do PL 5809/2025, resumido pela ementa do projeto original de 2003):
1. o texto final enviado à sanção ou à promulgação;
2. senão, o texto mais novo aprovado por uma Casa (redação final ou autógrafo da Câmara, texto aprovado pelo Senado)
   ou por uma comissão (substitutivo ou emendas aprovados na Câmara, texto final de comissão do Senado, projeto de
   lei de conversão da comissão mista);
3. senão, o texto inicial, como antes.
A ementa é a do texto lido: a do Senado quando o texto é do Senado ou quando o projeto é antigo e ganhou número novo
(a Câmara guarda a ementa do original). A ementa detalhada e as palavras-chave da Câmara entram só com o texto
inicial de um projeto que não mudou de número: descrevem a versão original.
Serviços usados (documentação lida e testados em 11/12/2026): Câmara /proposicoes, /proposicoes/{id} e
/proposicoes/{id}/tramitacoes (https://dadosabertos.camara.leg.br/swagger/api.html); Senado /processo e
/processo/documento (https://legis.senado.leg.br/dadosabertos/v3/api-docs).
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

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RAIZ)
from coleta.http import baixar, em_paralelo, json_de  # noqa: E402

BRASILIA = ZoneInfo("America/Sao_Paulo")   # a data de leitura e a do lote são as de Brasília, não a do servidor

with open(os.path.join(RAIZ, "config", "site.json"), encoding="utf-8") as f:
    SITE = json.load(f)["endereco"] + "/recortes/"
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
    elif dados[:5] == b"{\\rtf":   # o Senado ainda serve texto antigo em RTF
        r = subprocess.run(["pandoc", "-f", "rtf", "-t", "plain", "--wrap=none"], input=dados, capture_output=True, timeout=120)
        txt = r.stdout.decode("utf-8", "replace")
    elif dados[:4] == b"\xd0\xcf\x11\xe0" or dados[:2] == b"PK":   # e .doc ou .docx (textos de 2010 a 2012)
        with tempfile.TemporaryDirectory() as d:
            arq = os.path.join(d, "texto.docx" if dados[:2] == b"PK" else "texto.doc")
            with open(arq, "wb") as f:
                f.write(dados)
            subprocess.run(["soffice", f"-env:UserInstallation=file://{d}/perfil", "--headless", "--convert-to",
                            "txt:Text (encoded):UTF8", "--outdir", d, arq], capture_output=True, timeout=180)
            saida = os.path.join(d, "texto.txt")
            txt = open(saida, encoding="utf-8", errors="replace").read() if os.path.exists(saida) else ""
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
    tram = json_de(f"{CAMARA}/proposicoes/{d['id']}/tramitacoes", tentativas=3)["dados"]
    return {
        "id": d["id"],
        "apresentacao": (d.get("dataApresentacao") or "")[:10],
        "tramitacoes": sorted(tram, key=lambda t: t.get("dataHora") or ""),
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
    docs = []
    for p in achou[:3]:
        for d in json_de(f"{SENADO}/processo/documento?idProcesso={p['id']}", tentativas=3,
                         cabecalhos={"Accept": "application/json"}) or []:
            docs.append({"url": d.get("urlDocumento"), "tipo": d.get("siglaTipo"), "identificacao": d.get("identificacao"),
                         "data": (d.get("dataDocumento") or d.get("dataRecebimento") or "")[:10],
                         "papel": " ".join(x.get("papelNoProcesso") or "" for x in d.get("apresentadoNosProcessos") or []
                                           if x.get("id") == p["id"]).strip()})
    return {
        "codigo_materia": a.get("codigoMateria"),
        "apresentacao": (a.get("dataApresentacao") or "")[:10],
        "documentos": docs,
        "ementa": a.get("ementa"),
        "apelido": a.get("apelido"),
        "situacao": a.get("situacaoAtual"),
        "url_teor": a.get("urlDocumento"),
        "url_pagina": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{a.get('codigoMateria')}",
    }


# Andamentos que mudam o texto (Câmara): parecer de comissão com substitutivo ou emendas, aprovado depois.
PARECER_MUDA = re.compile(r"com substitutivo|com emendas?\b|com subemenda|na forma do substitutivo", re.I)
SUBSTITUTIVO = re.compile(r"substitutivo|subemenda substitutiva", re.I)
# Papel do documento no processo do Senado -> (nível, descrição). Nível 5: texto final; 4: aprovado por uma Casa;
# 3: aprovado em comissão ou em turno; 1: inicial.
PAPEIS = [
    (r"para sanção", 5, "texto enviado à sanção"),
    (r"promulgação", 5, "texto enviado à promulgação"),
    (r"revisão na Câmara", 4, "texto aprovado pelo Senado"),
    (r"^Texto final( revisado)?$", 4, "texto final do Senado"),
    (r"aprovado na Câmara|remetido ao Senado", 4, "texto aprovado pela Câmara"),
    (r"Texto final da Comissão", 3, "texto aprovado em comissão do Senado"),
    (r"turno", 3, "texto aprovado em turno no Senado"),
    (r"Texto inicial", 1, "texto inicial"),
]


def candidatos(tipo, cam, sen, num="", ano=""):
    """Textos oficiais da proposição, do que deve ser lido primeiro para o último."""
    c = []

    def junta(nivel, data, url, desc, casa, recorte=None, pref=0):
        if url:
            c.append({"nivel": nivel, "data": (data or "")[:10], "url": url, "desc": desc, "casa": casa,
                      "recorte": recorte, "pref": pref})

    if cam:
        tram = cam.get("tramitacoes") or []
        for i, t in enumerate(tram):
            desc, desp, url, org = (t.get("descricaoTramitacao") or "", t.get("despacho") or "", t.get("url"),
                                    t.get("siglaOrgao"))
            dia = (t.get("dataHora") or "")[:10]
            if desc == "Recebimento - Redação Final":
                junta(4, dia, url, "texto final aprovado pela Câmara", "Câmara", pref=1)
            elif desc == "Expedição de Documento" and re.search(r"aut[óo]grafo", desp, re.I):
                junta(4, dia, url, "texto aprovado pela Câmara", "Câmara")
            elif tipo == "MPV" and desc == "Recebimento" and re.search(r"\bPLV\b|Projeto de Lei de Convers", desp):
                junta(3, dia, url, "texto aprovado na comissão mista", "Congresso")
            elif desc == "Aprovação do Parecer" and org != "PLEN":
                # os pareceres do relator nesta comissão desde a aprovação anterior; vale o último (um segundo parecer
                # ou a complementação de voto refaz o primeiro), com o último que diz "com substitutivo" de reserva
                ini = max((j for j, u in enumerate(tram[:i]) if u.get("siglaOrgao") == org
                           and u.get("descricaoTramitacao") == "Aprovação do Parecer"), default=-1)
                pareceres = [u for u in tram[ini + 1:i] if u.get("siglaOrgao") == org and u.get("url")
                             and u.get("descricaoTramitacao") == "Parecer do(a) Relator(a)"]
                mudam = [u for u in pareceres if PARECER_MUDA.search(u.get("despacho") or "")]
                if not mudam:
                    continue
                if any(SUBSTITUTIVO.search(u.get("despacho") or "") for u in mudam):
                    d_, r_ = "texto do substitutivo aprovado em comissão da Câmara", "substitutivo"
                else:
                    d_, r_ = "texto inicial com as emendas aprovadas em comissão da Câmara", "emendas"
                for pref, u in ((2, pareceres[-1]), (1, mudam[-1])):
                    junta(3, t.get("dataHora"), u["url"], d_, "Câmara", recorte=r_, pref=pref)
            elif (desc == "Aprovação de Proposição (Plenário)" and tipo != "MPV"
                  and re.match(r"Aprovad[oa] (?:em (?:primeiro|segundo) turno,? )?(?:o Substitutivo|a Subemenda Substitutiva)", desp)):
                # substitutivo aprovado pelo Plenário: vale até sair a redação final (nível 4, mesma data ou depois);
                # se o despacho cita outro projeto, a aprovação é do principal (este é apensado) e não conta aqui
                citados = re.findall(r"nº ([\d.]+),? de (\d{4})", desp)
                if citados and not any(n.replace(".", "") == num and a == ano for n, a in citados):
                    continue
                par = [u for u in tram[:i] if u.get("siglaOrgao") == "PLEN" and u.get("url")
                       and u.get("descricaoTramitacao") == "Parecer do(a) Relator(a)"]
                if par:
                    junta(3, dia, par[-1]["url"], "texto do substitutivo aprovado pelo Plenário da Câmara", "Câmara",
                          recorte="substitutivo")
    if sen:
        for d in sen.get("documentos") or []:
            for padrao, nivel, desc in PAPEIS:
                if d.get("papel") and re.search(padrao, d["papel"]):
                    junta(nivel, d.get("data"), d.get("url"), desc, "Senado")
                    break
    # o texto final primeiro; depois o mais novo dos aprovados (Casa ou comissão); os iniciais ficam de fora daqui
    c.sort(key=lambda x: (x["nivel"] == 5, x["data"], x["nivel"], x["pref"]), reverse=True)
    vistos, saida = set(), []
    for x in c:
        if x["nivel"] >= 3 and x["url"] not in vistos:
            vistos.add(x["url"])
            saida.append(x)
    return saida


def legivel(txt, minimo=40):
    toks = re.findall(r"[A-Za-zÀ-ÿ]+", txt[:4000].lower())
    return len(toks) >= minimo and sum(t in COMUNS for t in toks) / len(toks) >= 0.12


def recortar(txt, recorte):
    """Do parecer do relator, só o texto que a comissão aprovou: o substitutivo (do título em maiúsculas até o fim)
    ou as emendas (depois do voto). Sem o título, nada: o parecer inteiro não serve de fonte."""
    if recorte == "substitutivo":
        achou = list(re.finditer(r"\n\s*(SUBSTITUTIVO\s+(?:AO|ADOTADO|DA COMISS|À|PROJETO|N[º°o.]|\(|GLOBAL)|SUBEMENDA SUBSTITUTIVA)", txt))
        if achou:
            return txt[achou[-1].start():].strip()
        # sem o título (complementação de voto, por exemplo): o último "decreta" depois do voto e o cabeçalho dele
        voto = list(re.finditer(r"\n\s*(II+\s*[-–.]\s*)?VOTO D[OA] RELATOR", txt, re.I))
        dec = [m for m in re.finditer(r"(?i)o congresso nacional decreta|a c[âa]mara dos deputados resolve|promulgam a seguinte emenda", txt)
               if not voto or m.start() > voto[-1].end()]
        if not dec:
            return ""
        cab = [m for m in re.finditer(r"\n\s*(PROJETO DE (?:LEI|DECRETO|RESOLU)|PROPOSTA DE EMENDA)", txt[:dec[-1].start()])]
        ini = cab[-1].start() if cab and dec[-1].start() - cab[-1].start() < 2500 else max(0, dec[-1].start() - 1200)
        return txt[ini:].strip()
    if recorte == "emendas":
        voto = list(re.finditer(r"\n\s*(II+\s*[-–.]\s*)?VOTO D[OA] RELATOR", txt, re.I))
        ini = voto[-1].end() if voto else 0
        m = re.search(r"\n\s*EMENDA(?: DE REDA[ÇC][ÃA]O| MODIFICATIVA| ADITIVA| SUPRESSIVA| SUBSTITUTIVA| D[OA] RELATORA?)?\s*(?:N[º°o.]|\d|\n)", txt[ini:])
        return txt[ini + m.start():ini + m.start() + LIMITE_JUSTIF].strip() if m else ""
    return txt


def e_texto_de_lei(txt):
    """Ofício de envio, mensagem de envio à sanção e parecer que só registra a votação não trazem o texto; o
    autógrafo que começa por 300 mil caracteres de anexos também não serve. Olha só o trecho que vai para a fonte."""
    txt = txt[:LIMITE_TEOR]
    return bool(re.search(r"\bArt(?:igo)?\.?\s*(?:1(?!\d)|[úu]nico)", txt, re.I) or re.search(r"\bEMENDA\b", txt))


def so_emendas(txt):
    """Texto de uma Casa que traz só as emendas dela ao projeto da outra ("Emendas do Senado ao Projeto de Lei
    nº 2.672, de 2025 ... EMENDA Nº 1"), sem o projeto: falta a base a que as emendas se aplicam."""
    if re.search(r"\bemendas?\s+d[oa]\s+(?:senado|c[âa]mara)[^.]{0,60}?\s+ao\s+projeto|\bemenda\s+(?:n[º°o.]*\s*1|única)\s*\(\s*corresponde", txt[:1500], re.I):
        return True
    m = re.search(r"\bEMENDA\s+(?:ÚNICA|N[º°o.]\s*1(?!\d))", txt[:4000])
    return bool(m) and not re.search(r"decreta\s*:|\bArt\.\s*1(?!\d)", txt[:m.start()], re.I)


def renumerado(tipo, ano, cam):
    """Projeto antigo que ganhou número novo ao chegar ao Senado (PL 347/2003 -> PL 5809/2025): a Câmara guarda
    a ementa, a ementa detalhada e as palavras-chave do original."""
    a = ((cam or {}).get("apresentacao") or "")[:4]
    return tipo != "MPV" and a.isdigit() and int(a) < int(ano) - 1


def data_br(d):
    return f"{d[8:10]}/{d[5:7]}/{d[:4]}" if d and len(d) >= 10 else ""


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
    if (cam and "erro" in cam) or (sen and "erro" in sen):
        # sem a lista completa de textos não dá para saber qual é o mais novo: melhor falhar do que ler o velho
        raise RuntimeError(f"coleta incompleta: {(cam or {}).get('erro') or (sen or {}).get('erro')}")
    teor, url_teor, nota, descartados, escolhido = "", None, 0, [], None
    # 1. o texto final ou o mais novo aprovado (Casa ou comissão)
    cands = candidatos(tipo, cam, sen, num, ano)
    for cand in cands[:5]:
        txt = texto_pdf(cand["url"])
        parte = recortar(txt, cand["recorte"]) if txt else ""
        if parte and (legivel(parte, 8) if cand["recorte"] == "emendas" else legivel(parte) and e_texto_de_lei(parte)):
            escolhido, url_teor, nota = cand, cand["url"], 2
            teor = parte
            break
        descartados.append(cand["url"])
    # 1b. só as emendas de uma Casa ao texto da outra: a base é o texto que a outra Casa aprovou (o mais novo dela;
    # para projeto da Câmara no Senado, o texto inicial do Senado é o que a Câmara aprovou)
    emendas_casa = None
    if escolhido and escolhido["recorte"] != "emendas" and so_emendas(teor):
        outra = "Câmara" if escolhido["casa"] == "Senado" else "Senado"
        bases = [c for c in cands if c["casa"] == outra and c["nivel"] >= 4 and c["recorte"] != "emendas"
                 and c["data"] <= escolhido["data"]]
        ini = sen if outra == "Câmara" else cam   # o texto inicial na Casa das emendas
        if ini and ini.get("url_teor"):
            bases.append({"url": ini["url_teor"], "recorte": None, "nivel": 4, "casa": outra,
                          "desc": "texto aprovado pela Câmara" if outra == "Câmara" else "texto aprovado pelo Senado",
                          "data": ini.get("apresentacao") or ""})
        for b in bases[:3]:
            txt = texto_pdf(b["url"])
            parte = recortar(txt, b["recorte"]) if txt and b["recorte"] else txt
            if parte and legivel(parte) and e_texto_de_lei(parte) and not so_emendas(parte):
                emendas_casa = (escolhido["casa"], teor, escolhido["url"], escolhido["data"])
                escolhido = dict(b, desc=f"{b['desc']} com as emendas d{'o Senado' if outra == 'Câmara' else 'a Câmara'}",
                                 casa=emendas_casa[0], data=emendas_casa[3])
                teor, url_teor = parte, b["url"]
                break
            descartados.append(b["url"])
    # 2. senão, o texto inicial, como antes: Câmara primeiro; o Senado só se o da Câmara não tiver nota máxima. Com
    # "NOVA EMENTA", o inteiro teor da Câmara é a versão original, e o do Senado é o texto que a Câmara aprovou.
    # Também com as emendas de comissão (recorte "emendas"), a base é o texto inicial.
    emendas = ""
    if escolhido and escolhido["recorte"] == "emendas":
        emendas, teor, url_teor, nota = teor, "", None, 0
    if not teor:
        nova = tipo != "MPV" and "NOVA EMENTA" in ((cam or {}).get("ementa") or "")
        for fonte in ((sen, cam) if nova or renumerado(tipo, ano, cam) else (cam, sen)):
            if fonte and fonte.get("url_teor") and nota < 2:
                txt = texto_pdf(fonte["url_teor"])
                n = teor_confere(txt, tipo, num, ano) if txt else 0
                if (nova or renumerado(tipo, ano, cam)) and fonte is sen and n:
                    n = 2  # o texto que a Câmara aprovou não traz o número nem o ano do projeto de origem
                if n > nota:
                    if url_teor:
                        descartados.append(url_teor)
                    teor, url_teor, nota = txt, fonte["url_teor"], n
                elif txt:
                    descartados.append(fonte["url_teor"])
        if not emendas:
            casa = "Senado" if url_teor and sen and url_teor == sen.get("url_teor") else "Câmara"
            escolhido = {"nivel": 1, "desc": "texto inicial", "casa": casa,
                         "data": (sen if casa == "Senado" else cam or {}).get("apresentacao") or ""} if teor else None
        elif not teor:
            escolhido = None  # emendas sem o texto inicial não bastam
    # a ementa do texto lido
    do_senado = bool(sen) and ((escolhido or {}).get("casa") == "Senado" or renumerado(tipo, ano, cam))
    ementa_cam = (cam or {}).get("ementa") or ""
    nova_ementa = re.search(r"NOVA EMENTA:?\s*(.+)$", ementa_cam, re.S)
    if do_senado and sen.get("ementa"):
        ementa = sen["ementa"]
    elif (escolhido or {}).get("nivel", 1) >= 3 and not emendas:
        ementa = nova_ementa.group(1).strip() if nova_ementa else ""   # a do próprio texto, no começo dele
    else:
        ementa = ementa_cam or (sen or {}).get("ementa") or item.get("ementa") or ""
    so_inicial = (escolhido or {}).get("nivel", 1) == 1 and not emendas and not renumerado(tipo, ano, cam)
    desc = escolhido["desc"] if escolhido else None
    meta = {
        "chave": item["chave"], "rotulo": f"{tipo} {num}/{ano}", "prioridade": item["prioridade"],
        "ementa": ementa, "executivo": item.get("executivo", False),
        "fontes": [u for u in [(cam or {}).get("url_pagina"), (sen or {}).get("url_pagina"), url_teor] if u],
        "url_teor": url_teor, "tem_teor": bool(teor), "teor_descartado": descartados,
        "texto_lido_desc": desc, "texto_lido_data": (escolhido or {}).get("data") or None,
        "lido_em": dt.datetime.now(BRASILIA).date().isoformat(),
    }
    partes = [f"PROPOSIÇÃO: {meta['rotulo']}"]
    partes.append(f"EMENTA OFICIAL: {ementa}" if ementa else "EMENTA OFICIAL: (a do texto abaixo, no começo dele)")
    if so_inicial and (cam or {}).get("ementa_detalhada"):
        partes.append(f"EMENTA DETALHADA (Câmara): {cam['ementa_detalhada']}")
    if so_inicial and (cam or {}).get("palavras_chave"):
        partes.append(f"PALAVRAS-CHAVE (Câmara): {cam['palavras_chave']}")
    if (sen or {}).get("apelido"):
        partes.append(f"APELIDO OFICIAL (Senado/Congresso): {sen['apelido']}")
    if desc:
        partes.append(f"TEXTO LIDO: {desc} ({escolhido['casa']}, {data_br(escolhido['data'])})")
    corpo = recorte_do_teor(teor) if teor and (escolhido or {}).get("nivel", 1) == 1 else teor[:LIMITE_TEOR]
    partes.append(f"INTEIRO TEOR (começo{' e justificação' if '[...]' in corpo else ''}), de {url_teor or 'não obtido'}:")
    partes.append(corpo if teor else
                  "(inteiro teor ilegível ou de outro ato: resuma só a partir da ementa)" if descartados else
                  "(inteiro teor não obtido: resuma só a partir da ementa)")
    if emendas_casa:
        casa_em, txt_em, url_em, data_em = emendas_casa
        partes.append(f"EMENDAS D{'O SENADO' if casa_em == 'Senado' else 'A CÂMARA'} ({data_br(data_em)}), que mudam "
                      f"o texto acima; resuma o texto com elas aplicadas, de {url_em}:")
        partes.append(txt_em[:LIMITE_TEOR - 3000])
        meta["fontes"].append(url_em)
    if emendas and teor:
        partes.append(f"EMENDAS APROVADAS EM COMISSÃO DA CÂMARA ({data_br(escolhido['data'])}), que mudam o texto "
                      f"acima; resuma o texto com elas aplicadas, de {escolhido['url']}:")
        partes.append(emendas)
        meta["fontes"].append(escolhido["url"])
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
        # uma chave que saiu da fila do painel (resumo antigo refeito) entra com a prioridade mais baixa
        na_fila = {i["chave"] for i in itens}
        itens = [i for i in itens if i["chave"] in set(a.chaves)] + [
            {"chave": k, "prioridade": 5} for k in dict.fromkeys(a.chaves) if k not in na_fila]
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
