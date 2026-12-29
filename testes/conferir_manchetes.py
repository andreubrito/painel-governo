"""Confere as regras das manchetes oficiais que não dependem da notícia do dia (coleta/manchetes.py e tratamento/manchetes.py), com casos fictícios.

Uso: python testes/conferir_manchetes.py [--recortes PASTA]
Sai com código 1 se alguma regra der resposta diferente da esperada.

1. O que se lê do texto: nome com partido e estado, cidade com estado, projeto por extenso ou pela sigla, ministério citado, e onde cada um aparece.
2. A quem a notícia se liga: parlamentar, projeto, ministério e cidade, e os falsos amigos de cada um ("Secretaria-Geral da Mesa", "com sede em").
3. As três de cada ficha: as mais novas, a lista só quando não há outra, uma do Congresso no ministério, sem pesquisa nem campanha eleitoral.
4. Com --recortes, as fichas publicadas: no máximo três, da mais nova para a mais velha, com agência conhecida e sem repetir.
"""
import argparse
import glob
import json
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from coleta.manchetes import citacoes, paragrafos, proposicoes  # noqa: E402
from tratamento.manchetes import AGENCIAS, BRASILIA, MAXIMO, Manchetes  # noqa: E402

PARL = {"camara-1": {"nome": "Ana Inventada", "uf": "SP", "casa": "camara", "em_exercicio": True},
        "camara-2": {"nome": "Coronel Bruno Imaginário", "uf": "GO", "casa": "camara", "em_exercicio": True},
        "camara-3": {"nome": "Caio Suposto", "uf": "RS", "casa": "camara", "em_exercicio": False},
        "senado-3": {"nome": "Caio Suposto", "uf": "RS", "casa": "senado", "em_exercicio": True},
        "senado-4": {"nome": "Dora", "uf": "BA", "casa": "senado", "em_exercicio": True},
        "camara-5": {"nome": "Ana Inventada", "uf": "PE", "casa": "camara", "em_exercicio": False}}
PROJETOS = {"PL 570/2025": "PL-570-2025", "PEC 18/2025": "PEC-18-2025", "PL 10/2024": "PL-10-2024", "PL 11/2024": "PL-11-2024", "PL 12/2024": "PL-12-2024", "PL 99/2020": "PL-10-2024"}
PASTAS = [{"slug": "saude", "sigla": "MS", "curto": "Saúde", "nome": "Ministério da Saúde", "cita": "saude"},
          {"slug": "justica", "sigla": "MJSP", "curto": "Justiça", "nome": "Ministério da Justiça e Segurança Pública", "cita": "justica"},
          {"slug": "secretaria-geral", "sigla": "SG/PR", "curto": "Secretaria-Geral", "nome": "Secretaria-Geral da Presidência da República", "cita": "secretaria-geral"},
          {"slug": "casa-civil", "sigla": "CC/PR", "curto": "Casa Civil", "nome": "Casa Civil da Presidência da República", "cita": "casa civil"}]
CIDADES = {("SANTAREM", "PA"): "1506807", ("BELEM", "PA"): "1501402", ("BRASILIA", "DF"): BRASILIA, ("NOVA BELEM", "MG"): "3144805"}


def noticia(titulo, corpo=(), apoio="", v="camara", quando="2026-12-10T10:00", oficiais=(), etiquetas=(), via="", tema="", link=None):
    return {"v": v, "q": quando, "t": titulo, "l": link or f"{AGENCIAS[v]}{quando[:10]}-{len(titulo)}-{abs(hash(titulo)) % 9999}", "r": tema, **citacoes(titulo, apoio, list(corpo)),
            "o": list(oficiais), "e": list(etiquetas), "via": via}


def motor(*noticias):
    return Manchetes(list(noticias), PARL, PROJETOS.get, {"9001": "PL-570-2025", "9002": "PL-10-2024", "9003": "PL-11-2024", "9004": "PL-12-2024"}, PASTAS, CIDADES)


