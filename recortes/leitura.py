"""Regras fixas de leitura dos dados do Congresso, usadas pela tela Hoje e pela Pauta. Sem IA.

Cada regra pega o texto que a fonte manda e devolve uma leitura direta: o estado de um evento, o peso de um
andamento e se um prazo de sanção já teve desfecho. São tabelas e expressões escritas à mão sobre os textos
reais das fontes (amostra de 01/12/2026: 9.327 tramitações de 519 proposições do Executivo, 309 eventos).
O que a regra não reconhece passa como a fonte mandou, sem destaque. As mesmas regras estão descritas em /sobre.
"""
import datetime as dt
import re

# ------------------------------------------------------------------ eventos (agenda da Câmara, do Senado e do Congresso)
ESTADOS = ("marcada", "andamento", "encerrada", "adiada", "cancelada")
# A ordem importa: "Sessão não realizada" tem de cair em cancelada antes de casar com "realizada".
_ESTADO = (
    ("cancelada", re.compile(r"cancel|desconvoc|n[aã]o realizad|sem efeito", re.I)),
    ("adiada", re.compile(r"adiad|transferid", re.I)),
    ("encerrada", re.compile(r"encerrad|realizad|finalizad", re.I)),
    ("andamento", re.compile(r"andamento|suspens", re.I)),
)


def estado_evento(situacao):
    """Estado de um evento a partir da situação que a Casa informa ("Convocada", "Cancelada", "Encerrada (Final)"...)."""
    for nome, exp in _ESTADO:
        if exp.search(situacao or ""):
            return nome
    return "marcada"


def fora_da_agenda(estado):
    """Evento que não acontece mais na data marcada."""
    return estado in ("cancelada", "adiada")


# ------------------------------------------------------------------ mandato (histórico de cada deputado na Câmara)
# Fim da descrição do registro → frase, com o nome da pessoa subentendido. Textos reais do histórico da legislatura 57
# (serviço /deputados/{id}/historico, 24/12/2026). None: passo interno, que a frase do registro seguinte já conta.
# {o}: "o" ou "a", conforme o sexo no cadastro. O suplente sai "automaticamente" quando o titular reassume: nas 208 saídas
# desse tipo da legislatura, sempre há no mesmo estado alguém que reassumiu na véspera, no dia ou no dia seguinte.
MANDATO = {
    "Posse na Sessão Preparatória": "Tomou posse",
    "Posse Individual do Eleito": "Tomou posse",
    "Posse como Suplente": "Assumiu como suplente",
    "Posse como Titular": "Assumiu como titular",
    "Reassunção": "Reassumiu o mandato",
    "Aguardando Convocação de Suplente": None,
    "Convocação Eleito ou Suplente": "Foi convocad{o} para assumir a vaga",
    "Convocado para posse como titular por recontagem de votos": "Foi convocad{o} como titular, por recontagem dos votos",
    "Impossibilidade de Assumir o Mandato": "Não pôde assumir a vaga",
    "Efetivação (Ato da Presidência)": "Foi efetivad{o} como titular",
    "Afastamento de Suplente (automático)": "Deixou a vaga, com a volta do titular",
    "Ministro de Estado": "Tirou licença para ser ministr{o} de Estado",
    "Secretário de Estado": "Tirou licença para ser secretári{o} de Estado",
    "Secretário de Prefeitura de Capital": "Tirou licença para ser secretári{o} em prefeitura de capital",
    "Licença para Tratamento de Saúde": "Tirou licença para tratamento de saúde",
    "Afastamento Conjunto Consecutivo": "Tirou licença com prazo determinado",
    "Deixa a Condição de Licenciado (automático)": "Encerrou a licença",
    "Suspensão": "Teve o mandato suspenso por prazo determinado",
    "Suspensão por Decisão Judicial Liminar": "Teve o mandato suspenso por decisão judicial",
    "Restabelecimento ao mandato na condição de titular": "Voltou ao mandato, como titular",
    "Torna-se titular por Retotalização": "Passou a titular, por retotalização dos votos",
    "Torna-se suplente por retotalização": "Passou a suplente, por retotalização dos votos",
    "Afastamento de titular por Recontagem de Votos": "Deixou a vaga, por recontagem dos votos",
    "Perda de Mandato por Ato da Mesa": "Perdeu o mandato, por ato da Mesa",
    "Renúncia": "Renunciou ao mandato",
    "Falecimento": "Faleceu",
}
_MANDATO_OUTRO = {"Entrada": "Entrou em exercício", "Saída": "Saiu do exercício", "DIVERSO": "Mudou de situação"}


def movimento_mandato(descricao, sexo=None):
    """Frase para um registro do histórico do deputado, ou None quando ele não fala do mandato.

    A Câmara escreve "Entrada - Posse de Suplente - Posse como Suplente", "DIVERSO - Convocação Eleito ou Suplente"; no
    mesmo campo entram a troca de partido, a mudança de nome e recados do setor de registro, que não vão para a tela.
    Registro que a tabela não conhece sai com o começo traduzido e o fim como a fonte manda.
    """
    frases = []
    for parte in (descricao or "").split(" / "):
        pedacos = [re.sub(r"\s+", " ", x).strip() for x in parte.split(" - ")]
        if len(pedacos) < 2 or pedacos[0] not in _MANDATO_OUTRO:
            continue
        frase = MANDATO.get(pedacos[-1], f"{_MANDATO_OUTRO[pedacos[0]]} ({pedacos[-1]})")
        if frase and frase not in frases:
            frases.append(frase.format(o="a" if sexo == "F" else "o"))
    return " e ".join([frases[0]] + [x[0].lower() + x[1:] for x in frases[1:]]) if frases else None


def ultima_saida(eventos):
    """O registro em que o deputado deixou o exercício pela última vez; None se está em exercício ou nunca esteve."""
    dentro, saida = False, None
    for e in eventos or []:
        if e.get("situacao") == "Exercício":
            dentro, saida = True, None
        elif e.get("situacao") and dentro:
            dentro, saida = False, e
    return saida


