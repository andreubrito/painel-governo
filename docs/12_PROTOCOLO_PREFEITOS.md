# Protocolo da base de prefeitos em exercício

Versão 6, de 26/12/2026. Pedido do André Brito em 22/12/2026: a base tem de ser feita dentro de um protocolo, precisa e correta, porque será pública. Em 24/12/2026 ele autorizou a abertura, ainda sem divulgação, e pediu prioridade para a precisão e para o partido atual (seção 12).

O TSE publica quem foi eleito. Os cadastros públicos que trazem o nome do prefeito, como o do IBGE e o da assistência social (CadSUAS), demoram a registrar as trocas ou não dizem a data da informação. Esta base responde a outra pergunta: **quem está no cargo na data do retrato, e que prova sustenta isso**.

## 1. O que a base afirma

- Uma linha para cada um dos 5.569 municípios que elegem prefeito. Brasília e Fernando de Noronha ficam de fora.
- Cada nome traz grau de prova, fonte, endereço e data.
- Sem prova suficiente, a linha sai **a confirmar**, sem nome e com o motivo. Nome errado é pior que dúvida.
- O partido é informação separada, com prova própria. A certeza do nome não passa para o partido.
- Cada nome traz também o número da última candidatura da pessoa no TSE (`SQ_CANDIDATO`), com o ano do arquivo, o cargo e a data da eleição. Vale a mais nova, a qualquer cargo e com qualquer resultado, em eleição comum ou suplementar. Ele liga a base aos votos, aos bens e à foto publicados pelo TSE. Fica vazio só para quem nunca concorreu ou quando o nome está a confirmar; nome sem número entra na fila do mês, porque quase sempre é grafia.
- A base não traz telefone, e-mail, documento, endereço de pessoa, avaliação política nem apoio a governo.

## 2. Quem conta como prefeito em exercício

| Situação | Quem entra | A partir de quando |
|---|---|---|
| Eleito em 2024 | O titular eleito | Posse em 01/01/2025 |
| Eleito em eleição suplementar | O novo titular | Da posse, e não da eleição. Até lá, vale o interino |
| Vice que assumiu | O vice, por renúncia, morte ou perda definitiva do mandato do titular | Da posse |
| Vice em exercício | O vice, com o titular afastado ou licenciado e que pode voltar | De quando passa a responder pela prefeitura |
| Interino | O presidente da Câmara Municipal ou outra pessoa, quando faltam prefeito e vice | De quando passa a responder pela prefeitura |

Casos que costumam gerar erro:

- **Férias, viagem e licença curta não mudam o nome.** A assinatura do substituto fica anotada na ficha. Se o vice assina no diário por 21 dias ou mais, ou outra pessoa por 7 dias ou mais, sem ato do titular no meio, é ela que está em exercício.
- **Cassação pela Câmara** vale na hora. **Cassação pela Justiça Eleitoral** só muda o nome quando a decisão manda cumprir de imediato ou quando acaba o recurso.
- **Interino que vence a eleição suplementar** segue como interino até a posse, com a eleição anotada.
- **Afastamento é provisório.** Antes de registrar, procura-se a notícia seguinte: volta ao cargo, liminar, suspensão. Os casos temporários são relidos todo mês.
- **Prefeito que concorreu a outro cargo em 2026** teve de renunciar até 04/04/2026. O vice só entra com prova da posse.

## 3. Fontes

| Fonte | O que dá | Frequência da leitura | Por quanto tempo vale | Ponto fraco |
|---|---|---|---|---|
| TSE, dados abertos | Eleitos, suplementares, candidatos e dirigentes de partido | Diária, quando muda | Ponto de partida, não prova | Não registra renúncia, morte nem afastamento |
| Diários oficiais dos municípios | Quem assinou como prefeito, com a data do ato | Diária | 60 dias | Só os municípios de associações com diário aberto |
| CadSUAS (Ministério do Desenvolvimento Social) | Prefeito e mandato informados pela prefeitura | O país em sete dias | 45 dias | Demora a registrar troca recente |
| Site da prefeitura | Nome do prefeito na página oficial | O país em rodízio | 75 dias | Parte dos sites recusa acesso automático e fica de fora |
| DigiSUS (Ministério da Saúde) | Prefeito no relatório quadrimestral de gestão da saúde | O país em duas semanas | 150 dias | Perde metade das trocas. **Só entra quando mostra alguém diferente do eleito em 2024** |
| Lista de notícias do GDELT | Manchete de posse, de saída ou de filiação a partido | Diária | Aviso, não prova | Manchete não conta o fim da história |
| TSE, lista de filiados, pela Base dos Dados | Partido e data de filiação de quem está no cargo | A rotina procura toda semana extração nova de acesso livre | Prova de partido na data da lista, não de cargo | Não mostra a troca feita depois da data, e às vezes demora a registrar a filiação |
| TSE, contas anuais dos partidos | Contribuição de filiado, que mostra o partido depois da eleição | Semanal | Prova de partido, não de cargo | As contas de um ano só saem no ano seguinte |
| Leitura caso a caso | Ato, decisão ou matéria com data e endereço | Mensal | 60 dias | Depende de haver publicação |

