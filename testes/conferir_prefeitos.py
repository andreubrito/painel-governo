"""Confere as regras que dizem quem está no cargo de prefeito (tratamento/prefeitos.py, tratamento/nomes.py e os coletores).

Uso: python testes/conferir_prefeitos.py [--recortes dados/recortes]
Sai com código 1 se alguma regra der resposta diferente da esperada.

1. Nomes: a mesma pessoa escrita de dois modos é reconhecida, e parentes com sobrenome igual não são confundidos.
2. Manchetes: o que avisa troca no cargo, volta do titular, processo ou mudança de partido, e de que cidade se fala.
3. Assinaturas de diário oficial, página de mandatos do CadSUAS e relatório de gestão da saúde.
4. Decisão e grau de prova: cidades inventadas, uma para cada situação que a coleta de 22/12/2026 mostrou existir. As pessoas são fictícias.
5. Por que o eleito saiu (tratamento/saidas.py): a renúncia que o TSE prova, o que tem de ser lido e o arquivo dos casos lidos.
6. Se a pasta de recortes existir: todo nome mostrado tem fonte com data, e nenhum caso "a confirmar" mostra nome.
"""
import argparse
import collections
import datetime as dt
import json
import os
import re
import sys
import tempfile
import types

import duckdb

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from coleta import filiados as lista_livre  # noqa: E402
from coleta.cadsuas import mandatos  # noqa: E402
from coleta.diarios_municipais import assinaturas  # noqa: E402
from coleta.digisus import prefeito, relatorios  # noqa: E402
from coleta.http import FalhaDeColeta  # noqa: E402
from coleta.prefeitos_tse import candidaturas, contribuicoes, lista_de_filiados, renovado  # noqa: E402
from coleta.sites_prefeituras import mostrados, pagina_do_vice, texto  # noqa: E402
from ferramentas.prefeitos.edicao import comparar, conferir_saidas, montar_saidas  # noqa: E402
from recortes.prefeitos import CAMPOS_SAIDA  # noqa: E402
from tratamento.candidaturas import escolher  # noqa: E402
from tratamento.nomes import citada, consertar, mesma_pessoa, simples  # noqa: E402
from tratamento.prefeitos import Lugares, Prefeitos, ler_filiados, ler_leituras, ler_migracoes, ler_partidos, quem_entra, sigla, tipo_manchete  # noqa: E402
from tratamento.saidas import MOTIVOS, a_ler, contagem, ler_saidas, saidas  # noqa: E402

HOJE = dt.date(2026, 12, 22)
dia = lambda n: (HOJE - dt.timedelta(days=n)).isoformat()

NOMES = [
    ("ANTÔNIO CARLOS PEREIRA LIMA", "Antonio Carlos P. Lima", True),
    ("LUIZ FERNANDO TEIXEIRA", "Luís Fernando Teixeira", True),
    ("JOSE RIBAMAR COSTA DOS SANTOS", "JOSÉ RIBAMAR COSTA SANTOS JUNIOR", True),
    ("MARIA APARECIDA NOGUEIRA PRADO", "MARIA APARECIDA NOGUEIRA", True),
    ("RAIMUNDA CELESTE P. DE MACEDO OLIVEIRA", "RAIMUNDA CELESTI PELEGRINO DE MACEDO OLIVEIRA", True),
    ("CARLOS EDUARDO NOGUEIRA PRADO", "PAULO ROBERTO NOGUEIRA PRADO", False),
    ("JOÃO BATISTA ALVES", "JOÃO PEDRO MOREIRA", False),
    ("FRANCISCO DE ASSIS LIMA", "FRANCISCA MARTINS LIMA", False),
]

MANCHETES = [
    ("Vice-prefeita assume prefeitura de Serra Alta após morte do prefeito", "entra"),
    ("Presidente da Câmara toma posse como prefeito interino de Serra Alta", "entra"),
    ("Prefeito de Serra Alta é afastado do cargo por 180 dias", "sai"),
    ("Morre prefeito de Serra Alta, aos 61 anos", "sai"),
    ("Justiça autoriza volta do prefeito de Serra Alta ao cargo", "entra"),
    ("TJ determina retorno de Zeca Amaral à Prefeitura de Serra Alta", "entra"),
    ("TRE cassa mandato do prefeito de Serra Alta", "processo"),
    ("Serra Alta terá eleição suplementar em março", "processo"),
    ("Câmara cassa mandato do prefeito de Serra Alta", "sai"),
    ("Prefeito de Serra Alta tem mandato cassado pela Câmara", "sai"),
    ("TRE determina afastamento imediato do prefeito de Serra Alta", "sai"),
    ("Prefeito de Serra Alta se filia ao PSD", "partido"),
    ("Vice-prefeita de Serra Alta deixa o Novo e vai para o MDB", None),
    ("Sobrinho do prefeito de Serra Alta é preso", None),
    ("Morre irmã do prefeito de Serra Alta", None),
    ("Ex-prefeito de Serra Alta é preso", None),
    ("Vice assume prefeitura de Serra Alta durante viagem do prefeito", None),
    ("Vice assume o cargo durante férias do prefeito de Serra Alta", None),
    ("Câmara rejeita pedido de cassação do prefeito de Serra Alta", None),
    ("Vice-prefeito de Serra Alta morre em acidente", None),
    ("Prefeito de Serra Alta entrega novas moradias", None),
    ("Polícia prende segundo investigado pela execução do prefeito de Serra Alta", None),
    ("Polícia investiga execução do prefeito de Serra Alta", "sai"),
    ("Prefeito de Serra Alta tem mandato cassado; vice assume", "entra"),
    ("Câmara de Serra Alta aprova cassação do prefeito Zeca Amaral", "sai"),
    ("Vice-prefeita de Serra Alta toma posse como interina", "entra"),
    ("Prefeito de Serra Alta deve se afastar por 30 dias; vice assume", "sai"),
    ("Prefeito de Serra Alta afastado pela Justiça recorre", "sai"),
    ("Liminar do TSE suspende cassação e prefeito Zeca Amaral deve retornar ao comando da Prefeitura de Serra Alta", "entra"),
    ("TSE suspende cassação e reconduz prefeito de Serra Alta ao cargo", "entra"),
    ("Zeca Amaral obtém liminar no TSE e garante direito de reassumir Prefeitura de Serra Alta", "entra"),
    ("TSE suspende cassação do prefeito de Serra Alta", "processo"),
    ("TJ-SP suspende afastamento de prefeita de Serra Alta", "entra"),
    ("Segundo envolvido na morte do prefeito de Serra Alta é preso", None),
    ("Vice-prefeito de Serra Alta ficará afastado do cargo por duas semanas", None),
    ("PT comunica desfiliação do prefeito de Serra Alta", "partido"),
    ("PSD filia cinco prefeitos no Piauí e chega a 70 gestores", "partido"),
    ("Prefeito que deixou o PL critica a direção da sigla", "partido"),
    ("Prefeita de Serra Alta anuncia saída do União Brasil", "partido"),
    ("Ex-prefeito de Serra Alta se filia ao PL", None),
    ("Vice-prefeita de Serra Alta se filia ao PL", None),
    ("Prefeito de Serra Alta sai da rede pública e anuncia o novo hospital", None),
    ("Prefeito de Serra Alta é preso e PL perde comando da cidade", "sai"),
]

