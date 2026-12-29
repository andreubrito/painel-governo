/* Ficha de parlamentar (modelo Ficha, 23/12/2026). Cinco abas embaixo do nome: resumo, que abre com quem é, o histórico
   de cargos e candidaturas embaixo da foto, a posição entre os colegas da Casa e os votos em cada eleição; votos, emendas e cidades, projetos e discursos.
   Na URL: aba= e os filtros tom=, votos=, projeto=, tema= e aut=, que abrem a aba deles. Votos e emendas saem lado a lado, sem conta que junte os dois. */
(function () {
  'use strict';
  const { esc, json, num, pct, data, lPart, lProp, lVot, VOTOS, fonte } = P;
  const { n, R, Rx, pc, part, plural, soma, fx, q, vai } = Q;

  const REGISTRADO = v => v === 'S' || v === 'N' || v === 'A' || v === 'O';
  const contraGoverno = v => (v.og === 'S' || v.og === 'N') && REGISTRADO(v.voto) && v.voto !== v.og;
  const contraPartido = v => !!v.mp && REGISTRADO(v.voto) && v.voto !== v.mp;
  const FILTROS_VOTO = [
    { id: '', rot: 'Todas' },
    { id: 'governo', rot: 'Contra a orientação do Governo', frase: 'votos contra a orientação do Governo', tem: contraGoverno, total: p => p.n_votos_contra_governo },
    { id: 'partido', rot: 'Contra a maioria do partido', frase: 'votos contra a maioria do partido', tem: contraPartido, total: p => p.n_votos_contra_partido },
  ];
  // desfecho das proposições de autoria (recortes/gerar.py, _desfecho), na ordem da barra
  const DESFECHOS = [
    { id: 'norma', rot: 'viraram norma', curto: 'Virou norma', um: 'Viraram lei ou outra norma' },
    { id: 'aprovada', rot: 'aprovadas na Casa de origem', curto: 'Aprovada na Casa de origem', um: 'Aprovados na Casa de origem' },
    { id: 'tramitacao', rot: 'em tramitação na Casa de origem', curto: 'Em tramitação', um: 'Em tramitação' },
    { id: 'encerrada', rot: 'arquivadas, retiradas ou prejudicadas', curto: 'Arquivada ou encerrada', um: 'Arquivados ou encerrados' },
    { id: 'sem', rot: 'sem situação na fonte', curto: 'Sem situação na fonte', um: 'Sem situação na fonte' },
  ];
  // o que a ficha traz (gerar.py): as 80 proposições mais recentes, no total e de cada desfecho. A lista é cortada aqui no mesmo
  // número, para não ter lacuna
  const NA_FICHA = { autorias: 80 };
  const nq = (k, um, v) => `${num(k)} ${k === 1 ? um : v}`;

  // ---------- trimestres da legislatura, do primeiro de 2023 ao atual ----------
  const triDe = d => `${d.slice(0, 4)}-${Math.floor((+d.slice(5, 7) - 1) / 3) + 1}`;
  const TRIS = (() => { const out = [], [yb, qb] = triDe(P.hojeISO()).split('-').map(Number); for (let y = 2023; y <= yb; y++) for (let k = 1; k <= 4; k++) if (y < yb || k <= qb) out.push(`${y}-${k}`); return out; })();
  const rotTri = t => `${t.slice(5)}º trimestre de ${t.slice(0, 4)}`;
  const anosTri = () => Q.eixoAnos([...new Set(TRIS.map(t => t.slice(0, 4)))].map(y => [y, TRIS.filter(t => t.startsWith(y)).length]));

  // ---------- quem é ----------
  // "Líder" + "Governo na CD" → "Líder do Governo na Câmara"; "Líder do Senado Federal" + "Liderança de Partido no Senado Federal" → "Líder do partido no Senado"
  function fraseLider(l) {
    const b = String(l.bancada || '').replace(/^Liderança /, '').replace('de Partido', 'do partido').replace('de Bloco', 'do bloco')
      .replace(/ na CD$/, ' na Câmara').replace(/ no (CN|Congresso Nacional)$/, ' no Congresso').replace(/ no Senado Federal$/, ' no Senado');
    const partes = b.split(', ').map(x => part(x)), bloco = partes.length > 1;
    const de = /^d[oa] /.test(b) ? '' : bloco ? 'do bloco que reúne ' : /^(Federação|Maioria|Minoria|Oposição|Bancada|REDE)/.test(b) ? 'da ' : 'do ';
    const cargo = l.cargo.replace(/ do (Senado Federal|Congresso Nacional)$/, '').replace('-Líder', '-líder').replace(' Vice-', ' vice-').replace(' Administrativo', ' administrativo');
    return `${cargo} ${de}${bloco ? partes.slice(0, -1).join(', ') + ' e ' + partes[partes.length - 1] : partes[0]}`.replace(/\b(PSDB|PSOL) (CIDADANIA|REDE)\b/, (m, a, c) => `${a} ${part(c)}`);
  }
  const minusc = t => t[0].toLowerCase() + t.slice(1);
  const vira = (p, t) => p.sexo === 'F' ? t.replace(/(Deputad|Prefeit|Eleit|eleit|efetivad)o/g, '$1a').replace(/^(Senador|Vereador|Governador)/, '$1a').replace(/(Vice-)(prefeit|governador)o?/, (m, a, b) => a + b + 'a').replace(/ federala/, ' federal') : t;
  // os cargos em ordem de peso: a presidência da Casa, a liderança, o cargo na Mesa e o resto. O Senado não informa desde quando a Mesa está no cargo
  function cargos(p) {
    const l = (p.liderancas || []).map(x => ({ rot: fraseLider(x), desde: x.desde, peso: /^l[íi]der/i.test(x.cargo) ? 1 : 3 }));
    if (p.mesa) l.push({ rot: p.mesa.cargo, desde: p.mesa.desde, peso: /^Presidente/.test(p.mesa.cargo) ? 0 : 2 });
    return l.sort((a, b) => a.peso - b.peso);
  }
  function quem({ p, camara, naCasa, ctx2027 }) {
    const [lider, outro] = cargos(p), ex = p.exercicio || [], ult = ex[ex.length - 1];
    const SIT = { VACANCIA: 'Deixou o mandato', SUPLENCIA: 'Suplente, fora de exercício', SUSPENSO: 'Mandato suspenso' }, sit = esc(SIT[p.situacao] || P.frase(p.situacao || 'Fora de exercício'));
    const [frase, membros] = lider ? lider.rot.split(' que reúne ') : [];   // a lista de partidos do bloco vai na linha de baixo
    const h = lider ? esc(frase) : p.em_exercicio ? 'Em exercício' : sit;
    const sub = [membros ? esc(membros) : '', lider ? (lider.desde ? `Desde ${data(lider.desde)}` : '') : p.em_exercicio ? (ult ? `Desde ${data(ult[0])}` : '') : ult && ult[1] ? `Exerceu até ${data(ult[1])}` : ''].filter(Boolean).join('. ');
    const mais = [lider && !p.em_exercicio ? sit + '.' : '', outro ? `Também é ${esc(minusc(outro.rot))}.` : '', ctx2027, `<a href="${esc(p.url_oficial)}" target="_blank" rel="noopener">Página oficial ${naCasa}</a>.`].filter(Boolean).join(' ');
    return `<div class="quem">${Q.retrato(p.foto, 'Foto oficial', p.nome, { reserva: Q.fotoPar(p.id) })}<div><h2>${h}</h2>${sub ? `<p>${sub}</p>` : ''}<p class="sub">${mais}</p></div></div>`;
  }

  // ---------- cargos e candidaturas: uma linha por cargo disputado e por posto no Executivo, do mais novo ao mais antigo. A candidatura leva só
  // o ano da última ("2006 a 2026, senadora" se lê como um mandato de vinte anos); o texto dá todos ----------
  const lista = a => a.length > 1 ? a.slice(0, -1).join(', ') + ' e ' + a[a.length - 1] : String(a[0]);
  function trajetoria(p) {
    const t = p.trajetoria;
    if (!t || !(t.c.length || t.k.length)) return '';
    const g = {};
    t.c.forEach(c => { const k = c[1] + '|' + (c[2] || ''); (g[k] = g[k] || []).push(c); });
    const RES = { e: vira(p, 'Eleito'), s: 'Suplente', n: `Não ${vira(p, 'eleito')}` };
    const ls = Object.values(g).map(l => {
      const a = l.map(x => x[0]), fim = Math.max(...a), por = r => l.filter(x => x[5] === r).map(x => x[0] + (x[7] ? ' (suplementar)' : ''));
      const foraUf = !l[0][2] && l[0][3] !== 'BR' && l[0][3] !== p.uf ? P.UFS[l[0][3]] : '';
      return { fim, ini: Math.min(...a), quando: fim, tit: esc(vira(p, l[0][1])), sub: [l[0][2] ? esc(l[0][2]) : foraUf, ['e', 's', 'n'].map(r => [r, por(r)]).filter(x => x[1].length).map(([r, xs]) => `${RES[r]} em ${lista(xs)}`).join('. ')].filter(Boolean).join('. ') + '.' };
    }).concat(t.k.map(k => ({ fim: +(k[4] || k[3]), ini: +k[3], quando: k[4] && k[4] !== k[3] ? `${k[3]} a ${k[4]}` : k[4] == null ? `Desde ${k[3]}` : k[3], tit: esc(k[0]), sub: esc([k[1], k[2] && P.UFS[k[2]] && !(k[1] || '').includes(P.UFS[k[2]]) ? k[2] : ''].filter(Boolean).join(', ') + (k[4] === 0 ? '. A Câmara não informa a saída.' : '')) })))
      .sort((a, b) => b.fim - a.fim || b.ini - a.ini);
    const corpo = k => `<ol>${ls.slice(0, k).map(x => `<li><span>${x.quando}</span><div>${x.tit}<span class="sub">${x.sub}</span></div></li>`).join('')}</ol>`;
    return `<div class="traj"><h3>Cargos e candidaturas</h3>${Q.abre(ls.length, 5, corpo, { rotulo: `Mostrar os ${ls.length}` })}</div>`;
  }
  // votos em cada eleição, na mesma escala
  function eleicoes(p) {
    const l = ((p.trajetoria || {}).c || []).filter(c => c[6]);
    if (l.length < 2) return '';
    const g = [];
    l.forEach(c => { const u = g[g.length - 1]; if (u && u[0] === c[1]) u[1].push(c); else g.push([c[1], [c]]); });
    const mx = Math.max(...l.map(c => c[6])), RES = { e: vira(p, 'Eleito'), s: 'Suplente', n: `Não ${vira(p, 'eleito')}` }, tem = r => l.some(c => c[5] === r);
    // cada cargo pede 62 px: quando não cabem lado a lado (o estilo mede a caixa), uma linha por eleição, da mais nova para a mais velha
    const tam = g.length > 9 ? ' elei--10' : g.length > 6 ? ' elei--7' : g.length > 4 ? ' elei--5' : '';
    const ls = tam ? `<ol class="elei__ls">${l.slice().reverse().map(c => `<li><span>${c[0]}</span><span>${esc(vira(p, c[1]))}</span>${Q.trilho(c[6], mx, null, c[5] === 'e' ? '' : 'n')}<b>${n(c[6])}</b></li>`).join('')}</ol>` : '';
    return `<div class="elei${tam}"><h3>Votos em cada eleição<span>, em milhares</span></h3>${ls}<div class="elei__cols">${g.map(([cargo, xs]) => `<div style="flex-grow:${xs.length};max-width:${Math.max(112, xs.length * 92)}px">${Q.cols(xs.map(c => [`’${String(c[0]).slice(2)}`, c[6], c[6], `<b>${c[0]}, ${esc(minusc(vira(p, cargo)))}${c[2] ? ', ' + esc(c[2]) : ''}</b><br>${n(c[6])} votos, ${esc(part(c[4]))}<br>${RES[c[5]]}`, c[5] === 'e' ? '' : 'cz']), 104, { mx, topo: v => n(v / 1000, v < 9950 ? 1 : 0), alt: xs.map(c => `${c[0]}: ${n(c[6])} votos`).join('; ') })}<p class="elei__cargo">${esc(vira(p, cargo))}</p></div>`).join('')}</div>
      ${Q.leg2([tem('e') && ['', RES.e], (tem('n') || tem('s')) && ['n', tem('n') && tem('s') ? `${RES.n} ou suplente` : tem('n') ? RES.n : 'Suplente']].filter(Boolean))}<p class="fonte">TSE, eleições de 1994 a 2026.</p></div>`;
  }

  // ---------- gráficos do voto com o governo ----------
  const semVoto = '<p class="sub">Sem votações com orientação do Governo nesta legislatura.</p>';
  function linhaGov(p, h) {
    const T = Object.fromEntries((p.governismo_trimestre || []).map(x => [x.t, x])), v = k => TRIS.map(t => T[t] && T[t][k === 'taxa' ? 'n' : 'b_n'] ? T[t][k] : null);
    if (!p.governismo || !p.governismo.votos) return semVoto;
    return Q.linha([{ v: v('taxa'), c: 'a', n: p.nome }, { v: v('b_taxa'), c: 'b', n: part(p.partido) }], { h, alt: `Voto com o governo de ${p.nome}, por trimestre: ${TRIS.filter(t => T[t] && T[t].n).map(t => `${rotTri(t)}, ${pc(T[t].taxa)}`).join('; ')}`,
      dica: i => { const x = T[TRIS[i]]; return `<b>${rotTri(TRIS[i])}</b><br>${esc(p.nome)}: ${x && x.n ? `${pc(x.taxa)}, em ${nq(x.n, 'votação', 'votações')}` : 'sem votação com orientação'}<br>${esc(part(p.partido))}: ${x && x.b_n ? pc(x.b_taxa) : 'sem votação'}`; } })
      + anosTri() + Q.leg2([['', esc(p.nome)], ['n', `Bancada ${esc(Q.doPart(p.partido))}`]]);
  }
  function comContra(p, h) {
    const T = Object.fromEntries((p.governismo_trimestre || []).map(x => [x.t, x])), mx = Math.max(1, ...TRIS.map(t => T[t] ? T[t].n : 0));
    return `<div class="cols cc" role="img" aria-label="Votações por trimestre, com e contra o governo">${TRIS.map(t => { const x = T[t] || { n: 0, al: 0 }; return `<div data-d="${esc(`<b>${rotTri(t)}</b><br>${x.n ? `${n(x.al)} com o governo<br>${n(x.n - x.al)} contra` : 'Nenhuma votação com orientação'}`)}"><div class="h" style="height:${h}px"><div class="e" style="height:${(h * x.n / mx).toFixed(1)}px"><i style="height:${x.n ? (100 * x.al / x.n).toFixed(1) : 0}%"></i></div></div></div>`; }).join('')}</div>${anosTri()}${Q.leg2([['', 'Com o governo'], ['k', 'Contra']])}`;
  }

  // ---------- emendas individuais ----------
  const anosEm = e => e.anos.map(x => { const pg = x[4] + x[5]; return [String(x[0]), x[2], pg, `<b>${x[0]}</b><br>${R(x[2])} empenhados<br>${R(pg)} pagos`]; });
  const faltaEm = e => Math.max(0, e.anos.reduce((a, x) => a + x[2] - x[4] - x[5], 0));
  const NOTA_EM = p => `<p class="fonte">Portal da Transparência (CGU), ${data(p.emendas.fonte.atualizado_em)}. O valor por pagar inclui empenho cancelado depois.</p>`;
  const graficoAnos = (p, h) => Q.cols(anosEm(p.emendas), h, { topo: v => n(v / 1e6, 0), alt: `Emendas por ano: ${p.emendas.anos.map(x => `${x[0]}, ${R(x[2])} empenhados`).join('; ')}` }) + Q.leg2([['l', 'Empenhado, em R$ milhões'], ['', 'Já pago']]);
  const areas = (p, k) => { const l = p.emendas.areas || [], g = l.slice(0, l.length > k + 1 ? k : l.length), o = l.slice(g.length); return Q.bh([...g.map(a => [esc(a[0]), R(a[1], 1), a[1], a[2]]), ...(o.length ? [[`Outras ${o.length} áreas`, R(soma(o, 1), 1), soma(o, 1), soma(o, 2)]] : [])]); };
  const tituloFalta = p => { const f = faltaEm(p.emendas); return f > 1e4 ? `Falta pagar <b>${Rx(f)}</b> das emendas` : 'Emendas por ano'; };
  const subEm = p => `${R(soma(p.emendas.anos, 2))} empenhados em emendas individuais desde ${p.emendas.anos[0][0]}`;

  // ---------- cidades: votos de 2026 em tom, emendas em círculo ----------
  const cargo26 = (v, f) => ({ deputado: f ? 'deputada federal' : 'deputado federal', estadual: `${f ? 'deputada' : 'deputado'} ${v.uf === 'DF' ? 'distrital' : 'estadual'}`, senador: f ? 'senadora' : 'senador', governador: f ? 'governadora' : 'governador', presidente: 'presidente' })[v.cargo];
  // Escala do mapa: a usual do cargo, para comparar parlamentares. Quando ela deixa quase todas as cidades no mesmo tom, vale a que mais as separa.
  const FAIXAS = [[0.1, 0.5, 2, 10], [1, 5, 10, 20], [10, 20, 30, 40], [40, 50, 60, 70]], tom = (f, v) => f.filter(x => v >= x).length, corte = x => pc(x, x < 1 ? 1 : 0);
  function faixasDe(cargo, vs) {
    const igual = f => { const c = [0, 0, 0, 0, 0]; vs.forEach(v => { c[tom(f, v)]++; }); return Math.max(...c) / vs.length; };
    const usual = FAIXAS[cargo === 'deputado' || cargo === 'estadual' ? 1 : 2];
    return igual(usual) < 0.9 ? usual : FAIXAS.reduce((m, f) => igual(f) < igual(m) ? f : m, usual);
  }
  let munP = null;
  const dadosMun = p => munP = munP || json(`parlamentar_mun/${p.id}.json`);
  const ufDoMapa = p => { const v = p.municipios && p.municipios.votos; return v && v.uf !== 'BR' ? v.uf : P.UFS[p.uf] ? p.uf : null; };
  async function mapa(p, id) {
    const cx = document.getElementById(id), uf = ufDoMapa(p);
    if (!cx) return;
    let M, D;
    try { [M, D] = await Promise.all([json(`mapa/${uf}.json`), dadosMun(p)]); } catch (e) { cx.innerHTML = '<p class="sub">O mapa não está disponível nesta atualização.</p>'; return; }
    const L = Object.fromEntries(D.linhas.map(l => [l[0], l])), v = D.votos, temV = v && v.uf === uf, pv = l => l && l[2] ? 100 * (l[1] || 0) / l[2] : 0;
    const alvo = M.m.map(m => m[0]), f = temV ? faixasDe(v.cargo, alvo.map(i => pv(L[i]))) : [], mE = Math.max(1, ...alvo.map(i => L[i] ? L[i][3] || 0 : 0)), nome = i => (D.nomes[i] || [])[0];
    let nm = {};
    if (alvo.some(i => !nome(i))) try { nm = Object.fromEntries((await json(`uf/${uf}.json`)).mun.map(m => [m[0], m[1]])); } catch (e) { /* a dica sai sem o nome */ }
    cx.innerHTML = `<svg class="mv" viewBox="0 0 ${M.w} ${M.h}" role="group" aria-label="Mapa ${P.deUf(uf)}: tom mais forte onde teve mais votos em 2026, círculo maior onde pôs mais emendas">${M.m.map(([i, d]) => { const l = L[i]; return `<a href="/municipio?id=${i}" tabindex="-1" aria-label="${esc(nome(i) || nm[i] || '')}"><path class="v${temV ? tom(f, pv(l)) : 'x'}" d="${d}" data-m="${i}" data-d="${esc(`<b>${esc(nome(i) || nm[i] || '')}</b><br>${temV ? (l && l[1] ? `${n(l[1])} votos, ${pc(pv(l))} dos válidos<br>` : 'Sem voto<br>') : ''}${l && l[3] ? `${R(l[3])} em emendas desde 2023` : 'Sem emenda empenhada'}`)}"/></a>`; }).join('')}</svg>
      <div class="leg2">${temV ? [`menos de ${corte(f[0])} dos votos`, ...[0, 1, 2].map(i => `${corte(f[i])} a ${corte(f[i + 1])}`), `${corte(f[3])} ou mais`].map((x, i) => `<span><i style="background:var(--mapa-${i + 1})"></i>${x}</span>`).join('') : ''}<span><i class="o"></i>emendas</span></div>`;
    // o centro de cada círculo sai do próprio contorno
    const svg = cx.querySelector('svg'), escala = M.w / 1000;
    [...svg.querySelectorAll('path[data-m]')].filter(x => (L[x.dataset.m] || [])[3] > 0).map(x => [x.getBBox(), L[x.dataset.m][3]]).sort((a, b) => b[1] - a[1]).forEach(([b, e]) => {
      const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      c.setAttribute('cx', b.x + b.width / 2); c.setAttribute('cy', b.y + b.height / 2); c.setAttribute('r', (escala * (2 + 17 * Math.sqrt(e / mE))).toFixed(1)); svg.append(c);
    });
  }
  async function cidades(p, id) {
    const cx = document.getElementById(id);
    if (!cx) return;
    let D, M;
    try { [D, M] = await Promise.all([dadosMun(p), temMapa(p) ? json(`mapa/${ufDoMapa(p)}.json`).catch(() => null) : null]); } catch (e) { P.falha(cx, e, 'as cidades'); return; }
    const temV = D.linhas.some(l => l[1]), l = D.linhas.slice().sort((a, b) => temV ? (b[1] || 0) - (a[1] || 0) : (b[3] || 0) - (a[3] || 0)).slice(0, Q.aoLado(M));
    cx.innerHTML = Q.tq([['Cidade'], ...(temV ? [['Votos', 1]] : []), ['Emendas', 1]], l.map(x => [Q.lMun(x[0], D.nomes[x[0]][0]), ...(temV ? [`${n(x[1])}<span class="sub">${pc(100 * x[1] / x[2])}</span>`] : []), x[3] ? R(x[3]) : '<span class="nada">Nenhuma</span>']));
  }
  const temCidades = p => p.municipios && (p.municipios.n_votos || p.municipios.n_emendas);
  const temMapa = p => temCidades(p) && ufDoMapa(p) && ufDoMapa(p) !== 'DF';
  const TIT_MAPA = p => p.municipios.votos && p.municipios.votos.uf !== 'BR' ? ['Onde teve votos e onde pôs emendas', 'Tom mais forte, mais votos em 2026. Círculo maior, mais emendas desde 2023.'] : ['Onde pôs emendas', 'Círculo maior, mais emendas desde 2023.'];

  // ---------- discursos: o que dizem do governo ----------
  // Rótulos lidos fora do site (ferramentas/tom); aqui só se contam. Ordem dos botões e das cores do gráfico.
  const TONS = [
    { id: 'nao_trata', rot: 'Não tratam do governo', um: 'Não trata do governo', cor: 'n' },
    { id: 'cita', rot: 'Citam sem avaliar', um: 'Cita o governo sem avaliar', cor: 'e' },
    { id: 'apoia', rot: 'Apoiam', um: 'Apoia o governo', cor: '' },
    { id: 'critica', rot: 'Criticam', um: 'Critica o governo', cor: 'k' },
    { id: 'misto', rot: 'Mistos', um: 'Misto (apoia e critica)', cor: 'm' },
    { id: 'sem_consenso', rot: 'Sem consenso', um: 'Sem consenso entre as leituras', cor: 'x' },
    { id: 'sem_texto', rot: 'Sem texto oficial', um: 'Sem texto oficial para ler', cor: 'x' },
    { id: 'nao_lido', rot: 'Ainda não lidos', um: 'Ainda não lido', cor: 'x' },
  ];
  const tomDe = d => d.tom || 'nao_lido';
  const rotTom = id => (TONS.find(t => t.id === id) || {}).um || '—';
  function barrasTom(D) {
    const c = { ...D.cont };
    if (D.n > D.rotulados) c.nao_lido = D.n - D.rotulados;
    return Q.bh(TONS.filter(t => c[t.id] || ['nao_trata', 'cita', 'apoia', 'critica'].includes(t.id)).map(t => [t.rot, n(c[t.id] || 0), c[t.id] || 0, null, t.cor]));
  }
  function trisTom(D, h) {
    const T = Object.fromEntries((D.trimestres || []).map(x => [x.t, x])), tot = x => x ? TONS.reduce((a, t) => a + (x[t.id] || 0), 0) : 0, mx = Math.max(1, ...TRIS.map(t => tot(T[t]))), usados = TONS.filter(t => TRIS.some(k => T[k] && T[k][t.id]));
    return `<div class="cols ct" role="img" aria-label="Discursos por trimestre, pelo que dizem do governo">${TRIS.map(k => `<div data-d="${esc(`<b>${rotTri(k)}</b><br>${tot(T[k]) ? usados.filter(t => T[k][t.id]).map(t => `${t.rot}: ${T[k][t.id]}`).join('<br>') : 'Nenhum discurso'}`)}"><div class="h" style="height:${h}px">${usados.slice().reverse().filter(t => T[k] && T[k][t.id]).map(t => `<b class="t-${t.cor || 'a'}" style="height:${(h * T[k][t.id] / mx).toFixed(1)}px"></b>`).join('')}</div></div>`).join('')}</div>${anosTri()}`;
  }

  // ---------- a página ----------
  async function iniciar() {
    const id = P.param('id'), alvo = document.getElementById('ficha');
    if (!id) { alvo.innerHTML = '<p class="vazio">Escolha um parlamentar pela <a href="/busca">busca</a> ou pelas <a href="/congresso/bancadas">bancadas</a>.</p>'; return; }
    let p, gov, idx;
    try { [p, gov, idx] = await Promise.all([json(`parlamentar/${id}.json`), json('governismo.json'), json('parlamentares.json')]); } catch (e) { P.falha(alvo, e, 'a ficha deste parlamentar', { registro: 'parlamentar/', titulo: 'Parlamentar não encontrado', procure: 'Procure pelo nome na <a href="/busca">busca</a> ou nas <a href="/congresso/bancadas">bancadas</a>.' }); return; }
    document.title = `${p.nome} · ${P.CFG.nome}`;
    const camara = p.casa === 'camara', cargo = camara ? (p.sexo === 'F' ? 'Deputada federal' : 'Deputado federal') : (p.sexo === 'F' ? 'Senadora' : 'Senador');
    const e27 = p.eleito_2027, s27 = p.senado_2027;
    const v26 = ((p.trajetoria || {}).c || []).find(c => c[0] === 2026 && c[5] === 'e'), venceu26 = !e27 && v26 && !(s27 && v26[1] === 'Senador')
      ? `${vira(p, 'Eleito')} ${esc(minusc(vira(p, v26[1])))} em 2026${v26[6] ? `, com ${n(v26[6])} votos` : ''}.` : '';
    const ctx2027 = venceu26 ? venceu26 + (s27 && /^mandato até/.test(s27.origem || '') ? ` Tem ${esc(s27.origem)} no Senado.` : '') : e27 ? `${p.sexo === 'F' ? 'Eleita' : 'Eleito'} em 2026 para a Câmara de 2027${e27.partido && e27.partido !== p.partido ? `, pelo ${esc(part(e27.partido))}` : ''}${e27.votos ? `, com ${n(e27.votos)} votos` : ''}.`
      : s27 ? `No Senado de 2027: ${esc(minusc(s27.origem || ''))}.` : camara && p.em_exercicio ? 'Fora da Câmara eleita para 2027.' : p.mandato_ate ? `Mandato até ${data(p.mandato_ate)}.` : '';
    const F = { p, idx, gov, camara, cargo, ctx2027, g: p.governismo || {}, gp: p.governismo_partido || {}, fid: p.fidelidade || {}, par: p.participacao || {}, min: idx.minimo_votos || 30,
      eu: idx.parlamentares.find(x => x.id === p.id) || {}, daCasa: camara ? 'da Câmara' : 'do Senado', naCasa: camara ? 'na Câmara' : 'no Senado', colegas: camara ? 'deputados' : 'senadores' };
    alvo.className = 'fch';
    alvo.innerHTML = alto(F);
    P.acoes('parlamentar', p.id, p.nome);
    const temEm = p.emendas && p.emendas.anos.length, abas = { '': 'Resumo', votos: 'Votos' };
    if (temEm || temCidades(p)) abas.emendas = 'Emendas e cidades';
    abas.proposicoes = 'Projetos';
    if (p.discursos) abas.discursos = 'Discursos';
    const corpo = { '': abaResumo, votos: abaVotos, discursos: abaDiscursos, emendas: abaEmendas, proposicoes: abaProposicoes };
    const depois = {
      '': () => { if (temMapa(p)) mapa(p, 'mapaR'); if (temCidades(p)) cidades(p, 'cidR'); },
      votos: () => { votos(p); if (F.g.votos) posicao(F); },
      discursos: () => discursos(p),
      emendas: () => { if (temMapa(p)) mapa(p, 'mapaE'); if (temEm) tabelaEmendas(p); municipios(p); },
      proposicoes: () => { autorias(p); if ((p.relatorias || []).length) relatorias(p); },
    };
    P.abasDaFicha(alvo, {
      abas, corpo: k => corpo[k](F), depois: k => depois[k](),
      notas: { '': 'O principal de cada parte', votos: F.g.votos >= F.min ? `${pc(F.g.taxa)} com o governo` : 'Como votou', emendas: temEm ? `${R(soma(p.emendas.anos, 2))} desde ${p.emendas.anos[0][0]}` : 'Onde teve votos',
        proposicoes: p.n_autorias ? `${n(p.n_autorias)} de autoria` : 'Autoria e relatorias', discursos: p.discursos && p.discursos.n ? `${n(p.discursos.n)} desde ${p.discursos.de.slice(0, 4)}` : '' },
      padrao: P.param('tom') && p.discursos ? 'discursos' : P.param('votos') || P.param('projeto') || P.param('tema') ? 'votos' : P.param('aut') || P.param('rel') ? 'proposicoes' : '',
      onde: Object.fromEntries([['governo', 'votos'], ['calculo', 'votos'], ['votos', 'votos'], ['discursos', 'discursos'], ['emendas', 'emendas'], ['municipios', 'emendas'], ['autorias', 'proposicoes'], ['relatorias', 'proposicoes']].filter(x => x[1] in abas)),
    });
    P.irParaAncora();
  }

  function alto(F) {
    const { p, idx, g, fid, par, min, colegas, naCasa } = F, casa = idx.parlamentares.filter(x => x.casa === p.casa && x.ex && x.id !== p.id);
    // posição entre os colegas em exercício, com um mínimo de votos na conta
    const regua = (rot, v, nv, k, kn, extra) => {
      if (v == null) return null;
      const l = casa.filter(x => x[k] != null && (x[kn] || 0) >= min), t = `${1 + l.filter(x => x[k] > v).length}º entre ${n(l.length + 1)} ${colegas}`;
      return [rot, pc(v), l.length ? Q.reguaTracos(l.map(x => [x[k], x.partido === p.partido]), v, `${rot}: ${pc(v)}. ${t}`) : '', nv < min ? `Em só ${nq(nv, 'votação', 'votações')}: a comparação vale pouco` : `${t}${extra || ''}`];
    };
    const e = p.emendas, u = e && (e.anos.find(x => x[0] === e.ano) || e.anos[e.anos.length - 1]), pg = u && u[4] + u[5];
    const regs = Q.regs([regua('Votou com o governo', g.taxa, g.votos, 'gov', 'nv', F.gp.taxa != null ? `. A bancada ${esc(Q.doPart(p.partido))} votou ${pc(F.gp.taxa)}` : ''),
      regua('Votou com o próprio partido', fid.taxa, fid.votos, 'fid', 'nf'), regua('Participou das votações', par.taxa, par.votacoes, 'par', 'np'),
      u && [`Emendas empenhadas em ${u[0]}`, R(u[2]), `<span class="tr tr--reg"><i class="e" style="width:100%"></i><i style="width:${u[2] ? Math.min(100, 100 * pg / u[2]).toFixed(1) : 0}%"></i></span>`, `${R(pg)} já foram pagos`]].filter(Boolean),
      `Cada traço é ${F.camara ? 'um deputado' : 'um senador'} em exercício com ao menos ${n(min)} votos. Os coloridos são ${esc(Q.doPart(p.partido))}. <a href="#calculo">Como cada número é calculado</a>`);
    return `<section class="cabf"><div class="trilha"><a href="/congresso/bancadas">${F.camara ? 'Câmara dos Deputados' : 'Senado Federal'}</a>${P.UFS[p.uf] ? `<a href="/estado?uf=${p.uf}">${esc(P.UFS[p.uf])}</a>` : ''}</div><span id="acoes"></span>
      <h1 class="cabf__nome">${esc(p.nome)}</h1><p class="cabf__sub">${esc(F.cargo)}, <a class="liga" href="/partido?sigla=${encodeURIComponent(p.partido)}">${esc(part(p.partido))}</a>${P.UFS[p.uf] ? ` ${P.deUf(p.uf)}` : ''}</p>
      <div class="abre"><div>${quem(F)}${trajetoria(p)}</div><div>${regs}${eleicoes(p)}</div></div></section>`;
  }

  // o cadastro da Câmara repete, na data de cada posse, o partido das legislaturas anteriores: vale o da legislatura mais nova, sem repetir o nome
  const MESMO = { SDD: 'SOLIDARIEDADE', SD: 'SOLIDARIEDADE', PMDB: 'MDB', PRB: 'REPUBLICANOS', PTN: 'PODE', PR: 'PL', PPS: 'CIDADANIA', DEMOCRATAS: 'DEM', 'S/PARTIDO': 'S.PART.' };
  const PART_ANTIGO = { DEM: 'DEM', PSL: 'PSL', 'S.PART.': 'Sem partido' };
  function partidos(p) {
    const l = [];
    (p.partidos || []).slice().sort((a, b) => a.desde.localeCompare(b.desde) || (a.legislatura || 0) - (b.legislatura || 0)).forEach(x => {
      const s = MESMO[x.sigla] || x.sigla;
      if (l.length && l[l.length - 1].desde === x.desde) l.pop();
      if (!l.length || l[l.length - 1].s !== s) l.push({ s, desde: x.desde });
    });
    return l.map((x, i) => [PART_ANTIGO[x.s] || esc(part(x.s)), l[i + 1] ? `${data(x.desde)} a ${data(l[i + 1].desde)}` : `desde ${data(x.desde)}`]).reverse();
  }

  function abaResumo(F) {
    const { p, g, camara, naCasa, eu } = F, e = p.emendas, temEm = e && e.anos.length, D = p.discursos, des = p.desfecho || {}, contra = g.votos - g.alinhados, dif = F.gp.taxa != null ? g.taxa - F.gp.taxa : 0;
    const linhas = (xs, cab, k) => Q.abre(xs.length, k, m => Q.tq(cab, xs.slice(0, m)));
    const com = (p.comissoes || []).slice().sort((a, b) => (b.cargo !== 'Suplente') - (a.cargo !== 'Suplente')).map(c => [`<a href="/congresso/bancadas?aba=comissoes&casa=${p.casa}&comissao=${encodeURIComponent(c.oid)}">${esc(c.nome || c.sigla)}</a>`, esc(c.cargo || '')]);
    const cad = [['Nome civil', esc(P.nomeProprio(p.nome_civil || ''))], ['Nascimento', p.nascimento ? data(p.nascimento) : ''], ['Naturalidade', esc(p.naturalidade || '')], ['Condição', p.condicao === 'EFETIVADO' ? `Suplente ${vira(p, 'efetivado')}` : esc(p.condicao || '')], ['Bloco no Senado', esc(p.bloco || '')], ['Mandato até', p.mandato_ate ? data(p.mandato_ate) : ''],
      ['Exercício na legislatura', (p.exercicio || []).map(([a, b]) => b ? `${data(a)} a ${data(b)}` : `desde ${data(a)}`).join('; ')], ['E-mail institucional', p.email ? `<a href="mailto:${esc(p.email)}">${esc(p.email).replace('@', '<wbr>@')}</a>` : '']].filter(x => x[1]);
    const mov = (p.eventos || []).slice().reverse().map(x => [esc(x.texto), data(x.data)]);
    const lid = cargos(p).map(l => [esc(l.rot), l.desde ? data(l.desde) : '']), pts = partidos(p);
    return (g.votos ? fx(q('g', `Votou com o governo em <b>${pc(g.taxa)}</b> das votações${F.gp.taxa != null && Math.abs(dif) >= 1 ? `, ${dif > 0 ? 'mais' : 'menos'} que o partido` : ''}`, `Por trimestre, comparado com a bancada ${esc(Q.doPart(p.partido))} ${naCasa}`, linhaGov(p, 200)),
        q('p', `${n(g.alinhados)} votos com o governo, ${n(contra)} contra`, 'Votações com orientação do governo, por trimestre', comContra(p, 168) + vai('votos', 'Ver as votações'))) : '')
      + (temEm ? fx(q('p', tituloFalta(p), subEm(p), graficoAnos(p, 190)), q('g', 'Para que áreas foram', `Emendas de ${e.anos[0][0]} a ${e.anos[e.anos.length - 1][0]}`, areas(p, 6) + NOTA_EM(p))) : '')
      + (temCidades(p) ? fx(temMapa(p) ? q('g', ...TIT_MAPA(p), '<div id="mapaR" class="mapa-cx"></div>') : '', q(temMapa(p) ? 'p' : 'i', p.municipios.votos ? 'Cidades com mais votos' : 'Cidades com mais emendas', p.municipios.votos ? 'Votos em 2026 e emendas desde 2023' : 'Emendas desde 2023', `<div id="cidR"></div>${vai('emendas', 'Ver as cidades')}`)) : '')
      + fx(q('t', 'Projetos', `${nq(p.n_autorias, 'projeto', 'projetos')} de autoria, ${n(p.n_primeiro_autor)} como primeiro autor`, (Object.keys(des).length ? Q.bh(DESFECHOS.filter(d => des[d.id]).map(d => [d.um, n(des[d.id]), des[d.id], null, d.id === 'tramitacao' ? 'e' : d.id === 'norma' || d.id === 'aprovada' ? '' : 'n'])) : '') + (camara && eu.nr ? `<p class="sub" style="margin-top:8px">${p.sexo === 'F' ? 'Relatora' : 'Relator'} de ${nq(eu.nr, 'projeto', 'projetos')} agora.</p>` : '') + vai('proposicoes', 'Ver os projetos')),
        com.length ? q('t', 'Comissões', 'Onde tem vaga hoje', linhas(com, [['Comissão'], ['Vaga', 1]], 6)) : q('t', 'Comissões', '', '<p class="sub">Sem comissão permanente na fonte.</p>'),
        D ? q('t', 'Discursos', `${nq(D.n, 'discurso', 'discursos')}${D.de ? ` desde ${data(D.de)}` : ''}`, (D.rotulados ? barrasTom(D) : '<p class="sub">Ainda não lidos quanto ao tom.</p>') + vai('discursos', 'Ver os discursos')) : '')
      + fx(q('t', 'Cadastro', '', Q.tq([['Dado'], ['', 1]], cad, 'cad-t')), pts.length ? q('t', 'Partidos', `Desde que chegou ${camara ? 'à Câmara' : 'ao Senado'}`, linhas(pts, [['Partido'], ['Período', 1]], 6)) : '', lid.length || mov.length ? q('t', lid.length ? 'Lideranças e cargos' : 'Movimentos na legislatura', '', linhas(lid.length ? lid : mov, [[lid.length ? 'Cargo' : 'Movimento'], [lid.length ? 'Desde' : 'Data', 1]], 6) + (lid.length && mov.length ? `<details class="mais"><summary>Movimentos na legislatura</summary>${Q.tq([['Movimento'], ['Data', 1]], mov)}</details>` : '')) : '')
      + fonte(p.fonte, 'cadastro oficial e votações nominais do Plenário desde fevereiro de 2023') + (p.trajetoria ? '<p class="fonte">Cargos e candidaturas: TSE, desde 1994, e o que cada deputado informou à Câmara. Candidatura sem resultado na fonte não aparece.</p>' : '');
  }

  function abaVotos(F) {
    const { p, g, gp, gov, camara, naCasa } = F;
    return `<div id="governo">${g.votos ? fx(q('g', 'Voto com o governo', `Por trimestre, comparado com a bancada atual ${esc(Q.doPart(p.partido))} ${naCasa}`, linhaGov(p, 230)), q('p', `${n(g.alinhados)} com o governo, ${n(g.votos - g.alinhados)} contra`, 'Votações com orientação do governo, por trimestre', comContra(p, 200)))
        + fx(q('i', 'Entre os colegas', '<span id="posFrase"></span>', '<div id="gPos"></div>')) + '<div id="porTema"></div>' : fx(q('i', 'Voto com o governo', '', semVoto))}
      ${P.comoCalcula([`Voto com o governo: ${Q.minuscula(esc(gov.definicao))} O partido é o que cada parlamentar tinha na data da votação.`,
        'Voto com o próprio partido: igual ao de mais da metade dos colegas do mesmo partido na mesma votação, sem contar o da própria pessoa. Entra só a votação em que ao menos dois colegas votaram e houve essa maioria.',
        `Por tema: o tema é o que a Câmara dá a cada proposição${camara ? '' : ', também às que o Senado votou'}. Uma votação pode ter mais de um tema e conta em cada um. Aparecem os temas em que há pelo menos ${n(MIN_TEMA)} votos com orientação do governo.`,
        `Participação: votações nominais em que registrou voto, inclusive abstenção e obstrução, entre as realizadas enquanto estava em exercício. A ausência pode ter motivo, como licença curta ou missão oficial, que a fonte ${camara ? 'da Câmara não separa' : 'do Senado informa na própria votação'}.`], 'governo', 'calculo')}${fonte(p.fonte, 'votações nominais e orientação de bancada')}</div>
      <section class="bloco" id="votos"><div class="bloco__top"><h2>Votos em Plenário</h2></div>
        <form class="acha-voto" id="achaVoto" role="search"><label class="campo"><span>Projeto ou assunto</span><input class="inp" id="qVoto" type="search" autocomplete="off" spellcheck="false" placeholder="PEC 45/2019 ou reforma tributária"></label><label class="campo"><span>Tema</span><select class="sel" id="temaVoto"><option value="">Todos</option></select></label></form>
        <div class="seg" role="group" aria-label="Quais votos mostrar">${FILTROS_VOTO.map(f => `<button type="button" data-votos="${f.id}">${esc(f.rot)}${f.total ? ` (${num(f.total(p))})` : ''}</button>`).join('')}</div>
        <div id="tVotos"><p class="carregando">Carregando os votos…</p></div>${fonte(p.fonte)}</section>`;
  }

  function abaEmendas({ p }) {
    const e = p.emendas, temEm = e && e.anos.length, m = p.municipios, v = m && m.votos, t = v && v.t1;
    return (temEm ? `<div id="emendas">${fx(q('p', tituloFalta(p), subEm(p), graficoAnos(p, 210)), q('g', 'Por área', `Emendas de ${e.anos[0][0]} a ${e.anos[e.anos.length - 1][0]}`, areas(p, 9) + Q.leg2(Q.EMP_PAGO) + NOTA_EM(p)))}</div>` : '')
      + (temMapa(p) ? fx(q('i', ...TIT_MAPA(p), '<div id="mapaE" class="mapa-cx"></div>')) : '')
      + (temCidades(p) ? `<section class="bloco" id="municipios"><div class="bloco__top"><h2>Cidade por cidade</h2></div>
        <p class="bloco__sub">${v ? `Em 2026 concorreu a ${cargo26(v, p.sexo === 'F')}${v.uf !== 'BR' ? ' por ' + P.lEst(v.uf) : ''}${t ? ` e teve ${num(t.votos)} votos${v.t2 ? ' no 1º turno' : ''}` : ''}. ` : 'Não aparece entre os candidatos de 2026 a presidente, governador, senador ou deputado. '}Emendas: empenhos de 2023 em diante com aplicação em cada cidade. Uma coluna não explica a outra.</p>
        <div id="tMun"><p class="carregando">Carregando as cidades…</p></div><div id="fMun"></div></section>` : '')
      + (temEm ? `<section class="bloco"><div class="bloco__top"><h2>Ano por ano</h2></div><div id="tEmAno"></div>
        <p class="nota"><a href="/emendas?autor=${encodeURIComponent(p.id)}&ano=todos&aba=emendas">Ver cada emenda no painel de emendas</a>. Empenho é a reserva do dinheiro; pagamento é a saída. Nada aqui é comparado com os votos dados em Plenário.</p>${fonte(e.fonte)}</section>` : '');
  }

  function abaDiscursos({ p, naCasa }) {
    const D = p.discursos, c = D.cont || {}, pm = D.partido || {}, avaliam = D.avaliam || 0;
    const apoio = D.apoio != null ? `${pc(D.apoio)} de apoio nos ${nq(avaliam, 'discurso que avalia', 'discursos que avaliam')} o governo` : `${avaliam ? `Só ${nq(avaliam, 'avalia', 'avaliam')}` : 'Nenhum avalia'} o governo, menos que o mínimo de ${num(D.minimo)} para calcular a porcentagem de apoio`;
    return `<div id="discursos">${D.rotulados ? fx(q('g', c.nao_trata ? `Dos ${nq(D.lidos, 'discurso lido', 'discursos lidos')}, ${num(c.nao_trata)} não ${c.nao_trata === 1 ? 'trata' : 'tratam'} do governo federal` : `${nq(D.lidos, 'discurso lido', 'discursos lidos')}`, 'Discursos por trimestre, pelo que dizem do governo', trisTom(D, 190)),
        q('p', 'O que dizem do governo', '', barrasTom(D) + `<p class="fonte">${apoio}.${pm.media != null ? ` Média ${esc(Q.doPart(p.partido))} ${naCasa}: ${pc(pm.media)}, entre ${num(pm.n)} parlamentares com ao menos ${num(D.minimo)}.` : ''}</p>`)) : ''}
      <section class="bloco"><div class="bloco__top"><h2>Discurso por discurso</h2><span class="contagem">${nq(D.n, 'discurso', 'discursos')}${D.de ? ` de ${data(D.de)} a ${data(D.ate)}` : ''}</span></div>
        ${D.rotulados ? '' : '<p class="bloco__sub">O tom destes discursos em relação ao governo ainda não foi lido. A lista traz o registro oficial de cada um, com o resumo da Casa quando existe.</p>'}
        <div id="tDisc"><p class="carregando">Carregando os discursos…</p></div>${fonte(D.fonte, 'registro oficial de cada discurso')}</section></div>`;
  }

  // relatorias na Câmara (gerar.py, _relatoria): "agora" é o projeto que está com a pessoa; os outros grupos, o que veio depois
  const RELATADOS = [
    { id: 'agora', rot: 'Na relatoria agora', curto: 'Na relatoria' },
    { id: 'espera', rot: 'Em outra etapa da Câmara', curto: 'Outra etapa' },
    { id: 'aprovada', rot: 'Aprovados na Câmara', curto: 'Aprovado' },
    { id: 'norma', rot: 'Viraram lei ou outra norma', curto: 'Virou norma' },
    { id: 'encerrada', rot: 'Arquivados ou encerrados', curto: 'Encerrado' },
  ];
  // barras que filtram a lista ao lado: attr = o data- do botão; grupos com { id, um ou rot }; cont = quantos há em cada um
  const COR_GRUPO = { tramitacao: 'e', espera: 'e', encerrada: 'n', sem: 'n' };
  const barrasFiltro = (attr, grupos, cont, marcado, rotulo) => {
    const mx = Math.max(...grupos.map(d => cont[d.id]), 1);
    return `<ol class="bh" aria-label="${esc(rotulo)}">${grupos.map(d => `<li><button type="button" class="pp" data-${attr}="${d.id}" aria-pressed="${marcado === d.id}"><span>${esc(d.um || d.rot)}</span><b>${num(cont[d.id])}</b>${Q.trilho(cont[d.id], mx, null, COR_GRUPO[d.id] || '')}</button></li>`).join('')}</ol>`;
  };
  function abaProposicoes({ p, camara }) {
    const todos = p.autorias_ano || [], anos = todos.filter(x => x[0] >= '2023'), antes = todos.filter(x => x[0] < '2023').reduce((s, x) => s + x[1], 0), tipos = p.autorias_tipo || [], ela = p.sexo === 'F', rel = p.relatorias_n || {}, agora = rel.agora || 0;
    const legislatura = camara ? 'Projetos de lei, propostas de emenda à Constituição e decretos legislativos desde 2023' : 'Projetos, propostas de emenda à Constituição, decretos e resoluções com tramitação nesta legislatura';
    // quem conta como autor (recortes/gerar.py): a assinatura de apoio, que a emenda à Constituição exige, fica fora da conta e é dita à parte
    const autor = (camara ? `Conta como autoria o que ${ela ? 'ela propôs, sozinha' : 'ele propôs, sozinho'} ou com outros deputados. A assinatura de apoio, como a que toda PEC exige de 171 deputados, não conta.` : 'Nas PECs, que precisam da assinatura de 27 senadores, conta só quem assinou primeiro: o Senado não separa quem propõe de quem apoia.')
      + (p.n_apoios ? ` ${ela ? 'Ela' : 'Ele'} assinou em apoio mais ${camara ? nq(p.n_apoios, 'projeto', 'projetos') : nq(p.n_apoios, 'PEC', 'PECs')}.` : '');
    return fx(p.n_autorias ? q('t', 'Onde estão os projetos', 'Toque numa barra para ver só esses na lista', '<div id="desf"></div>') : '',
        anos.length ? q('t', 'Apresentados por ano', '', Q.cols(anos.map(([a, t, um]) => [a, t, um, `${a}: ${nq(t, 'projeto', 'projetos')}, ${n(um)} como ${ela ? 'primeira autora' : 'primeiro autor'}`]), 168, { topo: n, alt: `Projetos por ano: ${anos.map(x => `${x[0]}, ${x[1]}`).join('; ')}` }) + Q.leg2([['', ela ? 'Primeira autora' : 'Primeiro autor'], ['l', ela ? 'Coautora' : 'Coautor']]) + (antes ? `<p class="sub">Mais ${n(antes)} de antes de 2023, ${camara ? 'votados' : 'com andamento'} nesta legislatura.</p>` : '')) : '',
        tipos.length ? q('t', 'Por tipo', '', Q.bh(tipos.slice(0, 6).map(([s, k]) => [esc(TIPO_PROP[s] || s), n(k), k]))) : '')
      + `<div id="autorias">${fx(q('i', 'Projetos de autoria', `${legislatura}, inclusive em coautoria`, `<div id="tAut"></div>
        ${p.n_autorias ? '<p class="fonte">“Aprovados na Casa de origem” são os que seguiram para a outra Casa, para o Congresso ou para a sanção. As barras contam todos os projetos de autoria.</p>' : ''}<p class="fonte">${autor}</p>${fonte(p.fonte)}`))}</div>`
      + ((p.relatorias || []).length ? `<div id="relatorias">${blocoRelatorias(p, ela, agora)}</div>` : '') + (p.n_autorias ? '' : '<div id="desf" hidden></div>');
  }
  function blocoRelatorias(p, ela, agora) {
    const minhas = p.relatorias.filter(x => x.grupo === 'agora'), falta = minhas.filter(x => x.situacao === 'Aguardando Parecer').length, prontos = minhas.length - falta, orgaos = {};
    minhas.forEach(x => { if (x.orgao) (orgaos[x.orgao] = orgaos[x.orgao] || { n: 0, nome: x.orgao_nome }).n++; });
    const lo = Object.entries(orgaos).sort((a, b) => b[1].n - a[1].n);
    const sub = !agora ? `Nenhum projeto está com ${ela ? 'a deputada' : 'o deputado'} agora` : [falta && `${n(falta)} ${falta === 1 ? 'espera' : 'esperam'} o parecer`, prontos && `${n(prontos)} ${prontos === 1 ? 'tem' : 'têm'} parecer e ${prontos === 1 ? 'espera' : 'esperam'} votação`].filter(Boolean).join('; ');
    return fx(q('', agora ? `${ela ? 'Relatora' : 'Relator'} de <b>${n(agora)}</b> ${agora === 1 ? 'projeto' : 'projetos'} agora` : 'Relatorias na Câmara', sub, '<div id="relB"></div>'),
        lo.length ? q('', 'Onde estão os que relata agora', '', Q.abre(lo.length, 6, m => Q.bh(lo.slice(0, m).map(([s, o]) => [P.orgao(s, { [s]: o.nome }), n(o.n), o.n]), lo[0][1].n))) : '')
      + fx(q('i', 'Projetos que relatou', '', `<div id="tRel"></div><p class="fonte">A Câmara guarda o último relator de cada projeto, mesmo depois que ele muda de comissão, é aprovado ou vira lei. Só está na relatoria agora o que espera o parecer, a pauta ou a votação.</p>${fonte(p.fonte)}`));
  }
  const TIPO_PROP = { PL: 'Projetos de lei', PLP: 'Projetos de lei complementar', PEC: 'Propostas de emenda à Constituição', PDL: 'Decretos legislativos', MPV: 'Medidas provisórias', PLN: 'Projetos de lei do Congresso', PLV: 'Projetos de lei de conversão', PRS: 'Resoluções do Senado', PRC: 'Resoluções da Câmara', PRN: 'Resoluções do Congresso', PLS: 'Projetos de lei do Senado', PLC: 'Projetos de lei da Câmara' };

  async function discursos(p) {
    let D;
    try { D = await json(`discursos/${p.id}.json`); } catch (e) { P.falha(document.getElementById('tDisc'), e, 'os discursos deste parlamentar'); return; }
    listaDiscursos(p, D);
    nota(p, D);
  }

  // ---------- posição entre os colegas: um ponto por parlamentar em exercício ----------
  function posicao({ p, idx, g, gp, min, colegas, daCasa }) {
    const l = idx.parlamentares.filter(x => x.casa === p.casa && x.ex && x.gov != null && (x.nv || 0) >= min && x.id !== p.id), dp = l.filter(x => x.partido === p.partido).map(x => x.gov);
    const acima = l.filter(x => x.gov > g.taxa).length, abaixo = l.filter(x => x.gov < g.taxa).length, med = ((idx.reguas || {})[p.casa] || {}).gov;
    document.getElementById('posFrase').innerHTML = `${n(acima)} ${colegas} votaram mais com o governo e ${n(abaixo)}, menos. A mediana ${daCasa} é ${pc(med)}.${dp.length ? ` ${dp.length > 1 ? `Os outros ${n(dp.length)}` : 'O outro'} ${esc(Q.doPart(p.partido))} ${dp.length > 1 ? `vão de ${pc(Math.min(...dp))} a ${pc(Math.max(...dp))}` : `tem ${pc(dp[0])}`}.` : ''}${gp.taxa != null ? ` A média da bancada no período é ${pc(gp.taxa)}.` : ''}${g.votos < min ? ` ${esc(p.nome)} tem só ${n(g.votos)} votos com orientação: a comparação vale pouco.` : ''}`;
    document.getElementById('gPos').innerHTML = Q.nuvem(l.concat({ ...p, gov: g.taxa, eu: 1 }), { v: x => x.gov, forte: x => x.partido === p.partido, eu: x => x.eu, alt: `Cada ponto é um dos ${n(l.length + 1)} ${colegas} em exercício, da esquerda para a direita conforme a parte das votações em que acompanhou o governo` })
      + Q.leg2([['eu', esc(p.nome)], ['', `Do ${esc(part(p.partido))}`], ['c', `Demais ${colegas}`]]);
  }

  // ---------- tabelas com ordem, filtro e CSV ----------
  function tabelaEmendas(p) {
    const e = p.emendas, R = v => P.reais(v), C = P.reaisCsv;
    const val = (rot, id) => ({ id, rot, cls: 'n', ordem: 'desc', html: x => R(x[id]), csv: x => C(x[id]) });
    P.tabela('#tEmAno', { linhas: e.anos.map(x => ({ ano: x[0], n: x[1], emp: x[2], liq: x[3], pago: x[4], rap: x[5] })), nomeCsv: `emendas_${p.id}`, ordenar: 'ano', dir: 'desc', limite: 10,
      colunas: [{ id: 'ano', rot: 'Ano', html: x => `<a href="/emendas?autor=${encodeURIComponent(p.id)}&ano=${x.ano}&aba=emendas">${x.ano}</a>` }, { id: 'n', rot: 'Emendas', cls: 'n' }, val('Empenhado', 'emp'), val('Liquidado', 'liq'), val('Pago no ano', 'pago'), val('Restos a pagar pagos', 'rap')] });
  }

  async function municipios(p) {
    const caixa = document.getElementById('tMun');
    if (!caixa) return;
    let d;
    try { d = await json(`parlamentar_mun/${p.id}.json`); } catch (e) { P.falha(caixa, e, 'os municípios'); return; }
    const C = P.reaisCsv, linhas = d.linhas.map(([id, v, tot, emp, pago]) => ({ id, nome: d.nomes[id][0], uf: d.nomes[id][1], v, p: v != null && tot ? 100 * v / tot : null, emp, pago }));
    const temV = linhas.some(x => x.v != null), din = (rot, id) => ({ id, rot, cls: 'n', ordem: 'desc', html: x => x[id] ? 'R$ ' + num(Math.round(x[id])) : '—', csv: x => C(x[id]) });
    P.tabela(caixa, { linhas, nomeCsv: `municipios_${p.id}`, ordenar: temV ? 'v' : 'emp', dir: 'desc', limite: 10, passo: 100, contagem: n => `${num(n)} ${n === 1 ? 'município' : 'municípios'}`,
      colunas: [{ id: 'nome', rot: 'Município', html: x => `${P.lMun(x.id, x.nome)} <small>${x.uf}</small>` }]
        .concat(temV ? [{ id: 'v', rot: 'Votos em 2026', cls: 'n', ordem: 'desc', html: x => num(x.v) }, { id: 'p', rot: '% dos votos no município', cls: 'n', ordem: 'desc', html: x => P.pct(x.p), csv: x => x.p == null ? '' : x.p.toFixed(2).replace('.', ',') }] : [], [din('Emendas empenhadas', 'emp'), din('Emendas pagas', 'pago')]),
      csvColunas: [{ id: 'id', rot: 'Código IBGE' }, { id: 'nome', rot: 'Município' }, { id: 'uf', rot: 'UF' }, { id: 'v', rot: 'Votos em 2026' }, { id: 'p', rot: '% dos votos no município', v: x => x.p == null ? '' : x.p.toFixed(2).replace('.', ',') }, din('Emendas empenhadas desde 2023 (R$)', 'emp'), din('Emendas pagas desde 2023 (R$)', 'pago')] });
    document.getElementById('fMun').innerHTML = `<p class="nota">${d.sem_municipio[0] > 0 ? `Mais ${P.reais(d.sem_municipio[0], true)} empenhados em emendas sem município identificado na fonte. ` : ''}O percentual é sobre os votos em candidatos ao mesmo cargo no município${v26Senador(d) ? '; para o Senado, cada eleitor votou em dois nomes' : ''}. <a href="/sobre#municipios">Método</a></p>${d.fonte ? fonte(d.fonte, d.ate ? 'empenhos até ' + data(d.ate) : '') : ''}`;
  }
  const v26Senador = d => d.votos && d.votos.cargo === 'senador';
  // link da proposição: a que só o Senado tem abre na página dele
  const lAut = a => a.existe === false && a.senado_url ? `<a href="${esc(a.senado_url)}" target="_blank" rel="noopener">${esc(P.rotProp(a.chave))}</a>` : lProp(a.chave);
  // a linha no celular: número e desfecho, a ementa e os dados curtos
  const linhaProp = (a, dest, pares) => `<div class="blk__l1"><span>${lAut(a)}</span><span class="blk__dest">${esc(dest)}</span></div><div class="blk__txt">${esc(a.ementa || '')}</div>${P.pares(pares.filter(x => x[1]))}`;
  // lista com as barras que a filtram: ao tocar, o filtro vai para a URL e o foco volta ao mesmo botão, que foi redesenhado
  function filtravel(caixa, attr, param, grupos, cont, padrao, aoMudar) {
    let f = grupos.some(d => d.id === P.param(param)) ? P.param(param) : P.param(param) === 'todos' ? '' : padrao;
    const pinta = () => { caixa.innerHTML = grupos.length ? barrasFiltro(attr, grupos, cont, f, 'Filtrar a lista') : ''; };
    pinta();
    caixa.onclick = ev => {
      const b = ev.target.closest(`[data-${attr}]`), id = b && b.dataset[attr];
      if (!b) return;
      f = f === id ? '' : id;
      P.params({ [param]: f === padrao ? '' : f || 'todos' });
      pinta();
      const novo = caixa.querySelector(`[data-${attr}="${id}"]`);
      if (novo) novo.focus({ preventScroll: true });
      aoMudar();
    };
    return () => f;
  }
  function relatorias(p) {
    const cont = p.relatorias_n || {}, grupos = RELATADOS.filter(d => cont[d.id]), curto = id => (RELATADOS.find(d => d.id === id) || {}).curto || '—';
    const todos = p.relatorias.slice().sort((a, b) => (b.data || '').localeCompare(a.data || '')), ver = () => { const f = filtro(); return f ? todos.filter(a => a.grupo === f) : todos; };
    const orgao = a => a.orgao && (a.grupo === 'agora' || a.grupo === 'espera') ? P.orgao(a.orgao, { [a.orgao]: a.orgao_nome }) : '', sit = a => a.grupo === 'norma' ? 'Virou lei ou outra norma' : P.frase(a.situacao || '') || 'Sem situação na fonte';
    let tab = null;
    const filtro = filtravel(document.getElementById('relB'), 'rel', 'rel', grupos, cont, cont.agora ? 'agora' : '', () => tab.redesenhar(ver()));
    tab = P.tabela('#tRel', {
      linhas: ver(), nomeCsv: `relatorias_${p.id}`, limite: 10, passo: 30, ordenar: 'data', dir: 'desc', vazio: 'Nenhum projeto neste grupo.',
      contagem: k => { const f = filtro(), total = f ? cont[f] : Object.values(cont).reduce((s, v) => s + v, 0); return total > k ? `${num(k)} mais recentes de ${nq(total, 'projeto', 'projetos')}` : nq(k, 'projeto', 'projetos'); },
      celular: a => linhaProp(a, a.grupo === 'agora' ? sit(a) : curto(a.grupo), [['Situação', a.grupo === 'agora' || a.grupo === 'norma' ? '' : esc(sit(a))], ['Órgão', orgao(a)], ['Em', a.data && data(a.data)]]),
      colunas: [{ id: 'chave', rot: 'Projeto', cls: 'nw', v: a => P.rotProp(a.chave), html: a => lProp(a.chave) }, { id: 'ementa', rot: 'Do que trata', cls: 'larga' },
        { id: 'situacao', rot: 'Situação', v: sit, html: a => `${esc(sit(a))}${orgao(a) ? `<br><small>${orgao(a)}</small>` : ''}` }, { id: 'data', rot: 'Último andamento', cls: 'nw', html: a => a.data ? data(a.data) : '—', ordem: 'desc' }],
      csvColunas: [{ id: 'chave', rot: 'Projeto', v: a => P.rotProp(a.chave) }, { id: 'ementa', rot: 'Ementa' }, { id: 'grupo', rot: 'Em que pé está', v: a => curto(a.grupo) }, { id: 'situacao', rot: 'Situação', v: sit }, { id: 'orgao', rot: 'Órgão' }, { id: 'orgao_nome', rot: 'Nome do órgão' }, { id: 'data', rot: 'Último andamento' }],
    });
  }

  function listaDiscursos(p, D) {
    const caixa = document.getElementById('tDisc');
    const conta = {};
    for (const d of D.itens) conta[tomDe(d)] = (conta[tomDe(d)] || 0) + 1;
    const lidos = D.itens.some(d => d.tom);
    const presentes = lidos ? TONS.filter(t => conta[t.id]) : [];
    let ft = presentes.some(t => t.id === P.param('tom')) ? P.param('tom') : '';
    const wrap = document.createElement('div');
    caixa.innerHTML = '';
    if (presentes.length > 1) {
      wrap.className = 'seg seg--tom';
      wrap.setAttribute('role', 'group');
      wrap.setAttribute('aria-label', 'Quais discursos mostrar');
      caixa.before(wrap);
    }
    const pinta = () => {
      if (presentes.length < 2) return;
      wrap.innerHTML = [{ id: '', rot: 'Todos' }].concat(presentes).map(t => `<button type="button" data-tom="${t.id}" aria-pressed="${ft === t.id}">${esc(t.rot)} (${num(t.id ? conta[t.id] : D.itens.length)})</button>`).join('');
    };
    pinta();
    const linhas = () => (ft ? D.itens.filter(d => tomDe(d) === ft) : D.itens);
    const colunas = [
      { id: 'd', rot: 'Data', cls: 'nw', v: d => d.d + (d.h ? ' ' + d.h : ''), html: d => data(d.d), ordem: 'desc' },
      { id: 't', rot: 'Discurso', cls: 'larga', bloco: 'tit', v: d => [d.t, d.f].filter(Boolean).join(' · '),
        html: d => `<b>${esc(d.t || 'Discurso')}</b>${d.f ? `, ${esc(d.f)}` : ''}<br><small>${d.r ? esc(d.r) : d.a ? `Começo da fala: “${esc(d.a)}”` : 'Sem resumo oficial.'}</small>` },
      { id: 'r', rot: 'Resumo oficial', semOrdem: true, v: d => d.r || null, html: () => '', semTabela: true },
    ];
    if (lidos) {
      colunas.push({ id: 'tom', rot: 'Tom em relação ao governo', cls: 'larga', bloco: 'txt', v: d => rotTom(tomDe(d)),
        html: d => `<span class="tom"><i class="tom__q tom--${tomDe(d)}" aria-hidden="true"></i>${esc(rotTom(tomDe(d)))}</span>${d.tr ? `<br><small>“${esc(d.tr)}”</small>` : ''}` });
      colunas.push({ id: 'tr', rot: 'Trecho', semOrdem: true, v: d => d.tr || null, semTabela: true });
    }
    colunas.push({ id: 'u', rot: 'Texto oficial', semOrdem: true, v: d => d.u || null,
      html: d => [d.u ? `<a href="${esc(d.u)}" target="_blank" rel="noopener">Texto</a>` : '', d.v ? `<a href="${esc(d.v)}" target="_blank" rel="noopener">Vídeo</a>` : ''].filter(Boolean).join(' ') || '—' });
    // colunas só do arquivo CSV (resumo e trecho por extenso): fora da tela, que já os mostra junto
    const naTela = colunas.filter(c => !c.semTabela);
    const tab = P.tabela('#tDisc', {
      linhas: linhas(), nomeCsv: `discursos_${p.id}`, ordenar: 'd', dir: 'desc', limite: 12, passo: 30,
      contagem: n => (ft ? `${nq(n, 'discurso', 'discursos')}: ${esc(rotTom(ft).toLowerCase())}` : nq(n, 'discurso', 'discursos')),
      vazio: 'Nenhum discurso com este filtro.',
      colunas: naTela, csvColunas: colunas,
    });
    wrap.onclick = ev => {
      const b = ev.target.closest('[data-tom]');
      if (!b) return;
      ft = ft === b.dataset.tom ? '' : b.dataset.tom;
      P.params({ tom: ft });
      pinta();
      const novo = wrap.querySelector(`[data-tom="${b.dataset.tom}"]`);
      if (novo) novo.focus({ preventScroll: true });
      tab.redesenhar(linhas());
    };
  }

  function nota(p, D) {
    const M = D.metodo || {};
    const sec = document.getElementById('discursos');
    const el = document.createElement('p');
    el.className = 'nota';
    const lidos = D.itens.some(d => d.tom);
    el.innerHTML = (lidos ? `Como o tom é lido: cada discurso é lido pelo Claude, modelo de inteligência artificial da Anthropic, a partir do texto oficial ${p.casa === 'camara' ? 'da Câmara' : 'do Senado'}, `
        + `e recebe um rótulo: apoia, critica, misto, cita o governo sem avaliar ou não trata dele. ${M.leituras ? esc(M.leituras[0].toUpperCase() + M.leituras.slice(1)) + '. ' : ''}`
        + `Quando as leituras discordam, o discurso fica "sem consenso" e não entra na conta. O trecho entre aspas é cópia literal do texto oficial, conferida por programa. `
        + (M.concordancia ? `As duas leituras deram o mesmo rótulo em ${String(M.concordancia).replace('.', ',')}% de ${num(M.comparados)} discursos${M.kappa ? ` (kappa ${String(M.kappa).replace('.', ',')})` : ''}${M.medido_onde ? `, no ${esc(M.medido_onde)}` : ''}${M.sinal_trocado === 0 ? ', sem nenhum caso de apoio numa leitura e crítica na outra' : ''}. ` : '')
        + `Apoio nos discursos: apoia vale 1, misto vale meio e critica vale 0, entre os que avaliam o governo; a porcentagem aparece com ao menos ${num(p.discursos.minimo)}. Média do partido: a média simples desses parlamentares em exercício, cada um com o mesmo peso, quando há ao menos 3 deles. `
        + `O rótulo é uma leitura e pode errar: confira pelo trecho e pelo texto oficial. <a href="/sobre#tom">Método completo</a>.`
      : `O resumo é o da própria Casa; quando não há, aparece o começo da fala, copiado da transcrição oficial.`);
    sec.querySelector('.bloco .fonte').before(el);
  }

  // ---------- votos em Plenário: todos, com os filtros e a procura por projeto ou assunto ----------
  // a ficha traz uma letra por votação (recortes/gerar.py, _votos_em_fila); o que foi a voto vem da lista da página Votações
  async function todosOsVotos(p) {
    const [d, res] = await Promise.all([json('votacoes.json'), P.resumosDe('votacoes')]), l = d.votacoes.filter(x => x.casa === p.casa), F = p.votos;
    if (!F) return [l, [], d.tipos, res, d.temas];
    if (F.v.length !== l.length || F.u !== l[0].id) throw new Error('a ficha e a lista de votações são de coletas diferentes');
    let k = 0;
    return [l, l.map((x, i) => {
      while (F.p[k + 1] && F.p[k + 1][0] <= i) k++;
      return { ...x, voto: F.v[i], mp: F.m[i] === '.' ? null : F.m[i], partido: F.p[k][1] };
    }).filter(x => x.voto !== '.'), d.tipos, res, d.temas];
  }
  async function votos(p) {
    const seg = document.querySelector('#votos .seg'), campo = document.getElementById('qVoto'), caixa = document.getElementById('tVotos');
    let lista, todos, tipos, res, temas;
    try { [lista, todos, tipos, res, temas] = await todosOsVotos(p); } catch (e) { P.falha(caixa, e, 'os votos'); return; }
    // só os temas em que há voto dele, e o que veio no endereço
    const sel = document.getElementById('temaVoto'), ha = new Set(todos.flatMap(x => x.tm || []));
    sel.innerHTML = Q.opTemas(temas.filter(([k]) => ha.has(k)), todos.some(x => !x.tm));
    sel.value = P.param('tema', '');
    porTema(p, todos, t => { sel.value = t; sel.onchange(); document.getElementById('votos').scrollIntoView({ block: 'start' }); });
    const texto = x => x.busca || (x.busca = P.semAcento(`${x.rot} ${x.reg || ''} ${x.ap || ''} ${x.desc} ${x.ementa} ${res[x.prop] || ''}`));
    const casa = t => { const ts = P.semAcento(t).split(' ').filter(Boolean); return x => ts.every(w => texto(x).includes(w)); };
    const trata = v => P.doQueTrata(res, v.prop, v.ementa), hora = v => v.hora ? ', ' + esc(v.hora) : '';
    const colunas = [
      { id: 'data', rot: 'Data', cls: 'nw', html: v => data(v.data), ordem: 'desc', v: v => v.data + ' ' + (v.hora || ''), filha: v => `${P.dataCurta(v.data)}${hora(v)}` },
      { id: 'rot', rot: 'Votação', cls: 'larga', html: v => Q.projeto(lVot(v.id, v.rot), v.ap, trata(v)), filha: v => lVot(v.id, Q.semPlacar(v.desc)) },
      { id: 'tp', rot: 'O que foi a voto', v: v => tipos[v.tp], html: (v, abre) => `${esc(tipos[v.tp])}${abre}` },
      { id: 'voto', rot: 'Voto', v: v => VOTOS[v.voto] || v.voto, html: v => `<b>${esc(VOTOS[v.voto] || v.voto)}</b>` },
      { id: 'og', rot: 'Governo orientou', v: v => VOTOS[v.og] || 'Sem orientação', html: v => esc(VOTOS[v.og] || 'Sem orientação') },
      { id: 'com', rot: 'Com o governo', v: v => (v.og === 'S' || v.og === 'N') && REGISTRADO(v.voto) ? (v.voto === v.og ? 'Sim' : 'Não') : '—',
        html: v => (v.og === 'S' || v.og === 'N') && REGISTRADO(v.voto) ? (v.voto === v.og ? 'Sim' : '<span class="diverge">Não</span>') : '—' },
      { id: 'mp', rot: 'Maioria do partido', v: v => (v.mp ? VOTOS[v.mp] : null), html: v => (v.mp ? (contraPartido(v) ? `<span class="diverge">${esc(VOTOS[v.mp])}</span>` : esc(VOTOS[v.mp])) : '—') },
      { id: 'partido', rot: 'Partido na data', html: v => lPart(v.partido) },
    ];
    // uma linha por votação no arquivo: a principal de cada projeto e, logo depois, as outras dele
    const csvLinhas = ls => ls.flatMap(v => [v, ...v.mais]);
    const csvColunas = [{ rot: 'Data', v: v => v.data }, { rot: 'Votação', v: v => v.rot }, { rot: 'Nome de uso', v: v => v.ap }, { rot: 'Do que trata', v: v => res[v.prop] || v.ementa }, { rot: 'Descrição', v: v => v.desc }].concat(colunas.slice(2).map(c => ({ rot: c.rot, v: c.v || (v => v[c.id]) })));
    // quem não trocou de partido no período não precisa da coluna do partido na tela
    if (new Set(todos.map(v => v.partido)).size < 2) colunas.pop();
    const voto = v => `<b class="blk__dest">${esc(VOTOS[v.voto] || v.voto)}</b>`, pares = v => P.pares(colunas.slice(4).map(c => [c.rot, c.html(v)]));
    const celular = (v, abre) => `<div class="blk__l1"><span>${data(v.data)}</span>${voto(v)}</div><div>${Q.projeto(lVot(v.id, v.rot), v.ap, trata(v))}</div><div class="blk__txt blk__txt--sec">${esc(tipos[v.tp])}</div>${pares(v)}${abre}`;
    const celularFilha = v => `<div class="blk__f"><div class="blk__l1"><span>${P.dataCurta(v.data)}${hora(v)}</span>${voto(v)}</div><div class="dqt">${lVot(v.id, Q.semPlacar(v.desc))}</div>${pares(v)}</div>`;
    let f = FILTROS_VOTO.find(x => x.id === P.param('votos', '')) || FILTROS_VOTO[0];
    let k = 0;   // quantos votos há na lista, que junta os do mesmo projeto numa linha
    const linhas = () => { const l = todos.filter(x => (!f.tem || f.tem(x)) && Q.noTema(x, sel.value) && casa(campo.value)(x)); k = l.length; return Q.porProjeto(l); };
    const comTexto = () => (sel.value === 'sem' ? ' sem tema' : sel.value ? ` do tema ${sel.selectedOptions[0].textContent}` : '') + (campo.value.trim() ? ` com “${campo.value.trim()}”` : '');
    const contagem = g => esc((f.tem ? `${num(k)} ${k === 1 ? f.frase.replace('votos', 'voto') : f.frase}` : nq(k, 'votação nominal', 'votações nominais')) + comTexto() + (g < k ? `, ${f.tem ? 'juntados' : 'juntadas'} por projeto` : ''));
    // na votação secreta a fonte não publica o voto de cada um: quem procura por ela precisa saber que existiu
    const vazio = () => {
      const secretas = campo.value.trim() ? lista.filter(x => x.sec && casa(campo.value)(x)).length : 0;
      return `Nenhum ${f.tem ? f.frase.replace('votos', 'voto') : 'voto'}${esc(comTexto())}.${secretas ? ` ${secretas === 1 ? 'Houve uma votação secreta' : `Houve ${num(secretas)} votações secretas`} com esse texto, e a fonte não publica o voto de cada um.` : ''}`;
    };
    campo.value = P.param('projeto', '');
    const op = { linhas: linhas(), nomeCsv: `votos_${p.id}`, ordenar: 'data', dir: 'desc', limite: 15, passo: 50, contagem, vazio: vazio(), colunas, csvColunas, csvLinhas, celular, celularFilha, filhas: v => v.mais, nomeFilhas: q => nq(q, 'votação', 'votações') };
    const marca = () => seg.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.votos === f.id)));
    marca();
    const tab = P.tabela(caixa, op);
    const refaz = () => { op.vazio = vazio(); tab.redesenhar(linhas()); };
    let espera;
    campo.oninput = () => { clearTimeout(espera); espera = setTimeout(() => { P.params({ projeto: campo.value.trim() }); refaz(); }, 120); };
    document.getElementById('achaVoto').onsubmit = ev => ev.preventDefault();
    sel.onchange = () => { P.params({ tema: sel.value }); refaz(); };
    seg.onclick = ev => {
      const b = ev.target.closest('[data-votos]');
      if (!b) return;
      f = FILTROS_VOTO.find(x => x.id === b.dataset.votos) || FILTROS_VOTO[0];
      P.params({ votos: f.id });
      marca(); refaz();
    };
  }

  // ---------- voto com o governo por tema, ao lado da bancada e da Casa; o nome do tema filtra a lista de votos logo abaixo ----------
  const MIN_TEMA = 15;   // o mesmo de recortes/temas.py (MINIMO_PESSOA), conferido em testes/navegador.js
  async function porTema(p, todos, filtra) {
    const cx = document.getElementById('porTema');
    let D;
    if (!cx) return;
    try { D = await TM.carrega(); } catch (e) { return; }   // o resto da aba não depende deste quadro
    const ls = TM.daPessoa(D, p, todos.filter(v => (v.og === 'S' || v.og === 'N') && REGISTRADO(v.voto)));
    if (ls.length < 2) return;
    const casa = p.casa === 'camara' ? 'Câmara' : 'Senado', nomes = [[p.nome, 'Parlamentar'], [`Bancada ${Q.doPart(p.partido)}`, TM.coluna(p.partido)], [casa, casa]];
    cx.innerHTML = fx(q('i', 'Voto com o governo, por tema', `Os temas em que ${esc(p.nome)} mais votou, do que mais acompanha o governo ao que menos acompanha. <span class="so-tela">O nome do tema filtra a lista de votos.</span>`,
      TM.quadro(ls, { nomes, conta: ['voto', 'votos'], csv: `voto_por_tema_${p.id}`, link: x => `<button type="button" class="lnk" data-tema="${x.id}">${esc(x.nome)}</button>` })));
    cx.onclick = ev => { const b = ev.target.closest('[data-tema]'); if (b) filtra(b.dataset.tema); };
  }

  // ---------- proposições de autoria, com o desfecho que filtra a lista ----------
  function autorias(p) {
    const cont = p.desfecho || {}, grupos = DESFECHOS.filter(d => cont[d.id]), curto = id => (DESFECHOS.find(d => d.id === id) || {}).curto || '—', autoria = a => a.primeiro ? (p.sexo === 'F' ? 'Primeira autora' : 'Primeiro autor') : p.sexo === 'F' ? 'Coautora' : 'Coautor';
    const ver = () => { const f = filtro(), l = p.autorias || []; return (f ? l.filter(a => a.desfecho === f) : l).slice(0, NA_FICHA.autorias); };
    const sit = a => P.frase(a.situacao || '') || '', repete = a => !sit(a) || P.semAcento(sit(a)) === P.semAcento(curto(a.desfecho));
    let tab = null;
    const filtro = filtravel(document.getElementById('desf'), 'aut', 'aut', grupos, cont, '', () => tab.redesenhar(ver()));
    tab = P.tabela('#tAut', {
      linhas: ver(), nomeCsv: `autorias_${p.id}`, ordenar: 'data', dir: 'desc', limite: 12, passo: 30, vazio: 'Nenhum projeto de autoria encontrado nos tipos acompanhados.',
      contagem: k => { const f = filtro(), total = f ? cont[f] : p.n_autorias, qual = f ? `, ${(DESFECHOS.find(d => d.id === f) || {}).rot}` : ''; return total > k ? `${num(k)} mais recentes de ${nq(total, 'projeto', 'projetos')}${qual}` : `${nq(k, 'projeto', 'projetos')}${qual}`; },
      celular: a => linhaProp(a, curto(a.desfecho), [['Situação', repete(a) ? '' : esc(sit(a))], ['Apresentado em', a.data && data(a.data)], ['', a.primeiro ? '' : autoria(a)]]),
      colunas: [{ id: 'chave', rot: 'Projeto', cls: 'nw', v: a => P.rotProp(a.chave), html: lAut }, { id: 'ementa', rot: 'Do que trata', cls: 'larga' },
        { id: 'desfecho', rot: 'Onde está', v: a => curto(a.desfecho), html: a => `${esc(curto(a.desfecho))}${repete(a) ? '' : `<br><small>${esc(sit(a))}</small>`}` },
        { id: 'primeiro', rot: 'Autoria', cls: 'nw', v: autoria }, { id: 'data', rot: 'Apresentação', cls: 'nw', html: a => data(a.data), ordem: 'desc' }],
      csvColunas: [{ id: 'chave', rot: 'Projeto', v: a => P.rotProp(a.chave) }, { id: 'ementa', rot: 'Ementa' }, { id: 'data', rot: 'Apresentação' }, { id: 'primeiro', rot: 'Autoria', v: autoria }, { id: 'desfecho', rot: 'Onde está', v: a => curto(a.desfecho) }, { id: 'situacao', rot: 'Situação', v: sit }],
    });
  }

  document.addEventListener('DOMContentLoaded', iniciar);
})();
