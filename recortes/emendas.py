"""Recortes da área Emendas (arquivo do Portal da Transparência, em dados/base/emendas).

Grava em recortes/emendas/:
  painel.json        dicionários (tipos, áreas, autores, municípios), série anual de 2014 em diante por tipo,
                     resumo dos pagamentos novos e autores sem ligação
  ano-<ano>.json     uma linha por emenda, ação e localidade do orçamento, de 2023 em diante (filtros e cortes da página)
  mun-<ano>.json     pago a favorecidos de cada município, por emenda (corte por município)
  novos.json         o que mudou de um arquivo do Portal para o seguinte nos últimos 30 dias
  autor/<código>.json  ficha de cada emenda do autor: ação, valores, convênios, parcerias, favorecidos, plano de trabalho

Devolve os resumos que entram na ficha do parlamentar, na do partido e na Hoje.
Nada aqui cruza emenda com voto (decisão do plano de 03/12/2026).
"""
import datetime as dt
import os
import re
from collections import Counter, defaultdict

import duckdb

from tratamento.emendas import ESTADOS, TIPOS, UF_IBGE, UF_NOME, Autores, norm, separar_ex, sem_acento, titulo

DESDE = 2023                      # detalhe (linhas, fichas, cortes) a partir deste ano; antes, só a série anual
BANCOS = ("00000000", "00360305")  # Banco do Brasil e Caixa: recebem para repassar (convênios e contratos de repasse)
DIAS_NOVOS = 30
LIMITE_LISTA = 5                  # convênios, parcerias, favorecidos e planos por emenda na ficha: os maiores; o resto é contado e somado
TEXTO = 160                       # objeto do convênio, da parceria e do plano de trabalho, em letras
MINUSCULAS = {"de", "da", "do", "das", "dos", "e", "d'"}


