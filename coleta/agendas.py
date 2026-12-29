"""O que os ministros fazem: com que deputados e senadores se reúnem e para onde viajam. São dois arquivos abertos da Controladoria-Geral da
União, em duas fontes, para uma não derrubar a outra.

agendas (e-Agendas; testado em 29/12/2026)
  página: https://www.gov.br/cgu/pt-br/acesso-a-informacao/dados-abertos/arquivos/agenda-de-autoridades
  arquivo: https://dadosabertos-download.cgu.gov.br/dados_e-agendas/dados_e-agendas.zip (215 MB, refeito uma vez por mês; um CSV por mês)
  Traz os compromissos públicos das autoridades federais, com quem participou de cada um. O painel guarda só os dos ministros, e deles só o que
  cita deputado federal ou senador: nome, cargo e órgão de quem é do Congresso. Das outras pessoas não fica nada, e o CPF, que vem mascarado,
  nunca é lido. Do resto dos compromissos fica a conta por mês.

viagens (Portal da Transparência; testado em 29/12/2026)
  página: https://portaldatransparencia.gov.br/download-de-dados/viagens
  arquivo: https://portaldatransparencia.gov.br/download-de-dados/viagens/AAAA (150 MB por ano, refeito toda semana)
  As viagens a serviço pagas pela União. Ministro é quem viaja na função CNE-0001. O CPF não é lido.

Os dois arquivos só são baixados quando mudam, e deles só a parte que mudou. A CGU recusa quem faz uns 30 pedidos em meio minuto: aqui cada
parte é um pedido só, e o arquivo com muitas partes novas vem inteiro.
"""
import datetime as dt
import os
import re
import tempfile
import unicodedata
import zipfile

import duckdb

from .arquivos import BRASILIA, baixar_membro, cabecalho, copiar_anterior, dias_desde, indice_do_zip, ler_portal, reais, resumo_anterior
from .http import FalhaDeColeta, baixar_arquivo, em_paralelo, gravar_json

AGENDAS = "https://dadosabertos-download.cgu.gov.br/dados_e-agendas/dados_e-agendas.zip"
VIAGENS = "https://portaldatransparencia.gov.br/download-de-dados/viagens/{}"
MUITAS = 8                  # com mais partes novas do que isto, o arquivo vem inteiro, num pedido só
MINISTRO = "CNE-0001"       # a função de ministro no cadastro de viagens
DIAS_ANO_FECHADO = 30       # o arquivo de ano que já acabou é conferido uma vez por mês

_CPF = re.compile(r"\s*\((?:CPF|CNPJ):[^)]*\)|[\d*]{3}\.[\d*]{3}\.[\d*]{3}-[\d*]{2}")
_TITULO = re.compile(r"\b(?:deputad[oa]s?|dep|senador(?:a|es|as)?|sen)\b")
# quem trabalha para um parlamentar, quem já foi e quem é de assembleia não é do Congresso
_NAO_E = re.compile(r"estadua|distrita|\bex\b|suplente|assess|chefe|secretari|represent|gabinete|esposa|eleit|coordenad|vereador|candidat|consultor|diretor|assist|"
                    r"jornalist|motorist|parlamento|filh[oa] d")
_ABERTURA = re.compile(r"^(?:Agentes (?:públicos|privados) participantes|Representantes de governo[^:]*):\s*")

SQL_AGENDA = """
    select "ID do registro", "Órgão/Entidade", trim("Nome"), trim("Cargo/Função"), "Tipo de exercício", "Tipo de registro",
           try_strptime("Data de início", '%d-%m-%Y')::date::varchar, "Hora de início", "Forma de realização", "Assunto do Compromisso", "Participantes"
    from read_csv('{}', all_varchar=true, header=true, delim=',', quote='"', escape='"', strict_mode=false, max_line_size=20000000)
    where regexp_matches(strip_accents(lower("Cargo/Função")), '^\\s*ministr') and not regexp_matches(strip_accents(lower("Cargo/Função")), 'classe|conselheir|substitut')"""
RECEBER = ("Reunião", "Audiência")      # evento, viagem e afastamento não são receber alguém


