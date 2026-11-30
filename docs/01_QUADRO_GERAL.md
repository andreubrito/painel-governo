# Quadro geral — tudo o que existe em 25/11/2026

O projeto "aglutinador" começou como um agregador de pesquisas eleitorais e virou um conjunto de sites, rotinas e estudos. Este documento lista cada parte, onde ela mora, em que estado está e se roda sozinha. Os detalhes de cada bloco estão nos documentos `02` a `05` (o `05` fica só nos Arquivos do projeto).

## Resumo

- **No ar e parado:** o site Panorama Eleitoral, com 17 páginas, congelado nos dados de 22/11/2026.
- **No ar e de governo:** o Simulador de coalizões e a página Comissões e blocos, hoje hospedados dentro do Panorama.
- **No ar e antigos:** `painel-prefeitos` e `contato-prefeitos`, sem commit desde abril e março de 2026.
- **Fora do ar, no Mac:** a pasta-mãe com scripts, estudos e arquivo (5,4 GB), a pasta de coleta de pesquisas e o projeto do Território (4,9 GB).
- **Agendado:** nada. Cinco rotinas existem no GitHub, duas com agendamento, ambas desligadas.

## Mapa das partes

| Parte | O que é | Onde mora | Estado em 25/11/2026 |
|---|---|---|---|
| Panorama Eleitoral (site) | Pesquisas, disputa presidencial e estaduais, resultados, apuração, modelo, inteligência | Repositório `andreubrito/panorama-eleitoral`; projeto Vercel `plataforma`; www.panoramaeleitoral.com.br | No ar; último deploy de produção em 22/11 |
| Rotinas de dados do site | Baixar planilhas, fundir fontes, gerar os arquivos do site e publicar | `scripts/` da pasta-mãe (local) e cópia em `scripts/` do repositório (nuvem) | Local parcialmente quebrado desde a reorganização; nuvem sob demanda |
| Coleta de pesquisas | Registro diário das pesquisas, com revisão humana antes de entrar no site | Pasta irmã `aglutinador_pesquisas - automação` (Codex), sem git | Sem registro de uso depois do 2º turno; agendamento do Codex não verificado |
| PDFs e dossiês | Cadernos, relatório por UF, dossiê estadual, relatório do Senado | `scripts/` da pasta-mãe; espelho `pdf_pipeline/` no repositório | Suspensos por decisão de 23/11; rotinas na nuvem só sob demanda |
| Modelo preditivo | Chances de vitória para presidente, governadores e Senado (v0.9.2) | `modelo/` na pasta-mãe; espelho `modelo_pipeline/` no repositório | Rotina diária desligada em 23/11; página congelada |
| Google Trends | Interesse de busca por candidato | `coletar_trends.py`; página `tendencias.html` | Rotina diária desligada em 23/11; página congelada |
| Camada Inteligência | Comparador 2022 × 2026, painel do Território, metadados e viés de institutos | Páginas do site e `analises/comparativo_segmentos_2022x2026/` | No ar, sem atualização |
| Apuração do 1º e do 2º turno | Painéis com o resultado oficial do TSE | `apuracao_1turno_2026/`, `apuracao_2turno_2026/`; páginas `/apuracao` e `/apuracao-2turno` | Concluídos |
| Simulador de coalizões | Ministérios por partido e apoio esperado na Câmara e no Senado | `coalizoes/` na pasta-mãe; página `/coalizoes`; pacote de 23/11 | No ar desde 13/11 no modelo A |
| Comissões e blocos | Vagas de cada bancada nas comissões, conforme os blocos | `coalizoes/`; página `/comissoes` | No ar desde 19/11 |
| Estudos | 21 estudos sobre o voto de 2026, por município, zona e local de votação | `analises/` na pasta-mãe (3,2 GB) | Entregues; git da pasta não os versiona |
| Território | Base de cinco eleições por seção, com Censo e contexto municipal, e painel com mapa | `~/Downloads/dados_eleitorais_tse` (fora do OneDrive, sem git) | Última rodada completa em 01/09; atualizado com 2026 em outubro |
| Painel de prefeitos | Emendas, transferências, obras, PAC e eleição por município | Repositório `andreubrito/painel-prefeitos`; painel-prefeitos.vercel.app | No ar; último deploy em 17/04/2026 |
| Contatos de prefeitos | Consulta e exportação de contatos dos prefeitos eleitos em 2024 | Repositório `andreubrito/contato-prefeitos`; contato-prefeitos.vercel.app | No ar; último deploy em 27/03/2026 |
| Painel de governo (novo) | O site que este pacote prepara | Repositório `andreubrito/painel-governo` | Criado em 25/11 com a documentação e os simuladores |

## O que roda sozinho

