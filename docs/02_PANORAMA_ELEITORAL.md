# Panorama Eleitoral — o que é e como entra no projeto novo

O Panorama Eleitoral é o site de inteligência eleitoral de 2026. No projeto novo ele entra como **acervo**: continua no ar, não recebe novas páginas e empresta ao painel o login, alguns padrões e parte dos dados de contexto.

## O site em números (25/11/2026)

| Item | Valor |
|---|---|
| Repositório | `andreubrito/panorama-eleitoral`, privado, 985 commits, topo `3578d84` (22/11/2026) |
| Hospedagem | Projeto Vercel `plataforma`; www.panoramaeleitoral.com.br |
| Páginas | 17 arquivos HTML |
| Base de pesquisas | `data/latest.csv`, 88.004 linhas |
| Dados publicados | Pasta `data/`, 258 arquivos, 407 MB |
| Tamanho do clone | 611 MB num clone raso |
| Testes | 22 arquivos em `tests/`; 90 de 90 passando na auditoria de 12/11 |

## Páginas

| Página | O que mostra |
|---|---|
| `index.html` | Entrada, com os cartões das seções |
| `agregador.html` | Disputas estaduais: governador e Senado por UF |
| `presidente.html` | Disputa presidencial, nacional e por UF, 1º e 2º turno |
| `tendencia.html` | "Resultados": mapas, hemiciclos e resultado oficial |
| `inteligencia.html` | Entrada da camada Inteligência |
| `comparador.html` | Comparador 2022 × 2026 por perfil do eleitorado |
| `tendencias.html` | Google Trends (não confundir com `tendencia.html`) |
| `territorio.html` | Painel do Território; arquivo gerado, não se edita à mão |
| `modelo.html` | Modelo preditivo |
| `pesquisas-institutos.html` | Metadados e viés relativo dos institutos |
| `apuracao.html`, `apuracao_2turno.html` | Painéis de apuração do 1º e do 2º turno |
| `coalizoes.html`, `comissoes.html` | As duas ferramentas de governo (ver `03`) |
| `perfil.html` | Perfis dos candidatos; hoje `/perfil` redireciona para a entrada |
| `login.html`, `admin.html` | Acesso e administração |

## Como é feito

- **Frente.** HTML, CSS e JavaScript sem framework. Gráficos em ECharts 5.5.1. Tema claro e escuro por variáveis de CSS. Letras Manrope no corpo e Literata nos títulos.
- **Cores editoriais fixas.** Base `#c62828`, Oposição `#1565c0`, Independente `#f9a825`, Indefinido `#9e9e9e`.
- **Funções na Vercel.** `api/auth/*` (pedir link, verificar, sessão, sair), `api/log-view` (registro de acesso), `api/radar-noticias` (Gemini com busca), `api/admin/*` (disparar PDFs e dossiê pelo GitHub).
- **Proteção.** `middleware.js` confere a sessão antes de entregar qualquer página ou arquivo de dados; `auth.js` cuida do lado do navegador.
- **Dependências.** `@google/genai`, `googleapis`, `jsonwebtoken` e `resend`.
- **Dados.** Tudo o que o site lê está commitado em `data/`. Cada publicação é um commit de dados, e por isso o repositório é grande.

### O login

- O acesso é por link enviado ao e-mail. A sessão dura 7 dias, num cookie com JWT.
- A lista de quem pode entrar é uma planilha do Google com duas abas: a lista (`email`, `nome`, `acesso`, `origem`, `adicionado_em`, `adicionado_por`, `ativo`) e o registro de acessos. O campo `acesso` vale `admin` ou `viewer`.
- Incluir alguém na planilha não envia nada. A pessoa abre `/login`, digita o e-mail e pede o link.
- A resposta da tela é sempre a mesma, autorizada ou não. Para diagnosticar um link que não chegou, olhar os registros da Vercel ou o painel do Resend.
- Duas armadilhas: e-mails colados do WhatsApp ou do Word trazem caractere invisível na frente; AOL, Yahoo e Hotmail filtram o envio com frequência.
- Variáveis de ambiente na Vercel, só os nomes: `AUTH_JWT_SECRET`, `RESEND_API_KEY`, `EMAIL_FROM`, `ALLOWLIST_SHEET_ID`, `ALLOWLIST_SHEET_TAB`, `ACCESS_LOG_TAB`, `GOOGLE_SERVICE_ACCOUNT_EMAIL`, `GOOGLE_SERVICE_ACCOUNT_KEY`, `SITE_BASE_URL`, `GEMINI_API_KEY`, `GITHUB_PAT_ACTIONS`, `GITHUB_REPO`, `DRIVE_PDFS_FOLDER_ID`.
- A conta de serviço precisa ser Editora da planilha de acesso, porque o registro grava linhas nela.

### As pesquisas

- **Três fontes.** Planilha manual no Google Sheets; fluxo diário coletado na pasta de automação, que só entra com revisão humana (`status_auditoria = OK`); busca reversa e descoberta dos seis meses anteriores.
- **Precedência na fusão.** Manual, depois fluxo diário, depois retroativa, depois descoberta.
- **Nomes.** Institutos e candidatos passam por `_canon_nomes.py` e pelos dicionários `dic_institutos.csv` e `dic_candidatos.csv`.
- **Colunas de `latest.csv`.** `uf`, `cargo`, `instituto`, `data_inicio`, `data_fim`, `importante`, `classificacao`, `nome`, `porcentagem`, `cenario`, `partido`, `nome_limpo`, `integridade`, `soma_pct`, `campo200`, `porcentagem_norm`, `turno`, `tipo_cod`.

