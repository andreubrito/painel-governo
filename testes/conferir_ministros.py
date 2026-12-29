"""Confere as regras dos requerimentos de informação, da agenda e das viagens dos ministros que não dependem do dado do dia (coleta/agendas.py,
tratamento/agenda.py, tratamento/pedidos.py, recortes/ministros.py e a validação), com pessoas e pedidos fictícios.

Uso: python testes/conferir_ministros.py
Sai com código 1 se alguma regra der resposta diferente da esperada.

1. O que se guarda do e-Agendas: só reunião e audiência de ministro, e das pessoas só quem é do Congresso. CPF e nome de particular não ficam.
2. Quem é o parlamentar: nome incompleto, com partido ao lado, no assunto da reunião, e os que serviriam a mais de um.
3. Quem conta: só quem estava no exercício do mandato no dia, em qualquer legislatura; o ministro licenciado não; quem trocou de Casa é um só.
4. O que é viagem a serviço: a ida para casa fica fora, a que junta as duas coisas entra; custo sem o que foi devolvido.
5. Os requerimentos de informação: a que ministério, vencido ou no prazo, os em série numa linha, os do Senado e a autoria escrita por extenso.
6. A validação reprova a conta que não fecha, o dado pessoal que escapou para um texto e a fonte que encolheu; a que só atrasou vira aviso.
7. O .zip da CGU: o índice sai num pedido só, e cada arquivo de dentro, em outro. Ela recusa quem faz muitos pedidos seguidos.
"""
import datetime as dt
import io
import json
import os
import sys
import tempfile
import types
import zipfile

import duckdb

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, "testes"))
from coleta import arquivos  # noqa: E402
from coleta.agendas import ler_mes  # noqa: E402
from coleta.senado import prazo_de_resposta  # noqa: E402
from conferir_governo import montar  # noqa: E402
from recortes import ministros  # noqa: E402
from tratamento.agenda import Congressistas, destinos, e_agenda, legislatura, limpo, sem_abertura  # noqa: E402
from tratamento.modelo import chave_busca  # noqa: E402
from tratamento.pedidos import autoria_senado  # noqa: E402
from validacao.regras import _aviso_informacoes, _conferir_ministros, validar_fonte  # noqa: E402

HOJE = dt.date(2026, 12, 29)
gente = lambda casa, nome, civil, uf, partido="PX", **k: {"nome": nome, "nome_civil": civil, "casa": casa, "uf": uf, "partido": partido, "em_exercicio": True, **k}
PARL = {"camara-1": gente("camara", "Ana Inventada", "Ana Inventada Alves", "SP"), "camara-2": gente("camara", "Dr. Bruno Imaginário", "Bruno Imaginário de Souza", "GO"),
        "camara-4": gente("camara", "Caio Suposto Filho", "Caio Suposto Neves Filho", "RS"), "camara-5": gente("camara", "Luiz Carlos", "Luiz Carlos Dias", "AP"),
        "camara-6": gente("camara", "Luiz Carlos Fictício", "Luiz Carlos Fictício Lima", "PR"), "senado-3": gente("senado", "Caio Suposto", "Caio Suposto Neves", "RS"),
        "senado-7": gente("senado", "Dora", "Dora Lenda da Costa", "BA"), "senado-8": gente("senado", "Elisa Quimera", "Elisa Quimera", "PE"), "senado-9": gente("senado", "Iris Miragem", "Iris Miragem de Melo", "MA")}
FIM, POSSE = "2023-01-31T23:59", "2023-02-01T12:00"
HISTORICO = {"1": [("2019-02-01T10:00", "Exercício"), (FIM, "FIM_MANDATO"), (POSSE, None), (POSSE, "Exercício")], "2": [(POSSE, "Exercício"), ("2024-03-01T09:00", "Licença"), ("2024-06-01T09:00", "Exercício")],
             "4": [(POSSE, "Exercício")], "5": [(POSSE, "Exercício")], "6": [(POSSE, "Exercício")]}
