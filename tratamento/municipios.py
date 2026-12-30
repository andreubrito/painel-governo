"""Municípios: reúne os códigos de cada fonte no código do IBGE e classifica as transferências.

Cada fonte tem um código próprio para o mesmo município:
  IBGE     7 dígitos (6 no Ministério da Saúde, no das Cidades e no do Desenvolvimento Social, sem o dígito verificador)
  TSE      5 dígitos, com a tabela oficial do próprio TSE (coleta/municipios.py)
  Siafi    4 posições, no Portal da Transparência. Não há tabela oficial aberta ligando Siafi e IBGE, então a ligação é pelo
           estado e pelo nome; os 32 nomes que diferem estão em SIAFI_IBGE, conferidos um a um em 22/12/2026.
"""
import csv
import json
import os

import duckdb

from tratamento.emendas import norm
from tratamento.modelo import partido, sem_acento

# Grafia diferente entre o Portal da Transparência e o IBGE, ou município que mudou de nome
SIAFI_IBGE = {
    "0162": "2104552", "0315": "1400605", "0345": "1708254", "0377": "1502954", "0522": "2513968", "0529": "1506500", "1427": "2306306",
    "1603": "2400208", "1623": "2401206", "1625": "2401305", "1805": "2410306", "2209": "2515401", "2331": "2601607", "2437": "2606903",
    "2469": "2608503", "3005": "2922250", "3101": "2800100", "3151": "2802601", "3869": "2928505", "4109": "3105509", "4177": "3108909",
    "4196": "3102704", "4457": "3122900", "5303": "3165206", "5875": "3303807", "5917": "3305901", "6423": "3516101", "7101": "3550001",
    "9139": "5107008", "9155": "5107800", "9321": "1706001", "9691": "1720499",
}
CAPITAIS = {"1100205", "1200401", "1302603", "1400100", "1501402", "1600303", "1721000", "2111300", "2211001", "2304400", "2408102", "2507507",
            "2611606", "2704302", "2800308", "2927408", "3106200", "3205309", "3304557", "3550308", "4106902", "4205407", "4314902", "5002704",
            "5103403", "5208707", "5300108"}

# Blocos em que as transferências aparecem na ficha, na ordem da tela. As ações são as do orçamento.
BLOCOS = [
    ("fpm", "Fundo de Participação dos Municípios (FPM)"),
    ("fpe", "Fundo de Participação dos Estados (FPE)"),
    ("fundeb", "Fundeb"),
    ("royalties", "Royalties e compensações"),
    ("partilhas", "Outras partilhas de impostos"),
    ("saude", "Saúde"),
    ("educacao", "Educação"),
    ("assistencia", "Assistência social"),
    ("especiais", "Transferências especiais"),
    ("cidades", "Cidades: habitação, saneamento e vias"),
    ("outras", "Outras transferências"),
]
ACAO_BLOCO = {"0045": "fpm", "0044": "fpe", "0C33": "fundeb", "00SB": "fundeb", "0A53": "royalties", "0547": "royalties", "0546": "royalties",
              "0223": "royalties", "0369": "educacao", "0EC2": "especiais", "00SE": "partilhas", "00PX": "partilhas", "00VP": "partilhas"}
FUNCAO_BLOCO = {"Saúde": "saude", "Educação": "educacao", "Assistência social": "assistencia", "Urbanismo": "cidades", "Habitação": "cidades",
                "Saneamento": "cidades"}
