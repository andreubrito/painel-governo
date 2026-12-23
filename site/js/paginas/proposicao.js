/* Ficha de proposição. No alto, número, ementa e autoria; a faixa com fase, apresentação e votações; depois, o resumo em poucas
   palavras, onde está em cada Casa, prazo da medida provisória, votações nominais e tramitação. */
(function () {
  'use strict';
  const { esc, json, num, pct, data, dataHora, lParl, lPart, lVot, tagCasa, rotProp, VOTOS, fonteDe, frase } = P;

  function situacao(nome, cls, x, extra, nomes) {
    if (!x) return `<div class="casa casa--${cls}"><p class="casa__nome">${nome}</p><p class="vazio">Sem registro nesta Casa.</p></div>`;
    // o que a situação quer dizer e o que vem depois (textos/glossario/situacoes.json), logo abaixo dos dados da Casa
    const e = P.explicaSituacao(cls, x.situacao);
    const exp = e ? `<p class="sit-exp"><b>O que quer dizer:</b> ${esc(e.quer_dizer)}${e.depois ? ` <b>Depois:</b> ${esc(e.depois)}` : ''} <a href="/sobre#s-${e.n}">Todas as situações</a></p>` : '';
    return `<div class="casa casa--${cls}"><p class="casa__nome">${nome}</p>
      <dl class="dados" style="margin-top:4px">${x.situacao ? `<div><dt>Situação</dt><dd>${esc(frase(x.situacao))}</dd></div>` : ''}${x.orgao ? `<div><dt>Órgão</dt><dd>${P.orgao(x.orgao, nomes)}</dd></div>` : ''}
      ${x.data || x.data_situacao ? `<div><dt>Desde</dt><dd>${dataHora(x.data || x.data_situacao)}</dd></div>` : ''}${x.regime ? `<div><dt>Regime</dt><dd>${P.termoDoRotulo(x.regime)}</dd></div>` : ''}
      ${x.apreciacao ? `<div><dt>Apreciação</dt><dd>${P.termoDoRotulo(x.apreciacao)}</dd></div>` : ''}${extra || ''}${x.norma ? `<div><dt>Norma gerada</dt><dd>${esc(typeof x.norma === 'string' ? x.norma : (x.norma.descricao || x.norma.NomeNorma || JSON.stringify(x.norma)))}</dd></div>` : ''}</dl>${exp}
      ${x.tramitacao ? `<p class="item__txt" style="margin-top:10px"><b>Último andamento:</b> ${esc(x.tramitacao)}${x.despacho ? ' · ' + esc(x.despacho) : ''}</p>` : ''}
      ${x.url ? `<p class="nota"><a href="${esc(x.url)}" target="_blank" rel="noopener">Ver na página oficial</a></p>` : ''}</div>`;
  }

  async function iniciar() {
    const k = P.param('id');
    const alvo = document.getElementById('ficha');
    if (!k) { alvo.innerHTML = '<p class="vazio">Procure uma proposição pela <a href="/busca">busca</a>, por exemplo “PL 1087/2025”.</p>'; return; }
    let p, meta;
    try { const [d, m] = await Promise.all([json(`prop/${P.fatia(k)}.json`), json('meta.json'), P.glossario()]); p = d[k]; meta = m; } catch (e) { P.falha(alvo, e, 'esta proposição'); return; }
    if (!p) { alvo.innerHTML = `<div class="cab"><div><h1>${esc(rotProp(k))}</h1></div></div><p class="vazio">Esta proposição não está na base do painel (PL, PLP, PEC, MPV, PLN, PDL e PLV apresentados desde 2023 na Câmara, votados em Plenário ou de autoria da Presidência em tramitação). <a href="/busca?q=${encodeURIComponent(rotProp(k))}">Buscar</a></p>`; return; }
    document.title = `${rotProp(k)} · ${P.CFG.nome}`;
    const fontes = [p.camara && 'camara', (p.senado || p.congresso) && 'senado', p.congresso && 'congresso'].filter(Boolean);
    const camara = p.camara ? Object.assign({ url: `https://www.camara.leg.br/propostas-legislativas/${p.camara.id}` }, p.camara) : null;
    const relCam = camara && camara.relator ? `<div><dt>Relator</dt><dd>${lParl(camara.relator, p.relator_nome || 'ver ficha')}</dd></div>` : (p.relator_texto ? `<div><dt>Relator designado</dt><dd>${esc(p.relator_texto)}</dd></div>` : '');
    const mpv = p.mpv;
    const autores = (p.autores || []).map(a => a.pid ? `${lParl(a.pid, a.nome)}${a.partido ? ` (${esc(a.partido)}${a.uf ? '-' + esc(a.uf) : ''})` : ''}` : esc(a.nome));
    const autoria = autores.length ? `${autores.join(', ')}${p.n_autores > autores.length ? ` e mais ${num(p.n_autores - autores.length)}` : ''}` : '';
    const vts = p.votacoes || [], ult = vts.reduce((m, v) => !m || v.data > m ? v.data : m, null);
    alvo.innerHTML = `<div class="praca praca--prop" style="--h:8.4;--hm:15.5">
      <div class="praca__alto"><div class="trilha"><a href="/congresso">Congresso</a><a href="/congresso/proposicoes">Proposições</a><span id="acoes">${p.inteiro_teor ? `<a class="bt" href="${esc(p.inteiro_teor)}" target="_blank" rel="noopener">Inteiro teor</a>` : ''}</span></div>
        <h1>${esc(rotProp(k))}</h1><p class="praca__sub">${esc(p.ementa || '')}</p>
        <p class="praca__autor">${p.executivo ? '<span class="placa">Autoria do Executivo</span> ' : ''}${esc(p.descricao_tipo || p.tipo)}${autoria && !p.executivo ? `, de ${autoria}` : ''}</p></div></div>
      ${P.numeros([[esc(p.fase || '—'), 'fase atual'], [data(p.apresentacao), 'apresentação'],
        mpv && mpv.prazo_fim ? [data(mpv.prazo_fim), `fim do prazo de deliberação${mpv.prorrogada ? ', já prorrogado' : ''}`] : null,
        [num(vts.length), `${vts.length === 1 ? 'votação nominal' : 'votações nominais'} em Plenário desde 2023${ult ? `<small>A última em ${data(ult)}</small>` : ''}`]].filter(Boolean)).replace('class="numeros', 'class="numeros numeros--txt')}
      <section class="bloco" id="emPoucas" hidden></section>
      ${mpv ? `<section class="bloco"><div class="bloco__top"><h2>${mpv.prazo_fim ? 'Prazo da medida provisória' : 'Medida provisória no Congresso'}</h2></div>
        <div class="cifras">${mpv.prazo_fim ? `<div class="cifra"><span class="cifra__n">${data(mpv.prazo_fim)}</span><span class="cifra__r">fim do prazo de deliberação${mpv.prorrogada ? ', já prorrogado' : ''}</span></div>` : ''}
        ${mpv.situacao ? `<div class="cifra"><span class="cifra__n cifra__n--txt">${P.situacaoHtml('congresso', mpv.situacao)}</span><span class="cifra__r">situação no Congresso${mpv.data_situacao ? ' em ' + data(mpv.data_situacao) : ''}</span></div>` : ''}</div>
        ${(mpv.prazos || []).length ? `<ul class="itens" style="margin-top:16px">${mpv.prazos.map(z => `<li class="item"><span class="item__quando">${data(z.fim)}</span><div class="item__o"><div class="item__tit">${esc(z.tipo)}</div><p class="item__txt">de ${data(z.inicio)} a ${data(z.fim)} · ${esc(z.fase || '')}</p></div><span></span></li>`).join('')}</ul>` : ''}
        ${mpv.url ? `<p class="nota"><a href="${esc(mpv.url)}" target="_blank" rel="noopener">Página da MP no Congresso Nacional</a></p>` : ''}${fonteDe(['congresso'], meta, 'prazos calculados pelo Congresso, já com o recesso')}</section>` : ''}
      <section class="bloco"><div class="bloco__top"><h2>Onde está</h2></div><div class="casas${p.congresso ? ' casas--3' : ''}">${situacao('Câmara dos Deputados', 'camara', camara, relCam, p.orgaos)}${situacao('Senado Federal', 'senado', p.senado)}${p.congresso ? situacao('Congresso Nacional', 'congresso', p.congresso) : ''}</div>${fonteDe(fontes, meta, '', !!p.executivo)}</section>
      <section class="bloco"><div class="bloco__top"><h2>Votações nominais em Plenário</h2></div><div id="tVot"></div>${fonteDe(['camara', 'senado'], meta)}</section>
      <section class="bloco"><div class="bloco__top"><h2>Tramitação na Câmara</h2>${(p.tramitacao || []).length > 12 ? '<button class="lnk" type="button" id="tramTudo">Mostrar todos os andamentos</button>' : ''}</div><div id="tram"></div>${fonteDe(['camara'], meta, 'tramitação oficial', !!p.executivo)}</section>`;
    document.getElementById('acoes').append(P.botaoAcompanhar('proposicao', k, rotProp(k)));
    // "Em poucas palavras": resumo escrito antes a partir do texto oficial e conferido (método em /sobre#resumos)
    P.resumoCompleto(k).then(r => {
      const el = document.getElementById('emPoucas');
      if (!r || !el) return;
      const qual = r.texto_desc || 'texto oficial';
      const texto = r.texto_lido ? `<a href="${esc(r.texto_lido)}" target="_blank" rel="noopener">${esc(qual)}</a>` : esc(qual);
      el.innerHTML = `<div class="bloco__top"><h2>Em poucas palavras</h2></div><p class="em-poucas">${esc(r.ficha)}</p>
        <p class="fonte">Fonte: ${texto}${r.texto_desc && r.texto_data ? ' (' + data(r.texto_data) + ')' : ''}${r.fonte_lida_em ? ', lido em ' + data(r.fonte_lida_em) : ''}.</p>`;
      el.hidden = false;
    });
    P.tabela('#tVot', {
      linhas: p.votacoes || [], nomeCsv: `votacoes_${k}`, ordenar: 'data', dir: 'desc', limite: 20,
      vazio: 'Nenhuma votação nominal em Plenário desta proposição desde 2023.',
      colunas: [
        { id: 'data', rot: 'Data', cls: 'nw', html: v => `${data(v.data)} ${tagCasa(v.casa)}`, ordem: 'desc' },
        { id: 'desc', rot: 'Votação', cls: 'larga', bloco: 'tit', html: v => lVot(v.id, v.desc || 'Votação') },
        { id: 'res', rot: 'Resultado', bloco: 'dest', v: v => v.res || null },
        { id: 'placar', rot: 'Sim · Não', cls: 'n', v: v => v.s, html: v => `${num(v.s)} · ${num(v.n)}` },
        { id: 'og', rot: 'Governo orientou', v: v => VOTOS[v.og] || 'Sem orientação' },
      ],
    });
    let sitAnt = null;
    const tram = (p.tramitacao || []).map(t => {
      const mudou = !!t.situacao && t.situacao !== sitAnt;
      if (t.situacao) sitAnt = t.situacao;
      return Object.assign({ mudou }, t);
    }).reverse();
    const desenhaTram = tudo => {
      const el = document.getElementById('tram');
      if (!tram.length) { el.innerHTML = p.camara ? `<p class="vazio">Último andamento: ${esc(p.camara.tramitacao || '—')} em ${dataHora(p.camara.data)}. O histórico completo é guardado para as proposições do Executivo; para as demais, veja a <a href="https://www.camara.leg.br/propostas-legislativas/${p.camara.id}" target="_blank" rel="noopener">página da Câmara</a>.</p>` : '<p class="vazio">Sem tramitação na Câmara.</p>'; return; }
      el.innerHTML = `<ol class="tempo">${(tudo ? tram : tram.slice(0, 12)).map(t => `<li><time>${dataHora(t.data)}</time>${t.orgao ? ` · <small>${P.orgao(t.orgao, p.orgaos)}</small>` : ''}<b>${esc(t.descricao || '')}</b>${t.despacho ? `<p>${esc(t.despacho)}</p>` : ''}${t.mudou ? `<p class="tempo__sit">A situação passou a ser: <b>${esc(frase(t.situacao))}</b></p>` : ''}</li>`).join('')}</ol>`;
    };
    desenhaTram(false);
    const bt = document.getElementById('tramTudo');
    if (bt) bt.onclick = () => { desenhaTram(true); bt.remove(); };
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
