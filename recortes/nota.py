"""Os fatos de que a nota do dia da capa pode falar (nota/fatos.json).

Quem escreve a nota é um modelo de linguagem, fora do site, toda manhã (ferramentas/nota). Ele não lê os recortes nem procura nada: recebe esta
lista, montada por regra fixa com o que os outros recortes já gravaram na mesma rodada, e só pode falar do que está nela. Por isso cada fato já
traz a frase com os números e as datas prontos, a regra que diz por que aquilo importa (textos/glossario, com fonte), o endereço que o comprova
e a fonte. ferramentas/nota/conferir.py compara a nota com os fatos citados, palavra a palavra, número a número.

Cada fato: id (não muda se a rotina rodar de novo no mesmo dia), novo (é de `desde` para cá), quadro (o quadro Hoje já mostra, logo abaixo da
nota), texto, faz (o que a proposição faz, do resumo já conferido), regra, datas (as que o texto cita), url e fonte.
"""
import datetime as dt
import hashlib
import json
import os
import re

from tratamento.manchetes import AGENCIAS

from .capa import _ler, sem_acento

JANELA = 15                 # dias à frente em que um prazo entra
N_FATIAS = 512              # as fatias das fichas (prop/<n>.json), como em recortes/gerar.py
ITENS = 8                   # quantos projetos de um mesmo prazo vão pelo nome; os outros entram só na conta
NOTICIAS = 14
VEICULOS = {"camara": "Agência Câmara", "senado": "Agência Senado", "gov": "Agência Gov", "brasil": "Agência Brasil", "agu": "Advocacia-Geral da União"}
CASA = {"camara": "Câmara", "senado": "Senado", "congresso": "Congresso"}
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# o que faz uma notícia ser do assunto da nota: ato do governo ou decisão do Congresso, e não serviço, esporte ou balanço
_DO_ASSUNTO = re.compile(r"\b(?:sanciona\w*|vet[ao]\w*|promulga\w*|leis?|decretos?|medidas? provisorias?|mps?|plenario|congresso|lula|presidente da republica|presidencia da republica|posse|ministr\w+|"
                         r"governo|orcamento|ldo|loa|supremo|stf|emendas?|reforma\w*)\b")
_FORA = re.compile(r"\b(?:assista|relembre|retrospectiva|curiosidades|tradicoes|veja (?:fotos|como|dicas)|entenda|imagens|governo d[oe] (?!brasil)|governador\w*)\b")
_DE_COMISSAO = re.compile(r"^(?:comiss(?:ao|oes)|projeto|proposta|pec|deputad\w+|senador\w*|especialistas?|debatedores)\b")    # sai no recesso, semanas depois do fato
EDITORIAS_BRASIL = ("Política", "Economia", "Justiça")


def br(d):
    return f"{d[8:10]}/{d[5:7]}/{d[:4]}"


def hora(h):
    m = re.match(r"(\d\d):(\d\d)", h or "")
    return "" if not m else f"{int(m[1])}h" + (m[2] if m[2] != "00" else "")


def reais(v):
    """O valor por extenso, arredondado como o site arredonda (Q.Rx, em site/js/pecas.js)."""
    def n(x, casas):
        return f"{x:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    for teto, div, um, mais, casas in ((999.995e9, 1e12, "trilhão", "trilhões", 2), (999.5e6, 1e9, "bilhão", "bilhões", 2), (999.5e3, 1e6, "milhão", "milhões", 0 if v >= 1e8 else 1)):
        if v >= teto:
            return f"R$ {n(v / div, casas)} {um if v < 2 * div else mais}"
    return f"R$ {n(v / 1e3, 0)} mil" if v >= 1e3 else f"R$ {n(v, 0)}"


def plural(q, um, mais):
    return f"{q:,}".replace(",", ".") + f" {um if q == 1 else mais}"


def rotulo(chave):
    return "{} {}/{}".format(*chave.split("-", 2))


def ficha(chave):
    return f"/proposicao?id={chave}"