ATO = """DECRETO Nº 10, DE 21 DE DEZEMBRO DE 2026
Registre-se e publique-se.
ZENAIDE AMARAL COUTINHO
Prefeita Municipal
PORTARIA Nº 11
OTACILIO BRAGA MOURA
Prefeito em Exercício
Secretário Municipal de Administração
"""

# (nome da cidade, o que as fontes dizem, situação e nome esperados)
E, V, O = "ZENAIDE AMARAL COUTINHO", "OTACILIO BRAGA MOURA", "GENIVAL TORRES PACHECO"


def cad(nome, desde="2025-01-01", fim="2028-12-31", em=dia(3)):
    return {"cadsuas": {"em": em, "m": [[nome, desde, fim]]}}


def sau(nome, consulta=dia(60)):
    return {"saude": {"em": dia(3), "nome": nome, "consulta": consulta, "emissao": consulta, "tipo": "2º RDQA", "url": "https://exemplo.gov.br/rdqa.pdf"}}


def ass(nome, data, primeira=None, subst=False):
    return {"nome": nome, "data": data, "primeira": primeira or data, "subst": subst}


def lei(nome, sit, fonte_data, **mais):
    return {"leitura": {"situacao": sit, "nome": nome, "desde": None, "partido": None, "fonte": "Diário da Serra", "url": "https://exemplo.com.br/a",
                        "fonte_data": fonte_data, "obs": "", "lido_em": dia(2)} | mais}


CASOS = [
    ("Confirmado pelo cadastro", cad(E), "eleito", E),
    ("Sem nenhuma fonte", {}, "a_confirmar", E),
    ("Uma fonte só não troca o nome", cad(V, "2026-10-01"), "a_confirmar", E),
    ("Cadastro e diário trocam", cad(V, "2026-10-01") | {"diario": [ass(V, dia(1), dia(40))]}, "vice", V),
    ("Cadastro e site trocam", cad(V, "2026-10-01") | {"site": ["vice"]}, "vice", V),
    ("Site que mostra os dois não troca", cad(E) | {"site": ["eleito", "vice"]}, "eleito", E),
    ("Substituto de poucos dias", cad(E) | {"diario": [ass(V, dia(1), dia(9), True), ass(E, dia(10), dia(100))]}, "eleito", E),
    ("Substituto há um mês", cad(E) | {"diario": [ass(V, dia(1), dia(32), True), ass(E, dia(33), dia(100))]}, "vice_exercicio", V),
    ("Mandato curto no cadastro é licença", cad(V, dia(5), dia(-20)), "a_confirmar", E),
    ("Presidente da Câmara assina há dez dias", cad(E) | {"diario": [ass(O, dia(1), dia(11), True)], "nomes": [O]}, "interino", O),
    ("Concorreu em 2026 e saiu", cad(V, "2026-04-04") | {"cand": {"cargo": "DEPUTADO FEDERAL", "partido": "PSD"}}, "vice", V),
    ("Concorreu em 2026 sem prova do vice", {"cand": {"cargo": "DEPUTADO FEDERAL", "partido": "PSD"}}, "a_confirmar", V),
    ("Notícia de saída depois da última prova", cad(E) | {"manchete": [dia(4), "Prefeito de {} é afastado do cargo"]}, "a_confirmar", E),
    ("Ato assinado depois da notícia", {"diario": [ass(E, dia(1), dia(60))], "manchete": [dia(4), "Prefeito de {} é afastado do cargo"]}, "eleito", E),
    ("Processo não põe o nome em dúvida", cad(E) | {"manchete": [dia(4), "TRE cassa mandato do prefeito de {}"]}, "eleito", E),
    ("Leitura vale mais que cadastro velho", cad(E) | lei(V, "vice", "2026-11-20"), "vice", V),
    ("Leitura diz que o eleito saiu, sem dizer quem entrou", cad(E) | lei(None, "a_confirmar", dia(5), eleito_saiu=True, obs="O prefeito morreu."), "a_confirmar", None),
    ("Eleito voltou por decisão da Justiça", cad(V, "2026-10-01") | {"diario": [ass(E, dia(1), dia(15))]}, "eleito", E),
    ("Só o relatório da saúde repete o eleito", sau(E), "a_confirmar", E),
    ("Cadastro e relatório da saúde repetem o eleito", cad(E) | sau("ZENAIDE AMARAL COUT¿NHO"), "eleito", E),
    ("Relatório da saúde ainda com o prefeito do mandato passado", cad(E) | sau(O), "eleito", E),
    ("Relatório da saúde traz o vice", cad(E) | sau(V), "a_confirmar", E),
    ("Cadastro e relatório da saúde trocam", cad(V, "2026-10-01") | sau(V), "vice", V),
    ("Interino venceu a suplementar e ainda não tomou posse", cad(E, "2026-07-21") | {"supl": dia(16)}, "interino", E),
    ("Venceu a suplementar e tomou posse", cad(E, dia(5)) | {"supl": dia(30)}, "suplementar", E),
    ("Suplementar antiga com o mandato de antes no cadastro", cad(E, "2026-07-21") | {"supl": dia(60)}, "suplementar", E),
    ("Leitura que só diz como chegou ao cargo", cad(E) | lei(E, "eleito", "2025-02-01", so_situacao=True), "eleito", E),
    ("Relatório da saúde vencido", cad(E) | sau(V, dia(200)), "eleito", E),
]
GRAUS = {"Confirmado pelo cadastro": "C", "Cadastro e relatório da saúde repetem o eleito": "C", "Cadastro e relatório da saúde trocam": "B", "Cadastro e site trocam": "B",
         "Relatório da saúde ainda com o prefeito do mandato passado": "C", "Ato assinado depois da notícia": "A", "Leitura vale mais que cadastro velho": "A",
         "Leitura que só diz como chegou ao cargo": "C", "Cadastro e diário trocam": "A", "Sem nenhuma fonte": None, "Relatório da saúde traz o vice": None}


