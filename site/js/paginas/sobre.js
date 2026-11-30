/* Fontes oficiais, serviços usados e data do teste */
(function () {
  'use strict';
  const { esc, json, data } = P;
  document.addEventListener('DOMContentLoaded', async () => {
    const el = document.getElementById('listaFontes');
    let f, meta, gov;
    try { [f, meta, gov] = await Promise.all([json('fontes.json'), json('meta.json'), json('governismo.json')]); } catch (e) { P.falha(el, e, 'a lista de fontes'); return; }
    document.getElementById('defGov').textContent = gov.definicao;
    el.innerHTML = Object.entries(f.fontes).map(([id, x]) => `<div class="bloco" style="padding-top:18px"><div class="bloco__top"><h3>${esc(x.nome)}</h3><span class="contagem">${meta.fontes[id] ? 'dado em uso coletado em ' + P.dataHora(meta.fontes[id].atualizado_em) : 'sem coleta registrada'}</span></div>
      <p class="nota"><a href="${esc(x.pagina)}" target="_blank" rel="noopener">Portal de dados</a>${/^https?:/.test(x.documentacao) ? ` · <a href="${esc(x.documentacao)}" target="_blank" rel="noopener">Documentação oficial</a>` : ` · ${esc(x.documentacao)}`}</p>
      <div class="tab-rol"><table class="tab"><thead><tr><th>Serviço</th><th>Endereço</th><th>Testado em</th></tr></thead><tbody>${x.servicos.map(([n, e, t]) => `<tr><td>${esc(n)}</td><td><small style="overflow-wrap:anywhere">${esc(e)}</small></td><td class="nw">${data(t)}</td></tr>`).join('')}</tbody></table></div>
      ${x.aviso ? `<p class="nota">${esc(x.aviso)}</p>` : ''}</div>`).join('');
  });
})();
