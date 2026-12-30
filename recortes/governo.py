"""Área Governo: os ministérios e os órgãos com status de ministério (pedido do André de 29/12/2026).

Grava em <saida>/:
  governo.json               uma linha por pasta: quem está à frente, orçamento, emendas e pedidos de convocação de cada ano
  governo/convocacoes.json   os pedidos de convocação de ministro das duas Casas, um assunto por linha
  governo/indicacoes.json    as indicações que o presidente mandou ao Senado, com o que o Senado decidiu
  governo/<endereço>.json    a ficha de cada pasta

As pastas e quem está à frente saem dos cadastros do governo (tratamento/pastas.py): troca de ministro, pasta criada ou extinta entram pela
rotina. O orçamento é o da lei, na divisão da lei: cada pasta responde pelo órgão dela, e o que ela administra em outros órgãos (fundos,
repasses a estados e municípios) aparece à parte, com o nome (textos/governo/fundos.json).

Emenda: o valor é o do arquivo do Portal da Transparência, o mesmo da página Emendas, para o número de uma tela bater com o da outra. A pasta
de cada emenda vem da ação do orçamento; quando a mesma ação está em mais de uma pasta, ou quando a emenda se divide em várias ações, vem do
órgão que assinou a nota de empenho. As transferências especiais vão direto ao caixa de estados e municípios e não são de pasta nenhuma.

Os requerimentos de informação, as reuniões com parlamentares e as viagens dos ministros estão em recortes/ministros.py. Nada cruza emenda com voto.
"""
import json
import os
import re
from collections import Counter, defaultdict

import duckdb

from recortes import ministros, publicacoes, supremo
from recortes.emendas import DESDE, ano_da_vez
from recortes.gerar import curto
from recortes.leitura import DELIBERACOES, EM_ANDAMENTO
from tratamento.acentos import Acentos
from tratamento.acoes import curta, escrita
from tratamento.emendas import TIPOS
from tratamento.modelo import chave_busca, partido, rotulo_prop, sem_acento
from tratamento.pastas import Pastas
from tratamento.pedidos import SITUACOES, assunto, autoria_senado, situacao_camara, situacao_senado

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# o que a lei chama de resultado primário: a natureza do gasto
CATEGORIAS = {"1": "obrigatoria", "2": "livre", "3": "pac", "6": "emendas", "7": "emendas", "8": "emendas", "9": "emendas", "0": "financeira"}
LIVRE = ("livre", "pac")          # o que a pasta decide como gastar: a despesa discricionária e a do Novo PAC
MINIMO_FORA = .001                # o que a pasta administra fora do orçamento dela só aparece a partir de 0,1% dele
GRUPO_INVESTIMENTO = "4"
ESPECIAL = "especial"             # o tipo de emenda que vai direto ao caixa de estados e municípios
FORA = ("71000", "72000", "73000", "74000")   # encargos da União, inativos, transferências e operações de crédito: órgãos do orçamento sem ministro
AUTORES_POR_ANO, ACOES_POR_ANO, PROGRAMAS_POR_ANO, LIVRES_POR_ANO, VOTADOS = 40, 25, 25, 15, 6
DELIBERACAO = {"APROVADA_NO_PLENARIO": "aprovada", "REJEITADO_PLENARIO": "rejeitada", "RETIRADO_PELO_AUTOR": "retirada", "PREJUDICADO": "prejudicada"}


def _r(x):
    return round(float(x or 0))


def _ler(caminho, padrao=None):
    if not os.path.exists(caminho):
        return padrao
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def _palavras(s):
    """O nome do órgão sem o que muda de um arquivo para outro ("dos Direitos Humanos e Cidadania", "... e da Cidadania")."""
    return " ".join(p for p in re.findall(r"\w+", sem_acento(s or "").lower()) if p not in ("e", "de", "da", "do", "das", "dos"))


def _programa(nome, acao):
    """O nome do programa. "Outros encargos especiais" não diz nada: nele, vale o nome da ação, sem o número da medida provisória no fim."""
    nome = re.sub(r"^(?:Opera[cç][oõ]es Especiais\s*[:-]|Programa de)\s*", "", nome or "")
    return curta(acao) or re.sub(r"\s*\([^()]*\)\s*$", "", escrita(acao)) if acao and re.match(r"Outros Encargos Especiais", nome, re.I) else nome


