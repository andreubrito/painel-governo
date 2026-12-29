/* Pauta da semana: a semana em colunas (o que estava na pauta e o que foi aprovado), as proposições do Executivo com o que
   aconteceu em cada uma, e os dias, com o Plenário antes das comissões. O que aconteceu com cada item vem do recorte
   (regra em recortes/leitura.py). Evento cancelado ou adiado sai da lista do dia e fica recolhido logo abaixo dela. */
(function () {
  'use strict';
  const { esc, json, num, data, diaSemana, lProp, tagCasa, lParl, fonte, tabela } = P;
  const { fx, q, tq, abre, csv, leg2 } = Q;

  const semanaDe = d => { const x = new Date(d + 'T12:00:00'); x.setDate(x.getDate() - ((x.getDay() + 6) % 7)); return x.toISOString().slice(0, 10); };
  const mais = (d, n) => { const x = new Date(d + 'T12:00:00'); x.setDate(x.getDate() + n); return x.toISOString().slice(0, 10); };
  // sessão de Plenário ou reunião que delibera; "Sessão não deliberativa", solene e especial ficam fora, a não ser que tragam pauta
  const deliberativo = e => e.itens.length > 0 || (!/n[aã]o deliberativa|solene|especial/i.test(e.tipo || '') && (e.plenario || /delibera/i.test(e.tipo || '')));
  const fora = e => e.estado === 'cancelada' || e.estado === 'adiada';
  const pl = (n, um, varios) => `${num(n)} ${n === 1 ? um : varios}`;
  const enumera = l => l.length > 1 ? `${l.slice(0, -1).join(', ')} e ${l[l.length - 1]}` : l[0] || '';
  const dia = d => data(d).slice(0, 5);
  const cod = i => (i.desf || [])[0];
  // do que trata: o resumo ou, sem ele, a ementa oficial, com esse rótulo; no veto, o projeto vetado e o que ele faz
  let RES = {};
  const trata = i => RES[i.materia] ? `Veto ${/^veto total/i.test(i.ementa) ? 'total' : 'parcial'} ao ${lProp(i.materia)}. ${esc(RES[i.materia])}` : P.doQueTrata(RES, i.chave, i.ementa);
  const ORDEM = ['aprovado', 'veto', 'rejeitado', 'passo', 'adiado', undefined, 'nao'];   // o que foi decidido vem primeiro
  const NOME = { camara: 'Plenário da Câmara', senado: 'Plenário do Senado', congresso: 'Sessão do Congresso' };
  const orgao = e => e.plenario ? NOME[e.casa] : e.orgao_nome || e.orgao || 'Comissão';
  const link = i => i.existe ? lProp(i.chave) : i.url_senado ? `<a href="${esc(i.url_senado)}" target="_blank" rel="noopener">${esc(P.rotProp(i.chave))}</a>` : esc(P.rotProp(i.chave));
  const unicas = l => new Set(l.map(i => i.chave)).size;
  const oficial = u => u ? `<a href="${esc(u)}" target="_blank" rel="noopener" class="ext">página oficial</a>` : '';
  // o título da sessão costuma repetir o tipo ("Sessão Deliberativa Extraordinária"): fica o mais completo dos dois
  function oque(e) {
    const tipo = String(e.tipo || ''), t = String(e.titulo || '').trim().replace(/SESSÃO/g, 'sessão').replace(/\s*\(AM n[^)]*\)/, '').replace(/\.$/, '');
    return !t || /^Discussão e votação de propostas legislativas$/i.test(t) ? tipo : P.semAcento(t).startsWith(P.semAcento(tipo)) ? t : [tipo, t].filter(Boolean).join('. ');
  }

  // ---------- uma proposição na pauta de um evento ----------
  function itemHtml(i) {
    const regime = /^urg[êe]ncia/i.test(i.regime || '') ? i.regime : '';   // "Prioridade", "Ordinário" e "Matéria sobre a Mesa" não ajudam a decidir
    const linha = [i.executivo ? '<b>Do Executivo</b>' : '', i.relator ? `Relatoria: ${i.relator_id ? lParl(i.relator_id, Q.comPart(i.relator)) : esc(Q.comPart(i.relator))}` : '', i.relatorio ? esc(i.relatorio) : '',
      regime ? P.termoDoRotulo(regime.replace(/\s*\(Art\..*$/, '')) : '', i.terminativo ? P.termo('terminativo', 'Terminativo') : '', i.extrapauta ? 'Extrapauta' : ''].filter(Boolean);
    return `<li class="pau"><div class="pau__o"><span class="pau__p">${link(i)}</span> ${i.apelido ? `<b>${esc(i.apelido)}.</b> ` : ''}${trata(i)}${linha.length ? `<span class="sub">${linha.join(' · ')}</span>` : ''}</div>${i.desf ? `<span class="pau__d${cod(i) === 'aprovado' ? ' ok' : ''}">${esc(i.desf[1])}</span>` : ''}</li>`;
  }
  // o que foi decidido vem primeiro; o que não chegou a ser votado fica a um toque
  function itens(e, cheio) {
    const dec = e.itens.filter(i => i.desf && cod(i) !== 'nao'), nao = e.itens.filter(i => cod(i) === 'nao'), sem = e.itens.filter(i => !i.desf);
    const ex = l => [...l.filter(i => i.executivo), ...l.filter(i => !i.executivo)], estreita = matchMedia('(max-width:860px)').matches;
    const lista = l => `<ul class="itens itens--pau">${l.map(itemHtml).join('')}</ul>`;
    const vis = [...ex(dec.filter(i => cod(i) === 'aprovado')), ...ex(dec.filter(i => cod(i) !== 'aprovado')), ...ex(sem)], k = !cheio ? 0 : estreita ? 3 : 5;
    const aberto = vis.slice(0, k), resto = vis.slice(k);
    return (aberto.length ? lista(aberto) : '')
      + (resto.length ? `<details class="mais"><summary>${k ? `Mais ${pl(resto.length, 'proposição', 'proposições')}` : `Ver ${resto.length === 1 ? 'a proposição' : `as ${num(resto.length)} proposições`}`}${nao.length && !k ? ' com resultado' : ''}</summary>${lista(resto)}</details>` : '')
      + (nao.length ? `<details class="mais"><summary>${pl(nao.length, 'proposição não votada', 'proposições não votadas')}</summary>${lista(ex(nao))}</details>` : '');
  }
  function conta(e) {
    const n = e.itens.length; if (!n) return '';
    const ap = e.itens.filter(i => cod(i) === 'aprovado').length, ve = e.itens.filter(i => cod(i) === 'veto').length, ur = e.itens.filter(i => (i.desf || [])[1] === 'Urgência aprovada').length, ad = e.itens.filter(i => cod(i) === 'adiado').length, tem = e.itens.some(i => i.desf);
    return [pl(n, 'proposição na pauta', 'proposições na pauta'), ap ? `<b>${pl(ap, e.plenario ? 'aprovada' : 'com parecer aprovado', e.plenario ? 'aprovadas' : 'com parecer aprovado')}</b>` : '', ve ? pl(ve, 'veto votado', 'vetos votados') : '', ur ? pl(ur, 'urgência aprovada', 'urgências aprovadas') : '',
      ad ? pl(ad, 'retirada, adiada ou com vista', 'retiradas, adiadas ou com vista') : '', tem && !ap && !ve && !ur && !ad ? 'nenhuma votada' : ''].filter(Boolean).join(' · ');
  }
  function eventoHtml(e) {
    const exec = e.itens.filter(i => i.executivo), c = conta(e);
    return `<li class="item${e.plenario ? ' item--plen' : ''}"><span class="item__quando">${esc(P.hora(e.hora))}<br>${tagCasa(e.casa)}</span>
      <div class="item__o"><div class="item__tit">${esc(orgao(e))}${e.plenario || !e.orgao || e.orgao === e.orgao_nome ? '' : ` <small>(${esc(e.orgao)})</small>`}</div>
      <p class="item__txt">${[esc(oque(e)), !e.plenario && e.local ? esc(e.local) : ''].filter(Boolean).join(' · ')}</p>
      ${c ? `<p class="item__txt pau__c">${c}</p>` : e.plenario && !fora(e) && /delibera/i.test(e.tipo || '') && !/n[aã]o delibera/i.test(e.tipo || '') ? '<p class="item__txt">Pauta ainda não publicada.</p>' : ''}
      ${exec.length && !e.plenario ? `<p class="item__txt">Do Executivo: ${enumera(exec.slice(0, 8).map(i => `<span class="nw">${link(i)}</span>${i.desf ? ` (${esc(P.semAcento(i.desf[1]).slice(0, 1) + i.desf[1].slice(1))})` : ''}`))}${exec.length > 8 ? ` e mais ${num(exec.length - 8)}` : ''}</p>` : ''}
      ${itens(e, e.plenario && !fora(e))}</div>
      <span class="item__lado">${[esc(e.situacao || ''), oficial(e.url)].filter(Boolean).join('<br>')}</span></li>`;
  }
  // os cancelados e adiados de um dia, recolhidos; as sessões de Plenário e as reuniões com pauta são ditas pelo nome
  function foraDoDia(evs, aberto) {
    if (!evs.length) return '';
    const canc = evs.filter(e => e.estado === 'cancelada').length, adi = evs.length - canc;
    const quantos = [canc ? pl(canc, 'cancelado', 'cancelados') : '', adi ? pl(adi, 'adiado', 'adiados') : ''].filter(Boolean).join(' e ');
    const nomes = evs.filter(e => e.plenario || e.itens.length).slice(0, 3).map(e => `${e.plenario ? NOME[e.casa] : e.orgao || orgao(e)}${e.itens.length ? `, ${pl(e.itens.length, 'proposição', 'proposições')}` : ''}`);
    return `<details class="mais mais--bloco"${aberto ? ' open' : ''}><summary>${quantos} neste dia${nomes.length ? ': ' + esc(nomes.join('; ')) + (evs.length > nomes.length ? ` e ${evs.length - nomes.length === 1 ? 'outro' : 'outros ' + num(evs.length - nomes.length)}` : '') : ''}</summary><ul class="itens itens--recuo">${evs.map(eventoHtml).join('')}</ul></details>`;
  }

  // ---------- a semana em colunas: cada coluna é o atalho para o dia ----------
  function semana(s, dias, mantidos, hoje) {
    const todos = [...new Set([0, 1, 2, 3, 4].map(n => mais(s, n)).concat(dias))].sort();
    const v = todos.map(d => { const l = mantidos.filter(e => e.data === d), it = l.flatMap(e => e.itens); return { d, ev: l.length, t: unicas(it), ap: unicas(it.filter(i => cod(i) === 'aprovado')) }; });
    // semana só de solenidades e audiências: sem proposição na pauta, a coluna conta os eventos
    const soEv = !v.some(x => x.t), tem = v.some(x => x.ap), rot = d => `${d === hoje ? 'hoje' : diaSemana(d).slice(0, 3)}, ${dia(d)}`;
    return Q.toque(v.map(x => dias.includes(x.d) ? { a: `href="#dia-${x.d}"`, t: soEv ? x.ev : x.t, p: x.ap, rot: rot(x.d), sub: x.ev ? pl(x.ev, 'evento', 'eventos') : 'nenhum mantido',
      dica: `${P.maiuscula(diaSemana(x.d))}, ${dia(x.d)}: ${pl(x.ev, 'evento', 'eventos')}, ${pl(x.t, 'proposição na pauta', 'proposições na pauta')}${tem ? `, ${pl(x.ap, 'aprovada', 'aprovadas')}` : ''}` } : { rot: rot(x.d), sub: soEv ? 'nada marcado' : 'sem votação' }), 'Dias desta semana')
      + leg2(tem ? [['l', 'Na pauta'], ['', 'Aprovadas, no Plenário ou em comissão']] : [['l', soEv ? 'Eventos do dia' : 'Proposições na pauta']]);
  }
  function porCasa(evs) {
    const casas = ['camara', 'senado', 'congresso'].filter(c => evs.some(e => e.casa === c));
    const lin = (rot, f) => [rot, ...casas.map(c => num(f(evs.filter(e => e.casa === c))))];
    const it = l => l.filter(e => !fora(e)).flatMap(e => e.itens), temItem = it(evs).length > 0;
    return tq([[''], ...casas.map(c => [{ camara: 'Câmara', senado: 'Senado', congresso: 'Congresso' }[c], 1])], [
      lin('Sessões e reuniões', l => l.filter(e => !fora(e)).length), lin('Canceladas ou adiadas', l => l.filter(fora).length),
      ...(temItem ? [lin('Proposições na pauta', l => unicas(it(l))), lin('Do Executivo', l => unicas(it(l).filter(i => i.executivo))), lin('Aprovadas, no Plenário ou em comissão', l => unicas(it(l).filter(i => cod(i) === 'aprovado')))] : [])]);
  }

  // ---------- as do Executivo: uma linha por proposição, com os lugares, os dias e o último desfecho ----------
  function doExecutivo(mantidos) {
    const m = new Map();
    mantidos.forEach(e => e.itens.filter(i => i.executivo).forEach(i => { const x = m.get(i.chave) || { chave: i.chave, i, ev: [] }; x.ev.push([e, i]); m.set(i.chave, x); }));
    return [...m.values()].map(x => {
      const on = new Map();
      x.ev.forEach(([e]) => { const k = e.plenario ? NOME[e.casa] : `${e.orgao || orgao(e)}, ${{ camara: 'Câmara', senado: 'Senado', congresso: 'Congresso' }[e.casa]}`; on.set(k, [...new Set([...(on.get(k) || []), e.data])]); });
      const ult = [...x.ev].reverse().find(([, i]) => i.desf && cod(i) !== 'nao') || [...x.ev].reverse().find(([, i]) => i.desf);
      return { chave: x.chave, i: x.i, ementa: x.i.ementa, apelido: x.i.apelido, onde: [...on].map(([k, d]) => `${k} (${enumera(d.map(dia))})`).join('; '), primeira: x.ev[0][0].data, desf: ult && ult[1].desf, em: ult && ult[0].data };
    }).sort((a, b) => ORDEM.indexOf(cod(a)) - ORDEM.indexOf(cod(b)) || a.primeira.localeCompare(b.primeira));
  }
  const res = x => x.desf ? `<span class="${x.desf[0] === 'aprovado' ? 'dest' : 'sec'}">${esc(x.desf[1])}</span> <small class="nw">em ${dia(x.em)}</small>` : '<span class="sec">sem registro</span>';

  async function iniciar() {
    const el = document.getElementById('pauta');
    let d;
    try { [d, RES] = await Promise.all([json('pauta.json'), P.resumosDe('pauta'), P.glossario()]); } catch (e) { P.falha(el, e, 'a agenda'); return; }
    const hoje = P.hojeISO();
    if (d.semanas.includes(semanaDe(hoje))) d.semana_atual = semanaDe(hoje);      // na madrugada de segunda, o recorte ainda é o de domingo
    const sem = P.param('semana', P.param('dia') ? semanaDe(P.param('dia')) : d.semana_atual);
    el.innerHTML = `<form class="filtros" id="f">
      <label class="campo"><span>Semana</span><select class="sel" name="semana" data-fixo>${d.semanas.map(s => `<option value="${s}">${dia(s)} a ${dia(mais(s, 6))}${s === d.semana_atual ? ', esta semana' : ''}</option>`).join('')}</select></label>
      <label class="campo"><span>Casa</span><select class="sel" name="casa"><option value="">Todas</option><option value="camara">Câmara</option><option value="senado">Senado</option><option value="congresso">Congresso</option></select></label>
      <label class="campo"><span>Dia</span><select class="sel" name="dia"><option value="">Todos</option></select></label>
      <label class="campo"><span>Tema</span><select class="sel sel--curta" name="tema">${Q.opTemas(d.temas)}</select></label>
      <label class="chk"><input type="checkbox" name="exec"> Só do Executivo</label>
      <label class="chk"><input type="checkbox" name="todos"> Com audiências e solenidades</label>
      <label class="chk"><input type="checkbox" name="fora"> Abrir cancelados</label></form>
      <div id="lista"></div>${fonte(d.fonte, 'agenda oficial de cada Casa; a pauta pode mudar até o início da sessão. A agenda das comissões do Senado não informa o que foi decidido')}`;
    const f = document.getElementById('f'), lista = document.getElementById('lista');
    f.semana.value = d.semanas.includes(sem) ? sem : d.semana_atual;
    f.casa.value = P.param('casa', ''); f.tema.value = P.param('tema', '');
    ['todos', 'exec', 'fora'].forEach(k => { f[k].checked = P.param(k) === '1'; });
    const conta = P.filtros(f);
    const navega = s => { const i = d.semanas.indexOf(s), a = d.semanas[i - 1], b = d.semanas[i + 1]; return `<div class="sv-nav">${a ? `<a class="bt" href="?semana=${a}" data-sem="${a}">← Semana anterior</a>` : ''}${b ? `<a class="bt" href="?semana=${b}" data-sem="${b}">Semana seguinte →</a>` : ''}</div>`; };
    lista.addEventListener('click', ev => { const a = ev.target.closest('[data-sem]'); if (!a) return; ev.preventDefault(); f.semana.value = a.dataset.sem; f.dia.value = ''; desenha(false); });
    const desenha = inicial => {
      const s = f.semana.value, ate = mais(s, 6), daSemana = d.eventos.filter(e => e.data >= s && e.data <= ate);
      const dias = [...new Set(daSemana.map(e => e.data))].sort(), atualDia = inicial ? P.param('dia') || '' : f.dia.value;
      f.dia.innerHTML = '<option value="">Todos</option>' + dias.map(x => `<option value="${x}">${diaSemana(x)}, ${dia(x)}</option>`).join('');
      f.dia.value = dias.includes(atualDia) ? atualDia : '';
      P.params({ semana: s === d.semana_atual ? '' : s, casa: f.casa.value, dia: f.dia.value, tema: f.tema.value, todos: f.todos.checked, exec: f.exec.checked, fora: f.fora.checked });
      conta();
      // com um tema, ficam as sessões e reuniões que têm alguma proposição dele, e só essas proposições
      const tema = f.tema.value, doTema = tema ? daSemana.map(e => ({ ...e, itens: e.itens.filter(i => Q.noTema(i, tema)) })).filter(e => e.itens.length) : daSemana, nomeTema = tema && f.tema.selectedOptions[0].textContent;
      const noFiltro = doTema.filter(e => (!f.casa.value || e.casa === f.casa.value) && (!f.dia.value || e.data === f.dia.value));
      const evs = noFiltro.filter(e => (f.todos.checked || deliberativo(e)) && (!f.exec.checked || e.itens.some(i => i.executivo)));
      const ocultos = noFiltro.filter(e => !deliberativo(e)).length;
      if (!evs.length) {
        // semana sem sessão: a frase diz se é recesso e o que vem depois
        const filtrou = f.casa.value || f.dia.value || tema || f.exec.checked, rec = !filtrou && (d.recesso || []).find(([a, b]) => ate >= a && s < b), prox = !filtrou && d.eventos.find(e => e.data > ate && !fora(e));
        lista.innerHTML = `<p class="vazio">${filtrou ? 'Nenhum evento com estes filtros' : f.todos.checked ? 'Nenhum evento' : 'Nenhuma sessão ou reunião de votação'} na semana de ${dia(s)} a ${data(ate)}.${!f.todos.checked && ocultos ? ` Há ${pl(ocultos, 'evento sem deliberação (audiência, seminário ou solenidade)', 'eventos sem deliberação (audiências, seminários e solenidades)')}: marque “Com audiências e solenidades”.` : ''}${rec ? ` O Congresso está em ${P.termo('recesso', 'recesso')} de ${data(rec[0])} a ${data(rec[1])}, e o Plenário só se reúne com ${P.termo('convocacao-extraordinaria', 'convocação extraordinária')}.` : ''}${prox ? ` O próximo evento marcado é ${diaSemana(prox.data)}, ${data(prox.data)}${prox.hora ? `, às ${esc(P.hora(prox.hora))}` : ''}: <a href="/congresso/pauta?semana=${semanaDe(prox.data)}${deliberativo(prox) ? '' : '&todos=1'}">${esc(prox.titulo || prox.tipo || 'evento')}</a>.` : ''}</p>${navega(s)}`;
        return;
      }
      const mantidos = evs.filter(e => !fora(e)), diasVis = [...new Set(evs.map(e => e.data))], ex = doExecutivo(mantidos);
      const linhas = evs.flatMap(e => (e.itens.length ? e.itens : [{}]).map(i => ({ e, i })));
      const doDia = dd => {
        const l = evs.filter(e => e.data === dd), ficam = l.filter(e => !fora(e)), plen = ficam.filter(e => e.plenario), com = ficam.filter(e => !e.plenario);
        const n = unicas(ficam.flatMap(e => e.itens));
        return `<section class="bloco" id="dia-${dd}"><div class="bloco__top"><h2>${esc(P.maiuscula(diaSemana(dd)))}, ${data(dd)}</h2><p class="bloco__sub">${ficam.length ? `${pl(ficam.length, 'evento', 'eventos')}${n ? `, ${pl(n, 'proposição na pauta', 'proposições na pauta')}` : ''}` : ''}</p></div>${ficam.length
          ? (plen.length ? `<ul class="itens">${plen.map(eventoHtml).join('')}</ul>` : '') + (com.length ? `${plen.length ? '<h3 class="tit3">Comissões</h3>' : ''}<ul class="itens">${com.map(eventoHtml).join('')}</ul>` : '')
          : '<p class="vazio">Nenhum evento mantido neste dia com estes filtros.</p>'}${foraDoDia(l.filter(fora), f.fora.checked)}</section>`;
      };
      lista.innerHTML = `<div class="fch">${fx(
        q('g', `De ${dia(s)} a ${dia(ate)}, dia a dia`, `${mantidos.some(e => e.itens.length) ? `Proposições${tema ? ` do tema ${esc(nomeTema)}` : ''} na pauta de cada dia` : 'Eventos de cada dia, nenhum com proposição na pauta'}. A coluna leva ao dia.`, semana(s, diasVis, mantidos, hoje) + navega(s)),
        q('p', 'Em cada Casa', !f.todos.checked && ocultos ? `Sem contar ${pl(ocultos, 'audiência, seminário ou solenidade', 'audiências, seminários e solenidades')}.` : '', porCasa(evs) + `<div class="acoes">${csv('pauta', [['Data', l => l.e.data], ['Hora', l => l.e.hora], ['Casa', l => l.e.casa], ['Órgão', l => orgao(l.e)], ['Tipo', l => oque(l.e)], ['Situação', l => l.e.situacao], ['Proposição', l => l.i.chave && P.rotProp(l.i.chave)], ['Ementa', l => l.i.ementa], ['Do Executivo', l => l.i.chave ? (l.i.executivo ? 'Sim' : 'Não') : ''], ['Relator', l => l.i.relator], ['O que aconteceu', l => (l.i.desf || [])[1]]], linhas)}</div>`))}
        ${ex.length ? fx(q('i', 'Do Executivo na pauta', `${pl(ex.length, 'proposição enviada pelo Executivo', 'proposições enviadas pelo Executivo')} nesta semana, com o último resultado registrado.`, `<div id="tExec"></div><div class="acoes">${csv('pauta_executivo', [['Proposição', x => P.rotProp(x.chave)], ['Ementa', x => x.ementa], ['Onde e quando', x => x.onde], ['O que aconteceu', x => (x.desf || [])[1]], ['Data', x => x.em]], ex)}</div>`)) : ''}</div>`
        + diasVis.map(doDia).join('');
      if (ex.length) tabela('#tExec', {
        linhas: ex, limite: 8, semCsv: true, contagem: () => '',
        celular: x => `<div class="blk__l1"><span>${link(x.i)}</span></div>${x.apelido ? `<div class="blk__tit">${esc(x.apelido)}</div>` : ''}<div class="blk__txt blk__txt--sec">${trata(x.i)}</div><div class="blk__txt">${res(x)}</div><div class="sub">${esc(x.onde)}</div>`,
        colunas: [{ id: 'chave', rot: 'Proposição', cls: 'nw', semOrdem: true, html: x => link(x.i) }, { id: 'ementa', rot: 'Do que trata', cls: 'larga', semOrdem: true, html: x => `${x.apelido ? `<b>${esc(x.apelido)}</b>` : ''}<span class="sub">${trata(x.i)}</span>` },
          { id: 'onde', rot: 'Onde e quando', semOrdem: true, html: x => esc(x.onde) }, { id: 'desf', rot: 'O que aconteceu', semOrdem: true, html: res }],
      });
    };
    f.onchange = () => desenha(false);
    desenha(true);
    P.irParaAncora();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
