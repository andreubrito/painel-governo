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

- menu: o do painel, no desenho das páginas (classes `site-nav`);
- login: o do painel (a verificação de sessão fica no `middleware.js`), sem `auth.js`;
- folha base: não há `styles.css`; a letra Archivo vem de `/vendor/`;
- ECharts 5.5.1: de `/vendor/echarts.min.js`, não do jsDelivr;
- nome do site no título e texto do selo: de `config/site.json`.

Os dois arquivos únicos são refeitos a cada montagem, com o nome do painel no título. O conteúdo é o mesmo do pacote.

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
