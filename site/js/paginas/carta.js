/* O mapa desenhado das fichas da cidade e do estado (window.C): o lugar na região, com rodovias, águas, área urbana e as
   cidades em volta. Tomou o lugar da imagem de satélite (pedido do André de 24/12/2026).
   A ficha traz a janela, o contorno do lugar e quem faz divisa; o resto vem de quadros que várias fichas dividem
   (recortes/regiao.py), lidos depois que a página já abriu. Sem os quadros, o contorno e o nome continuam na tela. */
window.C = (function () {
  'use strict';
  const { esc, json } = P;
  const W = 784, H = 480, LADO = 512;   // o desenho vai em meio ponto: a janela tem 392 por 240
  const REG = {};
  let nr = 0;

  /* o = { s: {v: [nível, pontos por pixel, x, y], d: contorno}, tipo: 'm' (municípios) ou 's' (estados), eu: código ou sigla,
     nome, alt, lugar(id, sede) → {nome, dica, url}, encarte: HTML, numeros: [[x, y, texto]] no lugar dos nomes,
     siglas: [[sigla, x, y]], minhas(ibge): cidade que tem preferência, amplia: título da janela grande, grande } */
  function figura(o) {
    if (!o.s || !o.s.v) return '';
    const k = 'carta' + nr++;
    REG[k] = o;
    return `<figure class="carta${o.grande ? ' carta--g' : ''}" data-carta="${k}"><div><svg viewBox="0 0 ${W} ${H}" role="group" aria-label="${esc(o.alt)}"><path class="eu" d="${o.s.d}"/></svg>${o.encarte || ''}${o.amplia ? `<button type="button" class="carta__bt" data-amplia="${k}" aria-haspopup="dialog" aria-label="Ampliar o mapa">${Q.AMPLIA}<span>Ampliar</span></button>` : ''}</div><figcaption class="sub">Mapa: IBGE</figcaption></figure>`;
  }

  function quadros([z, k, x, y]) {
    const r = [], lim = 2 ** (z - 1);
    for (let c = Math.floor(x / LADO); c * LADO < x + W / 2 / k; c++) for (let l = Math.floor(y / LADO); l * LADO < y + H / 2 / k; l++) if (c >= 0 && l >= 0 && c < lim && l < lim) r.push([c, l]);
    return r;
  }
  // desenha as figuras que ainda não foram desenhadas dentro de `raiz`
  const liga = raiz => raiz.querySelectorAll('[data-carta]:not([data-ok])').forEach(f => { f.dataset.ok = ''; pinta(f, REG[f.dataset.carta]); });

  async function pinta(fig, o) {
    const [z, k, x, y] = o.s.v, id = fig.dataset.carta, svg = fig.querySelector('svg');
    const qs = (await Promise.all(quadros(o.s.v).map(([c, l]) => json(`carta/${z}/${c}-${l}.json`).then(d => ({ d, x: (c * LADO - x) * 2 * k, y: (l * LADO - y) * 2 * k }), () => null)))).filter(Boolean);
    if (qs.length) {
      const sede = {}, cid = o.tipo === 'm', uf = String(o.eu).slice(0, 2);
      qs.forEach(q => (q.d.c || []).forEach(c => { sede[c[0]] = c; }));
      // cada quadro é cortado na própria borda: as camadas cobrem umas às outras sem emenda à vista
      const g = (c, f) => { const t = qs.map(q => { const h = f(q.d); return h ? `<g transform="translate(${q.x.toFixed(2)} ${q.y.toFixed(2)}) scale(${k})" clip-path="url(#${id}q)">${h}</g>` : ''; }).join(''); return t ? `<g class="${c}">${t}</g>` : ''; };
      const camada = (n, c) => g(c, d => d[n] ? `<path d="${d[n]}"/>` : ''), lugares = d => (cid ? d.m : d.s) || [];
      const area = ([i, d]) => { const l = o.lugar(i, sede[i]) || {}; return `<a href="${l.url}" tabindex="-1" data-i="${i}" aria-label="${esc(l.nome || 'Município vizinho')}"${cid && i.slice(0, 2) !== uf ? ' class="fora"' : ''}><path d="${d}"${l.dica ? ` data-d="${esc(l.dica)}"` : ''}/></a>`; };
      const urb = camada('u', 'urb');
      svg.innerHTML = `<defs><clipPath id="${id}q"><rect x="-1" y="-1" width="1026" height="1026"/></clipPath><clipPath id="${id}e"><path d="${o.s.d}"/></clipPath></defs>
        <rect class="mar" width="${W}" height="${H}"/>${camada('p', 'pais')}${g('lug', d => lugares(d).map(area).join(''))}<path class="eu-f" d="${o.s.d}"/>${urb}${urb ? `<g clip-path="url(#${id}e)">${urb.replace('class="urb"', 'class="urb urb--eu"')}</g>` : ''}${camada('a', 'agua')}
        ${g('div', d => `<path d="${lugares(d).map(l => l[1]).join('')}"/>`)}${camada('e', 'via')}${camada('f', 'br0')}${camada('f', 'br')}<path class="eu" d="${o.s.d}"/><g class="nms"></g>`;
      fig.classList.add('carta--ok');
      // o município que passa de um quadro para outro acende inteiro
      const acende = ev => { const a = ev.target.closest && ev.target.closest('a[data-i]'); svg.querySelectorAll('.on').forEach(e => e.classList.remove('on')); if (a && ev.type === 'pointerover') svg.querySelectorAll(`a[data-i="${a.dataset.i}"]`).forEach(e => e.classList.add('on')); };
      svg.addEventListener('pointerover', acende); svg.addEventListener('pointerleave', acende);
    } else svg.insertAdjacentHTML('beforeend', '<g class="nms"></g>');
    if (document.fonts && document.fonts.load) await Promise.all(['400 13px Geist', '500 15px Geist'].map(f => document.fonts.load(f))).catch(() => {});
    const escreve = () => { if (fig.isConnected) svg.querySelector('.nms').innerHTML = nomes(fig, svg, o, qs); };
    if (window.ResizeObserver) new ResizeObserver(escreve).observe(svg); else escreve();
  }

  // ---------- os nomes: cada um só entra se couber sem encostar em outro; a cidade da ficha primeiro, depois as mais populosas ----------
  let regua = null;
  const largura = (t, px, peso) => { regua = regua || document.createElement('canvas').getContext('2d'); regua.font = `${peso} ${px}px Geist, system-ui, Arial, sans-serif`; return regua.measureText(t).width; };
  function nomes(fig, svg, o, qs) {
    const cx = svg.getBoundingClientRect(), z = P.zoom(), L = cx.width / z, e = L / W, A = H * e, G = L > 600, k = o.s.v[1];
    if (!L) return '';
    const ocupa = [...fig.querySelectorAll('.enc, .carta__bt')].map(x => x.getBoundingClientRect()).filter(r => r.width).map(r => [(r.left - cx.left) / z - 5, (r.top - cx.top) / z - 5, (r.right - cx.left) / z + 5, (r.bottom - cx.top) / z + 5]);
    const cabe = b => b[0] >= 4 && b[1] >= 3 && b[2] <= L - 4 && b[3] <= A - 3 && !ocupa.some(c => b[0] < c[2] && b[2] > c[0] && b[1] < c[3] && b[3] > c[1]);
    const u = v => (v / e).toFixed(1), out = [];
    // o nome que corta o contorno do lugar fica difícil de ler: só vai ali se não couber em outro lado do ponto
    const linha = svg.querySelector('path.eu'), dentro = (x, y) => { const q = svg.createSVGPoint(); q.x = x / e; q.y = y / e; return linha.isPointInFill(q); };
    const corta = b => { const d = dentro(b[0], b[1]); return [0, .25, .5, .75, 1].some(f => { const x = b[0] + (b[2] - b[0]) * f; return dentro(x, b[1]) !== d || dentro(x, b[3]) !== d; }); };
    // o ponto da sede e o nome à direita, à esquerda, em cima ou embaixo dele
    function sede(x, y, t, px, r, c) {
      const w = largura(t, px, c === 'eu-n' ? 500 : 400), h = px * 1.22, f = r + 5;
      if (!cabe([x - r, y - r, x + r, y + r])) return false;
      const l = [[x + f, y, 'start'], [x - f, y, 'end'], [x, y - r - h / 2 - 1, 'middle'], [x, y + r + h / 2 + 1, 'middle']].map(([a, b, m]) => ({ a, b, m, cx: m === 'start' ? [a, b - h / 2, a + w, b + h / 2] : m === 'end' ? [a - w, b - h / 2, a, b + h / 2] : [a - w / 2, b - h / 2, a + w / 2, b + h / 2] })).filter(z => cabe(z.cx)), p = c === 'eu-n' ? l[0] : l.find(z => !corta(z.cx)) || l[0];
      if (!p) return false;
      ocupa.push([p.cx[0] - 4, p.cx[1] - 1, p.cx[2] + 4, p.cx[3] + 1], [x - r - 2, y - r - 2, x + r + 2, y + r + 2]);
      out.push(`<circle class="${c}" cx="${u(x)}" cy="${u(y)}" r="${u(r)}"/><text class="${c}" x="${u(p.a)}" y="${u(p.b + px * .35)}" text-anchor="${p.m}" font-size="${u(px)}">${esc(t)}</text>`);
      return true;
    }
    const pts = qs.flatMap(q => (q.d.c || []).map(c => ({ id: c[0], nome: c[1], pop: c[4], x: (q.x + c[2] * k) * e, y: (q.y + c[3] * k) * e }))).filter((p, i, l) => l.findIndex(z => z.id === p.id) === i);
    const eu = pts.find(p => p.id === String(o.eu)), px = G ? 14.5 : 13;
    if (o.tipo === 'm') { if (!eu || !sede(eu.x, eu.y, o.nome, G ? 19 : 15.5, G ? 5.5 : 4.5, 'eu-n')) out.push(`<text class="eu-n" x="${u(14)}" y="${u(25)}" font-size="${u(15.5)}">${esc(o.nome)}</text>`); }
    [...(o.siglas || []), ...(o.s.pais || [])].forEach(([t, x, y]) => { x *= e; y *= e; const w = largura(t, G ? 17 : 14, 500) + 4, b = [x - w / 2, y - 10, x + w / 2, y + 10]; if (cabe(b)) { ocupa.push(b); out.push(`<text class="uf" x="${u(x)}" y="${u(y + 5)}" text-anchor="middle" font-size="${u(G ? 17 : 14)}">${esc(t)}</text>`); } });
    (o.numeros || []).forEach(([x, y, t]) => { out.push(`<text class="num-v" x="${x}" y="${(y + 5 / e).toFixed(1)}" text-anchor="middle" font-size="${u(14)}">${esc(t)}</text>`); ocupa.push([x * e - 10, y * e - 9, x * e + 10, y * e + 9]); });
    if (o.numeros) return out.join('');
    const perto = pts.filter(p => p !== eu && p.x > 0 && p.y > 0 && p.x < L && p.y < A), minha = o.minhas || (() => false);
    perto.sort((a, b) => minha(b.id) - minha(a.id) || b.pop - a.pop);
    const lim = o.tipo === 's' ? (G ? 34 : 7) : G ? 40 : 9;
    let ct = 0;
    for (const p of perto) if (ct < lim && sede(p.x, p.y, p.nome, px, G ? 3 : 2.5, minha(p.id) === 2 ? 'cap' : 'viz')) ct++;
    // as placas das rodovias, onde sobrar lugar: primeiro as que mais andam neste mapa (a federal vale por duas), uma vez cada; no mapa
    // grande, de novo longe da primeira. No mapa do estado, só dentro dele
    const tam = G || innerWidth <= 860 ? 13 : 12, max = G ? 14 : o.tipo === 's' ? 0 : 3, rod = {};
    let np = 0;
    if (max) qs.forEach(q => (q.d.b || []).forEach(([t, anda, ...ps]) => { const r = rod[t] = rod[t] || { t, anda: 0, ps: [] }; r.anda += anda * (t.startsWith('BR') ? 2 : 1); for (let i = 0; i < ps.length; i += 2) r.ps.push([(q.x + ps[i] * k) * e, (q.y + ps[i + 1] * k) * e]); }));
    const placa = r => r.ps.some(([x, y]) => {
      const w = largura(r.t, tam, 400) + 10, h = tam + 6, b = [x - w / 2, y - h / 2, x + w / 2, y + h / 2];
      if (np >= max || r.em && Math.hypot(x - r.em[0], y - r.em[1]) < 240 || !cabe(b)) return false;
      r.em = [x, y]; np++; ocupa.push([b[0] - 14, b[1] - 6, b[2] + 14, b[3] + 6]);
      return out.push(`<rect class="placa" x="${u(b[0])}" y="${u(b[1])}" width="${u(w)}" height="${u(h)}" rx="${u(4)}"/><text class="placa-t" x="${u(x)}" y="${u(y + tam * .35)}" text-anchor="middle" font-size="${u(tam)}">${r.t}</text>`);
    });
    const lista = Object.values(rod).map(r => ({ ...r, ps: r.ps.filter(([x, y]) => x > 0 && y > 0 && x < L && y < A && (o.tipo !== 's' || dentro(x, y))).sort((a, b) => Math.hypot(a[0] - L / 2, a[1] - A / 2) - Math.hypot(b[0] - L / 2, b[1] - A / 2)) })).sort((a, b) => b.anda - a.anda);
    lista.forEach(placa);
    if (G) lista.filter(r => r.em).forEach(placa);
    return out.join('');
  }

  // o mesmo mapa, do tamanho da tela; no celular ele fica mais largo que ela e abre com o lugar no meio
  document.addEventListener('click', ev => {
    const b = ev.target.closest('[data-amplia]');
    if (!b) return;
    const o = REG[b.dataset.amplia], cel = innerWidth <= 860;
    const jan = Q.janela(o.amplia, cel ? 'Arraste o mapa para os lados. Toque em um lugar para abrir a ficha dele.' : 'Clique em um lugar do mapa para abrir a ficha dele.', figura({ ...o, amplia: '', encarte: '', grande: 1 }), 'jan--mapa');
    const cx = jan.querySelector('.carta > div'), sobra = cx.scrollWidth - cx.clientWidth;
    if (sobra > 0) { cx.tabIndex = 0; cx.scrollLeft = sobra / 2; }
    liga(jan);
  });

  return { figura, liga };
})();
