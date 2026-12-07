# Tom dos discursos

Um arquivo por bloco de leitura (`AAAA-MM-DD.json` ou `AAAA-MM-DD-HHMM.json`, a data e a hora de Brasília em que o
bloco começou), com o rótulo de cada discurso lido em relação ao governo federal, mais `_metodo.json` com a
concordância entre as leituras.

- `k`: chave do discurso no registro oficial da Câmara (`C<deputado>-<data e hora>`) ou do Senado.
- `pid`, `d`: parlamentar e data do discurso. O rótulo só vale se a data bate com a do registro oficial.
- `rotulo`: apoia, critica, misto, cita (cita o governo sem avaliar), nao_trata, sem_consenso (as duas leituras
  discordam; não entra em nenhuma conta) ou sem_texto (a Casa não publicou o texto).
- `trecho`: trecho literal do texto oficial que justifica o rótulo, conferido por programa; `alvo`: a quem o trecho
  se refere; `leituras`: quantas leituras o discurso teve; `lido_em`: data da leitura.

Os rótulos são lidos fora do site, por inteligência artificial, a partir do texto oficial, pelo método de
`ferramentas/tom/` (`INSTRUCOES.md`, `RODADA.md`, `conferir.py`). O site só conta os rótulos.

Ficam aqui, no repositório público, por decisão do André em 07/12/2026 (o tom vai ao site aberto). O texto integral
dos discursos, cada leitura e a base de dados continuam fora do git, na pasta privada do projeto.
