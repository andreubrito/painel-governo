# Simulador de coalizões do 4º mandato (09/11/2026; modelo A no ar desde 13/11/2026)

**Situação em 13/11/2026:** no ar em www.panoramaeleitoral.com.br/coalizoes, no **modelo A · Dois plenários** (publicado às 12h13, commit `c1c0149`). Na tarde do mesmo dia, a pedido do André, os indicadores ganharam explicação completa na Metodologia e o quadro "Quanto vale entrar no ministério" do Histórico foi refeito (commit `377a20d`, 13h37; deploy às 13h46; conferido no ar pelo Chrome com a sessão dele). Falta o André ver e dar o aval.

**19/11/2026:** o site ganhou a página irmã **Comissões e blocos** (`/comissoes`, commit `3b3b5e1`), com a divisão das vagas das comissões da Câmara e do Senado por bancada e por desenho de blocos. Ela usa os mesmos cenários de coalizão e as mesmas taxas de apoio do simulador. Ver `claude/comissoes_e_blocos_2027.md`. No simulador, só mudaram o subtítulo (link "Veja também: Comissões e blocos", na versão do site) e o menu (item "Comissões"); motor, dados e arquivo único ficaram iguais.

**Histórico:** primeira publicação em 09/11/2026, às 22h22 (repo andreubrito/panorama-eleitoral, commit `cff1fff`). Redesenho publicado em 10/11/2026, às 11h44 (commit `7a321da`), depois de o André achar os hemiciclos "muito ruins, feios" e a página "poluída". Modelo A publicado em 13/11/2026, às 12h13 (commit `c1c0149`). Indicadores e quadro do ministério em 13/11/2026, às 13h37 (commit `377a20d`). Nas duas publicações de 13/11 só mudaram `coalizoes.html`, `coalizoes.css` e `coalizoes.js`. Card "Simulador de coalizões" e sublink "Coalizões" em Inteligência.

Pedido do André: testar composições do novo governo Lula — ministérios por partido e coalizão na Câmara e no Senado — com panorama histórico de coalizões, ministérios, bancadas, peso orçamentário das pastas e relação entre participação no governo e voto. Só fontes públicas. A ideia central é a equipe criar os próprios cenários.

## Onde está

- Pasta `coalizoes/` na pasta-mãe: `scripts/` (01–19 do simulador; 20, 20a e 21 da página de comissões; `rodar_tudo.sh`, `publicar_site.sh`), `dados/proc/`, `site/`, `saida/`, `testes/`, `identidade/`, `README.md`.
- Arquivo único: `coalizoes/saida/Simulador_de_Coalizoes_2027.html`.
- Versão do site: `coalizoes/saida/site/` (`coalizoes.html`, `coalizoes.css`, `coalizoes.js`, `data/coalizoes_dados.js`).
- Nota metodológica: `documentos/SIMULADOR_COALIZOES_2026-11-09.md`. Registro técnico: `CONTEXTO.md` §0.2 e §30.
- Para republicar depois de regerar: `bash coalizoes/scripts/publicar_site.sh` no Mac (`--simular` mostra o que mudaria; a mensagem do commit pode vir de `COALIZOES_MSG` ou de um arquivo em `COALIZOES_MSG_ARQ`). O clone leva de 1 a 2 minutos e o deploy, de 4 a 9. Desde 19/11/2026 o mesmo script leva também a página de comissões.
- Página do modelo A publicada no Claude, para teste e compartilhamento pelo André: https://claude.ai/artifact/XcLz6fsRpQzFSicq3t6sw5 (mesmo código do arquivo único; atualizada junto com o site).
- Versões anteriores dos fontes, na raiz da pasta-mãe: `_to_delete/coalizoes_site_v1.1_2026-11-13/` (redesenho de 10/11), `_to_delete/coalizoes_site_modeloA_2026-11-13_antes_indicadores/` (modelo A como entrou no ar) e `_to_delete/coalizoes_antes_comissoes_2026-11-19/` (arquivos alterados para receber a página de comissões).

