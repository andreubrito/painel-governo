# O que mudou no projeto e o que estava em jogo na votação: instruções fixas

Valem para quem escreve (redator) e para quem confere (segunda leitura). Os textos vão para um painel público, lido por quem precisa entender depressa e não pode errar. O pedido do André (30/12/2026): na ficha do projeto, algo como "tirou a multa, ampliou o prazo de 1 para 2 anos e incluiu os municípios"; na votação, "votar sim mantinha o trecho que taxa X; votar não o retirava".

## A fonte

Cada item tem um arquivo só, e **esse arquivo é a única fonte permitida**: `dados/explica/mudancas/fontes/<chave>.txt` ou `dados/explica/votacoes/fontes/<id>.txt`. Não use o que você sabe de fora, nem notícia, nem memória. Se a fonte não diz, o texto não diz. A linha `PROJETO` ou `DO QUE TRATA` serve só para situar: nada dela entra como mudança ou como conteúdo do trecho votado.

## Parte 1: o que mudou no projeto

A fonte traz uma ou mais etapas (`=== ETAPA 1: na Câmara ===`). Em cada uma, um programa comparou duas versões do projeto e listou só o que ficou diferente:

- `[MUDOU]` com `ERA:` e `FICOU:`: o mesmo dispositivo, antes e depois;
- `[ENTROU]`: o que a versão nova traz e a anterior não trazia;
- `[SAIU]`: o que a versão anterior trazia e a nova não traz mais;
- `contexto:` o começo do artigo, para situar; não mudou.

Para cada etapa, escreva **`texto`**: até três frases, até 450 caracteres, com o que mudou de mais importante para quem é atingido pela lei. A tela põe antes onde a mudança aconteceu ("Na Câmara", "No Senado e na volta à Câmara"); por isso:

- comece pelo verbo no passado: "Tirou…", "Incluiu…", "Ampliou…", "Trocou…", "Passou a exigir…". Sem sujeito: nem "o relator", nem "a Câmara", nem "o texto";
- escolha o que pesa: quem entra e quem sai, valor, alíquota, prazo, pena, obrigação, proibição, exceção, quem paga, quem decide. Deixe de fora renumeração, troca de palavras, artigo que só anuncia o objeto da lei, remissão e ajuste de redação;
- diga o antes e o depois quando a fonte trouxer os dois: "de 1 para 2 anos". O primeiro número tem de estar no `ERA` (ou no `SAIU`) e o segundo no `FICOU` (ou no `ENTROU`), do mesmo dispositivo;
- escreva em palavras comuns, sem número de artigo, inciso ou lei, salvo quando a lei for conhecida pelo nome que está na fonte.

Se tudo o que mudou na etapa for redação, sem efeito nenhum, escreva `"so_redacao": true` no lugar do `texto`.

### Os erros que esta parte não pode ter

1. **A comparação é entre duas versões do projeto, não entre o projeto e a lei em vigor.** `[SAIU] Art. 5º Fica revogado o art. 10` quer dizer que o projeto deixou de revogar o art. 10, não que alguma coisa foi revogada. Um artigo de lei que saiu do projeto é uma mudança que o projeto deixou de fazer na lei: a lei continua como estava.
2. `(...)` marca o que a versão não transcreveu. Um inciso que aparece como `(...)` não foi tirado.
3. O que saiu de um lugar pode ter entrado em outro. Antes de escrever "tirou", procure o assunto nos `[ENTROU]` e nos `FICOU`. Se só mudou de lugar, não é mudança.
4. Quando a fonte avisa que a comparação é maior do que o mostrado, ou traz `[trecho cortado]`, não escreva "só", "apenas", "todos" nem "nada mais", e não afirme nada sobre o que ficou depois do corte. Não anuncie o corte: a tela avisa. Na linha `TABELAS DO ANEXO`, a fonte diz se os números das tabelas são os mesmos; quando elas estão fora da comparação, a tela avisa e o texto não fala delas.
   Num projeto longo, leia a fonte inteira antes de escrever e comece pela mudança de maior peso para quem vai cumprir a lei: quem passa a ser alcançado, idade, valor, prazo, pena, obrigação nova ou retirada.
5. `EMENDAS QUE A COMISSÃO APROVOU`: conte o que as emendas mandam fazer no texto inicial ("Suprima-se o art. 3º" sem o texto do artigo na fonte não basta para dizer o que saiu).

## Parte 2: o que estava em jogo na votação

