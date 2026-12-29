"""O que o Congresso cobra dos ministros, com quem eles se reúnem e para onde viajam (pedido do André de 29/12/2026).

Grava em <saida>/governo/:
  informacoes.json    os requerimentos de informação à espera de resposta, com os parecidos numa linha só, e a conta de cada ano e de cada pasta
  agenda/<ano>.json   as reuniões e audiências do ano com deputado ou senador
  viagens/<ano>.json  as viagens a serviço do ano, sem a ida do ministro para casa

A lista do ano serve à página da área e à ficha de cada ministério, que mostra só a parte dela. A ligação de cada nome à ficha do parlamentar e a
regra da ida para casa estão em tratamento/agenda.py. Nada aqui cruza reunião com voto nem com emenda.
"""
import json
import os
import re
from collections import Counter, defaultdict

import duckdb

from tratamento.agenda import gabinetes, reunioes, viagens
from tratamento.modelo import chave_busca, partido
from tratamento.nomes import simples
from tratamento.pedidos import RESPONDIDO, assunto_informacao, autoria_senado, juntar_parecidos, molde

LEGISLATURA = 56                                    # a de janeiro de 2023, o primeiro mês com agenda de ministro na coleta
A_CAMINHO = "Aguardando Envio ao Executivo"         # aprovado na Câmara, mas ainda não mandado ao ministério
SENADO_ESPERA = "AGUARDANDO INFORMAÇÕES"


def _ler(caminho, padrao=None):
    if not os.path.exists(caminho):
        return padrao
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------------------------------- requerimentos de informação
def destino(pastas, oficio, ementa, data):
    """As pastas a que um requerimento se dirige: a do ofício que o levou, que às vezes corrige a ementa, ou a que a ementa cita."""
    pelo_oficio = pastas.chamados("Requer informações ao " + (oficio or "").split(",", 1)[-1], data) if oficio else []
    return pelo_oficio or pastas.chamados(ementa, data) or [s for s in [pastas.citada(ementa)] if s]


def informacoes(base, pastas, parl, hoje):
    """(grupos, {ano: [...]}, {pasta: {ano: [...]}}). Nas contas: apresentados, assuntos diferentes, respondidos, à espera, com prazo vencido e a caminho
    do ministério. Cada grupo é um assunto do mesmo autor à mesma pasta, com os pedidos do prazo mais antigo ao mais novo."""
    arq = os.path.join(base, "camara", "informacoes.parquet")
    if not os.path.exists(arq):
        return [], {}, {}
    con, hoje = duckdb.connect(), hoje.isoformat()
    abertas = _ler(os.path.join(base, "camara", "informacoes_abertas.json"), {})
    autores = defaultdict(list)
    for i, dep, nome, part, uf in con.execute(f"""select cast(idProposicao as varchar), idDeputadoAutor, nomeAutor, siglaPartidoAutor, siglaUFAutor
                                                  from read_parquet('{os.path.join(base, "camara", "informacoes_autores.parquet")}') order by idProposicao, try_cast(ordemAssinatura as int)""").fetchall():
        pid = f"camara-{dep}"                                          # quem já deixou o Congresso não tem ficha, e comissão não tem partido
        autores[i].append((pid if pid in parl else None, nome, partido(part) if part else None, uf))
    anos, por, temas, espera = defaultdict(lambda: [0] * 6), defaultdict(lambda: defaultdict(lambda: [0] * 6)), defaultdict(set), []
    for i, numero, ano, ementa, data, sit, tram in con.execute(f"""select cast(id as varchar), numero, cast(ano as varchar), ementa, dataApresentacao, trim(ultimoStatus_descricaoSituacao),
                                                                          ultimoStatus_descricaoTramitacao from read_parquet('{arq}')""").fetchall():
        x, data, ementa = abertas.get(i), (data or "")[:10], re.sub(r"\s+", " ", ementa or "").strip()
        aut = autores.get(i) or [(None, None, None, None)]
        ps, s = destino(pastas, x and x["oficio"], ementa, data), assunto_informacao(ementa)
        aberto = bool(x) and not x["resposta"]
        venceu = aberto and x["prazo"] < hoje
        respondido = sit == RESPONDIDO or bool(x and x["resposta"]) or "resposta" in (tram or "").lower()
        tema = (aut[0][1], molde(s or ementa))
        for chave, alvo in [(ano, anos[ano]), *(((p, ano), por[p][ano]) for p in ps)]:
            temas[chave].add(tema)
            for k, v in enumerate((1, 0, respondido, aberto, venceu, sit == A_CAMINHO)):
                alvo[k] += bool(v)
        if aberto:
            espera.append({"casa": "c", "id": f"RIC {numero}/{ano}", "data": data, "p": ps, "s": s or None, "e": ementa, "autor": aut[0], "mais": len(aut) - 1, "sit": "vencido" if venceu else "prazo",
                           "prazo": x["prazo"], "chegou": x["remessa"], "cod": int(i)})
    for chave, ts in temas.items():
        (anos[chave] if isinstance(chave, str) else por[chave[0]][chave[1]])[1] = len(ts)
    espera += _do_senado(base, pastas, parl, hoje)
    espera.sort(key=lambda x: (x["prazo"] or x["chegou"] or "9", x["data"], x["id"]))
    grupos = juntar_parecidos(espera, lambda x: (x["autor"][1], tuple(x["p"])), lambda x: x["s"] or x["e"])
    return [{"p": g[0]["p"], **({"s": g[0]["s"]} if g[0]["s"] else {"e": g[0]["e"]}), "q": [_pedido(x) + ([x["s"] or x["e"]] if k else []) for k, x in enumerate(g)]} for g in grupos], dict(sorted(anos.items())), por


