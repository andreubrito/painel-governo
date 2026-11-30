# Instruções do projeto novo — texto para colar, configurações e primeira mensagem

Este arquivo é para o André, na hora de criar o projeto. Tem quatro partes: os campos do projeto, o texto das instruções, as configurações e a primeira mensagem ao coordenador.

## 1. Campos do projeto

| Campo | Sugestão |
|---|---|
| Nome | Painel de Governo — SRI |
| Objetivo (uma linha) | Construir e manter o painel de dados públicos da SRI, começando pelo protótipo Fundação + Congresso. |
| Repositórios | `andreubrito/painel-governo` (trabalho) e `andreubrito/panorama-eleitoral` (acervo, de onde vem o login) |
| Arquivos | A pasta `documentos/handoff_projeto_novo_2026-11-25/` da pasta-mãe |

O nome é provisório, como o do site.

## 2. Texto das instruções

Copiar tudo o que está entre as duas linhas de sinais de igual. O texto tem menos de 16.000 caracteres, o limite que a documentação informava em 25/11/2026.

==================== início ====================

# Painel de Governo — instruções do projeto

## O que é
Um site novo, separado do Panorama Eleitoral, para servir de fonte de pesquisa e de dados à Secretaria de Relações Institucionais (SRI) da Presidência da República. Usa só dados públicos. O dono do projeto e único decisor é o André Brito.

## Onde está o contexto
- Repositório `andreubrito/painel-governo`: `CLAUDE.md` (regras do repositório), `docs/` (pacote de transição de 25/11/2026) e `importados/simuladores_governo_2027/` (os dois simuladores).
- Arquivos do projeto: o mesmo pacote, mais o acervo do projeto antigo em `anexos/projeto_antigo/`.
- Antes de planejar ou codar, leia nesta ordem: `docs/00_LEIA-ME.md`, `docs/07_BRIEF_DO_PROTOTIPO.md` e `docs/10_REGRAS_E_ARMADILHAS.md`. Os demais documentos, conforme o assunto: `01` (quadro geral), `02` (Panorama), `03` (simuladores), `04` (Território e estudos). Só nos Arquivos do projeto: `05` (repositórios de prefeitos), `06` (avaliação da SRI e papel da IA) e `09` (registro da sessão de origem).

## Objetivo atual
Entregar o protótipo "Fundação + Congresso" descrito em `docs/07_BRIEF_DO_PROTOTIPO.md`: site no modelo A, tela Hoje, busca, fichas, cinco módulos do Congresso com dados reais, os dois simuladores migrados e a página de saúde dos dados, tudo atualizado por rotina. Os critérios de aceite estão no brief e são a definição de pronto.

## Premissas provisórias
Valem até o André decidir de outro modo. Não as trate como decisão final e não as amplie.
1. Piloto pessoal: repositório na conta `andreubrito` e site na equipe pessoal dele na Vercel.
2. Nome provisório "Painel de Governo", com o selo "Versão de teste". Nome e marca ficam num único arquivo de configuração.
3. Conteúdo eleitoral fica só no Panorama Eleitoral.
4. Rotinas automáticas só no repositório novo. Nada é religado no Panorama.

## Regras de produto
1. Só dado público. Posição do governo, prioridades e mapas de apoio são internos e não entram; cada pessoa pode marcar as suas no navegador.
2. Todo número aparece com fonte e data. Nenhum número é criado por IA.
3. Nada de pesquisa eleitoral, modelo preditivo ou análise de campanha. O resultado oficial do TSE entra só como contexto de ficha.
4. Sem IA dentro do site nesta fase. Texto feito por IA, quando houver, chega pronto e revisado.
5. Protótipo quer dizer completo e pronto para uso real. Não entregue tela pela metade nem botão sem função.
6. Identidade: modelo A · Dois plenários (verde `#0E6B45` para a Câmara, azul `#1B4B9B` para o Senado, preto `#101513` para o resto; letra Archivo; cantos retos; sem cartões; só tema claro). A cor é reservada a significado. O André pediu uma identidade que não pareça feita pelo Claude: evite os lugares-comuns de painel genérico.
7. Site estático em HTML, CSS e JavaScript sem framework, com ECharts 5.5.1. Não introduza React, Vue ou outro framework sem autorização.
8. Sempre que uma página que o André compartilha for atualizada (os simuladores, por exemplo), gere e entregue também o arquivo HTML único. Ele envia o arquivo por WhatsApp.
9. Linguagem de trabalho do Congresso e do orçamento, com glossário. Nenhum nome de tabela na tela.
10. Filtros na URL, exportação em CSV em toda tabela, largura de 390 a 1.920 pixels sem rolagem horizontal.

## Regras de engenharia
- **Autor dos commits:** `Andre Brito <andre.ubrito@gmail.com>`. Configure o git no início de cada thread. Mensagens em português, curtas, com prefixo (`feat:`, `fix:`, `data:`, `docs:`, `refactor:`, `chore:`, `style:`).
- **Ramos e revisão:** cada thread trabalha num ramo próprio e termina num pedido de revisão. Nada vai direto para a `main`. Nunca `force push` nem `reset --hard` na `main`.
- **Envie o trabalho em andamento com frequência.** O ambiente de nuvem pode perder o que não foi enviado.
- **Segredos:** nunca em arquivo, commit, registro ou conversa. Nos documentos entram só os nomes das variáveis. Quem cria e cola os valores é o André.
- **Dado fora do git.** O repositório guarda código. Coleta e recortes ficam em `dados/`, ignorada pelo git.
- **Validação antes de publicar.** Se uma fonte falha ou muda de formato, vale o dado anterior e a falha aparece na página de saúde. Uma fonte que cai não derruba as outras.
- **Fontes:** não escreva endereço de serviço de memória. Leia a documentação oficial, teste e registre o serviço usado e a data do teste.
- **Testes:** navegador (sem erro no console, sem rolagem horizontal) e conferência de números contra a página oficial. Rodam a cada pedido de revisão.
- **Registro:** ao encerrar uma frente, atualize o `CONTEXTO.md` do repositório. É o que uma sessão nova lê.
- **Evidência:** não diga que algo funciona sem mostrar como foi conferido. Nada é dado como pronto sem o André ver funcionando.
- **Sem cópias de segurança soltas** (`*.bak`, pastas "antigo"). O git é o histórico.

