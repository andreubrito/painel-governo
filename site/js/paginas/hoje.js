/* Hoje: desde o último dia útil, pauta de hoje, prazos de 7 dias, sua lista */
(function () {
  'use strict';
  const { esc, json, num, data, dataHora, dataCurta, diaSemana, lParl, lPart, lProp, lVot, tagCasa, rotProp, fonte, VOTOS } = P;

  function evento(e) {
    const exec = e.executivo && e.executivo.length ? `<p class="item__txt">Do Executivo: ${e.executivo.map(k => lProp(k)).join(', ')}</p>` : '';
    return `<li class="item"><span class="item__quando">${esc(e.hora || '')}</span>
      <div class="item__o"><div class="item__tit">${esc(e.orgao_nome || e.orgao)}${e.plenario ? '' : ' <small>(' + esc(e.orgao) + ')</small>'}</div>
      <p class="item__txt">${esc(e.tipo || '')}${e.titulo ? ' · ' + esc(e.titulo) : ''}</p>${exec}</div>
      <span class="item__lado">${[e.n_itens ? num(e.n_itens) + (e.n_itens === 1 ? ' item' : ' itens') : '', e.url ? `<a href="${esc(e.url)}" target="_blank" rel="noopener">oficial</a>` : ''].filter(Boolean).join(' · ')}<br><small>${esc(e.situacao || '')}</small></span></li>`;
  }
  function relevante(e) { return e.plenario || e.n_itens > 0 || /delibera/i.test(e.tipo || ''); }

  function pauta(h, meta) {
    const el = document.getElementById('hojePauta');
    const col = (casa, nome) => {
      const evs = h.pauta_hoje.filter(e => e.casa === casa);
      const rel = evs.filter(relevante), outros = evs.length - rel.length;
      return `<div class="casa casa--${casa}"><p class="casa__nome">${nome}</p>${rel.length ? `<ul class="itens">${rel.map(evento).join('')}</ul>` : `<p class="vazio">Nenhuma sessão de Plenário ou reunião deliberativa marcada para hoje.</p>`}
        ${outros ? `<p class="nota">Mais ${num(outros)} ${outros === 1 ? 'evento' : 'eventos'} sem deliberação (audiências, seminários, solenidades). <a href="/congresso/pauta?dia=${h.hoje}&casa=${casa}">Ver todos</a></p>` : ''}</div>`;
    };
    let extra = '';
    if (!h.pauta_hoje.length) {
      if (h.recesso && h.hoje >= h.recesso.inicio) extra = `<p class="vazio"><b>Recesso parlamentar</b> até ${data(h.recesso.fim)}. Sessões só com convocação extraordinária.</p>`;
      else if (h.proximo_evento) extra = `<p class="vazio">Nada marcado para hoje. Próximo evento conhecido: <b>${esc(h.proximo_evento.orgao_nome)}</b>, ${diaSemana(h.proximo_evento.data)} ${data(h.proximo_evento.data)} às ${esc(h.proximo_evento.hora || '')}.</p>`;
    }
    el.innerHTML = extra || `<div class="casas casas--3">${col('camara', 'Câmara dos Deputados')}${col('senado', 'Senado Federal')}${col('congresso', 'Congresso Nacional')}</div>`;
    el.insertAdjacentHTML('beforeend', P.fonteDe(['camara', 'senado', 'congresso'], meta, 'agenda oficial de cada Casa', true));
  }

  function prazos(h, meta) {
    const el = document.getElementById('hojePrazos');
    if (!h.prazos_7.length) { el.innerHTML = '<p class="vazio">Nenhum prazo de medida provisória ou de sanção vence nos próximos 7 dias.</p>' + P.fonteDe(['congresso'], meta); return; }
    el.innerHTML = `<ul class="itens">${h.prazos_7.map(p => `<li class="item"><span class="item__quando">${data(p.fim)}</span>
      <div class="item__o"><div class="item__tit">${p.chave ? lProp(p.chave) : 'Matéria'} <span class="tag tag--congresso">${esc(p.tipo)}</span></div><p class="item__txt">${esc(p.ementa)}</p></div>
      <span class="item__lado ${p.dias <= 1 ? 'ruim' : p.dias <= 3 ? 'atencao' : ''}"><b>${p.dias === 0 ? 'vence hoje' : p.dias === 1 ? 'falta 1 dia' : 'faltam ' + p.dias + ' dias'}</b>${p.url ? `<br><a href="${esc(p.url)}" target="_blank" rel="noopener">oficial</a>` : ''}</span></li>`).join('')}</ul>`
      + P.fonteDe(['congresso'], meta, 'prazos oficiais calculados pelo Congresso, já com o recesso');
  }

  function votacoes(h, meta) {
    const el = document.getElementById('hojeVot');
    if (!h.votacoes.length) { el.innerHTML = `<p class="vazio">Nenhuma votação nominal em Plenário desde ${data(h.desde)}.</p>` + P.fonteDe(['camara', 'senado'], meta, '', true); return; }
    el.innerHTML = `<ul class="itens">${h.votacoes.map(v => {
      const og = v.og === 'S' || v.og === 'N' ? `Governo orientou <b>${VOTOS[v.og]}</b>${v.base ? ` · ${P.pct(100 * v.al / v.base)} votaram com a orientação` : ''}` : (v.sec ? 'Votação secreta' : 'Sem orientação do Governo');
      return `<li class="item"><span class="item__quando">${dataCurta(v.data)} ${esc(v.hora || '')}<br>${tagCasa(v.casa)}</span>
      <div class="item__o"><div class="item__tit">${lVot(v.id, v.rot)}</div><p class="item__txt">${esc(v.desc)}</p><p class="item__txt">${og}</p></div>
      <span class="item__lado"><b>${esc(v.res || '')}</b><br>${num(v.s)} sim · ${num(v.n)} não</span></li>`;
    }).join('')}</ul>` + P.fonteDe(['camara', 'senado'], meta, '', true);
  }

  function tramitacoes(h, meta) {
    const el = document.getElementById('hojeTram');
    if (!h.tramitacoes.length) { el.innerHTML = `<p class="vazio">Nenhuma proposição de autoria do Executivo teve tramitação registrada desde ${data(h.desde)}.</p>` + P.fonteDe(['camara', 'senado'], meta, 'tramitação oficial', true); return; }
    el.innerHTML = `<ul class="itens">${h.tramitacoes.slice(0, 25).map(t => `<li class="item"><span class="item__quando">${dataHora(t.data).replace(/\/\d{4}/, '')}</span>
      <div class="item__o"><div class="item__tit">${lProp(t.chave)} <small>${esc(t.orgao || '')}</small></div><p class="item__txt"><b>${esc(t.descricao || '')}</b>${t.despacho ? ' · ' + esc(t.despacho) : ''}</p><p class="item__txt">${esc(t.ementa)}</p></div><span></span></li>`).join('')}</ul>
      ${h.n_tramitacoes > 25 ? `<p class="nota">Mostrando 25 de ${num(h.n_tramitacoes)}. <a href="/congresso/proposicoes?ordem=ult">Ver a carteira inteira</a></p>` : ''}` + P.fonteDe(['camara', 'senado'], meta, 'tramitação oficial', true);
  }

  function mudancas(h, meta) {
    const el = document.getElementById('hojeMud');
    if (!h.mudancas.length) { el.innerHTML = `<p class="vazio">Nenhuma troca de partido, posse ou afastamento registrado desde ${data(h.desde)}.</p>` + P.fonteDe(['camara', 'senado'], meta); return; }
    el.innerHTML = `<ul class="itens">${h.mudancas.map(m => `<li class="item"><span class="item__quando">${data(m.data)}<br>${tagCasa(m.casa)}</span>
      <div class="item__o"><div class="item__tit">${lParl(m.id, m.nome)}</div><p class="item__txt">${m.de ? `Mudou de partido: ${lPart(m.de)} → ${lPart(m.para)}` : esc(m.evento) + (m.situacao ? ' · ' + esc(m.situacao) : '')}</p></div><span></span></li>`).join('')}</ul>` + P.fonteDe(['camara', 'senado'], meta);
  }

  function mpvs(h, meta) {
    const el = document.getElementById('hojeMpv');
    const it = h.mpvs_novas.map(m => ({ data: m.data, html: `<div class="item__tit">${lProp(m.chave)} <span class="tag tag--congresso">MP editada</span></div><p class="item__txt">${esc(m.ementa)}</p><p class="item__txt">Prazo final: ${data(m.prazo)}</p>` }))
      .concat(h.vetos_novos.map(v => ({ data: v.data, html: `<div class="item__tit"><a href="${esc(v.url)}" target="_blank" rel="noopener">${esc(rotProp(v.chave))}</a> <span class="tag tag--congresso">Veto ${v.total ? 'total' : 'parcial'}</span></div><p class="item__txt">${esc(v.ementa)}</p>${v.materia ? `<p class="item__txt">Projeto vetado: ${lProp(v.materia)}</p>` : ''}` })));
    if (!it.length) { el.innerHTML = `<p class="vazio">Nenhuma medida provisória editada nem veto novo desde ${data(h.desde)}.</p>` + P.fonteDe(['congresso'], meta); return; }
    el.innerHTML = `<ul class="itens">${it.map(x => `<li class="item"><span class="item__quando">${data(x.data)}</span><div class="item__o">${x.html}</div><span></span></li>`).join('')}</ul>` + P.fonteDe(['congresso'], meta);
  }

  function semana(h, meta) {
    const el = document.getElementById('hojeSemana');
    const evs = h.pauta_semana.filter(relevante);
    if (!evs.length) { el.innerHTML = '<p class="vazio">Nenhuma sessão deliberativa marcada para os próximos dias desta semana.</p>' + P.fonteDe(['camara', 'senado', 'congresso'], meta, '', true); return; }
    const dias = [...new Set(evs.map(e => e.data))];
    el.innerHTML = dias.map(d => `<h3 style="margin:14px 0 6px">${esc(diaSemana(d))}, ${data(d)}</h3><ul class="itens">${evs.filter(e => e.data === d).map(e => evento(e).replace('<span class="item__quando">', `<span class="item__quando">${tagCasa(e.casa)} `)).join('')}</ul>`).join('')
      + P.fonteDe(['camara', 'senado', 'congresso'], meta, '', true);
  }

  async function minhaLista() {
    const el = document.getElementById('hojeLista');
    const l = P.lista();
    if (!l.length) { el.innerHTML = '<p class="vazio">Sua lista está vazia. Nas fichas, use o botão “Acompanhar”.</p>'; return; }
    const linhas = await Promise.all(l.map(async x => {
      if (x.tipo === 'proposicao') {
        try { const d = await json(`prop/${P.fatia(x.id)}.json`); const p = d[x.id] || {}; const ult = (p.tramitacao || []).slice(-1)[0];
          return { x, txt: `${esc(p.fase || '')}${p.camara && p.camara.situacao ? ' · ' + esc(p.camara.situacao) : ''}${ult ? ' · última tramitação em ' + data(ult.data) : ''}` }; } catch (e) { return { x, txt: '' }; }
      }
      return { x, txt: '' };
    }));
    const link = x => x.tipo === 'parlamentar' ? lParl(x.id, x.rotulo) : x.tipo === 'partido' ? lPart(x.id) : lProp(x.id, x.rotulo);
    el.innerHTML = `<ul class="itens">${linhas.map(({ x, txt }) => `<li class="item"><span class="item__quando">${esc({ parlamentar: 'Parlamentar', partido: 'Partido', proposicao: 'Proposição' }[x.tipo] || '')}</span><div class="item__o"><div class="item__tit">${link(x)}</div>${txt ? `<p class="item__txt">${txt}</p>` : ''}</div><span class="item__lado"><button class="lnk" type="button" data-tira="${esc(x.tipo + '|' + x.id)}">Tirar</button></span></li>`).join('')}</ul>
      <p class="nota"><button class="lnk" type="button" id="listaExp">Exportar a lista</button> · <label class="lnk" style="cursor:pointer">Importar lista<input type="file" id="listaImp" accept=".json,application/json" hidden></label></p>`;
    el.querySelectorAll('[data-tira]').forEach(b => b.onclick = () => { const [t, i] = b.dataset.tira.split('|'); P.salvarLista(P.lista().filter(x => !(x.tipo === t && x.id === i))); minhaLista(); });
    document.getElementById('listaExp').onclick = () => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(P.lista(), null, 1)], { type: 'application/json' })); a.download = 'minha_lista_painel.json'; a.click(); };
    document.getElementById('listaImp').onchange = ev => { const f = ev.target.files[0]; if (!f) return; f.text().then(t => { try { const n = JSON.parse(t); if (Array.isArray(n)) { const atual = P.lista(); n.forEach(i => { if (i && i.tipo && i.id && !atual.some(a => a.tipo === i.tipo && a.id === i.id)) atual.push(i); }); P.salvarLista(atual); minhaLista(); } } catch (e) { alert('Arquivo inválido'); } }); };
  }

  async function iniciar() {
    try {
      const [h, meta, saude] = await Promise.all([json('hoje.json'), json('meta.json'), json('saude.json').catch(() => null)]);
      document.getElementById('hojeData').textContent = `${diaSemana(h.hoje)}, ${data(h.hoje)}`;
      document.getElementById('hojeSub').innerHTML = `O que mudou desde o último dia útil (${esc(diaSemana(h.desde))}, ${data(h.desde)}), o que está em pauta hoje e os prazos que vencem em 7 dias.`;
      if (saude) {
        const falhas = Object.entries(saude.fontes).filter(([, f]) => !f.ok);
        if (falhas.length) document.getElementById('hojeAlerta').innerHTML = `<p class="erro" style="margin-top:18px"><b>Fonte com falha na última atualização:</b> ${falhas.map(([, f]) => esc(f.nome) + (f.ultimo_sucesso ? ' (vale o dado de ' + dataHora(f.ultimo_sucesso) + ')' : '')).join('; ')}. <a href="/dados">Detalhes</a></p>`;
      }
      if (h.recesso && h.hoje < h.recesso.inicio) document.getElementById('hojeAlerta').insertAdjacentHTML('beforeend', `<p class="nota">Recesso parlamentar de ${data(h.recesso.inicio)} a ${data(h.recesso.fim)}.</p>`);
      pauta(h, meta); prazos(h, meta); votacoes(h, meta); tramitacoes(h, meta); mudancas(h, meta); mpvs(h, meta); semana(h, meta);
    } catch (e) { P.falha('#hojePauta', e, 'o resumo de hoje'); }
    minhaLista();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
