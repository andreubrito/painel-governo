"""Os ministérios e órgãos com status de ministério: nome de leitura, quem está à frente, orçamento de cada um e a que pasta pertence cada pedido de
convocação e cada indicação ao Senado.

A lista de pastas é a do Siorg, o cadastro da estrutura do governo (coleta/governo.py): pasta criada, extinta ou renomeada aparece aqui sozinha.
textos/governo/pastas.json só acrescenta o que o cadastro não tem, pelo código do Siorg: o endereço da página, o nome curto, o código no orçamento,
os temas da Câmara que a pasta acompanha e como as ementas a citam. Pasta sem linha ali funciona com o nome oficial.

Quem está à frente sai do e-Agendas, da CGU, em que cada ministro tem cadastro obrigatório com a data da posse. Troca de ministro entra pela
rotina, sem mexer na página. textos/governo/titulares.json cobre o que o e-Agendas não traz, sempre com a fonte e a data.
"""
import datetime as dt
import json
import os
import re

import duckdb

from .modelo import chave_busca, sem_acento
from .nomes import mesma_pessoa, simples

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXTOS = os.path.join(RAIZ, "textos", "governo")
DIAS_DO_ANUNCIO = 45          # depois da posse marcada, o anúncio sai da página mesmo que o registro oficial não mude
MINUSCULAS = {"de", "da", "do", "das", "dos", "e"}

# "Requer a convocação do Ministro da Saúde para prestar esclarecimentos sobre o Ministério da Educação": quem é chamado vem antes do assunto
_CHAMADO = re.compile(r"\bministr[oa](?:s|d[oa]s?)?\b|\bministerios?\b|\bsecretari[oa](?= ?-? ?geral| (?:especial |de estado )?d[ae] (?:comunicacao|relacoes))|\bcasa civil\b|\bgabinete\b|\badvogad[oa] ?-? ?geral\b|\bcontroladoria\b|\bchanceler\b")
_ASSUNTO = re.compile(r"\b(?:para (?:que|prestar|presta|esclarecer|expor|explicar|falar|tratar|debater|apresentar|comparecer|discutir|informar|detalhar|responder|dar|se)|"
                      r"a fim de|afim de|com (?:o )?(?:objetivo|intuito|fim|proposito|finalidade)|sobre|acerca|a respeito|em (?:razao|virtude|face)|quanto|referente|"
                      r"relativ[oa]s?|perante|nesta (?:comissao|casa)|a (?:esta|esse|essa|este) (?:comissao|casa|plenario)|no plenario|visando|tendo em vista|por suposto)\b")
_COMISSAO = re.compile(r"\bcomissao (?:permanente |mista |especial )?(?:de|da|do|dos|das)\b.*?(?=,? (?:d[oa]s? )?(?:sr\.?|sra\.?|senhora?|excelentissim[oa]|exm[oa]\.?|ministr[oa]|advogad[oa])\b|$)")
_NOME_INDICADO = re.compile(r"\b(?:os? nomes?|a indica[cç][aã]o) d[oa]s?\s+(?:(?:Senhora?|Sra?\.?|General|Almirante|Tenente|Brigadeiro|Embaixadora?|Ministr[oa]|Doutora?|Dra?\.?|Diplomata|do|da|de|Ex[eé]rcito|"
                            r"Esquadra|Ar|Divis[aã]o|Brigada)\s+)*([^,;(]+?)(?=\s*[,;(]|\s+para\s|$)")
_CARGO = re.compile(r"\bpara (?:exercer|ser reconduzid[oa]|ocupar|recondução)\b(?: ao| o)?(?: cargo| a fun[cç][aã]o)?(?: de| da| do)?\s*", re.I)
_FIM_DO_CARGO = re.compile(r",? (?:na vaga|com mandato|no mandato|em (?:raz[aã]o|decorr[eê]ncia|virtude)|no per[ií]odo|pelo prazo|para o (?:per[ií]odo|bi[eê]nio)|decorrente|(?:e,? )?cumulativamente|sem preju[ií]zo)|[,.;]? *$")


def _plano(s):
    return re.sub(r"\s+", " ", sem_acento(s or "").lower()).strip()


def nome_de_gente(s):
    """"LUIZ CARLOS TRABUCO CAPPI" → "Luiz Carlos Trabuco Cappi"."""
    ps = (s or "").lower().split()
    return " ".join(p if (i and p in MINUSCULAS) else "-".join(x[:1].upper() + x[1:] for x in p.split("-")) for i, p in enumerate(ps))


