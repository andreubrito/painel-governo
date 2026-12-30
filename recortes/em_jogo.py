"""O que estava em jogo numa votação nominal: o que o voto Sim fazia e o que o voto Não fazia.

O sentido do voto sai sempre de regra fixa sobre a descrição oficial, nunca de IA: trocar o sim pelo não é o erro que esta
página não pode ter. No destaque para votação em separado, o sim mantém o trecho no texto e o não retira; na emenda, o sim
aprova a mudança e o não rejeita (Regimento Interno da Câmara, art. 161, I e II, que a própria votação cita). testes/conferir_em_jogo.py compara a regra com o resultado
oficial de todas elas. Nos destaques e nas emendas, o que o trecho faz vem de
textos/votacoes/<votação>.json, escrito a partir do texto oficial (ferramentas/explica) e conferido.

O objeto do requerimento, que a votação não traz ("Rejeitado o Requerimento."), a coleta tira do andamento do projeto
(objetos_votacao.json, em coleta/camara.py).
"""
import json
import os
import re

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = os.path.join(RAIZ, "textos", "votacoes")
_FEM = ("MPV", "PEC", "SCD", "MSC", "REP", "SAP", "CMC")
NOME = {"MPV": "a medida provisória", "PEC": "a proposta de emenda à Constituição", "PDL": "o projeto de decreto legislativo", "PDC": "o projeto de decreto legislativo",
        "PRC": "o projeto de resolução", "PRS": "o projeto de resolução", "REP": "a representação"}


def textos(pasta=PASTA):
    """{votação: {titulo, trecho, contexto, ...}}, só o que passou no teste automático e na segunda leitura."""
    saida = {}
    for nome in sorted(os.listdir(pasta)) if os.path.isdir(pasta) else []:
        if nome.endswith(".json") and nome.startswith(("camara-", "senado-")):
            with open(os.path.join(pasta, nome), encoding="utf-8") as f:
                t = json.load(f)
            c = t.get("conferencia") or {}
            if t.get("trecho") and c.get("teste_automatico") == "aprovado" and c.get("segunda_leitura") == "aprovado" and c.get("leitura_humana") != "reprovado":
                saida[t["id"]] = t
    return saida


def especie(frase):
    """"dvs" (o sim mantém o trecho no texto), "emenda" (o sim inclui a mudança) ou None, quando nenhuma das duas regras serve
    (bloco de emendas, preferência, destaque de parte do texto original)."""
    f = frase or ""
    if re.match(r"\W*Vota[çc][ãa]o (?:nominal )?das? emendas\b", f, re.I) or re.search(r"prefer[êe]ncia", f, re.I):
        return None
    if re.search(r"vota[çc][ãa]o em separado|^\W*(?:mantid|suprimid)o o texto", f, re.I):   # sem a frase de abertura, o resultado diz o mesmo
        return "dvs"
    if re.search(r"\b(?:sub)?emenda\b(?! [àa] Constitui)", f, re.I) and not re.search(r"^\W*Vota[çc][ãa]o nominal (?:d[oa]s? )?(?:§|art\.|express|dispositiv|cap[íi]tulo)", f, re.I):
        return "emenda"
    return "dvs" if re.search(r"destacad[oa]s?\b", f, re.I) else None


def _proj(prop):
    return NOME.get((prop or "").split("-")[0], "o projeto")


def _artigo(prop):
    return "a" if _proj(prop).startswith("a ") else "o"


_REQ = (
    (re.compile(r"retirada de pauta", re.I), "Tirar {p} da pauta do dia", "tirava {p} da pauta daquele dia", "deixava {p} na pauta"),
    (re.compile(r"adiamento da vota[çc][ãa]o do .* para (\d{2}/\d{2}/\d{4})", re.I), "Adiar a votação para {0}", "adiava a votação para {0}", "seguia com a votação"),
    (re.compile(r"adiamento da (vota[çc][ãa]o|discuss[ãa]o)(?: por (\w+) (sess(?:ão|ões)))?", re.I), "Adiar a {0}{1}", "adiava a {0}{1}", "seguia com a {0} naquele dia"),
    (re.compile(r"encerramento da discuss[ãa]o( e do encaminhamento da vota[çc][ãa]o)?", re.I), "Encerrar o debate", "encerrava o debate e abria caminho para a votação", "mantinha o debate aberto"),
    (re.compile(r"solicita.{0,40}vota[çc][ãa]o nominal", re.I), "Votar com registro do voto de cada um", "obrigava a registrar o voto de cada parlamentar", "mantinha a votação sem registro do voto de cada um"),
    (re.compile(r"calend[áa]rio especial", re.I), "Calendário especial para a votação", "dispensava os prazos entre as etapas da votação", "mantinha os prazos normais"),
    (re.compile(r"seja apreciada na seguinte ordem|invers[ãa]o d[ae] pauta", re.I), "Mudar a ordem da pauta", "mudava a ordem da pauta", "mantinha a ordem da pauta"),
    (re.compile(r"prefer[êe]ncia para (?:que )?(?:a vota[çc][ãa]o d)?a (Emenda n[º°] ?\d+)", re.I), "Votar primeiro a {0}", "punha em votação primeiro a {0}", "mantinha a ordem de votação"),
    (re.compile(r"passem a constituir proposi[çc][õo]es? em separado", re.I), "Separar emendas em propostas próprias", "separava as emendas em propostas próprias", "mantinha as emendas junto da proposta"),
)