CADASTRO = [(1, "Ana Inventada", "Ana Inventada Alves", 56, 57), (2, "Dr. Bruno Imaginário", "Bruno Imaginário de Souza", 57, 57), (70, "Gil Passado", "Gil Passado Reis", 54, 56), (71, "Íris Miragem", "IRIS MIRAGEM DE MELO", 55, 56),
            (72, "Hugo Remoto", "Hugo Remoto Luz", 50, 54), (73, "Rita Suplente", "Rita Suplente Melo", 56, 56)]
ANTIGOS = {"73": {"legislatura": 56, "eventos": [{"dataHora": "2021-03-01T10:00", "situacao": "Exercício"}, {"dataHora": "2021-07-01T10:00", "situacao": "SUPLENCIA"}]}}
SENADO = [("3", "Caio Suposto", "Caio Suposto Neves", "RS", [("2019-02-01", None)]), ("7", "Dora", "Dora Lenda da Costa", "BA", [("2023-02-01", None)]), ("8", "Elisa Quimera", "Elisa Quimera", "PE", [("2023-02-01", "2023-02-02"), ("2025-07-01", None)]),
          ("9", "Iris Miragem", "Iris Miragem de Melo", "MA", [("2023-02-01", None)]), ("80", "Mara Antiga", "Mara Antiga Sá", "TO", [("2015-02-01", "2023-01-31")]), ("81", "Nilo Remoto", "Nilo Remoto Sá", "AC", [("2003-02-01", "2011-01-31")])]
CSV = '''"ID do registro","Órgão/Entidade","Nome","Cargo/Função","Tipo de exercício","Tipo de registro","Data de início","Hora de início","Forma de realização","Assunto do Compromisso","Participantes"
"1","Ministério da Fazenda","ELISA QUIMERA","Ministra de Estado","Titular","Reunião","15-03-2024","10:00","Presencial","Dívida do estado (CPF: ***.123.456-**)","Agentes públicos participantes: Dep. Ana Inventada (CPF: ***.111.222-**) / Deputada Federal / Câmara dos Deputados || Zeca Particular / Assessor da deputada / Câmara dos Deputados"
"2","Ministério da Fazenda","ELISA QUIMERA","Ministra de Estado","Titular","Evento","16-03-2024","10:00","Presencial","Abertura","Senador Caio Suposto / Senador / Senado Federal"
"3","Ministério da Fazenda","ELISA QUIMERA","Ministra de Estado","Titular","Audiência","17-03-2024","","Virtual","Pauta da assembleia","Rui Local / Deputado Estadual / Assembleia Legislativa"
"4","Ministério da Fazenda","OTTO CARREIRA","Ministro de Primeira Classe","Titular","Reunião","18-03-2024","11:00","Presencial","Acordo","Ana Inventada / Deputada Federal / Câmara dos Deputados"
"5","Ministério da Fazenda","PIA RESERVA","Ministra Substituta","Substituto","Reunião","19-03-2024","11:00","Presencial","Acordo","Ana Inventada / Deputada Federal / Câmara dos Deputados"
'''
SAUDE, FAZENDA = ("Ministério da Saúde", "ANA INVENTADA DA SILVA", "Ministra da Saúde"), ("Ministério da Fazenda", "ELISA QUIMERA", "Ministra da Fazenda")
# (dia, ministério, assunto, [(nome, cargo)], quem conta)
REUNIOES = [
    ("2023-01-20", SAUDE, "Quem já era deputada na legislatura anterior", [("Ana Inventada", "Deputada Federal")], ["camara-1"]),
    ("2023-01-20", SAUDE, "Quem só tomou posse em fevereiro", [("Bruno Imaginário", "Deputado Federal")], []),
    ("2023-01-21", SAUDE, "Quem deixou o Congresso em janeiro", [("Dep. Gil Passado", ""), ("Mara Antiga", "Senadora")], ["camara-70", "senado-80"]),
    ("2023-01-22", SAUDE, "Era deputada, hoje é senadora: uma pessoa só", [("Íris Miragem", "Deputada Federal")], ["senado-9"]),
    ("2023-01-23", SAUDE, "Suplente que serviu na legislatura, mas não naquele dia", [("Rita Suplente", "Deputada Federal")], []),
    ("2024-02-10", SAUDE, "Quem já tinha deixado o Congresso", [("Gil Passado", "Deputado Federal")], []),
    ("2024-04-10", SAUDE, "Quem estava de licença", [("Bruno Imaginário", "Deputado Federal"), ("Dora", "Senadora")], ["senado-7"]),
    ("2024-05-02", FAZENDA, "Audiência com o Deputado Luiz Carlos Fictício (PX/PR)", [], ["camara-6"]),
    ("2024-05-03", SAUDE, "Reunião de ministras", [("Elisa Quimera", "Senadora"), ("Ana Inventada", "Deputada Federal")], ["camara-1"]),
    ("2026-08-01", SAUDE, "De volta ao Senado &amp; à tribuna. Contato: gabinete@exemplo.leg.br, (61) 3333-4444", [("Elisa Quimera", "Senadora")], ["senado-8"])]
