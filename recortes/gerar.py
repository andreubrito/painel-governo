"""Recortes: arquivos JSON prontos para cada tela do site.

Lê o Modelo (tratamento/modelo.py) e grava em <saida>/:
  meta.json, busca.json, hoje.json, bancadas.json, comissoes.json, governismo.json,
  votacoes.json, votacoes_partidos.json, temas.json, votacao/<id>.json, parlamentares.json, parlamentar/<id>.json, parlamentares_dica.json,
  partido/<sigla>.json, partidos.json, proposicoes.json, prop/<n>.json, pauta.json, prazos.json,
  semanas.json, semana/<segunda-feira>.json (o que se votou em cada semana), capa.json,
  governo.json, governo/*.json (os ministérios; recortes/governo.py),
  nota/fatos.json (os fatos de que a nota do dia da capa pode falar; recortes/nota.py)
A saúde dos dados (saude.json) e as fontes (fontes.json) são gravadas pelo pipeline.
"""
import datetime as dt
import html
import json
import os
import re
from collections import Counter, defaultdict

from recortes.leitura import (DELIBERACOES, EM_ANDAMENTO, GRUPOS_VOTACAO, ORDEM_NIVEL, VETO_TOTAL, andamento_camara, andamento_senado, apensada_a, desfecho_item,
                              desfecho_passagem, estado_evento, fase_da_mp, fase_do_projeto, fora_da_agenda, movimento_mandato, nome_bancada, nome_orgao, norma_curta, data_da_norma, passagens, prazo_resolvido, proposicao_citada, sem_repeticao, situacao_da_fase,
                              tipo_votacao, ultima_saida, votos_necessarios)
from recortes import capa, em_jogo
from recortes import discursos as disc
from recortes import nota
from recortes import temas
from recortes.trajetoria import com_saida
from tratamento.acentos import UFS, pontuacao
from tratamento.modelo import chave_busca, chave_no_texto, rotulo_prop

