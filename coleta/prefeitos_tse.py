"""Coletor do que o TSE sabe dos prefeitos depois da eleição: quem foi eleito, quem saiu para concorrer em 2026 e quem dirige partido hoje.

Serviços (cdn.tse.jus.br/estatistica/sead/odsele, testados em 22/12/2026):
  consulta_cand/consulta_cand_2024.zip             prefeitos e vices eleitos, com as eleições suplementares feitas depois
  consulta_cand/consulta_cand_2026.zip             candidatos de 2026
  orgao_partidario/orgao_partidario.zip            dirigentes dos partidos, no país, nos estados e nos municípios (220 MB)
  prestacao_contas_anual_partidaria/…_{ano}.zip    contas anuais dos partidos: cada contribuição de filiado e de parlamentar (testado em 24/12/2026)
  consulta_cand/consulta_cand_2020.zip e _2022     só para achar a mesma pessoa nas contas dos partidos (testado em 24/12/2026)

Prefeito que concorre a outro cargo renuncia até seis meses antes da eleição (Constituição, art. 14, § 6º): quem aparece
candidato a outro cargo em 2026 deixou a prefeitura.

Partido atual: o TSE só divulga a relação de filiados em período eleitoral (Resolução 23.596/2019, art. 26); fora dele, a página
filia2-consulta.tse.jus.br oferece só a certidão da própria pessoa (visto no navegador em 25/12/2026) e recusa a nuvem (403).
A lista entra pela cópia da Base dos Dados, com a data dela (coleta/filiados.py; a de 01/04/2026 está em textos/prefeitos/filiados). Aqui saem dois
registros que só um filiado tem, também com data, e que mostram trocas feitas depois da lista:
  posto de direção     quem dirige o partido na cidade, no estado ou no país. Vale o posto em vigor e também o já vencido, porque comissão
                       provisória vence em poucos meses: tomar posse nela em 2026 prova o partido em 2026. Quando o partido só registrou de
                       novo a lista de antes da eleição (`renovado`), o posto sai como "posto antigo" e não prova troca de sigla
  contribuição         pagamento lançado nas contas do partido como "contribuição de filiados" ou "de parlamentares". Doação não conta,
                       porque qualquer pessoa pode doar. Um pagamento só também não: na conferência de 24/12/2026, os dois casos de
                       prefeito com pagamento único a outro partido eram engano
filiacoes.json guarda, de cada eleito, vice e vereador eleito de 2024, os registros feitos depois da eleição. Quem decide é tratamento/prefeitos.py.

As listas se ligam pelo título de eleitor e, nas contas dos partidos, pelo CPF que o próprio TSE publica. Nenhum dos dois sai da coleta: ficam gravados nome, partido, datas e o número público de cada
candidatura (SQ_CANDIDATO), que não identifica documento nenhum e é a chave dos outros arquivos do TSE (votos, bens, foto).

Grava também candidaturas.parquet: cada candidato a prefeito, vice e vereador de 2024 e, quando ele concorreu de novo depois (suplementar ou
2026), a última candidatura. Quem procura a de cada prefeito em exercício é tratamento/candidaturas.py.
O dado anterior vale por uma semana (`DIAS_VALIDADE`), porque o arquivo de dirigentes é refeito aos domingos.
"""
import collections
import csv
import datetime as dt
import io
import json
import os
import shutil
import zipfile
from concurrent.futures import ProcessPoolExecutor

import duckdb

from tratamento.nomes import mesma_pessoa, simples

from . import filiados
from .arquivos import cabecalho, copiar_anterior, dias_desde, resumo_anterior
from .http import FalhaDeColeta, baixar_arquivo, gravar_json