def _do_senado(base, pastas, parl, hoje):
    """Os do Senado à espera de resposta, com o prazo que ele escreve no andamento. O dia em que o pedido saiu é o da última situação."""
    fichas, out = {(p["casa"], chave_busca(p["nome"])): i for i, p in parl.items()}, []
    for x in _ler(os.path.join(base, "senado", "informacoes.json"), []):
        if x.get("situacaoAtual") != SENADO_ESPERA or x.get("tramitando") != "Sim":
            continue
        ementa = re.sub(r"\s+", " ", x["ementa"] or "").strip()
        autor, mais = autoria_senado(x.get("autoria"), fichas)
        out.append({"casa": "s", "id": x["identificacao"], "data": (x["dataApresentacao"] or "")[:10], "p": destino(pastas, None, ementa, x["dataApresentacao"]), "s": assunto_informacao(ementa) or None, "e": ementa,
                    "autor": autor, "mais": mais, "sit": "senado" if not x.get("prazo") else "vencido" if x["prazo"] < hoje else "prazo", "prazo": x.get("prazo"), "chegou": (x["dataSituacaoAtual"] or "")[:10], "cod": x["codigoMateria"]})
    return out


def _pedido(x):
    """Na ordem da linha dos pedidos de convocação (recortes/governo.py), que a página lê com as mesmas peças: Casa, número, data, onde (aqui, nada), autor,
    partido, UF, ficha do autor, quantos assinam junto, situação, prazo, dia em que o ministério recebeu e código na Casa. Do segundo em diante, vai
    também o assunto, que é parecido com o do primeiro e não igual."""
    pid, nome, part, uf = x["autor"]
    return [x["casa"], x["id"], x["data"], None, nome, part, uf, pid, x["mais"], x["sit"], x["prazo"], x["chegou"], x["cod"]]


