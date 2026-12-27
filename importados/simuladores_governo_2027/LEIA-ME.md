# Simulador de coalizões e Comissões e blocos — pacote de reprodução (23/11/2026)

Tudo o que é preciso para refazer, em outro projeto, as duas ferramentas do Congresso de 2027:

- **Simulador de coalizões**: ministérios por partido e apoio esperado na Câmara e no Senado.
- **Comissões e blocos**: vagas de cada bancada nas comissões das duas Casas, conforme os blocos.

**Correção de 27/12/2026.** Luis Felipe Cunha, suplente que assume a cadeira de Sergio Moro, trocou o União Brasil pelo PL em 08/10/2026 ([Tribuna do Paraná](https://www.tribunapr.com.br/noticias/parana/suplente-de-sergio-moro-se-filia-ao-pl-e-amplia-bancada-do-partido-no-senado/)). O Senado de 2027 passa a ter 29 cadeiras do PL e 5 do União, como na [composição publicada pelo Senado](https://www12.senado.leg.br/noticias/materias/2026/10/25/fim-da-eleicao-define-composicao-do-senado-em-2027-com-13-partidos). Mudaram a lista de suplentes (etapa 18), os dados das duas páginas, as taxas por partido e o `MANIFESTO.json`; a etapa 20 passou a ordenar os rótulos de federação pelo total de cadeiras, para eles ficarem como estavam; nos cenários prontos com o União na coalizão, a base do Senado cai uma cadeira. As datas de geração são as da montagem original, porque nenhum outro dado foi lido de novo.

Só fontes públicas. O pacote foi testado numa pasta vazia em 23/11/2026: as páginas e as 36 tabelas processadas saíram idênticas às publicadas (ver item 5).

## 1. Links

| O quê | Onde |
|---|---|
| Simulador no site | https://www.panoramaeleitoral.com.br/coalizoes (exige login) |
| Comissões e blocos no site | https://www.panoramaeleitoral.com.br/comissoes (exige login) |
| Simulador publicado no Claude | https://claude.ai/artifact/XcLz6fsRpQzFSicq3t6sw5 |
| Comissões e blocos publicado no Claude | https://claude.ai/artifact/BuEfx3M5Lg4pgYUJDF17Mz |
| Repositório do site (privado) | https://github.com/andreubrito/panorama-eleitoral — arquivos `coalizoes.*`, `comissoes.*`, `data/coalizoes_dados.js`, `data/comissoes_dados.js` |
| Pasta de origem no Mac | `aglutinador_pesquisas - cópia 3/coalizoes/` (este pacote é uma cópia dela, mais alguns dados brutos pequenos) |

As páginas publicadas no Claude são privadas do dono até ele compartilhar.

## 2. O que há no pacote

```
LEIA-ME.md                 este guia
requirements.txt           bibliotecas Python, nas versões testadas
conferir_reproducao.py     compara o que foi refeito com o original (MANIFESTO.json)
documentos/                as duas notas metodológicas
coalizoes/
  README.md                guia curto da pasta
  scripts/                 01 a 21, rodar_tudo.sh, publicar_site.sh
  site/                    fontes das páginas (HTML, CSS, JS, menu, letra Archivo, ECharts)
  dados/proc/              36 tabelas processadas (32 MB): votações, votos, ministros, orçamento, modelo, histórico
  dados/ref/               ideologia e classificação dos partidos
  dados/bruto/             só os brutos pequenos que as etapas 09 a 21 leem (ver item 4)
  saida/                   resultado pronto: os dois arquivos únicos e a versão do site
  testes/                  testes em navegador e resumo dos cenários
```

## 3. Quatro jeitos de usar

**A. Usar pronto, sem rodar nada.**
- `coalizoes/saida/Simulador_de_Coalizoes_2027.html` e `coalizoes/saida/Comissoes_e_Blocos_2027.html` abrem em qualquer navegador, sem internet.
- `coalizoes/saida/site/` é o que vai para um site estático: `coalizoes.html`, `coalizoes.css`, `coalizoes.js`, `comissoes.html`, `comissoes.css`, `comissoes.js` e `data/*.js`.

**B. Refazer as páginas a partir dos dados processados (menos de 1 minuto).**

```bash
cd coalizoes/scripts
python3 18_exportar_dados_site.py                      # dados do simulador
python3 19_montar_site.py --nav ../site/nav_site.html  # arquivo único e versão do site
python3 20_comissoes.py                                # dados das comissões
python3 21_montar_comissoes.py                         # arquivo único e versão do site
```

Para mudar um cenário pronto do simulador: bloco "cenários prontos" de `18_exportar_dados_site.py`. Depois disso, rodar também `20a_taxas_do_simulador.py` (antes da etapa 20), para as comissões usarem as taxas novas.
Para mudar os desenhos de blocos prontos: `PRESETS` e `montar` em `site/comissoes.js`.

**C. Refazer também a base de ministros, o modelo e o histórico (cerca de 2 minutos).**

```bash
cd coalizoes/scripts
python3 09_gabinetes_bruto.py && python3 10_gabinetes.py && python3 11_orcamento.py
python3 12_composicao_2027.py
python3 14_modelo_camara.py && python3 15_modelo_senado.py && python3 14b_efeito_e_choques.py
python3 17_panorama.py
# depois, as quatro etapas do item B (com 20a_taxas_do_simulador.py antes da 20)
```

**D. Do zero, baixando tudo de novo.** `bash coalizoes/scripts/rodar_tudo.sh`. Baixa cerca de 1,5 GB (Dados Abertos da Câmara e do Senado, TSE, SIOP, Wikipédia) e leva mais de uma hora, quase toda no serviço legado da Câmara. Os números podem mudar, porque as fontes são atualizadas.

## 4. O que cada etapa precisa

| Etapas | Fazem | Leem |
|---|---|---|
| 01, 02, 03, 05, 06, 08, 13 | Baixam os dados brutos | Internet |
| 04, 07, 16 | Consolidam votações da Câmara (2003+ e 1991–2022) e do Senado | Brutos pesados (não estão no pacote) |
| 09, 10 | Base de ministros 1995–2026 | `dados/bruto/wiki/`, `dados/bruto/presidencia/` |
| 11 | Orçamento por órgão e pesos das pastas | `dados/proc/orcamento_uo.csv` |
| 12 | Composição do Congresso de 2027 | `dados/proc/eleitos_*`, `dados/bruto/camara/deputados.csv`, `dados/bruto/senado/` |
| 14, 15, 14b | Modelo de apoio (Câmara e Senado) e efeito do ministério | `dados/proc/`, `dados/bruto/camara/votacoesProposicoes-2023..2026.csv` |
| 17 | Panorama histórico 1995–2026 | `dados/proc/` |
| 18, 19 | Dados e páginas do simulador | `dados/proc/`, `dados/ref/`, `dados/bruto/camara/deputados.csv`, `site/` |
| 20a | Taxas de apoio por partido e cenário, lidas da página do simulador | `saida/Simulador_de_Coalizoes_2027.html` (usa Playwright) |
| 20, 21 | Dados e páginas das comissões | `dados/bruto/comissoes/`, `dados/proc/camara_2027.csv`, `saida/coalizoes_dados.js`, `site/` |

A etapa 12 consulta a API do Senado só se faltar algum arquivo `sen_<código>.json`; com o pacote, não acessa a internet.

## 5. Como conferir que saiu igual

```bash
python3 conferir_reproducao.py
```

Compara `coalizoes/dados/proc/` e `coalizoes/saida/` com o `MANIFESTO.json` do pacote. A data de geração gravada nos arquivos e o sufixo `?v=` dos endereços mudam a cada montagem; o conferidor avisa quando a diferença é só essa.

Testes em navegador (opcionais, pedem Playwright):

```bash
cd coalizoes && python3 testes/resumo_cenarios.py     # refaz saida/resumo_cenarios.json
cd testes && python3 teste_pagina.py && python3 teste_comissoes.py
```

`teste_site.py` e a opção `--site` testam a versão do site e pedem uma cópia do `styles.css` do Panorama em `/tmp/sitetest/styles.css`.

## 6. Requisitos

- Python 3 com pandas, numpy, scipy e pyarrow. Testado com Python 3.13.18, pandas 3.0.5, numpy 2.5.3, scipy 1.18.1 e pyarrow 26.0.1 (`pip install -r requirements.txt`). Com outras versões os números devem ser os mesmos, mas a igualdade byte a byte não foi testada.
- Playwright 1.63.0 com Chromium (`playwright install chromium`), só para a etapa 20a e para os testes.
- Nenhuma chave, senha ou credencial. Os downloads usam só a biblioteca padrão do Python.

## 7. Para levar a outro site

- **O que as páginas do site esperam do site hospedeiro:** `styles.css`, `auth.js` (login do Panorama) e `assets/favicon.ico`. O simulador carrega o ECharts 5.5.1 do jsDelivr. Os arquivos únicos não dependem de nada disso.
- **Menu:** `site/nav_site.html` é o menu do Panorama. Em outro site, trocar esse arquivo (a etapa 21 lê sempre ele; a 19 aceita `--nav outro_arquivo.html`). A etapa 19 aceita também `--echarts endereço`.
- **Ordem das folhas de estilo:** `comissoes.css` só tem o que é próprio da página; a base é `coalizoes.css`, que precisa vir antes.
- **Identidade (modelo A · Dois plenários):** variáveis no topo de `site/coalizoes.css` (verde da Câmara `#0E6B45`, azul do Senado `#1B4B9B`, preto `#101513`); letra Archivo (licença OFL, em `site/vendor/`), embutida no CSS na montagem; só tema claro.
- **Endereços:** no Panorama, `/coalizoes` e `/comissoes` são regras de `rewrites` no `vercel.json`.
- **Publicação:** `scripts/publicar_site.sh` é específico do repositório do Panorama (endereço e pasta do clone nas linhas 10 e 11; card e item de menu em `inteligencia.html`). Em outro site, copiar `saida/site/` e adaptar esse script.
- **O que fica no navegador de quem usa:** cenários do simulador (`localStorage`, chave `pe-coalizoes-cenarios`) e desenho de blocos (`pe-comissoes-desenho`).

## 8. O que não está no pacote

- Os dados brutos pesados (1,4 GB): os scripts 01 a 08 baixam de novo.
- O estudo das três identidades visuais (`coalizoes/identidade/`, na pasta de origem).
- O `styles.css` e o `auth.js` do Panorama (estão no repositório do site).
- O histórico de decisões: `CONTEXTO.md` (§0.2 e §30) e os documentos do projeto no Claude (`claude/simulador_coalizoes_2027.md`, `claude/comissoes_e_blocos_2027.md`, `claude/site_novo_identidade_visual.md`).

## 9. Ressalvas

- Os blocos de 2027 e os tamanhos das comissões da Câmara só serão conhecidos em fevereiro de 2027; a página de comissões usa os tamanhos de 2023 e desenhos hipotéticos.
- Pesos das pastas pela LOA 2026; o PLOA 2027 ainda não estava na base aberta do SIOP.
- Método, definições e limites completos: `documentos/SIMULADOR_COALIZOES_2026-11-09.md` e `documentos/COMISSOES_E_BLOCOS_2026-11-19.md`.