def ultimas_candidaturas(pasta):
    """Grava dois arquivos no formato do TSE (2024 e 2026) e devolve a chapa do município 00001, como a coleta a deixa."""
    campos = ["ANO_ELEICAO", "SG_UE", "CD_CARGO", "SQ_CANDIDATO", "NM_CANDIDATO", "NM_URNA_CANDIDATO", "DT_ELEICAO", "DS_SIT_TOT_TURNO", "CD_GENERO", "NR_TITULO_ELEITORAL_CANDIDATO"]
    v24 = [("11", "100", "ANA PEREIRA LIMA", "ANA", "06/10/2024", "ELEITO", "4", "000000000101"), ("12", "101", "BRUNO COSTA REIS", "BRUNO", "06/10/2024", "ELEITO", "2", "000000000102"),
           ("13", "102", "CARLA DIAS MELO", "CARLINHA", "06/10/2024", "ELEITO POR QP", "4", "000000000103"), ("13", "103", "CARLOS DIAS MELO", "CARLOS", "06/10/2024", "SUPLENTE", "2", "000000000104"),
           ("13", "104", "DAVI NUNES ROCHA", "DAVI", "06/10/2024", "#NULO", "2", "000000000105"), ("12", "105", "DAVI NUNES ROCHA", "DAVI", "06/10/2024", "NÃO ELEITO", "2", "000000000105"),
           ("11", "106", "EVA SOUZA PINTO", "EVA", "06/10/2024", "NÃO ELEITO", "4", "000000000106"), ("11", "107", "EVA SOUZA PINTO", "EVA", "25/10/2026", "ELEITO", "4", "000000000106"),
           ("13", "108", "JOSE SILVA", "ZE DO POSTO", "06/10/2024", "ELEITO POR MÉDIA", "2", "000000000107"), ("13", "109", "JOSE SILVA", "ZE DA FEIRA", "06/10/2024", "ELEITO POR QP", "2", "000000000108"),
           ("13", "110", "RUI BARROS LEAL", "RUI", "06/10/2024", "ELEITO POR QP", "2", "#NULO"), ("13", "111", "FABIO GOMES SA", "FABIO", "06/10/2024", "ELEITO POR QP", "2", "000000000109")]
    v26 = [("7", "900", "CARLA DIAS MELO", "CARLINHA", "04/10/2026", "NÃO ELEITO", "4", "000000000103"), ("6", "901", "MARTA VIEIRA LOPES", "MARTA", "04/10/2026", "SUPLENTE", "4", "000000000109"),
           ("6", "902", "EVA SOUZA PINTO", "EVA", "04/10/2026", "#NULO", "4", "000000000106")]
    arqs = []
    for ano, ue, linhas in (("2024", "00001", v24), ("2026", "PE", v26)):
        arqs.append(os.path.join(pasta, f"c{ano}.csv"))
        with open(arqs[-1], "w", encoding="latin-1") as f:
            f.write("\n".join(";".join(f'"{v}"' for v in x) for x in [campos] + [(ano, ue, *y) for y in linhas]) + "\n")
    destino = os.path.join(pasta, "candidaturas.parquet")
    candidaturas(arqs, destino)
    r = duckdb.execute("select * replace (cast(data as varchar) as data, cast(u_data as varchar) as u_data) from read_parquet(?) where tse = '00001'", [destino])
    nomes = [d[0] for d in r.description]
    return [dict(zip(nomes, x)) for x in r.fetchall()]


def montar_base(pasta):
    linhas, tse, visto, diarios, sites, manchetes, leituras, saude = [], {}, {}, [], {}, [], {}, {}
    for i, (_, f, _, _) in enumerate(CASOS):
        ibge, cod, nome = f"99{i:05d}", f"{i:05d}", f"Serra {chr(65 + i)}lta"
        linhas.append((ibge, cod, nome, "SC", 1000 + i))
        eleito = {"nome": E, "urna": "ZENAIDE COUTINHO", "partido": "MDB", "suplementar": False, "data": "2024-10-06", "direcao": []}
        if f.get("supl"):
            eleito |= {"suplementar": True, "data": f["supl"]}
        if f.get("cand"):
            eleito["cand_2026"] = f["cand"]
        tse[cod] = {"prefeito": eleito, "vice": {"nome": V, "urna": "OTACILIO DA FARMACIA", "partido": "PP", "suplementar": False, "data": "2024-10-06", "direcao": []}}
        if f.get("cadsuas"):
            visto[ibge] = f["cadsuas"]
        diarios += [a | {"uf": "SC", "assoc": "sc", "municipio": nome, "vezes": 3} for a in f.get("diario") or []]
        if f.get("site"):
            sites[ibge] = {"em": dia(2), "url": "https://exemplo.gov.br/", "visto": {k: "https://exemplo.gov.br/gabinete" for k in f["site"]}}
        if f.get("saude"):
            saude[ibge] = f["saude"]
        if f.get("manchete"):
            manchetes.append([f["manchete"][0], f["manchete"][1].format(nome), f"https://exemplo.com.br/{i}", "exemplo.com.br"])
        if f.get("leitura"):
            leituras[ibge] = {"ibge": ibge} | f["leitura"]
    for sub, arq, d in (("prefeitos_tse", "eleitos.json", tse), ("cadsuas", "mandatos.json", {"visto": visto}),
                        ("diarios_municipais", "assinaturas.json", {"assinaturas": diarios}), ("sites_prefeituras", "sites.json", sites), ("digisus", "gestores.json", {"visto": saude}),
                        ("noticias_prefeitos", "manchetes.json", {"manchetes": manchetes})):
        os.makedirs(os.path.join(pasta, sub))
        with open(os.path.join(pasta, sub, arq), "w", encoding="utf-8") as g:
            json.dump(d, g)
    os.makedirs(os.path.join(pasta, "municipios"))
    con = duckdb.connect()
    con.execute("create table m (ibge varchar, tse varchar, nome varchar, uf varchar, pop bigint)")
    con.executemany("insert into m values (?, ?, ?, ?, ?)", linhas)
    con.execute(f"copy m to '{pasta}/municipios/municipios.parquet' (format parquet)")
    return leituras


