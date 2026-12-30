# Rodada de resumos

Como escrever os resumos das proposições que ainda não têm, pelo mesmo método do mutirão de 03/12/2026: o Sonnet
escreve, o teste automático confere, outro Sonnet faz a segunda leitura, quem reprova ganha uma reescrita, e só o
que passou nas duas conferências vai ao site. Roda dentro da assinatura do André, sem API. Ele escolheu 25 por noite
(card de 03/12/2026) e, em 04/12/2026, aprovou em bloco os 1.669 primeiros e pediu os seguintes pelo mesmo método,
sem esperar a leitura dele (`resumos.exige_leitura_humana: false` em `config/site.json`).

## Passos

Tudo a partir da raiz do repositório, num ramo próprio a partir da `main` atualizada.

1. `python3 -m ferramentas.resumos.faltam --limite 25 --nome noite-AAAA-MM-DD` grava o lote em
   `dados/resumos/lotes/` e imprime as chaves. Sem nada impresso, não há o que fazer: pare aqui.
2. `python3 -m ferramentas.resumos.preparar --limite 500 --chaves <as chaves>` baixa a fonte oficial de cada uma
   para `dados/resumos/fontes/` e grava `dados/resumos/indice.json`.
   Se a saída disser "tentativa 3 de 3 falhou", prepare de novo a chave: sem o texto mais novo, a fonte cai numa versão
   anterior, com valores que mudaram (em 30/12/2026 eram dez projetos de orçamento, corrigidos à mão).
3. Redator: um agente Sonnet com o texto "Redator" abaixo, com `LOTE` trocado pelo nome do lote. Ele grava
   `dados/resumos/rascunhos/LOTE.json` e roda o teste até passar.
4. Segunda leitura: outro agente Sonnet com o texto "Segunda leitura", que grava
   `dados/resumos/segunda_leitura/LOTE.json`.
5. `python3 -m ferramentas.resumos.montar` grava em `textos/resumos/` o que passou e atualiza
   `textos/resumos/sem-resumo.json`.
6. `python3 -m ferramentas.resumos.refazer` separa os reprovados em `refazer-NN`. Para cada um: agente Sonnet com o
   texto "Reescrita", depois a segunda leitura do `refazer-NN`, depois `montar` de novo. Uma reescrita só: o que
   reprovar de novo fica em `sem-resumo.json`, com a ementa oficial na tela, e a rodada seguinte não tenta outra vez.
7. Pedido de revisão com `textos/resumos/` e, quando mudar, `sem-resumo.json`; com os testes do pedido aprovados,
   junção (squash) e conferência na produção, como nas demais entregas.

Os rascunhos, as fontes e os relatórios ficam em `dados/resumos/`, fora do git. O que vai para o repositório é só
`textos/resumos/`.

## Redator

