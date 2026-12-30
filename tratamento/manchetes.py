"""Que notícia das agências oficiais entra em cada ficha: até três, por regra fixa.

A ligação é a que a própria agência faz, e não uma leitura do assunto (coleta/manchetes.py guarda as citações):
- parlamentar: o nome seguido de partido e estado, como as agências escrevem na primeira citação; a etiqueta da Agência Senado; ou o nome no título;
- projeto: a proposição que a Câmara ou o Senado ligam à notícia; sem essa ligação, a que o texto cita no título ou no começo, ou a única que cita. Na
  Advocacia-Geral da União, também o projeto que deu origem à lei citada: as ações no Supremo tratam da lei, e não do projeto;
- ministério: o que assina a notícia na Agência Gov ("Via MEC"), o da etiqueta da Agência Senado ou o citado no título, na linha de apoio ou no
  primeiro parágrafo;
- cidade: o nome com o estado entre parênteses ("Santarém (PA)") no título, na linha de apoio ou no primeiro parágrafo.

Ficam as três mais novas. A notícia que é uma lista (dezesseis urgências aprovadas, a retrospectiva do ano com quinze nomes, o "acompanhe" que a
agência publica durante a sessão) só entra na ficha que não tem outra. No ministério, uma das três é do Congresso sempre que houver: as do próprio
governo saem todo dia e tomariam o lugar.
Pesquisa e campanha eleitoral não entram. O que a Câmara publica na seção de eleições só conta para o projeto de que trata.
"""
import json
import os
import re

from .nomes import simples
from .pastas import _plano
from .supremo import leis_do_modelo

MAXIMO = 3
# o endereço de cada agência: o recorte leva só o resto dele, e o link da página nunca sai do site dela
AGENCIAS = {"camara": "https://www.camara.leg.br/noticias/", "senado": "https://www12.senado.leg.br/noticias/materias/",
            "gov": "https://agenciagov.ebc.com.br/noticias/", "brasil": "https://agenciabrasil.ebc.com.br/", "agu": "https://www.gov.br/agu/pt-br/comunicacao/noticias/"}
DO_CONGRESSO = ("camara", "senado")
GENTE_DEMAIS, PROJETOS_DEMAIS = 8, 3        # acima disso, a notícia é uma lista
_ABREVIA = {"DOUTOR": "DR", "DOUTORA": "DRA", "PROFESSOR": "PROF", "PROFESSORA": "PROFA", "PASTOR": "PR", "PASTORA": "PRA", "CORONEL": "CEL", "CAPITAO": "CAP",
            "SARGENTO": "SGT", "GENERAL": "GAL", "MISSIONARIO": "MISS", "PADRE": "PE"}
_CAMPANHA = re.compile(r"\b(?:datafolha|quaest|ipec|atlasintel|parana pesquisas|real time big data|pesquisas? (?:eleitora\w+|de intenc\w+)|intenc(?:ao|oes) de votos?|"
                       r"(?:agendas?|debates?|sabatinas?) d[eo]s? (?:president|candidat)\w+|candidat[oa]s? (?:a|ao|aos|as) (?:presidencia|presidente|governo|governador\w*|senado|reeleicao|vice)|"
                       r"pre ?candidat\w+|comicios?)\b")
_AO_VIVO = re.compile(r"[;,:] (?:acompanhe|participe|assista|siga)\b", re.I)
_EM_ELEICOES = re.compile(r"elei[cç]", re.I)
_MINISTERIO = re.compile(r"(?:ministerio|ministr[oa])s? d[aeo]s? (.*)")
# "Secretaria-Geral da Mesa" e "Casa Civil do Distrito Federal" não são do governo federal
_ORGAO = re.compile(r"(casa civil|advocacia-geral|controladoria-geral|secretaria-geral|secretaria de (?:relacoes institucionais|comunicacao social)|gabinete de seguranca institucional)"
                    r"(?: da (?:uniao|presidencia(?: da republica)?))?(?! d[aeo]s? | (?:estadual|municipal))")
# como a Agência Gov assina a pasta, quando não é a sigla nem o nome curto dela
_VIA = {"MJSP": "justica", "MPME": "empreendedorismo", "MPS": "previdencia", "SRI": "relacoes-institucionais", "SECOM PR": "secom", "ITAMARATY": "relacoes-exteriores", "MCIDADES": "cidades",
        "MEMP": "empreendedorismo", "SGPR": "secretaria-geral", "MINC": "cultura", "MCOM": "comunicacoes"}
