/* Estados: o mapa do país por município, o caminho até uma cidade em duas escolhas e os 27 em números, com a bandeira */
(function () {
  'use strict';
  const { esc, json, num, lEst, UFS } = P;
  const { R, val, qtd } = F;
  const REGIOES = ['Norte', 'Nordeste', 'Sudeste', 'Sul', 'Centro-Oeste'];

  // escolher o estado e depois a cidade: abre a ficha na segunda escolha
  function achaCidade(cx, itens) {
    cx.innerHTML = `<form class="acha" aria-label="Ir para uma cidade"><label class="campo"><span>Estado</span><select class="sel" id="acUf"><option value="">Escolha</option>${Object.entries(UFS).map(([s, n]) => `<option value="${s}">${n}</option>`).join('')}</select></label>
      <label class="campo campo--larga"><span>Cidade</span><select class="sel" id="acMun" disabled><option value="">Primeiro, o estado</option></select></label></form>`;
    const uf = cx.querySelector('#acUf'), mun = cx.querySelector('#acMun');
    const enche = () => {
      const ls = itens.filter(x => x[2] === uf.value).sort((a, b) => a[1].localeCompare(b[1], 'pt-BR'));
      mun.disabled = !ls.length;
      mun.innerHTML = ls.length ? `<option value="">Escolha entre ${num(ls.length)}</option>${ls.map(x => `<option value="${x[0]}">${esc(x[1])}</option>`).join('')}` : '<option value="">Primeiro, o estado</option>';
    };
    uf.onchange = enche;
    mun.onchange = () => { if (mun.value) location.href = '/municipio?id=' + mun.value; };
    cx.querySelector('form').onsubmit = ev => ev.preventDefault();
    if (uf.value) enche();   // o navegador devolve a escolha quando se volta à página
  }

  function mapa(cx, br, estados, ref) {
    const por = Object.fromEntries(estados.map(e => [e.uf, e])), f = br.faixas || [];
    const linha = e => `${num(e.municipios)} ${e.municipios === 1 ? 'município' : 'municípios'}, ${num(e.pop)} habitantes`;
    P.mapa(cx, br.w, br.h, br.uf.filter(([uf]) => por[uf]).map(([uf, d]) => [uf, d, '', '/estado?uf=' + uf, por[uf].nome, linha(por[uf])]), 'Mapa do Brasil: cada estado abre a sua página', 'mapa--pais');
    const img = document.createElement('img');
    img.src = '/recortes/mapa/repasse.webp'; img.alt = ''; img.width = br.w; img.height = br.h;
    cx.querySelector('.mapa__cx').prepend(img);
    if (f.length !== 4 || !ref.rep) return;
    const faixa = ['até ' + num(f[0]), ...f.slice(0, 3).map((x, i) => `${num(x)} a ${num(f[i + 1])}`), 'mais de ' + num(f[3])];
    cx.insertAdjacentHTML('beforeend', `<div class="escala-cx"><p>Repasses da União por habitante em ${ref.rep.ano_cheio}, em reais. Cada tom tem um quinto dos municípios.</p><div class="escala">${faixa.map((t, i) => `<span><i class="m${i + 1}"></i>${t}</span>`).join('')}</div></div>`);
  }

  async function iniciar() {
    const el = document.getElementById('estados');
    let D, ref;
    json('busca_municipios.json').then(b => achaCidade(document.getElementById('achaCidade'), b.itens)).catch(() => {});
    try { [D, ref] = await Promise.all([json('municipios.json'), json('municipios_ref.json')]); } catch (e) { P.falha(el, e, 'os estados'); return; }
    const E = D.estados.map(l => Object.fromEntries(D.campos_estados.map((c, i) => [c, l[i]])));
    E.forEach(e => { e.hab = e.rep_mun && e.pop ? e.rep_mun / e.pop : null; e.pibhab = e.pib && e.pop ? e.pib / e.pop : null; });
    json('mapa/BR.json').then(br => mapa(document.getElementById('mapaPais'), br, E, ref)).catch(() => {});
    const cheio = ref.rep ? ref.rep.ano_cheio : ref.ano - 1;
    const faltam = [!ref.rep && 'os repasses', !ref.em && 'as emendas'].filter(Boolean).join(' e ');
    el.innerHTML = `<section class="bloco"><div class="bloco__top"><h2>Os 26 estados e o Distrito Federal</h2></div>
      <div class="seg" role="group" aria-label="Região" id="segReg"><button type="button" data-reg="">Todas as regiões</button>${REGIOES.map(r => `<button type="button" data-reg="${r}">${r}</button>`).join('')}</div>
      <div id="t" style="margin-top:18px"></div>
      <p class="nota">${faltam ? `<b>Nesta atualização faltam ${faltam}</b>: a fonte não respondeu. Veja a <a href="/dados">saúde dos dados</a>. ` : ''}Repasses de ${cheio}, o último ano completo. Emendas empenhadas em ${ref.ano}, até ${ref.em ? P.data(ref.em.ate) : '—'}; “sem município” é o que a fonte só liga ao estado. As emendas pagas já estão dentro dos repasses, então as colunas não se somam. Bandeiras: Wikimedia Commons, domínio público.</p>${F.fontes(ref, ['transferencias', 'empenhos', 'municipios', 'bolsa_familia'])}</section>`;
    const bts = [...el.querySelectorAll('[data-reg]')];
    let tab = null;
    const pinta = reg => {
      bts.forEach(b => b.setAttribute('aria-pressed', b.dataset.reg === reg));
      const ls = E.filter(e => !reg || e.regiao === reg);
      if (tab) { tab.redesenhar(ls); return; }
      tab = P.tabela('#t', { linhas: ls, nomeCsv: 'estados', ordenar: 'pop', dir: 'desc', limite: 27, contagem: n => `${num(n)} unidades da federação`,
        colunas: [{ id: 'nome', rot: 'Estado', html: e => `<span class="com-band">${P.bandeira(e.uf, 'band--fio')}${lEst(e.uf, e.nome)}</span>` }, { id: 'municipios', rot: 'Municípios', cls: 'n', ordem: 'desc', html: e => `<a href="/municipios?uf=${e.uf}">${num(e.municipios)}</a>` }, qtd('População', 'pop'), val('PIB por habitante', 'pibhab'),
          val('Repasses ao governo', 'rep', { html: e => R(e.rep) }), val('Repasses às prefeituras', 'rep_mun', { html: e => R(e.rep_mun) }), val('Às prefeituras, por habitante', 'hab'), val(`Emendas em ${ref.ano}, com município`, 'emp_ano', { html: e => R(e.emp_ano) }), val('Emendas sem município', 'emp_ano_sem', { html: e => R(e.emp_ano_sem) }), qtd('Famílias no Bolsa Família', 'bf')] });
    };
    bts.forEach(b => { b.onclick = () => { P.params({ regiao: b.dataset.reg }); pinta(b.dataset.reg); }; });
    pinta(REGIOES.includes(P.param('regiao')) ? P.param('regiao') : '');
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
