"""Requisitos fiscais do CAUC nas fichas de cidade e de estado (pedido do André de 29/12/2026, com o dossiê de uma folha).

O arquivo do Tesouro diz, para cada ente, quais requisitos o serviço não conseguiu comprovar no dia (coleta/cauc.py). A ficha mostra só
isso, com o nome que o próprio extrato usa, "a comprovar": não é uma lista de dívidas, e o requisito pode ser comprovado por documento,
direto ao órgão que repassa. Brasília e Fernando de Noronha não estão no arquivo dos municípios, porque não têm prefeitura.
"""
import json
import os
from collections import Counter

# O nome oficial é longo ("Encaminhamento do Anexo 8 do Relatório Resumido de Execução Orçamentária ao Siope"). Na tela vai o curto; o
# oficial fica no CSV. Requisito novo na fonte aparece com o nome oficial até ganhar uma linha aqui.
CURTOS = {
    "1.1": "Tributos, previdência e dívida ativa da União", "1.2": "Precatórios", "1.3": "FGTS", "1.4": "Empréstimos com a União",
    "1.5": "Cadin, o cadastro de dívidas com órgãos federais",
    "2.1.1": "Prestação de contas de convênios no Siafi", "2.1.2": "Prestação de contas de convênios no Transferegov",
    "3.1.1": "Publicação do relatório de gestão fiscal", "3.1.2": "Envio do relatório de gestão fiscal ao Tesouro",
    "3.2.1": "Publicação do relatório da execução do orçamento", "3.2.2": "Envio do relatório da execução do orçamento ao Tesouro",
    "3.2.3": "Envio dos gastos com educação ao Siope", "3.2.4": "Envio dos gastos com saúde ao Siops", "3.3": "Envio das contas anuais",
    "3.4.1": "Envio dos saldos contábeis do mês", "3.4.2": "Envio dos saldos contábeis do fim do ano",
    "3.5": "Cadastro da dívida pública", "3.6": "Transparência do orçamento na internet", "3.7": "Sistema único de administração financeira (Siafic)",
    "4.1": "Cobrança dos impostos próprios", "4.2": "Regularidade da previdência dos servidores", "4.3": "Regularidade dos incentivos fiscais",
    "5.1": "Mínimo de gastos com educação", "5.2": "Mínimo de gastos com saúde", "5.3": "Limite das parcerias público-privadas",
    "5.4": "Limite das operações de crédito", "5.5": "Fundeb: mínimo para profissionais da educação",
    "5.6": "Fundeb: mínimo em despesas de capital", "5.7": "Fundeb: metade do VAAT na educação infantil", "5.8": "Fundeb: contribuição do estado"}


def ler(base):
    """O arquivo da coleta, ou None quando a fonte ainda não foi lida."""
    arq = os.path.join(base, "cauc", "cauc.json")
    if not os.path.exists(arq):
        return None
    with open(arq, encoding="utf-8") as f:
        return json.load(f)


def itens(d):
    """{código: [nome curto, nome oficial]}, na ordem do extrato."""
    return {c: [CURTOS.get(c, n), n] for c, n in d["itens"].items()}


def conta(d, ids):
    """As prefeituras de um estado ou do país: {"n": quantas estão no arquivo, "com": quantas têm algum requisito a comprovar, "itens":
    {código: quantas}, do mais comum ao menos comum}."""
    no_arquivo = [d["entes"][i] for i in ids if i in d["entes"]]
    return {"n": len(no_arquivo), "com": sum(1 for x in no_arquivo if x), "itens": dict(Counter(c for x in no_arquivo for c in x).most_common())}
