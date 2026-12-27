/* Capa: a busca, o dia em uma faixa pequena e os três painéis (Congresso, Emendas, Estados e municípios), do mesmo tamanho;
   depois a lista de quem usa e os estados. Os números vêm de capa.json, mapa/novos.json e hoje.json. As frases são montadas aqui,
   por regra fixa; nenhum texto é gerado por IA. */
(function () {
  'use strict';
  const { esc, json, data, diaSemana, lProp } = P, { n, R, pc, plural, part, lk, lMun, lPar, cols, pontos } = Q;
  const el = id => document.getElementById(id);
  const SETA = '<svg viewBox="0 0 7 12" aria-hidden="true"><path d="M1 1l5 5-5 5"/></svg>';
  const curta = d => data(d).slice(0, 5);
  const porta = (id, forte, frase, fig, leg) => { const [a, b, c, d] = ['strong', 'p', '.porta__fig', '.porta__leg'].map(s => el(id).querySelector(s)); a.innerHTML = forte; b.innerHTML = frase; c.innerHTML = fig; d.innerHTML = leg; };
  const semDado = id => porta(id, '', 'Dados indisponíveis nesta atualização. Veja a <a href="/dados">saúde dos dados</a>.', '', '');

  // ---------- os três painéis ----------
  function congresso(c) {
    if (!c || !c.deputados.length) return semDado('pCongresso');
    const l = c.deputados.map(([id, nome, partido, uf, gov]) => ({ id, nome, partido, uf, gov })), g = l.filter(x => x.gov >= 50).length, fora = c.total - l.length;
    porta('pCongresso', `${n(g)}<small>de ${n(l.length)}</small>`, `deputados votaram com o governo em pelo menos metade das votações desde 2023.`,
      Q.nuvem(l, { v: x => x.gov, forte: x => x.gov >= 50, faixa: 5, lado: 2, W: 320, H: 214, eixo: [0, 50, 100], alt: 'Cada ponto é um deputado, da esquerda para a direita conforme a parte das votações em que acompanhou o governo' }),
      `Cada ponto é um deputado, pela parte das votações em que acompanhou o governo.${fora ? ` ${plural(fora, 'deputado tem', 'deputados têm')} menos de ${c.minimo} votações e ${fora === 1 ? 'fica' : 'ficam'} de fora.` : ''}`);
  }
  function emendas(e) {
    if (!e || !e.serie.length) return semDado('pEmendas');
    const [ano, emp, pago] = e.serie.find(x => x[0] === e.ano) || e.serie[e.serie.length - 1];
    porta('pEmendas', R(emp), `empenhados em ${ano}. ${pc(100 * pago / emp, 0)} desse valor já foi pago.`,
      cols(e.serie.map(([a, x, y]) => [a, x, Math.min(x, y), `<b>${a}</b><br>${R(x)} empenhados<br>${R(y)} pagos`]), 226, { topo: v => n(v / 1e9, 0), alt: `Emendas empenhadas por ano, em bilhões de reais: ${e.serie.map(x => `${x[0]}, ${n(x[1] / 1e9, 0)}`).join('; ')}` }),
      `Em bilhões de reais. A parte escura já foi paga. ${esc(e.fonte.fontes[0])}${e.arquivo ? `, arquivo de ${data(e.arquivo)}` : ''}.`);
  }
  function cidades(c, m) {
    if (!c) return semDado('pCidades');
    if (!m || !m.pontos.length) return porta('pCidades', n(c.municipios), 'municípios brasileiros, cada um com a sua página.', '', '');
    const mx = m.novos.length ? m.novos[0][2] : 1; let d = '';
    for (let i = 0; i < m.pontos.length; i += 2) d += `M${m.pontos[i]} ${m.pontos[i + 1]}h0`;
    // do menor para o maior: o maior valor fica por cima
    const g = m.novos.slice().reverse().map(([x, y, v, nome, uf, id]) => `<a href="/municipio?id=${id}" tabindex="-1" aria-label="${esc(nome)}"><circle class="nv" cx="${x}" cy="${y}" r="${(5 + 17 * Math.sqrt(v / mx)).toFixed(1)}" data-d="${esc(`<b>${esc(nome)} (${uf})</b><br>${R(v)} empenhados`)}"/></a>`).join('');
    porta('pCidades', m.novos.length ? `${n(m.municipios)}<small>de ${n(c.municipios)}</small>` : n(c.municipios),
      m.novos.length ? `municípios receberam empenho novo de emenda entre ${curta(m.de)} e ${curta(m.ate)}, ${R(m.com)}.` : 'municípios brasileiros, cada um com a sua página.',
      `<svg class="pt br" viewBox="0 0 ${m.w} ${m.h}" role="group" aria-label="Mapa do Brasil em que cada ponto é um município; os destacados receberam empenho novo de emenda"><path class="c" stroke-width="7" d="${d}"/>${g}</svg>`,
      m.novos.length ? `Cada ponto é um município. Os coloridos receberam; quanto maior, mais dinheiro.${m.sem > 0 ? ` Outros ${R(m.sem)} da semana não têm cidade definida.` : ''}` : 'Cada ponto é um município.');
  }
  function estados(c) {
    if (!c) return;
    el('capaUfs').innerHTML = c.estados.map(([uf, nome]) => lk('/estado?uf=' + uf, P.bandeira(uf, 'band--fio') + esc(nome))).join('');
  }

  // ---------- hoje: uma coluna para cada painel, dois itens em cada uma (três em dia de sessão ou de medida provisória nova) ----------
  const CASA = { camara: 'Câmara', senado: 'Senado', congresso: 'Congresso' }, PLENARIO = { camara: 'Plenário da Câmara', senado: 'Plenário do Senado', congresso: 'Congresso Nacional' };
  function quando(d, hoje) {
    const k = Math.round((new Date(d + 'T12:00') - new Date(hoje + 'T12:00')) / 864e5);
    return k === 0 ? 'Hoje' : k === -1 ? 'Ontem' : k === 1 ? 'Amanhã' : k > -7 && k < 7 ? P.maiuscula(diaSemana(d)).replace('-feira', '') : curta(d);
  }
  // as duas próximas datas com prazo, sempre: a que tem uma matéria só diz qual é; a que tem várias leva à lista do dia
  function prazos(h) {
    const l = ((h.quadro || {}).dias || []).filter(x => x[0] >= h.hoje && (x[1] === 'mp' || x[1] === 'sancao')), FIM = { mp: 'no fim da validade', sancao: 'no último dia para sanção ou veto' }, NOME = { mp: ['medida provisória', 'medidas provisórias'], sancao: ['projeto', 'projetos'] };
    return [...new Set(l.map(x => x[0]))].sort().slice(0, 2).map(d => {
      const g = l.filter(x => x[0] === d), k = P.faltam(d), [, tipo, id, chave] = g[0], num = (id || '').replace(/ \(.*$/, '');
      const um = () => `${chave ? lProp(chave, num || undefined) : esc(num || 'Matéria')}, ${tipo === 'mp' ? 'fim da validade' : 'último dia para sanção ou veto'}`;
      const varias = () => ['mp', 'sancao'].map(t => [t, g.filter(x => x[1] === t).length]).filter(x => x[1]).map(([t, q]) => `<a href="/congresso?dia=${d}#vence">${plural(q, ...NOME[t])}</a> ${FIM[t]}`).join(' e ');
      return [k === 0 ? 'Hoje' : k === 1 ? 'Amanhã' : curta(d), g.length === 1 ? um() : varias(), k <= 1];
    });
  }
  function hoje(h) {
    const recesso = h.recesso && h.hoje >= h.recesso.inicio && h.hoje < h.recesso.fim, A = prazos(h), B = [], C = [], sess = (h.pauta_hoje || []).filter(e => e.plenario), onde = e => esc(PLENARIO[e.casa] || e.orgao_nome || e.orgao);
    if (sess.length === 1) A.unshift([esc(P.hora(sess[0].hora) || 'Hoje'), `${esc(sess[0].tipo || 'Sessão')} no ${onde(sess[0])}`]);
    else if (sess.length) A.unshift(['Hoje', `Sessões: ${sess.map(e => `${onde(e)}${e.hora ? `, ${esc(P.hora(e.hora))}` : ''}`).join('; ')}`]);
    (h.mpvs_novas || []).forEach(m => A.push([quando(m.data, h.hoje), `${lProp(m.chave)}, medida provisória nova`]));
    // votações de plenário: uma por proposição, a mais nova e, no mesmo dia, a que mais decide (o texto antes do destaque e do requerimento)
    const vistas = new Set(), ordem = ['turno2', 'texto', 'emendas_senado', 'texto_base', 'turno1', 'redacao', 'urgencia', 'destaque', 'emenda'], peso = v => { const i = ordem.indexOf(v.tp); return i < 0 ? 99 : i; };
    (h.votacoes || []).filter(v => v.prop && v.res).sort((a, b) => b.data.localeCompare(a.data) || peso(a) - peso(b)).forEach(v => {
      if (vistas.has(v.prop)) return; vistas.add(v.prop);
      B.push([quando(v.data, h.hoje), `${CASA[v.casa]} ${Q.decidiu(v)}`]);
    });
    (h.mudancas || []).forEach(m => B.push([quando(m.data, h.hoje), (t => `${lPar(m.id, m.nome)} ${t[0].toLowerCase()}${t.slice(1)}`)(Q.trocou(m))]));
    (h.andamentos || []).filter(a => a.nivel === 'alto').forEach(a => B.push([quando(a.data.slice(0, 10), h.hoje), `${lProp(a.chave)}, ${esc(P.frase(a.rotulo).toLowerCase())}`]));
    const e = h.emendas, m = h.municipios && h.municipios.empenhos;
    if (e && !e.sem_comparacao && (e.d_pago > 0 || e.d_empenhado > 0)) C.push([curta(e.data_arquivo), `<a href="/emendas">${[e.d_pago > 0 ? `${R(e.d_pago)} pagos` : '', e.d_empenhado > 0 ? `${R(e.d_empenhado)} empenhados` : ''].filter(Boolean).join(' e ')}</a> em emendas`]);
    if (m && m.n) {
      const t = m.top[0];
      C.push([`${m.de.slice(0, 7) === m.ate.slice(0, 7) ? +m.de.slice(8, 10) : curta(m.de)} a ${curta(m.ate)}`, `<a href="/emendas?aba=novos">${n(m.n)} empenhos de emenda</a>, ${R(m.com + m.sem)}${t ? `. A cidade que mais recebeu: ${lMun(t[0], t[1])} (${t[2]}), ${R(t[3])}` : ''}`]);
    }
    const alto = sess.length || (h.mpvs_novas || []).length ? 3 : 2, sobra = [...A.slice(alto), ...B.slice(alto), ...C.slice(alto)];
    let cols3 = [A, B, C].map(x => x.slice(0, alto));
    cols3.forEach(x => { while (x.length < 2 && sobra.length) x.push(sobra.shift()); });
    // num dia fraco (o recesso), o que há começa da esquerda, sem coluna vazia no meio
    if (cols3.some(x => !x.length)) { const t = cols3.flat(), k = t.length > 3 ? 2 : 1; cols3 = [0, 1, 2].map(i => t.slice(i * k, i * k + k)); }
    const dia = new Date(h.hoje + 'T12:00:00').toLocaleDateString('pt-BR', { day: 'numeric', month: 'long' });
    const fim = h.recesso && new Date(h.recesso.fim + 'T12:00:00').toLocaleDateString('pt-BR', { day: 'numeric', month: 'long' }).replace(/^1 de/, '1º de');
    const nota = [recesso && `Congresso em recesso até ${fim}`, h.coleta && `Dados de ${curta(h.coleta)}`].filter(Boolean).join('. ');
    el('capaHoje').innerHTML = `<header><h2>Hoje, ${dia}${nota ? ` <span>${nota}</span>` : ''}</h2><a href="/congresso">Ver o dia completo</a></header>`
      + (cols3.some(x => x.length) ? cols3.map(x => `<div><ul>${x.map(([a, b, ja]) => `<li${ja ? ' class="ja"' : ''}><span>${a}</span><span>${b}</span></li>`).join('')}</ul></div>`).join('') : '<div>Nenhum prazo, sessão ou andamento de peso para hoje.</div>');
  }

  // ---------- sua lista: o que a pessoa acompanha, guardado no navegador ----------
  const ONDE = { parlamentar: '/parlamentar?id=', partido: '/partido?sigla=', proposicao: '/proposicao?id=', municipio: '/municipio?id=', estado: '/estado?uf=' };
  function lista() {
    const l = P.lista().filter(x => ONDE[x.tipo]);
    if (!l.length) return;
    el('capaItens').innerHTML = l.map(x => lk(ONDE[x.tipo] + encodeURIComponent(x.id), (x.tipo === 'estado' ? P.bandeira(x.id, 'band--fio') : '') + esc(x.tipo === 'partido' ? P.partido(x.id) : x.rotulo || x.id))).join('');
    el('capaLista').hidden = false;
  }

  function iniciar() {
    lista();
    document.querySelectorAll('.porta__ir a').forEach(a => a.insertAdjacentHTML('beforeend', SETA));
    const saude = json('saude.json').then(s => Object.keys(s.fontes).filter(k => !s.fontes[k].ok)).catch(() => []);
    json('capa.json').then(async c => {
      congresso(c.congresso); emendas(c.emendas); estados(c.cidades);
      cidades(c.cidades, await json('mapa/novos.json').catch(() => null));
      const fs = [...new Set(['congresso', 'emendas', 'cidades'].flatMap(k => (c[k] && c[k].fonte && c[k].fonte.fontes) || []))];
      const f = await saude;
      el('capaFonte').innerHTML = `${f.length ? `${f.length > 2 ? `${n(f.length)} fontes ficaram fora da última atualização` : `Fora da última atualização: ${f.map(k => esc(P.FONTES[k] || k)).join(' e ')}`}. Vale o último dado bom. <a href="/dados">Detalhes</a><br>` : ''}Fontes: ${esc(fs.join(', '))} e Congresso Nacional (prazos). A data de cada uma está na <a href="/dados">saúde dos dados</a>. Malha municipal do IBGE. Bandeiras: Wikimedia Commons, domínio público.`;
    }).catch(e => P.falha('#capaAviso', e, 'os números da capa'));
    json('hoje.json').then(P.noDia).then(hoje).catch(e => P.falha('#capaHoje', e, 'o dia de hoje'));
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
