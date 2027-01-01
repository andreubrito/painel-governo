"""Confere a nota do dia da capa: a lista de fatos (recortes/nota.py) e o teste que a nota escrita precisa passar (ferramentas/nota).

Uso: python testes/conferir_nota.py [--recortes dados/recortes]
Sai com código 1 se alguma regra falhar. Os casos são fictícios; com --recortes, confere também os fatos do dia.

1. Dia cheio, dia parado e recorte quebrado: o que entra na lista, com data, endereço e fonte; a falha só deixa o dia sem fatos.
2. A nota certa passa. Reprovam: número, data, dia da semana, quantidade, nome e sigla que não estão no fato, ligação errada, texto longo, juízo,
   previsão, nota de outro dia, nota que só repete o quadro e nota igual à de ontem.
3. O endereço que vai ao site sai do fato, e só leva ao site ou a agência oficial.
4. A rotina e a da nota dividem a fila e a cópia guardada: sem a mesma lista de caminhos, o GitHub não acha o dado.
5. Quem escreve lê os fatos e a última nota do que a rotina guardou no GitHub, e nunca do site, que pode pedir login.
   Os dois agentes da rodada abrem com poucas ferramentas: é o que segura o gasto de cada manhã.
"""
import copy
import datetime as dt
import io
import json
import os
import re
import sys
import tempfile
import zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from ferramentas.nota import preparar  # noqa: E402
from ferramentas.nota.conferir import conferir, publicavel  # noqa: E402
from recortes import emendas, gerar, nota  # noqa: E402

ruim = 0


def confere(ok, o_que, detalhe=""):
    global ruim
    ruim += not ok
    print(("ok    " if ok else "FALHA ") + o_que + ("" if ok else f": {detalhe}"))


def gravar(saida, nome, obj):
    c = os.path.join(saida, nome)
    os.makedirs(os.path.dirname(c), exist_ok=True)
    with open(c, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)


def fatos(hoje, recortes, noticias=()):
    with tempfile.TemporaryDirectory() as d:
        for nome, obj in recortes.items():
            gravar(d, nome, obj)
        return nota.gerar(d, dt.date.fromisoformat(hoje), gravar, list(noticias))


# ---------- 1. os fatos ----------
SESSAO = {"id": "9", "casa": "camara", "data": "2027-03-10", "hora": "14:00", "tipo": "Sessão Deliberativa", "titulo": "", "plenario": True, "n_itens": 8, "n_exec": 2, "orgao_nome": "Plenário"}
CHEIO = {
    "hoje.json": {"hoje": "2027-03-10", "desde": "2027-03-09", "pauta_hoje": [SESSAO], "fora_hoje": [], "proximo_evento": SESSAO, "recesso": {"inicio": "2027-07-18", "fim": "2027-08-01"},
                  "votacoes": [{"id": "v1", "casa": "camara", "data": "2027-03-09", "prop": "PL-9001-2027", "rot": "PL 9001/2027", "ap": "Marco das Praças", "res": "Aprovado", "fim": ["ok", "Aprovado, vai ao Senado"], "k": 1, "s": 312, "n": 101, "og": "S"},
                               {"id": "v2", "casa": "camara", "data": "2027-03-09", "prop": "PL-9001-2027", "rot": "PL 9001/2027", "res": "Rejeitado", "k": 5, "s": 90, "n": 300}],
                  "mpvs_novas": [{"chave": "MPV-9002-2027", "data": "2027-03-09", "ementa": "Abre crédito para a defesa civil", "prazo": "2027-05-07"}],
                  "vetos_novos": [{"chave": "VET-3-2027", "data": "2027-03-09", "assunto": "Uso de praças", "materia": "PL-9003-2025", "total": True}],
                  "mudancas": [], "andamentos": [{"chave": "PL-9004-2027", "nivel": "baixo", "rotulo": "Ofício", "data": "2027-03-09"},
                                                    {"chave": "PL-9007-2027", "nivel": "alto", "rotulo": "Transformada em norma jurídica", "data": "2027-03-10", "ementa": "Isenta de imposto a obra em praça…"},
                                                    {"chave": "PL-9008-2027", "nivel": "alto", "rotulo": "Transformada em norma jurídica", "data": "2027-03-10", "ementa": "Trata de…"}],
                  "emendas": {"d_pago": 344e6, "d_empenhado": 0, "data_arquivo": "2027-03-10", "data_anterior": "2027-03-08"}, "quadro": {"dias": [], "ate": "2027-04-09"}},
    "prazos.json": {"mpvs": [], "vetos": [{"chave": "VET-3-2027", "sobrestando": False}], "sancao": [{"identificacao": "PL 9005/2024", "chave": "PL-9005-2024", "fim": "2027-03-15", "ementa": "Cria a semana da praça"},
                                                                                                       {"identificacao": "PL 9006/2024", "chave": "PL-9006-2024", "fim": "2027-06-15", "ementa": "Longe"}]},
    "prop/%d.json" % (9007 % nota.N_FATIAS): {"PL-9007-2027": {"chave": "PL-9007-2027", "ementa": "Isenta de imposto a obra em praça pública e dá outras providências."}}}
