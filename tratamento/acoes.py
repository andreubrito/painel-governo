"""Nome das ações do orçamento e das áreas, para as listas e gráficos das fichas: o curto (`curta`) e o oficial bem escrito (`escrita`).

O nome oficial da ação passa de 100 letras e não cabe numa linha de tabela. Aqui, as ações mais comuns nas emendas de 2023 a 2026
(97% das linhas) ganham um nome de leitura, escrito à mão e conferido com o oficial; as demais ficam com o nome da fonte. O nome oficial
vai junto no arquivo e aparece no CSV. A chave é o começo do nome oficial, sem acento e em maiúsculas.
"""
import re
import unicodedata

from tratamento.acentos import UFS

ACOES = {
    "INCREMENTO TEMPORARIO AO CUSTEIO DOS SERVICOS DE ATENCAO PRIMARIA": "Custeio da atenção primária à saúde",
    "INCREMENTO TEMPORARIO AO CUSTEIO DOS SERVICOS DE ASSISTENCIA HOSPITALAR": "Custeio de hospitais e ambulatórios",
    "TRANSFERENCIAS ESPECIAIS": "Transferência especial, de uso livre",
    "ESTRUTURACAO DA REDE DE SERVICOS E FORTALECIMENTO DA GESTAO DO SISTEMA UNICO DE ASSISTENCIA SOCIAL": "Rede de assistência social",
    "ESTRUTURACAO DA REDE DE SERVICOS DE ATENCAO PRIMARIA": "Equipamentos e obras da atenção primária",
    "ESTRUTURACAO DE UNIDADES DE ATENCAO ESPECIALIZADA": "Equipamentos e obras de hospitais",
    "APOIO A PROJETOS DE DESENVOLVIMENTO SUSTENTAVEL LOCAL INTEGRADO": "Obras e equipamentos de desenvolvimento local",
    "APOIO A POLITICA NACIONAL DE DESENVOLVIMENTO URBANO": "Obras viárias e pavimentação",
    "FOMENTO AO SETOR AGROPECUARIO": "Apoio à agropecuária",
    "APOIO A PROJETOS DE INFRAESTRUTURA TUR": "Infraestrutura turística",
    "APOIO A IMPLANTACAO E MODERNIZACAO DE INFRAESTRUTURA PARA ESPORTE": "Quadras, campos e ginásios",
    "DESENVOLVIMENTO DE ATIVIDADES E APOIO A PROGRAMAS, EVENTOS E PROJETOS DE ESPORTE": "Projetos e eventos de esporte e lazer",
    "PROMOCAO E FOMENTO A CULTURA BRASILEIRA": "Fomento à cultura",
    "PROMOCAO E MARKETING DO TURISMO": "Eventos e promoção do turismo",
    "FOMENTO AS ACOES DE GRADUACAO": "Ensino, pesquisa e extensão em universidades federais",
    "DESENVOLVIMENTO DE POLITICAS DE SEGURANCA PUBLICA": "Segurança pública",
    "REESTRUTURACAO E MODERNIZACAO DAS INSTITUICOES DA REDE FEDERAL": "Obras e equipamentos dos institutos federais",
    "APOIO A EXPANSAO, CONSOLIDACAO, REESTRUTURACAO DAS INSTITUICOES DA REDE FEDERAL": "Obras e equipamentos dos institutos federais",
    "APOIO AO DESENVOLVIMENTO DA EDUCACAO BASICA": "Educação básica",
    "POLICIAMENTO, FISCALIZACAO, ENFRENTAMENTO": "Policiamento da Polícia Rodoviária Federal",
    "REESTRUTURACAO E MODERNIZACAO DAS INSTITUICOES FEDERAIS DE ENSINO SUPERIOR": "Obras e equipamentos das universidades federais",
    "APOIO A CONSOLIDACAO, REESTRUTURACAO E MODERNIZACAO DAS INSTITUICOES FEDERAIS DE ENSINO SUPERIOR": "Obras e equipamentos das universidades federais",
    "FUNCIONAMENTO DE INSTITUICOES FEDERAIS DE ENSINO SUPERIOR": "Funcionamento das universidades federais",
    "APOIO AO FUNCIONAMENTO DAS INSTITUICOES FEDERAIS DE EDUCACAO SUPERIOR": "Funcionamento das universidades federais",
    "ADMINISTRACAO DA UNIDADE": "Administração do órgão",
    "APOIO A INFRAESTRUTURA PARA A EDUCACAO BASICA": "Escolas de educação básica",
    "APOIO E ACOLHIMENTO OBJETIVANDO A REINSERCAO DE USUARIOS": "Acolhimento de dependentes de álcool e drogas",
    "ADEQUACAO DE ATIVOS DE INFRAESTRUTURA DAS ORGANIZACOES MILITARES": "Obras em unidades militares",
    "ESTRUTURACAO E MODERNIZACAO DE UNIDADES DE SAUDE DAS FORCAS ARMADAS": "Hospitais das Forças Armadas",
    "IMPLEMENTACAO DE INFRAESTRUTURA BASICA NOS MUNICIPIOS DA REGIAO DO CALHA NORTE": "Infraestrutura básica do Calha Norte",
    "ESTRUTURACAO PRODUTIVA, PROMOCAO E FORTALECIMENTO DA AGRICULTURA FAMILIAR": "Agricultura familiar",
    "EDUCACAO E TRABALHO NA SAUDE": "Formação e trabalho na saúde",
    "FUNCIONAMENTO DAS INSTITUICOES DA REDE FEDERAL": "Funcionamento dos institutos federais",
    "APOIO AO FUNCIONAMENTO E MODERNIZACAO DAS INSTITUICOES DA REDE FEDERAL": "Funcionamento dos institutos federais",
    "APRESTAMENTO DAS FORCAS": "Manutenção e preparo das Forças Armadas",
    "PESQUISA, DESENVOLVIMENTO E TRANSFERENCIA DE TECNOLOGIAS PARA A AGROPECUARIA": "Pesquisa agropecuária",
    "PROMOCAO E DEFESA DE DIREITOS HUMANOS PARA TODOS": "Direitos humanos",
    "PROMOCAO E DEFESA DOS DIREITOS HUMANOS PARA TODOS": "Direitos humanos",
    "AQUISICAO E DISTRIBUICAO DE ALIMENTOS DA AGRICULTURA FAMILIAR": "Compra de alimentos da agricultura familiar",
    "FOMENTO E FORTALECIMENTO DA ECONOMIA SOLIDARIA": "Economia solidária",
    "PROMOCAO DA IGUALDADE DE DIREITOS E DA AUTONOMIA ECONOMICA DAS MULHERES": "Direitos e autonomia das mulheres",
    "APOIO A ENTIDADES DE ENSINO SUPERIOR NAO FEDERAIS": "Universidades estaduais e comunitárias",
    "IMPLEMENTACAO DA AGENDA NACIONAL DE PROTECAO, DEFESA, BEM-ESTAR E DIREITOS ANIMAIS": "Proteção e bem-estar animal",
    "APOIO A AQUISICAO DE VEICULOS PARA O TRANSPORTE ESCOLAR": "Ônibus escolares, Caminho da Escola",
    "PREVENCAO E REPRESSAO AO TRAFICO ILICITO DE DROGAS": "Repressão ao tráfico e a crimes federais",
    "PESQUISA, DESENVOLVIMENTO TECNOLOGICO E INOVACAO EM SAUDE": "Pesquisa e inovação em saúde",
    "PRESERVACAO DO PATRIMONIO CULTURAL": "Patrimônio cultural",
    "ASSISTENCIA MEDICA QUALIFICADA E GRATUITA": "Rede Sarah de hospitais",
    "DEMOCRATIZACAO DO ACESSO A JUSTICA": "Acesso à Justiça",
    "PROMOCAO E APOIO AO DESENVOLVIMENTO DO FUTEBOL": "Futebol e direitos do torcedor",
    "PROMOCAO DO DESENVOLVIMENTO DE MICRO E PEQUENAS EMPRESAS": "Micro e pequenas empresas",
    "FORTALECIMENTO DO SISTEMA NACIONAL DE VIGILANCIA EM SAUDE": "Vigilância em saúde",
    "REDUCAO DA DEMANDA DE DROGAS": "Redução da demanda de drogas",
    "PROMOCAO E DEFESA DOS DIREITOS DAS PESSOAS LGBT": "Direitos das pessoas LGBTQIA+",
    "APOIO A INICIATIVAS E PROJETOS DE INCLUSAO DIGITAL": "Inclusão digital",
    "APOIO A PROJETOS E OBRAS DE REABILITACAO, DE ACESSIBILIDADE": "Reabilitação e acessibilidade urbana",
    "APOIO AO DESENVOLVIMENTO TERRITORIAL SUSTENTAVEL": "Infraestrutura rural",
    "APOIO A PROJETOS E EVENTOS DE EDUCACAO, DIVULGACAO E POPULARIZACAO DA CIENCIA": "Divulgação científica",
    "PROMOCAO E DESENVOLVIMENTO DO PARADESPORTO": "Paradesporto",
    "QUALIFICACAO SOCIAL E PROFISSIONAL": "Qualificação profissional",
    "REESTRUTURACAO E MODERNIZACAO DOS HOSPITAIS UNIVERSITARIOS": "Hospitais universitários federais",
    "FUNCIONAMENTO E GESTAO DE INSTITUICOES HOSPITALARES FEDERAIS DE ENSINO": "Hospitais universitários federais",
    "APOIO A IMPLEMENTACAO E MODERNIZACAO DE ESPACOS E EQUIPAMENTOS CULTURAIS": "Espaços culturais",
    "IMPLANTACAO, INSTALACAO E AMPLIACAO DE ESPACOS E EQUIPAMENTOS CULTURAIS": "Espaços culturais",
    "ASSISTENCIA TECNICA E EXTENSAO RURAL": "Assistência técnica rural",
    "APOIO A PRODUCAO HAB": "Habitação popular",
    "APOIO A AGRICULTURA URBANA": "Agricultura urbana",
    "SUBVENCAO ECONOMICA DESTINADA A AMPLIACAO DO ACESSO AO FINANCIAMENTO HABITACIONAL": "Subsídio à casa própria",
    "APOIO A REALIZACAO DE ESTUDOS, PROJETOS E OBRAS DOS ENTES FEDERADOS PARA CONTENCAO": "Contenção de cheias e erosões",
    "PROMOCAO, PROTECAO E RECUPERACAO DA SAUDE INDIGENA": "Saúde indígena",
    "MULTIPLO": "Ação não informada na fonte",
    # as que ficam em "Outros encargos especiais" no orçamento dos ministérios (área Governo). As quatro do óleo diesel são medidas
    # provisórias seguidas para o mesmo fim
    "SUBVENCAO ECONOMICA AOS PRODUTORES E IMPORTADORES DE OLEO DIESEL": "Subvenção ao óleo diesel",
    "SUBVENCAO ECONOMICA A PRODUCAO E A IMPORTACAO DE OLEO DIESEL": "Subvenção ao óleo diesel",
    "SUBVENCAO ECONOMICA A COMERCIALIZACAO DE OLEO DIESEL": "Subvenção ao óleo diesel",
    "SUBVENCAO ECONOMICA A IMPORTACAO DE OLEO DIESEL": "Subvenção ao óleo diesel",
    "SUBVENCAO ECONOMICA A PRODUCAO E A IMPORTACAO DE COMBUSTIVEIS DERIVADOS": "Subvenção a outros derivados de petróleo",
    "SUBVENCAO ECONOMICA AOS PRODUTORES E AS COOPERATIVAS DE PRODUTORES DE BIOCOMBUSTIVEIS": "Subvenção a biocombustíveis",
    "SUBVENCAO ECONOMICA A IMPORTACAO DE GAS LIQUEFEITO": "Subvenção ao gás de cozinha",
    "SUBVENCAO ECONOMICA AOS PRODUTORES INDEPENDENTES DE CANA": "Subvenção a produtores de cana do Nordeste",
    "INTEGRALIZACAO DE COTAS PELA UNIAO EM FUNDO PRIVADO COM O OBJETIVO DE CUSTEAR E GERIR POUPANCA": "Pé-de-Meia, a poupança do ensino médio",
    "INTEGRALIZACAO DE COTAS PELA UNIAO EM FUNDO PRIVADO COM O OBJETIVO DE APOIAR A RECUPERACAO DE INFRAESTRUTURA": "Fundo de reconstrução após desastres climáticos",
    "APOIO FINANCEIRO REEMBOLSAVEL MEDIANTE CONCESSAO DE EMPRESTIMO A EMPRESAS PRESTADORAS DE SERVICOS AEREOS": "Empréstimos a empresas aéreas",
    "COBERTURA DE DESPESAS DE ADMINISTRACAO E DE DESPESAS OPERACIONAIS DO FUNDO NACIONAL DE DESENVOLVIMENTO CIENTIFICO": "Administração do fundo de ciência e tecnologia",
    "PARTICIPACAO DA UNIAO EM PROJETOS DE CONCESSOES RODOVIARIAS": "Aportes em concessões de rodovias",
    "PARTICIPACAO DA UNIAO EM PROJETOS DE CONCESSOES FERROVIARIAS": "Aportes em concessões de ferrovias",
}

