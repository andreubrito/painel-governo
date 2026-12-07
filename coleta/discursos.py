"""Coletor dos discursos dos parlamentares em exercício (Câmara e Senado).

Grava em dados/base/discursos/:
  camara.json, senado.json   {pid: {"ate": "AAAA-MM-DD", "itens": [...]}}

Cada item guarda só o registro oficial do discurso, sem o texto inteiro:
  k  chave estável (Câmara: C<deputado>-<AAAAMMDDHHMM>, com -2, -3 se houver dois no mesmo minuto;
     Senado: S<CodigoPronunciamento>)
  d  data   h  hora (só Câmara)   t  tipo do uso da palavra   f  fase da sessão (Câmara) ou Casa (Senado)
  r  resumo oficial (sumário da Câmara, TextoResumo do Senado)   i  indexação oficial
  u  texto oficial (Câmara: página do Diário; Senado: página do pronunciamento)   v  vídeo (Câmara)
  a  começo da fala, até 300 caracteres, quando não há sumário (só Câmara: a API traz a transcrição)

A coleta é incremental: com a base anterior, cada parlamentar é consultado a partir de 10 dias antes
do último dia guardado. A primeira coleta (desde o início da legislatura) é longa; ela se espalha por
várias rotinas: passado o orçamento de tempo, os parlamentares que faltam ficam para a próxima e o
dado anterior deles continua valendo.
"""
import datetime as dt
import html
import json
import os
import re
import threading
import time
import urllib.parse

from .camara import _paginado
from .fontes import CAMARA_API, SENADO_API
from .http import FalhaDeColeta, em_paralelo, gravar_json, json_de

FUSO = dt.timezone(dt.timedelta(hours=-3))
INICIO = "2023-02-01"   # início da 57ª legislatura
RECUO_DIAS = 10         # a Câmara e o Senado publicam o discurso com alguns dias de atraso
CABECALHO = re.compile(r"^(?:O SR\.|A SRA\.)[^()]{0,200}\([^()]{0,200}\)\s*[-–—]\s*")


def _ler(caminho):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _comeco(texto, limite=300):
    t = CABECALHO.sub("", re.sub(r"\s+", " ", texto or "").strip(), count=1)
    if len(t) <= limite:
        return t
    corte = t.rfind(" ", 0, limite)
    return t[:corte if corte > limite * 0.6 else limite].rstrip(" ,;:.") + "…"


def _limpo(s, limite=None):
    s = re.sub(r"\s+", " ", html.unescape(s or "")).strip()   # o sumário da Câmara traz &nbsp; e outras entidades
    return (s[:limite].rstrip() + "…") if limite and len(s) > limite else s


def _item_camara(cod, x):
    dh = x.get("dataHoraInicio") or ""
    d, h = dh[:10], dh[11:16]
    it = {"k": f"C{cod}-{d.replace('-', '')}{h.replace(':', '')}", "d": d, "h": h,
          "t": _limpo(x.get("tipoDiscurso")), "f": _limpo((x.get("faseEvento") or {}).get("titulo")),
          "r": _limpo(x.get("sumario")), "i": _limpo(x.get("keywords"), 400), "u": x.get("urlTexto") or "",
          "v": x.get("urlVideo") or "", "a": "" if x.get("sumario") else _comeco(x.get("transcricao"))}
    return {c: v for c, v in it.items() if v}


def _item_senado(x):
    tipo = x.get("TipoUsoPalavra") or {}
    it = {"k": f"S{x.get('CodigoPronunciamento')}", "d": x.get("DataPronunciamento") or "",
          "t": _limpo(tipo.get("Descricao")), "f": _limpo(x.get("NomeCasaPronunciamento")),
          "r": _limpo(x.get("TextoResumo")), "i": _limpo(x.get("Indexacao"), 400), "u": x.get("UrlTexto") or ""}
    return {c: v for c, v in it.items() if v}


def _chaves_unicas(itens):
    """Dois discursos do mesmo deputado no mesmo minuto ganham -2, -3 na ordem da API."""
    vistos = {}
    for it in itens:
        n = vistos.get(it["k"], 0) + 1
        vistos[it["k"]] = n
        if n > 1:
            it["k"] = f"{it['k']}-{n}"
    return itens


