/* Busca: parlamentares, municípios, estados, partidos, comissões e proposições.
   Nomes, siglas e nomes de uso das proposições ("Reforma tributária") vêm do índice leve (busca.json), o mesmo das sugestões do cabeçalho.
   O número de uma proposição lê só a fatia dela. O índice das ementas (busca_proposicoes.json, o arquivo pesado) só é
   baixado quando a busca precisa dele: tipo Proposições, "só do Executivo", nenhum nome encontrado ou a pedido. */
(function () {
  'use strict';
  const { esc, json, num, semAcento, chaveDeTexto, rotProp, lProp } = P;
  const GRUPOS = { p: 'Parlamentares', g: 'Partidos', e: 'Estados', u: 'Municípios', c: 'Comissões', r: 'Proposições' };
  let leve = null, pesado = null, meta = null, vez = 0;
  const el = id => document.getElementById(id);

  function ementas() {
    if (!pesado) {
      pesado = json('busca_proposicoes.json').then(d => d.itens.map(([k, em, ex]) => ({ id: k, rot: rotProp(k), desc: em, exec: ex, k: semAcento(em + ' ' + rotProp(k)) })));
      pesado.catch(() => { pesado = null; });
    }
    return pesado;
  }
  function nasEmentas(itens, q, soExec) {
    const termos = semAcento(q).split(' ').filter(Boolean);
    const res = [];
    for (const it of itens) {
      if (soExec && !it.exec) continue;
      if (termos.every(x => it.k.includes(x))) res.push([1 + (it.exec ? 0.5 : 0) + (+it.id.split('-')[2] || 0) / 10000, it]);
    }
    return res.sort((a, b) => b[0] - a[0]).map(x => x[1]);
  }

  // proposição: o número, o nome de uso ou a ementa e, quando é o caso, que veio do Executivo
  const linha = (link, txt, exec) => `<li>${link}<span>${esc(txt)}</span><span class="sub">${exec ? 'do Executivo' : ''}</span></li>`;
  const grupo = (t, itens, html) => { const l = itens.map(html); return `<section class="fx res-grupo" data-grupo="${t}"><div class="q i"><h2>${GRUPOS[t]} <span class="nada">${num(l.length)}</span></h2>${Q.abre(l.length, t === 'r' ? 20 : 12, k => `<ul class="ach${t === 'r' ? ' ach--r' : ''}">${l.slice(0, k).join('')}</ul>`, l.length > 200 ? { passo: 100, rotulo: 'Mostrar mais' } : {})}</div></section>`; };
  // pessoa, lugar, partido ou comissão. Quem só casa pelo nome de registro ("lira" acha Henderson Pinto) diz isso
  const deNome = q => it => {
    const civil = it.t === 'p' && !it.aprox && !semAcento(q).split(' ').filter(Boolean).every(x => semAcento(it.rot).includes(x));
    return `<li>${Q.pes(it.t === 'p' ? Q.av(Q.fotoPar(it.id), it.rot) : it.uf ? P.bandeira(it.uf, 'band--fio') : '', `<a href="${P.destinoBusca(it.t, it.id)}">${esc(it.rot)}</a>`, esc(it.desc.replace(/^(Estado|Município) · /, '')) + (civil ? `, “${esc(q)}” no nome civil` : ''))}</li>`;
  };

  // enviada = a pessoa pediu a busca (Enter, botão ou endereço aberto); falso enquanto ela ainda digita
  async function desenhar(enviada) {
    const q = P.param('q', '').trim(), tipo = P.param('tipo', ''), soExec = P.param('exec') === '1', pediuEmentas = P.param('ementas') === '1';
    const minha = ++vez, alvo = el('buscaRes');
    el('buscaTit').textContent = q ? `Resultados para “${q}”` : 'Buscar';
    if (!q) { alvo.innerHTML = '<p class="vazio">Digite um nome, uma cidade, uma sigla, o número de uma proposição ou o nome por que ela é conhecida, como “reforma tributária”.</p>'; fonte(); return; }

    // 1. número de proposição: lê só a fatia dela
    const chave = chaveDeTexto(q);
    if (chave) {
      const p = await P.proposicaoDaBase(chave);
      if (minha !== vez) return;
      alvo.innerHTML = p ? `<div class="fch">${grupo('r', [p], x => linha(lProp(x.chave), [x.chave !== chave && P.maiuscula(P.outroNumero(x, chave)), x.apelido, x.ementa || x.descricao_tipo].filter(Boolean).join('. '), x.executivo))}</div>`
        : `<p class="vazio"><b>${esc(rotProp(chave))}</b> não está na base do painel. A base reúne PL, PLP, PEC, MPV, PLN, PDL e PLV apresentados na Câmara desde 2023, tudo o que um dos Plenários votou desde então, o que espera sanção ou tem veto por votar e o que a Presidência enviou e ainda tramita. <a href="https://www.camara.leg.br/busca-portal/proposicoes/pesquisa-simplificada" target="_blank" rel="noopener">Procurar no portal da Câmara</a> ou <a href="https://www25.senado.leg.br/web/atividade/materias" target="_blank" rel="noopener">no do Senado</a>.</p>`;
      fonte();
      return;
    }

    // 2. nomes, siglas e nomes de uso, no índice leve
    const soProp = tipo === 'r' || soExec;
    const r = P.procurar(leve, q, soProp ? 'm' : tipo);
    const nomes = { p: [], g: [], e: [], u: [], c: [], m: [] };
    r.itens.forEach(it => { if (!soExec || it.exec) nomes[it.t].push(it); });

    // 3. ementas das proposições: o índice pesado, só quando preciso
    const cabemEmentas = !tipo || tipo === 'r';
    const precisa = cabemEmentas && (soProp || pediuEmentas || !r.itens.length || r.aprox);
    let props = null;
    if (precisa && (enviada || pesado)) {
      if (!pesado) alvo.innerHTML = '<p class="carregando">Procurando nas ementas das proposições…</p>';
      try { props = nasEmentas(await ementas(), q, soExec); } catch (e) { if (minha === vez) P.falha(alvo, e, 'o índice de proposições'); return; }
      if (minha !== vez) return;
    }

    let html = '';
    const aprox = r.aprox && !(props && props.length);
    if (r.aprox && !aprox) Object.keys(nomes).forEach(t => { nomes[t] = []; });   // achou ao pé da letra nas ementas: o parecido sai
    if (aprox) html += `<p class="vazio">Nada com a grafia “${esc(q)}”. Resultados parecidos:</p>`;
    for (const t of ['p', 'g', 'e', 'u', 'c']) if (nomes[t].length) html += grupo(t, nomes[t], deNome(aprox ? '' : q));
    const mps = new Set(nomes.m.map(x => x.id));
    const lista = [...nomes.m.map(x => ({ id: x.id, rot: x.rot, desc: x.desc, exec: x.exec })), ...(props || []).filter(x => !mps.has(x.id))];
    if (lista.length) html += grupo('r', lista, x => linha(lProp(x.id, x.rot), x.desc, x.exec));
    const total = ['p', 'g', 'e', 'u', 'c'].reduce((n, t) => n + nomes[t].length, 0) + lista.length;
    if (!total) {
      html += precisa && !props ? `<p class="vazio">Nenhum nome ou sigla com “${esc(q)}”. Tecle Enter para procurar também nas ementas das proposições.</p>`
        : `<p class="vazio">Nada encontrado para “${esc(q)}”. Confira a grafia ou procure por uma palavra só.</p>`;
    } else if (cabemEmentas && !props) {
      html += `<p class="res-mais"><a class="bt" id="buscaEmentas" href="${esc(location.pathname + '?' + new URLSearchParams({ q, ementas: '1' }))}">Procurar “${esc(q)}” também nas ementas das proposições</a></p>`;
    }
    alvo.innerHTML = `<div class="fch">${html}</div>`;
    const mais = el('buscaEmentas');
    if (mais) mais.onclick = ev => { ev.preventDefault(); P.params({ ementas: true }); desenhar(true); };
    fonte();
  }

  function fonte() {
    if (!meta || !leve) return;
    Promise.resolve(pesado).then(p => {
      el('buscaFonte').innerHTML = P.fonteDe(['camara', 'senado', 'congresso'].concat(leve.some(x => x.t === 'u') ? ['municipios'] : []), meta,
        `${num(leve.length)} nomes no índice` + (p ? ` e ${num(p.length)} proposições` : ''));
    }).catch(() => {});
  }

  function ler() {
    P.params({ q: el('buscaQ').value.trim(), tipo: el('buscaTipo').value, exec: el('buscaExec').checked });
  }

  async function iniciar() {
    const campo = el('buscaQ');
    campo.value = P.param('q', '');
    el('buscaTipo').value = P.param('tipo', '');
    el('buscaExec').checked = P.param('exec') === '1';
    let espera;
    el('buscaForm').onsubmit = ev => { ev.preventDefault(); clearTimeout(espera); ler(); if (leve) desenhar(true); };
    // os resultados acompanham a digitação; o que precisa do índice pesado espera o Enter
    campo.addEventListener('input', () => { clearTimeout(espera); espera = setTimeout(() => { P.params({ ementas: null }); ler(); if (leve) desenhar(false); }, 140); });
    el('buscaTipo').onchange = el('buscaExec').onchange = () => { ler(); if (leve) desenhar(true); };
    try {
      [leve, meta] = await Promise.all([P.indiceLeve(), json('meta.json')]);
      await desenhar(true);
    } catch (e) { P.falha('#buscaRes', e, 'o índice de busca'); }
    if (!P.param('q')) campo.focus();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
