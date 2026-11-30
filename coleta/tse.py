"""Composição eleita para 2027 (resultado oficial do TSE de 2026).

Não consulta a internet: lê as tabelas já tratadas pelo pacote dos simuladores
(etapa 12, a partir dos arquivos oficiais do TSE), que estão no repositório.
Só contexto de ficha e de bancada; nenhum outro conteúdo eleitoral.
"""
import os
import shutil

PACOTE = os.path.join(os.path.dirname(__file__), "..", "ferramentas", "coalizoes", "dados", "proc")
ORIGINAL = os.path.join(os.path.dirname(__file__), "..", "importados", "simuladores_governo_2027", "coalizoes", "dados", "proc")
DATA_DO_PACOTE = "2026-11-23"


def coletar(destino, cfg, hoje=None, log=print):
    origem = PACOTE if os.path.exists(os.path.join(PACOTE, "camara_2027.csv")) else ORIGINAL
    os.makedirs(destino, exist_ok=True)
    for n in ("camara_2027.csv", "senado_2027.csv"):
        shutil.copy(os.path.join(origem, n), os.path.join(destino, n))
    with open(os.path.join(destino, "camara_2027.csv"), encoding="utf-8") as f:
        nc = sum(1 for _ in f) - 1
    with open(os.path.join(destino, "senado_2027.csv"), encoding="utf-8") as f:
        ns = sum(1 for _ in f) - 1
    log(f"  tse: composição de 2027 com {nc} deputados e {ns} senadores (pacote de {DATA_DO_PACOTE})")
    return {"deputados_2027": nc, "senadores_2027": ns, "data_referencia": DATA_DO_PACOTE, "avisos": []}