# ------------------------------------------------------------------ andamentos (tramitação da Câmara, situação do Senado)
# Descrição da tramitação na Câmara → (código, como aparece na tela). São os andamentos que mudam o destino da proposição.
ALTO = {
    "Perda de eficácia": ("perdeu_eficacia", "Perdeu a eficácia"),
    "Prorrogação de Prazo": ("prorrogada", "Prazo prorrogado"),
    "Transformação em Norma Jurídica": ("norma", "Transformada em norma jurídica"),
    "Transformado em Norma Jurídica com Veto Parcial": ("norma", "Transformada em norma jurídica, com veto parcial"),
    "Arquivamento": ("arquivada", "Arquivada"),
    "Remessa ao Senado Federal": ("ao_senado", "Enviada ao Senado"),
    "Remessa à Sanção": ("a_sancao", "Enviada à sanção"),
    "Aprovação no Senado Federal": ("aprovada_senado", "Aprovada no Senado"),
    "Retirada pelo(a) Autor(a)": ("retirada", "Retirada pelo autor"),
    "Aprovação de Urgência (154, 155 ou 64 CF)": ("urgencia", "Urgência aprovada"),
}
# Registros de protocolo: ofícios, mensagens e publicações anexados à proposição. Ficam recolhidos na tela.
ROTINA = {"Apresentação de Proposição", "Notificações", "Publicação de Proposição", "Publicação de Documento"}
# No Plenário da Câmara a mesma descrição serve para a matéria e para emendas, destaques e requerimentos:
# só ganha destaque quando o despacho fala da própria matéria.
_MATERIA = r"(?:a Medida Provisória|o Projeto|a Proposta de Emenda|o Substitutivo|a Subemenda Substitutiva Global|em (?:primeiro|segundo) turno)"
_APROVADA = re.compile(rf"^Aprovad[oa],? {_MATERIA}", re.I)
_REJEITADA = re.compile(rf"^Rejeitad[oa],? {_MATERIA}", re.I)
_REDACAO_FINAL = re.compile(r"^Aprovada a Redação Final", re.I)
_PRORROGADO_ATE = re.compile(r"Data final após prorrogação:\s*(\d{2}/\d{2}/\d{4})")
_DOCUMENTO = re.compile(r"^Apresentação d[oa] \S+ n\. ?\S+ \(([^)]+)\), pel[oa] .+?,? que [\"“](.+?)[\"”]?\.?$", re.S)
_NOTIFICACAO_COM_DECISAO = re.compile(r"\baprovou\b|concluiu pela (?:aprovação|rejeição)", re.I)
# Situação da matéria no Senado e no Congresso (vem em maiúsculas). As que têm par na tabela da Câmara levam o mesmo
# código e a mesma frase; as demais decisões ganham destaque com o texto da fonte.
_SENADO = (
    (re.compile(r"^(SEM EFICÁCIA|PERDEU A EFICÁCIA)"), ("perdeu_eficacia", "Perdeu a eficácia")),
    (re.compile(r"^TRANSFORMADA EM NORMA JURÍDICA COM VETO PARCIAL"), ("norma", "Transformada em norma jurídica, com veto parcial")),
    (re.compile(r"^TRANSFORMADA EM NORMA JURÍDICA"), ("norma", "Transformada em norma jurídica")),
    (re.compile(r"^REMETIDA À SANÇÃO"), ("a_sancao", "Enviada à sanção")),
    (re.compile(r"^REMETIDA À CÂMARA"), ("a_camara", "Enviada à Câmara")),
)
_SENADO_ALTO = re.compile(r"^(APROVAD|REJEITAD|REMETID|TRANSFORMAD|ARQUIVAD|PREJUDICAD|RETIRAD|VETAD|PROMULGAD|REVOGAD)")
ORDEM_NIVEL = {"alto": 0, "normal": 1, "rotina": 2}


def andamento_camara(descricao, despacho, primeira=False, tipo=None):
    """Leitura de uma linha de tramitação da Câmara.

    Devolve {nivel, codigo, rotulo, texto}: nivel "alto" (muda o destino da proposição), "normal" ou "rotina"
    (protocolo); rotulo é a frase curta da tela e texto, o despacho da fonte, que aparece logo abaixo.
    primeira=True quando é a primeira tramitação da proposição (a apresentação dela).
    """
    descricao, despacho = (descricao or "").strip(), (despacho or "").strip()
    if descricao in ALTO:
        codigo, rotulo = ALTO[descricao]
        if codigo == "prorrogada":
            ate = _PRORROGADO_ATE.search(despacho)
            if ate:
                rotulo = f"Prazo prorrogado até {ate.group(1)}"
        return {"nivel": "alto", "codigo": codigo, "rotulo": rotulo, "texto": despacho}
    if descricao == "Aprovação de Proposição (Plenário)":
        if _REDACAO_FINAL.search(despacho):
            return {"nivel": "alto", "codigo": "aprovada_camara", "rotulo": "Redação final aprovada no Plenário da Câmara", "texto": despacho}
        if _APROVADA.search(despacho):
            return {"nivel": "alto", "codigo": "aprovada_camara", "rotulo": "Aprovada no Plenário da Câmara", "texto": despacho}
    if descricao == "Rejeição de Proposição (Plenário)" and _REJEITADA.search(despacho):
        return {"nivel": "alto", "codigo": "rejeitada_camara", "rotulo": "Rejeitada no Plenário da Câmara", "texto": despacho}
    if descricao == "Apresentação de Proposição" and primeira:
        if tipo == "MPV":
            return {"nivel": "alto", "codigo": "nova", "rotulo": "Medida provisória editada", "texto": despacho}
        return {"nivel": "alto", "codigo": "nova", "rotulo": "Apresentada ao Congresso", "texto": despacho}
    if descricao in ROTINA:
        if descricao == "Notificações" and _NOTIFICACAO_COM_DECISAO.search(despacho):
            return {"nivel": "normal", "codigo": None, "rotulo": "Notificação", "texto": despacho}
        doc = _DOCUMENTO.match(despacho) if descricao == "Apresentação de Proposição" else None
        if doc:  # 'Apresentação do DOC n. 2014/2026 (Ofício do Congresso Nacional), pelo CN, que "..."'
            return {"nivel": "rotina", "codigo": None, "rotulo": doc.group(1).strip(), "texto": doc.group(2).strip()}
        rotulo = {"Apresentação de Proposição": "Documento registrado", "Notificações": "Notificação"}.get(descricao, descricao)
        return {"nivel": "rotina", "codigo": None, "rotulo": rotulo, "texto": despacho}
    # o resto passa com o nome que a Câmara dá, sem o "(a)" de formulário: "Designação de Relator(a)" → "Designação de Relator"
    return {"nivel": "normal", "codigo": None, "rotulo": re.sub(r"\(a\)", "", descricao) or "Tramitação", "texto": despacho}


def andamento_senado(situacao):
    """Leitura da situação atual da matéria no Senado ou no Congresso ("REMETIDA À SANÇÃO", "INCLUÍDA NA PAUTA DA REUNIÃO"...)."""
    s = (situacao or "").strip()
    for exp, (codigo, rotulo) in _SENADO:
        if exp.match(s.upper()):
            return {"nivel": "alto", "codigo": codigo, "rotulo": rotulo, "texto": None}
    return {"nivel": "alto" if _SENADO_ALTO.match(s.upper()) else "normal", "codigo": None, "rotulo": s, "texto": None}


# ------------------------------------------------------------------ prazos de sanção ou veto
def prazo_resolvido(fase, situacao):
    """O prazo já teve desfecho: a fonte marca a fase do prazo como encerrada, ou a matéria já virou norma jurídica."""
    return (fase or "").strip().lower() == "encerrado" or (situacao or "").strip().upper().startswith("TRANSFORMADA EM NORMA")


