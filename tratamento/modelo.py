"""Tratamento: lê dados/base/<fonte>/ e monta as tabelas mestras do painel.

Chaves (docs/07, "Chaves"):
  parlamentar  camara-<id> ou senado-<código>
  partido      sigla vigente (normalizada)
  órgão        camara-<id> ou senado-<código>
  proposição   TIPO-NÚMERO-ANO (ex.: PL-1087-2025), com os identificadores de cada Casa
  votação      camara-<id> ou senado-<código da votação>
  legislatura  número (57 até 31/01/2027; 58 a partir de 01/02/2027)
"""
import csv
import datetime as dt
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict

import duckdb

from .acentos import pontuacao
from .autoria import Autoria, separa_apoio

PARTIDOS_NOMES = {
    "PROGRESSISTAS": "PP", "PODEMOS": "PODE", "REPUBLICANOS": "REPUBLICANOS", "UNIAO": "UNIÃO", "UNIÃO": "UNIÃO",
    "PCDOB": "PCdoB", "PC DO B": "PCdoB", "SOLIDARIED": "SOLIDARIEDADE", "SOLIDARIEDADE": "SOLIDARIEDADE", "NOVO": "NOVO",
    "CIDADANIA": "CIDADANIA", "S/PARTIDO": "S/PARTIDO", "SEM PARTIDO": "S/PARTIDO", "S.PART.": "S/PARTIDO",
    "PSDB": "PSDB", "MDB": "MDB", "PSD": "PSD", "PT": "PT", "PL": "PL", "PP": "PP", "PSB": "PSB", "PDT": "PDT",
    "PSOL": "PSOL", "PV": "PV", "REDE": "REDE", "AVANTE": "AVANTE", "PRD": "PRD", "PODE": "PODE", "MISSÃO": "MISSÃO",
    "MISSAO": "MISSÃO", "DC": "DC", "REPUBLIC": "REPUBLICANOS", "REPUBLICA": "REPUBLICANOS", "SOLIDARI": "SOLIDARIEDADE", "SD": "SOLIDARIEDADE", "PROGRESS": "PP", "CIDADANI": "CIDADANIA",
    "AGIR": "AGIR", "MOBILIZA": "MOBILIZA", "PMB": "PMB", "DEMOCRATA": "DEMOCRATA", "PRTB": "PRTB", "PATRI": "PATRIOTA",
}

# Quem deixa o Senado em janeiro de 2027 para governar um estado, e o 1º suplente que assume, no partido em que ele está hoje: Agência Senado,
# 25/10/2026 ("Fim da eleição define composição do Senado em 2027, com 13 partidos"). A API do Senado não traz o partido de suplente fora do cargo
SUPLENTES_2027 = {"6337": ("Alex Diniz", "PL"), "6331": ("Luis Felipe Cunha", "PL"), "5525": ("Cheila Moreira", "PT")}


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn")


def chave_busca(s):
    return re.sub(r"\s+", " ", sem_acento(s).lower()).strip()


_NA_MESA = re.compile(r"(\d)\D{0,2}(vice-president|secretári|suplente)", re.I)


def cargo_na_mesa(titulo, casa, mulher):
    """O cargo na Mesa por extenso: "PRESIDENTE", "1º Vice-Presidente" e "3ª SECRETÁRIA" viram "Presidente da Câmara", "1º vice-presidente da
    Câmara" e "3ª secretária do Senado". A Câmara escreve todo título no masculino: o gênero vem do cadastro. A lista dela repete as mesmas
    pessoas como "Titular" e "Suplente", sem número, e essas linhas não contam."""
    da = "da Câmara" if casa == "camara" else "do Senado"
    if (titulo or "").strip().lower() == "presidente":
        return f"Presidente {da}"
    m = _NA_MESA.match((titulo or "").strip())
    if not m:
        return None
    papel = {"vice-president": "vice-presidente", "secretári": "secretária" if mulher else "secretário", "suplente": "suplente de secretário"}[m.group(2).lower()]
    return f"{m.group(1)}{'ª' if mulher else 'º'} {papel} {da}"


# A Câmara guarda a ementa do projeto apresentado e, quando o texto muda, escreve a nova no mesmo campo, depois de "NOVA EMENTA:".
_NOVA_EMENTA = re.compile(r"\bNOVA EMENTA:\s*")
# O que o sistema de lá devolve como "?": o espaço depois de "nº", o "fi" de uma letra só, o "çã" e o hífen que não quebra linha
# ("nº?8.078", "Grati?cações", "integra?o", "Decreto?Lei").
_PERDIDOS = [(re.compile(x), y) for x, y in ((r"(?<=[ºo°.])\?(?=\d)", " "), (r"(?<=on)\?(?=an[çc])|(?<=rati)\?(?=ca)", "fi"),
                                             (r"(?<=integra)\?(?=o\b)", "çã"), (r"(?<=Nh)\?(?=nore\b)", "ĩ"), (r"(?<=[^\W\d_])\?(?=[^\W\d_])", "-"))]


_CPF = re.compile(r",?\s*(?:inscrit[oa] no )?CPF\s*(?:n?[ºo°.]*\s*)\d{3}\.\d{3}\.\d{3}-\d{2}", re.I)   # há comunicação do Supremo com o CPF do deputado


def ementa_atual(s):
    """A ementa que vale hoje, num parágrafo só: a nova, quando a Câmara guarda as duas, e sem CPF nem os caracteres perdidos na gravação."""
    textos = [t for t in (re.sub(r"\s+", " ", t).strip() for t in _NOVA_EMENTA.split(s or "")) if t]
    s = textos[-1] if textos else ""
    if "CPF" in s:
        s = _CPF.sub("", s)
    if "?" in s:
        for de, para in _PERDIDOS:
            s = de.sub(para, s)
    return pontuacao(s) or None


def partido(s):
    if not s:
        return "S/PARTIDO"
    k = sem_acento(s).upper().strip()
    k2 = (s or "").strip().upper()
    return PARTIDOS_NOMES.get(k2) or PARTIDOS_NOMES.get(k) or s.strip()


def relatoria(nome, partido_uf, orgao):
    """O relator que o despacho nomeia, para quando a fonte não traz o código dele: "Dani Cunha (UNIÃO-RJ), na CMO"."""
    m = re.match(r"(.+)[-/]([A-Z]{2})$", partido_uf.strip())
    quem = f"{nome.strip()} ({partido(m.group(1))}-{m.group(2)})" if m else f"{nome.strip()} ({partido_uf.strip()})"
    if not orgao:
        return quem
    if orgao == "PLEN":
        return quem + ", no Plenário"
    return quem + (", na comissão mista" if re.match(r"MPV\d", orgao) else ", na comissão especial" if re.match(r"[A-Z]+\d{4,}$", orgao) else f", na {orgao}")


