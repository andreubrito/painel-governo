# Leitura do tom com o Gemini (protocolo)

Pedido do André em 07/12/2026: passar parte da leitura do tom para o Gemini, que ele assina, mantendo o padrão do
método. Este é o protocolo. Até a calibração passar, o Gemini não lê nenhum discurso que vá para a base.

## Mesma régua

- As mesmas instruções (`INSTRUCOES.md`), os mesmos lotes e o mesmo formato de saída do Sonnet.
- O mesmo teste do trecho literal (`conferir.py`). O que reprova volta ao modelo, só esses discursos, até duas vezes; o
  que ainda reprovar fica sem leitura e volta à fila.
- Cada leitura guarda o modelo que a fez (`modelo`), e a base e a nota do método dizem quais modelos leram.

## Calibração antes de entrar

1. `python3 -m ferramentas.tom.calibrar montar` sorteia 600 discursos já confirmados no bloco de 07/12/2026 (300 que
   avaliam o governo e 300 que não avaliam) e grava os lotes G01 a G12 e o gabarito em
   `dados/tom/trabalho/calibra-gemini/`. O gabarito não sai dessa pasta.
2. O Gemini lê os lotes G (abaixo) e as leituras voltam para `calibra-gemini/leituras/a/`.
3. `python3 -m ferramentas.tom.calibrar comparar` mede a concordância com o gabarito.

**Meta:** concordância de 90% ou mais (com o peso que cada grupo tem no bloco), sinal trocado (apoia contra critica) em
1% ou menos dos que avaliam, e 95% ou mais dos discursos com leitura aprovada no teste. Para comparar: o Sonnet contra
o Sonnet deu 95,4% no piloto de 05/12/2026 e 92,2% na segunda leitura do bloco de 07/12/2026.

## Divisão do trabalho, se passar

- **Primeira leitura (A): Gemini,** em todos os discursos do bloco.
- **Segunda leitura (B): Sonnet,** nos que o Gemini marcou como apoia, critica ou misto, como hoje, e também em 5%
  sorteados dos que ele marcou como cita ou nao_trata, para achar avaliação que ele tenha deixado passar.
- Discordância vira `sem_consenso`, como hoje. Se a concordância de um bloco cair abaixo de 90%, ou se a amostra dos 5%
  achar avaliação perdida em mais de 3% dos casos, o Gemini para e o bloco volta ao Sonnet.

## Como roda

O Gemini roda no computador do André, com a assinatura dele e sem chave de API, pela linha de comando do Antigravity
(`agy`) ou do Gemini CLI (`gemini`), em modo automático (`-p`, saída JSON). Instalação e login, uma vez só, pela
página oficial (https://antigravity.google/docs/getting-started, aba CLI, lida em 07/12/2026): instalar, rodar `agy`
e entrar com a conta Google da assinatura.

1. Os lotes do bloco vão para uma pasta do computador dele (com `gemini.py`, `conferir.py` e `INSTRUCOES.md`).
2. `python3 gemini.py --lotes PASTA/lotes --saida PASTA/leituras/a --teste` confere instalação e login com um lote;
   sem `--teste`, lê todos. Cada lote é dividido em pedidos de até 110 mil bytes; o registro de tempo e uso fica em
   `leituras/a/_registro.jsonl`.
3. As leituras voltam para `dados/tom/trabalho/NOITE/leituras/a/` e a rodada segue pelos passos 3 a 6 de `RODADA.md`.

Cotas oficiais da assinatura, consultadas em 07/12/2026 (https://docs.cloud.google.com/gemini/docs/quotas, atualizada
em 26/10/2026): 1.500 pedidos por dia no Google AI Pro e 2.000 no Ultra. Um bloco de 2.500 discursos dá cerca de 60
pedidos.
