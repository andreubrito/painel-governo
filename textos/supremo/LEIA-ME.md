# O que o painel sabe do Supremo por conferência à mão

As decisões sobre normas federais vêm sozinhas da base de legislação do Senado (`coleta/supremo.py`). Dois assuntos não têm fonte aberta que uma máquina leia, e ficam aqui, com a fonte de cada linha.

## `prazos.json`: os prazos que o Supremo deu ao Congresso

Uma linha por ação em que o Supremo marcou prazo para o Congresso fazer uma lei que falta, ou refazer uma que ele manteve só por um tempo (a ADI 6.085). O artigo da Constituição, a data do julgamento e o endereço do texto vêm da coleta, pela `acao`.

| Campo | O que é |
|---|---|
| `meses`, `dias` ou `ate` | o prazo dado. A validação compara com o texto do acórdão e com a nota do Senado sobre ele |
| `desde` | o dia em que o prazo começou a correr, só quando a nota do Senado diz. Sem ele, conta-se do julgamento e a página mostra só o mês |
| `fonte_prazo` | notícia oficial, só quando o texto registrado pelo Senado não diz o prazo |
| `lei` | a lei que atendeu a decisão: norma, data e o projeto de que ela veio (`prop`, a chave da ficha) |
| `no_senado` | projetos do Senado sobre o assunto; a situação de cada um é lida a cada coleta |
| `no_site` | projetos que têm ficha no site; a situação vem da ficha |
| `nota` e `fonte` | o que aconteceu depois, com a notícia oficial |

`sem_prazo` lista as ações em que o Supremo reconheceu a falta de lei e não marcou prazo: servem para a validação não avisar à toa.

**Quando mexer:** a página `/dados` avisa quando a coleta traz uma ação por omissão (ADO), ou uma decisão com prazo para o legislador, que não está em nenhuma das duas listas, e reprova quando o texto ou a nota traz prazo diferente do anotado. Leia sempre a nota: a da ADO 27 diz o prazo, e o acórdão não. Conferir também quando um projeto da lista virar lei.

## `cadeiras.json`: os onze lugares do Supremo

Quantas cadeiras estão ocupadas, qual está vaga, desde quando, e de quem era a vaga de cada indicação. A votação de cada nome no Senado vem da coleta. Uma indicação aprovada depois de `conferido_em` ocupa a vaga sozinha; a saída de um ministro precisa ser anotada aqui, com a notícia.