## O que a página faz

- **Simulador:** cada pasta recebe um partido (ou fica sem partido); dá para criar, dividir, fundir e remover pastas, indicar titular parlamentar (o suplente assume a cadeira) e distribuir automaticamente pela bancada ou pelos votos entregues. Modo "só ministérios" ou "completo" (2º escalão e cargos do Legislativo).
- **Votação em teste:** quórum (maioria simples, 257/41, 308/49, manter veto, barrar 1/3, barrar 2/3) e dificuldade (fácil, mediana, difícil, muito difícil ou "como a votação X" de 2023–2026).
- **Resultado por Casa:** base nominal, votos esperados com faixa de 80%, chance de alcançar o quórum, hemiciclo por parlamentar; tabela por partido com peso, cadeiras, desvio, votos, retorno e poder (Banzhaf); coalescência simples e ponderada, amplitude ideológica, necessidade de coalizão.
- **Cenários prontos:** continuidade de Lula 3, desenho noticiado (nov/2026), coalizão mínima, coalizão ampla, governo de minoria, repartição pela fidelidade. Cenários do usuário ficam no navegador e podem ser exportados e importados em JSON.
- **Comparar cenários**, **Histórico 1995–2026** (38 coalizões, governismo por partido e mandato, vitórias por ano, pastas por partido, orçamento, efeito do ministério) e **Metodologia**.

## Modelo A · Dois plenários (no site desde 13/11/2026)

Nasceu do estudo de identidade para o site novo (ver `claude/site_novo_identidade_visual.md`). O André pediu o modelo completo, testou a página publicada no Claude e mandou transformar a página do site nessa versão. Dados, modelo e ferramentas são os mesmos; mudam a aparência e a ordem da tela.

- **Identidade:** o verde da Câmara e o azul do Senado são o código da página; preto para o resto. Letra Archivo (licença OFL), embutida na folha de estilo. Cantos retos, sem cartões. Só tema claro.
- **Apoio no Congresso em largura total**, logo abaixo do cenário, com Câmara e Senado lado a lado. Sobre as cadeiras correm dois arcos na mesma escala: o grosso mostra os votos esperados (com a faixa de 80% em linha fina) e o fino, a base nominal. Um traço marca o quórum. O número de votos fica no centro. Cada hemiciclo se apoia numa placa da cor da Casa, com a conta "sobram 13 votos" ou "faltam 7 votos", a chance, a faixa, os votos contra, os ausentes e a base nominal.
- **Todos os tipos de votação no desenho:** em maioria simples aparecem os arcos do governo (da esquerda) e dos votos contra (da direita); em veto, CPI e impeachment, o arco e o número do centro são os votos contra, e o traço marca o quórum da oposição.
- **Parte de baixo:** Esplanada e Indicadores da coalizão à esquerda; Partido a partido à direita. A lista da Esplanada abre com os 10 maiores ministérios e um atalho para os demais cargos. As ferramentas (distribuir, criar pasta, ajustar pesos, edição de cada pasta) abrem dentro da própria coluna.
- **Barra fixa** com o resultado da Câmara e do Senado quando os hemiciclos saem da tela.
- **Abas com endereço próprio** (`#comparar`, `#historico`, `#metodologia`). Gráficos nas cores da identidade.
- **Exportar e importar:** no site e no arquivo único, exportar baixa o arquivo `.json`; há também "Importar de texto colado". Na página publicada no Claude, o download passa pela confirmação do Claude.
- **No site:** a barra de navegação do Panorama e o login continuam; a barra foi redesenhada nas cores do modelo. A página não tem mais modo escuro. Os cenários que cada pessoa salvou no navegador continuam valendo.
- **Fontes do modelo:** `coalizoes/site/coalizoes.template.html`, `coalizoes.css`, `coalizoes.js` e `site/vendor/archivo-variable.woff2`; montagem em `scripts/19_montar_site.py`; testes em `testes/teste_pagina.py` (arquivo único) e `testes/teste_site.py` (versão do site, com a folha de estilo real).
- **Conferido antes de publicar:** 132 comparações de números com o resumo dos cenários, sem diferença; cada ferramenta e cada aba em teste automático, no arquivo único e na versão do site com o `styles.css` real, sem erro de console e sem estouro de largura de 390 a 1920 px.
- **Conferido no ar (13/11, 12h23):** página nova carregada com a sessão do André; 513 e 81 cadeiras nos hemiciclos, 270 e 34 votos no cenário Continuidade de Lula 3; troca de quórum (PEC, veto) recalculando; os cinco gráficos do Histórico e o de Comparar desenhados; sem erro de console e sem estouro de largura.