# Nome de leitura das ações que mais aparecem; as outras saem com o nome do orçamento
ACAO_NOME = {
    "0045": "Fundo de Participação dos Municípios (FPM)", "0044": "Fundo de Participação dos Estados (FPE)", "0C33": "Fundeb: cotas da União",
    "00SB": "Fundeb: complementação da União", "0A53": "Royalties do petróleo e do gás", "0547": "Compensação pela mineração (CFEM)",
    "0546": "Compensação pela energia hidrelétrica", "0223": "Compensação de Itaipu", "006M": "Imposto Territorial Rural (ITR)",
    "0999": "Cide sobre combustíveis", "00H6": "IOF sobre o ouro", "0046": "IPI sobre exportações",
    "8585": "Média e alta complexidade (teto MAC)", "219A": "Piso da atenção primária à saúde", "00UC": "Agentes comunitários de saúde",
    "00UB": "Agentes de combate às endemias", "00UW": "Piso da enfermagem", "2E89": "Reforço ao custeio da atenção primária (emendas)",
    "2E90": "Reforço ao custeio de hospitais e ambulatórios (emendas)", "8581": "Estrutura da atenção primária", "8535": "Estrutura da atenção especializada",
    "20AE": "Farmácia básica", "20AL": "Vigilância em saúde", "20AB": "Vigilância sanitária", "20AH": "Organização da assistência farmacêutica",
    "20QH": "Alimentação e nutrição na saúde", "21CE": "Políticas de atenção primária", "4705": "Medicamentos do componente especializado",
    "0369": "Salário-educação", "00PI": "Merenda escolar (PNAE)", "0515": "Dinheiro Direto na Escola (PDDE)", "0969": "Transporte escolar (PNATE)",
    "0E53": "Ônibus escolar (Caminho da Escola)", "20RP": "Infraestrutura da educação básica", "00SU": "Construção de creches e pré-escolas",
    "00OW": "Manutenção da educação infantil", "0509": "Desenvolvimento da educação básica",
    "219E": "Proteção social básica (Suas)", "219F": "Proteção social especial (Suas)", "219G": "Estrutura da rede do Suas", "217M": "Criança Feliz",
    "00US": "Gestão do Bolsa Família e do Cadastro Único (IGD)", "6414": "Cadastro Único",
    "0EC2": "Transferências especiais (emendas individuais)", "00SE": "Compensação da Lei Kandir (LC 176/2020)",
    "00PX": "Parcela de foro, laudêmio e venda de imóveis da União", "00VP": "Compensação do ICMS dos combustíveis (LC 194/2022)",
    "00UV": "Política Nacional Aldir Blanc", "00T1": "Pavimentação e vias urbanas", "1D73": "Pavimentação e vias urbanas (ação anterior)",
    "00SX": "Projetos de desenvolvimento local", "7K66": "Projetos de desenvolvimento local (ação anterior)", "00TI": "Moradia de interesse social",
    "00T2": "Urbanização de favelas", "00TK": "Drenagem urbana", "00TO": "Esgotamento sanitário", "00T3": "Transporte público urbano",
    "22BO": "Defesa civil", "20ZV": "Fomento à agropecuária", "1211": "Infraestrutura no Calha Norte", "00SL": "Infraestrutura para o esporte",
    "10V0": "Infraestrutura turística", "5538": "Patrimônio cultural em cidades tombadas", "00R2": "Segurança pública",
    "00R3": "Sistema penitenciário", "21BM": "Prevenção e enfrentamento à criminalidade", "214J": "Metrologia e qualidade",
}
# A fonte manda o nome das ações em maiúsculas e sem acento
_ACENTOS = {w: a for w, a in (x.split(":") for x in """
acao:ação acoes:ações saude:saúde educacao:educação atencao:atenção basica:básica basico:básico implementacao:implementação implantacao:implantação
manutencao:manutenção construcao:construção estruturacao:estruturação modernizacao:modernização ampliacao:ampliação adequacao:adequação aquisicao:aquisição
servicos:serviços servico:serviço publica:pública publicas:públicas publico:público publicos:públicos politica:política politicas:políticas municipio:município
municipios:municípios regiao:região regioes:regiões transferencia:transferência transferencias:transferências assistencia:assistência familia:família
infancia:infância crianca:criança criancas:crianças juridica:jurídica tecnica:técnica tecnico:técnico tecnologica:tecnológica tecnologico:tecnológico
habitacao:habitação urbanizacao:urbanização qualificacao:qualificação viaria:viária sanitario:sanitário sanitaria:sanitária agua:água aguas:águas
esgotamento:esgotamento residuos:resíduos solidos:sólidos recuperacao:recuperação prevencao:prevenção protecao:proteção promocao:promoção
gestao:gestão uniao:união producao:produção agropecuaria:agropecuária agropecuario:agropecuário turistica:turística turistico:turístico
seguranca:segurança cultura:cultura patrimonio:patrimônio alimentacao:alimentação nutricao:nutrição alimentos:alimentos comunitaria:comunitária
comunitario:comunitário economica:econômica economico:econômico nao:não financeira:financeira compensacao:compensação participacao:participação
area:área areas:áreas emergencia:emergência calamidade:calamidade situacoes:situações situacao:situação pratica:prática formacao:formação
capacitacao:capacitação inclusao:inclusão mobilizacao:mobilização avaliacao:avaliação integracao:integração projetos:projetos obras:obras
ambito:âmbito sustentavel:sustentável rede:rede unico:único sistema:sistema populacao:população populacoes:populações
violencia:violência deficiencia:deficiência indigena:indígena indigenas:indígenas ferias:férias hidrica:hídrica hidricos:hídricos hidrico:hídrico
energia:energia eletrica:elétrica ciencia:ciência inovacao:inovação comercio:comércio aeroportuaria:aeroportuária rodoviaria:rodoviária
domiciliar:domiciliar medica:médica medico:médico medicos:médicos hospitalar:hospitalar especifica:específica especificas:específicas
execucao:execução operacao:operação operacionalizacao:operacionalização fiscalizacao:fiscalização universalizacao:universalização revitalizacao:revitalização
conservacao:conservação preservacao:preservação restauracao:restauração instalacao:instalação elaboracao:elaboração realizacao:realização
organizacao:organização contribuicao:contribuição contribuicoes:contribuições subvencao:subvenção condicoes:condições vigilancia:vigilância
farmaceutica:farmacêutica farmaceuticos:farmacêuticos epidemias:epidemias endemias:endemias primaria:primária estrategico:estratégico estrategicos:estratégicos
""".split())}
_SIGLAS = {"SUS", "SUAS", "FUNDEB", "FPM", "FPE", "IPI", "CIDE", "PAC", "PNAE", "PDDE", "IGD", "UBS", "SAMU", "EJA", "CF", "CRAS", "CREAS", "FNDE", "FUNASA"}