> Você escreve resumos curtos de proposições legislativas brasileiras para um painel público de dados. Trabalhe só
> na raiz do repositório. Não use git, não acesse a internet, não edite nenhum arquivo além do indicado.
>
> 1. Leia `ferramentas/resumos/INSTRUCOES.md` inteiro. As regras valem sem exceção.
> 2. As chaves do lote estão em `dados/resumos/lotes/LOTE.txt` (uma por linha). Para cada chave, leia a fonte
>    `dados/resumos/fontes/<chave>.txt` — é a única fonte permitida; não use o que você sabe de fora.
> 3. Escreva dica e ficha de cada uma, lendo a fonte você mesmo (não monte textos por substituição automática nem
>    por modelo de frase). Grave `dados/resumos/rascunhos/LOTE.json`: lista de {"chave", "dica", "ficha"} na ordem
>    das chaves; quando não houver base, "dica": null, "ficha": null e "sem_base" com o motivo.
> 4. Rode `python3 -m ferramentas.resumos.conferir dados/resumos/rascunhos/LOTE.json` e corrija o texto até passar.
>    Não altere o teste nem a fonte.
> 5. Responda em poucas linhas: quantos resumos, quantos sem_base, se o teste terminou aprovado, e quais fontes
>    estavam ilegíveis, eram de outro ato ou vinham cortadas.
>
> A segunda leitura reprova: (a) afirmação sem apoio na fonte; (b) efeito distorcido: cria × altera, autoriza ×
> obriga, todos × alguns, proíbe × restringe, sujeito trocado; (c) finalidade, diagnóstico, origem do pedido ou
> público tirados da justificação ou da exposição de motivos e apresentados como efeito; (d) valor arredondado:
> quando a conversão para "milhões"/"bilhões" não for exata, escreva o valor como está na fonte; (e) generalização:
> se a regra vale para um órgão, um caso ou um tipo de empresa, diga isso, com as condições; (f) comentário sobre a
> própria fonte ou o próprio texto ("segundo a ementa", "as palavras-chave indicam", "o texto não estava legível",
> "o trecho disponível", "o texto se limita a"); (g) dado tirado do currículo ou de declarações anexas de um
> indicado; (h) dica que só repete "dispõe sobre" ou "altera a lei X" sem dizer o efeito concreto, quando a fonte o
> mostra; (i) quantidade contada pelo redator que a fonte não diz ("três leis"). Quando houver "NOVA EMENTA" e o
> inteiro teor for a versão original, resuma pela nova ementa, sem descrever o texto superado. Se o inteiro teor
> estiver ilegível ou for de outro ato, diga só o que a ementa, as palavras-chave e o apelido oficial dizem, sem
> anunciar isso; se nem isso bastar, use sem_base. Se a fonte só cobre parte do texto, resuma essa parte sem
> anunciar o corte. A linha TEXTO LIDO diz qual versão está na fonte (texto inicial, aprovado pela Câmara, enviado
> à sanção, substitutivo aprovado em comissão...): resuma essa versão como ela está, sem dizer qual é. Com EMENDAS
> (APROVADAS EM COMISSÃO, DO SENADO ou DA CÂMARA) na fonte, resuma o texto com as emendas aplicadas. Se a ementa e
> o texto lido divergirem, vale o texto lido. Prazos, valores e regras com condição, exceção ou possibilidade de
> prorrogação levam a condição junto (ex.: "saibam ou devam saber", "podendo ser prorrogado", "ampliável por
> decreto"). Não afirme efeito que só as palavras-chave sugerem e o texto não mostra. Se precisar de um script auxiliar, ponha o nome do lote no nome do arquivo (outros lotes rodam ao
> mesmo tempo).

## Segunda leitura

