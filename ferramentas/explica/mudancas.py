"""O que mudou no projeto: acha as versões oficiais de cada proposição, compara e monta a fonte do redator.

Uso:
  python -m ferramentas.explica.mudancas baixar [--chaves ...] [--parte 1/3]   versões de cada proposição com resumo no site
  python -m ferramentas.explica.mudancas preparar [--chaves ...] [--parte 1/3] compara as versões e grava a fonte de cada uma
  python -m ferramentas.explica.mudancas contar                                quantas têm mudança a explicar, e de que tamanho

Passos de uma proposição ("etapas"): a versão com que ela chegou a cada Casa e a que saiu de lá. Dentro da Casa, vale a
última: o substitutivo da comissão só aparece enquanto o Plenário não decide, porque depois o texto do Plenário o
substitui. A medida provisória e o projeto de lei do Congresso têm uma etapa só, no Congresso. Etapa sem diferença entre
os textos não vai ao redator: a página diz, por regra, que o texto passou sem mudança.

Serviços: os mesmos de ferramentas/resumos/preparar.py (Câmara /proposicoes e /tramitacoes; Senado /processo e
/processo/documento), testados em 30/12/2026.
"""
import argparse
import datetime as dt
import glob
import os
import re
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RAIZ)
from coleta.http import em_paralelo  # noqa: E402
from ferramentas.explica.textos import (PASTA, comparar, gravar, ler, parte_normativa, so_formula, tamanho,  # noqa: E402
                                        texto, valores_do_anexo)
from ferramentas.resumos.preparar import (BRASILIA, camara, candidatos, data_br, legivel, recortar, senado,  # noqa: E402
                                          so_emendas)

# Tipos que têm texto a comparar: indicação de autoridade, requerimento e mensagem não têm
TIPOS = {"PL", "PLP", "PEC", "MPV", "PDL", "PRS", "PRC", "PLS", "PLN", "PLC", "PDC", "SCD", "PRN"}
NO_CONGRESSO = {"MPV", "PLN", "PRN"}
SO_UMA_CASA = {"PRC": "Câmara", "PRS": "Senado"}
MAXIMO = 45000          # caracteres da fonte de uma etapa; acima disso, todos os trechos são encurtados por igual e a fonte avisa


def com_resumo():
    ks = [os.path.basename(f)[:-5] for f in glob.glob(os.path.join(RAIZ, "textos", "resumos", "*-*-*.json"))]
    return sorted(k for k in ks if k.split("-")[0] in TIPOS)


def baixar(chave):
    tipo, num, ano = chave.split("-")
    cam = camara(tipo, num, ano) if tipo not in ("PRS", "PLS") else None
    sen = senado(tipo, num, ano)
    if sen:   # das centenas de documentos do Senado, só os que são versão do texto
        sen["documentos"] = [d for d in sen["documentos"] if d["papel"] or d["tipo"] not in ("OFICIO", "AVULSO_EMENDAS")]
    gravar(os.path.join(PASTA, "api", chave + ".json"), {"cam": cam, "sen": sen, "lido_em": dt.datetime.now(BRASILIA).date().isoformat()})


_ATO = r"(?-i:MEDIDA PROVIS[ÓO]RIA|LEI COMPLEMENTAR|LEI|DECRETO|EMENDA CONSTITUCIONAL|DESPACHOS?|PORTARIA|RESOLU[ÇC][ÃA]O)"


def _so_o_ato(t, chave):
    """A página do Diário Oficial traz vários atos: da medida provisória, fica só o trecho com o número dela."""
    tipo, num, _ = chave.split("-")
    if tipo != "MPV" or len(re.findall(r"(?:^|\n)\s*MEDIDA PROVIS[ÓO]RIA N", t)) < 2 and "IMPRENSA NACIONAL" not in t.upper():
        return t
    n = r"\.?".join([num[:-3], num[-3:]]) if len(num) > 3 else num
    m = re.search(rf"(?:^|\n)\s*MEDIDA PROVIS[ÓO]RIA N[ºo°.]*\s*{n}\b", t)
    if not m:
        return t
    fim = re.search(rf"\n\s*{_ATO}\s+N[ºo°.]+\s*[\d.]+,", t[m.end():])
    return t[m.start():m.end() + fim.start()] if fim else t[m.start():]


def _abre(c, chave):
    """O texto de uma versão, só a parte normativa; vazio se o documento não serve (ofício, digitalização, outro ato)."""
    t = texto(c["url"])
    if not t:
        return ""
    t = _so_o_ato(t, chave)
    if c.get("recorte"):
        t = recortar(t, c["recorte"])
    if not t or not (legivel(t, 8) if c.get("recorte") == "emendas" else legivel(t)):
        return ""
    if c.get("recorte") == "emendas":
        return t
    t = parte_normativa(t)
    return t if re.search(r"\bArt(?:igo)?\.? ?(?:1(?!\d)|[úu]nico)", t[:4000], re.I) else ""