Quanto cada cadastro acerta quando houve troca, medido em 22/12/2026 nas 172 cidades em que o prefeito não era mais o eleito em 2024:

| Tempo desde a troca | CadSUAS já mostrava o novo |
|---|---|
| Até 60 dias | 4 de 16 |
| 61 a 120 dias | 8 de 12 |
| 121 a 270 dias | 61 de 72 |
| Mais de 270 dias | 25 de 27 |

No total, contando as trocas sem data exata, o CadSUAS acertou 134 de 166, os sites 39 de 50 e o DigiSUS 60 de 111. A medida tende a favorecer o CadSUAS, porque parte das trocas foi descoberta por ele. **A troca das últimas oito semanas é o ponto fraco da base**, e por isso existem o diário, as notícias e a leitura mensal.

## 4. Grau de prova

| Grau | Prova exigida |
|---|---|
| **A** | Prova com data: ato assinado no diário oficial nos últimos 60 dias, ou ato, decisão ou notícia lida, com endereço |
| **B** | Dois registros públicos ou mais, independentes entre si, com o mesmo nome |
| **C** | Um registro público só |
| **a confirmar** | Nenhum registro além da eleição, fontes em conflito, ou notícia de troca mais nova que a última prova |

O grau aparece em toda linha e em toda ficha. Quem usa a base escolhe o corte: para um ofício, talvez só A e B; para uma conta do país, os três.

## 5. Quando o nome muda

1. **Uma fonte sozinha nunca troca o nome.** Ela põe o município em dúvida.
2. Duas fontes diferentes com a mesma pessoa trocam. Uma leitura com ato ou notícia também.
3. Ato assinado vale mais que cadastro mais velho que ele.
4. Notícia de posse ou de saída mais nova que a última prova com data deixa o município a confirmar, até a leitura.
5. Toda dúvida entra na fila da leitura mensal, das maiores cidades para as menores. Entra também a cidade em que a Justiça suspendeu uma cassação ou um afastamento, porque o título da notícia não diz se o prefeito já tinha saído.
6. Toda troca fica no registro, com o nome anterior, o novo, a data, o grau e a fonte. O registro não é apagado.
7. Leitura que só esclarece como a pessoa chegou ao cargo, em fonte antiga, leva `so_situacao` e não conta como prova de que ela continua nele. O grau vem das outras fontes.

### Quando e por que o eleito saiu

Pedido do André em 26/12/2026. Para cada cidade em que quem venceu em 2024 não está no cargo, a base diz quem saiu, o motivo, a data, a fonte e o endereço. Os cadastros que a base lê não trazem o motivo. O CadSUAS às vezes traz o fim do mandato, sem dizer por quê.

| Motivo | O que é | Pode voltar? |
|---|---|---|
| Renúncia para concorrer em 2026 | Prefeito que disputou outro cargo teve de sair até 04/04/2026 (Constituição, art. 14, § 6º) | Não |
| Renúncia por outro motivo | Saúde, cargo no governo do estado, razão pessoal | Não |
| Morte | | Não |
| Candidatura barrada pela Justiça Eleitoral | O registro foi negado antes ou depois da eleição. Em geral a pessoa nem tomou posse | Não |
| Cassação pela Justiça Eleitoral | Tomou posse e perdeu o mandato por decisão eleitoral cumprida | Só com nova decisão |
| Cassação pela Câmara Municipal | Processo político na Câmara | Só com nova decisão |
| Perda do mandato por condenação na Justiça | Condenação definitiva, criminal ou por improbidade | Não |
| Afastamento pela Justiça | Medida provisória, com ou sem prazo | Sim |
| Licença | Saúde ou outro motivo, com o vice no exercício do cargo | Sim |

