"""Confere as regras da área Governo que não dependem do dado do dia (tratamento/pastas.py e tratamento/pedidos.py), com pessoas fictícias.

Uso: python testes/conferir_governo.py
Sai com código 1 se alguma regra der resposta diferente da esperada.

1. Troca de ministro: quem está à frente vem do registro oficial. O anúncio aparece até a posse, sai quando o registro traz a pessoa e não fica
   para sempre se o registro não mudar. É o que faz a troca entrar pela atualização dos dados, sem mexer na página. Quem sai continua ligado aos
   pedidos do seu tempo.
2. Pasta criada, renomeada ou extinta no cadastro do governo entra, muda de nome ou sai sozinha, mesmo sem linha em textos/governo/pastas.json.
3. A quem se dirige cada pedido de convocação: quem é chamado, e não o assunto; mais de um ministro; só pelo nome; pasta que ainda não existia.
4. O que diz a mensagem de indicação ao Senado: nome, cargo e grupo.
5. Os arquivos de textos/governo: cada pasta citada existe, e todo nome escrito à mão tem fonte, endereço e data.
"""
import datetime as dt
import json
import os
import re
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from coleta.governo import quem_saiu  # noqa: E402
from tratamento.pastas import DIAS_DO_ANUNCIO, TEXTOS, Pastas  # noqa: E402

POSSE = dt.date(2027, 1, 5)
CADASTRO = [(1, "Ministério da Saúde", "MS"), (2, "Ministério da Fazenda", "MF"), (3, "Ministério da Educação", "MEC"), (4, "Ministério da Justiça", "MJ"), (5, "Ministério da Segurança Pública", "MSP")]
CONFIG = {"1": {"slug": "saude", "curto": "Saúde", "orcamento": "36000", "eagendas": 10, "cita": "saude"}, "2": {"slug": "fazenda", "curto": "Fazenda", "eagendas": 20, "cita": "fazenda"},
          "3": {"slug": "educacao", "curto": "Educação", "eagendas": 30, "cita": "educacao"}, "4": {"slug": "justica", "curto": "Justiça", "eagendas": 40, "cita": "justica"},
          "5": {"slug": "seguranca-publica", "curto": "Segurança Pública", "eagendas": 50, "cita": "seguranca publica", "desde": "2026-12-03", "antes": "justica"}}
FATOS = {"assume": POSSE.isoformat(), "confirmados": [{"pasta": "justica", "nome": "Rosa Fictícia", "desde": "2026-12-03", "interino": True, "fonte": "Diário Oficial", "url": "https://exemplo.gov.br", "data": "2026-12-03"}],
         "anunciados": [{"pasta": "saude", "nome": "Ana Inventada", "fonte": "Agência", "url": "https://exemplo.gov.br", "data": "2026-12-20"},
                        {"pasta": "fazenda", "nome": "Bruno Imaginário", "fonte": "Agência", "url": "https://exemplo.gov.br", "data": "2026-12-20"}],
         "novas": [{"nome": "Ministério das Hipóteses", "titular": "Caio Suposto", "fonte": "Agência", "url": "https://exemplo.gov.br", "data": "2026-12-20"}],
         "antigos": [{"nome": "Davi Passado", "pasta": "educacao", "ate": "2025-06-30"}]}
REGISTRO = [(10, "Ministério da Saúde", "ANA INVENTADA DA SILVA", "2025-03-10"), (20, "Ministério da Fazenda", "Elisa Quimera", "2023-01-01"), (30, "Ministério da Educação", "Fábio Utopia", "2025-07-01")]


def do_registro(linhas):
    return [{"orgao": o, "orgao_nome": n, "nome": p, "desde": d} for o, n, p, d in linhas]


