"""Edição mensal da base de prefeitos em exercício (docs/12_PROTOCOLO_PREFEITOS.md, seção 9).

Uso, a partir da raiz do repositório:
  python3 ferramentas/prefeitos/edicao.py --saida PASTA [--anterior PASTA_DA_EDICAO_ANTERIOR] [--de RECORTES] [--mes AAAA-MM] [--revisao N] [--dia]

  --de         pasta ou endereço dos recortes do painel (padrão: o site publicado)
  --anterior   pasta da edição anterior, para a lista do que mudou
  --dia        retrato entre duas edições: a pasta leva a data do retrato no nome

Grava em PASTA/AAAA-MM (ou AAAA-MM-rN, quando corrige uma edição já entregue):
  prefeitos-em-exercicio-AAAA-MM.csv    uma linha por município
  mudancas-AAAA-MM.csv                  o que mudou desde a edição anterior
  saidas-AAAA-MM.csv                    quando e por que saiu quem venceu em 2024, nas cidades em que governa outra pessoa
  edicao.json                           data, contagens, acerto medido e o resumo SHA-256 de cada arquivo
  LEIA-ME.md                            como ler, dicionário das colunas, fontes e créditos

Antes de gravar, confere a base. Se uma conferência falha, nada é gravado e o programa termina com erro.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RAIZ)

from tratamento.nomes import mesma_pessoa, simples  # noqa: E402

with open(os.path.join(RAIZ, "config", "site.json"), encoding="utf-8") as f:
    CFG = json.load(f)
SITE = CFG["endereco"] + "/recortes"
AVISO = "Edição conferida, ainda sem divulgação. Leia o grau de prova e a data de cada linha antes de usar."
MUNICIPIOS = 5569            # todos menos Brasília e Fernando de Noronha, que não elegem prefeito
ACERTO_MINIMO = 0.98         # contra quem assinou no diário oficial, por grau de prova
ERROS_NA_AMOSTRA = 1         # erros aceitos nos 40 da amostra do mês; com dois ou mais, a edição espera a causa ser corrigida
COMPARACOES_MINIMAS = 50     # com menos que isso, a porcentagem não diz nada
MUDANCAS_MAXIMAS = 0.03      # troca de prefeito em mais de 3% das cidades num mês é fonte com defeito, e não notícia
PESSOAL = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}|[\w.+-]+@[\w-]+\.[\w.]+|\(\d{2}\)\s?9?\d{4}-?\d{4}")

COLUNAS = [
    ("ibge", "Código do município no IBGE, com sete dígitos."),
    ("municipio", "Nome do município, segundo o IBGE."),
    ("uf", "Sigla do estado."),
    ("populacao", "População estimada pelo IBGE."),
    ("prefeito", "Quem está no cargo. Vazio quando `situacao` é \"a confirmar\"."),
    ("nome_de_urna", "Nome usado na urna, quando a pessoa concorreu em 2024."),
    ("situacao", "Como chegou ao cargo: eleito em 2024, eleito em eleição suplementar, vice que assumiu, vice em exercício, interino, assumiu o cargo ou a confirmar."),
    ("desde", "Data ou mês da posse, quando a fonte informa. Vazio para quem está no cargo desde 01/01/2025 e quando nenhuma fonte diz."),
    ("grau_de_prova", "A: ato assinado no diário oficial, ou notícia ou ato lido, com data. B: dois cadastros públicos ou mais com o mesmo nome. C: um cadastro só. Vazio: a confirmar."),
    ("conferido_em", "Data da prova mais nova."),
    ("fontes", "O que confirma o nome, com a data de cada fonte, separados por \" | \"."),
    ("enderecos", "Endereço de cada fonte, na mesma ordem."),
    ("motivo_da_duvida", "Por que o nome está a confirmar."),
    ("partido", "Sigla mais recente encontrada para quem está no cargo. Leia sempre com a coluna seguinte."),
    ("partido_prova", "De onde vem a sigla. \"notícia ou ato\": filiação publicada, com endereço. \"registro do TSE\": a pessoa está na lista de filiados do TSE ou, depois da eleição, assumiu posto de direção no partido, contribuiu como filiada (contas do partido) ou concorreu em 2026; `partido_fonte` diz qual e `partido_data`, de quando é a prova. \"eleição\": sigla em que concorreu, que pode ter mudado."),
    ("partido_fonte", "Quem informou a sigla."),
    ("partido_data", "Data da fonte da sigla: publicação da notícia, cópia da lista de filiados, posse no posto, última contribuição ou eleição."),
    ("partido_endereco", "Endereço da notícia ou do ato de filiação."),
    ("eleito", "Quem venceu a última eleição para prefeito, segundo o TSE."),
    ("partido_do_eleito", "Partido do eleito na data da eleição."),
    ("eleito_em", "Data da eleição."),
    ("vice_da_chapa", "Vice eleito na mesma chapa."),
    ("partido_do_vice", "Partido do vice na data da eleição."),
    ("sq_candidato", "Número (SQ_CANDIDATO) da última candidatura de quem está no cargo, no registro do TSE, a qualquer cargo e com qualquer resultado. É a chave dos arquivos do TSE (votos, bens, foto). Leia como texto. Vazio quando a pessoa não concorreu ou o nome está a confirmar."),
    ("candidatura_ano", "Ano do arquivo de candidatos do TSE em que o número está; o número só é único junto com o ano. Eleição suplementar feita depois de 2024 fica no arquivo de 2024."),
    ("candidatura_cargo", "Cargo que a pessoa disputou nessa candidatura."),
    ("candidatura_data", "Data dessa eleição."),
    ("partido_duvida", "Aviso de que a sigla pode ser outra: duas fontes discordam, ou a imprensa contou uma mudança em grupo no estado sem dizer os nomes. Traz a fonte e a data. Vazia nos demais casos."),
]
COLUNAS_SAIDA = [
    ("ibge", "Código do município no IBGE."),
    ("municipio", "Nome do município."),
    ("uf", "Sigla do estado."),
    ("saiu", "Quem deixou o cargo. A primeira linha de cada cidade é a de quem venceu a eleição de 2024; se quem entrou no lugar também saiu, há outra linha."),
    ("partido", "Partido na eleição em que a pessoa venceu, segundo o TSE."),
    ("motivo", "Por que saiu."),
    ("pode_voltar", "\"sim\" para licença e afastamento pela Justiça, que podem acabar."),
    ("saiu_em", "Dia ou mês da saída, segundo a fonte."),
    ("saiu_ate", "Último dia possível da saída, quando não há data publicada: o prazo da renúncia de quem concorreu em 2026 (04/04/2026) ou a posse de quem assumiu, se veio antes."),
    ("tomou_posse", "\"não\" para quem venceu e não chegou a assumir."),
    ("detalhe", "O que mais a fonte diz: a decisão, o cargo que disputou, a volta desfeita."),
    ("fonte", "Quem publicou."),
    ("endereco", "Endereço da matéria, do ato ou do arquivo do TSE."),
    ("fonte_data", "Data da publicação. Vazia quando a prova é o registro de candidatura no TSE."),
]
SEM_CANDIDATURA = 0.01       # confirmados sem candidatura achada: hoje são raros; mais que isso é nome mal ligado ao TSE, e não prefeito que nunca concorreu
SEM_MOTIVO = 0.1             # troca nova entra na base antes de alguém ler o motivo; mais que isso é leitura atrasada
CREDITOS = [
    ("Tribunal Superior Eleitoral, dados abertos", "eleitos, suplementares, candidatos, número da candidatura, dirigentes de partido e contribuições de filiados", "Livre com crédito (Creative Commons Atribuição; Portaria TSE 93/2021)"),
    ("Base dos Dados (https://basedosdados.org/)", "cópia da lista de filiados do TSE: partido e data de filiação de quem está no cargo", "Livre com crédito; os dados são do TSE"),
    ("CadSUAS, Ministério do Desenvolvimento e Assistência Social", "prefeito informado pela prefeitura", "Livre (Decreto 8.777/2016)"),
    ("DigiSUS Gestor, Ministério da Saúde", "prefeito nos relatórios de gestão da saúde", "Livre (Decreto 8.777/2016)"),
    ("Diários oficiais dos municípios (associações estaduais e DOM/SC)", "quem assina os atos", "Ato oficial não tem direito autoral (Lei 9.610/1998, art. 8º, IV)"),
    ("Sites das prefeituras", "nome do prefeito na página oficial", "Só o nome, com o endereço da página"),
    ("The GDELT Project (https://www.gdeltproject.org/)", "lista das notícias", "Livre com crédito e link"),
    ("Imprensa, tribunais e partidos", "notícia ou ato que confirma a troca", "Só o fato, com o endereço da matéria"),
    ("IBGE", "código, nome e população", "Livre com crédito"),
]


def ler(de, nome):
    if de.startswith("https://"):
        from coleta.http import baixar
        return json.loads(baixar(f"{de.rstrip('/')}/{nome}"))
    with open(os.path.join(de, nome), encoding="utf-8") as f:
        return json.load(f)


def montar(base):
    """Linhas da planilha, na ordem de COLUNAS."""
    saida = []
    for l in base["linhas"]:
        x = dict(zip(base["campos"], l))
        x["enderecos"] = " | ".join(f[2] for f in x["fontes"])
        x["fontes"] = " | ".join(f"{f[0]} ({f[1]})" if f[1] else f[0] for f in x["fontes"])
        saida.append({c: "" if x[c] is None else str(x[c]) for c, _ in COLUNAS})
    return saida


def montar_saidas(d):
    """Linhas de saidas.csv, na ordem de COLUNAS_SAIDA; None no recorte de antes de 26/12/2026, que não as trazia."""
    if not d:
        return None
    texto = lambda v: "" if v is None else {True: "sim", False: "não"}[v] if isinstance(v, bool) else str(v)
    return [{c: texto(x[c]) for c, _ in COLUNAS_SAIDA} for x in (dict(zip(d["campos"], l)) for l in d["linhas"])]


def conferir_saidas(linhas, saidas, motivos):
    """Cada cidade fora do eleito tem de dizer por que mudou, e nenhuma outra pode aparecer na lista."""
    trocou = {x["ibge"] for x in linhas if x["situacao"] not in ("a confirmar", "eleito em 2024")}
    dita = {x["ibge"] for x in saidas}
    ruins = [x["ibge"] for x in saidas if not (x["saiu"] and x["partido"] and x["motivo"] in motivos and x["fonte"] and x["endereco"].startswith("https://")) or x["saiu_em"] and x["saiu_ate"]
             or any(x[c] and not re.fullmatch(r"\d{4}-\d\d(-\d\d)?", x[c]) for c in ("saiu_em", "saiu_ate", "fonte_data")) or any(PESSOAL.search(v) for v in x.values())]
    falta = len(trocou - dita)
    return [(not dita - trocou and not ruins, f"{len(dita)} cidades com o motivo da saída do eleito, todas com fonte e endereço; fora disso: {len(dita - trocou) + len(ruins)} {(sorted(dita - trocou) + ruins)[:5] or ''}".strip()),
            (falta <= SEM_MOTIVO * max(len(trocou), 1), f"trocas ainda sem registro de motivo: {falta} de {len(trocou)}")]


def conferir(linhas, cobertura, mudancas, tem_anterior):
    """Lista de (passou, texto). Tudo tem de passar para a edição sair."""
    certos = [x for x in linhas if x["situacao"] != "a confirmar"]
    r = [(len(linhas) == MUNICIPIOS and len({x["ibge"] for x in linhas}) == MUNICIPIOS, f"{len(linhas)} municípios, sem repetição (esperado: {MUNICIPIOS})")]
    falta = [x["ibge"] for x in certos if not (x["prefeito"] and x["grau_de_prova"] in ("A", "B", "C") and x["conferido_em"] and x["fontes"] and x["enderecos"].startswith("http"))]
    r.append((not falta, f"todo nome tem grau de prova, fonte, data e endereço; sem isso: {len(falta)} {falta[:5] or ''}".strip()))
    soltos = [x["ibge"] for x in linhas if x["situacao"] == "a confirmar" and (x["prefeito"] or x["grau_de_prova"] or not x["motivo_da_duvida"])]
    r.append((not soltos, f"dúvida sai sem nome e com motivo; fora disso: {len(soltos)} {soltos[:5] or ''}".strip()))
    sigla = [x["ibge"] for x in certos if bool(x["partido"]) != bool(x["partido_prova"]) or x["partido_prova"] == "notícia ou ato" and not x["partido_endereco"].startswith("http")]
    r.append((not sigla, f"toda sigla diz de onde veio; sem isso: {len(sigla)} {sigla[:5] or ''}".strip()))
    partidos = [x["ibge"] for x in linhas if x["partido_prova"] and not re.fullmatch(r"\d{4}-\d\d-\d\d", x["partido_data"]) or x["partido_duvida"] and not x["prefeito"]]
    r.append((not partidos, f"toda sigla tem a data da fonte; sem isso: {len(partidos)} {partidos[:5] or ''}".strip()))
    sem = [x["ibge"] for x in certos if not x["sq_candidato"]]
    r.append((len(sem) <= SEM_CANDIDATURA * len(certos), f"{len(certos) - len(sem)} de {len(certos)} nomes com o número da última candidatura; sem ele: {len(sem)} {sem[:5] or ''}".strip()))
    torto = [x["ibge"] for x in linhas if len({bool(x[c]) for c in ("sq_candidato", "candidatura_ano", "candidatura_cargo", "candidatura_data")}) > 1 or x["sq_candidato"] and not x["prefeito"]]
    pares = [(x["candidatura_ano"], x["sq_candidato"]) for x in certos if x["sq_candidato"]]
    r.append((not torto and len(set(pares)) == len(pares), f"número da candidatura sempre com ano, cargo e data, e nunca em duas cidades; fora disso: {len(torto) + len(pares) - len(set(pares))}"))
    pessoal = [x["ibge"] for x in linhas if any(PESSOAL.search(v) for v in x.values())]
    r.append((not pessoal, f"sem CPF, telefone ou e-mail; achados: {len(pessoal)} {pessoal[:5] or ''}".strip()))
    contagem = {g: sum(x["grau_de_prova"] == g for x in linhas) for g in "ABC"}
    r.append((contagem == cobertura["graus"], f"graus iguais aos do painel: {contagem}"))
    for g, (iguais, total) in cobertura["diarios_graus"].items():
        if total >= COMPARACOES_MINIMAS:
            r.append((iguais >= ACERTO_MINIMO * total, f"grau {g}: {iguais} de {total} nomes iguais aos de quem assinou no diário oficial (mínimo: {ACERTO_MINIMO:.0%})"))
    certas, lidas = cobertura["auditoria_ultima"]
    r.append((lidas - certas <= ERROS_NA_AMOSTRA, f"amostra lida à mão: {certas} de {lidas} nomes certos (até {ERROS_NA_AMOSTRA} erro)" if lidas else "amostra lida à mão: ainda não houve (começa na primeira rodada mensal)"))
    if tem_anterior:
        trocas = sum(m["o_que_mudou"] == "prefeito" for m in mudancas)
        r.append((trocas <= MUDANCAS_MAXIMAS * MUNICIPIOS, f"{trocas} trocas de prefeito desde a edição anterior (acima de {MUDANCAS_MAXIMAS:.0%} das cidades, a edição para e o caso é visto à mão)"))
    return r


def comparar(antes, agora):
    """O que mudou de uma edição para a outra."""
    velho, saida = {x["ibge"]: x for x in antes}, []
    for x in agora:
        v = velho.get(x["ibge"])
        if not v:
            continue
        prova = {c: x[c] for c in ("desde", "grau_de_prova", "fontes", "enderecos")}
        anota = lambda o_que, a, b: saida.append({"ibge": x["ibge"], "municipio": x["municipio"], "uf": x["uf"], "o_que_mudou": o_que, "antes": a, "depois": b, **prova})
        if v["prefeito"] and x["prefeito"] and not mesma_pessoa(v["prefeito"], x["prefeito"]):
            anota("prefeito", v["prefeito"], x["prefeito"])
        elif bool(v["prefeito"]) != bool(x["prefeito"]):
            anota("passou a confirmado" if x["prefeito"] else "passou a dúvida", v["prefeito"], x["prefeito"])
        elif v["partido"] and x["partido"] and simples(v["partido"]) != simples(x["partido"]):
            # Quem prova o nome não prova a sigla: na mudança de partido entram a fonte e o endereço do partido.
            prova = {"desde": "", "grau_de_prova": "", "fontes": f"{x['partido_prova']}: {x['partido_fonte']} ({x['partido_data']})", "enderecos": x["partido_endereco"]}
            anota("partido", v["partido"], x["partido"])
        elif v["situacao"] != x["situacao"]:
            anota("situação", v["situacao"], x["situacao"])
    return saida


def em_csv(linhas, colunas):
    f = io.StringIO()
    w = csv.DictWriter(f, colunas, delimiter=";", lineterminator="\r\n")
    w.writeheader()
    w.writerows(linhas)
    return ("\ufeff" + f.getvalue()).encode("utf-8")


def br(d):
    return f"{d[8:10]}/{d[5:7]}/{d[:4]}"


def mil(n):
    return f"{n:,}".replace(",", ".")


def leia_me(nome, data, c, conferencias, mudancas, anterior, saidas=None):
    parte = lambda x: f"{mil(x[0])} de {mil(x[1])}" if x and x[1] else "sem comparação"
    prova = {"A": "Ato assinado no diário oficial, ou notícia ou ato lido, com data", "B": "Dois cadastros públicos ou mais com o mesmo nome", "C": "Um cadastro público só"}
    t = [f"# Prefeitos em exercício: edição {nome}", "", f"**{AVISO}**", "",
         f"Retrato de {br(data)}. Traz quem está no cargo de prefeito em cada um dos {mil(c['municipios'])} municípios que elegem prefeito, com a prova de cada nome. "
         f"São {mil(c['confirmados'])} confirmados e {mil(c['a_confirmar'])} a confirmar. O método está em `docs/12_PROTOCOLO_PREFEITOS.md`, no repositório do {CFG['nome']}.", "",
         "## Quanto dá para confiar", "", "| Grau | Prova | Municípios | Acerto contra o diário oficial | Acerto na amostra lida à mão |", "|---|---|---|---|---|"]
    for g in "ABC":
        t.append(f"| {g} | {prova[g]} | {mil(c['graus'][g])} | {parte(c['diarios_graus'].get(g)) if g != 'A' else 'é a própria prova'} | {parte(c['auditoria_graus'].get(g))} |")
    p = c["partidos_por"]
    siglas = c.get("auditoria_partido") or [0, 0]
    t += ["", f"Partido: {mil(p.get('lido', 0))} por notícia ou ato, {mil(p.get('tse', 0))} por registro do TSE, {mil(p.get('eleicao', 0))} só com a sigla da eleição e {mil(p.get('nenhum', 0))} sem sigla encontrada. "
          f"Em {mil(c.get('partido_em_duvida', 0))} cidades há aviso de que a sigla pode ser outra: duas fontes discordam, ou a imprensa contou uma mudança em grupo no estado sem dizer os nomes. A coluna `partido_duvida` diz qual é o caso. "
          f"A lista de filiados do TSE usada é a de {br(c['lista_filiados'])}: troca feita depois dela só aparece por notícia ou por outro registro. A sigla da eleição pode ter mudado."
          + (f" Na amostra lida à mão, {siglas[0]} de {sum(siglas)} siglas conferidas com matéria publicada depois da eleição estavam certas." if sum(siglas) else ""), "",
          "## Cuidados", "", "- É um retrato do dia. Cassação e afastamento se revertem com frequência, e uma troca das últimas semanas pode não aparecer, sobretudo no grau C.",
          "- Férias, viagem e licença curta não mudam o nome.", "- Linha \"a confirmar\" não traz nome. Não a complete com o eleito.", "- Datas no formato AAAA-MM-DD. Separador: ponto e vírgula. Texto em UTF-8.", "",
          "## Colunas", ""] + [f"- `{a}`: {b}" for a, b in COLUNAS]
    if saidas:
        t += ["", f"## Quem saiu, em `saidas-{nome}.csv`", "", "Só as cidades em que quem venceu em 2024 não está no cargo hoje. Afastamento já desfeito não entra.", ""] + [f"- `{a}`: {b}" for a, b in COLUNAS_SAIDA]
    t += ["", "## O que mudou", "", f"{mil(len(mudancas))} mudanças desde a edição {anterior}, em `mudancas-{nome}.csv`." if anterior else "Primeira edição: não há anterior para comparar.", "",
          "## Conferências antes de sair", ""] + [f"- {x}" for _, x in conferencias]
    t += ["", "## Fontes e créditos", "", "| Fonte | O que dá | Uso permitido |", "|---|---|---|"] + [f"| {a} | {b} | {d} |" for a, b, d in CREDITOS] + [""]
    return "\n".join(t)


def main():
    a = argparse.ArgumentParser(description="Edição mensal da base de prefeitos em exercício")
    a.add_argument("--de", default=SITE)
    a.add_argument("--saida", required=True)
    a.add_argument("--anterior")
    a.add_argument("--mes")
    a.add_argument("--revisao", type=int, default=0)
    a.add_argument("--dia", action="store_true", help="retrato entre duas edições, com a data no nome")
    a = a.parse_args()
    base, cobertura = ler(a.de, "prefeitos_base.json"), ler(a.de, "prefeitos_cobertura.json")
    nome = base["calculado_em"][:10] if a.dia else (a.mes or base["calculado_em"][:7]) + (f"-r{a.revisao}" if a.revisao else "")
    linhas, antes, anterior = montar(base), [], None
    try:
        brutas = ler(a.de, "prefeitos_saidas.json")
    except Exception as e:
        if not isinstance(e, FileNotFoundError) and "HTTP 404" not in str(e):
            raise                           # rede fora do ar não pode virar edição sem as saídas
        brutas = None                       # recorte de antes de 26/12/2026: a edição sai sem o arquivo
        print("aviso: o recorte ainda não traz as saídas")
    saidas = montar_saidas(brutas)
    if a.anterior:
        with open(os.path.join(a.anterior, "edicao.json"), encoding="utf-8") as f:
            anterior = json.load(f)["edicao"]
        interna = os.path.join(a.anterior, f"prefeitos-em-exercicio-{anterior}.csv")
        publica = os.path.join(a.anterior, f"prefeitos-{anterior}.csv")        # como está no repositório da base, com vírgula
        with open(interna if os.path.exists(interna) else publica, encoding="utf-8-sig", newline="") as f:
            antes = list(csv.DictReader(f, delimiter=";" if os.path.exists(interna) else ","))
    mudancas = comparar(antes, linhas)
    conferencias = conferir(linhas, cobertura, mudancas, bool(antes)) + (conferir_saidas(linhas, saidas, brutas["motivos"].values()) if saidas is not None else [])
    for ok, texto in conferencias:
        print("ok   " if ok else "FALHA", texto)
    if not all(ok for ok, _ in conferencias):
        sys.exit("A edição não saiu: corrija o que falhou.")
    pasta = os.path.join(a.saida, nome)
    if os.path.exists(os.path.join(pasta, "edicao.json")):
        sys.exit(f"A edição {nome} já existe. Edição entregue não se altera: use --revisao.")
    os.makedirs(pasta, exist_ok=True)
    colunas_m = ["ibge", "municipio", "uf", "o_que_mudou", "antes", "depois", "desde", "grau_de_prova", "fontes", "enderecos"]
    arquivos = {f"prefeitos-em-exercicio-{nome}.csv": em_csv(linhas, [c for c, _ in COLUNAS]), f"mudancas-{nome}.csv": em_csv(mudancas, colunas_m),
                "LEIA-ME.md": leia_me(nome, base["calculado_em"], cobertura, conferencias, mudancas, anterior, saidas).encode("utf-8")}
    if saidas is not None:
        arquivos[f"saidas-{nome}.csv"] = em_csv(saidas, [c for c, _ in COLUNAS_SAIDA])
    for arquivo, conteudo in arquivos.items():
        with open(os.path.join(pasta, arquivo), "wb") as f:
            f.write(conteudo)
    with open(os.path.join(pasta, "edicao.json"), "w", encoding="utf-8") as f:
        json.dump({"edicao": nome, "retrato_de": base["calculado_em"], "anterior": anterior, "situacao": AVISO, "cobertura": cobertura, "mudancas": len(mudancas),
                   "conferencias": [t for _, t in conferencias], "sha256": {k: hashlib.sha256(v).hexdigest() for k, v in arquivos.items()}}, f, ensure_ascii=False, indent=1)
    print(f"Edição {nome} em {pasta}: {len(linhas)} municípios, {len(mudancas)} mudanças")


if __name__ == "__main__":
    main()
