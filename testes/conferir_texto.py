"""Confere que o texto que vai para a tela não leva marcação da fonte (HTML, entidades, estilos).

Uso: python testes/conferir_texto.py [--recortes dados/recortes]
Sai com código 1 se achar marcação.

Duas conferências:
1. As funções de limpeza de recortes/gerar.py, com textos reais da descrição de eventos da Câmara
   (serviço /eventos dos Dados Abertos da Câmara, amostra de 01/12/2026).
2. Se a pasta de recortes existir, todos os textos de todos os recortes.
"""
import argparse
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from recortes.gerar import curto, limpo, titulo_evento  # noqa: E402

# Marca de elemento HTML conhecido (a fonte também usa < e > em texto comum, como "<Não Definido>"), entidade ou estilo.
NOMES_HTML = (r"(?:"
              r"blockquote|figcaption|colgroup|datalist|fieldset|noscript|optgroup|progress|template|textarea|address|article|caption|"
              r"details|picture|section|summary|button|canvas|center|dialog|figure|footer|header|hgroup|iframe|legend|object|option|"
              r"output|script|select|source|strike|strong|aside|audio|embed|input|label|meter|param|small|style|table|tbody|tfoot|"
              r"thead|title|track|video|abbr|area|base|body|cite|code|data|font|form|head|html|link|main|mark|menu|meta|ruby|samp|"
              r"span|time|bdi|bdo|col|del|dfn|div|img|ins|kbd|map|nav|pre|sub|sup|var|wbr|br|dd|dl|dt|em|h1|h2|h3|h4|h5|h6|hr|li|ol|"
              r"rp|rt|td|th|tr|tt|ul|a|b|i|p|q|s|u"
              r"|[a-z]+:[a-z0-9]+)")
MARCACAO = re.compile(rf"</?{NOMES_HTML}(?:\s[^<>]*)?/?>|</?{NOMES_HTML}(?:\s[^<>]*)?$|<!--|&(?:[a-zA-Z]+|#\d+);|font-family|style=\"", re.I)

# (texto como a fonte manda, texto esperado na tela)
CASOS = [
    ("Discussão e votação do Parecer do Relator, Dep. Aureo Ribeiro\r\n <p><strong>Discussão e votação do Parecer do Relator, "
     "Dep. Aureo Ribeiro</strong></p>",
     "Discussão e votação do Parecer do Relator, Dep. Aureo Ribeiro"),
    ("Discussão e votação de propostas legislativas\r\n <p><strong> A</strong> - Indicações de beneficiários para emendas da "
     "comissão à LOA 2026</p>",
     "Discussão e votação de propostas legislativas: A - Indicações de beneficiários para emendas da comissão à LOA 2026"),
    ("Discussão e votação de propostas legislativas\r\n <p><strong>Votação de indicações de beneficiários para emendas da "
     "comissão à LOA</strong></p><p></p><p></p>",
     "Discussão e votação de propostas legislativas: Votação de indicações de beneficiários para emendas da comissão à LOA"),
    ("Acesso de mulheres aos cargos de liderança do sistema de justiça\r\n <p>Participantes Convidadas:</p><p></p><p></p><p>"
     "<strong><span style=\"font-size: 12pt; font-family: Arial, sans-serif; font-weight: normal;\">CÁRMEN LÚCIA ANTUNES ROCHA"
     "</span></strong></p>",
     "Acesso de mulheres aos cargos de liderança do sistema de justiça: Participantes Convidadas: CÁRMEN LÚCIA ANTUNES ROCHA"),
    ("Impactos econômicos <p>·<span style=\"font-family: &quot;Times New Roman&quot;, serif;\"> NILTO", "Impactos econômicos · NILTO"),
    ("Sem marcação nenhuma, só  espaços\r\n a mais", "Sem marcação nenhuma, só espaços: a mais"),
]


def textos(o, caminho=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from textos(v, f"{caminho}.{k}")
    elif isinstance(o, list):
        for v in o:
            yield from textos(v, caminho + "[]")
    elif isinstance(o, str):
        yield caminho, o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recortes", default=os.path.join(RAIZ, "dados", "recortes"))
    a = ap.parse_args()
    falhas = 0
    for bruto, esperado in CASOS:
        obtido = titulo_evento(bruto)
        if obtido != esperado or MARCACAO.search(obtido):
            falhas += 1
            print(f"ERRO limpeza\n  esperado: {esperado}\n  obtido:   {obtido}")
    assert limpo("a &amp; b <b>c</b>") == "a & b c", limpo("a &amp; b <b>c</b>")
    assert curto("x " * 200, 20).endswith("…") and len(curto("x " * 200, 20)) <= 20
    assert limpo("valor < 10 e > 5") == "valor < 10 e > 5", "sinal de menor seguido de espaço não é marcação"
    assert limpo("<Não Definido>") == "<Não Definido>", "texto comum entre < e > fica como a fonte mandou"
    assert limpo("<table><colgroup><col style=\"min-width: 25px;\"></colgroup><tbody><tr><td>Item 1</td></tr></tbody></table>") == "Item 1"
    # despacho real da tramitação do PL 5893/2025 na Câmara, que vem com quebras de linha em HTML
    assert limpo("Apense-se à(ao)  PL 5874/2025.<br/>Proposição Sujeita à Apreciação do Plenário.<br/>Regime de Tramitação: Urgência (Art. 64, CF).") == \
        "Apense-se à(ao) PL 5874/2025. Proposição Sujeita à Apreciação do Plenário. Regime de Tramitação: Urgência (Art. 64, CF)."
    print(f"limpeza: {len(CASOS) - falhas} de {len(CASOS)} casos reais conferidos")
    if os.path.isdir(a.recortes):
        arquivos = achados = 0
        for pasta, _, nomes in os.walk(a.recortes):
            for nome in nomes:
                if not nome.endswith(".json"):
                    continue
                arquivos += 1
                with open(os.path.join(pasta, nome), encoding="utf-8") as f:
                    for caminho, texto in textos(json.load(f)):
                        if caminho.endswith((".url", ".url_api", ".foto", ".pagina", ".documentacao")):
                            continue
                        if MARCACAO.search(texto):
                            achados += 1
                            if achados <= 10:
                                print(f"ERRO marcação em {os.path.relpath(os.path.join(pasta, nome), a.recortes)}{caminho}: {texto[:140]}")
        print(f"recortes: {arquivos} arquivos lidos, {achados} textos com marcação da fonte")
        falhas += achados
    else:
        print(f"recortes: pasta {a.recortes} ausente, conferência dos arquivos pulada")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
