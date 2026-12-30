/* Ficha de proposição: o resumo em poucas palavras ao lado de onde ela está agora, o caminho (cada Casa, a sanção e o desfecho),
   as votações nominais em Plenário e a tramitação na Câmara. */
(function () {
  'use strict';
  const { esc, json, num, data, dataHora, lParl, lVot, lProp, rotProp, fonteDe, frase } = P;
  const { fx, q } = Q;
  const CASA = { camara: 'Câmara dos Deputados', senado: 'Senado Federal', congresso: 'Congresso Nacional' };
  const TIPO = { PL: 'Projeto de Lei', PLP: 'Projeto de Lei Complementar', PEC: 'Proposta de Emenda à Constituição', PDL: 'Projeto de Decreto Legislativo', PLN: 'Projeto de Lei do Congresso Nacional',
    MPV: 'Medida Provisória', PLV: 'Projeto de Lei de Conversão', PLC: 'Projeto de Lei da Câmara', PLS: 'Projeto de Lei do Senado', PDC: 'Projeto de Decreto Legislativo', PDS: 'Projeto de Decreto Legislativo do Senado', PRC: 'Projeto de Resolução da Câmara', PRS: 'Projeto de Resolução do Senado', PRN: 'Projeto de Resolução do Congresso Nacional', SCD: 'Substitutivo da Câmara', MSF: 'Mensagem ao Senado', OFS: 'Ofício ao Senado', RQS: 'Requerimento no Senado' };
  const ANDAMENTO = ['Câmara', 'Senado', 'Congresso', 'Em tramitação', 'Sanção'], LEI = ['Norma jurídica', 'Convertida em lei'];
  const PROMULGA = ['PEC', 'PDL', 'PDC', 'PDS', 'PRC', 'PRS', 'PRN'];   // não passam pela sanção do Presidente
  const DUAS_CASAS = ['PL', 'PLP', 'PEC', 'PDL', 'PDC', 'PLC', 'PLS', 'PDS', 'SCD'], SO_VOTO = ['MSF', 'OFS', 'RQS', 'REQ'];
  const SO_CAMARA = ['REP', 'SAP', 'CMC', 'MSC'];   // a Câmara decide sozinha (a mensagem de tratado segue ao Senado como PDL): sem caminho entre as Casas
  const quando = x => x && (x.data || x.data_situacao);
  // a data da Câmara é a do último andamento; a do Senado e a do Congresso, a do dia em que a situação começou
  const desde = (casa, x) => quando(x) ? `${casa === 'camara' ? 'último andamento em' : 'desde'} ${data(quando(x))}` : '';
  // a MP perde a validade no último dia do prazo, e o Congresso registra no dia útil seguinte
  const registro = x => quando(x) ? `registro de ${data(quando(x))}` : '';
  const link = (u, t) => u ? `<a class="liga" href="${esc(u)}" target="_blank" rel="noopener">${t}</a>` : '';
  const dl = l => { const v = l.filter(x => x && x[1]); return v.length ? `<dl>${v.map(([t, d]) => `<div><dt>${t}</dt><dd>${d}</dd></div>`).join('')}</dl>` : ''; };
  const sub = t => t ? `<p class="sub">${t}</p>` : '';
  // proposição apensada: com qual ela tramita, com link quando a outra tem ficha
  const noOrgao = o => `${/^(Centro|Congresso|Conselho|Departamento|Grupo|Núcleo|Plenário|Senado|Serviço)/.test(o) ? 'no' : 'na'} ${o}`;   // na Comissão, na Mesa, no Plenário
  const junto = p => !p.junto ? '' : p.junto[1] ? lProp(p.junto[1]) : esc(p.junto[0]);

  // ---------- onde está agora ----------
  // a Casa em que a proposição está, ou a que informa o desfecho
  function casaAtual(p) {
    const ordem = { 'Câmara': ['camara', 'senado'], 'Senado': ['senado', 'camara'], 'Sanção': ['senado', 'congresso', 'camara'] }[p.fase] || (['MPV', 'PLN', 'PLV'].includes(p.tipo) ? ['congresso', 'camara', 'senado'] : ['senado', 'camara', 'congresso']);
    return ordem.find(c => p[c] && p[c].situacao && p[c].situacao === p.sit) || ordem.find(c => p[c]) || null;
  }
  // o desfecho com lei: "Virou lei em 16/01/2025, com veto parcial"
  function virouLei(p) {
    const n = p.norma || '', o = /^Emenda/.test(n) ? 'emenda à Constituição' : /^Decreto/.test(n) ? 'decreto legislativo' : /^Resol/.test(n) ? 'resolução' : 'lei';
    return `Virou ${o}${p.norma_data ? ` em ${data(p.norma_data)}` : ''}${fimDoVeto(p) === 'derrubado' ? `, depois que o Congresso derrubou o veto do Presidente, em ${data(p.veto.data)}` : /veto parcial/i.test([p.sit, (p.senado || {}).situacao, (p.congresso || {}).situacao].join(' ')) ? ', com veto parcial' : ''}`;
  }
  // veto total: à espera do Congresso, ou como terminou (derrubado, mantido, prejudicado ou votado, sem o resultado na fonte)
  const fimDoVeto = p => (p.veto || {}).resultado || '', vetada = p => p.fase === 'Congresso' && /veto/i.test(p.sit || '') && p.tipo !== 'PLN';
  const VETO = {
    derrubado: { grande: 'Veto derrubado, falta promulgar', passo: 'Congresso derrubou o veto', sub: q => `O Congresso derrubou o veto do Presidente em ${q}, e o projeto vira lei quando for promulgado.`,
      quer: 'Com o veto derrubado, o texto que o Congresso aprovou vira lei sem depender da concordância do Presidente. Ele tem 48 horas para promulgar; se não o fizer, promulga o presidente do Senado (art. 66, § 7º, da Constituição).' },
    votado: { grande: 'Veto já votado pelo Congresso', passo: 'Congresso votou o veto', sub: q => `A sessão foi em ${q}. A fonte ainda não traz o resultado.` },
    mantido: { grande: 'Vetada', passo: 'Congresso manteve o veto', sub: q => `O Congresso manteve o veto do Presidente em ${q}, e o projeto não vira lei.` },
    prejudicado: { grande: 'Vetada', passo: 'Veto prejudicado', sub: q => `O Congresso declarou o veto prejudicado em ${q}: não há mais o que votar, e o projeto não vira lei.` },
  };
  const lVeto = (p, t) => `<a class="liga" href="${esc(p.veto.url)}" target="_blank" rel="noopener">${t} ${esc(p.veto.num)}</a>`;
  // a Câmara guarda o último relator mesmo depois que o projeto muda de comissão: só é o atual quando falta o parecer, a pauta ou a votação
  const relator = p => { const c = p.camara || {}, rot = P.relataAgora(c.situacao) ? 'Relatoria na Câmara' : `Último relator na Câmara${/Designação/.test(c.situacao || '') ? ', falta escolher o próximo' : ''}`; return c.relator ? Q.pes(Q.av(Q.fotoPar(c.relator), p.relator_nome || ''), lParl(c.relator, p.relator_nome || 'ver ficha'), rot) : p.relator_texto ? Q.pes('', esc(Q.comPart(p.relator_texto)), rot) : ''; };
  // como tramita na Casa em que está: regime, apreciação e o último andamento
  const comoTramita = (p, casa) => { const x = p[casa] || {}; return [x.regime && ['Regime', P.termoDoRotulo(x.regime)], x.apreciacao && ['Apreciação', P.termoDoRotulo(x.apreciacao)], !(p.tramitacao || []).length && x.tramitacao && ['Último andamento', esc(x.tramitacao) + (x.despacho ? `<span class="sub">${esc(x.despacho)}</span>` : '')]]; };
  function agora(p) {
    const casa = casaAtual(p), x = p[casa] || {}, dentro = ANDAMENTO.includes(p.fase), lei = LEI.includes(p.fase);
    if (SO_VOTO.includes(p.tipo) && (p.votacoes || []).length) {
      const v = p.votacoes[p.votacoes.length - 1];
      return `<p class="onde">${/^(MSF|OFS)$/.test(p.tipo) && v.tp === 'indicacao' ? `Nome ${(v.res || 'votado').toLowerCase()}` : esc(v.res || 'Votada')}</p>${sub(`No Plenário do Senado, em ${data(v.data)}`)}`;
    }
    const e = p.sit && (P.explicaSituacao(casa, p.sit) || P.explicaSituacao('senado', p.sit) || P.explicaSituacao('congresso', p.sit)), org = dentro && x.orgao ? P.orgao(x.orgao, p.orgaos) : '', com = dentro && junto(p);
    const fim = !lei && VETO[fimDoVeto(p)], parou = p.fase === '—' && /san[çc][ãa]o/i.test(p.sit || '');
    if (p.virou) return `<p class="onde">${esc(`Virou o ${rotProp(p.virou)}`)}</p>${sub(`A Câmara deu número novo ao projeto. O andamento está na página do ${lProp(p.virou)}.`)}`;
    const daCasa = lei && !p.norma && SO_CAMARA.includes(p.tipo);
    const grande = daCasa ? 'Virou resolução da Câmara' : lei ? p.norma || 'Virou norma jurídica' : fim ? fim.grande : vetada(p) ? 'Vetada, à espera do Congresso' : parou ? 'Sem desfecho na fonte' : p.fase === 'Em tramitação' ? 'Em vigor, à espera de votação'
      : { 'Câmara': 'Na Câmara', 'Senado': 'No Senado', 'Congresso': 'No Congresso', 'Sanção': 'À espera de sanção', '—': 'Sem situação na fonte' }[p.fase] || p.fase;
    const sit = !daCasa && p.sit && P.semAcento(frase(p.sit)) !== P.semAcento(p.fase) ? esc(frase(p.sit)) : '', linha = [sit, org && noOrgao(org), p.fase === 'Perdeu a eficácia' ? registro(x) : desde(casa, x)].filter(Boolean).join(', ');
    return `<p class="onde">${esc(grande)}</p>
      ${sub(lei && p.norma ? virouLei(p) : fim ? `${fim.sub(data(p.veto.data))} ${lVeto(p, 'Veto')}` : linha && linha[0].toUpperCase() + linha.slice(1))}
      ${parou ? '<p class="onde__com">O prazo de sanção já passou, e a Câmara não registrou o que veio depois.</p>' : ''}
      ${com ? `<p class="onde__com">Tramita junto com ${/^(<a[^>]*>)?PEC/.test(com) ? 'a' : 'o'} ${com}, e segue o andamento ${/^(<a[^>]*>)?PEC/.test(com) ? 'dela' : 'dele'}.</p>` : dentro && !p.sit ? sub('A Câmara não informa a situação desta proposição nos dados abertos.') : ''}
      ${lei && p.veto && !fimDoVeto(p) ? `<p class="onde__com">O Congresso ainda não votou o ${lVeto(p, 'veto parcial')}.</p>` : ''}
      ${prazo(p)}
      ${dentro && p.fase === 'Câmara' && !com && relator(p) ? `<div class="onde__rel">${relator(p)}</div>` : ''}
      ${fim && fim.quer ? `<p class="sit-exp"><b>O que quer dizer:</b> ${fim.quer}</p>` : ''}
      ${e && !lei && !parou ? `<p class="sit-exp"><b>O que quer dizer:</b> ${esc(e.quer_dizer)}${e.depois && dentro ? ` <b>Depois:</b> ${esc(e.depois)}` : ''} <a class="liga" href="/sobre#s-${e.n}">Todas as situações</a></p>` : ''}`;
  }
  // o tempo que corre: a validade da medida provisória ou os 15 dias úteis da sanção
  function prazo(p) {
    const z = p.sancao || (ANDAMENTO.includes(p.fase) && p.mpv && p.mpv.prazo_fim ? { inicio: p.mpv.apresentacao || p.apresentacao, fim: p.mpv.prazo_fim, mp: true } : null);
    if (!z || !z.inicio || !z.fim) return '';
    const d = s => new Date(s.slice(0, 10) + 'T12:00:00'), dias = (a, b) => Math.round((d(b) - d(a)) / 864e5), hoje = P.hojeISO();
    const total = dias(z.inicio, z.fim), foi = Math.min(total, Math.max(0, dias(z.inicio, hoje))), falta = dias(hoje, z.fim);
    return `<div class="corre"><div><b>${falta > 1 ? `Faltam ${num(falta)} dias` : falta === 1 ? 'Falta 1 dia' : falta ? 'Prazo encerrado' : 'Vence hoje'}</b><span class="sub">${z.mp ? 'para o Congresso votar' : 'para o Presidente sancionar ou vetar'}</span></div>
      ${Q.trilho(total, total, foi)}<div class="corre__p"><span>${data(z.inicio)}</span><span>${data(z.fim)}</span></div></div>`;
  }

  // ---------- caminho ----------
  // o que o Plenário da Casa decidiu sobre o texto, com o placar: a última votação do texto e a das mudanças da outra Casa
  function decisoes(p, casa, rotulo) {
    const vs = (p.votacoes || []).filter(v => v.casa === casa), ult = (...tps) => vs.filter(v => tps.includes(v.tp)).slice(-1)[0];
    return [ult('texto', 'texto_base', 'turno2') || ult('turno1'), ult('emendas_senado')].filter(Boolean)
      .map(v => [rotulo ? `${rotulo}, ${data(v.data)}` : `${v.rot}, ${data(v.data)}`, `${lVot(v.id, Q.resultado(v))}, ${num(v.s)} a ${num(v.n)}`]);
  }
  // o que o Supremo decidiu sobre a norma que veio do projeto: as decisões do mesmo dia, juntas, com o efeito, os artigos e o texto de cada ação
  function noSupremo(l) {
    const dias = [...new Set(l.map(x => x.d))].map(d => { const v = l.filter(x => x.d === d), ef = {}; v.flatMap(x => x.e).forEach(([e, t]) => { ef[e] = [...new Set([...(ef[e] || []), ...t.split('; ')])]; }); return [d, v.flatMap(x => x.a), Object.entries(ef).map(([e, t]) => [e, t.join('; ')])]; });
    return dl(dias.slice(0, 3).map(([d, a, ef]) => [`${data(d)}, ${a.map(x => `<span class="nw">${esc(x[0])}</span>`).join(' e ')}`, ef.map(([e, t]) => `${esc(e)}<span class="sub">${esc(t).replace(/(§|art\.) /g, '$1\u00a0')}</span>`).join('')]))
      + sub(dias.slice(0, 3).flatMap(x => x[1]).map(([a, u]) => link(u, `Texto da ${esc(a)}`)).concat('<span class="nw"><a class="liga" href="/congresso/supremo">Leis no Supremo</a></span>').join(' &nbsp; '));
  }
  // cada passo: [nome, estado (feito, atual, falta ou fim), corpo]
  const DEPOIS = /san[çc][ãa]o|\bvet(o|ad[ao])\b|norma jur[íi]dica/i;   // situação de quem já aprovou: o que ela conta é do passo seguinte
  function caminho(p, comRes) {
    if (SO_VOTO.includes(p.tipo) || SO_CAMARA.includes(p.tipo)) return '';
    const ps = [], dentro = ANDAMENTO.includes(p.fase), lei = LEI.includes(p.fase), autor = (p.autores || [])[0] || {}, sancao = p.fase === 'Sanção';
    const aprovado = lei || sancao || !!fimDoVeto(p) || vetada(p);   // as duas Casas já aprovaram: o registro que parou em cada uma não conta mais
    // na Casa em que está, o que a situação do alto da página não diz; nas outras, o que se decidiu
    const corpo = (casa, atual, texto) => {
      const x = p[casa];
      if (!x) return '';
      const ds = decisoes(p, casa), rel = !atual && casa === 'camara' && (x.relator ? lParl(x.relator, p.relator_nome || 'ver ficha') : esc(Q.comPart(p.relator_texto)));
      return dl([...ds, !atual && !ds.length && !p.virou && x.situacao && (texto || aprovado || DEPOIS.test(x.situacao) ? ['Texto', texto || 'Aprovado'] : ['Situação', esc(frase(x.situacao))]), ['Relatoria', rel], ...(atual && comRes ? comoTramita(p, casa) : [])]) + sub(link(x.url, `Página ${casa === 'camara' ? 'da Câmara' : casa === 'senado' ? 'do Senado' : 'do Congresso'}`));
    };
    const passo = (casa, estado, nome) => ps.push([nome || CASA[casa], estado, corpo(casa, estado === 'atual')]);
    if (DUAS_CASAS.includes(p.tipo)) {
      const senadoAntes = p.origem ? p.origem === 'senado' : autor.casa === 'senado' || /Senado Federal/.test(autor.nome || ''), [a, b] = senadoAntes ? ['senado', 'camara'] : ['camara', 'senado'];
      const nomeFase = { camara: 'Câmara', senado: 'Senado' }, voltou = p.fase === nomeFase[a] && p[b] && (p.origem || (p.votacoes || []).some(v => v.casa === b));   // a outra Casa mudou o texto e ele voltou
      if (voltou) {
        ps.push([CASA[a], 'feito', dl(decisoes(p, a).slice(0, 1)) || sub('Aprovou e enviou à outra Casa.')]);
        ps.push([CASA[b], 'feito', corpo(b, false, 'Aprovado com mudanças')]);
        passo(a, 'atual', `De volta ${a === 'camara' ? 'à Câmara' : 'ao Senado'}`);
      } else {
        const fase = p.fase === nomeFase[a] ? 0 : p.fase === nomeFase[b] ? 1 : dentro ? 2 : 3;
        if (p[a] || fase < 3 || p.origem || lei) ps.push([CASA[a], fase === 0 ? 'atual' : 'feito', corpo(a, fase === 0) || sub('Onde a proposta começou. Aprovou e enviou à outra Casa.')]);
        const estado = fase === 1 ? 'atual' : fase === 0 ? 'falta' : 'feito';
        if (p[b] || dentro || lei) ps.push([CASA[b], estado, corpo(b, fase === 1) || (estado === 'feito' ? dl([['Texto', 'Aprovado']]) : '')]);
      }
    } else if (p.tipo === 'MPV' || p.tipo === 'PLN') {
      ps.push([p.tipo === 'MPV' ? 'Editada pelo Presidente' : 'Enviado pelo Presidente', 'feito', sub(p.apresentacao && data(p.apresentacao))]);
      const x = p.congresso || {}, c = p.camara || {}, atual = dentro && !sancao, ds = [...decisoes(p, 'camara', 'Câmara'), ...decisoes(p, 'senado', 'Senado')];
      ps.push([CASA.congresso, atual ? 'atual' : 'feito', dl([...ds, atual && c.situacao && c.situacao !== p.sit && ['Registro da Câmara', esc(frase(c.situacao))], atual && c.orgao && ['Órgão', P.orgao(c.orgao, p.orgaos)], ['Relatoria', c.relator ? lParl(c.relator, p.relator_nome || 'ver ficha') : esc(Q.comPart(p.relator_texto))]])
        + sub([link(x.url, 'Página do Congresso'), link(c.url, 'Página da Câmara')].filter(Boolean).join(' &nbsp; '))]);
    } else if (p.mp) {   // o projeto de lei de conversão entra no caminho da medida provisória
      ps.push(['Medida provisória', 'feito', dl([['Editada pelo Presidente', lProp(p.mp)]])], [CASA.congresso, dentro && !sancao ? 'atual' : 'feito', sub([link((p.congresso || {}).url, 'Página do Congresso'), link((p.camara || {}).url, 'Página da Câmara')].filter(Boolean).join(' &nbsp; '))]);
    } else passo(p.senado ? 'senado' : 'camara', dentro ? 'atual' : 'feito');
    const promulga = PROMULGA.includes(p.tipo);
    const fim = VETO[fimDoVeto(p)], tranca = p.veto && p.veto.tranca;
    if (fim) {   // o veto total já votado: derrubado, segue para a promulgação; mantido ou prejudicado, o caminho acaba nele
      const acabou = ['mantido', 'prejudicado'].includes(fimDoVeto(p));
      ps.push(['Veto do Presidente', 'feito', dl([['Registro', lVeto(p, 'Veto')]])], [fim.passo, acabou ? 'fim' : 'feito', sub(`Em ${data(p.veto.data)}`)]);
      if (!acabou) ps.push(lei ? [p.norma || 'Norma jurídica', 'fim', sub(p.norma_data && data(p.norma_data))] : ['Lei', 'atual', sub(fimDoVeto(p) === 'derrubado' ? 'Falta a promulgação.' : 'Se o veto caiu.')]);
    } else if (vetada(p)) {
      ps.push(['Veto do Presidente', 'feito', p.veto ? dl([['Registro', lVeto(p, 'Veto')], [tranca > P.hojeISO() ? 'Tranca a pauta em' : 'Tranca a pauta desde', tranca && data(tranca)]]) : sub('O texto voltou ao Congresso.')], ['Congresso vota o veto', 'atual', sub('São precisos 257 deputados e 41 senadores para derrubar.')], ['Lei', 'falta', sub('Só se o veto cair.')]);
    } else if (dentro) {
      if (!promulga) ps.push(['Sanção ou veto', sancao ? 'atual' : 'falta', p.sancao ? dl([['Recebido em', data(p.sancao.inicio)], ['Prazo', data(p.sancao.fim)]]) : '']);
      ps.push([promulga ? 'Promulgação' : 'Lei', 'falta', '']);
    } else {
      ps.push([lei ? p.norma || 'Norma jurídica' : /vetad/i.test(p.sit || '') ? 'Vetada' : p.fase === '—' ? 'Sem desfecho na fonte' : p.virou ? `Virou o ${rotProp(p.virou)}` : p.fase, 'fim', sub(p.virou ? '' : lei ? virouLei(p) : p.fase === 'Perdeu a eficácia' && quando(p.congresso) ? `R${registro(p.congresso).slice(1)}` : p.sit && P.semAcento(frase(p.sit)) !== P.semAcento(p.fase) ? esc(frase(p.sit)) : '')]);
    }
    if (p.supremo) {   // a lei ou a medida provisória que o Supremo já julgou: a última etapa
      const u = ps[ps.length - 1];
      if (u[1] === 'fim') u[1] = 'feito';
      ps.push(['No Supremo', 'fim', noSupremo(p.supremo.l)]);
    }
    return `<ol class="passos" style="--n:${ps.length}">${ps.map(([nome, estado, html]) => `<li class="${estado}"${estado === 'atual' ? ' aria-current="step"' : ''}><h3>${esc(nome)}</h3>${html}</li>`).join('')}</ol>`;
  }

  // o que se votou, quando o tipo da votação não basta: "Rejeitada a Emenda de Plenário nº 104"
  const oQue = v => v.tt || (['destaque', 'emenda', 'requerimento', 'recurso', 'preferencia', 'outro', 'emendas_senado'].includes(v.tp) && v.desc ? v.desc.replace(/\s*(Sim|Total): .*$/i, '').replace(/^Votação nominal d[aoe]s? /i, '').replace(/[.\s]+$/, '').replace(/^(Aprovad|Rejeitad)[oa]s? [oa]s? (Requerimento|Destaque|Emenda|Recurso)$/i, '') : '');
  const linhaVoto = v => { const o = orientacao(v), d = oQue(v); return `<li class="vt"><span>${lVot(v.id, v.rot)}</span><b>${esc(Q.resultado(v))}</b>${d ? `<span class="sub vt__q">${esc(d[0].toUpperCase() + d.slice(1))}</span>` : ''}${Q.placar(v.s, v.n, v.casa)}<span class="sub">${CASA[v.casa].split(' ')[0]}, ${data(v.data)}, ${o}</span><span class="sub">${num(v.s)} a ${num(v.n)}</span></li>`; };
  const orientacao = v => { const o = Q.orientou(v); return /^Gov/.test(o) ? o : o[0].toLowerCase() + o.slice(1); };

  // o que mudou de uma versão oficial para a outra, em cada Casa: textos/mudancas (ferramentas/explica). Sem mudança, quem diz é a comparação
  const diz = e => e.texto || (e.igual ? (e.sem_tabela ? 'O texto da lei ficou igual. As tabelas do anexo, com os valores, ficam fora desta comparação.' : 'O texto ficou igual.') : 'Só ajustes de redação, sem efeito no que o projeto faz.');
  const alcance = e => [e.parte && 'O projeto mudou mais do que cabe aqui.', e.sem_tabela && !e.igual && 'As tabelas do anexo ficam fora da comparação.'].filter(Boolean).map(t => t + ' ').join('');
  const mudou = m => m && m.length ? q('i', 'O que mudou no projeto', '', `<ol class="versoes">${m.map(e => `<li><h3>${esc(P.maiuscula(e.onde))}</h3><div><p>${esc(diz(e))}</p>
    <p class="fonte">${alcance(e)}Compara o ${P.versao(e.de)}, com o ${P.versao(e.para)}.</p></div></li>`).join('')}</ol>`) : '';

  async function iniciar() {
    let k = P.param('id');
    const alvo = document.getElementById('ficha');
    if (!k) { alvo.innerHTML = '<p class="vazio">Procure uma proposição pela <a href="/busca">busca</a>, por exemplo “PL 1087/2025”.</p>'; return; }
    let p, meta, res;
    try { [p, meta, res] = await Promise.all([P.fichaDaProposicao(k), json('meta.json'), P.resumoCompleto(k), P.glossario()]); } catch (e) { P.falha(alvo, e, 'esta proposição'); return; }
    if (p && p.chave !== k) {   // chegou por um número antigo: a ficha é a do atual
      k = p.chave;
      history.replaceState(null, '', `/proposicao?id=${encodeURIComponent(k)}`);
      res = await P.resumoCompleto(k);
    }
    if (!p) { alvo.innerHTML = `<div class="cab"><div><h1>${esc(rotProp(k))}</h1></div></div><p class="vazio">Esta proposição não está na base do painel (PL, PLP, PEC, MPV, PLN, PDL e PLV apresentados na Câmara desde 2023, tudo o que um dos Plenários votou desde então, o que espera sanção ou tem veto por votar e o que a Presidência enviou e ainda tramita). <a href="/busca?q=${encodeURIComponent(rotProp(k))}">Buscar</a></p>`; return; }
    document.title = `${rotProp(k)} · ${P.CFG.nome}`;
    const fontes = [p.camara && 'camara', p.senado && 'senado', (p.congresso || p.sancao || p.veto) && 'congresso'].filter(Boolean);
    if (p.camara) p.camara.url = `https://www.camara.leg.br/propostas-legislativas/${p.camara.id}`;
    const quem = p.autores || [], filiacao = a => !a.partido ? '' : ` (${esc(a.partido === 'S/PARTIDO' ? 'sem partido' : P.partido(a.partido))}${a.uf ? '-' + esc(a.uf) : ''})`;
    const nomes = quem.map(a => a.casa === 'senado' && !a.titulo ? `Senado Federal (${esc(a.nome)})` : (a.pid ? lParl(a.pid, a.nome) : esc(a.nome)) + filiacao(a));
    const a1 = quem.length ? quem[0].titulo || (quem[0].casa === 'senado' ? 'Senado' : quem[0].nome) : '', mais = p.n_autores - nomes.length;
    const de = /^(senadora|deputada|Câmara|Comiss|CPI|Defensoria|Mesa|Presidência|Procuradoria|Representação)/.test(a1) ? 'da' : /^(senador|deputado|Conselho|Ministério|Novo|Partido|Poder|Senado|Superior|Supremo|Tribunal)/.test(a1) ? 'do' : 'de';
    const autoria = p.executivo || !quem.length ? '' : ` ${de} ${quem[0].titulo ? quem[0].titulo + ' ' : ''}${nomes.join(', ')}${mais > 0 ? ` e mais ${num(mais)}` : ''}`;
    const outros = quais => { const ls = (p.outros || []).filter(quais); return ls.length ? ` ${P.maiuscula(P.outroNumero(p, ls[0]))}${ls.slice(1).map(k => ' e ' + rotProp(k)).join('')}.` : ''; };
    const vts = (p.votacoes || []).slice().reverse(), apelido = p.apelido || (p.mpv || {}).apelido;
    // a data da fonte é a da chegada: proposição que veio da outra Casa tem data de anos depois do seu número
    const depois = p.apresentacao && +p.apresentacao.slice(0, 4) > p.ano;
    const chegou = p.executivo ? ` ${p.tipo === 'MPV' ? 'editada pelo Presidente' : /^(PEC|MSC)$/.test(p.tipo) ? 'enviada pelo Poder Executivo' : 'enviado pelo Poder Executivo'}${!p.apresentacao ? '' : depois && !p.camara ? ` em ${p.ano}, que chegou ao Senado em ${data(p.apresentacao)}` : ' em ' + data(p.apresentacao)}` : !p.apresentacao ? '' : depois ? `, que chegou ${p.camara ? 'à Câmara' : 'ao Senado'} em ${data(p.apresentacao)}` : p.camara || p.origem === 'senado' ? `, de ${data(p.apresentacao)}` : `, que chegou ao Senado em ${data(p.apresentacao)}`;
    const lido = res && (res.texto_desc || 'texto oficial');
    // no alto, do que trata; aqui, os detalhes do texto e a ementa, que é como a Casa registrou
    const ementa = esc((p.ementa || '').replace(/\.\.+$/, '.'));
    const resumo = res && `${res.ficha !== res.dica ? `<p class="em-poucas">${esc(res.ficha)}</p>` : ''}<p class="fonte">Fonte: ${res.texto_lido ? `<a href="${esc(res.texto_lido)}" target="_blank" rel="noopener">${esc(lido)}</a>` : esc(lido)}${res.texto_desc && res.texto_data ? ' (' + data(res.texto_data) + ')' : ''}${res.fonte_lida_em ? ', lido em ' + data(res.fonte_lida_em) : ''}.</p>${ementa ? `<p class="sub emenof"><b>Ementa oficial:</b> ${ementa}</p>` : ''}`;
    const cam = caminho(p, !!res), onde = agora(p) + (cam ? '' : fonteDe(fontes, meta)), tramita = !res && ANDAMENTO.includes(p.fase) && dl(comoTramita(p, casaAtual(p)));
    alvo.innerHTML = `<div class="fch"><div class="cabf"><div class="trilha"><a href="/congresso">Congresso</a><a href="/congresso/proposicoes">Proposições</a></div><span id="acoes">${p.inteiro_teor ? `<a class="bt" href="${esc(p.inteiro_teor)}" target="_blank" rel="noopener">Inteiro teor</a>` : ''}</span>
        <h1>${esc(rotProp(k))}</h1>${apelido ? `<p class="cabf__ap">${esc(apelido)}</p>` : ''}<p class="cabf__sub">${res ? esc(res.dica) : ementa}</p>
        <p class="sub cabf__de">${esc(TIPO[p.tipo] || p.descricao_tipo || p.tipo)}${autoria}${chegou}.${outros(k => +k.split('-')[2] <= p.ano)}${outros(k => +k.split('-')[2] > p.ano)}${p.mp ? ` É o texto da ${lProp(p.mp)} com as mudanças do Congresso.` : ''}${(p.temas || []).length ? ` ${Q.temasDe(p.temas)}.` : ''}</p></div>
      ${res ? fx(`<div class="q g" id="emPoucas"><h2>Em detalhe</h2>${resumo}</div>`, q('p', 'Onde está agora', '', onde)) : tramita ? fx(q('', 'Onde está agora', '', onde), q('', 'Como tramita', '', `<div class="tramita">${tramita}</div>`)) : fx(q('i', 'Onde está agora', '', onde))}
      ${fx(mudou(res && res.mudou))}
      ${cam ? fx(q('i', 'O caminho', '', cam + fonteDe(p.supremo ? fontes.concat('supremo') : fontes, meta, '', !!p.executivo))) : ''}
      ${Q.manchetes(p.manchetes, `sobre ${/^(PEC|MPV|MSC)$/.test(p.tipo) ? 'a' : 'o'} ${esc(rotProp(k))}`)}
      ${vts.length ? fx(q('i', 'Como o Plenário votou', vts.length === 1 ? 'A única votação nominal desde 2023.' : `As ${num(vts.length)} votações nominais desde 2023, da mais recente para a mais antiga.`,
        Q.abre(vts.length, 6, n => `<ul class="vts vts--2">${vts.slice(0, n).map(linhaVoto).join('')}</ul>`, { rotulo: `Mostrar as ${num(vts.length)} votações` }) + fonteDe([...new Set(vts.map(v => v.casa))].sort(), meta))) : ''}
      ${(p.tramitacao || []).length ? fx(q('i', 'Tramitação na Câmara', '', `<div id="tram"></div>${fonteDe(['camara'], meta, 'tramitação oficial', !!p.executivo)}`)) : ''}</div>`;
    P.acoes('proposicao', k, rotProp(k));

    let sitAnt = null;
    const tram = (p.tramitacao || []).map(t => {
      const mudou = !!t.situacao && t.situacao !== sitAnt;
      if (t.situacao) sitAnt = t.situacao;
      return Object.assign({ mudou }, t);
    }).reverse();
    const el = document.getElementById('tram');
    if (!el) return;
    const desenha = n => { el.innerHTML = `<ol class="tempo">${tram.slice(0, n).map(t => `<li><time>${dataHora(t.data)}</time>${t.orgao ? ` · <small>${P.orgao(t.orgao, p.orgaos)}</small>` : ''}<b>${esc(t.descricao || '')}</b>${t.despacho ? `<p>${esc(t.despacho)}</p>` : ''}${t.mudou ? `<p class="tempo__sit">A situação passou a ser: <b>${esc(frase(t.situacao))}</b></p>` : ''}</li>`).join('')}</ol>${n < tram.length ? `<button class="ver" type="button" id="tramTudo">Mostrar os ${num(tram.length)} andamentos</button>` : ''}`; };
    el.onclick = ev => { if (ev.target.closest('#tramTudo')) desenha(tram.length); };
    desenha(6);
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
