/* Peças da área Governo (window.GV): a lista dos ministérios, a ficha de cada um e o dossiê usam as mesmas. De que é feito o orçamento, os
   pedidos de convocação e as indicações ao Senado. O recorte vem de recortes/governo.py. */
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
  const quem = p => p[4] ? `${esc(part(p[5]) || '')}${p[6] ? `${p[5] ? '-' : ''}${esc(p[6])}` : ''}${p[8] ? `${p[5] || p[6] ? ', ' : ''}com mais ${n(p[8])}` : ''}` : '';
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
        c('s', 'Assunto', l => l.g.s || l.g.e), c('autor', 'Autor', l => l.p[4]), c('part', 'Partido', l => part(l.p[5])), c('uf', 'UF', l => l.p[6]), c('mais', 'Outros que assinam', l => l.p[8]), c('sit', 'Situação', l => o.situacoes[l.p[9]]),
        c('of', 'Situação na fonte', l => l.p[11]), c('desde', 'Última situação em', l => l.p[10]), c('url', 'Página oficial', l => oficial[l.p[0]](l.p[12]))].filter(Boolean),
    }, t = P.tabela(alvo, op);
    return { redesenhar: (gs, nomeCsv) => { op.nomeCsv = nomeCsv; t.redesenhar(linhas(gs)); } };   // quem filtra passa os assuntos, como na primeira vez
  }
  // quem mais pede, pelo partido do primeiro autor na época do pedido; o que já não existe fica sem link. l = [[partido, quantos]]
  const porPartido = (l, k = 8) => { const tot = l.reduce((a, x) => a + x[1], 0); return Q.abre(l.length, k, i => Q.bh(l.slice(0, i).map(([s, v]) => [(P.CFG.partidos || [s]).includes(s) ? Q.lk('/partido?sigla=' + encodeURIComponent(s), esc(part(s))) : esc(part(s)), `${n(v)} <span class="nada">${pc(100 * v / tot, 0)}</span>`, v]), l[0][1])); };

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

  // ---------- fontes ----------
  // várias fontes numa linha só: os nomes de cada uma, uma vez, e a data da coleta mais antiga
  const juntas = (...l) => { const f = l.filter(Boolean); return { fontes: [...new Set(f.flatMap(x => x.fontes))], atualizado_em: f.map(x => x.atualizado_em).filter(Boolean).sort()[0] }; };

  return { CATEGORIAS, AUT_PAGO, livre, fatia, composicao, pago, comBarra, dia, titular, muda, passou, anuncio, CASAS, conta, assunto, numero, assina, autor, pedidos, porPartido, GRUPOS, SITUACAO, dias, mensagem, indicado, espera, indicacoes, juntas };
})();
