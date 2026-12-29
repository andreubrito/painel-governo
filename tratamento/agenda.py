"""O que os ministros fazem, visto do Congresso: que deputados e senadores cada um recebe e para onde viaja.

As reuniões vêm do e-Agendas, em que cada gabinete escreve o nome dos participantes do seu jeito ("Dep. Zé Neto (PT/BA)", "Senador Otto"): aqui o
nome vira a ficha do parlamentar. O erro caro é ligar a reunião à pessoa errada; por isso o nome que serve a mais de um parlamentar fica sem ligação,
e a página conta quantos ficaram assim.

As viagens vêm do Portal da Transparência. A lei de diretrizes orçamentárias autoriza pagar a ida do ministro para casa, e essa não é agenda: ela se
reconhece pelo motivo escrito na viagem.
"""
import datetime as dt
import functools
import html
import os
import re
from collections import Counter, defaultdict

from .manchetes import nome_igual
from .nomes import mesma_pessoa, simples
from .pastas import _ler, _plano, nome_de_gente

_TIT = (r"(?:(?:ex[mc]\w*\.?|sr\.?|sra\.?|senhora?|o|a) +)*(?:deputad[oa]s?(?: +federa(?:l|is))?|dep\.?(?: +(?:federal|fed\.?))?|senador(?:a|es|as)?(?: +da +republica)?|sen\.)")
_NO_NOME = re.compile(rf"^{_TIT}[ ,:-]+(?:sr\.?|sra\.?)?\s*", re.I)
_NO_TEXTO = re.compile(rf"(?<![a-z]){_TIT}[ ,:-]+(?:sr\.?|sra\.?)?\s*", re.I)
_NAO_E = re.compile(r"estadua|distrita|\bex\b|suplente|assess|chefe|secretari|represent|gabinete|esposa|eleit|coordenad|vereador|candidat|consultor|diretor|assist|jornalist|"
                    r"motorist|parlamento|filh[oa] d")
_LIGACAO = {"DE", "DA", "DO", "DOS", "DAS", "E"}
_TITULOS = {"DR", "DRA", "PROF", "PROFA", "DELEGADO", "DELEGADA", "PR", "PRA", "CEL", "CAP", "SGT", "GAL", "MISS", "PE", "PADRE", "BISPO", "MAJOR", "FREI", "ENFERMEIRA", "ENFERMEIRO",
            "CABO", "JUIZ", "JUIZA", "SOLDADO", "DOM"}


def _palavras(s):
    ps = [t for t in nome_igual(s).split() if t not in _LIGACAO]
    while len(ps) > 1 and ps[0] in _TITULOS:
        ps = ps[1:]
    return ps