### As rotinas

| Rotina | Arquivo | Estado |
|---|---|---|
| Atualizar Dados do Site | `.github/workflows/atualizar-dados.yml` | Sob demanda |
| Gerar PDFs | `gerar-pdfs.yml` | Sob demanda; PDFs suspensos desde 23/11 |
| Gerar Dossiê Estadual | `gerar-dossie.yml` | Sob demanda |
| Coletar Google Trends | `coletar-trends.yml` | Desligada em 23/11 |
| Modelo preditivo | `modelo-presidente.yml` | Desligada em 23/11 |

Segredos das rotinas, só os nomes: `GOOGLE_CREDENTIALS_JSON`, `PESQUISAS_SHEET_ID`, `PLANILHAO_SHEET_ID`, `CONFIGS_FOLDER_ID`, `DRIVE_PDFS_FOLDER_ID`, `GEMINI_API_KEY`.

A regra das três cópias continua valendo no projeto antigo: os scripts se editam só em `scripts/` da pasta-mãe e são levados ao repositório por `sincronizar_site_ci.py` e `sincronizar_pdf_pipeline.py`. Com a pasta `plataforma/` fora da pasta-mãe desde 23/11, esses sincronizadores precisam de ajuste antes de voltar a rodar.

## O que o repositório não tem

O repositório não tem `CLAUDE.md` nem `README.md` na raiz. Uma thread que o abre não recebe regra nenhuma por ele. As regras que valem para o Panorama estão nas instruções do projeto novo e em `10_REGRAS_E_ARMADILHAS.md`; o texto completo está em `anexos/projeto_antigo/pasta_mae/CLAUDE_pasta_mae.md`.

## Roteiro de importação

**Papel no projeto novo:** acervo e doador de peças. Nenhuma página eleitoral migra.

1. **Ligar o repositório ao projeto como segundo repositório.** Ele serve para leitura. Em 25/11 foi clonado sem dificuldade a partir da nuvem, sinal de que o aplicativo do Claude no GitHub já o alcança.
2. **Copiar o login para o repositório novo.** As peças são `middleware.js`, `api/auth/*`, `api/_lib/jwt.js`, `allowlist.js`, `email.js`, `log.js`, `rate-limit.js`, `login.html`, `login.js`, `login.css` e `auth.js`. É cópia: o `auth.js` do Panorama é arquivo protegido e não se altera. No painel, o cookie, o remetente e os textos ganham nomes próprios.
3. **Criar a infraestrutura de acesso do painel.** Planilha de acesso nova, segredo de sessão novo e remetente de e-mail verificado. São tarefas do André (ver `07`).
4. **Aproveitar o que é contexto, e não análise eleitoral.** `fotos_politicos/` (fotos dos eleitos, do repositório público do TSE), `logos_partidos/` e o resultado oficial de 2026 por município, para a ficha do parlamentar. As páginas de pesquisa, modelo, comparador e apuração ficam onde estão.
5. **Reusar padrões, não arquivos.** A publicação que valida antes de enviar, o teste das páginas em navegador de 390 a 1.920 pixels e a data da fonte em cada bloco.
6. **Redirecionar quando o painel estiver no ar.** `/coalizoes` e `/comissoes` do Panorama passam a apontar para o endereço novo, com uma regra no `vercel.json`. É um commit no repositório antigo e depende de autorização do André.
7. **Manter congelado.** Não religar Trends nem modelo. Não gerar PDFs. Qualquer mudança no Panorama é exceção pedida pelo André.

### Cuidados ao tocar no repositório antigo

- Commits com autor `Andre Brito <andre.ubrito@gmail.com>`; outro e-mail bloqueia o deploy na Vercel.
- Nada de `force push` nem `reset --hard` na `main`.
- Depois de um envio, conferir o deploy: `gh api repos/andreubrito/panorama-eleitoral/commits/<sha>/status`.
- `latest.csv` tem fim de linha do Windows; a coluna `integridade` está defasada e não se usa.
- UF vem por extenso no CSV e por sigla nos JSON.
- `photos_map.js` é a fonte; `photos_map.json` não se regenera a partir dele.

## Onde ler mais

| Assunto | Arquivo |
|---|---|
| Mapa vivo, fluxos, páginas, dados e credenciais | `anexos/projeto_antigo/pasta_mae/CONTEXTO_pasta_mae.md` (seções 0, 3 a 7, 13 e 18) |
| Regras obrigatórias | `anexos/projeto_antigo/pasta_mae/CLAUDE_pasta_mae.md` |
| O que estava quebrado em 12/11 | `anexos/projeto_antigo/pasta_mae/documentos/AUDITORIA_PROJETO_2026-11-12.md` |
| Camada Inteligência | `anexos/projeto_antigo/pasta_mae/documentos/INTELIGENCIA.md` |
| Modelo preditivo | `anexos/projeto_antigo/pasta_mae/modelo_README.md` e as notas de metodologia |
| Resultados e apuração no site | `anexos/projeto_antigo/projeto_claude/claude_site_2turno_resultados_1t_2026.md` e `claude_painel_apuracao_2turno_2026.md` |
