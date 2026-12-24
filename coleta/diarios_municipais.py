"""Coletor de quem assina como prefeito nos diários oficiais dos municípios.

Serviços (testados em 22/12/2026):
  www.diariomunicipal.com.br/<associação>/                         diário de cada associação de municípios; o campo urlPdf traz a última edição
  dados.ciga.sc.gov.br/api/3/action/package_show?id=domsc-publicacoes-de-MM-AAAA   dados abertos do diário de Santa Catarina: três arquivos por
                                                                   dia, com o texto de cada ato e o município

O ato assinado é a prova mais forte de quem está no cargo naquele dia, e diz quando a assinatura é de substituto ("prefeito em exercício").
A página das associações só mostra a última edição, por isso as assinaturas se acumulam a cada execução e valem por `DIAS_GUARDA` dias.
Ficam de fora os estados sem edição recente nestes serviços (AC, AP, BA, ES, MA, MS, MT, PI, SE e TO).

O diário traz dados pessoais de muita gente (CPF, endereço). Dele saem só o nome de quem assina, o cargo e a data; o arquivo é apagado.
"""
import datetime as dt
import html
import json
import os
import re
import shutil
import zipfile
from concurrent.futures import ProcessPoolExecutor

from tratamento.nomes import simples

from .http import baixar, baixar_arquivo, em_paralelo, gravar_json, json_de, porque

RAIZ = "https://www.diariomunicipal.com.br"
ASSOCIACOES = {"aam": "AM", "aemerj": "RJ", "agm": "GO", "ama": "AL", "amm-mg": "MG", "amp": "PR", "amr": "RR", "amupe": "PE", "apm": "SP", "aprece": "CE",
               "arom": "RO", "famep": "PA", "famup": "PB", "famurs": "RS", "femurn": "RN", "fgm": "GO"}
CIGA = "https://dados.ciga.sc.gov.br/api/3/action/package_show?id=domsc-publicacoes-de-{mes:02d}-{ano}"
DIAS_SC = int(os.environ.get("PAINEL_DIARIO_SC_DIAS", "20"))     # na primeira execução; depois, só os arquivos novos
DIAS_GUARDA = 120
CARGO = re.compile(r"^PREFEIT[OA]( MUNICIPAL| CONSTITUCIONAL)?( D[EOA]S? .{3,40}?)?( EM EXERCICIO| INTERIN[OA])?( MUNICIPAL)?( EM EXERCICIO| INTERIN[OA])?$")
NAO_E_NOME = re.compile(r"\b(PREFEIT|MUNICIP|SECRETAR|GABINETE|PUBLICAD|CODIGO|DECRET|RESOLV|ESTADO|ART|LEI|CNPJ|CPF|CONTRAT|REGISTRE|PUBLIQUE|CUMPRA|DEZEMBRO|"
                        r"PORTARIA|ASSINAD|COMARCA|LTDA|EIRELI|WWW|OBRAS|DESPESA|ASSESSORIA|PODER|ORCAMENTO|APLICACOES|ASSISTENCIA|SITUACAO|PROCURADOR|"
                        r"CAMARA|FUNDO|EDITAL|CONTRARIO|DISPOSIC|PROVIDENC|PROCESSO|OBJETO|VALOR|VIGENCIA|DATA|ANEXO|TOTAL|RUA|AVENIDA)")


def assinaturas(texto):
    """{(nome, substituto): vezes} das linhas em que o cargo de prefeito vem logo abaixo de um nome de pessoa."""
    linhas = [x for x in (l.strip() for l in texto.splitlines()) if x]
    achadas = {}
    for i, l in enumerate(linhas):
        if not i or len(l) > 80 or "refeit" not in l and "REFEIT" not in l:
            continue
        cargo = simples(l)
        if re.search(r"\d", cargo) or not CARGO.match(cargo):     # com ano, é lista de ex-prefeitos ("Prefeito de Socorro, 2009 a 2012")
            continue
        for j in (1, 2):
            if i < j:
                break
            nome = simples(linhas[i - j])
            if 2 <= len(nome.split()) <= 8 and 8 <= len(nome) <= 60 and not NAO_E_NOME.search(nome) and not re.search(r"\d", nome):
                k = (nome, "EXERCICIO" in cargo or "INTERIN" in cargo)
                achadas[k] = achadas.get(k, 0) + 1
                break
    return achadas


