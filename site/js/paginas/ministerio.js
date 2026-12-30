/* Ficha de ministério (/ministerio?id=<endereço>): quem está à frente, o orçamento, as emendas que a pasta executa, os pedidos de convocação e de
   informação, quem o ministro recebe e para onde viaja, e o que o Congresso tem do assunto dela. O recorte é governo/<endereço>.json
   (recortes/governo.py); a posição entre as outras pastas sai de governo.json, e as reuniões e as viagens, da lista do ano, a mesma da página
   Governo. As abas vão em ?aba=, e o ano, em ?ano=. Emenda, reunião e voto ficam em abas separadas e nada os cruza. */
(function () {
  'use strict';
  const { esc, json, data, lProp, reaisCsv, fonte } = P, { n, R, Rx, pc, q, fx, plural, part } = Q;
  const el = id => document.getElementById(id), CASA = { camara: 'Câmara', senado: 'Senado' };
  let d, G, RES = {};

  // ---------- pedaços ----------
  const lista = l => l.length > 1 ? l.slice(0, -1).join(', ') + ' e ' + l[l.length - 1] : l[0] || '';
  // os nomes dos temas têm "e" no meio: entre um e outro, ponto e vírgula
  const temas = () => d.temas.map(t => esc(t[1])).join('; '), noTema = () => `${d.temas.length > 1 ? 'nos temas' : 'no tema'} ${temas()}`;
  const doPartido = () => { const s = {}; Object.values(d.partidos).flat().forEach(([p, v]) => { s[p] = (s[p] || 0) + v; }); return Object.entries(s).sort((x, y) => y[1] - x[1]); };
  const pasta = (slug, t, aba) => `<a class="liga" href="/ministerio?id=${slug}${aba ? '&aba=' + aba : ''}">${esc(t)}</a>`;
  const anuncio = a => `(<a class="ext" href="${esc(a.url)}" target="_blank" rel="noopener">${esc(a.fonte)}</a>, ${data(a.data)})`;
  // o ano escolhido vale para o orçamento e para as emendas; onde ele não existe, o mais novo
  const anoDe = tem => { const a = P.param('ano'); return tem[a] ? a : tem[d.ano] ? d.ano : Object.keys(tem).pop(); };
  const botoes = (tem, eu, rotulo) => `<div class="ord" role="group" aria-label="${rotulo}">${d.anos.filter(a => tem[a]).reverse().map(a => `<button type="button" data-ano="${a}" aria-pressed="${a === eu}">${a}</button>`).join('')}</div>`;
  const alto = (titulo, sub, lado = '') => `<section class="fx"><div class="q i"><div class="topo-l"><div><h2>${titulo}</h2>${sub ? `<p class="sub">${sub}</p>` : ''}</div>${lado}</div></div></section>`;
  // barras de dinheiro: o valor inteiro claro e a parte paga escura. l = [[nome, autorizado, empenhado, pago]]
  const barras = (l, k, rot, arq) => Q.abre(l.length, k, i => Q.bh(l.slice(0, i).map(x => [esc(x[0]), R(x[1]), x[1], x[3]]), l[0][1]) + Q.leg2(GV.AUT_PAGO), { pe: Q.csv(arq, [[rot, x => x[0]], ['Autorizado (R$)', x => reaisCsv(x[1])], ['Empenhado (R$)', x => reaisCsv(x[2])], ['Pago no ano (R$)', x => reaisCsv(x[3])]], l) });
  // uma coluna por ano, com a parte paga escura. l = [[ano, total, pago]]
  const porAno = (l, leg, alt) => Q.cols(l.map(([a, t, p]) => [a, t, p, `<b>${a}</b><br>${leg[0][1]}: ${R(t)}<br>${leg[1][1]}: ${R(p)}${t ? ` (${pc(100 * p / t, 0)})` : ''}`]), 170, { topo: v => R(v), alt }) + Q.leg2(leg);

  // ---------- o alto ----------
  function quem() {
    const t = d.titular, a = d.anuncio;
    const pessoa = (p, txt) => `<div class="quem quem--p">${Q.retrato(p.pid ? Q.fotoPar(p.pid) : '', 'Foto oficial', p.nome, { l: 72 })}<div><h2>${Q.lPar(p.pid, p.nome)}</h2><p class="sub">${txt}</p></div></div>`;
    const hoje = t ? pessoa(t, `${t.interino ? 'Interinamente à' : 'À'} frente da pasta${t.desde ? ` desde ${data(t.desde)}` : ''}${a && a.fica ? `. Continua depois de ${data(a.assume)} ${anuncio(a)}` : ''}`) : '<p class="sub">O registro oficial não traz titular.</p>';
    return hoje + (GV.muda(d) ? pessoa(a, `${GV.passou(a) ? 'Posse marcada para' : 'Assume em'} ${data(a.assume)}, pelo anúncio do governo ${anuncio(a)}${GV.passou(a) ? '. O registro oficial ainda não traz a troca' : ''}`) : '') + nota()
      + (t ? `<p class="fonte">Quem está à frente: ${esc(t.fonte.replace(/, da .*/, ''))}, ${/^e-Agendas/.test(t.fonte) ? 'lido em ' : ''}${data(t.data)}.</p>` : '');
  }
  // o que muda a leitura dos números desta pasta: sem orçamento próprio, ou dividida há pouco
  function nota() {
    const v = d.divide, frase = v && v.parte ? `Saiu da pasta ${pasta(v.slug, v.com)} em ${data(v.em)}. O orçamento e as emendas somam, desde ${d.anos[0]}, os órgãos que vieram para cá; os pedidos de convocação de antes estão ${pasta(v.slug, 'na outra ficha', 'convocacoes')}.`
      : v ? `Em ${data(v.em)}, parte da pasta virou ${pasta(v.slug, v.com)}. O orçamento e as emendas dos órgãos que saíram estão lá, desde ${d.anos[0]}; os pedidos de convocação de antes continuam aqui.`
        : d.orc_em ? `Não tem orçamento próprio na lei: as despesas ficam no da ${esc(d.orc_em)}.` : '';
    return frase && `<p class="sub quem__fed">${frase}</p>`;
  }
  function numeros() {
    const a = d.ano, i = d.anos.indexOf(a), o = d.orc[a], e = d.em[a], c = d.nconv[a] || [0, 0];
    // a posição entre as pastas que têm o dado
    const lugar = (f, rot) => { const l = G.pastas.map(p => [p.slug, f(p) || 0]).filter(x => x[1] > 0), eu = l.find(x => x[0] === d.slug), p = eu && l.filter(x => x[1] > eu[1]).length + 1; return !eu ? '' : `${p === 1 ? rot[0] : p === l.length ? rot[2] : `${p}${rot[1]}`} de ${l.length}`; };
    const pago = (p, t) => p > 0 ? `${GV.fatia(p, t)} já pagos` : 'nada pago ainda';
    const mini = (f, fmt) => Q.mini(d.anos.map(x => f(x) || 0), fmt, d.anos, i);
    const lv = o && GV.livre(o.cat);
    return Q.regs([
      o && [`Orçamento de ${a}`, R(o.t[0]), mini(x => (d.orc[x] || { t: [0] }).t[0], R), `${lugar(p => ((p.orc || {})[a] || [])[0], ['O maior', 'º maior', 'O menor'])}, ${pago(o.t[2], o.t[0])}`],
      lv && lv[0] && [`${P.termo('discricionaria', 'Dinheiro livre')}`, R(lv[0]), mini(x => d.orc[x] ? GV.livre(d.orc[x].cat)[0] : 0, R), `${lugar(p => ((p.livre || {})[a] || [])[0], ['O maior', 'º maior', 'O menor'])}, ${GV.fatia(lv[0], o.t[0])} do orçamento`],
      e && [`Emendas empenhadas em ${a}`, R(e.t[1]), mini(x => (d.em[x] || { t: [0, 0] }).t[1], R), `${lugar(p => ((p.em || {})[a] || [])[1], ['O maior valor', 'º maior valor', 'O menor valor'])}, ${pago(e.t[2], e.t[1])}`],
      d.conv.length && [`Pedidos de convocação em ${a}`, n(c[0]), mini(x => (d.nconv[x] || [0])[0], n), c[0] ? `${lugar(p => ((p.conv || {})[a] || [])[0], ['O mais chamado', 'º mais chamado', 'O menos chamado'])}, em ${plural(c[1], 'assunto', 'assuntos')}` : `Nenhum em ${a}`]].filter(Boolean),
    `As colunas vão de ${d.anos[0]} a ${d.anos[d.anos.length - 1]}${o || e ? ', em valores da época' : ''}.`);
  }

  // ---------- resumo ----------
  const NATUREZA = { obrigatoria: 'é obrigatório', livre: 'é dinheiro livre', pac: 'é do Novo PAC', emendas: 'vem de emendas', financeira: 'é financeiro' };
  const composicao = (o, a, c = '') => { const [k, v] = Object.entries(o.cat).sort((x, y) => y[1][0] - x[1][0])[0]; return q(c, `${pc(100 * v[0] / o.t[0], 0)} do orçamento ${NATUREZA[k]}`, `Orçamento autorizado em ${a}, pela natureza do gasto`, GV.composicao(o.cat, o.t[0]) + (c ? Q.vai('orcamento', 'Ver o orçamento') : '')); };
  const autorDe = i => { const x = d.autores[i] || {}; return { ...x, foto: x.pid ? Q.av(Q.fotoPar(x.pid), x.n) : x.t === 'bancada' ? Q.avUf(x.uf) : Q.av('', x.n), quem: x.t === 'parlamentar' ? [part(x.partido), x.uf].filter(Boolean).join('-') : x.t === 'bancada' ? 'Bancada estadual' : x.t === 'comissao' ? 'Comissão' : '' }; };
  const linhaPedido = g => { const p = g.q.slice().sort((x, y) => y[2].localeCompare(x[2]))[0]; return `<li class="item"><span class="item__quando">${data(p[2])}</span><div class="item__o"><div class="dqt">${GV.assunto(g)}</div><p class="item__txt">${GV.assina(p)}. ${esc(d.situacoes[p[9]])}${g.q.length > 1 ? `, com mais ${plural(g.q.length - 1, 'pedido igual', 'pedidos iguais')}` : ''}</p></div></li>`; };
  // o que o Congresso espera da pasta, quem o ministro recebeu e para onde foi: cada número abre a aba dele
  function contato() {
    const [tot, venc] = GV.abertos(d.ric.grupos), ag = padraoAg(), [k, pess] = d.agenda[ag] || [], [v, ufs, paises] = d.viagens[ag] || [], volta = ag === d.ano ? '' : `&ano=${ag}`;
    const fato = (rot, valor, sub, aba) => `<a href="?id=${d.slug}&aba=${aba}"><span class="fatos__r">${rot}</span><span class="fatos__v"><strong>${valor}</strong></span><span class="sub">${sub}</span></a>`;
    const l = [Object.keys(d.ric.anos).length && fato('Requerimentos à espera de resposta', n(tot), venc ? GV.vencidos(venc) : tot ? 'todos no prazo' : 'nenhum em atraso', 'requerimentos'),
      k && fato(`Parlamentares recebidos em ${ag}`, n(pess), `em ${plural(k, 'reunião', 'reuniões')}`, `agenda${volta}`), v && fato(`Viagens a serviço em ${ag}`, n(v), aonde(ufs, paises), `agenda${volta}#viagens`)].filter(Boolean);
    return l.length ? `<div class="fatos fatos--k" style="--k:${l.length}">${l.join('')}</div>` : '';
  }
  const aonde = (ufs, paises) => ufs || paises ? `a ${lista([ufs && plural(ufs, 'estado', 'estados'), paises && plural(paises, 'país', 'países')].filter(Boolean))}` : '';
  function resumo() {
    const a = d.ano, o = d.orc[a], e = d.em[a], cn = d.cn, esp = d.ind.filter(x => x.sit === 'espera');
    const lv = o ? o.livre.filter(x => x[1] >= .01 * GV.livre(o.cat)[0]).slice(0, 5) : [];
    const dinheiro = fx(o && composicao(o, a, 't'),
      lv.length && Q.rec('livre', q('t', 'Para onde vai o dinheiro livre', `Os maiores programas de ${a}`, Q.bh(lv.map(x => [esc(x[0]), R(x[1]), x[1], x[3]]), lv[0][1]) + (o.livre.length > lv.length ? Q.vai('orcamento', `Ver os ${n(o.livre.length)} programas`, 'livre') : ''))),
      e && Q.rec('autores', q('t', 'Quem mais mandou emendas', `Valor empenhado em ${a}, com a parte já paga`, Q.rank(e.aut.slice(0, 5).map(([i, k, emp, pago]) => { const x = autorDe(i); return { foto: x.foto, nome: x.n || 'Autor não informado', part: x.t === 'parlamentar' ? x.quem : '', v: emp, pago, txt: R(emp), d: plural(k, 'emenda', 'emendas'), url: x.pid && '/parlamentar?id=' + encodeURIComponent(x.pid) }; })) + Q.vai('emendas', `Ver ${e.na > 5 ? `os ${n(e.na)} autores` : 'as emendas'}`, 'autores'))));
    const fila = cn ? [...cn.frente.map(prazo), ...cn.vetos.map(veto)].slice(0, 3) : [];
    const prazos = fila.length ? q('', 'No Congresso', `${lista([cn.frente.length && 'Prazos', cn.vetos.length && cn.frente.length < 3 && 'vetos'].filter(Boolean))} ${noTema()}`, `<ul class="itens">${fila.join('')}</ul>${Q.vai('congresso', `Ver ${lista([cn.frente.length && plural(cn.frente.length, 'prazo', 'prazos'), cn.vetos.length && plural(cn.vetos.length, 'veto', 'vetos'), 'as votações'].filter(Boolean))}`)}`) : '';
    const pedidos = d.conv.length ? q('', 'Últimos pedidos de convocação', 'De ministro, na Câmara e no Senado', `<ul class="itens">${d.conv.slice(0, 3).map(linhaPedido).join('')}</ul>${Q.vai('convocacoes', `Ver os ${n(GV.conta(d.conv))} pedidos`)}`) : '';
    const quemPede = pedidos && !prazos ? q('', 'Quem mais pede', `Pedidos por partido de quem assina primeiro, desde ${d.anos[0]}`, GV.porPartido(doPartido(), 6)) : '';
    const votadas = prazos && !pedidos && cn.ult.length ? q('', 'Últimas votações', `No Plenário, ${noTema()}`, `<ul class="vts">${cn.ult.slice(0, 2).map(votacao).join('')}</ul>${Q.vai('congresso', 'Ver as votações', 'votadas')}`) : '';
    const lig = d.ligadas;
    return contato() + dinheiro + fx(prazos, pedidos, votadas, quemPede) + Q.manchetes(d.manchetes, 'da pasta ou sobre ela')
      + (esp.length ? fx(q('i', `${plural(esp.length, 'indicação da pasta espera', 'indicações da pasta esperam')} o Senado`, 'Nomes que o Presidente indicou e que ainda dependem de votação', `<div id="esperaR"></div>${d.ind.length > esp.length || esp.length > 3 ? Q.vai('congresso', `Ver ${d.ind.length > esp.length ? `as ${n(d.ind.length)} indicações da pasta desde ${d.anos[0]}` : `as ${n(esp.length)}`}`, 'indicacoes') : ''}`)) : '')
      + (lig.length ? `<details class="mais mais--bloco" id="ligados"><summary>${lig.length === 1 ? 'O órgão ligado à pasta' : `Os ${n(lig.length)} órgãos ligados à pasta`}</summary><ul class="ligados">${lig.map(([nome, sigla]) => `<li>${esc(nome)}${sigla ? ` <span class="nada">${esc(sigla)}</span>` : ''}</li>`).join('')}</ul></details>` : '')
      + fonte(GV.juntas(o && d.fontes.orc, d.fontes.pastas, d.fontes.titulares, e && d.fontes.em, d.fontes.conv, d.fontes.cn));
  }

  // ---------- orçamento ----------
  function orcamento() {
    const a = anoDe(d.orc), o = d.orc[a], [at, , pago] = o.t, lv = GV.livre(o.cat), arq = `${d.slug}_${a}`, anos = d.anos.filter(x => d.orc[x]), fora = o.fora || [];
    return alto(`<b>${Rx(at)}</b> no orçamento de ${a}, ${pc(100 * pago / at, 0)} já pagos`, o.inv[0] ? `Para investimento, como obras e equipamentos: ${R(o.inv[0])}, ${pc(100 * o.inv[2] / o.inv[0], 0)} pagos` : '', botoes(d.orc, a, 'Ano do orçamento'))
      + fx(composicao(o, a), q('', 'Por programa', `${plural(o.prog.length, 'programa', 'programas')} em ${a}, do maior para o menor`, barras(o.prog, 6, 'Programa', `programas_${arq}`)))
      + fx(o.livre.length && q('', `${R(lv[0])} de dinheiro livre`, 'Gasto livre e Novo PAC, por programa', `<div id="livre">${barras(o.livre, 6, 'Programa', `dinheiro_livre_${arq}`)}</div>`),
        anos.length > 1 && q('', 'Ano a ano', 'Orçamento autorizado e a parte paga no ano, em valores da época', porAno(anos.map(x => [x, d.orc[x].t[0], d.orc[x].t[2]]), GV.AUT_PAGO, `Orçamento por ano: ${anos.map(x => `${x}, ${R(d.orc[x].t[0])}`).join('; ')}`)))
      + (o.uni.length || fora.length ? fx(o.uni.length && Q.rec('executa', q('', 'Quem executa', 'Órgãos e fundos com parte própria no orçamento da pasta', barras(o.uni, 6, 'Órgão ou fundo', `quem_executa_${arq}`))),
        fora.length && Q.rec('fora', q('', 'Fora do orçamento da pasta', 'O que ela administra e a lei põe em outros órgãos, como empréstimos e repasses obrigatórios', barras(fora, 6, 'O quê', `fora_do_orcamento_${arq}`)))) : '')
      + P.comoCalcula('O orçamento é o da lei, com os créditos e os cortes do ano, na divisão que ela faz entre os órgãos. “Pago no ano” não conta o que foi pago de anos anteriores. O dinheiro livre soma o gasto discricionário e o do Novo PAC. O ministério de cada número é o de hoje: o que mudou de pasta foi levado também para os anos anteriores.', 'ministerios')
      + fonte(d.fontes.orc);
  }

  // ---------- emendas ----------
  const TIPO_EM = { individual: 'Individuais', bancada: 'De bancada estadual', comissao: 'De comissão', relator: 'De relator-geral' };
  function emendas() {
    const a = anoDe(d.em), e = d.em[a], [k, emp, pago] = e.t, anos = d.anos.filter(x => d.em[x]), mx = Math.max(...e.acao.map(x => x[2]));
    return alto(`<b>${Rx(emp)}</b> empenhados em ${plural(k, 'emenda', 'emendas')} de ${a}, ${pc(100 * pago / emp, 0)} já pagos`, 'As transferências especiais não entram: vão direto ao caixa de estados e municípios, sem passar por ministério', botoes(d.em, a, 'Ano das emendas'))
      + fx(q('t', 'Quem indicou', 'Por tipo de emenda', Q.bh(Object.entries(e.tipo).sort((x, y) => y[1][1] - x[1][1]).map(([t, [i, v, p]]) => [`${TIPO_EM[t] || esc(t)}<span class="sub">${plural(i, 'emenda', 'emendas')}</span>`, R(v), v, p])) + Q.leg2(Q.EMP_PAGO)),
        q('t', 'Para quê', 'Ação do orçamento que recebeu', Q.abre(e.acao.length, 6, i => Q.bh(e.acao.slice(0, i).map(([nome, q0, v, p]) => [`${esc(nome)}<span class="sub">${plural(q0, 'emenda', 'emendas')}</span>`, R(v), v, p]), mx) + Q.leg2(Q.EMP_PAGO), { pe: Q.csv(`emendas_por_acao_${d.slug}_${a}`, [['Ação', x => x[0]], ['Emendas', x => x[1]], ['Empenhado (R$)', x => reaisCsv(x[2])], ['Já pago (R$)', x => reaisCsv(x[3])]], e.acao) })),
        anos.length > 1 && q('t', 'Ano a ano', 'Pelo ano da emenda, em valores da época', porAno(anos.map(x => [x, d.em[x].t[1], d.em[x].t[2]]), Q.EMP_PAGO, `Emendas empenhadas por ano: ${anos.map(x => `${x}, ${R(d.em[x].t[1])}`).join('; ')}`)))
      + fx(q('i', `${plural(e.na, 'autor', 'autores')} em ${a}`, e.na > e.aut.length ? `Os ${n(e.aut.length)} que mais mandaram` : 'Do maior valor empenhado para o menor', '<div id="autores"></div>'))
      + P.comoCalcula('São as emendas da página <a href="/emendas">Emendas</a>, na pasta que executa cada uma, pela ação do orçamento ou, quando ela não basta, pelo órgão que assinou o empenho. “Já pago” soma o que foi pago depois do ano da emenda. O valor pode mudar até o empenho ser encerrado.', 'emendas')
      + fonte(d.fontes.em);
  }
  function depoisEmendas() {
    const a = anoDe(d.em), e = d.em[a], l = e.aut.map(([i, k, emp, pago]) => ({ ...autorDe(i), k, emp, pago, pp: emp ? 100 * pago / emp : null }));
    P.tabela('#autores', {
      linhas: l, nomeCsv: `emendas_por_autor_${d.slug}_${a}`, ordenar: 'emp', dir: 'desc', limite: 10, passo: 40, noCelular: [6, 40], contagem: k => plural(k, 'autor', 'autores'),
      colunas: [{ id: 'n', rot: 'Autor', cls: 'larga', html: x => Q.pes(x.foto, Q.lPar(x.pid, x.n || 'Autor não informado'), esc(x.quem)) },
        { id: 'k', rot: 'Emendas', cls: 'n', ordem: 'desc', html: x => n(x.k) }, { id: 'emp', rot: 'Empenhado', cls: 'n', ordem: 'desc', html: x => `<span title="${P.reais(x.emp)}">${R(x.emp)}</span>` },
        { id: 'pp', rot: 'Já pago', cls: 'n col-barra', ordem: 'desc', html: x => GV.comBarra(x.pp) }],
      celular: x => Q.cel({ foto: x.foto, nome: Q.lPar(x.pid, x.n || 'Autor não informado'), sub: `${esc(x.quem)}${x.quem ? ', ' : ''}${plural(x.k, 'emenda', 'emendas')}`, v: R(x.emp), vs: x.pp == null ? '' : `${pc(x.pp, 0)} pago`, tr: Q.trilho(x.emp, l[0].emp, x.pago) }),
      csvColunas: [['Autor', x => x.n], ['Tipo', x => x.quem], ['Emendas', x => x.k], ['Empenhado (R$)', x => reaisCsv(x.emp)], ['Já pago (R$)', x => reaisCsv(x.pago)]].map(([rot, v], i) => ({ id: 'c' + i, rot, v })),
    });
  }

  // ---------- convocações ----------
  function convocacoes() {
    const tot = GV.conta(d.conv), pts = doPartido(), anos = d.anos.map(a => [a, (d.nconv[a] || [0, 0])[0], (d.nconv[a] || [0, 0])[0], `<b>${a}</b><br>${plural((d.nconv[a] || [0, 0])[0], 'pedido', 'pedidos')} em ${plural((d.nconv[a] || [0, 0])[1], 'assunto', 'assuntos')}`]);
    const sits = Object.keys(d.situacoes).map(s => [s, d.conv.reduce((k, g) => k + g.q.filter(p => p[9] === s).length, 0)]).filter(x => x[1]).sort((x, y) => y[1] - x[1]);
    return alto(`<b>${n(tot)}</b> ${tot === 1 ? 'pedido' : 'pedidos'} de convocação de ministro da pasta desde ${d.anos[0]}`, `Em ${plural(d.conv.length, 'assunto', 'assuntos')}. O pedido só vale depois de aprovado pela Casa ou pela comissão`)
      + fx(q('t', 'Por ano', 'Pedidos apresentados', Q.cols(anos, 150, { topo: n, alt: `Pedidos por ano: ${anos.map(x => `${x[0]}, ${n(x[1])}`).join('; ')}` })),
        pts.length ? Q.rec('partidos', q('t', 'Quem pede', 'Pedidos por partido de quem assina primeiro', GV.porPartido(pts, 6))) : '',
        Q.rec('situacoes', q('t', 'Em que pé estão', 'Última situação registrada pela Casa', Q.bh(sits.map(([s, v]) => [esc(d.situacoes[s]), `${n(v)} <span class="nada">${pc(100 * v / tot, 0)}</span>`, v])))))
      + fx(q('i', 'Os pedidos, um assunto por linha', 'O mesmo pedido feito em várias comissões, ou por vários autores, fica na mesma linha. O número abre a página oficial', '<div id="tConv"></div>'))
      + P.comoCalcula('A Câmara guarda só a última situação de cada requerimento: o que foi aprovado e depois arquivado, porque a reunião aconteceu ou o ano acabou, aparece como arquivado. O partido é o de quem assina primeiro, na época do pedido.', 'convocacoes')
      + fonte(d.fontes.conv);
  }

  // ---------- requerimentos de informação ----------
  function requerimentos() {
    const G = d.ric.grupos, [tot, venc] = GV.abertos(G), soma = i => Object.values(d.ric.anos).reduce((a, v) => a + v[i], 0), saem = soma(5), quem = GV.doPartido(G.flatMap(g => g.q));
    return alto(tot ? `O Congresso espera <b>${n(tot)}</b> ${tot === 1 ? 'resposta' : 'respostas'} da pasta${venc ? `, <b>${n(venc)}</b> com o prazo vencido` : tot === 1 ? ', ainda no prazo' : ', todas no prazo'}` : 'Nenhuma resposta à espera',
      `O ministro tem 30 dias para responder a um requerimento de informação${saem ? `. ${saem === 1 ? 'Mais um já foi aprovado na Câmara e ainda não chegou' : `Outros ${n(saem)} já foram aprovados na Câmara e ainda não chegaram`} ao ministério` : ''}`)
      + fx(q('t', 'Por ano', 'Requerimentos da Câmara à pasta', GV.porAnoResposta(d.ric.anos)), quem.length ? Q.rec('perguntam', q('t', 'Quem espera resposta', 'Por partido de quem assina primeiro', GV.porPartido(quem, 6))) : '')
      + (tot ? fx(q('i', 'Os que esperam resposta', 'Pela ordem do prazo, com os que venceram há mais de um ano no fim. Pedidos parecidos do mesmo autor ficam em uma linha. O número abre a página oficial', '<div id="tReq"></div>')) : '')
      + P.comoCalcula('Entram os requerimentos que a Câmara e o Senado já mandaram ao ministério e em que não registram a resposta, com o prazo que cada Casa anota. Um pedido antigo pode ter sido respondido sem que a Casa desse baixa: confira na página oficial. O partido é o de quem assina primeiro, na época do pedido.', 'requerimentos')
      + fonte(d.fontes.conv);
  }

  // ---------- agenda: quem o ministro recebeu e para onde foi ----------
  /* Sem ?ano=, vale o último ano que a agenda oficial cobre: em janeiro, o arquivo do ano novo ainda não saiu, e só haveria viagem para mostrar. */
  const anosAg = () => [...new Set([...Object.keys(d.agenda), ...Object.keys(d.viagens)])].sort(), padraoAg = () => { const l = anosAg(); return l.includes(d.ano_ag) ? d.ano_ag : l[l.length - 1]; }, anoAg = () => { const a = P.param('ano'); return anosAg().includes(a) ? a : padraoAg(); };
  let chegou = false;
  async function agenda() {
    const a = anoAg(), cx = el('cAg'), [k, pess, todas] = d.agenda[a] || [0, 0, 0], [v, ufs, paises, custo] = d.viagens[a] || [0, 0, 0, 0];
    let A, V;
    try { [A, V] = await Promise.all([k ? json(`governo/agenda/${a}.json`) : null, v ? json(`governo/viagens/${a}.json`) : null]); } catch (e) { P.falha(cx, e, 'a agenda deste ministério'); return; }
    if (a !== anoAg()) return;
    const L = A ? A.linhas.filter(l => l[2] === d.slug) : [], W = V ? V.linhas.filter(l => l[2] === d.slug) : [], est = GV.lugares(W, true), pai = GV.lugares(W, false);
    cx.innerHTML = alto(k ? `<b>${n(k)}</b> ${k === 1 ? 'reunião' : 'reuniões'} com <b>${n(pess)}</b> ${pess === 1 ? 'parlamentar' : 'parlamentares'} em ${a}` : `Nenhuma reunião com parlamentar em ${a}`,
        `${todas ? `Entre ${plural(todas, 'reunião ou audiência', 'reuniões e audiências')} da agenda oficial do ministro` : 'Pela agenda oficial do ministro'}${A && a === d.ano_ag ? `, até ${data(A.ate)}` : ''}`, `<div class="ord" role="group" aria-label="Ano da agenda">${anosAg().reverse().map(x => `<button type="button" data-ano="${x}" aria-pressed="${x === a}">${x}</button>`).join('')}</div>`)
      + (k ? fx(q('', 'De que partidos', 'Reuniões com alguém do partido e quantos dele foram recebidos', GV.quadroBancadas(GV.porBancada(A, L))), Q.rec('recebidos', q('', 'Quem mais foi recebido', `Reuniões em ${a}`, GV.quadroRecebidos(A, GV.recebidos(A, L))))) + fx(q('i', 'Reunião a reunião', 'Da mais nova à mais antiga, com o assunto que o gabinete escreveu', '<div id="tAg"></div>')) : '')
      + (v ? `<div id="viagens">${fx(q('', `<b>${n(v)}</b> ${v === 1 ? 'viagem' : 'viagens'} a serviço em ${a}`, `${P.maiuscula(aonde(ufs, paises))}${custo > 0 ? `, com ${R(custo)} em diárias, passagens e outros gastos` : ''}. Não conta a ida do ministro para casa`, est.length ? GV.quadroLugares(est) : GV.quadroLugares(pai)), est.length && pai.length ? Q.rec('paises', q('', 'No exterior', 'Viagens que passaram por cada país', GV.quadroLugares(pai))) : '')}${fx(q('i', 'Viagem a viagem', 'Da mais nova à mais antiga, com o motivo que o órgão registrou', '<div id="tVi"></div>'))}</div>` : '')
      + P.comoCalcula(['As reuniões e as audiências são as da agenda oficial (e-Agendas) com deputado federal ou senador entre os participantes; eventos e cerimônias ficam de fora. O partido é o de hoje. Se a pasta trocou de ministro no ano, a lista diz quem recebeu.', 'As viagens são as do Portal da Transparência, já realizadas, sem a ida do ministro para a cidade onde mora, que a lei autoriza pagar e que o painel reconhece pelo motivo escrito.'], 'agendas')
      + fonte(GV.juntas(k && d.fontes.agenda, v && d.fontes.viagens));
    if (k) GV.reunioes('#tAg', A, L, { nomeCsv: `reunioes_${d.slug}_${a}` });
    if (v) GV.viagens('#tVi', V, W, { nomeCsv: `viagens_${d.slug}_${a}` });
    P.recolhe(el('ficha'));
    // quem chega pelo número de viagens do resumo: a lista só existe depois de carregada
    if (location.hash === '#viagens' && !chegou) { chegou = true; P.irParaAncora(); }
  }

  // ---------- Congresso ----------
  const faltam = k => k < 0 ? `venceu há ${plural(-k, 'dia', 'dias')}` : k === 0 ? 'vence hoje' : k === 1 ? 'vence amanhã' : `faltam ${n(k)} dias`;
  const item = (quando, tit, apelido, txt) => `<li class="item${quando ? '' : ' item--sem-quando'}">${quando ? `<span class="item__quando">${quando}</span>` : ''}<div class="item__o"><div class="item__tit">${tit}</div>${apelido ? `<p class="item__nome">${esc(apelido)}</p>` : ''}<p class="item__txt"><span class="dqt">${txt}</span></p></div></li>`;
  function prazo([tipo, chave, rot, fim, , apelido, ementa]) {
    const k = P.faltam(fim);
    return item(fim ? `${data(fim)}<br><b${k <= 3 ? ' class="atencao"' : ''}>${faltam(k)}</b>` : 'Sem data', `${lProp(chave, rot)} <span class="andou">${tipo === 'mp' ? 'Fim da validade' : 'Sanção ou veto'}</span>`, apelido, P.doQueTrata(RES, chave, ementa));
  }
  // o veto não votado em 30 dias tranca a pauta do Congresso (Constituição, art. 66, § 6º)
  const veto = ([, , rot, desde, , assunto, ementa, tranca, url]) => item(desde ? `${data(desde)}<br><span>${tranca ? 'tranca a pauta' : 'passa a trancar'}</span>` : 'Sem data', url ? `<a class="ext" href="${esc(url)}" target="_blank" rel="noopener">${esc(rot)}</a>` : esc(rot), assunto, `<span class="ementa">Ementa:</span> ${esc(ementa || '')}`);
  const projeto = ([, chave, rot, , , apelido, ementa, sit, ult]) => item('', lProp(chave, rot), apelido, `${P.doQueTrata(RES, chave, ementa)}</span><span class="sub">${esc(P.frase(sit || ''))}${ult ? `, ${data(ult)}` : ''}`);
  const itens = (l, k, f, pe) => Q.abre(l.length, k, i => `<ul class="itens">${l.slice(0, i).map(f).join('')}</ul>`, { passo: 20, rotulo: `Mostrar mais ${n(Math.min(20, l.length - k))}`, pe });
  const porTema = (u, rot) => d.temas.length === 1 ? `<a class="ver" href="${u}${d.temas[0][0]}">${rot}</a>` : `<span class="sub">${rot}: ${d.temas.map(([k, t]) => `<a class="liga" href="${u}${k}">${esc(t)}</a>`).join(', ')}</span>`;
  const votacao = v => Q.votoProjeto(v, { tipos: d.cn.tipos, txt: P.doQueTrata(RES, v.prop, v.ementa), quando: `${CASA[v.casa]}, ${data(v.data)}`, fim: v.fim, abre: v.mais && v.prop ? `<a class="lnk filhas" href="/proposicao?id=${encodeURIComponent(v.prop)}">mais ${plural(v.mais, 'votação', 'votações')} do mesmo projeto</a>` : '' });
  function congresso() {
    const c = d.cn, esp = d.ind.filter(x => x.sit === 'espera'), dec = d.ind.filter(x => x.sit !== 'espera'), nv = c && Object.values(c.nv).reduce((a, x) => a + x, 0);
    const linha = votacao, prz = c && c.frente.length, vet = c && c.vetos.length;
    return (!c ? '' : alto(`${lista([prz && `<b>${n(prz)}</b> ${prz === 1 ? 'prazo a vencer' : 'prazos a vencer'}`, vet && `<b>${n(vet)}</b> ${vet === 1 ? 'veto' : 'vetos'}`, `<b>${n(nv)}</b> ${nv === 1 ? 'votação' : 'votações'} no Plenário desde ${Object.keys(c.nv)[0]}`].filter(Boolean))}`, `${d.temas.length > 1 ? 'Temas' : 'Tema'} ${temas()}. O tema é o que a Câmara dá a cada proposição; a ligação dele com a pasta é nossa`)
        + fx(q('', prz ? 'Próximos prazos' : 'Nenhum prazo a vencer', 'Medidas provisórias em vigor e projetos à espera de sanção ou veto', `<div id="frente">${c.frente.length ? itens(c.frente, 4, prazo) : ''}</div>`),
          Q.rec('vetos', q('', vet ? 'Vetos à espera do Congresso' : 'Nenhum veto à espera', vet ? 'Desde quando cada um tranca a pauta da sessão conjunta' : '', vet ? itens(c.vetos, 4, veto) : '')))
        + fx(c.ult.length && q('g', 'Últimos projetos votados', 'No Plenário das duas Casas, com a votação que mais decidiu cada um', `<ul class="vts" id="votadas">${c.ult.map(linha).join('')}</ul>${porTema('/congresso/votacoes?tema=', 'Ver todas as votações')}`),
          q('p', 'Voto com o governo', `Média de votos iguais à orientação dele desde ${d.anos[0]} e em quantas votações ele venceu`, '<div id="noTema"><p class="sub">Carregando…</p></div>'))
        + (c.projetos.length ? fx(Q.rec('projetos', q('i', plural(c.projetos.length, 'projeto em andamento', 'projetos em andamento'), 'Com movimento recente ou no caminho do Plenário, do que andou por último ao mais antigo', itens(c.projetos, 5, projeto, porTema('/congresso/proposicoes?tema=', 'Abrir em Projetos'))))) : ''))
      + (d.ind.length ? `<div id="indicacoes">${esp.length ? fx(q('i', `${plural(esp.length, 'indicação espera', 'indicações esperam')} o Senado`, 'Nomes que o Presidente indicou e que ainda dependem de votação', '<div id="espera"></div>')) : ''}${dec.length ? fx(q('i', `${plural(dec.length, 'indicação já decidida', 'indicações já decididas')}`, 'Pelo Senado, desde 2023. O voto do Plenário é secreto: a fonte traz só o placar', '<div id="tInd"></div>')) : ''}</div>` : '')
      + fonte(GV.juntas(c && d.fontes.cn, d.ind.length && d.fontes.ind));
  }
  async function depoisCongresso() {
    const esp = d.ind.filter(x => x.sit === 'espera'), dec = d.ind.filter(x => x.sit !== 'espera'), cx = el('noTema');
    if (esp.length) GV.espera('#espera', esp, coleta(), `indicacoes_a_espera_${d.slug}`);
    if (dec.length) GV.indicacoes('#tInd', dec, { nomeCsv: `indicacoes_${d.slug}` });
    if (!cx) return;
    try {
      const D = await TM.carrega(), casas = Object.keys(CASA), do_ = (c, t) => TM.soma(D.casas[c].temas[t] || {});
      const cel = (c, x) => x.v ? `${pc(x.x, 0)}<span class="sub">${x.r ? `venceu ${n(x.g)} de ${n(x.r)}` : plural(x.v, 'votação', 'votações')}</span>` : '<span class="nada">Sem votação</span>';
      cx.innerHTML = Q.tq([['Tema'], ['Câmara', 1], ['Senado', 1]], [...d.temas.map(([k, t]) => [esc(t), ...casas.map(c => cel(c, do_(c, k)))]), ['Todos os temas', ...casas.map(c => cel(c, do_(c, TM.TODAS)))]]) + '<a class="ver" href="/congresso/votacoes?aba=temas">Comparar os temas</a>';
    } catch (e) { cx.innerHTML = '<p class="sub">A comparação por tema não está disponível nesta atualização.</p>'; }
  }
  // ---------- publicações ----------
  async function publicacoes() {
    const cx = el('cPu');
    let D;
    try { D = await json(`governo/publicacoes/${d.slug}.json`); } catch (e) { P.falha(cx, e, 'as publicações'); return; }
    const p = D.portal || {}, k = D.itens.length, portal = t => `<a class="ext" href="${esc(p.url)}" target="_blank" rel="noopener">${t}</a>`;
    const origem = p.de === 'funag' ? `O portal do Itamaraty não permite leitura automática. Estes são os livros da ${portal('Fundação Alexandre de Gusmão')}, ligada a ele.` : p.de === 'justica' ? `O ministério ainda não tem portal próprio: estas saíram na área de segurança pública do ${portal('portal da Justiça')}.` : '';
    const vazio = p.sit === 'falha' || !p.url ? `O portal do ministério não respondeu à leitura do painel.${p.url ? ` Veja as publicações ${portal('na página dele')}.` : ''}` : p.sit === 'lendo' ? `O acervo do ${portal('portal do ministério')} ainda está sendo lido. As publicações entram nas próximas atualizações.` : `O painel não achou estudo, relatório, cartilha ou outra publicação desde ${D.desde} no ${portal('portal do ministério')}.`;
    const nota = k ? [p.atraso && p.em && `O portal não respondeu na última leitura: a lista é a de ${data(p.em)}.`, p.sit === 'lendo' && 'O acervo do portal ainda está sendo lido: publicações mais antigas entram nas próximas atualizações.'].filter(Boolean).join(' ') : '';
    cx.innerHTML = fx(q('i', k ? `<b>${n(k)}</b> ${k === 1 ? 'publicação' : 'publicações'} ${k >= D.limite ? 'mais recentes' : `desde ${D.desde}`}` : 'Publicações', k ? `${origem || `Estudos, relatórios, cartilhas e outros documentos do ${portal('portal do ministério')}.`} A capa abre o documento.` : '', k ? `<div id="pub"></div>${nota ? `<p class="fonte">${nota}</p>` : ''}` : `<p class="vazio">${vazio}</p>`))
      + P.comoCalcula(GV.METODO, 'publicacoes') + P.fonte(D.fonte, p.de === 'funag' ? '' : GV.CREDITO);
    if (k) GV.publicacoes('#pub', D, { nomeCsv: `publicacoes_${d.slug}` });
  }
  const coleta = () => String(d.fontes.ind.atualizado_em).slice(0, 10);

  // ---------- montagem ----------
  async function iniciar() {
    const id = P.param('id'), alvo = el('ficha');
    if (!/^[a-z0-9-]+$/.test(id || '')) { alvo.innerHTML = '<p class="vazio">Escolha um ministério <a href="/governo">na lista</a>.</p>'; return; }
    try { [d, G, RES] = await Promise.all([json(`governo/${id}.json`), json('governo.json'), P.resumosDe('governo'), P.glossario()]); } catch (e) { P.falha(alvo, e, 'a ficha deste ministério', { registro: 'governo/', titulo: 'Ministério não encontrado', procure: 'Escolha um ministério <a href="/governo">na lista</a>.' }); return; }
    document.title = `${d.nome} · ${P.CFG.nome}`;
    alvo.className = 'fch';
    const lig = d.ligadas.length;
    alvo.innerHTML = `<section class="cabf"><div class="trilha"><a href="/governo">Governo</a><a href="/governo#lista">Ministérios</a></div><span id="acoes"></span>
      <h1 class="cabf__nome">${esc(d.nome)}</h1><p class="cabf__sub">${esc(d.sigla)}${lig ? `, com <a class="liga" href="#ligados" data-ligados>${plural(lig, 'órgão ligado', 'órgãos ligados')}</a>` : ''}</p>
      <div class="abre"><div>${quem()}</div><div>${numeros()}</div></div></section>`;
    P.acoes('ministerio', d.slug, d.curto);
    const temOrc = Object.keys(d.orc).length, temEm = Object.keys(d.em).length, abas = { '': 'Resumo' }, notas = { '': 'O principal, numa tela' };
    if (temOrc) { abas.orcamento = 'Orçamento'; notas.orcamento = `${R(d.orc[anoDe(d.orc)].t[0])} em ${anoDe(d.orc)}`; }
    if (temEm) { abas.emendas = 'Emendas'; notas.emendas = `${R(d.em[anoDe(d.em)].t[1])} em ${anoDe(d.em)}`; }
    if (d.conv.length) { abas.convocacoes = 'Convocações'; notas.convocacoes = `${n(GV.conta(d.conv))} desde ${d.anos[0]}`; }
    if (Object.keys(d.ric.anos).length) { const [k, v] = GV.abertos(d.ric.grupos); abas.requerimentos = 'Requerimentos'; notas.requerimentos = v ? plural(v, 'vencido', 'vencidos') : k ? `${n(k)} à espera` : 'Nenhum à espera'; }
    if (anosAg().length) { const a = anoAg(), k = (d.agenda[a] || [0])[0]; abas.agenda = 'Agenda'; notas.agenda = k ? plural(k, 'reunião', 'reuniões') : plural((d.viagens[a] || [0])[0], 'viagem', 'viagens'); }
    if (d.cn || d.ind.length) { abas.congresso = 'Congresso'; notas.congresso = d.cn ? 'Prazos e votações' : plural(d.ind.length, 'indicação', 'indicações'); }
    if (d.pub) { abas.publicacoes = 'Publicações'; notas.publicacoes = d.pub.n ? `${n(d.pub.n)} com capa e link` : 'Nenhuma lida'; }
    const corpo = { '': resumo, orcamento: () => `<div id="cOrc">${orcamento()}</div>`, emendas: () => `<div id="cEm">${emendas()}</div>`, convocacoes, requerimentos, agenda: () => '<div id="cAg"><p class="carregando carregando--alto">Carregando a agenda…</p></div>', congresso, publicacoes: () => '<div id="cPu"><p class="carregando carregando--alto">Carregando as publicações…</p></div>' };
    const depois = { '': () => { const l = d.ind.filter(x => x.sit === 'espera'); if (l.length) GV.espera('#esperaR', l, coleta(), null, 3); }, emendas: depoisEmendas, convocacoes: () => GV.pedidos('#tConv', d.conv, { orgaos: d.orgaos, situacoes: d.situacoes, nomeCsv: `convocacoes_${d.slug}` }),
      requerimentos: () => { if (d.ric.grupos.length) GV.respostas('#tReq', d.ric.grupos, { hoje: d.hoje, nomeCsv: `requerimentos_${d.slug}` }); }, agenda, congresso: depoisCongresso, publicacoes };
    P.abasDaFicha(alvo, { abas, notas, corpo: k => corpo[k](), depois: k => depois[k] && depois[k](), onde: Object.fromEntries([['livre', 'orcamento'], ['autores', 'emendas'], ['frente', 'congresso'], ['votadas', 'congresso'], ['indicacoes', 'congresso'], ['viagens', 'agenda'], ['ligados', '']].filter(x => x[1] in abas)) });
    alvo.addEventListener('click', ev => {
      const b = ev.target.closest('[data-ano]');
      if (ev.target.closest('[data-ligados]')) { ev.preventDefault(); const x = el('ligados'); el('aba-resumo').click(); x.open = true; x.scrollIntoView({ block: 'center' }); }
      if (!b) return;
      const cx = b.closest('#cOrc,#cEm,#cAg').id, padrao = cx === 'cAg' ? padraoAg() : d.ano;
      // sem ?ano=, cada aba abre no ano dela: só fica fora do endereço o ano que é o de todas
      P.params({ ano: b.dataset.ano === padrao && padrao === d.ano ? '' : b.dataset.ano });
      if (el('cOrc')) el('cOrc').innerHTML = orcamento();
      if (el('cEm')) { el('cEm').innerHTML = emendas(); depoisEmendas(); }
      P.recolhe(alvo);
      Promise.resolve(el('cAg') && agenda()).then(() => { const novo = el(cx).querySelector(`[data-ano="${b.dataset.ano}"]`); if (novo) novo.focus({ preventScroll: true }); });
    });
    P.irParaAncora();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
