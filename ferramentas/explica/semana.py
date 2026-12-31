"""Rodada da semana: acha o que ganhou texto novo ou foi votado desde a última e deixa os lotes prontos para os agentes.

Uso, na ordem de RODADA.md, seção "Rodada da semana":
  python -m ferramentas.explica.semana [--limite 60] [--desde AAAA-MM-DD] [--so-contar]   prepara as fontes e os lotes
  python -m ferramentas.explica.semana --continua                                         retoma a que parou no meio
  python -m ferramentas.explica.semana fechar                                             anota até onde a rodada foi

Semana de Plenário cheio tem uns 400 projetos a comparar, e as consultas levam mais de 10 minutos: rode em segundo plano.

A rodada começa sempre de uma mesa limpa: o que sobrou de outra vai para dados/explica/rodadas/, senão o rascunho velho
responderia pelo texto novo. Não precisa de nada além do repositório: as votações vêm do site publicado e o resto, da Câmara e
do Senado.

semana.json guarda até que dia a última rodada olhou e o que ficou para a seguinte (passou do limite ou a fonte falhou). Só muda
com `fechar`, junto com os textos; semana sem novidade não gera pedido de revisão, e a seguinte olha desde a mesma data.

Serviços, testados em 31/12/2026: Câmara /proposicoes com dataInicio e dataFim (tramitação no intervalo) e /votacoes/{id}
(descUltimaAberturaVotacao); Senado /processo com numdias ("atualizadas nos últimos N dias", no máximo 30) e alteracao
(DOCUMENTO e DELIBERACAO). As 25 versões publicadas de 20 a 30/12/2026 aparecem nas três consultas.
"""
import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RAIZ)
from coleta.http import em_paralelo, json_de  # noqa: E402
from ferramentas.explica import mudancas, rodada, votacoes  # noqa: E402
from ferramentas.explica.textos import PASTA, gravar, ler  # noqa: E402
from ferramentas.resumos.faltam import com_andamento  # noqa: E402
from ferramentas.resumos.preparar import BRASILIA, CAMARA, SENADO, SITE  # noqa: E402

ESTADO = os.path.join(RAIZ, "ferramentas", "explica", "semana.json")
FOLGA = 5          # dias de volta: o documento entra na lista da Câmara e do Senado depois da data dele
MESA = ("lotes", "rascunhos", "segunda_leitura", "refazer", "relatorio.json", "api", "mudancas", "votacoes", "semana.json")


def limpar_a_mesa():
    achados = [x for x in MESA if os.path.exists(os.path.join(PASTA, x))]
    if not achados:
        return
    destino = os.path.join(PASTA, "rodadas", dt.datetime.now(BRASILIA).strftime("ate-%Y-%m-%d-%H%M%S"))
    os.makedirs(destino)
    for x in achados:
        shutil.move(os.path.join(PASTA, x), os.path.join(destino, x))
    print("rodada anterior guardada em", destino)


def do_senado(desde, hoje):
    """Chaves dos processos que o Senado atualizou desde a data; o serviço só volta 30 dias."""
    dias = min(30, (hoje - desde).days + 1)
    if (hoje - desde).days + 1 > 30:
        print(f"ATENÇÃO: o Senado só informa os últimos 30 dias; de {desde} para cá, o começo fica sem consulta lá")
    d = [x for a in ("DOCUMENTO", "DELIBERACAO")      # os outros tipos (andamento, publicação) são milhares por semana e não trazem versão nova
         for x in json_de(f"{SENADO}/processo?numdias={dias}&alteracao={a}", tentativas=3, tempo=180, cabecalhos={"Accept": "application/json"}) or []]
    achou = (re.match(r"([A-Z]+) (\d+)/(\d{4})", x.get("identificacao") or "") for x in d)
    return {f"{m[1]}-{int(m[2])}-{m[3]}" for m in achou if m}


def projetos(desde, ate, hoje):
    """Os projetos com resumo que ganharam andamento ou documento desde a data, e os que só ganharam resumo depois da última rodada. Quem
    tem mesmo versão nova só se sabe ao comparar."""
    todos = {k: ler(os.path.join(RAIZ, "textos", "resumos", k + ".json"), {}) for k in mudancas.com_resumo()}
    ids, sen = com_andamento(desde.isoformat()), do_senado(desde, hoje)
    saida = set()
    for k, r in todos.items():
        idc = next((int(m[1]) for u in r.get("fontes") or [] for m in [re.search(r"propostas-legislativas/(\d+)", u)] if m), None)
        if idc in ids or k in sen or (r.get("fonte_lida_em") or "") >= ate:
            saida.add(k)
    return saida


def votadas(desde):
    return [v for v in json_de(SITE + "votacoes.json")["votacoes"] if v["data"] >= desde.isoformat()]


def frase(v):
    """A frase com que a Mesa abriu a votação; no Senado, a descrição da própria votação."""
    if v["casa"] != "camara":
        return v["desc"]
    return json_de(f"{CAMARA}/votacoes/{v['id'].split('-', 1)[1]}", tentativas=4)["dados"].get("descUltimaAberturaVotacao") or v["desc"]


