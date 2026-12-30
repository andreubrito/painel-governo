"""Recortes da área Municípios: o ponto em que parlamentares, emendas e repasses se encontram.

Grava em recortes/:
  municipios.json            uma linha por município (lista com filtros) e uma por estado
  municipios_1.json          a mesma lista em duas partes, por coluna, para a página /municipios: o que abre a tela (PRIMEIRA_PARTE)
  municipios_2.json          e o resto das colunas, que ela busca em seguida
  municipio/<ibge>.json      a ficha: dados gerais, repasses, emendas uma a uma, programas federais, eleições e contorno
  estado/<UF>.json           a ficha do estado
  estado_emendas/<UF>.json   as emendas do estado, uma a uma
  uf/<UF>.json               o que as fichas do estado dividem: números de cada cidade, candidatos de 2026 e bancada federal
  regioes/<UF>.json          os mesmos números somados por região imediata e intermediária do IBGE, com o contorno (recortes/regioes.py)
  nomes.json                 nomes das ações, das áreas e dos autores de emenda, citados por posição nas fichas
  comparar.json              números das capitais e dos estados, para as réguas, e os dois turnos para presidente
  emendas/mun-<ano>.json     emendas do ano por município de aplicação, autor, tipo e área
  emendas/resumo.json        empenho mês a mês, cidades que mais receberam e maiores empenhos novos, no total e por quem mandou
  parlamentar_mun/<pid>.json os municípios de cada parlamentar: votos de 2026 e emendas
  busca_municipios.json      municípios e estados do índice de busca
  busca_prefeitos.json       prefeitos e governadores eleitos do índice de busca
  mapa/                      o desenho de cada estado e do país (recortes/mapas.py)
  carta/                     os quadros do mapa das fichas, com rodovias, águas e cidades em volta (recortes/regiao.py)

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
import math
import os
import re
import statistics
import unicodedata
from collections import Counter, defaultdict

from recortes import cauc, fotos_tse, mapas, perfil, prefeitos, regiao, regioes
from recortes.emendas import grupo, nome_proprio
from tratamento import acoes
from tratamento.acentos import Acentos, pontuacao, siglas
from tratamento.modelo import chave_busca
from tratamento.municipios import BLOCOS, CAPITAIS, DESTINO_SQL, Municipios, bloco_da_acao, ligar_candidatos, nome_acao, partido, visao_novo_pac

CARGOS = {1: "presidente", 3: "governador", 5: "senador", 6: "deputado", 7: "estadual", 8: "estadual"}      # 8 é o deputado distrital
DEPUTADOS = {6: "fed", 7: "est", 8: "est"}
N_DEPUTADOS = 10        # mais votados para a Câmara e para a Assembleia na ficha do município
N_ACOES = 30            # ações do orçamento na tabela de repasses
EMENDAS_DESDE = 2023    # as emendas uma a uma são as dos orçamentos deste ano em diante
DIA_ZERO = dt.date(2023, 1, 1)      # as datas da lista de emendas são dias contados daqui
# a quem o dinheiro da emenda foi entregue, pela modalidade de aplicação do orçamento
DESTINO_EM = "case when modalidade in ('40','41') then 'm' when modalidade in ('30','31','32') then 'e' when modalidade = '50' then 'o' else 'f' end"
N_LISTA = 60            # empreendimentos e propostas de programa na ficha
N_CIDADES = 15          # cidades que mais receberam, na ficha do estado (pedido do André de 24/12/2026)
PRIMEIRA_PARTE = ["id", "nome", "uf", "pop", "rep", "emp_ano", "emp"]      # colunas da lista de municípios que a página lê antes de desenhar
N_PARECIDAS = 25        # com quantas cidades de população próxima uma cidade se compara; a capital se compara com as outras capitais
SEM_PREFEITURA = {"5300108", mapas.NORONHA}
# O Novo PAC tem quase 50 programas, muitos com o nome trocado de um ano para o outro: a página do estado os junta pelo tipo de obra.
# A ordem vale: decide o primeiro trecho que aparece no nome
TIPOS_PAC = [("samu", "Ambulâncias do SAMU"), ("odontolog", "Dentista em unidade móvel"), ("fnhis", "Moradias"), ("drenagem", "Drenagem e encostas"), ("encosta", "Drenagem e encostas"),
             ("esgot", "Água e esgoto"), ("abastecimento de agua", "Água e esgoto"), ("favela", "Favelas e regularização fundiária"), ("regularizacao fundiaria", "Favelas e regularização fundiária"),
             ("escola", "Escolas, creches e transporte escolar"), ("creche", "Escolas, creches e transporte escolar"), ("mobilidade", "Mobilidade urbana"),
             ("basicas de saude", "Unidades básicas de saúde"), ("teleconsulta", "Unidades básicas de saúde"), ("policlinica", "Policlínicas, maternidades e centros de saúde"),
             ("maternidade", "Policlínicas, maternidades e centros de saúde"), ("parto normal", "Policlínicas, maternidades e centros de saúde"), ("atencao psicossocial", "Policlínicas, maternidades e centros de saúde"),
             ("reabilitacao", "Policlínicas, maternidades e centros de saúde"), ("ortopedica", "Policlínicas, maternidades e centros de saúde"), ("residuos", "Lixo e resíduos"),
             ("esportivo", "Esporte, cultura e convivência"), ("cultura", "Esporte, cultura e convivência"), ("patrimonio historico", "Esporte, cultura e convivência"), ("convive", "Esporte, cultura e convivência")]
DIAS_HOJE = 7
# Contrato do Minha Casa, Minha Vida que é de uma região e a fonte registra numa cidade só: conta no estado, não na cidade. As 2.000 moradias
# para a Zona da Mata mineira (Portaria MCID 264, de 13/03/2026) estão em Açucena, que nem fica na região. Conferido em 24/12/2026
MCMV_DE_REGIAO = "o.ibge6 = '310050' and o.nome = 'MCMV-FAR- ZONA DA MATA MG'"


def _r(x):
    return round(float(x or 0), 2)


def _i(x):
    return int(round(float(x or 0)))


class _Nomes:
    """Lista de nomes repetidos em muitas fichas: cada ficha guarda só a posição."""

    def __init__(self):
        self.lista, self.pos = [], {}

    def __call__(self, chave, valor=None):
        if chave not in self.pos:
            self.pos[chave] = len(self.lista)
            self.lista.append(chave if valor is None else valor)
        return self.pos[chave]


TRATAMENTOS = {"DR", "DRA", "DOUTOR", "DOUTORA", "PROF", "PROFA", "PROFESSOR", "PROFESSORA", "PADRE", "PASTOR", "CORONEL", "CEL", "SARGENTO", "DELEGADO"}


def nome_no_historico(urna, nome):
    """(nome de urna, nome completo quando o de urna não basta). O TSE às vezes guarda duas versões juntas ("ADAIL, ADAIL PINHEIRO"): fica a mais comprida.
    Quatro em cada dez nomes de urna são uma palavra só ("RODRIGO"), que não diz quem foi: esses levam o nome completo."""
    versoes = [x.strip() for x in re.split(r"[,/]", urna or "") if len(x.strip()) > 1]
    urna = max(versoes, key=len) if versoes else (urna or nome)
    palavras = [x for x in re.split(r"[\s.]+", urna) if x and x.upper() not in TRATAMENTOS]
    return nome_urna(urna), nome_proprio(nome) if nome and len(palavras) < 2 else None


def nome_urna(s):
    """Nome de urna da fonte, em maiúsculas: "PROF. JOÃO DA SAÚDE" → "Prof. João da Saúde"; "JHC" fica como está.
    Acento que falta no registro do TSE não é posto: é o nome da pessoa."""
    return siglas(nome_proprio(pontuacao(s))) if s and s.isupper() else s


# as abreviações com que a fonte começa o nome de um empreendimento ("RES, SANTA CRUZ", "COND RESID NOVA VIDA")
ABREVIADOS = {"resid": "Residencial", "resd": "Residencial", "res": "Residencial", "conj": "Conjunto", "cond": "Condomínio", "loteam": "Loteamento", "lot": "Loteamento",
              "hab": "Habitacional", "emp": "Empreendimento", "jd": "Jardim", "pq": "Parque", "vl": "Vila"}
COMECO = re.compile(rf"(?:(?:{'|'.join(ABREVIADOS)})\b[.,]?\s*)+(?=\w)", re.I)


def nome_moradias(nome, modalidade):
    """Nome do empreendimento como a fonte escreve, sem o ponto do fim, com o traço que ela perde na gravação ("Santa Cruz ? RN.") e com o
    começo por extenso. As casas compradas prontas não têm nome: vale a modalidade ("FAR - Compra Assistida")."""
    s = re.sub(r"(?<=\b[Dd])\?\s?(?=\w)", "'", nome or "")
    s = re.sub(r"(?<=[a-zà-ú])\?(?=[A-Z]{2}\b)", "-", re.sub(r"\s\?\s?(?=\w)", " - ", s))
    s = re.sub(r"\s+", " ", re.sub(r"_{2,}", " ", s)).strip(" .;,-")
    if not s:
        return (modalidade or "").split(" - ")[-1].capitalize() or "Sem nome na fonte"
    if ini := COMECO.match(s):
        por_extenso = " ".join(ABREVIADOS[x.lower()] for x in re.findall(r"\w+", ini.group(0)))
        s = f"{por_extenso.upper() if s.isupper() else por_extenso} {s[ini.end():]}"
    return nome_proprio(s) if s.isupper() else s


def tipo_pac(programa):
    nome = chave_busca(programa)
    return next((tipo for trecho, tipo in TIPOS_PAC if trecho in nome), "Outras obras")


class _Gerador:
    def __init__(self, m, saida, gravar, fonte, emendas, metas, gov_uf=None, manchetes=None):
        self.m, self.saida, self.gravar, self.fonte, self.em, self.metas = m, saida, gravar, fonte, emendas or {}, metas
        self.gov_uf = gov_uf or {}                      # votos da bancada de cada estado na Câmara: [com o governo, total]
        self.manchetes = manchetes or {}
        self.T = Municipios(m.base)
        self.con = self.T.con
        self.q = lambda s: self.con.execute(s).fetchall()
        self.base = m.base
        self.ac = Acentos(m.base)
        self.cidades = {acoes.sem_acento(x["nome"]): x["nome"] for x in self.T.lista.values()}       # para o nome das obras (acoes.escrita)
        self.f = {i: {} for i in self.T.lista}          # partes de cada ficha de município
        self.e = {uf: {} for uf in self.T.ufs}          # partes de cada ficha de estado
        self.lin = {i: {} for i in self.T.lista}        # números da lista
        self.nac = {}
        self.tem = {k: self.T.tem(k) for k in ("transferencias", "empenhos", "eleicoes", "historico", "bolsa_familia", "mcmv", "mais_medicos", "novo_pac")}
        self.resumo = {k: (metas.get(k) or {}).get("resumo") or {} for k in self.tem}
        self.ano = m.hoje.year
        self.tem_mapa, self.malha = False, None
        self.nomes = {"rep": _Nomes(), "acoes": _Nomes(), "areas": _Nomes(), "autores": _Nomes(), "pac": _Nomes()}
        self.uf = {uf: {"uf": uf, "nome": x["nome"], "cand": []} for uf, x in self.T.ufs.items()}
        self.emh = {}                                   # emendas desde EMENDAS_DESDE, por município

    # ------------------------------------------------------------------ dados gerais
    def gerais(self):
        r = (self.metas.get("municipios") or {}).get("resumo") or {}
        self.anos_ibge = {"pop": r.get("ano_populacao"), "pib": r.get("ano_pib"), "censo": r.get("ano_censo")}
        por_uf = defaultdict(list)
        for i, x in self.T.lista.items():
            por_uf[x["uf"]].append((x["pop"] or 0, i))
        for i, x in self.T.lista.items():
            self.f[i].update({"id": i, "nome": x["nome"], "uf": x["uf"], "uf_nome": x["uf_nome"], "regiao": x["regiao"], "imediata": x["imediata"],
                              "capital": i in CAPITAIS, "pop": x["pop"], "censo": x["censo"], "area": x["area"], "pib": x["pib"], "pib_uf": x["pib_part_uf"]})
        for uf, x in self.T.ufs.items():
            self.e[uf].update({"uf": uf, "nome": x["nome"], "regiao": x["regiao"], "pop": x["pop"], "censo": x.get("censo"), "area": x.get("area"), "pib": x.get("pib"),
                               "n_municipios": len(por_uf[uf])})
        self._perfil(por_uf)

    def _perfil(self, por_uf):
        """Idade, IDHM, condições de vida, escola, saúde, receita e PIB por habitante. Sem a fonte, a ficha sai sem a aba, e o PIB por habitante
        fica o do Censo."""
        self.pib_hab = {k: _i(x["pib"] / x["censo"]) for k, x in {**self.T.lista, **self.T.ufs}.items() if x.get("pib") and x.get("censo")}
        pop = {i: x["pop"] for i, x in self.T.lista.items()}
        self.P = perfil.ler(self.con, self.base, pop)
        if not self.P:
            return
        codigo = {x["uf"]: i[:2] for i, x in self.T.lista.items()}
        if pib := self.P.pib_por_habitante(self.anos_ibge["pib"], {i: x["pib"] for i, x in self.T.lista.items()} | {codigo[uf]: x.get("pib") for uf, x in self.T.ufs.items()}):
            self.pib_hab = {k: _i(v) for k, v in pib.items()} | {uf: _i(pib.get(c)) for uf, c in codigo.items()}
        for i in self.T.lista:
            if x := self.P.de(i):
                self.f[i]["perfil"] = x
        for uf, c in codigo.items():
            if x := self.P.de(c):
                self.e[uf]["perfil"] = self.uf[uf]["perfil"] = x
            self.uf[uf]["medianas"] = self.P.medianas([i for _, i in por_uf[uf]])
        self.numeros_perfil = {i: self.P.resumo(i) for i in self.T.lista} | {uf: self.P.resumo(c) for uf, c in codigo.items()}

    def acao(self, codigo, nome):
        """O nome da ação do orçamento como vai à página."""
        return acoes.escrita(self.ac.texto(nome_acao(codigo, nome)), self.cidades)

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
            acoes[(tipo, acao)] = (bloco_da_acao(tipo, acao, funcao), self.acao(acao, nome))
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
                                  "acoes": [[self.nomes["rep"](n), b, vs] for (b, n), vs in ls[:N_ACOES]], "n_acoes": len(ls),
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
            if ano == self.anos[-1]:                    # o último ano publicado: em janeiro ainda é o que terminou
                self.lin[i]["rep_ano"] = _i(v)
        for uf, ls in self._por_uf({i: n["rep"] for i, n in self.lin.items() if n.get("rep", 0) > 0}).items():
            self.e[uf]["rep_cidades"], self.e[uf]["rep_hab"], self.e[uf]["rep_soma"] = ls
        self.nac["repasses"] = {"anos": self.anos, "por_destino": [[a, d, _r(v)] for a, d, v in q("select mes // 100, destino, sum(valor) from t group by all order by 1, 2")]}
        # o último mês fechado, para a Hoje
        fechados = [x for x in meses if x not in self.incompletos]
        if fechados:
            u = fechados[-1]
            self.nac["mes"] = {"mes": u, "total": _r(q(f"select sum(valor) from tm where mes = {u}")[0][0]), "fpm": _r(q(f"select sum(valor) from tm where mes = {u} and bloco = 'fpm'")[0][0])}

    def _por_uf(self, valores, resto=lambda i: [], por=1):
        """{uf: (as cidades com os maiores valores, as com os maiores valores por habitante, resumo)}, cada cidade como [ibge, nome, valor, ...resto].
        O resumo diz o que as listas não mostram: [soma de todas as cidades, quantas receberam, valor por habitante (ou por mil, ou por 10 mil) da
        cidade do meio]."""
        por_estado, lista = defaultdict(list), self.T.lista
        for i, v in valores.items():
            por_estado[lista[i]["uf"]].append((v, i))
        linha = lambda v, i: [i, lista[i]["nome"], _i(v), *resto(i)]
        return {uf: ([linha(v, i) for v, i in sorted(ls, key=lambda x: (-x[0], x[1]))[:N_CIDADES]],
                     [linha(v, i) for v, i in sorted((x for x in ls if lista[x[1]]["pop"]), key=lambda x: (-x[0] / lista[x[1]]["pop"], x[1]))[:N_CIDADES]],
                     [_i(sum(v for v, _ in ls)), len(ls), round(statistics.median([por * v / lista[i]["pop"] for v, i in ls if lista[i]["pop"]] or [0]), 2)]) for uf, ls in por_estado.items()}

    # ------------------------------------------------------------------ emendas por município
    def emendas(self):
        self.emp_parl = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))    # pid → ibge → [empenhado, pago]
        self.emp_parl_sem = defaultdict(lambda: [0.0, 0.0])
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
        ate = q("select max(data) from d")[0][0]
        self.emendas_ate = ate.isoformat()
        # o ano é sempre o do orçamento da emenda, na lista, nas fichas e no módulo Emendas: nota deste ano para emenda antiga não conta como deste ano
        # a emenda que saiu da lista oficial (o empenho foi anulado por inteiro) não conta: assim a soma das cidades é a mesma em todas as telas
        con.execute(f"""create table e23 as select d.*, coalesce(m.uf, d.uf) as ufm, {DESTINO_EM} as dest from d left join mun m on m.ibge = d.ibge
                        where codigo is not null and ai is not null and ano_emenda >= {EMENDAS_DESDE}""")
        self.anos_em = [a for (a,) in q("select distinct ano_emenda from e23 order by 1")]
        self.ano_em = self.em["ano"] if self.em["ano"] in self.anos_em else self.anos_em[-1]      # o orçamento que abre as páginas (ano_da_vez, em recortes/emendas.py)
        for i, ano, em in q("select ibge, ano_emenda, sum(empenhado) from e23 where ibge is not null group by all order by 1, 2"):
            if ano == self.ano_em:
                self.lin[i]["emp_ano"] = _r(em)
            self.lin[i]["emp"] = _r(self.lin[i].get("emp", 0) + float(em or 0))
        for i, ai, em, pg in q("select ibge, ai, sum(empenhado), sum(pago) from e23 where ibge is not null and ai is not null group by all"):
            pid = autores[ai]["pid"]
            if pid:
                y = self.emp_parl[pid][i]
                y[0] += float(em or 0)
                y[1] += float(pg or 0)
        self._uma_a_uma(autores)
        # o que cada parlamentar empenhou sem município identificado
        for ai, em, pg in q("select ai, sum(empenhado), sum(pago) from e23 where ibge is null and ai is not null group by 1"):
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
            # o total é o oficial do ano, o mesmo da página Emendas; as notas dizem quanto dele tem cidade, e o resto não tem
            com, tot = sum(x[6] for x in ls if x[0]), sum(x[3] for x in self.em["grupos"] if x[1] == ano)
            self.sem_mun.append([ano, _r(tot), _r(max(0, tot - com))])
        # a semana mais nova do arquivo, na mesma conta da aba "Empenhos novos" de Emendas: uma emenda para um destino é um empenho, só
        # dos orçamentos de EMENDAS_DESDE em diante
        de = ate - dt.timedelta(days=DIAS_HOJE - 1)
        nm, com, sem = q(f"""select count(distinct ibge), sum(empenhado) filter (ibge is not null), sum(empenhado) filter (ibge is null)
                             from e23 where empenhado > 0 and data >= '{de}'""")[0]
        top = [[i, self.T.lista[i]["nome"], self.T.lista[i]["uf"], _r(v), k] for i, v, k in q(
            f"""select ibge, sum(empenhado), count(distinct codigo) from e23 where empenhado > 0 and data >= '{de}' and ibge is not null
                group by 1 order by 2 desc, 1""")]
        self.novos, top = top, top[:8]             # todos vão ao mapa da capa
        self.nac["empenhos"] = {"de": de.isoformat(), "ate": self.emendas_ate, "n": self.n_semana, "municipios": nm, "com": _r(com), "sem": _r(sem), "top": top}

    def _uma_a_uma(self, autores):
        """As emendas dos orçamentos de EMENDAS_DESDE em diante, uma linha por emenda, na ficha de cada cidade e na de cada estado.

        Linha da cidade: [código, ação, área, autor, empenhado, pago, dias do último empenho, destino].
        Linha do estado: a mesma, mais o número de cidades e a que mais recebeu. Ação, área e autor são posições em nomes.json."""
        n_acao, n_area, n_autor = self.nomes["acoes"], self.nomes["areas"], self.nomes["autores"]
        con, q = self.con, self.q

        def autor(ai, nome):
            """Posição em nomes.json de [nome, pid, tipo (d deputado, s senador, b bancada, c comissão, r outro), partido, uf]."""
            if ai is None:
                return n_autor(("x", nome), [nome_proprio(nome) if nome else "Autor não informado", None, "r", None, None])
            a = autores[ai]
            return n_autor(("a", ai), [a["n"], a["pid"], grupo(a), a["partido"], a["uf"]])

        def acao(nome):
            oficial = self.acao(None, nome)
            return n_acao(oficial, [acoes.curta(nome) or oficial, oficial])
        dias = lambda d: (d - DIA_ZERO).days if d else None
        # a linha de pagamento da fonte não traz a ação ("Múltiplo"): vale a do empenho
        campos = """any_value(ai), any_value(autor), coalesce(arg_max(acao, empenhado) filter (empenhado > 0), any_value(acao)),
                    coalesce(arg_max(funcao, empenhado) filter (empenhado > 0), any_value(funcao), 'Sem informação'), sum(empenhado), sum(pago),
                    max(data) filter (empenhado > 0), coalesce(arg_max(dest, empenhado) filter (empenhado > 0), any_value(dest))"""
        linha = lambda cod, ai, nome, ac, fu, em, pg, d, de: [int(cod), acao(ac), n_area(acoes.area(fu)), autor(ai, nome), _i(em), _i(pg), dias(d), de]
        for i, cod, *r in q(f"select ibge, codigo, {campos} from e23 where ibge is not null group by all having sum(empenhado) > 0 or sum(pago) > 0 order by ibge, sum(empenhado) desc, codigo"):
            self.f[i].setdefault("emd", []).append(linha(cod, *r))
            self.emh[i] = self.emh.get(i, 0) + float(r[4] or 0)
        cid = {}
        for uf, cod, i, n in q("""select ufm, codigo, arg_max(ibge, v), count(*) from (select ufm, codigo, ibge, sum(empenhado) as v from e23 where ibge is not null group by all) where v > 0 group by 1, 2"""):
            cid[(uf, cod)] = [n, i]
        for uf, cod, *r in q(f"select ufm, codigo, {campos} from e23 where ufm is not null group by all having sum(empenhado) > 0 order by ufm, sum(empenhado) desc, codigo"):
            if uf in self.e:
                self.e[uf].setdefault("emd", []).append(linha(cod, *r) + (cid.get((uf, cod)) or [0, None]))
        # as mesmas emendas da lista: pagamento de emenda sem empenho no estado fica fora das duas contas, para as somas baterem
        con.execute("create table no_uf as select ufm, codigo from e23 where ufm is not null group by all having sum(empenhado) > 0")
        for uf, de, em, pg in q("select ufm, dest, sum(empenhado), sum(pago) from e23 join no_uf using (ufm, codigo) group by all order by 1, 3 desc"):
            if uf in self.e:
                self.e[uf].setdefault("em_destino", []).append([de, _i(em), _i(pg)])
        for uf, ano, em, pg in q("select ufm, ano_emenda, sum(empenhado), sum(pago) from e23 join no_uf using (ufm, codigo) group by all order by 1, 2"):
            if uf in self.e:
                self.e[uf].setdefault("em_anos", []).append([ano, _i(em), _i(pg)])
        # Brasília quase não aparece nas notas: o dinheiro sai para o Distrito Federal. [empenhado, pago] sem a parte registrada na cidade
        self.em_df = [_i(v) for v in q("select coalesce(sum(empenhado), 0), coalesce(sum(pago), 0) from e23 where ufm = 'DF' and ibge is null")[0]]
        # as cidades que mais receberam, no total e por tipo de autor
        con.execute("create table ta(ai integer, t varchar)")
        con.executemany("insert into ta values (?, ?)", [(k, self.nomes["autores"].lista[autor(k, None)][2]) for (k,) in q("select distinct ai from e23 where ai is not null")])
        self.emh_tipo = defaultdict(dict)            # tipo de autor → cidade → [empenhado, pago]
        for t, i, em, pg in q("""with s as (select coalesce(t, 'r') as t, ibge, sum(empenhado) as em, sum(pago) as pg from e23 left join ta using (ai) where ibge is not null group by all)
                                 select * from s union all select '*', ibge, sum(em), sum(pg) from s group by all"""):
            if em > 0:
                self.emh_tipo[t][i] = [float(em), float(pg or 0)]
        for t, por in self.emh_tipo.items():
            for uf, (total, hab, resumo) in self._por_uf({i: v[0] for i, v in por.items()}, lambda i: [_i(por[i][1])]).items():
                for campo, x in (("em_cidades", total), ("em_hab", hab), ("em_soma", resumo)):
                    self.e[uf].setdefault(campo, {})[t] = x
        self._resumo_emendas()

    def _resumo_emendas(self):
        """O resumo da página Emendas. Chaves: "*" todas, d deputados, s senadores, b bancadas, c comissões, r relator; ano 0 é a soma dos anos."""
        q, lista = self.q, self.T.lista
        mes = defaultdict(lambda: defaultdict(lambda: [0] * 12))
        for t, a, m, em in q("""select coalesce(t, 'r'), ano_emenda, month(data), sum(empenhado) from e23 left join ta using (ai)
                                where empenhado > 0 and ano = ano_emenda group by all"""):
            for g in ("*", t):
                mes[g][a][m - 1] += _i(em)
        # quanto já tinha saído nesta mesma data em cada ano, para comparar anos incompletos com completos: o total oficial do ano menos o
        # que saiu depois da data. O do ano em curso fica igual ao da página, e nota anulada não conta em ano nenhum
        fim = dt.date.fromisoformat(self.emendas_ate)
        depois = {(t, a): (float(em or 0), float(pg or 0)) for t, a, em, pg in q(f"""
            select coalesce(t, 'r'), ano_emenda, sum(empenhado), sum(pago) from e23 left join ta using (ai)
            where data > make_date(ano_emenda, {fim.month}, least({fim.day}, day(last_day(make_date(ano_emenda, {fim.month}, 1))))) group by all""")}
        ate_dia = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))
        for t, a, _n, em, pg in self.em["grupos"]:
            if a >= EMENDAS_DESDE:
                d_em, d_pg = depois.get((t, a), (0, 0))
                for g in ("*", t):
                    ate_dia[g][a][0] += max(0, em - d_em)
                    ate_dia[g][a][1] += max(0, pg - d_pg)
        # o ano em que nada tinha saído até esta data também conta: aparece com zero, em vez de sumir da comparação
        ate_dia = {g: [[a, *(_i(v) for v in x[a])] for a in range(EMENDAS_DESDE, self.anos_em[-1] + 1)] for g, x in ate_dia.items()}
        cidades = defaultdict(lambda: defaultdict(list))
        for t, a, i, em, pg in q("""with s as (select coalesce(t, 'r') as t, ano_emenda as a, ibge, sum(empenhado) as em, sum(pago) as pg
                                               from e23 left join ta using (ai) where ibge is not null group by all),
                                         g as (select coalesce(t, '*') as t, coalesce(a, 0) as a, ibge, sum(em) as em, sum(pg) as pg
                                               from s group by grouping sets ((t, a, ibge), (a, ibge), (t, ibge), (ibge)))
                                    select * from g where em > 0 qualify row_number() over (partition by t, a order by em desc, ibge) <= 10 order by 1, 2, em desc"""):
            cidades[t][a].append([i, lista[i]["nome"], lista[i]["uf"], _i(em), _i(pg)])
        de = fim - dt.timedelta(days=DIAS_HOJE - 1)
        novos = {}
        for t, d, cod, ai, i, uf, ac, em, n, tot in q(f"""
                with s as (select coalesce(t, 'r') as t, max(data) as d, codigo, any_value(ai) as ai, ibge, ufm, acao, sum(empenhado) as em
                           from e23 left join ta using (ai) where empenhado > 0 and data >= '{de}' group by coalesce(t, 'r'), codigo, ibge, ufm, acao),
                     g as (select * from s union all select '*', d, codigo, ai, ibge, ufm, acao, em from s)
                select t, d, codigo, ai, ibge, ufm, acao, em, count(*) over (partition by t), sum(em) over (partition by t)
                from g qualify row_number() over (partition by t order by em desc, codigo, ibge) <= 10 order by t, em desc"""):
            x = novos.setdefault(t, {"n": n, "v": _i(tot), "l": []})
            x["l"].append([d.isoformat(), cod, ai, i, lista[i]["nome"] if i else None, uf, acoes.curta(nome_acao(None, ac)) or self.acao(None, ac), _i(em)])
        self.n_semana = (novos.get("*") or {"n": 0})["n"]
        self.gravar(self.saida, "emendas/resumo.json", {
            "de": de.isoformat(), "ate": self.emendas_ate, "mes": {g: sorted([a, v] for a, v in x.items()) for g, x in mes.items()},
            "ate_dia": ate_dia, "cidades": cidades, "novos": novos, "fonte": self.fonte("empenhos")})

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
                s = ser.setdefault(i, {"fam": [None] * len(meses)})
                s["fam"][im[mes]] = fam
                if mes == u:
                    s.update({"familias": fam, "pessoas": pes, "valor": _r(val), "cadunico": cad})
                    self.lin[i]["bf"] = fam
            for i, s in ser.items():
                self.f[i].setdefault("prog", {})["bf"] = s
            for uf, fam, pes, val, cad in q(f"select m.uf, sum(familias)::bigint, sum(pessoas)::bigint, sum(valor), sum(cadunico)::bigint from {arq} b join mun m using (ibge6) where mes = {u} group by 1"):
                self.e[uf].setdefault("prog", {})["bf"] = {"fam": [None] * len(meses), "familias": fam, "pessoas": pes, "valor": _r(val), "cadunico": cad}
            for uf, mes, fam in q(f"select m.uf, mes, sum(familias)::bigint from {arq} b join mun m using (ibge6) group by 1, 2"):
                if "bf" in (self.e[uf].get("prog") or {}):
                    self.e[uf]["prog"]["bf"]["fam"][im[mes]] = fam
        if self.tem["mcmv"]:
            ogu, fgts = (f"read_parquet('{self.base}/mcmv/{x}.parquet')" for x in ("ogu", "fgts"))
            # a fonte soma entre as contratadas as moradias de contrato desfeito. Aqui `uh` são as que valem (entregues e por entregar), e as
            # desfeitas vão à parte: assim "34 mil de 36 mil, faltam 2 mil" fecha a conta
            vale = "coalesce(uh, 0) > coalesce(distratadas, 0)"
            campos = (f"count(*) filter (where {vale}), coalesce(sum(uh - coalesce(distratadas, 0)), 0)::bigint, sum(entregues)::bigint, sum(vigentes)::bigint, "
                      f"sum(contratado) filter (where {vale}), sum(desembolsado) filter (where {vale}), coalesce(sum(distratadas), 0)::bigint")
            chave = lambda r: {"n": r[0], "uh": r[1], "entregues": r[2], "vigentes": r[3], "contratado": _r(r[4] or 0), "desembolsado": _r(r[5] or 0)} | ({"desfeitas": r[6]} if r[6] else {})
            for i, *r in q(f"select m.ibge, {campos} from {ogu} o join mun m using (ibge6) where not ({MCMV_DE_REGIAO}) group by 1"):
                self.f[i].setdefault("prog", {}).setdefault("mcmv", {"lista": [], "fgts": []})["ogu"] = chave(r)
                self.lin[i]["mcmv"], self.lin[i]["mcmv_ent"] = r[1], r[2]
            for uf, *r in q(f"select m.uf, {campos} from {ogu} o join mun m using (ibge6) group by 1"):
                self.e[uf].setdefault("prog", {}).setdefault("mcmv", {})["ogu"] = chave(r)
            # moradias contratadas em cada ano e quantas delas já foram entregues. O programa é de 2009: os poucos contratos anteriores
            # que ele herdou entram no primeiro ano, para a soma das colunas ser o total
            for uf, ano, uh, ent in q(f"select m.uf, greatest(year(assinatura), 2009), sum(uh - coalesce(distratadas, 0))::bigint, sum(entregues)::bigint from {ogu} o join mun m using (ibge6) where assinatura is not null group by 1, 2 order by 1, 2"):
                self.e[uf]["prog"]["mcmv"].setdefault("anos", []).append([ano, uh, ent])
            for i, nome, mod, sit, uh, ent, val, ass, dis in q(f"""select m.ibge, nome, modalidade, situacao, uh - coalesce(distratadas, 0), entregues, contratado, assinatura, coalesce(distratadas, 0) from {ogu} o join mun m using (ibge6)
                    where not ({MCMV_DE_REGIAO}) qualify row_number() over (partition by m.ibge order by assinatura desc nulls last, uh desc, nome) <= {N_LISTA} order by 1, assinatura desc nulls last, uh desc"""):
                self.f[i]["prog"]["mcmv"]["lista"].append([self.ac.nome(nome_moradias(nome, mod)), mod, (sit or "").capitalize() or None, uh, ent, _r(val), ass.isoformat() if ass else None] + [dis] * (dis > 0))
            for i, ano, uh, fin, sub in q(f"select m.ibge, ano, sum(uh)::bigint, sum(financiamento), sum(subsidio) from {fgts} o join mun m using (ibge6) where ano >= 2019 group by 1, 2 order by 1, 2"):
                self.f[i].setdefault("prog", {}).setdefault("mcmv", {"lista": [], "fgts": []})["fgts"].append([ano, uh, _r(fin), _r(sub)])
            for uf, ano, uh, fin, sub in q(f"select m.uf, ano, sum(uh)::bigint, sum(financiamento), sum(subsidio) from {fgts} o join mun m using (ibge6) where ano >= 2009 group by 1, 2 order by 1, 2"):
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
            visao_novo_pac(self.con, f"read_parquet('{self.base}/novo_pac/novo_pac.parquet')")       # `vale` é o valor sem as propostas "a conferir", que a fonte traz com zeros a mais
            for i, n, v in q("select cast(ibge as varchar), count(*), sum(vale) from pac where municipal group by 1"):
                if i in self.f:
                    self.f[i].setdefault("prog", {})["pac"] = {"n": n, "valor": _r(v), "lista": []}
                    self.lin[i]["pac"], self.lin[i]["pac_v"] = n, _r(v)
            for i, numero, prog, org, obj, v, data, duvida in q(f"""select cast(ibge as varchar), numero, programa, orgao, objeto, valor, selecionada, a_conferir from pac
                    where municipal qualify row_number() over (partition by ibge order by valor desc, id) <= {N_LISTA} order by 1, valor desc, id"""):
                if i in self.f:
                    obj = curto(unicodedata.normalize("NFC", limpo(obj)), 170)
                    self.f[i]["prog"]["pac"]["lista"].append([numero, prog, self.ac.nome(nome_proprio(org)), obj, _r(v), data] + [1] * duvida)
            for uf, mun, n, v in q("select uf, municipal, count(*), sum(vale) from pac where uf is not null group by 1, 2"):
                if uf in self.e:
                    self.e[uf].setdefault("prog", {}).setdefault("pac", {})["municipios" if mun else "outros"] = [n, _r(v)]
            # programa a programa, com a parte das prefeituras; o tipo de obra de cada um vai em nomes.json
            for uf, prog, n, v, nm, vm in q("select uf, programa, count(*), sum(vale), count(*) filter (where municipal), sum(vale) filter (where municipal) from pac where uf is not null group by 1, 2 order by 1, 4 desc, 2"):
                if uf in self.e:
                    self.e[uf]["prog"]["pac"].setdefault("programas", []).append([self.nomes["pac"](prog, [prog, tipo_pac(prog)]), n, _r(v), nm, _r(vm or 0)])
            for uf, i, quem, v in q("select uf, cast(ibge as varchar), proponente, valor from pac where a_conferir and uf is not null order by uf, valor desc, id"):
                if uf in self.e:
                    self.e[uf]["prog"]["pac"].setdefault("a_conferir", []).append([i, self.T.lista[i]["nome"] if i in self.T.lista else self.ac.nome(nome_proprio(quem)), _r(v)])
        # as cidades de cada estado em cada programa: maiores no total e por habitante. O Distrito Federal tem uma só
        for chave_, campo, resto, por in (("bf", "bf", None, 1000), ("casas", "mcmv", "mcmv_ent", 1000), ("pac", "pac_v", None, 1), ("medicos", "mm", None, 10000)):
            for uf, ls in self._por_uf({i: x[campo] for i, x in self.lin.items() if x.get(campo)}, (lambda i: [self.lin[i][resto]]) if resto else lambda i: [], por).items():
                if uf != "DF":
                    self.e[uf].setdefault("prog", {}).setdefault("cid", {})[chave_] = ls

    # ------------------------------------------------------------------ requisitos fiscais (CAUC)
    def requisitos(self):
        """O que cada prefeitura e cada governo de estado tem a comprovar no CAUC: na ficha, os códigos; em uf/, a conta das prefeituras do
        estado e o que falta em cada uma, que as duas fichas dividem. Sem o arquivo, a ficha sai sem o quadro."""
        self.cauc = d = cauc.ler(self.base)
        if not d:
            return
        por_uf = defaultdict(list)
        for i, x in self.T.lista.items():
            por_uf[x["uf"]].append(i)
            if i in d["entes"]:
                self.f[i]["cauc"] = d["entes"][i]
        for uf, ids in por_uf.items():
            if ids[0][:2] in d["entes"]:
                self.e[uf]["cauc"] = d["entes"][ids[0][:2]]
            if (c := cauc.conta(d, ids))["n"]:
                self.uf[uf]["cauc"] = c | {"cidades": {i: d["entes"][i] for i in ids if d["entes"].get(i)}}

    def _por_habitante(self, gs, pop):
        """Os quatro programas em relação à população de um estado ou do país (gs = a parte "prog" de cada estado): famílias do Bolsa Família e moradias
        do Minha Casa, Minha Vida por mil habitantes, valor do Novo PAC por habitante e médicos do Mais Médicos por 10 mil. E, do Bolsa Família, a parte
        dos moradores que vive em família atendida e o valor médio por família."""
        gs, r = [g for g in gs if g], {}
        if not pop:
            return r
        if bf := [g["bf"] for g in gs if g.get("bf")]:
            fam, pes, val = (sum(x[k] or 0 for x in bf) for k in ("familias", "pessoas", "valor"))
            r |= {"bf": round(1000 * fam / pop, 1), "pessoas": round(100 * pes / pop, 1), "media": _r(val / fam) if fam else None}
        if self.tem["mcmv"]:
            r["casas"] = round(1000 * sum(((g.get("mcmv") or {}).get("ogu") or {}).get("uh") or 0 for g in gs) / pop, 1)
        if self.pac_ok:
            r["pac"] = _i(sum((g.get("pac") or {}).get(k, [0, 0])[1] for g in gs for k in ("municipios", "outros")) / pop)
        if self.tem["mais_medicos"]:
            r["medicos"] = round(10000 * sum(o for g in gs for _, o in (g.get("mm") or {}).values()) / pop, 1)
        return r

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
            linhas = q(f"""select m.ibge, m.uf, sq, nome, urna, partido, v.votos from {el} e join mun m using (tse) left join read_parquet('{ver}') v using (tse, sq)
                           where cargo = 13 order by 1, v.votos desc nulls last, urna, sq""")
        else:
            linhas = q(f"select m.ibge, m.uf, sq, nome, urna, partido, null from {el} e join mun m using (tse) where cargo = 13 order by 1, urna, sq")
        ca, vo = (f"read_parquet('{self.base}/eleicoes/{x}_2026.parquet')" for x in ("candidatos", "votos"))
        # vereador que concorreu a deputado em 2026: o mesmo nome civil no mesmo estado, quando só há um de cada lado
        n_ver = Counter((uf, chave_busca(nome)) for _, uf, _, nome, *_ in linhas)
        dep = defaultdict(list)
        for sq, uf, nome, cargo, sit in q(f"select distinct sq, uf, nome, cargo, situacao from {ca} where cargo in (6, 7, 8)"):
            dep[(uf, chave_busca(nome))].append((sq, cargo, (sit or "").startswith("ELEITO")))
        self.ver_sq, de_vereador = defaultdict(list), {}
        for i, uf, sq, nome, urna, part, votos in linhas:
            k = (uf, chave_busca(nome))
            d = dep.get(k, []) if n_ver[k] == 1 else []
            if len(d) == 1:
                de_vereador[d[0][0]] = i
            self.f[i].setdefault("vereadores", []).append([nome_urna(urna), partido(part), votos] + ([1 if d[0][1] == 6 else 2] if len(d) == 1 and d[0][2] else []))
            self.ver_sq[i].append(sq)
        cand, dados = {}, {}
        for sq, cargo, turno, uf, nome, urna, part, sit, votos in q(f"select sq, cargo, turno, uf, nome, urna, partido, situacao, votos::bigint from {ca} order by turno"):
            pid = self.pid_sq.get(sq)
            p = m.parl.get(pid) or {}
            eleito = (sit or "").startswith("ELEITO") or sit == "MÉDIA"
            cand[(sq, turno)] = [p.get("nome") or nome_urna(urna), partido(part), pid, 1 if eleito else 0]
            dados[sq] = [cand[(sq, turno)][0], partido(part), cargo, 1 if eleito else 2 if sit == "SUPLENTE" else 0, pid, 1 if p.get("em_exercicio") else 0, de_vereador.get(sq)]
            if pid:
                v = self.votos_parl.setdefault(pid, {"cargo": CARGOS[cargo], "uf": uf, "partido": partido(part)})
                v[f"t{turno}"] = {"votos": votos, "situacao": sit}
        con.execute(f"""create table v26 as select m.ibge, m.uf, v.cargo, v.turno, v.sq, v.votos::bigint as votos, sum(v.votos) over (partition by m.ibge, v.cargo, v.turno)::bigint as total
                        from {vo} v join mun m using (tse)""")
        self.cand_sq = defaultdict(list)          # uf → números, na ordem da lista de uf/<UF>.json e da folha de fotos
        pos = {}

        def candidato(uf, sq):
            if sq not in pos:
                pos[sq] = len(self.cand_sq[uf])
                self.cand_sq[uf].append(sq)
                self.uf[uf]["cand"].append(dados[sq])
            return pos[sq]

        def bloco(linhas, alvo):
            for k, cargo, turno, sq, votos, total, n in linhas:
                c = cand[(sq, turno)]
                b = alvo[k].setdefault("v26", {}).setdefault(f"{CARGOS[cargo]}{turno if cargo in (1, 3) else ''}", {"total": total, "n": n, "c": []})
                b["c"].append([c[0], c[1], votos, c[2], c[3]])

        def deputados(linhas, alvo, uf_de):
            for k, cargo, sq, votos, total, n in linhas:
                alvo[k].setdefault(DEPUTADOS[cargo], {"total": total, "n": n, "l": []})["l"].append([candidato(uf_de(k), sq), votos])
        bloco(q("""select ibge, cargo, turno, sq, votos, total, count(*) over (partition by ibge, cargo, turno) from v26 where cargo in (1, 3, 5)
                qualify row_number() over (partition by ibge, cargo, turno order by votos desc, sq) <= 8 order by ibge, cargo, turno, votos desc, sq"""), self.f)
        con.execute("""create table s26 as with s as (select uf, cargo, turno, sq, sum(votos)::bigint as votos from v26 group by all)
                select *, sum(votos) over (partition by uf, cargo, turno)::bigint as total, count(*) over (partition by uf, cargo, turno) as n from s""")
        bloco(q("""select uf, cargo, turno, sq, votos, total, n from s26 where cargo in (1, 3, 5)
                qualify row_number() over (partition by uf, cargo, turno order by votos desc, sq) <= 8 order by uf, cargo, turno, votos desc, sq"""), self.e)
        eleitos = {sq for sq, d in dados.items() if d[3] == 1}
        deputados([x for x in q("select uf, cargo, sq, votos, total, n from s26 where cargo in (6, 7, 8) order by uf, cargo, votos desc, sq") if x[2] in eleitos], self.e, lambda uf: uf)
        deputados(q(f"""select ibge, cargo, sq, votos, total, count(*) over (partition by ibge, cargo) from v26 where cargo in (6, 7, 8)
                qualify row_number() over (partition by ibge, cargo order by votos desc, sq) <= {N_DEPUTADOS} order by uf, ibge, cargo, votos desc, sq"""), self.f, lambda i: self.T.lista[i]["uf"])
        # presidente: os dois primeiros do turno decisivo, por município, estado e país
        turno = q("select max(turno) from v26 where cargo = 1")[0][0]
        dois = [sq for (sq,) in q(f"select sq from v26 where cargo = 1 and turno = {turno} group by 1 order by sum(votos) desc limit 2")]
        if len(dois) == 2:
            brasil = dict(q(f"select sq, votos from read_parquet('{self.base}/eleicoes/candidatos_2026.parquet') where cargo = 1 and turno = {turno}"))   # com o exterior
            parte = lambda sq, grupo, t=turno: dict(q(f"select {grupo}, round(100.0 * sum(votos) filter (sq = '{sq}') / sum(votos), 2) from v26 where cargo = 1 and turno = {t} group by 1"))
            self.pres = {"turno": turno, "cands": [cand[(sq, turno)][:2] for sq in dois], "br": [round(100.0 * brasil[sq] / sum(brasil.values()), 2) for sq in dois]}
            ufs = [parte(sq, "uf") for sq in dois]
            self.pres["uf"] = {uf: [x.get(uf) for x in ufs] for uf in ufs[0]}
            self.votos_pres = {}                        # "pres" e "pres1" → cidade → (votos do primeiro candidato, votos válidos), para somar por região
            for t in range(1, turno + 1):
                campo = "pres" if t == turno else f"pres{t}"
                for i, v in parte(dois[0], "ibge", t).items():
                    self.lin[i][campo] = round(v, 1) if v is not None else None
                self.votos_pres[campo] = {i: (int(v or 0), int(total)) for i, v, total in q(f"select ibge, sum(votos) filter (sq = '{dois[0]}'), sum(votos) from v26 where cargo = 1 and turno = {t} group by 1")}
            # o mais votado, turno a turno, no país (com o exterior) e em cada estado: é com isso que a cidade se compara
            self.pres["turnos"] = {}
            for t in range(1, turno + 1):
                pais = dict(q(f"select sq, votos from read_parquet('{self.base}/eleicoes/candidatos_2026.parquet') where cargo = 1 and turno = {t}"))
                self.pres["turnos"][t] = {"br": round(100.0 * pais[dois[0]] / sum(pais.values()), 2), "uf": parte(dois[0], "uf", t)}
        con.execute("create table ps(sq varchar, pid varchar)")
        con.executemany("insert into ps values (?, ?)", list(self.pid_sq.items()))
        self.votos_mun = defaultdict(dict)       # pid → ibge → [votos, total do cargo no município], 1º turno
        self.mun_votos = defaultdict(dict)       # ibge → pid → [votos, total]
        for pid, i, votos, total in q("select pid, ibge, votos, total from v26 join ps using (sq) where turno = 1"):
            self.votos_mun[pid][i] = [votos, int(total)]
            self.mun_votos[i][pid] = [votos, int(total)]

    def historico(self):
        """Prefeitos desde 2004 e PT no 2º turno para presidente desde 2002 (pedido do André de 26/12/2026). O passado vem da fonte `historico`; a eleição
        de 2024 e a de 2026, da fonte `eleicoes`."""
        if not (self.tem["historico"] and self.tem["eleicoes"]):
            return
        q, arq = self.q, lambda fonte, nome: f"read_parquet('{self.base}/{fonte}/{nome}.parquet')"
        # [ano da eleição de outubro, data, turno, suplementar, nome de urna, partido na época, % dos votos válidos, nome completo se o de urna não basta],
        # da mais nova para a mais antiga
        com_votos = os.path.exists(os.path.join(self.base, "eleicoes", "prefeitos_2024.parquet"))      # o dado anterior pode não ter o arquivo
        votos = arq("eleicoes", "prefeitos_2024") if com_votos else "(select null::varchar as tse, null::date as data, null::integer as turno, null::varchar as sq, null::bigint as votos, null::bigint as total)"
        for i, ano, data, turno, supl, urna, nome, part, parte in q(f"""
                with h as (select ano, tse, data, turno, suplementar, urna, nome, partido, votos, total from {arq("historico", "prefeitos")}
                           union all
                           select 2024, e.tse, coalesce(v.data, e.data), v.turno, e.suplementar, e.urna, e.nome, e.partido, v.votos, v.total
                           from {arq("eleicoes", "eleitos_2024")} e left join {votos} v using (tse, sq) where e.cargo = 11)
                select m.ibge, ano, data, turno, suplementar, urna, nome, partido, round(100.0 * votos / total, 1) from h join mun m using (tse) order by m.ibge, data desc"""):
            curto, inteiro = nome_no_historico(urna, nome)
            self.f[i].setdefault("prefeitos", []).append([ano, data.isoformat(), turno, 1 if supl else 0, curto, partido(part), parte] + ([inteiro] if inteiro else []))
        # quem disputou a eleição seguinte já como prefeito, sem ser o eleito: ano do mandato → [nome, partido, mulher, era o vice]
        for i, ano, urna, nome, part, mulher, vice in q(f"select m.ibge, ano, urna, nome, partido, mulher, vice from {arq('historico', 'no_cargo')} join mun m using (tse) order by 1, 2"):
            curto, inteiro = nome_no_historico(urna, nome)
            self.f[i].setdefault("assumiu", {})[ano] = [inteiro or curto, partido(part), 1 if mulher else 0, 1 if vice else 0]
        # PT no 2º turno: a cidade guarda só os percentuais, na ordem de `anos`; o candidato, o país (com o exterior) e os estados vão em comparar.json
        pt = self.resumo["historico"].get("pt") or {}
        if not pt or not getattr(self, "pres", None):
            return
        linhas = q(f"select m.ibge, m.uf, ano, votos, total from {arq('historico', 'presidente_pt')} join mun m using (tse)")
        nomes, br = {int(a): nome_urna(x["nome"]).split()[-1] for a, x in pt.items()}, {int(a): round(100 * x["votos"] / x["total"], 2) for a, x in pt.items()}
        novo = q(f"select sq, urna, partido, votos from {arq('eleicoes', 'candidatos_2026')} where cargo = 1 and turno = 2")
        if do_pt := next((x for x in novo if partido(x[2]) == "PT"), None):
            linhas += q(f"select ibge, uf, 2026, coalesce(sum(votos) filter (sq = '{do_pt[0]}'), 0), any_value(total) from v26 where cargo = 1 and turno = 2 group by ibge, uf")
            nomes[2026], br[2026] = nome_urna(do_pt[1]).split()[-1], round(100 * do_pt[3] / sum(x[3] for x in novo), 2)
        anos, uf = sorted(nomes), defaultdict(lambda: defaultdict(lambda: [0, 0]))
        cidade = defaultdict(dict)
        for i, sigla, ano, v, t in linhas:
            cidade[i][ano] = round(100 * int(v) / int(t), 1)
            uf[sigla][ano][0] += int(v)
            uf[sigla][ano][1] += int(t)
        for i, x in cidade.items():
            self.f[i]["pt"] = [x.get(a) for a in anos]
        self.pres["pt"] = {"anos": anos, "nomes": [nomes[a] for a in anos], "br": [br[a] for a in anos], "uf": {s: [round(100 * x[a][0] / x[a][1], 2) if x[a][1] else None for a in anos] for s, x in sorted(uf.items())}}

    # ------------------------------------------------------------------ parlamentar × município, lado a lado
    def _senado_da_posse(self, uf):
        """[data, [[nome, partido, código na ficha]], [códigos]]: quem ocupa as cadeiras do estado no Senado quando a próxima legislatura tomar posse, já com
        o suplente de quem se elegeu governador, e quem está hoje na vaga e termina o mandato ali. Depois da posse, a bancada em exercício diz o mesmo, e
        isto sai."""
        m, posse = self.m, self.m.cfg.get("posse_legislatura_seguinte")
        if not posse or m.hoje.isoformat() >= posse:
            return None
        no_lugar = {x["id"]: x["suplente"] for x in getattr(m, "suplentes_2027", [])}
        urna = {chave_busca(c[0]): c[3] for c in ((self.e[uf].get("v26") or {}).get("senador") or {}).get("c") or []}
        ls = []
        for e in getattr(m, "eleitos_senado", []):
            if e["uf"] == uf:
                pid = f"senado-{e['sen_id']}"
                nome = no_lugar.get(pid) or (m.parl[pid]["nome"] if pid in m.parl else e["nome"])
                ls.append([nome, partido(e["partido"]), None if pid in no_lugar else pid if pid in m.parl else urna.get(chave_busca(e["nome"]))])
        ficam = {x[2] for x in ls}
        saem = [pid for pid, p in m.parl.items() if p["casa"] == "senado" and p.get("em_exercicio") and p.get("uf") == uf and pid not in ficam and (p.get("mandato_ate") or posse) < posse]
        return [posse, sorted(ls, key=lambda x: chave_busca(x[0])), saem] if ls else None

    def lado_a_lado(self):
        m = self.m
        self.parl_mun = {}
        # a bancada federal em exercício do estado; a ficha da cidade guarda só os votos de cada um, por posição nesta lista
        for uf, x in self.uf.items():
            no_estado = defaultdict(float)
            for linha in self.e[uf].get("emd") or []:
                pid = self.nomes["autores"].lista[linha[3]][1]
                if pid:
                    no_estado[pid] += linha[4]
            ls = [[pid, p["nome"], p.get("partido"), p["casa"], (self.votos_parl.get(pid) or {}).get("cargo"), _i(no_estado.get(pid))] for pid, p in m.parl.items()
                  if p.get("em_exercicio") and p.get("uf") == uf]
            x["banc"] = sorted(ls, key=lambda y: (y[3], chave_busca(y[1])))
            self.e[uf]["senado_posse"] = self._senado_da_posse(uf)
        for i in self.f:
            votos = getattr(self, "mun_votos", {}).get(i, {})
            ls = [[k, votos[b[0]][0]] for k, b in enumerate(self.uf[self.T.lista[i]["uf"]]["banc"]) if b[0] in votos]
            if ls:
                self.f[i]["votos_banc"] = ls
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

    def _busca_prefeitos(self, estados):
        """Quem a busca acha por "prefeito de Caruaru" ou "João Campos". Uma pessoa por posição, em colunas e na ordem do código do município: o
        código vai como a diferença para o anterior, e o arquivo cai de 105 para 70 KB comprimidos.
        situacao: 0 a confirmar (o nome é o de quem foi eleito), 1 no cargo, 2 vice no exercício, 3 interino, 4 eleito que saiu, 5 eleito afastado.
        mulher: 0, 1 ou - (o TSE não informa). resto: as palavras do nome completo que o de urna não tem, para "sandro mabel" achar Mabel.
        ano: o da eleição, só quando não é 2024. governadores: [estado, nome, partido], os eleitos em 2026."""
        l = []
        for i in sorted(self.T.lista):
            p, c = self.f[i].get("prefeito") or {}, self.f[i].get("no_cargo") or {}
            sit = 0 if not c.get("nome") else {"a_confirmar": 0, "vice_exercicio": 2, "interino": 3}.get(c["situacao"], 1)
            if sit:
                l.append((i, c["nome"], c["partido"], sit, c.get("mulher"), c.get("nome_completo"), 2024))
            if p and (not sit or c["situacao"] not in ("eleito", "suplementar")):
                l.append((i, p["urna"] or p["nome"], p["partido"], 0 if not sit else 5 if sit == 2 else 4, p.get("mulher"), p["nome"], int(p["data"][:4])))

        def resto(completo, nome):
            tem = set(chave_busca(nome).split()) | {"de", "da", "do", "das", "dos", "e"}
            return " ".join(x for x in chave_busca(completo).split() if x not in tem)

        ids = [int(x[0]) for x in l]
        return {"id": [a - b for a, b in zip(ids, [0] + ids)], "nome": "|".join(x[1] for x in l), "partido": "|".join(x[2] or "" for x in l),
                "situacao": "".join(str(x[3]) for x in l), "mulher": "".join("-" if x[4] is None else str(int(x[4])) for x in l),
                "resto": "|".join(resto(x[5], x[1]) for x in l), "ano": {k: x[6] for k, x in enumerate(l) if x[6] != 2024},
                "governadores": [[x[0], x[11][0], x[11][1]] for x in estados if x[11]]}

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
        self.centro, self.malha = {}, malha
        for uf in self.uf:
            self.uf[uf]["contorno"], centros = mapas.encarte(malha, uf, [i for i, x in self.T.lista.items() if x["uf"] == uf])
            self.centro.update(centros)
        # o lugar na região: a janela de cada ficha e os quadros que elas dividem; sem a base cartográfica, só as divisas
        carta = regiao.ler(self.base)
        municipios, estados = regiao.contornos(malha, self.T.lista)
        janelas = regiao.vistas(municipios, estados, carta["pais"])
        regiao.gerar(carta, municipios, estados, self.T.lista, janelas, self.saida, self.gravar)
        for vista, alvo in zip(janelas, (self.f, self.e)):
            for k, x in vista.items():
                alvo[k]["mapa"] = {**x, "v": [x["v"][c] for c in ("z", "k", "x", "y")]}
        hab = {i: (self.lin[i]["rep"] / x["pop"] if self.lin[i].get("rep") and x["pop"] else None) for i, x in self.T.lista.items()}
        numeros = {i: [x["pop"], self.lin[i].get("rep"), self.lin[i].get("emp_ano"), self.lin[i].get("bf"), self.lin[i].get("cargo_part")] for i, x in self.T.lista.items()}
        com_contorno = {i: x for i, x in self.T.lista.items() if i in malha["min"]}
        mapas.gerar(malha, self.saida, self.gravar, com_contorno, numeros, hab)
        e = self.nac.get("empenhos") or {}
        mapas.pontos(malha, self.saida, self.gravar, com_contorno, getattr(self, "novos", []), {k: e.get(k) for k in ("de", "ate", "com", "sem", "municipios")})
        self.tem_mapa = True

    def _fotos(self):
        uf_de, maiores = (lambda i: self.T.lista[i]["uf"]), (lambda i: -(self.T.lista[i]["pop"] or 0))
        arg, por_ano = (self.m.hoje,), {}
        for i, f in self.f.items():
            c = f["no_cargo"].pop("candidatura", None) if f.get("no_cargo") else None
            if c:
                f["no_cargo"]["mulher"] = c["mulher"]         # só para escrever "prefeita", "eleita"; sem candidatura achada, o texto fica neutro
                por_ano.setdefault(c["ano"], {})[i] = c["sq"]
        for uf in fotos_tse.governadores(self.base, self.saida, *arg):
            self.e[uf]["foto"] = 1
        for ano, alvo in sorted(por_ano.items()):
            for i in fotos_tse.retratos(self.base, self.saida, "pref", ano, alvo, uf_de, maiores, *arg):
                self.f[i]["no_cargo"]["foto"] = 1
        for uf, sem in fotos_tse.folhas(self.base, self.saida, "cand", 2026, getattr(self, "cand_sq", {}), lambda uf: uf, lambda uf: uf, *arg).items():
            self.uf[uf]["cand_sem_foto"] = sem
        for i, sem in fotos_tse.folhas(self.base, self.saida, "ver", 2024, getattr(self, "ver_sq", {}), uf_de, maiores, *arg).items():
            self.f[i]["ver_sem_foto"] = sem

    # ------------------------------------------------------------------ o que as fichas do estado dividem
    CAMPOS_UF = ["id", "nome", "pop", "pref", "part", "sit", "rep", "em", "bf", "pib", "pres1", "pres", "x", "y", "idh", "idade", "renda", "area", "dens", "casas", "pac", "medicos"]

    def _linha_uf(self, i):
        """Uma cidade nos mapas, tabelas e réguas: repasses, emendas e PIB por habitante (o que o IBGE publica), Bolsa Família por mil habitantes,
        IDHM, idade mediana e renda; moradias contratadas por mil habitantes, Novo PAC por habitante e médicos por 10 mil."""
        x, n, pop = self.T.lista[i], self.lin[i], self.T.lista[i]["pop"]
        hab = lambda v, c=0, k=1: None if v is None or not pop else round(k * v / pop, c) if c else _i(k * v / pop)
        sit = (self.f[i].get("no_cargo") or {}).get("situacao")
        # Brasília e Noronha não têm prefeitura: o dinheiro entra pelo governo do Distrito Federal ou do estado, e o número por habitante enganaria
        sem = i in SEM_PREFEITURA
        return [i, x["nome"], pop, n.get("cargo"), n.get("cargo_part"), {"a_confirmar": 0}.get(sit, 1) if sit else None, None if sem else hab(n.get("rep")),
                None if sem else hab(self.emh.get(i, 0 if self.emh else None)), hab(n.get("bf"), 1, 1000), self.pib_hab.get(i), n.get("pres1"), n.get("pres")] + list(getattr(self, "centro", {}).get(i) or [None, None]) + self._basicos(i, x) \
            + [hab(n.get("mcmv", 0), 1, 1000) if self.tem["mcmv"] else None, hab(n.get("pac_v", 0)) if self.pac_ok and not sem else None, hab(n.get("mm", 0), 1, 10000) if self.tem["mais_medicos"] else None]

    def _basicos(self, k, x):
        """IDHM, idade mediana, renda por pessoa, área e densidade (pela população do Censo) de uma cidade ou de um estado."""
        area, censo = x.get("area"), x.get("censo")
        return list(getattr(self, "numeros_perfil", {}).get(k) or [None] * 3) + [area and round(area, 1 if area < 100 else None), round(censo / area, 1) if area and censo else None]

    def _parecidas(self):
        """Quanto recebe por habitante a cidade do meio entre as parecidas: as outras capitais ou as 25 de população mais próxima no estado
        (as mesmas da régua da ficha, em site/js/paginas/municipio.js)."""
        lista, por_uf = self.T.lista, defaultdict(list)
        for i, x in sorted(lista.items(), key=lambda z: -(z[1]["pop"] or 0)):
            if x["pop"] and i != mapas.NORONHA:
                por_uf[x["uf"]].append(i)
        j = self.anos.index(self.ano_cheio) if self.tem["transferencias"] else None
        rep = {i: {b: v[j] / x["pop"] for b, v in (self.f[i].get("rep") or {}).get("blocos") or []} for i, x in lista.items() if x["pop"]} if j is not None else {}
        em = {i: {t: por[i][0] / x["pop"] for t, por in getattr(self, "emh_tipo", {}).items() if t != "*" and i in por} for i, x in lista.items() if x["pop"]}
        capitais = sorted(CAPITAIS & set(lista))
        for i, x in lista.items():
            if not x["pop"] or i in SEM_PREFEITURA:
                continue
            grupo = [k for k in capitais if k != i and k not in SEM_PREFEITURA] if i in CAPITAIS else sorted((k for k in por_uf[x["uf"]] if k != i), key=lambda k: abs(math.log(lista[k]["pop"] / x["pop"])))[:N_PARECIDAS]
            if len(grupo) < 4:
                continue
            meio = lambda por: {k: v for k in {k for g in grupo for k in por.get(g, {})} | set(por.get(i, {})) if (v := _i(statistics.median(por.get(g, {}).get(k, 0) for g in grupo))) > 0}
            self.f[i]["parecidas"] = {k: dict(sorted(v.items())) for k, v in (("rep", meio(rep)), ("em", meio(em))) if v}

    def _dividido(self):
        linhas = {i: self._linha_uf(i) for i in self.T.lista}
        for uf, x in self.uf.items():
            x["prog"] = self._por_habitante([self.e[uf].get("prog")], self.e[uf]["pop"])
            x["campos"], x["mun"] = self.CAMPOS_UF, [linhas[i] for i, y in sorted(self.T.lista.items(), key=lambda z: -(z[1]["pop"] or 0)) if y["uf"] == uf]
            self.gravar(self.saida, f"uf/{uf}.json", x)
        est = []
        for uf, e in self.e.items():
            pop, rep, bf = e["pop"], None, ((e.get("prog") or {}).get("bf") or {}).get("familias")
            if self.tem["transferencias"]:
                j = self.anos.index(self.ano_cheio)
                rep = sum((e.get(k) or {}).get("total", [0] * (j + 1))[j] for k in ("rep", "rep_mun"))
            em = sum(a[1] for a in e.get("em_anos") or [])
            est.append([uf, e["nome"], pop, _i(rep / pop) if rep and pop else None, _i(em / pop) if em and pop else None, round(1000 * bf / pop, 1) if bf and pop else None, self.pib_hab.get(uf)]
                       + self._basicos(uf, e) + [self.uf[uf]["prog"].get(k) for k in ("casas", "pac", "medicos")]
                       + [round(100 * self.gov_uf[uf][0] / self.gov_uf[uf][1], 1) if self.gov_uf.get(uf, [0, 0])[1] else None])
        self.gravar(self.saida, "comparar.json", {"campos": self.CAMPOS_UF, "capitais": [linhas[i] for i in sorted(CAPITAIS) if i in linhas], "estados": est,
                                                  "campos_estados": ["uf", "nome", "pop", "rep", "em", "bf", "pib", "idh", "idade", "renda", "area", "dens", "casas", "pac", "medicos", "gov"], "pres": getattr(self, "pres", None)})
        self.gravar(self.saida, "nomes.json", {k: v.lista for k, v in self.nomes.items()} | {"dia_zero": DIA_ZERO.isoformat(), "emendas_desde": EMENDAS_DESDE})
        for uf, e in self.e.items():
            self.gravar(self.saida, f"estado_emendas/{uf}.json", {"uf": uf, "linhas": e.pop("emd", [])})

    def _regioes(self):
        """Os mesmos números das cidades, somados por região imediata e intermediária do IBGE (pedido do André de 30/12/2026)."""
        lista, tem = self.T.lista, self.tem
        campo = lambda k, vale: {i: n.get(k) for i, n in self.lin.items()} if vale else None
        ult = lambda i, k: next(iter((self.P.v.get(i, {}).get(k) or {}).values()), None)
        por_tipo = getattr(self, "emh_tipo", {})
        d = {"pop": {i: x["pop"] for i, x in lista.items()}, "censo": {i: x["censo"] for i, x in lista.items()}, "pib": {i: x["pib"] for i, x in lista.items()}, "pib_hab": self.pib_hab,
             "emp": {i: v[0] for i, v in por_tipo["*"].items()} if por_tipo else None, "pago": {i: v[1] for i, v in por_tipo["*"].items()} if por_tipo else None,
             "rep": campo("rep", tem["transferencias"]), "bf": campo("bf", tem["bolsa_familia"]), "mcmv": campo("mcmv", tem["mcmv"]), "mcmv_ent": campo("mcmv_ent", tem["mcmv"]),
             "pac_v": campo("pac_v", self.pac_ok), "mm": campo("mm", tem["mais_medicos"]), "votos": getattr(self, "votos_pres", {}).get("pres"), "votos1": getattr(self, "votos_pres", {}).get("pres1")}
        if self.P:
            d |= {"idh": {i: self.numeros_perfil[i][0] for i in lista}, "renda": {i: ult(i, "renda") for i in lista},
                  "faixas": {i: [(ult(i, f"h{k:02d}") or 0) + (ult(i, f"m{k:02d}") or 0) for k in range(21)] for i in lista if ult(i, "h00") is not None}}
        return regioes.gerar(lista, d, por_tipo, self.malha, self.saida, self.gravar)

    # ------------------------------------------------------------------ gravação
    def fechar(self):
        m = self.m
        self.no_cargo()
        self.desenhos()
        self._parecidas()
        ids = [k for k in ("municipios", "transferencias", "empenhos", "eleicoes", "historico", "bolsa_familia", "mcmv", "mais_medicos", "novo_pac") if k == "municipios" or self.tem[k]]
        ids += ["cauc"] if self.cauc else []
        ids += ["mapas"] + (["carta"] if self.T.tem("carta") else []) if self.tem_mapa else []
        ids += ["perfil"] if self.P else []
        ids += [k for k in ("prefeitos_tse", "cadsuas", "digisus", "diarios_municipais", "noticias_prefeitos", "sites_prefeituras") if os.path.exists(os.path.join(m.base, k, "_coleta.json"))]
        fontes = {k: self.fonte(k) for k in [*ids, "camara"]}
        ref = {
            "ibge": self.anos_ibge | {"pib_hab": self.pib_hab.get("BR")},
            "rep": self.tem["transferencias"] and {"anos": self.anos, "ano": self.anos[-1], "meses": self.meses, "incompletos": self.incompletos, "ano_cheio": self.ano_cheio, "blocos": dict(BLOCOS)},
            "em": bool(getattr(self, "emendas_ate", None)) and {"ate": self.emendas_ate, "anos": self.anos_em, "ano": self.ano_em, "df": self.em_df},
            "bf": self.tem["bolsa_familia"] and {"meses": self.meses_bf},
            "mcmv": self.tem["mcmv"] and {"ogu": self.resumo["mcmv"].get("referencia_ogu"), "fgts": self.resumo["mcmv"].get("referencia_fgts")},
            "mm": self.tem["mais_medicos"] and {"em": self.resumo["mais_medicos"].get("referencia")},
            "pac": self.pac_ok and {"em": self.resumo["novo_pac"].get("lista_de")},
            "cauc": self.cauc and {"em": self.cauc["em"], "itens": cauc.itens(self.cauc), "fora": self.cauc["fora"], "br": cauc.conta(self.cauc, self.T.lista),
                                   "estados": sum(1 for i, x in self.cauc["entes"].items() if len(i) == 2 and x)},
            "prog": self._por_habitante([e.get("prog") for e in self.e.values()], sum(e["pop"] or 0 for e in self.e.values())),
            "perfil": self.P and self.P.ref(),
            "fontes": fontes, "ano": self.ano, "fonte_bancada": self.fonte("camara", "senado")}
        self.gravar(self.saida, "municipios_ref.json", ref)
        self._dividido()
        self._regioes()
        for i, f in self.f.items():
            if i in self.manchetes:
                f["manchetes"] = self.manchetes[i]
            self.gravar(self.saida, f"municipio/{i}.json", f)
        for uf, e in self.e.items():
            self.gravar(self.saida, f"estado/{uf}.json", e)
        campos = ["id", "nome", "uf", "pop", "pib", "rep", "rep_ano", "emp_ano", "emp", "bf", "mcmv", "mm", "pac", "pref", "pref_part", "pref_supl"]
        cargo = ["cargo_sit", "cargo", "cargo_part", "cargo_part_atual", "cargo_desde", "cargo_em", "cargo_fontes", "cargo_grau", "cargo_motivo"] if self.cobertura else []
        # PIB por habitante, IDH, idade mediana, renda e parte dos moradores com esgoto na rede: colorem o mapa do país e entram na lista
        perfil, basicos = ["pib_hab"] + (["idh", "idade", "renda", "esgoto"] if self.P else []), getattr(self, "numeros_perfil", {})
        linhas = []
        for i, x in self.T.lista.items():
            n = self.lin[i]
            linhas.append([i, x["nome"], x["uf"], x["pop"], x["pib"]] + [n.get(c) for c in campos[5:-1]] + [1 if n.get("pref_supl") else 0] + [n.get(c) for c in cargo]
                          + [self.pib_hab.get(i)] + (basicos[i] + [self.P.censo(i, "esg_rede")] if self.P else []))
        est, comp = [], []
        no_cargo = defaultdict(Counter)
        for i, n in self.lin.items():
            if n.get("cargo_part"):
                no_cargo[self.T.lista[i]["uf"]][n["cargo_part"]] += 1
        for uf, e in self.e.items():
            rep = e.get("rep") or {}
            rm = e.get("rep_mun") or {}
            j = self.anos.index(self.ano_cheio) if self.tem["transferencias"] else None
            est.append([uf, e["nome"], e["regiao"], e["n_municipios"], e["pop"], e["pib"], rep["total"][j] if rep else None, rm["total"][j] if rm else None,
                        ((e.get("prog") or {}).get("bf") or {}).get("familias")])
            # quem foi eleito governador em 2026: nome, partido, porcentagem dos votos válidos, turno da decisão e se há foto
            v26, gov = e.get("v26") or {}, None
            for turno in (2, 1):
                urna = v26.get(f"governador{turno}") or {}
                g = gov is None and next((c for c in urna.get("c") or [] if c[4]), None)
                if g:
                    gov = [g[0], g[1], round(100 * g[2] / urna["total"], 1), turno, 1 if e.get("foto") else 0]
            ea = next((a for a in e.get("em_anos") or [] if a[0] == getattr(self, "ano_em", None)), None)
            comp.append([uf, e["nome"], e["regiao"], e["n_municipios"], e["pop"], e["pib"], est[-1][6], est[-1][7], ea[1] if ea else None, ea[2] if ea else None,
                         est[-1][8], gov, no_cargo[uf].most_common(3), self.pib_hab.get(uf)] + (basicos[uf] if self.P else []))
        self.gravar(self.saida, "estados.json", {"campos": ["uf", "nome", "regiao", "municipios", "pop", "pib", "rep", "rep_mun", "em", "em_pago", "bf", "gov", "pref", "pib_hab"] + (["idh", "idade", "renda"] if self.P else []), "linhas": comp})
        self.gravar(self.saida, "municipios.json", {
            "campos": campos + cargo + perfil, "linhas": linhas, "estados": est, "prefeitos": self.cobertura,
            "campos_estados": ["uf", "nome", "regiao", "municipios", "pop", "pib", "rep", "rep_mun", "bf"],
            "sem_municipio": getattr(self, "sem_mun", []), "nacional": self.nac})
        # a mesma lista em duas partes, por coluna, para a página abrir antes: primeiro o que a frase, o mapa e os gráficos usam; depois, o resto
        nomes, em_colunas = campos + cargo + perfil, list(zip(*linhas))
        inteiro = lambda v: int(v) if isinstance(v, float) and v.is_integer() else v
        parte = lambda cs: {"campos": cs, "colunas": [[inteiro(v) for v in em_colunas[nomes.index(c)]] for c in cs]}
        self.gravar(self.saida, "municipios_1.json", parte(PRIMEIRA_PARTE) | {"estados": [[e[0], e[2]] for e in est], "prefeitos": self.cobertura, "sem_municipio": getattr(self, "sem_mun", []), "nacional": self.nac})
        self.gravar(self.saida, "municipios_2.json", parte([c for c in nomes if c not in PRIMEIRA_PARTE]))
        self.gravar(self.saida, "busca_municipios.json", {"itens": [[i, x["nome"], x["uf"]] for i, x in sorted(self.T.lista.items(), key=lambda z: -(z[1]["pop"] or 0))],
                                                          "estados": [[uf, x["nome"]] for uf, x in self.T.ufs.items()]})
        self.gravar(self.saida, "busca_prefeitos.json", self._busca_prefeitos(comp))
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


def gerar(m, saida, gravar, fonte, emendas, metas, gov_uf=None, manchetes=None):
    if not os.path.exists(os.path.join(m.base, "municipios", "municipios.parquet")):
        return {}
    g = _Gerador(m, saida, gravar, fonte, emendas, metas, gov_uf, manchetes)
    for passo in (g.gerais, g.repasses, g.emendas, g.programas, g.requisitos, g.eleicoes, g.historico, g.lado_a_lado):
        passo()
    return g.fechar()