def nome_acao(codigo, nome):
    """Nome de leitura da ação do orçamento."""
    if codigo in ACAO_NOME:
        return ACAO_NOME[codigo]
    out = []
    for i, p in enumerate((nome or f"Ação {codigo}").split()):
        limpa = p.strip(".,;:()-")
        if limpa in _SIGLAS:
            out.append(p)
            continue
        t = p.lower().replace(limpa.lower(), _ACENTOS.get(limpa.lower(), limpa.lower()))
        out.append(t[:1].upper() + t[1:] if i == 0 else t)
    s = " ".join(out)
    return s if len(s) <= 150 else s[:149].rsplit(" ", 1)[0] + "…"


def bloco_da_acao(tipo, acao, funcao):
    if acao in ACAO_BLOCO:
        return ACAO_BLOCO[acao]
    if (tipo or "").startswith("Constitucionais"):
        return "partilhas"
    return FUNCAO_BLOCO.get(funcao, "outras")


# Quem recebeu, em SQL sobre as colunas de coleta/transferencias.py:
#   M  administração do município: prefeitura, fundos e escolas municipais (modalidade 4x ou natureza municipal)
#   O  outros recebedores com sede no município: entidades, empresas, consórcios, organismos internacionais
#   E  governo do estado
#   N  sem destino identificado no estado nem no município
DESTINO_SQL = """case
    when siafi is not null and (tipo like 'Constitucionais%' or modalidade like '4%' or recebedor = 'Administração Pública Municipal'
                                or (recebedor = 'Administração Pública' and modalidade = 'MU')) then 'M'
    when siafi is not null then 'O'
    when uf is null or uf = 'MU' then 'N'
    when tipo like 'Constitucionais%' or modalidade like '3%' or recebedor like 'Administração Pública%' then 'E'
    else 'N' end"""


class Municipios:
    """A lista do IBGE e as tabelas de ligação. `base` é dados/base."""

    def __init__(self, base):
        self.base = base
        self.con = duckdb.connect()
        self.con.execute("set threads=4")
        cols = ["ibge", "ibge6", "nome", "uf", "uf_nome", "regiao", "imediata", "intermediaria", "tse", "pop", "censo", "area", "densidade", "pib", "pib_part_uf"]
        arq = os.path.join(base, "municipios", "municipios.parquet")
        tem = {c[0] for c in self.con.execute(f"describe select * from read_parquet('{arq}')").fetchall()}
        cols += [c for c in ("imediata_id", "intermediaria_id") if c in tem]      # o dado anterior pode não ter os códigos das regiões
        self.lista = {r[0]: dict(zip(cols, r)) for r in self.con.execute(f"select {', '.join(cols)} from read_parquet('{arq}') order by ibge").fetchall()}
        with open(os.path.join(base, "municipios", "ufs.json"), encoding="utf-8") as f:
            self.ufs = json.load(f)
        self.con.execute(f"create table mun as select ibge, ibge6, tse, uf from read_parquet('{arq}')")
        self.siafi_sem_ibge = []
        self.con.execute("create table cod(siafi varchar, ibge varchar)")
        self._siafi()

    def tem(self, fonte, *arquivos):
        return all(os.path.exists(os.path.join(self.base, fonte, a)) for a in arquivos or ("_coleta.json",))

    def _siafi(self):
        arq = os.path.join(self.base, "transferencias", "codigos.parquet")
        if not os.path.exists(arq):
            return
        por_nome = {(m["uf"], norm(m["nome"])): i for i, m in self.lista.items()}
        pares = []
        for siafi, uf, nome in self.con.execute(f"select siafi, uf, nome from read_parquet('{arq}')").fetchall():
            i = SIAFI_IBGE.get(siafi) or por_nome.get((uf, norm(nome)))
            if i in self.lista:
                pares.append((siafi, i))
            elif uf != "MU":
                self.siafi_sem_ibge.append({"siafi": siafi, "uf": uf, "nome": nome})
        self.con.executemany("insert into cod values (?, ?)", pares)