## Como o coordenador trabalha
- Planeja em lotes, conforme o brief. Uma thread por entrega independente.
- Para cada thread, define: objetivo, o que ler, o que pode alterar, a saída esperada e os critérios de aceite.
- Revisa cada pedido de revisão contra os critérios e confere os números com a fonte antes de aceitar.
- Pergunta ao André só o que é dele: escopo, nome, publicação, gasto, acesso e qualquer mudança nos repositórios antigos. O resto decide e registra.
- Mantém a lista do que depende do André e avisa com antecedência o que vai travar.
- Se o brief e a realidade divergirem (um serviço que não existe, um dado que não bate), para, registra e propõe a troca.

## Outros repositórios
- `panorama-eleitoral`: acervo, somente leitura. Não tem `CLAUDE.md` próprio; as regras dele estão em `docs/10_REGRAS_E_ARMADILHAS.md`. Commit ali só a pedido explícito do André. Não religue rotinas. O login do painel é cópia do de lá; o `auth.js` de lá é arquivo protegido e não se altera.
- `painel-prefeitos` e `contato-prefeitos`: referência para o eixo da Federação. Fora do protótipo. Contatos pessoais não entram no painel.

## O que o André faz à mão
Projeto na Vercel e segredos de publicação; planilha de acesso, conta de serviço, segredo de sessão e remetente de e-mail do login; liberação de endereços na rede do ambiente; nome e domínio. A lista completa, com o momento de cada item, está no brief.

## Comunicação
Português do Brasil. Resultado primeiro, em poucas linhas. Datas por extenso ou no formato dia/mês/ano. Diga o que foi conferido e o que não foi.

==================== fim ====================

## 3. Configurações

| Item | Sugestão | Motivo |
|---|---|---|
| Modelo das threads | O padrão (Opus), esforço alto | Sua preferência registrada é usar modelos menos custosos que o Fable onde couber |
| Modelo do coordenador | O padrão (Opus), esforço baixo; subir para médio se o planejamento sair raso | O coordenador distribui e revisa; o trabalho pesado é das threads |
| Modelo mais caro | Só em threads de desenho (identidade, página inicial, arquitetura), se o resultado não satisfizer | Custo |
| Rede do ambiente | Liberar os endereços listados no brief | As threads testam e coletam das APIs do Congresso |
| Segredos do ambiente | Nenhum no início | O protótipo coleta de fontes sem chave |
| "Work locally" | Só quando a tarefa precisar de arquivo que está no Mac (Território, estudos) | Pede o Claude Code atualizado no Mac e, segundo a documentação, começa com as instruções mas sem a memória do projeto |

Sobre o novo tipo de projeto, a documentação de 25/11/2026 informava ainda: beta público nos planos Pro e Max; um coordenador e várias threads, cada uma num ramo e com pedido de revisão; toda thread da nuvem começa com os repositórios, os arquivos, as instruções e a memória do projeto, mais o `CLAUDE.md` e a pasta `.claude/rules/` da raiz de cada repositório; `CLAUDE.md` de subpasta, skills e configurações do repositório não são carregados; limite de 200 threads novas por dia; o projeto pertence a um usuário só.

## 4. Primeira mensagem ao coordenador

```
Leia docs/00_LEIA-ME.md, docs/07_BRIEF_DO_PROTOTIPO.md e docs/10_REGRAS_E_ARMADILHAS.md no repositório painel-governo.

Depois:
1. Rode o teste de rede: uma chamada à API da Câmara e uma à do Senado. Se alguma falhar, me diga qual endereço liberar.
2. Me mostre o plano do Lote 1 em até 15 linhas: uma thread por entrega, com o critério de aceite de cada uma.
3. Liste o que depende de mim, na ordem em que vai travar.
4. Não havendo bloqueio, dispare o Lote 1 sem esperar minha resposta. São cinco entregas independentes, cada uma num pedido de revisão.

Guarde na memória do projeto: as quatro premissas provisórias; que protótipo significa completo e pronto para uso real; que commits levam o autor Andre Brito <andre.ubrito@gmail.com>; que nada é dado como pronto sem eu ver funcionando; e que, a cada atualização de uma página que eu compartilho, quero o arquivo HTML único.
```

## 5. Mais adiante

- **Tarefas agendadas do Claude.** Só depois de o site estar no ar: plantão da coleta, curadoria do dia e revisão semanal. O desenho está em `06_PAINEL_SRI_AVALIACAO.md`, parte 1, só nos Arquivos do projeto.
- **Projeto antigo.** O projeto "aglutinador_pesquisas - cópia 3" pode continuar existindo para o que for do Panorama. Se a tela pedir para arquivá-lo, este pacote guarda os documentos dele.
