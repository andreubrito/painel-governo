"""Nome curto das ações do orçamento e das áreas, para as listas e gráficos das fichas.

O nome oficial da ação passa de 100 letras e não cabe numa linha de tabela. Aqui, as ações mais comuns nas emendas de 2023 a 2026
(97% das linhas) ganham um nome de leitura, escrito à mão e conferido com o oficial; as demais ficam com o nome da fonte. O nome oficial
vai junto no arquivo e aparece no CSV. A chave é o começo do nome oficial, sem acento e em maiúsculas.
"""
import unicodedata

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
}

# a "função" do orçamento; quatro nomes mudam para o que a pessoa entende
AREAS = {"Encargos especiais": "Uso livre", "Desporto e lazer": "Esporte", "Comércio e serviços": "Comércio e turismo", "Defesa nacional": "Defesa"}


def _chave(s):
    return unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().upper().strip()


def curta(oficial):
    """Nome curto da ação, ou None quando não há."""
    c = _chave(oficial)
    return next((v for k, v in ACOES.items() if c.startswith(k)), None)


def area(nome):
    return AREAS.get(nome, nome)
