"""Rotina do painel: coleta → validação → tratamento → recortes.

Uso:
  python pipeline.py                     # coleta tudo e gera os recortes
  python pipeline.py --so-recortes       # só refaz os recortes a partir de dados/base
  python pipeline.py --fontes senado     # coleta só as fontes indicadas
  python pipeline.py --rapida            # rotina rápida dos horários do dia: parte do último dado completo e refaz
                                         # só agenda, pauta, votações recentes, tramitação do dia e prazos, mais
                                         # as fontes que falharam na última leitura

Pastas (fora do git):
  dados/base/<fonte>/    último dado validado de cada fonte (vale o anterior se a coleta falhar)
  dados/novo/<fonte>/    coleta em andamento
  dados/recortes/        recortes publicados pelo site (servidos em /recortes/)
  dados/base/_fotos_*               fotos do TSE (prefeitos, vereadores, governadores e candidatos de 2026) já lidas
  dados/base/_prefeitos_registro/   último prefeito confirmado de cada município e o histórico de trocas
  dados/historico.json   execuções anteriores, para a página de saúde

Para simular a queda de uma fonte: PAINEL_DERRUBAR=senado python pipeline.py
Para ensaiar a rápida sobre uma completa feita antes das 5h (às 3h, por exemplo): PAINEL_HORA_COMPLETA=3 python pipeline.py --rapida

Prazos (para um serviço que para de responder não prender a rotina):
  PAINEL_PRAZO_FONTE   segundos para coletar cada fonte (padrão 600; os repasses e as candidaturas têm 1500, em PRAZO_PROPRIO); passado o prazo, a fonte falha e vale o dado anterior
  PAINEL_CARREIRAS_SEGUNDOS   segundos para os votos das eleições antigas (padrão 900), da mais nova para a mais velha; o que faltar entra na próxima rodada
  PAINEL_PRAZO_TOTAL   segundos para toda a coleta (sem padrão; a montagem da Vercel usa 300); a segunda tentativa
                       só acontece se ainda houver tempo
  PAINEL_TRILHAS       quantas fontes são lidas ao mesmo tempo (padrão 5; com 1, uma depois da outra)
"""
import argparse
import datetime as dt
import json
import multiprocessing
import os
import shutil
import sys
import time
import traceback
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RAIZ)

from coleta import (agendas, cadsuas, camara, carreiras, carta, cauc, congresso, diarios_municipais, digisus, discursos, eleicoes, emendas, empenhos, fontes, governo, historico, http,  # noqa: E402
                    manchetes, mapas, municipios, noticias_prefeitos, orcamento, perfil, prefeitos_tse, programas, publicacoes, senado, sites_prefeituras, supremo, transferencias, tse)
from recortes.prefeitos import guardar_registro  # noqa: E402
from validacao.regras import validar_fonte, validar_recortes  # noqa: E402

FONTES = ["camara", "senado", "congresso", "tse", "discursos", "emendas", "municipios", "perfil", "mapas", "carta", "empenhos", "transferencias", "eleicoes", "historico", "carreiras",
          "bolsa_familia", "mcmv", "mais_medicos", "novo_pac", "cauc", "orcamento", "ministerios", "titulares", "agendas", "viagens", "manchetes", "supremo", "publicacoes",
          # quem está no cargo de prefeito; o leitor de sites vem por último, porque começa por quem as outras não confirmaram
          "prefeitos_tse", "cadsuas", "digisus", "diarios_municipais", "noticias_prefeitos", "sites_prefeituras"]
