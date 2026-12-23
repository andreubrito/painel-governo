/* Ficha de parlamentar. No alto, foto, partido, estado e o lugar da bancada do partido na Casa; os números com a mediana dos
   colegas; e cinco abas: resumo (com comissões, cargos e cadastro), votos (posição entre os colegas, trimestre a trimestre e
   votos em Plenário), discursos (com o tom em relação ao governo), emendas (por ano e por município) e proposições.
   Na URL: aba= e os filtros tom=, votos= e aut=, que abrem a aba deles. */
(function () {
  'use strict';
  const { esc, json, num, pct, data, lPart, lProp, lVot, tagCasa, VOTOS, fonte } = P;

  const REGISTRADO = v => v === 'S' || v === 'N' || v === 'A' || v === 'O';
  const contraGoverno = v => (v.og === 'S' || v.og === 'N') && REGISTRADO(v.voto) && v.voto !== v.og;
  const contraPartido = v => !!v.mp && REGISTRADO(v.voto) && v.voto !== v.mp;
  const FILTROS_VOTO = [
    { id: '', rot: 'Mais recentes' },
    { id: 'governo', rot: 'Contra a orientação do Governo', frase: 'votos contra a orientação do Governo', tem: contraGoverno, total: p => p.n_votos_contra_governo },
    { id: 'partido', rot: 'Contra a maioria do partido', frase: 'votos contra a maioria do partido', tem: contraPartido, total: p => p.n_votos_contra_partido },
  ];
  // desfecho das proposições de autoria (recortes/gerar.py, _desfecho), na ordem da barra
  const DESFECHOS = [
    { id: 'norma', rot: 'viraram norma', curto: 'Virou norma' },
    { id: 'aprovada', rot: 'aprovadas na Casa de origem', curto: 'Aprovada na Casa de origem' },
    { id: 'tramitacao', rot: 'em tramitação na Casa de origem', curto: 'Em tramitação' },
    { id: 'encerrada', rot: 'arquivadas, retiradas ou prejudicadas', curto: 'Arquivada ou encerrada' },
    { id: 'sem', rot: 'sem situação na fonte', curto: 'Sem situação na fonte' },
  ];
  // o que a ficha traz (gerar.py): os 40 votos mais recentes, os 60 mais recentes de cada filtro de voto e as 80 proposições
  // mais recentes, no total e de cada desfecho. Cada lista é cortada aqui no mesmo número, para não ter lacuna
  const NA_FICHA = { votos: 40, votosPorFiltro: 60, autorias: 80 };

  function cifra(n, rot, regua) {
    return `<div class="cifra"><span class="cifra__n">${n}</span><span class="cifra__r">${rot}</span>${regua ? `<span class="cifra__regua">${regua}</span>` : ''}</div>`;
  }
  // deslocamento vertical fixo de cada ponto no gráfico de posição (o mesmo a cada visita), entre -1 e 1
  function desloca(id) {
    let h = 2166136261;
    for (let i = 0; i < id.length; i++) h = Math.imul(h ^ id.charCodeAt(i), 16777619) >>> 0;
    return (h % 2001) / 1000 - 1;
  }
  const rotTri = t => `${t.slice(5)}º trimestre de ${t.slice(0, 4)}`;

  // emendas individuais de que é autor (Portal da Transparência), por ano; nada aqui é comparado com votos
  function secaoEmendas(p) {
    const e = p.emendas;
    if (!e || !e.anos.length) return '';
    const t = e.anos.reduce((s, x) => [s[0] + x[1], s[1] + x[2], s[2] + x[4] + x[5]], [0, 0, 0]);
    const anos = `${e.anos[0][0]} a ${e.anos[e.anos.length - 1][0]}`;
    return `<section class="bloco" id="emendas"><div class="bloco__top"><h2>Emendas ao orçamento</h2><span class="contagem">emendas individuais de ${anos}</span></div>
      <div class="cifras"><div class="cifra"><span class="cifra__n">${P.reais(t[1], true)}</span><span class="cifra__r">empenhado</span></div>
        <div class="cifra"><span class="cifra__n">${P.reais(t[2], true)}</span><span class="cifra__r">pago, no ano e em restos a pagar</span></div>
        <div class="cifra"><span class="cifra__n">${num(t[0])}</span><span class="cifra__r">emendas</span></div></div>
      <div id="tEmAno"></div>
      <p class="nota"><a href="/emendas?autor=${encodeURIComponent(p.id)}&ano=todos&aba=emendas">Ver cada emenda no painel de emendas</a>. Empenho é a reserva do dinheiro; pagamento é a saída.${p.municipios && p.municipios.n_emendas ? ' <a href="#municipios">Municípios que receberam</a>.' : ''} Nada aqui é comparado com os votos dados em Plenário.</p>${fonte(e.fonte)}</section>`;
  }
  function tabelaEmendas(p) {
    const e = p.emendas, R = v => P.reais(v), C = P.reaisCsv;
    const val = (rot, id) => ({ id, rot, cls: 'n', ordem: 'desc', html: x => R(x[id]), csv: x => C(x[id]) });
    P.tabela('#tEmAno', { linhas: e.anos.map(x => ({ ano: x[0], n: x[1], emp: x[2], liq: x[3], pago: x[4], rap: x[5] })), nomeCsv: `emendas_${p.id}`, ordenar: 'ano', dir: 'desc', limite: 10,
      colunas: [{ id: 'ano', rot: 'Ano', html: x => `<a href="/emendas?autor=${encodeURIComponent(p.id)}&ano=${x.ano}&aba=emendas">${x.ano}</a>` }, { id: 'n', rot: 'Emendas', cls: 'n' }, val('Empenhado', 'emp'), val('Liquidado', 'liq'), val('Pago no ano', 'pago'), val('Restos a pagar pagos', 'rap')] });
  }

  // ---------- municípios: votos de 2026 e emendas, lado a lado ----------
  const CARGO_2026 = { deputado: 'deputado federal', senador: 'senador', governador: 'governador', presidente: 'presidente' };
  function secaoMunicipios(p) {
    const m = p.municipios;
    if (!m || !(m.n_votos || m.n_emendas)) return '';
    const v = m.votos, t = v && v.t1;
    return `<section class="bloco" id="municipios"><div class="bloco__top"><h2>Municípios: votos de 2026 e emendas</h2><span class="contagem">dois números, lado a lado</span></div>
      <p class="bloco__sub">${v ? `Em 2026 concorreu a ${CARGO_2026[v.cargo]}${v.uf !== 'BR' ? ' por ' + P.lEst(v.uf) : ''}${t ? ` e teve ${num(t.votos)} votos${v.t2 ? ' no 1º turno' : ''}` : ''}. ` : 'Não aparece entre os candidatos de 2026 a presidente, governador, senador ou deputado federal. '}Emendas: empenhos de 2023 em diante com aplicação em cada município. Uma coluna não explica a outra.</p>
      <div id="tMun"><p class="carregando">Carregando os municípios…</p></div><div id="fMun"></div></section>`;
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

  async function iniciar() {
    const id = P.param('id');
    const alvo = document.getElementById('ficha');
    if (!id) { alvo.innerHTML = '<p class="vazio">Escolha um parlamentar pela <a href="/busca">busca</a> ou pelas <a href="/congresso/bancadas">bancadas</a>.</p>'; return; }
    let p, gov, idx;
    try { [p, gov, idx] = await Promise.all([json(`parlamentar/${id}.json`), json('governismo.json'), json('parlamentares.json')]); } catch (e) { P.falha(alvo, e, 'a ficha deste parlamentar'); return; }
    document.title = `${p.nome} · ${P.CFG.nome}`;
    const camara = p.casa === 'camara';
    const daCasa = camara ? 'da Câmara' : 'do Senado', naCasa = camara ? 'na Câmara' : 'no Senado';
    const colegas = camara ? 'deputados' : 'senadores';
    const cargo = camara ? (p.sexo === 'F' ? 'Deputada federal' : 'Deputado federal') : (p.sexo === 'F' ? 'Senadora' : 'Senador');
    const exerc = (p.exercicio || []).map(([a, b]) => b ? `${data(a)} a ${data(b)}` : `desde ${data(a)}`).join('; ');
    let ctx2027 = '';
    if (p.eleito_2027) ctx2027 = `${esc(p.eleito_2027.situacao || '')}${p.eleito_2027.partido ? ' pelo ' + lPart(p.eleito_2027.partido) : ''}${p.eleito_2027.votos ? ' · ' + num(p.eleito_2027.votos) + ' votos' : ''} <small>(TSE)</small>`;
    else if (p.senado_2027) ctx2027 = `${esc(p.senado_2027.origem)} · ${lPart(p.senado_2027.partido)} <small>(TSE)</small>`;
    else if (camara && p.em_exercicio) ctx2027 = 'Fora da composição eleita para 2027 <small>(TSE)</small>';
    const g = p.governismo || {};
    const gp = p.governismo_partido || {};
    const fid = p.fidelidade || {}, par = p.participacao || {};
    const r = (idx.reguas || {})[p.casa] || {};
    const eu = idx.parlamentares.find(x => x.id === p.id) || {};
    const min = idx.minimo_votos || 30;

    const F1 = { p, g, gp, fid, par, r, eu, min, gov, camara, daCasa, naCasa, colegas, cargo, exerc, ctx2027 };
    alvo.innerHTML = praca(F1, idx) + faixa(F1);
    document.getElementById('acoes').append(P.botaoAcompanhar('parlamentar', p.id, p.nome));
    const temEmendas = (p.emendas && p.emendas.anos.length) || (p.municipios && (p.municipios.n_votos || p.municipios.n_emendas));
    const abas = { '': 'Resumo', votos: 'Votos' };
    if (p.discursos) abas.discursos = 'Discursos';
    if (temEmendas) abas.emendas = 'Emendas e cidades';
    abas.proposicoes = 'Proposições';
    const corpo = { '': abaResumo, votos: abaVotos, discursos: abaDiscursos, emendas: () => secaoEmendas(p) + secaoMunicipios(p), proposicoes: abaProposicoes };
    const depois = {
      '': () => {},
      votos: () => { votos(p); if (g.votos) { posicao(p, idx, r, { colegas, daCasa, min }); trimestres(p, naCasa); } },
      discursos: () => discursos(p, naCasa),
      emendas: () => { if (p.emendas && p.emendas.anos.length) tabelaEmendas(p); municipios(p); },
      proposicoes: () => { autorias(p, camara); if ((p.relatorias || []).length) relatorias(p); },
    };
    P.abasDaFicha(alvo, {
      abas, corpo: k => corpo[k](F1), depois: k => depois[k](),
      padrao: P.param('tom') && p.discursos ? 'discursos' : P.param('votos') ? 'votos' : P.param('aut') ? 'proposicoes' : '',
      onde: Object.fromEntries([['governo', 'votos'], ['votos', 'votos'], ['discursos', 'discursos'], ['emendas', 'emendas'], ['municipios', 'emendas'], ['autorias', 'proposicoes'], ['relatorias', 'proposicoes']].filter(x => x[1] in abas)),
    });
    P.irParaAncora();
  }

  // ---------- o alto da ficha ----------
  // a Casa inteira em azulejos, um por cadeira ocupada: a bancada do partido em branco
  function bancada(p, idx) {
    const casa = idx.parlamentares.filter(x => x.casa === p.casa && x.ex), n = casa.filter(x => x.partido === p.partido).length;
    if (!casa.length || !n) return '';
    const l = P.lajes([[n, 'acesa', p.partido], [casa.length - n, 'apagada', '']], { linhas: p.casa === 'camara' ? 14 : 6 });
    return `<figure class="bancada"><svg class="lajes" viewBox="0 0 ${l.w} ${l.h}" role="img" aria-label="${num(n)} de ${num(casa.length)} cadeiras">${l.svg}</svg>
      <figcaption>${lPart(p.partido)}: ${num(n)} ${n === 1 ? 'cadeira' : 'cadeiras'} de ${num(casa.length)} em exercício ${p.casa === 'camara' ? 'na Câmara' : 'no Senado'}</figcaption></figure>`;
  }
  // "Líder" + "Governo na CD" → "Líder do Governo na Câmara"; "Líder do Senado Federal" + "Liderança de Partido no Senado Federal" → "Líder do partido no Senado"
  function fraseLider(l) {
    const b = String(l.bancada || '').replace(/^Liderança /, '').replace('de Partido', 'do partido').replace('de Bloco', 'do bloco')
      .replace(/ na CD$/, ' na Câmara').replace(/ no (CN|Congresso Nacional)$/, ' no Congresso').replace(/ no Senado Federal$/, ' no Senado');
    const de = /^d[oa] /.test(b) ? '' : b.includes(',') ? 'do bloco ' : /^(Federação|Maioria|Minoria|Oposição|Bancada|REDE)/.test(b) ? 'da ' : 'do ';
    return `${l.cargo.replace(/ do (Senado Federal|Congresso Nacional)$/, '')} ${de}${b}`;
  }
  function praca(f, idx) {
    const p = f.p, lugar = P.UFS[p.uf] ? ` por ${P.lEst(p.uf)}` : '';
    const sit = p.em_exercicio ? 'em exercício' : esc((p.situacao || 'fora de exercício').toLowerCase());
    const lider = (p.liderancas || []).find(l => /^l[íi]der/i.test(l.cargo));
    return `<div class="praca praca--pessoa" style="${P.corpo(p.nome)}">
      <div class="praca__alto"><div class="trilha"><a href="/congresso">Congresso</a><a href="/congresso/bancadas">${f.camara ? 'Câmara dos Deputados' : 'Senado Federal'}</a><span id="acoes"></span></div>
        <h1>${esc(p.nome)}</h1><p class="praca__sub">${esc(f.cargo)}${lugar}, ${sit}</p></div>
      <div class="praca__forma">${P.bandeira(p.uf, 'band--grande')}</div>
      <div class="praca__quem">${p.foto ? `<img class="arco" src="${esc(p.foto)}" width="161" height="225" alt="Foto oficial de ${esc(p.nome)}" onerror="this.remove()">` : ''}<div class="praca__txt"><a class="placa placa--g" href="/partido?sigla=${encodeURIComponent(p.partido)}">${esc(p.partido)}</a>
        <p>${lider ? `${esc(fraseLider(lider))}. ` : ''}<a href="${esc(p.url_oficial)}" target="_blank" rel="noopener">Página oficial ${f.naCasa}</a></p></div></div>
      <div class="praca__mapa">${bancada(p, idx)}</div></div>`;
  }
  function faixa({ p, g, fid, par, r, daCasa }) {
    const med = v => v ? `<small>Mediana ${daCasa}: ${v}</small>` : '';
    return P.numeros([
      [pct(g.taxa), `${g.votos ? `de voto com o governo, em ${num(g.votos)} votos com orientação` : 'voto com o governo: sem votos com orientação'}${med(r.gov != null && pct(r.gov))}`],
      [pct(fid.taxa), `${fid.votos ? `de voto igual ao da maioria do partido, em ${num(fid.votos)} votos` : 'voto igual ao do partido: sem votos para comparar'}${med(r.fid != null && pct(r.fid))}`],
      [pct(par.taxa), `${par.votacoes ? `de participação: votou em ${num(par.votou)} de ${num(par.votacoes)} votações nominais` : 'participação: sem votações nominais no período'}${med(r.par != null && pct(r.par))}`],
      [num(p.n_autorias), `proposições de autoria, ${num(p.n_primeiro_autor)} como primeiro autor${med(r.na != null && num(r.na))}`],
    ]);
  }

  // ---------- resumo: cada frase sai dos números das outras abas, por regra fixa ----------
  function abaResumo({ p, g, r, eu, min, camara, daCasa, naCasa, colegas, exerc, ctx2027 }) {
    const its = [], D = p.discursos, c = D && D.cont || {}, e = p.emendas, m = p.municipios, v = m && m.votos, t = v && v.t1, des = p.desfecho || {};
    if (g.votos) its.push(['Voto com o governo', `Votou como o Governo orientou em ${pct(g.taxa)} de ${num(g.votos)} votos${r.gov != null ? `; a mediana ${daCasa} é ${pct(r.gov)}` : ''}. Votou contra a orientação ${num(p.n_votos_contra_governo)} vezes e contra a maioria do partido ${num(p.n_votos_contra_partido)}.`, 'votos', 'votos']);
    if (D) its.push(['Discursos', D.rotulados ? `${nq(D.lidos, 'discurso lido', 'discursos lidos')}: ${num(c.apoia || 0)} ${c.apoia === 1 ? 'apoia' : 'apoiam'} o governo, ${num(c.critica || 0)} ${c.critica === 1 ? 'critica' : 'criticam'} e ${num(c.nao_trata || 0)} não ${c.nao_trata === 1 ? 'trata' : 'tratam'} dele.` : `${nq(D.n, 'discurso', 'discursos')} na legislatura.`, 'discursos', 'discursos']);
    if (e && e.anos.length) { const s = i => e.anos.reduce((a, x) => a + x[i], 0); its.push(['Emendas', `${P.reais(s(2), true)} empenhados em ${num(s(1))} emendas individuais de ${e.anos[0][0]} a ${e.anos[e.anos.length - 1][0]}, com ${P.reais(s(4) + s(5), true)} pagos.`, 'emendas', 'emendas']); }
    if (v) its.push(['Eleição de 2026', `Concorreu a ${CARGO_2026[v.cargo]}${v.uf !== 'BR' ? ' por ' + P.lEst(v.uf) : ''}${t ? ` e teve ${num(t.votos)} votos${v.t2 ? ' no 1º turno' : ''}, em ${num(m.n_votos)} ${m.n_votos === 1 ? 'município' : 'municípios'}` : ''}.${ctx2027 ? ` Para 2027: ${ctx2027}.` : ''}`, 'emendas', 'cidades']);
    else if (ctx2027) its.push(['Composição de 2027', ctx2027]);
    its.push(['Proposições', `${num(p.n_autorias)} de autoria, ${num(p.n_primeiro_autor)} como primeiro autor.${des.norma ? ` ${nq(des.norma, 'virou norma', 'viraram norma')}.` : ''}${camara && eu.nr ? ` É relator${p.sexo === 'F' ? 'a' : ''} de ${nq(eu.nr, 'proposição', 'proposições')} agora.` : ''}`, 'proposicoes', 'proposições']);
    const lista = (xs, vazio) => xs.length ? `<ul class="itens">${xs.map(([tit, txt, lado]) => `<li class="item item--sem-quando"><div class="item__o"><div class="item__tit">${tit}</div>${txt ? `<p class="item__txt">${txt}</p>` : ''}</div><span class="item__lado">${lado || ''}</span></li>`).join('')}</ul>` : `<p class="vazio">${vazio}</p>`;
    const dadoLinha = (rot, x) => x ? `<div><dt>${esc(rot)}</dt><dd>${x}</dd></div>` : '';
    return `<div class="lado-a-lado"><section aria-labelledby="hRes"><h2 id="hRes">Em resumo</h2>${P.conversa(its)}
        <p class="nota">Frases montadas por regra fixa, com os números das outras abas. Votações nominais do Plenário desde fevereiro de 2023. Mediana: o valor do meio entre os ${num(r.em_exercicio)} ${colegas} em exercício; nas taxas de voto, só entra quem tem ao menos ${num(min)} votos na conta. <a href="#governo">Como cada número é calculado</a></p>
        <section class="abaixo"><h2>Cadastro</h2><dl class="dados">${dadoLinha('Nome civil', esc(P.nomeProprio(p.nome_civil || '')))}${dadoLinha('Bloco no Senado', esc(p.bloco || ''))}${dadoLinha('Condição', esc(p.condicao || ''))}${dadoLinha('Exercício na legislatura', esc(exerc))}${dadoLinha('Mandato até', p.mandato_ate ? data(p.mandato_ate) : '')}
          ${dadoLinha('Nascimento', p.nascimento ? data(p.nascimento) : '')}${dadoLinha('Naturalidade', esc(p.naturalidade || ''))}${dadoLinha('E-mail institucional', p.email ? `<a href="mailto:${esc(p.email)}">${esc(p.email)}</a>` : '')}</dl></section></section>
      <div><section><h2>Comissões</h2>${lista((p.comissoes || []).map(x => [`<a href="/congresso/bancadas?aba=comissoes&casa=${p.casa}&comissao=${encodeURIComponent(x.oid)}">${esc(x.sigla)}</a>`, esc(x.nome), esc(x.cargo || '')]), 'Sem comissão permanente na fonte.')}</section>
        <section class="abaixo"><h2>Lideranças e cargos</h2>${lista((p.liderancas || []).map(l => [esc(l.cargo), esc(l.bancada), 'desde ' + data(l.desde)]), 'Sem liderança ou cargo na fonte.')}</section>
        <section class="abaixo"><h2>Partidos</h2>${lista((p.partidos || []).slice().reverse().map(x => [lPart(x.sigla), '', `${data(x.desde)}${x.ate ? ` a ${data(x.ate)}` : ' em diante'}`]), 'Sem histórico de filiação na fonte.')}
          ${(p.eventos || []).length ? `<details class="mais"><summary>Movimentos na legislatura</summary>${lista(p.eventos.slice().reverse().map(x => [esc(x.situacao || x.descricao || ''), esc([x.situacao ? x.descricao : '', x.condicao].filter(Boolean).join(', ')), data(x.data)]), '')}</details>` : ''}</section></div></div>
      ${fonte(p.fonte, 'cadastro oficial e votações nominais')}`;
  }

  function abaVotos({ p, g, gp, gov, camara, naCasa }) {
    return `<section class="bloco" id="governo"><div class="bloco__top"><h2>Voto com o governo</h2></div>
        ${g.votos ? `<div class="colunas">
          <div><h3>Posição entre os colegas ${naCasa}</h3><p class="bloco__sub" id="posFrase"></p>
            <div class="grafico grafico--pontos" id="gPos" role="img"></div><div class="leg" id="posLeg"></div></div>
          <div><h3>Trimestre a trimestre</h3><p class="bloco__sub">${esc(p.nome)} e a bancada atual do ${esc(p.partido)} ${naCasa}, com o mesmo critério. O número de votos de cada trimestre aparece ao passar o cursor ou tocar no ponto.</p>
            <div class="grafico grafico--baixo" id="gTri" role="img" aria-label="Voto com o governo por trimestre"></div></div></div>
          <p class="nota">${esc(gov.definicao)} Partido de cada parlamentar na data da votação; a média geral da bancada do ${esc(p.partido)} ${naCasa} no período é ${pct(gp.taxa)}.
          Maioria do partido: o voto dado por mais da metade dos colegas do mesmo partido na mesma votação, sem contar o da própria pessoa; entra só a votação em que ao menos dois colegas votaram e houve essa maioria.
          Participação: votações nominais em que registrou voto (inclusive abstenção e obstrução) entre as realizadas enquanto estava em exercício; a ausência pode ter motivo, como licença curta ou missão oficial, que a fonte ${camara ? 'da Câmara não separa' : 'do Senado informa na própria votação'}.</p>`
          : '<p class="vazio">Sem votos nominais com orientação do Governo registrados nesta legislatura.</p>'}
        ${fonte(p.fonte, 'votações nominais e orientação de bancada')}</section>
      <section class="bloco" id="votos"><div class="bloco__top"><h2>Votos em Plenário</h2>
        <div class="seg" role="group" aria-label="Quais votos mostrar">${FILTROS_VOTO.map(f => `<button type="button" data-votos="${f.id}">${esc(f.rot)}${f.total ? ` (${num(f.total(p))})` : ''}</button>`).join('')}</div></div>
        <div id="tVotos"></div>${fonte(p.fonte)}</section>`;
  }
  function abaDiscursos({ p }) {
    return `<section class="bloco" id="discursos"><div class="bloco__top"><h2>${p.discursos.rotulados ? 'Discursos e tom em relação ao governo' : 'Discursos'}</h2>
        <span class="contagem">${num(p.discursos.n)} ${p.discursos.n === 1 ? 'discurso' : 'discursos'}${p.discursos.de ? ` de ${data(p.discursos.de)} a ${data(p.discursos.ate)}` : ''}</span></div>
        <div id="discTom"></div><div id="tDisc"><p class="carregando">Carregando os discursos…</p></div>
        ${fonte(p.discursos.fonte, 'registro oficial de cada discurso')}</section>`;
  }
  function abaProposicoes({ p, camara }) {
    return `<section class="bloco" id="autorias"><div class="bloco__top"><h2>Proposições de autoria</h2><span class="contagem">${camara ? 'PL, PLP, PEC, MPV, PLN, PDL e PLV desde 2023' : 'PL, PLP, PEC e PDL com tramitação nesta legislatura'}, inclusive em coautoria</span></div>
        <div id="desf"></div><div id="tAut"></div>
        <p class="nota">Desfecho: onde cada proposição está hoje, pela situação que ${camara ? 'a Câmara e o Senado informam' : 'o Senado informa'}. As aprovadas na Casa de origem seguem na outra Casa, no Congresso ou na sanção. Os números somam todas as proposições de autoria e filtram a lista.</p>
        ${fonte(p.fonte)}</section>
      ${(p.relatorias || []).length ? `<section class="bloco" id="relatorias"><div class="bloco__top"><h2>Relatorias atuais</h2><span class="contagem">proposições em que é o relator no último andamento</span></div><div id="tRel"></div>${fonte(p.fonte)}</section>` : ''}`;
  }
  function relatorias(p) {
    P.tabela('#tRel', {
      linhas: p.relatorias, nomeCsv: `relatorias_${p.id}`, limite: 10,
      colunas: [{ id: 'chave', rot: 'Proposição', cls: 'nw', v: a => P.rotProp(a.chave), html: a => lProp(a.chave) }, { id: 'ementa', rot: 'Ementa', cls: 'larga' }, { id: 'orgao', rot: 'Órgão', v: a => (a.orgao ? P.orgaoTxt(a.orgao, { [a.orgao]: a.orgao_nome }) : null), html: a => (a.orgao ? P.orgao(a.orgao, { [a.orgao]: a.orgao_nome }) : '—') },
        { id: 'situacao', rot: 'Situação', v: a => P.frase(a.situacao || '') || null }],
    });
  }

  // ---------- discursos e tom em relação ao governo ----------
  // Rótulos lidos fora do site (ferramentas/tom); aqui só se contam. Ordem dos botões e das cores do gráfico.
  const TONS = [
    { id: 'apoia', rot: 'Apoiam', um: 'Apoia o governo' },
    { id: 'critica', rot: 'Criticam', um: 'Critica o governo' },
    { id: 'misto', rot: 'Mistos', um: 'Misto (apoia e critica)' },
    { id: 'cita', rot: 'Citam sem avaliar', um: 'Cita o governo sem avaliar' },
    { id: 'nao_trata', rot: 'Não tratam do governo', um: 'Não trata do governo' },
    { id: 'sem_consenso', rot: 'Sem consenso', um: 'Sem consenso entre as leituras' },
    { id: 'sem_texto', rot: 'Sem texto oficial', um: 'Sem texto oficial para ler' },
    { id: 'nao_lido', rot: 'Ainda não lidos', um: 'Ainda não lido' },
  ];
  const tomDe = d => d.tom || 'nao_lido';
  const rotTom = id => (TONS.find(t => t.id === id) || {}).um || '—';
  const nq = (n, um, v) => `${num(n)} ${n === 1 ? um : v}`;
  // trimestres corridos de a até b ('2023-1' … '2026-4')
  function trimestresEntre(a, b) {
    const out = [];
    let [y, q] = a.split('-').map(Number);
    const [yb, qb] = b.split('-').map(Number);
    while (y < yb || (y === yb && q <= qb)) { out.push(`${y}-${q}`); q++; if (q > 4) { q = 1; y++; } }
    return out;
  }
  const triDe = d => `${d.slice(0, 4)}-${Math.floor((+d.slice(5, 7) - 1) / 3) + 1}`;

  async function discursos(p, naCasa) {
    const R = p.discursos, c = R.cont || {};
    const caixaTom = document.getElementById('discTom');
    const g = p.governismo || {}, pm = R.partido || {};
    if (R.rotulados) {
      const avaliam = R.avaliam || 0;
      const frase = `Dos ${nq(R.lidos, 'discurso lido', 'discursos lidos')}${R.lidos_de ? ` (de ${data(R.lidos_de)} a ${data(R.lidos_ate)})` : ''}, `
        + `${num(c.apoia || 0)} ${c.apoia === 1 ? 'apoia' : 'apoiam'} o governo, ${num(c.critica || 0)} ${c.critica === 1 ? 'critica' : 'criticam'} e ${nq(c.misto || 0, 'é misto', 'são mistos')}; `
        + `${num(c.cita || 0)} ${c.cita === 1 ? 'cita' : 'citam'} o governo sem avaliar e ${num(c.nao_trata || 0)} não ${c.nao_trata === 1 ? 'trata' : 'tratam'} dele.`
        + (R.n > R.rotulados ? ` ${nq(R.n - R.rotulados, 'discurso ainda não foi lido', 'discursos ainda não foram lidos')}.` : '');
      caixaTom.innerHTML = `<div class="cifras cifras--tom">
          ${cifra(R.apoio != null ? pct(R.apoio) : '—', R.apoio != null ? `de apoio ao governo nos ${nq(avaliam, 'discurso que o avalia', 'discursos que o avaliam')}` : `apoio nos discursos: ${nq(avaliam, 'discurso avalia', 'discursos avaliam')} o governo, menos de ${num(R.minimo)} para a porcentagem`,
            pm.media != null ? `média do ${esc(p.partido)} ${naCasa}: ${pct(pm.media)}, entre ${num(pm.n)} parlamentares com ao menos ${num(R.minimo)}` : '')}
          ${cifra(pct(g.taxa), g.votos ? `voto com o governo, em ${num(g.votos)} votos com orientação` : 'voto com o governo: sem votos com orientação', '')}
          ${cifra(num(c.apoia || 0), `${c.apoia === 1 ? 'discurso apoia' : 'discursos apoiam'} o governo`, '')}
          ${cifra(num(c.critica || 0), `${c.critica === 1 ? 'discurso critica' : 'discursos criticam'} o governo${c.misto ? `; ${nq(c.misto, 'outro é misto', 'outros são mistos')}` : ''}`, '')}
        </div>
        <p class="bloco__sub">${frase}</p>
        <h3>Trimestre a trimestre</h3><p class="bloco__sub">Acima da linha, os discursos que apoiam o governo; abaixo, os que criticam; o misto fica meio acima e meio abaixo. Os que citam sem avaliar ou não tratam do governo não aparecem; passe o cursor ou toque num trimestre para ver todos.</p>
        <div class="grafico grafico--baixo" id="gTom" role="img"></div><div class="leg" id="tomLeg"></div>`;
    } else {
      caixaTom.innerHTML = `<p class="bloco__sub">O tom destes discursos em relação ao governo ainda não foi lido. A lista abaixo traz o registro oficial de cada um, com o resumo da Casa quando existe.</p>`;
    }
    let D;
    try { D = await json(`discursos/${p.id}.json`); } catch (e) { P.falha(document.getElementById('tDisc'), e, 'os discursos deste parlamentar'); return; }
    if (R.rotulados) graficoTom(p, D);
    listaDiscursos(p, D);
    nota(p, D);
  }

  function graficoTom(p, D) {
    const lidos = D.itens.filter(d => d.tom && d.tom !== 'sem_texto');
    const el = document.getElementById('gTom');
    if (!lidos.length) { el.outerHTML = '<p class="vazio">Nenhum discurso lido para contar por trimestre.</p>'; return; }
    const datas = lidos.map(d => d.d).sort();
    const T = trimestresEntre(triDe(datas[0]), triDe(datas[datas.length - 1]));
    const cont = Object.fromEntries(T.map(t => [t, {}]));
    for (const d of lidos) { const q = cont[triDe(d.d)]; q[d.tom] = (q[d.tom] || 0) + 1; }
    const v = (t, k) => cont[t][k] || 0;
    el.setAttribute('aria-label', `Discursos de ${p.nome} por trimestre: ${T.map(t => `${rotTri(t)}, ${v(t, 'apoia')} apoiam e ${v(t, 'critica')} criticam`).join('; ')}`);
    document.getElementById('tomLeg').innerHTML = `<span><i class="leg__q" style="background:var(--apoia)"></i>apoiam</span><span><i class="leg__q" style="background:var(--critica)"></i>criticam</span><span><i class="leg__q" style="background:var(--misto)"></i>mistos</span>`;
    const max = Math.max(1, ...T.map(t => Math.max(v(t, 'apoia') + v(t, 'misto') / 2, v(t, 'critica') + v(t, 'misto') / 2)));
    const teto = Math.max(2, Math.ceil(max / 2) * 2);
    const barra = { type: 'bar', stack: 'tom', barMaxWidth: 26, barCategoryGap: '30%' };
    P.grafico(el, {
      grid: { left: 34, right: 12, top: 10, bottom: 26 },
      tooltip: {
        trigger: 'axis', confine: true, axisPointer: { type: 'shadow' },
        formatter: ps => {
          const t = T[ps[0].dataIndex], q = cont[t];
          const tot = Object.values(q).reduce((a, b) => a + b, 0);
          return `<b>${rotTri(t)}</b><br>${nq(tot, 'discurso lido', 'discursos lidos')}${tot ? `: ${num(v(t, 'apoia'))} apoiam, ${num(v(t, 'critica'))} criticam, ${num(v(t, 'misto'))} mistos, ${num(v(t, 'cita'))} citam sem avaliar, ${num(v(t, 'nao_trata'))} não tratam${v(t, 'sem_consenso') ? `, ${num(v(t, 'sem_consenso'))} sem consenso` : ''}` : ''}`;
        },
      },
      xAxis: { type: 'category', data: T, axisTick: { show: false },
        axisLabel: { interval: 0, formatter: (t, i) => (i === 0 || t.endsWith('-1') ? t.slice(0, 4) : ''), fontSize: 11, color: P.cor('sec') }, axisLine: { lineStyle: { color: P.cor('ink') } } },
      yAxis: { type: 'value', min: -teto, max: teto, interval: teto / 2, axisLabel: { formatter: x => num(Math.abs(x)), fontSize: 11, color: P.cor('sec') }, splitLine: { lineStyle: { color: P.cor('track') } } },
      series: [
        Object.assign({ name: 'apoiam', data: T.map(t => v(t, 'apoia')), itemStyle: { color: P.cor('apoia') } }, barra),
        Object.assign({ name: 'mistos', data: T.map(t => v(t, 'misto') / 2), itemStyle: { color: P.cor('misto') } }, barra),
        Object.assign({ name: 'mistos (metade abaixo)', data: T.map(t => -v(t, 'misto') / 2), itemStyle: { color: P.cor('misto') } }, barra),
        Object.assign({ name: 'criticam', data: T.map(t => -v(t, 'critica')), itemStyle: { color: P.cor('critica') } }, barra),
      ],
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
      wrap.innerHTML = [{ id: '', rot: 'Todos' }].concat(presentes).map(t => `<button type="button" data-tom="${t.id}" aria-pressed="${ft === t.id}">${esc(t.rot)} · ${num(t.id ? conta[t.id] : D.itens.length)}</button>`).join('');
    };
    pinta();
    const linhas = () => (ft ? D.itens.filter(d => tomDe(d) === ft) : D.itens);
    const colunas = [
      { id: 'd', rot: 'Data', cls: 'nw', v: d => d.d + (d.h ? ' ' + d.h : ''), html: d => data(d.d), ordem: 'desc' },
      { id: 't', rot: 'Discurso', cls: 'larga', bloco: 'tit', v: d => [d.t, d.f].filter(Boolean).join(' · '),
        html: d => `<b>${esc(d.t || 'Discurso')}</b>${d.f ? ` · ${esc(d.f)}` : ''}<br><small>${d.r ? esc(d.r) : d.a ? `Começo da fala: “${esc(d.a)}”` : 'Sem resumo oficial.'}</small>` },
      { id: 'r', rot: 'Resumo oficial', semOrdem: true, v: d => d.r || null, html: () => '', semTabela: true },
    ];
    if (lidos) {
      colunas.push({ id: 'tom', rot: 'Tom em relação ao governo', cls: 'larga', bloco: 'txt', v: d => rotTom(tomDe(d)),
        html: d => `<span class="tom"><i class="tom__q tom--${tomDe(d)}" aria-hidden="true"></i>${esc(rotTom(tomDe(d)))}</span>${d.tr ? `<br><small>“${esc(d.tr)}”</small>` : ''}` });
      colunas.push({ id: 'tr', rot: 'Trecho', semOrdem: true, v: d => d.tr || null, semTabela: true });
    }
    colunas.push({ id: 'u', rot: 'Texto oficial', semOrdem: true, v: d => d.u || null,
      html: d => [d.u ? `<a href="${esc(d.u)}" target="_blank" rel="noopener">${p.casa === 'camara' ? 'Diário da Câmara' : 'Texto'}</a>` : '', d.v ? `<a href="${esc(d.v)}" target="_blank" rel="noopener">Vídeo</a>` : ''].filter(Boolean).join(' · ') || '—' });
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
    sec.querySelector('.fonte').before(el);
  }

  // ---------- votos em Plenário, com os filtros ----------
  function votos(p) {
    const seg = document.querySelector('#votos .seg');
    const filtroAtual = () => FILTROS_VOTO.find(f => f.id === P.param('votos', '')) || FILTROS_VOTO[0];
    const linhas = f => (f.tem ? (p.votos || []).filter(f.tem).slice(0, NA_FICHA.votosPorFiltro) : (p.votos || []).slice(0, NA_FICHA.votos));
    const colunas = [
      { id: 'data', rot: 'Data', cls: 'nw', html: v => data(v.data), ordem: 'desc' },
      { id: 'rot', rot: 'Votação', cls: 'larga', bloco: 'tit', html: v => `${lVot(v.id, v.rot)}<br><small>${esc(v.desc)}</small>` },
      { id: 'voto', rot: 'Voto', bloco: 'dest', v: v => VOTOS[v.voto] || v.voto, html: v => `<b>${esc(VOTOS[v.voto] || v.voto)}</b>` },
      { id: 'og', rot: 'Governo orientou', v: v => VOTOS[v.og] || 'Sem orientação', html: v => esc(VOTOS[v.og] || 'Sem orientação') },
      { id: 'com', rot: 'Com o governo', v: v => (v.og === 'S' || v.og === 'N') && REGISTRADO(v.voto) ? (v.voto === v.og ? 'Sim' : 'Não') : '—',
        html: v => (v.og === 'S' || v.og === 'N') && REGISTRADO(v.voto) ? (v.voto === v.og ? 'Sim' : '<span class="diverge">Não</span>') : '—' },
      { id: 'mp', rot: 'Maioria do partido', v: v => (v.mp ? VOTOS[v.mp] : null), html: v => (v.mp ? (contraPartido(v) ? `<span class="diverge">${esc(VOTOS[v.mp])}</span>` : esc(VOTOS[v.mp])) : '—') },
      { id: 'partido', rot: 'Partido na data', html: v => lPart(v.partido) },
    ];
    let f = filtroAtual();
    const contagem = n => {
      if (!f.tem) return `${num(n)} ${n === 1 ? 'votação nominal mais recente' : 'votações nominais mais recentes'}`;
      const total = f.total(p) || 0;
      return total > n ? `${num(n)} mais recentes de ${num(total)} ${f.frase}` : `${num(n)} ${n === 1 ? f.frase.replace('votos', 'voto') : f.frase}`;
    };
    const marca = () => seg.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.votos === f.id)));
    marca();
    const tab = P.tabela('#tVotos', {
      linhas: linhas(f), nomeCsv: `votos_${p.id}`, ordenar: 'data', dir: 'desc', limite: 15, passo: 25, contagem,
      vazio: 'Nenhum voto registrado com este filtro.',
      colunas,
    });
    seg.onclick = ev => {
      const b = ev.target.closest('[data-votos]');
      if (!b) return;
      f = FILTROS_VOTO.find(x => x.id === b.dataset.votos) || FILTROS_VOTO[0];
      P.params({ votos: f.id });
      marca();
      tab.redesenhar(linhas(f));
    };
  }

  // ---------- proposições de autoria, com o desfecho que filtra a lista ----------
  function autorias(p, camara) {
    const caixa = document.getElementById('desf');
    const cont = p.desfecho || {};
    const presentes = DESFECHOS.filter(d => cont[d.id]);
    let fa = presentes.some(d => d.id === P.param('aut')) ? P.param('aut') : '';
    const linhas = () => (fa ? (p.autorias || []).filter(a => a.desfecho === fa) : (p.autorias || [])).slice(0, NA_FICHA.autorias);
    const curto = id => (DESFECHOS.find(d => d.id === id) || {}).curto || '—';
    function pinta() {
      if (!presentes.length) { caixa.innerHTML = ''; return; }
      caixa.innerHTML = `<div class="desf" aria-hidden="true">${presentes.map(d => `<span class="desf__s desf--${d.id}" style="flex-grow:${cont[d.id]}"></span>`).join('')}</div>
        <div class="desf__bts" role="group" aria-label="Desfecho das proposições de autoria">${presentes.map(d => `<button type="button" class="cifra cifra--filtro cifra--parte" data-aut="${d.id}" aria-pressed="${fa === d.id}" title="${fa === d.id ? 'Tirar o filtro' : 'Mostrar só estas na lista'}"><span class="cifra__n"><i class="desf__tom desf--${d.id}"></i>${num(cont[d.id])}</span><span class="cifra__r">${esc(d.rot)}</span></button>`).join('')}</div>`;
      caixa.className = `desf-cx desf-cx--${p.casa}`;
    }
    const contagem = n => {
      const total = fa ? cont[fa] : p.n_autorias;
      const nome = fa ? `proposições ${(DESFECHOS.find(d => d.id === fa) || {}).rot}` : 'proposições de autoria';
      return total > n ? `${num(n)} mais recentes de ${num(total)} ${nome}` : `${num(n)} ${n === 1 ? nome.replace('proposições', 'proposição').replace(/viraram/, 'virou').replace(/(aprovad|arquivad|retirad|prejudicad)as/g, '$1a') : nome}`;
    };
    pinta();
    const tab = P.tabela('#tAut', {
      linhas: linhas(), nomeCsv: `autorias_${p.id}`, ordenar: 'data', dir: 'desc', limite: 15, passo: 30, contagem,
      vazio: 'Nenhuma proposição de autoria encontrada nos tipos acompanhados.',
      colunas: [
        { id: 'chave', rot: 'Proposição', cls: 'nw', v: a => P.rotProp(a.chave), html: a => a.existe === false && a.senado_url ? `<a href="${esc(a.senado_url)}" target="_blank" rel="noopener">${esc(P.rotProp(a.chave))}</a>` : lProp(a.chave) },
        { id: 'ementa', rot: 'Ementa', cls: 'larga' },
        { id: 'data', rot: 'Apresentação', cls: 'nw', html: a => data(a.data), ordem: 'desc' },
        { id: 'primeiro', rot: 'Autoria', v: a => a.primeiro ? 'Primeiro autor' : 'Coautor' },
        { id: 'desfecho', rot: 'Desfecho', v: a => curto(a.desfecho) },
        { id: 'situacao', rot: 'Situação', v: a => P.frase(a.situacao || '') || null },
      ],
    });
    caixa.onclick = ev => {
      const b = ev.target.closest('[data-aut]');
      if (!b) return;
      fa = fa === b.dataset.aut ? '' : b.dataset.aut;
      P.params({ aut: fa });
      pinta();
      const novo = caixa.querySelector(`[data-aut="${b.dataset.aut}"]`);
      if (novo) novo.focus({ preventScroll: true });   // os botões são redesenhados: o foco volta ao mesmo
      tab.redesenhar(linhas());
    };
  }

  // ---------- posição entre os colegas: um ponto por parlamentar em exercício ----------
  function posicao(p, idx, r, o) {
    const g = p.governismo;
    const pares = idx.parlamentares.filter(x => x.casa === p.casa && x.ex && x.gov != null && (x.nv || 0) >= o.min && x.id !== p.id);
    const doPartido = pares.filter(x => x.partido === p.partido);
    const outros = pares.filter(x => x.partido !== p.partido);
    const acima = pares.filter(x => x.gov > g.taxa).length, abaixo = pares.filter(x => x.gov < g.taxa).length;
    const faixa = doPartido.length ? ` Os ${num(doPartido.length)} colegas do ${esc(p.partido)} com ao menos ${num(o.min)} votos vão de ${pct(Math.min(...doPartido.map(x => x.gov)))} a ${pct(Math.max(...doPartido.map(x => x.gov)))}.` : '';
    const frase = `Entre os ${num(pares.length)} ${p.em_exercicio ? 'outros ' : ''}${o.colegas} em exercício com ao menos ${num(o.min)} votos com orientação, ${num(acima)} votaram mais com o governo e ${num(abaixo)}, menos.${faixa}`
      + (g.votos < o.min ? ` ${esc(p.nome)} tem só ${num(g.votos)} votos com orientação: a comparação vale pouco.` : '');
    document.getElementById('posFrase').innerHTML = frase;
    const el = document.getElementById('gPos');
    el.setAttribute('aria-label', `${p.nome}: ${pct(g.taxa)} de voto com o governo; mediana ${o.daCasa}: ${pct(r.gov)}. ${frase.replace(/<[^>]+>/g, '')}`);
    const tons = P.tons(p.casa);
    document.getElementById('posLeg').innerHTML = `<span><i class="leg__p" style="background:var(--${p.casa})"></i>${esc(p.nome)}</span>`
      + (doPartido.length ? `<span><i class="leg__p" style="background:var(--${p.casa}-3)"></i>colegas do ${esc(p.partido)}</span>` : '')
      + `<span><i class="leg__p" style="background:var(--marca-4)"></i>demais ${o.colegas}</span><span><i class="leg__l"></i>mediana ${o.daCasa}</span>`;
    const ponto = x => [x.gov, desloca(x.id), x.id, x.nome, x.partido, x.uf, x.nv];
    const dica = x => `<b>${esc(x.data[3])}</b> (${esc(x.data[4])}-${esc(x.data[5] || '')})<br>${pct(x.data[0])} de voto com o governo em ${num(x.data[6])} votos`;
    P.grafico(el, {
      grid: { left: 18, right: 24, top: 14, bottom: 26 },
      tooltip: { trigger: 'item', formatter: dica, confine: true },
      xAxis: { type: 'value', min: 0, max: 100, interval: 25, axisLabel: { formatter: '{value}%', fontSize: 11, color: P.cor('sec') }, splitLine: { lineStyle: { color: P.cor('track') } }, axisLine: { show: false }, axisTick: { show: false } },
      yAxis: { type: 'value', min: -1.5, max: 1.5, show: false },
      series: [
        { name: `demais ${o.colegas}`, type: 'scatter', symbolSize: 7, data: outros.map(ponto), itemStyle: { color: P.cor('marca-4'), opacity: 0.95 }, cursor: 'pointer',
          markLine: r.gov == null ? undefined : { silent: true, symbol: 'none', label: { show: false }, lineStyle: { color: P.cor('ink'), type: 'dashed', width: 1.5 }, data: [{ xAxis: r.gov }] } },
        { name: `colegas do ${p.partido}`, type: 'scatter', symbolSize: 8, data: doPartido.map(ponto), itemStyle: { color: tons[2] }, cursor: 'pointer' },
        { name: p.nome, type: 'scatter', symbolSize: 15, z: 5, data: [[g.taxa, 0, p.id, p.nome, p.partido, p.uf, g.votos]],
          itemStyle: { color: tons[0], borderColor: P.cor('branco'), borderWidth: 2 },
          label: { show: true, position: 'top', distance: 6, textBorderColor: P.cor('branco'), textBorderWidth: 3, formatter: () => pct(g.taxa), fontWeight: 800, fontSize: 13, color: P.cor('ink') } },
      ],
    }).then(ch => {
      if (ch) ch.on('click', e => { if (e.data && e.data[2] && e.data[2] !== p.id) location.href = '/parlamentar?id=' + encodeURIComponent(e.data[2]); });
    });
  }

  // ---------- voto com o governo por trimestre ----------
  function trimestres(p, naCasa) {
    const T = (p.governismo_trimestre || []).filter(x => x.n || x.b_n);
    const el = document.getElementById('gTri');
    if (!T.length) { el.outerHTML = '<p class="vazio">Sem votos com orientação para contar por trimestre.</p>'; return; }
    const tons = P.tons(p.casa);
    P.grafico(el, {
      grid: { left: 40, right: 12, top: 34, bottom: 26 },
      legend: { top: 0, left: 0, itemWidth: 18, itemHeight: 10, textStyle: { fontSize: 12 } },
      tooltip: {
        trigger: 'axis', confine: true,
        formatter: ps => {
          const x = T[ps[0].dataIndex];
          return `<b>${rotTri(x.t)}</b><br>${esc(p.nome)}: ${x.n ? `${pct(x.taxa)} em ${num(x.n)} ${x.n === 1 ? 'voto' : 'votos'}` : 'sem voto com orientação'}<br>Bancada do ${esc(p.partido)}: ${x.b_n ? `${pct(x.b_taxa)} em ${num(x.b_n)} votos` : '—'}`;
        },
      },
      xAxis: { type: 'category', data: T.map(x => x.t), boundaryGap: false, axisTick: { show: false },
        axisLabel: { interval: 0, formatter: (t, i) => (i === 0 || t.endsWith('-1') ? t.slice(0, 4) : ''), fontSize: 11, color: P.cor('sec') }, axisLine: { lineStyle: { color: P.cor('ink') } } },
      yAxis: { type: 'value', min: 0, max: 100, interval: 25, axisLabel: { formatter: '{value}%', fontSize: 11, color: P.cor('sec') }, splitLine: { lineStyle: { color: P.cor('track') } } },
      series: [
        { name: p.nome, type: 'line', data: T.map(x => (x.n ? x.taxa : null)), symbol: 'circle', symbolSize: 6, z: 3, lineStyle: { width: 2.5, color: tons[0] }, itemStyle: { color: tons[0] } },
        { name: `Bancada do ${p.partido} ${naCasa}`, type: 'line', data: T.map(x => (x.b_n ? x.b_taxa : null)), symbol: 'none', lineStyle: { width: 2, type: 'dashed', color: P.cor('marca-3') }, itemStyle: { color: P.cor('marca-3') } },
      ],
    });
  }

  document.addEventListener('DOMContentLoaded', iniciar);
})();
