"""Recortes: arquivos JSON prontos para cada tela do site.

Lê o Modelo (tratamento/modelo.py) e grava em <saida>/:
  meta.json, busca.json, hoje.json, bancadas.json, comissoes.json, governismo.json,
  votacoes.json, votacao/<id>.json, parlamentares.json, parlamentar/<id>.json,
  partido/<sigla>.json, proposicoes.json, prop/<n>.json, pauta.json, prazos.json
A saúde dos dados (saude.json) e as fontes (fontes.json) são gravadas pelo pipeline.
"""
import datetime as dt
import html
import json
import os
import re
from collections import Counter, defaultdict

from recortes.leitura import (ORDEM_NIVEL, andamento_camara, andamento_senado, estado_evento, fase_da_mp, fora_da_agenda,
                              nome_orgao, prazo_resolvido, sem_repeticao)
from tratamento.modelo import chave_busca, rotulo_prop

FERIADOS_FIXOS = {"01-01", "04-21", "05-01", "09-07", "10-12", "11-02", "11-15", "11-20", "12-25"}
N_FATIAS = 512
TIPOS_PRINCIPAIS = ("PL", "PLP", "PEC", "MPV", "PLN", "PDL", "PLV", "PRC", "PDC")  # proposições são divididas em fatias pelo número (numero % N_FATIAS)


def gravar(saida, nome, obj):
    caminho = os.path.join(saida, nome)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"), default=_padrao)


def _padrao(o):
    if isinstance(o, set):
        return sorted(o)
    if isinstance(o, (dt.date, dt.datetime)):
        return o.isoformat()
    raise TypeError(type(o))


# Só nomes de elemento HTML contam como marcação (e os de editor de texto, como "o:p"): a fonte também usa
# os sinais < e > em texto comum ("<Não Definido>").
_NOMES_HTML = (r"(?:"
               r"blockquote|figcaption|colgroup|datalist|fieldset|noscript|optgroup|progress|template|textarea|address|article|caption|"
               r"details|picture|section|summary|button|canvas|center|dialog|figure|footer|header|hgroup|iframe|legend|object|option|"
               r"output|script|select|source|strike|strong|aside|audio|embed|input|label|meter|param|small|style|table|tbody|tfoot|"
               r"thead|title|track|video|abbr|area|base|body|cite|code|data|font|form|head|html|link|main|mark|menu|meta|ruby|samp|"
               r"span|time|bdi|bdo|col|del|dfn|div|img|ins|kbd|map|nav|pre|sub|sup|var|wbr|br|dd|dl|dt|em|h1|h2|h3|h4|h5|h6|hr|li|ol|"
               r"rp|rt|td|th|tr|tt|ul|a|b|i|p|q|s|u"
               r"|[a-z]+:[a-z0-9]+)")
_FIM_DE_BLOCO = re.compile(r"</(?:p|div|li|h[1-6]|tr|table|ul|ol)\s*>|<br\s*/?>", re.I)
_MARCA = re.compile(rf"<(?:/?{_NOMES_HTML}(?:\s[^<>]*)?/?|!--.*?--)>", re.I | re.S)
_MARCA_CORTADA = re.compile(rf"</?{_NOMES_HTML}(?:[\s…][^<>]*)?$", re.I)


def limpo(s, entre_blocos=" "):
    """Texto corrido a partir do que a fonte manda. Algumas fontes mandam marcação HTML no meio do texto
    (a descrição dos eventos da Câmara, por exemplo): a marcação sai e os parágrafos são unidos por `entre_blocos`."""
    s = s or ""
    if "<" in s:
        s = _MARCA_CORTADA.sub(" ", _MARCA.sub(" ", _FIM_DE_BLOCO.sub("\n", s)))
        partes = s.split("\n")
    else:
        partes = [s]
    if "&" in s:
        partes = [html.unescape(x) for x in partes]
    partes = [x for x in (re.sub(r"\s+", " ", x).strip() for x in partes) if x]
    saida = ""
    for x in partes:
        saida += x if not saida else (" " if saida.endswith(":") else entre_blocos) + x
    return saida


def curto(s, n=160):
    s = limpo(s)
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0] + "…"


def titulo_evento(descricao, n=200):
    """Título de um evento da Câmara. A fonte manda o título na primeira linha e, depois, uma descrição em HTML
    que muitas vezes repete o título: nesse caso vale só a descrição."""
    tit, _, corpo = (descricao or "").replace("\r", "").partition("\n")
    tit, corpo = limpo(tit), limpo(corpo, " · ")
    so_letras = lambda t: re.sub(r"[\W_]+", "", t).lower()
    if corpo and so_letras(tit) and so_letras(tit) in so_letras(corpo)[: len(so_letras(tit)) + 40]:
        tit = ""
    return curto(f"{tit.rstrip('.:; ')}: {corpo}" if tit and corpo else (tit or corpo), n)


def dia_util_anterior(d):
    d -= dt.timedelta(days=1)
    while d.weekday() >= 5 or d.strftime("%m-%d") in FERIADOS_FIXOS:
        d -= dt.timedelta(days=1)
    return d


def segunda(d):
    return d - dt.timedelta(days=d.weekday())


