"""Confere as regras de validação que separam caso real de falha da fonte (validacao/regras.py).

Uso: python testes/conferir_validacao.py
Sai com código 1 se alguma regra der nível diferente do esperado.

Casos tirados do que aconteceu em 18 e 19/12/2026:
- A sessão conjunta de 17/12/2026 deliberou dezenas de vetos e a lista caiu de 118 para 82. A queda só passa quando
  cada veto que saiu consta sem tramitação no processo do Senado; se algum ainda tramita (resposta cortada da fonte)
  ou não pôde ser conferido, a coleta reprova e vale o dado anterior.
- A Câmara registrou o PL 6463/2026 com a ementa em branco. Poucas proposições assim publicam com aviso; muitas
  (arquivo mal lido, coluna trocada) reprovam.
- Em 22/12/2026, a segunda coleta do dia leu só oito arquivos de notícias e reprovou à toa: o mínimo era o de um dia inteiro.
- Em 24/12/2026, o servidor do MDS estava fora do ar. A rotina rápida, que não lê o Bolsa Família, apagava a falha da manhã, e a
  página de saúde dizia que tudo estava atualizado. Vale a última leitura de cada fonte, e a rápida tenta de novo a que falhou.
- Em 24/12/2026, quatro propostas do Novo PAC estavam na fonte com zeros a mais (R$ 2,8 bilhões para 20 moradias em Bernardino de Campos).
  O valor que passa de dez vezes o das maiores do mesmo programa fica fora das somas; obra grande de verdade não pode sair.
- No mesmo dia, 91 prefeituras tinham no Tesouro algum ano com a receita muito fora da própria série (Varginha, R$ 12,6 bilhões em 2022).
  O ano sai do gráfico; cidade que enriqueceu ou empobreceu de verdade, com petróleo ou minério, não pode perder nenhum.
- Também em 24/12, com os 5.569 sites de prefeitura já vistos no prazo, a coleta não tinha nenhum para visitar, e a página de saúde
  dizia, desde as 10h05, que a fonte tinha falhado. Falha é ter site por ler e não ler nenhum.
- Ainda em 24/12, venceu o certificado de segurança do site dos diários municipais, e a falha dizia só "16 de 16 sem resposta". A fonte
  lida em muitos pedidos leva na mensagem o motivo mais comum, que é o que a página traduz.
"""
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import duckdb  # noqa: E402

from coleta.http import FalhaDeColeta, porque  # noqa: E402
from pipeline import SO_NA_COMPLETA, FONTES, fontes_da_vez, ultima_leitura  # noqa: E402
from recortes.perfil import Perfil  # noqa: E402
from tratamento.municipios import visao_novo_pac  # noqa: E402
from validacao.regras import SEM_EMENTA_MAXIMO, regra_materias, regra_queda_vetos, regra_sem_ementa, regra_sites  # noqa: E402


def saidos(total, sem_tramitacao, ainda=(), sem_resposta=()):
    return {"total": total, "sem_tramitacao": sem_tramitacao,
            "situacoes": {"VETO DELIBERADO PELO PLENÁRIO": sem_tramitacao - 1, "PREJUDICADA": 1} if sem_tramitacao else {},
            "ainda_tramitando": list(ainda), "sem_resposta": list(sem_resposta)}


ANTES = {"vetos": 118}
VETOS = [
    # (descrição, resumo novo, nível esperado)
    ("sem queda", {"vetos": 120}, "ok"),
    ("queda pequena (até 20%)", {"vetos": 100}, "ok"),
    ("sessão conjunta: os 36 que saíram estão sem tramitação", {"vetos": 82, "vetos_saidos": saidos(36, 36)}, "ok"),
    ("saíram 40 e entraram 4: todos os 40 sem tramitação", {"vetos": 82, "vetos_saidos": saidos(40, 40)}, "ok"),
    ("resposta cortada: 3 dos que saíram ainda tramitam", {"vetos": 82, "vetos_saidos": saidos(36, 33, ["VET 1/2026", "VET 2/2026", "VET 3/2026"])}, "erro"),
    ("serviço de processos não respondeu para 1", {"vetos": 82, "vetos_saidos": saidos(36, 35, sem_resposta=["VET 4/2026"])}, "erro"),
    ("lista vazia da fonte, nenhum confirmado", {"vetos": 0, "vetos_saidos": saidos(118, 0, ["VET 5/2026"])}, "erro"),
    ("sem a conferência (coletor antigo ou primeira coleta)", {"vetos": 82}, "erro"),
    ("conferência com menos saídos que a queda", {"vetos": 82, "vetos_saidos": saidos(30, 30)}, "erro"),
]

