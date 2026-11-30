# Brief do protótipo — Fundação e Congresso

**Escolha do André em 25/11/2026:** o primeiro protótipo é "Fundação + Congresso": site novo no modelo A, tela Hoje, busca e fichas, os dois simuladores migrados e os primeiros módulos do Congresso com dados reais.

## Em uma página

- **Para quem.** A equipe que acompanha o Congresso na SRI. O teste é uma pessoa dessa equipe usar o site numa semana real de trabalho.
- **O que é "pronto".** O André definiu em 13/11: protótipo é completo e pronto para uso real, não uma demonstração parcial. Tudo o que aparece na tela funciona, com dado verdadeiro e datado.
- **O que entrega.** Login, tela Hoje, busca, fichas de parlamentar, partido e proposição, cinco módulos do Congresso, os dois simuladores e a página de saúde dos dados, atualizados por rotina.
- **Calendário.** O Congresso entra em recesso em 23 de dezembro e a nova legislatura toma posse em 1º de fevereiro de 2027. O protótipo será construído com pouca atividade legislativa: as telas precisam funcionar com a legislatura que termina e com a pauta vazia.
- **Limite.** Só dado público. A posição do governo sobre cada proposição, a lista de prioridades e o mapa de apoio são internos e não entram.

## Premissas provisórias

Valem até o André decidir de outro modo e aparecem marcadas no site e no código.

| Premissa | Efeito no protótipo |
|---|---|
| Piloto pessoal nas contas do André | Repositório `andreubrito/painel-governo`; projeto na equipe pessoal da Vercel |
| Nome provisório | "Painel de Governo" no título, com o selo "Versão de teste"; nome e marca num único arquivo de configuração |
| Conteúdo eleitoral só no Panorama | Nenhuma página de pesquisa, modelo ou análise eleitoral; resultado oficial do TSE entra só como contexto de ficha |
| Rotinas automáticas só no repositório novo | As rotinas do painel podem ser agendadas; nada é religado no Panorama |

## O que entra

### Fundação

| Item | Entrega |
|---|---|
| Esqueleto do site | Páginas estáticas no modelo A, menu, rodapé com fontes, de 390 a 1.920 pixels de largura |
| Login | Link por e-mail, lista de acesso em planilha nova, registro de acessos; copiado do Panorama |
| Chaves | Tabelas mestras de parlamentar, partido, órgão legislativo, proposição e legislatura |
| Busca | Um campo só, por nome de parlamentar, sigla de partido, comissão e número de proposição |
| Fichas | Parlamentar, partido e proposição, ligadas entre si |
| Simuladores | `/coalizoes` e `/comissoes` funcionando no site novo, com os arquivos únicos gerados |
| Saúde dos dados | Para cada fonte: última coleta, volume, situação e falhas |
| Fontes e método | Página com as fontes, as definições e um glossário |
| Rotina | Coleta, validação e publicação automáticas; testes a cada pedido de revisão |

### Congresso, na ordem de prioridade

| # | Módulo | O que mostra |
|---|---|---|
| 1 | Bancadas e blocos | Composição das duas Casas por partido e bloco, líderes, comissões e seus membros; a bancada eleita para 2027 ao lado da atual |
| 2 | Votações e governismo | Votações nominais com placar, orientação do governo, voto por partido e por parlamentar, ausências; série histórica |
| 3 | Proposições do Executivo | PL, PLP, PEC, MPV e PLN de autoria do Poder Executivo: fase, relator, última movimentação, dias parada |
| 4 | Agenda e pauta | Plenários e comissões na semana, com os itens do Executivo marcados |
| 5 | MPs, vetos e prazos | Medidas provisórias em vigor com contagem regressiva, vetos pendentes e matérias com prazo |

Se faltar tempo, entrega-se nessa ordem. Um módulo só entra no ar quando passa nos critérios de aceite.

### A tela Hoje

- **Desde ontem.** Movimentações nas proposições do Executivo, votações nominais realizadas, mudanças de bancada, MPs editadas e vetos novos.
- **Hoje e na semana.** Pauta dos plenários e das comissões e prazos que vencem em sete dias.
- **Dados.** Fontes atrasadas e falhas de coleta.
- **Sem atividade.** Estado vazio que diz o que não há e mostra o próximo evento conhecido. É o caso do recesso.

