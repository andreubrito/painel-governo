/* Peças comuns das páginas de município, de estado e da lista: formato de valor, fontes e aviso de mês incompleto. */
window.F = (function () {
  'use strict';
  const { num, reaisCsv } = P;
  const MES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
  const mesAno = m => `${MES[m % 100 - 1]} de ${Math.floor(m / 100)}`;
  const inteiro = v => v == null ? '—' : (Math.round(v) < 0 ? '-' : '') + 'R$ ' + num(Math.abs(Math.round(v)));
  // colunas de P.tabela: valor em reais e quantidade
  const val = (rot, id, extra) => Object.assign({ id, rot, cls: 'n', ordem: 'desc', v: x => x[id], html: x => inteiro(x[id]), csv: x => reaisCsv(x[id]) }, extra || {});
  const qtd = (rot, id, extra) => Object.assign({ id, rot, cls: 'n', ordem: 'desc', v: x => x[id], html: x => num(x[id]) }, extra || {});
  const lista = xs => xs.length < 2 ? xs.join('') : xs.slice(0, -1).join(', ') + ' e ' + xs[xs.length - 1];
  const portalEmenda = c => `https://portaldatransparencia.gov.br/emendas/detalhe?codigoEmenda=${encodeURIComponent(c)}`;

  // várias fontes numa linha só, sem repetir nome; a data é a da coleta mais antiga entre elas. ['perfil', 'Inep'] cita só esses nomes da fonte
  function fontes(ref, ids, extra) {
    const fs = ids.map(k => !Array.isArray(k) ? ref.fontes[k] : ref.fontes[k[0]] && { ...ref.fontes[k[0]], fontes: k.slice(1) }).filter(Boolean);
    return !fs.length ? '' : P.fonte({ fontes: [...new Set(fs.flatMap(f => f.fontes))], atualizado_em: fs.map(f => f.atualizado_em).filter(Boolean).sort()[0] }, extra);
  }
  // "novembro e dezembro de 2026": meses que o Portal ainda não fechou
  function incompletos(ref) {
    const ms = (ref.rep && ref.rep.incompletos) || [];
    if (!ms.length) return '';
    const mesmo = ms.every(m => Math.floor(m / 100) === Math.floor(ms[0] / 100));
    return mesmo ? `${lista(ms.map(m => MES[m % 100 - 1]))} de ${Math.floor(ms[0] / 100)}` : lista(ms.map(mesAno));
  }
  function avisoMeses(ref) {
    const t = incompletos(ref);
    return t ? `* Os dados de ${t} ainda estão incompletos na fonte: o Portal publica o FPM e o Fundeb do mês com atraso.` : '';
  }

  // as cidades da lista que o mapa não traz: a ilha fica longe da costa e a malha do IBGE é anterior a quem se instalou depois
  function foraDoMapa(ls, noMapa) {
    const l = ls.filter(m => !noMapa.has(m.id));
    return !l.length || l.length > 5 ? '' : `Fora do desenho: ${lista(l.map(m => `${P.esc(m.nome)} (${m.id === '2605459' ? 'longe da costa' : 'mais nova que o mapa do IBGE'})`))}.`;
  }

  return { MES, lista, mesAno, val, qtd, portalEmenda, fontes, avisoMeses, foraDoMapa };
})();
