/* Peças comuns das fichas da cidade e do estado (window.T): emendas uma a uma, repasses, urnas, rankings, programas e requisitos do CAUC.
   Emenda paga já está dentro dos repasses: os dois números nunca são somados. */
window.T = (function () {
  'use strict';
  const { esc, data } = P, { fontes, mesAno } = F;
  const { n, R, Rx, pc, part, plural, soma, MES, fx, q } = Q;
  const CAPITAIS_BR = '5300108', NORONHA = '2605459';
  const UF_DO_CODIGO = { 11: 'RO', 12: 'AC', 13: 'AM', 14: 'RR', 15: 'PA', 16: 'AP', 17: 'TO', 21: 'MA', 22: 'PI', 23: 'CE', 24: 'RN', 25: 'PB', 26: 'PE', 27: 'AL', 28: 'SE', 29: 'BA', 31: 'MG', 32: 'ES', 33: 'RJ', 35: 'SP', 41: 'PR', 42: 'SC', 43: 'RS', 50: 'MS', 51: 'MT', 52: 'GO', 53: 'DF' };
  const linhaObj = (campos, l) => Object.fromEntries(campos.map((c, i) => [c, l[i]]));
  const csvVal = k => x => P.reaisCsv(typeof k === 'function' ? k(x) : x[k]);
  // "novembro e dezembro de 2026": meses que o Portal ainda não fechou
  const incompletos = ref => { const ms = ref.rep.incompletos || []; return !ms.length ? '' : `${P.maiuscula(ms.map((m, i) => i < ms.length - 1 && Math.floor(m / 100) === Math.floor(ms[i + 1] / 100) ? F.MES[m % 100 - 1] : mesAno(m)).join(' e '))} ${ms.length > 1 ? 'estão incompletos' : 'está incompleto'} na fonte.`; };

  // estorno ou devolução maior que o repasse: a página diz o que é o número com sinal de menos (j = o ano que as tabelas mostram)
  const negativo = (j, ...rs) => rs.some(r => r && (r.meses.some(x => x[0] + x[1] < 0) || r.blocos.some(([, vs]) => vs[j] < 0) || r.acoes.some(([, , vs]) => vs[j] < 0))) ? ' Valor negativo é estorno ou devolução maior que o pago no período, como está na fonte.' : '';

  // quem está na prefeitura, em uma linha: "Fulano, PSD"
  const governa = m => m.id === NORONHA ? 'Distrito do estado, sem prefeito' : m.id === CAPITAIS_BR ? 'Governo do Distrito Federal' : m.pref ? `${esc(m.pref)}${m.part ? `, ${esc(part(m.part))}` : ''}` : 'Prefeito a confirmar';

  // ---------- quem governa ----------
  // "2026-10-14" → "14/10/2026"; "2026-10" → "10/2026"
  const quando = d => !d ? '' : d.length >= 10 ? data(d) : d.split('-').reverse().join('/');
  const SEM_PREFEITO = { [CAPITAIS_BR]: 'Brasília não elege prefeito nem vereadores: o Distrito Federal elege governador e deputados distritais.', [NORONHA]: 'Fernando de Noronha é distrito estadual de Pernambuco e não elege prefeito nem vereadores.' };
  // "eleito", "eleita" ou, sem o gênero declarado ao TSE, "eleito(a)"
  const gen = (mulher, m, f) => mulher === true ? f : mulher === false ? m : `${m}(a)`;

  // quem governa: [rótulo, nome, partido, frase]. A frase diz como chegou ao cargo; sem confirmação, quem foi eleito
  function quemGoverna(m) {
    const c = m.no_cargo, p = m.prefeito || {};
    if (m.id === CAPITAIS_BR) return ['Governo do Distrito Federal', 'Brasília', null, `Brasília não elege prefeito. Os números do governo estão na ${P.lEst('DF', 'página do Distrito Federal')}.`];
    if (m.id === NORONHA) return ['Distrito estadual', 'Fernando de Noronha', null, `Não elege prefeito: é administrado pelo governo de ${P.lEst('PE', 'Pernambuco')}.`];
    const titular = p.nome ? `${esc(p.urna || p.nome)} (${esc(part(p.partido))})` : '', el = gen(p.mulher, 'eleito', 'eleita'), El = P.maiuscula(el);
    if (!c) return p.nome ? [`${gen(p.mulher, 'Prefeito', 'Prefeita')} ${el} em ${p.data.slice(0, 4)}`, p.urna || p.nome, p.partido, 'É o resultado da eleição: falta conferir quem está no cargo hoje.'] : ['Prefeitura', 'Sem informação', null, 'O arquivo do TSE não traz prefeito eleito neste município.'];
    if (c.situacao === 'a_confirmar') return ['Prefeitura', 'A confirmar', null, `${p.nome ? `${El} em ${data(p.data)}: ${titular}. ` : ''}Ainda não há fonte que confirme quem está no cargo hoje.`];
    const pref = gen(c.mulher, 'Prefeito', 'Prefeita'), desde = c.desde ? ` em ${quando(c.desde)}` : '';
    const como = {
      eleito: () => `${gen(c.mulher, 'Eleito', 'Eleita')} em ${data(p.data || '2024-10-06')}.`,
      suplementar: () => `${gen(c.mulher, 'Eleito', 'Eleita')} em eleição suplementar${p.suplementar ? `, em ${data(p.data)}` : ''}.`,
      vice: () => `Vice ${gen(c.mulher, 'eleito', 'eleita')} em ${(p.data || '2024').slice(0, 4)}, assumiu${desde}${titular ? ` no lugar de ${titular}` : ''}.`,
      vice_exercicio: () => `Vice no exercício do cargo${c.desde ? ` desde ${quando(c.desde)}` : ''}${titular ? `, com o afastamento de ${titular}` : ''}.`,
      interino: () => `No cargo de forma interina${c.desde ? ` desde ${quando(c.desde)}` : ''}${titular ? `. ${El} em ${data(p.data)}: ${titular}` : ''}.`,
      outro: () => `Assumiu${desde || ' depois da eleição'}${titular ? `. ${El} em ${data(p.data)}: ${titular}` : ''}.`,
    }[c.situacao];
    const rotulo = c.situacao === 'interino' ? `${pref} ${gen(c.mulher, 'interino', 'interina')}` : c.situacao === 'vice_exercicio' ? `${pref} em exercício` : pref;
    return [rotulo, c.nome, c.partido, `${como ? como() : ''}${c.conferido_em ? ` Conferido em ${quando(c.conferido_em)}.` : ''}`];
  }
  // quem tem um mandato hoje e quem o assume depois, numa lista de { nome, desde, ate }
  const noMandato = l => { const hoje = P.hojeISO(); l = l || []; return [l.find(x => (!x.desde || x.desde <= hoje) && (!x.ate || hoje <= x.ate)), l.find(x => x.desde > hoje)]; };
  // quem governa o estado: o nome confirmado com fonte (atual), quando há, e quem venceu a eleição de 2026, com o turno
  const POSSE = '2027-01-06';   // Emenda Constitucional 111/2021: governador eleito toma posse em 6 de janeiro
  function governador(e) {
    const v = e.v26 || {}, urna = [v.governador2, v.governador1].find(b => b && b.c.some(x => x[4])), eleito = urna && urna.c.find(x => x[4]), turno = urna === v.governador2 ? 2 : 1, hoje = P.hojeISO();
    const a = (e.autoridades || {}).governo, atual = a && (!a.ate || hoje <= a.ate) ? a : null;
    return { eleito, urna, turno, atual, mesmo: !!(atual && eleito && P.semAcento(atual.nome) === P.semAcento(eleito[0])), empossado: hoje >= POSSE, posse: POSSE };
  }

  // ---------- emendas ----------
  const TIPO = { d: ['Deputados', 'Individual, de deputado', 'Emendas de deputados'], s: ['Senadores', 'Individual, de senador', 'Emendas de senadores'], b: ['Bancada', 'Da bancada estadual', 'Emendas da bancada estadual'], c: ['Comissões', 'De comissão', 'Emendas de comissão'], r: ['Relator-geral', 'Do relator-geral', 'Emendas do relator-geral'] };
  // as linhas dos recortes guardam só números de ordem: aqui viram objetos com os nomes por extenso
  function emendas(linhas, nomes) {
    const d0 = Date.parse(nomes.dia_zero + 'T00:00:00Z');
    return linhas.map(x => {
      const a = nomes.autores[x[3]], ac = nomes.acoes[x[1]];
      return { cod: String(x[0]), ano: +String(x[0]).slice(0, 4), acao: ac[0], oficial: ac[1], area: nomes.areas[x[2]], autor: a[0], pid: a[1], tipo: a[2], part: a[3], uf: a[4], emp: x[4], pago: x[5], falta: Math.max(0, x[4] - x[5]), dia: x[6] == null ? '' : new Date(d0 + x[6] * 864e5).toISOString().slice(0, 10), dest: x[7], cidades: x[8], ibge: x[9] };
    });
  }
  const porAno = (l, anos) => anos.map(a => { const y = l.filter(x => x.ano === a), e = soma(y, 'emp'), p = soma(y, 'pago'); return ["'" + String(a).slice(2), e, p, `<b>${a}</b><br>${R(e)} empenhados<br>${R(p)} pagos`]; });
  const grupos = (l, k, f) => { const o = {}; l.forEach(x => { const c = k(x), a = o[c] || (o[c] = { n: c, emp: 0, pago: 0, x }); a.emp += x.emp; a.pago += x.pago; }); return Object.values(o).sort((a, b) => b.emp - a.emp).map(f); };
  const quem = x => `${Q.lPar(x.pid, x.autor)}`;
  const pessoa = x => `<span class="pes">${'ds'.includes(x.tipo) ? Q.av(Q.fotoPar(x.pid), x.autor) : ''}<span>${quem(x)}`;
  const notaEm = ref => `Portal da Transparência (CGU), notas de empenho até ${data(ref.em.ate)}, emendas dos orçamentos de ${ref.em.anos[0]} a ${ref.em.anos[ref.em.anos.length - 1]}. O arquivo não desconta empenho anulado: antes de citar um valor em aberto, confirme no Transferegov.`;
  const barraPaga = x => `<span class="tr"><i class="e" style="width:100%"></i><i style="width:${x.emp > 0 ? (100 * Math.min(1, x.pago / x.emp)).toFixed(1) : 100}%"></i></span>`;

  /* as cidades com os maiores valores, no total ou por habitante. l = { t: [[ibge, nome, valor, parte paga?]], h: o mesmo, já na ordem
     por habitante, s: [soma de todas, quantas têm, por habitante na do meio] }; pop = habitantes de cada cidade; m = a medida:
     f e fh = como se escreve o total e o valor por habitante, por = para quantos habitantes, rot = o nome do botão, juntas e meio =
     a frase embaixo de cada lista */
  const DINHEIRO = { f: v => R(v, 1), fh: Q.inteiro, por: 1, rot: 'Por habitante', juntas: (p, k) => `Juntas, ficaram com ${p} do que foi para ${k} cidades.`, meio: v => `Na cidade do meio, foram ${v} por habitante.` };
  function cidadesMais(l, pop, m = DINHEIRO, k = 15) {
    const linhas = (x, hab) => x.slice(0, k).map(a => { const d = hab ? (pop[a[0]] || 1) / m.por : 1; return [Q.lMun(a[0], a[1]), hab ? m.fh(a[2] / d) : m.f(a[2]), a[2] / d, a[3] == null ? null : a[3] / d]; });
    const s = l.s, juntas = soma(l.t.slice(0, k), 2), nota = o => !s || s[1] <= l.t.length ? '' : `<p class="sub" style="margin-top:12px">${o === 'total' ? m.juntas(`<b>${pc(100 * juntas / s[0], 0)}</b>`, n(s[1])) : m.meio(`<b>${m.fh(s[2])}</b>`)}</p>`;
    return !l.h || !l.h.length ? Q.fila(linhas(l.t)) : Q.troca('cidades', [['total', 'Total'], ['habitante', m.rot]], o => Q.fila(linhas(o === 'total' ? l.t : l.h, o !== 'total')) + nota(o), 'total', 'Como somar o valor de cada cidade');
  }

  /* A tela das emendas, igual na cidade e no estado: um botão por tipo de autor, os gráficos e a lista.
     o = { l: emendas, ref, estado: há cidade em cada linha, cidades e hab: { tipo: [[ibge, nome, emp, pago]] }, soma: { tipo: o resumo delas }, popDe: habitantes por
     cidade, pop: habitantes do lugar, par: o mesmo por habitante na cidade do meio entre as parecidas, por tipo de autor, quais: com
     quem a cidade se compara, csv: nome do arquivo, quadro(classe, tipo, título, cidades): quem desenha as cidades que mais receberam, na
     página do estado, que as troca pelas regiões do IBGE } */
  const DESTINO = { m: 'Prefeitura e fundos municipais', e: 'Governo do estado', o: 'Entidades sem fins lucrativos', f: 'Gasto direto do governo federal' };
  const ORD = { v: ['Valor', (a, b) => b.emp - a.emp], f: ['Falta pagar', (a, b) => b.falta - a.falta], r: ['Mais recente', (a, b) => b.dia.localeCompare(a.dia)], t: ['Tipo de autor', (a, b) => 'dsbcr'.indexOf(a.tipo) - 'dsbcr'.indexOf(b.tipo) || b.emp - a.emp] };
  function abaEmendas(o) {
    if (!o.l.length) return Q.fx(Q.q('i', 'Emendas', '', `<p class="sub">Nenhum empenho de emenda dos orçamentos de ${o.ref.em.anos[0]} a ${o.ref.em.anos[o.ref.em.anos.length - 1]}${o.estado ? ' para o estado' : ' com aplicação neste município'}. Emenda sem cidade definida aparece só na página do estado.</p>${fontes(o.ref, ['empenhos'])}`));
    return Q.fx(Q.q('i', 'Emendas por tipo de autor', 'Escolha um tipo para ver só as emendas dele. Colunas por ano do orçamento, na mesma escala.', '<div id="emTipos" style="margin-top:20px"></div>')) + '<div id="emLista"></div>';
  }
  function ligaEmendas(o) {
    const cx = document.getElementById('emTipos');
    if (!cx) return;
    const tipos = Object.keys(TIPO).filter(k => o.l.some(x => x.tipo === k)), anos = o.ref.em.anos;
    const st = { t: tipos.includes(P.param('tipo')) ? P.param('tipo') : '*', o: ORD[P.param('ordem')] ? P.param('ordem') : 'v' };
    const mx = Math.max(...porAno(o.l, anos).map(x => x[1]));
    const falta = l => o.estado ? Math.max(0, soma(l, 'emp') - soma(l, 'pago')) : soma(l, 'falta');
    const bt = (k, t, l) => `<button type="button" data-tipo="${k}" aria-pressed="${st.t === k}"><span>${t}</span><strong>${R(soma(l, 'emp'), soma(l, 'emp') >= 1e9 ? 2 : 1)}</strong><span class="sub">${plural(l.length, 'emenda', 'emendas')}</span>${Q.cols(porAno(l, anos), 92, { mx })}</button>`;
    const pintaTipos = () => { cx.innerHTML = `<div class="tipos" role="group" aria-label="Tipo de autor">${bt('*', 'Todas', o.l)}${tipos.map(k => bt(k, TIPO[k][0], o.l.filter(x => x.tipo === k))).join('')}</div>${Q.leg2(Q.EMP_PAGO)}`; };
    function lista() {
      const l = o.l.filter(x => st.t === '*' || x.tipo === st.t), t = st.t === '*' ? 'Todas as emendas' : TIPO[st.t][2], ord = st.t !== '*' && st.o === 't' ? 'v' : st.o;
      // cada área com o empenhado, a parte paga e as colunas de cada ano
      const areas = k => { const g = grupos(l, x => x.area, a => a).slice(0, k), topo = Math.max(...g.map(a => a.emp), 1); return Q.tq([['Área'], [`${anos[0]} a ${anos[anos.length - 1]}`, 1], ['Empenhado', 1]], g.map(a => [`${esc(a.n)}${Q.trilho(a.emp, topo, a.pago)}`, Q.mini(anos.map(y => soma(l.filter(x => x.area === a.n && x.ano === y), 'emp')), R, anos, -1), R(a.emp, 1)]), 'tq--a'); };
      const autores = k => `<div class="autx">${Q.bh(grupos(l, x => x.autor, a => [`${pessoa(a.x)} <span class="nada">${a.x.part ? esc(part(a.x.part)) : ''}</span></span></span>`, R(a.emp, 1), a.emp, a.pago]).slice(0, k))}</div>`;
      const acoes = k => Q.bh(grupos(l, x => x.acao, a => [esc(a.n), R(a.emp, 1), a.emp, a.pago]).slice(0, k));
      const cid = o.estado && (o.cidades || {})[st.t] || [], so = st.t === 'b';
      const recebeu = () => Q.bh(grupos(l, x => x.dest, a => [DESTINO[a.n] || esc(a.n), R(a.emp, 1), a.emp, a.pago]));
      // por habitante, cada tipo de autor ao lado da cidade do meio entre as parecidas
      const parecidas = () => { const p = o.par || {}, x = Object.keys(TIPO).map(k => [TIPO[k][0], soma(o.l.filter(y => y.tipo === k), 'emp') / o.pop, p[k]]).filter(y => y[1] > 0 || y[2] > 0); return x.length && o.pop ? Q.q('', 'Por habitante, ao lado das parecidas', `Todas as emendas de ${anos[0]} a ${anos[anos.length - 1]}. O risco marca ${o.quais}.`, H.comRisco(x.map(y => [y[0], `${Q.inteiro(y[1])}${y[2] == null ? '' : `<span class="nada">, a do meio ${Q.inteiro(y[2])}</span>`}`, y[1], y[2]]))) : ''; };
      const alto = o.estado ? Q.fx(Q.q(so ? '' : 't', 'Por área', t, areas(9)), so ? '' : Q.q('t', 'Quem mandou', t, autores(9)), cid.length ? (o.quadro || ((c, _, sub, cidades) => Q.q(c, 'Cidades que mais receberam', sub, cidades())))(so ? '' : 't', st.t, t, () => cidadesMais({ t: cid, h: (o.hab || {})[st.t], s: (o.soma || {})[st.t] }, o.popDe)) : '')
        : Q.fx(Q.q('', 'Por área', t, areas(7)), Q.q('', so ? 'O que a bancada priorizou' : 'Quem mandou', t, so ? acoes(7) : autores(7)))
          + Q.fx(Q.q('', 'Quem recebeu', t, recebeu()), st.t === '*' ? parecidas() : so ? '' : Q.q('', 'Para quê', t, acoes(6)));
      const cada = {}, todas = l.slice().sort(ORD[ord][1]), vis = todas.filter(x => !o.estado || ord !== 't' || (cada[x.tipo] = (cada[x.tipo] || 0) + 1) <= 10);
      const lugar = x => o.estado ? (x.cidades > 1 ? `, ${n(x.cidades)} cidades` : x.ibge ? `, ${esc(o.nomeDe[x.ibge] || '')}` : ', sem cidade definida') : x.dest === 'm' ? '' : ', para outra entidade na cidade';
      const lin = x => `<tr><td>${esc(o.estado ? x.area : x.acao)}<span class="sub"><a class="liga" href="${F.portalEmenda(x.cod)}" target="_blank" rel="noopener" title="Abrir a emenda ${x.cod} no Portal da Transparência">${x.ano}</a>${ord === 'r' && x.dia ? `, empenho de ${data(x.dia)}` : ''}${lugar(x)}</span></td><td>${pessoa(x)}<span class="sub">${TIPO[x.tipo][1]}</span></span></span></td><td class="n so-desk">${R(x.emp)}</td><td class="n">${x.falta > 1000 ? R(x.falta) : '<span class="nada">Paga</span>'}<span class="sub so-cel">${x.falta > 1000 ? 'por pagar, de ' : ''}${R(x.emp)}</span>${barraPaga(x)}</td></tr>`;
      const corpo = k => { let ant = ''; return `<table class="tq emt"><thead><tr><th scope="col">Emenda</th><th scope="col">Autor</th><th scope="col" class="n so-desk">Empenhado</th><th scope="col" class="n">Falta pagar</th></tr></thead><tbody>${vis.slice(0, k).map(x => { let h = ''; if (ord === 't' && x.tipo !== ant) { ant = x.tipo; const z = l.filter(y => y.tipo === ant); h = `<tr class="grupo"><td colspan="2">${TIPO[ant][0]}, ${plural(z.length, 'emenda', 'emendas')}</td><td class="n so-desk">${R(soma(z, 'emp'), 1)}</td><td class="n so-desk">${R(falta(z), 1)}</td></tr>`; } return h + lin(x); }).join('')}</tbody></table>`; };
      const csv = Q.csv(`emendas_${o.csv}`, [['Código da emenda', x => x.cod], ['Ano', x => x.ano], ['Autor', x => x.autor], ['Tipo de autor', x => TIPO[x.tipo][1]], ['Partido atual', x => x.part || ''], ['Área', x => x.area], ['Ação do orçamento', x => x.oficial], ...(o.estado ? [['Cidades', x => x.cidades || ''], ['Município', x => x.ibge ? o.nomeDe[x.ibge] : '']] : [['Para a prefeitura', x => x.dest === 'm' ? 'sim' : 'não']]), ['Último empenho', x => x.dia ? data(x.dia) : ''], ['Empenhado', csvVal('emp')], ['Pago', csvVal('pago')], ['Falta pagar', csvVal('falta')]], todas);
      const mostra = ord === 't' ? vis.length : 12;
      document.getElementById('emLista').innerHTML = alto + Q.fx(Q.q('i', `${t}, uma a uma`, `${plural(l.length, 'emenda', 'emendas')}, ${R(soma(l, 'emp'), 1)} empenhados e ${falta(l) > 0 ? R(falta(l), 1) : 'nada'} por pagar.`, `<div class="ord" role="group" aria-label="Ordenar por"><span>Ordenar por</span>${Object.keys(ORD).filter(k => st.t === '*' || k !== 't').map(k => `<button type="button" data-ord="${k}" aria-pressed="${ord === k}">${ORD[k][0]}</button>`).join('')}</div>${Q.abre(vis.length, mostra, corpo, { passo: vis.length > 150 ? 50 : 0, rotulo: vis.length > 150 ? 'Mostrar mais 50' : `Mostrar as ${vis.length}`, pe: csv })}${o.estado && ord === 't' ? '<p class="fonte">As dez maiores de cada tipo. Para ver todas, escolha um tipo no alto da página.</p>' : ''}<p class="fonte">${notaEm(o.ref)}</p>`));
    }
    const url = () => P.params({ tipo: st.t === '*' ? '' : st.t, ordem: st.o === 'v' ? '' : st.o });
    cx.addEventListener('click', ev => { const b = ev.target.closest('[data-tipo]'); if (!b) return; st.t = b.dataset.tipo; if (st.t !== '*' && st.o === 't') st.o = 'v'; url(); pintaTipos(); cx.querySelector(`[data-tipo="${st.t}"]`).focus({ preventScroll: true }); lista(); });
    document.getElementById('emLista').addEventListener('click', ev => { const b = ev.target.closest('[data-ord]'); if (!b) return; st.o = b.dataset.ord; url(); lista(); document.querySelector(`#emLista [data-ord="${st.o}"]`).focus({ preventScroll: true }); });
    pintaTipos(); lista();
  }

  // ---------- repasses ----------
  // meses = [[parte escura, parte clara]]
  function meses(l, ref, h, rot, leg) {
    const inc = new Set(ref.rep.incompletos), ms = ref.rep.meses;
    return `${Q.cols(l.map((x, i) => ['', x[0] + x[1], x[0], `<b>${MES[ms[i] % 100 - 1]}. de ${Math.floor(ms[i] / 100)}</b><br>${R(x[0])} ${rot[0]}<br>${R(x[1])} ${rot[1]}${inc.has(ms[i]) ? '<br>Mês incompleto' : ''}`, inc.has(ms[i]) ? 'par' : '']), h, { c: 'mm', rot: 0, alt: `Repasses por mês, de ${mesAno(ms[0])} a ${mesAno(ms[ms.length - 1])}` })}${Q.eixoAnos(ref.rep.anos.map(a => [a, ms.filter(m => Math.floor(m / 100) === a).length]))}${Q.leg2(leg)}`;
  }
  const nomeBloco = (ref, k) => ref.rep.blocos[k] || k;
  const curto = t => t.replace('Fundo de Participação dos Municípios (FPM)', 'Fundo de Participação (FPM)').replace('Fundo de Participação dos Estados (FPE)', 'Fundo de Participação (FPE)');
  const nomeRepasse = (ref, k) => curto(nomeBloco(ref, k));
  // os maiores grupos do ano cheio e o resto somado
  function deOnde(r, ref, j, k = 4) {
    const l = r.blocos.map(b => [curto(nomeBloco(ref, b[0])), b[1][j]]).filter(b => b[1] > 0).sort((a, b) => b[1] - a[1]), t = r.total[j], g = l.length > k + 1 ? l.slice(0, k) : l, o = t - soma(g, 1);
    return Q.bh([...g, ...(l.length > g.length ? [['Outros', o]] : [])].map(b => [esc(b[0]), `${R(b[1])}${b[1] > 0 ? `<span class="nada">, ${pc(100 * b[1] / t, 0)}</span>` : ''}`, b[1], null]), t);
  }
  function porTipo(r, ref, j, nomeCsv) {
    const l = r.blocos.slice().sort((a, b) => b[1][j] - a[1][j]), anos = ref.rep.anos;
    return Q.tq([['Repasse'], [`${anos[0]} a ${anos[anos.length - 1]}`, 1], [String(anos[j]), 1], ['Mudança', 1]], l.map(b => [esc(nomeBloco(ref, b[0])), Q.mini(b[1], R, anos), R(b[1][j]), Q.mudou(b[1][j - 1], b[1][j], anos[j - 1])]), 'mud')
      + `<div class="pe">${Q.csv(`repasses_${nomeCsv}`, [['Repasse', x => nomeBloco(ref, x[0])], ...anos.map((a, i) => [String(a), csvVal(x => x[1][i])])], l)}</div>`;
  }
  function porAcao(r, ref, j, nomeCsv, nomes) {
    const l = r.acoes.slice().sort((a, b) => b[2][j] - a[2][j]), anos = ref.rep.anos, nome = x => typeof x[0] === 'number' ? nomes.rep[x[0]] : x[0];
    return Q.abre(l.length, 10, k => Q.tq([['Programa'], [`${anos[0]} a ${anos[anos.length - 1]}`, 1], [String(anos[j]), 1]], l.slice(0, k).map(a => [esc(nome(a)), Q.mini(a[2], R, anos), R(a[2][j])]), 'mud'), { rotulo: `Mostrar os ${l.length}`, pe: Q.csv(`repasses_por_programa_${nomeCsv}`, [['Programa', nome], ['Grupo', x => nomeBloco(ref, x[1])], ...anos.map((a, i) => [String(a), csvVal(x => x[2][i])])], l) })
      + (r.n_acoes > l.length ? `<p class="fonte">${n(l.length)} maiores de ${n(r.n_acoes)} programas.</p>` : '');
  }

  // cada tipo de repasse por habitante, ao lado da cidade do meio entre as parecidas (par = R$ por habitante, por bloco)
  function porHabitante(r, ref, j, pop, par, k = 6) {
    const l = r.blocos.map(b => [curto(nomeBloco(ref, b[0])), Math.max(0, b[1][j]) / pop, (par || {})[b[0]]]).filter(x => x[1] > 0 || x[2] > 0).sort((a, b) => Math.max(b[1], b[2] || 0) - Math.max(a[1], a[2] || 0)).slice(0, k);
    return H.comRisco(l.map(x => [esc(x[0]), `${Q.inteiro(x[1])}${x[2] == null ? '' : `<span class="nada">, a do meio ${Q.inteiro(x[2])}</span>`}`, x[1], x[2]]));
  }
  // o ano corrente, até o último mês que a fonte já fechou, contra os mesmos meses do ano anterior; nada em janeiro e depois de dezembro
  function anoCorrente(ref, ...rs) {
    const ms = ref.rep.meses, inc = new Set(ref.rep.incompletos), ano = Math.floor(ms[ms.length - 1] / 100), k = ms.filter(m => Math.floor(m / 100) === ano && !inc.has(m)).length;
    if (!k || k === 12) return null;
    const conta = a => rs.filter(Boolean).reduce((t, r) => { ms.forEach((m, i) => { if (Math.floor(m / 100) === a && m % 100 <= k && r.meses[i]) { t[0] += r.meses[i][0]; t[1] += r.meses[i][1]; } }); return t; }, [0, 0]);
    return { ano, mes: F.MES[k - 1], agora: conta(ano), antes: conta(ano - 1) };
  }
  function quadroAno(ref, c, ...rs) {
    const x = anoCorrente(ref, ...rs);
    if (!x) return '';
    const a = tot2(x.agora), b = tot2(x.antes), dif = b > 0 ? 100 * (a / b - 1) : 0;
    const topo = Math.max(...x.agora, ...x.antes, 1), par = i => Q.bh([[String(x.ano), R(x.agora[i]), x.agora[i], null], [String(x.ano - 1), R(x.antes[i]), x.antes[i], null, 'e']], topo);
    return Q.q(c, `${x.ano} até ${x.mes}: <b>${R(a)}</b>`, b > 0 ? `${Math.abs(dif) < .5 ? 'O mesmo que' : `${n(Math.abs(dif), Math.abs(dif) < 10 ? 1 : 0)}% a ${dif > 0 ? 'mais' : 'menos'} que`} nos mesmos meses de ${x.ano - 1}, sem descontar a inflação` : '',
      `<div class="${c === 'i' ? 'lado' : 'pilha'}"><div><h3 class="h3--1">Repartição de impostos, royalties e Fundeb</h3>${par(0)}</div><div><h3>Saúde, educação, assistência e convênios</h3>${par(1)}</div></div>`);
  }
  const tot2 = x => x[0] + x[1];

  // ---------- urnas e rankings de 2026 ----------
  // os turnos que a urna do lugar tem; com dois, um botão troca de um para o outro, e abre no segundo (?presidente=1, ?governador=1)
  const turnos = (v, cargo) => ['1', '2'].filter(t => v[cargo + t]);
  const porTurno = (v, cargo, corpo) => { const l = turnos(v, cargo); return l.length > 1 ? Q.troca(cargo, l.map(t => [t, `${t}º turno`]), corpo, '2', 'Turno da eleição') : l.length ? corpo(l[0]) : ''; };
  const notaTurno = (v, cargo) => turnos(v, cargo).length === 1 ? '. Decidido no 1º turno.' : '';
  // o candidato que o painel acompanha em todos os lugares (comp.pres.cands[0]): percentual dele na urna v, em cada turno
  const pcPres = (v, comp, t = comp.pres.turno) => { const w = v['presidente' + t], c = w && w.c.find(x => x[0] === comp.pres.cands[0][0]); return w ? 100 * (c ? c[2] : 0) / w.total : null; };
  const nomePres = comp => `${esc(comp.pres.cands[0][0])}`;
  // votos dele no lugar, no estado e no país. lugares(t) = [[nome, percentual, é o da página?]]
  function presidente(v, comp, lugares) {
    const k = comp.pres.cands[0];
    return porTurno(v, 'presidente', t => {
      const w = v['presidente' + t], o = w.c.filter(c => c[0] !== k[0]), diz = c => `${esc(c[0])} (${esc(part(c[1]))})`;
      return `<ol class="bh">${lugares(t).filter(x => x[1] != null).map(x => `<li${x[2] ? ' class="eu"' : ''}><span>${esc(x[0])}</span><span>${pc(x[1])}</span>${Q.trilho(x[1], 100)}</li>`).join('')}</ol>${!o.length ? '' : `<p class="sub" style="margin-top:8px">${w.n === 2 ? `O restante foi para ${diz(o[0])}.` : `${o[0][2] > (w.c.find(c => c[0] === k[0]) || [0, 0, 0])[2] ? 'Na frente' : 'Em seguida'}, ${diz(o[0])}, com ${pc(100 * o[0][2] / w.total)}.`}</p>`}`;
    });
  }
  // do 1º ao 2º turno, em cada lugar: o ponto claro é o primeiro, o cheio é o segundo
  function doisTurnos(comp, lugares) {
    const a = lugares('1'), b = lugares('2'), l = a.map((x, i) => [x[0], x[1], b[i][1], x[2]]).filter(x => x[1] != null && x[2] != null);
    if (!l.length) return '';
    // a conta é entre os números como estão escritos, para bater com o que se lê
    const uma = v => Math.round(v * 10) / 10, muda = (x, y) => { const d = uma(y) - uma(x); return `${d < -.04 ? '−' : '+'}${n(Math.abs(d), 1)}`; };
    return Q.linhasDePontos(['', '1º turno', '2º turno', 'Mudança'], l.map(x => [x[3] ? `<b>${esc(x[0])}</b>` : esc(x[0]), [[x[1], 'v1', '1º turno'], [x[2], '', '2º turno']], [pc(x[1]), pc(x[2]), muda(x[1], x[2])]]), { c: 'dp--v' })
      + `${Q.leg2([['v1', '1º turno'], ['v0', '2º turno']])}<p class="fonte">A mudança está em pontos percentuais dos votos válidos.</p>`;
  }
  const csvUrna = (v, nome) => Q.csv(nome, [['Candidato', x => x[0]], ['Partido', x => x[1]], ['Votos', x => x[2]], ['% dos votos em candidatos', x => (100 * x[2] / v.total).toFixed(2).replace('.', ',')], ['Eleito', x => x[4] ? 'sim' : 'não']], v.c);

  // deputados mais votados: uf = lista de candidatos do estado, v = { total, n, l: [[posição na lista, votos]] }
  const HOJE = { camara: 'Hoje na Câmara dos Deputados', senado: 'Hoje no Senado' };
  function deputados(v, uf, k, { nota, csv, eleitos } = {}) {
    const f = Q.folha(`/recortes/fotos/cand/${uf.uf}.avif`, uf.cand.length, uf.cand_sem_foto);
    const l = v.l.map(([i, vt]) => { const c = uf.cand[i]; return { foto: c[4] ? Q.av(Q.fotoPar(c[4]), c[0]) : Q.avFolha(f, i, c[0]), nome: c[0], part: c[1], v: vt, el: c[3] === 1, url: c[4] && '/parlamentar?id=' + c[4], c, nota: [c[3] === 2 && !eleitos ? 'Suplente' : '', nota ? nota(c) : '', c[5] ? HOJE[String(c[4]).split('-')[0]] || '' : ''].filter(Boolean).map((x, k) => k ? x[0].toLowerCase() + x.slice(1) : x).join(', ') }; });
    const corpo = m => Q.rank(l.slice(0, m), v.total);
    return !csv ? corpo(Math.min(k, l.length)) : Q.abre(l.length, k, corpo, { rotulo: `Mostrar os ${l.length}`, pe: Q.csv(csv, [['Candidato', x => x.nome], ['Partido', x => x.part], ['Votos', x => x.v], ['% dos votos em candidatos', x => (100 * x.v / v.total).toFixed(2).replace('.', ',')], ['Situação', x => ({ 1: 'eleito', 2: 'suplente' }[x.c[3]] || 'não eleito')]], l) });
  }

  // ---------- programas ----------
  const redondo = v => { const p = 10 ** Math.floor(Math.log10(v || 1)), m = v / p; return (m <= 1 ? 1 : m <= 2 ? 2 : m <= 3 ? 3 : m <= 4 ? 4 : m <= 5 ? 5 : m <= 6 ? 6 : m <= 8 ? 8 : 10) * p; };
  function linhaBf(fam, ref, h) {
    const ms = ref.bf.meses, mx = redondo(Math.max(...fam.filter(x => x != null), 4)), r = m => `${MES[m % 100 - 1]}. ${Math.floor(m / 100)}`;
    return Q.linha([{ v: fam, c: 'a' }], { h, mn: 0, mx, eixo: [0, mx / 2, mx], fmt: v => v >= 1e6 ? n(v / 1e6, 1) + ' mi' : v >= 1e4 ? n(v / 1000) + ' mil' : n(v), dica: i => `<b>${r(ms[i]).replace('. ', '. de ')}</b><br>${fam[i] == null ? 'sem dado' : n(fam[i]) + ' famílias'}`, rot: [r(ms[0]), r(ms[ms.length - 1])], alt: `Famílias no Bolsa Família, de ${mesAno(ms[0])} a ${mesAno(ms[ms.length - 1])}` });
  }
  // "3% a menos que em novembro de 2025"; com poucas famílias a porcentagem não diz nada, e vai a diferença
  function variaBf(fam, ref) {
    const ms = ref.bf.meses, u = fam.length - 1, i = ms.indexOf(ms[u] - 100), a = fam[i], b = fam[u];
    if (i < 0 || a == null || b == null) return '';
    const d = 100 * (b / a - 1), k = b - a, em = `que em ${mesAno(ms[i])}`;
    return k === 0 ? `O mesmo número de ${mesAno(ms[i])}` : a < 100 ? `${n(Math.abs(k))} a ${k < 0 ? 'menos' : 'mais'} ${em}` : Math.abs(d) < .5 ? `Quase o mesmo número de ${mesAno(ms[i])}` : `${n(Math.abs(d), 0)}% a ${d < 0 ? 'menos' : 'mais'} ${em}`;
  }
  const csvBf = (fam, ref, nome) => Q.csv(`bolsa_familia_${nome}`, [['Mês', x => `${String(x[0] % 100).padStart(2, '0')}/${Math.floor(x[0] / 100)}`], ['Famílias', x => x[1] == null ? '' : x[1]]], ref.bf.meses.map((x, i) => [x, fam[i]]));
  /* moradias por ano, de 2009, quando o programa começou, ao último ano da fonte, com os anos vazios à vista. l = [[ano, moradias,
     parte escura, dica]]. São muitas colunas: o número fica só na maior e, quando não cai em cima da vizinha, na última; no
     espaço estreito, um ano sim, outro não */
  function porAnos(l, ate, h, alt) {
    const por = Object.fromEntries(l.map(x => [x[0], x])), a0 = Math.min(2009, l[0][0]), a1 = Math.max(+String(ate).slice(0, 4), l[l.length - 1][0]), mx = Math.max(...l.map(x => x[1])), mil = mx >= 1e4, esc_ = v => mil ? n(v / 1000, v < 1e5 ? 1 : 0) + ' mil' : n(v);
    const v = a => (por[a] || [0, 0])[1], maior = l.find(x => x[1] === mx)[0], ultima = v(a1) > 0 && v(a1) >= v(a1 - 1) && a1 - maior > 2;
    const c = Array.from({ length: a1 - a0 + 1 }, (_, i) => { const a = a0 + i, x = por[a] || [a, 0, 0, `<b>${a}</b><br>Nenhuma`]; return [`'${String(a).slice(2)}`, x[1], x[2], x[3], a === maior || (a === a1 && ultima) ? 'dst' : x[1] ? '' : 'nd']; });
    return Q.cols(c, h, { topo: esc_, c: 'cols--18', alt: `${alt}: ${l.map(x => `${x[0]}, ${n(x[1])}`).join('; ')}` });
  }
  // moradias financiadas pelo FGTS, por ano: [ano, unidades, financiado, subsídio]
  function fgts(l, ref, nomeCsv) {
    const mil = Math.max(...l.map(x => x[1])) >= 10000, dica = x => `<b>${x[0]}</b><br>${plural(x[1], 'moradia', 'moradias')}<br>${R(x[2])} financiados`;
    return (l.length > 9 ? porAnos(l.map(x => [x[0], x[1], x[1], dica(x)]), ref.mcmv.fgts, 190, 'Moradias financiadas pelo FGTS por ano') : Q.cols(l.map(x => [String(x[0]), x[1], x[1], dica(x)]), 200, { topo: v => mil ? n(v / 1000) + ' mil' : n(v), alt: `Moradias financiadas pelo FGTS por ano: ${l.map(x => `${x[0]}, ${n(x[1])}`).join('; ')}` }))
      + `<div class="pe">${Q.csv(`mcmv_fgts_${nomeCsv}`, [['Ano', x => x[0]], ['Moradias', x => x[1]], ['Financiado', csvVal(2)], ['Subsídio', csvVal(3)]], l)}</div><p class="fonte">Ministério das Cidades, FGTS até ${data(ref.mcmv.fgts)}.</p>`;
  }
  // as moradias que a fonte conta como contratadas e não vão sair, porque o contrato foi desfeito
  const desfeitas = og => og && og.desfeitas ? `<p class="sub" style="margin-top:12px">Fora da conta, ${plural(og.desfeitas, 'moradia', 'moradias')} de contrato desfeito. ${Q.lk('/sobre#programas', 'Por quê')}</p>` : '';
  // o Novo PAC de um estado, programa a programa, e somado por tipo de obra, do maior valor para o menor
  const programasPac = (pac, nomes) => (pac && pac.programas || []).map(x => ({ nome: nomes.pac[x[0]][0], tipo: nomes.pac[x[0]][1], n: x[1], v: x[2], nm: x[3], vm: x[4] }));
  function tiposPac(pac, nomes) {
    const t = {};
    programasPac(pac, nomes).forEach(x => { const a = t[x.tipo] || (t[x.tipo] = { t: x.tipo, n: 0, v: 0, vm: 0 }); a.n += x.n; a.v += x.v; a.vm += x.vm; });
    return Object.values(t).sort((a, b) => b.v - a.v);
  }
  // o nome do programa sem o que é sigla de quem cadastra ("OGU", "FIN", "FNHIS Sub 50") e com o "À" de "Àgua" certo
  const nomePac = t => P.nomeProprio(String(t)).replace(/\s+/g, ' ').replace(/ – /g, ' - ').replace('Àgua', 'Água').replace(/^Novo PAC - /i, '').replace(/ - OGU$/, '').replace(/ - FIN$/, ' (financiamento)')
    .replace('Cidades Sustentáveis e Resilientes - ', '').replace('Prevenção a Desastres Naturais: ', '').replace('MCMV FNHIS Sub 50', 'cidades de até 50 mil habitantes').replace('MCMV FNHIS', 'Fundo Nacional de Habitação');

  // ---------- requisitos fiscais no CAUC (aba Repasses) ----------
  // O serviço do Tesouro lista o que não conseguiu comprovar no dia. A palavra é a do extrato, "a comprovar": não é uma lista de dívidas.
  const requisito = (ref, c) => (ref.cauc.itens[c] || [c, c])[0];
  const LEI_65 = '<a class="liga" href="https://www2.camara.leg.br/legin/fed/leicom/2000/leicomplementar-101-4-maio-2000-351480-normaatualizada-pl.html" target="_blank" rel="noopener">Lei de Responsabilidade Fiscal, art. 25, § 4º</a>';
  const dispensa65 = (pop, lei = '') => pop && pop <= 65000 ? ` Com até 65 mil habitantes, a cidade está dispensada, desde 23/12/2026, de comprovar tributos, empréstimos e prestação de contas com a União${lei}.` : '';
  const notaCauc = (pop, extra = '') => `<p class="fonte">Vale para as transferências voluntárias da União, como as de convênios. Emenda individual ou de bancada não depende disso.${dispensa65(pop, ` (${LEI_65})`)}${extra}</p>`
    + P.comoCalcula('O CAUC, do Tesouro Nacional, junta num só lugar o que os cadastros federais dizem de cada estado e prefeitura. Aqui está o que ele não conseguiu comprovar no dia. O que falta pode ser comprovado por documento, direto ao órgão que repassa o dinheiro.', 'cauc');
  // em quantas prefeituras do estado falta cada quantidade de requisitos; `eu` marca o grupo da cidade
  const FAIXAS_CAUC = [['Tudo comprovado', 0, 0], ['Um requisito', 1, 1], ['Dois ou três', 2, 3], ['Quatro ou mais', 4, 99]];
  const faixasCauc = (k, eu) => { const qs = Object.values(k.cidades).map(x => x.length); return Q.bh(FAIXAS_CAUC.map(([t, a, b]) => { const v = a ? qs.filter(x => x >= a && x <= b).length : k.n - k.com; return [t, n(v), v, null, '', eu != null && eu >= a && eu <= b ? 'eu' : '']; })); };
  function caucDaCidade(m, ref, k, nomeCsv) {
    if (!ref.cauc || !m.cauc || !k) return '';
    const l = m.cauc, em = `Situação da prefeitura no CAUC em ${data(ref.cauc.em)}`;
    return fx(q('g', l.length ? `<b>${n(l.length)}</b> ${l.length === 1 ? 'requisito fiscal' : 'requisitos fiscais'} a comprovar` : 'Requisitos fiscais: tudo comprovado', l.length ? `${em}. A barra mostra em quantas prefeituras do estado falta o mesmo.` : em,
      (l.length ? Q.bh(l.map(c => [esc(requisito(ref, c)), `${n(k.itens[c])} de ${n(k.n)}`, k.itens[c], null]), k.n) : `<p class="sub">O serviço comprovou todos os requisitos que confere. No estado, ${n(k.com)} das ${n(k.n)} prefeituras têm ao menos um a comprovar.</p>`) + notaCauc(m.pop)
      + (l.length ? `<div class="pe">${Q.csv(`requisitos_cauc_${nomeCsv}`, [['Código no CAUC', x => x], ['Requisito', x => requisito(ref, x)], ['Nome oficial', x => (ref.cauc.itens[x] || [])[1] || ''], ['Prefeituras do estado com o mesmo requisito a comprovar', x => k.itens[x]]], l)}</div>` : '')),
    q('p', 'Entre as prefeituras do estado', 'Quantos requisitos cada uma tem a comprovar', faixasCauc(k, l.length)));
  }
  function caucDoEstado(e, ref, k, mun, nomeGov, nomeCsv) {
    if (!ref.cauc || !e.cauc) return '';
    const em = `no CAUC em ${data(ref.cauc.em)}`, l = e.cauc, itens = k ? Object.entries(k.itens) : [], nomes = Object.fromEntries(mun.map(m => [m.id, m]));
    const governo = `${l.length ? `<ol class="bh">${l.map(c => `<li><span>${esc(requisito(ref, c))}</span></li>`).join('')}</ol>` : '<p class="sub">O serviço comprovou todos os requisitos que confere.</p>'}`, titulo = `${nomeGov}: ${l.length ? `${n(l.length)} a comprovar` : 'tudo comprovado'}`;
    if (!k || k.n < 2) return fx(q('i', titulo, `Requisitos fiscais ${em}`, governo + notaCauc()));
    const cidades = Object.entries(k.cidades).map(([id, cs]) => ({ id, m: nomes[id] || {}, cs })).sort((a, b) => (b.m.pop || 0) - (a.m.pop || 0));
    return fx(q('g', k.com ? `<b>${n(k.com)}</b> das ${n(k.n)} prefeituras têm requisito fiscal a comprovar` : 'Requisitos fiscais: tudo comprovado nas prefeituras', `Situação ${em}. Os mais comuns, e em quantas prefeituras cada um falta.`,
      Q.abre(itens.length, 6, t => Q.bh(itens.slice(0, t).map(([c, v]) => [esc(requisito(ref, c)), n(v), v, null]), k.n), { rotulo: `Mostrar os ${itens.length}`,
        pe: Q.csv(`requisitos_cauc_${nomeCsv}`, [['Código IBGE', x => x.id], ['Cidade', x => x.m.nome || ''], ['Habitantes', x => x.m.pop || ''], ['Requisitos a comprovar', x => x.cs.length], ['Quais', x => x.cs.map(c => requisito(ref, c)).join('; ')]], cidades) }) + notaCauc()),
    q('p', titulo, `Requisitos fiscais ${em}`, `${governo}<h3>Quantos por prefeitura</h3>${faixasCauc(k)}`));
  }

  return { quemGoverna, quando, governador, noMandato, SEM_PREFEITO, requisito, dispensa65, caucDaCidade, caucDoEstado, NORONHA, BRASILIA: CAPITAIS_BR, UF_DO_CODIGO, linhaObj, csvVal, fontes, mesAno, incompletos, negativo, governa, emendas, porAno, barraPaga, DINHEIRO, cidadesMais, abaEmendas, ligaEmendas, meses, deOnde, nomeRepasse, porTipo, porAcao, porHabitante, quadroAno, turnos, porTurno, notaTurno, presidente, doisTurnos, pcPres, nomePres, csvUrna, deputados, linhaBf, variaBf, csvBf, porAnos, fgts, desfeitas, programasPac, tiposPac, nomePac };
})();
