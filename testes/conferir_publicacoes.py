"""Confere as regras das publicações dos ministérios que não dependem do portal do dia (tratamento/publicacoes.py e coleta/publicacoes.py), com casos fictícios.

Uso: python testes/conferir_publicacoes.py [--recortes PASTA]
Sai com código 1 se alguma regra der resposta diferente da esperada.

1. O que é publicação e de que tipo; edital, ata, contrato, documento interno e versão em outra língua ficam de fora.
2. A série: as edições de um boletim são uma publicação só, e notas técnicas de assuntos diferentes não se juntam.
3. O título: sai a sobra de nome de arquivo, o que está em maiúsculas passa a minúsculas sem perder a sigla, o nome de arquivo
   com palavras coladas dá lugar ao título da capa, e o título vago ganha o nome da pasta.
4. A data: vale a mais antiga entre a do arquivo e a do portal; o que é anterior a 2023 e o folheto de uma página não entram.
5. O PDF: a capa, as páginas e a data saem do arquivo; página em branco dá lugar à seguinte; o que não é PDF é recusado.
6. Com --recortes, o que foi publicado: a lista geral é a soma das fichas, sem repetir endereço, da mais nova para a mais velha.
"""
import argparse
import io
import json
import os
import sys
import types

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from coleta import pdf, publicacoes as coleta  # noqa: E402
from tratamento.publicacoes import POR_MINISTERIO, Titulos, anos, fora, rotulo, serie, tipo  # noqa: E402

G = "https://www.gov.br/exemplo/pt-br/"
ACENTOS = types.SimpleNamespace(voc={"saude": "saúde", "publica": "pública", "acao": "ação"}, texto=lambda s: s)
ACENTOS.texto = lambda s: " ".join({"saude": "saúde", "Saude": "Saúde", "publica": "pública"}.get(w, w) for w in s.split())


def _pdf_escrito(linhas):
    """Um PDF de uma página com texto: [(corpo da letra, frase), ...]."""
    texto = "".join(f"BT /F1 {n} Tf 40 {760 - 60 * i} Td ({f}) Tj ET\n" for i, (n, f) in enumerate(linhas)).encode("latin-1")
    objetos = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
               b"<< /Length %d >>\nstream\n%s\nendstream" % (len(texto), texto), b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    corpo, onde = b"%PDF-1.4\n", []
    for n, o in enumerate(objetos, 1):
        onde.append(len(corpo))
        corpo += b"%d 0 obj\n%s\nendobj\n" % (n, o)
    fim = len(corpo)
    return corpo + b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % x for x in onde) + b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % fim


def _pdf(*paginas, data=None):
    """Um PDF pequeno: cada página é uma cor, ou None para a página em branco."""
    import pypdfium2 as pdfium
    from PIL import Image, ImageDraw
    imagens = []
    for cor in paginas:
        im = Image.new("RGB", (300, 420), "white")
        if cor:
            ImageDraw.Draw(im).rectangle((40, 40, 260, 300), fill=cor)
        imagens.append(im)
    b = io.BytesIO()
    imagens[0].save(b, "PDF", save_all=True, append_images=imagens[1:], **({"creationDate": data} if data else {}))
    assert pdfium.PdfDocument(b.getvalue())
    return b.getvalue()


