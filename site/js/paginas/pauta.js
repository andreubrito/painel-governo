/* Pauta da semana: filtros por semana, Casa, dia, só deliberativas e só Executivo.
   Evento cancelado ou adiado sai da lista do dia e fica recolhido logo abaixo dela, com o estado dito por extenso
   (o estado vem do recorte: regra em recortes/leitura.py). */
(function () {
  'use strict';
  const { esc, json, num, data, diaSemana, lProp, tagCasa, lParl, fonte } = P;

  function semanaDe(d) { const x = new Date(d + 'T12:00:00'); x.setDate(x.getDate() - ((x.getDay() + 6) % 7)); return x.toISOString().slice(0, 10); }
  // sessão de Plenário ou reunião que delibera; "Sessão não deliberativa", solene e especial ficam fora, a não ser que tragam pauta
  function deliberativo(e) { return e.itens.length > 0 || (!/n[aã]o deliberativa|solene|especial/i.test(e.tipo || '') && (e.plenario || /delibera/i.test(e.tipo || ''))); }
  const fora = e => e.estado === 'cancelada' || e.estado === 'adiada';
  const pl = (n, um, varios) => `${num(n)} ${n === 1 ? um : varios}`;
  // o Senado manda "Pauta" como tipo de item e "-" como apreciação quando não há o que dizer: não vão para a tela
  const situacaoItem = i => i.situacao && i.situacao.length < 60 && !/^pauta$/i.test(i.situacao.trim()) ? i.situacao : '';
  const regimeItem = i => [i.regime, i.apreciacao].find(t => t && t.trim() !== '-') || '';

  function itemHtml(i) {
    return `<li class="item item--sem-quando"><div class="item__o"><div class="item__tit">${i.existe ? lProp(i.chave) : (i.url_senado ? `<a href="${esc(i.url_senado)}" target="_blank" rel="noopener">${esc(P.rotProp(i.chave))}</a>` : esc(P.rotProp(i.chave)))}${i.executivo ? ' <span class="tag tag--exec">Executivo</span>' : ''}${i.terminativo ? ' ' + P.termo('terminativo', 'Terminativo').replace('class="termo"', 'class="termo tag tag--congresso"') : ''}</div>
      <p class="item__txt">${esc(i.ementa || '')}</p>${i.relator ? `<p class="item__txt">Relator: ${i.relator_id ? lParl(i.relator_id, i.relator) : esc(i.relator)}${i.relatorio ? ' · ' + esc(i.relatorio) : ''}</p>` : (i.relatorio ? `<p class="item__txt">${esc(i.relatorio)}</p>` : '')}
      ${regimeItem(i) ? `<p class="item__txt">${P.termoDoRotulo(regimeItem(i))}</p>` : ''}</div><span class="item__lado"><small>${esc(situacaoItem(i))}</small></span></li>`;
  }
  function eventoHtml(e) {
    const exec = e.itens.filter(i => i.executivo).length;
    const pautaDoEvento = e.itens.length
      ? `<details class="mais"${!fora(e) && (exec || e.plenario) ? ' open' : ''}><summary>${pl(e.itens.length, 'item em pauta', 'itens em pauta')}${exec ? ', ' + num(exec) + ' do Executivo' : ''}</summary><ul class="itens itens--dentro">${e.itens.map(itemHtml).join('')}</ul></details>`
      : (e.plenario && e.pauta_confirmada === false && !fora(e) ? '<p class="item__txt">Pauta ainda não publicada.</p>' : '');
    const estado = e.estado && e.estado !== 'marcada' ? `<b>${esc(e.situacao || '')}</b>` : esc(e.situacao || '');
    return `<li class="item"><span class="item__quando">${esc(e.hora || '')}<br>${tagCasa(e.casa)}</span>
      <div class="item__o"><div class="item__tit">${esc(e.orgao_nome || e.orgao)}${e.plenario ? '' : ` <small>(${esc(e.orgao)})</small>`}</div><p class="item__txt">${esc(e.tipo || '')}${e.titulo ? ' · ' + esc(e.titulo) : ''}${e.local ? ' · ' + esc(e.local) : ''}</p>
      ${pautaDoEvento}</div>
      <span class="item__lado">${estado}${e.url ? `<br><a href="${esc(e.url)}" target="_blank" rel="noopener">oficial</a>` : ''}</span></li>`;
  }
  // os cancelados e adiados de um dia, recolhidos; as sessões de Plenário e as reuniões com pauta são ditas pelo nome
  function foraDoDia(evs, aberto) {
    if (!evs.length) return '';
    const canc = evs.filter(e => e.estado === 'cancelada').length, adi = evs.length - canc;
    const conta = [canc ? pl(canc, 'cancelado', 'cancelados') : '', adi ? pl(adi, 'adiado', 'adiados') : ''].filter(Boolean).join(' e ');
    const nomes = evs.filter(e => e.plenario || e.itens.length).slice(0, 3).map(e => `${e.plenario ? `${e.tipo || 'Sessão'} do ${e.orgao_nome}` : `${e.tipo || 'Reunião'} (${e.orgao})`}${e.itens.length ? `, ${pl(e.itens.length, 'item', 'itens')}` : ''}`);
    return `<details class="mais mais--bloco"${aberto ? ' open' : ''}><summary>${conta} neste dia${nomes.length ? ': ' + esc(nomes.join('; ')) + (evs.length > nomes.length ? ` e ${evs.length - nomes.length === 1 ? 'outro' : 'outros ' + num(evs.length - nomes.length)}` : '') : ''}</summary><ul class="itens itens--recuo">${evs.map(eventoHtml).join('')}</ul></details>`;
  }

  async function iniciar() {
    const el = document.getElementById('pauta');
    let d;
    try { [d] = await Promise.all([json('pauta.json'), P.glossario()]); } catch (e) { P.falha(el, e, 'a agenda'); return; }
    const dia = P.param('dia');
    const sem = P.param('semana', dia ? semanaDe(dia) : d.semana_atual);
    el.innerHTML = `<form class="filtros" id="f">
      <label class="campo"><span>Semana</span><select class="sel" name="semana">${d.semanas.map(s => { const fim = new Date(s + 'T12:00:00'); fim.setDate(fim.getDate() + 6); return `<option value="${s}">${data(s).slice(0, 5)} a ${data(fim.toISOString().slice(0, 10))}${s === d.semana_atual ? ' (esta semana)' : ''}</option>`; }).join('')}</select></label>
      <label class="campo"><span>Casa</span><select class="sel" name="casa"><option value="">Todas</option><option value="camara">Câmara</option><option value="senado">Senado</option><option value="congresso">Congresso</option></select></label>
      <label class="campo"><span>Dia</span><select class="sel" name="dia"><option value="">Todos</option></select></label>
      <label class="chk"><input type="checkbox" name="todos"> Incluir eventos sem deliberação</label>
      <label class="chk"><input type="checkbox" name="exec"> Só com proposição do Executivo</label>
      <label class="chk"><input type="checkbox" name="fora"> Abrir cancelados e adiados</label></form>
      <div id="lista"></div>${fonte(d.fonte, 'agenda oficial de cada Casa; a pauta pode mudar até o início da sessão')}`;
    const f = document.getElementById('f');
    f.semana.value = d.semanas.includes(sem) ? sem : d.semana_atual;
    f.casa.value = P.param('casa', '');
    f.todos.checked = P.param('todos') === '1';
    f.exec.checked = P.param('exec') === '1';
    f.fora.checked = P.param('fora') === '1';
    const desenha = (inicial) => {
      const s = f.semana.value;
      const fim = new Date(s + 'T12:00:00'); fim.setDate(fim.getDate() + 6);
      const ate = fim.toISOString().slice(0, 10);
      const daSemana = d.eventos.filter(e => e.data >= s && e.data <= ate);
      const dias = [...new Set(daSemana.map(e => e.data))].sort();
      const atualDia = inicial ? (P.param('dia') || '') : f.dia.value;
      f.dia.innerHTML = '<option value="">Todos</option>' + dias.map(x => `<option value="${x}">${diaSemana(x)}, ${data(x).slice(0, 5)}</option>`).join('');
      f.dia.value = dias.includes(atualDia) ? atualDia : '';
      P.params({ semana: s === d.semana_atual ? '' : s, casa: f.casa.value, dia: f.dia.value, todos: f.todos.checked, exec: f.exec.checked, fora: f.fora.checked });
      const evs = daSemana.filter(e => (!f.casa.value || e.casa === f.casa.value) && (!f.dia.value || e.data === f.dia.value)
        && (f.todos.checked || deliberativo(e)) && (!f.exec.checked || e.itens.some(i => i.executivo)));
      const ocultos = daSemana.filter(e => (!f.casa.value || e.casa === f.casa.value) && (!f.dia.value || e.data === f.dia.value) && !deliberativo(e)).length;
      const lista = document.getElementById('lista');
      if (!evs.length) { lista.innerHTML = `<p class="vazio">Nenhum evento com estes filtros nesta semana.${!f.todos.checked && ocultos ? ` Há ${num(ocultos)} eventos sem deliberação: marque “Incluir eventos sem deliberação”.` : ''}</p>`; return; }
      const mantidos = evs.filter(e => !fora(e)), nFora = evs.length - mantidos.length;
      // atalhos para os dias da semana: a página passa de dez telas no celular
      const diasVis = [...new Set(evs.map(e => e.data))], hoje = P.hojeISO();
      const atalhos = diasVis.length < 2 ? '' : `<nav class="atalhos" aria-label="Dias desta semana" style="margin:12px 0 0"><span class="atalhos__rot">Ir para</span>${diasVis.map(dd => {
        const n = mantidos.filter(e => e.data === dd).length;
        return `<span><a href="#dia-${dd}">${dd === hoje ? 'hoje, ' : ''}${esc(diaSemana(dd))}, ${data(dd).slice(0, 5)}</a> <small>${n ? pl(n, 'evento', 'eventos') : 'nenhum mantido'}</small></span>`;
      }).join('')}</nav>`;
      const nExec = mantidos.reduce((a, e) => a + e.itens.filter(i => i.executivo).length, 0);
      lista.innerHTML = `<p class="contagem" style="margin:14px 0 0">${pl(mantidos.length, 'evento mantido', 'eventos mantidos')} · ${pl(mantidos.reduce((a, e) => a + e.itens.length, 0), 'item de pauta', 'itens de pauta')} · ${num(nExec)} do Executivo${nFora ? ` · ${pl(nFora, 'cancelado ou adiado', 'cancelados ou adiados')}` : ''}${!f.todos.checked && ocultos ? ` · ${pl(ocultos, 'evento sem deliberação oculto', 'eventos sem deliberação ocultos')}` : ''}</p>`
        + atalhos + diasVis.map(dd => {
          const doDia = evs.filter(e => e.data === dd), ficam = doDia.filter(e => !fora(e));
          return `<section class="bloco" id="dia-${dd}"><div class="bloco__top"><h2>${esc(P.maiuscula(diaSemana(dd)))}, ${data(dd)}</h2></div>${ficam.length ? `<ul class="itens">${ficam.map(eventoHtml).join('')}</ul>` : '<p class="vazio">Nenhum evento mantido neste dia com estes filtros.</p>'}${foraDoDia(doDia.filter(fora), f.fora.checked)}</section>`;
        }).join('');
    };
    f.onchange = () => desenha(false);
    desenha(true);
    P.irParaAncora();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
