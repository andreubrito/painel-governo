/* Página da cidade, pensada para preparar a conversa com o prefeito (decisão do André de 22/12/2026): o alto traz a foto, o
   partido, o mapa e quatro números; abaixo, quatro abas (?aba=): resumo, política, dinheiro e programas.
   As frases do resumo são montadas aqui, por regra fixa, com os números das abas; nenhum texto é gerado por IA.
   Emenda paga já está dentro dos repasses: os dois números nunca são somados. Votos e emendas ficam lado a lado, sem índice. */
(function () {
  'use strict';
  const { esc, json, num, pct, reais, data, lParl, lPart, lEst, fonte } = P;
  const { R, val, qtd, cifra, dado } = F;

  const SITUACAO = { eleito: 'Eleição de 2024', suplementar: 'Eleição suplementar', vice: 'Vice que assumiu o cargo', vice_exercicio: 'Vice em exercício, com o titular afastado', interino: 'Interino', outro: 'Assumiu depois da eleição' };
  const GRAU = { A: 'ato assinado no diário oficial ou matéria lida, com a data', B: 'dois cadastros ou mais com o mesmo nome', C: 'um cadastro só; uma troca das últimas semanas pode ainda não aparecer' };
  // "2026-10-14" → "14/10/2026"; "2026-10" → "10/2026"
  const quando = d => !d ? '' : d.length >= 10 ? data(d) : d.split('-').reverse().join('/');
  const comPartido = (nome, part) => `${esc(nome)}${part ? ` (${lPart(part)})` : ''}`;

  const NORONHA = '2605459', BRASILIA = '5300108';
  // "eleito", "eleita" ou, sem o gênero declarado ao TSE, "eleito(a)"
  const gen = (mulher, m, f) => mulher === true ? f : mulher === false ? m : `${m}(a)`;

  // ---------- o alto da página ----------
  // quem governa: [rótulo, nome, partido, frase]. A frase diz como chegou ao cargo; sem confirmação, quem foi eleito
  function quemGoverna(m) {
    const n = m.no_cargo, p = m.prefeito || {};
    if (m.id === BRASILIA) return ['Governo', 'Distrito Federal', null, `Brasília não elege prefeito. Os números do governo estão na ${lEst('DF', 'página do Distrito Federal')}.`];
    if (m.id === NORONHA) return ['Administração', 'Distrito estadual', null, `Fernando de Noronha não elege prefeito: é administrado pelo governo de ${lEst('PE', 'Pernambuco')}.`];
    const titular = p.nome ? `${esc(p.urna || p.nome)} (${esc(p.partido)})` : '';
    const el = gen(p.mulher, 'eleito', 'eleita'), El = P.maiuscula(el);
    if (!n) return p.nome ? [`${gen(p.mulher, 'Prefeito', 'Prefeita')} ${el} em ${p.data.slice(0, 4)}`, p.urna || p.nome, p.partido, 'É o resultado da eleição: falta conferir quem está no cargo hoje.'] : ['Prefeitura', 'Sem informação', null, 'O arquivo do TSE não traz prefeito eleito neste município.'];
    if (n.situacao === 'a_confirmar') return ['Prefeitura', 'A confirmar', null, `${p.nome ? `${El} em ${data(p.data)}: ${titular}. ` : ''}Ainda não há fonte que confirme quem está no cargo hoje.`];
    const pref = gen(n.mulher, 'Prefeito', 'Prefeita'), desde = n.desde ? ` em ${quando(n.desde)}` : '';
    const como = {
      eleito: () => `${gen(n.mulher, 'Eleito', 'Eleita')} em ${data(p.data || '2024-10-06')}.`,
      suplementar: () => `${gen(n.mulher, 'Eleito', 'Eleita')} em eleição suplementar${p.suplementar ? `, em ${data(p.data)}` : ''}.`,
      vice: () => `Vice ${gen(n.mulher, 'eleito', 'eleita')} em ${(p.data || '2024').slice(0, 4)}, assumiu${desde}${titular ? ` no lugar de ${titular}` : ''}.`,
      vice_exercicio: () => `Vice no exercício do cargo${n.desde ? ` desde ${quando(n.desde)}` : ''}${titular ? `, com o afastamento de ${titular}` : ''}.`,
      interino: () => `No cargo de forma interina${n.desde ? ` desde ${quando(n.desde)}` : ''}${titular ? `. ${El} em ${data(p.data)}: ${titular}` : ''}.`,
      outro: () => `Assumiu${desde || ' depois da eleição'}${titular ? `. ${El} em ${data(p.data)}: ${titular}` : ''}.`,
    }[n.situacao];
    const rotulo = n.situacao === 'interino' ? `${pref} ${gen(n.mulher, 'interino', 'interina')}` : n.situacao === 'vice_exercicio' ? `${pref} em exercício` : pref;
    return [rotulo, n.nome, n.partido, como ? como() : ''];
  }
  function praca(m, ref) {
    const [rot, nome, part, frase] = quemGoverna(m), n = m.no_cargo || {}, [pos, de] = m.pos_pop || [0, 0], c = m.contorno;
    const lugar = de > 1 ? `${pos === 1 ? 'a mais populosa' : `a ${num(pos)}ª mais populosa`} das ${num(de)} cidades ${P.deUf(m.uf)}` : '';
    const sub = m.capital ? `Capital${lugar ? ', ' + lugar : ''}` : P.maiuscula(lugar) + (m.imediata && m.imediata !== m.nome ? `${lugar ? ', na' : 'Na'} região imediata de ${esc(m.imediata)}` : '');
    return `<div class="praca${c ? '' : ' praca--sem-forma'}" style="${P.corpo(m.nome)}">
      <div class="praca__alto"><div class="trilha"><a href="/estados">Estados e municípios</a><a href="/estado?uf=${m.uf}">${P.bandeira(m.uf)}${esc(m.uf_nome)}</a><span id="acoes"></span></div>
        <h1>${esc(m.nome)}</h1><p class="praca__sub">${sub}</p></div>
      ${c ? `<div class="praca__forma"><svg viewBox="0 0 ${c.w} ${c.h}" role="img" aria-label="Contorno do município: ${m.area ? num(Math.round(m.area)) + ' km²' : esc(m.nome)}"><path class="cont" d="${c.d}"/></svg></div>` : ''}
      <div class="praca__quem">${n.foto ? `<img class="arco" src="${n.foto}" width="161" height="225" alt="${esc(nome)}">` : ''}<div class="praca__txt"><span>${rot}</span><b>${esc(nome)}</b>${part ? `<a class="placa" href="/partido?sigla=${encodeURIComponent(part)}">${esc(part)}</a>${n.partido && !n.partido_atual ? '<small class="placa-nota">partido na eleição</small>' : ''}` : ''}<p>${frase}</p></div></div>
      <div class="praca__mapa" id="mapaUf"></div></div>`;
  }
  function numeros(m, ref) {
    const j = ref.rep ? ref.rep.anos.indexOf(ref.rep.ano_cheio) : -1, emAno = m.em && m.em.anos.find(x => x[0] === ref.ano);
    const xs = [m.pop && [num(m.pop), `habitantes em ${ref.ibge.pop}, IBGE`], m.pib && m.pop && [F.inteiro(m.pib / m.pop), `PIB por habitante em ${ref.ibge.pib}, IBGE`],
      m.rep && j >= 0 && [R(m.rep.total[j]), `repasses da União em ${ref.rep.ano_cheio}, CGU`], ref.em && [R(emAno ? emAno[1] : 0), `emendas empenhadas em ${ref.ano}, CGU`]].filter(Boolean);
    return `<dl class="numeros${xs.length < 4 ? ` numeros--${xs.length}` : ''}">${xs.map(([v, r]) => `<div><dt>${r}</dt><dd>${v}</dd></div>`).join('')}</dl>`;
  }

  // ---------- resumo: um assunto por linha, com o caminho para a aba ----------
  const cadeiras = m => { const n = {}; (m.vereadores || []).forEach(v => { n[v[1]] = (n[v[1]] || 0) + 1; }); return Object.entries(n).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'pt-BR')); };
  const doPac = t => String(t).replace(/^Novo PAC - /, '').replace(/ - OGU$/, '').replace(/^Cidades Sustentáveis e Resilientes - /, '');
  function conversa(m, ref) {
    const its = [], g = m.prog || {}, v = m.v26 || {}, vs = m.vereadores || [], p = m.prefeito || {}, n = m.no_cargo;
    const [, nome, part, frase] = quemGoverna(m);
    if (n && n.situacao !== 'a_confirmar') its.push(['Quem governa', `${esc(nome)}${part ? ` (${esc(part)})` : ''}. ${frase}${n.obs ? ` ${esc(n.obs)}` : ''}`, 'politica']);
    else if (p.nome || n) its.push(['Quem governa', n ? `A confirmar. ${frase}` : `${esc(nome)} (${esc(part)}). ${frase}`, 'politica']);
    if (vs.length) {
      const cs = cadeiras(m), iguais = cs.filter(c => c[1] === cs[0][1]), um = vs[0];
      its.push(['Câmara municipal', `${iguais.length > 1 ? `${F.lista(iguais.map(c => esc(c[0])))} têm ${num(cs[0][1])} ${cs[0][1] === 1 ? 'cadeira' : 'cadeiras'} cada um, de ${num(vs.length)}` : `O partido com mais cadeiras é ${esc(cs[0][0])}: ${num(cs[0][1])} de ${num(vs.length)}`}.${um[2] ? ` Nome mais votado: ${esc(um[0])} (${esc(um[1])}), com ${num(um[2])} votos.` : ''}`, 'politica']);
    }
    const primeiro = x => [x.c[0], 100 * x.c[0][2] / x.total];
    if (v.presidente1) {
      const [c, q] = primeiro(v.presidente2 || v.presidente1), gov = v.governador2 || v.governador1, g1 = gov && primeiro(gov);
      its.push(['Urnas de 2026', `Para presidente, ${esc(c[0])} (${esc(c[1])}) teve ${pct(q)} dos votos em candidatos no ${v.presidente2 ? '2º' : '1º'} turno.${g1 ? ` Para governador, ${esc(g1[0][0])} (${esc(g1[0][1])}) teve ${pct(g1[1])} no ${v.governador2 ? '2º' : '1º'} turno.` : ''}`, 'politica']);
    }
    if (ref.rep && m.rep) {
      const j = ref.rep.anos.indexOf(ref.rep.ano_cheio), u = m.rep.total.length - 1;
      its.push(['Repasses da União', `${R(m.rep.total[j])} em ${ref.rep.ano_cheio}${m.pop ? `, ou ${F.inteiro(m.rep.total[j] / m.pop)} por habitante` : ''}.<span id="posRep"></span>${j < u ? ` Em ${ref.rep.anos[u]}, ${R(m.rep.total[u])} até agora.` : ''}`, 'dinheiro']);
    }
    if (ref.em) {
      const e = m.em, x = e && e.anos.find(y => y[0] === ref.ano), y = e && e.anos.find(z => z[0] === ref.ano - 1), au = e && e.autores[0];
      its.push(['Emendas', !e ? `Nenhum empenho de emenda para o município desde ${ref.em.anos[0]}.` : `${R(x ? x[1] : 0)} empenhados em ${ref.ano}${y ? `, contra ${R(y[1])} em ${ref.ano - 1}` : ''}.${au && au[5] > 0 ? ` Quem mais destinou desde ${ref.em.anos[0]}: ${esc(au[0])}${au[3] ? ` (${esc(au[3])})` : ''}, ${R(au[5])}.` : ''}`, 'dinheiro']);
    }
    if (ref.pac && m.id !== BRASILIA) its.push(['Novo PAC', g.pac ? `${num(g.pac.n)} ${g.pac.n === 1 ? 'proposta da prefeitura selecionada' : 'propostas da prefeitura selecionadas'}, ${R(g.pac.valor)} ${g.pac.n === 1 ? `para ${esc(doPac(g.pac.lista[0][1]))}` : `no total. A de maior valor: ${esc(doPac(g.pac.lista[0][1]))}, ${R(g.pac.lista[0][4])}`}.` : 'Nenhuma proposta da prefeitura selecionada.', 'programas']);
    if (ref.mcmv && g.mcmv && g.mcmv.ogu) its.push(['Minha Casa, Minha Vida', `${num(g.mcmv.ogu.uh)} moradias subsidiadas contratadas desde 2009, ${num(g.mcmv.ogu.entregues)} já entregues.`, 'programas']);
    if (ref.bf && g.bf) its.push(['Bolsa Família', `${num(g.bf.familias)} famílias em ${F.mesAno(ref.bf.meses[ref.bf.meses.length - 1])}${m.pop ? `, com ${pct(100 * g.bf.pessoas / m.pop, 0)} da população` : ''}. ${R(g.bf.valor)} pagos no mês.`, 'programas']);
    if (ref.mm && g.mm && g.mm[0]) its.push(['Mais Médicos', `${num(g.mm[1])} ${g.mm[1] === 1 ? 'médico em atividade' : 'médicos em atividade'}, de ${num(g.mm[0])} ${g.mm[0] === 1 ? 'vaga ativa' : 'vagas ativas'}.`, 'programas']);
    return its;
  }
  function abaResumo(m, ref) {
    const cs = cadeiras(m), topo = cs.slice(0, 6), e = m.em, semPref = m.id === BRASILIA || m.id === NORONHA;
    const ids = ['municipios', 'eleicoes', 'transferencias', 'empenhos', 'novo_pac', 'mcmv', 'bolsa_familia', 'mais_medicos', 'mapas'];
    return `<div class="lado-a-lado"><section aria-labelledby="hConv"><h2 id="hConv">${semPref ? 'A cidade em resumo' : `Para a conversa com ${m.no_cargo && m.no_cargo.mulher ? 'a prefeita' : 'o prefeito'}`}</h2>
        <dl class="conversa">${conversa(m, ref).map(([r, t, a]) => `<div><dt>${r}</dt><dd>${t} <button type="button" data-ir="${a}">Ver ${ABAS[a].toLowerCase()}</button></dd></div>`).join('')}</dl></section>
      <div>${ref.em && e ? `<section><h2>Emendas por ano</h2>${P.colunasAno(e.anos.map(x => [x[0], x[1], R(x[1]).replace('R$ ', '')]), `Emendas empenhadas para o município: ${e.anos.map(x => `${x[0]}, ${R(x[1])}`).join('; ')}`)}<p class="nota">Empenhado em cada ano, em reais.</p></section>` : ''}
        ${cs.length ? `<section class="abaixo"><h2>Cadeiras na Câmara municipal</h2>${P.barras(topo.map(([p, n]) => [lPart(p), n]))}${cs.length > topo.length ? `<p class="nota">Os ${num(topo.length)} maiores de ${num(cs.length)} partidos.</p>` : ''}</section>` : ''}
        <section class="abaixo"><h2>A cidade</h2><dl class="dados">${dado('Área', m.area ? num(Math.round(m.area)) + ' km²' : null)}${dado('Densidade', m.densidade ? `${num(m.densidade)} hab./km²` : null)}${dado('PIB', m.pib ? `${R(m.pib)} em ${ref.ibge.pib}` : null)}${dado('Censo 2022', m.censo ? num(m.censo) + ' habitantes' : null)}${dado('Região imediata', esc(m.imediata))}${dado('Região intermediária', esc(m.intermediaria))}</dl></section></div></div>
      <p class="nota">Frases montadas por regra fixa, com os números das outras abas. Emenda paga já está dentro dos repasses.${m.pib == null ? ' O IBGE ainda não publicou o PIB deste município.' : ` PIB por habitante: PIB de ${ref.ibge.pib} dividido pela população de ${ref.ibge.pop}.`}${m.no_cargo && m.no_cargo.foto ? ' Foto: candidatura de 2024, TSE.' : ''}</p>${F.fontes(ref, ids)}`;
  }

  // Quem está no cargo hoje, sempre com a fonte e a data; sem confirmação, "a confirmar" com o motivo. O eleito fica ao lado.
  function secaoPrefeitura(m, ref) {
    const n = m.no_cargo, p = m.prefeito || {};
    if (!n) return '';
    const certo = n.situacao !== 'a_confirmar';
    const daEleicao = p.nome ? `<dl class="dados">${dado(`Eleito em ${data(p.data)}${p.suplementar ? ', em eleição suplementar' : ''}`, comPartido(p.nome, p.partido))}${p.vice ? dado('Vice na chapa', comPartido(p.vice, p.vice_partido)) : ''}</dl>` : '<p class="vazio">O arquivo do TSE não traz prefeito eleito neste município.</p>';
    const notaPartido = !n.partido_fonte ? '' : n.partido_url ? `<a href="${esc(n.partido_url)}" target="_blank" rel="noopener">${esc(n.partido_fonte)}</a>, em ${quando(n.partido_data)}`
      : n.partido_atual ? `${esc(n.partido_fonte)}${n.partido_data ? `, desde ${quando(n.partido_data)}` : ''}` : `${esc(n.partido_fonte)}; pode ter mudado`;
    const hoje = certo ? `<dl class="dados">${dado('No cargo', esc(n.nome_completo))}${dado('Partido', n.partido ? `${lPart(n.partido)} <small class="dados__nota">${notaPartido}</small>` : notaPartido ? `Não encontrado <small class="dados__nota">${notaPartido}</small>` : 'Não informado nas fontes')}${dado('Situação', SITUACAO[n.situacao])}${n.desde ? dado('Desde', quando(n.desde)) : ''}</dl>
        ${n.obs ? `<p class="nota" style="color:var(--ink)">${esc(n.obs)}</p>` : ''}
        ${n.substituto ? `<p class="nota">${esc(n.substituto.nome)} assinou como prefeito em exercício em ${quando(n.substituto.data)}. Substituição curta, por férias ou viagem, não muda quem está no cargo. <a href="${esc(n.substituto.url)}" target="_blank" rel="noopener">Ver o diário</a></p>` : ''}
        ${n.processo ? `<p class="nota">No noticiário, em ${quando(n.processo.data)}: <a href="${esc(n.processo.url)}" target="_blank" rel="noopener">${esc(n.processo.titulo)}</a></p>` : ''}
        <p class="nota"><b>Confirmado por:</b> ${n.fontes.map(x => `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.nome)}</a>${x.data ? ` (${quando(x.data)})` : ''}`).join(' · ')}.${n.grau ? ` <b>Grau de prova ${n.grau}:</b> ${GRAU[n.grau]}.` : ''}</p>`
      : `<p class="msg" style="margin-top:12px"><b>A confirmar.</b> ${esc(n.motivo)}</p><p class="nota">O nome só aparece aqui com uma fonte que confirme quem está no cargo. Ao lado, o resultado da eleição.</p>`;
    return `<section class="bloco" id="prefeitura"><div class="bloco__top"><h2>Prefeitura</h2><span class="contagem">${certo ? `quem está no cargo, conferido em ${quando(n.conferido_em)}` : 'quem está no cargo: a confirmar'}</span></div>
      <div class="colunas"><div><h3>No cargo hoje</h3>${hoje}</div><div><h3>Na eleição</h3>${daEleicao}</div></div>
      <p class="nota">Não existe cadastro público de prefeitos em exercício. O painel cruza eleição, cadastros, diários oficiais, sites das prefeituras e imprensa. <a href="/sobre#prefeitos">Como é feito</a></p>${F.fontes(ref, ['eleicoes', 'prefeitos_tse', 'cadsuas', 'digisus', 'diarios_municipais', 'sites_prefeituras', 'noticias_prefeitos'])}</section>`;
  }

  function secaoRepasses(m, ref) {
    const r = m.rep;
    if (!ref.rep) return '<section class="bloco" id="repasses"><div class="bloco__top"><h2>Repasses da União</h2></div><p class="vazio">Fonte indisponível nesta atualização. Veja a <a href="/dados">saúde dos dados</a>.</p></section>';
    if (!r) return `<section class="bloco" id="repasses"><div class="bloco__top"><h2>Repasses da União</h2></div><p class="vazio">O Portal da Transparência não registra repasse a este município desde ${ref.rep.anos[0]}.</p>${fonte(ref.fontes.transferencias)}</section>`;
    const j = ref.rep.anos.indexOf(ref.rep.ano_cheio);
    return `<section class="bloco" id="repasses"><div class="bloco__top"><h2>Repasses da União</h2><span class="contagem">o que a União pagou à prefeitura e aos fundos municipais</span></div>
      <div class="cifras">${cifra(R(r.total[j]), `pagos em ${ref.rep.ano_cheio}, o último ano completo`)}${m.pop ? cifra(F.inteiro(r.total[j] / m.pop), `por habitante em ${ref.rep.ano_cheio}, com a população de ${ref.ibge.pop}`) : ''}${j < r.total.length - 1 ? cifra(R(r.total[r.total.length - 1]), `pagos em ${ref.rep.anos[r.total.length - 1]}${ref.rep.incompletos.length ? ' até agora*' : ' até agora'}`) : ''}</div>
      <div class="colunas colunas--tab" style="margin-top:22px"><div><div id="tRep"></div></div><div><h3>Mês a mês</h3><div class="grafico" id="gRep" role="img" aria-label="Repasses mês a mês, constitucionais e demais"></div></div></div>
      <h3 style="margin-top:26px">Por ação do orçamento</h3><div id="tRepAcoes"></div>
      <p class="nota">${F.avisoMeses(ref)} <b>As emendas já pagas estão dentro destes valores</b>, nos grupos Saúde, Transferências especiais e outros: não some com a seção de emendas. O Bolsa Família vai direto às famílias e também não está aqui.${m.rep_outros && m.rep_outros[j] ? ` Fora da conta: ${R(m.rep_outros[j])} pagos em ${ref.rep.ano_cheio} a entidades, universidades e empresas com sede no município, que não são receita da prefeitura.` : ''}${F.temNegativo(r) ? ' ' + F.NEGATIVO : ''} <a href="/sobre#municipios">Método</a></p>${fonte(ref.fontes.transferencias)}</section>`;
  }

  function secaoEmendas(m, ref) {
    if (!ref.em) return '';
    const e = m.em;
    const topo = `<section class="bloco" id="emendas"><div class="bloco__top"><h2>Emendas para o município</h2><span class="contagem">empenhos e pagamentos de ${ref.em.anos[0]} a ${data(ref.em.ate)}, pela data do documento</span></div>`;
    if (!e) return `${topo}<p class="vazio">Nenhum empenho ou pagamento de emenda com aplicação neste município no período.</p>${fonte(ref.fontes.empenhos)}</section>`;
    return `${topo}
      <div class="cifras">${e.anos.slice().reverse().map(([a, emp]) => cifra(R(emp), `empenhado em ${a}`)).join('')}${cifra(R(e.anos.reduce((s, x) => s + x[2], 0)), `pago desde ${ref.em.anos[0]}`)}</div>
      <div class="colunas colunas--tab" style="margin-top:22px"><div><h3>Autores das emendas</h3><div id="tAutores"></div></div><div><h3>Áreas</h3><div id="tAreas"></div></div></div>
      <h3 style="margin-top:26px">Últimos empenhos</h3><div id="tUlt"></div>
      <p class="nota">Empenho é a reserva do dinheiro para a despesa; o pagamento vem depois, às vezes anos depois. O arquivo não desconta empenho anulado. Entra o que a fonte diz que será aplicado no município, inclusive por entidade ou pelo estado; emenda sem município identificado aparece só na <a href="/estado?uf=${m.uf}#emendas">ficha do estado</a>. Partido: o atual. <a href="/emendas?aba=municipios&uf=${m.uf}">Comparar com outros municípios</a>.</p>${fonte(ref.fontes.empenhos)}</section>`;
  }

  function secaoProgramas(m, ref) {
    const g = m.prog || {}, partes = [], fs = ref.fontes;
    const j = ref.rep ? ref.rep.anos.indexOf(ref.rep.ano_cheio) : -1;
    if (ref.bf) {
      const u = ref.bf.meses[ref.bf.meses.length - 1];
      partes.push(`<div id="bolsa-familia"><h3>Bolsa Família</h3>${g.bf ? `<div class="cifras">${cifra(num(g.bf.familias), `famílias em ${F.mesAno(u)}`)}${cifra(num(g.bf.pessoas), `pessoas${m.pop ? `, ${pct(100 * g.bf.pessoas / m.pop, 0)} da população` : ''}`)}${cifra(R(g.bf.valor), 'pagos no mês')}</div>
        <div class="grafico grafico--baixo" id="gBf" role="img" aria-label="Famílias no Bolsa Família, mês a mês"></div><details class="mais mais--bloco"><summary>Mês a mês em tabela</summary><div id="tBf"></div></details>` : '<p class="vazio">Sem famílias registradas no último mês.</p>'}
        <p class="nota">${g.bf && g.bf.cadunico ? `${num(g.bf.cadunico)} famílias no Cadastro Único. ` : ''}O benefício vai direto às famílias.</p>${fonte(fs.bolsa_familia)}</div>`);
    }
    if (ref.mcmv) {
      const c = g.mcmv || {}, o = c.ogu, f = c.fgts || [];
      partes.push(`<div id="mcmv"><h3>Minha Casa, Minha Vida</h3>${o || f.length ? `<div class="cifras">${o ? cifra(num(o.uh), 'moradias subsidiadas contratadas desde 2009') + cifra(num(o.entregues), 'já entregues') : ''}${f.length ? cifra(num(f.reduce((s, x) => s + x[1], 0)), `moradias financiadas pelo FGTS desde ${f[0][0]}`) : ''}</div>
        ${f.length ? '<h4 class="sobretit" style="margin-top:16px">Financiadas pelo FGTS</h4><div id="tFgts"></div>' : ''}` : '<p class="vazio">Sem contrato registrado no município.</p>'}
        ${fonte(fs.mcmv, `subsidiadas até ${data(ref.mcmv.ogu)}, FGTS até ${data(ref.mcmv.fgts)}`)}</div>`);
    }
    if (ref.mm) {
      const v = g.mm;
      partes.push(`<div id="mais-medicos"><h3>Mais Médicos</h3>${v && v[0] ? `<div class="cifras">${cifra(num(v[1]), v[1] === 1 ? 'médico em atividade' : 'médicos em atividade')}${cifra(num(v[0]), v[0] === 1 ? 'vaga ativa' : 'vagas ativas')}</div>` : '<p class="vazio">Sem vaga ativa do programa no município.</p>'}
        ${fonte(fs.mais_medicos, `referência de ${data(ref.mm.em)}`)}</div>`);
    }
    if (ref.rep && m.rep) {
      const b = Object.fromEntries(m.rep.blocos);
      const v = k => (b[k] || [])[j] || 0;
      partes.push(`<div><h3>Saúde e educação</h3><div class="cifras">${cifra(R(v('saude')), `repassados à saúde em ${ref.rep.ano_cheio}`)}${cifra(R(v('educacao') + v('fundeb')), `à educação, com o Fundeb, em ${ref.rep.ano_cheio}`)}</div><p class="nota">São parte dos <a href="#repasses">repasses</a> acima, que trazem cada ação.</p>${fonte(fs.transferencias)}</div>`);
    }
    if (!partes.length) return '';
    return `<section class="bloco" id="programas"><div class="bloco__top"><h2>Programas federais</h2></div><div class="novo">${partes.join('')}</div>
      ${ref.pac ? `<div id="novo-pac" style="margin-top:28px"><h3>Novo PAC Seleções</h3>${g.pac ? `<p class="bloco__sub">${num(g.pac.n)} ${g.pac.n === 1 ? 'proposta da prefeitura selecionada' : 'propostas da prefeitura selecionadas'}, ${R(g.pac.valor)} no total.</p><div id="tPac"></div>` : m.id === '5300108' ? `<p class="vazio">As propostas do governo distrital estão na ${lEst('DF', 'ficha do Distrito Federal')}.</p>` : '<p class="vazio">Nenhuma proposta da prefeitura selecionada.</p>'}
        <p class="nota">Só as propostas que a prefeitura inscreveu. Obras do Novo PAC escolhidas pelo governo federal ou inscritas pelo estado não têm lista aberta por município. Valor é o da proposta, não o que já foi pago.</p>${fonte(fs.novo_pac)}</div>` : ''}
      ${g.mcmv && g.mcmv.lista && g.mcmv.lista.length ? `<div style="margin-top:28px"><h3>Moradias subsidiadas, por empreendimento</h3><div id="tMcmv"></div>${fonte(fs.mcmv, `até ${data(ref.mcmv.ogu)}`)}</div>` : ''}</section>`;
  }

  function secaoLado(m, ref) {
    if (!m.lado || !(ref.fontes.eleicoes || ref.fontes.empenhos)) return '';
    return `<section class="bloco" id="parlamentares"><div class="bloco__top"><h2>Parlamentares: votos e emendas</h2><span class="contagem">dois números, lado a lado</span></div>
      <p class="bloco__sub">Os dez parlamentares mais votados no município para o Congresso em 2026, entre os que exerceram mandato nesta legislatura, e todos os que tiveram emenda empenhada aqui desde ${ref.em ? ref.em.anos[0] : 2023}. A lista abre em ordem alfabética, e uma coluna não explica a outra.</p>
      <div id="tLado"></div><p class="nota">Sem voto na coluna: não foi candidato ao Congresso em 2026 ou concorreu em outro estado. O percentual é sobre os votos em candidatos ao mesmo cargo no município; para o Senado, cada eleitor votou em dois nomes.</p>${F.fontes(ref, ['eleicoes', 'empenhos'])}</section>`;
  }

  function secaoCamara(m, ref) {
    if (!ref.fontes.eleicoes) return '';
    const vs = m.vereadores || [], cs = cadeiras(m), comVoto = vs.some(v => v[2]);
    const vazio = m.id === BRASILIA ? 'Brasília não elege prefeito nem vereadores: o Distrito Federal elege governador e deputados distritais.' : m.id === NORONHA ? 'Fernando de Noronha é distrito estadual de Pernambuco e não elege vereadores.' : 'Sem vereadores eleitos no arquivo do TSE.';
    return `<section class="bloco" id="camara-municipal"><div class="bloco__top"><h2>Câmara municipal</h2><span class="contagem">resultado oficial de 2024, TSE</span></div>
      ${vs.length ? `<p class="bloco__sub">${num(vs.length)} vereadores eleitos em 2024${comVoto ? ', do mais votado ao menos votado' : ''}. Quem se licenciou ou assumiu depois não aparece aqui.</p>
        <div class="lado-a-lado"><div id="tVer"></div><div><h3>Cadeiras por partido</h3>${P.barras(cs.map(([p, n]) => [lPart(p), n]))}</div></div>` : `<p class="vazio">${vazio}</p>`}${fonte(ref.fontes.eleicoes)}</section>`;
  }
  const secaoUrnas = (m, ref) => m.v26 && ref.fontes.eleicoes ? `<section class="bloco" id="eleicoes">${F.secaoVotos(m.v26, 'no município').replace(/<(\/?)h3/g, '<$1h2')}${fonte(ref.fontes.eleicoes)}</section>` : '';

  // as tabelas e os gráficos de uma aba, desenhados quando ela abre pela primeira vez
  function tabelas(aba, m, ref) {
    const nome = P.semAcento(`${m.nome}_${m.uf}`).replace(/[^a-z0-9]+/g, '_'), tem = id => !!document.getElementById(id);
    if (tem('tRep') && aba === 'dinheiro') F.repasses({ blocos: '#tRep', acoes: '#tRepAcoes', grafico: '#gRep' }, m.rep, ref, nome);
    const e = m.em;
    if (aba === 'dinheiro' && tem('tAutores')) {
      P.tabela('#tAutores', {
        linhas: e.autores.map(a => ({ a, nome: a[0], tipo: F.tipoAutor(a), emp: a[5], pago: a[6], atual: a[7], n: a[8] })), nomeCsv: `emendas_autores_${nome}`, ordenar: 'emp', dir: 'desc', limite: 12, passo: 100,
        contagem: n => `${num(n)} ${n === 1 ? 'autor' : 'autores'}`,
        colunas: [{ id: 'nome', rot: 'Autor', html: x => F.rotAutor(x.a) }, { id: 'tipo', rot: 'Partido ou tipo' }, val(`Empenhado desde ${ref.em.anos[0]}`, 'emp'), val(`Em ${ref.ano}`, 'atual'), val('Pago', 'pago'), qtd('Empenhos', 'n')],
      });
      P.tabela('#tAreas', { linhas: e.areas.map(([area, emp]) => ({ area, emp })), nomeCsv: `emendas_areas_${nome}`, ordenar: 'emp', dir: 'desc', limite: 12, contagem: n => `${num(n)} ${n === 1 ? 'área' : 'áreas'}`, colunas: [{ id: 'area', rot: 'Área' }, val('Empenhado', 'emp')] });
      const tot = e.anos.reduce((s, x) => s + x[3], 0);
      P.tabela('#tUlt', {
        linhas: e.ult.map(u => ({ data: u[0], a: e.autores[u[1]], cod: u[2], area: u[3], acao: u[4], fav: u[5], doc: u[6], v: u[7] })), nomeCsv: `emendas_empenhos_${nome}`, ordenar: 'data', dir: 'desc', limite: 8, passo: 40,
        contagem: n => tot > n ? `${num(n)} mais recentes de ${num(tot)}` : `${num(n)} ${n === 1 ? 'empenho' : 'empenhos'}`,
        vazio: 'Sem empenho no período: só pagamentos de emendas empenhadas antes.',
        colunas: [{ id: 'data', rot: 'Data', cls: 'nw', html: x => data(x.data), ordem: 'desc' }, { id: 'autor', rot: 'Autor', v: x => x.a[0], html: x => F.rotAutor(x.a) }, { id: 'acao', rot: 'Para quê', cls: 'larga', v: x => x.acao || x.area },
          { id: 'fav', rot: 'Quem recebe' }, { id: 'cod', rot: 'Emenda', cls: 'nw', html: x => x.cod ? `<a href="${F.portalEmenda(x.cod)}" target="_blank" rel="noopener">${esc(x.cod)}</a>` : '—' }, val('Empenhado', 'v', { html: x => reais(x.v), bloco: 'dest' })],
        csvColunas: [{ id: 'data', rot: 'Data', v: x => data(x.data) }, { id: 'autor', rot: 'Autor', v: x => x.a[0] }, { id: 'area', rot: 'Área' }, { id: 'acao', rot: 'Ação' }, { id: 'fav', rot: 'Quem recebe' }, { id: 'cod', rot: 'Código da emenda' }, { id: 'doc', rot: 'Nota de empenho' }, val('Empenhado', 'v')],
      });
    }
    const g = m.prog || {};
    if (aba === 'programas' && ref.bf && g.bf) {
      const linhas = ref.bf.meses.map((x, i) => ({ mes: x, fam: g.bf.fam[i], v: g.bf.val[i] })).filter(x => x.fam != null);
      P.tabela('#tBf', { linhas, nomeCsv: `bolsa_familia_${nome}`, ordenar: 'mes', dir: 'desc', limite: 12, colunas: [{ id: 'mes', rot: 'Mês', html: x => F.mesAno(x.mes), csv: x => `${String(x.mes % 100).padStart(2, '0')}/${Math.floor(x.mes / 100)}`, ordem: 'desc' }, qtd('Famílias', 'fam'), val('Pago no mês', 'v')] });
      P.grafico(document.getElementById('gBf'), {
        grid: { left: 52, right: 22, top: 12, bottom: 24 }, tooltip: { trigger: 'axis', valueFormatter: v => num(v) + ' famílias' },
        xAxis: { type: 'category', data: ref.bf.meses.map(F.mesCurto), axisTick: { show: false } },
        yAxis: { type: 'value', scale: true, axisLabel: { formatter: v => num(v), fontSize: 11, color: P.cor('sec') }, splitLine: { lineStyle: { color: P.cor('track') } } },
        series: [{ name: 'Famílias', type: 'line', symbol: 'none', lineStyle: { color: P.cor('area'), width: 3 }, itemStyle: { color: P.cor('area') }, data: g.bf.fam }],
      });
    }
    if (aba === 'programas' && ref.mcmv && g.mcmv) {
      if (g.mcmv.fgts.length) P.tabela('#tFgts', { linhas: g.mcmv.fgts.map(x => ({ ano: x[0], uh: x[1], fin: x[2], sub: x[3] })), nomeCsv: `mcmv_fgts_${nome}`, ordenar: 'ano', dir: 'desc', limite: 4, passo: 20, colunas: [{ id: 'ano', rot: 'Ano', ordem: 'desc' }, qtd('Moradias', 'uh'), val('Financiado', 'fin'), val('Subsídio', 'sub')] });
      if (g.mcmv.lista.length) P.tabela('#tMcmv', {
        linhas: g.mcmv.lista.map(x => ({ nome: x[0], mod: x[1], sit: x[2], uh: x[3], ent: x[4], v: x[5], ass: x[6] })), nomeCsv: `mcmv_empreendimentos_${nome}`, ordenar: 'ass', dir: 'desc', limite: 8, passo: 60,
        contagem: n => g.mcmv.ogu.n > n ? `${num(n)} mais recentes de ${num(g.mcmv.ogu.n)}` : `${num(n)} ${n === 1 ? 'empreendimento' : 'empreendimentos'}`,
        colunas: [{ id: 'nome', rot: 'Empreendimento' }, { id: 'mod', rot: 'Modalidade' }, { id: 'sit', rot: 'Situação' }, { id: 'ass', rot: 'Contrato', cls: 'nw', html: x => data(x.ass), csv: x => data(x.ass), ordem: 'desc' }, qtd('Moradias', 'uh'), qtd('Entregues', 'ent'), val('Contratado', 'v')],
      });
    }
    if (aba === 'programas' && ref.pac && g.pac) P.tabela('#tPac', {
      linhas: g.pac.lista.map(x => ({ n: x[0], prog: x[1], org: x[2], obj: x[3], v: x[4], em: x[5] })), nomeCsv: `novo_pac_${nome}`, ordenar: 'v', dir: 'desc', limite: 8, passo: 60,
      contagem: n => g.pac.n > n ? `${num(n)} maiores de ${num(g.pac.n)}` : `${num(n)} ${n === 1 ? 'proposta' : 'propostas'}`,
      colunas: [{ id: 'prog', rot: 'Programa' }, { id: 'obj', rot: 'Objeto', cls: 'larga' }, { id: 'n', rot: 'Proposta', cls: 'nw' }, val('Valor da proposta', 'v', { bloco: 'dest' })],
      csvColunas: [{ id: 'n', rot: 'Proposta' }, { id: 'prog', rot: 'Programa' }, { id: 'org', rot: 'Órgão' }, { id: 'obj', rot: 'Objeto' }, { id: 'em', rot: 'Selecionada em', v: x => data(x.em) }, val('Valor da proposta', 'v')],
    });
    if (aba !== 'politica') return;
    if (tem('tLado')) P.tabela('#tLado', {
      linhas: m.lado.map(x => ({ pid: x[0], nome: x[1], partido: x[2], uf: x[3], cargo: { deputado: 'Deputado federal', senador: 'Senador', governador: 'Governador', presidente: 'Presidente' }[x[4]], v: x[5], p: x[6], emp: x[7], pago: x[8] })),
      nomeCsv: `parlamentares_${nome}`, ordenar: 'nome', dir: 'asc', limite: 15, passo: 100, contagem: n => `${num(n)} ${n === 1 ? 'parlamentar' : 'parlamentares'}`,
      colunas: [{ id: 'nome', rot: 'Parlamentar', html: x => lParl(x.pid, x.nome) }, { id: 'pu', rot: 'Partido e UF', v: x => [x.partido, x.uf].filter(Boolean).join('-') }, { id: 'cargo', rot: 'Concorreu em 2026 a' },
        qtd('Votos aqui em 2026', 'v'), { id: 'p', rot: '% dos votos', cls: 'n', ordem: 'desc', html: x => pct(x.p), csv: x => x.p == null ? '' : String(x.p).replace('.', ',') }, val(`Emendas empenhadas desde ${ref.em ? ref.em.anos[0] : 2023}`, 'emp'), val('Emendas pagas', 'pago')],
    });
    if (tem('tVer')) {
      const vs = m.vereadores.map(([n, p, v], i) => ({ i: i + 1, n, p, v, q: v && m.vereadores_total ? 100 * v / m.vereadores_total : null })), mx = Math.max(...vs.map(x => x.v || 0), 1), comVoto = vs.some(x => x.v);
      P.tabela('#tVer', { linhas: vs, nomeCsv: `vereadores_${nome}`, ordenar: comVoto ? 'v' : 'n', dir: comVoto ? 'desc' : 'asc', limite: 15, passo: 60, contagem: n => `${num(n)} nomes`,
        colunas: [{ id: 'n', rot: 'Vereador', html: x => `${comVoto ? `<span class="posto">${x.i}</span>` : ''}${esc(x.n)}` }, { id: 'p', rot: 'Partido', html: x => lPart(x.p) }].concat(comVoto ? [{ id: 'v', rot: 'Votos', cls: 'n', ordem: 'desc', html: x => `<span class="fita"><i style="width:${(100 * (x.v || 0) / mx).toFixed(1)}%"></i></span>${num(x.v)}`, htmlBloco: x => num(x.v), bloco: 'dest' },
          { id: 'q', rot: '% dos votos', cls: 'n', ordem: 'desc', html: x => pct(x.q), csv: x => x.q == null ? '' : x.q.toFixed(2).replace('.', ',') }] : []) });
    }
    if (m.v26 && ref.fontes.eleicoes) F.votos(m.v26, nome, 'no município');
  }

  const ABAS = { '': 'Resumo', politica: 'Política', dinheiro: 'Dinheiro', programas: 'Programas' };
  // âncora de uma seção (as de antes das abas também valem) → a aba em que ela está
  const ONDE = { prefeitura: 'politica', 'camara-municipal': 'politica', parlamentares: 'politica', eleicoes: 'politica', votos: 'politica', repasses: 'dinheiro', emendas: 'dinheiro',
    programas: 'programas', 'bolsa-familia': 'programas', mcmv: 'programas', 'mais-medicos': 'programas', 'novo-pac': 'programas' };
  const CORPO = { '': abaResumo, politica: (m, ref) => secaoPrefeitura(m, ref) + secaoCamara(m, ref) + secaoUrnas(m, ref) + secaoLado(m, ref), dinheiro: (m, ref) => secaoRepasses(m, ref) + secaoEmendas(m, ref), programas: secaoProgramas };

  function mapaDoEstado(m, ref) {
    json(`mapa/${m.uf}.json`).then(e => {
      const cx = document.getElementById('mapaUf'), linha = x => x[3] ? `${num(x[3])} habitantes` : '';
      const areas = e.m.map(x => [x[0], x[1], x[0] === m.id ? 'alvo' : '', '/municipio?id=' + x[0], x[2], linha(x)]);
      areas.push(...areas.splice(areas.findIndex(x => x[0] === m.id), 1));      // a cidade por cima das vizinhas
      if (e.m.length > 1) P.mapa(cx, e.w, e.h, areas, `Mapa ${P.deUf(m.uf)}: cada município abre a sua página; ${m.nome} em branco`);
      // onde a cidade fica no estado, pelo repasse por habitante do último ano completo
      const hab = e.m.filter(x => x[3] && x[4]).map(x => [x[0], x[4] / x[3]]).sort((a, b) => b[1] - a[1]), pos = hab.findIndex(x => x[0] === m.id) + 1, el = document.getElementById('posRep');
      if (el && pos && hab.length > 4) el.textContent = ` É ${pos === 1 ? 'o maior valor' : `o ${num(pos)}º maior valor`} por habitante entre ${num(hab.length)} cidades ${P.deUf(m.uf)}.`;
    }).catch(() => {});      // sem o mapa, a página fica com o resto
  }

  async function iniciar() {
    const alvo = document.getElementById('ficha'), id = P.param('id');
    if (!id || !/^\d{7}$/.test(id)) { alvo.innerHTML = '<div class="cab"><div><h1>Município</h1></div></div><p class="vazio">Escolha um município pela <a href="/municipios">lista</a>, pelo <a href="/estados">mapa</a> ou pela busca.</p>'; return; }
    let m, ref;
    try { [m, ref] = await Promise.all([json(`municipio/${id}.json`), json('municipios_ref.json')]); } catch (e) { P.falha(alvo, e, 'a página deste município'); return; }
    document.title = `${m.nome} (${m.uf}) · ${P.CFG.nome}`;
    alvo.innerHTML = `${praca(m, ref)}${numeros(m, ref)}
      ${m.id === BRASILIA ? `<p class="msg" style="margin-top:24px">A União repassa ao governo do Distrito Federal uma parte como município, que está aqui, e outra como estado. As duas, as emendas e as propostas do Novo PAC estão na ${lEst('DF', 'página do Distrito Federal')}.</p>` : ''}
      <div class="abas abas--pg" role="tablist" aria-label="Assuntos">${Object.entries(ABAS).map(([k, r]) => `<button type="button" role="tab" id="aba-${k || 'resumo'}" data-ab="${k}" aria-controls="painel-${k || 'resumo'}">${r}</button>`).join('')}</div>
      ${Object.keys(ABAS).map(k => `<div class="aba-pg" role="tabpanel" id="painel-${k || 'resumo'}" aria-labelledby="aba-${k || 'resumo'}" hidden></div>`).join('')}`;
    document.getElementById('acoes').append(P.botaoAcompanhar('municipio', m.id, `${m.nome} (${m.uf})`));

    const bts = [...alvo.querySelectorAll('[role="tab"]')], painel = k => document.getElementById('painel-' + (k || 'resumo')), prontas = {};
    const abrir = k => {
      bts.forEach(b => { const on = b.dataset.ab === k; b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1; });
      Object.keys(ABAS).forEach(x => { painel(x).hidden = x !== k; });
      if (!prontas[k]) { prontas[k] = true; painel(k).innerHTML = CORPO[k](m, ref) || '<p class="vazio">Fonte indisponível nesta atualização. Veja a <a href="/dados">saúde dos dados</a>.</p>'; tabelas(k, m, ref); }
    };
    // k: a aba; ancora: a seção dentro dela
    const ir = (k, ancora) => {
      P.params({ aba: k });
      abrir(k);
      (ancora && document.getElementById(ancora) || alvo.querySelector('.abas--pg')).scrollIntoView();
    };
    bts.forEach((b, i) => {
      b.onclick = () => { P.params({ aba: b.dataset.ab }); abrir(b.dataset.ab); };
      b.onkeydown = ev => {
        const d = { ArrowRight: 1, ArrowLeft: -1 }[ev.key];
        if (!d) return;
        ev.preventDefault();
        const x = bts[(i + d + bts.length) % bts.length];
        x.focus(); x.click();
      };
    });
    alvo.addEventListener('click', ev => {
      const b = ev.target.closest('[data-ir]'), a = ev.target.closest('a[href^="#"]');
      if (b) { ir(b.dataset.ir); document.getElementById('aba-' + b.dataset.ir).focus({ preventScroll: true }); }
      else if (a && ONDE[a.hash.slice(1)]) { ev.preventDefault(); ir(ONDE[a.hash.slice(1)], a.hash.slice(1)); }
    });
    const ancora = location.hash.slice(1), pedida = P.param('aba', '');
    abrir(ONDE[ancora] || (pedida in ABAS ? pedida : ''));
    mapaDoEstado(m, ref);
    P.irParaAncora();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
