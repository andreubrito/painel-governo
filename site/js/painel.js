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
  // "AGUARDANDO LEITURA" → "Aguardando leitura" (texto que a fonte manda em maiúsculas); siglas ficam como estão
  const SIGLAS = /^(SF|CD|CN|CMO|CCJ|CCJC|CAE|CFT|MPV|MP|PLV|PL|PLP|PLN|PEC|PDL|STF|TCU|DOU|LOA|LDO|PPA|RICD|RISF|RCCN)$/;
  const NOMES_PROPRIOS = ['Câmara dos Deputados', 'Senado Federal', 'Congresso Nacional', 'Presidência da República', 'Poder Executivo', 'Ordem do Dia', 'Plenário', 'Mesa'];
  function frase(s) {
    s = String(s == null ? '' : s);
    if (!s || /[a-zà-ÿ]/.test(s)) return s;
    let t = s.split(/(\s+)/).map(p => (SIGLAS.test(p.replace(/[.,;:()]/g, '')) || /\d/.test(p) ? p : p.toLowerCase())).join('');
    NOMES_PROPRIOS.forEach(n => { t = t.replace(new RegExp('(^|[^a-zà-ÿ])' + n.toLowerCase() + '(?![a-zà-ÿ])', 'g'), '$1' + n); });
    return t.charAt(0).toUpperCase() + t.slice(1);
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

  // ---------- voltar do detalhe: a página reabre no mesmo ponto ----------
  const NAV = (performance.getEntriesByType && performance.getEntriesByType('navigation')[0]) || {};
  const VOLTANDO = NAV.type === 'back_forward';
  function sessao(ch, v) {
    try {
      if (v === undefined) return JSON.parse(sessionStorage.getItem(ch) || 'null');
      sessionStorage.setItem(ch, JSON.stringify(v));
    } catch (e) { /* navegador sem armazenamento */ }
    return null;
  }
  const chaveRolagem = () => 'painel:y:' + location.pathname + location.search;
  window.addEventListener('pagehide', () => sessao(chaveRolagem(), Math.round(window.scrollY)));
  function restaurarRolagem() {
    const y = VOLTANDO ? +sessao(chaveRolagem()) : 0;
    if (!(y > 0)) return;
    try { history.scrollRestoration = 'manual'; } catch (e) { /* navegador antigo */ }
    // o conteúdo chega aos poucos: insiste até a página ter altura e parar de crescer, e desiste se a pessoa rolar
    let mexeu = false, altura = 0, parada = 0, voltas = 0;
    const larga = () => { mexeu = true; };
    ['wheel', 'touchstart', 'keydown', 'mousedown'].forEach(ev => window.addEventListener(ev, larga, { once: true, passive: true }));
    const tenta = () => {
      if (mexeu || ++voltas > 50) return;
      const total = document.documentElement.scrollHeight, max = total - window.innerHeight;
      if (Math.abs(window.scrollY - Math.min(y, max)) > 2) window.scrollTo(0, Math.min(y, max));
      parada = total === altura ? parada + 1 : 0;
      altura = total;
      if (max >= y && parada >= 4) return;
      setTimeout(tenta, 100);
    };
    tenta();
  }
  document.addEventListener('DOMContentLoaded', restaurarRolagem);

  // ---------- tabela com ordenação e CSV ----------
  // colunas: [{id, rot, v: linha=>valor (para ordenar e CSV), html: linha=>html, cls, ordem:'asc'|'desc',
  //            bloco: 'tit'|'sobre'|'dest'|'txt'|'fora' (papel da coluna quando a tabela vira lista),
  //            htmlBloco: linha=>html (texto próprio para a lista)}]
  // op.celular: linha=>html do item da lista, quando o desenho automático não basta.
  // A tabela que não cabe na largura disponível vira uma lista de blocos, em qualquer tela: nada fica escondido
  // à direita. Papel padrão das colunas na lista: a primeira é o título, as de classe "larga" são texto corrido
  // e as demais viram pares "rótulo valor". Coluna sem valor não aparece.
  function tabela(alvo, op) {
    const caixa = typeof alvo === 'string' ? document.querySelector(alvo) : alvo;
    const st = { col: op.ordenar || null, dir: op.dir || 'desc', lim: op.limite || 100 };
    let emBlocos = false, largDecidida = -1;   // modo atual e a largura em que ele foi decidido
    let recemCriada = true;                    // filtro lido da URL na abertura não desfaz o estado guardado
    Promise.resolve().then(() => { recemCriada = false; });
    const chave = () => 'painel:tab:' + location.pathname + location.search + '#' + (caixa.id || '');
    if (VOLTANDO) {
      const g = sessao(chave());
      if (g) {
        if (g.col && op.colunas.some(c => c.id === g.col && !c.semOrdem)) { st.col = g.col; st.dir = g.dir === 'asc' ? 'asc' : 'desc'; }
        st.lim = Math.max(st.lim, +g.lim || 0);
      }
    }
    const guardar = () => sessao(chave(), st);
    function valor(c, l) { return c.v ? c.v(l) : l[c.id]; }
    function celula(c, l) { return c.html ? c.html(l) : esc(valor(c, l) == null ? '—' : valor(c, l)); }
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

    // --- lista de blocos ---
    const temTit = op.colunas.some(c => c.bloco === 'tit');
    const papel = c => c.bloco || (c === op.colunas[0] ? (temTit ? 'sobre' : 'tit') : /\blarga\b/.test(c.cls || '') ? 'txt' : 'par');
    const semTexto = h => { const t = String(h).replace(/<[^>]*>/g, '').trim(); return !t || t === '—'; };
    const emLinha = (h, sep) => String(h).replace(/\s*<br\s*\/?>\s*/gi, sep || ' ');
    function bloco(l) {
      if (op.celular) return op.celular(l);
      const p = { sobre: [], tit: [], dest: [], txt: [], par: [] };
      op.colunas.forEach(c => {
        const k = papel(c);
        if (!p[k]) return;
        const h = c.htmlBloco ? c.htmlBloco(l) : celula(c, l);
        if (k === 'tit' || !semTexto(h)) p[k].push([c, h]);
      });
      const junta = (xs, f) => xs.map(x => (f ? f(x[1]) : x[1])).join(' ');
      const dest = p.dest.length ? `<b class="blk__dest">${junta(p.dest, emLinha)}</b>` : '';
      return (p.sobre.length
        ? `<div class="blk__l1"><span>${junta(p.sobre, emLinha)}</span>${dest}</div><div class="blk__tit">${junta(p.tit)}</div>`
        : `<div class="blk__l1"><span class="blk__tit">${junta(p.tit)}</span>${dest}</div>`)
        + p.txt.map(x => `<div class="blk__txt">${x[1]}</div>`).join('')
        + (p.par.length ? `<div class="blk__meta">${p.par.map(([c, h]) => `<span class="blk__par"><span>${esc(c.rot)}</span> ${emLinha(h, ', ')}</span>`).join(' ')}</div>` : '');
    }

    function pintar(ls, mostra, blocos) {
      const vazio = op.vazio || 'Nada a mostrar com estes filtros.';
      const ordenaveis = op.colunas.filter(c => !c.semOrdem);
      const semOrdemEscolhida = !(st.col && ordenaveis.some(c => c.id === st.col));
      const ordem = blocos && mostra.length > 1 && ordenaveis.length ? `<span class="tab-ordem"><label><span>Ordenar por</span> <select class="sel" data-ordem>${semOrdemEscolhida ? '<option value="">ordem da fonte</option>' : ''}${ordenaveis.map(c => `<option value="${esc(c.id)}"${c.id === st.col ? ' selected' : ''}>${esc(c.rot)}</option>`).join('')}</select></label>`
        + `<button class="bt bt--leve" type="button" data-dir aria-label="Inverter a ordem"${semOrdemEscolhida ? ' disabled' : ''}>${st.dir === 'asc' ? '▲ Crescente' : '▼ Decrescente'}</button></span>` : '';
      let corpo;
      if (blocos) {
        corpo = mostra.length ? `<ul class="blocos" role="list">${mostra.map(l => `<li class="blk">${bloco(l)}</li>`).join('')}</ul>` : `<p class="vazio">${vazio}</p>`;
      } else {
        const cab = op.colunas.map(c => `<th scope="col" class="${c.cls || ''}"${st.col === c.id ? ` aria-sort="${st.dir === 'asc' ? 'ascending' : 'descending'}"` : ''}>${c.semOrdem ? esc(c.rot) : `<button type="button" data-col="${c.id}">${esc(c.rot)}</button>`}</th>`).join('');
        const linhas = mostra.length ? mostra.map(l => '<tr>' + op.colunas.map(c => `<td class="${c.cls || ''}">${celula(c, l)}</td>`).join('') + '</tr>').join('')
          : `<tr><td colspan="${op.colunas.length}" class="vazio">${vazio}</td></tr>`;
        corpo = `<div class="tab-rol"><table class="tab"><thead><tr>${cab}</tr></thead><tbody>${linhas}</tbody></table></div>`;
      }
      caixa.innerHTML = `<div class="tab-caixa${blocos ? ' tab-caixa--blocos' : ''}"><div class="tab-barra"><span class="contagem">${op.contagem ? op.contagem(ls.length) : num(ls.length) + (blocos ? (ls.length === 1 ? ' item' : ' itens') : (ls.length === 1 ? ' linha' : ' linhas'))}</span>${op.semCsv ? '' : '<button class="bt bt--leve" type="button" data-csv>Baixar CSV</button>'}${ordem}</div>
        ${corpo}
        ${ls.length > st.lim ? `<div class="tab-mais"><button class="bt" type="button" data-mais>Mostrar mais ${num(Math.min(op.passo || 100, ls.length - st.lim))} de ${num(ls.length - st.lim)}</button></div>` : ''}</div>`;
      const ordenarPor = (c, foco) => {
        if (st.col === c) st.dir = st.dir === 'asc' ? 'desc' : 'asc';
        else { st.col = c; const col = op.colunas.find(x => x.id === c); st.dir = col.ordem || 'asc'; }
        guardar(); desenhar();
        const f = foco && caixa.querySelector(foco);
        if (f) f.focus();
      };
      caixa.querySelectorAll('th button').forEach(b => { b.onclick = () => ordenarPor(b.dataset.col, `th button[data-col="${b.dataset.col}"]`); });
      const sel = caixa.querySelector('[data-ordem]');
      if (sel) sel.onchange = () => { if (sel.value) ordenarPor(sel.value, '[data-ordem]'); };
      const dir = caixa.querySelector('[data-dir]');
      if (dir) dir.onclick = () => ordenarPor(st.col, '[data-dir]');
      const mais = caixa.querySelector('[data-mais]');
      if (mais) mais.onclick = () => { st.lim += op.passo || 100; guardar(); desenhar(); };
      const csvb = caixa.querySelector('[data-csv]');
      if (csvb) csvb.onclick = () => baixarCsv(op.nomeCsv || 'tabela', op.colunas.filter(c => !c.semCsv), ordenadas());
    }
    const naoCabe = () => {
      const rol = caixa.querySelector('.tab-rol'), tab = rol && rol.querySelector('.tab');
      return !!tab && tab.getBoundingClientRect().width > rol.getBoundingClientRect().width + 1;
    };
    function desenhar() {
      const ls = ordenadas(), mostra = ls.slice(0, st.lim);
      const w = caixa.clientWidth;
      // já em lista e a largura não mudou: continua em lista (um filtro não faz a tela trocar de forma)
      if (emBlocos && w === largDecidida) { pintar(ls, mostra, true); return; }
      const y = window.scrollY;
      pintar(ls, mostra, false);
      emBlocos = w > 0 && naoCabe();
      largDecidida = w;
      if (emBlocos) {
        pintar(ls, mostra, true);
        if (Math.abs(window.scrollY - y) > 1) window.scrollTo(0, y);
      }
    }
    desenhar();
    // a largura disponível mudou (janela, aba que aparece, letra que terminou de carregar): decide de novo
    function reavaliar() {
      const w = caixa.clientWidth;
      if (!w || w === largDecidida) return;
      if (emBlocos || naoCabe()) desenhar(); else largDecidida = w;
    }
    if (window.ResizeObserver) new ResizeObserver(() => requestAnimationFrame(reavaliar)).observe(caixa);
    else window.addEventListener('resize', reavaliar);
    if (document.fonts && document.fonts.status !== 'loaded') document.fonts.ready.then(() => { largDecidida = -1; if (caixa.isConnected) desenhar(); });
    return { redesenhar(linhas) { op.linhas = linhas; if (!recemCriada) { st.lim = op.limite || 100; guardar(); } desenhar(); } };
  }

  // linha de pares "rótulo valor" de um bloco, para os modelos próprios (op.celular); par sem valor não entra
  function pares(xs) {
    const v = xs.filter(x => x && x[1] != null && x[1] !== '' && x[1] !== '—' && x[1] !== false);
    return v.length ? `<div class="blk__meta">${v.map(([r, h]) => `<span class="blk__par">${r ? `<span>${esc(r)}</span> ` : ''}${h}</span>`).join(' ')}</div>` : '';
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
  // Gráfico não escreve cor: lê o token do estilo (painel.css). P.cor('camara') devolve o valor de --camara.
  const tokens = {};
  function cor(nome) {
    if (!(nome in tokens)) tokens[nome] = getComputedStyle(document.documentElement).getPropertyValue('--' + nome).trim();
    return tokens[nome];
  }
  // os quatro tons de uma série: da Casa (camara, senado) ou, fora de uma Casa, do petróleo da marca
  function tons(casa) {
    const b = casa === 'camara' || casa === 'senado' ? casa : 'marca';
    return [cor(b), cor(b + '-2'), cor(b + '-3'), cor(b + '-4')];
  }
  function grafico(el, opcao) {
    if (!window.echarts) return null;
    const g = echarts.init(el, null, { renderer: 'svg' });
    g.setOption(Object.assign({ textStyle: { fontFamily: 'Archivo, Arial, sans-serif', color: cor('ink') }, animation: false }, opcao));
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
    CFG, CASAS, FONTES, VOTOS, esc, semAcento, json, num, pct, data, dataCurta, dataHora, diaSemana, hojeISO, rotProp, chaveDeTexto, frase, pares,
    lParl, lPart, lProp, lVot, tagCasa, fatia, fonte, fonteDe, param, params, tabela, baixarCsv, lista, salvarLista, botaoAcompanhar,
    carregando, falha, grafico, cor, tons,
  };
})();