def so_a_da_camara(chave, api):
    """Até 2018 cada Casa numerava as suas propostas: a PEC 81/2015 da Câmara e a do Senado são duas. Vale a da Câmara, que é a do resumo."""
    ano, (cam, sen) = chave[-4:], (api.get("cam"), api.get("sen"))
    duas = ano < "2019" and cam and sen and all((x.get("apresentacao") or "")[:4] == ano for x in (cam, sen))
    return api | {"sen": None} if duas else api


def pela_metade(t, antes, url):
    """PDF em que só as primeiras páginas têm texto e o resto é imagem: sem vigência, sem assinatura e muito menor do que a versão de antes."""
    return len(t) < len(antes) / 2 and not re.search(r"\bentra(?:r[áa])?\s+(?:em\s+)?vigor|\bassinad[oa]\b|\bsala d|\bpresidente d", texto(url) or "", re.I)


def volta_ao_senado(api):
    """O projeto do Senado que a Câmara trocou inteiro ganha número novo ao voltar, e a primeira versão dele já é a da Câmara."""
    return not api.get("cam") and any("(Substitutivo-CD)" in (d.get("identificacao") or "") for d in (api.get("sen") or {}).get("documentos") or [])


def etapas(chave, api):
    """[(Casas por onde passou, versão de antes, versão de depois)], cada versão com {url, desc, data, txt}."""
    tipo, num, ano = chave.split("-")
    cam, sen = api.get("cam"), api.get("sen")
    c = sorted(candidatos(tipo, cam, sen, num, ano), key=lambda x: (x["data"], x["nivel"], x["pref"]))
    if not c:
        return []
    ini_cam, ini_sen = (cam or {}).get("apresentacao") or "9999", (sen or {}).get("apresentacao") or "9999"
    primeira = "Câmara" if ini_cam <= ini_sen else "Senado"
    ini = cam if primeira == "Câmara" else sen
    v0 = {"url": (ini or {}).get("url_teor"), "desc": "texto inicial", "data": (ini or {}).get("apresentacao"), "casa": primeira}
    if not v0["url"]:
        return []
    if volta_ao_senado(api):
        v0 |= {"desc": "substitutivo da Câmara", "casa": "Câmara"}
        primeira = "Câmara"
    v0["txt"] = _abre(v0, chave)
    if not v0["txt"]:
        return None      # sem o texto inicial legível não há o que comparar
    if tipo in NO_CONGRESSO:
        fases = [("Congresso", c)]
    else:
        fases = []       # corridas de versões da mesma Casa
        for x in c:
            if x["nivel"] == 5:
                continue
            if not fases or fases[-1][0] != x["casa"]:
                fases.append((x["casa"], []))
            fases[-1][1].append(x)
        fim = [x for x in c if x["nivel"] == 5]
        if fim:          # o texto enviado à sanção ou à promulgação é o que a outra Casa fechou; na terceira passagem, a que estava com ele
            ult = fases[-1][0] if fases else primeira
            outra = {"Câmara": "Senado", "Senado": "Câmara"}[ult]
            fases.append((SO_UMA_CASA.get(tipo) or (ult if len(fases) > 2 else outra), fim))
    # passou: por onde o projeto andou desde a versão anterior. A Casa cujo texto não abre, ou que só aprovou emendas, entra junto com a seguinte
    saida, antes, passou = [], v0, [primeira] if fases and tipo not in SO_UMA_CASA and fases[0][0] not in (primeira, "Congresso") else []
    for n, (casa, xs) in enumerate(fases):
        if passou[-1:] != [casa]:
            passou.append(casa)
        # na Casa, a versão mais adiantada: a final, a aprovada pelo Plenário e, só na Casa em que ainda está, a da comissão
        firmes = [x for x in xs if x["nivel"] >= 4] or [x for x in xs if "Plenário" in x["desc"] or "turno" in x["desc"]]
        if not firmes and n < len(fases) - 1:
            continue
        achou = None
        for x in sorted(firmes or xs, key=lambda x: (x["nivel"] == 5, x["data"], x["nivel"], x["pref"]), reverse=True)[:5]:
            t = _abre(x, chave)
            if t and not (x.get("recorte") != "emendas" and (so_emendas(t) or pela_metade(t, antes["txt"], x["url"]))):
                achou = dict(x, txt=t)
                break
        if not achou:
            continue
        saida.append((passou, antes, achou))
        passou = []
        if achou.get("recorte") != "emendas":
            antes = achou
    return saida