def _unidade(nome):
    """O nome do órgão que executa: a sigla entre parênteses, quando ela já não está no nome, e "O próprio ministério" para a administração direta."""
    nome = " ".join((nome or "").split())
    if re.search(r"-\s*(?:Administração|Adm\.) Direta$", nome):
        return "O próprio ministério" if nome.startswith("Ministério") else re.sub(r"\s*-\s*(?:Administração|Adm\.) Direta$", "", nome)
    m = re.fullmatch(r"(.+?)\s+-\s+(\S+)", nome)
    return nome if not m else m[1] if chave_busca(m[2]) in chave_busca(m[1]) else f"{m[1]} ({m[2]})"


# ---------------------------------------------------------------------------------------------------- orçamento
def orcamento(base, pastas):
    """({pasta: {ano: {...}}}, {ano: [autorizado, empenhado, pago] de todas as pastas}, {(ano, órgão): nome}). Valores em reais, do ano, sem o
    que foi pago depois."""
    pasta_do_fundo = _ler(os.path.join(RAIZ, "textos", "governo", "fundos.json"), {})
    con, fichas, nomes_orgao = duckdb.connect(), defaultdict(dict), {}
    dir_ = os.path.join(base, "orcamento")
    for arq in sorted(f for f in (os.listdir(dir_) if os.path.isdir(dir_) else []) if re.fullmatch(r"\d{4}\.parquet", f)):
        ano = arq[:4]
        soma = defaultdict(lambda: {"t": [0, 0, 0], "inv": [0, 0, 0], "cat": defaultdict(lambda: [0, 0, 0]), "prog": defaultdict(lambda: [0, 0, 0]), "livre": defaultdict(lambda: [0, 0, 0]),
                                    "uni": defaultdict(lambda: [0, 0, 0]), "fora": defaultdict(lambda: [0, 0, 0]), "acao": defaultdict(Counter)})
        for orgao, orgao_nome, unidade, uni_nome, prog, acao, grupo, res, at, em, pg in con.execute(f"""
                select orgao, orgao_nome, unidade, unidade_nome, programa_nome, acao_nome, grupo, resultado, sum(atualizado), sum(empenhado), sum(pago)
                from read_parquet('{os.path.join(dir_, arq)}') group by all""").fetchall():
            nomes_orgao[(ano, _palavras(orgao_nome))] = orgao
            v = (float(at or 0), float(em or 0), float(pg or 0))
            somar = lambda alvo: [alvo.__setitem__(i, alvo[i] + x) for i, x in enumerate(v)]
            if orgao in FORA:
                slug, rotulo = pasta_do_fundo.get(unidade) or (pastas.citada(uni_nome), re.sub(r"^Recursos sob (?:Supervis[aã]o|Sup\.) d[aeo]s? ", "", uni_nome or ""))
                if slug in pastas.por_slug:
                    somar(soma[slug]["fora"][rotulo])
                    soma[slug]["acao"][rotulo][acao] += v[0]
                continue
            slug = pastas.do_orcamento(orgao, unidade, orgao_nome)
            if not slug:
                continue
            x = soma[slug]
            somar(x["t"])
            somar(x["cat"][CATEGORIAS.get(res, "financeira")])
            somar(x["prog"][_programa(prog, acao)])
            if CATEGORIAS.get(res) in LIVRE:
                somar(x["livre"][_programa(prog, acao)])
            somar(x["uni"][_unidade(uni_nome)])
            if grupo == GRUPO_INVESTIMENTO:
                somar(x["inv"])
        for slug, x in soma.items():
            lista = lambda d, n=None: [[k, *map(_r, v)] for k, v in sorted(d.items(), key=lambda y: (-y[1][0], y[0] or "")) if any(_r(z) for z in v)][:n]
            f = fichas[slug][ano] = {"t": [_r(y) for y in x["t"]], "inv": [_r(y) for y in x["inv"]], "cat": {k: [_r(y) for y in v] for k, v in x["cat"].items() if any(_r(y) for y in v)},
                                     "prog": lista(x["prog"], PROGRAMAS_POR_ANO), "livre": lista(x["livre"], LIVRES_POR_ANO), "uni": lista(x["uni"])}
            if sum(v[0] for v in x["fora"].values()) >= MINIMO_FORA * x["t"][0]:
                f["fora"] = [[*y, x["acao"][y[0]].most_common(1)[0][0]] for y in lista(x["fora"])]
            if len(f["uni"]) < 2:
                f["uni"] = []
    return fichas, nomes_orgao


