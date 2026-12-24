#!/usr/bin/env bash
# Esta máquina chega aos servidores da Câmara e do Senado? Confere antes de começar a coleta (rotina.yml e testes.yml).
#
# Parte das máquinas do GitHub não chega: a conexão expira desde o primeiro pedido e não volta até o fim. De 16 a 24/12/2026
# foi assim em 6 de 60 rotinas (duas delas a das 6h07, em 19 e 21/12): meia hora de espera e o site com o dado da atualização anterior,
# enquanto outra máquina, na mesma noite, coletava tudo.
#
# Sai com 0 se as duas Casas respondem e com 1 se alguma fica muda, ou recusa o endereço (403), em três tentativas.
responde() {
  local n cod
  for n in 1 2 3; do
    cod=$(curl -s -o /dev/null -w '%{http_code}' --connect-timeout 10 --max-time 45 "$2")
    case $cod in
      000|403) echo "$1: tentativa $n de 3 sem resposta (código $cod)"; [ "$n" = 3 ] || sleep "${PAINEL_ALCANCE_PAUSA:-10}" ;;
      *) echo "$1: respondeu (código $cod)"; return 0 ;;
    esac
  done
  return 1
}

responde "Câmara" "${PAINEL_ALCANCE_CAMARA:-https://dadosabertos.camara.leg.br/api/v2/deputados?itens=1}" & camara=$!
responde "Senado" "${PAINEL_ALCANCE_SENADO:-https://legis.senado.leg.br/dadosabertos/senador/lista/atual}" & senado=$!
wait $camara; c=$?
wait $senado; s=$?
[ $c = 0 ] && [ $s = 0 ]
