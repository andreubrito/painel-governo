"""Coletor do prefeito informado no Cadastro Nacional do SUAS (Ministério do Desenvolvimento e Assistência Social).

Serviço (consulta externa, sem chave, testado em 22/12/2026):
  aplicacoes.mds.gov.br/cadsuas/pesquisarConsultaExterna.html              lista das prefeituras de um estado, com o código de cada uma
  aplicacoes.mds.gov.br/cadsuas/visualizarEntidadeConsultaExterna.html     aba "Dados Gerenciais": cargos com começo e fim do mandato

Quem preenche é a própria prefeitura, e a lei do SUAS obriga a manter em dia para receber o recurso. Nos 5.569 municípios, 154 não tinham
mandato vigente em 22/12/2026, e as trocas das últimas semanas demoram a aparecer. Por isso o cadastro confirma, mas não decide sozinho.

A consulta é uma página por prefeitura. Cada execução refaz um sétimo do país, começando pelo que foi visto há mais tempo; na
primeira vez, até onde couber no tempo (`SEGUNDOS`, fora os dois minutos da lista de prefeituras). Só nome, cargo e datas são guardados.
"""
import datetime as dt
import html
import http.cookiejar
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request

import duckdb

from tratamento.nomes import simples

from .http import AGENTE, FalhaDeColeta, _contexto, _restante, em_paralelo, gravar_json

RAIZ = "https://aplicacoes.mds.gov.br/cadsuas"
PAGINA = f"{RAIZ}/visualizarConsultaExterna.html"
SEGUNDOS = int(os.environ.get("PAINEL_CADSUAS_SEGUNDOS", "420"))
TRABALHADORES = 4
DIAS_LISTA = 30      # a lista de prefeituras quase não muda
DIAS_CICLO = 7       # todo município é visto de novo em uma semana
UFS = "AC AL AM AP BA CE ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split()
# Municípios que o cadastro escreve de outro jeito: (UF, nome lá, sem acento) -> nome no IBGE
NOMES = {("BA", "SANTA TERESINHA"): "Santa Terezinha", ("BA", "MUQUEM DE SAO FRANCISCO"): "Muquém do São Francisco",
         ("MA", "GOVERNADOR EDISON LOBAO"): "Ribeirãozinho do Maranhão", ("MG", "BRASOPOLIS"): "Brazópolis", ("MG", "ITABIRINHA DE MANTENA"): "Itabirinha",
         ("MG", "SAO THOME DAS LETRAS"): "São Tomé das Letras", ("MT", "POXOREO"): "Poxoréu", ("MT", "SANTO ANTONIO DO LEVERGER"): "Santo Antônio de Leverger",
         ("PA", "ELDORADO DOS CARAJAS"): "Eldorado do Carajás", ("PA", "SANTA ISABEL DO PARA"): "Santa Izabel do Pará",
         ("PE", "BELEM DE SAO FRANCISCO"): "Belém do São Francisco", ("PE", "LAGOA DO ITAENGA"): "Lagoa de Itaenga", ("RJ", "PARATI"): "Paraty",
         ("RJ", "TRAJANO DE MORAIS"): "Trajano de Moraes", ("RN", "ARES"): "Arez", ("RN", "BOA SAUDE"): "Januário Cicco", ("RR", "SAO LUIZ"): "São Luiz do Anauá",
         ("SC", "LUIS ALVES"): "Luiz Alves", ("SE", "GRACHO CARDOSO"): "Graccho Cardoso", ("SE", "AMPARO DE SAO FRANCISCO"): "Amparo do São Francisco",
         ("SP", "SAO LUIS DO PARAITINGA"): "São Luiz do Paraitinga", ("SP", "FLORINIA"): "Florínea", ("TO", "SAO VALERIO DA NATIVIDADE"): "São Valério",
         ("TO", "COUTO DE MAGALHAES"): "Couto Magalhães", ("TO", "FORTALEZA DO TABOCAO"): "Tabocão"}
_local = threading.local()