### A ficha do parlamentar

Identificação, partido, UF e situação; histórico de partidos e de mandatos; comissões e cargos; taxa de voto com o governo e as últimas votações; proposições de autoria; ligações para as páginas oficiais. Emendas e municípios ficam para as ondas seguintes.

## O que fica de fora

Orçamento e emendas, Federação, Diário Oficial, agendas de autoridades, notícias, textos gerados por IA no site, e-mail diário, consulta livre no navegador, tema escuro, contatos de qualquer pessoa e todo conteúdo eleitoral. Dentro do Congresso, ficam para depois: requerimentos de informação, indicações de autoridades e frentes parlamentares.

## Telas e endereços

| Endereço | Tela |
|---|---|
| `/` | Hoje |
| `/busca?q=` | Resultado da busca |
| `/congresso/bancadas` | Bancadas, blocos e comissões |
| `/congresso/votacoes` | Lista de votações; `?id=` abre uma votação |
| `/congresso/proposicoes` | Carteira do Executivo |
| `/congresso/pauta` | Agenda da semana; `?semana=` abre outra semana |
| `/congresso/prazos` | MPs, vetos e prazos |
| `/parlamentar?id=` | Ficha do parlamentar |
| `/partido?sigla=` | Ficha do partido |
| `/proposicao?id=` | Ficha da proposição |
| `/coalizoes`, `/comissoes` | Simuladores |
| `/dados` | Saúde dos dados |
| `/sobre` | Fontes, método e glossário |
| `/login` | Acesso |

Regras de tela, vindas da avaliação: tudo é link; fonte e data em cada bloco; filtros na URL, para que um link enviado por WhatsApp abra a mesma visão; toda tabela exporta CSV; linguagem do Congresso, sem nome de tabela; listas pessoais no navegador, com exportar e importar.

## Dados

### Fontes

| Fonte | Base | Uso no protótipo |
|---|---|---|
| Câmara, API | `https://dadosabertos.camara.leg.br/api/v2` | Deputados, partidos, blocos, órgãos e membros, eventos e pauta, proposições, tramitações, votações, votos e orientações |
| Câmara, arquivos completos | `https://dadosabertos.camara.leg.br/arquivos/{conjunto}/{formato}/{conjunto}-{ano}.{formato}` | Carga anual de votações, votos, orientações e proposições; é o caminho que o simulador já usa |
| Senado, API | `https://legis.senado.leg.br/dadosabertos` | Senadores, comissões, matérias, votações e agenda |
| Congresso | Catálogo em `https://www12.senado.leg.br/dados-abertos` | Medidas provisórias, vetos e seus resultados, sessões conjuntas |
| TSE | `https://resultados.tse.jus.br/oficial/ele2026/...` | Eleitos de 2026, para a composição de 2027; já está no pacote dos simuladores |

Documentação: `https://dadosabertos.camara.leg.br/swagger/api.html` para a Câmara e o catálogo acima para o Senado e o Congresso.

Quatro avisos sobre as fontes:

- **Conferir cada serviço antes de depender dele.** Nenhum endereço de serviço deve ser escrito de memória. A thread de coleta lê a documentação, testa e registra o que usou.
- **O Senado tem serviços antigos e novos.** Preferir os que a documentação dá como vigentes e anotar os que estiverem marcados para sair.
- **A orientação do governo vem pronta na Câmara.** No Senado, conferir o que o serviço de votações entrega; se faltar, é preciso um critério, e o que o simulador usa está em `anexos/ferramentas_de_governo/SIMULADOR_COALIZOES_2026-11-09.md`.
- **A série de votações já existe.** O pacote traz as votações da Câmara desde 1991 e as do Senado, consolidadas em `coalizoes/dados/proc/`. O painel parte delas e acrescenta a coleta diária.

Teste de rede feito na nuvem em 25/11/2026: a API da Câmara e a do Senado responderam com sucesso. O ambiente do projeto novo pode ter outra configuração; a primeira thread repete o teste.

### Chaves

