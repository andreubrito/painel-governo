"""CAUC: a situação de cada estado e município nos requisitos fiscais para receber transferências voluntárias da União.

Serviço (testado em 29/12/2026): conjunto "cauc" do Tesouro Transparente, com um CSV dos estados e do DF e outro dos municípios,
trocados todo dia útil por volta das 8h. O endereço dos arquivos vem da ficha do conjunto, pelo nome de cada um:
  https://www.tesourotransparente.gov.br/ckan/api/3/action/package_show?id=cauc

O arquivo traz a data da pesquisa na primeira linha, o cabeçalho na quarta, uma linha por ente e, no fim, a lista dos requisitos com o
nome oficial. Pelos metadados do Tesouro, a célula com data diz até quando vale a comprovação; "!" diz que o CAUC não conseguiu a
informação que comprova o requisito; "Desabilitado", que o item não está disponível no dia, para nenhum ente. O extrato do CAUC chama
o "!" de "a comprovar": quem administra pode comprovar por documento, direto ao órgão que repassa.
"""
import csv
import datetime as dt
import os
import re
from collections import Counter

from .arquivos import copiar_anterior, resumo_anterior
from .http import FalhaDeColeta, baixar, gravar_json, json_de

FICHA = "https://www.tesourotransparente.gov.br/ckan/api/3/action/package_show?id=cauc"
ARQUIVOS = {"estados": "Relatório da situação dos estados e do DF no CAUC", "municipios": "Relatório da situação dos municípios no CAUC"}
CODIGO = re.compile(r"\d(\.\d){1,2}")
PENDENTE, FORA = "!", "Desabilitado"


def _ler(corpo, de):
    """(data da pesquisa, {código do IBGE: [itens a comprovar]}, {item: nome oficial}, itens fora do ar)."""
    linhas = list(csv.reader(corpo.decode("latin-1").splitlines(), delimiter=";"))
    data = re.search(r"Data da Pesquisa: (\d\d)/(\d\d)/(\d{4})", " ".join(linhas[0]) if linhas else "")
    cab = next((k for k, x in enumerate(linhas[:8]) if "Código IBGE" in x), None)
    if not data or cab is None:
        raise FalhaDeColeta(f"CAUC: o arquivo dos {de} mudou de formato")
    ci, itens = linhas[cab].index("Código IBGE"), [(k, x) for k, x in enumerate(linhas[cab]) if CODIGO.fullmatch(x)]
    entes, nomes, fora, estranhos = {}, {}, Counter(), Counter()
    for x in linhas[cab + 1:]:
        if len(x) == len(linhas[cab]) and x[ci].isdigit():
            entes[x[ci]] = [cod for k, cod in itens if x[k] == PENDENTE]
            fora.update(cod for k, cod in itens if x[k] == FORA)
            estranhos.update(x[k] for k, _ in itens if x[k] not in (PENDENTE, FORA) and not re.fullmatch(r"\d\d/\d\d/\d\d", x[k]))
        elif len(x) >= 2 and CODIGO.fullmatch(x[0]):
            nomes[x[0]] = re.sub(r"\s+", " ", x[1]).strip()
    if estranhos:
        raise FalhaDeColeta(f"CAUC: valor desconhecido no arquivo dos {de}: {', '.join(repr(v) for v in list(estranhos)[:3])}")
    return "-".join(reversed(data.groups())), entes, {cod: nomes.get(cod) or cod for _, cod in itens}, sorted(c for c, n in fora.items() if n == len(entes))


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    recursos = {(r.get("name") or "").strip(): r for r in json_de(FICHA)["result"]["resources"]}
    if faltam := [n for n in ARQUIVOS.values() if n not in recursos]:
        raise FalhaDeColeta(f"CAUC: a ficha do conjunto não traz {' nem '.join(faltam)}")
    versao = " ".join(str(recursos[n].get("last_modified")) for n in ARQUIVOS.values())
    ant = resumo_anterior(base_anterior)
    if ant.get("versao") == versao and copiar_anterior(base_anterior, destino):
        log(f"  CAUC: sem arquivo novo desde {ant['em']}")
        return ant | {"consultado_em": hoje.isoformat(), "sem_mudanca": True}
    por_de, itens, datas, fora = {}, {}, set(), set()
    for de, nome in ARQUIVOS.items():
        data, por_de[de], nomes, sem = _ler(baixar(recursos[nome]["url"], tempo=120, cabecalhos={"Accept": "*/*"}), de)
        itens |= nomes
        fora |= set(sem)
        datas.add(data)
    if len(datas) > 1:
        raise FalhaDeColeta(f"CAUC: os dois arquivos são de dias diferentes ({' e '.join(sorted(datas))})")
    em = datas.pop()
    # Requisito a comprovar para todos os estados e todas as prefeituras é o serviço que ainda não tem o dado do ano, não o ente: no arquivo
    # de 01/01/2027, o mínimo de gastos com saúde veio assim para os 5.596. Fica de fora da conta, como o "Desabilitado", e aparece em /dados.
    listas = [x for lidos in por_de.values() for x in lidos.values()]
    todos = sorted(set.intersection(*map(set, listas))) if listas else []
    por_de = {de: {k: [c for c in x if c not in todos] for k, x in lidos.items()} for de, lidos in por_de.items()}
    entes, n = {k: x for lidos in por_de.values() for k, x in lidos.items()}, {}
    for de, lidos in por_de.items():
        n[de], n[f"{de}_com"] = len(lidos), sum(1 for x in lidos.values() if x)
    avisos = [f"o requisito {c} ({itens.get(c, c)}) veio a comprovar para todos os estados e prefeituras no arquivo de {dt.date.fromisoformat(em):%d/%m/%Y}; fica de fora da conta"
              for c in todos]
    gravar_json(os.path.join(destino, "cauc.json"), {"em": em, "itens": itens, "fora": sorted(fora), "para_todos": todos, "entes": entes})
    log(f"  CAUC de {em}: {n['municipios_com']} de {n['municipios']} municípios e {n['estados_com']} de {n['estados']} estados com algum requisito a comprovar"
        + (f" (fora da conta, a comprovar para todos: {', '.join(todos)})" if todos else ""))
    return n | {"em": em, "itens": len(itens), "fora": sorted(fora), "para_todos": todos, "versao": versao, "consultado_em": hoje.isoformat(), "avisos": avisos}