def sem_repeticao(prazos):
    """A fonte lista o mesmo prazo de sanção duas vezes quando a Câmara aprovou um substitutivo (o projeto e o
    "Substitutivo-CD"). Fica uma linha por projeto e data: a que está de fato na sanção ou, depois dela, a que já virou lei
    (a outra segue como "REMETIDA À CÂMARA DOS DEPUTADOS" e deixava o prazo aberto: PL 2331/2022, sancionado em 29/12/2026)."""
    grupos = {}
    for p in prazos:
        grupos.setdefault((p.get("chave") or p.get("identificacao"), (p.get("fim") or "")[:10]), []).append(p)
    saida = []
    for linhas in grupos.values():
        na_sancao = [p for p in linhas if "SANÇÃO" in (p.get("situacao") or "").upper()]
        com_desfecho = [p for p in linhas if prazo_resolvido(p.get("fase"), p.get("situacao"))]
        saida.append((na_sancao or com_desfecho or linhas)[0])
    return saida


# ------------------------------------------------------------------ nome de órgão da Câmara
# A tramitação traz a sigla do órgão (PLEN, SECAP(SGM), PL233823). O nome vem do serviço de órgãos da Câmara.
_MINUSCULAS = {"de", "da", "do", "das", "dos", "e", "a", "o", "em", "para", "com", "à", "ao"}
_SIGLA_DE_TIPO = re.compile(r"^(PL|PLP|PEC|MPV|PLN|PDL|PLV|CPI|CPMI)$")


def _caixa_de_titulo(s):
    """ "COORDENAÇÃO DE COMISSÕES PERMANENTES" → "Coordenação de Comissões Permanentes". Só mexe em texto todo em maiúsculas."""
    if not s or s != s.upper():
        return s
    palavras = []
    for i, p in enumerate(s.split(" ")):
        if _SIGLA_DE_TIPO.match(p) or any(c.isdigit() for c in p):
            palavras.append(p)
        elif i and p.lower() in _MINUSCULAS:
            palavras.append(p.lower())
        else:
            m = re.match(r"^(\W*)(\w)(.*)$", p)     # a maiúscula fica na primeira letra, depois de um parêntese se houver
            palavras.append(m.group(1) + m.group(2) + m.group(3).lower() if m else p)
    return " ".join(palavras)


def nome_orgao(o, limite=90):
    """Nome de um órgão da Câmara para a tela, a partir do registro da fonte (sigla, nome, apelido, tipoOrgao).

    Vale o nome oficial, sem o "da Câmara dos Deputados" do fim quando o apelido é o resto. Comissão especial tem nome de várias linhas ("Comissão Especial destinada a proferir parecer
    ao Projeto de Lei nº ..."): aí entram o tipo e o apelido que a Câmara dá ("Comissão Especial: PL 2338/23 -
    Inteligência Artificial"). Nome todo em maiúsculas passa para caixa de título.
    """
    sigla = (o.get("sigla") or "").strip()
    nome = _caixa_de_titulo(" ".join((o.get("nome") or "").split()))
    apelido = _caixa_de_titulo(" ".join((o.get("apelido") or "").split()))
    if apelido and nome == f"{apelido} da Câmara dos Deputados":
        nome = apelido            # "Mesa Diretora da Câmara dos Deputados": a Casa já está dita na tela
    if len(nome) > limite:
        tipo = (o.get("tipoOrgao") or "").strip()
        if apelido and apelido != sigla:
            nome = f"{tipo}: {apelido}" if tipo and not apelido.lower().startswith(tipo.lower()[:6]) else apelido
        else:
            nome = nome[:limite].rsplit(" ", 1)[0] + "…"
    return nome or None


# ------------------------------------------------------------------ fase de uma medida provisória
def fase_da_mp(situacoes, situacao_congresso, norma, tramitando):
    """Onde está uma medida provisória.

    situacoes: as situações na Câmara, no Senado e no Congresso, juntas. situacao_congresso: a que o Congresso informa.
    norma: a lei gerada, se houver. tramitando: o que o Congresso diz (verdadeiro ou falso); None quando a MP não
    está na lista do Congresso, e aí vale a situação que houver. O desfecho que o Congresso informa vale mais que o da
    Câmara, que deixa de atualizar o registro quando a medida sai de lá.
    """
    def desfecho(sit):
        if "convertid" in sit or "lei de convers" in sit or "transformad" in sit:
            return "Convertida em lei"
        if "perda de efic" in sit or "perdeu a efic" in sit or "eficácia encerrada" in sit or "sem efic" in sit:
            return "Perdeu a eficácia"
        return "Rejeitada" if "rejeitad" in sit else "Revogada" if "revogad" in sit else None
    cn = (situacao_congresso or "").lower()
    achado = "Convertida em lei" if norma else desfecho(cn) or desfecho((situacoes or "").lower())
    if achado:
        return achado
    if "sanção" in cn or "sancao" in cn:
        return "Sanção"
    if tramitando or (tramitando is None and cn):
        return "Em tramitação"
    return "Encerrada"


_RE_NORMA = re.compile(r"^(.+?) n[º°o]\s*([\d.]+) de (\d{2})/(\d{2})/(\d{4})$")


def norma_curta(nome):
    """A lei gerada como se cita: "Lei nº 14.600 de 19/06/2023" → "Lei 14.600/2023"."""
    m = _RE_NORMA.match((nome or "").strip())
    return f"{m[1]} {m[2]}/{m[5]}" if m else (nome or None)


def data_da_norma(nome):
    """A data da lei gerada: "Lei nº 14.600 de 19/06/2023" → "2023-06-19"."""
    m = _RE_NORMA.match((nome or "").strip())
    return f"{m[5]}-{m[4]}-{m[3]}" if m else None


# ------------------------------------------------------------------ fase de um projeto (PL, PLP, PEC, PLN, PDL)
# Situações da Câmara em que a proposição saiu de lá sem virar norma. A lista oficial das situações está em
# /api/v2/referencias/proposicoes/codSituacao (99 situações, lida em 01/12/2026).
_NO_SENADO = ("aguardando apreciação pelo senado federal", "enviada ao senado federal")
_RETIRADA = ("retirado pelo(a) autor(a)",)
_ENCERRADA_NA_CAMARA = ("devolvida ao(à) autor(a)", "recusado", "vetado totalmente", "prejudicialidade", "transformado em nova proposição",
                        "tramitação finalizada", "desmembrada", "inativa sinopse (carga jan/2001)")


# Veto total: como terminou → (fase do projeto, situação que a acompanha). O registro do projeto para em "VETADA" no Senado e em
# "Aguardando Sanção" ou "Aguardando Apreciação do Veto" na Câmara: quem diz o que o Congresso fez é o processo do veto.
VETO_TOTAL = {
    "pendente": ("Congresso", "Aguardando Apreciação do Veto"),
    "derrubado": ("Congresso", "Veto derrubado, à espera da promulgação"),
    "votado": ("Congresso", "Veto já votado pelo Congresso"),      # o resultado ainda não está na fonte
    "mantido": ("Encerrada", "Veto mantido pelo Congresso"),
    "prejudicado": ("Encerrada", "Veto prejudicado, sem votação"),
}