PL = ("PL", "6463", "2026", "2026-12-17T19:52:33")
EMENTA = [
    ("nenhuma sem ementa", [], "ok"),
    ("PL 6463/2026, apresentado em 17/12/2026 sem ementa", [PL], "aviso"),
    ("proposição sem data de apresentação", [("PL", "1", "2026", None)], "aviso"),
    (f"{SEM_EMENTA_MAXIMO} sem ementa (limite)", [PL] * SEM_EMENTA_MAXIMO, "aviso"),
    (f"{SEM_EMENTA_MAXIMO + 1} sem ementa", [PL] * (SEM_EMENTA_MAXIMO + 1), "erro"),
    ("coluna de ementa perdida (todas em branco)", [PL] * 27647, "erro"),
]


# (descrição, matérias em português, arquivos lidos, nível esperado). Os números são de coletas reais de 22/12/2026.
MATERIAS = [
    ("um dia e meio de lista", 19509, 374, "ok"),
    ("segunda coleta do mesmo dia, com oito arquivos", 503, 8, "ok"),
    ("coleta logo depois da outra, sem arquivo novo", 0, 0, "ok"),
    ("arquivos lidos e nenhuma matéria em português: o formato mudou", 0, 8, "erro"),
    ("um dia inteiro com poucas matérias", 600, 280, "erro"),
]

# (descrição, sites lidos, sites por ler, nível esperado)
SITES = [
    ("coleta comum, que deu conta da fila", 71, 0, "ok"),
    ("todos vistos dentro do prazo: nada a visitar", 0, 0, "ok"),
    ("fila de 300 sites e nenhum respondeu", 0, 300, "erro"),
]


def rodada(fim, **fontes):
    return {"inicio": fim, "fim": fim, "fontes": {f: {"ok": m is None, "mensagem": m} for f, m in fontes.items()}}


CAIU = "FalhaDeColeta: RemoteDisconnected"
DIA = [f for f in FONTES if f not in SO_NA_COMPLETA]
MANHA = rodada("06:40", camara=None, bolsa_familia=CAIU, cadsuas=None)
# (descrição, histórico, falha à vista do Bolsa Família, fontes que a rápida seguinte lê)
LEITURAS = [
    ("falhou de manhã", [MANHA], CAIU, DIA + ["bolsa_familia"]),
    ("falhou de manhã, e a rápida não a leu", [MANHA, rodada("13:20", camara=None)], CAIU, DIA + ["bolsa_familia"]),
    ("falhou de manhã, só recortes depois", [MANHA, rodada("14:00")], CAIU, DIA + ["bolsa_familia"]),
    ("falhou de manhã, e a rápida conseguiu ler", [MANHA, rodada("13:20", camara=None, bolsa_familia=None)], None, DIA),
    ("falhou ontem e passou hoje", [MANHA, rodada("06:41", camara=None, bolsa_familia=None, cadsuas=None)], None, DIA),
    ("primeira rotina, sem histórico", [], None, DIA),
]


# propostas comuns de cada programa (valor e quantas, como na fonte em 24/12/2026) e os casos que decidem a regra
PAC_COMUM = [("Moradias", 2.8e6, 3000), ("Moradias", 6.5e6, 920), ("Ambulâncias", 4.1e5, 460), ("Ambulâncias", 5.7e6, 18), ("Mobilidade", 1.3e8, 73)]
PAC = [
    ("R$ 2,8 bilhões para 20 moradias", "Moradias", 2.80014e9, True),
    ("R$ 130 milhões para 50 moradias", "Moradias", 1.3e8, True),
    ("100 moradias numa cidade maior", "Moradias", 1.95e7, False),
    ("ambulâncias para um estado inteiro", "Ambulâncias", 3e7, False),
    ("metrô, em programa com poucas propostas", "Mobilidade", 3.47e9, False),
]


# receita corrente declarada, em milhões de reais, de 2013 a 2025, e os anos que a ficha deixa de fora (fonte lida em 24/12/2026)
CRESCEU = [1.0, 1.1, 1.16, 1.31, 1.33, 1.44, 1.59, 1.72, 2.01, 2.48, 2.69, 3.1, 3.45]
CONTAS = [
    ("Varginha (MG), dois anos seguidos com dezenove vezes o valor", 141000, [260.6, 284.1, 323.7, 351.7, 390.2, 434.8, 530.2, 590.5, 664.3, 12614.8, 12523.9, None, 1228.0], [2022, 2023]),
    ("Charqueadas (RS), um ano com vinte vezes o valor", 35000, [89.8, 1832.3, 101.8, 109.8, 115.0, 118.4, 126.9, 131.2, 150.3, 180.8, 196.1, 220.4, 240.7], [2014]),
    ("Água Boa (MG), o último ano com o triplo", 12600, [21.3, 23.8, 24.9, 29.5, 28.4, 30.5, 34.8, 36.3, 44.8, 54.6, 56.2, 70.6, 229.3], [2025]),
    ("Ilhabela (SP), que enriqueceu com o petróleo", 37000, [167.6, 270.6, 429.0, 412.5, 617.1, 960.3, 960.1, 730.4, 780.3, 1202.5, 1021.2, 939.4, 875.3], []),
    ("Belo Vale (MG), com o minério", 8600, [29.6, 35.4, 37.0, 46.1, 44.8, 52.2, 72.8, 114.5, 205.2, 147.2, 173.8, 163.3, 141.6], []),
    ("São Francisco do Conde (BA), que perdeu receita", 39000, [455.8, 489.0, 535.1, 543.1, 557.6, 594.9, 590.1, 651.4, 865.7, 1006.6, 920.8, 629.4, 568.8], []),
]


