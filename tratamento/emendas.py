"""Tratamento das emendas parlamentares (dados/base/emendas, arquivo do Portal da Transparência).

Liga o autor de cada emenda ao parlamentar do painel. O arquivo traz o código e o nome do autor, sem identificador
comum com a Câmara e o Senado; a ligação é pelo nome, entre os parlamentares em exercício no ano em que a emenda foi
apresentada (a emenda do orçamento de 2026 foi apresentada em 2025):
  1. o nome do arquivo, sem acento, sinais e tratamento ("DEP."), igual a um dos nomes que a Câmara ou o Senado já
     usaram para o parlamentar (nome parlamentar, nome eleitoral e os nomes do histórico da Câmara);
  2. entre dois ou mais, fica quem estava na legislatura e, depois, quem é da UF para onde vai a maior parte das
     emendas do autor;
  3. sem nome igual, o nome do arquivo igual ao nome civil, ou com o mesmo primeiro e último nome e todos os outros
     contidos nele ("MARCIVANIA FLEXA" e "Marcivania do Socorro da Rocha Flexa"), se só um parlamentar bater;
  4. config/emendas_autores.json fixa os casos que as regras não resolvem (cada um conferido na consulta do Portal).
Quem não se liga aparece em /dados. Bancada, comissão e relator não têm parlamentar.

No arquivo, o autor que assumiu emendas de quem deixou o mandato aparece como
"NOME (EX-PARLAMENTAR OUTRO NOME, NOS TERMOS ...)": a emenda conta para quem a assina hoje, com a menção a quem a
apresentou.
"""
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict

UF_IBGE = {"11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO", "21": "MA", "22": "PI", "23": "CE",
           "24": "RN", "25": "PB", "26": "PE", "27": "AL", "28": "SE", "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP",
           "41": "PR", "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF"}
UF_NOME = {"ACRE": "AC", "ALAGOAS": "AL", "AMAPA": "AP", "AMAZONAS": "AM", "BAHIA": "BA", "CEARA": "CE", "DISTRITO FEDERAL": "DF",
           "ESPIRITO SANTO": "ES", "GOIAS": "GO", "MARANHAO": "MA", "MATO GROSSO": "MT", "MATO GROSSO DO SUL": "MS",
           "MINAS GERAIS": "MG", "PARA": "PA", "PARAIBA": "PB", "PARANA": "PR", "PERNAMBUCO": "PE", "PIAUI": "PI",
           "RIO DE JANEIRO": "RJ", "RIO GRANDE DO NORTE": "RN", "RIO GRANDE DO SUL": "RS", "RONDONIA": "RO", "RORAIMA": "RR",
           "SANTA CATARINA": "SC", "SAO PAULO": "SP", "SERGIPE": "SE", "TOCANTINS": "TO"}
ESTADOS = {"AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará", "DF": "Distrito Federal",
           "ES": "Espírito Santo", "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul", "MG": "Minas Gerais",
           "PA": "Pará", "PB": "Paraíba", "PR": "Paraná", "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro",
           "RN": "Rio Grande do Norte", "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina",
           "SP": "São Paulo", "SE": "Sergipe", "TO": "Tocantins"}
TIPOS = {   # tipo da fonte -> (id curto, rótulo do painel)
    "Emenda Individual - Transferências com Finalidade Definida": ("individual", "Individual com finalidade definida"),
    "Emenda Individual - Transferências Especiais": ("especial", "Individual · transferência especial"),
    "Emenda de Bancada": ("bancada", "De bancada estadual"),
    "Emenda de Comissão": ("comissao", "De comissão"),
    "Emenda de Relator": ("relator", "De relator-geral"),
}
INICIO_LEG = {56: "2019-02-01", 57: "2023-02-01", 58: "2027-02-01", 59: "2031-02-01"}


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn")


def norm(s):
    s = sem_acento(s).upper().replace("'", "").replace("’", "")
    s = re.sub(r"^(DEP|DEPUTADO|DEPUTADA|SEN|SENADOR|SENADORA)\.?\s+", "", s.strip())
    return " ".join(re.sub(r"[^A-Z0-9 ]+", " ", s).split())


