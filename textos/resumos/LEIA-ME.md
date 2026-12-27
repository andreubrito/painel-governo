# Resumos de proposições

Um arquivo por proposição (`<chave>.json`), escrito por IA a partir do texto oficial e conferido antes de ir ao ar.

- `dica`: até duas frases. Fica no lugar da ementa nas listas (votações, pauta, prazos, "O que se votou" e a página do parlamentar), no alto da ficha
  da proposição e quando o cursor para sobre o número dela (no celular, no botão "Resumo").
- `ficha`: até quatro frases, na ficha da proposição ("Em detalhe"), só quando diz mais que a `dica`.
- `fontes`, `texto_lido`, `fonte_lida_em`: de onde saiu o resumo e quando a fonte foi lida.
- `conferencia`: resultado do teste automático, da segunda leitura e da leitura humana.

Regras, teste e montagem: `ferramentas/resumos/` (`INSTRUCOES.md`, `conferir.py`, `montar.py`).
`scripts/montar_site.py` publica em `recortes/resumos/` só o que passou no teste e na segunda leitura. Com
`resumos.exige_leitura_humana: false` em `config/site.json`, isso basta (decisão do André em 04/12/2026, quando aprovou
em bloco os 1.669 primeiros e pediu os seguintes pelo mesmo método); com `true`, vai só o que tiver
`leitura_humana: "aprovado"`. Com `"reprovado"`, nunca vai. No site, cada resumo mostra só a fonte e a data, sem selo.
São textos editoriais, como o glossário; o dado coletado continua fora do git.
