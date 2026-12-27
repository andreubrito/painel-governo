/* Bancadas (quem fala por quem, tamanho de cada partido hoje e em 2027, blocos, trocas) e comissões permanentes */
(function () {
  'use strict';
  const { esc, json, data, fonte, UFS } = P, { n, pc, plural, part, q, fx } = Q;
  const CASA = { camara: { nome: 'Câmara dos Deputados', em: 'na Câmara', total: 513, cor: 'cam' }, senado: { nome: 'Senado Federal', em: 'no Senado', total: 81, cor: 'sen' } };
  const { lPart } = P;
  const quem = (m, sub) => Q.pes(Q.av(Q.fotoPar(m.id), m.nome), Q.lPar(m.id, m.nome), sub);
  const cel = () => matchMedia('(max-width:860px)').matches;
  const difere = d => d > 0 ? '+' + d : d === 0 ? '0' : '−' + Math.abs(d);
  const CURTO = { REPUBLICANOS: 'Repub.', PODE: 'Pode', UNIÃO: 'União', SOLIDARIEDADE: 'Solidar.' };   // quando o nome não cabe no desenho
  const papel = p => p.lider_titulo && p.lider_titulo !== 'Líder' ? p.lider_titulo : '';

  // ---------- quem fala por quem ----------
  function lideres(l) {
    const col = (c, tit) => q('t', tit, '', `<ul class="lid">${l.filter(x => x.casa === c).map(x => `<li>${quem(x, `${x.papel === 'Oposição' || x.papel === 'Maioria' || x.papel === 'Minoria' ? 'Líder da' : 'Líder do'} ${esc(x.papel)}`)}<span class="nada">${esc(part(x.partido))}-${esc(x.uf)}</span></li>`).join('')}</ul>`);
    return `<div id="liderancas" data-mostra>${Q.rec('lideres', fx(col('camara', 'Líderes na Câmara'), col('senado', 'Líderes no Senado'), col('congresso', 'Líderes no Congresso')))}</div>`;
  }

  // ---------- as cadeiras: hoje e em 2027, na mesma ordem e na mesma escala, com a linha da maioria absoluta ----------
  // a sigla e o número só aparecem dentro do segmento em que cabem inteiros; os que ficam sem nome vêm escritos embaixo, na ordem do desenho
  function plenario(c, ps) {
    const T = CASA[c].total, maioria = Math.floor(T / 2) + 1, dica = p => `${esc(part(p.sigla))}: ${p.atual} hoje, ${p.eleitos_2027} em 2027`;
    const linha = (campo, rot) => { const l = ps.filter(p => p[campo] > 0); return `<div class="plen__l"><span>${rot}</span><div class="faixa" role="img" aria-label="${esc(`${rot}: ${l.map(p => `${part(p.sigla)} ${p[campo]}`).join(', ')}`)}">${l.map(p => `<span style="width:${(100 * p[campo] / T).toFixed(3)}%" data-d="${esc(dica(p))}" data-nome="${esc(part(p.sigla))}\u00a0(${p[campo]})"><i aria-hidden="true" data-c="${esc(CURTO[p.sigla] || '')}"><u>${esc(part(p.sigla))}</u><b>${p[campo]}</b></i></span>`).join('')}</div></div>`; };
    return `<div class="plen plen--${c}">${linha('atual', 'Hoje')}${linha('eleitos_2027', 'Em 2027')}<span class="plen__m" style="--x:${(maioria / T).toFixed(4)}"><span>Maioria absoluta: ${maioria}</span></span></div>`;
  }
  function rotulosDasFaixas(raiz) {
    // o nome inteiro, a forma curta ou nada
    const medir = f => f.querySelectorAll(':scope > span').forEach(seg => {
      const r = seg.firstElementChild, u = r.firstElementChild, cabe = () => r.offsetWidth <= seg.clientWidth - 2;
      r.dataset.n = r.dataset.n || u.textContent; u.textContent = r.dataset.n; r.hidden = false;
      if (!cabe() && r.dataset.c) u.textContent = r.dataset.c;
      r.hidden = !cabe();
    });
    const sem = pl => { const l = [...pl.querySelector('.faixa').children].filter(s => s.firstElementChild.hidden); pl.nextElementSibling.querySelector('.plen__sem').textContent = l.length ? ` Sem espaço para o nome, na ordem: ${l.map(s => s.dataset.nome).join(', ')}.` : ''; };
    const refaz = pl => { pl.querySelectorAll('.faixa').forEach(medir); sem(pl); }, todos = raiz.querySelectorAll('.plen');
    const ro = 'ResizeObserver' in window ? new ResizeObserver(es => es.forEach(e => refaz(e.target))) : null;
    todos.forEach(pl => { refaz(pl); if (ro) ro.observe(pl); });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => todos.forEach(refaz));
  }

  // ---------- voto com o governo, um círculo por partido, do tamanho da bancada ----------
  function bolhas(c, ps) {
    const W = cel() ? 350 : 480, k = (cel() ? 7.4 : 9.6) * 10 / Math.sqrt(CASA[c].total), E = cel() ? 16 : 20, D = W - (cel() ? 34 : 46), X = v => E + (D - E) * v / 100, larg = t => [...t].reduce((s, x) => s + (x === x.toLowerCase() ? 7.1 : 9), 0);   // a maiúscula é mais larga
    const l = ps.filter(p => p.atual && p.gov != null).sort((a, b) => b.atual - a.atual).map(p => ({ p, r: Math.max(3.5, k * Math.sqrt(p.atual)), x: X(p.gov), t: P.maiuscula(CURTO[p.sigla] || part(p.sigla)) }));
    l.forEach((b, i) => { for (let d = 0; b.y == null; d += 1) for (const y of d ? [d, -d] : [0]) if (l.slice(0, i).every(o => (o.x - b.x) ** 2 + (o.y - y) ** 2 >= (o.r + b.r + 1.5) ** 2)) { b.y = y; break; } });
    // o nome vai dentro do círculo quando cabe; senão, ao lado, se houver lugar livre
    const caixas = [], livre = z => z[0] >= 0 && z[2] <= W && l.every(o => { const dx = Math.max(z[0] - o.x, 0, o.x - z[2]), dy = Math.max(z[1] - o.y, 0, o.y - z[3]); return dx * dx + dy * dy >= (o.r + .5) ** 2; }) && caixas.every(k2 => z[2] <= k2[0] || z[0] >= k2[2] || z[3] <= k2[1] || z[1] >= k2[3]);
    l.forEach(b => {
      const w = larg(b.t);
      if (w / 2 <= Math.sqrt(Math.max(0, b.r ** 2 - 36))) { b.rot = [b.x, b.y, 'middle', 'd']; return; }
      const op = [[b.x - b.r - 4 - w, b.y - 8, 'e'], [b.x + b.r + 4, b.y - 8, 'd'], [b.x - w / 2, b.y - b.r - 18, 'c'], [b.x - w / 2, b.y + b.r + 2, 'b']];
      const o = op.find(([x, y]) => livre([x, y, x + w, y + 16]));
      if (o) { caixas.push([o[0], o[1], o[0] + w, o[1] + 16]); b.rot = [o[0], o[1] + 8, 'start', 'f']; }
    });
    const y0 = Math.min(...l.map(b => b.y - b.r), ...caixas.map(x => x[1])) - 4, H = Math.ceil(Math.max(...l.map(b => b.y + b.r), ...caixas.map(x => x[3])) - y0 + 6);
    const f = v => v.toFixed(1);
    return `<div class="bol"><svg viewBox="0 0 ${W} ${H + 22}" role="group" aria-label="${esc(`Voto com o governo por partido ${CASA[c].em}: ${l.map(b => `${part(b.p.sigla)}, ${pc(b.p.gov)} e ${plural(b.p.atual, 'cadeira', 'cadeiras')}`).join('; ')}`)}">
      ${[0, 25, 50, 75, 100].map(v => `<path class="g" d="M${f(X(v))} 0V${H}"/><text class="ex" x="${f(X(v))}" y="${H + 16}" text-anchor="middle">${v}%</text>`).join('')}
      ${l.map(b => `<a href="/partido?sigla=${encodeURIComponent(b.p.sigla)}" aria-label="${esc(part(b.p.sigla))}"><circle class="${CASA[c].cor}" cx="${f(b.x)}" cy="${f(b.y - y0)}" r="${f(b.r)}" data-d="${esc(`<b>${esc(part(b.p.sigla))}</b><br>${pc(b.p.gov)} de voto com o governo<br>${plural(b.p.atual, 'cadeira', 'cadeiras')} hoje`)}"/></a>`).join('')}
      ${l.filter(b => b.rot).map(b => `<text class="${b.rot[3]}" x="${f(b.rot[0])}" y="${f(b.rot[1] - y0 + 4.5)}" text-anchor="${b.rot[2]}">${esc(b.t)}</text>`).join('')}</svg></div>`;
  }

  // ---------- blocos e federações ----------
  const nomeBloco = (x, c) => c === 'senado' ? `Bloco ${x.nome}` : x.tipo === 'Federação' ? x.nome.replace(/ - .*/, '').split(' ').map(part).join(' ') : `Bloco de ${plural(x.partidos.length, 'partido', 'partidos')}`;
  const blocos = (c, b) => Q.subrec('blocos-' + c, `<h3 id="${c}-blocos">${c === 'camara' ? 'Blocos e federações' : 'Blocos'}</h3>`, `${Q.tq([[c === 'camara' ? 'Bloco ou federação' : 'Bloco'], ['Cadeiras', 1]], b.blocos.slice().sort((x, y) => y.cadeiras - x.cadeiras).map(x => [
    `${esc(nomeBloco(x, c))}<span class="sub">${x.partidos.map(lPart).join(', ')}</span>${x.lider ? `<span class="sub">Líder: ${Q.lPar(x.lider.id, x.lider.nome)}</span>` : ''}`, n(x.cadeiras)]), 'blc')}
    ${c === 'camara' ? '<p class="fonte">Uma federação pode integrar um bloco, então as somas se sobrepõem.</p>' : ''}`);

  // senador eleito governador em 2026: a cadeira dele em 2027 já conta para o suplente
  function suplentes(l) {
    if (!l || !l.length) return '';
    const e = t => t.length > 1 ? `${t.slice(0, -1).join(', ')} e ${t[t.length - 1]}` : t[0];
    return ` ${l.length > 1 ? 'As cadeiras' : 'A cadeira'} de ${e(l.map(x => `${Q.lPar(x.id, x.nome)} (${esc(x.uf)})`))}, ${l.length > 1 ? 'eleitos governadores, já contam para os suplentes' : 'que se elegeu governador, já conta para o suplente'}: ${e(l.map(x => `${esc(x.suplente)} (${esc(part(x.partido_suplente))})`))}.`;
  }

  function casa(c, b, def) {
    const hoje = b.partidos.filter(p => p.atual).length, vem = b.partidos.filter(p => p.eleitos_2027).length;
    return `<section id="${c}"><div class="casa-tit"><h2>${CASA[c].nome}</h2><p class="sub">${n(b.em_exercicio)} em exercício em ${n(b.total)} cadeiras. ${plural(hoje, 'partido', 'partidos')} hoje e ${vem} na composição de 2027.</p></div>
      ${plenario(c, b.partidos.slice().sort((x, y) => y.atual - x.atual || y.eleitos_2027 - x.eleitos_2027))}
      <p class="fonte">Cada trecho é um partido, na ordem da bancada de hoje.<span class="plen__sem"></span> ${c === 'camara' ? '2027: resultado oficial de 2026, com a situação na diplomação.' : `2027: mandatos que vão até 2031 mais os eleitos em 2026.${suplentes(b.suplentes_2027)}`}</p>
      ${fx(q('g', 'Partidos', 'O número de 2027 é o da eleição; trocas depois da posse não entram', `<div id="tp-${c}"></div>`),
        q('p', 'Voto com o governo', 'Desde 2023, à direita quem vota mais com ele. O círculo é do tamanho da bancada', bolhas(c, b.partidos) + blocos(c, b)))}
      ${P.comoCalcula(esc(def), 'governo')}${fonte({ ...b.fonte, fontes: [...b.fonte.fontes, ...b.fonte_eleitos.fontes] })}</section>`;
  }

  function movimentos(b) {
    const tr = ['camara', 'senado'].flatMap(c => b[c].mudancas.map(m => ({ ...m, casa: c }))).sort((x, y) => (y.data || '').localeCompare(x.data || '')), sai = b.camara.afastamentos;
    const vai = Q.trocou;
    return Q.rec('movimentos', fx(q('', '<span id="trocas">Trocas de partido</span>', 'Deputados e senadores, nos últimos 180 dias', tr.length ? Q.abre(tr.length, 10, k => Q.tq([['Data'], ['Parlamentar'], ['Movimento']], tr.slice(0, k).map(m => [data(m.data), quem(m, `${m.casa === 'camara' ? 'Câmara' : 'Senado'}, ${esc(m.uf || '')}`), vai(m)]), 'mud mud--3'),
        { pe: Q.csv('trocas_de_partido', [['Data', m => data(m.data)], ['Parlamentar', m => m.nome], ['Casa', m => P.CASAS[m.casa]], ['UF', m => m.uf], ['De', m => m.de], ['Para', m => m.para]], tr) }) : '<p class="sub">Nenhuma troca de partido no período.</p>'),
      q('', '<span id="saidas">Saídas de exercício</span>', 'Deputados que saíram nos últimos 180 dias e continuam fora', sai.length ? Q.abre(sai.length, 10, k => Q.tq([['Data'], ['Deputado'], ['O que houve']], sai.slice(0, k).map(m => [data(m.data), quem(m, `${esc(part(m.partido))}-${esc(m.uf || '')}`), esc(m.motivo)]), 'mud mud--3'),
        { pe: Q.csv('saidas_de_exercicio_camara', [['Data', m => data(m.data)], ['Deputado', m => m.nome], ['Partido', m => m.partido], ['UF', m => m.uf], ['O que houve', m => m.motivo], ['Registro da Câmara', m => m.registro]], sai) }) : '<p class="sub">Nenhuma saída de exercício no período.</p>')))
      + fonte({ ...b.camara.fonte, fontes: [...b.camara.fonte.fontes, ...b.senado.fonte.fontes] });
  }

  async function bancadas() {
    const el = document.getElementById('abaBancadas');
    let b, gov;
    try { [b, gov] = await Promise.all([json('bancadas.json'), json('governismo.json')]); } catch (e) { P.falha(el, e, 'as bancadas'); return; }
    el.innerHTML = `<nav class="atalhos" aria-label="Atalhos desta página"><span class="atalhos__rot">Nesta página</span><a href="#liderancas">Lideranças</a><a href="#camara">Câmara</a><a href="#camara-blocos">Blocos da Câmara</a><a href="#senado">Senado</a><a href="#senado-blocos">Blocos do Senado</a><a href="#trocas">Trocas de partido</a><a href="#saidas">Saídas de exercício</a></nav>
      <div class="fch">${lideres(b.liderancas)}${casa('camara', b.camara, gov.definicao)}${casa('senado', b.senado, gov.definicao)}${movimentos(b)}</div>`;
    P.recolhe(el);
    rotulosDasFaixas(el);
    for (const c of ['camara', 'senado']) P.tabela(`#tp-${c}`, {
      linhas: b[c].partidos, nomeCsv: `bancadas_${c}`, ordenar: 'atual', dir: 'desc', limite: cel() ? 8 : c === 'camara' ? 14 : 16, passo: 40, contagem: k => plural(k, 'partido', 'partidos'),
      celular: p => Q.cel({ foto: p.lider ? Q.av(Q.fotoPar(p.lider), p.lider_nome) : Q.av('', part(p.sigla)), nome: p.ficha ? lPart(p.sigla) : esc(P.maiuscula(part(p.sigla))), sub: p.lider ? `${papel(p) || 'Líder'}: ${Q.lPar(p.lider, p.lider_nome)}` : '', v: n(p.atual), vs: `${n(p.eleitos_2027)} em 2027`, tr: Q.trilho(p.gov || 0, 100, null, CASA[c].cor), pe: p.gov == null ? '' : `Vota com o governo em ${pc(p.gov)}` }),
      colunas: [
        { id: 'sigla', rot: 'Partido', v: p => part(p.sigla), csv: p => p.sigla, html: p => p.ficha ? lPart(p.sigla) : esc(P.maiuscula(part(p.sigla))) },
        { id: 'lider', rot: 'Líder', v: p => p.lider_nome, html: p => p.lider ? quem({ id: p.lider, nome: p.lider_nome }, [papel(p), UFS[p.lider_uf]].filter(Boolean).map(esc).join(', ')) : '<span class="nada">Sem líder na fonte</span>' },
        { id: 'atual', rot: 'Hoje', cls: 'n', ordem: 'desc' },
        { id: 'eleitos_2027', rot: '2027', cls: 'n', ordem: 'desc' },
        { id: 'dif', rot: 'Diferença', cls: 'n', ordem: 'desc', v: p => p.eleitos_2027 - p.atual, html: p => difere(p.eleitos_2027 - p.atual) },
        { id: 'gov', rot: 'Com o governo', cls: 'n col-barra', ordem: 'desc', html: p => p.gov == null ? '<span class="nada">Sem voto</span>' : `${pc(p.gov)}${Q.trilho(p.gov, 100, null, CASA[c].cor)}` },
      ],
    });
    P.irParaAncora();
  }

  // ---------- comissões ----------
  let com = null;
  const media = l => l.length ? l.reduce((a, x) => a + x, 0) / l.length : null;
  async function comissoesAba() {
    const el = document.getElementById('abaComissoes');
    if (!com) {
      try {
        const [c, p] = await Promise.all([json('comissoes.json'), json('parlamentares.json')]);
        com = { ...c, gov: Object.fromEntries(p.parlamentares.filter(x => x.gov != null && x.nv >= 20).map(x => [x.id, x.gov])) };
        com.comissoes.forEach(x => { x.nome = P.maiuscula(x.nome.replace(/^Comissão (Permanente )?(de|do|da|dos|das|sobre) /, '')); x.tit = x.composicao.filter(m => m[4] !== 'Suplente'); x.voto = media(x.tit.map(m => com.gov[m[0]]).filter(v => v != null)); });
      } catch (e) { P.falha(el, e, 'as comissões'); return; }
    }
    const casaSel = P.param('casa', 'camara'), id = P.param('comissao'), lista = com.comissoes.filter(c => c.casa === casaSel), c = lista.find(x => x.id === id);
    el.innerHTML = `<div class="filtros"><div class="seg" role="group" aria-label="Casa"><button type="button" data-casa="camara" aria-pressed="${casaSel === 'camara'}">Câmara</button><button type="button" data-casa="senado" aria-pressed="${casaSel === 'senado'}">Senado</button></div>
      <label class="campo campo--larga"><span>Comissão</span><select class="sel" id="selCom"><option value="">Todas as comissões permanentes</option>${lista.map(x => `<option value="${esc(x.id)}"${x.id === id ? ' selected' : ''}>${esc(x.sigla)}, ${esc(x.nome)}</option>`).join('')}</select></label></div>
      <div id="comCorpo" class="fch"></div>`;
    el.querySelectorAll('[data-casa]').forEach(b => b.onclick = () => { P.params({ casa: b.dataset.casa, comissao: '' }); comissoesAba(); });
    document.getElementById('selCom').onchange = ev => { P.params({ comissao: ev.target.value }); comissoesAba(); };
    if (c) umaComissao(c); else todasAsComissoes(casaSel, lista);
  }
  const NOTA = 'Voto com o governo: média simples da taxa dos titulares com 20 ou mais votações de Plenário em que o Governo orientou Sim ou Não, desde 2023. Não são os votos dados na comissão.';
  const url = x => `?aba=comissoes&casa=${x.casa}&comissao=${encodeURIComponent(x.id)}`;
  function todasAsComissoes(casaSel, lista) {
    const cor = CASA[casaSel].cor, pres = Object.entries(lista.reduce((a, x) => { if (x.presidente) { const s = x.presidente.partido; a[s] = (a[s] || 0) + 1; } return a; }, {})).sort((a, b) => b[1] - a[1] || part(a[0]).localeCompare(part(b[0]), 'pt-BR'));
    const ord = lista.filter(x => x.voto != null).sort((a, b) => b.voto - a.voto), li = l => Q.bh(l.map(x => [Q.lk(url(x), esc(x.nome)), pc(x.voto), x.voto, null, cor]), 100);
    document.getElementById('comCorpo').innerHTML = fx(q('p', 'Presidências por partido', `${plural(lista.length, 'comissão permanente', 'comissões permanentes')} ${CASA[casaSel].em}`, Q.bh(pres.map(([s, v]) => [lPart(s), n(v), v, null, cor]))),
        q('g', 'Voto dos titulares com o governo', 'No Plenário, desde 2023, na média de quem é titular', `<h3 class="tit3">Onde votam mais com o governo</h3>${li(ord.slice(0, 5))}<h3 class="tit3">Onde votam menos</h3>${li(ord.slice(-5).reverse())}`))
      + fx(q('i', 'Todas as comissões', 'O nome abre a composição', '<div id="tCom"></div>')) + `<p class="fonte">${NOTA}</p>${fonte(com.fonte, 'composição vigente')}`;
    const maiores = x => Object.entries(x.por_partido).slice(0, 3).map(([s, v]) => `${part(s)} ${v}`).join(', ');
    Q.achados(document.querySelector('#abaComissoes > .filtros'), 'tCom', lista, false, null, `Ir para a lista de ${plural(lista.length, 'comissão', 'comissões')}`);
    P.tabela('#tCom', {
      linhas: lista, nomeCsv: `comissoes_${casaSel}`, ordenar: 'nome', dir: 'asc', limite: 60, contagem: k => plural(k, 'comissão', 'comissões'),
      celular: x => Q.cel({ nome: Q.lk(url(x), esc(x.nome)), sub: x.presidente ? `Preside: ${esc(x.presidente.nome)}, ${esc(part(x.presidente.partido))}` : 'Sem presidência na fonte', v: x.voto == null ? '' : pc(x.voto), vs: 'com o governo', tr: Q.trilho(x.voto || 0, 100, null, cor), pe: `${plural(x.titulares, 'titular', 'titulares')}. Maiores bancadas: ${esc(maiores(x))}` }),
      colunas: [
        { id: 'nome', rot: 'Comissão', html: x => `${Q.lk(url(x), esc(x.nome))}<span class="sub">${esc(x.sigla)}</span>` },
        { id: 'presidente', rot: 'Presidência', v: x => x.presidente && x.presidente.nome, html: x => x.presidente ? quem(x.presidente, esc(part(x.presidente.partido))) : '<span class="nada">Sem presidência na fonte</span>' },
        { id: 'titulares', rot: 'Titulares', cls: 'n', ordem: 'desc' },
        { id: 'maior', rot: 'Maiores bancadas', v: maiores, semOrdem: true },
        { id: 'voto', rot: 'Com o governo', cls: 'n col-barra', ordem: 'desc', v: x => x.voto, html: x => x.voto == null ? '—' : `${pc(x.voto)}${Q.trilho(x.voto, 100, null, cor)}`, csv: x => x.voto == null ? null : +x.voto.toFixed(1) },
      ],
      csvColunas: [{ id: 'sigla', rot: 'Sigla' }, { id: 'nome', rot: 'Comissão' }, { id: 'presidente', rot: 'Presidência', v: x => x.presidente && x.presidente.nome }, { id: 'pp', rot: 'Partido da presidência', v: x => x.presidente && x.presidente.partido }, { id: 'titulares', rot: 'Titulares' }, { id: 'maior', rot: 'Maiores bancadas', v: maiores }, { id: 'voto', rot: 'Voto dos titulares com o governo (%)', csv: x => x.voto == null ? null : +x.voto.toFixed(1) }],
    });
  }
  function umaComissao(c) {
    const cor = CASA[c.casa].cor, ordem = Object.entries(c.por_partido), p = c.presidente, vs = c.tit.map(m => ({ id: m[0], nome: m[1], partido: m[2], uf: m[3], gov: com.gov[m[0]] })).filter(m => m.gov != null);
    const ord = vs.slice().sort((a, b) => b.gov - a.gov), k = Math.min(5, Math.floor(vs.length / 2));
    const rk = l => Q.tq([['Titular'], ['Voto', 1]], l.map(m => [quem(m, `${esc(part(m.partido))}-${esc(m.uf)}`), pc(m.gov)]), 'sem-cab');
    document.getElementById('comCorpo').innerHTML = `<div class="casa-tit"><h2>${esc(c.nome)}</h2><p class="sub">${esc(c.sigla)}, ${CASA[c.casa].em}. ${plural(c.titulares, 'titular', 'titulares')}. <a class="liga" href="${esc(c.url)}" target="_blank" rel="noopener">Página oficial</a></p>
        ${p ? `<div class="pcam">${Q.av(Q.fotoPar(p.id), p.nome)}<div><b>${Q.lPar(p.id, p.nome)}</b> <span class="nada">${esc(part(p.partido))}</span><span class="sub">Presidência da comissão</span></div></div>` : ''}</div>
      ${fx(q('p', 'Titulares por partido', '', Q.bh(ordem.map(([s, v]) => [lPart(s), n(v), v, null, cor]))),
        q('g', vs.length ? `Os titulares votam com o governo em <b>${pc(c.voto)}</b>` : 'Voto com o governo', 'No Plenário, desde 2023. Cada ponto é um titular; à direita, quem vota mais com o governo', vs.length ? Q.nuvem(vs, { v: m => m.gov, forte: () => true, faixa: 5, lado: 2, W: 560, H: 200, alt: `Voto com o governo de ${vs.length} titulares da comissão, média de ${pc(c.voto)}`, c: 'pt--' + cor }) + `<div class="duas"><div><h3 class="tit3">Votam mais com o governo</h3>${rk(ord.slice(0, k))}</div><div><h3 class="tit3">Votam menos</h3>${rk(ord.slice(-k).reverse())}</div></div>` : '<p class="sub">Sem votações suficientes.</p>'))}
      ${fx(q('i', 'Composição', 'Presidência, titulares e suplentes', '<div id="tMem"></div>'))}<p class="fonte">${NOTA}</p>${fonte(com.fonte, 'composição vigente')}`;
    const peso = x => /^Presid/.test(x) ? 0 : /Vice/i.test(x) ? 1 : x === 'Titular' ? 2 : 3;
    P.tabela('#tMem', {
      linhas: c.composicao.map(([id2, nome, partido, uf, cargo]) => ({ id: id2, nome, partido, uf, cargo, gov: com.gov[id2] })), nomeCsv: `membros_${c.sigla}`, ordenar: 'cargo', dir: 'asc', limite: 20, passo: 200, contagem: k => plural(k, 'membro', 'membros'),
      celular: m => Q.cel({ foto: Q.av(Q.fotoPar(m.id), m.nome), nome: Q.lPar(m.id, m.nome), sub: `${esc(part(m.partido))}-${esc(m.uf)}, ${esc(m.cargo.toLowerCase())}`, v: m.gov == null ? '' : pc(m.gov), vs: m.gov == null ? '' : 'com o governo', tr: m.gov == null ? '' : Q.trilho(m.gov, 100, null, cor) }),
      colunas: [{ id: 'nome', rot: 'Nome', html: m => quem(m) }, { id: 'partido', rot: 'Partido', html: m => lPart(m.partido) }, { id: 'uf', rot: 'Estado', html: m => esc(UFS[m.uf] || m.uf || '') },
        { id: 'cargo', rot: 'Cargo', v: m => peso(m.cargo) + m.cargo + P.semAcento(m.nome), html: m => esc(m.cargo), csv: m => m.cargo },
        { id: 'gov', rot: 'Com o governo', cls: 'n col-barra', ordem: 'desc', v: m => m.gov, html: m => m.gov == null ? '<span class="nada">Sem votações suficientes</span>' : `${pc(m.gov)}${Q.trilho(m.gov, 100, null, cor)}`, csv: m => m.gov }],
    });
  }

  function aba(nome) {
    document.querySelectorAll('[data-aba]').forEach(b => b.setAttribute('aria-pressed', b.dataset.aba === nome));
    document.getElementById('abaBancadas').hidden = nome !== 'bancadas';
    document.getElementById('abaComissoes').hidden = nome !== 'comissoes';
    if (nome === 'comissoes') comissoesAba();
  }

  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-aba]').forEach(b => b.onclick = () => { P.params({ aba: b.dataset.aba === 'bancadas' ? '' : b.dataset.aba }); aba(b.dataset.aba); });
    bancadas();
    aba(P.param('aba', 'bancadas'));
  });
})();