# ---------------------------------------------------------------------------------------------------- emendas
def emendas(base, pastas, em, nomes_orgao):
    """({pasta: {ano: {...}}}, {ano: {"especial", "outros", "sem"}: [emendas, empenhado, já pago]}). `outros` são os órgãos sem ministro."""
    arq = os.path.join(base, "emendas", "emendas.parquet")
    if not em.get("autores") or not os.path.exists(arq):
        return {}, {}
    con = duckdb.connect()
    q = lambda s: con.execute(s).fetchall()
    dir_orc, dir_emp = os.path.join(base, "orcamento"), os.path.join(base, "empenhos")
    acentos = Acentos(base)
    fichas, resto = defaultdict(dict), defaultdict(lambda: defaultdict(lambda: [set(), 0.0, 0.0]))
    for (ano,) in q(f"select distinct ano from read_parquet('{arq}') where ano >= {DESDE} order by 1"):
        orc = os.path.join(dir_orc, f"{ano}.parquet")
        if not os.path.exists(orc):
            continue
        da_acao, nome_acao = defaultdict(Counter), {}
        for orgao, unidade, orgao_nome, acao, nome, v in q(f"""select orgao, unidade, orgao_nome, acao, any_value(acao_nome), sum(empenhado) from read_parquet('{orc}')
                                                                where resultado in ('6', '7', '8', '9') group by all"""):
            da_acao[acao][pastas.do_orcamento(orgao, unidade, orgao_nome) or "outros"] += float(v or 0)
            nome_acao[acao] = nome
        com_emenda = {s for c in da_acao.values() for s, v in c.items() if v}     # as pastas que têm emenda empenhada no orçamento daquele ano
        notas = defaultdict(Counter)
        if os.path.exists(os.path.join(dir_emp, f"{ano}.parquet")):
            for codigo, orgao_nome, v in q(f"""select codigo, orgao, sum(empenhado) from read_parquet('{os.path.join(dir_emp, f"{ano}.parquet")}')
                                               where fase = 'emp' and ano_emenda = {ano} and codigo is not null group by all having sum(empenhado) > 0"""):
                orgao = nomes_orgao.get((str(ano), _palavras(orgao_nome)))
                slug = (pastas.do_orcamento(orgao, None, orgao_nome) if orgao else None) or "outros"
                # a Fazenda assina a nota da transferência especial, que não é de pasta nenhuma
                notas[codigo][slug if slug in com_emenda or slug == "outros" else "sem"] += float(v)

        def partes(codigo, acao):
            """[(pasta, parte do valor)]: pela ação e, na dúvida, pela nota de empenho."""
            cs = da_acao.get(acao) or {}
            total = sum(cs.values())
            certa = next((s for s, v in cs.items() if total and v >= 0.999 * total), None)
            if certa or len(cs) == 1:
                return [(certa or next(iter(cs)), 1.0)]
            n = notas.get(codigo) or {}
            n = {s: v for s, v in n.items() if s in cs} or n      # entre as pastas que têm aquela ação, se alguma assinou a nota
            total = sum(n.values())
            return [(s, v / total) for s, v in n.items()] if total else [("sem", 1.0)]

        soma = defaultdict(lambda: {"t": [set(), 0.0, 0.0], "tipo": defaultdict(lambda: [set(), 0.0, 0.0]), "aut": defaultdict(lambda: [set(), 0.0, 0.0]),
                                    "acao": defaultdict(lambda: [set(), 0.0, 0.0])})
        for codigo, tipo, acao, nome, e, p in q(f"""select codigo, tipo, cod_acao, any_value(acao), sum(empenhado), sum(pago) + sum(rap_pago) from read_parquet('{arq}')
                                                    where ano = {ano} group by all"""):
            tid = TIPOS.get(tipo, ("outro",))[0]
            alvo = lambda d, k, f: (d[k][0].add(codigo), d[k].__setitem__(1, d[k][1] + f * float(e or 0)), d[k].__setitem__(2, d[k][2] + f * float(p or 0)))
            if tid == ESPECIAL:
                alvo(resto[ano], ESPECIAL, 1.0)
                continue
            for slug, f in partes(codigo, acao):
                if slug not in pastas.por_slug:
                    alvo(resto[ano], slug, f)
                    continue
                x = soma[slug]
                x["t"][0].add(codigo)
                x["t"][1] += f * float(e or 0)
                x["t"][2] += f * float(p or 0)
                alvo(x["tipo"], tid, f)
                alvo(x["aut"], em["autor_da_emenda"].get(codigo), f)
                oficial = nome_acao.get(acao) or (acentos.texto(nome.capitalize()) if nome else None)
                alvo(x["acao"], curta(nome) or (escrita(oficial) if oficial and acao != "MU" else "Emendas divididas em mais de uma ação"), f)
        for slug, x in soma.items():
            ordem = lambda d, n: sorted(d.items(), key=lambda y: (-y[1][1], -y[1][2], str(y[0])))[:n]
            fichas[slug][str(ano)] = {
                "t": [len(x["t"][0]), _r(x["t"][1]), _r(x["t"][2])], "tipo": {k: [len(v[0]), _r(v[1]), _r(v[2])] for k, v in x["tipo"].items()},
                "na": len(x["aut"]), "aut": [[k, len(v[0]), _r(v[1]), _r(v[2])] for k, v in ordem(x["aut"], AUTORES_POR_ANO) if k is not None and v[1] > 0],
                "acao": [[k, len(v[0]), _r(v[1]), _r(v[2])] for k, v in ordem(x["acao"], ACOES_POR_ANO) if v[1] > 0]}
    return fichas, {str(a): {k: [len(v[0]), _r(v[1]), _r(v[2])] for k, v in d.items()} for a, d in resto.items()}


