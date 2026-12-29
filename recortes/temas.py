"""Voto com o governo por tema (pedido do André de 29/12/2026): temas.json.

O tema é o que o Centro de Documentação e Informação da Câmara dá a cada proposição (coleta/camara.py, _temas; tratamento/modelo.py,
_temas). Uma votação leva os temas da proposição que foi a voto e conta em cada um deles. A conta é a do voto com o governo de todo o
site: votos iguais à orientação ÷ votos Sim, Não, Abstenção e Obstrução, nas votações nominais em que o Governo orientou Sim ou Não, com
o partido que cada um tinha no dia.

Grava, por Casa, tema e ano, quantas votações houve, em quantas saiu o que o Governo orientou e quantos votos de cada partido seguiram a
orientação. A aba Por tema (Votações), a ficha do partido e a do parlamentar leem o mesmo arquivo (site/js/paginas/temas.js); o voto de
cada parlamentar por tema sai da fila de votos da ficha dele.
"""
from collections import Counter, defaultdict

from tratamento.modelo import chave_busca, rotulo_prop

# O nome da Câmara é o de um catálogo ("Viação, Transporte e Mobilidade"). Na tela vai uma forma curta; o nome oficial fica no CSV e em Sobre.
# Tema novo na fonte aparece com o nome oficial até ganhar uma linha aqui.
CURTOS = {34: "Administração pública", 35: "Cultura e religião", 37: "Comunicações", 39: "Esporte e lazer", 40: "Economia", 41: "Cidades",
          42: "Direito civil", 43: "Direito penal", 44: "Direitos humanos", 46: "Educação", 48: "Meio ambiente", 51: "Terra e reforma agrária",
          52: "Previdência e assistência", 53: "Processo legislativo", 54: "Energia, água e minérios", 55: "Relações internacionais",
          56: "Saúde", 57: "Defesa e segurança pública", 58: "Trabalho e emprego", 60: "Turismo", 61: "Transporte e mobilidade",
          62: "Ciência e tecnologia", 64: "Agricultura e pecuária", 66: "Indústria e comércio", 67: "Direito do consumidor",
          68: "Direito constitucional", 70: "Finanças e orçamento", 72: "Homenagens e datas", 74: "Política e eleições",
          76: "Direito e Justiça", 85: "Ciências exatas", 86: "Ciências sociais"}
# Com menos votações que isto, um projeto só muda demais a porcentagem do tema: [na legislatura inteira, num ano só]
MINIMO = {"camara": [25, 10], "senado": [8, 5]}
MINIMO_PESSOA = 15      # votos de uma pessoa no tema, na ficha do parlamentar
TODAS, SEM_TEMA = 0, -1


def nomes(m):
    """{código: [nome curto, nome oficial]}, na ordem alfabética do nome curto."""
    return dict(sorted(((c, [CURTOS.get(c, n), n]) for c, n in m.temas.items()), key=lambda x: chave_busca(x[1][0])))


def por_tema(lista):
    """lista = as votações do recorte (recortes/gerar.py, _votacoes), com pp (votos por partido), gv (saiu o que o Governo orientou?) e tm.

    Devolve {casa: {"temas": {tema: {ano: [votações, com resultado conhecido, resultado igual à orientação, {partido: [com o governo,
    total]}]}}, "maior": {tema: {ano, ou "" na legislatura: [chave, rótulo, votações]}}}}. O tema 0 junta todas as votações, e o -1, as
    que não têm tema. maior = o projeto que sozinho responde por um quinto ou mais das votações do tema, a partir de cinco."""
    casas = {}
    for casa in MINIMO:
        temas, projetos = defaultdict(dict), defaultdict(lambda: defaultdict(Counter))
        for v in lista:
            if v["casa"] != casa or not v["pp"]:
                continue
            ano = v["data"][:4]
            for t in [TODAS, *(v["tm"] or [SEM_TEMA])]:
                x = temas[t].setdefault(ano, [0, 0, 0, {}])
                x[0] += 1
                x[1] += v["gv"] is not None
                x[2] += v["gv"] is True
                for part, (a, n) in v["pp"].items():
                    y = x[3].setdefault(part, [0, 0])
                    y[0] += a
                    y[1] += n
                for a in (ano, ""):
                    projetos[t][a][v["prop"]] += 1
        maior = defaultdict(dict)
        for t, anos in projetos.items():
            for ano, cont in anos.items() if t > 0 else ():
                k, q = cont.most_common(1)[0]
                if k and q >= 5 and q >= sum(cont.values()) / 5:
                    maior[t][ano] = [k, rotulo_prop(k), q]
        casas[casa] = {"temas": {t: dict(sorted(temas[t].items())) for t in sorted(temas)}, "maior": maior}
    return casas