def _plano(s):
    return re.sub(r"\s+", " ", re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFD", s or "")).lower()).strip()


def do_congresso(participantes):
    """[[nome, cargo, órgão]] de quem o registro apresenta como deputado federal ou senador, no nome ou no cargo."""
    out = []
    for g in re.split(r" \|\| | \| ", participantes or ""):
        t = [x.strip() for x in _CPF.sub("", _ABERTURA.sub("", g)).split(" / ")]
        nome, cargo = _plano(t[0]), _plano(t[1] if len(t) > 1 else "")
        if (re.match(r"(?:(?:ex[mc]\w*\.?|sr\.?|sra\.?|senhora?|o|a) +)*(?:deputad|dep\b|senador|sen\b)", nome) and not _NAO_E.search(nome)) or (_TITULO.search(cargo) and not _NAO_E.search(cargo)):
            out.append([t[0], t[1] if len(t) > 1 else "", " / ".join(t[2:])])
    return out


def ler_mes(csv):
    """Um mês do e-Agendas: os compromissos de ministro com alguém do Congresso e, de cada ministro, o primeiro e o último dia no cargo e
    quantas reuniões e audiências teve."""
    con = duckdb.connect()
    con.execute("set threads=2")
    com, ministros = [], {}
    for ident, orgao, nome, cargo, exercicio, tipo, dia, hora, forma, assunto, quem in con.execute(SQL_AGENDA.format(csv.replace("'", "''"))).fetchall():
        if not dia:
            continue
        m = ministros.setdefault((orgao, nome, cargo, exercicio == "Titular"), [dia, dia, 0])
        m[0], m[1] = min(m[0], dia), max(m[1], dia)
        if tipo not in RECEBER:
            continue
        m[2] += 1
        gente, assunto = do_congresso(quem), re.sub(r"\s+", " ", _CPF.sub("", assunto or "")).strip()
        if gente or _TITULO.search(_plano(assunto)):
            com.append({"id": ident, "orgao": orgao, "ministro": nome, "cargo": cargo, "tipo": tipo, "dia": dia, "hora": hora if re.fullmatch(r"\d\d:\d\d", hora or "") else None,
                        "virtual": forma == "Virtual", "assunto": assunto, "gente": gente})
    return {"compromissos": com, "ministros": [[*k, *v] for k, v in sorted(ministros.items())]}


def agendas(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    antes = resumo_anterior(base_anterior)
    modificado, tamanho = cabecalho(AGENDAS)
    if not tamanho:
        raise FalhaDeColeta("a CGU não tem o arquivo do e-Agendas no endereço de sempre")
    if (antes.get("modificado_em"), antes.get("bytes")) == (modificado, tamanho) and copiar_anterior(base_anterior, destino):
        log(f"  agendas: arquivo de {modificado[:10]}, já lido; {antes['compromissos']} compromissos de ministro com o Congresso")
        return antes | {"baixados": 0, "avisos": []}
    indice = {n[:7]: i for n, i in indice_do_zip(AGENDAS, tamanho).items() if re.fullmatch(r"\d{4}-\d\d\.csv", n) and int(n[:4]) >= cfg.get("ano_inicial", 2023)}
    if not indice:
        raise FalhaDeColeta("e-Agendas: o arquivo mudou de formato (nenhum mês dentro dele)")
    velhos, meses = antes.get("arquivos") or {}, {}
    for m, i in indice.items():
        if (velhos.get(m) or {}).get("crc") == i.CRC and copiar_anterior(base_anterior, destino, [f"{m}.json"]):
            meses[m] = velhos[m]
    novos = sorted(set(indice) - set(meses))
    with tempfile.TemporaryDirectory(dir=destino) as tmp:
        inteiro = os.path.join(tmp, "agendas.zip") if len(novos) > MUITAS else None
        if inteiro:
            baixar_arquivo(AGENDAS, inteiro)

        def um(m):
            csv = os.path.join(tmp, f"{m}.csv")
            if inteiro:
                with zipfile.ZipFile(inteiro) as z:
                    z.extract(indice[m].filename, tmp)
            else:
                baixar_membro(AGENDAS, indice[m], csv)
            d = ler_mes(csv)
            os.remove(csv)
            gravar_json(os.path.join(destino, f"{m}.json"), d)
            return {"crc": indice[m].CRC, "com": len(d["compromissos"]), "todos": sum(x[-1] for x in d["ministros"]), "ministros": len({x[1] for x in d["ministros"]})}
        for m, r in em_paralelo(um, novos, 3):
            if isinstance(r, Exception):
                raise r
            meses[m] = r
    ate = max(m for m, x in meses.items() if x["todos"])
    resumo = {"modificado_em": modificado, "bytes": tamanho, "arquivos": dict(sorted(meses.items())), "meses": len(meses), "baixados": len(novos), "ate": ate,
              "compromissos": sum(x["com"] for x in meses.values()), "todos": sum(x["todos"] for x in meses.values()), "ministros_no_ultimo": meses[ate]["ministros"], "avisos": []}
    log(f"  agendas: {resumo['compromissos']} de {resumo['todos']} reuniões e audiências de ministro citam deputado ou senador, de {min(meses)} a {ate} ({len(novos)} meses lidos agora)")
    return resumo


SQL_VIAGEM = f"""
    select "Identificador do processo de viagem", "Número da Proposta (PCDP)", trim("Situação"), "Nome do órgão superior", "Nome órgão solicitante", trim("Nome"),
           try_strptime("Período - Data de início", '%d/%m/%Y')::date::varchar, try_strptime("Período - Data de fim", '%d/%m/%Y')::date::varchar, trim("Destinos"), trim("Motivo"),
           {reais('Valor diárias')}, {reais('Valor passagens')}, {reais('Valor devolução')}, {reais('Valor outros gastos')}
    from src where trim("Função") = '{MINISTRO}'"""
CAMPOS_VIAGEM = ("id", "pcdp", "situacao", "orgao", "solicitante", "nome", "inicio", "fim", "destinos", "motivo", "diarias", "passagens", "devolucao", "outros")


def viagens(destino, cfg, hoje=None, log=print, base_anterior=None):
    os.makedirs(destino, exist_ok=True)
    hoje = hoje or dt.datetime.now(BRASILIA).date()
    velhos, anos = resumo_anterior(base_anterior).get("arquivos") or {}, {}
    baixar = []
    for ano in map(str, range(cfg.get("ano_inicial", 2023), hoje.year + 1)):
        a = velhos.get(ano) or {}
        fechado = int(ano) < hoje.year and hoje >= dt.date(int(ano) + 1, 4, 1)      # até março ainda entra prestação de contas do ano que acabou
        if a and fechado and dias_desde(a.get("conferido_em"), hoje) < DIAS_ANO_FECHADO and copiar_anterior(base_anterior, destino, [f"{ano}.json"]):
            anos[ano] = a
            continue
        modificado, tamanho = cabecalho(VIAGENS.format(ano))
        if not tamanho:
            if ano == str(hoje.year) and hoje.month <= 2:      # o arquivo do ano novo demora a aparecer
                continue
            raise FalhaDeColeta(f"o Portal não tem o arquivo de viagens de {ano}")
        novo = {"modificado_em": modificado, "bytes": tamanho, "conferido_em": hoje.isoformat()}
        if (a.get("modificado_em"), a.get("bytes")) == (modificado, tamanho) and copiar_anterior(base_anterior, destino, [f"{ano}.json"]):
            anos[ano] = a | novo
            continue
        info = next((i for n, i in indice_do_zip(VIAGENS.format(ano), tamanho).items() if n.endswith("_Viagem.csv")), None)
        if not info:
            raise FalhaDeColeta(f"viagens de {ano}: o arquivo mudou de formato")
        if a.get("crc") == info.CRC and copiar_anterior(base_anterior, destino, [f"{ano}.json"]):
            anos[ano] = a | novo
        else:
            baixar.append((ano, info, novo | {"crc": info.CRC}))
    with tempfile.TemporaryDirectory(dir=destino) as tmp:
        for ano, info, novo in baixar:
            csv = baixar_membro(VIAGENS.format(ano), info, os.path.join(tmp, f"{ano}.csv"))
            con = duckdb.connect()
            ler_portal(con, csv)
            lista = [dict(zip(CAMPOS_VIAGEM, x)) for x in con.execute(SQL_VIAGEM).fetchall()]
            con.close()
            os.remove(csv)
            if not lista and ano == str(hoje.year) and hoje.month <= 2:      # o ano novo começa sem viagem de ministro no arquivo
                continue
            if not lista:
                raise FalhaDeColeta(f"viagens de {ano}: nenhuma na função {MINISTRO}")
            gravar_json(os.path.join(destino, f"{ano}.json"), sorted(lista, key=lambda x: (x["inicio"] or "", x["id"] or "")))
            anos[ano] = novo | {"viagens": len(lista), "ate": max((x["inicio"] or "" for x in lista if x["situacao"] == "Realizada"), default="")}
    ultimo = max(anos)
    resumo = {"arquivos": dict(sorted(anos.items())), "baixados": len(baixar), "viagens": sum(a["viagens"] for a in anos.values()), "ate": max(a["ate"] for a in anos.values()), "arquivo_modificado_em": anos[ultimo]["modificado_em"], "avisos": []}
    log(f"  viagens: {resumo['viagens']} de ministros de {min(anos)} a {ultimo}, a última em {resumo['ate']} ({len(baixar)} arquivos lidos agora)")
    return resumo