# ---------------------------------------------------------------------------------------------------- pedidos de convocação
def convocacoes(base, pastas, parl):
    """Os pedidos das duas Casas, do mais novo ao mais antigo, com um assunto por linha: o mesmo pedido repetido em várias comissões vira uma
    linha só, com a conta. Da Câmara entram todos os que ela registra como convocação de ministro; do Senado, que não tem um tipo só para isso, os
    requerimentos que convocam o titular de uma pasta."""
    pedidos = []
    arq = os.path.join(base, "camara", "convocacoes.parquet")
    if os.path.exists(arq):
        con = duckdb.connect()
        autores = defaultdict(list)
        for i, dep, nome, part, uf in con.execute(f"""select idProposicao, idDeputadoAutor, nomeAutor, siglaPartidoAutor, siglaUFAutor
                                                      from read_parquet('{os.path.join(base, "camara", "convocacoes_autores.parquet")}')
                                                      order by idProposicao, try_cast(ordemAssinatura as int)""").fetchall():
            pid = f"camara-{dep}"                                          # quem já deixou o Congresso não tem ficha, e comissão não tem partido
            autores[i].append((pid if pid in parl else None, nome, partido(part) if part else None, uf))
        for i, numero, ano, tipo, ementa, data, orgao, sit, tram, desp, quando in con.execute(f"""
                select id, numero, ano, descricaoTipo, ementa, dataApresentacao, ultimoStatus_siglaOrgao, ultimoStatus_descricaoSituacao, ultimoStatus_descricaoTramitacao,
                       ultimoStatus_despacho, ultimoStatus_dataHora from read_parquet('{arq}')""").fetchall():
            aut = autores.get(i) or [(None, None, None, None)]
            pedidos.append({"casa": "camara", "id": f"REQ {numero}/{ano}", "ano": str(ano), "data": (data or "")[:10], "onde": "Plenário" if "Plen" in (tipo or "") else orgao, "autor": aut[0], "mais": len(aut) - 1,
                            "sit": situacao_camara(sit, tram, desp), "quando": (quando or "")[:10], "oficial": re.sub(r"\s+", " ", sit or tram or "").strip(),
                            "ementa": re.sub(r"\s+", " ", ementa or "").strip(), "cod": int(i)})
    fichas = {(p["casa"], chave_busca(p["nome"])): i for i, p in parl.items()}
    for x in _ler(os.path.join(base, "senado", "convocacoes.json"), []):
        if not pastas.chamados(x["ementa"], x["dataApresentacao"]):
            continue
        ident, _, onde = x["identificacao"].partition(" - ")
        autor, mais = autoria_senado(x.get("autoria"), fichas)
        pedidos.append({"casa": "senado", "id": ident, "ano": (x["dataApresentacao"] or "")[:4], "data": (x["dataApresentacao"] or "")[:10], "onde": onde or "Plenário",
                        "autor": autor, "mais": mais, "sit": situacao_senado(x["situacaoAtual"], x["tramitando"]),
                        "quando": (x["dataSituacaoAtual"] or "")[:10], "oficial": (x["situacaoAtual"] or "").capitalize(), "ementa": re.sub(r"\s+", " ", x["ementa"] or "").strip(),
                        "cod": x["codigoMateria"]})
    grupos = {}
    for p in sorted(pedidos, key=lambda x: (x["data"], x["id"]), reverse=True):
        ps, a = pastas.chamados(p["ementa"], p["data"]), assunto(p["ementa"])
        # sem assunto na ementa não há como dizer que dois pedidos tratam da mesma coisa
        k = (p["ano"], tuple(ps), re.sub(r"\W+", " ", sem_acento(a).lower()).strip()[:160]) if a else (p["casa"], p["id"], p["onde"])
        g = grupos.setdefault(k, {"a": p["ano"], "p": ps, "s": a or None, "e": p["ementa"], "q": []})
        g["q"].append(p)
    return list(grupos.values()), Counter(p["ano"] for p in pedidos), sorted({p["onde"] for p in pedidos if p["onde"]})


