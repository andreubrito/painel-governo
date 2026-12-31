# Governo: o que os cadastros oficiais não trazem

A área Governo sai de fontes oficiais, lidas pela rotina: a lista de ministérios (Siorg), quem está à frente de cada um (e-Agendas, da CGU) e o
orçamento (Siop). Ministério criado, extinto ou renomeado e troca de ministro entram sozinhos. Estes quatro arquivos só acrescentam o que as
fontes não têm. Quem os lê é `tratamento/pastas.py`.

## `pastas.json`: um ministério por linha, pelo código do Siorg

- `slug`: o endereço da página (`/ministerio?id=saude`). Não muda depois de publicado.
- `curto`: o nome nas listas.
- `orcamento`: o código do órgão na lei do orçamento. Sem ele, `orcamento_em` diz de quem é o orçamento em que o órgão está.
- `unidades`: quando dois ministérios dividem o mesmo órgão na lei, as unidades que são deste. As da Segurança Pública (Polícia Federal,
  Polícia Rodoviária Federal, Fundo Penitenciário e Fundo Nacional de Segurança Pública) seguem a Medida Provisória 1.405/2026, conferida em 29/12/2026.
- `temas`: os códigos dos temas da Câmara que o ministério acompanha. É escolha do painel, dita na ficha e em Fontes e método.
- `eagendas`: o código do órgão no e-Agendas.
- `cita`: como as ementas chamam o ministro, em expressão regular sem acento. Diz quem um pedido convoca e a quem uma indicação responde.
- `desde` e `antes`: para ministério criado depois de 2023, a data e o ministério que cuidava do assunto. Pedido anterior à data conta para o antigo.
- `site`: o portal do ministério no gov.br, de onde vêm as publicações (`coleta/publicacoes.py`). `funag` é a biblioteca da Fundação Alexandre de
  Gusmão, usada no lugar do portal do Itamaraty, que não permite leitura automática.
- `trecho`: para o ministério que ainda usa o portal de outro, a pasta que é dele. A Segurança Pública está em `assuntos/sua-seguranca/` do portal da
  Justiça (30/12/2026). Quando ganhar portal, troque `site` e apague `trecho`.
- `outros`: outros nomes por que se procura na busca ("Itamaraty").

Ministério sem linha aqui aparece com o nome oficial, sem orçamento por código, sem temas e com o titular achado pelo nome do órgão. Vale acrescentar a linha.

## `titulares.json`: o que o registro da CGU ainda não diz

- `confirmados`: quem está à frente de órgão que o registro não traz, ou posse já feita que ele demora a trazer. Campos: `pasta`, `nome`, `desde` (se a
  fonte diz), `interino`, `fonte`, `url`, `data`. Assim que o registro traz alguém com posse mais nova, vale o registro.
- `assume`: a data da posse dos anunciados.
- `anunciados`: `pasta`, `nome`, `fonte`, `url`, `data`. Só anúncio do próprio governo, com o endereço. Quem já está no cargo e fica entra também: a ficha
  diz que continua. O anúncio sai sozinho quando o registro traz a pessoa, ou 45 dias depois da posse.
- `novas`: ministérios anunciados que o Siorg ainda não tem, com o titular.
- `antigos`: ex-ministros que algum pedido de convocação chama só pelo nome, com o ministério que ocupavam e até quando. Só os que saíram até a posse de
  05/01/2027: dali em diante a coleta guarda sozinha quem deixa o cargo.

**Numa troca de ministro:** não é preciso fazer nada; o registro traz o nome e a data. Se a posse já houve e o registro atrasa, acrescente uma linha em
`confirmados`, com a notícia oficial. `/dados` avisa quais anunciados ainda não chegaram ao registro.

## `nomes.json`

Nome civil, como está no registro, e o nome por que a pessoa é conhecida ("ANTONIO WALDEZ GOES DA SILVA": "Waldez Góes"). Só para quem não é nem foi
deputado ou senador: o de quem foi vem dos cadastros da Câmara e do Senado. As exceções são Jorge Viana, senador antes de 2019, e João Campos, que a Câmara
registra como "João H. Campos".

## `fundos.json`

As unidades dos órgãos do orçamento que não são de ministério (encargos da União, operações de crédito, transferências), com o ministério que as administra e
o nome em linguagem simples. Aparecem na ficha em "Fora do orçamento da pasta", quando passam de 0,1% do orçamento dela.
