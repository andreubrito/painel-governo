# Comissões e blocos — Congresso de 2027 (19/11/2026)

**Situação em 19/11/2026:** página nova publicada em www.panoramaeleitoral.com.br/comissoes às 20h13 (repo andreubrito/panorama-eleitoral, commit `3b3b5e1`; deploy "plataforma" concluído às 20h17). Ainda não foi vista no ar: a sessão do Chrome no site tinha expirado e o site mandou para a tela de login. A versão do site foi testada localmente com o `styles.css` idêntico ao do repositório. Falta o André abrir a página logado e dar o aval.

Página também publicada no Claude, para teste e compartilhamento pelo André: https://claude.ai/artifact/BuEfx3M5Lg4pgYUJDF17Mz (mesmo código do arquivo único).

Documentos irmãos: `claude/simulador_coalizoes_2027.md` (o simulador, de onde vêm os cenários de coalizão e as taxas de apoio) e `claude/site_novo_identidade_visual.md` (a identidade, modelo A). Registro técnico: `CONTEXTO.md` §0.2 e §30; nota na pasta-mãe: `documentos/COMISSOES_E_BLOCOS_2026-11-19.md`.

Página irmã do simulador de coalizões. Mostra quantas vagas cada bancada leva em cada comissão permanente da Câmara e do Senado eleitos em 2026, conforme os blocos que se formarem. Só fontes públicas.

- Pedido do usuário (19/11/2026): "bolar também cenários de divisão das comissões da Câmara e do Senado, formação de blocos etc., dando uma olhada no regimento de cada Casa, nos tamanhos das bancadas, no histórico. Pode ser uma página a mais nesse site da coalizão. Por exemplo, quantos senadores o PL deverá ter na CCJ do Senado."
- Página: `/comissoes` no site (`coalizoes/saida/site/comissoes.html`), publicada em 19/11/2026. Menu "Comissões" ao lado de "Coalizões", card em Inteligência e link cruzado com o simulador.
- Arquivo único, abre sem internet: `coalizoes/saida/Comissoes_e_Blocos_2027.html`.
- Refazer: `python3 coalizoes/scripts/20_comissoes.py` e `python3 coalizoes/scripts/21_montar_comissoes.py` (ou `rodar_tudo.sh`, que agora inclui as duas etapas).

## 1. O que a página responde

1. Quantas vagas uma bancada tem numa comissão (ex.: PL na CCJ do Senado), com a conta escrita por extenso.
2. Como isso muda com o desenho de blocos: os blocos de hoje, cada bancada por si, dois blocos (coalizão e oposição), três blocos (esquerda, centro e direita), o blocão de 2023 na Câmara, ou um desenho montado à mão, bancada a bancada.
3. Se a coalizão do cenário escolhido (os mesmos cenários do simulador) tem maioria de vagas em cada comissão, e qual o apoio esperado ali numa votação de dificuldade mediana.
4. Quantas presidências de comissão e quantos cargos da Mesa caberiam a cada bloco pela mesma proporcionalidade.
5. O que o bloco muda para cada bancada (vagas com a bancada por si e dentro do bloco).
6. Quem alcança a Maioria, quem consegue requerer CPI sem outros apoios, quais bancadas ficam sem vaga pelo cálculo.
7. Como foi de 2023 a 2026 (aba Histórico) e o que dizem os regimentos (aba Regras e método).

## 2. Regras usadas

- **Constituição, art. 58, § 1º:** representação proporcional dos partidos ou blocos, "tanto quanto possível", na Mesa e em cada comissão.
- **Senado (RISF):** tamanhos das comissões no art. 77 (CCJ e CAE, 27; CI, 23; CAS e CE, 21; CRE, CDH e CSP, 19; as demais, 17 ou 11; 16 comissões, 300 vagas de titular). Contam as bancadas na primeira reunião preparatória, antes da 1ª e da 3ª sessões legislativas (art. 78, parágrafo único). Os líderes fixam a representação numérica (art. 79). Bloco: mínimo de um décimo da Casa, 9 senadores (art. 61); um líder só (art. 62). Presidente e vice eleitos em votação secreta (art. 88). Maioria e Minoria no art. 65.
- **Câmara (RICD):** tamanhos fixados por Ato da Mesa no início da legislatura (art. 25; a página usa o Ato da Mesa nº 11/2023: 30 comissões, 877 vagas). Contam os eleitos pelo resultado final da eleição, sem trocas posteriores (art. 8º, § 4º, e art. 26, § 4º); a distribuição vale pela legislatura (art. 26). Conta do art. 27: deputados ÷ vagas da comissão dá o quociente; bancada ÷ quociente; parte inteira são as vagas; as sobras vão para as maiores frações. Bloco: mínimo de três centésimos, 16 deputados (art. 12, § 3º), comunicado até 1º de fevereiro do primeiro ano (art. 12, § 10). Presidente e três vices por um ano, sem reeleição (art. 39). À exceção do presidente da Câmara, membros da Mesa podem integrar comissões, sem presidi-las (art. 14, § 7º, incluído pela Resolução nº 33/2026).
- **Federações:** atuam como um partido só (Lei nº 9.096/1995, art. 11-A). Entram como uma bancada: PT-PCdoB-PV, União-PP, PSOL-Rede, PRD-Solidariedade, PSDB-Cidadania.

