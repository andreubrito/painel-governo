/* Peças da área Governo (window.GV): a lista dos ministérios, a ficha de cada um e o dossiê usam as mesmas. De que é feito o orçamento, os
   pedidos de convocação e de informação, as reuniões, as viagens, as indicações ao Senado e as publicações. Os recortes vêm de recortes/governo.py,
   ministros.py e publicacoes.py. */
window.GV = (function () {
  'use strict';
  const { esc, data } = P, { n, R, pc, q, plural, part } = Q;

  // ---------- orçamento ----------
  // a natureza do gasto na lei do orçamento, na ordem em que se lê: o que é obrigatório, o que é livre, o que veio de emenda e o resto
  const CATEGORIAS = { obrigatoria: ['Obrigatório', 'aposentadorias, benefícios, salários e o que mais a lei manda pagar'], livre: ['Livre', 'o que o ministério decide como gastar'],
    pac: ['Novo PAC', 'obras e projetos do programa, também de livre decisão'], emendas: ['Emendas parlamentares', 'o que parlamentares, bancadas e comissões indicaram'], financeira: ['Financeiro', 'empréstimos, reservas e a contribuição à previdência dos servidores'] };
  const AUT_PAGO = [['l', 'Autorizado'], ['', 'Pago no ano']];
  // o que é livre: a despesa discricionária e a do Novo PAC. cat = {categoria: [autorizado, empenhado, pago]}
  const livre = cat => ['livre', 'pac'].reduce((a, k) => a.map((x, i) => x + ((cat[k] || [])[i] || 0)), [0, 0, 0]);
  const fatia = (v, total) => v > 0 && v / total < .005 ? 'menos de 1%' : pc(100 * v / total, 0);
  const composicao = (cat, total) => Q.bh(Object.entries(CATEGORIAS).filter(([k]) => cat[k] && cat[k][0] > 0).map(([k, [nome, oque]]) => [`${nome}<span class="sub">${oque}</span>`, `${R(cat[k][0])} <span class="nada">${fatia(cat[k][0], total)}</span>`, cat[k][0], cat[k][2]])) + Q.leg2(AUT_PAGO);
  // a parte paga, com a barra de 0 a 100%: os orçamentos são desiguais demais para uma barra em reais
  const pago = v => v && v[0] > 0 ? 100 * v[2] / v[0] : null;
  const comBarra = v => v == null ? '<span class="nada">—</span>' : `${pc(v, 0)}${Q.trilho(v, 100)}`;

  // ---------- quem está à frente ----------
  const dia = d => data(d).slice(0, 5);
  const titular = t => t ? `${esc(t.nome)}${t.interino ? ', interinamente' : ''}` : '<span class="nada">Sem titular no registro oficial</span>';
  // o anúncio só existe entre a escolha e a posse (tratamento/pastas.py); quem fica no cargo não é troca
  const muda = p => !!p.anuncio && !p.anuncio.fica;
  // passado o dia da posse, o registro oficial ainda pode trazer quem saiu: a página diz que a posse estava marcada, e não que ela houve
  const passou = a => !!a && P.hojeISO() > a.assume;
  const anuncio = p => !p.anuncio ? '' : p.anuncio.fica ? `Continua depois de ${dia(p.anuncio.assume)}` : passou(p.anuncio) ? `Posse de ${Q.lPar(p.anuncio.pid, p.anuncio.nome)} marcada para ${dia(p.anuncio.assume)}` : `Em ${dia(p.anuncio.assume)}, assume ${Q.lPar(p.anuncio.pid, p.anuncio.nome)}`;

  // ---------- pedidos de convocação ----------
  // um pedido = [Casa, número, data, onde, autor, partido, UF, ficha do autor, quantos assinam junto, situação, desde, situação oficial, código na Casa]
  const CASAS = { c: 'Câmara', s: 'Senado' };
  const oficial = { c: k => `https://www.camara.leg.br/proposicoesWeb/fichadetramitacao?idProposicao=${k}`, s: k => `https://www25.senado.leg.br/web/atividade/materias/-/materia/${k}` };
  const numero = p => `<a class="ext" href="${oficial[p[0]](p[12])}" target="_blank" rel="noopener">${esc(p[1])}</a>`;
  // num assunto com vários pedidos, vai à frente o que mais andou e, entre iguais, o mais novo
  const PESO = { realizado: 0, aprovado: 1, convite: 2, espera: 3 };
  const peso = p => PESO[p[9]] ?? 4;
  const conta = gs => gs.reduce((a, g) => a + g.q.length, 0);
  const assunto = g => g.s ? esc(P.maiuscula(g.s)) : `<span class="ementa">Ementa:</span> ${esc(g.e)}`;
  const quem = p => p[4] ? `${esc(part(p[5]) || '')}${p[6] ? `${p[5] ? '-' : ''}${esc(p[6])}` : ''}${p[8] ? `${p[5] || p[6] ? ', ' : ''}${p[8] === true ? 'com outros' : `com mais ${n(p[8])}`}` : ''}` : '';   // o Senado às vezes só diz "e outros"
  const assina = p => `${Q.lPar(p[7], p[4] || 'Autor não informado')}${quem(p) ? ` (${quem(p)})` : ''}`;
  const autor = p => `<div class="assina">${Q.pes(Q.av(Q.fotoPar(p[7]), p[4]), Q.lPar(p[7], p[4] || 'Autor não informado'), quem(p))}</div>`;

  /* A tabela dos pedidos: uma linha por assunto; os pedidos iguais, em outras comissões ou de outros autores, abrem embaixo.
     o = {orgaos, situacoes, nomeCsv, pastas: a coluna do ministério, só na lista geral} */
  function pedidos(alvo, grupos, o) {
    const linhas = gs => gs.map((g, i) => { const l = g.q.slice().sort((a, b) => peso(a) - peso(b) || b[2].localeCompare(a[2])); return { id: i, g, p: l[0], mais: l.slice(1).map(p => ({ g, p })) }; });
    const onde = p => { const nome = o.orgaos[p[3]]; return `${CASAS[p[0]]}<span class="sub"${nome ? ` title="${esc(nome)}"` : ''}>${esc(p[3])}</span>`; };
    const sit = p => `<span${p[11] ? ` title="${esc(p[11])}"` : ''}>${esc(o.situacoes[p[9]])}</span>${p[9] === 'espera' ? `<span class="sub">desde ${data(p[2])}</span>` : p[10] ? `<span class="sub">em ${data(p[10])}</span>` : ''}`;
    const pasta = g => (g.p || []).map(s => Q.lk(`/ministerio?id=${s}&aba=convocacoes`, esc(o.pastas[s]))).join('<br>') || '<span class="nada">Mais de um</span>';
    const c = (id, rot, v) => ({ id, rot, v });
    const op = {
      linhas: linhas(grupos), nomeCsv: o.nomeCsv, ordenar: 'data', dir: 'desc', limite: 15, passo: 50, noCelular: [8, 24], contagem: k => plural(k, 'assunto', 'assuntos'),
      filhas: l => l.mais, nomeFilhas: k => plural(k, 'pedido igual', 'pedidos iguais'), vazio: 'Nenhum pedido com estes filtros.',
      colunas: [
        { id: 's', rot: 'Assunto', cls: 'larga', v: l => l.g.s || l.g.e, html: (l, abre) => `<span class="dqt">${assunto(l.g)}</span><span class="sub">${numero(l.p)}${abre ? ` ${abre}` : ''}</span>`, filha: l => numero(l.p) },
        o.pastas && { id: 'pasta', rot: 'Ministério', v: l => (l.g.p || []).map(s => o.pastas[s]).join(', ') || null, html: l => pasta(l.g), filha: () => '' },
        { id: 'autor', rot: 'Quem pediu', v: l => l.p[4], html: l => autor(l.p) },
        { id: 'onde', rot: 'Onde', cls: 'nw', v: l => `${CASAS[l.p[0]]} ${l.p[3]}`, html: l => onde(l.p) },
        { id: 'data', rot: 'Pedido em', cls: 'nw', ordem: 'desc', v: l => l.p[2], html: l => data(l.p[2]) },
        { id: 'sit', rot: 'Situação', cls: 'nw', v: l => o.situacoes[l.p[9]], html: l => sit(l.p) }].filter(Boolean),
      celular: (l, abre) => `<div class="blk__l1"><span>${data(l.p[2])}</span><span class="blk__dest">${esc(o.situacoes[l.p[9]])}</span></div><div class="blk__txt dqt">${assunto(l.g)}</div>
        <div class="blk__meta">${o.pastas ? `<span class="blk__par">${pasta(l.g).replace(/<br>/g, ', ')}</span> ` : ''}<span class="blk__par">${assina(l.p)}</span> <span class="blk__par">${numero(l.p)}, ${CASAS[l.p[0]]}${l.p[3] ? `, ${esc(l.p[3])}` : ''}</span></div>${abre}`,
      celularFilha: l => `<div class="blk__meta">${numero(l.p)}, ${data(l.p[2])}: ${Q.lPar(l.p[7], l.p[4] || 'Autor não informado')}, ${CASAS[l.p[0]]}, ${esc(l.p[3])}. ${esc(o.situacoes[l.p[9]])}</div>`,
      csvLinhas: ls => ls.flatMap(l => [l, ...l.mais]),
      csvColunas: [c('id', 'Pedido', l => l.p[1]), c('casa', 'Casa', l => CASAS[l.p[0]]), c('onde', 'Onde', l => o.orgaos[l.p[3]] || l.p[3]), c('data', 'Pedido em', l => l.p[2]), o.pastas && c('pasta', 'Ministério', l => (l.g.p || []).map(s => o.pastas[s]).join(', ')),
        c('s', 'Assunto', l => l.g.s || l.g.e), c('autor', 'Autor', l => l.p[4]), c('part', 'Partido', l => part(l.p[5])), c('uf', 'UF', l => l.p[6]), c('mais', 'Outros que assinam', l => l.p[8] === true ? 'sim, sem dizer quantos' : l.p[8]), c('sit', 'Situação', l => o.situacoes[l.p[9]]),
        c('of', 'Situação na fonte', l => l.p[11]), c('desde', 'Última situação em', l => l.p[10]), c('url', 'Página oficial', l => oficial[l.p[0]](l.p[12]))].filter(Boolean),
    }, t = P.tabela(alvo, op);
    return { redesenhar: (gs, nomeCsv) => { op.nomeCsv = nomeCsv; t.redesenhar(linhas(gs)); } };   // quem filtra passa os assuntos, como na primeira vez
  }
  // quem mais pede, pelo partido do primeiro autor na época do pedido; o que já não existe fica sem link. l = [[partido, quantos]]
  const porPartido = (l, k = 8) => { const tot = l.reduce((a, x) => a + x[1], 0); return Q.abre(l.length, k, i => Q.bh(l.slice(0, i).map(([s, v]) => [(P.CFG.partidos || [s]).includes(s) ? Q.lk('/partido?sigla=' + encodeURIComponent(s), esc(part(s))) : esc(part(s)), `${n(v)} <span class="nada">${pc(100 * v / tot, 0)}</span>`, v]), l[0][1])); };

  // ---------- requerimentos de informação ----------
  /* A mesma linha do pedido de convocação, com outra ponta: [9] vencido, prazo ou senado, [10] o último dia para responder e [11] o dia em que o
     pedido chegou ao ministério. Nos parecidos, [13] é o assunto de cada um. */
  const RESPOSTA = { vencido: 'Prazo vencido', prazo: 'No prazo', senado: 'Sem prazo informado' };
  // no filtro, o que venceu há mais de um ano vai à parte: pode ter sido respondido sem que a Câmara desse baixa
  const QUANDO = { vencido: 'Venceu há menos de um ano', antigo: 'Venceu há mais de um ano', prazo: 'Ainda no prazo', senado: 'Sem prazo informado' };
  const quando = (p, hoje) => p[9] === 'vencido' && dias(p[10], hoje) > 365 ? 'antigo' : p[9];
  // de que partido é quem assina primeiro; a comissão, que não tem partido, vai com as outras
  const doPartido = ps => Object.entries(ps.reduce((m, p) => { const k = p[5] || (/^Comissão/.test(p[4] || '') ? 'Comissões' : ''); if (k) m[k] = (m[k] || 0) + 1; return m; }, {})).sort((x, y) => y[1] - x[1]);
  function limite(p, hoje) {
    if (!p[10]) return ['À espera', `desde ${data(p[11])}, sem prazo na fonte`, ''];
    const k = dias(hoje, p[10]);
    return k < 0 ? [`Venceu em ${data(p[10])}`, `há ${plural(-k, 'dia', 'dias')}`, 'atencao'] : [`Vence em ${data(p[10])}`, k ? `em ${plural(k, 'dia', 'dias')}` : 'é hoje', k <= 3 ? 'atencao' : ''];
  }
  // [à espera, vencidos] de uma lista de assuntos
  const abertos = gs => [conta(gs), gs.reduce((a, g) => a + g.q.filter(p => p[9] === 'vencido').length, 0)];
  // "69, 19 vencidos", com o que venceu na cor de prazo
  const vencidos = k => k ? `<span class="atencao">${plural(k, 'vencido', 'vencidos')}</span>` : '';
  // por ano, os pedidos apresentados e, na parte escura, os já respondidos. anos = {ano: [apresentados, assuntos, respondidos, à espera, vencidos, a caminho]}
  const PEDIDO_RESPOSTA = [['l', 'Apresentados'], ['', 'Já respondidos']];
  const porAnoResposta = anos => { const l = Object.entries(anos); return Q.cols(l.map(([a, v]) => [a, v[0], v[2], `<b>${a}</b><br>${plural(v[0], 'requerimento', 'requerimentos')} em ${plural(v[1], 'assunto', 'assuntos')}<br>${n(v[2])} com resposta`]), 150, { topo: v => n(v), alt: `Requerimentos por ano: ${l.map(([a, v]) => `${a}, ${n(v[0])}, com ${n(v[2])} respondidos`).join('; ')}` }) + Q.leg2(PEDIDO_RESPOSTA); };
  /* o = {hoje, nomeCsv, pastas: a coluna do ministério, só na lista geral}. Na ordem do prazo, o que venceu há mais de um ano vai para o fim: a lista
     abre pelo que ainda pede ação, e não pelo registro de 2023 que talvez só tenha ficado sem baixa. */
  function respostas(alvo, grupos, o) {
    const linhas = gs => gs.map((g, i) => ({ id: i, g, p: g.q[0], mais: g.q.slice(1).map(p => ({ g, p })) }));
    const prazo = p => { const [t, s, c] = limite(p, o.hoje); return `${c ? `<span class="${c}">${t}</span>` : t}<span class="sub">${s}</span>`; };
    const pasta = g => (g.p || []).map(s => Q.lk(`/ministerio?id=${s}&aba=requerimentos`, esc(o.pastas[s]))).join('<br>') || '<span class="nada">Não identificado</span>';
    const c = (id, rot, v) => ({ id, rot, v }), texto = l => l.p[13] || l.g.s || l.g.e;
    const op = {
      linhas: linhas(grupos), nomeCsv: o.nomeCsv, ordenar: 'prazo', dir: 'asc', limite: 15, passo: 50, noCelular: [8, 24], contagem: k => plural(k, 'assunto', 'assuntos'),
      filhas: l => l.mais, nomeFilhas: k => plural(k, 'pedido parecido', 'pedidos parecidos'), vazio: 'Nenhum requerimento com estes filtros.',
      colunas: [
        { id: 's', rot: 'O que se pergunta', cls: 'larga', v: l => l.g.s || l.g.e, html: (l, abre) => `<span class="dqt">${assunto(l.g)}</span><span class="sub">${numero(l.p)}${abre ? ` ${abre}` : ''}</span>`, filha: l => `<span class="dqt">${esc(P.maiuscula(texto(l)))}</span><span class="sub">${numero(l.p)}</span>` },
        o.pastas && { id: 'pasta', rot: 'Ministério', v: l => (l.g.p || []).map(s => o.pastas[s]).join(', ') || null, html: l => pasta(l.g), filha: () => '' },
        { id: 'autor', rot: 'Quem pergunta', v: l => l.p[4], html: l => autor(l.p), filha: () => '' },
        { id: 'chegou', rot: 'Chegou ao ministério', cls: 'nw', v: l => l.p[0] === 'c' ? l.p[11] : null, html: l => l.p[0] === 'c' ? data(l.p[11]) : '<span class="nada">—</span>' },
        { id: 'prazo', rot: 'Prazo da resposta', cls: 'nw', v: l => l.p[10] && (quando(l.p, o.hoje) === 'antigo' ? '9' : '') + l.p[10], html: l => prazo(l.p) }].filter(Boolean),
      celular: (l, abre) => { const [t, s, k] = limite(l.p, o.hoje); return `<div class="blk__l1"><span>${k ? `<span class="${k}">${t}</span>` : t}</span><span class="blk__dest">${s}</span></div><div class="blk__txt dqt">${assunto(l.g)}</div>
        <div class="blk__meta">${o.pastas ? `<span class="blk__par">${pasta(l.g).replace(/<br>/g, ', ')}</span> ` : ''}<span class="blk__par">${assina(l.p)}</span> <span class="blk__par">${numero(l.p)}</span></div>${abre}`; },
      celularFilha: l => `<div class="blk__meta">${numero(l.p)}: ${esc(P.maiuscula(texto(l)))}. ${limite(l.p, o.hoje)[0]}</div>`,
      csvLinhas: ls => ls.flatMap(l => [l, ...l.mais]),
      csvColunas: [c('id', 'Requerimento', l => l.p[1]), c('casa', 'Casa', l => CASAS[l.p[0]]), o.pastas && c('pasta', 'Ministério', l => (l.g.p || []).map(s => o.pastas[s]).join(', ')), c('s', 'Assunto', texto), c('autor', 'Autor', l => l.p[4]), c('part', 'Partido', l => part(l.p[5])),
        c('uf', 'UF', l => l.p[6]), c('mais', 'Outros que assinam', l => l.p[8] === true ? 'sim, sem dizer quantos' : l.p[8]), c('data', 'Apresentado em', l => l.p[2]), c('chegou', 'Chegou ao ministério em', l => l.p[0] === 'c' ? l.p[11] : ''), c('prazo', 'Prazo da resposta', l => l.p[10]), c('sit', 'Situação', l => RESPOSTA[l.p[9]]),
        c('url', 'Página oficial', l => oficial[l.p[0]](l.p[12]))].filter(Boolean),
    }, t = P.tabela(alvo, op);
    return { redesenhar: (gs, nomeCsv) => { op.nomeCsv = nomeCsv || op.nomeCsv; t.redesenhar(linhas(gs)); } };
  }

  // ---------- reuniões com parlamentares ----------
  /* D = governo/agenda/<ano>.json. Linha = [dia, hora, ministério, nº do ministro, assunto, por vídeo, [nº de cada parlamentar]];
     D.quem[nº] = [ficha, nome, partido, UF, Casa, em exercício]; D.ministros[nº] = [nome, ficha]. */
  const ministro = (D, i) => Q.lPar(D.ministros[i][1], D.ministros[i][0]);
  // na ficha, a coluna do ministro só aparece no ano em que a pasta teve mais de um
  const variosMinistros = (ls, o) => !!o.pastas || new Set(ls.map(l => l[3])).size > 1;
  const deOnde = x => [part(x[2]), x[3]].filter(Boolean).join('-');
  const pessoa = x => `${Q.lPar(x[0], x[1])}${deOnde(x) ? ` <span class="nada">(${esc(deOnde(x))})</span>` : ''}`;
  // [[nº do parlamentar, em quantas reuniões esteve]], do mais recebido ao menos
  const recebidos = (D, ls) => { const m = new Map(); ls.forEach(l => l[6].forEach(i => m.set(i, (m.get(i) || 0) + 1))); return [...m].sort((a, b) => b[1] - a[1] || D.quem[a[0]][1].localeCompare(D.quem[b[0]][1], 'pt-BR')); };
  // [[partido, reuniões com alguém dele, quantos dele foram recebidos, quantos estão em exercício]]; o partido é o de hoje
  function porBancada(D, ls) {
    const m = {};
    ls.forEach(l => new Set(l[6].map(i => D.quem[i][2])).forEach(s => { if (s) (m[s] = m[s] || [s, 0, 0, (D.bancadas || {})[s] || 0])[1]++; }));
    recebidos(D, ls).forEach(([i]) => { const x = D.quem[i]; if (x[5] && m[x[2]]) m[x[2]][2]++; });
    return Object.values(m).sort((a, b) => b[1] - a[1]);
  }
  const quadroBancadas = (l, k = 8) => Q.abre(l.length, k, i => Q.bh(l.slice(0, i).map(([s, v, r, b]) => [`${P.lPart(s)}<span class="sub">${b ? `${n(r)} de ${n(b)} em exercício` : ''}</span>`, n(v), v]), l[0][1]));
  const quadroRecebidos = (D, l, k = 6) => Q.abre(l.length, k, i => Q.rank(l.slice(0, i).map(([j, v]) => { const x = D.quem[j]; return { foto: Q.av(x[0] && Q.fotoPar(x[0]), x[1]), nome: x[1], part: deOnde(x), v, txt: n(v), d: plural(v, 'reunião', 'reuniões'), url: x[0] && '/parlamentar?id=' + encodeURIComponent(x[0]) }; }), 0, l[0][1]), { passo: 24 });
  function reunioes(alvo, D, ls, o) {
    const varios = variosMinistros(ls, o), TODOS = 5, linhas = l => l.map((x, i) => ({ id: i, x, mais: x[6].slice(TODOS).map(j => ({ quem: D.quem[j] })) })), pasta = x => Q.lk(`/ministerio?id=${x[2]}&aba=agenda`, esc(o.pastas[x[2]] || ''));
    const nomes = x => x[6].slice(0, TODOS).map(j => pessoa(D.quem[j])).join(', '), c = (id, rot, v) => ({ id, rot, v: l => v(l.x) });
    const op = {
      linhas: linhas(ls), nomeCsv: o.nomeCsv, ordenar: 'dia', dir: 'desc', limite: 15, passo: 50, noCelular: [8, 24], contagem: k => plural(k, 'reunião', 'reuniões'), vazio: 'Nenhuma reunião com estes filtros.',
      filhas: l => l.mais, nomeFilhas: k => plural(k, 'parlamentar', 'parlamentares'),
      colunas: [
        { id: 'dia', rot: 'Dia', cls: 'nw', ordem: 'desc', v: l => `${l.x[0]} ${l.x[1] || ''}`, html: l => `${data(l.x[0])}${l.x[1] ? `<span class="sub">${l.x[1].replace(':', 'h')}</span>` : ''}`, filha: () => '' },
        varios && { id: 'min', rot: 'Ministro', v: l => D.ministros[l.x[3]][0], html: l => `${ministro(D, l.x[3])}${o.pastas ? `<span class="sub">${pasta(l.x)}</span>` : ''}`, filha: () => '' },
        { id: 'quem', rot: 'Quem foi recebido', cls: 'larga', v: l => D.quem[l.x[6][0]][1], html: (l, abre) => `${nomes(l.x)}${abre ? `<span class="sub">${abre}</span>` : ''}`, filha: l => pessoa(l.quem) },
        { id: 's', rot: 'Assunto, como está na agenda', cls: 'larga', v: l => l.x[4], html: l => `<span class="dqt">${l.x[4] ? esc(l.x[4]) : '<span class="nada">Não informado</span>'}</span>${l.x[5] ? '<span class="sub">Por videoconferência</span>' : ''}`, filha: () => '' }].filter(Boolean),
      celular: (l, abre) => `<div class="blk__l1"><span>${data(l.x[0])}${l.x[1] ? `, ${l.x[1].replace(':', 'h')}` : ''}</span></div><div class="blk__txt">${nomes(l.x)} ${abre}</div><div class="blk__meta">${varios ? `<span class="blk__par">${ministro(D, l.x[3])}${o.pastas ? `, ${pasta(l.x)}` : ''}</span>` : ''}${l.x[4] ? ` <span class="blk__par dqt">${esc(l.x[4])}</span>` : ''}</div>`,
      celularFilha: l => `<div class="blk__meta">${pessoa(l.quem)}</div>`,
      csvColunas: [c('dia', 'Dia', x => x[0]), c('hora', 'Hora', x => x[1]), o.pastas && c('pasta', 'Ministério', x => o.pastas[x[2]]), c('min', 'Ministro', x => D.ministros[x[3]][0]), c('quem', 'Parlamentares', x => x[6].map(j => `${D.quem[j][1]}${deOnde(D.quem[j]) ? ` (${deOnde(D.quem[j])})` : ''}`).join('; ')),
        c('s', 'Assunto na agenda', x => x[4]), c('video', 'Por videoconferência', x => x[5] ? 'Sim' : 'Não')].filter(Boolean),
    }, t = P.tabela(alvo, op);
    return { redesenhar: (l, nomeCsv) => { op.nomeCsv = nomeCsv || op.nomeCsv; t.redesenhar(linhas(l)); } };
  }

  // ---------- viagens a serviço ----------
  /* D = governo/viagens/<ano>.json. Linha = [saída, volta, ministério, nº do ministro, [[cidade, UF ou país]], motivo, custo, passagens, nº da proposta] */
  const eUf = l => !!P.UFS[l], lugar = ([cidade, l]) => `${esc(cidade)}${l ? ` <span class="nada">(${esc(l)})</span>` : ''}`;
  const periodo = (a, b) => !b || a === b ? data(a) : a.slice(0, 7) === b.slice(0, 7) ? `${a.slice(8)} a ${data(b)}` : a.slice(0, 4) === b.slice(0, 4) ? `${dia(a)} a ${data(b)}` : `${data(a)} a ${data(b)}`;
  // [[UF ou país, viagens]]: a viagem a duas cidades do mesmo estado conta uma vez
  const lugares = (ls, uf) => Object.entries(ls.reduce((m, l) => { new Set(l[4].map(x => x[1]).filter(x => x && eUf(x) === uf)).forEach(x => { m[x] = (m[x] || 0) + 1; }); return m; }, {})).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'pt-BR'));
  // quando ninguém passa de uma vez, barra não compara nada: os nomes vão numa frase
  const quadroLugares = (l, link, k = 8) => l[0][1] === 1 && l.length > 1 ? `<p class="uma-vez">${l.map(([x]) => esc(P.UFS[x] || x)).join(', ')}: uma vez cada</p>` : Q.abre(l.length, k, i => Q.bh(l.slice(0, i).map(([x, v]) => [link && eUf(x) ? `<a href="${link(x)}">${esc(P.UFS[x])}</a>` : esc(P.UFS[x] || x), n(v), v]), l[0][1]));
  const gasto = ls => ls.reduce((a, l) => a + l[6], 0);
  function viagens(alvo, D, ls, o) {
    const varios = variosMinistros(ls, o), MAIS = 4, linhas = l => l.map((x, i) => ({ id: i, x })), pasta = x => Q.lk(`/ministerio?id=${x[2]}&aba=agenda`, esc(o.pastas[x[2]] || '')), c = (id, rot, v) => ({ id, rot, v: l => v(l.x) });
    const onde = x => `${x[4].slice(0, MAIS).map(lugar).join(', ')}${x[4].length > MAIS ? ` e mais ${n(x[4].length - MAIS)}` : ''}`, custo = x => x[6] > 0 ? `<span title="${P.reais(x[6])}">${R(x[6])}</span>${x[7] ? '' : '<span class="sub">sem passagem</span>'}` : '<span class="nada">Sem gasto</span>';
    const op = {
      linhas: linhas(ls), nomeCsv: o.nomeCsv, ordenar: 'de', dir: 'desc', limite: 15, passo: 50, noCelular: [8, 24], contagem: k => plural(k, 'viagem', 'viagens'), vazio: 'Nenhuma viagem com estes filtros.',
      colunas: [
        { id: 'de', rot: 'Quando', cls: 'nw', ordem: 'desc', v: l => l.x[0], html: l => periodo(l.x[0], l.x[1]) },
        varios && { id: 'min', rot: 'Ministro', v: l => D.ministros[l.x[3]][0], html: l => `${ministro(D, l.x[3])}${o.pastas ? `<span class="sub">${pasta(l.x)}</span>` : ''}` },
        { id: 'onde', rot: 'Para onde', v: l => l.x[4][0][0], html: l => onde(l.x) },
        { id: 's', rot: 'Motivo, como está no registro', cls: 'larga', v: l => l.x[5], html: l => `<span class="dqt">${l.x[5] ? esc(l.x[5]) : '<span class="nada">Não informado</span>'}</span>` },
        { id: 'custo', rot: 'Custo', cls: 'n', ordem: 'desc', v: l => l.x[6], html: l => custo(l.x) }].filter(Boolean),
      celular: l => `<div class="blk__l1"><span>${periodo(l.x[0], l.x[1])}</span><span class="blk__dest">${l.x[6] > 0 ? R(l.x[6]) : 'Sem gasto'}</span></div><div class="blk__txt">${onde(l.x)}</div><div class="blk__meta">${varios ? `<span class="blk__par">${ministro(D, l.x[3])}${o.pastas ? `, ${pasta(l.x)}` : ''}</span>` : ''}${l.x[5] ? ` <span class="blk__par dqt">${esc(l.x[5])}</span>` : ''}</div>`,
      csvColunas: [c('de', 'Saída', x => x[0]), c('ate', 'Volta', x => x[1]), o.pastas && c('pasta', 'Ministério', x => o.pastas[x[2]]), c('min', 'Ministro', x => D.ministros[x[3]][0]), c('onde', 'Destinos', x => x[4].map(y => y.filter(Boolean).join('/')).join('; ')), c('s', 'Motivo no registro', x => x[5]),
        c('custo', 'Custo (R$)', x => P.reaisCsv(x[6])), c('pass', 'Passagens (R$)', x => P.reaisCsv(x[7])), c('pcdp', 'Proposta de viagem', x => x[8])].filter(Boolean),
    }, t = P.tabela(alvo, op);
    return { redesenhar: (l, nomeCsv) => { op.nomeCsv = nomeCsv || op.nomeCsv; t.redesenhar(linhas(l)); } };
  }

  // ---------- indicações ao Senado ----------
  const GRUPOS = { embaixada: 'Embaixadas e delegações', orgao: 'Agências e outros órgãos', tribunal: 'Tribunais superiores', bc: 'Banco Central', justica: 'Procuradoria e Defensoria' };
  const SITUACAO = { espera: 'À espera', aprovada: 'Aprovada', rejeitada: 'Rejeitada', retirada: 'Retirada', prejudicada: 'Prejudicada', encerrada: 'Encerrada' };
  const dias = (a, b) => Math.round((new Date(b + 'T12:00:00') - new Date(a + 'T12:00:00')) / 864e5);
  const mensagem = x => `<a class="ext" href="${oficial.s(x.cod)}" target="_blank" rel="noopener">${esc(x.id)}</a>`;
  const indicado = x => x.nome && x.cargo ? `<b>${esc(x.nome)}</b><span class="sub">${esc(P.maiuscula(x.cargo))}</span>` : `<span class="dqt"><span class="ementa">Ementa:</span> ${esc(x.ementa || '')}</span>`;
  // as que esperam: há quantos dias, até a data da coleta, e em que etapa estão
  function espera(alvo, l, ate, nomeCsv, limite) {
    const ha = x => dias(x.data, ate), etapa = x => x.fase ? `, ${esc(x.fase.charAt(0).toLowerCase() + x.fase.slice(1))}` : '';
    return P.tabela(alvo, {
      linhas: limite ? l.slice().sort((a, b) => ha(b) - ha(a)).slice(0, limite) : l, nomeCsv, semCsv: !nomeCsv, ordenar: 'ha', dir: 'desc', limite: 20, passo: 50, contagem: limite ? () => '' : k => plural(k, 'indicação', 'indicações'),
      colunas: [
        { id: 'nome', rot: 'Indicação', cls: 'larga', v: x => x.nome, html: x => `${indicado(x)}<span class="sub">${mensagem(x)}${etapa(x)}</span>` },
        { id: 'data', rot: 'Chegou em', cls: 'nw', html: x => data(x.data) },
        { id: 'ha', rot: 'Espera há', cls: 'n', ordem: 'desc', v: ha, html: x => plural(ha(x), 'dia', 'dias') }],
      celular: x => `<div class="blk__l1"><span>${data(x.data)}</span><span class="blk__dest">há ${plural(ha(x), 'dia', 'dias')}</span></div><div class="blk__txt">${indicado(x)}<span class="sub">${mensagem(x)}${etapa(x)}</span></div>`,
      csvColunas: [['Mensagem', x => x.id], ['Indicado', x => x.nome], ['Cargo', x => x.cargo || x.ementa], ['Chegou em', x => x.data], ['Espera há (dias)', ha], ['Etapa', x => x.fase], ['Página oficial', x => oficial.s(x.cod)]].map(([rot, v], i) => ({ id: 'c' + i, rot, v })),
    });
  }
  const placarSenado = x => !x.v ? '<span class="nada">Sem placar</span>' : `<a href="/congresso/votacoes?id=${encodeURIComponent(x.v[2])}">${n(x.v[0])} a ${n(x.v[1])}</a>`;
  function indicacoes(alvo, l, o) {
    const pasta = x => x.p ? Q.lk('/ministerio?id=' + x.p, esc(o.pastas[x.p])) : `<span class="nada">${esc(GRUPOS[x.g])}</span>`, prazo = x => ['aprovada', 'rejeitada'].includes(x.sit) && x.quando ? dias(x.data, x.quando) : null;
    return P.tabela(alvo, {
      linhas: l, nomeCsv: o.nomeCsv, ordenar: 'quando', dir: 'desc', limite: 15, passo: 50, noCelular: [8, 24], contagem: k => plural(k, 'indicação', 'indicações'), vazio: 'Nenhuma indicação com estes filtros.',
      colunas: [
        { id: 'nome', rot: 'Indicação', cls: 'larga', v: x => x.nome, html: x => `${indicado(x)}<span class="sub">${mensagem(x)}</span>` },
        o.pastas && { id: 'p', rot: 'Ministério', v: x => x.p ? o.pastas[x.p] : GRUPOS[x.g], html: pasta },
        { id: 'data', rot: 'Chegou em', cls: 'nw', ordem: 'desc', html: x => data(x.data) },
        { id: 'quando', rot: 'Situação', rotOrdem: 'Data da decisão', cls: 'nw', ordem: 'desc', html: x => `${SITUACAO[x.sit]}<span class="sub">${x.sit === 'espera' ? 'desde' : 'em'} ${data(x.sit === 'espera' ? x.data : x.quando)}</span>` },
        { id: 'dias', rot: 'Dias até decidir', cls: 'n', ordem: 'desc', v: prazo, html: x => prazo(x) == null ? '<span class="nada">—</span>' : n(prazo(x)) },
        { id: 'v', rot: 'Sim e Não', cls: 'n', ordem: 'desc', v: x => x.v ? x.v[0] : null, html: placarSenado }].filter(Boolean),
      celular: x => `<div class="blk__l1"><span>${mensagem(x)}, ${data(x.data)}</span><span class="blk__dest">${SITUACAO[x.sit]}</span></div><div class="blk__txt">${indicado(x)}</div>
        ${P.pares([['Decidida em', x.sit !== 'espera' && x.quando && data(x.quando)], ['Sim e Não', x.v && placarSenado(x)], ['Dias até decidir', prazo(x) != null && n(prazo(x))]])}`,
      csvColunas: [['Mensagem', x => x.id], ['Indicado', x => x.nome], ['Cargo', x => x.cargo || x.ementa], ['Ministério', x => x.p && o.pastas ? o.pastas[x.p] : ''], ['Grupo', x => GRUPOS[x.g]], ['Chegou em', x => x.data], ['Situação', x => SITUACAO[x.sit]], ['Situação em', x => x.quando],
        ['Dias até decidir', prazo], ['Sim', x => x.v && x.v[0]], ['Não', x => x.v && x.v[1]], ['Página oficial', x => oficial.s(x.cod)]].map(([rot, v], i) => ({ id: 'c' + i, rot, v })),
    });
  }

  // ---------- filtros de uma lista ----------
  const op = (v, t) => `<option value="${esc(v)}">${esc(t)}</option>`, campo = (nome, rot, tudo, l) => `<label class="campo"><span>${rot}</span><select class="sel" name="${nome}"><option value="">${tudo}</option>${l.map(([v, t]) => op(v, t)).join('')}</select></label>`;
  const busca = (rot, dica) => `<label class="campo campo--larga"><span>${rot}</span><input class="inp" name="q" type="search" placeholder="${dica}"></label><button class="lnk" type="button" id="limpa">Limpar filtros</button>`;
  // liga o formulário à página: lê os filtros da URL, chama pinta(filtros) a cada mudança e guarda a escolha na URL
  function filtra(chaves, pinta) {
    const form = document.getElementById('f'), ler = () => Object.fromEntries(chaves.map(k => [k, form.elements[k].value.trim()])), muda = () => { P.params(ler()); pinta(ler()); };
    chaves.forEach(k => { form.elements[k].value = P.param(k, ''); if (form.elements[k].selectedIndex < 0) form.elements[k].value = ''; });
    form.oninput = form.onchange = muda; form.onsubmit = ev => ev.preventDefault();
    document.getElementById('limpa').onclick = () => { chaves.forEach(k => { form.elements[k].value = ''; }); muda(); };
    P.filtros(form);
    pinta(ler());
  }
  // ---------- publicações ----------
  /* D = {itens, tipos: {chave: nome}}; cada item = {p: ministério, t: título, s: o que o portal diz dela, k: tipo, d: data, g: páginas, m: MB, c: capa,
     a: altura sobre largura, u: o documento, o: a página do portal, n: edições da mesma série} (recortes/publicacoes.py). o = {nomeCsv, pastas: {slug:
     nome}, só na lista geral} */
  const UMA = { estudo: 'Estudo', nota: 'Nota técnica', relatorio: 'Relatório', guia: 'Cartilha, guia ou manual', boletim: 'Boletim', livro: 'Livro ou revista', plano: 'Plano ou estratégia', outro: 'Documento' };
  const MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
  const mes = d => d.length > 4 ? `${MESES[+d.slice(5, 7) - 1]} de ${d.slice(0, 4)}` : d;   // do livro da Funag só se sabe o ano
  const METODO = ['O painel lê a lista de arquivos do portal de cada ministério e separa, pelo título e pela pasta, o que é estudo, relatório, cartilha, boletim, livro ou plano. Edital, ata, portaria, contrato, agenda e formulário ficam de fora. A escolha é por regra fixa, sem leitura do conteúdo: algum documento pode faltar ou estar no tipo errado.',
    'A capa é a primeira página do arquivo. A data é a do arquivo ou a da entrada no portal, a que for mais antiga, porque os portais republicam documentos velhos com data nova. Das séries, como um boletim mensal, aparece a edição mais nova.'];
  const CREDITO = 'conteúdo dos portais sob licença <a class="ext" href="https://creativecommons.org/licenses/by-nd/3.0/deed.pt_BR" target="_blank" rel="noopener">CC BY-ND 3.0</a>';
  function publicacao(x, pastas) {
    const fora = u => `href="${esc(u)}" target="_blank" rel="noopener"`, alt = x.a || 1.414;
    const capa = x.c ? `<img src="/recortes/capas/${esc(x.c)}" alt="" width="280" height="${Math.round(280 * alt)}" loading="lazy" decoding="async">` : `<span class="pub__sem">${UMA[x.k]}</span>`;
    return `<li class="pub"><a class="pub__c" ${fora(x.u)} tabindex="-1" aria-hidden="true">${capa}</a><div class="pub__o"><a class="pub__t" ${fora(x.u)}>${esc(x.t)}</a>${x.s ? `<span class="sub pub__s">${esc(x.s)}</span>` : ''}
      <span class="sub">${pastas ? `${Q.lk(`/ministerio?id=${x.p}&aba=publicacoes`, esc(pastas[x.p]))}. ` : ''}${UMA[x.k]}, ${mes(x.d)}${x.g ? `, ${plural(x.g, 'página', 'páginas').replace(' ', '\u00a0')}` : ''}</span>${x.n ? `<a class="pub__n liga" ${fora(x.o)}>Mais ${plural(x.n - 1, 'edição', 'edições')} no portal</a>` : ''}</div></li>`;
  }
  function publicacoes(alvo, D, o) {
    const cx = document.querySelector(alvo), tipos = Object.entries(D.tipos), chaves = [o.pastas && 'pasta', tipos.length > 1 && 'tipo', 'q'].filter(Boolean), temPasta = new Set(D.itens.map(x => x.p));
    const texto = new Map(D.itens.map(x => [x, P.semAcento(`${x.t} ${x.s || ''}`)]));
    cx.innerHTML = `<form class="filtros" id="f">${o.pastas ? campo('pasta', 'Ministério', 'Todos', Object.entries(o.pastas).filter(([s]) => temPasta.has(s))) : ''}${tipos.length > 1 ? campo('tipo', 'Tipo', 'Todos', tipos) : ''}${busca('Título', 'Palavra ou tema')}</form><div class="pubs-l" aria-live="polite"></div>`;
    const lst = cx.lastElementChild;
    filtra(chaves, f => {
      const b = P.semAcento(f.q).trim(), l = D.itens.filter(x => (!f.pasta || x.p === f.pasta) && (!f.tipo || x.k === f.tipo) && (!b || texto.get(x).includes(b))), filtrou = f.pasta || f.tipo || b;
      const cols = [o.pastas && ['Ministério', x => o.pastas[x.p]], ['Título', x => x.t], ['Descrição', x => x.s], ['Tipo', x => UMA[x.k]], ['Data', x => x.d], ['Páginas', x => x.g], ['Tamanho (MB)', x => x.m ? Q.n(x.m, 1) : ''], ['Edições da série', x => x.n || 1], ['Documento', x => x.u], ['Página no portal', x => x.o]].filter(Boolean);
      lst.innerHTML = !l.length ? Q.nada('Nenhuma publicação com estes filtros.') : `${filtrou ? `<p class="sub pubs-k">${plural(l.length, 'publicação', 'publicações')}</p>` : ''}${Q.abre(l.length, P.celular() ? 12 : 24, k => `<ul class="pubs">${l.slice(0, k).map(x => publicacao(x, o.pastas)).join('')}</ul>`, { rotulo: 'Mostrar mais', passo: 48, pe: Q.csv(o.nomeCsv, cols, l) })}`;
    });
  }

  // ---------- fontes ----------
  // várias fontes numa linha só: os nomes de cada uma, uma vez, e a data da coleta mais antiga
  const juntas = (...l) => { const f = l.filter(Boolean); return { fontes: [...new Set(f.flatMap(x => x.fontes))], atualizado_em: f.map(x => x.atualizado_em).filter(Boolean).sort()[0] }; };

  return { CATEGORIAS, AUT_PAGO, livre, fatia, composicao, pago, comBarra, dia, titular, muda, passou, anuncio, CASAS, conta, assunto, numero, assina, autor, pedidos, porPartido, RESPOSTA, QUANDO, quando, doPartido, limite, abertos, vencidos, porAnoResposta, respostas, recebidos, porBancada, quadroBancadas, quadroRecebidos, reunioes,
    lugares, quadroLugares, gasto, viagens, GRUPOS, SITUACAO, dias, mensagem, indicado, espera, indicacoes, juntas, campo, busca, filtra, METODO, CREDITO, publicacoes };
})();