def lista_automatica(confere):
    """A busca mensal da lista de filiados (coleta/filiados.py), com o BigQuery trocado por respostas prontas."""
    linha = lambda sq, ibge, nome, sigla_, data: {"sequencial": sq, "id_municipio": ibge, "nome": nome, "sigla_partido": sigla_, "data_filiacao": data}
    linhas = [linha("1", "3550308", "PREFEITA DA CIDADE", "PSD", "2026-05-02"), linha("1", "3550308", "PREFEITA DA CIDADE", "MDB", "2019-10-01"),
              linha("2", "3550308", "VICE DA CIDADE", "PMB", "2020-04-01"), linha("9", "3550308", "CANDIDATO DERROTADO", "PV", "2020-04-01")]
    respostas = lambda dia: lambda sql: [{"dia": dia}] if "MAX(" in sql else linhas
    esperado = {"lista_em": "2026-08-04", "consultado_em": HOJE.isoformat(),
                "linhas": [["3550308", "PREFEITA DA CIDADE", "PSD", "2026-05-02"], ["3550308", "VICE DA CIDADE", "PMB", "2020-04-01"]]}
    confere("lista nova: só eleitos, com a filiação mais recente", lista_livre.nova("2026-04-01", {"1", "2"}, HOJE, respostas("2026-08-04")), esperado)
    confere("sem lista mais nova que a em uso, nada muda", [lista_livre.nova("2026-04-01", {"1", "2"}, HOJE, respostas(d)) for d in ("2026-04-01", "2024-10-21")], [None, None])
    def falha(*a):
        try:
            lista_livre.nova(*a)
        except FalhaDeColeta:
            return True
    confere("lista incompleta é recusada", falha("2026-04-01", {"1", "2", "3"}, HOJE, respostas("2026-08-04")), True)
    confere("se nem a lista em uso aparece, a ligação está com defeito", falha("2026-04-01", {"1", "2"}, HOJE, respostas(None)), True)
    confere("a consulta não traz CPF nem título para fora", re.findall(r"cpf|titulo", lista_livre.CONSULTA.split("SELECT")[-1].split("FROM")[0].lower()), [])

    guardadas = {k: os.environ.pop(k, None) for k in ("GOOGLE_TOKEN", "GOOGLE_PROJETO")}
    try:
        with tempfile.TemporaryDirectory() as pasta:
            os.makedirs(os.path.join(pasta, "prefeitos_tse"))
            confere("sem permissão do Google e sem lista guardada, vale a do repositório", (lista_de_filiados(pasta, {"1"}, HOJE, [], print), ler_filiados(pasta) == ler_filiados()), (None, True))
            futura = esperado | {"lista_em": "2099-01-01"}
            with open(os.path.join(pasta, "prefeitos_tse", "filiados.json"), "w", encoding="utf-8") as f:
                json.dump(futura, f)
            confere("sem permissão do Google, segue a lista que a rotina já tinha", lista_de_filiados(os.path.join(pasta, "prefeitos_tse"), {"1"}, HOJE, [], print), futura)
            os.environ["GOOGLE_PROJETO"], avisos = "projeto", []
            confere("permissão do Google que não veio vira aviso, e a lista anterior continua",
                    (lista_de_filiados(os.path.join(pasta, "prefeitos_tse"), {"1"}, HOJE, avisos, print), len(avisos)), (futura, 1))
            confere("a decisão usa a lista mais nova, com prefeito e vice", ler_filiados(pasta), {"3550308": [
                {"nome": "PREFEITA DA CIDADE", "partido": "PSD", "filiado_em": "2026-05-02", "lista_em": "2099-01-01"},
                {"nome": "VICE DA CIDADE", "partido": "DEMOCRATA", "filiado_em": "2020-04-01", "lista_em": "2099-01-01"}]})
            with open(os.path.join(pasta, "prefeitos_tse", "filiados.json"), "w", encoding="utf-8") as f:
                json.dump(esperado | {"lista_em": "2020-01-01"}, f)
            confere("lista guardada mais velha que a do repositório não vale", ler_filiados(pasta) == ler_filiados(), True)
    finally:
        os.environ.pop("GOOGLE_PROJETO", None)
        os.environ.update({k: v for k, v in guardadas.items() if v})


def mudancas(confere):
    """Na lista do que mudou, a troca de sigla leva a prova da sigla, e a troca de prefeito, a do nome."""
    antes = {"ibge": "1", "municipio": "A", "uf": "BA", "prefeito": "Maria Souza", "situacao": "eleito em 2024", "partido": "MDB", "desde": "", "grau_de_prova": "C", "fontes": "CadSUAS (2026-12-25)", "enderecos": "https://cad",
             "partido_prova": "eleição", "partido_fonte": "TSE", "partido_data": "2024-10-06", "partido_endereco": ""}
    agora = antes | {"partido": "PL", "partido_prova": "notícia ou ato", "partido_fonte": "Jornal", "partido_data": "2026-12-01", "partido_endereco": "https://jornal"}
    ve = lambda x: [(m["o_que_mudou"], m["antes"], m["depois"], m["grau_de_prova"], m["fontes"], m["enderecos"]) for m in comparar([antes], [x])]
    confere("mudança de partido com a fonte do partido", ve(agora), [("partido", "MDB", "PL", "", "notícia ou ato: Jornal (2026-12-01)", "https://jornal")])
    confere("mudança de prefeito com a fonte do nome", ve(agora | {"prefeito": "João Lima"}), [("prefeito", "Maria Souza", "João Lima", "C", "CadSUAS (2026-12-25)", "https://cad")])