NOTICIAS = [{"v": "gov", "q": "2027-03-09T18:00", "t": "Lula sanciona lei das praças", "l": "https://agenciagov.ebc.com.br/noticias/202703/lei", "r": "", "x": []},
            {"v": "camara", "q": "2027-03-09T19:00", "t": "Comissão aprova projeto sobre bancos de praça", "l": "https://www.camara.leg.br/noticias/1-x", "r": "", "x": []},
            {"v": "brasil", "q": "2027-03-09T20:00", "t": "Ministro da Saúde visita hospital", "l": "https://agenciabrasil.ebc.com.br/saude/x", "r": "Saúde", "x": []},
            {"v": "gov", "q": "2027-03-01T18:00", "t": "Governo publica decreto antigo", "l": "https://agenciagov.ebc.com.br/noticias/202703/velho", "r": "", "x": []},
            {"v": "gov", "q": "2027-03-09T18:00", "t": "Governo sanciona lei em endereço estranho", "l": "https://exemplo.com/lei", "r": "", "x": []}]
c = fatos("2027-03-10", CHEIO, NOTICIAS)
F = {f["id"]: f for f in c["fatos"]}
confere({"votacao-camara-PL-9001-2027", "mp-MPV-9002-2027", "veto-3-2027", "sessao-9", "emendas", "prazo-sancao-2027-03-15"} <= F.keys(), "dia cheio: votação, medida provisória, veto, sessão, emendas e prazo entram", list(F))
v = F.get("votacao-camara-PL-9001-2027", {"texto": ""})["texto"]
confere("vai ao Senado" in v and "312 votos sim e 101 não" in v and "Marco das Praças" in v and " 90 votos" not in v and sum(f["id"].startswith("votacao") for f in c["fatos"]) == 1, "dia cheio: uma votação por projeto, a que mais decide, com o placar", v)
confere([f["texto"] for f in c["fatos"] if f["id"].startswith("noticia")] == ["Agência Gov, 09/03/2027, 18h: “Lula sanciona lei das praças”."], "notícias: só a oficial, nova e de peso", [f["texto"] for f in c["fatos"] if f["id"].startswith("noticia")])
confere("R$ 344 milhões pagos" in F["emendas"]["texto"] and "empenhados" not in F["emendas"]["texto"], "emendas: o valor por extenso, só do que aumentou", F["emendas"]["texto"])
confere(not any("9006" in f["texto"] or "9004" in f["texto"] for f in c["fatos"]), "prazo distante e andamento sem peso ficam de fora")
confere(F.get("andamento-PL-9007-2027", {}).get("faz") == "Isenta de imposto a obra em praça pública e dá outras providências", "projeto do Executivo que virou lei sem resumo leva a ementa inteira, da ficha", F.get("andamento-PL-9007-2027"))
confere(gerar.N_FATIAS == nota.N_FATIAS, "a nota procura a ficha na mesma fatia em que ela é gravada")
confere("andamento-PL-9008-2027" in F and "faz" not in F["andamento-PL-9008-2027"], "sem a ficha, a ementa cortada não entra", F.get("andamento-PL-9008-2027"))
igual = {**CHEIO, "hoje.json": {**CHEIO["hoje.json"], "emendas": {**CHEIO["hoje.json"]["emendas"], "data_anterior": "2027-03-10T01:00:00-03:00"}}}
confere(not any(f["id"] == "emendas" for f in fatos("2027-03-10", igual)["fatos"]), "emendas: um dia não se compara com ele mesmo")
confere([f["novo"] for f in c["fatos"]] == sorted((f["novo"] for f in c["fatos"]), reverse=True), "o que é novo vem antes do que está em curso")
# 31/12/2026: o Portal publicou à 1h e às 21h54. O resumo soma os dois, contra o arquivo de 18/12
ARQ = [["2026-12-31T21:54:10-03:00", "2026-12-31T01:00:27-03:00", 2, 30.0, 50.0], ["2026-12-31T01:00:27-03:00", "2026-12-18T01:55:05-03:00", 2, 5.0, 101.0], ["2026-12-18T01:55:05-03:00", "2026-12-14T01:00:00-03:00", 1, 9.0, 9.0]]
MOV = [[ARQ[0][0], "A", 2026, 0, 0, None, None, None, 0.0, 50.0, False], [ARQ[0][0], "B", 2026, 0, 1, None, None, None, 30.0, 0.0, False], [ARQ[1][0], "A", 2026, 0, 0, None, None, None, 0.0, 100.0, False],
       [ARQ[1][0], "C", 2026, 0, 2, None, None, None, 5.0, 1.0, False], [ARQ[2][0], "A", 2026, 0, 0, None, None, None, 9.0, 9.0, False]]