VENCIDO = "URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: certificate has expired (_ssl.c:1011)>"
# (descrição, falhas dos pedidos de uma fonte, começo e fim do motivo que vai na mensagem)
MOTIVOS = [
    ("certificado vencido em todas", [FalhaDeColeta(f"https://www.diariomunicipal.com.br/{a}/: {VENCIDO}") for a in ("aam", "agm", "ama")], "https://www.diariomunicipal.com.br/aam/", VENCIDO),
    ("um pedido lento no meio de um servidor com defeito", ["https://a/1: TimeoutError: timed out", "https://a/2: HTTP 503", "https://a/3: HTTP 503"], "https://a/2", "HTTP 503"),
    ("erro do próprio coletor", [KeyError("dados"), KeyError("dados")], "KeyError", "'dados'"),
]


def anos_fora(pop, receitas):
    p, anos = Perfil.__new__(Perfil), range(2013, 2026)
    p.pop, p.a, p.cresceu = {"x": pop}, {"rec": list(anos)}, CRESCEU
    v = {a: r * 1e6 for a, r in zip(anos, receitas) if r}
    return p._receita("x", {"rec": v, "rec_imp": {a: r * .1 for a, r in v.items()}, "rec_transf": {a: r * .7 for a, r in v.items()}})[1]


def main():
    falhas = 0
    for desc, hist, esperada, lidas in LEITURAS:
        msg, vez = ultima_leitura(hist, "bolsa_familia").get("mensagem"), fontes_da_vez(FONTES, True, hist)
        certo = msg == esperada and vez == lidas and set(fontes_da_vez(FONTES, False, hist)) == set(FONTES)
        falhas += not certo
        print(f"{'ok ' if certo else 'ERRO'} saúde · {desc}: {'falha à vista' if msg else 'sem falha'}; a rápida lê {len(vez)} fontes" + (", com o Bolsa Família" if "bolsa_familia" in vez else ""))
    for desc, erros, comeco, fim in MOTIVOS:
        dito = porque(erros)
        certo = dito.startswith(comeco) and dito.endswith(fim)
        falhas += not certo
        print(f"{'ok ' if certo else 'ERRO'} motivo · {desc}: {dito[:120]}")
    for desc, novo, esperado in VETOS:
        nivel, msg = regra_queda_vetos(novo, ANTES)
        certo = nivel == esperado
        falhas += not certo
        print(f"{'ok ' if certo else 'ERRO'} vetos · {desc}: {nivel} — {msg}")
    for desc, linhas, esperado in EMENTA:
        nivel, msg = regra_sem_ementa(linhas)
        certo = nivel == esperado
        falhas += not certo
        print(f"{'ok ' if certo else 'ERRO'} ementa · {desc}: {nivel} — {msg[:160]}")
    for desc, materias, arquivos, esperado in MATERIAS:
        nivel, msg = regra_materias(materias, arquivos)
        certo = nivel == esperado
        falhas += not certo
        print(f"{'ok ' if certo else 'ERRO'} notícias · {desc}: {nivel} — {msg}")
    for desc, lidos, fila, esperado in SITES:
        nivel, msg = regra_sites(lidos, fila)
        certo = nivel == esperado
        falhas += not certo
        print(f"{'ok ' if certo else 'ERRO'} sites das prefeituras · {desc}: {nivel} — {msg}")
    con = duckdb.connect()
    con.execute("create table t(programa varchar, valor double)")
    con.executemany("insert into t select ?, ? from range(?)", PAC_COMUM + [(p, v, 1) for _, p, v, _ in PAC])
    visao_novo_pac(con, "t")
    for desc, prog, valor, duvida in PAC:
        marca, vale = con.execute("select a_conferir, vale from pac where programa = ? and valor = ?", [prog, valor]).fetchone()
        certo = marca == duvida and vale == (0 if duvida else valor)
        falhas += not certo
        print(f"{'ok ' if certo else 'ERRO'} Novo PAC · {desc}: {'a conferir, fora da soma' if marca else 'entra na soma'}")
    for desc, pop, receitas, esperado in CONTAS:
        fora = anos_fora(pop, receitas)
        certo = fora == esperado
        falhas += not certo
        print(f"{'ok ' if certo else 'ERRO'} contas da prefeitura · {desc}: {'fora ' + ', '.join(map(str, fora)) if fora else 'nenhum ano fora'}")
    total = len(LEITURAS) + len(MOTIVOS) + len(VETOS) + len(EMENTA) + len(MATERIAS) + len(SITES) + len(PAC) + len(CONTAS)
    print(f"{total - falhas} de {total} casos conferidos")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
