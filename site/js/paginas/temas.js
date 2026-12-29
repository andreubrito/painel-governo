/* Voto com o governo por tema (window.TM): as contas e os desenhos da aba Por tema, em Votações, e dos quadros das fichas do partido e
   do parlamentar. Os números vêm prontos, por Casa, tema e ano, de temas.json (recortes/temas.py); aqui só se somam os anos pedidos.
   O nome do tema leva à lista das votações dele, com os mesmos filtros: a contagem da lista é a mesma da tabela. */
window.TM = (function () {
  'use strict';
  const { esc, json, lPart } = P, { n, pc, plural, part, fx, q } = Q;
  const TODAS = '0', SEM = '-1';
  const CURTO = { REPUBLICANOS: 'Repub.', SOLIDARIEDADE: 'Solidar.' };   // o cabeçalho da tabela tem coluna estreita
  const MIN_VOTOS = { camara: 50, senado: 10 };                          // o mesmo mínimo de votos do gráfico por partido da lista
  const DA = { camara: 'da Câmara', senado: 'do Senado' };
  const coluna = s => CURTO[s] || P.maiuscula(part(s));
  const taxa = (al, t) => t ? 100 * al / t : null;

  // v = votações, r = as que têm resultado, g = as que saíram como o Governo orientou, al e t = votos com o governo e no total, p = por partido
  function soma(anos, ano) {
    const o = { v: 0, r: 0, g: 0, al: 0, t: 0, p: {} };
    Object.entries(anos || {}).filter(([a]) => !ano || a === ano).forEach(([, [v, r, g, ps]]) => {
      o.v += v; o.r += r; o.g += g;
      Object.entries(ps).forEach(([s, [al, t]]) => { const x = o.p[s] || (o.p[s] = [0, 0]); x[0] += al; x[1] += t; o.al += al; o.t += t; });
    });
    o.x = taxa(o.al, o.t);
    return o;
  }
  const minimo = (D, casa, ano) => D.minimo[casa][ano ? 1 : 0];
  // os temas de uma Casa, do que tem mais voto com o governo ao que tem menos; só os que têm o mínimo de votações no período
  function temas(D, casa, ano, min = minimo(D, casa, ano)) {
    const c = D.casas[casa];
    return Object.keys(c.temas).filter(t => +t > 0).map(t => ({ id: t, nome: D.temas[t][0], oficial: D.temas[t][1], maior: (c.maior[t] || {})[ano || ''], ...soma(c.temas[t], ano) }))
      .filter(x => x.v >= min).sort((a, b) => b.x - a.x || a.nome.localeCompare(b.nome, 'pt-BR'));
  }
  const todas = (D, casa, ano) => ({ id: TODAS, nome: 'Todas as votações', ...soma(D.casas[casa].temas[TODAS], ano) });
  const semTema = (D, casa, ano) => soma(D.casas[casa].temas[SEM], ano);
  const lista = (casa, ano, t) => `/congresso/votacoes?casa=${casa}${ano ? '&ano=' + ano : ''}${t ? '&tema=' + t : ''}&ori=com`;
  const doPartido = (x, s, casa) => { const y = x.p[s]; return y && y[1] >= MIN_VOTOS[casa] ? taxa(...y) : null; };
  // o projeto que sozinho responde por boa parte das votações do tema
  const quemPesa = x => x.maior ? `${n(x.maior[2])} das ${n(x.v)} são ${/^(MPV|PEC|MSC)/.test(x.maior[0]) ? 'da' : 'do'} ${esc(x.maior[1])}` : '';

  // ---------- a aba Por tema ----------
  function aba(el, D, casa, ano) {
    const l = temas(D, casa, ano), T = todas(D, casa, ano), sem = semTema(D, casa, ano).v;
    if (!T.v) { el.innerHTML = Q.nada('O Governo não orientou nenhuma votação nominal neste período.'); return; }
    // as doze bancadas com mais votos no período, de quem mais acompanha o governo a quem menos
    const ps = Object.keys(T.p).sort((a, b) => T.p[b][1] - T.p[a][1]).slice(0, 12).sort((a, b) => taxa(...T.p[b]) - taxa(...T.p[a]));
    const cs = Object.keys(T.p).sort((a, b) => T.p[b][1] - T.p[a][1]), Casa = P.CASAS[casa];
    const cor = v => v == null ? 'h0' : 'h' + Math.min(5, 1 + Math.floor(v / 20));
    const cel = (v, dica) => `<span class="hc ${cor(v)}"${dica ? ` data-d="${esc(dica)}"` : ''}>${v == null ? '–' : n(v, 0)}</span>`;
    const nome = x => x.id === TODAS ? `<a href="${lista(casa, ano)}">${x.nome}</a>` : `<a href="${lista(casa, ano, x.id)}">${esc(x.nome)}</a>${x.maior ? `<span class="sub">${quemPesa(x)}</span>` : ''}`;
    const extremos = x => { const y = ps.map(s => [s, doPartido(x, s, casa)]).filter(z => z[1] != null).sort((a, b) => b[1] - a[1]); return y.length > 1 ? [y[0], y[y.length - 1]] : null; };
    const muda = ps.map(s => { const y = l.map(x => [x.nome, doPartido(x, s, casa)]).filter(z => z[1] != null).sort((a, b) => a[1] - b[1]); return y.length > 1 && { s, de: y[0], ate: y[y.length - 1], v: y[y.length - 1][1] - y[0][1] }; }).filter(Boolean).sort((a, b) => b.v - a.v);
    const venceu = l.filter(x => x.r).sort((a, b) => a.g / a.r - b.g / b.r || b.r - a.r), maioria = casa === 'camara' ? 257 : 41;
    const faixa = (a, b) => `<span class="tr"><i class="l" style="left:${a.toFixed(1)}%;width:${(b - a).toFixed(1)}%"></i></span>`;
    el.innerHTML = fx(q('i', 'Voto com o governo, por tema e partido', `De todos os votos, quantos seguiram a orientação do Governo, em %. ${l.length ? 'Clique em um tema para ver as votações dele.' : ''}`, `<div id="tCalor"></div>
        <div class="leg2 leg2--h">${['menos de 20%', '20% a 39%', '40% a 59%', '60% a 79%', '80% ou mais'].map((t, i) => `<span><i class="h${i + 1}"></i>${t}</span>`).join('')}</div>`))
      + (!l.length ? '' : fx(q('g', 'Onde saiu o que o governo orientou', `Dos temas com menos vitórias aos com mais, e a média de votos com o governo. A maioria absoluta ${DA[casa]} é de ${maioria}`,
        Q.abre(venceu.length, P.celular() ? 6 : 10, k => Q.tq([['Tema'], ['Saiu o que orientou', 1], ['Média de votos', 1]], venceu.slice(0, k).map(x => [`<a href="${lista(casa, ano, x.id)}">${esc(x.nome)}</a>`, `${n(x.g)} de ${n(x.r)}${Q.trilho(x.g, x.r)}`, n(x.al / x.v, 0)]), 'tb'), { rotulo: `Mostrar os ${venceu.length} temas` })),
        Q.rec('muda', q('p', 'Quem mais muda conforme o tema', 'Do tema com menos ao tema com mais voto com o governo', Q.abre(muda.length, 6, k => `<ol class="bh bh--f">${muda.slice(0, k).map(x => `<li><span>${lPart(x.s)}</span><span>${pc(x.de[1], 0)} a ${pc(x.ate[1], 0)}</span>${faixa(x.de[1], x.ate[1])}<span class="sub">${esc(x.de[0])} e ${esc(Q.minuscula(x.ate[0]))}</span></li>`).join('')}</ol>`, { rotulo: `Mostrar os ${muda.length} partidos` })))))
      + P.comoCalcula(`${esc(D.definicao)} O tema é o que a Câmara dá a cada proposição, também às que o Senado votou. Uma votação pode ter mais de um tema e conta em cada um; ${sem ? `${plural(sem, 'votação', 'votações')} de ${n(T.v)} ${sem === 1 ? 'não tem' : 'não têm'} nenhum` : 'todas têm ao menos um'}. Aparecem os temas com pelo menos ${n(minimo(D, casa, ano))} votações no período e as doze bancadas com mais votos; o arquivo CSV traz todas. O traço marca menos de ${MIN_VOTOS[casa]} votos. Vale o partido de cada um no dia.`, 'temas') + P.fonte(D.fonte);
    P.recolhe(el);
    P.tabela('#tCalor', {
      linhas: [T, ...l], fixa: x => x.id === TODAS, ordenar: 'x', dir: 'desc', limite: 40, nomeCsv: `voto_por_tema_${casa}${ano ? '_' + ano : ''}`, contagem: () => `${plural(l.length, 'tema', 'temas')} em ${plural(T.v, 'votação', 'votações')}`,
      celular: x => { const e = extremos(x); return Q.cel({ nome: nome(x), v: x.x == null ? '' : pc(x.x, 0), vs: plural(x.v, 'votação', 'votações'), tr: Q.trilho(x.x || 0, 100), pe: e ? `De ${pc(e[1][1], 0)} ${Q.noPart(e[1][0])} a ${pc(e[0][1], 0)} ${Q.noPart(e[0][0])}` : '' }); },
      colunas: [
        { id: 'nome', rot: 'Tema', cls: 'tema', html: nome },
        { id: 'v', rot: 'Votações', cls: 'n', ordem: 'desc', html: x => n(x.v) },
        { id: 'x', rot: Casa, cls: 'hx', ordem: 'desc', html: x => cel(x.x, `<b>${esc(x.nome)}</b><br>${pc(x.x)} de ${n(x.t)} votos em ${plural(x.v, 'votação', 'votações')}`) },
        ...ps.map(s => ({ id: 'p' + s, rot: coluna(s), cls: 'hx', ordem: 'desc', v: x => doPartido(x, s, casa), html: x => { const v = doPartido(x, s, casa); return cel(v, v == null ? '' : `<b>${esc(P.maiuscula(part(s)))}</b><br>${esc(x.nome)}: ${pc(v)} de ${n(x.p[s][1])} votos`); } })),
      ],
      csvColunas: [{ rot: 'Tema', v: x => x.nome }, { rot: 'Nome na Câmara', v: x => x.oficial || '' }, { rot: 'Votações com orientação do Governo', v: x => x.v }, { rot: 'Saíram como o Governo orientou', v: x => x.g }, { rot: `${Casa} (%)`, v: x => x.x == null ? null : +x.x.toFixed(1) },
        ...cs.flatMap(s => [{ rot: `${s} (%)`, v: x => x.p[s] ? +taxa(...x.p[s]).toFixed(1) : null }, { rot: `${s} (votos)`, v: x => x.p[s] ? x.p[s][1] : 0 }])],
    });
  }

  // ---------- o quadro das fichas: uma linha por tema, com a pessoa ou o partido (ponto cheio) ao lado da bancada e da Casa ----------
  // ls = [{id, nome, v (votações ou votos dele no tema), x (%), outros: [% da bancada, % da Casa]}], nomes = [[o de cada ponto, o da coluna]],
  // conta = o que v conta. Entram primeiro os temas em que ele mais votou, e a ordem na tela é a do voto com o governo, do maior para o menor.
  // No celular, a contagem vai para baixo do nome do tema
  function quadro(ls, { nomes, conta, link, csv }) {
    const l = ls.slice().sort((a, b) => b.v - a.v || a.nome.localeCompare(b.nome, 'pt-BR')), cls = nomes.length > 2 ? ['', 'v1', 'v2'] : ['', 'v2'], cel = P.celular();
    const vals = x => [x.x, ...x.outros], cab = ['Tema', ...nomes.map(x => esc(x[1])), ...(cel ? [] : [P.maiuscula(conta[1])])];
    const rot = x => link(x) + (cel ? `<span class="sub">${plural(x.v, ...conta)}</span>` : '');
    return Q.abre(l.length, cel ? 6 : 12, k => Q.linhasDePontos(cab, l.slice(0, k).sort((a, b) => b.x - a.x || a.nome.localeCompare(b.nome, 'pt-BR')).map(x => [rot(x), vals(x).map((v, i) => [v, cls[i], esc(nomes[i][0])]), [...vals(x).map(v => v == null ? '<span class="nada">–</span>' : pc(v, 0)), ...(cel ? [] : [n(x.v)])]]), { c: `dp--t dp--t${nomes.length}` }),
      { rotulo: `Mostrar os ${l.length} temas`, pe: Q.csv(csv, [['Tema', x => x.nome], ...nomes.map(([nome], i) => [`${nome} (%)`, x => { const v = vals(x)[i]; return v == null ? null : +v.toFixed(1); }]), [P.maiuscula(conta[1]), x => x.v]], l) })
      + Q.leg2(nomes.map((x, i) => [i === 0 ? 'v0' : cls[i], esc(x[0])]));
  }
  // de um parlamentar: votos = os dele, [{og, voto, tm}], já só os que contam (o governo orientou Sim ou Não e ele registrou voto)
  function daPessoa(D, p, votos) {
    const c = {};
    votos.forEach(v => (v.tm || []).forEach(t => { const x = c[t] || (c[t] = [0, 0]); x[1]++; if (v.voto === v.og) x[0]++; }));
    return Object.entries(c).filter(([, x]) => x[1] >= D.minimo_pessoa).map(([t, [al, v]]) => { const o = soma(D.casas[p.casa].temas[t]); return { id: t, nome: D.temas[t][0], v, al, x: taxa(al, v), outros: [doPartido(o, p.partido, p.casa), o.x] }; });
  }

  return { TODAS, SEM, MIN_VOTOS, coluna, taxa, soma, temas, todas, semTema, lista, doPartido, quemPesa, aba, quadro, daPessoa, carrega: () => json('temas.json') };
})();
