"""Confere o briefing: a leitura da página da edição, o que a reprova, o envio e a volta ao site (ferramentas/briefing), e os blocos novos da capa.

Uso: python testes/conferir_briefing.py [--recortes dados/recortes]
Sai com código 1 se alguma regra falhar. A edição é fictícia; com --recortes, confere também os números da capa contra as páginas deles.

1. A página vira dados sem perder nem inventar: título, link, veículo, hora e texto iguais; a foto fica de fora.
2. Reprovam: edição de outro dia, sem data, sem destaque, com menos notícias do que diz ter, sem resumo. Item torto sai sozinho, com aviso.
3. O endereço que vai ao site é sempre https; o texto perde os caracteres invisíveis.
4. O que se envia volta igual; envio cortado ou grande demais é recusado; ficam guardadas as últimas 14 edições.
5. As três rotinas que publicam dividem a fila e trazem a nota e o briefing, para uma não tirar do site o que a outra pôs.
6. A capa: o dinheiro livre, a troca de ministros e as ações do Supremo são a mesma conta das páginas Governo e Leis no Supremo.
"""
import copy
import datetime as dt
import json
import os
import re
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from ferramentas.briefing import receber  # noqa: E402
from ferramentas.briefing.conferir import FUSO, conferir  # noqa: E402
from ferramentas.briefing.extrair import extrair  # noqa: E402
from ferramentas.briefing.publicar import TETO, comprimir  # noqa: E402
from recortes import capa  # noqa: E402
from scripts import montar_site  # noqa: E402

ruim = 0


def confere(ok, o_que, detalhe=""):
    global ruim
    ruim += not ok
    print(("ok    " if ok else "FALHA ") + o_que + ("" if ok else f": {detalhe}"))


HOJE = "2026-12-31"
FOTO = '<figure><a href="https://jornal.exemplo/{i}" tabindex="-1" aria-hidden="true"><img src="data:image/webp;base64,UklGRg==" alt=""></a></figure>'


def art(cls, i, veiculo="Jornal A", hora="2026-12-31T05:10-03:00"):
    return (f'<article class="{cls} com-foto">{FOTO.format(i=i)}<div class="txt"><p class="meta"><span class="veiculo">{veiculo}</span> · <time datetime="{hora}">hoje</time></p>'
            f'<h3><a href="https://jornal.exemplo/{i}" target="_blank">Título &amp; número {i}</a></h3><div class="corpo"><p>Resumo da notícia {i}, com &quot;aspas&quot;.</p><p>Segundo parágrafo.</p></div>'
            f'<a class="ler" href="https://jornal.exemplo/{i}">Ler no {veiculo}<span aria-hidden="true"> ↗</span></a></div></article>')


def lista(ident, itens):
    return f'<section class="painel {ident}" id="{ident}"><h3 class="p-tit">x</h3><ul>{itens}</ul></section>'