def resultado_do_veto(veto):
    """Como está um veto total, pelo processo dele no Senado (coleta/congresso.py, _vetos_totais).

    Nos primeiros dias depois da sessão o processo diz só "VETO DELIBERADO PELO PLENÁRIO"; o resultado está no registro da sessão,
    que termina sempre em "vai à promulgação" (rejeitado nas duas Casas) ou em "deixando de ser submetido" à outra (mantido).
    Conferido em 24/12/2026: igual ao código oficial nos 29 vetos totais desde 2022 que já traziam o resultado."""
    if veto.get("tramitando") == "Sim":
        return "pendente"
    cod = {"REJEITADO_PLENARIO": "derrubado", "MANTIDA_MATE": "mantido", "PREJUDICADO": "prejudicado"}.get(veto.get("deliberacao"))
    if cod or veto.get("norma"):
        return cod or "derrubado"
    if (veto.get("situacao") or "").startswith("PREJUDICADA"):
        return "prejudicado"
    sessao = (veto.get("sessao") or "").lower()
    if "rejeitad" in sessao and "à promulgação" in sessao:
        return "derrubado"
    return "mantido" if "mantido" in sessao and "deixando de ser submetido" in sessao else "votado"


def fase_do_projeto(tipo, camara, senado, congresso, veto=None):
    """Onde está um projeto que não é medida provisória, pela situação que cada Casa informa.

    camara, senado, congresso: o registro da proposição em cada Casa (ou None); veto: como está o veto total, se houve um.
    Devolve a fase; as que estão em andamento são Câmara, Senado, Congresso e Sanção, e as demais são desfechos.
    """
    c, s, cn = camara or {}, senado or {}, congresso or {}
    sc, ss, no_cn = ((x.get("situacao") or "").strip().lower() for x in (c, s, cn))
    sit = " ".join(x for x in (c.get("situacao"), s.get("situacao"), cn.get("situacao")) if x).lower()
    if no_cn in ("prejudicada", "retirada pelo autor"):   # projeto de lei do Congresso: vale o que o Congresso diz
        return "Encerrada" if no_cn == "prejudicada" else "Retirada"
    if s.get("norma") or cn.get("norma") or "norma jur" in sit:
        return "Norma jurídica"
    if veto:
        return VETO_TOTAL[veto][0]
    # a Câmara arquiva o registro dela depois que o projeto foi para o Senado: vale o Senado enquanto ele está vivo lá
    vivo_no_senado = s.get("tramitando") == "Sim" or ss.startswith("remetida à sanção")
    if "arquivad" in ss + no_cn or (("arquivad" in sc or sc == "enviada ao arquivo") and not vivo_no_senado):
        return "Arquivada"
    if sc in _NO_SENADO and ss in ("prejudicada", "rejeitada") and s.get("tramitando") == "Não":   # o Senado encerrou, e a Câmara ainda espera
        return "Encerrada"
    if sc in _RETIRADA:
        return "Retirada"
    if sc in _ENCERRADA_NA_CAMARA or (ss == "vetada" and not c):
        return "Encerrada"
    if "sanção" in sit or "sancao" in sit or sc == "aguardando envio ao executivo":
        return "Sanção"
    if ss == "remetida à câmara dos deputados":   # a Câmara pode ainda não ter registrado a volta
        return "Câmara"
    if s.get("tramitando") == "Sim" or sc in _NO_SENADO:
        return "Senado"
    if tipo == "PLN" or sc == "aguardando apreciação do veto":
        return "Congresso"       # projeto de lei do Congresso e veto são apreciados em sessão conjunta
    if c:
        return "Câmara"
    return "Senado" if s else "—"


EM_ANDAMENTO = ("Câmara", "Senado", "Congresso", "Em tramitação", "Sanção")


def situacao_da_fase(tipo, fase, camara, senado, congresso):
    """A situação que acompanha a fase na lista: a da Casa em que a proposição está, e não a que parou no envio."""
    c, s, cn = ((x or {}).get("situacao") for x in (camara, senado, congresso))
    if tipo in ("MPV", "PLN") or fase == "Congresso":
        ordem = (cn, c, s)
    elif fase in ("Senado", "Sanção", "Norma jurídica") or (c or "").strip().lower() in _NO_SENADO:
        ordem = (s, c, cn)
    else:
        ordem = (c, s, cn)
    return next((x for x in ordem if x), None)


# ------------------------------------------------------------------ o que se votou (Plenário da Câmara, do Senado e do Congresso)
# A Câmara registra cada decisão do Plenário com uma descrição curta ("Aprovado o Requerimento de Urgência (Art. 155
# do RICD).", "Mantido o texto.", "Aprovada a Redação Final..."), com ou sem votação nominal. A regra diz que tipo de
# decisão é, para a tela explicar em poucas palavras; o texto oficial vai junto. Amostra: 7.180 decisões do Plenário
# de 01/02/2023 a 14/12/2026. O que a regra não reconhece fica como "outra decisão", com o texto oficial.
# tipo → (rótulo, termo do glossário)
DELIBERACOES = {
    "texto": ("Texto principal", None),
    "texto_base": ("Texto-base", "texto-base"),
    "turno1": ("Primeiro turno", "turno"),
    "turno2": ("Segundo turno", "turno"),
    "destaque": ("Destaque", "destaque"),
    "emenda": ("Emenda", "emenda"),
    "emendas_senado": ("Mudanças feitas pela outra Casa", "casa-revisora"),
    "redacao": ("Redação final", "redacao-final"),
    "urgencia": ("Urgência", "regime-urgencia"),
    "pressupostos": ("Relevância e urgência da medida provisória", "pressupostos-mp"),
    "intersticio": ("Dispensa do prazo entre os turnos", "intersticio"),
    "preferencia": ("Preferência", "preferencia"),
    "recurso": ("Recurso", "recurso"),
    "requerimento": ("Requerimento de procedimento", "requerimento"),
    "indicacao": ("Escolha de autoridade", None),
    "parecer": ("Parecer da comissão", "parecer"),   # o que se vota na perda de mandato, na prisão e na suspensão de ação penal
    "outro": ("Outra decisão", None),
}
_D_REGIME = re.compile(r"^Altera[çc][ãa]o do Regime de Tramita[çc][ãa]o", re.I)
_D_REGRAS = (
    ("destaque", re.compile(r"^(Mantid|Suprimid)[oa]s? (o|os) (texto|dispositivo)", re.I)),
    ("pressupostos", re.compile(r"pressupostos constitucionais", re.I)),
    ("urgencia", re.compile(r"urg[êe]ncia", re.I)),
    ("intersticio", re.compile(r"interst[íi]cio", re.I)),
    ("preferencia", re.compile(r"prefer[êe]ncia", re.I)),
    ("recurso", re.compile(r"^(Aprovad|Rejeitad)[oa]s? o Recurso", re.I)),
    ("redacao", re.compile(r"Reda[çc][ãa]o Final", re.I)),
    ("emendas_senado", re.compile(r"(Emendas?|Substitutivo|dispositivos|artigos?|art\.).{0,40}\bdo Senado\b|Emendas? do Senado", re.I)),
    ("turno2", re.compile(r"\bem segundo turno\b", re.I)),
    ("turno1", re.compile(r"\bem primeiro turno\b", re.I)),
    ("texto", re.compile(r"^(Aprovad|Rejeitad)[oa]s?,? (?:por unanimidade, )?(o|a) (Projeto|Proposta|Medida Provis|Substitutivo|Subemenda Substitutiva|"
                         r"Submenda Substitutiva|Emenda Aglutinativa Substitutiva|Mensagem)", re.I)),
    ("emenda", re.compile(r"Emenda|Subemenda|Submenda", re.I)),
    ("requerimento", re.compile(r"Requerimento", re.I)),
    ("parecer", re.compile(r"^(Aprovad|Rejeitad)o o parecer da Comiss[ãa]o", re.I)),
)
_D_PLACAR = re.compile(r"\s*(?:Votos:\s*)?(?:Sr\.[^:]*:\s*)?Sim:\s*\d+.*$", re.I | re.S)
_D_RESSALVA = re.compile(r"ressalvad[oa]s? (?:o|os) destaques?", re.I)


