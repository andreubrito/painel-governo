/* O país por município, numa medida por vez (window.B). O navegador pinta os contornos de recortes/mapa/municipios.json, e por
   isso o mapa acompanha os filtros da lista: quem fica de fora perde a cor. Clicar num estado escolhe o estado; com um estado
   escolhido, entra o desenho dele, em que cada cidade abre a ficha. */
window.B = (function () {
  'use strict';
  const { esc, json, cor } = P;
  let pais = null;

  // [código, contorno] com o caminho pronto e a caixa dele: cada pedaço começa num ponto e segue em passos
  function forma([i, d]) {
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    d.split('M').forEach(s => {
      const v = s.match(/-?\d+/g) || [];
      for (let k = 0, x = 0, y = 0; k + 1 < v.length; k += 2) {
        x += +v[k]; y += +v[k + 1];
        x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
      }
    });
    return { i, d, p: new Path2D(d), x0, y0, x1, y1 };
  }
  const carrega = () => pais = pais || json('mapa/municipios.json').then(g => ({ w: g.w, h: g.h, uf: g.uf.map(forma), m: g.m.map(forma) })).catch(e => { pais = null; throw e; });

  /* o = { cx: onde entra, tom(ibge) → 0 a 4, 'x' (sem o dado) ou null (fora dos filtros), dica(ibge), rotulo,
     ufs: os estados que enchem o quadro (sem isso, o país) e uf_de(ibge), marca: poucas cidades, para ganharem um anel, endereco(uf), escolhe(uf),
     desenhadas(conjunto dos códigos que o desenho traz) } */
  async function brasil(o) {
    const g = await carrega();
    if (!o.cx.isConnected) return;
    let e = 1, vx = 0, vy = 0;
    if (o.ufs) {
      const l = g.uf.filter(u => o.ufs.includes(u.i)), x0 = Math.min(...l.map(u => u.x0)), y0 = Math.min(...l.map(u => u.y0)), x1 = Math.max(...l.map(u => u.x1)), y1 = Math.max(...l.map(u => u.y1)), folga = 24;
      e = Math.min(g.w / (x1 - x0 + 2 * folga), g.h / (y1 - y0 + 2 * folga));
      vx = (x0 + x1 - g.w / e) / 2; vy = (y0 + y1 - g.h / e) / 2;
    }
    o.cx.innerHTML = `<div class="mbr"><canvas></canvas><svg viewBox="${[vx, vy, g.w / e, g.h / e].map(v => v.toFixed(1)).join(' ')}" role="group" aria-label="${esc(o.rotulo)}">${g.uf.filter(u => !o.ufs || o.ufs.includes(u.i)).map(u => `<a href="${esc(o.endereco(u.i))}" data-uf="${u.i}" aria-label="${esc(P.UFS[u.i])}"><path d="${u.d}"/></a>`).join('')}${(o.marca || []).length ? g.m.filter(m => o.marca.includes(m.i)).map(m => `<circle cx="${(m.x0 + m.x1) / 2}" cy="${(m.y0 + m.y1) / 2}" r="${(Math.max(m.x1 - m.x0, m.y1 - m.y0) / 2 + 12 / e).toFixed(1)}"/>`).join('') : ''}<path class="mbr__m"/></svg></div>`;
    const caixa = o.cx.firstElementChild, tela = caixa.firstElementChild, c = tela.getContext('2d'), alvo = caixa.querySelector('.mbr__m');
    const vis = o.ufs ? g.m.filter(m => o.ufs.includes(o.uf_de(m.i))) : g.m;
    function pinta() {
      const dpr = Math.min(3, (window.devicePixelRatio || 1) * P.zoom()), k = caixa.clientWidth * dpr / g.w * e;
      if (!k) return;
      tela.width = Math.round(g.w * k / e); tela.height = Math.round(g.h * k / e);
      c.setTransform(k, 0, 0, k, -vx * k, -vy * k);
      c.lineJoin = 'round';
      const tons = [1, 2, 3, 4, 5].map(x => cor('mapa-' + x)), perto = e > 1.7;
      vis.forEach(m => {
        const t = o.tom(m.i), tinta = t == null ? cor('mapa-fora') : t === 'x' ? cor('mapa-vazio') : tons[t];
        c.fillStyle = tinta;
        c.fill(m.p, 'evenodd');
        // na escala do país, o fio tem a cor da própria cidade e só fecha a fresta entre vizinhas; de perto, separa uma da outra
        c.strokeStyle = perto ? cor(t === 'x' ? 'ponto' : 'branco') : tinta;
        c.lineWidth = (perto ? .5 : .8) * dpr / k;
        c.stroke(m.p);
      });
    }
    pinta();
    o.desenhadas(new Set(g.m.map(m => m.i)));
    const olho = new ResizeObserver(() => { if (caixa.isConnected) pinta(); else olho.disconnect(); });
    olho.observe(caixa);
    // a cidade embaixo do cursor: a de cima é a pintada por último
    const acha = ev => {
      const r = caixa.getBoundingClientRect(), X = ev.clientX - r.left, Y = ev.clientY - r.top, x = vx + X * g.w / e / r.width, y = vy + Y * g.h / e / r.height, q = tela.width / r.width;
      for (let j = vis.length; j--;) { const m = vis[j]; if (x >= m.x0 && x <= m.x1 && y >= m.y0 && y <= m.y1 && c.isPointInPath(m.p, X * q, Y * q, 'evenodd')) return m; }
      return null;
    };
    const larga = () => { alvo.removeAttribute('d'); delete caixa.dataset.d; };
    caixa.onpointermove = ev => {
      if (ev.pointerType !== 'mouse') return;
      const m = acha(ev), t = m && o.dica(m.i);
      if (!t) return larga();
      alvo.setAttribute('d', m.d); caixa.dataset.d = t;
    };
    caixa.onpointerleave = larga;
    caixa.onclick = ev => {
      const a = ev.target.closest('a[data-uf]');
      if (!a || ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
      ev.preventDefault(); larga(); o.escolhe(a.dataset.uf);
    };
  }

  // um estado: o mesmo desenho da página dele. o.uf = a sigla
  async function estado(o) {
    const g = await json(`mapa/${o.uf}.json`);
    if (!o.cx.isConnected) return;
    o.cx.innerHTML = Q.cidades(g, { tom: i => { const t = o.tom(i); return t == null ? 'f' : t; }, dica: (i, nome) => o.dica(i) || esc(nome), alt: o.rotulo });
    o.desenhadas(new Set(g.m.map(m => m[0])));
  }

  const desenha = o => (o.uf ? estado(o) : brasil(o)).catch(() => { if (o.cx.isConnected) o.cx.innerHTML = '<p class="sub">O mapa não está disponível nesta atualização.</p>'; });
  return { desenha };
})();