def separar_ex(nome):
    """"FULANO (EX-PARLAMENTAR CICLANO, NOS TERMOS ...)" -> ("FULANO", "CICLANO")."""
    m = re.match(r"^(.*?)\s*\(EX-PARLAMENTAR\s+([^,()]+)", nome or "", re.I)
    return (m.group(1).strip(), m.group(2).strip()) if m else ((nome or "").strip(), None)


def legislatura_de(ano):
    """A legislatura em que a emenda do orçamento de `ano` foi apresentada (no ano anterior)."""
    return 56 + (int(ano) - 1 - 2019) // 4


def titulo(s):
    """Texto da fonte em maiúsculas sem acento ("COM. AGRICULTURA E REFORMA AGRARIA") com só a inicial maiúscula."""
    peq = {"DE", "DA", "DO", "DAS", "DOS", "E", "A", "O", "AS", "OS", "EM", "NA", "NO", "COM", "PARA", "POR", "AO"}
    ps = (s or "").lower().split()
    return " ".join(p if (i and p.upper() in peq) else (p.upper() if re.fullmatch(r"[a-z]{2,6}", p) and p.upper() in
                    {"CCJ", "CAE", "CAS", "CRA", "CDH", "CI", "CE", "CFT", "CME", "CDC", "CDU", "CVT", "CSF", "CLP", "CDHM", "CSSF", "CINDRA", "CTUR", "CCULT", "CESPO", "SUS", "PEC"}
                    else p[:1].upper() + p[1:]) for i, p in enumerate(ps))