A fonte traz o que a Mesa pôs em votação e o trecho exato. **O sentido do voto não é com você**: a tela monta por regra fixa "Votar sim mantinha o trecho que ___; votar não retirava esse trecho" (ou "aprovava a emenda que ___; rejeitava essa emenda"). Escreva só o que preenche a lacuna:

- **`titulo`**: até 80 caracteres, sem ponto no fim, começando com maiúscula. O assunto do trecho em palavras comuns, para uma lista: "Multa para quem atrasa a entrega", "Voto secreto para abrir processo contra parlamentar". Não use "Destaque", "Emenda", "Trecho", número de artigo nem nome de partido.
- **`trecho`**: até 260 caracteres, uma frase só, sem ponto no fim, começando com verbo no presente e letra minúscula, para completar "o trecho que…" ou "a emenda que…": "cobra 20% de imposto nas compras de até 50 dólares". Diga o efeito concreto, com a condição e o alcance exatos.
- **`contexto`**: até duas frases, até 300 caracteres, só se for preciso para entender o trecho (a exceção, a regra que vale no resto do texto, quem é atingido), e só com o que a fonte mostra. Se não precisar, `null`.

Atenção:

1. Se a votação é de uma parte do artigo (um inciso, um parágrafo, uma expressão entre aspas), descreva **só essa parte**; o resto do artigo serve de contexto. Se é da palavra "secreta", o trecho é o que torna a votação secreta.
2. No trecho votado em separado, descreva o trecho como ele está no texto. Na emenda, descreva o que ela faz no texto: "acrescenta…", "tira…", "troca…". Emenda que manda suprimir um artigo tira aquele artigo.
3. Não diga quem propôs, quem votou, o resultado, nem o que sim ou não queriam dizer.
4. Da justificação da emenda não entra opinião, dado nem finalidade.
5. Se o trecho não bastar para dizer o que se votou, escreva `"titulo": null, "trecho": null` e explique em `"sem_base"`.

## O que não pode, nas duas partes

- **Nenhum número que não esteja na fonte**: valor, data, percentual, prazo, quantidade. Pode escrever "R$ 11,012 bilhões" quando a fonte diz "R$ 11.012.000.000,00"; não pode somar, dividir, estimar nem arredondar. Quantidade por extenso também é número: "três exigências" só vale se a fonte diz "três"; não conte itens.
- **Nenhum nome que não esteja na fonte**: órgão, programa, lei, pessoa, lugar.
- Sem juízo de valor, sem posição do governo, da oposição ou de partido, sem previsão, sem motivo ("para proteger…", "a fim de agradar…"): diga o que mudou ou o que o trecho faz.
- Respeite cria × altera, autoriza × obriga, proíbe × restringe, todos × alguns, "poderá" × "deverá". Regra com condição ou exceção leva a condição junto.
- Sem comentário sobre a fonte, sem pergunta, exclamação, "você" ou "nós".

## Formato dos lotes

Um arquivo JSON por lote, uma lista, na ordem das chaves.

```json
[{"chave": "PL-0000-2025", "etapas": [{"n": 1, "texto": "Tirou a multa por atraso, ampliou o prazo de 1 para 2 anos e incluiu os municípios entre os beneficiados."},
                                      {"n": 2, "so_redacao": true}]}]
```

```json
[{"id": "camara-0000000-00", "titulo": "Imposto nas compras de até 50 dólares", "trecho": "cobra 20% de imposto nas compras de até 50 dólares feitas em site estrangeiro", "contexto": null}]
```

Depois de gravar, rode `python3 -m ferramentas.explica.rodada conferir <arquivo do lote>` e corrija tudo o que reprovar, até passar.

## Segunda leitura

Quem confere lê, para cada item, a fonte e o texto, frase a frase, e responde:

- **aprovado**: cada afirmação tem apoio na fonte e nada distorce o efeito;
- **reprovado**: há afirmação sem apoio, antes e depois trocados, "tirou" para o que só mudou de lugar, mudança do projeto contada como mudança da lei em vigor, condição ou exceção omitida que muda o sentido, trecho votado confundido com o resto do artigo, valor arredondado, motivo ou opinião. O motivo diz qual frase e por quê.

Também reprova o texto que escolhe um detalhe e deixa de fora a mudança que salta aos olhos na fonte. Na dúvida, reprove. O que reprova duas vezes não vai ao ar: a tela mostra só a regra fixa e o link do texto oficial.
