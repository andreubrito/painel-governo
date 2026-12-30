/* Prazos do Congresso em cinco partes: medidas provisórias em vigor, projetos à espera de sanção ou veto, vetos à espera do Congresso, os outros
   prazos e os que o Supremo deu para fazer uma lei. Cada parte termina na tabela inteira. O filtro por tema vale para as quatro primeiras. */
(function () {
  'use strict';
  const { esc, json, num, data, lProp, fonte } = P;
  const { fx, q, bh, cols, toque, tq, leg2 } = Q;
  const ABAS = ['mpv', 'sancao', 'vetos', 'outros', 'supremo'];
  const dia = d => data(d).slice(0, 5);
  const mais = (d, n) => { const x = new Date(d + 'T12:00:00'); x.setDate(x.getDate() + n); return x.toISOString().slice(0, 10); };
  const semanaDe = d => mais(d, -((new Date(d + 'T12:00:00').getDay() + 6) % 7));
  const pl = (n, um, varios) => `${num(n)} ${n === 1 ? um : varios}`;
  const PARTES = { mpv: 'mpvs', sancao: 'sancao', vetos: 'vetos', outros: 'outros' };
  let tudo, d;   // o que veio do arquivo e o que passa no filtro por tema
  const vazio = t => `<p class="vazio">${t}${P.param('tema') ? ' com este tema' : ''}.</p>${rodape()}`;

  // na tabela a coluna se chama "Faltam"; na lista do celular o texto vai sozinho, por isso com o verbo
  function dias(n, comVerbo) {
    if (n == null) return '—';
    const cls = n <= 3 ? 'ruim' : n <= 10 ? 'atencao' : '';
    const txt = n < 0 ? `venceu há ${pl(-n, 'dia', 'dias')}` : n === 0 ? 'vence hoje' : n === 1 ? (comVerbo ? 'falta 1 dia' : '1 dia') : (comVerbo ? `faltam ${n} dias` : `${n} dias`);
    return `<b class="${cls}">${txt}</b>`;
  }
  // texto da fonte em maiúsculas, para o meio de uma frase: "AGUARDANDO LEITURA" → "aguardando leitura"
  const emFrase = s => { const t = P.frase(s || ''); return /^[A-ZÀ-Ý][a-zà-ÿ]/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t; };
  const ofic = u => u ? `<a href="${esc(u)}" target="_blank" rel="noopener" class="ext">página oficial</a>` : '';
  const conta = (l, f) => Object.entries(l.reduce((a, x) => { const k = f(x); a[k] = (a[k] || 0) + 1; return a; }, {})).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'pt-BR'));
  // o nome (ou o assunto) e, embaixo, do que trata: o resumo ou, sem ele, a ementa oficial, com esse rótulo
  let RES = {};
  const titulo = (forte, chave, ementa) => `${forte ? `<b>${esc(forte)}</b>` : ''}<span class="sub">${P.doQueTrata(RES, chave, ementa)}</span>`;
  const emBloco = (forte, chave, ementa) => `${forte ? `<div class="blk__tit">${esc(forte)}</div>` : ''}<div class="blk__txt blk__txt--sec">${P.doQueTrata(RES, chave, ementa)}</div>`;
  const rodape = () => { const r = (d.recesso || []).map(([a, b]) => `${data(a)} a ${data(b)}`).join('; '); return fonte(d.fonte, 'prazos calculados pelo Congresso Nacional' + (r ? `, que descontam o recesso de ${r}` : '')); };

  // ---------- medidas provisórias ----------
  function mpv(el) {
    // a que passou da data final sem que o Congresso a tenha tirado da lista fica na tabela, mas não conta como em vigor
    const l = d.mpvs, vig = l.filter(m => m.dias == null || m.dias >= 0), venc = l.length - vig.length;
    const prim = vig.find(m => m.dias != null), logo = vig.filter(m => m.dias != null && m.dias <= 15).length, pro = vig.filter(m => m.prorrogada).length;
    if (!l.length) { el.innerHTML = vazio('Nenhuma medida provisória em tramitação'); return; }
    const sem = [];
    if (prim) for (let s = semanaDe(prim.prazo_fim); s <= vig.reduce((a, m) => m.prazo_fim > a ? m.prazo_fim : a, ''); s = mais(s, 7)) sem.push([s, vig.filter(m => m.prazo_fim >= s && m.prazo_fim <= mais(s, 6))]);
    const passos = conta(vig, m => m.situacao || 'Sem registro'), mx = Math.max(120, ...l.map(m => m.dias || 0));
    el.innerHTML = `<div class="fch">${fx(
      q('g', `${pl(vig.length, 'medida provisória em vigor', 'medidas provisórias em vigor')}`, (prim ? `A primeira a perder a validade é a ${lProp(prim.chave)}, em ${data(prim.prazo_fim)}. ${logo ? `${pl(logo, 'vence', 'vencem')} em até 15 dias. ` : ''}${pro ? `${pl(pro, 'já foi prorrogada', 'já foram prorrogadas')}.` : ''}` : '') + (venc ? ` ${venc === 1 ? 'Uma outra passou da data final e ainda está' : `Outras ${num(venc)} passaram da data final e ainda estão`} na lista do Congresso.` : ''),
        !sem.length ? '' : `<p class="rot">Quantas vencem em cada semana, se o Congresso não votar</p>${cols(sem.map(([s, m]) => [dia(s), m.length, m.length, `${dia(s)} a ${dia(mais(s, 6))}: ${m.length ? m.map(x => P.rotProp(x.chave)).join(', ') : 'nenhuma'}`]), 120, { c: 'cols--data', topo: num, alt: `Medidas provisórias que vencem por semana, de ${data(sem[0][0])} em diante: ${sem.map(([s, m]) => `${dia(s)}, ${m.length}`).join('; ')}` })}`),
      q('p', 'Em que passo cada uma está', 'Última situação registrada pelo Congresso', bh(passos.map(([s, k]) => [P.situacaoHtml('congresso', s), num(k), k, null, '']), Math.max(1, ...passos.map(x => x[1])))))}
      ${fx(q('i', 'Todas, da que vence primeiro', '', '<div id="t"></div>'))}</div>${rodape()}`;
    P.tabela('#t', {
      linhas: l, nomeCsv: 'medidas_provisorias', ordenar: 'prazo_fim', dir: 'asc', limite: 100, contagem: n => pl(n, 'medida provisória', 'medidas provisórias'),
      celular: m => `<div class="blk__l1"><span>${lProp(m.chave)}</span><span class="blk__dest">${dias(m.dias, true)}</span></div>
        ${emBloco(m.apelido, m.chave, m.ementa)}
        ${P.pares([['Vence em', m.prazo_fim && data(m.prazo_fim)], ['', m.prorrogada && 'já prorrogada'], ['', m.situacao && esc(emFrase(m.situacao))], ['Editada em', m.apresentacao && data(m.apresentacao)]])}`,
      colunas: [{ id: 'chave', rot: 'MP', cls: 'nw', v: m => P.rotProp(m.chave), html: m => lProp(m.chave) },
        { id: 'ementa', rot: 'Do que trata', cls: 'larga', html: m => titulo(m.apelido, m.chave, m.ementa), csv: m => m.ementa },
        { id: 'situacao', rot: 'Situação', html: m => `${P.situacaoHtml('congresso', m.situacao || '')}<br><small>desde ${data(m.data_situacao)}, ${ofic(m.url)}</small>`, v: m => P.frase(m.situacao || '') || null },
        { id: 'apresentacao', rot: 'Edição', cls: 'nw', html: m => data(m.apresentacao) },
        { id: 'prazo_fim', rot: 'Vence em', cls: 'nw', html: m => `${data(m.prazo_fim)}${m.prorrogada ? '<br><small>já prorrogada</small>' : ''}` },
        { id: 'dias', rot: 'Faltam', cls: 'n col-barra', html: m => `${dias(m.dias)}${Q.trilho(m.dias || 0, mx, null, m.dias <= 15 ? 'v' : '')}`, csv: m => m.dias }],
      csvColunas: [{ id: 'chave', rot: 'MP', v: m => P.rotProp(m.chave) }, { id: 'apelido', rot: 'Assunto' }, { id: 'ementa', rot: 'Ementa' }, { id: 'situacao', rot: 'Situação', v: m => P.frase(m.situacao || '') || null }, { id: 'data_situacao', rot: 'Desde' },
        { id: 'apresentacao', rot: 'Edição' }, { id: 'prazo_fim', rot: 'Prazo final' }, { id: 'dias', rot: 'Dias que faltam' }, { id: 'prorrogada', rot: 'Prorrogada', v: m => m.prorrogada ? 'Sim' : 'Não' }, { id: 'url', rot: 'Página oficial' }],
    });
  }

  // ---------- sanção ou veto: um dia por coluna, e a coluna filtra a tabela ----------
  function sancao(el) {
    const l = d.sancao, ab = l.filter(x => !x.resolvido), res = l.length - ab.length;
    if (!l.length) { el.innerHTML = vazio('Nenhum projeto à espera de sanção ou veto'); return; }
    const datas = [...new Set(l.map(x => x.fim.slice(0, 10)))].sort(), sigla = x => String(x.identificacao || '').split(' ')[0] || 'Outro', tipos = conta(l, sigla);
    el.innerHTML = `<div class="fch">${fx(
      q('g', `${pl(ab.length, 'projeto à espera', 'projetos à espera')} de sanção ou veto`, 'Depois de aprovado, o projeto vai ao Presidente, que tem 15 dias úteis para decidir (art. 66, § 1º, da Constituição). A coluna filtra a lista.',
        `<div id="porDia"></div>${res ? `<p class="nota">${res === 1 ? 'Um projeto já teve desfecho e fica' : `${num(res)} projetos já tiveram desfecho e ficam`} na lista até a data final, sem contagem de dias.</p>` : ''}`),
      q('p', 'Por tipo de projeto', '', tq([['Tipo'], ['Projetos', 1], ['Do Executivo', 1]], tipos.map(([t, k]) => [P.termo(t.toLowerCase(), t), num(k), num(l.filter(x => sigla(x) === t && x.exec).length)]))))}
      ${fx(q('i', 'Todos, do que vence primeiro', '', '<div id="t"></div>'))}</div>${rodape()}`;
    const tab = P.tabela('#t', {
      linhas: l, nomeCsv: 'prazos_sancao', ordenar: 'fim', dir: 'asc', limite: 20, contagem: n => pl(n, 'projeto', 'projetos'),
      colunas: [{ id: 'identificacao', rot: 'Projeto', cls: 'nw', html: x => (x.chave ? lProp(x.chave, x.identificacao) : esc(x.identificacao || '—')) + (x.exec ? '<br><small>do Executivo</small>' : '') },
        { id: 'ementa', rot: 'Do que trata', cls: 'larga', html: x => titulo(x.apelido, x.chave, x.ementa), csv: x => x.ementa },
        { id: 'inicio', rot: 'Recebido em', cls: 'nw', html: x => data(x.inicio) }, { id: 'fim', rot: 'Vence em', cls: 'nw', html: x => data(x.fim) },
        { id: 'dias', rot: 'Faltam', cls: 'n', v: x => x.resolvido ? null : x.dias, html: x => x.resolvido ? `<small>${esc(P.frase(x.situacao || 'já resolvido'))}</small>` : dias(x.dias), bloco: 'dest', htmlBloco: x => x.resolvido ? 'já resolvido' : dias(x.dias, true) },
        { id: 'url', rot: 'Fonte', semOrdem: true, semCsv: true, html: x => ofic(x.url) }],
      csvColunas: [{ id: 'identificacao', rot: 'Projeto' }, { id: 'apelido', rot: 'Nome curto' }, { id: 'ementa', rot: 'Ementa' }, { id: 'exec', rot: 'Do Executivo', v: x => x.exec ? 'Sim' : 'Não' }, { id: 'inicio', rot: 'Recebido em' }, { id: 'fim', rot: 'Prazo final' }, { id: 'dias', rot: 'Dias que faltam', v: x => x.resolvido ? null : x.dias }, { id: 'situacao', rot: 'Situação', v: x => P.frase(x.situacao || '') || null }, { id: 'url', rot: 'Página oficial' }],
    });
    let sel = P.param('fim', ''); if (!datas.includes(sel)) sel = '';
    const cx = document.getElementById('porDia');
    const desenha = () => {
      cx.innerHTML = toque(datas.map(f => { const v = l.filter(x => x.fim.slice(0, 10) === f), ex = v.filter(x => x.exec).length; return { a: `type="button" data-fim="${f}" aria-pressed="${f === sel}"`, t: v.length, p: v.length, rot: `${P.diaSemana(f).slice(0, 3)}, ${dia(f)}`, sub: dias(v[0].dias, true).replace(/<\/?b[^>]*>/g, ''), dica: `${data(f)}: ${pl(v.length, 'projeto', 'projetos')}${ex ? `, ${num(ex)} do Executivo` : ''}` }; }), 'Projetos por data final', 'button');
      P.params({ fim: sel });
      tab.redesenhar(sel ? l.filter(x => x.fim.slice(0, 10) === sel) : l);
    };
    cx.onclick = ev => { const b = ev.target.closest('[data-fim]'); if (!b) return; sel = sel === b.dataset.fim ? '' : b.dataset.fim; desenha(); cx.querySelector(`[data-fim="${b.dataset.fim}"]`).focus({ preventScroll: true }); };
    desenha();
  }

  // ---------- vetos ----------
  function vetos(el) {
    const l = d.vetos, tr = l.filter(v => v.sobrestando), anos = [...new Set(l.map(v => v.ano))].sort();
    if (!l.length) { el.innerHTML = vazio('Nenhum veto à espera do Congresso'); return; }
    const antigo = l.reduce((a, v) => v.recebimento < a.recebimento ? v : a);
    el.innerHTML = `<div class="fch">${fx(
      q('g', `${pl(l.length, 'veto à espera', 'vetos à espera')} do Congresso`, `${pl(tr.length, 'já passou', 'já passaram')} dos 30 dias e ${tr.length === 1 ? 'tranca' : 'trancam'} a pauta das sessões conjuntas (${P.termo('sobrestamento', 'sobrestamento')}). O mais antigo chegou em ${data(antigo.recebimento)}: ${esc(antigo.assunto || P.rotProp(antigo.chave))}.`,
        `<p class="rot">Vetos pendentes, pelo ano em que chegaram ao Congresso</p>${cols(anos.map(a => { const v = l.filter(x => x.ano === a), t = v.filter(x => x.sobrestando).length; return [a, v.length, t, `${a}: ${pl(v.length, 'veto', 'vetos')}, ${num(t)} ${t === 1 ? 'tranca' : 'trancam'} a pauta`]; }), 130, { topo: num, alt: `Vetos pendentes por ano: ${anos.map(a => `${a}, ${l.filter(x => x.ano === a).length}`).join('; ')}` })}${leg2([['', 'Trancam a pauta'], ['l', 'Ainda no prazo de 30 dias']])}`),
      q('p', 'Totais e parciais', 'No veto parcial, o Congresso decide cada trecho vetado', tq([['Chegou em'], ['Totais', 1], ['Parciais', 1], ['Trechos vetados', 1]], [...anos.slice().reverse(), ''].map(a => { const v = a ? l.filter(x => x.ano === a) : l; return [a || '<b>Todos</b>', num(v.filter(x => x.total).length), num(v.filter(x => !x.total).length), num(v.reduce((s, x) => s + (x.dispositivos || 0), 0))]; }))))}
      ${fx(q('i', 'Todos, do mais novo ao mais antigo', '', '<div id="t"></div>'))}</div>${rodape()}`;
    P.tabela('#t', {
      linhas: l, nomeCsv: 'vetos', ordenar: 'recebimento', dir: 'desc', limite: 20, contagem: n => pl(n, 'veto', 'vetos'),
      celular: v => `<div class="blk__l1"><span><a href="${esc(v.url)}" target="_blank" rel="noopener">${esc(P.rotProp(v.chave))}</a></span><span>${v.total ? 'Total' : 'Parcial'}</span></div>${emBloco(v.assunto, v.materia_vetada, v.ementa)}
        ${P.pares([['Projeto', v.materia_vetada && lProp(v.materia_vetada)], ['', v.exec && 'do Executivo'], ['Recebido em', data(v.recebimento)], [v.sobrestando ? 'Tranca a pauta desde' : 'Tranca a pauta em', data(v.sobrestamento)], ['', v.dispositivos ? pl(v.dispositivos, 'trecho vetado', 'trechos vetados') : null]])}`,
      colunas: [{ id: 'chave', rot: 'Veto', cls: 'nw', v: v => `${v.ano}-${String(v.numero).padStart(4, '0')}`, html: v => `<a href="${esc(v.url)}" target="_blank" rel="noopener">${esc(P.rotProp(v.chave))}</a>` },
        { id: 'assunto', rot: 'Assunto', cls: 'larga', html: v => titulo(v.assunto, v.materia_vetada, v.ementa) },
        { id: 'total', rot: 'Tipo', v: v => v.total ? 'Total' : 'Parcial', html: v => (v.total ? 'Total' : 'Parcial') + (v.dispositivos ? `<br><small class="nw">${pl(v.dispositivos, 'trecho', 'trechos')}</small>` : '') },
        { id: 'materia_vetada', rot: 'Projeto vetado', cls: 'nw', html: v => v.materia_vetada ? lProp(v.materia_vetada) + (v.exec ? '<br><small>do Executivo</small>' : '') : '—' },
        { id: 'recebimento', rot: 'Recebido em', cls: 'nw', html: v => data(v.recebimento) },
        { id: 'sobrestamento', rot: 'Tranca a pauta', cls: 'nw', html: v => `<span class="${v.sobrestando ? '' : 'sec'}">${v.sobrestando ? 'desde' : 'a partir de'} ${data(v.sobrestamento)}</span>` }],
      csvColunas: [{ id: 'chave', rot: 'Veto', v: v => P.rotProp(v.chave) }, { id: 'assunto', rot: 'Assunto' }, { id: 'ementa', rot: 'Ementa' }, { id: 'total', rot: 'Tipo', v: v => v.total ? 'Total' : 'Parcial' }, { id: 'dispositivos', rot: 'Trechos vetados' }, { id: 'materia_vetada', rot: 'Projeto vetado', v: v => v.materia_vetada && P.rotProp(v.materia_vetada) },
        { id: 'exec', rot: 'Do Executivo', v: v => v.exec ? 'Sim' : 'Não' }, { id: 'recebimento', rot: 'Recebido em' }, { id: 'sobrestamento', rot: 'Tranca a pauta em' }, { id: 'sobrestando', rot: 'Trancando a pauta', v: v => v.sobrestando ? 'Sim' : 'Não' }, { id: 'url', rot: 'Página oficial' }],
    });
  }

  // ---------- outros prazos ----------
  const EXPLICA = { 'Edição de Decreto Legislativo (60 dias)': 'Quando a medida provisória perde a validade, o Congresso tem 60 dias para dizer, por decreto legislativo, como ficam os atos feitos enquanto ela valeu. Sem o decreto, eles seguem as regras da própria medida (art. 62, § 11, da Constituição).' };
  function outros(el) {
    const l = d.outros, tipos = conta(l, x => x.tipo);
    if (!l.length) { el.innerHTML = vazio('Nenhum outro prazo correndo'); return; }
    el.innerHTML = `<div class="fch">${fx(q('i', `${pl(l.length, 'outro prazo correndo', 'outros prazos correndo')}`, 'Prazos regimentais que o Congresso acompanha além dos três anteriores.',
      `${bh(tipos.map(([t, k]) => [`${esc(t)}${EXPLICA[t] ? `<span class="sub">${EXPLICA[t]}</span>` : ''}`, num(k), k, null, '']), tipos[0][1])}`))}
      ${fx(q('i', 'Todos, do que vence primeiro', '', `<form class="filtros"><label class="campo campo--larga"><span>Tipo de prazo</span><select class="sel" id="ftipo"><option value="">Todos</option>${tipos.map(([t]) => `<option>${esc(t)}</option>`).join('')}</select></label></form><div id="t"></div>`))}</div>${rodape()}`;
    const tab = P.tabela('#t', {
      linhas: l, nomeCsv: 'outros_prazos', ordenar: 'fim', dir: 'asc', limite: 20, contagem: n => pl(n, 'prazo', 'prazos'),
      colunas: [{ id: 'identificacao', rot: 'Matéria', cls: 'nw', html: x => x.chave ? lProp(x.chave, x.identificacao) : (x.url ? `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.identificacao || 'matéria')}</a>` : esc(x.identificacao || '—')) },
        { id: 'tipo', rot: 'Prazo', cls: 'larga', html: x => titulo(x.tipo, x.chave, x.ementa) },
        { id: 'inicio', rot: 'Início', cls: 'nw', html: x => data(x.inicio) }, { id: 'fim', rot: 'Vence em', cls: 'nw', html: x => data(x.fim) },
        { id: 'dias', rot: 'Faltam', cls: 'n', html: x => dias(x.dias), bloco: 'dest', htmlBloco: x => dias(x.dias, true) }, { id: 'fundamento', rot: 'Regra', v: x => x.fundamento || null }],
      csvColunas: [{ id: 'identificacao', rot: 'Matéria' }, { id: 'tipo', rot: 'Prazo' }, { id: 'ementa', rot: 'Ementa' }, { id: 'inicio', rot: 'Início' }, { id: 'fim', rot: 'Fim' }, { id: 'dias', rot: 'Dias que faltam' }, { id: 'fundamento', rot: 'Regra' }, { id: 'url', rot: 'Página oficial' }],
    });
    const sel = document.getElementById('ftipo');
    sel.value = P.param('tipo', '');
    const filtra = () => { P.params({ tipo: sel.value }); tab.redesenhar(l.filter(x => !sel.value || x.tipo === sel.value)); };
    sel.onchange = filtra;
    if (sel.value) filtra();
  }

  // ---------- prazos do Supremo: a lei que falta, até quando e o que o Congresso fez ----------
  const MESES = 'janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro'.split(' '), FIM = { corre: 'Ainda corre', passou: 'Prazo terminado', lei: 'Virou lei' };
  const ate = f => f.length > 7 ? data(f) : `${MESES[+f.slice(5) - 1]} de ${f.slice(0, 4)}`;
  function supremo(el) {
    const l = tudo.supremo, k = s => l.filter(x => x.st === s).length, frases = [[k('corre'), 'ainda corre', 'ainda correm'], [k('passou'), 'terminou', 'terminaram'], [k('lei'), 'já virou lei', 'já viraram lei']].filter(x => x[0]).map(([n, um, v]) => pl(n, um, v));
    const acao = x => `<a class="ext" href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.a)}</a>`, credito = f => f ? `<a class="ext" href="${esc(f.url)}" target="_blank" rel="noopener">${esc(f.nome)}, ${data(f.data)}</a>` : '';
    const projeto = p => `${p.k ? lProp(p.k, p.n) : p.url ? `<a class="ext" href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.n)}</a>` : esc(p.n)}${p.sit ? `<span class="sub">${esc(P.frase(p.sit))}${p.d ? `, ${data(p.d)}` : ''}</span>` : ''}`;
    const lei = x => `<b>${esc(x.lei.n)}</b><span class="sub">de ${data(x.lei.d)}${x.lei.k ? `, do ${lProp(x.lei.k)}` : ''}</span>`;
    const feito = x => [x.lei && lei(x), ...(x.pr_no || []).map(projeto), x.nota && `<span class="sub">${esc(x.nota)}.</span>`, x.fonte && `<span class="sub">${credito(x.fonte)}</span>`].filter(Boolean).map(t => `<div class="efe">${t}</div>`).join('') || '<span class="nada">Nenhum projeto acompanhado</span>';
    const emTexto = x => [x.lei && `${x.lei.n}, de ${data(x.lei.d)}`, ...(x.pr_no || []).map(p => `${p.n}${p.sit ? `: ${P.frase(p.sit)}` : ''}`), x.nota].filter(Boolean).join('; ');
    el.innerHTML = `<div class="fch">${fx(q('i', `${pl(l.length, 'prazo que o Supremo deu', 'prazos que o Supremo deu')} ao Congresso`, `O Supremo decidiu que falta uma lei que a Constituição manda fazer, ou que uma lei precisa ser refeita, e marcou prazo. ${P.maiuscula(frases.length > 1 ? `${frases.slice(0, -1).join(', ')} e ${frases[frases.length - 1]}` : frases[0])}.`, '<div id="t"></div>'))}</div>
      ${fonte(tudo.supremo_fonte, `assuntos, prazos e projetos conferidos em ${data(tudo.supremo_em)}`)}
      <p class="nota">Quando o prazo é em meses ou dias e a fonte não diz em que dia ele começou, o painel conta do julgamento e mostra só o mês em que termina. <a href="/sobre#supremo">Como a lista é feita</a> &nbsp; <a href="/congresso/supremo">Leis no Supremo</a></p>`;
    P.tabela('#t', {
      linhas: l, nomeCsv: 'prazos_do_supremo', rotOrdem: 'os que correm primeiro', limite: 50, contagem: n => pl(n, 'prazo', 'prazos'),
      celular: x => `<div class="blk__l1"><span>${acao(x)}</span><span class="blk__dest">${FIM[x.st]}</span></div><div class="blk__tit">${esc(x.s)}</div>
        ${P.pares([['Prazo', x.pr], ['Fonte do prazo', x.fpr && credito(x.fpr)], [x.st === 'corre' ? 'Termina em' : 'Terminava em', ate(x.fim)], ['Julgado em', data(x.d)], ['Onde', x.onde && esc(x.onde)]])}<div class="blk__txt">${feito(x)}</div>`,
      colunas: [{ id: 's', rot: 'Assunto', cls: 'larga', v: x => x.s, html: x => `<b>${esc(x.s)}</b><span class="sub">${esc(x.onde || '')}</span><span class="sub">${acao(x)}, julgada em ${data(x.d)}</span>` },
        { id: 'fim', rot: 'Prazo', cls: 'nw', v: x => x.fim, html: x => `${x.pr ? `${x.pr}<span class="sub">até ${ate(x.fim)}</span>` : `até ${ate(x.fim)}`}${x.fpr ? `<span class="sub">${credito(x.fpr)}</span>` : ''}` },
        { id: 'st', rot: 'Como está', cls: 'nw', v: x => FIM[x.st], html: x => FIM[x.st] },
        { id: 'pr', rot: 'No Congresso', cls: 'larga', semOrdem: true, html: feito }],
      csvColunas: [['Assunto', x => x.s], ['Onde', x => x.onde], ['Ação', x => x.a], ['Julgado em', x => x.d], ['Prazo dado', x => x.pr || `até ${data(x.fim)}`], ['Termina em', x => x.fim], ['Como está', x => FIM[x.st]], ['No Congresso', emTexto], ['Texto da decisão', x => x.url]].map(([rot, v], i) => ({ id: `c${i}`, rot, v })),
    });
  }

  const DESENHO = { mpv, sancao, vetos, outros, supremo };
  const botoes = () => document.querySelectorAll('.segs [data-aba]');
  function desenha(aba) {
    botoes().forEach(b => b.setAttribute('aria-pressed', b.dataset.aba === aba));
    document.getElementById('tema').closest('.campo').hidden = aba === 'supremo';   // são poucos, e de assuntos sem tema na fonte
    DESENHO[aba](document.getElementById('prazos'));
  }
  // o número de cada botão acompanha o tema
  function filtra() {
    const t = P.param('tema', '');
    d = { ...tudo };
    Object.values(PARTES).forEach(k => { d[k] = tudo[k].filter(x => Q.noTema(x, t)); });
    botoes().forEach(b => { b.querySelector('small').textContent = num((b.dataset.aba === 'supremo' ? tudo.supremo || [] : d[PARTES[b.dataset.aba]]).length); });
  }
  document.addEventListener('DOMContentLoaded', async () => {
    try { [tudo, RES] = await Promise.all([json('prazos.json'), P.resumosDe('hoje'), P.glossario()]); } catch (e) { P.falha('#prazos', e, 'os prazos'); return; }
    [[tudo.mpvs, 'prazo_fim'], [tudo.sancao, 'fim'], [tudo.outros, 'fim']].forEach(([l, k]) => l.forEach(x => { x.dias = P.faltam(x[k]); }));
    const sel = document.getElementById('tema'), temSupremo = (tudo.supremo || []).length > 0;   // sem a fonte, a parte não aparece
    document.querySelector('.segs [data-aba="supremo"]').hidden = !temSupremo;
    let aba = P.param('aba', '');
    botoes().forEach(b => { b.onclick = () => { aba = b.dataset.aba; P.params({ aba, tipo: '', fim: '' }); desenha(aba); }; });
    sel.innerHTML = Q.opTemas(tudo.temas, 1);
    sel.value = P.param('tema', '');
    sel.onchange = () => { P.params({ tema: sel.value, tipo: '', fim: '' }); filtra(); desenha(aba); };
    filtra();
    // sem aba no endereço, abre a do prazo mais próximo entre os dois que mudam a lei ao vencer: a medida provisória perde a validade,
    // e o projeto sem resposta do presidente vira lei
    const falta = l => Math.min(...l.filter(x => !x.resolvido).map(x => x.dias).filter(k => k != null && k >= 0));
    if (!ABAS.includes(aba) || (aba === 'supremo' && !temSupremo)) aba = falta(d.sancao) <= falta(d.mpvs) && d.sancao.length ? 'sancao' : 'mpv';
    desenha(aba);
  });
})();