CASA_LEI = "Deslocamento para a cidade de residência, conforme a Lei de Diretrizes Orçamentárias, que autoriza a despesa mesmo sem cumprir compromissos de agenda."
VIAGENS = [   # (situação, órgão, nome, início, fim, destinos, motivo, diárias, passagens, devolução, outros)
    ("Realizada", SAUDE[0], SAUDE[1], "2026-03-02", "2026-03-04", "Recife/PE,Olinda/PE,Brasília/DF", "Processo 25000.012345/2026-11. Participar da entrega de ambulâncias", 900.0, 1500.5, 100.5, 50.0),
    ("Realizada", SAUDE[0], SAUDE[1], "2026-03-06", "2026-03-08", "São Paulo/SP", CASA_LEI, 0.0, 900.0, 0.0, 0.0),
    ("Realizada", SAUDE[0], SAUDE[1], "2026-04-06", "2026-04-08", "São Paulo/SP", "Visita ao hospital e retorno à residência no fim de semana", 300.0, 0.0, 0.0, 0.0),
    ("Cancelada", SAUDE[0], SAUDE[1], "2026-05-06", "2026-05-08", "Belém/PA", "Participar de cerimônia", 0.0, 0.0, 0.0, 0.0),
    ("Realizada", FAZENDA[0], FAZENDA[1], "2026-06-01", "2026-06-05", "PEQUIM/CHINA,Seul/Coréia do Sul", "Missão oficial à Ásia", 4000.0, 20000.0, 0.0, 0.0),
    ("Realizada", FAZENDA[0], FAZENDA[1], "2026-07-01", "2026-07-02", "Brasília/DF", "Reunião de trabalho", 0.0, 500.0, 0.0, 0.0)]
SERIE = "Requer informações {} Ministra da Saúde sobre a falta de insulina no Município de {}/SP."
PEDIDOS = [   # (id, número, ementa, situação, autor, andamento lido)
    (11, 11, SERIE.format("à", "Atlântida"), "Aguardando Resposta", 1, {"prazo": "2026-11-20"}), (12, 12, SERIE.format("à", "Lemúria"), "Aguardando Resposta", 1, {"prazo": "2027-01-10"}),
    (13, 13, SERIE.format("à", "Atlântida"), "Aguardando Resposta", 2, {"prazo": "2027-01-15"}), (14, 14, "Requer informações à Ministra da Saúde sobre o preço dos remédios de uso contínuo.", "Aguardando Resposta", 1, {"prazo": "2027-01-20", "resposta": "2026-12-20"}),
    (15, 15, "Requer informações à Ministra da Fazenda sobre as metas do ensino médio.", "Aguardando Resposta", 99, {"prazo": "2026-12-28", "oficio": "Ofício 1ª Sec 90/2026, ao Ministro da Educação"}),
    (16, 16, "Requer informações à Ministra da Fazenda sobre a dívida dos municípios.", "Aguardando Remessa ao Arquivo", 2, None), (17, 17, "Requer informações à Ministra da Fazenda sobre a taxa de juros do crédito rural.", "Aguardando Envio ao Executivo", 2, None)]


def grava(base, pasta, nome, dado):
    os.makedirs(os.path.join(base, pasta), exist_ok=True)
    with open(os.path.join(base, pasta, nome), "w", encoding="utf-8") as f:
        json.dump(dado, f, ensure_ascii=False)


