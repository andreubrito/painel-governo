"""Recortes da área Municípios: o ponto em que parlamentares, emendas e repasses se encontram.

Grava em recortes/:
  municipios.json            uma linha por município (lista com filtros) e uma por estado
  municipio/<ibge>.json      a ficha: dados gerais, repasses, emendas, programas federais e eleições
  estado/<UF>.json           a ficha do estado
  emendas/mun-<ano>.json     emendas do ano por município de aplicação, autor, tipo e área
  parlamentar_mun/<pid>.json os municípios de cada parlamentar: votos de 2026 e emendas
  busca_municipios.json      municípios e estados do índice de busca
  mapa/                      o desenho de cada estado e do país (recortes/mapas.py)

Devolve o que entra na ficha do parlamentar, na do partido e na Hoje.

Regras (CLAUDE.md e decisões do André de 22/12/2026):
- emendas já pagas estão dentro dos repasses: os dois números nunca são somados;
- o que a fonte não liga a um município aparece com esse nome, nunca some;
- votos e emendas ficam lado a lado, só em números: nenhum índice nem ordem que misture os dois;
- o prefeito da eleição é "eleito em <data>"; quem está no cargo hoje vem à parte (campo `no_cargo`, de recortes/prefeitos.py), com
  fonte e data, ou "a confirmar";
- conta bancária, contato e nome de pessoa física não entram.
"""
import datetime as dt
import json
import os
import unicodedata
from collections import Counter, defaultdict

from recortes import fotos_prefeitos, mapas, prefeitos
from recortes.emendas import nome_proprio
from tratamento.acentos import Acentos, siglas
from tratamento.modelo import chave_busca
from tratamento.municipios import BLOCOS, CAPITAIS, DESTINO_SQL, Municipios, bloco_da_acao, ligar_candidatos, nome_acao, partido

CARGOS = {1: "presidente", 3: "governador", 5: "senador", 6: "deputado"}
N_DEPUTADOS = 25        # candidatos a deputado federal mais votados na ficha do município
N_EMPENHOS = 30         # últimos empenhos de emenda na ficha
N_ACOES = 40            # ações do orçamento na tabela de repasses
N_LISTA = 60            # empreendimentos e propostas de programa na ficha
DIAS_HOJE = 7


def _r(x):
    return round(float(x or 0), 2)


def _i(x):
    return int(round(float(x or 0)))


def nome_urna(s):
    """Nome de urna da fonte, em maiúsculas: "PROF. JOÃO DA SAÚDE" → "Prof. João da Saúde"; "JHC" fica como está.
    Acento que falta no registro do TSE não é posto: é o nome da pessoa."""
    return siglas(nome_proprio(s)) if s and s.isupper() else s


