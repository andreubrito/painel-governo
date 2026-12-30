# Dossiê de reunião sob demanda

Um dossiê de quatro páginas sobre um parlamentar, um município, um estado ou um ministério: duas de texto, escritas para quem vai receber ou visitar alguém, e duas de dados, que saem do próprio site (`/dossie`, com `&junto=1`). As fontes das duas partes ficam juntas, no fim. Sai um de cada vez, quando é pedido.

Há dois caminhos para o mesmo documento: pela página `/admin`, em que o pedido aciona uma tarefa do Claude (`TAREFA.md`), ou à mão, pelos passos abaixo. À mão, os dossiês ficam fora do repositório, em `PAINEL_DOSSIES` ou `/mnt/project-files/dossies`.

## Passos

1. **Reunir.** `node ferramentas/dossie/reunir.js "Nome"` (ou `"Cidade/UF"`, `AL`, `"Ministério da Saúde"`). Grava a pasta com `fatos.md`, `fatos.json` e `folha.html`. Se o nome servir a mais de um registro, mostra os códigos.
2. **Procurar o que mudou.** Duas ou três buscas na internet: a pessoa ou a cidade nos últimos 30 dias, e o assunto da reunião, se houver. Leia a notícia inteira com `node ferramentas/dossie/ler.js <endereço>`. O que for usado entra em `achados.json`, com o trecho literal: `[{ "c": "E1", "d": "2026-12-22", "v": "veículo", "t": "título", "u": "endereço", "tr": "trecho […] outro trecho" }]`.
3. **Escrever** `texto.md`, nas regras abaixo. `montar.js <pasta> --rascunho` confere os números na hora.
4. **Montar.** `node ferramentas/dossie/montar.js <pasta>`. Confere cada número e cada trecho, e gera o HTML de arquivo único e o PDF. Olhe os avisos e as páginas antes de entregar.

## O texto

Pouco texto, em letra grande. A primeira página tem de bastar a quem só lê uma. Seções, nesta ordem:

| Página | Seção | O que diz |
|---|---|---|
| 1 | `# Em resumo` | Dois parágrafos curtos: o que mudou agora, quem é, e os dois ou três dados que mais importam para a reunião |
| 1 | `# Para a conversa` | Até quatro assuntos, cada um com um título `##` e duas ou três frases: o que está em jogo e o dado. Se o pedido trouxe um assunto, ele vem primeiro |
| 2 | `# Quem é` (ou `# Quem governa e quem representa`) | Trajetória, base de votos, quem está ao lado |
| 2 | `# O que defende e como vota` (ou `# O dinheiro federal` e `# A cidade em comparação`) | O que o registro público mostra |
| 2 | `# Contatos com o governo` | Reuniões na agenda oficial, requerimentos e convocações. Só para parlamentar, e só se houver |
| 2 | `# O que falta saber` | Uma a três linhas com `-`: o que se procurou e não se achou. Sem número |

- De 2.200 a 2.500 caracteres ao todo; acima de 3.300, corte. Uma página cheia é defeito.
- Sem pergunta, nem sugerida. Sem aviso de como o texto foi escrito.
- Um número em destaque por assunto ou seção, entre `**`: o que a pessoa levaria de cabeça. No máximo dois.
- Cada frase com dado leva o código do fato, no fim: `[F3 F7]`, `[E1]`. Número que não está no fato citado reprova o documento.
- Só o que está nos fatos e nas notícias lidas. Conta nova, não: se o fato diz 17 emendas, escreva 17.
- Em cidade, o valor das emendas é o que vai à prefeitura; diga quando for outro total.
- Tom neutro. Não diz a posição do governo, não aconselha, não adjetiva a pessoa e não explica voto que a fonte não explica.
- Acusação, só com decisão ou peça oficial. Vida privada, pesquisa eleitoral e campanha não entram; resultado do TSE entra como contexto.
- O que só a imprensa diz aparece como dito por ela, com o nome do veículo ou de quem falou.
- Frase curta, português corrente, sigla explicada na primeira vez.

## Arquivos

`fatos.js` roda dentro da página do site e usa as funções das fichas, sem refazer conta. `site/js/dossie/texto.js` lê, confere e desenha o texto, na página `/admin` e na linha de comando; `site/estilo/dossie-texto.css` são as páginas de texto. `tarefa.js` é o que a tarefa do Claude usa para reunir os fatos, ler as notícias e entregar. Os testes estão em `testes/dossie_texto.js`, `testes/admin.js` e nos blocos `dossie` e `admin` de `testes/navegador.js`.
