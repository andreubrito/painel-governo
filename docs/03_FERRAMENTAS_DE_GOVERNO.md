# Ferramentas de governo — Simulador de coalizões e Comissões e blocos

São as duas páginas que deram origem à ideia do painel. Estão no ar dentro do Panorama Eleitoral e já foram copiadas para o repositório novo, em `importados/simuladores_governo_2027/`. Este documento resume o que fazem e traz o roteiro de migração.

## O que cada uma faz

**Simulador de coalizões** (`/coalizoes`, no ar desde 09/11/2026; no modelo A desde 13/11).

- Cada pasta da Esplanada recebe um partido. Dá para criar, dividir, fundir e remover pastas, indicar titular parlamentar e distribuir automaticamente pela bancada ou pelos votos entregues.
- A votação em teste tem quórum (maioria simples, 257 e 41, 308 e 49, manter veto, barrar um terço, barrar dois terços) e dificuldade (quatro níveis ou "como a votação X" de 2023 a 2026).
- O resultado sai por Casa: base nominal, votos esperados com faixa de 80%, chance de alcançar o quórum e um hemiciclo com um ponto por parlamentar.
- A tabela por partido traz peso, cadeiras, votos, retorno e poder (índice de Banzhaf). Há indicadores de coalescência, amplitude ideológica e necessidade de coalizão.
- Seis cenários prontos: continuidade de Lula 3, desenho noticiado em novembro de 2026, coalizão mínima, coalizão ampla, governo de minoria e repartição pela fidelidade.
- Três abas com endereço próprio: Comparar cenários, Histórico 1995–2026 e Metodologia.

**Comissões e blocos** (`/comissoes`, no ar desde 19/11/2026).

- Divide as vagas das comissões da Câmara e do Senado por bancada, conforme o desenho de blocos.
- Usa os mesmos cenários e as mesmas taxas de apoio do simulador.
- Os tamanhos das comissões da Câmara são os de 2023 e os blocos são hipotéticos. Os de 2027 só existirão em fevereiro.

As duas usam só fontes públicas: Dados Abertos da Câmara e do Senado, TSE, SIOP e Wikipédia.

## Onde está cada coisa

| O quê | Onde |
|---|---|
| Cópia no repositório novo | `importados/simuladores_governo_2027/` (pacote de 23/11, sem alteração) |
| Guia do pacote | `importados/simuladores_governo_2027/LEIA-ME.md`; cópia em `anexos/ferramentas_de_governo/LEIA-ME_pacote_simuladores.md` |
| Origem no Mac | `coalizoes/` na pasta-mãe |
| No site atual | `coalizoes.html`, `.css`, `.js`, `comissoes.html`, `.css`, `.js`, `data/coalizoes_dados.js` e `data/comissoes_dados.js` no repositório `panorama-eleitoral` |
| Páginas publicadas no Claude | Simulador: `https://claude.ai/artifact/XcLz6fsRpQzFSicq3t6sw5`. Comissões: `https://claude.ai/artifact/BuEfx3M5Lg4pgYUJDF17Mz`. Privadas até o André compartilhar |
| Notas de método | `documentos/SIMULADOR_COALIZOES_2026-11-09.md` e `COMISSOES_E_BLOCOS_2026-11-19.md`, dentro do pacote e em `anexos/ferramentas_de_governo/` |
| Estudo das três identidades | `coalizoes/identidade/`, só na pasta-mãe |

## O pacote por dentro

```
importados/simuladores_governo_2027/
  LEIA-ME.md               guia completo
  requirements.txt         bibliotecas Python nas versões testadas
  conferir_reproducao.py   compara o que foi refeito com o MANIFESTO.json
  MANIFESTO.json
  documentos/              as duas notas metodológicas
  coalizoes/
    scripts/               etapas 01 a 21, rodar_tudo.sh, publicar_site.sh
    site/                  fontes das páginas, menu, letra Archivo, ECharts
    dados/proc/            36 tabelas processadas (32 MB)
    dados/ref/             ideologia e classificação dos partidos
    dados/bruto/           só os brutos pequenos que as etapas 09 a 21 leem
    saida/                 os dois arquivos únicos e a versão do site
    testes/                testes em navegador e resumo dos cenários
```

São 196 arquivos e 61 MB depois de descompactado (19 MB no zip). O maior é `orcamento_uo.csv`, com 10,8 MB.

### As etapas

| Etapas | O que fazem | Precisam de |
|---|---|---|
| 01, 02, 03, 05, 06, 08, 13 | Baixam os dados brutos | Internet |
| 04, 07, 16 | Consolidam votações da Câmara (2003 em diante e 1991–2022) e do Senado | Brutos pesados, fora do pacote (1,4 GB) |
| 09, 10 | Base de ministros de 1995 a 2026 | Brutos pequenos do pacote |
| 11 | Orçamento por órgão e peso das pastas | `dados/proc/orcamento_uo.csv` |
| 12 | Composição do Congresso de 2027 | Eleitos de 2026 e cadastros da Câmara e do Senado |
| 14, 15, 14b | Modelo de apoio nas duas Casas e efeito do ministério | `dados/proc/` |
| 17 | Panorama histórico 1995–2026 | `dados/proc/` |
| 18, 19 | Dados e páginas do simulador | `dados/proc/`, `dados/ref/`, `site/` |
| 20a | Taxas de apoio por partido e cenário, lidas da página do simulador | Playwright |
| 20, 21 | Dados e páginas das comissões | `dados/bruto/comissoes/`, saídas do simulador |

