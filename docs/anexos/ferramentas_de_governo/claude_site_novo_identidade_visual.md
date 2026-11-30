# Site novo para ferramentas do governo: nome e identidade visual (em estudo, nov/2026)

**Situação em 13/11/2026:** a direção A · Dois plenários foi aplicada ao simulador de coalizões e está no ar em www.panoramaeleitoral.com.br/coalizoes desde as 12h13 (commit `c1c0149`; ver `claude/simulador_coalizoes_2027.md`). Continuam em aberto, à espera do André: o nome e o domínio do site novo, e a identidade do site como um todo (a página inicial ainda não foi desenhada). As direções B e C existem como pranchas e protótipos parciais.

## A ideia

- Em 11/11 o André passou a achar que o simulador não cabe no Panorama Eleitoral, que reúne dados e ferramentas de eleições.
- Quer um site novo, com domínio próprio, justamente para tirar o "eleitoral".
- Em 12/11 definiu o escopo: um guarda-chuva para diferentes ferramentas ligadas à atuação do governo. Coalizão e governabilidade são só uma parte.
- Avaliação feita: a separação custa pouco, porque o simulador é quase independente (três arquivos de página e um de dados). O que precisa ser refeito no site novo é o login: planilha de acesso própria, chaves próprias e remetente de e-mail verificado, que o André configura.
- Caminho sugerido: manter o simulador onde está até o site novo entrar no ar e então redirecionar `/coalizoes`.

## Nome e domínio

- Nome em aberto. O André não gostou de "Panorama de Governo" e disse que o nome não precisa ter "Panorama".
- Sugestões com domínio `.com.br` livre na consulta ao Registro.br de 12/11: Sala de Governo, Oficina de Governo, Centro de Governo, Mirante de Governo, Painel de Governo, Observatório do Governo, Inteligência de Governo, Esplanada em Dados, Quadriênio. Com foco em coalizão (descartado pelo escopo mais amplo): Governabilidade, Coalizões, Correlação de Forças, Base Aliada, Maioria Absoluta, Esplanada e Plenário.
- Já registrados por terceiros: `panoramapolitico`, `governoemdados`, `governoemacao`, `paineldomandato`, `eixomonumental`, `trespoderes`, `saladesituacao`, `coalizao` (singular).
- O registro do domínio é feito pelo André (conta e pagamento no Registro.br).

## Identidade visual

Pedido de 13/11: uma identidade nova para a página de coalizões e para o site futuro, "realmente boa e diferente", funcional, e que as pessoas não olhem e digam de cara que foi feita pelo Claude.

Três direções foram montadas numa tela de design do Claude (artefato "Identidade visual do novo site"), todas aplicadas à tela real do simulador, com os números do cenário Continuidade de Lula 3. O nome aparece como "[nome do site]".

- **A · Dois plenários.** O verde da Câmara e o azul do Senado viram o código do site: o que é da Câmara leva verde, o que é do Senado leva azul, e a Esplanada leva preto. Grotesca larga, cantos retos, sem cartões. Cada hemiciclo se apoia numa placa da cor da Casa, com a conta "sobram 13" ou "faltam 7". Marca com a cúpula e a cuia.
- **B · Painel.** O painel eletrônico do plenário: fundo escuro, números em matriz de pontos, arco de luzes, hemiciclo colorido pelo voto (aceso em verde vota com o governo, contorno vermelho vota contra, ponto apagado falta). Perde a cor dos partidos no hemiciclo.
- **C · Caderno.** O mapa de votação em papel pautado: tinta azul, linha de margem vermelha, marca-texto no número que passa, sublinhado vermelho no que falta, carimbo com o saldo de votos, numeração das pastas na margem, serifa egípcia.

Recomendação dada ao André: a direção A, por ser a que melhor se estende a um site com várias ferramentas. Foi a que ele mandou aplicar ao simulador no site.

### Hemiciclos em largura total (revisão de 13/11)

Crítica do André à primeira versão das três direções: os hemiciclos não ocupavam a largura da página e ficavam desnecessariamente pequenos. Pediu a reformulação do sistema de visualização. O que mudou, nas três direções:

- **Ordem da página.** "Apoio no Congresso" passou a ser uma faixa de largura total logo abaixo do cenário, com Câmara e Senado lado a lado. Numa tela de 1440, cada hemiciclo mede 652 px de largura na direção A e cerca de 610 px nas direções B e C. Antes ficava em torno de 400 px, porque dividia a linha com a Esplanada. A Esplanada e a tabela "Partido a partido" desceram e dividem a linha de baixo.
- **Um desenho só por Casa.** A régua de votos, que era uma barra separada, virou dois arcos sobre as cadeiras, na mesma escala delas: o arco grosso mostra os votos esperados com o governo, com a faixa de 80% em linha fina; o arco fino mostra a base nominal da coalizão. Um traço corta os dois e leva o rótulo "quórum 257" ou "quórum 41".
- **Número no centro.** O total de votos esperados (270 e 34) fica no vão do hemiciclo.
- Na direção B, o arco de votos é uma fileira de luzes: cada luz vale 9 deputados ou 1 senador.
- A pedido do André, os seletores de Votação e Dificuldade ganharam um pouco mais de destaque (rótulo na cor do texto, caixa de 40 px), um degrau abaixo do seletor de cenário.
- O desenho cobre os três tipos de votação. Em maioria simples aparecem dois arcos, o do governo saindo da esquerda e o dos votos contra saindo da direita. Nas votações em que a oposição precisa de quórum (veto, CPI, impeachment), o arco é o dos votos contra, o traço marca o "quórum da oposição" e o número do centro passa a ser o de votos contra.