## Como ler o hemiciclo (explicado ao André em 13/11)

- **Ponto forte e ponto pálido.** Cada ponto é um parlamentar. O modelo dá a cada um a chance de estar presente e a de, presente, votar com o governo; a soma do partido dá os votos esperados dele. A página pinta em cor forte esse número de pontos, começando pelos parlamentares mais prováveis, e deixa pálidos os demais (votos contra e ausências). No cenário Continuidade de Lula 3, em maioria absoluta de dificuldade mediana: PT 58 de 70 (os 12 pálidos são ausência), PP 23 de 41, PL 14 de 121. Ponto forte não é previsão do voto daquele parlamentar.
- **Arcos.** São uma régua de 0 ao total de cadeiras, dobrada sobre o hemiciclo a partir da esquerda: arco grosso = votos esperados; linha fina na ponta = faixa de 80%; traço = quórum; arco preto fino, por fora = base nominal.
- O André achou a legenda dos arcos "meio confusa". Foi oferecido escrever os rótulos no próprio desenho; ele ainda não respondeu.

## Indicadores e efeito do ministério (13/11/2026, à tarde)

Pedido do André: explicação "mais detalhada e didática" dos indicadores, dizendo "o que é, como é, de quem é, como se usa, como foi usado"; e melhora considerável do quadro "Quanto vale entrar no ministério", que ele achou confuso.

- **Metodologia, item 8.** Três fichas, cada uma com o que é, de quem é, como se calcula, exemplo numérico, como ler, como foi usado na literatura e como entra no simulador:
  - *Coalescência:* Amorim Neto (Dados, 2000), sobre o índice de proporcionalidade de Rose (1984). 100 − ½ × soma das diferenças entre a fatia das pastas e a fatia das cadeiras da coalizão; pastas sem partido contam como bloco sem cadeiras. A "coalescência ponderada" é variação desta ferramenta, pelo peso das pastas.
  - *Necessidade de coalizão:* Power (2010); Chaisty, Cheeseman e Power (2014, 2018). Número efetivo de partidos (Laakso e Taagepera, 1979) × % de cadeiras fora do partido do presidente ÷ 10. Câmara de 2027: 8,8 × 86,4 ÷ 10 = 76.
  - *Poder:* índice de Banzhaf (1965; antes, Penrose, 1946; depois, Coleman, 1971). Fatia de cada partido nas situações em que ele é decisivo para o quórum. Câmara de 2027, quórum de 257: PL com 23,6% das cadeiras e 28,9% do poder; PT com 13,6% e 12,6%. Limite: supõe combinações igualmente prováveis e partidos coesos (crítica de Gelman, Katz e Bafumi, 2004); não entra na estimativa de votos.
  - Lista das outras medidas da tela (amplitude ideológica, pastas sem partido, desvio, retorno), tabela com a média de cada mandato de 1995 a 2026 mais a Câmara de 2027, e 12 referências completas.