def quem_saiu(confere):
    """Por que o eleito saiu: o que o TSE prova sozinho, o que vai para a leitura e o que não é troca."""
    def cidade(desde, cand=True, situacao="vice", **lidas):
        eleito = {"nome": E, "partido": "MDB"} | ({"cand_2026": {"cargo": "DEPUTADO FEDERAL"}} if cand else {})
        p = types.SimpleNamespace(municipios={"1": {"eleito": eleito}}, no_cargo={"1": {"situacao": situacao, "desde": desde, "nome": V}})
        r = saidas(p, lidas)
        return [(x["motivo"], x["em"], x["ate"], x["detalhe"]) for x in r.get("1", [])], [m for _, m in a_ler(p, r)], contagem(r)
    caso = lambda motivo, em, **k: {"nome": E, "partido": "MDB", "motivo": motivo, "em": em, "fonte": "Jornal", "url": "https://exemplo.com.br/", "fonte_data": "2025-07-10"} | k
    renuncia = lambda ate: ([("renuncia_eleicao", None, ate, "Concorreu a deputado federal.")], [], {"renuncia_eleicao": 1})
    confere("concorreu em 2026 e o vice assumiu em abril: renúncia, até a posse do vice", cidade("2026-04-02"), renuncia("2026-04-02"))
    confere("concorreu em 2026 e o vice tomou posse depois do prazo: até 04/04", cidade("2026-04-10"), renuncia("2026-04-04"))
    confere("concorreu em 2026, sem a data da posse ou só com o mês", (cidade(None), cidade("2026-04")), (renuncia("2026-04-04"), renuncia("2026-04-04")))
    falta = ["Falta anotar quando e por que o prefeito eleito saiu."]
    confere("concorreu em 2026, mas o vice já governava em 2025: não foi renúncia, tem de ser lido", cidade("2025-07-10"), ([], falta, {"sem registro": 1}))
    confere("não concorreu: tem de ser lido", cidade("2026-04-02", cand=False), ([], falta, {"sem registro": 1}))
    confere("o caso lido vale mais que a regra", cidade("2026-04-02", **{"1": [caso("condenacao", "2026-04-01")]}), ([("condenacao", "2026-04-01", None, None)], [], {"condenacao": 1}))
    confere("eleito no cargo ou nome a confirmar não é troca", [cidade("2026-04-02", situacao=x) for x in ("eleito", "a_confirmar")], [([], [], {})] * 2)
    confere("quem assumiu muito depois da saída anotada pode ter substituído outra pessoa", len(cidade("2026-01-10", **{"1": [caso("morte", "2025-07-10")]})[1]), 1)
    confere("posse atrasada pela candidatura barrada não é outra troca", cidade("2025-01-15", **{"1": [caso("registro", "2024-12-10", tomou_posse=False)]})[1], [])
    confere("motivo não encontrado continua na fila", len(cidade("2026-04-02", **{"1": [caso("nao_encontrado", None)]})[1]), 1)

    ruins = [f"{k} {x['municipio']}" for k, xs in ler_saidas().items() for x in xs if not (re.fullmatch(r"\d{7}", k) and len(x["uf"]) == 2 and x["nome"] and x["partido"] and x["motivo"] in MOTIVOS and x["fonte"]
             and x["url"].startswith("https://") and re.fullmatch(r"20\d\d-\d\d-\d\d", x["fonte_data"] or "") and re.fullmatch(r"20\d\d-\d\d(-\d\d)?", x["em"] or "2025-01")
             and not re.search(r"google\.com|bing\.com|msn\.com|/tags?/|/categor", x["url"]))]
    confere("saídas lidas sem nome, partido, motivo conhecido, fonte, endereço da própria matéria ou data", ruins, [])

    linha = dict.fromkeys(CAMPOS_SAIDA) | {"ibge": "1", "municipio": "A", "uf": "BA", "saiu": E, "partido": "MDB", "motivo": "morte", "pode_voltar": False, "saiu_em": "2025-07-10", "tomou_posse": True, "fonte": "Jornal", "endereco": "https://exemplo.com.br/"}
    planilha = lambda **k: montar_saidas({"campos": CAMPOS_SAIDA, "linhas": [list((linha | k).values())]})
    passa = lambda sit, ls: [ok for ok, _ in conferir_saidas([{"ibge": "1", "situacao": sit}], ls, ["morte"])]
    confere("planilha das saídas: sim, não e vazio por extenso", [planilha()[0][c] for c in ("pode_voltar", "tomou_posse", "saiu_ate")], ["não", "sim", ""])
    confere("edição com o motivo da troca", passa("vice que assumiu", planilha()), [True, True])
    confere("edição para com motivo em cidade que não trocou, sem fonte ou sem o motivo da troca",
            [passa("eleito em 2024", planilha()), passa("vice que assumiu", planilha(endereco="")), passa("vice que assumiu", [])], [[False, True], [False, True], [True, False]])


