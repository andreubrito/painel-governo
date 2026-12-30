/* Os números das cidades por região do IBGE, na página do estado (window.D; pedido do André de 30/12/2026): a escolha entre municípios,
   regiões imediatas e regiões intermediárias, o mapa, a lista e a tabela de cada uma. Tudo chega somado de recortes/regioes.py; aqui o
   valor por habitante é a soma da região dividida pelos habitantes dela, nunca a média do que as cidades têm. */
window.D = (function () {
  'use strict';
  const { esc } = P, { n, inteiro, plural, soma } = Q;
  const NIVEL = {
    imediata: { um: 'região imediata', varias: 'regiões imediatas', rot: 'Regiões imediatas', curto: 'Imediatas', diz: 'reúne cidades próximas em volta de um centro, onde os moradores buscam comércio, trabalho, saúde e escola. Tomou o lugar da microrregião' },
    intermediaria: { um: 'região intermediária', varias: 'regiões intermediárias', rot: 'Regiões intermediárias', curto: 'Intermediárias', diz: 'junta regiões imediatas em volta de uma cidade de maior influência. Tomou o lugar da mesorregião' },
  };
  // o valor de cada medida na região: [campo da soma, para quantos habitantes, casas] ou [campo pronto, 0, casas]
  const VALOR = { emendas: ['emp', 1, 0], repasses: ['rep', 1, 0], bolsa: ['bf', 1000, 1], casas: ['mcmv', 1000, 1], pac: ['pac_v', 1, 0], medicos: ['mm', 1e4, 1],
    voto1: ['pres1', 0, 1], voto: ['pres', 0, 1], populacao: ['pop', 0, 0], idh: ['idh', 0, 3], renda: ['renda', 0, 0], idade: ['idade', 0, 0] };
  const valor = (x, k) => { const [c, por, casas] = VALOR[k], v = x[c]; return v == null || (por && !x.pop) ? null : +(por ? por * v / x.pop : v).toFixed(casas); };

  /* o = { r: recortes/regioes/<UF>.json, uf, MET: as medidas da página, ref, w e h: o quadro do mapa das cidades, mun: as cidades, notas: o
     que o mapa do estado avisa, csv: o fim do nome dos arquivos } */
  function abre({ r, uf, MET, ref, w, h, mun, notas, csv }) {
    const L = {}, nomeDe = Object.fromEntries(mun.map(m => [m.id, m.nome])), LM = Object.fromEntries(mun.map(m => [m.id, m]));
    Object.keys(NIVEL).forEach((nv, j) => {
      L[nv] = r[nv].map((x, i) => ({ ...Object.fromEntries(r.campos.map((c, z) => [c, x[z]])), nv, i, ids: [], mapa: ((r.mapa || {})[nv] || [])[i], autor: t => (((r.autor || {})[nv] || {})[t] || [])[i] || [0, 0] }));
      Object.entries(r.de).forEach(([id, p]) => { if (LM[id]) L[nv][p[j]].ids.push(id); });
    });
    const temMapa = !!(r.mapa && w), url = (x, k) => `/estado?uf=${uf}&aba=municipios${k && k !== Object.keys(MET)[0] ? '&mapa=' + k : ''}&${x.nv}=${encodeURIComponent(x.nome)}#mapa-cidades`;
    const liga = (x, k) => Q.lk(esc(url(x, k)), esc(x.nome)), diz = (k, v) => v == null ? 'sem registro' : MET[k][2](v) + (MET[k][5] ? ' ' + MET[k][5] : '');
    const anos = ref.em && ref.em.anos, porMil = { bolsa: 'mil', casas: 'mil', medicos: '10 mil' };
    // o que cada número é na região, no lugar da explicação da cidade
    const explica = k => ({
      emendas: () => `Emendas dos orçamentos de ${anos[0]} a ${anos[anos.length - 1]} empenhadas nas cidades da região, divididas pelos habitantes dela`,
      repasses: () => `O que a União repassou em ${ref.rep.ano_cheio} às prefeituras e aos fundos municipais da região, dividido pelos habitantes dela`,
      bolsa: () => `Famílias atendidas nas cidades da região por mil habitantes, ${T.mesAno(ref.bf.meses[ref.bf.meses.length - 1])}`,
      casas: () => 'Moradias contratadas nas cidades da região com recursos do orçamento desde 2009, por mil habitantes',
      pac: () => 'Propostas das prefeituras da região já selecionadas, em valor por habitante',
      medicos: () => `Médicos do programa em atividade nas prefeituras da região por 10 mil habitantes, ${P.data(ref.mm.em)}`,
      populacao: () => `Habitantes, na soma das cidades da região, IBGE, ${ref.ibge.pop}`,
      idh: () => `${MET.idh[3].split(',')[0]} da cidade do meio de cada região. O IDH só é calculado por cidade e por estado`,
      renda: () => `Rendimento de todos em casa, por mês, dividido pelos moradores da região, no Censo de ${ref.perfil.censo}`,
      idade: () => `Metade dos moradores da região tem menos que essa idade e metade tem mais, no Censo de ${ref.perfil.censo}`,
    }[k] || (() => `${MET[k][3]}, na soma das cidades da região`))();

    // os tons: até cinco grupos com o mesmo número de regiões. São poucas em muitos estados (duas no Acre, quatro em Pernambuco), então a
    // legenda diz o que cada grupo tem de fato, do menor ao maior valor
    function tons(k, nv) {
      const s = L[nv].map(x => valor(x, k)).filter(v => v > 0).sort((a, b) => a - b), c = [...new Set([1, 2, 3, 4].map(i => s[Math.floor(i * s.length / 5)]))].filter(v => v > s[0]), m = c.length + 1;
      const grupo = v => c.filter(x => v >= x).length, tom = g => m === 1 ? 2 : Math.round(4 * g / (m - 1));
      return { tom: v => v > 0 ? tom(grupo(v)) : 'x', leg: !s.length ? '' : `<div class="leg2">${Array.from({ length: m }, (_, g) => { const l = s.filter(v => grupo(v) === g), a = MET[k][2](l[0]), b = MET[k][2](l[l.length - 1]); return `<span><i style="background:var(--mapa-${tom(g) + 1})"></i>${a === b ? a : `${a} a ${b}`}</span>`; }).join('')}</div>` };
    }
    function mapa(k, nv) {
      if (!temMapa) return '<p class="sub">O mapa das regiões não está disponível nesta atualização.</p>';
      const t = tons(k, nv), id = 'rg' + REG.length;
      REG.push(L[nv].map(x => ({ nome: x.nome, x: x.mapa[1], y: x.mapa[2], tom: t.tom(valor(x, k)), valor: valor(x, k) == null ? '' : MET[k][2](valor(x, k)) })));
      return `<svg class="mv mv--r" data-rg="${id}" viewBox="0 0 ${w} ${h}" role="group" aria-label="${esc(`Mapa ${P.deUf(uf)} por ${NIVEL[nv].um}: ${MET[k][0]}`)}">${L[nv].map(x => `<a href="${esc(url(x, k))}" tabindex="-1" aria-label="${esc(x.nome)}"><path class="v${t.tom(valor(x, k))}" d="${x.mapa[0]}" data-d="${esc(`<b>${esc(x.nome)}</b><br>${P.maiuscula(NIVEL[nv].um)}, ${plural(x.n, 'município', 'municípios')}<br>${k === 'populacao' ? '' : `${esc(MET[k][0])}: ${diz(k, valor(x, k))}<br>`}${n(x.pop)} habitantes`)}"/></a>`).join('')}<g class="nms"></g></svg>`;
    }
    const nota = nv => `<p class="fonte">${notas ? notas + ' ' : ''}A ${NIVEL[nv].um} ${NIVEL[nv].diz}, na divisão do IBGE em vigor, de 2017. <a href="/sobre#regioes">Como as cidades são somadas</a></p>`;

    // a lista ao lado do mapa: tot(x) = [total, parte paga?]; m = como se escreve o total e o valor por habitante, a mesma de T.cidadesMais
    function lista(nv, tot, m, k, max = 15) {
      const l = L[nv].map(x => ({ x, v: tot(x) })).filter(a => a.v[0] > 0);
      if (!l.length) return '<p class="sub">Nenhum registro nas cidades do estado.</p>';
      const corpo = hab => {
        const d = a => hab ? a.x.pop / m.por : 1, o = l.slice().sort((a, b) => b.v[0] / d(b) - a.v[0] / d(a)), linhas = o.map(a => [liga(a.x, k), (hab ? m.fh : m.f)(a.v[0] / d(a)), a.v[0] / d(a), a.v[1] == null ? null : a.v[1] / d(a)]);
        const todas = soma(l.map(a => ({ v: a.v[0] })), 'v'), hb = soma(L[nv], 'pop') / m.por;
        return Q.abre(linhas.length, max, z => Q.fila(linhas.slice(0, z)), { rotulo: `Mostrar as ${linhas.length} regiões` }) + `<p class="sub" style="margin-top:12px">${hab ? `Na soma das cidades do estado, são <b>${m.fh(todas / hb)}</b> ${m.rot.toLowerCase()}.` : `Na soma das cidades do estado, <b>${m.f(todas)}</b>.`}</p>`;
      };
      return Q.troca('cidades', [['total', 'Total'], ['habitante', m.rot]], o => corpo(o !== 'total'), 'total', 'Como somar o valor de cada região');
    }
    const titulo = (nv, mais, max = 15) => L[nv].length > max ? `As ${max} ${NIVEL[nv].varias} ${mais}` : `As ${L[nv].length} ${NIVEL[nv].varias}`;

    // a tabela da aba Municípios; o filtro acha a região pelo nome dela ou pelo de uma cidade
    const COLS = [['emp', 'Emendas empenhadas'], ['pago', 'Emendas pagas'], ['rep', `Repasses${ref.rep ? ` de ${ref.rep.ano_cheio}` : ''}`], ['bf', 'Famílias no Bolsa Família'], ['mcmv', 'Moradias contratadas'], ['mcmv_ent', 'Moradias entregues'], ['pac_v', 'Novo PAC, propostas das prefeituras'], ['mm', 'Médicos do Mais Médicos']];
    const br = v => v == null ? '' : String(v).replace('.', ',');
    function tabela(k, nv, filtro) {
      const b = P.semAcento(filtro || ''), M = MET[k], so = k === 'populacao', l = L[nv].map(x => ({ x, v: valor(x, k), tem: b ? x.ids.filter(id => P.semAcento(nomeDe[id]).includes(b)) : [] })).filter(a => !b || a.tem.length || P.semAcento(a.x.nome).includes(b)).sort((a, c) => (c.v || 0) - (a.v || 0) || c.x.pop - a.x.pop), mx = Math.max(...L[nv].map(x => valor(x, k) || 0), 1e-9);
      if (!l.length) return '<p class="sub" style="padding:18px 0">Nenhuma região ou cidade com esse nome. Tente só uma parte dele.</p>';
      const onde = a => `${plural(a.x.n, 'município', 'municípios')}${a.tem.length ? `, com ${a.tem.slice(0, 3).map(id => esc(nomeDe[id])).join(', ')}${a.tem.length > 3 ? ` e mais ${a.tem.length - 3}` : ''}` : ''}`;
      return Q.abre(l.length, l.length > 18 ? 12 : l.length, z => Q.tq([['Região'], ...(so ? [] : [['Habitantes', 1]]), [esc(M[0]), 1]], l.slice(0, z).map(a => [`${liga(a.x, k)}<span class="sub">${onde(a)}</span>`, ...(so ? [] : [n(a.x.pop)]), a.v > 0 ? `${M[2](a.v)}${Q.trilho(a.v, mx)}` : '<span class="nada">Sem registro</span>']), 'tm'), { rotulo: `Mostrar as ${l.length} regiões`,
        pe: Q.csv(`${nv === 'imediata' ? 'regioes_imediatas' : 'regioes_intermediarias'}_${csv}`, [['Código IBGE', x => x.cod || ''], [P.maiuscula(NIVEL[nv].um), x => x.nome], ...(nv === 'imediata' ? [['Região intermediária', x => mae(x).nome]] : []), ['Municípios', x => x.n], ['Habitantes', x => x.pop], ...COLS.filter(c => L[nv].some(x => x[c[0]] != null)).map(([c, t]) => [t, x => br(x[c])]),
          ...Object.entries(MET).filter(([m]) => m !== 'populacao').map(([m, x]) => [m === 'idh' ? 'IDH da cidade do meio' : porMil[m] ? `${x[0]}, por ${porMil[m]} habitantes` : m === 'pac' ? 'Novo PAC por habitante' : x[0], y => br(valor(y, m))]), ['PIB por habitante', x => br(x.pib)]], l.map(a => a.x)) });
    }
    const mae = x => L.intermediaria[r.de[x.ids[0]][1]];
    const da = (id, nv) => (L[nv][(r.de[id] || [])[nv === 'imediata' ? 0 : 1]] || {}).nome || '';
    // a região que a URL pede, para mostrar as cidades dela; o lugar dela entre as do estado
    const pedida = () => { for (const nv of Object.keys(NIVEL)) { const q = P.param(nv), x = q && L[nv].find(y => P.semAcento(y.nome) === P.semAcento(q)); if (x) return x; } return null; };
    const posicao = (x, k) => { const v = valor(x, k), l = L[x.nv].map(y => valor(y, k)).filter(y => y != null); return v == null || l.length < 2 ? '' : `${l.filter(y => y > v).length + 1}ª entre as ${l.length} ${NIVEL[x.nv].varias} do estado`; };
    // o pedaço do mapa das cidades em que a região cabe com folga
    function janela(x) {
      let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
      ((x.mapa || [''])[0].match(/M[^Mz]*/g) || []).forEach(t => { const v = t.match(/-?\d+/g).map(Number); let a = 0, b = 0; for (let i = 0; i + 1 < v.length; i += 2) { a += v[i]; b += v[i + 1]; x0 = Math.min(x0, a); x1 = Math.max(x1, a); y0 = Math.min(y0, b); y1 = Math.max(y1, b); } });
      if (x1 < x0) return `0 0 ${w} ${h}`;
      const f = .1 * Math.max(x1 - x0, y1 - y0) + 8, lw = Math.min(w, Math.max(x1 - x0 + 2 * f, (y1 - y0 + 2 * f) / .52)), lh = Math.min(h, Math.max(y1 - y0 + 2 * f, lw * .45));
      const cola = (c, t, max) => Math.max(0, Math.min(max - t, c - t / 2));
      return [cola((x0 + x1) / 2, lw, w), cola((y0 + y1) / 2, lh, h), lw, lh].map(v => v.toFixed(1)).join(' ');
    }
    // as cidades da região, já desenhadas por Q.cidades, com o nome e o valor das que couberem
    function comNomes(svg, k, tom) {
      const l = [...svg.matchAll(/href="\/municipio\?id=(\d+)"[^>]*><path class="v\w+ sim"/g)].map(x => LM[x[1]]), id = 'rg' + REG.length;
      REG.push(l.map(m => ({ nome: m.nome, tom: tom(m), valor: MET[k][1](m) > 0 ? MET[k][2](MET[k][1](m)) : '' })));
      return svg.replace('<svg ', `<svg data-rg="${id}" `).replace(/<\/svg>$/, '<g class="nms"></g></svg>');
    }
    return { L, temMapa, mapa, comNomes, legenda: (k, nv) => (temMapa ? tons(k, nv).leg : '') + nota(nv), explica, lista, titulo, tabela, valor, liga, diz, da, pedida, posicao, janela };
  }

  // os três botões. No quadro estreito e no celular vale o nome curto
  const escolha = nv => `<div class="troca troca--r" role="group" aria-label="Como dividir o estado">${[['', 'Municípios', 'Municípios'], ...Object.entries(NIVEL).map(([k, x]) => [k, x.rot, x.curto])].map(([k, t, c]) => `<button type="button" data-por="${k}" aria-pressed="${k === nv}"${c === t ? '' : ` aria-label="${t}"`}>${c === t ? t : `<span class="lg">${t}</span><span class="ct">${c}</span>`}</button>`).join('')}</div>`;

  // ---------- os nomes no mapa: da região mais populosa à menos, só os que cabem dentro do contorno, com o valor embaixo quando ele também cabe ----------
  const REG = [];
  let regua = null, px = 13;
  const larg = t => { regua = regua || document.createElement('canvas').getContext('2d'); regua.font = `500 ${px}px Geist, system-ui, Arial, sans-serif`; return regua.measureText(t).width; };
  // em duas linhas, a quebra que deixa a linha mais comprida mais curta
  function quebra(t) {
    const p = t.split(' '), op = p.slice(1).map((_, i) => [p.slice(0, i + 1).join(' '), p.slice(i + 1).join(' ')]).filter(x => !x[1].startsWith('-'));
    return op.sort((a, b) => Math.max(...a.map(larg)) - Math.max(...b.map(larg)))[0];
  }
  function escreve(svg) {
    const m = svg.getScreenCTM(), e = m && m.a / P.zoom();
    if (!e || !svg.getBoundingClientRect().width) return;
    px = svg.getBoundingClientRect().width / P.zoom() > 900 ? 15 : 13;
    const ocupa = [], alto = px * 1.25, u = v => (v / e).toFixed(1), ps = svg.querySelectorAll(svg.matches('.mv--z') ? 'a > .sim' : 'a > path');
    svg.querySelector('.nms').innerHTML = REG[+svg.dataset.rg.slice(2)].map((r, i) => {
      if (r.x == null) { const c = ps[i].getBBox(); r = { ...r, x: +(c.x + c.width / 2).toFixed(1), y: +(c.y + c.height / 2).toFixed(1) }; }      // cidade: o meio do contorno
      const dentro = (x, y) => { const q = svg.createSVGPoint(); q.x = x; q.y = y; return ps[i].isPointInFill(q); }, duas = quebra(r.nome);
      for (const ls of [[r.nome, r.valor], duas && [...duas, r.valor], [r.nome], duas].filter(Boolean)) {
        const l = Math.max(...ls.map(larg)) / e, a = ls.length * alto / e, b = [r.x - l / 2, r.y - a / 2, r.x + l / 2, r.y + a / 2];
        // cada linha do texto fica dentro do contorno, de ponta a ponta, com a folga de uma letra
        if (!ls.every((t, k) => { const w = larg(t) / e / 2 - 3 / e, y = b[1] + (k + .5) * alto / e; return [-1, -.5, 0, .5, 1].every(f => dentro(r.x + f * w, y)); })) continue;
        if (ocupa.some(c => b[0] < c[2] && b[2] > c[0] && b[1] < c[3] && b[3] > c[1])) continue;
        ocupa.push(b);
        return `<text class="n${r.tom}" x="${r.x}" font-size="${u(px)}" text-anchor="middle">${ls.map((t, k) => `<tspan x="${r.x}" y="${(b[1] + ((k + .5) * alto + px * .35) / e).toFixed(1)}"${t === r.valor ? ' class="vl"' : ''}>${esc(t)}</tspan>`).join('')}</text>`;
      }
      return '';
    }).join('');
  }
  // escreve os nomes dos mapas novos, e de novo quando o mapa muda de tamanho ou sai de trás de uma aba
  function nomes(raiz) {
    const novos = [...raiz.querySelectorAll('svg[data-rg]:not([data-ok])')];
    if (!novos.length) return;
    novos.forEach(s => { s.dataset.ok = ''; });
    const fonte = document.fonts && document.fonts.load ? document.fonts.load('500 13px Geist').catch(() => {}) : Promise.resolve();
    fonte.then(() => novos.forEach(s => { if (window.ResizeObserver) new ResizeObserver(() => { if (s.isConnected) escreve(s); }).observe(s); else escreve(s); }));
  }
  return { NIVEL, abre, escolha, nomes };
})();