def lista(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def ler(base, fonte, nome):
    with open(os.path.join(base, fonte, nome), encoding="utf-8") as f:
        return json.load(f)


def existe(base, fonte, nome):
    return os.path.exists(os.path.join(base, fonte, nome))


def chave_prop(tipo, numero, ano):
    try:
        numero = str(int(str(numero).strip()))
    except ValueError:
        numero = str(numero).strip()
    return f"{str(tipo).strip().upper()}-{numero}-{str(ano).strip()}"


def chave_no_texto(identificacao):
    """A chave de um número como o Senado escreve: "PL 1874/2022 (Substitutivo-CD)" → "PL-1874-2022"."""
    m = re.match(r"([A-Z]+) (\d+)/(\d{4})", identificacao or "")
    return chave_prop(*m.groups()) if m else None


def rotulo_prop(chave):
    t, n, a = chave.split("-", 2)
    return f"{t} {n}/{a}"


def _apelido(x):
    """O nome de uso que o Senado registra ("Reforma tributária"); às vezes são dois, um por linha."""
    return "; ".join(t for t in (re.sub(r"\s+", " ", t).strip(" .;") for t in (x.get("apelido") or "").splitlines()) if t) or None


class Modelo:
    """Tudo que os recortes precisam, montado a partir da base."""

    def __init__(self, base, cfg, hoje=None):
        self.base, self.cfg = base, cfg
        self.hoje = hoje or dt.date.today()
        self.con = duckdb.connect()
        self.parl = {}          # pid -> dict
        self.partidos = {}      # sigla -> dict
        self.orgaos = {}        # oid -> dict
        self.orgaos_citados = {}  # sigla -> registro do órgão da Câmara (nome, apelido, tipo), para escrever o órgão por extenso
        self.props = {}         # chave -> dict
        self.votacoes = {}      # vid -> dict
        self.votos = defaultdict(list)   # vid -> [(pid, voto)]
        self.fontes_ok = {f: os.path.isdir(os.path.join(base, f)) for f in ("camara", "senado", "congresso", "tse", "discursos", "emendas", "municipios", "transferencias", "empenhos", "eleicoes",
                                                                                 "bolsa_familia", "mcmv", "mais_medicos", "novo_pac", "cauc", "orcamento", "ministerios", "titulares", "agendas", "viagens", "manchetes", "publicacoes", "supremo")}
        self.discursos = {}     # pid -> registro oficial de cada discurso, do mais antigo ao mais recente
        self.tom = {}           # chave do discurso -> rótulo do tom (leitura feita fora do site; ver ferramentas/tom)
        self.tom_metodo = None
        self.sem_ligacao = []   # casos sem ligação entre as Casas, para a página de saúde
        self.no_senado = defaultdict(list)   # chave -> registros do Senado com aquele número
        self.mesma = {}         # outro número da mesma proposição -> a chave da ficha dela
        self.vetos_totais = {}  # chave -> o veto total e como ele terminou
        self.temas = {}         # código -> nome oficial do tema que a Câmara dá às proposições

    # ------------------------------------------------------------------ montagem
    def montar(self):
        if self.fontes_ok["camara"]:
            self._camara_parlamentares()
            self._camara_partidos_orgaos()
            self._camara_proposicoes()
            self._renumeradas()
            self._numeros_antigos()
            self._camara_votacoes()
        if self.fontes_ok["senado"]:
            self._senado_parlamentares()
            self._senado_orgaos()
            self._senado_votacoes()
        if self.fontes_ok["congresso"]:
            self._congresso()
        self._autoria()
        if self.fontes_ok["tse"]:
            self._tse()
        self._governismo()
        if self.fontes_ok["discursos"]:
            self._discursos()
        self._tom()
        self._deliberacoes()
        self._temas()
        return self

    # ------------------------------------------------------------------ Câmara
    def _camara_parlamentares(self):
        atuais = {d["id"]: d for d in ler(self.base, "camara", "deputados_atuais.json")}
        leg = {}
        for d in ler(self.base, "camara", "deputados_legislatura.json"):
            leg[d["id"]] = d
        hist = ler(self.base, "camara", "historico.json")
        cad = {}
        for r in self.con.execute(f"select * from read_parquet('{self.base}/camara/cadastro.parquet')").fetchall():
            cols = [c[0] for c in self.con.description]
            row = dict(zip(cols, r))
            m = re.search(r"/deputados/(\d+)$", row.get("uri") or "")
            if m:
                cad[int(m.group(1))] = row
        self.sexo_deputados = {i: x.get("siglaSexo") for i, x in cad.items()}
        for i in sorted(set(leg) | set(atuais)):
            d = atuais.get(i) or leg[i]
            h = sorted(hist.get(str(i), []), key=lambda e: e.get("dataHora") or "")
            # histórico de partidos e de exercício
            partidos, ultimo = [], None
            for e in h:
                s = partido(e.get("siglaPartido"))
                if s != ultimo:
                    partidos.append({"sigla": s, "desde": (e.get("dataHora") or "")[:10], "legislatura": e.get("idLegislatura")})
                    ultimo = s
            intervalos, dentro = [], None
            for e in h:
                if e.get("idLegislatura") != self.cfg["legislatura_atual"] or not e.get("situacao"):
                    continue
                data = (e.get("dataHora") or "")[:10]
                if e["situacao"] == "Exercício" and dentro is None:
                    dentro = data
                elif e["situacao"] != "Exercício" and dentro is not None:
                    intervalos.append([dentro, data])
                    dentro = None
            if dentro is not None:
                intervalos.append([dentro, None])
            eventos = [{"data": (e.get("dataHora") or "")[:16], "partido": partido(e.get("siglaPartido")), "situacao": e.get("situacao"),
                        "descricao": e.get("descricaoStatus"), "condicao": e.get("condicaoEleitoral")} for e in h if e.get("idLegislatura") == self.cfg["legislatura_atual"]]
            legs = sorted({e.get("idLegislatura") for e in h if e.get("idLegislatura")})
            c = cad.get(i, {})
            pid = f"camara-{i}"
            self.parl[pid] = {
                "id": pid, "casa": "camara", "cod": i, "nome": d["nome"], "nome_civil": c.get("nomeCivil"),
                "partido": partido(d.get("siglaPartido")), "uf": d.get("siglaUf"), "foto": d.get("urlFoto"),
                "email": d.get("email"), "em_exercicio": i in atuais, "sexo": c.get("siglaSexo"),
                "nascimento": c.get("dataNascimento"), "naturalidade": ", ".join(x for x in (c.get("municipioNascimento"), c.get("ufNascimento")) if x),
                "partidos": partidos, "exercicio": intervalos, "eventos": eventos,
                "legislaturas": legs, "situacao": (h[-1].get("situacao") if h else None) or ("Exercício" if i in atuais else "Fora de exercício"),
                "condicao": next((e.get("condicaoEleitoral") for e in reversed(h) if e.get("condicaoEleitoral")), None),
                "comissoes": [], "liderancas": [],
                "url_oficial": f"https://www.camara.leg.br/deputados/{i}",
            }

    def _ler_mesa(self, casa):
        """mesa.json nasceu em 27/12/2026: sem ele (coleta de antes, ou falha na primeira), ninguém aparece com cargo na Mesa."""
        return ler(self.base, casa, "mesa.json") if existe(self.base, casa, "mesa.json") else []

    def _mesa(self, casa, membros):
        for codigo, titulo, desde in membros:
            p = self.parl.get(f"{casa}-{codigo}")
            cargo = p and cargo_na_mesa(titulo, casa, p.get("sexo") == "F")
            if cargo and not p.get("mesa"):
                p["mesa"] = {"cargo": cargo, "desde": desde, "nos_dois_generos": [cargo_na_mesa(titulo, casa, False), cargo_na_mesa(titulo, casa, True)]}

    def _camara_partidos_orgaos(self):
        for p in ler(self.base, "camara", "partidos.json"):
            s = partido(p["sigla"])
            st = p.get("status") or {}
            self.partidos.setdefault(s, {"sigla": s, "nome": p.get("nome"), "camara": {}, "senado": {}})
            self.partidos[s]["nome"] = p.get("nome")
            self.partidos[s]["camara"] = {"id": p["id"], "lider": None, "situacao": st.get("situacao"), "logo": p.get("urlLogo")}
        self.blocos_camara = []
        brutos = ler(self.base, "camara", "blocos.json")
        com_lista = {partido(x.get("sigla")) for b in brutos for x in b.get("partidos", [])}
        blocos_com_lider = {l["bancada"]["nome"] for l in ler(self.base, "camara", "lideres.json") if l["bancada"].get("tipo") == "Bloco Parlamentar"}
        for b in brutos:
            siglas = [partido(x.get("sigla")) for x in b.get("partidos", [])]
            pelo_nome = False
            if not siglas:
                # a fonte não listou os partidos. Só vale como bloco atual se tiver liderança vigente (a página oficial
                # de bancadas não mostra blocos sem líder); nesse caso, usa as siglas do nome oficial do bloco.
                pedacos = [partido(x) for x in b["nome"].split(", ")]
                if (b["nome"] in blocos_com_lider and all(x in PARTIDOS_NOMES.values() for x in pedacos)
                        and not set(pedacos) <= com_lista):
                    siglas, pelo_nome = pedacos, True
                else:
                    continue
            self.blocos_camara.append({"id": b["id"], "nome": b["nome"], "federacao": b.get("federacao"), "partidos": siglas, "pelo_nome": pelo_nome})
        self.lideres_camara = []
        for l in ler(self.base, "camara", "lideres.json"):
            pid = f"camara-{l['parlamentar']['id']}"
            item = {"pid": pid, "titulo": l.get("titulo"), "bancada": l["bancada"]["nome"], "tipo": l["bancada"]["tipo"], "desde": l.get("dataInicio")}
            self.lideres_camara.append(item)
            if pid in self.parl:
                self.parl[pid]["liderancas"].append({"cargo": l.get("titulo"), "bancada": l["bancada"]["nome"], "casa": "camara", "desde": l.get("dataInicio")})
        self._mesa("camara", [(m.get("id"), m.get("titulo"), m.get("dataInicio")) for m in self._ler_mesa("camara")])
        # Quem lidera cada partido vem das lideranças vigentes: o campo "líder" da ficha do partido na API fica parado no
        # tempo ou traz quem lidera outra coisa (em 23/12/2026, o PL aparecia com quem lidera a Minoria no Congresso).
        titulos = {"Líder": "Líder", "Líder Administrativo": "Liderança administrativa", "Representante": "Representante"}
        for s, info in self.partidos.items():
            if "id" not in info["camara"]:
                continue
            do_partido = [(i["pid"], titulos[i["titulo"]]) for i in self.lideres_camara if i["tipo"] == "Partido Político" and partido(i["bancada"]) == s and i["titulo"] in titulos]
            da_federacao = [(i["pid"], "Líder da federação") for i in self.lideres_camara if i["titulo"] == "Líder" and i["bancada"].startswith("Federação") and "," not in i["bancada"]
                            and (self.parl.get(i["pid"]) or {}).get("partido") == s]
            info["camara"]["lider"], info["camara"]["lider_titulo"] = (do_partido + da_federacao + [(None, None)])[0]
        for o in ler(self.base, "camara", "comissoes.json"):
            oid = f"camara-{o['id']}"
            membros = []
            for m in o.get("membros", []):
                pid = f"camara-{m['id']}"
                membros.append({"pid": pid, "cargo": m.get("titulo"), "partido": partido(m.get("siglaPartido")), "uf": m.get("siglaUf"), "nome": m.get("nome")})
                if pid in self.parl:
                    self.parl[pid]["comissoes"].append({"oid": oid, "sigla": o["sigla"], "nome": o.get("apelido") or o.get("nome"), "cargo": m.get("titulo")})
            self.orgaos[oid] = {"id": oid, "casa": "camara", "sigla": o["sigla"], "nome": o["nome"], "apelido": o.get("apelido"),
                                "membros": membros, "url_oficial": f"https://www.camara.leg.br/comissoes/comissoes-permanentes/{o['sigla'].lower()}"}

    def _camara_proposicoes(self):
        b = f"{self.base}/camara"
        rows = self.con.execute(f"""
            select p.*, list(struct_pack(id := a.idDeputadoAutor, tipo := a.codTipoAutor, nome := a.nomeAutor,
                                         partido := a.siglaPartidoAutor, uf := a.siglaUFAutor, ordem := a.ordemAssinatura,
                                         proponente := a.proponente)) as autores
            from read_parquet('{b}/proposicoes.parquet') p
            left join read_parquet('{b}/autores.parquet') a on a.idProposicao = p.id
            group by all""").fetchall()
        cols = [c[0] for c in self.con.description]
        rows.sort(key=lambda r, i=cols.index("id"): int(r[i]))   # ordem de código: o registro mais antigo de cada número vem primeiro
        tram = ler(self.base, "camara", "tramitacoes.json") if existe(self.base, "camara", "tramitacoes.json") else {}
        if existe(self.base, "camara", "orgaos_citados.json"):
            for o in ler(self.base, "camara", "orgaos_citados.json"):
                self.orgaos_citados.setdefault(o["sigla"], o)
        vistos = set()
        for r in rows:
            p = dict(zip(cols, r))
            k = chave_prop(p["siglaTipo"], p["numero"], p["ano"])
            autores = sorted([a for a in (p["autores"] or []) if a and a.get("nome")], key=lambda a: int(a.get("ordem") or 99))
            executivo = any(a.get("tipo") == "30000" for a in autores)
            autores, apoiam = separa_apoio(autores)
            rel = re.search(r"/deputados/(\d+)", p.get("ultimoStatus_uriRelator") or "")
            reg = {
                "chave": k, "tipo": p["siglaTipo"], "numero": int(p["numero"]), "ano": int(p["ano"]), "descricao_tipo": p["descricaoTipo"],
                "ementa": ementa_atual(p["ementa"]), "apresentacao": (p["dataApresentacao"] or "")[:10], "executivo": executivo,
                "autores": [{"pid": f"camara-{a['id']}" if a.get("tipo") == "10000" and a.get("id") else None, "nome": a["nome"],
                             "partido": a.get("partido") or None, "uf": a.get("uf") or None} for a in autores], "apoiam": [f"camara-{a['id']}" for a in apoiam if a.get("id")],
                "camara": {"id": int(p["id"]), "situacao": p["ultimoStatus_descricaoSituacao"], "orgao": p["ultimoStatus_siglaOrgao"],
                           "data": (p["ultimoStatus_dataHora"] or "")[:16], "tramitacao": p["ultimoStatus_descricaoTramitacao"],
                           "despacho": p["ultimoStatus_despacho"], "regime": p["ultimoStatus_regime"], "apreciacao": p["ultimoStatus_apreciacao"],
                           "relator": f"camara-{rel.group(1)}" if rel else None,
                           "url": f"https://www.camara.leg.br/propostas-legislativas/{p['id']}"},
                "senado": None, "votacoes": [], "inteiro_teor": p.get("urlInteiroTeor"),
            }
            if p["siglaTipo"] == "PLV":
                reg["principal"] = (p.get("uriPropPrincipal") or "").rsplit("/", 1)[-1]
            if str(p["id"]) in tram:
                t = sorted(tram[str(p["id"])], key=lambda x: (x.get("dataHora") or "", x.get("sequencia") or 0))
                reg["tramitacao"] = [{"data": (x.get("dataHora") or "")[:16], "orgao": x.get("siglaOrgao"), "descricao": x.get("descricaoTramitacao"),
                                      "situacao": x.get("descricaoSituacao"), "despacho": (x.get("despacho") or "")[:400]} for x in t]
                # A tramitação vem da API e pode ser mais nova que o último andamento do arquivo anual, que a Câmara refaz
                # de madrugada (caso da rotina rápida dos horários do dia): aí a situação na Câmara é a do último andamento.
                # Só vale para andamento de um dia posterior: no mesmo dia, a ordem por hora da API pode diferir da ordem
                # oficial (o arquivo traz andamentos só com data), e prevalece o arquivo.
                ult = t[-1] if t else {}
                if (ult.get("dataHora") or "")[:10] > (reg["camara"]["data"] or "")[:10] and ult.get("descricaoSituacao"):
                    c = reg["camara"]
                    rel_ult = re.search(r"/deputados/(\d+)", ult.get("uriUltimoRelator") or "")
                    c.update(situacao=ult["descricaoSituacao"], orgao=ult.get("siglaOrgao") or c["orgao"], data=ult["dataHora"][:16],
                             tramitacao=ult.get("descricaoTramitacao"), despacho=ult.get("despacho"), regime=ult.get("regime") or c["regime"],
                             apreciacao=ult.get("apreciacao") or c["apreciacao"], relator=f"camara-{rel_ult.group(1)}" if rel_ult else c["relator"])
                # relator mais recente citado na tramitação
                for x in reversed(t):
                    m = re.search(r"Designad[oa] Relator[a]?,? Dep\. ([^()]+)\(([^)]+)\)", x.get("despacho") or "")
                    if m:
                        reg["relator_texto"] = relatoria(m.group(1), m.group(2), x.get("siglaOrgao"))
                        break
            # A Câmara às vezes publica dois registros com a mesma identificação (em 01/12/2026, o PL 1/2026 do Executivo
            # e um "Teste de Comissão" criado em novembro com o mesmo número). Vale o mais antigo, que é o dono do
            # número; o outro fica de fora e aparece na Saúde dos dados. As linhas vêm em ordem de código, para a escolha
            # não depender da ordem em que o banco as devolve.
            if k in vistos:
                self.sem_ligacao.append({"chave": k, "motivo": "a Câmara tem dois registros com esta identificação; vale o mais antigo, e o de "
                                         + "/".join(reversed(reg["apresentacao"].split("-"))) + " ficou de fora"})
                continue
            vistos.add(k)
            self.props[k] = reg

    _RENUMERADA = re.compile(r"\bRenumerad[oa] como? ([A-Z]{2,3}) (?:n\.? ?)?([\d.]+)/(\d{2,4})")
    _RENUMERE = re.compile(r"Renumere-se o Projeto de Lei n\.? ?([\d.]+)/(\d{4}) como Projeto de Lei Complementar")

    def _renumeradas(self):
        """O projeto de lei que virou complementar (ou o contrário) ganha registro novo na Câmara, e o antigo para no tempo.

        O despacho diz o número novo ("Renumerado como PLP 281/2025"). Quando só manda renumerar, ou quando o antigo parou em
        "Aguardando Sanção", o novo é o de mesma ementa, mesmo primeiro autor e registro posterior: nos 16 casos de 24/12/2026 em que o
        despacho traz o número, essa regra dá o mesmo resultado."""
        mesma = lambda p: (p["tipo"], re.sub(r"\W+", " ", (p.get("ementa") or "").lower()).strip(), ((p.get("autores") or [{}])[0]).get("nome"))
        projetos = [p for p in self.props.values() if p["tipo"] in ("PL", "PLP") and p.get("camara")]
        gemea, outro_tipo = {}, {"PL": "PLP", "PLP": "PL"}
        for p in projetos:
            gemea[mesma(p)] = p["chave"]
        for p in projetos:
            despacho, k = p["camara"].get("despacho") or "", p["chave"]
            dito, manda = self._RENUMERADA.search(despacho), self._RENUMERE.search(despacho)
            par = gemea.get((outro_tipo[p["tipo"]], *mesma(p)[1:]))
            if dito:
                ano = int(dito[3]) + (2000 if len(dito[3]) == 2 else 0)
                velho, novo = k, f"{dito[1]}-{int(dito[2].replace('.', ''))}-{ano}"
            elif manda and p["tipo"] == "PLP":   # o despacho do projeto antigo, copiado no registro do novo
                velho, novo = f"PL-{int(manda[1].replace('.', ''))}-{manda[2]}", k
            elif par and self.props[par]["camara"]["id"] > p["camara"]["id"] and (manda or p["camara"].get("situacao") in ("Transformado em nova proposição", "Aguardando Sanção")):
                velho, novo = k, par
            else:
                continue
            if velho in self.props and novo in self.props and velho != novo:
                self.props[velho]["virou"] = novo
                self.props[novo]["foi"] = sorted({*(self.props[novo].get("foi") or []), velho})

    def _numeros_antigos(self):
        """Os outros números de cada proposição, antes de ler os votos: a ficha é uma só, no número que a Câmara usa hoje, e o voto e o
        registro do Senado que trazem o antigo entram nela.

        A Câmara diz o que a proposição tinha antes de ela renumerar (o PL 2903/2023, do marco temporal, era o PL 490/2007) e o Senado,
        o que ela tinha lá (o PL 2142/2025 era o PLS 8/2018)."""
        por_id = {str(p["camara"]["id"]): k for k, p in self.props.items()}
        if existe(self.base, "camara", "numeros_anteriores.json"):
            for i, x in ler(self.base, "camara", "numeros_anteriores.json").items():
                if i in por_id:
                    self._tambem(por_id[i], map(chave_no_texto, x["antes"]))
        if existe(self.base, "senado", "processos_senado.json"):
            for x in (x for lst in ler(self.base, "senado", "processos_senado.json").values() for x in lst if x.get("outros")):
                nums = [chave_no_texto(n) for n in (x.get("identificacao"), *x["outros"])]
                daqui = [n for n in nums if n in self.props]
                if daqui:
                    self._tambem(max(daqui, key=lambda n: int(n.split("-")[2])), nums)

    def _tambem(self, k, numeros):
        """Anota na ficha k os outros números da proposição que não têm ficha própria, do mais antigo ao mais novo."""
        p = self.props[k]
        novos = {n for n in numeros if n and n not in self.props and n.split("-")[0] in self.COM_FICHA}
        p["outros"] = sorted({*(p.get("outros") or []), *novos}, key=lambda n: (n.split("-")[2], int(n.split("-")[1])))
        self.mesma.update({n: k for n in novos})

    def _camara_votacoes(self):
        b = f"{self.base}/camara"
        q = f"""
            with v as (select * from read_parquet('{b}/votacoes.parquet') where siglaOrgao = 'PLEN'),
                 n as (select idVotacao, count(*) n, count(voto) ditos from read_parquet('{b}/votos.parquet') group by 1),
                 vp as (select idVotacao, proposicao_siglaTipo t, proposicao_numero num, proposicao_ano a, proposicao_ementa em
                        from read_parquet('{b}/votacoes_proposicoes.parquet')
                        qualify row_number() over (partition by idVotacao order by proposicao_siglaTipo in ('REQ', 'REC'), try_cast(proposicao_id as bigint)) = 1),
                 g as (select idVotacao, any_value(orientacao) o from read_parquet('{b}/orientacoes.parquet') where siglaBancada = 'Governo' group by 1)
            select v.id, v.data, v.dataHoraRegistro, v.descricao, v.aprovacao, v.votosSim, v.votosNao, v.votosOutros, v.idEvento,
                   v.ultimaApresentacaoProposicao_idProposicao, vp.t, vp.num, vp.a, vp.em, g.o, n.n, n.ditos,
                   v.ultimaApresentacaoProposicao_descricao, v.ultimaAberturaVotacao_descricao
            from v join n on n.idVotacao = v.id left join vp on vp.idVotacao = v.id left join g on g.idVotacao = v.id
            order by v.dataHoraRegistro"""
        idx_cam = {p["camara"]["id"]: k for k, p in self.props.items()}
        objetos = ler(self.base, "camara", "objetos_votacao.json") if existe(self.base, "camara", "objetos_votacao.json") else {}
        for r in self.con.execute(q).fetchall():
            (vid, data, dh, desc, aprov, s, n, o, evento, idprop, t, num, a, em, og, nv, ditos, apresentacao, abertura) = r
            k = chave_prop(t, num, a) if t and num and a else idx_cam.get(int(idprop)) if idprop and idprop.isdigit() else None
            vid2 = f"camara-{vid}"
            self.votacoes[vid2] = {
                "id": vid2, "casa": "camara", "cod": vid, "data": data, "hora": (dh or "")[11:16], "descricao": desc,
                "resultado": _resultado_camara(aprov, desc),
                "placar": {"sim": int(s or 0), "nao": int(n or 0), "outros": int(o or 0)}, "registrados": nv,
                "orient_gov": _orient(og), "prop": k, "prop_ementa": ementa_atual(em), "evento": evento,
                # na votação secreta (a escolha para o TCU ou o CNJ), a Câmara publica o placar e quem votou, com o voto em branco: ninguém faltou
                "secreta": not ditos,
                # a eleição para um conselho não tem projeto, e a descrição da votação só traz o placar: o nome dela está no que foi apresentado
                "titulo": None if ditos or k else next(iter(re.findall(r'"([^"]+)"', apresentacao or "")), None),
                # como a Mesa pôs a votação ("Destaque para Votação em Separado do art. 6º") e, no requerimento, o que ele pedia: recortes/em_jogo.py
                "frase": re.sub(r"\s+", " ", abertura or "").strip() or None, "objeto": objetos.get(vid) or None,
                "url": f"https://www.camara.leg.br/presenca-comissoes/votacao-portal?reuniao={evento}&itemVotacao={vid.split('-')[-1]}" if evento and evento != "0" else None,
                "url_api": f"https://dadosabertos.camara.leg.br/api/v2/votacoes/{vid}",
            }
            if k and k in self.props:
                self.props[k]["votacoes"].append(vid2)
        ids = set(v["cod"] for v in self.votacoes.values() if v["casa"] == "camara")
        abertas = {vid for vid in ids if not self.votacoes[f"camara-{vid}"]["secreta"]}
        for vid, dep, voto, part, uf in self.con.execute(f"select idVotacao, deputado_id, voto, deputado_siglaPartido, deputado_siglaUf from read_parquet('{b}/votos.parquet')").fetchall():
            if vid in abertas:
                self.votos[f"camara-{vid}"].append((f"camara-{dep}", _voto(voto), partido(part), uf))
        orient = defaultdict(list)
        for vid, banc, o in self.con.execute(f"select idVotacao, siglaBancada, orientacao from read_parquet('{b}/orientacoes.parquet')").fetchall():
            if vid in ids and o:
                orient[f"camara-{vid}"].append([banc, o])
        for vid, l in orient.items():
            self.votacoes[vid]["orientacoes"] = l
        # votações do dia, pela API (os arquivos anuais saem uma vez por dia)
        if existe(self.base, "camara", "votacoes_recentes.json"):
            for v in ler(self.base, "camara", "votacoes_recentes.json"):
                vid2 = f"camara-{v['id']}"
                if vid2 in self.votacoes or not any(x.get("tipoVoto") for x in v.get("votos") or []):
                    continue   # sem voto nenhum, ou secreta, que na API vem sem placar: entra com o arquivo anual, no dia seguinte
                cont = Counter(_voto(x.get("tipoVoto")) for x in v["votos"])
                og = next((o.get("orientacaoVoto") for o in v.get("orientacoes", []) if o.get("siglaPartidoBloco") == "Governo"), None)
                self.votacoes[vid2] = {"id": vid2, "casa": "camara", "cod": v["id"], "data": v["data"], "hora": (v.get("dataHoraRegistro") or "")[11:16],
                                       "descricao": v.get("descricao"), "resultado": _resultado_camara(v.get("aprovacao"), v.get("descricao")),
                                       "placar": {"sim": cont.get("S", 0), "nao": cont.get("N", 0), "outros": sum(cont.values()) - cont.get("S", 0) - cont.get("N", 0)},
                                       "registrados": len(v["votos"]), "orient_gov": _orient(og), "prop": None, "provisoria": True,
                                       "orientacoes": [[o.get("siglaPartidoBloco"), o.get("orientacaoVoto")] for o in v.get("orientacoes", [])],
                                       "url_api": f"https://dadosabertos.camara.leg.br/api/v2/votacoes/{v['id']}"}
                for x in v["votos"]:
                    dep = x.get("deputado_") or {}
                    self.votos[vid2].append((f"camara-{dep.get('id')}", _voto(x.get("tipoVoto")), partido(dep.get("siglaPartido")), dep.get("siglaUf")))

    # ------------------------------------------------------------------ Senado
    def _senado_parlamentares(self):
        det = ler(self.base, "senado", "detalhes.json")
        self.autorias_senado = {c: d.get("autorias") or [] for c, d in det.items()}
        for s in ler(self.base, "senado", "senadores.json"):
            ip, m = s["IdentificacaoParlamentar"], s.get("Mandato") or {}
            c = ip["CodigoParlamentar"]
            d = det.get(c, {})
            fil = lista(((d.get("filiacoes") or {}).get("FiliacaoParlamentar") or {}).get("Parlamentar", {}).get("Filiacoes", {}).get("Filiacao"))
            fil = sorted(fil, key=lambda f: f.get("DataFiliacao") or "")
            mand = lista(((d.get("mandatos") or {}).get("MandatoParlamentar") or {}).get("Parlamentar", {}).get("Mandatos", {}).get("Mandato"))
            com = lista(((d.get("comissoes") or {}).get("MembroComissaoParlamentar") or {}).get("Parlamentar", {}).get("MembroComissoes", {}).get("Comissao"))
            pid = f"senado-{c}"
            bloco = ip.get("Bloco") or {}
            self.parl[pid] = {
                "id": pid, "casa": "senado", "cod": c, "nome": ip["NomeParlamentar"], "nome_civil": ip.get("NomeCompletoParlamentar"),
                "partido": partido(ip.get("SiglaPartidoParlamentar")), "uf": ip.get("UfParlamentar"), "foto": (ip.get("UrlFotoParlamentar") or "").replace("http://", "https://"),
                "email": ip.get("EmailParlamentar"), "em_exercicio": True, "sexo": (ip.get("SexoParlamentar") or "")[:1],
                "bloco": bloco.get("NomeBloco"), "membro_mesa": ip.get("MembroMesa") == "Sim",
                "partidos": [{"sigla": partido(f["Partido"]["SiglaPartido"]), "desde": f.get("DataFiliacao"), "ate": f.get("DataDesfiliacao")} for f in fil],
                "mandatos": [{"uf": x.get("UfParlamentar"), "participacao": x.get("DescricaoParticipacao"),
                              "inicio": (x.get("PrimeiraLegislaturaDoMandato") or {}).get("DataInicio"),
                              "fim": (x.get("SegundaLegislaturaDoMandato") or x.get("PrimeiraLegislaturaDoMandato") or {}).get("DataFim")} for x in mand],
                "situacao": "Exercício", "condicao": m.get("DescricaoParticipacao"),
                "comissoes": [{"oid": f"senado-{x['IdentificacaoComissao']['CodigoComissao']}", "sigla": x["IdentificacaoComissao"]["SiglaComissao"],
                               "nome": x["IdentificacaoComissao"]["NomeComissao"], "cargo": x.get("DescricaoParticipacao"),
                               "casa": x["IdentificacaoComissao"].get("SiglaCasaComissao")}
                              for x in com if not x.get("DataFim") and x["IdentificacaoComissao"].get("SiglaCasaComissao") in ("SF", "CN")
                              and not x["IdentificacaoComissao"]["SiglaComissao"].startswith(("GP", "FP"))],
                "liderancas": [], "url_oficial": f"https://www25.senado.leg.br/web/senadores/senador/-/perfil/{c}",
                "mandato_ate": ((m.get("SegundaLegislaturaDoMandato") or m.get("PrimeiraLegislaturaDoMandato") or {}).get("DataFim")),
            }
        self.blocos_senado = []
        for b in ler(self.base, "senado", "blocos.json"):
            membros = lista((b.get("Membros") or {}).get("Membro"))
            self.blocos_senado.append({"id": b["CodigoBloco"], "nome": b["NomeBloco"],
                                       # o apelido da fonte é um código ("BLPBR"); na tela, "Pelo Brasil"
                                       "apelido": b["NomeBloco"].replace("Bloco Parlamentar ", "", 1),
                                       "partidos": [partido((x.get("Partido") or {}).get("SiglaPartido")) for x in membros if not x.get("DataDesligamento")]})
        self._mesa("senado", [(x.get("Http"), c, None) for x in self._ler_mesa("senado") for c in lista(x.get("Cargo"))])
        self.liderancas = []
        for l in ler(self.base, "senado", "liderancas.json"):
            pid = f"senado-{l['codigoParlamentar']}" if l.get("casa") in ("SF", "CN") else None
            item = {"pid": pid, "nome": l.get("nomeParlamentar"), "casa": l.get("casa"), "cargo": l.get("descricaoTipoLideranca"),
                    "unidade": l.get("descricaoTipoUnidadeLideranca"), "partido": partido(l.get("siglaPartidoFiliacao")), "desde": l.get("dataDesignacao"),
                    "sigla_tipo": l.get("siglaTipoLideranca"), "sigla_unidade": l.get("siglaTipoUnidadeLideranca"), "bloco": l.get("nomeBloco")}
            self.liderancas.append(item)
            if pid and pid in self.parl:
                self.parl[pid]["liderancas"].append({"cargo": l.get("descricaoTipoLideranca"), "bancada": l.get("descricaoTipoUnidadeLideranca"), "casa": "senado", "desde": l.get("dataDesignacao")})

    def _senado_orgaos(self):
        for c in ler(self.base, "senado", "comissoes.json"):
            li = c["lista"]
            col = lista(((c["detalhe"].get("ComissoesCongressoNacional") or {}).get("Colegiados") or {}).get("Colegiado"))
            col = col[0] if col else {}
            membros = []
            for pb in lista((col.get("MembrosBlocoSF") or {}).get("PartidoBloco")):
                for m in lista((pb.get("MembrosSF") or {}).get("Membro")):
                    if not m.get("CodigoParlamentar"):
                        continue
                    membros.append({"pid": f"senado-{m['CodigoParlamentar']}", "cargo": m.get("TipoVaga"), "partido": partido(m.get("Partido")),
                                    "uf": m.get("SiglaUf"), "nome": (m.get("NomeParlamentar") or "").replace("Senador ", "").replace("Senadora ", ""),
                                    "bloco": pb.get("UnidadePartidaria")})
            for cg in lista((col.get("Cargos") or {}).get("Cargo")):
                pid = f"senado-{cg.get('CodigoParlamentar')}"
                for m in membros:
                    if m["pid"] == pid:
                        m["cargo_mesa"] = (cg.get("TipoCargo") or "").capitalize()
            oid = f"senado-{li['Codigo']}"
            self.orgaos[oid] = {"id": oid, "casa": "senado", "sigla": li["Sigla"], "nome": li["Nome"], "membros": membros,
                                "url_oficial": f"https://legis.senado.leg.br/comissoes/comissao?codcol={li['Codigo']}"}

    def _senado_votacoes(self):
        orient = {}
        for o in ler(self.base, "senado", "orientacoes.json"):
            orient[str(o.get("sequencialVotacao"))] = o
        for v in ler(self.base, "senado", "votacoes.json"):
            vid = f"senado-{v['codigoSessaoVotacao']}"
            o = orient.get(str(v.get("sequencialVotacao")))
            if v.get("votacaoSecreta") != "S" and not v.get("votos") and not o:
                continue   # votação aberta que o Senado publicou ainda sem votos nem placar: entra quando a lista sair (a Saúde dos dados avisa)
            k = chave_prop(v["sigla"], v["numero"], v["ano"]) if v.get("sigla") and v.get("numero") else None
            k = self.mesma.get(k, k)
            cont = Counter(_voto(x.get("siglaVotoParlamentar")) for x in v.get("votos") or [])
            og = None
            if o:
                og = next((x.get("voto") for x in o.get("orientacoesLideranca") or [] if x.get("partido") == "Governo"), None)
                placar = {"sim": int(o.get("qtdVotosSim") or 0), "nao": int(o.get("qtdVotosNao") or 0), "outros": int(o.get("qtdVotosAbstencao") or 0) + int(o.get("qtdObstrucoes") or 0)}
            else:
                placar = {"sim": cont.get("S", 0), "nao": cont.get("N", 0), "outros": cont.get("A", 0) + cont.get("O", 0)}
            secreta = v.get("votacaoSecreta") == "S"
            self.votacoes[vid] = {
                "id": vid, "casa": "senado", "cod": v["codigoSessaoVotacao"], "data": v.get("dataSessao"),
                "hora": ((o or {}).get("dataInicioVotacao") or "")[11:16], "descricao": v.get("descricaoVotacao"),
                "resultado": {"A": "Aprovado", "R": "Rejeitado"}.get(v.get("resultadoVotacao")), "placar": placar,
                "registrados": sum(cont.get(x, 0) for x in ("S", "N", "A", "O")), "orient_gov": _orient(og), "prop": k,
                "prop_ementa": ementa_atual(v.get("ementa")), "secreta": secreta, "ordem": int(v.get("codigoSessao") or 0) * 1000 + int(v.get("sequencialSessao") or 0),
                "orientacoes": [[x.get("partido"), x.get("voto")] for x in (o or {}).get("orientacoesLideranca") or []],
                "url": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{v['codigoMateria']}" if v.get("codigoMateria") else None,
                "id_processo": v.get("idProcesso"),
            }
            if not secreta:
                for x in v.get("votos") or []:
                    self.votos[vid].append((f"senado-{x['codigoParlamentar']}", _voto(x.get("siglaVotoParlamentar")), partido(x.get("siglaPartidoParlamentar")), x.get("siglaUFParlamentar")))
                    pid = f"senado-{x['codigoParlamentar']}"
                    if pid not in self.parl:   # senador que votou e não está mais em exercício
                        self.parl[pid] = {"id": pid, "casa": "senado", "cod": x["codigoParlamentar"], "nome": x.get("nomeParlamentar"),
                                          "partido": partido(x.get("siglaPartidoParlamentar")), "uf": x.get("siglaUFParlamentar"),
                                          "em_exercicio": False, "situacao": "Fora de exercício", "partidos": [], "comissoes": [], "liderancas": [],
                                          "foto": f"https://www.senado.leg.br/senadores/img/fotos-oficiais/senador{x['codigoParlamentar']}.jpg",
                                          "url_oficial": f"https://www25.senado.leg.br/web/senadores/senador/-/perfil/{x['codigoParlamentar']}"}
            if k:
                p = self.props.get(k)
                if p is None:
                    p = self.props[k] = {"chave": k, "tipo": v["sigla"], "numero": int(v["numero"]), "ano": int(v["ano"]),
                                         "descricao_tipo": None, "ementa": ementa_atual(v.get("ementa")), "apresentacao": v.get("dataApresentacao"),
                                         "executivo": False, "autores": [], "camara": None, "senado": None, "votacoes": []}
                p["votacoes"].append(vid)
                p.setdefault("senado_ids", set()).add(v.get("idProcesso"))
                p["senado"] = p.get("senado") or {"id": v.get("idProcesso"), "codigo_materia": v.get("codigoMateria"),
                                                  "url": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{v['codigoMateria']}" if v.get("codigoMateria") else None}
        # situação no Senado das proposições do Executivo remetidas pela Câmara
        if existe(self.base, "senado", "processos_pl.json"):
            for k, lst in ler(self.base, "senado", "processos_pl.json").items():
                if k not in self.props:
                    continue
                cand = [x for x in lst if x.get("objetivo") == "Revisora" or x.get("autoria") == "Câmara dos Deputados" or x.get("casaIdentificadora") == "SF"]
                if not cand:
                    self.sem_ligacao.append({"chave": k, "motivo": "processo no Senado sem indicação de origem na Câmara"})
                    continue
                x = cand[0]
                self.props[k]["senado"] = {"id": x.get("id"), "codigo_materia": x.get("codigoMateria"), "situacao": x.get("situacaoAtual"),
                                           "data": x.get("dataSituacaoAtual"), "norma": x.get("normaGerada"), "tramitando": x.get("tramitando"),
                                           "url": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{x['codigoMateria']}" if x.get("codigoMateria") else None}
        # situação oficial no Senado, lei gerada, nome de uso e a Casa em que começou, das que passaram por lá. Quando houve duas
        # passagens (a da iniciativa e a da volta com o texto da Câmara), vale a última
        for lst in (ler(self.base, "senado", "processos_senado.json") if existe(self.base, "senado", "processos_senado.json") else {}).values():
            for x in lst:
                if chave_no_texto(x.get("identificacao")):
                    self.no_senado[chave_no_texto(x["identificacao"])].append(x)
        juntos = defaultdict(list)
        for k, lst in self.no_senado.items():
            juntos[self.mesma.get(k, k)] += lst
        # a que o Plenário de lá decidiu sem votação nominal também tem ficha: é para ela que a página "O que se votou" leva
        sessoes = ler(self.base, "senado", "resultados_plenario.json") if existe(self.base, "senado", "resultados_plenario.json") else {}
        for i in (i for mes in sessoes.values() for s in mes for i in s["itens"] if i.get("siglaMateria") in self.COM_FICHA):
            k = chave_prop(i["siglaMateria"], i.get("numeroMateria"), i.get("anoMateria"))
            k = self.mesma.get(k, k)
            if k not in self.props and juntos.get(k):
                self.props[k] = self._nova(k, juntos[k], next((x["ementa"] for x in reversed(juntos[k]) if x.get("ementa")), i.get("ementaPapeleta")))
        for k, lst in juntos.items():
            if k in self.props:
                self._do_senado(self.props[k], lst)
                self._tambem(k, (chave_no_texto(n) for x in lst for n in x.get("outros") or []))

    @staticmethod
    def _do_senado(p, lst):
        """Preenche a proposição com os registros dela no Senado. A situação é a do último; os outros dizem quem apresentou e onde."""
        lst = sorted(lst, key=lambda x: x.get("dataApresentacao") or "")
        x, inicial = lst[-1], next((y for y in lst if y.get("objetivo") == "Iniciadora"), None)
        # o projeto de resolução do Senado só corre lá, e o serviço não diz o objetivo dele
        p["origem"], p["apelido"] = "senado" if inicial or p["tipo"] == "PRS" else "camara", _apelido(x) or _apelido(lst[0]) or p.get("apelido")
        antes = p.get("senado") or {}
        if not antes.get("situacao") or (x.get("situacaoAtual") and (x.get("dataSituacaoAtual") or "") > (antes.get("data") or "")):
            p["senado"] = {"id": x.get("id"), "codigo_materia": x.get("codigoMateria"), "situacao": x.get("situacaoAtual"), "data": x.get("dataSituacaoAtual"),
                           "tramitando": x.get("tramitando"),
                           "url": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{x['codigoMateria']}" if x.get("codigoMateria") else None}
        p["senado"]["norma"] = p["senado"].get("norma") or antes.get("norma") or next((y["normaGerada"] for y in lst if y.get("normaGerada")), None)
        # no registro da segunda Casa a autoria é só "Câmara dos Deputados": quem apresentou vem à parte, quando a coleta leu o detalhe
        quem = next((y["iniciativa"] for y in lst if y.get("iniciativa")), None) or [t.strip() for t in ((inicial or x).get("autoria") or "").split(", ") if t.strip()]
        if quem and (not p["autores"] or (len(p["autores"]) == 1 and p["autores"][0]["nome"] in ("Câmara dos Deputados", "Senado Federal"))):
            p["autores"] = [{"pid": None, "nome": t} for t in quem]

    # ------------------------------------------------------------------ Congresso
    def _congresso(self):
        prazos = ler(self.base, "congresso", "prazos.json")
        por_proc = defaultdict(list)
        for p in prazos:
            por_proc[str(p.get("idProcesso"))].append(p)
        self.prazos = prazos
        self.processos_prazos = ler(self.base, "congresso", "processos_prazos.json") if existe(self.base, "congresso", "processos_prazos.json") else {}
        self.mpvs = []
        for m in ler(self.base, "congresso", "mpv.json"):
            if "ANTES DA EC 32" in (m.get("situacaoAtual") or "") or not m.get("situacaoAtual"):
                continue
            ident = m["identificacao"]  # "MPV 1381/2026"
            mm = re.match(r"(\w+) (\d+)(?:-\d+)?/(\d{4})", ident)
            k = chave_prop(*mm.groups()) if mm else None
            pz = [x for x in por_proc.get(str(m["id"]), []) if "Medida Provis" in (x.get("tipoPrazo") or "")]
            fim = max((x["fimPrazo"] for x in pz), default=None)
            reg = {"chave": k, "id": m["id"], "codigo_materia": m.get("codigoMateria"), "ementa": ementa_atual(m.get("ementa")), "situacao": m.get("situacaoAtual"),
                   "data_situacao": m.get("dataSituacaoAtual"), "apresentacao": m.get("dataApresentacao"), "tramitando": m.get("tramitando") == "Sim",
                   "prazo_fim": fim, "prorrogada": any(x.get("prorrogado") == "Sim" for x in pz), "prazos": [{"tipo": x.get("tipoPrazo"), "inicio": x.get("inicioPrazo"),
                   "fim": x.get("fimPrazo"), "fase": x.get("descricaoTipoFase")} for x in por_proc.get(str(m["id"]), [])],
                   "norma": m.get("normaGerada"), "apelido": m.get("apelido"),
                   "url": f"https://www.congressonacional.leg.br/materias/medidas-provisorias/-/mpv/{m['codigoMateria']}" if m.get("codigoMateria") else None}
            self.mpvs.append(reg)
            if k:
                p = self.props.get(k)
                if p is None:
                    p = self.props[k] = {"chave": k, "tipo": "MPV", "numero": int(mm.group(2)), "ano": int(mm.group(3)), "descricao_tipo": "Medida Provisória",
                                         "ementa": ementa_atual(m.get("ementa")), "apresentacao": m.get("dataApresentacao"), "executivo": True,
                                         "autores": [{"pid": None, "nome": "Presidência da República"}], "camara": None, "senado": None, "votacoes": []}
                p["congresso"] = {k2: reg[k2] for k2 in ("id", "situacao", "data_situacao", "prazo_fim", "prorrogada", "url", "norma")}
        self.vetos = []
        for v in ler(self.base, "congresso", "vetos.json"):
            m, mv = v.get("Materia") or {}, v.get("MateriaVetada") or {}
            kv = chave_prop(mv["Sigla"], mv["Numero"], mv["Ano"]) if mv.get("Sigla") and mv.get("Numero") else None
            self.vetos.append({"chave": chave_prop("VET", m.get("Numero"), m.get("Ano")), "codigo": m.get("Codigo"), "numero": m.get("Numero"), "ano": m.get("Ano"),
                               "assunto": v.get("Assunto"), "ementa": ementa_atual(m.get("Ementa")), "total": v.get("Total") == "Sim",
                               "dispositivos": int(v.get("QuantidadeDispositivos") or 0), "publicacao": v.get("DataPublicacao"),
                               "recebimento": v.get("DataRecebimentoCongresso"), "sobrestamento": v.get("DataSobrestacaoPauta"),
                               "sobrestando": v.get("SobrestandoPauta") == "Sim", "materia_vetada": kv,
                               "norma": ((mv.get("NormaGerada") or {}).get("NomeNorma")),
                               "url": f"https://www.congressonacional.leg.br/materias/vetos/-/veto/detalhe/{v.get('Codigo')}",
                               "url_dispositivos": v.get("UrlDispositivos")})
        self.processos_presidencia = ler(self.base, "congresso", "processos_presidencia.json")
        for x in self.processos_presidencia:
            mm = re.match(r"(\w+) (\d+)/(\d{4})", x.get("identificacao") or "")
            if not mm or mm.group(1) not in ("PL", "PLP", "PEC", "PLN"):
                continue
            k = chave_prop(*mm.groups())
            p = self.props.get(k)
            if p is None:
                p = self.props[k] = {"chave": k, "tipo": mm.group(1), "numero": int(mm.group(2)), "ano": int(mm.group(3)), "descricao_tipo": x.get("tipoDocumento"),
                                     "ementa": ementa_atual(x.get("ementa")), "apresentacao": x.get("dataApresentacao"), "executivo": True,
                                     "autores": [{"pid": None, "nome": x.get("autoria")}], "camara": None, "senado": None, "votacoes": []}
            p["executivo"] = True
            p["congresso" if mm.group(1) == "PLN" else "senado"] = {"id": x.get("id"), "codigo_materia": x.get("codigoMateria"), "situacao": x.get("situacaoAtual"),
                                    "data": x.get("dataSituacaoAtual"), "tramitando": x.get("tramitando"),
                                    "url": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{x['codigoMateria']}" if x.get("codigoMateria") else None}
        # o que o Executivo mandou: o nome de uso ("Reajuste dos policiais do DF") e, do que já saiu do Congresso, o desfecho e a lei gerada
        for x in ler(self.base, "congresso", "processos_executivo.json") if existe(self.base, "congresso", "processos_executivo.json") else []:
            mm = re.match(r"(MPV|PLN|PL|PLP|PEC) (\d+)/(\d{4})$", x.get("identificacao") or "")
            p = self.props.get(chave_prop(*mm.groups())) if mm else None
            if p is None:
                continue
            p["apelido"] = _apelido(x) or p.get("apelido")
            if not x.get("situacaoAtual") or x.get("tramitando") != "Não":
                continue
            campo, mp = "congresso" if mm.group(1) in ("MPV", "PLN") else "senado", mm.group(1) == "MPV"
            if not p.get(campo):
                p[campo] = {"id": x.get("id"), "codigo_materia": x.get("codigoMateria"), "situacao": x["situacaoAtual"], "data_situacao" if mp else "data": x.get("dataSituacaoAtual"),
                            "tramitando": False if mp else "Não", "url": None if not x.get("codigoMateria") else
                            (f"https://www.congressonacional.leg.br/materias/medidas-provisorias/-/mpv/{x['codigoMateria']}" if mp else f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{x['codigoMateria']}")}
            p[campo]["norma"] = p[campo].get("norma") or x.get("normaGerada")
        self._citadas()
        # o projeto de lei de conversão é o texto da medida provisória com as mudanças do Congresso, e a Câmara deixa de atualizar o
        # registro dele: vale o desfecho da MP. As de 2022 não estão nos arquivos dela, e o despacho às vezes as cita pelo número
        por_id = {str((p.get("camara") or {}).get("id")): k for k, p in self.props.items() if p["tipo"] == "MPV"}
        for p in self.props.values():
            if p["tipo"] == "PLV":
                cit = re.search(r"\bMPV (\d+)/(\d{4})", p["camara"].get("despacho") or "")
                mp = por_id.get(p.pop("principal", None)) or (f"MPV-{int(cit[1])}-{cit[2]}" if cit else None)
                p["mp"] = mp if mp in self.props else None

    # os tipos que viram lei ou outra norma têm ficha; um aviso do TCU ou uma mensagem abre a página oficial
    COM_FICHA = ("PL", "PLP", "PEC", "PDL", "MPV", "PLN", "PLV", "PLS", "PLC", "PDS", "PDC", "PRS", "PRC")

    def _citadas(self):
        """A ficha das proposições que um prazo ou um veto do Congresso cita, e como terminou cada veto total.

        A base tem as apresentadas a partir do ano inicial, as votadas em Plenário e as do Executivo; a que espera sanção pode ser de
        2005. E um projeto antigo ganha número novo quando passa de uma Casa à outra: o PLS 284/2012 é também o PL 2269/2026, e é por
        esse que a Câmara e o texto do veto o citam. A ficha fica no número mais novo que a base tem, e os outros levam a ela
        (self.mesma)."""
        from recortes.leitura import proposicao_citada, resultado_do_veto
        def numero_vetado(ementa):   # "Veto total aposto ao Projeto de Lei nº 2.234, de 2023 (nº 49, de 2018, no Senado Federal)"
            cit = proposicao_citada(ementa)
            return f"{cit[0]} {cit[1]}/{cit[2]}" if cit and cit[0] != "PLV" else None
        ler_se = lambda nome, vazio: ler(self.base, "congresso", nome) if existe(self.base, "congresso", nome) else vazio
        citados, totais = ler_se("processos_citados.json", {}), ler_se("vetos_totais.json", [])
        grupos = []   # (números da mesma proposição, registros no Senado, ementa)
        for i, x in self.processos_prazos.items():
            nums = [x.get("identificacao"), x.get("inicial"), *(x.get("outros") or [])]
            do_senado = x.get("casaIniciadora") == "SF"
            grupos.append((nums, [{"id": int(i), "codigoMateria": x.get("codigoMateria"), "objetivo": "Iniciadora" if do_senado and x.get("inicial") in (None, x.get("identificacao")) else None,
                                   "situacaoAtual": x.get("situacao"), "dataSituacaoAtual": x.get("dataSituacao"), "tramitando": x.get("tramitando"),
                                   "dataApresentacao": x.get("apresentacao"), "iniciativa": x.get("iniciativa")}], x.get("ementa")))
        for v in ler(self.base, "congresso", "vetos.json"):
            m, mv = v.get("Materia") or {}, v.get("MateriaVetada") or {}
            if mv.get("Sigla") and mv.get("Numero"):
                grupos.append(([f"{mv['Sigla']} {mv['Numero']}/{mv['Ano']}", numero_vetado(m.get("Ementa"))], [], mv.get("Ementa")))
        grupos += [([x.get("materia"), numero_vetado(x.get("ementa"))], [], None) for x in totais]
        for nums, lst, ementa in grupos:
            com_ficha = lambda ts: [k for k in map(chave_no_texto, ts) if k and k.split("-")[0] in self.COM_FICHA]   # a medida provisória chega numa MSG
            nums = com_ficha(nums)
            nums += com_ficha(t for k in nums for x in citados.get(k) or [] for t in x.get("outros") or [])
            if not nums:
                continue
            nums = sorted(dict.fromkeys(nums), key=lambda k: (int(k.split("-")[2]), int(k.split("-")[1])), reverse=True)
            na_base = [k for k in nums if k in self.props]
            k = next((k for k in na_base if self.props[k].get("camara")), na_base[0] if na_base else nums[0])
            juntos = {}   # o mesmo registro pode vir da lista do Senado, da busca pelo número e do prazo: vale o que cada um tem
            for x in [x for n in nums for x in self.no_senado.get(n, []) + (citados.get(n) or [])] + lst:
                juntos.setdefault(x["id"], {}).update({c: y for c, y in x.items() if y})
            lst = list(juntos.values())
            if k not in self.props:
                if ementa is None:   # veto já votado: sem prazo nem veto por votar, nenhuma página leva a esta proposição
                    continue
                self.props[k] = self._nova(k, lst, ementa)
            p = self.props[k]
            if p["tipo"] not in ("MPV", "PLN") and lst:
                self._do_senado(p, lst)
            self._tambem(k, nums)
        for v in self.vetos:
            v["materia_vetada"] = self.mesma.get(v["materia_vetada"], v["materia_vetada"])
        for x in totais:
            k = chave_no_texto(x["materia"])
            k = self.mesma.get(k, k)
            if k in self.props:
                self.vetos_totais[k] = {"num": x["veto"].split(" ")[1], "url": f"https://www.congressonacional.leg.br/materias/vetos/-/veto/detalhe/{x['codigo']}",
                                        "resultado": resultado_do_veto(x), "data": x.get("data")}
                if x.get("norma"):   # derrubado o veto, a lei sai no registro dele
                    self.props[k]["senado"] = {**(self.props[k].get("senado") or {}), "norma": (self.props[k].get("senado") or {}).get("norma") or x["norma"]}

    @staticmethod
    def _nova(k, lst, ementa):
        """Uma proposição que nenhuma lista por ano trouxe, com o que o Congresso informa dela."""
        tipo, numero, ano = k.split("-")
        lst = sorted(lst, key=lambda x: x.get("dataApresentacao") or "")
        x = lst[-1] if lst else {}
        inicial = next((y for y in lst if y.get("objetivo") == "Iniciadora"), x)
        executivo = tipo in ("MPV", "PLN") or any("Presidência da República" in ((y.get("iniciativa") or [y.get("autoria")])[0] or "") for y in lst)
        p = {"chave": k, "tipo": tipo, "numero": int(numero), "ano": int(ano), "descricao_tipo": None, "ementa": ementa_atual(ementa), "apresentacao": inicial.get("dataApresentacao"),
             "executivo": executivo, "autores": [{"pid": None, "nome": "Presidência da República"}] if executivo else [],
             "camara": None, "senado": None, "votacoes": []}
        if tipo in ("MPV", "PLN") and x:
            p["apelido"] = _apelido(x)
            p["congresso"] = {"id": x.get("id"), "situacao": x.get("situacaoAtual"), "data_situacao": x.get("dataSituacaoAtual"), "norma": x.get("normaGerada"),
                              "tramitando": x.get("tramitando"), "url": f"https://www.congressonacional.leg.br/materias/medidas-provisorias/-/mpv/{x['codigoMateria']}" if tipo == "MPV" and x.get("codigoMateria") else None}
        return p

    def _autoria(self):
        """Quem apresentou cada proposição, num jeito só (tratamento/autoria.py). Fica por último: precisa das fichas das duas Casas."""
        antigos = ler(self.base, "senado", "senadores_legislaturas.json") if existe(self.base, "senado", "senadores_legislaturas.json") else []
        quem = Autoria(chave_busca, partido, self.parl, getattr(self, "sexo_deputados", {}), [s["IdentificacaoParlamentar"] for s in antigos],
                       [o["nome"] for o in self.orgaos.values() if o["casa"] == "senado"])
        for p in self.props.values():
            todos = [quem.autor(a) for a in p["autores"]]
            # a página mostra os primeiros; `assinam` tem todos os que têm ficha, na ordem, e é com ele que se conta a autoria de cada um
            p["autores"], p["n_autores"], p["assinam"] = todos[:12], len(todos), [a.get("pid") for a in todos]

    # ------------------------------------------------------------------ TSE
    def _tse(self):
        def le(n):
            with open(os.path.join(self.base, "tse", n), encoding="utf-8") as f:
                return list(csv.DictReader(f))
        self.eleitos_camara = le("camara_2027.csv")
        self.eleitos_senado = le("senado_2027.csv")
        # o pacote liga pelo nome civil; quem concorreu só com o nome social, ou mudou o registro, fica sem código:
        # vale então o nome de urna, no mesmo estado, desde que seja de um deputado só
        nomes = defaultdict(list)
        for pid, p in self.parl.items():
            if p["casa"] == "camara":
                nomes[(chave_busca(p["nome"]), p.get("uf"))].append(pid)
        ligados = {e["dep_id"] for e in self.eleitos_camara if e.get("dep_id")}
        for e in self.eleitos_camara:
            if not e.get("dep_id"):
                c = nomes.get((chave_busca(e.get("nome_urna")), e.get("uf"))) or []
                if len(c) == 1 and c[0].split("-")[1] not in ligados:
                    e["dep_id"] = c[0].split("-")[1]
            if e.get("dep_id"):
                pid = f"camara-{e['dep_id']}"
                if pid in self.parl:
                    self.parl[pid]["eleito_2027"] = {"partido": partido(e["partido"]), "situacao": e.get("situacao"), "votos": int(float(e.get("votos") or 0))}
        for e in self.eleitos_senado:
            pid = f"senado-{e['sen_id']}"
            if pid in self.parl:
                self.parl[pid]["senado_2027"] = {"origem": e.get("origem"), "partido": partido(e["partido"])}
        # quem tem mandato até 2031 e foi eleito governador deixa a cadeira ao 1º suplente: a composição de 2027 conta o suplente, como o
        # simulador de coalizões
        self.suplentes_2027 = []
        for e in self.eleitos_senado:
            s = SUPLENTES_2027.get(e["sen_id"])
            if s:
                self.suplentes_2027.append({"id": f"senado-{e['sen_id']}", "nome": e["nome"], "uf": e["uf"], "partido": partido(e["partido"]), "suplente": s[0], "partido_suplente": partido(s[1])})
                e["partido"] = s[1]

    # ------------------------------------------------------------------ governismo
    def _governismo(self):
        """Taxa de voto com o governo: votações nominais do Plenário em que o Governo orientou Sim ou Não.
        Conta como alinhado o voto igual à orientação; a base é o total de votos Sim, Não, Abstenção e Obstrução."""
        por_parl = defaultdict(lambda: [0, 0])
        por_parl_ano = defaultdict(lambda: defaultdict(lambda: [0, 0]))
        for vid, v in self.votacoes.items():
            og = v.get("orient_gov")
            if og not in ("S", "N"):
                continue
            al = 0
            for pid, voto, part, uf in self.votos.get(vid, []):
                if voto in ("S", "N", "A", "O"):
                    ok = 1 if voto == og else 0
                    al += ok
                    por_parl[pid][0] += ok
                    por_parl[pid][1] += 1
                    pa = por_parl_ano[pid][(v["data"] or "")[:4]]
                    pa[0] += ok
                    pa[1] += 1
            v["alinhados"] = al
            v["governo_venceu"] = (v.get("resultado") in SIM_VENCEU) == (og == "S") if v.get("resultado") else None
        for pid, (a, n) in por_parl.items():
            if pid in self.parl:
                self.parl[pid]["governismo"] = {"alinhados": a, "votos": n, "taxa": round(100 * a / n, 1) if n else None,
                                                "por_ano": {ano: {"alinhados": x[0], "votos": x[1], "taxa": round(100 * x[0] / x[1], 1) if x[1] else None}
                                                            for ano, x in sorted(por_parl_ano[pid].items())}}

    # ------------------------------------------------------------------ discursos e tom
    def _discursos(self):
        for casa in ("camara", "senado"):
            caminho = os.path.join(self.base, "discursos", f"{casa}.json")
            if not os.path.exists(caminho):
                continue
            with open(caminho, encoding="utf-8") as f:
                for pid, v in json.load(f).items():
                    self.discursos[pid] = v.get("itens") or []

    def pastas_tom(self):
        """Onde estão os rótulos do tom (config/site.json, "tom.pastas"). "dados/..." fica fora do git."""
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        dados = os.path.dirname(os.path.abspath(self.base))
        out = []
        for p in (self.cfg.get("tom") or {}).get("pastas") or ["dados/tom"]:
            out.append(os.path.join(dados, p[len("dados/"):]) if p.startswith("dados/") else os.path.join(raiz, p))
        return out

    def _tom(self):
        """Rótulos do tom: arquivos JSON com {"rotulos": [...]} (ou a lista), um por noite de leitura. O mais novo vale."""
        arquivos = []
        self.tom_metodo = None   # _metodo.json: como a leitura foi feita e a concordância medida (vai para o site)
        for pasta in self.pastas_tom():
            if not os.path.isdir(pasta):
                continue
            if os.path.exists(os.path.join(pasta, "_metodo.json")):
                with open(os.path.join(pasta, "_metodo.json"), encoding="utf-8") as f:
                    self.tom_metodo = json.load(f)
            arquivos += sorted(os.path.join(pasta, n) for n in os.listdir(pasta) if n.endswith(".json") and not n.startswith("_"))
        for a in arquivos:
            with open(a, encoding="utf-8") as f:
                d = json.load(f)
            for r in d.get("rotulos", []) if isinstance(d, dict) else d:
                if r.get("k") and r.get("rotulo"):
                    self.tom[r["k"]] = r

    # ------------------------------------------------------------------ o que se votou
    def _deliberacoes(self):
        """Tudo o que o Plenário da Câmara, o do Senado e as sessões conjuntas do Congresso decidiram desde o início da
        legislatura, com e sem votação nominal. Base da página O que se votou (recortes/gerar.py, _semanas).

        self.conhecidas guarda a ementa oficial e o código na Câmara de toda proposição citada, inclusive as de antes de
        2023 que só aparecem nas votações (a base de proposições começa em 2023)."""
        self.deliberacoes = []
        self.conhecidas = {k: {"ementa": p.get("ementa"), "camara_id": str((p.get("camara") or {}).get("id") or "") or None}
                           for k, p in self.props.items()}
        if self.fontes_ok["camara"] and existe(self.base, "camara", "votacoes_proposicoes.parquet"):
            self._camara_deliberacoes()
        if self.fontes_ok["senado"] and existe(self.base, "senado", "resultados_plenario.json"):
            self._senado_deliberacoes()
        self.deliberacoes.sort(key=lambda e: (e["data"], e.get("hora") or "", e["casa"], e["id"]))

    def _camara_deliberacoes(self):
        from recortes.leitura import deliberacao_camara, proposicao_citada, sem_placar
        b = f"{self.base}/camara"
        principais = ("PL", "PLP", "PEC", "MPV", "PDL", "PDC", "PLN", "PRC")
        vp = defaultdict(list)
        for vid, pid, t, n, a, em in self.con.execute(
                f"""select idVotacao, proposicao_id, proposicao_siglaTipo, proposicao_numero, proposicao_ano, proposicao_ementa
                    from read_parquet('{b}/votacoes_proposicoes.parquet')""").fetchall():
            if not (t and n and a):
                continue
            k = chave_prop(t, n, a)
            vp[vid].append(k)
            c = self.conhecidas.setdefault(k, {"ementa": None, "camara_id": None})
            c["ementa"] = c["ementa"] or ementa_atual(em)
            c["camara_id"] = c["camara_id"] or (str(pid) if pid else None)
        por_id = {c["camara_id"]: k for k, c in self.conhecidas.items() if c.get("camara_id")}
        inicio = f"{self.cfg['ano_inicial']}-02-01"
        linhas = self.con.execute(f"""select id, data, dataHoraRegistro, descricao, aprovacao from read_parquet('{b}/votacoes.parquet')
                                      where siglaOrgao = 'PLEN' and data >= '{inicio}'""").fetchall()
        vistas = {r[0] for r in linhas}
        if existe(self.base, "camara", "votacoes_recentes.json"):   # as do dia, pela API (os arquivos anuais saem de madrugada)
            linhas += [(v["id"], v.get("data"), v.get("dataHoraRegistro"), v.get("descricao"), v.get("aprovacao"))
                       for v in ler(self.base, "camara", "votacoes_recentes.json")
                       if v.get("id") not in vistas and v.get("siglaOrgao") in (None, "PLEN") and v.get("data")]
        evs = []
        for vid, data, dh, desc, aprov in linhas:
            lido = deliberacao_camara(desc, aprov)
            if not lido:
                continue
            tipo, res = lido
            ligadas = vp.get(vid) or []
            pref = por_id.get(vid.split("-")[0])
            reg = next((x for x in ([pref] if pref else []) + ligadas if x.split("-")[0] in principais), None) or pref or (ligadas[0] if ligadas else None)
            cit = proposicao_citada(desc)
            kc = chave_prop(*cit) if cit else None
            kc = self.mesma.get(kc, kc)
            if kc and reg and kc.rsplit("-", 1)[0] == reg.rsplit("-", 1)[0]:
                kc = None   # mesmo número com outro ano é erro de digitação do registro (o PL 4416/2021 citado como de 2023)
            k = reg
            # a descrição cita outra proposição: a urgência registrada em cada proposição apensada, a mensagem que virou
            # decreto legislativo, a PEC votada no registro de outra PEC. Vale a citada, se a base a conhece e se é do
            # mesmo tipo do registro (ou se o registro não é uma proposição principal).
            if (kc and kc != reg and cit[0] != "PLV" and kc in self.conhecidas
                    and (reg is None or reg.split("-")[0] not in principais or reg.split("-")[0] == cit[0])):
                k = kc
            if not k:
                continue
            vid2 = f"camara-{vid}"
            # a sessão que passa da meia-noite guarda a data em que começou, e só o registro traz o dia certo: sem ele,
            # a votação da 0h10 apareceria antes da votação das 20h da véspera
            dia = data[:10]
            if dh and dh[11:13] < "06" and dh[:10] == (dt.date.fromisoformat(dia) + dt.timedelta(days=1)).isoformat():
                dia = dh[:10]
            evs.append({"casa": "camara", "id": vid, "data": dia, "hora": (dh or "")[11:16] or None, "k": k, "tipo": tipo, "res": res,
                        "texto": sem_placar(desc), "vid": [vid2] if vid2 in self.votacoes else [],
                        "reg": reg if reg and reg != k else None, "cita": kc if kc and kc != k and cit[0] != "PLV" else None})
        # O texto votado no registro de outra proposição leva junto as demais decisões daquele registro na mesma semana
        # (a redação final, os destaques), que não citam proposição nenhuma.
        semana = lambda d: (dt.date.fromisoformat(d) - dt.timedelta(days=dt.date.fromisoformat(d).weekday())).isoformat()
        mudou = {(e["reg"], semana(e["data"])): e["k"] for e in evs
                 if e["reg"] and e["tipo"] in ("texto", "texto_base", "turno1", "turno2", "emendas_senado")}
        for e in evs:
            novo = mudou.get((e["k"], semana(e["data"])))
            if novo and not e["reg"]:
                e["reg"], e["k"] = e["k"], novo
                if e.get("cita") == novo:
                    e["cita"] = None
        # A votação nominal acompanha a decisão: vai para a ficha da proposição que foi de fato a voto. A PEC 26/2026, do ajuste
        # fiscal, foi votada em dezembro no registro da PEC 287/2016, a da Previdência.
        for e in evs:
            v = self.votacoes[e["vid"][0]] if e["vid"] else None
            if v and v["prop"] != e["k"]:
                if v["prop"] in self.props:
                    self.props[v["prop"]]["votacoes"] = [x for x in self.props[v["prop"]]["votacoes"] if x != v["id"]]
                v.update(reg=e["reg"] or v["prop"], prop=e["k"], prop_ementa=(self.conhecidas.get(e["k"]) or {}).get("ementa"))
                if e["k"] in self.props:
                    self.props[e["k"]]["votacoes"].append(v["id"])
        # A mesma decisão registrada várias vezes (a urgência pedida para a principal aparece em cada apensada; o mesmo
        # requerimento de interstício, duas ou três vezes): fica uma, a nominal se houver.
        num_req = re.compile(r"Requerimento n[º°o.]*\s*([\d.]+)", re.I)
        guardadas = {}
        for e in evs:
            m = num_req.search(e["texto"])
            if e["tipo"] == "urgencia":
                chave = (e["k"], e["data"], "urgencia", e["res"])
            elif m and e["tipo"] in ("requerimento", "intersticio", "preferencia"):
                chave = (e["k"], e["data"], "req", m.group(1).replace(".", ""), e["res"])
            else:
                chave = (e["k"], e["data"], e["id"])
            atual = guardadas.get(chave)
            if atual is None or (e["vid"] and not atual["vid"]):
                guardadas[chave] = e
        self.deliberacoes += list(guardadas.values())

    def _senado_deliberacoes(self):
        from recortes.leitura import desfecho_senado, linhas_resultado
        nominais = defaultdict(list)
        for vid, v in self.votacoes.items():
            if v["casa"] == "senado" and v.get("prop"):
                nominais[(v["prop"], (v.get("data") or "")[:10])].append(vid)
        for _, sessoes in sorted(ler(self.base, "senado", "resultados_plenario.json").items()):
            for s in sessoes:
                casa = "congresso" if s.get("siglaCasa") == "CN" else "senado"
                d = s.get("dataSessao") or ""
                if not re.fullmatch(r"\d{2}/\d{2}/\d{4}", d):
                    continue
                data = f"{d[6:10]}-{d[3:5]}-{d[:2]}"
                for i in s.get("itens") or []:
                    sig = (i.get("siglaMateria") or "").strip().upper()
                    if not sig or sig in ("RQS", "REQ") or not i.get("numeroMateria") or not i.get("anoMateria"):
                        continue   # requerimento avulso (sessão especial, voto de aplauso): não é proposição
                    k = chave_prop(sig, i["numeroMateria"], i["anoMateria"])
                    k = self.mesma.get(k, k)
                    frase, res, destino = desfecho_senado(i.get("textoResultado"), i.get("indicadorDeliberacao"), casa == "congresso")
                    c = self.conhecidas.setdefault(k, {"ementa": None, "camara_id": None})
                    c["ementa"] = c["ementa"] or ementa_atual(i.get("ementaPapeleta"))
                    self.deliberacoes.append({
                        "casa": casa, "id": f"{s.get('codigoSessao')}-{i.get('sequencialItem')}", "data": data, "hora": s.get("horaSessao"),
                        "k": k, "tipo": None, "res": res, "texto": frase, "linhas": linhas_resultado(i.get("textoResultado")),
                        "destino": destino, "vid": sorted(nominais.get((k, data), [])), "sessao": s.get("descricaoTipoSessao"),
                        "papel": i.get("DescricaoObjetivoProcesso"),
                        "url": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{i['codigoMateria']}" if i.get("codigoMateria") else None})

    # ------------------------------------------------------------------ temas
    def _temas(self):
        """O tema de cada proposição, dado pela Câmara, e o de cada votação: o da proposição que foi de fato a voto. Fica por último
        porque é _deliberacoes que acerta qual foi.

        Uma proposição pode ter mais de um tema. O Senado não usa essa lista: a votação de lá leva o tema que a Câmara deu à mesma
        proposição, e a que nunca passou por aqui (uma resolução do Senado) fica sem tema."""
        por_id = defaultdict(list)
        if self.fontes_ok["camara"] and existe(self.base, "camara", "temas.parquet"):
            for i, cod, nome in self.con.execute(f"select id, try_cast(cod as int) c, nome from read_parquet('{self.base}/camara/temas.parquet') order by c").fetchall():
                por_id[i].append(cod)
                self.temas[cod] = nome
        for p in self.props.values():
            p["temas"] = por_id.get(str((p.get("camara") or {}).get("id")), [])
        for v in self.votacoes.values():
            v["temas"] = (self.props.get(v.get("prop")) or {}).get("temas") or []

    def em_exercicio_em(self, pid, data):
        p = self.parl.get(pid)
        if not p or "exercicio" not in p:
            return None
        for ini, fim in p["exercicio"]:
            if ini <= data and (fim is None or data < fim):
                return True
        return False


def _voto(v):
    v = (v or "").strip().lower()
    if v in ("sim", "s"):
        return "S"
    if v in ("não", "nao", "n"):
        return "N"
    if v.startswith("absten"):
        return "A"
    if v.startswith("obstru"):
        return "O"
    # Câmara: "Artigo 17" (o Presidente não vota, art. 17 do Regimento; é assim que vêm os arquivos anuais e a API);
    # Senado: "Presidente (art. 51 RISF)"
    if v.startswith(("art. 17", "artigo 17", "presidente")):
        return "P"
    return "X"  # ausência, licença, missão, não registrou voto etc.


SIM_VENCEU = ("Aprovado", "Texto mantido")


def _resultado_camara(aprovacao, descricao):
    """Aprovado ou Rejeitado, como a Câmara marca. Na votação de destaque a marca vem vazia e quem diz o resultado é a
    descrição: vota-se Sim para manter o trecho no texto ("Mantido o texto") e, sem os votos necessários, ele sai
    ("Suprimido o texto", às vezes com mais Sim do que Não, porque emenda à Constituição pede 308)."""
    if str(aprovacao) in ("0", "1"):
        return "Aprovado" if str(aprovacao) == "1" else "Rejeitado"
    d = (descricao or "").strip().lower()
    return "Texto mantido" if d.startswith("mantid") else "Texto suprimido" if d.startswith("suprimid") else None


def _orient(o):
    o = (o or "").strip().lower()
    return {"sim": "S", "não": "N", "nao": "N", "liberado": "L", "obstrução": "O", "obstrucao": "O", "abstenção": "A"}.get(o, None if not o else o[:1].upper())