class Autores:
    """Candidatos (Câmara e Senado) e a ligação de cada (código, nome do arquivo, ano) ao parlamentar."""

    def __init__(self, base, parl, raiz_config):
        self.parl = parl
        self.cand = defaultdict(list)   # nome normalizado -> [registro]
        self.regs = []                  # todos os registros, para a busca pelo nome civil
        self.fixos = {}
        cfgp = os.path.join(raiz_config, "emendas_autores.json")
        if os.path.exists(cfgp):
            with open(cfgp, encoding="utf-8") as f:
                self.fixos = {str(k): v for k, v in (json.load(f).get("autores") or {}).items()}
        self._camara(base)
        self._senado(base)

    def _add(self, nomes, reg):
        if reg not in self.regs:
            self.regs.append(reg)
        for n in {norm(x) for x in nomes if x}:
            if n and reg not in self.cand[n]:
                self.cand[n].append(reg)

    def _camara(self, base):
        b = os.path.join(base, "camara")
        if not os.path.isdir(b):
            return
        import duckdb
        regs = {}
        cad = os.path.join(b, "cadastro.parquet")
        if os.path.exists(cad):
            for uri, nome, civil, li, lf in duckdb.connect().execute(
                    f"select uri, nome, nomeCivil, try_cast(idLegislaturaInicial as int), try_cast(idLegislaturaFinal as int) from read_parquet('{cad}') "
                    "where try_cast(idLegislaturaFinal as int) >= 55").fetchall():
                i = (uri or "").rsplit("/", 1)[-1]
                regs[i] = {"pid": f"camara-{i}", "casa": "camara", "nome": nome, "civil": civil, "legs": set(range(li or lf, (lf or 0) + 1)),
                           "uf": None, "partido": None, "nomes": {nome}}
        for arq in ("deputados_legislatura.json", "deputados_atuais.json"):
            p = os.path.join(b, arq)
            if os.path.exists(p):
                with open(p, encoding="utf-8") as f:
                    for d in json.load(f):
                        r = regs.setdefault(str(d["id"]), {"pid": f"camara-{d['id']}", "casa": "camara", "nome": d["nome"], "legs": set(),
                                                           "uf": None, "partido": None, "nomes": set()})
                        r["nomes"].add(d["nome"])
                        r["uf"] = d.get("siglaUf") or r["uf"]
                        if d.get("idLegislatura"):
                            r["legs"].add(int(d["idLegislatura"]))
        p = os.path.join(b, "historico.json")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                for i, evs in json.load(f).items():
                    r = regs.get(str(i))
                    if not r:
                        continue
                    for e in evs:
                        r["nomes"].update(x for x in (e.get("nome"), e.get("nomeEleitoral")) if x)
                        if e.get("idLegislatura"):
                            r["legs"].add(int(e["idLegislatura"]))
                        r["uf"] = r["uf"] or e.get("siglaUf")
        for r in regs.values():
            self._add(r.pop("nomes"), r)

    def _senado(self, base):
        b = os.path.join(base, "senado")
        lista = []
        for arq in ("senadores_legislaturas.json", "senadores.json"):
            p = os.path.join(b, arq)
            if os.path.exists(p):
                with open(p, encoding="utf-8") as f:
                    lista.extend(json.load(f))
        vistos = {}
        for s in lista:
            ip = s["IdentificacaoParlamentar"]
            c = ip["CodigoParlamentar"]
            r = vistos.get(c)
            if not r:
                r = vistos[c] = {"pid": f"senado-{c}", "casa": "senado", "nome": ip["NomeParlamentar"], "civil": ip.get("NomeCompletoParlamentar"),
                                 "legs": set(), "periodos": [],
                                 "uf": ip.get("UfParlamentar"), "partido": ip.get("SiglaPartidoParlamentar")}
                self._add([ip["NomeParlamentar"]], r)
            mand = (s.get("Mandatos") or {}).get("Mandato") or (s.get("Mandato") and [s["Mandato"]]) or []
            for m in mand if isinstance(mand, list) else [mand]:
                r["uf"] = r["uf"] or m.get("UfParlamentar")
                ex = (m.get("Exercicios") or {}).get("Exercicio") or []
                ex = ex if isinstance(ex, list) else [ex]
                for e in ex:
                    r["periodos"].append((e.get("DataInicio") or "", e.get("DataFim") or "9999-12-31"))
                if s.get("Mandato") and not ex:   # lista dos senadores em exercício: está em exercício hoje
                    r["periodos"].append(("2023-02-01", "9999-12-31"))

    def _valido(self, r, ano):
        """O candidato estava no mandato no ano em que a emenda foi apresentada."""
        leg = legislatura_de(ano)
        if r["casa"] == "senado":
            ini, fim = f"{int(ano) - 1}-01-01", f"{int(ano) - 1}-12-31"
            return any(a <= fim and b >= ini for a, b in r["periodos"])
        return leg in r["legs"]

    def nome_de(self, nome):
        """Nome de exibição de quem a fonte cita só pelo nome (o parlamentar que deixou o mandato): o do cadastro, se houver."""
        rs = self.cand.get(norm(nome)) or []
        n = rs[0]["nome"] if rs else nome
        return n

    def ligar(self, cod, nome, ano, uf_destino):
        """-> (registro ou None, motivo)"""
        fixo = self.fixos.get(f"{cod}|{norm(nome)}") or self.fixos.get(cod)
        if fixo:
            pid = fixo.get("pid") if isinstance(fixo, dict) else fixo
            for rs in self.cand.values():
                for r in rs:
                    if r["pid"] == pid:
                        return r, "fixo"
            p = self.parl.get(pid)
            if p:
                return {"pid": pid, "casa": p["casa"], "nome": p["nome"], "uf": p.get("uf"), "partido": p.get("partido")}, "fixo"
        cs = [r for r in self.cand.get(norm(nome), []) if self._valido(r, ano)]
        civil = False
        if not cs:
            toks = norm(nome).split()
            def bate(c):
                cv = norm(c).split()
                return cv == toks or (len(toks) >= 2 and cv and toks[0] == cv[0] and toks[-1] == cv[-1] and set(toks) <= set(cv))
            cs = [r for r in self.regs if r.get("civil") and bate(r["civil"]) and self._valido(r, ano)]
            civil = bool(cs)
        if len(cs) > 1 and uf_destino:
            mesma = [r for r in cs if r.get("uf") == uf_destino]
            if mesma:
                cs = mesma
        if len(cs) > 1:   # o mesmo nome na Câmara e como suplente no Senado: vale quem está no painel em exercício
            noparl = [r for r in cs if r["pid"] in self.parl and self.parl[r["pid"]].get("em_exercicio")]
            if len(noparl) == 1:
                cs = noparl
        if len(cs) == 1:
            return cs[0], "nome civil" if civil else "nome"
        return None, ("nome igual ao de mais de um parlamentar" if cs else "nenhum parlamentar com este nome no mandato")