FERIADOS_FIXOS = {"01-01", "04-21", "05-01", "09-07", "10-12", "11-02", "11-15", "11-20", "12-25"}
N_FATIAS = 512
# Trocas de partido contam depois da posse. O histórico da Câmara registra, de 1º a 3/2/2023, 189 idas e voltas da abertura
# da legislatura (o partido da eleição, o anterior e o de hoje no mesmo dia), que não são trocas; e siglas que já não existiam.
POSSE_LEGISLATURA = "2023-02-04"
SIGLAS_EXTINTAS = {"PFL", "PPS", "PMDB", "PR", "PRB", "PTN", "PEN", "PTDOB", "PSDC", "PHS", "PRP", "PPL", "PSL", "DEM"}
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
    return pontuacao(saida)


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
    def __init__(self, m, saida, fontes_meta, fotos=None):
        self.m, self.saida, self.fontes_meta = m, saida, fontes_meta
        self.fotos = fotos or set()   # ids com miniatura da foto em <saida>/fotos/ (recortes/fotos.py)
        self.hoje = m.hoje
        self.cont = Counter()
        # sigla do órgão da Câmara → nome por extenso (vazio quando a base ainda não tem os nomes: a tela mostra a sigla)
        self.nome_org = {s: n for s, n in ((s, nome_orgao(o)) for s, o in getattr(m, "orgaos_citados", {}).items()) if n}
        self.mpv_por_chave = {x["chave"]: x for x in getattr(m, "mpvs", []) if x.get("chave")}
        self._prazos_do_congresso = self._sancao_por_chave = self._nomes_de_uso = None   # lidos na primeira vez que alguém pede
        self.nomes_temas = temas.nomes(m)

    def _orgaos(self, siglas):
        """Nomes das siglas pedidas, para ir junto do recorte que as mostra."""
        return {s: self.nome_org[s] for s in sorted({x for x in siglas if x}) if s in self.nome_org}

    def _temas(self, codigos):
        """[[código, nome curto]] dos temas de uma proposição ou de uma votação."""
        return [[c, self.nomes_temas[c][0]] for c in codigos or []]

    def _temas_de(self, chave):
        """{"tm": códigos} da proposição, para o filtro por tema de uma lista; vazio quando ela não tem."""
        tm = (self.m.props.get(chave) or {}).get("temas")
        return {"tm": tm} if tm else {}

    def _nomes_dos_temas(self, itens):
        """{código: nome curto} só dos temas que aparecem na lista, na ordem do nome: as opções do filtro."""
        ha = {c for x in itens for c in x.get("tm") or []}
        return [[c, n[0]] for c, n in self.nomes_temas.items() if c in ha]

    def gerar(self):
        m = self.m
        self._indices()
        self._manchetes()
        self._pauta()
        self._passagens()
        self._votacoes()
        self._discursos()
        self._emendas()
        self._trajetorias()
        self._municipios()
        self._parlamentares()
        self._partidos()
        self._bancadas()
        self._comissoes()
        self._supremo()
        self._proposicoes()
        self._prazos()
        self._governo()
        self._semanas()
        self._hoje()
        self._busca()
        capa.gerar(self.saida, gravar)
        nota.gerar(self.saida, self.hoje, gravar, self._noticias())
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
        self.apoios = defaultdict(set)      # projeto de outra pessoa que a pessoa assinou em apoio
        self.relatorias = defaultdict(list)
        for k, p in m.props.items():
            for i, pid in enumerate(p.get("assinam") or []):
                if pid:
                    self.autorias[pid].append((k, i == 0))
            for pid in p.get("apoiam") or []:
                self.apoios[pid].add(k)
            rel = (p.get("camara") or {}).get("relator")
            if rel:
                self.relatorias[rel].append(k)

    def _fonte(self, *fontes, rapida=False):
        """Linha de fonte e data de um bloco.

        rapida=True para os blocos que a rotina rápida dos horários do dia refaz (agenda, pauta, votações recentes,
        tramitação e prazos): vale a data mais nova entre a coleta completa e a rápida. Os demais blocos mostram a
        data da coleta completa, porque a rápida não os toca.
        """
        nomes = {"camara": "Câmara dos Deputados", "senado": "Senado Federal", "congresso": "Congresso Nacional", "tse": "TSE",
                 "discursos": "Câmara dos Deputados e Senado Federal (discursos)", "emendas": "Portal da Transparência (CGU)",
                 "municipios": "IBGE", "mapas": "IBGE", "carta": "IBGE", "transferencias": "Portal da Transparência (CGU)", "empenhos": "Portal da Transparência (CGU)", "eleicoes": "TSE", "historico": "TSE",
                 "bolsa_familia": "Ministério do Desenvolvimento e Assistência Social", "mcmv": "Ministério das Cidades",
                 "carreiras": "TSE e Câmara dos Deputados", "mais_medicos": "Ministério da Saúde", "novo_pac": "Transferegov.br", "cauc": "Tesouro Nacional (CAUC)",
                 "orcamento": "Ministério do Planejamento e Orçamento (Siop)", "ministerios": "Siorg (cadastro dos órgãos federais)", "titulares": "e-Agendas (CGU)", "agendas": "e-Agendas (CGU)", "viagens": "Portal da Transparência (CGU)", "publicacoes": ("portais dos ministérios no gov.br", "Biblioteca da Funag"), "manchetes": ("Agência Câmara", "Agência Senado", "Agência Gov", "Agência Brasil", "Advocacia-Geral da União"),
                 "supremo": "Senado Federal (base de legislação, a partir do Diário Oficial)",
                 "prefeitos_tse": "TSE", "cadsuas": "CadSUAS (MDS)", "digisus": "DigiSUS (Ministério da Saúde)", "diarios_municipais": "diários oficiais dos municípios",
                 "noticias_prefeitos": "imprensa (Projeto GDELT)", "sites_prefeituras": "sites das prefeituras",
                 "perfil": ("IBGE", "Atlas do Desenvolvimento Humano", "Inep", "Ministério da Saúde", "Tesouro Nacional")}
        def data(f):
            m = self.fontes_meta.get(f, {})
            return max([d for d in (m.get("atualizado_em"), m.get("rapida_em") if rapida else None) if d] or [None])
        datas = [data(f) for f in fontes]
        return {"fontes": list(dict.fromkeys(n for f in fontes for n in ([nomes[f]] if isinstance(nomes[f], str) else nomes[f]))), "atualizado_em": min([d for d in datas if d] or [None]) if any(datas) else None,
                "ids": list(fontes)}

    def _emendas(self):
        """Área Emendas (recortes/emendas.py). Uma falha aqui não derruba os outros recortes: a área fica sem dado."""
        self.em = {}
        if not self.m.fontes_ok.get("emendas"):
            return
        from recortes import emendas as em
        try:
            raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            self.em = em.gerar(self.m, self.saida, gravar, self._fonte("emendas"), raiz,
                               coleta=(self.fontes_meta.get("emendas") or {}).get("resumo")) or {}
        except Exception as e:   # registrado na saúde dos dados; o resto do site sai normalmente
            self.em = {"erro": f"{type(e).__name__}: {e}"}
            if os.environ.get("PAINEL_DEBUG"):
                raise
        self.cont["emendas_linhas"] = self.em.get("n_linhas", 0)

    def _governo(self):
        """Área Governo (recortes/governo.py). Como nas emendas, uma falha aqui não derruba os outros recortes."""
        self.gov = {}
        if not self.m.fontes_ok.get("ministerios"):
            return
        from recortes import governo as gv
        try:
            self.gov = gv.gerar(self, gravar) or {}
        except Exception as e:
            self.gov = {"erro": f"{type(e).__name__}: {e}"}
            if os.environ.get("PAINEL_DEBUG"):
                raise

    def _supremo(self):
        """O que o Supremo decidiu sobre normas federais (recortes/supremo.py). Uma falha aqui só tira o Supremo das telas."""
        self.sup, self.sup_prop = None, {}
        if not self.m.fontes_ok.get("supremo"):
            gravar(self.saida, "supremo.json", {"itens": [], "falta": True})
            return
        from recortes import supremo
        try:
            self.sup = supremo.gerar(self, gravar)
            self.sup_prop = self.sup.por_prop()
        except Exception as e:
            self.sup = None
            gravar(self.saida, "supremo.json", {"itens": [], "falta": True, "erro": f"{type(e).__name__}: {e}"})
            if os.environ.get("PAINEL_DEBUG"):
                raise

    def _trajetorias(self):
        """Candidaturas e cargos de cada parlamentar (recortes/trajetoria.py). Sem o dado, a ficha sai sem o histórico."""
        self.traj = {}
        try:
            from recortes.trajetoria import trajetorias
            self.traj = trajetorias(self.m.base)
        except Exception as e:
            print(f"  aviso: histórico de cargos fora desta rodada: {type(e).__name__}: {e}")
            if os.environ.get("PAINEL_DEBUG"):
                raise

    def _manchetes(self):
        """As notícias das agências oficiais que cada ficha leva, até três (tratamento/manchetes.py). Uma falha aqui só as tira das fichas."""
        self.man = {"parl": {}, "prop": {}, "pasta": {}, "mun": {}}
        if not self.m.fontes_ok.get("manchetes"):
            return
        from tratamento import manchetes
        try:
            self.man = manchetes.das_fichas(self.m, self._com_ficha)
        except Exception as e:
            self.man["erro"] = f"{type(e).__name__}: {e}"
            if os.environ.get("PAINEL_DEBUG"):
                raise
        self.cont.update({f"manchetes_{k}": len(v) for k, v in self.man.items() if k != "erro"})

    def _noticias(self):
        """Todas as notícias das agências oficiais que a coleta guardou, com as proposições que cada uma cita."""
        try:
            with open(os.path.join(self.m.base, "manchetes", "noticias.json"), encoding="utf-8") as f:
                return json.load(f)["noticias"]
        except (OSError, ValueError, KeyError):
            return []

    def _municipios(self):
        """Área Municípios (recortes/municipios.py). Como nas emendas, uma falha aqui não derruba os outros recortes."""
        self.mun = {}
        if not self.m.fontes_ok.get("municipios"):
            return
        from recortes import municipios as mu
        try:
            self.mun = mu.gerar(self.m, self.saida, gravar, self._fonte, self.em, self.fontes_meta, self.gov_uf, self.man["mun"]) or {}
        except Exception as e:
            self.mun = {"erro": f"{type(e).__name__}: {e}"}
            if os.environ.get("PAINEL_DEBUG"):
                raise
        self.cont["municipios"] = self.mun.get("n", 0)

    def _rot_vot(self, v):
        if v.get("prop"):
            return rotulo_prop(v["prop"])
        return v.get("titulo") or curto(v.get("descricao"), 60)

    # ------------------------------------------------------------------ votações e governismo
    def _em_jogo(self):
        """O que estava em jogo em cada votação nominal: o sentido do sim e do não, por regra, e o que faz o trecho votado, de textos/votacoes."""
        ia, saida = em_jogo.textos(), {}
        for vid, v in self.m.votacoes.items():
            if v.get("secreta") and not v.get("prop"):
                continue      # escolha de um nome entre vários: não há sim nem não
            tipo = tipo_votacao(v["casa"], v.get("descricao"), bool(v.get("secreta")))
            r = em_jogo.em_jogo(tipo, v["casa"], v.get("prop"), limpo(v.get("descricao")), limpo(v.get("frase")), v.get("objeto"), ia.get(vid))
            if r:
                saida[vid] = r
        return saida

    def _votacoes(self):
        m = self.m
        lista = []
        self.ordem_votos = {"camara": [], "senado": []}   # as votações de cada Casa, na ordem da lista
        grupos, self.frases = {}, []                      # passagem → posição da frase dela
        self.voto_em = defaultdict(dict)                  # parlamentar → {posição nessa ordem: (voto, partido no dia)}
        recentes = (self.hoje - dt.timedelta(days=7)).isoformat()
        self.jogo = self._em_jogo()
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
                self.voto_em[pid][len(self.ordem_votos[v["casa"]])] = (voto, part)
                cont_p[part][voto] += 1
                if og in ("S", "N") and voto in ("S", "N", "A", "O"):
                    pp[part][0] += voto == og
                    pp[part][1] += 1
            base = sum(x[1] for x in pp.values())
            tipo = tipo_votacao(v["casa"], v.get("descricao"), bool(v.get("secreta")))
            item = {"id": vid, "casa": v["casa"], "data": v["data"], "hora": v.get("hora"),
                    "prop": v["prop"] if v.get("prop") in m.props else None,   # sem ficha (uma moção, que é requerimento), fica só o rótulo
                    "rot": self._rot_vot(v), "desc": curto(v.get("descricao"), 220), "ementa": curto(v.get("prop_ementa"), 200),
                    "tp": tipo, "min": votos_necessarios(v["casa"], tipo, v.get("prop")),
                    "res": v.get("resultado"), "s": v["placar"]["sim"], "n": v["placar"]["nao"], "o": v["placar"]["outros"],
                    "og": og, "al": v.get("alinhados"), "base": base or None, "gv": v.get("governo_venceu"),
                    "sec": bool(v.get("secreta")), "pp": {k: x for k, x in pp.items()} if og in ("S", "N") else None, "tm": v.get("temas") or None}
            if self._apelidos().get(v.get("prop")):
                item["ap"] = self._apelidos()[v["prop"]]
            if (self.jogo.get(vid) or {}).get("titulo"):   # o assunto do destaque, da emenda ou do requerimento, que a descrição oficial não diz
                item["tt"] = self.jogo[vid]["titulo"]
            if v.get("reg"):   # votada no registro de outra, a que a Câmara apensou: "PEC 287/2016", no caso da PEC 26/2026
                item["reg"] = rotulo_prop(v["reg"])
            frase, juntas = self.passagem.get(vid) or (None, [vid])
            if vid in self.passagem:   # g: a passagem, que junta as votações da mesma proposição na mesma Casa; k: a ordem dentro dela
                if juntas[0] not in grupos:
                    grupos[juntas[0]] = len(self.frases)
                    self.frases.append(frase)
                item["g"] = grupos[juntas[0]]
                if juntas.index(vid):
                    item["k"] = juntas.index(vid)
            lista.append(item)
            self.ordem_votos[v["casa"]].append(vid)
            det = dict(item)
            for x in ("pp", "g", "tm"):
                det.pop(x, None)
            det.update({"fim": frase, "juntas": len(juntas),
                        "descricao": limpo(v.get("descricao")) or None, "ementa_prop": v.get("prop_ementa"), "url": v.get("url"), "url_api": v.get("url_api"),
                        "orientacoes": [[nome_bancada(b), o] for b, o in v.get("orientacoes") or []], "provisoria": v.get("provisoria", False),
                        "votos": [[pid.split("-", 1)[1], voto, part, uf] for pid, voto, part, uf in vs],
                        "por_partido": {k: dict(c) for k, c in sorted(cont_p.items(), key=lambda x: -sum(x[1].values()))},
                        "governismo_partidos": {k: x for k, x in pp.items()} if og in ("S", "N") else None,
                        "jogo": self.jogo.get(vid), "tipo": DELIBERACOES[tipo][0], "termo": DELIBERACOES[tipo][1], "temas": self._temas(v.get("temas")),
                        # a coleta rápida refaz as votações recentes: da Câmara pela API (provisórias) e do Senado dos últimos 7 dias
                        "fonte": self._fonte(v["casa"], rapida=bool(v.get("provisoria")) or (v["casa"] == "senado" and (v.get("data") or "") >= recentes))})
            gravar(self.saida, f"votacao/{vid}.json", det)
        self.lista_votacoes = lista
        # os votos por partido, que só o gráfico da página de votações usa, vão à parte: a lista também serve à ficha do parlamentar
        gravar(self.saida, "votacoes_partidos.json", {x["id"]: x["pp"] for x in lista if x["pp"]})
        gravar(self.saida, "votacoes.json", {"votacoes": [{k: x for k, x in it.items() if k != "pp" and not (k == "tm" and not x)} for it in lista], "fonte": self._fonte("camara", "senado", rapida=True),
                                             "tipos": {t: v[0] for t, v in DELIBERACOES.items()}, "grupos": GRUPOS_VOTACAO, "passagens": self.frases,
                                             "temas": self._nomes_dos_temas(lista), "definicao": DEFINICAO_GOVERNISMO})
        gravar(self.saida, "temas.json", {"temas": self.nomes_temas, "casas": temas.por_tema(lista), "minimo": temas.MINIMO, "minimo_pessoa": temas.MINIMO_PESSOA,
                                          "definicao": DEFINICAO_GOVERNISMO, "fonte": self._fonte("camara", "senado", rapida=True)})
        self.cont["votacoes"] = len(lista)
        # governismo por partido, ano e Casa (e por trimestre, para a linha da bancada na ficha)
        gp = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0, 0])))
        gt = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: [0, 0])))
        for it in lista:
            if not it["pp"]:
                continue
            for part, (a, n) in it["pp"].items():
                for x in (gp[it["casa"]][part][(it["data"] or "")[:4]], gt[it["casa"]][part][trimestre(it["data"])]):
                    x[0] += a
                    x[1] += n
        self.gov_partidos = {casa: {part: {ano: {"al": a, "n": n, "taxa": round(100 * a / n, 1) if n else None} for ano, (a, n) in sorted(anos.items())}
                                    for part, anos in d.items()} for casa, d in gp.items()}
        self.gov_partidos_tri = gt
        # a mesma conta para a bancada de cada estado na Câmara, com quem ocupava a vaga em cada votação: entra na comparação dos estados
        self.gov_uf = defaultdict(lambda: [0, 0])
        for vid in self.ordem_votos["camara"]:
            og = m.votacoes[vid].get("orient_gov")
            for pid, voto, part, uf in m.votos.get(vid) or [] if og in ("S", "N") else []:
                if voto in REGISTRADOS and uf:
                    self.gov_uf[uf][0] += voto == og
                    self.gov_uf[uf][1] += 1
        gravar(self.saida, "governismo.json", {"partidos": self.gov_partidos, "definicao": DEFINICAO_GOVERNISMO, "fonte": self._fonte("camara", "senado", rapida=True)})

    # ------------------------------------------------------------------ parlamentares
    def _medidas(self):
        """Medidas de cada parlamentar calculadas com os votos nominais do Plenário, para a ficha e a régua da Casa.

        fidelidade: voto igual ao da maioria dos colegas do mesmo partido na mesma votação. Maioria = mais da metade dos
          votos registrados (Sim, Não, Abstenção e Obstrução) dos colegas, sem contar o da própria pessoa; a votação
          entra só se ao menos dois colegas votaram e houve essa maioria. Partido de cada um na data da votação.
        participação: votações nominais em que registrou voto (inclusive abstenção, obstrução e o voto do Presidente)
          ÷ votações nominais realizadas enquanto estava em exercício. Na Câmara a base é o período de exercício; no
          Senado, a lista de cada votação, que traz todos os senadores em exercício.
        governismo por trimestre: a taxa do modelo (tratamento/modelo.py), contada por trimestre."""
        m = self.m
        self.fid = defaultdict(lambda: [0, 0])
        self.part = defaultdict(lambda: [0, 0])
        self.gov_tri = defaultdict(lambda: defaultdict(lambda: [0, 0]))
        self.maioria = {}          # (vid, pid) → voto da maioria dos colegas de partido, quando houve maioria
        deps = [p for p in m.parl.values() if p["casa"] == "camara" and p.get("exercicio")]
        for vid, v in m.votacoes.items():
            vs = m.votos.get(vid) or []
            if not vs:
                continue
            porp = defaultdict(Counter)
            for pid, voto, part, uf in vs:
                if voto in REGISTRADOS:
                    porp[part][voto] += 1
            og, tri = v.get("orient_gov"), trimestre(v.get("data"))
            for pid, voto, part, uf in vs:
                if voto not in REGISTRADOS:
                    continue
                c = porp[part]
                tot = sum(c.values()) - 1
                if tot >= 2:
                    op = next((k for k, n in c.items() if 2 * (n - (k == voto)) > tot), None)
                    if op:
                        self.maioria[(vid, pid)] = op
                        self.fid[pid][0] += voto == op
                        self.fid[pid][1] += 1
                if og in ("S", "N"):
                    x = self.gov_tri[pid][tri]
                    x[0] += voto == og
                    x[1] += 1
            if v["casa"] == "camara":
                votou = {x[0]: x[1] for x in vs}
                for p in deps:
                    if p["id"] in votou or m.em_exercicio_em(p["id"], v["data"]):
                        self.part[p["id"]][1] += 1
                        self.part[p["id"]][0] += votou.get(p["id"], "X") != "X"
            else:
                for pid, voto, part, uf in vs:
                    self.part[pid][1] += 1
                    self.part[pid][0] += voto != "X"

    def _desfecho(self, k, casa, sen=None):
        """Grupo de desfecho de uma proposição de autoria: norma, aprovada (na Casa de origem; segue na outra Casa, no
        Congresso ou na sanção), tramitacao (na Casa de origem), encerrada (arquivada, retirada, prejudicada, rejeitada)
        ou sem (a fonte não informa). sen: o item da lista de autorias do Senado, quando é dela que a proposição vem."""
        if sen is not None:
            sit = (sen.get("situacaoAtual") or "").upper()
            if sen.get("normaGerada") or "NORMA JUR" in sit:
                return "norma"
            if sit.startswith(("REMETIDA À CÂMARA", "REMETIDA À SANÇÃO")) or sit == "APROVADA":
                return "aprovada"
            if sen.get("tramitando") == "Sim":
                return "tramitacao"
            return "encerrada" if sit else "sem"
        fase = self._fase(self.m.props[k])
        if fase in ("Norma jurídica", "Convertida em lei"):
            return "norma"
        origem = "Câmara" if casa == "camara" else "Senado"
        if fase in (origem, "Em tramitação"):
            return "tramitacao"
        if fase in EM_ANDAMENTO:
            return "aprovada"
        return "sem" if fase == "—" else "encerrada"

    def _relatoria(self, k):
        """Em que pé está um projeto que a pessoa relatou na Câmara. A fonte guarda o ÚLTIMO relator, mesmo depois que o
        projeto muda de comissão, é aprovado ou vira lei: só está com a pessoa ("agora") o que espera o parecer dela ou a
        votação dele. Os outros grupos dizem o que veio depois: espera (na Câmara, em outra etapa ou à espera de novo
        relator), aprovada (saiu da Câmara e segue), norma e encerrada."""
        p = self.m.props[k]
        grupo = self._desfecho(k, "camara")
        if grupo in ("tramitacao", "sem") or (grupo == "aprovada" and p["tipo"] in ("MPV", "PLN")):
            return "agora" if (p.get("camara") or {}).get("situacao") in RELATA_AGORA else "espera"
        return grupo

    def _parlamentares(self):
        m = self.m
        self._medidas()
        taxa = lambda a, n: round(100 * a / n, 1) if n else None
        idx = []
        for pid, p in m.parl.items():
            g = p.get("governismo") or {}
            fid, presenca = self.fid.get(pid) or [0, 0], self.part.get(pid) or [0, 0]

            # votos: todos, contra a orientação do Governo e contra a maioria do partido
            meus = self.votos_por_parl.get(pid, [])
            contra_gov = [x for x in meus if m.votacoes[x[0]].get("orient_gov") in ("S", "N") and x[1] in REGISTRADOS and x[1] != m.votacoes[x[0]]["orient_gov"]]
            contra_part = [x for x in meus if self.maioria.get((x[0], pid)) not in (None, x[1]) and x[1] in REGISTRADOS]

            # proposições de autoria, cada uma com o desfecho; vão para a ficha as mais recentes de cada desfecho. Na emenda à Constituição o
            # Senado dá como autores todos os que assinam (27, no mínimo), sem dizer quem só apoia: conta quem assinou primeiro
            todas, apoios = {}, set(self.apoios.get(pid, ()))
            so_apoia = lambda k, primeiro: p["casa"] == "senado" and k.startswith("PEC-") and not primeiro
            if p["casa"] == "senado":
                for x in m.autorias_senado.get(p["cod"]) or []:
                    mm = re.match(r"(\w+) (\d+)/(\d{4})", x.get("identificacao") or "")
                    if not mm:
                        continue
                    k = f"{mm.group(1)}-{int(mm.group(2))}-{mm.group(3)}"
                    k = m.mesma.get(k, k)   # o número de hoje: o PLS 8/2018 é o PL 2142/2025
                    primeiro = (x.get("autoria") or "").replace("Senadora ", "Senador ").startswith(f"Senador {p['nome']}")
                    if so_apoia(k, primeiro):
                        apoios.add(k)
                        continue
                    todas.setdefault(k, {"chave": k, "ementa": curto(x.get("ementa"), 180), "data": x.get("dataApresentacao"), "primeiro": primeiro,
                                         "situacao": x.get("situacaoAtual"), "desfecho": self._desfecho(k, "senado", x),
                                         "senado_url": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{x['codigoMateria']}" if x.get("codigoMateria") else None,
                                         "existe": k in m.props})
            for k, primeiro in self.autorias.get(pid, []):
                if k in todas:
                    continue
                if so_apoia(k, primeiro):
                    apoios.add(k)
                    continue
                pr = m.props[k]
                todas[k] = {"chave": k, "ementa": curto(pr.get("ementa"), 180), "data": pr.get("apresentacao"), "primeiro": primeiro,
                            "situacao": (pr.get("camara") or {}).get("situacao") or (pr.get("senado") or {}).get("situacao"),
                            "desfecho": self._desfecho(k, p["casa"])}
            todas = sorted(todas.values(), key=lambda a: a.get("data") or "", reverse=True)
            desfecho = Counter(a["desfecho"] for a in todas)
            levar = {a["chave"] for a in todas[:AUTORIAS_NA_FICHA]}
            for grupo in desfecho:
                levar |= {a["chave"] for a in [x for x in todas if x["desfecho"] == grupo][:AUTORIAS_NA_FICHA]}
            aut = [a for a in todas if a["chave"] in levar]

            # relatorias na Câmara, do andamento mais recente ao mais antigo; vão para a ficha as mais recentes de cada grupo
            rel = []
            for k in self.relatorias.get(pid, []):
                c = m.props[k].get("camara") or {}
                rel.append({"chave": k, "ementa": curto(m.props[k].get("ementa"), 160), "grupo": self._relatoria(k), "situacao": c.get("situacao"),
                            "data": (c.get("data") or "")[:10] or None, "orgao": c.get("orgao"), "orgao_nome": self.nome_org.get(c.get("orgao"))})
            rel.sort(key=lambda r: r["data"] or "", reverse=True)
            rel_n = Counter(r["grupo"] for r in rel)
            rel = [r for grupo in rel_n for r in [x for x in rel if x["grupo"] == grupo][:None if grupo == "agora" else RELATORIAS_NA_FICHA]]
            n_com = sum(1 for c in p.get("comissoes") or [] if (c.get("cargo") or "") != "Suplente")
            meio = taxa(*fid)

            idx.append({"id": pid, "nome": p["nome"], "partido": p["partido"], "uf": p.get("uf"), "casa": p["casa"],
                        "ex": bool(p.get("em_exercicio")), "gov": g.get("taxa"), "nv": g.get("votos"), "foto": p.get("foto"),
                        "fid": meio, "nf": fid[1], "par": taxa(*presenca), "np": presenca[1], "na": len(todas),
                        "nr": rel_n["agora"] if p["casa"] == "camara" else None, "nc": n_com,
                        "tom": (self.disc_resumo.get(pid) or {}).get("apoio"), "tav": (self.disc_resumo.get(pid) or {}).get("avaliam")})
            trimestres = []
            bancada = (self.gov_partidos_tri.get(p["casa"]) or {}).get(p["partido"]) or {}
            for t in sorted(set(self.gov_tri.get(pid, {})) | (set(bancada) if self.gov_tri.get(pid) else set())):
                a, n = (self.gov_tri.get(pid) or {}).get(t, [0, 0])
                ba, bn = bancada.get(t, [0, 0])
                trimestres.append({"t": t, "al": a, "n": n, "taxa": taxa(a, n), "b_n": bn, "b_taxa": taxa(ba, bn)})
            ficha, traj = dict(p), self.traj.get(pid)
            if p.get("mesa"):
                ficha["mesa"] = {k: p["mesa"][k] for k in ("cargo", "desde")}
            mandato = [{"data": (e["data"] or "")[:10], "texto": movimento_mandato(e.get("descricao"), p.get("sexo"))} for e in p.get("eventos") or []]
            ficha.update({"eventos": [e for i, e in enumerate(mandato) if e["texto"] and e not in mandato[:i]][-12:], "votos": self._votos_em_fila(pid, p["casa"]), "n_votos_contra_governo": len(contra_gov), "n_votos_contra_partido": len(contra_part),
                          "autorias": aut, "n_autorias": len(todas), "n_primeiro_autor": sum(1 for a in todas if a["primeiro"]),
                          "n_apoios": len(apoios - {a["chave"] for a in todas}),
                          "desfecho": dict(desfecho), "relatorias": rel, "relatorias_n": dict(rel_n), "n_comissoes_titular": n_com,
                          "autorias_ano": sorted([a, n, sum(1 for x in todas if x["primeiro"] and (x.get("data") or "")[:4] == a)] for a, n in Counter((x.get("data") or "")[:4] for x in todas).items() if a),
                          "autorias_tipo": Counter(x["chave"].split("-")[0] for x in todas).most_common(),
                          "fidelidade": {"iguais": fid[0], "votos": fid[1], "taxa": meio},
                          "participacao": {"votou": presenca[0], "votacoes": presenca[1], "taxa": taxa(*presenca)},
                          "governismo_trimestre": trimestres,
                          "fonte": self._fonte(p["casa"]) if p["casa"] else None,
                          "governismo_partido": self._gov_partido(p["casa"], p["partido"]),
                          "discursos": self._disc_ficha(pid, p), "trajetoria": traj and traj | {"k": com_saida(traj["k"], p)},
                          "emendas": self.em.get("parl", {}).get(pid), "municipios": self.mun.get("parl", {}).get(pid)})
            if pid in self.man["parl"]:
                ficha["manchetes"] = self.man["parl"][pid]
            gravar(self.saida, f"parlamentar/{pid}.json", ficha)
        idx.sort(key=lambda x: chave_busca(x["nome"]))
        gravar(self.saida, "parlamentares.json", {"parlamentares": idx, "reguas": reguas(idx), "minimo_votos": MINIMO_VOTOS_REGUA,
                                                  "fonte": self._fonte("camara", "senado")})
        self.cont["parlamentares"] = len(idx)
        self._dica_parlamentares()

    # ------------------------------------------------------------------ discursos e tom
    def _discursos(self):
        """discursos/<pid>.json com a lista de cada parlamentar; o resumo do tom vai para a ficha e o partido."""
        m = self.m
        self.disc_resumo = {}
        self.tom_metodo = getattr(m, "tom_metodo", None)
        casa_nome = {"camara": "Câmara dos Deputados", "senado": "Senado Federal"}
        md = self.fontes_meta.get("discursos") or {}
        # cada Casa tem a data da própria coleta: se uma não respondeu, vale o dado anterior dela, com a data dele
        self.data_disc = {c: ((md.get("resumo") or {}).get(c) or {}).get("atualizado_em") or md.get("atualizado_em") for c in ("camara", "senado")}
        for pid, itens in m.discursos.items():
            p = m.parl.get(pid)
            if not p:
                continue
            lista = [disc.item(it, m.tom) for it in itens]
            r = disc.resumo(lista)
            self.disc_resumo[pid] = r
            fonte = {"fontes": [casa_nome[p["casa"]]], "atualizado_em": self.data_disc.get(p["casa"]), "ids": ["discursos"]}
            gravar(self.saida, f"discursos/{pid}.json", {"id": pid, "nome": p["nome"], "itens": list(reversed(lista)),
                                                         "resumo": r, "fonte": fonte, "metodo": self.tom_metodo})
            self.cont["discursos"] += len(lista)
            self.cont["discursos_com_tom"] += r["rotulados"]
        # média do tom por partido e Casa, entre os parlamentares em exercício
        grupos = defaultdict(list)
        for pid, p in m.parl.items():
            if p.get("em_exercicio") and pid in self.disc_resumo:
                grupos[(p["casa"], p["partido"])].append(self.disc_resumo[pid])
        self.tom_partido = {k: disc.media_partido(v) for k, v in grupos.items()}

    def _disc_ficha(self, pid, p):
        r = self.disc_resumo.get(pid)
        if not r:
            return None
        return dict(r, partido=self.tom_partido.get((p["casa"], p["partido"])), minimo=disc.MINIMO_AVALIAM,
                    fonte={"fontes": ["Câmara dos Deputados" if p["casa"] == "camara" else "Senado Federal"],
                           "atualizado_em": self.data_disc.get(p["casa"]), "ids": ["discursos"]})

    def _votos_em_fila(self, pid, casa):
        """Todos os votos da pessoa, uma letra por votação nominal da Casa, na ordem de votacoes.json (da mais recente à mais antiga); o ponto
        é a votação de quando não estava em exercício. v = o voto; m = o da maioria dos colegas de partido, quando houve; p = [posição,
        partido] a cada troca; u = a votação mais recente, para o site saber que os dois arquivos são da mesma coleta."""
        meus, ordem, partidos = self.voto_em.get(pid) or {}, self.ordem_votos.get(casa) or [], []
        if not meus:
            return None
        for i in sorted(meus):
            if not partidos or partidos[-1][1] != meus[i][1]:
                partidos.append([i, meus[i][1]])
        return {"v": "".join(meus[i][0] if i in meus else "." for i in range(len(ordem))),
                "m": "".join(self.maioria.get((vid, pid)) or "." for vid in ordem), "p": partidos, "u": ordem[0]}

    def _dica_parlamentares(self):
        """parlamentares_dica.json: o que a dica sobre o nome de um parlamentar mostra (site/js/painel.js). Só dado das
        Casas e do TSE, numa linha por parlamentar; o texto é montado no site com regra fixa."""
        itens, preside = {}, {pid: o["sigla"] for pid, o in self._presidentes()}
        for pid, p in self.m.parl.items():
            g = p.get("governismo") or {}
            gp = self._gov_partido(p["casa"], p["partido"]) if g.get("votos") else {}
            itens[pid] = [p["nome"], p["casa"], p.get("sexo"), p.get("partido"), p.get("uf"), 1 if p.get("em_exercicio") else 0,
                          None if p.get("em_exercicio") else _fora_de_exercicio(p.get("situacao")), g.get("taxa"), g.get("votos") or 0,
                          gp.get("taxa"), cargo_de_destaque(p, preside.get(pid)), composicao_2027(p, self.traj.get(pid)), 1 if pid in self.fotos else 0]
        datas = {f: (self.fontes_meta.get(f) or {}).get("atualizado_em") for f in ("camara", "senado", "tse")}
        gravar(self.saida, "parlamentares_dica.json", {
            "campos": ["nome", "casa", "sexo", "partido", "uf", "em_exercicio", "situacao", "governismo", "votos_com_orientacao",
                       "governismo_bancada", "cargo", "composicao_2027", "foto"],
            "itens": itens, "datas": datas})
        self.cont["fotos"] = sum(1 for x in itens.values() if x[-1])

    def _gov_partido(self, casa, part):
        d = (self.gov_partidos.get(casa) or {}).get(part) or {}
        a = sum(x["al"] for x in d.values())
        n = sum(x["n"] for x in d.values())
        return {"taxa": round(100 * a / n, 1) if n else None, "al": a, "n": n}

    # ------------------------------------------------------------------ partidos
    @staticmethod
    def _trocas(p, desde=POSSE_LEGISLATURA):
        """[(de, para, data)] das trocas de partido de um parlamentar a partir de `desde`."""
        hist = p.get("partidos") or []
        return [(a["sigla"], b["sigla"], b["desde"]) for a, b in zip(hist, hist[1:])
                if a["sigla"] != b["sigla"] and (b.get("desde") or "") >= desde and (a["sigla"] or "").upper() not in SIGLAS_EXTINTAS]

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
                titulo = "Líder"
                if casa == "camara":
                    lider, titulo = (info.get("camara") or {}).get("lider"), (info.get("camara") or {}).get("lider_titulo")
                else:
                    lider = next((l["pid"] for l in m.liderancas if l["casa"] == "SF" and l["partido"] == s and l.get("sigla_tipo") == "L"
                                  and (l.get("sigla_unidade") or "") in ("P", "PA", "PART")), None)
                if (m.parl.get(lider) or {}).get("partido") != s or not m.parl[lider].get("em_exercicio"):
                    lider = None   # a fonte ainda lista como líder quem já saiu do partido ou do mandato
                casas[casa] = {"bancada": len(membros), "membros": [{"id": p["id"], "nome": p["nome"], "uf": p.get("uf"),
                                                                     "gov": (p.get("governismo") or {}).get("taxa"), "nv": (p.get("governismo") or {}).get("votos"),
                                                                     "tom": (self.disc_resumo.get(p["id"]) or {}).get("apoio"),
                                                                     "tav": (self.disc_resumo.get(p["id"]) or {}).get("avaliam"),
                                                                     "tl": (self.disc_resumo.get(p["id"]) or {}).get("lidos"),
                                                                     "tc": (self.disc_resumo.get(p["id"]) or {}).get("cont")} for p in membros],
                               "lider_uf": (m.parl.get(lider) or {}).get("uf"),
                               "tom": self.tom_partido.get((casa, s)),
                               "lider": lider, "lider_nome": (m.parl.get(lider) or {}).get("nome"), "lider_titulo": titulo if lider else None,
                               "governismo": self._gov_partido(casa, s), "governismo_ano": (self.gov_partidos.get(casa) or {}).get(s) or {},
                               "bloco": self._bloco(casa, s)}
            # entradas e saídas na legislatura (Câmara, pelo histórico)
            mov = []
            for p in m.parl.values():
                mov += [{"id": p["id"], "nome": p["nome"], "casa": p["casa"], "uf": p.get("uf"), "de": de, "para": para, "data": dia}
                        for de, para, dia in self._trocas(p) if s in (de, para)]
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
                     "logo": (info.get("camara") or {}).get("logo"), "fonte": self._fonte("camara", "senado", "tse"),
                     "fonte_tom": self._fonte("discursos"), "metodo_tom": self.tom_metodo, "minimo_tom": disc.MINIMO_AVALIAM,
                     "minimo_partido_tom": disc.MINIMO_PARTIDO, "emendas": self.em.get("partido", {}).get(s),
                     "prefeitos": self.mun.get("partido", {}).get(s)}
            if not casas["camara"]["bancada"] and not casas["senado"]["bancada"] and not ficha["eleitos_2027"]["camara"] and not ficha["eleitos_2027"]["senado"]:
                continue
            self.fichas_partidos[s] = ficha
            gravar(self.saida, f"partido/{_arq(s)}.json", ficha)
        self.cont["partidos"] = len(self.fichas_partidos)
        # os partidos lado a lado: a ficha usa para dizer a posição de cada um, sem abrir as outras fichas
        gravar(self.saida, "partidos.json", {
            "campos": ["sigla", "nome", "camara", "senado", "camara_2027", "senado_2027", "gov_camara", "gov_senado", "prefeitos", "habitantes"],
            "linhas": [[s, f["nome"], f["casas"]["camara"]["bancada"], f["casas"]["senado"]["bancada"], f["eleitos_2027"]["camara"], f["eleitos_2027"]["senado"],
                        f["casas"]["camara"]["governismo"]["taxa"], f["casas"]["senado"]["governismo"]["taxa"], (f["prefeitos"] or {}).get("n"), (f["prefeitos"] or {}).get("pop")]
                       for s, f in self.fichas_partidos.items()],
            "fonte": self._fonte("camara", "senado", "tse")})

    def _bloco(self, casa, s):
        blocos = self.m.blocos_camara if casa == "camara" else self.m.blocos_senado
        for b in blocos or []:
            if s in b["partidos"]:
                return b.get("apelido") or b["nome"]
        return None

    # ------------------------------------------------------------------ bancadas
    def _lideres(self):
        """Quem fala pelo governo, pela maioria, pela minoria e pela oposição na Câmara, no Senado e no Congresso, uma vez cada um.
        O Senado lista os líderes do Congresso com um código próprio mesmo quando são deputados: vale a ficha do deputado."""
        m, papeis, casas = self.m, ("Governo", "Maioria", "Minoria", "Oposição"), ("camara", "senado", "congresso")
        deputados = {chave_busca(p["nome"]): p["id"] for p in m.parl.values() if p["casa"] == "camara" and p.get("em_exercicio")}
        achados = [(l["bancada"] or "", l["pid"]) for l in m.lideres_camara if l["titulo"] == "Líder"]
        for l in m.liderancas:
            if l["casa"] in ("SF", "CN") and l.get("sigla_tipo") == "L":
                pid = l["pid"] if (m.parl.get(l["pid"]) or {}).get("em_exercicio") else deputados.get(chave_busca(l["nome"] or ""), l["pid"])
                achados.append((l["unidade"] or "", pid))
        out = {}
        for unidade, pid in achados:
            papel = next((x for x in papeis if re.search(rf"\b{x}\b", unidade)), None)
            p = m.parl.get(pid)
            if not papel or not p:
                continue
            casa = "congresso" if re.search(r"\bCN\b|Congresso", unidade) else "camara" if re.search(r"\bCD\b|Câmara", unidade) else "senado"
            out.setdefault((papel, casa, p["id"]), {"papel": papel, "casa": casa, "id": p["id"], "nome": p["nome"], "partido": p["partido"], "uf": p.get("uf")})
        return sorted(out.values(), key=lambda x: (papeis.index(x["papel"]), casas.index(x["casa"]), x["nome"]))

    @staticmethod
    def _faixa(membros):
        """O voto com o governo de cada um da bancada que está no cargo e tem MINIMO_VOTOS_REGUA votos ou mais: v = as porcentagens, da menor
        para a maior; min e max = [id, nome, estado, %] de quem menos e de quem mais acompanhou a orientação."""
        l = sorted((x for x in membros or [] if x["gov"] is not None and (x["nv"] or 0) >= MINIMO_VOTOS_REGUA), key=lambda x: x["gov"])
        if not l:
            return None
        um = lambda x: [x["id"], x["nome"], x["uf"], x["gov"]]
        return {"v": [x["gov"] for x in l], "min": um(l[0]), "max": um(l[-1])}

    def _bancadas(self):
        m = self.m
        out = {"liderancas": self._lideres()}
        lider_do_bloco = {l["bancada"]: l["pid"] for l in m.lideres_camara if l["titulo"] == "Líder"}
        lider_do_bloco.update({l["bloco"]: l["pid"] for l in m.liderancas if l["casa"] == "SF" and l.get("sigla_tipo") == "L" and l.get("bloco")})

        def lider(nome):
            p = m.parl.get(lider_do_bloco.get(nome))
            return {"id": p["id"], "nome": p["nome"], "partido": p["partido"]} if p and p.get("em_exercicio") else None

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
                                 "lider_nome": f.get("lider_nome"), "lider_titulo": f.get("lider_titulo"), "lider_uf": f.get("lider_uf"), "bloco": f.get("bloco"), "gov": (f.get("governismo") or {}).get("taxa"),
                                 "faixa": self._faixa(f.get("membros")), "ficha": s in self.fichas_partidos})
            if casa == "camara":
                # um bloco pode ter uma federação dentro do nome ("UNIÃO, PP, …, Federação PSDB CIDADANIA, PODE") e continua sendo bloco
                blocos = [{"nome": b["nome"], "partidos": b["partidos"], "tipo": "Federação" if b["nome"].startswith("Federação") and "," not in b["nome"] else "Bloco",
                           "cadeiras": sum(atual.get(x, 0) for x in b["partidos"]), "pelo_nome": b.get("pelo_nome"), "lider": lider(b["nome"])} for b in m.blocos_camara]
            else:
                blocos = [{"nome": b.get("apelido") or b["nome"], "nome_oficial": b["nome"], "partidos": b["partidos"], "tipo": "Bloco",
                           "cadeiras": sum(atual.get(x, 0) for x in b["partidos"]), "lider": lider(b["nome"])} for b in m.blocos_senado if b["partidos"]]
            mov = []
            desde = (self.hoje - dt.timedelta(days=180)).isoformat()
            for p in m.parl.values():
                if p["casa"] != casa:
                    continue
                mov += [{"id": p["id"], "nome": p["nome"], "de": de, "para": para, "data": dia, "uf": p.get("uf")} for de, para, dia in self._trocas(p, desde)]
            mov.sort(key=lambda x: x["data"] or "", reverse=True)
            fora = []
            if casa == "camara":
                for p in m.parl.values():
                    ult = ultima_saida(p.get("eventos")) if p["casa"] == "camara" and not p.get("em_exercicio") else None
                    if ult and (ult.get("data") or "")[:10] >= desde:
                        fora.append({"id": p["id"], "nome": p["nome"], "partido": p["partido"], "uf": p.get("uf"), "data": ult["data"][:10],
                                     "motivo": movimento_mandato(ult.get("descricao"), p.get("sexo")) or "Saiu do exercício", "registro": ult.get("descricao")})
                fora.sort(key=lambda x: x["data"], reverse=True)
            out[casa] = {"total": total, "em_exercicio": sum(atual.values()), "partidos": partidos, "blocos": blocos,
                         "mudancas": mov, "afastamentos": fora[:40], "eleitos_total": sum(eleitos.values()),
                         "suplentes_2027": getattr(m, "suplentes_2027", []) if casa == "senado" else [],
                         "fonte": self._fonte(casa), "fonte_eleitos": self._fonte("tse")}
        gravar(self.saida, "bancadas.json", out | {"minimo_votos": MINIMO_VOTOS_REGUA})

    # ------------------------------------------------------------------ comissões
    def _presidentes(self):
        """(parlamentar, comissão) de cada presidência de comissão permanente. A Câmara diz isso no cargo do membro; o Senado, na mesa da comissão."""
        for o in self.m.orgaos.values():
            for x in o["membros"]:
                if (x.get("cargo") or "").startswith("Presidente") or x.get("cargo_mesa") == "Presidente":
                    yield x["pid"], o
                    break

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
    def _dona(self, p):
        """De quem é a situação. O projeto de lei de conversão é o texto de uma medida provisória, e a Câmara para de atualizar o
        registro dele: quando a MP já foi votada, vale a situação dela. Nos outros casos, a da própria proposição."""
        mp = self.m.props.get(p.get("mp"))
        return mp if mp and self._fase(mp) != "Em tramitação" else p

    def _fase(self, p):
        if p.get("virou"):   # renumerada: segue no registro novo
            return "Encerrada"
        dona = self._dona(p)
        if dona is not p:
            fase = self._fase(dona)
            return "Norma jurídica" if fase == "Convertida em lei" else fase
        c, s, cn = p.get("camara") or {}, p.get("senado") or {}, p.get("congresso") or {}
        sit = " ".join(x for x in (c.get("situacao"), s.get("situacao"), cn.get("situacao")) if x).lower()
        if p["tipo"] == "MPV":
            mp = self.mpv_por_chave.get(p["chave"])
            fase = fase_da_mp(sit, cn.get("situacao"), cn.get("norma"), mp["tramitando"] if mp else cn.get("tramitando"))
        else:
            fase = fase_do_projeto(p["tipo"], c, s, cn, (self.m.vetos_totais.get(p["chave"]) or {}).get("resultado"))
        # o Congresso já conta o prazo de sanção, mas o registro da Casa ainda não mudou (em 23/12/2026, 35 dos 56 projetos)
        if fase in EM_ANDAMENTO and self._na_sancao(p["chave"]):
            return "Sanção"
        # e o contrário: a Casa parou em "Aguardando Sanção" e o prazo, de 15 dias úteis, já passou há muito (PLV 10/2023)
        ult = max((x.get("data") or x.get("data_situacao") or "")[:10] for x in (c, s, cn))
        return "—" if fase == "Sanção" and getattr(self.m, "prazos", None) and ult < (self.hoje - dt.timedelta(days=45)).isoformat() else fase

    def _com_ficha(self, *numeros):
        """A chave da ficha de uma proposição, por qualquer dos números dela ("PL 6124/2026", "PL 8841/2017"); None se não há ficha."""
        for k in filter(None, map(chave_no_texto, numeros)):
            k = self.m.mesma.get(k, k)
            if k in self.m.props:
                return k
        return None

    def _na_sancao(self, k):
        """O prazo de sanção ou veto que corre para a proposição, se houver."""
        if self._sancao_por_chave is None:
            self._sancao_por_chave = {x["chave"]: x for x in self._ler_prazos()[0] if x["chave"] and not x["resolvido"] and "SANÇÃO" in (x["situacao"] or "").upper()}
        return self._sancao_por_chave.get(k)

    def _situacao(self, p, fase):
        """A situação que acompanha a fase; na sanção, a do Congresso, que conta o prazo; no veto total, a do veto."""
        if p.get("virou"):
            return "Transformado em nova proposição"
        p = self._dona(p)
        z = self._na_sancao(p["chave"]) if fase == "Sanção" else None
        v = self.m.vetos_totais.get(p["chave"])
        if v and fase == VETO_TOTAL[v["resultado"]][0]:
            return VETO_TOTAL[v["resultado"]][1]
        return z["situacao"] if z else situacao_da_fase(p["tipo"], fase, p.get("camara"), p.get("senado"), p.get("congresso"))

    def _proposicoes(self):
        m = self.m
        mpv = {x["chave"]: x for x in m.mpvs} if hasattr(m, "mpvs") else {}
        vetos = {k: v for k, v in m.vetos_totais.items() if v["resultado"] != "pendente"}   # os já votados, com o resultado e a data
        vetos |= {v["materia_vetada"]: {"num": f'{v["numero"]}/{v["ano"]}', "url": v["url"], "total": v["total"], "tranca": v["sobrestamento"]} for v in getattr(m, "vetos", []) if v.get("materia_vetada")}
        fatias = defaultdict(dict)
        carteira = []
        for k, p in m.props.items():
            vot = [{"id": vid, "casa": m.votacoes[vid]["casa"], "data": m.votacoes[vid]["data"], "desc": curto(m.votacoes[vid].get("descricao"), 160),
                    "tp": tipo_votacao(m.votacoes[vid]["casa"], m.votacoes[vid].get("descricao"), bool(m.votacoes[vid].get("secreta"))),
                    "res": m.votacoes[vid].get("resultado"), "s": m.votacoes[vid]["placar"]["sim"], "n": m.votacoes[vid]["placar"]["nao"],
                    "og": m.votacoes[vid].get("orient_gov"), "al": m.votacoes[vid].get("alinhados")}
                   for vid in sorted(set(p.get("votacoes") or []), key=lambda v: (m.votacoes[v]["data"] or "", m.votacoes[v]["casa"], m.votacoes[v].get("ordem") or 0, m.votacoes[v].get("hora") or "", v))]
            for v in vot:
                v["rot"] = DELIBERACOES[v["tp"]][0]
                if (self.jogo.get(v["id"]) or {}).get("titulo"):
                    v["tt"] = self.jogo[v["id"]]["titulo"]
            rel = (p.get("camara") or {}).get("relator")
            reg = {k2: p.get(k2) for k2 in ("chave", "tipo", "numero", "ano", "descricao_tipo", "ementa", "apresentacao", "executivo", "autores",
                                            "n_autores", "camara", "senado", "congresso", "tramitacao", "relator_texto", "inteiro_teor")}
            reg["senado"] = {kk: vv for kk, vv in (p.get("senado") or {}).items() if kk != "ids"} or None
            dona = self._dona(p)
            reg["congresso"] = (m.props.get(p.get("mp")) or p).get("congresso")
            # até seis autores por extenso; a emenda à Constituição, que pede 171 assinaturas, mostra os três primeiros e quantos mais
            reg["autores"] = [{kk: (curto(vv, 140) if kk == "nome" else vv) for kk, vv in a.items() if vv} for a in p["autores"][: 6 if p["n_autores"] <= 6 else 3]]
            if reg.get("camara"):
                reg["camara"] = {kk: (curto(vv, 300) if kk == "despacho" else vv) for kk, vv in reg["camara"].items() if kk != "url"}
            if reg.get("tramitacao"):
                # o despacho da Câmara vem com quebras de linha em HTML ("...<br/>Regime de Tramitação: ...")
                reg["tramitacao"] = [{kk: (limpo(vv) if kk in ("descricao", "situacao", "despacho") and vv else vv) for kk, vv in t.items() if vv != "<Não Definido>"}
                                     for t in reg["tramitacao"][-80:]]
            reg["votacoes"] = vot
            reg["orgaos"] = self._orgaos([(reg.get("camara") or {}).get("orgao")] + [t.get("orgao") for t in reg.get("tramitacao") or []])
            reg["fase"] = self._fase(p)
            reg["sit"] = self._situacao(p, reg["fase"])
            reg["temas"] = self._temas(p.get("temas"))
            z = self._na_sancao(dona["chave"])
            reg["sancao"] = {"inicio": z["inicio"], "fim": z["fim"], "url": z["url"]} if z else None
            reg["veto"] = vetos.get(dona["chave"])   # o que o Congresso ainda não votou ou, no veto total, como ele terminou
            reg["apelido"], reg["origem"], reg["mp"] = p.get("apelido"), p.get("origem"), p.get("mp")
            reg["outros"], reg["virou"] = [*(p.get("foi") or []), *(p.get("outros") or [])], p.get("virou")
            junto = apensada_a((p.get("camara") or {}).get("despacho"))
            reg["junto"] = junto and [junto, self._com_ficha(junto)]
            lei = (dona.get("congresso") or {}).get("norma") or (dona.get("senado") or {}).get("norma")
            reg["norma"], reg["norma_data"] = norma_curta(lei), data_da_norma(lei)
            reg["relator_nome"] = (m.parl.get(rel) or {}).get("nome") if rel else None
            reg["mpv"] = mpv.get(p.get("mp") or k)
            reg["fonte"] = self._fonte(*([f for f, x in (("camara", p.get("camara")), ("senado", p.get("senado")), ("congresso", p.get("congresso"))) if x] or ["camara"]))
            reg.pop("fonte", None)
            reg["manchetes"] = self.man["prop"].get(k)
            reg["supremo"] = self.sup_prop.get(k)
            fatias[p["numero"] % N_FATIAS][k] = {kk: vv for kk, vv in reg.items() if vv not in (None, [], {})}
            # mensagem (MSC) fica fora: é tratado ou acordo, e aqui só há as que foram a voto ou estão na pauta
            if p.get("executivo") and p["tipo"] != "MSC" and (p["ano"] >= self.m.cfg["ano_inicial"] or reg["fase"] in EM_ANDAMENTO):
                c = p.get("camara") or {}
                cn = p.get("congresso") or {}
                ult = max([x for x in (c.get("data"), (p.get("senado") or {}).get("data"), cn.get("data_situacao"), cn.get("data")) if x] or [""])
                carteira.append({"chave": k, "tipo": p["tipo"], "ano": p["ano"], "ementa": curto(p.get("ementa"), 220), "apres": p.get("apresentacao"),
                                 # a situação é a da Casa em que a proposição está; a da Câmara para no envio ao Senado ou ao Congresso
                                 "fase": reg["fase"], "sit": reg["sit"], "apelido": reg["apelido"], "norma": reg["norma"], "sancao": z["fim"] if z else None,
                                 "orgao": c.get("orgao"), "ult": ult[:10] if ult else None, "regime": c.get("regime"),
                                 "relator": rel, "relator_nome": reg["relator_nome"], "relator_texto": p.get("relator_texto"),
                                 "prazo": (mpv.get(k) or {}).get("prazo_fim"), "nvot": len(vot),
                                 "ult_tram": curto(((p.get("tramitacao") or [{}])[-1]).get("descricao"), 120) if p.get("tramitacao") else None, **self._temas_de(k)})
        for outro, k in m.mesma.items():   # quem chega pelo número antigo ("PL 8841/2017") vai para a ficha do atual
            fatias[int(outro.split("-")[1]) % N_FATIAS][outro] = {"ficha": k}
        for n, d in fatias.items():
            gravar(self.saida, f"prop/{n}.json", d)
        carteira.sort(key=lambda x: (x["ult"] or "", x["chave"]), reverse=True)
        gravar(self.saida, "proposicoes.json", {"proposicoes": carteira, "orgaos": self._orgaos(x["orgao"] for x in carteira), "temas": self._nomes_dos_temas(carteira),
                                                "fonte": self._fonte("camara", "senado", "congresso", rapida=True), "fatias": N_FATIAS})
        self.carteira = carteira
        self.cont["proposicoes"] = len(m.props)
        self.cont["carteira_executivo"] = len(carteira)

    # ------------------------------------------------------------------ o que se votou na semana
    # Peso de cada tipo de decisão da Câmara para escolher a que resume o dia (a mais importante primeiro).
    PESO_DELIB = {"turno2": 0, "emendas_senado": 1, "texto": 2, "texto_base": 3, "turno1": 4, "parecer": 5, "pressupostos": 6, "recurso": 7,
                  "urgencia": 8, "emenda": 9, "destaque": 10, "preferencia": 11, "intersticio": 12, "requerimento": 13, "redacao": 14, "outro": 15}
    PESO_TIPO = {"PEC": 0, "MPV": 1, "PLP": 2, "PLN": 3, "VET": 4, "PL": 5, "PLC": 5, "PLS": 5, "PDL": 6, "PDC": 6, "PDS": 6}

    def _semanas(self):
        """O que o Plenário da Câmara, o do Senado e as sessões conjuntas decidiram, semana a semana (segunda a domingo).

        Cada proposição aparece uma vez por semana, com as decisões de cada Casa na ordem em que aconteceram, o texto
        oficial de cada uma e, quando houve votação nominal, o placar e o caminho para a votação. Nada é escrito por IA:
        o tipo da decisão sai de regra fixa sobre a descrição oficial (recortes/leitura.py) e o resumo da proposição, que
        a página mostra quando existe, foi escrito e conferido antes (ferramentas/resumos). semanas.json lista as semanas
        com decisão; uma semana sem sessão deliberativa (o recesso) não tem arquivo, e a página diz isso."""
        m = self.m
        evs = getattr(m, "deliberacoes", None)
        if evs is None:
            return
        por_semana = defaultdict(lambda: defaultdict(list))
        for e in evs:
            d = dt.date.fromisoformat(e["data"])
            por_semana[segunda(d).isoformat()][e["k"]].append(e)
        conhecidas = getattr(m, "conhecidas", {})
        situacoes = {}
        def situacao(k):
            if k not in situacoes:
                p = m.props.get(k)
                if p is None:
                    situacoes[k] = (None, None, None, None)
                else:
                    fase = self._fase(p)
                    sit = self._situacao(p, fase)
                    # a data é a da Casa que informa a situação: a página só mostra a situação se ela for posterior às
                    # decisões da semana (a Câmara leva dias para registrar o que o Senado decidiu, por exemplo)
                    c, sn, cn = p.get("camara") or {}, p.get("senado") or {}, p.get("congresso") or {}
                    casa, data = next(((ca, d) for ca, x, d in (("camara", c.get("situacao"), c.get("data")), ("senado", sn.get("situacao"), sn.get("data")),
                                                                ("congresso", cn.get("situacao"), cn.get("data_situacao"))) if x and x == sit), (None, None))
                    z = self._na_sancao(k) if fase == "Sanção" else None
                    if z:
                        casa, data = "congresso", z["inicio"]
                    situacoes[k] = (fase, sit, (data or "")[:10] or None, casa)
            return situacoes[k]
        def placar(vids):
            out = []
            for vid in vids:
                v = m.votacoes.get(vid)
                if v:
                    out.append({"id": vid, "s": v["placar"]["sim"], "n": v["placar"]["nao"], "o": v["placar"]["outros"], "og": v.get("orient_gov"),
                                "secreta": bool(v.get("secreta")) or None})
            return out
        indice = []
        semanas = sorted(por_semana)
        for i, sem in enumerate(semanas):
            materias = []
            for k, lst in por_semana[sem].items():
                # nas duas Casas no mesmo dia, a hora não diz a ordem (a do Senado é a da abertura da sessão): quem manda o texto à outra vem antes
                antes = {}
                for d in {e["data"] for e in lst if e["casa"] == "camara"} & {e["data"] for e in lst if e["casa"] == "senado"}:
                    manda = [c for c, fim in (("camara", " ao Senado"), ("senado", " à Câmara"))
                             if (self._frase(c, k, [e for e in lst if e["data"] == d and e["casa"] == c]) or ["", ""])[1].endswith(fim)]
                    if len(manda) == 1:
                        antes[d] = manda[0]
                lst.sort(key=lambda e: (e["data"], e["casa"] != antes.get(e["data"], e["casa"]), e.get("hora") or "", e["id"]))
                casas = [{"casa": c, "ev": [], "dec": parte} for c, parte in passagens(lst)]   # Câmara, depois Senado, depois Câmara de novo
                for atual, e in ((c, e) for c in casas for e in c["dec"]):
                    x = {"d": e["data"], "h": e.get("hora"), "t": e.get("tipo"), "r": e.get("res"), "x": limpo(e.get("texto")), "v": placar(e.get("vid") or [])}
                    for a, b in (("reg", "reg"), ("cita", "cita"), ("linhas", "l"), ("destino", "dest"), ("sessao", "s"), ("papel", "p")):
                        if e.get(a):
                            x[b] = [limpo(y) for y in e[a]] if a == "linhas" else e[a]
                    atual["ev"].append({kk: vv for kk, vv in x.items() if vv not in (None, [], "")})
                for c in casas:
                    c["fim"] = self._frase(c["casa"], k, c.pop("dec"))
                    cod = (c["fim"] or [""])[0]
                    c["decide"] = cod in ("aprovado", "rejeitado", "veto")   # um requerimento aprovado é só um passo
                    if c["casa"] == "camara":
                        princ = min(c["ev"], key=lambda x: (self.PESO_DELIB.get(x.get("t"), 20), x.get("r") != cod, x["d"], x.get("h") or ""))
                        c["principal"] = c["ev"].index(princ)
                tipo = k.split("-")[0]
                cid = (conhecidas.get(k) or {}).get("camara_id")
                url_sen = next((e.get("url") for e in lst if e.get("url")), None)
                p, vetada = m.props.get(k) or {}, self._vetada(k, (conhecidas.get(k) or {}).get("ementa"))
                fase, sit, sit_data, sit_casa = situacao(k)
                reg = next((e["reg"] for e in lst if e.get("reg")), None)
                materias.append({
                    "k": k, "rot": rotulo_prop(k), "tipo": tipo, "na_base": k in m.props, "exec": bool(p.get("executivo")) or None,
                    "ementa": curto((conhecidas.get(k) or {}).get("ementa") or p.get("ementa"), 400) or None,
                    "fase": fase, "sit": sit, "sit_data": sit_data, "sit_casa": sit_casa,
                    "url_camara": f"https://www.camara.leg.br/propostas-legislativas/{cid}" if cid else None,
                    "url_senado": url_sen or ((p.get("senado") or {}).get("url")),
                    "materia": vetada, "ap": self._apelidos().get(vetada or k), "reg": reg, "decide": any(c["decide"] for c in casas), "casas": casas,
                    # grupo: decidida (o Plenário aprovou ou rejeitou o texto), passo (urgência, requerimento, matéria retirada
                    # ou adiada) e outra (resolução do Senado, mensagem, ofício: matérias internas de uma Casa)
                    "grupo": "outra" if tipo not in self.PESO_TIPO else "decidida" if any(c["decide"] for c in casas) else "passo",
                    "ordem": [0 if any(c["decide"] for c in casas) else 1, self.PESO_TIPO.get(tipo, 9), lst[0]["data"], lst[0].get("hora") or ""]})
            materias.sort(key=lambda x: (("decidida", "passo", "outra").index(x["grupo"]), x.pop("ordem")))
            materias = [{kk: vv for kk, vv in x.items() if vv not in (None, [], "")} for x in materias]
            fim = (dt.date.fromisoformat(sem) + dt.timedelta(days=6)).isoformat()
            cont = Counter()
            for x in materias:
                cont["materias"] += 1
                cont["decididas"] += 1 if x.get("decide") else 0
                for c in x["casas"]:
                    cont[c["casa"]] += len(c["ev"])
                    cont["nominais"] += sum(len(e.get("v") or []) for e in c["ev"])
            dias = sorted({e["data"] for lst in por_semana[sem].values() for e in lst})
            gravar(self.saida, f"semana/{sem}.json", {
                "semana": sem, "fim": fim, "dias": dias, "anterior": semanas[i - 1] if i else None,
                "seguinte": semanas[i + 1] if i + 1 < len(semanas) else None, "contagem": dict(cont), "materias": materias,
                "tipos": {t: v[0] for t, v in DELIBERACOES.items()}, "termos": {t: v[1] for t, v in DELIBERACOES.items() if v[1]},
                "fonte": self._fonte(*[f for f in ("camara", "senado") if m.fontes_ok.get(f)], rapida=True)})
            indice.append({"s": sem, "m": cont["materias"], "d": cont["decididas"], "c": cont["camara"], "sf": cont["senado"], "cn": cont["congresso"]})
        hoje = self.hoje
        gravar(self.saida, "semanas.json", {"semanas": indice, "atual": segunda(hoje).isoformat(), "hoje": hoje.isoformat(),
                                            "recesso": m.cfg.get("recesso") or [],
                                            "fonte": self._fonte(*[f for f in ("camara", "senado") if m.fontes_ok.get(f)], rapida=True)})
        self.cont["semanas"] = len(indice)
        self.cont["deliberacoes"] = len(evs)

    def _vetada(self, chave, ementa):
        """O projeto que o veto alcança, quando a ementa do veto o cita e ele está no painel: é o resumo dele que explica o veto."""
        c = proposicao_citada(ementa) if chave.startswith("VET-") else None
        k = c and "-".join(map(str, c))
        k = k and self.m.mesma.get(k, k)
        return k if k in self.m.props else None

    # ------------------------------------------------------------------ pauta
    def _item_prop(self, sigla, numero, ano, ementa=None, relator=None, regime=None, extra=None):
        try:
            k = f"{sigla.strip().upper()}-{int(str(numero).strip())}-{str(ano).strip()}"
        except (ValueError, AttributeError):
            return None
        p = self.m.props.get(k)
        it = {"chave": k, "existe": p is not None, "ementa": curto(ementa or (p or {}).get("ementa"), 200), "executivo": bool((p or {}).get("executivo")),
              "relator": relator, "regime": regime, "apelido": (p or {}).get("apelido"), **self._temas_de(k)}
        if extra:
            it.update(extra)
        return it

    PESO_DESFECHO = {"aprovado": 0, "veto": 0, "rejeitado": 1, "passo": 2, "adiado": 3, "nao": 4}

    def _sem_repetir(self, itens):
        """A Câmara traz uma linha por requerimento ou destaque da mesma proposição (a sessão de 16/12/2026 tinha 98 linhas
        para 39 proposições): fica uma por proposição, com o desfecho de mais peso e sem os campos vazios."""
        por = {}
        for i in itens:
            a = por.setdefault(i["chave"], i)
            if a is not i:
                desf = min((x["desf"] for x in (a, i) if x.get("desf")), key=lambda d: self.PESO_DESFECHO[d[0]], default=None)
                a.update({k: v for k, v in i.items() if v and not a.get(k)})
                a["desf"] = desf
        return [{k: v for k, v in i.items() if v not in (None, "", False) or k in ("existe", "executivo", "ementa")} for i in por.values()]

    def _desfechos(self, eventos):
        """O que o Plenário fez com cada item, na frase que todas as telas usam (desfecho_passagem). A agenda da Câmara traz o relato da
        sessão. A do Senado e a do Congresso não dizem o que foi votado: vale a decisão do Plenário sobre a proposição naquele dia e, com
        duas sessões no dia, a do horário dela."""
        dec = defaultdict(list)
        for x in getattr(self.m, "deliberacoes", None) or []:
            dec[("camara" if x["casa"] == "camara" else "", x["data"], x["k"])].append(x)
        self.relatos = {}   # (proposição, dia) → o que o relato da Câmara diz, para as outras telas
        for e in eventos:
            if not e["plenario"]:
                continue
            camara = e["casa"] == "camara"
            for i in e["itens"]:
                k, relato = i["chave"], i.get("desf")
                do_dia = dec.get(("camara" if camara else "", e["data"], k)) or []
                so_uma = sum(1 for o in eventos if o["data"] == e["data"] and o["casa"] == e["casa"] and any(y["chave"] == k for y in o["itens"])) == 1
                if camara:
                    if relato and (relato[0] in ("aprovado", "rejeitado", "passo") or relato[1] == "Votação não concluída"):
                        antes = self.relatos.get((k, e["data"]))
                        self.relatos[(k, e["data"])] = min(antes or relato, relato, key=lambda d: self.PESO_DESFECHO[d[0]])
                    elif relato or not so_uma:
                        do_dia = []
                    desf = desfecho_passagem("camara", k.split("-")[0], do_dia, relato)
                else:
                    x = next((x for x in reversed(do_dia) if x.get("hora") == e.get("hora")), None) or (do_dia[-1] if do_dia and so_uma else None)
                    desf = desfecho_passagem(e["casa"], k.split("-")[0], [x], None) if x else None
                if desf:
                    i["desf"] = desf

    def _frase(self, casa, k, decisoes):
        """[código, frase] de uma passagem, com o relato da Câmara enquanto a agenda ainda o guarda."""
        relato = None
        if casa == "camara":
            dias = sorted({e["data"] for e in decisoes})
            vespera = (dt.date.fromisoformat(dias[0]) - dt.timedelta(days=1)).isoformat()   # a sessão que passa da meia-noite está no dia em que começou
            ls = [self.relatos[(k, d)] for d in [vespera] + dias if (k, d) in self.relatos]
            relato = next((r for r in reversed(ls) if r[0] in ("aprovado", "rejeitado")), None) or (ls[-1] if ls else None)
        desf = desfecho_passagem(casa, k.split("-")[0], decisoes, relato)
        # o projeto que veio da outra Casa e passou sem mudança não tem redação final. Se ele foi à sanção, virou lei ou teve veto total, e esta
        # foi a última passagem por aqui, os destaques foram votados e o texto está aprovado
        p = self.m.props.get(k)
        if desf and desf[1] == "Texto-base aprovado" and p and decisoes[-1] is self.ultima.get((casa, k)) and self._fase(p) in ("Sanção", "Congresso", "Norma jurídica", "Convertida em lei"):
            desf = [desf[0], "Aprovado"]
        return desf

    def _passagens(self):
        """votação nominal → (frase de resultado, votações em ordem de peso) da passagem da proposição pelo Plenário daquela Casa (passagens, em
        leitura.py). É o que junta numa linha só o texto, os destaques, os
        dois turnos e a urgência, e deixa à parte a volta do projeto com as mudanças do Senado."""
        por, self.ultima, self.passagem = defaultdict(list), {}, {}
        for e in getattr(self.m, "deliberacoes", None) or []:
            por[e["k"]].append(e)
        partes = []
        for k, l in por.items():
            l.sort(key=lambda e: (e["data"], e.get("hora") or "", e["id"]))
            partes += [(c, k, parte) for c, parte in passagens(l)]
            self.ultima.update({(e["casa"], k): e for e in l})
        # em cada passagem, da votação que mais decide (o texto antes do destaque e da urgência) à que menos decide. Entre duas do mesmo tipo,
        # vem antes a que teve o resultado da passagem, porque as mudanças do Senado são votadas em blocos, e depois a mais nova
        vots = self.m.votacoes
        def ordem(vid, fim):
            v = vots[vid]
            quando = re.sub(r"\D", "", f"{v['data'] or ''}{v.get('hora') or ''}").ljust(14, "0")
            return (self.PESO_DELIB.get(tipo_votacao(v["casa"], v.get("descricao"), bool(v.get("secreta"))), 20), (v.get("resultado") or "").lower() != fim, -int(quando))
        for casa, k, parte in partes:
            vids = [v for e in parte for v in e.get("vid") or [] if v in vots]
            if vids:
                frase = self._frase(casa, k, parte)
                vids.sort(key=lambda v: ordem(v, (frase or [None])[0]))
                self.passagem.update(dict.fromkeys(vids, (frase, vids)))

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
                                        it.get("regime"), {"ordem": it.get("ordem"), "desf": desfecho_item(it.get("situacaoItem")),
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
                                        extra={"ordem": mt.get("SequenciaOrdem"), "extrapauta": mt.get("DescricaoTipoPauta") == "Extrapauta", "apreciacao": mt.get("Apreciacao"),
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
                                                                 "relatorio": it.get("relatorio"), "extrapauta": it.get("tipoPauta") == "Extrapauta"})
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
        # a sessão conjunta vem na agenda do Senado e na do Congresso, com o mesmo código: fica a do Congresso
        conjuntas = {"senado-s" + e["id"].split("-")[1] for e in eventos if e["casa"] == "congresso"}
        eventos = [e for e in eventos if e["id"] not in conjuntas]
        # e também na da Câmara, como evento do órgão CN, com a hora em que começou de fato: idem. Sem par, ela vale como sessão do Congresso
        dias_cn, da_camara = {e["data"] for e in eventos if e["casa"] == "congresso"}, lambda e: e["casa"] == "camara" and e["orgao"] == "CN"
        eventos = [e for e in eventos if not (da_camara(e) and e["data"] in dias_cn)]
        for e in eventos:
            if da_camara(e):
                e.update(casa="congresso", plenario=True, orgao_nome="Congresso Nacional")
            if e.get("hora"):
                e["hora"] = e["hora"].zfill(5)      # o Congresso escreve "9:30", que na ordem do dia cairia depois de "14:00"
        for e in eventos:
            e["itens"] = self._sem_repetir(e["itens"])
            for i in e["itens"]:
                vetada = self._vetada(i["chave"], i.get("ementa"))
                if vetada:   # o nome de uso do projeto vetado é o do veto
                    i.update({"materia": vetada} | ({"apelido": self._apelidos()[vetada]} if self._apelidos().get(vetada) else {}) | self._temas_de(vetada))
            e["estado"] = estado_evento(e.get("situacao"))   # marcada, andamento, encerrada, adiada ou cancelada
        self._desfechos(eventos)
        eventos.sort(key=lambda e: (e["data"], e.get("hora") or "", e["casa"]))
        ini = segunda(self.hoje) - dt.timedelta(days=7)
        semanas = sorted({segunda(dt.date.fromisoformat(e["data"])).isoformat() for e in eventos} | {segunda(self.hoje).isoformat()})
        gravar(self.saida, "pauta.json", {"eventos": eventos, "temas": self._nomes_dos_temas(i for e in eventos for i in e["itens"]), "semanas": semanas, "semana_atual": segunda(self.hoje).isoformat(), "recesso": m.cfg.get("recesso") or [],
                                         "fonte": self._fonte("camara", "senado", "congresso", rapida=True),
                                         "janela": {"inicio": ini.isoformat()}})
        self.eventos = eventos
        self.cont["eventos"] = len(eventos)

    # ------------------------------------------------------------------ prazos
    def _ler_prazos(self):
        """Os prazos que o Congresso conta, fora os das medidas provisórias: (sanção ou veto, outros)."""
        if self._prazos_do_congresso is None:
            sancao, outros, procs = [], [], getattr(self.m, "processos_prazos", {})
            for p in getattr(self.m, "prazos", []):
                t = p.get("tipoPrazo") or ""
                if "Medida Provis" in t:
                    continue
                pr = procs.get(str(p.get("idProcesso"))) or {}
                ident, fim = pr.get("identificacao"), p.get("fimPrazo")
                if fim and fim[:10] < self.hoje.isoformat():
                    continue
                (sancao if "Sanção" in t or "Veto" in t else outros).append({
                    "identificacao": ident, "chave": self._com_ficha(ident, pr.get("inicial")),
                    "tipo": t, "inicio": p.get("inicioPrazo"), "fim": fim, "dias": (dt.date.fromisoformat(fim[:10]) - self.hoje).days if fim else None,
                    "ementa": curto(pr.get("ementa"), 200), "fase": p.get("descricaoTipoFase"), "situacao": pr.get("situacao"),
                    "colegiado": p.get("siglaColegiado"), "fundamento": p.get("fundamentoLegal"), "prorrogado": p.get("prorrogado") == "Sim",
                    "url": f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{pr['codigoMateria']}" if pr.get("codigoMateria") else None})
            sancao = sem_repeticao(sancao)
            for x in sancao:   # prazo que já teve desfecho (sancionado, por exemplo) continua na lista, mas sai dos alertas
                x["resolvido"] = prazo_resolvido(x["fase"], x["situacao"])
            self._prazos_do_congresso = tuple(sorted(l, key=lambda x: x["fim"] or "") for l in (sancao, outros))
        return self._prazos_do_congresso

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
                         "dias": dias(x["prazo_fim"]), "ementa": curto(x["ementa"], 220), **self._temas_de(x["chave"])})
        mpvs.sort(key=lambda x: (x["prazo_fim"] or "9999", x["chave"]))
        do_executivo = lambda k: bool((m.props.get(k) or {}).get("executivo"))
        vetos = [{**v, "ementa": curto(v["ementa"], 220), "exec": do_executivo(v.get("materia_vetada")), **self._temas_de(v.get("materia_vetada"))} for v in m.vetos]
        vetos.sort(key=lambda v: (not v["sobrestando"], v["sobrestamento"] or "9999"))
        sancao, outros = self._ler_prazos()
        for x in sancao:
            x["exec"] = do_executivo(x["chave"])
            x["apelido"] = (m.props.get(x["chave"]) or {}).get("apelido")
        for x in (*sancao, *outros):
            x.update(self._temas_de(x["chave"]))
        gravar(self.saida, "prazos.json", {"mpvs": mpvs, "vetos": vetos, "sancao": sancao, "outros": outros, "temas": self._nomes_dos_temas((*mpvs, *vetos, *sancao, *outros)),
                                          **self._prazos_do_supremo(), "fonte": self._fonte("congresso"), "recesso": m.cfg.get("recesso")})
        lim, folga = ((self.hoje + dt.timedelta(days=n)).isoformat() for n in (7, 10))
        da_sancao = lambda x: {"tipo": "Sanção ou veto", "chave": x["chave"], "identificacao": x["identificacao"], "fim": x["fim"],
                               "dias": x["dias"], "ementa": x["ementa"], "apelido": self._apelidos().get(x["chave"]), "url": x["url"]}
        abertos = ([{"tipo": "MP", "chave": x["chave"], "identificacao": None, "fim": x["prazo_fim"], "dias": x["dias"],
                     "ementa": x["ementa"], "apelido": x["apelido"], "url": x["url"]}
                    for x in mpvs if x["prazo_fim"] and hoje <= x["prazo_fim"][:10] <= folga] +
                   [da_sancao(x) for x in sancao if x["fim"] and x["fim"][:10] <= folga and not x["resolvido"]])
        abertos.sort(key=lambda x: x["fim"] or "")
        # a folga serve à página aberta depois da meia-noite, antes da rotina da manhã: a janela de 7 dias já é outra
        self.prazos_7, self.prazos_folga = [x for x in abertos if x["fim"][:10] <= lim], [x for x in abertos if x["fim"][:10] > lim]
        self.prazos_resolvidos_7 = [da_sancao(x) | {"desfecho": x["situacao"]} for x in sancao if x["fim"] and x["fim"][:10] <= lim and x["resolvido"]]
        self.prazos_lidos = {"mpvs": mpvs, "sancao": sancao, "vetos": vetos, "outros": outros}
        self.cont.update(mpvs=len(mpvs), vetos=len(vetos))

    def _prazos_do_supremo(self):
        """Os prazos que o Supremo deu ao Congresso para fazer uma lei, com o que aconteceu com cada um."""
        if not self.sup:
            return {}
        def situacao(k):
            p = self.m.props[k]
            datas = [((p.get(c) or {}).get("data_situacao") or (p.get(c) or {}).get("data") or "")[:10] for c in ("camara", "senado", "congresso")]
            return self._situacao(p, self._fase(p)), max(datas) or None
        l = self.sup.prazos(situacao)
        return {"supremo": l, "supremo_fonte": self._fonte("supremo"), "supremo_em": self.sup.curadoria.get("conferido_em")} if l else {}

    def _apelidos(self):
        """O nome de uso que o Congresso e o Senado registram ("Desenrola Brasil 3.0"), pela chave da proposição. Nos créditos do
        Orçamento (PLN) esse campo é a lista dos órgãos beneficiados, e não um nome: ficam só os da LDO, da LOA e do PPA."""
        if self._nomes_de_uso is None:
            m = self.m
            nomes = {x["chave"]: (x.get("apelido") or "").strip() for x in getattr(m, "mpvs", []) if x.get("chave")}
            nomes |= {k: p["apelido"].strip() for k, p in m.props.items() if p.get("apelido") and (p["tipo"] != "PLN" or re.match(r"PL(DO|OA|PPA)\b", p["apelido"]))}
            self._nomes_de_uso = {k: v for k, v in nomes.items() if v}
        return self._nomes_de_uso

    # ------------------------------------------------------------------ Hoje
    def _quadro(self):
        """Os gráficos fixos da abertura do Congresso: prazos por dia nos próximos 30 dias, medidas provisórias em vigor,
        últimas votações com orientação do Governo, voto com o governo por ano e proposições do Executivo em andamento."""
        pz = getattr(self, "prazos_lidos", None) or {"mpvs": [], "sancao": [], "vetos": [], "outros": []}
        ate = (self.hoje + dt.timedelta(days=30)).isoformat()
        # [data, tipo, número, chave, nome de uso, ementa curta, página oficial (só sem ficha no painel), qual prazo (só nos outros)]:
        # o bastante para o calendário e para a lista de cada dia, sem baixar o prazos.json
        def prazo(x, fim, tipo):
            k = x.get("chave")
            return [x[fim][:10], tipo, x.get("identificacao") or (rotulo_prop(k) if k else None), k, self._apelidos().get(k), curto(x["ementa"], 160),
                    None if k else x.get("url"), x["tipo"] if tipo == "outro" else None]
        dias = ([prazo(x, "prazo_fim", "mp") for x in pz["mpvs"] if x["prazo_fim"] and x["prazo_fim"][:10] <= ate]
                + [prazo(x, "fim", "sancao") for x in pz["sancao"] if x["fim"] and x["fim"][:10] <= ate and not x["resolvido"]]
                + [prazo(x, "fim", "outro") for x in pz["outros"] if x["fim"] and x["fim"][:10] <= ate])
        com = [v for v in self.lista_votacoes if v["og"] in ("S", "N")]
        ultimas = {casa: [[v[k] for k in ("id", "data", "rot", "tp", "res", "og", "gv", "s", "n")] for v in com if v["casa"] == casa][:30][::-1]
                   for casa in ("camara", "senado")}
        ano = {casa: {} for casa in ultimas}   # ano → [votos com o governo, votos, votações, resultado igual à orientação, com resultado]
        for v in com:
            a = ano[v["casa"]].setdefault((v["data"] or "")[:4], [0, 0, 0, 0, 0])
            for i, x in enumerate((v["al"] or 0, v["base"] or 0, 1, v["gv"] is True, v["gv"] is not None)):
                a[i] += int(x)
        fases = defaultdict(Counter)
        for x in self.carteira:
            if x["fase"] in EM_ANDAMENTO:
                fases[x["fase"]][x["tipo"]] += 1
        # projetos de lei e emendas à Constituição do Executivo ainda em andamento, do último registro mais antigo ao mais novo
        casas = sorted((x for x in self.carteira if x["fase"] in ("Câmara", "Senado") and x["ult"]), key=lambda x: (x["ult"], x["chave"]))
        parados = casas[:5]
        # quantos deles estão sem registro novo há até 30 dias, 90, 180, um ano e mais de um ano
        dias_sem = [(self.hoje - dt.date.fromisoformat(x["ult"][:10])).days for x in casas]
        sem_registro = [sum(1 for d in dias_sem if a < d <= b) for a, b in ((-10 ** 6, 30), (30, 90), (90, 180), (180, 365), (365, 10 ** 6))]
        return {"parados": [[x["chave"], curto(x["ementa"], 110), x["fase"], x["ult"], x["sit"], self._apelidos().get(x["chave"])] for x in parados], "sem_registro": sem_registro,
                "ate": ate, "dias": sorted(dias, key=lambda x: (x[0], x[1])),
                "mpvs": [[x["chave"], x["apelido"] or curto(x["ementa"], 90), x["prazo_fim"], x["dias"], x["prorrogada"], x["situacao"]] for x in pz["mpvs"]],
                "vetos": [len(pz["vetos"]), sum(1 for v in pz["vetos"] if v["sobrestando"])],
                "sancao": sum(1 for x in pz["sancao"] if not x["resolvido"]),
                "ultimas": ultimas, "ano": ano, "fases": {f: dict(fases[f].most_common()) for f in EM_ANDAMENTO if fases[f]},
                "tipos": {t: v[0] for t, v in DELIBERACOES.items()}, "definicao": DEFINICAO_GOVERNISMO}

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
            andamentos.append({"chave": k, "apelido": self._apelidos().get(k), "ementa": curto(p.get("ementa"), 140), **unicas[0], "outros": unicas[1:40], "n_outros": len(unicas) - 1})
        andamentos.sort(key=lambda x: x["data"], reverse=True)
        andamentos.sort(key=lambda x: ORDEM_NIVEL[x["nivel"]])
        vots = [v for v in self.lista_votacoes if (v["data"] or "") >= desde]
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
                        x = {"id": p["id"], "nome": p["nome"], "evento": movimento_mandato(e.get("descricao"), p.get("sexo")), "data": (e.get("data") or "")[:10], "casa": casa}
                        if x["evento"] and x["data"] >= desde and x not in mud:
                            mud.append(x)
        mud.sort(key=lambda x: x["data"] or "", reverse=True)
        mpv_novas = [{"chave": x["chave"], "apelido": self._apelidos().get(x["chave"]), "ementa": curto(x["ementa"], 200), "data": x["apresentacao"], "prazo": x["prazo_fim"], "url": x["url"]}
                     for x in getattr(m, "mpvs", []) if (x.get("apresentacao") or "") >= desde]
        vetos_novos = [{"chave": v["chave"], "assunto": v["assunto"], "ementa": curto(v["ementa"], 200), "data": v["publicacao"] or v["recebimento"],
                        "total": v["total"], "url": v["url"], "materia": v["materia_vetada"]}
                       for v in getattr(m, "vetos", []) if (v.get("publicacao") or v.get("recebimento") or "") >= desde]
        hoje = self.hoje.isoformat()
        fim_semana = (segunda(self.hoje + dt.timedelta(days=1)) + dt.timedelta(days=6)).isoformat()      # no domingo, a semana que começa
        def resumo_evento(e):
            exe = list(dict.fromkeys(i["chave"] for i in e["itens"] if i["executivo"]))   # a mesma proposição pode estar em dois itens
            return {kk: e[kk] for kk in ("id", "casa", "data", "hora", "orgao", "orgao_nome", "plenario", "tipo", "situacao", "estado", "titulo", "url")} | {
                "n_itens": len(e["itens"]), "executivo": exe[:8], "n_exec": len(exe)}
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
            "votacoes": [{kk: vv for kk, vv in v.items() if kk not in ("pp", "tm")} | ({"fim": self.frases[v["g"]]} if "g" in v else {}) for v in vots], "mudancas": mud[:40],
            "mpvs_novas": mpv_novas, "vetos_novos": vetos_novos, "pauta_hoje": ev_hoje, "fora_hoje": fora_hoje, "pauta_semana": ev_semana,
            "prazos_7": self.prazos_7, "prazos_folga": self.prazos_folga, "prazos_resolvidos_7": self.prazos_resolvidos_7, "proximo_evento": prox, "recesso": recesso,
            "orgaos": self._orgaos(x.get("orgao") for a in andamentos[:60] for x in [a] + a["outros"]),
            "emendas": self.em.get("hoje"), "municipios": self.mun.get("hoje"), "quadro": self._quadro(), "supremo": self.sup.novas(desde)[:20] if self.sup else [],
            "fontes": {"camara": self._fonte("camara"), "senado": self._fonte("senado"), "congresso": self._fonte("congresso")}})

    # ------------------------------------------------------------------ busca
    def _cargos_da_busca(self):
        """{parlamentar: [[cargo por extenso, o que a busca lê, ordem], ...]}, para "presidente da câmara", "líder do governo" e "presidente
        da ccj" levarem à pessoa. Sai das mesmas listas da página Bancadas e comissões: as duas telas dizem o mesmo nome. A sigla do partido
        vai entre chaves, e o site a troca pelo nome de uso; os outros nomes do cargo vão separados por |."""
        m, out = self.m, defaultdict(list)
        onde = {"camara": "na Câmara", "senado": "no Senado", "congresso": "no Congresso"}

        def poe(pid, ordem, cargo, *mais):
            if (m.parl.get(pid) or {}).get("em_exercicio") and all(cargo != x[0] for x in out[pid]):
                out[pid].append([cargo, chave_busca("|".join((re.sub(r"[{}]", "", cargo), *(x for x in mais if x)))), ordem])

        for pid, p in m.parl.items():
            c = (p.get("mesa") or {}).get("cargo")
            if c and c.startswith("Presidente"):   # quem preside o Senado preside o Congresso (Constituição, art. 57, § 5º)
                poe(pid, 0, c, *(["presidente da câmara dos deputados"] if p["casa"] == "camara" else ["presidente do senado federal", "presidente do congresso nacional"]), "mesa diretora")
            elif c:
                poe(pid, 2, c, *(x for x in p["mesa"]["nos_dois_generos"] if x != c), "mesa diretora")
        for l in self._lideres():
            poe(l["id"], 1, f"Líder {'do' if l['papel'] == 'Governo' else 'da'} {l['papel']} {onde[l['casa']]}")
        titulos = {"Líder": "Líder do {%s}", "Líder da federação": "Líder da federação do {%s}", "Liderança administrativa": "Líder administrativo do {%s}",
                   "Representante": "Representante do {%s}"}
        for s, f in self.fichas_partidos.items():
            for casa, x in (f.get("casas") or {}).items():
                if x.get("lider") and s != "S/PARTIDO":
                    tit = titulos.get(x.get("lider_titulo"), titulos["Líder"])
                    poe(x["lider"], 2, f"{tit % s} {onde[casa]}", *([] if tit == titulos["Líder"] else [f"líder do {s} {onde[casa]}"]), f["nome"])
        for pid, p in m.parl.items():
            for l in p.get("liderancas") or []:
                cargo, bancada = l.get("cargo") or "", l.get("bancada") or ""
                vice, geral = cargo.lower().startswith(("vice", "1º vice", "2º vice")), any(x in bancada for x in _LIDERANCA_ESPECIAL)
                if cargo == "Presidente" and bancada:
                    poe(pid, 4, f"Presidente do {{{_p(bancada)}}}", "presidente do partido", (self.fichas_partidos.get(_p(bancada)) or {}).get("nome") or "")
                elif geral and (vice or "Feminina" in bancada) or not vice and ("Bloco" in bancada or "," in bancada or bancada.startswith("Federação")):
                    nome = _nome_lideranca(cargo, bancada, p)
                    poe(pid, 5 if vice else 2, nome if re.search(r" n[ao] (Câmara|Senado|Congresso)$", nome) else f"{nome} {onde[p['casa']]}", "" if vice else bancada)
        for pid, o in self._presidentes():
            poe(pid, 3, f"Presidente da {o['sigla']} {onde[o['casa']]}", o["nome"], o.get("apelido") or "")
        return out

    @staticmethod
    def _ministerio_na_busca(p, hoje):
        """O ministério se acha pelo nome, pela sigla, por quem está à frente e por quem já foi anunciado. O sexto campo traz os nomes que, digitados
        inteiros, só podem ser ele ("fazenda", "mec", "itamaraty"). Sigla igual à de um estado (MS, MT) fica fora."""
        t, a = p["titular"] or {}, p["anuncio"] or {}
        agora = t.get("nome", "") + (", interinamente" if t.get("interino") else "")
        dia = f"{a['assume'][8:10]}/{a['assume'][5:7]}" if a and not a.get("fica") else ""
        depois = dia and (f"posse de {a['nome']} marcada para {dia}" if hoje.isoformat() > a["assume"] else f"em {dia}, {a['nome']}")
        sigla = p["sigla"].split("/")[0]
        nomes = [p["curto"]] + ([sigla] if sigla not in UFS else []) + p["outros"]
        return ["o", p["slug"], p["nome"], "; ".join(x for x in (agora, depois) if x),
                chave_busca(" ".join([p["nome"], *nomes, t.get("nome", ""), a.get("nome", ""), "ministro ministra ministerio"])), nomes]

    def _busca(self):
        m = self.m
        it, cargos = [], self._cargos_da_busca()
        for pid, p in m.parl.items():
            if p.get("em_exercicio") or self.votos_por_parl.get(pid):
                it.append(["p", pid, p["nome"], f"{'Dep.' if p['casa'] == 'camara' else 'Sen.'} {p['partido']}-{p.get('uf') or ''}" + ("" if p.get("em_exercicio") else " · fora de exercício"),
                           chave_busca(f"{p['nome']} {p.get('nome_civil') or ''}")] + ([sorted(cargos[pid], key=lambda x: x[2])] if cargos.get(pid) else []))
        for s, f in self.fichas_partidos.items():
            it.append(["g", s, "Sem partido" if s == "S/PARTIDO" else s, f["nome"], chave_busca(f"{s} {f['nome']}")])
        for o in self.m.orgaos.values():
            it.append(["c", o["id"], o["sigla"], f"{'Câmara' if o['casa'] == 'camara' else 'Senado'} · {o.get('apelido') or o['nome']}",
                       chave_busca(f"{o['sigla']} {o['nome']} {o.get('apelido') or ''}")])
        for p in self.gov.get("pastas") or []:
            it.append(self._ministerio_na_busca(p, self.hoje))
        # Proposições pelo nome de uso que o Congresso e o Senado registram ("Desenrola Brasil 3.0", "Reforma tributária"). A
        # ementa quase nunca traz esse nome, então sem isto "desenrola" ou "escala 6x1" não acham nada. A mais nova vem antes.
        for k, apelido in sorted(self._apelidos().items(), key=lambda x: (-int(x[0].split("-")[2]), -int(x[0].split("-")[1]), x[0])):
            tipo, numero, ano = k.split("-")
            it.append(["m", k, f"{tipo} {numero}/{ano}", curto(apelido, 140), chave_busca(f"{apelido} {tipo} {numero}/{ano}" + (f" mp {numero}" if tipo == "MPV" else "")),
                       1 if tipo == "MPV" or (m.props.get(k) or {}).get("executivo") else 0])
        props = []
        for k, p in m.props.items():
            props.append([k, curto(p.get("ementa"), 100), 1 if p.get("executivo") else 0])
        gravar(self.saida, "busca.json", {"itens": it})
        gravar(self.saida, "busca_proposicoes.json", {"itens": props})
        self.cont["busca"] = len(it) + len(props)


