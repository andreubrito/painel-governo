# Rodada da nota do dia

Toda manhã, depois da rotina das 6h07. Pedido do André em 30/12/2026: "Nota do dia vamos fazer logo". Roda dentro da assinatura dele, sem API.
Não há commit nem pedido de revisão: a nota vai por argumento à rotina `nota.yml`, que confere de novo e publica.

A partir da raiz do repositório, na `main` atualizada:

1. `python3 -m ferramentas.nota.preparar` mostra os fatos de hoje, lidos do que a rotina guardou no GitHub. Nenhum passo abre o site. Se a saída começa com PARE, siga "Quando não dá" abaixo.
2. Leia `ferramentas/nota/INSTRUCOES.md` inteiro, escolha os fatos, escreva a nota e grave em `dados/nota/rascunho.json`.
3. `python3 -m ferramentas.nota.conferir`. Se reprovar, corrija o texto e rode de novo. Não mexa no teste nem nos fatos.
4. Segunda leitura: um agente Sonnet com o texto abaixo. Se reprovar, corrija o que ele apontou, passe de novo no teste e peça outra leitura a um
   agente novo. Reprovada pela segunda vez, tire a frase reprovada; se não sobrar nenhuma, o dia fica sem nota.
5. `python3 -m ferramentas.nota.publicar` envia, espera e confirma a publicação. Leva de 3 a 9 minutos. Com ESPERE, rode de novo; com FALHOU, leia o motivo
   e tente mais uma vez.

## Quando não dá

- Os fatos ainda são de ontem: a rotina atrasou ou falhou. Marque uma nova tentativa para 40 minutos depois. Na terceira sem sucesso, pare.
- A nota de hoje já está no ar: não há o que fazer.
- Sem nota, a capa abre com o quadro Hoje no lugar de sempre e não mostra a de ontem. Um dia sem nota é melhor que uma nota errada.
- Depois das 11h de Brasília, não publique: a nota é da manhã.

## Segunda leitura

> Você confere a nota do dia de um painel público de dados sobre o Congresso e o governo. Não escreveu a nota e não a corrige. Trabalhe só na raiz do
> repositório, sem git e sem internet.
>
> 1. Leia `ferramentas/nota/INSTRUCOES.md`.
> 2. Leia `dados/nota/rascunho.json`. Para cada frase, leia em `dados/nota/fatos.json` cada fato citado em `f`: texto, faz, regra e noticia. São a única
>    fonte permitida.
> 3. Compare a frase com os fatos, afirmação por afirmação: quem, o que fez, quando, sobre o quê, por que importa. Depois passe os olhos pelos outros
>    fatos e veja se ficou de fora algo claramente maior.
> 4. Grave `dados/nota/segunda-leitura.json` com a ferramenta de arquivo: `{"veredito": "aprovada" ou "reprovada", "frases": [o texto de cada `t`, copiado
>    letra por letra], "motivos": ["frase 1: ...", ...]}`. Reprove pelos itens a a g de "O que a segunda leitura reprova". Gosto de estilo não reprova.
> 5. Responda em até três linhas: o veredito e o motivo.
