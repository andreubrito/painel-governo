"""Os ministérios e órgãos com status de ministério e quem está à frente de cada um. São duas fontes, para uma não derrubar a outra.

ministerios (Siorg, o cadastro da estrutura do governo federal; testado em 29/12/2026)
  https://estruturaorganizacional.dados.gov.br/doc/orgao-entidade/resumida?codigoPoder=1&codigoEsfera=1
  documentação: https://api.siorg.economia.gov.br/
  Traz cada órgão e cada entidade do Executivo federal com o código do órgão acima dele. O que responde direto à Presidência da República é
  ministério ou órgão equivalente: pasta criada, extinta ou renomeada aparece aqui sozinha. Ficam de fora a Vice-Presidência e os dois
  gabinetes de assessoria do Presidente, que não são ministério.

titulares (e-Agendas, da Controladoria-Geral da União; testado em 29/12/2026)
  https://eagendas.cgu.gov.br/v/pesquisa, a busca pública de autoridades
  A lei obriga cada ministro a ter ali o próprio cadastro, com o cargo e a data em que assumiu. A busca lista primeiro a autoridade máxima de
  cada órgão. Daqui o painel tira só o nome, o cargo e a data; os compromissos vêm do arquivo aberto do mesmo serviço
  (coleta/agendas.py). A API do serviço é restrita a órgão público com
  senha e não é usada. A Advocacia-Geral da União não está no serviço: o nome dela vem de textos/governo/titulares.json, com a fonte.
"""
import datetime as dt
import html
import json
import os
import re
from urllib.parse import urlencode

from .http import FalhaDeColeta, baixar, gravar_json, json_de

SIORG = "https://estruturaorganizacional.dados.gov.br/doc/orgao-entidade/resumida?codigoPoder=1&codigoEsfera=1"
PRESIDENCIA = 26
NAO_SAO_PASTA = {72080: "Assessoria Especial do Presidente", 1949: "Gabinete Pessoal do Presidente", 1408: "Vice-Presidência"}
EAGENDAS = "https://eagendas.cgu.gov.br/v/pesquisa"
# tipo apo: agente público obrigado; 46 e 47: naturezas de órgão (administração direta federal)
FILTRO = [("q", ""), ("tipo", "apo"), ("status", "ativos"), ("tipos_orgao[]", "46"), ("tipos_orgao[]", "47")]
MAX_PAGINAS = 8


def _codigo(url):
    """'https://.../unidade-organizacional/304' → 304."""
    m = re.search(r"/(\d+)$", str(url or ""))
    return int(m.group(1)) if m else None


def ministerios(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    un = {}
    for u in json_de(SIORG, tempo=120)["unidades"]:
        tipo = str(u.get("codigoTipoUnidade") or "").rsplit("/", 1)[-1]
        un[_codigo(u["codigoUnidade"])] = {"nome": re.sub(r"\s+", " ", u["nome"]).strip(), "sigla": (u.get("sigla") or "").strip(), "pai": _codigo(u.get("codigoUnidadePai")), "orgao": tipo == "orgao"}
    pastas = [{"cod": c, "nome": u["nome"], "sigla": u["sigla"]} for c, u in un.items() if u["pai"] == PRESIDENCIA and u["orgao"] and c not in NAO_SAO_PASTA]
    if not pastas:
        raise FalhaDeColeta("Siorg: a lista de órgãos mudou de formato")
    ids = {p["cod"] for p in pastas}

    def pasta_de(c):
        """O ministério a que um órgão ou entidade responde, subindo pela estrutura."""
        for _ in range(8):
            if c in ids or c is None:
                return c
            c = (un.get(c) or {}).get("pai")
        return None
    # autarquias, fundações, empresas e órgãos com CNPJ próprio, com o ministério de cada um: é por aqui que se sabe a quem uma agência responde
    ligadas = [[c, u["nome"], u["sigla"], pasta_de(u["pai"])] for c, u in un.items() if c not in ids and pasta_de(u["pai"])]
    gravar_json(os.path.join(destino, "ministerios.json"), {"pastas": sorted(pastas, key=lambda p: p["nome"]), "ligadas": sorted(ligadas, key=lambda x: x[1])})
    log(f"  ministérios: {len(pastas)} pastas e {len(ligadas)} órgãos e entidades ligados a elas")
    return {"pastas": len(pastas), "ligadas": len(ligadas), "avisos": []}


def _pagina(k):
    """Uma página da busca do e-Agendas: a lista vem num atributo do HTML, em JSON."""
    t = baixar(f"{EAGENDAS}?{urlencode(FILTRO + [('page', k)])}", cabecalhos={"Accept": "text/html"}).decode("utf-8", "replace")
    m = re.search(r'data-page="([^"]*)"', t)
    r = (json.loads(html.unescape(m.group(1))).get("props") or {}).get("resultados") if m else None
    if not isinstance(r, dict) or not isinstance(r.get("data"), list):
        raise FalhaDeColeta("e-Agendas: a página da busca mudou de formato")
    return r


def quem_saiu(anterior, lista, hoje):
    """Quem já esteve à frente de cada órgão, com as datas. O e-Agendas só mostra quem está no cargo, e há pedido de convocação que chama o ministro
    só pelo nome: sem esta memória, ele perderia o ministério no dia da troca."""
    agora = {(x["orgao"], x["nome"]) for x in lista}
    antes = {(x["orgao"], x["nome"], x["desde"]): x for x in anterior.get("antes") or []}
    for x in anterior.get("titulares") or []:
        if (x["orgao"], x["nome"]) not in agora:
            antes[x["orgao"], x["nome"], x["desde"]] = {k: x.get(k) for k in ("orgao", "nome", "desde")} | {"ate": hoje.isoformat()}
    return list(antes.values())


def titulares(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    lista, acabou = [], False
    for k in range(1, MAX_PAGINAS + 1):
        r = _pagina(k)
        for x in r["data"]:
            d = x.get("dados") or x
            if not d.get("autoridade_maxima_orgao"):
                acabou = True
                break
            org = d.get("orgao") or {}
            lista.append({"orgao": org.get("id"), "sigla": org.get("sigla"), "orgao_nome": org.get("nome"), "nome": re.sub(r"\s+", " ", d["nome"]).strip(),
                          "cargo": (d.get("cargo") or "").strip(), "desde": _data(d.get("data_inicio")), "tipo": d.get("tipo")})
        if acabou or k >= (r.get("last_page") or k):
            break
    if not lista:
        raise FalhaDeColeta("e-Agendas: nenhuma autoridade máxima na busca")
    velho = os.path.join(base_anterior or "", "titulares.json")
    anterior = json.load(open(velho, encoding="utf-8")) if base_anterior and os.path.exists(velho) else {}
    gravar_json(os.path.join(destino, "titulares.json"), {"em": hoje.isoformat(), "titulares": lista, "antes": quem_saiu(anterior, lista, hoje)})
    log(f"  titulares: {len(lista)} autoridades máximas de órgãos federais no e-Agendas; a mais recente assumiu em {max(x['desde'] or '' for x in lista)}")
    return {"titulares": len(lista), "sem_data": sum(1 for x in lista if not x["desde"]), "ultima_posse": max(x["desde"] or "" for x in lista), "avisos": []}


def _data(v):
    """A data de início, no formato do serviço, para AAAA-MM-DD."""
    v = str(v or "")
    if m := re.match(r"(\d{4}-\d\d-\d\d)", v):
        return m.group(1)
    m = re.match(r"(\d\d)/(\d\d)/(\d{4})", v)
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else None