class Fatos:
    def __init__(self, saida, hoje, noticias=None):
        self.saida, self.dia, self.l = saida, hoje.isoformat(), []
        self.h = _ler(saida, "hoje.json") or {}
        self.desde = self.h.get("desde") or self.dia
        self.ate = (hoje + dt.timedelta(days=JANELA)).isoformat()
        self.noticias = noticias or []
        self.regras = {x["id"]: x["def"] for x in json.load(open(os.path.join(RAIZ, "textos", "glossario", "termos.json"), encoding="utf-8"))["termos"]}
        self.nomes = {x[3]: x[4] for x in (self.h.get("quadro") or {}).get("dias") or [] if x[3] and x[4]}

    def faz(self, chave):
        """O que a proposição faz: a dica já conferida (textos/resumos), nas mesmas condições em que ela vai ao site."""
        try:
            with open(os.path.join(RAIZ, "textos", "resumos", f"{chave}.json"), encoding="utf-8") as f:
                r = json.load(f)
        except (OSError, ValueError, TypeError):
            return None
        c = r.get("conferencia") or {}
        return r.get("dica") if c.get("teste_automatico") == c.get("segunda_leitura") == "aprovado" and c.get("leitura_humana") != "reprovado" else None

    def ementa(self, chave, tela=None):
        """A ementa inteira, da ficha da proposição. Os recortes das telas guardam só as primeiras 140 a 220 letras (`tela`), e meia frase não serve de fato:
        sem a ficha, a cortada fica de fora."""
        if chave:
            fatia = _ler(self.saida, f"prop/{int(chave.split('-')[1]) % N_FATIAS}.json") or {}
            inteira = (fatia.get(chave) or {}).get("ementa")
            if inteira:
                return inteira.strip().rstrip(".")
        return None if not tela or tela.endswith("…") else tela.strip().rstrip(".")

    def nome(self, chave, rot=None, ap=None):
        ap = ap or self.nomes.get(chave)
        return (rot or rotulo(chave)) + (f" ({ap.strip()})" if ap else "")

    def poe(self, id_, texto, url, fonte, *, novo=False, quadro=False, faz=None, regra=None, datas=()):
        if any(x["id"] == id_ for x in self.l):
            return
        x = {"id": id_, "novo": novo, "quadro": quadro, "texto": re.sub(r"\s+", " ", texto).strip(), "url": url, "fonte": fonte, "datas": sorted({d[:10] for d in datas if d})}
        x |= {k: v for k, v in (("faz", faz), ("regra", self.regras.get(regra))) if v}
        self.l.append(x)

    # ------------------------------------------------------------------------------------------------ Congresso
    def votacoes(self):
        por = {}
        for v in self.h.get("votacoes") or []:
            if v.get("prop") and v.get("res"):
                por.setdefault((v["casa"], v["prop"]), []).append(v)
        for (casa, k), l in por.items():
            v = min(l, key=lambda x: x.get("k") or 0)          # a que mais decide, como nas telas
            frase = (v.get("fim") or [None, None])[1] or v["res"]
            placar = f" Placar: {v['s']} votos sim e {v['n']} não." if v.get("s") is not None and v.get("n") is not None and v["s"] + v["n"] and not v.get("sec") else ""
            og = {"S": " A liderança do Governo orientou o voto sim.", "N": " A liderança do Governo orientou o voto não."}.get(v.get("og"), "")
            self.poe(f"votacao-{casa}-{k}", f"Em {br(v['data'])}, votação no Plenário {'da Câmara' if casa == 'camara' else 'do Senado'} sobre {self.nome(k, v.get('rot'), v.get('ap'))}. Resultado: {frase}.{placar}{og}",
                     f"/votacao?id={v['id']}" if v.get("id") else ficha(k), CASA[casa], novo=True, quadro=True, faz=self.faz(k), datas=[v["data"]])

    def medidas(self):
        for m in self.h.get("mpvs_novas") or []:
            prazo = f" Vale até {br(m['prazo'])}, se não for aprovada antes." if m.get("prazo") else ""
            e = self.ementa(m["chave"], m.get("ementa"))
            self.poe(f"mp-{m['chave']}", f"Medida provisória nova: {self.nome(m['chave'], ap=m.get('apelido'))}, de {br(m['data'])}.{f' {e}.' if e else ''}{prazo}", ficha(m["chave"]), "Congresso Nacional",
                     novo=True, quadro=True, faz=self.faz(m["chave"]), regra="mpv", datas=[m["data"], m.get("prazo")])

    def vetos(self):
        for v in self.h.get("vetos_novos") or []:
            k = v.get("materia")
            self.poe(f"veto-{v['chave'][4:]}", f"Veto {'total' if v.get('total') else 'parcial'} publicado em {br(v['data'])}: {v['assunto'].strip(' .')}"
                     + (f", {rotulo(k)}." if k else ".") + (" O projeto não virou lei." if v.get("total") else " O resto do texto virou lei."),
                     ficha(k) if k else "/congresso/prazos", "Congresso Nacional", novo=True, faz=self.faz(k) if k else None, regra="veto", datas=[v["data"]])
        p = _ler(self.saida, "prazos.json") or {}
        if p.get("vetos"):
            tranca = sum(1 for v in p["vetos"] if v.get("sobrestando"))
            self.poe("vetos-a-votar", f"{plural(len(p['vetos']), 'veto espera', 'vetos esperam')} a decisão do Congresso; {plural(tranca, 'já tranca', 'já trancam')} a pauta das sessões conjuntas.",
                     "/congresso/prazos", "Congresso Nacional", regra="veto")

    def supremo(self):
        """Decisão do Supremo sobre lei ou emenda que saiu agora no Diário Oficial (coleta/supremo.py). Se julgou várias normas, vale a primeira, a do efeito mais forte."""
        for x in self.h.get("supremo") or []:
            acoes = " e ".join(a for a, _ in x["a"][:3])
            mais = f" A decisão atinge mais {plural(x['mais'], 'norma', 'normas')}." if x.get("mais") else ""
            self.poe(f"supremo-{x['a'][0][0].lower().replace(' ', '-').replace('.', '')}", f"Saiu no Diário Oficial de {br(x['p'])} a decisão do Supremo Tribunal Federal, julgada em {br(x['d'])}, sobre a norma {x['n']}"
                     + (f" ({x['u'].strip(' .')})" if x.get("u") else "") + f", {acoes}. Efeito registrado: {x['f'][0].lower() + x['f'][1:]}.{mais}", ficha(x["k"]) if x.get("k") else "/congresso/supremo",
                     "Senado Federal, a partir do Diário Oficial da União", novo=True, quadro=True, faz=self.faz(x["k"]) if x.get("k") else None, datas=[x["d"], x["p"]])

    def bancada(self):
        for m in (self.h.get("mudancas") or [])[:6]:
            quem = f"{'O deputado ou a deputada' if m['casa'] == 'camara' else 'O senador ou a senadora'} {m['nome']}"
            self.poe(f"mudanca-{m['id']}-{m['data']}", f"{quem}: {m['evento'][0].lower() + m['evento'][1:]}, em {br(m['data'])}." if m.get("evento") else f"{quem} trocou de partido em {br(m['data'])}: era {m['de']}, agora é {m['para']}.",
                     f"/parlamentar?id={m['id']}", CASA[m["casa"]], novo=True, quadro=True, datas=[m["data"]])

    def andamentos(self):
        for a in [a for a in self.h.get("andamentos") or [] if a.get("nivel") == "alto"][:8]:
            self.poe(f"andamento-{a['chave']}", f"{self.nome(a['chave'], ap=a.get('apelido'))}, de autoria do Executivo: {a['rotulo']}, em {br(a['data'])}.", ficha(a["chave"]), "Câmara dos Deputados e Senado Federal",
                     novo=True, quadro=True, faz=self.faz(a["chave"]) or self.ementa(a["chave"], a.get("ementa")), datas=[a["data"]])

    def agenda(self):
        h, rec = self.h, self.h.get("recesso")
        if rec and rec["inicio"] <= self.dia < rec["fim"]:
            self.poe("recesso", f"O Congresso está em recesso desde {br(rec['inicio'])}. Os trabalhos voltam depois de {br(rec['fim'])}.", "/congresso", "Congresso Nacional", quadro=True, regra="recesso", datas=[rec["inicio"], rec["fim"]])
        for e in h.get("pauta_hoje") or []:
            if e.get("plenario"):
                self.poe(f"sessao-{e['id']}", f"Hoje, {br(e['data'])}{', às ' + hora(e['hora']) if hora(e.get('hora')) else ''}, {(e['tipo'] or 'sessão').lower()} no {'Congresso Nacional' if e['casa'] == 'congresso' else 'Plenário ' + ('da Câmara' if e['casa'] == 'camara' else 'do Senado')}"
                         + (f", com {plural(e['n_itens'], 'item', 'itens')} na pauta" + (f", {plural(e['n_exec'], 'deles', 'deles')} de autoria do Executivo" if e.get("n_exec") else "") if e.get("n_itens") else "")
                         + (f". {e['titulo']}" if e.get("titulo") else "") + ".", "/congresso/pauta", CASA[e["casa"]], quadro=True, datas=[e["data"]])
        for e in h.get("fora_hoje") or []:
            if e.get("plenario"):
                self.poe(f"fora-{e['id']}", f"A sessão do {'Congresso' if e['casa'] == 'congresso' else 'Plenário ' + ('da Câmara' if e['casa'] == 'camara' else 'do Senado')} marcada para hoje, {br(e['data'])}, consta como {(e['situacao'] or 'fora da agenda').lower()}.",
                         "/congresso/pauta", CASA[e["casa"]], datas=[e["data"]])
        if h and not h.get("pauta_hoje"):
            self.poe("sem-pauta", f"Não há sessão nem reunião marcada para hoje, {br(self.dia)}, nas agendas da Câmara, do Senado e do Congresso.", "/congresso/pauta", "Câmara dos Deputados e Senado Federal", datas=[self.dia])
        e = h.get("proximo_evento")
        if e and not h.get("pauta_hoje"):
            self.poe("proximo-evento", f"Próximo evento marcado no Congresso: {(e['tipo'] or 'sessão').lower()} em {br(e['data'])}{', às ' + hora(e['hora']) if hora(e.get('hora')) else ''}, {e['orgao_nome']}. {e.get('titulo') or ''}.",
                     "/congresso/pauta", CASA[e["casa"]], datas=[e["data"]])

    def prazos(self):
        p, recesso = _ler(self.saida, "prazos.json") or {}, self.h.get("recesso")
        dias = {}
        for x in p.get("sancao") or []:
            if x.get("fim") and self.dia <= x["fim"][:10] <= self.ate and not x.get("resolvido"):
                dias.setdefault((x["fim"][:10], "sancao"), []).append((x.get("chave"), re.sub(r" \(.*$", "", x["identificacao"] or ""), x.get("apelido"), x.get("ementa")))
        parado = recesso and recesso["inicio"] <= self.dia < recesso["fim"]
        for x in p.get("mpvs") or []:
            if x.get("prazo_fim") and self.dia <= x["prazo_fim"][:10] <= self.ate and not parado:
                dias.setdefault((x["prazo_fim"][:10], "mpv"), []).append((x["chave"], rotulo(x["chave"]), x.get("apelido"), x.get("ementa")))
        for i, ((d, tipo), l) in enumerate(sorted(dias.items())):
            # primeiro os que têm nome de uso: são os que o leitor reconhece
            l = sorted(l, key=lambda x: not (x[2] or self.nomes.get(x[0])))
            nomes = "; ".join(self.nome(k, r, ap) + (f": {o}".rstrip(".") if not (ap or self.nomes.get(k)) and (o := self.faz(k) or self.ementa(k, e)) else "") for k, r, ap, e in l[:ITENS])
            o_que = (f"Em {br(d)} acaba o prazo do Presidente da República para sancionar ou vetar {plural(len(l), 'projeto', 'projetos')}" if tipo == "sancao"
                     else f"Em {br(d)} {plural(len(l), 'medida provisória perde', 'medidas provisórias perdem')} a validade, se o Congresso não votar antes")
            self.poe(f"prazo-{tipo}-{d}", f"{o_que}{', entre eles' if tipo == 'sancao' and len(l) > ITENS else ''}: {nomes}.", ficha(l[0][0]) if len(l) == 1 and l[0][0] else f"/congresso?dia={d}#vence",
                     "Congresso Nacional", quadro=i < 2, regra=tipo, faz=self.faz(l[0][0]) if len(l) == 1 else None, datas=[d])

    # ------------------------------------------------------------------------------------------------ governo
    def ministros(self):
        g = _ler(self.saida, "governo.json") or {}
        entram, ficam, novos_nomes = [], [], []
        for p in g.get("pastas") or []:
            t, a = p.get("titular") or {}, p.get("anuncio") or {}
            if (t.get("desde") or "") >= self.desde:
                self.poe(f"ministro-{p['slug']}", f"{t['nome']} assumiu {p['nome']} em {br(t['desde'])}{', interinamente' if t.get('interino') else ''}.", f"/ministerio?id={p['slug']}", "e-Agendas (CGU)", novo=True, datas=[t["desde"]])
            if a and a.get("assume", "") >= self.dia:
                (ficam if a.get("fica") else entram).append(f"{a['nome']} ({p['curto']})")
        novas = [x for x in g.get("novas") or [] if (x.get("assume") or "") >= self.dia]
        if entram or ficam or novas:
            d = g["assume"]
            self.poe("posse-ministros", f"Posse dos ministros em {br(d)}. Nomes já anunciados que entram: {', '.join(entram) or 'nenhum'}. Anunciados que continuam onde estão: {', '.join(ficam) or 'nenhum'}."
                     + (f" Ministérios novos: {'; '.join(x['nome'] + ', com ' + x['titular'] for x in novas)}." if novas else "") + f" Anúncios até {br(g['anuncios_ate'])}.",
                     "/governo", "Agência Gov e Agência Brasil", novo=g["anuncios_ate"] >= self.desde, datas=[d, g["anuncios_ate"]])

    def pedidos(self):
        i = _ler(self.saida, "governo/indicacoes.json") or {}
        for x in [x for x in i.get("itens") or [] if max(x.get("data") or "", (x.get("quando") or "") if x.get("sit") != "espera" else "") >= self.desde][:6]:
            sit = {"aprovado": "aprovada pelo Senado", "rejeitado": "rejeitada pelo Senado", "retirado": "retirada"}.get(x["sit"])
            quando = x.get("quando") if sit else x["data"]
            self.poe(f"indicacao-{x['cod']}", f"Indicação de {x['nome']} para {x['cargo']}: {sit or 'enviada ao Senado'} em {br(quando)}.", "/governo?aba=indicacoes", "Senado Federal", novo=True, regra="indicacao-senado", datas=[quando])
        c = _ler(self.saida, "governo/convocacoes.json") or {}
        for g in c.get("grupos") or []:
            q = next((q for q in g["q"] if q[9] in ("aprovado", "convite") and (q[10] or "") >= self.desde), None)
            if q:
                quem = " e ".join(c["pastas"].get(s, s) for s in g["p"])
                self.poe(f"convocacao-{q[12]}", f"{q[1]}, de {q[4]} ({q[5]}-{q[6]}), aprovado em {br(q[10])} na comissão {q[3]}: {'convite' if q[9] == 'convite' else 'convocação'} ao titular de {quem}. Assunto: {g.get('s') or g.get('e')}.",
                         "/governo?aba=convocacoes", CASA["camara" if q[0] == "c" else "senado"], novo=True, regra="convocacao", datas=[q[10]])
        r = _ler(self.saida, "governo/informacoes.json") or {}
        fim = (dt.date.fromisoformat(self.dia) + dt.timedelta(days=7)).isoformat()
        vence = [q for g in r.get("grupos") or [] for q in g["q"] if q[9] == "prazo" and self.dia <= (q[10] or "") <= fim]
        if vence:
            self.poe("requerimentos-7-dias", f"{plural(len(vence), 'requerimento de informação do Congresso a ministro tem', 'requerimentos de informação do Congresso a ministros têm')} prazo de resposta entre {br(self.dia)} e {br(fim)}.",
                     "/governo?aba=requerimentos", "Câmara dos Deputados e Senado Federal", regra="requerimento-informacao", datas=[self.dia, fim])

    def emendas(self):
        e = self.h.get("emendas")
        # dois arquivos com a mesma data não se comparam numa frase que só diz o dia (recortes/emendas.py junta os do mesmo dia)
        if e and not e.get("sem_comparacao") and (e.get("data_arquivo") or "")[:10] >= self.desde and (e.get("data_anterior") or "")[:10] < e["data_arquivo"][:10] and (e["d_pago"] > 0 or e["d_empenhado"] > 0):
            partes = [f"{reais(e[k])} {t}" for k, t in (("d_pago", "pagos"), ("d_empenhado", "empenhados")) if e[k] > 0]
            self.poe("emendas", f"Emendas parlamentares: {' e '.join(partes)} a mais no arquivo de {br(e['data_arquivo'])} do Portal da Transparência, em relação ao de {br(e['data_anterior'])}.", "/emendas", "Portal da Transparência (CGU)",
                     novo=True, quadro=True, datas=[e["data_arquivo"], e["data_anterior"]])

    # ------------------------------------------------------------------------------------------------ agências oficiais
    def das_agencias(self):
        n, titulos = 0, set()
        for x in sorted(self.noticias, key=lambda x: x["q"], reverse=True):
            t = sem_acento(x["t"])
            if x["q"][:10] < self.desde or n == NOTICIAS or t in titulos or not x["l"].startswith(AGENCIAS[x["v"]]) or (x["v"] == "agu" and not x.get("stf")):
                continue
            if _FORA.search(t) or _DE_COMISSAO.match(t) or not (_DO_ASSUNTO.search(t) or x.get("via") == "Planalto") or (x["v"] == "brasil" and x.get("r") not in EDITORIAS_BRASIL):
                continue
            titulos.add(t)
            n += 1
            # o fato pode ser mais velho que a notícia: a data do veto citado vai junto
            citados = [k for k, _ in x.get("x") or []]
            vetos = {v["chave"]: v for v in (_ler(self.saida, "prazos.json") or {}).get("vetos") or []}
            velho = next((vetos[k] for k in citados if k in vetos and vetos[k].get("publicacao")), None) or next((v for v in vetos.values() if v.get("materia_vetada") in citados and v.get("publicacao")), None)
            k = next((k for k in citados if self.faz(k)), None)
            self.poe("noticia-" + hashlib.sha1(x["l"].encode()).hexdigest()[:8], f"{VEICULOS[x['v']]}, {br(x['q'])}, {hora(x['q'][11:16])}: “{x['t']}”." + (f" O veto é de {br(velho['publicacao'])}." if velho else ""),
                     x["l"], VEICULOS[x["v"]], novo=True, faz=f"{rotulo(k)}: {self.faz(k)}" if k else None, regra="veto" if velho else None, datas=[x["q"], velho and velho["publicacao"]])

    def montar(self):
        for f in (self.votacoes, self.medidas, self.vetos, self.supremo, self.andamentos, self.ministros, self.pedidos, self.bancada, self.emendas, self.agenda, self.prazos, self.das_agencias):
            f()
        return sorted(self.l, key=lambda x: not x["novo"])


def gerar(saida, hoje, gravar, noticias=None):
    """Uma falha aqui só deixa o dia sem nota: a capa abre sem ela."""
    d = {"dia": hoje.isoformat(), "fatos": []}
    try:
        f = Fatos(saida, hoje, noticias)
        d |= {"desde": f.desde, "fatos": f.montar()}
    except Exception as e:
        d["erro"] = f"{type(e).__name__}: {e}"
        if os.environ.get("PAINEL_DEBUG"):
            raise
    gravar(saida, "nota/fatos.json", d)
    return d
