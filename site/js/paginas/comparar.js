/* Os números básicos no alto da ficha e a comparação em tamanho grande (window.K), pedidos pelo André em 24/12/2026: cada número
   é um botão que abre a mesma medida numa linha larga, com o nome de cada estado ou cidade, e a lista inteira embaixo.
   A posição na linha é sempre o valor; quem encosta em outro sobe ou desce só para aparecer. */
window.K = (function () {
  'use strict';
  const { esc } = P, { n, inteiro } = Q;

  /* As medidas, na ordem dos botões. Cada uma: t = título, c = nome curto, f = como se escreve o valor, e = o mesmo no eixo,
     nota = o que ela é, barra = 0 quando o zero não diz nada (IDH, idade), log = 1 se o eixo pode ir de dez em dez vezes quando
     o maior valor passa de 30 vezes o menor, fonte = a coleta, quem = o nome da fonte quando a coleta junta várias */
  function medidas(ref, estado, comp) {
    const r = ref.rep, m = ref.em, p = ref.perfil, a = m && m.anos, v = comp && comp.pres;
    return Object.fromEntries([
      r && ['rep', { t: `Repasses da União por habitante, ${r.ano_cheio}`, c: 'Repasses', f: inteiro, nota: estado ? 'O que a União pagou no ano ao governo do estado e às prefeituras, dividido pela população.' : 'O que a União pagou no ano à prefeitura e aos fundos municipais, dividido pela população.', log: 1, fonte: 'transferencias' }],
      m && ['em', { t: `Emendas por habitante, ${a[0]} a ${a[a.length - 1]}`, c: 'Emendas', f: inteiro, nota: `Emendas dos orçamentos de ${a[0]} a ${a[a.length - 1]} já empenhadas, divididas pela população.`, fonte: 'empenhos' }],
      ref.bf && ['bf', { t: 'Famílias no Bolsa Família por mil habitantes', c: 'Bolsa Família', f: v => n(v), nota: `Famílias atendidas em ${F.mesAno(ref.bf.meses[ref.bf.meses.length - 1])} para cada mil habitantes.`, fonte: 'bolsa_familia' }],
      ref.mcmv && ['casas', { t: 'Moradias do Minha Casa, Minha Vida por mil habitantes', c: 'Minha Casa, Minha Vida', f: v => n(v, v ? 1 : 0), e: v => n(v, v % 1 ? 1 : 0), nota: 'Contratadas com recursos do orçamento desde 2009, entregues ou não, para cada mil habitantes. As de contrato desfeito e as financiadas pelo FGTS não entram.', fonte: 'mcmv' }],
      ref.pac && ['pac', { t: 'Novo PAC, valor por habitante', c: 'Novo PAC', f: inteiro, nota: `Propostas ${estado ? 'das prefeituras, do governo do estado e de outros' : 'da prefeitura'} já selecionadas, divididas pela população. É o valor da proposta, não do que já foi pago.`, fonte: 'novo_pac' }],
      ref.mm && ['medicos', { t: 'Mais Médicos por 10 mil habitantes', c: 'Mais Médicos', f: v => n(v, v ? 1 : 0), e: v => n(v, v % 1 ? 1 : 0), nota: `Médicos do programa em atividade em ${P.data(ref.mm.em)} para cada 10 mil habitantes.`, fonte: 'mais_medicos' }],
      ['pib', { t: `PIB por habitante, ${ref.ibge.pib}`, c: 'PIB', f: inteiro, nota: 'Tudo o que se produziu no ano, dividido pela população. Não é a renda de quem mora ali.', log: 1, fonte: p ? 'perfil' : 'municipios', quem: 'IBGE' }],
      ['pop', { t: `População, ${ref.ibge.pop}`, c: 'População', f: v => n(v), nota: `Habitantes, na estimativa do IBGE de ${ref.ibge.pop}.`, log: 1, fonte: 'municipios' }],
      p && ['idh', { t: estado ? `IDH, ${p.idh_uf[p.idh_uf.length - 1]}` : `IDH municipal, ${p.idh[p.idh.length - 1]}`, c: 'IDH', f: v => n(v, 3), e: v => n(v, 2), barra: 0, nota: `De 0 a 1, junta escola, tempo de vida e renda. ${estado ? 'O dos estados sai todo ano.' : 'O das cidades só sai com o Censo: o de 2022 ainda não foi publicado.'}`, fonte: 'perfil', quem: 'Atlas do Desenvolvimento Humano (Pnud, Ipea e Fundação João Pinheiro)' }],
      p && ['idade', { t: `Idade mediana, ${p.censo}`, c: 'Idade', f: v => `${n(v)} anos`, barra: 0, nota: 'Metade dos moradores tem menos que essa idade e metade tem mais.', fonte: 'perfil', quem: `IBGE, Censo de ${p.censo}` }],
      p && ['renda', { t: `Renda por pessoa, ${p.censo}`, c: 'Renda', f: inteiro, nota: 'Rendimento de todos em casa, por mês, dividido pelos moradores: é a média.', fonte: 'perfil', quem: `IBGE, Censo de ${p.censo}` }],
      ['area', { t: 'Área', c: 'Área', f: v => `${n(v)} km²`, log: 1, nota: 'Área do território, em quilômetros quadrados.', fonte: 'municipios' }],
      ['dens', { t: `Habitantes por km², ${ref.ibge.censo}`, c: 'Densidade', f: v => n(v, v < 10 ? 1 : 0), log: 1, nota: 'População do Censo dividida pela área.', fonte: 'municipios' }],
      // como votaram na Câmara os deputados de cada estado, com a mesma conta do voto com o governo dos partidos
      estado && comp && comp.campos_estados.includes('gov') && ['gov', { t: 'Voto dos deputados com o governo, desde 2023', c: 'Voto com o governo', f: x => Q.pc(x), e: x => Q.pc(x, 0), nota: 'Dos votos dos deputados do estado nas votações em que o Governo orientou Sim ou Não, quantos seguiram a orientação. Conta quem estava no mandato em cada data.', fonte: 'camara' }],
      // o voto para presidente, turno a turno: resultado oficial do TSE
      ...(v ? Object.keys(v.turnos).map(t => [+t === v.turno ? 'pres' : 'pres' + t, { t: `Votos em ${v.cands[0][0]} para presidente, ${t}º turno de 2026`, c: `${v.cands[0][0]}, ${t}º turno`, f: x => Q.pc(x), e: x => Q.pc(x, 0), nota: 'Parte dos votos válidos.', fonte: 'eleicoes' }]) : []),
    ].filter(Boolean));
  }
  // Atlas do Desenvolvimento Humano: as cinco faixas do IDH municipal
  const faixaIdh = v => v >= .8 ? 'Muito alto' : v >= .7 ? 'Alto' : v >= .6 ? 'Médio' : v >= .5 ? 'Baixo' : 'Muito baixo';

  // os números básicos, em faixa. l = [[medida, rótulo, valor, apoio, grupo]]; sem medida, não abre nada
  const fatos = (l, falta) => `<div class="fatos">${l.filter(Boolean).map(([k, rot, v, sub, g]) => { const t = `<span class="fatos__r">${rot}</span><span class="fatos__v"><strong${v.length > 11 ? ' class="lg"' : ''}>${v.replace(/ (km²|anos)$/, ' <small>$1</small>')}</strong>${k ? Q.AMPLIA : ''}</span><span class="sub">${sub}</span>`; return k ? `<button type="button" data-cmp="${k}${g ? '.' + g : ''}" aria-haspopup="dialog">${t}</button>` : `<div>${t}</div>`; }).join('')}${falta ? `<p class="fatos__n sub">${falta}</p>` : ''}</div>`;

  // posição de quem está na ficha entre os do grupo, do maior para o menor
  const lugarDe = (l, k, v) => l.filter(x => x[k] > v).length + 1;

  // ---------- o desenho ----------
  const f1 = v => v.toFixed(1);
  // marcas redondas do eixo; na escala de dez em dez, 1, 10, 100...
  function marcas(mn, mx, log, quantas) {
    if (log) { const r = []; for (let e = Math.ceil(Math.log10(mn) - 1e-9); 10 ** e <= mx * 1.0001; e++) r.push(10 ** e); return r; }
    if (mx <= mn) return [mn];
    const bruto = (mx - mn) / quantas, p = 10 ** Math.floor(Math.log10(bruto)), passo = [1, 2, 2.5, 5, 10].map(m => m * p).find(s => s >= bruto * .999), r = [];
    for (let v = Math.ceil(mn / passo - 1e-9) * passo; v <= mx + passo * 1e-9; v += passo) r.push(+v.toPrecision(10));
    return r;
  }
  // cada ponto na altura mais próxima da linha em que não encosta em nenhum outro; o primeiro da lista, que é maior (d0 é a distância até ele), fica nela
  function enxame(xs, d, d0) {
    const pos = [];
    xs.forEach((x, i) => {
      const viz = pos.map((p, j) => [...p, j ? d : d0]).filter(p => Math.abs(p[0] - x) < p[2] - .01), s = i % 2 ? 1 : -1;
      const alt = [0, ...viz.flatMap(p => { const h = Math.sqrt(p[2] ** 2 - (p[0] - x) ** 2); return [p[1] + h, p[1] - h]; })].sort((a, b) => Math.abs(a) - Math.abs(b) || (a - b) * s);
      pos.push([x, alt.find(y => viz.every(p => (p[0] - x) ** 2 + (p[1] - y) ** 2 >= p[2] ** 2 - .1))]);
    });
    return pos;
  }
  let regua = null;
  const largura = (t, px, peso) => { regua = regua || document.createElement('canvas').getContext('2d'); regua.font = `${peso} ${px}px Geist, system-ui, Arial, sans-serif`; return regua.measureText(t).width; };

  /* Os nomes em volta da linha, cada um ligado ao seu ponto por um traço que não atravessa outro nem encosta em outro nome ou
     ponto: reto quando dá; inclinado quando só assim se sai do meio dos vizinhos. Tenta várias ordens de escrita (sempre as
     mesmas, para o desenho não mudar de uma visita para outra) e fica com a que escreve mais nomes, mais perto da linha.
     pts = [{x, y, t, w, eu}]; todos = os pontos [[x, y]]; xm = onde passa o risco do meio */
  const DESVIOS = [[0], [10, -10, 20, -20, 32, -32, 46, -46, 62, -62]];
  // um traço é [x de cima, y de cima, x de baixo, y de baixo]
  const emY = (s, y) => s[0] + (s[2] - s[0]) * (y - s[1]) / (s[3] - s[1] || 1);
  const naCaixa = (s, c) => { const a = Math.max(s[1], c[1]), z = Math.min(s[3], c[3]); if (a >= z) return false; const u = emY(s, a), v = emY(s, z); return Math.max(u, v) > c[0] - 3 && Math.min(u, v) < c[2] + 3; };
  const cruza = (s, t) => { const a = Math.max(s[1], t[1]), z = Math.min(s[3], t[3]); return a < z && (emY(s, a) - emY(t, a)) * (emY(s, z) - emY(t, z)) < 0; };
  const distancia = (s, x, y) => { const dx = s[2] - s[0], dy = s[3] - s[1], k = Math.max(0, Math.min(1, ((x - s[0]) * dx + (y - s[1]) * dy) / (dx * dx + dy * dy || 1))); return Math.hypot(s[0] + k * dx - x, s[1] + k * dy - y); };
  function rotular(pts, todos, W, r, ALT, xm) {
    const base = [Math.min(...todos.map(p => p[1])) - r - 13, Math.max(...todos.map(p => p[1])) + r + 13], MAX = 7;
    let semente = 7, melhor = null;
    const sorte = () => (semente = (semente * 16807) % 2147483647) / 2147483647;
    for (let volta = 0; volta < (pts.length > 2 ? 260 : 1) && !(melhor && melhor.faltam === 0 && volta > melhor.volta + 60); volta++) {
      const cx = [], tr = [], sai = [];
      let custo = 0, faltam = 0;
      const livre = (b, t, p) => b[0] >= 0 && b[2] <= W && !cx.some(c => b[0] < c[2] && b[2] > c[0] && b[1] < c[3] && b[3] > c[1] || naCaixa(t, c))
        && !tr.some(u => naCaixa(u, b) || cruza(u, t)) && !todos.some(q => (q[0] !== p.x || q[1] !== p.y) && distancia(t, q[0], q[1]) < r + 1.5);
      // quem está na ficha escreve primeiro; os outros, da esquerda para a direita com cada vez mais acaso
      const ordem = pts.map(p => [p.eu ? -1e9 : (volta % 2 ? -p.x : p.x) + (sorte() - .5) * volta * 4, p]).sort((a, b) => a[0] - b[0]);
      for (const [, p] of ordem) {
        let achou = null;
        for (const ds of DESVIOS) for (let k = 0; k < MAX && !achou; k++) for (const s of [-1, 1]) for (const d of ds) for (const a of [0, 1, 2]) {
          const y = (s < 0 ? base[0] : base[1]) + s * k * ALT, ate = y - s * (ALT / 2 - 2), alto = Math.abs(ate - p.y), xe = p.x + d;
          if (Math.abs(d) > alto) continue;
          const f = (r + 1) / Math.hypot(d, alto), x0 = a === 0 ? xe - p.w / 2 : a === 1 ? xe - 4 : xe - p.w + 4, b = [x0 - 5, y - ALT / 2, x0 + p.w + 5, y + ALT / 2];
          const de = [p.x + d * f, p.y + s * alto * f], t = s < 0 ? [xe, ate, ...de] : [...de, xe, ate];
          if (!livre(b, t, p)) continue;
          const c = k * 2 + (a ? .6 : 0) + Math.abs(d) / 12 + (xm > b[0] && xm < b[2] ? 2.5 : 0) + sorte() * .8;
          if (!achou || c < achou.c) achou = { c, b, p, x: x0, y, t };
        }
        // quem está na ficha tem o nome escrito sempre, mesmo que o traço passe por cima de outros pontos
        if (!achou && p.eu) { const s = p.y > 0 ? 1 : -1, y = s < 0 ? base[0] : base[1], x0 = Math.min(Math.max(p.x - p.w / 2, 5), W - p.w - 5); const de = p.y + s * (r + 1), ate = y - s * (ALT / 2 - 2); achou = { c: 0, b: [x0 - 5, y - ALT / 2, x0 + p.w + 5, y + ALT / 2], p, x: x0, y, t: [p.x, Math.min(de, ate), p.x, Math.max(de, ate)] }; }
        if (achou) { cx.push(achou.b); tr.push(achou.t); sai.push(achou); custo += achou.c; } else { faltam++; custo += 1e3; }
      }
      if (!melhor || custo < melhor.custo) melhor = { custo, sai, faltam, volta };
    }
    return melhor.sai;
  }

  /* g = { l: [{id, nome, sigla, url, ...medidas}], eu: id, nome: 'capitais', um: '1ª' ou '1º' }; M = a medida. Desenha para a
     largura W, em pontos da tela: o texto nunca encolhe. Com sigla (estados e capitais), ela vai dentro do ponto; sem ela, os
     nomes vão em volta da linha */
  function linha(W, g, M, k) {
    const l = g.l.filter(x => x[k] != null), eu = l.find(x => x.id === g.eu), siglas = l[0] && l[0].sigla, estreito = W < 640;
    const vs = l.map(x => x[k]), mn = Math.min(...vs), mx = Math.max(...vs), log = M.log && mn > 0 && mx / mn > 30, e = log ? Math.log10 : v => v;
    let r = siglas ? (estreito ? 12 : 16) : l.length <= 60 ? (estreito ? 5 : 6) : l.length <= 260 ? 4.5 : 3.6;
    const ordem = [eu, ...l.filter(x => x !== eu).sort((a, b) => a[k] - b[k])].filter(Boolean), LIM = estreito ? 200 : 230;
    let X, pos;
    const raioEu = () => siglas ? r : Math.max(r * 1.45, 7);
    for (;;) {
      const pad = Math.max(r, 9) + 3, vao = r > 5 ? 2 : 1;
      X = v => mx > mn ? pad + (W - 2 * pad) * (e(v) - e(mn)) / (e(mx) - e(mn)) : W / 2;
      pos = enxame(ordem.map(x => X(x[k])), 2 * r + vao, (eu ? raioEu() : r) + r + vao);
      if (siglas || r < 1.6 || Math.max(...pos.map(p => p[1])) - Math.min(...pos.map(p => p[1])) <= LIM) break;
      r *= .85;
    }
    const med = Q.mediana(vs), xm = X(med), px = 14, ALT = 21;
    // no celular os pontos ficam sozinhos, com o nome só de quem está na ficha; a lista logo abaixo tem todos
    const grandes = l.length <= 40 ? ordem : [eu, ...l.slice().sort((a, b) => b[k] - a[k]).slice(0, 4), l.slice().sort((a, b) => a[k] - b[k])[0], ...l.slice().sort((a, b) => (b.pop || 0) - (a.pop || 0)).slice(0, 8)].filter((x, i, a) => x && a.indexOf(x) === i);
    const nomes = siglas ? [] : rotular((estreito ? [eu].filter(Boolean) : grandes).map(x => { const i = ordem.indexOf(x), t = x.nome; return { x: pos[i][0], y: pos[i][1], t, eu: x === eu ? 1 : 0, w: largura(t, x === eu ? 15.5 : px, x === eu ? 500 : 400) }; }), pos, W, r, ALT, xm);
    const ys = pos.map(p => p[1]).concat(nomes.map(z => z.y)), alto = Math.min(...ys) - Math.max(r, 11) - 30, baixo = Math.max(...ys) + Math.max(r, 11) + 12, H = Math.ceil(baixo - alto + 26);
    const eixo = marcas(mn, mx, log, estreito ? 3 : 6).map(v => [X(v), (M.e || M.f)(v)]);
    let ultimo = -1e9;
    const rotEixo = eixo.map(([x, t]) => { const w = largura(t, 13, 400), a = x - w / 2 < 0 ? 'start' : x + w / 2 > W ? 'end' : 'middle', x0 = a === 'start' ? x : a === 'end' ? x - w : x - w / 2; if (x0 < ultimo + 12) return ''; ultimo = x0 + w; return `<text class="ex" x="${f1(x)}" y="${f1(baixo + 20)}" text-anchor="${a}">${esc(t)}</text>`; }).join('');
    const tm = `No meio, ${M.f(med)}`, wm = largura(tm, 13, 400), am = xm - wm / 2 < 0 ? 'start' : xm + wm / 2 > W ? 'end' : 'middle';
    const dica = x => esc(`<b>${esc(x.nome)}</b><br>${M.f(x[k])}<br>${lugarDe(l, k, x[k])}${g.um} de ${l.length}`);
    const ponto = (x, i) => { const c = `<circle cx="${f1(pos[i][0])}" cy="${f1(pos[i][1])}" r="${f1(x === eu ? raioEu() : r)}"/>${siglas ? `<text x="${f1(pos[i][0])}" y="${f1(pos[i][1] + (estreito ? 4.4 : 4.8))}" text-anchor="middle">${x.sigla}</text>` : ''}`; return `<a href="${x.url}" data-i="${x.id}" data-d="${dica(x)}" tabindex="-1" aria-label="${siglas ? `${x.sigla}, ` : ''}${esc(x.nome)}: ${esc(M.f(x[k]))}"${x === eu ? ' class="eu"' : ''}>${c}</a>`; };
    return `<svg class="cmpl${siglas ? ' cmpl--s' : ''}" width="${W}" height="${H}" viewBox="0 ${f1(alto)} ${W} ${H}" role="group" aria-label="${esc(`${M.t}: ${l.length} ${g.nome}, de ${M.f(mn)} a ${M.f(mx)}. ${tm}.`)}">
      <g aria-hidden="true">${eixo.map(([x]) => `<path class="gr" d="M${f1(x)} ${f1(alto + 26)}V${f1(baixo + 4)}"/>`).join('')}<path class="ln" d="M0 0H${W}"/><path class="md" d="M${f1(xm)} ${f1(alto + 22)}V${f1(baixo + 4)}"/>
      <text class="mdt" x="${f1(am === 'start' ? 0 : am === 'end' ? W : xm)}" y="${f1(alto + 14)}" text-anchor="${am}">${esc(tm)}</text>${rotEixo}
      ${nomes.map(z => `<path class="tr${z.p.eu ? ' tr--eu' : ''}" d="M${f1(z.t[0])} ${f1(z.t[1])}L${f1(z.t[2])} ${f1(z.t[3])}"/><text class="nm${z.p.eu ? ' nm--eu' : ''}" x="${f1(z.x)}" y="${f1(z.y + 5)}">${esc(z.p.t)}</text>`).join('')}</g>
      ${ordem.map(ponto).slice(1).join('')}${ordem.length ? ponto(ordem[0], 0) : ''}</svg>${log ? '<p class="fonte">Nesta medida, cada marca do eixo vale dez vezes a anterior: sem isso, quase todos ficariam amontoados na ponta esquerda.</p>' : ''}`;
  }

  // a lista inteira, do maior para o menor, em colunas; quem está na ficha aparece mesmo quando fica fora da parte aberta
  function lista(g, M, k, csv) {
    const l = g.l.filter(x => x[k] != null).sort((a, b) => b[k] - a[k] || a.nome.localeCompare(b.nome, 'pt-BR')), mx = Math.max(...l.map(x => x[k]), 1e-9), eu = l.findIndex(x => x.id === g.eu);
    const li = (x, sep) => `<li data-i="${x.id}" class="${x.id === g.eu ? 'eu' : ''}${sep ? ' sep' : ''}"><i>${lugarDe(l, k, x[k])}</i>${x.sigla ? P.bandeira(x.sigla) : ''}<span><a href="${x.url}">${esc(x.nome)}</a></span><b>${M.f(x[k])}</b>${M.barra === 0 ? '' : Q.trilho(x[k], mx, null, x.id === g.eu ? '' : 'e')}</li>`;
    return Q.abre(l.length, l.length <= 45 ? 45 : 15, q => `<ol class="cmp__l${l[0] && l[0].sigla ? ' cmp__l--uf' : ''}">${l.slice(0, q).map(x => li(x)).join('')}${eu >= q ? li(l[eu], 1) : ''}</ol>`, { rotulo: `Mostrar as ${n(l.length)}`,
      pe: Q.csv(`${csv}_${k}`, [['Posição', x => lugarDe(l, k, x[k])], [g.nome === 'estados' ? 'Estado' : 'Cidade', x => x.nome], [M.t, x => String(x[k]).replace('.', ',')]], l) });
  }

  // ---------- a janela ----------
  /* o = { ref, estado: é a ficha de um estado?, nome, grupos: { '': grupo das réguas, uf: todas as cidades do estado }, csv }.
     O endereço guarda a medida (?comparar=idh ou ?comparar=idh.uf), para o link abrir a mesma comparação */
  function liga(raiz, o) {
    const MED = medidas(o.ref, o.estado, o.comp), tem = (k, g) => o.grupos[g] && MED[k] && o.grupos[g].l.some(x => x.id === o.grupos[g].eu && x[k] != null) && o.grupos[g].l.filter(x => x[k] != null).length > 3;
    const abrir = pedido => {
      let [k, gk = ''] = pedido.split('.');
      if (!tem(k, gk)) { if (tem(k, '')) gk = ''; else return P.params({ comparar: '' }); }
      let obs = null;
      const cx = Q.janela('', ' ', `<div class="cmp"><div class="cmp__m" role="group" aria-label="O que comparar"></div><div class="cmp__eu"></div><div class="cmp__d"></div><div class="cmp__t"></div></div>`, 'jan--cmp', () => { if (obs) obs.disconnect(); P.params({ comparar: '' }); });
      const el = s => cx.querySelector(s), meds = el('.cmp__m');
      function pinta() {
        const g = o.grupos[gk], M = MED[k], l = g.l.filter(x => x[k] != null), eu = l.find(x => x.id === g.eu), ks = Object.keys(MED).filter(x => tem(x, gk)), gs = Object.keys(o.grupos).filter(x => tem(k, x));
        P.params({ comparar: k + (gk ? '.' + gk : '') });
        cx.querySelector('h2').textContent = M.t; cx.querySelector('.jan__h .sub').textContent = M.nota;
        meds.innerHTML = ks.map(x => `<button type="button" data-med="${x}" aria-pressed="${x === k}">${MED[x].c}</button>`).join('');
        el('.cmp__eu').innerHTML = `<p><strong>${M.f(eu[k])}</strong><span><b>${esc(o.nome)}</b>, ${lugarDe(l, k, eu[k])}${g.um} de ${n(l.length)} ${g.nome}</span></p>${gs.length > 1 ? `<div class="troca" role="group" aria-label="Com quem comparar">${gs.map(x => `<button type="button" data-g="${x}" aria-pressed="${x === gk}">${esc(o.grupos[x].bt)}</button>`).join('')}</div>` : ''}`;
        el('.cmp__t').innerHTML = `${lista(g, M, k, o.csv)}<p class="fonte">${g.nota ? g.nota + ' ' : ''}${(M.quem ? P.fonte({ fontes: [M.quem], atualizado_em: (o.ref.fontes[M.fonte] || {}).atualizado_em }) : F.fontes(o.ref, [M.fonte, ...(['rep', 'em', 'bf', 'casas', 'pac', 'medicos'].includes(k) ? ['municipios'] : [])])).replace(/^<p[^>]*>|<\/p>$/g, '')}</p>`;
        desenha();
        const b = meds.querySelector('[aria-pressed="true"]');
        if (meds.scrollWidth > meds.clientWidth) meds.scrollLeft = b.offsetLeft - meds.offsetLeft - 20;
      }
      let W = 0;
      const desenha = () => { const d = el('.cmp__d'); W = d.clientWidth; if (W) d.innerHTML = linha(W, o.grupos[gk], MED[k], k); };
      cx.addEventListener('click', ev => {
        const m = ev.target.closest('[data-med]'), g = ev.target.closest('[data-g]');
        if (m) { k = m.dataset.med; pinta(); meds.querySelector(`[data-med="${k}"]`).focus({ preventScroll: true }); }
        else if (g) { gk = g.dataset.g; if (!tem(k, gk)) k = Object.keys(MED).find(x => tem(x, gk)); pinta(); el(`[data-g="${gk}"]`).focus({ preventScroll: true }); }
      });
      // o nome na lista acende o ponto na linha, e o contrário
      const acende = ev => { const a = ev.target.closest && ev.target.closest('[data-i]'), i = ev.type === 'pointerover' && a ? a.dataset.i : null; cx.querySelectorAll('.on').forEach(x => { if (x.dataset.i !== i) x.classList.remove('on'); }); if (i) cx.querySelectorAll(`[data-i="${i}"]`).forEach(x => x.classList.add('on')); };
      cx.addEventListener('pointerover', acende); cx.addEventListener('pointerleave', acende);
      pinta();
      if (document.fonts && document.fonts.load) Promise.all(['400 14px Geist', '500 15px Geist'].map(f => document.fonts.load(f))).then(desenha, () => {});
      if (window.ResizeObserver) { obs = new ResizeObserver(() => { if (el('.cmp__d').clientWidth !== W) desenha(); }); obs.observe(el('.cmp__d')); }
    };
    raiz.addEventListener('click', ev => { const b = ev.target.closest('[data-cmp]'); if (b) abrir(b.dataset.cmp); });
    if (P.param('comparar')) abrir(P.param('comparar'));
  }

  return { medidas, faixaIdh, fatos, liga };
})();