def pagina(n=12, dito=None, data="Quinta-feira, 31 de dezembro de 2026"):
    linha = lambda i: f'<li><p class="meta"><span class="veiculo">Jornal B</span> · <time datetime="2026-12-30T21:12-03:00">ontem</time></p><p class="assina">Fulana de Tal</p><h4><a href="https://jornal.exemplo/c{i}">Coluna {i}</a></h4><p class="linha">Uma linha.</p></li>'
    return f"""<html><head><style>.x{{color:red}}</style></head><body><div class="folha"><header class="cabeca"><h1>Briefing</h1><div class="data"><b>{data}</b><span>Edição da manhã · Atualizado às 06h48 de Brasília</span><span>{dito or n} notícias de 2 veículos</span></div></header>
<div class="caixa tempo"><div class="graus">30° <small>/ 20°</small></div><p class="resumo">Chuva: 61%. Dia nublado.</p><ul><li><span>sex</span><b>31°</b><i>21°</i><small>22% chuva</small></li></ul></div>
<div class="caixa mercado"><div class="cot"><span class="rot">Dólar</span><b>R$ 5,71</b><span class="var cai">▼ 0,00%</span></div><div class="cot"><span class="rot">Ibovespa</span><b>167.972 pts</b><span class="var sobe">▲ 1,15%</span></div></div>
{art("abre", 1)}<div class="segundos">{art("segundo", 2, "Jornal B")}</div>
<section class="secao" id="politica"><header class="sec-cab"><h2>Política brasileira</h2></header>{"".join(art("item", i) for i in range(3, n - 2))}</section>
{lista("colunas", linha(1) + linha(2))}{lista("agenda", '<li><span class="quando">5 jan</span><span>Posse em Brasília.</span></li>')}
{lista("posts", '<li class="post"><div class="quem"><span class="avatar" aria-hidden="true">F</span><span class="nome"><b>Fulano</b><small>@fulano · <time datetime="2026-12-29T20:56-03:00">29 dez</time></small></span></div><blockquote>O que ele escreveu.</blockquote><p class="ctx">O contexto.</p><a class="ler" href="https://x.com/fulano/status/1">Ver no X</a></li>')}
<section class="secao" id="mundo"><header class="sec-cab"><h2>Geopolítica</h2></header>{"".join(art("cartao", i) for i in range(n - 2, n + 1))}</section>
<section class="secao agencias" id="agencias"><h2>Agências</h2><div class="ag-col"><h3 class="ag-tit">Governo federal</h3><ul class="ag-lista"><li><p class="meta"><span class="veiculo">Agência Brasil</span><time datetime="2026-12-30T21:45-03:00">ontem</time></p><a href="https://agenciabrasil.ebc.com.br/x">Manchete oficial</a></li></ul></div></section>
<footer>fim</footer></div></body></html>"""


# ---------- 1. a página vira dados ----------
d = extrair(pagina())
confere((d["dia"], d["hora"], d["n"], d["veiculos"]) == (HOJE, "06:48", 12, 2), "a data, a hora e a conta vêm do alto da página", (d["dia"], d["hora"], d["n"], d["veiculos"]))
confere(d["abre"] == {"t": "Título & número 1", "u": "https://jornal.exemplo/1", "v": "Jornal A", "h": "2026-12-31T05:10", "x": ['Resumo da notícia 1, com "aspas".', "Segundo parágrafo."]}, "a notícia sai com o título, o link, o veículo, a hora e o texto iguais", d["abre"])
confere([(s["id"], s["t"], len(s["n"])) for s in d["secoes"]] == [("politica", "Política brasileira", 7), ("mundo", "Geopolítica", 3)], "as seções vêm na ordem, e as agências ficam à parte", [(s["id"], len(s["n"])) for s in d["secoes"]])
confere(d["tempo"]["max"] == 30 and d["tempo"]["min"] == 20 and d["mercado"] == [["Dólar", "R$ 5,71", "0,00%", ""], ["Ibovespa", "167.972 pts", "1,15%", "sobe"]], "tempo e cotações, sem seta em quem ficou igual", (d["tempo"], d["mercado"]))
confere(d["colunas"][0]["a"] == "Fulana de Tal" and d["agenda"] == [["5 jan", "Posse em Brasília."]] and d["posts"][0]["c"] == "@fulano" and d["posts"][0]["ctx"] == "O contexto." and d["agencias"][0]["n"][0]["t"] == "Manchete oficial", "colunas, agenda, posts e agências", (d["colunas"], d["agenda"], d["posts"], d["agencias"]))
r, erros, avisos = conferir(d, HOJE)
confere(not erros and r["n"] == 12 and r["veiculos"] == 2, "a edição certa passa", (erros, avisos))
confere("base64" not in json.dumps(r) and "figure" not in json.dumps(r), "nenhuma foto dos jornais vai ao site")
r1, e1, _ = conferir(extrair(pagina(data="Sexta-feira, 1º de janeiro de 2027")), "2027-01-01")
confere(not e1 and r1["dia"] == "2027-01-01", "o primeiro dia do mês, escrito 1º", e1)

# ---------- 2. o que reprova e o que só sai ----------
def com(**k):
    x = copy.deepcopy(d)
    x.update(k)
    return x


