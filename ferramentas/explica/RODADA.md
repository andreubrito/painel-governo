# Rodada de "O que mudou no projeto" e "O que estava em jogo na votação"

Pedido e aprovado pelo André em 30/12/2026, com o passado incluído, no Sonnet, dentro da assinatura dele e sem API. O passado
vai em blocos: o Claude diz o tamanho do bloco, espera o sim dele, e ele mede o uso da janela de 5 horas antes e depois.
**Nenhum bloco começa sem o sim.** O percentual que ele lê soma os outros trabalhos do momento; por isso a conta de tokens só do
bloco vai junto. O passado terminou em 30/12/2026. Desde 02/01/2027, a rodada da semana pega só o que ganhou texto novo ou foi votado.

## Rodada da semana (sábados de madrugada)

Autorizada pelo André em 31/12/2026 ("da mudança atualiza desde já"), aos sábados, com até 60 itens por rodada. Semana comum tem uns
10 projetos e 3 votações, perto de 1 milhão de tokens. Mais do que isso (`--limite` maior, bloco extra) pede a palavra dele.

1. `python3 -m ferramentas.explica.semana`, em segundo plano: numa semana de Plenário cheio são uns 400 projetos a comparar, e a Câmara
   e o Senado derrubam conexões. Se parar no meio, `--continua` retoma. O programa guarda a mesa da rodada anterior, acha o que andou
   desde a última (`ferramentas/explica/semana.json`), compara, mostra a fila e separa os lotes.
2. Sem lote nenhum: `python3 -m ferramentas.explica.rodada montar` e `git status textos/`. Se nada mudou, a rodada acaba aqui, sem
   pedido de revisão e sem mensagem ao André; a próxima olha desde a mesma data.
3. Com lotes: passos 3 a 6 de "Passos", abaixo. O que passa do limite fica para o sábado seguinte.
4. `python3 -m ferramentas.explica.semana fechar` anota até onde a rodada foi e o que espera a próxima.
5. Pedido de revisão com `textos/mudancas/`, `textos/votacoes/` e `ferramentas/explica/semana.json`; testes; junção; conferência na
   produção; três linhas ao André: quantos entraram, quantos ficaram sem texto e o consumo.

O método é o dos resumos (`ferramentas/resumos/RODADA.md`): um programa acha os textos oficiais e compara; o Sonnet escreve; o
teste automático confere números e nomes contra a fonte; outro Sonnet faz a segunda leitura; quem reprova ganha uma reescrita;
só vai ao site o que passou nas duas.

## Quanto custou o bloco 1 (30/12/2026, das 11h18 às 11h44)

- 250 itens (160 projetos e 90 votações), 64 agentes, até 7 ao mesmo tempo, 10,5 milhões de tokens pelo contador deles.
- Aprovados: 155 projetos e 86 votações. Cinco projetos não tinham mudança a explicar, três votações não tinham fonte que bastasse e
  uma foi reprovada duas vezes: nessas quatro, a página mostra só a regra fixa.
- Cada agente gasta uns 120 mil tokens só para começar, e mais 0,45 token por caractere de fonte. Daí o lote de até 175 mil
  caracteres em `rodada.py`: o bloco 1 rodou com 87 mil em média.
- Na primeira passada, 42 de 250 reprovaram. Boa parte vinha da fonte, não do redator: texto oficial cortado no meio ou artigo
  errado. Reprovação que se repete com o mesmo motivo é sinal de defeito no `preparar`: corrija ali antes de reescrever.

## Quanto custou o bloco 2 (30/12/2026, das 13h35 às 14h02)

- 591 itens (322 projetos e 269 votações), 53 agentes, até 7 ao mesmo tempo, 10,1 milhões de tokens: 7,6 milhões nos projetos e
  2,5 milhões nas votações. Com lotes de até 175 mil caracteres, o texto saiu por 17 mil tokens, contra 42 mil no bloco 1.
- Aprovados: 321 projetos (38 só com mudança de redação) e 244 votações. Em 25 votações o texto oficial preparado não era o trecho
  votado (emenda da outra Casa, subemenda, projeto apensado) e a página mostra só a regra fixa. Um projeto reprovou em todas as leituras.