class Congressistas:
    """A ficha de quem o gabinete do ministro chamou de deputado ou senador. parl = {chave: {nome, nome_civil, uf, casa}}."""

    def __init__(self, parl):
        self.parl, self._por_nome, self._inicio = parl, defaultdict(list), defaultdict(list)
        self._nomes = [(i, _palavras(p["nome"]), [t for t in nome_igual(p.get("nome_civil") or "").split() if t not in _LIGACAO], p) for i, p in parl.items()]
        self._primeiro = Counter(n[0] for _, n, _, _ in self._nomes if n)
        self._ufs = {p["uf"] for p in parl.values() if p["uf"]}
        for i, p in parl.items():
            for n in dict.fromkeys(nome_igual(x) for x in (p["nome"], p.get("nome_civil")) if x):
                self._por_nome[n].append(i)
            n = nome_igual(p["nome"])
            self._inicio[n.split()[0]].append((n, i))
        self._perto = functools.lru_cache(None)(self._parecidos)

    def _parecidos(self, nome, ufs, casa):
        """Quem pode ser, quando o nome não é igual ao de ninguém: nome incompleto, com sobrenome a mais ou escrito de outro modo."""
        a = _palavras(nome)
        s, out = set(a), []
        for i, n, c, p in self._nomes if a else ():
            if not n or (ufs and p["uf"] and p["uf"] not in ufs) or (casa and p["casa"] != casa):
                continue
            if len(s) >= 2 and s <= set(n) | set(c) and a[0] in (n[:1] + c[:1]):
                out.append(i)
            elif len(n) >= 2 and set(n) <= s:
                out.append(i)
            elif len(s) >= 2 and a[0][0] in (n[0][0], (c or n)[0][0]) and (c and mesma_pessoa(nome, p["nome_civil"]) or len(n) > 1 and mesma_pessoa(nome, p["nome"])):
                out.append(i)
            elif n[0] == a[0] and (len(n) == 1 or len(a) == 1) and (ufs or self._primeiro[n[0]] == 1):
                out.append(i)
        return out

    def quem(self, nome, cargo="", orgao=""):
        """A chave da ficha, ou None se ninguém ou mais de um serve."""
        n, c = _plano(nome), _plano(cargo)
        m = _NO_NOME.match(n)
        tratamento = m.group(0) if m and not _NAO_E.search(n) else ""
        if tratamento:
            nome = nome[m.end():] if len(n) == len(nome) else n[m.end():]
        limpo = re.sub(r"\(.*?\)|\s[-–].*$|[-–/]\s?[A-Z]{2}.*$|[,;].*$", "", nome).strip()
        ufs = tuple(sorted(set(simples(f"{nome} {cargo} {orgao}").split()) & self._ufs))
        casa = "camara" if "dep" in tratamento else "senado" if re.search(r"\bsen(?:ador|\b)", tratamento) or "senador" in c else "camara" if re.search(r"deputad|\bdep\b", c) else None
        iguais = self._por_nome.get(nome_igual(limpo)) or []
        if len(iguais) > 1:
            iguais = [i for i in iguais if self.parl[i]["uf"] in ufs] or iguais
        if len(iguais) == 1:
            return iguais[0]
        achados = self._perto(limpo, ufs, casa) or self._perto(limpo, ufs, None)
        return achados[0] if len(achados) == 1 else None

    def no_texto(self, texto):
        """Os citados com o tratamento no assunto da reunião ("Reunião com o Dep. Odair Cunha"). Nome de uma palavra só vale com a UF ao lado."""
        t, out = _plano(texto), []
        for m in _NO_TEXTO.finditer(t):
            if _NAO_E.search(t[max(0, m.start() - 25):m.start()]) or re.match(r"estadua|distrita", t[m.end():]):
                continue
            resto = nome_igual(t[m.end():m.end() + 60])
            serve = [(n, i) for n, i in self._inicio.get((resto.split() or ["?"])[0], []) if (resto + " ").startswith(n + " ") and (" " in n or (self.parl[i]["uf"] or "?") in resto.split()[:4])]
            maior = max((len(n) for n, _ in serve), default=0)       # "Luiz Carlos Hauly" não é também "Luiz Carlos"
            out += [i for n, i in serve if len(n) == maior]
        return list(dict.fromkeys(out))


# ---------------------------------------------------------------------------------------------------- de que ministério
class Gabinetes:
    """De que pasta é cada registro. O e-Agendas guarda o nome que o órgão tinha na época; o que mudou de nome se acha pelo cargo, pela outra pasta
    que a mesma pessoa ocupou ou pela palavra no nome do órgão."""

    def __init__(self, pastas, registros):
        self.pastas = pastas
        ids = {p["eagendas"]: p["slug"] for p in pastas.lista if p["eagendas"]}
        reg = _ler(os.path.join(pastas.base, "titulares", "titulares.json"), {"titulares": []})
        self._nomes = {_plano(t["orgao_nome"]): ids[t["orgao"]] for t in reg["titulares"] if t["orgao"] in ids} | {_plano(p["nome"]): p["slug"] for p in pastas.lista}
        self._de = {}
        pessoa = defaultdict(Counter)
        for orgao, nome, cargo, _, _, _, n in registros:
            if s := self._nomes.get(_plano(orgao)):
                self._de[(orgao, cargo)] = s
                pessoa[simples(nome)][s] += n + 1
        for orgao, nome, cargo, *_ in registros:
            if (orgao, cargo) not in self._de:
                outra = pessoa.get(simples(nome))
                self._de[(orgao, cargo)] = pastas.citada(cargo) or (outra.most_common(1)[0][0] if outra else None) or pastas.citada(orgao)
        # quem esteve à frente do quê, e de quando a quando: as viagens da Presidência não dizem de que pasta é o ministro
        self.periodos = defaultdict(list)
        for orgao, nome, cargo, titular, de, ate, _ in registros:
            if s := self._de[(orgao, cargo)]:
                self.periodos[simples(nome)].append((s, de, ate))

    def do_registro(self, orgao, cargo):
        return self._de.get((orgao, cargo))

    def do_orgao(self, orgao, nome, dia):
        """A pasta de uma viagem: a do órgão que pagou ou, na Presidência, a que a pessoa ocupava no dia."""
        if s := self._nomes.get(_plano(orgao)):
            return s
        longe = lambda p: 0 if p[1] <= dia <= p[2] else 1
        k = simples(nome)
        if k not in self.periodos:      # "RUI COSTA" na agenda, "RUI COSTA DOS SANTOS" na viagem
            k = next((x for x in self.periodos if x[0] == k[:1] and mesma_pessoa(x, k)), None)
        ps = sorted(self.periodos.get(k) or [], key=lambda p: (longe(p), min(_dias(dia, p[1]), _dias(dia, p[2]))))
        return ps[0][0] if ps else self.pastas.citada(orgao)


