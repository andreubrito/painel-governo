/* Ficha de partido. No alto, as cadeiras do partido em cada Casa, a liderança e os números; abaixo, abas: bancada (membros e
   trocas de partido), votos e discursos, emendas, prefeitos e proposições. */
(function () {
  'use strict';
  const { esc, json, num, pct, data, lParl, lPart, lProp, fonte } = P;
  const arq = s => s.replace(/[^A-Za-z0-9ÀÁÂÃÉÊÍÓÔÕÚÇàáâãéêíóôõúç_-]/g, '_');

  function casaBloco(f, casa, nome) {
    const c = f.casas[casa];
    return `<div class="casa casa--${casa}"><h3 class="casa__nome">${nome}</h3>${c.bloco ? `<p class="bloco__sub">Bloco: ${esc(c.bloco)}</p>` : ''}<div id="m-${casa}"></div></div>`;
  }

  const temTom = f => ['camara', 'senado'].some(c => (f.casas[c].membros || []).some(m => m.tl));
  function tomCifras(f, casa) {
    const c = f.casas[casa], t = c.tom || {};
    const cont = t.cont || {};
    return `<div class="cifras"><div class="cifra"><span class="cifra__n">${t.media != null ? pct(t.media) : '—'}</span><span class="cifra__r">${t.media != null ? `apoio ao governo nos discursos, média de ${num(t.n)} ${t.n === 1 ? 'parlamentar' : 'parlamentares'}` : `apoio nos discursos: a média pede ao menos ${num(f.minimo_partido_tom || 3)} parlamentares com ${num(f.minimo_tom || 5)} ou mais discursos que avaliam o governo; ${t.n === 1 ? 'há 1' : `há ${num(t.n || 0)}`}`}</span></div>
      <div class="cifra"><span class="cifra__n">${pct(c.governismo.taxa)}</span><span class="cifra__r">voto com o governo desde 2023</span></div>
      <div class="cifra"><span class="cifra__n">${num(t.lidos || 0)}</span><span class="cifra__r">discursos lidos: ${num(cont.apoia || 0)} apoiam, ${num(cont.critica || 0)} criticam, ${num(cont.misto || 0)} mistos</span></div></div>`;
  }
  function tomMembros(f, casa) {
    const c = f.casas[casa];
    const ms = (c.membros || []).filter(m => m.tl);
    P.tabela(`#tTom-${casa}`, {
      linhas: ms, nomeCsv: `tom_discursos_${f.sigla}_${casa}`, ordenar: 'tom', dir: 'asc', limite: 12, passo: 200,
      vazio: 'Nenhum parlamentar com discursos lidos.',
      colunas: [{ id: 'nome', rot: 'Nome', html: m => lParl(m.id, m.nome) }, { id: 'uf', rot: 'UF' },
        { id: 'gov', rot: 'Com o governo', cls: 'n', ordem: 'desc', html: m => pct(m.gov) },
        { id: 'tom', rot: 'Apoio nos discursos', cls: 'n', ordem: 'desc', html: m => (m.tom != null ? pct(m.tom) : `<small>${num(m.tav || 0)} de ${num(f.minimo_tom || 5)}</small>`) },
        { id: 'ap', rot: 'Apoiam', cls: 'n', ordem: 'desc', v: m => (m.tc || {}).apoia || 0 },
        { id: 'cr', rot: 'Criticam', cls: 'n', ordem: 'desc', v: m => (m.tc || {}).critica || 0 },
        { id: 'tl', rot: 'Lidos', cls: 'n', ordem: 'desc' }],
    });
    const pts = ms.filter(m => m.tom != null && m.gov != null);
    const el = document.getElementById(`gTom-${casa}`);
    if (!pts.length) { el.outerHTML = `<p class="vazio">Nenhum parlamentar com voto com o governo e ao menos ${num(f.minimo_tom || 5)} discursos que o avaliam.</p>`; return; }
    el.setAttribute('aria-label', `Voto com o governo e apoio nos discursos: ${pts.map(m => `${m.nome}, ${pct(m.gov)} e ${pct(m.tom)}`).join('; ')}`);
    const eixo = rot => ({ type: 'value', min: 0, max: 100, interval: 25, name: rot, nameLocation: 'middle', nameGap: 40, nameTextStyle: { fontSize: 12, color: P.cor('sec') },
      axisLabel: { formatter: '{value}%', fontSize: 11, color: P.cor('sec') }, splitLine: { lineStyle: { color: P.cor('track') } } });
    P.grafico(el, {
      grid: { left: 64, right: 16, top: 12, bottom: 52 },
      tooltip: { trigger: 'item', confine: true, formatter: x => `<b>${esc(x.data[3])}</b> (${esc(x.data[4] || '')})<br>${pct(x.data[0])} de voto com o governo<br>${pct(x.data[1])} de apoio nos discursos que o avaliam` },
      xAxis: eixo('voto com o governo'), yAxis: eixo('apoio nos discursos'),
      series: [{ type: 'scatter', symbolSize: 11, data: pts.map(m => [m.gov, m.tom, m.id, m.nome, m.uf]), itemStyle: { color: P.cor(casa), borderColor: P.cor('branco'), borderWidth: 1.5 }, cursor: 'pointer',
        markLine: { silent: true, symbol: 'none', label: { show: false }, lineStyle: { color: P.cor('ink'), type: 'dashed', width: 1.2 }, data: [[{ coord: [0, 0] }, { coord: [100, 100] }]] } }],
    }).then(ch => { if (ch) ch.on('click', e => { if (e.data && e.data[2]) location.href = '/parlamentar?id=' + encodeURIComponent(e.data[2]); }); });
  }

  function secaoPrefeitos(f) {
    const p = f.prefeitos, h = p.hoje, cifra = (n, r) => `<div class="cifra"><span class="cifra__n">${num(n)}</span><span class="cifra__r">${r}</span></div>`;
    return `<section class="bloco" id="prefeitos"><div class="bloco__top"><h2>Prefeitos</h2><span class="contagem">${h ? 'no cargo hoje e na eleição de 2024' : 'eleições de 2024 e suplementares'}</span></div>
        <div class="cifras">${h ? cifra(h.n, `prefeitos no cargo hoje, ${h.pos}º maior número`) + cifra(h.pop, 'habitantes nesses municípios') : ''}${cifra(p.n, `prefeitos eleitos pelo partido, ${p.pos}º maior número`)}${h ? '' : cifra(p.pop, 'habitantes nesses municípios')}</div>
        <div id="tPref" style="margin-top:16px"></div><p class="nota">${h ? `No cargo hoje: os ${num(h.confirmados)} municípios com o prefeito confirmado. O partido é o mais recente que as fontes públicas mostram; em ${num(h.sem_partido_atual)} deles, só se conhece o da eleição, que pode ter mudado. <a href="/sobre#prefeitos">Como é feito</a> · ` : 'Partido pelo qual cada um foi eleito, não o atual, e não quem está no cargo hoje. '}<a href="/municipios?aba=prefeitos&partido=${encodeURIComponent(f.sigla)}">Ver os municípios</a></p>${fonte(h ? h.fonte : p.fonte)}</section>`;
  }

  // ---------- abas: o texto de cada uma e, depois, as tabelas e os gráficos ----------
  function abaBancada(f) {
    return `<section class="bloco"><div class="bloco__top"><h2>Quem está na bancada</h2><span class="contagem">parlamentares em exercício</span></div><div class="casas">${casaBloco(f, 'camara', 'Câmara dos Deputados')}${casaBloco(f, 'senado', 'Senado Federal')}</div>${fonte(f.fonte)}</section>
      <section class="bloco"><div class="bloco__top"><h2>Entradas e saídas na legislatura</h2><span class="contagem">trocas de partido desde fevereiro de 2023</span></div><div id="tMov"></div>${fonte(f.fonte)}</section>`;
  }
  function tabelasBancada(f) {
    for (const casa of ['camara', 'senado']) {
      P.tabela(`#m-${casa}`, {
        linhas: f.casas[casa].membros, nomeCsv: `bancada_${f.sigla}_${casa}`, ordenar: 'nome', dir: 'asc', limite: 12, passo: 200,
        vazio: 'Sem parlamentares em exercício.',
        colunas: [{ id: 'nome', rot: 'Nome', html: m => lParl(m.id, m.nome) }, { id: 'uf', rot: 'UF' }, { id: 'gov', rot: 'Voto com o governo', cls: 'n', ordem: 'desc', html: m => pct(m.gov) }],
      });
    }
    P.tabela('#tMov', {
      linhas: f.movimentos, nomeCsv: `movimentos_${f.sigla}`, ordenar: 'data', dir: 'desc', limite: 12,
      vazio: 'Nenhuma troca de partido registrada nesta legislatura.',
      colunas: [{ id: 'data', rot: 'Data', cls: 'nw', html: m => data(m.data), ordem: 'desc' }, { id: 'nome', rot: 'Parlamentar', bloco: 'tit', html: m => lParl(m.id, m.nome) },
        { id: 'casa', rot: 'Casa', v: m => P.CASAS[m.casa] }, { id: 'mov', rot: 'Movimento', v: m => m.para === f.sigla ? 'Entrada' : 'Saída', html: m => m.para === f.sigla ? `<b>Entrou</b>, vindo de ${lPart(m.de)}` : `<b>Saiu</b> para ${lPart(m.para)}` }],
    });
  }
  function abaGoverno(f, gov) {
    return `<section class="bloco"><div class="bloco__top"><h2>Voto com o governo, por ano</h2></div><div class="grafico grafico--baixo" id="gGov" role="img" aria-label="Voto com o governo por ano e por Casa"></div><p class="nota">${esc(gov.definicao)} Conta o voto de quem estava no partido na data de cada votação.</p>${fonte(f.fonte)}</section>
      ${temTom(f) ? `<section class="bloco" id="tom"><div class="bloco__top"><h2>Tom dos discursos em relação ao governo</h2><span class="contagem">parlamentares em exercício com discursos lidos</span></div>
        ${['camara', 'senado'].filter(c => (f.casas[c].membros || []).some(m => m.tl)).map(c => `<div class="tom-casa"><h3>${c === 'camara' ? 'Câmara dos Deputados' : 'Senado Federal'}</h3>${tomCifras(f, c)}
          <div class="colunas colunas--tab"><div><div id="tTom-${c}"></div></div><div><p class="bloco__sub">Cada ponto é um parlamentar: voto com o governo no eixo de baixo, apoio nos discursos no eixo do lado. Abaixo da linha tracejada, o discurso é menos favorável ao governo que o voto.</p><div class="grafico" id="gTom-${c}" role="img"></div></div></div></div>`).join('')}
        <p class="nota">O tom de cada discurso é lido pelo Claude, modelo de inteligência artificial da Anthropic, a partir do texto oficial: apoia, critica, misto, cita o governo sem avaliar ou não trata dele. Apoio nos discursos: apoia vale 1, misto vale meio e critica vale 0, entre os que avaliam o governo; a porcentagem de cada parlamentar aparece com ao menos ${num(f.minimo_tom || 5)} desses discursos. Média do partido: a média simples desses parlamentares, cada um com o mesmo peso, quando há ao menos ${num(f.minimo_partido_tom || 3)} deles. O trecho de cada discurso está na ficha do parlamentar. <a href="/sobre#tom">Método completo</a>.</p>
        ${fonte(f.fonte_tom, 'leitura do tom fora do site, conferida por trecho literal')}</section>` : ''}`;
  }
  function graficosGoverno(f) {
    for (const casa of ['camara', 'senado']) if (document.getElementById(`tTom-${casa}`)) tomMembros(f, casa);
    const anos = [...new Set(['camara', 'senado'].flatMap(c => Object.keys(f.casas[c].governismo_ano || {})))].sort();
    if (!anos.length) { document.getElementById('gGov').outerHTML = '<p class="vazio">Sem votos nominais com orientação do Governo.</p>'; return; }
    P.grafico(document.getElementById('gGov'), {
      grid: { left: 46, right: 12, top: 30, bottom: 24 },
      legend: { top: 0, left: 0, itemWidth: 12, itemHeight: 10, textStyle: { fontSize: 12 } },
      tooltip: { trigger: 'axis', valueFormatter: v => v == null ? '—' : pct(v) },
      xAxis: { type: 'category', data: anos, axisTick: { show: false } },
      yAxis: { type: 'value', min: 0, max: 100, interval: 25, axisLabel: { formatter: '{value}%', fontSize: 11, color: P.cor('sec') }, splitLine: { lineStyle: { color: P.cor('track') } } },
      series: [['camara', 'Câmara'], ['senado', 'Senado']].map(([c, n]) => ({ name: n, type: 'bar', barMaxWidth: 28, itemStyle: { color: P.cor(c) }, data: anos.map(a => ((f.casas[c].governismo_ano || {})[a] || {}).taxa ?? null) })),
    });
  }
  function abaEmendas(f) {
    return `<section class="bloco" id="emendas"><div class="bloco__top"><h2>Emendas ao orçamento</h2><span class="contagem">emendas individuais de ${num(f.emendas.n_autores)} parlamentares que hoje estão no partido</span></div>
        <div class="colunas colunas--tab"><div><div id="tEmAno"></div></div><div><h3>Autores com mais empenho</h3><div id="tEmAut"></div></div></div>
        <p class="nota">Partido atual de cada parlamentar, mesmo que a emenda seja de quando estava em outro. Empenho é a reserva do dinheiro; pagamento inclui os restos a pagar pagos nos anos seguintes. <a href="/emendas?partido=${encodeURIComponent(f.sigla)}&ano=todos">Ver no painel de emendas</a>.</p>${fonte(f.emendas.fonte)}</section>`;
  }
  function tabelasEmendas(f) {
    const val = (rot, id) => ({ id, rot, cls: 'n', ordem: 'desc', html: x => P.reais(x[id]), csv: x => P.reaisCsv(x[id]) });
    P.tabela('#tEmAno', { linhas: f.emendas.anos.map(x => ({ ano: x[0], n: x[1], emp: x[2], pago: x[4] + x[5] })), nomeCsv: `emendas_${f.sigla}`, ordenar: 'ano', dir: 'desc', limite: 10,
      colunas: [{ id: 'ano', rot: 'Ano', html: x => `<a href="/emendas?partido=${encodeURIComponent(f.sigla)}&ano=${x.ano}">${x.ano}</a>` }, { id: 'n', rot: 'Emendas', cls: 'n' }, val('Empenhado', 'emp'), val('Pago', 'pago')] });
    P.tabela('#tEmAut', { linhas: f.emendas.autores, nomeCsv: `emendas_autores_${f.sigla}`, ordenar: 'empenhado', dir: 'desc', limite: 10, passo: 20,
      contagem: n => `${num(n)} de ${num(f.emendas.n_autores)}`,
      colunas: [{ id: 'nome', rot: 'Parlamentar', html: a => lParl(a.id, a.nome) }, { id: 'uf', rot: 'UF' }, { id: 'n', rot: 'Emendas', cls: 'n', ordem: 'desc' }, val('Empenhado', 'empenhado'), val('Pago', 'pago')] });
  }
  function tabelaPrefeitos(f) {
    const p = f.prefeitos, n = (rot, id, html) => ({ id, rot, cls: 'n', ordem: 'desc', html: html || (x => num(x[id])) });
    const lista = x => x.hoje ? `<a href="/municipios?aba=prefeitos&partido=${encodeURIComponent(f.sigla)}&uf=${x.uf}">${num(x.hoje)}</a>` : '0';
    P.tabela('#tPref', { linhas: p.ufs.map(([uf, el, pop, hoje, popHoje]) => ({ uf, nome: P.UFS[uf], el, pop, hoje, popHoje })), nomeCsv: `prefeitos_${f.sigla}`, ordenar: p.hoje ? 'hoje' : 'el', dir: 'desc', limite: 8, passo: 30, contagem: x => `${num(x)} ${x === 1 ? 'estado' : 'estados'}`,
      colunas: [{ id: 'nome', rot: 'Estado', html: x => P.lEst(x.uf, x.nome) }].concat(p.hoje ? [n('No cargo hoje', 'hoje', lista), n('Habitantes', 'popHoje')] : [], [n('Eleitos pelo partido', 'el', p.hoje ? null : x => `<a href="/municipios?aba=prefeitos&partido=${encodeURIComponent(f.sigla)}&uf=${x.uf}">${num(x.el)}</a>`), n(p.hoje ? 'Habitantes (eleitos)' : 'Habitantes', 'pop')]) });
  }
  function abaProposicoes(f) {
    return `<section class="bloco"><div class="bloco__top"><h2>Proposições recentes de parlamentares do partido</h2><span class="contagem">primeiro autor do ${esc(f.sigla)}, apresentadas nos últimos 12 meses</span></div><div id="tProp"></div>${fonte(f.fonte)}</section>`;
  }
  function tabelaProposicoes(f) {
    P.tabela('#tProp', {
      linhas: f.proposicoes, nomeCsv: `proposicoes_${f.sigla}`, ordenar: 'data', dir: 'desc', limite: 12,
      contagem: n => `${num(f.n_proposicoes)} no período${f.n_proposicoes > n ? `, mostrando as ${num(n)} mais recentes` : ''}`,
      vazio: 'Nenhuma proposição apresentada nos últimos 12 meses.',
      colunas: [{ id: 'chave', rot: 'Proposição', cls: 'nw', v: x => P.rotProp(x.chave), html: x => lProp(x.chave) }, { id: 'ementa', rot: 'Ementa', cls: 'larga' },
        { id: 'autor', rot: 'Primeiro autor', html: x => lParl(x.pid, x.autor) }, { id: 'data', rot: 'Apresentação', cls: 'nw', html: x => data(x.data), ordem: 'desc' }],
    });
  }

  async function iniciar() {
    const s = P.param('sigla');
    const alvo = document.getElementById('ficha');
    if (!s) { alvo.innerHTML = '<p class="vazio">Escolha um partido nas <a href="/congresso/bancadas">bancadas</a>.</p>'; return; }
    let f, gov;
    try { [f, gov] = await Promise.all([json(`partido/${arq(s)}.json`), json('governismo.json')]); } catch (e) { P.falha(alvo, e, 'a ficha deste partido'); return; }
    document.title = `${f.sigla} · ${P.CFG.nome}`;
    const cam = f.casas.camara, sen = f.casas.senado, h = (f.prefeitos || {}).hoje, temEmendas = !!(f.emendas && f.emendas.anos.length);
    const mosaico = (c, total, linhas, nome) => {
      const l = P.lajes([[c.bancada, 'acesa', f.sigla], [total - c.bancada, 'apagada', '']], { linhas });
      return `<figure class="bancada"><svg class="lajes" viewBox="0 0 ${l.w} ${l.h}" role="img" aria-label="${num(c.bancada)} de ${total} cadeiras ${nome}">${l.svg}</svg><figcaption>${num(c.bancada)} das ${total} cadeiras ${nome}</figcaption></figure>`;
    };
    const lider = (c, nome) => c.lider || c.lider_nome ? `<p>Liderança ${nome}: ${c.lider ? lParl(c.lider, c.lider_nome) : esc(c.lider_nome)}</p>` : '';
    alvo.innerHTML = `<div class="praca praca--partido" style="${P.corpo(f.sigla)}">
      <div class="praca__alto"><div class="trilha"><a href="/congresso">Congresso</a><a href="/congresso/bancadas">Partidos</a><span id="acoes"></span></div><h1>${esc(f.sigla)}</h1><p class="praca__sub">${esc(f.nome)}</p></div>
      <div class="praca__quem"><div class="praca__txt">${lider(cam, 'na Câmara')}${lider(sen, 'no Senado')}</div></div>
      <div class="praca__mapa">${mosaico(cam, 513, 14, 'na Câmara')}${mosaico(sen, 81, 4, 'no Senado')}</div></div>
      ${P.numeros([[num(cam.bancada), `${cam.bancada === 1 ? 'parlamentar' : 'parlamentares'} em exercício na Câmara<small>${num(f.eleitos_2027.camara)} eleitos para 2027, TSE</small>`],
        [num(sen.bancada), `${sen.bancada === 1 ? 'parlamentar' : 'parlamentares'} em exercício no Senado<small>${num(f.eleitos_2027.senado)} na composição de 2027, TSE</small>`],
        [pct(cam.governismo.taxa), `de voto com o governo na Câmara desde 2023${sen.governismo.taxa != null ? `<small>No Senado: ${pct(sen.governismo.taxa)}</small>` : ''}`],
        f.prefeitos && [num(h ? h.n : f.prefeitos.n), h ? `prefeitos no cargo hoje, ${h.pos}º maior número<small>${num(f.prefeitos.n)} eleitos pelo partido</small>` : `prefeitos eleitos, ${f.prefeitos.pos}º maior número`]].filter(Boolean))}`;
    document.getElementById('acoes').append(P.botaoAcompanhar('partido', f.sigla, f.sigla));
    const abas = { '': 'Bancada', governo: temTom(f) ? 'Votos e discursos' : 'Votos' };
    if (temEmendas) abas.emendas = 'Emendas';
    if (f.prefeitos) abas.prefeitos = 'Prefeitos';
    abas.proposicoes = 'Proposições';
    const corpo = { '': abaBancada, governo: abaGoverno, emendas: abaEmendas, prefeitos: secaoPrefeitos, proposicoes: abaProposicoes };
    const depois = { '': tabelasBancada, governo: graficosGoverno, emendas: tabelasEmendas, prefeitos: tabelaPrefeitos, proposicoes: tabelaProposicoes };
    P.abasDaFicha(alvo, { abas, corpo: k => corpo[k](f, gov), depois: k => depois[k](f), onde: Object.fromEntries([['tom', 'governo'], ['emendas', 'emendas'], ['prefeitos', 'prefeitos']].filter(x => x[1] in abas)) });
    P.irParaAncora();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
