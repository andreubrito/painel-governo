"""Confere o sentido do sim e do não em cada votação nominal (recortes/em_jogo.py). Trocar um pelo outro é o erro que a página não pode ter.

Uso: python testes/conferir_em_jogo.py [--recortes dados/recortes]
Sai com código 1 se alguma regra der sentido diferente do esperado.

1. As regras, com textos reais da Câmara e do Senado, de 2023 a 2026, lidos em 30/12/2026.
2. Se a pasta de recortes existir, todas as votações publicadas: onde a regra diz que o sim mantinha o trecho, "Mantido o texto" só pode ter saído
   com mais votos Sim, e "Suprimido o texto" com menos do que o necessário; o mesmo com a emenda aprovada e a rejeitada.
"""
import argparse
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from recortes.em_jogo import em_jogo, textos  # noqa: E402

# tipo, Casa, proposição, descrição oficial, frase da Mesa, pedido do requerimento → começo do sim, começo do não
CASOS = [
    ("destaque", "camara", "PLP-226-2025", "Mantido o texto. Sim: 400; Não: 13.", "Votação do DTQ 1 (NOVO): Destaque para Votação em Separado do inciso I do § 2º do art. 2º. (161, I).", None,
     "mantinha o trecho", "retirava o trecho"),
    ("destaque", "camara", "PEC-3-2021", "Suprimido o texto. Sim: 296; Não: 174.", "Votação do DTQ 16 (NOVO): Destaque para Votação em Separado da expressão \"secreta\" contida no §3° do art. 53. (161, I)", None,
     "mantinha o trecho", "retirava o trecho"),
    ("destaque", "camara", "PL-1-2025", "Mantido o texto. Sim: 300; Não: 100.", None, None, "mantinha o trecho", "retirava o trecho"),   # a do dia, ainda sem a frase
    ("emenda", "camara", "PL-5230-2023", "Rejeitada a Emenda de Plenário nº 40. Sim: 35; não: 375.", "Votação do DTQ 5: Bloco Fdr PSOL-REDE (Psol): Emenda de plenário n° 40 (art. 161, II).", None,
     "aprovava a emenda", "rejeitava a emenda"),
    ("emenda", "camara", "PL-1625-2026", "Resultado. Sim: 182; Não: 182.", "Votação do DTQ 2 (PL): Destaque de Emenda de Plenário n. 2. (161, II).", None, "aprovava a emenda", "rejeitava a emenda"),
    ("emenda", "senado", "PL-6461-2019", "Votação nominal da Emenda nº 16 ao Projeto de Lei nº 6.461, de 2019, destacada.", None, None, "aprovava a emenda", "rejeitava a emenda"),
    ("emenda", "camara", "PLP-321-2026", "Rejeitadas as Emendas de Plenário ao Substitutivo.", "Votação das Emendas de Plenário ao Substitutivo, com parecer pela rejeição.", None,
     "aprovava as emendas que o relator tinha recusado", "deixava o texto do relator"),
    ("texto", "camara", "PL-10-2025", "Aprovada a Subemenda Substitutiva Global ao Projeto de Lei nº 10, de 2025.", None, None, "aprovava a versão do relator para o projeto", "rejeitava essa versão"),
    ("texto", "senado", "MPV-1-2025", "Votação nominal da Medida Provisória nº 1.", None, None, "aprovava a medida provisória", "rejeitava a medida provisória"),
    ("turno1", "camara", "PEC-1-2025", "Aprovada, em primeiro turno, a Proposta de Emenda à Constituição.", None, None, "aprovava a mudança na Constituição em primeiro turno", "rejeitava"),
    ("urgencia", "camara", "PL-10-2025", "Aprovado o Requerimento de Urgência (Art. 155 do RICD).", None, None, "dava urgência", "mantinha a tramitação normal"),
    ("emendas_senado", "camara", "PL-10-2025", "Aprovado o Substitutivo do Senado Federal ao Projeto de Lei nº 10, de 2025.", None, None, "trocava o texto da Câmara pela versão do Senado", "mantinha o texto que a Câmara"),
    ("indicacao", "senado", None, "Mensagem nº 91, de 2025.", None, None, "aprovava o nome", "rejeitava o nome"),
    ("pressupostos", "camara", "MPV-1-2025", "Aprovado o parecer pelo atendimento dos pressupostos constitucionais de relevância e urgência.", None, None, "reconhecia que a medida provisória era urgente", "rejeitava a medida provisória"),
    ("pressupostos", "camara", "MPV-1-2025", "Aprovado o parecer pelo não atendimento dos pressupostos constitucionais das emendas.", None, None, "deixava de fora as emendas", "permitia votar"),
    ("requerimento", "camara", "PL-10-2025", "Rejeitado o Requerimento.", None, "Requerimento do Dep X, que solicita a retirada de pauta deste Projeto de Lei", "tirava o projeto da pauta", "deixava o projeto na pauta"),
    ("requerimento", "camara", "PL-10-2025", "Rejeitado o Requerimento.", None, "Requerimento que solicita o adiamento da votação por duas sessões", "adiava a votação por duas sessões", "seguia com a votação"),
    ("requerimento", "camara", "PL-10-2025", "Aprovado o Requerimento.", None, "Requerimento que solicita o encerramento da discussão", "encerrava o debate", "mantinha o debate"),
    ("requerimento", "camara", "PL-10-2025", "Aprovado o Requerimento.", None, None, "aprovava o requerimento", "rejeitava o requerimento"),
]
_VENCEU = re.compile(r"^\W*(?:Mantid[oa]s? o|Aprovad[oa]s? (?:a|as|o|os) (?:parte da )?(?:sub)?emendas?)\b", re.I)
_PERDEU = re.compile(r"^\W*(?:Suprimid[oa]s? o|Rejeitad[oa]s? (?:a|as|o|os) (?:(?:sub)?emendas?|destaques?))\b", re.I)