do_dia, soma = emendas.ultimo_dia(ARQ, MOV)
confere([a[0][:10] for a in do_dia] == ["2026-12-31"] * 2 and do_dia[-1][1][:10] == "2026-12-18" and {x[1]: (x[8], x[9]) for x in soma} == {"A": (0.0, 150.0), "B": (30.0, 0.0), "C": (5.0, 1.0)},
        "emendas: dois arquivos no mesmo dia somam, contra o de um dia anterior", (do_dia, soma))
confere(emendas.ultimo_dia(ARQ[2:], MOV[4:])[0] == ARQ[2:], "emendas: com um arquivo só no dia, nada muda")
PARADO = {"hoje.json": {"hoje": "2027-01-02", "desde": "2026-12-31", "recesso": {"inicio": "2026-12-23", "fim": "2027-02-01"}}}
p = fatos("2027-01-02", PARADO)
confere({f["id"] for f in p["fatos"]} == {"recesso", "sem-pauta"}, "dia parado: o recesso e a falta de sessão, e mais nada", [f["id"] for f in p["fatos"]])
confere(fatos("2027-01-02", {})["fatos"] == [], "sem nenhum recorte: lista vazia, sem erro")
debug = os.environ.pop("PAINEL_DEBUG", None)
q = fatos("2027-03-10", {**CHEIO, "hoje.json": {**CHEIO["hoje.json"], "votacoes": [{"casa": "camara", "prop": "PL-1-2027", "res": "x"}]}})
confere(q["fatos"] == [] and "KeyError" in q.get("erro", ""), "recorte fora do formato: o dia fica sem fatos, com o motivo, e a rotina segue", q)
if debug:
    os.environ["PAINEL_DEBUG"] = debug
CASOS_REAIS = [("dia cheio", c), ("dia parado", p)]
if "--recortes" in sys.argv:
    with open(os.path.join(sys.argv[sys.argv.index("--recortes") + 1], "nota", "fatos.json"), encoding="utf-8") as f:
        real = json.load(f)
    confere(not real.get("erro") and len(real["fatos"]) > 0, f"fatos de {real['dia']}: {len(real['fatos'])}, sem erro", real.get("erro"))
    CASOS_REAIS.append(("fatos do dia", real))
for nome, d in CASOS_REAIS:
    mal = [f["id"] for f in d["fatos"] if not (re.fullmatch(r"[A-Za-z0-9-]+", f["id"]) and f["texto"].endswith((".", "”.")) and re.match(r"/(?!/)|https://", f["url"]) and f["fonte"]
                                               and all(re.fullmatch(r"\d{4}-\d\d-\d\d", x) for x in f["datas"]) and "None" not in f["texto"])]
    confere(not mal and len({f["id"] for f in d["fatos"]}) == len(d["fatos"]), f"{nome}: todo fato com id próprio, frase inteira, endereço, fonte e datas", mal)
    confere(not [f["id"] for f in d["fatos"] if f.get("faz", "").endswith("…")], f"{nome}: nenhuma descrição de proposição cortada no meio")

