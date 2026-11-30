#!/usr/bin/env python3
"""Base curada de ministros 1995–2026: pasta, tipo, titular, partido (rótulo da época), início e fim.
Fontes: listas de gabinete da pt.wikipedia (FHC, Dilma, Temer, Bolsonaro, Lula 3), PDF oficial da Biblioteca da
Presidência (datas de Lula 1–2) e codificação partidária de Lula 1–2 feita à mão a partir de fontes públicas
(coluna `confianca` marca os casos menos seguros). Saída: dados/proc/gabinetes.csv"""
import os, re, unicodedata, pandas as pd
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PR = os.path.join(RAIZ, "dados", "proc")
def sa(s): return "".join(c for c in unicodedata.normalize("NFD", s if isinstance(s, str) else "") if unicodedata.category(c) != "Mn").lower()
b = pd.read_csv(os.path.join(PR, "gabinetes_bruto.csv"))
FIM_GOV = {"FHC": "2003-01-01", "Dilma": "2016-05-12", "Temer": "2019-01-01", "Bolsonaro": "2023-01-01", "Lula 3": ""}
# ---------- 1) governos com coluna de partido na fonte
def partido(raw, dt):
    s = raw if isinstance(raw, str) else ""
    s = re.split(r"→|->", s)[0].split("/")[0].strip()
    u = sa(s).upper().replace(" ", "")
    if u in ("", "-", "—", "---", "SEMPARTIDO", "INDEPENDENTE", "MILITAR", "NENHUM"): return ""
    u = {"REPU": "REPUBLICANOS", "REP": "REPUBLICANOS", "PCDOB": "PCdoB", "UNIAO": "UNIÃO", "PODEMOS": "PODE", "CIDADANIA": "CIDADANIA", "PATRIOTA": "PATRIOTA"}.get(u, u)
    # rótulo da época
    if u == "MDB" and dt < "2017-12-19": u = "PMDB"
    if u == "PMDB" and dt >= "2017-12-19": u = "MDB"
    if u == "PL" and "2006-10-26" <= dt < "2019-05-07": u = "PR"
    if u == "PR" and dt >= "2019-05-07": u = "PL"
    if u == "REPUBLICANOS" and dt < "2019-08-15": u = "PRB"
    if u == "PP" and dt < "2003-04-04": u = "PPB"
    if u == "DEM" and dt < "2007-03-28": u = "PFL"
    if u == "CIDADANIA" and dt < "2019-03-23": u = "PPS"
    return u
