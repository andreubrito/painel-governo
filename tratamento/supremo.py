"""O que o Supremo decidiu sobre cada norma federal, em palavras, por regra fixa.

A base do Senado (coleta/supremo.py) registra cada acórdão com a norma, o artigo e o efeito, sempre com as mesmas expressões ("Declaração de
Interpretação conforme a Constituição"). Aqui o efeito vira uma frase curta, o artigo passa a ser escrito como na lei ("Art. 149, caput, Inciso 2,
Alínea b" → "art. 149, II, b") e as ações julgadas juntas, no mesmo dia e com o mesmo texto, viram um julgamento só. Nada é escrito por IA.
"""
import re
from collections import OrderedDict

# expressão da base → código do efeito, na ordem em que se testa
_EFEITOS = (("omissão", "omissao"), ("sem redução", "alcance"), ("sem pronúncia de nulidade", "sem_nulidade"), ("inconstitucionalidade de parte do texto", "parte"), ("inconstitucional", "derrubou"),
            ("não recep", "nao_recebeu"), ("interpretação", "leitura"), ("suspens", "suspendeu"), ("revigoração", "voltou"), ("restauração", "voltou"), ("novo tratamento", "outro"),
            ("constitucional", "manteve"), ("recep", "manteve"))
EFEITOS = {"derrubou": "Derrubou", "parte": "Derrubou parte", "nao_recebeu": "Deixou de valer", "sem_nulidade": "Declarou inconstitucional, sem anular", "suspendeu": "Suspendeu",
           "alcance": "Limitou o alcance", "leitura": "Fixou como se deve ler", "omissao": "Reconheceu a falta de lei", "manteve": "Manteve", "voltou": "Voltou a valer", "outro": "Deu novo tratamento"}
ORDEM = list(EFEITOS)
# o resultado do julgamento é o do efeito mais forte
RESULTADOS = OrderedDict((("derrubou", "Derrubou a norma ou parte dela"), ("omissao", "Reconheceu a falta de lei"), ("suspendeu", "Suspendeu a norma"), ("leitura", "Fixou como a norma deve ser lida"),
                          ("manteve", "Manteve a norma"), ("outro", "Outros efeitos")))
_DO_EFEITO = {"derrubou": "derrubou", "parte": "derrubou", "nao_recebeu": "derrubou", "suspendeu": "suspendeu", "alcance": "leitura", "leitura": "leitura", "omissao": "omissao", "manteve": "manteve"}
ACOES = {"ADCon": "ADC"}
_NORMA = re.compile(r"^(.+?) n[º°o]\s*([\d.\-]+) de (\d{2})/(\d{2})/(\d{4})$")
_SEM_NUMERO = re.compile(r"^(.+?)\s+de (\d{2})/(\d{2})/(\d{4})$")
_NOMES = {"Constituição da República Federativa do Brasil": "Constituição", "Ato das Disposições Constitucionais Transitórias": "Disposições Constitucionais Transitórias"}
# o apelido que o Senado dá é nome de catálogo: aqui o que se usa, quando ele é comprido demais ou não vem
_USO = {"Lei 13.874/2019": "Lei da Liberdade Econômica", "Emenda Constitucional 103/2019": "Reforma da Previdência de 2019", "Decreto-Lei 5.452/1943": "Consolidação das Leis do Trabalho (CLT)",
        "Decreto-Lei 2.848/1940": "Código Penal", "Decreto-Lei 3.689/1941": "Código de Processo Penal"}


def efeito(texto):
    t = (texto or "").lower()
    return next((c for k, c in _EFEITOS if k in t), "outro")


def conhecido(texto):
    """O efeito é um dos que a base usava quando a regra foi escrita? "Alteração Permanente" é o rótulo geral, e o efeito está em cada artigo."""
    t = (texto or "").lower()
    return "alteração permanente" in t or any(k in t for k, _ in _EFEITOS)


