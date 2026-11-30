# coalizoes/ — Simulador de coalizões e página Comissões e blocos (nov/2026)

Base de dados, modelo e página do simulador de coalizões do 4º mandato. Notas: `documentos/SIMULADOR_COALIZOES_2026-11-09.md` e `documentos/COMISSOES_E_BLOCOS_2026-11-19.md`.

| Pasta | Conteúdo |
|---|---|
| `scripts/` | Pipeline numerado (01–19 do simulador; 20, 20a e 21 da página de comissões) e `rodar_tudo.sh`; `publicar_site.sh` leva as duas páginas ao site |
| `dados/proc/` | Tabelas consolidadas: votações, votos, gabinetes, orçamento, composição de 2027, modelo, histórico |
| `dados/ref/` | Ideologia dos partidos e classificação/cores usadas no site |
| `dados/bruto/comissoes/` | Regimentos, Ato da Mesa nº 11/2023 e Dados Abertos usados na página de comissões (ver `LEIAME.txt`) |
| `site/` | Fontes das páginas: `coalizoes.template.html`, `coalizoes.css`, `coalizoes.js`, `comissoes.template.html`, `comissoes.css`, `comissoes.js`, `nav_site.html`, `vendor/` |
| `saida/` | `Simulador_de_Coalizoes_2027.html` e `Comissoes_e_Blocos_2027.html` (arquivos únicos) e `site/` (arquivos para o repositório do site) |
| `testes/` | Testes funcionais em navegador (`teste_pagina.py`, `teste_site.py`, `teste_comissoes.py`) e resumo dos cenários |

Os dados brutos do simulador (1,4 GB) não estão aqui; `rodar_tudo.sh` baixa de novo. Os da página de comissões (5 MB) estão. Requisitos: Python 3 com pandas, numpy, scipy e pyarrow; Playwright para os testes e para `20a_taxas_do_simulador.py`.

Para mudar um cenário pronto, editar `scripts/18_exportar_dados_site.py` (bloco "cenários prontos") e rodar as etapas 18 e 19.

Para refazer só a página de comissões: `python3 scripts/20_comissoes.py` e `python3 scripts/21_montar_comissoes.py` (depois da etapa 19). Os desenhos de blocos prontos ficam em `site/comissoes.js` (`PRESETS` e `montar`).