def _linha_do_pedido(p):
    pid, nome, part, uf = p["autor"]
    return [p["casa"][0], p["id"], p["data"], p["onde"], nome, part, uf, pid, p["mais"], p["sit"], p["quando"], p["oficial"], p["cod"]]


def _compacto(g):
    """{"a": ano, "p": pastas, "s": assunto, "q": pedidos}, com cada pedido em lista: Casa, número, data, onde, autor, partido, UF, ficha do autor,
    quantos assinam junto, situação, data da situação, texto oficial da situação e código na Casa. Sem assunto, vai a ementa ("e")."""
    return {k: v for k, v in g.items() if v and k != "q" and (k != "e" or not g["s"])} | {"q": [_linha_do_pedido(p) for p in g["q"]]}


# ---------------------------------------------------------------------------------------------------- indicações ao Senado
def indicacoes(base, pastas, votacoes):
    """As mensagens com nome de autoridade, da mais nova à mais antiga, com o placar do Plenário quando houve voto (o voto é secreto)."""
    placar = {}
    for v in votacoes:
        if v["casa"] == "senado" and v.get("prop") and v["prop"].startswith("MSF-") and v.get("s") is not None:
            placar.setdefault(v["prop"], (v["s"], v["n"], v["id"], v["data"]))
    out = []
    for x in _ler(os.path.join(base, "senado", "indicacoes.json"), []):
        m = re.match(r"MSF (\d+)/(\d{4})", x["identificacao"])
        i = pastas.indicado(x["ementa"])
        chave = f"MSF-{m.group(1)}-{m.group(2)}" if m else None
        sit = DELIBERACAO.get(x.get("siglaTipoDeliberacao")) or ("espera" if x.get("tramitando") == "Sim" else "encerrada")
        v = placar.get(chave)
        out.append({"id": x["identificacao"], "data": x["dataApresentacao"], "nome": i["nome"], "cargo": i["cargo"], "g": i["grupo"], "p": i["pasta"], "orgao": i["orgao"], "sit": sit,
                    "quando": x.get("dataDeliberacao") or x.get("dataSituacaoAtual"), "fase": (x.get("situacaoAtual") or "").capitalize() or None, "v": v and [v[0], v[1], v[2]],
                    **({} if i["nome"] and i["cargo"] else {"ementa": x["ementa"]}), "cod": x["codigoMateria"]})
    return sorted(out, key=lambda x: (x["data"] or "", x["id"]), reverse=True)


