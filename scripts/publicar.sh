#!/usr/bin/env bash
# Monta a produção com os dados já validados e publica na Vercel. Quem chama é a rotina (.github/workflows/rotina.yml).
# Precisa da linha de comando da Vercel e de VERCEL_TOKEN, VERCEL_ORG_ID e VERCEL_PROJECT_ID no ambiente.
set -euo pipefail

vercel pull --yes --environment=production --token="$VERCEL_TOKEN"
PAINEL_DADOS_PRONTOS=1 vercel build --prod --token="$VERCEL_TOKEN"

# O programa do login do site inteiro pesa 5,5 MB e ninguém o chama enquanto o login está desligado (o da página /admin é outro, em
# api/admin, e vai sempre). Ele só sai do pacote com a certeza de que a
# variável do login não existe no projeto: se a lista de variáveis não vier, ele vai. Para ligar o login, crie as variáveis na Vercel
# e rode a rotina: é ela que põe o programa de volta.
NOMES=$(vercel env ls production --token="$VERCEL_TOKEN" 2>&1) || NOMES=""
if grep -q "Environment Variables found" <<< "$NOMES" && ! grep -q AUTH_JWT_SECRET <<< "$NOMES" && ! grep -qs '^AUTH_JWT_SECRET=' .vercel/.env.production.local; then
  rm -rf .vercel/output/functions/api/auth
  echo "login desligado: o programa dele fica fora do pacote"
fi

# As fotos e os mapas que já estão no ar no segundo projeto saem do pacote (scripts/imagens.py)
python3 scripts/imagens.py .vercel/output/static/recortes --tirar || echo "::warning::As fotos e os mapas foram no pacote do site: o segundo projeto não respondeu ou não pôde ser publicado."

# O pacote tem de ficar abaixo de 100 MB, o limite de envio do plano Hobby.
BYTES=$(tar czf - .vercel/output | wc -c)
echo "pacote: $(numfmt --to=si <<< "$BYTES")B"
if [ "$BYTES" -gt 97500000 ]; then echo "::warning::O pacote do site tem $BYTES bytes; o plano Hobby aceita até 100 MB por envio. Reduza os recortes antes de somar dado novo."; fi

# Um pacote só: o plano Hobby aceita 5.000 envios de arquivo por dia e cada publicação tem cerca de 10 mil arquivos, todos novos a cada
# rotina (os recortes levam a data da coleta). Sem o pacote, a segunda publicação do dia é recusada (30/11/2026: "Too many requests -
# try again in 1 day", código api-upload-free).
# O registro fica só com o resultado; se a publicação falha, com a mensagem da Vercel, sem os endereços.
REGISTRO=$(mktemp)
if vercel deploy --prebuilt --prod --archive=tgz --token="$VERCEL_TOKEN" > "$REGISTRO" 2>&1; then
  echo "publicado"
else
  sed -E 's#https?://[^ ]+#(endereço)#g; s#[a-z0-9-]+(\.[a-z0-9-]+)*\.(app|br)\b#(endereço)#g' "$REGISTRO"
  exit 1
fi
