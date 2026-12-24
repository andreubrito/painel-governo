/* Leitura e teclado nos dois simuladores: entra antes do script do pacote, na página do site e no arquivo único (ferramentas/montar.py). */
(function () {
  "use strict";
  // letra branca sobre a cor do partido, ou preta quando o branco não chega ao contraste de 4,5
  window.CO_LETRA = cor => {
    const c = /^#([\da-f]{2})([\da-f]{2})([\da-f]{2})$/i.exec(cor);
    if (!c) return "#fff";
    const [r, g, b] = c.slice(1).map(x => { const v = parseInt(x, 16) / 255; return v <= .04045 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); });
    return 1.05 / (.2126 * r + .7152 * g + .0722 * b + .05) >= 4.5 ? "#fff" : "var(--ink)";
  };
  // a tabela que passa da largura rola também pelo teclado; a que cabe não vira parada do Tab
  const ve = new ResizeObserver(l => l.forEach(({ target: t }) => t.scrollWidth > t.clientWidth + 1 ? t.setAttribute("tabindex", "0") : t.removeAttribute("tabindex")));
  document.querySelectorAll(".co-tblwrap,.co-scroll").forEach(t => ve.observe(t));
})();
