"""Coletor do Congresso Nacional (serviços do Senado): MPs, vetos, prazos e sessões conjuntas.

Grava em dados/base/congresso/:
  mpv.json, prazos.json, vetos.json, agenda_cn.json, processos_presidencia.json
"""
import datetime as dt
import os

from .fontes import SENADO_API as API
from .http import em_paralelo, gravar_json, json_de


def _lista(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def coletar(destino, cfg, hoje=None, log=print):
    hoje = hoje or dt.date.today()
    os.makedirs(destino, exist_ok=True)
    p = lambda n: os.path.join(destino, n)
    resumo = {"avisos": []}

    mpv = json_de(f"{API}/processo?sigla=MPV&tramitando=S")
    # recentes também (inclui as que perderam eficácia ou viraram lei nos últimos 30 dias)
    rec = json_de(f"{API}/processo?sigla=MPV&numdias=30")
    vistos = {m["id"] for m in mpv}
    mpv += [m for m in rec if m["id"] not in vistos]
    gravar_json(p("mpv.json"), mpv)

    prazos = json_de(f"{API}/processo/prazo?dataReferencia={hoje}")
    gravar_json(p("prazos.json"), prazos)
    # identificação de cada processo com prazo (o serviço de prazos traz só o idProcesso)
    ids = sorted({x["idProcesso"] for x in prazos if x.get("idProcesso")})
    proc = {}
    for i, r in em_paralelo(lambda i: json_de(f"{API}/processo/{i}"), ids, 8):
        if isinstance(r, Exception):
            continue
        proc[str(i)] = {"identificacao": r.get("identificacao"), "codigoMateria": r.get("codigoMateria"), "situacao": r.get("situacaoAtual"),
                        "ementa": (r.get("conteudo") or {}).get("ementa"), "casaIniciadora": r.get("siglaCasaIniciadora"),
                        "inicial": r.get("identificacaoProcessoInicial")}
    if len(proc) < len(ids) * 0.9:
        resumo["avisos"].append(f"identificação de processos com prazo: {len(proc)} de {len(ids)}")
    gravar_json(p("processos_prazos.json"), proc)

    vet = json_de(f"{API}/materia/vetos/aposrcn")
    vetos = _lista(((vet.get("VetosAposRcnTramitandoCN") or {}).get("Vetos") or {}).get("Veto"))
    gravar_json(p("vetos.json"), vetos)

    ini = hoje - dt.timedelta(days=hoje.weekday() + 7)
    fim = hoje + dt.timedelta(days=60)
    a = json_de(f"{API}/plenario/agenda/cn/{ini:%Y%m%d}/{fim:%Y%m%d}")
    gravar_json(p("agenda_cn.json"), _lista(((a.get("AgendaPlenarioCN") or {}).get("Sessoes") or {}).get("Sessao")))

    pres = json_de(f"{API}/processo?autor=Presid%C3%AAncia%20da%20Rep%C3%BAblica&tramitando=S")
    gravar_json(p("processos_presidencia.json"), pres)

    em_vigor = [m for m in mpv if m.get("tramitando") == "Sim" and "ANTES DA EC 32" not in (m.get("situacaoAtual") or "") and (m.get("situacaoAtual"))]
    resumo.update(mpv_tramitando=len(em_vigor), prazos=len(prazos), vetos=len(vetos), processos_presidencia=len(pres))
    log(f"  congresso: {len(em_vigor)} MPs em tramitação, {len(vetos)} vetos, {len(prazos)} prazos vigentes")
    return resumo
