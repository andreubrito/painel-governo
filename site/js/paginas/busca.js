/* Busca: parlamentares, partidos, comissões e proposições */
(function () {
  'use strict';
  const { esc, json, num, semAcento, chaveDeTexto, rotProp, lProp } = P;
  const GRUPOS = { p: 'Parlamentares', g: 'Partidos', c: 'Comissões', r: 'Proposições' };
  let indice = null;

  function link(t, id, rot) {
    if (t === 'p') return `<a href="/parlamentar?id=${encodeURIComponent(id)}">${esc(rot)}</a>`;
    if (t === 'g') return `<a href="/partido?sigla=${encodeURIComponent(id)}">${esc(rot)}</a>`;
    if (t === 'c') return `<a href="/congresso/bancadas?aba=comissoes&casa=${id.split('-')[0]}&comissao=${encodeURIComponent(id)}">${esc(rot)}</a>`;
    return lProp(id, rot);
  }

  function buscar(q, tipo, soExec) {
    const nq = semAcento(q);
    const termos = nq.split(' ').filter(Boolean);
    const chave = chaveDeTexto(q);
    const res = { p: [], g: [], c: [], r: [] };
    if (!termos.length) return { res, chave };
    for (const it of indice) {
      const [t] = it;
      if (tipo && t !== tipo) continue;
      if (soExec && t !== 'r') continue;
      if (t === 'r') {
        if (soExec && !it[4]) continue;
        let pont = 0;
        if (chave && it[1] === chave) pont = 1000;
        else if (chave) continue;
        else if (termos.every(x => it[5].includes(x))) pont = 1 + (it[4] ? 0.5 : 0) + (+it[1].split('-')[2] || 0) / 10000;
        if (pont) res.r.push([pont, it]);
        continue;
      }
      const k = it[5];
      if (t === 'g' && semAcento(it[2]) === nq) { res.g.push([1000, it]); continue; }
      if (t === 'c' && semAcento(it[2]) === nq) { res.c.push([1000, it]); continue; }
      if (termos.every(x => k.includes(x))) {
        const ini = k.startsWith(nq) ? 50 : termos.every(x => k.split(' ').some(p => p.startsWith(x))) ? 20 : 1;
        res[t].push([ini + (/fora de exerc/.test(it[3]) ? 0 : 5), it]);
      }
    }
    Object.values(res).forEach(l => l.sort((a, b) => b[0] - a[0] || String(a[1][2]).localeCompare(String(b[1][2]), 'pt-BR')));
    return { res, chave };
  }

  function desenhar() {
    const q = P.param('q', ''), tipo = P.param('tipo', ''), soExec = P.param('exec') === '1';
    document.getElementById('buscaQ').value = q;
    document.getElementById('buscaTipo').value = tipo;
    document.getElementById('buscaExec').checked = soExec;
    const el = document.getElementById('buscaRes');
    if (!q.trim()) { el.innerHTML = '<p class="vazio">Digite um nome, uma sigla ou o número de uma proposição.</p>'; return; }
    document.getElementById('buscaTit').textContent = `Resultados para “${q}”`;
    const { res, chave } = buscar(q, tipo, soExec);
    const total = Object.values(res).reduce((s, l) => s + l.length, 0);
    let html = '';
    if (chave && !res.r.length) html += `<p class="vazio"><b>${esc(rotProp(chave))}</b> não está na base do painel. A base reúne PL, PLP, PEC, MPV, PLN, PDL e PLV apresentados a partir de 2023 na Câmara, as votadas em Plenário e as de autoria da Presidência em tramitação. <a href="https://www.camara.leg.br/busca-portal/proposicoes/pesquisa-simplificada" target="_blank" rel="noopener">Procurar no portal da Câmara</a> · <a href="https://www25.senado.leg.br/web/atividade/materias" target="_blank" rel="noopener">no portal do Senado</a></p>`;
    if (!total && !chave) html += `<p class="vazio">Nada encontrado para “${esc(q)}”. Confira a grafia ou procure por uma palavra só.</p>`;
    for (const t of ['p', 'g', 'c', 'r']) {
      const l = res[t];
      if (!l.length) continue;
      const lim = t === 'r' ? 60 : 40;
      html += `<section class="res-grupo"><div class="bloco__top"><h2>${GRUPOS[t]}</h2><span class="contagem">${num(l.length)} ${l.length === 1 ? 'resultado' : 'resultados'}${l.length > lim ? ', mostrando ' + lim : ''}</span></div>
        <ul class="itens">${l.slice(0, lim).map(([, it]) => `<li class="item item--sem-quando"><div class="item__o"><div class="item__tit">${link(it[0], it[1], it[2])}${it[0] === 'r' && it[4] ? ' <span class="tag tag--exec">Executivo</span>' : ''}</div><p class="item__txt">${esc(it[3])}</p></div><span></span></li>`).join('')}</ul></section>`;
    }
    el.innerHTML = html;
    if (chave && res.r.length === 1 && P.param('ir') === '1') location.replace('/proposicao?id=' + encodeURIComponent(chave));
  }

  async function iniciar() {
    try {
      const [a, b, meta] = await Promise.all([json('busca.json'), json('busca_proposicoes.json'), json('meta.json')]);
      indice = a.itens.map(it => [it[0], it[1], it[2], it[3], null, it[4]]);
      for (const [k, em, ex] of b.itens) indice.push(['r', k, rotProp(k), em, ex, semAcento(em + ' ' + rotProp(k))]);
      document.getElementById('buscaFonte').innerHTML = P.fonteDe(['camara', 'senado', 'congresso'], meta, `${num(indice.length)} itens no índice`);
      desenhar();
    } catch (e) { P.falha('#buscaRes', e, 'o índice de busca'); }
    document.getElementById('buscaForm').onsubmit = ev => {
      ev.preventDefault();
      P.params({ q: document.getElementById('buscaQ').value.trim(), tipo: document.getElementById('buscaTipo').value, exec: document.getElementById('buscaExec').checked });
      if (indice) desenhar();
    };
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