def _requerimento(objeto, prop):
    for exp, titulo, sim, nao in _REQ:
        m = exp.search(objeto or "")
        if m:
            g = list(m.groups()) or [""]
            if exp.pattern.startswith("adiamento da ("):
                g = [m[1].lower(), f" por {m[2].lower()} {m[3].lower()}" if m[2] else ""]
            v = [x.format(*g, p=_proj(prop)) for x in (titulo, sim, nao)]
            return {"titulo": v[0], "sim": v[1], "nao": v[2]}
    return {"titulo": None, "sim": "aprovava o requerimento", "nao": "rejeitava o requerimento"}


# As siglas dos documentos, por extenso: nomes oficiais em /referencias/proposicoes/siglaTipo da Câmara, conferidos em 30/12/2026
_DOCS = {"EMP": "emenda de Plenário", "EMA": "emenda aglutinativa", "EMC": "emenda na comissão", "EMR": "emenda do relator", "ERD": "emenda de redação",
         "SBT": "substitutivo", "SSP": "subemenda substitutiva de Plenário", "PPP": "parecer de Plenário", "PPR": "parecer reformulado", "PEP": "parecer às emendas de Plenário",
         "PRLP": "parecer preliminar de Plenário", "PRLE": "parecer preliminar às emendas de Plenário", "PAR": "parecer de comissão", "PLV": "projeto de lei de conversão"}


def nome_do_documento(d):
    """"EMP 4" vira "emenda de Plenário nº 4"; "P.S 189/2024 - PLEN", "parecer de Plenário nº 189/2024"."""
    m = re.fullmatch(r"([A-Z]{3,4}) (\d+)", d)
    if m and m[1] == "EMS":       # o número é o do projeto
        return "texto vindo do Senado"
    if m and m[1] in _DOCS:
        return f"{_DOCS[m[1]]} nº {m[2]}"
    m = re.match(r"EMENDA (\d+)( PLEN)?\b", d)
    if m:
        return f"emenda {'de Plenário ' if m[2] else ''}nº {m[1]}"
    m = re.match(r"P\.S (\d+/\d{4}) - (\w+)", d)
    if m:
        return f"parecer {'de Plenário' if m[2] == 'PLEN' else 'da ' + m[2]} nº {m[1]}"
    return "relatório da comissão" if d.startswith("Relatório Legislativo") else d


