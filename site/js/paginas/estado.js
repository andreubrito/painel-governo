/* Ficha do estado, na mesma ordem da ficha da cidade (modelo Ficha, 23/12/2026): quem governa, onde fica, como está entre os
   outros estados e o que há em andamento com a União; abaixo, sete abas (?aba=), com o mapa das cidades no centro.
   Emenda paga já está dentro dos repasses: os dois números nunca são somados. */
(function () {
  'use strict';
  const { esc, json, data, lPart } = P;
  const { n, R, Rx, inteiro, pc, part, plural, soma, fx, q, vai } = Q;
  const POSSE = '2027-01-06';   // Emenda Constitucional 111/2021: governador eleito toma posse em 6 de janeiro

  const uf = (P.param('uf', '') || '').toUpperCase();
  P.UFS[uf] ? abrir().catch(e => P.falha(document.getElementById('ficha'), e, 'a ficha deste estado')) : (location.href = '/estados');

  async function abrir() {
    const df = uf === 'DF';
    const [e, ref, nomes, comp, u, em, mapa, br, dica] = await Promise.all([json(`estado/${uf}.json`), json('municipios_ref.json'), json('nomes.json'), json('comparar.json'), json(`uf/${uf}.json`),
      json(`estado_emendas/${uf}.json`).catch(() => ({ linhas: [] })), df ? null : json(`mapa/${uf}.json`).catch(() => null), json('mapa/BR.json').catch(() => null), json('parlamentares_dica.json').catch(() => null)]);
    pagina({ e, ref, nomes, comp, u, mapa, br, dica, df, em: T.emendas(em.linhas, nomes), mun: u.mun.map(x => T.linhaObj(u.campos, x)) });
  }

  // o que o mapa das cidades pode mostrar: [rótulo, valor, formato, explicação]
  const MEDIDAS = ({ ref, comp }) => {
    const c = comp.pres.cands[0], anos = ref.em && ref.em.anos;
    return Object.fromEntries([
      ref.em && ['emendas', ['Emendas por habitante', m => m.em, inteiro, `Emendas dos orçamentos de ${anos[0]} a ${anos[anos.length - 1]} empenhadas na cidade, por habitante`]],
      ref.rep && ['repasses', ['Repasses por habitante', m => m.rep, inteiro, `O que a União repassou à prefeitura e aos fundos municipais em ${ref.rep.ano_cheio}, por habitante`]],
      ref.bf && ['bolsa', ['Bolsa Família', m => m.bf, v => n(v), `Famílias atendidas por mil habitantes, ${T.mesAno(ref.bf.meses[ref.bf.meses.length - 1])}`]],
      comp.pres.turno > 1 && ['voto1', [`Voto em ${c[0]}, 1º turno`, m => m.pres1, v => pc(v), 'Parte dos votos válidos no 1º turno de 2026']],
      ['voto', [`Voto em ${c[0]}${comp.pres.turno > 1 ? ', 2º turno' : ''}`, m => m.pres, v => pc(v), `Parte dos votos válidos no ${comp.pres.turno}º turno de 2026`]],
      ['populacao', ['População', m => m.pop, v => n(v), `Habitantes, IBGE, ${ref.ibge.pop}`]],
      ref.perfil && ['idh', ['IDH', m => m.idh, v => n(v, 3), `IDH municipal de ${ref.perfil.idh[ref.perfil.idh.length - 1]}, o último publicado por cidade`, -3]],
      ref.perfil && ['renda', ['Renda por pessoa', m => m.renda, inteiro, `Rendimento de todos em casa, por mês, dividido pelos moradores: a média, no Censo de ${ref.perfil.censo}`]],
      ref.perfil && ['idade', ['Idade mediana', m => m.idade, v => `${n(v)} anos`, `Metade dos moradores tem menos que essa idade e metade tem mais, no Censo de ${ref.perfil.censo}`]],
    ].filter(Boolean));
  };

  function pagina(d) {
    const { e, ref, comp, u, em, df, mun, br } = d, el = document.getElementById('ficha'), g = e.prog || {}, v = e.v26 || {}, MET = MEDIDAS(d), csvN = uf.toLowerCase();
    const j = ref.rep ? ref.rep.anos.indexOf(ref.rep.ano_cheio) : -1, og = g.mcmv && g.mcmv.ogu, pac = ref.pac && g.pac, pm = pac && pac.municipios || [0, 0], po = pac && pac.outros || [0, 0];
    const vEmp = soma(em, 'emp'), vPago = soma(em, 'pago'), falta = Math.max(0, vEmp - vPago);
    const rT = i => ((e.rep && e.rep.total[i]) || 0) + ((e.rep_mun && e.rep_mun.total[i]) || 0), nomeRep = df ? 'Parte de estado' : 'Governo do estado', nomeMun = df ? 'Parte de município' : 'Prefeituras';
    const noEstado = df ? 'no Distrito Federal' : 'no estado', oEstado = df ? 'o Distrito Federal' : 'o estado';
    document.title = `${e.nome} · ${window.PAINEL.nome}`;

    // ---------- o alto ----------
    const vg = [v.governador2, v.governador1].find(b => b && b.c.some(x => x[4])), eleito = vg && vg.c.find(x => x[4]), turno = vg === v.governador2 ? 2 : 1, hoje = P.hojeISO();
    const venceu = eleito && `no ${turno}º turno de 2026, com ${pc(100 * eleito[2] / vg.total)} dos votos válidos`;
    function governo() {
      const a = (e.autoridades || {}).governo, atual = a && (!a.ate || hoje <= a.ate) ? a : null, mesmo = atual && eleito && P.semAcento(atual.nome) === P.semAcento(eleito[0]);
      const fonteA = atual ? ` <a class="liga" href="${esc(atual.url)}" target="_blank" rel="noopener">${esc(atual.fonte)}</a>, ${data(atual.em)}.` : '';
      let nome, linha, frase, foto = e.foto && `/recortes/fotos/gov/${e.uf}.avif`;
      if (atual) {
        nome = atual.nome; linha = `${esc(atual.cargo)}${atual.partido ? `, ${esc(part(atual.partido))}` : ''}`; if (!mesmo) foto = null;
        frase = `${atual.nota ? esc(atual.nota) + ' ' : ''}${mesmo ? `${/a$/.test(atual.cargo) ? 'Reeleita' : 'Reeleito'} ${venceu}.` : eleito ? `${esc(eleito[0])} (${esc(part(eleito[1]))}) venceu ${venceu}, e toma posse em ${data(POSSE)}.` : ''}${fonteA}`;
      } else if (eleito) {
        nome = eleito[0]; linha = `${hoje >= POSSE ? (df ? 'Governo do Distrito Federal' : 'Governo do estado') : 'Venceu a eleição para o governo'}, ${esc(part(eleito[1]))}`;
        frase = `${hoje >= POSSE ? 'Venceu ' + venceu : P.maiuscula(venceu)}. ${hoje >= POSSE ? `Mandato desde ${data(POSSE)}.` : `Toma posse em ${data(POSSE)}.`}`;
      } else return '';
      return `<div class="quem">${Q.retrato(foto, 'Retrato', nome)}<div><h2>${esc(nome)}</h2><p>${linha}</p><p class="sub">${frase}</p></div></div>`;
    }
    function assembleia() {
      const l = (e.autoridades || {}).assembleia || [], casa = df ? 'Câmara Legislativa' : 'Assembleia Legislativa', a = l.find(x => (!x.desde || x.desde <= hoje) && (!x.ate || hoje <= x.ate)), prox = l.find(x => x.desde > hoje);
      return !a ? Q.preside('', '', null, `Presidente da ${casa}: a confirmar. O nome entra com a fonte, depois da eleição da nova Mesa.`)
        : Q.preside(Q.av('', a.nome), esc(a.nome), a.partido, `Presidente da ${casa}.${prox ? ` ${esc(prox.nome)} (${esc(part(prox.partido))}) assume em ${data(prox.desde)}.` : ''} <a href="${esc(a.url)}" target="_blank" rel="noopener">${esc(a.fonte)}</a>, ${data(a.em)}`);
    }
    // o estado entre os outros: os números básicos em faixa e as quatro réguas; cada um abre a comparação grande
    const med = K.medidas(ref, 1, comp), anosEm = ref.em && ref.em.anos, votou = (t, x) => ((comp.pres || {}).turnos || {})[t] ? comp.pres.turnos[t].uf[x] : null, E = comp.estados.map(x => { const o = T.linhaObj(comp.campos_estados, x); return Object.assign(o, { id: o.uf, sigla: o.uf, url: '/estado?uf=' + o.uf, pres: comp.pres && votou(comp.pres.turno, o.uf), pres1: votou(1, o.uf) }); }), eu = E.find(x => x.id === uf) || {};
    const lugar = k => { const l = E.filter(x => x[k] != null); return `${l.filter(x => x[k] > eu[k]).length + 1}º de ${l.length}`; };
    const regua = k => {
      const M = med[k], vs = M && E.filter(x => x.id !== uf && x[k] != null).map(x => [x.nome, x[k]]);
      if (!M || eu[k] == null || !vs.length) return null;
      const t = `${lugar(k)}. No meio, ${M.f(Q.mediana(vs.map(x => x[1]).concat(eu[k])))}`;
      return [M.t, M.f(eu[k]), Q.regua(vs, [e.nome, eu[k]], M.f, `${M.t}: ${M.f(eu[k])}. ${t}`), t, k];
    };
    const vezes = t => { const k = +t === comp.pres.turno ? 'pres' : 'pres' + t, r = regua(k); return r && [`${t}º turno`, ...r.slice(1)]; };
    const regs = `<h3 class="regs__t">Entre os estados</h3>${Q.regs(['rep', 'em', 'bf', 'pib'].map(regua).filter(Boolean), 'Cada ponto é um estado ou o Distrito Federal. O risco marca o do meio. Os repasses somam o governo do estado e as prefeituras. Clique em um dos quadros para ver maior, com as siglas.')}`;
    const p = ref.perfil, fato = (k, rot, v, sub) => eu[k] == null ? null : [k, rot, v(), sub ? sub() : lugar(k)];
    const fatos = K.fatos([fato('pop', `População, ${ref.ibge.pop}`, () => n(e.pop)), p && fato('idh', `IDH, ${p.idh_uf[p.idh_uf.length - 1]}`, () => n(eu.idh, 3), () => `${K.faixaIdh(eu.idh)}, ${lugar('idh')}`), p && fato('idade', `Idade mediana, ${p.censo}`, () => `${n(eu.idade)} anos`, () => `${n(p.br.n[0])} no Brasil, ${lugar('idade')}`),
      p && fato('renda', `Renda por pessoa, ${p.censo}`, () => inteiro(eu.renda), () => `por mês, ${lugar('renda')}`), fato('area', 'Área', () => med.area.f(eu.area)), fato('dens', 'Habitantes por km²', () => med.dens.f(eu.dens))]);
    // o mapa do estado: a capital, as maiores cidades e os vizinhos, com a sigla
    const popUf = Object.fromEntries(comp.estados.map(x => [x[0], x[2]])), capital = (comp.capitais.find(x => T.UF_DO_CODIGO[x[0].slice(0, 2)] === uf) || [])[0];
    const mapa = extra => C.figura({ s: e.mapa, tipo: 's', eu: uf, nome: e.nome, alt: `Mapa ${P.deUf(uf)} e dos estados em volta`, siglas: (e.mapa || {}).div, minhas: id => id === capital ? 2 : T.UF_DO_CODIGO[id.slice(0, 2)] === uf ? 1 : 0,
      lugar: x => ({ url: '/estado?uf=' + x, nome: P.UFS[x], dica: `<b>${esc(P.UFS[x])}</b><br>${n(popUf[x])} habitantes` }), ...extra });
    const nMun = uf === 'PE' ? `${n(e.n_municipios - 1)} municípios e Fernando de Noronha` : plural(e.n_municipios, 'município', 'municípios');
    const caminho = br && (br.uf.find(x => x[0] === uf) || [])[1];
    el.className = 'fch';
    el.innerHTML = `<section class="cabf"><div class="trilha"><a href="/estados">Estados</a><a href="/estados?regiao=${encodeURIComponent(e.regiao)}">${esc(e.regiao)}</a></div><span id="acoes"></span>
      <h1 class="cabf__nome">${P.bandeira(uf)}${esc(e.nome)}</h1><p class="cabf__sub">${df ? 'Não se divide em municípios: <a class="liga" href="/municipio?id=5300108">ver a página de Brasília</a>' : `${P.maiuscula(nMun)}. Capital: ${Q.lMun(capital, (comp.capitais.find(x => x[0] === capital) || [])[1])}`}.</p>${fatos}
      <div class="abre"><div>${governo()}${assembleia()}
        ${mapa({ amplia: esc(e.nome), encarte: br && Q.encarte({ w: br.w, h: br.h, d: br.uf.map(x => x[1]).join('') }, df ? caminho.match(/-?[\d.]+/g).slice(0, 2) : caminho, 'No Brasil', 62) })}</div>
      <div>${regs}${Q.aberto([falta > 0 && ['emendas', R(falta), `em emendas empenhadas para ${oEstado} e ainda não pagas`], og && og.vigentes > 0 && ['programas', n(og.vigentes), 'moradias do Minha Casa, Minha Vida por entregar'], pac && ['programas', n(pm[0] + po[0]), `propostas no Novo PAC, ${R(pm[1] + po[1])}`]].filter(Boolean))}</div></div></section>`;
    P.acoes('estado', uf, e.nome);
    C.liga(el); K.liga(el, { ref, comp, estado: 1, nome: e.nome, grupos: { '': { l: E, eu: uf, nome: 'estados', um: 'º', nota: 'O Distrito Federal entra como estado.' } }, csv: `comparacao_${csvN}` });

    // ---------- mapa das cidades ----------
    const L = Object.fromEntries(mun.map(m => [m.id, m])), st = { k: MET[P.param('mapa')] ? P.param('mapa') : Object.keys(MET)[0], p: P.param('partido', ''), q: P.param('q', '') };
    const redondo = (x, c, casas = 0) => { const p = 10 ** Math.max(casas, Math.floor(Math.log10(x)) - c); return +(Math.round(x / p) * p).toFixed(6); };
    // cinco faixas com o mesmo número de cidades, em valores redondos (com um algarismo a mais quando dois limites ficariam iguais)
    const faixas = k => { const s = mun.map(MET[k][1]).filter(x => x > 0).sort((a, b) => a - b), f = c => [1, 2, 3, 4].map(i => redondo(s[Math.floor(i * s.length / 5)] || 1, c, MET[k][4])); return new Set(f(1)).size === 4 ? f(1) : f(2); };
    const tom = (f, x) => x > 0 ? f.filter(y => x >= y).length : 'x';
    function mapaCidades(k, p) {
      if (!d.mapa) return '<p class="sub">O mapa não está disponível nesta atualização.</p>';
      const f = faixas(k), M = MET[k];
      return `<svg class="mv${p ? ' so' : ''}" viewBox="0 0 ${d.mapa.w} ${d.mapa.h}" role="group" aria-label="Mapa ${P.deUf(uf)} por município: ${esc(M[0])}">${d.mapa.m.map(([id, dd]) => { const m = L[id]; if (!m) return ''; const x = M[1](m); return `<a href="/municipio?id=${id}" tabindex="-1" aria-label="${esc(m.nome)}"><path class="v${tom(f, x)}${p && m.part === p ? ' sim' : ''}" d="${dd}" data-d="${esc(`<b>${esc(m.nome)}</b><br>${T.governa(m)}<br>${k === 'populacao' ? '' : `${esc(M[0])}: ${x > 0 ? M[2](x) + (k === 'bolsa' ? ' famílias por mil habitantes' : '') : 'sem registro'}<br>`}${n(m.pop)} habitantes`)}"/></a>`; }).join('')}</svg>`;
    }
    const legenda = k => { const f = faixas(k), t = MET[k][2]; return `<div class="leg2">${[`até ${t(f[0])}`, ...f.slice(0, 3).map((x, i) => `${t(x)} a ${t(f[i + 1])}`), `${t(f[3])} ou mais`].map((x, i) => `<span><i style="background:var(--mapa-${i + 1})"></i>${x}</span>`).join('')}</div>${d.mapa && d.mapa.ampliada ? '<p class="fonte">Fernando de Noronha aparece ampliada e fora de escala.</p>' : ''}`; };
    const pp = Q.porPartido(mun.map(m => m.part));
    const prefeitos = (k, bot) => { const r = pp.slice(k), mx = (pp[0] || [0, 1])[1]; return `<ol class="bh">${pp.slice(0, k).map(x => { const t = `<span>${esc(part(x[0]))}</span><span>${n(x[1])}</span>${Q.trilho(x[1], mx)}`; return `<li>${bot ? `<button type="button" class="pp" data-part="${esc(x[0])}" aria-pressed="${st.p === x[0]}">${t}</button>` : t}</li>`; }).join('')}</ol>${r.length ? `<p class="sub" style="margin-top:8px">${r.length === 1 ? `${esc(part(r[0][0]))} tem ${n(r[0][1])}.` : `Outros ${r.length} partidos somam ${n(soma(r, 1))}.`}</p>` : ''}`; };
    function tabelaCidades() {
      const M = MET[st.k], b = P.semAcento(st.q), l = mun.filter(m => (!st.p || m.part === st.p) && (!b || P.semAcento(m.nome).includes(b) || (m.pref && P.semAcento(m.pref).includes(b)))).sort((x, y) => (M[1](y) || 0) - (M[1](x) || 0) || y.pop - x.pop), mx = Math.max(...mun.map(m => M[1](m) || 0), 1), so = st.k === 'populacao';
      if (!l.length) return '<p class="sub" style="padding:18px 0">Nenhuma cidade ou prefeito com esse nome. Tente só uma parte dele.</p>';
      return Q.abre(l.length, 12, k => Q.tq([['Cidade'], ...(so ? [] : [['Habitantes', 1]]), [esc(M[0]), 1]], l.slice(0, k).map(m => [`${Q.lMun(m.id, m.nome)}<span class="sub">${T.governa(m)}</span>`, ...(so ? [] : [n(m.pop)]), M[1](m) > 0 ? `${M[2](M[1](m))}${Q.trilho(M[1](m), mx)}` : '<span class="nada">Sem registro</span>']), 'tm'), { rotulo: `Mostrar as ${n(l.length)} cidades`, passo: l.length > 200 ? 200 : 0,
        pe: Q.csv(`cidades_${csvN}`, [['Código IBGE', m => m.id], ['Cidade', m => m.nome], ['Prefeito em exercício', m => m.pref || ''], ['Partido', m => m.part || ''], ['Habitantes', m => m.pop], ...Object.entries(MET).filter(([k]) => k !== 'populacao').map(([k, x]) => [x[0], m => x[1](m) == null ? '' : String(x[1](m)).replace('.', ',')]), ['PIB por habitante', m => m.pib == null ? '' : m.pib]], l) });
    }
    const pintaMapa = () => { document.getElementById('mapaE').innerHTML = `<p class="sub">${MET[st.k][3]}.${st.p ? ` Em destaque, as cidades com prefeito ${esc(Q.doPart(st.p))}. <button type="button" class="lim" data-part="${esc(st.p)}">Mostrar todas</button>` : ''}</p>${mapaCidades(st.k, st.p)}${legenda(st.k)}`; };
    const url = () => P.params({ mapa: st.k === Object.keys(MET)[0] ? '' : st.k, partido: st.p, q: st.q });

    // ---------- peças que se repetem ----------
    const meses = h => T.meses(ref.rep.meses.map((_, i) => { const s = r => r && r.meses[i] ? r.meses[i][0] + r.meses[i][1] : 0; return [s(e.rep), s(e.rep_mun)]; }), ref, h, df ? ['como estado', 'como município'] : ['para o governo do estado', 'para as prefeituras'], [['', nomeRep], ['l', nomeMun]]);
    const frRep = j >= 0 && rT(j) > 0 ? [`A União repassou <b>${Rx(rT(j))}</b> em ${ref.rep.anos[j]}${Q.variou(rT(j), rT(j - 1), ref.rep.anos[j - 1])}`, `<b>${Rx(rT(j))}</b> em ${ref.rep.anos[j]}${Q.variou(rT(j), rT(j - 1), ref.rep.anos[j - 1])}`] : null;
    const DEST = { m: df ? 'Governo do Distrito Federal, como município' : 'Prefeituras e fundos municipais', e: df ? 'Governo do Distrito Federal, como estado' : 'Governo do estado', o: 'Entidades sem fins lucrativos', f: 'Executado pelo próprio governo federal' };
    const eleitos = c => ({ ...e[c], l: e[c].l.filter(([i]) => u.cand[i][3] === 1) });
    const fed = e.fed && eleitos('fed'), est = e.est && eleitos('est'), nEst = df ? 'Deputados distritais' : 'Deputados estaduais';
    const lugares = t => [[e.nome, T.pcPres(v, comp, t), 1], ['Brasil', comp.pres.turnos[t].br]], temPres = comp.pres && T.turnos(v, 'presidente').length > 0, temGov = T.turnos(v, 'governador').length > 0, titPres = temPres ? `Votos em ${T.nomePres(comp)} para presidente` : '';
    const urnas = (cargo, k, arq) => T.porTurno(v, cargo, t => Q.urna(v[cargo + t], k, cargo === 'governador') + (arq ? `<div class="pe">${T.csvUrna(v[cargo + t], `${arq}_${t}o_turno_${csvN}`)}</div>` : ''));
    const popDe = Object.fromEntries(mun.map(m => [m.id, m.pop])), forma = d.mapa ? d.mapa.h / d.mapa.w : 1, largo = forma < .56, alto = forma > .8;
    // as emendas do estado por tipo de autor: em estado largo, ocupa o espaço embaixo do mapa; em estado alto, o espaço embaixo da lista
    const TIPOS = { d: 'Deputados', s: 'Senadores', b: 'Bancada estadual', c: 'Comissões', r: 'Relator-geral' }, porAutor = () => Q.bh(Object.keys(TIPOS).map(k => { const l = em.filter(x => x.tipo === k), v = soma(l, 'emp'); return [`${TIPOS[k]}<span class="nada">, ${plural(l.length, 'emenda', 'emendas')}</span>`, R(v, 1), v, soma(l, 'pago')]; }).filter(x => x[2] > 0));
    const quem = { p: ref.perfil && e.perfil, ref, nome: e.nome, col: e.nome.length <= 12 ? e.nome : uf, uf, estado: 1, acima: [['Brasil', 'Brasil', ref.perfil && ref.perfil.br]], med: df ? null : u.medianas, csv: csvN, pib: [[e.nome, eu.pib], ['Brasil', ref.ibge.pib_hab], ...[E.slice().sort((a, b) => b.pib - a.pib)[0], E.slice().sort((a, b) => a.pib - b.pib)[0]].filter(x => x && x.id !== uf && x.pib).map((x, i) => [`${x.nome}, o ${i ? 'menor' : 'maior'}`, x.pib])].filter(x => x[1] > 0) }, temPerfil = H.tem(quem);
    const anos4 = ref.em ? T.porAno(em, anosEm) : [];
    // onde o candidato teve mais e menos votos no turno decisivo
    const extremos = () => { const l = mun.filter(m => m.pres != null).sort((a, b) => b.pres - a.pres); return l.length < 12 ? '' : [['Onde teve mais votos', l.slice(0, 5)], ['Onde teve menos', l.slice(-5).reverse()]].map(([t, x]) => `<div class="ext"><h3>${t}${comp.pres.turno > 1 ? ' no 2º turno' : ''}</h3>${Q.bh(x.map(m => [Q.lMun(m.id, m.nome), pc(m.pres), m.pres, null]), 100)}</div>`).join(''); };

    // ---------- abas ----------
    const CORPO = {
      '': () => (df || !ref.em || !d.mapa ? '' : fx(q('g', 'Quanto cada cidade recebeu em emendas', `Por habitante, de ${anosEm[0]} a ${anosEm[anosEm.length - 1]}. Clique em uma cidade para abrir a ficha.`, mapaCidades('emendas') + legenda('emendas') + (largo ? `<h3>Quem mandou para ${oEstado}</h3>${porAutor()}` : '') + vai('municipios', `Ver as ${n(mun.length)} cidades`)),
          q('p', 'As 15 cidades que mais receberam', `Emendas de ${anosEm[0]} a ${anosEm[anosEm.length - 1]}`, T.cidadesMais({ t: (e.em_cidades || {})['*'] || [], h: (e.em_hab || {})['*'], s: (e.em_soma || {})['*'] }, popDe) + Q.leg2(Q.EMP_PAGO) + (alto ? `<h3>Quem mandou para ${oEstado}</h3>${porAutor()}` : ''))))
        + (!ref.em || !em.length ? '' : fx(q('g', falta > 0 ? `Falta pagar <b>${Rx(falta)}</b> em emendas já empenhadas para ${oEstado}` : `Emendas para ${oEstado}`, 'O valor é o que falta. A barra mostra o empenhado e, em tom escuro, o que já foi pago.', Q.bh((e.em_destino || []).map(x => [DEST[x[0]], R(Math.max(0, x[1] - x[2])), x[1], x[2]])) + vai('emendas', `Ver as ${n(em.length)} emendas`)),
          q('p', 'Emendas por ano', `${R(vEmp)} empenhados, ${R(vPago)} pagos`, `${Q.cols(anos4, 190, { topo: x => n(x / 1e6, 0), alt: `Emendas empenhadas por ano: ${anos4.map(x => `20${x[0].slice(1)}, ${R(x[1])}`).join('; ')}` })}${Q.leg2([['l', 'Empenhado, em R$ milhões'], ['', 'Já pago']])}<p class="fonte">Portal da Transparência (CGU), até ${data(ref.em.ate)}. Não desconta empenho anulado.</p>`)))
        + fx(df ? '' : q('t', 'Prefeitos por partido', `Quem está no cargo em ${n(soma(pp, 1))} cidades`, prefeitos(7) + vai('municipios', 'Ver no mapa')), fed ? q('t', 'Deputados federais', `Mais votados ${noEstado} em 2026`, T.deputados(fed, u, 5, { eleitos: 1 }) + vai('politica', `Ver os ${fed.l.length} eleitos`)) : '', est ? q('t', nEst, `Mais votados ${noEstado} em 2026`, T.deputados(est, u, 5, { eleitos: 1 }) + vai('politica', `Ver os ${est.l.length} eleitos`)) : '')
        + (frRep ? fx(q('g', frRep[0], df ? 'Pagamentos por mês ao governo do Distrito Federal' : 'Pagamentos por mês ao governo do estado e às prefeituras', meses(300) + vai('repasses', 'Ver os repasses')), q('p', `De onde veio, em ${ref.rep.anos[j]}`, '', `${e.rep ? `<h3 style="margin-top:14px">${nomeRep}, ${R(e.rep.total[j])}</h3>${T.deOnde(e.rep, ref, j, 3)}` : ''}${e.rep_mun ? `<h3>${nomeMun}, ${R(e.rep_mun.total[j])}</h3>${T.deOnde(e.rep_mun, ref, j, 3)}` : ''}`)) : '')
        + fx(temPres ? q('t', titPres, 'Votos válidos, 2026', T.presidente(v, comp, lugares)) : '', temGov ? q('t', 'Governador', `Votos válidos, 2026${T.notaTurno(v, 'governador')}`, urnas('governador', 3)) : '', v.senador ? q('t', 'Senador', 'Votos válidos, 2026. Duas vagas.', Q.urna(v.senador, 4, 1)) : '')
        + fx(ref.bf && g.bf ? q('t', 'Bolsa Família', `Famílias em ${T.mesAno(ref.bf.meses[ref.bf.meses.length - 1])}`, `<span class="num">${n(g.bf.familias)}</span><p class="sub">${pc(100 * g.bf.pessoas / e.pop, 0)} da população vive em família atendida.</p>`) : '', ref.mcmv && og ? q('t', 'Moradias por entregar', `Minha Casa, Minha Vida, ${n(og.uh)} contratadas`, `<span class="num">${n(og.vigentes)}</span><p class="sub">${n(og.entregues)} já foram entregues.</p>`) : '', pac ? q('t', 'Novo PAC', `${n(pm[0] + po[0])} propostas selecionadas`, `<span class="num">${R(pm[1] + po[1])}</span>`) : ref.mm && g.mm ? q('t', 'Mais Médicos', 'Médicos em atividade', `<span class="num">${n(Object.values(g.mm).reduce((a, x) => a + x[1], 0))}</span><p class="sub">De ${n(Object.values(g.mm).reduce((a, x) => a + x[0], 0))} vagas ativas.</p>`) : '')
        + H.resumo(quem, vai('perfil', 'Ver o perfil'))
        + `<div class="pe">${vai('programas', 'Ver os programas')}</div>${T.fontes(ref, ['municipios', ['perfil', 'IBGE', 'Atlas do Desenvolvimento Humano', 'Inep'], 'eleicoes', 'transferencias', 'empenhos', 'novo_pac', 'mcmv', 'bolsa_familia', 'mais_medicos', 'mapas'])}`,
      municipios: () => fx(q('i', 'As cidades no mapa', '', `<div class="ord" role="group" aria-label="O que o mapa mostra">${Object.keys(MET).map(k => `<button type="button" data-med="${k}" aria-pressed="${st.k === k}">${esc(MET[k][0])}</button>`).join('')}</div><div id="mapaE"></div>`))
        + fx(q('g', 'Cidade por cidade', 'Na ordem do que o mapa mostra', `<label class="fil">${Q.LUPA}<input id="qCidade" type="search" placeholder="Filtrar por cidade ou prefeito" value="${esc(st.q)}" autocomplete="off" aria-label="Filtrar por cidade ou prefeito"></label><div id="tCidades"></div>`),
          q('p', 'Prefeitos por partido', 'Clique em um partido para ver só as cidades dele', `<div id="ppE"></div><p class="fonte">Prefeito em exercício, conferido pelo painel. Cidade a confirmar não entra na conta. <a href="/sobre#prefeitos">Como é feito</a></p>`))
        + T.fontes(ref, ['municipios', 'transferencias', 'empenhos', 'bolsa_familia', 'eleicoes', 'mapas']),
      perfil: () => H.aba(quem),
      emendas: () => ref.em ? T.abaEmendas({ l: em, ref, estado: 1 }) : '',
      repasses: () => !frRep ? '' : fx(q('i', frRep[1], df ? 'Pagamentos da União por mês ao governo do Distrito Federal' : 'Pagamentos da União por mês ao governo do estado e às prefeituras', `${meses(240)}<p class="fonte">Portal da Transparência (CGU). Sem correção pela inflação. ${T.incompletos(ref)}${T.negativo(j, e.rep, e.rep_mun)} As emendas já pagas estão dentro destes valores. O Bolsa Família vai direto às famílias e não está aqui.${df ? ' O governo distrital recebe como estado e como município. O Fundo Constitucional do Distrito Federal, que custeia segurança, saúde e educação, não aparece neste arquivo como repasse ao governo distrital.' : ''} <a href="/sobre#municipios">Método</a></p>`))
        + (df || !e.rep_cidades ? fx(T.quadroAno(ref, 'i', e.rep, e.rep_mun)) : fx(d.mapa ? q('g', 'Quanto cada cidade recebeu da União', `Repasses de ${ref.rep.anos[j]}, por habitante. Clique em uma cidade para abrir a ficha.`, mapaCidades('repasses') + legenda('repasses') + (largo ? H.contasDasCidades(quem) : '')) : '', q('p', 'As 15 cidades que mais receberam', `Repasses de ${ref.rep.anos[j]} às prefeituras`, T.cidadesMais({ t: e.rep_cidades, h: e.rep_hab, s: e.rep_soma }, popDe)))
          + (largo ? fx(T.quadroAno(ref, 'i', e.rep, e.rep_mun)) : fx(H.contasDasCidades(quem, 'g'), T.quadroAno(ref, 'p', e.rep, e.rep_mun))))
        + [['rep', nomeRep, 'governo'], ['rep_mun', nomeMun, 'prefeituras']].filter(x => e[x[0]]).map(([k, t, a]) => fx(q('', `${t}, ${R(e[k].total[j])}`, `Colunas de ${ref.rep.anos[0]} a ${ref.rep.anos[ref.rep.anos.length - 1]}; a escura é ${ref.rep.anos[j]}`, T.porTipo(e[k], ref, j, `${csvN}_${a}`)), q('', 'Maiores programas', t, T.porAcao(e[k], ref, j, `${csvN}_${a}`, d.nomes)))).join('')
        + T.fontes(ref, ['transferencias', ['perfil', 'Tesouro Nacional (Siconfi)']]),
      politica: () => {
        const cad = est ? Q.porPartido(est.l.map(([i]) => u.cand[i][1])) : [];
        const urna = () => fx(temPres ? q('t', 'Presidente', 'Votos válidos, 2026', urnas('presidente', 5, 'presidente')) : '', temGov ? q('t', 'Governador', `Votos válidos, 2026${T.notaTurno(v, 'governador')}`, urnas('governador', 5, 'governador')) : '', v.senador ? q('t', 'Senador', 'Votos válidos, 2026. Duas vagas.', Q.urna(v.senador, 5, 1) + `<div class="pe">${T.csvUrna(v.senador, `senador_${csvN}`)}</div>`) : '');
        const regV = temPres ? Q.regs(Object.keys(comp.pres.turnos).map(vezes).filter(Boolean), 'Cada ponto é um estado ou o Distrito Federal. O risco marca o do meio. Clique em um dos quadros para ver maior, com as siglas.') : '';
        const dois = temPres ? T.doisTurnos(comp, lugares) : '';
        return `<div id="eleicoes">${!temPres ? '' : df || !d.mapa ? '' : fx(q('g', `Votos em ${T.nomePres(comp)}, cidade por cidade`, 'Parte dos votos válidos para presidente, 2026. Clique em uma cidade para abrir a ficha.', T.porTurno(v, 'presidente', t => { const k = t === '1' && MET.voto1 ? 'voto1' : 'voto'; return mapaCidades(k) + legenda(k); }) + (largo ? `<div class="lado">${extremos()}</div>` : '')), q('p', `Votos em ${T.nomePres(comp)}, do 1º ao 2º turno`, 'Parte dos votos válidos para presidente, 2026', dois + (largo ? `<h3>Entre os estados</h3>${regV}` : extremos())))}${urna()}${temPres && !largo ? fx(df ? q('', `Votos em ${T.nomePres(comp)}, do 1º ao 2º turno`, 'Parte dos votos válidos para presidente, 2026', dois) : '', q(df ? '' : 'i', `Votos em ${T.nomePres(comp)}, entre os estados`, 'Parte dos votos válidos para presidente, 2026', regV)) : ''}</div>`
          + fx(fed ? q('t', 'Deputados federais', `${fed.l.length} eleitos em 2026, do mais votado ao menos votado`, T.deputados(fed, u, 10, { eleitos: 1, csv: `deputados_federais_eleitos_${csvN}` })) : '', est ? q('t', nEst, `${est.l.length} eleitos em 2026, do mais votado ao menos votado`, T.deputados(est, u, 10, { eleitos: 1, csv: `deputados_estaduais_eleitos_${csvN}` })) : '', cad.length ? q('t', df ? 'Câmara Legislativa' : 'Assembleia Legislativa', `${est.l.length} cadeiras eleitas em 2026, com posse em 2027`, Q.cadeiras(cad) + Q.tabPartidos(cad, 9)) : '')
          + bancada(d) + T.fontes(ref, ['eleicoes', 'empenhos']);
      },
      programas: () => programas(d, { pm, po, pac }),
    };
    const semMun = { '': 'Resumo', ...(df ? {} : { municipios: 'Municípios' }), ...(temPerfil ? { perfil: 'Perfil' } : {}) };
    P.abasDaFicha(el, {
      abas: { ...semMun, emendas: 'Emendas', repasses: 'Repasses', politica: 'Política', programas: 'Programas' }, corpo: k => CORPO[k](),
      notas: { '': 'O principal', municipios: `Mapa e ${n(mun.length)} cidades`, perfil: 'Idade, renda, escola', emendas: `${R(vEmp)} desde ${ref.em ? anosEm[0] : ''}`, repasses: frRep ? `${R(rT(j))} em ${ref.rep.anos[j]}` : '', politica: 'Votos e bancada', programas: 'Bolsa Família, casas' },
      depois: k => {
        if (k === 'emendas') T.ligaEmendas({ l: em, ref, csv: csvN, estado: 1, cidades: e.em_cidades, hab: e.em_hab, soma: e.em_soma, popDe, nomeDe: Object.fromEntries(mun.map(m => [m.id, m.nome])) });
        if (k === 'municipios') { pintaMapa(); document.getElementById('tCidades').innerHTML = tabelaCidades(); document.getElementById('ppE').innerHTML = prefeitos(12, 1); }
      },
      onde: { perfil: 'perfil', emendas: 'emendas', repasses: 'repasses', bancada: 'politica', eleicoes: 'politica', programas: 'programas', ...(df ? {} : { municipios: 'municipios' }) },
      padrao: P.param('aba') === 'dinheiro' ? 'emendas' : '',
    });
    el.addEventListener('click', ev => {
      const m = ev.target.closest('[data-med]'), p = ev.target.closest('[data-part]');
      if (m) { st.k = m.dataset.med; el.querySelectorAll('[data-med]').forEach(b => b.setAttribute('aria-pressed', b === m)); }
      else if (p) { st.p = st.p === p.dataset.part ? '' : p.dataset.part; document.getElementById('ppE').innerHTML = prefeitos(12, 1); }
      else return;
      url(); pintaMapa(); document.getElementById('tCidades').innerHTML = tabelaCidades();
    });
    el.addEventListener('input', ev => { if (ev.target.id === 'qCidade') { st.q = ev.target.value.trim(); url(); document.getElementById('tCidades').innerHTML = tabelaCidades(); } });
    P.irParaAncora();
  }

  // quem representa o estado hoje: quanto votou com o governo e quanto mandou em emendas, lado a lado, sem índice
  function bancada({ e, ref, u, dica, em }) {
    const cam = dica ? Object.fromEntries(dica.campos.map((c, i) => [c, i])) : {}, gov = id => { const x = dica && dica.itens[id]; return x ? x[cam.governismo] : null; };
    const l = (u.banc || []).map(b => ({ id: b[0], nome: b[1], p: b[2], casa: b[3], g: gov(b[0]), e: b[5] || 0 })).sort((a, b) => (b.casa === 'senado') - (a.casa === 'senado') || (b.g == null ? -1 : b.g) - (a.g == null ? -1 : a.g));
    if (!l.length) return '';
    const dep = Q.porPartido(l.filter(x => x.casa === 'camara').map(x => x.p)), nDep = soma(dep, 1), nSen = l.length - nDep, anos = ref.em && ref.em.anos;
    const corpo = k => Q.tq([['Parlamentar'], ['Votou com o governo', 1], ['Emendas ao estado', 1]], l.slice(0, k).map(x => [`<span class="pes">${Q.av(Q.fotoPar(x.id), x.nome)}<span>${Q.lPar(x.id, x.nome)}<span class="sub">${x.casa === 'senado' ? 'Senado' : 'Câmara'}, ${esc(part(x.p))}</span></span></span>`, x.g == null ? '<span class="nada">Sem registro</span>' : `${pc(x.g)}${Q.trilho(x.g, 100)}`, x.e ? R(x.e) : '<span class="nada">Nenhuma</span>']), 'tb mud');
    return `<div id="bancada">${fx(q('g', 'Bancada federal em exercício', `Quanto votou com a orientação do governo${anos ? ` e quanto mandou em emendas de ${anos[0]} a ${anos[anos.length - 1]}` : ''}`, Q.abre(l.length, 12, corpo, { rotulo: `Mostrar os ${l.length}`, pe: Q.csv(`bancada_${e.uf.toLowerCase()}`, [['Parlamentar', x => x.nome], ['Partido', x => x.p], ['Casa', x => x.casa === 'senado' ? 'Senado' : 'Câmara'], ['% de voto com o governo', x => x.g == null ? '' : String(x.g).replace('.', ',')], ['Emendas empenhadas ao estado', T.csvVal('e')]], l) }) + (ref.fonte_bancada ? P.fonte(ref.fonte_bancada) : '')),
      q('p', 'Deputados por partido', `${n(nDep)} deputados e ${plural(nSen, 'senador', 'senadores')} em exercício`, Q.cadeiras(dep) + Q.tabPartidos(dep, 9)))}</div>`;
  }

  function programas({ e, ref, mun, df }, { pm, po, pac }) {
    const g = e.prog || {}, bf = ref.bf && g.bf, og = g.mcmv && g.mcmv.ogu, fg = (g.mcmv || {}).fgts || [], mm = ref.mm && g.mm;
    const outras = og ? Math.max(0, og.uh - og.entregues - og.vigentes) : 0, tab = bf && Q.tq([['Bolsa Família e Cadastro Único'], ['', 1]], [['Famílias atendidas', n(bf.familias)], ['Pessoas nas famílias', n(bf.pessoas)], ['Parte da população', pc(100 * bf.pessoas / e.pop, 0)], ['Média por família', inteiro(bf.valor / bf.familias)], bf.cadunico && ['Famílias no Cadastro Único', n(bf.cadunico)]].filter(Boolean)) + '<p class="fonte">Ministério do Desenvolvimento e Assistência Social.</p>', mes = ref.bf && T.mesAno(ref.bf.meses[ref.bf.meses.length - 1]);
    const ONDE = { MUNICIPAL: df ? 'No governo do Distrito Federal' : 'Nas prefeituras', ESTADUAL: 'No governo do estado', DSEI: 'Na saúde indígena' };
    return (bf ? fx(df ? q('p', `<b>${Rx(bf.valor)}</b> no Bolsa Família em ${mes}`, '', tab) : q('g', `<b>${Rx(bf.valor)}</b> por mês no Bolsa Família`, 'Cidades com mais famílias atendidas por mil habitantes', Q.bh(mun.filter(m => m.bf).sort((a, b) => b.bf - a.bf).slice(0, 8).map(m => [Q.lMun(m.id, m.nome), n(m.bf), m.bf, null]))), df ? '' : q('p', `Em ${mes}`, '', tab)) : '')
      + (ref.mcmv && og ? fx(q(fg.length ? 'g' : 'i', `Minha Casa, Minha Vida: <b>${n(og.entregues)} de ${n(og.uh)}</b> moradias entregues`, 'Com recursos do orçamento', `${Q.bh([['Entregues', n(og.entregues), og.entregues, null], ['Por entregar', n(og.vigentes), og.vigentes, null, 'e'], ...(outras ? [['Outras situações', n(outras), outras, null, 'n']] : [])], og.uh)}<p class="fonte">${R(og.contratado)} contratados e ${R(og.desembolsado)} já desembolsados em ${plural(og.n, 'empreendimento', 'empreendimentos')}. Ministério das Cidades, até ${data(ref.mcmv.ogu)}.</p>`), fg.length ? q('p', 'Financiadas pelo FGTS', 'Moradias por ano', T.fgts(fg, ref, e.uf.toLowerCase())) : '') : '')
      + fx(pac ? q('g', `Novo PAC: <b>${n(pm[0] + po[0])} propostas</b> selecionadas`, 'Valor da proposta, não do que já foi pago', Q.bh([[`Das prefeituras <span class="nada">${plural(pm[0], 'proposta', 'propostas')}</span>`, R(pm[1]), pm[1], null], [`Do estado e de outros <span class="nada">${plural(po[0], 'proposta', 'propostas')}</span>`, R(po[1]), po[1], null]]) + '<p class="fonte">Transferegov.</p>') : '',
        mm ? q(pac ? 'p' : 'i', 'Mais Médicos', 'Médicos em atividade', `<span class="num">${n(Object.values(mm).reduce((a, x) => a + x[1], 0))}</span>${Q.bh(['MUNICIPAL', 'DSEI', 'ESTADUAL'].filter(k => mm[k] && mm[k][0]).map(k => [ONDE[k], `${n(mm[k][1])} de ${n(mm[k][0])}`, mm[k][0], mm[k][1]]))}<p class="fonte">Em atividade e vagas. Ministério da Saúde, ${data(ref.mm.em)}.</p>`) : '')
      + T.fontes(ref, ['bolsa_familia', 'mcmv', 'novo_pac', 'mais_medicos']);
  }
})();
