# Ferramentas de governo

Os dois simuladores do Congresso de 2027, dentro do painel:

| Endereço | Página | Arquivo único para compartilhar |
|---|---|---|
| `/coalizoes` | Simulador de coalizões | `/ferramentas/Simulador_de_Coalizoes_2027.html` |
| `/comissoes` | Comissões e blocos | `/ferramentas/Comissoes_e_Blocos_2027.html` |

## Como são montados

`montar.py` é chamado pelo `scripts/montar_site.py`. Ele lê o pacote original em
`importados/simuladores_governo_2027/coalizoes/` (modelos, estilos, scripts e dados das etapas 18 e 20) e troca só o
que vinha do site hospedeiro:

- cabeçalho: o do painel, o mesmo das outras páginas (`site/parciais/topo.html`, com menu e busca). O estilo dele é
  copiado do trecho marcado `>>> cabeçalho` em `site/estilo/painel.css`, e a página carrega `/js/painel.js`;
- login: o do painel (a verificação de sessão fica no `middleware.js`), sem `auth.js`;
- folha base: não há `styles.css`; a letra Geist vem de `/vendor/`;
- ECharts 5.5.1: de `/vendor/echarts.min.js`, não do jsDelivr;
- nome do site no título e texto do selo: de `config/site.json`.

## Paleta

Os simuladores usam a identidade do painel (Ficha, desde 23/12/2026) sem mudar o pacote:

- `montar.py` lê o bloco `:root` de `site/estilo/painel.css` e o põe na folha dos simuladores;
- `paleta.css` liga as variáveis do pacote (`--ink`, `--verde`, `--azul` e as de estado) aos tokens do painel e
  acerta cantos, abas e títulos; `suaviza`, em `montar.py`, troca o peso da letra e os fios pretos da folha do pacote;
- as poucas cores escritas no JavaScript do pacote (gráficos) são trocadas pela tabela `CORES_JS` de `montar.py`, que
  confere a contagem de cada troca: se o pacote mudar, a montagem para em vez de publicar cor errada;
- `no_site.css` vale só nas páginas do site: esconde a marca do pacote (o cabeçalho do painel já a mostra) e põe a
  barra fixa do simulador abaixo do menu fixo.

Os dois arquivos únicos são refeitos a cada montagem, com o nome do painel no título e a paleta, sem o cabeçalho do
site. O conteúdo é o mesmo do pacote.

## Estado sem cor (lote 4 de UX, 01/12/2026)

No painel, o estado bom deixou de ter cor: `--ok` é a cor do texto, e o verde fica só para a Câmara. Os simuladores
leem o mesmo token (`--okc` em `paleta.css`), então a chance alta de aprovar (75% ou mais) sai em tinta, na frase do
resultado e na tabela de cenários, e só a chance incerta (âmbar) e a baixa (vermelho) têm cor. A barra fixa do pacote já funcionava assim.

Conferido em 01/12/2026: os dois arquivos únicos refeitos diferem dos anteriores só nesse token (comparação byte a
byte), e os testes originais do pacote, na mesma cópia com a expectativa de paleta, dão "tudo certo" nos dois.

## Conferência feita em 01/12/2026 (cabeçalho e paleta)

- Testes originais do pacote (`teste_pagina.py` e `teste_comissoes.py`) rodados numa cópia, sobre os arquivos únicos
  gerados aqui: "tudo certo" nos dois. Na cópia mudou uma expectativa só, a de cor: o teste pedia fundo branco e botão
  preto, e a paleta agora dá papel (`#F5F8F7`) e petróleo (`#0E3A46`). Números, cenários, salvar, exportar e larguras
  passam sem alteração. O teste do pacote em `importados/` não foi alterado.
- `node testes/navegador.js`: `/coalizoes` e `/comissoes` com o cabeçalho do painel, a busca com sugestões, o fundo e
  o título na paleta, sem rolagem horizontal em 390, 768, 1.280 e 1.920 pixels.
- `python testes/conferir_cores.py` lê também `ferramentas/*.css` e os tokens citados em `CORES_JS`.

## Conferência feita em 26/11/2026

- Reprodução do pacote (etapas 18 a 21 e `conferir_reproducao.py`): 41 arquivos idênticos, 8 iguais fora a data de
  geração, nenhum diferente.
- Testes originais (`testes/teste_pagina.py` e `testes/teste_comissoes.py`) rodados sobre os arquivos únicos gerados
  aqui: "tudo certo" nos dois.
- `node testes/navegador.js` em `/coalizoes` e `/comissoes`, com e sem aba no endereço: sem erro e sem rolagem
  horizontal em 390, 768, 1.280 e 1.920 pixels.

## O que falta para tirar o pacote de `importados/`

1. Mover `scripts/`, `site/`, `testes/` e `saida/` para `ferramentas/coalizoes/` e trocar `ORIGEM` em `montar.py`.
2. Decidir onde ficam os 33 MB de `dados/proc/` (fora do git, como o resto do dado do painel).
3. Avisar no Panorama, antes de redirecionar, que cenários e desenhos salvos no navegador não acompanham a mudança de
   endereço (as duas páginas exportam e importam).