def regras():
    erros = 0
    for tipo, casa, prop, desc, frase, objeto, sim, nao in CASOS:
        r = em_jogo(tipo, casa, prop, desc, frase, objeto) or {}
        if not (r.get("sim") or "").startswith(sim) or not (r.get("nao") or "").startswith(nao):
            erros += 1
            print(f"ERRO {tipo}, {desc[:60]}: sim {r.get('sim')!r}, não {r.get('nao')!r}")
    ia = {"titulo": "Teto anual", "trecho": "limita a despesa a R$ 3 bilhões ao ano", "fonte": ["texto", "2026-11-19", "https://x"]}
    a = em_jogo("destaque", "camara", "PLP-1-2026", "Mantido o texto.", "Destaque para Votação em Separado do art. 6º", None, ia)
    b = em_jogo("emenda", "camara", "PLP-1-2026", "Rejeitada a Emenda nº 2.", "Votação do DTQ 2: Emenda de Plenário nº 2", None, ia)
    if (a["sim"], a["nao"], b["sim"], b["nao"]) != ("mantinha o trecho que limita a despesa a R$ 3 bilhões ao ano", "retirava esse trecho",
                                                    "aprovava a emenda que limita a despesa a R$ 3 bilhões ao ano", "rejeitava essa emenda"):
        erros += 1
        print("ERRO na montagem com o trecho escrito:", a, b)
    print(f"regras: {len(CASOS) + 1} casos, {erros} errados")
    return erros


def publicadas(pasta):
    erros, com, conferidas, escritas = 0, 0, 0, textos()
    with open(os.path.join(pasta, "votacoes.json"), encoding="utf-8") as f:
        lista = json.load(f)["votacoes"]
    for x in lista:
        with open(os.path.join(pasta, "votacao", x["id"] + ".json"), encoding="utf-8") as f:
            v = json.load(f)
        j = v.get("jogo")
        if not j:
            continue
        com += 1
        if x["id"] in escritas and x["tp"] in ("destaque", "emenda", "outro") and escritas[x["id"]]["trecho"].rstrip(".") not in j["sim"]:
            erros += 1
            print("ERRO", x["id"], "tem texto escrito, e a página não o mostra")
        if not re.match(r"mantinha o trecho|aprovava (?:a|as) emendas?\b", j["sim"]):
            continue
        desc, m = v.get("descricao") or "", re.search(r"Sim:?\s*(\d+)[;,.]?\s*n[ãa]o:?\s*(\d+)", v.get("descricao") or "", re.I)
        sim, nao = (int(m[1]), int(m[2])) if m else (x["s"], x["n"])
        venceu = sim >= x["min"] if x.get("min") else sim > nao
        if _VENCEU.match(desc) or _PERDEU.match(desc):
            conferidas += 1
            if venceu != bool(_VENCEU.match(desc)) and sim != nao:
                erros += 1
                print(f"ERRO {x['id']} ({x['rot']}): {desc[:110]} | sim: {j['sim'][:60]}")
    print(f"publicadas: {com} de {len(lista)} votações com o que estava em jogo; {conferidas} destaques e emendas com o sentido igual ao do resultado oficial, {erros} erros")
    if com < 0.9 * len(lista):
        erros += 1
        print("ERRO: menos de 90% das votações com o que estava em jogo")
    return erros


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--recortes")
    a = ap.parse_args()
    e = regras()
    if a.recortes and os.path.exists(os.path.join(a.recortes, "votacoes.json")):
        e += publicadas(a.recortes)
    sys.exit(1 if e else 0)