# ---------- 2. a nota ----------
DOC = {"dia": "2026-12-30", "desde": "2026-12-29", "fatos": [
    {"id": "veto-65-2026", "novo": True, "quadro": False, "url": "/proposicao?id=PL-4558-2019", "fonte": "Congresso Nacional", "datas": ["2026-12-29"],
     "texto": "Veto parcial publicado em 29/12/2026: Direitos das pessoas vitimadas por queimaduras, PL 4558/2019. O resto do texto virou lei.",
     "faz": "Assegura às pessoas vitimadas por queimaduras assistência integral pelo Sistema Único de Saúde.", "regra": "O Congresso decide se mantém ou derruba; são precisos 257 deputados e 41 senadores."},
    {"id": "noticia-1", "novo": True, "quadro": False, "url": "https://agenciagov.ebc.com.br/noticias/x", "fonte": "Agência Gov", "datas": ["2026-12-29"], "texto": "Agência Gov, 29/12/2026, 16h34: “Brasil aciona Lei de Reciprocidade”."},
    {"id": "prazo-sancao-2027-01-13", "novo": False, "quadro": True, "url": "/congresso?dia=2027-01-13#vence", "fonte": "Congresso Nacional", "datas": ["2027-01-13"], "texto": "Em 13/01/2027 acaba o prazo para sancionar ou vetar 3 projetos: PLN 24/2026 (PLOA 2027)."}]}
TEXTOS = {"noticia-1": "O Ministério das Relações Exteriores apresentou nesta segunda-feira (28/12) pedido contra a União Europeia por restrições a carne de aves e mel."}
A = {"t": "Virou lei ontem, com veto parcial, o projeto que garante [assistência integral no SUS a vítimas de queimaduras](veto-65-2026).", "f": ["veto-65-2026"]}
B = {"t": "O presidente tem até 13 de janeiro para sancionar ou vetar [três projetos, entre eles o Orçamento de 2027](prazo-sancao-2027-01-13).", "f": ["prazo-sancao-2027-01-13"]}
C = {"t": "O Ministério das Relações Exteriores pediu na segunda-feira, 28 de dezembro, [contramedidas contra a União Europeia](noticia-1).", "f": ["noticia-1"]}
N = lambda *fr, dia="2026-12-30": {"dia": dia, "frases": [copy.deepcopy(x) for x in fr]}
troca = lambda fr, a, b, f=None: {"t": fr["t"].replace(a, b), "f": f or fr["f"]}
for nome, n in (("uma frase", N(A)), ("duas frases", N(A, B)), ("notícia com a data que só o texto dela traz", N(C))):
    e = conferir(n, DOC, TEXTOS)
    confere(not e, f"nota certa passa: {nome}", e)
# a agência escreve "nesta terça-feira (29)": a data vale se o dia do mês cair naquele dia da semana
HOJE = {**DOC, "fatos": [{**DOC["fatos"][1], "datas": ["2026-12-30"], "texto": "Agência Gov, 30/12/2026, 10h20: “Sancionada a lei do streaming”."}]}
O = N({"t": "O presidente sancionou ontem, com vetos, a [lei do streaming](noticia-1), que cobra contribuição das plataformas.", "f": ["noticia-1"]})
for dia_da_agencia, certo in (("terça-feira (29)", True), ("última terça (29)", True), ("quarta-feira (29)", False), ("segunda-feira (28)", False)):
    e = conferir(O, HOJE, {"noticia-1": f"O presidente sancionou, nesta {dia_da_agencia}, com vetos, a lei que cobra contribuição das plataformas."})
    confere(not e if certo else any("'ontem'" in x for x in e), f"ontem, com a agência dizendo {dia_da_agencia}: {'passa' if certo else 'reprova'}", e)