| Tabela | Chave | Observação |
|---|---|---|
| Parlamentar | `camara-<id>` ou `senado-<código>` | Quem passou pelas duas Casas tem duas entradas ligadas |
| Partido | Sigla vigente | Com histórico de fusões e mudanças de nome; o pacote traz a classificação em `dados/ref/` |
| Órgão legislativo | Identificador da Casa | Plenários, comissões e Mesa |
| Proposição | Identificador próprio do painel | Liga o identificador da Câmara ao do Senado; em geral, tipo, número e ano coincidem nas duas Casas desde 2019, com exceções a tratar |
| Legislatura | Número | 57ª até 31/01/2027; 58ª a partir de 01/02/2027 |

### Validação

A publicação só acontece se a coleta passar. Regras mínimas:

- **Contagens.** 513 deputados e 81 senadores em exercício; todos os partidos com representação presentes.
- **Volume.** Nenhuma tabela encolhe mais de 20% de um dia para o outro sem explicação.
- **Formato.** Colunas esperadas presentes; identificadores únicos; nenhuma data no futuro.
- **Ligações.** Todo voto aponta para um parlamentar e uma votação conhecidos.
- **Falha isolada.** Uma fonte que cai não derruba as outras; o site mantém o dado anterior dela e mostra a data.

## Arquitetura

É a da avaliação de 24/11/2026 (seção "Como construir", só nos Arquivos do projeto), reduzida ao que o protótipo precisa.

```
fontes públicas
   └─ coletores em Python, um por fonte          coleta/
        └─ arquivos colunares (Parquet)          dados/base/      fora do git
             └─ tratamento e chaves (DuckDB)     tratamento/
                  └─ validação                   validacao/       gera o relatório de saúde
                       └─ recortes em JSON       recortes/        por página e por entidade, mais o índice de busca
                            └─ site estático     site/            HTML, CSS e JavaScript sem framework; ECharts
```

- **O repositório guarda só código.** Dado não é commitado. O `.gitignore` já exclui `dados/`.
- **Onde o dado mora.** Recomendação para o protótipo: a rotina publica os arquivos colunares e os recortes como anexos de uma versão fixa do próprio repositório (por exemplo, `dados-vigentes`), e a montagem do site baixa os recortes de lá. Alternativa para depois: armazenamento de objetos.
- **Como o site é publicado.** Recomendação: a própria rotina monta a pasta final (código e recortes) e publica na Vercel pela linha de comando. Assim o dado nunca passa pelo git e as prévias dos pedidos de revisão saem do mesmo jeito. A thread de arquitetura confirma ou troca, e registra a decisão.
- **Proteção.** As páginas e os recortes ficam atrás da verificação de sessão, como no Panorama. Enquanto o login não estiver configurado, nada vai para um endereço aberto: usar prévias protegidas pela própria Vercel.
- **Sem servidor de banco.** Se o volume crescer, a troca natural é um Postgres gerenciado; os arquivos colunares continuam sendo a origem.

### Estrutura do repositório

```
CLAUDE.md, README.md, CONTEXTO.md      regras, entrada e registro do que foi feito
docs/                                  este pacote
importados/simuladores_governo_2027/   pacote original, até a migração ser conferida
coleta/                                um módulo por fonte
tratamento/  validacao/  recortes/
ferramentas/coalizoes/                 os simuladores, depois de migrados
site/                                  páginas, estilos, scripts, vendor
api/, middleware.js                    login
testes/                                navegador e conferência de números
.github/workflows/                     coleta, publicação e testes
```

### Rotinas

| Rotina | Quando | O que faz |
|---|---|---|
| Coleta diária | Madrugada | Carga completa, tratamento, validação, recortes e publicação |
| Dia de sessão | A cada 30 minutos, em horário de sessão | Pauta, tramitações e votações |
| Testes | A cada pedido de revisão | Testes de navegador e de dados |

A agenda de cada rotina só é ligada depois de três execuções manuais limpas. Pela estimativa da avaliação, o consumo fica dentro dos 2.000 minutos mensais do GitHub para repositório privado.

## Critérios de aceite

