"""Validação antes de publicar.

Cada regra devolve (nivel, mensagem). nivel "erro" impede a troca do dado: vale o anterior.
nivel "aviso" publica, mas aparece em /dados.
"""
import datetime as dt
import json
import os
import re

import duckdb

ENCOLHIMENTO_MAXIMO = 0.20
# Proposições sem ementa: a Câmara às vezes registra um projeto com a ementa em branco (PL 6463/2026, apresentado em
# 17/12/2026, veio assim na API e no arquivo anual; era 1 em 27.647). Até 10 publicam com aviso em /dados; mais que
# isso indica arquivo mal lido ou coluna trocada na fonte e reprova a coleta (vale o dado anterior).
SEM_EMENTA_MAXIMO = 10


def _ler(d, nome):
    with open(os.path.join(d, nome), encoding="utf-8") as f:
        return json.load(f)


def _encolheu(novo, anterior, chave):
    a, n = (anterior or {}).get(chave), (novo or {}).get(chave)
    if not a or n is None:
        return None
    if n < a * (1 - ENCOLHIMENTO_MAXIMO):
        return f"{chave}: {n} contra {a} na coleta anterior (queda maior que {int(ENCOLHIMENTO_MAXIMO * 100)}%)"
    return None


def regras_do_supremo(pasta, r, hoje):
    """As decisões do Supremo que a base do Senado registra (coleta/supremo.py) e o que se anota à mão sobre elas (textos/supremo). [(nível, mensagem)]."""
    from tratamento import supremo as st
    out, textos = [], os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "textos", "supremo")
    decisoes, normas = _ler(pasta, "decisoes.json"), _ler(pasta, "normas.json")
    n, com = len(decisoes), sum(1 for d in decisoes if d["normas"])
    out.append(("ok" if n >= 250 else "erro", f"{n} decisões do Supremo desde 2023, publicadas no Diário Oficial"))
    out.append(("ok" if com >= 0.95 * n else "erro", f"{com} delas dizem a norma julgada"))
    novos = sorted({ef for d in decisoes for x in d["normas"] for _, ef in x["itens"] if not st.conhecido(ef)})
    out.append(("aviso" if novos else "ok", f"efeito que a regra não conhece, mostrado como \"{st.EFEITOS['outro'].lower()}\": {'; '.join(novos[:4])}" if novos else "todos os efeitos registrados têm nome na tela"))
    falta = {x["id"] for d in decisoes for x in d["normas"] if x["id"]} - set(normas)
    out.append(("aviso" if falta else "ok", f"normas julgadas sem a ementa: {len(falta)}"))
    trocadas = [st.acao(d["tipo"], d["numero"]) for d in decisoes if d["publicado"] and d["publicado"] < d["data"]]
    out.append(("ok", f"data de julgamento errada na base, depois da publicação: {', '.join(trocadas) or 'nenhuma'}"))
    ult = r.get("ultima_publicacao")
    dias = (hoje - dt.date.fromisoformat(ult)).days if ult else None
    # o Plenário para em julho e de 20/12 a 31/01, e a decisão leva umas três semanas até o Diário Oficial
    out.append(("ok" if dias is not None and dias <= 75 else "aviso", f"a decisão mais nova saiu no Diário Oficial há {dias} dias"))
    # o Supremo deu prazo para fazer ou refazer uma lei: ele tem de estar anotado, porque nem sempre o texto do acórdão ou a nota do Senado o trazem
    c = _ler(textos, "prazos.json")
    com_prazo, sem = {x["acao"]: x for x in c["prazos"]}, {x["acao"] for x in c["sem_prazo"]}
    for d in decisoes:
        acao, textos_da_acao = st.acao(d["tipo"], d["numero"]), [d["texto"], *(x.get("nota") for x in d["normas"])]
        no_texto = st.prazo_no_texto(*textos_da_acao)
        omissao = any(st.efeito(ef) == "omissao" for x in d["normas"] for ef in [x["efeito"], *(e for _, e in x["itens"])])
        if acao not in com_prazo and acao not in sem and (omissao or st.prazo_no_texto(*textos_da_acao, ao_congresso=True)):
            out.append(("aviso", f"{acao}, de {d['data'][8:]}/{d['data'][5:7]}/{d['data'][:4]}: falta conferir se o Supremo deu prazo ao Congresso (textos/supremo/prazos.json)"))
        elif acao in sem and no_texto:
            out.append(("erro", f"{acao}: está entre as ações sem prazo, e o texto diz {' '.join(f'{v} {k}' for k, v in no_texto.items())}"))
        elif acao in com_prazo and no_texto and any(com_prazo[acao].get(k) != v for k, v in no_texto.items()):
            out.append(("erro", f"{acao}: o texto do acórdão diz prazo de {' '.join(f'{v} {k}' for k, v in no_texto.items())}, e o anotado é outro"))
    out += [("aviso", a) for a in r.get("avisos") or []]
    return out


def regra_materias(materias, arquivos):
    """Matérias em português que a lista do GDELT trouxe nesta coleta. Devolve (nivel, mensagem).

    A coleta lê só o que saiu desde a anterior. Um dia inteiro passa de 250 arquivos e traz mais de 10 mil matérias; a segunda
    coleta do mesmo dia lê poucos arquivos e traz poucas, sem que isso seja falha. Cobra-se, então, por arquivo, até o mínimo do dia.
    """
    if not arquivos:
        return "ok", "nenhum arquivo novo na lista do GDELT desde a coleta anterior"
    minimo = min(1000, 10 * arquivos)
    return ("ok" if materias >= minimo else "erro"), f"{materias} matérias em português em {arquivos} arquivos do GDELT (mínimo: {minimo})"


def regra_sites(lidos, fila):
    """Sites de prefeitura visitados nesta coleta. Devolve (nivel, mensagem).

    Cada site volta a ser visto em 10 ou 45 dias (coleta/sites_prefeituras.py). Com todos no prazo, a coleta não visita nenhum, e isso
    não é falha. Falha é ter site por visitar e não conseguir ler nenhum.
    """
    if not lidos and not fila:
        return "ok", "nenhum site de prefeitura por visitar: todos foram vistos dentro do prazo"
    return ("ok" if lidos else "erro"), f"{lidos} sites de prefeitura lidos nesta coleta" + (f"; {fila} por ler" if fila else "")


def _nome_prop(t, n, a):
    return f"{t} {n}/{a}"


def regra_sem_ementa(linhas):
    """linhas: (siglaTipo, numero, ano, dataApresentacao) de cada proposição sem ementa. Devolve (nivel, mensagem)."""
    if not linhas:
        return "ok", "proposições sem ementa: 0"
    nomes = ", ".join(_nome_prop(*x[:3]) + (f" de {x[3][8:10]}/{x[3][5:7]}/{x[3][:4]}" if x[3] else "") for x in linhas[:5])
    nomes += f" e mais {len(linhas) - 5}" if len(linhas) > 5 else ""
    if len(linhas) > SEM_EMENTA_MAXIMO:
        return "erro", f"proposições sem ementa: {len(linhas)}, mais que as {SEM_EMENTA_MAXIMO} toleradas ({nomes})"
    return "aviso", f"proposições sem ementa na fonte: {len(linhas)} ({nomes}); vão ao site sem ementa até a Câmara registrá-la"


def regra_queda_vetos(resumo, resumo_anterior):
    """Queda grande de vetos só passa quando a fonte confirma, veto a veto, que os que saíram da lista não tramitam mais
    (coleta/congresso.py grava a conferência em resumo["vetos_saidos"]). Devolve (nivel, mensagem)."""
    m = _encolheu(resumo, resumo_anterior, "vetos")
    if not m:
        return "ok", f"vetos: sem queda relevante ({(resumo or {}).get('vetos')})"
    s = (resumo or {}).get("vetos_saidos")
    n, a = resumo["vetos"], resumo_anterior["vetos"]
    if not s:
        return "erro", m + "; sem a conferência dos vetos que saíram da lista"
    if s["total"] >= a - n and s["sem_tramitacao"] == s["total"]:
        sit = "; ".join(f"{k.lower()}: {q}" for k, q in sorted(s["situacoes"].items(), key=lambda x: -x[1]))
        return "ok", (f"vetos: {n} contra {a} na coleta anterior; os {s['total']} que saíram da lista não tramitam mais, "
                      f"conferidos um a um no processo do Senado ({sit})")
    if s["total"] < a - n:
        return "erro", m + f"; a conferência achou só {s['total']} vetos fora da lista, menos que a queda de {a - n}"
    falta = s["total"] - s["sem_tramitacao"]
    ex = (s.get("ainda_tramitando") or []) + (s.get("sem_resposta") or [])
    return "erro", m + f"; dos {s['total']} que saíram, {falta} não tiveram confirmado o fim da tramitação" + (f" (ex.: {', '.join(ex[:3])})" if ex else "")


def _aviso_informacoes(d, nome, resumo, resumo_anterior, chave, ok, aviso):
    """Os requerimentos de informação são só uma aba: se faltam, a página diz, e o resto da Casa é publicado do mesmo jeito."""
    if not os.path.exists(os.path.join(d, nome)):
        aviso("requerimentos de informação: não vieram nesta coleta")
        return
    m = _encolheu(resumo, resumo_anterior, chave)
    (aviso if m else ok)(m or f"requerimentos de informação: sem queda relevante ({(resumo or {}).get(chave)})")


