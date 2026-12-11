# Resumos de proposições: instruções fixas

Valem para quem escreve (redator) e para quem confere (segunda leitura). São a primeira das cinco travas do plano de IA do painel; as outras são o teste automático (`conferir.py`), a segunda leitura, a leitura do André e a volta à ementa quando algo reprova.

## A fonte

Cada proposição tem um arquivo em `dados/resumos/fontes/<chave>.txt` com a ementa oficial, o apelido oficial do Senado (quando houver), a linha `TEXTO LIDO` e o começo do texto mais novo da proposição: o enviado à sanção ou à promulgação; senão, o último aprovado por uma Casa ou por uma comissão; senão, o texto inicial (só com o texto inicial entram também a ementa detalhada e as palavras-chave da Câmara). **Esse arquivo é a única fonte permitida.** Não use o que você sabe de fora, nem notícia, nem memória: se a fonte não diz, o resumo não diz.

Resuma o que o texto lido faz, como ele está: quando for um substitutivo ou um texto aprovado, descreva esse texto, não a versão original, e não diga que é substitutivo nem qual Casa aprovou (a tela já mostra qual texto foi lido). Quando a fonte trouxer `EMENDAS APROVADAS EM COMISSÃO`, `EMENDAS DO SENADO` ou `EMENDAS DA CÂMARA`, resuma o texto de cima com as emendas aplicadas: o que uma emenda tira não entra, o que ela muda vale como mudado. Se a ementa e o texto lido divergirem, vale o texto lido.

## O que escrever

Para cada proposição, dois textos em português do Brasil, em linguagem simples, para quem não é do Congresso:

- **`dica`**: uma ou duas frases, até 300 caracteres. Diz o que a proposição faz de concreto: o que cria, muda, autoriza, proíbe ou libera, e para quem. É o texto que abre quando o cursor para sobre a proposição.
- **`ficha`**: até quatro frases, até 700 caracteres. Repete o essencial da dica e acrescenta o que muda na prática, sempre com base no que o texto da proposição determina. Diga quem é afetado só quando o próprio texto disser; não deduza público, finalidade nem efeito ("afeta quem…", "busca proteger…", "protege…") a partir da justificação.

Comece pelo verbo ("Cria…", "Muda…", "Libera…", "Autoriza…"). Não repita a sigla nem o número da proposição: a tela já mostra. Troque jargão por palavra comum ("crédito extraordinário" → "acrescenta ao orçamento, como despesa urgente"; "altera a Lei nº X" → diga o que muda nela). Quando a fonte só diz "para os fins que especifica" e o inteiro teor mostra os fins, diga quais são.

## O que não pode

- **Nenhum número que não esteja na fonte.** Todo valor, data, percentual, prazo, quantidade e número de lei tem de aparecer na fonte. Pode escrever "R$ 11,012 bilhões" quando a fonte diz "R$ 11.012.000.000,00"; não pode somar, dividir, estimar nem arredondar: "R$ 685,92 milhões" para "R$ 685.921.344,00" é arredondamento e reprova. Quando a conversão não for exata, escreva o valor como está na fonte. Quantidade por extenso também é número: "três leis", "quatro ministérios" ou "dois parágrafos" só valem se a fonte diz "três", "quatro" ou "dois"; não conte itens, cite-os ou escreva sem a quantidade ("altera leis", "em favor dos ministérios").
- **Nenhum nome que não esteja na fonte**: órgão, programa, lei, pessoa, lugar.
- Situação, prazo, relator, votação, regime de urgência: não entram. Vêm dos dados do painel, não do resumo.
- Sem juízo de valor: nada de "importante", "histórico", "polêmico", "fundamental", "essencial", "positivo", "benéfico", "polêmica".
- Sem posição do governo, da oposição ou de partido; sem previsão ("deve ser aprovada", "promete", "espera-se").
- Sem argumento da justificação apresentado como fato: "o autor argumenta que…" só se for indispensável; o normal é descrever o que o texto faz. Finalidade, diagnóstico e público-alvo citados só na justificação ou na exposição de motivos não entram.
- Não generalize: se a regra vale para um órgão, um caso ou um prazo, diga isso; não estenda a todos.
- Sem pergunta, exclamação, "você" ou "nós".
- Sem comentário sobre a fonte ("a ementa diz", "o texto não estava legível", "o trecho lido"): quem lê o painel quer saber o que a proposição faz. Se a fonte só cobre parte do texto, resuma essa parte sem anunciar o corte.

Se a fonte não bastar para dizer o que a proposição faz (inteiro teor ausente e ementa genérica), escreva `"dica": null, "ficha": null` e explique em `"sem_base"`. A tela mostrará a ementa oficial.

## Formato do lote

Um arquivo JSON por lote, uma lista:

```json
[
  {"chave": "MPV-1403-2026",
   "dica": "Acrescenta R$ 11,012 bilhões ao orçamento, como despesa urgente, para o Ministério de Minas e Energia pagar, pela ANP, a subvenção ao óleo diesel rodoviário.",
   "ficha": "…"}
]
```

Depois de gravar, rode `python3 -m ferramentas.resumos.conferir <arquivo do lote>` e corrija tudo o que reprovar, até passar. O teste não aceita número, sigla ou nome próprio fora da fonte, palavra proibida nem texto longo demais.

## Segunda leitura

Quem confere lê, para cada proposição, a fonte e os dois textos, frase a frase, e responde:

- **aprovado**: cada afirmação tem apoio na fonte, nada distorce o efeito da proposição (cria × altera, autoriza × obriga, todos × alguns) e não há juízo de valor;
- **reprovado**: há afirmação sem apoio, efeito distorcido, finalidade ou público tirado da justificação, valor arredondado, comentário sobre a fonte ou opinião. O motivo diz qual frase e por quê.

Na dúvida, reprove. Resumo reprovado não vai ao ar: a tela mostra a ementa oficial.