def sem_placar(descricao):
    """A descrição sem o placar que a Câmara às vezes põe no fim ("Sim: 295; Não: 114; Total: 410."): o placar vai à parte."""
    return re.sub(r"\s+", " ", _D_PLACAR.sub("", descricao or "")).strip()


def deliberacao_camara(descricao, aprovacao=None):
    """Tipo e resultado de uma decisão do Plenário da Câmara, pela descrição oficial.

    Devolve (tipo, resultado) ou None quando o registro não é uma decisão do Plenário: a mudança de regime das
    proposições que tramitam em conjunto é efeito de outra decisão e sai. resultado: aprovado, rejeitado, mantido
    ou retirado (destaque) ou None.
    """
    d = sem_placar(descricao)
    if not d or _D_REGIME.match(d):
        return None
    tipo = next((t for t, exp in _D_REGRAS if exp.search(d)), "outro")
    if tipo == "texto" and _D_RESSALVA.search(d):
        tipo = "texto_base"
    if tipo == "destaque":
        res = "mantido" if re.match(r"Mantid", d, re.I) else "retirado"
    elif re.match(r"(Requerimento )?Aprovad", d, re.I):
        res = "aprovado"
    elif re.match(r"(Requerimento )?Rejeitad", d, re.I):
        res = "rejeitado"
    else:
        res = {1: "aprovado", 0: "rejeitado", "1": "aprovado", "0": "rejeitado"}.get(aprovacao)
    return tipo, res


# Votação nominal do Senado: a descrição diz o que foi a voto ("Votação nominal do Projeto de Lei nº 4.675...", "da
# Mensagem nº 91..."), e o resultado vem em campo próprio. Mensagem, ofício e decreto em votação secreta são escolha de
# autoridade. Conferido nas 452 votações nominais de 01/02/2023 a 16/12/2026.
_S_REGRAS = (
    ("urgencia", re.compile(r"urg[êe]ncia", re.I)),
    ("requerimento", re.compile(r"^\W*(Vota[çc][ãa]o nominal d[oa]s? )?(Requerimento|decis[ãa]o da Presid)", re.I)),
    ("destaque", re.compile(r"destacad|^(Vota[çc][ãa]o nominal )?(d[oa]s? )?(Art\.|§|Express[ãa]o|dispositivos|Cap[íi]tulo)", re.I)),
    ("turno2", re.compile(r"\b(2º|segundo) turno", re.I)),
    ("turno1", re.compile(r"\b(1º|primeiro) turno", re.I)),
    ("emendas_senado", re.compile(r"Substitutivo da C[âa]mara", re.I)),
    ("texto", re.compile(r"\(Substitutivo\)|\b(Projeto|Proposta|Medida Provis[óo]ria|PEC|PLP|PLV|PL)\b", re.I)),
    ("emenda", re.compile(r"Emendas?|Subemenda", re.I)),
)


def tipo_votacao(casa, descricao, secreta=False):
    """O que foi a voto numa votação nominal, na mesma lista de DELIBERACOES, para a Câmara e para o Senado."""
    if secreta:
        return "indicacao"
    if casa == "camara":
        return (deliberacao_camara(descricao) or ("outro",))[0]
    d = descricao or ""
    tipo = next((t for t, exp in _S_REGRAS if exp.search(d)), "outro")
    if tipo == "texto" and re.match(r"\W*(Vota[çc][ãa]o nominal d[ae]s? )?Emendas? n", d, re.I) and not re.search(r"\(Substitutivo\)", d, re.I):
        tipo = "emenda"
    return "texto_base" if tipo == "texto" and _D_RESSALVA.search(d) else tipo


# Votos Sim de que o texto precisa. Emenda à Constituição: três quintos (art. 60, § 2º); lei complementar: maioria absoluta
# (art. 69); as demais, a maioria de quem votou. Vale para o texto, os turnos, o trecho destacado, as emendas e a volta da
# outra Casa, não para requerimento. Conferido nas 367 votações nominais de PEC e de PLP desde 2023: nenhuma foge.
_QUORUM = {("PEC", "camara"): 308, ("PEC", "senado"): 49, ("PLP", "camara"): 257, ("PLP", "senado"): 41}
_COM_QUORUM = {"texto", "texto_base", "turno1", "turno2", "destaque", "emendas_senado", "emenda"}


def votos_necessarios(casa, tipo, prop):
    """Quantos votos Sim a proposição precisava ter, ou None quando basta a maioria de quem votou."""
    return _QUORUM.get(((prop or "").split("-")[0], casa)) if tipo in _COM_QUORUM else None


# Nomes curtos que a Câmara e o Senado dão às bancadas nas orientações de voto. O bloco vem com pedaços das siglas
# ("Bl UniPpPsd..."): cada pedaço conhecido vira o nome do partido, e as reticências viram "e outros". Pedaço
# desconhecido deixa o nome como veio.
_BANCADAS = {
    "Solidaried": "Solidariedade", "Republican": "Republicanos", "Republica": "Republicanos", "Progressistas": "PP",
    "Banc Fem": "Bancada feminina", "B.Feminina": "Bancada feminina", "UNIÃO": "União", "NOVO": "Novo", "AVANTE": "Avante",
    "REDE": "Rede", "PODE": "Podemos",
}
_PEDACOS = {
    "Uni": "União", "Pp": "PP", "Psdb": "PSDB", "Psd": "PSD", "Psc": "PSC", "Mdb": "MDB", "Rep": "Republicanos", "Pode": "Podemos",
    "Avan": "Avante", "Solid": "Solidariedade", "Prd": "PRD", "Pl": "PL", "PT": "PT", "Pt": "PT", "Cid": "Cidadania",
}
_RE_PEDACO = re.compile("Fdr(?:Psdb|PT|Pt)(?:Cid)?|" + "|".join(sorted(_PEDACOS, key=len, reverse=True)))


