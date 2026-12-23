/* Peças comuns das páginas de município, de estado e da lista: repasses, votos de 2026 e formatos. */
window.F = (function () {
  'use strict';
  const { esc, num, pct, reais, reaisCsv, lParl, lPart } = P;
  const MES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
  const mesAno = m => `${MES[m % 100 - 1]} de ${Math.floor(m / 100)}`;
  const mesCurto = m => `${MES[m % 100 - 1].slice(0, 3)}/${String(Math.floor(m / 100)).slice(2)}`;
  const R = v => reais(v, true);
  const inteiro = v => v == null ? '—' : (Math.round(v) < 0 ? '-' : '') + 'R$ ' + num(Math.abs(Math.round(v)));
  const val = (rot, id, extra) => Object.assign({ id, rot, cls: 'n', ordem: 'desc', v: x => x[id], html: x => inteiro(x[id]), csv: x => reaisCsv(x[id]) }, extra || {});
  const qtd = (rot, id, extra) => Object.assign({ id, rot, cls: 'n', ordem: 'desc', v: x => x[id], html: x => num(x[id]) }, extra || {});
  const cifra = (n, rot) => `<div class="cifra"><span class="cifra__n">${n}</span><span class="cifra__r">${rot}</span></div>`;
  const dado = (rot, v) => v == null || v === '' || v === '—' ? '' : `<div><dt>${esc(rot)}</dt><dd>${v}</dd></div>`;
  const lista = xs => xs.length < 2 ? xs.join('') : xs.slice(0, -1).join(', ') + ' e ' + xs[xs.length - 1];
  // nome do autor de emenda [nome, pid, tipo, partido, uf]
  const TIPO_AUTOR = { bancada: 'Bancada estadual', comissao: 'Comissão', relator: 'Relator-geral', outro: '—' };
  const rotAutor = a => a[1] ? lParl(a[1], a[0]) : esc(a[0]);
  const tipoAutor = a => a[2] === 'parlamentar' ? [a[3], a[4]].filter(Boolean).join('-') || 'Parlamentar' : TIPO_AUTOR[a[2]] || '—';
  const portalEmenda = c => `https://portaldatransparencia.gov.br/emendas/detalhe?codigoEmenda=${encodeURIComponent(c)}`;

  // várias fontes numa linha só, sem repetir nome; a data é a da coleta mais antiga entre elas
  function fontes(ref, ids, extra) {
    const fs = ids.map(k => ref.fontes[k]).filter(Boolean);
    return !fs.length ? '' : P.fonte({ fontes: [...new Set(fs.flatMap(f => f.fontes))], atualizado_em: fs.map(f => f.atualizado_em).filter(Boolean).sort()[0] }, extra);
  }
  // "novembro e dezembro de 2026": meses que o Portal ainda não fechou
  function incompletos(ref) {
    const ms = (ref.rep && ref.rep.incompletos) || [];
    if (!ms.length) return '';
    const mesmo = ms.every(m => Math.floor(m / 100) === Math.floor(ms[0] / 100));
    return mesmo ? `${lista(ms.map(m => MES[m % 100 - 1]))} de ${Math.floor(ms[0] / 100)}` : lista(ms.map(mesAno));
  }
  // estorno ou devolução maior que o repasse do ano
  const NEGATIVO = 'Valor negativo: estorno ou devolução maior que o pago no período, como está na fonte.';
  const temNegativo = r => !!r && (r.meses.some(x => x[0] < 0 || x[1] < 0) || r.blocos.some(([, vs]) => vs.some(v => v < 0)) || r.acoes.some(([, , vs]) => vs.some(v => v < 0)));
  function avisoMeses(ref) {
    const t = incompletos(ref);
    return t ? `* Os dados de ${t} ainda estão incompletos na fonte: o Portal publica o FPM e o Fundeb do mês com atraso.` : '';
  }

  // tabelas de repasses por grupo e por ação, com um ano por coluna; e o gráfico mês a mês
  function repasses(ids, r, ref, nomeCsv) {
    const anos = ref.rep.anos, ult = 'a' + (anos.length - 1);
    const cols = anos.map((a, i) => val(String(a) + (ref.rep.incompletos.some(m => Math.floor(m / 100) === a) ? '*' : ''), 'a' + i));
    const linha = (rot, vs, extra) => Object.assign({ rot }, Object.fromEntries(vs.map((v, i) => ['a' + i, v])), extra || {});
    P.tabela(ids.blocos, {
      linhas: r.blocos.map(([b, vs]) => linha(ref.rep.blocos[b] || b, vs)).concat([linha('Total', r.total, { total: true })]), nomeCsv: `repasses_${nomeCsv}`, semOrdem: true, limite: 20,
      contagem: () => 'valores pagos, em reais de cada ano',
      colunas: [{ id: 'rot', rot: 'Grupo', html: x => x.total ? `<b>${esc(x.rot)}</b>` : esc(x.rot), semOrdem: true }].concat(cols.map(c => Object.assign(c, { semOrdem: true }))),
    });
    P.tabela(ids.acoes, {
      linhas: r.acoes.map(([n, b, vs]) => linha(n, vs, { grupo: ref.rep.blocos[b] || b })), nomeCsv: `repasses_por_acao_${nomeCsv}`, ordenar: ult, dir: 'desc', limite: 12, passo: 40,
      contagem: n => r.n_acoes > n ? `${num(n)} maiores ações de ${num(r.n_acoes)}` : `${num(n)} ${n === 1 ? 'ação' : 'ações'}`,
      colunas: [{ id: 'rot', rot: 'Ação do orçamento' }, { id: 'grupo', rot: 'Grupo' }].concat(anos.map((a, i) => val(String(a) + (ref.rep.incompletos.some(m => Math.floor(m / 100) === a) ? '*' : ''), 'a' + i))),
    });
    const [c1, , c3] = P.tons('area');
    P.grafico(document.querySelector(ids.grafico), {
      grid: { left: 58, right: 10, top: 34, bottom: 24 },
      legend: { top: 0, left: 0, itemWidth: 12, itemHeight: 10, textStyle: { fontSize: 12 } },
      tooltip: { trigger: 'axis', valueFormatter: R },
      xAxis: { type: 'category', data: ref.rep.meses.map(m => mesCurto(m) + (ref.rep.incompletos.includes(m) ? '*' : '')), axisTick: { show: false } },
      yAxis: { type: 'value', axisLabel: { formatter: x => R(x).replace('R$ ', ''), fontSize: 11, color: P.cor('sec') }, splitLine: { lineStyle: { color: P.cor('track') } } },
      series: [['Constitucionais e royalties', c1, 0], ['Demais repasses', c3, 1]].map(([name, color, k]) => ({ name, type: 'bar', stack: 'r', barMaxWidth: 16, itemStyle: { color }, data: r.meses.map(x => x[k]) })),
    });
  }

  // ---------- votos de 2026 (resultado oficial do TSE) ----------
  const CARGOS = [['presidente', 'Presidente'], ['governador', 'Governador'], ['senador', 'Senador'], ['deputado', 'Deputado federal']];
  function secaoVotos(v26, onde) {
    return `<div class="bloco__top"><h2 id="votos">Votos de 2026 ${esc(onde)}</h2><span class="contagem">resultado oficial, TSE</span></div>
      <div class="seg" role="group" aria-label="Cargo" id="segCargo">${CARGOS.filter(([c]) => v26[c] || v26[c + '1']).map(([c, r]) => `<button type="button" data-cargo="${c}">${r}</button>`).join('')}</div>
      <p class="bloco__sub" id="votosSub" style="margin-top:12px"></p><div id="tVotos"></div>`;
  }
  function votos(v26, nomeCsv, onde) {
    const bts = [...document.querySelectorAll('[data-cargo]')];
    if (!bts.length) return;
    const pinta = c => {
      bts.forEach(b => b.setAttribute('aria-pressed', b.dataset.cargo === c));
      const dois = !!v26[c + '1'], b1 = dois ? v26[c + '1'] : v26[c], b2 = v26[c + '2'];
      const t2 = b2 ? Object.fromEntries(b2.c.map(x => [x[0] + x[1], x])) : {};
      const linhas = b1.c.map(x => { const y = t2[x[0] + x[1]]; return { nome: x[0], partido: x[1], v: x[2], p: 100 * x[2] / b1.total, pid: x[3], el: x[4] || (y && y[4]) ? 1 : 0, v2: y ? y[2] : null, p2: y ? 100 * y[2] / b2.total : null }; });
      const cols = [{ id: 'nome', rot: 'Candidato', html: x => (x.pid ? lParl(x.pid, x.nome) : esc(x.nome)) + (x.el ? ' <span class="tag tag--congresso">eleito</span>' : ''), v: x => x.nome },
        { id: 'partido', rot: 'Partido', html: x => lPart(x.partido) },
        qtd(b2 ? 'Votos no 1º turno' : 'Votos', 'v'), { id: 'p', rot: b2 ? '% no 1º turno' : '% dos votos', cls: 'n', ordem: 'desc', html: x => pct(x.p), csv: x => x.p.toFixed(2).replace('.', ',') }];
      if (b2) cols.push(qtd('Votos no 2º turno', 'v2'), { id: 'p2', rot: '% no 2º turno', cls: 'n', ordem: 'desc', html: x => pct(x.p2), csv: x => x.p2 == null ? '' : x.p2.toFixed(2).replace('.', ',') });
      cols.push({ id: 'el', rot: 'Eleito', v: x => x.el ? 'sim' : 'não' });
      const fora = b1.n - linhas.length;
      document.getElementById('votosSub').innerHTML = `${num(b1.total)} votos em candidatos${b2 ? ' no 1º turno' : ''}${b2 ? ` e ${num(b2.total)} no 2º` : ''}. ${c === 'senador' ? 'Cada eleitor votou em dois nomes para o Senado. ' : ''}${c === 'deputado' ? 'Voto só na legenda do partido fica fora. ' : ''}${fora > 0 ? `A tabela traz os ${num(linhas.length)} mais votados ${esc(onde)}, de ${num(b1.n)}. ` : ''}O percentual é sobre os votos em candidatos.`;
      P.tabela('#tVotos', { linhas, nomeCsv: `votos_2026_${c}_${nomeCsv}`, ordenar: 'v', dir: 'desc', limite: 10, passo: 100, colunas: cols.filter(x => x.id !== 'el'), csvColunas: cols });
    };
    bts.forEach(b => b.onclick = () => { P.params({ cargo: b.dataset.cargo }, { cargo: bts[0].dataset.cargo }); pinta(b.dataset.cargo); });
    const pedido = P.param('cargo');
    pinta(bts.some(b => b.dataset.cargo === pedido) ? pedido : bts[0].dataset.cargo);
  }

  return { MES, mesAno, mesCurto, R, inteiro, val, qtd, cifra, dado, lista, rotAutor, tipoAutor, portalEmenda, fontes, NEGATIVO, temNegativo, incompletos, avisoMeses, repasses, secaoVotos, votos };
})();
