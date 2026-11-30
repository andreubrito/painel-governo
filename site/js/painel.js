/* Painel de Governo · funções comuns a todas as páginas (sem framework) */
(function () {
  'use strict';
  const CFG = window.PAINEL || {};
  const cache = {};
  const CASAS = { camara: 'Câmara', senado: 'Senado', congresso: 'Congresso' };
  const FONTES = { camara: 'Câmara dos Deputados', senado: 'Senado Federal', congresso: 'Congresso Nacional', tse: 'TSE' };
  const VOTOS = { S: 'Sim', N: 'Não', A: 'Abstenção', O: 'Obstrução', P: 'Presidente', X: 'Não votou', L: 'Liberado' };
  const MESES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }
  function semAcento(s) {
    return String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
  }

  async function json(caminho) {
    if (!cache[caminho]) {
      cache[caminho] = fetch('/recortes/' + caminho, { credentials: 'same-origin' }).then(r => {
        if (r.status === 401) { location.href = '/login?volta=' + encodeURIComponent(location.pathname + location.search); throw new Error('sessão expirada'); }
        if (!r.ok) throw new Error(r.status === 404 ? 'não encontrado' : 'erro ' + r.status);
        return r.json();
      });
      cache[caminho].catch(() => delete cache[caminho]);
    }
    return cache[caminho];
  }

  // ---------- formatos ----------
  const nf = new Intl.NumberFormat('pt-BR');
  function num(n) { return n == null || n === '' ? '—' : nf.format(n); }
  function pct(n, casas) { return n == null ? '—' : n.toLocaleString('pt-BR', { minimumFractionDigits: casas == null ? 1 : casas, maximumFractionDigits: casas == null ? 1 : casas }) + '%'; }
  function data(s) {
    if (!s) return '—';
    const m = String(s).match(/^(\d{4})-(\d{2})-(\d{2})/);
    return m ? `${m[3]}/${m[2]}/${m[1]}` : String(s);
  }
  function dataCurta(s) {
    const m = String(s || '').match(/^(\d{4})-(\d{2})-(\d{2})/);
    return m ? `${+m[3]} ${MESES[+m[2] - 1]}` : '—';
  }
  function dataHora(s) {
    if (!s) return '—';
    const m = String(s).match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
    return m ? `${m[3]}/${m[2]}/${m[1]} ${m[4]}h${m[5]}` : data(s);
  }
  function diaSemana(s) {
    const d = new Date(String(s).slice(0, 10) + 'T12:00:00');
    return d.toLocaleDateString('pt-BR', { weekday: 'long' });
  }
  function hojeISO() {
    return new Date(Date.now() - 3 * 3600e3).toISOString().slice(0, 10);
  }
  function rotProp(k) {
    if (!k) return '';
    const p = String(k).split('-');
    return p.length >= 3 ? `${p[0]} ${p[1]}/${p[2]}` : k;
  }
  function chaveDeTexto(t) {
    const m = String(t || '').toUpperCase().match(/\b(PLP|PEC|MPV|MP|PLN|PDL|PLV|PL)\s*(?:N[º°.]?\s*)?(\d{1,5})\s*[\/\-. ]\s*(\d{2,4})\b/);
    if (!m) return null;
    let ano = m[3];
    if (ano.length === 2) ano = (+ano > 50 ? '19' : '20') + ano;
    return `${m[1] === 'MP' ? 'MPV' : m[1]}-${+m[2]}-${ano}`;
  }

  // ---------- links ----------
  function lParl(id, nome) { return id ? `<a href="/parlamentar?id=${encodeURIComponent(id)}">${esc(nome || id)}</a>` : esc(nome || ''); }
  function lPart(s) { return s ? `<a href="/partido?sigla=${encodeURIComponent(s)}">${esc(s)}</a>` : ''; }
  function lProp(k, texto) { return k ? `<a href="/proposicao?id=${encodeURIComponent(k)}">${esc(texto || rotProp(k))}</a>` : esc(texto || ''); }
  function lVot(id, texto) { return `<a href="/congresso/votacoes?id=${encodeURIComponent(id)}">${esc(texto)}</a>`; }
  function tagCasa(c) { return c ? `<span class="tag tag--${c}">${CASAS[c] || c}</span>` : ''; }
  function fatia(k) { const n = parseInt(String(k).split('-')[1], 10); return isNaN(n) ? 0 : n % (CFG.fatias || 512); }

  // ---------- fonte e data em cada bloco ----------
  function fonte(f, extra) {
    if (!f) return '';
    const nomes = (f.fontes || []).join(', ');
    return `<p class="fonte">Fonte: <b>${esc(nomes)}</b>${f.atualizado_em ? ' · dados coletados em ' + esc(dataHora(f.atualizado_em)) : ''}${extra ? ' · ' + extra : ''}</p>`;
  }
  // rapida: o bloco é refeito pela rotina rápida dos horários do dia (agenda, pauta, votações recentes, tramitação do Executivo);
  // vale a data mais nova entre a coleta completa e a rápida de cada fonte
  function fonteDe(ids, meta, extra, rapida) {
    const datas = ids.map(i => {
      const f = meta && meta.fontes && meta.fontes[i];
      if (!f) return null;
      return [f.atualizado_em, rapida ? f.rapida_em : null].filter(Boolean).sort().pop() || null;
    }).filter(Boolean).sort();
    return fonte({ fontes: ids.map(i => FONTES[i]), atualizado_em: datas[0] }, extra);
  }

  // ---------- URL ----------
  function param(n, padrao) { const v = new URLSearchParams(location.search).get(n); return v == null || v === '' ? (padrao == null ? null : padrao) : v; }
  function params(obj, padroes) {
    const u = new URLSearchParams(location.search);
    Object.entries(obj).forEach(([k, v]) => {
      if (v == null || v === '' || v === false || (padroes && padroes[k] === v)) u.delete(k); else u.set(k, v === true ? '1' : v);
    });
    const q = u.toString();
    history.replaceState(null, '', location.pathname + (q ? '?' + q : '') + location.hash);
  }

  // ---------- tabela com ordenação e CSV ----------
  // colunas: [{id, rot, v: linha=>valor (para ordenar e CSV), html: linha=>html, cls, ordem:'asc'|'desc'}]
  function tabela(alvo, op) {
    const caixa = typeof alvo === 'string' ? document.querySelector(alvo) : alvo;
    const st = { col: op.ordenar || null, dir: op.dir || 'desc', lim: op.limite || 100 };
    function valor(c, l) { return c.v ? c.v(l) : l[c.id]; }
    function ordenadas() {
      const ls = op.linhas.slice();
      const c = st.col && op.colunas.find(x => x.id === st.col);
      if (c) {
        const m = st.dir === 'asc' ? 1 : -1;
        ls.sort((a, b) => {
          const x = valor(c, a), y = valor(c, b);
          if (x == null && y == null) return 0;
          if (x == null) return 1;
          if (y == null) return -1;
          return (typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y), 'pt-BR', { numeric: true })) * m;
        });
      }
      return ls;
    }
    function desenhar() {
      const ls = ordenadas();
      const mostra = ls.slice(0, st.lim);
      const cab = op.colunas.map(c => `<th scope="col" class="${c.cls || ''}"${st.col === c.id ? ` aria-sort="${st.dir === 'asc' ? 'ascending' : 'descending'}"` : ''}>${c.semOrdem ? esc(c.rot) : `<button type="button" data-col="${c.id}">${esc(c.rot)}</button>`}</th>`).join('');
      const corpo = mostra.length ? mostra.map(l => '<tr>' + op.colunas.map(c => `<td class="${c.cls || ''}">${c.html ? c.html(l) : esc(valor(c, l) == null ? '—' : valor(c, l))}</td>`).join('') + '</tr>').join('')
        : `<tr><td colspan="${op.colunas.length}" class="vazio">${op.vazio || 'Nada a mostrar com estes filtros.'}</td></tr>`;
      caixa.innerHTML = `<div class="tab-caixa"><div class="tab-barra"><span class="contagem">${op.contagem ? op.contagem(ls.length) : num(ls.length) + (ls.length === 1 ? ' linha' : ' linhas')}</span>${op.semCsv ? '' : '<button class="bt bt--leve" type="button" data-csv>Baixar CSV</button>'}</div>
        <div class="tab-rol"><table class="tab"><thead><tr>${cab}</tr></thead><tbody>${corpo}</tbody></table></div>
        ${ls.length > st.lim ? `<div class="tab-mais"><button class="bt" type="button" data-mais>Mostrar mais ${num(Math.min(op.passo || 100, ls.length - st.lim))} de ${num(ls.length - st.lim)}</button></div>` : ''}</div>`;
      caixa.querySelectorAll('th button').forEach(b => b.onclick = () => {
        const c = b.dataset.col;
        if (st.col === c) st.dir = st.dir === 'asc' ? 'desc' : 'asc';
        else { st.col = c; const col = op.colunas.find(x => x.id === c); st.dir = col.ordem || 'asc'; }
        desenhar();
      });
      const mais = caixa.querySelector('[data-mais]');
      if (mais) mais.onclick = () => { st.lim += op.passo || 100; desenhar(); };
      const csvb = caixa.querySelector('[data-csv]');
      if (csvb) csvb.onclick = () => baixarCsv(op.nomeCsv || 'tabela', op.colunas.filter(c => !c.semCsv), ordenadas());
    }
    desenhar();
    return { redesenhar(linhas) { op.linhas = linhas; st.lim = op.limite || 100; desenhar(); } };
  }

  function baixarCsv(nome, colunas, linhas) {
    const q = v => { const s = v == null ? '' : String(v); return /[;"\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
    const val = (c, l) => (c.csv ? c.csv(l) : c.v ? c.v(l) : l[c.id]);
    const txt = [colunas.map(c => q(c.rot)).join(';')].concat(linhas.map(l => colunas.map(c => q(val(c, l))).join(';'))).join('\r\n');
    const rodape = `\r\n\r\n"Fonte: ${(CFG.nome || 'Painel de Governo')}, dados públicos. Exportado em ${new Date().toLocaleString('pt-BR')}"`;
    const blob = new Blob(['﻿' + txt + rodape], { type: 'text/csv;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `${nome}_${hojeISO()}.csv`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }

  // ---------- acompanhar (lista pessoal neste navegador) ----------
  const CH = 'painel-governo:acompanhar';
  function lista() { try { return JSON.parse(localStorage.getItem(CH) || '[]'); } catch (e) { return []; } }
  function salvarLista(l) { try { localStorage.setItem(CH, JSON.stringify(l)); } catch (e) { /* navegador sem armazenamento */ } }
  function acompanha(tipo, id) { return lista().some(x => x.tipo === tipo && x.id === id); }
  function botaoAcompanhar(tipo, id, rotulo) {
    const b = document.createElement('button');
    b.className = 'bt acomp'; b.type = 'button';
    const pinta = () => { const on = acompanha(tipo, id); b.setAttribute('aria-pressed', on); b.textContent = on ? 'Acompanhando' : 'Acompanhar'; b.title = on ? 'Tirar da sua lista' : 'Pôr na sua lista (fica neste navegador)'; };
    b.onclick = () => {
      let l = lista();
      if (acompanha(tipo, id)) l = l.filter(x => !(x.tipo === tipo && x.id === id)); else l.push({ tipo, id, rotulo, desde: hojeISO() });
      salvarLista(l); pinta();
    };
    pinta();
    return b;
  }

  // ---------- estados da página ----------
  function carregando(el, txt) { (typeof el === 'string' ? document.querySelector(el) : el).innerHTML = `<p class="carregando">${esc(txt || 'Carregando…')}</p>`; }
  function falha(el, e, o) {
    const alvo = typeof el === 'string' ? document.querySelector(el) : el;
    alvo.innerHTML = `<p class="erro">Não foi possível carregar ${esc(o || 'estes dados')} (${esc(e && e.message || e)}). Veja a <a href="/dados">saúde dos dados</a>.</p>`;
    if (window.console) console.warn(e);
  }

  // ---------- gráficos (ECharts 5.5.1, só onde a página pede) ----------
  const graficos = [];
  function grafico(el, opcao) {
    if (!window.echarts) return null;
    const g = echarts.init(el, null, { renderer: 'svg' });
    g.setOption(Object.assign({ textStyle: { fontFamily: 'Archivo, Arial, sans-serif', color: '#101513' }, animation: false }, opcao));
    graficos.push(g);
    return g;
  }
  let tRes;
  window.addEventListener('resize', () => { clearTimeout(tRes); tRes = setTimeout(() => graficos.forEach(g => { try { g.resize(); } catch (e) { /* removido */ } }), 120); });

  // ---------- topo: menu, conta, rota atual, demonstração ----------
  function iniciarTopo() {
    const rota = location.pathname.replace(/\.html$/, '').replace(/\/$/, '') || '/';
    document.querySelectorAll('.nav a').forEach(a => { if (a.dataset.rota === rota) a.setAttribute('aria-current', 'page'); });
    const bt = document.getElementById('menuBt'), nav = document.getElementById('nav');
    if (bt) bt.onclick = () => { const on = nav.classList.toggle('aberta'); bt.setAttribute('aria-expanded', on); };
    const q = param('q');
    const inp = document.getElementById('buscaTopo');
    if (inp && q && rota === '/busca') inp.value = q;
    const conta = document.getElementById('conta');
    if (CFG.demo) {
      const f = document.getElementById('faixaDemo'); if (f) f.hidden = false;
    } else if (conta) {
      fetch('/api/auth/me', { credentials: 'same-origin' }).then(r => r.ok ? r.json() : null).then(u => {
        if (u && u.email) {
          conta.innerHTML = `${esc(u.email)} · <button type="button" id="sair">Sair</button>`;
          document.getElementById('sair').onclick = () => fetch('/api/auth/logout', { method: 'POST', credentials: 'same-origin' }).finally(() => { location.href = '/login'; });
        }
      }).catch(() => {});
    }
    json('meta.json').then(m => {
      const g = document.getElementById('geradoEm');
      if (g && m.gerado_em) g.textContent = 'Recortes gerados em ' + dataHora(m.gerado_em);
    }).catch(() => {});
  }
  document.addEventListener('DOMContentLoaded', iniciarTopo);

  window.P = {
    CFG, CASAS, FONTES, VOTOS, esc, semAcento, json, num, pct, data, dataCurta, dataHora, diaSemana, hojeISO, rotProp, chaveDeTexto,
    lParl, lPart, lProp, lVot, tagCasa, fatia, fonte, fonteDe, param, params, tabela, baixarCsv, lista, salvarLista, botaoAcompanhar,
    carregando, falha, grafico,
  };
})();