def principal(recortes=None):
    erros, feitos = [], 0

    def confere(rotulo, veio, esperado):
        nonlocal feitos
        feitos += 1
        if veio != esperado:
            erros.append(f"{rotulo}: veio {veio!r}, esperado {esperado!r}")

    # 1. o que se lê do texto
    confere("projeto por extenso, com ano de dois dígitos, e pela sigla", proposicoes("O Projeto de Lei 570/25 e a PEC 18, de 2025, seguem com o PLP 1.234/2024."), ["PL-570-2025", "PEC-18-2025", "PLP-1234-2024"])
    confere("número que não é projeto", proposicoes("O PIB de 2025 e a Lei 14.133/21"), [])
    c = citacoes("Ministério da Saúde lança programa", "Texto da deputada Ana Inventada (PT-SP)", ["Encontro em Santarém (PA) nesta terça.", "O relator, Coronel Bruno Imaginário (União-GO), citou o PL 570/2025."])
    confere("onde aparece cada nome", [(p[0].split()[-1], p[1], p[2]) for p in c["p"]], [("Inventada", "SP", 1), ("Imaginário", "GO", 2)])
    confere("onde aparece a cidade e o projeto", ([x[1:] for x in c["c"]], c["x"]), ([["PA", 1]], [["PL-570-2025", 2]]))
    confere("ministério no título", c["g"][0][:19], "Ministério da Saúde")
    confere("marcação da página não vira texto", paragrafos("<p>Um&nbsp;texto</p><script>x()</script><p>Outro</p>"), ["Um texto", "Outro"])

    # 2. parlamentar
    gente = lambda *a, **k: motor().gente(noticia(*a, **k))
    confere("nome com partido e estado", gente("Projeto avança", ["Para a deputada Ana Inventada (PT-SP), é urgente."]), {"camara-1": 1})
    confere("o mesmo nome em outro estado é outra pessoa", gente("Projeto avança", ["Para a ex-deputada Ana Inventada (PSB-PE), é urgente."]), {"camara-5": 1})
    confere("tratamento por extenso ou abreviado", gente("Projeto avança", ["Disse o Cel. Bruno Imaginário (União-GO)."]), {"camara-2": 1})
    confere("duas fichas: vale a Casa que a notícia diz", gente("Projeto avança", ["O deputado Caio Suposto (PL-RS) discordou."]), {"camara-3": 1})
    confere("duas fichas sem a Casa: vale o mandato em curso", gente("Projeto avança", ["Segundo Caio Suposto (PL-RS), falta debate."]), {"senado-3": 1})
    confere("etiqueta da Agência Senado", gente("Projeto avança", v="senado", etiquetas=["Senadora Dora"]), {"senado-4": 1})
    confere("nome inteiro no título", gente("Caio Suposto assume comissão", v="senado"), {"senado-3": 1})
    confere("nome de uma palavra só no título não basta", gente("Dora é nome de prêmio", v="senado"), {})
    muitos = [f"Falou Pessoa {x} (PT-{uf})." for x, uf in zip("ABCDEFGHI", "AC AL AM AP CE DF ES MA MG".split())]
    confere("citado com poucos ainda conta, mesmo com quem não tem ficha", gente("Debate", ["Falou Ana Inventada (PT-SP).", *muitos]), {"camara-1": 1})

    # 2. projeto
    proj = lambda *a, **k: motor().projetos(noticia(*a, **k))
    confere("vale a ligação oficial, e não o projeto só citado", proj("Avança", ["Lembra o PL 10/2024."], oficiais=["9001"]), {"PL-570-2025": 1})
    confere("lista de projetos: só o primeiro e o do título contam", proj("Urgência para o PL 12/2024 e outros", oficiais=["9001", "9002", "9003", "9004"]), {"PL-570-2025": 1, "PL-10-2024": 0, "PL-11-2024": 0, "PL-12-2024": 1})
    confere("sem ligação oficial, o único projeto citado", proj("Avança", ["Um parágrafo.", "Trata do PEC 18/2025."]), {"PEC-18-2025": 1})
    confere("sem ligação oficial e com vários no meio do texto, nenhum", proj("Avança", ["Um parágrafo.", "Lembra o PL 570/2025 e o PL 10/2024."]), {})
    confere("número antigo leva à ficha do projeto de hoje", proj("Avança", oficiais=["PL-99-2020"], v="senado"), {"PL-10-2024": 1})
    confere("projeto sem ficha no site", proj("Avança", oficiais=["777"]), {})

    # 2. ministério
    pasta = lambda *a, **k: sorted(motor().ministerios(noticia(*a, **k)))
    confere("quem assina na Agência Gov", pasta("Programa novo", v="gov", via="MS"), ["saude"])
    confere("dois ministérios assinam", pasta("Programa novo", v="gov", via="MJSP e MS"), ["justica", "saude"])
    confere("etiqueta da Agência Senado", pasta("Debate", v="senado", etiquetas=["Ministério da Saúde"]), ["saude"])
    confere("citado no primeiro parágrafo", pasta("Debate", ["O ministro da Justiça, Fulano, falou."]), ["justica"])
    confere("o ex-ministro não fala pela pasta", pasta("Debate", ["O ex-ministro da Saúde Fulano falou."]), [])
    confere("citado só no meio do texto não basta", pasta("Debate", ["Um parágrafo de abertura.", "O Ministério da Saúde foi lembrado."]), [])
    confere("a Mesa da Câmara não é a Secretaria-Geral da Presidência", pasta("Debate", ["A Secretaria-Geral da Mesa informou."]), [])
    confere("a Casa Civil de um estado não é a do governo federal", pasta("Debate", ["A Casa Civil do Distrito Federal informou."]), [])
    confere("a Casa Civil da Presidência", pasta("Debate", ["A Casa Civil da Presidência da República informou."]), ["casa-civil"])

    # 2. cidade
    lugar = lambda *a, **k: motor().lugares(noticia(*a, **k))
    confere("cidade com o estado, na abertura", lugar("Incêndio", ["Fumaça chega a Santarém (PA) nesta terça."]), {"1506807": 1})
    confere("o nome mais comprido vale antes do curto", lugar("Obra", ["Ponte em Nova Belém (MG)."]), {"3144805": 1})
    confere("a cidade em outro estado não é a mesma", lugar("Obra", ["Ponte em Santarém (BA)."]), {})
    confere("só o lugar do evento não basta", lugar("Conferência", ["A COP 30, realizada em Belém (PA), terminou."]), {})
    confere("no título, basta", lugar("COP realizada em Belém", ["A conferência, realizada em Belém (PA), terminou."]), {"1501402": 1})
    confere("Brasília é onde tudo acontece", lugar("Audiência", ["Reunião em Brasília (DF) nesta terça."]), {})
    confere("no meio do texto não basta", lugar("Obra", ["Um parágrafo.", "Vale para Santarém (PA)."]), {})

    # 3. as três de cada ficha
    dia = lambda n: f"2026-12-{n:02d}T10:00"
    f = motor(*[noticia(f"Notícia {n}", oficiais=["9001"], quando=dia(n)) for n in (3, 9, 5, 7)]).ligar()["prop"]["PL-570-2025"]
    confere("as três mais novas, da mais nova para a mais velha", [x[0] for x in f], [dia(9), dia(7), dia(5)])
    confere("a linha publicada: hora, título, agência e o resto do endereço", (f[0][1], f[0][2], f[0][3].startswith("http"), len(f[0])), ("Notícia 9", "camara", False, 4))
    lista = lambda n: noticia(f"Urgência para vários, dia {n}", oficiais=["9001", "9002", "9003", "9004"], quando=dia(n))
    f = motor(noticia("Comissão aprova", oficiais=["9002"], quando=dia(1)), lista(8)).ligar()["prop"]
    confere("a lista fica fora da ficha que tem notícia própria", [x[1] for x in f["PL-10-2024"]], ["Comissão aprova"])
    confere("e entra na que não tem outra", [x[0] for x in f["PL-11-2024"]], [dia(8)])
    f = motor(noticia("Câmara inicia votação; acompanhe", oficiais=["9001"], quando=dia(9)), noticia("Câmara aprova", oficiais=["9001"], quando=dia(8))).ligar()["prop"]["PL-570-2025"]
    confere("o aviso de sessão ao vivo sai quando há a notícia", [x[1] for x in f], ["Câmara aprova"])
    f = motor(noticia("Lei cria o dia", oficiais=["9001"], quando=dia(9)), noticia("Lei cria o dia", oficiais=["9001"], quando=dia(8))).ligar()["prop"]["PL-570-2025"]
    confere("o mesmo título uma vez só", len(f), 1)
    f = motor(*[noticia(f"Programa {n}", v="gov", via="MS", quando=dia(n)) for n in (10, 11, 12, 13)], noticia("Comissão ouve ministro", ["O ministro da Saúde falou."], quando=dia(2))).ligar()["pasta"]["saude"]
    confere("no ministério, uma das três é do Congresso", [x[2] for x in f], ["gov", "gov", "camara"])
    fora = lambda titulo, tema="": motor(noticia(titulo, ["Falou Ana Inventada (PT-SP)."], tema=tema, oficiais=["9001"])).ligar()
    confere("pesquisa eleitoral fora", fora("Datafolha: veja os números")["parl"], {})
    confere("agenda de campanha fora", fora("Veja a agenda dos candidatos à Presidência")["parl"], {})
    confere("seção de eleições: o projeto fica, a pessoa não", tuple(len(fora("Projeto limita doações", "Eleições")[t]) for t in ("parl", "prop")), (0, 1))
    confere("primeiro turno de votação da PEC não é eleição", len(fora("PEC é aprovada em primeiro turno")["parl"]), 1)
    confere("candidatos de concurso não são campanha", len(fora("Projeto protege candidatos de concurso público")["parl"]), 1)
    confere("endereço fora do site da agência não entra", motor(noticia("Falso", ["Ana Inventada (PT-SP)"], link="https://exemplo.com/noticias/1")).ligar()["parl"], {})

    # 4. as fichas publicadas
    if recortes:
        fichas = {}
        for tipo, padrao, varias in (("parlamentar", "parlamentar/*.json", False), ("projeto", "prop/*.json", True), ("ministério", "governo/*.json", False), ("cidade", "municipio/*.json", False)):
            fichas[tipo] = []
            for arq in glob.glob(os.path.join(recortes, padrao)):
                with open(arq, encoding="utf-8") as a:
                    d = json.load(a)
                fichas[tipo] += [(os.path.basename(arq), x["manchetes"]) for x in (d.values() if varias else [d]) if isinstance(x, dict) and x.get("manchetes")]
        for tipo, l in fichas.items():
            print(f"  {tipo}: {len(l)} fichas com notícia, {sum(len(m) for _, m in l)} linhas")
            ruins = [(a, m) for a, m in l if len(m) > MAXIMO or [x[0] for x in m] != sorted((x[0] for x in m), reverse=True) or len({x[1] for x in m}) < len(m)
                     or any(len(x) != 4 or x[2] not in AGENCIAS or not x[1].strip() or x[3].startswith(("http", "/")) for x in m)]
            confere(f"{tipo}: linhas fora da regra", ruins[:2], [])
        if not os.environ.get("PAINEL_SEM_MANCHETES"):
            confere("há parlamentar e projeto com notícia", bool(fichas["parlamentar"]) and bool(fichas["projeto"]), True)

    print(f"manchetes: {feitos - len(erros)} de {feitos} regras conferidas")
    for e in erros:
        print("  ERRO", e)
    return 1 if erros else 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--recortes")
    sys.exit(principal(p.parse_args().recortes))