# ---------------------------------------------------------------------------------------------------- agenda e viagens
def congressistas(base, parl):
    """(fichas, mandatos). As fichas do site e, de quem já deixou o Congresso, só o nome. `mandatos` diz de quando a quando cada um esteve no exercício do
    mandato, em qualquer legislatura: {chave: [(de, até)]}. A ficha do site só guarda o exercício da legislatura atual; com ele, as reuniões dos anos
    passados sumiriam a cada fevereiro de troca."""
    out, mandatos = dict(parl), defaultdict(list)
    antigos = {i: x["eventos"] for i, x in _ler(os.path.join(base, "camara", "historico_antigos.json"), {}).items()}
    for i, eventos in {**antigos, **_ler(os.path.join(base, "camara", "historico.json"), {})}.items():
        dentro = None
        for e in sorted((e for e in eventos if e.get("situacao") and e.get("dataHora")), key=lambda e: e["dataHora"]):
            if e["situacao"] == "Exercício":
                dentro = dentro or e["dataHora"][:10]
            elif dentro:
                mandatos[f"camara-{i}"].append((dentro, e["dataHora"][:10]))
                dentro = None
        if dentro:
            mandatos[f"camara-{i}"].append((dentro, "9999"))
    arq = os.path.join(base, "camara", "cadastro.parquet")
    if os.path.exists(arq):
        for uri, nome, civil, de, ate in duckdb.connect().execute(f"""select uri, nome, nomeCivil, cast(idLegislaturaInicial as int), cast(idLegislaturaFinal as int)
                                                                      from read_parquet('{arq}') where try_cast(idLegislaturaFinal as int) >= {LEGISLATURA}""").fetchall():
            i = "camara-" + uri.rsplit("/", 1)[-1]
            out.setdefault(i, {"nome": nome, "nome_civil": civil, "casa": "camara", "uf": None, "partido": None})
            if i not in mandatos:          # sem o histórico, valem as legislaturas do cadastro: a 57ª foi de 1º de fevereiro de 2023 a 31 de janeiro de 2027
                mandatos[i].append((f"{4 * de + 1795}-02-01", f"{4 * ate + 1799}-01-31"))
    lista = lambda x: x if isinstance(x, list) else [x] if x else []
    for s in _ler(os.path.join(base, "senado", "senadores_legislaturas.json"), []):
        x, ms = s["IdentificacaoParlamentar"], lista((s.get("Mandatos") or {}).get("Mandato"))
        ps = [(e["DataInicio"], e.get("DataFim") or "9999") for m in ms for e in lista((m.get("Exercicios") or {}).get("Exercicio")) if e.get("DataInicio")]
        if ps and max(ate for _, ate in ps) >= f"{4 * LEGISLATURA + 1795}-02-01":
            i = f"senado-{x['CodigoParlamentar']}"
            out.setdefault(i, {"nome": x["NomeParlamentar"], "nome_civil": x.get("NomeCompletoParlamentar"), "casa": "senado", "uf": ms[0].get("UfParlamentar"), "partido": partido(x.get("SiglaPartidoParlamentar"))})
            mandatos[i] = sorted(ps)
    return out, dict(mandatos)


class _Indice(dict):
    """O número de cada item na ordem em que aparece: a lista do ano cita a pessoa pelo número."""

    def de(self, k):
        return self.setdefault(k, len(self))


def agenda(r, gravar, pastas, gab):
    """Grava as reuniões de cada ano e devolve ({ano: conta}, {pasta: {ano: [com parlamentar, parlamentares, reuniões ao todo]}}, período)."""
    m = r.m
    todos, mandatos = congressistas(m.base, m.parl)
    lista, conta = reunioes(m.base, pastas, gab, todos, mandatos)
    if not lista:
        return {}, {}, None
    # quem trocou de Casa tem dois registros, e a pessoa é uma só: vale a ficha de hoje
    atual = lambda i: i if i in m.parl else pastas._civis.get(simples(todos[i].get("nome_civil") or ""), i)
    por_ano, por_pasta = defaultdict(list), defaultdict(lambda: defaultdict(lambda: [0, set(), 0]))
    for x in lista:
        x["quem"] = list(dict.fromkeys(atual(i) for i in x["quem"]))
        por_ano[x["dia"][:4]].append(x)
        y = por_pasta[x["p"]][x["dia"][:4]]
        y[0] += 1
        y[1].update(x["quem"])
    for (p, ano), n in conta["por_pasta"].items():
        por_pasta[p][ano][2] = n
    anos, f = {}, r._fonte("agendas")
    bancadas = Counter(p["partido"] for p in m.parl.values() if p.get("em_exercicio") and p["partido"])
    for ano, ls in sorted(por_ano.items()):
        quem, ministros = _Indice(), _Indice()
        linhas = [[x["dia"], x["hora"], x["p"], ministros.de((x["ministro"], x["pid"])), x["s"], 1 if x["virtual"] else 0, [quem.de(i) for i in x["quem"]]] for x in ls]
        anos[ano] = [len(ls), len(quem), conta["todos"][ano]]
        gravar(r.saida, f"governo/agenda/{ano}.json", {
            "ano": ano, "conta": anos[ano], "de": max(conta["de"], f"{ano}-01-01"), "ate": min(conta["ate"], f"{ano}-12-31"), "linhas": linhas, "ministros": [list(k) for k in ministros],
            "bancadas": {s: bancadas[s] for s in sorted({todos[i]["partido"] for i in quem} & set(bancadas))}, "casas": Counter(p["casa"][0] for p in m.parl.values() if p.get("em_exercicio")),
            "quem": [[i if i in m.parl else None, todos[i]["nome"], todos[i]["partido"], todos[i]["uf"], todos[i]["casa"][0], 1 if todos[i].get("em_exercicio") else 0] for i in quem], "fonte": f})
    return anos, por_pasta, {"de": conta["de"], "ate": conta["ate"], "nomes": conta["nomes"], "sem_ficha": conta["sem_ficha"]}


