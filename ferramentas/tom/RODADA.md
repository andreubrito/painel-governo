# Rodada do tom dos discursos

Como ler o tom dos discursos em relação ao governo, pelo método do piloto de 05/12/2026 (1.547 discursos de 10
parlamentares, 95,4% de concordância entre duas leituras, kappa 0,912, nenhum sinal trocado): o Sonnet lê, o teste
automático confere o trecho literal, uma segunda leitura independente confirma os discursos que avaliam o governo, e
só o rótulo confirmado entra na conta. Roda dentro da assinatura do André, sem API, depois dos resumos da noite.

Em 07/12/2026 o André decidiu ler todos os discursos até 31/12/2026 e pôr o tom no site aberto: os rótulos ficam no
repositório, em `textos/tom/`, e chegam ao site pela rotina, como os resumos. O texto dos discursos, as leituras e a
base de dados ficam fora do git, numa pasta privada. Os valores de `tom` em `config/site.json` (parlamentares, por
parlamentar, por noite, onde gravar) seguem essas escolhas.

## Passos

Tudo a partir da raiz do repositório. `NOITE` é a data de Brasília (AAAA-MM-DD; no mutirão, AAAA-MM-DD-HHMM).

1. `python3 -m ferramentas.tom.preparar --noite NOITE` escolhe os discursos da noite (rodízio entre os
   parlamentares, os mais recentes primeiro, sem os já lidos), baixa o texto oficial e grava os lotes A em
   `dados/tom/trabalho/NOITE/lotes/`. Imprime quantos discursos, quantos sem texto e os nomes dos lotes. Sem lote,
   não há o que fazer: pare aqui.
2. Primeira leitura: um agente Sonnet por lote A, com o texto "Leitor" abaixo (PASTA=a). Até 6 agentes ao mesmo
   tempo; mais que isso estoura a janela de 5 horas da assinatura.
3. `python3 -m ferramentas.tom.segunda --noite NOITE` monta os lotes B só com os discursos que a leitura A marcou
   como apoia, critica ou misto, embaralhados.
4. Segunda leitura: um agente Sonnet por lote B, com o mesmo texto "Leitor" (PASTA=b).
5. `python3 -m ferramentas.tom.gravar --noite NOITE` junta as leituras e grava os rótulos (destino em
   `tom.gravar_em`) e a concordância acumulada em `_metodo.json`. Discurso cuja leitura não passou no teste fica sem
   rótulo e volta à fila na noite seguinte.
6. `python3 -m ferramentas.tom.base --saida PASTA` refaz a base de dados (SQLite e CSV) com os discursos, o texto
   integral, cada leitura, os rótulos e o resumo por parlamentar e por partido. A pasta padrão é `tom.base_em`; a base
   fica fora do git, numa pasta privada.
7. Os rótulos chegam ao site pela rotina, que lê as pastas de `tom.pastas` (`textos/tom`). Para publicar, faça o
   commit só de `textos/tom/` num ramo, abra o pedido de revisão e, com os testes verdes, faça o merge (squash).

O texto dos discursos e as leituras ficam em `dados/tom/trabalho/`, fora do git.

## Rotina da noite (tarefa agendada)

Desde 07/12/2026 o André quer todos os discursos lidos até 31/12/2026: primeiro os parlamentares que seguem em 2027,
depois os demais. A rotina lê um bloco por vez e publica os rótulos pelo repositório; o texto, as leituras e a
base vão para uma pasta privada (`PRIVADA`, fora do repositório público), porque o disco da nuvem se perde entre uma
noite e outra.

Mutirão: com mais de um bloco no mesmo dia, cada bloco usa `NOITE` = AAAA-MM-DD-HHMM (hora de Brasília do início), e
um bloco só começa 4h30 ou mais depois do início do anterior, para caber um por janela de 5 horas.

0. Comece da `main` atualizada, num ramo `claude/tom-NOITE`: os rótulos já publicados vêm com ela, em `textos/tom/`.
   Restaure o trabalho: copie `PRIVADA/trabalho/*` para `dados/tom/trabalho/` (o `segunda` e o `gravar` de um bloco
   interrompido dependem dele).
1. Passos 1 a 5 acima, com `--limite` no passo 1 quando a tarefa der o tamanho do bloco. Se o passo 1 não fizer nenhum lote, rode de novo com `--parlamentares todos`; se ainda assim
   não houver lote, tudo foi lido: pare e avise.
2. Agentes: lance até 6 por vez, todos na mesma mensagem e em primeiro plano, e espere o grupo terminar antes do
   seguinte. Confira cada arquivo com `conferir` antes de seguir.
3. Publique: commit só de `textos/tom/` (`NOITE.json` e `_metodo.json`, prefixo `data:`), pedido de revisão e, com os
   testes verdes, merge (squash); confira que a rotina publicada depois do merge terminou com sucesso. Guarde também
   na pasta privada: `textos/tom/NOITE.json` e `_metodo.json` em `PRIVADA/rotulos/`; `fila.json`, `fontes.json`,
   `leituras/` e `lotes/*.json` em `PRIVADA/trabalho/NOITE/`. Confira com `cmp` que a cópia ficou igual.
4. Base: o passo 6 precisa de `dados/base/discursos` e `dados/recortes`; sem eles, rode `python3 pipeline.py` antes.
   Grave a base em `PRIVADA/base` (com `--piloto PRIVADA/dados`).

## Leitor (troque NOITE, LOTE e PASTA)

> Você é um dos leitores do tom dos discursos. Trabalhe só na raiz do repositório. Não use git, não acesse a
> internet, não edite nenhum arquivo além do indicado.
> 1. Leia `ferramentas/tom/INSTRUCOES.md` inteiro.
> 2. Leia `dados/tom/trabalho/NOITE/lotes/LOTE.txt` inteiro, com a ferramenta Read, em partes (offset e limit) se ele
>    for longo. Cada discurso começa com uma linha "=== chave: ... ===". As linhas do texto foram quebradas a cada
>    150 caracteres: ao copiar um trecho que atravessa a quebra, junte as linhas com um espaço.
> 3. Para cada discurso, decida o rótulo pelas instruções e copie o trecho literal.
> 4. Grave `dados/tom/trabalho/NOITE/leituras/PASTA/LOTE.json` (lista na ordem do lote).
> 5. Rode `python3 -m ferramentas.tom.conferir dados/tom/trabalho/NOITE/leituras/PASTA/LOTE.json
>    dados/tom/trabalho/NOITE/lotes/LOTE.json` e corrija até passar.
> Não abra nenhum outro arquivo em `leituras/` nem `fontes.json`. Não mude `INSTRUCOES.md` nem `conferir.py`.
> No fim, responda só: o nome do arquivo, quantos discursos e quantos de cada rótulo.
