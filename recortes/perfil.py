"""Perfil da cidade, do estado e do país: quem mora, como vive, de que vive, escola, saúde e receita da prefeitura (coleta/perfil.py).

Cada perfil leva só números, na ordem que `ref()` descreve uma vez para o site inteiro:
  g     gentílico
  n     indicadores do Censo de 2022, na ordem de CENSO
  pir   moradores por sexo e idade: 21 faixas de homens (0 a 4, 5 a 9, ... 100 ou mais) e 21 de mulheres
  set   valor adicionado por setor e impostos, em mil reais, na ordem de SETORES
  idh   [IDHM, educação, longevidade, renda] de cada ano, em milésimos; as três partes só vêm do Ipeadata e podem faltar
  ai, af, em   Ideb de cada edição, em décimos: anos iniciais, anos finais e ensino médio
  rede  "m" se o Ideb do ensino fundamental é o da rede municipal, "p" se é o da rede pública inteira (onde não há rede municipal)
  nv, ob       nascidos vivos e óbitos de menores de um ano, por ano
  rec   [receita, impostos e taxas próprios, transferências] de cada ano, em mil reais
  rec_fora   anos que a prefeitura declarou e que ficaram de fora por não se sustentar
Número que a fonte não traz, ou que não se sustenta (receita de um real, transferência maior que a receita, total muito longe
do dos outros anos da própria cidade), vai como nulo.
"""
import json
import os
import statistics

CENSO = ["idade", "envelhecimento", "razao_sexo", "cresc", "urb", "alfab", "superior", "agua", "esg_rede", "esg_fossa", "esg_rud", "lixo", "internet", "renda", "renda_med"]
SETORES = ["pib_agro", "pib_ind", "pib_serv", "pib_adm", "pib_imp"]
N_ANOS_SAUDE = 10
RECEITA_HAB = (500, 100000)          # reais por habitante no ano; fora disso, a declaração da prefeitura ao Tesouro tem erro
DESTOA, VIZINHOS = 2.5, 4            # quantas vezes o ano pode passar, ou ficar abaixo, do que indicam os outros até 4 anos antes e depois
PIRAMIDE = [f"{s}{k:02d}" for s in "hm" for k in range(21)]


def _mil(v):
    return None if v is None else round(v / 1000)


def _curto(v):
    """37.0 → 37: o zero depois da vírgula não vai para o arquivo."""
    return None if v is None else int(v) if v == int(v) else round(v, 2)


