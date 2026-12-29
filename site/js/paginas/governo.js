/* Área Governo. Três abas: os ministérios numa tabela só, com o orçamento, as emendas e os pedidos de convocação do ano; os pedidos de
   convocação, um assunto por linha; e as indicações que esperam ou já passaram pelo Senado. Quem está à frente de cada pasta vem do
   registro oficial: a troca de ministro entra pela atualização dos dados (tratamento/pastas.py). */
(function () {
  'use strict';
  const { esc, json, data, reaisCsv, fonte } = P, { n, R, Rx, pc, q, fx, plural, part } = Q;
  const el = id => document.getElementById(id), guarda = {}, uma = u => guarda[u] || (guarda[u] = json(u));
  const limpa = s => P.semAcento(s).trim(), lista = l => l.length > 1 ? l.slice(0, -1).join(', ') + ' e ' + l[l.length - 1] : l[0];
  const espera = o => `<p class="carregando carregando--alto">Carregando ${o}…</p>`;
  const anosDe = (anos, eu, rotulo) => `<div class="ord" role="group" aria-label="${rotulo}">${anos.slice().reverse().map(a => `<button type="button" data-ano="${a}" aria-pressed="${a === eu}">${a}</button>`).join('')}</div>`;

  // ---------- os ministérios ----------
  async function ministerios(alvo, vale) {
    const D = await uma('governo.json');
    if (!vale()) return;
    const L = D.pastas, pedido = P.param('ano'), ano = D.anos.includes(pedido) ? pedido : D.ano, trocas = L.filter(GV.muda), ficam = L.filter(p => p.anuncio && p.anuncio.fica).length;
    const so = trocas.length && P.param('troca') === '1', posse = D.assume && GV.dia(D.assume);
    const soma = k => L.reduce((a, p) => a.map((x, i) => x + (((p[k] || {})[ano] || [])[i] || 0)), [0, 0, 0]), orc = soma('orc'), lv = soma('livre'), em = soma('em'), ped = D.pedidos[ano] || [0, 0];
    const fato = (rot, v, sub, ir) => `<a href="${ir}"><span class="fatos__r">${rot}</span><span class="fatos__v"><strong>${v}</strong></span><span class="sub">${sub}</span></a>`;
    const fatos = [fato('Dinheiro livre', R(lv[0], 0), `${pc(100 * lv[0] / orc[0], 0)} do total, ${pc(100 * lv[2] / lv[0], 0)} pagos`, '#livre'),
      fato('Emendas empenhadas', R(em[1]), em[1] ? `${pc(100 * em[2] / em[1], 0)} já pagos` : 'nenhuma ainda', `/emendas${ano === D.ano ? '' : '?ano=' + ano}`),
      fato('Pedidos de convocação', n(ped[0]), `em ${plural(ped[1], 'assunto', 'assuntos')}`, `?aba=convocacoes${ano === D.ano ? '' : '&ano=' + ano}`),
      D.ind.n && fato('Indicações à espera', n(D.ind.espera), 'de autoridades, no Senado', '?aba=indicacoes'),
      trocas.length && fato(`Trocas em ${posse}`, n(trocas.length), `${n(ficam)} continuam no cargo`, so ? '?#lista' : '?troca=1#lista')].filter(Boolean);
    const alto = `<section class="fx"><div class="q i"><div class="topo-l"><h2><b>${Rx(orc[0])}</b> no orçamento dos ministérios em ${ano}, ${pc(GV.pago(orc), 0)} já pagos</h2>${anosDe(D.anos, ano, 'Ano do orçamento')}</div>
      <div class="fatos fatos--k" style="--k:${fatos.length}">${fatos.join('')}</div></div></section>`;

    // de que é feito e onde está o que não é obrigatório
    const cat = D.cat[ano], livres = L.filter(p => (p.livre || {})[ano]).sort((a, b) => b.livre[ano][0] - a.livre[ano][0]), tres = livres.slice(0, 3);
    const obrig = 100 * cat.obrigatoria[0] / orc[0], maior = p => { const [t, , , nome, v] = p.livre[ano]; return `${pc(100 * v / t, 0)} em ${esc(nome)}`; };
    const quadros = `<div id="livre">${fx(q('', `${pc(obrig, 0)} do orçamento tem destino obrigatório`, `Orçamento autorizado dos ministérios em ${ano}, pela natureza do gasto`, GV.composicao(cat, orc[0])),
      q('', `${esc(lista(tres.map(p => p.curto)))} têm ${pc(100 * tres.reduce((a, p) => a + p.livre[ano][0], 0) / lv[0], 0)} do dinheiro livre`, 'Gasto livre e Novo PAC de cada ministério, com o maior destino dele',
        Q.abre(livres.length, 6, k => Q.bh(livres.slice(0, k).map(p => [`${Q.lk(`/ministerio?id=${p.slug}&aba=orcamento`, esc(p.curto))}<span class="sub">${maior(p)}</span>`, R(p.livre[ano][0]), p.livre[ano][0], p.livre[ano][2]]), livres[0].livre[ano][0]), { pe: Q.csv(`dinheiro_livre_${ano}`, [['Ministério', p => p.curto], ['Autorizado (R$)', p => reaisCsv(p.livre[ano][0])], ['Empenhado (R$)', p => reaisCsv(p.livre[ano][1])], ['Pago no ano (R$)', p => reaisCsv(p.livre[ano][2])], ['Maior destino', p => p.livre[ano][3]], ['Maior destino (R$)', p => reaisCsv(p.livre[ano][4])]], livres) })))}</div>`;

    // pasta anunciada que o cadastro oficial ainda não tem
    const N = D.novas, novas = N.length ? `<p class="fonte">${N.length === 1 ? 'Uma pasta anunciada ainda não existe no cadastro oficial e entra' : `${['Duas', 'Três', 'Quatro'][N.length - 2] || n(N.length)} pastas anunciadas ainda não existem no cadastro oficial e entram`} na lista depois de ${N.length === 1 ? 'criada' : 'criadas'}: ${lista(N.map(x => `${esc(x.nome)}, com ${Q.lPar(x.pid, x.titular)}`))} (<a class="ext" href="${esc(N[0].url)}" target="_blank" rel="noopener">${esc(N[0].fonte)}</a>, ${data(N[0].data)}).</p>` : '';
    alvo.innerHTML = alto + `<div id="lista">${fx(q('i', `${so ? `As ${n(trocas.length)} trocas marcadas para ${posse}` : `${n(L.length)} ministérios e órgãos com status de ministério`}`, `Orçamento, emendas e pedidos de convocação de ${ano}. O nome abre a ficha.`,
      `${trocas.length ? `<div class="ord" role="group" aria-label="Quais ministérios"><button type="button" data-so="" aria-pressed="${!so}">Todos</button><button type="button" data-so="1" aria-pressed="${!!so}">Com troca em ${posse}</button></div>` : ''}<div id="t"></div>${novas}`))}</div>${quadros}
      ${P.comoCalcula(['O orçamento é o da lei, com os créditos e os cortes do ano, na divisão que ela faz entre os órgãos; “pago no ano” não conta o que foi pago de anos anteriores. Ficam fora o que a lei põe em órgãos sem ministro, como a dívida pública, os repasses obrigatórios a estados e municípios e as aposentadorias dos servidores.', 'As emendas são as da página Emendas, na pasta que executa cada uma; as transferências especiais vão direto ao caixa de estados e municípios e não são de ministério nenhum.', `Quem está à frente vem do registro oficial de agendas da Controladoria-Geral da União${D.registro_em ? `, lido em ${data(D.registro_em)}` : ''}.${D.anuncios_ate ? ` As trocas são as anunciadas pelo governo até ${data(D.anuncios_ate)}; onde não há anúncio, só o nome atual aparece.${trocas.some(p => GV.passou(p.anuncio)) ? ' O registro pode levar alguns dias para trazer quem tomou posse.' : ''}` : ''}`], 'ministerios')}
      ${fonte(GV.juntas(D.fontes.orc, D.fontes.pastas, D.fontes.titulares, D.fontes.em, D.fontes.conv, D.fontes.ind))}`;

    const v = (p, k, i) => (((p[k] || {})[ano]) || [])[i] ?? null, link = (p, aba) => `/ministerio?id=${p.slug}${aba ? '&aba=' + aba : ''}`;
    const dono = p => `${GV.titular(p.titular)}${p.anuncio ? `. ${GV.anuncio(p)}` : ''}`;
    const semOrc = p => `<span class="nada">${p.orc_em ? 'No da Presidência' : 'Sem orçamento próprio'}</span>`;
    const verba = p => v(p, 'orc', 0) == null ? semOrc(p) : `<span title="${P.reais(v(p, 'orc', 0))}">${R(v(p, 'orc', 0))}</span>${p.orc_em ? `<span class="sub">no do ${esc(p.orc_em)}</span>` : ''}`;
    const emenda = p => v(p, 'em', 1) ? `<a href="${link(p, 'emendas')}">${R(v(p, 'em', 1))}</a><span class="sub">${pc(100 * v(p, 'em', 2) / v(p, 'em', 1), 0)} pagos</span>` : '<span class="nada">—</span>';
    const convoca = p => v(p, 'conv', 0) ? `<a href="${link(p, 'convocacoes')}">${n(v(p, 'conv', 0))}</a><span class="sub">${plural(v(p, 'conv', 1), 'assunto', 'assuntos')}</span>` : '<span class="nada">—</span>';
    const pp = p => GV.pago((p.orc || {})[ano]);
    P.tabela('#t', {
      linhas: so ? trocas : L, nomeCsv: `ministerios_${ano}`, ordenar: 'orc', dir: 'desc', limite: 60, noCelular: [12, 40], contagem: k => plural(k, 'ministério', 'ministérios'),
      colunas: [
        { id: 'curto', rot: 'Ministério', cls: 'larga', html: p => `<a href="${link(p)}"><b class="apl">${esc(p.curto)}</b></a><span class="sub">${dono(p)}</span>` },
        { id: 'orc', rot: 'Orçamento', cls: 'n', ordem: 'desc', v: p => v(p, 'orc', 0), html: verba },
        { id: 'pp', rot: 'Pago no ano', cls: 'n col-barra', ordem: 'desc', v: pp, html: p => GV.comBarra(pp(p)) },
        { id: 'livre', rot: 'Dinheiro livre', cls: 'n', ordem: 'desc', v: p => v(p, 'livre', 0), html: p => v(p, 'livre', 0) ? R(v(p, 'livre', 0)) : '<span class="nada">—</span>' },
        { id: 'em', rot: 'Emendas', cls: 'n', ordem: 'desc', v: p => v(p, 'em', 1), html: emenda },
        { id: 'conv', rot: 'Convocações', cls: 'n', ordem: 'desc', v: p => v(p, 'conv', 0), html: convoca }],
      celular: p => Q.cel({ nome: `<a href="${link(p)}">${esc(p.curto)}</a>`, sub: dono(p), v: v(p, 'orc', 0) == null ? '' : R(v(p, 'orc', 0)), vs: pp(p) == null ? (p.orc_em ? 'na Presidência' : '') : `${pc(pp(p), 0)} pago`, tr: pp(p) == null ? '' : Q.trilho(pp(p), 100),
        pe: [v(p, 'em', 1) && `${R(v(p, 'em', 1))} em emendas`, v(p, 'conv', 0) && plural(v(p, 'conv', 0), 'pedido de convocação', 'pedidos de convocação')].filter(Boolean).join(', ') }),
      csvColunas: [['Ministério', p => p.curto], ['Nome oficial', p => p.nome], ['Sigla', p => p.sigla], ['À frente', p => (p.titular || {}).nome], ['Desde', p => (p.titular || {}).desde], ['Anunciado', p => p.anuncio && p.anuncio.nome], ['Posse', p => GV.muda(p) ? p.anuncio.assume : ''], ['Orçamento na lei', p => p.orc_em || ''],
        ['Autorizado (R$)', p => reaisCsv(v(p, 'orc', 0))], ['Empenhado (R$)', p => reaisCsv(v(p, 'orc', 1))], ['Pago no ano (R$)', p => reaisCsv(v(p, 'orc', 2))], ['Livre e Novo PAC (R$)', p => reaisCsv(v(p, 'livre', 0))],
        ['Emendas', p => v(p, 'em', 0)], ['Emendas empenhadas (R$)', p => reaisCsv(v(p, 'em', 1))], ['Emendas já pagas (R$)', p => reaisCsv(v(p, 'em', 2))], ['Pedidos de convocação', p => v(p, 'conv', 0)], ['Assuntos dos pedidos', p => v(p, 'conv', 1)]].map(([rot, f], i) => ({ id: 'c' + i, rot, v: f })),
    });
    alvo.onclick = ev => {
      const a = ev.target.closest('[data-ano]'), s = ev.target.closest('[data-so]'), f = ev.target.closest('a[href="#livre"],a[href$="#lista"]');
      if (f) { ev.preventDefault(); if (f.hash === '#lista' && !so) { P.params({ troca: 1 }); desenha().then(() => el('lista').scrollIntoView()); } else el(f.hash.slice(1)).scrollIntoView(); return; }
      if (!a && !s) return;
      P.params(a ? { ano: a.dataset.ano === D.ano ? '' : a.dataset.ano } : { troca: s.dataset.so });
      desenha().then(() => { const b = alvo.querySelector(a ? `[data-ano="${a.dataset.ano}"]` : `[data-so="${s.dataset.so}"]`); if (b) b.focus({ preventScroll: true }); });
    };
  }

  // ---------- pedidos de convocação ----------
  async function convocacoes(alvo, vale) {
    const D = await uma('governo/convocacoes.json');
    if (!vale()) return;
    const anos = Object.keys(D.por_ano), ult = anos[anos.length - 1], PADRAO = { ano: '', pasta: '', casa: '', situacao: '', partido: '', q: '' };
    const partidos = [...new Set(D.grupos.flatMap(g => g.q.map(p => p[5])).filter(Boolean))].sort((a, b) => part(a).localeCompare(part(b), 'pt-BR')), op = (v, t) => `<option value="${esc(v)}">${esc(t)}</option>`;
    alvo.innerHTML = `<form class="filtros" id="f">
        <label class="campo"><span>Ano</span><select class="sel" name="ano">${anos.slice().reverse().map(a => `<option value="${a === ult ? '' : a}">${a}</option>`).join('')}<option value="todos">${anos[0]} a ${ult}</option></select></label>
        <label class="campo"><span>Ministério</span><select class="sel" name="pasta"><option value="">Todos</option>${Object.entries(D.pastas).map(([s, t]) => op(s, t)).join('')}</select></label>
        <label class="campo"><span>Casa</span><select class="sel" name="casa"><option value="">As duas</option><option value="c">Câmara</option><option value="s">Senado</option></select></label>
        <label class="campo"><span>Situação</span><select class="sel" name="situacao"><option value="">Todas</option>${Object.entries(D.situacoes).map(([s, t]) => op(s, t)).join('')}</select></label>
        <label class="campo"><span>Partido de quem pediu</span><select class="sel" name="partido"><option value="">Todos</option>${partidos.map(p => op(p, part(p))).join('')}</select></label>
        <label class="campo campo--larga"><span>Assunto ou autor</span><input class="inp" name="q" type="search" placeholder="Palavra ou nome"></label>
        <button class="lnk" type="button" id="limpa">Limpar filtros</button></form>
      <div id="graf"></div><div id="listaConv">${fx(q('i', 'Um assunto por linha', 'O mesmo pedido feito em várias comissões, ou por vários autores, conta uma vez só. O número abre a página oficial.', '<div id="t"></div>'))}</div>
      ${P.comoCalcula(['A Câmara, o Senado e as comissões podem convocar ministro para prestar informações sobre um assunto definido; faltar sem justificativa é crime de responsabilidade (Constituição, art. 50). O pedido só vale depois de aprovado, e o colegiado pode trocá-lo por um convite, que não obriga. Da Câmara entram os requerimentos que ela registra como convocação de ministro; do Senado, os que convocam o titular de uma pasta.', 'A Câmara guarda só a última situação de cada requerimento: o que foi aprovado e depois arquivado, porque a reunião aconteceu ou o ano acabou, aparece como arquivado. Por isso não há aqui um total de aprovados. O partido é o de quem assina primeiro, na época do pedido.'], 'convocacoes')}
      ${fonte(D.fonte)}`;
    const form = el('f'), ler = () => Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()]));
    Object.keys(PADRAO).forEach(k => { form.elements[k].value = P.param(k, ''); });
    if (form.elements.ano.selectedIndex < 0) form.elements.ano.value = '';
    let tab = null;
    const pinta = () => {
      const f = ler(), b = limpa(f.q), a = f.ano || ult, rot = a === 'todos' ? `de ${anos[0]} a ${ult}` : `em ${a}`;
      const passa = (g, p) => (!f.casa || p[0] === f.casa) && (!f.situacao || p[9] === f.situacao) && (!f.partido || p[5] === f.partido) && (!b || limpa(`${g.s || g.e} ${p[4]} ${p[1]}`).includes(b));
      const gs = D.grupos.filter(g => (a === 'todos' || g.a === a) && (!f.pasta || (g.p || []).includes(f.pasta))).map(g => ({ ...g, q: g.q.filter(p => passa(g, p)) })).filter(g => g.q.length);
      const tot = GV.conta(gs), mapa = fn => Object.entries(gs.reduce((m, g) => { fn(g).forEach(([k, v]) => { const x = m[k] = m[k] || [0, 0]; x[0] += v; x[1]++; }); return m; }, {})).sort((x, y) => y[1][0] - x[1][0]);
      const frase = tot ? `<p class="frase"><b>${n(tot)}</b> ${tot === 1 ? 'pedido' : 'pedidos'} de convocação ${rot}${f.pasta ? ` ao titular de ${esc(D.pastas[f.pasta])}` : ''}, em ${plural(gs.length, 'assunto', 'assuntos')}</p>` : Q.nada('Nenhum pedido com estes filtros.');
      el('listaConv').hidden = !tot;
      if (tot) {
        const pastas = mapa(g => (g.p || []).map(s => [s, g.q.length])), pts = Object.entries(gs.flatMap(g => g.q).reduce((m, p) => (p[5] && (m[p[5]] = (m[p[5]] || 0) + 1), m), {})).sort((x, y) => y[1] - x[1]);
        const sits = Object.keys(D.situacoes).map(s => [s, gs.reduce((k, g) => k + g.q.filter(p => p[9] === s).length, 0)]).filter(x => x[1]).sort((x, y) => y[1] - x[1]);
        el('graf').innerHTML = frase + Q.curto(fx(!f.pasta && pastas.length > 1 ? q('t', 'Ministérios mais chamados', 'Pedidos, com o número de assuntos', Q.abre(pastas.length, 8, k => Q.bh(pastas.slice(0, k).map(([s, [v, x]]) => [Q.lk(`/ministerio?id=${s}&aba=convocacoes`, esc(D.pastas[s])), `${n(v)} <span class="nada">${plural(x, 'assunto', 'assuntos')}</span>`, v]), pastas[0][1][0]))) : '',
          pts.length && !f.partido ? Q.rec('partidos', q('t', 'Quem pede', 'Pedidos por partido de quem assina primeiro', GV.porPartido(pts))) : '',
          !f.situacao ? Q.rec('situacoes', q('t', 'Em que pé estão', 'Última situação registrada pela Casa', Q.bh(sits.map(([s, v]) => [esc(D.situacoes[s]), `${n(v)} <span class="nada">${pc(100 * v / tot, 0)}</span>`, v])))) : ''));
        P.recolhe(alvo);
      } else el('graf').innerHTML = frase;
      const nomeCsv = `convocacoes_${a === 'todos' ? `${anos[0]}_a_${ult}` : a}`;
      if (tab) tab.redesenhar(gs, nomeCsv); else tab = GV.pedidos('#t', gs, { ...D, nomeCsv });
    };
    const muda = () => { P.params(ler()); pinta(); };
    form.oninput = form.onchange = muda; form.onsubmit = ev => ev.preventDefault();
    el('limpa').onclick = () => { Object.keys(PADRAO).forEach(k => { form.elements[k].value = ''; }); muda(); };
    P.filtros(form);
    pinta();
  }

  // ---------- indicações ao Senado ----------
  async function indicacoes(alvo, vale) {
    const D = await uma('governo/indicacoes.json');
    if (!vale()) return;
    const I = D.itens, esp = I.filter(x => x.sit === 'espera').sort((a, b) => a.data.localeCompare(b.data)), dec = I.filter(x => x.sit !== 'espera'), em = String(D.fonte.atualizado_em).slice(0, 10), desde = I.reduce((a, x) => x.data < a ? x.data : a, '9999').slice(0, 4);
    const votadas = l => l.filter(x => ['aprovada', 'rejeitada'].includes(x.sit) && x.quando), meio = l => l.length ? Math.round(Q.mediana(l.map(x => GV.dias(x.data, x.quando)))) : null;
    const gr = Object.keys(GV.GRUPOS).map(k => [k, votadas(dec.filter(x => x.g === k))]).filter(x => x[1].length).sort((a, b) => b[1].length - a[1].length), geral = meio(votadas(dec));
    const anos = [...new Set(dec.map(x => x.data.slice(0, 4)))].sort().reverse(), PADRAO = { grupo: '', situacao: '', ano: '', q: '' }, op = ([v, t]) => `<option value="${v}">${esc(t)}</option>`;
    alvo.innerHTML = `${fx(q('g', esp.length ? `<b>${n(esp.length)}</b> ${esp.length === 1 ? 'indicação espera' : 'indicações esperam'} o Senado` : 'Nenhuma indicação à espera do Senado',
        esp.length ? `Da que espera há mais tempo à mais nova, até ${data(em)}` : 'Todas as mensagens com nome de autoridade já foram decididas.', esp.length ? '<div id="esperaI"></div>' : ''),
      q('p', `O Senado leva ${n(geral)} dias para decidir`, `Na indicação do meio, entre as ${n(votadas(dec).length)} votadas desde ${desde}. Por grupo:`, Q.bh(gr.map(([k, l]) => [`${GV.GRUPOS[k]}<span class="sub">${plural(l.length, 'votada', 'votadas')}</span>`, plural(meio(l), 'dia', 'dias'), meio(l)]))))}
      <div id="decididas">${fx(q('i', `${n(dec.length)} já decididas desde ${desde}`, 'O voto do Plenário é secreto: a fonte traz só o placar', `<form class="filtros" id="f">
        <label class="campo"><span>Grupo</span><select class="sel" name="grupo"><option value="">Todos</option>${Object.entries(GV.GRUPOS).map(op).join('')}</select></label>
        <label class="campo"><span>Situação</span><select class="sel" name="situacao"><option value="">Todas</option>${Object.entries(GV.SITUACAO).filter(([k]) => dec.some(x => x.sit === k)).map(op).join('')}</select></label>
        <label class="campo"><span>Ano da mensagem</span><select class="sel" name="ano"><option value="">Todos</option>${anos.map(a => op([a, a])).join('')}</select></label>
        <label class="campo campo--larga"><span>Nome ou cargo</span><input class="inp" name="q" type="search" placeholder="Nome, país ou órgão"></label><button class="lnk" type="button" id="limpa">Limpar filtros</button></form><div id="t"></div>`))}</div>
      ${P.comoCalcula('O Presidente indica ao Senado chefes de missão diplomática, dirigentes de agências, do Banco Central e de outros órgãos, ministros de tribunais superiores e o procurador-geral da República (Constituição, art. 52, III e IV, e leis de cada órgão). Entram as mensagens com o nome de quem foi indicado; a comissão faz a sabatina e o Plenário vota. O prazo conta da chegada da mensagem à decisão.', 'indicacoes')}
      ${fonte(D.fonte)}`;
    if (esp.length) GV.espera('#esperaI', esp, em, 'indicacoes_a_espera');
    const form = el('f'), ler = () => Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()]));
    Object.keys(PADRAO).forEach(k => { form.elements[k].value = P.param(k, ''); });
    let tab = null;
    const pinta = () => { const f = ler(), b = limpa(f.q), l = dec.filter(x => (!f.grupo || x.g === f.grupo) && (!f.situacao || x.sit === f.situacao) && (!f.ano || x.data.startsWith(f.ano)) && (!b || limpa(`${x.nome} ${x.cargo} ${x.ementa || ''} ${x.orgao || ''}`).includes(b))); if (tab) tab.redesenhar(l); else tab = GV.indicacoes('#t', l, { pastas: D.pastas, nomeCsv: 'indicacoes_ao_senado' }); };
    const muda = () => { P.params(ler()); pinta(); };
    form.oninput = form.onchange = muda; form.onsubmit = ev => ev.preventDefault();
    el('limpa').onclick = () => { Object.keys(PADRAO).forEach(k => { form.elements[k].value = ''; }); muda(); };
    P.filtros(form);
    pinta();
  }

  // ---------- montagem ----------
  const ABAS = { '': [ministerios, 'os ministérios'], convocacoes: [convocacoes, 'os pedidos de convocação'], indicacoes: [indicacoes, 'as indicações'] };
  const FILTROS = ['ano', 'troca', 'pasta', 'casa', 'situacao', 'partido', 'q', 'grupo'];
  let vez = 0;
  async function desenha() {
    const aba = P.param('aba', '') in ABAS ? P.param('aba', '') : '', eu = ++vez, vale = () => eu === vez, alvo = el('governo');
    if (alvo.dataset.aba !== aba) { alvo.innerHTML = espera(ABAS[aba][1]); alvo.onclick = null; alvo.dataset.aba = aba; }
    try { await ABAS[aba][0](alvo, vale); } catch (e) { if (vale()) P.falha(alvo, e, ABAS[aba][1]); }
  }
  document.addEventListener('DOMContentLoaded', () => {
    el('governo').className = 'fch';
    P.aoTrocarAba(aba => { P.params({ ...Object.fromEntries(FILTROS.map(k => [k, ''])), aba }); desenha(); });
    desenha().then(() => P.irParaAncora && P.irParaAncora());
  });
})();