### Quatro jeitos de usar

- **Pronto.** Os arquivos de `coalizoes/saida/` abrem em qualquer navegador, sem internet.
- **Refazer as páginas (menos de 1 minuto).** Etapas 18, 19, 20 e 21.
- **Refazer ministros, modelo e histórico (cerca de 2 minutos).** Etapas 09 a 17 e depois as quatro acima, com a 20a antes da 20.
- **Do zero.** `rodar_tudo.sh` baixa cerca de 1,5 GB e leva mais de uma hora. Os números podem mudar, porque as fontes se atualizam.

Em 23/11 o pacote foi aberto numa pasta vazia e as etapas 09 a 21 foram refeitas: as 36 tabelas e as saídas ficaram idênticas às publicadas.

## A identidade — modelo A · Dois plenários

É a identidade aprovada para o simulador e o ponto de partida do painel.

| Elemento | Valor |
|---|---|
| Câmara | Verde `#0E6B45` |
| Senado | Azul `#1B4B9B` |
| Texto e Esplanada | Preto `#101513` |
| Texto secundário | `#55605A` |
| Linhas e trilhos | `#D5D9D4`, `#E7EAE6`, fundo de apoio `#F3F5F2` |
| Situação | Bom `#0E6B45`, atenção `#8A5A00`, ruim `#B3261E` |
| Letra | Archivo, licença OFL, variável, embutida na folha de estilo |
| Forma | Cantos retos, sem cartões, só tema claro |
| Hemiciclos | Largura total, Câmara e Senado lado a lado, arcos de votos sobre as cadeiras, quórum marcado por um traço, número no centro |

As variáveis estão no topo de `site/coalizoes.css` (`--ink`, `--sec`, `--line`, `--track`, `--tinta`, `--verde`, `--azul`, `--okc`, `--midc`, `--badc`).

O que o André pediu para a identidade: que seja boa e diferente, funcional, e que não pareça feita pelo Claude. O que ainda falta desenhar: a página inicial do site, o tema escuro e um modo de marcar os eixos do painel sem multiplicar cores. As direções B (Painel) e C (Caderno) existem como protótipos parciais e não foram escolhidas.

## Roteiro de migração para o painel

1. **Conferir a reprodução.** Numa thread: `pip install -r requirements.txt`, rodar as etapas 18 a 21 e `python3 conferir_reproducao.py`. O esperado é diferença só na data de geração e no sufixo `?v=`.
2. **Dar lugar definitivo ao código.** Mover de `importados/` para a estrutura do painel (ver `07`), mantendo as etapas numeradas e os testes. `importados/` sai do repositório quando a migração estiver conferida.
3. **Trocar o que vem do site hospedeiro.** As páginas esperam do Panorama o `styles.css`, o `auth.js` e o favicon. No painel, a base de estilo passa a ser a do próprio modelo A, e o login é o do painel.
4. **Trocar o menu.** `site/nav_site.html` é o menu do Panorama. A etapa 19 aceita `--nav`; a 21 lê sempre esse arquivo.
5. **Trazer o ECharts para dentro.** Hoje o simulador carrega o ECharts 5.5.1 do jsDelivr. A etapa 19 aceita `--echarts`.
6. **Manter os arquivos únicos.** O André compartilha o HTML único por WhatsApp. Toda atualização de uma das páginas gera também o arquivo único.
7. **Cuidar do que mora no navegador.** Cenários (`pe-coalizoes-cenarios`) e desenho de blocos (`pe-comissoes-desenho`) ficam no `localStorage` do domínio do Panorama e não acompanham a mudança de endereço. As duas páginas já exportam e importam; avisar na página antiga antes do redirecionamento.
8. **Refazer os testes em navegador.** `teste_pagina.py`, `teste_comissoes.py` e `resumo_cenarios.py`, com Playwright. O `teste_site.py` pede hoje uma cópia do `styles.css` do Panorama e precisa ser adaptado.
9. **Redirecionar.** Com o painel no ar, `/coalizoes` e `/comissoes` do Panorama apontam para o endereço novo (ver `02`).

## O que muda com a nova legislatura

- **1º de fevereiro de 2027.** Posse do Congresso, eleição das Mesas, formação dos blocos e definição do tamanho das comissões da Câmara. A página de comissões troca os tamanhos de 2023 e os blocos hipotéticos pelos reais.
- **Composição.** A etapa 12 usa os eleitos de 2026. Suplentes que assumem, trocas de partido e licenças entram pela coleta diária do painel.
- **Pesos das pastas.** Vêm da LOA 2026. O PLOA 2027 não estava na base aberta do SIOP em novembro.
- **Modelo de apoio.** Foi estimado com votações até 2026. Com as primeiras votações da nova legislatura, recalibrar.

## Onde ler mais

| Assunto | Arquivo em `anexos/ferramentas_de_governo/` |
|---|---|
| Método do simulador | `SIMULADOR_COALIZOES_2026-11-09.md` |
| Método das comissões | `COMISSOES_E_BLOCOS_2026-11-19.md` |
| Histórico, decisões e conferências do simulador | `claude_simulador_coalizoes_2027.md` |
| Idem para comissões | `claude_comissoes_e_blocos_2027.md` |
| Nome, domínio e as três direções de identidade | `claude_site_novo_identidade_visual.md` |
| Guia do pacote | `LEIA-ME_pacote_simuladores.md` e `claude_pacote_reproducao_simuladores_2026-11-23.md` |
