/* Dossiê: /dossie?estado=PE, ?municipio=2611606, ?parlamentar=camara-123 ou ?ministerio=saude. É o que a ficha tem de mais útil
   antes de uma viagem, de uma audiência ou de uma reunião, numa página A4 (duas, no caso das cidades) que se imprime, vira PDF ou sai como um arquivo HTML só. Os números vêm dos mesmos recortes
   e das mesmas contas das fichas: aqui só se escolhe o que cabe.
   A folha se ajusta sozinha (ajusta): a maior letra em que o essencial cabe; se nem na menor couber, saem as últimas linhas dos quadros
   compridos, com o resto somado; sobrando espaço, entram os quadros extras. A tela, o papel e o arquivo mostram a mesma folha.
   A cidade sai em duas folhas, com letra maior e mais espaço (d.paginas). Com &junto=1, é a parte de dados do dossiê de reunião
   (ferramentas/dossie e /admin): o parlamentar também vai em duas, e a última guarda lugar para as fontes do documento inteiro. */
(function () {
  'use strict';
  const { esc, json, data } = P, { n, R, Rx, pc, part, plural, soma } = Q;
  const cx = document.getElementById('dossie'), hoje = P.hojeISO(), JUNTO = P.param('junto') === '1';

  // ---------- peças da folha ----------
  const larg = (v, mx) => `style="width:${(100 * Math.max(0, Math.min(1, v / (mx || 1)))).toFixed(1)}%"`;
  // a barra numa célula: v de mx; cheio = a parte escura quando há duas
  const barra = (v, mx, cheio) => `<td class="d-b"><span>${v == null ? '' : cheio == null ? `<i ${larg(v, mx)}></i>` : `<i class="c" ${larg(v, mx)}></i><i ${larg(Math.min(cheio, v), mx)}></i>`}</span></td>`;
  const val = t => `<td class="d-n">${t}</td>`;
  const lin = (rot, txt, v, mx, cheio) => `<tr><td>${rot}</td>${barra(v, mx, cheio)}${val(txt)}</tr>`;
  const outros = (rot, txt) => `<tr><td colspan="2">${rot}</td>${val(txt)}</tr>`;   // a soma do resto não se compara com cada um: vai sem barra
  const item = (txt, sub, v) => `<tr><td>${txt}${sub ? `<small>${sub}</small>` : ''}</td>${v == null ? '' : val(v)}</tr>`;
  const def = (rot, txt, sub) => `<tr><th scope="row">${rot}</th><td>${txt}${sub ? `<small>${sub}</small>` : ''}</td></tr>`;
  // o cabeçalho: texto, [texto, colunas que ocupa] ou, para uma coluna de texto depois da primeira, { t: texto }
  const cab = (...cs) => `<tr>${cs.map((c, i) => `<th scope="col"${i && !c.t ? ' class="d-n"' : ''}${Array.isArray(c) ? ` colspan="${c[1]}"` : ''}>${c.t || (Array.isArray(c) ? c[0] : c)}</th>`).join('')}</tr>`;
  const sigla = s => s ? ` <em>${esc(part(s))}</em>` : '';
  const comPart = (nome, s) => `${nome}${s ? `, ${esc(part(s))}` : ''}`;
  const mi = v => n(v / 1e6, 1), mesCurto = m => `${T.mesAno(m).slice(0, 3)}. de ${Math.floor(m / 100)}`;
  const cheia = (l, k) => l.length <= k + 1 ? l.length : k;   // "Outros 1" ocupa a mesma linha que ele
  // a ementa que começa pela lista de leis alteradas diz primeiro para quê; o que saiu do meio fica marcado
  const enxuta = (t, k) => (t = String(t || '')).length <= k ? t : t.replace(/^((?:Altera|Acrescenta|Modifica|Acresce|Inclui|Dá nova|Insere|Revoga)\w*)\b.{12,}?(?:[,);–—"”-]|\d) ?(?=(?:para|a fim de|com o objetivo de|de modo a|com vistas a|visando) )/, '$1 … ');
  // o texto cortado numa palavra inteira
  const curto = (t, k) => { t = String(t || '').trim(); return t.length <= k ? t : t.slice(0, k).replace(/[\s,;:.]+\S*$/, '') + '…'; };

  /* um quadro: { t: título, s: linha de apoio, cab: cabeçalho, l: linhas, c: classe da tabela, k: com quantas linhas começa, min: a quantas pode
     chegar, resto: (quantas saíram, a partir de qual) → a linha que as soma, pe: nota, col: 0 ou 1 quando o lado é fixo, sai: ordem em que o quadro
     inteiro sai se nem assim couber (o maior sai primeiro), extra: só entra se sobrar espaço, largo: vai de lado a lado, em tantas tabelas,
     tom: a cor do assunto (dossie.css; sem ele, petróleo), par: dois quadros na mesma altura, um em cada lado (largo), pg: em que folha fica quando são duas } */
  const CASA = 'class="d-casa"';
  function reparte(l, nc) {
    const p = Math.ceil(l.length / nc), cs = []; let i = 0;
    for (let c = 0; c < nc; c++) { let f = Math.min(l.length, i + p); if (f < l.length && l[f - 1].includes(CASA)) f--; if (c === nc - 1) f = l.length; cs.push(l.slice(i, f)); i = f; }   // o nome do grupo não fica sozinho no pé da coluna
    return cs.filter(c => c.length);
  }
  function quadro(b, k, d = 'd-q') {
    if (b.par) return `<section class="d-q d-par">${b.par.map(x => quadro(x, x.l.length, 'd-s')).join('')}</section>`;
    const fora = b.l.length - k, ls = b.l.slice(0, k).concat(fora > 0 && b.resto ? [b.resto(fora, k)] : []);
    const tab = l => `<table${b.c ? ` class="${b.c}"` : ''}>${b.cab ? `<thead>${b.cab}</thead>` : ''}<tbody>${l.join('')}</tbody></table>`;
    return `<section class="${d}${b.tom ? ` tom-${b.tom}` : ''}"><h2>${b.t}</h2>${b.s ? `<p>${b.s}</p>` : ''}${!ls.length ? '' : b.largo ? `<div class="d-lado" style="--k:${b.largo}">${reparte(ls, b.largo).map(tab).join('')}</div>` : tab(ls)}${b.pe ? `<p class="d-pe">${b.pe}</p>` : ''}</section>`;
  }
  // número do alto: [rótulo, valor, nota, tom]. O comentário <!--fontes-->, como o <!--id--> em mostra(), diz a dossie/texto.js o que muda de lugar no dossiê de reunião
  const folha = (d, cols, largos) => `<div class="d-topo"><span>${d.tipo || esc(P.CFG.nome)}</span><span>${d.tipo ? `${esc(P.CFG.nome)}, ` : ''}${data(hoje)}</span></div>${d.alto || ''}${d.titulo ? `<h1 class="d-tit">${d.titulo}</h1>` : ''}
    ${d.nums && d.nums.length ? `<div class="d-nums" style="--k:${d.nums.length}">${d.nums.map(x => `<div${x[3] ? ` class="tom-${x[3]}"` : ''}>${x[0]}<b>${x[1]}</b>${x[2] || ''}</div>`).join('')}</div>` : ''}
    <div class="d-cols">${cols.map(c => `<div>${c.join('')}</div>`).join('')}</div>${largos.join('')}${d.fontes ? `<div class="d-fontes"><!--fontes-->${d.fontes}<!--/fontes--></div>` : ''}`;

  // ---------- caber em uma página ----------
  // a folha A4 sem as margens de estilo/dossie.css, em pixels de papel: 190 mm de largura e, dos 275 mm de altura, uma folga para o arredondamento de cada navegador
  const LARGURA = 718, ALTURA = 1012, LETRAS = [12, 11.5, 11, 10.5], ESPACOSA = [13, 12.5, 12, 11.5, 11, 10.5];
  // d.ar: folha espaçosa, com o que foi escolhido e mais nada; altura: quanto da página ela pode ocupar
  function ajusta(d, altura0 = ALTURA) {
    const B = d.quadros.filter(b => b && (b.l.length || b.s || b.pe)), todos = B.map((b, i) => i), sonda = document.createElement('div');
    sonda.className = `dossie d-sonda${d.ar ? ' d-ar' : ''}`; sonda.setAttribute('aria-hidden', 'true');
    document.body.append(sonda);
    const alt = el => el.getBoundingClientRect().height * LARGURA / sonda.getBoundingClientRect().width;   // serve em qualquer ampliação da tela
    const inicio = B.map(b => cheia(b.l, b.k || b.l.length)), minimo = i => Math.min(B[i].min == null ? inicio[i] : B[i].min, inicio[i]);
    // a altura de cada quadro com todas as linhas, a de cada linha e a do que é fixo, na letra px
    function mede(px) {
      sonda.style.setProperty('--px', px);
      const soltos = todos.filter(i => !B[i].largo), largos = todos.filter(i => B[i].largo), Q0 = {};
      sonda.innerHTML = folha(d, [soltos.map(i => quadro(B[i], B[i].l.length)), []], largos.map(i => quadro(B[i], B[i].l.length)));
      const qs = [...sonda.querySelectorAll('.d-q')];
      soltos.concat(largos).forEach((i, j) => { Q0[i] = { h: alt(qs[j]), l: [...qs[j].querySelectorAll('tbody tr')].map(alt) }; });
      return { px, q: Q0, fixo: alt(sonda) - soma(todos.map(i => [Q0[i].h]), 0) };
    }
    const altura = (m, i, k) => {
      const q = m.q[i], b = B[i];
      return k >= b.l.length ? q.h : q.h - q.l.slice(k).reduce((a, x) => a + x, 0) + (b.resto ? Math.min(...q.l) : 0);
    };
    // os quadros soltos nas duas colunas, na ordem em que vieram: das divisões possíveis, a de coluna mais alta menor
    function divide(m, dentro, ks) {
      const soltos = dentro.filter(i => !B[i].largo).sort((a, b) => a - b), largos = dentro.filter(i => B[i].largo), hs = soltos.map(i => altura(m, i, ks[i]));
      let melhor = null;
      for (let c = 0; c < 2 ** soltos.length; c++) {
        const lado = j => (c >> j) & 1;
        if (soltos.some((i, j) => B[i].col != null && B[i].col !== lado(j))) continue;
        const h = [0, 0]; hs.forEach((x, j) => { h[lado(j)] += x; });
        const nota = Math.max(...h) + soltos.reduce((a, i, j) => a + (lado(j) ? 0 : j * .02), 0);   // no empate, os primeiros quadros ficam à esquerda
        if (!melhor || nota < melhor.nota) melhor = { nota, h, cols: [0, 1].map(l => soltos.filter((i, j) => lado(j) === l)) };
      }
      return { ...melhor, largos, ks: ks.slice(), alto: m.fixo + Math.max(...melhor.h) + largos.reduce((a, i) => a + altura(m, i, ks[i]), 0) };
    }
    const nucleo = todos.filter(i => !B[i].extra), medidas = {};
    // tira linhas, sempre do quadro com mais folga na coluna mais alta, até caber; null se nem com todos no mínimo
    function corta(m, dentro, limite) {
      const ks = inicio.slice(), folga = i => ks[i] - minimo(i);
      let p = divide(m, dentro, ks);
      while (p.alto > limite) {
        const i = p.cols[p.h[0] >= p.h[1] ? 0 : 1].concat(p.largos).filter(x => folga(x) > 0).sort((a, b) => folga(b) - folga(a))[0];
        if (i == null) return null;
        ks[i] -= ks[i] === B[i].l.length && B[i].resto && folga(i) > 1 ? 2 : 1;   // a linha do resto entra no lugar de uma
        p = divide(m, dentro, ks);
      }
      return p;
    }
    function planeja(limite) {
      let m, p, dentro = nucleo;
      for (const px of d.ar ? ESPACOSA : LETRAS) { m = medidas[px] || (medidas[px] = mede(px)); if ((p = corta(m, dentro, limite))) break; }
      while (!p) {   // nem na menor letra: sai um quadro inteiro
        const sai = dentro.filter(x => B[x].sai).sort((a, b) => B[b].sai - B[a].sai)[0];
        if (sai == null) { p = divide(m, dentro, todos.map(minimo)); break; }
        dentro = dentro.filter(x => x !== sai); p = corta(m, dentro, limite);
      }
      const tenta = (quais, i, k) => { const ks = p.ks.slice(); ks[i] = k; const novo = divide(m, quais, ks); if (novo.alto > limite) return false; dentro = quais; p = novo; return true; };
      todos.filter(i => B[i].extra).forEach(i => { for (let k = inicio[i]; k >= minimo(i); k--) if (B[i].l.length - k !== 1 && tenta([...dentro, i], i, k)) return; });
      if (d.ar) return { ...p, px: m.px };
      // o espaço que sobra volta para as listas, uma linha por vez em cada uma
      for (let mudou = true; mudou;) { mudou = false; dentro.forEach(i => { const N = B[i].l.length, k = p.ks[i]; if (k < N && tenta(dentro, i, N - k <= 2 ? N : k + 1)) mudou = true; }); }
      return { ...p, px: m.px };
    }
    // a conta soma alturas; a folha montada é que decide
    let html, p, limite = altura0;
    for (let t = 0; t < 8; t++) {
      p = planeja(limite);
      const q = i => quadro(B[i], p.ks[i]);
      html = folha(d, p.cols.map(c => c.map(q)), p.largos.map(q));
      sonda.style.setProperty('--px', p.px); sonda.innerHTML = html;
      const passou = alt(sonda) - altura0;
      if (passou <= 0) break;
      limite -= Math.max(1, passou);
    }
    sonda.remove();
    return { px: p.px, html };
  }

  // ---------- o que o estado e a cidade têm em comum ----------
  function quemGovernaEstado(e) {
    const g = T.governador(e), a = g.atual;
    if (a) return [comPart(esc(a.nome), a.partido), g.mesmo ? `venceu no ${g.turno}º turno de 2026` : g.eleito && !g.empossado ? `${comPart(esc(g.eleito[0]), g.eleito[1])}, toma posse em ${data(g.posse)}` : esc(a.nota || '')];
    return g.eleito && [comPart(Q.lPar(g.eleito[3], g.eleito[0]), g.eleito[1]), g.empossado ? `no cargo desde ${data(g.posse)}` : `venceu no ${g.turno}º turno, posse em ${data(g.posse)}`];
  }
  // os senadores de hoje e, enquanto a eleição de 2026 não toma posse, os que ficam depois dela
  function senado(u, e) {
    const l = (u.banc || []).filter(b => b[3] === 'senado'), sp = e.senado_posse, nomes = xs => xs.map(x => `<span class="d-nq">${comPart(Q.lPar(x[0], x[1]), x[2])}</span>`).join('; ');
    const depois = sp && sp[1].map(x => [x[2], x[0], x[1]]), muda = depois && (depois.length !== l.length || depois.some(x => !l.some(b => b[0] === x[0])));
    return { hoje: l.length ? nomes(l) : '', depois: muda ? [data(sp[0]), nomes(depois)] : null };
  }
  // o que a eleição de 2026 decidiu, em uma palavra: vale até a posse da nova legislatura, quando o recorte deixa de trazer
  function em2027(t, casa) {
    return !t ? '' : /Câmara de 2027/.test(t) ? (casa === 'camara' ? 'segue' : 'Câmara') : /^Fora/.test(t) ? 'sai' : /^No Senado|para o Senado/.test(t) ? 'segue' : /suplente/.test(t) ? 'suplente' : /senador/.test(t) ? 'Senado'
      : /governador/.test(t) ? 'governo' : /estadual|distrital/.test(t) ? 'estadual' : /federal/.test(t) ? 'Câmara' : '';
  }
  const requisitos = k => k ? plural(k, 'requisito', 'requisitos') : 'nenhum';

  // as fontes que a folha usou, cada uma com a data que importa para ler o número, e o endereço de onde ela saiu
  function fontes(l, em, caminho) {
    const ls = l.filter(Boolean);
    const onde = `${P.CFG.endereco}${caminho}`;
    return `Fontes: ${ls.map(([nome, nota]) => [nome && `<b>${esc(nome)}</b>`, nota].filter(Boolean).join(', ')).join('; ')}.${em ? ` Dados coletados em ${data(em)}.` : ''} Só dado público. Emenda paga já está dentro dos repasses. Folha e método: <a href="${esc(caminho)}">${esc(onde.replace(/^https?:\/\//, ''))}</a>`;
  }
  const antiga = (ref, ids) => ids.map(k => (ref.fontes[k] || {}).atualizado_em).filter(Boolean).sort()[0];
  const PREFEITOS = 'prefeitos em exercício conferidos em cadastros federais, diários oficiais e imprensa';

  // ---------- viagem: o estado ----------
  async function doEstado(uf) {
    if (!P.UFS[uf]) throw Object.assign(new Error('não encontrado'), { ausente: 'estado/' });
    const [e, ref, nomes, u, le, comp, dica] = await Promise.all([json(`estado/${uf}.json`), json('municipios_ref.json'), json('nomes.json'), json(`uf/${uf}.json`), json(`estado_emendas/${uf}.json`).catch(() => ({ linhas: [] })), json('comparar.json'), json('parlamentares_dica.json').catch(() => null)]);
    const df = uf === 'DF', em = T.emendas(le.linhas, nomes), mun = u.mun.map(x => T.linhaObj(u.campos, x)), g = e.prog || {}, og = g.mcmv && g.mcmv.ogu, anos = ref.em && ref.em.anos, pac = ref.pac && g.pac;
    const j = ref.rep ? ref.rep.anos.indexOf(ref.rep.ano_cheio) : -1, rT = i => ((e.rep && e.rep.total[i]) || 0) + ((e.rep_mun && e.rep_mun.total[i]) || 0), emp = soma(em, 'emp'), pago = soma(em, 'pago'), falta = Math.max(0, emp - pago);
    const capital = comp.capitais.find(x => T.UF_DO_CODIGO[x[0].slice(0, 2)] === uf) || [], nMun = uf === 'PE' ? `${n(e.n_municipios - 1)} municípios e Fernando de Noronha` : plural(e.n_municipios, 'município', 'municípios');
    const semPart = mun.filter(m => !m.part && m.id !== T.NORONHA).length, gov = quemGovernaEstado(e), sen = senado(u, e), [pres] = T.noMandato((e.autoridades || {}).assembleia), CAsa = df ? 'Câmara Legislativa' : 'Assembleia';
    const cauc = ref.cauc && u.cauc, k = cauc && cauc.n > 1 ? cauc : null, doGov = ref.cauc && e.cauc, itensK = k ? Object.entries(k.itens) : [], nomeGov = df ? 'Governo do Distrito Federal' : 'Governo do estado';

    // a bancada, na ordem da ficha: os senadores e, depois, quem mais vota com o governo
    const cam = dica ? Object.fromEntries(dica.campos.map((c, i) => [c, i])) : {}, de = (id, c) => { const x = dica && dica.itens[id]; return x ? x[cam[c]] : null; }, saem = new Set((e.senado_posse || [])[2] || []);
    const banc = (u.banc || []).map(b => ({ id: b[0], nome: b[1], p: b[2], casa: b[3], g: de(b[0], 'governismo'), e: b[5] || 0, d: em2027(de(b[0], 'composicao_2027'), b[3]) || (saem.has(b[0]) ? 'sai' : '') }))
      .sort((a, b) => (b.casa === 'senado') - (a.casa === 'senado') || (b.g == null ? -1 : b.g) - (a.g == null ? -1 : a.g));
    // de lado a lado: até 20 nomes em duas colunas, com a barra; acima disso, em três ou quatro. Até a posse, a Câmara se divide entre quem segue e quem sai
    const nc = banc.length > 60 ? 4 : banc.length > 20 ? 3 : 2, tem27 = banc.some(x => x.d), posse = tem27 && e.senado_posse && data(e.senado_posse[0]), sig = x => esc(nc > 2 ? CURTAS[x.p] || part(x.p) : part(x.p));
    const vai = x => x.casa === 'senado' ? (x.d && x.d !== 'segue' ? `, ${x.d}` : '') : x.d && x.d !== 'segue' && x.d !== 'sai' ? `, ${x.d}` : '', grupo = (t, l) => l.length ? [`<tr ${CASA}><td colspan="4">${t}</td></tr>`, ...l.map(x => `<tr><td>${Q.lPar(x.id, x.nome)} <em>${sig(x)}${vai(x)}</em></td>${nc < 3 ? barra(x.g, 100) : ''}${val(x.g == null ? '–' : pc(x.g, 0))}${nc < 4 ? val(x.e ? mi(x.e) : '–') : ''}</tr>`)] : [];
    const dep = banc.filter(x => x.casa === 'camara'), segue = dep.filter(x => x.d === 'segue'), novos = tem27 ? (u.cand || []).filter(x => x[2] === 6 && x[3] === 1 && !x[5]) : [];
    const lista = [...grupo('Senado', banc.filter(x => x.casa === 'senado')), ...(tem27 ? [...grupo(plural(segue.length, 'deputado segue em 2027', 'deputados seguem em 2027'), segue), ...grupo(plural(dep.length - segue.length, 'deputado sai em fevereiro', 'deputados saem em fevereiro'), dep.filter(x => x.d !== 'segue'))] : grupo('Câmara', dep))];

    return {
      titulos: ['Quem governa e quem representa', 'Dinheiro federal e programas'], tipo: 'Dossiê de viagem', nome: e.nome, ficha: '/estado?uf=' + uf, caminho: '/dossie?estado=' + uf,
      alto: `<h1>${esc(e.nome)}</h1><p class="d-sub">${n(e.pop)} habitantes${df ? '' : `, ${nMun}. Capital: ${Q.lMun(capital[0], capital[1])}`}.</p>`,
      nums: [j >= 0 && rT(j) > 0 && [`Repasses da União em ${ref.rep.anos[j]}`, R(rT(j)), variacao(rT(j), rT(j - 1), ref.rep.anos[j - 1]), 'azul'], anos && emp > 0 && [`Emendas de ${anos[0]} a ${anos[anos.length - 1]}`, R(emp), `${R(pago)} já pagos`, 'ocre'],
        og && og.uh > 0 && ['Moradias por entregar', n(og.vigentes), 'Minha Casa, Minha Vida', 'verde'], ref.bf && g.bf && ['Bolsa Família', n(g.bf.familias), `famílias em ${mesCurto(ref.bf.meses[ref.bf.meses.length - 1])}`, 'ameixa']].filter(Boolean),
      quadros: [
        { t: 'Quem é quem', c: 'd-def', col: 0, l: [gov && def(df ? 'Governo do DF' : 'Governo do estado', ...gov), pres && def(CAsa, comPart(esc(pres.nome), pres.partido), 'na presidência'), sen.depois && def(`Senado a partir de ${sen.depois[0]}`, sen.depois[1])].filter(Boolean) },
        !df && { t: 'As maiores cidades', tom: 'azul', s: k ? 'Quem governa e quantos requisitos falta comprovar no CAUC' : 'Quem governa', c: 'd-cid', k: 6, min: 4, sai: 1,
          l: mun.slice().sort((a, b) => b.pop - a.pop).slice(0, 7).map(m => `<tr><td>${Q.lMun(m.id, m.nome)}</td><td>${T.governa(m)}</td>${k ? val((k.cidades[m.id] || []).length ? n(k.cidades[m.id].length) : 'nenhum') : ''}</tr>`) },
        !df && porPartido(mun.map(m => m.part), { t: 'Prefeituras por partido', tom: 'azul', s: `Partido atual de quem está no cargo${semPart ? `; ${n(semPart)} a confirmar` : ''}`, k: 6, min: 5, sai: 5 }),
        falta > 0 && { t: `Falta pagar <b>${Rx(falta)}</b> em emendas`, tom: 'ocre', pg: 1, s: `Já empenhadas para ${df ? 'o Distrito Federal' : 'o estado'} desde ${anos[0]}, por quem recebe`, sai: 2,
          l: (() => { const l = (e.em_destino || []).map(x => [DESTINO(df)[x[0]], Math.max(0, x[1] - x[2])]).filter(x => x[1] > 0).sort((a, b) => b[1] - a[1]); return l.map(x => lin(x[0], R(x[1]), x[1], l[0][1])); })() },
        k ? { t: k.com ? `<b>${n(k.com)}</b> das ${n(k.n)} prefeituras têm requisito fiscal a comprovar` : 'Requisitos fiscais: tudo comprovado nas prefeituras', tom: 'ameixa', pg: 1, s: `CAUC de ${data(ref.cauc.em)}${itensK.length ? '. Os mais comuns:' : '.'}`, k: 5, min: 3, sai: 3,
          l: itensK.slice(0, 6).map(([c, v]) => lin(esc(T.requisito(ref, c)), n(v), v, k.n)), pe: doGov ? `${nomeGov}: ${doGov.length ? `${requisitos(doGov.length)} a comprovar` : 'tudo comprovado'}.` : '' }
          : doGov && { t: doGov.length ? `${nomeGov}: <b>${requisitos(doGov.length)}</b> a comprovar` : `${nomeGov}: tudo comprovado`, tom: 'ameixa', pg: 1, s: `Requisitos fiscais no CAUC de ${data(ref.cauc.em)}`, c: 'd-lis', l: doGov.map(c => item(esc(T.requisito(ref, c)))) },
        lista.length && { t: 'A bancada no Congresso', s: `Voto igual à orientação do governo desde 2023${nc < 4 ? ' e emendas para o estado, em R$ milhões' : ''}`.replace('o estado', df ? 'o Distrito Federal' : 'o estado'), largo: nc, c: `d-banc d-banc--${nc}`, cab: cab('Parlamentar', nc < 3 ? ['com o governo', 2] : 'governo', ...(nc < 4 ? ['emendas'] : [])), l: lista,
          pe: novos.length > 20 ? `Outros ${n(novos.length)} eleitos chegam à Câmara${posse ? ` em ${posse}` : ''}; os nomes estão na ficha do estado.` : novos.length ? `Eleitos que chegam à Câmara${posse ? ` em ${posse}` : ''}: ${novos.map(x => `${Q.lPar(x[4], x[0])} <em>${esc(CURTAS[x[1]] || part(x[1]))}</em>`).join(', ')}.` : '' },
        pac && (() => { const t = T.tiposPac(pac, nomes), tot = ['municipios', 'outros'].map(c => pac[c] || [0, 0]); return { t: `Novo PAC: <b>${plural(tot[0][0] + tot[1][0], 'proposta', 'propostas')}</b>, ${R(tot[0][1] + tot[1][1])}`, tom: 'verde', pg: 1, s: 'Valor das propostas selecionadas, por tipo de obra', k: 4, min: 3, sai: 4, l: t.map(x => lin(esc(x.t), R(x.v), x.v, t[0].v)), resto: (q, i) => outros(`Outros ${q} tipos`, R(soma(t.slice(i), 'v'))) }; })(),
        em.length && porArea(em, anos), e.rep && j >= 0 && porTipo([e.rep, e.rep_mun], ref, j),
      ],
      fontes: l => fontes([['IBGE', ref.ibge.pop], ['TSE', 'eleições de 2024 e 2026'], !df && ['', PREFEITOS], ref.em && ['Portal da Transparência (CGU)', `empenhos até ${data(ref.em.ate)}`], ref.cauc && ['Tesouro Nacional', `CAUC de ${data(ref.cauc.em)}, que vale para as transferências voluntárias e não substitui o extrato do dia`],
        ['Câmara dos Deputados e Senado Federal', 'votações nominais do Plenário'], og && ['Ministério das Cidades', data(ref.mcmv.ogu)], g.bf && ['Ministério do Desenvolvimento e Assistência Social'], pac && ['Transferegov.br', 'Novo PAC']], antiga(ref, ['transferencias', 'empenhos', 'cauc', 'camara']), l),
    };
  }
  // na bancada em três colunas, o nome do partido mais comprido vai na forma curta
  const CURTAS = { REPUBLICANOS: 'Republ.', SOLIDARIEDADE: 'Solid.', 'UNIÃO': 'União', PODE: 'Pode', CIDADANIA: 'Cidad.' };
  const variacao = (a, b, ano) => (Q.variou(a, b, ano) || '').replace(/^, /, '');
  const DESTINO = df => ({ m: df ? 'Governo do DF, como município' : 'Prefeituras e fundos municipais', e: df ? 'Governo do DF, como estado' : 'Governo do estado', o: 'Entidades sem fins lucrativos', f: 'Executado pelo governo federal' });
  // quantos por partido, com os menores somados
  function porPartido(siglas, op) {
    const l = Q.porPartido(siglas), mx = (l[0] || [0, 1])[1];
    return { ...op, l: l.map(x => lin(esc(part(x[0])), n(x[1]), x[1], mx)), resto: (q, i) => outros(`Outros ${n(q)} partidos`, n(soma(l.slice(i), 1))) };
  }
  const agrupa = (l, chave) => { const o = {}; l.forEach(x => { const c = chave(x), a = o[c] || (o[c] = { c, x, emp: 0, pago: 0, n: 0 }); a.emp += x.emp; a.pago += x.pago; a.n++; }); return Object.values(o).sort((a, b) => b.emp - a.emp); };
  function porArea(em, anos) {
    const l = agrupa(em, x => x.area);
    return { t: 'Para que áreas foram as emendas', tom: 'ocre', pg: 1, s: `Empenhado de ${anos[0]} a ${anos[anos.length - 1]} e, em tom escuro, já pago`, extra: 1, k: 6, min: 3, l: l.map(a => lin(esc(a.c), R(a.emp), a.emp, l[0].emp, a.pago)),
      resto: (q, i) => outros(`Outras ${q} áreas`, R(soma(l.slice(i), 'emp'))) };
  }
  function porTipo(rs, ref, j, op = {}) {
    const o = {}; rs.filter(Boolean).forEach(r => r.blocos.forEach(([b, vs]) => { o[b] = (o[b] || 0) + (vs[j] || 0); }));
    const l = Object.entries(o).filter(x => x[1] > 0).sort((a, b) => b[1] - a[1]);
    return { t: `De onde vêm os <b>repasses</b> de ${ref.rep.anos[j]}`, tom: 'azul', pg: 1, s: 'O que a União pagou, por tipo de transferência', extra: 1, k: 6, min: 3, ...op, l: l.map(([b, v]) => lin(esc(T.nomeRepasse(ref, b)), R(v), v, l[0][1])), resto: (q, i) => outros(`Outros ${q} tipos`, R(soma(l.slice(i), 1))) };
  }

  // ---------- a cidade, em duas folhas ----------
  // o rosto pequeno, já dentro da página, para ir junto no arquivo: a foto da ficha ou o quadradinho da folha de candidatos do estado
  const imagem = src => new Promise(ok => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => ok(null); i.src = src; });
  async function rostos(l, uf) {
    const sem = new Set(uf.cand_sem_foto || []), varios = uf.cand_sem_foto && l.some(x => !x.c[4]) ? await imagem(`/recortes/fotos/cand/${uf.uf}.avif`) : null, K = Math.min(16, uf.cand.length);
    return Promise.all(l.map(async ({ c, i }) => {
      const img = c[4] ? Q.fotoPar(c[4]) && await imagem(Q.fotoPar(c[4])) : sem.has(i) ? null : varios; if (!img) return '';
      const t = c[4] ? Math.min(img.naturalWidth, img.naturalHeight) : img.naturalWidth / K, x = c[4] ? (img.naturalWidth - t) / 2 : (i % 16) * t, y = c[4] ? (img.naturalHeight - t) * .15 : Math.floor(i / 16) * t, cv = document.createElement('canvas');
      cv.width = cv.height = 88; cv.getContext('2d').drawImage(img, x, y, t, t, 0, 0, 88, 88); return cv.toDataURL('image/jpeg', .86);
    }));
  }
  const iniciais = nome => esc(nome.split(/\s+/).filter(x => x.length > 2).map(x => x[0]).slice(0, 2).join(''));
  const SIT26 = { 1: 'eleito', 2: 'suplente' };
  // uma eleição majoritária na cidade: quem o quadro destaca vem em cor, e os outros, em cinza
  const urna = (v, foco, quais) => quais.map(c => `<tr><td>${Q.lPar(c[3], c[0])}${sigla(c[1])}</td><td class="d-b"><span><i${c === foco ? '' : ' class="n"'} ${larg(c[2], v.total)}></i></span></td>${val(pc(100 * c[2] / v.total))}<td class="d-n d-ap">${n(c[2])}</td></tr>`);
  function presidente(m, e) {
    const v = m.v26 || {}, w = e.v26 || {}, lula = x => x && x.c.find(c => c[1] === 'PT'), pct = x => lula(x) && pc(100 * lula(x)[2] / x.total);
    const turno = (x, t) => { const l = lula(x); return l ? [`<tr ${CASA}><td colspan="4">${t}</td></tr>`, ...urna(x, l, [l, x.c.find(c => c !== l)].filter(Boolean).sort((a, b) => b[2] - a[2]))] : []; };
    const l = [...turno(v.presidente1, '1º turno'), ...turno(v.presidente2, '2º turno')], fim = pct(v.presidente2) ? ['2º', pct(v.presidente2)] : pct(v.presidente1) && ['1º', pct(v.presidente1)];
    return l.length && { t: `Presidente: <b>${fim[1]}</b> para Lula no ${fim[0]} turno`, s: 'Eleição de 2026 na cidade, parte dos votos em candidatos', col: 1, c: 'd-urna', l, pe: pct(w.presidente1) ? `No estado, Lula teve ${pct(w.presidente1)} no 1º turno${pct(w.presidente2) ? ` e ${pct(w.presidente2)} no 2º` : ''}.` : '' };
  }
  function governo26(m, e) {
    const v = m.v26 || {}, [x, y, t] = v.governador2 ? [v.governador2, (e.v26 || {}).governador2, 2] : [v.governador1, (e.v26 || {}).governador1, 1]; if (!x) return null;
    const l = x.c.filter((c, i) => i < 2 || c[2] >= .05 * x.total).slice(0, 3), p = l[0], el = y && y.c.find(c => c[4]);
    return { t: `Governador: <b>${pc(100 * p[2] / x.total)}</b> para ${esc(p[0])}`, s: `${t}º turno de 2026 na cidade${t === 1 && el ? ', que decidiu a eleição' : ''}`, tom: 'azul', col: 1, c: 'd-urna', l: urna(x, p, l), pe: el ? `No estado, ${esc(el[0])} venceu com ${pc(100 * el[2] / y.total)}.` : '' };
  }
  // a cidade ao lado do estado e do país, com o que o perfil da ficha já mostra
  function compara(m, u, e, ref) {
    const r = ref.perfil, p = m.perfil, U = u.perfil || e.perfil, br = r && r.br; if (!r || !p || !p.n) return null;
    const I = r.indicadores, v = (o, k) => o && o.n ? o.n[I.indexOf(k)] : null, ult = l => { for (let i = (l || []).length - 1; i >= 0; i--) if (l[i] != null) return i; return -1; }, um = (rot, vs, f) => vs[0] == null ? null : `<tr><td>${rot}</td>${vs.map((x, i) => `<td class="d-n${i ? ' d-ap' : ''}">${x == null ? '–' : f(x)}</td>`).join('')}</tr>`;
    const rs = x => `R$ ${n(x)}`, tres = k => [v(p, k), v(U, k), v(br, k)], ai = ult(p.ai), iv = ult(p.nv), obito = o => o && o.nv && o.ob && o.nv[iv] ? 1000 * o.ob[iv] / o.nv[iv] : null;
    const l = [m.pib && um(`PIB por habitante, ${ref.ibge.pib}`, [m.pib / m.pop, e.pib && e.pib / e.pop, ref.ibge.pib_hab], rs), um(`Renda por pessoa ao mês, ${r.censo}`, tres('renda'), rs), um(`Casas com água da rede, ${r.censo}`, tres('agua'), pc), um(`Casas com esgoto na rede, ${r.censo}`, tres('esg_rede'), pc), um(`Sabem ler e escrever, ${r.censo}`, tres('alfab'), pc),
      ai >= 0 && um(`Ideb, anos iniciais, ${r.ideb[ai]}`, [p.ai[ai], (e.perfil || {}).ai && e.perfil.ai[ai], br.ai && br.ai[ai]], x => n(x / 10, 1)), iv >= 0 && p.nv[iv] >= 100 && um(`Mortes de bebês por mil nascidos, ${r.saude[iv]}`, [obito(p), obito(U), obito(br)], x => n(x, 1))].filter(Boolean);
    return l.length > 2 && { t: 'A cidade <b>em comparação</b>', tom: 'verde', c: 'd-comp', largo: 1, cab: cab('', 'cidade', 'estado', 'Brasil'), l };
  }
  async function doMunicipio(id) {
    const m = await json(`municipio/${id}.json`);
    const [ref, nomes, u, e, dica] = await Promise.all([json('municipios_ref.json'), json('nomes.json'), json(`uf/${m.uf}.json`), json(`estado/${m.uf}.json`), json('parlamentares_dica.json').catch(() => null)]);
    const sem = T.SEM_PREFEITO[id], em = T.emendas(m.emd || [], nomes), g = m.prog || {}, og = g.mcmv && g.mcmv.ogu, anos = ref.em && ref.em.anos, pac = ref.pac && g.pac, c = m.no_cargo || {}, p = m.prefeito || {};
    const j = ref.rep ? ref.rep.anos.indexOf(ref.rep.ano_cheio) : -1, rep = m.rep && j >= 0 && m.rep.total[j] > 0 ? m.rep : null, emp = soma(em, 'emp'), pago = soma(em, 'pago');
    const [rot, nome, partido, frase] = T.quemGoverna(m), gov = quemGovernaEstado(e), sen = senado(u, e), [pres] = T.noMandato(m.presidente_camara), ver = Q.porPartido((m.vereadores || []).map(v => v[1]));
    // só quem se elegeu em 2024 e está no cargo tem o vice da chapa: nos outros casos, foi o vice que assumiu, ou não se sabe
    const vice = p.vice && (c.situacao === 'eleito' || c.situacao === 'suplementar') ? comPart(esc(P.nomeProprio(p.vice)), p.vice_partido) : '';
    const aberto = em.filter(x => x.dest === 'm' && x.falta > 1000).sort((a, b) => b.falta - a.falta), autores = agrupa(em, x => x.autor);
    const cam = dica ? Object.fromEntries(dica.campos.map((x, i) => [x, i])) : {}, voto = pid => { const x = pid && dica && dica.itens[pid]; return x && x[cam.governismo] != null ? pc(x[cam.governismo], 0) : ''; }, daqui = pid => soma(em.filter(x => pid && x.pid === pid), 'emp');
    const porEntregar = ((g.mcmv || {}).lista || []).map(x => ({ nome: x[0], tipo: x[1], falta: (x[3] || 0) - (x[4] || 0), sit: x[2], uh: x[3] })).filter(x => x.falta > 0 && !/^Conclu/.test(x.sit)).sort((a, b) => b.falta - a.falta), propostas = ((pac || {}).lista || []).filter(x => !x[6] && x[4]);
    const cauc = ref.cauc && m.cauc, k = ref.cauc && u.cauc;
    // os três mais votados de cada Casa, eleitos ou não, com o rosto ao lado
    const tres = v => ((v || {}).l || []).slice(0, 3).map(([i, vt]) => ({ i, c: u.cand[i], v: vt, total: v.total })), fed = tres(m.fed), est = tres(m.est), fotos = await rostos([...fed, ...est], u);
    const votado = (x, foto) => { const [nm, sg, , sit, pid] = x.c, s = daqui(pid), gv = voto(pid); return `<tr><td class="d-ros">${foto ? `<img src="${foto}" alt="" width="36" height="36">` : `<span aria-hidden="true">${iniciais(nm)}</span>`}</td><td>${Q.lPar(pid, nm)}${sigla(sg)}<small>${[P.maiuscula(SIT26[sit] || 'não eleito'), gv && `votou com o governo em ${gv}`, s && `${R(s)} em emendas à cidade`].filter(Boolean).join('; ')}</small></td>${val(`${n(x.v)}<small>${pc(100 * x.v / x.total)}</small>`)}</tr>`; };
    const deputados = (t, l, de, tom) => l.length && { t, s: 'Os mais votados na cidade em 2026', tom, c: 'd-vot', l: l.map((x, i) => votado(x, fotos[de + i])) };
    const votados = [deputados('Deputados <b>federais</b>', fed, 0, 'ameixa'), deputados('Deputados <b>estaduais</b>', est, fed.length, 'ocre')].filter(Boolean);

    return {
      tipo: '', nome: `${m.nome} (${m.uf})`, ficha: '/municipio?id=' + id, caminho: '/dossie?municipio=' + id,
      alto: `<h1>${esc(m.nome)}</h1><p class="d-sub">${m.capital && !sem ? `Capital ${P.deUf(m.uf)}` : `${esc(m.uf_nome)}${m.imediata && m.imediata !== m.nome ? `, região de ${esc(m.imediata)}` : ''}`}. ${n(m.pop)} habitantes.</p>`,
      paginas: [
        { ar: 1, titulo: 'Quem governa e como a cidade votou',
          quadros: [
            { t: 'Quem é quem', c: 'd-def', col: 0, l: [def(esc(rot), comPart(esc(nome), partido), frase), vice && def('Vice', vice), pres && def('Câmara Municipal', comPart(esc(pres.nome), pres.partido), 'na presidência'), ver.length && def(pres ? 'Vereadores' : 'Câmara Municipal', `${n(m.vereadores.length)} vereadores`, `${ver.slice(0, cheia(ver, 6)).map(x => `${esc(part(x[0]))} ${n(x[1])}`).join(', ')}${ver.length > 7 ? ` e outros ${n(soma(ver.slice(6), 1))} de ${n(ver.length - 6)} partidos` : ''}`),
              gov && !sem && def('Governo do estado', ...gov), sen.depois ? def(`Senado a partir de ${sen.depois[0]}`, sen.depois[1]) : sen.hoje && def('Senado', sen.hoje)].filter(Boolean) },
            cauc && { t: cauc.length ? `<b>${P.maiuscula(requisitos(cauc.length))}</b> ${cauc.length === 1 ? 'fiscal' : 'fiscais'} a comprovar no CAUC` : 'Requisitos fiscais: <b>tudo comprovado</b> no CAUC', s: `Situação da prefeitura em ${data(ref.cauc.em)}. No estado, ${n(k.com)} das ${n(k.n)} prefeituras têm ao menos um.`, tom: 'ameixa', col: 0, c: 'd-lis', k: 3, min: 2, l: cauc.map(x => item(esc(T.requisito(ref, x)))), resto: q => item(`Mais ${n(q)}, na ficha`),
              pe: `Vale para as transferências voluntárias; emenda individual ou de bancada não depende disso.${cauc.length ? T.dispensa65(m.pop) : ''}` },
            presidente(m, e), governo26(m, e), votados.length && { par: votados, l: [1], largo: 2 }, compara(m, u, e, ref),
          ] },
        { ar: 1, titulo: 'Dinheiro federal e programas',
          nums: [rep && [`Repasses de ${ref.rep.anos[j]}`, R(rep.total[j]), variacao(rep.total[j], rep.total[j - 1], ref.rep.anos[j - 1]), 'azul'], anos && emp > 0 && [`Emendas de ${anos[0]} a ${anos[anos.length - 1]}`, R(emp), `${R(pago)} já pagos`, 'ocre'],
            og && og.uh > 0 && [...(og.vigentes > 0 ? ['Moradias por entregar', n(og.vigentes)] : ['Moradias entregues', n(og.entregues)]), 'Minha Casa, Minha Vida', 'verde'], ref.bf && g.bf && ['Bolsa Família', n(g.bf.familias), `famílias em ${mesCurto(ref.bf.meses[ref.bf.meses.length - 1])}`, 'ameixa']].filter(Boolean),
          quadros: [
            aberto.length ? { t: `Falta pagar <b>${Rx(soma(aberto, 'falta'))}</b> em emendas à prefeitura`, s: plural(aberto.length, 'emenda empenhada e ainda não paga por inteiro', 'emendas empenhadas e ainda não pagas por inteiro'), tom: 'ocre', col: 0, c: 'd-lis', k: 4, min: 3, l: aberto.map(x => item(esc(x.acao), `${Q.lPar(x.pid, x.autor)}${x.part ? `, ${esc(part(x.part))}` : ''}, ${x.ano}`, R(x.falta))), resto: (q, i) => item(`Outras ${n(q)} emendas`, '', R(soma(aberto.slice(i), 'falta'))) }
              : emp > 0 && { t: 'Nada por pagar em emendas à prefeitura', s: `Entre as empenhadas desde ${anos[0]}`, tom: 'ocre', col: 0, l: [], pe: '' },
            autores.length && { t: 'Quem mais mandou emendas', s: `Empenhado de ${anos[0]} a ${anos[anos.length - 1]} e, em tom escuro, já pago`, tom: 'ocre', col: 1, k: 4, min: 3, sai: 4, l: autores.map(a => lin(`${Q.lPar(a.x.pid, a.c)}${sigla(a.x.part)}`, R(a.emp), a.emp, autores[0].emp, a.pago)), resto: (q, i) => outros(`Outros ${n(q)} autores`, R(soma(autores.slice(i), 'emp'))) },
            rep && porTipo([rep], ref, j, { extra: 0, k: 4, min: 3, sai: 7, tom: 'azul', col: 1 }),
            pac && propostas.length && { t: `Novo PAC: <b>${plural(pac.n, 'proposta', 'propostas')}</b>, ${R(pac.valor)}`, s: 'Da prefeitura, já selecionadas. É o valor da proposta, não do que foi pago', tom: 'verde', col: 1, c: 'd-lis', k: 3, min: 2, sai: 5, l: propostas.map(x => item(esc(T.nomePac(x[1])), '', R(x[4]))), resto: (q, i) => item(`Outras ${n(q)} propostas`, '', R(soma(propostas.slice(i), 4))) },
            porEntregar.length && { t: `<b>${n(soma(porEntregar, 'falta'))}</b> moradias por entregar`, s: 'Minha Casa, Minha Vida com recursos do orçamento, por empreendimento', tom: 'verde', col: 0, c: 'd-lis', k: 3, min: 2, sai: 6, l: porEntregar.map(x => item(esc(P.nomeProprio(x.nome)), `${x.tipo ? `${esc(P.maiuscula(x.tipo.toLowerCase()))}, ` : ''}${n(x.uh)} contratadas`, n(x.falta))), resto: (q, i) => item(`Outros ${n(q)} empreendimentos`, '', n(soma(porEntregar.slice(i), 'falta'))) },
          ] }],
      fontes: l => fontes([['IBGE', `população de ${ref.ibge.pop} e Censo de ${ref.ibge.censo}`], ['TSE', 'eleições de 2024 e 2026'], !sem && ['', PREFEITOS], ['Inep e Ministério da Saúde', 'Ideb e nascimentos'], ref.em && ['Portal da Transparência (CGU)', `empenhos até ${data(ref.em.ate)}`], cauc && ['Tesouro Nacional', `CAUC de ${data(ref.cauc.em)}, que vale para as transferências voluntárias e não substitui o extrato do dia`], dica && ['Câmara dos Deputados', 'votações nominais do Plenário'],
        og && ['Ministério das Cidades', data(ref.mcmv.ogu)], g.bf && ['Ministério do Desenvolvimento e Assistência Social'], pac && ['Transferegov.br', 'Novo PAC']], antiga(ref, ['transferencias', 'empenhos', 'cauc']), l),
    };
  }

  // ---------- audiência: o parlamentar ----------
  async function doParlamentar(id) {
    const p = await json(`parlamentar/${id}.json`), camara = p.casa === 'camara', casa = camara ? 'Câmara' : 'Senado', f = p.sexo === 'F';
    const [idx, cid, votos, D] = await Promise.all([json('parlamentares.json'), json(`parlamentar_mun/${id}.json`).catch(() => null), PP.todosOsVotos(p).catch(() => null), TM.carrega().catch(() => null)]);
    const g = p.governismo || {}, gp = p.governismo_partido || {}, par = p.participacao || {}, e = p.emendas && p.emendas.anos.length ? p.emendas : null, des = p.desfecho || {}, cargos = PP.cargos(p), eu = idx.parlamentares.find(x => x.id === id) || {};
    const orientados = votos ? votos[1].filter(v => (v.og === 'S' || v.og === 'N') && PP.REGISTRADO(v.voto)) : [], temas = D && orientados.length ? TM.daPessoa(D, p, orientados).sort((a, b) => b.v - a.v) : [];
    // do que trata cada projeto: o resumo aprovado ou, sem ele, a ementa oficial
    const PESO = { norma: 0, aprovada: 1 }, interna = a => /^P(RC|RS|RN|DL|DN|DS)/.test(a.chave), projetos = (p.autorias || []).slice().sort((a, b) => (PESO[a.desfecho] ?? 2) - (PESO[b.desfecho] ?? 2) || interna(a) - interna(b) || b.primeiro - a.primeiro || String(b.data).localeCompare(a.data)).slice(0, 7);
    const contra = orientados.filter(v => v.voto !== v.og).sort((a, b) => b.data.localeCompare(a.data)), novos = [...new Map(contra.map(v => [v.prop || v.id, v])).values()].slice(0, 5), relata = (p.relatorias || []).filter(r => r.grupo === 'agora').slice(0, 5);
    const res = Object.fromEntries(await Promise.all([...new Set([...projetos, ...relata].map(x => x.chave).concat(novos.map(v => v.prop)).filter(Boolean))].map(async k => [k, ((await P.resumoCompleto(k).catch(() => null)) || {}).dica])));
    // o recorte guarda só o começo da ementa comprida; sem resumo, ela vem inteira da ficha da proposição
    await Promise.all([...projetos, ...relata].filter(x => x.chave && !res[x.chave] && /…$/.test(x.ementa || '')).map(async x => { const f = await P.proposicaoDaBase(x.chave); if (f && f.ementa) x.ementa = f.ementa; }));
    const trata = (k, ementa, tam = 130) => esc(curto(res[k] || enxuta(ementa, tam), tam)), sit = a => a.situacao ? P.frase(a.situacao) : (PP.DESFECHOS.find(d => d.id === a.desfecho) || {}).curto || '';
    const temV = cid && cid.votos && cid.linhas.some(l => l[1]), cidades = cid ? cid.linhas.slice().sort((a, b) => temV ? (b[1] || 0) - (a[1] || 0) : (b[3] || 0) - (a[3] || 0)).filter(l => temV ? l[1] : l[3]).slice(0, 8) : [];
    const com = (p.comissoes || []).slice().sort((a, b) => (b.cargo !== 'Suplente') - (a.cargo !== 'Suplente')), areas = e ? e.areas || [] : [], falta = e ? PP.faltaEm(e) : 0, anosE = e && [e.anos[0][0], e.anos[e.anos.length - 1][0]], pago = e ? e.anos.reduce((a, x) => a + x[4] + x[5], 0) : 0;
    const anos = d => { const [a, b] = [d.split('-').map(Number), hoje.split('-').map(Number)]; return b[0] - a[0] - (b[1] < a[1] || (b[1] === a[1] && b[2] < a[2]) ? 1 : 0); }, traj = ((p.trajetoria || {}).c || []).filter(c => c[5] === 'e').slice().reverse();
    const RUIM = !p.em_exercicio ? (f ? 'Fora de exercício' : 'Fora de exercício') : '';

    return {
      titulos: ['Votos e base', 'Emendas e projetos'], tipo: 'Dossiê de audiência', nome: p.nome, ficha: '/parlamentar?id=' + encodeURIComponent(id), caminho: '/dossie?parlamentar=' + encodeURIComponent(id),
      alto: `<div class="d-pes">${Q.fotoPar(id) ? `<img src="${esc(Q.fotoPar(id))}" alt="Foto oficial de ${esc(p.nome)}" width="64" height="85">` : ''}<div><h1>${esc(p.nome)}</h1><p class="d-sub">${esc(PP.cargoDe(p))}, ${p.partido ? esc(part(p.partido)) : 'sem partido'}${P.UFS[p.uf] ? ` ${P.deUf(p.uf)}` : ''}.${RUIM ? ` ${RUIM}.` : ''}</p></div></div>`,
      nums: [g.votos > 0 && ['Voto com o governo', pc(g.taxa), gp.taxa != null ? `a bancada ${esc(Q.doPart(p.partido))}, ${pc(gp.taxa)}` : `em ${plural(g.votos, 'votação', 'votações')}`], par.votacoes > 0 && ['Participou das votações', pc(par.taxa), `${n(par.votou)} de ${n(par.votacoes)}`, 'verde'],
        e && [`Emendas de ${anosE[0] === anosE[1] ? anosE[0] : anosE.join(' a ')}`, R(soma(e.anos, 2)), `${R(pago)} já pagos`, 'ocre'], ['Projetos de autoria', n(p.n_autorias || 0), des.norma ? `${n(des.norma)} ${des.norma === 1 ? 'virou norma' : 'viraram norma'}` : `${n(p.n_primeiro_autor || 0)} como ${f ? 'primeira autora' : 'primeiro autor'}`, 'azul']].filter(Boolean),
      quadros: [
        { t: 'Quem é', c: 'd-def', col: 0, l: [cargos.length && def(camara ? 'Na Câmara' : 'No Senado', cargos.slice(0, 3).map((c, i) => esc(i ? PP.minusc(c.rot) : c.rot)).join('; ')), PP.em2027(p) && def('Em 2027', PP.em2027(p)), p.nascimento && def('Nascimento', `${data(p.nascimento)}, ${n(anos(p.nascimento))} anos`, esc(p.naturalidade || '')), p.email && def('E-mail', esc(p.email))].filter(Boolean) },
        temas.length > 1 && { t: '<b>Voto com o governo</b>, por tema', s: `Ao lado, a bancada ${esc(Q.doPart(p.partido))} e ${camara ? 'a Câmara' : 'o Senado'}, nos temas em que mais votou`, c: 'd-banc', k: 12, min: 8, sai: 5, cab: cab('Tema', [esc(f ? 'ela' : 'ele'), 2], 'bancada', casa),
          l: temas.map(x => `<tr><td>${esc(x.nome)}</td>${barra(x.x, 100)}${val(pc(x.x, 0))}${x.outros.map(v => `<td class="d-n d-ap">${v == null ? '–' : pc(v, 0)}</td>`).join('')}</tr>`) },
        com.length && { t: 'Comissões', tom: 'azul', s: 'Onde tem vaga hoje', c: 'd-lis', k: 6, min: 3, sai: 4, l: com.map(c => `<tr><td>${esc(c.nome || c.sigla)}</td><td class="d-n d-ap">${esc(c.cargo || '')}</td></tr>`), resto: q => item(`Mais ${n(q)}, na ficha`) },
        cidades.length && { t: temV ? 'Cidades com mais <b>votos</b>' : 'Cidades com mais <b>emendas</b>', tom: 'verde', s: temV ? 'Votos em 2026, parte dos votos válidos da cidade e emendas desde 2023' : 'Empenhado desde 2023', c: 'd-banc', k: 6, min: 4, sai: 3, cab: temV ? cab('Cidade', ['votos', 2], 'emendas') : cab('Cidade', 'emendas'),
          l: cidades.map(l => `<tr><td>${Q.lMun(l[0], cid.nomes[l[0]][0])}</td>${temV ? `${val(n(l[1]))}<td class="d-n d-ap">${pc(100 * l[1] / l[2])}</td>` : ''}${val(l[3] ? R(l[3]) : '–')}</tr>`) },
        areas.length && { t: falta > 1e4 ? `Falta pagar <b>${Rx(falta)}</b> das emendas` : 'Para que áreas foram as emendas', tom: 'ocre', pg: 1, s: `Empenhado de ${anosE.join(' a ')}, por área, e, em tom escuro, já pago`, k: 6, min: 3, sai: 2, l: areas.map(a => lin(esc(a[0]), R(a[1]), a[1], areas[0][1], a[2])), resto: (q, i) => outros(`Outras ${q} áreas`, R(soma(areas.slice(i), 1))) },
        relata.length && { t: `${f ? 'Relatora' : 'Relator'} agora de ${eu.nr ? plural(eu.nr, 'projeto', 'projetos') : 'projetos'}`, tom: 'ameixa', pg: 1, c: 'd-lis', k: 3, min: 2, sai: 6, l: relata.map(r => item(`${P.lProp(r.chave)}${r.orgao ? ` <em>${esc(r.orgao)}</em>` : ''}`, trata(r.chave, r.ementa))) },
        projetos.length && { t: '<b>Projetos</b> de autoria', tom: 'azul', pg: 1, s: 'Primeiro os que viraram norma ou foram aprovados e, depois, os mais novos', c: 'd-lis', k: 5, min: 2, sai: 1, l: projetos.map(a => item(`${P.lProp(a.chave)} <em>${esc(curto(sit(a), 60))}</em>`, trata(a.chave, a.ementa))) },
        novos.length && { t: 'Últimos votos <b>contra</b> a orientação do governo', pg: 1, s: `${plural(contra.length, 'voto', 'votos')} em ${plural(orientados.length, 'votação', 'votações')} com orientação`, extra: 1, c: 'd-lis', k: 4, min: 2, l: novos.map(v => item(`${P.lVot(v.id, v.rot)} <em>${data(v.data)}</em>`, trata(v.prop, v.ementa || v.desc, 110))) },
        traj.length && { t: 'Mandatos pelo voto', tom: 'verde', pg: 1, extra: 1, c: 'd-lis', k: 6, min: 2, l: traj.map(c => `<tr><td>${c[0]}: ${esc(PP.vira(p, c[1]))}${c[2] ? `, ${esc(c[2])}` : ''}${c[4] ? ` <em>${esc(part(c[4]))}</em>` : ''}</td>${val(c[6] ? `${n(c[6])} votos` : '')}</tr>`) },
      ],
      fontes: l => fontes([[(p.fonte.fontes || []).join(' e '), 'cadastro, comissões, projetos e votações nominais do Plenário'], ['TSE', 'eleições de 1994 a 2026'], e && ['Portal da Transparência (CGU)', `emendas individuais${cid && cid.ate ? `, empenhos por cidade até ${data(cid.ate)}` : ''}`]], p.fonte.atualizado_em, l).replace(' Emenda paga já está dentro dos repasses.', ' Votos e emendas aparecem lado a lado, sem conta que junte os dois.'),
    };
  }

  // ---------- reunião ou entrevista: o ministério ----------
  async function doMinisterio(slug) {
    const [d, RES, D] = await Promise.all([json(`governo/${slug}.json`), P.resumosDe('governo'), TM.carrega().catch(() => null)]);
    const a = d.ano, o = d.orc[a], e = d.em[a], cn = d.cn, t = d.titular, x = d.anuncio, c = d.nconv[a] || [0, 0], coleta = String(d.fontes.ind.atualizado_em).slice(0, 10), temas = d.temas.map(k => esc(k[1])).join('; ');
    const lv = o && GV.livre(o.cat), pago = (v, tot) => v > 0 ? `${GV.fatia(v, tot)} já pagos` : 'nada pago ainda', cat = o ? Object.entries(GV.CATEGORIAS).filter(([k]) => o.cat[k] && o.cat[k][0] > 0) : [], maior = cat.length && Math.max(...cat.map(([k]) => o.cat[k][0]));
    const trata = (k, ementa, tam = 120) => esc(curto(RES[k] || enxuta(ementa, tam), tam)), autor = i => { const y = d.autores[i] || {}; return `${Q.lPar(y.pid, y.n || 'Autor não informado')}${y.t === 'parlamentar' ? sigla(y.partido) : ''}`; };
    const resto = i => outros('Os outros programas', R(lv[0] - soma(o.livre.slice(0, i), 1))), livres = o ? o.livre.filter(y => y[1] >= .01 * lv[0]) : [], temMais = o && lv[0] - soma(livres, 1) > 0;
    const espera = d.ind.filter(y => y.sit === 'espera').sort((y, z) => y.data.localeCompare(z.data)), v = d.divide, conta = i => { const k = {}; d.conv.forEach(g => g.q.forEach(p => { if (p[i]) k[p[i]] = (k[p[i]] || 0) + 1; })); return Object.entries(k).sort((y, z) => z[1] - y[1]); };
    const porP = conta(5), porSit = conta(9), novo = g => g.q.slice().sort((y, z) => z[2].localeCompare(y[2]))[0], ligadas = d.ligadas.map(y => y[1] || y[0]);
    // o prazo de cada medida provisória e de cada projeto à espera de sanção e, depois, os vetos que o Congresso ainda não votou
    const prazo = ([tipo, chave, rot, fim, , apelido, ementa]) => item(`${P.lProp(chave, rot)} <em>${tipo === 'mp' ? 'fim da validade' : 'sanção ou veto'}</em>`, apelido ? esc(apelido) : trata(chave, ementa), fim ? data(fim) : 'sem data');
    const veto = ([, , rot, , , assunto, ementa, tranca, url]) => item(`${url ? `<a href="${esc(url)}">${esc(rot)}</a>` : esc(rot)}${tranca ? ' <em>tranca a pauta</em>' : ''}`, esc(curto(assunto || ementa, 120)));
    const casas = ['camara', 'senado'], voto = (casa, k) => { const s = D && TM.soma(D.casas[casa].temas[k] || {}); return s && s.v ? pc(s.x, 0) : '–'; };
    // o que o Congresso espera da pasta e, no último ano que a agenda oficial cobre, quem o ministro recebeu e para onde foi
    const [esperam, vencidos] = GV.abertos(d.ric.grupos), ag = d.ano_ag, rec = d.agenda[ag], via = d.viagens[ag];
    const contato = [Object.keys(d.ric.anos).length && def('Respostas à espera', plural(esperam, 'requerimento', 'requerimentos'), vencidos ? `${n(vencidos)} com o prazo vencido` : esperam ? 'no prazo' : ''),
      rec && def(`Recebeu em ${ag}`, plural(rec[1], 'parlamentar', 'parlamentares'), `em ${plural(rec[0], 'reunião', 'reuniões')}`),
      via && def(`Viajou em ${ag}`, plural(via[0], 'vez', 'vezes'), [via[1] && plural(via[1], 'estado', 'estados'), via[2] && plural(via[2], 'país', 'países')].filter(Boolean).join(' e '))].filter(Boolean);

    return {
      titulos: ['Quem dirige e com que dinheiro', 'No Congresso'], tipo: 'Dossiê de reunião', nome: d.nome, ficha: '/ministerio?id=' + slug, caminho: '/dossie?ministerio=' + slug,
      alto: `<h1>${esc(d.nome)}</h1><p class="d-sub">${v ? (v.parte ? `Saiu do ministério ${esc(v.com)} em ${data(v.em)}. O orçamento soma os órgãos que vieram para cá.` : `Em ${data(v.em)}, parte da pasta virou o ministério ${esc(v.com)}.`) : d.orc_em ? `Sem orçamento próprio na lei: as despesas ficam no da ${esc(d.orc_em)}.` : temas ? `No Congresso: ${temas}.` : esc(d.sigla)}</p>`,
      nums: [o && [`Orçamento de ${a}`, R(o.t[0]), pago(o.t[2], o.t[0]), 'azul'], lv && lv[0] > 0 && ['Dinheiro livre', R(lv[0]), `${GV.fatia(lv[0], o.t[0])} do orçamento`, 'verde'], e && [`Emendas de ${a}`, R(e.t[1]), `empenhados, ${pago(e.t[2], e.t[1])}`, 'ocre'],
        d.conv.length && ['Convocações pedidas', n(c[0]), `em ${a}${c[1] ? `, sobre ${plural(c[1], 'assunto', 'assuntos')}` : ''}`], d.conv.length && !o && [`Desde ${d.anos[0]}`, n(GV.conta(d.conv)), `sobre ${plural(d.conv.length, 'assunto', 'assuntos')}`]].filter(Boolean),
      quadros: [
        { t: 'Quem é quem', c: 'd-def', col: 0, l: [t && def('À frente', `${Q.lPar(t.pid, t.nome)}${t.interino ? ', interinamente' : ''}`, `${t.desde ? `desde ${data(t.desde)}` : ''}${x && x.fica ? `${t.desde ? '; ' : ''}continua depois de ${data(x.assume)}` : ''}`), x && !x.fica && def(GV.passou(x) ? 'Posse marcada' : `A partir de ${data(x.assume)}`, Q.lPar(x.pid, x.nome), `${GV.passou(x) ? `para ${data(x.assume)}, no ` : ''}anúncio de ${data(x.data)}`),
          ligadas.length && def('Órgãos ligados', ligadas.length > 14 ? `${n(ligadas.length)}, na ficha` : ligadas.map(y => `<span class="d-nq">${esc(y)}</span>`).join(', '))].filter(Boolean) },
        contato.length && { t: 'Com o Congresso', tom: 'azul', c: 'd-def', col: 0, sai: 6, l: contato },
        o && { t: `Orçamento de ${a}, pela natureza do gasto`, tom: 'azul', s: 'Autorizado e, em tom escuro, já pago', sai: 3, l: cat.map(([k, [nome]]) => lin(nome, R(o.cat[k][0]), o.cat[k][0], maior, o.cat[k][2])) },
        livres.length && { t: 'Para onde vai o dinheiro livre', tom: 'verde', s: 'Gasto que o ministério decide, com o Novo PAC, por programa', k: 5, min: 3, sai: 2, l: livres.map(y => lin(esc(y[0]), R(y[1]), y[1], livres[0][1], y[3])).concat(temMais ? [resto(livres.length)] : []), resto: (q, i) => resto(i) },
        e && e.na > 1 && { t: 'Quem mais mandou emendas', tom: 'ocre', s: `Empenhado em ${a} e, em tom escuro, já pago`, k: 6, min: 3, sai: 4, l: e.aut.map(([i, , emp, pg]) => lin(autor(i), R(emp), emp, e.aut[0][2], pg)), resto: (q, i) => outros(`Outros ${n(e.na - i)} autores`, R(e.t[1] - soma(e.aut.slice(0, i), 2))) },
        cn && cn.frente.length && { t: `<b>${plural(cn.frente.length, 'prazo', 'prazos')}</b> no Congresso`, pg: 1, s: d.temas.length > 1 ? 'Nos temas da pasta, do que vence primeiro ao último' : 'No tema da pasta, do que vence primeiro ao último', c: 'd-lis', k: 5, min: 3, sai: 1, l: cn.frente.map(prazo), resto: q => item(`Mais ${n(q)}, na ficha`) },
        cn && cn.vetos.length && { t: `<b>${plural(cn.vetos.length, 'veto', 'vetos')}</b> à espera do Congresso`, tom: 'ameixa', pg: 1, c: 'd-lis', k: 3, min: 2, sai: 6, l: cn.vetos.map(veto), resto: q => item(`Mais ${n(q)}, na ficha`) },
        d.conv.length && { t: 'Últimos pedidos de convocação', tom: 'ocre', pg: 1, s: 'Feitos por parlamentares para o ministro ir à Câmara ou ao Senado', c: 'd-lis', k: 5, min: 3, sai: 1, l: d.conv.slice(0, 12).map(g => { const p = novo(g); return item(esc(curto(g.s ? P.maiuscula(g.s) : g.e, 130)), `${GV.assina(p)}. ${esc(d.situacoes[p[9]])}${g.q.length > 1 ? `, com mais ${plural(g.q.length - 1, 'pedido igual', 'pedidos iguais')}` : ''}`, data(p[2])); }), resto: () => item(`Os outros estão na ficha: ${n(GV.conta(d.conv))} pedidos desde ${d.anos[0]}`) },
        espera.length && { t: `<b>${plural(espera.length, 'indicação', 'indicações')}</b> à espera do Senado`, tom: 'azul', pg: 1, c: 'd-lis', k: 3, min: 2, sai: 5, l: espera.map(y => item(esc(y.nome || curto(y.ementa, 90)), esc(curto(P.maiuscula(y.cargo || ''), 110)), `há ${plural(GV.dias(y.data, coleta), 'dia', 'dias')}`)), resto: q => item(`Mais ${n(q)}, na ficha`) },
        cn && cn.ult.length && { t: 'Últimos projetos votados', tom: 'verde', pg: 1, s: 'No Plenário das duas Casas, com os votos Sim e Não', extra: 1, c: 'd-lis', k: 4, min: 2, l: cn.ult.map(y => item(`${P.lVot(y.id, y.rot)} <em>${y.casa === 'camara' ? 'Câmara' : 'Senado'}, ${data(y.data)}</em>`, trata(y.prop, y.ementa, 110), y.sec || y.s == null ? '' : `${n(y.s)} a ${n(y.n)}`)) },
        cn && D && { t: 'Voto com o governo', pg: 1, s: `Média desde ${d.anos[0]}, nas votações em que ele orientou`, extra: 1, c: 'd-banc', cab: cab('Tema', 'Câmara', 'Senado'), l: [...d.temas.map(([k, nome]) => [esc(nome), k]), ['Todos os temas', TM.TODAS]].map(([nome, k]) => `<tr><td>${nome}</td>${casas.map(casa => val(voto(casa, k))).join('')}</tr>`) },
        e && e.acao.length > 1 && { t: 'Para que foram as emendas', tom: 'ocre', s: `Ação do orçamento, em ${a}`, extra: 1, k: 5, min: 3, l: e.acao.map(([nome, , emp, pg]) => lin(esc(nome), R(emp), emp, Math.max(...e.acao.map(y => y[2])), pg)), resto: (q, i) => outros('As outras ações', R(e.t[1] - soma(e.acao.slice(0, i), 2))) },
        porP.length > 1 && { t: 'Quem mais pede a convocação', tom: 'ocre', pg: 1, s: `Pedidos por partido de quem assina primeiro, desde ${d.anos[0]}`, extra: 1, k: 6, min: 3, l: porP.map(([s, k]) => lin(esc(part(s)), n(k), k, porP[0][1])), resto: (q, i) => outros(`Outros ${n(q)} partidos`, n(soma(porP.slice(i), 1))) },
        !o && porSit.length > 1 && { t: 'Em que pé estão os pedidos', tom: 'ameixa', pg: 1, s: 'Última situação que a Casa registrou', extra: 1, l: porSit.map(([s, k]) => lin(esc(d.situacoes[s]), n(k), k, porSit[0][1])) },
      ],
      fontes: l => fontes([o && [d.fontes.orc.fontes[0], `orçamento lido em ${data(d.fontes.orc.atualizado_em)}`], e && ['Portal da Transparência (CGU)', 'emendas'], t && [t.fonte.replace(/, da .*/, ''), 'quem está à frente'], x && [x.fonte, 'anúncio dos ministros'], ligadas.length && ['Siorg', 'órgãos ligados'], rec && ['e-Agendas (CGU)', 'reuniões'], via && ['Portal da Transparência (CGU)', 'viagens'],
        (d.conv.length || cn || espera.length) && ['Câmara dos Deputados e Senado Federal', [d.conv.length && 'convocações', Object.keys(d.ric.anos).length && 'requerimentos de informação', cn && 'prazos, vetos e votações', espera.length && 'indicações'].filter(Boolean).join(', ')]], d.fontes.conv.atualizado_em, l).replace(' Emenda paga já está dentro dos repasses.', d.conv.length ? ' O pedido de convocação só vale depois de aprovado.' : ''),
    };
  }

  // ---------- a página ----------
  const TIPOS = { estado: [v => v.toUpperCase(), doEstado, 'estado/', 'Estado não encontrado', 'Escolha na <a href="/estados">lista de estados</a>.'], municipio: [v => v, doMunicipio, 'municipio/', 'Município não encontrado', 'Procure a cidade na <a href="/busca">busca</a> ou na <a href="/municipios">lista de municípios</a>.'],
    parlamentar: [v => v, doParlamentar, 'parlamentar/', 'Parlamentar não encontrado', 'Procure pelo nome na <a href="/busca">busca</a> ou nas <a href="/congresso/bancadas">bancadas</a>.'],
    ministerio: [v => v, doMinisterio, 'governo/', 'Ministério não encontrado', 'Escolha na <a href="/governo">lista de ministérios</a>.'] };
  const tipo = Object.keys(TIPOS).find(k => P.param(k));
  if (tipo) {
    const [ajeita, monta, registro, titulo, procure] = TIPOS[tipo];
    // Brasília é o próprio Distrito Federal: a folha é uma só
    if (tipo === 'municipio' && P.param(tipo) === T.BRASILIA) location.replace('/dossie?estado=DF' + (JUNTO ? '&junto=1' : ''));
    else monta(ajeita(P.param(tipo))).then(mostra).catch(e => P.falha(cx, e, 'o dossiê', { registro, titulo, procure }));
  } else escolha();

  function escolha() {
    cx.className = 'fch';
    cx.innerHTML = `<section class="cab"><div><h1>Dossiê para imprimir</h1><p class="cab__sub">Uma página A4, ou duas no caso das cidades, com o que importa antes de uma viagem, de uma audiência ou de uma reunião, para imprimir, guardar em PDF ou mandar como arquivo. Ele também está nas fichas, no botão Dossiê.</p></div></section>
      ${Q.fx(Q.q('g', 'Viagem a um estado', 'Quem governa, bancada, prefeituras, emendas por pagar e requisitos do CAUC', `<ul class="d-esc">${Object.entries(P.UFS).sort((a, b) => a[1].localeCompare(b[1], 'pt-BR')).map(([uf, nome]) => `<li><a class="lnk" href="/dossie?estado=${uf}">${esc(nome)}</a></li>`).join('')}</ul>`),
        Q.q('p', 'Cidade, audiência ou reunião', 'Abra a ficha da cidade, do parlamentar ou do ministério e use o botão Dossiê', ['<a class="bt" href="/municipios">Escolher a cidade</a>', '<a class="bt" href="/congresso/bancadas">Escolher o parlamentar</a>', '<a class="bt" href="/governo">Escolher o ministério</a>'].map((x, i) => `<p style="margin-top:${i ? 12 : 16}px">${x}</p>`).join('')))}`;
  }

  async function mostra(d) {
    await (document.fonts ? Promise.all([document.fonts.load('400 12px Geist'), document.fonts.load('300 12px Geist'), document.fonts.ready]).catch(() => 0) : 0);
    d.fontes = d.fontes(d.caminho);
    // no dossiê de reunião, o que cabia espremido em uma folha se divide em duas, pelo assunto (pg)
    if (JUNTO && !d.paginas) d.paginas = [0, 1].map(k => ({ ar: 1, titulo: d.titulos[k], nums: k ? [] : d.nums, quadros: d.quadros.filter(q => q && (q.pg || 0) === k) })).filter(g => g.quadros.length);
    // uma folha ou, com d.paginas, uma por página: as fontes ficam na última
    const pgs = (d.paginas || [d]).map((g, i, l) => ({ ...g, tipo: i || JUNTO ? esc(d.nome) : d.tipo, titulo: i || JUNTO ? g.titulo : '', alto: i || JUNTO ? '' : d.alto, fontes: i === l.length - 1 ? d.fontes : '' }));
    const folhas = pgs.map((g, i) => ({ ...ajusta(g, ALTURA - (JUNTO && i && i === pgs.length - 1 ? 200 : 0)), ar: g.ar })), titulo = `${d.tipo || 'Dossiê'}: ${d.nome} · ${P.CFG.nome}`, arq = `dossie_${P.semAcento(d.nome).replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '')}_${hoje}`;
    if (JUNTO) folhas[0].html = `<!--id-->${d.alto}<!--/id-->${folhas[0].html}`;
    document.title = titulo;
    cx.innerHTML = `<div class="d-barra"><a class="ver" href="${esc(d.ficha)}">Voltar à ficha</a><div id="acoes"><button type="button" class="bt bt--pri" id="dImp" aria-label="Imprimir ou PDF"><span class="so-desk">Imprimir ou&nbsp;</span>PDF</button><button type="button" class="bt" id="dHtml">Baixar em HTML</button><button type="button" class="bt" id="dEnv" hidden>Enviar</button></div></div>
      ${folhas.map(f => `<article class="dossie${f.ar ? ' d-ar' : ''}" style="--px:${f.px}">${f.html}</article>`).join('\n')}`;
    // o nome do arquivo em PDF é o título da página na hora de imprimir
    window.addEventListener('beforeprint', () => { document.title = arq; });
    window.addEventListener('afterprint', () => { document.title = titulo; });
    P.folha = () => arquivo(titulo);   // a página /admin abre esta fora da vista e leva a folha para o dossiê de reunião
    document.getElementById('dImp').onclick = () => window.print();
    document.getElementById('dHtml').onclick = async ev => {
      const b = ev.currentTarget; b.disabled = true;
      try { const u = URL.createObjectURL(new Blob([await arquivo(titulo)], { type: 'text/html' })), a = document.createElement('a'); a.href = u; a.download = arq + '.html'; a.click(); setTimeout(() => URL.revokeObjectURL(u), 6e4); } finally { b.disabled = false; }
    };
    // no telefone, a folha vai direto para o WhatsApp ou outro aplicativo; onde o navegador não manda arquivo, o botão não aparece
    const env = document.getElementById('dEnv'), leva = c => new File([c], arq + '.html', { type: 'text/html' });
    if (matchMedia('(pointer:coarse)').matches && navigator.canShare && navigator.canShare({ files: [leva('x')] })) {
      const pronto = arquivo(titulo);   // montado antes: o navegador só deixa enviar logo depois do toque
      env.hidden = false;
      env.onclick = async () => { try { await navigator.share({ files: [leva(await pronto)], title: titulo }); } catch (e) { if (e.name !== 'AbortError') document.getElementById('dHtml').click(); } };
    }
  }

  // ---------- o arquivo HTML: a mesma folha, com o estilo, a letra e a foto dentro ----------
  const base64 = async u => { const b = new Uint8Array(await (await fetch(u)).arrayBuffer()); let s = ''; for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode(...b.subarray(i, i + 8192)); return btoa(s); };
  async function arquivo(titulo) {
    const f = document.createElement('div'); f.append(...[...cx.querySelectorAll('.dossie')].map(x => x.cloneNode(true)));
    const css = await (await fetch(document.querySelector('link[href*="/dossie.css"]').href)).text(), raiz = getComputedStyle(document.documentElement);
    const tokens = [...new Set([...css.matchAll(/var\((--[a-z0-9-]+)/g)].map(x => x[1]))].map(t => [t, raiz.getPropertyValue(t).trim()]).filter(x => x[1]), raras = /[\u0100-\u02ff\u1e00-\u1eff]/.test(f.textContent);
    const letra = async (arq, faixa) => `@font-face{font-family:'Geist';src:url(data:font/woff2;base64,${await base64(arq)}) format('woff2');font-weight:100 900${faixa ? ';unicode-range:' + faixa : ''}}`;
    f.querySelectorAll('a[href^="/"]').forEach(a => { a.href = P.CFG.endereco + a.getAttribute('href'); });
    const foto = f.querySelector('.d-pes img'), daTela = cx.querySelector('.d-pes img');
    if (foto) try {
      await daTela.decode();
      const c = document.createElement('canvas'); c.width = daTela.naturalWidth; c.height = daTela.naturalHeight; c.getContext('2d').drawImage(daTela, 0, 0);
      foto.src = c.toDataURL('image/jpeg', .88);
    } catch (e) { foto.remove(); }
    return `<!DOCTYPE html>\n<html lang="pt-BR">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<meta name="robots" content="noindex, nofollow">\n<title>${esc(titulo)}</title>\n<style>\n${(await Promise.all([letra('/vendor/geist.woff2'), raras ? letra('/vendor/geist-ext.woff2', 'U+0100-02FF,U+1E00-1EFF') : ''])).join('\n')}\n:root{${tokens.map(([t, v]) => `${t}:${v}`).join(';')}}\n${css}\n</style>\n</head>\n<body class="d-avulso">\n${f.innerHTML}\n</body>\n</html>\n`;
  }
})();
