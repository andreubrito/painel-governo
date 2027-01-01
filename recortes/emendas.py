"""Recortes da área Emendas (arquivo do Portal da Transparência, em dados/base/emendas).

Grava em recortes/emendas/:
  painel.json        dicionários (tipos, áreas, autores, municípios), série anual de 2014 em diante por tipo, série por
                     quem mandou (deputado, senador, bancada, comissão, relator) de 2020 em diante,
                     resumo dos pagamentos novos e autores sem ligação
  ano-<ano>.json     uma linha por emenda, ação e localidade do orçamento, de 2023 em diante (filtros e cortes da página)
  novos.json         o que mudou de um arquivo do Portal para o seguinte nos últimos 30 dias

Devolve os resumos que entram na ficha do parlamentar, na do partido e na Hoje.
Nada aqui cruza emenda com voto (decisão do plano de 03/12/2026).
"""
import datetime as dt
import os
import re
from collections import Counter, defaultdict

import duckdb

from tratamento.acentos import Acentos
from tratamento.acoes import AREAS
from tratamento.emendas import ESTADOS, TIPOS, UF_IBGE, UF_NOME, Autores, norm, separar_ex, sem_acento, titulo

DESDE = 2023                      # detalhe (linhas, fichas, cortes) a partir deste ano; antes, só a série anual
BANCOS = ("00000000", "00360305")  # Banco do Brasil e Caixa: recebem para repassar (convênios e contratos de repasse)
DIAS_NOVOS = 30
GRUPOS_DESDE = 2020                # série por quem mandou; a ligação do autor com a Casa vai até 2019
MINUSCULAS = {"de", "da", "do", "das", "dos", "e", "d'"}
MINIMO_DO_ANO = 0.05               # parte do ano anterior que o ano novo precisa ter empenhado para abrir as páginas


def ano_da_vez(por_ano):
    """O orçamento que abre as páginas (capa, Emendas, listas e fichas): o último, desde que já tenha empenho de verdade.

    O de 2026 tinha R$ 11 mil empenhados no fim de janeiro, R$ 9,6 milhões no de fevereiro, R$ 979 milhões no de março e
    R$ 13 bilhões no de abril. Até chegar a 5% do anterior, vale o que terminou; o ano novo já aparece nos gráficos e no filtro."""
    a = sorted(por_ano)
    return a[-2] if len(a) > 1 and por_ano[a[-1]] < MINIMO_DO_ANO * por_ano[a[-2]] else a[-1]


def grupo(a):
    """Quem mandou a emenda: d deputado, s senador, b bancada estadual, c comissão, r relator-geral e autor sem nome na fonte."""
    if a["t"] == "parlamentar":
        return "s" if a["casa"] == "senado" else "d"
    return {"bancada": "b", "comissao": "c"}.get(a["t"], "r")


def nome_proprio(s):
    """"SÃO JOÃO DEL-REI" -> "São João del-Rei" (nome de município da fonte, em maiúsculas)."""
    if not s:
        return s
    out = []
    for i, p in enumerate(re.sub(r"\.{2,}", ".", str(s)).strip(" ,;").lower().split()):      # "PROF.. RAQUEL", "SIRQUEIRA ,": erro de digitação no registro
        partes = p.split("-")
        partes = [x if (x in MINUSCULAS and (i or j)) else x[:1].upper() + x[1:] for j, x in enumerate(partes)]
        out.append("-".join(partes))
    return " ".join(out)


