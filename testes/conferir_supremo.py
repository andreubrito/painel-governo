"""Confere as regras de "Leis no Supremo" que não dependem da decisão do dia (tratamento/supremo.py, coleta/manchetes.py e recortes/supremo.py).

Uso: python testes/conferir_supremo.py [--recortes PASTA] [--fonte N]
Sai com código 1 se alguma regra der resposta diferente da esperada.

1. As palavras: o efeito registrado pelo Senado, o artigo escrito como na lei, a norma como se cita e o nome da ação.
2. O julgamento: ações do mesmo dia com o mesmo texto viram uma linha, e o resultado é o do efeito mais forte.
3. Os prazos: a conta do mês em que terminam, o prazo lido no texto do acórdão e o anotado em textos/supremo.
4. A lei citada nas notícias da Advocacia-Geral da União e o projeto de que ela veio.
5. Com --recortes, o que foi publicado: as contas da aba, as fichas dos projetos, os prazos e as cadeiras.
6. Com --fonte N, N decisões do recorte, sorteadas pela data, são lidas de novo no serviço do Senado e comparadas.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from tratamento import supremo as st  # noqa: E402


def ler(*p):
    with open(os.path.join(*p), encoding="utf-8") as f:
        return json.load(f)


def decisao(numero, data, normas, texto="Ação julgada procedente.", tipo="ADI", publicado=None):
    return {"id": numero, "tipo": tipo, "numero": numero, "data": data, "publicado": publicado or data, "texto": texto, "url": f"https://exemplo/{numero}", "registro": "",
            "normas": [{"id": f"n{i}", "nome": n, "efeito": ef, "nota": nota, "itens": itens} for i, (n, ef, itens, nota) in enumerate(normas)]}


def principal(recortes=None, fonte=0):
    erros, feitos = [], 0

    def confere(rotulo, veio, esperado=True):
        nonlocal feitos
        feitos += 1
        if veio != esperado:
            erros.append(f"{rotulo}: veio {veio!r}, esperado {esperado!r}")

    # 1. as palavras
    for texto, codigo in (("Declaração de Inconstitucionalidade", "derrubou"), ("Declaração de Inconstitucionalidade de Parte do Texto", "parte"), ("Dispositivo Declarado Constitucional", "manteve"),
                          ("Dispositivo com Parte de Texto Declarado Constitucional", "manteve"), ("Declaração de Interpretação conforme a Constituição", "leitura"), ("Declaração de Inconstitucionalidade Parcial sem Redução do Texto", "alcance"),
                          ("Dispositivo Declarado Inconstitucional por Omissão", "omissao"), ("Dispositivo Declarado Inconstitucional sem Pronúncia de Nulidade", "sem_nulidade"), ("Declarado Não Recepcionado pela Constituição", "nao_recebeu"),
                          ("Dispositivo Recepcionado pela Constituição", "manteve"), ("Suspensão Temporária", "suspendeu"), ("Revigoração", "voltou"), ("Com Novo Tratamento da Matéria", "outro")):
        confere(texto, (st.efeito(texto), st.conhecido(texto)), (codigo, True))
    confere("efeito que a base passar a usar", (st.efeito("Expressão nova"), st.conhecido("Expressão nova")), ("outro", False))
    for d, a in (("Art. 149, Inciso 2, Alínea b", "art. 149, II, b"), ("Art. 7, § 1, Inciso 10", "art. 7º, § 1º, X"), ("Art. 1040, Parágrafo Único", "art. 1.040, parágrafo único"), ("Art. 2-A, caput", "art. 2º-A, caput"), ("Art. 9, caput, Inciso 4", "art. 9º, IV")):
        confere(d, st.artigo(d), a)
    confere("sem artigo no registro", st.artigos([""]), "toda a norma")
    confere("mais de três trechos", st.artigos(["Art. 3, Inciso 1", "Art. 3, Inciso 2", "Art. 4", "Art. 7, § 1"]), "arts. 3º, 4º e 7º, em 4 trechos")
    confere("norma como se cita", st.norma("Lei Complementar nº 214 de 16/01/2025"), ("Lei Complementar 214/2025", "2025-01-16"))
    confere("nome da ação", (st.acao("ADI", "7779"), st.acao("ADPF", "881")), ("ADI 7.779", "ADPF 881"))

    # 2. o julgamento
    lei, ct = "Lei nº 99.001 de 10/01/2024", "Constituição da República Federativa do Brasil"
    juntas = [decisao("9001", "2026-05-06", [(lei, "", [["Art. 1", "Declaração de Inconstitucionalidade"], ["Art. 2", "Dispositivo Declarado Constitucional"]], "Nota curta")]),
              decisao("9002", "2026-05-06", [(lei, "", [["Art. 1", "Declaração de Inconstitucionalidade"]], None), (ct, "", [["Art. 5", "Declaração de Interpretação conforme a Constituição"]], None)], publicado="2026-05-20")]
    j = st.julgamentos(juntas + [decisao("9003", "2026-05-06", [(lei, "", [["Art. 3", "Dispositivo Declarado Constitucional"]], None)], texto="Outro acórdão.")])
    confere("mesmo dia e mesmo texto viram um julgamento", [len(x["acoes"]) for x in j], [2, 1])
    confere("o resultado é o do efeito mais forte", [x["r"] for x in j], ["derrubou", "manteve"])
    confere("o Diário Oficial é o da última ação publicada", j[0]["pub"], "2026-05-20")
    confere("a Constituição, citada como parâmetro, não é a norma julgada", [n["n"] for n in j[0]["normas"]], ["Lei 99.001/2024"])
    confere("o efeito e os artigos", j[0]["normas"][0]["ef"], [["derrubou", "art. 1º"], ["manteve", "art. 2º"]])

    errada = st.julgamentos([decisao("5431", "2025-11-29", [("Decreto-Lei nº 37 de 18/11/1966", "Declaração de Constitucionalidade", [["Art. 32", "Dispositivo Declarado Constitucional"]], "")], publicado="2025-03-18"),
                             decisao("99003", "2025-06-01", [("Lei nº 99.001 de 01/01/2024", "Declaração de Constitucionalidade", [["Art. 1", "Dispositivo Declarado Constitucional"]], "")], publicado="2025-06-10")])
    confere("data de julgamento que a base errou: vale a do Diário Oficial, e a ordem muda", [(x["d"], x["dx"]) for x in errada], [("2025-06-01", False), ("2025-03-18", True)])
    # 3. os prazos
    confere("18 meses", st.fim_do_prazo("2024-06-06", meses=18), "2025-12")
    confere("24 meses, na virada do ano", st.fim_do_prazo("2025-02-14", meses=24), "2027-02")
    confere("180 dias", st.fim_do_prazo("2025-05-23", dias=180), "2025-11")
    confere("dia marcado", st.fim_do_prazo("2023-08-25", ate="2025-06-30"), "2025-06-30")
    confere("24 meses a contar do dia que a fonte diz", st.fim_do_prazo("2023-06-30", meses=24, desde="2023-07-12"), "2025-07-12")
    confere("prazo por extenso, na nota do Senado", st.prazo_no_texto("sem termo", None, "fixou o prazo de vinte e quatro meses, a contar de 12/7/2023, para que a omissão"), {"meses": 24})
    confere("só o prazo dado a quem faz a lei", [st.prazo_no_texto(t, ao_congresso=True) for t in ("mantendo sua vigência pelo prazo de 18 (dezoito) meses, lapso temporal razoável dentro do qual o legislador poderá reapreciar o tema", "no prazo de 30 dias, a contar da ata. O legislador")], [{"meses": 18}, {}])
    confere("prazo no texto", [st.prazo_no_texto(t) for t in ("fixação do prazo de 18 (dezoito) meses para que", "no prazo de 180 dias", "prazo de 2 anos", "sem termo")], [{"meses": 18}, {"dias": 180}, {"meses": 24}, {}])
    c = ler(RAIZ, "textos", "supremo", "prazos.json")
    confere("todo prazo anotado diz o termo", [x["acao"] for x in c["prazos"] if sum(k in x for k in ("meses", "dias", "ate")) != 1], [])
    confere("o termo que não está no acórdão, o dia marcado e a lei têm fonte", [x["acao"] for x in c["prazos"] if x.get("lei") and not x.get("fonte")], [])

    # 4. as notícias da Advocacia-Geral da União
    from coleta.manchetes import leis
    from tratamento.manchetes import AGENCIAS, Manchetes
    achadas = [n for n in leis("A Lei nº 14.751/2023 e a Lei Complementar 214, de 2025, seguem em vigor.")]
    confere("leis citadas no texto", achadas, ["Lei 14.751/2023", "Lei Complementar 214/2025"])
    base = {"v": "agu", "q": "2026-12-10T10:00", "l": AGENCIAS["agu"] + "x", "r": "", "p": [], "c": [], "x": [], "g": [], "o": [], "e": [], "via": "AGU", "lei": [["Lei 14.751/2023", 0]]}
    motor = lambda x: Manchetes([x], {}, lambda n: None, {}, [], {}, {"Lei 14.751/2023": "PL-3045-2022"}).ligar()["prop"]
    confere("a notícia sobre a lei chega à ficha do projeto", list(motor(base | {"t": "STF mantém lei", "stf": True})), ["PL-3045-2022"])
    confere("a que não é do Supremo fica de fora", motor(base | {"t": "AGU cobra dívida", "stf": False}), {})

    # 5. o que foi publicado
    if recortes:
        s, sem = ler(recortes, "supremo.json"), bool(os.environ.get("PAINEL_SEM_SUPREMO"))
        if not s["itens"]:
            confere("há decisões no recorte (sem a fonte, defina PAINEL_SEM_SUPREMO=1)", sem)
        else:
            itens = s["itens"]
            confere("as ações das linhas somam as da fonte", sum(len(x["a"]) for x in itens), s["acoes"])
            confere("da mais nova para a mais antiga", [x["d"] for x in itens], sorted((x["d"] for x in itens), reverse=True))
            confere("linha sem norma, sem ação ou sem resultado", [x["a"] for x in itens if not x["n"] or not x["a"] or x["r"] not in s["resultados"]], [])
            confere("efeito sem nome", sorted({e for x in itens for n in x["n"] for e, _ in n["e"]} - set(s["efeitos"])), [])
            confere("data errada na base sem o aviso", [x["a"][0][0] for x in itens if x.get("dx") and x["d"] != x["p"]], [])
            confere("publicada antes de julgada", [x["a"][0][0] for x in itens if x.get("p") and x["p"] < x["d"]], [])
            confere("endereço do texto fora do Senado e do Diário Oficial", sorted({u for x in itens for _, u in x["a"] if not re.match(r"https?://(?:normas\.leg\.br|legis\.senado\.leg\.br|www\.in\.gov\.br|pesquisa\.in\.gov\.br|www25?\.senado\.leg\.br)/", u or "")})[:3], [])
            confere("notícia de outro órgão ou de outro lugar", [x for x in s["noticias"] if x[2] != "agu" or x[3].startswith(("http", "/"))], [])
            # as fichas dos projetos: toda lei com projeto na aba tem a etapa na ficha, e vice-versa
            com = {n["k"] for x in itens for n in x["n"] if n.get("k")}
            fatias = {}
            for k in com:
                q = os.path.join(recortes, "prop")
                n = next((f for f in (f"{int(k.split('-')[1]) % 512}.json", f"{k}.json") if os.path.exists(os.path.join(q, f))), None)
                fatias[k] = (ler(q, n).get(k) or {}).get("supremo") if n else None
            confere("projeto da aba sem a etapa na ficha", sorted(k for k, v in fatias.items() if not v), [])
            confere("etapa na ficha sem decisão", sorted(k for k, v in fatias.items() if v and not all(x["d"] and x["a"] and x["e"] for x in v["l"])), [])
            print(f"  {len(itens)} julgamentos, {s['acoes']} ações, {len(com)} projetos com a etapa na ficha, {len(s['noticias'])} notícias")
        p = ler(recortes, "prazos.json").get("supremo") or []
        if s["itens"]:
            confere("todos os prazos anotados estão na aba", sorted(x["a"] for x in p), sorted(x["acao"] for x in c["prazos"]))
            hoje = dt.date.today().isoformat()
            confere("situação de cada prazo", [x["a"] for x in p if x["st"] != ("lei" if x.get("lei") else "corre" if x["fim"] >= hoje[:len(x["fim"])] else "passou")], [])
            print("  prazos: " + "; ".join(f"{x['a']} {x['st']} ({x['fim']})" for x in p))
        g = os.path.join(recortes, "governo", "indicacoes.json")
        if os.path.exists(g):
            cad = ler(g).get("supremo") or {}
            confere("cadeiras ocupadas e vagas somam onze", cad.get("ocupadas", 0) + len(cad.get("vagas") or []), cad.get("total"))
            confere("indicado ao Supremo sem a vaga anotada (textos/supremo/cadeiras.json)", [x["n"] for x in cad.get("nomes") or [] if not x.get("de")], [])

    # 6. contra a fonte
    if recortes and fonte:
        from coleta.supremo import _documento, acordao
        base = ler(os.path.dirname(os.path.abspath(recortes)), "base", "supremo", "decisoes.json")
        passo = max(1, len(base) // fonte)
        for d in base[::passo][:fonte]:
            f = acordao(_documento(d["id"]))
            confere(f"{st.acao(d['tipo'], d['numero'])} igual ao serviço do Senado", {k: f[k] for k in ("data", "publicado", "normas")}, {k: d[k] for k in ("data", "publicado", "normas")})

    print(f"supremo: {feitos - len(erros)} de {feitos} regras conferidas")
    for e in erros:
        print("  ERRO", e)
    return 1 if erros else 0


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--recortes")
    a.add_argument("--fonte", type=int, default=0)
    x = a.parse_args()
    sys.exit(principal(x.recortes, x.fonte))