def principal(recortes=None):
    erros, feitos = [], 0

    def confere(rotulo, veio, esperado):
        nonlocal feitos
        feitos += 1
        if veio != esperado:
            erros.append(f"{rotulo}: veio {veio!r}, esperado {esperado!r}")

    # 1. o que é publicação
    for titulo, onde, esperado in [
        ("Relatório de Gestão das Águas 2025", "assuntos/aguas/relatorio.pdf", "relatorio"), ("Cartilha do Pescador", "assuntos/x.pdf", "guia"), ("Boletim Epidemiológico vol. 57", "b/boletim-57.pdf", "boletim"),
        ("Nota Técnica nº 12/2026", "notas/nt12.pdf", "nota"), ("Atlas da Violência", "a.pdf", "estudo"), ("Plano Nacional de Cuidados", "p.pdf", "plano"), ("Mulheres na ciência", "centrais-de-conteudo/publicacoes/mulheres-na-ciencia.pdf", "outro"),
        ("Mulheres na ciência", "centrais-de-conteudo/publicacoes/cartilhas/mulheres.pdf", "guia"), ("Mulheres na ciência", "assuntos/noticias/mulheres.pdf", None), ("Edital nº 3/2026", "publicacoes/edital.pdf", None),
        ("Ata da 5ª reunião", "publicacoes/ata.pdf", None), ("Portaria nº 10", "publicacoes/portaria-10.pdf", None), ("Relatório de atividades", "acesso-a-informacao/licitacoes-e-contratos/relatorio.pdf", None),
        ("Boletim de Serviço nº 4", "publicacoes/boletim.pdf", None), ("Estudo Técnico Preliminar", "publicacoes/etp.pdf", None), ("Relatório de auditoria interna", "a/r.pdf", None),
        ("Cartilha do Pescador - inglês", "publicacoes/cartilha-ingles.pdf", None), ("Integrity_Guide_EN_v1.1.pdf", "publicacoes/integrity_guide_en_v1-1.pdf", None), ("Boletim da Safra - ES", "publicacoes/boletim-es.pdf", "boletim"),
        ("The Right to Food and School Meals", "publicacoes/guias/food.pdf", None), ("Derecho a la alimentación y economía solidaria", "publicacoes/guias/derecho.pdf", None), ("Cartilha El Niño 2026", "publicacoes/el-nino.pdf", "guia"),
        ("Lei Maria da Penha: direitos das mulheres", "publicacoes/maria-da-penha.pdf", "outro"), ("Lei nº 11.340/2006", "publicacoes/lei.pdf", None), ("CartilhaDoPescador.pdf", "assuntos/CartilhaDoPescador.pdf", "guia"),
        ("Resultado Preliminar da Análise Curricular", "publicacoes/estudos/r.pdf", None)]:
        confere(f"tipo de “{titulo}” em {onde}", tipo(titulo, G + onde), esperado)

    # 2. a série
    junta = lambda a, b: serie(*a) == serie(*b)
    confere("edições do mesmo boletim, com mês e número", junta(("Boletim Econômico - Março 2026", G + "boletins/2026/mar.pdf"), ("Boletim Econômico nº 14 - dezembro de 2025", G + "boletins/2025/dez.pdf")), True)
    confere("boletins de assuntos diferentes", junta(("Boletim da Safra", G + "b/1.pdf"), ("Boletim do Emprego", G + "b/2.pdf")), False)
    confere("relatórios só com o ano, em pastas diferentes", junta(("Relatório 2025", G + "pesca/r.pdf"), ("Relatório 2025", G + "portos/r.pdf")), False)
    confere("notas técnicas de assuntos diferentes", junta(("Nota Técnica nº 1/2026", G + "nt/1.pdf", "Uso de vacina contra dengue em crianças de quatro a seis anos"), ("Nota Técnica nº 2/2026", G + "nt/2.pdf", "Orientação sobre leitos de terapia intensiva em hospital filantrópico")), False)
    confere("anos escritos no título", anos("Balanço 2023-2025 (versão 20250101)"), [2023, 2025])

    # 3. o título
    t = Titulos(["Plano do SUS para 2026", "O SUS em números", "Saúde da Família no SUS", "Guia de saúde bucal", "Relatório de gestão", "Boletim de gestão do Brasil", "A gestão no Brasil", "O Brasil da gestão"], ACENTOS)
    confere("nome de arquivo sem acento", t.par("guia_de_saude_publica.pdf", "")[0], "Guia de saúde pública")
    confere("título em maiúsculas, com sigla", t.par("RELATÓRIO DE GESTÃO DO SUS", "")[0], "Relatório de gestão do SUS")
    confere("palavras coladas no nome do arquivo se separam", t.par("RelatoriodegestaodoBrasil2026.pdf", "")[0], "Relatorio de gestão do Brasil 2026")
    confere("nome de arquivo com palavras coladas: vale a capa", t.par("SECGuiaconceitualdaSadeBucal.pdf", "", None, ("GUIA DE SAÚDE BUCAL", "SEC_guia.indd"))[0], "Guia de saúde bucal")
    confere("a capa de outro documento não entra no lugar do nome", t.par("CadernodeCampoXyz.pdf", "", None, (None, "Relatório de gestão do Brasil"))[0], "Cadernode Campo Xyz")
    confere("título vago: a capa vai na linha de apoio", t.par("Relatório português", "", None, ("RELATÓRIO DE SAÚDE BUCAL DA FAMÍLIA", None)), ("Relatório", "Relatório de saúde bucal da família"))
    confere("nome de arquivo com link na página do portal: vale o texto do link", t.par("DIGITAL_cartilha_vf.pdf", "", None, None, "Cartilha Papo Reto com Homens")[0], "Cartilha Papo Reto com Homens")
    confere("texto de link que não diz nada não vale", t.par("guia_de_saude_bucal.pdf", "", None, None, "Clique aqui para baixar o documento")[0], "Guia de saúde bucal")
    confere("texto de link que diz menos que o nome não vale", t.par("guia_de_saude_bucal_no_sus.pdf", "", None, None, "Saúde bucal")[0], "Guia de saúde bucal no SUS")
    confere("o texto do link perde o tamanho do arquivo e o convite", [rotulo(x) for x in ("Plano Mestre (PDF, 17,2 MB)", "Guia da Pesca - PDF (4 MB)", "➔ Balanço da Pesca Acesse ➔")], ["Plano Mestre", "Guia da Pesca", "Balanço da Pesca"])
    confere("o portal chama de inventário: não é publicação", [fora("Inventário patrimonial dos bens"), fora("Guia da Pesca Artesanal")], [True, False])
    confere("sobra de versão no meio e no fim do nome", [t.par(x, "")[0] for x in ("Relatório anual do SUS 2024.docx revisado", "Versão final do Guia de saúde bucal", "Guia de saúde bucal defeso eleitoral 2026")], ["Relatório anual do SUS 2024", "Guia de saúde bucal", "Guia de saúde bucal"])
    confere("pasta que é nome de arquivo não vai na linha de apoio", t.par("Cartilha", "", "arquivos-pdz")[1], None)
    confere("papel da corregedoria não é publicação", tipo("Manual de responsabilização", "https://www.gov.br/x/pt-br/orgaos/corregedoria/manuais/manual.pdf"), None)
    confere("letra acentuada que virou sublinhado", t.par("Relat__rio_de_gest__o.pdf", "")[0], "Relatório de gestão")
    confere("título que diz do que trata não é trocado pela capa", t.par("Guia de saúde bucal", "", None, ("Boletim da gestão no Brasil", None))[0], "Guia de saúde bucal")
    confere("título vago ganha a pasta", t.par("Cartilha", "", "Pesca artesanal")[1], "Em “Pesca artesanal”")
    confere("descrição que só repete o título não aparece", t.par("Guia de saúde bucal", "Guia de Saúde Bucal"), ("Guia de saúde bucal", None))
    confere("descrição que diz mais aparece", t.par("Guia de saúde bucal", "Orientações para escolas e postos rurais")[1], "Orientações para escolas e postos rurais")

    # 4. a data e o que entra
    c = [G + "a.pdf", "Boletim", "", "2026-12-20", "boletim"]
    confere("documento velho republicado", coleta.data_do(c, {"d": "2024-05-02"}), "2024-05-02")
    confere("documento sem data no arquivo", coleta.data_do(c, {"d": ""}), "2026-12-20")
    confere("uma página só não é publicação", bool(coleta.serve(c, {"p": 1, "d": "2026-05-02", "t": 9})), False)
    confere("anterior a 2023", bool(coleta.serve(c, {"p": 30, "d": "2021-05-02", "t": 9})), False)
    confere("documento de 2024", bool(coleta.serve(c, {"p": 30, "d": "2024-05-02", "t": 9})), True)

    itens = [[G + "copia.pdf", "Censo", "", "2026-12-20", "estudo"], [G + "censo.pdf", "Censo da Pesca Artesanal", "", "2026-12-19", "estudo"], [G + "outro.pdf", "Censo da Aquicultura Marinha", "", "2026-12-18", "estudo"]]
    lidos = {G + "copia.pdf": {"p": 90, "d": "2026-11-02", "t": 900}, G + "censo.pdf": {"p": 90, "d": "2026-11-02", "t": 900}, G + "outro.pdf": {"p": 90, "d": "2026-11-02", "t": 901}}
    confere("o mesmo arquivo com dois nomes entra uma vez, com o título mais claro", sorted(c[1] for _, c in coleta.escolher(itens, lidos)[0]), ["Censo da Aquicultura Marinha", "Censo da Pesca Artesanal"])

    baixar, coleta.baixar = coleta.baixar, lambda *a, **k: ('<title>Publicações — Ministério do Exemplo</title><a class="x" href="/exemplo/pt-br/p/guia%20um.pdf/@@display-file/file"><img src="x"></a>'
                                                           '<p><a href="guia%20um.pdf/view"><b>Guia da Pesca</b> Artesanal (PDF, 3,2 MB)</a> <a href="dois.pdf">Baixar</a></p>').encode()
    try:
        confere("nome da pasta e texto do link, com endereço relativo", coleta.pagina_da_pasta(G + "p"), ("Publicações", {G + "p/guia um.pdf": "Guia da Pesca Artesanal"}))
    finally:
        coleta.baixar = baixar

    # o portal que cai no meio da leitura: o que já veio fica, e a vez seguinte não salta nada
    acervo, cai, lidas = [[G + f"guia-{n}.pdf", f"Guia da Pesca {n}", "", "2026-12-20"] for n in range(70)], {30}, []

    def pagina(site, n):
        lidas.append(n)
        if n in cai:
            raise coleta.FalhaDeColeta("caiu")
        return acervo[n:n + 15], n + 15 < len(acervo)
    guardada, coleta.PAGINA_DE["rss"] = coleta.PAGINA_DE["rss"], pagina
    try:
        def vez(e):
            try:
                coleta.ler_portal("exemplo", e, coleta.time.time() + 60)
                return "inteira"
            except coleta.FalhaDeColeta:
                return "caiu"
        e = {"versao": "rss"}
        confere("portal cai na terceira página: as duas primeiras ficam", (vez(e), len(e["itens"]), e["em"]), ("caiu", 30, coleta._hoje()))
        cai.clear()
        confere("na vez seguinte, a lista se completa", (vez(e), len(e["itens"]), e["fim"]), ("inteira", 70, True))
        acervo.insert(0, [G + "guia-novo.pdf", "Guia da Pesca novo", "", "2026-12-30"])
        lidas.clear()
        confere("lista completa: só se lê a primeira página, e o novo entra", (vez(e), len(e["itens"]), lidas), ("inteira", 71, [0]))
        e.update(leitura=1, itens=e["itens"][40:], listados=70)
        confere("lista feita pela leitura antiga, que saltava páginas: é relida inteira", (vez(e), len(e["itens"])), ("inteira", 71))
        cai.add(0)
        e = {"versao": "rss"}
        confere("portal que não responde nem à primeira página fica sem data", (vez(e), e["itens"], e.get("em")), ("caiu", [], None))
    finally:
        coleta.PAGINA_DE["rss"] = guardada

    # 5. o PDF, sem rede: o pedido é respondido por um arquivo feito aqui, com e sem trecho
    arquivo, pedidos = {}, []

    def pedir(url, ate, trecho=None, tempo=30, limite=None):
        corpo = arquivo["b"]
        pedidos.append(trecho)
        if trecho and arquivo["trecho"]:
            return corpo[trecho[0]:trecho[1] + 1], len(corpo)
        return corpo, None
    original, bloco, inteiro, pdf._pedir = pdf._pedir, pdf.BLOCO, pdf.INTEIRO, pedir
    try:
        for trecho in (True, False):
            arquivo.update(b=_pdf("#0A6B7E", None, None), trecho=trecho)
            if trecho:
                pdf.BLOCO, pdf.INTEIRO = 512, 600          # arquivo "grande": lido aos pedaços
            r = pdf.primeira_pagina("x")
            confere(f"páginas e largura da capa, {'por trechos' if trecho else 'de uma vez'}", (r["paginas"], r["imagem"].width, r["tamanho"]), (3, pdf.LARGURA, len(arquivo["b"])))
            confere("a capa é a primeira página", r["imagem"].getpixel((140, 150))[0] < 60, True)
            pdf.BLOCO, pdf.INTEIRO = bloco, inteiro
        arquivo.update(b=_pdf(None, "#0A6B7E"))
        confere("primeira página em branco: vale a segunda", pdf.em_branco(pdf.primeira_pagina("x")["imagem"]), False)
        arquivo.update(b=_pdf_escrito([(12, "Presidência da República"), (40, "ATLAS DAS"), (36, "ÁGUAS 2026"), (60, "04"), (14, "Texto de apresentação do atlas")]))
        confere("o título é o que a capa traz em letra grande", pdf.primeira_pagina("x")["capa"], "ATLAS DAS ÁGUAS 2026")
        arquivo.update(b=_pdf_escrito([(12, "Só texto corrido nesta página"), (12, "e mais uma linha dele")]))
        confere("página sem letra grande não tem título", pdf.primeira_pagina("x")["capa"], "")
        arquivo.update(b=b"<html>nada</html>")
        try:
            pdf.primeira_pagina("x")
            confere("página no lugar do PDF", "aceita", "recusada")
        except ValueError:
            feitos += 1
    finally:
        pdf._pedir, pdf.BLOCO, pdf.INTEIRO = original, bloco, inteiro

    # 6. o que foi publicado
    if recortes and os.path.exists(os.path.join(recortes, "governo", "publicacoes.json")):
        ler = lambda n: json.load(open(os.path.join(recortes, "governo", n), encoding="utf-8"))
        g = ler("publicacoes.json")
        por = {s: ler(f"publicacoes/{s}.json") for s in g["pastas"]}
        confere("a lista geral é a soma das fichas", len(g["itens"]), sum(len(x["itens"]) for x in por.values()))
        confere("da mais nova para a mais velha", [x["d"] for x in g["itens"]], sorted((x["d"] for x in g["itens"]), reverse=True))
        confere("endereços repetidos no mesmo ministério", [s for s, x in por.items() if len({i["u"] for i in x["itens"]}) != len(x["itens"])], [])
        confere("ministérios acima do limite", [s for s, x in por.items() if len(x["itens"]) > POR_MINISTERIO], [])
        confere("publicações anteriores a 2023 ou no futuro", [x["t"] for x in g["itens"] if not "2023" <= x["d"][:4] <= "2027"], [])
        confere("ministérios sem publicação e sem o motivo", [s for s, x in por.items() if not x["itens"] and x["portal"] and not x["portal"].get("sit")], [])
        print(f"{len(g['itens'])} publicações de {sum(1 for x in por.values() if x['itens'])} ministérios nos recortes")
    elif recortes:
        print("sem o recorte das publicações: a fonte não veio nesta coleta")

    for e in erros:
        print("ERRO", e)
    print(f"{feitos} conferências, {len(erros)} com erro")
    return 1 if erros else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--recortes")
    sys.exit(principal(ap.parse_args().recortes))
