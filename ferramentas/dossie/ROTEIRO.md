# Dossiê de reunião sob demanda

Um dossiê de três páginas sobre um parlamentar, um município, um estado ou um ministério: duas de texto, escritas para quem vai receber ou visitar alguém, e a folha de dados do site (`/dossie`). Sai um de cada vez, quando é pedido. Os dossiês ficam fora do repositório, em `PAINEL_DOSSIES` ou `/mnt/project-files/dossies`.

## Passos

1. **Reunir.** `node ferramentas/dossie/reunir.js "Nome"` (ou `"Cidade/UF"`, `AL`, `"Ministério da Saúde"`). Grava a pasta com `fatos.md`, `fatos.json` e `folha.html`. Se o nome servir a mais de um registro, mostra os códigos.
2. **Procurar o que mudou.** Duas ou três buscas na internet: a pessoa ou a cidade nos últimos 30 dias, e o assunto da reunião, se houver. Leia a notícia inteira com `node ferramentas/dossie/ler.js <endereço>`. O que for usado entra em `achados.json`, com o trecho literal: `[{ "c": "E1", "d": "2026-12-22", "v": "veículo", "t": "título", "u": "endereço", "tr": "trecho […] outro trecho" }]`.
3. **Escrever** `texto.md`, nas regras abaixo. `montar.js <pasta> --rascunho` confere os números na hora.
4. **Montar.** `node ferramentas/dossie/montar.js <pasta>`. Confere cada número e cada trecho, e gera o HTML de arquivo único e o PDF. Olhe os avisos e as páginas antes de entregar.

## O texto

Seções, nesta ordem. A primeira página tem de bastar a quem só lê uma.

| Seção | O que diz |
|---|---|
| Em resumo | Quem é, o que mudou agora e os dois ou três dados que mais importam para a reunião |
| Para a conversa | Três ou quatro assuntos: por que agora, o dado e uma pergunta possível. Se o pedido trouxe um assunto, ele vem primeiro |
| Quem é (ou Quem governa e quem representa) | Trajetória, base de votos, quem está ao lado |
| O que defende e como vota (ou O dinheiro federal e A cidade em comparação) | O que o registro público mostra |
| Contatos com o governo | Reuniões na agenda oficial, requerimentos e convocações |
| O que falta saber | O que se procurou e não se achou. Sem número |

- Cada frase com dado leva o código do fato, no fim: `[F3 F7]`, `[E1]`. Número que não está no fato citado reprova o documento.
- Só o que está nos fatos e nas notícias lidas. Conta nova, não: se o fato diz 17 emendas, escreva 17.
- Tom neutro. Não diz a posição do governo, não aconselha, não adjetiva a pessoa e não explica voto que a fonte não explica.
- Acusação, só com decisão ou peça oficial. Vida privada, pesquisa eleitoral e campanha não entram; resultado do TSE entra como contexto.
- O que só a imprensa diz aparece como dito por ela, com o nome do veículo ou de quem falou.
- Frase curta, português corrente, sigla explicada na primeira vez. Cerca de 4.500 caracteres.

## Arquivos

`fatos.js` roda dentro da página do site e usa as funções das fichas, sem refazer conta. `texto.js` lê, confere e desenha, sem depender de arquivo nem de navegador. `texto.css` são as páginas de texto. Os testes estão em `testes/dossie_texto.js`.
