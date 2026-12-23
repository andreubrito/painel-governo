/* MPs em vigor, sanção ou veto, vetos pendentes e outros prazos */
(function () {
  'use strict';
  const { esc, json, num, data, lProp, fonte } = P;
  let d;

  // na tabela a coluna se chama "Faltam"; na lista do celular o texto vai sozinho, por isso com o verbo
  function dias(n, comVerbo) {
    if (n == null) return '—';
    const cls = n < 0 ? 'ruim' : n <= 3 ? 'ruim' : n <= 10 ? 'atencao' : '';
    const txt = n < 0 ? `venceu há ${-n} ${n === -1 ? 'dia' : 'dias'}` : n === 0 ? 'vence hoje' : n === 1 ? (comVerbo ? 'falta 1 dia' : '1 dia') : (comVerbo ? `faltam ${n} dias` : `${n} dias`);
    return `<b class="${cls}">${txt}</b>`;
  }
  // texto da fonte em maiúsculas, para o meio de uma frase: "AGUARDANDO LEITURA" → "aguardando leitura"
  const emFrase = s => { const t = P.frase(s || ''); return /^[A-ZÀ-Ý][a-zà-ÿ]/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t; };
  const ofic = u => u ? `<a href="${esc(u)}" target="_blank" rel="noopener">oficial</a>` : '';
  const prop = (k, u) => k ? lProp(k) : (u ? ofic(u) : '—');

  function desenha(aba) {
    document.querySelectorAll('[data-aba]').forEach(b => b.setAttribute('aria-pressed', b.dataset.aba === aba));
    const el = document.getElementById('prazos');
    const rec = (d.recesso || []).map(([a, b]) => `${data(a)} a ${data(b)}`).join('; ');
    const rodape = fonte(d.fonte, 'prazos calculados pelo Congresso Nacional' + (rec ? ` · recesso considerado: ${rec}` : ''));
    if (aba === 'mpv') {
      const venc = d.mpvs.filter(m => m.dias != null && m.dias <= 15).length;
      el.innerHTML = `<section class="bloco"><div class="cifras cifras--faixa"><div class="cifra"><span class="cifra__n">${num(d.mpvs.length)}</span><span class="cifra__r">medidas provisórias em tramitação</span></div>
        <div class="cifra"><span class="cifra__n">${num(venc)}</span><span class="cifra__r">perdem a eficácia em até 15 dias se não forem votadas</span></div>
        <div class="cifra"><span class="cifra__n">${num(d.mpvs.filter(m => m.prorrogada).length)}</span><span class="cifra__r">já prorrogadas</span></div></div></section>
        <section class="bloco"><div id="t"></div>${rodape}</section>`;
      P.tabela('#t', {
        linhas: d.mpvs, nomeCsv: 'medidas_provisorias', ordenar: 'prazo_fim', dir: 'asc', limite: 100,
        contagem: n => `${num(n)} ${n === 1 ? 'medida provisória' : 'medidas provisórias'}`,
        celular: m => `<div class="blk__l1"><span>${lProp(m.chave)}</span><b class="blk__dest">${dias(m.dias, true)}</b></div>
          <div class="blk__tit">${esc(m.apelido || m.ementa)}</div>
          ${P.pares([['Vence em', m.prazo_fim && data(m.prazo_fim)], ['', m.prorrogada && 'já prorrogada'], ['', m.situacao && esc(emFrase(m.situacao))], ['Editada em', m.apresentacao && data(m.apresentacao)]])}`,
        colunas: [{ id: 'chave', rot: 'MP', cls: 'nw', v: m => P.rotProp(m.chave), html: m => lProp(m.chave) },
          { id: 'ementa', rot: 'Ementa', cls: 'larga', html: m => `${m.apelido ? `<b>${esc(m.apelido)}</b><br>` : ''}${esc(m.ementa)}` },
          { id: 'apresentacao', rot: 'Edição', cls: 'nw', html: m => data(m.apresentacao) },
          { id: 'prazo_fim', rot: 'Prazo final', cls: 'nw', html: m => data(m.prazo_fim) },
          { id: 'dias', rot: 'Faltam', cls: 'n', html: m => dias(m.dias) },
          { id: 'prorrogada', rot: 'Prorrogada', v: m => m.prorrogada ? 'Sim' : 'Não' },
          { id: 'situacao', rot: 'Situação', html: m => `${P.situacaoHtml('congresso', m.situacao || '')}<br><small>desde ${data(m.data_situacao)} · ${ofic(m.url)}</small>`, v: m => P.frase(m.situacao || '') || null }],
      });
    } else if (aba === 'sancao') {
      const resolvidos = d.sancao.filter(x => x.resolvido).length;
      el.innerHTML = `<section class="bloco"><p class="bloco__sub">Projetos aprovados e enviados à sanção: o Presidente tem 15 dias úteis para sancionar ou vetar (art. 66, § 1º, da Constituição).${resolvidos ? ` ${resolvidos === 1 ? 'Um projeto já teve desfecho e fica' : `${num(resolvidos)} projetos já tiveram desfecho e ficam`} na lista até a data final, sem contagem de dias.` : ''}</p><div id="t"></div>${rodape}</section>`;
      P.tabela('#t', {
        linhas: d.sancao, nomeCsv: 'prazos_sancao', ordenar: 'fim', dir: 'asc', limite: 100, vazio: 'Nenhum projeto aguardando sanção.', contagem: n => `${num(n)} ${n === 1 ? 'projeto' : 'projetos'}`,
        colunas: [{ id: 'identificacao', rot: 'Projeto', cls: 'nw', html: x => x.chave ? lProp(x.chave, x.identificacao) : esc(x.identificacao || '—') },
          { id: 'ementa', rot: 'Ementa', cls: 'larga' }, { id: 'inicio', rot: 'Recebido', cls: 'nw', html: x => data(x.inicio) },
          { id: 'fim', rot: 'Prazo final', cls: 'nw', html: x => data(x.fim) },
          { id: 'dias', rot: 'Faltam', cls: 'n', v: x => x.resolvido ? null : x.dias, html: x => x.resolvido ? 'já resolvido' : dias(x.dias), bloco: 'dest', htmlBloco: x => x.resolvido ? 'já resolvido' : dias(x.dias, true) },
          { id: 'situacao', rot: 'Situação', v: x => P.frase(x.situacao || '') || null }, { id: 'url', rot: 'Fonte', semOrdem: true, semCsv: true, html: x => ofic(x.url) }],
      });
    } else if (aba === 'vetos') {
      const sob = d.vetos.filter(v => v.sobrestando).length;
      el.innerHTML = `<section class="bloco"><div class="cifras cifras--faixa"><div class="cifra"><span class="cifra__n">${num(d.vetos.length)}</span><span class="cifra__r">vetos aguardando deliberação do Congresso</span></div>
        <div class="cifra"><span class="cifra__n">${num(sob)}</span><span class="cifra__r">${P.termo('sobrestamento', 'sobrestando a pauta')} (prazo de 30 dias vencido)</span></div>
        <div class="cifra"><span class="cifra__n">${num(d.vetos.filter(v => v.total).length)}</span><span class="cifra__r">vetos totais</span></div></div></section>
        <section class="bloco"><div id="t"></div>${rodape}</section>`;
      P.tabela('#t', {
        linhas: d.vetos, nomeCsv: 'vetos', ordenar: 'recebimento', dir: 'desc', limite: 50, contagem: n => `${num(n)} ${n === 1 ? 'veto' : 'vetos'}`,
        colunas: [{ id: 'chave', rot: 'Veto', cls: 'nw', v: v => `${v.ano}-${String(v.numero).padStart(4, '0')}`, html: v => `<a href="${esc(v.url)}" target="_blank" rel="noopener">${esc(P.rotProp(v.chave))}</a>` },
          { id: 'assunto', rot: 'Assunto', cls: 'larga', html: v => `<b>${esc(v.assunto || '')}</b><br><small>${esc(v.ementa)}</small>` },
          { id: 'total', rot: 'Tipo', v: v => v.total ? 'Total' : 'Parcial', html: v => (v.total ? 'Total' : 'Parcial') + (v.dispositivos ? `<br><small>${num(v.dispositivos)} ${v.dispositivos === 1 ? 'dispositivo' : 'dispositivos'}</small>` : '') },
          { id: 'materia_vetada', rot: 'Projeto vetado', cls: 'nw', html: v => v.materia_vetada ? lProp(v.materia_vetada) : '—' },
          { id: 'recebimento', rot: 'Recebido', cls: 'nw', html: v => data(v.recebimento) },
          { id: 'sobrestamento', rot: 'Tranca a pauta desde', cls: 'nw', html: v => v.sobrestando ? `<b class="atencao">${data(v.sobrestamento)}</b>` : data(v.sobrestamento) }],
      });
    } else {
      const tipos = [...new Set(d.outros.map(x => x.tipo))].sort();
      el.innerHTML = `<section class="bloco"><div class="filtros"><label class="campo" style="flex:1 1 320px"><span>Tipo de prazo</span><select class="sel" id="ftipo"><option value="">Todos (${num(d.outros.length)})</option>${tipos.map(t => `<option>${esc(t)}</option>`).join('')}</select></label></div><div id="t"></div>${rodape}</section>`;
      const tab = P.tabela('#t', {
        linhas: d.outros, nomeCsv: 'outros_prazos', ordenar: 'fim', dir: 'asc', limite: 50, contagem: n => `${num(n)} ${n === 1 ? 'prazo' : 'prazos'}`,
        colunas: [{ id: 'identificacao', rot: 'Matéria', cls: 'nw', html: x => x.chave ? lProp(x.chave, x.identificacao) : (x.url ? `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.identificacao || 'matéria')}</a>` : esc(x.identificacao || '—')) },
          { id: 'tipo', rot: 'Prazo', cls: 'larga', html: x => `<b>${esc(x.tipo)}</b><br><small>${esc(x.ementa)}</small>` },
          { id: 'inicio', rot: 'Início', cls: 'nw', html: x => data(x.inicio) }, { id: 'fim', rot: 'Fim', cls: 'nw', html: x => data(x.fim) },
          { id: 'dias', rot: 'Faltam', cls: 'n', html: x => dias(x.dias), bloco: 'dest', htmlBloco: x => dias(x.dias, true) }, { id: 'fundamento', rot: 'Fundamento', v: x => x.fundamento || null }],
      });
      const sel = document.getElementById('ftipo');
      sel.value = P.param('tipo', '');
      const filtra = () => { P.params({ tipo: sel.value }); tab.redesenhar(d.outros.filter(x => !sel.value || x.tipo === sel.value)); };
      sel.onchange = filtra;
      if (sel.value) filtra();
    }
  }

  document.addEventListener('DOMContentLoaded', async () => {
    try { [d] = await Promise.all([json('prazos.json'), P.glossario()]); } catch (e) { P.falha('#prazos', e, 'os prazos'); return; }
    document.querySelectorAll('[data-aba]').forEach(b => b.onclick = () => { P.params({ aba: b.dataset.aba === 'mpv' ? '' : b.dataset.aba, tipo: '' }); desenha(b.dataset.aba); });
    desenha(P.param('aba', 'mpv'));
  });
})();