# ---------------------------------------------------------------------------------------------------- o Congresso no tema da pasta
def congresso(r, temas):
    """As votações e o que vem pela frente nos temas da pasta. O tema é o que a Câmara dá a cada proposição."""
    ts = set(temas)
    toca = lambda x: bool(ts & set(x.get("tm") or []))
    vs = [v for v in r.lista_votacoes if toca(v)]
    pz = getattr(r, "prazos_lidos", None) or {"mpvs": [], "sancao": [], "vetos": [], "outros": []}
    nome = lambda k: r._apelidos().get(k)
    frente = [["mp", x["chave"], rotulo_prop(x["chave"]), x["prazo_fim"], x["dias"], nome(x["chave"]), x["ementa"], None, x["url"]] for x in pz["mpvs"] if toca(x)]
    frente += [["sancao", x["chave"], x["identificacao"], x["fim"], x["dias"], nome(x["chave"]), x["ementa"], None, x["url"]] for x in pz["sancao"] if toca(x) and not x["resolvido"]]
    ja = {x[1] for x in frente}
    frente.sort(key=lambda x: x[3] or "9999")
    vetos = [["veto", x["chave"], f'Veto {x["numero"]}/{x["ano"]}', x["sobrestamento"], None, x["assunto"], x["ementa"], "tranca a pauta" if x["sobrestando"] else None, x["url"]] for x in pz["vetos"] if toca(x)]
    projetos = [["projeto", x["chave"], rotulo_prop(x["chave"]), None, None, nome(x["chave"]), x["ementa"], x["sit"] or x["fase"], x["ult"]]
                for x in r.carteira if x["fase"] in EM_ANDAMENTO and x["chave"] not in ja and x["tipo"] != "MPV" and toca(x)]
    # os últimos projetos votados, com a votação que mais decide de cada um: a mesma regra das listas de votações
    por = {}
    for v in vs:
        por.setdefault(v.get("g", v["id"]), []).append(v)
    ult = []
    for g, ls in list(por.items())[:VOTADOS]:
        v = min(ls, key=lambda x: x.get("k") or 0)
        ult.append({k: v[k] for k in ("id", "casa", "data", "prop", "rot", "ap", "tp", "res", "s", "n", "og", "sec", "k") if v.get(k) is not None}
                   | {"ementa": curto(v.get("ementa") or v.get("desc"), 220), "mais": len(ls) - 1, "fim": r.frases[g] if isinstance(g, int) and g < len(r.frases) else None})
    return {"nv": dict(sorted(Counter(v["data"][:4] for v in vs if v["data"]).items())), "ult": ult, "tipos": {x["tp"]: DELIBERACOES[x["tp"]][0] for x in ult if x.get("tp") in DELIBERACOES},
            "frente": frente, "vetos": vetos, "projetos": projetos}