# Os repasses vão no fim e com mais tempo: a CGU limita os pedidos, e a primeira leitura dos 48 meses leva uns 12 minutos.
# O histórico e as carreiras fecham a fila: são as primeiras leituras mais longas, e o que faltar dos votos antigos das carreiras entra na próxima.
POR_ULTIMO = ("transferencias", "historico", "carreiras", "publicacoes")
ORDEM = [f for f in FONTES if f not in POR_ULTIMO] + list(POR_ULTIMO)
# carreiras: a primeira leitura soma uns 2 GB; depois, só com parlamentar novo. Histórico: 600 MB na primeira leitura; depois, duas vezes por ano.
# Publicações: a primeira leitura percorre o acervo dos portais dos ministérios e abre os arquivos; depois, um ou dois minutos
PRAZO_PROPRIO = {"transferencias": 1500, "historico": 1500, "carreiras": 1500, "publicacoes": 1500}
# Fontes de servidores diferentes são lidas ao mesmo tempo; do mesmo servidor, uma de cada vez, porque quase todos limitam os pedidos por
# endereço. Fonte que não está aqui tem servidor só dela
SERVIDORES = {"camara": "camara", "senado": "senado", "congresso": "senado", "supremo": "senado", "discursos": "camara senado", "manchetes": "camara senado", "carreiras": "tse camara", "tse": "tse", "eleicoes": "tse", "historico": "tse", "prefeitos_tse": "tse",
              "municipios": "ibge tse", "perfil": "ibge", "mapas": "ibge", "carta": "ibge", "emendas": "cgu", "empenhos": "cgu", "transferencias": "cgu", "agendas": "cgu", "viagens": "cgu", "bolsa_familia": "mds", "cadsuas": "mds"}
# De quem cada fonte lê o dado. Além de vir depois, ela não pode ler no instante em que o dado da outra é trocado: por isso o Congresso espera a
# Câmara, que consulta a leitura anterior dele
PRECISA = {"senado": ("camara",), "congresso": ("camara",), "discursos": ("camara", "senado"), "carreiras": ("camara", "senado", "eleicoes"), "cadsuas": ("municipios",), "digisus": ("municipios",),
           "sites_prefeituras": ("municipios", "prefeitos_tse", "cadsuas", "digisus", "diarios_municipais", "noticias_prefeitos")}
# Mudam uma vez por dia, por semana ou por mês: só a rotina completa consulta
SO_NA_COMPLETA = ("tse", "discursos", "municipios", "perfil", "mapas", "carta", "transferencias", "eleicoes", "historico", "carreiras", "bolsa_familia", "mcmv", "mais_medicos", "novo_pac",
                 "ministerios", "agendas", "viagens", "supremo", "publicacoes", "prefeitos_tse", "cadsuas", "digisus", "diarios_municipais", "noticias_prefeitos", "sites_prefeituras")
# Coletores com a mesma chamada: coletar(destino, cfg, hoje, log, base_anterior). Emendas, empenhos, CAUC e orçamento entram também nas
# rotinas rápidas, porque só baixam quando a fonte trocou o arquivo; o do CAUC sai por volta das 8h, e o do orçamento, das 9h30, depois da
# completa. Os titulares dos ministérios entram para a troca de ministro aparecer no mesmo dia: são quatro segundos de leitura. As manchetes
# entram porque os canais guardam poucas notícias: a cada leitura vem só o que saiu desde a anterior.
SIMPLES = {"congresso": congresso.coletar, "emendas": emendas.coletar, "empenhos": empenhos.coletar, "municipios": municipios.coletar, "perfil": perfil.coletar,
           "mapas": mapas.coletar, "carta": carta.coletar,
           "transferencias": transferencias.coletar, "eleicoes": eleicoes.coletar, "historico": historico.coletar, "carreiras": carreiras.coletar, "bolsa_familia": programas.bolsa_familia,
           "mcmv": programas.mcmv, "mais_medicos": programas.mais_medicos, "novo_pac": programas.novo_pac, "cauc": cauc.coletar,
           "orcamento": orcamento.coletar, "ministerios": governo.ministerios, "titulares": governo.titulares, "agendas": agendas.agendas, "viagens": agendas.viagens,
           "manchetes": manchetes.coletar, "supremo": supremo.coletar, "publicacoes": publicacoes.coletar,
           "prefeitos_tse": prefeitos_tse.coletar, "cadsuas": cadsuas.coletar, "digisus": digisus.coletar, "diarios_municipais": diarios_municipais.coletar,
           "noticias_prefeitos": noticias_prefeitos.coletar, "sites_prefeituras": sites_prefeituras.coletar}
FUSO = dt.timezone(dt.timedelta(hours=-3))


def agora():
    return dt.datetime.now(FUSO).isoformat(timespec="seconds")


def ler_json(caminho, padrao=None):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return padrao


def gravar_json(caminho, obj):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(caminho + ".tmp", caminho)


