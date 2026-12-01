# CONTEXTO.md — Painel de Governo

Registro do que existe neste repositório, como rodar e o que está pendente. Atualize ao encerrar cada frente de trabalho, com nota datada. Em conflito, vale a nota mais recente.

## Estado em 30/11/2026

O protótipo "Fundação + Congresso" do `docs/07` está na `main` desde 30/11 (PR #1 do repositório antigo, hoje `painel-governo-arquivo`). A produção está no ar desde 30/11 às 12h41 em `painel-governo.vercel.app` (projeto `painel-governo` na Vercel, equipe pessoal do André), com as quatro fontes. Esse endereço é aberto: a proteção da Vercel cobre os outros endereços, não este, e o login por e-mail ainda não foi ligado. Por decisão do André, fica aberto até o login existir, só com dado público e fora dos buscadores. Desde 30/11 às 14h58 (Brasília) a produção é publicada pela rotina do GitHub. As prévias dos pedidos de revisão continuam montadas pela Vercel.

| Parte | Onde | Situação |
|---|---|---|
| Coleta | `coleta/` (um módulo por fonte: `camara`, `senado`, `congresso`, `tse`) | Do zero: cerca de 5 minutos aqui e 6 na Vercel (a Câmara limita requisições vindas da Vercel; a coleta espera e tenta de novo) |
| Tratamento | `tratamento/modelo.py` | Tabelas mestras de parlamentares, partidos, órgãos, proposições, votações e votos |
| Validação | `validacao/regras.py` | Regras por fonte e regras dos recortes; reprovação mantém o dado anterior |
| Recortes | `recortes/gerar.py` | JSON por página e por entidade, mais o índice de busca |
| Rotina | `pipeline.py` | Coleta, valida, refaz os recortes, grava histórico e saúde. Com `--rapida`, parte do último dado completo e refaz só agenda, pauta, votações recentes, tramitação do Executivo e prazos (cerca de 1 min 40 s e 90 consultas à Câmara, contra 5 min, 1.600 consultas e 573 MB de arquivos na completa) |
| Site | `site/` montado por `scripts/montar_site.py` em `publico/` | 14 páginas mais os 2 simuladores |
| Simuladores | `ferramentas/montar.py` lê `importados/simuladores_governo_2027/coalizoes/` | `/coalizoes` e `/comissoes`, com os arquivos únicos para baixar |
| Login | `api/`, `middleware.js` (copiados do Panorama) | Modo de demonstração até os segredos existirem |
| Publicação da produção | `.github/workflows/rotina.yml` | O GitHub coleta, valida, monta e publica na Vercel: completa às 6h07 todo dia, a cada junção na `main` e à mão; rápida às 13h07 e às 18h07 de segunda a quinta (PRs #3 e #4). A publicação vai num pacote só (`--archive=tgz`, PR #2); conferida em 30/11: rodada à mão, sem dado anterior, 4 fontes em cerca de 5 min (a Câmara respondeu com vários 429, recuperados nas novas tentativas) e envio de cerca de 75 MB em 6 min |
| Prévias | `vercel.json`, `scripts/build_vercel.sh` | A montagem da Vercel roda a rotina inteira nos ramos; a `main` não é montada pela Vercel |
| Testes | `.github/workflows/testes.yml`, `testes/` | Rotina, queda simulada de fonte, texto sem marcação da fonte, cores nos tokens, navegador em 4 larguras (sem tabela cortada) e interações de voltar, de teclado, de Hoje e da Pauta, de navegação e de busca |

### Rotas

`/` (Hoje), `/busca`, `/parlamentar?id=`, `/partido?sigla=`, `/proposicao?id=`, `/congresso/bancadas`, `/congresso/votacoes` (e `?id=` para uma votação), `/congresso/proposicoes`, `/congresso/pauta`, `/congresso/prazos`, `/coalizoes`, `/comissoes`, `/dados` (saúde dos dados), `/sobre` (fontes, método, glossário), `/login`.

### Decisões tomadas nesta frente (provisórias, para o André confirmar)

- **Publicação.** A produção é publicada pela rotina do GitHub com a linha de comando da Vercel (`vercel build` e `vercel deploy --prebuilt`), como recomendava o `docs/07`. Até 30/11 a própria montagem da Vercel rodava `pipeline.py`, mas a API da Câmara deixou de responder às máquinas da Vercel (26/11 e 30/11) enquanto respondia ao GitHub. As prévias seguem montadas pela Vercel. O dado não passa pelo git.
- **Acesso.** Até o login por e-mail ser ligado, o endereço principal fica aberto (decisão do André em 30/11) e a faixa de modo de demonstração diz isso. As prévias pedem a conta da Vercel do projeto.
- **Dado anterior.** Na produção, fica no cache do GitHub (`actions/cache`); nas prévias, no cache de montagem da Vercel (`node_modules/.cache/painel-dados`). Se uma fonte falha, vale o dado anterior e a falha aparece em `/dados`. Se não houver recortes válidos, a montagem falha e a publicação anterior continua no ar. Cada fonte tem até 10 minutos de coleta e a coleta inteira, 25 na Vercel (`PAINEL_PRAZO_FONTE`, `PAINEL_PRAZO_TOTAL`): um serviço que para de responder vira falha daquela fonte em vez de derrubar a montagem.
- **Simuladores.** O pacote continua em `importados/` (fonte única). `ferramentas/montar.py` só troca o que vinha do Panorama (menu, login, folha base, ECharts local, nome no título e selo) e, desde o lote 3 de UX, põe o cabeçalho e a paleta do painel por cima, sem mexer no pacote. O que falta para tirar o pacote de lá está em `ferramentas/LEIA-ME.md`.
- **Frequência (decisões do André em 30/11).** Três atualizações nos dias de sessão (segunda a quinta): completa às 6h07, rápidas às 13h07 e às 18h07; sexta e fim de semana, só a completa. A rápida das 18h07, no fim do expediente, pega cancelamentos, sessões convocadas de última hora e as votações da tarde; as da noite entram na completa das 6h07. Uma rápida às 23h07 (PR #3) saiu no mesmo dia: só serviria a quem acompanha a sessão de madrugada, e para isso a TV Câmara e a TV Senado são mais rápidas. Base da decisão, medida em 30/11: a Câmara refaz os arquivos anuais uma vez por noite (entre 1h e 4h10); 82% das votações nominais da Câmara em 2025 foram terça ou quarta, só um quarto antes das 18h e cerca de 90% até as 23h; no Senado, 96% até as 21h; comissões e Plenário do Senado publicam a pauta com dias de antecedência. A rápida não refaz deputados, senadores, partidos, comissões nem arquivos anuais. Cada bloco mostra a data da última coleta que o refez: agenda, pauta, votações, carteira do Executivo e prazos usam a da rápida; bancadas, comissões e fichas, a da completa. Quem dispara nos horários, desde 01/12, são duas tarefas agendadas do Claude no projeto do André ("Painel de Governo: rotina completa 6h07" e "Painel de Governo: rotina rápida 13h07 e 18h07"), pelo workflow_dispatch com o tipo escolhido. Elas acordam a conversa "Avaliar mais de uma atualização por dia" do projeto, que dispara, confere a execução anterior e só avisa o André se algo falhou. (Tarefas que abrem conversa nova a cada disparo foram barradas pela checagem de permissões em 01/12; na conversa em que o André escolheu a opção, o disparo passa.) Motivo: o agendamento do GitHub nesta conta chega com 3 a 10 horas de atraso (medido no Panorama Eleitoral de setembro a novembro; aqui, a das 18h07 de 30/11 rodou às 6h51 de 01/12, como rápida). O agendamento do GitHub fica de reserva e segue disparando atrasado; desde o PR #5, só os dois horários rápidos rodam a rápida, qualquer outro disparo é completa, o registro mostra qual horário disparou, e a rápida coleta a Câmara e o Senado inteiros se não houve completa desde as 5h.
- **Governismo.** Votações nominais de plenário em que o líder do Governo orientou Sim ou Não. Taxa = votos iguais à orientação ÷ votos dados (Sim, Não, Abstenção, Obstrução). Votações secretas fora. Partido na data da votação. Texto completo em `/sobre`.

## Como rodar

```bash
pip install -r requirements.txt        # só duckdb; o resto é biblioteca padrão
python pipeline.py                     # coleta tudo, valida e gera dados/recortes (cerca de 5 min)
python pipeline.py --rapida            # rotina rápida dos horários do dia (precisa de uma completa antes)
python pipeline.py --so-recortes       # refaz só os recortes a partir de dados/base
PAINEL_DERRUBAR=senado python pipeline.py --fontes senado   # simula a queda de uma fonte
python scripts/montar_site.py          # monta publico/ (modo demonstração sem AUTH_JWT_SECRET)
python scripts/servir.py 8000          # serve publico/ em http://localhost:8000 com URLs limpas
node testes/navegador.js http://localhost:8000              # todas as rotas em 390, 768, 1.280 e 1.920 px, mais as interações
python testes/conferir_texto.py        # nenhum texto dos recortes com marcação da fonte (HTML, entidades, estilos)
python testes/conferir_leitura.py      # regras de leitura de Hoje e da Pauta, com textos reais das fontes e no recorte do dia
python testes/conferir_cores.py        # cores só nos tokens do estilo e contraste de leitura dos pares de texto e fundo
python testes/conferir_numeros.py      # confere números com as páginas oficiais
```

O teste de navegador precisa do pacote `playwright` do Node (`npm install --no-save playwright@1.63.0`).

## O que foi conferido em 26/11/2026

- **Navegador.** 18 rotas, com e sem filtros, sem erro no console, sem rolagem horizontal e sem elemento fora da tela em 390, 768, 1.280 e 1.920 pixels (`testes/navegador.js`), localmente e na prévia da Vercel montada com a coleta completa (72 de 72).
- **Números contra as páginas oficiais.** 62 números, nenhuma divergência (`testes/conferir_numeros.py`): bancadas da Câmara (página "Bancadas Atuais") e do Senado ("Senadores em exercício"), placar das cinco últimas votações nominais de cada Casa e prazo final das 21 MPs em tramitação (páginas do Congresso Nacional).
- **Simuladores.** Reprodução do pacote: 41 arquivos idênticos e 8 iguais fora a data. Os testes originais do pacote passam nos arquivos únicos gerados pelo painel.
- **Queda de fonte.** Com `PAINEL_DERRUBAR=senado`, o dado anterior vale, os recortes saem validados e o aviso de falha aparece em Hoje e em `/dados` nas 4 larguras (`testes/navegador.js --falha-esperada`, também nos testes do pedido de revisão).

## Pendências

**Do André (nada disso trava a prévia):**
1. Ver a prévia funcionando e dizer o que muda.
2. Login de verdade: criar e colar na Vercel `AUTH_JWT_SECRET`, `RESEND_API_KEY`, `EMAIL_FROM`, `ALLOWLIST_SHEET_ID`, `ALLOWLIST_SHEET_TAB`, `ACCESS_LOG_TAB`, `GOOGLE_SERVICE_ACCOUNT_EMAIL`, `GOOGLE_SERVICE_ACCOUNT_KEY`, `SITE_BASE_URL`. Pode reaproveitar a planilha de acesso do Panorama ou criar outra.
3. Publicação da produção: token da Vercel no segredo `VERCEL_TOKEN` do repositório no GitHub. Feito em 30/11.
4. Confirmar ou trocar as decisões provisórias acima.

**Técnicas:**
- Três dias seguidos de rotina (critério de aceite) começam em 01/12, com a rotina das 6h15 (6h07 depois do PR #3).
- O arquivo de proposições da Câmara de 2026 traz um registro de teste com a mesma chave de um projeto do Executivo ("PL 1/2026", id 2652463, ementa "Teste de Comissão"). Qual dos dois fica no painel varia de uma execução para outra, e a carteira do Executivo oscila entre 512 e 513 itens. Falta escolher a regra (descartar o registro de teste ou preferir o mais antigo).
- Em repositório público, o GitHub desliga as rotinas agendadas depois de 60 dias sem atividade no repositório. No recesso, fazer ao menos um commit antes de 60 dias.
- Tirar o pacote dos simuladores de `importados/` (passos em `ferramentas/LEIA-ME.md`).
- Redirecionar `/coalizoes` e `/comissoes` do Panorama, com aviso sobre cenários salvos no navegador.

## Interface: o que vale desde o lote 1 de UX (01/12/2026)

A avaliação de UX de 01/12/2026 (23 telas, 4 larguras, 14 problemas, 4 lotes de reformulação) está na conversa de UX do projeto. O lote 1, "celular e leitura das listas", mudou o seguinte:

- **Tabela nunca rola para o lado.** `P.tabela` (`site/js/painel.js`) mede a tabela depois de desenhar: se ela não cabe na largura disponível, em qualquer tela, vira uma lista de blocos com todos os campos. A decisão é pela medida, não por um ponto de corte fixo; uma lista só volta a ser tabela quando a largura muda. Papel de cada coluna na lista: a primeira é o título, as de classe `larga` são texto corrido, as demais viram pares "rótulo valor"; `bloco: 'tit' | 'sobre' | 'dest' | 'txt' | 'fora'` e `htmlBloco` ajustam uma coluna, e `celular: linha => html` troca o bloco inteiro (Prazos de MP, Votações e Proposições usam). Na lista, a ordenação é feita por um seletor, porque não há cabeçalho de coluna para clicar. O CSV é o mesmo nos dois modos.
- **Cabeçalho de colunas fixo.** `.tab-rol` não é mais caixa de rolagem; por isso o cabeçalho da tabela fica preso ao alto da janela. A variável `--topo-fixo` desconta o que fica fixo no alto da página (seção "Navegação e busca").
- **Voltar reabre no mesmo ponto.** Ordem, "mostrar mais" e posição da página ficam no `sessionStorage` por endereço e são repostos quando a página é aberta pelo voltar do navegador. O link "← Votações" da página de uma votação usa o voltar quando a lista é a página anterior.
- **Links** de lista e de tabela têm sublinhado fino; negrito é só ênfase. **"Pular para o conteúdo"** aparece ao receber o foco do teclado.
- **Texto da fonte.** `limpo()` em `recortes/gerar.py` tira marcação HTML e entidades de todo texto curto (`curto()`); `titulo_evento()` separa o título do evento da Câmara da descrição em HTML que vem junto.
- **Testes.** `testes/navegador.js` reprova tabela mais larga que a caixa e confere o voltar e o atalho de teclado; `testes/conferir_texto.py` reprova marcação em qualquer texto dos recortes.

Conferido em 01/12/2026 com os recortes da produção das 16h38: 72 telas (18 rotas, 4 larguras) sem sobra lateral e sem tabela cortada; as mesmas rotas da produção daquele dia reprovam no teste novo (Prazos 540 px, Votações 413 px, Proposições 809 px e Saúde dos dados 459 px escondidos em 390 px); voltar do detalhe repõe a posição e as 150 linhas abertas em 390 e 1.280 px; 68 eventos reais da Câmara de 01 a 03/12 saem sem marcação.

## Hoje e Pauta: o que vale desde o lote 2 de UX (01/12/2026)

O lote 2 trocou a ordem e a leitura da tela Hoje e da Pauta. Nada aqui usa IA: são regras fixas, escritas sobre os textos reais das fontes e descritas para o usuário em `/sobre#leitura`.

- **Regras de leitura** em `recortes/leitura.py`, usadas por `recortes/gerar.py`:
  - `estado_evento(situacao)` dá a cada evento da agenda um estado (`marcada`, `andamento`, `encerrada`, `adiada`, `cancelada`) a partir do texto que a Casa manda ("Sessão não realizada" conta como cancelada). O campo `estado` vai em `pauta.json` e em `hoje.json`.
  - `andamento_camara` e `andamento_senado` leem cada linha de tramitação: nível `alto` (muda o destino da proposição: perda de eficácia, prorrogação com a nova data, aprovação ou rejeição da própria matéria em Plenário, urgência, envio à outra Casa ou à sanção, norma jurídica, retirada, arquivamento), `normal` (passa com o nome da fonte) ou `rotina` (ofícios, mensagens e publicações). No Plenário da Câmara a mesma descrição serve para a matéria e para emendas, destaques e requerimentos; só o despacho que fala da matéria ganha destaque.
  - `prazo_resolvido` tira do alerta o prazo de sanção que o Congresso marca como encerrado ou cuja matéria já virou norma; `sem_repeticao` deixa uma linha por projeto quando a fonte repete o prazo para o projeto e para o "Substitutivo-CD".
- **`hoje.json`** mudou de formato: `andamentos` (uma entrada por proposição do Executivo, com o andamento de maior peso na frente e os demais em `outros`) no lugar de `tramitacoes`; `fora_hoje` (cancelados e adiados do dia); `prazos_7` só com prazo em aberto e `prazos_resolvidos_7` com os já resolvidos. A situação da matéria no Congresso (MPs e PLNs) entra nos andamentos, além da tramitação da Câmara e da situação no Senado. `site/js/paginas/hoje.js` ainda lê o formato anterior, para o caso de valer um recorte antigo.
- **Tela Hoje**, nesta ordem: resumo do dia (de uma a cinco frases, cada uma só quando há o que dizer, com o rótulo do bloco a que leva; quando sobram frases, entram as de maior peso), "Vence primeiro" (três ou mais prazos na mesma data viram uma linha, com as ementas a um toque), "Novo desde o último dia útil" (só os blocos com conteúdo; os vazios cabem juntos numa linha), "Em pauta hoje" (uma lista só, com o cancelamento dito por extenso), "Sua lista" e "Até o fim da semana" (Plenários deliberativos e reuniões com proposição do Executivo; as demais atrás de "Ver as outras").
- **Pauta**: cancelados e adiados saem da lista do dia e ficam recolhidos abaixo dela; o filtro "Abrir cancelados e adiados" (`fora=1` na URL) abre todos. "Sessão não deliberativa", solene e especial deixaram de passar pelo filtro de eventos deliberativos. Saíram a palavra "Pauta" e o traço que o Senado manda quando não há o que dizer sobre o item.
- **Prazos**, aba Sanção ou veto: uma linha por projeto, coluna Situação, e "já resolvido" no lugar da contagem de dias.
- **Validação e testes.** Os recortes são reprovados se algum evento ficar sem estado ou se houver cancelado na pauta do dia (`validacao/regras.py`). `testes/conferir_leitura.py` confere as regras com 55 casos reais e o recorte do dia; `testes/navegador.js` confere o resumo, a ordem dos blocos, o bloco vazio em uma linha, os prazos resolvidos fora do alerta e os cancelados recolhidos, em 390 e 1.280 px.

Conferido em 01/12/2026 com uma coleta completa feita às 18h15: 72 telas (18 rotas, 4 larguras) sem erro, sem sobra lateral e sem tabela cortada, e as 22 interações do teste de navegador. No dado do dia, 21 dos 23 eventos de hoje estavam cancelados ou adiados, entre eles a sessão deliberativa do Senado com 4 itens, e ficaram fora da pauta; dos 14 prazos da janela de 7 dias, 3 já tinham virado norma e 1 era repetição de um projeto, e o alerta ficou com 10; das 10 proposições do Executivo com andamento, 3 ganharam destaque (duas perdas de eficácia e uma prorrogação) e 5 só tinham registro de protocolo. Com os recortes no formato anterior (produção das 16h38), Hoje, Pauta e Prazos abrem sem erro. Não conferido: aparelho real e leitor de tela.

## Cores: paleta Petróleo (01/12/2026)

O André achou a paleta entre o preto e o cinza pobre e escolheu, entre três propostas, a **B · Petróleo**. O que vale:

- **Tokens** no bloco `:root` de `site/estilo/painel.css`. Petróleo `--marca` (`#0E3A46`) na moldura, nos títulos, nos botões cheios e na aba ativa, no lugar do preto; `--congresso` (`#0E5464`) para o Congresso; papel `--fundo` (`#F5F8F7`) no lugar do branco, que fica só nos campos e botões (`--branco`); texto `--ink` (`#0D2027`). Verde da Câmara e azul do Senado não mudaram. A lógica: petróleo é a cor entre o verde e o azul, a do encontro das duas Casas.
- **A cor ganhou área, sem cor nova de enfeite.** Cada bloco de Casa abre com a faixa do nome na cor lavada (`--camara-lav`, `--senado-lav`, `--congresso-lav`); os números de destaque e a faixa de cadeiras usam a cor da Casa (quatro tons, `--camara` a `--camara-4`); etiquetas têm fundo; cabeçalho de tabela e faixa de filtros têm superfície (`--tinta`); prazo que pede atenção ganha fundo (`--atencao-lav`, `--ruim-lav`).
- **Gráfico não escreve cor.** `P.cor('camara')` lê o token e `P.tons(casa)` devolve os quatro tons da Casa (petróleo fora de uma Casa). Votos por partido usam os tons da Casa da votação.
- **Impressão**: fundo branco, e as superfícies viram linha.
- **Teste**: `testes/conferir_cores.py` reprova cor escrita fora dos tokens (estilo, páginas, cabeçalho e JavaScript), token pedido que não existe e par de texto e fundo com contraste abaixo de 4,5. O token `--ter` escureceu para passar (antes, 3,8 sobre branco).
- **Simuladores**: `/coalizoes`, `/comissoes` e os arquivos únicos receberam a paleta no lote 3 (seção "Navegação e busca"). **Fora da paleta**: o ícone do site (`site/favicon.svg`) é arquivo solto e mantém as duas cores das Casas. As instruções do projeto (fora do repositório) ainda citam o preto `#101513`: quem edita é o André.

## Navegação e busca: o que vale desde o lote 3 de UX (01/12/2026)

O lote 3 deu ao site um cabeçalho só, que fica à vista ao rolar, e uma busca que sugere enquanto a pessoa digita.

- **Um cabeçalho para tudo.** `site/parciais/topo.html` (classes `cs`) vale para as páginas do painel e para os dois simuladores. O estilo dele fica entre as marcas `>>> cabeçalho` e `<<< cabeçalho` de `site/estilo/painel.css`, e `ferramentas/montar.py` copia esse trecho: não há segunda versão do menu. `cabecalho()` em `scripts/montar_site.py` tira a busca do cabeçalho na página `/busca`, que já tem a caixa dela, e tira busca e menu das páginas simples (login).
- **Fica à vista ao rolar.** No computador (a partir de 861 px), a linha do menu fica presa ao alto, em uma linha só de 861 a 1.920 px (46 px de altura), e ganha o botão "Buscar" quando a linha da marca sai da tela (classe `cs-rolou` no `html`). No celular (até 860 px), quem fica presa é a linha da marca, com "Buscar" e "Menu" (55 px); o menu abre como lista logo abaixo dela e fecha com Esc. O JavaScript mede o que está fixo e grava em `--topo-fixo`, usada pelo cabeçalho das tabelas, pela barra fixa dos simuladores e pelo `scroll-padding-top` (uma âncora cai abaixo do que está fixo, não atrás).
- **Busca com sugestões.** A caixa do cabeçalho lista, a partir de duas letras, parlamentares, partidos, comissões e medidas provisórias do índice leve (`busca.json`). Enter abre a sugestão em destaque; o botão "Buscar" leva a `/busca`; setas, Esc e a tecla "/" (foco na caixa) funcionam. Um número de proposição ("PL 1087/2025") abre a ficha direto, lendo só a fatia dela.
- **Tolerância a erro de digitação.** Sem resultado ao pé da letra, `P.procurar` (`site/js/painel.js`) aceita letra dobrada a mais ou a menos e uma letra a mais, a menos, trocada ou fora de lugar, e diz que o resultado é parecido, não igual.
- **Apelido de medida provisória.** `_busca` em `recortes/gerar.py` põe no índice leve cada MP com apelido (tipo `m`): "desenrola" acha as MPs do programa.
- **Página `/busca`.** Usa o mesmo índice e a mesma função das sugestões, e os resultados acompanham a digitação. O índice das ementas (`busca_proposicoes.json`, o arquivo pesado) só é baixado quando a busca precisa dele: tipo Proposições, "só do Executivo", nenhum nome encontrado ou o botão "Procurar … também nas ementas das proposições" (`ementas=1` na URL).
- **Simuladores.** `/coalizoes` e `/comissoes` têm o cabeçalho do painel, com a busca, e a paleta Petróleo. O pacote em `importados/` não muda: `ferramentas/montar.py` lê os tokens de `painel.css`, soma `ferramentas/paleta.css` (liga as variáveis do simulador aos tokens) e troca as cores escritas no JavaScript do pacote pela tabela `CORES_JS`. Os dois arquivos únicos saem com a paleta e sem o cabeçalho do site. Detalhes em `ferramentas/LEIA-ME.md`.
- **Atalhos nas páginas longas.** Bancadas abre com "Nesta página" (os blocos de cada Casa); a Pauta, com "Ir para" (um link por dia, com a contagem de eventos mantidos); em Proposições, os números por fase são botões que filtram a lista. `P.irParaAncora()` leva à âncora do endereço depois que a página desenha.
- **Testes.** `testes/navegador.js` ganhou o bloco "Navegação e busca", em 390 e 1.280 px: cabeçalho fixo, menu do celular, erro de digitação, Enter, apelido de MP, número de proposição, página de resultados, ementas a pedido, cabeçalho e paleta nos simuladores, atalhos. `testes/conferir_cores.py` lê também `ferramentas/*.css` e confere os tokens citados em `CORES_JS`.

## Notas datadas

- **01/12/2026, UX.** O André aprovou os quatro lotes da reformulação, um por vez. Lote 1 juntado (PR #7) e publicado às 18h19, conferido no site publicado com `testes/navegador.js`. Lote 2 (seção acima) juntado (PR #8) e publicado às 18h59. Ele pediu também uma paleta menos presa ao preto e ao cinza e escolheu a B · Petróleo (seção "Cores"), aplicada em pedido próprio. Ele mandou seguir com os lotes 3 e 4 em sequência. Lote 3 (seção "Navegação e busca") feito em pedido próprio, com os dois arquivos únicos dos simuladores refeitos na paleta. Falta o lote 4 (acabamento).
- **30/11/2026, frequência.** Medição de quando os dados mudam nas APIs (thread "Avaliar mais de uma atualização por dia") e rotina rápida. Conferido aqui: rápida em 1 min 37 s (87 consultas à Câmara, 282 ao Senado, a maior parte do Congresso, que sai inteiro), datas por bloco na Hoje e na Saúde dos dados, 18 rotas sem erro e sem rolagem horizontal em 390, 768, 1.280 e 1.920 px depois da rápida, queda simulada do Senado numa rápida (vale o dado anterior, com a data da última rápida). A situação na Câmara das proposições com tramitação mais nova que o arquivo anual passa a ser a do último andamento (`tratamento/modelo.py`).
- **30/11/2026, limite de envio da Vercel.** A segunda publicação do dia pela rotina (junção do PR #1, 15h05 de Brasília) falhou no envio: "Too many requests - try again in 1 day", código `api-upload-free`. O plano Hobby aceita 5.000 envios de arquivo a cada 24 horas (página de limites da Vercel) e cada publicação manda cerca de 3 mil arquivos, todos novos a cada rotina porque os recortes levam a data da coleta. A produção ficou com a publicação das 14h58. A rotina passa a enviar um pacote só (`vercel deploy --prebuilt --archive=tgz`, opção indicada pela própria Vercel para esse caso).
- **30/11/2026, troca de repositório.** Para ficar público e ter GitHub Actions sem custo, o repositório recomeçou com um único commit, cópia da `main` antiga (`e04f91c`, depois dos PRs #1 a #4), conferida arquivo por arquivo. O antigo virou `andreubrito/painel-governo-arquivo`, privado, e guarda o histórico e os PRs. Antes da cópia saíram do repositório e ficaram só nos Arquivos do projeto, em `pacote_transicao_2026-11-25/`: a avaliação da SRI (`docs/06` e o resumo em `anexos/`), o registro da sessão (`docs/09`) e o documento dos repositórios de prefeitos (`docs/05`). O projeto da Vercel é o mesmo, religado ao repositório novo. Ramos feitos sobre o histórico antigo não sobem aqui: recomece o ramo a partir desta `main` e aplique só os próprios commits.
- **30/11/2026.** PR #1 juntado. A primeira montagem de produção começou sem dado anterior e a API da Câmara não respondeu à Vercel; o Senado caiu junto porque lia os arquivos da Câmara. Correções: o Senado coleta sem a Câmara (mantém a ligação anterior) e um erro nos recortes vira recorte reprovado. Nos testes do GitHub do mesmo dia, as quatro fontes foram coletadas e validadas. A produção passa a ser publicada pela rotina do GitHub. A montagem do merge #3 alcançou a Câmara e pôs a produção no ar às 12h41; o endereço principal ficou aberto, e o André decidiu mantê-lo assim até o login.

- **26/11/2026, fim da tarde.** A API da Câmara parou de responder às montagens da Vercel (conexão esgotada em todas as tentativas, cerca de 4,5 minutos cada). Sem prazo, a montagem passaria do limite e nada seria publicado. Entrou o prazo por fonte e por coleta, conferido aqui: com 75 s de prazo, a Câmara foi interrompida aos 80 s, valeu o dado anterior e as outras fontes seguiram. Na montagem seguinte da Vercel a Câmara voltou a responder; o Congresso falhou (o serviço de vetos do Senado corta a resposta compactada), valeu o dado anterior e a prévia saiu em 10 minutos. A coleta agora pede a resposta sem compactação quando ela vem cortada (conferido aqui: 3 de 3 completas).
- **26/11/2026.** Protótipo construído e publicado em prévia protegida: coleta, validação, recortes, 14 páginas, simuladores migrados, login em modo de demonstração, montagem na Vercel e testes.
- **25/11/2026.** Criação do repositório a partir do projeto "aglutinador_pesquisas - cópia 3". Registro da sessão em `docs/09_LOG_DA_SESSAO.md`, hoje só nos Arquivos do projeto.