def _dias(a, b):
    return abs((dt.date.fromisoformat(a) - dt.date.fromisoformat(b)).days)


# ---------------------------------------------------------------------------------------------------- assunto e motivo
_FORA_DO_TEXTO = re.compile(r"\S+@\S+|https?://\S+|www\.\S+|\(?\b\d{2}\)?[ -]?9?\d{4}[- ]\d{4}\b|\b[\d*]{3}\.[\d*]{3}\.[\d*]{3}-[\d*]{2}\b|\bpauta:?\s*$|\bcentro de custos?\b:?\s*\w+(?:\s*[-–](?=\s))?", re.I)
# o número do processo, com o que costuma vir em volta: "(Referência: Processo SEI nº 10128.021565/2025-12)", "50020.005718/2024-16: Participação..."
_PROCESSO = re.compile(r"[\s,;(–-]*(?:\b(?:refer[êe]ncia|conforme(?: o)?)\b:?\s*)?(?:\bprocesso\b\s*(?:sei\b)?\s*(?:n\S{0,2}(?=[\s\d]))?\s*:?\s*)?\d{5}\.\d{6}/\d{4}-\d\d\)?\s*:?", re.I)
# como o texto da viagem costuma abrir, antes de dizer o que o ministro foi fazer
_ABERTURA = re.compile(r"^\W*(?:processo\b(?: sei)?(?: n\S*)? ?\d[\d./-]{9,}\W*|conforme (?:justificativa na |a )?requisicao\b[^:]{0,30}:\s*|"
                       r"conforme (?:informado mediante )?e-?mail\b.{0,160}?da presid\w* da republica\s*,?\s*)")


def sem_abertura(motivo):
    """O motivo sem o número do processo, da requisição ou do e-mail que abre a frase."""
    m = _ABERTURA.match(_plano(motivo)) if motivo and len(_plano(motivo)) == len(motivo) else None
    resto = motivo[m.end():] if m else motivo
    return resto[:1].upper() + resto[1:] if m and len(resto) > 20 else motivo


def limpo(texto, tamanho):
    """O texto do gabinete sem e-mail, link, telefone, CPF, centro de custo, número de processo e marcação (&amp;), numa linha e cortado na palavra."""
    t = re.sub(r"\s+", " ", _PROCESSO.sub(" ", _FORA_DO_TEXTO.sub(" ", html.unescape(texto or "")))).strip(" .;,-–:")
    return t if len(t) <= tamanho else t[:tamanho].rsplit(" ", 1)[0].rstrip(" ,;:.-–") + "…"


# ---------------------------------------------------------------------------------------------------- reuniões
def _arquivos(base, fonte, molde):
    d = os.path.join(base, fonte)
    return [os.path.join(d, f) for f in sorted(os.listdir(d) if os.path.isdir(d) else []) if re.fullmatch(molde, f)]


def gabinetes(base, pastas):
    return Gabinetes(pastas, [x for f in _arquivos(base, "agendas", r"\d{4}-\d\d\.json") for x in _ler(f)["ministros"]])