# Fontes com coleta rápida. O Congresso é leve e sai inteiro também nos horários do dia; o TSE não muda.
RAPIDAS = ("camara", "senado")
# A rápida parte da completa da manhã. Se não houve completa desde as 5h (a Câmara refaz os arquivos anuais até
# ~4h10), a rotina da manhã falhou, atrasou ou não foi disparada, e a fonte é coletada inteira. Os testes rodam a
# qualquer hora e mudam o corte para a hora da completa que acabaram de fazer.
HORA_COMPLETA = int(os.environ.get("PAINEL_HORA_COMPLETA", "5"))


def completa_em_dia(atualizado_em, momento=None):
    """True se a última coleta completa é posterior às últimas 5h da manhã em Brasília."""
    momento = momento or dt.datetime.now(FUSO)
    corte = momento.replace(hour=HORA_COMPLETA, minute=0, second=0, microsecond=0)
    if momento < corte:
        corte -= dt.timedelta(days=1)
    try:
        return dt.datetime.fromisoformat(atualizado_em) >= corte
    except (TypeError, ValueError):
        return False


def ultima_leitura(hist, fonte):
    """O resultado da última vez que a rotina leu esta fonte. A rápida não passa por todas, e a falha da manhã tem de continuar à vista."""
    for h in reversed(hist):
        if fonte in h["fontes"]:
            return h["fontes"][fonte] | {"fim": h["fim"]}
    return {}


def fontes_da_vez(pedidas, rapida, hist):
    """As fontes desta execução. A rápida deixa de fora as que mudam uma vez por dia ou menos, salvo a que falhou na última
    leitura: essa é tentada de novo, no fim, para não tomar o tempo das outras."""
    lista = [f for f in ORDEM if f in pedidas]
    if not rapida:
        return lista
    return [f for f in lista if f not in SO_NA_COMPLETA] + [f for f in lista if f in SO_NA_COMPLETA and ultima_leitura(hist, f).get("ok") is False]


def coletar_fonte(fonte, dados, cfg, hoje, log, prazo=None, rapida=False):
    base = os.path.join(dados, "base", fonte)
    novo = os.path.join(dados, "novo", fonte)
    shutil.rmtree(novo, ignore_errors=True)
    anterior = ler_json(os.path.join(base, "_coleta.json"), {})
    # A coleta rápida só faz sentido sobre a completa da manhã; sem ela, a fonte é coletada inteira.
    pedida = rapida and fonte in RAPIDAS
    rapida = pedida and bool(anterior.get("ok")) and completa_em_dia(anterior.get("atualizado_em"))
    if pedida and not rapida:
        log(f"  {fonte}: sem coleta completa desde as {HORA_COMPLETA}h (última: {anterior.get('atualizado_em') or 'nenhuma'}); coleta inteira")
    reg = {"fonte": fonte, "inicio": agora(), "ok": False, "regras": [], "mensagem": None, "modo": "rapida" if rapida else "completa"}
    t0 = time.time()
    try:
        if fonte in (os.environ.get("PAINEL_DERRUBAR") or "").split(","):
            raise RuntimeError("queda simulada (PAINEL_DERRUBAR)")
        if prazo is not None and prazo < 60:
            raise RuntimeError("sem tempo para coletar nesta execução")
        http.definir_prazo(prazo)
        if rapida and fonte == "camara":
            resumo = camara.coletar_rapida(novo, cfg, base, anterior.get("resumo"), hoje, log)
        elif rapida and fonte == "senado":
            resumo = senado.coletar_rapida(novo, cfg, base, anterior.get("resumo"), hoje, log, base_camara=os.path.join(dados, "base", "camara"))
        elif fonte == "camara":
            resumo = camara.coletar(novo, cfg, hoje, log, base_anterior=base)
        elif fonte == "senado":
            resumo = senado.coletar(novo, cfg, hoje, log, base_camara=os.path.join(dados, "base", "camara"), base_anterior=base)
        elif fonte in SIMPLES:
            resumo = SIMPLES[fonte](novo, cfg, hoje, log, base_anterior=base)
        elif fonte == "discursos":
            resumo = discursos.coletar(novo, cfg, hoje, log, base_camara=os.path.join(dados, "base", "camara"),
                                       base_senado=os.path.join(dados, "base", "senado"), base_anterior=base)
        else:
            resumo = tse.coletar(novo, cfg, hoje, log)
        if http.prazo_esgotado():  # parte das requisições não saiu: o dado está incompleto
            raise RuntimeError(f"prazo de {round(prazo)} s esgotado antes do fim da coleta")
        reg["resumo"] = resumo
        reg["regras"] = validar_fonte(fonte, novo, resumo, anterior.get("resumo"), hoje)
        erros = [m for n, m in reg["regras"] if n == "erro"]
        if erros:
            raise RuntimeError("validação: " + "; ".join(erros))
        reg["ok"] = True
        reg["fim"] = agora()
        reg["segundos"] = round(time.time() - t0)
        if rapida:   # a data da coleta completa continua valendo para o que a rápida não refaz
            datas = {"atualizado_em": anterior["atualizado_em"], "rapida_em": reg["fim"]}
        else:
            datas = {"atualizado_em": reg["fim"], "rapida_em": None}
        gravar_json(os.path.join(novo, "_coleta.json"), reg | datas)
        shutil.rmtree(base, ignore_errors=True)
        os.makedirs(os.path.dirname(base), exist_ok=True)
        os.replace(novo, base)
        log(f"✓ {fonte}: coletado e validado em {reg['segundos']} s" + (" (coleta rápida)" if rapida else ""))
    except Exception as e:
        mensagem = f"{type(e).__name__}: {e}"
        if http.prazo_esgotado() and "esgotado antes do fim" not in mensagem:
            mensagem = f"prazo de {round(prazo)} s esgotado antes do fim da coleta ({mensagem})"
        falhou(reg, mensagem, anterior, novo, t0, log)
        if os.environ.get("PAINEL_DEBUG"):
            traceback.print_exc()
    finally:
        http.definir_prazo(None)
    return reg