- Na primeira passada, 76 de 591 reprovaram; a reescrita resolveu 67, e 8 dos 9 últimos foram corrigidos um a um.

## Quanto custou o bloco 3 (30/12/2026, das 14h10 às 14h25)

- Os 550 projetos que faltavam, em 43 lotes, com até 23 agentes ao mesmo tempo: 95 agentes e 18,3 milhões de tokens até o limite da
  janela de 5 horas, que cortou outros 12 no meio. Quem estava gravando perde só o próprio lote: cada arquivo vale assim que sai.
- 482 aprovados. Os 66 que ficaram pela metade foram terminados no mesmo dia, a partir das 18h07, com a palavra do André: 65 aprovados,
  com 15 agentes e 2,8 milhões de tokens. Os oito reprovados na reescrita foram corrigidos à mão e relidos.
- Sem texto: PL 4293/2025, PL 2403/2026 e PL 4497/2024 (três versões reprovadas; a etapa do Senado não cabe em 450 caracteres sem
  deixar de fora algo que pesa).
- A conferência de uma amostra achou seis projetos comparados com o texto errado: o Senado tinha publicado só as emendas dele, ou o PDF
  tinha texto só na primeira página. `mudancas.py` agora pula os dois casos (`so_emendas` e `pela_metade`).

## O que o programa resolve sem IA

- **Sentido do voto**, em todas as votações nominais: `recortes/em_jogo.py`. A IA nunca escreve o que o sim ou o não queriam dizer.
- **Votações de urgência, requerimento, texto principal, turnos, preferência, autoridade**: explicadas inteiras por regra fixa.
- **Comparação das versões** do projeto, artigo por artigo: o redator recebe só o que ficou diferente (`textos.py`, `mudancas.py`).
- **Projeto que passou igual** ou só com troca de palavras de fórmula, e decreto legislativo de rádio e TV: não vão ao redator.

## Passos

Da raiz do repositório, num ramo próprio a partir da `main` atualizada.

1. Fontes. A lista de votações vem da publicação (`dados/recortes/votacoes.json`, ou o caminho em `EXPLICA_VOTACOES`), e a frase
   que abriu cada votação, de `dados/base/camara/votacoes.parquet`.
   - `python3 -m ferramentas.explica.mudancas baixar` e `python3 -m ferramentas.explica.mudancas preparar`
   - `python3 -m ferramentas.explica.votacoes preparar`
   - Os dois aceitam `--parte 1/3`, para rodar em paralelo, e continuam de onde pararam. `contar` mostra quantos há e de que tamanho.
2. Lotes: `python3 -m ferramentas.explica.rodada lotes --tipo mudancas --limite 60 --nome bloco-1` (e `--tipo votacoes`).
3. Um agente Sonnet por lote, com o texto "Redator". Até 7 ao mesmo tempo: com 17, a janela de 5 horas estoura.
4. Um agente Sonnet por lote, com o texto "Segunda leitura". Nunca o mesmo que escreveu.
5. `python3 -m ferramentas.explica.rodada montar`: grava em `textos/mudancas/` e `textos/votacoes/` o que passou.
6. `python3 -m ferramentas.explica.rodada refazer`: separa os reprovados em lotes `refazer-…`. Para cada um, um agente com o texto
   "Reescrita", a segunda leitura e `montar` de novo. Uma reescrita só: o que reprova outra vez fica em `sem-texto.json`, e a tela
   mostra a regra fixa e o link do texto oficial.
7. Pedido de revisão com `textos/mudancas/` e `textos/votacoes/`; testes; junção; conferência na produção.

## Redator

