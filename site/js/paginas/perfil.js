/* Quem mora, como vive e de que vive a cidade ou o estado (window.H): a aba Perfil, a faixa dela no Resumo e as contas da
   prefeitura na aba Repasses. Cada número aparece ao lado do estado e do país, com o ano.
   o = { p: perfil do lugar, ref, nome, col: nome curto para cabeçalho de coluna, acima: [[nome, nome curto, perfil]] do mais
   perto ao mais longe (o estado e o Brasil, ou só o Brasil), estado: é a ficha de um estado, med: medianas das cidades do
   estado, csv: nome do arquivo } */
window.H = (function () {
  'use strict';
  const { esc } = P, { n, inteiro, pc, R, q, fx } = Q;
  const tot = l => l.reduce((a, x) => a + (x || 0), 0), pc0 = v => pc(v, 0);
  const val = (o, p, k) => p && p.n ? p.n[o.ref.perfil.indicadores.indexOf(k)] : null;
  const lugares = o => [[o.nome, o.col, o.p], ...o.acima];
  const fonte = (t, ano) => `<p class="fonte">${t}${ano ? `, ${ano}` : ''}.</p>`;
  // barras com um risco no lugar da comparação: l = [[rótulo, texto do valor, valor, valor do risco, dica]]
  const comRisco = (l, mx = Math.max(...l.flatMap(x => [x[2], x[3] || 0]), 1e-9)) => `<ol class="bh">${l.map(([rot, txt, v, r, d]) => `<li${d ? ` data-d="${esc(d)}"` : ''}><span>${rot}</span><span>${txt}</span><span class="tr tr--r"><i style="width:${(100 * Math.min(1, Math.max(0, v) / mx)).toFixed(1)}%"></i>${r == null ? '' : `<b style="left:${(100 * Math.min(1, Math.max(0, r) / mx)).toFixed(1)}%"></b>`}</span></li>`).join('')}</ol>`;
  // o lugar da comparação com o artigo dele: "o Brasil", "a Bahia", "Pernambuco"
  const comArtigo = x => x[0] === 'Brasil' ? 'o Brasil' : P.deUf(x[1]).replace(/^de /, '').replace(/^d/, '');
  const legRisco = (o, com) => Q.leg2([['', o.nome], ['r', com]].map(x => [x[0], esc(x[1])]));

  // ---------- idade e sexo ----------
  // o Censo traz 21 faixas; de 85 anos em diante viram uma
  const FAIXAS = Array.from({ length: 18 }, (_, i) => i < 17 ? `${5 * i} a ${5 * i + 4}` : '85 ou mais');
  const idades = p => { const t = tot(p.pir), f = s => FAIXAS.map((_, i) => 100 * tot(p.pir.slice(s + i, i < 17 ? s + i + 1 : s + 21)) / t); return [f(0), f(21)]; };
  const entre = (p, a, b) => { if (!p.pir) return null; const [h, m] = idades(p); return tot(h.slice(a, b)) + tot(m.slice(a, b)); };
  function piramide(o, compacta) {
    const a = idades(o.p), viz = o.acima[0], b = idades(viz[2]), mx = Math.max(...a.flat(), ...b.flat()), w = v => (100 * v / mx).toFixed(1);
    const lado = (c, v, r) => `<span class="${c}"><i style="width:${w(v)}%"></i><b style="--x:${w(r)}%"></b></span>`;
    const dica = i => `<b>De ${FAIXAS[i].replace('De 85', '85')} anos</b><br>Homens: ${pc(a[0][i])} da população<br>Mulheres: ${pc(a[1][i])}<br>${esc(viz[0])}: ${pc(b[0][i])} e ${pc(b[1][i])}`.replace('De 85 ou mais anos', '85 anos ou mais');
    return `<div class="pir${compacta ? ' pir--c' : ''}" role="img" aria-label="${esc(`Idade dos moradores de ${o.nome}: ${pc0(entre(o.p, 0, 3))} têm até 14 anos, ${pc0(entre(o.p, 3, 13))} têm de 15 a 64 e ${pc0(entre(o.p, 13, 18))} têm 65 ou mais`)}">
      <div class="pir__c"><span>Homens</span><span></span><span>Mulheres</span></div>${FAIXAS.map((g, i) => `<div data-d="${esc(dica(i))}">${lado('h', a[0][i], b[0][i])}<span>${compacta && i % 4 ? '' : g}</span>${lado('m', a[1][i], b[1][i])}</div>`).reverse().join('')}</div>${Q.leg2([['r', esc(viz[0])]])}`;
  }
  const csvIdade = o => Q.csv(`idade_e_sexo_${o.csv}`, [['Faixa de idade', x => FAIXAS[x]], ['Homens', x => tot(o.p.pir.slice(x, x < 17 ? x + 1 : 21))], ['Mulheres', x => tot(o.p.pir.slice(21 + x, x < 17 ? 22 + x : 42))]], FAIXAS.map((_, i) => i));

  // ---------- indicadores do Censo ----------
  const sinal = (v, c) => `${v < 0 ? '−' : ''}${n(Math.abs(v), c)}`;
  const QUEM = [
    ['Até 14 anos', (o, p) => entre(p, 0, 3), pc],
    ['De 15 a 64 anos', (o, p) => entre(p, 3, 13), pc],
    ['65 anos ou mais', (o, p) => entre(p, 13, 18), pc],
    ['Idade mediana, em anos', 'idade', v => n(v)],
    ['Homens para cada 100 mulheres', 'razao_sexo', v => n(v)],
    ['Moram em área urbana', 'urb', pc],
    ['Crescimento por ano desde 2010', 'cresc', v => `${sinal(v, 2)}%`],
  ];
  const VIDA = [['agua', 'Água da rede geral'], ['esg_rede', 'Esgoto na rede'], ['lixo', 'Lixo coletado'], ['internet', 'Internet em casa'], ['alfab', 'Sabem ler e escrever'], ['superior', 'Superior completo']];
  const le = (o, p, k) => typeof k === 'function' ? k(o, p) : val(o, p, k), escreve = (v, f) => v == null ? '<span class="nada">sem dado</span>' : f(v);
  const quemMora = o => { const l = lugares(o); return Q.tq([[`Censo de ${o.ref.perfil.censo}`], ...l.map(x => [esc(x[1]), 1])], QUEM.map(([rot, k, f]) => [rot, ...l.map(x => escreve(le(o, x[2], k), f))]), 'tq--p'); };
  const CLASSE = ['', 'v1', 'v2'];
  // nome comprido não cabe no alto de uma coluna estreita: vai a sigla do estado ou "A cidade"
  const estreito = (o, t, i) => i || t.split(' ').every(p => p.length < 8) ? t : o.estado ? o.uf : 'A cidade';
  const temCenso = o => val(o, o.p, 'idade') != null;
  function vida(o, quais = VIDA) {
    const l = lugares(o), cls = o.estado ? ['', 'v2'] : CLASSE;
    return Q.linhasDePontos(['', ...l.map((x, i) => esc(estreito(o, x[1], i)))], quais.filter(([k]) => val(o, o.p, k) != null).map(([k, rot]) => [rot, l.map((x, i) => [val(o, x[2], k), cls[i], esc(x[0])]), l.map(x => escreve(val(o, x[2], k), pc0))]), { c: 'dp--p' }) + Q.leg2(l.map((x, i) => [['v0', 'v1', 'v2'][o.estado && i ? 2 : i], esc(x[0])]));
  }
  // todos os indicadores numa tabela só, para baixar
  const csvPerfil = o => Q.csv(`perfil_${o.csv}`, [['Indicador', x => x[0]], ['Ano', () => o.ref.perfil.censo], ...lugares(o).map(l => [l[0], x => { const v = le(o, l[2], x[1]); return v == null ? '' : String(+v.toFixed(2)).replace('.', ','); }])],
    [...QUEM, ['Idosos para cada 100 crianças', 'envelhecimento'], ...VIDA.map(([k, r]) => [`${r} (%)`, k]), ['Fossa séptica fora da rede (%)', 'esg_fossa'], ['Fossa rudimentar ou buraco (%)', 'esg_rud'], ['Renda por pessoa, média (R$ por mês)', 'renda'], ['Renda por pessoa, mediana (R$ por mês)', 'renda_med']]);
  function renda(o) {
    const l = lugares(o), g = k => { const v = l.map(x => [esc(x[0]), val(o, x[2], k)]).filter(x => x[1] != null), mx = Math.max(...l.map(x => val(o, x[2], 'renda') || 0), 1); return Q.bh(v.map((x, i) => [x[0], inteiro(x[1]), x[1], null, i ? 'n' : '', i ? '' : 'eu']), mx); };
    return `<h3 class="h3--1">Média</h3>${g('renda')}<h3>Do meio: metade das pessoas vive com até</h3>${g('renda_med')}`;
  }

  // ---------- economia e IDH ----------
  const SETORES = [['Serviços', 2], ['Governo, educação e saúde públicas', 3], ['Indústria', 1], ['Agropecuária', 0]];
  function economia(o) {
    const parte = (p, i) => 100 * p.set[i] / tot(p.set.slice(0, 4)), v = o.acima[0];
    return comRisco(SETORES.map(([rot, i]) => [rot, `${R(o.p.set[i] * 1000)}<span class="nada">, ${pc0(parte(o.p, i))}</span>`, parte(o.p, i), v[2] && v[2].set ? parte(v[2], i) : null, v[2] && v[2].set ? `<b>${rot}</b><br>${esc(o.nome)}: ${pc(parte(o.p, i))}<br>${esc(v[0])}: ${pc(parte(v[2], i))}` : '']).sort((a, b) => b[2] - a[2]), 100) + legRisco(o, v[0]);
  }
  const PARTES = [['Tempo de vida', 2], ['Renda', 3], ['Escola', 1]];
  function idh(o) {
    const ry = o.ref.perfil, anos = o.estado ? ry.idh_uf.filter(a => a >= 2012) : ry.idh, em = (p, i, a) => { const x = p.idh && p.idh[(i || o.estado ? ry.idh_uf : ry.idh).indexOf(a)]; return x || []; };
    // o Ipeadata pode faltar (coleta/perfil.py): sem ele não há a linha do Brasil nem as partes do índice
    const l = lugares(o).filter((x, i) => anos.some(a => em(x[2], i, a)[0] != null)), ser = l.map((x, i) => ({ v: anos.map(a => em(x[2], i, a)[0] == null ? null : em(x[2], i, a)[0] / 1000), c: ['a', 'b', 'c'][o.estado && i ? 2 : i], n: x[1] })), todos = ser.flatMap(s => s.v).filter(v => v != null);
    const mn = Math.floor(Math.min(...todos) * 10) / 10, mx = Math.ceil(Math.max(...todos) * 10) / 10, ult = anos[anos.length - 1], f = v => n(v, 3), v = o.acima[0];
    return Q.linha(ser, { h: 150, mn, mx, eixo: [mn, mx], fmt: x => n(x, 1), fim: true, rot: o.estado ? [anos[0], ult] : anos, dica: i => `<b>${anos[i]}</b>${ser.map((s, k) => `<br>${esc(l[k][0])}: ${s.v[i] == null ? 'sem dado' : f(s.v[i])}`).join('')}`, alt: `IDH de ${o.nome}: ${anos.map((a, i) => `${a}, ${ser[0].v[i] == null ? 'sem dado' : f(ser[0].v[i])}`).join('; ')}` })
      + (em(o.p, 0, ult)[1] == null ? '' : `<h3>O que entra na conta, ${ult}</h3>${comRisco(PARTES.map(([rot, i]) => [rot, f(em(o.p, 0, ult)[i] / 1000), em(o.p, 0, ult)[i], em(v[2], 1, ult)[i]]), 1000)}${legRisco(o, v[0])}`);
  }

  // ---------- escola e saúde ----------
  const ETAPAS = { ai: ['do 1º ao 5º ano', 'ai'], af: ['do 6º ao 9º ano', 'af'], em: ['no ensino médio', 'em'] };
  const temIdeb = (o, k) => (o.p[k] || []).some(v => v != null);
  function ideb(o, k, h = 170) {
    const anos = o.ref.perfil.ideb, br = o.ref.perfil.br, pub = o.estado || o.p.rede === 'p' || k === 'em', dez = l => (l || []).map(v => v == null ? null : v / 10);
    const ser = [{ v: dez(o.p[k]), c: 'a', n: o.col, d: o.nome }, !o.estado && k !== 'em' && o.med && { v: dez(o.med[k]), c: 'b', n: 'Do meio', d: 'Cidade do meio no estado' }, { v: dez(pub && k !== 'em' ? br[k + '_p'] : br[k]), c: 'c', n: 'Brasil', d: 'Brasil' }].filter(Boolean);
    const todos = ser.flatMap(s => s.v).filter(v => v != null), mn = Math.floor(Math.min(...todos)), mx = Math.ceil(Math.max(...todos)), nota = v => n(v, 1);
    return Q.linha(ser, { h, mn, mx, eixo: [mn, (mn + mx) / 2, mx], fmt: v => n(v, v % 1 ? 1 : 0), fim: true, rot: [anos[0], anos[anos.length - 1]], dica: i => `<b>${anos[i]}</b>${ser.map(s => `<br>${esc(s.d)}: ${s.v[i] == null ? 'sem nota' : nota(s.v[i])}`).join('')}`, alt: `Ideb ${ETAPAS[k][0]} em ${o.nome}: ${anos.map((a, i) => `${a}, ${ser[0].v[i] == null ? 'sem nota' : nota(ser[0].v[i])}`).join('; ')}` });
  }
  const ultIdeb = (o, k) => { const v = o.p[k]; let i = v.length - 1; while (i > 0 && v[i] == null) i--; return [v[i] / 10, o.ref.perfil.ideb[i]]; };
  const rede = o => o.estado || o.p.rede === 'p' ? 'Rede pública' : 'Rede municipal';
  const quadroIdeb = (o, c, k, h) => { if (!temIdeb(o, k)) return ''; const [v, a] = ultIdeb(o, k); return q(c, `Ideb ${ETAPAS[k][0]}: <b>${n(v, 1)}</b>`, `${k === 'em' ? 'Rede pública' : rede(o)}, ${a}. De 0 a 10, junta aprovação e nota em português e matemática.`, ideb(o, k, h)); };
  const csvIdeb = o => Q.csv(`ideb_${o.csv}`, [['Ano', x => o.ref.perfil.ideb[x]], ...Object.keys(ETAPAS).filter(k => temIdeb(o, k)).map(k => [`Ideb ${ETAPAS[k][0]}`, x => o.p[k][x] == null ? '' : n(o.p[k][x] / 10, 1)])], o.ref.perfil.ideb.map((_, i) => i));
  function saude(o) {
    const p = o.p, anos = o.ref.perfil.saude, u = anos.length - 1;
    if (!p.nv || !p.nv.some(v => v)) return '';
    const nv = p.nv.map(v => v || 0), d = nv[0] > 0 ? 100 * (nv[u] / nv[0] - 1) : 0, maior = Math.max(...nv), mil = maior >= 1e4, titulo = `${nv[u] === 1 ? 'Nasceu' : 'Nasceram'} <b>${n(nv[u])}</b> ${nv[u] === 1 ? 'criança' : 'crianças'} em ${anos[u]}`;
    // município novo: sem três anos de registro não há o que comparar
    if (!temCenso(o) && nv.filter(v => v).length < 3) return q('', titulo, 'O município é novo: o Ministério da Saúde ainda não tem anos anteriores para comparar.', '');
    const nasc = q('', titulo, nv[0] < 100 ? `${nv[0] > 1 ? `Foram ${n(nv[0])}` : nv[0] ? 'Foi uma' : 'Nenhuma'} em ${anos[0]}` : Math.abs(d) < 1 ? `O mesmo que em ${anos[0]}` : `${n(Math.abs(d), 0)}% a ${d < 0 ? 'menos' : 'mais'} que em ${anos[0]}${mil ? '. Em milhares, ano a ano' : ''}`, Q.cols(anos.map((a, i) => [`'${String(a).slice(2)}`, nv[i], nv[i], `<b>${a}</b><br>${n(nv[i])} nascimentos`]), 150, { topo: v => mil ? n(v / 1000, maior < 1e5 ? 1 : 0) : n(v), c: 'cols--10', alt: `Nascidos vivos por ano: ${anos.map((a, i) => `${a}, ${n(nv[i])}`).join('; ')}` }) + '<p class="fonte">Ministério da Saúde. O último ano ainda pode ser revisto.</p>');
    // três anos juntos: um ano só oscila demais em cidade pequena; com menos de mil nascimentos em três anos, nem assim a taxa diz algo
    const tres = (x, i) => x && x.nv && x.ob ? [tot(x.ob.slice(i - 2, i + 1)), tot(x.nv.slice(i - 2, i + 1))] : [0, 0], taxa = (x, i) => { const [a, b] = tres(x, i); return b ? 1000 * a / b : null; }, [ob, viv] = tres(p, u);
    const csv = Q.csv(`nascimentos_e_mortalidade_infantil_${o.csv}`, [['Ano', x => anos[x]], ['Nascidos vivos', x => p.nv[x] == null ? '' : p.nv[x]], ['Mortes antes de 1 ano', x => !p.ob || p.ob[x] == null ? '' : p.ob[x]]], anos.map((_, i) => i));
    if (viv < 1000) return nasc + q('', 'Mortes antes de 1 ano de idade', `De ${anos[u - 2]} a ${anos[u]}`, `<span class="num">${n(ob)}</span><p class="sub">Entre ${n(viv)} nascidos vivos em três anos. Com tão poucos nascimentos, uma morte a mais ou a menos muda muito a taxa, e por isso ela não aparece aqui.</p><div class="pe">${csv}</div>`);
    const ks = anos.map((_, i) => i).slice(2), l = lugares(o), ser = l.map((x, i) => ({ v: ks.map(k => taxa(x[2], k)), c: ['a', 'b', 'c'][o.estado && i ? 2 : i], n: x[1] })), todos = ser.flatMap(s => s.v).filter(v => v != null), mx = Math.ceil(Math.max(...todos) / 5) * 5, mn = Math.min(5 * Math.floor(Math.min(...todos) / 5), mx - 5);
    return nasc + q('', `De cada mil bebês, <b>${n(taxa(p, u), 1)}</b> morrem antes de 1 ano`, `Mortalidade infantil, três anos juntos: o último ponto é de ${anos[u - 2]} a ${anos[u]}`, Q.linha(ser, { h: 150, mn, mx, eixo: [mn, mx], fmt: v => n(v), fim: true, rot: [`${anos[0]} a ${anos[2]}`, `${anos[u - 2]} a ${anos[u]}`], dica: i => `<b>${anos[ks[i] - 2]} a ${anos[ks[i]]}</b>${ser.map((s, k) => `<br>${esc(l[k][0])}: ${n(s.v[i], 1)} por mil`).join('')}`, alt: `Mortalidade infantil em ${o.nome}, por mil nascidos vivos: ${ks.map((k, i) => `${anos[k - 2]} a ${anos[k]}, ${n(ser[0].v[i], 1)}`).join('; ')}` }) + `<div class="pe">${csv}</div>`);
  }

  // ---------- as contas da prefeitura (aba Repasses) ----------
  const dependencia = (o, series, h) => { const anos = o.ref.perfil.rec; return Q.linha(series, { h, mn: 0, mx: 100, fim: true, rot: [anos[0], anos[anos.length - 1]], dica: i => `<b>${anos[i]}</b>${series.map(s => `<br>${esc(s.d)}: ${s.v[i] == null ? 'sem dado' : pc(s.v[i])}`).join('')}`, alt: `Parte da receita que vem de transferências: ${anos.map((a, i) => `${a}, ${series[0].v[i] == null ? 'sem dado' : pc0(series[0].v[i])}`).join('; ')}` }); };
  const TESOURO = 'Declarado pelas prefeituras ao Tesouro Nacional (Siconfi), sem correção pela inflação. Transferência é o dinheiro que chega da União, do estado e do Fundeb.';
  function contas(o, pop) {
    const r = (o.p && o.p.rec || []), anos = o.ref.perfil && o.ref.perfil.rec, dep = r.map(x => x && x[0] > 0 ? 100 * x[2] / x[0] : null);
    let u = dep.length - 1; while (u >= 0 && dep[u] == null) u--;
    if (u < 0) return '';
    // ano que a prefeitura declarou e que não se sustenta: sai do gráfico, e a página diz qual foi
    const fora = o.p.rec_fora || [], semEsse = fora.length ? ` Fora dos gráficos, porque o declarado não fecha com as próprias partes ou destoa demais dos outros anos da cidade: ${F.lista(fora)}.` : '';
    const maior = r.reduce((m, x, i) => x && (m < 0 || x[0] > r[m][0]) ? i : m, -1);
    const porAno = r.filter(Boolean).length < 3 ? '' : `<h3>A receita, ano a ano</h3><p class="sub">A parte escura é a das transferências</p>` + Q.cols(anos.map((a, i) => { const x = r[i]; return [`'${String(a).slice(2)}`, x ? x[0] : 0, x ? x[2] : 0,
      `<b>${a}</b><br>${x ? `${R(x[0] * 1000)} de receita<br>${R(x[2] * 1000)} de transferências` : fora.includes(a) ? 'Fora do gráfico: o declarado não fecha' : 'Sem declaração'}`, !x ? 'nd' : i === u || i === maior && u - maior > 2 ? 'dst' : '']; }),
      120, { topo: v => R(v * 1000), c: 'cols--18', alt: `Receita corrente por ano: ${anos.map((a, i) => `${a}, ${r[i] ? R(r[i][0] * 1000) : 'sem dado'}`).join('; ')}` });
    const [t, imp, tr] = r[u], outras = Math.max(0, t - imp - tr), linha = (rot, v, c) => [rot, `${R(v * 1000)}<span class="nada">, ${pc0(100 * v / t)}</span>`, v, null, c];
    return fx(q('g', `De cada R$ 100 da prefeitura, <b>R$ ${n(dep[u])}</b> vêm de transferências`, `Parte da receita corrente, de ${anos[0]} a ${anos[u]}`, dependencia(o, [{ v: dep, c: 'a', n: o.col, d: o.nome }, o.med && { v: o.med.dep, c: 'b', n: 'Do meio', d: 'Cidade do meio no estado' }].filter(Boolean), matchMedia('(max-width:860px)').matches ? 190 : 300) + `<p class="fonte">${TESOURO} A cidade do meio é a que fica com metade das cidades do estado acima e metade abaixo.${semEsse}</p>`),
      q('p', `De onde veio a receita de ${anos[u]}`, `${R(t * 1000)} de receita corrente, ${inteiro(t * 1000 / pop)} por habitante`, Q.bh([linha('Transferências', tr), linha('Impostos e taxas da cidade', imp, 'e'), linha('Outras receitas', outras, 'n')], t) + porAno + `<div class="pe">${Q.csv(`receita_da_prefeitura_${o.csv}`, [['Ano', x => anos[x]], ['Receita corrente', x => r[x] ? P.reaisCsv(r[x][0] * 1000) : ''], ['Impostos, taxas e contribuições', x => r[x] ? P.reaisCsv(r[x][1] * 1000) : ''], ['Transferências correntes', x => r[x] ? P.reaisCsv(r[x][2] * 1000) : ''], ['Observação', x => r[x] ? '' : fora.includes(anos[x]) ? 'declarado, mas não fecha' : 'sem declaração']], anos.map((_, i) => i))}</div>`));
  }
  // na ficha do estado: a cidade do meio
  function contasDasCidades(o, c) {
    const d = o.ref.perfil && o.med && o.med.dep, u = d ? d.length - 1 : -1;
    // sem coluna própria (c vazio), entra como parte de outro quadro
    return u < 0 || d[u] == null ? '' : (c ? (...x) => q(c, ...x) : (t, sub, corpo) => `<h3 class="h3--2">${t}</h3><p class="sub">${sub}</p>${corpo}`)(`De cada R$ 100 das prefeituras, <b>R$ ${n(d[u])}</b> vêm de transferências`, `Na cidade do meio ${P.deUf(o.uf)}, parte da receita corrente, de ${o.ref.perfil.rec[0]} a ${o.ref.perfil.rec[u]}`, dependencia(o, [{ v: d, c: 'a', n: 'Do meio', d: 'Cidade do meio' }], 190) + `<p class="fonte">${TESOURO} A cidade do meio é a que fica com metade das cidades acima e metade abaixo.</p>`);
  }

  // ---------- a aba e a faixa do resumo ----------
  const tem = o => !!(o.p && o.p.n && o.ref.perfil);
  function aba(o) {
    const etapas = Object.keys(ETAPAS).filter(k => temIdeb(o, k)), c = o.ref.perfil, censo = `IBGE, Censo de ${c.censo}`, semRede = [['esg_fossa', 'fossa séptica'], ['esg_rud', 'fossa rudimentar ou buraco']].map(([k, t]) => [val(o, o.p, k), t]).filter(x => x[0] >= .5);
    return fx(o.p.pir ? q('g', 'Idade dos moradores', `${pc0(entre(o.p, 0, 3))} têm até 14 anos e ${pc0(entre(o.p, 13, 18))} têm 65 ou mais. O risco marca ${esc(comArtigo(o.acima[0]))}.`, piramide(o) + `<div class="pe">${csvIdade(o)}</div>`) : '',
        temCenso(o) && q('p', 'Quem mora aqui', '', quemMora(o) + fonte(`${censo}. Metade dos moradores tem menos que a idade mediana e metade tem mais`)))
      + fx(temCenso(o) && q('g', 'Condições de vida', `Parte das casas ou das pessoas, no Censo de ${c.censo}`, `${vida(o)}<p class="fonte">${censo}. Água: casas em que a rede geral é a fonte principal. Esgoto: casas ligadas à rede, à galeria de chuva ou a fossa ligada à rede${semRede.length ? `; outras ${semRede.map(x => `${pc0(x[0])} usam ${x[1]}`).join(' e ')}` : ''}. Leitura: 15 anos ou mais. Superior: 18 anos ou mais.</p><div class="pe">${csvPerfil(o)}</div>`),
        val(o, o.p, 'renda') == null ? '' : q('p', 'Renda por pessoa', 'Tudo o que a casa recebe no mês, dividido pelos moradores', renda(o) + fonte(censo)))
      + fx(o.p.idh ? q('', 'IDH', o.estado ? 'De 0 a 1, ano a ano' : `De 0 a 1. O das cidades só sai com o Censo, e o de ${c.censo} ainda não foi publicado`, idh(o) + fonte(`Atlas do Desenvolvimento Humano (Pnud, Ipea e Fundação João Pinheiro)${o.estado ? ', calculado com a Pnad Contínua, do IBGE' : ', calculado com os Censos do IBGE'}`)) : '',
        o.p.set ? q('', 'A economia por setor', `Parte do que se produziu em ${c.setores}, sem os impostos`, economia(o) + (o.pib && o.pib.length ? `<h3>PIB por habitante, ${o.ref.ibge.pib}</h3>${Q.bh(o.pib.map((x, i) => [esc(x[0]), inteiro(x[1]), x[1], null, i ? 'n' : '', i ? '' : 'eu']))}${o.pibTotal ? `<p class="sub" style="margin-top:12px">${o.pibTotal}</p>` : ''}` : '') + fonte(`IBGE, PIB dos Municípios. Por setor, o último ano publicado é ${c.setores}`)) : '')
      + fx(...etapas.map((k, i) => quadroIdeb(o, etapas.length > 2 ? 't' : '', k).replace(/<\/div>$/, `<p class="fonte">Inep, Ministério da Educação.${o.estado || k === 'em' || !o.med ? '' : ' A cidade do meio fica com metade das cidades do estado acima e metade abaixo.'}</p>${i ? '' : `<div class="pe">${csvIdeb(o)}</div>`}</div>`)))
      + fx(saude(o)) + F.fontes(o.ref, ['perfil']);
  }
  const resumo = (o, vai) => !tem(o) ? '' : fx(o.p.pir ? q('t', 'Idade dos moradores', `${pc0(entre(o.p, 0, 3))} têm até 14 anos e ${pc0(entre(o.p, 13, 18))} têm 65 ou mais`, piramide(o, 1) + vai) : '', temCenso(o) && q('t', 'Condições de vida', `Parte das casas ou das pessoas, ${o.ref.perfil.censo}`, vida(o, VIDA.filter(x => x[0] !== 'lixo' && x[0] !== 'alfab')) + vai), quadroIdeb(o, 't', 'ai', 190).replace(/<\/div>$/, vai + '</div>'));

  return { tem, aba, resumo, contas, contasDasCidades, comRisco };
})();