# ---------------------------------------------------------------------------------------------------- tudo junto
def gerar(r, gravar):
    """r = os recortes já lidos (recortes/gerar.py, Recortes). Devolve o que a busca e a capa usam."""
    m, base = r.m, r.m.base
    pastas = Pastas(base, m.parl, m.hoje)
    if not pastas.lista:
        return {}
    orc, nomes_orgao = orcamento(base, pastas)
    emd, resto = emendas(base, pastas, r.em, nomes_orgao)
    grupos, por_ano, ondes = convocacoes(base, pastas, m.parl)
    inds = indicacoes(base, pastas, r.lista_votacoes)
    mais = ministros.gerar(r, gravar, pastas)
    pub = _publicacoes(r, gravar, pastas)
    pago = {a: sum(f[a]["t"][2] for f in orc.values() if a in f) for a in sorted({a for f in orc.values() for a in f})}
    # de que é feito o orçamento de todas as pastas juntas
    cat = {a: {c: [sum(f[a]["cat"].get(c, (0, 0, 0))[i] for f in orc.values() if a in f) for i in range(3)] for c in dict.fromkeys(CATEGORIAS.values())} for a in pago}
    ano = ano_da_vez(pago) if pago else None
    f_orc, f_pas, f_tit = r._fonte("orcamento"), r._fonte("ministerios"), r._fonte("titulares")
    f_em = r._fonte("emendas", "empenhos", "orcamento")
    f_con, f_ind = r._fonte("camara", "senado"), r._fonte("senado", rapida=True)
    f_age, f_via = r._fonte("agendas"), r._fonte("viagens")

    da_pasta = defaultdict(list)
    for g in grupos:
        for s in g["p"]:
            da_pasta[s].append(g)
    ind_da_pasta = defaultdict(list)
    for x in inds:
        if x["p"]:
            ind_da_pasta[x["p"]].append(x)
    conta = lambda gs: {a: [sum(len(g["q"]) for g in gs if g["a"] == a), sum(1 for g in gs if g["a"] == a)] for a in sorted({g["a"] for g in gs})}

    linhas = []
    for p in pastas.lista:
        s = p["slug"]
        linhas.append({"slug": s, "nome": p["nome"], "curto": p["curto"], "sigla": p["sigla"], "titular": _pessoa(p["titular"]), "anuncio": _pessoa(p["anuncio"]), "orc_em": p["orcamento_em"],
                       "orc": {a: x["t"] for a, x in orc.get(s, {}).items()}, "livre": {a: v + x["livre"][0][:2] for a, x in orc.get(s, {}).items() if any(v := _livre(x))}, "em": {a: x["t"] for a, x in emd.get(s, {}).items()},
                       "conv": conta(da_pasta[s]), "ric": mais["ric"].get(s), "ind": sum(1 for x in ind_da_pasta[s] if x["sit"] == "espera") or None})
    linhas.sort(key=lambda x: chave_busca(x["curto"]))
    comum = {"anos": list(pago), "ano": ano, "assume": pastas.fatos.get("assume") if any(p["anuncio"] for p in pastas.lista) or pastas.novas() else None, "registro_em": pastas.registro_em}
    anuncios = [p["anuncio"] for p in pastas.lista if p["anuncio"]] + pastas.novas()
    comum["anuncios_ate"] = max((x["data"] for x in anuncios if x.get("data")), default=None)
    gravar(r.saida, "governo.json", {**comum, "pastas": linhas, "novas": pastas.novas(), "cat": cat, "resto": resto, "pedidos": {a: [k, sum(1 for g in grupos if g["a"] == a)] for a, k in sorted(por_ano.items())},
                                     "ind": {"espera": sum(1 for x in inds if x["sit"] == "espera"), "n": len(inds)}, **mais["resumo"],
                                     "fonte": f_orc, "fontes": {"orc": f_orc, "pastas": f_pas, "titulares": f_tit, "em": f_em, "conv": f_con, "ind": f_ind}})
    gravar(r.saida, "governo/convocacoes.json", {"grupos": [_compacto(g) for g in grupos], "situacoes": SITUACOES, "por_ano": dict(sorted(por_ano.items())),
                                                 "orgaos": r._orgaos(ondes), "pastas": {p["slug"]: p["curto"] for p in pastas.lista}, "fonte": f_con})
    gravar(r.saida, "governo/indicacoes.json", {"itens": inds, "pastas": {p["slug"]: p["curto"] for p in pastas.lista}, "supremo": supremo.Supremo.cadeiras(inds), "fonte": f_ind})

    temas = r.nomes_temas
    for p in pastas.lista:
        s = p["slug"]
        gs = da_pasta[s]
        partidos = defaultdict(Counter)
        for g in gs:
            for q in g["q"]:
                if q["autor"][2]:
                    partidos[g["a"]][q["autor"][2]] += 1
        usados = {a[0] for x in emd.get(s, {}).values() for a in x["aut"]}
        gravar(r.saida, f"governo/{s}.json", {
            **comum, "slug": s, "nome": p["nome"], "curto": p["curto"], "sigla": p["sigla"], "titular": _pessoa(p["titular"], True), "anuncio": _pessoa(p["anuncio"], True), "orc_em": p["orcamento_em"],
            "desde": p["desde"], "antes": p["antes"] and pastas.por_slug[p["antes"]]["curto"], "divide": _divide(p, pastas),
            "ligadas": [[x["nome"], x["sigla"]] for x in sorted(pastas.ligadas, key=lambda x: chave_busca(x["nome"])) if x["pasta"] == s],
            "orc": orc.get(s, {}), "em": emd.get(s, {}),
            "autores": {i: {k: v for k, v in r.em["autores"][i].items() if k in ("n", "pid", "casa", "partido", "uf", "t") and v} for i in sorted(usados)} if usados else {},
            "conv": [_compacto(g) for g in gs], "nconv": conta(gs), "partidos": {a: c.most_common() for a, c in sorted(partidos.items())}, "situacoes": SITUACOES,
            "orgaos": r._orgaos({q["onde"] for g in gs for q in g["q"]}),
            "ric": {"grupos": mais["grupos"].get(s) or [], "anos": mais["ric_anos"].get(s) or {}}, "agenda": mais["agenda"].get(s) or {}, "viagens": mais["viagens"].get(s) or {}, "ano_ag": max(mais["resumo"]["agenda"], default=None), "hoje": m.hoje.isoformat(),
            "ind": ind_da_pasta[s], "temas": [[t, temas[t][0]] for t in p["temas"] if t in temas], "cn": congresso(r, p["temas"]) if p["temas"] else None,
            **({"manchetes": r.man["pasta"][s]} if s in r.man["pasta"] else {}), **({"pub": pub[s]} if s in pub else {}),
            "fontes": {"orc": f_orc, "pastas": f_pas, "titulares": f_tit, "em": f_em, "conv": f_con, "ind": f_ind, "agenda": f_age, "viagens": f_via, "cn": r._fonte("camara", "senado", "congresso", rapida=True)}})
    res = mais["resumo"]
    r.cont.update(pastas=len(pastas.lista), pedidos_convocacao=sum(por_ano.values()), indicacoes=len(inds), informacoes_abertas=(res["ric"] or [0])[0],
                  reunioes_ministros=sum(x[0] for x in res["agenda"].values()), viagens_ministros=sum(x[0] for x in res["viagens"].values()))
    outros = {p["slug"]: p["outros"] for p in pastas.lista}
    return {"pastas": [{**x, "outros": outros[x["slug"]]} for x in linhas], "registro_em": pastas.registro_em, "sem_titular": [p["curto"] for p in pastas.lista if not p["titular"]], "emendas_resto": resto,
            "emendas": {s: {a: x["t"] for a, x in f.items()} for s, f in emd.items()}, "sem_pasta": sum(len(g["q"]) for g in grupos if not g["p"])}


