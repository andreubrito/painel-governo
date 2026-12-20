"""Registro das fontes e dos serviços usados, com a data do teste de cada um.

Regra do repositório: nenhum endereço de serviço é escrito de memória. Cada
endereço abaixo foi lido na documentação oficial e testado na data indicada.
Documentação: Câmara em https://dadosabertos.camara.leg.br/swagger/api.html
(especificação em /api/v2/api-docs); Senado e Congresso em
https://legis.senado.leg.br/dadosabertos/v3/api-docs.
"""

CAMARA_API = "https://dadosabertos.camara.leg.br/api/v2"
CAMARA_ARQ = "https://dadosabertos.camara.leg.br/arquivos"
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
            ("Comissões permanentes e membros", "/api/v2/orgaos?codTipoOrgao=2, /api/v2/orgaos/{id}/membros", TESTADO_EM),
            ("Eventos e pauta", "/api/v2/eventos, /api/v2/eventos/{id}/pauta", TESTADO_EM),
            ("Tramitação", "/api/v2/proposicoes/{id}/tramitacoes", TESTADO_EM),
            ("Nome dos órgãos citados na tramitação", "/api/v2/orgaos?id=, /api/v2/orgaos?sigla=", "2026-12-01"),
            ("Lista oficial das situações de proposição (base da regra de fase)", "/api/v2/referencias/proposicoes/codSituacao", "2026-12-01"),
            ("Proposições com tramitação no período (rotina rápida)", "/api/v2/proposicoes?dataInicio=&dataFim=", "2026-11-30"),
            ("Votações do dia", "/api/v2/votacoes, /api/v2/votacoes/{id}/votos, /orientacoes", TESTADO_EM),
            ("Arquivos anuais", "/arquivos/{votacoes,votacoesVotos,votacoesOrientacoes,votacoesProposicoes,proposicoes,proposicoesAutores}/csv/{conjunto}-{ano}.csv", TESTADO_EM),
            ("Cadastro de deputados", "/arquivos/deputados/csv/deputados.csv", TESTADO_EM),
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
            ("Colegiados e composição", "/dadosabertos/comissao/lista/colegiados, /dadosabertos/comissao/{codigo}", TESTADO_EM),
            ("Votos nominais", "/dadosabertos/votacao?dataInicio=&dataFim=", TESTADO_EM),
            ("Orientação de bancada", "/dadosabertos/plenario/votacao/orientacaoBancada/{inicio}/{fim}", TESTADO_EM),
            ("Agenda do Plenário", "/dadosabertos/plenario/agenda/mes/{data}", TESTADO_EM),
            ("Agenda das comissões", "/dadosabertos/comissao/agenda/{inicio}/{fim}", TESTADO_EM),
            ("Processos legislativos", "/dadosabertos/processo?sigla=&numero=&ano=", TESTADO_EM),
            ("Autoria de senadores", "/dadosabertos/processo?codigoParlamentarAutor={codigo}&tramitouLegislaturaAtual=S", TESTADO_EM),
            ("Resultado do Plenário e das sessões conjuntas, mês a mês (texto oficial do que se decidiu, com e sem votação nominal)",
             "/dadosabertos/plenario/resultado/mes/{AAAAMMDD}", "2026-12-15"),
        ],
        "aviso": "Serviços marcados como DEPRECATED na documentação (materia/*, plenario/lista/votacao, senador/*/votacoes) não são usados.",
    },
    "congresso": {
        "nome": "Congresso Nacional — Dados Abertos (serviço do Senado)",
        "pagina": "https://www.congressonacional.leg.br/",
        "documentacao": "https://legis.senado.leg.br/dadosabertos/v3/api-docs",
        "servicos": [
            ("Medidas provisórias em tramitação", "/dadosabertos/processo?sigla=MPV&tramitando=S", TESTADO_EM),
            ("Prazos vigentes", "/dadosabertos/processo/prazo?dataReferencia=", TESTADO_EM),
            ("Processo por identificador", "/dadosabertos/processo/{idProcesso}", TESTADO_EM),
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
}