def _ler_pdf(caminho):
    import pypdfium2
    pdf = pypdfium2.PdfDocument(caminho)
    paginas = []
    for i in range(len(pdf)):
        t = pdf[i].get_textpage()
        paginas.append(t.get_text_bounded())
        t.close()
    pdf.close()
    return len(paginas), assinaturas("\n".join(paginas))


def _ler_sc(caminho):
    """{(município, nome, substituto): (última data, vezes, primeira data)} de um arquivo do diário de Santa Catarina."""
    with zipfile.ZipFile(caminho) as z:
        atos = json.loads(z.read(z.namelist()[0]).decode("utf-8")) if z.namelist() else {}
    atos = atos if isinstance(atos, list) else next((v for v in atos.values() if isinstance(v, list)), [])
    achadas = {}
    for x in atos:
        if not re.match(r"(Prefeitura|Munic[ií]pio|Gabinete|Fundo Municipal)", x.get("entidade") or ""):
            continue            # consórcio e associação de prefeitos têm presidente que é prefeito de outra cidade
        t = re.sub(r"(?i)<br[^>]*>|</(p|div|td|tr|li|h\d)>", "\n", re.sub(r"(?s)<(style|script|head)\b.*?</\1>", " ", x.get("texto") or "").replace("\n", " "))
        t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")
        for (nome, subst), vezes in assinaturas(re.sub(r"[ \t]+", " ", t)).items():
            k = (x.get("municipio") or "", nome, subst)
            data = (x.get("data") or "")[:10]
            v = achadas.get(k, ("", 0, ""))
            achadas[k] = (max(v[0], data), v[1] + vezes, min(v[2] or data, data))
    return len(atos), achadas


def _arquivos_sc(hoje, lidos):
    """[(id, endereço)] dos arquivos do diário de Santa Catarina ainda não lidos, dos últimos dias."""
    saida = []
    corte = (hoje - dt.timedelta(days=DIAS_SC)).isoformat()
    for d in sorted({hoje.replace(day=1), (hoje - dt.timedelta(days=DIAS_SC)).replace(day=1)}):
        pacote = json_de(CIGA.format(mes=d.month, ano=d.year), tentativas=3)["result"]
        for r in pacote["resources"]:
            m = re.search(r"_(\d{4})_(\d\d)_(\d\d)_", r["url"])
            if m and "-".join(m.groups()) >= corte and r["id"] not in lidos and not re.search(r"\(0\)", r["name"]):
                saida.append((r["id"], r["url"]))
    return saida


def _edicao(associacao):
    """(data, endereço do PDF) da última edição."""
    pagina = baixar(f"{RAIZ}/{associacao}/", cabecalhos={"Accept": "text/html"}, tentativas=3, tempo=60).decode("utf-8", "replace")
    m = re.search(r'value="([^"]+)"\s+id="urlPdf"', pagina)
    data = m and re.search(r"_(20\d\d-\d\d-\d\d)_", m[1])
    if not data:
        raise ValueError(f"diário {associacao}: a página não traz a última edição")
    return data[1], html.unescape(m[1])


