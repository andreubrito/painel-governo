/* Briefing: a edição da manhã, de recortes/briefing/<dia>.json (ferramentas/briefing). O texto chega pronto e conferido; aqui ele só é posto na
   página, escapado, e cada título abre a reportagem no site do veículo. O dia fica no endereço (?dia=); sem ele, abre a edição mais nova. */
(function () {
  'use strict';
  const { esc, json, data } = P, { n, plural, fx, q } = Q;
  const el = document.getElementById.bind(document);
  const fora = (u, t, c = '') => /^https:\/\//.test(u || '') ? `<a${c && ` class="${c}"`} href="${esc(u)}" target="_blank" rel="noopener">${t}</a>` : t;
  const extenso = d => P.maiuscula(new Date(d + 'T12:00:00').toLocaleDateString('pt-BR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })).replace(/ 1 de /, ' 1º de ');

  function desenha(ed, dias) {
    const antes = d => Math.round((new Date(ed.dia + 'T12:00') - new Date(d + 'T12:00')) / 864e5);
    // a hora contada a partir do dia da edição, e não de quando se lê
    const quando = h => { if (!h) return ''; const k = antes(h.slice(0, 10)), t = P.hora(h.slice(11, 16)); return `<time datetime="${esc(h)}">${k === 0 ? '' : k === 1 ? 'ontem, ' : `${data(h).slice(0, 5)}, `}${esc(t)}</time>`; };
    const meta = x => `<p class="bri__m">${[esc(x.v), x.a && esc(x.a), quando(x.h)].filter(Boolean).join(' · ')}</p>`;
    const nota = (x, h = 'h3', c = '', mais = '') => `<article class="bri__n ${c}">${meta(x)}<${h}>${fora(x.u, esc(x.t))}</${h}>${(x.x || []).map(p => `<p>${esc(p)}</p>`).join('')}${mais}</article>`;
    const lista = l => `<ul class="bri__l">${l.map(x => `<li>${meta(x)}<h4>${fora(x.u, esc(x.t))}</h4>${(x.x || []).map(p => `<p>${esc(p)}</p>`).join('')}</li>`).join('')}</ul>`;
    const posts = l => `<ul class="bri__l">${l.map(x => `<li><p class="bri__m">${[esc(x.v), x.c && esc(x.c), quando(x.h)].filter(Boolean).join(' · ')}</p><blockquote>${esc((x.x || []).join(' '))}</blockquote><p>${x.ctx ? esc(x.ctx) + ' ' : ''}${fora(x.u, /^https:\/\/(www\.)?(x|twitter)\.com\//.test(x.u) ? 'Ver no X' : 'Ver a fonte')}</p></li>`).join('')}</ul>`;

    // tempo e cotações numa faixa só
    const f = [], t = ed.tempo, SINAL = { sobe: '▲ ', cai: '▼ ' };
    if (t) f.push(`<div><span class="fatos__r">Brasília hoje</span><span class="fatos__v"><strong>${n(t.max)}°<small> / ${n(t.min)}°</small></strong></span><span class="sub">${esc((String(t.x).match(/^Chuva: \d+%/) || ['Máxima e mínima'])[0])}</span></div>`);
    (ed.mercado || []).forEach(([rot, v, var_, s]) => f.push(`<div><span class="fatos__r">${esc(rot)}</span><span class="fatos__v"><strong>${esc(v).replace(/^R\$ /, '<small>R$ </small>').replace(/ pts$/, '')}</strong></span><span class="sub">${s ? `<span aria-hidden="true">${SINAL[s]}</span><span class="vis-oculto">${s === 'sobe' ? 'alta de ' : 'queda de '}</span>` : ''}${esc(var_)}</span></div>`));

    // a ordem dos cadernos é a da edição; opinião, redes e agenda vêm depois da política
    const CURTO = { politica: 'Política', mundo: 'Mundo', economia: 'Economia', 'economia-mundo': 'Economia lá fora' }, partes = [];
    ed.secoes.forEach((s, i) => {
      partes.push([s.id, CURTO[s.id] || s.t, s.t, `<div class="bri__g">${s.n.map(x => nota(x, 'h3', '', '<button type="button" class="ver" aria-expanded="false">Ler o resumo inteiro</button>')).join('')}</div>`]);
      if (i) return;
      const ag = (ed.agenda || []).length && `<div class="q"><h3>De olho</h3><ul class="bri__ag">${ed.agenda.map(([a, b]) => `<li><span>${esc(a)}</span><span>${esc(b)}</span></li>`).join('')}</ul></div>`;
      const blocos = [(ed.colunas || []).length && `<div class="q"><h3>Colunas e análises</h3>${lista(ed.colunas)}</div>`, ag, (ed.posts || []).length && `<div class="q"><h3>Posts no X</h3>${posts(ed.posts)}</div>`,
        (ed.substack || []).length && `<div class="q"><h3>Do Substack</h3>${lista(ed.substack)}</div>`, (ed.ouvir || []).length && `<div class="q"><h3>Para ouvir</h3>${lista(ed.ouvir)}</div>`].filter(Boolean);
      if (blocos.length) partes.push(['opiniao', 'Opinião e agenda', 'Opinião, redes e agenda', `<div class="bri__op">${blocos.join('')}</div>`]);
    });
    if ((ed.agencias || []).length) partes.push(['agencias', 'Agências oficiais', 'Agências oficiais', `<p class="sub">Direto das agências públicas, na ordem em que publicaram. As dos organismos internacionais estão no original.</p><div class="bri__op">${ed.agencias.map(a => `<div class="q"><h3>${esc(a.t)}</h3>${lista(a.n)}</div>`).join('')}</div>`]);

    const i = dias.indexOf(ed.dia), ir = (d, txt) => d ? `<a class="ver" href="/briefing?dia=${d}">${txt}</a>` : '', velha = P.faltam(ed.dia);
    el('briefing').innerHTML = `<div class="fch bri">
      <div class="bri__alto"><h2>${extenso(ed.dia)}</h2><p class="sub">Edição das ${esc(P.hora(ed.hora))}, ${plural(ed.n, 'notícia', 'notícias')} de ${plural(ed.veiculos, 'veículo', 'veículos')}${velha < 0 && i === dias.length - 1 ? '. A de hoje entra no site pela manhã' : ''}</p>
        ${dias.length > 1 ? `<nav aria-label="Outras edições">${ir(dias[i - 1], `Edição de ${data(dias[i - 1] || ed.dia).slice(0, 5)}`)}${ir(dias[i + 1], `Edição de ${data(dias[i + 1] || ed.dia).slice(0, 5)}`)}</nav>` : ''}</div>
      ${f.length ? `<div class="fatos fatos--k" style="--k:${f.length}">${f.join('')}</div>` : ''}
      <nav class="bri__ir" aria-label="Cadernos desta edição">${partes.map(([id, c]) => `<a href="#${id}">${esc(c)}</a>`).join('')}</nav>
      <section class="bri__d" aria-label="Destaques">${nota(ed.abre, 'h2', 'bri__abre')}${ed.segundos.length ? `<div>${ed.segundos.map(x => nota(x)).join('')}</div>` : ''}</section>
      ${partes.map(([id, , tit, corpo]) => `<section class="bri__s" id="${id}"><h2>${esc(tit)}</h2>${corpo}</section>`).join('')}
      <p class="fonte">Seleção e resumos feitos por inteligência artificial a partir das reportagens citadas; o título abre a original, e os textos pertencem aos veículos. Previsão do tempo e cotações lidas às ${esc(P.hora(ed.hora))} em serviços abertos. <a href="/sobre#briefing">Como é feito</a></p></div>`;
    el('briefing').onclick = ev => {
      const b = ev.target.closest('.bri__n .ver');
      if (b) { const a = b.parentNode.classList.toggle('aberta'); b.textContent = a ? 'Fechar' : 'Ler o resumo inteiro'; b.setAttribute('aria-expanded', a); }
    };
    document.title = document.title.replace(/^Briefing( de [\d/]+)?/, `Briefing de ${data(ed.dia)}`);
    const alvo = location.hash.length > 1 && el(decodeURIComponent(location.hash.slice(1)));
    if (alvo) alvo.scrollIntoView();
  }

  async function iniciar() {
    const cx = el('briefing');
    try {
      const b = await json('briefing.json'), dias = b.dias || [];
      if (!dias.length) { cx.innerHTML = '<p class="vazio">Nenhuma edição guardada agora. A do dia entra no site pela manhã.</p>'; return; }
      const pedido = P.param('dia', ''), dia = dias.includes(pedido) ? pedido : dias[dias.length - 1];
      desenha(await json(`briefing/${dia}.json`), dias);
      if (pedido && pedido !== dia) el('briefing').insertAdjacentHTML('afterbegin', `<p class="aviso">A edição pedida não está mais no site, que guarda as últimas ${n(dias.length)}. Esta é a mais nova.</p>`);
    } catch (e) { P.falha(cx, e, 'a edição do briefing'); }
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
