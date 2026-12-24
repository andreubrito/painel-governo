"""Confere que o texto que vai para a tela não leva marcação da fonte (HTML, entidades, estilos) nem CPF.

Uso: python testes/conferir_texto.py [--recortes dados/recortes]
Sai com código 1 se achar marcação ou CPF.

Duas conferências:
1. As funções de limpeza, com textos reais das fontes: a descrição de eventos da Câmara (serviço /eventos dos Dados Abertos
   da Câmara, amostra de 01/12/2026) e os nomes e ementas com defeito de gravação (amostra de 24/12/2026).
2. Se a pasta de recortes existir, todos os textos de todos os recortes.
"""
import argparse
import json
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from recortes.discursos import _fala  # noqa: E402
from recortes.gerar import curto, limpo, titulo_evento  # noqa: E402
from recortes.municipios import nome_moradias, nome_urna  # noqa: E402
from tratamento.acoes import escrita, sem_acento  # noqa: E402
from tratamento.modelo import ementa_atual, relatoria  # noqa: E402

CIDADES = {sem_acento(x): x for x in ("Florianópolis", "São Miguel do Oeste", "Petrolina", "Natal", "Saúde")}
acao = lambda s: escrita(s, CIDADES)  # noqa: E731

# Marca de elemento HTML conhecido (a fonte também usa < e > em texto comum, como "<Não Definido>"), entidade ou estilo.
NOMES_HTML = (r"(?:"
              r"blockquote|figcaption|colgroup|datalist|fieldset|noscript|optgroup|progress|template|textarea|address|article|caption|"
              r"details|picture|section|summary|button|canvas|center|dialog|figure|footer|header|hgroup|iframe|legend|object|option|"
              r"output|script|select|source|strike|strong|aside|audio|embed|input|label|meter|param|small|style|table|tbody|tfoot|"
              r"thead|title|track|video|abbr|area|base|body|cite|code|data|font|form|head|html|link|main|mark|menu|meta|ruby|samp|"
              r"span|time|bdi|bdo|col|del|dfn|div|img|ins|kbd|map|nav|pre|sub|sup|var|wbr|br|dd|dl|dt|em|h1|h2|h3|h4|h5|h6|hr|li|ol|"
              r"rp|rt|td|th|tr|tt|ul|a|b|i|p|q|s|u"
              r"|[a-z]+:[a-z0-9]+)")
CPF = re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b")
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