def coletar(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.date.today()
    d = {"edicoes": {}, "assinaturas": []}
    if base_anterior and os.path.exists(os.path.join(base_anterior, "assinaturas.json")):
        with open(os.path.join(base_anterior, "assinaturas.json"), encoding="utf-8") as f:
            d = json.load(f)
    tmp = os.path.join(destino, "_arquivo")
    os.makedirs(tmp, exist_ok=True)

    def baixa(a):
        data, url = _edicao(a)
        if (d["edicoes"].get(a) or [None, None])[1] == url:
            return data, url, None
        arq = os.path.join(tmp, a + ".pdf")
        baixar_arquivo(url, arq, tentativas=3, tempo=40)   # às vezes o servidor para no meio do arquivo
        return data, url, arq

    baixadas = em_paralelo(baixa, ASSOCIACOES, 6)
    erros = {a: r for a, r in baixadas if isinstance(r, Exception)}
    novas = [(a, *r) for a, r in baixadas if not isinstance(r, Exception) and r[2]]
    guarda = {(x["uf"], x["nome"], x["subst"]): x for x in d["assinaturas"] if (hoje - dt.date.fromisoformat(x["data"])).days <= DIAS_GUARDA}
    paginas = atos = 0
    novas.sort(key=lambda n: -os.path.getsize(n[3]))
    with ProcessPoolExecutor(os.cpu_count() or 2) as ex:
        for (a, data, url, arq), futuro in [(n, ex.submit(_ler_pdf, n[3])) for n in novas]:
            try:
                n, achadas = futuro.result()
            except Exception as e:
                erros[a] = e
                log(f"  diários: {a} não pôde ser lido ({type(e).__name__}: {e})")
                continue
            paginas += n
            d["edicoes"][a] = [data, url]
            for (nome, subst), vezes in achadas.items():
                k = (ASSOCIACOES[a], nome, subst)
                v = guarda.get(k)
                if v is None or data >= v["data"]:
                    guarda[k] = {"uf": k[0], "nome": nome, "subst": subst, "data": data, "vezes": vezes, "assoc": a, "primeira": min(data, (v or {}).get("primeira", data))}
    # Santa Catarina: o próprio dado diz o município, então a assinatura já sai ligada a ele
    lidos_sc = d.get("lidos_sc") or []
    try:
        pedidos = _arquivos_sc(hoje, set(lidos_sc))
        def baixa_sc(x):
            arq = os.path.join(tmp, x[0] + ".zip")
            baixar_arquivo(x[1], arq, tentativas=3, tempo=60)
            return arq
        prontos = [(x[0], r) for x, r in em_paralelo(baixa_sc, pedidos, 4) if not isinstance(r, Exception)]
        with ProcessPoolExecutor(os.cpu_count() or 2) as ex:
            for (ident, _), (n, achadas) in zip(prontos, ex.map(_ler_sc, [arq for _, arq in prontos])):
                lidos_sc.append(ident)
                atos += n
                for (municipio, nome, subst), (data, vezes, primeira) in achadas.items():
                    k = ("SC", nome, subst)
                    v = guarda.get(k)
                    primeira = min(primeira, (v or {}).get("primeira", primeira))
                    if v is None or data >= v["data"]:
                        v = guarda[k] = {"uf": "SC", "nome": nome, "subst": subst, "data": data, "vezes": vezes, "assoc": "sc", "municipio": municipio}
                    v["primeira"] = primeira
    except Exception as e:
        erros["sc"] = e
        log(f"  diários: Santa Catarina sem resposta ({type(e).__name__}: {e})")
    d["lidos_sc"] = lidos_sc[-400:]
    shutil.rmtree(tmp, ignore_errors=True)
    if len(erros) > len(ASSOCIACOES) / 2:
        raise RuntimeError(f"diários: {len(erros)} de {len(ASSOCIACOES) + 1} sem resposta ({', '.join(sorted(erros))}); {porque(erros.values())}")
    d["assinaturas"] = sorted(guarda.values(), key=lambda x: (x["uf"], x["nome"], x["subst"]))
    gravar_json(os.path.join(destino, "assinaturas.json"), d)
    recentes = [a for a, (data, _) in d["edicoes"].items() if (hoje - dt.date.fromisoformat(data)).days <= 10]
    resumo = {"associacoes": len(d["edicoes"]), "com_edicao_recente": len(recentes), "paginas_lidas": paginas, "atos_sc": atos, "assinaturas": len(d["assinaturas"]),
              "falhas": sorted(erros), "ultima_edicao": max((x[0] for x in d["edicoes"].values()), default=None), "consultado_em": hoje.isoformat(),
              "avisos": []}
    log(f"  diários municipais: {len(novas)} edições novas, {paginas} páginas e {atos} atos de Santa Catarina; {resumo['assinaturas']} assinaturas de prefeito guardadas; sem resposta: {len(resumo['falhas'])}")
    return resumo
