"""O Supremo no painel (recorte supremo.json, da aba "No Supremo" do Congresso) e o que ele leva às outras telas.

- a aba mostra cada julgamento de uma ação sobre norma federal desde 2023: a norma, o artigo, o efeito, a nota do registro e o projeto de que veio;
- a ficha do projeto ganha a última etapa do caminho (`por_prop`, em prop/N.json);
- a aba Prazos do Congresso ganha os prazos que o Supremo deu para fazer uma lei (`prazos`, em prazos.json);
- a aba Indicações do Governo ganha as cadeiras do Supremo (`cadeiras`, em governo/indicacoes.json);
- o quadro Hoje e a nota do dia ganham as decisões que saíram no Diário Oficial desde o dia útil anterior (`novas`).
O dado vem de coleta/supremo.py; as palavras, de tratamento/supremo.py; o que só se sabe por conferência, de textos/supremo.
"""
import json
import os
import re

from tratamento import supremo as st
from tratamento.manchetes import AGENCIAS

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOTICIAS = 4
_SUPREMO = re.compile(r"\b(?:STF|Supremo)\b")


def _ler(caminho, padrao=None):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return padrao


def _corta(s, n):
    s = re.sub(r"\s+", " ", s or "").strip()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"


class Supremo:
    def __init__(self, m):
        pasta = os.path.join(m.base, "supremo")
        self.m, self.hoje = m, m.hoje.isoformat()
        self.decisoes = _ler(os.path.join(pasta, "decisoes.json"), [])
        self.normas = _ler(os.path.join(pasta, "normas.json"), {})
        self.no_senado = _ler(os.path.join(pasta, "projetos.json"), {})
        self.curadoria = _ler(os.path.join(RAIZ, "textos", "supremo", "prazos.json"), {"prazos": []})
        self.leis = st.leis_do_modelo(m)
        self.julg = st.julgamentos(self.decisoes, self.normas)

    def ficha(self, norma):
        """O projeto de que a norma veio, quando ele tem ficha no site."""
        k = self.leis.get(norma)
        return k if k in self.m.props else None

    # ------------------------------------------------------------------------------------------------ a aba
    def itens(self):
        """[{d: julgado, dx: 1 quando a base errou a data e vale a do Diário Oficial, p: publicado, r: resultado, a: [[ação, texto]], n: [{n: norma, y: ano, u: nome de uso ou ementa, e: [[efeito, trechos]], o: nota, k: ficha}]}]"""
        out = []
        for j in self.julg:
            normas = [{kk: v for kk, v in {"n": x["n"], "y": int(x["dt"][:4]) if x["dt"] else None, "u": _corta(x["uso"], 150), "e": x["ef"], "o": x["nota"], "k": self.ficha(x["n"])}.items() if v}
                      for x in j["normas"]]
            out.append({"d": j["d"], "p": j["pub"], "r": j["r"], "a": j["acoes"], "n": normas} | ({"dx": 1} if j["dx"] else {}))
        return out

    def noticias(self, lista):
        """As mais novas da Advocacia-Geral da União sobre ação no Supremo."""
        l = sorted((x for x in lista if x["v"] == "agu" and x.get("stf")), key=lambda x: x["q"], reverse=True)
        return [[x["q"], x["t"], "agu", x["l"][len(AGENCIAS["agu"]):]] for x in l[:NOTICIAS] if x["l"].startswith(AGENCIAS["agu"])]

    # ------------------------------------------------------------------------------------------------ a ficha do projeto
    def por_prop(self):
        """{ficha: {n: norma, l: [{d, p, a, e: [[efeito por extenso, trechos]]}]}}: o que o Supremo decidiu sobre a norma que veio do projeto, do mais novo ao mais antigo."""
        out = {}
        for j in self.julg:
            for x in j["normas"]:
                k = self.ficha(x["n"])
                if not k:
                    continue
                f = out.setdefault(k, {"n": x["n"], "l": []})
                f["l"].append({kk: v for kk, v in {"d": j["d"], "p": j["pub"], "a": j["acoes"], "e": [[st.EFEITOS[e], t] for e, t in x["ef"]]}.items() if v})
        return out

    # ------------------------------------------------------------------------------------------------ os prazos dados ao Congresso
    def prazos(self, situacao):
        """`situacao(chave)` devolve (situação, data) da ficha de um projeto. O que ainda corre vem primeiro; depois, o que passou; por fim, o que virou lei."""
        por = {st.acao(d["tipo"], d["numero"]): d for d in self.decisoes}
        out = []
        for x in self.curadoria["prazos"]:
            d = por.get(x["acao"])
            if not d:
                continue
            onde = []   # "Constituição, art. 7º, XIX"; "Lei 13.714/2018, art. 2º"
            for n in d["normas"]:
                artigos = "; ".join(dict.fromkeys(a for t, _ in n["itens"] if (a := st.artigo(t))))
                nome = "Constituição" if n["nome"].startswith("Constituição") else st.norma(n["nome"])[0]
                onde.append(f"{nome}, {artigos}" if artigos else nome)
            fim = st.fim_do_prazo(d["data"], x.get("meses"), x.get("dias"), x.get("ate"), x.get("desde"))
            y = {"a": x["acao"], "url": d["url"], "s": x["assunto"], "onde": "; ".join(onde), "d": d["data"], "fim": fim,
                 "pr": f"{x['meses']} meses" if x.get("meses") else f"{x['dias']} dias" if x.get("dias") else None,
                 "st": "lei" if x.get("lei") else "corre" if fim >= self.hoje[:len(fim)] else "passou", "nota": x.get("nota"), "fonte": x.get("fonte"), "fpr": x.get("fonte_prazo")}
            if x.get("lei"):
                y["lei"] = {"n": x["lei"]["norma"], "d": x["lei"]["data"], "k": x["lei"]["prop"] if x["lei"]["prop"] in self.m.props else self.ficha(x["lei"]["norma"])}
            pr = []
            for p in x.get("no_senado") or []:
                s = self.no_senado.get(p) or {}
                sigla, num, ano = re.match(r"(\w+) (\d+)/(\d+)", p).groups()
                k = f"{sigla}-{num}-{ano}"
                pr.append({"n": p, "k": k if k in self.m.props else None, "url": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{s['codigoMateria']}" if s.get("codigoMateria") else None,
                           "sit": _frase(s.get("situacaoAtual")), "d": (s.get("dataSituacaoAtual") or "")[:10] or None})
            for k in x.get("no_site") or []:
                if k in self.m.props:
                    sit, quando = situacao(k)
                    pr.append({"n": "{} {}/{}".format(*k.split("-")), "k": k, "sit": sit, "d": quando})
            y["pr_no"] = [{kk: v for kk, v in p.items() if v} for p in pr]
            out.append({kk: v for kk, v in y.items() if v})
        ordem = {"corre": 0, "passou": 1, "lei": 2}
        out.sort(key=lambda y: y["d"], reverse=True)
        out.sort(key=lambda y: (ordem[y["st"]], y["fim"] if y["st"] == "corre" else ""))
        return out

    # ------------------------------------------------------------------------------------------------ as cadeiras
    @staticmethod
    def cadeiras(indicacoes):
        """`indicacoes`: os itens da aba Indicações. Quem o Senado aprovou depois da conferência já ocupa a vaga. Não depende da coleta das decisões."""
        c = _ler(os.path.join(RAIZ, "textos", "supremo", "cadeiras.json"))
        if not c:
            return None
        nomes = [x for x in indicacoes if "Supremo Tribunal Federal" in (x.get("cargo") or "") or "Supremo Tribunal Federal" in (x.get("orgao") or "")]
        depois = [x for x in nomes if x["sit"] == "aprovada" and (x.get("quando") or "") > c["conferido_em"]]
        vagas = c["vagas"][len(depois):]
        return {"total": c["cadeiras"], "ocupadas": min(c["cadeiras"], c["ocupadas"] + len(depois)), "vagas": vagas, "conferido_em": c["conferido_em"],
                "nomes": [{kk: v for kk, v in {"id": x["id"], "n": x["nome"], "de": c["vaga_de"].get(x["id"]), "sit": x["sit"], "quando": x.get("quando") or x.get("data"), "v": x.get("v"), "cod": x.get("cod")}.items() if v}
                          for x in nomes]}

    # ------------------------------------------------------------------------------------------------ o que saiu no Diário Oficial agora
    def novas(self, desde):
        """As que saíram desde o dia útil anterior, a primeira norma de cada uma: [{d, p, r, a, n, u, k, f: o efeito por extenso, mais: quantas outras}]."""
        out = []
        for j in self.julg:
            if (j["pub"] or "") >= desde and j["normas"]:
                x = j["normas"][0]
                out.append({"d": j["d"], "p": j["pub"], "r": j["r"], "a": j["acoes"], "n": x["n"], "u": _corta(x["uso"], 110), "k": self.ficha(x["n"]), "f": "; ".join(f"{st.EFEITOS[e]} ({t})" for e, t in x["ef"]),
                            "mais": len(j["normas"]) - 1})
        return out


def _frase(s):
    """A situação que o Senado escreve em maiúsculas: "ARQUIVADA AO FINAL DA LEGISLATURA" → "Arquivada ao final da legislatura"."""
    s = re.sub(r"\s+", " ", s or "").strip()
    return (s[0] + s[1:].lower() if s.isupper() else s) or None


def gerar(r, gravar):
    """`r` é o Recortes em andamento. Devolve o que os outros recortes usam."""
    s = Supremo(r.m)
    itens = s.itens()
    pubs = [x["p"] for x in itens if x["p"]]
    gravar(r.saida, "supremo.json", {
        "itens": itens, "resultados": st.RESULTADOS, "efeitos": st.EFEITOS, "noticias": s.noticias(r._noticias()), "acoes": len(s.decisoes), "ate": max(pubs, default=None),
        "desde": min((x["d"] for x in itens), default=None), "fonte": r._fonte("supremo")})
    r.cont["supremo"] = len(s.decisoes)
    return s
