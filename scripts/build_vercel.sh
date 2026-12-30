#!/usr/bin/env bash
# Montagem na Vercel: instala o Python, roda a rotina (coleta, validação, recortes) e monta publico/. A prévia coleta só o que o cache
# não tem, o que está velho e o que teve o coletor alterado (scripts/fontes_da_previa.py): enquanto ela monta, a produção espera na fila.
# Com PAINEL_DADOS_PRONTOS=1 (rotina do GitHub, que publica a produção), só monta o site com os dados já validados.
#
# Dado anterior: o último dado validado fica no cache de montagem da Vercel (node_modules/.cache/painel-dados).
# Se uma fonte falhar, a rotina usa o que veio do cache. Se não houver recortes válidos, a montagem falha
# e a Vercel mantém no ar a publicação anterior: nada pela metade vai para o endereço.
set -euo pipefail
CACHE=node_modules/.cache/painel-dados

echo "== Python"
python3 --version
python3 -m venv .venv
.venv/bin/pip install --quiet --disable-pip-version-check -r requirements.txt

# Produção: a rotina do GitHub (.github/workflows/rotina.yml) já coletou e validou; aqui só monta o site.
if [ "${PAINEL_DADOS_PRONTOS:-}" = "1" ]; then
  echo "== dados prontos (rotina do GitHub)"
  if [ ! -f dados/recortes/meta.json ]; then
    echo "ERRO: PAINEL_DADOS_PRONTOS=1 sem dados/recortes válidos" >&2
    exit 1
  fi
  echo "== site"
  .venv/bin/python scripts/montar_site.py
  exit 0
fi

echo "== rede (teste rápido de cada fonte, com o mesmo cliente da coleta)"
.venv/bin/python - <<'PY'
import sys, time
sys.path.insert(0, ".")
from coleta.http import baixar
for u in ("https://dadosabertos.camara.leg.br/api/v2/deputados?itens=5",
          "https://legis.senado.leg.br/dadosabertos/senador/lista/atual",
          "https://resultados.tse.jus.br/oficial/ele2026/6259/dados/sp/sp-c0006-e006259-u.json"):
    t = time.time()
    try:
        b = baixar(u, tentativas=1, tempo=20)
        print(f"  ok {len(b)} bytes em {time.time() - t:.1f}s: {u}", flush=True)
    except Exception as e:
        print(f"  FALHA em {time.time() - t:.1f}s: {e}", flush=True)
PY

echo "== dado anterior"
mkdir -p dados "$CACHE"
if [ -d "$CACHE/base" ]; then
  cp -r "$CACHE/base" dados/
  [ -d "$CACHE/recortes" ] && cp -r "$CACHE/recortes" dados/
  [ -f "$CACHE/historico.json" ] && cp "$CACHE/historico.json" dados/
  echo "restaurado do cache: $(ls dados/base | tr '\n' ' ')"
else
  echo "sem dado anterior no cache (primeira montagem ou cache limpo)"
fi

echo "== rotina"
# Sem dado no cache, a coleta tem 20 minutos (no máximo 10 por fonte; a fonte que passa disso falha e vale o dado anterior). Eram 25 até
# 24/12/2026: com três servidores do governo lentos ou parados, a prévia passou dos 35 minutos e falhou.
# Com o Congresso já no cache, 5 minutos: o que faltar entra aos poucos, a cada envio. No mesmo dia, a segunda prévia gastou os 20
# minutos tentando fontes que quase nunca respondem à Vercel, e a produção esperaria por ela.
# Uma requisição em curso pode passar alguns minutos do prazo (cada endereço do serviço tem seu tempo de conexão).
# As fotos entram só por amostra na prévia. O limite de 35 minutos é a última defesa; a Vercel corta a montagem em 45.
COLETAR=$(.venv/bin/python scripts/fontes_da_previa.py "$CACHE")
PRAZO=1200
if [ -f "$CACHE/recortes/meta.json" ]; then PRAZO=300; fi
if [ -n "$COLETAR" ]; then
  echo "coleta: $COLETAR"
  MODO=(--fontes "$COLETAR")
else
  echo "coleta: nenhuma; o dado do cache serve"
  MODO=(--so-recortes)
fi
if ! PAINEL_FOTOS_SEGUNDOS=30 PAINEL_FOLHAS_SEGUNDOS=60 PAINEL_CARREIRAS_SEGUNDOS=60 PAINEL_PUBLICACOES_SEGUNDOS=90 PAINEL_TEMPO_PAC=180 PAINEL_TRILHAS=3 PAINEL_PRAZO_TOTAL=$PRAZO timeout 35m .venv/bin/python pipeline.py "${MODO[@]}"; then
  echo "ERRO: a rotina não deixou recortes válidos; a publicação anterior continua no ar" >&2
  exit 1
fi

echo "== guarda o dado validado para a próxima montagem"
rm -rf "$CACHE/base" "$CACHE/recortes"
cp -r dados/base "$CACHE/"
cp -r dados/recortes "$CACHE/"
cp dados/historico.json "$CACHE/" 2>/dev/null || true
.venv/bin/python scripts/fontes_da_previa.py "$CACHE" --guardar

echo "== site"
.venv/bin/python scripts/montar_site.py