def _publicacoes(r, gravar, pastas):
    """O que cada ministério publicou (recortes/publicacoes.py). Uma falha aqui só tira a aba: o resto da área sai normalmente."""
    if not r.m.fontes_ok.get("publicacoes"):
        return publicacoes.vazio(r, gravar)
    try:
        return publicacoes.gerar(r, pastas, Acentos(r.m.base), gravar)
    except Exception as e:
        print(f"  aviso: publicações dos ministérios fora desta rodada: {type(e).__name__}: {e}")
        if os.environ.get("PAINEL_DEBUG"):
            raise
        return publicacoes.vazio(r, gravar)


def _pessoa(t, tudo=False):
    """Na lista, só o que a linha mostra; na ficha, também a fonte."""
    if not t:
        return None
    return {k: v for k, v in t.items() if v and (tudo or k in ("nome", "desde", "pid", "interino", "fica", "assume"))}


def _livre(x):
    return [sum(x["cat"].get(c, (0, 0, 0))[i] for c in LIVRE) for i in range(3)]


def _divide(p, pastas):
    """As pastas que dividem o mesmo órgão na lei: Justiça e Segurança Pública, desde dezembro de 2026."""
    if p["unidades"] and p["antes"]:
        antes = pastas.por_slug[p["antes"]]
        return {"com": antes["curto"], "slug": antes["slug"], "parte": True, "em": p["desde"]}
    outra = next((o for o in pastas.lista if o["unidades"] and o["antes"] == p["slug"]), None)
    return {"com": outra["curto"], "slug": outra["slug"], "parte": False, "em": outra["desde"]} if outra else None
