/* Leis no Supremo: o que o Tribunal decidiu em cada ano sobre normas federais, as notícias da Advocacia-Geral da União e a lista, julgamento por
   julgamento. As barras do alto filtram a lista; os filtros ficam na URL. A regra de cada palavra está em tratamento/supremo.py. */
(function () {
  'use strict';
  const { esc, json, num, data, lProp, fonte } = P;
  const { fx, q, trilho } = Q;
  const NOVA = 2023, TODOS = 'todos';
  const pl = (n, um, varios) => `${num(n)} ${n === 1 ? um : varios}`;
  const EXTENSO = ['Nenhuma', 'Uma', 'Duas', 'Três', 'Quatro', 'Cinco', 'Seis', 'Sete', 'Oito', 'Nove', 'Dez'];
  const enumera = l => l.length > 1 ? `${l.slice(0, -1).join(', ')} e ${l[l.length - 1]}` : l[0] || '';
  const julgado = j => j.dx ? `antes de ${data(j.d)}` : data(j.d), acoes = l => l.reduce((a, j) => a + j.a.length, 0), nova = x => x.y >= NOVA;

  async function iniciar() {
    const el = document.getElementById('supremo');
    let D;
    try { D = await json('supremo.json'); } catch (e) { P.falha(el, e, 'as decisões do Supremo'); return; }
    if (!D.itens.length) { el.innerHTML = '<p class="vazio">As decisões do Supremo não vieram nesta atualização. Veja a <a href="/dados">saúde dos dados</a>.</p>'; return; }
    const I = D.itens.map((j, i) => ({ ...j, id: i })), anos = [...new Set(I.map(j => j.d.slice(0, 4)))].sort().reverse(), RESULT = Object.entries(D.resultados), EF = D.efeitos;
    const PADRAO = { ano: anos[0], resultado: '', feita: '', q: '' }, op = (v, t) => `<option value="${esc(v)}">${esc(t == null ? v : t)}</option>`;
    el.innerHTML = `<div class="fch"><div id="resumo"></div>
      ${fx(q('i', 'Uma a uma', '', `<form class="filtros" id="f">
        <label class="campo"><span>Ano</span><select class="sel" name="ano">${anos.map(a => op(a)).join('')}${op(TODOS, 'Todos')}</select></label>
        <label class="campo"><span>Resultado</span><select class="sel" name="resultado"><option value="">Todos</option>${RESULT.filter(([k]) => I.some(j => j.r === k)).map(([k, t]) => op(k, t)).join('')}</select></label>
        <label class="campo"><span>Norma feita</span><select class="sel" name="feita"><option value="">Em qualquer ano</option>${op('nova', `Desde ${NOVA}`)}</select></label>
        <label class="campo campo--larga"><span>Texto</span><input class="inp" name="q" type="search" placeholder="Lei, assunto ou número da ação"></label>
        <button class="lnk" type="button" id="limpa">Limpar filtros</button></form><div id="t"></div>`))}</div>
      ${fonte(D.fonte, 'A nota de cada decisão é do registro do Senado')}
      <p class="nota">A base não traz ações declaratórias de constitucionalidade, liminares de um só ministro nem o que ainda vai a julgamento. <a href="/sobre#supremo">Como a lista é feita</a></p>
      <p class="nota">Também no painel: <a href="/congresso/prazos?aba=supremo">os prazos que o Supremo deu ao Congresso</a> e <a href="/governo?aba=indicacoes#supremo">as cadeiras do Tribunal</a>.</p>`;
    const form = document.getElementById('f'), resumo = document.getElementById('resumo'), ler = () => Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()]));
    Object.keys(PADRAO).forEach(k => { form.elements[k].value = P.param(k, PADRAO[k]); });
    if (!form.elements.ano.value) form.elements.ano.value = PADRAO.ano;   // ano que a base não tem
    const conta = P.filtros(form);
    let tab;

    // ---------- a lista: uma linha por julgamento; as outras normas julgadas junto abrem embaixo ----------
    const texto = x => P.semAcento(`${x.n} ${x.u || ''} ${x.o || ''} ${x.k ? P.rotProp(x.k) : ''} ${x.e.map(([e, t]) => `${EF[e]} ${t}`).join(' ')}`);
    const normas = I.map(j => j.n.map(texto)), numeros = I.map(j => P.semAcento(j.a.map(([a]) => `${a} ${a.replace(/\./g, '')}`).join(' ')));
    const norma = x => `<b>${esc(x.n)}</b>${x.u ? `<span class="sub">${esc(x.u)}</span>` : ''}${x.k ? `<span class="sub">${lProp(x.k)}</span>` : ''}`;
    const efeitos = x => x.e.map(([e, t]) => `<div class="efe">${esc(EF[e])}<span class="sub">${esc(t)}</span></div>`).join('');
    const nota = x => x.o ? `<details class="mais"><summary>Nota do registro</summary><p class="sub">${esc(x.o)}</p></details>` : '';
    const links = j => enumera(j.a.map(([a, u]) => `<a class="ext nw" href="${esc(u)}" target="_blank" rel="noopener">${esc(a)}</a>`));
    const op1 = {
      ordenar: 'd', dir: 'desc', limite: 15, passo: 50, noCelular: [8, 24], filhas: l => l.mais, nomeFilhas: k => pl(k, 'norma julgada junto', 'normas julgadas junto'), vazio: 'Nenhuma decisão com estes filtros.',
      colunas: [
        { id: 'n', rot: 'Norma', cls: 'larga', v: l => l.x.n, html: (l, abre) => norma(l.x) + (abre ? `<span class="sub">${abre}</span>` : ''), filha: l => norma(l.x) },
        { id: 'e', rot: 'O que se decidiu', cls: 'larga', v: l => EF[l.x.e[0][0]], html: l => efeitos(l.x) + nota(l.x), filha: l => efeitos(l.x) + nota(l.x) },
        { id: 'd', rot: 'Julgado em', cls: 'nw', ordem: 'desc', v: l => l.j.d, html: l => l.j.dx ? `<span title="A data do julgamento no registro do Senado está errada">Antes de ${data(l.j.d)}</span>` : data(l.j.d), filha: () => '' },
        { id: 'a', rot: 'Ação', v: l => l.j.a[0][0], html: l => links(l.j), filha: () => '' },
        { id: 'p', rot: 'Saiu no Diário Oficial', cls: 'nw', ordem: 'desc', v: l => l.j.p || null, html: l => l.j.p ? data(l.j.p) : '—', filha: () => '' }],
      celular: (l, abre) => `<div class="blk__l1"><span>${P.maiuscula(julgado(l.j))}</span><span>${links(l.j)}</span></div><div class="blk__tit">${esc(l.x.n)}</div>${l.x.u ? `<div class="blk__txt blk__txt--sec">${esc(l.x.u)}</div>` : ''}
        ${efeitos(l.x)}${P.pares([['Projeto', l.x.k && lProp(l.x.k)], ['No Diário Oficial em', l.j.p && data(l.j.p)]])}${nota(l.x)}${abre}`,
      celularFilha: l => `<div class="blk__txt"><b>${esc(l.x.n)}</b></div>${l.x.u ? `<div class="blk__txt blk__txt--sec">${esc(l.x.u)}</div>` : ''}${efeitos(l.x)}${P.pares([['Projeto', l.x.k && lProp(l.x.k)]])}${nota(l.x)}`,
      csvLinhas: ls => ls.flatMap(l => [l, ...l.mais]),
      csvColunas: [['Norma', l => l.x.n], ['Nome de uso ou ementa', l => l.x.u], ['Projeto de origem', l => l.x.k && P.rotProp(l.x.k)], ['Resultado do julgamento', l => D.resultados[l.j.r]], ['O que se decidiu sobre a norma', l => l.x.e.map(([e, t]) => `${EF[e]}: ${t}`).join('; ')],
        ['Nota do registro do Senado', l => l.x.o], ['Julgado em', l => l.j.dx ? '' : l.j.d], ['Diário Oficial', l => l.j.p], ['Ação', l => l.j.a.map(a => a[0]).join('; ')], ['Texto da decisão', l => l.j.a.map(a => a[1]).join('; ')]].map(([rot, v], i) => ({ id: `c${i}`, rot, v })),
    };

    const desenha = () => {
      const f = ler(), txt = P.semAcento(f.q), doAno = I.filter(j => f.ano === TODOS || j.d.startsWith(f.ano)), naLista = [];
      const passa = (j, k) => (!f.feita || nova(j.n[k])) && (!txt || normas[j.id][k].includes(txt) || numeros[j.id].includes(txt));
      doAno.filter(j => !f.resultado || j.r === f.resultado).forEach(j => {
        const sim = j.n.map((x, k) => k).filter(k => passa(j, k));
        if (!sim.length) return;
        const ordem = [...sim, ...j.n.map((x, k) => k).filter(k => !sim.includes(k))];   // a norma que o filtro achou vai à frente das julgadas junto
        naLista.push({ id: j.id, j, x: j.n[ordem[0]], mais: ordem.slice(1).map(k => ({ j, x: j.n[k] })) });
      });
      // ---------- o quadro do ano conta ações, e não julgamentos: uma decisão pode encerrar várias ----------
      const total = acoes(doAno), de = doAno.filter(j => j.n.some(nova)), novas = acoes(de), por = RESULT.map(([k, t]) => [k, t, acoes(doAno.filter(j => j.r === k))]).filter(x => x[2]).sort((a, b) => (a[0] === 'outro') - (b[0] === 'outro') || b[2] - a[2]), mx = Math.max(1, ...por.map(x => x[2]));
      const nov = !novas ? '' : `<button type="button" class="lnk" data-feita="nova" aria-pressed="${f.feita === 'nova'}">${novas <= 10 ? EXTENSO[novas] : num(novas)} ${novas === 1 ? 'trata' : 'delas tratam'} de normas feitas desde ${NOVA}</button>.`;
      resumo.innerHTML = fx(q(D.noticias.length ? '' : 'i', `${f.ano === TODOS ? `Desde ${anos[anos.length - 1]}` : `Em ${f.ano}`}, o Supremo julgou ${pl(total, 'ação', 'ações')} sobre normas federais`, nov,
        `<ol class="bh bh--lado">${por.map(([k, t, n]) => `<li><button type="button" class="pp" data-resultado="${k}" aria-pressed="${f.resultado === k}"><span>${esc(t)}</span><b>${num(n)}</b>${trilho(n, mx)}</button></li>`).join('')}</ol>`),
      D.noticias.length ? q('', 'Notícias oficiais', 'Da Advocacia-Geral da União, sobre ações no Supremo', Q.noticias(D.noticias, 'mch--um')) : '');
      const n = acoes(naLista.map(l => l.j));
      op1.contagem = k => `${pl(k, 'julgamento', 'julgamentos')}${n > k ? `, que ${k === 1 ? 'reúne' : 'reúnem'} ${num(n)} ações` : ''}`;
      op1.nomeCsv = `leis_no_supremo_${f.ano}`;
      if (tab) tab.redesenhar(naLista); else { op1.linhas = naLista; tab = P.tabela('#t', op1); }
    };
    const muda = () => { const f = ler(); if (f.ano === PADRAO.ano) f.ano = ''; P.params(f); conta(); desenha(); };
    form.oninput = form.onchange = muda;
    form.onsubmit = ev => ev.preventDefault();
    resumo.addEventListener('click', ev => {
      const b = ev.target.closest('[data-resultado],[data-feita]');
      if (!b) return;
      const campo = 'resultado' in b.dataset ? 'resultado' : 'feita', v = b.dataset[campo];
      form.elements[campo].value = b.getAttribute('aria-pressed') === 'true' ? '' : v;
      muda();
      const novo = resumo.querySelector(`[data-${campo}="${v}"]`), t = document.getElementById('t');
      if (novo) novo.focus({ preventScroll: true });
      if (t.getBoundingClientRect().top > window.innerHeight - 160) t.closest('.q').scrollIntoView({ block: 'start' });   // a lista começa abaixo dos quadros
    });
    document.getElementById('limpa').onclick = () => { Object.keys(PADRAO).forEach(k => { form.elements[k].value = PADRAO[k]; }); muda(); };
    desenha();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