def _rodar(funcao, itens, linhas, nome=str):
    """Roda em paralelo e devolve o que falhou, com uma segunda tentativa."""
    for vez in (1, 2):
        falhas = [(x, r) for x, r in em_paralelo(funcao, itens, linhas) if isinstance(r, Exception)]
        itens = [x for x, _ in falhas]
        if not itens:
            break
    for x, r in falhas if itens else []:
        print("falhou", nome(x), type(r).__name__, str(r)[:140])
    return [nome(x) for x in itens]


def preparar(limite, desde, so_contar, continua):
    hoje, estado = dt.datetime.now(BRASILIA).date(), ler(ESTADO, {})
    a_mao = bool(desde)
    desde = dt.date.fromisoformat(desde) if desde else dt.date.fromisoformat(estado["ate"]) - dt.timedelta(days=FOLGA)
    if continua and os.path.exists(os.path.join(PASTA, "lotes")):
        sys.exit("os lotes desta rodada já estão prontos em " + os.path.join(PASTA, "lotes"))
    if not continua:
        limpar_a_mesa()
    pronto = lambda *x: os.path.exists(os.path.join(PASTA, *x))     # numa rodada retomada, o que já foi baixado ou comparado fica
    espera = set(estado.get("esperam") or [])

    vs = votadas(desde)
    if espera - {k for k in espera if re.match(r"[A-Z]", k)}:
        ja = {v["id"] for v in vs}
        vs += [v for v in votadas(dt.date(2023, 1, 1)) if v["id"] in espera - ja]
    ks = projetos(desde, min(estado["ate"], desde.isoformat()) if a_mao else estado["ate"], hoje) | {k for k in espera if re.match(r"[A-Z]", k)}
    ks |= {v["prop"] for v in vs if v.get("prop")} & set(mudancas.com_resumo())
    ks = sorted(ks)
    print(f"desde {desde}: {len(ks)} projetos a comparar e {len(vs)} votações nominais")

    falhas = _rodar(mudancas.baixar, [k for k in ks if not pronto("api", k + ".json")], 5)

    def comparar(k):
        gravar(os.path.join(PASTA, "mudancas", "indice", k + ".json"), mudancas.preparar(k))
    falhas += _rodar(comparar, [k for k in ks if k not in falhas and not pronto("mudancas", "indice", k + ".json")], 8)

    def uma(v):
        gravar(os.path.join(PASTA, "votacoes", "indice", v["id"] + ".json"), votacoes.preparar(v, frase(v)))
    falhas += _rodar(uma, [v for v in vs if v["tp"] in ("destaque", "emenda", "outro") and not pronto("votacoes", "indice", v["id"] + ".json")], 6, lambda v: v["id"])

    fila = {t: rodada.fila(t) for t in ("votacoes", "mudancas")}
    conta = {t: len(x) for t, x in fila.items()}
    print(f"com texto a escrever: {conta['mudancas']} projetos e {conta['votacoes']} votações; falharam {len(falhas)}")
    for t in fila:
        for data, i, tam in fila[t]:
            print(f"  {i}  {data}  {tam} caracteres")
    vagas, esperam = limite, []
    for t in ("votacoes", "mudancas"):
        esperam += [x[1] for x in fila[t][vagas:]]
        if not so_contar and fila[t][:vagas]:
            rodada.lotes(t, vagas, f"semana-{hoje}")
        vagas = max(0, vagas - conta[t])
    if esperam:
        print(f"passaram do limite de {limite} e ficam para a próxima: {len(esperam)}")
    gravar(os.path.join(PASTA, "semana.json"), {"ate": hoje.isoformat(), "esperam": sorted(set(esperam) | set(falhas))})
    if not sum(conta.values()):
        print("nada a escrever: rode `montar` e veja `git status textos/`; sem mudança, a rodada acaba aqui")


def fechar():
    novo = ler(os.path.join(PASTA, "semana.json"))
    if not novo:
        sys.exit("não há rodada da semana em aberto")
    # o que foi para um lote e não terminou (nem texto, nem registro de que ficou sem) volta na próxima
    for t in ("votacoes", "mudancas"):
        novo["esperam"] += [x[1] for x in rodada.fila(t)]
    novo["esperam"] = sorted(set(novo["esperam"]))
    gravar(ESTADO, json.dumps(novo, ensure_ascii=False, indent=1) + "\n")
    print(f"rodada anotada até {novo['ate']}; esperam a próxima: {len(novo['esperam'])}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("acao", nargs="?", choices=["preparar", "fechar"], default="preparar")
    ap.add_argument("--limite", type=int, default=60, help="itens por rodada; o que passar espera a seguinte")
    ap.add_argument("--desde", help="olha desde este dia, em vez de desde a última rodada")
    ap.add_argument("--continua", action="store_true", help="retoma a rodada que parou no meio, com o mesmo --desde")
    ap.add_argument("--so-contar", action="store_true", help="compara e mostra a fila, sem separar lotes")
    a = ap.parse_args()
    fechar() if a.acao == "fechar" else preparar(a.limite, a.desde, a.so_contar, a.continua)


if __name__ == "__main__":
    main()