ERRADAS = [
    ("número que não está no fato", N(troca(B, "três", "4")), "número '4'"),
    ("quantidade contada por quem escreve", N(troca(B, "três", "cinco")), "quantidade 'cinco'"),
    ("data trocada", N(troca(B, "13 de janeiro", "14 de janeiro")), "14 de janeiro"),
    ("data de outro fato", N(A, {"t": "O prazo de 13 de janeiro vale para a [assistência integral](veto-65-2026).", "f": ["veto-65-2026"]}), "13 de janeiro"),
    ("mês que não é do fato", N(troca(B, "até 13 de janeiro", "até março")), "mês 'março'"),
    ("ontem que não foi ontem", N(troca(C, "na segunda-feira, 28 de dezembro,", "anteontem, e hoje repetiu,")), "'hoje'"),
    ("dia da semana errado", N(troca(C, "segunda-feira", "sexta-feira")), "dia da semana"),
    ("nome que não está no fato", N(troca(A, "o projeto", "o projeto do deputado Fulano")), "nome 'Fulano'"),
    ("frase que começa com nome de fora", N(troca(A, "Virou lei", "Haddad assinou")), "Haddad"),
    ("sigla que não está no fato", N(troca(A, "o projeto", "o projeto da ANS")), "sigla 'ANS'"),
    ("fato que não existe", N(troca(A, "](veto-65-2026)", "](veto-99-2026)", ["veto-99-2026"])), "não existe"),
    ("ligação para fato que a frase não cita", N(troca(A, "](veto-65-2026)", "](noticia-1)")), "não está entre os fatos"),
    ("frase sem ligação", N({"t": "Virou lei ontem, com veto parcial, o projeto sobre vítimas de queimaduras no país.", "f": ["veto-65-2026"]}), "sem ligação"),
    ("endereço escrito por quem escreve", N(troca(A, "](veto-65-2026)", "](https://exemplo.com)")), "sem ligação"),
    ("previsão", N(troca(B, "tem até 13 de janeiro para sancionar", "deve sancionar até 13 de janeiro")), "'deve'"),
    ("juízo de valor", N(troca(A, "o projeto", "o importante projeto")), "'importante'"),
    ("assunto eleitoral", N(troca(A, "ontem", "ontem, depois da eleição")), "eleiç"),
    ("aspas que não são citação", N(troca(A, "com veto parcial", "com “veto simbólico”")), "entre aspas"),
    ("travessão", N(troca(A, ", com veto parcial,", " — com veto parcial —")), "travessão"),
    ("marcação de página", N(troca(A, "ontem", "<b>ontem</b>")), "formatação"),
    ("texto longo", N(A, B, troca(C, "contramedidas", "contramedidas por restrições a carne de aves e mel, " + "restrições a carne de aves e mel, " * 4)), "caracteres"),
    ("frases demais", N(A, B, C, A), "4 frases"),
    ("nota de outro dia", N(A, dia="2026-12-29"), "a nota é de 2026-12-29"),
    ("só o que o quadro já mostra", N(B), "só repete"),
    ("formato quebrado", {"dia": "2026-12-30", "frases": "texto"}, "formato"),
    ("frase sem fato", N({"t": A["t"], "f": []}), "sem fato"),
]
for nome, n, sinal in ERRADAS:
    e = conferir(n, DOC, TEXTOS)
    confere(any(sinal in x for x in e), f"reprova: {nome}", e or "passou")
pub = publicavel(N(A, C), DOC, "07:12")
confere(pub["frases"][0] == ["Virou lei ontem, com veto parcial, o projeto que garante ", ["assistência integral no SUS a vítimas de queimaduras", "/proposicao?id=PL-4558-2019"], "."] and pub["hora"] == "07:12",
        "o endereço que vai ao site sai do fato", pub)
confere(any("quase a mesma" in x for x in conferir(N(A), DOC, TEXTOS, {**publicavel(N(A), DOC, "07:12"), "dia": "2026-12-29"})), "reprova: a mesma nota de ontem")
for url in ("https://exemplo.com/a", "//exemplo.com", "javascript:alert(1)", "https://agenciagov.ebc.com.br.exemplo.com/noticias/"):
    d = copy.deepcopy(DOC)
    d["fatos"][0]["url"] = url
    try:
        publicavel(N(A), d, "07:12")
        confere(False, f"endereço de fora não vai ao site: {url}", "passou")
    except ValueError:
        confere(True, f"endereço de fora não vai ao site: {url}")