def falhou(reg, mensagem, anterior, novo, t0, log):
    """Registra a falha da fonte: vale o dado anterior, e o que foi lido pela metade sai do disco."""
    reg |= {"ok": False, "fim": agora(), "segundos": round(time.time() - t0), "mensagem": mensagem, "vale_anterior": bool(anterior.get("ok")),
            "anterior_em": anterior.get("atualizado_em"), "anterior_rapida_em": anterior.get("rapida_em")}
    log(f"✗ {reg['fonte']}: {mensagem}" + (f" — vale o dado de {anterior.get('atualizado_em')}" if anterior.get("ok") else " — sem dado anterior")
        + (f", com atualização rápida em {anterior['rapida_em']}" if anterior.get("ok") and anterior.get("rapida_em") else ""))
    shutil.rmtree(novo, ignore_errors=True)
    return reg


def registrar(s):
    sys.stdout.write(s + "\n")      # a linha inteira numa escrita só: várias fontes escrevem ao mesmo tempo
    sys.stdout.flush()


FOLGA = 120     # segundos além do prazo da fonte: o próprio coletor para de pedir no prazo, e o resto é para tratar e conferir o que leu


def _num_processo(canal, *args):
    canal.send(coletar_fonte(*args))


def coletar_num_processo(fonte, dados, cfg, hoje, prazo, rapida):
    """`coletar_fonte` num processo só dela: o prazo e a memória não se misturam com os das outras, e uma que trava ou cai não leva as demais."""
    t0, ctx = time.time(), multiprocessing.get_context("spawn")
    meu, dele = ctx.Pipe(duplex=False)
    p = ctx.Process(target=_num_processo, args=(dele, fonte, dados, cfg, hoje, registrar, prazo, rapida))
    p.start()
    dele.close()
    reg = None
    try:
        terminou = meu.poll(max(prazo, 0) + FOLGA)
        reg = meu.recv() if terminou else None
    except EOFError:      # o processo acabou sem mandar o resultado
        pass
    p.join(10 if terminou else 0)
    if p.is_alive():
        p.kill()
        p.join()
    meu.close()
    if reg:
        return reg
    mensagem = f"o processo da leitura caiu (código {p.exitcode})" if terminou else f"a leitura não terminou {round(time.time() - t0)} s depois de começar"
    reg = {"fonte": fonte, "inicio": dt.datetime.fromtimestamp(t0, FUSO).isoformat(timespec="seconds"), "regras": [], "modo": "rapida" if rapida and fonte in RAPIDAS else "completa"}
    return falhou(reg, mensagem, ler_json(os.path.join(dados, "base", fonte, "_coleta.json"), {}), os.path.join(dados, "novo", fonte), t0, registrar)