RAIZ = "https://cdn.tse.jus.br/estatistica/sead/odsele"
CAND_2024 = f"{RAIZ}/consulta_cand/consulta_cand_2024.zip"
CAND_2026 = f"{RAIZ}/consulta_cand/consulta_cand_2026.zip"
ORGAOS = f"{RAIZ}/orgao_partidario/orgao_partidario.zip"
CONTAS = RAIZ + "/prestacao_contas_anual_partidaria/prestacao_contas_anual_partidaria_{}.zip"
CAND_CPF = [f"{RAIZ}/consulta_cand/consulta_cand_{a}.zip" for a in (2020, 2022)]        # o arquivo de 2024 vem sem CPF
DIAS_VALIDADE = 7
FORMATO = 5           # muda quando o que se guarda muda: o dado anterior no formato velho não serve (2: candidaturas.parquet; 3: filiacoes.json; 4: posto antigo; 5: lista de filiados)
ELEICAO = "2024-10-06"       # registro de partido posterior a ela diz mais que a sigla da eleição
ANTIGO_DESDE = "2023-01-01"  # posto de antes da eleição que terminou antes disso não explica um registro novo
FOLGA_DA_RENOVACAO = 90      # dias entre o fim de um posto e o registro da mesma lista de novo
DE_FILIADO = ("CONTRIBUIÇÕES - DE FILIADOS", "CONTRIBUIÇÕES - DE PARLAMENTARES")
MINIMO_PAGAMENTOS = 2
# Cargos de 2026 que obrigam o prefeito a renunciar (todos os outros cargos em disputa)
SEM_TITULO = ("", "-1", "-4", "#NULO", "#NULO#", "#NE", "#NE#")


def data_iso(s):
    try:
        return dt.datetime.strptime((s or "").strip()[:10], "%d/%m/%Y").date().isoformat()
    except ValueError:
        return None


def titulo(s):
    s = (s or "").strip()
    return None if s in SEM_TITULO else s.zfill(12)


def _linhas(zipf, nome):
    with zipfile.ZipFile(zipf) as z, z.open(nome) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, "latin-1", newline=""), delimiter=";")


def _nacional(zipf):
    with zipfile.ZipFile(zipf) as z:
        return next(n for n in z.namelist() if n.endswith("_BRASIL.csv"))


def eleitos(linhas):
    """({código TSE: {"prefeito": pessoa, "vice": pessoa}} da última eleição com eleito em cada município,
    {código TSE: [[nome, nome de urna, partido, data]]} dos candidatos onde o arquivo não traz eleito, por candidatura em julgamento)"""
    por, disputa = {}, {}
    for r in linhas:
        if r["CD_CARGO"] not in ("11", "12"):
            continue
        if not r["DS_SIT_TOT_TURNO"].startswith("ELEITO"):
            disputa.setdefault(r["SG_UE"].zfill(5), []).append([r["NM_CANDIDATO"].strip(), r["NM_URNA_CANDIDATO"].strip(), r["SG_PARTIDO"].strip(), data_iso(r["DT_ELEICAO"])])
            continue
        papel = "prefeito" if r["CD_CARGO"] == "11" else "vice"
        p = {"nome": r["NM_CANDIDATO"].strip(), "urna": r["NM_URNA_CANDIDATO"].strip(), "partido": r["SG_PARTIDO"].strip(),
             "data": data_iso(r["DT_ELEICAO"]), "suplementar": "SUPLEMENTAR" in r["NM_TIPO_ELEICAO"].upper(),
             "_titulo": titulo(r["NR_TITULO_ELEITORAL_CANDIDATO"]), "_sq": r["SQ_CANDIDATO"].strip()}
        m = por.setdefault(r["SG_UE"].zfill(5), {})
        if papel not in m or (p["data"] or "") > (m[papel]["data"] or ""):
            m[papel] = p
    for m in por.values():   # suplementar só para prefeito não acontece: a chapa é uma só; vice de outra data não vale
        if "vice" in m and "prefeito" in m and m["vice"]["data"] != m["prefeito"]["data"] and m["prefeito"]["suplementar"]:
            del m["vice"]
    return por, {k: v for k, v in disputa.items() if "prefeito" not in por.get(k, {})}