def montar(base, hoje, cadastro=CADASTRO, registro=REGISTRO, fatos=FATOS, parl=None, antes=()):
    """As pastas como a rotina as vê num dia, com um cadastro e um registro escritos aqui."""
    for pasta, nome, dado in (("ministerios", "ministerios.json", {"pastas": [{"cod": c, "nome": n, "sigla": s} for c, n, s in cadastro], "ligadas": [[90, "Agência Nacional de Fantasia", "ANF", 1]]}),
                              ("titulares", "titulares.json", {"em": hoje.isoformat(), "titulares": do_registro(registro), "antes": list(antes)})):
        os.makedirs(os.path.join(base, pasta), exist_ok=True)
        with open(os.path.join(base, pasta, nome), "w", encoding="utf-8") as f:
            json.dump(dado, f)
    for nome, dado in (("pastas.json", CONFIG), ("titulares.json", fatos), ("nomes.json", {})):
        with open(os.path.join(base, nome), "w", encoding="utf-8") as f:
            json.dump(dado, f)
    import tratamento.pastas as modulo
    modulo.TEXTOS = base
    try:
        return Pastas(base, parl or {}, hoje)
    finally:
        modulo.TEXTOS = TEXTOS


def principal():
    erros, feitos = [], 0

    def confere(rotulo, veio, esperado):
        nonlocal feitos
        feitos += 1
        if veio != esperado:
            erros.append(f"{rotulo}: veio {veio!r}, esperado {esperado!r}")

    quem = lambda p, s: ((p.por_slug[s]["titular"] or {}).get("nome"), (p.por_slug[s]["anuncio"] or {}).get("nome"))
    with tempfile.TemporaryDirectory() as base:
        # 1. a troca de ministro, da véspera ao fim do prazo do anúncio
        antes = montar(base, POSSE - dt.timedelta(days=7))
        confere("antes da posse, o registro diz quem está à frente e o anúncio, quem assume", quem(antes, "fazenda"), ("Elisa Quimera", "Bruno Imaginário"))
        confere("antes da posse, quem continua no cargo não é troca", antes.por_slug["saude"]["anuncio"]["fica"], True)
        confere("quem o registro não traz vem da confirmação oficial escrita à mão", (quem(antes, "justica")[0], antes.por_slug["justica"]["titular"]["interino"]), ("Rosa Fictícia", True))
        confere("sem registro nem confirmação, a pasta fica sem titular", quem(antes, "seguranca-publica"), (None, None))
        confere("pasta anunciada que o cadastro ainda não tem", [x["nome"] for x in antes.novas()], ["Ministério das Hipóteses"])
        dia = montar(base, POSSE)
        confere("no dia da posse, quem ficou já não tem anúncio", dia.por_slug["saude"]["anuncio"], None)
        confere("no dia da posse, a troca segue anunciada", quem(dia, "fazenda"), ("Elisa Quimera", "Bruno Imaginário"))
        novo = [REGISTRO[0], (20, "Ministério da Fazenda", "BRUNO IMAGINÁRIO PEREIRA", "2027-01-05"), REGISTRO[2]]
        confere("registro atualizado: a troca entra e o anúncio sai", quem(montar(base, POSSE + dt.timedelta(days=2), registro=novo), "fazenda"), ("Bruno Imaginário Pereira", None))
        outro = [REGISTRO[0], (20, "Ministério da Fazenda", "Gil Surpresa", "2027-01-05"), REGISTRO[2]]
        confere("registro com outra pessoa: vale o registro, e o anúncio continua à vista", quem(montar(base, POSSE + dt.timedelta(days=2), registro=outro), "fazenda"), ("Gil Surpresa", "Bruno Imaginário"))
        confere("registro que não muda: o anúncio vale até o fim do prazo", quem(montar(base, POSSE + dt.timedelta(days=DIAS_DO_ANUNCIO)), "fazenda"), ("Elisa Quimera", "Bruno Imaginário"))
        tarde = montar(base, POSSE + dt.timedelta(days=DIAS_DO_ANUNCIO + 1))
        confere("depois do prazo, só o registro", (quem(tarde, "fazenda"), tarde.novas()), (("Elisa Quimera", None), []))
        saiu = REGISTRO + [(40, "Ministério da Justiça", "Hugo Efetivo", "2027-01-05")]
        confere("quem assumiu depois da confirmação escrita à mão prevalece", quem(montar(base, POSSE + dt.timedelta(days=2), registro=saiu), "justica")[0], "Hugo Efetivo")

        xara = {"camara-1": {"nome": "Ana Inventada", "nome_civil": "Ana Maria Outra"}, "camara-2": {"nome": "Bruno Imaginário", "nome_civil": "Bruno Imaginário Pereira"}}
        com = montar(base, POSSE - dt.timedelta(days=7), parl=xara)
        confere("quem continua no cargo não ganha a ficha do parlamentar de mesmo nome; quem assume ganha a sua", [com.por_slug[s]["anuncio"]["pid"] for s in ("saude", "fazenda")], [None, "camara-2"])
        saida = quem_saiu({"titulares": do_registro(REGISTRO)}, do_registro(novo), POSSE + dt.timedelta(days=1))
        confere("a coleta guarda quem deixou o cargo, com as datas", saida, [{"orgao": 20, "nome": "Elisa Quimera", "desde": "2023-01-01", "ate": "2027-01-06"}])
        confere("sem troca nova, o que estava guardado fica", quem_saiu({"titulares": do_registro(novo), "antes": saida}, do_registro(novo), POSSE + dt.timedelta(days=9)), saida)
        trocada, pedido = montar(base, POSSE + dt.timedelta(days=2), registro=novo, antes=saida), "Requer a convocação da Senhora Elisa Quimera a fim de explicar o corte."
        confere("depois da troca, o pedido que só diz o nome de quem saiu segue no ministério; um pedido novo, não", [trocada.chamados(pedido, d) for d in ("2026-05-01", "2027-03-01")], [["fazenda"], []])

        # 2. o cadastro muda, e a lista muda junto
        criada = montar(base, POSSE + dt.timedelta(days=10), cadastro=CADASTRO + [(6, "Ministério das Hipóteses", "MHIP")], registro=REGISTRO + [(60, "Ministério das Hipóteses", "CAIO SUPOSTO", "2027-01-05")])
        p = criada.por_slug.get("hipoteses") or {}
        confere("pasta criada entra com endereço, nome curto e titular, sem linha escrita", (p.get("curto"), (p.get("titular") or {}).get("nome"), criada.novas()), ("Hipóteses", "Caio Suposto", []))
        confere("orçamento de pasta sem linha se acha pelo nome do órgão", criada.do_orcamento("99000", "99101", "Ministério das Hipóteses"), "hipoteses")
        confere("orçamento de pasta com linha se acha pelo código", criada.do_orcamento("36000", "36901", "Outro Nome"), "saude")
        confere("órgão sem ministro não entra em pasta nenhuma", criada.do_orcamento("71000", "71101", "Encargos Financeiros da União"), None)
        menor = montar(base, POSSE, cadastro=[(1, "Ministério da Saúde e do Bem-Estar", "MSB")] + CADASTRO[1:4])
        confere("pasta renomeada fica no mesmo endereço, com o nome novo; a extinta sai", ([x["slug"] for x in menor.lista], menor.por_slug["saude"]["nome"]), (["saude", "fazenda", "educacao", "justica"], "Ministério da Saúde e do Bem-Estar"))

        # 3. a quem se dirige o pedido
        c = antes.chamados
        for rotulo, ementa, data, esperado in (
            ("o chamado, e não o assunto", "Requer a convocação do Ministro da Saúde para prestar esclarecimentos sobre o corte no Ministério da Educação.", "2026-05-01", ["saude"]),
            ("mais de um ministro", "Requer a convocação dos Ministros da Fazenda e da Educação para debater o Fundeb.", "2026-05-01", ["fazenda", "educacao"]),
            ("a comissão que faz o pedido não é a pasta chamada", "Requer, à Comissão de Educação, a convocação do Ministro da Fazenda.", "2026-05-01", ["fazenda"]),
            ("só pelo nome, quem está no cargo", "Requer a convocação do Senhor Fábio Utopia a fim de explicar o Enem.", "2026-05-01", ["educacao"]),
            ("só pelo nome, quem já saiu", "Requer a convocação do Senhor Davi Passado a fim de explicar o Enem.", "2025-05-01", ["educacao"]),
            ("quem já saiu, num pedido depois da saída, não vale", "Requer a convocação do Senhor Davi Passado a fim de explicar o Enem.", "2026-05-01", []),
            ("pedido anterior à criação da pasta vale para a que cuidava do assunto", "Requer a convocação do Ministro da Justiça e Segurança Pública.", "2025-05-01", ["justica"]),
            ("nenhum ministro reconhecido", "Requer a convocação do dirigente de uma empresa.", "2026-05-01", [])):
            confere(f"convocação: {rotulo}", c(ementa, data), esperado)

        # 4. a mensagem de indicação
        i = antes.indicado
        for rotulo, ementa, esperado in (
            ("embaixada", "Submete à apreciação do Senado Federal, o nome da Senhora IRIS MIRAGEM DE SOUZA, Ministra de Primeira Classe, para exercer o cargo de Embaixadora do Brasil na República de Atlântida.", ("Iris Miragem de Souza", "embaixada", None)),
            ("agência ligada a uma pasta", "Submete à apreciação do Senado Federal a indicação do Senhor JOÃO QUIMERA para exercer o cargo de Diretor da Agência Nacional de Fantasia - ANF, na vaga decorrente do término do mandato de Fulano.", ("João Quimera", "orgao", "saude")),
            ("tribunal", "Submete à apreciação do Senado Federal o nome do Senhor LUCAS LENDA para exercer o cargo de Ministro do Superior Tribunal de Justiça.", ("Lucas Lenda", "tribunal", None)),
            ("Banco Central", "Submete à apreciação do Senado Federal o nome da Senhora MARA MITO para exercer o cargo de Diretora do Banco Central do Brasil.", ("Mara Mito", "bc", None))):
            r = i(ementa)
            confere(f"indicação: {rotulo}", (r["nome"], r["grupo"], r["pasta"]), esperado)
        confere("indicação: o cargo termina antes da vaga e do mandato", re.search(r"vaga|mandato", i("Submete o nome do Senhor JOÃO QUIMERA para exercer o cargo de Diretor da Agência Nacional de Fantasia - ANF, na vaga decorrente do término do mandato de Fulano.")["cargo"] or ""), None)

    # 5. os arquivos escritos à mão
    ler = lambda a: json.load(open(os.path.join(TEXTOS, a), encoding="utf-8"))
    pastas, fatos = ler("pastas.json"), ler("titulares.json")
    slugs = [p["slug"] for p in pastas.values()]
    confere("pastas.json: endereço repetido ou com letra fora do padrão", [s for s in slugs if slugs.count(s) > 1 or not re.fullmatch(r"[a-z][a-z-]*", s)], [])
    confere("pastas.json: a pasta de que outra saiu existe", [p["slug"] for p in pastas.values() if p.get("antes") and p["antes"] not in slugs], [])
    soltas = [(k, x["pasta"]) for k in ("confirmados", "anunciados", "antigos") for x in fatos.get(k) or [] if x["pasta"] not in slugs]
    confere("titulares.json: pasta que não existe", soltas, [])
    sem = [x.get("nome") for k in ("confirmados", "anunciados", "novas") for x in fatos.get(k) or [] if not (x.get("fonte") and re.match(r"https://", x.get("url") or "") and re.fullmatch(r"\d{4}-\d\d-\d\d", x.get("data") or ""))]
    confere("titulares.json: nome sem fonte, endereço ou data", sem, [])
    duplas = [x["pasta"] for k in ("confirmados", "anunciados") for x in fatos.get(k) or []]
    confere("titulares.json: a mesma pasta duas vezes na mesma lista", [s for k in ("confirmados", "anunciados") for s in {x["pasta"] for x in fatos.get(k) or []} if [x["pasta"] for x in fatos[k]].count(s) > 1], [])

    for e in erros:
        print("✗", e)
    print(f"{feitos - len(erros)} de {feitos} conferências certas; {len(slugs)} pastas com linha própria e {len(duplas)} nomes escritos à mão, com fonte")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(principal())
