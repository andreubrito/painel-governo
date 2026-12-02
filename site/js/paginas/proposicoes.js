/* Carteira de proposições do Executivo, com filtros na URL */
(function () {
  'use strict';
  const { esc, json, num, data, lParl, lProp, fonte } = P;
  const PADRAO = { tipo: '', fase: '', ano: '', orgao: '', q: '', ordem: '' };
  // os dois grupos somam o total: toda fase está em um deles (a que a regra criar depois entra em "com desfecho")
  const ANDAMENTO = ['Câmara', 'Senado', 'Congresso', 'Em tramitação', 'Sanção'];
  const DESFECHO = ['Norma jurídica', 'Convertida em lei', 'Perdeu a eficácia', 'Rejeitada', 'Retirada', 'Arquivada', 'Encerrada', '—'];
  const ORDEM_FASES = ANDAMENTO.concat(DESFECHO);
  const GRUPOS = [{ id: 'andamento', rot: 'em andamento', tem: x => ANDAMENTO.includes(x) }, { id: 'desfecho', rot: 'com desfecho', tem: x => !ANDAMENTO.includes(x) }];
  // nome da fase nos números do alto e no filtro; na lista, ao lado do tipo da proposição, vale o nome curto
  const ROT_FASE = { 'Em tramitação': 'MP em tramitação', 'Encerrada': 'Encerrada de outra forma', '—': 'Sem situação na fonte' };
  const rotFase = x => ROT_FASE[x] || x;
  const ordemFase = x => (ORDEM_FASES.indexOf(x) + 1) || 99;

  async function iniciar() {
    const el = document.getElementById('carteira');
    let d;
    try { d = await json('proposicoes.json'); } catch (e) { P.falha(el, e, 'a carteira do Executivo'); return; }
    const l0 = d.proposicoes;
    const tipos = [...new Set(l0.map(x => x.tipo))].sort();
    const fases = [...new Set(l0.map(x => x.fase))].sort((a, b) => ordemFase(a) - ordemFase(b));
    const nomes = d.orgaos || {};
    const txtOrgao = sg => P.orgaoTxt(sg, nomes);
    const anos = [...new Set(l0.map(x => String(x.ano)))].sort().reverse();
    const orgaos = [...new Set(l0.map(x => x.orgao).filter(Boolean))].sort((a, b) => txtOrgao(a).localeCompare(txtOrgao(b), 'pt-BR'));
    el.innerHTML = `<section class="bloco" style="padding-top:18px"><div class="cifras soma" id="cif"></div></section>
      <form class="filtros" id="f">
        <label class="campo"><span>Tipo</span><select class="sel" name="tipo"><option value="">Todos</option>${tipos.map(t => `<option>${t}</option>`).join('')}</select></label>
        <label class="campo"><span>Fase</span><select class="sel" name="fase"><option value="">Todas</option>${GRUPOS.map(g => `<optgroup label="${g.rot.charAt(0).toUpperCase() + g.rot.slice(1)}"><option value="${g.id}">Todas ${g.rot}</option>${fases.filter(g.tem).map(t => `<option value="${esc(t)}">${esc(rotFase(t))}</option>`).join('')}</optgroup>`).join('')}</select></label>
        <label class="campo"><span>Ano</span><select class="sel" name="ano"><option value="">Todos</option>${anos.map(t => `<option>${t}</option>`).join('')}</select></label>
        <label class="campo"><span>Órgão na Câmara</span><select class="sel" name="orgao"><option value="">Todos</option>${orgaos.map(t => `<option value="${esc(t)}">${esc(txtOrgao(t))}</option>`).join('')}</select></label>
        <label class="campo" style="flex:1 1 220px"><span>Texto</span><input class="inp" name="q" type="search" placeholder="Número ou palavra da ementa"></label>
        <input type="hidden" name="ordem"><button class="lnk" type="button" id="limpa">Limpar filtros</button>
      </form>
      <section class="bloco"><div id="t"></div>${fonte(d.fonte, 'autoria do Poder Executivo segundo cada Casa')}
      <p class="nota">Fase: onde a proposição está agora, pela situação que cada Casa informa. “Em andamento” reúne Câmara, Senado, Congresso (projetos de lei do Congresso), MP em tramitação e sanção; as demais fases são desfechos. Os números do alto somam o total e filtram a lista. <a href="/sobre#fase">Como a fase é definida</a></p></section>`;
    const form = document.getElementById('f');
    Object.keys(PADRAO).forEach(k => { form.elements[k].value = P.param(k, PADRAO[k]); });
    const grupoDe = id => GRUPOS.find(g => g.id === id);
    let tab;
    const desenha = () => {
      const f = Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()]));
      const ch = P.chaveDeTexto(f.q), q = P.semAcento(f.q);
      // semFase: o recorte dos outros filtros. Os números do alto contam as fases dentro dele e filtram a lista ao clicar
      const semFase = l0.filter(x => (!f.tipo || x.tipo === f.tipo) && (!f.ano || String(x.ano) === f.ano)
        && (!f.orgao || x.orgao === f.orgao) && (!f.q || (ch ? x.chave === ch : P.semAcento(x.ementa + ' ' + P.rotProp(x.chave)).includes(q))));
      const l = semFase.filter(x => !f.fase || (grupoDe(f.fase) ? grupoDe(f.fase).tem(x.fase) : x.fase === f.fase));
      const cont = {};
      semFase.forEach(x => cont[x.fase] = (cont[x.fase] || 0) + 1);
      // total = em andamento + com desfecho, e cada grupo = soma das fases dele. O filtro de fase não muda estes números: marca o botão
      const outros = f.tipo || f.ano || f.orgao || f.q;
      const bt = (v, n, rot, cls) => `<button type="button" class="${cls}" data-fase="${esc(v)}" aria-pressed="${f.fase === v}" title="${f.fase === v ? 'Tirar o filtro de fase' : 'Mostrar só estas na lista'}"><span class="cifra__n">${num(n)}</span><span class="cifra__r">${esc(rot)}</span></button>`;
      document.getElementById('cif').innerHTML = `<div class="cifra soma__total"><span class="cifra__n">${num(semFase.length)}</span><span class="cifra__r">${outros ? 'proposições do Executivo com os filtros escolhidos' : 'proposições de autoria do Executivo na base'}</span></div>`
        + GRUPOS.map(g => {
          const fs = Object.keys(cont).filter(g.tem).sort((a, b) => ordemFase(a) - ordemFase(b));
          const n = fs.reduce((t, x) => t + cont[x], 0);
          return `<div class="soma__grupo" role="group" aria-label="${num(n)} ${g.rot}">${bt(g.id, n, g.rot, 'cifra cifra--filtro')}<div class="soma__partes">${fs.map(x => bt(x, cont[x], rotFase(x), 'cifra cifra--filtro cifra--parte')).join('')}</div></div>`;
        }).join('');
      const colunas = [
        { id: 'chave', rot: 'Proposição', cls: 'nw', v: x => `${x.tipo} ${String(x.ano)} ${String(P.rotProp(x.chave).split(' ')[1]).padStart(9, '0')}`, html: x => lProp(x.chave) },
        { id: 'ementa', rot: 'Ementa', cls: 'larga', html: x => `${esc(x.ementa)}${x.ult_tram ? `<br><small>Último andamento na Câmara: ${esc(x.ult_tram)}</small>` : ''}` },
        { id: 'fase', rot: 'Fase', v: x => x.fase, html: x => `<b>${esc(x.fase)}</b>${x.sit ? `<br><small>${esc(P.frase(x.sit))}</small>` : ''}`, csv: x => x.fase + (x.sit ? ' · ' + P.frase(x.sit) : '') },
        { id: 'orgao', rot: 'Órgão na Câmara', v: x => (x.orgao ? txtOrgao(x.orgao) : null), html: x => (x.orgao ? P.orgao(x.orgao, nomes) : '—') },
        { id: 'relator', rot: 'Relator', v: x => x.relator_nome || x.relator_texto || null, html: x => x.relator ? lParl(x.relator, x.relator_nome) : esc(x.relator_texto || '—') },
        { id: 'prazo', rot: 'Prazo MP', cls: 'nw', v: x => x.prazo || null, html: x => x.prazo ? data(x.prazo) : '—' },
        { id: 'ult', rot: 'Última mudança', cls: 'nw', ordem: 'desc', v: x => x.ult || null, html: x => data(x.ult) },
        { id: 'apres', rot: 'Apresentação', cls: 'nw', ordem: 'desc', v: x => x.apres || null, html: x => data(x.apres) },
        { id: 'nvot', rot: 'Votações', cls: 'n', ordem: 'desc' },
      ];
      const celular = x => `<div class="blk__l1"><span class="blk__tit">${lProp(x.chave)}</span><b class="blk__dest">${esc(x.fase)}</b></div>
        <div class="blk__txt">${esc(x.ementa)}</div>
        ${x.sit || x.ult_tram ? `<div class="blk__txt blk__txt--sec">${[x.sit && esc(P.frase(x.sit)), x.ult_tram && 'Último andamento na Câmara: ' + esc(x.ult_tram)].filter(Boolean).join(' · ')}</div>` : ''}
        ${P.pares([['Órgão na Câmara', x.orgao && P.orgao(x.orgao, nomes)], ['Relator', x.relator ? lParl(x.relator, x.relator_nome) : x.relator_texto && esc(x.relator_texto)], ['Prazo da MP', x.prazo && data(x.prazo)],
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