def tabela(base, nome, colunas, linhas):
    con = duckdb.connect()
    con.execute(f"create table t ({', '.join(c + ' varchar' for c in colunas)})")
    con.executemany(f"insert into t values ({', '.join('?' * len(colunas))})", [[None if v is None else str(v) for v in x] for x in linhas])
    con.execute(f"copy t to '{os.path.join(base, 'camara', nome)}' (format parquet)")


def base_ficticia(base):
    grava(base, "camara", "historico.json", {i: [{"dataHora": d, "situacao": s} for d, s in es] for i, es in HISTORICO.items()})
    grava(base, "camara", "historico_antigos.json", ANTIGOS)
    tabela(base, "cadastro.parquet", ("uri", "nome", "nomeCivil", "idLegislaturaInicial", "idLegislaturaFinal"), [(f"https://exemplo/deputados/{i}", *x) for i, *x in CADASTRO])
    grava(base, "senado", "senadores_legislaturas.json", [{"IdentificacaoParlamentar": {"CodigoParlamentar": c, "NomeParlamentar": n, "NomeCompletoParlamentar": civil, "SiglaPartidoParlamentar": "PX"},
                                                           "Mandatos": {"Mandato": {"UfParlamentar": uf, "Exercicios": {"Exercicio": [{"DataInicio": a, "DataFim": b} for a, b in ps]}}}} for c, n, civil, uf, ps in SENADO])
    meses = {}
    for k, (dia, (orgao, nome, cargo), assunto, quem, _) in enumerate(REUNIOES):
        m = meses.setdefault(dia[:7], {"compromissos": [], "ministros": [[*SAUDE, True, "2023-01-02", "2025-03-01", 9], [*FAZENDA, True, "2023-01-02", "2025-06-30", 5]] if dia < "2025" else [[*SAUDE, True, "2026-01-02", "2026-12-01", 4]]})
        m["compromissos"].append({"id": str(k), "orgao": orgao, "ministro": nome, "cargo": cargo, "tipo": "Reunião", "dia": dia, "hora": f"{8 + k:02d}:00", "virtual": k == 5, "assunto": assunto, "gente": [[n, c, "Congresso Nacional"] for n, c in quem]})
    for m, d in meses.items():
        grava(base, "agendas", f"{m}.json", d)
    grava(base, "viagens", "2026.json", [{"id": str(k), "pcdp": f"PCDP {k}", "situacao": s, "orgao": o, "solicitante": o, "nome": n, "inicio": a, "fim": b, "destinos": d, "motivo": m, "diarias": di, "passagens": pa, "devolucao": de, "outros": ou}
                                         for k, (s, o, n, a, b, d, m, di, pa, de, ou) in enumerate(VIAGENS)])
    tabela(base, "informacoes.parquet", ("id", "numero", "ano", "ementa", "dataApresentacao", "ultimoStatus_descricaoSituacao", "ultimoStatus_descricaoTramitacao"), [(i, n, 2026, e, "2026-10-01T10:00", s, None) for i, n, e, s, *_ in PEDIDOS])
    tabela(base, "informacoes_autores.parquet", ("idProposicao", "idDeputadoAutor", "nomeAutor", "siglaPartidoAutor", "siglaUFAutor", "ordemAssinatura"),
           [(i, a, PARL.get(f"camara-{a}", {"nome": "Gil Passado"})["nome"], "PX", "SP", 1) for i, _, _, _, a, _ in PEDIDOS])
    grava(base, "camara", "informacoes_abertas.json", {str(i): {"inicio": "2026-10-20", "prazo": x["prazo"], "oficio": x.get("oficio"), "remessa": "2026-10-19", "resposta": x.get("resposta"), "mais_prazo": None} for i, *_, x in PEDIDOS if x})
    grava(base, "senado", "informacoes.json", [{"identificacao": "RQS 50/2026", "ementa": "Requer, ao Ministro de Estado da Educação, informações sobre as bolsas de pesquisa no exterior.", "situacaoAtual": s, "tramitando": t, "dataApresentacao": "2026-09-01",
                                                "dataSituacaoAtual": "2026-10-05", "autoria": "Senadora Dora (PX/BA)", "codigoMateria": 500} for s, t in (("AGUARDANDO INFORMAÇÕES", "Sim"), ("APROVADA", "Sim"), ("AGUARDANDO INFORMAÇÕES", "Não"))]
          + [{"identificacao": "REQ 9/2026 - CAS", "ementa": "Requer que sejam prestadas, pela Ministra de Estado da Saúde, informações sobre os leitos de terapia intensiva.", "situacaoAtual": "AGUARDANDO INFORMAÇÕES", "tramitando": "Sim",
              "dataApresentacao": "2026-09-08", "dataSituacaoAtual": "2026-10-06", "autoria": "Senadora Elisa Quimera (PX/PE)", "codigoMateria": 501, "prazo": "2026-11-05"}])


