/* Fontes oficiais, serviços usados e data do teste; glossário e o que quer dizer cada situação */
(function () {
  'use strict';
  const { esc, json, data, semAcento } = P;
  const CASA = { camara: 'Câmara dos Deputados', senado: 'Senado Federal', congresso: 'Congresso Nacional' };

  async function fontes() {
    const el = document.getElementById('listaFontes');
    let f, meta, gov;
    try { [f, meta, gov] = await Promise.all([json('fontes.json'), json('meta.json'), json('governismo.json')]); } catch (e) { P.falha(el, e, 'a lista de fontes'); return; }
    document.getElementById('defGov').textContent = gov.definicao;
    el.innerHTML = Object.entries(f.fontes).map(([id, x]) => `<div class="bloco" style="padding-top:18px"><div class="bloco__top"><h3>${esc(x.nome)}</h3><span class="contagem">${meta.fontes[id] ? 'dado em uso coletado em ' + P.dataHora(meta.fontes[id].atualizado_em) : 'sem coleta registrada'}</span></div>
      <p class="nota"><a href="${esc(x.pagina)}" target="_blank" rel="noopener">Portal de dados</a>${/^https?:/.test(x.documentacao) ? ` · <a href="${esc(x.documentacao)}" target="_blank" rel="noopener">Documentação oficial</a>` : ` · ${esc(x.documentacao)}`}</p>
      <div class="tab-rol"><table class="tab"><thead><tr><th>Serviço</th><th>Endereço</th><th>Testado em</th></tr></thead><tbody>${x.servicos.map(([n, e, t]) => `<tr><td>${esc(n)}</td><td><small style="overflow-wrap:anywhere">${esc(e)}</small></td><td class="nw">${data(t)}</td></tr>`).join('')}</tbody></table></div>
      ${x.aviso ? `<p class="nota">${esc(x.aviso)}</p>` : ''}</div>`).join('');
  }

  // fonte de um termo: cada fonte com o seu endereço e os artigos citados
  const fonteDoTermo = t => t.fontes.length
    ? 'Fonte: ' + t.fontes.map(f => `<a href="${esc(f.url)}" target="_blank" rel="noopener">${esc(f.nome)}</a>${f.ref ? ' (' + esc(f.ref) + ')' : ''}`).join('; ')
    : 'Definição do painel';

  async function glossario() {
    const el = document.getElementById('glos'), els = document.getElementById('sits');
    const g = await P.glossario();
    if (!g) { P.falha(el, new Error('glossario.json'), 'o glossário'); P.falha(els, new Error('glossario.json'), 'as situações'); return; }
    // situações com o número de ordem: a âncora s-<n> é a mesma a que leva a situação explicada nas outras páginas
    const sits = g.situacoes.map((x, n) => Object.assign({ n, rotulos: x.nomes }, x));
    const form = document.getElementById('glosFiltro'), inp = form.q;
    inp.value = P.param('q', '');
    const desenhar = () => {
      const q = semAcento(inp.value);
      const tem = txt => !q || semAcento(txt).includes(q);
      const termos = g.termos.filter(t => tem([t.termo, t.nome, t.def].join(' ')));
      el.innerHTML = termos.length ? g.grupos.map(gr => {
        const ts = termos.filter(t => t.grupo === gr.id);
        return ts.length ? `<div class="glos-grupo"><h3>${esc(gr.nome)}</h3><dl class="glos">${ts.map(t => `<div id="g-${esc(t.id)}"><dt>${esc(t.termo)}${t.nome && t.nome !== t.termo ? ` <small>${esc(t.nome)}</small>` : ''}</dt>`
          + `<dd>${esc(t.def)}<span class="glos__fonte">${fonteDoTermo(t)}</span></dd></div>`).join('')}</dl></div>` : '';
      }).join('') : '<p class="vazio">Nenhum termo com esse texto.</p>';
      const ss = sits.filter(x => tem([x.quer_dizer, x.depois || '', ...x.rotulos].join(' ')));
      els.innerHTML = ss.length ? ['camara', 'senado', 'congresso'].map(c => {
        const xs = ss.filter(x => x.casa === c);
        return xs.length ? `<div class="glos-grupo"><h3>${esc(CASA[c])}</h3><dl class="glos">${xs.map(x => `<div id="s-${x.n}"><dt>${esc(P.frase(x.rotulos[0]))}${x.rotulos.length > 1 ? ` <small>e ${x.rotulos.length - 1} parecida${x.rotulos.length > 2 ? 's' : ''}</small>` : ''}</dt>`
          + `<dd>${esc(x.quer_dizer)}${x.depois ? `<p class="glos__depois"><b>Depois:</b> ${esc(x.depois)}</p>` : ''}`
          + `${x.rotulos.length > 1 ? `<span class="glos__fonte">Vale também para: ${x.rotulos.slice(1).map(r => esc(P.frase(r))).join('; ')}</span>` : ''}`
          + `${x.termos.length ? `<span class="glos__fonte">No glossário: ${x.termos.map(id => P.termo(id)).join(', ')}</span>` : ''}</dd></div>`).join('')}</dl></div>` : '';
      }).join('') : '<p class="vazio">Nenhuma situação com esse texto.</p>';
      document.getElementById('glosConta').textContent = q ? `${termos.length} de ${g.termos.length} termos` : `${g.termos.length} termos · conferidos ${g.conferido_ate ? `de ${data(g.conferido_em)} a ${data(g.conferido_ate)}` : `em ${data(g.conferido_em)}`}`;
      document.getElementById('sitConta').textContent = q ? `${ss.length} de ${sits.length} explicações` : `${sits.length} explicações · conferidas em ${data(g.situacoes_conferidas_em)}`;
      P.params({ q: inp.value.trim() });
    };
    desenhar();
    inp.addEventListener('input', desenhar);
    els.insertAdjacentHTML('afterend', `<p class="fonte">Situações: ${g.fonte_situacoes.map(f => `<a href="${esc(f.url)}" target="_blank" rel="noopener">${esc(f.nome)}</a>`).join(' e ')}. A explicação de cada uma é do painel, com base nas regras dos termos indicados.</p>`);
    P.irParaAncora();
  }

  document.addEventListener('DOMContentLoaded', () => { fontes(); glossario(); });
})();
