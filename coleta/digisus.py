"""Coletor do prefeito que aparece nos relatórios de gestão da saúde (DigiSUS Gestor, Ministério da Saúde).

Serviço (acesso público, sem chave, testado em 22/12/2026; robots.txt sem restrição):
  digisusgmp.saude.gov.br/v1.5/transparencia/downloads/list     documentos de um município na gestão 2026-2029, em JSON
  digisusgmp.saude.gov.br/storage/relatorio/...                 o relatório em PDF: "Informações da Gestão" traz o prefeito

Todo município entrega o relatório quadrimestral da saúde (Lei Complementar 141/2012, art. 36). O nome do prefeito vem do cadastro do
Siops, orçamento da saúde, com a data da consulta. É um cadastro diferente do CadSUAS, preenchido por outra secretaria, e por isso
serve de segunda prova. Também atrasa: das trocas conhecidas em 22/12/2026, mostrava o prefeito novo em cerca de metade.

A lista é uma consulta por município; o PDF só é baixado quando há relatório novo. Só o nome do prefeito, a data e o endereço
do documento são guardados: o relatório traz telefone e e-mail de outras pessoas, que não entram.
"""
import datetime as dt
import json
import os
import re
import threading
import time
import urllib.parse

import duckdb

from .http import FalhaDeColeta, baixar, em_paralelo, gravar_json

LISTA = "https://digisusgmp.saude.gov.br/v1.5/transparencia/downloads/list"
SEGUNDOS = int(os.environ.get("PAINEL_DIGISUS_SEGUNDOS", "300"))
TRABALHADORES = 4
DIAS_CICLO = 14      # o relatório muda a cada quatro meses: basta ver cada município de novo em duas semanas
FASES = {2026: 9}            # ano em que a gestão da saúde começa -> código da gestão no serviço
_pdfium = threading.Lock()   # a biblioteca de PDF não aceita duas leituras ao mesmo tempo


def fase(hoje):
    anos = [a for a in FASES if a <= hoje.year <= a + 3]
    if not anos:
        raise FalhaDeColeta(f"digisus: falta o código da gestão da saúde de {hoje.year} em FASES")
    return FASES[anos[0]]


def prefeito(texto):
    """(nome, data da consulta ao Siops) na identificação do relatório, ou None."""
    m = re.search(r"Prefeito\(a\)[ \t]+([^\r\n]+?)[ \t]*[\r\n]", texto)
    if not m or re.search(r"\d|indispon", m[1], re.I):
        return None
    d = re.search(r"SIOPS\)\s*Data da consulta:\s*(\d\d)/(\d\d)/(\d{4})", texto[m.end():])
    return (m[1].strip(), f"{d[3]}-{d[2]}-{d[1]}") if d else None


def _texto(pdf, paginas=4):
    import pypdfium2
    with _pdfium:
        doc = pypdfium2.PdfDocument(pdf)
        try:
            saida = []
            for i in range(min(paginas, len(doc))):
                t = doc[i].get_textpage()
                saida.append(t.get_text_range())
                t.close()
            return "\n".join(saida)
        finally:
            doc.close()


def relatorios(resposta):
    """[(emissão, tipo, endereço)] dos relatórios de gestão, do mais novo para o mais velho. O parecer do conselho não entra."""
    saida = []
    for p in resposta.get("projetos") or []:
        for v in p.get("documentos_vigentes") or []:
            url = v.get("ds_url_download_documento") or ""
            if re.search(r"/relatorio/(rdaq|rdqa|rag)/", url):
                saida.append(((v.get("dt_emissao") or "")[:10], (p.get("tipo") or {}).get("ds_projeto_tipo"), url))
    return sorted(saida, reverse=True)


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    visto, codigo = {}, fase(hoje)
    if base_anterior and os.path.exists(os.path.join(base_anterior, "gestores.json")):
        with open(os.path.join(base_anterior, "gestores.json"), encoding="utf-8") as f:
            visto = json.load(f)["visto"]
    base = os.path.dirname(os.path.abspath(base_anterior or destino))
    municipios = dict(duckdb.connect().execute(f"select ibge, uf from read_parquet('{base}/municipios/municipios.parquet') where uf <> 'DF'").fetchall())
    fila = sorted(municipios, key=lambda k: ((visto.get(k) or {}).get("em") or "", k))
    nunca = sum(k not in visto for k in fila)
    parte = fila[:max(nunca, -(-len(fila) // DIAS_CICLO))]
    fim = time.time() + SEGUNDOS

    def um(ibge):
        if time.time() > fim:
            return None
        q = urllib.parse.urlencode({"co_fase": codigo, "sg_uf": municipios[ibge], "co_municipio_ibge": ibge[:6]})
        corpo = baixar(f"{LISTA}?{q}", tentativas=3, tempo=60)
        docs = relatorios(json.loads(corpo)) if corpo.strip() else []      # sem documento, a resposta vem vazia
        antes = visto.get(ibge) or {}
        for emissao, tipo, url in docs[:2]:
            if url == antes.get("url"):
                return antes, False
            achado = prefeito(_texto(baixar(url, tentativas=3, tempo=90)))
            if achado:
                return {"nome": achado[0], "consulta": achado[1], "emissao": emissao, "tipo": tipo, "url": url}, True
        return {k: v for k, v in antes.items() if k != "em"}, False

    lidos = novos = falhas = 0
    for ibge, r in em_paralelo(um, parte, TRABALHADORES, desiste=8):
        if isinstance(r, Exception):
            falhas, erro = falhas + 1, r
        elif r is not None:
            lidos += 1
            novos += r[1]
            visto[ibge] = r[0] | {"em": hoje.isoformat()}
    if falhas and (not lidos or falhas > max(10, 0.2 * (lidos + falhas))):
        raise FalhaDeColeta(f"digisus: {falhas} de {lidos + falhas} consultas falharam (a última: {str(erro)[:200]})")
    gravar_json(os.path.join(destino, "gestores.json"), {"visto": visto})
    com = sum(1 for v in visto.values() if v.get("nome"))
    resumo = {"municipios": len(municipios), "vistos": len(visto), "com_nome": com, "lidos_agora": lidos, "relatorios_novos": novos, "falhas": falhas,
              "mais_antiga": min((v["em"] for v in visto.values()), default=None), "consultado_em": hoje.isoformat(), "avisos": []}
    log(f"  digisus: {lidos} municípios consultados agora, {novos} relatórios lidos ({falhas} falhas); {len(visto)} de {len(municipios)} vistos, {com} com o prefeito")
    return resumo