def candidaturas(arquivos, destino):
    """Grava em `destino` os candidatos municipais de 2024 com a última candidatura de cada um (colunas u_*, vazias quando é a própria).

    `arquivos`: os .csv de candidatos. O ano é o do arquivo do TSE: eleição suplementar feita em 2025 ou 2026 está no de 2024.
    Na mesma data vale a que elegeu; sem ela, a que não foi anulada (quem trocou de cargo antes da eleição tem dois registros)."""
    con = duckdb.connect()
    con.execute(f"""create table c as select distinct cast(ANO_ELEICAO as integer) as ano, lpad(SG_UE, 5, '0') as tse, cast(CD_CARGO as integer) as cargo,
            SQ_CANDIDATO as sq, trim(NM_CANDIDATO) as nome, trim(NM_URNA_CANDIDATO) as urna, strptime(DT_ELEICAO, '%d/%m/%Y')::date as data,
            DS_SIT_TOT_TURNO like 'ELEITO%' as eleito, DS_SIT_TOT_TURNO like '#%' as nula, CD_GENERO = '4' as mulher,
            case when regexp_full_match(trim(NR_TITULO_ELEITORAL_CANDIDATO), '[0-9]{{8,}}') then lpad(trim(NR_TITULO_ELEITORAL_CANDIDATO), 12, '0') end as titulo
        from read_csv({arquivos!r}, delim=';', header=true, all_varchar=true, quote='"', encoding='latin-1', union_by_name=true)""")
    con.execute(f"""copy (
        with u as (select * from c where titulo is not null qualify row_number() over (partition by titulo order by data desc, eleito desc, nula, sq desc) = 1)
        select c.tse, c.cargo, c.eleito, c.nome, c.urna, c.mulher, c.ano, c.sq, c.data,
               case when u.sq <> c.sq then u.sq end as u_sq, case when u.sq <> c.sq then u.ano end as u_ano, case when u.sq <> c.sq then u.cargo end as u_cargo,
               case when u.sq <> c.sq then u.data end as u_data, case when u.sq <> c.sq then u.nome end as u_nome
        from c left join u using (titulo) where c.cargo in (11, 12, 13)
        qualify row_number() over (partition by c.sq order by c.data desc, c.eleito desc) = 1
        order by c.tse, c.cargo, c.nome, c.sq) to '{destino}' (format parquet, compression zstd)""")
    gente = con.execute("select distinct titulo, tse, nome from c where ano = 2024 and titulo is not null and eleito and cargo in (11, 12, 13)").fetchall()
    return con.execute(f"select count(*) from read_parquet('{destino}')").fetchone()[0], gente


def renovado(inicio, partido, cargo, antigos):
    """O posto tomado depois da eleição só repete um que a pessoa já tinha no mesmo partido? Quando uma comissão vence, o partido costuma
    registrar de novo a mesma lista, com quem já saiu dele. Em 24/12/2026, os seis prefeitos de Minas que só apareciam no PSD por posto
    assim eram os únicos fora da lista publicada pelo próprio partido. `antigos`: (partido, cargo, fim) dos postos de antes da eleição."""
    dia = lambda d: dt.date.fromisoformat(d).toordinal()
    return any(p == partido and (c == cargo or not fim or dia(inicio) - dia(fim) <= FOLGA_DA_RENOVACAO) for p, c, fim in antigos)