for nome, x, dia in [("de ontem", d, "2027-01-01"), ("sem data", com(dia=""), HOJE), ("sem hora", com(hora="99:99"), HOJE), ("sem destaque", com(abre=None), HOJE), ("com uma seção só", com(secoes=d["secoes"][:1]), HOJE),
                     ("com menos notícias do que diz ter", extrair(pagina(12, 40)), HOJE), ("com a página quase vazia", extrair(pagina(8)), HOJE), ("que é outra página", extrair("<html><body><p>Manutenção</p></body></html>"), HOJE),
                     ("sem os resumos", extrair(re.sub(r'<div class="corpo">.*?</div>', "", pagina())), HOJE)]:
    confere(conferir(x, dia)[1], f"reprova a edição {nome}", "passou")
for nome, x in [("nada", None), ("lista", []), ("vazia", {}), ("campos trocados", {"dia": HOJE, "secoes": [{"id": 3}], "mercado": [["a"]], "agenda": ["x"], "tempo": {"max": "a"}})]:
    try:
        confere(conferir(x, HOJE)[1], f"o que chega torto ({nome}) reprova sem quebrar", "passou")
    except Exception as e:
        confere(False, f"o que chega torto ({nome}) reprova sem quebrar", repr(e))

# ---------- 3. endereço e texto ----------
x = copy.deepcopy(d)
for i, u in enumerate(["javascript:alert(1)", "http://jornal.exemplo/3", '//fora.exemplo/x', 'https://a.exemplo/"onclick="x', "https://a.exemplo/ x"]):
    x["colunas"].append({"t": f"ruim {i}", "u": u, "v": "V", "x": ["l"]})
x["colunas"][0]["t"] = "Título\u202e com\u200b invisível\n e linha"
r2, e2, a2 = conferir(x, HOJE)
confere(not e2 and len(r2["colunas"]) == 2 and sum("colunas" in a for a in a2) == 5, "endereço que não é https sai, com aviso, e o resto fica", (e2, len(r2["colunas"]), a2))
confere(r2["colunas"][0]["t"] == "Título com invisível e linha", "o texto perde os caracteres invisíveis", repr(r2["colunas"][0]["t"]))

