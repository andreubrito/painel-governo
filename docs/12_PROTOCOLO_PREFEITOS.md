# Protocolo da base de prefeitos em exercício

Versão 2, de 24/12/2026. Pedido do André Brito em 22/12/2026: a base tem de ser feita dentro de um protocolo, precisa e correta, porque ele pretende abri-la ao público. **Ela ainda não está aberta.** Lugar, data, nome e canal de contato são decisão dele (seção 12).

No Brasil não há cadastro público, permanente e com data que diga quem é o prefeito hoje. O TSE publica quem foi eleito. As listas de prefeitos encontradas até aqui repetem a eleição de 2024 ou não dizem como tratam as trocas. Esta base responde a outra pergunta: **quem está no cargo na data do retrato, e que prova sustenta isso**.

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
| Lista de notícias do GDELT | Manchete de posse, saída ou troca de partido | Diária | Aviso, não prova | Manchete não conta o fim da história |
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
5. Toda dúvida entra na fila da leitura mensal, das maiores cidades para as menores.
6. Toda troca fica no registro, com o nome anterior, o novo, a data, o grau e a fonte. O registro não é apagado.

## 6. Partido

Nenhum órgão publica a filiação atual dos prefeitos. O TSE só divulga a relação de filiados entre o começo das convenções e o fim do prazo para contestar candidaturas, e a certidão de filiação é restrita à própria pessoa (Resolução TSE 23.596/2019, art. 26, com a redação da Resolução 23.655/2021). Fora desse período, o serviço público de consulta à relação de filiados não responde (testado em 24/12/2026). A base usa três níveis, sempre à vista:

| Prova do partido | O que é |
|---|---|
| **notícia ou ato** | Filiação publicada por imprensa, partido ou órgão público, com data e endereço. Convite, promessa e "deve se filiar" não contam |
| **registro do TSE** | Depois da eleição, a pessoa assumiu posto de direção no partido (em vigor ou já encerrado), contribuiu como filiada ou concorreu em 2026. Ou dirige, desde antes da eleição, o partido por que se elegeu |
| **eleição** | Sigla em que a pessoa concorreu. Pode ter mudado, e a base diz isso |

As contribuições vêm das contas anuais que os partidos entregam ao TSE, na linha "contribuições de filiados", que a lei distingue das doações de quem não é filiado. Valem com três travas: só pagamento feito depois da eleição, só com dois pagamentos ou mais, e só quando o CPF do contribuinte é o do candidato registrado no TSE. Sem CPF para comparar, o nome tem de ser igual e a conta, a do diretório da própria cidade. Doação comum não prova filiação e não é usada.

Quando as fontes discordam:

1. A notícia lida vale mais que o registro do TSE anterior a ela.
2. Registro do TSE mais novo que a notícia, com uma terceira sigla, passa à frente.
3. Registro mais novo com a sigla da eleição não passa: os partidos demoram a atualizar os diretórios. A notícia fica, e a coluna `partido_duvida` avisa.
4. Entre dois postos, vale o que está em vigor. Se a pessoa aparece em dois partidos, vale o mais novo, com o aviso.
5. Todo caso com aviso entra na fila da leitura mensal. O aviso só sai quando alguém acha a notícia que resolve.

Quando a notícia só diz que a pessoa saiu do partido, a sigla fica vazia. Partido que mudou de nome depois da eleição aparece com o nome novo (o PMB é Democrata desde dezembro de 2025).

## 7. Como o erro é medido

O erro é medido de três formas, e o resultado é público junto com a base.

1. **Contra os diários, todo dia.** Nas cidades em que há ato assinado, a rotina refaz a conta sem os diários e sem as leituras, só com os cadastros, e compara o nome. Isso diz quanto se pode confiar nos graus B e C onde não há diário.
2. **Amostra lida à mão, todo mês.** São 40 cidades sorteadas: 8 do grau A, 12 do B e 20 do C. O sorteio usa o mês como semente (`AAAA-MM`), e qualquer pessoa pode refazê-lo. Quem lê procura o nome sem ver a resposta da base e só depois compara.
3. **Correções recebidas.** Cada erro confirmado entra na conta.

Resultado em 22/12/2026: 817 de 821 nomes dos graus B e C iguais aos de quem assinou no diário, ou 99,5% (intervalo de 95%: 98,8% a 99,8%). As quatro diferenças eram afastamentos temporários ou trocas recentes: Envira (AM), Antonina (PR), Rio dos Cedros (SC) e Sangão (SC), já corrigidas pela prova de grau A. Projetado para as cidades sem ato assinado, isso indica cerca de 22 nomes errados no país (entre 9 e 57).

Segunda conferência, no mesmo dia, nos graus B e C: 3.825 dessas cidades têm relatório de gestão da saúde com o nome do prefeito, fonte que não entrou na conta. O nome é o mesmo em 3.740. Nas outras 85, quem estava velho era o relatório: 78 ainda traziam o prefeito de um mandato anterior, e sete, alguém que já não está no cargo. Nenhum nome errado foi achado na base. Em Governador Valadares (MG) e em Sorocaba (SP), por exemplo, ele mostra o vice, que governou enquanto o eleito esteve afastado, até o Supremo devolver o cargo. Como essa fonte percebe metade das trocas, ela não garante erro zero, mas indica que o risco está nas trocas recentes, e não nas antigas.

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

- **Edição mensal**, depois da leitura do dia 5, com o nome `AAAA-MM`. É a versão para citar e baixar. O painel, atualizado todo dia, mostra o estado mais novo.
- Cada edição tem quatro arquivos: a planilha, a lista do que mudou desde a anterior, um leia-me com o dicionário das colunas e um arquivo com as contagens, o acerto medido e o resumo SHA-256 de cada arquivo, que permite saber se alguém alterou a cópia.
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
- A base nunca usa relação de filiados obtida de outra forma.
- Diários e sites trazem CPF, telefone e e-mail. Eles não são copiados, nem para rascunho, e a edição é varrida antes de sair.
- Esta leitura da lei foi feita sem advogado. Uma revisão jurídica é condição para abrir a base (seção 12).

## 12. O que falta para abrir ao público

Decisões do André:

- onde a base fica, com que nome e em que data;
- a licença da própria base (sugestão: Creative Commons Atribuição 4.0, que exige crédito e permite qualquer uso);
- quem assina e responde por ela, e o endereço para receber correções;
- a revisão jurídica da parte de partidos e de dados pessoais.

Condições técnicas:

- o país inteiro coletado pela rotina, sem lacuna;
- uma rodada mensal completa, com a amostra de 40 dentro do limite;
- duas edições seguidas aprovadas pela conferência automática.

## 13. Versões deste protocolo

| Versão | Data | O que mudou |
|---|---|---|
| 1 | 22/12/2026 | Primeira versão |
| 2 | 24/12/2026 | Entra o número da última candidatura no TSE, a pedido do André |
