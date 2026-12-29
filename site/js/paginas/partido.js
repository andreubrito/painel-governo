/* Ficha de partido, no modelo Ficha: cinco abas embaixo do nome (?aba=): bancada (quem lidera
   em cada Casa, a posição do partido entre os outros, cadeiras, de onde vem, quem é e quem trocou de partido), votos e discursos, emendas, prefeitos e proposições. */
(function () {
  'use strict';
  const { esc, json, num, data, lProp, fonte, UFS } = P;
  const { n, R, Rx, pc, part, plural, soma, fx, q } = Q;
  const arq = s => s.replace(/[^A-Za-z0-9ÀÁÂÃÉÊÍÓÔÕÚÇàáâãéêíóôõúç_-]/g, '_');
  const CASAS = { camara: ['Câmara', 'na Câmara', 'deputado', 'deputados', 513], senado: ['Senado', 'no Senado', 'senador', 'senadores', 81] };
  const taxaDe = x => x && x.n ? 100 * x.al / x.n : null;
  const uma = {}, guardado = u => uma[u] || (uma[u] = json(u));

  const temTom = f => Object.keys(CASAS).some(c => (f.casas[c].membros || []).some(m => m.tl));
  const uf = s => `<span class="com-band">${P.bandeira(s, 'band--fio')}${P.lEst(s, UFS[s])}</span>`;
  const hab = v => v >= 1e6 ? `${n(v / 1e6, 1)} ${v >= 2e6 ? 'milhões' : 'milhão'}` : v >= 1e4 ? `${n(Math.round(v / 1e3))} mil` : n(v);
  const quem = m => Q.pes(Q.av(Q.fotoPar(m.id), m.nome), Q.lPar(m.id, m.nome), m.uf || '');

  // ---------- o alto ----------
  function lideres(f) {
    const l = Object.keys(CASAS).map(c => {
      const x = f.casas[c];
      return x.lider ? `<div class="quem quem--p">${Q.retrato(Q.fotoPar(x.lider), 'Foto oficial', x.lider_nome, { l: 72 })}<div><h2>${Q.lPar(x.lider, x.lider_nome)}</h2><p class="sub">${esc(x.lider_titulo || 'Líder')} ${CASAS[c][1]}${x.lider_uf ? `, ${esc(UFS[x.lider_uf] || x.lider_uf)}` : ''}</p></div></div>` : '';
    }).join('');
    // o nome do bloco da Câmara é a lista de quem está nele; o de uma federação é próprio
    const bc = f.casas.camara.bloco || '', bs = f.casas.senado.bloco, lista = a => a.length > 1 ? a.slice(0, -1).join(', ') + ' e ' + a[a.length - 1] : a[0];
    const socios = [...new Set(bc.split(', ').flatMap(x => x.replace(/^Federação /, '').split(' ')))].filter(x => x && x !== f.sigla).map(part);
    const alianca = [/^Federação [^,]+$/.test(bc) ? `Na Câmara, integra a ${esc(bc.replace(/ - .*/, '').split(' ').map(part).join(' '))}.` : bc && socios.length ? `Na Câmara, forma bloco com ${esc(lista(socios))}.` : '', bs ? `No Senado, está no Bloco ${esc(bs)}.` : ''].filter(Boolean).join(' ');
    return l + (alianca ? `<p class="sub quem__fed">${alianca} <a class="liga" href="/congresso/bancadas#camara-blocos">Ver blocos e federações</a></p>` : '');
  }
  function posicoes(f, T) {
    const pos = (rot, k, fmt, frase, filtro = x => x[k] > 0) => {
      const eu = T.find(x => x.sigla === f.sigla), vs = T.filter(x => x.sigla !== f.sigla && x[k] != null && filtro(x)).map(x => [part(x.sigla), x[k]]);
      if (!eu || eu[k] == null || !filtro(eu) || !vs.length) return null;
      const p = vs.filter(x => x[1] > eu[k]).length + 1;
      return [rot, fmt(eu[k]), Q.regua(vs, [part(f.sigla), eu[k]], fmt, `${rot}: ${fmt(eu[k])}, ${p}º de ${vs.length + 1}`), frase(p, vs.length + 1, eu)];
    };
    const inteiro = v => n(v), c27 = f.eleitos_2027, hoje = (f.prefeitos || {}).hoje;
    return Q.regs([
      pos('Deputados federais', 'camara', inteiro, p => `${p === 1 ? 'Maior' : `${p}ª maior`} bancada. ${c27.camara ? `Elegeu ${n(c27.camara)} para 2027` : 'Não elegeu nenhum para 2027'}`),
      pos('Senadores', 'senado', inteiro, p => `${p === 1 ? 'Maior' : `${p}ª maior`} bancada. ${c27.senado ? `Terá ${n(c27.senado)} em 2027` : 'Não terá nenhum em 2027'}`),
      pos('Voto com o governo na Câmara, desde 2023', 'gov_camara', v => pc(v), (p, t) => `${p === 1 ? 'Maior' : `${p}ª maior`} taxa entre ${t} partidos${f.casas.senado.governismo.taxa != null ? `. No Senado, ${pc(f.casas.senado.governismo.taxa)}` : ''}`, () => true)
        || pos('Voto com o governo no Senado, desde 2023', 'gov_senado', v => pc(v), (p, t) => `${p === 1 ? 'Maior' : `${p}ª maior`} taxa entre ${t} partidos`, () => true),
      pos('Prefeitos eleitos em 2024', 'prefeitos', inteiro, (p, t, eu) => `${p === 1 ? 'Maior' : `${p}º maior`} número. ${P.maiuscula(hab(eu.habitantes))} de habitantes${hoje ? `<br>Hoje, ${n(hoje.n)} dos ${n(hoje.confirmados)} já conferidos` : ''}`.replace('mil de habitantes', 'mil habitantes')),
    ].filter(Boolean), 'Cada ponto é um partido; o risco marca o do meio. A lista de deputados e senadores é a de quem está em exercício.');
  }

  // ---------- bancada ----------
  function abaBancada(f) {
    const cad = Object.entries(CASAS).flatMap(([c, r]) => [[`${r[0]}, hoje`, f.casas[c].bancada, r[4], c], [`${r[0]}, 2027`, f.eleitos_2027[c], r[4], c]]);
    const deps = f.casas.camara.membros, ufs = Object.entries(deps.reduce((a, m) => (a[m.uf] = (a[m.uf] || 0) + 1, a), {})).sort((a, b) => b[1] - a[1] || UFS[a[0]].localeCompare(UFS[b[0]], 'pt-BR'));
    const alto = fx(q('t', 'Cadeiras hoje e em 2027', 'A barra inteira é a Casa', Q.bh(cad.map(([rot, v, tot, c]) => [rot, `${n(v)} <span class="nada">de ${tot}</span>`, v / tot, null, c === 'camara' ? 'cam' : 'sen']), 1) + `<p class="fonte">2027: resultado oficial do TSE; no Senado, somam-se os mandatos que vão até 2031.</p>`),
      ufs.length ? q('t', 'De onde são os deputados', `Deputados em exercício, por estado`, `<div id="mapaDep" class="mapa-em"></div>`) : '',
      ufs.length ? q('t', 'Estados com mais deputados', `${plural(ufs.length, 'estado tem', 'estados têm')} deputado do partido`, Q.abre(ufs.length, 8, k => Q.bh(ufs.slice(0, k).map(([s, v]) => [uf(s), n(v), v]), ufs[0][1]), { pe: Q.csv(`deputados_por_estado_${f.sigla}`, [['UF', x => x[0]], ['Estado', x => UFS[x[0]]], ['Deputados em exercício', x => x[1]]], ufs) })) : '');
    const casas = Object.keys(CASAS).filter(c => f.casas[c].bancada);
    const lista = casas.length ? fx(...casas.map(c => q('', `${P.maiuscula(CASAS[c][3])} em exercício`, 'Voto com o governo nas votações de Plenário em que ele orientou, desde 2023', `<div id="m-${c}"></div>`))) : '';
    const mov = f.movimentos, ent = mov.filter(m => m.para === f.sigla).length;
    const linha = m => [data(m.data), quem(m), m.para === f.sigla ? (m.de === 'S/PARTIDO' ? 'Entrou; estava sem partido' : `Veio ${esc(Q.doPart(m.de))}`) : m.para === 'S/PARTIDO' ? 'Saiu e ficou sem partido' : `Foi ${esc(Q.paraPart(m.para))}`];
    const trocas = mov.length ? fx(q('i', `${plural(ent, 'entrada', 'entradas')} e ${plural(mov.length - ent, 'saída', 'saídas')} desde a posse de 2023`, 'Trocas de partido de deputados e senadores na legislatura',
      Q.abre(mov.length, 6, k => Q.tq([['Data'], ['Parlamentar'], ['Movimento']], mov.slice(0, k).map(linha), 'mud mud--3'), { passo: 40, pe: Q.csv(`movimentos_${f.sigla}`, [['Data', m => data(m.data)], ['Parlamentar', m => m.nome], ['UF', m => m.uf], ['Casa', m => P.CASAS[m.casa]], ['De', m => m.de], ['Para', m => m.para]], mov) }))) : '';
    return alto + lista + trocas + fonte(f.fonte);
  }
  async function depoisBancada(f) {
    for (const c of Object.keys(CASAS)) if (f.casas[c].bancada) {
      P.tabela(`#m-${c}`, {
        linhas: f.casas[c].membros, nomeCsv: `bancada_${f.sigla}_${c}`, ordenar: 'nome', dir: 'asc', limite: 10, passo: 200, contagem: k => plural(k, CASAS[c][2], CASAS[c][3]),
        celular: m => Q.cel({ foto: Q.av(Q.fotoPar(m.id), m.nome), nome: Q.lPar(m.id, m.nome), sub: esc(m.uf || ''), v: pc(m.gov), tr: Q.trilho(m.gov || 0, 100) }),
        colunas: [{ id: 'nome', rot: 'Nome', html: quem }, { id: 'gov', rot: 'Com o governo', cls: 'n col-barra', ordem: 'desc', html: m => m.gov == null ? '<span class="nada">Sem voto</span>' : `${pc(m.gov)}${Q.trilho(m.gov, 100)}`, csv: m => m.gov }],
        csvColunas: [{ id: 'nome', rot: 'Nome' }, { id: 'uf', rot: 'UF' }, { id: 'gov', rot: 'Voto com o governo (%)' }, { id: 'nv', rot: 'Votações' }],
      });
    }
    const cx = document.getElementById('mapaDep');
    if (!cx) return;
    try {
      const br = await guardado('mapa/BR.json'), c = {}; f.casas.camara.membros.forEach(m => { c[m.uf] = (c[m.uf] || 0) + 1; });
      const fz = Q.faixas(Object.values(c));
      P.mapa(cx, br.w, br.h, br.uf.map(([s, d]) => [s, d, fz.tom(c[s] || 0), '/estado?uf=' + s + '&aba=politica', UFS[s], c[s] ? plural(c[s], 'deputado', 'deputados') : 'nenhum deputado']), `Deputados do ${part(f.sigla)} por estado`, 'mapa--claro');
      cx.insertAdjacentHTML('afterend', fz.leg);
    } catch (e) { cx.innerHTML = '<p class="sub">O mapa não está disponível nesta atualização.</p>'; }
  }

  // ---------- votos e discursos ----------
  function abaGoverno(f, gov) {
    const G = gov.partidos, casas = Object.keys(CASAS).filter(c => Object.keys(f.casas[c].governismo_ano || {}).length), anos = [...new Set(casas.flatMap(c => Object.keys(f.casas[c].governismo_ano)))].sort();
    if (!anos.length) return `<p class="vazio">Sem votos nominais com orientação do Governo nesta legislatura.</p>${fonte(f.fonte)}`;
    const media = (c, a) => { const l = Object.values(G[c] || {}).map(x => x[a]).filter(Boolean); return l.length ? 100 * soma(l, 'al') / soma(l, 'n') : null; };
    const evolucao = c => {
      const x = f.casas[c].governismo_ano, v = anos.map(a => taxaDe(x[a])), m = anos.map(a => media(c, a)), k = v.length - 1 - v.slice().reverse().findIndex(y => y != null);
      return q(casas.length === 1 ? 'g' : '', `${pc(v[k])} de voto com o governo ${CASAS[c][1]} em ${anos[k]}`, `${CASAS[c][0]}: parte dos votos iguais à orientação do governo, por ano`,
        Q.linha([{ v, c: 'a', n: part(f.sigla) }, { v: m, c: 'b', n: 'Casa toda' }], { h: 180, fim: true, rot: anos, alt: `Voto com o governo por ano: ${anos.map((a, i) => `${a}, ${pc(v[i])}, média ${CASAS[c][1]} ${pc(m[i])}`).join('; ')}`,
          dica: i => `<b>${anos[i]}</b><br>${esc(part(f.sigla))}: ${v[i] == null ? 'sem votação' : `${pc(v[i])}, em ${n(x[anos[i]].n)} votos`}<br>Média ${CASAS[c][1]}: ${pc(m[i])}` }));
    };
    const todos = Object.keys(CASAS).flatMap(c => f.casas[c].membros.filter(m => m.gov != null && m.nv >= 20)), ordem = todos.slice().sort((a, b) => b.gov - a.gov), k = Math.min(8, Math.floor(ordem.length / 2));
    const rk = l => Q.rank(l.map(m => ({ foto: Q.av(Q.fotoPar(m.id), m.nome), nome: m.nome, url: '/parlamentar?id=' + m.id, part: m.uf, v: m.gov, el: 1, txt: pc(m.gov), d: `${plural(m.nv, 'votação', 'votações')} com orientação do governo` })), null, 100);
    const divergem = k >= 2 ? fx(q('', 'Quem mais vota com o governo', `Em exercício, com 20 ou mais votações desde 2023`, rk(ordem.slice(0, k))), q('', 'Quem menos vota com o governo', 'No mesmo recorte, do menor para o maior', rk(ordem.slice(-k).reverse()))) : '';
    return fx(...casas.map(evolucao)) + '<div id="porTema"></div>' + divergem + P.comoCalcula(`${esc(gov.definicao)} Na linha por ano e por tema, conta o voto de quem estava no partido na data de cada votação. O tema é o que a Câmara dá a cada proposição, também às que o Senado votou.`, 'governo') + fonte(f.fonte) + (temTom(f) ? tom(f) : '');
  }
  function tom(f) {
    const casas = Object.keys(CASAS).filter(c => (f.casas[c].membros || []).some(m => m.tl)), minP = f.minimo_partido_tom || 3, minD = f.minimo_tom || 5;
    const nums = c => {
      const t = f.casas[c].tom || {}, k = t.cont || {};
      return `<div class="nums"><div><b>${t.media != null ? pc(t.media) : '—'}</b><span class="sub">${t.media != null ? `de apoio, média de ${plural(t.n, 'parlamentar', 'parlamentares')}` : `a média pede ${minP} parlamentares com ${minD} ou mais discursos que avaliam o governo; há ${n(t.n || 0)}`}</span></div>
        <div><b>${n(k.apoia || 0)}</b><span class="sub">discursos apoiam o governo</span></div><div><b>${n(k.critica || 0)}</b><span class="sub">criticam, entre ${n(t.lidos || 0)} lidos</span></div></div>`;
    };
    return `<div id="tom">${fx(...casas.map(c => q(casas.length === 1 ? 'i' : '', `Tom dos discursos ${CASAS[c][1]}`, 'Cada ponto é um parlamentar: à direita, vota mais com o governo; no alto, apoia mais nos discursos', `${nums(c)}<div id="gTom-${c}"></div>`)))}
      ${fx(q('i', 'Discurso de cada parlamentar', 'Quem está em exercício e tem discursos lidos', '<div id="tTom"></div>'))}
      <p class="fonte">O tom de cada discurso é lido pelo Claude, modelo de inteligência artificial da Anthropic, a partir do texto oficial: apoia, critica, misto, cita o governo sem avaliar ou não trata dele. Apoio nos discursos: apoia vale 1, misto vale meio e critica vale 0, entre os que avaliam o governo; a porcentagem de cada parlamentar aparece com ao menos ${n(minD)} desses discursos. Média do partido: a média simples desses parlamentares, cada um com o mesmo peso, quando há ao menos ${n(minP)} deles. O trecho de cada discurso está na ficha do parlamentar. <a class="liga" href="/sobre#tom">Método completo</a></p>
      ${fonte(f.fonte_tom, 'leitura do tom fora do site, conferida por trecho literal')}</div>`;
  }
  // voto na horizontal, discurso na vertical; na linha, os dois dizem o mesmo
  function nuvemTom(f, c) {
    const el = document.getElementById(`gTom-${c}`), pts = f.casas[c].membros.filter(m => m.tom != null && m.gov != null), W = 560, H = 320, m = 8;
    if (!el) return;
    if (!pts.length) { el.innerHTML = `<p class="sub">Ninguém tem, ao mesmo tempo, voto com o governo e ao menos ${n(f.minimo_tom || 5)} discursos que o avaliam.</p>`; return; }
    const X = v => +(m + v / 100 * (W - 2 * m)).toFixed(1), Y = v => +(H - m - v / 100 * (H - 2 * m)).toFixed(1);
    el.innerHTML = `<div class="plano"><span class="plano__y"><span>100% de apoio nos discursos</span><span>0%</span></span>${Q.pontos(W, H, 12, [{ c: 'f', pts: pts.map(p => [X(p.gov), Y(p.tom), `<b>${esc(p.nome)}</b>${p.uf ? `, ${p.uf}` : ''}<br>${pc(p.gov)} de voto com o governo<br>${pc(p.tom)} de apoio nos discursos`, '/parlamentar?id=' + encodeURIComponent(p.id)]) }],
      `Voto com o governo e apoio nos discursos: ${pts.map(p => `${p.nome}, ${pc(p.gov)} e ${pc(p.tom)}`).join('; ')}`, `<path class="diag" d="M${X(0)} ${Y(0)}L${X(100)} ${Y(100)}"/>`, 'pt--plano')}<span class="plano__x"><span>0%</span><span>100% de voto com o governo</span></span></div><p class="fonte">Abaixo da linha tracejada, o discurso é menos favorável ao governo que o voto.</p>`;
  }
  // por tema, a bancada ao lado da Casa inteira. O Senado orienta poucas votações: entra quando há ao menos três temas
  async function porTema(f) {
    const cx = document.getElementById('porTema');
    let D;
    if (!cx) return;
    try { D = await TM.carrega(); } catch (e) { return; }   // o resto da aba não depende deste quadro
    cx.innerHTML = fx(...Object.keys(CASAS).map(c => {
      const ls = TM.temas(D, c, '').map(x => ({ id: x.id, nome: x.nome, v: x.v, x: TM.doPartido(x, f.sigla, c), outros: [x.x] })).filter(x => x.x != null);
      return ls.length < 3 ? '' : [c, ls];
    }).filter(Boolean).map(([c, ls], i, l) => q(l.length > 1 ? '' : 'i', `Voto com o governo por tema ${CASAS[c][1]}`, `Os temas com mais votações desde 2023, do que mais acompanha o governo ao que menos acompanha`,
      TM.quadro(ls, { nomes: [[P.maiuscula(part(f.sigla)), TM.coluna(f.sigla)], [CASAS[c][0], CASAS[c][0]]], conta: ['votação', 'votações'], csv: `voto_por_tema_${f.sigla}_${c}`, link: x => `<a href="${TM.lista(c, '', x.id)}">${esc(x.nome)}</a>` }) + `<a class="ver" href="/congresso/votacoes?aba=temas${c === 'senado' ? '&casa=senado' : ''}">Comparar os partidos</a>`)));
  }
  function depoisGoverno(f) {
    porTema(f);
    if (!document.getElementById('tTom')) return;
    Object.keys(CASAS).forEach(c => nuvemTom(f, c));
    const ls = Object.keys(CASAS).flatMap(c => f.casas[c].membros.filter(m => m.tl).map(m => Object.assign({ casa: c }, m))), tc = (m, k) => (m.tc || {})[k] || 0, min = f.minimo_tom || 5;
    const apoio = m => m.tom != null ? pc(m.tom) : `<span class="nada">${n(m.tav || 0)} de ${n(min)}</span>`;
    P.tabela('#tTom', {
      linhas: ls, nomeCsv: `tom_discursos_${f.sigla}`, ordenar: 'tom', dir: 'asc', limite: 10, passo: 200, contagem: k => plural(k, 'parlamentar', 'parlamentares'),
      celular: m => Q.cel({ foto: Q.av(Q.fotoPar(m.id), m.nome), nome: Q.lPar(m.id, m.nome), sub: `${CASAS[m.casa][0]}, ${esc(m.uf || '')}`, v: apoio(m), vs: 'de apoio', pe: `Vota ${pc(m.gov)} com o governo. ${plural(tc(m, 'apoia'), 'discurso apoia', 'discursos apoiam')}, ${plural(tc(m, 'critica'), 'critica', 'criticam')}, em ${n(m.tl)} lidos.` }),
      colunas: [{ id: 'nome', rot: 'Parlamentar', html: m => Q.pes(Q.av(Q.fotoPar(m.id), m.nome), Q.lPar(m.id, m.nome), `${CASAS[m.casa][0]}, ${esc(m.uf || '')}`) }, { id: 'gov', rot: 'Voto com o governo', cls: 'n', ordem: 'desc', html: m => pc(m.gov) }, { id: 'tom', rot: 'Apoio nos discursos', cls: 'n', ordem: 'desc', html: apoio },
        { id: 'ap', rot: 'Apoiam', cls: 'n', ordem: 'desc', v: m => tc(m, 'apoia') }, { id: 'cr', rot: 'Criticam', cls: 'n', ordem: 'desc', v: m => tc(m, 'critica') }, { id: 'tl', rot: 'Lidos', cls: 'n', ordem: 'desc' }],
      csvColunas: [{ id: 'nome', rot: 'Nome' }, { id: 'uf', rot: 'UF' }, { id: 'casa', rot: 'Casa', v: m => CASAS[m.casa][0] }, { id: 'gov', rot: 'Com o governo (%)' }, { id: 'tom', rot: 'Apoio nos discursos (%)' }, { id: 'ap', rot: 'Apoiam', v: m => tc(m, 'apoia') }, { id: 'cr', rot: 'Criticam', v: m => tc(m, 'critica') }, { id: 'tl', rot: 'Lidos' }],
    });
  }

  // ---------- emendas: só as individuais de quem hoje está no partido ----------
  const pago = x => x[4] + x[5], daVez = f => f.emendas.anos.find(x => x[0] === f.emendas.ano) || f.emendas.anos[f.emendas.anos.length - 1];
  function abaEmendas(f) {
    const a = f.emendas.anos, u = daVez(f), link = `/emendas?aba=autores&partido=${encodeURIComponent(f.sigla)}`, falta = soma(a, 2) - a.reduce((t, x) => t + pago(x), 0);
    const autores = f.emendas.autores.slice(0, 8);
    return fx(q('p', `<b>${Rx(u[2])}</b> empenhados em ${u[0]}, ${pc(100 * pago(u) / u[2], 0)} já pagos`, `Emendas individuais de ${plural(f.emendas.n_autores, 'parlamentar que hoje está', 'parlamentares que hoje estão')} no partido`,
        Q.cols(a.map(x => [String(x[0]), x[2], pago(x), `<b>${x[0]}</b><br>${R(x[2])} empenhados<br>${R(pago(x))} pagos<br>${plural(x[1], 'emenda', 'emendas')}`]), 190, { topo: v => R(v).replace(/^R\$\s/, ''), alt: `Emendas por ano: ${a.map(x => `${x[0]}, ${R(x[2])}`).join('; ')}` }) + Q.leg2(Q.EMP_PAGO) + `<p class="sub">De ${a[0][0]} a ${a[a.length - 1][0]}, faltam pagar ${Rx(falta)}.</p><a class="ver" href="${link}">Ver autor por autor</a>`),
      q('g', 'Quem empenhou mais desde ' + a[0][0], 'Do maior para o menor, com a parte já paga', Q.rank(autores.map(x => ({ foto: Q.av(Q.fotoPar(x.id), x.nome), nome: x.nome, url: '/parlamentar?id=' + x.id + '&aba=emendas', part: x.uf, v: x.empenhado, el: 1, pago: x.pago, txt: R(x.empenhado), d: `${plural(x.n, 'emenda', 'emendas')}. ${R(x.pago)} já pagos` }))) + Q.csv(`emendas_autores_${f.sigla}`, [['Parlamentar', x => x.nome], ['UF', x => x.uf], ['Emendas', x => x.n], ['Empenhado', x => P.reaisCsv(x.empenhado)], ['Pago', x => P.reaisCsv(x.pago)]], f.emendas.autores)))
      + `<div id="emOnde"></div><p class="fonte">Partido atual de cada parlamentar, mesmo que a emenda seja de quando estava em outro. Empenho é a reserva do dinheiro; pagamento inclui os restos a pagar quitados nos anos seguintes.</p>${fonte(f.emendas.fonte)}`;
  }
  async function depoisEmendas(f) {
    const cx = document.getElementById('emOnde'), u = daVez(f)[0];
    let D, A;
    try { [D, A] = await Promise.all([guardado('emendas/painel.json'), guardado(`emendas/ano-${u}.json`)]); } catch (e) { return; }   // o resto da aba não depende deste quadro
    const ls = A.linhas.filter(l => { const a = D.autores[l[2]]; return a.pid && a.partido === f.sigla; });
    const por = i => { const g = {}; ls.forEach(l => { const x = g[l[i]] = g[l[i]] || [l[i], 0, 0]; x[1] += l[6]; x[2] += l[8] + l[9]; }); return Object.values(g).sort((a, b) => b[1] - a[1]); };
    const areas = por(5), ufs = por(3).filter(x => UFS[x[0]]), base = `/emendas?partido=${encodeURIComponent(f.sigla)}`;
    if (!ls.length) return;
    cx.innerHTML = Q.curto(fx(q('', 'Para quê', `Empenhado por área em ${u}`, Q.bh(areas.slice(0, 8).map(x => [esc(D.funcoes[x[0]]), R(x[1]), x[1], x[2]])) + `<a class="ver" href="${base}&aba=areas">${areas.length > 8 ? `Ver as ${areas.length} áreas` : 'Abrir em Emendas'}</a>`),
      q('', 'Para onde', `Estado do destino em ${u}`, Q.bh(ufs.slice(0, 8).map(x => [uf(x[0]), R(x[1]), x[1], x[2]])) + `<a class="ver" href="${base}&aba=estados">${ufs.length > 8 ? `Ver os ${ufs.length}${ufs.length === 27 ? '' : ' estados'}` : 'Abrir em Emendas'}</a>`)));
  }

  // ---------- prefeitos: a eleição de 2024 é completa; quem está no cargo hoje é confirmado aos poucos ----------
  function abaPrefeitos(f) {
    const p = f.prefeitos, h = p.hoje, l = p.ufs.map(([s, el, pop, hj, popHj]) => ({ s, el, pop, hj, popHj })).sort((a, b) => b.el - a.el || b.pop - a.pop), le = l.filter(x => x.el), lista = s => `/municipios?aba=prefeitos&partido=${encodeURIComponent(f.sigla)}&uf=${s}`;
    const csv = Q.csv(`prefeitos_${f.sigla}`, [['UF', x => x.s], ['Eleitos pelo partido', x => x.el], ['Habitantes', x => x.pop]].concat(h ? [['No cargo hoje, confirmados', x => x.hj], ['Habitantes (no cargo hoje)', x => x.popHj]] : []), l);
    return `<div id="prefeitos">${fx(q('t fixa', `<b>${n(p.n)}</b> prefeitos eleitos em 2024`, `Eleitos em cada estado, com as eleições suplementares`, '<div id="mapaPref" class="mapa-em"></div>'),
      q('t', 'Estados com mais prefeitos', 'O número abre a lista das cidades', Q.abre(le.length, 9, k => Q.bh(le.slice(0, k).map(x => [uf(x.s), `<a href="${lista(x.s)}">${n(x.el)}</a>`, x.el])), { pe: csv })),
      q('t', 'Maiores cidades', h ? 'Prefeito no cargo hoje, quando confirmado, ou eleito em 2024' : 'Eleito em 2024 ou em eleição suplementar', '<div id="tCid"><p class="sub">Carregando as cidades…</p></div>'))}
      <p class="fonte">${h ? `No cargo hoje: ${n(h.n)} prefeitos do partido entre os ${n(h.confirmados)} municípios com o nome confirmado por fonte com data. O partido é o mais recente que as fontes públicas mostram; em ${n(h.sem_partido_atual)} deles, só se conhece o da eleição, que pode ter mudado. <a class="liga" href="/sobre#prefeitos">Como é feito</a>` : 'Partido pelo qual cada um foi eleito, não o atual, e não quem está no cargo hoje.'}</p>${fonte(p.fonte)}</div>`;
  }
  async function depoisPrefeitos(f) {
    const p = f.prefeitos, porUf = Object.fromEntries(p.ufs.map(x => [x[0], x])), cx = document.getElementById('mapaPref'), alvo = document.getElementById('tCid');
    try {
      const br = await guardado('mapa/BR.json'), vs = br.uf.map(([s]) => (porUf[s] || [])[1] || 0), fz = Q.faixas(vs);
      P.mapa(cx, br.w, br.h, br.uf.map(([s, d], i) => [s, d, fz.tom(vs[i]), `/municipios?aba=prefeitos&partido=${encodeURIComponent(f.sigla)}&uf=${s}`, UFS[s], vs[i] ? `${plural(vs[i], 'prefeito eleito', 'prefeitos eleitos')}<br>${hab(porUf[s][2])} habitantes` : 'nenhum prefeito eleito']), `Prefeitos eleitos pelo ${part(f.sigla)} em cada estado`, 'mapa--claro');
      cx.insertAdjacentHTML('afterend', fz.leg);
    } catch (e) { cx.innerHTML = '<p class="sub">O mapa não está disponível nesta atualização.</p>'; }
    let D;
    try { D = await guardado('municipios.json'); } catch (e) { alvo.innerHTML = '<p class="sub">A lista das cidades não está disponível nesta atualização.</p>'; return; }
    const c = Object.fromEntries(D.campos.map((k, i) => [k, i])), v = (l, k) => l[c[k]];
    const ls = D.linhas.map(l => { const hoje = D.prefeitos && v(l, 'cargo'); return { id: v(l, 'id'), nome: v(l, 'nome'), uf: v(l, 'uf'), pop: v(l, 'pop'), quem: hoje || v(l, 'pref'), p: hoje ? v(l, 'cargo_part') : v(l, 'pref_part') }; }).filter(x => x.p === f.sigla && x.quem).sort((a, b) => b.pop - a.pop).slice(0, 9);
    alvo.innerHTML = ls.length ? Q.tq([['Cidade e prefeito'], ['Habitantes', 1]], ls.map(x => [`${Q.lMun(x.id, x.nome)} <span class="nada">${x.uf}</span><span class="sub">${esc(x.quem)}</span>`, hab(x.pop)])) + `<a class="ver" href="/municipios?aba=prefeitos&partido=${encodeURIComponent(f.sigla)}">Ver todas as cidades</a>` : '<p class="sub">Nenhuma cidade.</p>';
  }

  // ---------- proposições ----------
  const abaProposicoes = f => fx(q('i', `${plural(f.n_proposicoes, 'proposição', 'proposições')} em 12 meses`, `Primeiro autor do ${esc(part(f.sigla))}, da mais nova para a mais antiga`, '<div id="tProp"></div>')) + fonte(f.fonte);
  function depoisProposicoes(f) {
    const autor = x => Q.pes(Q.av(x.pid && Q.fotoPar(x.pid), x.autor || ''), x.pid ? Q.lPar(x.pid, x.autor) : esc(x.autor || ''), '');
    P.tabela('#tProp', {
      linhas: f.proposicoes, nomeCsv: `proposicoes_${f.sigla}`, ordenar: 'data', dir: 'desc', limite: 12, passo: 60, vazio: 'Nenhuma proposição apresentada nos últimos 12 meses.',
      contagem: k => f.n_proposicoes > k ? `${n(k)} mais recentes de ${n(f.n_proposicoes)}` : plural(k, 'proposição', 'proposições'),
      celular: x => Q.cel({ foto: Q.av(x.pid && Q.fotoPar(x.pid), x.autor || ''), nome: lProp(x.chave), sub: `${esc(x.autor || '')}, ${data(x.data)}`, pe: esc(x.ementa || '') }),
      colunas: [{ id: 'chave', rot: 'Proposição', cls: 'nw', v: x => P.rotProp(x.chave), html: x => lProp(x.chave) }, { id: 'ementa', rot: 'Do que trata', cls: 'larga' }, { id: 'autor', rot: 'Primeiro autor', html: autor }, { id: 'data', rot: 'Apresentada em', cls: 'nw', html: x => data(x.data), ordem: 'desc' }],
    });
  }

  async function iniciar() {
    const s = P.param('sigla'), alvo = document.getElementById('ficha');
    if (!s) { alvo.innerHTML = '<p class="vazio">Escolha um partido nas <a href="/congresso/bancadas">bancadas</a>.</p>'; return; }
    let f, gov, todos;
    try { [f, gov, todos] = await Promise.all([json(`partido/${arq(s)}.json`), json('governismo.json'), json('partidos.json')]); } catch (e) { P.falha(alvo, e, 'a ficha deste partido', { registro: 'partido/', titulo: 'Partido não encontrado', procure: 'Escolha um partido nas <a href="/congresso/bancadas">bancadas</a>.' }); return; }
    const T = todos.linhas.map(l => Object.fromEntries(todos.campos.map((c, i) => [c, l[i]]))), nome = P.maiuscula(part(f.sigla)), igual = P.semAcento(nome) === P.semAcento(f.nome);
    const sem = f.sigla === 'S/PARTIDO';   // não é partido: só a lista de quem exerce o mandato sem filiação
    document.title = `${nome} · ${P.CFG.nome}`;
    alvo.className = 'fch';
    alvo.innerHTML = `<section class="cabf"><div class="trilha"><a href="/congresso">Congresso</a><a href="/congresso/bancadas">Partidos</a></div><span id="acoes"></span>
      <h1 class="cabf__nome">${esc(nome)}</h1>${igual ? '' : `<p class="cabf__sub">${esc(f.nome)}</p>`}
      ${sem ? '<p class="cabf__sub">Quem exerce o mandato de deputado ou senador sem filiação a um partido.</p>' : `<div class="abre"><div>${lideres(f) || '<p class="sub">As fontes não registram líder do partido em nenhuma das Casas.</p>'}</div><div>${posicoes(f, T)}</div></div>`}</section>`;
    P.acoes('partido', f.sigla, nome);
    const abas = { '': 'Bancada' };
    if (!sem) {
      abas.governo = temTom(f) ? 'Votos e discursos' : 'Votos';
      if (f.emendas && f.emendas.anos.length) abas.emendas = 'Emendas';
      if (f.prefeitos) abas.prefeitos = 'Prefeitos';
      abas.proposicoes = 'Proposições';
    }
    const corpo = { '': abaBancada, governo: abaGoverno, emendas: abaEmendas, prefeitos: abaPrefeitos, proposicoes: abaProposicoes };
    const depois = { '': depoisBancada, governo: depoisGoverno, emendas: depoisEmendas, prefeitos: depoisPrefeitos, proposicoes: depoisProposicoes };
    const nCam = f.casas.camara.membros.length, nSen = f.casas.senado.membros.length, gv = (f.casas.camara.governismo.taxa != null ? f.casas.camara : f.casas.senado).governismo.taxa;
    const notas = sem ? {} : { '': [nCam && plural(nCam, 'deputado', 'deputados'), nSen && plural(nSen, 'senador', 'senadores')].filter(Boolean).join(' e '), governo: gv != null ? `${pc(gv)} com o governo` : 'Como a bancada vota',
      emendas: f.emendas && f.emendas.anos.length ? `${R(soma(f.emendas.anos, 2))} desde ${f.emendas.anos[0][0]}` : '', prefeitos: f.prefeitos ? `${n(f.prefeitos.n)} eleitos em 2024` : '', proposicoes: `${n(f.n_proposicoes)} em 12 meses` };
    P.abasDaFicha(alvo, { abas, notas, corpo: k => corpo[k](f, gov), depois: k => depois[k](f), onde: Object.fromEntries([['tom', 'governo'], ['emendas', 'emendas'], ['prefeitos', 'prefeitos']].filter(x => x[1] in abas)) });
    P.irParaAncora();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