- **Histórico, "Quanto vale entrar no ministério".** Frase-síntese ("Ganhar uma pasta muda pouco o voto de um partido: +2,6 pontos, em média"); desenho com duas linhas na mesma escala (partidos diferentes: 41,9% sem pasta e 76,8% com pasta, 35 pontos de distância; o mesmo partido: +2,6, com a margem de erro desenhada); explicação de por que a distância é grande e o efeito é pequeno; tabela dos seis recortes, com as colunas agrupadas e o efeito e a margem desenhados em cada linha; ficha "Como ler cada medida"; "Como a conta é feita" e a ressalva de que é associação, não prova de causa. Os números são os mesmos de antes.
- **Atalhos entre abas:** "Como ler os indicadores" no quadro de indicadores do simulador; do item 4 da Metodologia para o quadro do ministério; do quadro "Todas as coalizões" para o item 8.
- **Conferência:** motor e dados inalterados (132 números conferidos, sem diferença); teste automático com 13 passos, no arquivo único e na versão do site, sem falha; no ar às 13h48, com as três fichas, a tabela por mandato, o quadro novo, os atalhos e os cinco gráficos, sem erro de console.

## Resultados (votação de dificuldade mediana)

| Cenário | Base nominal Câm./Sen. | Votos Câmara | Chance de 257 | Votos Senado | Chance de 41 |
|---|---|---|---|---|---|
| Continuidade de Lula 3 | 331 / 45 | 270 ± 22 | 79% | 33,5 ± 6,6 | 9% |
| Desenho noticiado | 358 / 47 | 272 ± 22 | 81% | 33,7 ± 6,5 | 9% |
| Coalizão mínima | 271 / 35 | 266 ± 22 | 70% | 32,5 ± 6,5 | 6% |
| Coalizão ampla | 381 / 49 | 273 ± 22 | 83% | 34,0 ± 6,6 | 10% |
| Governo de minoria | 124 / 16 | 257 ± 24 | 51% | 31,2 ± 6,6 | 4% |

- A composição do Congresso pesa mais que a partilha de pastas: 16 votos na Câmara e 3 no Senado separam o governo de minoria da coalizão mais ampla.
- O Senado é o gargalo (PL com 28 cadeiras). PEC só passa em pauta fácil. Vetos ficam protegidos pela Câmara.
- Ter ministério move pouco o voto: 0,63 logit em Lula 3 (IC 90% 0,18–0,90); +2,6 p.p. no painel histórico 1995–2026 (margem de −0,6 a +5,8), contra 35 pontos de distância entre partidos com e sem pasta.

## Decisões e limites

- Congresso de 2027: 513 eleitos (TSE) e 81 senadores, já com os suplentes de Moro, Cleitinho e Omar Aziz, eleitos governadores (Senado: PL 28, PT 10, MDB 8, União 6, PP 6, Republicanos 5, PSB 4, PSD 4, Novo 3, PSDB 2, Podemos 2, PDT 1, Rede 1, sem partido 1).
- Pesos das pastas pela LOA 2026, dotação inicial; o PLOA 2027 ainda não está na base aberta do SIOP.
- No "desenho noticiado", só o número de pastas por partido vem da imprensa; as pastas são hipotéticas.
- 29 de 1.681 proposições não vieram do serviço legado da Câmara (PEC 33/1995 entre elas); afeta só a série histórica.
- Partido dos ministros de Lula 1–2 codificado à mão.
- Os índices históricos de coalescência e de necessidade de coalizão foram recalculados com a base de ministros da página; não são os números publicados pelos autores.
- O mapa de apoio parlamentar da SRI não foi usado (só fontes públicas).

## Pendências

- Aval do André para o modelo A no ar e para as explicações novas.
- Rótulos escritos no próprio desenho dos arcos do hemiciclo (oferecido em 13/11, sem resposta).
- O modelo A não tem versão escura.
- Commit desta frente no repositório local da pasta-mãe (o `git add` travou no OneDrive em 09/11; nada foi commitado).
- Sublinks "Coalizões" e "Comissões" nos menus das outras páginas da camada Inteligência.
- PLOA 2027 quando sair no SIOP; refazer a composição depois da posse (fev/2027).