def legislatura(dia):
    """O ano em que começou a legislatura do dia, sempre em 1º de fevereiro: 2019, 2023, 2027."""
    ano = int(dia[:4]) - (dia[5:] < "02-01")
    return ano - (ano - 2019) % 4


def reunioes(base, pastas, gab, parl, mandatos):
    """(lista, conta). Cada reunião: {dia, hora, p: pasta, orgao, ministro, pid do ministro, s: assunto, virtual, quem: [chaves]}, da mais nova à mais
    antiga. O nome se procura entre os que serviram na legislatura do dia, e só conta quem estava no exercício do mandato (mandatos = {chave: [(de, até)]}).
    Quem era ministro no dia também não conta como parlamentar: vale o período em que a pessoa aparece como ministro na própria agenda."""
    meses = _arquivos(base, "agendas", r"\d{4}-\d\d\.json")
    brutos, todos, por_pasta = [], Counter(), Counter()
    for arq in meses:
        d, ano = _ler(arq), os.path.basename(arq)[:4]
        brutos += d["compromissos"]
        for orgao, _, cargo, *_, n in d["ministros"]:
            todos[ano] += n
            por_pasta[(gab.do_registro(orgao, cargo), ano)] += n
    if not brutos:
        return [], None
    ministro = defaultdict(list)
    for nome, ps in gab.periodos.items():
        if pid := pastas._civis.get(nome):
            ministro[pid] += [(de, ate) for _, de, ate in ps]
    fora = lambda i, dia: any(de <= dia <= ate for de, ate in ministro.get(i, ())) or (i in mandatos and not any(de <= dia <= ate for de, ate in mandatos[i]))
    serviu = lambda i, ano: i not in mandatos or any(de < f"{ano + 4}-02-01" and ate >= f"{ano}-02-01" for de, ate in mandatos[i])
    da_epoca = functools.lru_cache(None)(lambda ano: Congressistas({i: p for i, p in parl.items() if serviu(i, ano)}))
    lista, lidos, sem = [], 0, 0
    for x in brutos:
        quem, cong = [], da_epoca(legislatura(x["dia"]))
        for nome, cargo, orgao in x["gente"]:
            i = cong.quem(nome, cargo, orgao)
            lidos, sem = lidos + 1, sem + (i is None)
            quem.append(i)
        quem = [i for i in dict.fromkeys(quem + cong.no_texto(x["assunto"])) if i and not fora(i, x["dia"])]
        if not quem:
            continue
        nome, pid = pastas._nome_em_uso(x["ministro"])
        lista.append({"id": x["id"], "dia": x["dia"], "hora": x["hora"], "p": gab.do_registro(x["orgao"], x["cargo"]), "orgao": x["orgao"], "ministro": nome, "pid": pid, "s": limpo(x["assunto"], 160) or None,
                      "virtual": x["virtual"], "quem": quem})
    lista.sort(key=lambda x: (x["dia"], x["hora"] or "", x["id"]), reverse=True)
    return lista, {"todos": dict(todos), "por_pasta": dict(por_pasta), "nomes": lidos, "sem_ficha": sem, "de": min(x["dia"] for x in brutos), "ate": max(x["dia"] for x in brutos)}


# ---------------------------------------------------------------------------------------------------- viagens
# o que marca a ida para casa: a lei de diretrizes orçamentárias (art. 18, § 6º) e os pareceres da AGU que a autorizam, ou a palavra
_CASA = re.compile(r"(?:local|localidade|cidade|estado|municipio|lugar) d[eao] (?:sua |seu )?(?:residencia|origem|domicilio)|residencia (?:de origem|fixa|habitual|permanente|do ministro|em )|"
                   r"(?:retorno|volta|ida|deslocamento|viagem|regresso|retornar|retornara) (?:da|do|a|ao|para|para a) (?:sua |seu )?(?:residencia|domicilio|estado de origem|base)\b|\bdomicilio\b|"
                   r"diretrizes orcamentarias|\bldo\b|art(?:igo|\.)? ?18\b|§ ?6|parecer (?:n\S* ?)?\s?0*(?:7|18)/2024|lei (?:n\S* )?(?:14\.?791|15\.?080|15\.?321)")