def ao_mesmo_tempo(lista, ler, trilhas):
    """{fonte: ler(fonte)}, com até `trilhas` leituras de uma vez. Cada fonte espera as de que precisa (PRECISA) e a que estiver no servidor dela
    (SERVIDORES); no resto, vale a ordem da lista."""
    servidores = lambda f: set(SERVIDORES.get(f, f).split())
    espera, correndo, saida = list(lista), {}, {}
    with ThreadPoolExecutor(trilhas) as ex:
        while espera or correndo:
            for f in list(espera):
                andando = correndo.values()
                if len(correndo) < trilhas and not any(g in espera or g in andando for g in PRECISA.get(f, ())) and not any(servidores(f) & servidores(g) for g in andando):
                    espera.remove(f)
                    correndo[ex.submit(ler, f)] = f
            for tarefa in wait(correndo, return_when=FIRST_COMPLETED).done:
                saida[correndo.pop(tarefa)] = tarefa.result()
    return {f: saida[f] for f in lista}


def gerar_recortes(dados, cfg, hoje, log):
    from recortes.gerar import Recortes, gravar
    from tratamento.modelo import Modelo
    base = os.path.join(dados, "base")
    shutil.rmtree(os.path.join(base, "_satelite"), ignore_errors=True)   # a imagem de satélite saiu do site em 24/12/2026: o que estava guardado só ocupava o cache
    meta = {}
    for f in FONTES:
        c = ler_json(os.path.join(base, f, "_coleta.json"))
        if c:
            # a lista de arquivos baixados só serve ao coletor; meta.json é lido por toda página e fica pequeno
            meta[f] = {"atualizado_em": c.get("atualizado_em"), "rapida_em": c.get("rapida_em"),
                       "resumo": {k: v for k, v in (c.get("resumo") or {}).items() if k not in ("arquivos", "lidos") and not (f == "perfil" and k == "anos")}}
    saida_nova = os.path.join(dados, "recortes_novo")
    shutil.rmtree(saida_nova, ignore_errors=True)
    t0 = time.time()
    m = Modelo(base, cfg, hoje).montar()
    try:   # miniaturas das fotos oficiais, para a dica do nome; uma falha aqui só tira a foto da dica
        from recortes.fotos import atualizar as fotos_atualizar
        fotos, _ = fotos_atualizar(m.parl, dados, saida_nova, hoje, log)
    except Exception as e:
        log(f"  fotos: {type(e).__name__}: {e}; a dica sai sem foto")
        fotos = set()
    cont = Recortes(m, saida_nova, meta, fotos).gerar()
    regras = validar_recortes(saida_nova, cont)
    erros = [x for n, x in regras if n == "erro"]
    log(f"  recortes: {cont} em {round(time.time() - t0)} s")
    if m.sem_ligacao:
        gravar(saida_nova, "sem_ligacao.json", m.sem_ligacao)
    return saida_nova, regras, erros, m