def nome_bancada(nome):
    """O nome da bancada como se lê, a partir do nome curto da fonte (vistos até 23/12/2026: 31 na Câmara e 22 no Senado)."""
    nome = (nome or "").strip()
    if nome.startswith("Fdr "):
        return "Federação " + nome[4:].replace("CIDADANIA", "Cidadania").replace("REDE", "Rede")
    m = re.fullmatch(r"Bl ([A-Za-z]+)(\.\.\.)?", nome)
    if not m:
        return _BANCADAS.get(nome, nome)
    achados = _RE_PEDACO.findall(m[1])
    if "".join(achados) != m[1]:
        return nome
    partes = ["Federação " + "-".join(_PEDACOS[p] for p in re.findall("Psdb|PT|Pt|Cid", a[3:])) if a.startswith("Fdr") else _PEDACOS[a] for a in achados]
    if m[2]:
        partes.append("outros")
    return "Bloco " + (", ".join(partes[:-1]) + " e " + partes[-1] if len(partes) > 1 else partes[0])


# grupos do filtro da lista de votações: o texto da proposição, partes dele, o procedimento e a escolha de autoridades
GRUPOS_VOTACAO = (
    ("texto", "Texto da proposição", ("texto", "texto_base", "turno1", "turno2", "emendas_senado", "redacao", "pressupostos", "parecer")),
    ("partes", "Destaques e emendas", ("destaque", "emenda")),
    ("procedimento", "Urgência e requerimentos", ("urgencia", "requerimento", "preferencia", "recurso", "intersticio", "outro")),
    ("indicacao", "Escolha de autoridade", ("indicacao",)),
)


# ---------- o que aconteceu com cada item da pauta ----------
# A Câmara escreve no item o relato da sessão, de uma frase ("Retirado de pauta, de ofício.") a três páginas; o Senado e o
# Congresso dão o resultado à parte, nas decisões do Plenário. O rótulo é curto e sai de regra fixa; a ordem das regras
# importa, porque o relato conta também os requerimentos e os destaques ("Prejudicado o Requerimento de Retirada de Pauta").
_I_DESTINO = re.compile(r"\b(vai|vão|retornam?|voltam?) (?:à|a|ao) (senado federal|câmara dos deputados|sanção|promulgação)", re.I)
_I_PARA = {"senado federal": "ao Senado", "câmara dos deputados": "à Câmara", "sanção": "à sanção", "promulgação": "à promulgação"}
_I_REGRAS = (
    (re.compile(r"aprovado,?(?: por unanimidade,)? o requerimento de urgência", re.I), "passo", "Urgência aprovada"),
    (re.compile(r"rejeitado o requerimento de urgência", re.I), "passo", "Urgência rejeitada"),
    (re.compile(r"adiada a (?:continuação da )?votação", re.I), "adiado", "Votação não concluída"),
    (re.compile(r"adiada a discussão", re.I), "adiado", "Discussão adiada"),
    (re.compile(r"aprovado o parecer", re.I), "aprovado", "Parecer aprovado"),
    (re.compile(r"rejeitado o parecer", re.I), "rejeitado", "Parecer rejeitado"),
    (re.compile(r"\bvistas? (?:conjunta |coletiva )?(?:à|ao|aos|às|a) dep", re.I), "adiado", "Pedido de vista"),
    (re.compile(r"(?<!requerimento de )retirad[oa] de pauta|aprovados? os? requerimentos? de retirada de pauta", re.I), "adiado", "Retirado de pauta"),
    (re.compile(r"não deliberad[oa]|matéria não apreciada", re.I), "nao", "Não votado"),
    (re.compile(r"aprovada a redação final", re.I), "aprovado", "Redação final aprovada"),
    (re.compile(r"^aprovados? os? requerimentos?\.", re.I), "aprovado", "Requerimento aprovado"),
)


def destino_item(texto):
    """A última frase que diz para onde a matéria vai: "vai ao Senado", "volta à Câmara", "vai à sanção"."""
    achados = _I_DESTINO.findall(texto or "")
    if not achados:
        return None
    verbo, para = achados[-1]
    return f"{'vai' if verbo.lower().startswith('v') and not verbo.lower().startswith('volta') else 'volta'} {_I_PARA[para.lower()]}"


def desfecho_item(texto):
    """[código, rótulo] do que aconteceu com o item na sessão, pelo relato da Câmara; None quando o texto não diz.
    Códigos: aprovado, rejeitado, passo (urgência), adiado (vista, retirada, votação interrompida) e nao (não chegou a ser votado)."""
    t = re.sub(r"\s+", " ", texto or "").strip()
    if not t:
        return None
    vai = destino_item(t)
    if vai:   # no Plenário, a matéria só segue adiante depois de aprovada
        return ["aprovado", "Aprovado e promulgado" if re.search(r"promulgada a resolução", t, re.I) else f"Aprovado, {vai}"]
    return next(([cod, rot] for r, cod, rot in _I_REGRAS if r.search(t)), None)


# ---------- uma frase de resultado para cada proposição ----------
# A mesma frase, com as palavras da Pauta, em todas as telas: Pauta, O que se votou, Votações, capa, Congresso e ficha do parlamentar. Vale
# para uma passagem da proposição pelo Plenário de uma Casa. O destino ("vai ao Senado") só entra quando a fonte diz: o Senado e a sessão
# conjunta dizem sempre; a Câmara, no relato da sessão, que a agenda guarda por poucos dias. Sem ele, a frase sai das decisões registradas.
DIAS_DA_PASSAGEM = 30   # decisões da mesma Casa sobre a mesma proposição, com até esse intervalo entre uma e a seguinte, são uma passagem só
_FEMININAS = {"PEC", "MPV", "MSF", "MSC", "REP", "SAP", "CMC"}
_PASSOS = (("pressupostos", "Relevância e urgência", "as"), ("recurso", "Recurso", "o"), ("urgencia", "Urgência", "a"), ("emenda", "Emenda", "a"), ("destaque", "Destaque", "o"),
           ("preferencia", "Preferência", "a"), ("intersticio", "Dispensa de prazo", "a"), ("requerimento", "Requerimento", "o"))
_DO_PASSO = re.compile(r"requerimento", re.I)