1. **Simuladores.** `conferir_reproducao.py` sem diferença além de data e sufixo de versão; os testes do pacote passam no site novo.
2. **Números.** Para cada módulo, uma conferência escrita contra a página oficial: tamanho de cada bancada na data da coleta, placar das cinco últimas votações nominais de cada Casa e prazo de cada MP em vigor.
3. **Atualização.** Três dias seguidos de rotina sem intervenção, com a página de saúde refletindo o que houve.
4. **Falha.** Com uma fonte derrubada de propósito, o site mantém o dado anterior, mostra a data e registra a falha.
5. **Telas.** Todas as rotas abrem sem erro no console e sem rolagem horizontal em 390, 768, 1.280 e 1.920 pixels.
6. **Navegação.** De uma votação chega-se ao parlamentar, dele ao partido e às proposições, e de volta.
7. **Busca.** Encontra um deputado e um senador pelo nome, um partido pela sigla e uma proposição por "tipo número/ano".
8. **Fonte e data.** Todo bloco de dado mostra de onde veio e quando foi atualizado.
9. **Login.** Só entra quem está na lista; os recortes não abrem sem sessão.
10. **Registro.** `CONTEXTO.md` do repositório descreve o que existe, como rodar e o que ficou pendente.

Nenhum módulo é dado como pronto sem o André ver funcionando.

## Plano de trabalho

O coordenador ajusta, mas a ordem importa: a coleta estável demora mais que a tela.

| Lote | Threads em paralelo | Saída |
|---|---|---|
| 0 | Coordenador | Leitura do pacote, plano confirmado com o André, teste de rede |
| 1 | Reprodução dos simuladores · Esqueleto do site e identidade · Coletor da Câmara · Coletor do Senado e do Congresso · Login copiado do Panorama | Cinco pedidos de revisão independentes |
| 2 | Chaves mestras · Validação e saúde dos dados · Recortes e índice de busca | Base ligada e publicável |
| 3 | Bancadas · Votações · Proposições · Pauta · Prazos · Fichas · Hoje | Telas com dado real |
| 4 | Rotinas e publicação · Testes de navegador · Conferência de números · Simuladores no menu novo e arquivos únicos | Site no ar em endereço protegido |
| 5 | Coordenador | `CONTEXTO.md`, lista do que falta e demonstração ao André |

Cada thread começa lendo o `CLAUDE.md` do repositório e a parte do pacote que lhe cabe, trabalha num ramo próprio, envia o trabalho em andamento com frequência e termina num pedido de revisão com o que foi conferido.

## O que depende do André

Nenhum segredo passa pela conversa. O André cria e cola os valores direto nos serviços.

| Quando | O quê |
|---|---|
| Ao criar o projeto | Confirmar que o aplicativo do Claude no GitHub alcança o `painel-governo`; liberar na rede do ambiente os endereços `dadosabertos.camara.leg.br`, `legis.senado.leg.br`, `www12.senado.leg.br`, `www.congressonacional.leg.br`, `www.camara.leg.br` e `resultados.tse.jus.br` |
| Antes da primeira publicação | Criar o projeto na Vercel; guardar no GitHub os segredos de publicação (`VERCEL_TOKEN`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID`); decidir entre o plano gratuito e o Pro |
| Antes do login | Planilha de acesso nova, com as abas de lista e de registro; conta de serviço com permissão de edição nela; segredo de sessão novo; remetente de e-mail verificado; variáveis de ambiente com os mesmos nomes do Panorama |
| Quando quiser | Nome e domínio; público do piloto; repositório público ou privado para a coleta |

## Riscos do protótipo

| Risco | Tratamento |
|---|---|
| Recesso: pauta vazia e poucas votações | Estados vazios desenhados; navegação por semana e por data; demonstração com as últimas semanas de 2026 |
| Virada de legislatura em 1º de fevereiro | Legislatura como dimensão das tabelas; páginas de bancada com "atual" e "eleita" |
| Serviço do Senado que muda ou sai do ar | Coletor por serviço, com falha isolada; registro do serviço usado e da data do teste |
| Mesma proposição com identificadores diferentes nas duas Casas | Tabela de chaves própria; casos sem ligação aparecem na página de saúde |
| Governismo no Senado sem orientação formal | Critério documentado na página de método; número só aparece com a definição ao lado |
| Muitos arquivos pequenos de recorte | Um recorte por entidade, gerado só quando muda |
| Login atrasar por depender de configuração manual | Prévia protegida pela Vercel até lá; o resto do trabalho não espera |

## Depois do protótipo

A ordem da avaliação segue valendo: orçamento e emendas, depois Federação, depois governo e conjuntura. As três tarefas agendadas do Claude (plantão da coleta, curadoria do dia e revisão semanal) entram quando o site estiver no ar. O redirecionamento de `/coalizoes` e `/comissoes` do Panorama é o último passo.