class Recortes:
    def __init__(self, m, saida, fontes_meta):
        self.m, self.saida, self.fontes_meta = m, saida, fontes_meta
        self.hoje = m.hoje
        self.cont = Counter()
        # sigla do órgão da Câmara → nome por extenso (vazio quando a base ainda não tem os nomes: a tela mostra a sigla)
        self.nome_org = {s: n for s, n in ((s, nome_orgao(o)) for s, o in getattr(m, "orgaos_citados", {}).items()) if n}
        self.mpv_por_chave = {x["chave"]: x for x in getattr(m, "mpvs", []) if x.get("chave")}

    def _orgaos(self, siglas):
        """Nomes das siglas pedidas, para ir junto do recorte que as mostra."""
        return {s: self.nome_org[s] for s in sorted({x for x in siglas if x}) if s in self.nome_org}

    def gerar(self):
        m = self.m
        self._indices()
        self._votacoes()
        self._parlamentares()
        self._partidos()
        self._bancadas()
        self._comissoes()
        self._proposicoes()
        self._pauta()
        self._prazos()
        self._hoje()
        self._busca()
        gravar(self.saida, "meta.json", {"gerado_em": dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).isoformat(timespec="minutes"),
                                         "hoje": self.hoje.isoformat(), "fontes": self.fontes_meta, "site": m.cfg,
                                         "contagens": dict(self.cont)})
        return dict(self.cont)

    # ------------------------------------------------------------------ índices auxiliares
    def _indices(self):
        m = self.m
        self.votos_por_parl = defaultdict(list)
        for vid, lst in m.votos.items():
            for pid, voto, part, uf in lst:
                self.votos_por_parl[pid].append((vid, voto, part))
        self.autorias = defaultdict(list)
        self.relatorias = defaultdict(list)
        for k, p in m.props.items():
            for i, a in enumerate(p.get("autores") or []):
                if a.get("pid"):
                    self.autorias[a["pid"]].append((k, i == 0))
            rel = (p.get("camara") or {}).get("relator")
            if rel:
                self.relatorias[rel].append(k)

    def _fonte(self, *fontes, rapida=False):
        """Linha de fonte e data de um bloco.

        rapida=True para os blocos que a rotina rápida dos horários do dia refaz (agenda, pauta, votações recentes,
        tramitação e prazos): vale a data mais nova entre a coleta completa e a rápida. Os demais blocos mostram a
        data da coleta completa, porque a rápida não os toca.
        """
        nomes = {"camara": "Câmara dos Deputados", "senado": "Senado Federal", "congresso": "Congresso Nacional", "tse": "TSE"}
        def data(f):
            m = self.fontes_meta.get(f, {})
            return max([d for d in (m.get("atualizado_em"), m.get("rapida_em") if rapida else None) if d] or [None])
        datas = [data(f) for f in fontes]
        return {"fontes": [nomes[f] for f in fontes], "atualizado_em": min([d for d in datas if d] or [None]) if any(datas) else None,
                "ids": list(fontes)}

    def _rot_vot(self, v):
        if v.get("prop"):
            return rotulo_prop(v["prop"])
        return curto(v.get("descricao"), 60)

    # ------------------------------------------------------------------ votações e governismo
    def _votacoes(self):
        m = self.m
        lista = []
        recentes = (self.hoje - dt.timedelta(days=7)).isoformat()
        deps = [p for p in m.parl.values() if p["casa"] == "camara" and p.get("exercicio")]
        for vid, v in sorted(m.votacoes.items(), key=lambda x: (x[1]["data"] or "", x[1].get("hora") or ""), reverse=True):
            vs = m.votos.get(vid, [])
            if v["casa"] == "camara" and vs and v.get("data"):
                # quem estava em exercício na data e não registrou voto (o arquivo da Câmara traz só os votos registrados)
                votaram = {x[0] for x in vs}
                vs = vs + [(p["id"], "X", _partido_em(p, v["data"]), p.get("uf")) for p in deps
                           if p["id"] not in votaram and m.em_exercicio_em(p["id"], v["data"])]
            og = v.get("orient_gov")
            pp = defaultdict(lambda: [0, 0])
            cont_p = defaultdict(Counter)
            for pid, voto, part, uf in vs:
                cont_p[part][voto] += 1
                if og in ("S", "N") and voto in ("S", "N", "A", "O"):
                    pp[part][0] += voto == og
                    pp[part][1] += 1
            base = sum(x[1] for x in pp.values())
            item = {"id": vid, "casa": v["casa"], "data": v["data"], "hora": v.get("hora"), "prop": v.get("prop"),
                    "rot": self._rot_vot(v), "desc": curto(v.get("descricao"), 220), "ementa": curto(v.get("prop_ementa"), 200),
                    "res": v.get("resultado"), "s": v["placar"]["sim"], "n": v["placar"]["nao"], "o": v["placar"]["outros"],
                    "og": og, "al": v.get("alinhados"), "base": base or None, "gv": v.get("governo_venceu"),
                    "sec": bool(v.get("secreta")), "pp": {k: x for k, x in pp.items()} if og in ("S", "N") else None}
            lista.append(item)
            det = dict(item)
            det.pop("pp", None)
            det.update({"descricao": v.get("descricao"), "ementa_prop": v.get("prop_ementa"), "url": v.get("url"), "url_api": v.get("url_api"),
                        "orientacoes": v.get("orientacoes") or [], "provisoria": v.get("provisoria", False),
                        "votos": [[pid.split("-", 1)[1], voto, part, uf] for pid, voto, part, uf in vs],
                        "por_partido": {k: dict(c) for k, c in sorted(cont_p.items(), key=lambda x: -sum(x[1].values()))},
                        "governismo_partidos": {k: x for k, x in pp.items()} if og in ("S", "N") else None,
                        # a coleta rápida refaz as votações recentes: da Câmara pela API (provisórias) e do Senado dos últimos 7 dias
                        "fonte": self._fonte(v["casa"], rapida=bool(v.get("provisoria")) or (v["casa"] == "senado" and (v.get("data") or "") >= recentes))})
            gravar(self.saida, f"votacao/{vid}.json", det)
        self.lista_votacoes = lista
        gravar(self.saida, "votacoes.json", {"votacoes": lista, "fonte": self._fonte("camara", "senado", rapida=True),
                                             "definicao": DEFINICAO_GOVERNISMO})
        self.cont["votacoes"] = len(lista)
        # governismo por partido, ano e Casa
        gp = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0, 0])))
        for it in lista:
            if not it["pp"]:
                continue
            for part, (a, n) in it["pp"].items():
                x = gp[it["casa"]][part][(it["data"] or "")[:4]]
                x[0] += a
                x[1] += n
        self.gov_partidos = {casa: {part: {ano: {"al": a, "n": n, "taxa": round(100 * a / n, 1) if n else None} for ano, (a, n) in sorted(anos.items())}
                                    for part, anos in d.items()} for casa, d in gp.items()}
        gravar(self.saida, "governismo.json", {"partidos": self.gov_partidos, "definicao": DEFINICAO_GOVERNISMO, "fonte": self._fonte("camara", "senado", rapida=True)})

    # ------------------------------------------------------------------ parlamentares
    def _parlamentares(self):
        m = self.m
        idx = []
        for pid, p in m.parl.items():
            g = p.get("governismo") or {}
            idx.append({"id": pid, "nome": p["nome"], "partido": p["partido"], "uf": p.get("uf"), "casa": p["casa"],
                        "ex": bool(p.get("em_exercicio")), "gov": g.get("taxa"), "nv": g.get("votos"), "foto": p.get("foto")})
            votos = []
            for vid, voto, part in sorted(self.votos_por_parl.get(pid, []), key=lambda x: (m.votacoes[x[0]]["data"] or "", m.votacoes[x[0]].get("hora") or ""), reverse=True)[:40]:
                v = m.votacoes[vid]
                votos.append({"id": vid, "data": v["data"], "rot": self._rot_vot(v), "prop": v.get("prop"), "desc": curto(v.get("descricao"), 110),
                              "voto": voto, "og": v.get("orient_gov"), "res": v.get("resultado"), "partido": part})
            aut = []
            for k, primeiro in sorted(self.autorias.get(pid, []), key=lambda x: m.props[x[0]].get("apresentacao") or "", reverse=True)[:80]:
                pr = m.props[k]
                aut.append({"chave": k, "ementa": curto(pr.get("ementa"), 180), "data": pr.get("apresentacao"), "primeiro": primeiro,
                            "situacao": (pr.get("camara") or {}).get("situacao") or (pr.get("senado") or {}).get("situacao")})
            if p["casa"] == "senado":
                for x in (m.autorias_senado.get(p["cod"]) if hasattr(m, "autorias_senado") else []) or []:
                    mm = re.match(r"(\w+) (\d+)/(\d{4})", x.get("identificacao") or "")
                    if not mm:
                        continue
                    k = f"{mm.group(1)}-{int(mm.group(2))}-{mm.group(3)}"
                    aut.append({"chave": k, "ementa": curto(x.get("ementa"), 180), "data": x.get("dataApresentacao"),
                                "primeiro": (x.get("autoria") or "").replace("Senadora ", "Senador ").startswith(f"Senador {p['nome']}"),
                                "situacao": x.get("situacaoAtual"), "senado_url": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{x['codigoMateria']}" if x.get("codigoMateria") else None,
                                "existe": k in m.props})
                aut.sort(key=lambda a: a.get("data") or "", reverse=True)
                aut = aut[:80]
            rel = [{"chave": k, "ementa": curto(m.props[k].get("ementa"), 160), "situacao": (m.props[k].get("camara") or {}).get("situacao"),
                    "orgao": (m.props[k].get("camara") or {}).get("orgao"),
                    "orgao_nome": self.nome_org.get((m.props[k].get("camara") or {}).get("orgao"))} for k in self.relatorias.get(pid, [])][:40]
            ficha = dict(p)
            ficha.update({"votos": votos, "autorias": aut, "n_autorias": len(self.autorias.get(pid, [])) if p["casa"] == "camara" else len(aut),
                          "relatorias": rel, "fonte": self._fonte(p["casa"]) if p["casa"] else None,
                          "governismo_partido": self._gov_partido(p["casa"], p["partido"])})
            gravar(self.saida, f"parlamentar/{pid}.json", ficha)
        idx.sort(key=lambda x: chave_busca(x["nome"]))
        gravar(self.saida, "parlamentares.json", {"parlamentares": idx, "fonte": self._fonte("camara", "senado")})
        self.cont["parlamentares"] = len(idx)

    def _gov_partido(self, casa, part):
        d = (self.gov_partidos.get(casa) or {}).get(part) or {}
        a = sum(x["al"] for x in d.values())
        n = sum(x["n"] for x in d.values())
        return {"taxa": round(100 * a / n, 1) if n else None, "al": a, "n": n}

    # ------------------------------------------------------------------ partidos
    def _partidos(self):
        m = self.m
        siglas = set(m.partidos) | {p["partido"] for p in m.parl.values() if p.get("em_exercicio")}
        self.fichas_partidos = {}
        desde = (self.hoje - dt.timedelta(days=365)).isoformat()
        for s in sorted(siglas):
            info = m.partidos.get(s, {"sigla": s, "nome": s})
            casas = {}
            for casa in ("camara", "senado"):
                membros = sorted([p for p in m.parl.values() if p["casa"] == casa and p.get("em_exercicio") and p["partido"] == s], key=lambda p: chave_busca(p["nome"]))
                lider = None
                if casa == "camara":
                    lider = (info.get("camara") or {}).get("lider")
                else:
                    lider = next((l["pid"] for l in m.liderancas if l["casa"] == "SF" and l["partido"] == s and l.get("sigla_tipo") == "L"
                                  and (l.get("sigla_unidade") or "") in ("P", "PA", "PART")), None)
                casas[casa] = {"bancada": len(membros), "membros": [{"id": p["id"], "nome": p["nome"], "uf": p.get("uf"),
                                                                     "gov": (p.get("governismo") or {}).get("taxa")} for p in membros],
                               "lider": lider if lider in m.parl else None,
                               "lider_nome": ((m.parl.get(lider) or {}).get("nome") or (info.get("camara") or {}).get("lider_nome")) if lider and casa == "camara" else (m.parl.get(lider) or {}).get("nome") if lider else None,
                               "governismo": self._gov_partido(casa, s), "governismo_ano": (self.gov_partidos.get(casa) or {}).get(s) or {},
                               "bloco": self._bloco(casa, s)}
            # entradas e saídas na legislatura (Câmara, pelo histórico)
            mov = []
            for p in m.parl.values():
                hist = p.get("partidos") or []
                for a, b in zip(hist, hist[1:]):
                    if (a["sigla"] == s or b["sigla"] == s) and a["sigla"] != b["sigla"] and (b.get("desde") or "") >= "2023-02-01":
                        mov.append({"id": p["id"], "nome": p["nome"], "casa": p["casa"], "de": a["sigla"], "para": b["sigla"], "data": b.get("desde")})
            mov.sort(key=lambda x: x["data"] or "", reverse=True)
            props = []
            for k, pr in m.props.items():
                if (pr.get("apresentacao") or "") < desde:
                    continue
                a0 = (pr.get("autores") or [{}])[0]
                if a0.get("partido") and a0.get("partido") == s or (a0.get("pid") and (m.parl.get(a0["pid"]) or {}).get("partido") == s and not a0.get("partido")):
                    props.append({"chave": k, "ementa": curto(pr.get("ementa"), 160), "data": pr.get("apresentacao"), "autor": a0.get("nome"), "pid": a0.get("pid")})
            props.sort(key=lambda x: x["data"] or "", reverse=True)
            n_props = len(props)
            ficha = {"sigla": s, "nome": info.get("nome") or s, "casas": casas, "movimentos": mov[:80], "proposicoes": props[:60], "n_proposicoes": n_props,
                     "eleitos_2027": {"camara": sum(1 for e in getattr(m, "eleitos_camara", []) if _eleito(e) and _p(e["partido"]) == s),
                                      "senado": sum(1 for e in getattr(m, "eleitos_senado", []) if _p(e["partido"]) == s)},
                     "logo": (info.get("camara") or {}).get("logo"), "fonte": self._fonte("camara", "senado", "tse")}
            if not casas["camara"]["bancada"] and not casas["senado"]["bancada"] and not ficha["eleitos_2027"]["camara"] and not ficha["eleitos_2027"]["senado"]:
                continue
            self.fichas_partidos[s] = ficha
            gravar(self.saida, f"partido/{_arq(s)}.json", ficha)
        self.cont["partidos"] = len(self.fichas_partidos)

    def _bloco(self, casa, s):
        blocos = self.m.blocos_camara if casa == "camara" else self.m.blocos_senado
        for b in blocos or []:
            if s in b["partidos"]:
                return b.get("apelido") or b["nome"]
        return None

    # ------------------------------------------------------------------ bancadas
    def _bancadas(self):
        m = self.m
        out = {}
        for casa, total in (("camara", 513), ("senado", 81)):
            atual = Counter(p["partido"] for p in m.parl.values() if p["casa"] == casa and p.get("em_exercicio"))
            if casa == "camara":
                eleitos = Counter(_p(e["partido"]) for e in getattr(m, "eleitos_camara", []) if _eleito(e))
            else:
                eleitos = Counter(_p(e["partido"]) for e in getattr(m, "eleitos_senado", []))
            partidos = []
            for s in sorted(set(atual) | set(eleitos), key=lambda s: (-atual.get(s, 0), -eleitos.get(s, 0), s)):
                f = self.fichas_partidos.get(s, {}).get("casas", {}).get(casa, {})
                partidos.append({"sigla": s, "atual": atual.get(s, 0), "eleitos_2027": eleitos.get(s, 0), "lider": f.get("lider"),
                                 "lider_nome": f.get("lider_nome"), "bloco": f.get("bloco"), "gov": (f.get("governismo") or {}).get("taxa"),
                                 "ficha": s in self.fichas_partidos})
            if casa == "camara":
                lid = [{"cargo": l["titulo"], "bancada": l["bancada"], "id": l["pid"], "nome": (m.parl.get(l["pid"]) or {}).get("nome"),
                        "partido": (m.parl.get(l["pid"]) or {}).get("partido"), "tipo": l["tipo"]}
                       for l in m.lideres_camara if (l["bancada"] or "").split(" ")[0] in ("Governo", "Maioria", "Minoria", "Oposição") and l["titulo"] == "Líder"]
                blocos = [{"nome": b["nome"], "partidos": b["partidos"], "tipo": "Federação" if b.get("federacao") or "Federação" in b["nome"] else "Bloco",
                           "cadeiras": sum(atual.get(x, 0) for x in b["partidos"]), "pelo_nome": b.get("pelo_nome")} for b in m.blocos_camara]
            else:
                lid = [{"cargo": l["cargo"], "bancada": l["unidade"], "id": l["pid"], "nome": l["nome"], "partido": l["partido"], "casa": l["casa"]}
                       for l in m.liderancas if l["casa"] in ("SF", "CN") and l.get("sigla_tipo") == "L"
                       and any(x in (l["unidade"] or "") for x in ("Governo", "Maioria", "Minoria", "Oposição"))]
                blocos = [{"nome": b.get("apelido") or b["nome"], "nome_oficial": b["nome"], "partidos": b["partidos"], "tipo": "Bloco",
                           "cadeiras": sum(atual.get(x, 0) for x in b["partidos"])} for b in m.blocos_senado if b["partidos"]]
            mov = []
            desde = (self.hoje - dt.timedelta(days=180)).isoformat()
            for p in m.parl.values():
                if p["casa"] != casa:
                    continue
                hist = p.get("partidos") or []
                for a, b in zip(hist, hist[1:]):
                    if a["sigla"] != b["sigla"] and (b.get("desde") or "") >= desde:
                        mov.append({"id": p["id"], "nome": p["nome"], "de": a["sigla"], "para": b["sigla"], "data": b.get("desde"), "uf": p.get("uf")})
            mov.sort(key=lambda x: x["data"] or "", reverse=True)
            fora = []
            if casa == "camara":
                for p in m.parl.values():
                    if p["casa"] == "camara" and not p.get("em_exercicio") and p.get("eventos"):
                        ult = p["eventos"][-1]
                        if (ult.get("data") or "")[:10] >= desde:
                            fora.append({"id": p["id"], "nome": p["nome"], "partido": p["partido"], "uf": p.get("uf"), "data": ult["data"][:10],
                                         "situacao": ult.get("situacao"), "descricao": ult.get("descricao")})
                fora.sort(key=lambda x: x["data"], reverse=True)
            out[casa] = {"total": total, "em_exercicio": sum(atual.values()), "partidos": partidos, "liderancas": lid, "blocos": blocos,
                         "mudancas": mov, "afastamentos": fora[:40], "eleitos_total": sum(eleitos.values()),
                         "fonte": self._fonte(casa), "fonte_eleitos": self._fonte("tse")}
        gravar(self.saida, "bancadas.json", out)

    # ------------------------------------------------------------------ comissões
    def _comissoes(self):
        lst = []
        for oid, o in sorted(self.m.orgaos.items(), key=lambda x: (x[1]["casa"], x[1]["sigla"])):
            pres = next((x for x in o["membros"] if (x.get("cargo") or "").startswith("Presidente") or x.get("cargo_mesa") == "Presidente"), None)
            tit = [x for x in o["membros"] if (x.get("cargo") or "") not in ("Suplente",) or x.get("cargo_mesa")]
            lst.append({"id": oid, "casa": o["casa"], "sigla": o["sigla"], "nome": o.get("apelido") or o["nome"], "nome_oficial": o["nome"],
                        "presidente": {"id": pres["pid"], "nome": pres["nome"], "partido": pres["partido"]} if pres else None,
                        "titulares": len(tit), "membros": len(o["membros"]),
                        "por_partido": dict(Counter(x["partido"] for x in tit).most_common()),
                        "composicao": [[x["pid"], x["nome"], x["partido"], x["uf"], x.get("cargo_mesa") or x.get("cargo")] for x in o["membros"]],
                        "url": o.get("url_oficial")})
        gravar(self.saida, "comissoes.json", {"comissoes": lst, "fonte": self._fonte("camara", "senado")})
        self.cont["comissoes"] = len(lst)

    # ------------------------------------------------------------------ proposições
    def _fase(self, p):
        c, s, cn = p.get("camara") or {}, p.get("senado") or {}, p.get("congresso") or {}
        sit = " ".join(x for x in (c.get("situacao"), s.get("situacao"), cn.get("situacao")) if x).lower()
        if p["tipo"] == "MPV":
            mp = self.mpv_por_chave.get(p["chave"])
            return fase_da_mp(sit, cn.get("situacao"), cn.get("norma"), mp["tramitando"] if mp else None)
        if s.get("norma") or "norma jur" in sit or "transformad" in sit:
            return "Norma jurídica"
        if "arquivad" in sit:
            return "Arquivada"
        if "sanção" in sit or "sancao" in sit:
            return "Sanção"
        if s and (s.get("tramitando") == "Sim"):
            return "Senado"
        if c:
            return "Câmara"
        if p["tipo"] == "PLN":
            return "Congresso"
        return "Senado" if s else "—"

    def _proposicoes(self):
        m = self.m
        mpv = {x["chave"]: x for x in m.mpvs} if hasattr(m, "mpvs") else {}
        fatias = defaultdict(dict)
        carteira = []
        for k, p in m.props.items():
            vot = [{"id": vid, "casa": m.votacoes[vid]["casa"], "data": m.votacoes[vid]["data"], "desc": curto(m.votacoes[vid].get("descricao"), 160),
                    "res": m.votacoes[vid].get("resultado"), "s": m.votacoes[vid]["placar"]["sim"], "n": m.votacoes[vid]["placar"]["nao"],
                    "og": m.votacoes[vid].get("orient_gov"), "al": m.votacoes[vid].get("alinhados")}
                   for vid in sorted(set(p.get("votacoes") or []), key=lambda v: m.votacoes[v]["data"] or "")]
            rel = (p.get("camara") or {}).get("relator")
            reg = {k2: p.get(k2) for k2 in ("chave", "tipo", "numero", "ano", "descricao_tipo", "ementa", "apresentacao", "executivo", "autores",
                                            "n_autores", "camara", "senado", "congresso", "tramitacao", "relator_texto", "inteiro_teor")}
            reg["senado"] = {kk: vv for kk, vv in (p.get("senado") or {}).items() if kk != "ids"} or None
            reg["autores"] = (p.get("autores") or [])[:6]
            if reg.get("camara"):
                reg["camara"] = {kk: (curto(vv, 300) if kk == "despacho" else vv) for kk, vv in reg["camara"].items() if kk != "url"}
            if reg.get("tramitacao"):
                # o despacho da Câmara vem com quebras de linha em HTML ("...<br/>Regime de Tramitação: ...")
                reg["tramitacao"] = [{kk: (limpo(vv) if kk in ("descricao", "situacao", "despacho") and vv else vv) for kk, vv in t.items()}
                                     for t in reg["tramitacao"][-80:]]
            reg["votacoes"] = vot
            reg["orgaos"] = self._orgaos([(reg.get("camara") or {}).get("orgao")] + [t.get("orgao") for t in reg.get("tramitacao") or []])
            reg["fase"] = self._fase(p)
            reg["relator_nome"] = (m.parl.get(rel) or {}).get("nome") if rel else None
            reg["mpv"] = mpv.get(k)
            reg["fonte"] = self._fonte(*([f for f, x in (("camara", p.get("camara")), ("senado", p.get("senado")), ("congresso", p.get("congresso"))) if x] or ["camara"]))
            reg.pop("fonte", None)
            fatias[p["numero"] % N_FATIAS][k] = {kk: vv for kk, vv in reg.items() if vv not in (None, [], {})}
            if p.get("executivo") and (p["ano"] >= self.m.cfg["ano_inicial"] or reg["fase"] in ("Câmara", "Senado", "Sanção", "Congresso", "Em tramitação")):
                c = p.get("camara") or {}
                ult = max([x for x in (c.get("data"), (p.get("senado") or {}).get("data"), (p.get("congresso") or {}).get("data_situacao")) if x] or [""])
                carteira.append({"chave": k, "tipo": p["tipo"], "ano": p["ano"], "ementa": curto(p.get("ementa"), 220), "apres": p.get("apresentacao"),
                                 # a situação de uma MP é a que o Congresso informa; a da Câmara para no envio ao Senado
                                 "fase": reg["fase"], "sit": (p["tipo"] == "MPV" and (p.get("congresso") or {}).get("situacao")) or c.get("situacao")
                                 or (p.get("senado") or {}).get("situacao") or (p.get("congresso") or {}).get("situacao"),
                                 "orgao": c.get("orgao"), "ult": ult[:10] if ult else None, "regime": c.get("regime"),
                                 "relator": rel, "relator_nome": reg["relator_nome"], "relator_texto": p.get("relator_texto"),
                                 "prazo": (mpv.get(k) or {}).get("prazo_fim"), "nvot": len(vot),
                                 "ult_tram": curto(((p.get("tramitacao") or [{}])[-1]).get("descricao"), 120) if p.get("tramitacao") else None})
        for n, d in fatias.items():
            gravar(self.saida, f"prop/{n}.json", d)
        carteira.sort(key=lambda x: (x["ult"] or "", x["chave"]), reverse=True)
        gravar(self.saida, "proposicoes.json", {"proposicoes": carteira, "orgaos": self._orgaos(x["orgao"] for x in carteira),
                                                "fonte": self._fonte("camara", "senado", "congresso", rapida=True), "fatias": N_FATIAS})
        self.carteira = carteira
        self.cont["proposicoes"] = len(m.props)
        self.cont["carteira_executivo"] = len(carteira)

    # ------------------------------------------------------------------ pauta
    def _item_prop(self, sigla, numero, ano, ementa=None, relator=None, regime=None, extra=None):
        try:
            k = f"{sigla.strip().upper()}-{int(str(numero).strip())}-{str(ano).strip()}"
        except (ValueError, AttributeError):
            return None
        p = self.m.props.get(k)
        it = {"chave": k, "existe": p is not None, "ementa": curto(ementa or (p or {}).get("ementa"), 200), "executivo": bool((p or {}).get("executivo")),
              "relator": relator, "regime": regime}
        if extra:
            it.update(extra)
        return it

    def _pauta(self):
        m = self.m
        eventos = []
        base = m.base
        cam = os.path.join(base, "camara", "eventos.json")
        if os.path.exists(cam):
            d = json.load(open(cam, encoding="utf-8"))
            for e in d["eventos"]:
                org = (e.get("orgaos") or [{}])[0]
                itens = []
                for it in e.get("pauta") or []:
                    pr = it.get("proposicao_") or {}
                    if pr.get("siglaTipo") not in TIPOS_PRINCIPAIS and (it.get("proposicaoRelacionada_") or {}).get("siglaTipo"):
                        pr = it["proposicaoRelacionada_"]   # o item é um parecer ou requerimento: vale a proposição principal
                    if pr.get("siglaTipo") not in TIPOS_PRINCIPAIS:
                        continue
                    rel = it.get("relator") or {}
                    x = self._item_prop(pr.get("siglaTipo"), pr.get("numero"), pr.get("ano"), pr.get("ementa"),
                                        f"{rel.get('nome')} ({'-'.join(x for x in (rel.get('siglaPartido'), rel.get('siglaUf')) if x)})" if rel.get("nome") else None,
                                        it.get("regime"), {"ordem": it.get("ordem"), "situacao": it.get("situacaoItem"),
                                                           "relator_id": f"camara-{rel['id']}" if rel.get("id") else None})
                    if x:
                        itens.append(x)
                eventos.append({"id": f"camara-{e['id']}", "casa": "camara", "data": e["dataHoraInicio"][:10], "hora": e["dataHoraInicio"][11:16],
                                "orgao": org.get("sigla"), "orgao_nome": org.get("apelido") or org.get("nome"), "plenario": org.get("sigla") == "PLEN",
                                "tipo": e.get("descricaoTipo"), "situacao": e.get("situacao"), "titulo": titulo_evento(e.get("descricao")),
                                "local": (e.get("localCamara") or {}).get("nome"), "itens": itens,
                                "url": f"https://www.camara.leg.br/evento-legislativo/{e['id']}"})
        sp = os.path.join(base, "senado", "agenda_plenario.json")
        if os.path.exists(sp):
            for s in json.load(open(sp, encoding="utf-8")):
                itens = []
                for mt in _lista(((s.get("Materias") or {}).get("Materia"))):
                    x = self._item_prop(mt.get("SiglaMateria"), mt.get("NumeroMateria"), mt.get("AnoMateria"), mt.get("Ementa"),
                                        extra={"ordem": mt.get("SequenciaOrdem"), "situacao": mt.get("DescricaoTipoPauta"), "apreciacao": mt.get("Apreciacao"),
                                               "url_senado": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{mt['CodigoMateria']}" if mt.get("CodigoMateria") else None})
                    if x and mt.get("SiglaMateria") not in ("RQS", "REQ"):
                        itens.append(x)
                eventos.append({"id": f"senado-s{s['CodigoSessao']}", "casa": "senado", "data": s["Data"], "hora": s.get("Hora"), "orgao": "PLEN",
                                "orgao_nome": "Plenário do Senado", "plenario": True, "tipo": (s.get("TipoSessao") or "").strip().capitalize(),
                                "situacao": s.get("SituacaoSessao"), "titulo": (s.get("NumeroSessao") or "").strip(), "local": s.get("LocalSessao"),
                                "itens": itens, "pauta_confirmada": s.get("PautaConfirmada") == "Sim",
                                "url": f"https://www25.senado.leg.br/web/atividade/sessao-plenaria/-/pauta/{s['CodigoSessao']}"})
        sc = os.path.join(base, "senado", "agenda_comissoes.json")
        if os.path.exists(sc):
            d = json.load(open(sc, encoding="utf-8"))
            for r in _lista(((d.get("AgendaReuniao") or {}).get("reunioes") or {}).get("reuniao")):
                col = r.get("colegiadoCriador") or {}
                itens = []
                for parte in _lista(r.get("partes")):
                    for it in _lista(parte.get("itens")):
                        mm = re.match(r"(\w+) (\d+)/(\d{4})", it.get("nome") or "")
                        if it.get("tipo") != "MATE" or not mm:
                            continue
                        rel = it.get("relator") or {}
                        x = self._item_prop(*mm.groups(), extra={"ordem": it.get("ordem"), "terminativo": it.get("isTerminativo") == "true",
                                                                 "relatorio": it.get("relatorio"), "situacao": it.get("tipoPauta")})
                        if x:
                            itens.append(x)
                eventos.append({"id": f"senado-r{r['codigo']}", "casa": "senado", "data": r["dataInicio"][:10], "hora": r["dataInicio"][11:16],
                                "orgao": col.get("sigla"), "orgao_nome": col.get("nome"), "plenario": False, "tipo": (r.get("tipo") or {}).get("descricao"),
                                "situacao": r.get("status") or r.get("situacao"), "titulo": r.get("titulo"), "local": r.get("local"), "itens": itens,
                                "url": f"https://legis.senado.leg.br/comissoes/reuniao?reuniao={r['codigo']}"})
        cn = os.path.join(base, "congresso", "agenda_cn.json")
        if os.path.exists(cn):
            for s in _agenda_cn(json.load(open(cn, encoding="utf-8")), self._item_prop):
                eventos.append(s)
        for e in eventos:
            e["estado"] = estado_evento(e.get("situacao"))   # marcada, andamento, encerrada, adiada ou cancelada
        eventos.sort(key=lambda e: (e["data"], e.get("hora") or "", e["casa"]))
        ini = segunda(self.hoje) - dt.timedelta(days=7)
        semanas = sorted({segunda(dt.date.fromisoformat(e["data"])).isoformat() for e in eventos} | {segunda(self.hoje).isoformat()})
        gravar(self.saida, "pauta.json", {"eventos": eventos, "semanas": semanas, "semana_atual": segunda(self.hoje).isoformat(),
                                         "fonte": self._fonte("camara", "senado", "congresso", rapida=True),
                                         "janela": {"inicio": ini.isoformat()}})
        self.eventos = eventos
        self.cont["eventos"] = len(eventos)

    # ------------------------------------------------------------------ prazos
    def _prazos(self):
        m = self.m
        if not hasattr(m, "mpvs"):
            gravar(self.saida, "prazos.json", {"mpvs": [], "vetos": [], "sancao": [], "outros": [], "fonte": self._fonte("congresso")})
            self.prazos_7, self.prazos_resolvidos_7 = [], []
            return
        hoje = self.hoje.isoformat()
        def dias(d):
            return (dt.date.fromisoformat(d[:10]) - self.hoje).days if d else None
        mpvs = []
        for x in m.mpvs:
            if not x["tramitando"]:
                continue
            mpvs.append({**{k: x[k] for k in ("chave", "ementa", "situacao", "data_situacao", "apresentacao", "prazo_fim", "prorrogada", "url", "apelido", "prazos")},
                         "dias": dias(x["prazo_fim"]), "ementa": curto(x["ementa"], 220)})
        mpvs.sort(key=lambda x: (x["prazo_fim"] or "9999", x["chave"]))
        vetos = [{**v, "ementa": curto(v["ementa"], 220)} for v in m.vetos]
        vetos.sort(key=lambda v: (not v["sobrestando"], v["sobrestamento"] or "9999"))
        sancao, outros = [], []
        procs = getattr(m, "processos_prazos", {})
        for p in m.prazos:
            t = p.get("tipoPrazo") or ""
            if "Medida Provis" in t:
                continue
            pr = procs.get(str(p.get("idProcesso"))) or {}
            ident = pr.get("identificacao")
            mm = re.match(r"(\w+) (\d+)/(\d{4})", pr.get("inicial") or ident or "")
            item = {"identificacao": ident, "chave": f"{mm.group(1)}-{int(mm.group(2))}-{mm.group(3)}" if mm else None,
                    "tipo": t, "inicio": p.get("inicioPrazo"), "fim": p.get("fimPrazo"), "dias": dias(p.get("fimPrazo")),
                    "ementa": curto(pr.get("ementa"), 200), "fase": p.get("descricaoTipoFase"), "situacao": pr.get("situacao"),
                    "colegiado": p.get("siglaColegiado"), "fundamento": p.get("fundamentoLegal"), "prorrogado": p.get("prorrogado") == "Sim",
                    "url": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{pr['codigoMateria']}" if pr.get("codigoMateria") else None}
            if item["fim"] and item["fim"][:10] < hoje:
                continue
            (sancao if "Sanção" in t or "Veto" in t else outros).append(item)
        sancao = sem_repeticao(sancao)
        for x in sancao:   # prazo que já teve desfecho (sancionado, por exemplo) continua na lista, mas sai dos alertas
            x["resolvido"] = prazo_resolvido(x["fase"], x["situacao"])
        sancao.sort(key=lambda x: x["fim"] or "")
        outros.sort(key=lambda x: x["fim"] or "")
        gravar(self.saida, "prazos.json", {"mpvs": mpvs, "vetos": vetos, "sancao": sancao, "outros": outros,
                                          "fonte": self._fonte("congresso"), "recesso": m.cfg.get("recesso")})
        lim = (self.hoje + dt.timedelta(days=7)).isoformat()
        da_sancao = lambda x: {"tipo": "Sanção ou veto", "chave": x["chave"], "identificacao": x["identificacao"], "fim": x["fim"],
                               "dias": x["dias"], "ementa": x["ementa"], "url": x["url"]}
        self.prazos_7 = ([{"tipo": "MP", "chave": x["chave"], "identificacao": None, "fim": x["prazo_fim"], "dias": x["dias"],
                           "ementa": x["ementa"], "apelido": x["apelido"], "url": x["url"]}
                          for x in mpvs if x["prazo_fim"] and hoje <= x["prazo_fim"][:10] <= lim] +
                         [da_sancao(x) for x in sancao if x["fim"] and x["fim"][:10] <= lim and not x["resolvido"]])
        self.prazos_7.sort(key=lambda x: x["fim"] or "")
        self.prazos_resolvidos_7 = [da_sancao(x) | {"desfecho": x["situacao"]} for x in sancao if x["fim"] and x["fim"][:10] <= lim and x["resolvido"]]
        self.cont.update(mpvs=len(mpvs), vetos=len(vetos))

    # ------------------------------------------------------------------ Hoje
    def _hoje(self):
        m = self.m
        desde = dia_util_anterior(self.hoje).isoformat()
        # Proposições do Executivo que andaram: uma entrada por proposição, com o andamento de maior peso na frente
        # (regras em recortes/leitura.py) e os demais registros do período atrás dela.
        mpvs_novas_chaves = {x["chave"] for x in getattr(m, "mpvs", []) if (x.get("apresentacao") or "") >= desde}
        andamentos, n_registros = [], 0
        for k, p in m.props.items():
            if not p.get("executivo"):
                continue
            linhas = []
            for i, t in enumerate(p.get("tramitacao") or []):
                if (t.get("data") or "")[:10] < desde:
                    continue
                a = andamento_camara(t.get("descricao"), limpo(t.get("despacho")), tipo=p.get("tipo"),
                                     primeira=i == 0 and (t.get("data") or "")[:10] == (p.get("apresentacao") or "")[:10])
                linhas.append({"data": t["data"], "orgao": t.get("orgao"), **a, "texto": curto(a["texto"], 240) or None})
            for onde, nome in (("senado", "Senado"), ("congresso", "Congresso")):
                s = p.get(onde) or {}
                quando = s.get("data") or s.get("data_situacao") or ""
                if quando[:10] >= desde and s.get("situacao"):
                    linhas.append({"data": quando, "orgao": nome, **andamento_senado(s["situacao"])})
            if k in mpvs_novas_chaves:   # MP editada no período já aparece no bloco de medidas provisórias novas
                linhas = [x for x in linhas if x["nivel"] == "alto" and x["codigo"] != "nova"]
            if not linhas:
                continue
            linhas.sort(key=lambda x: x["data"], reverse=True)
            linhas.sort(key=lambda x: ORDEM_NIVEL[x["nivel"]])   # estável: dentro do mesmo peso, o mais recente primeiro
            vistos, unicas = set(), []
            for x in linhas:   # a mesma decisão registrada pela Câmara e pelo Congresso conta uma vez
                if x["codigo"] and x["codigo"] in vistos:
                    continue
                vistos.add(x["codigo"])
                unicas.append(x)
            n_registros += len(unicas)
            andamentos.append({"chave": k, "ementa": curto(p.get("ementa"), 140), **unicas[0], "outros": unicas[1:40], "n_outros": len(unicas) - 1})
        andamentos.sort(key=lambda x: x["data"], reverse=True)
        andamentos.sort(key=lambda x: ORDEM_NIVEL[x["nivel"]])
        vots = [v for v in self.lista_votacoes if (v["data"] or "") >= desde]
        for v in vots:
            v = {kk: vv for kk, vv in v.items() if kk != "pp"}
        mud = []
        for casa in ("camara", "senado"):
            for p in m.parl.values():
                if p["casa"] != casa:
                    continue
                hist = p.get("partidos") or []
                for a, b in zip(hist, hist[1:]):
                    if a["sigla"] != b["sigla"] and (b.get("desde") or "") >= desde:
                        mud.append({"id": p["id"], "nome": p["nome"], "de": a["sigla"], "para": b["sigla"], "data": b["desde"], "casa": casa})
                if casa == "camara":
                    for e in p.get("eventos") or []:
                        if (e.get("data") or "")[:10] >= desde and e.get("descricao") and "partido" not in (e.get("descricao") or "").lower():
                            mud.append({"id": p["id"], "nome": p["nome"], "evento": e.get("descricao"), "situacao": e.get("situacao"), "data": e["data"][:10], "casa": casa})
        mud.sort(key=lambda x: x["data"] or "", reverse=True)
        mpv_novas = [{"chave": x["chave"], "ementa": curto(x["ementa"], 200), "data": x["apresentacao"], "prazo": x["prazo_fim"], "url": x["url"]}
                     for x in getattr(m, "mpvs", []) if (x.get("apresentacao") or "") >= desde]
        vetos_novos = [{"chave": v["chave"], "assunto": v["assunto"], "ementa": curto(v["ementa"], 200), "data": v["publicacao"] or v["recebimento"],
                        "total": v["total"], "url": v["url"], "materia": v["materia_vetada"]}
                       for v in getattr(m, "vetos", []) if (v.get("publicacao") or v.get("recebimento") or "") >= desde]
        hoje = self.hoje.isoformat()
        fim_semana = (segunda(self.hoje) + dt.timedelta(days=6)).isoformat()
        def resumo_evento(e):
            return {kk: e[kk] for kk in ("id", "casa", "data", "hora", "orgao", "orgao_nome", "plenario", "tipo", "situacao", "estado", "titulo", "url")} | {
                "n_itens": len(e["itens"]), "executivo": [i["chave"] for i in e["itens"] if i["executivo"]][:8]}
        vale = lambda e: not fora_da_agenda(e["estado"])   # cancelado ou adiado não entra na agenda do dia
        ev_hoje = [resumo_evento(e) for e in self.eventos if e["data"] == hoje and vale(e)]
        fora_hoje = [resumo_evento(e) for e in self.eventos if e["data"] == hoje and not vale(e)]
        fora_hoje.sort(key=lambda e: (not e["plenario"], -e["n_itens"], e["hora"] or ""))   # Plenário e pauta cheia primeiro
        ev_semana = [resumo_evento(e) for e in self.eventos if hoje < e["data"] <= fim_semana and vale(e) and (e["plenario"] or e["itens"])]
        prox = None
        if not ev_hoje and not ev_semana:
            fut = [e for e in self.eventos if e["data"] > hoje and vale(e)]
            if fut:
                prox = resumo_evento(fut[0])
        recesso = next(({"inicio": a, "fim": b} for a, b in m.cfg.get("recesso", []) if a <= hoje < b or hoje < a <= (self.hoje + dt.timedelta(days=30)).isoformat()), None)
        gravar(self.saida, "hoje.json", {
            "hoje": hoje, "desde": desde, "andamentos": andamentos[:60], "n_andamentos": len(andamentos), "n_registros": n_registros,
            "votacoes": [{kk: vv for kk, vv in v.items() if kk != "pp"} for v in vots], "mudancas": mud[:40],
            "mpvs_novas": mpv_novas, "vetos_novos": vetos_novos, "pauta_hoje": ev_hoje, "fora_hoje": fora_hoje, "pauta_semana": ev_semana,
            "prazos_7": self.prazos_7, "prazos_resolvidos_7": self.prazos_resolvidos_7, "proximo_evento": prox, "recesso": recesso,
            "orgaos": self._orgaos(x.get("orgao") for a in andamentos[:60] for x in [a] + a["outros"]),
            "fontes": {"camara": self._fonte("camara"), "senado": self._fonte("senado"), "congresso": self._fonte("congresso")}})

    # ------------------------------------------------------------------ busca
    def _busca(self):
        m = self.m
        it = []
        for pid, p in m.parl.items():
            if p.get("em_exercicio") or self.votos_por_parl.get(pid):
                it.append(["p", pid, p["nome"], f"{'Dep.' if p['casa'] == 'camara' else 'Sen.'} {p['partido']}-{p.get('uf') or ''}" + ("" if p.get("em_exercicio") else " · fora de exercício"),
                           chave_busca(f"{p['nome']} {p.get('nome_civil') or ''}")])
        for s, f in self.fichas_partidos.items():
            it.append(["g", s, s, f["nome"], chave_busca(f"{s} {f['nome']}")])
        for o in self.m.orgaos.values():
            it.append(["c", o["id"], o["sigla"], f"{'Câmara' if o['casa'] == 'camara' else 'Senado'} · {o.get('apelido') or o['nome']}",
                       chave_busca(f"{o['sigla']} {o['nome']} {o.get('apelido') or ''}")])
        # Medidas provisórias pelo apelido que o Congresso dá a cada uma ("Desenrola Brasil 3.0"). A ementa quase nunca
        # traz o nome de uso, então sem isto "desenrola" ou "gás do povo" não acham a MP.
        for x in getattr(m, "mpvs", []):
            apelido = (x.get("apelido") or "").strip()
            if x.get("chave") and apelido:
                tipo, numero, ano = x["chave"].split("-")
                it.append(["m", x["chave"], f"{tipo} {numero}/{ano}", curto(apelido, 140), chave_busca(f"{apelido} {tipo} {numero}/{ano} mp {numero}")])
        props = []
        for k, p in m.props.items():
            props.append([k, curto(p.get("ementa"), 100), 1 if p.get("executivo") else 0])
        gravar(self.saida, "busca.json", {"itens": it})
        gravar(self.saida, "busca_proposicoes.json", {"itens": props})
        self.cont["busca"] = len(it) + len(props)


DEFINICAO_GOVERNISMO = ("Votações nominais do Plenário em que a liderança do Governo orientou Sim ou Não. "
                        "Taxa = votos iguais à orientação ÷ votos registrados (Sim, Não, Abstenção e Obstrução). "
                        "Ausências e votações com orientação liberada ficam fora.")


def _partido_em(p, data):
    sigla = p.get("partido")
    for h in p.get("partidos") or []:
        if (h.get("desde") or "") <= data:
            sigla = h["sigla"]
    return sigla


def _lista(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def _arq(s):
    return re.sub(r"[^A-Za-z0-9ÀÁÂÃÉÊÍÓÔÕÚÇàáâãéêíóôõúç_-]", "_", s)


def _p(s):
    from tratamento.modelo import partido
    return partido(s)


def _eleito(e):
    sit = (e.get("situacao") or "").upper()
    return "ELEITO" in sit and "NÃO" not in sit and "SUPLENTE" not in sit


def _agenda_cn(d, item_prop):
    out = []
    for s in d if isinstance(d, list) else []:
        if not isinstance(s, dict) or not s.get("Data"):
            continue
        itens = []
        for mt in _lista(((s.get("Materias") or {}).get("Materia"))):
            x = item_prop(mt.get("SiglaMateria"), mt.get("NumeroMateria"), mt.get("AnoMateria"), mt.get("Ementa"),
                          extra={"ordem": mt.get("SequenciaOrdem"), "situacao": mt.get("DescricaoTipoPauta")})
            if x:
                itens.append(x)
        ev = s.get("Evento") or {}
        out.append({"id": f"congresso-{s.get('CodigoSessao')}", "casa": "congresso", "data": s["Data"], "hora": s.get("Hora"), "orgao": "CN",
                    "orgao_nome": "Congresso Nacional", "plenario": True, "tipo": (s.get("TipoSessao") or "").strip().capitalize(),
                    "situacao": s.get("SituacaoSessao"), "titulo": curto(ev.get("DescricaoEvento") or (s.get("NumeroSessao") or "").strip(), 220),
                    "local": s.get("LocalSessao"), "itens": itens,
                    "url": "https://www.congressonacional.leg.br/sessoes/agenda-do-congresso"})
    return out