w = b[b.governo != "Lula 1-2"].copy()
w = w[~w.nome.str.contains(r"interin|\d", case=False, regex=True)]
w = w[w.partido_raw.fillna("").map(lambda s: len(re.split(r"→|->", s)[0].split("/")[0].strip()) <= 14)]
w["fim"] = [f if isinstance(f, str) else ("2015-01-01" if (g == "Dilma" and t == 0) else FIM_GOV[g]) for f, g, t in zip(w.fim, w.governo, w.tabela)]
w["fim"] = [min(f, FIM_GOV[g]) if (f and FIM_GOV[g]) else f for f, g in zip(w.fim, w.governo)]
w["partido"] = [partido(p, d) for p, d in zip(w.partido_raw, w.inicio)]
CONH = set("PT PSDB PMDB MDB PFL DEM PPB PP PTB PPS PSB PDT PCdoB PV PL PR PRB REPUBLICANOS PSD PSC PSL PATRIOTA NOVO PODE PROS UNIÃO PSOL REDE CIDADANIA AVANTE SOLIDARIEDADE PRD PTN".split())
w = w[w.partido.isin(CONH | {""})]
w["confianca"] = "fonte"
w = w.rename(columns={"ministerio": "pasta_fonte"})[["governo", "pasta_fonte", "nome", "partido", "inicio", "fim", "fonte", "confianca"]]
# ---------- 2) Lula 1–2 (datas oficiais; partido codificado à mão)
L = b[b.governo == "Lula 1-2"].copy(); L["n"] = L.nome.map(sa); L["m"] = L.ministerio.map(sa)
# (pasta, regex nome, regex pasta na fonte, partido, inicio manual, fim manual, confiança)
M = [
 ("Agricultura, Pecuária e Abastecimento", "roberto rodrigues", "agricultura", "", None, None, "alta"),
 ("Agricultura, Pecuária e Abastecimento", "guedes pinto", "agricultura", "", "2006-07-03", "2007-03-23", "media"),
 ("Agricultura, Pecuária e Abastecimento", "stephanes", "agricultura", "PMDB", None, None, "alta"),
 ("Agricultura, Pecuária e Abastecimento", "wagner.*rossi", "agricultura", "PMDB", None, "2010-12-31", "alta"),
 ("Assistência Social", "benedita", "assistencia", "PT", None, None, "alta"),
 ("Segurança Alimentar e Combate à Fome", "graziano", "xxx", "PT", "2003-01-01", "2004-01-23", "alta"),
 ("Ciência e Tecnologia", "amaral", "ciencia", "PSB", None, None, "alta"),
 ("Ciência e Tecnologia", "eduardo.*campos", "ciencia", "PSB", None, None, "alta"),
 ("Ciência e Tecnologia", "rezende", "ciencia", "PSB", None, "2010-12-31", "alta"),
 ("Cultura", "gilberto.*gil", "cultura", "PV", None, None, "alta"),
 ("Cultura", "joao luiz silva ferreira", "cultura", "PV", None, "2010-12-31", "media"),
 ("Defesa", "viegas", "defesa", "", None, None, "alta"),
 ("Defesa", "jose alencar", "defesa", "PL", None, None, "alta"),
 ("Defesa", "waldir pires", "defesa", "PT", "2006-03-31", "2007-07-25", "alta"),
 ("Defesa", "jobim", "defesa", "PMDB", None, "2010-12-31", "alta"),
 ("Educação", "cristovam", "educacao", "PT", "2003-01-01", "2004-01-27", "alta"),
 ("Educação", "tarso", "educacao", "PT", None, None, "alta"),
 ("Educação", "haddad", "educacao", "PT", None, "2010-12-31", "alta"),
 ("Fazenda", "palocci", "fazenda", "PT", None, None, "alta"),
 ("Fazenda", "mantega", "fazenda", "PT", None, "2010-12-31", "alta"),
 ("Integração Nacional", "ciro", "integracao", "PPS", None, None, "media"),
 ("Integração Nacional", "pedro brito", "integracao", "", "2006-03-31", "2007-03-16", "media"),
 ("Integração Nacional", "geddel", "integracao", "PMDB", None, None, "alta"),
 ("Integração Nacional", "santana filho", "integracao", "PMDB", None, "2010-12-31", "media"),
 ("Justiça", "thomaz bastos", "justica", "", None, None, "alta"),
 ("Justiça", "tarso", "justica", "PT", None, None, "alta"),
 ("Justiça", "teles ferreira barreto", "justica", "", None, "2010-12-31", "alta"),
 ("Previdência Social", "berzoini", "previdencia", "PT", "2003-01-01", "2004-01-23", "alta"),
 ("Previdência Social", "amir", "previdencia", "PMDB", None, None, "alta"),
 ("Previdência Social", "juca", "previdencia", "PMDB", None, None, "alta"),
 ("Previdência Social", "nelson machado", "previdencia", "PT", None, None, "media"),
 ("Previdência Social", "luiz marinho", "previdencia", "PT", None, None, "alta"),
 ("Previdência Social", "pimentel", "previdencia", "PT", None, None, "alta"),
 ("Previdência Social", "gabas", "previdencia", "PT", None, "2010-12-31", "media"),
 ("Saúde", "humberto", "saude", "PT", None, None, "alta"),
 ("Saúde", "saraiva felipe", "saude", "PMDB", None, None, "alta"),
 ("Saúde", "agenor", "saude", "", "2006-03-31", "2007-03-16", "alta"),
 ("Saúde", "temporao", "saude", "PMDB", None, "2010-12-31", "alta"),
 ("Cidades", "olivio", "cidades", "PT", None, None, "alta"),
 ("Cidades", "marcio fortes", "cidades", "PP", None, "2010-12-31", "alta"),
 ("Comunicações", "miro", "xxx", "PDT", "2003-01-01", "2004-01-23", "alta"),
 ("Comunicações", "eunicio", "comunicacoes", "PMDB", None, None, "alta"),
 ("Comunicações", "helio calixto", "comunicacoes", "PMDB", None, None, "alta"),
 ("Comunicações", "filardi", "comunicacoes", "", None, "2010-12-31", "media"),
 ("Minas e Energia", "dilma", "minas", "PT", None, "2005-06-21", "alta"),
 ("Minas e Energia", "rondeau", "minas", "PMDB", None, None, "alta"),
 ("Minas e Energia", "lobao", "minas", "PMDB", None, None, "alta"),
 ("Minas e Energia", "zimmermann", "minas", "", None, "2010-12-31", "alta"),
 ("Relações Exteriores", "amorim", "exteriores", "", None, "2010-12-31", "alta"),
 ("Desenvolvimento Agrário", "rossetto", "agrario", "PT", None, None, "alta"),
 ("Desenvolvimento Agrário", "cassel", "agrario", "PT", "2006-03-31", "2010-12-31", "alta"),
 ("Desenvolvimento Social e Combate à Fome", "patrus", "social e combate", "PT", None, None, "alta"),
 ("Desenvolvimento Social e Combate à Fome", "marcia helena", "social e combate", "PT", None, "2010-12-31", "alta"),
 ("Desenvolvimento, Indústria e Comércio Exterior", "furlan", "industria", "", None, None, "alta"),
 ("Desenvolvimento, Indústria e Comércio Exterior", "miguel joao jorge", "industria", "", None, "2010-12-31", "alta"),
 ("Esporte", "agnelo", "esporte", "PCdoB", "2003-01-01", "2006-03-31", "alta"),
 ("Esporte", "orlando silva", "esporte", "PCdoB", "2006-03-31", "2010-12-31", "alta"),
 ("Meio Ambiente", "marina", "xxx", "PT", "2003-01-01", "2008-05-13", "alta"),
 ("Meio Ambiente", "minc", "ambiente", "PT", None, None, "alta"),
 ("Meio Ambiente", "izabela", "ambiente", "", None, "2010-12-31", "alta"),
 ("Planejamento, Orçamento e Gestão", "mantega", "planejamento", "PT", None, None, "alta"),
 ("Planejamento, Orçamento e Gestão", "paulo bernardo", "planejamento", "PT", "2005-03-22", "2010-12-31", "alta"),
 ("Trabalho e Emprego", "jaques wagner", "trabalho", "PT", None, None, "alta"),
 ("Trabalho e Emprego", "berzoini", "trabalho", "PT", None, None, "alta"),
 ("Trabalho e Emprego", "luiz marinho", "trabalho", "PT", None, None, "alta"),
 ("Trabalho e Emprego", "lupi", "trabalho", "PDT", None, "2010-12-31", "alta"),
 ("Turismo", "walfrido", "turismo", "PTB", None, None, "alta"),
 ("Turismo", "marta", "turismo", "PT", None, None, "alta"),
 ("Turismo", "barreto filho", "turismo", "PT", None, "2010-12-31", "media"),
 ("Transportes", "anderson adauto", "transportes", "PL", "2003-01-01", "2004-03-15", "alta"),
 ("Transportes", "alfredo.*nascimento", "transportes", "PL", "2004-03-15", "2006-03-31", "alta"),
 ("Transportes", "passos", "transportes", "", "2006-03-31", "2007-03-29", "alta"),
 ("Transportes", "alfredo.*nascimento", "xxx", "PR", "2007-03-29", "2010-03-31", "alta"),
 ("Transportes", "passos", "xxx", "", "2010-03-31", "2010-12-31", "alta"),
 ("Pesca e Aquicultura", "fritsch", "xxx", "PT", "2003-01-01", "2006-03-31", "alta"),
 ("Pesca e Aquicultura", "gregolin", "xxx", "PT", "2006-03-31", "2010-12-31", "alta"),
 # --- órgãos da Presidência com status ministerial (datas de fontes públicas; conferir se usados no detalhe)
 ("Casa Civil", "dirceu", "xxx", "PT", "2003-01-01", "2005-06-21", "alta"),
 ("Casa Civil", "dilma", "xxx", "PT", "2005-06-21", "2010-03-31", "alta"),
 ("Casa Civil", "erenice", "xxx", "PT", "2010-03-31", "2010-09-16", "media"),
 ("Casa Civil", "esteves lima", "xxx", "", "2010-09-16", "2010-12-31", "alta"),
 ("Secretaria-Geral da Presidência", "dulci", "xxx", "PT", "2003-01-01", "2010-12-31", "alta"),
 ("Relações Institucionais", "aldo rebelo", "xxx", "PCdoB", "2004-01-23", "2005-07-20", "alta"),
 ("Relações Institucionais", "jaques wagner", "xxx", "PT", "2005-07-20", "2006-03-31", "alta"),
 ("Relações Institucionais", "tarso genro", "xxx", "PT", "2006-04-03", "2007-03-16", "alta"),
 ("Relações Institucionais", "walfrido", "xxx", "PTB", "2007-03-23", "2007-11-22", "alta"),
 ("Relações Institucionais", "mucio", "xxx", "PTB", "2007-11-27", "2009-09-28", "alta"),
 ("Relações Institucionais", "padilha", "xxx", "PT", "2009-09-28", "2010-12-31", "alta"),
 ("Comunicação Social", "gushiken", "xxx", "PT", "2003-01-01", "2005-07-21", "alta"),
 ("Comunicação Social", "franklin martins", "xxx", "", "2007-03-29", "2010-12-31", "alta"),
 ("Segurança Institucional", "jorge.*felix", "xxx", "", "2003-01-01", "2010-12-31", "alta"),
 ("Advocacia-Geral da União", "alvaro.*ribeiro costa", "xxx", "", "2003-01-01", "2007-03-12", "alta"),
 ("Advocacia-Geral da União", "toffoli", "xxx", "", "2007-03-12", "2009-10-23", "alta"),
 ("Advocacia-Geral da União", "adams", "xxx", "", "2009-10-23", "2010-12-31", "alta"),
 ("Controladoria-Geral da União", "waldir pires", "xxx", "PT", "2003-01-01", "2006-03-31", "alta"),
 ("Controladoria-Geral da União", "jorge hage", "xxx", "", "2006-03-31", "2010-12-31", "alta"),
 ("Banco Central", "meirelles", "xxx", "", "2004-08-16", "2010-12-31", "alta"),
 ("Políticas para as Mulheres", "emilia fernandes", "xxx", "PT", "2003-01-01", "2004-01-29", "alta"),
 ("Políticas para as Mulheres", "nilcea", "xxx", "", "2004-01-29", "2010-12-31", "media"),
 ("Igualdade Racial", "matilde", "xxx", "PT", "2003-03-21", "2008-02-01", "alta"),
 ("Igualdade Racial", "edson santos", "xxx", "PT", "2008-02-20", "2010-03-31", "alta"),
 ("Igualdade Racial", "eloi ferreira", "xxx", "PT", "2010-03-31", "2010-12-31", "media"),
 ("Direitos Humanos", "nilmario", "xxx", "PT", "2003-01-01", "2005-07-21", "alta"),
 ("Direitos Humanos", "vannuchi", "xxx", "PT", "2005-12-21", "2010-12-31", "alta"),
 ("Portos", "pedro brito", "xxx", "", "2007-05-15", "2010-12-31", "media"),
 ("Assuntos Estratégicos", "mangabeira", "xxx", "PRB", "2007-06-19", "2009-06-30", "alta"),
 ("Assuntos Estratégicos", "samuel pinheiro", "xxx", "", "2009-10-20", "2010-12-31", "alta"),
 ("Conselho de Desenvolvimento Econômico e Social", "tarso genro", "xxx", "PT", "2003-01-01", "2004-01-27", "alta"),
 ("Conselho de Desenvolvimento Econômico e Social", "jaques wagner", "xxx", "PT", "2004-01-27", "2005-07-20", "alta"),
]
NOMES = {"roberto rodrigues": "Roberto Rodrigues", "guedes pinto": "Luís Carlos Guedes Pinto", "stephanes": "Reinhold Stephanes", "wagner.*rossi": "Wagner Rossi", "benedita": "Benedita da Silva",
 "graziano": "José Graziano", "amaral": "Roberto Amaral", "eduardo.*campos": "Eduardo Campos", "rezende": "Sérgio Rezende", "gilberto.*gil": "Gilberto Gil", "joao luiz silva ferreira": "Juca Ferreira",
 "viegas": "José Viegas Filho", "jose alencar": "José Alencar", "waldir pires": "Waldir Pires", "jobim": "Nelson Jobim", "cristovam": "Cristovam Buarque", "tarso": "Tarso Genro", "tarso genro": "Tarso Genro",
 "haddad": "Fernando Haddad", "palocci": "Antonio Palocci", "mantega": "Guido Mantega", "ciro": "Ciro Gomes", "pedro brito": "Pedro Brito", "geddel": "Geddel Vieira Lima", "santana filho": "João Santana",
 "thomaz bastos": "Márcio Thomaz Bastos", "teles ferreira barreto": "Luiz Paulo Barreto", "berzoini": "Ricardo Berzoini", "amir": "Amir Lando", "juca": "Romero Jucá", "nelson machado": "Nelson Machado",
 "luiz marinho": "Luiz Marinho", "pimentel": "José Pimentel", "gabas": "Carlos Eduardo Gabas", "humberto": "Humberto Costa", "saraiva felipe": "Saraiva Felipe", "agenor": "Agenor Álvares",
 "temporao": "José Gomes Temporão", "olivio": "Olívio Dutra", "marcio fortes": "Márcio Fortes", "miro": "Miro Teixeira", "eunicio": "Eunício Oliveira", "helio calixto": "Hélio Costa", "filardi": "José Artur Filardi",
 "dilma": "Dilma Rousseff", "rondeau": "Silas Rondeau", "lobao": "Edison Lobão", "zimmermann": "Márcio Zimmermann", "amorim": "Celso Amorim", "rossetto": "Miguel Rossetto", "cassel": "Guilherme Cassel",
 "patrus": "Patrus Ananias", "marcia helena": "Márcia Lopes", "furlan": "Luiz Fernando Furlan", "miguel joao jorge": "Miguel Jorge", "agnelo": "Agnelo Queiroz", "orlando silva": "Orlando Silva",
 "marina": "Marina Silva", "minc": "Carlos Minc", "izabela": "Izabella Teixeira", "paulo bernardo": "Paulo Bernardo", "jaques wagner": "Jaques Wagner", "lupi": "Carlos Lupi", "walfrido": "Walfrido dos Mares Guia",
 "marta": "Marta Suplicy", "barreto filho": "Luiz Barretto", "anderson adauto": "Anderson Adauto", "alfredo.*nascimento": "Alfredo Nascimento", "passos": "Paulo Sérgio Passos", "fritsch": "José Fritsch",
 "gregolin": "Altemir Gregolin", "dirceu": "José Dirceu", "erenice": "Erenice Guerra", "esteves lima": "Carlos Eduardo Esteves Lima", "dulci": "Luiz Dulci", "aldo rebelo": "Aldo Rebelo", "mucio": "José Múcio Monteiro",
 "padilha": "Alexandre Padilha", "gushiken": "Luiz Gushiken", "franklin martins": "Franklin Martins", "jorge.*felix": "Jorge Armando Felix", "alvaro.*ribeiro costa": "Álvaro Ribeiro Costa", "toffoli": "Dias Toffoli",
 "adams": "Luís Inácio Adams", "jorge hage": "Jorge Hage", "meirelles": "Henrique Meirelles", "emilia fernandes": "Emília Fernandes", "nilcea": "Nilcéa Freire", "matilde": "Matilde Ribeiro",
 "edson santos": "Edson Santos", "eloi ferreira": "Eloi Ferreira de Araújo", "nilmario": "Nilmário Miranda", "vannuchi": "Paulo Vannuchi", "mangabeira": "Mangabeira Unger", "samuel pinheiro": "Samuel Pinheiro Guimarães"}