def nome_proprio(s):
    """"SÃO JOÃO DEL-REI" -> "São João del-Rei" (nome de município da fonte, em maiúsculas)."""
    if not s:
        return s
    out = []
    for i, p in enumerate(str(s).lower().split()):
        partes = p.split("-")
        partes = [x if (x in MINUSCULAS and (i or j)) else x[:1].upper() + x[1:] for j, x in enumerate(partes)]
        out.append("-".join(partes))
    return " ".join(out)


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
                prep = (re.match(r"^BANCADA\s+(DO|DA|DE|DOS|DAS)\s", sem_acento(nome or "").upper()) or [None, "DE"])[1].lower()
                autores.append({"k": k, "n": f"Bancada {prep} {ESTADOS[uf]}" if uf else titulo(nome or "Bancada"),
                                "pid": None, "casa": None, "partido": None, "uf": uf, "t": "bancada", "ex": None, "cods": []})
        elif tid == "comissao":
            k = f"c:{cod}"
            if k not in idx_autor:
                idx_autor[k] = len(autores)
                autores.append({"k": k, "n": titulo(nome or "Comissão"), "pid": None, "casa": None, "partido": None, "uf": None,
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
            autores[idx_autor[f"c:{cod}"]]["n"] = titulo(nome)

    tipos = list(TIPOS)
    tipo_i = {t: i for i, t in enumerate(tipos)}
    funcoes = [f for (f,) in q("select distinct coalesce(funcao, 'Sem informação') from e where ano >= 2019 order by 1")]
    funcao_i = {f: i for i, f in enumerate(funcoes)}

    # ---------------------------------------------------------------- série anual (todos os anos do arquivo)
    serie = [[a, tipo_i.get(t, -1), n, nc, _r(em), _r(li), _r(pa), _r(rp)] for a, t, n, nc, em, li, pa, rp in q(
        """select ano, tipo, count(*), count(distinct codigo), sum(empenhado), sum(liquidado), sum(pago), sum(rap_pago)
           from e group by 1, 2 order by 1, 2""")]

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
        for ano, ls in pares.items():
            gravar(saida, f"emendas/mun-{ano}.json", {"ano": ano, "pares": ls})

    # ---------------------------------------------------------------- fichas das emendas, por código de autor
    detalhe = defaultdict(list)
    for r in con.execute(f"""select codigo, ano, numero, tipo, cod_autor, autor, apoiador, localidade, municipio, ibge_mun, ibge_uf,
                                    funcao, subfuncao, cod_programa, programa, cod_acao, acao, po,
                                    empenhado, liquidado, pago, rap_inscrito, rap_cancelado, rap_pago
                             from e where ano >= {DESDE} and codigo is not null order by codigo""").fetchall():
        (codigo, ano, numero, tipo, cod, nome, apoiador, localidade, municipio, ibge_mun, ibge_uf, funcao, subfuncao, cprog, prog,
         cacao, acao, po, em, li, pa, ri, rc, rp) = r
        ai = chave_autor[(cod, nome, ano, tipo)]
        loc, uf = _loc(ibge_mun, ibge_uf, localidade)
        detalhe[codigo[4:8]].append({
            "codigo": codigo, "ano": ano, "numero": numero, "tipo": tipo_i.get(tipo, -1), "autor": ai, "apoiador": apoiador,
            "localidade": nome_proprio(municipio) if ibge_mun else localidade, "loc": loc, "uf": uf,
            "funcao": funcao, "subfuncao": subfuncao, "programa": f"{cprog} · {titulo(prog)}" if cprog else None,
            "acao": f"{cacao} · {acao}" if cacao else None, "po": po,
            "valores": [_r(em), _r(li), _r(pa), _r(ri), _r(rc), _r(rp)]})
    extras = {}
    def por_codigo(sql, ordem, textos=()):
        """{código: {"i": [linhas como listas, as LIMITE_LISTA de maior valor], "n": quantas, "t": soma}}"""
        out = defaultdict(list)
        cont = Counter()
        soma = defaultdict(float)
        for row in con.execute(sql).fetchall():
            c = row[0]
            cont[c] += 1
            soma[c] += float(row[ordem] or 0)
            if len(out[c]) < LIMITE_LISTA:
                lin = list(row[1:])
                for i in textos:
                    if lin[i - 1] and len(lin[i - 1]) > TEXTO:
                        lin[i - 1] = lin[i - 1][:TEXTO - 1].rstrip() + "…"
                lin[ordem - 1] = _r(lin[ordem - 1])
                out[c].append(lin)
        return {c: {"i": v, "n": cont[c], "t": _r(soma[c])} for c, v in out.items()}
    filtro = f"try_cast(substr(codigo, 1, 4) as integer) >= {DESDE}"
    if os.path.exists(os.path.join(base, "convenios.parquet")):
        # [número, convenente, objeto, localidade, data de publicação, valor]
        extras["convenios"] = por_codigo(f"""select codigo, numero, convenente, objeto, localidade, data_publicacao, valor
            from read_parquet('{base}/convenios.parquet') where {filtro} order by codigo, valor desc""", 6, (3,))
    if os.path.exists(os.path.join(base, "parcerias.parquet")):
        # [parceria, beneficiário, UF, município, objeto, situação, valor]
        extras["parcerias"] = por_codigo(f"""select codigo, parceria, beneficiario, uf, municipio, objeto, situacao, valor
            from read_parquet('{base}/parcerias.parquet') where {filtro} order by codigo, valor desc""", 7, (5,))
    if os.path.exists(os.path.join(base, "plano_te.parquet")):
        # [beneficiário, UF, objeto, situação do plano de ação, plano de ação, valor]
        extras["plano"] = por_codigo(f"""select codigo, beneficiario, uf, objeto, situacao, plano_acao, valor
            from read_parquet('{base}/plano_te.parquet') where {filtro} order by codigo, valor desc""", 6, (3,))
    if tem_fav:
        # [favorecido, natureza jurídica, UF, município, primeiro mês, último mês, valor]
        extras["favorecidos"] = por_codigo(f"""select codigo, favorecido, natureza, uf, municipio, min(ano_mes), max(ano_mes), sum(valor) v
            from f where {filtro} group by codigo, favorecido, natureza, uf, municipio order by codigo, v desc""", 7)
    movs = defaultdict(list)
    tem_mov = os.path.exists(os.path.join(base, "movimentos.parquet"))
    if tem_mov:
        for data, codigo, de, dp in q(f"""select data_arquivo, codigo, d_empenhado, d_pago from read_parquet('{base}/movimentos.parquet')
                                          where codigo is not null order by data_arquivo desc"""):
            movs[codigo].append([data, _r(de), _r(dp)])
    for cod, ls in detalhe.items():
        cods = {x["codigo"] for x in ls}
        ficha = {"cod_autor": cod, "emendas": ls,
                 "autores": {str(x["autor"]): autores[x["autor"]] for x in ls},
                 "movimentos": {c: movs[c] for c in cods if c in movs}}
        for k, d in extras.items():
            ficha[k] = {c: d[c] for c in cods if c in d}
        gravar(saida, f"emendas/autor/{cod}.json", ficha)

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
            d0 = arquivos[0][0]
            ult = sorted([x for x in novos if x[0] == d0 and x[9] > 0], key=lambda x: -x[9])
            resumo_novos = {"data_arquivo": d0, "data_anterior": arquivos[0][1], "n": arquivos[0][2], "d_empenhado": arquivos[0][3],
                            "d_pago": arquivos[0][4], "n_pagas": len(ult),
                            "top": [{"codigo": x[1], "autor": (autores[x[4]]["n"] if x[4] is not None else x[5]),
                                     "pid": autores[x[4]]["pid"] if x[4] is not None else None,
                                     "destino": (mun_ibge.get(x[6]) or [None])[0] if x[6] and x[6].isdigit() else (x[7] or None),
                                     "d_pago": x[9]} for x in ult[:5]]}
    gravar(saida, "emendas/novos.json", {"arquivos": arquivos, "itens": novos, "dias": DIAS_NOVOS, "fonte": fonte})

    # ---------------------------------------------------------------- painel.json
    gravar(saida, "emendas/painel.json", {
        "fonte": fonte, "anos": anos, "anos_detalhe": anos_det, "desde": DESDE,
        "tipos": [[TIPOS[t][0], TIPOS[t][1], t] for t in tipos], "funcoes": funcoes,
        "autores": [{k: v for k, v in a.items() if k != "k"} | {"id": a["k"]} for a in autores],
        "mun_ibge": mun_ibge, "municipios": municipios,
        "fora_municipio": [[a, k, _r(v)] for (a, k), v in sorted(fora_mun.items())],
        "serie": serie, "novos": resumo_novos, "sem_ligacao": sem_ligacao,
        "arquivo_modificado_em": coleta.get("arquivo_modificado_em")})

    # ---------------------------------------------------------------- resumos para fichas, partido e Hoje
    por_parl = defaultdict(lambda: defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0]))
    cods_parl = defaultdict(set)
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
                        "cods": sorted(cods_parl[pid]),
                        "destinos": [municipios[mi] + [round(v, 2)] for mi, v in destinos[pid].most_common(5)],
                        "fonte": fonte}
    em_part = {}
    for pid, d in em_parl.items():
        p = m.parl.get(pid) or {}
        s = p.get("partido")
        if not s:
            continue
        ep = em_part.setdefault(s, {"anos": defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0]), "autores": [], "fonte": fonte})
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
            "n_fichas": len(detalhe), "municipios": municipios}