def _dentro(x):
    return f" (dentro do {x['dentro']} do projeto)" if x.get("dentro") else ""


def fonte_da_etapa(r, limite=MAXIMO):
    """O que mudou, em texto para o redator. Os trechos vão por ordem de tamanho até o limite e voltam à ordem do texto."""
    blocos = []
    for x in r["mudados"]:
        t = [f"[MUDOU] {x['rot']}{_dentro(x)}" + (f" (era o {x['era']})" if x["era"] != x["rot"] else "")]
        if not any(d[2] == x["caput"] or d[1] == x["caput"] for d in x["dif"]):
            t.append(f"  contexto: {x['caput'][:260]}")
        for tipo, a, b in x["dif"]:
            if tipo == "mudou":
                t += [f"  ERA: {a}", f"  FICOU: {b}"]
            else:
                t.append(f"  {'ENTROU' if tipo == 'entrou' else 'SAIU'}: {b or a}")
        blocos.append(("mudou", "\n".join(t)))
    for rot, l in (("ENTROU", r["novos"]), ("SAIU", r["tirados"])):
        for x in l:
            blocos.append((rot, f"[{rot}] {x['rot']}{_dentro(x)}\n  " + "\n  ".join(x["unid"])))
    total = sum(len(b) for _, b in blocos)
    if total <= limite:
        return "\n".join(b for _, b in blocos), False
    # corte: o mesmo teto para todos os blocos, o maior que couber, para nenhum anexo tomar o lugar dos outros
    tams = sorted(len(b) for _, b in blocos)
    teto, sobra = 0, limite
    for i, t in enumerate(tams):
        teto = sobra // (len(tams) - i)
        if t > teto:
            break
        sobra -= t
    if teto < 160:       # mudança em centenas de artigos: nem um pedaço de cada um cabe; vão os do começo
        teto = 400
    saida, n = [], 0
    for _, b in blocos:
        b = b if len(b) <= teto else b[:teto].rsplit(" ", 1)[0] + " [trecho cortado]"
        if n + len(b) > limite + 200:
            break
        saida.append(b)
        n += len(b)
    return "\n".join(saida), True


NOME = {"Câmara": "na Câmara", "Senado": "no Senado", "Congresso": "no Congresso"}
VOLTA = {"Câmara": "na volta à Câmara", "Senado": "na volta ao Senado"}