# a "função" do orçamento; quatro nomes mudam para o que a pessoa entende
AREAS = {"Encargos especiais": "Uso livre", "Desporto e lazer": "Esporte", "Comércio e serviços": "Comércio e turismo", "Defesa nacional": "Defesa"}


def _chave(s):
    return unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().upper().strip()


def sem_acento(s):
    return _chave(s).lower()


def curta(oficial):
    """Nome curto da ação, ou None quando não há."""
    c = _chave(oficial)
    return next((v for k, v in ACOES.items() if c.startswith(k)), None)


def area(nome):
    return AREAS.get(nome, nome)


# --- o nome oficial, que a fonte manda em maiúsculas e sem acento, escrito como se deve: "Apoio à implantação do Cinturão das Águas do Ceará"

# palavras que a lista de acentos, tirada das ementas, não conhece
_FALTAM = {"ferrea": "férrea", "cinturao": "cinturão", "litoranea": "litorânea", "precarios": "precários", "fitoterapicos": "fitoterápicos", "aquaviaria": "aquaviária",
           "artesaos": "artesãos", "botanica": "botânica", "aerodromo": "aeródromo", "endemicas": "endêmicas", "bioindustria": "bioindústria", "agroindustria": "agroindústria",
           "taquarembo": "taquarembó", "pecem": "Pecém", "antartica": "Antártica", "oceanografico": "oceanográfico", "climatologico": "climatológico", "genomica": "genômica",
           "atomica": "atômica", "preparatoria": "preparatória", "pelotoes": "pelotões", "armazens": "armazéns", "prontidao": "prontidão",
           "plurietnicos": "pluriétnicos", "colegios": "colégios"}