def visao_novo_pac(con, origem):
    """Cria a visão `pac`: as propostas do Novo PAC (`origem`), com a marca `a_conferir` e o valor que entra nas somas (`vale`).

    Quem digita o valor é quem propõe, e às vezes sobram zeros. Fica "a conferir" o valor que passa de dez vezes o das maiores propostas do
    mesmo programa (o que 99 em cada 100 não passam), nos programas com cem propostas ou mais. Em 24/12/2026 eram quatro, todas do MCMV FNHIS
    Sub 50, e o contrato assinado de cada uma mostra o engano: Bernardino de Campos (SP), R$ 2,8 bilhões na proposta e R$ 2,8 milhões no
    contrato, para 20 moradias; Florestópolis (PR), igual; Porto de Moz (PA), duas de R$ 130 milhões, com contratos de R$ 6,5 milhões. A
    seguinte passa cinco vezes e está certa (ambulâncias para o estado de Minas Gerais). O valor da fonte não é corrigido: sai das somas.
    """
    con.execute(f"""create or replace temp view pac as select *, case when a_conferir then 0 else valor end as vale from (
        select p.*, coalesce(n >= 100 and valor > 10 * alto, false) as a_conferir
        from {origem} p left join (select programa, count(*) n, quantile_cont(valor, 0.99) alto from {origem} group by 1) using (programa))""")


def ligar_candidatos(con, base, parl):
    """Número do candidato no TSE (2026) → parlamentar do painel.

    Primeiro o número que o pacote do TSE já traz para os eleitos; depois o nome civil idêntico na mesma UF (ou único no país,
    para quem mudou de estado); por fim o nome de urna idêntico ao nome parlamentar na mesma UF.
    """
    arq = os.path.join(base, "eleicoes", "candidatos_2026.parquet")
    cands = con.execute(f"select distinct sq, cargo, uf, nome, urna, votos from read_parquet('{arq}') where turno = 1").fetchall()
    por_nome, por_urna, por_sq = {}, {}, {}
    for sq, cargo, uf, nome, urna, votos in cands:
        por_sq[sq] = (cargo, uf)
        por_nome.setdefault(norm(nome), []).append((sq, cargo, uf, votos))
        por_urna.setdefault((uf, norm(urna)), []).append((sq, cargo, uf, votos))
    eleitos = {}
    pacote = os.path.join(base, "tse", "camara_2027.csv")
    if os.path.exists(pacote):
        with open(pacote, encoding="utf-8") as f:
            eleitos = {f"camara-{r['dep_id']}": str(r["sqcand"]) for r in csv.DictReader(f) if r.get("dep_id") and r.get("sqcand")}
    fora = {}
    for pid, p in parl.items():
        sq = eleitos.get(pid)
        if sq in por_sq:
            fora[sq] = pid
            continue
        cs = por_nome.get(norm(p.get("nome_civil") or ""), []) if p.get("nome_civil") else []
        mesma = [c for c in cs if c[2] in (p.get("uf"), "BR")]
        cs = mesma or cs
        if not cs:
            cs = por_urna.get((p.get("uf"), norm(p["nome"])), []) or por_urna.get(("BR", norm(p["nome"])), [])
        if len(cs) == 1 and cs[0][0] not in fora:
            fora[cs[0][0]] = pid
    return fora


__all__ = ["BLOCOS", "CAPITAIS", "DESTINO_SQL", "Municipios", "bloco_da_acao", "ligar_candidatos", "nome_acao", "partido", "sem_acento", "visao_novo_pac"]
