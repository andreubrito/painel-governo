# Território e estudos — o que são e o que o painel reaproveita

Dois conjuntos ficam fora do GitHub e moram só no Mac: o projeto do Território e os estudos de `analises/`. São eleitorais e, pela premissa atual, não entram no painel. O que interessa ao painel é o que eles ensinaram sobre bases públicas por município: as chaves, as fontes e as armadilhas.

## O projeto do Território

| Item | Valor |
|---|---|
| Onde | `~/Downloads/dados_eleitorais_tse`, fora do OneDrive, sem git |
| Tamanho | Cerca de 4,9 GB |
| Conteúdo | Cinco eleições presidenciais (2006 a 2022) no nível da seção eleitoral, com geolocalização e contexto socioeconômico; em outubro de 2026 recebeu os dados de 2026 |
| Unidades | 69.759: Brasil, UFs, 5.840 municípios e 63.890 bairros |
| Saídas | `painel_eleitoral_2006_2022.html` (arquivo único, 20 MB, 9 abas), `painel_estrategico_2006_2022.html` e o `territorio.html` do site |
| Documentação | `04_docs/README.md` e `consultas_exemplo.sql` |

Pastas: `00_scripts` (54 arquivos), `01_raw`, `02_parquet`, `03_geo`, `04_docs`, `05_agregado`, `06_censo`, `07_municipio`, `08_painel_v2`.

O `territorio.html` do Panorama é gerado por `161_montar_web_v2.py --site` e não se edita à mão. Os dados dele estão em `data/painel_territorio_dados_*.js` e `painel_territorio_mapa_*.js` no repositório do site.

Tabelas prontas em `05_agregado/`: `contexto_municipal.parquet`, `censo_unidade.parquet`, `atributos_unidade.parquet`, `participacao.parquet` e `mapa_pontos.parquet`, entre outras.

### Fontes de contexto municipal já testadas

| Dado | Fonte | Como puxar |
|---|---|---|
| Censo 2022 por setor | IBGE | `ftp.ibge.gov.br/Censos/Censo_Demografico_2022/Agregados_por_Setores_Censitarios/Agregados_por_Setor_csv/` |
| PIB municipal, 2002 a 2023 | IBGE, API de agregados | Tabela 5938 |
| Religião, Censo 2022 | IBGE, API de agregados | Tabela 10198; a consulta nacional falha, é preciso quebrar por UF |
| CadÚnico e Bolsa Família, desde 2003 | MDS | `aplicacoes.mds.gov.br/sagi/servicos/misocial` |
| Malha municipal 2022 | IBGE | `geoftp.ibge.gov.br`, pasta `malhas_municipais/municipio_2022/Brasil/BR/` |

Não há renda por setor no Censo 2022; o saneamento faz esse papel. O IDHM foi descartado porque o Atlas Brasil estava fora do ar.

## Os estudos de `analises/`

São 21 pastas, 2.989 arquivos e 3,2 GB, quase tudo fora do git da pasta-mãe. Cada pasta tem scripts numerados, dados e a entrega em PDF ou HTML.