def _dirigentes(args):
    """Postos de direção de quem está na lista: os em vigor e os tomados depois da eleição, mesmo já vencidos.
    Telefone, e-mail e endereço nem são lidos."""
    zipf, nome, procurados = args
    saida = []
    with zipfile.ZipFile(zipf) as z, z.open(nome) as f:
        r = csv.reader(io.TextIOWrapper(f, "latin-1", newline=""), delimiter=";")
        col = {c: i for i, c in enumerate(next(r))}
        t, s1, s2 = col["NR_TITULO_ELEITORAL_MEMBRO"], col["DS_SITU_EXERC_MEMBRO"], col["DS_SITU_EXERC_ORGAO_PARTIDARIO"]
        campos = [col[c] for c in ("SG_PARTIDO", "DS_TIPO_ABRANGENCIA", "DS_CARGO_MEMBRO", "DT_INICIO_EXERCICIO_MEMBRO", "DT_FIM_EXERCICIO_MEMBRO", "NM_MEMBRO")]
        lidas = 0
        for x in r:
            lidas += 1
            tit = titulo(x[t])
            if tit in procurados:
                sigla, abrangencia, cargo, inicio, fim, membro = (x[i].strip() for i in campos)
                vigente, inicio, fim = x[s1] == "VIGENTE" and x[s2] == "VIGENTE", data_iso(inicio), data_iso(fim)
                if (vigente or (inicio or "") > ELEICAO or inicio and (fim or "9999") >= ANTIGO_DESDE) and any(mesma_pessoa(membro, n) for n in procurados[tit]):    # título digitado errado
                    saida.append((tit, sigla, abrangencia, cargo, inicio, fim, vigente))
    return lidas, saida


def contribuicoes(linhas, por_cpf, por_nome):
    """{título: [[data do último pagamento, partido, quantos]]} de quem pagou ao partido como filiado depois da eleição.

    `por_cpf`: {CPF: título}. `por_nome`: {(código TSE do município, nome): título}, só para quem não tem CPF nos arquivos do TSE
    e só no diretório da própria cidade, onde o nome completo não se repete."""
    achados = collections.defaultdict(list)
    for x in linhas:
        if x["DS_RECEITA"] not in DE_FILIADO:
            continue
        tit = por_cpf.get(x["NR_CPF_CNPJ_DOADOR"].strip())
        if tit is None and x["DS_TP_ESPERA_PARTIDARIA"].strip().upper() == "MUNICIPAL":       # o nome da coluna vem assim do TSE
            tit = por_nome.get((x["CD_MUNICIPIO"].strip().zfill(5), simples(x["NM_DOADOR"])))
        data = data_iso(x["DT_RECEITA"])
        if tit and data and data > ELEICAO:
            achados[tit, x["SG_PARTIDO"].strip()].append(data)
    saida = collections.defaultdict(list)
    for (tit, sigla), datas in achados.items():
        if len(datas) >= MINIMO_PAGAMENTOS:
            saida[tit].append([max(datas), sigla, len(datas)])
    return saida


def _contas(tmp, gente, hoje):
    """As contribuições de filiado nas contas anuais dos partidos, de 2025 até o ano corrente. Devolve ({título: [...]}, anos lidos)."""
    titulos, por_cpf = {t for t, *_ in gente}, {}
    for url in CAND_CPF:
        zipf = os.path.join(tmp, os.path.basename(url))
        baixar_arquivo(url, zipf, tempo=600)
        for x in _linhas(zipf, _nacional(zipf)):
            tit, cpf = titulo(x["NR_TITULO_ELEITORAL_CANDIDATO"]), x["NR_CPF_CANDIDATO"].strip()
            if tit in titulos and len(cpf) == 11 and cpf.isdigit():
                por_cpf[cpf] = tit
        os.remove(zipf)
    com_cpf, por_nome, repetidos = set(por_cpf.values()), {}, set()
    for tit, tse, nome in gente:
        chave = (tse, simples(nome))
        if tit not in com_cpf:
            repetidos |= {chave} if chave in por_nome else set()
            por_nome[chave] = tit
    for chave in repetidos:
        del por_nome[chave]
    todas, anos = collections.defaultdict(list), []
    for ano in range(2025, hoje.year + 1):
        if cabecalho(CONTAS.format(ano))[1] is None:      # o arquivo do ano nasce ao longo dele
            continue
        zipf = os.path.join(tmp, f"contas_{ano}.zip")
        baixar_arquivo(CONTAS.format(ano), zipf, tempo=600)
        for tit, xs in contribuicoes(_linhas(zipf, f"receita_anual_{ano}_BRASIL.csv"), por_cpf, por_nome).items():
            todas[tit] += xs
        anos.append(ano)
        os.remove(zipf)
    return todas, anos


