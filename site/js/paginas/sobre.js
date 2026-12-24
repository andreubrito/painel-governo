/* Fontes, método, glossário e situações: cada item é uma linha que abre, e uma busca só vale para a página toda (?q=).
   Âncoras que as outras páginas usam: #<regra> (método), #g-<termo> (glossário) e #s-<n> (situação). */
(function () {
  'use strict';
  const { esc, json, data, dataHora, semAcento, num } = P;
  const CASA = { camara: 'Câmara dos Deputados', senado: 'Senado Federal', congresso: 'Congresso Nacional' };
  const fora = (u, t) => `<a class="liga" href="${esc(u)}" target="_blank" rel="noopener">${esc(t)}</a>`;
  let G = null, sits = [];

  function linhaFonte(id, x, meta) {
    const [nome, ...resto] = x.nome.split(' — '), m = meta.fontes[id];
    return `<details class="fnt fnt--m" id="fonte-${esc(id)}"><summary><b>${esc(nome)}</b><span>${esc(P.maiuscula(resto.join(', ')))}</span></summary><div class="fnt__c">
      <p class="sub">${fora(x.pagina, 'Portal de dados')}${/^https?:/.test(x.documentacao) ? ` · ${fora(x.documentacao.split(' ')[0], 'Documentação oficial')}` : ''} · ${m ? `dado em uso coletado em ${dataHora(m.atualizado_em)}` : 'sem dado nesta versão'}</p>
      ${x.aviso ? `<p class="nota">${esc(x.aviso)}</p>` : ''}
      <dl class="svc">${x.servicos.map(([n, e, t]) => `<div><dt>${esc(n)}</dt><dd><code>${esc(e)}</code><span class="sub">testado em ${data(t)}</span></dd></div>`).join('')}</dl></div></details>`;
  }
  async function fontes() {
    const el = document.getElementById('listaFontes');
    let f, meta, gov;
    try { [f, meta, gov] = await Promise.all([json('fontes.json'), json('meta.json'), json('governismo.json')]); } catch (e) { P.falha(el, e, 'a lista de fontes'); return; }
    document.getElementById('defGov').textContent = gov.definicao;
    el.innerHTML = Q.porTema(Object.keys(f.fontes)).map(([t, ids]) => `<div class="tema"><h3 class="tit3">${t}</h3>${ids.map(id => linhaFonte(id, f.fontes[id], meta)).join('')}</div>`).join('');
  }

  // fonte de um termo: cada fonte com o seu endereço e os artigos citados
  const fonteDoTermo = t => t.fontes.length ? 'Fonte: ' + t.fontes.map(f => `${fora(f.url, f.nome)}${f.ref ? ' (' + esc(f.ref) + ')' : ''}`).join('; ') : 'Definição do painel';
  const termoHtml = t => `<div id="g-${esc(t.id)}"><dt>${esc(t.termo)}${t.nome && t.nome !== t.termo ? ` <small>${esc(t.nome)}</small>` : ''}</dt><dd>${esc(t.def)}<span class="glos__fonte">${fonteDoTermo(t)}</span></dd></div>`;
  const sitHtml = x => `<div id="s-${x.n}"><dt>${esc(P.frase(x.nomes[0]))}${x.nomes.length > 1 ? ` <small>e ${x.nomes.length - 1} parecida${x.nomes.length > 2 ? 's' : ''}</small>` : ''}</dt>
    <dd>${esc(x.quer_dizer)}${x.depois ? `<p class="glos__depois"><b>Depois:</b> ${esc(x.depois)}</p>` : ''}
    ${x.nomes.length > 1 ? `<span class="glos__fonte">Vale também para: ${x.nomes.slice(1).map(r => esc(P.frase(r))).join('; ')}</span>` : ''}
    ${x.termos.length ? `<span class="glos__fonte">No glossário: ${x.termos.map(id => P.termo(id)).join(', ')}</span>` : ''}</dd></div>`;
  const grupo = (nome, itens, rot, aberto) => itens.length ? `<details class="fnt fnt--m"${aberto ? ' open' : ''}><summary><b>${esc(nome)}</b><span>${rot}</span></summary><dl class="glos">${itens.join('')}</dl></details>` : '';

  // uma busca só: termos e situações abrem já filtrados; regras e fontes que não têm o texto somem da lista
  function desenhar(q) {
    // vale o começo da palavra: "parecer" não acha "aparecer"
    const re = q && new RegExp('(^|[^a-z0-9])' + q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')), tem = txt => !q || re.test(semAcento(txt));
    let achados = 0;
    if (G) {
      const ts = G.termos.filter(t => tem([t.termo, t.nome, t.def].join(' '))), ss = sits.filter(x => tem([x.quer_dizer, x.depois || '', ...x.nomes].join(' ')));
      const exemplos = l => { const e = l.slice(0, 3).map(t => t.termo); return `${num(l.length)} ${l.length === 1 ? 'termo' : 'termos'}: ${esc(e.join(', '))}${l.length > 3 ? '…' : ''}`; };
      document.getElementById('glos').innerHTML = G.grupos.map(g => { const l = ts.filter(t => t.grupo === g.id); return grupo(g.nome, l.map(termoHtml), exemplos(l), !!q); }).join('');
      document.getElementById('sits').innerHTML = Object.entries(CASA).map(([c, nome]) => { const l = ss.filter(x => x.casa === c); return grupo(nome, l.map(sitHtml), `${num(l.length)} ${l.length === 1 ? 'situação explicada' : 'situações explicadas'}`, !!q); }).join('');
      document.getElementById('glosConta').textContent = q ? `Com o texto procurado: ${ts.length} de ${G.termos.length}.` : `São ${G.termos.length} termos, conferidos ${G.conferido_ate ? `de ${data(G.conferido_em)} a ${data(G.conferido_ate)}` : `em ${data(G.conferido_em)}`}.`;
      document.getElementById('sitConta').textContent = q ? `Com o texto procurado: ${ss.length} de ${sits.length}.` : `São ${sits.length} explicações, conferidas em ${data(G.situacoes_conferidas_em)}.`;
      document.getElementById('glossario').hidden = !ts.length; document.getElementById('situacoes').hidden = !ss.length;
      achados += ts.length + ss.length;
    }
    ['metodo', 'fontes'].forEach(id => {
      const sec = document.getElementById(id), linhas = [...sec.querySelectorAll('.fnt')];
      linhas.forEach(d => { d.hidden = !tem(d.textContent); });
      sec.querySelectorAll('.tema').forEach(t => { t.hidden = ![...t.querySelectorAll('.fnt')].some(d => !d.hidden); });
      const k = linhas.filter(d => !d.hidden).length;
      sec.hidden = !!q && !k; achados += k;
    });
    const nada = document.getElementById('semNada');
    nada.hidden = !q || achados > 0; nada.textContent = 'Nada nesta página com esse texto. Tente uma palavra só, como “parecer” ou “repasses”.';
  }

  async function iniciar() {
    const inp = document.getElementById('glosFiltro').q;
    inp.value = P.param('q', '');
    const agora = () => { const t = inp.value.trim(); desenhar(semAcento(t)); P.params({ q: t }); };
    inp.addEventListener('input', agora);
    const [, g] = await Promise.all([fontes(), P.glossario()]);
    if (g) {
      // situações com o número de ordem: a âncora s-<n> é a mesma a que leva a situação explicada nas outras páginas
      G = g; sits = g.situacoes.map((x, n) => Object.assign({ n }, x));
      document.getElementById('sits').insertAdjacentHTML('afterend', `<p class="fonte">Situações: ${g.fonte_situacoes.map(f => fora(f.url, f.nome)).join(' e ')}. A explicação de cada uma é do painel, com base nas regras dos termos indicados.</p>`);
    } else ['glos', 'sits'].forEach((id, i) => P.falha(document.getElementById(id), new Error('sem resposta'), i ? 'as situações' : 'o glossário'));
    desenhar(semAcento(inp.value.trim()));
    P.irParaAncora();
    // o termo citado dentro de outro pode estar fora da busca: a busca sai e a âncora vale
    window.addEventListener('hashchange', () => { if (inp.value && !document.getElementById(location.hash.slice(1))) { inp.value = ''; agora(); } P.irParaAncora(); });
  }

  document.addEventListener('DOMContentLoaded', iniciar);
})();