# nome próprio e sigla, na forma certa. A chave é como a palavra chega, em minúsculas
_PROPRIOS = {x.lower(): x for x in (
    "União|Distrito Federal|Brasil|Argentina|Uruguai|Guiana Francesa|Amazônia Azul|Nordeste|Calha Norte|Sul-Fronteira|Rio São Francisco|Jaguaribe|Apodi|Eixo Norte|Rio Doce|"
    "Marinha do Brasil|Exército Brasileiro|Exército|Aeronáutica|Polícia Federal|Ministério da Saúde|Ministério da Defesa|Museu Nacional|Fundação Oswaldo Cruz|"
    "Instituto Tecnológico de Aeronáutica|Instituto Nacional de Pesquisa do Pantanal|Instituto de Pesquisas do Jardim Botânico|Instituto de Pesquisas do Jardim|Jardim Botânico|Escola de Sargentos|"
    "Centro de Tecnologias Estratégicas do Nordeste|Conselho Nacional dos Direitos Humanos|Fundo Nacional de Habitação de Interesse Social|Auxílio Brasil|"
    "Projeto Rondon|João do Pulo|Forças no Esporte|Periferia Viva|Acredita no Primeiro Passo|Casas da Mulher Brasileira|Jogos Olímpicos e Paraolímpicos Rio 2016|"
    "Agreste Potiguar|Sertão Alagoano|Nordeste Setentrional|Eixo Leste|Reta Tabajara|São Caetano|Copa do Mundo Fifa|Fundação Getulio Vargas|União Internacional|União Postal Universal|Fiocruz|G20|Brics|Vertente Litorânea|Forças Armadas|Caminho da Escola|Bolsa Verde|Antes que Aconteça|Soldado Cidadão|Novo PAC|LGBTQIA+|IGD-PAB|Cinturão das Águas|Lago de Três Marias|Arroio Taquarembó|Oiticica|Atalaia|Capuaba|Mestre Álvaro|Oitizeiro|Montividel|"
    "Porto Camargo|Suape|Igarapeba|Panelas|Gatos|ITA|INCA|INTO|AGU|PRF|BPC|RMV|CNDH|MCTI|INPP|PAB|IGD|Codevasf|Embrapa|Ceagesp|Cetene|Profesp|PJP|Sisfron|PESE|Sine|Sinapir|"
    "Suasa|Sisan|Sinpdec|Softex|PD&I|CT-Infra|CT-Verde Amarelo").split("|")}