def _juntar(anterior, novos, desde):
    """Mantém do dado anterior só o que é de antes da janela consultada agora."""
    velhos = [dict(it, k=re.sub(r"(-\d{12})-\d+$", r"\1", it["k"]))
              for it in (anterior or {}).get("itens", []) if it.get("d", "") < desde]
    todos = sorted(velhos + novos, key=lambda it: (it.get("d", ""), it.get("h", "")))
    return _chaves_unicas(todos) if todos and todos[0]["k"].startswith("C") else todos


def _desde(anterior, inicio):
    ate = (anterior or {}).get("ate")
    if not ate or not (anterior or {}).get("completo"):
        return inicio
    d = dt.date.fromisoformat(ate) - dt.timedelta(days=RECUO_DIAS)
    return max(inicio, d.isoformat())


class _Controle:
    """Orçamento de tempo e corte por falhas seguidas (serviço fora do ar ou bloqueado)."""

    def __init__(self, orcamento, limite_falhas=15):
        self.fim = time.time() + orcamento
        self.limite = limite_falhas
        self.falhas = 0
        self.sucessos = 0
        self.trava = threading.Lock()

    def pode(self):
        with self.trava:
            fora = self.falhas >= self.limite and self.falhas > self.sucessos
        return not fora and time.time() < self.fim

    def marcar(self, ok):
        with self.trava:
            if ok:
                self.sucessos += 1
            else:
                self.falhas += 1


def _coletar_casa(casa, ids, anterior, buscar, hoje, inicio, orcamento, trabalhadores, log):
    """ids: lista de (pid, cod). Devolve (novo dicionário por pid, resumo)."""
    ctl = _Controle(orcamento)
    # Quem nunca foi coletado por inteiro vai primeiro; depois, os mais desatualizados.
    ordem = sorted(ids, key=lambda pc: (bool((anterior.get(pc[0]) or {}).get("completo")), (anterior.get(pc[0]) or {}).get("ate") or ""))

    def um(pc):
        pid, cod = pc
        if not ctl.pode():
            return None
        desde = _desde(anterior.get(pid), inicio)
        try:
            novos = buscar(cod, desde, hoje)
        except Exception:
            ctl.marcar(False)
            raise
        ctl.marcar(True)
        return {"ate": hoje.isoformat(), "completo": True, "itens": _juntar(anterior.get(pid), novos, desde)}

    saida, adiados, falhas = {}, [], []
    for (pid, cod), r in em_paralelo(um, ordem, trabalhadores):
        if isinstance(r, dict):
            saida[pid] = r
            continue
        if isinstance(r, Exception):
            falhas.append(f"{pid}: {r}")
        else:
            adiados.append(pid)
        if anterior.get(pid):   # vale o dado anterior deste parlamentar
            saida[pid] = anterior[pid]
    tentados = len(ids) - len(adiados)
    if tentados and len(falhas) > max(3, 0.05 * tentados):
        raise FalhaDeColeta(f"{casa}: {len(falhas)} de {tentados} parlamentares falharam (primeira: {falhas[0][:200]})")
    if ids and not tentados:
        raise FalhaDeColeta(f"{casa}: nenhum parlamentar consultado dentro do orçamento de tempo")
    n = sum(len(v["itens"]) for v in saida.values())
    pend = sum(1 for pid, _ in ids if not (saida.get(pid) or {}).get("completo"))
    log(f"  discursos {casa}: {n} discursos de {len(saida)} parlamentares; {tentados} consultados, "
        f"{len(falhas)} falhas, {pend} ainda sem a legislatura inteira")
    return saida, {"parlamentares": len(ids), "com_dado": len(saida), "discursos": n, "consultados": tentados,
                   "falhas": falhas[:20], "pendentes": pend}


def _buscar_camara(cod, desde, hoje):
    q = urllib.parse.urlencode({"dataInicio": desde, "dataFim": hoje.isoformat(), "ordenarPor": "dataHoraInicio", "ordem": "ASC"})
    return [_item_camara(cod, x) for x in _paginado(f"{CAMARA_API}/deputados/{cod}/discursos?{q}")]


def _buscar_senado(cod, desde, hoje):
    """O serviço aceita no máximo um ano por consulta."""
    itens = []
    for ano in range(int(desde[:4]), hoje.year + 1):
        i0 = max(desde, f"{ano}-01-01").replace("-", "")
        i1 = min(hoje.isoformat(), f"{ano}-12-31").replace("-", "")
        d = json_de(f"{SENADO_API}/senador/{cod}/discursos?dataInicio={i0}&dataFim={i1}")
        lista = (((d.get("DiscursosParlamentar") or {}).get("Parlamentar") or {}).get("Pronunciamentos") or {}).get("Pronunciamento") or []
        itens += [lista] if isinstance(lista, dict) else lista
        time.sleep(0.15)   # o Senado aceita até 10 consultas por segundo
    return sorted((_item_senado(x) for x in itens), key=lambda it: (it.get("d", ""), it["k"]))