def passagens(decisoes):
    """decisões sobre uma proposição, em ordem → [(Casa, [decisões])], na ordem em que cada passagem começou: as da mesma Casa com até
    DIAS_DA_PASSAGEM entre uma e a seguinte, sem decisão da outra no meio. Só aprovar ou rejeitar encerra a passagem pela outra Casa; a
    retirada de pauta e o adiamento, não (PL 1893/2026: a do Senado, em 16/12/2026, cortava em duas a votação da Câmara)."""
    dia = lambda e: dt.date.fromisoformat(e["data"]).toordinal()
    partes, aberta = [], {}
    for e in decisoes:
        c = e["casa"]
        if e.get("res") in ("aprovado", "rejeitado"):
            aberta = {c: aberta[c]} if c in aberta else {}
        if c not in aberta or dia(e) - dia(aberta[c][-1]) > DIAS_DA_PASSAGEM:
            aberta[c] = []
            partes.append((c, aberta[c]))
        aberta[c].append(e)
    return partes


def desfecho_passagem(casa, sigla, decisoes, relato=None):
    """[código, frase] do que o Plenário decidiu sobre uma proposição, ou None quando as decisões não dizem.

    decisoes: as de uma passagem, em ordem (tratamento/modelo.py, deliberacoes). relato: o desfecho do item na agenda da Câmara
    (desfecho_item). Códigos: os de desfecho_item, mais "veto"."""
    d = (_na_camara(decisoes, relato) if casa == "camara" else _no_senado(sigla, decisoes)) if decisoes else relato
    if d and sigla in _FEMININAS:   # "PEC 26/2026: Aprovada, vai ao Senado"
        d = [d[0], re.sub(r"^(Aprovad|Rejeitad|Retirad|Adiad|Não votad)o\b", r"\1a", d[1])]
    return d


def _na_camara(decisoes, relato):
    if relato and relato[1].startswith("Aprovado"):   # o relato da sessão traz o destino
        return relato
    res = {}
    for e in decisoes:
        if e.get("res") in ("aprovado", "rejeitado", "mantido", "retirado"):
            res.setdefault(e.get("tipo"), []).append(e["res"])
    verbo = lambda t: res[t][-1].capitalize()
    if "turno2" in res:
        return [res["turno2"][-1], f"{verbo('turno2')} em segundo turno"]
    if "emendas_senado" in res:   # votadas em blocos: um aprovado e outro rejeitado
        r = set(res["emendas_senado"])
        return ["aprovado", "Mudanças do Senado aprovadas em parte"] if len(r) > 1 else [min(r), f"Mudanças do Senado {min(r)[:-1]}as"]
    if "texto" in res:
        return [res["texto"][-1], verbo("texto")]
    if "texto_base" in res and res["texto_base"][-1] == "aprovado" and "redacao" not in res:
        # projeto do Senado aprovado sem mudança vai à sanção sem redação final: não dá para dizer que faltou votar destaque
        parou = relato and relato[1] == "Votação não concluída"
        return ["passo", "Texto-base aprovado, votação não concluída"] if parou else ["aprovado", "Texto-base aprovado"]
    if "texto_base" in res:
        return [res["texto_base"][-1], verbo("texto_base")]
    if "turno1" in res:
        return [res["turno1"][-1], f"{verbo('turno1')} em primeiro turno"]
    if "parecer" in res:
        return [res["parecer"][-1], f"Parecer {res['parecer'][-1]}"]
    if "redacao" in res:   # o texto foi votado numa passagem anterior, e esta terminou a votação
        return [res["redacao"][-1], verbo("redacao")]
    if relato:
        return relato
    for t, nome, g in _PASSOS:
        if t in res:
            if t == "destaque":
                return ["passo", "Destaque votado" if len(res[t]) == 1 else "Destaques votados"]
            return ["passo", f"{nome} {res[t][-1][:-1]}{g}"]
    return None


def _no_senado(sigla, decisoes):
    votadas = [e for e in decisoes if e.get("res") in ("aprovado", "rejeitado")]
    # o requerimento votado depois do texto não é o desfecho
    fim = next((e for e in reversed(votadas) if not _DO_PASSO.search(e.get("texto") or "")), None) or (votadas or decisoes)[-1]
    destino = next((e["destino"] for e in reversed(decisoes[decisoes.index(fim):]) if e.get("destino")), None)
    res, t, vai = fim.get("res"), fim.get("texto") or "", destino_item(destino)
    if sigla == "VET" and res in ("aprovado", "rejeitado"):
        # na sessão conjunta, "aprovado" é o veto mantido, e o destino é o da parte derrubada. Vai a voto o veto inteiro ou só alguns
        # trechos (os dispositivos), ditos no resultado ou no objeto da deliberação
        objeto = next((x for x in reversed(fim.get("linhas") or []) if x.startswith("Objeto da deliberação")), "")
        trecho = re.search(r"\bdispositivo(s?)\b", f"{t} {objeto}", re.I)
        onde = trecho and ("nos trechos votados" if trecho[1] else "no trecho votado")
        if res == "aprovado":
            return ["veto", "Veto mantido em parte" if destino or re.search(r"rejeitad", t, re.I) else f"Veto mantido {onde}" if onde else "Veto mantido"]
        return ["veto", f"Veto derrubado {onde}, que {'vão' if trecho[1] else 'vai'} à promulgação" if onde else "Veto derrubado, vai à promulgação"]
    if vai:   # a matéria só segue adiante depois de aprovada, ainda que a última decisão tenha sido rejeitar uma emenda
        return ["aprovado", f"Aprovado, {vai}"]
    if res in ("aprovado", "rejeitado"):
        verbo = res.capitalize()
        if _DO_PASSO.search(t):
            urg = re.search(r"urg[êe]ncia", " ".join([t] + (fim.get("linhas") or [])), re.I)
            return ["passo", f"Urgência {res[:-1]}a" if urg else f"Requerimento {res}"]
        if re.search(r"\bindica[çc][ãa]o\b", t, re.I):
            return [res, f"Indicação {res[:-1]}a"]
        if res == "rejeitado" and re.search(r"\b(?:Substitutivo|Emendas?) da C[âa]mara\b", t, re.I):
            return [res, "Mudanças da Câmara rejeitadas"]
        if res == "rejeitado" and re.match(r"Rejeitadas? as? emendas?", t, re.I):
            return ["passo", "Emenda rejeitada"]
        turno = re.search(r"\b(primeiro|segundo) turno", t, re.I)
        if turno:
            return [res, f"{verbo} em {turno[1].lower()} turno"]
        return [res, "Texto-base aprovado" if res == "aprovado" and _D_RESSALVA.search(t) else verbo]
    return {"retirado": ["adiado", "Retirado de pauta"], "adiado": ["adiado", "Adiado"], "nao_concluida": ["adiado", "Votação não concluída"]}.get(res)


# Nome por extenso na descrição → sigla da Câmara. Decreto legislativo e resolução de antes de 2019 têm outra sigla (PDC, PRC).
_D_NOMES = (("Projeto de Lei Complementar", "PLP"), ("Projeto de Lei de Conversão", "PLV"), ("Projeto de Lei do Congresso Nacional", "PLN"),
            ("Projeto de Lei", "PL"), ("Proposta de Emenda à Constituição", "PEC"), ("Projeto de Decreto Legislativo", "PDL"),
            ("Medida Provisória", "MPV"), ("Projeto de Resolução", "PRC"))