_PROPRIOS |= {"doença de chagas": "doença de Chagas", "piranhas-acu": "Piranhas-Açu", "adutora do agreste": "Adutora do Agreste", "barragem de fundao": "barragem de Fundão",
              "adutora da fe": "Adutora da Fé", "stf - aço": "STF, ACO", "g24 (mf)": "G24 (MF)", "suas autarquias": "suas autarquias", "(suas)": "(Suas)", "igd - pab": "IGD-PAB", "cardiologia-inc": "cardiologia - INC",
              "acesso a cariranha": "acesso a Carinhanha", "panelas ii": "Panelas II", "mestre alvaro": "Mestre Álvaro", "rio tietê": "rio Tietê",
              "constantes no pan": "constantes no PAN", "como pais": "como país", "enfrentamento ao racismo e à": "enfrentamento ao racismo e a", "educação à distância": "educação a distância"}
ESTADOS = ("Acre|Alagoas|Amapá|Amazonas|Bahia|Ceará|Espírito Santo|Goiás|Maranhão|Mato Grosso do Sul|Mato Grosso|Minas Gerais|Pará|Paraíba|Paraná|Pernambuco|Piauí|Rio de Janeiro|"
           "Rio Grande do Norte|Rio Grande do Sul|Rondônia|Roraima|Santa Catarina|São Paulo|Sergipe|Tocantins").split("|")