# ---------- 4. ida e volta ----------
envio = comprimir(r)
confere(receber.abrir(envio) == r and len(envio) < TETO, "o que se envia volta igual")
for nome, v in [("cortado", envio[: len(envio) // 2]), ("que não é base64", "não é"), ("vazio", "")]:
    try:
        receber.abrir(v)
        confere(False, f"envio {nome} é recusado", "passou")
    except Exception as e:
        confere(isinstance(e, (ValueError, receber.zlib.error)), f"envio {nome} é recusado", repr(e))
try:
    receber.abrir(comprimir({"x": "a" * (receber.TETO + 10)}))
    confere(False, "envio que incha ao abrir é recusado", "passou")
except ValueError:
    confere(True, "envio que incha ao abrir é recusado")
antes, agora = os.getcwd(), dt.datetime.now(FUSO).date()
with tempfile.TemporaryDirectory() as t:
    os.chdir(t)
    try:
        os.makedirs(receber.PASTA)
        for k in range(1, 20):
            with open(f"{receber.PASTA}/{agora - dt.timedelta(days=k)}.json", "w", encoding="utf-8") as f:
                json.dump({**r, "dia": str(agora - dt.timedelta(days=k))}, f)
        os.environ["EDICAO"] = comprimir({**r, "dia": agora.isoformat()})
        cod = receber.main()
        l = sorted(x for x in os.listdir(receber.PASTA) if x != "briefing.json")
        confere(cod == 0 and len(l) == receber.GUARDA and l[-1] == f"{agora}.json", "a edição nova entra e as mais velhas saem", (cod, l))
        montar_site.gravar_briefing(receber.PASTA, "saida")
        with open("saida/briefing.json", encoding="utf-8") as f:
            b = json.load(f)
        confere(b["dia"] == agora.isoformat() and b["t"] == r["abre"]["t"] and len(b["dias"]) == receber.GUARDA and all(os.path.isfile(f"saida/briefing/{x}.json") for x in b["dias"]), "o site recebe as edições e o título da mais nova para a capa", b)
        montar_site.gravar_briefing("nada", "vazia")
        with open("vazia/briefing.json", encoding="utf-8") as f:
            confere(json.load(f) == {"dias": []}, "sem edição guardada, o site monta do mesmo jeito")
        os.environ["EDICAO"] = comprimir({**r, "dia": "2020-01-01"})
        confere(receber.main() == 1 and len(os.listdir(receber.PASTA)) == receber.GUARDA + 1, "a edição reprovada não toca no que está guardado")
    finally:
        os.chdir(antes)

# ---------- 5. as três rotinas ----------
w = {x: open(os.path.join(RAIZ, ".github", "workflows", x + ".yml"), encoding="utf-8").read() for x in ("rotina", "nota", "briefing")}
caminhos = {x: {tuple(y.split()) for y in re.findall(r"path: \|\n((?: +dados/\S+\n)+) +key: painel-dados-", t)} for x, t in w.items()}
confere(len(caminhos["rotina"]) == 1 and caminhos["rotina"] == caminhos["nota"] == caminhos["briefing"], "as três procuram o dado guardado com a mesma lista de caminhos", caminhos)
confere(all("group: rotina-producao\n  cancel-in-progress: false" in t for t in w.values()), "as três dividem a fila da publicação")
confere(all(0 < t.find(f"restore-keys: {k}-") < t.find("bash scripts/publicar.sh") for t in w.values() for k in ("nota", "briefing")), "cada uma traz a nota e o briefing antes de publicar")
confere(w["briefing"].count("${{ inputs.edicao }}") == 1 and "EDICAO: ${{ inputs.edicao }}" in w["briefing"], "a edição entra como variável, e não no meio do comando")
confere(0 < w["briefing"].find("ferramentas.briefing.receber") < w["briefing"].find("key: briefing-${{ github.run_id }}\n      - name: Monta") < w["briefing"].find("name: briefing-publicado"), "confere, guarda, publica e só então diz que publicou")
from ferramentas.nota.publicar import FILA  # noqa: E402
confere(set(FILA) == {x + ".yml" for x in w}, "quem envia espera as três", FILA)

# ---------- 6. a capa ----------
G = {"ano": "2026", "assume": "2027-01-05", "fontes": {"orc": {"fontes": ["Siop"]}}, "pastas": [
    {"slug": "a", "curto": "A", "livre": {"2026": [100, 90, 50, "x", 60]}, "anuncio": {"nome": "N"}}, {"slug": "b", "curto": "B", "livre": {"2026": [300, 200, 100, "x", 60]}, "anuncio": {"nome": "M", "fica": True}}, {"slug": "c", "curto": "C", "livre": {"2025": [9, 9, 9, "x", 9]}}]}
g = capa._governo(G)
confere(g["livre"] == [400, 290, 150] and [x[0] for x in g["maiores"]] == ["b", "a"] and (g["pastas"], g["trocas"]) == (3, 1), "a soma do dinheiro livre, os maiores e as trocas", g)
s = capa._supremo({"fonte": {}, "itens": [{"d": "2026-05-01", "r": "manteve", "a": [["x", "u"], ["y", "u"]]}, {"d": "2026-03-01", "r": "outro", "a": [["z", "u"]] * 3}, {"d": "2025-03-01", "r": "derrubou", "a": [["w", "u"]]}]})
confere((s["ano"], s["acoes"], s["por"]) == ("2026", 5, [("manteve", 2), ("outro", 3)]), "as ações do ano mais novo, por resultado, com os outros no fim", s)
if "--recortes" in sys.argv:
    p = sys.argv[sys.argv.index("--recortes") + 1]
    le = lambda n: json.load(open(os.path.join(p, n), encoding="utf-8"))
    c, gov, sup = le("capa.json"), le("governo.json"), le("supremo.json")
    if gov.get("pastas"):
        confere(c.get("governo", {}).get("livre", [0])[0] == sum((x.get("livre") or {}).get(gov["ano"], [0])[0] for x in gov["pastas"]) > 0, "o dinheiro livre da capa é o da página Governo", c.get("governo"))
    if sup.get("itens"):
        ano = c["supremo"]["ano"]
        confere(c["supremo"]["acoes"] == sum(len(j["a"]) for j in sup["itens"] if j["d"].startswith(ano)) == sum(x[1] for x in c["supremo"]["por"]) > 0, "as ações do Supremo na capa são as da página", c["supremo"])

print("FALHOU" if ruim else "tudo certo")
sys.exit(1 if ruim else 0)