Nada. O estado abaixo foi conferido em 25/11/2026, no GitHub, na Vercel e na lista de tarefas agendadas do Claude.

| Onde | Rotina | Gatilho | Estado |
|---|---|---|---|
| GitHub, `panorama-eleitoral` | Coletar Google Trends (`coletar-trends.yml`) | Diário, 06h15 de Brasília, e manual | Desligada à mão em 23/11 |
| GitHub, `panorama-eleitoral` | Modelo preditivo (`modelo-presidente.yml`) | Diário, 07h45; a cada mudança da base; depois de "Atualizar Dados"; manual | Desligada à mão em 23/11 |
| GitHub, `panorama-eleitoral` | Atualizar Dados do Site (`atualizar-dados.yml`) | Botão na planilha do Google e manual | Ativa, só roda quando acionada |
| GitHub, `panorama-eleitoral` | Gerar PDFs (`gerar-pdfs.yml`) | Cartão do `/admin` e manual | Ativa, só roda quando acionada |
| GitHub, `panorama-eleitoral` | Gerar Dossiê Estadual (`gerar-dossie.yml`) | Cartão do `/admin` | Ativa, só roda quando acionada |
| Vercel, `plataforma` | Nenhum agendamento no `vercel.json` | — | — |
| Claude | Monitor de pesquisas do 2º turno, A e B, e a tarefa que os desligava | Rodaram em 24/10 | As três desligadas |
| Mac | Nenhum crontab nem LaunchAgent do projeto (registro de 23/11 no `CONTEXTO.md`) | — | Não reconferido em 25/11 |

As últimas execuções automáticas foram em 22/11: Trends às 14h14 (commit `5f183c2`) e modelo às 15h04 (commit `3578d84`, o topo do repositório). Para religar uma rotina: `gh workflow enable <arquivo> -R andreubrito/panorama-eleitoral`. A premissa atual é não religar.

Há ainda o que responde a quem visita o site: as funções de login, o registro de acesso e o radar de notícias, que chama o Gemini quando a página é aberta.

## Onde cada coisa mora no Mac

```
~/Library/CloudStorage/OneDrive-Pessoal/02 - Trabalho/SRI/
├── aglutinador_pesquisas - cópia 3/        pasta-mãe (git local, sem remoto)
├── aglutinador_pesquisas - automação/      coleta de pesquisas (Codex), sem git
└── aglutinador_pesquisas - cópia 3 [backup]/   cópia de junho, não aberta
~/Projetos/panorama-eleitoral/              clone do site, fora do OneDrive desde 23/11
~/Projetos/painel-governo/                  clone do repositório novo
~/Downloads/dados_eleitorais_tse/           projeto do Território
~/panorama_tmp/                             clones antigos de publicação (8,3 GB)
```

Na mesma pasta `SRI/` há outras pastas vistas só pelo nome, entre elas `codex-painel-prefeitos`, `Novo PAC`, `MCMV_2025`, `dados_tse` e `consulta_cand_2026`.

### A pasta-mãe por dentro

| Pasta | Arquivos | Tamanho | Conteúdo |
|---|---|---|---|
| `analises/` | 2.989 | 3,2 GB | Os 21 estudos e suas entregas em PDF |
| `_arquivo/` | 1.718 | 1,3 GB | Histórico: entregas antigas, versões anteriores, checkout antigo do site |
| `apuracao_1turno_2026/` | 642 | 512 MB | Pipeline e saídas da apuração do 1º turno; brutos em `dados_brutos.zip` |
| `apuracao_2turno_2026/` | 35 | 192 MB | Idem para o 2º turno |
| `dados_auxiliares/` | 9 | 77 MB | Base tabulada das pesquisas, dicionários de nomes, votação de 2022 |
| `coalizoes/` | 170 | 46 MB | Pipeline, dados e páginas dos dois simuladores |
| `resultados_2022/` | 232 | 36 MB | Gráficos históricos por UF |
| `modelo/` | 116 | 33 MB | Modelo preditivo |
| `scripts/` | 91 | 3 MB | 57 scripts das rotinas do site, dos PDFs e do dossiê |
| `documentos/` | 19 | 1 MB | Notas e planos ativos |

Na raiz ficam o `CLAUDE.md`, o `CONTEXTO.md` (2.340 linhas), oito lançadores de duplo clique, oito planilhas, o pacote `simuladores_governo_2027_pacote.zip` e dois arquivos de credenciais fora do git (`panorama-eleitoral-*.json` e `rclone.conf`).

## Repositórios no GitHub (conta `andreubrito`)