def _niveis(pasta, nome, novo):
    out = []
    _aviso_informacoes(pasta, nome, {"n": novo}, {"n": 400}, "n", lambda m: out.append("ok"), lambda m: out.append("aviso"))
    return out


class Servidor:
    """Um servidor de mentira com um .zip: entrega os pedaços pedidos e anota os pedidos."""

    def __init__(self, dados):
        self.dados, self.pedidos = dados, []

    def abrir(self, req, **_):
        de, ate = (int(x) for x in req.get_header("Range").removeprefix("bytes=").split("-"))
        ate = min(ate, len(self.dados) - 1)
        self.pedidos.append((de, ate))
        r = io.BytesIO(self.dados[de:ate + 1])
        r.status, r.headers = 206, {"Content-Range": f"bytes {de}-{ate}/{len(self.dados)}"}
        return r


def ler_zip(textos, fim=None):
    """(o que o painel leu de um .zip com estes arquivos, pedidos para o índice, pedidos para tudo). `fim`: quanto do fim do arquivo vem de uma vez."""
    pacote = io.BytesIO()
    with zipfile.ZipFile(pacote, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, texto in textos.items():
            z.writestr(nome, texto)
    servidor, abrir, com_fim = Servidor(pacote.getvalue()), arquivos.urllib.request.urlopen, arquivos._ComFim
    arquivos.urllib.request.urlopen = servidor.abrir
    if fim:
        arquivos._ComFim = lambda url, tamanho: com_fim(url, tamanho, fim)
    try:
        indice = arquivos.indice_do_zip("http://ficticio/a.zip", len(servidor.dados))
        do_indice, lidos = len(servidor.pedidos), {}
        with tempfile.TemporaryDirectory() as tmp:
            for nome, info in indice.items():
                with open(arquivos.baixar_membro("http://ficticio/a.zip", info, os.path.join(tmp, nome)), encoding="utf-8") as f:
                    lidos[nome] = f.read()
        return lidos, do_indice, len(servidor.pedidos)
    finally:
        arquivos.urllib.request.urlopen, arquivos._ComFim = abrir, com_fim


def principal():
    erros, feitos = [], 0

    def confere(rotulo, veio, esperado):
        nonlocal feitos
        feitos += 1
        if veio != esperado:
            erros.append(f"{rotulo}: veio {veio!r}, esperado {esperado!r}")

    with tempfile.TemporaryDirectory() as base:
        # 1. o que se guarda do e-Agendas
        csv = os.path.join(base, "2024-03.csv")
        with open(csv, "w", encoding="utf-8") as f:
            f.write(CSV)
        mes = ler_mes(csv)
        confere("e-Agendas: do Congresso, só quem é do Congresso", [(x["id"], x["gente"]) for x in mes["compromissos"]], [("1", [["Dep. Ana Inventada", "Deputada Federal", "Câmara dos Deputados"]])])
        confere("e-Agendas: a conta tem as reuniões e audiências da ministra, sem evento, diplomata de carreira nem substituta", [(x[1], x[-1]) for x in mes["ministros"]], [("ELISA QUIMERA", 2)])
        confere("e-Agendas: nada de CPF nem de particular", [p for p in ("***", "Zeca", "Rui Local") if p in json.dumps(mes, ensure_ascii=False)], [])

        # 2. quem é o parlamentar
        c = Congressistas(PARL)
        for nome, cargo, esperado in (
                ("Dep. Ana Inventada (PX/SP)", "", "camara-1"), ("Bruno Imaginario", "Deputado Federal", "camara-2"), ("BRUNO IMAGINÁRIO DE SOUZA", "Deputado Federal - GO", "camara-2"), ("Senador Caio Suposto", "", "senado-3"),
                ("Caio Suposto Filho", "Deputado Federal (PX/RS)", "camara-4"), ("Dora", "Senadora", "senado-7"), ("Luiz Carlos Fictício", "Deputado Federal", "camara-6"), ("Zeca Particular", "Deputado Federal", None), ("Caio", "", None)):
            confere(f"nome: {nome} ({cargo})", c.quem(nome, cargo), esperado)
        for texto, esperado in (("Audiência com o Deputado Luiz Carlos Fictício (PX/PR)", ["camara-6"]), ("Reunião com a Deputada Estadual Ana Inventada", []), ("Reunião com assessor do Senador Caio Suposto", []),
                                ("Pauta da Senadora Dora - PX/BA e do Dep. Caio Suposto Filho", ["senado-7", "camara-4"]), ("Ana Inventada, prefeita", [])):
            confere(f"assunto: {texto}", c.no_texto(texto), esperado)

        # 3. quem conta, com a base inteira
        confere("legislatura do dia", [legislatura(d) for d in ("2023-01-31", "2023-02-01", "2027-01-31", "2027-02-01")], [2019, 2023, 2023, 2027])
        pastas = montar(base, HOJE, parl=PARL)
        base_ficticia(base)
        saida = os.path.join(base, "saida")
        r = types.SimpleNamespace(m=types.SimpleNamespace(base=base, parl=PARL, hoje=HOJE), saida=saida, _fonte=lambda *a, **k: {"fontes": list(a)})
        ler = lambda n: json.load(open(os.path.join(saida, "governo", n), encoding="utf-8"))
        d = ministros.gerar(r, lambda s, n, x: grava(os.path.dirname(os.path.join(s, n)), "", os.path.basename(n), x), pastas)
        listas = {a: ler(f"agenda/{a}.json") for a in d["resumo"]["agenda"]}
        veio = {(l[0], l[4]): [tuple(listas[a]["quem"][q][:2]) for q in l[6]] for a in listas for l in listas[a]["linhas"]}
        todos = {i: p["nome"] for i, p in PARL.items()} | {"camara-70": "Gil Passado", "senado-80": "Mara Antiga"}
        for dia, _, assunto, _, esperado in REUNIOES:
            confere(f"reunião: {assunto}", veio.get((dia, limpo(assunto, 160)), []), [(i if i in PARL else None, todos[i]) for i in esperado])
        confere("reuniões do ano: com parlamentar, parlamentares e ao todo", d["resumo"]["agenda"], {"2023": [3, 4, 14], "2024": [3, 3, 42], "2026": [1, 1, 4]})
        confere("assunto sem e-mail, telefone nem marcação", [l[4] for l in listas["2026"]["linhas"]], ["De volta ao Senado & à tribuna. Contato"])

        # 4. viagens
        v = ler("viagens/2026.json")
        confere("viagens a serviço, com destino, motivo e custo", [(v["ministros"][l[3]][0], l[4], l[5], l[6]) for l in v["linhas"]],
                [("Elisa Quimera", [["Pequim", "China"], ["Seul", "Coreia do Sul"]], "Missão oficial à Ásia", 24000.0), ("Ana Inventada da Silva", [["São Paulo", "SP"]], "Visita ao hospital e retorno à residência no fim de semana", 300.0),
                 ("Ana Inventada da Silva", [["Recife", "PE"], ["Olinda", "PE"]], "Participar da entrega de ambulâncias", 2350.0)])
        confere("viagens: conta do ano, idas para casa e sem passagem", (v["conta"], v["fora"], v["sem_passagem"]), ([3, 2, 2, 26650], 2, 1))
        for motivo, esperado in ((CASA_LEI, False), ("Retorno ao estado de origem, independentemente de haver compromissos oficiais a cumprir", False), ("Conforme e-mail da Coordenação de Agenda, ida para o domicílio", False),
                                 ("Ida à residência e participação em seminário no sábado", True), ("Cumprir agenda em Recife, retornando à cidade de residência", True), ("Inauguração de escola", True)):
            confere(f"é agenda? {motivo}", e_agenda(motivo), esperado)
        confere("motivo sem o número do processo", sem_abertura("Processo SEI nº 25000.012345/2026-11 - participar da abertura do congresso"), "Participar da abertura do congresso")
        confere("destinos sem repetir e sem Brasília", destinos("LISBOA/PORTUGAL,Lisboa/Portugal,Brasília/DF,Estados Unidos/Estados Unidos da América"), [["Lisboa", "Portugal"], ["Estados Unidos", "Estados Unidos"]])

        # 5. requerimentos de informação
        i = ler("informacoes.json")
        linhas = [(g["p"], g.get("s"), [(q[1], q[7], q[9], q[10]) for q in g["q"]]) for g in i["grupos"]]
        confere("requerimentos à espera, do prazo mais antigo ao mais novo, com a série numa linha só", linhas, [
            (["educacao"], "As bolsas de pesquisa no exterior", [("RQS 50/2026", "senado-7", "senado", None)]),
            (["saude"], "Os leitos de terapia intensiva", [("REQ 9/2026 - CAS", "senado-8", "vencido", "2026-11-05")]),
            (["saude"], "A falta de insulina no Município de Atlântida/SP", [("RIC 11/2026", "camara-1", "vencido", "2026-11-20"), ("RIC 12/2026", "camara-1", "prazo", "2027-01-10")]),
            (["educacao"], "As metas do ensino médio", [("RIC 15/2026", None, "vencido", "2026-12-28")]),
            (["saude"], "A falta de insulina no Município de Atlântida/SP", [("RIC 13/2026", "camara-2", "prazo", "2027-01-15")])])
        confere("requerimentos do ano: apresentados, assuntos, respondidos, à espera, vencidos e a caminho", i["anos"], {"2026": [7, 6, 2, 4, 2, 1]})
        fichas = {(p["casa"], chave_busca(p["nome"])): k for k, p in PARL.items()}
        for texto, esperado in (("Senadora Dora (PX/BA)", (("senado-7", "Dora", "PX", "BA"), 0)), ("Deputada Federal Ana Inventada (PX/SP), Senadora Dora (PX/BA)", (("camara-1", "Ana Inventada", "PX", "SP"), 1)),
                                ("Senador Caio Suposto (PX/RS) e outros.", (("senado-3", "Caio Suposto", "PX", "RS"), True)), ("Líder do PX Caio Suposto (PX/RS)", (("senado-3", "Caio Suposto", "PX", "RS"), 0)),
                                ("Comissão de Assuntos Fictícios", ((None, "Comissão de Assuntos Fictícios", None, None), 0)), ("Autoria não registrada", ((None, None, None, None), 0))):
            confere(f"autoria no Senado: {texto}", autoria_senado(texto, fichas), esperado)

        for nome, ditos, esperado in (("o do andamento mais novo", [("2024-04-17", "Remetido Ofício. Prazo para resposta: 17/05/2024."), ("2024-06-01", "Prorrogado. Prazo para resposta: 17/06/2024.")], "2024-06-17"),
                                      ("nenhum andamento diz", [("2024-04-10", "Aprovado o requerimento.")], None)):
            confere(f"prazo no Senado: {nome}", prazo_de_resposta({"autuacoes": [{"informesLegislativos": [{"data": a, "descricao": b} for a, b in ditos]}]}), esperado)

        # 6. a validação
        g = {"pastas": [{"slug": p["slug"], "ric": d["ric"].get(p["slug"])} for p in pastas.lista], **d["resumo"]}
        das_pastas = {p["slug"]: {"ric": {"grupos": d["grupos"].get(p["slug"]) or []}, "agenda": d["agenda"][p["slug"]], "viagens": d["viagens"].get(p["slug"]) or {}, "ano_ag": max(d["resumo"]["agenda"])} for p in pastas.lista}

        def reprova():
            ruins = []
            _conferir_ministros(saida, g, das_pastas, lambda m: None, ruins.append, lambda m: None)
            return len(ruins)
        confere("validação: o que saiu das regras passa", reprova(), 0)
        for rotulo, arquivo, estraga in (
                ("e-mail no assunto", "agenda/2024.json", lambda x: x["linhas"][0].__setitem__(4, "Falar com fulana@exemplo.com.br")), ("CPF no motivo", "viagens/2026.json", lambda x: x["linhas"][0].__setitem__(5, "Viagem de ***.123.456-**")),
                ("reunião a menos na lista", "agenda/2023.json", lambda x: x["linhas"].pop()), ("pedido no prazo dado como vencido", "informacoes.json", lambda x: x["grupos"][-1]["q"][0].__setitem__(9, "vencido"))):
            certo = ler(arquivo)
            torto = json.loads(json.dumps(certo))
            estraga(torto)
            grava(os.path.join(saida, "governo"), os.path.dirname(arquivo), os.path.basename(arquivo), torto)
            confere(f"validação reprova: {rotulo}", reprova(), 1)
            grava(os.path.join(saida, "governo"), os.path.dirname(arquivo), os.path.basename(arquivo), certo)
        meses = {f"{a}-{m:02d}": {"ministros": 37, "com": 300} for a in range(2023, 2027) for m in range(1, 13) if (a, m) < (2026, 12)}
        ag = {"arquivos": meses, "ate": "2026-11", "compromissos": 15000, "avisos": []}
        vi = {"arquivos": {str(a): {"viagens": 1800} for a in range(2023, 2027)}, "ate": "2026-12-11", "arquivo_modificado_em": "2026-12-20T20:40:12-03:00", "viagens": 7200, "avisos": []}
        for rotulo, fonte, resumo, antes, esperado in (
                ("agenda em dia", "agendas", ag, ag, set()), ("agenda parada há quatro meses", "agendas", ag | {"ate": "2026-08"}, ag, {"aviso"}), ("agenda que perdeu metade das reuniões", "agendas", ag | {"compromissos": 7000}, ag, {"erro"}),
                ("agenda sem os anos anteriores", "agendas", ag | {"arquivos": {"2026-11": meses["2026-11"]}}, ag, {"erro"}), ("um mês com poucos ministros", "agendas", ag | {"arquivos": meses | {"2026-11": {"ministros": 3, "com": 2}}}, ag, {"aviso"}),
                ("viagens em dia", "viagens", vi, vi, set()), ("viagens sem arquivo novo há dois meses", "viagens", vi | {"arquivo_modificado_em": "2026-10-20T20:40:12-03:00"}, vi, {"aviso"}),
                ("viagens que encolheram", "viagens", vi | {"viagens": 2000}, vi, {"erro"})):
            confere(f"validação da fonte: {rotulo}", {n for n, _ in validar_fonte(fonte, os.path.join(base, fonte), resumo, antes, HOJE)} - {"ok"}, esperado)
        niveis = lambda nome, novo: _niveis(os.path.join(base, "camara"), nome, novo)
        confere("validação: requerimentos que não vieram, ou vieram pela metade, são aviso e não derrubam a Câmara", (niveis("falta.json", 400), niveis("informacoes_abertas.json", 150), niveis("informacoes_abertas.json", 390)), (["aviso"], ["aviso"], ["ok"]))

    # 7. o .zip da CGU, com poucos pedidos
    textos = {f"{m}.csv": f"mês {m}\n" + "\n".join(str((i + m) ** 3) for i in range(4000)) for m in range(1, 5)}
    confere("zip: o índice num pedido e cada arquivo em outro, com o texto certo", ler_zip(textos), (textos, 1, 5))
    confere("zip: o mesmo, com os arquivos longe do pedaço que veio com o índice", ler_zip(textos, 2000), (textos, 1, 5))
    lidos, do_indice, _ = ler_zip(textos, 100)
    confere("zip: índice maior do que o pedaço lido do fim vem do servidor, e nada se perde", (lidos == textos, do_indice > 1), (True, True))

    print(f"{feitos - len(erros)} de {feitos} regras certas")
    for e in erros:
        print("ERRO", e)
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(principal())