def preparar(chave):
    """Compara e grava dados/explica/mudancas/fontes/<chave>.txt; devolve o registro do índice."""
    fonte_antiga = os.path.join(PASTA, "mudancas", "fontes", chave + ".txt")
    if os.path.exists(fonte_antiga):
        os.remove(fonte_antiga)
    api = ler(os.path.join(PASTA, "api", chave + ".json"))
    if api is None:
        return {"chave": chave, "erro": "sem os metadados"}
    api = so_a_da_camara(chave, api)
    ementa = f"{(api.get('cam') or {}).get('ementa') or ''} {(api.get('sen') or {}).get('ementa') or ''}"
    if chave.startswith("PDL-") and re.search(r"radiodifus|servi[çc]o de (?:sons|m[úu]sica)", ementa, re.I):
        return {"chave": chave, "etapas": []}      # aprova ou não a concessão de rádio e TV: o Congresso não muda o ato
    es = etapas(chave, api)
    if es is None:
        return {"chave": chave, "erro": "texto inicial ilegível"}
    reg = {"chave": chave, "etapas": [], "lido_em": api.get("lido_em")}
    partes, visitadas = [], {"Câmara", "Senado"} if volta_ao_senado(api) else set()
    for casas, a, b in es:
        nova, onde = not visitadas >= set(casas), []
        for c in casas:      # "na Câmara", "no Senado e na volta à Câmara"
            onde.append((VOLTA if c in visitadas else NOME)[c])
            visitadas.add(c)
        e = {"onde": re.sub(r", (?=[^,]+$)", " e ", ", ".join(onde)), "de": [a["desc"], a["data"], a["url"]], "para": [b["desc"], b["data"], b["url"]]}
        if b.get("recorte") == "emendas":
            e |= {"tipo": "emendas", "tam": len(b["txt"])}
            corpo, cortou = b["txt"][:8000], len(b["txt"]) > 8000
        else:
            r = comparar(a["txt"], b["txt"])
            tam = tamanho(r)
            e |= {"tam": tam, "iguais": r["iguais"], "novos": len(r["novos"]), "tirados": len(r["tirados"]), "mudados": len(r["mudados"]),
                  "antes": r["n_antes"], "depois": r["n_depois"]}
            # o anexo costuma vir depois da assinatura, fora da comparação dos artigos: se os números dele não batem, a página avisa
            va, vb = (valores_do_anexo(_so_o_ato(texto(x["url"]), chave)) for x in (a, b))
            mesma = va is not None and va == vb
            if not mesma and (va or vb) and not ((va is None or vb is None) and "\nANEXO" in a["txt"] + b["txt"]):
                e["sem_tabela"] = True
            if not tam or so_formula(r):
                if nova:
                    reg["etapas"].append(e | {"tipo": "igual"})
                continue      # as duas Casas já passaram e o texto final é o mesmo: não há etapa a contar
            e["tipo"] = "mudou"
            corpo, cortou = fonte_da_etapa(r)
            if mesma or e.get("sem_tabela"):
                corpo = ("TABELAS DO ANEXO: os números são os mesmos nas duas versões; se um anexo aparece abaixo como SAIU ou ENTROU, foi só mudança de lugar no documento.\n"
                         if mesma else "TABELAS DO ANEXO: fora desta comparação; não diga que mudaram nem que ficaram iguais.\n") + corpo
        e["n"] = len(partes) + 1
        e["cortou"] = cortou
        reg["etapas"].append(e)
        partes.append(f"=== ETAPA {e['n']}: {e['onde']} ===\n"
                      f"DE: {a['desc']} ({a['casa']}, {data_br(a['data'])})\nPARA: {b['desc']} ({b['casa']}, {data_br(b['data'])})\n"
                      + (f"ARTIGOS IGUAIS NAS DUAS VERSÕES: {e['iguais']}\n" if "iguais" in e else "EMENDAS QUE A COMISSÃO APROVOU AO TEXTO INICIAL:\n")
                      + ("(a comparação é maior do que isto: abaixo, só parte dela)\n" if cortou else "") + corpo)
    if partes:
        res = ler(os.path.join(RAIZ, "textos", "resumos", chave + ".json"), {})
        cab = [f"PROPOSIÇÃO: {chave.replace('-', ' ', 1).replace('-', '/')}"]
        if res.get("dica"):
            cab.append(f"DO QUE TRATA O TEXTO MAIS NOVO (só para situar): {res['dica']}")
        fonte = "\n\n".join(cab + partes)
        gravar(os.path.join(PASTA, "mudancas", "fontes", chave + ".txt"), fonte)
        reg["fonte_tam"] = len(fonte)
    return reg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("acao", choices=["baixar", "preparar", "contar"])
    ap.add_argument("--chaves", nargs="*")
    ap.add_argument("--parte", default="1/1")
    ap.add_argument("--de-novo", action="store_true", help="refaz também o que já está pronto")
    a = ap.parse_args()
    k, de = (int(x) for x in a.parte.split("/"))
    ks = (a.chaves or com_resumo())
    if a.acao == "baixar":
        ks = [x for x in ks if a.de_novo or not os.path.exists(os.path.join(PASTA, "api", x + ".json"))][k - 1::de]
        falhas = [x for x, r in em_paralelo(baixar, ks, 5) if isinstance(r, Exception)]
        print(f"baixadas {len(ks) - len(falhas)}; falharam {len(falhas)}: {' '.join(falhas[:20])}")
    elif a.acao == "preparar":
        pasta = os.path.join(PASTA, "mudancas", "indice")
        ks = [x for x in ks if os.path.exists(os.path.join(PASTA, "api", x + ".json"))
              and (a.de_novo or not os.path.exists(os.path.join(pasta, x + ".json")))][k - 1::de]
        def um(x):
            gravar(os.path.join(pasta, x + ".json"), preparar(x))
        for x, r in em_paralelo(um, ks, 12):
            if isinstance(r, Exception):
                print("falhou", x, type(r).__name__, str(r)[:160])
        print("prontas", len(ks))
    else:
        regs = [ler(f) for f in glob.glob(os.path.join(PASTA, "mudancas", "indice", "*.json"))]
        com = [r for r in regs if any(e["tipo"] != "igual" for e in r.get("etapas", []))]
        so_igual = [r for r in regs if r.get("etapas") and r not in com]
        n_et = sum(e["tipo"] != "igual" for r in com for e in r["etapas"])
        tam = sorted(r["fonte_tam"] for r in com)
        print(f"lidas {len(regs)}; com mudança a explicar {len(com)} ({n_et} etapas); mais de uma versão, sem diferença {len(so_igual)}; "
              f"uma versão só {sum(not r.get('etapas') and not r.get('erro') for r in regs)}; sem leitura {sum(bool(r.get('erro')) for r in regs)}")
        if tam:
            print("fonte (caracteres): mediana", tam[len(tam) // 2], "p90", tam[int(len(tam) * .9)], "maior", tam[-1], "soma", sum(tam))


if __name__ == "__main__":
    main()