1. A renúncia para concorrer sai do registro de candidaturas do TSE, que não traz o dia. A base diz **até** quando: 04/04/2026, ou a posse de quem assumiu, se veio antes. A regra só vale se a posse foi entre março e maio de 2026, ou se não há data dela. Em Embu-Guaçu (SP) o eleito concorreu em 2026, mas tinha perdido o mandato um ano antes: caso assim é lido.
2. Todo outro motivo vem de notícia ou ato lido, com o endereço da própria matéria. Página de assunto ou de busca não serve: foi de uma delas que saiu uma data errada de Pirajuí (SP), corrigida em 26/12/2026.
3. A data é a da saída, e não a da decisão nem a da posse do sucessor. Quando a fonte só diz o mês, fica o mês.
4. Afastamento já desfeito não entra, porque o eleito está no cargo.
5. Se quem venceu a suplementar também saiu, há uma segunda linha, como em Cabedelo (PB).
6. Sem fonte, o motivo é "não encontrado". Troca nova entra na base antes de alguém ler o motivo e vai para a fila da leitura do mês; se faltar em mais de 10% das trocas, a edição não sai.

Em 26/12/2026, das 172 cidades: 66 renúncias para concorrer, 30 cassações pela Justiça Eleitoral, 22 candidaturas barradas, 20 mortes, 11 cassações pela Câmara, 9 afastamentos pela Justiça, 5 renúncias por outro motivo, 5 licenças, 2 condenações e 2 sem motivo encontrado (Envira/AM e Fernandes Tourinho/MG). A leitura mostrou também que duas cidades antes contadas como troca, Americano do Brasil (GO) e Anajatuba (MA), têm no cargo quem venceu em 2024: o arquivo do TSE é que não traz o resultado delas. Onde o CadSUAS traz o fim do mandato, a data bateu em 21 de 28 casos; nos outros 7, o cadastro foi atualizado com atraso ou a imprensa mostrou outra data.

## 6. Partido

Nenhum órgão publica a filiação atual dos prefeitos, um por um. A base usa três níveis, sempre à vista:

| Prova do partido | O que é |
|---|---|
| **notícia ou ato** | Filiação publicada por imprensa, partido ou órgão público, com data e endereço. Convite, promessa e "deve se filiar" não contam |
| **registro do TSE** | A lista de filiados do TSE, com a data da lista. Ou, depois da eleição, a pessoa assumiu posto de direção no partido (em vigor ou já encerrado), contribuiu como filiada ou concorreu em 2026. Ou dirige, desde antes da eleição, o partido por que se elegeu |
| **eleição** | Sigla em que a pessoa concorreu. Pode ter mudado, e a base diz isso |