rows = []; sem_data = []
for pasta, rn, rp, part, ini, fim, conf in M:
    x = L[L.n.str.contains(rn, regex=True) & L.m.str.contains(rp, regex=True)]
    a = ini or (x.inicio.min() if len(x) else None)
    f = fim or (x.fim.dropna().max() if len(x) and x.fim.notna().any() else None)
    if not a or not f: sem_data.append((pasta, rn)); continue
    # José Alencar: PL até set/2005, depois PRB (PMR); Ciro: PPS até 2005, depois PSB; Amorim filia-se ao PT em 2009
    rows.append({"governo": "Lula 1-2", "pasta_fonte": pasta, "nome": NOMES.get(rn, rn.title()), "partido": part, "inicio": a, "fim": f,
                 "fonte": "Biblioteca da Presidência (datas) + codificação própria (partido)" if len(x) else "codificação própria (fontes públicas)", "confianca": conf})
print("Lula 1-2:", len(rows), "registros; sem data:", sem_data)
g = pd.concat([w, pd.DataFrame(rows)], ignore_index=True)
# ---------- 3) pasta canônica e tipo
def canon(p):
    s = re.sub(r"&nbsp;|\s+", " ", p).strip()
    s = re.sub(r"^Ministério (Extraordinário )?(da|do|de|das|dos) ", "", s); s = re.sub(r" da Presidência da República$| \(Brasil\)$", "", s)
    return s.strip()