_D_CITA = re.compile(r"(" + "|".join(re.escape(n) for n, _ in _D_NOMES) + r")\s+n[º°o.]*\s*([\d.]+),?\s+de\s+(\d{4})"
                     r"|\b(PLP|PLN|PL|PEC|PDL|MPV)\s+(?:n[º°o.]*\s*)?([\d.]+)(?:/|,? de )(\d{4})", re.I)


_APENSADA = re.compile(r"para [oa] ([A-Z]{2,3} \d+/\d{4}), [ao]{1,2} qual esta proposição está apensada|Apense-se [àa]\(ao\)s? ([A-Z]{2,3})[ -](\d+/\d{4})")


def apensada_a(despacho):
    """Com qual proposição esta tramita, quando o despacho da Câmara diz: "Apense-se à(ao) PL-1016/2023" → "PL 1016/2023"."""
    m = _APENSADA.search(despacho or "")
    return m and (m[1] or f"{m[2]} {m[3]}")


def proposicao_citada(descricao):
    """A primeira proposição que a descrição cita pelo nome ("ao Projeto de Lei nº 5.072, de 2026", "para o PL 562/2026",
    "da PEC 26, de 2026"), como (tipo, número, ano), ou None."""
    m = _D_CITA.search(descricao or "")
    if not m:
        return None
    if m.group(1):
        nome = m.group(1).lower()
        tipo = next(s for n, s in _D_NOMES if n.lower() == nome)
        num, ano = m.group(2), int(m.group(3))
    else:
        tipo, num, ano = m.group(4).upper(), m.group(5), int(m.group(6))
    if ano < 2019 and tipo in ("PDL", "PRC"):
        tipo = "PDC" if tipo == "PDL" else tipo
    try:
        return tipo, int(num.replace(".", "")), ano
    except ValueError:
        return None


# Senado e Congresso: o serviço de resultado do Plenário manda o texto oficial do que se decidiu, em linhas como
# "Resultado da matéria: Aprovado o projeto.", "Objeto da deliberação: ...", "Votação nominal: Sim: 72 ..." e o destino
# ("A matéria vai à sanção."). A regra tira desse texto a frase do desfecho e o destino; o texto inteiro vai junto.
_S_DESFECHO = re.compile(r"^Resultado da mat[ée]ria:\s*(.+)$", re.I)
_S_RESULTADO = re.compile(r"^Resultado:\s*(.+)$", re.I)
_S_DESTINO = re.compile(r"^(A mat[ée]ria (?:vai|retorna|volta|segue)\b.*|As? (?:mat[ée]rias?|propostas?|projetos?) (?:vão|vai|retornam?)\b.*|"
                        r"O Projeto .* vai à .*|A Proposta .* vai à .*|"
                        r"(?:O veto|Os vetos|O dispositivo|Os dispositivos|As partes?) (?:\w+ )?(?:rejeitad\w+ |derrubad\w+ )?(?:vai|vão) à .*)$", re.I)
# resultado de passo que não é a decisão sobre o texto: requerimento, redação final, destaque mantido
_S_PASSO = re.compile(r"requerimento|reda[çc][ãa]o final|^fica(m)? mantid|^mantid", re.I)


def linhas_resultado(texto):
    """O texto oficial do resultado em linhas, sem linhas vazias e com o placar junto da linha "Votação nominal"."""
    linhas = [re.sub(r"\s+", " ", x).strip() for x in (texto or "").replace("\r", "").split("\n")]
    linhas = [x for x in linhas if x]
    saida = []
    for x in linhas:
        if saida and saida[-1].startswith("Votação nominal") and re.match(r"^(Sim|Não|Abstenção|Presidente|Total|Obstrução):", x):
            saida[-1] = (saida[-1].rstrip(":") + (": " if saida[-1].endswith(":") or saida[-1] == "Votação nominal" else "; ") + x).replace(":: ", ": ")
        else:
            saida.append(x)
    return saida


def desfecho_senado(texto, indicador=None, sessao_conjunta=False):
    """(frase do desfecho, resultado, destino) a partir do texto oficial do resultado no Senado ou no Congresso.

    A frase é a última linha "Resultado da matéria" (a votação em dois turnos e a que se repete depois de um pedido de
    verificação deixam o desfecho por último); na sessão conjunta, que decide Câmara e Senado em separado, são todas
    elas. Sem essa linha, vale a última linha "Resultado". resultado: aprovado, rejeitado, retirado, nao_concluida ou
    None. O destino é a linha que diz para onde a matéria vai, quando há.
    """
    linhas = []
    for x in linhas_resultado(texto):   # "Resultado da matéria:" sozinho na linha: o texto vem na linha seguinte
        if linhas and re.match(r"^Resultado(?: da mat[ée]ria)?:$", linhas[-1]):
            linhas[-1] += " " + x
        else:
            linhas.append(x)
    frases = [m.group(1).strip() for m in (_S_DESFECHO.match(x) for x in linhas) if m]
    if frases and not sessao_conjunta:   # a redação final ou o requerimento que vêm depois não são o desfecho
        frases = [x for x in frases if not _S_PASSO.search(x)] or frases
    if frases:
        frase = " ".join(frases) if sessao_conjunta else frases[-1]
    else:
        # sem "Resultado da matéria": a última decisão sobre o texto (aprovado ou rejeitado), e não o requerimento, a
        # redação final ou o destaque que vêm depois dela; sem nenhuma, a última linha "Resultado"
        res_l = [m.group(1).strip() for m in (_S_RESULTADO.match(x) for x in linhas) if m]
        texto_l = [x for x in res_l if re.match(r"(aprovad|rejeitad)", x, re.I) and not _S_PASSO.search(x)]
        frase = (texto_l or res_l or [None])[-1]
    destino = next((x for x in linhas if _S_DESTINO.match(x)), None)
    f = (frase or "").lower()
    # sessão conjunta que vota na Câmara e depois no Senado: "Em votação na Câmara dos Deputados. Aprovado. ..."
    etapas = re.findall(r"em votação (?:na|no) [^.]+\.\s*(aprovad|rejeitad|mantid)", f)
    if indicador == "R" or f.startswith("retirad"):
        res = "retirado"
    elif indicador == "C":
        res = "nao_concluida"
    elif etapas:
        res = "rejeitado" if any(e == "rejeitad" for e in etapas) else "aprovado"
    elif f.startswith(("aprovad", "mantid")) or "definitivamente adotado" in f:
        res = "aprovado"
    elif f.startswith(("rejeitad", "derrubad")):
        res = "rejeitado"
    elif "adiad" in f or "deixa de ser apreciada" in f:
        res = "adiado"
    elif "sessão de discussão" in f:
        res = "discussao"
    elif "prejudicad" in f:
        res = "prejudicado"
    else:
        res = None
    return frase, res, destino