def principal():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recortes", default=os.path.join(RAIZ, "dados", "recortes"))
    a = ap.parse_args()
    erros, feitos = [], 0

    def confere(oque, obtido, esperado):
        nonlocal feitos
        feitos += 1
        if obtido != esperado:
            erros.append(f"{oque}: deu {obtido!r}, esperado {esperado!r}")

    for x, y, e in NOMES:
        confere(f"mesma pessoa? {x} / {y}", mesma_pessoa(x, y), e)
        confere(f"mesma pessoa? {y} / {x}", mesma_pessoa(y, x), e)
    confere("cidade com nome de gente", citada("PREFEITURA DE SANTA HELENA".split(), "HELENA SILVA SOUZA", "HELENA", "Santa Helena"), False)

    for t, e in MANCHETES:
        confere(f"manchete: {t}", tipo_manchete(t), e)
    lug = Lugares({"1": {"nome": "Serra Alta", "uf": "SC"}, "2": {"nome": "Bom Jesus", "uf": "PB"}, "3": {"nome": "Bom Jesus", "uf": "RS"}, "4": {"nome": "Serra", "uf": "ES"}})
    confere("cidade da manchete", lug.achar("Prefeito de Serra Alta é afastado", "https://exemplo.com.br/x"), ["1"])
    confere("cidade de nome repetido, com estado", lug.achar("Prefeito de Bom Jesus (RS) renuncia", "https://exemplo.com.br/x"), ["3"])
    confere("cidade de nome repetido, sem estado", sorted(lug.achar("Prefeito de Bom Jesus renuncia", "https://exemplo.com.br/x")), ["2", "3"])
    gente = {"eleito": (E, "ZENAIDE COUTINHO"), "vice": (V, "OTACILIO DA FARMACIA")}
    confere("quem assume", quem_entra("Com Zenaide Coutinho afastada, Otacílio Moura assume a prefeitura", gente, "Serra Alta"), ["vice"])
    confere("quem volta", quem_entra("Justiça autoriza volta da prefeita de Serra Alta", gente, "Serra Alta"), ["eleito"])

    confere("assinaturas do diário", {k: v for k, v in assinaturas(ATO).items()}, {(E, False): 1, (V, True): 1})
    confere("mandatos em página vazia", mandatos("<html><body>erro</body></html>"), None)
    rel = "1.3. Informações da Gestão\r\nPrefeito(a) ZENAIDE AMARAL COUTINHO\r\nSecretário(a) de Saúde FULANA\r\nFonte: (SIOPS)\r\nData da consulta: 19/10/2026\r\n"
    confere("prefeita no relatório da saúde", prefeito(rel), (E, "2026-10-19"))
    confere("relatório da saúde sem o nome", prefeito(rel.replace(E, "Informação indisponível na base de dados do SIOPS")), None)
    docs = {"projetos": [{"tipo": {"ds_projeto_tipo": "1º RDQA"}, "documentos_vigentes": [{"dt_emissao": "2026-06-15 13:35:35", "ds_url_download_documento": "https://x/relatorio/rdaq/1/a.pdf"},
                          {"dt_emissao": "2026-06-16 13:35:05", "ds_url_download_documento": "https://x/relatorio/parecer/b.pdf"}]},
                         {"tipo": {"ds_projeto_tipo": "2º RDQA"}, "documentos_vigentes": [{"dt_emissao": "2026-10-14 13:41:15", "ds_url_download_documento": "https://x/relatorio/rdaq/1/c.pdf"}]}]}
    confere("relatório mais novo primeiro, sem o parecer", [d[2][-5:] for d in relatorios(docs)], ["c.pdf", "a.pdf"])
    confere("nome com letra perdida", consertar("JO¿O JOS¿ MOURA", ["JOÃO JOSÉ DE MOURA"]), "JOAO JOSE MOURA")
    pag = texto("<div>Prefeita</div><h2>Zenaide Coutinho</h2><p>Vice-Prefeito</p><h2>Otacílio Moura</h2>")
    confere("site mostra a prefeita", list(mostrados(pag, gente, "Serra Alta")), ["eleito"])
    confere("página do vice", [pagina_do_vice("https://x.gov.br/governo/vice-prefeito/"), pagina_do_vice("https://x.gov.br/prefeito-e-vice/")], [True, False])

    with tempfile.TemporaryDirectory() as pasta:
        chapa = ultimas_candidaturas(pasta)
        def ultima(situacao, nome):
            x = escolher(situacao, nome, chapa)
            return x and (x["sq"], x["ano"], x["cargo"], x["data"])
        confere("candidatura do prefeito eleito", ultima("eleito", "Ana P. Lima"), ("100", 2024, 11, "2024-10-06"))
        confere("candidatura do vice que assumiu", ultima("vice", "BRUNO COSTA REIS"), ("101", 2024, 12, "2024-10-06"))
        confere("vereadora interina que concorreu de novo em 2026", ultima("interino", "CARLA DIAS MELO"), ("900", 2026, 7, "2026-10-04"))
        confere("suplente só com o nome igual, e não a irmã eleita", ultima("interino", "CARLOS DIAS MELO"), ("103", 2024, 13, "2024-10-06"))
        confere("dois registros na mesma eleição: vale o que não foi anulado", ultima("outro", "DAVI NUNES ROCHA"), ("105", 2024, 12, "2024-10-06"))
        confere("eleita em suplementar depois de outubro de 2026", ultima("suplementar", "EVA SOUZA PINTO"), ("107", 2024, 11, "2026-10-25"))
        confere("dois vereadores com o mesmo nome: sem número", ultima("interino", "JOSE SILVA"), None)
        confere("sem título no registro: vale a própria candidatura", ultima("interino", "RUI BARROS LEAL"), ("110", 2024, 13, "2024-10-06"))
        confere("título repetido em outra pessoa não liga as duas", ultima("interino", "FABIO GOMES SA"), ("111", 2024, 13, "2024-10-06"))
        confere("quem nunca concorreu fica sem número", ultima("outro", "GIL TORRES PAZ"), None)
        confere("vice não é procurado entre os vereadores", ultima("vice", "CARLA DIAS MELO"), None)

    with tempfile.TemporaryDirectory() as pasta:
        leituras = montar_base(pasta)
        p = Prefeitos(pasta, HOJE, (leituras, [])).montar()
        for i, (oque, _, sit, nome) in enumerate(CASOS):
            n = p.no_cargo[f"99{i:05d}"]
            confere(oque, (n["situacao"], n["nome"]), (sit, nome))
            if oque in GRAUS:
                confere(f"{oque}: grau de prova", n["grau"], GRAUS[oque])
            if n["situacao"] == "a_confirmar":
                confere(f"{oque}: tem motivo", bool(n["motivo"]), True)
            else:
                confere(f"{oque}: tem fonte com data", all(c[0] and c[1] for c in n["confirmado_por"]) and bool(n["confirmado_por"]), True)
        # filiação lida em matéria: muda o partido, nunca confirma quem está no cargo
        ibge, filia = "9900000", lambda sigla, em, **k: {"9900000": [{"nome": E, "partido": sigla, "fonte": "Jornal", "url": "https://exemplo.com.br/", "fonte_data": em} | k]}
        def partido(lidas, registros=(), eleicao="MDB", direcao=(), **eleito):
            """Decisão do partido com `registros` do TSE: [data, sigla, "direção" ou "contribuição", em vigor]."""
            q = Prefeitos(pasta, HOJE, (leituras, []), partidos=lidas).montar()
            q.municipios[ibge]["eleito"].update({"partido": eleicao, "direcao": list(direcao)} | eleito)
            q.municipios[ibge]["filiacoes"] = [["FULANO DE OUTRA FAMILIA", [["2026-12-01", "NOVO", "direção", True]]], [E, [list(r) for r in registros]]]
            return q._partido(ibge, "eleito", E, None), len(q.no_cargo[ibge]["confirmado_por"])
        psd, dir_, conta = filia("PSD", "2025-09-01"), "direção", "contribuição"
        confere("filiação lida muda o partido e não vira prova do cargo", (partido(psd)[0][:2], partido(psd)[1], partido({})[1]), (("PSD", "segundo Jornal"), 1, 1))
        confere("registro do TSE anterior à matéria não desfaz a filiação", partido(psd, [["2025-08-01", "MDB", dir_, True]])[0][0::4], ("PSD", None))
        confere("registro mais novo com terceira sigla vale", partido(psd, [["2026-11-06", "PL", dir_, True]])[0][0], "PL")
        confere("registro mais novo com a sigla da eleição não desfaz a filiação, mas deixa aviso", partido(psd, [["2026-11-06", "MDB", dir_, True]])[0][0::4],
                ("PSD", "Depois da matéria, em 06/11/2026, o TSE ainda registra a pessoa em posto do MDB."))
        confere("quem já leu o conflito tira o aviso", partido(filia("PSD", "2025-09-01", conferido_em="2026-12-24"), [["2026-11-06", "MDB", dir_, True]])[0][0::4], ("PSD", None))
        confere("posto em vigor depois da eleição prova o partido", partido({}, [["2026-03-23", "PODE", dir_, True]])[0], ("PODE", "dirige o partido, segundo o TSE", "2026-03-23", None, None))
        confere("posto já vencido também prova, na data da posse nele", partido({}, [["2026-03-23", "MDB", dir_, False]])[0],
                ("MDB", "assumiu posto de direção no partido, segundo o TSE", "2026-03-23", None, None))
        confere("posto vencido num partido e em vigor em outro: vale o em vigor, com aviso", partido({}, [["2026-03-02", "PDT", dir_, False], ["2026-01-01", "PSB", dir_, True]])[0][0::4],
                ("PSB", "O TSE também registra a pessoa no PDT em 02/03/2026."))
        confere("dois postos em vigor: vale o mais novo, com aviso", partido({}, [["2025-05-01", "PSB", dir_, True], ["2026-07-10", "PSD", dir_, True]])[0][0::4],
                ("PSD", "O TSE também registra a pessoa em posto do PSB, desde 01/05/2025."))
        velho_ = "posto antigo"
        confere("posto que só repete um de antes da eleição não prova troca, e avisa", partido({}, [["2025-01-20", "UNIÃO", velho_, True]])[0],
                ("MDB", "partido na eleição de 2024", "2024-10-06", None,
                 "O TSE registra a pessoa em posto do UNIÃO desde antes da candidatura pelo MDB. O partido renovou a lista, e isso não prova troca."))
        confere("posto repetido no partido da eleição continua valendo", partido({}, [["2025-01-20", "MDB", velho_, True]])[0], ("MDB", "dirige o partido, segundo o TSE", "2025-01-20", None, None))
        confere("posto repetido não derruba a matéria nem a contribuição", (partido(psd, [["2026-01-20", "UNIÃO", velho_, True]])[0][0::4],
                partido({}, [["2026-01-20", "UNIÃO", velho_, True], ["2025-05-10", "UNIÃO", conta, False]])[0][0]), (("PSD", None), "UNIÃO"))
        antigos = [("UNIÃO", "PRESIDENTE", "2024-12-20"), ("PP", "VOGAL", "2023-11-20")]
        confere("o que é posto repetido: mesma lista logo em seguida, ou o mesmo cargo", [renovado(*x, antigos) for x in (
                ("2025-01-20", "UNIÃO", "TESOUREIRO"), ("2025-10-09", "PP", "VOGAL"), ("2026-07-01", "PP", "PRESIDENTE"), ("2025-01-20", "PSD", "PRESIDENTE"))], [True, True, False, False])
        confere("contribuição de filiado prova o partido", partido({}, [["2026-05-10", "MDB", conta, False]])[0][:3], ("MDB", "contribui como filiado, segundo as contas do partido no TSE", "2026-05-10"))
        confere("registro anterior à eleição suplementar não vale", partido({}, [["2025-02-01", "PT", dir_, False]], data="2026-05-17", suplementar=True)[0][:2], ("MDB", "partido na eleição suplementar"))
        confere("posto de antes da eleição, ainda em vigor, no mesmo partido", partido({}, direcao=[["2023-05-01", "MDB"]])[0][:3], ("MDB", "dirige o partido desde antes da eleição, segundo o TSE", "2023-05-01"))
        confere("posto velho em partido que não é o da eleição não vale", partido({}, direcao=[["2023-05-01", "PT"]])[0][:2], ("MDB", "partido na eleição de 2024"))
        confere("partido que mudou de nome sai com o nome novo", partido({}, eleicao="PMB")[0][:2], ("DEMOCRATA", "partido na eleição de 2024, quando se chamava PMB"))
        confere("a mesma sigla escrita de dois jeitos vira uma só", (sigla("PC do B"), sigla("PCDOB"), sigla("PODE"), sigla(None)), ("PCdoB", "PCdoB", "PODE", None))
        def lista(sigla_, desde, lidas={}, registros=(), nome=E, em="2026-04-01", **eleito):
            q = Prefeitos(pasta, HOJE, (leituras, []), partidos=lidas, filiados={ibge: [{"nome": "VICE NA MESMA LISTA", "partido": "PV", "filiado_em": "2020-04-01", "lista_em": em},
                                                                                               {"nome": nome, "partido": sigla_, "filiado_em": desde, "lista_em": em}]}).montar()
            q.municipios[ibge]["eleito"].update({"partido": "MDB", "direcao": []} | eleito)
            q.municipios[ibge]["filiacoes"] = [[E, [list(r) for r in registros]]]
            return q._partido(ibge, "eleito", E, None)
        na_lista = lambda sigla_, desde: (sigla_, f"filiação de {desde}, na lista do TSE de 01/04/2026", "2026-04-01", None, None)
        confere("lista de filiados confirma a sigla da eleição", lista("MDB", "2015-09-30"), na_lista("MDB", "30/09/2015"))
        confere("lista de filiados mostra a troca feita depois da eleição", lista("PSD", "2025-12-08"), na_lista("PSD", "08/12/2025"))
        confere("lista vale mais que posto anterior a ela, com aviso se o posto é mais novo que a filiação e segue em vigor",
                [lista("PSD", "2025-12-08", registros=[[x, "PP", dir_, True]])[0::4] for x in ("2025-05-10", "2026-02-01")],
                [("PSD", None), ("PSD", "O TSE também registra a pessoa em posto do PP, desde 01/02/2026.")])
        confere("posto tomado depois da lista mostra troca nova", lista("MDB", "2015-09-30", registros=[["2026-07-20", "PSD", dir_, True]])[:3], ("PSD", "dirige o partido, segundo o TSE", "2026-07-20"))
        confere("posto depois da lista que só repete a sigla da eleição não desfaz a troca, e avisa", lista("PSD", "2025-12-08", registros=[["2026-10-02", "MDB", dir_, True]])[0::4],
                ("PSD", "O TSE também registra a pessoa em posto do MDB, desde 02/10/2026."))
        confere("matéria mais nova que a filiação da lista continua valendo, com aviso", lista("MDB", "2015-09-30", psd)[0::4],
                ("PSD", "Depois da matéria, a lista de filiados do TSE de 01/04/2026 ainda trazia a pessoa no MDB."))
        confere("matéria mais nova que a lista vale sem aviso", lista("MDB", "2015-09-30", filia("PSD", "2026-09-01"))[0::4], ("PSD", None))
        confere("filiação da lista mais nova que a matéria passa à frente", lista("PP", "2025-10-27", psd), na_lista("PP", "27/10/2025"))
        confere("lista que confirma a matéria não gera aviso", lista("PSD", "2025-08-30", psd)[0::4], ("PSD", None))
        confere("filiação velha em partido que não é o da candidatura só avisa", lista("REDE", "2016-04-01")[0::4],
                ("MDB", "A lista de filiados do TSE de 01/04/2026 traz a pessoa no REDE desde antes da candidatura pelo MDB."))
        confere("fora da lista: fica a sigla conhecida, com aviso", lista(None, None)[0::4], ("MDB", "A lista de filiados do TSE de 01/04/2026 não trazia a pessoa em partido nenhum."))
        confere("lista não vale para outra pessoa nem para quem foi eleito depois dela", (lista("PSD", "2025-12-08", nome="OUTRA PESSOA QUALQUER")[0],
                lista("PSD", "2025-12-08", data="2026-05-17", suplementar=True)[0]), ("MDB", "MDB"))
        conta_de = lambda nome, cpf, data, sigla="PT", tipo="CONTRIBUIÇÕES - DE FILIADOS", esfera="Municipal", mun="123": {
            "DS_RECEITA": tipo, "NR_CPF_CNPJ_DOADOR": cpf, "NM_DOADOR": nome, "DS_TP_ESPERA_PARTIDARIA": esfera, "CD_MUNICIPIO": mun, "DT_RECEITA": data, "SG_PARTIDO": sigla}
        linhas = [conta_de("ANA LIMA", "1", "05/03/2025"), conta_de("ANA LIMA", "1", "05/04/2025"),                                      # dois pagamentos: vale o último
                  conta_de("ANA LIMA", "1", "05/05/2025", "PSB"),                                                                          # um só: não vale
                  conta_de("ANA LIMA", "1", "01/09/2024", "PL"), conta_de("ANA LIMA", "1", "02/09/2024", "PL"),                          # antes da eleição
                  conta_de("ANA LIMA", "1", "05/06/2025", "PV", "DOAÇÕES PARA MANUTENÇÃO DO PARTIDO"), conta_de("ANA LIMA", "1", "06/06/2025", "PV", "DOAÇÕES PARA MANUTENÇÃO DO PARTIDO"),
                  conta_de("RUI SÁ", "9", "05/03/2025", "MDB"), conta_de("Rui Sa", "9", "05/04/2025", "MDB"),                            # sem CPF conhecido: nome igual na própria cidade
                  conta_de("RUI SÁ", "8", "05/03/2025", "PDT", esfera="Nacional"), conta_de("RUI SÁ", "8", "05/04/2025", "PDT", esfera="Nacional")]      # e não no diretório nacional
        confere("contribuições: só de filiado, repetida e depois da eleição", contribuicoes(linhas, {"1": "t1"}, {("00123", "RUI SA"): "t2"}),
                {"t1": [["2025-04-05", "PT", 2]], "t2": [["2025-04-05", "MDB", 2]]})
        q = Prefeitos(pasta, HOJE, (leituras, []), partidos={}).montar()
        q.municipios[ibge]["eleito"]["urna"], q.alertas, q.sem_cidade = "LEO DA SERRA", collections.defaultdict(list), []
        with open(os.path.join(pasta, "noticias_prefeitos", "manchetes.json"), "w", encoding="utf-8") as g:
            json.dump({"manchetes": [[dia(4), "Leo da Serra se filia ao PSDB em ato com a direção nacional", "https://exemplo.com.br/1", "exemplo.com.br"],
                                     [dia(4), "PSD filia cinco prefeitos no Piauí", "https://exemplo.com.br/2", "exemplo.com.br"],
                                     [dia(4), "Fulano de Tal se filia ao PL", "https://exemplo.com.br/3", "exemplo.com.br"]]}, g)
        q._manchetes()
        confere("filiação sem a cidade no título: acha pelo nome de urna", {k: [(a["tipo"], a["cita"]) for a in v] for k, v in q.alertas.items()}, {ibge: [("partido", ["eleito"])]})
        confere("filiação de prefeitos sem cidade nem nome: vai para a lista da rodada", [x[1] for x in q.sem_cidade], ["PSD filia cinco prefeitos no Piauí"])
        confere("filiação noticiada depois da prova do partido põe a cidade na fila", bool(q._decidir(ibge)["aviso_partido"]), True)
        confere("saiu do partido sem destino conhecido", partido(filia(None, "2026-04-06", deixou="MDB"))[0][:2], (None, "deixou o MDB, segundo Jornal"))
        ida = {"uf": q.municipios[ibge]["uf"], "de": "MDB", "para": "PSD", "aviso": "A imprensa contou 40 prefeitos do estado que trocaram o MDB pelo PSD, sem os nomes", "fonte": "Jornal", "fonte_data": "2026-11-07"}
        def em_grupo(lidas, **mais):
            q = Prefeitos(pasta, HOJE, (leituras, []), partidos=lidas, migracoes=[ida | mais])
            q.municipios, q.alertas = p.municipios, collections.defaultdict(list)
            sigla_, _, data, _, _ = q._partido(ibge, "eleito", E, None)
            return sigla_, q._migracao(ibge, sigla_, data)
        confere("ida em grupo sem os nomes: a sigla fica, com o aviso", em_grupo(filia("MDB", "2025-09-01")),
                ("MDB", "A imprensa contou 40 prefeitos do estado que trocaram o MDB pelo PSD, sem os nomes (Jornal, 07/11/2026)."))
        confere("ida em grupo não avisa quem tem prova mais nova, outra sigla ou outro estado",
                (em_grupo(filia("MDB", "2026-12-01"))[1], em_grupo(psd)[1], em_grupo(filia("MDB", "2025-09-01"), uf="XX")[1]), (None, None, None))
        na_fila = {x["ibge"] for x in p.fila}
        confere("toda dúvida vai para a leitura do mês", {k for k, n in p.no_cargo.items() if n["situacao"] == "a_confirmar"} <= na_fila, True)

    # leituras guardadas no repositório: campos obrigatórios, situação conhecida e endereço da fonte
    leituras, auditoria = ler_leituras()
    ruins = [x.get("municipio") for x in leituras.values() if x["situacao"] not in ("eleito", "suplementar", "vice", "vice_exercicio", "interino", "outro", "a_confirmar")
             or x["situacao"] != "a_confirmar" and not (x["nome"] and (x["url"] or "").startswith("https://") and x["fonte"])
             or x["situacao"] == "a_confirmar" and not x["obs"]]
    confere("leituras sem nome, fonte, endereço ou motivo", ruins, [])
    ruins = [x.get("municipio") for v in ler_partidos().values() for x in v if not (x["nome"] and x["fonte"] and x["url"].startswith("https://") and len(x["fonte_data"]) == 10
             and (x["partido"] or x.get("deixou")))]
    confere("filiações sem nome, sigla, fonte, endereço ou data", ruins, [])

    ruins = [k for k, xs in ler_filiados().items() for x in xs if not (len(k) == 7 and x["nome"] and re.fullmatch(r"\d{4}-\d\d-\d\d", x["lista_em"]) and bool(x["partido"]) == bool(x["filiado_em"])
             and (x["filiado_em"] or "") <= x["lista_em"])]
    confere("lista de filiados sem município, nome, sigla ou data", ruins, [])
    lista_automatica(confere)
    mudancas(confere)
    quem_saiu(confere)

    ruins = [x for x in ler_migracoes() if not (len(x["uf"]) == 2 and x["de"] and x["para"] and x["aviso"] and x["fonte"] and x["url"].startswith("https://") and len(x["fonte_data"]) == 10)]
    confere("idas em grupo sem estado, siglas, aviso, fonte, endereço ou data", ruins, [])

    arq = os.path.join(a.recortes, "prefeitos_cobertura.json")
    if os.path.exists(arq):
        with open(arq, encoding="utf-8") as f:
            c = json.load(f)
        lista = os.path.join(a.recortes, "municipio")
        sem_fonte, nome_em_duvida, vistos = [], [], 0
        for x in sorted(os.listdir(lista)) if os.path.isdir(lista) else []:
            with open(os.path.join(lista, x), encoding="utf-8") as f:
                n = json.load(f).get("no_cargo")
            if not n:
                continue
            vistos += 1
            if n["situacao"] == "a_confirmar":
                nome_em_duvida += [x] * bool(n["nome"] or not n["motivo"])
            else:
                sem_fonte += [x] * (not n["fontes"] or not n["nome"])
        confere("nome mostrado sem fonte", sem_fonte[:5], [])
        confere('"a confirmar" com nome ou sem motivo', nome_em_duvida[:5], [])
        print(f"recortes: {vistos} fichas; {c['confirmados']} de {c['municipios']} municípios com o prefeito confirmado")

    for e in erros:
        print("✗", e)
    print(f"{feitos - len(erros)} de {feitos} conferências certas")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(principal())
