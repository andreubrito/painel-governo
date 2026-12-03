# Resumos de proposições

Um arquivo por proposição (`<chave>.json`), escrito por IA a partir do texto oficial e conferido antes de ir ao ar.

- `dica`: até duas frases, mostradas quando o cursor para sobre a proposição (no celular, no botão "Resumo").
- `ficha`: até quatro frases, na ficha da proposição ("Em poucas palavras").
- `fontes`, `texto_lido`, `fonte_lida_em`: de onde saiu o resumo e quando a fonte foi lida.
- `conferencia`: resultado do teste automático, da segunda leitura e da leitura humana.

Regras, teste e montagem: `ferramentas/resumos/` (`INSTRUCOES.md`, `conferir.py`, `montar.py`).
Nenhum resumo com `leitura_humana: "pendente"` vai ao site. São textos editoriais, como o glossário;
o dado coletado continua fora do git.