class Perfil:
    def __init__(self, con, base, pop):
        """`pop`: {ibge ou uf: habitantes}, para conferir a receita declarada."""
        pasta = os.path.join(base, "perfil")
        self.pop, self.v = pop, {}
        arq = f"read_parquet('{pasta}/perfil.parquet')"
        for loc, chave, anos, valores in con.execute(f"select loc, chave, list(ano order by ano), list(valor order by ano) from {arq} group by 1, 2").fetchall():
            self.v.setdefault(loc, {})[chave] = dict(zip(anos, valores))
        with open(os.path.join(pasta, "gentilico.json"), encoding="utf-8") as f:
            self.gentilico = json.load(f)
        anos = lambda chave, loc: sorted({a for i, x in self.v.items() if loc(i) for a in x.get(chave, ())})
        cidade, estado = (lambda i: len(i) == 7), (lambda i: len(i) == 2 and i != "BR")
        self.a = {"censo": anos("idade", cidade)[-1], "setores": anos("pib_serv", cidade)[-1], "idh": anos("idhm", cidade), "idh_uf": anos("idhm", estado),
                  "ideb": anos("ideb_ai", cidade), "saude": anos("nasc", cidade)[-N_ANOS_SAUDE:], "rec": anos("rec", cidade)}
        # quanto a receita da cidade do meio cresceu desde o primeiro ano: é o que permite comparar um ano com o outro na mesma cidade
        self.cresceu = [1.0]
        for antes, a in zip(self.a["rec"], self.a["rec"][1:]):
            passos = [r[a] / r[antes] for i, x in self.v.items() if cidade(i) and (r := x.get("rec")) and r.get(antes) and r.get(a)]
            self.cresceu.append(self.cresceu[-1] * (statistics.median(passos) if passos else 1))

    def _serie(self, x, chave, anos, conta=None):
        d = x.get(chave) or {}
        ls = [None if d.get(a) is None else conta(d[a]) if conta else d[a] for a in anos]
        return ls if any(v is not None for v in ls) else None

    def _destoa(self, v, k):
        """Quantas vezes a receita do ano `k` está acima ou abaixo do que indicam os anos vizinhos da mesma cidade."""
        perto = [y[0] / self.cresceu[j] for j, y in enumerate(v) if y and j != k and abs(j - k) <= VIZINHOS]
        if len(perto) < 3:
            return 1
        vezes = v[k][0] / self.cresceu[k] / statistics.median(perto)
        return max(vezes, 1 / vezes)

    def _receita(self, i, x):
        """As contas de cada ano e os anos declarados que ficaram de fora. O ano só entra quando se sustenta: valor por habitante
        dentro do possível, partes menores que o todo e total parecido com o dos outros anos da própria cidade."""
        pop, v = self.pop.get(i) or 0, []
        for a in self.a["rec"]:
            t, imp, tr = ((x.get(k) or {}).get(a) for k in ("rec", "rec_imp", "rec_transf"))
            certo = t and pop and RECEITA_HAB[0] <= t / pop <= RECEITA_HAB[1] and tr is not None and 0 < tr <= t and (imp is None or 0 <= imp <= t - tr + 1)
            v.append((t, imp, tr) if certo else None)
        while any(v):                      # o pior sai primeiro, para não fazer o vizinho certo parecer errado
            vezes, k = max((self._destoa(v, k), k) for k, y in enumerate(v) if y)
            if vezes <= DESTOA:
                break
            v[k] = None
        fora = [a for a, y in zip(self.a["rec"], v) if not y and (x.get("rec") or {}).get(a)]
        return ([y and [_mil(z) for z in y] for y in v] if any(v) else None), fora

    def de(self, i):
        x = self.v.get(i)
        if not x:
            return None
        um = lambda chave: next(iter((x.get(chave) or {}).values()), None)
        estado = len(i) == 2
        anos_idh, dez, mil = self.a["idh_uf" if estado else "idh"], (lambda v: round(v * 10)), (lambda v: round(v * 1000))
        idh = [self._serie(x, k, anos_idh, mil) for k in ("idhm", "idhm_e", "idhm_l", "idhm_r")]
        municipal = not estado and self._serie(x, "ideb_ai", self.a["ideb"]) or i == "BR"
        sufixo = "" if municipal else "_pub"
        contas, fora = (None, None) if estado else self._receita(i, x)
        p = {
            "g": self.gentilico.get(i),
            "n": [_curto(um(k)) for k in CENSO],
            "pir": [round(um(k) or 0) for k in PIRAMIDE] if x.get("h00") else None,
            "set": [_mil(um(k)) for k in SETORES] if x.get("pib_serv") else None,
            "idh": [list(z) for z in zip(*(s or [None] * len(anos_idh) for s in idh))] if idh[0] else None,
            "ai": self._serie(x, "ideb_ai" + sufixo, self.a["ideb"], dez), "af": self._serie(x, "ideb_af" + sufixo, self.a["ideb"], dez), "em": self._serie(x, "ideb_em", self.a["ideb"], dez),
            "rede": "m" if municipal else "p",
            "nv": self._serie(x, "nasc", self.a["saude"], round), "ob": self._serie(x, "obit", self.a["saude"], round),
            "rec": contas, "rec_fora": fora if contas and fora else None}
        if i == "BR":                      # o país serve de comparação para a cidade (rede municipal) e para o estado (rede pública)
            p |= {"ai_p": self._serie(x, "ideb_ai_pub", self.a["ideb"], dez), "af_p": self._serie(x, "ideb_af_pub", self.a["ideb"], dez)}
        return {k: v for k, v in p.items() if v is not None}

    def medianas(self, ids):
        """O município do meio do estado: Ideb da rede municipal e parte da receita que vem de transferências, ano a ano."""
        saida = {}
        for k, chave in (("ai", "ideb_ai"), ("af", "ideb_af")):
            por = [[v for i in ids if (v := (self.v.get(i, {}).get(chave) or {}).get(a)) is not None] for a in self.a["ideb"]]
            saida[k] = [round(statistics.median(vs) * 10) if len(vs) >= 5 else None for vs in por]
        rec = [self._receita(i, self.v.get(i, {}))[0] or [] for i in ids]
        por = [[100 * r[k][2] / r[k][0] for r in rec if r and r[k]] for k in range(len(self.a["rec"]))]
        saida["dep"] = [round(statistics.median(vs), 1) if len(vs) >= 5 else None for vs in por]
        return {k: v for k, v in saida.items() if any(x is not None for x in v)}

    def pib_por_habitante(self, ano, pib):
        """O PIB por habitante que o IBGE publica para cada município no ano. O dos estados e o do país não vêm no serviço: são o PIB (`pib`:
        {ibge ou uf: reais}) dividido pela população que o IBGE usou nos municípios. Em 2023, é a do Censo de 2022."""
        cidade = {i: v for i, x in self.v.items() if len(i) == 7 and (v := (x.get("pib_pc") or {}).get(ano))}
        pop = {}
        for i, v in cidade.items():
            if pib.get(i):
                pop[i[:2]] = pop.get(i[:2], 0) + pib[i] / v
        estado = {c: pib[c] / p for c, p in pop.items() if pib.get(c)}
        return cidade | estado | ({"BR": sum(pib[c] for c in estado) / sum(pop[c] for c in estado)} if len(estado) == 27 else {})

    def resumo(self, i):
        """Os números que entram nas réguas e nos mapas: IDHM, idade mediana e renda por pessoa."""
        x = self.v.get(i) or {}
        ult = lambda chave: x[chave][max(x[chave])] if x.get(chave) else None
        idh, idade, renda = ult("idhm"), ult("idade"), ult("renda")
        return [None if idh is None else round(idh, 3), None if idade is None else round(idade), None if renda is None else round(renda)]

    def censo(self, i, chave):
        """Um indicador do Censo, com uma casa: a lista de municípios leva só os que colorem o mapa do país."""
        v = next(iter((self.v.get(i, {}).get(chave) or {}).values()), None)
        return None if v is None else _curto(round(v, 1))

    def ref(self):
        return {**self.a, "indicadores": CENSO, "br": self.de("BR")}


def ler(con, base, pop):
    if not all(os.path.exists(os.path.join(base, "perfil", a)) for a in ("perfil.parquet", "gentilico.json")):
        return None
    return Perfil(con, base, pop)