class _Gerador:
    def __init__(self, m, saida, gravar, fonte, emendas, metas):
        self.m, self.saida, self.gravar, self.fonte, self.em, self.metas = m, saida, gravar, fonte, emendas or {}, metas
        self.T = Municipios(m.base)
        self.con = self.T.con
        self.q = lambda s: self.con.execute(s).fetchall()
        self.base = m.base
        self.ac = Acentos(m.base)
        self.f = {i: {} for i in self.T.lista}          # partes de cada ficha de município
        self.e = {uf: {} for uf in self.T.ufs}          # partes de cada ficha de estado
        self.lin = {i: {} for i in self.T.lista}        # números da lista
        self.nac = {}
        self.tem = {k: self.T.tem(k) for k in ("transferencias", "empenhos", "eleicoes", "bolsa_familia", "mcmv", "mais_medicos", "novo_pac")}
        self.resumo = {k: (metas.get(k) or {}).get("resumo") or {} for k in self.tem}
        self.ano = m.hoje.year
        self.tem_mapa = False

    # ------------------------------------------------------------------ dados gerais
    def gerais(self):
        r = (self.metas.get("municipios") or {}).get("resumo") or {}
        self.anos_ibge = {"pop": r.get("ano_populacao"), "pib": r.get("ano_pib"), "censo": r.get("ano_censo")}
        por_uf = defaultdict(list)
        for i, x in self.T.lista.items():
            por_uf[x["uf"]].append((x["pop"] or 0, i))
        pos = {}
        for uf, ls in por_uf.items():
            for n, (_, i) in enumerate(sorted(ls, reverse=True), 1):
                pos[i] = [n, len(ls)]
        for i, x in self.T.lista.items():
            self.f[i].update({"id": i, "nome": x["nome"], "uf": x["uf"], "uf_nome": x["uf_nome"], "regiao": x["regiao"], "imediata": x["imediata"],
                              "intermediaria": x["intermediaria"], "capital": i in CAPITAIS, "pop": x["pop"], "censo": x["censo"], "area": x["area"],
                              "densidade": x["densidade"], "pib": x["pib"], "pib_uf": x["pib_part_uf"], "pos_pop": pos[i]})
        for uf, x in self.T.ufs.items():
            self.e[uf].update({"uf": uf, "nome": x["nome"], "regiao": x["regiao"], "pop": x["pop"], "censo": x.get("censo"), "area": x.get("area"), "pib": x.get("pib"),
                               "n_municipios": len(por_uf[uf])})

    # ------------------------------------------------------------------ repasses
    def repasses(self):
        if not self.tem["transferencias"]:
            return
        con, q = self.con, self.q
        arq = os.path.join(self.base, "transferencias")
        con.execute(f"""create table t as
            select cast(regexp_extract(filename, '(\\d{{6}})\\.parquet', 1) as integer) as mes, {DESTINO_SQL} as destino, siafi, uf, tipo, acao, funcao,
                   any_value(nome_acao) as nome_acao, sum(valor) as valor
            from read_parquet('{arq}/2*.parquet', filename = true) group by all""")
        acoes = {}
        for tipo, acao, funcao, nome, _ in q("select tipo, acao, arg_max(funcao, valor), arg_max(nome_acao, mes), sum(valor) from t group by 1, 2"):
            acoes[(tipo, acao)] = (bloco_da_acao(tipo, acao, funcao), self.ac.texto(nome_acao(acao, nome)))
        con.execute("create table ac(tipo varchar, acao varchar, bloco varchar, nome varchar)")
        con.executemany("insert into ac values (?, ?, ?, ?)", [(t, a, b, n) for (t, a), (b, n) in acoes.items()])
        con.execute("""create table tm as select c.ibge, m.uf, t.mes, t.mes // 100 as ano, ac.bloco, ac.nome, t.tipo like 'Constitucionais%' as const, sum(t.valor) as valor
                       from t join cod c using (siafi) join mun m using (ibge) join ac using (tipo, acao) where t.destino = 'M' group by all""")
        con.execute("""create table te as select t.uf, t.mes, t.mes // 100 as ano, ac.bloco, ac.nome, t.tipo like 'Constitucionais%' as const, sum(t.valor) as valor
                       from t join ac using (tipo, acao) where t.destino = 'E' group by all""")
        meses = [x for (x,) in q("select distinct mes from t order by 1")]
        self.meses = meses
        self.anos = sorted({x // 100 for x in meses})
        # O Portal publica o FPM e o Fundeb do mês com atraso: o mês corrente e, às vezes, o anterior ficam incompletos.
        # Um mês só conta como completo com o FPM presente e o Fundeb perto do habitual (metade da média do ano anterior).
        ref_mes = dict(q("select mes, sum(valor) filter (bloco = 'fundeb') from t join ac using (tipo, acao) group by 1"))
        fpm_mes = {x for x, v in q("select mes, sum(valor) filter (bloco = 'fpm') from t join ac using (tipo, acao) group by 1") if v}
        corrente = self.m.hoje.year * 100 + self.m.hoje.month
        habitual = sorted(ref_mes[x] or 0 for x in meses[-15:-2]) if len(meses) > 15 else [0]
        habitual = habitual[len(habitual) // 2]
        self.incompletos = [x for x in meses[-4:] if x >= corrente or x not in fpm_mes or (ref_mes.get(x) or 0) < habitual / 2]
        # o último ano com os 12 meses completos serve de base para comparar municípios
        self.ano_cheio = max([a for a in self.anos if all(a * 100 + k in meses and a * 100 + k not in self.incompletos for k in range(1, 13))] or [self.anos[-1]])
        nb = {b: k for k, (b, _) in enumerate(BLOCOS)}
        ia = {a: k for k, a in enumerate(self.anos)}
        im = {x: k for k, x in enumerate(meses)}

        def monta(tabela, chave, alvo, campo):
            blocos, linhas, serie = defaultdict(dict), defaultdict(dict), {}
            for k, ano, b, v in q(f"select {chave}, ano, bloco, sum(valor) from {tabela} group by all"):
                blocos[k].setdefault(b, [0] * len(self.anos))[ia[ano]] = _i(v)
            for k, ano, b, nome, v in q(f"select {chave}, ano, bloco, nome, sum(valor) from {tabela} group by all"):
                linhas[k].setdefault((b, nome), [0] * len(self.anos))[ia[ano]] = _i(v)
            for k, mes, c, v in q(f"select {chave}, mes, const, sum(valor) from {tabela} group by all"):
                serie.setdefault(k, [[0, 0] for _ in meses])[im[mes]][0 if c else 1] = _i(v)
            for k, bs in blocos.items():
                if k not in alvo:
                    continue
                ls = sorted(linhas[k].items(), key=lambda x: -sum(x[1]))
                alvo[k][campo] = {"blocos": [[b, bs[b]] for b in sorted(bs, key=nb.get)],
                                  "acoes": [[n, b, vs] for (b, n), vs in ls[:N_ACOES]], "n_acoes": len(ls),
                                  "meses": serie[k], "total": [sum(v[j] for v in bs.values()) for j in range(len(self.anos))]}
        monta("tm", "ibge", self.f, "rep")
        monta("te", "uf", self.e, "rep")
        monta("tm", "uf", self.e, "rep_mun")
        # recebedores com sede no município que não são a administração municipal: à parte, sem somar
        for i, ano, v in q("""select c.ibge, t.mes // 100, sum(t.valor) from t join cod c using (siafi) where t.destino = 'O' group by all"""):
            self.f[i].setdefault("rep_outros", [0] * len(self.anos))[ia[ano]] = _i(v)
        for i, ano, v in q("select ibge, ano, sum(valor) from tm group by all"):
            if ano == self.ano_cheio:
                self.lin[i]["rep"] = _i(v)
            if ano == self.ano:
                self.lin[i]["rep_ano"] = _i(v)
        self.nac["repasses"] = {"anos": self.anos, "por_destino": [[a, d, _r(v)] for a, d, v in q("select mes // 100, destino, sum(valor) from t group by all order by 1, 2")]}
        # o último mês fechado, para a Hoje
        fechados = [x for x in meses if x not in self.incompletos]
        if fechados:
            u = fechados[-1]
            self.nac["mes"] = {"mes": u, "total": _r(q(f"select sum(valor) from tm where mes = {u}")[0][0]), "fpm": _r(q(f"select sum(valor) from tm where mes = {u} and bloco = 'fpm'")[0][0])}

    # ------------------------------------------------------------------ emendas por município
    def emendas(self):
        self.emp_parl = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))    # pid → ibge → [empenhado, pago]
        self.emp_parl_sem = defaultdict(lambda: [0.0, 0.0])
        self.em_mun_pid = defaultdict(dict)
        if not self.tem["empenhos"] or not self.em.get("autores"):
            return
        con, q = self.con, self.q
        con.execute(f"create view d0 as select * from read_parquet('{self.base}/empenhos/2*.parquet')")
        autores = self.em["autores"]
        da_emenda = self.em["autor_da_emenda"]
        con.execute("create table ae(codigo varchar, ai integer)")
        con.execute("insert into ae select unnest($1::varchar[]), unnest($2::integer[])", [list(da_emenda), list(da_emenda.values())])
        # município que não existe na lista do IBGE vira "sem município identificado"
        con.execute("""create table d as select d0.* replace (m.ibge as ibge), ae.ai, year(d0.data) as ano
                       from d0 left join mun m on m.ibge = d0.ibge left join ae using (codigo)""")
        nomes_livres = {}     # emendas antigas, sem autor na área Emendas: fica o nome da fonte

        def autor(ai, nome, tipo):
            """[nome, pid, tipo, partido, uf]"""
            if ai is not None:
                a = autores[ai]
                return a["n"], a["pid"], a["t"], a["partido"], a["uf"]
            if nome not in nomes_livres:
                nomes_livres[nome] = nome_proprio(nome) if nome else "Autor não informado"
            return nomes_livres[nome], None, "outro", None, None
        ate = q("select max(data) from d")[0][0]
        self.emendas_ate = ate.isoformat()
        anos = [a for (a,) in q("select distinct ano from d order by 1")]
        self.anos_em = anos
        for i, ano, em, pg, n in q("select ibge, ano, sum(empenhado), sum(pago), count(*) filter (fase = 'emp' and empenhado > 0) from d where ibge is not null group by all order by 1, 2"):
            x = self.f[i].setdefault("em", {"anos": [], "autores": [], "ult": [], "areas": []})
            x["anos"].append([ano, _r(em), _r(pg), n])
            if ano == self.ano:
                self.lin[i]["emp_ano"] = _r(em)
            self.lin[i]["emp"] = _r(self.lin[i].get("emp", 0) + float(em or 0))
        por_autor = defaultdict(lambda: [0.0, 0.0, 0.0, 0])
        pos_autor = defaultdict(dict)      # ibge → autor → posição em "autores"
        for i, ai, nome, tipo, ano, em, pg, n in q("""select ibge, ai, case when ai is null then autor end, case when ai is null then tipo end, ano,
                                                      sum(empenhado), sum(pago), count(*) filter (fase = 'emp' and empenhado > 0) from d where ibge is not null group by all"""):
            a = autor(ai, nome, tipo)
            x = por_autor[(i, a)]
            x[0] += float(em or 0)
            x[1] += float(pg or 0)
            x[2] += float(em or 0) if ano == self.ano else 0
            x[3] += n
            if a[1]:
                y = self.emp_parl[a[1]][i]
                y[0] += float(em or 0)
                y[1] += float(pg or 0)
        for (i, a), v in sorted(por_autor.items(), key=lambda x: (-x[1][0], -x[1][1])):
            pos_autor[i][a] = len(self.f[i]["em"]["autores"])
            self.f[i]["em"]["autores"].append(list(a) + [_r(v[0]), _r(v[1]), _r(v[2]), v[3]])
            if a[1]:
                self.em_mun_pid[i][a[1]] = [_r(v[0]), _r(v[1])]
        for i, func, em in q("select ibge, coalesce(funcao, 'Sem informação'), sum(empenhado) from d where ibge is not null group by all having sum(empenhado) > 0 order by 3 desc"):
            self.f[i]["em"]["areas"].append([func, _r(em)])
        for i, data, ai, nome, tipo, codigo, func, acao, fav, doc, v in q(f"""
                select ibge, data, ai, autor, tipo, codigo, funcao, acao, favorecido, documento, empenhado from d
                where ibge is not null and fase = 'emp' and empenhado > 0
                qualify row_number() over (partition by ibge order by data desc, empenhado desc, documento) <= {N_EMPENHOS} order by ibge, data desc, empenhado desc"""):
            a = autor(ai, nome, tipo)
            self.f[i]["em"]["ult"].append([data.isoformat(), pos_autor[i][a], codigo, func, self.ac.texto(nome_acao(None, acao)), self.ac.nome(nome_proprio(fav)), doc, _r(v)])
        # estados: com e sem município identificado
        for uf, ano, com, em, pg in q("""select coalesce(m.uf, d.uf) as u, d.ano, d.ibge is not null, sum(empenhado), sum(pago)
                                         from d left join mun m on m.ibge = d.ibge where coalesce(m.uf, d.uf) is not null group by all order by 1, 2"""):
            if uf in self.e:
                x = self.e[uf].setdefault("em", {"anos": {}, "muns": []})["anos"].setdefault(ano, [0.0, 0.0, 0.0, 0.0])
                x[0 if com else 2] = _r(em)
                x[1 if com else 3] = _r(pg)
        for uf, i, em, pg, n in q(f"""select m.uf, d.ibge, sum(empenhado), sum(pago), count(distinct codigo) from d join mun m on m.ibge = d.ibge
                                      where d.ano = {self.ano} group by 1, 2 having sum(empenhado) > 0
                                      qualify row_number() over (partition by m.uf order by sum(empenhado) desc) <= 15 order by 1, 3 desc"""):
            self.e[uf]["em"]["muns"].append([i, self.T.lista[i]["nome"], _r(em), _r(pg), n])
        for x in self.e.values():
            if x.get("em"):
                x["em"]["anos"] = [[a] + v for a, v in sorted(x["em"]["anos"].items())]
        # o que cada parlamentar empenhou sem município identificado
        for ai, em, pg in q("select ai, sum(empenhado), sum(pago) from d where ibge is null and ai is not null group by 1"):
            if autores[ai]["pid"]:
                y = self.emp_parl_sem[autores[ai]["pid"]]
                y[0] += float(em or 0)
                y[1] += float(pg or 0)
        # página Emendas, corte por município: por ano da emenda, como os outros cortes
        tipo_i, funcao_i = self.em["tipo_i"], self.em["funcao_i"]
        self.sem_mun = []
        for ano in self.em["anos_detalhe"]:
            ls = [[i, ai, tipo_i.get(t, -1), funcao_i.get(fu, -1), uf, n, _r(em), _r(pg)] for i, ai, t, fu, uf, n, em, pg in q(
                f"""select d.ibge, ai, tipo, coalesce(funcao, 'Sem informação'), coalesce(m.uf, d.uf), count(distinct codigo), sum(empenhado), sum(pago)
                    from d left join mun m on m.ibge = d.ibge where ano_emenda = {ano} and ai is not null group by all order by 1, 2""")]
            self.gravar(self.saida, f"emendas/mun-{ano}.json", {"ano": ano, "ate": self.emendas_ate, "linhas": ls, "fonte": self.fonte("empenhos")})
            tot, sem = sum(x[6] for x in ls), sum(x[6] for x in ls if not x[0])
            self.sem_mun.append([ano, _r(tot), _r(sem)])
        # Hoje: empenhos dos últimos dias do arquivo
        de = ate - dt.timedelta(days=DIAS_HOJE - 1)
        n, nm, com, sem = q(f"""select count(*), count(distinct ibge), sum(empenhado) filter (ibge is not null), sum(empenhado) filter (ibge is null)
                                from d where fase = 'emp' and empenhado > 0 and data >= '{de}'""")[0]
        top = [[i, self.T.lista[i]["nome"], self.T.lista[i]["uf"], _r(v), k] for i, v, k in q(
            f"""select ibge, sum(empenhado), count(distinct codigo) from d where fase = 'emp' and data >= '{de}' and ibge is not null
                group by 1 having sum(empenhado) > 0 order by 2 desc, 1 limit 8""")]
        self.nac["empenhos"] = {"de": de.isoformat(), "ate": self.emendas_ate, "n": n, "municipios": nm, "com": _r(com), "sem": _r(sem), "top": top}

    # ------------------------------------------------------------------ programas federais
    def programas(self):
        q = self.q
        if self.tem["bolsa_familia"]:
            arq = f"read_parquet('{self.base}/bolsa_familia/bolsa_familia.parquet')"
            meses = [x for (x,) in q(f"select distinct mes from {arq} order by 1")]
            im, u = {x: k for k, x in enumerate(meses)}, meses[-1]
            self.meses_bf = meses
            ser = {}
            for i, mes, fam, pes, val, cad in q(f"select m.ibge, b.mes, b.familias, b.pessoas, b.valor, b.cadunico from {arq} b join mun m using (ibge6)"):
                s = ser.setdefault(i, {"fam": [None] * len(meses), "val": [None] * len(meses)})
                s["fam"][im[mes]], s["val"][im[mes]] = fam, _i(val)
                if mes == u:
                    s.update({"familias": fam, "pessoas": pes, "valor": _r(val), "cadunico": cad})
                    self.lin[i]["bf"] = fam
            for i, s in ser.items():
                self.f[i].setdefault("prog", {})["bf"] = s
            for uf, fam, pes, val, cad in q(f"select m.uf, sum(familias)::bigint, sum(pessoas)::bigint, sum(valor), sum(cadunico)::bigint from {arq} b join mun m using (ibge6) where mes = {u} group by 1"):
                self.e[uf].setdefault("prog", {})["bf"] = {"familias": fam, "pessoas": pes, "valor": _r(val), "cadunico": cad}
        if self.tem["mcmv"]:
            ogu, fgts = (f"read_parquet('{self.base}/mcmv/{x}.parquet')" for x in ("ogu", "fgts"))
            campos = "count(*), sum(uh)::bigint, sum(entregues)::bigint, sum(vigentes)::bigint, sum(contratado), sum(desembolsado)"
            chave = lambda r: {"n": r[0], "uh": r[1], "entregues": r[2], "vigentes": r[3], "contratado": _r(r[4]), "desembolsado": _r(r[5])}
            for i, *r in q(f"select m.ibge, {campos} from {ogu} o join mun m using (ibge6) group by 1"):
                self.f[i].setdefault("prog", {}).setdefault("mcmv", {"lista": [], "fgts": []})["ogu"] = chave(r)
                self.lin[i]["mcmv"] = r[1]
            for uf, *r in q(f"select m.uf, {campos} from {ogu} o join mun m using (ibge6) group by 1"):
                self.e[uf].setdefault("prog", {}).setdefault("mcmv", {})["ogu"] = chave(r)
            for i, nome, mod, sit, uh, ent, val, ass in q(f"""select m.ibge, nome, modalidade, situacao, uh, entregues, contratado, assinatura from {ogu} o join mun m using (ibge6)
                    qualify row_number() over (partition by m.ibge order by assinatura desc nulls last, uh desc, nome) <= {N_LISTA} order by 1, assinatura desc nulls last, uh desc"""):
                self.f[i]["prog"]["mcmv"]["lista"].append([self.ac.nome(nome_proprio(nome) if nome and nome.isupper() else nome), mod, (sit or "").capitalize() or None, uh, ent, _r(val), ass.isoformat() if ass else None])
            for i, ano, uh, fin, sub in q(f"select m.ibge, ano, sum(uh)::bigint, sum(financiamento), sum(subsidio) from {fgts} o join mun m using (ibge6) where ano >= 2019 group by 1, 2 order by 1, 2"):
                self.f[i].setdefault("prog", {}).setdefault("mcmv", {"lista": [], "fgts": []})["fgts"].append([ano, uh, _r(fin), _r(sub)])
            for uf, ano, uh, fin, sub in q(f"select m.uf, ano, sum(uh)::bigint, sum(financiamento), sum(subsidio) from {fgts} o join mun m using (ibge6) where ano >= 2019 group by 1, 2 order by 1, 2"):
                self.e[uf].setdefault("prog", {}).setdefault("mcmv", {}).setdefault("fgts", []).append([ano, uh, _r(fin), _r(sub)])
        if self.tem["mais_medicos"]:
            arq = f"read_parquet('{self.base}/mais_medicos/mais_medicos.parquet')"
            for i, v, o in q(f"select m.ibge, sum(vagas)::integer, sum(ocupadas)::integer from {arq} b join mun m on m.ibge6 = b.codigo where nivel = 'MUNICIPAL' group by 1"):
                self.f[i].setdefault("prog", {})["mm"] = [v, o]
                self.lin[i]["mm"] = o
            for uf, nivel, v, o in q(f"select uf, nivel, sum(vagas)::integer, sum(ocupadas)::integer from {arq} group by 1, 2"):
                if uf in self.e:
                    self.e[uf].setdefault("prog", {}).setdefault("mm", {})[nivel] = [v, o]
        from recortes.gerar import curto, limpo        # aqui dentro: gerar.py também importa este módulo
        self.pac_ok = self.tem["novo_pac"] and bool(self.resumo["novo_pac"].get("completa")) and not self.resumo["novo_pac"].get("proponentes_pendentes")
        if self.pac_ok:
            arq = f"read_parquet('{self.base}/novo_pac/novo_pac.parquet')"
            for i, n, v in q(f"select cast(ibge as varchar), count(*), sum(valor) from {arq} where municipal group by 1"):
                if i in self.f:
                    self.f[i].setdefault("prog", {})["pac"] = {"n": n, "valor": _r(v), "lista": []}
                    self.lin[i]["pac"] = n
            for i, numero, prog, org, obj, v, data in q(f"""select cast(ibge as varchar), numero, programa, orgao, objeto, valor, selecionada from {arq} where municipal
                    qualify row_number() over (partition by ibge order by valor desc, id) <= {N_LISTA} order by 1, valor desc, id"""):
                if i in self.f:
                    obj = curto(unicodedata.normalize("NFC", limpo(obj)), 170)
                    self.f[i]["prog"]["pac"]["lista"].append([numero, prog, self.ac.nome(nome_proprio(org)), obj, _r(v), data])
            for uf, mun, n, v in q(f"select uf, municipal, count(*), sum(valor) from {arq} where uf is not null group by 1, 2"):
                if uf in self.e:
                    self.e[uf].setdefault("prog", {}).setdefault("pac", {})["municipios" if mun else "outros"] = [n, _r(v)]

    # ------------------------------------------------------------------ eleições (resultado oficial do TSE)
    def eleicoes(self):
        self.votos_parl, self.pid_sq = {}, {}
        if not self.tem["eleicoes"]:
            return
        con, q, m = self.con, self.q, self.m
        self.pid_sq = ligar_candidatos(con, self.base, m.parl)
        el = f"read_parquet('{self.base}/eleicoes/eleitos_2024.parquet')"
        genero = "mulher" if "mulher" in [c[0] for c in q(f"describe select * from {el}")] else "null"      # o dado anterior pode não ter a coluna
        # prefeito e vice da eleição mais recente (a suplementar, quando houve); vereadores da eleição de 2024
        for i, cargo, nome, urna, part, data, supl, mulher in q(f"""select m.ibge, cargo, nome, urna, partido, data, suplementar, {genero} from {el} e join mun m using (tse)
                where cargo in (11, 12) qualify data = max(data) over (partition by m.ibge) order by 1, 2"""):
            p = self.f[i].setdefault("prefeito", {})
            if cargo == 11:
                p.update({"nome": nome_proprio(nome), "urna": nome_urna(urna), "partido": partido(part), "data": data.isoformat(), "suplementar": supl, "mulher": mulher})
                self.lin[i]["pref"], self.lin[i]["pref_part"], self.lin[i]["pref_supl"] = nome_urna(urna), partido(part), supl
            else:
                p.update({"vice": nome_proprio(nome), "vice_partido": partido(part), "vice_mulher": mulher})
        # vereadores do mais votado ao menos votado; sem o arquivo dos votos (dado anterior), em ordem alfabética
        ver = os.path.join(self.base, "eleicoes", "vereadores_2024.parquet")
        if os.path.exists(ver):
            for i, total in q(f"select m.ibge, sum(votos)::bigint from read_parquet('{ver}') v join mun m using (tse) group by 1"):
                self.f[i]["vereadores_total"] = total
            linhas = q(f"""select m.ibge, urna, partido, v.votos from {el} e join mun m using (tse) left join read_parquet('{ver}') v using (tse, sq)
                           where cargo = 13 order by 1, v.votos desc nulls last, urna""")
        else:
            linhas = q(f"select m.ibge, urna, partido, null from {el} e join mun m using (tse) where cargo = 13 order by 1, urna")
        for i, urna, part, votos in linhas:
            self.f[i].setdefault("vereadores", []).append([nome_urna(urna), partido(part), votos])
        ca, vo = (f"read_parquet('{self.base}/eleicoes/{x}_2026.parquet')" for x in ("candidatos", "votos"))
        cand = {}
        for sq, cargo, turno, uf, nome, urna, part, sit, votos in q(f"select sq, cargo, turno, uf, nome, urna, partido, situacao, votos::bigint from {ca} order by turno"):
            pid = self.pid_sq.get(sq)
            p = m.parl.get(pid) or {}
            cand[(sq, turno)] = [p.get("nome") or nome_urna(urna), partido(part), pid, 1 if (sit or "").startswith("ELEITO") else 0]
            if pid:
                v = self.votos_parl.setdefault(pid, {"cargo": CARGOS[cargo], "uf": uf, "partido": partido(part)})
                v[f"t{turno}"] = {"votos": votos, "situacao": sit}
        con.execute(f"""create table v26 as select m.ibge, m.uf, v.cargo, v.turno, v.sq, v.votos::bigint as votos, sum(v.votos) over (partition by m.ibge, v.cargo, v.turno)::bigint as total
                        from {vo} v join mun m using (tse)""")

        def bloco(chave, linhas, alvo):
            for k, cargo, turno, sq, votos, total, n in linhas:
                c = cand[(sq, turno)]
                b = alvo[k].setdefault("v26", {}).setdefault(f"{CARGOS[cargo]}{turno if cargo in (1, 3) else ''}", {"total": total, "n": n, "c": []})
                b["c"].append([c[0], c[1], votos, c[2], c[3]])
        bloco("ibge", q(f"""select ibge, cargo, turno, sq, votos, total, count(*) over (partition by ibge, cargo, turno) from v26
                qualify row_number() over (partition by ibge, cargo, turno order by votos desc, sq) <= case cargo when 6 then {N_DEPUTADOS} when 5 then 12 else 6 end
                order by ibge, cargo, turno, votos desc, sq"""), self.f)
        bloco("uf", q(f"""with s as (select uf, cargo, turno, sq, sum(votos)::bigint as votos from v26 group by all),
                               w as (select *, sum(votos) over (partition by uf, cargo, turno)::bigint as total, count(*) over (partition by uf, cargo, turno) as n from s)
                select uf, cargo, turno, sq, votos, total, n from w
                qualify row_number() over (partition by uf, cargo, turno order by votos desc, sq) <= case cargo when 6 then 100 when 5 then 12 else 8 end
                order by uf, cargo, turno, votos desc, sq"""), self.e)
        con.execute("create table ps(sq varchar, pid varchar)")
        con.executemany("insert into ps values (?, ?)", list(self.pid_sq.items()))
        self.votos_mun = defaultdict(dict)       # pid → ibge → [votos, total do cargo no município], 1º turno
        self.mun_votos = defaultdict(dict)       # ibge → pid → [votos, total]
        for pid, i, votos, total in q("select pid, ibge, votos, total from v26 join ps using (sq) where turno = 1"):
            self.votos_mun[pid][i] = [votos, int(total)]
            self.mun_votos[i][pid] = [votos, int(total)]

    # ------------------------------------------------------------------ parlamentar × município, lado a lado
    def lado_a_lado(self):
        m = self.m
        self.parl_mun = {}
        for i in self.f:
            votos, emp = getattr(self, "mun_votos", {}).get(i, {}), self.em_mun_pid.get(i, {})
            # os dez mais votados para o Congresso no município entre os parlamentares do painel, mais todos os que mandaram emenda
            legis = [p for p, v in votos.items() if (self.votos_parl.get(p) or {}).get("cargo") in ("deputado", "senador")]
            escolhidos = set(sorted(legis, key=lambda p: -votos[p][0])[:10]) | set(sorted(emp, key=lambda p: -emp[p][0])[:40])
            ls = []
            for pid in escolhidos:
                p = m.parl.get(pid)
                if not p:
                    continue
                v = votos.get(pid)
                ls.append([pid, p["nome"], p.get("partido"), p.get("uf"), (self.votos_parl.get(pid) or {}).get("cargo"), v[0] if v else None,
                           round(100 * v[0] / v[1], 1) if v and v[1] else None] + (emp.get(pid) or [0, 0]))
            if ls:
                self.f[i]["lado"] = sorted(ls, key=lambda x: chave_busca(x[1]))
        fonte = self.fonte(*[k for k in ("eleicoes", "empenhos") if self.tem[k]]) if (self.tem["eleicoes"] or self.tem["empenhos"]) else None
        for pid in set(self.votos_parl) | set(self.emp_parl):
            if pid not in m.parl:
                continue
            votos, emp = getattr(self, "votos_mun", {}).get(pid, {}), self.emp_parl.get(pid, {})
            ls = [[i] + (votos.get(i) or [None, None]) + [_r(x) for x in (emp.get(i) or [0, 0])] for i in set(votos) | set(emp)]
            ls.sort(key=lambda x: (-(x[1] or 0), -x[3], x[0]))
            sem = self.emp_parl_sem.get(pid, [0, 0])
            self.gravar(self.saida, f"parlamentar_mun/{pid}.json", {
                "id": pid, "votos": self.votos_parl.get(pid), "sem_municipio": [_r(x) for x in sem], "linhas": ls,
                "nomes": {i: [self.T.lista[i]["nome"], self.T.lista[i]["uf"]] for i in {x[0] for x in ls}},
                "ate": getattr(self, "emendas_ate", None), "fonte": fonte})
            self.parl_mun[pid] = {"votos": self.votos_parl.get(pid), "n_votos": len(votos), "n_emendas": sum(1 for v in emp.values() if v[0] > 0)}

    # ------------------------------------------------------------------ quem está no cargo de prefeito
    def no_cargo(self):
        """Prefeito em exercício em cada ficha e na lista. Sem as fontes, a ficha fica só com o eleito, como resultado da eleição."""
        fichas, self.cobertura = prefeitos.gerar(self.m.base, self.m.hoje, self.saida, self.gravar, nome_urna, nome_proprio)
        for i, f in self.f.items():
            n = f["no_cargo"] = fichas.get(i)
            if not n:
                continue
            n["partido"] = partido(n["partido"]) if n["partido"] else None
            self.lin[i].update({
                "cargo_sit": n["situacao"], "cargo": n["nome"], "cargo_part": n["partido"], "cargo_part_atual": 0 if not n["partido_atual"] else 1 if n["partido_url"] else 2,      # 1 = lido em notícia ou ato, 2 = registro do TSE
                "cargo_desde": n["desde"], "cargo_em": n["conferido_em"], "cargo_fontes": ", ".join(x["nome"] for x in n["fontes"]) or None, "cargo_grau": n["grau"], "cargo_motivo": n["motivo"]})

    # ------------------------------------------------------------------ mapas e fotos
    def desenhos(self):
        """Contorno de cada município, mapa de cada estado e as fotos de prefeitos e governadores. Uma falha aqui não tira a ficha do ar."""
        try:
            self._mapas()
        except Exception as e:                                    # sem mapa a página abre com o resto
            print(f"  aviso: mapas não desenhados: {type(e).__name__}: {e}")
        try:
            self._fotos()
        except Exception as e:
            print(f"  aviso: fotos de prefeitos e governadores fora desta rodada: {type(e).__name__}: {e}")

    def _mapas(self):
        malha = mapas.ler(self.base)
        if not malha:
            return
        for i in self.f:
            self.f[i]["contorno"] = mapas.contorno(malha, i)
        hab = {i: (self.lin[i]["rep"] / x["pop"] if self.lin[i].get("rep") and x["pop"] else None) for i, x in self.T.lista.items()}
        numeros = {i: [x["pop"], self.lin[i].get("rep"), self.lin[i].get("emp_ano"), self.lin[i].get("bf"), self.lin[i].get("cargo_part")] for i, x in self.T.lista.items()}
        com_contorno = {i: x for i, x in self.T.lista.items() if i in malha["min"]}
        mapas.gerar(malha, self.saida, self.gravar, com_contorno, numeros, hab)
        self.tem_mapa = True

    def _fotos(self):
        tse = dict(self.q("select ibge, tse from mun"))
        no_cargo = {i: f.get("no_cargo") for i, f in self.f.items()}
        lista = {i: {"uf": x["uf"], "pop": x["pop"], "tse": tse.get(i)} for i, x in self.T.lista.items()}
        quem = fotos_prefeitos.candidaturas(self.base, no_cargo, lista)
        for i, (_, mulher) in quem.items():
            self.f[i]["no_cargo"]["mulher"] = mulher          # só para escrever "prefeita", "eleita"; sem candidatura achada, o texto fica neutro
        fotos = fotos_prefeitos.atualizar(self.base, quem, no_cargo, lista, self.m.hoje)
        for i, foto in fotos.items():
            self.f[i]["no_cargo"]["foto"] = foto
        for uf, foto in fotos_prefeitos.governadores(self.base, self.m.hoje).items():
            self.e[uf]["governador_foto"] = foto

    # ------------------------------------------------------------------ gravação
    def fechar(self):
        m = self.m
        self.no_cargo()
        self.desenhos()
        ids = [k for k in ("municipios", "transferencias", "empenhos", "eleicoes", "bolsa_familia", "mcmv", "mais_medicos", "novo_pac") if k == "municipios" or self.tem[k]]
        ids += ["mapas"] if self.tem_mapa else []
        ids += [k for k in ("prefeitos_tse", "cadsuas", "digisus", "diarios_municipais", "noticias_prefeitos", "sites_prefeituras") if os.path.exists(os.path.join(m.base, k, "_coleta.json"))]
        fontes = {k: self.fonte(k) for k in ids}
        ref = {
            "ibge": self.anos_ibge,
            "rep": self.tem["transferencias"] and {"anos": self.anos, "meses": self.meses, "incompletos": self.incompletos, "ano_cheio": self.ano_cheio, "blocos": dict(BLOCOS)},
            "em": bool(getattr(self, "emendas_ate", None)) and {"ate": self.emendas_ate, "anos": self.anos_em},
            "bf": self.tem["bolsa_familia"] and {"meses": self.meses_bf},
            "mcmv": self.tem["mcmv"] and {"ogu": self.resumo["mcmv"].get("referencia_ogu"), "fgts": self.resumo["mcmv"].get("referencia_fgts")},
            "mm": self.tem["mais_medicos"] and {"em": self.resumo["mais_medicos"].get("referencia")},
            "pac": self.pac_ok and {"em": self.resumo["novo_pac"].get("lista_de")},
            "fontes": fontes, "ano": self.ano, "fonte_bancada": self.fonte("camara", "senado")}
        self.gravar(self.saida, "municipios_ref.json", ref)
        bancada = defaultdict(list)
        for pid, p in m.parl.items():
            if p.get("em_exercicio") and p.get("uf"):
                bancada[p["uf"]].append([pid, p["nome"], p.get("partido"), p["casa"]])
        for i, f in self.f.items():
            self.gravar(self.saida, f"municipio/{i}.json", f)
        for uf, e in self.e.items():
            e["bancada"] = sorted(bancada[uf], key=lambda x: (x[3], chave_busca(x[1])))
            self.gravar(self.saida, f"estado/{uf}.json", e)
        campos = ["id", "nome", "uf", "pop", "pib", "rep", "rep_ano", "emp_ano", "emp", "bf", "mcmv", "mm", "pac", "pref", "pref_part", "pref_supl"]
        cargo = ["cargo_sit", "cargo", "cargo_part", "cargo_part_atual", "cargo_desde", "cargo_em", "cargo_fontes", "cargo_grau", "cargo_motivo"] if self.cobertura else []
        linhas = []
        for i, x in self.T.lista.items():
            n = self.lin[i]
            linhas.append([i, x["nome"], x["uf"], x["pop"], x["pib"]] + [n.get(c) for c in campos[5:-1]] + [1 if n.get("pref_supl") else 0] + [n.get(c) for c in cargo])
        est = []
        for uf, e in self.e.items():
            rep = e.get("rep") or {}
            rm = e.get("rep_mun") or {}
            j = self.anos.index(self.ano_cheio) if self.tem["transferencias"] else None
            em = next((a for a in (e.get("em") or {}).get("anos", []) if a[0] == self.ano), None)
            est.append([uf, e["nome"], e["regiao"], e["n_municipios"], e["pop"], e["pib"], rep["total"][j] if rep else None, rm["total"][j] if rm else None,
                        em[1] if em else None, em[3] if em else None, ((e.get("prog") or {}).get("bf") or {}).get("familias")])
        self.gravar(self.saida, "municipios.json", {
            "campos": campos + cargo, "linhas": linhas, "estados": est, "prefeitos": self.cobertura,
            "campos_estados": ["uf", "nome", "regiao", "municipios", "pop", "pib", "rep", "rep_mun", "emp_ano", "emp_ano_sem", "bf"],
            "sem_municipio": getattr(self, "sem_mun", []), "nacional": self.nac})
        self.gravar(self.saida, "busca_municipios.json", {"itens": [[i, x["nome"], x["uf"]] for i, x in sorted(self.T.lista.items(), key=lambda z: -(z[1]["pop"] or 0))],
                                                          "estados": [[uf, x["nome"]] for uf, x in self.T.ufs.items()]})
        # prefeitos por partido e estado, para a ficha do partido: [eleitos, habitantes, no cargo hoje, habitantes]
        pref = defaultdict(lambda: defaultdict(lambda: [0, 0, 0, 0]))
        for i, n in self.lin.items():
            for sigla, k in ((n.get("pref_part"), 0), (n.get("cargo_part"), 2)):
                if sigla:
                    y = pref[sigla][self.T.lista[i]["uf"]]
                    y[k] += 1
                    y[k + 1] += self.T.lista[i]["pop"] or 0
        soma = {s: [sum(v[k] for v in u.values()) for k in range(4)] for s, u in pref.items()}
        ordem = sorted(pref, key=lambda s: -soma[s][0])
        hoje_ = sorted(pref, key=lambda s: -soma[s][2])
        part = {s: {"n": soma[s][0], "pop": soma[s][1], "pos": ordem.index(s) + 1, "total": sum(x[0] for x in soma.values()),
                    "hoje": {"n": soma[s][2], "pop": soma[s][3], "pos": hoje_.index(s) + 1, "confirmados": self.cobertura["confirmados"],
                             "sem_partido_atual": self.cobertura["confirmados"] - self.cobertura["partido_atual"], "fonte": fontes.get("prefeitos_tse")} if self.cobertura else None,
                    "ufs": [[uf, *v] for uf, v in sorted(u.items(), key=lambda x: (-x[1][0], -x[1][2]))], "fonte": fontes.get("eleicoes")} for s, u in pref.items()}
        hoje = {"empenhos": self.nac.get("empenhos"), "mes": self.nac.get("mes"), "fontes": {k: fontes[k] for k in ("empenhos", "transferencias") if k in fontes}}
        return {"partido": part, "hoje": hoje, "parl": self.parl_mun, "n": len(self.f), "sem_siafi": self.T.siafi_sem_ibge,
                "candidatos_ligados": len(self.pid_sq)}


def gerar(m, saida, gravar, fonte, emendas, metas):
    if not os.path.exists(os.path.join(m.base, "municipios", "municipios.parquet")):
        return {}
    g = _Gerador(m, saida, gravar, fonte, emendas, metas)
    for passo in (g.gerais, g.repasses, g.emendas, g.programas, g.eleicoes, g.lado_a_lado):
        passo()
    return g.fechar()