def _pagina(caminho, parametros, tentativas=3):
    """HTML de uma consulta. O serviço exige a sessão aberta na página inicial, uma por linha de execução."""
    ultimo = None
    for n in range(tentativas):
        try:
            if not hasattr(_local, "abre"):
                _local.abre = urllib.request.build_opener(urllib.request.HTTPSHandler(context=_contexto()),
                                                          urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
                _local.abre.addheaders = [("User-Agent", AGENTE)]
                _local.abre.open(PAGINA, timeout=60).read()
            url = f"{RAIZ}/{caminho}?{urllib.parse.urlencode(parametros)}"
            with _local.abre.open(url, timeout=min(60, max(5, _restante(url, ultimo)))) as r:
                return html.unescape(r.read().decode(r.headers.get_content_charset() or "latin-1", "replace"))
        except FalhaDeColeta:
            raise
        except Exception as e:
            ultimo = f"{type(e).__name__}: {e}"
            if hasattr(_local, "abre"):
                del _local.abre
            time.sleep(2 * (n + 1))
    raise FalhaDeColeta(f"{RAIZ}/{caminho}: {ultimo}")


def celulas(pagina):
    """As linhas das tabelas de resultado, cada uma como lista de textos, com o código da entidade na frente (ou None)."""
    saida = []
    for tr in re.findall(r'<tr class="(?:odd|even)">(.*?)</tr>', pagina, re.S):
        tds = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        c = re.search(r"codigo=(\d+)", tr)
        saida.append([c[1] if c else None] + tds)
    return saida


def _lista_uf(uf):
    p = "consultaExternaHelper."
    q = {p + "tipoBusca": "org", p + "endereco.municipio.uf.sigla": uf, p + "endereco.municipio.id": "", p + "tipoEntidade.id": "01",
         p + "cpfcnpj": "", p + "nomeEntidade": "", p + "possuiCeas": "0"}
    pagina = _pagina("pesquisarConsultaExterna.html", q)
    linhas = celulas(pagina)
    chave = re.search(r"(d-\d+-p)=", pagina)
    atual = 1
    while chave and any(int(n) > atual for n in re.findall(r"d-\d+-p=(\d+)", pagina)):
        atual += 1
        pagina = _pagina("pesquisarConsultaExterna.html", q | {chave[1]: atual})
        linhas += celulas(pagina)
    return [(x[0], x[-1]) for x in linhas if x[0]]


def _data(s):
    try:
        return dt.datetime.strptime(s, "%d/%m/%Y").date().isoformat()
    except ValueError:
        return None


def mandatos(pagina):
    """[[nome, começo, fim]] dos cargos de prefeito na aba Dados Gerenciais; None se a página não é a esperada."""
    if "Dados Gerenciais" not in pagina:
        return None
    saida = []
    for x in celulas(pagina):
        if len(x) < 9 or "PREFEIT" not in x[4].upper() or "VICE" in x[4].upper():
            continue
        if re.search(r"\d", x[1]):         # há prefeitura que digitou o CPF no lugar do nome: não se guarda
            continue
        datas = [_data(d) for d in re.findall(r"\d\d/\d\d/\d{4}", x[8])]
        if datas:
            saida.append([x[1], datas[0], datas[1] if len(datas) > 1 else None])
    return saida


def _municipios(base):
    con = duckdb.connect()
    linhas = con.execute(f"select ibge, nome, uf from read_parquet('{base}/municipios/municipios.parquet')").fetchall()
    junto = lambda s: simples(s).replace(" ", "")
    return {(uf, junto(nome)): ibge for ibge, nome, uf in linhas}, junto


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    d = {}
    if base_anterior and os.path.exists(os.path.join(base_anterior, "mandatos.json")):
        with open(os.path.join(base_anterior, "mandatos.json"), encoding="utf-8") as f:
            d = json.load(f)
    codigos, visto = d.get("codigos") or {}, d.get("visto") or {}
    if not codigos or (hoje - dt.date.fromisoformat(d["lista_em"])).days >= DIAS_LISTA:
        por_nome, junto = _municipios(os.path.dirname(os.path.abspath(base_anterior or destino)))
        novos, sem_par = {}, []
        for uf, r in em_paralelo(_lista_uf, UFS, TRABALHADORES):
            if isinstance(r, Exception):
                raise r
            for cod, nome in r:
                ibge = por_nome.get((uf, junto(NOMES.get((uf, simples(nome)), nome))))
                (novos.setdefault(ibge, []) if ibge else sem_par).append(cod if ibge else f"{nome}/{uf}")
        codigos, d["lista_em"], d["sem_par"] = novos, hoje.isoformat(), sorted(sem_par)

    fila = sorted(codigos, key=lambda k: ((visto.get(k) or {}).get("em") or "", k))
    nunca = sum(k not in visto for k in fila)
    parte = fila[:max(nunca, -(-len(fila) // DIAS_CICLO))]
    fim = time.time() + SEGUNDOS

    def um(ibge):
        if time.time() > fim:
            return None
        achados = []
        for cod in codigos[ibge]:
            m = mandatos(_pagina("visualizarEntidadeConsultaExterna.html", {"aba": "dados_gerenciais_rh", "codigo": cod}))
            if m is None:
                raise FalhaDeColeta(f"cadsuas: página inesperada para {ibge}")
            achados += m
        return achados

    lidos = falhas = 0
    for ibge, r in em_paralelo(um, parte, TRABALHADORES, desiste=8):
        if isinstance(r, Exception):
            falhas, erro = falhas + 1, r
        elif r is not None:
            lidos += 1
            visto[ibge] = {"em": hoje.isoformat(), "m": r}
    if falhas and (not lidos or falhas > max(10, 0.2 * (lidos + falhas))):
        raise FalhaDeColeta(f"cadsuas: {falhas} de {lidos + falhas} consultas falharam (a última: {str(erro)[:200]})")
    gravar_json(os.path.join(destino, "mandatos.json"), {"lista_em": d["lista_em"], "sem_par": d.get("sem_par") or [], "codigos": codigos, "visto": visto})
    h = hoje.isoformat()
    com = sum(1 for v in visto.values() if any(i <= h and (f or "9") >= h for _, i, f in v["m"]))
    resumo = {"prefeituras": len(codigos), "vistas": len(visto), "com_mandato": com, "lidas_agora": lidos, "falhas": falhas,
              "sem_par": len(d.get("sem_par") or []), "mais_antiga": min((v["em"] for v in visto.values()), default=None), "consultado_em": h, "avisos": []}
    log(f"  cadsuas: {lidos} prefeituras lidas agora ({falhas} falhas); {len(visto)} de {len(codigos)} vistas, {com} com mandato vigente")
    return resumo


