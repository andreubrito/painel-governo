# Pacote de transição — do Panorama Eleitoral ao painel de governo

**Data:** 25/11/2026 · **Origem:** projeto do Claude "aglutinador_pesquisas - cópia 3" · **Destino:** projeto novo do Claude (tipo com coordenador, em beta) e repositório `andreubrito/painel-governo`

Este pacote reúne o quadro completo do que existe na pasta e nos projetos ligados a ela, a avaliação do painel da SRI, o registro da sessão que o produziu e o brief do primeiro protótipo.

**Nota de 30/11/2026.** Antes de o repositório ficar público, a avaliação da SRI (`06`), o registro da sessão que a produziu (`09`), o resumo dela em `anexos/` e o documento dos repositórios de prefeitos (`05`, que descreve o acesso a um sistema no ar) saíram do repositório. Ficam só nos Arquivos do projeto, em `pacote_transicao_2026-11-25/`, com a cópia integral do pacote. Foi escrito para ser lido por uma IA que começa do zero e por você, André, na hora de montar o projeto novo.

## Em uma página

- **O que se quer construir.** Um site novo, separado do Panorama Eleitoral, que sirva de fonte de pesquisa e de dados para a Secretaria de Relações Institucionais, só com dados públicos.
- **O primeiro protótipo.** Fundação e Congresso: site no modelo A, tela Hoje, busca e fichas, os dois simuladores migrados e os primeiros módulos do Congresso com dados reais. O detalhe está em `07_BRIEF_DO_PROTOTIPO.md`.
- **O que já existe e entra.** Os simuladores de governo (copiados para o repositório novo), o Panorama Eleitoral (como acervo), o Território e os estudos, e os dois repositórios de prefeitos. Cada um tem roteiro de importação próprio.
- **O que vale por enquanto, sem decisão final.** Piloto pessoal nas suas contas do GitHub e da Vercel; nome provisório; conteúdo eleitoral só no Panorama; rotinas automáticas ligadas só no repositório novo. As quatro premissas estão marcadas como provisórias em todos os documentos.
- **O que roda sozinho hoje.** Nada do projeto. Os dois agendamentos do site foram desligados em 23/11/2026 e isso foi conferido de novo em 25/11.

## Ordem de leitura para a IA

1. As instruções do projeto (o texto de `08_INSTRUCOES_DO_PROJETO.md`, já colado no projeto).
2. Este arquivo.
3. `07_BRIEF_DO_PROTOTIPO.md`: o que construir e como saber que ficou pronto.
4. `10_REGRAS_E_ARMADILHAS.md`: o que já custou tempo e não deve se repetir.
5. `01_QUADRO_GERAL.md` e `03_FERRAMENTAS_DE_GOVERNO.md`.
6. `06_PAINEL_SRI_AVALIACAO.md`, para o desenho completo do painel.
7. `02` e `04` quando o assunto aparecer. `05` (repositórios de prefeitos) e `09` (registro) estão só nos Arquivos do projeto.

## O que há no pacote

| Arquivo | Conteúdo |
|---|---|
| `00_LEIA-ME.md` | Este índice e o passo a passo para criar o projeto novo |
| `01_QUADRO_GERAL.md` | Mapa de tudo: pastas, repositórios, sites no ar, contas, o que roda e o que está parado |
| `02_PANORAMA_ELEITORAL.md` | O site eleitoral: páginas, dados, login, rotinas, e como ele entra no projeto novo como acervo |
| `03_FERRAMENTAS_DE_GOVERNO.md` | Simulador de coalizões e Comissões e blocos: como funcionam e como migrar |
| `04_TERRITORIO_E_ESTUDOS.md` | O painel do Território e os estudos de `analises/`: o que são e o que se reaproveita |
| `05_REPOSITORIOS_DE_PREFEITOS.md` | `painel-prefeitos` e `contato-prefeitos`: o que têm e como servem ao eixo da Federação (só nos Arquivos do projeto) |
| `06_PAINEL_SRI_AVALIACAO.md` | A avaliação de 24/11 na íntegra e o papel da IA e do Claude |
| `07_BRIEF_DO_PROTOTIPO.md` | Escopo, telas, fontes, arquitetura, critérios de aceite e plano de trabalho do protótipo |
| `08_INSTRUCOES_DO_PROJETO.md` | Texto pronto para colar nas instruções do projeto, configurações e primeira mensagem |
| `09_LOG_DA_SESSAO.md` | Registro da sessão de 24 e 25/11: pedidos, respostas, verificações e decisões |
| `10_REGRAS_E_ARMADILHAS.md` | Regras herdadas e armadilhas conhecidas, por assunto |
| `12_PROTOCOLO_PREFEITOS.md` | Protocolo da base de prefeitos em exercício: regras, grau de prova, medida do erro e o que falta para abrir (22/12/2026) |
| `raiz_do_repo/` | Os quatro arquivos que foram para a raiz do repositório novo (`CLAUDE.md`, `README.md`, `CONTEXTO.md` e `.gitignore`) |
| `anexos/ferramentas_de_governo/` | Nove notas sobre os simuladores, a identidade visual e a avaliação da SRI |
| `anexos/projeto_antigo/` | `CONTEXTO.md` e `CLAUDE.md` da pasta, notas de `documentos/`, LEIA-ME dos estudos e 18 documentos do projeto antigo do Claude |

## Onde cada coisa fica