## 3. Método

- **Bancadas de 2027.** Câmara: PL 121; PT-PCdoB-PV 88; União-PP 87; PSD 43; Republicanos 41; MDB 36; Podemos 27; PSB 15; PSOL-Rede 15; PSDB-Cidadania 11; Novo 10; PRD-Solidariedade 7; PDT 6; Avante 5; Missão 1. Senado: PL 28; União-PP 12; PT 10; MDB 8; Republicanos 5; PSD 4; PSB 4; Novo 3; Podemos 2; PSDB 2; PDT 1; Rede 1; mais 1 sem partido. São as mesmas do simulador (`coalizoes_dados.js`, `camara_2027.csv`).
- **Vagas do bloco:** quociente e maiores sobras, com o total da Casa no divisor. **Vagas dentro do bloco:** o mesmo método entre as bancadas do bloco. Empate exato na última sobra: a página dá a vaga à maior bancada, marca a comissão e mostra a faixa no título ("9 ou 10").
- **Bloco abaixo do mínimo regimental:** a página avisa e conta as bancadas em separado.
- **Coalizão:** soma das vagas das bancadas que estão na coalizão do cenário escolhido. **Apoio esperado:** vagas × parcela da bancada que o simulador espera ver votando com o governo numa votação de dificuldade mediana (`dados/bruto/comissoes/taxas_simulador.json`, lido da própria página do simulador por `20a_taxas_do_simulador.py`).
- **Presidências e Mesa:** o mesmo cálculo, com 16 comissões no Senado, 30 na Câmara e 7 cargos titulares em cada Mesa. É referência de partida: dependem de acordo e de eleição.

## 4. Principais resultados (cenário "Continuidade de Lula 3")

| Pergunta | Resultado |
|---|---|
| PL na CCJ do Senado (27 vagas) | 9 ou 10. Com 28 senadores, 28 × 27 ÷ 81 = 9,33: 9 vagas certas e disputa da última sobra. Em bloco com o Novo (31), o bloco leva 10 ou 11 e o PL fica com 9 ou 10. Se o governo formar um bloco único de 45, o PL fica com 9 |
| Comparação com 2025–2026 | O bloco Vanguarda (PL 14 + Novo 1) tem 5 das 27 vagas da CCJ |
| Coalizão na CCJ do Senado | 14 ou 15 das 27 vagas (maioria: 14), mas apoio esperado de 10,5 a 11,2 votos |
| Comissões do Senado com maioria nominal da coalizão | 16 de 16 em todos os desenhos prontos |
| Presidências no Senado, cada bancada por si | PL 6; União-PP 2; PT 2; MDB 2; Republicanos, PSD, PSB e Novo, 1 cada |
| PL na CCJC da Câmara (66 vagas) | 16 (em 2023, com 99 deputados, teve 13) |
| Coalizão na CCJC | 43 das 66 (maioria: 34); apoio esperado de 34,9 |
| Presidências na Câmara, cada bancada por si | PL 7; PT-PCdoB-PV 5; União-PP 5; PSD 3; Republicanos, MDB e Podemos, 2 cada; PSB, PSOL-Rede, PSDB e Novo, 1 cada |
| Outros cenários de coalizão | Com a "Coalizão mínima", a maioria nominal no Senado cai para 2 das 16 comissões (12 das 27 vagas na CCJ); com o "Governo de minoria", nenhuma, nas duas Casas |
| CPI | No Senado (27 assinaturas), PL e Novo somam 31 e requerem sem outros apoios. Na Câmara (171), PL, Novo e Missão somam 132 e precisam de mais 39 |
| Efeito do bloco | Juntar frações rende vagas ao bloco, mas a divisão interna favorece os pequenos: no Senado, com os blocos de hoje, o PL cai de 107 para 98 vagas no total das 16 comissões, porque o Novo leva uma em quase todas |

Leitura: a coalizão nominal tem maioria de vagas em todas as comissões das duas Casas. O apoio esperado conta outra história. No Senado, fica de 1,2 a 3,5 votos abaixo da maioria em todas as 16 comissões, em todos os desenhos prontos. Na Câmara, fica rente à linha em todas (de 0,8 abaixo a 0,9 acima); na CCJC, 34,9 para uma maioria de 34. O ponto fraco do governo nas comissões é o mesmo do Plenário: o Senado.

