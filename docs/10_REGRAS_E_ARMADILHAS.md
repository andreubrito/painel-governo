# Regras e armadilhas — o que já custou tempo

Lista por assunto do que vale como regra e do que já deu errado. A primeira parte é do repositório novo. A segunda só importa para quem tocar no Panorama ou na pasta-mãe. A terceira reúne as armadilhas.

## 1. Regras do repositório novo

O texto que vale está no `CLAUDE.md` da raiz do `painel-governo` e nas instruções do projeto. Em resumo:

- Só dado público; todo número com fonte e data; nada eleitoral; sem IA dentro do site nesta fase.
- Site estático sem framework, com ECharts 5.5.1; identidade do modelo A.
- Autor dos commits `Andre Brito <andre.ubrito@gmail.com>`; ramo próprio e pedido de revisão; nada de `force push` na `main`.
- Dado fora do git; validação antes de publicar; segredo nunca em arquivo nem em conversa.
- Endereço de serviço público não se escreve de memória: lê-se a documentação, testa-se e registra-se.
- Nada é dado como pronto sem o André ver funcionando.
- Ao encerrar uma frente, atualizar o `CONTEXTO.md` do repositório.

## 2. Regras do Panorama e da pasta-mãe

Valem só ali. O texto completo está em `anexos/projeto_antigo/pasta_mae/CLAUDE_pasta_mae.md`.

### Git e publicação

- Autor `Andre Brito <andre.ubrito@gmail.com>`. Outro e-mail bloqueia o deploy. A linha de coautoria do Claude no fim da mensagem não atrapalha: há commits de outubro com ela e deploy concluído.
- O projeto na Vercel se chama `plataforma`, não `panorama-eleitoral`.
- Depois de enviar, conferir o deploy: `gh api repos/andreubrito/panorama-eleitoral/commits/<sha>/status`.
- Há três repositórios: o do site (GitHub), o da pasta-mãe (local, sem remoto) e a pasta de automação, que não tem git.
- Git na pasta-mãe só pelo Mac. Pela máquina virtual do Claude, um `git status` deixa um `index.lock` que ela não consegue apagar.
- Não apagar trava de git sem confirmar que não há processo ativo.

### Arquivos protegidos

- No site: `auth.js`.
- Na pasta-mãe: `config_estilos.xlsx`, `df_pag.xlsx`, `cenarios.xlsx` e as credenciais da raiz.
- Na pasta de automação: `Pesquisas 2026.xlsx`, `institutos_metadados.xlsx` e `dados_auxiliares/`.

### Três cópias dos scripts

- Editar só em `scripts/` e `dados_auxiliares/` da pasta-mãe.
- `sincronizar_site_ci.py` leva ao repositório o que a rotina de dados usa; `sincronizar_pdf_pipeline.py` leva o que os PDFs usam; `modelo/publicar_modelo.py` leva o modelo.
- Desde 23/11 o site não está mais dentro da pasta-mãe e esses três precisam de ajuste antes de rodar.

### Organização da pasta

- Nunca criar `*.bak`. Commitar antes de alterar.
- Lixo vai para `_to_delete/`; histórico, para `_arquivo/`; entregas feitas, para `_arquivo/entregas/AAAA-MM/`.
- Documentos novos em `documentos/`; concluídos, em `_arquivo/docs_planejamento/`.
- Não mover planilhas da raiz nem renomear a pasta-mãe.

### Uma preferência eleitoral herdada

Em comparações com 2018, usar o 2º turno de 2018. Só interessa ao acervo.

## 3. Armadilhas

### Mac, OneDrive e a ponte com o Claude

| Armadilha | O que fazer |
|---|---|
| Arquivo só na nuvem do OneDrive não abre: "Resource deadlock avoided" na máquina virtual, tempo esgotado no Mac | Ler pelo Mac com o OneDrive aberto, o que força o download; marcar as pastas como "Sempre manter neste dispositivo" |
| Com o OneDrive fechado, cerca de 3 mil arquivos da pasta-mãe ficam ilegíveis | Não abrir o OneDrive por conta própria: ele sincroniza a conta inteira. Pedir ao André |
| O comando de shell do AppleScript corta em cerca de 30 segundos e falha se o último comando sair com erro | Tarefa longa em segundo plano, com registro num arquivo, e consulta depois |
| Arquivo gravado pelo aplicativo do Claude recebe o atributo de quarentena | Depois de gravar um `.command`, `.app` ou `.sh`: `xattr -d com.apple.quarantine "<arquivo>"` |
| O Python do Mac é o 3.9.6 | Scripts com sintaxe mais nova não rodam nele |
| Projeto dentro do OneDrive trava o git | O repositório novo e o clone do site ficam em `~/Projetos`, fora do OneDrive |

