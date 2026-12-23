/* Capa: a busca, o que pede atenção hoje e as três áreas do painel, do mesmo tamanho, cada uma com a sua figura; a lista de quem usa e os estados.
   Os números vêm de capa.json e de hoje.json. As frases são montadas aqui, por regra fixa; nenhum texto é gerado por IA. */
(function () {
  'use strict';
  const { esc, json, num, reais, data, diaSemana, lProp, lMun } = P;
  const el = id => document.getElementById(id);
  const R = v => reais(v, true);
  const EXTENSO = ['', 'uma', 'duas', 'três', 'quatro', 'cinco', 'seis', 'sete', 'oito', 'nove'];
  const quantas = (n, um, varias) => `${EXTENSO[n] || num(n)} ${n === 1 ? um : varias}`;
  const corta = (t, n) => { t = String(t || '').trim(); return t.length <= n ? t : t.slice(0, n).replace(/\s+\S*$/, '').replace(/[,;:.]$/, '') + '…'; };
  const minuscula = t => /^[A-ZÀ-Ý][a-zà-ÿ]/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t;
  const noDia = (d, hoje) => d === hoje ? 'hoje' : `${/sábado|domingo/.test(diaSemana(d)) ? 'no' : 'na'} ${diaSemana(d)}`;
  const quandoVence = (p, hoje) => p.dias === 0 ? 'hoje' : p.dias === 1 ? 'amanhã' : `${/sábado|domingo/.test(diaSemana(p.fim)) ? 'no' : 'na'} ${diaSemana(p.fim)}, ${data(p.fim).slice(0, 5)}`;
  const nomeDe = p => p.chave ? lProp(p.chave, p.identificacao || undefined) : esc(p.identificacao || 'Matéria');

  // ---------- as três figuras ----------
  function congresso(c) {
    if (!c) return semDado('Congresso');
    // cinco tons, na ordem do tamanho; do nono partido em diante, um tom só
    const tom = ls => { let k = 0; return ls.slice().sort((a, b) => b[1] - a[1]).map(([s, n]) => [n, 'z' + (k > 7 ? 4 : k++ % 4), `${s}: ${n}`]); };
    const cam = P.lajes(tom(c.camara), { linhas: 19 }), sen = P.lajes(tom(c.senado), { linhas: 3, y: 200 });
    const total = ls => ls.reduce((t, x) => t + x[1], 0);
    el('figCongresso').innerHTML = `<svg class="lajes" viewBox="0 0 270 230" role="img" aria-label="${total(c.camara)} deputados e ${total(c.senado)} senadores, um azulejo para cada um, agrupados por partido">${cam.svg}${sen.svg}</svg>`;
    el('numCongresso').innerHTML = `<b>${num(total(c.camara))} + ${num(total(c.senado))}</b>deputados e senadores em exercício, um azulejo para cada um, na ordem do tamanho das bancadas`;
  }
  function emendas(e) {
    if (!e || !e.serie.length) return semDado('Emendas');
    const u = e.serie[e.serie.length - 1];
    el('figEmendas').innerHTML = P.colunasAno(e.serie.map(([a, emp, pago]) => [a, emp, num(Math.round(emp / 1e9)), Math.min(pago, emp)]), `Emendas empenhadas por ano, em bilhões de reais: ${e.serie.map(x => `${x[0]}, ${num(Math.round(x[1] / 1e9))}`).join('; ')}`);
    el('numEmendas').innerHTML = `<b>${R(u[1])}</b>empenhados nas emendas de ${u[0]}. Nas colunas, em bilhões, a parte branca já foi paga`;
  }
  function cidades(c) {
    if (!c) return semDado('Cidades');
    const m = c.mapa, muns = Object.fromEntries(c.estados.map(x => [x[0], x]));
    if (m) {
      const cx = el('figCidades');
      cx.innerHTML = `<div class="tres__pais" style="--prop:${m.w}/${m.h}"><img src="/recortes/mapa/repasse.webp" alt=""><svg class="pais" viewBox="0 0 ${m.w} ${m.h}" role="group" aria-label="Mapa do Brasil: cada estado abre a sua página">${m.uf.map(([uf, d]) => `<a href="/estado?uf=${uf}" tabindex="-1" aria-label="${esc(P.UFS[uf])}"><path d="${d}"><title>${esc(P.UFS[uf])}: ${num((muns[uf] || [])[2])} ${(muns[uf] || [])[2] === 1 ? 'município' : 'municípios'}</title></path></a>`).join('')}</svg></div>`;
    }
    el('numCidades').innerHTML = `<b>${num(c.municipios)}</b>municípios${m && c.ano_repasse ? `, mais claros onde a União repassou mais por habitante em ${c.ano_repasse}` : ''}`;
    el('capaUfs').innerHTML = `<ul class="ufs">${c.estados.map(([uf, nome, n]) => `<li><a href="/estado?uf=${uf}">${P.bandeira(uf, 'band--fio')}<span><b>${esc(nome)}</b><small>${uf === 'DF' ? 'Brasília' : `${num(n)} municípios`}</small></span></a></li>`).join('')}</ul>`;
  }
  const semDado = area => { el('num' + area).innerHTML = 'Dados indisponíveis nesta atualização. Veja a <a href="/dados">saúde dos dados</a>.'; };

  // ---------- as novidades de cada área ----------
  function novidades(h) {
    const v = (h.votacoes || []).slice().sort((a, b) => /^aprovad|^rejeitad/i.test(b.desc || '') - /^aprovad|^rejeitad/i.test(a.desc || ''))[0];
    const CASA = { camara: 'na Câmara', senado: 'no Senado', congresso: 'no Congresso' };
    if (v && v.prop && v.res) el('novCongresso').innerHTML = `<b>${lProp(v.prop, v.rot)}</b>: ${esc(v.res.toLowerCase())} ${CASA[v.casa]} por ${num(v.s)} a ${num(v.n)}, ${noDia(v.data, h.hoje)}.`;
    else if ((h.mpvs_novas || []).length) el('novCongresso').innerHTML = `<b>${quantas(h.mpvs_novas.length, 'medida provisória editada', 'medidas provisórias editadas')}</b> desde ${data(h.desde).slice(0, 5)}: ${h.mpvs_novas.slice(0, 3).map(m => lProp(m.chave)).join(', ')}.`.replace(/<b>(.)/, (_, a) => '<b>' + a.toUpperCase());
    else if (h.recesso && h.hoje >= h.recesso.inicio && h.hoje < h.recesso.fim) el('novCongresso').innerHTML = `<b>Recesso parlamentar</b> até ${data(h.recesso.fim)}.`;
    else if (h.n_andamentos) el('novCongresso').innerHTML = `<b>${num(h.n_andamentos)} ${h.n_andamentos === 1 ? 'proposição do Executivo andou' : 'proposições do Executivo andaram'}</b> desde ${data(h.desde).slice(0, 5)}.`;
    const e = h.emendas;
    if (e && !e.sem_comparacao && (e.d_pago > 0 || e.d_empenhado > 0)) el('novEmendas').innerHTML = `<b>${[e.d_pago > 0 ? `${R(e.d_pago)} pagos` : '', e.d_empenhado > 0 ? `${R(e.d_empenhado)} empenhados` : ''].filter(Boolean).join(' e ')}</b> no arquivo mais novo, de ${data(e.data_arquivo).slice(0, 5)}.`;
    const m = h.municipios && h.municipios.empenhos;
    if (m && m.n && m.top.length) el('novCidades').innerHTML = `<b>${num(m.municipios)} cidades receberam empenho</b> de emenda entre ${data(m.de).slice(0, 5)} e ${data(m.ate).slice(0, 5)}. O maior valor foi para ${lMun(m.top[0][0], m.top[0][1])} (${m.top[0][2]}): ${R(m.top[0][3])}.`;
  }

  // ---------- hoje ----------
  function hoje(h) {
    const ab = h.prazos_7 || [], recesso = h.recesso && h.hoje >= h.recesso.inicio && h.hoje < h.recesso.fim;
    const urg = ab.filter(p => p.dias === ab[0].dias), mp = urg.filter(p => p.tipo === 'MP').length, sv = urg.length - mp;
    const linha = el('csHoje');
    if (urg.length) {
      const quais = [mp ? quantas(mp, 'medida provisória', 'medidas provisórias') : '', sv ? (sv === 1 ? 'um prazo de sanção ou veto' : `${EXTENSO[sv] === 'duas' ? 'dois' : EXTENSO[sv] || num(sv)} prazos de sanção ou veto`) : ''].filter(Boolean).join(' e ');
      linha.innerHTML = `<b>${urg.length === 1 ? 'Vence' : 'Vencem'} ${quandoVence(urg[0], h.hoje)}:</b> ${quais}. <a href="/congresso#vence">Ver ${urg.length === 1 ? 'qual' : 'quais'}</a>`;
    } else linha.innerHTML = recesso ? `<b>Recesso parlamentar</b> até ${data(h.recesso.fim)}. <a href="/congresso">Ver o dia</a>` : 'Nenhum prazo de medida provisória ou de sanção vence nos próximos sete dias.';
    const dia = new Date(h.hoje + 'T12:00:00').toLocaleDateString('pt-BR', { day: 'numeric', month: 'long' });
    el('tHoje').textContent = `Hoje, ${dia}`;
    const its = ab.map(p => [nomeDe(p), `${p.tipo === 'MP' ? 'perde a validade' : 'sanção ou veto até'} ${p.tipo === 'MP' ? quandoVence(p) : quandoVence(p).replace(/^n[ao] /, '')}. ${esc(p.apelido ? p.apelido : corta(p.ementa, 130))}`]);
    (h.pauta_hoje || []).filter(e => e.plenario).forEach(e => its.push([esc(e.hora || 'Hoje'), `${esc(e.tipo || 'Sessão')} no ${esc(e.orgao_nome || e.orgao)}${e.n_itens ? `, com ${num(e.n_itens)} ${e.n_itens === 1 ? 'item' : 'itens'} em pauta` : ''}. <a href="/congresso/pauta?dia=${h.hoje}">Ver a pauta</a>`]));
    (h.mpvs_novas || []).forEach(m => its.push([lProp(m.chave), `editada em ${data(m.data).slice(0, 5)}. ${esc(corta(m.ementa, 130))}`]));
    (h.andamentos || []).filter(a => a.nivel === 'alto' && !its.some(i => i[0].includes(a.chave))).forEach(a => its.push([lProp(a.chave), `${esc(minuscula(P.frase(a.rotulo)))} em ${data(a.data).slice(0, 5)}. ${esc(corta(a.ementa, 130))}`]));
    el('capaHoje').innerHTML = its.length ? `<ul class="dois">${its.slice(0, 6).map(([a, b]) => `<li><span>${a}</span><span>${b}</span></li>`).join('')}</ul>`
      : `<p class="vazio">${recesso ? `Recesso parlamentar até ${data(h.recesso.fim)}, sem prazo correndo nos próximos sete dias.` : 'Nenhum prazo, sessão ou andamento de peso para hoje.'}</p>`;
  }

  // ---------- sua lista: o que a pessoa acompanha, guardado no navegador ----------
  const TIPO = { parlamentar: ['Parlamentar', id => '/parlamentar?id=' + encodeURIComponent(id)], partido: ['Partido', id => '/partido?sigla=' + encodeURIComponent(id)], proposicao: ['Proposição', id => '/proposicao?id=' + encodeURIComponent(id)],
    municipio: ['Município', id => '/municipio?id=' + encodeURIComponent(id)], estado: ['Estado', id => '/estado?uf=' + encodeURIComponent(id)] };
  function lista() {
    const l = P.lista().filter(x => TIPO[x.tipo]);
    if (!l.length) return;
    el('capaItens').innerHTML = l.map(x => `<li><a href="${TIPO[x.tipo][1](x.id)}"><span><b>${esc(x.rotulo || x.id)}</b><small>${TIPO[x.tipo][0]}</small></span></a></li>`).join('');
    el('capaLista').hidden = false;
  }

  async function iniciar() {
    lista();
    json('capa.json').then(c => {
      congresso(c.congresso); emendas(c.emendas); cidades(c.cidades);
      const fs = [...new Set(['congresso', 'emendas', 'cidades'].flatMap(k => (c[k] && c[k].fonte && c[k].fonte.fontes) || []))];
      el('capaFonte').innerHTML = `Fontes: <b>${esc(fs.join(', '))}</b> e Congresso Nacional (prazos). A data de cada uma está na <a href="/dados">saúde dos dados</a>. População e malha municipal do IBGE. Bandeiras: Wikimedia Commons, domínio público.`;
    }).catch(e => P.falha('#capaAviso', e, 'os números da capa'));
    json('hoje.json').then(h => { hoje(h); novidades(h); }).catch(e => P.falha('#capaHoje', e, 'o dia de hoje'));
    json('saude.json').then(s => {
      const f = Object.values(s.fontes).filter(x => !x.ok);
      if (f.length) el('capaAviso').innerHTML = `<p class="erro">${f.length > 2 ? `<b>${num(f.length)} fontes não responderam na última atualização.</b>` : `<b>Fonte com falha na última atualização:</b> ${f.map(x => esc(x.nome)).join('; ')}.`} Vale o último dado bom. <a href="/dados">${f.length > 2 ? 'Ver quais' : 'Detalhes'}</a></p>`;
    }).catch(() => {});
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
