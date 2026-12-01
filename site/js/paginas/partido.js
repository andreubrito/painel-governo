/* Ficha de partido: bancadas, liderança, governismo, entradas e saídas, proposições */
(function () {
  'use strict';
  const { esc, json, num, pct, data, lParl, lPart, lProp, fonte } = P;
  const arq = s => s.replace(/[^A-Za-z0-9ÀÁÂÃÉÊÍÓÔÕÚÇàáâãéêíóôõúç_-]/g, '_');

  function casaBloco(f, casa, nome, total) {
    const c = f.casas[casa];
    const el27 = f.eleitos_2027[casa];
    return `<div class="casa casa--${casa}"><p class="casa__nome">${nome}</p>
      <div class="cifras"><div class="cifra"><span class="cifra__n">${num(c.bancada)}</span><span class="cifra__r">${c.bancada === 1 ? 'parlamentar' : 'parlamentares'} em exercício de ${total}</span></div>
      <div class="cifra"><span class="cifra__n">${num(el27)}</span><span class="cifra__r">${casa === 'camara' ? 'eleitos para 2027' : 'na composição de 2027'} <small>(TSE)</small></span></div>
      <div class="cifra"><span class="cifra__n">${pct(c.governismo.taxa)}</span><span class="cifra__r">voto com o governo desde 2023</span></div></div>
      <dl class="dados">${c.lider || c.lider_nome ? `<div><dt>Líder</dt><dd>${c.lider ? lParl(c.lider, c.lider_nome) : esc(c.lider_nome)}</dd></div>` : ''}${c.bloco ? `<div><dt>Bloco</dt><dd>${esc(c.bloco)}</dd></div>` : ''}</dl>
      <div id="m-${casa}" style="margin-top:16px"></div></div>`;
  }

  async function iniciar() {
    const s = P.param('sigla');
    const alvo = document.getElementById('ficha');
    if (!s) { alvo.innerHTML = '<p class="vazio">Escolha um partido nas <a href="/congresso/bancadas">bancadas</a>.</p>'; return; }
    let f, gov;
    try { [f, gov] = await Promise.all([json(`partido/${arq(s)}.json`), json('governismo.json')]); } catch (e) { P.falha(alvo, e, 'a ficha deste partido'); return; }
    document.title = `${f.sigla} · ${P.CFG.nome}`;
    alvo.innerHTML = `<div class="cab"><div><span class="sobretit">Partido</span><h1>${esc(f.sigla)}</h1><p class="cab__sub">${esc(f.nome)}</p></div><div class="cab__acoes" id="acoes"></div></div>
      <section class="bloco"><div class="casas">${casaBloco(f, 'camara', 'Câmara dos Deputados', 513)}${casaBloco(f, 'senado', 'Senado Federal', 81)}</div>${fonte(f.fonte)}</section>
      <section class="bloco"><div class="bloco__top"><h2>Voto com o governo, por ano</h2></div><div class="grafico grafico--baixo" id="gGov" role="img" aria-label="Voto com o governo por ano e por Casa"></div><p class="nota">${esc(gov.definicao)} Conta o voto de quem estava no partido na data de cada votação.</p>${fonte(f.fonte)}</section>
      <section class="bloco"><div class="bloco__top"><h2>Entradas e saídas na legislatura</h2><span class="contagem">trocas de partido desde fevereiro de 2023</span></div><div id="tMov"></div>${fonte(f.fonte)}</section>
      <section class="bloco"><div class="bloco__top"><h2>Proposições recentes de parlamentares do partido</h2><span class="contagem">primeiro autor do ${esc(f.sigla)}, apresentadas nos últimos 12 meses</span></div><div id="tProp"></div>${fonte(f.fonte)}</section>`;
    document.getElementById('acoes').append(P.botaoAcompanhar('partido', f.sigla, f.sigla));
    for (const casa of ['camara', 'senado']) {
      P.tabela(`#m-${casa}`, {
        linhas: f.casas[casa].membros, nomeCsv: `bancada_${f.sigla}_${casa}`, ordenar: 'nome', dir: 'asc', limite: 12, passo: 200,
        vazio: 'Sem parlamentares em exercício.',
        colunas: [{ id: 'nome', rot: 'Nome', html: m => lParl(m.id, m.nome) }, { id: 'uf', rot: 'UF' }, { id: 'gov', rot: 'Com o governo', cls: 'n', ordem: 'desc', html: m => pct(m.gov) }],
      });
    }
    P.tabela('#tMov', {
      linhas: f.movimentos, nomeCsv: `movimentos_${f.sigla}`, ordenar: 'data', dir: 'desc', limite: 12,
      vazio: 'Nenhuma troca de partido registrada nesta legislatura.',
      colunas: [{ id: 'data', rot: 'Data', cls: 'nw', html: m => data(m.data), ordem: 'desc' }, { id: 'nome', rot: 'Parlamentar', bloco: 'tit', html: m => lParl(m.id, m.nome) },
        { id: 'casa', rot: 'Casa', v: m => P.CASAS[m.casa] }, { id: 'mov', rot: 'Movimento', v: m => m.para === f.sigla ? 'Entrada' : 'Saída', html: m => m.para === f.sigla ? `<b>Entrou</b>, vindo de ${lPart(m.de)}` : `<b>Saiu</b> para ${lPart(m.para)}` }],
    });
    P.tabela('#tProp', {
      linhas: f.proposicoes, nomeCsv: `proposicoes_${f.sigla}`, ordenar: 'data', dir: 'desc', limite: 12,
      contagem: n => `${num(f.n_proposicoes)} no período${f.n_proposicoes > n ? `, mostrando as ${num(n)} mais recentes` : ''}`,
      vazio: 'Nenhuma proposição apresentada nos últimos 12 meses.',
      colunas: [{ id: 'chave', rot: 'Proposição', cls: 'nw', v: x => P.rotProp(x.chave), html: x => lProp(x.chave) }, { id: 'ementa', rot: 'Ementa', cls: 'larga' },
        { id: 'autor', rot: 'Primeiro autor', html: x => lParl(x.pid, x.autor) }, { id: 'data', rot: 'Apresentação', cls: 'nw', html: x => data(x.data), ordem: 'desc' }],
    });
    const anos = [...new Set(['camara', 'senado'].flatMap(c => Object.keys(f.casas[c].governismo_ano || {})))].sort();
    if (!anos.length) { document.getElementById('gGov').outerHTML = '<p class="vazio">Sem votos nominais com orientação do Governo.</p>'; return; }
    P.grafico(document.getElementById('gGov'), {
      grid: { left: 36, right: 12, top: 30, bottom: 24 },
      legend: { top: 0, left: 0, itemWidth: 12, itemHeight: 10, textStyle: { fontSize: 12 } },
      tooltip: { trigger: 'axis', valueFormatter: v => v == null ? '—' : pct(v) },
      xAxis: { type: 'category', data: anos, axisTick: { show: false } },
      yAxis: { type: 'value', min: 0, max: 100, interval: 25, axisLabel: { formatter: '{value}%', fontSize: 11, color: '#55605A' }, splitLine: { lineStyle: { color: '#E7EAE6' } } },
      series: [['camara', 'Câmara', '#0E6B45'], ['senado', 'Senado', '#1B4B9B']].map(([c, n, cor]) => ({ name: n, type: 'bar', barMaxWidth: 28, itemStyle: { color: cor }, data: anos.map(a => ((f.casas[c].governismo_ano || {})[a] || {}).taxa ?? null) })),
    });
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