REGISTRADOS = ("S", "N", "A", "O")   # votos que contam no voto com o governo e na fidelidade ao partido
RELATA_AGORA = {"Aguardando Parecer", "Pronta para Pauta", "Aguardando Deliberação"}   # situações da Câmara em que o relator é o que a fonte traz
RELATORIAS_NA_FICHA = 60             # projetos relatados mais recentes na ficha, em cada grupo; os que estão com a pessoa agora vão todos
AUTORIAS_NA_FICHA = 80               # proposições de autoria mais recentes na ficha, no total e em cada desfecho
MINIMO_VOTOS_REGUA = 30              # quem tem menos votos que isso fica fora da mediana da Casa e do gráfico de posição


def trimestre(data):
    """'2024-05-17' → '2024-2'."""
    return f"{data[:4]}-{(int(data[5:7]) - 1) // 3 + 1}" if data and len(data) >= 7 else "?"


def _mediana(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    meio = len(xs) // 2
    return round(xs[meio] if len(xs) % 2 else (xs[meio - 1] + xs[meio]) / 2, 1)


def reguas(idx):
    """Régua de cada Casa para os números do alto da ficha: a mediana dos parlamentares em exercício. Nas taxas, só
    entra quem tem ao menos MINIMO_VOTOS_REGUA votos na base da taxa."""
    out = {}
    for casa in ("camara", "senado"):
        ex = [x for x in idx if x["casa"] == casa and x["ex"]]
        taxa = lambda campo, base: [x[campo] for x in ex if (x.get(base) or 0) >= MINIMO_VOTOS_REGUA]
        out[casa] = {"em_exercicio": len(ex), "gov": _mediana(taxa("gov", "nv")), "n_gov": len(taxa("gov", "nv")),
                     "fid": _mediana(taxa("fid", "nf")), "n_fid": len(taxa("fid", "nf")),
                     "par": _mediana(taxa("par", "np")), "n_par": len(taxa("par", "np")),
                     "na": _mediana([x["na"] for x in ex]), "nc": _mediana([x["nc"] for x in ex]),
                     "nr": _mediana([x["nr"] for x in ex]) if casa == "camara" else None}
    return out


DEFINICAO_GOVERNISMO = ("Votações nominais do Plenário em que a liderança do Governo orientou Sim ou Não. "
                        "Taxa = votos iguais à orientação ÷ votos registrados (Sim, Não, Abstenção e Obstrução). "
                        "Ausências e votações com orientação liberada ficam fora.")


_LIDERANCA_ESPECIAL = ("Governo", "Maioria", "Minoria", "Oposição", "Bancada Feminina")


def _nome_lideranca(cargo, bancada, p):
    """Cargo de liderança por extenso, a partir do título e da bancada que a Casa informa.
    Câmara: título ("Líder", "Vice-Líder", "Presidente") e bancada ("PL", "Governo na CD", "Maioria no CN", federação
    ou bloco). Senado: tipo ("Líder do Senado Federal") e unidade ("Liderança do Governo no Senado Federal",
    "Liderança de Partido no Senado Federal", que não diz o partido)."""
    cargo, bancada = (cargo or "").strip(), (bancada or "").strip()
    local = lambda s: (s.replace(" no Senado Federal", " no Senado").replace(" no Congresso Nacional", " no Congresso")
                       .replace(" na CD", " na Câmara").replace(" no CN", " no Congresso"))
    titulo = "Vice-líder" if cargo.lower().startswith(("vice", "1º vice", "2º vice")) else "Líder em exercício" if "exercício" in cargo else cargo.split(" do ")[0]
    if bancada.startswith("Liderança "):          # Senado
        un = bancada[len("Liderança "):]
        if un.startswith("de Partido"):
            return f"{titulo} do {p.get('partido')} no Senado"
        if un.startswith("de Bloco"):
            return f"{titulo} do {p['bloco']}" if p.get("bloco") else f"{titulo} de bloco no Senado"
        return f"{titulo} {local(un)}"
    if any(bancada.startswith(x + " n") for x in _LIDERANCA_ESPECIAL):   # Câmara: Governo na CD, Maioria no CN...
        art = "da" if bancada.startswith(("Maioria", "Minoria", "Oposição", "Bancada")) else "do"
        return f"{titulo} {art} {local(bancada)}"
    if "," in bancada:
        return f"{titulo} de bloco na Câmara"
    if bancada.startswith("Federação"):
        return f"{titulo} da {bancada.split(' - ')[0]}"
    if titulo == "Líder Administrativo":
        return f"Líder administrativo do {bancada}"
    return f"{titulo} do {bancada}"


def cargo_de_destaque(p, preside=None):
    """Um cargo só, o de mais peso, para a dica do nome: presidência da Casa; liderança do Governo, da Maioria, da Minoria ou da Oposição;
    liderança de partido, bloco ou federação; presidência de partido; vice-presidência ou secretaria da Mesa; presidência de comissão
    (preside: a sigla dela); vice-liderança do Governo; suplência na Mesa."""
    lid = p.get("liderancas") or []
    na_mesa = (p.get("mesa") or {}).get("cargo")
    peso = [(-1 if na_mesa.startswith("Presidente") else 5 if "suplente" in na_mesa else 2.5, na_mesa)] if na_mesa else []
    for l in lid:
        cargo, bancada = l.get("cargo") or "", l.get("bancada") or ""
        vice = cargo.lower().startswith(("vice", "1º vice", "2º vice"))
        especial = any(x in bancada for x in _LIDERANCA_ESPECIAL)
        if not vice and cargo.startswith("Líder"):
            peso.append((0 if especial else 1, _nome_lideranca(cargo, bancada, p)))
        elif cargo in ("Presidente", "Representante") and bancada:
            peso.append((2, f"{cargo} do {bancada}"))
        elif vice and "Governo" in bancada:
            peso.append((4, _nome_lideranca(cargo, bancada, p)))
    if preside:
        peso.append((3, f"Presidente da {preside}"))
    return min(peso)[1] if peso else None


def composicao_2027(p, traj=None):
    """A situação na composição eleita para 2027 (resultado oficial do TSE), como a ficha mostra."""
    f = p.get("sexo") == "F"
    # quem venceu outra disputa em 2026 (governo, Senado, Assembleia) não está só "fora da Câmara"
    outro = next((c[1] for c in (traj or {}).get("c") or [] if c[0] == 2026 and c[5] == "e"), None)
    if outro and not p.get("eleito_2027") and not (p.get("senado_2027") and outro == "Senador"):
        nome = {"Senador": "Senadora", "Governador": "Governadora", "Vice-governador": "Vice-governadora", "Deputado estadual": "Deputada estadual",
                "Deputado distrital": "Deputada distrital", "Deputado federal": "Deputada federal"}.get(outro, outro) if f else outro
        return f"{'Eleita' if f else 'Eleito'} {nome[0].lower() + nome[1:]} em 2026"
    if p.get("eleito_2027"):
        e = p["eleito_2027"]
        return f"{'Eleita' if f else 'Eleito'} para a Câmara de 2027" + (f", pelo {e['partido']}" if e.get("partido") else "")
    if p.get("senado_2027"):
        s = p["senado_2027"]
        origem = (s.get("origem") or "").strip()
        if origem.startswith("eleito"):
            return f"{'Eleita' if f else 'Eleito'} em 2026 para o Senado" + (f", pelo {s['partido']}" if s.get("partido") else "")
        return "No Senado com " + origem + (f" ({s['partido']})" if s.get("partido") else "")
    if p.get("casa") == "camara" and p.get("em_exercicio"):
        return "Fora da Câmara eleita para 2027"
    return None


def _fora_de_exercicio(s):
    """A situação de quem não está em exercício, em texto de leitura: a Câmara manda "SUPLENCIA" e "VACANCIA"."""
    s = (s or "").strip()
    s = {"SUPLENCIA": "suplência", "VACANCIA": "vacância"}.get(s.upper(), s.lower())
    return "Fora de exercício" if s in ("", "fora de exercício", "exercício") else f"Fora de exercício: {s}"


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
                          extra={"ordem": mt.get("SequenciaOrdem"), "extrapauta": mt.get("DescricaoTipoPauta") == "Extrapauta"})
            if x:
                itens.append(x)
        ev = s.get("Evento") or {}
        out.append({"id": f"congresso-{s.get('CodigoSessao')}", "casa": "congresso", "data": s["Data"], "hora": s.get("Hora"), "orgao": "CN",
                    "orgao_nome": "Congresso Nacional", "plenario": True, "tipo": (s.get("TipoSessao") or "").strip().capitalize(),
                    "situacao": s.get("SituacaoSessao"), "titulo": curto(ev.get("DescricaoEvento") or (s.get("NumeroSessao") or "").strip(), 220).rstrip("."),
                    "local": s.get("LocalSessao"), "itens": itens,
                    "url": "https://www.congressonacional.leg.br/sessoes/agenda-do-congresso"})
    return out
