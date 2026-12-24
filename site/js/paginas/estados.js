/* Estados: o mapa do país em oito medidas com a ordem dos estados ao lado, quem foi eleito governador, as cinco regiões e os 27 em números */
(function () {
  'use strict';
  const { esc, json, num, lEst, lPart, data, UFS } = P;
  const { R, pc, fx, q, part } = Q;
  const REGIOES = ['Norte', 'Nordeste', 'Sudeste', 'Sul', 'Centro-Oeste'], POSSE = '2027-01-06';   // Emenda Constitucional 111/2021
  const el = id => document.getElementById(id), soma = (l, f) => l.reduce((a, x) => a + (f(x) || 0), 0), reaisInt = v => 'R$\u00a0' + num(Math.round(v));
  let E = [], ref, br;

  // escolher o estado e depois a cidade: abre a ficha na segunda escolha
  function achaCidade(cx, itens) {
    cx.innerHTML = `<form class="acha" aria-label="Ir para uma cidade"><label class="campo"><span>Estado</span><select class="sel" id="acUf"><option value="">Escolha</option>${Object.entries(UFS).map(([s, n]) => `<option value="${s}">${n}</option>`).join('')}</select></label>
      <label class="campo campo--larga"><span>Cidade</span><select class="sel" id="acMun" disabled><option value="">Primeiro, o estado</option></select></label></form>`;
    const uf = cx.querySelector('#acUf'), mun = cx.querySelector('#acMun');
    const enche = () => {
      const ls = itens.filter(x => x[2] === uf.value).sort((a, b) => a[1].localeCompare(b[1], 'pt-BR'));
      mun.disabled = !ls.length;
      mun.innerHTML = ls.length ? `<option value="">Escolha entre ${num(ls.length)}</option>${ls.map(x => `<option value="${x[0]}">${esc(x[1])}</option>`).join('')}` : '<option value="">Primeiro, o estado</option>';
    };
    uf.onchange = enche;
    mun.onchange = () => { if (mun.value) location.href = '/municipio?id=' + mun.value; };
    cx.querySelector('form').onsubmit = ev => ev.preventDefault();
    if (uf.value) enche();   // o navegador devolve a escolha quando se volta à página
  }

  // ---------- mapa e ordem ----------
  const anoEm = () => ref.em.ano || ref.ano;      // o último orçamento com emenda empenhada
  // cada medida: nome curto, título da ordem, valor do estado, texto do valor, a unidade na dica do mapa e a linha de apoio
  function medidas() {
    const cheio = ref.rep && ref.rep.ano_cheio, p = ref.perfil;
    return Object.fromEntries([
      ref.rep && ['repasses', { rot: 'Repasses', tit: 'Repasses às prefeituras, por habitante', sub: `Em ${cheio}, o último ano completo. O Distrito Federal não tem prefeituras`, v: e => e.uf === 'DF' ? null : e.rep_mun / e.pop, f: reaisInt, un: ' por habitante', linha: e => `${R(e.rep_mun)} em ${cheio}` }],
      ref.em && ['emendas', { rot: 'Emendas', tit: `Emendas de ${anoEm()}, por habitante`, sub: `Empenhado até ${data(ref.em.ate)}`, v: e => e.em / e.pop, f: reaisInt, un: ' por habitante', linha: e => `${R(e.em)} empenhados` }],
      ['pib', { rot: 'PIB', tit: 'PIB por habitante', sub: `Tudo o que se produziu em ${ref.ibge.pib}, dividido pela população`, v: e => e.pib_hab, f: reaisInt, un: ' por habitante', linha: e => `PIB de ${R(e.pib)}` }],
      ref.bf && ['bolsa', { rot: 'Bolsa Família', tit: 'Famílias no Bolsa Família, por mil habitantes', sub: '', v: e => 1000 * e.bf / e.pop, f: v => num(Math.round(v)), un: ' famílias por mil habitantes', linha: e => `${num(e.bf)} famílias` }],
      p && ['idh', { rot: 'IDH', tit: `IDH, ${p.idh_uf[p.idh_uf.length - 1]}`, sub: 'De 0 a 1, junta escola, tempo de vida e renda', v: e => e.idh, f: v => Q.n(v, 3), linha: e => `${num(e.pop)} habitantes` }],
      p && ['renda', { rot: 'Renda por pessoa', tit: 'Renda por pessoa, por mês', sub: `Rendimento de todos em casa, dividido pelos moradores, em ${p.censo}`, v: e => e.renda, f: reaisInt, un: ' por mês', linha: e => `${num(e.pop)} habitantes` }],
      p && ['idade', { rot: 'Idade', tit: `Idade mediana, ${p.censo}`, sub: 'Metade dos moradores tem menos que essa idade e metade tem mais', v: e => e.idade, f: v => `${num(v)} anos`, int: 1, linha: e => `${num(e.pop)} habitantes` }],
      ['populacao', { rot: 'População', tit: 'População', sub: `Estimativa do IBGE de ${ref.ibge.pop}`, v: e => e.pop, f: v => num(v), un: ' habitantes', linha: e => `${num(e.municipios)} ${e.municipios === 1 ? 'município' : 'municípios'}` }],
    ].filter(Boolean));
  }
  function mapa(M, k) {
    const m = M[k], cx = el('mapaPais'), por = Object.fromEntries(E.map(e => [e.uf, e])), porCidade = k === 'repasses', f = br.faixas || [];
    const vs = br.uf.map(([uf]) => por[uf] ? m.v(por[uf]) : 0), qt = P.quintos(vs, m.f, m.int);
    P.mapa(cx, br.w, br.h, br.uf.filter(([uf]) => por[uf]).map(([uf, d]) => [uf, d, porCidade ? '' : qt.tom(m.v(por[uf])), '/estado?uf=' + uf, por[uf].nome, m.v(por[uf]) == null ? 'Não tem prefeituras' : `${m.f(m.v(por[uf]))}${m.un || ''}<br>${m.linha(por[uf])}`]),
      `Mapa do Brasil, ${m.tit.toLowerCase()}: cada estado abre a sua página`, porCidade ? 'mapa--pais' : '');
    if (porCidade) {
      const img = document.createElement('img');
      img.src = '/recortes/mapa/repasse.webp'; img.alt = ''; img.width = br.w; img.height = br.h;
      const [mx, my] = [br.w + 8, br.h + 8];   // o desenho dos estados tem folga de 4 pontos em volta; a imagem não
      Object.assign(img.style, { left: `${400 / mx}%`, top: `${400 / my}%`, width: `${100 * br.w / mx}%`, height: `${100 * br.h / my}%` });
      cx.querySelector('.mapa__cx').prepend(img);
    }
    const faixa = f.length === 4 ? ['até ' + num(f[0]), ...f.slice(0, 3).map((x, i) => `${num(x)} a ${num(f[i + 1])}`), 'mais de ' + num(f[3])] : [];
    cx.insertAdjacentHTML('beforeend', `<div class="escala-cx">${porCidade ? `<div class="escala">${faixa.map((t, i) => `<span><i class="m${i + 1}"></i>${t}</span>`).join('')}</div><p>Reais por habitante em cada município. Cada tom tem um quinto deles.</p>` : `${qt.escala}<p>Cada tom tem um quinto dos estados.</p>`}</div>`);
    const ls = E.filter(e => m.v(e) != null).sort((a, b) => m.v(b) - m.v(a)), linha = n => Q.bh(ls.slice(0, n).map(e => [`<span class="com-band">${P.bandeira(e.uf, 'band--fio')}${lEst(e.uf, e.nome)}</span>`, `<span data-d="${esc(m.linha(e))}">${m.f(m.v(e))}</span>`, m.v(e)]));
    el('ordem').innerHTML = `<h2>${m.tit}</h2><p class="sub">${m.sub || 'Do maior para o menor'}</p>${Q.abre(ls.length, 12, linha)}`;
    document.querySelectorAll('[data-med]').forEach(b => b.setAttribute('aria-pressed', b.dataset.med === k));
    Q.aVista(document);
  }

  // ---------- quem governa e regiões ----------
  function governadores() {
    const gs = E.filter(e => e.gov), por = Q.porPartido(gs.map(e => e.gov[1]));
    if (!gs.length) return '';
    return q('p', `Governos por partido${P.hojeISO() < POSSE ? ', a partir de janeiro' : ''}`, `Eleitos em 2026, com posse em ${data(POSSE)}`, Q.cadeiras(por) + Q.tq([['Partido'], ['Estados', 1]], por.map(([s, n]) => [`${lPart(s, part(s))} <span class="nada">${gs.filter(e => e.gov[1] === s).map(e => e.uf).join(', ')}</span>`, num(n)])));
  }
  function regioes() {
    const ls = REGIOES.map(r => { const l = E.filter(e => e.regiao === r), pop = soma(l, e => e.pop); return { r, n: soma(l, e => e.municipios), pop, rep: soma(l, e => e.uf === 'DF' ? 0 : e.rep_mun) / soma(l, e => e.uf === 'DF' ? 0 : e.pop), em: soma(l, e => e.em) / pop, pib: soma(l, e => e.pib) / soma(l, e => e.pib / e.pib_hab) }; }), tot = soma(ls, x => x.pop);
    const cab = [['Região'], ['Habitantes', 1], ref.rep && ['Repasses<span class="so-desk"> às prefeituras</span>', 1], ref.em && [`Emendas<span class="so-desk"> de ${anoEm()}</span>`, 1], ['PIB', 1]].filter(Boolean);
    return q('g', 'As cinco regiões', 'Valores por habitante, em reais', Q.tq(cab, ls.map(x => [`<a class="lnk" href="?regiao=${encodeURIComponent(x.r)}#os27">${x.r}</a><span class="sub so-desk">${num(x.n)} municípios</span>`, `${Q.n(x.pop / 1e6, 1)}\u00a0mi<span class="sub">${pc(100 * x.pop / tot, 0)}<span class="so-desk"> do país</span></span>`, ref.rep && num(Math.round(x.rep)), ref.em && num(Math.round(x.em)), num(Math.round(x.pib))].filter(v => v !== false && v != null)), 'tq--reg'));
  }

  // ---------- os 27 ----------
  function tabela() {
    const cheio = ref.rep && ref.rep.ano_cheio, rep = e => (e.rep || 0) + (e.rep_mun || 0), mx = f => Math.max(...E.map(f), 1), mPop = mx(e => e.pop), mRep = mx(rep), mEm = mx(e => e.em || 0);
    const quem = e => e.gov ? Q.pes(Q.av(e.gov[4] ? `/recortes/fotos/gov/${e.uf}.avif` : '', e.gov[0]), esc(e.gov[0]), `${esc(part(e.gov[1]))}, ${pc(e.gov[2], 0)} dos votos`) : '<span class="nada">Sem informação</span>', nome = e => `<span class="com-band">${P.bandeira(e.uf, 'band--fio')}${lEst(e.uf, e.nome)}</span>`;
    const barra = (rot, id, v, m, sub, cheia) => ({ id, rot, cls: 'n col-barra', ordem: 'desc', v, html: e => `${R(v(e))}<span class="sub">${sub(e)}</span>${Q.trilho(v(e), m, cheia ? cheia(e) : null)}`, csv: e => P.reaisCsv(v(e)) });
    const colunas = [{ id: 'nome', rot: 'Estado', html: nome }, { id: 'gov', rot: 'Governador eleito em 2026', v: e => (e.gov || [''])[0], html: quem },
      { id: 'pop', rot: 'População', cls: 'n col-barra', ordem: 'desc', v: e => e.pop, html: e => `${num(e.pop)}<span class="sub"><a href="/municipios?uf=${e.uf}">${num(e.municipios)} ${e.municipios === 1 ? 'município' : 'municípios'}</a></span>${Q.trilho(e.pop, mPop)}` },
      ref.rep && barra(`Repasses da União em ${cheio}`, 'rep', rep, mRep, e => `${reaisInt(rep(e) / e.pop)} por habitante`), ref.em && barra(`Emendas de ${anoEm()}`, 'em', e => e.em || 0, mEm, e => `${pc(100 * (e.em_pago || 0) / (e.em || 1), 0)} pago`, e => e.em_pago || 0),
      { id: 'pib', rot: 'PIB por habitante', cls: 'n', ordem: 'desc', v: e => e.pib_hab, html: e => reaisInt(e.pib_hab) },
      ref.perfil && { id: 'idh', rot: `IDH, ${ref.perfil.idh_uf[ref.perfil.idh_uf.length - 1]}`, cls: 'n', ordem: 'desc', v: e => e.idh, html: e => e.idh == null ? '—' : Q.n(e.idh, 3) }].filter(Boolean);
    const dec = v => v == null ? '' : String(v).replace('.', ',');
    const csv = [['Sigla', e => e.uf], ['Estado', e => e.nome], ['Região', e => e.regiao], ['Municípios', e => e.municipios], ['População', e => e.pop], [`PIB de ${ref.ibge.pib}`, e => P.reaisCsv(e.pib)], ['PIB por habitante', e => e.pib_hab], ...(ref.perfil ? [[`IDH ${ref.perfil.idh_uf[ref.perfil.idh_uf.length - 1]}`, e => dec(e.idh)], [`Renda por pessoa ${ref.perfil.censo} (R$ por mês)`, e => e.renda], [`Idade mediana ${ref.perfil.censo}`, e => e.idade]] : []), ['Repasses ao governo do estado', e => P.reaisCsv(e.rep)], ['Repasses às prefeituras', e => P.reaisCsv(e.rep_mun)],
      [`Emendas de ${anoEm()}, empenhado`, e => P.reaisCsv(e.em)], [`Emendas de ${anoEm()}, pago`, e => P.reaisCsv(e.em_pago)], ['Famílias no Bolsa Família', e => e.bf], ['Governador eleito em 2026', e => e.gov && e.gov[0]], ['Partido', e => e.gov && e.gov[1]], ['Votos válidos (%)', e => e.gov && String(e.gov[2]).replace('.', ',')], ['Turno', e => e.gov && e.gov[3]]];
    let tab = null;
    const bts = [...document.querySelectorAll('[data-reg]')];
    const pinta = reg => {
      bts.forEach(b => b.setAttribute('aria-pressed', b.dataset.reg === reg));
      const ls = E.filter(e => !reg || e.regiao === reg);
      if (tab) { tab.redesenhar(ls); return; }
      tab = P.tabela('#t', { linhas: ls, nomeCsv: 'estados', ordenar: 'pop', dir: 'desc', limite: 27, contagem: n => `${num(n)} unidades da federação`, colunas, csvColunas: csv.map(([rot, v], i) => ({ id: 'c' + i, rot, csv: v })),
        celular: e => Q.cel({ nome: nome(e), sub: e.gov ? `${esc(e.gov[0])}, ${esc(part(e.gov[1]))}` : '', v: num(e.pop), vs: 'habitantes', tr: Q.trilho(e.pop, mPop), pe: [ref.rep && `${R(rep(e))} da União em ${cheio}`, ref.em && `${R(e.em || 0)} em emendas de ${anoEm()}`].filter(Boolean).join(', ') }) });
    };
    bts.forEach(b => { b.onclick = () => { P.params({ regiao: b.dataset.reg }); pinta(b.dataset.reg); }; });
    pinta(REGIOES.includes(P.param('regiao')) ? P.param('regiao') : '');
  }

  async function iniciar() {
    const alvo = el('estados');
    json('busca_municipios.json').then(b => achaCidade(el('achaCidade'), b.itens)).catch(() => {});
    let D;
    try { [D, ref, br] = await Promise.all([json('estados.json'), json('municipios_ref.json'), json('mapa/BR.json').catch(() => null)]); } catch (e) { P.falha(alvo, e, 'os estados'); return; }
    E = D.linhas.map(l => Object.fromEntries(D.campos.map((c, i) => [c, l[i]])));
    const M = medidas(), faltam = [!ref.rep && 'os repasses', !ref.em && 'as emendas'].filter(Boolean).join(' e '), gov = governadores();
    alvo.innerHTML = `<div class="fch">${br ? `<section class="fx fx--topo"><div class="q g"><div class="seg rola" role="group" aria-label="O que o mapa mostra">${Object.entries(M).map(([k, m]) => `<button type="button" data-med="${k}">${m.rot}</button>`).join('')}</div><div class="mapa-pais" id="mapaPais"></div></div><div class="q p" id="ordem"></div></section>` : ''}
      ${gov ? fx(regioes(), gov) : fx(regioes().replace('q g', 'q i'))}
      <section class="fx" id="os27"><div class="q i"><div class="topo-l"><div><h2>Os 26 estados e o Distrito Federal</h2><p class="sub">${ref.em ? 'Nas emendas, a barra mostra o empenhado e, em tom escuro, o já pago.' : ''}</p></div>
        <div class="seg" role="group" aria-label="Região"><button type="button" data-reg="">Todas</button>${REGIOES.map(r => `<button type="button" data-reg="${r}">${r}</button>`).join('')}</div></div>
        <div id="t"></div></div></section>
      <p class="nota">${faltam ? `<b>Nesta atualização faltam ${faltam}</b>: a fonte não respondeu. Veja a <a href="/dados">saúde dos dados</a>. ` : ''}Os repasses somam o que a União transfere ao governo do estado e às prefeituras e já incluem as emendas pagas por eles: as duas colunas não se somam.</p>
      ${fontes(ref)}</div>`;
    if (br) {
      const abre = k => { P.params({ medida: k === Object.keys(M)[0] ? '' : k }); mapa(M, k); };
      alvo.querySelectorAll('[data-med]').forEach(b => { b.onclick = () => abre(b.dataset.med); });
      mapa(M, M[P.param('medida')] ? P.param('medida') : Object.keys(M)[0]);
    }
    tabela();
    P.irParaAncora();
  }
  const fontes = r => { const fs = ['municipios', 'transferencias', 'empenhos', 'eleicoes', 'bolsa_familia', 'perfil'].map(k => r.fontes[k]).filter(Boolean); return !fs.length ? '' : P.fonte({ fontes: [...new Set(fs.flatMap(f => f.fontes))], atualizado_em: fs.map(f => f.atualizado_em).filter(Boolean).sort()[0] }); };
  document.addEventListener('DOMContentLoaded', iniciar);
})();
