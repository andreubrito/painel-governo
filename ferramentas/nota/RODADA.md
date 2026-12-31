# Rodada da nota do dia

Toda manhã, depois da rotina das 6h07. Pedido do André em 30/12/2026: "Nota do dia vamos fazer logo". Roda dentro da assinatura dele, sem API.
O briefing vai ao site antes dela, na mesma rodada (`ferramentas/briefing/RODADA.md`); se ele falhar, a nota segue.
Não há commit nem pedido de revisão: a nota vai por argumento à rotina `nota.yml`, que confere de novo e publica.

A partir da raiz do repositório, na `main` atualizada. Quem conduz a rodada não lê os fatos nem as instruções: a leitura pesada fica nos dois agentes, que
abrem com poucas ferramentas (`.claude/agents/`) e somem no fim. Assim a conversa que se repete toda manhã não engorda.

1. **Escrever.** Agente `nota-redator`, com o pedido "Escreva a nota do dia. Raiz do repositório: <caminho>". Se a resposta começa com PARE, siga "Quando
   não dá" abaixo. Os fatos vêm do que a rotina guardou no GitHub: nenhum passo abre o site.
2. **Segunda leitura.** Agente `nota-leitor`, com o pedido "Confira o rascunho da nota do dia. Raiz do repositório: <caminho>". Não conte a ele o que o
   redator respondeu. Se reprovar, mande os motivos a um `nota-redator` novo e peça outra leitura a um `nota-leitor` novo. Reprovada pela segunda vez,
   peça ao redator para tirar a frase reprovada e faça a última leitura; se não sobrar frase, o dia fica sem nota.
3. **Publicar.** `python3 -m ferramentas.nota.publicar` confere tudo outra vez, envia, espera e confirma a publicação. Leva de 3 a 9 minutos. Com ESPERE,
   rode de novo; com FALHOU, leia o motivo e tente mais uma vez.

Os agentes são lidos quando a conversa abre. Se o `nota-redator` não existir nela, escreva a nota você mesmo, pelo arquivo `.claude/agents/nota-redator.md`.
Se faltar o `nota-leitor`, use um agente comum, modelo Sonnet, com o pedido "Siga o arquivo .claude/agents/nota-leitor.md" e a raiz do repositório.

## Quando não dá

- Os fatos ainda são de ontem: a rotina atrasou ou falhou. Marque uma nova tentativa para 40 minutos depois. Na terceira sem sucesso, pare.
- A nota de hoje já está no ar: não há o que fazer.
- A rotina não deixou nenhum fato: o dia fica sem nota.
- Sem nota, a capa abre com o quadro Hoje no lugar de sempre e não mostra a de ontem. Um dia sem nota é melhor que uma nota errada.
- Depois das 11h de Brasília, não publique: a nota é da manhã.