# nome por extenso das comissões que a fonte abrevia ou corta em 50 letras; a chave é o código do autor no Portal da Transparência
COMISSOES = {
    "5001": "Segurança Pública e Combate ao Crime Organizado", "5003": "Meio Ambiente e Desenvolvimento Sustentável",
    "5008": "Defesa dos Direitos das Pessoas com Deficiência", "5010": "Agricultura, Pecuária, Abastecimento e Desenvolvimento Rural",
    "5011": "Ciência e Tecnologia, Comunicação e Informática", "5012": "Constituição e Justiça e de Cidadania",
    "5015": "Desenvolvimento Econômico, Indústria e Comércio", "5020": "Relações Exteriores e de Defesa Nacional",
    "5022": "Trabalho, Administração e Serviço Público", "5023": "Desenvolvimento Urbano", "5031": "Fiscalização Financeira e Controle",
    "5033": "Integração Nacional, Desenvolvimento Regional e Amazônia", "5041": "Saúde", "5048": "Integração Nacional e Desenvolvimento Regional",
    "5049": "Previdência, Assistência Social, Infância, Adolescência e Família", "6001": "Serviços de Infraestrutura",
    "6002": "Relações Exteriores e Defesa Nacional", "6003": "Constituição, Justiça e Cidadania", "6009": "Direitos Humanos e Legislação Participativa",
    "6011": "Desenvolvimento Regional e Turismo", "6013": "Ciência, Tecnologia e Inovação",
    "5035": "Transparência, Governança, Fiscalização e Controle e Defesa do Consumidor",
}
MISTAS = {
    "5009": "Comissão Mista sobre Mudanças Climáticas", "5027": "Comissão Mista de Controle das Atividades de Inteligência",
    "5038": "Comissão Mista sobre Migrações Internacionais e Refugiados", "6000": "Comissão Mista de Orçamento",
    "6014": "Comissão Mista de Combate à Violência contra a Mulher", "5029": "Comissão Senado do Futuro",
}


def nome_comissao(cod, nome, acentos):
    """"COM. EDUCACAO" → "Comissão de Educação". O que a fonte abrevia ou corta sai de COMISSOES, pelo código."""
    cod = str(cod or "")
    if cod in MISTAS:
        return MISTAS[cod]
    if cod in COMISSOES:
        return "Comissão de " + COMISSOES[cod]
    t = re.sub(r"\bPEC Abast\b", "Pec. Abast.", titulo(nome or "Comissão"))
    t = re.sub(r"^Com\.? (?=Mista|de |da |do |Senado)", "Comissão ", t)
    t = re.sub(r"^Com\.? ", "Comissão de ", t)
    return acentos.texto(re.sub(r"([,.])(?=[^\W\d_])", r"\1 ", t))


def _r(x):
    return round(float(x or 0), 2)


def _loc(ibge_mun, ibge_uf, localidade):
    """Destino no orçamento: código IBGE do município, ou U (estado inteiro), V (vários municípios do estado),
    N (nacional), R (região), E (exterior)."""
    uf = UF_IBGE.get(str(ibge_uf or "")[:2])
    if ibge_mun:
        return str(ibge_mun), uf
    loc = (localidade or "").strip()
    if loc.endswith("(UF)"):
        return "U", uf
    if sem_acento(loc).upper() == "MULTIPLO":
        return "V", uf
    if loc == "Nacional":
        return "N", None
    if loc == "Exterior":
        return "E", None
    return "R", None


def ultimo_dia(arquivos, novos):
    """Os arquivos do dia mais recente, do último ao primeiro, e o que eles somam por emenda. O Portal às vezes publica mais de um no mesmo dia (em 31/12/2026,
    à 1h e às 21h54): o resumo vale pelo dia inteiro, contra o último arquivo de um dia anterior. Assim a tela não perde o que saiu no primeiro, e a nota do
    dia não compara uma data com ela mesma."""
    do_dia = [a for a in arquivos if a[0][:10] == arquivos[0][0][:10]]
    soma = {}
    for x in novos:
        if x[0][:10] == arquivos[0][0][:10]:
            y = soma.setdefault(x[1], [*x[:8], 0.0, 0.0])
            y[8], y[9] = _r(y[8] + x[8]), _r(y[9] + x[9])
    return do_dia, list(soma.values())