def tipo(p):
    s = sa(p)
    if re.search(r"marinha|exercito|aeronautica|estado maior|casa militar|seguranca institucional", s): return "militar/segurança"
    if re.search(r"banco central|advocacia|controladoria|corregedoria|transparencia|fiscalizacao", s): return "órgão de controle/BC"
    if re.search(r"secretaria|casa civil|gabinete|relacoes institucionais|comunicacao social|conselho|assuntos estrategicos|governo$|secretaria-geral|politicas para as mulheres|igualdade racial|direitos humanos$|portos$|micro e pequena|aviacao civil", s) and not s.startswith("ministerio"): return "Presidência/status ministerial"
    return "ministério"
g["pasta"] = g.pasta_fonte.map(canon); g["tipo"] = g.pasta_fonte.map(tipo)
def mandato(gov, ini):
    if gov == "FHC": return "FHC 1" if ini < "1999-01-01" else "FHC 2"
    if gov == "Lula 1-2": return "Lula 1" if ini < "2007-01-01" else "Lula 2"
    if gov == "Dilma": return "Dilma 1" if ini < "2015-01-01" else "Dilma 2"
    return gov
g["mandato_inicio"] = [mandato(a, b_) for a, b_ in zip(g.governo, g.inicio)]
g = g.drop_duplicates(["governo", "pasta", "nome", "inicio"]).sort_values(["inicio", "pasta"]).reset_index(drop=True)
g[["governo", "mandato_inicio", "pasta", "tipo", "nome", "partido", "inicio", "fim", "confianca", "fonte", "pasta_fonte"]].to_csv(os.path.join(PR, "gabinetes.csv"), index=False)
print("total:", len(g)); print(g.groupby("governo").size().to_dict()); print(g.tipo.value_counts().to_dict())
# ---------- 4) conferência: partidos com pasta em 1º de julho de cada ano
for ano in range(1995, 2027):
    d = f"{ano}-07-01"; x = g[(g.inicio <= d) & ((g.fim == "") | (g.fim > d))]
    ps = sorted(set(x.partido) - {""})
    print(ano, len(x), "pastas |", " ".join(ps), "| sem partido:", round((x.partido == "").mean() * 100), "%")
