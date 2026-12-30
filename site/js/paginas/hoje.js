/* Hoje no Congresso: três quadros com o número do dia (prazos, o que é novo e a agenda) e, embaixo, uma faixa por assunto. As
   frases são montadas aqui, por regra fixa, com os números do recorte hoje.json (as regras de leitura estão em
   recortes/leitura.py e descritas em /sobre). O texto curto de cada proposição é o resumo já aprovado (textos/resumos) ou, sem
   ele, a ementa oficial, com esse rótulo. */
(function () {
  'use strict';
  const { esc, json, num, data, dataHora, diaSemana, lParl, lPart, lProp, tagCasa, rotProp, frase } = P;
  const { fx, q, bh, linha, lk, n, pc, plural, marcas, pes, av, fotoPar } = Q;
  const el = id => document.getElementById(id);

  // ---------- texto ----------
  const pl = (n, um, varios) => `${num(n)} ${n === 1 ? um : varios}`;
  const ddmm = s => data(s).slice(0, 5);
  // "A, B e C"; passando do limite, "A, B, C e mais 4"
  function enumera(itens, limite) {
    const mostra = itens.slice(0, limite || itens.length), resto = itens.length - mostra.length;
    if (resto) return `${mostra.join(', ')} e mais\u00a0${num(resto)}`;
    return mostra.length > 1 ? `${mostra.slice(0, -1).join(', ')} e ${mostra[mostra.length - 1]}` : (mostra[0] || '');
  }
  // texto da fonte para o meio de uma frase: "TRANSFORMADA EM NORMA JURÍDICA" → "transformada em norma jurídica"
  const emFrase = s => { const t = frase(s || ''); return /^[A-ZÀ-Ý][a-zà-ÿ]/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t; };
  const faltam = d => d === 0 ? 'vence hoje' : d === 1 ? 'vence amanhã' : `faltam ${d} dias`;
  // "30/11 12h18"; andamento que a fonte registra só com a data fica "30/11"
  const quando = s => /T00:00/.test(s || '') || !/T/.test(s || '') ? ddmm(s) : dataHora(s).replace(/\/\d{4}/, '');
  // item sem ficha no painel (o coletor ainda não achou a origem) leva à página oficial dele
  const nomePrazo = p => p.chave ? lProp(p.chave) : p.url ? `<a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.identificacao || 'matéria')}</a>` : esc(p.identificacao || 'matéria');
  // o que é a proposição: o nome de uso, quando ela tem um, e o resumo aprovado; sem resumo, a ementa oficial, com esse rótulo
  let RES = {};   // { chave: resumo }, só das proposições que a página cita
  const resumoOuEmenta = (chave, ementa) => P.doQueTrata(RES, chave, ementa);
  const nomeOuResumo = p => esc(p.apelido || '') || resumoOuEmenta(p.chave, p.ementa);
  const apelido = p => p.apelido ? `<p class="item__nome">${esc(p.apelido)}</p>` : '';
  const PLENARIO = { camara: 'Plenário da Câmara', senado: 'Plenário do Senado', congresso: 'Congresso Nacional' };
  const nomeEvento = e => e.plenario ? `${e.tipo || 'Sessão'} do ${PLENARIO[e.casa] || e.orgao_nome}` : `${e.tipo || 'Reunião'} (${e.orgao || e.orgao_nome})`;
  const itensDe = e => e.n_itens ? pl(e.n_itens, 'item em pauta', 'itens em pauta') : '';
  // sessão de Plenário ou reunião que delibera; "Sessão não deliberativa", solene e especial ficam fora, a não ser que tragam pauta
  const deliberativa = e => e.n_itens > 0 || (!/n[aã]o deliberativa|solene|especial/i.test(e.tipo || '') && (e.plenario || /delibera/i.test(e.tipo || '')));
  const comExecutivo = e => e.executivo && e.executivo.length > 0;
  const comoCaiu = e => e.estado === 'adiada' ? 'adiada' : /n[aã]o realizad/i.test(e.situacao || '') ? 'não realizada' : 'cancelada';
  const emRecesso = h => h.recesso && h.hoje >= h.recesso.inicio;
  // dado no formato anterior (vale o recorte antigo quando a validação reprova o novo): a página continua de pé
  const andamentosDe = h => h.andamentos || (h.tramitacoes || []).map(t => ({ chave: t.chave, ementa: t.ementa, data: t.data, orgao: t.orgao, nivel: 'normal', codigo: null, rotulo: t.descricao, texto: t.despacho, outros: [], n_outros: 0 }));
  const tem = (a, cod) => a.codigo === cod || (a.outros || []).some(o => o.codigo === cod);
  // os prazos de medida provisória e de sanção dos próximos 30 dias, um grupo por data; o recorte de antes de 25/12/2026 traz só a
  // data, o tipo e o número
  const TIPO_PRAZO = { mp: ['medida provisória no fim da validade', 'medidas provisórias no fim da validade'], sancao: ['projeto à espera de sanção ou veto', 'projetos à espera de sanção ou veto'] };
  function prazosPorData(h) {
    const l = ((h.quadro || {}).dias || []).filter(x => x[0] >= h.hoje && x[1] in TIPO_PRAZO).map(([fim, tipo, id, chave, ap, ementa, url]) => ({ fim, tipo, identificacao: id, chave: chave || P.chaveDeTexto(id), apelido: ap, ementa, url, dias: P.faltam(fim) }));
    return [...new Set(l.map(p => p.fim))].sort().map(d => [d, l.filter(p => p.fim === d).sort((a, b) => a.tipo.localeCompare(b.tipo))]);
  }
  const porTipo = l => Object.keys(TIPO_PRAZO).map(t => [t, l.filter(p => p.tipo === t).length]).filter(x => x[1]).map(([t, k]) => pl(k, ...TIPO_PRAZO[t]));

  // ---------- os três quadros do alto ----------
  /* cada um devolve: peso (o assunto mais pesado do dia vai no quadro cheio, também em dia calmo), n (o número, a hora ou a palavra
     em destaque), t (o que ele conta), l (até três linhas: [título, à direita, texto]) e r (o resto, numa frase). A regra é a mesma
     todo dia e está descrita em /sobre#leitura. */
  function quadroPrazos(h) {
    const por = prazosPorData(h), ab = h.prazos_7 || [], urg = ab.filter(p => p.dias <= 1), l = urg.length ? urg : ab, dias = new Set(l.map(p => p.fim.slice(0, 10)));
    const qual = p => p.tipo === 'MP' || p.tipo === 'mp' ? 'fim da validade' : 'sanção ou veto';
    // uma linha por dia: "Segunda-feira, 11/01 · faltam 18 dias · 29 projetos à espera de sanção ou veto, entre eles…"
    const porDia = ([d, g]) => {
      const nomes = g.filter(p => p.apelido).slice(0, 2).map(p => esc(p.apelido)), so = g.length === nomes.length ? ': ' : g.every(p => p.tipo === 'mp') ? ', entre elas ' : ', entre eles ';
      return [`<a href="/congresso?dia=${d}#vence" data-dia="${d}">${P.maiuscula(diaSemana(d))}, ${ddmm(d)}</a>`, faltam(g[0].dias), enumera(porTipo(g)) + (nomes.length ? so + enumera(nomes) : '')];
    };
    // até três prazos, um por linha, e os dias seguintes até completar três linhas; mais do que isso, uma linha por dia
    const linhas = (itens, lado, vistos) => itens.length > 3 ? por.slice(0, 3).map(porDia) : itens.map(p => [nomePrazo(p), lado(p), nomeOuResumo(p)]).concat(por.filter(x => !vistos.has(x[0])).slice(0, 3 - itens.length).map(porDia));
    if (l.length) {
      const t = `${l.length === 1 ? 'prazo vence' : 'prazos vencem'} ${!urg.length ? 'nos próximos 7 dias' : dias.size > 1 ? 'entre hoje e amanhã' : l[0].dias ? 'amanhã' : 'hoje'}`;
      return { peso: urg.length ? 100 : 60, n: num(l.length), t, l: linhas(l, p => urg.length ? qual(p) : ddmm(p.fim), dias), r: '' };
    }
    const [dia, g] = por[0] || [];
    return dia ? { peso: 40, n: ddmm(dia), t: `próxima data, daqui a ${pl(g[0].dias, 'dia', 'dias')}`, l: g.length > 3 ? por.slice(0, 3).map(porDia) : linhas(g, qual, new Set([dia])), r: '' }
      : { peso: 0, n: 'Sem prazo', t: `até ${ddmm((h.quadro || {}).ate || h.hoje)}`, l: [], r: 'Nenhuma medida provisória perde a validade e nenhum projeto espera sanção nesse período.' };
  }
  function quadroNovo(h) {
    const and = andamentosDe(h), perdas = and.filter(a => tem(a, 'perdeu_eficacia')), altos = and.filter(a => a.nivel === 'alto' && !tem(a, 'perdeu_eficacia'));
    const outros = and.filter(a => a.nivel === 'normal'), mps = h.mpvs_novas || [], vetos = h.vetos_novos || [], vots = Q.porProjeto(h.votacoes || []), mud = h.mudancas || [];
    const partes = [
      [80, perdas, 'medida provisória perdeu a eficácia', 'medidas provisórias perderam a eficácia', a => [lProp(a.chave), ddmm(a.data), nomeOuResumo(a)]],
      [75, mps, 'medida provisória editada', 'medidas provisórias editadas', m => [lProp(m.chave), `vale até ${ddmm(m.prazo)}`, nomeOuResumo(m)]],
      [74, vetos, 'veto novo', 'vetos novos', v => [`<a href="${esc(v.url)}" target="_blank" rel="noopener">${esc(rotProp(v.chave))}</a>`, v.total ? 'total' : 'parcial', esc(v.assunto || v.ementa || '')]],
      [72, h.supremo || [], 'decisão do Supremo no Diário Oficial', 'decisões do Supremo no Diário Oficial', x => [x.k ? lProp(x.k, x.n) : `<a href="/congresso/supremo">${esc(x.n)}</a>`, ddmm(x.p), esc(x.f)]],
      [70, altos, 'andamento de peso em proposição do Executivo', 'andamentos de peso em proposições do Executivo', a => [lProp(a.chave), esc(emFrase(a.rotulo)), nomeOuResumo(a)]],
      [65, vots, 'projeto teve votação nominal em Plenário', 'projetos tiveram votação nominal em Plenário', v => [P.lVot(v.id, v.rot), `${v.casa === 'camara' ? 'Câmara' : 'Senado'}, ${ddmm(v.data)}`, `${esc((v.fim || [])[1] || Q.resultado(v))}. ${nomeOuResumo({ apelido: v.ap, chave: v.prop, ementa: v.ementa })}`]],
      [30, mud, 'mudança nas bancadas', 'mudanças nas bancadas', m => [lParl(m.id, m.nome), ddmm(m.data), Q.trocou(m)]],
      [20, outros, 'proposição do Executivo andou', 'proposições do Executivo andaram', a => [lProp(a.chave), ddmm(a.data), nomeOuResumo(a)]],
    ].filter(x => x[1].length);
    if (!partes.length) {
      const ult = [['camara', 'na Câmara'], ['senado', 'no Senado']].map(([c, em]) => [(((h.quadro || {}).ultimas || {})[c] || []).slice(-1)[0], em]).filter(x => x[0]).sort((a, b) => b[0][1].localeCompare(a[0][1]))
        .map(([v, em]) => [P.lVot(v[0], v[2]), ddmm(v[1]), `Última votação ${em} com orientação do Governo: ${v[4] ? esc(emFrase(v[4])) + ', ' : ''}${num(v[7])} a ${num(v[8])}`]);
      return { peso: 0, n: 'Nada novo', t: `desde ${diaSemana(h.desde)}, ${ddmm(h.desde)}`, l: ult, r: 'Sem votação nominal, medida provisória, veto ou andamento de proposição do Executivo.' };
    }
    const [peso, l, um, varios, linhaDe] = partes[0], resto = partes.slice(1, 3).map(x => pl(x[1].length, x[2], x[3]));
    return { peso, n: num(l.length), t: l.length === 1 ? um : varios, l: l.slice(0, 3).map(linhaDe), r: resto.length ? `Também: ${enumera(resto)}.` : '' };
  }
  function quadroAgenda(h) {
    const hoje = h.pauta_hoje || [], fora = h.fora_hoje || [], sess = hoje.filter(e => e.plenario && deliberativa(e)), reun = hoje.filter(e => !e.plenario && deliberativa(e)), caiu = fora.find(e => e.plenario && deliberativa(e));
    const comPauta = e => [e.n_itens ? itensDe(e) + (comExecutivo(e) ? `, ${num(e.n_exec || e.executivo.length)} do Executivo` : '') : '', e.situacao ? esc(frase(e.situacao)) : ''].filter(Boolean).join('. ');
    const cancelados = (k, mais = '') => k ? `${P.maiuscula(mais + pl(k, 'evento cancelado ou adiado', 'eventos cancelados ou adiados'))} hoje.` : '';
    const casa = e => esc(PLENARIO[e.casa] || e.orgao_nome), exec = reun.filter(comExecutivo).length, cedo = reun.map(e => e.hora || '').filter(Boolean).sort()[0];
    const comissoes = reun.length ? [[lk('/congresso/pauta?dia=' + h.hoje, 'Comissões'), cedo ? `a partir das ${P.hora(cedo)}` : '', pl(reun.length, 'reunião deliberativa', 'reuniões deliberativas') + (exec ? `, ${num(exec)} com proposição do Executivo` : '')]] : [];
    if (sess.length > 1) return { peso: 90, n: num(sess.length), t: 'sessões deliberativas de Plenário hoje', l: sess.slice(0, 3).map(e => [casa(e), P.hora(e.hora), comPauta(e)]).concat(comissoes), r: cancelados(fora.length) };
    if (sess.length) return { peso: 90, n: P.hora(sess[0].hora) || 'Hoje', t: esc(nomeEvento(sess[0])), l: (comPauta(sess[0]) ? [['Na pauta', '', comPauta(sess[0])]] : []).concat(comissoes), r: cancelados(fora.length) };
    if (caiu) return { peso: 85, n: P.maiuscula(comoCaiu(caiu)), t: esc(nomeEvento(caiu)), l: [['Estava marcada', caiu.hora ? `para ${P.hora(caiu.hora)}` : 'para hoje', itensDe(caiu)], ...comissoes], r: cancelados(fora.length - 1, 'mais ') };
    if (reun.length) {
      const ord = reun.slice().sort((a, b) => comExecutivo(b) - comExecutivo(a));
      return { peso: 55, n: num(reun.length), t: `${reun.length === 1 ? 'reunião deliberativa' : 'reuniões deliberativas'} de comissão hoje`, l: ord.slice(0, 3).map(e => [esc(e.orgao_nome || e.orgao), P.hora(e.hora), comPauta(e)]), r: cancelados(fora.length) };
    }
    // sem sessão nem reunião hoje: o que vem a seguir
    const quandoE = d => `${P.maiuscula(diaSemana(d))}, ${ddmm(d)}`;
    const prox = [...(h.pauta_semana || []).filter(deliberativa), ...(h.proximo_evento ? [h.proximo_evento] : [])].slice(0, 2).map(e => [quandoE(e.data), P.hora(e.hora), esc(e.titulo || nomeEvento(e))]);
    if (emRecesso(h)) return { peso: 10, n: 'Recesso', t: `parlamentar até ${data(h.recesso.fim)}`, l: prox.concat([[quandoE(h.recesso.fim), '', 'Câmara e Senado voltam a trabalhar']]), r: 'Sessões só com convocação extraordinária.' };
    return { peso: 15, n: 'Sem sessão', t: `nem reunião deliberativa ${fora.length ? 'mantida' : 'marcada'} hoje`, l: prox, r: cancelados(fora.length) };
  }
  const SETA = '<svg viewBox="0 0 7 12" aria-hidden="true"><path d="M1 1l5 5-5 5"/></svg>';
  function quadros(h) {
    const tres = [['Prazos', 'vence', 'Ver os prazos', quadroPrazos(h)], ['Novo', 'novo', 'Ver o que é novo', quadroNovo(h)], ['Agenda', 'agenda', 'Ver a agenda', quadroAgenda(h)]];
    const maior = Math.max(...tres.map(x => x[3].peso)), cheio = tres.findIndex(x => x[3].peso === maior);
    el('hojeResumo').innerHTML = tres.map(([tit, alvo, ir, x], i) => `<section${i === cheio ? ' class="cheio"' : ''}><h2>${tit}</h2>
      <p class="tres__f"><strong${/^[\d.\/h]+$/.test(x.n) ? '' : ' class="pal"'}>${x.n}</strong> ${x.t}</p>
      ${x.l.length ? `<ul>${x.l.map(([a, lado, txt]) => `<li><span class="tres__i"><b>${a}</b>${lado ? `<span>${lado}</span>` : ''}</span>${txt ? `<span class="tres__x${x.l.length > 1 ? ` tres__x--${x.l.length > 2 ? 2 : 3}` : ''}">${txt}</span>` : ''}</li>`).join('')}</ul>` : ''}
      ${x.r ? `<p class="tres__r">${x.r}</p>` : ''}<a class="tres__ir" href="#${alvo}">${ir}${SETA}</a></section>`).join('');
  }

  // ---------- prazos: os números, o calendário dos próximos 30 dias, a lista do dia escolhido e as medidas provisórias em vigor ----------
  const corPrazo = d => d <= 3 ? 'atencao' : '';
  const quandoVence = (fim, dias) => `<span class="item__quando">${ddmm(fim)}<br><b class="${corPrazo(dias)}">${faltam(dias)}</b></span>`;
  const oficial = u => u ? `<a href="${esc(u)}" target="_blank" rel="noopener" class="ext">oficial</a>` : '';
  const linhaPrazo = (p, semQuando, semTipo) => `<li class="item${semQuando ? ' item--sem-quando' : ''}">${semQuando ? '' : quandoVence(p.fim, p.dias)}
      <div class="item__o"><div class="item__tit">${nomePrazo(p)}${semTipo ? '' : ` <span class="andou">${p.tipo === 'mp' ? 'Fim da validade' : 'Sanção ou veto'}</span>`}</div>${apelido(p)}<p class="item__txt">${resumoOuEmenta(p.chave, p.ementa)}</p></div>
      <span class="item__lado">${oficial(p.url)}</span></li>`;
  // três ou mais prazos na mesma data viram uma linha só: os que têm nome conhecido vêm escritos, e o botão abre a lista do dia
  function grupoPrazo(d, g) {
    const nomes = g.filter(p => p.apelido).map(p => esc(p.apelido)), k = Math.min(3, nomes.length);
    return `<li class="item">${quandoVence(d, g[0].dias)}
      <div class="item__o"><div class="item__tit">${P.maiuscula(enumera(porTipo(g)))}</div>${k ? `<p class="item__txt">${g.length > k ? `${nomes.slice(0, k).join(', ')} e mais\u00a0${num(g.length - k)}` : enumera(nomes)}</p>` : ''}
      <button type="button" class="lnk" data-dia="${d}">Ver ${g.length > 9 ? 'a lista' : `os ${num(g.length)}`}</button></div><span></span></li>`;
  }
  // o calendário: as semanas inteiras de hoje até o fim da janela de 30 dias; o dia com prazo é um botão, e quanto mais prazos, mais escuro
  function calendario(h, por, ate) {
    const iso = d => d.toISOString().slice(0, 10), dia = s => new Date(s + 'T12:00:00Z'), soma = (d, k) => new Date(+d + k * 864e5);
    const ini = dia(h.hoje), fim = dia(ate), sems = [];
    for (let s = soma(ini, -((ini.getUTCDay() + 6) % 7)); s <= fim; s = soma(s, 7)) sems.push([0, 1, 2, 3, 4, 5, 6].map(k => soma(s, k)));
    const cel = d => {
      if (d < ini || d > fim) return '<td></td>';
      const k = iso(d), l = (por.find(x => x[0] === k) || [])[1] || [], hoje = k === h.hoje, rot = `<time class="cal__d" datetime="${k}">${hoje ? 'hoje' : d.getUTCDate() + (d.getUTCDate() === 1 ? ' ' + Q.MES[d.getUTCMonth()] : '')}</time>`;
      if (!l.length) return `<td${hoje ? ' class="hoje"' : ''}>${rot}</td>`;
      return `<td${hoje ? ' class="hoje"' : ''}><button type="button" data-dia="${k}" aria-pressed="false" class="${l.length > 9 ? 'c3' : l.length > 3 ? 'c2' : 'c1'}">${rot}<b>${num(l.length)}</b><span class="vis-oculto">${diaSemana(k)}, ${data(k)}: ${porTipo(l).join(', ')}</span></button></td>`;
    };
    return `<div class="cal__w"><table class="cal"><caption class="vis-oculto">Prazos por dia, de ${data(h.hoje)} a ${data(ate)}</caption><thead><tr>${['seg', 'ter', 'qua', 'qui', 'sex', 'sáb', 'dom'].map(x => `<th scope="col">${x}</th>`).join('')}</tr></thead><tbody>${sems.map(s => `<tr>${s.map(cel).join('')}</tr>`).join('')}</tbody></table></div>`;
  }
  // a lista ao lado do calendário: os próximos a vencer ou o dia em que se clicou
  function listaPrazos(h, por, dia) {
    if (dia) {
      const l = por.find(x => x[0] === dia)[1], um = porTipo(l).length === 1, aba = l.some(p => p.tipo === 'sancao') ? '?aba=sancao&fim=' + dia : '?aba=mpv';
      return `<h2>${P.maiuscula(diaSemana(dia))}, ${data(dia)}</h2><p class="sub">${P.maiuscula(enumera(porTipo(l)))}</p>${Q.abre(l.length, 4, k => `<ul class="itens">${l.slice(0, k).map(p => linhaPrazo(p, true, um)).join('')}</ul>`, { rotulo: `Mostrar os ${num(l.length)}`, pe: `${lk('/congresso/prazos' + aba, 'Abrir na tabela', 'ver')}<button type="button" class="ver" data-dia="">Voltar aos próximos</button>` })}`;
    }
    const res = h.prazos_resolvidos_7 || [], perto = por.filter(([, g], i) => g[0].dias <= 7 || i < 4);   // a janela de 7 dias inteira e, até quatro datas, as seguintes
    const nota = res.length ? `<p class="nota">${pl(res.length, 'prazo dos próximos 7 dias já teve desfecho e saiu', 'prazos dos próximos 7 dias já tiveram desfecho e saíram')} do alerta: ${enumera(res.map(p => `${nomePrazo(p)} (${esc(emFrase(p.desfecho))})`), 6)}.</p>` : '';
    return `<h2>Os próximos a vencer</h2>${perto.length ? `<ul class="itens">${perto.map(([d, g]) => g.length <= 2 ? g.map(p => linhaPrazo(p)).join('') : grupoPrazo(d, g)).join('')}</ul>` : '<p class="vazio">Nenhum prazo em aberto de medida provisória ou de sanção vence nos próximos 30 dias.</p>'}${nota}`;
  }
  // a validade que resta de cada medida provisória, na mesma escala
  function mpvsEmVigor(h) {
    const l = (h.quadro && h.quadro.mpvs || []).filter(m => m[3] != null && m[3] >= 0);
    if (!l.length) return '';
    const mx = Math.max(120, ...l.map(m => m[3])), k = 8, meio = Math.ceil(Math.min(l.length, k) / 2);
    const linhas = l.slice(0, k).map(([ch, nome, fim, dias]) => [`${lProp(ch, nome)} <span class="nada">${esc(rotProp(ch))}</span>`, `<span class="nada">${ddmm(fim)}</span>&ensp;<b class="${dias <= 15 ? 'atencao' : ''}">${plural(dias, 'dia', 'dias')}</b>`, dias, null, dias <= 15 ? 'v' : '']);
    return q('i', 'Medidas provisórias em vigor', 'Dias que faltam para perder a validade se o Congresso não votar', `<div class="duas duas--mps">${bh(linhas.slice(0, meio), mx)}${linhas.length > meio ? bh(linhas.slice(meio), mx) : ''}</div>${l.length > k ? lk('/congresso/prazos?aba=mpv', `Ver as ${n(l.length)} medidas provisórias`, 'ver') : ''}`);
  }
  function prazos(h, meta) {
    const Qd = h.quadro, ate = Qd && Qd.ate, por = prazosPorData(h), maior = por.reduce((a, x) => x[1].length > a[1].length ? x : a, ['', []]);
    const outros = Qd ? Qd.dias.filter(x => x[0] >= h.hoje && !(x[1] in TIPO_PRAZO)).length : 0, nMp = Qd ? Qd.mpvs.filter(m => m[3] != null && m[3] >= 0).length : 0;
    el('hojePrazosTxt').textContent = !Qd ? '' : maior[1].length ? `O dia mais cheio até ${ddmm(ate)} é ${ddmm(maior[0])}: ${enumera(porTipo(maior[1]))}.` : `Nenhum prazo de medida provisória ou de sanção vence até ${ddmm(ate)}.`;
    const fila = Qd ? `<div class="quatro">${[[nMp, '?aba=mpv', 'medidas provisórias em vigor'], [Qd.sancao, '?aba=sancao', 'projetos à espera de sanção ou veto'], [Qd.vetos[0], '?aba=vetos', 'vetos que o Congresso não votou'], [Qd.vetos[1], '?aba=vetos', 'vetos que trancam a pauta']].map(([v, u, t]) => `<a href="/congresso/prazos${u}"><strong>${n(v)}</strong><span class="sub">${t}</span></a>`).join('')}</div>` : '';
    el('hojePrazos').innerHTML = fila + fx(Qd ? q('', `Calendário até ${ddmm(ate)}`, por.length ? 'Quantos prazos vencem em cada dia. Clique em um dia para ver quais' : 'Quantos prazos vencem em cada dia',
      calendario(h, por, ate) + (outros ? `<p class="nota">Mais ${pl(outros, 'prazo regimental de outro tipo', 'prazos regimentais de outros tipos')} no período. ${lk('/congresso/prazos?aba=outros', 'Ver')}</p>` : '')) : '', '<div class="q" id="prazosDia" aria-live="polite"></div>', mpvsEmVigor(h))
      + P.fonteDe(['congresso'], meta, 'prazos oficiais calculados pelo Congresso, já com o recesso');
    const cx = el('hojePrazos'), mostra = pedido => {
      const dia = por.some(x => x[0] === pedido) ? pedido : '';
      el('prazosDia').innerHTML = listaPrazos(h, por, dia);
      cx.querySelectorAll('.cal [data-dia]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.dia === dia)));
      return dia;
    };
    // o dia escolhido fica no endereço (?dia=); clicar de novo no mesmo dia volta aos próximos
    cx.addEventListener('click', ev => {
      const b = ev.target.closest('[data-dia]');
      if (!b) return;
      const antes = P.param('dia', ''), dia = mostra(b.getAttribute('aria-pressed') === 'true' ? '' : b.dataset.dia);
      P.params({ dia });
      if (!b.isConnected) cx.querySelector(`.cal [data-dia="${dia || antes}"]`).focus({ preventScroll: true });   // o botão era da lista, que foi trocada
      // no celular a lista fica embaixo do calendário: se não estiver à vista, a página desce até ela
      const topo = el('prazosDia').getBoundingClientRect().top;
      if (dia && (topo < 0 || topo > innerHeight - 180)) el('prazosDia').scrollIntoView({ block: 'start' });
    });
    el('hojeResumo').addEventListener('click', ev => {
      const a = ev.target.closest('a[data-dia]');
      if (!a || ev.metaKey || ev.ctrlKey || ev.shiftKey) return;
      ev.preventDefault();
      P.params({ dia: mostra(a.dataset.dia) });
      el('prazosDia').scrollIntoView({ block: 'start' });
    });
    mostra(P.param('dia', ''));
  }

  // ---------- novo desde o último dia útil ----------
  let ORGAOS = {};   // sigla → nome dos órgãos da Câmara citados nos andamentos do dia (vem no recorte)
  // registro atrás do andamento principal: o que a fonte escreveu, sem leitura
  const registro = o => `<p class="item__txt">${quando(o.data)}${o.orgao ? ' · ' + P.orgao(o.orgao, ORGAOS) : ''} · <b>${esc(frase(o.rotulo))}</b>${o.texto ? ' · ' + esc(o.texto) : ''}</p>`;
  function andamento(a) {
    const k = a.n_outros || 0, rotina = a.nivel === 'rotina';
    const det = (!rotina && a.texto ? [`<p class="item__txt">${esc(a.texto)}</p>`] : []).concat((a.outros || []).map(registro));
    const chamada = !rotina && a.texto ? (k ? `Despacho e mais ${pl(k, 'registro', 'registros')}` : 'Despacho da fonte') : `Mais ${pl(k, 'registro', 'registros')}`;
    const nomeOrg = a.orgao ? P.orgao(a.orgao, ORGAOS) : '', longo = nomeOrg.replace(/<[^>]*>/g, '').length > 14;
    return `<li class="item"><span class="item__quando">${quando(a.data)}${nomeOrg && !longo ? `<span class="item__org">${nomeOrg}</span>` : ''}</span>
      <div class="item__o"><div class="item__tit">${lProp(a.chave)} <span class="andou${a.nivel === 'alto' ? ' andou--alto' : ''}">${esc(frase(a.rotulo))}</span></div>${apelido(a)}${longo ? `<p class="item__txt">${nomeOrg}</p>` : ''}
      <p class="item__txt">${rotina && a.texto ? esc(a.texto) : resumoOuEmenta(a.chave, a.ementa)}</p>
      ${det.length ? `<details class="mais"><summary>${chamada}</summary>${det.join('')}</details>` : ''}</div>
      <span></span></li>`;
  }
  function blocoAndamentos(h) {
    const and = andamentosDe(h), frente = and.filter(a => a.nivel !== 'rotina'), rotina = and.filter(a => a.nivel === 'rotina');
    ORGAOS = h.orgaos || {};
    if (!and.length) return { vazio: 'andamento de proposição do Executivo' };
    const total = h.n_andamentos || and.length;
    return {
      tit: 'Proposições do Executivo que andaram', sub: 'A ordem segue o peso do andamento, por regra fixa descrita em <a class="liga" href="/sobre#leitura">Sobre</a>',
      conta: pl(total, 'proposição do Executivo andou', 'proposições do Executivo andaram'),
      html: (frente.length ? `<ul class="itens">${frente.slice(0, 6).map(andamento).join('')}</ul>${frente.length > 6 ? `<details class="mais mais--bloco"><summary>Mais ${pl(frente.length - 6, 'proposição que andou', 'proposições que andaram')}</summary><ul class="itens">${frente.slice(6).map(andamento).join('')}</ul></details>` : ''}` : '<p class="vazio">Nenhum andamento além de registros de protocolo.</p>')
        + (rotina.length ? `<details class="mais mais--bloco"><summary>${pl(rotina.length, 'proposição só com registro de protocolo', 'proposições só com registro de protocolo')} (ofícios, mensagens e publicações)</summary><ul class="itens">${rotina.map(andamento).join('')}</ul></details>` : '')
        + (total > and.length ? `<p class="nota">Mostrando ${num(and.length)} de ${num(total)} proposições. <a href="/congresso/proposicoes?ordem=ult">Ver a carteira inteira</a></p>` : ''),
    };
  }
  function blocoMpvs(h) {
    const mps = h.mpvs_novas || [], vetos = h.vetos_novos || [];
    const it = mps.map(m => [m.data, lProp(m.chave), m.apelido, `MP editada em ${ddmm(m.data)}, vale até ${data(m.prazo)}. ${resumoOuEmenta(m.chave, m.ementa)}`])
      .concat(vetos.map(v => [v.data, `<a href="${esc(v.url)}" target="_blank" rel="noopener">${esc(rotProp(v.chave))}</a>`, v.assunto, `Veto ${v.total ? 'total' : 'parcial'} de ${ddmm(v.data)}${v.materia ? ` ao ${lProp(v.materia)}. ${resumoOuEmenta(v.materia, v.ementa)}` : `. ${resumoOuEmenta('', v.ementa)}`}`]));
    if (!it.length) return { vazio: 'medida provisória ou veto novo' };
    return { tit: 'Medidas provisórias e vetos', conta: [mps.length ? pl(mps.length, 'medida provisória editada', 'medidas provisórias editadas') : '', vetos.length ? pl(vetos.length, 'veto novo', 'vetos novos') : ''].filter(Boolean).join(' e '),
      html: `<ul class="itens">${it.sort((a, b) => b[0].localeCompare(a[0])).map(x => `<li class="item item--sem-quando"><div class="item__o"><div class="item__tit">${x[1]}</div>${apelido({ apelido: x[2] })}<p class="item__txt">${x[3]}</p></div></li>`).join('')}</ul>` };
  }
  function blocoVotacoes(h) {
    const vs = h.votacoes || [], tipos = (h.quadro || {}).tipos;
    if (!vs.length) return { vazio: 'votação nominal em Plenário' };
    const com = vs.filter(v => (v.og === 'S' || v.og === 'N') && v.gv != null), ig = com.filter(v => v.gv).length;
    // um item por projeto em cada Casa; as outras votações dele ficam atrás do botão
    const dia = v => `${ddmm(v.data)}${v.hora ? ' ' + v.hora : ''}`;
    const linhas = Q.porProjeto(vs).map(v => Q.votoProjeto(v, { tipos, txt: resumoOuEmenta(v.prop, v.ementa), quando: `${v.casa === 'camara' ? 'Câmara' : 'Senado'}, ${dia(v)}`, fim: v.fim,
      abre: v.mais.length ? `<details class="mais"><summary>Mais ${pl(v.mais.length, 'votação', 'votações')} deste projeto</summary><ul class="vts">${v.mais.map(x => Q.votoFilha(x, tipos, dia(x))).join('')}</ul></details>` : '' }));
    return { tit: 'Votações nominais em Plenário', conta: pl(vs.length, 'votação nominal', 'votações nominais'),
      sub: `${com.length ? `Com orientação do Governo, ${num(ig)} de ${num(com.length)} saíram como ele orientou. ` : ''}A barra cheia é o Sim`,
      html: `<ul class="vts">${linhas.slice(0, 5).join('')}</ul>${linhas.length > 5 ? `<details class="mais mais--bloco"><summary>Mais ${pl(linhas.length - 5, 'projeto votado', 'projetos votados')}</summary><ul class="vts">${linhas.slice(5).join('')}</ul></details>` : ''}` };
  }
  function blocoMudancas(h) {
    const ms = h.mudancas || [];
    if (!ms.length) return { vazio: 'mudança nas bancadas' };
    return { tit: 'Mudanças nas bancadas', conta: pl(ms.length, 'mudança nas bancadas', 'mudanças nas bancadas'),
      html: `${Q.abre(ms.length, 9, k => `<ol class="lid lid--gente">${ms.slice(0, k).map(m => `<li>${pes(av(fotoPar(m.id), m.nome), lParl(m.id, m.nome), Q.trocou(m))}<span class="nada">${m.casa === 'camara' ? 'Câmara' : 'Senado'}, ${ddmm(m.data)}</span></li>`).join('')}</ol>`, { passo: 39 })}${ms.some(m => m.de) ? lk('/congresso/bancadas#trocas', 'Ver as trocas dos últimos 180 dias', 'ver') : ''}` };
  }
  function blocoSupremo(h) {
    const l = h.supremo || [];
    if (!l.length) return { vazio: 'decisão do Supremo sobre norma federal' };
    return { tit: 'No Supremo', conta: pl(l.length, 'decisão do Supremo no Diário Oficial', 'decisões do Supremo no Diário Oficial'),
      html: `<ul class="itens">${l.slice(0, 5).map(x => `<li class="item item--sem-quando"><div class="item__o"><div class="item__tit">${x.k ? lProp(x.k, x.n) : esc(x.n)}</div><p class="item__txt">${esc(x.f)}. ${x.u ? `${esc(x.u.replace(/[.\s]+$/, ''))}. ` : ''}${x.a.map(([a, u]) => `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(a)}</a>`).join(' e ')}, de ${data(x.d)}${x.mais ? `, com efeito em mais ${pl(x.mais, 'norma', 'normas')}` : ''}.</p></div></li>`).join('')}</ul>${lk('/congresso/supremo', 'Ver as leis no Supremo', 'ver')}` };
  }
  function novo(h, meta) {
    const and = blocoAndamentos(h), mpvs = blocoMpvs(h), vots = blocoVotacoes(h), mud = blocoMudancas(h), sup = blocoSupremo(h), todos = [and, mpvs, vots, sup, mud];
    const cheios = todos.filter(b => b.html), vazios = todos.filter(b => !b.html);
    el('tDesde').innerHTML = `Novo desde <span class="nw">${diaSemana(h.desde)}, ${ddmm(h.desde)}</span>`;
    // o que entrou, contado; o que não teve registro, dito na mesma linha
    el('hojeDesde').textContent = `${cheios.length ? P.maiuscula(enumera(cheios.map(b => b.conta))) + '. ' : ''}${vazios.length ? `Sem ${enumera(vazios.map(b => b.vazio)).replace(/ e (?!.* e )/, ' nem ')}.` : ''}`;
    const bloco = b => `<h2>${b.tit}</h2>${b.sub ? `<p class="sub">${b.sub}</p>` : ''}${b.html}`;
    // as pessoas ocupam uma linha própria quando a coluna da direita já tem medidas provisórias ou votações
    const lado = [mpvs, vots, sup].filter(b => b.html), linhaDeGente = mud.html && (lado.length || !and.html);
    const direita = linhaDeGente || !mud.html ? lado : [mud];
    el('hojeNovo').innerHTML = (cheios.length ? fx(
      and.html ? `<div class="q ${direita.length ? 'g' : 'i'}">${bloco(and)}</div>` : '',
      direita.length ? (and.html ? `<div class="q p q--pilha">${direita.map(bloco).join('')}</div>` : direita.map(b => `<div class="q${direita.length === 1 ? ' i' : ''}">${bloco(b)}</div>`).join('')) : '',
      linhaDeGente ? `<div class="q i">${bloco(mud)}</div>` : '',
    ) : '') + P.fonteDe(['camara', 'senado', 'congresso'], meta, 'tramitação, votações e filiações oficiais de cada Casa', true);
  }

  // ---------- o Governo no Plenário: últimas votações e voto por ano ----------
  function quadro(h, meta) {
    const Qd = h.quadro;
    if (!Qd) { el('quadro').hidden = el('carteira').hidden = true; return; }
    const CASAS = [['camara', 'Câmara', 'na'], ['senado', 'Senado', 'no']], anos = [...new Set(CASAS.flatMap(([c]) => Object.keys(Qd.ano[c])))].sort(), este = anos[anos.length - 1];
    const conta = c => { const com = Qd.ultimas[c].filter(x => x[6] != null); return [com.filter(x => x[6] === true).length, com.length]; };
    const casas = CASAS.filter(([c]) => Qd.ultimas[c].length);
    el('hojeQuadroTxt').textContent = casas.length ? `Nas últimas votações nominais com orientação do Governo, saiu o que ele orientou em ${enumera(casas.map(([c, nome, em]) => `${num(conta(c)[0])} de ${num(conta(c)[1])} ${em} ${nome}`))}.` : '';
    const ult = casas.map(([c, nome]) => {
      const l = Qd.ultimas[c], [ig, com] = conta(c);
      return `<h3 class="tit3">${nome}: ${n(ig)} das últimas ${n(com)}</h3>${marcas(l, c, Qd.tipos, `${nome}: últimas ${l.length} votações com orientação do Governo; em ${ig} de ${com}, o resultado foi igual à orientação`)}<div class="eixo"><span>${data(l[0][1])}</span><span>${data(l[l.length - 1][1])}</span></div>`;
    }).join('');
    const taxa = (c, a) => { const x = Qd.ano[c][a]; return x && x[1] ? 100 * x[0] / x[1] : null; };
    const serie = CASAS.map(([c, nome]) => ({ v: anos.map(a => taxa(c, a)), c: Q.COR_CASA[c], n: `${nome} ${pc(taxa(c, este), 0)}` }));
    const dica = i => CASAS.map(([c, nome]) => { const x = Qd.ano[c][anos[i]]; return x ? `${nome} em ${anos[i]}: ${pc(taxa(c, anos[i]))} dos votos, em ${n(x[2])} votações` : ''; }).filter(Boolean).join('. ');
    el('hojeQuadro').innerHTML = fx(
      q('', 'Resultado das últimas votações', 'Para cima, saiu o que o Governo orientou; para baixo, o contrário', ult),
      q('', 'Votos dados com o governo, por ano', 'De todos os votos registrados, quantos seguiram a orientação', linha(serie, { h: 210, mn: 60, mx: 100, eixo: [60, 80, 100], fim: 1, dica, rot: anos, alt: serie.map(s => `${s.n} em ${este}`).join('; ') })),
    ) + P.comoCalcula(esc(Qd.definicao), 'governo') + P.fonteDe(['camara', 'senado'], meta, null, true);
  }

  // ---------- as proposições do Executivo em andamento: onde estão e as que não andam há mais tempo ----------
  function carteira(h, meta) {
    const Qd = h.quadro;
    if (!Qd) return;
    const soma = x => Object.values(x).reduce((a, b) => a + b, 0), fases = Object.entries(Qd.fases), total = fases.reduce((t, [, x]) => t + soma(x), 0), par = Qd.parados || [];
    const ROT = { 'Em tramitação': 'Medidas provisórias em tramitação', Congresso: 'Congresso, em sessão conjunta', 'Sanção': 'À espera de sanção' };
    // há quanto tempo cada projeto da Câmara e do Senado está sem registro novo; o recorte de antes de 25/12/2026 não traz a conta
    const sem = Qd.sem_registro || [], nSem = sem.reduce((a, b) => a + b, 0), ano = sem[4] || 0;
    el('hojeCarteiraTxt').textContent = `${pl(total, 'está em andamento', 'estão em andamento')}.${nSem ? ` Dos ${num(nSem)} projetos na Câmara e no Senado, ${ano ? `${num(ano)} ${ano === 1 ? 'está' : 'estão'} há mais de um ano sem registro novo` : 'nenhum está há mais de um ano sem registro novo'}.` : ''}`;
    const onde = `<h2>Onde cada uma está agora</h2>${bh(fases.map(([f, x]) => [lk('/congresso/proposicoes?fase=' + encodeURIComponent(f), esc(ROT[f] || f)), `<span class="nada">${Object.entries(x).map(([k, v]) => `${n(v)} ${k}`).join(', ')}</span>&ensp;${n(soma(x))}`, soma(x)]))}`;
    const tempo = nSem ? `<h2>Há quanto tempo sem registro novo</h2><p class="sub">Os ${num(nSem)} projetos que estão na Câmara ou no Senado</p>${bh(['Até 30 dias', 'De 31 a 90 dias', 'De 91 a 180 dias', 'De 181 dias a um ano', 'Mais de um ano'].map((t, i) => [t, n(sem[i]), sem[i], null, i === 4 ? '' : 'e']))}` : '';
    el('hojeCarteira').innerHTML = fx(
      `<div class="q q--pilha">${onde}${tempo}</div>`,
      par.length ? q('', 'Sem registro novo há mais tempo', 'Projetos do Executivo na Câmara ou no Senado, pela data do último registro', Q.tq([['Projeto'], ['Último registro', 1]], par.map(([ch, em, f, ult, , ap]) => [`${lProp(ch)}<span class="sub">${esc(ap || '') || resumoOuEmenta(ch, em)}</span>`, `${data(ult)}<span class="sub">${esc(f)}</span>`]))) : '',
    ) + P.fonteDe(['camara', 'senado', 'congresso'], meta, 'tramitação oficial de cada Casa', true);
  }

  // ---------- agenda: hoje e o que vem depois ----------
  function evento(e) {
    const sobra = (e.n_exec || 0) - (e.executivo || []).length;
    const exec = comExecutivo(e) ? `<p class="item__txt">Do Executivo: ${e.executivo.map(k => `<span class="nw">${lProp(k)}</span>`).join(', ')}${sobra > 0 ? ` e mais\u00a0${num(sobra)}` : ''}</p>` : '';
    // o título da sessão costuma repetir o tipo ("Sessão Deliberativa Extraordinária"): fica o mais completo dos dois
    const tipo = String(e.tipo || ''), tit = String(e.titulo || '').trim().replace(/SESSÃO/g, 'sessão').replace(/\.$/, '');
    const oque = !tit || /^Discussão e votação de propostas legislativas$/i.test(tit) ? tipo : P.semAcento(tit).startsWith(P.semAcento(tipo)) ? tit : `${tipo}. ${tit}`;
    return `<li class="item"><span class="item__quando"><b class="item__hora">${esc(P.hora(e.hora))}</b><br>${tagCasa(e.casa)}${e.situacao ? `<span class="item__org">${esc(e.situacao)}</span>` : ''}</span>
      <div class="item__o"><div class="item__tit">${esc(e.orgao_nome || e.orgao)}${e.plenario ? '' : ' <small>(' + esc(e.orgao) + ')</small>'}</div>
      <p class="item__txt">${esc(oque)}</p>${exec}</div>
      <span class="item__lado">${[e.n_itens ? pl(e.n_itens, 'item', 'itens') : '', oficial(e.url)].filter(Boolean).join(' · ')}</span></li>`;
  }
  function pauta(h, meta) {
    const hoje = h.pauta_hoje || [], fora = h.fora_hoje || [];
    const rel = hoje.filter(deliberativa), outros = hoje.length - rel.length;
    let topo;
    if (rel.length) {
      const peso = e => e.plenario ? 0 : comExecutivo(e) ? 1 : 2, ord = rel.slice().sort((a, b) => peso(a) - peso(b)), k = Math.max(4, ord.filter(e => peso(e) < 2).length), mais = ord.slice(k);
      topo = `<ul class="itens">${ord.slice(0, k).map(evento).join('')}</ul>${mais.length ? `<details class="mais mais--bloco"><summary>Mais ${pl(mais.length, 'reunião deliberativa de comissão', 'reuniões deliberativas de comissão')}</summary><ul class="itens">${mais.map(evento).join('')}</ul></details>` : ''}`;
    }
    else if (emRecesso(h)) topo = `<p class="vazio"><b>Recesso parlamentar</b> até ${data(h.recesso.fim)}. Sessões só com convocação extraordinária.</p>`;
    else topo = `<p class="vazio">Nenhuma sessão de Plenário ou reunião deliberativa ${fora.length ? 'mantida' : 'marcada'} para hoje.</p>`;
    // cancelamento e adiamento ditos com todas as letras: as sessões de Plenário e as reuniões com pauta pelo nome, o resto contado
    let canc = '';
    if (fora.length) {
      const nomeados = fora.filter(e => e.plenario || e.n_itens > 0).slice(0, 3), mais = fora.length - nomeados.length;
      const nomes = nomeados.map(e => `<b>${esc(nomeEvento(e))}</b> (${[comoCaiu(e), P.hora(e.hora), itensDe(e)].filter(Boolean).map(esc).join(', ')})`);
      const lista = nomes.length ? enumera(nomes.concat(mais ? [`${mais === 1 ? 'outro evento' : `outros ${num(mais)} eventos`}`] : [])) : pl(fora.length, 'evento', 'eventos');
      canc = `<p class="msg">Cancelados ou adiados hoje: ${lista}. <a href="/congresso/pauta?dia=${h.hoje}&todos=1&fora=1">Ver na pauta</a></p>`;
    }
    const semDelib = outros ? `<p class="nota">Mais ${pl(outros, 'evento mantido', 'eventos mantidos')} sem deliberação (audiências, seminários, solenidades). <a href="/congresso/pauta?dia=${h.hoje}&todos=1">Ver todos</a></p>` : '';
    const sess = rel.filter(e => e.plenario).length, reun = rel.length - sess, sem = (h.pauta_semana || []).length;
    el('hojeAgendaTxt').textContent = rel.length ? `Hoje, ${enumera([sess ? pl(sess, 'sessão deliberativa de Plenário', 'sessões deliberativas de Plenário') : '', reun ? pl(reun, 'reunião deliberativa de comissão', 'reuniões deliberativas de comissão') : ''].filter(Boolean))}.${sem ? ` Até o fim da semana, mais ${pl(sem, 'evento com pauta', 'eventos com pauta')}.` : ''}`
      : emRecesso(h) ? `Câmara e Senado voltam a trabalhar em ${data(h.recesso.fim)}.` : `Nada para votar hoje.${sem ? ` Até o fim da semana, ${pl(sem, 'evento com pauta', 'eventos com pauta')}.` : ''}`;
    el('hojePauta').innerHTML = canc + topo + semDelib;
    el('hojeAgendaFonte').innerHTML = P.fonteDe(['camara', 'senado', 'congresso'], meta, 'agenda oficial de cada Casa', true);
  }
  function semana(h) {
    const evs = h.pauta_semana || [], proximo = evs.length ? null : h.proximo_evento;
    const frente = evs.filter(e => (e.plenario && deliberativa(e)) || comExecutivo(e)), demais = evs.filter(e => !frente.includes(e));
    const porDia = lista => [...new Set(lista.map(e => e.data))].map(d => `<h3 class="dia">${esc(P.maiuscula(diaSemana(d)))}, ${data(d)}</h3><ul class="itens">${lista.filter(e => e.data === d).map(evento).join('')}</ul>`).join('');
    const resto = demais.length ? `<details class="mais mais--bloco"><summary>Ver ${demais.length === 1 ? 'a outra reunião' : `as outras ${num(demais.length)} reuniões e sessões`} com pauta na semana</summary>${porDia(demais)}</details>` : '';
    if (proximo) el('tSemana').textContent = 'Próximo evento marcado';
    el('hojeSemana').innerHTML = proximo ? porDia([proximo]) : (frente.length ? porDia(frente) : '<p class="vazio">Nenhuma sessão deliberativa de Plenário nem reunião com proposição do Executivo marcada até o fim desta semana.</p>') + resto;
  }

  // ---------- sua lista ----------
  async function minhaLista() {
    const caixa = el('hojeLista');
    const l = P.lista();
    el('hojeListaTxt').textContent = l.length ? 'O que você marcou em “Acompanhar”, guardado neste navegador.' : 'Sua lista está vazia. Use “Acompanhar” nas fichas de parlamentares, partidos, proposições, ministérios, municípios e estados: o que você marcar aparece aqui, guardado neste navegador.';
    el('lista').classList.toggle('so-tela', !l.length);   // lista vazia não vai para o papel
    if (!l.length) { caixa.innerHTML = ''; return; }
    // as linhas de emenda da cidade guardam o número do autor e o dia contado de uma data zero: nomes.json traz os dois
    const nomes = l.some(x => x.tipo === 'municipio') ? await json('nomes.json').catch(() => null) : null;
    const gov = l.some(x => x.tipo === 'ministerio') ? await json('governo.json').catch(() => null) : null;
    const linhas = await Promise.all(l.map(async x => {
      if (x.tipo === 'ministerio') {
        const m = gov && gov.pastas.find(p => p.slug === x.id), t = m && m.titular, a = m && m.anuncio;
        return { x, txt: m ? [t && `À frente: ${esc(t.nome)}${t.interino ? ', interinamente' : ''}`, a && !a.fica && (P.hojeISO() > a.assume ? `Posse de ${esc(a.nome)} marcada para ${data(a.assume)}` : `Em ${data(a.assume)}, assume ${esc(a.nome)}`),
          m.ind && pl(m.ind, 'indicação à espera do Senado', 'indicações à espera do Senado')].filter(Boolean).join('. ') : '' };
      }
      if (x.tipo === 'proposicao') {
        try { const p = (await P.fichaDaProposicao(x.id)) || {}; const ult = (p.tramitacao || []).slice(-1)[0];
          const sit = p.sit || (p.camara && p.camara.situacao);
          return { x, txt: `${esc(p.fase === '—' ? 'Sem desfecho na fonte' : p.fase || '')}${sit ? ' · ' + esc(frase(sit)) : ''}${ult ? ' · última tramitação em ' + data(ult.data) : ''}` }; } catch (e) { return { x, txt: '' }; }
      }
      if (x.tipo === 'municipio') {
        try { const m = await json(`municipio/${x.id}.json`), u = nomes && (m.emd || []).filter(e => e[6] != null).sort((a, b) => b[6] - a[6])[0];
          return { x, txt: u ? `Empenho de emenda mais novo em ${data(new Date(Date.parse(nomes.dia_zero + 'T00:00:00Z') + u[6] * 864e5).toISOString().slice(0, 10))}: ${esc(nomes.autores[u[3]][0])}, ${P.reais(u[4], true)} empenhados na cidade` : nomes ? 'Sem empenho de emenda desde 2023' : '' }; } catch (e) { return { x, txt: '' }; }
      }
      return { x, txt: '' };
    }));
    const link = x => x.tipo === 'parlamentar' ? lParl(x.id, x.rotulo) : x.tipo === 'partido' ? lPart(x.id) : x.tipo === 'municipio' ? P.lMun(x.id, x.rotulo) : x.tipo === 'estado' ? P.lEst(x.id, x.rotulo) : x.tipo === 'ministerio' ? `<a href="/ministerio?id=${encodeURIComponent(x.id)}">${esc(x.rotulo || x.id)}</a>` : lProp(x.id, x.rotulo);
    caixa.innerHTML = `<ul class="itens">${linhas.map(({ x, txt }) => `<li class="item"><span class="item__quando">${esc({ parlamentar: 'Parlamentar', partido: 'Partido', municipio: 'Município', estado: 'Estado', ministerio: 'Ministério', proposicao: 'Proposição' }[x.tipo] || '')}</span><div class="item__o"><div class="item__tit">${link(x)}</div>${txt ? `<p class="item__txt">${txt}</p>` : ''}</div><span class="item__lado"><button class="lnk" type="button" data-tira="${esc(x.tipo + '|' + x.id)}">Tirar</button></span></li>`).join('')}</ul>
      <p class="nota"><button class="lnk" type="button" id="listaExp">Exportar a lista</button> · <label class="lnk" style="cursor:pointer">Importar lista<input type="file" id="listaImp" accept=".json,application/json" hidden></label> <span id="listaMsg" role="status"></span></p>`;
    caixa.querySelectorAll('[data-tira]').forEach(b => b.onclick = () => { const [t, i] = b.dataset.tira.split('|'); P.salvarLista(P.lista().filter(x => !(x.tipo === t && x.id === i))); minhaLista(); });
    el('listaExp').onclick = () => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(P.lista(), null, 1)], { type: 'application/json' })); a.download = 'minha_lista_painel.json'; a.click(); };
    el('listaImp').onchange = ev => { const f = ev.target.files[0]; if (!f) return; f.text().then(t => { try { const n = JSON.parse(t); if (Array.isArray(n)) { const atual = P.lista(); n.forEach(i => { if (i && i.tipo && i.id && !atual.some(a => a.tipo === i.tipo && a.id === i.id)) atual.push(i); }); P.salvarLista(atual); minhaLista(); } else throw new Error('formato'); } catch (e) { el('listaMsg').textContent = 'Este arquivo não é uma lista exportada daqui.'; } }); };
  }

  async function iniciar() {
    try {
      const [h, meta, saude, res] = await Promise.all([json('hoje.json').then(P.noDia), json('meta.json'), json('saude.json').catch(() => null), P.resumosDe('hoje')]);
      RES = res;
      el('hojeData').textContent = `${P.maiuscula(diaSemana(h.hoje))}, ${data(h.hoje)}.${h.coleta ? ` Dados da atualização de ${data(h.coleta)}.` : ''}${h.recesso && h.hoje < h.recesso.inicio ? ` Recesso parlamentar de ${data(h.recesso.inicio)} a ${data(h.recesso.fim)}.` : ''}`;
      if (saude) {
        const falhas = Object.entries(saude.fontes).filter(([id, f]) => !f.ok && P.CASAS[id]);   // só as desta página: Câmara, Senado e Congresso
        if (falhas.length) el('hojeAlerta').innerHTML = `<p class="nota nota--falha"><b>Fonte com falha na última atualização:</b> ${falhas.map(([, f]) => esc(f.nome) + (f.ultimo_sucesso ? ' (vale o dado de ' + dataHora(f.ultimo_sucesso) + ')' : '')).join('; ')}. <a href="/dados">Detalhes</a></p>`;
      }
      quadros(h); prazos(h, meta); novo(h, meta); pauta(h, meta); semana(h); quadro(h, meta); carteira(h, meta);
    } catch (e) { P.falha('#hojeResumo', e, 'o resumo de hoje'); document.querySelectorAll('#conteudo > .banda:not(#lista)').forEach(s => { s.hidden = true; }); }
    await minhaLista();
    P.irParaAncora();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