# o que a lei diz não é o que o ministro foi fazer
_LEI = re.compile(r"[\"'“‘]?somente serao concedid.*|,? que (?:aborda|trata|dispoe|preve|autoriza|permite|estabelece)\b.*|(?:e|em) reuniao (?:na|com a|da) casa civil.*?(?:decidido|definido|acordado)|"
                  # "mesmo sem cumprir compromissos", "independentemente de haver agenda", "não cumprirá evento", a agenda cancelada e o setor que mandou o e-mail
                  r"\b(?:mesmo sem|independente(?:mente)? d[aeo]|nao (?:cumprira|havera|tera|participara))\b[^.;]*|\bagendas?\b[^.;,]* cancelad[ao]s?|\bcoordenacao(?:[- ]geral)? d[ae] agenda\b")
_AGENDA = re.compile(r"particip|agenda|cerimonia|solenidade|reuni|visita|inaugur|\bevento|comitiva|acompanh|audiencia|palestra|entrega|lancamento|seminario|congresso n|forum|encontro|assinatura|abertura|"
                     r"\bposse|entrevista|conferencia|compromisso|\brepresenta|\bmissao|vistoria|\bato |feira|anuncio|caravana|assembleia|\baula|debate|painel|workshop|cumpri|atividades? (?:oficia|relacionad)")


# nomes que o registro escreve de outro modo
_LUGARES = {"Coréia do Sul": "Coreia do Sul", "Coréia do Norte": "Coreia do Norte", "Estados Unidos da América": "Estados Unidos", "Guiana (Guiana Inglesa)": "Guiana", "República Eslovaca": "Eslováquia",
            "República Togolesa": "Togo", "Emirados Árabes": "Emirados Árabes Unidos", "Manilla": "Manila"}


def destinos(texto):
    """[[cidade, UF ou país]], sem repetir e sem Brasília, que é de onde o ministro sai. "PEQUIM/CHINA" → ["Pequim", "China"]."""
    out = []
    for d in (texto or "").split(","):
        cidade, _, lugar = d.strip().rpartition("/")
        if not cidade or (lugar.upper() == "DF" and _plano(cidade) == "brasilia"):
            continue
        claro = lambda s: nome_de_gente(s) if s.isupper() and len(s) > 2 else s
        x = [_LUGARES.get(s, s) for s in (claro(cidade.strip()), claro(lugar.strip()))]
        if x not in out:
            out.append(x)
    return out


def e_agenda(motivo):
    """False se a viagem é só a ida para casa. A que junta as duas coisas é agenda."""
    m = _plano(motivo)
    return not _CASA.search(m) or bool(_AGENDA.search(_LEI.sub(" ", m)))


def viagens(base, pastas, gab):
    """(lista, conta). Cada viagem a serviço que se realizou: {id, pcdp, de, ate, p: pasta, ministro, pid, onde: [[cidade, UF ou país]], s: motivo, custo, passagens},
    da mais nova à mais antiga, sem a ida para casa e sem a volta a Brasília."""
    lista, conta = [], defaultdict(Counter)
    for x in (x for arq in _arquivos(base, "viagens", r"\d{4}\.json") for x in _ler(arq)):
        if x["situacao"] != "Realizada" or not x["inicio"]:
            continue
        ano, onde = x["inicio"][:4], destinos(x["destinos"])
        conta[ano]["todas"] += 1
        if not onde or not e_agenda(x["motivo"]):
            conta[ano]["casa"] += 1
            continue
        nome, pid = pastas._nome_em_uso(x["nome"])
        custo = sum(x[k] or 0 for k in ("diarias", "passagens", "outros")) - (x["devolucao"] or 0)
        lista.append({"id": x["id"], "pcdp": x["pcdp"], "de": x["inicio"], "ate": x["fim"], "p": gab.do_orgao(x["orgao"], x["nome"], x["inicio"]), "orgao": x["orgao"], "ministro": nome, "pid": pid,
                      "onde": onde, "s": limpo(sem_abertura(x["motivo"]), 200) or None, "custo": round(custo, 2), "passagens": round(x["passagens"] or 0, 2)})
    lista.sort(key=lambda x: (x["de"], x["ate"] or "", x["id"]), reverse=True)
    return lista, {a: dict(c) for a, c in sorted(conta.items())}
