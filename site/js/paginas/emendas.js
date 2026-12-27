/* Emendas parlamentares. O Resumo mostra quanto saiu, de quem, para onde e para quê; as outras abas trazem o mesmo dado
   em tabela, com filtros na URL. Fonte: arquivos do Portal da Transparência (CGU). Nada aqui cruza emenda com voto. */
(function () {
  'use strict';
  const { esc, json, num, reaisCsv, lMun, fonte, dataHora, data, UFS } = P, { n, R, Rx, pc, q, fx, part, plural } = Q;
  const PADRAO = { ano: '', tipo: '', casa: '', partido: '', uf: '', area: '', q: '', autor: '', aba: '' };
  // quem mandou: nome do cartão, nome por extenso, os filtros que ele liga e o título do ranking
  const GRUPO = {
    '*': ['Todas', 'todas as emendas', {}],
    d: ['Deputados', 'emendas de deputados', { casa: 'camara' }, 'Deputados'],
    s: ['Senadores', 'emendas de senadores', { casa: 'senado' }, 'Senadores'],
    b: ['Bancadas', 'emendas das bancadas estaduais', { tipo: 'bancada' }, 'Bancadas estaduais'],
    c: ['Comissões', 'emendas de comissão', { tipo: 'comissao' }, 'Comissões'],
  };
  const grupoDoFiltro = f => f.tipo === 'bancada' ? 'b' : f.tipo === 'comissao' ? 'c' : f.casa === 'camara' ? 'd' : f.casa === 'senado' ? 's' : '*';
  const grupoDoAutor = a => a.t === 'bancada' ? 'b' : a.t === 'comissao' ? 'c' : a.t !== 'parlamentar' ? 'r' : a.casa === 'senado' ? 's' : 'd';
  const TIPO_PORTAL = { especial: 1, individual: 2 };   // codigoTipoEmenda da página da emenda no Portal (conferido em 15/12/2026)
  const portal = (c, tid) => `https://portaldatransparencia.gov.br/emendas/detalhe?codigoEmenda=${c}${TIPO_PORTAL[tid] ? '&codigoTipoEmenda=' + TIPO_PORTAL[tid] : ''}`;
  const el = id => document.getElementById(id);
  const pago = x => x.pago + (x.rap || 0), falta = x => Math.max(0, x.emp - pago(x)), pcPago = x => x.emp > 0 ? pc(100 * Math.min(1, pago(x) / x.emp), 0) : '';

  let D, RES, form, ult, vez, ordem = P.param('ordem') === 'falta' ? 'falta' : '';   // o ranking começa pelo maior empenho; quem tem mais por pagar fica a um toque
  const guarda = {}, uma = u => guarda[u] || (guarda[u] = json(u)), carregaAno = a => uma(`emendas/ano-${a}.json`);

  function destino(loc, uf) {
    if (/^\d+$/.test(loc)) { const m = D.mun_ibge[loc]; return m ? `${m[0]} (${m[1]})` : `Município ${loc}`; }
    return { U: `Estado${uf ? ' (' + uf + ')' : ''}`, V: `Vários municípios${uf ? ' (' + uf + ')' : ''}`, N: 'Nacional', E: 'Exterior', R: 'Região' }[loc] || '—';
  }
  // linhas do ano = [código, tipo, autor, uf, local, área, empenhado, liquidado, pago, restos a pagar pagos]
  function soma(ls, chave) {
    const g = new Map();
    for (const l of ls) {
      const k = chave(l);
      if (k == null) continue;
      let s = g.get(k);
      if (!s) g.set(k, s = { k, cods: new Set(), emp: 0, liq: 0, pago: 0, rap: 0 });
      s.cods.add(l[0]); s.emp += l[6]; s.liq += l[7]; s.pago += l[8]; s.rap += l[9];
    }
    return [...g.values()].map(s => Object.assign(s, { n: s.cods.size })).sort((a, b) => b.emp - a.emp);
  }
  const popUf = async () => { const e = await uma('estados.json'), c = e.campos; return Object.fromEntries(e.linhas.map(l => [l[c.indexOf('uf')], l[c.indexOf('pop')]])); };
  const fotoAutor = a => a.t === 'bancada' ? Q.avUf(a.uf) : Q.av(Q.fotoPar(a.pid), a.t === 'comissao' ? a.n.replace(/^Comissão( Mista)?( (de|do|da|sobre))?/, '') : a.n);
  const nomeAutor = a => Q.lPar(a.pid, a.n);
  const quemE = a => a.t === 'parlamentar' ? [a.casa === 'senado' ? 'Senado' : a.casa === 'camara' ? 'Câmara' : '', [part(a.partido), a.uf].filter(Boolean).join('-')].filter(Boolean).join(', ') : { bancada: 'Bancada estadual', comissao: 'Comissão', relator: 'Relator-geral' }[a.t] || '';

  // ---------- resumo ----------
  async function resumo(f, alvo, vale) {
    const g = grupoDoFiltro(f), ano = f.ano === 'todos' ? 0 : +f.ano || vez, anos = ano ? [ano] : D.anos_detalhe, rotAno = ano || `${D.anos_detalhe[0]} a ${ult}`;
    const [ar, br, pop, ...ds] = await Promise.all([uma('emendas/resumo.json'), uma('mapa/BR.json'), popUf(), ...anos.map(carregaAno)]);
    if (!vale()) return;
    RES = ar;
    const ls = ds.flatMap(d => d.linhas).filter(l => g === '*' || grupoDoAutor(D.autores[l[2]]) === g), por = GRUPO[g][1];
    const anosG = [...new Set(D.grupos.map(x => x[1]))].sort(), escolhido = a => ano ? a === ano : a >= D.desde;
    const val = (k, a) => D.grupos.filter(x => (k === '*' || x[0] === k) && (a ? x[1] === a : x[1] >= D.desde)).reduce((t, x) => [t[0] + x[2], t[1] + x[3], t[2] + x[4]], [0, 0, 0]);
    const tot = val(g, ano), mx = Math.max(...anosG.map(a => val('*', a)[1]));

    // os cartões por tipo de autor, com as colunas de cada ano na mesma escala
    const cartao = k => { const [qt, em] = val(k, ano); return `<button type="button" data-tipo="${k}" aria-pressed="${g === k}"><span>${GRUPO[k][0]}</span><strong>${R(em)}</strong><span class="sub">${plural(qt, 'emenda', 'emendas')}</span>${Q.cols(anosG.map(a => { const y = val(k, a); return [`'${String(a).slice(2)}`, y[1], y[2], `<b>${a}</b><br>${R(y[1])} empenhados<br>${R(y[2])} pagos`, escolhido(a) ? '' : 'ap']; }), 92, { mx })}</button>`; };
    const pil = [...D.anos_detalhe].reverse().map(a => [a, a]).concat([['todos', `${D.anos_detalhe[0]} a ${ult}`]]);
    const alto = `<section class="fx fx--topo"><div class="q i"><div class="topo-l"><h2><b>${Rx(tot[1])}</b> empenhados ${ano ? 'em ' + ano : 'de ' + rotAno}${tot[1] ? `, ${pc(100 * tot[2] / tot[1], 0)} já pagos` : ''}</h2>
      <div class="ord" role="group" aria-label="Ano da emenda">${pil.map(([v, t]) => `<button type="button" data-ano="${v}" aria-pressed="${String(v) === String(ano || 'todos')}">${t}</button>`).join('')}</div></div>
<div class="tipos" id="emTipos" role="group" aria-label="Quem mandou a emenda">${Object.keys(GRUPO).map(cartao).join('')}</div>${Q.leg2(Q.EMP_PAGO)}</div></section>`;

    // empenho mês a mês
    const mes = Object.fromEntries(RES.mes[g] || []), anosM = D.anos_detalhe.slice(-4), fim = RES.ate.slice(0, 7), junto = v => [0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map(i => [i, v[i] + v[i + 1] + v[i + 2]]).sort((a, b) => b[1] - a[1])[0];
    const doAno = mes[ano] || [], tm = doAno.reduce((a, b) => a + b, 0), [i0, v3] = tm ? junto(doAno) : [0, 0];
    const extenso = i => new Date(2026, i, 1).toLocaleDateString('pt-BR', { month: 'long' });
    const meses = anosM.flatMap(a => (mes[a] || Array(12).fill(0)).map((v, i) => { const futuro = `${a}-${String(i + 1).padStart(2, '0')}` > fim; return ['', v, escolhido(a) ? v : 0, futuro ? '' : `<b>${Q.MES[i]}. de ${a}</b><br>${R(v)} empenhados`, futuro ? 'fut' : '']; }));
    const ritmo = q('g', tm && ano <= vez ? `De ${extenso(i0)} a ${extenso(i0 + 2)} saíram <b>${pc(100 * v3 / tm, 0)}</b> do empenho de ${ano}` : 'Empenho mês a mês', `Empenhado em cada mês, emendas do orçamento do próprio ano${g === '*' ? '' : ', só ' + por}`, `${Q.cols(meses, 190, { c: 'mm', rot: 0, alt: `Empenho por mês, de ${anosM[0]} a ${ult}` })}${Q.eixoAnos(anosM.map(a => [a, 12]))}${anteriores(g, ano)}<p class="fonte">Portal da Transparência (CGU), notas de empenho até ${data(RES.ate)}, sem descontar as anuladas.</p>`);

    const barras = (l, rot, k = 8) => Q.bh(l.slice(0, k).map(x => [rot(x), R(x.emp), x.emp, pago(x)]));
    const liga = (aba, t, extra) => `<a class="ver" href="?${new URLSearchParams(Object.fromEntries(Object.entries(Object.assign({ ano: f.ano }, GRUPO[g][2], extra, { aba })).filter(x => x[1]))).toString()}">${t}</a>`;
    const areas = soma(ls, l => l[5]), autores = soma(ls, l => l[2]).map(x => Object.assign(x, { a: D.autores[x.k] }));
    const rank = (k, qt) => { const l = autores.filter(x => grupoDoAutor(x.a) === k).sort((a, b) => ordem ? falta(b) - falta(a) : b.emp - a.emp); return Q.rank(l.slice(0, qt).map(x => ({ foto: fotoAutor(x.a), nome: k === 'b' ? (UFS[x.a.uf] || x.a.n) : x.a.n.replace(/^Comissão (de|do|da|dos|das|sobre) /, ''), part: k === 'd' || k === 's' ? [part(x.a.partido), x.a.uf].filter(Boolean).join('-') : '', v: x.emp, pago: pago(x), txt: R(ordem ? falta(x) : x.emp), el: 1, d: `${R(x.emp)} empenhados em ${plural(x.n, 'emenda', 'emendas')}<br>${R(pago(x))} já pagos, ${pcPago(x)}<br>${R(falta(x))} por pagar`, url: x.a.pid ? '/parlamentar?id=' + encodeURIComponent(x.a.pid) + '&aba=emendas' : k === 'b' && x.a.uf ? '/estado?uf=' + x.a.uf + '&aba=emendas&tipo=b' : null }))); };
    const filtroG = k => ({ tipo: '', casa: '', ...GRUPO[k][2] }), conta = k => autores.filter(x => grupoDoAutor(x.a) === k).length;
    // no resumo de todas, deputados e senadores ficam à vista no celular; bancadas, comissões e partidos abrem no título
    const sec = (k, h) => g === '*' ? Q.rec(k, h) : h;
    const quadroRank = (k, qt, c = 't') => !conta(k) ? '' : (k === 'b' || k === 'c' ? x => sec(k, x) : x => x)(q(c, GRUPO[k][3], ordem ? 'De quem tem mais por pagar para quem tem menos' : 'Do maior empenho para o menor', rank(k, qt) + (conta(k) > qt ? liga('autores', `Ver ${k === 'd' || k === 's' ? 'os' : 'as'} ${n(conta(k))}`, filtroG(k)) : '')));
    const partidos = soma(ls.filter(l => D.autores[l[2]].pid && D.autores[l[2]].partido), l => D.autores[l[2]].partido);
    const quadroPart = (c = 't', k = 8) => partidos.length ? sec('partidos', q(c, 'Partidos', 'Só emendas individuais, pelo partido atual', barras(partidos, x => Q.lk('/partido?sigla=' + encodeURIComponent(x.k) + '&aba=emendas', esc(part(x.k))), k) + liga('partidos', partidos.length === 1 ? 'Ver o partido' : `Ver os ${partidos.length}`))) : '';
    // três quadros na primeira linha e o resto na segunda; no começo do ano, um tipo de autor pode ainda não ter empenho e o quadro dele não sai
    const fila = () => { const l = [['d', 8], ['s', 8], ['b', 8], ['c', 7], ['', 8]].filter(([k]) => k ? conta(k) : partidos.length); return l.map(([k, qt], i) => { const c = l.length < 3 ? '' : i < 3 ? 't' : i === 3 ? 'r1' : ''; return k ? quadroRank(k, qt, c) : quadroPart(c, qt); }); };
    const cid = (RES.cidades[g] || {})[ano] || [];
    const quadroCid = (c = 't', k = 8) => cid.length ? Q.rec('cidades', q(c, 'Cidades', 'As que mais receberam', Q.bh(cid.slice(0, k).map(x => [`${lMun(x[0], x[1])} <span class="nada">${x[2]}</span>`, R(x[3]), x[3], x[4]])) + liga('municipios', 'Ver todas'))) : '';

    // para onde foi: mapa por habitante e os maiores valores
    const ufs = soma(ls, l => l[3] || '-'), semUf = ufs.find(x => x.k === '-'), porUf = Object.fromEntries(ufs.map(x => [x.k, x]));
    const F0 = v => 'R$ ' + num(Math.round(v)), vs = br.uf.map(([s]) => porUf[s] && pop[s] ? porUf[s].emp / pop[s] : 0), qt = P.quintos(vs, F0);
    const onde = fx(q('t', 'Para onde foi', `Empenhado por habitante, ${rotAno}, em reais`, `<div class="mapa-em"></div><div class="escala-cx escala-cx--claro">${qt.escala}</div>`),
      q('t', 'Estados', 'Os que mais receberam, no total', barras(ufs.filter(x => x.k !== '-'), x => `<span class="com-band">${P.bandeira(x.k, 'band--fio')}${Q.lk('/estado?uf=' + x.k + '&aba=emendas', UFS[x.k])}</span>`, 10) + liga('estados', 'Ver os 27') + (semUf && semUf.emp > 0 ? `<p class="fonte">Fora do mapa: ${R(semUf.emp)} para programas nacionais, regiões ou o exterior.</p>` : '')), quadroCid('t', 10));
    const quem = (...qs) => `<section class="fx cel5"><div class="q i"><div class="topo-l"><div><h2>De quem são</h2><p class="sub">Todo deputado tem o mesmo limite de emendas individuais por ano, e todo senador também: os valores são parecidos, e o que muda é quanto já foi pago. Bancadas e comissões têm valores diferentes.</p></div>
      <div class="ord" role="group" aria-label="Ordem dos rankings"><button type="button" data-ordem="" aria-pressed="${!ordem}">Empenhado</button><button type="button" data-ordem="falta" aria-pressed="${!!ordem}">Falta pagar</button></div></div></div>${qs.filter(Boolean).join('')}</section>`;

    const nv = (RES.novos[g] || {}), novos = nv.l && nv.l.length ? fx(q('i', `<b>${Rx(nv.v)}</b> em empenhos novos, de ${data(RES.de).slice(0, 5)} a ${data(RES.ate).slice(0, 5)}`, `Os maiores entre ${plural(nv.n, 'empenho', 'empenhos')} da última semana do arquivo${g === '*' ? '' : ', só ' + por}`, tabelaNovos(nv.l) + liga('novos', 'Ver o que mudou a cada dia'))) : '';
    const serie = g === '*' ? fx(q('i', `Empenhado por ano, de ${D.anos[0]} a ${ult}`, 'Por tipo de emenda, em reais de cada ano', '<div class="grafico" id="gSerie" role="img" aria-label="Valor empenhado das emendas por ano e tipo"></div><div id="tSerie"></div>')) : '';
    alvo.innerHTML = alto + fx(ritmo, !tot[1] ? q('p', 'Nada empenhado ainda', `As ${g === '*' ? 'emendas' : por} do orçamento de ${ano} não tiveram empenho até ${data(RES.ate)}.`, '') : q('p', 'Para quê', `Empenhado por área, ${rotAno}`, barras(areas, x => Q.lk('?' + new URLSearchParams(Object.fromEntries(Object.entries({ ano: f.ano, ...GRUPO[g][2], area: String(x.k), aba: 'autores' }).filter(y => y[1]))).toString(), esc(D.funcoes[x.k])), 7) + liga('areas', areas.length === 1 ? 'Ver a área' : `Ver as ${areas.length} áreas`)))
      + (!tot[1] ? '' : (g === '*' ? quem(...fila()) : quem(quadroRank(g, 12, quadroPart() ? '' : 'i'), quadroPart('', 12))) + Q.curto(onde))
      + Q.rec('novos', Q.curto(novos)) + Q.rec('serie', serie) + notas();
    P.recolhe(alvo);
    if (tot[1]) P.mapa(alvo.querySelector('.mapa-em'), br.w, br.h, br.uf.map(([s, d], i) => { const x = porUf[s]; return [s, d, qt.tom(vs[i]), '/estado?uf=' + s + '&aba=emendas', UFS[s], x ? `${R(x.emp)} empenhados<br>${F0(vs[i])} por habitante` : 'sem registro']; }), 'Mapa do Brasil: cada estado abre a sua página', 'mapa--claro');
    if (g === '*') serieAnual();
  }
  // quanto já tinha saído na mesma data de cada ano: compara o ano em curso com os que já fecharam
  function anteriores(g, ano) {
    const l = ((RES.ate_dia || {})[g] || []).slice(-4).reverse(), d = new Date(RES.ate + 'T12:00:00').toLocaleDateString('pt-BR', { day: 'numeric', month: 'long' });
    return l.length < 2 ? '' : `<h3 class="tit3">Até ${d} de cada ano</h3>${Q.tq([['Orçamento de'], ['Empenhado', 1], ['Já pago', 1], ['Parte paga', 1]], l.map(x => [x[0] === ano ? `<b>${x[0]}</b>` : x[0], R(x[1]), R(x[2]), x[1] ? pc(100 * x[2] / x[1], 0) : '—']))}<p class="fonte">É o total do ano menos o que saiu depois dessa data. Empenho anulado não conta.</p>`;
  }
  // linha = [dia, código, autor, ibge, cidade, uf, ação, valor]
  const tabelaNovos = l => `<table class="tq emt emt--3"><thead><tr><th scope="col">Emenda</th><th scope="col">Autor</th><th scope="col">Para onde</th><th scope="col" class="n">Empenhado</th></tr></thead><tbody>${l.map(x => { const a = D.autores[x[2]] || { n: 'Autor não informado', t: 'outro' }; return `<tr><td>${esc(x[6])}<span class="sub"><a class="liga" href="${portal(x[1])}" target="_blank" rel="noopener" title="Abrir a emenda ${esc(x[1])} no Portal da Transparência">${esc(String(x[1]).slice(0, 4))}</a>, empenho de ${data(x[0])}</span></td><td>${Q.pes(fotoAutor(a), nomeAutor(a), esc(quemE(a)))}</td><td>${x[3] ? `${lMun(x[3], x[4])} <span class="nada">${esc(x[5])}</span>` : x[5] ? P.lEst(x[5], UFS[x[5]]) + '<span class="sub">sem cidade definida</span>' : 'Sem estado definido'}</td><td class="n">${R(x[7])}</td></tr>`; }).join('')}</tbody></table>`;
  const notas = () => `<p class="fonte">Empenho é a reserva do dinheiro, o primeiro passo da despesa; depois vêm a liquidação, que confere a entrega, e o pagamento. “Já pago” soma o pago no ano e os restos a pagar quitados depois. Valores em reais de cada ano, sem correção pela inflação. O partido é o atual de cada parlamentar, não o da época. Nada aqui é comparado com os votos em Plenário. <a href="/sobre#emendas">Método</a></p>${fonte(D.fonte, `arquivo do Portal de ${dataHora(D.arquivo_modificado_em)}`)}`;

  // ---------- as tabelas ----------
  const barra = (x, mx) => Q.trilho(x.emp, mx, pago(x));
  // empenhado com a barra que compara as linhas, já pago com a proporção e o que ainda não saiu; no arquivo vai o valor inteiro
  function valores(ls) {
    const mx = Math.max(...ls.map(x => x.emp), 1);
    return [{ id: 'emp', rot: 'Empenhado', cls: 'n col-barra', ordem: 'desc', html: x => `<span title="${P.reais(x.emp)}">${R(x.emp)}</span>${barra(x, mx)}`, csv: x => reaisCsv(x.emp) },
      { id: 'pg', rot: 'Já pago', cls: 'n', ordem: 'desc', v: pago, html: x => `<span title="${P.reais(pago(x))}">${R(pago(x))}</span><span class="sub">${pcPago(x)}</span>`, csv: x => reaisCsv(pago(x)) },
      { id: 'falta', rot: 'Não pago', cls: 'n', ordem: 'desc', v: falta, html: x => falta(x) > 1000 ? `<span title="${P.reais(falta(x))}">${R(falta(x))}</span>` : '<span class="nada">Nada</span>', csv: x => reaisCsv(falta(x)) }];
  }
  const CSV_VALORES = [['Empenhado', 'emp'], ['Liquidado', 'liq'], ['Pago no ano', 'pago'], ['Restos a pagar pagos depois', 'rap']].map(([rot, id]) => ({ id, rot, csv: x => reaisCsv(x[id]) }));
  const celular = (nome, sub, foto) => { let mx = 0; return (x, ls) => { mx = mx || Math.max(...ls.map(y => y.emp), 1); return Q.cel({ foto: foto && foto(x), nome: nome(x), sub: sub(x), v: R(x.emp), vs: `${pcPago(x)} pago`, tr: barra(x, mx) }); }; };

  async function tabelas(f, aba, alvo, vale) {
    const anos = f.ano === 'todos' ? D.anos_detalhe : [+f.ano || vez], rotAno = f.ano === 'todos' ? `${D.anos_detalhe[0]} a ${ult}` : String(anos[0]);
    const linhas = (await Promise.all(anos.map(carregaAno))).flatMap(x => x.linhas), pop = aba === 'estados' ? await popUf() : {}, arq = t => `emendas_${t}_${rotAno.replace(/ /g, '_')}`;
    if (!vale()) return;
    const busca = P.semAcento(f.q).trim(), cod = /^\d{8,12}$/.test(f.q) ? f.q : null;
    const ok = l => {
      const a = D.autores[l[2]] || {}, tid = (D.tipos[l[1]] || [])[0];
      return (!f.tipo || (f.tipo === 'ind' ? (tid === 'individual' || tid === 'especial') : tid === f.tipo))
        && (!f.casa || a.casa === f.casa) && (!f.partido || (a.pid && a.partido === f.partido))
        && (!f.uf || (f.uf === '-' ? !l[3] : l[3] === f.uf)) && (!f.area || l[5] === +f.area) && (!f.autor || a.id === f.autor)
        && (!f.q || (cod ? String(l[0]).startsWith(cod) : P.semAcento((a.n || '') + ' ' + (a.ex || '')).includes(busca)));
    };
    const ls = linhas.filter(ok), t = soma(ls, () => 1)[0] || { n: 0, emp: 0, pago: 0, rap: 0 }, sel = f.autor && D.autores.find(a => a.id === f.autor);
    el('autorSel').hidden = !sel;
    if (sel) { el('autorSel').innerHTML = `${Q.pes(fotoAutor(sel), nomeAutor(sel), `${esc(quemE(sel))}${sel.ex ? `, com as emendas herdadas de ${esc(sel.ex)}` : ''}`)}<button class="lnk" type="button" id="tiraAutor">Ver todos os autores</button>`; el('tiraAutor').onclick = () => { form.elements.autor.value = ''; muda(); }; }
    el('cif').innerHTML = t.n ? `<p class="frase"><b>${Rx(t.emp)}</b> empenhados em ${plural(t.n, 'emenda', 'emendas')} de ${rotAno}, <b>${pcPago(t) || '0%'}</b> já pagos</p>` : '';
    el('fig').innerHTML = comMapa(f) ? espera('o mapa') : '';
    if (aba === 'novos') return novos(f, f.area ? l => ok(l.slice(0, 5).concat([+f.area], l.slice(6))) : ok, vale);
    if (aba === 'municipios') return municipios(ok, anos, rotAno, f, vale, t.emp);
    if (!ls.length) { el('cif').innerHTML = Q.nada('Nenhuma emenda com estes filtros.'); el('subCorte').textContent = ''; el('fig').innerHTML = el('t').innerHTML = ''; return; }
    const filtroLink = (k, v) => { const p = new URLSearchParams(location.search); p.set(k, v); p.set('aba', 'emendas'); return '?' + p.toString(); };
    const nLink = (k, v) => ({ id: 'n', rot: 'Emendas', cls: 'n', ordem: 'desc', html: x => `<a href="${filtroLink(k, v ? v(x) : x.k)}">${num(x.n)}</a>`, csv: x => x.n });
    const T = {
      autores: () => {
        const l = soma(ls, x => x[2]).map(s => Object.assign(s, { a: D.autores[s.k] })), sub = x => esc(quemE(x.a)) + (x.a.ex ? `, herdou emendas de ${esc(x.a.ex)}` : '');
        return { l, sub: 'Parlamentares, bancadas estaduais e comissões. O número de emendas leva à lista delas.', nome: 'por_autor', cel: celular(x => nomeAutor(x.a), sub, x => fotoAutor(x.a)), contagem: k => plural(k, 'autor', 'autores'),
          cols: [{ id: 'nome', rot: 'Autor', cls: 'larga', v: x => x.a.n, html: x => Q.pes(fotoAutor(x.a), nomeAutor(x.a), sub(x)) }, nLink('autor', x => x.a.id)],
          csv: [{ id: 'nome', rot: 'Autor', v: x => x.a.n }, { id: 'tipo', rot: 'Casa, partido e UF', v: x => quemE(x.a) }, { id: 'n', rot: 'Emendas' }] };
      },
      partidos: () => {
        const pls = ls.filter(l => D.autores[l[2]].pid && D.autores[l[2]].partido), quem = {};
        pls.forEach(l => { const p = D.autores[l[2]].partido; (quem[p] = quem[p] || new Set()).add(l[2]); });
        const l = soma(pls, x => D.autores[x[2]].partido).map(s => Object.assign(s, { na: quem[s.k].size, media: s.emp / quem[s.k].size })), lp = x => Q.lk('/partido?sigla=' + encodeURIComponent(x.k) + '&aba=emendas', esc(part(x.k)));
        return { l, sub: 'Só emendas individuais, pelo partido atual de cada parlamentar. Bancadas e comissões ficam fora.', nome: 'por_partido', cel: celular(lp, x => plural(x.na, 'autor', 'autores')), contagem: k => plural(k, 'partido', 'partidos'),
          cols: [{ id: 'k', rot: 'Partido', html: lp }, { id: 'na', rot: 'Autores', cls: 'n', ordem: 'desc' }, nLink('partido'), { id: 'media', rot: 'Média por autor', cls: 'n', ordem: 'desc', html: x => R(x.media), csv: x => reaisCsv(x.media) }],
          csv: [{ id: 'k', rot: 'Partido' }, { id: 'na', rot: 'Autores' }, { id: 'n', rot: 'Emendas' }] };
      },
      estados: () => {
        const l = soma(ls, x => x[3] || '-').map(s => Object.assign(s, { hab: pop[s.k] ? s.emp / pop[s.k] : null })), nome = x => x.k === '-' ? 'Nacional, região ou exterior' : UFS[x.k] || x.k;
        const lu = x => x.k === '-' ? nome(x) : `<span class="com-band">${P.bandeira(x.k, 'band--fio')}${P.lEst(x.k, UFS[x.k])}</span>`;
        return { l, sub: 'Estado onde a emenda vai ser gasta, segundo o orçamento.', nome: 'por_estado', cel: celular(lu, x => x.hab ? `R$ ${num(Math.round(x.hab))} por habitante` : ''), contagem: k => plural(k, 'linha', 'linhas'), limite: 28,
          cols: [{ id: 'k', rot: 'Estado', v: nome, html: lu }, nLink('uf'), { id: 'hab', rot: 'Por habitante', cls: 'n', ordem: 'desc', html: x => x.hab ? 'R$ ' + num(Math.round(x.hab)) : '—', csv: x => x.hab ? reaisCsv(x.hab) : '' }],
          csv: [{ id: 'k', rot: 'Estado', v: nome }, { id: 'n', rot: 'Emendas' }] };
      },
      areas: () => ({ l: soma(ls, x => x[5]), sub: 'Área do orçamento a que a emenda se destina.', nome: 'por_area', cel: celular(x => esc(D.funcoes[x.k]), x => plural(x.n, 'emenda', 'emendas')), contagem: k => plural(k, 'área', 'áreas'), limite: 30,
        cols: [{ id: 'k', rot: 'Área', v: x => D.funcoes[x.k] }, nLink('area', x => String(x.k))], csv: [{ id: 'k', rot: 'Área', v: x => D.funcoes[x.k] }, { id: 'n', rot: 'Emendas' }] }),
      emendas: () => {
        const l = ls.map(x => ({ c: x[0], ti: x[1], tipo: (D.tipos[x[1]] || [, '—'])[1], a: D.autores[x[2]], dest: destino(x[4], x[3]), area: D.funcoes[x[5]], emp: x[6], liq: x[7], pago: x[8], rap: x[9], loc: x[4], uf: x[3] }));
        const onde = x => /^\d+$/.test(x.loc) && D.mun_ibge[x.loc] ? `${lMun(x.loc, D.mun_ibge[x.loc][0])} <span class="nada">${x.uf || ''}</span>` : esc(x.dest), cod = x => `<a class="liga" href="${portal(x.c, (D.tipos[x.ti] || [])[0])}" rel="noopener" target="_blank" title="Abrir no Portal da Transparência">${x.c}</a>`;
        return { l, sub: 'Uma linha por emenda, ação e destino, como no Portal. O código abre a página oficial da emenda.', nome: 'lista', contagem: k => plural(k, 'linha', 'linhas'), cel: celular(x => esc(x.area), x => `${nomeAutor(x.a)}. ${onde(x)}. ${cod(x)}`),
          cols: [{ id: 'area', rot: 'Emenda', html: x => `${esc(x.area)}<span class="sub">${cod(x)}, ${esc(x.tipo.toLowerCase())}</span>` }, { id: 'autor', rot: 'Autor', v: x => x.a.n, html: x => Q.pes(fotoAutor(x.a), nomeAutor(x.a), esc(quemE(x.a))) }, { id: 'dest', rot: 'Destino', html: onde }],
          csv: [{ id: 'c', rot: 'Código' }, { id: 'autor', rot: 'Autor', v: x => x.a.n }, { id: 'tipo', rot: 'Tipo' }, { id: 'dest', rot: 'Destino' }, { id: 'area', rot: 'Área' }] };
      },
    }[aba]();
    el('subCorte').textContent = T.sub + ' Na barra, a parte escura já foi paga.';
    if (aba === 'estados' && !f.uf) mapaEBarras(T.l, '', rotAno, vale);
    P.tabela('#t', { linhas: T.l, colunas: T.cols.concat(valores(T.l)), csvColunas: T.csv.concat(CSV_VALORES), nomeCsv: arq(T.nome), ordenar: 'emp', dir: 'desc', limite: T.limite || 20, passo: 100, celular: x => T.cel(x, T.l), contagem: T.contagem });
  }

  // mapa do país (por estado) ou de um estado (por município), por habitante, ao lado da lista inteira por habitante: o total em reais já é a
  // tabela de baixo. O mapa é procurado dentro do bloco (.mapa-em), nunca por id: o Resumo fica na página, escondido, com um mapa igual, e
  // com o id repetido o desenho caía nele (André viu em 25/12/2026). Estado comprido (Tocantins) cabe na janela; largo (Pernambuco), usa a coluna
  async function mapaEBarras(ls, uf, rotAno, vale) {
    const alvo = el('fig'), porId = new Map(ls.map(x => [x.k || x.id, x]));
    let areas, M;
    try {
      if (uf) { M = await uma(`mapa/${uf}.json`); areas = M.m.map(x => ({ id: x[0], d: x[1], nome: x[2], pop: x[3], href: '/municipio?id=' + x[0] + '&aba=emendas' })); }
      else {
        const [br, pop] = await Promise.all([uma('mapa/BR.json'), popUf()]);
        M = br; areas = br.uf.map(([s, d]) => ({ id: s, d, nome: UFS[s], pop: pop[s], href: '/estado?uf=' + s + '&aba=emendas' }));
      }
    } catch (e) { if (vale()) alvo.innerHTML = ''; return; }
    if (!vale()) return;
    const vs = areas.map(a => { const x = porId.get(a.id); return x && a.pop ? x.emp / a.pop : 0; }), F0 = v => 'R$ ' + num(Math.round(v)), qt = P.quintos(vs, F0);
    const l = areas.map((a, i) => ({ a, v: vs[i] })).filter(x => x.v > 0).sort((x, y) => y.v - x.v), hab = p => p >= 1e6 ? `${n(p / 1e6, 1)} mi` : p >= 1000 ? `${n(Math.round(p / 1000))} mil` : n(p);
    if (!l.length) { alvo.innerHTML = ''; return; }
    alvo.innerHTML = fx(q('g fixa', 'Por habitante', `Empenhado nas emendas de ${rotAno} por habitante, em reais. Cada tom tem um quinto ${uf ? 'das cidades' : 'dos estados'}${vs.some(v => !(v > 0)) ? '; em cinza, sem registro' : ''}.${M.ampliada ? ' Fernando de Noronha aparece ampliada.' : ''}`, `<div class="mapa-em" style="max-width:${Math.min(680, Math.round(560 * M.w / M.h))}px"></div><div class="escala-cx escala-cx--claro">${qt.escala}</div>`),
      q('p', 'Mais por habitante', `Do maior valor para o menor, com a população de cada ${uf ? 'cidade' : 'estado'}`, Q.abre(l.length, 10, k => Q.bh(l.slice(0, k).map(({ a, v }) => [`${uf ? lMun(a.id, a.nome) : `<span class="com-band">${P.bandeira(a.id, 'band--fio')}${P.lEst(a.id, a.nome)}</span>`} <span class="nada">${hab(a.pop)}</span>`, F0(v), v, null]), l[0].v), { rotulo: uf ? `Mostrar as ${n(l.length)} cidades` : `Mostrar os ${l.length}`,
        pe: Q.csv(`emendas_por_habitante_${uf ? uf + '_' : ''}${rotAno.replace(/ /g, '_')}`, [...(uf ? [['Código IBGE', x => x.a.id], ['Município', x => x.a.nome]] : [['UF', x => x.a.id], ['Estado', x => x.a.nome]]), ['População', x => x.a.pop], ['Empenhado (R$)', x => reaisCsv(porId.get(x.a.id).emp)], ['Por habitante (R$)', x => reaisCsv(x.v)]], l) })));
    P.mapa(alvo.querySelector('.mapa-em'), M.w, M.h, areas.map((a, i) => { const x = porId.get(a.id); return [a.id, a.d, areas.length > 4 ? qt.tom(vs[i]) : 't5', a.href, a.nome, x ? `${R(x.emp)} empenhados<br>${F0(vs[i])} por habitante` : 'sem registro']; }), uf ? `Mapa ${P.deUf(uf)}: cada município abre a sua página` : 'Mapa do Brasil: cada estado abre a sua página', 'mapa--claro');
  }

  // por município de aplicação: vem das notas de empenho, não do arquivo de emendas, que só traz o município em parte das linhas
  async function municipios(ok, anos, rotAno, f, vale, total) {
    const alvo = el('t'), umaUf = UFS[f.uf];
    el('subCorte').textContent = 'Cidade onde o dinheiro é aplicado, segundo as notas de empenho.' + (umaUf ? '' : ' Escolha um estado para ver o mapa das cidades.') + ' Na barra, a parte escura já foi paga.';
    alvo.innerHTML = espera('os municípios');
    const [bm, ...ds] = await Promise.all([uma('busca_municipios.json'), ...anos.map(a => uma(`emendas/mun-${a}.json`))]), nomes = new Map(bm.itens.map(x => [x[0], x]));
    if (!vale()) return;
    const g = new Map();
    for (const l of ds.flatMap(d => d.linhas)) {
      if (!ok([l[5], l[2], l[1], l[4], '', l[3]])) continue;
      const k = l[0] || '-';
      let x = g.get(k);
      if (!x) g.set(k, x = { k, autores: new Set(), emp: 0, pago: 0 });
      x.autores.add(l[1]); x.emp += l[6]; x.pago += l[7];
    }
    const sem = g.get('-') || { emp: 0, pago: 0 };
    g.delete('-');
    const ls = [...g.values()].map(x => { const m = nomes.get(x.k) || [x.k, 'Município ' + x.k, '']; return { id: x.k, nome: m[1], uf: m[2], na: x.autores.size, emp: x.emp, pago: x.pago }; }), com = Q.soma(ls, 'emp');
    if (!ls.length && !sem.emp) { el('cif').innerHTML = Q.nada('Nenhuma emenda com estes filtros.'); el('subCorte').textContent = ''; el('fig').innerHTML = alvo.innerHTML = ''; return; }
    el('cif').innerHTML = `<p class="frase"><b>${Rx(com)}</b> com cidade definida, em ${plural(ls.length, 'município', 'municípios')}${total - com > 5e4 ? `, e <b>${Rx(total - com)}</b> sem cidade, dos <b>${Rx(total)}</b> empenhados em ${rotAno}` : ''}</p>`;
    alvo.innerHTML = `<div id="tMun"></div><p class="fonte">Soma das notas de empenho das emendas de ${rotAno}, emitidas até ${data(ds[ds.length - 1].ate)}. A fonte não desconta da nota o que foi anulado depois, então o valor de uma cidade pode passar um pouco do que valeu. O que ela não liga a um município fica fora da tabela, sem rateio. <a href="/sobre#municipios">Método</a></p>`;
    if (umaUf) mapaEBarras(ls, f.uf, rotAno, vale);
    const cel = celular(x => `${lMun(x.id, x.nome)} <span class="nada">${x.uf}</span>`, x => plural(x.na, 'autor', 'autores'));
    P.tabela('#tMun', { linhas: ls, nomeCsv: 'emendas_por_municipio_' + rotAno.replace(/ /g, '_'), ordenar: 'emp', dir: 'desc', limite: 20, passo: 200, vazio: 'Nenhum município com estes filtros.', contagem: k => plural(k, 'município', 'municípios'), celular: x => cel(x, ls),
      colunas: [{ id: 'nome', rot: 'Município', html: x => `${lMun(x.id, x.nome)} <span class="nada">${x.uf}</span>` }, { id: 'na', rot: 'Autores', cls: 'n', ordem: 'desc' }].concat(valores(ls)),
      csvColunas: [{ id: 'id', rot: 'Código IBGE' }, { id: 'nome', rot: 'Município' }, { id: 'uf', rot: 'UF' }, { id: 'na', rot: 'Autores' }, { id: 'emp', rot: 'Empenhado (R$)', csv: x => reaisCsv(x.emp) }, { id: 'pago', rot: 'Pago (R$)', csv: x => reaisCsv(x.pago) }] });
  }

  // empenhos e pagamentos novos: o que mudou de um arquivo diário do Portal para o seguinte
  async function novos(f, ok, vale) {
    const alvo = el('t'), [nv, r] = await Promise.all([uma('emendas/novos.json'), uma('emendas/resumo.json')]);
    if (!vale()) return;
    el('subCorte').textContent = ''; el('cif').innerHTML = '';
    const g = grupoDoFiltro(f), s = !f.partido && !f.uf && !f.area && !f.q && !f.autor && r.novos[g];
    el('fig').innerHTML = s ? fx(q('i', `<b>${Rx(s.v)}</b> em empenhos novos, de ${data(r.de).slice(0, 5)} a ${data(r.ate).slice(0, 5)}`, `Os maiores entre ${plural(s.n, 'empenho', 'empenhos')} da última semana do arquivo`, tabelaNovos(s.l))) : '';
    if (!nv.arquivos.length) { alvo.innerHTML = `<h2 class="tit2">O que mudou de um dia para o outro</h2><p class="vazio">A comparação entre dois arquivos diários do Portal aparece depois da próxima atualização do arquivo, que sai uma vez por dia.</p>`; return; }
    const its = nv.itens.filter(x => ok([x[1], x[3], x[4] == null ? -1 : x[4], x[7], x[6], -1, 0, 0, 0, 0])).map(x => ({ data: x[0], c: x[1], ano: x[2], ti: x[3], a: x[4] != null ? D.autores[x[4]] : { n: x[5] || 'Autor não informado', t: 'outro' }, loc: x[6], uf: x[7], dest: destino(x[6], x[7]), demp: x[8], dpago: x[9], nova: x[10] }));
    alvo.innerHTML = `<h2 class="tit2">O que mudou de um dia para o outro</h2><p class="sub">Diferença entre um arquivo diário do Portal e o anterior, nos últimos ${nv.dias} dias, emenda por emenda e de qualquer ano.</p><div id="tNovos"></div>`;
    const val = (rot, id) => ({ id, rot, cls: 'n', ordem: 'desc', html: x => x[id] ? `<span title="${P.reais(x[id])}">${R(x[id])}</span>` : '<span class="nada">Nada</span>', csv: x => reaisCsv(x[id]) }), cod = x => `<a class="liga" href="${portal(x.c, (D.tipos[x.ti] || [])[0])}" rel="noopener" target="_blank">${x.c}</a>`;
    P.tabela('#tNovos', { linhas: its, nomeCsv: 'emendas_empenhos_novos', ordenar: 'data', dir: 'desc', limite: 30, passo: 100, vazio: 'Nenhuma mudança com estes filtros.', contagem: k => plural(k, 'mudança', 'mudanças'),
      celular: x => Q.cel({ foto: fotoAutor(x.a), nome: nomeAutor(x.a), sub: `${esc(x.dest)}. ${cod(x)}, ${data(x.data)}`, v: R(x.demp || x.dpago), vs: x.demp ? 'empenhado' : 'pago' }),
      colunas: [{ id: 'data', rot: 'Arquivo do Portal', cls: 'nw', html: x => data(x.data), ordem: 'desc' }, { id: 'c', rot: 'Emenda', cls: 'nw', html: x => `${cod(x)}${x.nova ? '<span class="sub">nova no arquivo</span>' : ''}` },
        { id: 'autor', rot: 'Autor', v: x => x.a.n, html: x => Q.pes(fotoAutor(x.a), nomeAutor(x.a), esc(quemE(x.a))) }, { id: 'dest', rot: 'Destino' }, val('Empenho novo', 'demp'), val('Pagamento novo', 'dpago')] });
  }

  // toda a série do arquivo, por tipo
  function serieAnual() {
    const v = (a, i, k) => D.serie.filter(s => s[0] === a && s[1] === i).reduce((t, s) => t + s[k], 0), cores = P.tons('area').slice(0, 4).concat([P.cor('ponto')]), usa = D.tipos.map((t, i) => i);
    P.grafico(el('gSerie'), {
      grid: { left: 64, right: 12, top: 34, bottom: 24 }, legend: { top: 0, left: 0, itemWidth: 12, itemHeight: 10, textStyle: { fontSize: 12 } }, tooltip: { trigger: 'axis', valueFormatter: x => R(x) },
      xAxis: { type: 'category', data: D.anos.map(String), axisTick: { show: false } }, yAxis: { type: 'value', axisLabel: { formatter: x => x ? `${n(x / 1e9)} bi` : '0', fontSize: 11, color: P.cor('sec') }, splitLine: { lineStyle: { color: P.cor('track') } } },
      series: usa.map(i => ({ name: D.tipos[i][1], type: 'bar', stack: 'e', barMaxWidth: 30, itemStyle: { color: cores[i] }, data: D.anos.map(a => v(a, i, 4) || null) })),
    });
    const linhas = D.anos.flatMap(a => usa.map(i => ({ ano: a, tipo: D.tipos[i][1], n: v(a, i, 3), emp: v(a, i, 4), liq: v(a, i, 5), pago: v(a, i, 6), rap: v(a, i, 7) })).filter(x => x.emp || x.pago || x.rap));
    el('tSerie').innerHTML = `<div class="pe">${Q.csv('emendas_serie_anual', [['Ano', x => x.ano], ['Tipo', x => x.tipo], ['Emendas', x => x.n], ...CSV_VALORES.map(c => [c.rot, c.csv])], linhas)}</div>`;
  }

  // ---------- montagem ----------
  // cada troca de aba ou de filtro ganha um número: o que ainda carregava para a anterior não desenha por cima da nova
  let vezTela = 0;
  // o bloco que ainda vem tem o lugar guardado; onde há mapa, ele vem antes da tabela, que não aparece no alto para descer em seguida
  const espera = o => `<p class="carregando carregando--alto">Carregando ${o}…</p>`, comMapa = f => f.aba === 'estados' ? !f.uf : f.aba === 'municipios' && !!UFS[f.uf];
  async function desenha() {
    const f = Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()])), vez = ++vezTela, vale = () => vez === vezTela, res = !f.aba;
    el('resumo').hidden = !res; el('cortes').hidden = res;
    if (!res && !el('t').innerHTML) el(comMapa(f) ? 'fig' : 't').innerHTML = espera('as emendas');
    try { await (res ? resumo(f, el('resumo'), vale) : tabelas(f, f.aba, el('t'), vale)); } catch (e) { if (vale()) { el('fig').innerHTML = ''; P.falha(el(res ? 'resumo' : 't'), e, 'as emendas'); } }
  }
  const muda = () => { P.params(Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()]))); desenha(); };

  async function iniciar() {
    const alvo = el('emendas');
    try { D = await json('emendas/painel.json'); } catch (e) { P.falha(alvo, e, 'as emendas'); return; }
    ult = D.anos_detalhe[D.anos_detalhe.length - 1];
    vez = D.anos_detalhe.includes(D.ano) ? D.ano : ult;      // no começo do ano, o orçamento novo quase não tem empenho: abre no que terminou
    const partidos = [...new Set(D.autores.filter(a => a.pid && a.partido).map(a => a.partido))].sort((a, b) => part(a).localeCompare(part(b), 'pt-BR'));
    alvo.className = 'fch';
    alvo.innerHTML = `<div id="resumo"><p class="carregando">Carregando as emendas…</p></div>
      <div id="cortes" hidden><form class="filtros" id="f">
        <label class="campo"><span>Ano da emenda</span><select class="sel" name="ano">${D.anos_detalhe.slice().reverse().map(a => `<option value="${a === vez ? '' : a}">${a}</option>`).join('')}<option value="todos">${D.anos_detalhe[0]} a ${ult}</option></select></label>
        <label class="campo"><span>Tipo</span><select class="sel" name="tipo"><option value="">Todos</option><option value="ind">Individuais (as duas)</option>${D.tipos.map(t => `<option value="${t[0]}">${esc(t[1])}</option>`).join('')}</select></label>
        <label class="campo"><span>Casa do autor</span><select class="sel" name="casa"><option value="">Todas</option><option value="camara">Câmara</option><option value="senado">Senado</option></select></label>
        <label class="campo"><span>Partido atual</span><select class="sel" name="partido"><option value="">Todos</option>${partidos.map(p => `<option value="${esc(p)}">${esc(part(p))}</option>`).join('')}</select></label>
        <label class="campo"><span>Estado do destino</span><select class="sel" name="uf"><option value="">Todos</option>${Object.entries(UFS).map(([s, nome]) => `<option value="${s}">${nome}</option>`).join('')}<option value="-">Nacional, região ou exterior</option></select></label>
        <label class="campo"><span>Área</span><select class="sel" name="area"><option value="">Todas</option>${D.funcoes.map((x, i) => `<option value="${i}">${esc(x)}</option>`).join('')}</select></label>
        <label class="campo campo--larga"><span>Autor ou código</span><input class="inp" name="q" type="search" placeholder="Nome ou código"></label>
        <input type="hidden" name="autor"><input type="hidden" name="aba"><button class="lnk" type="button" id="limpa">Limpar filtros</button>
      </form><div class="sel-autor" id="autorSel" hidden></div><div id="cif"></div><p class="sub" id="subCorte"></p><div id="fig"></div><div id="t"></div><div id="notas">${notas()}</div></div>`;
    form = el('f');
    Object.keys(PADRAO).forEach(k => { form.elements[k].value = P.param(k, PADRAO[k]); });
    if (form.elements.ano.selectedIndex < 0) form.elements.ano.value = '';
    // endereço antigo, de antes do Resumo: com filtro e sem aba, abre a tabela por autor
    if (!form.elements.aba.value && ['partido', 'uf', 'area', 'q', 'autor'].some(k => form.elements[k].value)) { form.elements.aba.value = 'autores'; P.params({ aba: 'autores' }); }
    form.oninput = form.onchange = muda;
    form.onsubmit = ev => ev.preventDefault();
    P.filtros(form);
    P.aoTrocarAba(aba => { form.elements.aba.value = aba; if (!aba) ['partido', 'uf', 'area', 'q', 'autor'].forEach(k => { form.elements[k].value = ''; }); muda(); });
    el('limpa').onclick = () => { Object.keys(PADRAO).forEach(k => { if (k !== 'aba') form.elements[k].value = ''; }); muda(); };
    el('resumo').addEventListener('click', ev => {
      const a = ev.target.closest('[data-ano]'), t = ev.target.closest('[data-tipo]'), o = ev.target.closest('[data-ordem]');
      if (!a && !t && !o) return;
      if (o) ordem = o.dataset.ordem;
      if (a) form.elements.ano.value = +a.dataset.ano === vez ? '' : a.dataset.ano;
      if (t) { const g = Object.assign({ tipo: '', casa: '' }, GRUPO[t.dataset.tipo][2]); form.elements.tipo.value = g.tipo; form.elements.casa.value = g.casa; }
      const volta = a ? `[data-ano="${a.dataset.ano}"]` : o ? `[data-ordem="${o.dataset.ordem}"]` : `[data-tipo="${t.dataset.tipo}"]`;
      P.params({ ordem, ano: form.elements.ano.value, tipo: form.elements.tipo.value, casa: form.elements.casa.value });
      desenha().then(() => { const b = el('resumo').querySelector(volta); if (b) b.focus({ preventScroll: true }); });
    });
    desenha();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