def validar_fonte(fonte, d, resumo, resumo_anterior, hoje=None):
    hoje = hoje or dt.date.today()
    regras = []
    ok = lambda m: regras.append(("ok", m))
    erro = lambda m: regras.append(("erro", m))
    aviso = lambda m: regras.append(("aviso", m))
    try:
        if fonte == "camara":
            dep = _ler(d, "deputados_atuais.json")
            ids = [x["id"] for x in dep]
            n = len(ids)
            (ok if n == 513 else aviso if 500 <= n < 513 else erro)(f"{n} deputados em exercício (esperado: 513)")
            (ok if len(set(ids)) == n else erro)("identificadores de deputados únicos" if len(set(ids)) == n else "deputados repetidos")
            part = {x.get("siglaPartido") for x in dep}
            (ok if len(part) >= 10 else erro)(f"{len(part)} partidos com deputados em exercício")
            con = duckdb.connect()
            futuras = con.execute(f"select count(*) from read_parquet('{d}/votacoes.parquet') where data > '{hoje.isoformat()}'").fetchall()[0][0]
            (ok if futuras == 0 else erro)(f"votações com data futura: {futuras}")
            sem = con.execute(f"""select count(*) from read_parquet('{d}/votos.parquet') v
                                   where v.idVotacao not in (select id from read_parquet('{d}/votacoes.parquet'))""").fetchall()[0][0]
            (ok if sem == 0 else aviso)(f"votos sem votação correspondente: {sem}")
            dup = con.execute(f"select count(*) - count(distinct idVotacao || '-' || deputado_id) from read_parquet('{d}/votos.parquet')").fetchall()[0][0]
            (ok if dup == 0 else erro)(f"votos repetidos (mesmo deputado na mesma votação): {dup}")
            for col in ("id", "siglaTipo", "numero", "ano"):
                nulos = con.execute(f"select count(*) from read_parquet('{d}/proposicoes.parquet') where {col} is null").fetchall()[0][0]
                (ok if nulos == 0 else erro)(f"proposições sem {col}: {nulos}")
            sem_ementa = con.execute(f"""select siglaTipo, numero, ano, dataApresentacao from read_parquet('{d}/proposicoes.parquet')
                                         where ementa is null or trim(ementa) = '' order by dataApresentacao""").fetchall()
            regras.append(regra_sem_ementa(sem_ementa))
            for k in ("votacoes", "votos", "proposicoes", "comissoes", "partidos"):
                m = _encolheu(resumo, resumo_anterior, k)
                (erro if m else ok)(m or f"{k}: sem queda relevante ({(resumo or {}).get(k)})")
            # sem o tema, o voto por tema e os filtros encolhem, mas nada fica errado: avisa e publica
            m = _encolheu(resumo, resumo_anterior, "com_tema")
            (aviso if m else ok)(m or f"proposições com tema: {(resumo or {}).get('com_tema')}")
            _aviso_informacoes(d, "informacoes_abertas.json", resumo, resumo_anterior, "informacoes_abertas", ok, aviso)
        elif fonte == "senado":
            sen = _ler(d, "senadores.json")
            ids = [s["IdentificacaoParlamentar"]["CodigoParlamentar"] for s in sen]
            n = len(ids)
            (ok if n == 81 else aviso if 78 <= n < 81 else erro)(f"{n} senadores em exercício (esperado: 81)")
            (ok if len(set(ids)) == n else erro)("identificadores de senadores únicos" if len(set(ids)) == n else "senadores repetidos")
            vot = _ler(d, "votacoes.json")
            fut = sum(1 for v in vot if (v.get("dataSessao") or "") > hoje.isoformat())
            (ok if fut == 0 else erro)(f"votações com data futura: {fut}")
            semv = sum(1 for v in vot if v.get("votacaoSecreta") == "N" and not v.get("votos"))
            (ok if semv == 0 else aviso)(f"votações abertas sem votos registrados: {semv}")
            com = _ler(d, "comissoes.json")
            (ok if len(com) >= 10 else erro)(f"{len(com)} comissões permanentes")
            for k in ("votacoes", "comissoes", "processos_senado"):
                m = _encolheu(resumo, resumo_anterior, k)
                (erro if m else ok)(m or f"{k}: sem queda relevante ({(resumo or {}).get(k)})")
            _aviso_informacoes(d, "informacoes.json", resumo, resumo_anterior, "informacoes", ok, aviso)
        elif fonte == "congresso":
            mpv = _ler(d, "mpv.json")
            (ok if all(x.get("identificacao") for x in mpv) else erro)(f"{len(mpv)} medidas provisórias com identificação")
            pz = _ler(d, "prazos.json")
            (ok if all(x.get("fimPrazo") for x in pz) else aviso)(f"{len(pz)} prazos vigentes com data final")
            vet = _ler(d, "vetos.json")
            (ok if all((x.get("Materia") or {}).get("Numero") for x in vet) else erro)(f"{len(vet)} vetos com número")
            regras.append(regra_queda_vetos(resumo, resumo_anterior))
            for k in ("processos_presidencia", "processos_executivo"):
                m = _encolheu(resumo, resumo_anterior, k)
                (erro if m else ok)(m or f"{k}: sem queda relevante ({(resumo or {}).get(k)})")
        elif fonte == "discursos":
            chaves, futuras, sem_data = set(), 0, 0
            repetidas = 0
            for casa, esperado in (("camara", 513), ("senado", 81)):
                dd = _ler(d, f"{casa}.json")
                r = (resumo or {}).get(casa) or {}
                n = len(dd)
                if r.get("falhou"):
                    aviso(f"{casa}: o serviço não respondeu ({r['falhou'][:160]}); " + (f"vale o dado de {r.get('atualizado_em')}" if n else "sem discursos desta Casa"))
                (ok if n >= esperado * 0.95 else aviso if n or r.get("falhou") else erro)(f"{casa}: {n} parlamentares com discursos guardados (em exercício: {r.get('parlamentares')})")
                for v in dd.values():
                    for it in v.get("itens", []):
                        if it["k"] in chaves:
                            repetidas += 1
                        chaves.add(it["k"])
                        if not it.get("d"):
                            sem_data += 1
                        elif it["d"] > hoje.isoformat():
                            futuras += 1
                if r.get("pendentes"):
                    aviso(f"{casa}: {r['pendentes']} parlamentares ainda sem a legislatura inteira (a coleta continua na próxima rotina)")
            (ok if repetidas == 0 else erro)(f"discursos com chave repetida: {repetidas}")
            (ok if futuras == 0 else erro)(f"discursos com data futura: {futuras}")
            (ok if sem_data == 0 else erro)(f"discursos sem data: {sem_data}")
            m = _encolheu(resumo, resumo_anterior, "discursos")
            (erro if m else ok)(m or f"discursos: sem queda relevante ({(resumo or {}).get('discursos')})")
        elif fonte == "emendas":
            con = duckdb.connect()
            arq = os.path.join(d, "emendas.parquet")
            cols = {c[0] for c in con.execute(f"describe select * from read_parquet('{arq}')").fetchall()}
            faltam = {"codigo", "ano", "tipo", "cod_autor", "autor", "empenhado", "liquidado", "pago", "rap_pago"} - cols
            (ok if not faltam else erro)("colunas esperadas presentes" if not faltam else "colunas ausentes: " + ", ".join(sorted(faltam)))
            anos = con.execute(f"select min(ano), max(ano), count(*) from read_parquet('{arq}')").fetchone()
            (ok if anos[1] and anos[1] >= hoje.year - 1 else erro)(f"emendas de {anos[0]} a {anos[1]} ({anos[2]} linhas)")
            neg = con.execute(f"select count(*) from read_parquet('{arq}') where empenhado < 0 or pago < 0").fetchone()[0]
            (ok if neg == 0 else aviso)(f"emendas com valor empenhado ou pago negativo: {neg}")
            maior = con.execute(f"select count(*) from read_parquet('{arq}') where pago > empenhado + 0.01").fetchone()[0]
            (ok if maior == 0 else aviso)(f"emendas com pago maior que o empenhado: {maior}")
            tipos = {r[0] for r in con.execute(f"select distinct tipo from read_parquet('{arq}')").fetchall()}
            from tratamento.emendas import TIPOS
            novos = tipos - set(TIPOS)
            (ok if not novos else aviso)("tipos de emenda conhecidos" if not novos else "tipos de emenda novos na fonte: " + ", ".join(sorted(novos)))
            for k in ("emendas", "convenios", "parcerias", "favorecidos"):
                m = _encolheu(resumo, resumo_anterior, k)
                (erro if m else ok)(m or f"{k}: sem queda relevante ({(resumo or {}).get(k)})")
        elif fonte == "municipios":
            con = duckdb.connect()
            n, dist, pop, sem_pop, sem_pib, sem_tse = con.execute(f"""select count(*), count(distinct ibge), sum(pop), count(*) filter (pop is null), count(*) filter (pib is null),
                count(*) filter (tse is null) from read_parquet('{d}/municipios.parquet')""").fetchone()
            (ok if 5565 <= n <= 5600 and dist == n else erro)(f"{n} municípios, {dist} códigos do IBGE diferentes (esperado: 5.571)")
            (ok if 190e6 < (pop or 0) < 240e6 else erro)(f"população somada: {pop}")
            (ok if sem_pop == 0 else aviso)(f"municípios sem população: {sem_pop}")
            (ok if sem_pib <= 5 else aviso if sem_pib < 60 else erro)(f"municípios sem PIB na fonte: {sem_pib}")
            (ok if sem_tse == 0 else aviso)(f"municípios sem código do TSE: {sem_tse}")
            ufs = _ler(d, "ufs.json")
            (ok if len(ufs) == 27 else erro)(f"{len(ufs)} estados")
            dif = abs(sum(u["pop"] or 0 for u in ufs.values()) - (pop or 0))
            (ok if dif <= 100 else aviso)(f"diferença entre a soma dos municípios e a dos estados: {dif} habitantes")
            # a divisão regional do IBGE é de 2017 e só muda na próxima revisão (2027 a 2029): número novo é revisão ou erro, e a página cita os dois
            im, it, partidas, sem = con.execute(f"""select count(distinct (uf, imediata)), count(distinct (uf, intermediaria)), count(distinct (uf, imediata, intermediaria)) - count(distinct (uf, imediata)),
                count(*) filter (coalesce(imediata, '') = '' or coalesce(intermediaria, '') = '') from read_parquet('{d}/municipios.parquet')""").fetchone()
            (ok if partidas == 0 and sem == 0 else erro)(f"cada município numa região imediata, e cada imediata numa só intermediária: {sem} municípios sem região e {partidas} regiões partidas")
            (ok if (im, it) == (510, 133) else aviso)(f"{im} regiões imediatas e {it} intermediárias (esperado: 510 e 133, a divisão de 2017)")
        elif fonte == "mapas":
            r = resumo or {}
            (ok if 5565 <= r.get("municipios", 0) <= 5600 and r.get("municipios_min") == r.get("municipios") else erro)(f"contorno de {r.get('municipios')} municípios (esperado: 5.570, a malha de 2022)")
            (ok if r.get("ufs") == 27 else erro)(f"contorno de {r.get('ufs')} estados")
            (ok if r.get("pontos", 0) > 300000 else erro)(f"{r.get('pontos')} pontos no contorno")
        elif fonte == "carta":
            r = resumo or {}
            (ok if 5560 <= r.get("sedes", 0) <= 5620 else erro)(f"sede de {r.get('sedes')} municípios (esperado: 5.571)")
            for k, minimo, nome in (("rodovias", 5000, "traços de rodovia"), ("aguas", 5000, "massas de água"), ("areas_urbanas", 6000, "áreas urbanas"), ("paises", 10, "contornos de países vizinhos")):
                (ok if r.get(k, 0) >= minimo else erro)(f"{r.get(k)} {nome}")
        elif fonte == "perfil":
            con, arq = duckdb.connect(), f"read_parquet('{d}/perfil.parquet')"
            n = dict(con.execute(f"select chave, count(distinct loc) from {arq} where length(loc) = 7 group by 1").fetchall())
            censo = ("idade", "alfab", "urb", "esg_rede", "agua", "lixo", "internet", "renda", "superior", "cresc", "h00", "m20", "pib_serv")
            falta = [k for k in censo if n.get(k, 0) < 5560]
            (erro if falta else ok)(f"tabelas do IBGE com menos de 5.560 municípios: {', '.join(falta)}" if falta else f"{len(censo)} indicadores do IBGE em {n['idade']} municípios")
            for k, minimo, nome in (("idhm", 5550, "IDHM"), ("ideb_ai", 5200, "Ideb"), ("rec", 5400, "receitas da prefeitura"), ("mort", 5500, "mortalidade infantil"), ("pib_pc", 5560, "PIB por habitante")):
                (ok if n.get(k, 0) >= minimo else erro)(f"{nome} em {n.get(k, 0)} municípios")
            estados = con.execute(f"select count(distinct loc) from {arq} where length(loc) = 2 and loc <> 'BR'").fetchone()[0]
            (ok if estados == 27 else erro)(f"{estados} estados")
            # a pirâmide de idades tem de somar a população do Censo de 2022: 203.080.756
            br = con.execute(f"select sum(valor) from {arq} where loc = 'BR' and regexp_matches(chave, '^[hm][0-9]{{2}}$')").fetchone()[0] or 0
            (ok if abs(br - 203080756) < 1000 else erro)(f"pessoas por sexo e idade no país: {br:.0f} (Censo 2022: 203.080.756)")
            idh_uf = con.execute(f"select count(distinct loc), min(ate) from (select loc, max(ano) as ate from {arq} where chave = 'idhm' and length(loc) = 2 and loc <> 'BR' group by 1)").fetchone()
            (ok if idh_uf[0] == 27 and idh_uf[1] >= 2021 else erro)(f"IDH de {idh_uf[0]} estados, até {idh_uf[1]}")
            fora = con.execute(f"select count(*) from {arq} where chave like 'idhm%' and (valor <= 0 or valor >= 1)").fetchone()[0]
            (ok if not fora else erro)(f"IDHM fora da faixa de 0 a 1: {fora}")
        elif fonte == "transferencias":
            meses = sorted((resumo or {}).get("arquivos") or {})
            esperado = (hoje.year - int(meses[0][:4])) * 12 + hoje.month - int(meses[0][4:]) if meses else 0
            (ok if len(meses) >= esperado else erro)(f"{len(meses)} meses, de {meses[0] if meses else None} a {meses[-1] if meses else None}")
            con = duckdb.connect()
            total, neg, tipos = con.execute(f"select sum(valor), count(*) filter (valor < 0), count(distinct tipo) from read_parquet('{d}/2*.parquet')").fetchone()
            (ok if total and total / max(len(meses), 1) > 30e9 else erro)(f"média de R$ {(total or 0) / max(len(meses), 1) / 1e9:.1f} bilhões transferidos por mês")
            (ok if tipos == 2 else aviso)(f"tipos de transferência na fonte: {tipos} (esperado: 2)")
            cods = con.execute(f"select count(*) from read_parquet('{d}/codigos.parquet')").fetchone()[0]
            (ok if cods >= 5560 else erro)(f"{cods} códigos de município no arquivo")
            m = _encolheu(resumo, resumo_anterior, "linhas")
            (erro if m else ok)(m or f"pagamentos: sem queda relevante ({(resumo or {}).get('linhas')})")
        elif fonte == "empenhos":
            con = duckdb.connect()
            arq = f"read_parquet('{d}/2*.parquet')"
            ate, fut, sem_cod, com, tot = con.execute(f"""select max(data), count(*) filter (data > '{hoje.isoformat()}'), count(*) filter (codigo is null),
                sum(empenhado) filter (ibge is not null), sum(empenhado) from {arq}""").fetchone()
            dias = (hoje - ate).days if ate else 999
            (ok if dias <= 15 else aviso if dias <= 60 else erro)(f"empenhos até {ate.strftime('%d/%m/%Y') if ate else None}, {dias} dias antes da coleta")
            (ok if fut == 0 else erro)(f"documentos com data futura: {fut}")
            (ok if sem_cod == 0 else aviso)(f"documentos sem código de emenda: {sem_cod}")
            parte = 100 * (com or 0) / (tot or 1)
            (ok if parte >= 50 else erro)(f"valor empenhado com município identificado: {parte:.0f}%")
            m = _encolheu(resumo, resumo_anterior, "empenhos")
            (erro if m else ok)(m or f"empenhos: sem queda relevante ({(resumo or {}).get('empenhos')})")
        elif fonte == "eleicoes":
            r = resumo or {}
            (ok if 5500 <= r.get("municipios_com_prefeito_eleito", 0) <= 5570 else erro)(f"prefeito eleito em {r.get('municipios_com_prefeito_eleito')} municípios")
            nv, cv = r.get("vereadores_2024", 0), r.get("vereadores_com_votos", 0)
            (ok if nv >= 57000 and cv >= 0.995 * nv else erro)(f"{nv} vereadores eleitos em 2024, {cv} com a votação encontrada")
            (ok if r.get("prefeitos_com_votos", 0) >= 5500 else erro)(f"votação do prefeito eleito em 2024 em {r.get('prefeitos_com_votos')} municípios")
            (ok if r.get("municipios_2026", 0) >= 5565 else erro)(f"votos de 2026 em {r.get('municipios_2026')} municípios")
            el = r.get("eleitos_2026") or {}
            certo = el == {"1": 1, "3": 27, "5": 54, "6": 513, "7": 1035, "8": 24}
            (ok if certo else erro)(f"eleitos de 2026 no arquivo: {el.get('1')} presidente, {el.get('3')} governadores, {el.get('5')} senadores, {el.get('6')} deputados federais e {(el.get('7') or 0) + (el.get('8') or 0)} estaduais e distritais")
            con = duckdb.connect()
            dif = con.execute(f"""select count(*) from (select sq, turno, sum(votos) v from read_parquet('{d}/votos_2026.parquet') group by 1, 2) a
                join read_parquet('{d}/candidatos_2026.parquet') c using (sq, turno) where a.v <> c.votos and (c.cargo <> 1 or a.v > c.votos)""").fetchone()[0]   # presidente: o total soma o exterior
            (ok if dif == 0 else erro)(f"candidatos com soma dos municípios diferente do total: {dif}")
        elif fonte == "historico":
            r = resumo or {}
            # PT no 2º turno para presidente, com o voto no exterior: tem de dar o resultado oficial que o TSE proclamou
            oficial = {"2002": 61.27, "2006": 60.83, "2010": 56.05, "2014": 51.64, "2018": 44.87, "2022": 50.90}
            pt = {a: round(100 * x["votos"] / x["total"], 2) for a, x in (r.get("pt") or {}).items()}
            (ok if pt == oficial else erro)(f"PT no 2º turno, no país: {', '.join(f'{a} {v:.2f}%' for a, v in pt.items())} (oficial: {', '.join(f'{v:.2f}%' for v in oficial.values())})")
            poucos = {a: x["municipios"] for a, x in (r.get("pt") or {}).items() if x["municipios"] < 5560}
            (ok if not poucos else erro)(f"2º turno para presidente em menos de 5.560 municípios: {poucos or 'nenhum ano'}")
            con = duckdb.connect()
            anos = dict(con.execute(f"select ano, count(distinct tse) from read_parquet('{d}/prefeitos.parquet') group by 1").fetchall())
            (ok if sorted(anos) == [2004, 2008, 2012, 2016, 2020] and min(anos.values()) >= 5550 else erro)(f"municípios com prefeito eleito: {', '.join(f'{a}: {n}' for a, n in sorted(anos.items()))}")
            (ok if r.get("dois_eleitos_no_dia") == 0 else erro)(f"cidades com dois prefeitos eleitos no mesmo dia: {r.get('dois_eleitos_no_dia')}")
            sp = {str(a): (n, p) for a, n, p in con.execute(f"select ano, nome, round(100.0 * votos / total, 2) from read_parquet('{d}/prefeitos.parquet') where tse = '71072'").fetchall()}
            certo = {a: v for a, (_, v) in sp.items()} == {"2004": 54.86, "2008": 60.72, "2012": 55.57, "2016": 53.29, "2020": 59.38}
            (ok if certo else erro)(f"eleitos na cidade de São Paulo, contra o resultado oficial: {', '.join(f'{a} {v}%' for a, (_, v) in sorted(sp.items()))}")
            chegaram = r.get("chegaram_no_cargo") or {}
            (ok if len(chegaram) == 5 and all(50 <= n <= 400 for n in chegaram.values()) else erro)(f"chegaram à eleição seguinte já no cargo, sem ter sido eleitos: {', '.join(f'{int(a) + 4}: {n}' for a, n in chegaram.items())}")
        elif fonte == "carreiras":
            r = resumo or {}
            (ok if r.get("parlamentares", 0) >= 0.9 * max(1, r.get("procurados", 0)) and r.get("parlamentares", 0) >= 500 else erro)(f"candidaturas de {r.get('parlamentares')} dos {r.get('procurados')} parlamentares procurados")
            (ok if r.get("cargos", 0) >= 500 else aviso)(f"cargos informados por {r.get('cargos')} deputados")
            if r.get("sem_votos"):
                aviso(f"votos de {', '.join(map(str, r['sem_votos']))} entram na próxima rodada")
        elif fonte == "bolsa_familia":
            r = resumo or {}
            (ok if r.get("municipios", 0) >= 5560 else erro)(f"{r.get('municipios')} municípios no último mês")
            (ok if 10e6 < r.get("familias", 0) < 30e6 else erro)(f"{r.get('familias')} famílias no último mês ({r.get('ultimo_mes')})")
            u = r.get("ultimo_mes") or 0
            atraso = (hoje.year - u // 100) * 12 + hoje.month - u % 100
            (ok if atraso <= 2 else aviso)(f"último mês publicado: {u % 100:02d}/{u // 100}")
        elif fonte == "mcmv":
            r = resumo or {}
            (ok if r.get("uh_entregues", 0) <= r.get("uh_ogu", 0) else erro)(f"moradias entregues ({r.get('uh_entregues')}) não passam das contratadas ({r.get('uh_ogu')})")
            for k in ("empreendimentos", "uh_ogu", "uh_fgts"):
                m = _encolheu(resumo, resumo_anterior, k)
                (erro if m or not r.get(k) else ok)(m or f"{k}: sem queda relevante ({r.get(k)})")
        elif fonte == "mais_medicos":
            r = resumo or {}
            (ok if r.get("municipios", 0) >= 5000 else erro)(f"{r.get('municipios')} municípios no arquivo")
            (ok if 0 < r.get("ocupadas", 0) <= r.get("vagas", 0) else erro)(f"{r.get('ocupadas')} vagas ocupadas de {r.get('vagas')} ativas")
            m = _encolheu(resumo, resumo_anterior, "ocupadas")
            (erro if m else ok)(m or "vagas ocupadas: sem queda relevante")
        elif fonte == "novo_pac":
            r = resumo or {}
            (ok if r.get("completa") else aviso)(f"{r.get('propostas')} de {r.get('propostas_na_fonte')} propostas selecionadas lidas")
            (ok if not r.get("proponentes_pendentes") else aviso)(f"cadastros de proponente ou programa sem resposta: {r.get('proponentes_pendentes')}")
            if r.get("completa") and (resumo_anterior or {}).get("completa"):
                m = _encolheu(resumo, resumo_anterior, "propostas")
                (erro if m else ok)(m or "propostas: sem queda relevante")
        elif fonte == "cauc":
            r = resumo or {}
            (ok if r.get("estados") == 27 and 5500 <= r.get("municipios", 0) <= 5571 else erro)(f"{r.get('estados')} estados e {r.get('municipios')} municípios no arquivo")
            (ok if r.get("itens", 0) >= 25 else erro)(f"{r.get('itens')} requisitos fiscais, com o nome oficial")
            parte = r.get("municipios_com", 0) / (r.get("municipios") or 1)
            (ok if 0.05 < parte < 0.95 else erro)(f"municípios com algum requisito a comprovar: {r.get('municipios_com')} ({100 * parte:.0f}%)")
            dias = (hoje - dt.date.fromisoformat(r["em"])).days if r.get("em") else 99
            (ok if dias <= 7 else aviso)(f"arquivo de {dias} dias atrás" if dias != 1 else "arquivo de ontem")
        elif fonte == "orcamento":
            r = resumo or {}
            a = (r.get("arquivos") or {}).get(str(r.get("ultimo_ano"))) or {}
            (ok if len(r.get("arquivos") or {}) >= 4 and str(r.get("ultimo_ano")) in (str(hoje.year), str(hoje.year - 1)) else erro)(f"orçamentos de {len(r.get('arquivos') or {})} anos, até {r.get('ultimo_ano')}")
            (ok if a.get("orgaos", 0) >= 45 else erro)(f"{a.get('orgaos')} órgãos no orçamento de {r.get('ultimo_ano')}")
            (ok if 4e12 < (a.get("atualizado") or 0) < 12e12 else erro)(f"orçamento de {r.get('ultimo_ano')}: R$ {(a.get('atualizado') or 0) / 1e12:.2f} trilhões, com a dívida pública")
            tortos = [k for k, x in (r.get("arquivos") or {}).items() if not (0 <= (x.get("pago") or 0) <= (x.get("empenhado") or 0) * 1.001 <= (x.get("atualizado") or 0) * 1.002)]
            (ok if not tortos else erro)(f"anos em que o pago passa do empenhado, ou o empenhado do autorizado: {', '.join(tortos) or 'nenhum'}")
        elif fonte == "ministerios":
            r = resumo or {}
            (ok if 30 <= r.get("pastas", 0) <= 50 else erro)(f"{r.get('pastas')} ministérios e órgãos equivalentes no cadastro")
            (ok if r.get("ligadas", 0) >= 150 else erro)(f"{r.get('ligadas')} órgãos e entidades ligados a eles")
        elif fonte == "titulares":
            r = resumo or {}
            (ok if r.get("titulares", 0) >= 30 else erro)(f"{r.get('titulares')} titulares de ministério no cadastro da CGU")
            (ok if not r.get("sem_data") else aviso)(f"titulares sem a data da posse: {r.get('sem_data') or 0}")
        elif fonte == "agendas":
            r = resumo or {}
            ms = r.get("arquivos") or {}
            (ok if len(ms) >= 47 else erro)(f"agendas dos ministros: {len(ms)} meses, até {r.get('ate')}")
            atraso = (hoje.year - int(r["ate"][:4])) * 12 + hoje.month - int(r["ate"][5:7]) if r.get("ate") else 99
            # o arquivo sai no começo do mês com o mês anterior: dois meses atrás é o normal até ele sair
            (ok if atraso <= 2 else aviso)(f"o arquivo mais novo da agenda é de {atraso} {'mês' if atraso == 1 else 'meses'} atrás")
            magros = [m for m, x in ms.items() if x.get("ministros", 0) < 30 or not x.get("com")]
            (ok if not magros else aviso)(f"meses com menos de 30 ministros na agenda, ou sem reunião com parlamentar: {', '.join(magros) or 'nenhum'}")
            m = _encolheu(resumo, resumo_anterior, "compromissos")
            (erro if m else ok)(m or f"compromissos de ministro com parlamentar: sem queda relevante ({r.get('compromissos')})")
            for a in r.get("avisos") or []:
                aviso(a)
        elif fonte == "viagens":
            r = resumo or {}
            anos = r.get("arquivos") or {}
            (ok if len(anos) >= 4 and all(x.get("viagens") for x in anos.values()) else erro)(f"viagens dos ministros: {len(anos)} anos, a última com saída em {r.get('ate')}")
            idade = (hoje - dt.date.fromisoformat(r["arquivo_modificado_em"][:10])).days if r.get("arquivo_modificado_em") else 99
            (ok if idade <= 21 else aviso)(f"o arquivo de viagens, que sai toda semana, é de {idade} dias atrás")
            m = _encolheu(resumo, resumo_anterior, "viagens")
            (erro if m else ok)(m or f"viagens de ministro: sem queda relevante ({r.get('viagens')})")
            for a in r.get("avisos") or []:
                aviso(a)
        elif fonte == "manchetes":
            r = resumo or {}
            por, ate = r.get("por_veiculo") or {}, r.get("ate") or {}
            (ok if r.get("noticias", 0) >= 100 else erro)(f"{r.get('noticias')} notícias das agências oficiais")
            for k, nome in (("camara", "Câmara"), ("senado", "Senado"), ("gov", "Gov"), ("brasil", "Brasil")):
                dias = (hoje - dt.date.fromisoformat(ate[k][:10])).days if ate.get(k) else None
                # nenhuma das quatro passa mais de quatro dias sem publicar, nem no recesso
                (ok if por.get(k) and dias is not None and dias <= 4 else aviso)(f"Agência {nome}: {por.get(k) or 0} notícias" + ("" if dias is None else f", a última de {ate[k][8:10]}/{ate[k][5:7]}/{ate[k][:4]}"))
            dias = (hoje - dt.date.fromisoformat(ate["agu"][:10])).days if ate.get("agu") else None
            # só as notícias da Advocacia-Geral da União que citam o Supremo: em recesso do tribunal passam-se semanas sem nenhuma
            (ok if por.get("agu") and dias is not None and dias <= 30 else aviso)(f"Advocacia-Geral da União: {por.get('agu') or 0} notícias" + ("" if dias is None else f", a última de {ate['agu'][8:10]}/{ate['agu'][5:7]}/{ate['agu'][:4]}"))
            for a in r.get("avisos") or []:
                aviso(a)
            m = _encolheu(resumo, resumo_anterior, "noticias")
            (aviso if m else ok)(m or f"notícias guardadas: sem queda relevante; {r.get('na_fila') or 0} por ler")
        elif fonte == "supremo":
            for nivel, msg in regras_do_supremo(d, resumo or {}, hoje):
                {"ok": ok, "aviso": aviso, "erro": erro}[nivel](msg)
            m = _encolheu(resumo, resumo_anterior, "decisoes")
            (erro if m else ok)(m or f"decisões do Supremo: sem queda relevante ({(resumo or {}).get('decisoes')})")
        elif fonte == "publicacoes":
            r = resumo or {}
            por, falta = r.get("com_publicacao") or 0, r.get("acervo_por_ler") or 0
            # a primeira leitura abre os arquivos aos poucos, e o que falta entra nas rotinas seguintes: por isso a conta mínima é baixa
            (ok if r.get("publicacoes", 0) >= 40 and por >= 12 else erro)(f"{r.get('publicacoes')} publicações de {por} ministérios")
            (ok if r.get("capas", 0) >= 0.85 * (r.get("publicacoes") or 1) else aviso)(f"{r.get('capas')} capas de publicação")
            (ok if not falta else aviso)(f"portais de ministério com acervo por ler: {falta or 'nenhum'}")
            m = _encolheu(resumo, resumo_anterior, "publicacoes")
            (erro if m else ok)(m or "publicações dos ministérios: sem queda relevante")
            for a in r.get("avisos") or []:
                aviso(a)
        elif fonte == "prefeitos_tse":
            r = resumo or {}
            (ok if 5500 <= r.get("municipios", 0) <= 5570 else erro)(f"prefeito eleito em {r.get('municipios')} municípios (o Distrito Federal e Fernando de Noronha não elegem)")
            (ok if 0 < r.get("suplementares", 0) < 300 else erro)(f"{r.get('suplementares')} eleitos em eleição suplementar")
            (ok if 0 < r.get("concorreram_2026", 0) < 600 else erro)(f"{r.get('concorreram_2026')} prefeitos eleitos aparecem como candidatos em 2026")
            (ok if r.get("dirigentes", 0) >= 1000 else erro)(f"{r.get('dirigentes')} prefeitos dirigem partido hoje, segundo o TSE")
            (ok if r.get("candidaturas", 0) >= 450_000 else erro)(f"{r.get('candidaturas')} candidatos municipais de 2024 com o número da última candidatura")
            m = _encolheu(resumo, resumo_anterior, "dirigentes")
            (aviso if m else ok)(m or "prefeitos que dirigem partido: sem queda relevante")
            (ok if r.get("com_registro", 0) >= 1500 else erro)(f"{r.get('com_registro')} municípios com registro de partido no TSE depois da eleição")
            (ok if r.get("anos_contas") else aviso)(f"contas anuais dos partidos lidas: {', '.join(map(str, r.get('anos_contas') or [])) or 'nenhuma'}")
            m = _encolheu(resumo, resumo_anterior, "com_registro")
            (aviso if m else ok)(m or "registros de partido depois da eleição: sem queda relevante")
        elif fonte == "cadsuas":
            r = resumo or {}
            (ok if r.get("prefeituras", 0) >= 5450 else erro)(f"{r.get('prefeituras')} prefeituras na lista do CadSUAS (esperado: 5.569)")
            vistas = r.get("vistas") or 0
            (ok if vistas >= 0.95 * (r.get("prefeituras") or 1) else aviso)(f"{vistas} prefeituras já consultadas, uma a uma")
            (ok if r.get("com_mandato", 0) >= 0.9 * vistas and vistas else erro)(f"{r.get('com_mandato')} com mandato de prefeito vigente no cadastro")
            idade = (hoje - dt.date.fromisoformat(r["mais_antiga"])).days if r.get("mais_antiga") else None
            (ok if idade is not None and idade <= 15 else aviso)(f"consulta mais antiga: {idade} dias")
            m = _encolheu(resumo, resumo_anterior, "com_mandato")
            (erro if m else ok)(m or "mandatos vigentes: sem queda relevante")
        elif fonte == "digisus":
            r = resumo or {}
            vistos = r.get("vistos") or 0
            (ok if r.get("municipios", 0) >= 5500 else erro)(f"{r.get('municipios')} municípios na lista (esperado: 5.570)")
            (ok if vistos >= 0.95 * (r.get("municipios") or 1) else aviso)(f"{vistos} municípios já consultados, um a um")
            (ok if r.get("com_nome", 0) >= 0.6 * vistos and vistos else erro)(f"{r.get('com_nome')} com o nome do prefeito no relatório de gestão da saúde")
            m = _encolheu(resumo, resumo_anterior, "com_nome")
            (erro if m else ok)(m or "relatórios com o nome do prefeito: sem queda relevante")
        elif fonte == "diarios_municipais":
            r = resumo or {}
            (ok if r.get("associacoes", 0) >= 12 else aviso)(f"{r.get('associacoes')} associações de municípios com diário lido")
            (ok if r.get("assinaturas", 0) else erro)(f"{r.get('assinaturas')} assinaturas de prefeito guardadas")
            idade = (hoje - dt.date.fromisoformat(r["ultima_edicao"])).days if r.get("ultima_edicao") else 999
            (ok if idade <= 7 else aviso)(f"edição mais nova: {idade} dias antes da coleta")
            (ok if not r.get("falhas") else aviso)(f"diários sem resposta: {len(r.get('falhas') or [])}" + (f" ({', '.join(r['falhas'])})" if r.get("falhas") else ""))
        elif fonte == "noticias_prefeitos":
            r = resumo or {}
            regras.append(regra_materias(r.get("materias_em_portugues") or 0, r.get("arquivos_lidos") or 0))
            (ok if r.get("manchetes", 0) else erro)(f"{r.get('manchetes')} manchetes com prefeito guardadas")
            lidos, sem = r.get("arquivos_lidos") or 0, r.get("sem_resposta") or 0
            (ok if sem <= 0.1 * (lidos + sem) else aviso)(f"arquivos do GDELT sem resposta: {sem} de {lidos + sem}")
        elif fonte == "sites_prefeituras":
            r = resumo or {}
            regras.append(regra_sites(r.get("lidos_agora") or 0, r.get("fila") or 0))
            (ok if r.get("com_nome", 0) else erro)(f"{r.get('com_nome')} sites mostram o nome de quem está no cargo, em {r.get('sites_vistos')} visitados nos últimos meses")
        elif fonte == "tse":
            import csv
            with open(os.path.join(d, "camara_2027.csv"), encoding="utf-8") as f:
                c = list(csv.DictReader(f))
            with open(os.path.join(d, "senado_2027.csv"), encoding="utf-8") as f:
                s = list(csv.DictReader(f))
            (ok if len(c) == 513 else erro)(f"{len(c)} deputados eleitos para 2027 (esperado: 513)")
            (ok if len(s) == 81 else erro)(f"{len(s)} senadores na composição de 2027 (esperado: 81)")
    except Exception as e:  # arquivo ausente ou ilegível também é erro de validação
        erro(f"validação interrompida: {type(e).__name__}: {e}")
    return regras


def _conferir_temas(saida, vot, ok, aviso, erro):
    """Voto com o governo por tema: a conta de cada tema é refeita da lista de votações, e a de todas as votações tem de ser a mesma do
    voto com o governo dos partidos. Tema sem nome sairia em branco na tabela."""
    t, gov = _ler(saida, "temas.json"), _ler(saida, "governismo.json")["partidos"]
    sem_nome = {str(c) for v in vot for c in v.get("tm") or []} - set(t["temas"])
    (ok if not sem_nome else erro)(f"temas das votações com nome: {len(t['temas'])}" + (f"; sem nome: {', '.join(sorted(sem_nome))}" if sem_nome else ""))
    for casa in ("camara", "senado"):
        com = [v for v in vot if v["casa"] == casa and v["og"] in ("S", "N") and not v["sec"]]
        c = t["casas"][casa]["temas"]
        conta = {k: sum(x[0] for x in anos.values()) for k, anos in c.items()}
        esperado = {"0": len(com), "-1": sum(1 for v in com if not v.get("tm"))}
        for v in com:
            for k in v.get("tm") or []:
                esperado[str(k)] = esperado.get(str(k), 0) + 1
        difere = sorted(k for k in {*conta, *esperado} if conta.get(k, 0) != esperado.get(k, 0))
        (ok if not difere else erro)(f"{casa}: votações por tema iguais às da lista em {len(esperado) - len(difere)} de {len(esperado)} linhas" + (f" (difere: tema {difere[0]})" if difere else ""))
        # [com o governo, total] de cada partido em cada ano, na linha de todas as votações e no voto com o governo do site
        a = {(p, ano): tuple(x) for ano, linha in (c.get("0") or {}).items() for p, x in linha[3].items() if x[1]}
        b = {(p, ano): (x["al"], x["n"]) for p, anos in (gov.get(casa) or {}).items() for ano, x in anos.items() if x["n"]}
        (ok if a == b else erro)(f"{casa}: voto por partido na linha de todas as votações igual ao voto com o governo: {len(a.items() & b.items())} de {len(b)}")
        parte = 100 * (1 - esperado["-1"] / len(com)) if com else 100
        if casa == "camara":
            (ok if parte >= 85 else aviso)(f"camara: votações com orientação do governo que têm tema: {parte:.0f}%")


def validar_recortes(saida, cont):
    regras = []
    ok = lambda m: regras.append(("ok", m))
    erro = lambda m: regras.append(("erro", m))
    aviso = lambda m: regras.append(("aviso", m))
    try:
        ban = _ler(saida, "bancadas.json")
        for casa, total in (("camara", 513), ("senado", 81)):
            b = ban.get(casa)
            if not b:
                aviso(f"bancadas da {casa}: fonte indisponível")
                continue
            soma = sum(p["atual"] for p in b["partidos"])
            (ok if soma == b["em_exercicio"] else erro)(f"{casa}: soma das bancadas ({soma}) igual aos parlamentares em exercício ({b['em_exercicio']})")
        idx = {p["id"] for p in _ler(saida, "parlamentares.json")["parlamentares"]}
        vot = _ler(saida, "votacoes.json")["votacoes"]
        # a fila de votos de cada ficha tem uma letra por votação da Casa, na ordem de votacoes.json: uma letra fora do lugar poria o voto de um
        # projeto em outro. Por isso cada voto de cada votação é comparado com a letra da ficha, e o total de letras com o total de votos
        filas = {pid: _ler(saida, f"parlamentar/{pid}.json").get("votos") for pid in idx}
        total = {c: sum(1 for v in vot if v["casa"] == c) for c in ("camara", "senado")}
        lugar, sem_votos, sem_ligacao, lidos, trocados = {"camara": 0, "senado": 0}, 0, 0, 0, 0
        for i, v in enumerate(vot):
            d, casa = _ler(saida, f"votacao/{v['id']}.json"), v["casa"]
            if i < 400 and not d["votos"] and not v["sec"]:
                sem_votos += 1
            for cod, voto, part, _ in d["votos"]:
                pid = f"{casa}-{cod}"
                if pid not in idx:
                    sem_ligacao += 1
                    continue
                f = filas[pid] or {"v": "", "p": []}
                trocados += len(f["v"]) != total[casa] or f["v"][lugar[casa]] != voto or [x for n, x in f["p"] if n <= lugar[casa]][-1:] != [part]
                lidos += 1
            lugar[casa] += 1
        (ok if sem_votos == 0 else aviso)(f"votações recentes sem votos individuais: {sem_votos}")
        (ok if sem_ligacao == 0 else erro)(f"votos sem parlamentar correspondente: {sem_ligacao}")
        letras = sum(len(f["v"]) - f["v"].count(".") for f in filas.values() if f)
        (ok if trocados == 0 and letras == lidos else erro)(f"votos da ficha do parlamentar iguais aos da página de cada votação: {lidos - trocados} de {lidos}" + (f", com {letras} nas fichas" if letras != lidos else ""))
        partidos = _ler(saida, "votacoes_partidos.json")
        orientadas = {v["id"] for v in vot if v["og"] in ("S", "N") and not v["sec"]}
        (ok if set(partidos) == orientadas else erro)(f"votos por partido nas {len(orientadas)} votações com orientação do governo: {len(set(partidos) & orientadas)}")
        _conferir_temas(saida, vot, ok, aviso, erro)
        hoje = dt.date.today().isoformat()
        fut = sum(1 for v in vot if (v["data"] or "") > hoje)
        (ok if fut == 0 else erro)(f"votações com data futura: {fut}")
        prop = _ler(saida, "proposicoes.json")["proposicoes"]
        (ok if prop else erro)(f"{len(prop)} proposições do Executivo na carteira")
        busca = len(_ler(saida, "busca.json")["itens"]) + len(_ler(saida, "busca_proposicoes.json")["itens"])
        (ok if busca > 1000 else erro)(f"{busca} itens no índice de busca")
        # dica sobre o nome do parlamentar (recortes/fotos.py e parlamentares_dica.json)
        dica = _ler(saida, "parlamentares_dica.json")["itens"]
        (ok if idx <= set(dica) else erro)(f"dica do nome para {len(idx & set(dica))} de {len(idx)} parlamentares")
        com_foto = sum(1 for x in dica.values() if x[-1])
        (ok if com_foto >= 0.9 * len(dica) else aviso)(f"foto em miniatura na dica de {com_foto} de {len(dica)} parlamentares")
        # ficha do parlamentar: régua de cada Casa entre 0 e 100%, desfecho das autorias que soma o total e taxas possíveis
        pidx = _ler(saida, "parlamentares.json")
        for casa, ex in (("camara", 400), ("senado", 60)):
            r = (pidx.get("reguas") or {}).get(casa) or {}
            boas = all(r.get(k) is not None and 0 < r[k] <= 100 for k in ("gov", "fid", "par")) and min(r.get(f"n_{k}") or 0 for k in ("gov", "fid", "par")) >= ex
            (ok if boas else erro)(f"{casa}: mediana da Casa na ficha (voto com o governo {r.get('gov')}%, fidelidade {r.get('fid')}%, participação {r.get('par')}%)")
        ruins = []
        for p in pidx["parlamentares"]:
            f = _ler(saida, f"parlamentar/{p['id']}.json")
            taxas = [(f.get(k) or {}).get("taxa") for k in ("fidelidade", "participacao")]
            if sum((f.get("desfecho") or {}).values()) != f.get("n_autorias") or any(t is not None and not 0 <= t <= 100 for t in taxas):
                ruins.append(p["id"])
        (ok if not ruins else erro)(f"fichas com desfecho que não soma as autorias ou taxa fora de 0 a 100%: {len(ruins)}" + (f" (ex.: {ruins[0]})" if ruins else ""))
        # leitura da tela Hoje (recortes/leitura.py): todo evento com estado, e nada cancelado ou adiado na pauta do dia
        from recortes.leitura import ESTADOS, fora_da_agenda
        eventos = _ler(saida, "pauta.json")["eventos"]
        sem_estado = sum(1 for e in eventos if e.get("estado") not in ESTADOS)
        (ok if sem_estado == 0 else erro)(f"eventos da agenda sem estado reconhecido: {sem_estado} de {len(eventos)}")
        hj = _ler(saida, "hoje.json")
        fora = sum(1 for e in hj["pauta_hoje"] + hj["pauta_semana"] if fora_da_agenda(e.get("estado")))
        (ok if fora == 0 else erro)(f"eventos cancelados ou adiados na pauta de hoje ou da semana: {fora}")
        vencidos = sum(1 for p in hj["prazos_7"] if p.get("dias") is None or p["dias"] < 0)
        (ok if vencidos == 0 else aviso)(f"prazos já vencidos na lista de alerta de Hoje: {vencidos}")
        if (cont or {}).get("pastas"):
            validar_governo(saida, ok, erro, aviso)
        if (cont or {}).get("municipios"):
            validar_municipios(saida, ok, erro, aviso)
    except Exception as e:
        erro(f"validação dos recortes interrompida: {type(e).__name__}: {e}")
    return regras


def validar_governo(saida, ok, erro, aviso):
    """Ministérios: uma ficha para cada um, com os números da lista, a divisão do orçamento que soma o total e as emendas do Portal da Transparência
    perto das do orçamento federal, que é outra fonte."""
    g = _ler(saida, "governo.json")
    fichas = {p["slug"]: _ler(saida, f"governo/{p['slug']}.json") for p in g["pastas"]}
    sem = [p["curto"] for p in g["pastas"] if not p["titular"]]
    (ok if not sem else aviso)(f"ministérios sem titular no registro oficial: {', '.join(sem) or 'nenhum'}, de {len(g['pastas'])}")
    hoje = dt.date.today()
    if g.get("assume") and hoje.isoformat() > g["assume"]:
        falta = [p["curto"] for p in g["pastas"] if p["anuncio"] and not p["anuncio"].get("fica")]
        dias = (hoje - dt.date.fromisoformat(g["assume"])).days
        (ok if not falta else aviso)(f"ministros anunciados que o registro oficial ainda não traz, {dias} dias depois da posse: {', '.join(falta) or 'nenhum'}")
    ruins = []
    for p in g["pastas"]:
        f = fichas[p["slug"]]
        iguais = p["orc"] == {a: x["t"] for a, x in f["orc"].items()} and p["em"] == {a: x["t"] for a, x in f["em"].items()} and p["conv"] == f["nconv"]
        # cada valor vem arredondado para real: a soma das partes pode passar do total em até um real por parte
        somam = all(abs(sum(v[i] for v in x["cat"].values()) - x["t"][i]) <= len(x["cat"]) for x in f["orc"].values() for i in range(3))
        if not (iguais and somam):
            ruins.append(p["curto"])
    (ok if not ruins else erro)(f"ministérios com lista e ficha diferentes, ou orçamento que não soma o total: {', '.join(ruins) or 'nenhum'}")
    if g["ano"]:
        t = [sum(p["orc"].get(g["ano"], [0, 0, 0])[i] for p in g["pastas"]) for i in range(3)]
        (ok if t[0] > 1e12 and t[0] >= t[1] >= t[2] > 0 else erro)(f"orçamento de {g['ano']} dos ministérios: R$ {t[0] / 1e9:.0f} bilhões autorizados, R$ {t[2] / 1e9:.0f} bilhões pagos")
    for a in g["anos"]:
        portal = sum(f["em"][a]["t"][1] for f in fichas.values() if a in f["em"])
        siop = sum(f["orc"][a]["cat"].get("emendas", [0, 0])[1] for f in fichas.values() if a in f["orc"])
        if portal and siop:
            dif = 100 * abs(portal - siop) / siop
            # no ano corrente, uma das fontes pode estar alguns dias na frente da outra
            (ok if dif <= (10 if a == g["ano"] else 2) else aviso)(f"emendas de {a} nos ministérios: R$ {portal / 1e9:.1f} bilhões no Portal da Transparência e R$ {siop / 1e9:.1f} bilhões no orçamento federal ({dif:.1f}% de diferença)".replace(".", ",", 3))
    c = _ler(saida, "governo/convocacoes.json")
    n = sum(len(x["q"]) for x in c["grupos"])
    soltas = {p for x in c["grupos"] for p in x.get("p") or []} - set(fichas)
    (ok if n == sum(c["por_ano"].values()) and not soltas and not {q[9] for x in c["grupos"] for q in x["q"]} - set(c["situacoes"]) else erro)(f"{n} pedidos de convocação: a conta fecha com a de cada ano, e toda situação e todo ministério citado têm nome")
    sem = sum(len(x["q"]) for x in c["grupos"] if not x.get("p"))
    (ok if sem <= 0.05 * n else aviso)(f"pedidos de convocação sem o ministério identificado: {sem} de {n}")
    i = _ler(saida, "governo/indicacoes.json")["itens"]
    sem = sum(1 for x in i if not (x["nome"] and x["cargo"] and x["data"]))
    (ok if sem <= 0.05 * len(i) else aviso)(f"indicações ao Senado sem nome, cargo ou data: {sem} de {len(i)}")
    _conferir_ministros(saida, g, fichas, ok, erro, aviso)
    _conferir_publicacoes(saida, fichas, ok, erro, aviso)


# o que nunca pode ir para a página num texto escrito por gabinete: e-mail, CPF e telefone
_PESSOAL = re.compile(r"\S+@\S+\.\S+|[\d*]{3}\.[\d*]{3}\.[\d*]{3}-[\d*]{2}|\(\d{2}\) ?9?\d{4}-?\d{4}\b")


def _conferir_publicacoes(saida, fichas, ok, erro, aviso):
    """Publicações dos ministérios: a lista geral é a soma das fichas, toda capa citada existe e todo endereço é de portal do governo."""
    if not any("pub" in f for f in fichas.values()):
        aviso("publicações dos ministérios: fonte indisponível")
        return
    g = _ler(saida, "governo/publicacoes.json")
    por = {s: _ler(saida, f"governo/publicacoes/{s}.json") for s in fichas}
    fecha = len(g["itens"]) == sum(len(x["itens"]) for x in por.values()) and all(len(por[s]["itens"]) == (f.get("pub") or {"n": 0})["n"] for s, f in fichas.items())
    (ok if fecha else erro)(f"{len(g['itens'])} publicações: a lista geral, a de cada ministério e a ficha dizem o mesmo")
    sem = [x["c"] for x in g["itens"] if x.get("c") and not os.path.exists(os.path.join(saida, "capas", x["c"]))]
    (ok if not sem else erro)(f"capas citadas que não existem: {len(sem)}")
    fora = [x["u"] for x in g["itens"] if not re.match(r"https?://(?:www\.gov\.br|(?:www\.)?funag\.gov\.br)/", x["u"]) or not x["t"] or x["k"] not in g["tipos"]]
    (ok if not fora else erro)(f"publicações sem título, sem tipo ou com endereço de fora do governo: {len(fora)}")
    pessoais = [x["t"] for x in g["itens"] if _PESSOAL.search(f"{x['t']} {x.get('s') or ''}")]
    (ok if not pessoais else erro)(f"publicações com dado pessoal no título: {len(pessoais)}")
    vazios = [s for s, f in fichas.items() if "pub" in f and not por[s]["itens"]]
    (ok if len(vazios) <= 8 else aviso)(f"ministérios sem publicação na página: {', '.join(vazios) or 'nenhum'}")


def _conferir_ministros(saida, g, fichas, ok, erro, aviso):
    """Requerimentos à espera, reuniões e viagens: a lista, a conta do ano e a ficha de cada ministério dizem o mesmo, e nenhum dado pessoal passa."""
    pessoais = []
    if g.get("ric"):
        x = _ler(saida, "governo/informacoes.json")
        qs = [q for y in x["grupos"] for q in y["q"]]
        da_ficha = {s: [len(q), sum(1 for z in q if z[9] == "vencido")] for s, f in fichas.items() if (q := [z for y in f["ric"]["grupos"] for z in y["q"]])}
        iguais = g["ric"] == [len(qs), sum(1 for q in qs if q[9] == "vencido")] and da_ficha == {p["slug"]: p["ric"] for p in g["pastas"] if p.get("ric")}
        datas = all((q[10] < x["hoje"]) == (q[9] == "vencido") if q[10] else q[0] == "s" and q[9] == "senado" for q in qs)   # só o Senado pode não dizer o prazo
        (ok if iguais and datas else erro)(f"{len(qs)} requerimentos de informação à espera: a lista, a tabela e as fichas dizem o mesmo, e só o prazo passado aparece como vencido")
        sem = sum(1 for y in x["grupos"] if not y["p"])
        (ok if sem <= 0.05 * len(x["grupos"]) else aviso)(f"requerimentos à espera sem o ministério identificado: {sem} de {len(x['grupos'])} assuntos")
    else:
        aviso("requerimentos de informação: fonte indisponível")
    for nome, chave, quando in (("reuniões de ministro com parlamentar", "agenda", 0), ("viagens de ministro", "viagens", 0)):
        if not g.get(chave):
            aviso(f"{nome}: fonte indisponível")
            continue
        ruins, total = [], 0
        for ano, conta in g[chave].items():
            x = _ler(saida, f"governo/{chave}/{ano}.json")
            ls = x["linhas"]
            total += len(ls)
            certas = all(l[quando][:4] == ano and l[2] in fichas and l[3] < len(x["ministros"]) for l in ls if l[2])
            gente = chave == "viagens" or all(l[6] and max(l[6]) < len(x["quem"]) for l in ls)
            fecha = sum(f[chave].get(ano, [0])[0] for f in fichas.values()) == sum(1 for l in ls if l[2]) and conta[0] == len(ls) == x["conta"][0]
            if not (certas and gente and fecha):
                ruins.append(ano)
            pessoais += [l[4 if chave == "agenda" else 5] for l in ls if _PESSOAL.search(l[4 if chave == "agenda" else 5] or "")]
        (ok if not ruins else erro)(f"{total} {nome} em {len(g[chave])} anos: a conta de cada ano fecha com a das fichas" if not ruins else f"{nome}: a conta não fecha em {', '.join(ruins)}")
    ultimo = max(g.get("agenda") or {}, default=None)
    (ok if all(f["ano_ag"] == ultimo for f in fichas.values()) else erro)(f"a ficha de cada ministério abre no último ano que a agenda cobre: {ultimo}")
    p = g.get("periodo") or {}
    if p.get("nomes"):
        (ok if p["sem_ficha"] <= 0.06 * p["nomes"] else aviso)(f"nomes de parlamentar na agenda sem ligação com uma ficha: {p['sem_ficha']} de {p['nomes']}")
    (ok if not pessoais else erro)(f"textos de agenda e de viagem com e-mail, CPF ou telefone: {len(pessoais)}")


def _validar_regioes(saida, ufs, ls, col, ok, erro, aviso):
    """As regiões do IBGE de cada estado: toda cidade em uma de cada nível, e a soma delas igual à do estado."""
    faltam = [uf for uf in ufs if not os.path.exists(os.path.join(saida, "regioes", f"{uf}.json"))]
    (ok if not faltam else erro)(f"regiões do IBGE gravadas: {len(ufs) - len(faltam)} de {len(ufs)} estados")
    n, soltas, nao_fecham, sem_mapa, em_duas = {"imediata": 0, "intermediaria": 0}, 0, [], [], 0
    for uf in sorted(set(ufs) - set(faltam)):
        r, e = _ler(saida, f"regioes/{uf}.json"), _ler(saida, f"estado/{uf}.json")
        c, cidades = {k: j for j, k in enumerate(r["campos"])}, [x for x in ls if x[col["uf"]] == uf]
        soltas += len({x[0] for x in cidades} ^ set(r["de"]))
        em_duas += len({tuple(v) for v in r["de"].values()}) - len(r["imediata"])
        for nivel in n:
            n[nivel] += len(r[nivel])
            soma = lambda k: sum(x[c[k]] or 0 for x in r[nivel])
            certo = {"n": len(cidades), "pop": sum(x[col["pop"]] or 0 for x in cidades)} | {k: sum(x[col[k]] or 0 for x in cidades) for k in ("rep", "bf", "mcmv", "mm")}
            certo |= {"emp": e["em_soma"]["*"][0]} if e.get("em_soma") else {}
            nao_fecham += [f"{uf} {nivel} {k}" for k, v in certo.items() if abs(soma(k) - v) > len(cidades)]
            if not all(x[0] for x in (r.get("mapa") or {}).get(nivel) or [[""]]):
                sem_mapa.append(f"{uf} {nivel}")
    (ok if not soltas and not em_duas else erro)(f"cidades fora das regiões do estado: {soltas}; regiões imediatas em mais de uma intermediária: {em_duas}")
    (ok if not nao_fecham else erro)("soma das regiões igual à do estado: " + (f"não fecha em {', '.join(nao_fecham[:5])}" if nao_fecham else f"{n['imediata']} imediatas e {n['intermediaria']} intermediárias"))
    (ok if not sem_mapa else aviso)(f"regiões sem contorno no mapa: {', '.join(sem_mapa[:5]) or 'nenhuma'}")


def validar_municipios(saida, ok, erro, aviso):
    """Fichas de município e de estado: todas gravadas, somas que fecham e votos que não passam do total."""
    lista = _ler(saida, "municipios.json")
    col = {c: i for i, c in enumerate(lista["campos"])}
    ls = lista["linhas"]
    partes = [_ler(saida, f"municipios_{k}.json") for k in (1, 2)]
    iguais = sorted(c for p in partes for c in p["campos"]) == sorted(lista["campos"]) and all(p["colunas"][j] == [x[col[c]] for x in ls] for p in partes for j, c in enumerate(p["campos"]))
    (ok if iguais else erro)("as duas partes da lista de municípios, que a página lê uma depois da outra, iguais à lista inteira")
    fichas = set(os.listdir(os.path.join(saida, "municipio")))
    faltam = [x[0] for x in ls if f"{x[0]}.json" not in fichas]
    (ok if not faltam else erro)(f"fichas de município gravadas: {len(fichas)} de {len(ls)}")
    est = {uf[:-5] for uf in os.listdir(os.path.join(saida, "estado"))}
    (ok if len(est) == 27 else erro)(f"fichas de estado gravadas: {len(est)}")
    ref = _ler(saida, "municipios_ref.json")
    if ref.get("rep"):
        soma = sum(x[col["rep"]] or 0 for x in ls)
        cheio = sum(v for a, d, v in lista["nacional"]["repasses"]["por_destino"] if a == ref["rep"]["ano_cheio"] and d == "M")
        dif = abs(soma - cheio) / (cheio or 1)
        (ok if dif < 0.001 else erro)(f"repasses de {ref['rep']['ano_cheio']}: a soma das fichas (R$ {soma / 1e9:.1f} bilhões) é igual à do arquivo (R$ {cheio / 1e9:.1f} bilhões)")
        sem = sum(1 for x in ls if not x[col["rep"]])
        (ok if sem <= 3 else aviso if sem <= 30 else erro)(f"municípios sem repasse em {ref['rep']['ano_cheio']}: {sem}")
    ruins = 0
    for x in ls[::23]:     # uma amostra de ~240 fichas, espalhada pelo país
        f = _ler(saida, f"municipio/{x[0]}.json")
        for b in (f.get("v26") or {}).values():
            if sum(c[2] for c in b["c"]) > b["total"]:
                ruins += 1
        if abs(sum(e[4] for e in f.get("emd") or []) - (x[col["emp"]] or 0)) > 1 + len(f.get("emd") or []):      # o total da lista é o das emendas uma a uma
            ruins += 1
        r = f.get("rep")
        if r and any(abs(sum(b[1][j] for b in r["blocos"]) - r["total"][j]) > 1 for j in range(len(r["total"]))):
            ruins += 1
    (ok if ruins == 0 else erro)(f"fichas da amostra com soma que não fecha: {ruins}")
    if k := ref.get("cauc"):
        ufs = [(_ler(saida, f"uf/{uf}.json"), _ler(saida, f"estado/{uf}.json")) for uf in sorted(est)]
        contas = [u["cauc"] for u, _ in ufs if u.get("cauc")]
        com = sum(len(c["cidades"]) for c in contas)
        fecha = sum(c["n"] for c in contas) == k["br"]["n"] and sum(c["com"] for c in contas) == k["br"]["com"] == com and sum(1 for _, e in ufs if e.get("cauc")) == k["estados"]
        (ok if fecha else erro)(f"CAUC de {k['em']}: a conta dos estados fecha com a do país ({com} de {k['br']['n']} prefeituras e {k['estados']} estados com requisito a comprovar)")
        soltos = {c for u, e in ufs for c in [*(u.get("cauc") or {}).get("itens", {}), *(e.get("cauc") or [])]} - set(k["itens"])
        (ok if not soltos else erro)(f"requisitos do CAUC sem nome: {', '.join(sorted(soltos)) or 'nenhum'}")
    _validar_regioes(saida, sorted(est - {"DF"}), ls, col, ok, erro, aviso)
    duvidas = [x for uf in sorted(est) for x in ((_ler(saida, f"estado/{uf}.json").get("prog") or {}).get("pac") or {}).get("a_conferir") or []]
    (ok if len(duvidas) <= 20 else aviso)(f"propostas do Novo PAC com valor a conferir na fonte, fora das somas: {len(duvidas)}")
    c = lista.get("prefeitos")
    if c:
        sem_fonte = sum(1 for x in ls if x[col["cargo"]] and not (x[col["cargo_fontes"]] and x[col["cargo_em"]]))
        (ok if sem_fonte == 0 else erro)(f"prefeitos no cargo sem fonte ou sem data: {sem_fonte}")
        duvida = sum(1 for x in ls if x[col["cargo_sit"]] == "a_confirmar" and (x[col["cargo"]] or not x[col["cargo_motivo"]]))
        (ok if duvida == 0 else erro)(f'prefeitos "a confirmar" com nome ou sem motivo: {duvida}')
        parte = c["confirmados"] / (c["municipios"] or 1)
        (ok if parte >= 0.95 else aviso)(f"municípios com o prefeito no cargo confirmado: {c['confirmados']} de {c['municipios']} ({100 * parte:.1f}%)")
        sem_grau = sum(1 for x in ls if (x[col["cargo_grau"]] in ("A", "B", "C")) != (x[col["cargo_sit"]] not in (None, "a_confirmar")))
        (ok if sem_grau == 0 else erro)(f"prefeitos confirmados sem grau de prova, ou dúvida com grau: {sem_grau}")
        comuns = [(certos, total) for certos, total in c["diarios_graus"].values() if total >= 50]
        pior = min((certos / total for certos, total in comuns), default=1)      # abaixo de 98% a edição do mês não sai (ferramentas/prefeitos/edicao.py)
        (ok if pior >= 0.98 else aviso if pior >= 0.95 else erro)("nome igual ao de quem assinou no diário oficial: " + (", ".join(f"{a} de {b}" for a, b in comuns) or "ainda sem atos bastantes"))
        (ok if c["fora_do_eleito"] <= 600 else erro)(f"municípios em que o prefeito no cargo não é o eleito: {c['fora_do_eleito']}")
        por = c.get("saidas_por") or {}
        soma, falta = sum(por.values()), por.get("sem registro", 0)
        (ok if soma == c["fora_do_eleito"] else erro)(f"cidades fora do eleito com a saída contada: {soma} de {c['fora_do_eleito']}")
        (ok if falta <= 0.1 * (soma or 1) else aviso)(f"trocas de prefeito ainda sem registro do motivo: {falta} de {soma}")