# a cidade aparece por ser onde fica um tribunal ou onde houve um evento, e a notícia é de outra coisa
_SO_O_LUGAR = re.compile(r"\b(?:sede|sediad[oa]s?|realizad[oa]s?|assinad[oa]s?) (?:anualmente )?em ", re.I)
BRASILIA = "5300108"


def nome_igual(s):
    """O nome para comparar: sem acento, em maiúsculas e com os tratamentos abreviados do mesmo jeito dos dois lados."""
    return " ".join(_ABREVIA.get(t, t) for t in simples(s).split())


def _numero(chave):
    """"PL-570-2025" → "PL 570/2025"."""
    t, n, a = chave.split("-", 2)
    return f"{t} {n}/{a}"


class Manchetes:
    """`parl`: {chave: {nome, uf, casa, em_exercicio}}; `com_ficha`: "PL 570/2025" → chave da ficha ou None; `da_camara`: {idProposicao: chave};
    `pastas`: [{slug, sigla, curto, nome, cita}]; `cidades`: {(nome igual, UF): código do IBGE}. Cada tipo de ficha devolve {ficha: vale}: 1 se a
    notícia trata dela, 0 se ela só está numa lista."""

    def __init__(self, noticias, parl, com_ficha, da_camara, pastas=(), cidades=None, leis=None):
        self.noticias, self.com_ficha, self.da_camara, self.cidades = noticias, com_ficha, da_camara, cidades or {}
        self.leis = leis or {}                # "Lei Complementar 214/2025" → chave da ficha do projeto
        self.pessoas, self.senadores, self.no_titulo = {}, {}, {}
        for pid, p in parl.items():
            n, ex = nome_igual(p["nome"]), bool(p.get("em_exercicio"))
            self.pessoas.setdefault((n, p["uf"]), []).append((pid, p["casa"], ex))
            if p["casa"] == "senado":
                self.senadores.setdefault(n, []).append(pid)
            if " " in n:
                self.no_titulo.setdefault(n, []).append((pid, p["casa"], ex))
        self.vias = {}
        for p in pastas:
            for x in (re.sub(r"[/-]PR$", "", p["sigla"] or ""), p["sigla"], p["curto"], p["nome"]):
                if x:
                    self.vias.setdefault(simples(x), p["slug"])
        tem = {p["slug"] for p in pastas}
        self.vias |= {k: v for k, v in _VIA.items() if v in tem and k not in self.vias}
        self.citacoes = [(p["slug"], re.compile(rf"\b(?:{p['cita']})\b")) for p in pastas]

    # ------------------------------------------------------------------------------------------------ cada tipo de ficha
    @staticmethod
    def _uma(achados, antes=""):
        """Quem já foi deputado e hoje é senador tem duas fichas: vale a Casa que a notícia diz ou, sem ela, a do mandato em curso."""
        if len(achados) > 1:
            casa = "senado" if "SENADOR" in antes else "camara" if "DEPUTAD" in antes else None
            achados = [x for x in achados if x[1] == casa] or [x for x in achados if x[2]] or achados
        return achados[0][0]

    def gente(self, x):
        citados, titulo = {}, f" {nome_igual(x['t'])} "
        for antes, uf, _ in x["p"]:
            ps = nome_igual(antes).split()
            for i in range(len(ps)):         # do nome mais comprido para o mais curto: "relator Paulo Paim" antes de "Paim"
                achados = self.pessoas.get((" ".join(ps[i:]), uf))
                if achados:
                    citados.setdefault(self._uma(achados, " ".join(ps[:i])))
                    break
        out = dict.fromkeys(citados, int(len(citados) <= GENTE_DEMAIS))
        for e in x.get("e") or []:
            m = re.match(r"Senadora? (.+)", e, re.I)
            achados = self.senadores.get(nome_igual(m[1])) if m else None
            if achados and len(achados) == 1:
                out[achados[0]] = 1
        for n, ids in self.no_titulo.items():
            if f" {n} " in titulo:
                # se a mesma pessoa tem ficha nas duas Casas, vale a que o texto da notícia já apontou
                out[next((i[0] for i in ids if i[0] in out), self._uma(ids))] = 1
        return out

    def projetos(self, x):
        onde = {self.com_ficha(_numero(k)): o for k, o in reversed(x["x"])}
        oficiais = list(dict.fromkeys(filter(None, (self.da_camara.get(k) if k.isdigit() else self.com_ficha(_numero(k)) for k in x["o"]))))
        if oficiais:
            return {k: int(len(oficiais) <= PROJETOS_DEMAIS or i == 0 or onde.get(k, 2) <= 1) for i, k in enumerate(oficiais)}
        citadas = x.get("lei") or []
        return {k: 1 for k, o in onde.items() if k and (o <= 1 or len(x["x"]) == 1)} | {self.leis[n]: 1 for n, o in citadas if n in self.leis and (o <= 1 or len(citadas) == 1)}

    def pasta_citada(self, texto):
        """O ministério de um trecho que começa em "Ministério da…", "ministro do…" ou no nome de um órgão da Presidência."""
        t = _plano(texto)
        m = _MINISTERIO.match(t)
        trecho = m[1][:48] if m else (_ORGAO.match(t) or [None, ""])[1]
        achados = sorted((c.start(), s) for s, r in self.citacoes for c in [r.search(trecho)] if c)
        return achados[0][1] if achados and achados[0][0] <= 18 else None

    def ministerios(self, x):
        via = x.get("via") or ""
        out = [self.vias.get(simples(v)) for v in [via, *re.split(r"[/,|]| e ", via)] if v.strip()]
        out += [self.pasta_citada(t) for t in [*(e for e in x.get("e") or [] if e.lower().startswith("minist")), *x["g"]]]
        return {s: 1 for s in out if s}

    def lugares(self, x):
        out, titulo = {}, f" {simples(x['t'])} "
        for antes, uf, onde in x["c"]:
            ps = simples(antes).split()
            nome = next((n for n in (" ".join(ps[i:]) for i in range(len(ps))) if (n, uf) in self.cidades), None)
            if not nome or onde > 1:
                continue
            i = self.cidades[nome, uf]
            if f" {nome} " in titulo or i != BRASILIA and not _SO_O_LUGAR.search(antes):
                out[i] = 1
        return out

    # ------------------------------------------------------------------------------------------------ as três de cada ficha
    @staticmethod
    def _tres(achadas, do_congresso):
        """As três mais novas. O mesmo título em duas agências conta uma vez, e a lista só entra quando não há outra."""
        out, titulos = [], set()
        for x in sorted([x for vale, x in achadas if vale] or [x for _, x in achadas], key=lambda x: x["q"], reverse=True):
            if simples(x["t"]) not in titulos:
                titulos.add(simples(x["t"]))
                out.append(x)
        fica = out[:MAXIMO]
        if do_congresso and len(fica) == MAXIMO and not any(x["v"] in DO_CONGRESSO for x in fica):
            fica = fica[:-1] + [next((x for x in out if x["v"] in DO_CONGRESSO), fica[-1])]
        return [[x["q"], x["t"], x["v"], x["l"][len(AGENCIAS[x["v"]]):]] for x in sorted(fica, key=lambda x: x["q"], reverse=True)]

    def ligar(self):
        """{"parl": {chave: [[hora, título, agência, fim do endereço]]}, "prop": …, "pasta": …, "mun": …}."""
        fichas = {"parl": {}, "prop": {}, "pasta": {}, "mun": {}}
        for x in self.noticias:
            if not x["l"].startswith(AGENCIAS[x["v"]]) or _CAMPANHA.search(simples(x["t"]).lower()):
                continue
            if x["v"] == "agu" and not x.get("stf"):          # a busca da Advocacia-Geral da União traz também o que não é do Supremo
                continue
            eleicoes = bool(_EM_ELEICOES.match(x.get("r") or ""))
            achados = {"prop": self.projetos(x)} | ({} if eleicoes else {"parl": self.gente(x), "pasta": self.ministerios(x), "mun": self.lugares(x)})
            for tipo, d in achados.items():
                for k, vale in d.items():
                    fichas[tipo].setdefault(k, []).append((vale and not _AO_VIVO.search(x["t"]), x))
        return {tipo: {k: self._tres(l, tipo == "pasta") for k, l in d.items()} for tipo, d in fichas.items()}


def das_fichas(m, com_ficha):
    """As manchetes de todas as fichas, com o modelo já montado (tratamento/modelo.py)."""
    from .pastas import Pastas
    with open(os.path.join(m.base, "manchetes", "noticias.json"), encoding="utf-8") as f:
        noticias = json.load(f)["noticias"]
    arq = os.path.join(m.base, "municipios", "municipios.parquet")
    cidades = {(simples(n), uf): str(i) for i, n, uf in m.con.execute(f"select ibge, nome, uf from read_parquet('{arq}')").fetchall()} if os.path.exists(arq) else {}
    da_camara = {str(p["camara"]["id"]): k for k, p in m.props.items() if (p.get("camara") or {}).get("id")}
    return Manchetes(noticias, m.parl, com_ficha, da_camara, Pastas(m.base, m.parl, m.hoje).lista, cidades, leis_do_modelo(m)).ligar()
