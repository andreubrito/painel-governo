"""Registro das fontes e dos serviços usados, com a data do teste de cada um.

Regra do repositório: nenhum endereço de serviço é escrito de memória. Cada
endereço abaixo foi lido na documentação oficial e testado na data indicada.
Documentação: Câmara em https://dadosabertos.camara.leg.br/swagger/api.html
(especificação em /api/v2/api-docs); Senado e Congresso em
https://legis.senado.leg.br/dadosabertos/v3/api-docs.
"""

CAMARA_API = "https://dadosabertos.camara.leg.br/api/v2"
CAMARA_ARQ = "https://dadosabertos.camara.leg.br/arquivos"
CAMARA_WS = "https://www.camara.leg.br/SitCamaraWS"
SENADO_API = "https://legis.senado.leg.br/dadosabertos"

TESTADO_EM = "2026-11-26"

FONTES = {
    "camara": {
        "nome": "Câmara dos Deputados — Dados Abertos",
        "pagina": "https://dadosabertos.camara.leg.br/",
        "documentacao": "https://dadosabertos.camara.leg.br/swagger/api.html",
        "servicos": [
            ("Deputados em exercício", "/api/v2/deputados", TESTADO_EM),
            ("Histórico do deputado", "/api/v2/deputados/{id}/historico", TESTADO_EM),
            ("Partidos e líderes", "/api/v2/partidos, /api/v2/partidos/{id}", TESTADO_EM),
            ("Blocos e federações", "/api/v2/blocos, /api/v2/blocos/{id}/partidos", TESTADO_EM),
            ("Líderes da legislatura", "/api/v2/legislaturas/{id}/lideres", TESTADO_EM),
            ("Mesa Diretora (presidente, vices e secretários)", "/api/v2/orgaos/4/membros?dataInicio=", "2026-12-27"),
            ("Comissões permanentes e membros", "/api/v2/orgaos?codTipoOrgao=2, /api/v2/orgaos/{id}/membros", TESTADO_EM),
            ("Eventos e pauta", "/api/v2/eventos, /api/v2/eventos/{id}/pauta", TESTADO_EM),
            ("Tramitação", "/api/v2/proposicoes/{id}/tramitacoes", TESTADO_EM),
            ("Nome dos órgãos citados na tramitação", "/api/v2/orgaos?id=, /api/v2/orgaos?sigla=", "2026-12-01"),
            ("Lista oficial das situações de proposição (base da regra de fase)", "/api/v2/referencias/proposicoes/codSituacao", "2026-12-01"),
            ("Proposições com tramitação no período (rotina rápida)", "/api/v2/proposicoes?dataInicio=&dataFim=", "2026-11-30"),
            ("Proposição de antes dos arquivos anuais que tem página no site, com os autores, e a busca pelo número",
             "/api/v2/proposicoes/{id}, /api/v2/proposicoes/{id}/autores, /api/v2/proposicoes?siglaTipo=&ano=&numero=", "2026-12-24"),
            ("Votações do dia", "/api/v2/votacoes, /api/v2/votacoes/{id}/votos, /orientacoes", TESTADO_EM),
            ("Arquivos anuais", "/arquivos/{votacoes,votacoesVotos,votacoesOrientacoes,votacoesProposicoes,proposicoes,proposicoesAutores}/csv/{conjunto}-{ano}.csv", TESTADO_EM),
            ("Cadastro de deputados", "/arquivos/deputados/csv/deputados.csv", TESTADO_EM),
            ("Tema de cada proposição, dado pelo Centro de Documentação e Informação da Câmara",
             "/arquivos/proposicoesTemas/csv/proposicoesTemas-{ano}.csv, /api/v2/proposicoes/{id}/temas", "2026-12-29"),
            ("Pedidos de convocação de ministro, com quem assinou e em que situação estão (tipo \"Requerimento de Convocação de Ministro de Estado\")",
             "/arquivos/{proposicoes,proposicoesAutores}/csv/{conjunto}-{ano}.csv", "2026-12-29"),
            ("Número anterior da proposição que a Câmara renumerou (dados abertos do Legislativo, documentado em "
             "www2.camara.leg.br/transparencia/dados-abertos/dados-abertos-legislativo/webservices)", "/SitCamaraWS/Proposicoes.asmx/ObterProposicaoPorID?IdProp=", "2026-12-24"),
        ],
    },
    "senado": {
        "nome": "Senado Federal — Dados Abertos Legislativos",
        "pagina": "https://www12.senado.leg.br/dados-abertos",
        "documentacao": "https://legis.senado.leg.br/dadosabertos/v3/api-docs",
        "servicos": [
            ("Senadores em exercício", "/dadosabertos/senador/lista/atual", TESTADO_EM),
            ("Senadores das três últimas legislaturas, com os períodos de exercício (autores de emendas)", "/dadosabertos/senador/lista/legislatura/{inicio}/{fim}", "2026-12-15"),
            ("Filiações, mandatos e comissões do senador", "/dadosabertos/senador/{codigo}/filiacoes, /mandatos, /comissoes", TESTADO_EM),
            ("Blocos parlamentares", "/dadosabertos/composicao/lista/blocos", TESTADO_EM),
            ("Lideranças vigentes", "/dadosabertos/composicao/lideranca?vigente=S", TESTADO_EM),
            ("Mesa do Senado (presidente, vices e secretários)", "/dadosabertos/composicao/mesaSF", "2026-12-27"),
            ("Colegiados e composição", "/dadosabertos/comissao/lista/colegiados, /dadosabertos/comissao/{codigo}", TESTADO_EM),
            ("Votos nominais", "/dadosabertos/votacao?dataInicio=&dataFim=", TESTADO_EM),
            ("Orientação de bancada", "/dadosabertos/plenario/votacao/orientacaoBancada/{inicio}/{fim}", TESTADO_EM),
            ("Agenda do Plenário", "/dadosabertos/plenario/agenda/mes/{data}", TESTADO_EM),
            ("Agenda das comissões", "/dadosabertos/comissao/agenda/{inicio}/{fim}", TESTADO_EM),
            ("Processos legislativos", "/dadosabertos/processo?sigla=&numero=&ano=", TESTADO_EM),
            ("Situação, lei gerada e nome de uso das proposições no Senado, por tipo e ano", "/dadosabertos/processo?sigla={PL, PLP, PEC, PDL ou PRS}&ano=", "2026-12-24"),
            ("Quem apresentou a proposição que veio da outra Casa, e os outros números dela", "/dadosabertos/processo/{idProcesso}", "2026-12-24"),
            ("Autoria de senadores", "/dadosabertos/processo?codigoParlamentarAutor={codigo}&tramitouLegislaturaAtual=S", TESTADO_EM),
            ("Resultado do Plenário e das sessões conjuntas, mês a mês (texto oficial do que se decidiu, com e sem votação nominal)",
             "/dadosabertos/plenario/resultado/mes/{AAAAMMDD}", "2026-12-15"),
            ("Mensagens da Presidência com indicação de autoridade e o que o Senado decidiu", "/dadosabertos/processo?sigla=MSF&ano=", "2026-12-29"),
            ("Requerimentos que convocam ministro", "/dadosabertos/processo?sigla={REQ ou RQS}&ano=", "2026-12-29"),
        ],
        "aviso": "Serviços marcados como DEPRECATED na documentação (materia/*, plenario/lista/votacao, senador/*/votacoes) não são usados.",
    },
    "congresso": {
        "nome": "Congresso Nacional — Dados Abertos (serviço do Senado)",
        "pagina": "https://www.congressonacional.leg.br/",
        "documentacao": "https://legis.senado.leg.br/dadosabertos/v3/api-docs",
        "servicos": [
            ("Medidas provisórias em tramitação", "/dadosabertos/processo?sigla=MPV&tramitando=S", TESTADO_EM),
            ("Medidas provisórias e projetos de lei do Congresso por ano, com o desfecho", "/dadosabertos/processo?sigla={MPV ou PLN}&ano=", "2026-12-23"),
            ("Projetos de lei da Presidência, com o desfecho", "/dadosabertos/processo?sigla={PL, PLP ou PEC}&autor=Presidência da República", "2026-12-23"),
            ("Prazos vigentes", "/dadosabertos/processo/prazo?dataReferencia=", TESTADO_EM),
            ("Processo por identificador", "/dadosabertos/processo/{idProcesso}", TESTADO_EM),
            ("Projetos antigos citados por prazo ou veto, com os outros números de cada um e quem apresentou",
             "/dadosabertos/processo?sigla=&numero=&ano=, /dadosabertos/processo/{idProcesso}", "2026-12-24"),
            ("Vetos totais de cada ano e como cada um terminou", "/dadosabertos/materia/vetos/{ano}, /dadosabertos/processo?sigla=VET&ano=", "2026-12-24"),
            ("Vetos em tramitação", "/dadosabertos/materia/vetos/aposrcn", TESTADO_EM),
            ("Situação de cada veto que saiu da lista (confirma deliberado ou prejudicado antes de aceitar uma queda grande)",
             "/dadosabertos/processo?sigla=VET&numero=&ano=", "2026-12-20"),
            ("Agenda do Congresso", "/dadosabertos/plenario/agenda/cn/{inicio}/{fim}", TESTADO_EM),
            ("Processos de autoria da Presidência", "/dadosabertos/processo?autor=Presidência da República&tramitando=S", TESTADO_EM),
        ],
    },
    "discursos": {
        "nome": "Discursos dos parlamentares — Câmara e Senado",
        "pagina": "https://dadosabertos.camara.leg.br/",
        "documentacao": "https://dadosabertos.camara.leg.br/swagger/api.html e https://legis.senado.leg.br/dadosabertos/v3/api-docs",
        "servicos": [
            ("Discursos do deputado (sumário, fase, tipo, transcrição, endereço do Diário)",
             "/api/v2/deputados/{id}/discursos?dataInicio=&dataFim=&ordenarPor=dataHoraInicio&ordem=ASC", "2026-12-07"),
            ("Pronunciamentos do senador (resumo, indexação, endereço do texto; no máximo um ano por consulta)",
             "/dadosabertos/senador/{codigo}/discursos?dataInicio=AAAAMMDD&dataFim=AAAAMMDD", "2026-12-07"),
        ],
        "aviso": "Guarda o registro oficial de cada discurso desde 01/02/2023, sem o texto inteiro. A primeira coleta se espalha por várias rotinas.",
    },
    "emendas": {
        "nome": "Portal da Transparência (CGU) — Emendas parlamentares",
        "pagina": "https://portaldatransparencia.gov.br/emendas",
        "documentacao": "https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares",
        "servicos": [
            ("Arquivo único das emendas (seis tabelas: emendas, por favorecido, convênios, parcerias e planos de trabalho)",
             "https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares/UNICO", "2026-12-15"),
        ],
        "aviso": "O Portal refaz o arquivo uma vez por dia; a rotina baixa só quando ele muda. Valores em reais correntes. A API do Portal pede chave e não é usada.",
    },
    "tse": {
        "nome": "Tribunal Superior Eleitoral — resultados oficiais de 2026",
        "pagina": "https://resultados.tse.jus.br/",
        "documentacao": "importados/simuladores_governo_2027/coalizoes/scripts/03_baixar_tse_eleitos.py",
        "servicos": [
            ("Eleitos de 2026 (composição de 2027)", "pacote dos simuladores, etapa 12 (dados/proc/camara_2027.csv e senado_2027.csv)", "2026-11-23"),
        ],
        "aviso": "Só contexto de ficha e composição eleita. Nenhum conteúdo eleitoral além do resultado oficial.",
    },
    "municipios": {
        "nome": "IBGE — municípios, população e PIB",
        "pagina": "https://www.ibge.gov.br/cidades-e-estados",
        "documentacao": "https://servicodados.ibge.gov.br/api/docs/localidades e https://servicodados.ibge.gov.br/api/docs/agregados?versao=3",
        "servicos": [
            ("Municípios, estados e regiões", "https://servicodados.ibge.gov.br/api/v1/localidades/municipios?view=nivelado", "2026-12-22"),
            ("População estimada do ano (tabela 6579)", "https://servicodados.ibge.gov.br/api/v3/agregados/6579/periodos/-1/variaveis/9324", "2026-12-22"),
            ("Censo 2022: população, área e densidade (tabela 4714)", "https://servicodados.ibge.gov.br/api/v3/agregados/4714/periodos/-1/variaveis/93|6318|614", "2026-12-22"),
            ("Produto interno bruto dos municípios (tabela 5938)", "https://servicodados.ibge.gov.br/api/v3/agregados/5938/periodos/-1/variaveis/37|497", "2026-12-22"),
            ("Código do município no TSE e no IBGE", "https://cdn.tse.jus.br/estatistica/sead/odsele/municipio_tse_ibge/municipio_tse_ibge.zip", "2026-12-22"),
        ],
        "aviso": "O IBGE troca essas tabelas uma vez por ano; o painel consulta de novo a cada sete dias. O PIB sai com cerca de três anos de atraso.",
    },
    "mapas": {
        "nome": "IBGE — contorno dos municípios e dos estados",
        "pagina": "https://www.ibge.gov.br/geociencias/organizacao-do-territorio/malhas-territoriais.html",
        "documentacao": "https://servicodados.ibge.gov.br/api/docs/malhas?versao=3",
        "servicos": [
            ("Malha dos municípios de cada estado", "https://servicodados.ibge.gov.br/api/v3/malhas/estados/{código}?intrarregiao=municipio&formato=application/vnd.geo+json", "2026-12-23"),
            ("Malha dos estados", "https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR?intrarregiao=UF&formato=application/vnd.geo+json", "2026-12-23"),
        ],
        "aviso": "A malha do serviço é a de 2022 e não traz Boa Esperança do Norte (MT), instalado em 2025. Ilhas oceânicas ficam fora do quadro, menos Fernando de Noronha.",
    },
    "carta": {
        "nome": "IBGE — base cartográfica: rodovias, águas, áreas urbanas e sedes dos municípios",
        "pagina": "https://www.ibge.gov.br/geociencias/cartas-e-mapas/bases-cartograficas-continuas/15759-brasil.html",
        "documentacao": "https://geoservicos.ibge.gov.br/geoserver/ows?service=WFS&version=2.0.0&request=GetCapabilities",
        "servicos": [
            ("Base contínua 1:250.000 de 2025: rodovias pavimentadas, massas de água, áreas densamente edificadas e sedes",
             "https://geoservicos.ibge.gov.br/geoserver/ows?service=WFS&version=2.0.0&request=GetFeature&typeNames=CCAR:BC250_2025_{camada}&outputFormat=application/json", "2026-12-24"),
            ("Base contínua 1:1.000.000: países vizinhos", "https://geoservicos.ibge.gov.br/geoserver/ows?service=WFS&version=2.0.0&request=GetFeature&typeNames=CCAR:BCIM_Pais_A&outputFormat=application/json", "2026-12-24"),
        ],
        "aviso": "Serve só para o mapa das fichas de cidade e de estado. Rio estreito e estrada de terra não aparecem.",
    },
    "perfil": {
        "nome": "IBGE, Atlas do Desenvolvimento Humano, Inep, Ministério da Saúde e Tesouro Nacional — perfil dos municípios e dos estados",
        "pagina": "https://cidades.ibge.gov.br/",
        "documentacao": "https://servicodados.ibge.gov.br/api/docs/agregados?versao=3, https://servicodados.ibge.gov.br/api/docs/pesquisas e http://www.ipeadata.gov.br/api/",
        "servicos": [
            ("Censo 2022: idade (tabelas 9514 e 9515), crescimento (4709), alfabetização (9543), ensino superior (10061), renda por pessoa (10295), água (6803), esgoto (6805), lixo (6892), internet (9936) e situação urbana (9923)",
             "https://servicodados.ibge.gov.br/api/v3/agregados/{tabela}/periodos/-1/variaveis/{variáveis}?localidades=N1[all]|N3[all]|N6[all]", "2026-12-24"),
            ("PIB por setor (tabela 5938)", "https://servicodados.ibge.gov.br/api/v3/agregados/5938/periodos/{ano}/variaveis/513|517|6575|525|543", "2026-12-24"),
            ("PIB por habitante dos municípios, Ideb (Inep), nascimentos e óbitos infantis (Ministério da Saúde) e receitas das prefeituras (Siconfi, do Tesouro Nacional), como publicados pelo IBGE",
             "https://servicodados.ibge.gov.br/api/v1/pesquisas/-/indicadores/{indicadores}/resultados/{localidades}", "2026-12-24"),
            ("IDHM do Atlas do Desenvolvimento Humano (PNUD, Ipea e Fundação João Pinheiro), como publicado pelo IBGE: municípios até 2010 e estados até 2021",
             "https://servicodados.ibge.gov.br/api/v1/pesquisas/-/indicadores/329756|30255/resultados/{localidades}", "2026-12-24"),
            ("Partes do IDHM dos municípios e série dos estados e do Brasil até 2024, no Ipeadata", "https://www.ipeadata.gov.br/api/odata4/ValoresSerie(SERCODIGO='ADH_IDHM_E')", "2026-12-24"),
        ],
        "aviso": "O IDH por município só existe para os anos de Censo com cálculo publicado: 1991, 2000 e 2010. Para os estados, sai todo ano: até 2024 no Ipeadata e até 2021 no IBGE, que vale quando o Ipeadata não responde. O painel consulta de novo a cada 30 dias.",
    },
    "empenhos": {
        "nome": "Portal da Transparência (CGU) — Empenhos e pagamentos de emendas",
        "pagina": "https://portaldatransparencia.gov.br/emendas",
        "documentacao": "https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares-documentos",
        "servicos": [
            ("Documentos de despesa das emendas, com o município de aplicação (um arquivo por ano)",
             "https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares-documentos/{AAAA}", "2026-12-22"),
        ],
        "aviso": "O arquivo não desconta anulação de empenho: a soma por município fica um pouco acima do empenhado do ano no arquivo das emendas. Pessoa física não aparece pelo nome.",
    },
    "transferencias": {
        "nome": "Portal da Transparência (CGU) — Recursos transferidos",
        "pagina": "https://portaldatransparencia.gov.br/transferencias",
        "documentacao": "https://portaldatransparencia.gov.br/download-de-dados/transferencias",
        "servicos": [
            ("Pagamentos do mês a estados, municípios e entidades (um arquivo por mês)",
             "https://dadosabertos-download.cgu.gov.br/PortalDaTransparencia/saida/transferencias/{AAAAMM}_Transferencias.zip", "2026-12-22"),
        ],
        "aviso": "Valores pagos, em reais correntes, desde janeiro de 2023. O mês corrente entra parcial. Benefícios pagos direto às pessoas, como o Bolsa Família, não estão neste arquivo.",
    },
    "eleicoes": {
        "nome": "Tribunal Superior Eleitoral — eleitos de 2024 e votos de 2026 por município",
        "pagina": "https://dadosabertos.tse.jus.br/",
        "documentacao": "https://dadosabertos.tse.jus.br/dataset/candidatos-2024 e https://dadosabertos.tse.jus.br/dataset/resultados-2026",
        "servicos": [
            ("Candidatos de 2024 e das eleições suplementares (prefeito, vice e vereadores eleitos)",
             "https://cdn.tse.jus.br/estatistica/sead/odsele/consulta_cand/consulta_cand_2024.zip", "2026-12-22"),
            ("Votos dos candidatos a prefeito e a vereador em 2024",
             "https://cdn.tse.jus.br/estatistica/sead/odsele/votacao_candidato_munzona/votacao_candidato_munzona_2024.zip", "2026-12-23"),
            ("Foto da candidatura de 2024 de prefeitos e vereadores (licença Creative Commons Atribuição)",
             "https://cdn.tse.jus.br/estatistica/sead/eleicoes/eleicoes2024/fotos/foto_cand2024_{UF}_div.zip", "2026-12-23"),
            ("Foto da candidatura de 2026 de governadores e deputados (licença Creative Commons Atribuição)",
             "https://cdn.tse.jus.br/estatistica/sead/eleicoes/eleicoes2026/fotos/foto_cand2026_{UF}_div.zip", "2026-12-23"),
            ("Votos por candidato, município e zona em 2026",
             "https://cdn.tse.jus.br/estatistica/sead/odsele/votacao_candidato_munzona/votacao_candidato_munzona_2026.zip", "2026-12-22"),
        ],
        "aviso": "O arquivo diz quem foi eleito, não quem está no cargo hoje: renúncia, morte, cassação e afastamento não aparecem.",
    },
    "historico": {
        "nome": "Tribunal Superior Eleitoral — prefeitos eleitos desde 2004 e 2º turno para presidente desde 2002, por município",
        "pagina": "https://dadosabertos.tse.jus.br/",
        "documentacao": "https://dadosabertos.tse.jus.br/dataset/?groups=resultados e https://dadosabertos.tse.jus.br/dataset/?groups=candidatos",
        "servicos": [
            ("Votos por candidato, município e zona: prefeito de 2004 a 2020 e presidente de 2002 a 2022",
             "https://cdn.tse.jus.br/estatistica/sead/odsele/votacao_candidato_munzona/votacao_candidato_munzona_{AAAA}.zip", "2026-12-26"),
            ("Candidaturas de 2004 a 2024", "https://cdn.tse.jus.br/estatistica/sead/odsele/consulta_cand/consulta_cand_{AAAA}.zip", "2026-12-26"),
            ("Quem disse concorrer à reeleição em 2020 e 2024", "https://cdn.tse.jus.br/estatistica/sead/odsele/consulta_cand_complementar/consulta_cand_complementar_{AAAA}.zip", "2026-12-26"),
        ],
        "aviso": "O TSE registra quem foi eleito. Quem assumiu no meio do mandato só aparece se disputou a eleição seguinte já como prefeito, pelo que declarou na candidatura. Em 17 eleições de prefeito, de 2008 a 2020, os arquivos não trazem quem se elegeu.",
    },
    "carreiras": {
        "nome": "Tribunal Superior Eleitoral e Câmara dos Deputados — candidaturas e cargos de cada parlamentar",
        "pagina": "https://dadosabertos.tse.jus.br/",
        "documentacao": "https://dadosabertos.tse.jus.br/dataset/?groups=candidatos e https://dadosabertos.camara.leg.br/swagger/api.html",
        "servicos": [
            ("Candidaturas de 1994 a 2026", "https://cdn.tse.jus.br/estatistica/sead/odsele/consulta_cand/consulta_cand_{AAAA}.zip", "2026-12-23"),
            ("Votos de cada candidatura", "https://cdn.tse.jus.br/estatistica/sead/odsele/votacao_candidato_munzona/votacao_candidato_munzona_{AAAA}.zip", "2026-12-23"),
            ("Mandatos anteriores do deputado", "https://dadosabertos.camara.leg.br/api/v2/deputados/{id}/mandatosExternos", "2026-12-23"),
            ("Cargos informados pelo deputado", "https://dadosabertos.camara.leg.br/api/v2/deputados/{id}/ocupacoes", "2026-12-23"),
        ],
        "aviso": "A pessoa é ligada pelo nome civil, pela data de nascimento e pelo título de eleitor, que não fica guardado. Candidatura antiga com outro nome pode faltar. Os cargos fora das eleições são os que o próprio deputado informou à Câmara; o Senado não publica essa lista.",
    },
    "bolsa_familia": {
        "nome": "Ministério do Desenvolvimento e Assistência Social — Bolsa Família",
        "pagina": "https://visdata.mds.gov.br/vis/data3/data-explorer.php",
        "documentacao": "https://visdata.mds.gov.br/vis/data3/data-explorer.php",
        "servicos": [
            ("Famílias, pessoas e valor pago por município e mês", "https://aplicacoes.mds.gov.br/sagi/servicos/misocial?q=*:*&fq=anomes_s:[{AAAA}01 TO {AAAA}12]", "2026-12-22"),
        ],
    },
    "mcmv": {
        "nome": "Ministério das Cidades — Minha Casa, Minha Vida",
        "pagina": "https://www.gov.br/cidades/pt-br/acesso-a-informacao/acoes-e-programas/habitacao/programa-minha-casa-minha-vida/bases-de-dados-do-programa-minha-casa-minha-vida",
        "documentacao": "https://www.gov.br/cidades/pt-br/acesso-a-informacao/acoes-e-programas/habitacao/programa-minha-casa-minha-vida/bases-de-dados-do-programa-minha-casa-minha-vida",
        "servicos": [
            ("Moradias subsidiadas com recurso da União, por empreendimento", "planilha publicada na página (o endereço muda a cada mês)", "2026-12-22"),
            ("Moradias financiadas com recurso do FGTS, por município e ano", "planilha publicada na página (o endereço muda a cada mês)", "2026-12-22"),
        ],
    },
    "mais_medicos": {
        "nome": "Ministério da Saúde — Mais Médicos",
        "pagina": "https://opendatasus.saude.gov.br/dataset/mais-medicos",
        "documentacao": "https://opendatasus.saude.gov.br/dataset/mais-medicos",
        "servicos": [
            ("Vagas ativas e ocupadas por município", "https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/MaisMedicos/csv/ppf_mais_medicos.csv.zip", "2026-12-22"),
        ],
    },
    "novo_pac": {
        "nome": "Transferegov.br — Novo PAC Seleções",
        "pagina": "https://www.gov.br/transferegov/pt-br",
        "documentacao": "https://api-publica.transferegov.gestao.gov.br/discricionarias/openapi.json",
        "servicos": [
            ("Propostas selecionadas no Novo PAC Seleções", "/discricionarias/propostas-selecao-pac?situacao_proposta_selecao_pac=SELECIONADA", "2026-12-22"),
            ("Município de quem propôs", "/discricionarias/proponentes", "2026-12-22"),
            ("Programa e órgão", "/discricionarias/todos-programas", "2026-12-22"),
        ],
        "aviso": "Só o Novo PAC Seleções, em que a prefeitura ou o estado inscreve a proposta. As obras escolhidas direto pelo governo federal não têm lista aberta por município e não entram. A lista é relida uma vez por semana.",
    },
    "cauc": {
        "nome": "Tesouro Nacional — CAUC, requisitos fiscais dos estados e municípios",
        "pagina": "https://www.gov.br/tesouronacional/pt-br/estados-e-municipios/cauc",
        "documentacao": "https://www.tesourotransparente.gov.br/ckan/dataset/cauc",
        "servicos": [
            ("Ficha do conjunto, com o endereço e a hora dos arquivos do dia", "https://www.tesourotransparente.gov.br/ckan/api/3/action/package_show?id=cauc", "2026-12-29"),
            ("Situação dos estados e do Distrito Federal", "CSV do conjunto, trocado todo dia útil", "2026-12-29"),
            ("Situação dos municípios", "CSV do conjunto, trocado todo dia útil", "2026-12-29"),
        ],
        "aviso": "O painel mostra os requisitos que o serviço não conseguiu comprovar no dia, para o CNPJ principal do estado ou da prefeitura. A consulta não substitui o extrato oficial, e o que falta pode ser comprovado por documento, direto ao órgão que repassa.",
    },
    "orcamento": {
        "nome": "Ministério do Planejamento e Orçamento — orçamento federal (Siop)",
        "pagina": "https://www1.siop.planejamento.gov.br/siopdoc/doku.php/acesso_publico:dados_abertos",
        "documentacao": "https://www1.siop.planejamento.gov.br/siopdoc/doku.php/acesso_publico:dados_abertos_loa",
        "servicos": [
            ("Despesa do orçamento de cada ano por órgão, unidade, programa e ação", "https://www1.siop.planejamento.gov.br/downloads/rdf/loa{ano}.parquet", "2026-12-29"),
            ("Código para conferir se o arquivo veio íntegro", "https://www1.siop.planejamento.gov.br/downloads/rdf/loa{ano}.sha256", "2026-12-29"),
        ],
        "aviso": "Vale a divisão da lei do orçamento. O Portal da Transparência soma em alguns ministérios repasses e empréstimos que a lei põe em outros órgãos, e por isso mostra valores maiores para Fazenda, Meio Ambiente, Integração e outros. O pago é o do ano, sem os restos a pagar.",
    },
    "ministerios": {
        "nome": "Siorg — cadastro dos órgãos do governo federal",
        "pagina": "https://siorg.gov.br/",
        "documentacao": "https://api.siorg.economia.gov.br/",
        "servicos": [
            ("Órgãos e entidades do Executivo federal, com a sigla e o órgão a que cada um está ligado",
             "https://estruturaorganizacional.dados.gov.br/doc/orgao-entidade/resumida?codigoPoder=1&codigoEsfera=1", "2026-12-29"),
        ],
        "aviso": "Entra como pasta o que responde direto à Presidência da República, sem a Vice-Presidência e os dois gabinetes de assessoria do Presidente.",
    },
    "titulares": {
        "nome": "Controladoria-Geral da União — e-Agendas, quem está à frente de cada ministério",
        "pagina": "https://eagendas.cgu.gov.br/",
        "documentacao": "https://www.gov.br/cgu/pt-br/assuntos/transparencia-publica/e-agendas",
        "servicos": [
            ("Busca pública de autoridades: nome, cargo e data em que assumiu", "https://eagendas.cgu.gov.br/v/pesquisa", "2026-12-29"),
        ],
        "aviso": "Daqui saem o nome, o cargo e a data da posse; as reuniões vêm do arquivo mensal, na fonte seguinte. O serviço não tem a Advocacia-Geral da União; o titular dela, e os ministros já anunciados que ainda não assumiram, vêm de notícia oficial, com o endereço e a data na página.",
    },
    "agendas": {
        "nome": "Controladoria-Geral da União — e-Agendas, reuniões dos ministros com deputados e senadores",
        "pagina": "https://www.gov.br/cgu/pt-br/acesso-a-informacao/dados-abertos/arquivos/agenda-de-autoridades",
        "documentacao": "https://www.gov.br/cgu/pt-br/assuntos/transparencia-publica/e-agendas",
        "servicos": [
            ("Compromissos públicos das autoridades federais, um arquivo por mês", "https://dadosabertos-download.cgu.gov.br/dados_e-agendas/dados_e-agendas.zip", "2026-12-29"),
        ],
        "aviso": "A CGU refaz o arquivo uma vez por mês, com os compromissos até o mês anterior. Do que cada ministro registrou, o painel guarda só reunião e audiência que cita deputado federal ou senador, e deles só o nome, o cargo e o órgão. Dos demais participantes não guarda nada, e o CPF, que vem mascarado, não é lido.",
    },
    "viagens": {
        "nome": "Portal da Transparência — viagens a serviço dos ministros",
        "pagina": "https://portaldatransparencia.gov.br/download-de-dados/viagens",
        "documentacao": "https://www.portaldatransparencia.gov.br/pagina-interna/603364-dicion%C3%A1rio-de-dados-viagens-a-Servi%C3%A7o-Pagamentos",
        "servicos": [
            ("Viagens a serviço pagas pela União, um arquivo por ano", "https://portaldatransparencia.gov.br/download-de-dados/viagens/{ano}", "2026-12-29"),
        ],
        "aviso": "Entra quem viajou na função de ministro (CNE-0001). O arquivo é refeito toda semana, e as viagens mais novas demoram uns dias a entrar. Em parte delas não há passagem paga, e o arquivo não diz como o ministro viajou.",
    },
    "manchetes": {
        "nome": "Agência Câmara, Agência Senado, Agência Gov, Agência Brasil e Advocacia-Geral da União — notícias oficiais",
        "pagina": "https://www.camara.leg.br/noticias",
        "documentacao": "https://www.camara.leg.br/noticias/rss",
        "servicos": [
            ("Lista das notícias da Agência Câmara e a página de cada uma, com a ligação para a ficha do projeto", "https://www.camara.leg.br/noticias/ultimas?pagina=", "2026-12-29"),
            ("Lista das notícias da Agência Senado e a página de cada uma, com as proposições e as etiquetas da agência", "https://www12.senado.leg.br/noticias/ultimas/{página}", "2026-12-29"),
            ("Últimas da Agência Gov, com o ministério de onde cada uma veio", "https://agenciagov.ebc.com.br/RSS", "2026-12-29"),
            ("Últimas da Agência Brasil, por editoria", "https://agenciabrasil.ebc.com.br/rss/{editoria}/feed.xml", "2026-12-29"),
            ("Notícias da Advocacia-Geral da União que citam o Supremo, com as leis de que cada uma trata", "https://www.gov.br/agu/pt-br/search_rss?SearchableText=STF", "2026-12-30"),
        ],
        "aviso": "As quatro agências autorizam a reprodução com o crédito. O painel mostra só o título, a data e a hora, com o link; o texto não é guardado. A lista vai até um ano atrás na Câmara e no Senado; as outras duas só publicam as mais novas, e contam desde 29/12/2026. A Advocacia-Geral da União publica sob licença Creative Commons Atribuição-SemDerivações 3.0, e a busca dela traz as quinze mais novas.",
    },
    "supremo": {
        "nome": "Senado Federal — base de legislação, com as decisões do Supremo publicadas no Diário Oficial",
        "pagina": "https://legis.senado.leg.br/norma",
        "documentacao": "https://legis.senado.leg.br/dadosabertos/v3/api-docs",
        "servicos": [
            ("Lista das ações julgadas em cada ano, por tipo", "https://legis.senado.leg.br/dadosabertos/legislacao/lista?tipo=ADI&ano={ano}", "2026-12-30"),
            ("Cada decisão, com a data, o Diário Oficial, a norma, o artigo, o efeito e a nota", "https://legis.senado.leg.br/dadosabertos/legislacao/{código}", "2026-12-30"),
            ("O nome de uso e a ementa da norma julgada", "https://legis.senado.leg.br/dadosabertos/legislacao/{código da norma}", "2026-12-30"),
            ("A situação dos projetos que respondem aos prazos dados pelo Supremo", "https://legis.senado.leg.br/dadosabertos/processo?sigla={sigla}&numero={número}&ano={ano}", "2026-12-30"),
        ],
        "aviso": "O Supremo não deixa programas lerem as páginas dele, e a base do Senado registra o que sai no Diário Oficial da União. Ela não traz ações declaratórias de constitucionalidade, liminares de um só ministro nem o que ainda vai a julgamento, e pode faltar decisão.",
    },
    "publicacoes": {
        "nome": "Portais dos ministérios no gov.br e Biblioteca da Funag — publicações",
        "pagina": "https://www.gov.br/pt-br/orgaos-do-governo",
        "documentacao": "https://www.gov.br/robots.txt",
        "servicos": [
            ("Busca de arquivos no portal de cada ministério, em RSS", "https://www.gov.br/{ministério}/pt-br/search_rss?portal_type=File&sort_on=created", "2026-12-30"),
            ("A mesma busca nos portais já na versão nova do gov.br, em JSON", "https://www.gov.br/{ministério}/++api++/pt-br/@search?portal_type=File", "2026-12-30"),
            ("O arquivo PDF, de que se leem a primeira página, a data e o número de páginas", "https://www.gov.br/{ministério}/pt-br/{arquivo}/@@display-file/file", "2026-12-30"),
            ("Livros da Fundação Alexandre de Gusmão, ligada ao Itamaraty", "https://funag.gov.br/biblioteca-nova/produto/1-{número}", "2026-12-30"),
        ],
        "aviso": "Os portais publicam sob licença Creative Commons Atribuição-SemDerivações 3.0. A escolha do que é publicação é do painel, por regra fixa. O portal do Itamaraty não permite leitura automática: as publicações dele vêm da Funag. O Ministério da Segurança Pública ainda não tem portal: as dele estão no da Justiça.",
    },
    "prefeitos_tse": {
        "nome": "Tribunal Superior Eleitoral — prefeitos eleitos, suplementares e registros de partido",
        "pagina": "https://dadosabertos.tse.jus.br/",
        "documentacao": "https://dadosabertos.tse.jus.br/dataset/candidatos-2024",
        "servicos": [
            ("Prefeitos e vices eleitos, com as eleições suplementares", "https://cdn.tse.jus.br/estatistica/sead/odsele/consulta_cand/consulta_cand_2024.zip", "2026-12-22"),
            ("Prefeitos que concorreram a outro cargo em 2026", "https://cdn.tse.jus.br/estatistica/sead/odsele/consulta_cand/consulta_cand_2026.zip", "2026-12-22"),
            ("Dirigentes dos partidos, com os postos já encerrados (partido atual do prefeito)", "https://cdn.tse.jus.br/estatistica/sead/odsele/orgao_partidario/orgao_partidario.zip", "2026-12-24"),
            ("Contas anuais dos partidos: contribuições de filiados (partido atual do prefeito)", "https://cdn.tse.jus.br/estatistica/sead/odsele/prestacao_contas_anual_partidaria/prestacao_contas_anual_partidaria_2026.zip", "2026-12-24"),
        ],
        "aviso": "O TSE diz quem foi eleito, não quem está no cargo. O partido atual vem da lista de filiados, na cópia livre mais nova da Base dos Dados, e, depois dela, de posto de direção no partido, contribuição de filiado ou candidatura em 2026.",
    },
    "cadsuas": {
        "nome": "CadSUAS (MDS) — prefeito informado por cada prefeitura",
        "pagina": "https://aplicacoes.mds.gov.br/cadsuas/visualizarConsultaExterna.html",
        "documentacao": "https://aplicacoes.mds.gov.br/cadsuas/visualizarConsultaExterna.html",
        "servicos": [
            ("Prefeituras de cada estado", "https://aplicacoes.mds.gov.br/cadsuas/pesquisarConsultaExterna.html", "2026-12-22"),
            ("Dados gerenciais da prefeitura, com o mandato do prefeito", "https://aplicacoes.mds.gov.br/cadsuas/visualizarEntidadeConsultaExterna.html", "2026-12-22"),
        ],
        "aviso": "Quem preenche é a prefeitura, e a troca recente demora a aparecer. A rotina refaz um sétimo do país por dia.",
    },
    "digisus": {
        "nome": "DigiSUS Gestor (Ministério da Saúde) — prefeito no relatório de gestão da saúde",
        "pagina": "https://digisusgmp.saude.gov.br/v1.5/transparencia/downloads",
        "documentacao": "https://digisusgmp.saude.gov.br/v1.5/perguntas-frequentes",
        "servicos": [
            ("Documentos de cada município", "https://digisusgmp.saude.gov.br/v1.5/transparencia/downloads/list", "2026-12-22"),
            ("Relatório quadrimestral ou anual, em PDF", "https://digisusgmp.saude.gov.br/storage/relatorio/", "2026-12-22"),
        ],
        "aviso": "O nome vem do cadastro do Siops na data do relatório, que sai a cada quatro meses. Metade das trocas demora a aparecer nele. A rotina passa pelo país em duas semanas.",
    },
    "diarios_municipais": {
        "nome": "Diários oficiais dos municípios — quem assina como prefeito",
        "pagina": "https://www.diariomunicipal.com.br/",
        "documentacao": "https://dados.ciga.sc.gov.br/dataset/",
        "servicos": [
            ("Última edição do diário de 16 associações de municípios", "https://www.diariomunicipal.com.br/{associação}/", "2026-12-22"),
            ("Dados abertos do diário dos municípios de Santa Catarina", "https://dados.ciga.sc.gov.br/api/3/action/package_show?id=domsc-publicacoes-de-{MM}-{AAAA}", "2026-12-22"),
        ],
        "aviso": "Cobre os municípios que publicam nesses diários. Só o nome de quem assina, o cargo e a data são guardados.",
    },
    "noticias_prefeitos": {
        "nome": "Projeto GDELT — manchetes sobre prefeitos",
        "pagina": "https://www.gdeltproject.org/",
        "documentacao": "https://blog.gdeltproject.org/announcing-the-gdelt-article-list-rss-feed/",
        "servicos": [
            ("Lista de matérias publicadas, por minuto", "https://data.gdeltproject.org/gdeltv3/gal/{AAAAMMDDHHMM}00.gal.json.gz", "2026-12-22"),
        ],
        "aviso": "A manchete avisa de uma troca e põe o nome em dúvida até outra fonte confirmar; ela não troca o nome de ninguém. A imprensa de cidade pequena aparece pouco.",
    },
    "sites_prefeituras": {
        "nome": "Sites oficiais das prefeituras",
        "pagina": "https://www.gov.br/pt-br",
        "documentacao": "https://www.gov.br/governodigital/pt-br/legislacao/gov-br",
        "servicos": [
            ("Nome que o site mostra como prefeito", "https://www.{município}.{uf}.gov.br/", "2026-12-22"),
        ],
        "aviso": "Um lote por dia. Site que recusa acesso automático fica de fora. Menos da metade mostra o nome ao lado do cargo.",
    },
}
