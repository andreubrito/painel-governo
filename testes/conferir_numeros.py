"""Confere números dos recortes contra as páginas oficiais (critério de aceite do brief).

Uso: python testes/conferir_numeros.py [--recortes dados/recortes] [--saida relatorio.md]
Sai com código 1 se algum número divergir.

O que confere, e contra quê (endereços lidos nas próprias páginas oficiais e testados em 26/11/2026):
- Bancadas da Câmara e quem lidera cada partido, federação, bloco e lado: página "Bancadas Atuais" do portal da Câmara
  https://www.camara.leg.br/deputados/liderancas-e-bancadas-partidarias/bancadas-atuais
- Bancadas do Senado: página "Senadores em exercício" do portal do Senado
  https://www25.senado.leg.br/web/senadores/em-exercicio
- Cinco últimas votações nominais da Câmara: votos individuais de cada votação na API da Câmara
  https://dadosabertos.camara.leg.br/api/v2/votacoes/{id}/votos (a rotina usa os arquivos anuais, não este serviço)
- Cinco últimas votações nominais do Senado: aba "Votações" da página da matéria no portal do Senado
  https://www25.senado.leg.br/web/atividade/materias/-/materia/{codigo}/votacoes
- Prazo de cada medida provisória em tramitação: página da MP no portal do Congresso Nacional
  https://www.congressonacional.leg.br/materias/medidas-provisorias/-/mpv/{codigo}
"""
import argparse
import collections
import html
import json
import os
import re
import sys
import time
import urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CABECALHO = {"User-Agent": "Mozilla/5.0 (conferencia de dados publicos)", "Accept": "text/html,application/json"}


def baixar(url, tentativas=3):
    for i in range(tentativas):
        try:
            req = urllib.request.Request(url, headers=CABECALHO)
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception:
            if i == tentativas - 1:
                raise
            time.sleep(3 * (i + 1))