def romano(n):
    s = ""
    for v, r in ((50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= v:
            s, n = s + r, n - v
    return s


def _ordinal(n):
    return f"{int(n):,}".replace(",", ".") + ("º" if int(n) < 10 else "")


def artigo(dispositivo):
    """"Art. 7, § 1, Inciso 10, Alínea a" → "art. 7º, § 1º, X, a". O caput só aparece quando a decisão é sobre ele mesmo."""
    d = re.sub(r"\s+", " ", dispositivo or "").strip(" ,")
    d = re.sub(r"^(Anexo \d+)\s+(?=Art\.)", r"\1, ", d)
    partes, saida = [x.strip() for x in d.split(",") if x.strip()], []
    for i, p in enumerate(partes):
        if p.lower() == "caput" and i < len(partes) - 1:
            continue
        if m := re.fullmatch(r"Art\. (\d+)(-\w+)?", p):
            p = f"art. {_ordinal(m[1])}{m[2] or ''}"
        elif m := re.fullmatch(r"§ (\d+)(-\w+)?", p):
            p = f"§ {_ordinal(m[1])}{m[2] or ''}"
        elif m := re.fullmatch(r"(?:Inciso|Anexo) (\d+)(-\w+)?", p):
            p = ("Anexo " if p.startswith("Anexo") else "") + romano(int(m[1])) + (m[2] or "")
        elif m := re.fullmatch(r"(?:Alínea|Item) (\S+)", p):
            p = m[1]
        elif p == "Parágrafo Único":
            p = "parágrafo único"
        elif p.lower() == "apenas o caput":
            p = "caput"
        saida.append(p)
    return ", ".join(saida)


def _raiz(a):
    """"art. 7º, § 1º, X" → "7º"; o que está em anexo fica com o anexo na frente."""
    m = re.match(r"(?:(Anexo \w+), )?art\. ([\d.]+º?(?:-\w+)?)", a)
    return (m[1] or "", m[2]) if m else None


def _enumera(l):
    return l[0] if len(l) == 1 else ", ".join(l[:-1]) + " e " + l[-1]


def artigos(dispositivos):
    """Até três trechos por extenso; acima disso, só os artigos: "arts. 3º, 4º e 7º, em 12 trechos". Sem artigo no registro, a decisão é sobre a norma toda."""
    l = list(OrderedDict.fromkeys(filter(None, map(artigo, dispositivos))))
    if not l:
        return "toda a norma"
    if len(l) <= 3:
        return "; ".join(l)
    raizes = [_raiz(a) for a in l]
    if None in raizes:
        return "; ".join(l[:3]) + f" e mais {len(l) - 3}"
    por = OrderedDict()
    for anexo, a in dict.fromkeys(raizes):
        por.setdefault(anexo, []).append(a)
    grupos = [(f"{anexo}, " if anexo else "") + (f"art. {x[0]}" if len(x) == 1 else f"arts. {_enumera(x)}" if len(x) <= 6 else f"arts. {', '.join(x[:6])} e mais {len(x) - 6}") for anexo, x in por.items()]
    return "; ".join(grupos) + (f", em {len(l)} trechos" if len(l) > len(set(raizes)) else "")


def norma(nome):
    """(como se cita, data): "Lei nº 14.600 de 19/06/2023" → ("Lei 14.600/2023", "2023-06-19")."""
    nome = re.sub(r"\s+", " ", nome or "").strip()
    if m := _NORMA.match(nome):
        return f"{m[1]} {m[2]}/{m[5]}", f"{m[5]}-{m[4]}-{m[3]}"
    if m := _SEM_NUMERO.match(nome):
        return f"{m[1]} de {m[2]}/{m[3]}/{m[4]}", f"{m[4]}-{m[3]}-{m[2]}"
    return _NOMES.get(nome, nome), None


def nome_de_uso(curta, uso, ementa):
    """Como a norma é conhecida ou, sem isso, do que ela trata: o nome que o Senado registra ("Código de Processo Civil (2015) (CPC)") ou a ementa."""
    u = _USO.get(curta) or re.sub(r"\s*\((?:\d{4}|[A-Z][\w-]{1,8})\)", "", uso or "").strip(" ;,")
    return (u, True) if u and not re.search(r"\d{4}-\d\d-\d\d", u) else (ementa or "", False)


def acao(tipo, numero):
    n = str(numero)
    return f"{ACOES.get(tipo, tipo)} {int(n):,}".replace(",", ".") if n.isdigit() else f"{tipo} {n}"


def _normas(d):
    """{norma: {efeito: [trechos]}} de um acórdão. A Constituição só fica quando é a única: ela aparece como parâmetro da decisão, e não como alvo."""
    out, notas = OrderedDict(), OrderedDict()
    alvo = [n for n in d["normas"] if norma(n["nome"])[0] not in _NOMES.values()] or d["normas"]
    for n in alvo:
        for trecho, ef in n["itens"] or ([["", n["efeito"]]] if conhecido(n["efeito"]) and "Alteração Permanente" not in n["efeito"] else []):
            out.setdefault((n["nome"], n["id"]), OrderedDict()).setdefault(efeito(ef), []).append(trecho)
        if n["nota"]:
            notas.setdefault((n["nome"], n["id"]), []).append(n["nota"])
    return out, notas


def julgamentos(decisoes, normas=None):
    """Os acórdãos, um item por julgamento, do mais novo ao mais antigo:
    {d: data, dx: a data da base não pode ser essa, pub: Diário Oficial, r: resultado, acoes: [[rótulo, endereço do texto]], normas: [{n, dt, uso, conhecida, ef: [[efeito, trechos]], nota}]}."""
    normas, grupos = normas or {}, OrderedDict()
    for d in decisoes:
        grupos.setdefault((d["data"], (d["texto"] or d["id"])[:200]), []).append(d)
    out = []
    for (data, _), l in grupos.items():
        l = sorted(l, key=lambda d: (d["tipo"], int(d["numero"])))
        junto, notas = OrderedDict(), OrderedDict()
        for d in l:
            ns, nt = _normas(d)
            for k, efs in ns.items():
                for e, trechos in efs.items():
                    junto.setdefault(k, OrderedDict()).setdefault(e, []).extend(trechos)
            for k, x in nt.items():
                notas.setdefault(k, []).extend(x)
        itens = []
        for (nome, id_), efs in junto.items():
            curta, dt_norma = norma(nome)
            uso, conhecida = nome_de_uso(curta, *(normas.get(id_) or [None, None, None])[1:])
            nota = sorted(dict.fromkeys(notas.get((nome, id_), [])), key=len, reverse=True)
            nota = [x for i, x in enumerate(nota) if not any(x in y for y in nota[:i])]
            itens.append({"n": curta, "dt": dt_norma, "uso": uso, "conhecida": conhecida,
                          "ef": [[e, artigos(efs[e])] for e in sorted(efs, key=ORDEM.index)], "nota": " ".join(nota) or None})
        itens.sort(key=lambda n: min(ORDEM.index(e) for e, _ in n["ef"]))
        efs = {_DO_EFEITO.get(e, "outro") for n in itens for e, _ in n["ef"]}
        pub = max((d["publicado"] or "" for d in l), default="") or None
        errada = bool(pub and pub < data)   # a ADI 5.431 está na base como julgada em 29/11/2025 e publicada em 18/03/2025: vale a do Diário Oficial
        out.append({"d": pub if errada else data, "dx": errada, "pub": pub, "r": next((r for r in RESULTADOS if r in efs), "outro"),
                    "acoes": [[acao(d["tipo"], d["numero"]), d["url"]] for d in l], "normas": itens})
    return sorted(out, key=lambda j: j["d"], reverse=True)


_MESES = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()


def fim_do_prazo(julgado, meses=None, dias=None, ate=None, desde=None):
    """O mês em que o prazo termina (AAAA-MM), contado do julgamento, ou o dia que o Supremo marcou. A conta exata começa na publicação da ata,
    que a base só diz às vezes: quando diz (`desde`), o fim sai com o dia."""
    import datetime as dt
    if ate:
        return ate
    inicio = desde or julgado
    if dias:
        fim = (dt.date.fromisoformat(inicio) + dt.timedelta(days=dias)).isoformat()
    elif meses:
        a, m = int(inicio[:4]), int(inicio[5:7]) - 1 + meses
        fim = f"{a + m // 12}-{m % 12 + 1:02d}{inicio[7:]}"
    else:
        return None
    return fim if desde else fim[:7]


_POR_EXTENSO = {"seis": 6, "doze": 12, "dezoito": 18, "vinte e quatro": 24, "trinta e seis": 36, "sessenta": 60, "noventa": 90, "cento e vinte": 120, "cento e oitenta": 180}
_PRAZO = re.compile(rf"prazo de (\d+|{'|'.join(_POR_EXTENSO)})\s*(?:\([^)]*\)\s*)?(meses|dias|anos)", re.I)
_AO_CONGRESSO = re.compile(_PRAZO.pattern + r"[^.]{0,160}(?:legislador|Congresso Nacional|Poder Legislativo)", re.I)


def prazo_no_texto(*textos, ao_congresso=False):
    """O prazo que o acórdão diz, ou a nota que o Senado escreve sobre ele: {"meses": 18}, {"dias": 180} ou {} quando nenhum traz.
    Com `ao_congresso`, só o prazo que a mesma frase dá a quem faz a lei."""
    for t in textos:
        m = (_AO_CONGRESSO if ao_congresso else _PRAZO).search(t or "")
        if m:
            n, u = int(m[1]) if m[1].isdigit() else _POR_EXTENSO[m[1].lower()], m[2].lower()
            return {"meses": 12 * n} if u == "anos" else {u: n}
    return {}


def leis_do_modelo(m):
    """{norma como se cita: projeto de que ela veio}, com as proposições do modelo. A medida provisória é ela mesma a norma: "Medida Provisória 1.202/2023" → MPV-1202-2023."""
    out = {}
    for k, p in m.props.items():
        lei = (p.get("congresso") or {}).get("norma") or (p.get("senado") or {}).get("norma")
        if lei and norma(lei)[1]:
            out.setdefault(norma(lei)[0], k)
        if p.get("tipo") == "MPV":
            out[f"Medida Provisória {int(p['numero']):,}/{p['ano']}".replace(",", ".")] = k
    return out
