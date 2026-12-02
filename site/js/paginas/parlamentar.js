/* Ficha de parlamentar: dados, governismo, votos, comissões, autorias */
(function () {
  'use strict';
  const { esc, json, num, pct, data, lPart, lProp, lVot, tagCasa, VOTOS, fonte } = P;

  function dadoLinha(rot, val) { return val ? `<div><dt>${esc(rot)}</dt><dd>${val}</dd></div>` : ''; }

  async function iniciar() {
    const id = P.param('id');
    const alvo = document.getElementById('ficha');
    if (!id) { alvo.innerHTML = '<p class="vazio">Escolha um parlamentar pela <a href="/busca">busca</a> ou pelas <a href="/congresso/bancadas">bancadas</a>.</p>'; return; }
    let p, gov;
    try { [p, gov] = await Promise.all([json(`parlamentar/${id}.json`), json('governismo.json')]); } catch (e) { P.falha(alvo, e, 'a ficha deste parlamentar'); return; }
    document.title = `${p.nome} · ${P.CFG.nome}`;
    const casa = p.casa === 'camara' ? 'Câmara' : 'Senado';
    const cargo = p.casa === 'camara' ? (p.sexo === 'F' ? 'Deputada federal' : 'Deputado federal') : (p.sexo === 'F' ? 'Senadora' : 'Senador');
    const exerc = (p.exercicio || []).map(([a, b]) => b ? `${data(a)} a ${data(b)}` : `desde ${data(a)}`).join('; ');
    let ctx2027 = '';
    if (p.eleito_2027) ctx2027 = `${esc(p.eleito_2027.situacao || '')}${p.eleito_2027.partido ? ' pelo ' + lPart(p.eleito_2027.partido) : ''}${p.eleito_2027.votos ? ' · ' + num(p.eleito_2027.votos) + ' votos' : ''} <small>(TSE)</small>`;
    else if (p.senado_2027) ctx2027 = `${esc(p.senado_2027.origem)} · ${lPart(p.senado_2027.partido)} <small>(TSE)</small>`;
    else if (p.casa === 'camara' && p.em_exercicio) ctx2027 = 'Fora da composição eleita para 2027 <small>(TSE)</small>';
    const g = p.governismo || {};
    const gp = p.governismo_partido || {};
    alvo.innerHTML = `
      <div class="cab"><div class="ficha-cab">${p.foto ? `<img class="foto" src="${esc(p.foto)}" alt="Foto oficial de ${esc(p.nome)}" loading="lazy" onerror="this.remove()">` : ''}
        <div><span class="sobretit">${tagCasa(p.casa)} ${esc(cargo)} · ${lPart(p.partido)}-${esc(p.uf || '')}</span><h1>${esc(p.nome)}</h1>
        <p class="cab__sub">${p.em_exercicio ? 'Em exercício' : esc(p.situacao || 'Fora de exercício')}${p.nome_civil ? ' · ' + esc(p.nome_civil) : ''}</p></div></div>
        <div class="cab__acoes" id="acoes"><a class="bt" href="${esc(p.url_oficial)}" target="_blank" rel="noopener">Página oficial na ${casa}</a></div></div>
      <dl class="dados">
        ${dadoLinha('Partido', lPart(p.partido))}${dadoLinha('Unidade da Federação', esc(p.uf))}${dadoLinha('Bloco no Senado', esc(p.bloco || ''))}
        ${dadoLinha('Condição', esc(p.condicao || ''))}${dadoLinha('Exercício na legislatura', esc(exerc))}${dadoLinha('Mandato até', p.mandato_ate ? data(p.mandato_ate) : '')}
        ${dadoLinha('Nascimento', p.nascimento ? data(p.nascimento) : '')}${dadoLinha('Naturalidade', esc(p.naturalidade || ''))}
        ${dadoLinha('E-mail institucional', p.email ? `<a href="mailto:${esc(p.email)}">${esc(p.email)}</a>` : '')}${dadoLinha('Composição de 2027', ctx2027)}
      </dl>
      ${fonte(p.fonte, 'cadastro oficial')}

      <section class="bloco"><div class="bloco__top"><h2>Voto com o governo</h2></div>
        ${g.votos ? `<div class="colunas"><div><div class="cifras"><div class="cifra"><span class="cifra__n">${pct(g.taxa)}</span><span class="cifra__r">${num(g.alinhados)} de ${num(g.votos)} votos iguais à orientação do Governo</span></div>
          <div class="cifra"><span class="cifra__n">${pct(gp.taxa)}</span><span class="cifra__r">média da bancada do ${esc(p.partido)} na ${casa}, mesmo critério</span></div></div>
          <p class="nota">${esc(gov.definicao)} Período: desde fevereiro de 2023, com o partido de cada momento.</p></div>
          <div><div class="grafico grafico--baixo" id="gGov" role="img" aria-label="Voto com o governo por ano"></div></div></div>`
          : '<p class="vazio">Sem votos nominais com orientação do Governo registrados nesta legislatura.</p>'}
        ${fonte(p.fonte, 'votações nominais e orientação de bancada')}</section>

      <section class="bloco"><div class="bloco__top"><h2>Votos recentes em Plenário</h2><span class="contagem">últimas ${num((p.votos || []).length)} votações nominais</span></div><div id="tVotos"></div>${fonte(p.fonte)}</section>

      <div class="colunas">
        <section class="bloco"><div class="bloco__top"><h2>Comissões</h2></div>${(p.comissoes || []).length ? `<ul class="itens">${p.comissoes.map(c => `<li class="item item--sem-quando"><div class="item__o"><div class="item__tit"><a href="/congresso/bancadas?aba=comissoes&casa=${p.casa}&comissao=${encodeURIComponent(c.oid)}">${esc(c.sigla)}</a> · ${esc(c.nome)}</div></div><span class="item__lado">${esc(c.cargo || '')}</span></li>`).join('')}</ul>` : '<p class="vazio">Sem comissão permanente na composição atual.</p>'}${fonte(p.fonte)}</section>
        <section class="bloco"><div class="bloco__top"><h2>Lideranças e cargos</h2></div>${(p.liderancas || []).length ? `<ul class="itens">${p.liderancas.map(l => `<li class="item item--sem-quando"><div class="item__o"><div class="item__tit">${esc(l.cargo)}</div><p class="item__txt">${esc(l.bancada)}</p></div><span class="item__lado">desde ${data(l.desde)}</span></li>`).join('')}</ul>` : '<p class="vazio">Sem liderança registrada.</p>'}${fonte(p.fonte)}</section>
      </div>

      <section class="bloco"><div class="bloco__top"><h2>Proposições de autoria</h2><span class="contagem">${p.casa === 'camara' ? 'PL, PLP, PEC, MPV, PLN, PDL e PLV desde 2023' : 'PL, PLP, PEC e PDL com tramitação nesta legislatura'}</span></div><div id="tAut"></div>${fonte(p.fonte)}</section>
      ${(p.relatorias || []).length ? `<section class="bloco"><div class="bloco__top"><h2>Relatorias atuais</h2><span class="contagem">proposições em que é o relator no último andamento</span></div><div id="tRel"></div>${fonte(p.fonte)}</section>` : ''}

      <section class="bloco"><div class="bloco__top"><h2>Histórico partidário</h2></div>
        ${(p.partidos || []).length ? `<ul class="itens">${p.partidos.slice().reverse().map(x => `<li class="item"><span class="item__quando">${data(x.desde)}</span><div class="item__o"><div class="item__tit">${lPart(x.sigla)}</div>${x.ate ? `<p class="item__txt">até ${data(x.ate)}</p>` : ''}</div><span></span></li>`).join('')}</ul>` : '<p class="vazio">Sem histórico de filiação na fonte.</p>'}
        ${(p.eventos || []).length ? `<h3 style="margin:22px 0 6px">Movimentos na legislatura</h3><ul class="itens">${p.eventos.slice().reverse().map(e => `<li class="item"><span class="item__quando">${data(e.data)}</span><div class="item__o"><div class="item__tit">${esc(e.situacao || '')}</div><p class="item__txt">${esc(e.descricao || '')}${e.condicao ? ' · ' + esc(e.condicao) : ''}</p></div><span class="item__lado">${esc(e.partido || '')}</span></li>`).join('')}</ul>` : ''}
        ${fonte(p.fonte)}</section>`;
    document.getElementById('acoes').prepend(P.botaoAcompanhar('parlamentar', p.id, p.nome));

    P.tabela('#tVotos', {
      linhas: p.votos || [], nomeCsv: `votos_${p.id}`, ordenar: 'data', dir: 'desc', limite: 15, passo: 25,
      vazio: 'Nenhuma votação nominal registrada.',
      colunas: [
        { id: 'data', rot: 'Data', cls: 'nw', html: v => data(v.data), ordem: 'desc' },
        { id: 'rot', rot: 'Votação', cls: 'larga', bloco: 'tit', html: v => `${lVot(v.id, v.rot)}<br><small>${esc(v.desc)}</small>` },
        { id: 'voto', rot: 'Voto', bloco: 'dest', v: v => VOTOS[v.voto] || v.voto, html: v => `<b>${esc(VOTOS[v.voto] || v.voto)}</b>` },
        { id: 'og', rot: 'Governo orientou', v: v => VOTOS[v.og] || 'Sem orientação', html: v => esc(VOTOS[v.og] || 'Sem orientação') },
        { id: 'com', rot: 'Com o governo', v: v => (v.og === 'S' || v.og === 'N') && 'SNAO'.includes(v.voto) ? (v.voto === v.og ? 'Sim' : 'Não') : '—',
          html: v => (v.og === 'S' || v.og === 'N') && 'SNAO'.includes(v.voto) ? (v.voto === v.og ? 'Sim' : '<span class="diverge">Não</span>') : '—' },
        { id: 'partido', rot: 'Partido na data', html: v => lPart(v.partido) },
      ],
    });
    P.tabela('#tAut', {
      linhas: p.autorias || [], nomeCsv: `autorias_${p.id}`, ordenar: 'data', dir: 'desc', limite: 15, passo: 30,
      vazio: 'Nenhuma proposição de autoria encontrada nos tipos acompanhados.',
      colunas: [
        { id: 'chave', rot: 'Proposição', cls: 'nw', v: a => P.rotProp(a.chave), html: a => a.existe === false && a.senado_url ? `<a href="${esc(a.senado_url)}" target="_blank" rel="noopener">${esc(P.rotProp(a.chave))}</a>` : lProp(a.chave) },
        { id: 'ementa', rot: 'Ementa', cls: 'larga' },
        { id: 'data', rot: 'Apresentação', cls: 'nw', html: a => data(a.data), ordem: 'desc' },
        { id: 'primeiro', rot: 'Autoria', v: a => a.primeiro ? 'Primeiro autor' : 'Coautor' },
        { id: 'situacao', rot: 'Situação', v: a => P.frase(a.situacao || '') || null },
      ],
    });
    if ((p.relatorias || []).length) P.tabela('#tRel', {
      linhas: p.relatorias, nomeCsv: `relatorias_${p.id}`, limite: 10,
      colunas: [{ id: 'chave', rot: 'Proposição', cls: 'nw', v: a => P.rotProp(a.chave), html: a => lProp(a.chave) }, { id: 'ementa', rot: 'Ementa', cls: 'larga' }, { id: 'orgao', rot: 'Órgão', v: a => (a.orgao ? P.orgaoTxt(a.orgao, { [a.orgao]: a.orgao_nome }) : null), html: a => (a.orgao ? P.orgao(a.orgao, { [a.orgao]: a.orgao_nome }) : '—') },
        { id: 'situacao', rot: 'Situação', v: a => P.frase(a.situacao || '') || null }],
    });
    if (g.votos) {
      const anos = Object.keys(g.por_ano || {});
      const doPart = (gov.partidos[p.casa] || {})[p.partido] || {};
      P.grafico(document.getElementById('gGov'), {
        grid: { left: 36, right: 12, top: 30, bottom: 24 },
        legend: { top: 0, left: 0, itemWidth: 12, itemHeight: 10, textStyle: { fontSize: 12 } },
        tooltip: { trigger: 'axis', valueFormatter: v => v == null ? '—' : pct(v) },
        xAxis: { type: 'category', data: anos, axisTick: { show: false }, axisLine: { lineStyle: { color: P.cor('ink') } } },
        yAxis: { type: 'value', min: 0, max: 100, interval: 25, axisLabel: { formatter: '{value}%', fontSize: 11, color: P.cor('sec') }, splitLine: { lineStyle: { color: P.cor('track') } } },
        series: [
          { name: p.nome, type: 'bar', barMaxWidth: 26, itemStyle: { color: P.cor(p.casa === 'camara' ? 'camara' : 'senado') }, data: anos.map(a => g.por_ano[a].taxa) },
          { name: `Bancada do ${p.partido}`, type: 'bar', barMaxWidth: 26, itemStyle: { color: P.cor('marca-3') }, data: anos.map(a => (doPart[a] || {}).taxa ?? null) },
        ],
      });
    }
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