_PROPRIOS |= {x.lower(): x for x in ESTADOS}
_NOMES = re.compile(r"(?<![\w&-])(?:" + "|".join(re.escape(x) for x in sorted(_PROPRIOS, key=len, reverse=True)) + r")(?![\w&-])", re.I)
# obra com endereço no nome: é onde a cidade aparece
_OBRA = re.compile(r"\b(?:trecho rodoviário|travessia|contorno|anel rodoviário|trevo|acesso rodoviário|linha férrea|ramal|ponte|barragem|aeroporto|aeródromo|hospital|edifício-sede|porto)\b", re.I)
_NAO_CIDADE = {"fronteira", "porto", "central", "saude"}   # também são nome de cidade, mas aqui são a palavra comum
_UF = "|".join(x.lower() for x in sorted(UFS))
_RODOVIA = re.compile(rf"\b(?:br|ef|{_UF})-(?=\d)|\bbrs?(?= \d|-\d)")
_SIGLA_UF = re.compile(rf"(?:(?<=/)|(?<= - ))(?:{_UF})(?=$|[\s),(])|(?<=\s)(?:{_UF})(?=/(?:{_UF})\b)|(?<=\()(?:{_UF}|mre|mma|mpa|mdic|mapa|mjsp|mj|md|mf|mec|mtur|mtpa|mc)(?=\)$)")
# sigla de entidade no fim do nome: "- onu", "- abnt", "- panaftosa"
_SIGLA_NO_FIM = re.compile(r"(?<= - )[a-z]{3,9}(?=$| \([a-zA-Z]+\)$)")
# o "a" depois destas palavras pede crase antes de palavra feminina ("apoio à cultura"); depois de verbo, "para", "com" e "contra" é só artigo
_REGE = re.compile(r"(?:apoio|fomento|junto|fortalecimento ao|atenção|acesso|combate|enfrentamento|contribuição|incentivo|assistência|auxílios?|riscos|adaptação|integração|proteção|"
                   r"voltad[oa]s?|relacionad[oa]s?|destinad[oa]s?|referentes?|desenvolvimento territorial sustentável)$", re.I)