### Protótipos interativos das direções B e C (13/11)

O André pediu uma página HTML para cada direção, para poder interagir. As de B e C seguem como protótipos parciais, privados:

- B · Painel: https://claude.ai/artifact/U5GRVoJPQiFPDfW8r78Z7Q
- C · Caderno: https://claude.ai/artifact/5zoSXsr6DuVjTrvPpvGerT

Neles funcionam o cenário, o partido de cada cargo, o modo Completo, os tipos de votação, a dificuldade, a dica de cada cadeira e o destaque por partido, com o motor de cálculo do simulador. Salvar, Mais ações, Distribuir automaticamente, Ajustar pesos e as outras abas não estão ligados.

### Modelo A completo, pronto para teste real (13/11)

O André não aceitou os protótipos parciais: disse que a ideia do protótipo é estar completo e pronto para uso real, e pediu ao menos o modelo A inteiro, como artefato que ele possa compartilhar. Foi feito e publicado no lugar do protótipo A, no mesmo endereço, agora com o título "Simulador de coalizões":

- https://claude.ai/artifact/XcLz6fsRpQzFSicq3t6sw5 (privado até o André compartilhar pelo botão Compartilhar da própria página; o Claude não altera o compartilhamento)

O que a página tem: tudo o que o simulador tinha na versão anterior, na direção A.

- **Cenários:** os seis prontos, salvar, salvar como, novo em branco, excluir, exportar e importar. Os cenários salvos ficam no navegador de cada pessoa, como no site.
- **Esplanada:** partido de cada pasta, modo Completo, distribuir automaticamente (por bancada ou por fidelidade), criar pasta, ajustar pesos (critérios prontos e pesos livres) e, no botão ⋯ de cada pasta, titular parlamentar, dividir, fundir e remover.
- **Apoio no Congresso:** os seis tipos de votação, a dificuldade (níveis e votações de referência), hemiciclos de largura total com dica de cada cadeira, e uma barra fixa com o resultado quando os hemiciclos saem da tela.
- **Partido a partido:** coalizão e partidos de fora, com as colunas extras (cadeiras, retorno e poder).
- **Indicadores da coalizão** e os parâmetros do modelo.
- **Abas:** Comparar cenários, Histórico 1995–2026 (cinco gráficos e três tabelas) e Metodologia. Cada aba tem endereço próprio (`#comparar`, `#historico`, `#metodologia`).

Diferenças em relação à versão anterior do site:

- A lista da Esplanada abre com os 10 maiores ministérios e um atalho para os demais cargos.
- Há "Importar de texto colado". Na página publicada no Claude, exportar passa pela confirmação de download do Claude; no site e no arquivo único, baixa o arquivo como antes.
- Rótulos de votação e dificuldade sem travessão.
- Não tem modo escuro: a direção A ainda não tem versão escura desenhada.
- No lugar do nome do site, que não está decidido, o topo leva só a marca e o selo "Versão de teste".

Conferência feita em 13/11: 132 comparações de números com o resumo dos cenários, sem diferença (seis cenários, dificuldade mediana e difícil, maioria absoluta, PEC e veto); teste automático de cada ferramenta e aba, sem erro de console e sem estouro de largura de 390 a 1920 px; e conferência da página publicada no Chrome do André (abas, gráficos, salvar com recarga, pedido de download e exclusão; o cenário de teste foi apagado).

### Modelo A no site (13/11)

Depois de testar o artefato, o André mandou transformar a página do simulador no site nessa versão. Feito no mesmo dia: os fontes do simulador (`coalizoes/site/`) passaram a ser os do modelo A, e o arquivo único, a página do Claude e a versão do site saem dos mesmos arquivos. No site, a barra de navegação do Panorama e o login continuam, com a barra redesenhada nas cores do modelo. Publicação, conferência no ar e detalhes em `claude/simulador_coalizoes_2027.md`.

Os arquivos de trabalho do estudo (pranchas das três direções, protótipos, letras, imagens de página inteira) estão em `coalizoes/identidade/`, na pasta-mãe. A versão anterior dos fontes do simulador foi para `_to_delete/coalizoes_site_v1.1_2026-11-13/`.

## Próximos passos

1. André confere o modelo A no ar e testa com outras pessoas.
2. Se quiser, completar também B e C do mesmo jeito.
3. Desenhar a versão escura do modelo A e a página inicial do site novo.
4. Com nome e domínio definidos, montar o site novo em repositório próprio e redirecionar `/coalizoes`.