def em_jogo(tipo, casa, prop, desc, frase=None, objeto=None, ia=None):
    """{sim, nao, titulo, texto, fonte}: sim e nao completam "Votar sim ..." e "Votar não ..."; titulo é a forma curta, para as listas, e
    só existe onde a descrição oficial não diz do que se trata; texto explica o que o trecho faz; fonte, [versão, data, link], é o texto
    oficial que o redator leu. None quando nenhuma regra serve.

    tipo: o de DELIBERACOES (recortes/leitura.py); desc: o resultado oficial; frase: como a Mesa pôs a votação."""
    desc, frase = desc or "", frase or desc or ""
    p, o = _proj(prop), _artigo(prop)
    outra = "Senado" if casa == "camara" else "Câmara"
    r = {"titulo": None, "texto": None}
    if tipo in ("destaque", "emenda", "outro"):
        e = especie(frase)
        if e == "dvs":
            r |= {"sim": "mantinha o trecho no texto", "nao": "retirava o trecho"}
        elif e == "emenda":
            r |= {"sim": "aprovava a emenda", "nao": "rejeitava a emenda"}
        elif re.search(r"emendas?", frase, re.I) and re.search(r"parecer pela rejei[çc][ãa]o", frase, re.I):
            r |= {"titulo": "Emendas que o relator recusou", "sim": "aprovava as emendas que o relator tinha recusado", "nao": "deixava o texto do relator como estava"}
        elif re.search(r"\bEmendas\b", frase):
            r |= {"sim": "aprovava as emendas", "nao": "rejeitava as emendas"}
        else:
            return None
        if ia and e:
            verbo = {"dvs": ("mantinha", "retirava"), "emenda": ("aprovava", "rejeitava")}[e]
            coisa = {"dvs": "o trecho que", "emenda": "a emenda que"}[e]
            r |= {"titulo": ia["titulo"], "texto": ia.get("contexto"), "sim": f"{verbo[0]} {coisa} {ia['trecho'].rstrip('.')}",
                  "nao": f"{verbo[1]} {'esse trecho' if e == 'dvs' else 'essa emenda'}", "fonte": [nome_do_documento(ia["fonte"][0])] + ia["fonte"][1:] if ia.get("fonte") else None}
    elif tipo in ("texto", "texto_base"):
        versao = bool(re.search(r"Substitutiv", desc, re.I))
        r |= {"sim": f"aprovava {'a versão do relator para ' + p if versao else p}", "nao": f"rejeitava {'essa versão' if versao else p}"}
        if tipo == "texto_base":
            r["texto"] = "Os trechos destacados ficaram para votações à parte."
    elif tipo in ("turno1", "turno2"):
        r |= {"sim": f"aprovava a mudança na Constituição em {'primeiro' if tipo == 'turno1' else 'segundo'} turno", "nao": "rejeitava a proposta",
              "texto": "A emenda à Constituição precisa passar em dois turnos em cada Casa, com o voto de três quintos dos membros."}
    elif tipo == "emendas_senado":
        if re.search(r"Substitutivo", desc) and not re.search(r"(?:dispositivo|artigo|art\.|§|inciso|express)", desc, re.I):
            r |= {"sim": f"trocava o texto {'da Câmara' if casa == 'camara' else 'do Senado'} pela versão {'do Senado' if casa == 'camara' else 'da Câmara'}",
                  "nao": f"mantinha o texto que {'a Câmara' if casa == 'camara' else 'o Senado'} tinha aprovado"}
        else:
            r |= {"sim": f"aceitava a mudança feita {'pelo Senado' if casa == 'camara' else 'pela Câmara'}",
                  "nao": f"mantinha o texto que {'a Câmara' if casa == 'camara' else 'o Senado'} tinha aprovado"}
        r["texto"] = f"{'O Senado mudou o projeto' if casa == 'camara' else 'A Câmara mudou o projeto'}, e {'a Câmara' if casa == 'camara' else 'o Senado'} dava a palavra final sobre as mudanças."
    elif tipo == "redacao":
        r |= {"sim": "aprovava a redação final, que passa a limpo o texto já votado", "nao": "rejeitava essa redação"}
    elif tipo == "urgencia":
        r |= {"sim": "dava urgência ao projeto, que podia ir a voto no Plenário sem esperar as comissões", "nao": "mantinha a tramitação normal, pelas comissões"}
    elif tipo == "intersticio":
        r |= {"sim": "permitia votar o segundo turno sem esperar o prazo entre os turnos", "nao": "mantinha o prazo"}
    elif tipo == "preferencia":
        alvo = re.search(r"prefer[êe]ncia (?:para |ao |à |a |do |da )(?:o |a )?(texto original|emenda (?:aglutinativa )?(?:de plen[áa]rio )?n[º°.]* ?\d+|projeto original)", frase, re.I)
        nome = re.sub(r"\s+", " ", alvo[1]) if alvo else None
        art = "o" if nome and re.match(r"texto|projeto", nome, re.I) else "a"
        r |= {"titulo": f"Votar primeiro {art} {nome}" if nome else None, "sim": f"punha em votação primeiro {art} {nome}, e não a versão do relator" if nome else "mudava a ordem da votação", "nao": "mantinha a ordem da votação"}
    elif tipo == "recurso":
        m = re.search(r"contra (?:o |a )?(parecer terminativo|aprecia[çc][ãa]o terminativa)", desc, re.I)
        r |= {"sim": "aceitava o recurso e levava a questão ao Plenário" if not m else "aceitava o recurso contra a decisão da comissão", "nao": "rejeitava o recurso e mantinha a decisão anterior"}
    elif tipo == "pressupostos":
        if re.search(r"n[ãa]o atendimento", desc, re.I):
            r |= {"sim": "deixava de fora as emendas que não cumprem as exigências da Constituição ou do orçamento", "nao": "permitia votar essas emendas"}
        else:
            r |= {"sim": "reconhecia que a medida provisória era urgente e relevante, condição para votar o texto", "nao": "rejeitava a medida provisória sem votar o texto"}
    elif tipo == "parecer":
        m = re.search(r",? pela? (.{8,160}?)(?: contida n| em curso|(?<!Dep)\.|$)", frase)
        r |= {"sim": f"aprovava o parecer da comissão{', pela ' + m[1].strip() if m else ''}", "nao": "rejeitava o parecer"}
    elif tipo == "indicacao":
        r |= {"sim": "aprovava o nome", "nao": "rejeitava o nome"}
    elif tipo == "requerimento":
        r |= _requerimento(objeto or desc, prop)
    else:
        return None
    return {k: v for k, v in r.items() if v}