### Dados do Panorama

| Armadilha | O que fazer |
|---|---|
| `latest.csv` tem fim de linha do Windows | Remover `\r` antes de ler |
| A coluna `integridade` está defasada | Não usar |
| O mesmo político aparece com grafias diferentes | Normalizar (sem acento, em maiúsculas) antes de comparar |
| UF por extenso no CSV e por sigla nos JSON | Converter com a tabela do site |
| Uma data em número serial do Excel numa linha da planilha manual derruba os gráficos dos PDFs | Conferir as datas antes de gerar |
| `photos_map.js` e `photos_map.json` não são a mesma coisa | O `.js` é a fonte; não regenerar um pelo outro |
| `territorio.html` é gerado por outro projeto | Não editar à mão |
| `tendencia.html` e `tendencias.html` são páginas diferentes | Resultados e Google Trends |
| Um bug recorrente do fluxo de pesquisas somava o total publicado com as parcelas | Está descrito na memória do projeto antigo; conferir antes de mexer na coleta de pesquisas |

### Fontes públicas

| Armadilha | O que fazer |
|---|---|
| O servidor de arquivos do TSE bloqueia `curl` e `wget` | `curl_cffi` com `impersonate="chrome"` |
| O IBGE suprime células por sigilo | Tratar numerador e denominador juntos |
| O MDS usa código de município de 6 dígitos; o IBGE, de 7 | Converter na entrada |
| Transferegov e ObrasGov trocaram de API em 2026 | Usar os portais novos; o código do `painel-prefeitos` é anterior |
| O Senado tem serviços antigos e novos | Preferir os vigentes e registrar o que foi usado |
| A API do Portal da Transparência pede chave e limita requisições | Coleta paciente, com espera e retomada |
| A coleta em lote do CAUC não foi testada | Testar antes de prometer |
| O Google Trends não tem API oficial | Não depender dele no painel |
| A fonte muda de formato sem aviso | Validação de volume e de colunas antes de publicar |

### Login

| Armadilha | O que fazer |
|---|---|
| Incluir alguém na planilha não envia e-mail | A pessoa pede o link em `/login` |
| A tela responde igual para quem está e para quem não está na lista | Diagnóstico nos registros da Vercel e no painel do Resend |
| E-mail colado do WhatsApp ou do Word traz caractere invisível | Limpar antes de colar na planilha |
| AOL, Yahoo e Hotmail filtram o envio | Pedir que olhem o lixo eletrônico; em último caso, outro endereço |
| O registro de acesso grava na planilha | A conta de serviço precisa ser Editora |

### Vercel e GitHub

| Armadilha | O que fazer |
|---|---|
| Cada publicação de dados do Panorama é um commit, e o repositório já passa de 1 GB no GitHub | No painel, dado não entra no git |
| O plano gratuito da Vercel é voltado a projetos pessoais | Decidir o plano antes de abrir o piloto a mais gente |
| Repositório privado tem 2.000 minutos mensais de rotinas no plano gratuito do GitHub | Medir o consumo da rotina de 30 minutos; repositório público não consome a franquia |
| Um envio feito por rotina com o token padrão não dispara outra rotina | Encadear com o gatilho próprio para isso, como o modelo fazia |

### Claude e o projeto novo

Segundo a documentação de 25/11/2026, com o recurso em beta.

| Armadilha | O que fazer |
|---|---|
| As instruções do projeto têm limite de 16.000 caracteres | O detalhe fica em `docs/`, não nas instruções |
| Só o `CLAUDE.md` e a pasta `.claude/rules/` da raiz de cada repositório são carregados | Regra que vale para tudo fica na raiz |
| O ambiente de nuvem pode perder o que não foi enviado | Enviar o trabalho em andamento com frequência |
| A rede do ambiente tem lista de endereços permitidos | Testar as fontes na primeira thread e pedir a liberação ao André |
| Uma thread "concluída" pode não ter feito o trabalho certo | Revisar o pedido de revisão contra os critérios |
| Tarefas agendadas não aceitam frequência maior que de hora em hora | O que roda a cada 30 minutos fica no GitHub Actions |
| O projeto e as tarefas pertencem a uma conta só | O site não pode depender deles para se atualizar |
| Se a tela mostrar "Get started", pede para atualizar ou arquivar os projetos antigos | Guardar este pacote antes |

### Processo

- Código reescrito por outra sessão ou por subagente é sempre comparado com o original.
- Contar elementos na página não prova que estão visíveis nem no lugar certo. Conferir a posição.
- Ao mudar um componente, seguir a cadeia inteira: clique, função, módulo.
- Pensar nas dependências: mudar um arquivo pode exigir mudar outro que o usa.
- O que não foi conferido é dito como não conferido.