def _ler(caminho, padrao=None):
    if not os.path.exists(caminho):
        return padrao
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def _curto(nome):
    """O nome curto de uma pasta que ainda não tem linha em pastas.json: sem "Ministério de" e só até a primeira vírgula."""
    n = re.sub(r"^(?:Minist[eé]rio|Secretaria(?: Especial| Extraordin[aá]ria)?)\s+(?:d[aeo]s?)\s+", "", nome or "")
    n = re.sub(r"\s+da Presid[eê]ncia da Rep[uú]blica$", "", n)
    return n.split(",")[0].strip()


class Pastas:
    def __init__(self, base, parl=None, hoje=None):
        self.base, self.parl, self.hoje = base, parl or {}, hoje or dt.date.today()
        self.config = _ler(os.path.join(TEXTOS, "pastas.json"), {})
        self.fatos = _ler(os.path.join(TEXTOS, "titulares.json"), {})
        cad = _ler(os.path.join(base, "ministerios", "ministerios.json"), {"pastas": [], "ligadas": []})
        self.lista = [self._pasta(p) for p in cad["pastas"]]
        self.por_slug = {p["slug"]: p for p in self.lista}
        self.por_cod = {p["cod"]: p for p in self.lista}
        self.ligadas = [{"cod": c, "nome": n, "sigla": s, "pasta": self.por_cod[p]["slug"]} for c, n, s, p in cad["ligadas"] if p in self.por_cod]
        self._citacoes = [(p["slug"], re.compile(rf"\b(?:{p['cita']})\b")) for p in self.lista]
        self._orgaos_citados = sorted(((_plano(x["nome"]), x) for x in self.ligadas), key=lambda x: -len(x[0]))
        self._nomes = {simples(k): v for k, v in (_ler(os.path.join(TEXTOS, "nomes.json"), {})).items()}
        self._civis = {simples(p.get("nome_civil")): i for i, p in self.parl.items() if p.get("nome_civil")}
        self._antigos = None
        self._titulares()

    # ------------------------------------------------------------------------------------------------ as pastas
    def _pasta(self, p):
        c = self.config.get(str(p["cod"])) or {}
        curto = c.get("curto") or _curto(p["nome"])
        return {"cod": p["cod"], "nome": p["nome"], "sigla": p["sigla"], "curto": curto, "slug": c.get("slug") or re.sub(r"[^a-z0-9]+", "-", _plano(curto)).strip("-"),
                "orcamento": c.get("orcamento"), "unidades": c.get("unidades"), "orcamento_em": c.get("orcamento_em"), "temas": c.get("temas") or [],
                "eagendas": c.get("eagendas"), "cita": c.get("cita") or re.escape(_plano(curto)), "desde": c.get("desde"), "antes": c.get("antes"),
                "outros": c.get("outros") or [], "site": c.get("site"), "trecho": c.get("trecho")}

    def do_orcamento(self, orgao, unidade, orgao_nome=None):
        """A pasta de uma linha do orçamento. Pasta nova, sem código em pastas.json, se acha pelo nome do órgão."""
        if not hasattr(self, "_orc"):
            self._orc = {p["orcamento"]: p["slug"] for p in self.lista if p["orcamento"]}
            self._uni = {u: p["slug"] for p in self.lista for u in (p["unidades"] or [])}
            self._por_nome = {_plano(p["nome"]): p["slug"] for p in self.lista}
        return self._por_nome.get(_plano(orgao_nome)) if orgao not in self._orc and unidade not in self._uni else self._uni.get(unidade) or self._orc.get(orgao)

    def citada(self, texto):
        """A primeira pasta que um texto cita, para a unidade nova do orçamento que ainda não tem linha em fundos.json."""
        t = _plano(texto)
        achados = sorted((c.start(), s) for s, r in self._citacoes for c in [r.search(t)] if c)
        return achados[0][1] if achados else None

    # ------------------------------------------------------------------------------------------------ quem está à frente
    def _nome_em_uso(self, civil):
        """(nome por que a pessoa é conhecida, chave da ficha no site se for parlamentar da base)."""
        k = simples(civil)
        pid = self._civis.get(k)
        if k in self._nomes:
            return self._nomes[k], pid
        if pid:
            return self.parl[pid]["nome"], pid
        if self._antigos is None:
            self._antigos = self._parlamentares_antigos()
        n = self._antigos.get(k)
        return (nome_de_gente(n) if n and n.isupper() else n) or nome_de_gente(civil), None

    def _parlamentares_antigos(self):
        """{nome civil: nome parlamentar} de quem já foi deputado (desde 1987) ou senador (desde 2019): ministro costuma ter passado por lá."""
        out = {}
        p = os.path.join(self.base, "camara", "cadastro.parquet")
        if os.path.exists(p):
            for nome, civil in duckdb.connect().execute(f"select nome, nomeCivil from read_parquet('{p}') where try_cast(idLegislaturaFinal as int) >= 48 and nomeCivil is not null "
                                                        "order by try_cast(idLegislaturaFinal as int)").fetchall():
                out[simples(civil)] = nome
        for s in _ler(os.path.join(self.base, "senado", "senadores_legislaturas.json"), []):
            i = s.get("IdentificacaoParlamentar") or {}
            if i.get("NomeCompletoParlamentar"):
                out[simples(i["NomeCompletoParlamentar"])] = i.get("NomeParlamentar")
        return out

    def _titulares(self):
        reg = _ler(os.path.join(self.base, "titulares", "titulares.json"), {"em": None, "titulares": []})
        self.registro_em = reg["em"]
        por_id = {t["orgao"]: t for t in reg["titulares"]}
        por_nome = {_plano(t["orgao_nome"]): t for t in reg["titulares"]}
        orgaos = {p["eagendas"]: p["slug"] for p in self.lista if p["eagendas"]}
        for p in self.lista:
            p["titular"] = None
            t = por_id.get(p["eagendas"]) if p["eagendas"] else por_nome.get(_plano(p["nome"]))
            if t:
                orgaos[t["orgao"]] = p["slug"]
                nome, pid = self._nome_em_uso(t["nome"])
                p["titular"] = {"nome": nome, "desde": t["desde"], "pid": pid, "fonte": "e-Agendas, da Controladoria-Geral da União", "url": "https://eagendas.cgu.gov.br/", "data": reg["em"]}
            for c in self.fatos.get("confirmados") or []:
                # posse já confirmada em fonte oficial vale enquanto o registro da CGU não traz alguém que assumiu depois
                if c["pasta"] == p["slug"] and (not p["titular"] or (c.get("desde") or "") > (p["titular"]["desde"] or "")):
                    p["titular"] = {"nome": c["nome"], "desde": c.get("desde"), "pid": self._pid(c["nome"]), "interino": bool(c.get("interino")), "fonte": c["fonte"], "url": c["url"], "data": c["data"]}
            p["anuncio"] = self._anuncio(p)
        # "a convocação do Senhor Wolney Queiroz Maciel", sem dizer a pasta: vale a que a pessoa ocupava na data do pedido. Quem está no cargo vem do
        # registro oficial; quem já saiu, do que a coleta guardou a cada troca ("antes") e, de antes dela, de titulares.json ("antigos")
        self._por_titular = [(_plano(n), p["slug"], p["titular"]["desde"] or "9", "9") for p in self.lista if p["titular"]
                             for n in {p["titular"]["nome"], (por_id.get(p["eagendas"]) or {}).get("nome") or p["titular"]["nome"]} if " " in n]
        self._por_titular += [(_plano(n), orgaos[x["orgao"]], x["desde"] or "", x["ate"]) for x in reg.get("antes") or [] if x["orgao"] in orgaos
                              for n in {self._nome_em_uso(x["nome"])[0], x["nome"]} if " " in n]
        self._por_titular += [(_plano(x["nome"]), x["pasta"], "", x["ate"]) for x in self.fatos.get("antigos") or [] if x["pasta"] in self.por_slug]

    def _pid(self, nome):
        """A ficha de quem foi escrito à mão pelo nome parlamentar, só se houver um com esse nome."""
        k = chave_busca(nome)
        ids = [i for i, p in self.parl.items() if chave_busca(p.get("nome")) == k]
        return ids[0] if len(ids) == 1 else None

    def _anuncio(self, p):
        a = next((x for x in self.fatos.get("anunciados") or [] if x["pasta"] == p["slug"]), None)
        assume = self.fatos.get("assume")
        if not a or not assume:
            return None
        fica = bool(p["titular"]) and not p["titular"].get("interino") and (chave_busca(p["titular"]["nome"]) == chave_busca(a["nome"]) or mesma_pessoa(p["titular"]["nome"], a["nome"]))
        dia = dt.date.fromisoformat(assume)
        if (fica and self.hoje >= dia) or self.hoje > dia + dt.timedelta(days=DIAS_DO_ANUNCIO):
            return None
        return {"nome": a["nome"], "pid": p["titular"]["pid"] if fica else self._pid(a["nome"]), "fica": fica, "assume": assume, "fonte": a["fonte"], "url": a["url"], "data": a["data"]}

    def novas(self):
        """Pastas anunciadas que ainda não existem no cadastro do governo."""
        assume, tem = self.fatos.get("assume"), {_plano(p["nome"]) for p in self.lista}
        if not assume or self.hoje > dt.date.fromisoformat(assume) + dt.timedelta(days=DIAS_DO_ANUNCIO):
            return []
        return [{**x, "pid": self._pid(x["titular"]), "assume": assume} for x in self.fatos.get("novas") or [] if not any(_plano(x["nome"]) in t for t in tem)]

    # ------------------------------------------------------------------------------------------------ convocações e indicações
    def chamados(self, ementa, data=None):
        """As pastas dos ministros que um pedido convoca, na ordem em que a ementa os cita. O assunto do pedido não conta. Um pedido anterior à
        criação da pasta vale para a que cuidava do assunto (Segurança Pública, até 03/12/2026, era da Justiça)."""
        t = _COMISSAO.sub(" ", _plano(ementa))
        m = _CHAMADO.search(t)
        c = t.find("convoca")
        fim = _ASSUNTO.search(t, max(c, 0) + 8)
        trecho = t[max(c, 0):fim.start() if fim else len(t)]
        pelo_nome = [s for n, s, desde, ate in self._por_titular if n in trecho and desde <= (data or "")[:10] <= ate][:1]
        if not m:
            return pelo_nome
        fim = _ASSUNTO.search(t, m.end())
        quem = t[m.start():fim.start() if fim else m.start() + 260]
        gatilhos = [g.start() for g in _CHAMADO.finditer(quem)]
        varios = re.match(r"ministr[oa]s\b", quem) is not None
        achados = []
        for i, g in enumerate(gatilhos):
            trecho = quem[g:gatilhos[i + 1] if i + 1 < len(gatilhos) else len(quem)]
            aqui = sorted((c.start(), s) for s, r in self._citacoes for c in [r.search(trecho)] if c)
            achados += [s for _, s in (aqui if varios else aqui[:1])]
        de = lambda s: self.por_slug[s]["antes"] if self.por_slug[s]["antes"] and (data or "9") < (self.por_slug[s]["desde"] or "") else s
        return list(dict.fromkeys(de(s) for s in achados)) or pelo_nome

    def indicado(self, ementa):
        """Quem foi indicado, para que cargo, em que grupo e a que pasta responde, da ementa da mensagem presidencial ao Senado."""
        e = re.sub(r"\s+", " ", ementa or "").strip()
        m = _NOME_INDICADO.search(e)
        nome = nome_de_gente(m.group(1).strip()) if m else None
        c = _CARGO.search(e, m.end() if m else 0)
        cargo = re.sub(r"\s+[–-]\s+", " - ", _FIM_DO_CARGO.split(e[c.end():], maxsplit=1)[0]).strip(" ,.;") if c else None
        alvo, tudo = _plano(cargo or e), _plano(e)
        r = lambda grupo, pasta=None, orgao=None: {"nome": nome, "cargo": cargo, "grupo": grupo, "pasta": pasta if pasta in self.por_slug else None, "orgao": orgao}
        if re.search(r"\bembaixador|\bdelegad[oa] permanente|\brepresentante permanente do brasil|\bmissao (?:do brasil|permanente)|\bconsul", tudo):
            return r("embaixada", "relacoes-exteriores")
        if re.search(r"\btribunal|\bconselho nacional de justica", alvo):
            return r("tribunal")
        if re.search(r"\bministerio publico|\bprocurador[a]?-geral da republica|\bdefensor", alvo):
            return r("justica")
        if "banco central" in alvo:
            return r("bc")
        for n, x in self._orgaos_citados:
            if n in alvo or (x["sigla"] and len(x["sigla"]) > 2 and re.search(rf"\b{re.escape(x['sigla'].lower())}\b", alvo)):
                return r("orgao", x["pasta"], x["nome"])
        for s, cita in self._citacoes:
            if cita.search(alvo):
                return r("orgao", s)
        return r("orgao")