# (função, o que a fonte manda, o que aparece na tela)
DEFEITOS = [
    (ementa_atual, "Dispõe sobre as custas na Justiça Federal.\r\n\r\nNOVA EMENTA: Dispõe sobre as custas judiciais; e revoga a Lei nº 9.289, de 1996.",
     "Dispõe sobre as custas judiciais; e revoga a Lei nº 9.289, de 1996."),
    (ementa_atual, "Altera a Lei nº?8.078, de 1990, e o Decreto?Lei nº 2.848", "Altera a Lei nº 8.078, de 1990, e o Decreto-Lei nº 2.848"),
    (ementa_atual, "dos Cargos em Comissão, das Funções de Con?ança e das Grati?cações", "dos Cargos em Comissão, das Funções de Confiança e das Gratificações"),
    (ementa_atual, "à Febre de Chikungunya e à Febre Zika..", "à Febre de Chikungunya e à Febre Zika."),
    (ementa_atual, "Quem paga a conta? O contribuinte.", "Quem paga a conta? O contribuinte."),
    (ementa_atual, "Dispõe sobre as custas.\r\n\r\nNOVA EMENTA: ", "Dispõe sobre as custas."),
    (ementa_atual, " ", None),
    (ementa_atual, "COMUNICO a prisão de FULANO DE TAL (Deputado Federal pelo Rio de Janeiro, CPF no 123.456.789-09), por mim decretada",
     "COMUNICO a prisão de FULANO DE TAL (Deputado Federal pelo Rio de Janeiro), por mim decretada"),
    (limpo, "O Espírito Santo e Minas Gerais , e dá outras providências..", "O Espírito Santo e Minas Gerais, e dá outras providências."),
    (limpo, "Aprovado o Projeto de Lei nº 3.181, de 2025, ressalvados os destaques . Sim: 210; não: 166 ; total: 376.",
     "Aprovado o Projeto de Lei nº 3.181, de 2025, ressalvados os destaques. Sim: 210; não: 166; total: 376."),
    (limpo, "Proposta de Emenda à Constituição n° 221, de 2019. . Sim: 461; Não: 19;", "Proposta de Emenda à Constituição n° 221, de 2019. Sim: 461; Não: 19;"),
    (ementa_atual, "o art. 17 da Lei Complementar nº 150, de 1º de junho de 2015, , para prever a multa .", "o art. 17 da Lei Complementar nº 150, de 1º de junho de 2015, para prever a multa."),
    (limpo, "Entendo, data maxima venia . . . que foi uma medida... correta.", "Entendo, data maxima venia . . . que foi uma medida... correta."),
    (limpo, "Em razão da extinção da Comissão de Viação e Transportes,, esta proposição fica pendente", "Em razão da extinção da Comissão de Viação e Transportes, esta proposição fica pendente"),
    (nome_urna, "PROF . MARCILENE", "Prof. Marcilene"),
    (lambda s: nome_moradias(s, "Rural"), "Construção de unidades no Município de Barra D?Alcântara ?PI.", "Construção de unidades no Município de Barra D'Alcântara - PI"),
    (lambda s: nome_moradias(s, "Rural"), "Provisão habitacional em Acrelândia?AC", "Provisão habitacional em Acrelândia-AC"),
    (lambda s: nome_moradias(s, "FAR - Compra Assistida"), None, "Compra assistida"),
    (lambda s: nome_moradias(s, "FAR"), "RES, SANTA CRUZ", "Residencial Santa Cruz"),
    (lambda s: nome_moradias(s, "FAR"), "COND RESID NOVA VIDA", "Condomínio Residencial Nova Vida"),
    (lambda s: nome_moradias(s, "FAR"), "RESENDE", "Resende"),
    (nome_urna, "ACM NETO", "ACM Neto"),
    (nome_urna, "DENIS DO SAMU", "Denis do Samu"),
    (nome_urna, "PROF.. RAQUEL ROLL", "Prof. Raquel Roll"),
    # o nome oficial da ação do orçamento, já com acento, com crase, nome próprio, cidade, sigla e rodovia na forma certa
    (acao, "Apoio a implantação do cinturao das águas do ceará", "Apoio à implantação do Cinturão das Águas do Ceará"),
    (acao, "Adequação de trecho rodoviário - florianópolis - são miguel do oeste - na br-282/sc", "Adequação de trecho rodoviário - Florianópolis - São Miguel do Oeste - na BR-282/SC"),
    (acao, "Adequação da travessia urbana de petrolina nas br?s-407/428/pe", "Adequação da travessia urbana de Petrolina nas BRs 407/428/PE"),
    (acao, "Representação judicial e extrajudicial da união e SUAS autarquias e fundações federais", "Representação judicial e extrajudicial da União e suas autarquias e fundações federais"),
    (acao, "Apoio a projetos de infraestrutura turística", "Apoio a projetos de infraestrutura turística"),
    (acao, "Apoiar a implementação de melhorias sanitárias domiciliares", "Apoiar a implementação de melhorias sanitárias domiciliares"),
    (acao, "Infraestrutura no Calha Norte", "Infraestrutura no Calha Norte"),
    (lambda x: relatoria(*x), ("Gustinho Ribeiro ", "REPUBLIC-SE", "PLEN"), "Gustinho Ribeiro (REPUBLICANOS-SE), no Plenário"),
    (lambda x: relatoria(*x), ("Dani Cunha ", "UNIÃO/RJ", "CMO"), "Dani Cunha (UNIÃO-RJ), na CMO"),
    (lambda x: relatoria(*x), ("Aliel Machado", "PV-PR", "PL261424"), "Aliel Machado (PV-PR), na comissão especial"),
    (_fala, "DISCURSO NA ÍNTEGRA (SEM REGISTRO TAQUIGRÁFICO). PK!??lZ [Content_Types].xml ?(????n?0E", None),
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
    for funcao, bruto, esperado in DEFEITOS:
        if funcao(bruto) != esperado:
            falhas += 1
            print(f"ERRO defeito da fonte\n  esperado: {esperado}\n  obtido:   {funcao(bruto)}")
    n = len(CASOS) + len(DEFEITOS)
    print(f"limpeza: {n - falhas} de {n} casos reais conferidos")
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
                        if MARCACAO.search(texto) or CPF.search(texto) or "[Content_Types]" in texto or caminho.endswith(".ementa") and "NOVA EMENTA:" in texto:
                            achados += 1
                            if achados <= 10:
                                print(f"ERRO marcação em {os.path.relpath(os.path.join(pasta, nome), a.recortes)}{caminho}: {texto[:140]}")
        print(f"recortes: {arquivos} arquivos lidos, {achados} textos com marcação, CPF ou defeito da fonte")
        falhas += achados
    else:
        print(f"recortes: pasta {a.recortes} ausente, conferência dos arquivos pulada")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
