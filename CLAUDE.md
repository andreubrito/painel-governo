# CLAUDE.md — Quadro Político

Site de dados públicos para a Secretaria de Relações Institucionais (SRI) da Presidência. Dono e decisor: André Brito. Estado, plano e contexto completos em `docs/`.

## Antes de trabalhar

1. Leia `CONTEXTO.md` (o que existe hoje e como rodar).
2. Leia `docs/07_BRIEF_DO_PROTOTIPO.md` (o que construir e os critérios de aceite) e `docs/10_REGRAS_E_ARMADILHAS.md`.
3. Para simuladores: `docs/03_FERRAMENTAS_DE_GOVERNO.md` e `importados/simuladores_governo_2027/LEIA-ME.md`.

## Git

```bash
git config user.name "Andre Brito"
git config user.email "andre.ubrito@gmail.com"
```

- Rode os dois comandos no início de toda sessão. Outro e-mail de autor pode bloquear a publicação na Vercel.
- Trabalhe num ramo próprio e termine num pedido de revisão. Nada direto na `main`.
- Nunca `force push`, `reset --hard` ou outra operação destrutiva na `main`.
- Envie o trabalho em andamento com frequência: o ambiente de nuvem pode perder o que não foi enviado.
- Mensagens em português, curtas, com prefixo: `feat:`, `fix:`, `data:`, `docs:`, `refactor:`, `chore:`, `style:`.

## Regras de produto

- Só dado público. Posição do governo, prioridades e mapas de apoio feitos pelo governo não entram. Exceção decidida pelo André em 07/12/2026: o tom dos discursos públicos de cada parlamentar e a média do partido vão ao site aberto, com os rótulos no repositório (`textos/tom/`).
- Todo número aparece com fonte e data. Nenhum número é criado por IA. O tom dos discursos (pedido do André em 07/12/2026) entra como contagem de rótulos lidos fora do site, com o método, o trecho literal de cada discurso e a concordância entre as leituras à vista (`ferramentas/tom/`).
- Nada eleitoral: pesquisa, modelo preditivo e análise de campanha ficam no Panorama Eleitoral. Resultado oficial do TSE só como contexto de ficha.
- Protótipo é completo e pronto para uso real: nada de tela pela metade nem botão sem função.
- Nome "Quadro Político" (escolha do André em 27/12/2026), endereço e selo "Versão de teste" (provisório) ficam num único arquivo de configuração.

## Regras de código

- Site estático em HTML, CSS e JavaScript sem framework; gráficos em ECharts 5.5.1. Não introduza React, Vue ou outro framework sem autorização.
- Identidade do modelo Ficha (aprovada pelo André em 23/12/2026; substitui o modelo A e a paleta Petróleo de 01/12): fundo branco, tinta `#17191C`, uma cor só, o petróleo `#0A6B7E`, para o que se clica e para o dado em destaque, com o tom claro `#A9CBD2` de par; cinzas no resto; verde `#2B7552` e azul `#3D5FA6` só onde a página separa Câmara de Senado; nenhuma cor por área, salvo no dossiê, que tem tons suaves por assunto (pedido do André em 30/12/2026); letra Geist, de 300 a 500, nunca pesada; só tema claro. Laranja só para voto contra e prazo que vence, vermelho só para falha. Sem enfeite, sem metáfora, sem mural de rostos e sem coluna de detalhes à direita: gráfico pequeno, tabela curta e foto pequena ao lado da barra.
- Toda cor vive nos tokens de `site/estilo/painel.css`. Página e gráfico não escrevem cor: usam o token (`var(--camara)`, `P.cor('camara')`). `testes/conferir_cores.py` reprova cor solta e contraste de texto abaixo de 4,5.
- De 390 a 1.920 pixels sem rolagem horizontal; filtros na URL; toda tabela exporta CSV.
- No celular (até 860 pixels): corpo em 16 px, nenhum texto abaixo de 13 px, controle com 44 px de altura de toque. `testes/navegador.js` mede cada rota e reprova.
- Coleta em Python, um coletor por fonte; uma fonte que falha não derruba as outras.
- Dado fora do git: `dados/` é ignorada. O repositório guarda só código.
- Validação antes de publicar: se falhar, vale o dado anterior e a falha aparece em `/dados`.
- Não escreva endereço de serviço público de memória: leia a documentação oficial, teste e registre o serviço e a data do teste.
- Sem `*.bak` nem pastas "antigo": o git é o histórico.

## Segredos

Nunca em arquivo, commit, registro ou conversa. Nos documentos entram só os nomes das variáveis. Quem cria e cola os valores é o André.

## Repositório público

Qualquer pessoa lê este repositório. Material interno não entra aqui: avaliações e planos internos da SRI, posição ou prioridade do governo. Esse material fica nos Arquivos do projeto, em `pacote_transicao_2026-11-25/` (na nuvem, `/mnt/project-files/`).

## Conferência e registro

- Não diga que algo funciona sem mostrar como foi conferido. Nada é dado como pronto sem o André ver funcionando.
- Contar elementos na página não prova que estão visíveis: confira posição e largura.
- Ao encerrar uma frente, atualize o `CONTEXTO.md`.
- Ao atualizar uma página que o André compartilha (os simuladores, por exemplo), gere também o arquivo HTML único.

## Pastas

| Pasta | Conteúdo |
|---|---|
| `docs/` | Pacote de transição de 25/11/2026: quadro geral, brief e regras. A avaliação da SRI fica só nos Arquivos do projeto |
| `importados/simuladores_governo_2027/` | Pacote original dos dois simuladores; sai daqui quando a migração for conferida |

As demais (`coleta/`, `tratamento/`, `validacao/`, `recortes/`, `ferramentas/`, `site/`, `api/`, `testes/`) nascem com o protótipo, conforme o brief.

## Idioma

Português do Brasil na comunicação, nos documentos e na interface. O código segue o padrão do arquivo editado.
