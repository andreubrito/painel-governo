"""Confere as regras fixas de leitura da tela Hoje, da Pauta e da carteira de proposições (recortes/leitura.py).

Uso: python testes/conferir_leitura.py [--recortes dados/recortes]
Sai com código 1 se alguma regra der leitura diferente da esperada.

Duas conferências:
1. As regras (também as de "O que se votou": o tipo de cada decisão da Câmara, a proposição citada na descrição e o
   desfecho que o Senado e o Congresso escrevem; textos reais de 2023 a 2026, lidos em 15/12/2026), com textos reais das fontes (agenda e tramitação da Câmara, situação de matérias e prazos do Senado e do
   Congresso; amostra de 01/12/2026).
   Também a fase de cada proposição (projeto e medida provisória), a situação que acompanha a fase e o nome dos órgãos;
   e, nas votações nominais, o que foi a voto, os votos necessários, o resultado do destaque e o nome das bancadas.
   No histórico do parlamentar, o cargo que já acabou e o informado duas vezes; na autoria, quem propõe e quem só apoia.
2. Se a pasta de recortes existir, o resultado no recorte de Hoje: nada cancelado ou adiado na pauta do dia e da semana,
   nenhum prazo resolvido ou repetido na lista de alerta, andamentos em ordem de peso. E, na carteira do Executivo, só
   fases conhecidas, nenhuma retirada ou encerrada contada como em andamento e toda MP em tramitação na lista de prazos.
   Em cada ficha de parlamentar, o histórico sem cargo atual para quem exerce o mandato e sem duas candidaturas no mesmo ano.
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from recortes.leitura import (EM_ANDAMENTO, ESTADOS, ORDEM_NIVEL, VETO_TOTAL, andamento_camara, andamento_senado, deliberacao_camara,  # noqa: E402
                              desfecho_item, desfecho_passagem, desfecho_senado, estado_evento, fase_da_mp, fase_do_projeto, fora_da_agenda,
                              data_da_norma, movimento_mandato, nome_bancada, nome_orgao, norma_curta, passagens, prazo_resolvido, proposicao_citada, resultado_do_veto, sem_repeticao, situacao_da_fase, tipo_votacao, ultima_saida, votos_necessarios)
from coleta.camara import numeros_antigos  # noqa: E402
from recortes.municipios import nome_no_historico  # noqa: E402
from recortes.regiao import _folga, meio  # noqa: E402
from recortes.trajetoria import _cargos, com_saida  # noqa: E402
from tratamento.autoria import Autoria, separa_apoio  # noqa: E402
from tratamento.modelo import SIM_VENCEU, _resultado_camara, chave_busca, chave_no_texto, partido  # noqa: E402

# situação do evento como a Casa manda → estado
EVENTOS = [
    ("Convocada", "marcada"), ("Agendada", "marcada"), (None, "marcada"), ("", "marcada"),
    ("Em Andamento", "andamento"), ("Suspensa", "andamento"),
    ("Encerrada", "encerrada"), ("Encerrada (Final)", "encerrada"), ("Encerrada (Termo)", "encerrada"), ("Realizada", "encerrada"),
    ("Adiada", "adiada"),
    ("Cancelada", "cancelada"), ("Sessão não realizada", "cancelada"),
]

# (registro do histórico do deputado na Câmara, sexo no cadastro) → frase na ficha, nas bancadas e na capa
MANDATOS = [
    ("Entrada - Posse de Eleito Titular - Posse na Sessão Preparatória", "M", "Tomou posse"),
    ("DIVERSO - Convocação Eleito ou Suplente", "F", "Foi convocada para assumir a vaga"),
    ("DIVERSO - Convocação Eleito ou Suplente - Aguardando Convocação de Suplente", "F", None),
    ("DIVERSO - Convocação Eleito ou Suplente - Aguardando Convocação de Suplente / DIVERSO - Convocação Eleito ou Suplente", "M", "Foi convocado para assumir a vaga"),
    ("Entrada - Reassunção / DIVERSO - Alteração na Situação - Efetivação (Ato da Presidência)", "F", "Reassumiu o mandato e foi efetivada como titular"),
    ("DIVERSO - Decisão da Mesa - Afastamento de titular  por Recontagem de Votos", "M", "Deixou a vaga, por recontagem dos votos"),
    ("Saída - Afastamento sem prazo determinado - Secretário de Estado", "F", "Tirou licença para ser secretária de Estado"),
    ("Saída - Afastamento sem prazo determinado - Afastamento de Suplente (automático)", "M", "Deixou a vaga, com a volta do titular"),
    ("Saída - Afastamento definitivo - Um motivo novo", "M", "Saiu do exercício (Um motivo novo)"),
    ("Nome no início da legislatura / Partido no início da legislatura", "M", None),
    ("Alteração de partido", "M", None), ("Of. s/n/2023", "M", None), ("Retirada caixa alta pelo padrão", "M", None), ("", None, None), (None, None, None),
]

# (situação e períodos em exercício, cargos que o deputado informou à Câmara) → o que a ficha mostra; o fim é None para quem segue no cargo e
# 0 quando não se sabe (registros de 24/12/2026)
CARGOS = [
    # voltou à Câmara em abril de 2026: o cargo acabou aí, embora a Câmara não informe a saída
    ({"situacao": "Exercício", "exercicio": [["2023-02-01", "2025-03-10"], ["2026-04-06", None]]},
     [["Ministra de Estado", "Secretaria das Relações Institucionais", "DF", 2025, None], ["Ministra Chefe da Casa Civil", "Presidência da República", "DF", 2011, 2011]], [2026, 2011]),
    # reassumiu por dois dias para votar e voltou ao ministério
    ({"situacao": "Exercício", "exercicio": [["2023-02-01", "2023-09-13"], ["2024-02-01", "2024-02-02"], ["2026-04-01", None]]},
     [["Ministro de Estado", "Ministério do Esporte", "DF", 2023, None]], [2026]),
    ({"situacao": "Licença", "exercicio": [["2023-02-01", "2025-10-29"]]}, [["Ministro de Estado", "Secretaria-Geral da Presidência da República", "DF", 2025, None]], [None]),
    # de licença, mas só no cargo mais novo; e cargo de antes do mandato, sem a saída na fonte
    ({"situacao": "Licença", "exercicio": [["2023-02-01", "2025-03-10"]]},
     [["Ministro de Estado", "Ministério da Saúde", "DF", 2025, None], ["Secretário Municipal", "Secretaria Municipal de Saúde", "SP", 2015, None]], [None, 0]),
    # de licença por outro motivo, com um cargo de vinte anos atrás
    ({"situacao": "Licença", "exercicio": [["2023-02-01", "2026-08-10"]]}, [["Secretário Municipal de Saúde", "Prefeitura Municipal", "BA", 1999, None]], [0]),
    ({"situacao": "Exercício", "exercicio": [["2023-02-01", None]]}, [["Secretário Municipal de Transportes", "Prefeitura de São Paulo", "SP", 2013, None]], [0]),
    ({"situacao": "Suplência", "exercicio": []}, [["Secretário da Casa Civil", "Governo do Estado do Amapá", "AP", 2025, None]], [0]),
    # o mesmo cargo informado duas vezes, com outras palavras; e o que não é do Executivo
    ({"situacao": "Exercício", "exercicio": [["2023-02-01", None]]},
     [["Secretário Municipal", "Secretaria Municipal do Planejamento Urbano", "RS", 2004, 2006], ["Secretário do Planejamento Urbano", "Prefeitura de Canoas", "RS", 2004, 2006],
      ["Secretário Administrativo", "Assembleia Legislativa do Rio Grande do Norte", "RN", 1995, 1996]], [2006]),
]

# as assinaturas de um projeto na Câmara, com a marca de proponente → quantos propõem e quantos só apoiam
ASSINATURAS = [(["1", "1", "0", "0", "0"], (2, 3)), (["1"] * 15, (15, 0)), (["", ""], (2, 0)), ([], (0, 0))]

# despacho real de um ofício anexado à MPV 1357/2026: a leitura separa o tipo do documento e o texto entre aspas
OFICIO = ("Apresentação do DOC n. 2014/2026 (Ofício do Congresso Nacional), pelo CN , que \"OFCN 189/2026, que comunica o "
          "Projeto de Lei de Conversão à sanção\".")

# (descrição da tramitação, despacho, primeira tramitação?, tipo) → (nível, código, rótulo)
CAMARA = [
    ("Perda de eficácia", "Perda de eficácia na Comissão Mista", False, "MPV", ("alto", "perdeu_eficacia", "Perdeu a eficácia")),
    ("Prorrogação de Prazo", "Prorrogação do prazo para Deliberação da Medida Provisória por 60 dias. Data final após prorrogação: "
     "18/03/2027. Motivação: ATO DO PRESIDENTE DA MESA DO CONGRESSO NACIONAL Nº 122, DE 2026.", False, "MPV",
     ("alto", "prorrogada", "Prazo prorrogado até 18/03/2027")),
    ("Prorrogação de Prazo", "Prorrogação do prazo.", False, "MPV", ("alto", "prorrogada", "Prazo prorrogado")),
    ("Transformação em Norma Jurídica", "Transformado na Lei Ordinária 15543/2026. DOU 19/11/2026 PÁG 20 COL 01.", False, "PLN",
     ("alto", "norma", "Transformada em norma jurídica")),
    ("Transformado em Norma Jurídica com Veto Parcial", "", False, "PL", ("alto", "norma", "Transformada em norma jurídica, com veto parcial")),
    ("Aprovação de Proposição (Plenário)", "Aprovada a Medida Provisória nº 1.339, de 2026.", False, "MPV",
     ("alto", "aprovada_camara", "Aprovada no Plenário da Câmara")),
    ("Aprovação de Proposição (Plenário)", "Aprovada a Redação Final, assinada pelo Dep. Isnaldo Bulhões Jr. (MDB/AL).", False, "MPV",
     ("alto", "aprovada_camara", "Redação final aprovada no Plenário da Câmara")),
    # a mesma descrição, mas o despacho fala de emenda, requerimento ou apreciação preliminar: sem destaque
    ("Aprovação de Proposição (Plenário)", "Aprovada a Emenda de Plenário nº 3.", False, "PL", ("normal", None, "Aprovação de Proposição (Plenário)")),
    ("Aprovação de Proposição (Plenário)", "Aprovado, em apreciação preliminar, o Parecer do Relator.", False, "MPV",
     ("normal", None, "Aprovação de Proposição (Plenário)")),
    ("Rejeição de Proposição (Plenário)", "Rejeitada a Emenda n° 2.", False, "MPV", ("normal", None, "Rejeição de Proposição (Plenário)")),
    ("Rejeição de Proposição (Plenário)", "Rejeitado o Requerimento. Sim: 49; não: 304; total: 353.", False, "PL",
     ("normal", None, "Rejeição de Proposição (Plenário)")),
    ("Rejeição de Proposição (Plenário)", "Rejeitado o Projeto de Lei nº 1, de 2026.", False, "PL", ("alto", "rejeitada_camara", "Rejeitada no Plenário da Câmara")),
    ("Retirada pelo Autor(a) (Plenário)", "Retirado o DTQ 9 (PL): Destaque da Emenda nº 100, apresentado a MPV 1357/2026 (161, II).", False, "MPV",
     ("normal", None, "Retirada pelo Autor (Plenário)")),
    ("Retirada pelo(a) Autor(a)", "Retirado o PL n. 1/2023, em razão do deferimento da MSC 136/2023.", False, "PL", ("alto", "retirada", "Retirada pelo autor")),
    ("Aprovação de Urgência (154, 155 ou 64 CF)", "Aprovado o requerimento nº 2320/2026, que solicita urgência (art. 155) para o PL 5894/2025.", False, "PL",
     ("alto", "urgencia", "Urgência aprovada")),
    ("Remessa ao Senado Federal", "Remessa ao Senado Federal por meio do Of. nº 92/2023/SGM-P", False, "PL", ("alto", "ao_senado", "Enviada ao Senado")),
    ("Designação de Relator(a)", "Designado Relator, Dep. Afonso Motta (PDT-RS)", False, "PLP", ("normal", None, "Designação de Relator")),
    ("Parecer do(a) Relator(a)", "Parecer do Relator.", False, "PL", ("normal", None, "Parecer do Relator")),
    # registros de protocolo
    ("Apresentação de Proposição", OFICIO, False, "MPV", ("rotina", None, "Ofício do Congresso Nacional")),
    ("Apresentação de Proposição", "Recebido Ofício nº 20/2024-CN que comunica restituição de autógrafo do PLN 30/2023, sancionado.", False, "PLN",
     ("rotina", None, "Documento registrado")),
    ("Notificações", "CRONOGRAMA", False, "PLN", ("rotina", None, "Notificação")),
    ("Notificações", "A COMISSÃO MISTA DE PLANOS, ORÇAMENTOS PÚBLICOS E FISCALIZAÇÃO - CMO, na continuação da Nona Reunião, APROVOU, o Relatório "
     "do Deputado NETO CARLETTO, favorável ao Projeto de Lei", False, "PLN", ("normal", None, "Notificação")),
    ("Publicação de Proposição", "Encaminhada à publicação. Publicação Inicial em avulso e no DCD de 02/09/2026.", False, "MPV",
     ("rotina", None, "Publicação de Proposição")),
    # a primeira tramitação é a chegada da proposição
    ("Apresentação de Proposição", "Apresentação do PL n. 6017/2026 (Projeto de Lei), pelo Poder Executivo, que \"Reestrutura a Carreira de Finanças "
     "e Controle e dá outras providências\".", True, "PL", ("alto", "nova", "Apresentada ao Congresso")),
    ("Apresentação de Proposição", "Publicação da Medida Provisória no Diário Oficial da União.", True, "MPV", ("alto", "nova", "Medida provisória editada")),
    ("Um andamento que ainda não existe", "Texto qualquer.", False, "PL", ("normal", None, "Um andamento que ainda não existe")),
]

# situação no Senado ou no Congresso → (nível, código, rótulo)
SENADO = [
    ("SEM EFICÁCIA", ("alto", "perdeu_eficacia", "Perdeu a eficácia")),
    ("TRANSFORMADA EM NORMA JURÍDICA COM VETO PARCIAL", ("alto", "norma", "Transformada em norma jurídica, com veto parcial")),
    ("TRANSFORMADA EM NORMA JURÍDICA", ("alto", "norma", "Transformada em norma jurídica")),
    ("REMETIDA À SANÇÃO", ("alto", "a_sancao", "Enviada à sanção")),
    ("REMETIDA À CÂMARA DOS DEPUTADOS", ("alto", "a_camara", "Enviada à Câmara")),
    ("APROVADA", ("alto", None, "APROVADA")),
    ("REVOGADA", ("alto", None, "REVOGADA")),
    ("INCLUÍDA NA PAUTA DA REUNIÃO", ("normal", None, "INCLUÍDA NA PAUTA DA REUNIÃO")),
    ("AGUARDANDO DESIGNAÇÃO DO RELATOR", ("normal", None, "AGUARDANDO DESIGNAÇÃO DO RELATOR")),
    ("PRONTA PARA A PAUTA NA COMISSÃO", ("normal", None, "PRONTA PARA A PAUTA NA COMISSÃO")),
]

# (fase do prazo, situação da matéria) → já teve desfecho?
PRAZOS = [
    ("Encerrado", "TRANSFORMADA EM NORMA JURÍDICA", True),
    ("Vigente", "TRANSFORMADA EM NORMA JURÍDICA COM VETO PARCIAL", True),
    ("Vigente", "REMETIDA À SANÇÃO", False),
    ("Vigente", "REMETIDA À CÂMARA DOS DEPUTADOS", False),
    (None, None, False),
]

# (tipo, registro da Câmara, do Senado, do Congresso) → (fase, situação que acompanha a fase). Casos da carteira de 01/12/2026
_C, _S = (lambda sit: {"situacao": sit}), (lambda sit, tram="Sim": {"situacao": sit, "tramitando": tram})
PROJETOS = [
    # votadas no Plenário do Senado, com o que o serviço de processos informa (casos reais, lidos em 23/12/2026)
    ("PEC", None, {"situacao": "TRANSFORMADA EM NORMA JURÍDICA", "tramitando": "Não", "norma": "Emenda Constitucional nº 132 de 20/12/2023"}, None,
     ("Norma jurídica", "TRANSFORMADA EM NORMA JURÍDICA")),
    ("PLP", None, {"situacao": None, "tramitando": "Não", "norma": "Lei Complementar nº 228 de 19/03/2026"}, None, ("Norma jurídica", None)),
    ("PLP", None, {"situacao": "VETADA", "tramitando": "Não", "norma": None}, None, ("Encerrada", "VETADA")),
    ("PLP", {"situacao": "Aguardando Apreciação pelo Senado Federal"}, {"situacao": "REMETIDA À SANÇÃO", "tramitando": "Não"}, None, ("Sanção", "REMETIDA À SANÇÃO")),
    ("PL", None, {"situacao": "REMETIDA À CÂMARA DOS DEPUTADOS", "tramitando": "Não"}, None, ("Câmara", "REMETIDA À CÂMARA DOS DEPUTADOS")),
    ("PL", {"situacao": "Vetado totalmente"}, {"situacao": "REMETIDA À SANÇÃO", "tramitando": "Não"}, None, ("Encerrada", "Vetado totalmente")),
    ("PL", _C("Aguardando Despacho do Presidente da Câmara dos Deputados (Chancela)"), None, None, ("Câmara", "Aguardando Despacho do Presidente da Câmara dos Deputados (Chancela)")),
    ("PL", _C("Tramitando em Conjunto"), None, None, ("Câmara", "Tramitando em Conjunto")),
    ("PL", _C("Retirado pelo(a) Autor(a)"), None, None, ("Retirada", "Retirado pelo(a) Autor(a)")),
    ("PLN", _C("Retirado pelo(a) Autor(a)"), None, None, ("Retirada", "Retirado pelo(a) Autor(a)")),
    ("PLN", _C("Enviada ao Congresso Nacional"), None, None, ("Congresso", "Enviada ao Congresso Nacional")),
    ("PLN", _C("Pronta para Pauta"), None, _S("MATÉRIA COM A RELATORIA"), ("Congresso", "MATÉRIA COM A RELATORIA")),
    ("PLN", _C("Transformado em Norma Jurídica"), None, None, ("Norma jurídica", "Transformado em Norma Jurídica")),
    ("PLN", _C("Enviada ao Congresso Nacional"), None, _S("RETIRADA PELO AUTOR"), ("Retirada", "RETIRADA PELO AUTOR")),
    ("PLN", _C("Transformado em Norma Jurídica"), None, _S("PREJUDICADA"), ("Encerrada", "PREJUDICADA")),
    ("PL", _C("Aguardando Apreciação pelo Senado Federal"), None, None, ("Senado", "Aguardando Apreciação pelo Senado Federal")),
    ("PL", _C("Aguardando Apreciação pelo Senado Federal"), _S("AGUARDANDO DESPACHO"), None, ("Senado", "AGUARDANDO DESPACHO")),
    ("PEC", _C("Aguardando Apreciação pelo Senado Federal"), _S("APROVADA", "Não"), None, ("Senado", "APROVADA")),
    ("PL", _C("Aguardando Apreciação pelo Senado Federal"), _S("REMETIDA À SANÇÃO"), None, ("Sanção", "REMETIDA À SANÇÃO")),
    ("PL", _C("Transformado em Norma Jurídica"), _S("TRANSFORMADA EM NORMA JURÍDICA COM VETO PARCIAL", "Não"), None,
     ("Norma jurídica", "TRANSFORMADA EM NORMA JURÍDICA COM VETO PARCIAL")),
    ("PL", _C("Arquivada"), None, None, ("Arquivada", "Arquivada")),
    # a Câmara arquivou o registro dela, e o projeto segue no Senado; ou o Senado encerrou, e a Câmara ainda espera (lidos em 24/12/2026)
    ("PL", _C("Arquivada"), _S("REMETIDA À SANÇÃO", "Não"), None, ("Sanção", "REMETIDA À SANÇÃO")),   # PL 1874/2022
    ("PL", _C("Arquivada"), _S("AGUARDANDO AUDIÊNCIA PÚBLICA"), None, ("Senado", "AGUARDANDO AUDIÊNCIA PÚBLICA")),   # PL 4715/2023
    ("PL", _C("Arquivada"), _S("REMETIDA À CÂMARA DOS DEPUTADOS", "Não"), None, ("Arquivada", "Arquivada")),   # PL 3814/2020
    ("PL", _C("Aguardando Apreciação pelo Senado Federal"), _S("ARQUIVADA", "Não"), None, ("Arquivada", "ARQUIVADA")),   # PL 5662/2025
    ("PL", _C("Aguardando Apreciação pelo Senado Federal"), _S("PREJUDICADA", "Não"), None, ("Encerrada", "PREJUDICADA")),   # PL 2117/2023
    ("PL", _C("Transformado em nova proposição"), None, None, ("Encerrada", "Transformado em nova proposição")),
    ("PL", None, _S("MATÉRIA COM A RELATORIA"), None, ("Senado", "MATÉRIA COM A RELATORIA")),
    ("PL", None, None, None, ("—", None)),
]

# (situações juntas, situação no Congresso, norma, tramitando segundo o Congresso) → fase da medida provisória
MPS = [
    ("perdeu a eficácia sem eficácia", "SEM EFICÁCIA", None, False, "Perdeu a eficácia"),
    ("transformado em norma jurídica transformada em norma jurídica", "TRANSFORMADA EM NORMA JURÍDICA", None, False, "Convertida em lei"),
    ("aguardando encaminhamento remetida à sanção", "REMETIDA À SANÇÃO", None, True, "Sanção"),
    ("aguardando despacho", "AGUARDANDO DESPACHO", None, True, "Em tramitação"),
    ("matéria com a relatoria", "MATÉRIA COM A RELATORIA", None, None, "Em tramitação"),
    ("aguardando encaminhamento revogada", "REVOGADA", None, False, "Revogada"),
    ("aguardando encaminhamento transformada em norma jurídica com veto parcial", "TRANSFORMADA EM NORMA JURÍDICA COM VETO PARCIAL", "Lei nº 14.600 de 19/06/2023", False, "Convertida em lei"),
    ("perdeu a eficácia revogada", "REVOGADA", None, False, "Revogada"),
    ("aguardando encaminhamento", None, None, None, "Encerrada"),
]

# registro do serviço de órgãos da Câmara → nome na tela
ORGAOS = [
    ({"sigla": "CFT", "nome": "Comissão de Finanças e Tributação", "apelido": "Finanças e Tributação", "tipoOrgao": "Comissão Permanente"},
     "Comissão de Finanças e Tributação"),
    ({"sigla": "CCP", "nome": "COORDENAÇÃO DE COMISSÕES PERMANENTES", "apelido": "COORDENAÇÃO DE COMISSÕES PERMANENTES",
      "tipoOrgao": "Órgão da Câmara dos Deputados"}, "Coordenação de Comissões Permanentes"),
    ({"sigla": "PL233823", "nome": "Comissão Especial destinada a proferir parecer ao Projeto de Lei nº 2338, de 2023, do Senado Federal, que "
      "\"dispõe sobre o desenvolvimento, o fomento e o uso ético e responsável da inteligência artificial com base na centralidade da "
      "pessoa humana\"", "apelido": "PL 2338/23 - Inteligência Artificial", "tipoOrgao": "Comissão Especial"},
     "Comissão Especial: PL 2338/23 - Inteligência Artificial"),
    ({"sigla": "PL808514", "nome": "Comissão Especial destinada a proferir parecer ao Projeto de Lei nº 8085, de 2014, do Senado Federal, que "
      "\"altera a Lei nº 9.503, de 23 de setembro de 1997, que institui o Código de Trânsito Brasileiro\"",
      "apelido": "PL 8085/14 - ALTERAÇÃO DO CÓDIGO DE TRÂNSITO", "tipoOrgao": "Comissão Especial"},
     "Comissão Especial: PL 8085/14 - Alteração do Código de Trânsito"),
    ({"sigla": "TESTECOM", "nome": "TESTE PARA GERAÇÃO DO ESPELHO DA COMISSÃO (COMISSÃO FICTÍCIA)", "apelido": "TESTE COMISSÃO",
      "tipoOrgao": "Comissão Especial"}, "Teste para Geração do Espelho da Comissão (Comissão Fictícia)"),
    ({"sigla": "SECAP(SGM)", "nome": "Seção de Registro e Controle de Análise da Proposição/SGM", "apelido": "SECAP(SGM)",
      "tipoOrgao": "Órgão da Câmara dos Deputados"}, "Seção de Registro e Controle de Análise da Proposição/SGM"),
    ({"sigla": "MESA", "nome": "Mesa Diretora da Câmara dos Deputados", "apelido": "Mesa Diretora", "tipoOrgao": "Comissão Diretora"},
     "Mesa Diretora"),
    ({"sigla": "XYZ", "nome": None, "apelido": None}, None),
]

# O que se votou: descrição da votação do Plenário da Câmara (arquivo anual de votações) → (tipo, resultado) ou None
DELIB_CAMARA = [
    ("Aprovado o requerimento nº 1459/2024,do Sr. Fred Linhares, que solicita urgência (art. 155) para o PL 1550/2024.", 1, ("urgencia", "aprovado")),
    ("Alteração do Regime de Tramitação desta proposição em virtude da alteração do regime do PL 5875/2013, por ter sido aprovado o REQ 3538/2025 que está apensado ao primeiro.", 1, None),
    ("Mantido o texto.", None, ("destaque", "mantido")),
    ("Mantido o texto. Sim: 258; Não: 119; Abstenção: 1; Total: 378.", None, ("destaque", "mantido")),
    ("Suprimido o texto.", None, ("destaque", "retirado")),
    ("Rejeitada a Emenda n° 71.", 0, ("emenda", "rejeitado")),
    ("Aprovada a Emenda de Redação nº 1.", 1, ("emenda", "aprovado")),
    ("Aprovada a Redação Final assinada pela relatora, Dep. Flávia Morais (MDB-GO).", 1, ("redacao", "aprovado")),
    ("Aprovado, em apreciação preliminar, o Parecer da Comissão Mista, na parte em que manifesta opinião favorável quanto ao atendimento dos pressupostos constitucionais de relevância e urgência e de sua adequação financeira e orçamentária.", 1, ("pressupostos", "aprovado")),
    ("Rejeitado o Requerimento.", 0, ("requerimento", "rejeitado")),
    ("Aprovado o Substitutivo ao Projeto de Lei nº 2.879, de 2011, da Comissão de Viação e Transportes.", 1, ("texto", "aprovado")),
    ("Aprovado o Projeto de Lei nº 6.139, de 2023, ressalvado o destaque. Sim: 340; Não: 108; Abstenção: 1; Total: 449.", 1, ("texto_base", "aprovado")),
    ("Rejeitado o requerimento nº 3223/2026,do Sr. Paulo Pimenta que requer dispensa de interstício para a inclusão da Proposta de Emenda à Constituição nº 221, de 2019, na Ordem do Dia de sessão plenária.", 0, ("intersticio", "rejeitado")),
    ("Aprovada a Preferência. Sim: 339; Não: 102; Total: 441.", 1, ("preferencia", "aprovado")),
    ("Aprovadas as Emendas do Senado Federal ao Projeto de Lei nº 9.038, de 2017.", 1, ("emendas_senado", "aprovado")),
    ("Aprovada a parte do Substitutivo do Senado Federal ao Projeto de Lei nº 5.582, de 2025, com parecer pela aprovação.", 1, ("emendas_senado", "aprovado")),
    ("Aprovada, em segundo turno, a Proposta de Emenda à Constituição n° 221, de 2019. . Sim: 461; Não: 19; Total: 480.", 1, ("turno2", "aprovado")),
    ("Aprovada, em primeiro turno, a Proposta de Emenda à Constituição nº 26, de 2026, ressalvados os destaques. Sim: 356; Não: 116; Abstenção: 3; Total: 475.", 1, ("turno1", "aprovado")),
    ("Rejeitado o Recurso nº 68/2019 (art. 58, § 1º c/c art. 132, § 2º, RICD).", 0, ("recurso", "rejeitado")),
]
# a proposição que a descrição cita: tipo, número e ano (PDL e PRC de antes de 2019 viram PDC, a sigla da época)
CITADAS = [
    ("Aprovado o requerimento nº 3990/2026, Dos Srs. Thiago de Joaldo e Doutor Luizinho, que solicita urgência (art. 155) para o PL 479/2015.", ("PL", 479, 2015)),
    ("Aprovada, em primeiro turno, a Proposta de Emenda à Constituição nº 26, de 2026, ressalvados os destaques.", ("PEC", 26, 2026)),
    ("Aprovado o Substitutivo ao Projeto de Lei nº 2.879, de 2011, da Comissão de Viação e Transportes.", ("PL", 2879, 2011)),
    ("Aprovado o Projeto de Resolução nº 33, de 2026.", ("PRC", 33, 2026)),
    ("Rejeitado o Recurso nº 68/2019 (art. 58, § 1º c/c art. 132, § 2º, RICD).", None),
    ("Mantido o texto.", None),
]
# texto oficial do resultado no Senado e no Congresso (serviço de resultado do Plenário) → (frase, resultado, destino)
DESFECHO_SENADO = [
    ("Resultado da matéria: Aprovado o requerimento.\n\nSerá cumprida a deliberação do Plenário.\n\n", "S", False,
     ("Aprovado o requerimento.", "aprovado", None)),
    ("Resultado da matéria: Encerrada a terceira sessão de discussão, em primeiro turno.\n\nA matéria será incluída em pauta para a continuidade da discussão.\n\n", "S", False,
     ("Encerrada a terceira sessão de discussão, em primeiro turno.", "discussao", None)),
    ("Resultado da matéria: Retirado de Pauta.\n\n", "R", False, ("Retirado de Pauta.", "retirado", None)),
    ("Resultado da matéria: Apreciação adiada.\n\n", "A", False, ("Apreciação adiada.", "adiado", None)),
    ("Resultado da matéria: Em votação na Câmara dos Deputados. Aprovado.\n\nPassa-se à votação no Senado Federal.\n\nResultado da matéria: Em votação no Senado Federal. Aprovado.\n\nA matéria vai à promulgação.\n\n", "S", True,
     ("Em votação na Câmara dos Deputados. Aprovado. Em votação no Senado Federal. Aprovado.", "aprovado", "A matéria vai à promulgação.")),
    ("Resultado da matéria: Rejeitados os dispositivos 46.23.04 a 46.23.05, 46.23.07 e 46.23.13 do Veto nº 46, de 2023.\nVotação por cédula eletrônica.\n\nOs dispositivos rejeitados vão à promulgação.\n\n", "S", True,
     ("Rejeitados os dispositivos 46.23.04 a 46.23.05, 46.23.07 e 46.23.13 do Veto nº 46, de 2023.", "rejeitado", "Os dispositivos rejeitados vão à promulgação.")),
    ("Resultado da matéria: \nRejeitado o Veto nº 34, de 2022.\nVotação por cédula eletrônica.\n\nO Veto rejeitado vai à promulgação.\n\n", "S", True,
     ("Rejeitado o Veto nº 34, de 2022.", "rejeitado", "O Veto rejeitado vai à promulgação.")),
    ("Objeto da deliberação:  Projeto de Lei de Conversão nº 2, de 2025.\nResultado: Aprovado o projeto de lei de conversão, ficam prejudicadas a medida provisória e as demais emendas apresentadas, ressalvado o destaque. \n\nObjeto da deliberação: Art. 2º do projeto de lei de conversão, destacado.\nResultado: Fica mantido o art. 2º do projeto de lei de conversão.\n\nVotação nominal: \nSim: 37\nNão: 17\nAbstenção: 0\nPresidente: 1\nTotal: 55\n\nA matéria vai à sanção. \n\n", "S", False,
     ("Aprovado o projeto de lei de conversão, ficam prejudicadas a medida provisória e as demais emendas apresentadas, ressalvado o destaque.", "aprovado", "A matéria vai à sanção.")),
    ("Resultado da matéria: Aprovado o projeto, com a Emenda nº 1, de redação.\n\nResultado da matéria: Parecer nº 77 , de 2024-PLEN/SF, da Comissão Diretora, com a redação final.\n\nA matéria vai à sanção.\n\n", "S", False,
     ("Aprovado o projeto, com a Emenda nº 1, de redação.", "aprovado", "A matéria vai à sanção.")),
]
# veto total: o que o processo dele informa → como terminou (casos reais, lidos em 24/12/2026)
_DELIBERADO = {"tramitando": "Não", "situacao": "VETO DELIBERADO PELO PLENÁRIO"}
VETOS_TOTAIS = [
    ({"tramitando": "Sim", "situacao": "PRONTO PARA DELIBERAÇÃO DO PLENÁRIO"}, "pendente"),   # VET 23/2024
    ({"tramitando": "Não", "situacao": None, "deliberacao": "REJEITADO_PLENARIO", "norma": "Lei nº 14.314 de 24/03/2022"}, "derrubado"),   # VET 6/2022
    ({**_DELIBERADO, "deliberacao": "REJEITADO_PLENARIO"}, "derrubado"),   # VET 1/2026
    ({**_DELIBERADO, "deliberacao": "MANTIDA_MATE"}, "mantido"),   # VET 21/2022
    ({"tramitando": "Não", "situacao": "PREJUDICADA"}, "prejudicado"),   # VET 41/2026
    ({**_DELIBERADO, "sessao": "Apurada a votação na cédula eletrônica, é obtido o seguinte resultado: -Rejeitado na Câmara dos Deputados e no Senado Federal. "
                               "A matéria rejeitada vai à promulgação Será feita comunicação a Presidência da República."}, "derrubado"),   # VET 24/2024
    (_DELIBERADO, "votado"),   # a sessão terminou, e a fonte ainda não diz como
]
# o projeto com veto total segue o veto, e não o registro que parou em cada Casa: veto, Câmara, Senado → fase
PROJETOS_VETADOS = [
    ("pendente", _C("Aguardando Sanção"), _S("VETADA", "Não"), "Congresso"),   # PL 2234/2023
    ("derrubado", _C("Aguardando Apreciação do Veto"), _S("VETADA", "Não"), "Congresso"),   # PL 715/2023
    ("prejudicado", _C("Aguardando Apreciação do Veto"), _S("VETADA", "Não"), "Encerrada"),   # PL 3455/2023
    ("mantido", _C("Vetado totalmente"), _S("VETADA", "Não"), "Encerrada"),
    ("derrubado", _C("Transformado em Norma Jurídica"), {"situacao": "VETADA", "tramitando": "Não", "norma": "Lei nº 15.402 de 08/05/2026"}, "Norma jurídica"),   # PL 2162/2023
]
# número como o Senado escreve → a chave da ficha
NUMEROS = [("PL 1874/2022 (Substitutivo-CD)", "PL-1874-2022"), ("PLS 179/2005", "PLS-179-2005"), ("MPV 1393/2026", "MPV-1393-2026"), ("Mensagem nº 907", None), (None, None)]
# número na Câmara, nome e origem como o serviço dela escreve → os outros números da proposição (casos reais, lidos em 24/12/2026)
ANTIGOS = [
    ("PL 2903/2023", "PL 2903/2023 (Nº Anterior: PL 490/2007)", "", ["PL 490/2007"]),
    ("PL 5631/2026", "PL 5631/2026 (Nº Anterior: PL 3661/2012)", "PLS 26/2008", ["PL 3661/2012", "PLS 26/2008"]),
    ("PL 2142/2025", "PL 2142/2025", "PL 8/2018", ["PLS 8/2018"]),   # a origem chega com o tipo da Câmara; até 2018, no Senado, era PLS
    ("PL 3000/2024", "PL 3000/2024", "332/2018", ["PLS 332/2018"]),   # ou sem o tipo
    ("PL 4915/2019", "PL 4915/2019", "PL 4915/2019", []),
    ("PL 6400/2026", "PL 6400/2026", "OF 50/2026", []),
]
# quem apresentou, como cada fonte escreve → (ficha, nome, título, partido, UF)
FICHAS_DE_AUTOR = {
    "senado-1": {"casa": "senado", "nome": "Romário", "uf": "RJ", "sexo": "M"}, "senado-2": {"casa": "senado", "nome": "Esperidião Amin", "uf": "SC", "sexo": "M"},
    "senado-3": {"casa": "senado", "nome": "Professora Dorinha Seabra", "uf": "TO", "sexo": "F"}, "senado-4": {"casa": "senado", "nome": "Veneziano Vital do Rêgo", "uf": "PB", "sexo": "M"},
    "camara-5": {"casa": "camara", "nome": "Afonso Hamm", "uf": "RS", "sexo": "M"},
}
AUTORES = [
    ({"nome": "Senado Federal - Romário", "partido": "PL", "uf": "RJ"}, ("senado-1", "Romário", "senador", "PL", "RJ")),
    ({"nome": "Senado Federal  - Senador Romário", "partido": "S/Partido", "uf": "RJ"}, ("senado-1", "Romário", "senador", "S/PARTIDO", "RJ")),
    ({"nome": "Senado Federal - Espiridião Amin"}, ("senado-2", "Esperidião Amin", "senador", None, None)),   # erro de digitação da fonte
    ({"nome": "Senado Federal - Dorinha Seabra", "partido": "UNIÃO", "uf": "TO"}, ("senado-3", "Professora Dorinha Seabra", "senadora", "UNIÃO", "TO")),
    ({"nome": "Senador Vital do Rêgo (PMDB/PB)"}, (None, "Vital do Rêgo", "senador", "PMDB", "PB")),   # o irmão do senador de hoje
    ({"nome": "Senador Blairo Maggi (S/Partido/MT)"}, (None, "Blairo Maggi", "senador", "S/PARTIDO", "MT")),
    ({"nome": "Senado Federal - Marisa Serrano"}, (None, "Marisa Serrano", None, None, None)),   # a fonte não diz se é senador ou senadora
    ({"nome": "Deputado Afonso Hamm (PP)"}, ("camara-5", "Afonso Hamm", "deputado", "PP", None)),
    ({"nome": "Afonso Hamm", "pid": "camara-5", "partido": "PP", "uf": "RS"}, ("camara-5", "Afonso Hamm", "deputado", "PP", "RS")),
    ({"nome": "Professora Rosa Neide", "pid": "camara-204467"}, (None, "Professora Rosa Neide", "deputada", None, None)),   # saiu antes desta legislatura: sem ficha
    ({"nome": "Representação Brasileira no Parlamento do Mercosul."}, (None, "Representação Brasileira no Parlamento do Mercosul", None, None, None)),
    ({"nome": "TRIBUNAL SUPERIOR DO TRABALHO"}, (None, "Tribunal Superior do Trabalho", None, None, None)),
    ({"nome": "MPF - PGR - Procuradoria Geral da República"}, (None, "Procuradoria-Geral da República", None, None, None)),
    ({"nome": "comissão Mista da MPV 1162/2023"}, (None, "Comissão Mista da MPV 1162/2023", None, None, None)),
    ({"nome": "Comissão Mista de Controle das Atividades de Inteligência - CCAI"}, (None, "Comissão Mista de Controle das Atividades de Inteligência", None, None, None)),
    ({"nome": "Senado Federal - Comissão de Diretitos Humanos e Legislação Participativa"}, (None, "Comissão de Direitos Humanos e Legislação Participativa (Senado Federal)", None, None, None)),
    ({"nome": "Senado Federal - Comissão Diretora do Senado Federal"}, (None, "Comissão Diretora do Senado Federal", None, None, None)),
]
# votação nominal: casa, descrição, secreta, proposição → (o que foi a voto, votos Sim de que precisava)
VOTACOES = [
    ("camara", "Mantido o texto. Sim: 400; Não: 13; Abstenção: 1; Total: 414.", False, "PLP-226-2025", ("destaque", 257)),
    ("camara", "Aprovada, em segundo turno, a Proposta de Emenda à Constituição n° 221, de 2019. . Sim: 461; Não: 19; Total: 480.", False, "PEC-221-2019", ("turno2", 308)),
    ("camara", "Aprovado o Requerimento de Urgência (Art. 155 do RICD).", False, "PLP-226-2025", ("urgencia", None)),
    ("camara", "Aprovado o Projeto de Lei nº 6.139, de 2023, ressalvado o destaque. Sim: 340; Não: 108; Total: 448.", False, "PL-6139-2023", ("texto_base", None)),
    ("camara", "Aprovado o Projeto de Decreto Legislativo nº 995, de 2026 (Aprova a indicação do Sr. Rodrigo Otávio Soares Pacheco para o cargo de Ministro do Tribunal de Contas da União). Sim: 404; Não: 61; Abstenção: 1; Total: 466.", True, "PDL-995-2026", ("indicacao", None)),
    ("senado", "Votação nominal do Projeto de Lei Complementar nº 342, de 2026, nos termos do parecer.", False, "PLP-342-2026", ("texto", 41)),
    ("senado", "Votação nominal do Projeto de Lei nº 4.675, de 2025, nos termos do parecer, ressalvados os destaques.", False, "PL-4675-2025", ("texto_base", None)),
    ("senado", "Projeto de Lei Complementar nº 72, de 2024, e Emenda nº 2", False, "PLP-72-2024", ("texto", 41)),
    ("senado", "Indicação de autoridade para cargo de diretor", True, "MSF-1-2025", ("indicacao", None)),
]
# marca da Câmara e descrição → resultado; no destaque a marca vem vazia e o texto diz o que houve
RESULTADOS = [
    (1, "Aprovado o Requerimento.", "Aprovado"), (0, "Rejeitada a Emenda nº 71.", "Rejeitado"), ("1", None, "Aprovado"),
    (None, "Mantido o texto. Sim: 258; Não: 119; Total: 377.", "Texto mantido"), ("", "Suprimido o texto.", "Texto suprimido"), (None, "Encerrada a discussão.", None),
]
# nome curto da bancada na fonte → como se lê
BANCADAS = [
    ("Bl UniPpPsd...", "Bloco União, PP, PSD e outros"), ("Bl MdbPsdRepPode", "Bloco MDB, PSD, Republicanos e Podemos"),
    ("Bl UniPpFdrPsdbCid...", "Bloco União, PP, Federação PSDB-Cidadania e outros"), ("Bl PlFdrPTUniPp...", "Bloco PL, Federação PT, União, PP e outros"),
    ("Fdr PT-PCdoB-PV", "Federação PT-PCdoB-PV"), ("Banc Fem", "Bancada feminina"), ("Republica", "Republicanos"), ("Governo", "Governo"), ("Bl Xyz", "Bl Xyz"),
]

# relato da Câmara sobre o item da pauta → o que aconteceu (textos reais de dezembro de 2026)
ITENS = [
    ("Aprovado o Parecer.", ["aprovado", "Parecer aprovado"]),
    ("Lido o Parecer pelo Relator, Deputado Paulo Azi. Aprovado o Parecer. Prejudicado o Requerimento de Retirada de Pauta, de autoria do Deputado Rubens Pereira Júnior, em razão da ausência do Autor.", ["aprovado", "Parecer aprovado"]),
    ("Aprovado o Requerimento de Retirada de Pauta, de autoria do Deputado Rubens Pereira Júnior.", ["adiado", "Retirado de pauta"]),
    ("Retirado de pauta de ofício.", ["adiado", "Retirado de pauta"]),
    ("Lido o Parecer do Relator pelo Deputado Danilo Forte. Vista ao Deputado Danilo Forte.", ["adiado", "Pedido de vista"]),
    ("Não deliberado, por estar cumprindo prazo de vista.", ["nao", "Não votado"]),
    ("Matéria sobre a Mesa. Aprovado, por unanimidade, o Requerimento de Urgência (Art. 155 do RICD).", ["passo", "Urgência aprovada"]),
    ("Matéria sobre a Mesa. Rejeitado o Requerimento de Urgência (Art. 155 do RICD).", ["passo", "Urgência rejeitada"]),
    ("Discussão em turno único. Rejeitado o Requerimento. Encerrada a discussão. Adiada a continuação da votação por acordo dos Srs. Líderes.", ["adiado", "Votação não concluída"]),
    ("Discussão da Redação Final. Encerrada a discussão. Aprovada a Redação Final nos termos do art. 198, parágrafo 5º do Regimento Interno da Câmara dos Deputados. A Matéria vai ao Senado Federal (PL 464-C/2026).", ["aprovado", "Aprovado, vai ao Senado"]),
    ("Aprovada a Redação Final. A matéria retorna ao Senado Federal (PL 8.085-B/2014).", ["aprovado", "Aprovado, volta ao Senado"]),
    ("Votação em turno único. Aprovado o Projeto de Resolução nº 63, de 2026. A matéria vai à promulgação (PRC 63-A/2026). Promulgada a Resolução nº 42, de 2026.", ["aprovado", "Aprovado e promulgado"]),
    ("Aprovada a Redação Final.", ["aprovado", "Redação final aprovada"]),
    ("", None),
]
# decisões de uma passagem pelo Plenário → a frase que todas as telas usam (textos reais). Câmara: (tipo, resultado) de cada votação e o
# relato da sessão na agenda; Senado e Congresso: resultado, texto, destino e linhas da ata
PASSAGENS_CAMARA = [
    ("PLP", [("texto_base", "aprovado"), ("destaque", "mantido"), ("redacao", "aprovado")], ["aprovado", "Aprovado, vai ao Senado"], ["aprovado", "Aprovado, vai ao Senado"]),
    ("PLP", [("texto_base", "aprovado"), ("destaque", "mantido"), ("redacao", "aprovado")], None, ["aprovado", "Aprovado"]),
    ("PLP", [("urgencia", "aprovado"), ("texto_base", "aprovado")], None, ["aprovado", "Texto-base aprovado"]),
    ("PL", [("texto_base", "aprovado")], ["adiado", "Votação não concluída"], ["passo", "Texto-base aprovado, votação não concluída"]),
    ("PEC", [("turno1", "aprovado"), ("destaque", "retirado"), ("intersticio", "aprovado"), ("turno2", "aprovado"), ("redacao", "aprovado")], None, ["aprovado", "Aprovada em segundo turno"]),
    ("PEC", [("turno1", "aprovado")], None, ["aprovado", "Aprovada em primeiro turno"]),
    ("PL", [("emendas_senado", "aprovado"), ("emendas_senado", "rejeitado"), ("redacao", "aprovado")], None, ["aprovado", "Mudanças do Senado aprovadas em parte"]),
    ("REP", [("requerimento", "rejeitado"), ("parecer", "rejeitado")], None, ["rejeitado", "Parecer rejeitado"]),
    ("PL", [("urgencia", "aprovado")], None, ["passo", "Urgência aprovada"]), ("PL", [("destaque", "mantido")], None, ["passo", "Destaque votado"]),
    ("PL", [], ["adiado", "Retirado de pauta"], ["adiado", "Retirado de pauta"]),
]
# decisões seguidas, (Casa, dia, resultado) → como se repartem em passagens: a Casa e quantas decisões cada uma tem
REPARTIDAS = [
    # PL 1893/2026: a urgência em 15/12, o texto em 16/12 e, no meio, a retirada de pauta no Senado, que não decide nada
    ([("camara", "2026-12-15", "aprovado"), ("senado", "2026-12-16", "retirado"), ("camara", "2026-12-16", "aprovado"), ("camara", "2026-12-16", "mantido"), ("camara", "2026-12-16", "aprovado")],
     [("camara", 4), ("senado", 1)]),
    # a volta do projeto com as mudanças do Senado é outra passagem; a mesma Casa um mês e um dia depois, também
    ([("camara", "2026-12-07", "aprovado"), ("senado", "2026-12-09", "aprovado"), ("camara", "2026-12-10", "aprovado")], [("camara", 1), ("senado", 1), ("camara", 1)]),
    ([("camara", "2026-05-05", "aprovado"), ("camara", "2026-06-04", "aprovado"), ("camara", "2026-07-05", "aprovado")], [("camara", 2), ("camara", 1)]),
]
PASSAGENS_SENADO = [
    ("PL", "aprovado", "Aprovado o projeto, com as correções comunicadas pela Câmara dos Deputados, ressalvado o destaque.", "A matéria retorna à Câmara dos Deputados.", [], ["aprovado", "Aprovado, volta à Câmara"]),
    ("PL", "rejeitado", "Rejeitada a Emenda nº 2, destacada.", "A matéria vai à sanção.", [], ["aprovado", "Aprovado, vai à sanção"]),
    ("PL", "aprovado", "Aprovado o projeto, com a Emenda nº 1, de redação, ressalvado o destaque.", None, [], ["aprovado", "Texto-base aprovado"]),
    ("PL", "rejeitado", "Rejeitado o requerimento.", None, ["Objeto da deliberação: Requerimento nº 857, de 2024, de iniciativa de Líderes, que solicita urgência para a matéria.", "Resultado: Rejeitado o requerimento."], ["passo", "Urgência rejeitada"]),
    ("PEC", "aprovado", "Aprovado o requerimento", None, ["Objeto da deliberação: Requerimento nº 863, de 2026, de Líderes, que solicita calendário especial para a Proposta."], ["passo", "Requerimento aprovado"]),
    ("PEC", "aprovado", "Aprovada a proposta, em primeiro turno, ressalvados os destaques.", None, [], ["aprovado", "Aprovada em primeiro turno"]),
    ("PL", "rejeitado", "Rejeitado o Substitutivo da Câmara.", None, [], ["rejeitado", "Mudanças da Câmara rejeitadas"]),
    ("MSF", "rejeitado", "Rejeitada a indicação.", "A matéria vai ao Arquivo.", [], ["rejeitado", "Indicação rejeitada"]),
    ("PEC", "retirado", None, None, [], ["adiado", "Retirada de pauta"]), ("PL", "nao_concluida", None, None, [], ["adiado", "Votação não concluída"]), ("PL", None, None, None, [], None),
    # na sessão conjunta, "aprovado" é o veto mantido, inteiro ou só nos trechos que foram a voto
    ("VET", "aprovado", "Mantido o Veto nº 30 de 2024.", None, [], ["veto", "Veto mantido"]),
    ("VET", "aprovado", "Mantidos os dispositivos 26.25.01 a 26.25.13.", None, [], ["veto", "Veto mantido nos trechos votados"]),
    ("VET", "aprovado", "Mantido o dispositivo 48.25.01.", "O dispositivo rejeitado vai à promulgação.", [], ["veto", "Veto mantido em parte"]),
    ("VET", "rejeitado", "Rejeitado.", "O Veto rejeitado vai à promulgação.", ["Objeto da deliberação: Veto 64, de 2022, dispositivo 64.2022.044"], ["veto", "Veto derrubado no trecho votado, que vai à promulgação"]),
    ("VET", "rejeitado", "Rejeitado o veto.", "O veto vai à promulgação.", [], ["veto", "Veto derrubado, vai à promulgação"]),
]
# nome completo da lei gerada → como se cita e a data dela
NORMAS = [
    ("Lei nº 15.190 de 08/08/2025", "Lei 15.190/2025", "2025-08-08"), ("Emenda Constitucional nº 132 de 20/12/2023", "Emenda Constitucional 132/2023", "2023-12-20"),
    ("Lei Complementar nº 228 de 19/03/2026", "Lei Complementar 228/2026", "2026-03-19"), ("Norma sem número", "Norma sem número", None), (None, None, None),
]

# prefeitos desde 2004: nome de urna e nome completo no TSE → o que a ficha escreve (textos reais, 26/12/2026)
NOMES_DE_URNA = [
    ("ADAIL, ADAIL PINHEIRO", "MANOEL ADAIL AMARAL PINHEIRO", ("Adail Pinheiro", None)), ("TADEU PALACIO/TADEU", "CARLOS TADEU D AGUIAR SILVA PALACIO", ("Tadeu Palacio", None)),
    ("RODRIGO", "RODRIGO ALVES DA COSTA", ("Rodrigo", "Rodrigo Alves da Costa")), ("GILBERTO KASSAB", "GILBERTO KASSAB", ("Gilberto Kassab", None)),
    ("PEREIRA,", "JOSE PEREIRA DE ARAUJO", ("Pereira", "Jose Pereira de Araujo")),
]

FASES = EM_ANDAMENTO + ("Norma jurídica", "Convertida em lei", "Perdeu a eficácia", "Revogada", "Rejeitada", "Arquivada", "Retirada", "Encerrada", "—")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recortes", default=os.path.join(RAIZ, "dados", "recortes"))
    a = ap.parse_args()
    falhas = []

    # no mapa "Quem governa em volta", o número fica dentro do vizinho, mesmo que ele abrace a cidade
    for nome, r in (("em L", [(100, 100), (300, 100), (300, 140), (140, 140), (140, 300), (100, 300)]),
                    ("em C", [(100, 100), (400, 100), (400, 130), (130, 130), (130, 370), (400, 370), (400, 400), (100, 400)])):
        if _folga(r, *meio(r)) < 14:
            falhas.append(f"número do vizinho {nome} fora dele ou rente à divisa: {meio(r)}")
    for urna, nome, esperado in NOMES_DE_URNA:
        if nome_no_historico(urna, nome) != esperado:
            falhas.append(f"prefeito eleito {urna!r}: esperado {esperado}, veio {nome_no_historico(urna, nome)}")
    for situacao, esperado in EVENTOS:
        if estado_evento(situacao) != esperado:
            falhas.append(f"evento {situacao!r}: esperado {esperado}, veio {estado_evento(situacao)}")
    for descricao, sexo, esperado in MANDATOS:
        if movimento_mandato(descricao, sexo) != esperado:
            falhas.append(f"mandato {descricao!r}: esperado {esperado!r}, veio {movimento_mandato(descricao, sexo)!r}")
    ex, conv, sai = {"situacao": "Exercício"}, {"situacao": "CONVOCADO"}, {"situacao": "Licença"}
    for eventos, esperado in (([ex, sai, conv], sai), ([conv], None), ([ex, sai, ex], None), ([], None), ([{"situacao": None}, ex, {"situacao": None}, sai], sai)):
        if ultima_saida(eventos) is not esperado:
            falhas.append(f"última saída de {eventos}: esperado {esperado}")
    for descricao, despacho, primeira, tipo, esperado in CAMARA:
        r = andamento_camara(descricao, despacho, primeira=primeira, tipo=tipo)
        if (r["nivel"], r["codigo"], r["rotulo"]) != esperado:
            falhas.append(f"tramitação {descricao!r} / {despacho[:50]!r}: esperado {esperado}, veio {(r['nivel'], r['codigo'], r['rotulo'])}")
    doc = andamento_camara("Apresentação de Proposição", OFICIO)
    if doc["texto"] != "OFCN 189/2026, que comunica o Projeto de Lei de Conversão à sanção":
        falhas.append(f"ofício: o texto entre aspas não foi separado: {doc['texto']!r}")
    for situacao, esperado in SENADO:
        r = andamento_senado(situacao)
        if (r["nivel"], r["codigo"], r["rotulo"]) != esperado:
            falhas.append(f"situação {situacao!r}: esperado {esperado}, veio {(r['nivel'], r['codigo'], r['rotulo'])}")
    for fase, situacao, esperado in PRAZOS:
        if prazo_resolvido(fase, situacao) is not esperado:
            falhas.append(f"prazo {fase!r} / {situacao!r}: esperado {esperado}")
    # o mesmo prazo listado para o projeto e para o substitutivo da Câmara: fica a linha que está na sanção
    dup = sem_repeticao([
        {"chave": "PL-4767-2020", "identificacao": "PL 4767/2020", "fim": "2026-12-07", "situacao": "REMETIDA À SANÇÃO"},
        {"chave": "PL-4767-2020", "identificacao": "PL 4767/2020 (Substitutivo-CD)", "fim": "2026-12-07", "situacao": "REJEITADA"},
        {"chave": "PL-3220-2019", "identificacao": "PL 3220/2019", "fim": "2026-12-10", "situacao": "REMETIDA À CÂMARA DOS DEPUTADOS"},
        {"chave": "PL-3220-2019", "identificacao": "PL 3220/2019 (Substitutivo-CD)", "fim": "2026-12-10", "situacao": "REMETIDA À SANÇÃO"},
        {"chave": "PLP-230-2025", "identificacao": "PLP 230/2025", "fim": "2026-12-07", "situacao": "REMETIDA À SANÇÃO"},
        {"chave": "PL-2331-2022", "identificacao": "PL 2331/2022", "fim": "2027-01-06", "fase": "Vigente", "situacao": "REMETIDA À CÂMARA DOS DEPUTADOS"},
        {"chave": "PL-2331-2022", "identificacao": "PL 2331/2022 (Substitutivo-CD)", "fim": "2027-01-06", "fase": "Vigente", "situacao": "TRANSFORMADA EM NORMA JURÍDICA COM VETO PARCIAL"},
    ])
    if [x["identificacao"] for x in dup] != ["PL 4767/2020", "PL 3220/2019 (Substitutivo-CD)", "PLP 230/2025", "PL 2331/2022 (Substitutivo-CD)"]:
        falhas.append(f"prazo repetido: ficou {[x['identificacao'] for x in dup]}")
    for tipo, c, sn, cn, esperado in PROJETOS:
        fase = fase_do_projeto(tipo, c, sn, cn)
        veio = (fase, situacao_da_fase(tipo, fase, c, sn, cn))
        if veio != esperado:
            falhas.append(f"fase de {tipo} {((c or sn or {}).get('situacao'))!r}: esperado {esperado}, veio {veio}")
    for veto, esperado in VETOS_TOTAIS:
        if resultado_do_veto(veto) != esperado:
            falhas.append(f"veto total {veto}: esperado {esperado}, veio {resultado_do_veto(veto)}")
    for veto, c, sn, esperado in PROJETOS_VETADOS:
        if fase_do_projeto("PL", c, sn, None, veto) != esperado:
            falhas.append(f"projeto com veto {veto}: esperado {esperado}, veio {fase_do_projeto('PL', c, sn, None, veto)}")
    for texto, esperado in NUMEROS:
        if chave_no_texto(texto) != esperado:
            falhas.append(f"número {texto!r}: esperado {esperado}, veio {chave_no_texto(texto)}")
    for numero, nome, origem, esperado in ANTIGOS:
        if numeros_antigos(numero, nome, origem) != esperado:
            falhas.append(f"outros números do {numero}: esperado {esperado}, veio {numeros_antigos(numero, nome, origem)}")
    quem = Autoria(chave_busca, partido, FICHAS_DE_AUTOR, {204467: "F"}, [{"NomeParlamentar": "Vital do Rêgo", "SexoParlamentar": "Masculino"}],
                   ["Comissão de Direitos Humanos e Legislação Participativa"])
    for fonte, esperado in AUTORES:
        a1 = quem.autor(fonte)
        veio = tuple(a1.get(x) for x in ("pid", "nome", "titulo", "partido", "uf"))
        if veio != esperado:
            falhas.append(f"autor {fonte['nome']!r}: esperado {esperado}, veio {veio}")
    for p, informados, esperado in CARGOS:
        veio = [k[4] for k in com_saida(_cargos({"ocupacoes": informados}), p)]
        if veio != esperado:
            falhas.append(f"saída dos cargos de {informados[0][:2]}: esperado {esperado}, veio {veio}")
    for marcas, esperado in ASSINATURAS:
        veio = tuple(len(x) for x in separa_apoio([{"proponente": m} for m in marcas]))
        if veio != esperado:
            falhas.append(f"assinaturas {marcas}: esperado {esperado} (propõem e apoiam), veio {veio}")
    for sits, sit_cn, norma, tram, esperado in MPS:
        if fase_da_mp(sits, sit_cn, norma, tram) != esperado:
            falhas.append(f"fase da MP {sit_cn!r} (tramitando {tram}): esperado {esperado}, veio {fase_da_mp(sits, sit_cn, norma, tram)}")
    for reg, esperado in ORGAOS:
        if nome_orgao(reg) != esperado:
            falhas.append(f"órgão {reg['sigla']}: esperado {esperado!r}, veio {nome_orgao(reg)!r}")
    for descricao, aprovacao, esperado in DELIB_CAMARA:
        if deliberacao_camara(descricao, aprovacao) != esperado:
            falhas.append(f"decisão da Câmara {descricao[:60]!r}: esperado {esperado}, veio {deliberacao_camara(descricao, aprovacao)}")
    for descricao, esperado in CITADAS:
        if proposicao_citada(descricao) != esperado:
            falhas.append(f"proposição citada em {descricao[:60]!r}: esperado {esperado}, veio {proposicao_citada(descricao)}")
    for texto, indicador, conjunta, esperado in DESFECHO_SENADO:
        if desfecho_senado(texto, indicador, conjunta) != esperado:
            falhas.append(f"desfecho no Senado {texto[:60]!r}: esperado {esperado}, veio {desfecho_senado(texto, indicador, conjunta)}")
    for casa, descricao, secreta, prop, esperado in VOTACOES:
        t = tipo_votacao(casa, descricao, secreta)
        if (t, votos_necessarios(casa, t, prop)) != esperado:
            falhas.append(f"votação {descricao[:60]!r}: esperado {esperado}, veio {(t, votos_necessarios(casa, t, prop))}")
    for aprovacao, descricao, esperado in RESULTADOS:
        if _resultado_camara(aprovacao, descricao) != esperado:
            falhas.append(f"resultado {aprovacao!r} / {descricao!r}: esperado {esperado}, veio {_resultado_camara(aprovacao, descricao)}")
    for nome, esperado in BANCADAS:
        if nome_bancada(nome) != esperado:
            falhas.append(f"bancada {nome!r}: esperado {esperado!r}, veio {nome_bancada(nome)!r}")
    for texto, esperado in ITENS:
        if desfecho_item(texto) != esperado:
            falhas.append(f"item da pauta {texto[:60]!r}: esperado {esperado}, veio {desfecho_item(texto)}")
    for sigla, votos, relato, esperado in PASSAGENS_CAMARA:
        veio = desfecho_passagem("camara", sigla, [{"tipo": t, "res": r} for t, r in votos], relato)
        if veio != esperado:
            falhas.append(f"passagem de {sigla} pela Câmara {votos}: esperado {esperado}, veio {veio}")
    for votos, esperado in REPARTIDAS:
        veio = [(c, len(l)) for c, l in passagens([{"casa": c, "data": d, "res": r} for c, d, r in votos])]
        if veio != esperado:
            falhas.append(f"decisões repartidas em passagens {votos}: esperado {esperado}, veio {veio}")
    for sigla, res, texto, destino, linhas, esperado in PASSAGENS_SENADO:
        veio = desfecho_passagem("senado", sigla, [{"res": res, "texto": texto, "destino": destino, "linhas": linhas}])
        if veio != esperado:
            falhas.append(f"passagem de {sigla} pelo Senado ou pelo Congresso {texto!r}: esperado {esperado}, veio {veio}")
    for nome, curta, data in NORMAS:
        if (norma_curta(nome), data_da_norma(nome)) != (curta, data):
            falhas.append(f"norma {nome!r}: esperado {(curta, data)}, veio {(norma_curta(nome), data_da_norma(nome))}")
    print(f"pauta: {len(ITENS)} relatos da Câmara; resultado de cada projeto: {len(PASSAGENS_CAMARA)} passagens pela Câmara e {len(PASSAGENS_SENADO)} pelo Senado e pelo Congresso")
    print(f"votações: {len(VOTACOES)} tipos, {len(RESULTADOS)} resultados e {len(BANCADAS)} nomes de bancada")
    print(f"o que se votou: {len(DELIB_CAMARA)} decisões da Câmara, {len(CITADAS)} proposições citadas e {len(DESFECHO_SENADO)} desfechos do Senado e do Congresso")
    print(f"regras: {len(EVENTOS)} situações de evento, {len(MANDATOS)} registros de mandato, {len(CAMARA)} tramitações, {len(SENADO)} situações do Senado, {len(PRAZOS) + 1} casos de prazo, "
          f"{len(PROJETOS) + len(MPS)} fases de proposição e {len(ORGAOS)} nomes de órgão")

    hoje = os.path.join(a.recortes, "hoje.json")
    if os.path.exists(hoje):
        h = json.load(open(hoje, encoding="utf-8"))
        pz = json.load(open(os.path.join(a.recortes, "prazos.json"), encoding="utf-8"))
        pauta = json.load(open(os.path.join(a.recortes, "pauta.json"), encoding="utf-8"))
        sem_estado = [e["id"] for e in pauta["eventos"] if e.get("estado") not in ESTADOS]
        if sem_estado:
            falhas.append(f"eventos sem estado: {sem_estado[:5]}")
        # a sessão conjunta vem na agenda das três Casas: aparece uma vez só, como sessão do Congresso, e o dia segue a ordem da hora
        repetida = [e["id"] for e in pauta["eventos"] if e["casa"] != "congresso" and e.get("orgao") == "CN"]
        if repetida:
            falhas.append(f"sessão conjunta repetida na agenda da Câmara ou do Senado: {repetida[:5]}")
        hora_torta = [(e["id"], e["hora"]) for e in pauta["eventos"] if e.get("hora") and not re.fullmatch(r"\d\d:\d\d", e["hora"])]
        if hora_torta:
            falhas.append(f"hora fora do formato 09:30, que muda a ordem do dia: {hora_torta[:5]}")
        na_pauta = [e["id"] for e in h["pauta_hoje"] + h["pauta_semana"] if fora_da_agenda(e["estado"])]
        if na_pauta:
            falhas.append(f"evento cancelado ou adiado na pauta de hoje ou da semana: {na_pauta[:5]}")
        fora_errado = [e["id"] for e in h["fora_hoje"] if not fora_da_agenda(e["estado"]) or e["data"] != h["hoje"]]
        if fora_errado:
            falhas.append(f"evento mantido listado como cancelado: {fora_errado[:5]}")
        do_dia = sum(1 for e in pauta["eventos"] if e["data"] == h["hoje"])
        if do_dia != len(h["pauta_hoje"]) + len(h["fora_hoje"]):
            falhas.append(f"eventos de hoje: {do_dia} na agenda, {len(h['pauta_hoje'])} mantidos e {len(h['fora_hoje'])} cancelados ou adiados")
        resolvidos = {(x["chave"], x["fim"][:10]) for x in pz["sancao"] if x.get("resolvido")}
        alerta = [(p["chave"], p["fim"][:10]) for p in h["prazos_7"]]
        if resolvidos & set(alerta):
            falhas.append(f"prazo já resolvido na lista de alerta: {sorted(resolvidos & set(alerta))}")
        if len(alerta) != len(set(alerta)):
            falhas.append(f"prazo repetido na lista de alerta: {sorted(x for x in set(alerta) if alerta.count(x) > 1)}")
        if any(p["dias"] is None or p["dias"] < 0 or p["dias"] > 7 for p in h["prazos_7"]):
            falhas.append("prazo fora da janela de 7 dias na lista de alerta")
        if any(not 7 < p["dias"] <= 10 for p in h["prazos_folga"]):
            falhas.append("prazo fora da folga de 8 a 10 dias, que serve à página aberta depois da meia-noite")
        pesos = [ORDEM_NIVEL[x["nivel"]] for x in h["andamentos"]]
        if pesos != sorted(pesos):
            falhas.append("andamentos fora da ordem de peso (alto, normal, rotina)")
        sem_rotulo = [x["chave"] for x in h["andamentos"] if not x.get("rotulo")]
        if sem_rotulo:
            falhas.append(f"andamento sem texto: {sem_rotulo[:5]}")
        print(f"recorte de {h['hoje']}: {len(h['pauta_hoje'])} eventos mantidos e {len(h['fora_hoje'])} cancelados ou adiados hoje; "
              f"{len(h['prazos_7'])} prazos em alerta e {len(h['prazos_resolvidos_7'])} já resolvidos; "
              f"{len(h['andamentos'])} proposições com andamento ({pesos.count(0)} de peso, {pesos.count(2)} só de protocolo)")
        # quem precisa de 308, 257, 49 ou 41 votos Sim: o resultado publicado tem de bater com a conta em toda votação
        votacoes = json.load(open(os.path.join(a.recortes, "votacoes.json"), encoding="utf-8"))
        nominais, resultados = votacoes["votacoes"], votacoes["passagens"]
        # a frase de resultado do projeto é a mesma na lista e na página de cada votação, e em O que se votou, quando a passagem dele cabe na semana
        fim = {v["id"]: resultados[v["g"]] for v in nominais if v.get("g") is not None}
        outra = [v for v in fim if (json.load(open(os.path.join(a.recortes, "votacao", f"{v}.json"), encoding="utf-8")).get("fim") or None) != fim[v]]
        if outra:
            falhas.append(f"votação com um resultado do projeto na lista e outro na página: {outra[:5]}")
        semanas = {os.path.basename(f)[:-5]: json.load(open(f, encoding="utf-8")) for f in glob.glob(os.path.join(a.recortes, "semana", "*.json"))}
        dias = {}
        for s, d in semanas.items():
            for x in d["materias"]:
                for c in x["casas"]:
                    dias.setdefault((x["k"], c["casa"]), set()).add(dt.date.fromisoformat(s))
        iguais, outra = 0, []
        for s, d in semanas.items():
            for x in d["materias"]:
                for c in x["casas"]:
                    frases = [fim[v["id"]] for e in c["ev"] for v in e.get("v") or [] if v["id"] in fim]
                    perto = any(0 < abs((o - dt.date.fromisoformat(s)).days) <= 35 for o in dias[(x["k"], c["casa"])])   # a urgência numa semana, o texto noutra
                    iguais += sum(f == c["fim"] for f in frases)
                    if not perto and any(f != c["fim"] for f in frases):
                        outra.append((s, x["k"], c["fim"], frases[0]))
        print(f"resultado do projeto: {len(resultados)} passagens com votação nominal; {iguais} de {len(fim)} votações com a mesma frase na lista e em O que se votou")
        if outra or iguais < 0.9 * len(fim):
            falhas.append(f"projeto com um resultado na lista de votações e outro em O que se votou: {outra[:5]}")
        com_min = [v for v in nominais if v.get("min") and v.get("res")]
        torta = [v["id"] for v in com_min if (v["s"] >= v["min"]) != (v["res"] in SIM_VENCEU)]
        if torta:
            falhas.append(f"resultado que não bate com os votos necessários: {torta[:5]}")
        print(f"votos necessários: {len(com_min)} votações de PEC e de PLP conferidas")
        carteira = json.load(open(os.path.join(a.recortes, "proposicoes.json"), encoding="utf-8"))["proposicoes"]
        # o calendário da Hoje: em cada data, o mesmo número de prazos do alerta; e a conta por tempo sem registro novo fecha com a carteira
        quadro, por_data, em_alerta = h["quadro"], {}, {}
        for x in quadro["dias"]:
            if x[1] != "outro":
                por_data[x[0]] = por_data.get(x[0], 0) + 1
        for p in h["prazos_7"]:
            em_alerta[p["fim"][:10]] = em_alerta.get(p["fim"][:10], 0) + 1
        torta = {d: (n, por_data.get(d, 0)) for d, n in em_alerta.items() if por_data.get(d, 0) != n}
        if torta or any(len(x) != 8 or x[0] > quadro["ate"] for x in quadro["dias"]):
            falhas.append(f"calendário de prazos diferente do alerta (data: alerta, calendário) ou fora do formato: {torta}")
        nas_casas = sum(1 for x in carteira if x["fase"] in ("Câmara", "Senado") and x["ult"])
        if sum(quadro["sem_registro"]) != nas_casas:
            falhas.append(f"projetos por tempo sem registro novo: soma {sum(quadro['sem_registro'])}, e a carteira tem {nas_casas} na Câmara e no Senado")
        fora = sorted({x["fase"] for x in carteira} - set(FASES))
        if fora:
            falhas.append(f"fase desconhecida na carteira: {fora}")
        parada = [x["chave"] for x in carteira if x["fase"] in EM_ANDAMENTO
                  and (x.get("sit") or "").strip().lower() in ("retirado pelo(a) autor(a)", "arquivada", "transformado em norma jurídica", "perdeu a eficácia")]
        if parada:
            falhas.append(f"proposição com desfecho contada como em andamento: {parada[:5]}")
        # a ficha de cada proposição: todo prazo e todo veto leva a uma, o número antigo leva à do atual, o texto de conversão segue
        # a medida provisória dele, e o que tem veto total segue o veto
        fichas = {}
        for f in glob.glob(os.path.join(a.recortes, "prop", "*.json")):
            fichas.update(json.load(open(f, encoding="utf-8")))
        inteira = lambda k: "ficha" not in fichas.get(k, {"ficha": 1})
        citadas = {x["chave"] for l in ("mpvs", "sancao", "outros") for x in pz[l] if x.get("chave")} | {v["materia_vetada"] for v in pz["vetos"] if v.get("materia_vetada")}
        vazias = sorted(k for k in citadas if not inteira(k))
        if vazias:
            falhas.append(f"prazo ou veto que leva a uma página vazia: {vazias[:5]}")
        sem_ficha = [v["id"] for v in nominais if v.get("prop") and not inteira(v["prop"])]
        if sem_ficha:
            falhas.append(f"votação que leva a uma página vazia: {sem_ficha[:5]}")
        # o link de quem apresentou leva a uma ficha que existe
        autores = {x["pid"] for p in fichas.values() for x in p.get("autores") or [] if x.get("pid")}
        sem_ficha = sorted(x for x in autores if not os.path.exists(os.path.join(a.recortes, "parlamentar", f"{x}.json")))
        if sem_ficha or not any(x.startswith("senado-") for x in autores):
            falhas.append(f"quem apresentou, sem ficha para abrir: {sem_ficha[:5] or 'nenhum senador ligado à ficha dele'}")
        # a PEC do ajuste fiscal foi votada na Câmara no registro de outra, apensada; a da reforma tributária tem o registro das duas Casas
        ajuste, tributaria = fichas.get("PEC-26-2026") or {}, fichas.get("PEC-45-2019") or {}
        if sum(v["casa"] == "camara" for v in ajuste.get("votacoes") or []) < 12:
            falhas.append("PEC 26/2026: faltam votações da Câmara, registradas na proposição apensada")
        if not (tributaria.get("camara") and tributaria.get("senado")) or (tributaria.get("autores") or [{}])[0].get("nome") != "Baleia Rossi":
            falhas.append(f"PEC 45/2019: sem o registro das duas Casas ou sem quem apresentou: {tributaria.get('autores')}")
        soltas = [k for k, p in fichas.items() for x in (p.get("ficha"), p.get("virou"), p.get("mp")) if x and not inteira(x)]
        if soltas:
            falhas.append(f"número que leva a uma página vazia: {soltas[:5]}")
        fim_mp = {"Convertida em lei": "Norma jurídica"}
        com_mp = [(k, p["fase"], fichas[p["mp"]]["fase"]) for k, p in fichas.items() if p.get("mp") and inteira(p["mp"])]
        fora_da_mp = [x for x in com_mp if x[2] != "Em tramitação" and x[1] != fim_mp.get(x[2], x[2])]
        if fora_da_mp:
            falhas.append(f"texto de conversão com desfecho diferente do da medida provisória: {fora_da_mp[:5]}")
        vetadas = [(k, p["fase"], p.get("sit"), p["veto"]["resultado"]) for k, p in fichas.items() if (p.get("veto") or {}).get("resultado") and p["fase"] != "Norma jurídica"]
        fora_do_veto = [x for x in vetadas if (x[1], x[2]) != VETO_TOTAL[x[3]]]
        totais = {v["materia_vetada"] for v in pz["vetos"] if v["total"] and v.get("materia_vetada")}
        fora_do_veto += [(k, fichas[k]["fase"]) for k in sorted(totais) if inteira(k) and fichas[k]["fase"] != "Congresso"]
        if fora_do_veto:
            falhas.append(f"projeto com veto total fora da situação do veto: {fora_do_veto[:5]}")
        print(f"votações: {len(nominais)} nominais, {sum(not v.get('prop') for v in nominais)} sem ficha para abrir; {len(autores)} parlamentares ligados ao que apresentaram")
        print(f"fichas: {len(citadas)} proposições citadas por prazo ou veto, todas com página; {sum('ficha' in p for p in fichas.values())} números antigos; "
              f"{len(com_mp)} textos de conversão com a medida provisória; {len(vetadas) + len(totais)} projetos com veto total")
        mps_andando = {x["chave"] for x in carteira if x["tipo"] == "MPV" and x["fase"] == "Em tramitação"}
        com_prazo = {x["chave"] for x in pz["mpvs"]}
        if mps_andando - com_prazo:
            falhas.append(f"MP em tramitação na carteira e fora da lista de prazos: {sorted(mps_andando - com_prazo)[:5]}")
        # nenhum registro interno da Câmara chega à tela como a fonte manda
        ban = json.load(open(os.path.join(a.recortes, "bancadas.json"), encoding="utf-8"))
        frases = [(m["id"], m["evento"]) for m in h["mudancas"] if "evento" in m] + [(m["id"], m["motivo"]) for m in ban["camara"]["afastamentos"]]
        pessoas = {os.path.basename(f)[:-5]: json.load(open(f, encoding="utf-8")) for f in glob.glob(os.path.join(a.recortes, "parlamentar", "*.json"))}
        for pid, p in pessoas.items():
            frases += [(pid, e["texto"]) for e in p.get("eventos") or []] if pid.startswith("camara-") else []
        crus = [x for x in frases if not x[1] or " - " in x[1] or re.search(r"\b[A-ZÇÃÕÊÂ]{5,}\b", x[1])]
        if crus:
            falhas.append(f"registro do mandato sem tradução: {crus[:5]}")
        # o histórico embaixo da foto: cargo atual só para quem está de licença, e uma candidatura por ano (a suplementar é outra eleição)
        historicos = {pid: p["trajetoria"] for pid, p in pessoas.items() if p.get("trajetoria")}
        atuais = [(pid, k[:2]) for pid, t in historicos.items() for k in t["k"] if k[4] is None and pessoas[pid].get("situacao") != "Licença"]
        if atuais:
            falhas.append(f"cargo do Executivo como atual para quem não está de licença: {atuais[:5]}")
        duas = [(pid, c[0]) for pid, t in historicos.items() for i, c in enumerate(t["c"]) if any(c[0] == x[0] and not c[7] and not x[7] for x in t["c"][:i])]
        if duas:
            falhas.append(f"duas candidaturas da mesma pessoa no mesmo ano: {duas[:5]}")
        sem_historico = sorted(set(pessoas) - {pid for pid, t in historicos.items() if t["c"]})
        if historicos and len(sem_historico) > len(pessoas) * 0.02:
            falhas.append(f"{len(sem_historico)} fichas sem candidatura no histórico, como {sem_historico[:5]}")
        # no Senado, a PEC conta para quem assinou primeiro: as outras 26 assinaturas exigidas não dizem quem propõe
        pecs = [(pid, x["chave"]) for pid, p in pessoas.items() if pid.startswith("senado-") for x in p.get("autorias") or [] if x["chave"].startswith("PEC-") and not x["primeiro"]]
        if pecs:
            falhas.append(f"PEC contada como autoria de senador que só assinou: {pecs[:5]}")
        print(f"fichas: {len(pessoas)} parlamentares, {len(pessoas) - len(sem_historico)} com candidaturas no histórico e {sum(len(t['k']) for t in historicos.values())} cargos no Executivo")
        estranhos = sorted({x[1] for x in frases if "(" in x[1]})
        print(f"mandatos: {len(frases)} movimentos em frase" + (f"; motivo que a tabela não conhece: {estranhos}" if estranhos else ""))
        em_and = sum(1 for x in carteira if x["fase"] in EM_ANDAMENTO)
        print(f"carteira do Executivo: {len(carteira)} proposições, {em_and} em andamento e {len(carteira) - em_and} com desfecho")
    else:
        print(f"recortes não encontrados em {a.recortes}: conferidas só as regras")

    for f in falhas:
        print("ERRO", f)
    print("leitura conferida, sem diferença" if not falhas else f"{len(falhas)} diferença(s)")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