def texto(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def linhas_de_tabela(h):
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
        yield [texto(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]


def br(d):
    return f"{d[8:10]}/{d[5:7]}/{d[:4]}" if d else "—"


class Relatorio:
    def __init__(self):
        self.linhas, self.divergencias, self.conferidos = [], 0, 0

    def secao(self, titulo, fonte):
        self.linhas += ["", f"## {titulo}", "", f"Fonte oficial: {fonte}", "", "| Item | Painel | Oficial | Resultado |", "|---|---|---|---|"]

    def item(self, nome, nosso, oficial):
        ok = nosso == oficial
        self.conferidos += 1
        self.divergencias += 0 if ok else 1
        self.linhas.append(f"| {nome} | {nosso} | {oficial} | {'igual' if ok else '**DIFERENTE**'} |")

    def nota(self, txt):
        self.linhas.append(f"| {txt} | | | |")


def conferir_bancadas(rec, rel):
    b = json.load(open(os.path.join(rec, "bancadas.json"), encoding="utf-8"))
    nossos = {p["sigla"].upper(): p.get("atual") or 0 for p in b["camara"]["partidos"]}
    url = "https://www.camara.leg.br/deputados/liderancas-e-bancadas-partidarias/bancadas-atuais"
    rel.secao("Bancadas da Câmara (deputados em exercício)", url)
    vistos, tabela = set(), list(linhas_de_tabela(baixar(url)))
    for cel in tabela:
        if len(cel) < 2 or not cel[1].isdigit() or cel[0].startswith(("Bancada ", "Partido")):
            continue
        nome, n = cel[0], int(cel[1])
        if " na Câmara" in nome or nome.startswith("Bloco") or nome in vistos:
            continue  # lideranças sem bancada própria e blocos (conferidos pela soma dos partidos)
        vistos.add(nome)
        siglas = [s.upper() for s in re.split(r"[\s,\-]+", nome.replace("Federação", "")) if s]
        rel.item(nome, sum(nossos.get(s, 0) for s in siglas), n)
    rel.secao("Quem lidera na Câmara", url)
    por_partido = {p["sigla"].upper(): p.get("lider_nome") for p in b["camara"]["partidos"]}
    por_bloco = {frozenset(x.upper() for x in bl["partidos"]): (bl.get("lider") or {}).get("nome") for bl in b["camara"]["blocos"]}
    por_lado = {x["papel"]: x["nome"] for x in b["liderancas"] if x["casa"] == "camara"}
    vistos = set()
    for cel in tabela:
        if len(cel) < 3 or not cel[1].isdigit() or cel[0].startswith("Bancada ") or not cel[2] or cel[0] in vistos:
            continue
        vistos.add(cel[0])
        siglas = [s.upper() for s in re.split(r"[\s,\-]+", re.sub(r"Federação|Bloco", "", cel[0])) if s]
        lado = re.match(r"(Governo|Maioria|Minoria|Oposição) na Câmara", cel[0])
        rel.item(cel[0], por_lado.get(lado.group(1)) if lado else por_bloco.get(frozenset(siglas)) if len(siglas) > 1 else por_partido.get(siglas[0]), cel[2])
    url = "https://www25.senado.leg.br/web/senadores/em-exercicio"
    rel.secao("Bancadas do Senado (senadores em exercício)", url)
    nossos = {p["sigla"].upper().replace("S/PARTIDO", "S/PARTIDO"): p.get("atual") or 0 for p in b["senado"]["partidos"]}
    oficial = collections.Counter(c[1].upper() for c in linhas_de_tabela(baixar(url)) if len(c) >= 3 and c[1] and c[1] != "Partido")
    for sigla, n in sorted(oficial.items(), key=lambda x: -x[1]):
        rel.item(sigla, nossos.get(sigla, 0), n)
    rel.item("Total", sum(nossos.values()), sum(oficial.values()))


def conferir_votacoes(rec, rel, n=5):
    vs = json.load(open(os.path.join(rec, "votacoes.json"), encoding="utf-8"))["votacoes"]
    ordem = lambda v: (v.get("data") or "", v.get("hora") or "")
    for casa in ("camara", "senado"):
        ult = sorted([v for v in vs if v["casa"] == casa and not v.get("sec")], key=ordem, reverse=True)[:n]
        if casa == "camara":
            rel.secao("Cinco últimas votações nominais da Câmara (Sim e Não)", "https://dadosabertos.camara.leg.br/api/v2/votacoes/{id}/votos")
        else:
            rel.secao("Cinco últimas votações nominais do Senado (Sim e Não)", "https://www25.senado.leg.br/web/atividade/materias/-/materia/{código}/votacoes")
        for v in ult:
            nome = f"{v.get('rot') or v['id']} · {br(v.get('data'))} {v.get('hora') or ''}".strip()
            if casa == "camara":
                vid = v["id"].split("-", 1)[1]
                dados = json.loads(baixar(f"https://dadosabertos.camara.leg.br/api/v2/votacoes/{vid}/votos"))["dados"]
                cont = collections.Counter(x["tipoVoto"] for x in dados)
                oficial = f"{cont.get('Sim', 0)} a {cont.get('Não', 0)}"
            else:
                cod = v["id"].split("-", 1)[1]
                det = json.load(open(os.path.join(rec, "votacao", v["id"] + ".json"), encoding="utf-8"))
                if not det.get("url"):
                    rel.nota(f"{nome}: votação sem matéria associada, sem página oficial para conferir")
                    continue
                pagina = baixar(det["url"].rstrip("/") + "/votacoes")
                i = pagina.find(f'id="votacao_{cod}"')
                if i < 0:
                    i = pagina.find(f"votacao_{cod}")
                m = re.search(r'data-resultados="(.*?)"', pagina[i:]) if i >= 0 else None
                if not m:
                    rel.nota(f"{nome}: votação {cod} não encontrada na página da matéria")
                    rel.divergencias += 1
                    continue
                votos = re.findall(r"voto=([^,]+),", html.unescape(m.group(1)))
                oficial = f"{votos.count('Sim')} a {votos.count('Não')}"
            rel.item(nome, f"{v.get('s')} a {v.get('n')}", oficial)


def conferir_mpvs(rec, rel):
    p = json.load(open(os.path.join(rec, "prazos.json"), encoding="utf-8"))
    rel.secao("Prazo final de cada medida provisória em tramitação", "página de cada MP em https://www.congressonacional.leg.br/materias/medidas-provisorias/")
    for mp in p["mpvs"]:
        t = texto(baixar(mp["url"]))
        m = re.search(r"Deliberação da Medida Provisória: (?:(\d{2}/\d{2}/\d{4}) a (\d{2}/\d{2}/\d{4})|A partir de (\d{2}/\d{2}/\d{4}))", t)
        if not m:
            oficial = "não encontrado"
        else:
            oficial = m.group(2) or "sem data final"  # "A partir de": prazo suspenso (MP sobrestada)
        nosso = br(mp["prazo_fim"]) if mp.get("prazo_fim") else "sem data final"
        rel.item(f"{mp['chave'].replace('-', ' ', 1).replace('-', '/')} ({mp.get('situacao', '').lower()})", nosso, oficial)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recortes", default=os.path.join(RAIZ, "dados", "recortes"))
    ap.add_argument("--saida")
    a = ap.parse_args()
    meta = json.load(open(os.path.join(a.recortes, "meta.json"), encoding="utf-8"))
    rel = Relatorio()
    rel.linhas = ["# Conferência dos números com as páginas oficiais", "",
                  f"Recortes gerados em {meta.get('gerado_em', '—')}. Conferência feita em {time.strftime('%d/%m/%Y %H:%M')} (horário do computador que rodou)."]
    for etapa in (conferir_bancadas, conferir_votacoes, conferir_mpvs):
        try:
            etapa(a.recortes, rel)
        except Exception as e:  # uma página fora do ar não derruba as outras conferências
            rel.linhas += ["", f"**Falha ao conferir ({etapa.__name__}):** {e}"]
            rel.divergencias += 1
    rel.linhas += ["", f"**Resultado:** {rel.conferidos} números conferidos, {rel.divergencias} divergência(s) ou falha(s)."]
    saida = "\n".join(rel.linhas) + "\n"
    print(saida)
    if a.saida:
        with open(a.saida, "w", encoding="utf-8") as f:
            f.write(saida)
    sys.exit(1 if rel.divergencias else 0)


if __name__ == "__main__":
    main()
