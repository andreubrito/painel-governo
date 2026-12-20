"""Validação antes de publicar.

Cada regra devolve (nivel, mensagem). nivel "erro" impede a troca do dado: vale o anterior.
nivel "aviso" publica, mas aparece em /dados.
"""
import datetime as dt
import json
import os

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
            for k in ("votacoes", "comissoes"):
                m = _encolheu(resumo, resumo_anterior, k)
                (erro if m else ok)(m or f"{k}: sem queda relevante ({(resumo or {}).get(k)})")
        elif fonte == "congresso":
            mpv = _ler(d, "mpv.json")
            (ok if all(x.get("identificacao") for x in mpv) else erro)(f"{len(mpv)} medidas provisórias com identificação")
            pz = _ler(d, "prazos.json")
            (ok if all(x.get("fimPrazo") for x in pz) else aviso)(f"{len(pz)} prazos vigentes com data final")
            vet = _ler(d, "vetos.json")
            (ok if all((x.get("Materia") or {}).get("Numero") for x in vet) else erro)(f"{len(vet)} vetos com número")
            regras.append(regra_queda_vetos(resumo, resumo_anterior))
            m = _encolheu(resumo, resumo_anterior, "processos_presidencia")
            (erro if m else ok)(m or f"processos_presidencia: sem queda relevante ({(resumo or {}).get('processos_presidencia')})")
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
        sem_votos, sem_ligacao = 0, 0
        for v in vot[:400]:
            d = _ler(saida, f"votacao/{v['id']}.json")
            if not d["votos"] and not v["sec"]:
                sem_votos += 1
            sem_ligacao += sum(1 for x in d["votos"] if f"{v['casa']}-{x[0]}" not in idx)
        (ok if sem_votos == 0 else aviso)(f"votações recentes sem votos individuais: {sem_votos}")
        (ok if sem_ligacao == 0 else erro)(f"votos sem parlamentar correspondente: {sem_ligacao}")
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
    except Exception as e:
        erro(f"validação dos recortes interrompida: {type(e).__name__}: {e}")
    return regras
