# Simulador de coalizões do 4º mandato — nota metodológica (09/11/2026)

Ferramenta para testar desenhos de governo em 2027: quem recebe cada pasta e quantos votos isso tende a render na Câmara e no Senado eleitos em 2026. Só fontes públicas.

- Página: `coalizoes/saida/site/` → `/coalizoes` no site (publicada em 09/11/2026; interface redesenhada em 10/11/2026 e trocada pelo modelo A da identidade nova em 13/11/2026, sempre com os mesmos dados e o mesmo modelo). A aba Metodologia da página traz, no item 8, a ficha completa de cada indicador (o que é, autoria, cálculo, exemplo, leitura e uso), e a aba Histórico explica cada medida do quadro “Quanto vale entrar no ministério”.
- Arquivo único, abre sem internet: `coalizoes/saida/Simulador_de_Coalizoes_2027.html`.
- Tudo se refaz com `bash coalizoes/scripts/rodar_tudo.sh`.
- Página irmã, desde 19/11/2026: **Comissões e blocos** (`/comissoes`), com a divisão das vagas das comissões da Câmara e do Senado por bancada e por desenho de blocos; usa os mesmos cenários de coalizão e as mesmas taxas de apoio. Nota: `documentos/COMISSOES_E_BLOCOS_2026-11-19.md`.

## 1. O que a ferramenta responde

Dada uma votação de certa dificuldade, quantos votos o governo tende a ter em cada desenho de coalizão, com faixa de incerteza, e qual a chance de alcançar o quórum. Ela não prevê o resultado de uma votação específica: a dificuldade é escolha de quem usa (um nível — fácil, mediana, difícil — ou "como a votação X" de 2023–2026).

## 2. Principais resultados

| Cenário | Base nominal (Câmara / Senado) | Votos na Câmara, votação mediana | Chance de 257 | Votos no Senado | Chance de 41 |
|---|---|---|---|---|---|
| Continuidade de Lula 3 | 331 / 45 | 270 ± 22 | 79% | 33,5 ± 6,6 | 9% |
| Desenho noticiado (nov/2026) | 358 / 47 | 272 ± 22 | 81% | 33,7 ± 6,5 | 9% |
| Coalizão mínima | 271 / 35 | 266 ± 22 | 70% | 32,5 ± 6,5 | 6% |
| Coalizão ampla | 381 / 49 | 273 ± 22 | 83% | 34,0 ± 6,6 | 10% |
| Governo de minoria | 124 / 16 | 257 ± 24 | 51% | 31,2 ± 6,6 | 4% |

Faixas de 80%. "Votação mediana" = dificuldade mediana das votações contestadas de 2023–2026.

1. **A composição do Congresso pesa mais que a partilha de pastas.** Entre o governo de minoria e a coalizão mais ampla, a diferença é de cerca de 16 votos na Câmara e 3 no Senado.
2. **O Senado é o gargalo.** Com 28 senadores do PL, o governo fica abaixo de 41 votos numa votação mediana em todos os cenários.
3. **PEC exige pauta fácil.** A chance de 308 votos na Câmara numa votação mediana é de no máximo 2%. Uma votação com o perfil do 1º turno da reforma tributária de 2023 (382 votos) renderia cerca de 295 em 2027.
4. **Vetos estão protegidos pela Câmara.** Numa votação difícil, a oposição chega a 44–47 votos no Senado (precisa de 41), mas a 166–188 na Câmara (precisa de 257).
5. **Ter ministério muda pouco o voto.** Em Lula 3, a entrada de PP e Republicanos (set/2023) e a saída do União (dez/2025) movem a propensão do partido em 0,63 na escala logit (IC 90%: 0,18 a 0,90), algo como 10–15 pontos numa votação dividida. No painel histórico de partidos, o efeito médio é de +2,6 p.p. (1995–2026) e +3,9 p.p. em Lula 3, com intervalos que encostam em zero.

## 3. Dados

| Base | Fonte | Cobertura |
|---|---|---|
| Votações da Câmara, com orientação do Governo | Serviço legado (SitCamaraWS) e Dados Abertos | 1995–2018 (legado) e 2019–2026 (arquivos anuais) |
| Votações do Senado | API de Dados Abertos (`/votacao`, orientações de bancada, lideranças) | 1995–2026 |
| Eleitos em 2026, com suplentes | Servidor de resultados do TSE | 513 deputados, 54 senadores, governadores |
| Senadores com mandato até 2031 | API do Senado | 27 cadeiras, com suplentes |
| Ministros | Listas de gabinete (pt.wikipedia) para FHC, Dilma, Temer, Bolsonaro e Lula 3; Biblioteca da Presidência (datas) para Lula 1–2 | 582 registros, 1995–2026 |
| Orçamento | SIOP (SPARQL), por órgão, UO, GND e resultado primário | 2000–2026 |
| Ideologia | Bolognesi, Ribeiro e Codato (2023), Tabela 1 | 35 partidos, escala 0–10 |