**Lista de filiados.** O TSE divulga a relação de filiados entre o início das convenções e o fim do prazo para contestar candidaturas (Resolução 23.596/2019, art. 26). Fora desse período, a página dele (`filia2-consulta.tse.jus.br`) oferece só a certidão, restrita à própria pessoa; foi o que se viu em 25/12/2026. A organização Base dos Dados publica cópias datadas, tiradas toda semana do serviço que fica por trás dessa página. O serviço não tem documentação e recusa programas; ela o acessa com um programa que se apresenta como navegador, e diz isso no [código da coleta](https://github.com/basedosdados/pipelines/tree/main/pipelines/datasets/br_tse_filiacao_partidaria). Esta base não faz isso: só lê a cópia já publicada. A cópia fica livre seis meses depois de tirada; antes disso, é de assinantes. Toda semana, a rotina pergunta qual é a cópia livre mais nova e, se for posterior à que está em uso, passa a usá-la (`coleta/filiados.py`). Lê dali só nome, partido e data de filiação do prefeito e do vice eleitos, porque o vice pode assumir; a base publica só quem está no cargo. A extração em uso em 25/12/2026 é a de **01/04/2026**. A próxima, de 04/08/2026, deve ficar livre no começo de fevereiro de 2027. A coluna `partido_fonte` diz a data da filiação e a da lista, e a troca feita depois dela só aparece por notícia ou por outro registro.

Como a lista entra:

- ela vale mais que posto de direção e contribuição anteriores à data dela. Em 21 cidades, a pessoa já tinha mudado de partido e o posto antigo seguia no TSE;
- filiação da lista mais nova que a notícia passa à frente. Notícia de filiação já feita, mais nova que a filiação da lista, continua valendo, com aviso: há prefeito que se filiou em ato público e, meses depois, ainda constava no partido antigo;
- filiação de antes da eleição, em partido que não é o da candidatura, é registro que ficou para trás e só gera aviso;
- quem não estava em partido nenhum na data da lista mantém a última sigla conhecida, com aviso.

Comparada com a edição `2026-12-r2`, em que a lista ainda não entrava, a sigla era a mesma em 5.206 de 5.416 cidades (96%). Das 2.473 em que a base só tinha a sigla da eleição, 2.423 estavam certas e 50 tinham mudado. Das trocas de partido que a lista mostra entre a eleição e abril de 2026, a base já conhecia cerca de 7 em cada 10. É a medida do que ela pode deixar passar depois da data da lista.

**Posto renovado não prova troca.** Quando uma comissão vence, o partido costuma registrar de novo no TSE a mesma lista, com quem já saiu dele. Se o posto tomado depois da eleição repete um que a pessoa já tinha no mesmo partido (o mesmo cargo, ou outro logo em seguida) e ela concorreu por outra sigla, o registro não vale como prova de troca. A base fica com a sigla da candidatura e avisa. São 26 cidades em 24/12/2026.

As contribuições vêm das contas anuais que os partidos entregam ao TSE, na linha "contribuições de filiados", que a lei distingue das doações de quem não é filiado. Valem com três travas: só pagamento feito depois da eleição, só com dois pagamentos ou mais, e só quando o CPF do contribuinte é o do candidato registrado no TSE. Sem CPF para comparar, o nome tem de ser igual e a conta, a do diretório da própria cidade. Doação comum não prova filiação e não é usada.

Quando as fontes discordam:

1. A notícia lida vale mais que o registro do TSE anterior a ela.
2. Registro do TSE mais novo que a notícia, com uma terceira sigla, passa à frente.
3. Registro mais novo com a sigla da eleição não passa: os partidos demoram a atualizar os diretórios. A notícia fica, e a coluna `partido_duvida` avisa.
4. Entre dois postos, vale o que está em vigor. Se a pessoa aparece em dois partidos, vale o mais novo, com o aviso.
5. Todo caso com aviso entra na fila da leitura mensal. O aviso só sai quando alguém acha a notícia que resolve.

**Como a troca de partido é percebida.** Três coletas correm por conta própria e apontam o que ler:

- todo dia, as manchetes de filiação, saída ou troca de partido, na imprensa que o Projeto GDELT acompanha. O alarme reconhece a cidade no título e, quando ela não aparece, o nome de urna do prefeito ("Leo Bezerra se filia ao PSDB"), se for de uma pessoa só no país;
- toda semana, os postos de direção e as contribuições de filiado publicados pelo TSE;
- todo mês, na rodada de leitura, as listas de atos de filiação por estado, os casos em que as fontes discordam e as manchetes que falam de prefeitos sem dizer quais.

Aviso nenhum muda a sigla. Ela só muda com a matéria que afirma a filiação ou a saída já feita, com data e endereço, ou com registro do próprio TSE.

**O que não prova partido**, mesmo publicado:

- sigla entre parênteses numa matéria sobre outro assunto. Em 21/11/2026, um jornal de Goiás citou dez prefeitos com a sigla, e duas estavam velhas;
- lista de prefeitos no site de um partido, para dizer quem continua nele. Ela prova que a pessoa entrou, mas demora a tirar quem saiu: em dezembro de 2026, a página de um partido em São Paulo trazia 34 prefeitos, e um deles já dirigia outra sigla na cidade. A lista serve de comparação, e a diferença vira caso a ler;
- presença em ato de filiação alheia, apoio a candidato e reunião de "prefeitos parceiros";
- anúncio de saída, enquanto não houver sinal de que ela aconteceu. Em dezembro de 2025, um prefeito do Piauí anunciou que deixaria o partido e nove dias depois refez o acordo.

**Mudança em grupo sem os nomes.** Às vezes a imprensa conta quantos prefeitos trocaram de partido num estado e não publica quem são. Em 02/11/2026, um jornal contou 40 prefeitos de Goiás no PSD, a maioria vinda do União, e citou três. A base não adivinha: a sigla fica, e a coluna `partido_duvida` avisa, em todas as cidades do estado com aquela sigla e prova mais antiga que a notícia, que ela pode ter mudado. O aviso sai de cada cidade quando aparece prova mais nova. Mudança só anunciada para o futuro não gera aviso.

Quando a notícia só diz que a pessoa saiu do partido, a sigla fica vazia. Partido que mudou de nome depois da eleição aparece com o nome novo (o PMB é Democrata desde dezembro de 2025).

## 7. Como o erro é medido

O erro é medido de três formas, e o resultado é público junto com a base.

1. **Contra os diários, todo dia.** Nas cidades em que há ato assinado, a rotina refaz a conta sem os diários e sem as leituras, só com os cadastros, e compara o nome. Isso diz quanto se pode confiar nos graus B e C onde não há diário.
2. **Amostra lida à mão, todo mês.** São 40 cidades sorteadas: 8 do grau A, 12 do B e 20 do C. O sorteio usa o mês como semente (`AAAA-MM`), e qualquer pessoa pode refazê-lo. Quem lê procura o nome sem ver a resposta da base e só depois compara.
3. **Correções recebidas.** Cada erro confirmado entra na conta.

Resultado em 22/12/2026: 817 de 821 nomes dos graus B e C iguais aos de quem assinou no diário, ou 99,5% (intervalo de 95%: 98,8% a 99,8%). As quatro diferenças eram afastamentos temporários ou trocas recentes: Envira (AM), Antonina (PR), Rio dos Cedros (SC) e Sangão (SC), já corrigidas pela prova de grau A. Projetado para as cidades sem ato assinado, isso indica cerca de 22 nomes errados no país (entre 9 e 57).

Segunda conferência, no mesmo dia, nos graus B e C: 3.825 dessas cidades têm relatório de gestão da saúde com o nome do prefeito, fonte que não entrou na conta. O nome é o mesmo em 3.740. Nas outras 85, quem estava velho era o relatório: 78 ainda traziam o prefeito de um mandato anterior, e sete, alguém que já não está no cargo. Nenhum nome errado foi achado na base. Em Governador Valadares (MG) e em Sorocaba (SP), por exemplo, ele mostra o vice, que governou enquanto o eleito esteve afastado, até o Supremo devolver o cargo. Como essa fonte percebe metade das trocas, ela não garante erro zero, mas indica que o risco está nas trocas recentes, e não nas antigas.

Primeira amostra de 40 cidades, lida em 24/12/2026 sem ver a resposta da base:

| O que se conferiu | Certos | Errados | Sem fonte que sirva |
|---|---|---|---|
| Nome, com fonte dos últimos 60 dias | 13 | 0 | 27 |
| Partido, com matéria publicada depois da eleição | 12 | 0 | 28 |

Em 25 das 27 cidades sem fonte recente, o nome achado em fonte mais velha ou sem data também era o da base. Nas outras duas, Americano do Brasil (GO) e Oliveira de Fátima (TO), nenhuma fonte de fora traz o nome. A amostra é pequena e tem mais resposta onde há imprensa: ela afasta um erro grande, e não mede um pequeno.

**Varredura de trocas recentes.** No mesmo dia, buscas nacionais por tipo de acontecimento (cassação, afastamento, morte, renúncia, licença, posse) foram comparadas com a base. Mais de vinte casos já estavam certos. Dois nomes estavam errados, os dois no grau C, e uma dúvida pôde ser resolvida:

- Campo Limpo Paulista (SP): a Câmara cassou o prefeito em 23/12, um dia antes. O alarme de notícias leu o título como processo sem efeito imediato.
- Angical do Piauí (PI): o vice governa desde 03/11, com o prefeito em licença de saúde por cerca de três meses. O alarme não reconhecia "ficará três meses afastado".
- Riacho dos Cavalos (PB): o TSE suspendeu a cassação e mandou manter ou reconduzir o prefeito.

As regras do alarme foram corrigidas, testadas nesses títulos e refeitas sobre 10.200 manchetes guardadas. A varredura virou passo fixo da rodada mensal, porque acha o que a amostra sorteada não acha.

**Partido contra listas publicadas.** Em 24/12/2026, quatro listas de prefeitos com sigla, publicadas por terceiros e que a base ainda não usava, foram comparadas nome a nome com ela:

| Lista | Prefeitos | Mesma sigla | A base tinha notícia mais nova | A base estava velha |
|---|---|---|---|---|
| PSD de Minas Gerais, página do partido | 150 | 141 | 3 | 6 |
| União Brasil de São Paulo, página do partido | 34 | 33 | 1 | 0 |
| Progressistas do Piauí, imprensa, maio de 2026 | 27 | 23 | 4 | 0 |
| Prefeitos das capitais, imprensa, dezembro de 2026 | 26 | 25 | 0 | 1 |
| Prefeitos da Paraíba, imprensa, outubro de 2026 | 223 | 218 | 1 | 4 |
| **Total** | **460** | **440** | **9** | **11** |

A base estava certa em 449 dos 460 casos (98%), e os 11 foram corrigidos. A comparação da Paraíba foi feita depois das outras correções. A conta não vale para o país inteiro: cada lista é de um partido num estado, da Paraíba ou das capitais, e em parte elas repetem a sigla da eleição.

Na direção contrária, seis prefeitos que a base punha no PSD de Minas não estavam na página do partido. Os seis tinham só posto renovado no TSE, e daí veio a regra da seção 6. Partido continua sendo a informação menos segura da base.

**Limites que param a edição do mês:**

- acerto do grau B ou do C abaixo de 98% contra os diários;
- dois erros ou mais na amostra de 40;
- troca de prefeito em mais de 3% das cidades num mês, sinal de fonte com defeito;
- qualquer nome sem fonte, data, endereço ou grau;
- mais de 1% dos nomes sem o número da candidatura, ou o mesmo número em duas cidades;
- qualquer CPF, telefone ou e-mail na planilha.

`ferramentas/prefeitos/edicao.py` confere tudo isso e não grava a edição se algo falhar.

## 8. Correção de erro

1. Quem aponta o erro informa o município, o nome certo e uma prova com data: ato oficial, decisão ou notícia. Palavra sem prova abre a verificação, mas não muda a base.
2. Com prova, a correção sai na rotina seguinte. Sem prova, ou com provas em conflito, o município passa a **a confirmar** até a leitura.
3. O pedido não precisa ser da prefeitura nem do prefeito, e quem pede não tem tratamento diferente por isso.
4. Erro da base é registrado como **correção do nome**, e não como troca de prefeito, com o nome anterior à vista.
5. Edição já entregue não é alterada. A correção sai em revisão numerada (`2027-01-r1`) e na edição seguinte.
6. Dados de quem avisou não são publicados nem guardados na base.

## 9. Edições e histórico

- **Edição mensal**, depois da leitura do dia 5, com o nome `AAAA-MM`. É a versão para citar: depois de publicada, não muda.
- **Retrato do dia**, entre uma edição e outra, decidido pelo André em 25/12/2026. O repositório público lê os recortes deste painel todo dia, às 8h43, e refaz `dados/atual` e a página quando muda um prefeito, um partido ou uma dúvida, ou quando se passa uma semana. As conferências são as da edição; se uma falha, vale o retrato anterior.
- Cada edição tem cinco arquivos: a planilha, a lista do que mudou desde a anterior, a de quem saiu e por quê (desde 26/12/2026), um leia-me com o dicionário das colunas e um arquivo com as contagens, o acerto medido e o resumo SHA-256 de cada arquivo, que permite saber se alguém alterou a cópia.
- As edições antigas ficam disponíveis. O código e as leituras ficam no histórico do repositório.
- Mudança de regra neste protocolo ganha versão nova, com data e motivo, na seção 13.

## 10. Uso permitido e créditos

| Fonte | Pode republicar? | Base |
|---|---|---|
| TSE | Sim, com crédito | Creative Commons Atribuição, na página dos dados; Portaria TSE 93/2021, art. 2º, VI |
| CadSUAS e DigiSUS | Sim | Decreto 8.777/2016, arts. 2º, 3º e 4º: base do Executivo federal é livre para uso |
| Diários oficiais | Sim, o fato e o nome | Lei 9.610/1998, art. 8º, IV: ato oficial não tem direito autoral. Os diários não publicam licença própria; o de Santa Catarina traz "todos os direitos reservados" no rodapé, e a base não copia páginas dele |
| Sites das prefeituras | Sim, o nome e o endereço da página | Lei 9.610/1998, art. 8º, VI. Site que recusa acesso automático fica de fora |
| GDELT | Sim, com crédito e link | Termos de uso do projeto |
| Imprensa | Só o fato, com o endereço | A base não copia título, texto nem imagem de matéria |

Crédito mínimo de quem usar a base: nome da base, edição, data do retrato e as fontes acima.

## 11. Dados pessoais

- A base trata de agentes públicos no exercício do cargo e só guarda nome, nome de urna, cargo, partido, número da candidatura e datas, todos já públicos. O título de eleitor, que liga a candidatura de 2024 à seguinte, e o CPF, que liga a candidatura à contribuição de filiado, são públicos nos arquivos do TSE, são lidos durante a coleta e não são gravados nem publicados.
- **Partido é dado pessoal sensível** na Lei Geral de Proteção de Dados (Lei 13.709/2018, art. 5º, II). A mesma lei dispensa o consentimento quando a própria pessoa tornou o dado público, sem afastar os direitos dela (art. 7º, § 4º), e manda respeitar a finalidade e a boa-fé de quem publicou (art. 7º, § 3º). Por isso a base só usa filiação publicada, diz de onde veio e atende a correção.
- Relação de filiados, só a do TSE, pela cópia que a Base dos Dados publica. A rotina guarda o prefeito e o vice eleitos, e a base publica só quem está no cargo. O TSE a divulga em período eleitoral (seção 6), e este é um ponto para a revisão jurídica. O título de eleitor liga as duas tabelas dentro da consulta e não sai dela. Lista obtida de outra forma não entra.
- Diários e sites trazem CPF, telefone e e-mail. Eles não são copiados, nem para rascunho, e a edição é varrida antes de sair.
- Esta leitura da lei foi feita sem advogado. A revisão jurídica continua recomendada antes da divulgação (seção 12).

## 12. Abertura ao público

O André autorizou a abertura em 24/12/2026, para uso acadêmico e de divulgação, sem anúncio por enquanto. A base fica no repositório `andreubrito/prefeitos-em-exercicio`, com página própria no GitHub Pages.

| Item | Situação em 24/12/2026 |
|---|---|
| Lugar, nome e responsável | Repositório próprio, "Prefeitos em exercício no Brasil", André Brito |
| Licença | Creative Commons Atribuição 4.0 |
| Correções | Pelas Issues do repositório, com cidade, nome certo e prova com data. Sem e-mail pessoal à vista |
| País inteiro coletado pela rotina | Cumprido em 24/12/2026 |
| Amostra de 40 dentro do limite | Cumprido: nenhum erro (seção 7) |
| Duas edições seguidas aprovadas pela conferência automática | Cumprido: `2026-12` e `2026-12-r1` |
| Atualização entre as edições | Cumprido em 25/12/2026: fluxo `diario` do repositório público |
| Primeira rodada mensal completa, feita pela tarefa agendada | Falta: 05/01/2027 |
| Revisão jurídica de partidos e de dados pessoais | Falta. Recomendada antes de divulgar |
| Registro com DOI no Zenodo | Falta. Depende da conta do André |

Até a divulgação, a página traz o pedido para não ser indexada por buscadores.

## 13. Versões deste protocolo

| Versão | Data | O que mudou |
|---|---|---|
| 1 | 22/12/2026 | Primeira versão |
| 2 | 24/12/2026 | Entra o número da última candidatura no TSE, a pedido do André |
| 3 | 24/12/2026 | Partido por registro do TSE posterior à eleição (postos já encerrados e contribuições de filiado), com aviso quando as fontes discordam; partido medido na amostra; varredura de trocas recentes; alarme de notícias corrigido; abertura autorizada pelo André |
| 4 | 24/12/2026 | Alarme de filiação também pelo nome do prefeito, releitura das manchetes desde a eleição de 2024, lista do que não prova partido, aviso de mudança em grupo, posto renovado que não prova troca e comparação com listas publicadas |
| 5 | 25/12/2026 | Lista de filiados do TSE, com data, como prova do partido, por decisão do André; quando e como o TSE divulga a lista, conferido na página dele |
| 6 | 26/12/2026 | Quando e por que o eleito saiu, com fonte por cidade, a pedido do André; leitura que só esclarece a situação não prova que a pessoa continua no cargo |