> Você escreve textos curtos sobre projetos de lei brasileiros para um painel público. Trabalhe só na raiz do repositório
> (`/home/user/painel-governo`). Não use git, não acesse a internet, não crie outros agentes e não edite nenhum arquivo além do indicado.
>
> 1. Leia `ferramentas/explica/INSTRUCOES.md` inteiro. As regras valem sem exceção.
> 2. As chaves do lote estão em `dados/explica/lotes/LOTE.txt`, uma por linha. Lote que começa com `m-` é da Parte 1 (o que mudou no
>    projeto), com a fonte em `dados/explica/mudancas/fontes/<chave>.txt`; lote que começa com `v-` é da Parte 2 (o que estava em
>    jogo), com a fonte em `dados/explica/votacoes/fontes/<id>.txt`. Leia várias fontes de uma vez, em poucos
>    comandos de até 28 mil caracteres cada um: a saída é cortada em 30 mil.
> 3. Escreva o texto de cada item lendo a fonte você mesmo: nada de substituição automática nem de modelo de frase. Antes de escrever
>    "tirou", procure o assunto no que entrou. Antes de escrever "de X para Y", confira o X no `ERA` e o Y no `FICOU`.
> 4. Grave `dados/explica/rascunhos/LOTE.json`, no formato das instruções, na ordem das chaves.
> 5. Rode `python3 -m ferramentas.explica.rodada conferir dados/explica/rascunhos/LOTE.json` e corrija o texto até passar. Não
>    altere o teste nem a fonte.
> 6. Responda em até três linhas: quantos itens, se o teste terminou aprovado e que fontes estavam ilegíveis ou eram de outro ato.

## Segunda leitura

> Você faz a segunda leitura de textos sobre projetos de lei brasileiros escritos por outra pessoa. Trabalhe só na raiz do repositório
> (`/home/user/painel-governo`). Não use git, não acesse a internet, não crie outros agentes e não altere os rascunhos nem as fontes.
>
> 1. Leia `ferramentas/explica/INSTRUCOES.md` inteiro, em especial "Os erros que esta parte não pode ter" e "Segunda leitura".
> 2. Abra `dados/explica/rascunhos/LOTE.json`. Lote `m-` tem a fonte em `dados/explica/mudancas/fontes/<chave>.txt`; lote `v-`, em
>    `dados/explica/votacoes/fontes/<id>.txt`. Leia várias fontes de uma vez, em poucos
>    comandos de até 28 mil caracteres cada um: a saída é cortada em 30 mil.
> 3. Compare cada frase com a fonte e dê você mesmo o veredito de cada item, com o motivo: não monte os vereditos por script. Nos
>    projetos, confira se o antes e o depois não estão trocados, se o que "saiu" não reaparece em outro lugar e se uma mudança do
>    projeto não foi contada como mudança da lei em vigor. Nas votações, confira se o texto descreve só a parte votada e se não diz o
>    que sim ou não queriam dizer. Na dúvida, reprove. Não reprove por estilo nem por detalhe secundário omitido.
> 4. Grave, com a ferramenta de arquivo, `dados/explica/segunda_leitura/LOTE.json`: uma lista com um objeto por item,
>    {"id": a chave ou o id, "veredito": "aprovado" ou "reprovado", "motivo": "..."}. O motivo é obrigatório quando reprovado: cite a
>    frase e diga o que a fonte diz. Para votação com `trecho` nulo, use "aprovado" e motivo "sem base".
> 5. Confirme que o arquivo é JSON válido. Responda só com o número de aprovados e de reprovados.

## Reescrita

> Você reescreve textos sobre projetos de lei brasileiros que foram reprovados na conferência. Trabalhe só na raiz do repositório
> (`/home/user/painel-governo`). Não use git, não acesse a internet, não crie outros agentes e não edite nenhum arquivo além do indicado.
>
> 1. Leia `ferramentas/explica/INSTRUCOES.md` inteiro.
> 2. Abra `dados/explica/refazer/LOTE.json`: lista de {id, anterior, motivo}. O motivo diz por que o texto anterior foi reprovado.
> 3. Para cada item, leia a fonte (`dados/explica/mudancas/fontes/<chave>.txt` nos lotes `refazer-m-`, `dados/explica/votacoes/fontes/<id>.txt`
>    nos `refazer-v-`) e escreva de novo, corrigindo o problema e conferindo cada frase. Prefira um texto mais curto e seguro a um
>    completo e arriscado.
> 4. Grave `dados/explica/rascunhos/LOTE.json`, no formato das instruções, com todas as etapas do item, e rode
>    `python3 -m ferramentas.explica.rodada conferir dados/explica/rascunhos/LOTE.json` até passar.
> 5. Responda em até três linhas.