| Lugar | O que recebe | Por quê |
|---|---|---|
| Repositório `andreubrito/painel-governo` | `docs/` com os arquivos `00` a `10` e `anexos/ferramentas_de_governo/`; `importados/simuladores_governo_2027/` com o pacote dos simuladores | É o que toda thread da nuvem enxerga ao começar |
| Arquivos do projeto novo (Library) | O pacote inteiro, com `anexos/projeto_antigo/` | O acervo eleitoral fica disponível para consulta sem entrar no repositório do painel |
| Pasta-mãe, em `documentos/handoff_projeto_novo_2026-11-25/` | Cópia do pacote inteiro | É de onde você envia a pasta ao projeto novo; depois vai para `_arquivo/entregas/2026-11/` |

A separação segue a premissa provisória de manter o conteúdo eleitoral só no Panorama. Se você preferir tudo no repositório, basta copiar `anexos/projeto_antigo/` para `docs/anexos/`.

## Passo a passo para criar o projeto novo

O que segue vem da documentação do Claude lida em 25/11/2026 (`code.claude.com/docs/en/claude-projects`). O recurso está em beta e a tela pode ter mudado; onde houver diferença, vale a tela.

1. **Guardar o projeto antigo antes de qualquer coisa.** A documentação diz que, se o botão mostrar "Get started" em vez de "New project", é preciso antes atualizar ou arquivar os projetos antigos que a tela listar. Este pacote traz cópia dos 23 documentos do projeto antigo, mas não traz a memória inteira dele (ver "O que ficou de fora").
2. **Criar o projeto.** Campos: nome, objetivo em uma linha e contexto. Sugestões de nome e objetivo estão em `08_INSTRUCOES_DO_PROJETO.md`.
3. **Colar as instruções.** O bloco de `08_INSTRUCOES_DO_PROJETO.md` cabe no limite de 16.000 caracteres.
4. **Ligar o repositório.** Adicionar `andreubrito/painel-governo`. O aplicativo do Claude no GitHub precisa alcançar o repositório. Se ele estiver instalado para todos os repositórios da conta, não há o que fazer; se estiver por seleção, incluir o novo em GitHub > Settings > Applications > Claude > Configure.
5. **Ligar os outros repositórios, se quiser.** `panorama-eleitoral`, `painel-prefeitos` e `contato-prefeitos` são da mesma conta, condição que a documentação impõe depois que o projeto tem o primeiro repositório. Sugestão: entrar com o `panorama-eleitoral` já no início, porque o login vem dele.
6. **Enviar os arquivos.** Na Library, enviar a pasta `documentos/handoff_projeto_novo_2026-11-25/`. Ela tem menos de 100 arquivos e nenhum acima de 30 MB, dentro dos limites descritos.
7. **Conferir modelos.** Em Project settings > General. A sugestão está em `08`.
8. **Conferir a rede do ambiente de nuvem.** As threads precisam alcançar as APIs do Congresso. A lista de endereços está em `07_BRIEF_DO_PROTOTIPO.md`.
9. **Mandar a primeira mensagem ao coordenador.** O texto está em `08`.

## Premissas provisórias

| Premissa | Vale até | Quem decide |
|---|---|---|
| Piloto pessoal: repositório na conta `andreubrito` e site na sua equipe da Vercel | Haver dono institucional | André |
| Nome provisório "Painel de Governo"; repositório `painel-governo` | Nome e domínio definidos | André |
| Conteúdo eleitoral fica só no Panorama | Decisão em contrário | André |
| Rotinas automáticas só no repositório novo; nada é religado no Panorama | Decisão em contrário | André |

## O que ficou de fora ou não foi inspecionado

- **Dez arquivos de texto só na nuvem do OneDrive.** O OneDrive não respondeu em 25/11 e não foi aberto. Faltam, de `documentos/`: `ANALISE_modelo_preditivo_chances_vitoria_20260904.md`, `CONFIGURAR_BOTAO_ADMIN.md`, `MODELO_PREDITIVO_GOVERNADORES_20260904.md`, `MODELO_PREDITIVO_PRESIDENTE_20260904.md`, `VIES_PRESIDENCIAL_2026-09-14.md` e `plano_mei_por_zona_2026.md`. De `analises/`: os LEIA-ME de `abstencao_brancos_nulos_1t_2026`, `abstencao_voto_local_2022_2026`, `dentro_das_cidades` e `nordeste_lula_municipios`. Todos são do acervo eleitoral.
- **Pasta de automação da coleta de pesquisas.** Vista só pelos nomes dos arquivos e pelo começo do `AGENTS.md`. Não foi verificado se alguma automação do Codex continua agendada.
- **Projeto do Território (`~/Downloads/dados_eleitorais_tse`).** Visto pelos nomes das pastas e pelo começo do `README.md`.
- **`~/panorama_tmp` e a pasta `[backup]`.** Não abertos.
- **Bancos e serviços dos repositórios de prefeitos.** O estado do banco Postgres do `painel-prefeitos` e do armazenamento do `contato-prefeitos` não foi verificado.
- **Valores de segredos.** Nenhum foi lido. Os documentos citam só os nomes das variáveis.
- **Memória do projeto antigo.** Entraram as três preferências de trabalho e duas notas técnicas (acesso ao site e Território), resumidas em `10_REGRAS_E_ARMADILHAS.md`. As demais notas de memória ficam no projeto antigo.
