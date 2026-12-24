"""Quem apresentou cada proposição, escrito de um jeito só.

As fontes escrevem o autor de muitos jeitos: "Senado Federal - Romário", "Senado Federal - Senador Jorge Seif", "Senadora Teresa Leitão
(PT/PE)", "Deputado Afonso Hamm (PP)", ou o nome do deputado com o código dele. Aqui cada pessoa vira nome, título, partido e UF, com a
ficha quando tem uma. Instituição fica com o nome dela, sem ponto no fim, sem a sigla repetida e sem tudo em maiúsculas. O partido é o
da época da apresentação, e falta quando a fonte não o diz.
"""
import difflib
import re
from collections import defaultdict

from .emendas import titulo

_TITULO = re.compile(r"(Senadora?|Deputad[oa]) (.+)")
_DO_SENADO = re.compile(r"Senado Federal ?- ?(.+)")
_ONDE = re.compile(r"(.+?) ?\(([^()]+)\)(?: e outros)?$")
_INSTITUICAO = re.compile(r"Comiss|CPI|Mesa ", re.I)
_SIGLAS = {"CPITRAFI": "CPI do Tráfico de Animais e Plantas"}   # órgão 5560 da Câmara (/orgaos?sigla=CPITRAFI), lido em 24/12/2026


def separa_apoio(assinaturas):
    """Quem propõe e quem só apoia, na ordem em que assinou. A Câmara manda todos na mesma lista: a emenda à Constituição, por exemplo, pede
    171 assinaturas, e quem só apoia vem com `proponente` "0". Registro antigo sem essa marca conta todos como autores."""
    propoem = [a for a in assinaturas if a.get("proponente") == "1"] or assinaturas
    return propoem, [a for a in assinaturas if a.get("proponente") == "0"]


class Autoria:
    def __init__(self, busca, partido, parl, sexo_deputados, senadores, comissoes):
        """busca e partido: as funções do modelo que normalizam nome e sigla. senadores: os de outras legislaturas, que não têm ficha.
        comissoes: os nomes oficiais das do Senado, para o erro de digitação no nome delas."""
        self.busca, self.partido, self.parl, self.sexo_deputados = busca, partido, parl, sexo_deputados
        self.fichas = defaultdict(list)
        for pid, p in parl.items():
            self.fichas[p["casa"], busca(p["nome"])].append(pid)
        self.ex_senadores = {busca(s["NomeParlamentar"]): (s.get("SexoParlamentar") or "")[:1] for s in senadores}
        self.comissoes = comissoes

    def _ficha(self, casa, nome, uf):
        """A ficha de quem tem este nome. No Senado, também com erro de digitação ("Espiridião Amin") ou nome mais curto ("Dorinha Seabra")."""
        s = self.busca(nome)
        achadas = self.fichas.get((casa, s), [])
        if not achadas and casa == "senado" and s not in self.ex_senadores:
            partes = set(s.split())
            achadas = [pid for (c, n), pids in self.fichas.items() if c == casa for pid in pids if uf in (None, self.parl[pid]["uf"])
                       and (difflib.SequenceMatcher(None, s, n).ratio() > 0.86 or (len(partes) > 1 and partes < set(n.split())))]
        return achadas[0] if len(achadas) == 1 else None

    def _pessoa(self, casa, nome, sigla, uf, sexo=None, pid=None):
        pid = pid if pid in self.parl else None if pid else self._ficha(casa, nome, uf)
        p = self.parl.get(pid) or {}
        nome = p.get("nome") or nome
        sexo = sexo or p.get("sexo") or (self.ex_senadores.get(self.busca(nome)) if casa == "senado" else None)
        cargo = {"senado": ("senador", "senadora"), "camara": ("deputado", "deputada")}[casa]
        return {"pid": pid, "nome": nome, "partido": self.partido(sigla) if sigla else None, "uf": uf,
                "titulo": cargo[sexo == "F"] if sexo else None, "casa": casa}

    def _instituicao(self, nome, do_senado):
        nome = _SIGLAS.get(nome, nome)
        nome = re.sub(r"^(?:MPF - )?PGR - | - [A-Z]{3,}$", "", titulo(nome) if nome.isupper() and " " in nome else nome)
        nome = re.sub(r"^Procuradoria Geral ", "Procuradoria-Geral ", nome[:1].upper() + nome[1:])
        if do_senado:
            nome = next(iter(difflib.get_close_matches(nome, self.comissoes, 1, 0.94)), nome)
            nome += "" if "Senado" in nome or nome.startswith("Comissão Mista") else " (Senado Federal)"
        return {"pid": None, "nome": nome, "partido": None, "uf": None}

    def autor(self, a):
        nome = re.sub(r"\s+", " ", a["nome"] or "").strip(" .")
        if a.get("pid"):   # deputado, com o código da Câmara: quem saiu antes desta legislatura não tem ficha
            return self._pessoa("camara", nome, a.get("partido"), a.get("uf"), self.sexo_deputados.get(int(a["pid"].split("-")[1])), a["pid"])
        do_senado = _DO_SENADO.match(nome)
        nome = do_senado[1] if do_senado else nome
        com_titulo = _TITULO.match(nome)
        if not com_titulo and not (do_senado and not _INSTITUICAO.match(nome)):
            return self._instituicao(nome, bool(do_senado))
        sexo, sigla, uf = None, a.get("partido"), a.get("uf")
        if com_titulo:
            sexo, nome = "F" if com_titulo[1].endswith("a") else "M", com_titulo[2]
        onde = _ONDE.match(nome)
        if onde:   # "PT/PE", "PP", "S/Partido/RJ"
            nome, partes = onde[1], onde[2].split("/")
            uf = partes.pop() if re.fullmatch(r"[A-Z]{2}", partes[-1]) and len(partes) > 1 else uf
            sigla = "/".join(partes)
        return self._pessoa("senado" if do_senado or com_titulo[1].startswith("Senador") else "camara", nome, sigla, uf, sexo)