| Pasta | Tamanho | Assunto |
|---|---|---|
| `analise_final_1t_2026_dialogo_modelos` | 1,2 GB | Relatório final do 1º turno, feito em diálogo entre dois modelos de IA |
| `base_municipal_1t_2026` | 660 MB | Votação do 1º turno por município, com dados do IBGE |
| `comparativo_segmentos_2022x2026` | 595 MB | Pesquisas por segmento do eleitorado; gera o comparador do site |
| `dentro_das_cidades` | 201 MB | Geografia do voto dentro das grandes cidades e regiões metropolitanas |
| `ceara_fichas_municipios` | 72 MB | Fichas dos 184 municípios do Ceará |
| `abstencao_voto_local_2022_2026` | 66 MB | Abstenção por local de votação |
| `empreendedores_voto_2026` | 61 MB | Voto e presença de empreendedores |
| `cruzamentos_perfil` | 47 MB | Voto cruzado com o perfil dos locais |
| `abstencao_brancos_nulos_1t_2026` | 36 MB | Abstenções, brancos e nulos |
| `abstencao_perfil_2022_2026` | 34 MB | Perfil de quem faltou |
| `apuracao_presidente_2026` | 25 MB | Tabela de acompanhamento da apuração |
| `lula_2022_2026_municipios` | 19 MB | Variação por município, com CLT, agro e CadÚnico |
| `cadunico_por_zona` | 16 MB | CadÚnico por zona eleitoral em 159 cidades |
| `porte_por_uf` | 16 MB | Resultado por porte de município e UF |
| `as_711_cidades_que_viraram` | 11 MB | Cidades que mudaram de lado |
| `dentro_das_grandes_cidades` | 11 MB | Primeira versão do estudo intraurbano |
| `nordeste_lula_municipios` | 7 MB | Municípios do Nordeste |
| `ceara_lula_municipios` | 4 MB | Lista por município do Ceará |
| `vies_institutos` | 4 MB | Viés dos institutos de pesquisa |
| `previsao_x_resultado_1t_2026` | 2 MB | Previsão do modelo contra o resultado |
| `acesso_site_2026-09` | 1 MB | Uso do site de junho a setembro |

As descrições acima vêm do nome das pastas e das notas do projeto; o LEIA-ME de cada estudo é a referência. Os LEIA-ME que puderam ser copiados estão em `anexos/projeto_antigo/pasta_mae/analises/`; as notas do projeto antigo sobre cada estudo, em `anexos/projeto_antigo/projeto_claude/`.

## Roteiro de importação

**Papel no projeto novo:** fonte de método e de chaves. Nenhum estudo vira página do painel.

1. **Trazer o método, não os arquivos.** O que o painel precisa para a ficha do município (população, PIB, CadÚnico, Bolsa Família, indicadores do Censo) deve ser coletado de novo, por um coletor do próprio painel, direto das fontes da tabela acima. Fica com origem clara e atualização própria.
2. **Reaproveitar as chaves.** A correspondência entre o código de município do TSE e o do IBGE (7 dígitos) e a hierarquia UF, município e bairro já estão resolvidas na base do Território. Na primeira thread sobre municípios, pedir ao André a tabela de correspondência ou gerá-la a partir das fontes do TSE.
3. **Usar o resultado oficial só como contexto.** A ficha do parlamentar prevê os municípios de maior votação. Isso vem do resultado oficial do TSE e não das análises. O LEIA-ME de `base_municipal_1t_2026` diz o que a base cobre.
4. **Preservar o código do Território.** O projeto não tem git. Sugestão: um repositório privado só com `00_scripts` e `04_docs`. Como os arquivos estão no Mac, isso pede uma thread com "Work locally" ou uma sessão com a pasta conectada.
5. **Deixar os dados onde estão.** Os 4,9 GB do Território e os 3,2 GB de estudos não vão para o GitHub. Se uma tabela agregada for necessária, ela sobe sozinha para o armazenamento de dados do painel.

## Armadilhas já pagas

1. O servidor de arquivos do TSE bloqueia `curl` e `wget`. O que funcionou foi `curl_cffi` com `impersonate="chrome"`.
2. O perfil de comparecimento e abstenção de 2022 vem duplicado; o de 2014 e o de 2018, não.
3. Em 2014 e 2018 o arquivo `_BRASIL` vem junto com os arquivos por UF, e os por UF omitem o DF em 2018.
4. Uma seção pode ter duas linhas na geografia. Sem escolher uma só, a junção duplica votos.
5. Junção interna com a geografia derruba eleitores nos agregados. Usar junção à esquerda.
6. O IBGE suprime células por sigilo ("X"). Numerador e denominador precisam andar juntos, ou a razão passa de 100%.
7. O MDS usa código do IBGE de 6 dígitos; o IBGE usa 7. O campo do Bolsa Família muda de nome ao longo da série.
8. O valor adicionado da indústria é negativo em alguns municípios. É dado real.
9. O eleitor vota onde se alistou, não onde mora. O setor censitário do local de votação não é onde os eleitores moram.
10. Três scripts de `analises/` só rodam em Python 3.12 ou mais novo; o Mac tem 3.9.6.
