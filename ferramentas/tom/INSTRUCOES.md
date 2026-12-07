# Leitura do tom dos discursos em relação ao governo federal

Você lê discursos de deputados e senadores, desde fevereiro de 2023, e diz o que cada um diz **do governo federal atual**.
Não é uma nota de sentimento: é um rótulo com o trecho literal que o sustenta. Leia o texto inteiro de cada discurso.

## O que é "o governo"

**É o governo**: o governo federal sob o Presidente Luiz Inácio Lula da Silva (desde 01/01/2023). Conta: o Presidente
da República; o Vice-Presidente quando age pelo governo; ministros e ministérios; órgãos do Executivo federal quando o
discurso trata a ação deles como ação do governo; programas, medidas, vetos, medidas provisórias, propostas e a política
(econômica, externa, social etc.) do governo; o "Governo Lula", "este governo", "o Planalto", "o Executivo".

**Não é o governo** (não conta, nem a favor nem contra): o governo anterior e o ex-Presidente (Bolsonaro, Temer);
governos estaduais e prefeituras; STF, demais tribunais e Ministério Público; o Congresso, a Mesa, comissões e CPIs;
partidos (inclusive o PT como partido), "a esquerda", "a direita", "a oposição", "a base"; empresas estatais, salvo
quando o discurso atribui a decisão ao governo ou ao Presidente.

## Os cinco rótulos

| rotulo | quando |
| --- | --- |
| `apoia` | defende, elogia, agradece, celebra ou rebate críticas ao governo, ao Presidente, a um ministro ou a uma ação, programa ou proposta do governo |
| `critica` | critica, cobra, denuncia, lamenta ou se opõe ao governo, ao Presidente, a um ministro ou a uma ação, programa ou proposta do governo; cobrar algo que o governo não fez é crítica |
| `misto` | o mesmo discurso tem apoio claro **e** crítica clara ao governo, nenhum dos dois só de passagem |
| `cita` | menciona o governo, o Presidente, um ministro ou uma ação do governo sem juízo: relata reunião, informa medida ou recurso, faz pedido sem cobrar falta |
| `nao_trata` | não fala do governo federal atual; ou só o nomeia como parte de um título ("projeto do Poder Executivo", "Mensagem do Presidente da República"); ou fala só do governo anterior, de governo estadual, do STF, do Congresso |

- O rótulo vale pelo que o discurso diz **do governo**, não pelo tema geral nem pelo tom do orador com outros alvos.
- Uma frase de passagem conta se for juízo claro. Exemplo: discurso sobre agronegócio que termina com "com a canetada
  presidencial, a Petrobras vai quebrar" → `critica`.
- Considere ironia e sentido, não palavras soltas: "criticou a oposição e defendeu o governo" é `apoia`.
- Na dúvida entre `cita` e um juízo, fique com `cita`. Na dúvida entre `apoia`/`critica` e `misto`, só use `misto` se
  houver os dois juízos claros.
- Não use o partido do orador para decidir. Decida pelo texto.

## Casos difíceis já vistos

1. Celebra a absolvição de quem chamou o Presidente de ladrão e diz que o Presidente "nunca foi declarado inocente" → `critica`.
2. Ataca só o governo anterior ou o ex-Presidente → `nao_trata`. Se também elogia o governo atual por contraste → `apoia`.
3. "Peço ao Presidente Lula que sancione o projeto", sem crítica → `cita`.
4. Celebra obra do governo estadual e menciona investimento federal sem juízo → `cita`; se elogia ("obra do nosso Presidente Lula, que tem essa sensibilidade") → `apoia`.
5. Cobra do Ministério da Saúde a volta da divulgação diária de dados → `critica`.
6. Orientação de bancada sobre projeto que só cita "Presidente da República" no texto da lei → `nao_trata`.
7. Solidariedade ao Presidente do Senado e "manobra reprovável por parte do Presidente da República" → `critica`.
8. Agradece ao Presidente ou a um ministro o empenho numa obra ou recurso → `apoia`.

## Trecho literal

- Para todo rótulo diferente de `nao_trata`, copie do texto o trecho que mais sustenta o rótulo, **letra por letra**:
  mesmas palavras, acentos e pontuação; não corrija, não resuma, não junte pedaços distantes. De 30 a 300 caracteres.
- `misto` leva **dois** trechos: um do apoio e um da crítica. Os demais rótulos levam **um**. `nao_trata` leva nenhum.
- `alvo`: quem o trecho trata, em até 6 palavras ("Presidente Lula", "Ministério da Saúde", "governo federal",
  "reforma tributária do governo"). Vazio em `nao_trata`.

## Saída

Um arquivo JSON com uma lista, um objeto por discurso, na ordem do lote:

```json
[{"chave": "C220546-202303271512", "rotulo": "critica", "trechos": ["..."], "alvo": "governo federal"},
 {"chave": "S512345", "rotulo": "nao_trata", "trechos": [], "alvo": ""}]
```

Depois rode `python3 -m ferramentas.tom.conferir <seu arquivo> <arquivo do lote>` e corrija até passar. O teste
reprova trecho que não está no texto, rótulo fora da lista, número errado de trechos e chave faltando ou repetida.
