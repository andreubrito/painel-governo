/* Gráficos do Simulador de coalizões na tela em que são vistos. O pacote os desenha para a tela larga; no celular os
   nomes dos mandatos caíam uns sobre os outros, a legenda cobria o eixo e a régua de cores saía do quadro.
   Entra antes do script do pacote, na página do site e no arquivo único (ferramentas/montar.py). Muda só rótulo, margem
   e legenda: dado e escala são os do pacote. */
window.CO_GRAFICO = (function () {
  "use strict";
  const feitos = new Map();                                  // elemento -> último desenho pedido, para refazer quando a tela muda
  const estreito = el => el.clientWidth < 560;
  const junta = (a, b) => Object.assign({}, a, b);

  function ajusta(id, o, el) {
    const cel = estreito(el), letra = cel ? 13 : 12;          // 13 px é o piso de letra do painel no celular
    o = junta(o, {});
    ["xAxis", "yAxis"].forEach(e => { if (o[e]) o[e] = junta(o[e], { axisLabel: junta({ fontSize: letra }, o[e].axisLabel) }); });
    // a legenda mostra todos os nomes, em quantas linhas precisar, no lugar das páginas "1/3"
    if (o.legend) o.legend = junta(o.legend, { type: "plain", left: 0, itemWidth: 14, itemHeight: 10, itemGap: cel ? 12 : 16, textStyle: junta(o.legend.textStyle, { fontSize: letra + (cel ? 0 : 1) }) });
    if (id === "coCompGraf") {                               // o quórum vai em cima, longe dos números do eixo
      const s = o.series[0];
      const v = x => Math.round(x);                          // a dica do pacote mostrava o número com treze casas
      o.tooltip = junta(o.tooltip, { formatter: p => `${p[0].name}<br><b>${v(p[0].value[3])}</b> votos esperados<br>faixa de 80%: de ${v(p[0].value[0])} a ${v(p[0].value[1])}` });
      if (s.markLine) o.series = [junta(s, { markLine: junta(s.markLine, { label: junta(s.markLine.label, { position: "start", formatter: "quórum " + s.markLine.label.formatter, fontSize: 13 }) }) })];
      o.grid = junta(o.grid, { top: 30, left: cel ? 128 : o.grid.left });
      if (cel) o.yAxis = junta(o.yAxis, { axisLabel: junta(o.yAxis.axisLabel, { width: 118, overflow: "break", lineHeight: 16 }) });
    }
    if (id === "coH1" && cel) {                              // mandatos em duas linhas, alternados; Dilma 2 e Bolsonaro, vizinhos de linha, se afastam
      const s = o.series[0], area = s.markArea;
      o.series = [junta(s, { markArea: junta(area, { label: junta(area.label, { fontSize: 11 }), data: area.data.map((d, i) => [junta(d[0], { label: { offset: [({ 5: -7, 7: 7 })[i] || 0, i % 2 ? 0 : -15] } }), d[1]]) }) })].concat(o.series.slice(1));
    }
    if (id === "coH2" && cel) {                              // colunas de 25 px: o mandato sobe inclinado; a régua cabe no quadro
      o.grid = junta(o.grid, { left: 112, right: 14, top: 62 });
      o.xAxis = junta(o.xAxis, { axisLabel: junta(o.xAxis.axisLabel, { rotate: 45 }) });
      o.visualMap = junta(o.visualMap, { itemHeight: 90, textStyle: junta(o.visualMap.textStyle, { fontSize: 13 }) });
    }
    return o;
  }

  // a área do desenho começa abaixo da legenda, tenha ela uma linha ou cinco
  function folga(g, o) {
    const leg = g.getModel().getComponent("legend");
    if (!leg || !o.grid) return;
    const alto = Math.ceil(g.getViewOfComponentModel(leg).group.getBoundingRect().height), topo = alto + (o.series[0].markArea ? (estreito(g.getDom()) ? 46 : 30) : 14);
    g.setOption({ grid: { top: topo } });
  }

  function desenha(g, id, opt, el) {
    const o = ajusta(id, opt, el);
    g.setOption(o, true); folga(g, o);
    feitos.set(el, { g: g, id: id, opt: opt, larg: el.clientWidth });
    if (!el.hasAttribute("role")) {                          // quem usa leitor de tela ouve o título do quadro
      const caixa = el.closest(".co-card"), h = caixa && caixa.querySelector("h2");
      if (h) { el.setAttribute("role", "img"); el.setAttribute("aria-label", "Gráfico: " + h.textContent.trim()); }
    }
  }
  let espera;
  window.addEventListener("resize", () => { clearTimeout(espera); espera = setTimeout(() => feitos.forEach((f, el) => { if (el.clientWidth && el.clientWidth !== f.larg) desenha(f.g, f.id, f.opt, el); }), 160); });
  // no telão a página do site cresce 25% (no_site.css): o desenho ganha pontos para não borrar, e a posição do cursor, que o
  // navegador dá em pixels da tela, volta para pixels da página
  const zoom = () => document.documentElement.currentCSSZoom || 1;
  desenha.novo = el => {
    ["mousemove", "mousedown", "mouseup", "click", "mouseout"].forEach(t => el.addEventListener(t, ev => { const k = zoom(); if (k !== 1) Object.defineProperties(ev, { offsetX: { value: ev.offsetX / k }, offsetY: { value: ev.offsetY / k } }); }, true));
    return echarts.init(el, null, { renderer: "canvas", devicePixelRatio: (window.devicePixelRatio || 1) * zoom() });
  };
  return desenha;
})();
