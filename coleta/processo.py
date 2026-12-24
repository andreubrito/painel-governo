"""O detalhe de um processo do Senado (/processo/{id}): quem apresentou a proposição e os outros números dela.

A lista de processos não traz nenhum dos dois. No registro da segunda Casa, a autoria é só "Câmara dos Deputados"."""
from .fontes import SENADO_API as API
from .http import json_de

CASAS = ("Câmara dos Deputados", "Senado Federal")


def iniciativa(processo):
    """Quem apresentou a proposição, como a lista de processos escreve: "Senador Paulo Paim (PT/RS)"."""
    nomes = []
    for a in processo.get("autoriaIniciativa") or []:
        cargo = {"DEPUTADO": ("Deputado", "Deputada"), "SENADOR": ("Senador", "Senadora")}.get(a.get("siglaTipo"))
        onde = "/".join(x for x in (a.get("siglaPartido"), a.get("uf")) if x)
        nomes.append(f"{cargo[a.get('sexo') == 'F']} {a.get('autor')}" + (f" ({onde})" if onde else "") if cargo else a.get("autor"))
    return [n for n in nomes if n]


def outros_numeros(processo):
    """Os outros números da mesma proposição: "PLS 284/2012" é também o "PL 2269/2026", número que ganhou ao voltar da Câmara."""
    nums = [f"{x['sigla']} {int(x['numero'])}/{x['ano']}" for x in processo.get("outrosNumeros") or [] if x.get("sigla") and x.get("numero")]
    return list(dict.fromkeys(nums))


def detalhe(ident):
    d = json_de(f"{API}/processo/{ident}")
    return {"iniciativa": iniciativa(d), "outros": outros_numeros(d)}