def principal():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dados", default=os.path.join(RAIZ, "dados"))
    ap.add_argument("--fontes", default=",".join(FONTES))
    ap.add_argument("--so-recortes", action="store_true")
    ap.add_argument("--rapida", action="store_true", help="rotina rápida dos horários do dia (Câmara e Senado parciais, Congresso inteiro)")
    ap.add_argument("--hoje")
    a = ap.parse_args()
    with open(os.path.join(RAIZ, "config", "site.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    hoje = dt.date.fromisoformat(a.hoje) if a.hoje else dt.datetime.now(FUSO).date()
    dados = os.path.abspath(a.dados)
    log = registrar
    hist = ler_json(os.path.join(dados, "historico.json"), [])
    execucao = {"inicio": agora(), "fontes": {}, "hoje": hoje.isoformat(), "modo": "recortes" if a.so_recortes else "rapida" if a.rapida else "completa"}
    if not a.so_recortes:
        t_ini = time.time()
        prazo_fonte = float(os.environ.get("PAINEL_PRAZO_FONTE", "600"))
        total = os.environ.get("PAINEL_PRAZO_TOTAL")

        def prazo(f=None):
            da_fonte = max(prazo_fonte, PRAZO_PROPRIO.get(f, 0))
            return da_fonte if not total else min(da_fonte, float(total) - (time.time() - t_ini))

        def ler(f, nota=""):
            log(f"— {f}{nota}")
            return coletar_num_processo(f, dados, cfg, hoje, prazo(f), a.rapida)

        trilhas = max(1, int(os.environ.get("PAINEL_TRILHAS", "5")))
        execucao["fontes"] = ao_mesmo_tempo(fontes_da_vez(a.fontes.split(","), a.rapida, hist),
                                            lambda f: ler(f, " (falhou na última leitura)" if a.rapida and f in SO_NA_COMPLETA else ""), trilhas)
        # Segunda tentativa, um minuto depois, para as fontes que falharam (os serviços às vezes cortam uma resposta)
        repetir = [f for f, r in execucao["fontes"].items() if not r["ok"] and f not in (os.environ.get("PAINEL_DERRUBAR") or "").split(",")]
        espera = int(os.environ.get("PAINEL_ESPERA_REPETICAO", "60"))
        if repetir and prazo() - espera >= 120:
            time.sleep(espera)
            execucao["fontes"] |= ao_mesmo_tempo(repetir, lambda f: ler(f, " (segunda tentativa)"), trilhas)
        elif repetir:
            log(f"  sem tempo para a segunda tentativa ({', '.join(repetir)}); vale o dado anterior")
    try:
        saida_nova, regras, erros, m = gerar_recortes(dados, cfg, hoje, log)
    except Exception as e:  # por exemplo, fonte essencial sem nenhum dado (nem o anterior)
        msg = f"{type(e).__name__}: {e}"
        saida_nova, regras, erros, m = os.path.join(dados, "recortes_novo"), [("erro", msg)], [msg], None
        if os.environ.get("PAINEL_DEBUG"):
            traceback.print_exc()
    execucao["recortes"] = {"ok": not erros, "regras": regras}
    publicado = os.path.join(dados, "recortes")
    if erros:
        log("✗ recortes reprovados: " + "; ".join(erros) + " — vale a versão anterior")
        shutil.rmtree(saida_nova, ignore_errors=True)
    else:
        shutil.rmtree(publicado, ignore_errors=True)
        os.replace(saida_nova, publicado)
        guardar_registro(os.path.join(dados, "base"))
        log("✓ recortes validados e publicados")
    execucao["fim"] = agora()
    hist.append({"inicio": execucao["inicio"], "fim": execucao["fim"], "recortes_ok": not erros, "modo": execucao["modo"],
                 "fontes": {f: {"ok": r["ok"], "mensagem": r["mensagem"], "segundos": r.get("segundos"), "modo": r.get("modo")}
                            for f, r in execucao["fontes"].items()}})
    hist = hist[-90:]
    gravar_json(os.path.join(dados, "historico.json"), hist)
    # saúde e fontes vão junto com os recortes publicados (ou anteriores)
    os.makedirs(publicado, exist_ok=True)
    saude = {"gerado_em": execucao["fim"], "execucao": execucao, "historico": hist, "fontes": {}}
    for f in FONTES:
        c = ler_json(os.path.join(dados, "base", f, "_coleta.json"), {})
        ult = execucao["fontes"].get(f) or ultima_leitura(hist, f)
        uso = ult if ult.get("ok") is False else c or ult   # a falha é da última leitura; o resto, da coleta em uso
        saude["fontes"][f] = {"nome": fontes.FONTES[f]["nome"], "ultimo_sucesso": c.get("atualizado_em"), "rapida_em": c.get("rapida_em"),
                              "modo": uso.get("modo"), "resumo": {k: v for k, v in (c.get("resumo") or {}).items() if k != "arquivos"},
                              "regras": uso.get("regras", c.get("regras")), "ultima_tentativa": uso.get("fim"),
                              "ok": uso.get("ok", False), "mensagem": uso.get("mensagem") if uso else "ainda não foi lida",
                              "vale_anterior": bool(c.get("ok")) if uso is ult else None, "segundos": uso.get("segundos")}
    saude["sem_ligacao"] = m.sem_ligacao[:200] if m else []
    gravar_json(os.path.join(publicado, "saude.json"), saude)
    gravar_json(os.path.join(publicado, "fontes.json"), {"fontes": fontes.FONTES, "testado_em": fontes.TESTADO_EM})
    falhas = [f for f, r in execucao["fontes"].items() if not r["ok"]]
    log(f"fim: {len(execucao['fontes']) - len(falhas)} fontes atualizadas, {len(falhas)} com falha" + (f" ({', '.join(falhas)})" if falhas else ""))
    # Sai com erro só se não houver nada publicável
    return 0 if os.path.exists(os.path.join(publicado, "meta.json")) else 1


if __name__ == "__main__":
    sys.exit(principal())