Arquivos em `coalizoes/dados/proc/`. Os brutos (1,4 GB) não foram copiados: os scripts os baixam de novo.

## 4. Definições

- **Votação contestada:** nominal de Plenário em que o lado minoritário teve ao menos 10% dos votos sim e não.
- **Posição do governo:** orientação do Líder do Governo. Na falta, voto do Líder do Governo (Senado) ou maioria do partido do presidente. No Senado, as três medidas concordam em 96,5% a 99,1% das votações em que coexistem.
- **Votar com o governo:** voto igual à posição do governo. Abstenção e obstrução contam como não acompanhar; ausência entra na taxa de presença.
- **Coalizão:** partidos com titular de pasta na data; a federação conta como uma bancada.

## 5. Modelo

P(parlamentar *i* vota com o governo na votação *v*) = logística(θᵢ − dᵥ).

- θ estimado por máxima verossimilhança penalizada, com encolhimento para a média do partido. Câmara: 678 votações, 644 deputados, 275.626 votos; acerto de 89,4%. Senado: 88 votações, 104 senadores; acerto de 85%.
- Dos 513 eleitos, 309 têm θ próprio (25 ou mais votos em 2023–2026). Os outros 204 recebem a média do partido na UF, encolhida para a região e o país.
- Senado: 39 senadores com θ próprio, 18 com a posição relativa que tinham como deputados, 24 pela média do partido.
- Presença: taxa individual nas votações contestadas.
- Cenário: θ do partido muda em β × (situação no cenário − fração de 2023–2026 em que o partido teve pasta). β padrão = 0,63 nas duas Casas, ajustável.
- Incerteza: variância binomial dos votos individuais mais desvios de partido por votação, estimados nos resíduos do modelo.

**Validação.** θ estimado só com 2023–2024 previu 336 votações de 2025–2026: erro médio absoluto de 4,5 votos em grupos de cerca de 200 deputados.

## 6. Peso das pastas

Média ponderada da fatia da pasta em cada dimensão do orçamento de 2026 (LOA, dotação inicial): despesa discricionária (RP 2 e 3; R$ 185 bilhões no Executivo), investimento, orçamento total, folha, número de unidades vinculadas e existência de agência reguladora. Emendas (RP 6, 7 e 8) ficam fora da discricionária. Critério padrão: 50% discricionária, 20% investimento, 10% cada para total, rede e agência. Alternativas: pesos de Mauerberg Jr. e Pereira (2020), só orçamento total, contagem simples.

A dotação inicial foi preferida à atual porque 2026 teve R$ 32 bilhões em créditos extraordinários de subvenção a combustíveis na ANP, que inflariam Minas e Energia.

## 7. Panorama histórico

38 períodos de coalizão entre 1995 e 2026, derivados da base de ministros. Por período: partidos, pastas, % sem partido, cadeiras na Câmara e no Senado, coalescência, número efetivo de partidos e índice de necessidade de coalizão. O índice de necessidade reproduz a ordem de grandeza de Bertholini e Pereira (2017): 53–67 em FHC, 72–85 em Lula 1–2, 87–95 em Dilma 1. Depois passa de 120 entre Dilma 2 e Bolsonaro e volta a 84–89 em Lula 3.

## 8. Limites

1. Bancadas eleitas; trocas de partido até fevereiro de 2027 não entram.
2. 29 das 1.681 proposições não retornaram do serviço legado da Câmara, mesmo após novas tentativas: a PEC 33/1995 (reforma da Previdência de FHC), o RCP 10/1995, a PEC 6/2019 e 26 requerimentos. As de 2019 em diante estão cobertas pelos Dados Abertos; as demais ficam fora da série histórica. O modelo de 2023–2026 não é afetado.
3. Em FHC 1 não há orientação do Governo registrada: vale a maioria do PSDB.
4. Partido dos ministros de Lula 1–2 codificado à mão; a coluna `confianca` marca os casos menos seguros.
5. O projeto de lei orçamentária de 2027 não está na base aberta do SIOP.
6. Estatais não dependentes, bancos públicos e cargos do Legislativo não têm métrica orçamentária comparável: recebem peso fixo, ajustável.
7. Sem emendas parlamentares, popularidade presidencial e conteúdo da pauta no modelo.
8. No "desenho noticiado", só o número de pastas por partido vem da imprensa; as pastas são hipotéticas.

## 9. Referências

Amorim Neto (2000, 2006); Banzhaf (1965); Bertholini e Pereira (2017); Bolognesi, Ribeiro e Codato (2023); Chaisty, Cheeseman e Power (2014, 2018); Gelman, Katz e Bafumi (2004); Laakso e Taagepera (1979); Mauerberg Jr. e Pereira (2020); Pereira, Bertholini e Melo (2023); Pereira, Power e Raile (2009); Power (2010). Referências completas dos indicadores: item 8 da Metodologia, na página.