## 5. Conferência com o passado

- **Senado 2025–2026:** cinco blocos registrados em fevereiro de 2025 (Democracia 25, Resistência Democrática 18, Vanguarda 15, Pelo Brasil 13, Aliança 10). O cálculo reproduz 16 das 16 comissões; em CCJ e CAE houve empate na última sobra, e cada comissão deu a vaga a um bloco diferente.
- **Câmara 2023:** blocão de 496 dos 513 deputados, PSOL-Rede 14, Novo 3 (Ato da Mesa nº 11/2023). O cálculo acerta a divisão entre os três em 27 das 30 comissões e a divisão dentro do blocão em 22; no total, 14 das 877 vagas ficaram com bancada diferente.
- **Presidências na Câmara em 2025 (cálculo × real):** PL 6 × 5; PT-PCdoB-PV 5 × 6; União 3 × 3; PP 3 × 2; MDB 3 × 2; PSD 3 × 2; Republicanos 2 × 2; os pequenos (Avante, Solidariedade, PRD) levaram uma cada por acordo.
- **CCJ da Câmara:** PT em 2023 (Rui Falcão), PL em 2024 (Caroline de Toni), União em 2025 (Paulo Azi). **Senado 2023–2024:** todas as presidências com apoiadores de Rodrigo Pacheco; o bloco do PL ficou sem nenhuma.

## 6. Limites

- Os blocos de 2027 só serão conhecidos em fevereiro. Os desenhos prontos são hipóteses de trabalho.
- A Mesa da Câmara pode mudar o número e o tamanho das comissões; o Senado pode fazê-lo por resolução.
- Não entram as opções do art. 27, § 2º, da Câmara nem as trocas de vagas entre líderes.
- A regra das federações é aplicada ao pé da letra; no Senado de 2025–2026, União e PP estavam em blocos diferentes.
- Comissões mistas (CMO) e temporárias ficaram de fora.
- A API da Câmara não serve para o histórico de presidentes de comissão (faltam 36 de 120 e o partido vem o atual): usou-se a Agência Câmara.

## 7. Arquivos

| Arquivo | Papel |
|---|---|
| `coalizoes/scripts/20_comissoes.py` | Monta `saida/comissoes_dados.js` (`window.__APL_COMISSOES__`) e confere o método com 2023 e 2025 |
| `coalizoes/scripts/20a_taxas_do_simulador.py` | Lê as taxas de apoio por partido e cenário na página do simulador (Playwright) |
| `coalizoes/scripts/21_montar_comissoes.py` | Gera o arquivo único e `saida/site/comissoes.html`, `.css`, `.js`, `data/comissoes_dados.js` |
| `coalizoes/site/comissoes.template.html`, `comissoes.css`, `comissoes.js` | Fontes da página; reaproveita `coalizoes.css` (identidade do modelo A) |
| `coalizoes/dados/bruto/comissoes/` | Regimentos, Ato da Mesa nº 11/2023, Dados Abertos das duas Casas; `LEIAME.txt` descreve cada arquivo |
| `coalizoes/testes/teste_comissoes.py` | Teste em Chrome headless (arquivo único e `--site`): somas por comissão em todos os desenhos, desenho próprio guardado, abas, larguras de 390 a 1.920 px |
| `coalizoes/scripts/publicar_site.sh` | Passou a levar também a página de comissões, a rota `/comissoes`, o item de menu e o card em Inteligência |

O desenho de blocos montado à mão fica no navegador de quem usa (`localStorage`, chave `pe-comissoes-desenho`).

## 8. Fontes

Constituição Federal, art. 58, § 1º. Regimento Interno do Senado Federal (Resolução nº 93/1970), texto compilado. Regimento Interno da Câmara dos Deputados (Resolução nº 17/1989), atualizado até a Resolução nº 34/2026. Câmara dos Deputados, Ato da Mesa nº 11/2023, Anexos I e II. Dados Abertos do Senado (comissões, composição, blocos) e da Câmara (órgãos). Agência Senado, 5/2/2025 e 8/3/2023. Agência Câmara, 19/3/2025. TSE, resultados de 2022 e 2026.

## 9. Pendências

- Conferência visual de `/comissoes` no ar, com sessão logada, e aval do André.
- Refazer em fevereiro de 2027, com os blocos registrados e o Ato da Mesa da nova legislatura (número e tamanho das comissões da Câmara).
- Sublink "Comissões" nos menus das outras páginas da camada Inteligência (hoje só em `inteligencia.html`, `coalizoes.html` e `comissoes.html`).
- Extensões possíveis, não pedidas: comissões mistas (CMO), suplências, CPIs, comissões especiais e relatorias.