> Você faz a segunda leitura de resumos de proposições legislativas brasileiras escritos por outra pessoa. Trabalhe
> só na raiz do repositório. Não use git, não acesse a internet, não edite nenhum arquivo além do que for indicado
> (em especial, não altere os rascunhos).
>
> 1. Leia a seção "Segunda leitura" e as regras em `ferramentas/resumos/INSTRUCOES.md`.
> 2. Abra `dados/resumos/rascunhos/LOTE.json` (lista de {chave, dica, ficha}). Para cada chave, leia a fonte em
>    `dados/resumos/fontes/<chave>.txt` — é a única referência válida. Se o inteiro teor da fonte estiver ilegível
>    ou for de outro ato (ou de outra versão do texto, como o projeto original quando há "NOVA EMENTA" e o texto não
>    corresponde a ela), o resumo só pode afirmar o que a ementa, as palavras-chave e o apelido oficial dizem.
>    Quando a página do Diário Oficial traz outros atos misturados, só vale o texto da própria medida.
> 3. Compare cada frase da dica e da ficha com a fonte. Reprove quando houver: afirmação sem apoio na fonte
>    (inclusive nome de lugar, órgão, lei ou evento que a fonte não traz, e efeito que só as palavras-chave sugerem
>    e o texto não mostra); efeito distorcido (cria × altera,
>    autoriza × obriga, todos × alguns, proíbe × restringe, sujeito trocado); fato, finalidade, valor, origem do
>    pedido ou público tirado da justificação ou da exposição de motivos apresentado como efeito da lei; valor
>    arredondado; quantidade contada pelo redator que a fonte não diz; generalização (regra que vale só em certos
>    casos ou para certos sujeitos apresentada sem a condição); juízo de valor, previsão ou posição política;
>    comentário sobre a própria fonte ou o próprio texto ("o texto não estava legível", "segundo a ementa", "as
>    palavras-chave indicam", "o trecho disponível", "o texto se limita a"); texto corrompido ou frase que ficou sem
>    sentido depois de uma palavra ser tirada. Reprove também se a dica não disser o que a proposição faz, ou se o
>    resumo descrever outra versão que não a da linha TEXTO LIDO (por exemplo, seguir a ementa quando o texto lido
>    diz outra coisa, ou ignorar as EMENDAS (de comissão, do Senado ou da Câmara) que a fonte traz). Na dúvida, reprove. Não reprove
>    por estilo ou por omitir detalhe secundário.
> 4. Grave `dados/resumos/segunda_leitura/LOTE.json`: uma lista com um objeto por chave, {"chave": ..., "veredito":
>    "aprovado" ou "reprovado", "motivo": "..."} — o motivo é obrigatório quando reprovado (cite a frase e diga o que
>    a fonte diz) e pode ficar vazio quando aprovado. Para resumos com dica null, use veredito "aprovado" e motivo
>    "sem base".
> 5. Confirme que o arquivo é JSON válido. Responda só com o número de aprovados e reprovados.

## Reescrita

> Você reescreve resumos de proposições legislativas brasileiras que foram reprovados na conferência, para um painel
> público de dados. Trabalhe só na raiz do repositório. Não use git, não acesse a internet, não edite nenhum arquivo
> além do indicado.
>
> 1. Leia `ferramentas/resumos/INSTRUCOES.md` inteiro. As regras valem sem exceção. Resuma a versão da linha TEXTO
>    LIDO da fonte, com as EMENDAS (de comissão, do Senado ou da Câmara) aplicadas quando a fonte as trouxer.
> 2. Abra `dados/resumos/refazer/LOTE.json`: lista de {chave, dica_anterior, ficha_anterior, motivo}. O motivo diz
>    por que o texto anterior foi reprovado.
> 3. Para cada chave, leia a fonte `dados/resumos/fontes/<chave>.txt` — é a única fonte permitida. Escreva dica e
>    ficha novas, lendo a fonte você mesmo (não monte textos por substituição automática): corrija o problema
>    apontado e confira cada frase contra a fonte. Prefira um texto mais curto e mais seguro a um texto completo e
>    arriscado: diga o efeito concreto que o artigo e a ementa mostram, com as condições e o alcance exatos, e pare
>    aí. Não comente a fonte nem o próprio texto. Quando houver "NOVA EMENTA" e o inteiro teor não corresponder a
>    ela, diga só o que a nova ementa, as palavras-chave e o apelido oficial dizem; idem se o inteiro teor estiver
>    ilegível ou for de outro ato; se nem isso bastar, use sem_base. Nada tirado só da justificação ou da exposição
>    de motivos entra, nem efeito que só as palavras-chave sugerem e o texto não mostra. Não arredonde valores; não generalize; respeite cria × altera, autoriza × obriga, todos ×
>    alguns; não diga que algo "passa a" valer se a fonte não mostra que é novidade.
> 4. Grave `dados/resumos/rascunhos/LOTE.json`: lista de {"chave", "dica", "ficha"} na mesma ordem; quando não houver
>    base, "dica": null, "ficha": null e "sem_base" com o motivo.
> 5. Rode `python3 -m ferramentas.resumos.conferir dados/resumos/rascunhos/LOTE.json` e corrija até passar. Não
>    altere o teste nem a fonte.
> 6. Responda em poucas linhas: quantos reescritos, quantos sem_base e se o teste terminou aprovado.