def lista_de_filiados(base_anterior, eleitos_sq, hoje, avisos, log):
    """A lista livre mais nova da Base dos Dados ou, se não houver outra, a que a rotina já tinha guardado. Sem ela, vale a de textos/prefeitos/filiados."""
    arq = os.path.join(base_anterior or "", "filiados.json")
    guardada = None
    if base_anterior and os.path.exists(arq):
        with open(arq, encoding="utf-8") as f:
            guardada = json.load(f)
    pasta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "textos", "prefeitos", "filiados")
    em_uso = max([a[:10] for a in os.listdir(pasta) if a.endswith(".json")] + [guardada["lista_em"] if guardada else "2024-10-21"])
    try:
        achada = filiados.nova(em_uso, eleitos_sq, hoje, log=log)
    except (FalhaDeColeta, KeyError, TypeError) as e:
        avisos.append(f"lista de filiados: {type(e).__name__}: {e}")
        achada = None
    if achada:
        log(f"  prefeitos no TSE: lista de filiados nova, de {achada['lista_em']}, com {len(achada['linhas'])} prefeitos e vices")
    return achada or guardada


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    ant = resumo_anterior(base_anterior)
    if ant.get("municipios") and ant.get("formato") == FORMATO and dias_desde(ant.get("consultado_em"), hoje) < DIAS_VALIDADE and copiar_anterior(base_anterior, destino):
        log(f"  prefeitos no TSE: arquivos lidos em {ant['consultado_em']}; o dado vale por {DIAS_VALIDADE} dias")
        return ant | {"sem_mudanca": True}
    tmp = os.path.join(destino, "_arquivo")
    os.makedirs(tmp, exist_ok=True)
    z24, z26, zorg = (os.path.join(tmp, n) for n in ("c24.zip", "c26.zip", "org.zip"))
    baixar_arquivo(CAND_2024, z24, tempo=600)
    baixar_arquivo(CAND_2026, z26, tempo=600)
    baixar_arquivo(ORGAOS, zorg, tempo=600)
    por, sem_eleito = eleitos(_linhas(z24, _nacional(z24)))
    pessoas = {p["_titulo"]: p for m in por.values() for p in m.values() if p["_titulo"]}

    for r in _linhas(z26, _nacional(z26)):
        p = pessoas.get(titulo(r["NR_TITULO_ELEITORAL_CANDIDATO"]))
        if p is not None:
            p["cand_2026"] = {"cargo": r["DS_CARGO"].strip().capitalize(), "uf": r["SG_UF"], "partido": r["SG_PARTIDO"].strip(),
                              "situacao": r["DS_SIT_TOT_TURNO"].strip().capitalize()}

    csvs = []
    for zipf in (z24, z26):
        with zipfile.ZipFile(zipf) as z:
            csvs.append(z.extract(_nacional(zipf), tmp))
    candidatos, gente = candidaturas(csvs, os.path.join(destino, "candidaturas.parquet"))
    nomes = collections.defaultdict(set)
    for tit, _, nome in gente:
        nomes[tit].add(nome)
    for tit, p in pessoas.items():
        nomes[tit].add(p["nome"])
    for c in csvs:
        os.remove(c)

    with zipfile.ZipFile(zorg) as z:
        csvs = sorted((i for i in z.infolist() if i.filename.endswith(".csv") and "BRASIL" not in i.filename), key=lambda i: -i.file_size)
        csvs = [i.filename for i in csvs] or [i.filename for i in z.infolist() if i.filename.endswith(".csv")]
    lidas, registros = 0, collections.defaultdict(list)       # título -> [data, partido, "direção", "posto antigo" ou "contribuição", em vigor]
    novos, antigos = [], collections.defaultdict(list)
    with ProcessPoolExecutor(os.cpu_count() or 2) as ex:
        for n, achados in ex.map(_dirigentes, [(zorg, c, dict(nomes)) for c in csvs]):
            lidas += n
            for tit, partido, abrangencia, cargo, inicio, fim, vigente in achados:
                if vigente and tit in pessoas:
                    pessoas[tit].setdefault("direcao", []).append([inicio, partido, abrangencia.capitalize(), cargo.capitalize()])
                if (inicio or "") > ELEICAO:
                    novos.append((tit, inicio, partido, cargo, vigente))
                else:
                    antigos[tit].append((partido, cargo, fim))
    for tit, inicio, partido, cargo, vigente in novos:
        registros[tit].append([inicio, partido, "posto antigo" if renovado(inicio, partido, cargo, antigos[tit]) else "direção", vigente])
    avisos, anos = [], []
    try:            # as contas dos partidos completam a direção: sem elas, a coleta segue
        pagamentos, anos = _contas(tmp, gente, hoje)
        for tit, xs in pagamentos.items():
            registros[tit] += [[data, partido, "contribuição", False] for data, partido, _ in xs]
    except (FalhaDeColeta, OSError, KeyError, zipfile.BadZipFile) as e:
        avisos.append(f"contas anuais dos partidos: {type(e).__name__}: {e}")
    filiacoes = collections.defaultdict(list)
    for tit, tse, nome in gente:
        if tit in registros:       # o mais novo de cada partido e tipo; na mesma data, o posto em vigor primeiro
            vistos, linhas = set(), sorted(registros[tit], key=lambda r: (r[0], r[3]), reverse=True)
            unicas = [r for r in linhas if not ((r[1], r[2]) in vistos or vistos.add((r[1], r[2])))]
            filiacoes[tse].append([nome, unicas[:4]])
    for p in pessoas.values():
        if "direcao" in p:
            p["direcao"].sort(key=lambda d: d[0] or "", reverse=True)
            p["direcao"] = p["direcao"][:4]
    eleitos_sq = set()
    for m in por.values():
        for p in m.values():
            p.pop("_titulo")
            eleitos_sq.add(p.pop("_sq"))
    lista = lista_de_filiados(base_anterior, eleitos_sq, hoje, avisos, log)
    if lista:
        gravar_json(os.path.join(destino, "filiados.json"), lista)
    gravar_json(os.path.join(destino, "eleitos.json"), por)
    gravar_json(os.path.join(destino, "candidatos.json"), sem_eleito)
    gravar_json(os.path.join(destino, "filiacoes.json"), filiacoes)
    prefeitos = [m["prefeito"] for m in por.values() if "prefeito" in m]
    com_registro = {(tse, simples(nome)) for tse, xs in filiacoes.items() for nome, _ in xs}
    resumo = {"municipios": len(prefeitos), "suplementares": sum(p["suplementar"] for p in prefeitos),
              "concorreram_2026": sum("cand_2026" in p for p in prefeitos), "dirigentes": sum("direcao" in p for p in prefeitos),
              "candidaturas": candidatos, "formato": FORMATO, "linhas_orgaos": lidas, "arquivo_orgaos_em": cabecalho(ORGAOS)[0], "consultado_em": hoje.isoformat(),
              "com_registro": sum((tse, simples(m["prefeito"]["nome"])) in com_registro for tse, m in por.items() if "prefeito" in m), "anos_contas": anos,
              "lista_filiados": lista and lista["lista_em"], "avisos": avisos}
    shutil.rmtree(tmp, ignore_errors=True)
    log(f"  prefeitos no TSE: {resumo['municipios']} eleitos ({resumo['suplementares']} em suplementar); {resumo['concorreram_2026']} concorreram em 2026; "
        f"{resumo['dirigentes']} dirigem partido hoje; {resumo['com_registro']} têm registro de partido depois da eleição (contas de {anos or 'nenhum ano'})")
    return resumo
