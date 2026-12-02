/* Bancadas, blocos, lideranças, mudanças e comissões */
(function () {
  'use strict';
  const { esc, json, num, pct, data, lParl, lPart, fonte } = P;
  const NOMES = { camara: 'Câmara dos Deputados', senado: 'Senado Federal' };

  // Faixa de cadeiras: um segmento por partido, do maior para o menor. A sigla vai escrita sobre o segmento quando cabe;
  // a legenda repete a ordem, com o tom de cada segmento, para o partido não depender só da posição.
  function faixa(partidos, campo, total) {
    const ps = partidos.filter(p => p[campo] > 0).sort((a, b) => b[campo] - a[campo]);
    const maioria = Math.floor(total / 2) + 1;
    return `<div class="faixa-cx"><div class="faixa" role="img" aria-label="${esc(ps.map(p => p.sigla + ' ' + p[campo]).join(', '))}">${ps.map(p => `<span style="width:${(100 * p[campo] / total).toFixed(3)}%" title="${esc(p.sigla)}: ${p[campo]}"><i aria-hidden="true">${esc(p.sigla)}</i></span>`).join('')}</div>
      <span class="meio" style="left:${(100 * maioria / total).toFixed(2)}%" title="Maioria absoluta: ${maioria}"></span></div>
      <div class="faixa__eixo"><span>0</span><span>maioria absoluta: ${maioria}</span><span>${total}</span></div>
      <p class="faixa-rot">${ps.slice(0, 10).map((p, i) => `<span><i class="faixa-rot__tom faixa-rot__tom--${i % 4 + 1}"></i><b>${esc(p.sigla)}</b> ${p[campo]}</span>`).join('')}${ps.length > 10 ? `<span>e mais ${ps.length - 10} partidos</span>` : ''}</p>`;
  }
  // a sigla só aparece sobre o segmento em que cabe inteira; refaz a conta quando a largura muda
  function rotulosDasFaixas(raiz) {
    const medir = f => f.querySelectorAll(':scope > span').forEach(seg => { const r = seg.firstElementChild; r.hidden = false; r.hidden = r.offsetWidth > seg.offsetWidth - 3; });
    const ro = 'ResizeObserver' in window ? new ResizeObserver(es => es.forEach(e => medir(e.target))) : null;
    raiz.querySelectorAll('.faixa').forEach(f => { medir(f); if (ro) ro.observe(f); });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => raiz.querySelectorAll('.faixa').forEach(medir));
  }

  function casa(c, b) {
    const dif = p => p.eleitos_2027 - p.atual;
    return `<div class="casa casa--${c}" id="${c}"><p class="casa__nome">${NOMES[c]}</p>
      <div class="cifras"><div class="cifra"><span class="cifra__n">${num(b.em_exercicio)}</span><span class="cifra__r">em exercício de ${b.total} cadeiras</span></div>
        <div class="cifra"><span class="cifra__n">${num(b.partidos.filter(p => p.atual).length)}</span><span class="cifra__r">partidos com bancada hoje</span></div>
        <div class="cifra"><span class="cifra__n">${num(b.partidos.filter(p => p.eleitos_2027).length)}</span><span class="cifra__r">partidos na composição de 2027</span></div></div>
      <h3 style="margin:22px 0 2px">Hoje</h3>${faixa(b.partidos, 'atual', b.total)}
      <h3 style="margin:18px 0 2px">Composição eleita para 2027</h3>${faixa(b.partidos, 'eleitos_2027', b.total)}
      ${fonte(b.fonte_eleitos, c === 'camara' ? 'resultado oficial de 2026, situação na diplomação' : 'mandatos até 2031 e eleitos em 2026')}
      <div id="tp-${c}" style="margin-top:18px"></div>${fonte(b.fonte)}
      <h3 id="${c}-liderancas" style="margin:26px 0 8px">Lideranças</h3>
      ${b.liderancas.length ? `<ul class="itens">${b.liderancas.map(l => `<li class="item item--sem-quando"><div class="item__o"><div class="item__tit">${lParl(l.id, l.nome)} <small>${esc(l.partido || '')}</small></div><p class="item__txt">${esc(l.bancada)}</p></div><span class="item__lado">${esc(l.cargo)}</span></li>`).join('')}</ul>` : '<p class="vazio">Sem lideranças registradas na fonte.</p>'}
      <h3 id="${c}-blocos" style="margin:26px 0 8px">Blocos e federações</h3>
      <ul class="itens">${b.blocos.map(x => `<li class="item item--sem-quando"><div class="item__o"><div class="item__tit">${esc(x.nome)}</div><p class="item__txt">${x.partidos.map(lPart).join(', ') || '—'}${x.pelo_nome ? ' <small>(partidos pelo nome oficial; a fonte não lista a composição)</small>' : ''}</p></div><span class="item__lado"><b>${num(x.cadeiras)}</b> cadeiras<br><small>${esc(x.tipo)}</small></span></li>`).join('')}</ul>
      ${fonte(b.fonte)}
      <h3 id="${c}-trocas" style="margin:26px 0 8px">Trocas de partido nos últimos 180 dias</h3><div id="tm-${c}"></div>
      ${c === 'camara' ? `<h3 id="${c}-saidas" style="margin:26px 0 8px">Saídas de exercício nos últimos 180 dias</h3><div id="ta-${c}"></div>` : ''}
      ${fonte(b.fonte)}</div>`;
  }

  async function bancadas() {
    const el = document.getElementById('abaBancadas');
    let b;
    try { b = await json('bancadas.json'); } catch (e) { P.falha(el, e, 'as bancadas'); return; }
    const atalhos = c => `<span class="atalhos__grupo atalhos__grupo--${c}"><b>${P.CASAS[c]}</b><a href="#${c}">Bancadas</a><a href="#${c}-liderancas">Lideranças</a><a href="#${c}-blocos">Blocos e federações</a><a href="#${c}-trocas">Trocas de partido</a>${c === 'camara' ? '<a href="#camara-saidas">Saídas de exercício</a>' : ''}</span>`;
    el.innerHTML = `<section class="bloco"><nav class="atalhos" aria-label="Atalhos desta página"><span class="atalhos__rot">Nesta página</span>${atalhos('camara')}${atalhos('senado')}</nav>
      <div class="casas">${casa('camara', b.camara)}${casa('senado', b.senado)}</div>
      <p class="nota">Faixas: cada segmento é um partido, do maior para o menor, com a sigla escrita onde cabe e, abaixo, a lista na mesma ordem. Os tons da cor da Casa só separam um partido do outro. A linha tracejada marca a maioria absoluta. “Voto com o governo”: votações nominais desde 2023 em que o Governo orientou Sim ou Não.</p></section>`;
    rotulosDasFaixas(el);
    for (const c of ['camara', 'senado']) {
      P.tabela(`#tp-${c}`, {
        linhas: b[c].partidos, nomeCsv: `bancadas_${c}`, ordenar: 'atual', dir: 'desc', limite: 40,
        colunas: [
          { id: 'sigla', rot: 'Partido', html: p => p.ficha ? lPart(p.sigla) : esc(p.sigla) },
          { id: 'atual', rot: 'Hoje', cls: 'n', ordem: 'desc' },
          { id: 'eleitos_2027', rot: '2027', cls: 'n', ordem: 'desc' },
          { id: 'dif', rot: 'Diferença', cls: 'n', ordem: 'desc', v: p => p.eleitos_2027 - p.atual, html: p => { const d = p.eleitos_2027 - p.atual; return d > 0 ? '+' + d : d === 0 ? '0' : '−' + Math.abs(d); } },
          { id: 'lider', rot: 'Líder', v: p => p.lider_nome, html: p => p.lider ? lParl(p.lider, p.lider_nome) : esc(p.lider_nome || '—') },
          { id: 'gov', rot: 'Com o governo', cls: 'n', ordem: 'desc', html: p => pct(p.gov) },
        ],
      });
      P.tabela(`#tm-${c}`, {
        linhas: b[c].mudancas, nomeCsv: `trocas_${c}`, ordenar: 'data', dir: 'desc', limite: 10, vazio: 'Nenhuma troca de partido no período.',
        colunas: [{ id: 'data', rot: 'Data', cls: 'nw', html: m => data(m.data), ordem: 'desc' }, { id: 'nome', rot: 'Parlamentar', bloco: 'tit', html: m => lParl(m.id, m.nome) }, { id: 'uf', rot: 'UF' },
          { id: 'de', rot: 'De', html: m => lPart(m.de) }, { id: 'para', rot: 'Para', html: m => lPart(m.para) }],
      });
      if (c === 'camara') P.tabela(`#ta-${c}`, {
        linhas: b[c].afastamentos, nomeCsv: 'saidas_exercicio_camara', ordenar: 'data', dir: 'desc', limite: 10, vazio: 'Nenhuma saída de exercício no período.',
        colunas: [{ id: 'data', rot: 'Data', cls: 'nw', html: m => data(m.data), ordem: 'desc' }, { id: 'nome', rot: 'Deputado', bloco: 'tit', html: m => lParl(m.id, m.nome) }, { id: 'partido', rot: 'Partido', html: m => lPart(m.partido) },
          { id: 'situacao', rot: 'Situação' }, { id: 'descricao', rot: 'Motivo', cls: 'larga' }],
      });
    }
    P.irParaAncora();
  }

  let comissoes = null;
  async function comissoesAba() {
    const el = document.getElementById('abaComissoes');
    if (!comissoes) { try { comissoes = await json('comissoes.json'); } catch (e) { P.falha(el, e, 'as comissões'); return; } }
    const casaSel = P.param('casa', 'camara');
    const id = P.param('comissao');
    const lista = comissoes.comissoes.filter(c => c.casa === casaSel);
    el.innerHTML = `<div class="filtros"><div class="seg" role="group" aria-label="Casa"><button type="button" data-casa="camara" aria-pressed="${casaSel === 'camara'}">Câmara</button><button type="button" data-casa="senado" aria-pressed="${casaSel === 'senado'}">Senado</button></div>
      <label class="campo"><span>Comissão</span><select class="sel" id="selCom"><option value="">Todas as comissões permanentes</option>${lista.map(c => `<option value="${esc(c.id)}"${c.id === id ? ' selected' : ''}>${esc(c.sigla)} · ${esc(c.nome)}</option>`).join('')}</select></label></div>
      <div id="comCorpo"></div>`;
    el.querySelectorAll('[data-casa]').forEach(b => b.onclick = () => { P.params({ casa: b.dataset.casa, comissao: '' }); comissoesAba(); });
    document.getElementById('selCom').onchange = ev => { P.params({ comissao: ev.target.value }); comissoesAba(); };
    const corpo = document.getElementById('comCorpo');
    const c = lista.find(x => x.id === id);
    if (!c) {
      corpo.innerHTML = '<section class="bloco"><div id="tCom"></div>' + fonte(comissoes.fonte, 'composição vigente') + '</section>';
      P.tabela('#tCom', {
        linhas: lista, nomeCsv: `comissoes_${casaSel}`, ordenar: 'sigla', dir: 'asc', limite: 60,
        colunas: [
          { id: 'sigla', rot: 'Sigla', html: x => `<a href="?aba=comissoes&casa=${casaSel}&comissao=${encodeURIComponent(x.id)}">${esc(x.sigla)}</a>` },
          { id: 'nome', rot: 'Comissão', cls: 'larga' },
          { id: 'presidente', rot: 'Presidência', v: x => x.presidente && x.presidente.nome, html: x => x.presidente ? `${lParl(x.presidente.id, x.presidente.nome)} <small>${esc(x.presidente.partido)}</small>` : '—' },
          { id: 'titulares', rot: 'Titulares', cls: 'n', ordem: 'desc' },
          { id: 'maior', rot: 'Maiores bancadas', v: x => Object.entries(x.por_partido).slice(0, 3).map(([s, n]) => `${s} ${n}`).join(', ') },
        ],
      });
      return;
    }
    const ordem = Object.entries(c.por_partido);
    corpo.innerHTML = `<section class="bloco"><div class="bloco__top"><h2>${esc(c.sigla)} · ${esc(c.nome)}</h2><a class="lnk" href="${esc(c.url)}" target="_blank" rel="noopener">Página oficial</a></div>
      <p class="bloco__sub">${esc(c.nome_oficial)}. ${num(c.titulares)} titulares${c.presidente ? ` · presidência: ${lParl(c.presidente.id, c.presidente.nome)} (${esc(c.presidente.partido)})` : ''}.</p>
      <div class="colunas"><div><h3 style="margin:0 0 8px">Titulares por partido</h3>${ordem.map(([s, n]) => `<div class="linha-barra"><b>${lPart(s)}</b><span class="barra barra--${c.casa}"><i style="width:${(100 * n / ordem[0][1]).toFixed(1)}%"></i></span><span>${n}</span></div>`).join('')}</div>
      <div><h3 style="margin:0 0 8px">Membros</h3><div id="tMem"></div></div></div>${fonte(comissoes.fonte, 'composição vigente')}</section>`;
    P.tabela('#tMem', {
      linhas: c.composicao.map(([id2, nome, partido, uf, cargo]) => ({ id: id2, nome, partido, uf, cargo })), nomeCsv: `membros_${c.sigla}`, ordenar: 'cargo', dir: 'asc', limite: 200,
      colunas: [{ id: 'nome', rot: 'Nome', html: m => lParl(m.id, m.nome) }, { id: 'partido', rot: 'Partido', html: m => lPart(m.partido) }, { id: 'uf', rot: 'UF' },
        { id: 'cargo', rot: 'Cargo', v: m => m.cargo, csv: m => m.cargo }],
    });
  }

  function aba(nome) {
    document.querySelectorAll('[data-aba]').forEach(b => b.setAttribute('aria-pressed', b.dataset.aba === nome));
    document.getElementById('abaBancadas').hidden = nome !== 'bancadas';
    document.getElementById('abaComissoes').hidden = nome !== 'comissoes';
    if (nome === 'comissoes') comissoesAba();
  }

  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-aba]').forEach(b => b.onclick = () => { P.params({ aba: b.dataset.aba === 'bancadas' ? '' : b.dataset.aba }); aba(b.dataset.aba); });
    bancadas();
    aba(P.param('aba', 'bancadas'));
  });
})();
