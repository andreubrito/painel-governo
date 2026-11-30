/* Pauta da semana: filtros por semana, Casa, dia, só deliberativas e só Executivo */
(function () {
  'use strict';
  const { esc, json, num, data, diaSemana, lProp, tagCasa, lParl, fonte } = P;

  function semanaDe(d) { const x = new Date(d + 'T12:00:00'); x.setDate(x.getDate() - ((x.getDay() + 6) % 7)); return x.toISOString().slice(0, 10); }
  function deliberativo(e) { return e.plenario && !/n[aã]o deliberativa|solene|especial/i.test(e.tipo || '') || e.itens.length > 0 || /delibera/i.test(e.tipo || ''); }

  function itemHtml(i) {
    return `<li class="item item--sem-quando"><div class="item__o"><div class="item__tit">${i.existe ? lProp(i.chave) : (i.url_senado ? `<a href="${esc(i.url_senado)}" target="_blank" rel="noopener">${esc(P.rotProp(i.chave))}</a>` : esc(P.rotProp(i.chave)))}${i.executivo ? ' <span class="tag tag--exec">Executivo</span>' : ''}${i.terminativo ? ' <span class="tag tag--congresso">Terminativo</span>' : ''}</div>
      <p class="item__txt">${esc(i.ementa || '')}</p>${i.relator ? `<p class="item__txt">Relator: ${i.relator_id ? lParl(i.relator_id, i.relator) : esc(i.relator)}${i.relatorio ? ' · ' + esc(i.relatorio) : ''}</p>` : (i.relatorio ? `<p class="item__txt">${esc(i.relatorio)}</p>` : '')}
      ${i.regime || i.apreciacao ? `<p class="item__txt">${esc(i.regime || i.apreciacao)}</p>` : ''}</div><span class="item__lado"><small>${esc(i.situacao && i.situacao.length < 60 ? i.situacao : '')}</small></span></li>`;
  }

  async function iniciar() {
    const el = document.getElementById('pauta');
    let d;
    try { d = await json('pauta.json'); } catch (e) { P.falha(el, e, 'a agenda'); return; }
    const dia = P.param('dia');
    const sem = P.param('semana', dia ? semanaDe(dia) : d.semana_atual);
    el.innerHTML = `<form class="filtros" id="f">
      <label class="campo"><span>Semana</span><select class="sel" name="semana">${d.semanas.map(s => { const fim = new Date(s + 'T12:00:00'); fim.setDate(fim.getDate() + 6); return `<option value="${s}">${data(s).slice(0, 5)} a ${data(fim.toISOString().slice(0, 10))}${s === d.semana_atual ? ' (esta semana)' : ''}</option>`; }).join('')}</select></label>
      <label class="campo"><span>Casa</span><select class="sel" name="casa"><option value="">Todas</option><option value="camara">Câmara</option><option value="senado">Senado</option><option value="congresso">Congresso</option></select></label>
      <label class="campo"><span>Dia</span><select class="sel" name="dia"><option value="">Todos</option></select></label>
      <label class="chk"><input type="checkbox" name="todos"> Incluir eventos sem deliberação</label>
      <label class="chk"><input type="checkbox" name="exec"> Só com proposição do Executivo</label></form>
      <div id="lista"></div>${fonte(d.fonte, 'agenda oficial de cada Casa; a pauta pode mudar até o início da sessão')}`;
    const f = document.getElementById('f');
    f.semana.value = d.semanas.includes(sem) ? sem : d.semana_atual;
    f.casa.value = P.param('casa', '');
    f.todos.checked = P.param('todos') === '1';
    f.exec.checked = P.param('exec') === '1';
    const desenha = (inicial) => {
      const s = f.semana.value;
      const fim = new Date(s + 'T12:00:00'); fim.setDate(fim.getDate() + 6);
      const ate = fim.toISOString().slice(0, 10);
      const daSemana = d.eventos.filter(e => e.data >= s && e.data <= ate);
      const dias = [...new Set(daSemana.map(e => e.data))].sort();
      const atualDia = inicial ? (P.param('dia') || '') : f.dia.value;
      f.dia.innerHTML = '<option value="">Todos</option>' + dias.map(x => `<option value="${x}">${diaSemana(x)}, ${data(x).slice(0, 5)}</option>`).join('');
      f.dia.value = dias.includes(atualDia) ? atualDia : '';
      P.params({ semana: s === d.semana_atual ? '' : s, casa: f.casa.value, dia: f.dia.value, todos: f.todos.checked, exec: f.exec.checked });
      const evs = daSemana.filter(e => (!f.casa.value || e.casa === f.casa.value) && (!f.dia.value || e.data === f.dia.value)
        && (f.todos.checked || deliberativo(e)) && (!f.exec.checked || e.itens.some(i => i.executivo)));
      const ocultos = daSemana.filter(e => (!f.casa.value || e.casa === f.casa.value) && (!f.dia.value || e.data === f.dia.value) && !deliberativo(e)).length;
      const lista = document.getElementById('lista');
      if (!evs.length) { lista.innerHTML = `<p class="vazio">Nenhum evento com estes filtros nesta semana.${!f.todos.checked && ocultos ? ` Há ${num(ocultos)} eventos sem deliberação: marque “Incluir eventos sem deliberação”.` : ''}</p>`; return; }
      const nExec = evs.reduce((a, e) => a + e.itens.filter(i => i.executivo).length, 0);
      lista.innerHTML = `<p class="contagem" style="margin:14px 0 0">${num(evs.length)} ${evs.length === 1 ? 'evento' : 'eventos'} · ${num(evs.reduce((a, e) => a + e.itens.length, 0))} itens de pauta · ${num(nExec)} do Executivo${!f.todos.checked && ocultos ? ` · ${num(ocultos)} eventos sem deliberação ocultos` : ''}</p>`
        + [...new Set(evs.map(e => e.data))].map(dd => `<section class="bloco"><div class="bloco__top"><h2>${esc(diaSemana(dd))}, ${data(dd)}</h2></div><ul class="itens">${evs.filter(e => e.data === dd).map(e => `
          <li class="item"><span class="item__quando">${esc(e.hora || '')}<br>${tagCasa(e.casa)}</span>
          <div class="item__o"><div class="item__tit">${esc(e.orgao_nome || e.orgao)}${e.plenario ? '' : ` <small>(${esc(e.orgao)})</small>`}</div><p class="item__txt">${esc(e.tipo || '')}${e.titulo ? ' · ' + esc(e.titulo) : ''}${e.local ? ' · ' + esc(e.local) : ''}</p>
          ${e.itens.length ? `<details${e.itens.some(i => i.executivo) || e.plenario ? ' open' : ''}><summary class="lnk" style="margin-top:6px">${num(e.itens.length)} ${e.itens.length === 1 ? 'item' : 'itens'} em pauta${e.itens.some(i => i.executivo) ? ', ' + e.itens.filter(i => i.executivo).length + ' do Executivo' : ''}</summary><ul class="itens" style="margin-top:8px">${e.itens.map(itemHtml).join('')}</ul></details>` : (e.plenario && e.pauta_confirmada === false ? '<p class="item__txt">Pauta ainda não publicada.</p>' : '')}</div>
          <span class="item__lado">${esc(e.situacao || '')}${e.url ? `<br><a href="${esc(e.url)}" target="_blank" rel="noopener">oficial</a>` : ''}</span></li>`).join('')}</ul></section>`).join('');
    };
    f.onchange = () => desenha(false);
    desenha(true);
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