# ---------- 4. as duas rotinas ----------
r, n = (open(os.path.join(RAIZ, ".github", "workflows", x), encoding="utf-8").read() for x in ("rotina.yml", "nota.yml"))
bloco = lambda t: re.findall(r"path: \|\n((?: +dados/\S+\n)+) +key: painel-dados-", t)
limpos = lambda t: {tuple(x.split()) for x in bloco(t)}
confere(len(limpos(r)) == 1 and limpos(r) == limpos(n), "a nota procura o dado guardado com a mesma lista de caminhos da rotina", (limpos(r), limpos(n)))
grupo = lambda t: re.search(r"concurrency:\n  group: (\S+)\n  cancel-in-progress: (\S+)", t).groups()
confere(grupo(r) == grupo(n) == ("rotina-producao", "false"), "a nota e a rotina dividem a fila da publicação", (grupo(r), grupo(n)))
confere("restore-keys: nota-" in r and "restore-keys: nota-" in n, "a rotina da tarde traz a nota da manhã")
confere("${{ inputs.nota }}" in n and not re.search(r"run:[^\n]*\$\{\{ inputs|^\s+(?!NOTA:)\S.*\$\{\{ inputs\.nota", n, re.M), "o texto da nota entra como variável, e não no meio do comando")
depois = lambda t, nome: 0 < t.find("bash scripts/publicar.sh") < t.find(f"name: {nome}\n")
confere(depois(r, "nota-fatos") and depois(n, "nota-publicada") and "dados/recortes/nota/fatos.json" in r[r.find("name: nota-fatos"):], "os fatos e a nota ficam guardados no GitHub, e só depois de publicar")

# ---------- 5. a rodada lê o que a rotina guardou, e não o site, que pode pedir login ----------
def pacote(**arquivos):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for k, v in arquivos.items():
            z.writestr(k.replace("__", "/") + ".json", json.dumps(v))
    return b.getvalue()


ARTEFATOS = [{"id": 1, "created_at": "2026-12-30T09:32:00Z", "expired": False, "workflow_run": {"head_branch": "main"}},
             {"id": 2, "created_at": "2026-12-30T16:43:00Z", "expired": False, "workflow_run": {"head_branch": "main"}},
             {"id": 3, "created_at": "2026-12-30T17:00:00Z", "expired": False, "workflow_run": {"head_branch": "outro-ramo"}},
             {"id": 4, "created_at": "2026-12-30T18:00:00Z", "expired": True, "workflow_run": {"head_branch": "main"}}]
ZIPS = {i: pacote(recortes__nota__fatos={"dia": "2026-12-30", "de": i}, nota__nota={"dia": "2026-12-29", "hora": "07:12"}) for i in (1, 2, 3, 4)}
preparar.gh = lambda c: ZIPS[int(c.split("/")[-2])] if c.endswith("/zip") else json.dumps({"artifacts": ARTEFATOS if "name=nota-fatos" in c else []}).encode()
g = preparar.guardado("nota-fatos")
confere(g.get("fatos.json", {}).get("de") == 2 and g.get("nota.json", {}).get("dia") == "2026-12-29", "vale o pacote mais novo da main que ainda não venceu", g)
confere(preparar.guardado("nota-publicada") == {}, "sem pacote guardado, a leitura volta vazia")
confere(preparar.mais_nova({"dia": "2026-12-29", "hora": "07:12"}, None, {}, {"dia": "2026-12-30", "hora": "07:09"})["dia"] == "2026-12-30" and preparar.mais_nova(None, {}) == {}, "a última nota é a de data mais nova")
fontes = {x: open(os.path.join(RAIZ, "ferramentas", "nota", x), encoding="utf-8").read() for x in ("preparar.py", "publicar.py")}
confere(not [x for x, t in fontes.items() if re.search(r"endereco|/recortes/|quadropolitico", t)], "nenhum passo da rodada depende de abrir o site")
rodada = open(os.path.join(RAIZ, "ferramentas", "nota", "RODADA.md"), encoding="utf-8").read()
for nome, usa in (("nota-leitor", "Read, Write"),):
    t = open(os.path.join(RAIZ, ".claude", "agents", nome + ".md"), encoding="utf-8").read()
    confere(f"\nname: {nome}\n" in t and f"\ntools: {usa}\nmodel: sonnet\n" in t and f"`{nome}`" in rodada, f"o agente {nome} abre com poucas ferramentas e está na rodada")
print("tudo certo" if not ruim else f"{ruim} falha(s)")
sys.exit(1 if ruim else 0)