def no_mapa(lugares):
    """([estados], [países]) de uma lista de [cidade, UF ou país]."""
    ls = dict.fromkeys(l for _, l in lugares if l)
    return [l for l in ls if re.fullmatch(r"[A-Z]{2}", l)], [l for l in ls if not re.fullmatch(r"[A-Z]{2}", l)]


def viagens_do_ano(r, gravar, pastas, gab):
    """Grava as viagens de cada ano e devolve ({ano: conta}, {pasta: {ano: [viagens, estados, países, custo]}})."""
    lista, conta = viagens(r.m.base, pastas, gab)
    por_ano, por_pasta, f = defaultdict(list), defaultdict(lambda: defaultdict(list)), r._fonte("viagens")
    for x in lista:
        por_ano[x["de"][:4]].append(x)
        por_pasta[x["p"]][x["de"][:4]].append(x)

    def soma(ls):
        ufs, paises = no_mapa([o for x in ls for o in x["onde"]])
        return [len(ls), len(ufs), len(paises), round(sum(x["custo"] for x in ls))]
    anos = {}
    for ano, ls in sorted(por_ano.items()):
        anos[ano] = soma(ls)
        ministros = _Indice()
        gravar(r.saida, f"governo/viagens/{ano}.json", {
            "ano": ano, "conta": anos[ano], "ate": max(x["de"] for x in ls), "fora": conta[ano].get("casa", 0), "sem_passagem": sum(1 for x in ls if not x["passagens"]),
            "linhas": [[x["de"], x["ate"], x["p"], ministros.de((x["ministro"], x["pid"])), x["onde"], x["s"], x["custo"], x["passagens"], x["pcdp"]] for x in ls],
            "ministros": [list(k) for k in ministros], "fonte": f})
    return anos, {p: {a: soma(ls) for a, ls in sorted(d.items())} for p, d in por_pasta.items()}


# ---------------------------------------------------------------------------------------------------- tudo junto
def gerar(r, gravar, pastas):
    """Grava as listas e devolve o que a tabela e a ficha dos ministérios mostram: {"ric", "agenda", "viagens"} por pasta e o resumo de cada um."""
    m = r.m
    gab = gabinetes(m.base, pastas)
    grupos, anos_ric, por_ric = informacoes(m.base, pastas, m.parl, m.hoje)
    anos_ag, por_ag, periodo = agenda(r, gravar, pastas, gab)
    anos_vi, por_vi = viagens_do_ano(r, gravar, pastas, gab)
    curtos = {p["slug"]: p["curto"] for p in pastas.lista}
    f = r._fonte("camara", "senado")
    if anos_ric:
        gravar(r.saida, "governo/informacoes.json", {"hoje": m.hoje.isoformat(), "grupos": grupos, "anos": anos_ric, "por": {s: dict(sorted(por_ric[s].items())) for s in curtos if s in por_ric}, "pastas": curtos, "fonte": f})
    da_pasta = defaultdict(list)
    for g in grupos:
        for s in g["p"]:
            da_pasta[s].append({k: v for k, v in g.items() if k != "p"})
    todos = lambda gs: [q for g in gs for q in g["q"]]
    aberto = lambda gs: [len(todos(gs)), sum(1 for q in todos(gs) if q[9] == "vencido")]
    ag = lambda s: {a: [x[0], len(x[1]), x[2]] for a, x in sorted(por_ag[s].items())} if s in por_ag else {}
    return {"grupos": da_pasta, "ric": {s: aberto(gs) for s, gs in da_pasta.items()}, "ric_anos": {s: dict(sorted(d.items())) for s, d in por_ric.items()}, "agenda": {s: ag(s) for s in curtos}, "viagens": por_vi,
            "resumo": {"ric": aberto(grupos) if anos_ric else None, "agenda": anos_ag, "viagens": anos_vi, "periodo": periodo}, "sem_pasta": [q[1] for g in grupos if not g["p"] for q in g["q"]]}
