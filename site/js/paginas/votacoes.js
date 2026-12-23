/* Votações nominais e governismo: lista com filtros e detalhe de cada votação (?id=) */
(function () {
  'use strict';
  const { esc, json, num, pct, data, lParl, lPart, lProp, lVot, tagCasa, VOTOS, fonte } = P;
  const PADRAO = { casa: '', ano: '', ori: '', res: '', q: '' };

  function filtros(v) {
    const f = Object.fromEntries(Object.keys(PADRAO).map(k => [k, P.param(k, PADRAO[k])]));
    const q = P.semAcento(f.q);
    return { f, lista: v.filter(x => (!f.casa || x.casa === f.casa) && (!f.ano || (x.data || '').startsWith(f.ano))
      && (!f.ori || (f.ori === 'com' ? (x.og === 'S' || x.og === 'N') : f.ori === 'sem' ? !(x.og === 'S' || x.og === 'N') : x.og === f.ori))
      && (!f.res || x.res === f.res) && (!q || P.semAcento(`${x.rot} ${x.desc} ${x.ementa}`).includes(q))) };
  }

  function barrasGov(lista, casa) {
    const soma = {};
    lista.filter(x => x.casa === casa && x.pp).forEach(x => Object.entries(x.pp).forEach(([s, [a, n]]) => { const t = soma[s] || (soma[s] = [0, 0]); t[0] += a; t[1] += n; }));
    const minimo = casa === 'camara' ? 50 : 10;
    const ps = Object.entries(soma).filter(([, [, n]]) => n >= minimo).map(([s, [a, n]]) => [s, 100 * a / n, n]).sort((a, b) => b[1] - a[1]);
    if (!ps.length) return '<p class="vazio">Sem votações com orientação do Governo com estes filtros.</p>';
    return ps.map(([s, t, n]) => `<div class="linha-barra" title="${num(n)} votos"><b>${lPart(s)}</b><span class="barra barra--${casa}"><i style="width:${t.toFixed(1)}%"></i></span><span>${pct(t, 0)}</span></div>`).join('')
      + `<p class="nota">Partidos com pelo menos ${minimo} votos nas votações filtradas. Partido de cada parlamentar na data da votação.</p>`;
  }

  async function lista() {
    const el = document.getElementById('vista');
    let d;
    try { d = await json('votacoes.json'); } catch (e) { P.falha(el, e, 'as votações'); return; }
    const anos = [...new Set(d.votacoes.map(v => (v.data || '').slice(0, 4)))].filter(Boolean).sort().reverse();
    el.innerHTML = `<form class="filtros" id="fVot">
        <label class="campo"><span>Casa</span><select class="sel" name="casa"><option value="">Câmara e Senado</option><option value="camara">Câmara</option><option value="senado">Senado</option></select></label>
        <label class="campo"><span>Ano</span><select class="sel" name="ano"><option value="">Todos</option>${anos.map(a => `<option>${a}</option>`).join('')}</select></label>
        <label class="campo"><span>Orientação do Governo</span><select class="sel" name="ori"><option value="">Todas</option><option value="com">Orientou Sim ou Não</option><option value="S">Orientou Sim</option><option value="N">Orientou Não</option><option value="sem">Sem orientação ou liberou</option></select></label>
        <label class="campo"><span>Resultado</span><select class="sel" name="res"><option value="">Todos</option><option>Aprovado</option><option>Rejeitado</option></select></label>
        <label class="campo" style="flex:1 1 220px"><span>Texto</span><input class="inp" name="q" type="search" placeholder="Proposição ou palavra da descrição"></label>
        <button class="lnk" type="button" id="limpa">Limpar filtros</button>
      </form>
      <section class="bloco"><div class="cifras cifras--faixa" id="cif"></div></section>
      <section class="bloco"><div class="bloco__top"><h2>Voto com o governo por partido</h2><span class="contagem">nas votações filtradas</span></div><div class="casas" id="gov"></div><p class="nota">${esc(d.definicao)}</p>${fonte(d.fonte)}</section>
      <section class="bloco"><div class="bloco__top"><h2>Votações</h2></div><div id="tVot"></div>${fonte(d.fonte)}</section>`;
    const form = document.getElementById('fVot');
    Object.keys(PADRAO).forEach(k => { form.elements[k].value = P.param(k, PADRAO[k]); });
    let tab;
    const desenha = () => {
      const { lista: l } = filtros(d.votacoes);
      const com = l.filter(x => x.og === 'S' || x.og === 'N');
      const venceu = com.filter(x => x.gv === true).length, comRes = com.filter(x => x.gv != null).length;
      document.getElementById('cif').innerHTML = `<div class="cifra"><span class="cifra__n">${num(l.length)}</span><span class="cifra__r">votações nominais com os filtros escolhidos</span></div>
        <div class="cifra"><span class="cifra__n">${num(com.length)}</span><span class="cifra__r">com orientação Sim ou Não do Governo</span></div>
        <div class="cifra"><span class="cifra__n">${comRes ? pct(100 * venceu / comRes, 0) : '—'}</span><span class="cifra__r">resultado igual à orientação do Governo (${num(venceu)} de ${num(comRes)} com resultado registrado)</span></div>`;
      const casas = P.param('casa') ? [P.param('casa')] : ['camara', 'senado'];
      document.getElementById('gov').innerHTML = casas.map(c => `<div class="casa casa--${c}"><p class="casa__nome">${c === 'camara' ? 'Câmara dos Deputados' : 'Senado Federal'}</p>${barrasGov(l, c)}</div>`).join('');
      const colunas = [
        { id: 'data', rot: 'Data', cls: 'nw', ordem: 'desc', v: x => x.data + ' ' + (x.hora || ''), html: x => `${data(x.data)}<br>${tagCasa(x.casa)}` },
        { id: 'rot', rot: 'Votação', cls: 'larga', html: x => `${lVot(x.id, x.rot)}${x.prop ? ` <small>· ${lProp(x.prop, 'ficha')}</small>` : ''}<br><small>${esc(x.desc)}</small>` },
        { id: 'res', rot: 'Resultado', v: x => x.res || null },
        { id: 's', rot: 'Sim', cls: 'n', ordem: 'desc' }, { id: 'n', rot: 'Não', cls: 'n', ordem: 'desc' },
        { id: 'og', rot: 'Governo', v: x => x.sec ? 'Secreta' : (VOTOS[x.og] || 'Sem orientação') },
        { id: 'tx', rot: 'Com o governo', cls: 'n', ordem: 'desc', v: x => x.base ? Math.round(1000 * x.al / x.base) / 10 : null, html: x => x.base ? pct(100 * x.al / x.base) : '—' },
      ];
      // na lista do celular o placar tem linha própria: sai do fim da descrição, onde a fonte o repete
      const semPlacar = t => String(t || '').replace(/\s*Sim:\s*\d+;[^.]*Total:\s*\d+\.?\s*$/, '');
      const celular = x => `<div class="blk__l1"><span>${data(x.data)} ${tagCasa(x.casa)}</span>${x.res ? `<b class="blk__dest">${esc(x.res)}</b>` : ''}</div>
        <div class="blk__tit">${lVot(x.id, x.rot)}${x.prop ? ` <small>· ${lProp(x.prop, 'ficha')}</small>` : ''}</div>
        ${semPlacar(x.desc) ? `<div class="blk__txt blk__txt--sec">${esc(semPlacar(x.desc))}</div>` : ''}
        ${P.pares([['Sim', num(x.s)], ['Não', num(x.n)], x.sec ? ['', 'votação secreta'] : VOTOS[x.og] ? ['Governo orientou', esc(VOTOS[x.og])] : ['', 'sem orientação do Governo'], ['Com o governo', x.base ? pct(100 * x.al / x.base) : null]])}`;
      const contagem = n => `${num(n)} ${n === 1 ? 'votação nominal' : 'votações nominais'}`;
      if (tab) tab.redesenhar(l); else tab = P.tabela('#tVot', { linhas: l, colunas, celular, contagem, nomeCsv: 'votacoes_nominais', ordenar: 'data', dir: 'desc', limite: 50, passo: 100 });
    };
    form.oninput = form.onchange = () => { P.params(Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()]))); desenha(); };
    form.onsubmit = ev => ev.preventDefault();
    document.getElementById('limpa').onclick = () => { Object.keys(PADRAO).forEach(k => form.elements[k].value = ''); form.onchange(); };
    desenha();
  }

  async function detalhe(id) {
    const el = document.getElementById('vista');
    let v, idx;
    try { [v, idx] = await Promise.all([json(`votacao/${id}.json`), json('parlamentares.json'), P.glossario()]); } catch (e) { P.falha(el, e, 'esta votação'); return; }
    const pessoas = {};
    idx.parlamentares.forEach(p => { pessoas[p.id] = p; });
    const votos = v.votos.map(([cod, voto, partido, uf]) => { const pid = `${v.casa}-${cod}`; return { pid, nome: (pessoas[pid] || {}).nome || pid, partido, uf, voto }; });
    document.title = `${v.rot} · ${P.CFG.nome}`;
    const og = v.og === 'S' || v.og === 'N';
    let volta = '/congresso/votacoes';
    try { volta = sessionStorage.getItem('painel:votacoes') || volta; } catch (e) { /* sem armazenamento */ }
    // o Plenário em azulejos, um por voto: Sim em branco, Não no tom claro, quem não registrou voto no tom do fundo
    const conta = k => votos.filter(x => k.includes(x.voto)).length, sim = conta('S'), nao = conta('N'), abst = conta('AO'), sem = votos.length - sim - nao - abst;
    const l = v.sec || !votos.length ? null : P.lajes([[sim, 'z0', 'Sim'], [nao, 'z1', 'Não'], [abst, 'z4', 'Abstenção ou obstrução'], [sem, 'z2', 'Não votou']], { linhas: v.casa === 'camara' ? 14 : 6 });
    el.innerHTML = `<div class="praca praca--voto" style="${P.corpo(v.rot)}">
      <div class="praca__alto"><div class="trilha"><a href="/congresso">Congresso</a><a href="${esc(volta)}" id="volta">Votações</a><span>${P.CASAS[v.casa]}, ${data(v.data)}${v.hora ? ' às ' + esc(v.hora) : ''}</span></div><h1>${esc(v.rot)}</h1></div>
      <div class="praca__quem"><div class="praca__txt"><p class="praca__desc">${esc(v.descricao || '')}</p>${v.ementa_prop ? `<p>Ementa: ${esc(v.ementa_prop)}</p>` : ''}
        <div class="praca__acoes">${v.prop ? `<a class="bt" href="/proposicao?id=${encodeURIComponent(v.prop)}">Ficha da proposição</a>` : ''}${v.url ? `<a class="bt" href="${esc(v.url)}" target="_blank" rel="noopener">Página oficial</a>` : ''}</div></div></div>
      <div class="praca__mapa">${l ? `<figure class="bancada"><svg class="lajes" viewBox="0 0 ${l.w} ${l.h}" role="img" aria-label="${num(sim)} votos Sim, ${num(nao)} Não, ${num(abst)} abstenções e obstruções, ${num(sem)} sem voto">${l.svg}</svg>
        <figcaption class="leg-lajes"><span><i class="z0"></i>Sim</span><span><i class="z1"></i>Não</span>${abst ? '<span><i class="z4"></i>Abstenção ou obstrução</span>' : ''}${sem ? '<span><i class="z2"></i>Não votou</span>' : ''}</figcaption></figure>` : ''}</div></div>
      ${P.numeros([[esc(v.res || '—'), `resultado${v.provisoria ? '<small>Registro do dia, ainda sem o arquivo consolidado</small>' : ''}`], [`${num(v.s)} a ${num(v.n)}`, `Sim e Não<small>${num(v.o)} ${v.o === 1 ? 'abstenção ou obstrução' : 'abstenções e obstruções'}</small>`],
        [v.sec ? 'Secreta' : og ? VOTOS[v.og] : 'Sem orientação', 'orientação do Governo'], og && v.base ? [pct(100 * v.al / v.base), `dos votos registrados seguiram o Governo<small>${num(v.al)} de ${num(v.base)}</small>`] : null].filter(Boolean)).replace('class="numeros', 'class="numeros numeros--txt')}
      ${fonte(v.fonte)}
      ${v.orientacoes.length ? `<section class="bloco"><div class="bloco__top"><h2>${P.termo('orientacao', 'Orientação das bancadas')}</h2></div><p class="faixa-rot">${v.orientacoes.map(([b, o]) => `<span><b>${esc(b)}</b> ${esc(o)}</span>`).join('')}</p>${fonte(v.fonte)}</section>` : ''}
      ${v.sec ? '<section class="bloco"><p class="vazio">Votação secreta: a fonte não publica o voto de cada parlamentar.</p></section>' : `
      <section class="bloco"><div class="bloco__top"><h2>Votos por partido</h2></div><div class="colunas colunas--tab"><div id="tPart"></div><div><div class="grafico" id="gPart" role="img" aria-label="Votos por partido"></div></div></div>${fonte(v.fonte)}</section>
      <section class="bloco"><div class="bloco__top"><h2>Voto de cada parlamentar</h2></div>
        <div class="filtros"><label class="campo"><span>Partido</span><select class="sel" id="fPart"><option value="">Todos</option>${Object.keys(v.por_partido).sort().map(s => `<option>${esc(s)}</option>`).join('')}</select></label>
        <label class="campo"><span>Voto</span><select class="sel" id="fVoto"><option value="">Todos</option>${Object.entries(VOTOS).filter(([k]) => votos.some(x => x.voto === k)).map(([k, n]) => `<option value="${k}">${n}</option>`).join('')}</select></label>
        ${og ? '<label class="chk"><input type="checkbox" id="fDiv"> Só quem votou contra a orientação do Governo</label>' : ''}</div>
        <div id="tVotos"></div>${fonte(v.fonte)}</section>`}`;
    const aVolta = document.getElementById('volta');
    aVolta.onclick = ev => {
      let ant = '';
      try { const u = new URL(document.referrer); if (u.origin === location.origin) ant = u.pathname + u.search; } catch (e) { /* sem página anterior */ }
      if (ant === volta && history.length > 1 && !ev.metaKey && !ev.ctrlKey && !ev.shiftKey) { ev.preventDefault(); history.back(); }
    };
    if (v.sec) return;
    const partidos = Object.entries(v.por_partido).map(([s, c]) => ({ s, S: c.S || 0, N: c.N || 0, A: (c.A || 0) + (c.O || 0), X: (c.X || 0) + (c.P || 0), t: Object.values(c).reduce((a, b) => a + b, 0), gp: v.governismo_partidos && v.governismo_partidos[s] }));
    P.tabela('#tPart', {
      linhas: partidos, nomeCsv: `votos_por_partido_${v.id}`, ordenar: 't', dir: 'desc', limite: 40,
      colunas: [{ id: 's', rot: 'Partido', html: x => lPart(x.s) }, { id: 'S', rot: 'Sim', cls: 'n', ordem: 'desc' }, { id: 'N', rot: 'Não', cls: 'n', ordem: 'desc' },
        { id: 'A', rot: 'Abst./obstr.', cls: 'n', ordem: 'desc' }, { id: 'X', rot: 'Ausente ou não votou', cls: 'n', ordem: 'desc' }, { id: 't', rot: 'Total', cls: 'n', ordem: 'desc' },
        { id: 'gp', rot: 'Com o governo', cls: 'n', ordem: 'desc', v: x => x.gp && x.gp[1] ? Math.round(1000 * x.gp[0] / x.gp[1]) / 10 : null, html: x => x.gp && x.gp[1] ? pct(100 * x.gp[0] / x.gp[1]) : '—' }],
    });
    const top = partidos.sort((a, b) => b.t - a.t).slice(0, 16).reverse();
    const g = document.getElementById('gPart');
    const [tSim, , tNao, tAbst] = P.tons(v.casa);  // Sim na cor cheia da Casa; Não e abstenção em tons mais claros
    g.style.height = Math.max(260, top.length * 26 + 60) + 'px';
    P.grafico(g, {
      grid: { left: 112, right: 16, top: 30, bottom: 20 }, legend: { top: 0, left: 0, itemWidth: 12, itemHeight: 10, textStyle: { fontSize: 12 } },
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      xAxis: { type: 'value', axisLabel: { fontSize: 11, color: P.cor('sec') }, splitLine: { lineStyle: { color: P.cor('track') } } },
      yAxis: { type: 'category', data: top.map(x => x.s), axisTick: { show: false }, axisLabel: { fontSize: 12 } },
      series: [['S', 'Sim', tSim], ['N', 'Não', tNao], ['A', 'Abst./obstr.', tAbst], ['X', 'Não votou', P.cor('track')]].map(([k, n, c]) => ({ name: n, type: 'bar', stack: 't', barMaxWidth: 18, itemStyle: { color: c }, data: top.map(x => x[k]) })),
    });
    const tab = P.tabela('#tVotos', {
      linhas: votos, nomeCsv: `votos_${v.id}`, ordenar: 'nome', dir: 'asc', limite: 60, passo: 600,
      colunas: [{ id: 'nome', rot: 'Parlamentar', html: x => lParl(x.pid, x.nome) }, { id: 'partido', rot: 'Partido', html: x => lPart(x.partido) }, { id: 'uf', rot: 'UF' },
        { id: 'voto', rot: 'Voto', bloco: 'dest', v: x => VOTOS[x.voto] || x.voto, html: x => `<b>${esc(VOTOS[x.voto] || x.voto)}</b>` },
        { id: 'com', rot: 'Com o governo', v: x => og && 'SNAO'.includes(x.voto) ? (x.voto === v.og ? 'Sim' : 'Não') : '—', html: x => og && 'SNAO'.includes(x.voto) ? (x.voto === v.og ? 'Sim' : '<span class="diverge">Não</span>') : '—' }],
    });
    const refiltra = () => {
      const p = document.getElementById('fPart').value, vo = document.getElementById('fVoto').value, dv = document.getElementById('fDiv');
      tab.redesenhar(votos.filter(x => (!p || x.partido === p) && (!vo || x.voto === vo) && (!dv || !dv.checked || ('SNAO'.includes(x.voto) && x.voto !== v.og))));
    };
    ['fPart', 'fVoto', 'fDiv'].forEach(i => { const e = document.getElementById(i); if (e) e.onchange = refiltra; });
  }

  document.addEventListener('DOMContentLoaded', () => {
    const id = P.param('id');
    if (id) { document.getElementById('cabLista').remove(); detalhe(id); }
    else {
      lista();
      document.addEventListener('click', ev => { const a = ev.target.closest('a[href*="votacoes?id="]'); if (a) try { sessionStorage.setItem('painel:votacoes', location.pathname + location.search); } catch (e) { /* sem armazenamento */ } });
    }
  });
})();
