/* Ficha da cidade, pensada para preparar a conversa com o prefeito (decisão do André de 22/12/2026, modelo Ficha de
   23/12/2026). O alto diz quem governa, onde fica, como a cidade está entre as parecidas e o que há em andamento com a
   União; abaixo, seis abas (?aba=): resumo, perfil, emendas, repasses, política e programas.
   Nenhum texto é gerado por IA. Emenda paga já está dentro dos repasses: os dois números nunca são somados. */
(function () {
  'use strict';
  const { esc, json, data, lPart, lEst } = P;
  const { n, R, Rx, inteiro, pc, part, plural, soma, fx, q, vai } = Q;

  const SITUACAO = { eleito: 'Eleição de 2024', suplementar: 'Eleição suplementar', vice: 'Vice que assumiu o cargo', vice_exercicio: 'Vice em exercício, com o titular afastado', interino: 'Interino', outro: 'Assumiu depois da eleição' };
  const GRAU = { A: 'ato assinado no diário oficial ou matéria lida, com a data', B: 'dois cadastros ou mais com o mesmo nome', C: 'um cadastro só; uma troca das últimas semanas pode ainda não aparecer' };
  // "2026-10-14" → "14/10/2026"; "2026-10" → "10/2026"
  const quando = d => !d ? '' : d.length >= 10 ? data(d) : d.split('-').reverse().join('/');
  const { NORONHA, BRASILIA } = T;
  const SEM = { [BRASILIA]: 'Brasília não elege prefeito nem vereadores: o Distrito Federal elege governador e deputados distritais.', [NORONHA]: 'Fernando de Noronha é distrito estadual de Pernambuco e não elege prefeito nem vereadores.' };
  // "eleito", "eleita" ou, sem o gênero declarado ao TSE, "eleito(a)"
  const gen = (mulher, m, f) => mulher === true ? f : mulher === false ? m : `${m}(a)`;

  // quem governa: [rótulo, nome, partido, frase]. A frase diz como chegou ao cargo; sem confirmação, quem foi eleito
  function quemGoverna(m) {
    const c = m.no_cargo, p = m.prefeito || {};
    if (m.id === BRASILIA) return ['Governo do Distrito Federal', 'Brasília', null, `Brasília não elege prefeito. Os números do governo estão na ${lEst('DF', 'página do Distrito Federal')}.`];
    if (m.id === NORONHA) return ['Distrito estadual', 'Fernando de Noronha', null, `Não elege prefeito: é administrado pelo governo de ${lEst('PE', 'Pernambuco')}.`];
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
  // presidente da câmara municipal: vale o mandato de hoje; as mesas trocam em janeiro, e sem fonte fica "a confirmar"
  function presidenteCamara(m, folha) {
    if (SEM[m.id]) return '';
    const hoje = P.hojeISO(), l = m.presidente_camara || [], a = l.find(x => (!x.desde || x.desde <= hoje) && (!x.ate || hoje <= x.ate)), prox = l.find(x => x.desde > hoje);
    if (!a) return Q.preside('', '', null, 'Presidente da Câmara Municipal: a confirmar. A maioria das câmaras troca de presidente em janeiro, e os nomes entram depois das posses.');
    const i = (m.vereadores || []).findIndex(v => v[0].toLowerCase() === a.nome.toLowerCase());
    return Q.preside(i >= 0 ? Q.avFolha(folha, i, a.nome) : Q.av('', a.nome), esc(a.nome), a.partido, `Presidente da Câmara Municipal.${prox ? ` ${esc(prox.nome)} (${esc(part(prox.partido))}) assume em ${quando(prox.desde)}.` : ''} <a href="${esc(a.url)}" target="_blank" rel="noopener">${esc(a.fonte)}</a>, ${quando(a.em)}`);
  }

  P.param('id') ? abrir(P.param('id')).catch(e => P.falha(document.getElementById('ficha'), e, 'a ficha deste município', { registro: 'municipio/', titulo: 'Município não encontrado', procure: 'Procure a cidade na <a href="/busca">busca</a> ou na <a href="/municipios">lista de municípios</a>.' })) : (location.href = '/municipios');

  async function abrir(id) {
    const m = await json(`municipio/${id}.json`);
    const vizUf = [...new Set(((m.mapa || {}).div || []).map(x => T.UF_DO_CODIGO[x[0].slice(0, 2)]))].filter(u => u !== m.uf);
    const [ref, nomes, comp, uf, ...outras] = await Promise.all([json('municipios_ref.json'), json('nomes.json'), json('comparar.json'), json(`uf/${m.uf}.json`), ...vizUf.map(u => json(`uf/${u}.json`).catch(() => null))]);
    const linha = {};
    [uf, ...outras].filter(Boolean).forEach(u => u.mun.forEach(x => { linha[x[0]] = Object.assign(T.linhaObj(u.campos, x), { uf: u.uf }); }));
    pagina({ m, ref, nomes, comp, uf, linha, eu: linha[m.id] || {} });
  }

  // com quem a cidade se compara: as capitais, ou as de população mais próxima no mesmo estado; na janela grande, também todas as do estado
  function grupos({ m, comp, uf, eu }) {
    const url = x => Object.assign(x, { url: '/municipio?id=' + x.id }), noUf = uf.mun.map(x => url(T.linhaObj(uf.campos, x))), base = { eu: m.id, um: 'ª' }, bt = `Todas ${P.deUf(m.uf)}`;
    const todas = { ...base, l: noUf, nome: `cidades ${P.deUf(m.uf)}`, bt };
    if (m.capital) return { '': { ...base, l: comp.capitais.map(x => url(Object.assign(T.linhaObj(comp.campos, x), { sigla: T.UF_DO_CODIGO[x[0].slice(0, 2)] }))), nome: 'capitais', tit: 'Entre as capitais', bt: 'Capitais', cada: 'Cada ponto é uma capital.', maior: 'a sigla do estado de cada uma', nota: 'Cada capital aparece com a sigla do estado dela.' }, uf: todas };
    const l = noUf.filter(x => x.id !== m.id && x.pop && x.id !== NORONHA).sort((a, b) => Math.abs(Math.log(a.pop / eu.pop)) - Math.abs(Math.log(b.pop / eu.pop))).slice(0, 25), ps = l.map(x => x.pop);
    const quais = `as ${l.length} cidades ${P.deUf(m.uf)} com população mais próxima, de ${n(Math.min(...ps))} a ${n(Math.max(...ps))} habitantes`;
    return { '': { ...base, l: [...l, ...noUf.filter(x => x.id === m.id)], nome: 'cidades', tit: 'Entre as cidades do mesmo tamanho', bt: 'Do mesmo tamanho', cada: `Cada ponto é uma d${quais}.`, nota: `Comparação com ${quais}.` }, uf: todas };
  }
  function posicoes({ ref, eu, m }, g, med, ks = ['rep', 'em', 'bf', 'pib'], tit = 1) {
    const um = k => {
      const M = med[k], vs = M && g.l.filter(x => x.id !== m.id && x[k] != null).map(x => [x.nome, x[k]]);
      if (!M || eu[k] == null || vs.length < 4) return null;
      const t = `${vs.filter(x => x[1] > eu[k]).length + 1}ª de ${vs.length + 1} ${g.nome}. No meio, ${M.f(Q.mediana(vs.map(x => x[1]).concat(eu[k])))}`;
      return [M.t, M.f(eu[k]), Q.regua(vs, [m.nome, eu[k]], M.f, `${M.t}: ${M.f(eu[k])}. ${t}`), t, k];
    };
    const l = ks.map(um).filter(Boolean);
    return l.length ? `${tit ? `<h3 class="regs__t">${g.tit}</h3>` : ''}${Q.regs(l, `${g.cada} O risco marca a do meio. Clique em um dos quadros para ver maior, com ${g.maior || 'os nomes'}.`)}` : '';
  }
  // os números básicos: o lugar é entre as cidades do estado, ou entre as capitais para Brasília
  function fatos({ m, ref, eu, uf }, gs, med) {
    const gk = m.id === BRASILIA ? '' : 'uf', g = gs[gk], p = ref.perfil, meu = uf.perfil;
    const onde = gk ? 'no estado' : 'entre as capitais', lugar = (k, curto) => { const l = g.l.filter(x => x[k] != null); return `${l.filter(x => x[k] > eu[k]).length + 1}ª ${curto ? '' : `de ${n(l.length)} `}${onde}`; };
    const um = (k, rot, v, sub) => eu[k] == null ? null : [k, rot, v(), sub(), gk];
    return K.fatos([um('pop', `População, ${ref.ibge.pop}`, () => n(m.pop), () => lugar('pop')),
      p && um('idh', `IDH, ${p.idh[p.idh.length - 1]}`, () => n(eu.idh, 3), () => `${K.faixaIdh(eu.idh)}, ${lugar('idh', 1)}`),
      p && um('idade', `Idade mediana, ${p.censo}`, () => `${n(eu.idade)} anos`, () => `${gk && meu ? `${n(meu.n[0])} no estado, ` : ''}${n(p.br.n[0])} no Brasil`),
      p && um('renda', `Renda por pessoa, ${p.censo}`, () => inteiro(eu.renda), () => `por mês, ${lugar('renda', 1)}`),
      um('area', 'Área', () => med.area.f(eu.area), () => lugar('area')), um('dens', 'Habitantes por km²', () => med.dens.f(eu.dens), () => lugar('dens'))], m.censo ? '' : `O município é mais novo que o Censo${p ? ` de ${p.censo}` : ''}: IDH, idade, renda e área ainda não foram publicados para ele.`);
  }

  // o mapa da cidade na região: quem está em volta diz quem governa, ao passar o cursor, e abre a própria ficha
  function mapa({ m, linha }, extra) {
    const lugar = (id, sede) => {
      const l = linha[id], url = '/municipio?id=' + id;
      return l ? { url, nome: l.nome, dica: `<b>${esc(l.nome)} (${l.uf})</b><br>${T.governa(l)}<br>${n(l.pop)} habitantes` } : sede ? { url, nome: sede[1], dica: `<b>${esc(sede[1])} (${T.UF_DO_CODIGO[id.slice(0, 2)]})</b><br>${n(sede[4])} habitantes` } : { url };
    };
    return C.figura({ s: m.mapa, tipo: 'm', eu: m.id, nome: m.nome, alt: `Mapa de ${m.nome} e dos municípios em volta`, lugar, ...extra });
  }

  function pagina(d) {
    const { m, ref, nomes, uf } = d, el = document.getElementById('ficha'), g = m.prog || {}, v = m.v26 || {};
    const nomeCsv = P.semAcento(`${m.nome}_${m.uf}`).replace(/[^a-z0-9]+/g, '_'), em = T.emendas(m.emd || [], nomes), j = ref.rep ? ref.rep.anos.indexOf(ref.rep.ano_cheio) : -1;
    const [rot, nome, partido, frase] = quemGoverna(m), foto = (m.no_cargo || {}).foto && `/recortes/fotos/pref/${m.id}.avif`, folhaVer = Q.folha(`/recortes/fotos/ver/${m.id}.avif`, (m.vereadores || []).length, m.ver_sem_foto);
    const naPref = em.filter(x => x.dest === 'm'), aberto = naPref.filter(x => x.falta > 1000).sort((a, b) => b.falta - a.falta), vAberto = soma(aberto, 'falta');
    const og = g.mcmv && g.mcmv.ogu, pac = ref.pac && g.pac, ultBf = ref.bf && ref.bf.meses[ref.bf.meses.length - 1];
    document.title = `${m.nome} (${m.uf}) · ${window.PAINEL.nome}`;

    const gs = grupos(d), med = K.medidas(ref, 0, d.comp), gentilico = (m.perfil || {}).g;
    const sub = [m.id === BRASILIA ? 'Capital federal' : m.capital ? `Capital ${P.deUf(m.uf)}` : m.imediata && m.imediata !== m.nome ? `Na região de ${esc(m.imediata)}` : `Cidade ${P.deUf(m.uf)}`, gentilico && `Quem nasce aqui é ${esc(gentilico)}`].filter(Boolean).join('. ') + '.';
    el.className = 'fch';
    el.innerHTML = `<section class="cabf"><div class="trilha"><a href="/municipios">Municípios</a><a href="/estado?uf=${m.uf}">${P.bandeira(m.uf)}${esc(m.uf_nome)}</a></div><span id="acoes"></span>
      <h1>${esc(m.nome)}</h1><p class="cabf__sub">${sub}</p>${fatos(d, gs, med)}
      <div class="abre"><div>
        <div class="quem">${foto ? `<img class="quem__foto" src="${esc(foto)}" alt="Retrato de ${esc(nome)}" width="120" height="160">` : `<span class="quem__foto" aria-hidden="true">${SEM[m.id] ? P.bandeira(m.uf) : esc(nome === 'A confirmar' ? '?' : nome.split(' ').map(x => x[0]).slice(0, 2).join(''))}</span>`}<div><h2>${esc(nome)}</h2><p>${esc(rot)}${partido ? `, ${lPart(partido).replace(/>[^<]*</, `>${esc(part(partido))}<`)}` : ''}</p><p class="sub">${frase}</p></div></div>
        ${presidenteCamara(m, folhaVer)}
        ${mapa(d, { amplia: `${esc(m.nome)} e a região`, encarte: uf.contorno && d.eu.x != null ? Q.encarte(uf.contorno, [d.eu.x, d.eu.y], m.id === BRASILIA ? 'No Distrito Federal' : `${{ da: 'Na', do: 'No', de: 'Em' }[P.deUf(m.uf).split(' ')[0]]} ${esc(m.uf_nome)}`, uf.contorno.w >= uf.contorno.h ? 124 : 124 * uf.contorno.w / uf.contorno.h) : '' })}</div>
      <div>${posicoes(d, gs[''], med)}${Q.aberto([vAberto > 0 && ['emendas', R(vAberto, vAberto >= 1e6 ? 1 : 0), 'em emendas empenhadas e ainda não pagas à prefeitura'], og && og.vigentes > 0 && ['programas', n(og.vigentes), `${og.vigentes === 1 ? 'moradia' : 'moradias'} do Minha Casa, Minha Vida por entregar`], pac && ['programas', n(pac.n), `${pac.n === 1 ? 'proposta' : 'propostas'} da prefeitura no Novo PAC, ${R(pac.valor)}`]].filter(Boolean))}</div></div></section>`;
    P.acoes('municipio', m.id, `${m.nome} (${m.uf})`);
    C.liga(el); K.liga(el, { ref, comp: d.comp, nome: m.nome, grupos: gs, csv: `comparacao_${nomeCsv}` });
    // o perfil da cidade, com o estado e o país ao lado (Brasília é o próprio Distrito Federal)
    const nomeUf = m.uf_nome === m.nome ? `Estado ${P.deUf(m.uf)}` : m.uf_nome, br = ref.perfil && ['Brasil', 'Brasil', ref.perfil.br];
    const quem = { p: ref.perfil && m.perfil, ref, nome: m.nome, col: m.nome.length <= 12 ? m.nome : 'A cidade', uf: m.uf, acima: m.id === BRASILIA || !uf.perfil ? [br] : [[nomeUf, m.uf, uf.perfil], br], med: m.id === BRASILIA ? null : uf.medianas, csv: nomeCsv, pib: [[m.nome, d.eu.pib], m.id !== BRASILIA && [nomeUf, (d.comp.estados.find(x => x[0] === m.uf) || [])[d.comp.campos_estados.indexOf('pib')]], ['Brasil', ref.ibge.pib_hab]].filter(x => x && x[1] > 0), pibTotal: m.pib && `No total, ${R(m.pib)}${m.id !== BRASILIA && m.pib_uf >= .1 ? `, ou ${pc(m.pib_uf)} do PIB ${P.deUf(m.uf)}` : ''}.` }, temPerfil = H.tem(quem);
    const doMeio = m.capital ? 'a capital do meio' : 'a cidade do meio entre as do mesmo tamanho', par = m.parecidas || {};

    // ---------- peças que se repetem nas abas ----------
    const vs = m.vereadores || [], notaVer = { 1: 'Venceu para a Câmara dos Deputados em 2026', 2: `Venceu para a ${m.uf === 'DF' ? 'Câmara Legislativa' : 'Assembleia'} em 2026` };
    const rkVer = k => Q.rank(vs.slice(0, k).map((x, i) => ({ foto: Q.avFolha(folhaVer, i, x[0]), nome: x[0], part: x[1], v: x[2], el: 1, nota: notaVer[x[3]] || '' })), m.vereadores_total);
    const ordemVer = vs.length > 1 && vs.some(x => x[2]);
    const daCidade = c => c[6] === m.id ? 'Mandato na Câmara Municipal' : '';
    const cad = Q.porPartido(vs.map(x => x[1])), estaduais = m.uf === 'DF' ? 'Deputados distritais' : 'Deputados estaduais';
    // o voto para presidente no lugar, no estado e no país, turno a turno (Brasília e o Distrito Federal são o mesmo lugar)
    const lugares = t => { const x = d.comp.pres.turnos[t]; return [[m.nome, T.pcPres(v, d.comp, t), 1], ...(m.id === BRASILIA ? [] : [[m.uf_nome === m.nome ? `Estado ${P.deUf(m.uf)}` : m.uf_nome, x.uf[m.uf]]]), ['Brasil', x.br]]; };
    const naCidade = m.id === BRASILIA ? 'no Distrito Federal' : 'na cidade', temPres = d.comp.pres && T.turnos(v, 'presidente').length > 0, temGov = T.turnos(v, 'governador').length > 0, titPres = temPres ? `Votos em ${T.nomePres(d.comp)} para presidente` : '';
    // as réguas dos dois turnos ficam uma ao lado da outra: o título já diz de quem é o voto
    const curtas = Object.fromEntries(Object.entries(med).map(([k, x]) => [k, k.startsWith('pres') ? { ...x, t: x.t.match(/\dº turno/)[0] } : x]));
    const regPres = temPres ? posicoes(d, gs[''], curtas, ['pres1', 'pres'], 0) : '';
    const urnas = (cargo, k, arq) => T.porTurno(v, cargo, t => Q.urna(v[cargo + t], k) + (arq ? `<div class="pe">${T.csvUrna(v[cargo + t], `${arq}_${t}o_turno_${nomeCsv}`)}</div>` : ''));
    const quadroCam = k => SEM[m.id] ? '' : q('t', 'Câmara Municipal', cad.length > 1 && cad[0][1] === cad[1][1] ? `${esc(part(cad[0][0]))} e ${esc(part(cad[1][0]))} têm ${n(cad[0][1])} das ${n(vs.length)} cadeiras cada um` : cad.length ? `${esc(part(cad[0][0]))} tem ${n(cad[0][1])} das ${n(vs.length)} cadeiras` : '', cad.length ? Q.cadeiras(cad) + Q.tabPartidos(cad, k) : '<p class="sub">Sem vereadores eleitos no arquivo do TSE.</p>');
    const mesesRep = h => T.meses(m.rep.meses, ref, h, ['de impostos, royalties e Fundeb', 'de programas e convênios'], [['', 'Repartição de impostos, royalties e Fundeb'], ['l', 'Saúde, educação, assistência e convênios']]);
    const frRep = m.rep && m.rep.total[j] > 0 ? `A União repassou <b>${Rx(m.rep.total[j])}</b> em ${ref.rep.anos[j]}${Q.variou(m.rep.total[j], m.rep.total[j - 1], ref.rep.anos[j - 1])}` : '';
    const semRep = () => fx(q('i', 'Repasses da União', '', `<p class="sub">${ref.rep ? `O Portal da Transparência não registra repasse a este município desde ${ref.rep.anos[0]}.` : 'Fonte indisponível nesta atualização. Veja a <a class="liga" href="/dados">saúde dos dados</a>.'}</p>`));

    // ---------- abas ----------
    const CORPO = {
      '': () => {
        const anosE = ref.em ? T.porAno(em, ref.em.anos) : [], mil = Math.max(0, ...anosE.map(x => x[1])) < 1e7;
        const maiores = (aberto.length ? aberto : em.slice().sort((a, b) => b.emp - a.emp)).slice(0, 5);
        const emd = !ref.em ? '' : !em.length ? fx(q('i', 'Nenhuma emenda empenhada para a cidade', '', `<p class="sub">Nenhum empenho dos orçamentos de ${ref.em.anos[0]} a ${ref.em.anos[3]} com aplicação neste município. Emenda sem cidade definida aparece só na <a class="liga" href="/estado?uf=${m.uf}&aba=emendas">página do estado</a>.</p>`)) : fx(
          q('g', aberto.length ? `Falta pagar <b>${Rx(vAberto)}</b> em emendas já empenhadas para a prefeitura` : `Nada por pagar ${m.id === BRASILIA ? '' : 'à prefeitura '}em emendas empenhadas desde ${ref.em.anos[0]}`, aberto.length ? '' : 'As maiores emendas para a cidade', `${Q.tq([['Emenda'], [aberto.length ? 'Falta pagar' : 'Empenhado', 1]], maiores.map(x => [`${esc(x.acao)}<span class="sub">${Q.lPar(x.pid, x.autor)}, ${x.ano}</span>`, `${R(aberto.length ? x.falta : x.emp)}${T.barraPaga(x)}`]))}${vai('emendas', em.length === 1 ? 'Ver a emenda' : `Ver as ${n(em.length)} emendas`)}`),
          Q.rec('ano', q('p', 'Emendas por ano', `${R(soma(em, 'emp'))} empenhados na cidade, ${R(soma(em, 'pago'))} pagos${m.id === BRASILIA && ref.em.df && ref.em.df[0] > 0 ? `. Mais ${R(ref.em.df[0])} foram para o <a class="liga" href="/estado?uf=DF&aba=emendas">Distrito Federal</a>` : ''}`, `${Q.cols(anosE, 190, { topo: x => mil ? n(x / 1e3) : n(x / 1e6, 0), alt: `Emendas empenhadas por ano: ${anosE.map(x => `20${x[0].slice(1)}, ${R(x[1])}`).join('; ')}` })}${Q.leg2([['l', `Empenhado, em R$ ${mil ? 'mil' : 'milhões'}`], ['', 'Já pago']])}<p class="fonte">Portal da Transparência (CGU), até ${data(ref.em.ate)}. Não desconta empenho anulado.</p>`)));
        const bf = ref.bf && g.bf, mc = ref.mcmv && og && og.uh > 0;
        return emd
          + Q.rec('votados', fx(ordemVer ? q('t', 'Vereadores', 'Mais votados em 2024', rkVer(5) + vai('politica', `Ver os ${vs.length}`, 'camara-municipal')) : '', m.fed ? q('t', 'Deputados federais', `Mais votados ${m.id === BRASILIA ? 'no Distrito Federal' : 'na cidade'} em 2026`, T.deputados(m.fed, uf, 5, { nota: daCidade }) + vai('politica', 'Ver os 10', 'camara-municipal')) : '', m.est ? q('t', estaduais, `Mais votados ${m.id === BRASILIA ? 'no Distrito Federal' : 'na cidade'} em 2026`, T.deputados(m.est, uf, 5, { nota: daCidade }) + vai('politica', 'Ver os 10', 'camara-municipal')) : ''))
          + (frRep ? Q.rec('repasses', fx(q('g', frRep, (m.id === BRASILIA ? 'Pagamentos por mês registrados no município de Brasília; os do governo do Distrito Federal estão na página dele' : 'Pagamentos por mês à prefeitura e aos fundos municipais'), mesesRep(170) + vai('repasses', 'Ver os repasses')), q('p', `De onde veio, em ${ref.rep.anos[j]}`, '', `${T.deOnde(m.rep, ref, j)}<p class="fonte">Portal da Transparência (CGU). As emendas já pagas estão dentro destes valores. ${T.incompletos(ref)}</p>`))) : '')
          + Q.rec('votos', fx(temPres ? q('t', titPres, 'Votos válidos, 2026', T.presidente(v, d.comp, lugares)) : '', temGov ? q('t', 'Governador', `Votos válidos ${naCidade}, 2026${T.notaTurno(v, 'governador')}`, urnas('governador', 3)) : '', quadroCam(4)))
          + Q.rec('programas', fx(bf ? q('t', 'Bolsa Família', `Famílias em ${T.mesAno(ultBf)}`, `<span class="num">${n(g.bf.familias)}</span>${T.linhaBf(g.bf.fam, ref, 110)}${vai('programas', 'Ver o Bolsa Família', 'bolsa-familia')}`) : '', mc ? q('t', 'Moradias por entregar', `Minha Casa, Minha Vida, ${n(og.uh)} contratadas`, `<span class="num">${n(og.vigentes)}</span>${Q.bh([['Entregues', n(og.entregues), og.entregues, null], ['Ainda não entregues', n(og.vigentes), og.vigentes, null, 'e']])}${vai('programas', 'Ver as moradias', 'mcmv')}`) : '', pac ? q('t', 'Novo PAC', pac.n === 1 ? 'Uma proposta da prefeitura selecionada' : `${n(pac.n)} propostas da prefeitura selecionadas`, `<span class="num">${R(pac.valor)}</span>${Q.bh(pac.lista.filter(x => !x[6] && x[4]).slice(0, 3).map(x => [esc(T.nomePac(x[1])), R(x[4]), x[4], null]))}${vai('programas', pac.n === 1 ? 'Ver a proposta' : `Ver as ${n(pac.n)} propostas`, 'novo-pac')}`) : ref.mm && g.mm && g.mm[0] ? q('t', 'Mais Médicos', 'Médicos em atividade', `<span class="num">${n(g.mm[1])}</span><p class="sub">De ${plural(g.mm[0], 'vaga ativa', 'vagas ativas')}.</p>${vai('programas', 'Ver os programas', 'mais-medicos')}`) : ''))
          + Q.rec('perfil', H.resumo(quem, vai('perfil', 'Ver o perfil')))
          + `${T.fontes(ref, ['municipios', ['perfil', 'IBGE', 'Atlas do Desenvolvimento Humano', 'Inep'], 'eleicoes', 'transferencias', 'empenhos', 'novo_pac', 'mcmv', 'bolsa_familia', 'mais_medicos', 'mapas'])}`;
      },
      perfil: () => H.aba(quem),
      emendas: () => ref.em ? `${m.id === BRASILIA && ref.em.df && ref.em.df[0] > 0 ? `<p class="frase">Aqui estão só as emendas que a fonte registra na cidade. Mais <b>${Rx(ref.em.df[0])}</b> desde ${ref.em.anos[0]} foram para o Distrito Federal: <a class="liga" href="/estado?uf=DF&aba=emendas">ver na página dele</a>.</p>` : ''}${T.abaEmendas({ l: em, ref })}` : '',
      repasses: () => !m.rep || j < 0 ? semRep() : fx(q('i', `${m.rep.total[j] > 0 ? `<b>${Rx(m.rep.total[j])}</b> em ${ref.rep.anos[j]}${Q.variou(m.rep.total[j], m.rep.total[j - 1], ref.rep.anos[j - 1])}` : 'Repasses da União'}`, m.id === BRASILIA ? `Pagamentos da União por mês registrados no município de Brasília; os do governo do Distrito Federal estão na ${lEst('DF', 'página dele')}` : 'Pagamentos da União por mês à prefeitura e aos fundos municipais', `${mesesRep(240)}<p class="fonte">Portal da Transparência (CGU). Sem correção pela inflação. ${T.incompletos(ref)} As emendas já pagas estão dentro destes valores. O Bolsa Família vai direto às famílias e não está aqui.${m.rep_outros && m.rep_outros[j] ? ` Fora da conta: ${R(m.rep_outros[j])} pagos em ${ref.rep.anos[j]} a entidades, universidades e empresas com sede no município, que não são receita da prefeitura.` : ''}${T.negativo(j, m.rep)} <a href="/sobre#municipios">Método</a></p>`))
        + (m.rep.total[j] > 0 && par.rep ? fx(q('g', `Por habitante, ao lado ${m.capital ? 'das outras capitais' : 'das cidades do mesmo tamanho'}`, `Repasses de ${ref.rep.anos[j]}. O risco marca ${doMeio}.`, T.porHabitante(m.rep, ref, j, m.pop, par.rep)), T.quadroAno(ref, 'p', m.rep)) : fx(T.quadroAno(ref, 'i', m.rep)))
        + H.contas(quem, m.pop)
        + fx(q('', 'Por tipo', `Colunas de ${ref.rep.anos[0]} a ${ref.rep.anos[ref.rep.anos.length - 1]}; a escura é ${ref.rep.anos[j]}`, T.porTipo(m.rep, ref, j, nomeCsv)), q('', 'Maiores programas', `Colunas de ${ref.rep.anos[0]} a ${ref.rep.anos[ref.rep.anos.length - 1]}; a escura é ${ref.rep.anos[j]}`, T.porAcao(m.rep, ref, j, nomeCsv, nomes)))
        + T.fontes(ref, ['transferencias', ['perfil', 'Tesouro Nacional (Siconfi)']]),
      politica: () => fx(...prefeitura(m, ref)) + historico(d, nomeCsv, naCidade)
        + `<div id="eleicoes">${fx(temPres ? q('t', 'Presidente', `Votos válidos ${naCidade}, 2026`, urnas('presidente', 5, 'presidente')) : '', temGov ? q('t', 'Governador', `Votos válidos ${naCidade}, 2026${T.notaTurno(v, 'governador')}`, urnas('governador', 5, 'governador')) : '', v.senador ? q('t', 'Senador', `Votos válidos ${naCidade}, 2026. Cada eleitor votou em dois nomes.`, Q.urna(v.senador, 5) + `<div class="pe">${T.csvUrna(v.senador, `senador_${nomeCsv}`)}</div>`) : '')}
          ${temPres ? fx(q('', `Votos em ${T.nomePres(d.comp)}, do 1º ao 2º turno`, 'Parte dos votos válidos para presidente, 2026', T.doisTurnos(d.comp, lugares)), regPres && q('', `Votos em ${T.nomePres(d.comp)}, ${gs[''].tit.toLowerCase()}`, 'Parte dos votos válidos para presidente, 2026', regPres)) : ''}</div>`
        + `<div id="camara-municipal">${fx(
          ordemVer ? q('t', 'Vereadores', 'Eleitos em 2024, do mais votado ao menos votado', Q.abre(vs.length, 10, rkVer, { rotulo: `Mostrar os ${vs.length}`, pe: Q.csv(`vereadores_${nomeCsv}`, [['Vereador', x => x[0]], ['Partido', x => x[1]], ['Votos', x => x[2]], ['Eleição de 2026', x => notaVer[x[3]] || '']], vs) })) : quadroCam(12),
          m.fed ? q('t', 'Deputados federais', 'Os 10 mais votados na cidade em 2026', T.deputados(m.fed, uf, 10, { nota: daCidade, csv: `deputados_federais_${nomeCsv}` })) : '',
          m.est ? q('t', estaduais, 'Os 10 mais votados na cidade em 2026', T.deputados(m.est, uf, 10, { nota: daCidade, csv: `deputados_estaduais_${nomeCsv}` }) + Q.leg2([['', 'Eleito'], ['n', 'Suplente ou não eleito']])) : '')}</div>`
        + bancada(d, em, nomeCsv, ordemVer && !SEM[m.id] ? q('p', 'Câmara Municipal', `${n(vs.length)} cadeiras eleitas em 2024`, Q.cadeiras(cad) + Q.tabPartidos(cad, 8)) : '')
        + vizinhos(d) + T.fontes(ref, ['eleicoes', 'historico', 'empenhos', 'prefeitos_tse', 'cadsuas', 'digisus', 'diarios_municipais', 'sites_prefeituras', 'noticias_prefeitos', 'mapas']),
      programas: () => programas(d, nomeCsv, { regs: posicoes(d, gs[''], med, ['bf', 'casas', 'pac', 'medicos'], 0), tit: gs[''].tit, nomeUf }),
    };
    P.abasDaFicha(el, {
      abas: { '': 'Resumo', ...(temPerfil ? { perfil: 'Perfil' } : {}), emendas: 'Emendas', repasses: 'Repasses', politica: 'Política', programas: 'Programas' },
      notas: { '': 'O principal de cada parte', perfil: m.censo ? 'Idade, renda, escola, IDH' : 'Escola e nascimentos', emendas: em.length ? `${R(soma(em, 'emp'), soma(em, 'emp') >= 1e8 ? 0 : 1)} desde ${ref.em.anos[0]}` : 'Nenhuma para a cidade', repasses: m.rep && j >= 0 ? `${R(m.rep.total[j])} em ${ref.rep.anos[j]}` : SEM[m.id] ? 'Não há prefeitura' : 'Nenhum registro', politica: SEM[m.id] ? 'Votos e bancada' : 'Prefeito, votos e bancada', programas: 'Bolsa Família, casas, PAC' },
      corpo: k => CORPO[k](), depois: k => { if (k === 'emendas') T.ligaEmendas({ l: em, ref, csv: nomeCsv, pop: m.pop, par: par.em, quais: doMeio }); if (k === 'politica') C.liga(document.getElementById('painel-politica')); },
      onde: { perfil: 'perfil', emendas: 'emendas', repasses: 'repasses', prefeitura: 'politica', historico: 'politica', 'camara-municipal': 'politica', parlamentares: 'politica', eleicoes: 'politica', vizinhos: 'politica', programas: 'programas', 'novo-pac': 'programas', mcmv: 'programas', 'bolsa-familia': 'programas', 'mais-medicos': 'programas' },
      padrao: P.param('aba') === 'dinheiro' ? 'emendas' : '',
    });
    P.irParaAncora();
  }

  // Quem saiu desde a eleição de 2024: quando, por quê e onde está escrito. A renúncia para concorrer só tem o limite, porque o TSE não publica o dia
  function quemSaiu(c) {
    const l = c.saidas || [];
    if (!l.length) return '';
    const dia = x => x.em ? `em ${quando(x.em)}` : x.ate ? `até ${quando(x.ate)}` : x.motivo === 'nao_encontrado' ? '' : 'sem data publicada';
    return `<h3 class="tit3">${l.length > 1 ? 'Quem saiu, e por quê' : 'Por que mudou'}</h3>${Q.tq([['Quem saiu'], ['O que houve']], l.map(x => [`${esc(x.nome)}${x.partido ? ` <span class="nada">${lPart(x.partido)}</span>` : ''}`,
      `${esc([P.maiuscula(x.rotulo), dia(x)].filter(Boolean).join(', '))}${[x.tomou_posse ? '' : 'Não chegou a tomar posse.', x.detalhe || '', x.temporaria ? 'Pode voltar ao cargo.' : ''].filter(Boolean).map(t => `<span class="sub">${esc(t)}</span>`).join('')}<span class="sub">${`<a class="liga" href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.fonte)}</a>`}${x.fonte_data ? `, ${quando(x.fonte_data)}` : ''}</span>`]))}`;
  }

  // Quem está no cargo hoje, sempre com a fonte e a data; sem confirmação, "a confirmar" com o motivo. O eleito fica ao lado.
  function prefeitura(m, ref) {
    const c = m.no_cargo, p = m.prefeito || {}, liga = (u, t) => `<a class="liga" href="${esc(u)}" target="_blank" rel="noopener">${esc(t)}</a>`, com = (nome, s) => `${esc(nome)}${s ? ` <span class="nada">${lPart(s)}</span>` : ''}`;
    if (!c) return [];
    const certo = c.situacao !== 'a_confirmar';
    const nota = !c.partido_fonte ? '' : c.partido_url ? `${liga(c.partido_url, c.partido_fonte)}, em ${quando(c.partido_data)}` : c.partido_atual ? `${esc(c.partido_fonte)}${c.partido_data && !/lista do TSE de/.test(c.partido_fonte) ? `, ${/^dirige/.test(c.partido_fonte) ? 'desde' : 'em'} ${quando(c.partido_data)}` : ''}` : `${esc(c.partido_fonte)}; pode ter mudado`;
    const hoje = certo ? `${Q.tq([['Dado'], ['', 1]], [['No cargo', `${esc(c.nome)}${SITUACAO[c.situacao] ? `<span class="sub">${esc(SITUACAO[c.situacao])}</span>` : ''}`], ...(c.nome_completo !== c.nome ? [['Nome completo', esc(c.nome_completo)]] : []), ...(c.desde ? [['Desde', quando(c.desde)]] : []), ['Partido', `${c.partido ? lPart(c.partido) : nota ? 'Não encontrado' : 'Não informado nas fontes'}<span class="sub">${nota}</span>${c.partido_duvida ? `<span class="sub">${c.partido_em_grupo ? '' : 'As fontes discordam. '}${esc(c.partido_duvida)}</span>` : ''}`]], 'cad-t')}
        ${c.obs ? `<p style="margin-top:10px">${esc(c.obs)}</p>` : ''}
        ${c.substituto ? `<p class="fonte">${esc(c.substituto.nome)} assinou como prefeito em exercício em ${quando(c.substituto.data)}. Substituição curta, por férias ou viagem, não muda quem está no cargo. ${liga(c.substituto.url, 'Ver o diário')}</p>` : ''}
        ${c.processo ? `<p class="fonte">No noticiário, em ${quando(c.processo.data)}: ${liga(c.processo.url, c.processo.titulo)}</p>` : ''}
        <p class="fonte">Confirmado por ${c.fontes.map(x => `${liga(x.url, x.nome)}${x.data ? ` (${quando(x.data)})` : ''}`).join(', ')}.${c.grau ? ` Grau de prova ${c.grau}: ${GRAU[c.grau]}.` : ''}</p>`
      : `<p style="margin-top:10px">${esc(c.motivo)}</p><p class="fonte">O nome só aparece aqui com uma fonte que confirme quem está no cargo.</p>`;
    return [`<div class="q g" id="prefeitura"><h2>${certo ? 'Quem está na prefeitura' : 'Quem está na prefeitura: a confirmar'}</h2><p class="sub">${certo ? `Conferido em ${quando(c.conferido_em)}` : ''}</p>${hoje}</div>`,
      q('p', 'Na eleição', p.nome ? `${data(p.data)}${p.suplementar ? ', eleição suplementar' : ''}` : '', `${p.nome ? Q.tq([['Cargo'], ['Eleito']], [['Prefeitura', com(p.urna || p.nome, p.partido)], ...(p.vice ? [['Vice', com(p.vice, p.vice_partido)]] : [])]) : '<p class="sub">O arquivo do TSE não traz prefeito eleito neste município.</p>'}${quemSaiu(c)}<p class="fonte">Não existe cadastro público de prefeitos em exercício. O painel cruza eleição, cadastros, diários oficiais, sites das prefeituras e imprensa. <a href="/sobre#prefeitos">Como é feito</a></p>`)];
  }

  // Quem se elegeu prefeito desde 2004 e quanto o PT teve no 2º turno para presidente desde 2002, um quadro ao lado do outro (pedido do André de
  // 26/12/2026). O arquivo do TSE diz quem foi eleito; quem assumiu no meio só aparece quando a eleição seguinte mostra
  function historico(d, nomeCsv, naCidade) {
    const { m, comp } = d, l = m.prefeitos || [], pt = (comp.pres || {}).pt, v = m.pt || [];
    return `<div id="historico">${fx(l.length ? quadroPrefeitos(m, l, nomeCsv) : '', pt && v.some(x => x != null) ? quadroPt(m, pt, v, nomeCsv, naCidade, l.length ? '' : 'i') : '')}</div>`;
  }
  function quadroPrefeitos(m, l, nomeCsv) {
    // x = [ano da eleição de outubro, data, turno, suplementar, nome, partido, % dos votos válidos, nome completo se o de urna não basta], da mais nova para a mais antiga
    const c = m.no_cargo || {}, ult = l[0][0], depois = m.assumiu || {}, linhas = [];
    const chegou = ano => { const a = depois[ano]; return a ? `${a[3] ? `${a[2] ? 'A' : 'O'} vice, ${esc(a[0])} (${esc(part(a[1]))}),` : `${esc(a[0])} (${esc(part(a[1]))})`} disputou a eleição de ${+ano + 4} já como ${a[2] ? 'prefeita' : 'prefeito'}.` : ''; };
    const hoje = ['vice', 'vice_exercicio', 'interino', 'outro'].includes(c.situacao) ? `Hoje no cargo: ${esc(c.nome)}${c.partido ? ` (${esc(part(c.partido))})` : ''}.` : '';
    for (let ano = ult; ano >= l[l.length - 1][0]; ano -= 4) {
      const xs = l.filter(x => x[0] === ano), fim = ano === ult ? hoje : chegou(ano);      // quem assumiu veio depois do último eleito do mandato
      if (!xs.length) linhas.push({ ano, sub: ['O TSE não traz quem se elegeu.', fim] });
      xs.forEach((x, i) => linhas.push({ ano: x[1].slice(0, 4), x, sub: [x[7] ? `${esc(x[7])}.` : '', x[3] ? `Eleição suplementar, em ${data(x[1])}.` : '', x[6] == null ? 'O TSE não traz a votação completa.' : '', i ? '' : fim] }));
    }
    const li = y => { const s = y.sub.filter(Boolean).join(' '), sub = s ? `<span class="sub">${s}</span>` : '', x = y.x; return !x ? `<li><span>${y.ano}</span><span class="nada">Sem registro${sub}</span></li>` : `<li><span>${y.ano}</span><span>${esc(x[4])} <span class="nada">${esc(part(x[5]))}</span>${sub}</span><span>${x[6] == null ? '' : pc(x[6])}</span>${x[6] == null ? '' : Q.trilho(x[6], 100)}</li>`; };
    return q('', `Prefeitos eleitos desde ${linhas[linhas.length - 1].ano}`, 'Parte dos votos válidos de cada um, com o partido da época', `<ol class="bh bh--ano">${linhas.map(li).join('')}</ol>
      <div class="pe">${Q.csv(`prefeitos_${nomeCsv}`, [['Eleição', y => y.x ? data(y.x[1]) : y.ano], ['Tipo', y => !y.x ? '' : y.x[3] ? 'suplementar' : 'ordinária'], ['Turno', y => (y.x || [])[2] || ''], ['Prefeito eleito', y => y.x ? y.x[4] + (y.x[7] ? ` (${y.x[7]})` : '') : 'sem registro no TSE'], ['Partido na eleição', y => y.x ? part(y.x[5]) : ''], ['% dos votos válidos', y => y.x && y.x[6] != null ? n(y.x[6], 1) : ''], ['Quem assumiu', y => y.sub.filter(t => /já como|^Hoje/.test(t)).join(' ')]], linhas)}</div>
      <p class="fonte">TSE. O arquivo registra quem foi eleito. Quem assumiu no meio do mandato só aparece se disputou a eleição seguinte já no cargo.${l.some(x => x[6] === 100) ? ' Com 100%, o eleito era candidato único ou os votos dos outros foram anulados.' : ''} <a href="/sobre#historico">Como é feito</a></p>`);
  }
  function quadroPt(m, pt, v, nomeCsv, naCidade, larg) {
    const { anos } = pt, i0 = v.findIndex(x => x != null), df = m.id === BRASILIA, nomeUf = m.uf_nome === m.nome ? `Estado ${P.deUf(m.uf)}` : m.uf_nome;
    const ser = [{ v, c: 'a', n: m.nome }, ...(df ? [] : [{ v: pt.uf[m.uf], c: 'b', n: nomeUf }]), { v: pt.br, c: 'c', n: 'Brasil' }], linhas = anos.map((a, i) => [a, pt.nomes[i], ...ser.map(s => s.v[i])]);
    return q(larg, 'Votos no PT para presidente, no 2º turno', `Parte dos votos válidos ${naCidade}, de ${anos[0]} a ${anos[anos.length - 1]}`, `${Q.linha(ser, { h: 260, valores: x => n(x, 0), rot: anos.map((a, i) => `<b>${a}</b>${esc(pt.nomes[i])}`), alt: `Votos no PT para presidente no 2º turno em ${m.nome}: ${anos.map((a, i) => `${a}, ${pt.nomes[i]}, ${v[i] == null ? 'sem dado' : pc(v[i])}`).join('; ')}`,
      dica: i => `<b>${anos[i]}, ${esc(pt.nomes[i])}</b>${ser.map(s => `<br>${esc(s.n)}: ${s.v[i] == null ? 'sem dado' : pc(s.v[i])}`).join('')}` })}
      ${Q.leg2([['', esc(m.nome)], ...(df ? [] : [['n', esc(nomeUf)]]), ['c', 'Brasil']])}
      <div class="pe">${Q.csv(`pt_2o_turno_${nomeCsv}`, [['Ano', x => x[0]], ['Candidato do PT', x => x[1]], ...ser.map((s, k) => [`${s.n}, % dos votos válidos`, x => x[k + 2] == null ? '' : n(x[k + 2], 1)])], linhas)}</div>
      <p class="fonte">TSE. O número do Brasil inclui o voto no exterior.${i0 > 0 ? ` Antes de ${anos[i0]}, o TSE não traz votos separados para a cidade.` : ''}</p>`);
  }

  // votos e emendas de quem representa o estado hoje, lado a lado, sem índice que junte os dois
  function bancada({ m, ref, uf }, em, nomeCsv, ao_lado) {
    const vt = Object.fromEntries(m.votos_banc || []), por = {}, v26 = m.v26 || {};
    em.forEach(x => { if (x.pid) por[x.pid] = (por[x.pid] || 0) + x.emp; });
    const base = { deputado: m.fed && m.fed.total, senador: v26.senador && v26.senador.total };
    const l = (uf.banc || []).map((b, i) => ({ id: b[0], nome: b[1], p: b[2], casa: b[3], cargo: b[4], v: vt[i], e: por[b[0]] || 0 })).sort((a, b) => (b.v || 0) - (a.v || 0) || b.e - a.e);
    if (!l.length || !(m.votos_banc || em.length)) return ao_lado ? fx(ao_lado) : '';
    const pcv = x => x.v && base[x.cargo] ? 100 * x.v / base[x.cargo] : null, CARGO = { senador: 'o Senado', deputado: 'a Câmara', governador: 'o governo', vice: 'o governo, como vice', estadual: 'a Assembleia', presidente: 'a Presidência' };
    const corpo = k => Q.tq([['Parlamentar'], ['Votos na cidade', 1], ['Emendas', 1]], l.slice(0, k).map(x => [`<span class="pes">${Q.av(Q.fotoPar(x.id), x.nome)}<span>${Q.lPar(x.id, x.nome)}<span class="sub">${esc(part(x.p))}${CARGO[x.cargo] ? `, disputou ${CARGO[x.cargo]}` : ''}</span></span></span>`, x.v ? `${n(x.v)}<span class="sub">${pcv(x) == null ? '' : pc(pcv(x))}</span>` : `<span class="nada">${x.cargo === 'senador' || x.cargo === 'deputado' ? 'Nenhum' : 'Sem voto ao Congresso'}</span>`, x.e ? R(x.e) : '<span class="nada">Nenhuma</span>']), 'tb');
    return `<div id="parlamentares">${fx(q(ao_lado ? 'g' : 'i', 'Bancada federal em exercício', `Votos de 2026 e emendas de ${ref.em ? `${ref.em.anos[0]} a ${ref.em.anos[ref.em.anos.length - 1]}` : '2023 a 2026'} para a cidade. Uma coluna não explica a outra.`, Q.abre(l.length, 12, corpo, { rotulo: `Mostrar os ${l.length}`, pe: Q.csv(`bancada_${nomeCsv}`, [['Parlamentar', x => x.nome], ['Partido', x => x.p], ['Casa', x => x.casa === 'senado' ? 'Senado' : 'Câmara'], ['Votos na cidade em 2026', x => x.v || ''], ['% dos votos ao cargo', x => pcv(x) == null ? '' : pcv(x).toFixed(2).replace('.', ',')], ['Emendas empenhadas', T.csvVal('e')]], l) })), ao_lado)}</div>`;
  }

  // o mapa mostra onde estão os vizinhos, a tabela diz quem governa cada um
  function vizinhos({ m, linha }) {
    const s = m.mapa;
    if (!s || !(s.div || []).length) return '';
    const viz = s.div.map(([id, x, y]) => Object.assign({}, linha[id], { x, y })).filter(x => x.id).sort((a, b) => (b.pop || 0) - (a.pop || 0)), rot = x => `${esc(x.nome)}${x.uf !== m.uf ? ` <span class="nada">${x.uf}</span>` : ''}`;
    if (!viz.length) return '';
    return `<div id="vizinhos">${fx(q('', 'Quem governa em volta', 'Os números são os da tabela. Clique para abrir a ficha.', mapa({ m, linha }, { numeros: viz.map((x, i) => [x.x, x.y, String(i + 1)]), alt: `${m.nome} e os municípios vizinhos, com o número de cada um na tabela` })), q('', 'Vizinhos', 'Da cidade maior para a menor', Q.abre(viz.length, 10, k => Q.tq([['Cidade'], ['Quem governa'], ['Habitantes', 1]], viz.slice(0, k).map((x, i) => [`<span class="ord-l"><i>${i + 1}</i><span>${Q.lk('/municipio?id=' + x.id, rot(x))}</span></span>`, T.governa(x), n(x.pop)])))))}</div>`;
  }

  // os quatro programas: a posição entre as cidades parecidas e, em cada um, a cidade ao lado do estado e do país
  function programas({ m, ref, uf, eu }, nomeCsv, { regs, tit, nomeUf }) {
    const g = m.prog || {}, og = g.mcmv && g.mcmv.ogu, l = ((g.mcmv || {}).lista || []).slice(), fg = (g.mcmv || {}).fgts || [], bf = g.bf, vazio = t => `<p class="sub" style="margin-top:10px">${t}</p>`;
    const ms = ref.bf && ref.bf.meses, j = ref.rep ? ref.rep.anos.indexOf(ref.rep.ano_cheio) : -1, b = m.rep ? Object.fromEntries(m.rep.blocos) : {}, val = k => (b[k] || [])[j] || 0;
    // valor que a fonte traz com zeros a mais (x[6]): a proposta aparece, o número não entra em barra nem em soma
    const pac = g.pac, duv = pac ? pac.lista.filter(x => x[6]) : [], valorPac = x => x[6] ? '<span class="nada">valor a conferir</span>' : x[4] ? R(x[4]) : '<span class="nada">sem valor na fonte</span>', noUf = m.id === BRASILIA ? {} : uf.prog || {}, noBr = ref.prog || {};
    // a cidade, o estado e o país: v = o valor da cidade, k = a mesma medida nos outros dois
    const lado = (t, v, k, f, mx) => { const x = [[m.nome, v], [nomeUf, noUf[k]], ['Brasil', noBr[k]]].filter(a => a[1] != null); return v == null || x.length < 2 ? '' : `<h3>${t}</h3>${Q.bh(x.map((a, i) => [esc(a[0]), f(a[1]), a[1], null, i ? 'n' : '', i ? '' : 'eu']), mx)}`; };
    const muda = bf ? T.variaBf(bf.fam, ref) : '';
    // cada empreendimento: x[3] são as moradias que valem, x[4] as entregues e x[7] as de contrato desfeito, que não entram na conta
    l.sort((a, b) => b[3] - a[3] || (b[7] || 0) - (a[7] || 0));
    const obra = x => x[3] ? [`${esc(x[0])}<span class="nada">, ${esc((x[2] || '').toLowerCase())}${x[7] ? `, ${n(x[7])} com contrato desfeito` : ''}</span>`, x[4] ? `${n(x[4])} de ${n(x[3])}` : n(x[3]), x[3], x[4]] : [`${esc(x[0])}<span class="nada">, contrato desfeito</span>`, `<span class="nada">${n(x[7])}</span>`, 0, null];
    const titCasas = !og ? 'Minha Casa, Minha Vida' : og.uh ? `Minha Casa, Minha Vida: <b>${n(og.entregues)} de ${n(og.uh)}</b> moradias entregues` : 'Minha Casa, Minha Vida: contrato desfeito';
    return (regs ? fx(q('i', tit, '', regs)) : '')
      + (ref.bf ? `<div id="bolsa-familia">${fx(...(bf ? [q('g', `<b>${plural(bf.familias, 'família', 'famílias')}</b> ${bf.familias === 1 ? 'recebe' : 'recebem'} o Bolsa Família`, `Famílias por mês${muda ? `. ${muda}` : ''}`, T.linhaBf(bf.fam, ref, 320) + `<div class="pe">${T.csvBf(bf.fam, ref, nomeCsv)}</div>`),
        q('p', `Em ${T.mesAno(ms[ms.length - 1])}`, '', Q.tq([['Bolsa Família e Cadastro Único'], ['', 1]], [['Pago no mês', R(bf.valor)], bf.familias && ['Média por família', inteiro(bf.valor / bf.familias)], ['Pessoas nas famílias', n(bf.pessoas)], bf.cadunico && ['Famílias no Cadastro Único', n(bf.cadunico)]].filter(Boolean)) + lado('Parte da população em família atendida', m.pop ? 100 * bf.pessoas / m.pop : null, 'pessoas', v => pc(v, 0), 100) + `<p class="fonte">Ministério do Desenvolvimento e Assistência Social. O benefício vai direto às famílias.</p>`)] : [q('i', 'Bolsa Família', '', vazio('Sem famílias registradas no último mês.'))]))}</div>` : '')
      + (ref.mcmv ? `<div id="mcmv">${fx(q(fg.length ? 'g' : 'i', titCasas, og ? `${og.vigentes > 0 ? `${og.vigentes === 1 ? 'Falta uma' : `Faltam ${n(og.vigentes)}`}. ` : ''}Empreendimentos com recursos do orçamento, do maior para o menor` : '', !og ? vazio('Nenhum empreendimento com recursos do orçamento no município.') : Q.abre(l.length, 10, k => Q.bh(l.slice(0, k).map(obra)), { rotulo: `Mostrar os ${l.length}`, pe: Q.csv(`mcmv_${nomeCsv}`, [['Empreendimento', x => x[0]], ['Modalidade', x => x[1]], ['Situação', x => x[2]], ['Moradias', x => x[3]], ['Entregues', x => x[4]], ['Com contrato desfeito', x => x[7] || 0], ['Valor contratado', T.csvVal(5)], ['Contratação', x => data(x[6])]], l) }) + (og.uh ? Q.leg2([['l', 'Contratadas'], ['', 'Entregues']]) : '') + T.desfeitas(og) + `<p class="fonte">Ministério das Cidades, orçamento até ${data(ref.mcmv.ogu)}.</p>`), fg.length ? q('p', 'Financiadas pelo FGTS', 'Moradias por ano', T.fgts(fg, ref, nomeCsv) + (og ? lado('Moradias do orçamento por mil habitantes', eu.casas, 'casas', v => n(v, 1)) : '')) : '')}</div>` : '')
      + fx(ref.pac ? `<div class="q g" id="novo-pac">${pac ? `<h2>Novo PAC: <b>${plural(pac.n, 'proposta', 'propostas')}</b> ${pac.n === 1 ? 'selecionada' : 'selecionadas'}, ${R(pac.valor)}</h2><p class="sub">Valor da proposta, não do que já foi pago</p>${Q.abre(pac.lista.length, 8, k => Q.bh(pac.lista.slice(0, k).map(x => [`${esc(T.nomePac(x[1]))}<span class="nada">, ${String(x[5]).slice(0, 4)}</span>`, valorPac(x), x[6] ? 0 : x[4], null])), { rotulo: `Mostrar as ${pac.lista.length}`, pe: Q.csv(`novo_pac_${nomeCsv}`, [['Proposta', x => x[0]], ['Programa', x => x[1]], ['Órgão', x => x[2]], ['Objeto', x => x[3]], ['Valor', T.csvVal(4)], ['Valor a conferir na fonte', x => x[6] ? 'sim' : ''], ['Data', x => data(x[5])]], pac.lista) })}${duv.length ? `<p class="sub" style="margin-top:12px">Fora da soma: ${duv.length === 1 ? 'uma proposta que' : `${n(duv.length)} propostas que`} a fonte registra com ${duv.map(x => R(x[4])).filter((x, i, l) => l.indexOf(x) === i).join(' e ')}${duv.length > 1 ? ' cada' : ''}, mais de dez vezes o valor das maiores do mesmo programa. ${Q.lk('/sobre#programas', 'Por quê')}</p>` : ''}` : `<h2>Novo PAC</h2>${vazio(m.id === BRASILIA ? `As propostas do governo distrital estão na ${lEst('DF', 'página do Distrito Federal')}.` : m.id === NORONHA ? `Não há prefeitura para inscrever proposta. As do governo de Pernambuco estão na ${lEst('PE', 'página do estado')}.` : 'Nenhuma proposta da prefeitura selecionada.')}`}<p class="fonte">Transferegov.${m.id === BRASILIA || m.id === NORONHA ? '' : ' Só as propostas que a prefeitura inscreveu: as obras escolhidas pelo governo federal ou inscritas pelo estado não têm lista aberta por município.'}</p></div>` : '',
        ref.mm ? `<div class="q ${ref.pac ? 'p' : ''}" id="mais-medicos"><h2>Mais Médicos</h2>${g.mm && g.mm[0] ? `<p class="sub">Médicos em atividade</p><span class="num">${n(g.mm[1])}</span><p class="sub">De ${plural(g.mm[0], 'vaga ativa', 'vagas ativas')}.</p>${lado('Médicos do programa por 10 mil habitantes', eu.medicos, 'medicos', v => n(v, 1))}` : vazio('Sem vaga ativa do programa no município.')}<p class="fonte">Ministério da Saúde, ${data(ref.mm.em)}.</p></div>` : '',
        m.rep && j >= 0 && !ref.pac ? q('', `Saúde e educação em ${ref.rep.anos[j]}`, 'Parte dos repasses à prefeitura', Q.bh([['Saúde', R(val('saude')), val('saude'), null], ['Educação, com o Fundeb', R(val('educacao') + val('fundeb')), val('educacao') + val('fundeb'), null], ['Assistência social', R(val('assistencia')), val('assistencia'), null]]) + vai('repasses', 'Ver os repasses')) : '')
      + T.fontes(ref, ['bolsa_familia', 'mcmv', 'novo_pac', 'mais_medicos', 'transferencias', 'municipios']);
  }
})();