_ARTIGO = re.compile(r"(?:para|com|contra|sobre|entre|apoiar|objetivando|promover|garantir|assegurar|ampliar|e/ou|forma|partir)$", re.I)
_FEMININA = re.compile(r"(?:\w*(?:ção|são|gestão|gem|dade|ência|ância|ária|ória|eza|ura|ística|ótica)|água|saúde|terra|defesa|pesquisa|melhoria|energia|família|justiça|segurança|política|tecnologia|mudança|"
                       r"violência|criminalidade|cidadania|união)$", re.I)
_FEMININAS = re.compile(r"(?:\w*(?:ções|sões|gens|dades|ências|âncias|árias|urgências|iniciativas|mulheres|famílias|políticas|pesquisas|tecnologias|mudanças))$", re.I)


def _crase(s):
    out, rege = [], False
    pal = s.split(" ")
    for i, p in enumerate(pal):
        limpa, prox = p.strip(",.;:()"), re.sub(r"[,.;:()…]|-.*", "", pal[i + 1]) if i + 1 < len(pal) else ""
        if rege and limpa == "a" and _FEMININA.match(prox):
            p = "à"
        elif rege and limpa == "as" and _FEMININAS.match(prox):
            p = "às"
        if _REGE.match(limpa):
            rege = True
        elif _ARTIGO.match(limpa):
            rege = False
        out.append(p)
    return " ".join(out)


def escrita(s, cidades=None):
    """O nome oficial da ação, já com acento e em minúsculas, com crase, nome próprio, sigla e rodovia na forma certa. `cidades` é {nome sem acento e
    em minúsculas: nome}, e só vale nos nomes de obra, porque Central, Natal e Saúde também são cidades."""
    if not s:
        return s
    s = re.sub(r"[^\W\d_]+", lambda m: _FALTAM.get(m.group().lower(), m.group()), s).replace("br?s-", "brs ")
    s = re.sub(r"(?<=[a-zà-ú]{4})\((?=\w{2})", " (", s)
    s = re.sub(r"\blei n\.? ?(?=\d)", "Lei nº ", s)
    s = _crase(s)
    if cidades and _OBRA.search(s):
        s = _cidades(s, cidades)
    s = _NOMES.sub(lambda m: _PROPRIOS[m.group().lower()], s)
    s = _SIGLA_NO_FIM.sub(lambda m: m.group().upper() if len(m.group()) == 3 or re.search(r"[^aeiou]{3}|[^aeiou]{2}$|^[^aeiou]+$", m.group()) else m.group().capitalize(), s)
    s = _RODOVIA.sub(lambda m: "BRs" if m.group() == "brs" else m.group().upper(), _SIGLA_UF.sub(lambda m: m.group().upper(), s))
    return s[:1].upper() + s[1:]


def _cidades(s, cidades):
    """Põe o nome certo da cidade onde ele aparece, do mais comprido para o mais curto."""
    pal = re.split(r"([^\w'-]+)", s)   # palavra, separador, palavra…
    i, out = 0, []
    while i < len(pal):
        for k in (9, 7, 5, 3, 1):   # até cinco palavras: "Santa Maria do Pará"
            trecho = pal[i:i + k]
            if len(trecho) == k and i > 0 and all(x == " " for x in trecho[1::2]):
                c = cidades.get(sem_acento(" ".join(trecho[::2])))
                if c and (k > 1 or sem_acento(trecho[0]) not in _NAO_CIDADE):
                    out.append(c)
                    i += k
                    break
        else:
            out.append(pal[i])
            i += 1
    return "".join(out)
