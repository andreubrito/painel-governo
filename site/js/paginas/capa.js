/* Capa: a busca, o dia num quadro de contorno fino, dois blocos grandes (Governo Federal e Congresso) e quatro menores à direita (Emendas,
   Estados e municípios, STF e Briefing); depois a lista de quem usa e os estados. Os números vêm de capa.json, mapa/novos.json e hoje.json, e as
   frases são montadas aqui, por regra fixa. As exceções são a nota do dia (nota.json) e o título do briefing (briefing.json), escritos por IA
   fora do site e conferidos (ferramentas/nota e ferramentas/briefing). */
(function () {
  'use strict';
  const { esc, json, data, diaSemana, lProp } = P, { n, R, pc, plural, part, lk, lMun, lPar, cols, pontos } = Q;
  const el = id => document.getElementById(id);
  const SETA = '<svg viewBox="0 0 7 12" aria-hidden="true"><path d="M1 1l5 5-5 5"/></svg>';
  const curta = d => data(d).slice(0, 5);
  const porta = (id, forte, frase, fig, leg) => { const [a, b, c, d] = ['strong', 'p', '.porta__fig', '.porta__leg'].map(s => el(id).querySelector(s)); a.innerHTML = forte; b.innerHTML = frase; c.innerHTML = fig; if (d) d.innerHTML = leg; };
  const semDado = id => porta(id, '', 'Dados indisponíveis nesta atualização. Veja a <a href="/dados">saúde dos dados</a>.', '', '');

  // ---------- os dois blocos grandes ----------
  function governo(g) {
    if (!g) return semDado('pGoverno');
    const [aut, , pago] = g.livre, troca = g.trocas && g.assume && P.hojeISO() <= g.assume;
    porta('pGoverno', R(aut), `de dinheiro livre nos ministérios em ${g.ano}, fora o gasto obrigatório. ${pc(100 * pago / aut, 0)} já pagos.`,
      Q.bh(g.maiores.map(([slug, nome, a, p]) => [lk(`/ministerio?id=${slug}&aba=orcamento`, esc(nome)), R(a), a, p])),
      `Os ${n(g.maiores.length)} maiores, em gasto livre e Novo PAC. A parte escura já foi paga.${troca ? ` Em ${curta(g.assume)}, <a href="/governo?troca=1#lista">${n(g.trocas)} dos ${n(g.pastas)} ministérios trocam de ministro</a>.` : ''}`);
  }
  function congresso(c) {
    if (!c || !c.deputados.length) return semDado('pCongresso');
    const l = c.deputados.map(([id, nome, partido, uf, gov]) => ({ id, nome, partido, uf, gov })), g = l.filter(x => x.gov >= 50).length, fora = c.total - l.length;
    porta('pCongresso', `${n(g)}<small> de ${n(l.length)}</small>`, `deputados votaram com o governo em pelo menos metade das votações desde 2023.`,
      Q.nuvem(l, { v: x => x.gov, forte: x => x.gov >= 50, faixa: 5, lado: 2, W: 320, H: 214, eixo: [0, 50, 100], alt: 'Cada ponto é um deputado, da esquerda para a direita conforme a parte das votações em que acompanhou o governo' }),
      `Cada ponto é um deputado, pela parte das votações em que acompanhou o governo.${fora ? ` ${plural(fora, 'deputado tem', 'deputados têm')} menos de ${c.minimo} votações e ${fora === 1 ? 'fica' : 'ficam'} de fora.` : ''}`);
  }

  // ---------- os quatro menores: o número, uma frase e um desenho pequeno; o título leva à área ----------
  function emendas(e) {
    if (!e || !e.serie.length) return semDado('pEmendas');
    const [ano, emp, pago] = e.serie.find(x => x[0] === e.ano) || e.serie[e.serie.length - 1];
    porta('pEmendas', R(emp), `empenhados em ${ano}, ${pc(100 * pago / emp, 0)} já pagos. As colunas começam em ${e.serie[0][0]}.`,
      cols(e.serie.map(([a, x, y]) => [a, x, Math.min(x, y), `<b>${a}</b><br>${R(x)} empenhados<br>${R(y)} pagos`]), 72, { rot: 0, alt: `Emendas empenhadas por ano, em bilhões de reais: ${e.serie.map(x => `${x[0]}, ${n(x[1] / 1e9, 0)}`).join('; ')}` }));
  }
  function cidades(c, m) {
    if (!c) return semDado('pCidades');
    if (!m || !m.pontos.length) return porta('pCidades', n(c.municipios), 'municípios brasileiros, cada um com a sua página.', '');
    const mx = m.novos.length ? m.novos[0][2] : 1; let d = '';   // h.01: ver pontos(), em pecas.js
    for (let i = 0; i < m.pontos.length; i += 2) d += `M${m.pontos[i]} ${m.pontos[i + 1]}h.01`;
    // do menor para o maior: o maior valor fica por cima
    const g = m.novos.slice().reverse().map(([x, y, v, nome, uf, id]) => `<a href="/municipio?id=${id}" tabindex="-1" aria-label="${esc(nome)}"><circle class="nv" cx="${x}" cy="${y}" r="${(4 + 18 * Math.sqrt(v / mx)).toFixed(1)}" data-d="${esc(`<b>${esc(nome)} (${uf})</b><br>${R(v)} empenhados`)}"/></a>`).join('');
    porta('pCidades', m.novos.length ? `${n(m.municipios)}<small> de ${n(c.municipios)}</small>` : n(c.municipios),
      m.novos.length ? `municípios receberam ${R(m.com)} em emendas novas de ${curta(m.de)} a ${curta(m.ate)}.` : 'municípios brasileiros, cada um com a sua página.',
      `<svg class="pt br" viewBox="0 0 ${m.w} ${m.h}" role="group" aria-label="Mapa do Brasil em que cada ponto é um município; os destacados receberam empenho novo de emenda"><path class="c" stroke-width="7" d="${d}"/>${g}</svg>`);
  }
  const DECIDIU = { derrubou: 'Derrubou', omissao: 'Viu omissão', suspendeu: 'Suspendeu', leitura: 'Fixou a leitura', manteve: 'Manteve', outro: 'Outros' };
  function supremo(s) {
    if (!s) return semDado('pSupremo');
    porta('pSupremo', n(s.acoes), `${s.acoes === 1 ? 'ação julgada' : 'ações julgadas'} em ${s.ano} sobre normas federais.`,
      `<ul>${s.por.slice(0, 4).map(([r, q]) => `<li><a href="/congresso/supremo?resultado=${r}"><span>${esc(DECIDIU[r] || r)}</span><b>${n(q)}</b></a></li>`).join('')}</ul>`);
  }
  // a edição da manhã, ou a última que houver, com a data dela
  function briefing(b) {
    const cx = el('pBriefing').querySelector('p');
    if (!b || !b.dia || !b.t) { cx.textContent = 'As notícias do dia, reunidas toda manhã. Nenhuma edição guardada agora.'; return; }
    const k = P.faltam(b.dia), quando = k === 0 ? '' : k === -1 ? 'Edição de ontem. ' : `Edição de ${curta(b.dia)}. `;
    cx.outerHTML = `<p class="porta__man"><a href="/briefing">${esc(b.t)}</a></p><p class="porta__pe">${quando}${plural(b.n, 'notícia', 'notícias')} de ${plural(b.veiculos, 'veículo', 'veículos')}, às ${esc(P.hora(b.hora))}.</p>`;
  }
  function estados(c) {
    if (!c) return;
    el('capaUfs').innerHTML = c.estados.map(([uf, nome]) => lk('/estado?uf=' + uf, P.bandeira(uf, 'band--fio') + esc(nome))).join('');
  }

  // ---------- hoje: um quadro só, com três assuntos de lugar fixo e título: o que vem (sessões e prazos), o que é novo e as emendas ----------
  // cada linha é [quando, o quê, o que houve, vence já]: a data numa coluna, o nome em cima e o que houve embaixo, em cinza; até três por assunto
  const CASA = { camara: 'Câmara', senado: 'Senado', congresso: 'Congresso' }, PLENARIO = { camara: 'Plenário da Câmara', senado: 'Plenário do Senado', congresso: 'Congresso Nacional' };
  function quando(d, hoje) {
    const k = Math.round((new Date(d + 'T12:00') - new Date(hoje + 'T12:00')) / 864e5);
    return k === 0 ? 'Hoje' : k === -1 ? 'Ontem' : k === 1 ? 'Amanhã' : k > -7 && k < 7 ? P.maiuscula(diaSemana(d)).replace('-feira', '') : curta(d);
  }
  // as duas próximas datas com prazo, sempre: a que tem uma matéria só diz qual é; a que tem várias leva à lista do dia
  function prazos(h) {
    const l = ((h.quadro || {}).dias || []).filter(x => x[0] >= h.hoje && (x[1] === 'mp' || x[1] === 'sancao')), FIM = { mp: 'no fim da validade', sancao: 'no último dia para sanção' }, NOME = { mp: ['medida provisória', 'medidas provisórias'], sancao: ['projeto', 'projetos'] };
    return [...new Set(l.map(x => x[0]))].sort().slice(0, 2).map(d => {
      const g = l.filter(x => x[0] === d), k = P.faltam(d), [, tipo, id, chave] = g[0], num = (id || '').replace(/ \(.*$/, ''), dia = [k === 0 ? 'Hoje' : k === 1 ? 'Amanhã' : curta(d)];
      if (g.length === 1) return [...dia, chave ? lProp(chave, num || undefined) : esc(num || 'Matéria'), FIM[tipo], k <= 1];
      const [a, b] = ['mp', 'sancao'].map(t => [t, g.filter(x => x[1] === t).length]).filter(x => x[1]).map(([t, q]) => [`<a href="/congresso?dia=${d}#vence">${plural(q, ...NOME[t])}</a>`, FIM[t]]);
      return [...dia, a[0], a[1] + (b ? ` e ${b.join(' ')}` : ''), k <= 1];
    });
  }
  // a nota do dia abre o quadro. Só entra a de hoje: sem nota, com a de outro dia ou malfeita, o quadro fica como sempre foi. O texto vai escapado, e
  // a ligação só leva a página do site ou a agência oficial
  const AGENCIA = /^https:\/\/(?:www\.camara\.leg\.br|www12\.senado\.leg\.br|agenciagov\.ebc\.com\.br|agenciabrasil\.ebc\.com\.br|www\.gov\.br\/agu)\//;
  function nota(t) {
    try {
      if (!t || t.dia !== P.hojeISO() || !t.frases.length) return '';
      const liga = ([a, u]) => /^\/(?!\/)/.test(u) ? `<a href="${esc(u)}">${esc(a)}</a>` : AGENCIA.test(u) ? `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(a)}</a>` : esc(a);
      return `<section class="agora__nota" aria-label="Nota do dia"><p>${t.frases.map(f => f.map(x => typeof x === 'string' ? esc(x) : liga(x)).join('')).join(' ')}</p><p>Escrita às ${esc(P.hora(t.hora))}. <a href="/sobre#nota-do-dia">Como é feita</a></p></section>`;
    } catch (e) { return ''; }
  }
  function hoje(h, t) {
    const recesso = h.recesso && h.hoje >= h.recesso.inicio && h.hoje < h.recesso.fim, A = prazos(h), B = [], C = [], sess = (h.pauta_hoje || []).filter(e => e.plenario), onde = e => esc(PLENARIO[e.casa] || e.orgao_nome || e.orgao);
    if (sess.length === 1) A.unshift([esc(P.hora(sess[0].hora) || 'Hoje'), esc(sess[0].tipo || 'Sessão'), onde(sess[0])]);
    else if (sess.length) A.unshift(['Hoje', `${n(sess.length)} sessões de Plenário`, sess.map(e => `${CASA[e.casa] || onde(e)}${e.hora ? `, ${esc(P.hora(e.hora))}` : ''}`).join('; ')]);
    (h.mpvs_novas || []).forEach(m => B.push([quando(m.data, h.hoje), lProp(m.chave), 'medida provisória nova']));
    // votações de Plenário: uma linha por projeto em cada Casa, com o que ficou decidido sobre ele, na mesma frase das outras telas
    Q.porProjeto((h.votacoes || []).filter(v => v.prop && v.res)).sort((a, b) => b.data.localeCompare(a.data) || (a.k || 0) - (b.k || 0)).forEach(v => {
      B.push([quando(v.data, h.hoje), lProp(v.prop, v.rot), `${v.ap ? `${esc(v.ap)}, ` : ''}${v.casa === 'camara' ? 'na Câmara' : 'no Senado'}: ${esc(Q.minuscula((v.fim || [])[1] || Q.resultado(v)))}`]);
    });
    (h.mudancas || []).forEach(m => B.push([quando(m.data, h.hoje), lPar(m.id, m.nome), Q.minuscula(Q.trocou(m))]));
    (h.andamentos || []).filter(a => a.nivel === 'alto').forEach(a => B.push([quando(a.data.slice(0, 10), h.hoje), lProp(a.chave), esc(P.frase(a.rotulo).toLowerCase())]));
    const e = h.emendas, m = h.municipios && h.municipios.empenhos;
    if (e && !e.sem_comparacao && (e.d_pago > 0 || e.d_empenhado > 0)) {
      const [a, b] = [e.d_pago > 0 && `${R(e.d_pago)} pagos`, e.d_empenhado > 0 && `${R(e.d_empenhado)} empenhados`].filter(Boolean);
      C.push([curta(e.data_arquivo), `<a href="/emendas">${a}</a>`, b ? `e ${b}` : '']);
    }
    if (m && m.n) {
      const t = m.top[0];
      C.push([`${m.de.slice(0, 7) === m.ate.slice(0, 7) ? +m.de.slice(8, 10) : curta(m.de)} a ${curta(m.ate)}`, `<a href="/emendas?aba=novos">${plural(m.n, 'empenho', 'empenhos')}, ${R(m.com + m.sem)}</a>`, t ? `Quem mais recebeu: ${lMun(t[0], t[1])} (${t[2]}), ${R(t[3])}` : '']);
    }
    const dia = new Date(h.hoje + 'T12:00:00').toLocaleDateString('pt-BR', { day: 'numeric', month: 'long' });
    const fim = h.recesso && new Date(h.recesso.fim + 'T12:00:00').toLocaleDateString('pt-BR', { day: 'numeric', month: 'long' }).replace(/^1 de/, '1º de');
    const linha = [recesso && `Congresso em recesso até ${fim}`, h.coleta && `Dados de ${curta(h.coleta)}`].filter(Boolean).join('. ');
    // o assunto sem nada no dia diz isso, em vez de sumir: cada um fica sempre no mesmo lugar
    const ate = (h.quadro || {}).ate, tres = [['Sessões e prazos', A, `Nenhuma sessão de Plenário hoje nem prazo${ate ? ` até ${curta(ate)}` : ' à vista'}.`], ['Novo no Congresso', B, `Nenhuma votação, medida provisória ou troca de partido desde ${curta(h.desde || h.hoje)}.`], ['Emendas', C, 'Sem valor novo nesta atualização.']];
    el('capaHoje').innerHTML = `<header><h2>Hoje, ${dia}</h2>${linha ? `<p>${linha}</p>` : ''}<a href="/congresso">Ver o dia completo</a></header>${nota(t)}`
      + tres.map(([tit, l, nada]) => `<div><h3>${tit}</h3>${l.length ? `<ul>${l.slice(0, 3).map(([a, b, c, ja]) => `<li${ja ? ' class="ja"' : ''}><span>${a}</span><span><b>${b}</b>${c ? `<small>${c}</small>` : ''}</span></li>`).join('')}</ul>` : `<p>${nada}</p>`}</div>`).join('');
  }

  // ---------- sua lista: o que a pessoa acompanha, guardado no navegador ----------
  const ONDE = { parlamentar: '/parlamentar?id=', partido: '/partido?sigla=', proposicao: '/proposicao?id=', municipio: '/municipio?id=', estado: '/estado?uf=', ministerio: '/ministerio?id=' };
  function lista() {
    const l = P.lista().filter(x => ONDE[x.tipo]);
    if (!l.length) return;
    el('capaItens').innerHTML = l.map(x => lk(ONDE[x.tipo] + encodeURIComponent(x.id), (x.tipo === 'estado' ? P.bandeira(x.id, 'band--fio') : '') + esc(x.tipo === 'partido' ? P.partido(x.id) : x.rotulo || x.id))).join('');
    el('capaLista').hidden = false;
  }

  function iniciar() {
    lista();
    document.querySelectorAll('.porta__ir a, .portas__lado h2 a').forEach(a => a.insertAdjacentHTML('beforeend', SETA));
    const saude = json('saude.json').then(s => Object.keys(s.fontes).filter(k => !s.fontes[k].ok)).catch(() => []);
    json('capa.json').then(async c => {
      governo(c.governo); congresso(c.congresso); emendas(c.emendas); supremo(c.supremo); estados(c.cidades);
      cidades(c.cidades, await json('mapa/novos.json').catch(() => null));
      const fs = [...new Set(['governo', 'congresso', 'emendas', 'cidades', 'supremo'].flatMap(k => (c[k] && c[k].fonte && c[k].fonte.fontes) || []))];
      const f = await saude;
      el('capaFonte').innerHTML = `${f.length ? `${f.length > 2 ? `${n(f.length)} fontes ficaram fora da última atualização` : `Fora da última atualização: ${f.map(k => esc(P.FONTES[k] || k)).join(' e ')}`}. Vale o último dado bom. <a href="/dados">Detalhes</a><br>` : ''}Fontes: ${esc(fs.join(', '))} e Congresso Nacional (prazos). A data de cada uma está na <a href="/dados">saúde dos dados</a>. Malha municipal do IBGE. Bandeiras: Wikimedia Commons, domínio público.`;
    }).catch(e => P.falha('#capaAviso', e, 'os números da capa'));
    json('briefing.json').then(briefing, () => briefing(null));
    // o quadro não espera a nota por mais de três segundos
    const daNota = Promise.race([json('nota.json').catch(() => null), new Promise(ok => setTimeout(ok, 3000, null))]);
    json('hoje.json').then(P.noDia).then(async h => hoje(h, await daNota)).catch(e => P.falha('#capaHoje', e, 'o dia de hoje'));
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