def gerar(m, saida, gravar, fonte, raiz, coleta=None):
    coleta = coleta or {}
    base = os.path.join(m.base, "emendas")
    if not os.path.exists(os.path.join(base, "emendas.parquet")):
        return {}
    con = duckdb.connect()
    con.execute(f"create view e as select * from read_parquet('{base}/emendas.parquet')")
    q = lambda s: con.execute(s).fetchall()
    anos = [a for (a,) in q("select distinct ano from e order by 1")]
    anos_det = [a for a in anos if a >= DESDE]

    # ---------------------------------------------------------------- autores
    autores_lig = Autores(m.base, m.parl, os.path.join(raiz, "config"))
    uf_dest = defaultdict(Counter)
    for cod, nome, ano, uf, n in q("""select cod_autor, autor, ano, substr(ibge_uf, 1, 2), count(*) from e
                                      where tipo like 'Emenda Individual%' and ibge_uf is not null and ibge_uf <> '-1' group by all"""):
        if UF_IBGE.get(uf):
            uf_dest[(cod, nome, ano)][UF_IBGE[uf]] += n
    autores, idx_autor, sem_ligacao = [], {}, []
    acentos = Acentos(m.base)

    def autor_idx(cod, nome, ano, tipo):
        tid = TIPOS.get(tipo, ("outro",))[0]
        if tid in ("individual", "especial"):
            assina, ex = separar_ex(nome)
            reg, motivo = autores_lig.ligar(cod, assina, ano, (uf_dest[(cod, nome, ano)].most_common(1) or [[None]])[0][0])
            if reg:
                k = reg["pid"]
            else:
                k = f"x:{cod}:{norm(assina)}"
            if k not in idx_autor:
                p = m.parl.get(reg["pid"]) if reg else None
                if reg:
                    nome_exib = p["nome"] if p else (reg["nome"] if not reg["nome"].isupper() else nome_proprio(reg["nome"]))
                else:
                    nome_exib = nome_proprio(assina) if assina else "Autor não informado"
                idx_autor[k] = len(autores)
                autores.append({"k": k, "n": nome_exib, "pid": reg["pid"] if p else None, "casa": reg["casa"] if reg else None,
                                "partido": (p or {}).get("partido") or (reg or {}).get("partido"), "uf": (p or {}).get("uf") or (reg or {}).get("uf"),
                                "t": "parlamentar", "ex": None, "cods": []})
                if not reg and ano >= DESDE:
                    sem_ligacao.append({"codigo_autor": cod, "nome": nome, "ano": ano, "motivo": motivo})
            a = autores[idx_autor[k]]
            if ex and not a.get("ex"):
                n_ex = autores_lig.nome_de(ex)
                a["ex"] = nome_proprio(n_ex) if n_ex.isupper() else n_ex
        elif tid == "bancada":
            k = f"b:{cod}"
            if k not in idx_autor:
                est = re.sub(r"^BANCADA\s+(DO|DA|DE|DOS|DAS)\s+", "", sem_acento(nome or "").upper()).strip()
                uf = UF_NOME.get(est)
                idx_autor[k] = len(autores)
                prep = "do" if uf == "TO" else (re.match(r"^BANCADA\s+(DO|DA|DE|DOS|DAS)\s", sem_acento(nome or "").upper()) or [None, "DE"])[1].lower()   # o Portal escreve "BANCADA DE TOCANTINS"
                autores.append({"k": k, "n": f"Bancada {prep} {ESTADOS[uf]}" if uf else titulo(nome or "Bancada"),
                                "pid": None, "casa": None, "partido": None, "uf": uf, "t": "bancada", "ex": None, "cods": []})
        elif tid == "comissao":
            k = f"c:{cod}"
            if k not in idx_autor:
                idx_autor[k] = len(autores)
                autores.append({"k": k, "n": nome_comissao(cod, nome, acentos), "pid": None, "casa": None, "partido": None, "uf": None,
                                "t": "comissao", "ex": None, "cods": []})
        elif tid == "relator":
            k = f"r:{cod}"
            if k not in idx_autor:
                idx_autor[k] = len(autores)
                autores.append({"k": k, "n": "Relator-geral do orçamento", "pid": None, "casa": None, "partido": None, "uf": None,
                                "t": "relator", "ex": None, "cods": []})
        else:
            k = "?"
            if k not in idx_autor:
                idx_autor[k] = len(autores)
                autores.append({"k": k, "n": "Autor não informado", "pid": None, "casa": None, "partido": None, "uf": None, "t": "outro", "ex": None, "cods": []})
        i = idx_autor[k]
        if cod and cod not in autores[i]["cods"]:
            autores[i]["cods"].append(cod)
        return i

    chave_autor = {}
    for cod, nome, ano, tipo in q("select distinct cod_autor, autor, ano, tipo from e where ano >= 2019 order by ano, cod_autor"):
        chave_autor[(cod, nome, ano, tipo)] = autor_idx(cod, nome, ano, tipo)
    # comissão com dois nomes na fonte (abreviado e por extenso, cortado em 50 letras): fica o do ano mais recente
    for cod, nome in q("select cod_autor, arg_max(autor, ano) from e where tipo = 'Emenda de Comissão' and cod_autor is not null group by 1"):
        if f"c:{cod}" in idx_autor:
            autores[idx_autor[f"c:{cod}"]]["n"] = nome_comissao(cod, nome, acentos)

    tipos = list(TIPOS)
    tipo_i = {t: i for i, t in enumerate(tipos)}
    funcoes = [f for (f,) in q("select distinct coalesce(funcao, 'Sem informação') from e where ano >= 2019 order by 1")]
    funcao_i = {f: i for i, f in enumerate(funcoes)}

    # ---------------------------------------------------------------- série anual (todos os anos do arquivo)
    serie = [[a, tipo_i.get(t, -1), n, nc, _r(em), _r(li), _r(pa), _r(rp)] for a, t, n, nc, em, li, pa, rp in q(
        """select ano, tipo, count(*), count(distinct codigo), sum(empenhado), sum(liquidado), sum(pago), sum(rap_pago)
           from e group by 1, 2 order by 1, 2""")]
    somas = Counter()
    for a, _t, _n, _nc, em, *_ in serie:
        somas[a] += em
    da_vez = ano_da_vez(somas)

    por_grupo = defaultdict(lambda: [0, 0.0, 0.0])
    for a, cod, nome, t, nc, em, pa in q(f"""select ano, cod_autor, autor, tipo, count(distinct codigo), sum(empenhado), sum(pago) + sum(rap_pago)
                                             from e where ano >= {GRUPOS_DESDE} group by all"""):
        x = por_grupo[(grupo(autores[chave_autor[(cod, nome, a, t)]]), a)]
        x[0] += nc
        x[1] += float(em or 0)
        x[2] += float(pa or 0)
    grupos = [[g, a, v[0], _r(v[1]), _r(v[2])] for (g, a), v in sorted(por_grupo.items())]

    # ---------------------------------------------------------------- linhas de 2023 em diante
    mun_ibge = {}
    por_ano = defaultdict(list)
    linhas_parl = defaultdict(lambda: defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0, set()]))
    for (codigo, ano, tipo, cod, nome, ibge_mun, municipio, ibge_uf, localidade, funcao, em, li, pa, rp) in q(
            f"""select codigo, ano, tipo, cod_autor, autor, ibge_mun, municipio, ibge_uf, localidade, coalesce(funcao, 'Sem informação'),
                       empenhado, liquidado, pago, rap_pago from e where ano >= {DESDE} order by ano, codigo"""):
        ai = chave_autor[(cod, nome, ano, tipo)]
        loc, uf = _loc(ibge_mun, ibge_uf, localidade)
        if ibge_mun:
            mun_ibge[str(ibge_mun)] = [nome_proprio(municipio), uf]
        por_ano[ano].append([codigo, tipo_i.get(tipo, -1), ai, uf, loc, funcao_i[funcao], _r(em), _r(li), _r(pa), _r(rp)])
    for ano, ls in por_ano.items():
        gravar(saida, f"emendas/ano-{ano}.json", {"ano": ano, "linhas": ls})

    # ---------------------------------------------------------------- pago a favorecidos do município
    municipios, mun_i = [], {}
    fora_mun = defaultdict(float)
    tem_fav = os.path.exists(os.path.join(base, "favorecidos.parquet"))
    if tem_fav:
        con.execute(f"create view f as select * from read_parquet('{base}/favorecidos.parquet')")
        pares = defaultdict(list)
        for codigo, uf, mun, banco, estadual, valor in q(f"""
                select codigo, uf, municipio, substr(cod_favorecido, 1, 8) in {BANCOS} as banco,
                       coalesce(natureza like '%Estadual%' or natureza = 'Estado ou Distrito Federal', false) as estadual, sum(valor)
                from f where try_cast(substr(codigo, 1, 4) as integer) >= {DESDE} group by all"""):
            ano = int(codigo[:4])
            if banco or estadual or not mun or not uf:
                fora_mun[(ano, "banco" if banco else "estado" if estadual else "sem")] += float(valor or 0)
                continue
            k = (uf, mun)
            if k not in mun_i:
                mun_i[k] = len(municipios)
                municipios.append([nome_proprio(mun), uf])
            pares[ano].append([codigo, mun_i[k], _r(valor)])

    tem_mov = os.path.exists(os.path.join(base, "movimentos.parquet"))

    # ---------------------------------------------------------------- pagamentos novos (comparação entre arquivos)
    novos, arquivos, resumo_novos = [], [], None
    if tem_mov:
        mov = q(f"""select m.data_arquivo, m.data_anterior, m.codigo, m.ano, m.d_empenhado, m.d_pago, m.nova,
                           x.tipo, x.cod_autor, x.autor, x.ibge_mun, x.ibge_uf, x.localidade
                    from read_parquet('{base}/movimentos.parquet') m
                    left join (select codigo, any_value(tipo) tipo, any_value(cod_autor) cod_autor, any_value(autor) autor,
                                      any_value(ibge_mun) ibge_mun, any_value(ibge_uf) ibge_uf, any_value(localidade) localidade
                               from e where codigo is not null group by codigo) x using (codigo)
                    where m.data_arquivo >= '{(m.hoje - dt.timedelta(days=DIAS_NOVOS)).isoformat()}'
                    order by m.data_arquivo desc, m.d_pago desc""")
        por_arq = defaultdict(lambda: [None, 0, 0.0, 0.0])
        for data, ant, codigo, ano, de, dp, nova, tipo, cod, nome, im, iu, lc in mov:
            ai = chave_autor.get((cod, nome, ano, tipo))
            nome_fonte = None if ai is not None else (nome_proprio(separar_ex(nome)[0]) if nome else None)
            loc, uf = _loc(im, iu, lc)
            novos.append([data, codigo, ano, tipo_i.get(tipo, -1), ai, nome_fonte, loc, uf, _r(de), _r(dp), bool(nova)])
            pa = por_arq[data]
            pa[0] = ant
            pa[1] += 1
            pa[2] += float(de or 0)
            pa[3] += float(dp or 0)
        arquivos = [[d, v[0], v[1], _r(v[2]), _r(v[3])] for d, v in sorted(por_arq.items(), reverse=True)]
        if arquivos:
            do_dia, soma = ultimo_dia(arquivos, novos)
            ult = sorted([x for x in soma if x[9] > 0], key=lambda x: -x[9])
            resumo_novos = {"data_arquivo": do_dia[0][0], "data_anterior": do_dia[-1][1], "n": len(soma), "d_empenhado": _r(sum(a[3] for a in do_dia)),
                            "d_pago": _r(sum(a[4] for a in do_dia)), "n_pagas": len(ult),
                            "top": [{"codigo": x[1], "autor": (autores[x[4]]["n"] if x[4] is not None else x[5]),
                                     "pid": autores[x[4]]["pid"] if x[4] is not None else None,
                                     "destino": (mun_ibge.get(x[6]) or [None])[0] if x[6] and x[6].isdigit() else (x[7] or None),
                                     "d_pago": x[9]} for x in ult[:5]]}
    gravar(saida, "emendas/novos.json", {"arquivos": arquivos, "itens": novos, "dias": DIAS_NOVOS, "fonte": fonte})

    # ---------------------------------------------------------------- painel.json
    gravar(saida, "emendas/painel.json", {
        "fonte": fonte, "anos": anos, "anos_detalhe": anos_det, "desde": DESDE, "ano": da_vez,
        "tipos": [[TIPOS[t][0], TIPOS[t][1], t] for t in tipos], "funcoes": [AREAS.get(f, f) for f in funcoes],
        "autores": [{k: v for k, v in a.items() if k != "k"} | {"id": a["k"]} for a in autores],
        "mun_ibge": mun_ibge,
        "serie": serie, "grupos": grupos, "novos": resumo_novos, "sem_ligacao": sem_ligacao,
        "arquivo_modificado_em": coleta.get("arquivo_modificado_em")})

    # ---------------------------------------------------------------- resumos para fichas, partido e Hoje
    por_parl = defaultdict(lambda: defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0]))
    cods_parl, areas_parl = defaultdict(set), defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))
    for ano, ls in por_ano.items():
        vistos = set()
        for codigo, ti, ai, uf, loc, fi, em, li, pa, rp in ls:
            pid = autores[ai]["pid"]
            if not pid:
                continue
            s = por_parl[pid][ano]
            if codigo not in vistos:
                s[0] += 1
                vistos.add(codigo)
            s[1] += em
            s[2] += li
            s[3] += pa
            s[4] += rp
            area = areas_parl[pid][funcoes[fi]]
            area[0] += em
            area[1] += pa + rp
            cods_parl[pid].add(codigo[4:8])
    destinos = defaultdict(Counter)
    if tem_fav:
        cod_pid = {}
        for ano, ls in por_ano.items():
            for codigo, ti, ai, *_ in ls:
                if autores[ai]["pid"]:
                    cod_pid[codigo] = autores[ai]["pid"]
        for (ano, (codigo, mi, v)) in ((a, x) for a, ls in pares.items() for x in ls):
            if codigo in cod_pid:
                destinos[cod_pid[codigo]][mi] += v
    em_parl = {}
    for pid, anos_p in por_parl.items():
        em_parl[pid] = {"anos": [[a] + [round(x, 2) if isinstance(x, float) else x for x in v] for a, v in sorted(anos_p.items())],
                        "ano": da_vez, "cods": sorted(cods_parl[pid]),
                        "areas": [[AREAS.get(a, a), round(v[0]), round(v[1])] for a, v in sorted(areas_parl[pid].items(), key=lambda x: -x[1][0]) if v[0] > 0],
                        "destinos": [municipios[mi] + [round(v, 2)] for mi, v in destinos[pid].most_common(5)],
                        "fonte": fonte}
    em_part = {}
    for pid, d in em_parl.items():
        p = m.parl.get(pid) or {}
        s = p.get("partido")
        if not s:
            continue
        ep = em_part.setdefault(s, {"anos": defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0]), "autores": [], "ano": da_vez, "fonte": fonte})
        tot = [0, 0.0, 0.0, 0.0, 0.0]
        for a, *v in d["anos"]:
            for i, x in enumerate(v):
                ep["anos"][a][i] += x
                tot[i] += x
        ep["autores"].append({"id": pid, "nome": p.get("nome"), "casa": p.get("casa"), "uf": p.get("uf"), "em_exercicio": p.get("em_exercicio"),
                              "n": tot[0], "empenhado": round(tot[1], 2), "pago": round(tot[3] + tot[4], 2)})
    for s, ep in em_part.items():
        ep["anos"] = [[a] + [round(x, 2) if isinstance(x, float) else x for x in v] for a, v in sorted(ep["anos"].items())]
        ep["autores"].sort(key=lambda x: -x["empenhado"])
        ep["n_autores"] = len(ep["autores"])
        ep["autores"] = ep["autores"][:20]
    return {"parl": em_parl, "partido": em_part, "hoje": (resumo_novos and {**resumo_novos, "fonte": fonte}) or {"fonte": fonte, "sem_comparacao": True},
            "sem_ligacao": sem_ligacao, "n_linhas": sum(len(x) for x in por_ano.values()), "n_autores": len(autores),
            "municipios": municipios, "autores": autores, "tipo_i": tipo_i, "funcao_i": funcao_i, "anos_detalhe": anos_det, "ano": da_vez,
            # [quem mandou, ano, emendas, empenhado, já pago]: o total oficial de cada ano, para os cortes que saem das notas de empenho
            "grupos": grupos,
            # emenda → autor, para o corte por município (recortes/municipios.py)
            "autor_da_emenda": {c: chave_autor[(cod, nome, ano, tipo)] for c, cod, nome, ano, tipo in q(
                "select distinct codigo, cod_autor, autor, ano, tipo from e where ano >= 2019 and codigo is not null")}}
