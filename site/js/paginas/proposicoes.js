/* Carteira de proposições do Executivo, com filtros na URL */
(function () {
  'use strict';
  const { esc, json, num, data, lParl, lProp, fonte } = P;
  const PADRAO = { tipo: '', fase: '', ano: '', orgao: '', q: '', ordem: '' };
  const ORDEM_FASES = ['Câmara', 'Senado', 'Congresso', 'Em tramitação', 'Sanção', 'Norma jurídica', 'Convertida em lei', 'Perdeu a eficácia', 'Rejeitada', 'Arquivada', 'Encerrada', '—'];

  async function iniciar() {
    const el = document.getElementById('carteira');
    let d;
    try { d = await json('proposicoes.json'); } catch (e) { P.falha(el, e, 'a carteira do Executivo'); return; }
    const l0 = d.proposicoes;
    const tipos = [...new Set(l0.map(x => x.tipo))].sort();
    const fases = [...new Set(l0.map(x => x.fase))].sort((a, b) => ORDEM_FASES.indexOf(a) - ORDEM_FASES.indexOf(b));
    const anos = [...new Set(l0.map(x => String(x.ano)))].sort().reverse();
    const orgaos = [...new Set(l0.map(x => x.orgao).filter(Boolean))].sort();
    el.innerHTML = `<section class="bloco" style="padding-top:18px"><div class="cifras" id="cif"></div></section>
      <form class="filtros" id="f">
        <label class="campo"><span>Tipo</span><select class="sel" name="tipo"><option value="">Todos</option>${tipos.map(t => `<option>${t}</option>`).join('')}</select></label>
        <label class="campo"><span>Fase</span><select class="sel" name="fase"><option value="">Todas</option><option value="andamento">Em andamento</option>${fases.map(t => `<option>${esc(t)}</option>`).join('')}</select></label>
        <label class="campo"><span>Ano</span><select class="sel" name="ano"><option value="">Todos</option>${anos.map(t => `<option>${t}</option>`).join('')}</select></label>
        <label class="campo"><span>Órgão na Câmara</span><select class="sel" name="orgao"><option value="">Todos</option>${orgaos.map(t => `<option>${esc(t)}</option>`).join('')}</select></label>
        <label class="campo" style="flex:1 1 220px"><span>Texto</span><input class="inp" name="q" type="search" placeholder="Número ou palavra da ementa"></label>
        <input type="hidden" name="ordem"><button class="lnk" type="button" id="limpa">Limpar filtros</button>
      </form>
      <section class="bloco"><div id="t"></div>${fonte(d.fonte, 'autoria do Poder Executivo segundo cada Casa')}
      <p class="nota">Fase: onde a proposição está agora, pela situação mais recente na Câmara, no Senado ou no Congresso. “Em andamento” reúne Câmara, Senado, Congresso, MP em tramitação e sanção.</p></section>`;
    const form = document.getElementById('f');
    Object.keys(PADRAO).forEach(k => { form.elements[k].value = P.param(k, PADRAO[k]); });
    const andamento = ['Câmara', 'Senado', 'Congresso', 'Em tramitação', 'Sanção'];
    let tab;
    const desenha = () => {
      const f = Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()]));
      const ch = P.chaveDeTexto(f.q), q = P.semAcento(f.q);
      // semFase: o recorte dos outros filtros. Os números do alto contam as fases dentro dele e filtram a lista ao clicar
      const semFase = l0.filter(x => (!f.tipo || x.tipo === f.tipo) && (!f.ano || String(x.ano) === f.ano)
        && (!f.orgao || x.orgao === f.orgao) && (!f.q || (ch ? x.chave === ch : P.semAcento(x.ementa + ' ' + P.rotProp(x.chave)).includes(q))));
      const l = semFase.filter(x => !f.fase || (f.fase === 'andamento' ? andamento.includes(x.fase) : x.fase === f.fase));
      const cont = {};
      semFase.forEach(x => cont[x.fase] = (cont[x.fase] || 0) + 1);
      document.getElementById('cif').innerHTML = `<div class="cifra"><span class="cifra__n">${num(l.length)}</span><span class="cifra__r">${f.fase ? 'proposições nesta fase' : 'proposições no recorte'}</span></div>`
        + ORDEM_FASES.filter(x => cont[x]).slice(0, 6).map(x => `<button type="button" class="cifra cifra--filtro" data-fase="${esc(x)}" aria-pressed="${f.fase === x}" title="${f.fase === x ? 'Tirar o filtro de fase' : 'Mostrar só esta fase'}"><span class="cifra__n">${num(cont[x])}</span><span class="cifra__r">${esc(x)}</span></button>`).join('');
      const colunas = [
        { id: 'chave', rot: 'Proposição', cls: 'nw', v: x => `${x.tipo} ${String(x.ano)} ${String(P.rotProp(x.chave).split(' ')[1]).padStart(9, '0')}`, html: x => lProp(x.chave) },
        { id: 'ementa', rot: 'Ementa', cls: 'larga', html: x => `${esc(x.ementa)}${x.ult_tram ? `<br><small>Último andamento na Câmara: ${esc(x.ult_tram)}</small>` : ''}` },
        { id: 'fase', rot: 'Fase', v: x => x.fase, html: x => `<b>${esc(x.fase)}</b>${x.sit ? `<br><small>${esc(x.sit)}</small>` : ''}` },
        { id: 'orgao', rot: 'Órgão', v: x => x.orgao || null },
        { id: 'relator', rot: 'Relator', v: x => x.relator_nome || x.relator_texto || null, html: x => x.relator ? lParl(x.relator, x.relator_nome) : esc(x.relator_texto || '—') },
        { id: 'prazo', rot: 'Prazo MP', cls: 'nw', v: x => x.prazo || null, html: x => x.prazo ? data(x.prazo) : '—' },
        { id: 'ult', rot: 'Última mudança', cls: 'nw', ordem: 'desc', v: x => x.ult || null, html: x => data(x.ult) },
        { id: 'apres', rot: 'Apresentação', cls: 'nw', ordem: 'desc', v: x => x.apres || null, html: x => data(x.apres) },
        { id: 'nvot', rot: 'Votações', cls: 'n', ordem: 'desc' },
      ];
      const celular = x => `<div class="blk__l1"><span class="blk__tit">${lProp(x.chave)}</span><b class="blk__dest">${esc(x.fase)}</b></div>
        <div class="blk__txt">${esc(x.ementa)}</div>
        ${x.sit || x.ult_tram ? `<div class="blk__txt blk__txt--sec">${[x.sit && esc(P.frase(x.sit)), x.ult_tram && 'Último andamento na Câmara: ' + esc(x.ult_tram)].filter(Boolean).join(' · ')}</div>` : ''}
        ${P.pares([['Órgão', x.orgao && esc(x.orgao)], ['Relator', x.relator ? lParl(x.relator, x.relator_nome) : x.relator_texto && esc(x.relator_texto)], ['Prazo da MP', x.prazo && data(x.prazo)],
          ['Última mudança', x.ult && data(x.ult)], ['Apresentação', x.apres && data(x.apres)], ['Votações', x.nvot ? num(x.nvot) : null]])}`;
      const contagem = n => `${num(n)} ${n === 1 ? 'proposição' : 'proposições'}`;
      if (tab) tab.redesenhar(l); else tab = P.tabela('#t', { linhas: l, colunas, celular, contagem, nomeCsv: 'proposicoes_executivo', ordenar: f.ordem || 'ult', dir: 'desc', limite: 50, passo: 100 });
    };
    form.oninput = form.onchange = () => { P.params(Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()]))); desenha(); };
    form.onsubmit = ev => ev.preventDefault();
    document.getElementById('cif').onclick = ev => {
      const bt = ev.target.closest('[data-fase]');
      if (!bt) return;
      form.elements.fase.value = bt.getAttribute('aria-pressed') === 'true' ? '' : bt.dataset.fase;
      form.onchange();
      const novo = document.querySelector(`#cif [data-fase="${CSS.escape(bt.dataset.fase)}"]`);
      if (novo) novo.focus({ preventScroll: true });   // os números são redesenhados: o foco volta ao mesmo botão
      const t = document.getElementById('t');
      if (t.getBoundingClientRect().top > window.innerHeight) t.scrollIntoView({ block: 'start' });   // no celular a lista começa duas telas abaixo
    };
    document.getElementById('limpa').onclick = () => { Object.keys(PADRAO).forEach(k => form.elements[k].value = ''); form.onchange(); };
    desenha();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
