"""Confere as regras fixas de leitura da tela Hoje e da Pauta (recortes/leitura.py).

Uso: python testes/conferir_leitura.py [--recortes dados/recortes]
Sai com código 1 se alguma regra der leitura diferente da esperada.

Duas conferências:
1. As regras, com textos reais das fontes (agenda e tramitação da Câmara, situação de matérias e prazos do Senado e do
   Congresso; amostra de 01/12/2026).
2. Se a pasta de recortes existir, o resultado no recorte de Hoje: nada cancelado ou adiado na pauta do dia e da semana,
   nenhum prazo resolvido ou repetido na lista de alerta, andamentos em ordem de peso.
"""
import argparse
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from recortes.leitura import (ESTADOS, ORDEM_NIVEL, andamento_camara, andamento_senado, estado_evento,  # noqa: E402
                              fora_da_agenda, prazo_resolvido, sem_repeticao)

# situação do evento como a Casa manda → estado
EVENTOS = [
    ("Convocada", "marcada"), ("Agendada", "marcada"), (None, "marcada"), ("", "marcada"),
    ("Em Andamento", "andamento"), ("Suspensa", "andamento"),
    ("Encerrada", "encerrada"), ("Encerrada (Final)", "encerrada"), ("Encerrada (Termo)", "encerrada"), ("Realizada", "encerrada"),
    ("Adiada", "adiada"),
    ("Cancelada", "cancelada"), ("Sessão não realizada", "cancelada"),
]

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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recortes", default=os.path.join(RAIZ, "dados", "recortes"))
    a = ap.parse_args()
    falhas = []

    for situacao, esperado in EVENTOS:
        if estado_evento(situacao) != esperado:
            falhas.append(f"evento {situacao!r}: esperado {esperado}, veio {estado_evento(situacao)}")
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
    ])
    if [x["identificacao"] for x in dup] != ["PL 4767/2020", "PL 3220/2019 (Substitutivo-CD)", "PLP 230/2025"]:
        falhas.append(f"prazo repetido: ficou {[x['identificacao'] for x in dup]}")
    print(f"regras: {len(EVENTOS)} situações de evento, {len(CAMARA)} tramitações, {len(SENADO)} situações do Senado e {len(PRAZOS) + 1} casos de prazo")

    hoje = os.path.join(a.recortes, "hoje.json")
    if os.path.exists(hoje):
        h = json.load(open(hoje, encoding="utf-8"))
        pz = json.load(open(os.path.join(a.recortes, "prazos.json"), encoding="utf-8"))
        pauta = json.load(open(os.path.join(a.recortes, "pauta.json"), encoding="utf-8"))
        sem_estado = [e["id"] for e in pauta["eventos"] if e.get("estado") not in ESTADOS]
        if sem_estado:
            falhas.append(f"eventos sem estado: {sem_estado[:5]}")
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
        pesos = [ORDEM_NIVEL[x["nivel"]] for x in h["andamentos"]]
        if pesos != sorted(pesos):
            falhas.append("andamentos fora da ordem de peso (alto, normal, rotina)")
        sem_rotulo = [x["chave"] for x in h["andamentos"] if not x.get("rotulo")]
        if sem_rotulo:
            falhas.append(f"andamento sem texto: {sem_rotulo[:5]}")
        print(f"recorte de {h['hoje']}: {len(h['pauta_hoje'])} eventos mantidos e {len(h['fora_hoje'])} cancelados ou adiados hoje; "
              f"{len(h['prazos_7'])} prazos em alerta e {len(h['prazos_resolvidos_7'])} já resolvidos; "
              f"{len(h['andamentos'])} proposições com andamento ({pesos.count(0)} de peso, {pesos.count(2)} só de protocolo)")
    else:
        print(f"recortes não encontrados em {a.recortes}: conferidas só as regras")

    for f in falhas:
        print("ERRO", f)
    print("leitura conferida, sem diferença" if not falhas else f"{len(falhas)} diferença(s)")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