def _testar(url):
    """Uma consulta curta antes de cada Casa: serviço fora do ar ou bloqueado (a Câmara não responde às máquinas da
    Vercel) falha em segundos, em vez de prender a rotina até o prazo."""
    json_de(url, tentativas=2, tempo=25)


def _casa(casa, ids, anterior, buscar, teste, hoje, inicio, orcamento, trabalhadores, log, resumo_anterior):
    """Coleta uma Casa. Se o serviço não responde, vale o dado anterior dessa Casa (com a data dele) e a outra segue."""
    try:
        _testar(teste)
        saida, r = _coletar_casa(casa, ids, anterior, buscar, hoje, inicio, orcamento, trabalhadores, log)
        r["atualizado_em"] = dt.datetime.now(FUSO).isoformat(timespec="seconds")
        return saida, r
    except FalhaDeColeta as e:
        ant = resumo_anterior or {}
        log(f"  discursos {casa}: {e}; " + (f"vale o dado de {ant.get('atualizado_em')}" if anterior else "sem dado anterior"))
        return anterior, {"parlamentares": len(ids), "com_dado": len(anterior), "discursos": sum(len(v.get("itens", [])) for v in anterior.values()),
                          "consultados": 0, "falhas": [], "pendentes": sum(1 for pid, _ in ids if not (anterior.get(pid) or {}).get("completo")),
                          "falhou": str(e)[:300], "atualizado_em": ant.get("atualizado_em") if anterior else None}


def coletar(destino, cfg, hoje=None, log=print, base_camara=None, base_senado=None, base_anterior=None):
    hoje = hoje or dt.date.today()
    c = cfg.get("discursos") or {}
    inicio = c.get("desde") or INICIO
    orcamento = float(os.environ.get("PAINEL_ORCAMENTO_DISCURSOS") or c.get("orcamento_segundos") or 420)
    deps = _ler(os.path.join(base_camara, "deputados_atuais.json")) if base_camara else []
    sens = _ler(os.path.join(base_senado, "senadores.json")) if base_senado else []
    if not deps or not sens:
        raise FalhaDeColeta("sem a lista de deputados ou de senadores em exercício (Câmara ou Senado sem dado validado)")
    ids_c = [(f"camara-{d['id']}", d["id"]) for d in deps]
    ids_s = [(f"senado-{s['IdentificacaoParlamentar']['CodigoParlamentar']}", s["IdentificacaoParlamentar"]["CodigoParlamentar"]) for s in sens]
    ant_c = _ler(os.path.join(base_anterior, "camara.json")) if base_anterior else {}
    ant_s = _ler(os.path.join(base_anterior, "senado.json")) if base_anterior else {}
    col_ant = (_ler(os.path.join(base_anterior, "_coleta.json")) if base_anterior else {}) or {}
    res_ant = {c: dict({"atualizado_em": col_ant.get("atualizado_em")}, **{k: v for k, v in ((col_ant.get("resumo") or {}).get(c) or {}).items() if v})
               for c in ("camara", "senado")}
    t0 = time.time()
    # O Senado é curto (um ano por consulta, só na primeira vez quatro anos); a Câmara fica com o resto do orçamento.
    sen, rs = _casa("senado", ids_s, ant_s, _buscar_senado, f"{SENADO_API}/senador/lista/atual", hoje, inicio, orcamento * 0.35, 4, log,
                    res_ant.get("senado"))
    cam, rc = _casa("camara", ids_c, ant_c, _buscar_camara, f"{CAMARA_API}/deputados?itens=1", hoje, inicio,
                    max(60, orcamento - (time.time() - t0)), 4, log, res_ant.get("camara"))
    if rs.get("falhou") and rc.get("falhou"):
        raise FalhaDeColeta(f"Câmara e Senado sem resposta ({rc['falhou'][:120]}; {rs['falhou'][:120]})")
    os.makedirs(destino, exist_ok=True)
    gravar_json(os.path.join(destino, "camara.json"), cam)
    gravar_json(os.path.join(destino, "senado.json"), sen)
    return {"desde": inicio, "camara": rc, "senado": rs, "discursos": rc["discursos"] + rs["discursos"],
            "pendentes": rc["pendentes"] + rs["pendentes"], "avisos": []}
