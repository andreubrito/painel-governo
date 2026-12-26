# Prefeitos em exercício: casos lidos

Os cadastros públicos que trazem o nome do prefeito demoram a registrar as trocas ou não dizem a data. O painel cruza as fontes por programa
(`tratamento/prefeitos.py`), e o que elas não resolvem é lido caso a caso, uma vez por mês. O resultado da leitura
fica aqui, um arquivo por rodada (`AAAA-MM-DD.json`, a data em que os casos foram lidos).

Para cada município vale a leitura mais recente, por 60 dias. Uma prova oficial mais nova (ato assinado no diário,
cadastro atualizado, eleição suplementar) passa por cima dela.

## Campos de `leituras`

- `ibge`, `municipio`, `uf`: o município, pelo código do IBGE.
- `situacao`: `eleito` (segue ou voltou quem a eleição de 2024 elegeu), `suplementar` (eleito em eleição suplementar), `vice` (assumiu de
  vez), `vice_exercicio` (titular afastado ou licenciado, pode voltar), `interino` (presidente da Câmara ou outro, por
  vaga ou afastamento dos dois), `outro` ou `a_confirmar`.
- `nome`: nome de quem está no cargo, como no registro do TSE quando houver. Vazio em `a_confirmar`.
- `desde`: data da posse (`AAAA-MM-DD` ou `AAAA-MM`), quando a fonte diz.
- `partido`: só quando a fonte traz o partido atual. Vazio, vale o do TSE.
- `fonte`, `url`, `fonte_data`: quem publicou, o endereço da própria matéria ou do ato (nunca de agregador) e a data dela.
- `obs`: uma frase que aparece no site. Em `a_confirmar`, é o motivo da dúvida e é obrigatória.
- `corrige`: `true` quando o painel mostrava outro nome como confirmado e estava errado. O registro de trocas passa a dizer "correção do nome".
- `eleito_saiu`: `true` quando o eleito morreu ou foi afastado e ainda não se sabe quem assumiu. O painel deixa de mostrar o nome.
- `so_situacao`: `true` quando a leitura só esclarece como a pessoa chegou ao cargo, em fonte antiga (cidade que o arquivo do TSE não traz, por exemplo).
  Vale para `situacao` e `desde`, mas não conta como prova de que ela continua no cargo.

## Arquivo `saidas.json`

Quando e por que saiu quem venceu em 2024, nas cidades em que governa outra pessoa. É um arquivo só, que cresce a cada rodada, uma saída por linha. Quem renunciou
para concorrer em 2026 não precisa de linha: a regra está em `tratamento/saidas.py`. Se há linha, ela vale mais que a regra. Linha de cidade em que o eleito
voltou pode ficar: o painel só usa as de cidades fora do eleito.

- `ibge`, `municipio`, `uf`, `nome`, `partido`: a cidade e quem saiu, com o nome e a sigla da eleição, como no TSE. Se quem entrou no lugar também saiu, outra linha.
- `motivo`: `renuncia_eleicao`, `renuncia`, `morte`, `cassacao_eleitoral`, `registro` (candidatura barrada), `cassacao_camara`, `condenacao`, `afastamento_judicial`,
  `licenca` ou `nao_encontrado`.
- `em`: o dia em que deixou o cargo (`AAAA-MM-DD`, ou `AAAA-MM` quando a fonte só diz o mês). Vazio quando não se sabe. Não é o dia da decisão nem o da posse do vice.
- `tomou_posse`: `false` para quem venceu e não chegou a assumir.
- `detalhe`: uma frase curta que aparece no site (a causa da cassação, o prazo do afastamento).
- `fonte`, `url`, `fonte_data`: quem publicou, o endereço da própria matéria ou do ato e a data dela. Página de assunto, de categoria ou de busca não serve.

## Campos de `partidos`

Filiação de um prefeito publicada em matéria com data. Muda só o partido que aparece no site e não serve de prova de quem está no cargo,
por isso pode ser antiga. Vale enquanto a pessoa no cargo for a mesma. Um registro mais novo do TSE com uma terceira sigla passa por cima;
um registro mais novo com a sigla da eleição não passa, mas deixa um aviso na ficha e na planilha.

- `ibge`, `municipio`, `uf`, `nome`: o município e a pessoa, como no registro do TSE.
- `partido`: a sigla nova. Vazio quando a matéria só diz que a pessoa saiu; nesse caso, `deixou` traz a sigla antiga.
- `fonte`, `url`, `fonte_data`: quem publicou, o endereço da matéria e a data dela. Convite, promessa ou "deve se filiar" não entra.
- `conferido_em`: só quando o caso estava em conflito com o TSE e quem leu procurou a notícia seguinte e confirmou a sigla. Tira o aviso até
  aparecer um registro do TSE mais novo que essa data. Sem confirmação, deixe em branco: o aviso é a resposta honesta.

## Pasta `filiados`

Um arquivo por extração da lista de filiados do TSE (`AAAA-MM-DD.json`, a data da lista), feito por `ferramentas/prefeitos/filiados.py`. Traz só quem está no
cargo: município, nome, sigla e data da filiação. Sigla vazia: a pessoa não estava em partido nenhum naquela data. Vale a lista mais nova entre esta
pasta e a que a rotina busca toda semana (`coleta/filiados.py`), guardada fora do git, em `dados/base/prefeitos_tse/filiados.json`.

## Campos de `migracoes`

Ida em grupo contada pela imprensa sem os nomes ("40 prefeitos de Goiás no PSD, a maioria vinda do União"). Não muda sigla nenhuma: avisa,
na ficha e na planilha, os municípios do estado com a sigla de saída e prova mais antiga que a notícia. Só entra ida que já aconteceu.

- `uf`, `de`, `para`: o estado, a sigla de saída e a de chegada.
- `aviso`: a frase que aparece no site, sem ponto final; a fonte e a data entram sozinhas.
- `fonte`, `url`, `fonte_data`: quem publicou, o endereço e a data.
- `encerrada`: `true` numa rodada seguinte, com os mesmos `uf`, `de` e `para`, quando os nomes já foram todos achados. Tira o aviso.

## Campos de `auditoria`

Amostra sorteada a cada mês entre os municípios confirmados, para medir o erro do painel. Quem lê procura o nome sem ver
a resposta do painel e só depois compara: `ibge`, `municipio`, `uf`, `grau` (o da fila), `nome_lido`, `resultado` (`certo`, `errado` ou
`sem_fonte`), `fonte`, `url` e `fonte_data`. Para medir a sigla, `partido_lido`, `partido_resultado`, `partido_fonte`, `partido_url` e
`partido_fonte_data`, só com matéria de depois da eleição. A conta aparece na página Saúde dos dados.

As leituras são feitas fora do site, por inteligência artificial, com a fonte à vista em cada caso, pelo método de
`ferramentas/prefeitos/RODADA.md`. Só entra nome, cargo, partido e data; telefone, e-mail e documento não entram.