| Repositório | Visibilidade | Último envio | Papel |
|---|---|---|---|
| `painel-governo` | Privado | 25/11/2026 | O painel novo |
| `panorama-eleitoral` | Privado | 22/11/2026 | Site eleitoral; 985 commits; topo `3578d84` |
| `painel-prefeitos` | Privado | 17/04/2026 | Painel municipal; topo `939efbc` |
| `contato-prefeitos` | Privado | 27/03/2026 | Sistema de contatos; topo `e029d3d` |

Fora do escopo, só para o mapa: `df-saude`, `elections2024br`, `relatorio_semanal`, `Analise_Dados_UFPE_aub`, `nacionalization`, `blog.Andre`, `political_parties` e `onde_recebemos_mais_votos-`.

## Projetos na Vercel (equipe "andreubrito's projects")

| Projeto | Endereços | Observação |
|---|---|---|
| `plataforma` | www.panoramaeleitoral.com.br, panoramaeleitoral.com.br (redireciona), plataforma-three-omega.vercel.app | Criado em 08/02/2026. O `CLAUDE.md` da pasta fala em três projetos ligados ao repositório; em 25/11 a Vercel listava só este |
| `painel-prefeitos` | painel-prefeitos.vercel.app | Sem domínio próprio |
| `contato-prefeitos` | contato-prefeitos.vercel.app | Sem domínio próprio |
| `df-saude`, `dashboard` | — | Fora do escopo |

## Contas e serviços

Só os nomes. Valores e chaves ficam nos cofres de cada serviço e na §18 do `CONTEXTO.md` original.

| Serviço | Para quê |
|---|---|
| GitHub, conta `andreubrito` | Código, rotinas e segredos das rotinas |
| Vercel, equipe pessoal | Hospedagem, funções e variáveis de ambiente |
| Google Cloud, projeto `panorama-eleitoral` | Conta de serviço que lê as planilhas e escreve o registro de acesso |
| Google Sheets e Drive | Planilhas de pesquisas, lista de acesso, pastas de PDFs e de configuração; botão "Atualizar Site" em Apps Script |
| Resend | Envio do link de acesso, pelo remetente do domínio do Panorama |
| Gemini | Radar de notícias do site |
| Postgres gerenciado e Upstash | Banco do `painel-prefeitos` e armazenamento do `contato-prefeitos` |

## Linha do tempo

| Data | Marco |
|---|---|
| Nov/2025 | Documento "Projeto - aglutinador de pesquisas" |
| 08/02/2026 | Projeto `plataforma` criado na Vercel |
| Fev a abr/2026 | `contato-prefeitos` e `painel-prefeitos` |
| 18/08/2026 | Primeira reorganização da pasta |
| 03 a 05/09/2026 | Camada Inteligência e modelo preditivo |
| 04/10/2026 | 1º turno; pipeline de apuração |
| 25/10/2026 | 2º turno; monitor de pesquisas na véspera |
| 09/11/2026 | Simulador de coalizões |
| 12/11/2026 | Auditoria geral do projeto |
| 13/11/2026 | Identidade do modelo A no simulador |
| 19/11/2026 | Comissões e blocos |
| 23/11/2026 | Reorganização da pasta (Etapa 1), site fora do OneDrive, agendamentos desligados, pacote dos simuladores |
| 24/11/2026 | Avaliação do painel da SRI |
| 25/11/2026 | Este pacote e o repositório `painel-governo` |

## Pendências conhecidas do projeto antigo

Nenhuma bloqueia o painel novo. Estão aqui para que ninguém as redescubra.

- **Etapa 2 da reorganização.** Os scripts da raiz que procuram `plataforma/` dentro da pasta-mãe pararam de achar o site: `atualizar_site.py`, `sincronizar_site_ci.py`, `sincronizar_pdf_pipeline.py`, `modelo/publicar_modelo.py`, `modelo/gerar_paginas.py` e os lançadores do site e do Trends.
- **Arquivos só na nuvem.** Cerca de 3 mil arquivos da pasta-mãe não estão baixados no Mac. Em 25/11 o OneDrive não respondia.
- **Erros na base publicada.** A auditoria de 12/11 achou em `latest.csv` três percentuais acima de 100, 19 linhas com data de início depois do fim, quatro linhas com frase no lugar do nome e 21 duplicatas exatas. A correção é nas planilhas da pasta de automação; não há registro de que foi feita.
- **Espelho dos PDFs atrás da raiz.** Apontado na mesma auditoria.
- **Git da pasta-mãe.** Funciona, mas boa parte de `analises/` nunca foi versionada. Último commit antes deste pacote: `2dfb941`, de 23/11.
- **`CONTEXTO.md` e `CLAUDE.md`.** Descrevem em parte o projeto de setembro; a §0 do `CONTEXTO.md` virou diário. Em conflito, vale a nota mais recente.
- **Fora da pasta.** `~/panorama_tmp` (8,3 GB) e a pasta `[backup]` (401 MB) aguardam decisão.
