# Resumos de proposições

Um arquivo por proposição (`<chave>.json`), escrito por IA a partir do texto oficial e conferido antes de ir ao ar.

- `dica`: até duas frases, mostradas quando o cursor para sobre a proposição (no celular, no botão "Resumo").
- `ficha`: até quatro frases, na ficha da proposição ("Em poucas palavras").
- `fontes`, `texto_lido`, `fonte_lida_em`: de onde saiu o resumo e quando a fonte foi lida.
- `conferencia`: resultado do teste automático, da segunda leitura e da leitura humana.

Regras, teste e montagem: `ferramentas/resumos/` (`INSTRUCOES.md`, `conferir.py`, `montar.py`).
`scripts/montar_site.py` publica em `recortes/resumos/` só o que passou no teste e na segunda leitura. Resumo com
`leitura_humana: "pendente"` só vai ao site enquanto `resumos.em_revisao` for `true` em `config/site.json`, com o selo
"em revisão" (decisão do André em 04/12/2026, para ler direto no site); com `"reprovado"`, nunca vai. São textos editoriais, como o glossário;
o dado coletado continua fora do git.
