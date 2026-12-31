/* Funções comuns a todas as páginas (sem framework) */
(function () {
  'use strict';
  const CFG = window.PAINEL || {}, NO_LOGIN = /^\/login\/?$/.test(location.pathname);
  const cache = {};
  const CASAS = { camara: 'Câmara', senado: 'Senado', congresso: 'Congresso' };
  const FONTES = { camara: 'Câmara dos Deputados', senado: 'Senado Federal', congresso: 'Congresso Nacional', tse: 'TSE', discursos: 'Discursos', emendas: 'Portal da Transparência',
    municipios: 'IBGE', empenhos: 'Portal da Transparência (empenhos de emendas)', transferencias: 'Portal da Transparência (repasses)', eleicoes: 'TSE (eleitos e votos por município)', historico: 'TSE (prefeitos desde 2004 e 2º turno desde 2002)', carreiras: 'TSE e Câmara dos Deputados (candidaturas e cargos)',
    bolsa_familia: 'Ministério do Desenvolvimento e Assistência Social', mcmv: 'Ministério das Cidades', mais_medicos: 'Ministério da Saúde', novo_pac: 'Transferegov.br (Novo PAC)', cauc: 'Tesouro Nacional (CAUC)', orcamento: 'Ministério do Planejamento e Orçamento (Siop)', ministerios: 'Siorg (órgãos do governo federal)', titulares: 'e-Agendas (Controladoria-Geral da União)', agendas: 'e-Agendas (Controladoria-Geral da União)', viagens: 'Portal da Transparência (Controladoria-Geral da União)', manchetes: 'Agência Câmara, Agência Senado, Agência Gov, Agência Brasil e Advocacia-Geral da União', supremo: 'Senado Federal (decisões do Supremo no Diário Oficial)', publicacoes: 'Portais dos ministérios no gov.br e Biblioteca da Funag', carta: 'IBGE (base cartográfica)', perfil: 'IBGE, Atlas do Desenvolvimento Humano, Inep, Ministério da Saúde e Tesouro Nacional',
    prefeitos_tse: 'TSE (prefeitos e dirigentes de partido)', cadsuas: 'CadSUAS (MDS)', digisus: 'DigiSUS (Ministério da Saúde)', diarios_municipais: 'Diários oficiais dos municípios', noticias_prefeitos: 'Imprensa (Projeto GDELT)', sites_prefeituras: 'Sites das prefeituras' };
  const UFS = { AC: 'Acre', AL: 'Alagoas', AP: 'Amapá', AM: 'Amazonas', BA: 'Bahia', CE: 'Ceará', DF: 'Distrito Federal', ES: 'Espírito Santo', GO: 'Goiás', MA: 'Maranhão', MT: 'Mato Grosso', MS: 'Mato Grosso do Sul', MG: 'Minas Gerais', PA: 'Pará', PB: 'Paraíba', PR: 'Paraná', PE: 'Pernambuco', PI: 'Piauí', RJ: 'Rio de Janeiro', RN: 'Rio Grande do Norte', RS: 'Rio Grande do Sul', RO: 'Rondônia', RR: 'Roraima', SC: 'Santa Catarina', SP: 'São Paulo', SE: 'Sergipe', TO: 'Tocantins' };
  // "de Pernambuco", "da Bahia", "do Acre"
  const DA = ['BA', 'PB'], DO = ['AC', 'AP', 'AM', 'CE', 'DF', 'ES', 'MA', 'PA', 'PR', 'PI', 'RJ', 'RN', 'RS', 'TO'];
  const deUf = uf => `${DA.includes(uf) ? 'da' : DO.includes(uf) ? 'do' : 'de'} ${UFS[uf] || uf}`;
  const maiuscula = t => String(t).charAt(0).toUpperCase() + String(t).slice(1);
  // no telão a página inteira cresce (painel.css, --z): o cursor e getBoundingClientRect vêm em pixels da tela, e o que se escreve no estilo, em pixels da página.
  // Onde o navegador não informa essa ampliação, a página não cresce (.sem-zoom)
  const zoom = () => document.documentElement.currentCSSZoom || 1;
  const hora = h => h ? String(h).replace(/^0(?=\d)/, '').replace(/:00$/, 'h').replace(':', 'h') : '';   // 09:30 vira 9h30; 14:00, 14h
  // "MARIA DAS DORES E SILVA" → "Maria das Dores e Silva"; o que já vem com minúsculas fica como está
  const nomeProprio = t => t !== t.toUpperCase() ? t : t.toLowerCase().split(/\s+/).map((p, i) => i && /^(d[aeo]s?|e|d')$/.test(p) ? p : p.split('-').map(maiuscula).join('-')).join(' ');
  const VOTOS = { S: 'Sim', N: 'Não', A: 'Abstenção', O: 'Obstrução', P: 'Presidente', X: 'Não votou', L: 'Liberado' };
  const MESES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])).replace(/R\$ (?=\d)/g, 'R$\u00a0');   // o valor não se separa do cifrão no fim da linha
  }
  function semAcento(s) {
    return String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
  }

  async function json(caminho) {
    if (!cache[caminho]) {
      cache[caminho] = fetch('/recortes/' + caminho, { credentials: 'same-origin' }).then(r => {
        if (r.status === 401) { if (!NO_LOGIN) location.href = '/login?err=entre&next=' + encodeURIComponent(location.pathname + location.search); throw new Error('sessão expirada'); }
        if (!r.ok) throw Object.assign(new Error(r.status === 404 ? 'não encontrado' : 'erro ' + r.status), r.status === 404 ? { ausente: caminho } : {});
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
  // dinheiro: R$ 1.234.567,89 por extenso; curto (cifras e gráficos) em mil, mi, bi e tri, sempre com a unidade escrita
  function reais(v, curto) {
    if (v == null || v === '' || isNaN(v)) return '—';
    if (v < 0) return '-' + reais(-v, curto);
    if (!curto) return 'R$ ' + v.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const a = Math.abs(v), f = (x, c) => x.toLocaleString('pt-BR', { minimumFractionDigits: c, maximumFractionDigits: c });
    if (a >= 1e12) return `R$ ${f(v / 1e12, 2)} tri`;
    if (a >= 1e9) return `R$ ${f(v / 1e9, a >= 1e11 ? 1 : 2)} bi`;
    if (a >= 1e6) return `R$ ${f(v / 1e6, a >= 1e8 ? 0 : 1)} mi`;
    if (a >= 1e3) return `R$ ${f(v / 1e3, 0)} mil`;
    return 'R$ ' + f(v, 0);
  }
  // valor para o CSV: vírgula decimal, que a planilha em português lê como número
  function reaisCsv(v) { return v == null || isNaN(v) ? '' : Number(v).toFixed(2).replace('.', ','); }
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
    return m && m[4] + m[5] !== '0000' ? `${m[3]}/${m[2]}/${m[1]} ${m[4]}h${m[5]}` : data(s);   // meia-noite exata é data sem hora
  }
  function diaSemana(s) {
    const d = new Date(String(s).slice(0, 10) + 'T12:00:00');
    return d.toLocaleDateString('pt-BR', { weekday: 'long' });
  }
  function hojeISO() {
    return new Date(Date.now() - 3 * 3600e3).toISOString().slice(0, 10);
  }
  // Dias de hoje até a data, no calendário de Brasília. Os recortes contam do dia da coleta, e entre a meia-noite e a rotina da
  // manhã, ou quando ela atrasa, esse dia já passou.
  const faltam = d => d ? Math.round((Date.parse(String(d).slice(0, 10)) - Date.parse(hojeISO())) / 864e5) : null;
  // hoje.json levado ao dia de verdade: "amanhã" vira "hoje", prazo que passou sai e a pauta é a do dia. "coleta" guarda o dia do dado.
  function noDia(h) {
    const hoje = hojeISO(), Qd = h.quadro, prox = h.proximo_evento;
    if (hoje <= h.hoje) return h;
    const evs = [...(h.pauta_semana || []), ...(prox ? [prox] : [])];
    return { ...h, hoje, coleta: h.hoje, fora_hoje: [], pauta_hoje: evs.filter(e => e.data === hoje), pauta_semana: (h.pauta_semana || []).filter(e => e.data > hoje),
      proximo_evento: prox && prox.data > hoje ? prox : null, recesso: h.recesso && hoje < h.recesso.fim ? h.recesso : null,
      prazos_7: [...(h.prazos_7 || []), ...(h.prazos_folga || [])].map(p => ({ ...p, dias: faltam(p.fim) })).filter(p => p.dias >= 0 && p.dias <= 7),
      quadro: Qd && { ...Qd, mpvs: (Qd.mpvs || []).map(m => [m[0], m[1], m[2], faltam(m[2]), ...m.slice(4)]).filter(m => m[3] == null || m[3] >= 0) } };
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
  // órgão por extenso: o nome que a fonte dá e a sigla entre parênteses quando ela é de uso corrente (só letras e não é
  // o começo do próprio nome, como PLEN e MESA). Sem nome conhecido, fica a sigla. nomes = { sigla: nome }, do recorte
  function orgaoTxt(sigla, nomes) {
    if (!sigla) return '';
    const n = nomes && nomes[sigla];
    if (!n) return String(sigla);
    return /^[A-Z]{2,9}$/.test(sigla) && !semAcento(n).replace(/\s/g, '').startsWith(sigla.toLowerCase()) ? `${n} (${sigla})` : n;
  }
  function orgao(sigla, nomes) {
    const t = orgaoTxt(sigla, nomes), m = t.match(/^(.*) (\([A-Z]{2,9}\))$/);
    return m ? `${esc(m[1])} <small class="sg">${esc(m[2])}</small>` : esc(t);
  }
  // em coluna estreita: a sigla da comissão (ou a Secretaria-Geral da Mesa, para as seções dela), com o nome inteiro na dica
  function orgaoCurto(sigla, nomes) {
    const t = orgaoTxt(sigla, nomes), m = t.match(/^(.*) \(([A-Z]{2,9})\)$/), sgm = /\(SGM\)$/.test(sigla) && t !== sigla;
    if (t.length <= 30 || !(m || sgm)) return orgao(sigla, nomes);
    const nome = m ? m[1] : t;
    return `<span class="abr" data-d="${esc(nome)}">${sgm ? 'Secretaria-Geral da Mesa' : esc(m[2])}<span class="vis-oculto">, ${esc(nome)}</span></span>`;
  }
  function chaveDeTexto(t) {
    const m = String(t || '').toUpperCase().match(/\b(PLP|PLS|PLC|PEC|MPV|MP|PLN|PDL|PDC|PDS|PLV|PRS|PRC|MSF|OFS|SCD|MSC|REP|SAP|CMC|PL)\s*(?:N[º°.]?\s*)?(\d{1,5})\s*[\/\-. ]\s*(\d{2,4})\b/);
    if (!m) return null;
    let ano = m[3];
    if (ano.length === 2) ano = (+ano > 50 ? '19' : '20') + ano;
    return `${m[1] === 'MP' ? 'MPV' : m[1]}-${+m[2]}-${ano}`;
  }
  // outro número da mesma proposição: o que ela tinha antes ou, se é mais novo que o da ficha, o que ganhou no Senado
  const outroNumero = (p, k) => `${+k.split('-')[2] > p.ano ? 'no Senado' : 'antes'}, ${rotProp(k)}`;

  // ---------- links ----------
  function lParl(id, nome) { return id ? `<a href="/parlamentar?id=${encodeURIComponent(id)}">${esc(nome || id)}</a>` : esc(nome || ''); }
  // o nome que se lê (Republicanos, União Brasil) no lugar da sigla em maiúsculas da fonte
  const PART = { REPUBLICANOS: 'Republicanos', SOLIDARIEDADE: 'Solidariedade', PODE: 'Podemos', PODEMOS: 'Podemos', AVANTE: 'Avante', 'UNIÃO': 'União Brasil', CIDADANIA: 'Cidadania', SD: 'Solidariedade', PCDOB: 'PCdoB', REDE: 'Rede', NOVO: 'Novo', 'MISSÃO': 'Missão', PATRIOTA: 'Patriota', 'DEMOCRACIA CRISTÃ': 'Democracia Cristã', MOBILIZA: 'Mobiliza', AGIR: 'Agir', DEMOCRATA: 'Democrata', 'S/PARTIDO': 'sem partido', 'S.PART.': 'sem partido' };
  const partido = s => PART[s] || s || '';
  // o partido sem deputado nem senador não tem página, e aparece sem link
  const COM_PAGINA = new Set(CFG.partidos || []);
  function lPart(s) { return !s ? '' : s === 'S/PARTIDO' ? 'Sem partido' : COM_PAGINA.size && !COM_PAGINA.has(s) ? esc(partido(s)) : `<a href="/partido?sigla=${encodeURIComponent(s)}">${esc(partido(s))}</a>`; }
  function lProp(k, texto) { return k ? `<a href="/proposicao?id=${encodeURIComponent(k)}">${esc(texto || rotProp(k))}</a>` : esc(texto || ''); }
  // uma versão oficial de um texto: [o que é, data, endereço] vira "texto aprovado pela Câmara, de 28/12/2026", com o link
  const versao = ([nome, dia, url]) => `${url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(nome)}</a>` : esc(nome)}${dia ? `, de ${data(dia)}` : ''}`;
  function lVot(id, texto) { return `<a href="/congresso/votacoes?id=${encodeURIComponent(id)}">${esc(texto)}</a>`; }
  function lMun(ibge, nome) { return ibge ? `<a href="/municipio?id=${encodeURIComponent(ibge)}">${esc(nome || ibge)}</a>` : esc(nome || ''); }
  function lEst(uf, nome) { return uf ? `<a href="/estado?uf=${encodeURIComponent(uf)}">${esc(nome || UFS[uf] || uf)}</a>` : esc(nome || ''); }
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
  // endereço com âncora (#senado-blocos): o alvo só existe depois que a página desenha, então quem desenha chama isto
  /* No celular, o quadro secundário abre e fecha no título: a página o marca com data-rec="nome" (Q.rec) e chama recolhe() depois de o
     desenhar. Em tela larga e na folha impressa ele fica aberto, sem botão. O nome guarda o que foi aberto: um filtro que redesenha a
     tela não fecha o quadro de volta. "screen" deixa a impressão de fora: a folha tem largura de celular. */
  const ESTREITA = matchMedia('screen and (max-width:860px)'), celular = () => ESTREITA.matches, abertos = new Set();
  function abreRecolhido(cx, on) {
    const b = cx.querySelector(':scope > :first-child > .rec');
    cx.classList.toggle('aberto', on);
    if (b) b.setAttribute('aria-expanded', on);
    abertos[on ? 'add' : 'delete'](cx.dataset.rec);
  }
  function recolhe(raiz = document) {
    raiz.querySelectorAll('[data-rec] > :is(h2,h3):first-child').forEach(h => {
      const b = h.querySelector('.rec'), cx = h.parentNode;
      if (!!b === celular()) return;
      if (b) { b.replaceWith(...b.firstChild.childNodes); return; }
      const novo = document.createElement('button'), tit = document.createElement('span');
      novo.type = 'button'; novo.className = 'rec';
      tit.append(...h.childNodes); novo.append(tit); h.append(novo);
      abreRecolhido(cx, cx.classList.contains('aberto') || abertos.has(cx.dataset.rec));
    });
  }
  ESTREITA.addEventListener('change', () => recolhe());
  document.addEventListener('click', ev => { const b = ev.target.closest('.rec'), cx = b && b.closest('[data-rec]'); if (cx) abreRecolhido(cx, !cx.classList.contains('aberto')); });
  // antes de levar alguém a um ponto da página, abre o que o esconde (e, se o ponto é o conjunto inteiro, com data-mostra, os quadros dele)
  function mostraRecolhido(alvo) {
    for (let d = alvo; d; d = d.parentElement) { if (d.tagName === 'DETAILS') d.open = true; if (d.dataset.rec) abreRecolhido(d, true); }
    if (alvo && 'mostra' in alvo.dataset) alvo.querySelectorAll('[data-rec]').forEach(d => abreRecolhido(d, true));
  }

  // o link para um ponto da mesma página (o índice "Nesta página") abre o que estiver recolhido antes de o navegador rolar
  document.addEventListener('click', ev => { const a = ev.target.closest('a[href^="#"]'); if (a) mostraRecolhido(document.getElementById(a.getAttribute('href').slice(1))); });

  function irParaAncora() {
    if (VOLTANDO || location.hash.length < 2) return;
    let alvo = null;
    try { alvo = document.getElementById(decodeURIComponent(location.hash.slice(1))); } catch (e) { /* âncora mal formada */ }
    if (!alvo) return;
    mostraRecolhido(alvo);
    document.querySelectorAll('.alvo').forEach(e => e.classList.remove('alvo'));   // o item desenhado depois da página não recebe o :target do navegador
    alvo.classList.add('alvo');
    alvo.scrollIntoView();
  }

  // no papel não há botão que traga o resto: a lista cortada diz quantos itens foram para a folha
  const naFolha = (k, total) => `<p class="so-papel">${k < total ? `${num(k)} de ${num(total)} nesta folha. A lista inteira está no site.` : ''}</p>`;

  // ---------- tabela com ordenação e CSV ----------
  // colunas: [{id, rot, v: linha=>valor (para ordenar e CSV), html: linha=>html, cls, ordem:'asc'|'desc',
  //            bloco: 'tit'|'sobre'|'dest'|'txt'|'fora' (papel da coluna quando a tabela vira lista),
  //            htmlBloco: linha=>html (texto próprio para a lista)}]
  // op.celular: linha=>html do item da lista, quando o desenho automático não basta.
  // op.limite e op.passo: quantas linhas aparecem e quantas o botão traz; op.noCelular: [limite, passo] em tela estreita, onde cada linha
  // ocupa várias.
  // op.filhas: linha=>as linhas que ela guarda (as outras votações do mesmo projeto). Quem desenha a linha recebe, depois dela, o botão
  // que abre e fecha essas linhas ali embaixo; op.nomeFilhas: k=>"11 votações". Na linha guardada, vale o desenho c.filha da coluna e
  // op.celularFilha. O CSV pode trazer uma linha para cada uma: op.csvLinhas.
  // A tabela que não cabe na largura disponível vira uma lista de blocos, em qualquer tela: nada fica escondido
  // à direita. Papel padrão das colunas na lista: a primeira é o título, as de classe "larga" são texto corrido
  // e as demais viram pares "rótulo valor". Coluna sem valor não aparece.
  function tabela(alvo, op) {
    const caixa = typeof alvo === 'string' ? document.querySelector(alvo) : alvo;
    const [limite, passo] = celular() && op.noCelular || [op.limite || 100, op.passo || 100];
    const st = { col: op.ordenar || null, dir: op.dir || 'desc', lim: limite, ab: [] };   // ab: as linhas abertas
    let emBlocos = false, largDecidida = -1;   // modo atual e a largura em que ele foi decidido
    let recemCriada = true;                    // filtro lido da URL na abertura não desfaz o estado guardado
    Promise.resolve().then(() => { recemCriada = false; });
    const chave = () => 'painel:tab:' + location.pathname + location.search + '#' + (caixa.id || '');
    if (VOLTANDO) {
      const g = sessao(chave());
      if (g) {
        if (g.col && op.colunas.some(c => c.id === g.col && !c.semOrdem)) { st.col = g.col; st.dir = g.dir === 'asc' ? 'asc' : 'desc'; }
        st.lim = Math.max(st.lim, +g.lim || 0);
        st.ab = Array.isArray(g.ab) ? g.ab : [];
      }
    }
    const guardar = () => sessao(chave(), st);
    function valor(c, l) { return c.v ? c.v(l) : l[c.id]; }
    const filhas = l => op.filhas ? op.filhas(l) : [], aberta = l => st.ab.includes(String(l.id));
    const abre = l => filhas(l).length ? `<button type="button" class="lnk filhas" data-filhas="${esc(l.id)}" aria-expanded="${aberta(l)}"${aberta(l) ? ` aria-label="esconder ${op.nomeFilhas(filhas(l).length)}">esconder` : `>mais ${op.nomeFilhas(filhas(l).length)}`}</button>` : '';
    function celula(c, l, filha) { const f = (filha && c.filha) || c.html; return f ? f(l, filha ? '' : abre(l)) : esc(valor(c, l) == null ? '—' : valor(c, l)); }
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
      return op.fixa ? [...ls.filter(op.fixa), ...ls.filter(l => !op.fixa(l))] : ls;   // a linha do total fica no alto em qualquer ordem
    }

    // --- lista de blocos ---
    const temTit = op.colunas.some(c => c.bloco === 'tit');
    const papel = c => c.bloco || (c === op.colunas[0] ? (temTit ? 'sobre' : 'tit') : /\blarga\b/.test(c.cls || '') ? 'txt' : 'par');
    const semTexto = h => { const t = String(h).replace(/<[^>]*>/g, '').trim(); return !t || t === '—'; };
    const emLinha = (h, sep) => String(h).replace(/\s*<br\s*\/?>\s*/gi, sep || ' ');
    function bloco(l) {
      if (op.celular) return op.celular(l, abre(l)) + (aberta(l) ? filhas(l).map(op.celularFilha).join('') : '');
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
        + (p.par.length ? `<div class="blk__meta${p.par.length > 3 ? ' blk__meta--grade' + (p.par.every(([c, h]) => Math.max(c.rot.length, String(h).replace(/<[^>]*>/g, '').length) < 15) ? ' blk__meta--tres' : '') : ''}">${p.par.map(([c, h]) => `<span class="blk__par"><span>${esc(c.rot)}</span> ${emLinha(h, ', ')}</span>`).join(' ')}</div>` : '');
    }

    function pintar(ls, mostra, blocos) {
      const vazio = op.vazio || 'Nada a mostrar com estes filtros.';
      // sem linha não há tabela: fica a frase, sem cabeçalho de colunas, contagem zerada nem botão de baixar o que não existe
      if (!ls.length) { caixa.innerHTML = `<p class="vazio">${vazio}</p>`; return; }
      const ordenaveis = op.colunas.filter(c => !c.semOrdem);
      const semOrdemEscolhida = !(st.col && ordenaveis.some(c => c.id === st.col));
      const ordem = blocos && mostra.length > 1 && ordenaveis.length ? `<span class="tab-ordem"><label class="campo"><span>Ordenar por</span><select class="sel" data-ordem>${semOrdemEscolhida ? `<option value="">${esc(op.rotOrdem || 'ordem da fonte')}</option>` : ''}${ordenaveis.map(c => `<option value="${esc(c.id)}"${c.id === st.col ? ' selected' : ''}>${esc(c.rotOrdem || c.rot)}</option>`).join('')}</select></label>`
        + `<button class="bt" type="button" data-dir aria-label="Inverter a ordem, agora ${st.dir === 'asc' ? 'crescente' : 'decrescente'}"${semOrdemEscolhida ? ' disabled' : ''}>${st.dir === 'asc' ? '▲' : '▼'}</button></span>` : '';
      let corpo;
      if (blocos) {
        corpo = mostra.length ? `<ul class="blocos" role="list">${mostra.map(l => `<li class="blk">${bloco(l)}</li>`).join('')}</ul>` : `<p class="vazio">${vazio}</p>`;
      } else {
        const cab = op.colunas.map(c => `<th scope="col" class="${c.cls || ''}"${st.col === c.id ? ` aria-sort="${st.dir === 'asc' ? 'ascending' : 'descending'}"` : ''}>${c.semOrdem ? esc(c.rot) : `<button type="button" data-col="${c.id}">${esc(c.rot)}</button>`}</th>`).join('');
        const tr = (l, filha) => `<tr${filha ? ' class="filha"' : ''}>${op.colunas.map(c => `<td class="${c.cls || ''}">${celula(c, l, filha)}</td>`).join('')}</tr>`;
        const linhas = mostra.length ? mostra.map(l => tr(l) + (aberta(l) ? filhas(l).map(f => tr(f, true)).join('') : '')).join('')
          : `<tr><td colspan="${op.colunas.length}" class="vazio">${vazio}</td></tr>`;
        corpo = `<div class="tab-rol"><table class="tab"><thead><tr>${cab}</tr></thead><tbody>${linhas}</tbody></table></div>`;
      }
      caixa.innerHTML = `<div class="tab-caixa${blocos ? ' tab-caixa--blocos' : ''}"><div class="tab-barra"><span class="contagem">${op.contagem ? op.contagem(ls.length) : num(ls.length) + (blocos ? (ls.length === 1 ? ' item' : ' itens') : (ls.length === 1 ? ' linha' : ' linhas'))}</span>${op.semCsv ? '' : '<button class="ver" type="button" data-csv>Baixar CSV</button>'}${ordem}</div>
        ${corpo}
        ${naFolha(mostra.length, ls.length)}${ls.length > st.lim ? `<div class="tab-mais"><button class="bt" type="button" data-mais>Mostrar mais ${num(Math.min(passo, ls.length - st.lim))}${ls.length - st.lim > passo ? ` de ${num(ls.length - st.lim)}` : ''}</button></div>` : ''}</div>`;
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
      if (mais) mais.onclick = () => { st.lim += passo; guardar(); desenhar(); };
      caixa.querySelectorAll('[data-filhas]').forEach(b => {
        b.onclick = () => {
          const id = b.dataset.filhas;
          st.ab = st.ab.includes(id) ? st.ab.filter(x => x !== id) : st.ab.concat(id);
          guardar(); desenhar();
          const novo = [...caixa.querySelectorAll('[data-filhas]')].find(x => x.dataset.filhas === id);
          if (novo) novo.focus({ preventScroll: true });
        };
      });
      const csvb = caixa.querySelector('[data-csv]');
      // csvColunas: o arquivo pode trazer colunas que a tela mostra juntas (resumo e trecho por extenso, por exemplo)
      if (csvb) csvb.onclick = () => baixarCsv(op.nomeCsv || 'tabela', (op.csvColunas || op.colunas).filter(c => !c.semCsv), (op.csvLinhas || (ls => ls))(ordenadas()));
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
    return { redesenhar(linhas) { op.linhas = linhas; if (!recemCriada) { st.lim = limite; st.ab = []; guardar(); } desenhar(); } };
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
    const rodape = `\r\n\r\n"Fonte: ${CFG.nome}, dados públicos. Exportado em ${new Date().toLocaleString('pt-BR')}"`;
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

  // o que se faz com uma ficha: pôr na lista pessoal e imprimir (ou salvar em PDF, para levar à reunião ou mandar a alguém)
  function acoes(tipo, id, rotulo) {
    const b = document.createElement('button');
    b.className = 'bt'; b.type = 'button'; b.innerHTML = '<span class="so-desk">Imprimir ou&nbsp;</span>PDF'; b.setAttribute('aria-label', 'Imprimir ou PDF'); b.title = 'Imprime a aba aberta, ou salva em PDF';
    b.onclick = () => window.print();
    const d = document.createElement('a');   // o dossiê existe para estes quatro
    if (['estado', 'municipio', 'parlamentar', 'ministerio'].includes(tipo)) { d.className = 'bt'; d.textContent = 'Dossiê'; d.title = `O principal em ${tipo === 'municipio' ? 'duas páginas' : 'uma página'} A4, para levar à viagem, à audiência ou à reunião`; d.href = `/dossie?${tipo}=${encodeURIComponent(id)}`; }
    document.getElementById('acoes').append(...[botaoAcompanhar(tipo, id, rotulo), d.href && d, b].filter(Boolean));
  }
  // o texto do método é o mesmo em várias páginas: fica recolhido, com o caminho para a explicação inteira. No papel ele sai aberto
  const comoCalcula = (texto, ancora, id) => { const l = [].concat(texto); return `<details class="mais calc"${id ? ` id="${id}"` : ''}><summary>Como é calculado</summary>${l.map((t, i) => `<p class="fonte">${t}${i === l.length - 1 ? ` <a href="/sobre#${ancora}">Fontes e método</a>` : ''}</p>`).join('')}</details>`; };
  window.addEventListener('beforeprint', () => document.querySelectorAll('.calc:not([open])').forEach(d => { d.open = true; d.dataset.fecha = ''; }));
  window.addEventListener('afterprint', () => document.querySelectorAll('.calc[data-fecha]').forEach(d => { d.open = false; delete d.dataset.fecha; }));
  // no papel, o rodapé diz de que endereço saiu e quando
  window.addEventListener('beforeprint', () => { const e = document.getElementById('impresso'), d = new Date(); if (e) e.textContent = `Impresso em ${d.toLocaleDateString('pt-BR')} às ${d.getHours()}h${String(d.getMinutes()).padStart(2, '0')} de ${location.host}${location.pathname}${location.search}`; });

  // ---------- estados da página ----------
  function carregando(el, txt) { (typeof el === 'string' ? document.querySelector(el) : el).innerHTML = `<p class="carregando">${esc(txt || 'Carregando…')}</p>`; }
  // op.registro: a pasta da ficha (o arquivo que falta ali é endereço errado, e não falha de serviço), com onde procurar
  function falha(el, e, o, op) {
    const alvo = typeof el === 'string' ? document.querySelector(el) : el, motivo = String(e && e.message || e);
    if (op && e && e.ausente && e.ausente.startsWith(op.registro)) {
      alvo.innerHTML = `<div class="ausente"><h1>${esc(op.titulo)}</h1><p>O endereço pode ter sido copiado pela metade ou ser de um registro que não está na base do painel. ${op.procure}</p></div>`;
    } else {
      const semRede = /failed to fetch|networkerror|load failed/i.test(motivo), daPagina = [TypeError, RangeError, ReferenceError].some(t => e instanceof t);
      alvo.innerHTML = `<p class="erro">Não foi possível carregar ${esc(o || 'estes dados')} (${semRede ? 'sem conexão com o site' : daPagina ? 'erro desta página' : esc(motivo)}). <button type="button" class="lnk" data-recarrega>Tentar de novo</button> ou ver a <a href="/dados">saúde dos dados</a>.</p>`;
      alvo.querySelector('[data-recarrega]').onclick = () => location.reload();
    }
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
  // os quatro tons de uma série: da Casa (camara, senado) ou, fora de uma Casa, da área da página
  function tons(casa) {
    const b = casa === 'camara' || casa === 'senado' ? casa : 'area';
    return [cor(b), cor(b + '-2'), cor(b + '-3'), cor(b + '-4')];
  }
  // A biblioteca de gráficos (1 MB) só é baixada pela página que desenha um gráfico, na hora em que desenha.
  let bibGrafico = null;
  function comGrafico() {
    if (window.echarts) return Promise.resolve(window.echarts);
    if (!bibGrafico) {
      bibGrafico = new Promise((ok, erro) => {
        const sc = document.createElement('script');
        sc.src = '/vendor/echarts.min.js';
        sc.onload = () => ok(window.echarts);
        sc.onerror = () => { bibGrafico = null; erro(new Error('biblioteca de gráficos indisponível')); };
        document.head.appendChild(sc);
      });
    }
    return bibGrafico;
  }
  // No celular os rótulos de eixo e legenda sobem para 13 px, o piso de letra do painel em tela estreita
  function letraDoGrafico(o) {
    if (!window.matchMedia('(max-width:860px)').matches) return o;
    const sobe = x => { if (x && typeof x === 'object') { Object.keys(x).forEach(k => { if (k === 'fontSize' && typeof x[k] === 'number' && x[k] < 13) x[k] = 13; else sobe(x[k]); }); } return x; };
    sobe(o);
    // eixo sem tamanho declarado usa 12 px da biblioteca: aqui também vale o piso
    ['xAxis', 'yAxis'].forEach(e => [].concat(o[e] || []).forEach(x => { x.axisLabel = Object.assign({ fontSize: 13 }, x.axisLabel); }));
    return o;
  }
  // A legenda quebra em mais linhas quando o gráfico é estreito: a área das barras desce o que for preciso
  function folgaDaLegenda(g) {
    const leg = g.getModel().getComponent('legend');
    if (!leg || g.topo == null) return;
    const topo = Math.max(g.topo, Math.ceil(g.getViewOfComponentModel(leg).group.getBoundingRect().height) + 14);
    if (g.getOption().grid[0].top !== topo) g.setOption({ grid: { top: topo } });
  }
  function desenhar(g, opcao) {
    g.topo = opcao.legend && opcao.grid && !Array.isArray(opcao.grid) ? opcao.grid.top : null;
    g.setOption(letraDoGrafico(Object.assign({ textStyle: { fontFamily: 'Geist, system-ui, Arial, sans-serif', color: cor('ink') }, animation: false }, opcao)), true);
    folgaDaLegenda(g);
  }
  // e só quando o gráfico está perto de aparecer: quem não desce até ele não gasta 1 MB. Na impressão, desenha tudo
  // (num quadro recolhido, quando ele se abre)
  const perto = el => !('IntersectionObserver' in window) || el.getClientRects().length && el.getBoundingClientRect().top < innerHeight + 700 ? Promise.resolve() : new Promise(ok => {
    const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); ok(); } }, { rootMargin: '700px 0px' });
    io.observe(el);
    window.addEventListener('beforeprint', () => { io.disconnect(); ok(); }, { once: true });
  });
  function grafico(el, opcao) {
    return perto(el).then(comGrafico).then(ec => {
      if (!el.isConnected) return null;
      const g = ec.init(el, null, { renderer: 'svg' });
      // no telão, a biblioteca lê offsetX como pixel da página, e o navegador o entrega em pixel da tela
      ['mousemove', 'mousedown', 'mouseup', 'click', 'mouseout'].forEach(t => el.addEventListener(t, ev => { const k = zoom(); if (k !== 1) Object.defineProperties(ev, { offsetX: { value: ev.offsetX / k }, offsetY: { value: ev.offsetY / k } }); }, true));
      desenhar(g, opcao);
      graficos.push(g);
      return g;
    }).catch(() => { el.innerHTML = '<p class="vazio">O gráfico não pôde ser carregado. Os números estão na tabela.</p>'; return null; });
  }
  let tRes;
  window.addEventListener('resize', () => { clearTimeout(tRes); tRes = setTimeout(() => graficos.forEach(g => { try { g.resize(); folgaDaLegenda(g); } catch (e) { /* removido */ } }), 120); });

  // ---------- peças da identidade: bandeira e mapas ----------
  // miniatura da foto oficial; '' para quem está sem ela (scripts/montar_site.py), e a página mostra as iniciais
  const SEM_FOTO = new Set(CFG.sem_foto || []);
  const fotoPar = id => id && !SEM_FOTO.has(id) ? `/recortes/fotos/${encodeURIComponent(id)}.webp` : '';
  const bandeira = (uf, cls) => UFS[uf] ? `<img class="band${cls ? ' ' + cls : ''}" src="/bandeiras/${uf}.webp" alt="" width="42" height="28" loading="lazy">` : '';
  // cinco tons de mapa, com um quinto dos lugares em cada um. texto(v) escreve o limite de cada faixa na escala
  // com número inteiro (int), uma faixa acaba um antes de a outra começar
  function quintos(vs, texto, int) {
    const ordem = vs.filter(v => v > 0).sort((a, b) => a - b), cortes = [1, 2, 3, 4].map(i => ordem[Math.floor(ordem.length * i / 5)]), t = v => String(texto(v)).replace(/^R\$\s| anos$/g, '');
    const faixas = ordem.length < 5 ? [] : ['menos de ' + t(cortes[0]), ...cortes.slice(0, 3).map((c, i) => int && cortes[i + 1] - c === 1 ? t(c) : `${t(c)} a ${t(cortes[i + 1] - (int ? 1 : 0))}`), t(cortes[3]) + ' ou mais'];
    return { tom: v => v > 0 ? 't' + (1 + cortes.filter(c => v >= c).length) : 't0', escala: `<div class="escala">${faixas.map((f, i) => `<span><i class="m${i + 1}"></i>${f}</span>`).join('')}</div>` };
  }
  // mapa clicável com a dica que acompanha o cursor. areas = [[id, caminho, classe, endereço, nome, linha de baixo]]
  function mapa(cx, w, h, areas, rotulo, cls) {
    cx.innerHTML = `<div class="mapa__cx"><svg class="mapa ${cls || ''}" viewBox="-4 -4 ${w + 8} ${h + 8}" role="group" aria-label="${esc(rotulo)}">${areas.map(a => `<a href="${a[3]}" tabindex="-1" aria-label="${esc(a[4])}" data-i="${a[0]}"><path class="${a[2] || ''}" d="${a[1]}"/></a>`).join('')}</svg><div class="mapa__dica" hidden></div></div>`;
    const dica = cx.querySelector('.mapa__dica'), base = cx.firstChild, por = Object.fromEntries(areas.map(a => [String(a[0]), a]));
    const mostra = ev => {
      const el = ev.target.closest('a[data-i]');
      if (!el) { dica.hidden = true; return; }
      const a = por[el.dataset.i], b = base.getBoundingClientRect(), k = zoom(), x = (ev.clientX - b.left) / k, y = (ev.clientY - b.top) / k;
      dica.innerHTML = `<b>${esc(a[4])}</b>${a[5] || ''}`; dica.hidden = false;
      dica.style.left = Math.max(0, Math.min(x + 14, b.width / k - dica.offsetWidth)) + 'px';
      dica.style.top = (y - dica.offsetHeight - 14 < -40 ? y + 18 : y - dica.offsetHeight - 14) + 'px';
    };
    base.addEventListener('pointermove', ev => { if (ev.pointerType === 'mouse') mostra(ev); });
    base.addEventListener('pointerleave', () => { dica.hidden = true; });
  }

  // Abas no corpo de uma ficha. abas = { chave: rótulo } (a primeira tem a chave vazia); notas = { chave: o que há nela, em
  // poucas palavras }, a linha pequena embaixo do rótulo em tela larga; corpo(chave) devolve o HTML e depois(chave) desenha
  // tabelas e gráficos, só quando a aba abre pela primeira vez. onde = { âncora: chave }: a seção continua com endereço
  // próprio; padrao: a aba que abre quando a URL não pede nenhuma. Um botão com data-ir="chave" abre a aba de qualquer ponto
  // da ficha. A barra vem logo abaixo do nome e dos números básicos, à vista quando a página abre: o retrato, o mapa e as posições
  // (.abre) são o começo da primeira aba. No celular os números também: lá eles são uma faixa que corre para o lado, e as abas ficam logo
  // abaixo do nome. A barra fica presa embaixo do cabeçalho; .abas-ini marca onde ela começa, para trocar de aba voltar ao alto.
  function abasDaFicha(alvo, { abas, notas = {}, corpo, depois, onde = {}, padrao = '' }) {
    const ks = Object.keys(abas), nome = k => k || 'resumo', abre = alvo.querySelector('.abre'), fatos = alvo.querySelector('.cabf > .fatos');
    alvo.insertAdjacentHTML('beforeend', `<div class="abas-ini"></div><div class="abas abas--pg" role="tablist" aria-label="Assuntos">${ks.map(k => `<button type="button" role="tab" id="aba-${nome(k)}" data-ab="${k}" aria-controls="painel-${nome(k)}"><span>${abas[k]}</span>${notas[k] ? `<small>${notas[k]}</small>` : ''}</button>`).join('')}</div>
      ${ks.map(k => `<div class="aba-pg" role="tabpanel" id="painel-${nome(k)}" aria-labelledby="aba-${nome(k)}" hidden></div>`).join('')}`);
    const barra = alvo.querySelector('.abas--pg'), ini = barra.previousElementSibling, bts = [...barra.children], prontas = {};
    const primeira = document.getElementById('painel-' + nome(ks[0])), cab = fatos && fatos.parentNode;
    if (abre) primeira.append(abre);
    const poeFatos = () => { if (celular()) primeira.prepend(fatos); else cab.append(fatos); };
    if (fatos) { poeFatos(); ESTREITA.addEventListener('change', poeFatos); }
    // a nota embaixo do nome só aparece onde todas cabem inteiras. A conta é feita na tela de quem lê: muda com o tamanho dos números e com a
    // letra de cada aparelho
    const cabem = () => {
      barra.classList.remove('abas--so');
      barra.classList.toggle('abas--so', bts.some(b => {
        const s = b.querySelector('small'), e = getComputedStyle(b), texto = document.createRange();
        if (s) texto.selectNodeContents(s);
        return s && texto.getBoundingClientRect().width / zoom() > b.clientWidth - parseFloat(e.paddingLeft) - parseFloat(e.paddingRight) - 1;
      }));
    };
    cabem(); document.fonts.ready.then(cabem); addEventListener('resize', cabem);
    const abrir = k => {
      ks.forEach((x, i) => {
        const b = bts[i], on = x === k;
        b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1;
        document.getElementById('painel-' + nome(x)).hidden = !on;
        if (on && barra.scrollWidth > barra.clientWidth) barra.scrollLeft = b.offsetLeft - 24;
      });
      if (prontas[k]) return;
      prontas[k] = true;
      document.getElementById('painel-' + nome(k)).insertAdjacentHTML('beforeend', corpo(k) || '<p class="vazio">Fonte indisponível nesta atualização. Veja a <a href="/dados">saúde dos dados</a>.</p>');
      if (depois) depois(k);
      recolhe(alvo);
    };
    const ir = (k, ancora) => {
      params({ aba: k });
      abrir(k);
      const vai = ancora && document.getElementById(ancora);
      if (vai) mostraRecolhido(vai);
      (vai || ini).scrollIntoView();
    };
    bts.forEach((b, i) => {
      b.onclick = () => { const presa = ini.getBoundingClientRect().top < barra.getBoundingClientRect().top - 1; params({ aba: ks[i] }); abrir(ks[i]); if (presa) ini.scrollIntoView(); };
      b.onkeydown = ev => {
        const d = { ArrowRight: 1, ArrowLeft: -1 }[ev.key];
        if (!d) return;
        ev.preventDefault();
        const x = bts[(i + d + bts.length) % bts.length];
        x.focus(); x.click();
      };
    });
    alvo.addEventListener('click', ev => {
      const b = ev.target.closest('[data-ir]'), a = ev.target.closest('a[href^="#"]'), sec = a && a.hash.slice(1);
      if (b) { ir(b.dataset.ir, b.dataset.sec); document.getElementById('aba-' + nome(b.dataset.ir)).focus({ preventScroll: true }); }
      else if (sec && sec in onde) { ev.preventDefault(); ir(onde[sec], sec); }
    });
    const ancora = location.hash.slice(1), pedida = param('aba', '');
    abrir(ancora in onde ? onde[ancora] : pedida && pedida in abas ? pedida : padrao);
    return { ir };
  }

  // ---------- busca: índice leve, sugestões e tolerância a erro de digitação ----------
  // busca.json é o índice leve: parlamentares (p; o sexto campo traz os cargos no Congresso), partidos (g), comissões (c), ministérios (o; o
  // sexto campo traz os nomes curtos e a sigla) e proposições com nome de uso (m; o sexto campo diz se é do Executivo). Cada item: [tipo, id,
  // rótulo, descrição, chave de busca].
  // busca_municipios.json acrescenta os municípios (u), do mais para o menos populoso, e os estados (e); busca_prefeitos.json, os prefeitos e
  // os governadores eleitos (h); PAGINAS, as páginas do painel (a). As ementas ficam em busca_proposicoes.json, que só a página de resultados
  // carrega, e só quando precisa.
  // [endereço, nome, o que há nela, outros nomes por que alguém a procura]
  const PAGINAS = [
    ['/congresso', 'Congresso, hoje', 'O resumo do dia', 'congresso|congresso nacional|hoje'],
    ['/congresso/pauta', 'Pauta e agenda', 'Sessões e reuniões marcadas', 'pauta|agenda|ordem do dia|sessoes|reunioes|plenario'],
    ['/congresso/prazos', 'Prazos', 'Medidas provisórias, sanção e vetos, por data', 'prazos|prazo|vencimentos'],
    ['/congresso/prazos?aba=mpv', 'Medidas provisórias', 'Quando vence cada uma', 'medidas provisorias|medida provisoria|mp|mps|mpv'],
    ['/congresso/prazos?aba=sancao', 'Sanção ou veto', 'O que espera a decisão do presidente', 'sancao|sancao ou veto|sancoes'],
    ['/congresso/prazos?aba=supremo', 'Prazos que o Supremo deu ao Congresso', 'As leis que faltam e o que o Congresso fez', 'prazos do supremo|prazo do supremo|prazos do stf|omissao|omissao legislativa|ado'],
    ['/congresso/prazos?aba=vetos', 'Vetos', 'O que o Congresso ainda vai votar', 'vetos|veto|vetos presidenciais'],
    ['/congresso/semana', 'O que se votou', 'Semana a semana, na Câmara e no Senado', 'o que se votou|semana|semanas|balanco da semana'],
    ['/congresso/votacoes', 'Votações e voto com o governo', 'Quem votou como', 'votacoes|votacao|votos|votacoes nominais|votou|governismo|voto com o governo'],
    ['/congresso/proposicoes', 'Proposições do Executivo', 'Os projetos do governo e onde estão', 'proposicoes|proposicao|projetos|projetos do governo|projetos do executivo|projetos de lei'],
    ['/congresso/bancadas', 'Bancadas', 'Partidos e cadeiras, hoje e em 2027', 'bancadas|bancada|bancadas e comissoes|partidos|cadeiras'],
    ['/congresso/bancadas#camara', 'Câmara dos Deputados', 'Bancadas, líderes e blocos', 'camara|camara dos deputados|deputados|deputados federais'],
    ['/congresso/bancadas#senado', 'Senado Federal', 'Bancadas, líderes e blocos', 'senado|senado federal|senadores'],
    ['/congresso/bancadas#liderancas', 'Lideranças', 'Governo, Maioria, Minoria e Oposição', 'liderancas|lideres|lider|lideranca'],
    ['/congresso/bancadas#camara-blocos', 'Blocos e federações', 'Quem forma cada um', 'blocos|bloco|federacoes|federacao'],
    ['/congresso/bancadas#trocas', 'Trocas de partido', 'Quem mudou nos últimos seis meses', 'trocas de partido|troca de partido|mudancas de partido|migracao partidaria'],
    ['/congresso/bancadas?aba=comissoes', 'Comissões', 'Quem preside e quem compõe cada uma', 'comissoes|comissao|comissoes permanentes'],
    ['/congresso/supremo', 'Leis no Supremo', 'O que caiu e o que ficou, com o artigo e a data', 'supremo|stf|supremo tribunal federal|leis no supremo|no supremo|inconstitucionalidade|inconstitucional|adi|adpf|acoes no supremo|decisoes do supremo'],
    ['/governo', 'Ministérios', 'Quem está à frente, orçamento, emendas e pedidos de convocação', 'governo|ministerios|ministerio|ministros|ministro|ministra|ministras|esplanada|orcamento dos ministerios|orcamento'],
    ['/governo?aba=convocacoes', 'Pedidos de convocação', 'Ministros chamados a se explicar no Congresso', 'pedidos de convocacao|convocacao|convocacoes|convocacao de ministro|convocacoes de ministros'],
    ['/governo?aba=requerimentos', 'Requerimentos de informação', 'O que o Congresso perguntou aos ministérios e espera resposta', 'requerimentos de informacao|requerimento de informacao|requerimentos|requerimento|ric|pedidos de informacao|respostas vencidas'],
    ['/governo?aba=agenda', 'Agenda dos ministros', 'Que deputados e senadores cada ministro recebeu', 'agenda dos ministros|agenda de ministro|agenda dos ministerios|reunioes de ministros|audiencias com ministros|quem o ministro recebeu'],
    ['/governo?aba=viagens', 'Viagens dos ministros', 'Para onde cada ministro foi, por quê e quanto custou', 'viagens dos ministros|viagens de ministros|viagens|viagem de ministro'],
    ['/governo?aba=publicacoes', 'Publicações dos ministérios', 'Estudos, relatórios, cartilhas e boletins, com a capa e o link', 'publicacoes dos ministerios|publicacoes|publicacao|estudos|estudo|relatorios|cartilhas|cartilha|boletins|boletim|livros|documentos dos ministerios|notas tecnicas'],
    ['/governo?aba=indicacoes', 'Indicações ao Senado', 'Embaixadas, agências e tribunais, e a fila de espera', 'indicacoes ao senado|indicacoes|indicacao|sabatinas|sabatina|embaixadores|embaixador|agencias reguladoras'],
    ['/governo?aba=indicacoes#supremo', 'As cadeiras do Supremo', 'Quem foi indicado, a vaga e o placar no Senado', 'cadeiras do supremo|ministros do supremo|ministro do supremo|ministros do stf|vaga no supremo|vaga no stf|indicado ao supremo'],
    ['/emendas', 'Emendas parlamentares', 'Quanto foi empenhado e pago', 'emendas|emenda|emendas parlamentares|orcamento'],
    ['/emendas?aba=autores', 'Emendas por autor', 'Todos os autores, do maior ao menor', 'emendas por autor|emendas por parlamentar|emendas por deputado|emendas por senador'],
    ['/emendas?aba=partidos', 'Emendas por partido', 'Quanto cada bancada empenhou', 'emendas por partido'],
    ['/emendas?aba=estados', 'Emendas por estado', 'Para onde vai o dinheiro', 'emendas por estado'],
    ['/emendas?aba=municipios', 'Emendas por município', 'As cidades que receberam', 'emendas por municipio|emendas por cidade'],
    ['/emendas?aba=areas', 'Emendas por área', 'Saúde, educação e outras', 'emendas por area'],
    ['/emendas?aba=emendas', 'Emendas, uma a uma', 'A lista inteira, com link para o Portal', 'emendas uma a uma|lista de emendas'],
    ['/emendas?aba=novos', 'Empenhos novos', 'O que foi empenhado na última semana', 'empenhos novos|empenhos|empenho'],
    ['/estados', 'Estados', 'Mapa, governadores eleitos e números', 'estados|estado|estados e municipios|governadores|governador|governadora'],
    ['/municipios', 'Municípios', 'Mapa e lista de todas as cidades', 'municipios|municipio|cidades|cidade'],
    ['/municipios?aba=prefeitos', 'Prefeitos', 'Quem está no cargo e o partido', 'prefeitos|prefeito|prefeita|prefeitas|prefeituras|prefeitura'],
    ['/municipios?aba=repasses', 'Repasses da União', 'O que a União pagou a cada prefeitura', 'repasses da uniao|repasses|repasse|transferencias'],
    ['/municipios?aba=programas', 'Programas federais', 'Bolsa Família, Minha Casa, Mais Médicos e Novo PAC', 'programas federais|programas|bolsa familia|minha casa minha vida|mais medicos|novo pac|pac'],
    ['/briefing', 'Briefing', 'As notícias do dia, reunidas toda manhã, com o link de cada uma', 'briefing|briefing do dia|noticias|noticias do dia|noticia|jornais|clipping|manchetes'],
    ['/dossie', 'Dossiê', 'Estado, cidade, parlamentar ou ministério em uma ou duas páginas A4', 'dossie|dossies|dossie de uma folha|uma folha|folha|viagem|audiencia|reuniao'],
    ['/coalizoes', 'Simulador de coalizões', 'Que partidos fazem maioria em 2027', 'coalizoes|coalizao|simulador de coalizoes|simulador|simuladores'],
    ['/comissoes', 'Simulador de comissões e blocos', 'Como as vagas se dividem em 2027', 'comissoes e blocos|simulador de comissoes|simulador|simuladores'],
    ['/dados', 'Saúde dos dados', 'Quando cada fonte foi lida e o que falhou', 'saude dos dados|dados|atualizacao'],
    ['/sobre', 'Fontes e método', 'De onde vem e como se calcula cada número', 'fontes metodo e glossario|fontes e metodo|fontes|metodo|metodologia|sobre'],
    ['/sobre#glossario', 'Glossário', 'Os termos do Congresso e do orçamento', 'glossario|termos|dicionario'],
  ];
  // o que se compara: sem acento, com hífen, apóstrofo e vírgula virando espaço ("Embu-Guaçu", "d'Oeste", "Caruaru, PE") e 1º igual a 1o
  const limpa = s => semAcento(s).replace(/['’,()-]/g, ' ').replace(/º/g, 'o').replace(/ª/g, 'a');
  // palavras que não escolhem ninguém: "prefeito do recife" e "prefeito de recife" são a mesma busca
  const SOLTAS = /^(de|da|do|das|dos|e|no|na|em)$/;
  const CARGOS = ['lider', 'vice', 'presidente', 'secretari', 'suplente', 'representante', 'mesa', 'governo', 'maioria', 'minoria', 'oposicao', 'feminina'];
  const enxuta = k => k.split(' ').filter(x => x && !SOLTAS.test(x)).join(' ');
  let indLeve = null;
  function indiceLeve() {
    if (!indLeve) {
      const chave = k => ({ k, pal: k.split(' ') });
      // "Dep. UNIÃO-PA · fora de exercício" vira "Dep. União Brasil-PA, fora de exercício"
      const desc = it => it[0] === 'p' ? it[3].replace(/^(Dep\.|Sen\.) (.+)-(\w*)(?: · (.*))?$/, (_, c, s, uf, x) => `${c} ${partido(s)}${uf ? '-' + uf : ''}${x ? ', ' + x : ''}`) : it[3];
      // "Líder do {UNIÃO} no Senado" vira "Líder do União Brasil no Senado"
      const cargo = ([rot, k, ordem]) => ({ rot: rot.replace(/\{(.+?)\}/, (_, s) => partido(s)), ordem, nomes: k.split('|').map(x => enxuta(limpa(x))), ...chave(enxuta(limpa(k.replace(/\|/g, ' ')))) });
      indLeve = Promise.all([json('busca.json'), json('busca_municipios.json').catch(() => null), json('busca_prefeitos.json').catch(() => null)]).then(([d, f, h]) => d.itens
        .map(it => ({ t: it[0], id: it[1], rot: it[0] === 'g' ? partido(it[2]) : it[2], desc: desc(it), ...chave(limpa(it[4])), ...(it[0] === 'p' ? { cargos: (it[5] || []).map(cargo) } : it[0] === 'o' ? { nomes: it[5].map(limpa) } : { exec: it[5] }) }))
        .concat(PAGINAS.map(([id, rot, desc, nomes], i) => ({ t: 'a', id, rot, desc, nomes: nomes.split('|').map(x => chave(x)), ordem: 1 - i / PAGINAS.length })))
        .concat(f ? f.estados.map(([uf, nome]) => ({ t: 'e', id: uf, uf, rot: nome, nome: limpa(nome), desc: `Estado · ${uf}`, ...chave(limpa(nome + ' ' + uf)) })) : [])
        .concat(f ? f.itens.map(([id, nome, uf], i) => ({ t: 'u', id, uf, rot: nome, nome: limpa(nome), desc: `Município · ${UFS[uf] || uf}`, ordem: 1 - i / f.itens.length, ...chave(limpa(nome + ' ' + uf)) })) : [])
        .concat(f && h ? prefeitos(h, new Map(f.itens.map(([id, nome, uf], i) => [+id, { id, nome, uf, ordem: 1 - i / f.itens.length }]))) : []));
      indLeve.catch(() => { indLeve = null; });
    }
    return indLeve;
  }
  // prefeitos e governadores eleitos. Só quem tem o cargo confirmado aparece como prefeito; os outros, como eleitos em 2024
  function prefeitos(h, cidades) {
    const col = k => h[k].split('|'), nome = col('nome'), part = col('partido'), resto = col('resto'), g = (i, m, f) => h.mulher[i] === '1' ? f : h.mulher[i] === '0' ? m : `${m}(a)`;
    let id = 0;
    const l = h.id.map((d, i) => {
      const c = cidades.get(id += d), sit = +h.situacao[i];
      if (!c) return null;
      const no = sit >= 1 && sit <= 3, pref = g(i, 'Prefeito', 'Prefeita'), ano = h.ano[i] || 2024, mais = { 2: ', em exercício', 3: `, ${g(i, 'interino', 'interina')}`, 4: '. Saiu do cargo', 5: `. ${g(i, 'Afastado', 'Afastada')} do cargo` }[sit] || '';
      return { t: 'h', id: c.id, uf: c.uf, rot: nome[i], nome: limpa(nome[i]), resto: resto[i], saiu: sit > 3, tipo: no ? pref : `${g(i, 'Eleito', 'Eleita')} em ${ano}`, desc: `${c.nome}, ${c.uf}${part[i] ? ', ' + partido(part[i]) : ''}${mais}`,
        linha: no ? `${pref} de ${c.nome}, ${c.uf}` : `${g(i, 'Eleito prefeito', 'Eleita prefeita')} de ${c.nome}, ${c.uf}, em ${ano}`, fim: `${part[i] ? ', ' + partido(part[i]) : ''}${mais || (no ? '' : '. No cargo hoje: a confirmar')}`,
        ordem: c.ordem - (sit > 3 ? .5 : 0), cargo: `prefeito ${enxuta(limpa(c.nome))} ${c.uf.toLowerCase()} prefeita` };
    });
    // governador eleito em 2026 toma posse em 06/01/2027 (Emenda Constitucional 111/2021)
    const posse = hojeISO() >= '2027-01-06';
    return l.filter(Boolean).concat(h.governadores.map(([uf, n, s]) => ({ t: 'h', id: uf, uf, rot: n, nome: limpa(n), resto: '', tipo: posse ? 'Governador(a)' : 'Eleito(a) em 2026', desc: `${posse ? '' : 'Governo '}${posse ? UFS[uf] : deUf(uf)}, ${partido(s)}`,
      linha: posse ? `Governador(a) ${deUf(uf)}` : `Eleito(a) para o governo ${deUf(uf)}`, fim: `, ${partido(s)}${posse ? '' : '. Posse em 06/01/2027'}`, ordem: 2, cargo: `governador ${enxuta(limpa(UFS[uf]))} ${uf.toLowerCase()} governadora` })))
      .map(x => ({ ...x, k: `${x.cargo} ${x.nome} ${x.resto}`, pal: `${x.cargo} ${x.nome} ${x.resto}`.split(' ') }));
  }
  function destinoBusca(t, id) {
    if (t === 'a') return id;
    if (t === 'p') return '/parlamentar?id=' + encodeURIComponent(id);
    if (t === 'g') return '/partido?sigla=' + encodeURIComponent(id);
    if (t === 'u' || (t === 'h' && id.length > 2)) return '/municipio?id=' + encodeURIComponent(id);
    if (t === 'e' || t === 'h') return '/estado?uf=' + encodeURIComponent(id);
    if (t === 'o') return '/ministerio?id=' + encodeURIComponent(id);
    if (t === 'c') return `/congresso/bancadas?aba=comissoes&casa=${id.split('-')[0]}&comissao=${encodeURIComponent(id)}`;
    return '/proposicao?id=' + encodeURIComponent(id);
  }
  const semDobra = s => s.replace(/(.)\1+/g, '$1');   // letra dobrada conta como uma: "motta" e "mota" ficam iguais
  // a e b diferem em no máximo uma letra (trocada, faltando, sobrando) ou em duas vizinhas invertidas
  function quaseIgual(a, b) {
    if (a === b) return true;
    const la = a.length, lb = b.length;
    if (Math.abs(la - lb) > 1) return false;
    let i = 0;
    while (i < la && i < lb && a[i] === b[i]) i++;
    if (la === lb) return a.slice(i + 1) === b.slice(i + 1) || (a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2));
    return la > lb ? a.slice(i + 1) === b.slice(i) : a.slice(i) === b.slice(i + 1);
  }
  // o termo digitado parece a palavra do índice (ou o começo dela)? Termo curto não ganha tolerância: casaria com tudo
  function parecida(termo, palavra) {
    const t = semDobra(termo), p = semDobra(palavra);
    if (t.length < 3) return false;   // "zzzz" vira "z"
    if (p.startsWith(t)) return true;
    if (termo.length < 4) return false;
    if (quaseIgual(termo, palavra) || quaseIgual(t, p)) return true;
    if (termo.length < 5) return false;
    return [-1, 0, 1].some(d => quaseIgual(t, p.slice(0, t.length + d)));
  }
  // Procura no índice leve. Primeiro ao pé da letra (todos os termos dentro da chave); se nada casar, aceita nomes parecidos e avisa com
  // aprox = true, para a tela dizer que o resultado é aproximado. Quando só um prefeito casa ("hugo mota"), os parlamentares de nome parecido
  // vêm depois dele, e perto diz quantos são: são 5.600 prefeitos, e um deles não pode esconder quem o painel acompanha.
  function procurar(itens, q, tipo) {
    const nq = limpa(q), todos = nq.split(' ').filter(Boolean), uteis = todos.filter(x => !SOLTAS.test(x)), termos = uteis.length ? uteis : todos, nu = termos.join(' ');
    if (!termos.length) return { itens: [], aprox: false, perto: 0 };
    // 0 não casa, 1 os termos estão lá, 2 cada termo começa uma palavra
    const casa = x => !termos.every(t => x.k.includes(t)) ? 0 : termos.every(t => x.pal.some(w => w.startsWith(t))) ? 2 : 1;
    // cargo no Congresso só conta quando alguém o pede: "verde" acha Cleber Verde, e não quem lidera o Partido Verde. O presidente da República não
    // está no índice, e a busca por ele não pode cair em quem preside o Republicanos
    const pedeCargo = !termos.includes('republica') && termos.some(t => t.length > 2 && CARGOS.some(c => c.startsWith(t) || t.startsWith(c)));
    const exatos = [], mistos = [], perto = [], pertoH = [];
    let semPrefeito = 0;
    for (const it of itens) {
      if (tipo && it.t !== tipo) continue;
      const ativo = it.t === 'p' && !/fora de exerc/.test(it.desc) || /[gcmo]/.test(it.t) ? 5 : 0, c = it.t === 'a' ? 0 : casa(it);
      let p = 0, achado = it;
      if (it.t === 'a') {
        // o nome inteiro da página vem antes de todos; o começo dele, depois de quem tem o nome começado assim
        if (it.nomes.some(x => x.k === nq || enxuta(x.k) === nu)) p = 900;
        else if (nq.length > 2 && it.nomes.some(x => x.k.startsWith(nq))) p = 40;
        else if (nq.length > 2 && it.nomes.some(casa)) p = 10;
      } else if (it.t === 'u' || it.t === 'e') {
        // 5.571 nomes de município não podem empurrar para baixo quem o painel acompanha: o nome começado pelo termo vale
        // menos que o do parlamentar, e entre municípios vem antes o mais populoso
        if (it.nome === nq || it.k === nq) p = it.t === 'e' ? 48 : 45;
        else if (it.t === 'e' && it.id.toLowerCase() === nq) p = 60;
        else if (c) p = it.k.startsWith(nq) ? 18 : c === 2 ? 8 : 0.5;
      } else if (it.t === 'h') {
        // pelo cargo ("prefeito de caruaru"), pelo nome ou pela cidade, nesta ordem, e sempre depois de parlamentar e de cidade com o mesmo nome.
        // Quem usa um nome só ("Neri") vem depois do parlamentar que o tem no meio do dele
        if (it.nome === nq) p = nq.includes(' ') ? 44 : 18.5;
        else if (c === 2) {
          p = it.cargo.startsWith(nu) ? 42 : /^(prefeit|governador)/.test(termos[0]) ? 30 : it.nome.startsWith(nq) ? 17 : termos.every(t => it.nome.includes(t)) ? 7 : 0;
          if (!p) { mistos.push([it.ordem, it]); continue; }   // um termo no nome e outro na cidade: "rodrigo caruaru"
        }
      } else if (it.t !== 'p' && limpa(it.rot) === nq) p = 1000;
      else if (it.t === 'o' && it.nomes.includes(nq)) p = 850;   // "fazenda", "mec", "itamaraty": logo depois da página que tenha esse nome
      else {
        if (c) p = it.k.startsWith(nq) ? 50 : c === 2 ? 20 : 1;
        if (p === 20 && it.t === 'p' && !termos.every(t => limpa(it.rot).includes(t))) p = 14;   // só pelo nome civil: depois de quem usa o nome
        for (const x of (pedeCargo && it.cargos) || []) {
          const y = casa({ k: x.k + ' ' + it.k, pal: x.pal.concat(it.pal) }), v = y < 2 ? 0 : (x.nomes.some(k => k.startsWith(nu)) ? 52 : 22) - x.ordem * 0.1;
          if (v > p) { p = v; achado = { ...it, desc: `${x.rot}, ${it.desc.replace(/^(Dep|Sen)\. /, '')}`, cargo: x.rot }; }
        }
      }
      if (p) { exatos.push([p + ativo + (it.ordem || 0) * 0.4, achado]); if (it.t !== 'h') semPrefeito++; }
      else if (it.t === 'h') pertoH.push(it);
      else if (it.t !== 'a' && !semPrefeito && termos.every(x => it.k.includes(x) || it.pal.some(w => parecida(x, w)))) perto.push([ativo, it]);
    }
    if (!exatos.length && !mistos.length && !perto.length) pertoH.forEach(it => { if (termos.every(x => it.k.includes(x) || it.pal.some(w => parecida(x, w)))) perto.push([it.ordem, it]); });
    const ORDEM = 'apogcmeuh', emOrdem = l => l.sort((a, b) => b[0] - a[0] || ORDEM.indexOf(a[1].t) - ORDEM.indexOf(b[1].t) || a[1].rot.localeCompare(b[1].rot, 'pt-BR')).map(x => x[1]);
    if (exatos.length) {
      const junto = !semPrefeito ? emOrdem(perto.filter(x => x[1].t === 'p')).slice(0, 3) : [];
      return { itens: emOrdem(exatos).concat(junto), aprox: false, perto: junto.length };
    }
    // nome e cidade misturados só valem quando não há parlamentar de nome parecido
    return perto.length || !mistos.length ? { itens: emOrdem(perto), aprox: perto.length > 0, perto: 0 } : { itens: emOrdem(mistos), aprox: false, perto: 0 };
  }
  // a ficha de uma proposição, por qualquer dos números dela, lendo só a fatia dela: um projeto que volta da outra Casa ganha
  // número novo, e o "PLS 284/2012" leva à ficha do PL 2269/2026
  async function fichaDaProposicao(chave) {
    const f = (await json(`prop/${fatia(chave)}.json`))[chave];
    return f && f.ficha ? (await json(`prop/${fatia(f.ficha)}.json`))[f.ficha] || null : f || null;
  }
  // a mesma, ou null quando a base não a tem ou não respondeu
  const proposicaoDaBase = chave => fichaDaProposicao(chave).catch(() => null);

  // ---------- cabeçalho: menu, busca com sugestões, conta, rota atual, demonstração ----------
  function iniciarSugestoes(form, inp, cx, aoFechar) {
    let ops = [], ativo = -1, vez = 0, espera, listaDe = null;   // listaDe: o texto para o qual a lista na tela foi montada
    const status = document.getElementById('csSugN');
    const fechar = () => {
      vez++; ops = []; ativo = -1; listaDe = null; cx.hidden = true; cx.innerHTML = '';
      inp.setAttribute('aria-expanded', 'false'); inp.removeAttribute('aria-activedescendant');
    };
    const marcar = i => {
      ativo = i;
      ops.forEach((o, j) => o.setAttribute('aria-selected', j === i ? 'true' : 'false'));
      if (i < 0) { inp.removeAttribute('aria-activedescendant'); return; }
      inp.setAttribute('aria-activedescendant', ops[i].id);
      const o = ops[i];   // rola só a caixa de sugestões, não a página
      if (o.offsetTop < cx.scrollTop) cx.scrollTop = o.offsetTop;
      else if (o.offsetTop + o.offsetHeight > cx.scrollTop + cx.clientHeight) cx.scrollTop = o.offsetTop + o.offsetHeight - cx.clientHeight;
    };
    const opcao = (i, href, rot, desc, tipo, casa, foto) => `<a class="cs__op${foto ? ' cs__op--foto' : ''}" role="option" id="csOp${i}" aria-selected="false" href="${href}">${foto || ''}<span class="cs__op-rot">${esc(rot)}</span><span class="cs__op-desc">${esc(desc)}</span><span class="cs__op-tipo${casa ? ' cs__op-tipo--' + casa : ''}">${tipo}</span></a>`;
    const todos = (i, q, txt) => `<a class="cs__op cs__op--todos" role="option" id="csOp${i}" aria-selected="false" href="/busca?q=${encodeURIComponent(q)}">${txt}</a>`;
    function deItem(it, i) {
      const casa = it.t === 'p' || it.t === 'c' ? it.id.split('-')[0] : it.t === 'm' ? 'congresso' : '';
      const tipo = it.t === 'p' ? (CASAS[casa] || 'Parlamentar') : it.tipo || ({ a: 'Página', g: 'Partido', c: 'Comissão', o: 'Governo', u: 'Município', e: 'Estado' })[it.t] || (/^MPV/.test(it.id) ? 'MP' : 'Proposição');
      const mini = it.t === 'p' && fotoPar(it.id);
      const foto = it.t === 'p' ? mini ? `<img src="${mini}" alt="" width="30" height="30">` : '<span class="cs__sem"></span>' : it.uf ? bandeira(it.uf, 'band--fio') : '';
      return opcao(i, destinoBusca(it.t, it.id), it.rot, it.t === 'u' || it.t === 'e' ? it.desc.split(' · ')[1] : it.desc, tipo, casa, foto);
    }
    async function montar(q) {
      const chave = chaveDeTexto(q);
      if (chave) {
        const p = await proposicaoDaBase(chave);
        if (p) return { html: opcao(0, destinoBusca('r', p.chave), rotProp(p.chave) + (p.chave === chave ? '' : ` (${outroNumero(p, chave)})`), p.ementa || p.descricao_tipo || '', 'Proposição', ''), n: 1 };
        return { html: `<p class="cs__sug-nota">${esc(rotProp(chave))} não está na base do painel.</p>` + todos(0, q, 'Ver o que a base reúne'), n: 0 };
      }
      const r = procurar(await indiceLeve(), q);
      const certos = r.itens.slice(0, r.itens.length - r.perto).slice(0, 7 - r.perto), lista = certos.concat(r.perto ? r.itens.slice(-r.perto) : []);
      let html = r.aprox ? '<p class="cs__sug-nota">Nada com essa grafia. Nomes parecidos:</p>' : '';
      html += lista.map((it, i) => (r.perto && i === certos.length ? '<p class="cs__sug-nota">No Congresso, nomes parecidos:</p>' : '') + deItem(it, i)).join('');
      html += todos(lista.length, q, !lista.length ? `Procurar “${esc(q)}” nas ementas das proposições`
        : r.itens.length > lista.length ? `Ver os ${num(r.itens.length)} resultados` : 'Ver na página de resultados, com as proposições');
      return { html, n: r.itens.length };
    }
    async function sugerir() {
      const q = inp.value.trim(), minha = ++vez;
      if (q.length < 2) { fechar(); return; }
      let m;
      try { m = await montar(q); } catch (e) { return; }   // sem o índice, o Enter ainda leva à página de resultados
      if (minha !== vez) return;
      cx.innerHTML = m.html; listaDe = q;
      cx.querySelectorAll('img').forEach(im => { im.onerror = () => { im.style.visibility = 'hidden'; }; });   // quem não tem foto fica com o espaço em branco
      cx.hidden = false; cx.scrollTop = 0;
      inp.setAttribute('aria-expanded', 'true');
      ops = [...cx.querySelectorAll('[role="option"]')];
      marcar(ops.length ? 0 : -1);
      if (status) status.textContent = m.n ? `${num(m.n)} ${m.n === 1 ? 'sugestão' : 'sugestões'}. Enter abre a primeira.` : 'Nenhuma sugestão.';
    }
    // sem lista na tela (índice ainda chegando): decide para onde o Enter leva
    async function destino(q) {
      const chave = chaveDeTexto(q);
      try {
        if (chave) return (await proposicaoDaBase(chave)) ? destinoBusca('r', chave) : '/busca?q=' + encodeURIComponent(q);
        const r = procurar(await indiceLeve(), q);
        if (r.itens.length) return destinoBusca(r.itens[0].t, r.itens[0].id);
      } catch (e) { /* segue para a página de resultados */ }
      return '/busca?q=' + encodeURIComponent(q);
    }
    inp.addEventListener('input', () => { clearTimeout(espera); espera = setTimeout(sugerir, 90); });
    inp.addEventListener('focus', () => { if (cx.hidden && inp.value.trim().length >= 2) sugerir(); });
    inp.addEventListener('keydown', ev => {
      if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
        if (cx.hidden) { sugerir(); ev.preventDefault(); return; }
        if (!ops.length) return;
        ev.preventDefault();
        marcar((ativo + (ev.key === 'ArrowDown' ? 1 : ops.length - 1)) % ops.length);
      } else if (ev.key === 'Escape') {
        if (!cx.hidden) { fechar(); ev.stopPropagation(); } else if (aoFechar) aoFechar();
      } else if (ev.key === 'Enter') {
        const q = inp.value.trim();
        if (!q) return;
        ev.preventDefault();
        clearTimeout(espera);
        // a lista na tela só vale se foi montada para o texto que está no campo: quem digita depressa e tecla Enter
        // antes de a lista se refazer não pode cair na sugestão do texto anterior
        if (!cx.hidden && ativo >= 0 && listaDe === q) { location.href = ops[ativo].href; return; }
        fechar();
        destino(q).then(u => { location.href = u; });
      }
    });
    // o botão Buscar leva à página de resultados; só o número de uma proposição da base abre a ficha direto
    form.addEventListener('submit', ev => {
      const q = inp.value.trim();
      ev.preventDefault();
      if (!q) { inp.focus(); return; }
      const chave = chaveDeTexto(q), lista = '/busca?q=' + encodeURIComponent(q);
      if (!chave) { location.href = lista; return; }
      proposicaoDaBase(chave).then(p => { location.href = p ? destinoBusca('r', chave) : lista; });
    });
    cx.addEventListener('mousedown', ev => ev.preventDefault());   // o clique na sugestão não tira o foco do campo antes da hora
    form.addEventListener('focusout', () => setTimeout(() => { if (!form.contains(document.activeElement)) { fechar(); if (aoFechar) aoFechar(true); } }, 0));
  }

  // o item do menu e a aba do campo de cor que correspondem ao endereço: caminho e, quando há, o corte (?aba=)
  function marcarAbas() {
    const limpo = c => c.replace(/\.html$/, '').replace(/\/$/, '') || '/', rota = limpo(location.pathname), aba = param('aba', '');
    const { area, menu = area } = document.documentElement.dataset;
    document.querySelectorAll('.cs-nav__area').forEach(a => { if (a.parentNode.dataset.ar === menu) a.setAttribute('aria-current', 'true'); });
    ['.cs-nav__sub a', '.cs-nav__mais a', '.cab .abas a'].forEach(q => {
      const ls = [...document.querySelectorAll(q)].map(a => { const u = new URL(a.href); return { a, ok: limpo(u.pathname) === rota, aba: u.searchParams.get('aba') || '' }; });
      // corte sem aba própria (?aba=comissoes nas bancadas): vale a página
      const certa = ls.find(x => x.ok && x.aba === aba) || ls.find(x => x.ok && !x.aba);
      ls.forEach(x => { if (x === certa) x.a.setAttribute('aria-current', 'page'); else x.a.removeAttribute('aria-current'); });
      // no celular as abas correm para o lado: a escolhida fica à vista
      const cx = certa && certa.a.closest('.abas');
      if (cx && cx.scrollWidth > cx.clientWidth) cx.scrollLeft = certa.a.offsetLeft - (cx.clientWidth - certa.a.offsetWidth) / 2;
    });
  }

  // página que tem um corte por aba (?aba=): a aba troca o corte sem recarregar e sem perder os filtros
  function aoTrocarAba(fn) {
    document.querySelectorAll('.cab .abas a').forEach(a => a.addEventListener('click', ev => {
      const u = new URL(a.href);
      if (u.pathname !== location.pathname || ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
      ev.preventDefault();
      fn(u.searchParams.get('aba') || '');
      marcarAbas();
    }));
  }

  // filtros de uma lista: "Limpar" só aparece com filtro ligado e, no celular, os campos abrem por um botão que diz quantos estão em uso
  function filtros(form) {
    const cs = [...form.querySelectorAll('.campo, .chk')], bt = document.createElement('button'), limpa = form.querySelector('#limpa, [data-limpa]');
    bt.type = 'button'; bt.className = 'bt filtros__bt'; bt.setAttribute('aria-expanded', 'false');
    bt.onclick = () => bt.setAttribute('aria-expanded', String(form.classList.toggle('aberto')));
    const conta = () => {
      const k = cs.filter(c => { const e = c.querySelector('select,input'); return e && (e.type === 'checkbox' ? e.checked : e.value && !('fixo' in e.dataset) && !(e === form.elements.ano && !e.querySelector('option[value=""]'))); }).length;
      bt.textContent = k ? `Filtros (${k})` : 'Filtros';
      if (limpa) limpa.hidden = !k;
    };
    if (cs.length > 2) { form.classList.add('filtros--abre'); form.prepend(bt); }
    ['input', 'change', 'click'].forEach(t => form.addEventListener(t, () => setTimeout(conta)));
    conta();
    return conta;
  }

  function iniciarTopo() {
    const raiz = document.documentElement;
    const cs = document.getElementById('cs'), nav = document.getElementById('nav');
    const bt = document.getElementById('menuBt'), btB = document.getElementById('buscaBt');
    const form = document.getElementById('csBusca'), inp = document.getElementById('buscaTopo');
    marcarAbas();

    // altura do que fica fixo no alto (na capa, só no celular)
    const medir = () => raiz.style.setProperty('--topo-fixo', (cs && getComputedStyle(cs).position === 'sticky' ? cs.offsetHeight : 0) + 'px');
    medir();
    if (window.ResizeObserver && cs) new ResizeObserver(medir).observe(cs);
    window.addEventListener('resize', medir);

    const abrirMenu = on => {
      if (!nav || !bt) return;
      nav.classList.toggle('aberta', on); bt.setAttribute('aria-expanded', on ? 'true' : 'false');
      if (on) { abrirBusca(false); nav.style.setProperty('--pe-topo', cs.getBoundingClientRect().bottom + 'px'); }   // o menu vai até o pé da tela, também com a faixa de aviso no alto
    };
    // em tela média e estreita o campo de busca fica recolhido atrás do botão Buscar
    const abrirBusca = (on, foco) => {
      if (!cs || !form) return;
      cs.classList.toggle('cs--busca', on);
      if (btB) { btB.setAttribute('aria-expanded', on ? 'true' : 'false'); btB.textContent = on ? 'Fechar' : 'Buscar'; }
      if (on) { abrirMenu(false); inp.focus({ preventScroll: true }); } else if (foco && form.contains(document.activeElement)) (foco.offsetParent ? foco : inp).focus();
    };
    if (bt) bt.onclick = () => abrirMenu(!nav.classList.contains('aberta'));
    if (btB) btB.onclick = () => abrirBusca(!cs.classList.contains('cs--busca'), btB);
    if (form && inp) iniciarSugestoes(form, inp, document.getElementById('csSug'), saiu => {
      // Esc devolve o foco ao botão; ao sair do campo vazio, o painel de busca fecha
      if (!saiu) abrirBusca(false, btB);
      else if (!inp.value.trim()) abrirBusca(false);
    });
    document.addEventListener('keydown', ev => {
      if (ev.key === 'Escape' && nav && nav.classList.contains('aberta')) { abrirMenu(false); bt.focus(); }
      // "/" leva ao campo de busca, de qualquer ponto da página
      if (ev.key === '/' && !ev.ctrlKey && !ev.metaKey && !ev.altKey && !/^(INPUT|TEXTAREA|SELECT)$/.test(ev.target.tagName) && !ev.target.isContentEditable) {
        const campo = inp || document.getElementById('buscaQ');
        if (!campo) return;
        ev.preventDefault();
        if (inp && !inp.offsetParent) abrirBusca(true); else campo.focus();
      }
    });
    document.addEventListener('click', ev => {   // toque fora do menu aberto fecha o menu
      if (nav && nav.classList.contains('aberta') && !nav.contains(ev.target) && !bt.contains(ev.target)) abrirMenu(false);
    });

    const f = document.getElementById('semLogin'); if (f && CFG.demo) f.hidden = false;
    // quem entrou vê "Admin" (se for) e "Sair" no canto direito, com o site aberto ou fechado
    if (document.getElementById('conta')) {
      const sai = para => fetch('/api/auth/logout', { method: 'POST', credentials: 'same-origin' }).finally(() => { location.href = para; });
      // o navegador guarda só o acesso de quem entrou ("admin" ou "viewer"), sem o e-mail: os dois já nascem com a página, e o menu não anda quando a resposta chega
      const CC = 'painel-governo:conta', guarda = v => { try { if (v) localStorage.setItem(CC, v); else localStorage.removeItem(CC); } catch (e) { /* navegador sem armazenamento */ } };
      const conta = (acesso, email) => ['conta', 'contaMenu'].forEach(id => {
        const el = document.getElementById(id);
        if (!el) return;
        el.innerHTML = acesso ? `<span class="cs__quem">${esc(email || '')}</span>${acesso === 'admin' ? '<a href="/admin">Admin</a>' : ''}<button type="button">Sair</button>` : '';
        if (id === 'contaMenu') el.hidden = !acesso;
        if (acesso) el.querySelector('button').onclick = () => { guarda(''); sai(CFG.demo ? '/' : '/login'); };
      });
      if (!NO_LOGIN) {
        let antes = ''; try { antes = localStorage.getItem(CC) || ''; } catch (e) { /* idem */ }
        if (antes) conta(antes);
        fetch('/api/auth/me', { credentials: 'same-origin' }).then(r => r.ok ? r.json() : null).then(u => {
          if (!u) return;
          if (u.fora && !CFG.demo) sai('/login?err=fora');   // saiu da planilha de acesso
          const acesso = u.email ? u.acesso || 'viewer' : '';
          guarda(acesso); if (acesso || antes) conta(acesso, u.email);
        }).catch(() => {});
      }
    }
    if (!NO_LOGIN) json('meta.json').then(m => {
      const g = document.getElementById('geradoEm');
      if (g && m.gerado_em) g.textContent = `Dados gerados em ${dataHora(m.gerado_em)}.`;
    }).catch(() => {});
  }
  document.addEventListener('DOMContentLoaded', iniciarTopo);

  // contagem de visitas da Vercel, sem cookie e só no endereço publicado. Vai o caminho da página, sem o que vem depois do "?": o que
  // se procurou, os filtros e a ficha aberta não saem daqui (texto em /sobre#acesso)
  function contarVisita() {
    if (location.origin !== CFG.endereco) return;
    window.va = window.va || function () { (window.vaq = window.vaq || []).push(arguments); };
    window.va('beforeSend', e => ({ ...e, url: e.url.split(/[?#]/)[0] }));
    document.head.append(Object.assign(document.createElement('script'), { src: '/_vercel/insights/script.js', defer: true }));
  }
  window.addEventListener('load', contarVisita);

  // ---------- resumo das proposições: dica ao parar o cursor, foco do teclado e botão "Resumo" no celular ----------
  // O texto foi escrito antes, por IA, a partir do texto oficial, e conferido por teste e por segunda leitura
  // (ferramentas/resumos). Nada de IA roda no site: aqui só se mostra o que scripts/montar_site.py publicou em
  // recortes/resumos/. Sem resumo, a dica mostra a ementa oficial, com esse rótulo.
  const PROP = 'a[href^="/proposicao?id="]';
  const RC = CFG.resumos || {};
  let dicas = null;
  function resumos() {
    if (!RC.n) return Promise.resolve({});
    if (!dicas) dicas = json('resumos/dicas.json').then(d => d.itens || {}).catch(() => { dicas = null; return {}; });
    return dicas;
  }
  // { chave: resumo }, só das proposições que a página cita: hoje, votacoes ou pauta (scripts/montar_site.py)
  const resumosDe = pagina => RC.n ? json(`resumos/${pagina}.json`).catch(() => ({})) : Promise.resolve({});
  // do que trata a proposição: o resumo aprovado ou, sem ele, a ementa oficial, com esse rótulo
  const doQueTrata = (res, k, ementa) => res[k] ? esc(res[k]) : ementa ? `<span class="ementa">Ementa:</span> ${esc(ementa)}` : '';
  // { dica, ficha, texto_lido, fonte_lida_em } da proposição, ou null
  async function resumoCompleto(k) {
    if (!RC.n || !k) return null;
    const n = parseInt(String(k).split('-')[1], 10);
    if (isNaN(n)) return null;
    try { return (await json(`resumos/${n % RC.fatias}.json`))[k] || null; } catch (e) { return null; }
  }
  // fonte e data do resumo, como em todo bloco do painel: qual texto foi resumido (desde 11/12/2026) e de quando
  function seloResumo(lidaEm, desc, dataTexto) {
    return `Fonte: ${desc || 'texto oficial'}${desc && dataTexto ? ' (' + data(dataTexto) + ')' : ''}${lidaEm ? ', lido em ' + data(lidaEm) : ''}`;
  }
  function chaveDoLink(a) { try { return new URL(a.href, location.href).searchParams.get('id'); } catch (e) { return null; } }
  const foraDaDica = a => !!a.closest('.cs, .cs-nav, .folha');

  // dica flutuante (computador): abre com o cursor parado 0,3 s sobre o link ou com o foco do teclado
  let dicaEl = null, dicaAlvo = null, dicaT = 0, ultimoToque = 0, ultimoTipo = '';
  function mostrarDicaEm(a) {
    if (a.matches(PARL)) { mostrarDicaParl(a); return; }
    if (a.matches(TERMO)) { glossario().then(() => { const h = textoTermoDe(a); if (h && dicaAlvo === a && a.isConnected) abrirDica(a, h); }); return; }
    const k = chaveDoLink(a);
    if (!k) return;
    resumos().then(async ds => {
      const r = ds[k];
      let corpo;
      if (r) corpo = `<p class="dica__txt">${esc(r[0])}</p><p class="dica__selo">${esc(seloResumo(r[1], r[2], r[3]))}</p>`;
      else {
        const p = await proposicaoDaBase(k);
        if (!p || !p.ementa) return;
        corpo = `<p class="dica__selo dica__selo--alto">Ementa oficial</p><p class="dica__txt">${esc(p.ementa)}</p>`;
      }
      if (dicaAlvo !== a || !a.isConnected) return;   // o cursor ou o foco já saiu
      abrirDica(a, `<p class="dica__rot">${esc(rotProp(k))}</p>${corpo}`);
    });
  }
  // abre a dica junto do link: abaixo; sem espaço embaixo, acima; nunca fora da tela
  function abrirDica(a, html) {
    if (!dicaEl) {
      dicaEl = document.createElement('div');
      dicaEl.id = 'dicaProp'; dicaEl.className = 'dica'; dicaEl.setAttribute('role', 'tooltip'); dicaEl.hidden = true;
      document.body.appendChild(dicaEl);
    }
    dicaEl.innerHTML = html;
    dicaEl.hidden = false;
    a.setAttribute('aria-describedby', 'dicaProp');
    const rl = a.getBoundingClientRect(), k = zoom(), larg = document.documentElement.clientWidth / k, topo = rl.top / k;
    dicaEl.style.left = '0px'; dicaEl.style.top = '0px';
    const w = dicaEl.offsetWidth, h = dicaEl.offsetHeight;
    let y = rl.bottom / k + 8;
    if (y + h > window.innerHeight / k - 8 && topo - h - 8 >= 8) y = topo - h - 8;
    dicaEl.style.left = Math.round(Math.max(12, Math.min(rl.left / k, larg - w - 12))) + 'px';
    dicaEl.style.top = Math.round(y) + 'px';
  }
  // ---------- dica do parlamentar: foto, partido, situação, cargo e voto com o governo, ao parar o cursor sobre o nome ----------
  // Tudo vem das Casas (cadastro, lideranças, comissões e votações nominais) e do TSE, montado pela rotina em
  // parlamentares_dica.json (recortes/gerar.py). A foto é a miniatura que a rotina guarda (recortes/fotos.py), servida
  // pelo próprio site: 2 a 3 KB por foto, em vez dos 20 a 280 KB do original das Casas. Nada aqui é escrito por IA.
  // No celular e em tela de toque não há dica: o toque no nome abre a ficha, que mostra o mesmo e mais.
  const PARL = 'a[href^="/parlamentar?id="]';
  let dicasParl = null;
  function dadosDicaParl() {
    if (!dicasParl) dicasParl = json('parlamentares_dica.json').catch(() => { dicasParl = null; return null; });
    return dicasParl;
  }
  // [nome, casa, sexo, partido, uf, em exercício (1/0), situação, taxa com o governo, votos com orientação,
  //  taxa da bancada, cargo de destaque, composição de 2027, tem foto]: a ordem está em "campos"
  function textoDicaParl(id, x, d) {
    const [nome, casa, sexo, partido, uf, ex, situacao, taxa, nv, taxaBancada, destaque, em2027] = x, foto = fotoPar(id);
    const cargo = casa === 'camara' ? (sexo === 'F' ? 'Deputada federal' : 'Deputado federal') : (sexo === 'F' ? 'Senadora' : 'Senador');
    const linhas = [];
    linhas.push(esc(ex ? 'Em exercício' : (situacao || 'Fora de exercício')) + (destaque ? ' · ' + esc(destaque) : ''));
    if (nv) linhas.push(`Votou com o governo em <b>${pct(taxa)}</b> dos ${num(nv)} votos com orientação`
      + (taxaBancada != null ? `; média do ${esc(partido)} ${casa === 'camara' ? 'na Câmara' : 'no Senado'}: ${pct(taxaBancada)}` : ''));
    if (em2027) linhas.push(esc(em2027));
    const f = d.datas && d.datas[casa];
    const fontes = [FONTES[casa]].concat(em2027 ? [FONTES.tse] : []).join(' e ');
    return `<div class="dica-p">${foto ? `<img class="dica-p__foto" src="${foto}" alt="" width="54" height="72" onerror="this.remove()">` : ''}`
      + `<div class="dica-p__txt"><p class="dica__rot dica__rot--${casa === 'camara' ? 'camara' : 'senado'}">${esc(cargo)}${partido ? ' · ' + esc(partido) + (uf ? '-' + esc(uf) : '') : ''}</p>`
      + `<p class="dica-p__nome">${esc(nome)}</p>${linhas.map(l => `<p class="dica-p__lin">${l}</p>`).join('')}</div></div>`
      + `<p class="dica__selo">Fonte: ${esc(fontes)}${f ? ' · dados coletados em ' + esc(data(f)) : ''}</p>`;
  }
  function mostrarDicaParl(a) {
    let id;
    try { id = new URL(a.href, location.href).searchParams.get('id'); } catch (e) { return; }
    if (!id) return;
    dadosDicaParl().then(d => {
      const x = d && d.itens && d.itens[id];
      if (!x || dicaAlvo !== a || !a.isConnected) return;   // sem dado ou o cursor já saiu
      abrirDica(a, textoDicaParl(id, x, d));
    });
  }
  function esconderDica() {
    clearTimeout(dicaT);
    if (dicaAlvo) dicaAlvo.removeAttribute('aria-describedby');
    dicaAlvo = null;
    if (dicaEl) dicaEl.hidden = true;
  }
  function agendarDica(a) {
    if (a === dicaAlvo) return;
    esconderDica();
    dicaAlvo = a;
    dicaT = setTimeout(() => mostrarDicaEm(a), 300);
  }
  const linkDe = ev => (ev.target && ev.target.closest ? ev.target.closest(`${PROP}, ${PARL}, ${TERMO}`) : null);
  document.addEventListener('pointerover', ev => {
    if (ev.pointerType !== 'mouse') return;
    const a = linkDe(ev);
    if (a && !foraDaDica(a)) agendarDica(a);
  });
  document.addEventListener('pointerout', ev => {
    const a = linkDe(ev);
    if (a && a === dicaAlvo && !(ev.relatedTarget && a.contains(ev.relatedTarget)) && document.activeElement !== a) esconderDica();
  });
  document.addEventListener('pointerdown', ev => { ultimoToque = Date.now(); ultimoTipo = ev.pointerType || ''; esconderDica(); }, true);
  document.addEventListener('focusin', ev => {
    const a = linkDe(ev);
    if (a && !foraDaDica(a) && Date.now() - ultimoToque > 600) agendarDica(a);   // foco vindo de toque ou clique não abre a dica
    else if (dicaAlvo && a !== dicaAlvo) esconderDica();
  });
  document.addEventListener('focusout', ev => { if (ev.target === dicaAlvo) esconderDica(); });
  window.addEventListener('scroll', () => { if (dicaEl && !dicaEl.hidden) esconderDica(); }, { passive: true });

  // botão "Resumo" (celular e tela de toque): ao lado do link que é título de item de lista; abre uma folha na base da tela
  const TITULO = '.item__tit, .blk__tit, .blk__l1';
  let marcarPendente = false;
  function botoesResumo() {
    marcarPendente = false;
    const raiz = document.getElementById('conteudo');
    if (!raiz || !RC.n) return;
    const links = [...raiz.querySelectorAll(PROP)].filter(a => !a.dataset.resumo && a.closest(TITULO) && !a.closest('table') && /\d\/\d{4}/.test(a.textContent));
    if (!links.length) return;
    links.forEach(a => { a.dataset.resumo = '1'; });
    resumos().then(ds => links.forEach(a => {
      const k = chaveDoLink(a);
      if (!k || !ds[k] || !a.isConnected) return;
      const item = a.closest('.blk, .item, li') || a.closest(TITULO).parentElement;   // o item que já traz o resumo escrito não precisa do botão
      if (item.textContent.replace(/\s+/g, ' ').includes(ds[k][0].slice(0, 60))) return;
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'resumo-bt'; b.textContent = 'Resumo'; b.dataset.chave = k;
      b.setAttribute('aria-label', 'Resumo de ' + rotProp(k));
      b.setAttribute('aria-haspopup', 'dialog');
      a.after(b);
    }));
  }
  if (window.MutationObserver) {
    new MutationObserver(() => {
      if (marcarPendente) return;
      marcarPendente = true;
      requestAnimationFrame(botoesResumo);
    }).observe(document.documentElement, { childList: true, subtree: true });
  }
  document.addEventListener('DOMContentLoaded', botoesResumo);

  let folhaEl = null, folhaDe = null;
  function abrirFolha(b) {
    const k = b.dataset.chave;
    resumos().then(ds => {
      const r = ds[k];
      if (!r) return;
      mostrarFolha(b, `<p class="folha__rot" id="folhaRot">${esc(rotProp(k))}</p><p class="folha__txt">${esc(r[0])}</p>`
        + `<p class="dica__selo">${esc(seloResumo(r[1], r[2], r[3]))}</p><div class="folha__acoes"><a class="bt bt--pri" href="/proposicao?id=${encodeURIComponent(k)}">Abrir a ficha</a>`
        + '<button class="bt" type="button" data-fechar>Fechar</button></div>');
    });
  }
  function mostrarFolha(b, html) {
    if (!folhaEl) {
      folhaEl = document.createElement('div');
      folhaEl.className = 'folha'; folhaEl.setAttribute('role', 'dialog'); folhaEl.setAttribute('aria-labelledby', 'folhaRot'); folhaEl.hidden = true;
      document.body.appendChild(folhaEl);
    }
    folhaEl.innerHTML = `<div class="folha__corpo" tabindex="-1">${html}</div>`;
    folhaEl.hidden = false;
    folhaDe = b;
    b.setAttribute('aria-expanded', 'true');
    folhaEl.querySelector('[data-fechar]').onclick = () => fecharFolha(true);
    folhaEl.querySelector('.folha__corpo').focus({ preventScroll: true });
  }
  function fecharFolha(devolverFoco) {
    if (!folhaEl || folhaEl.hidden) return;
    folhaEl.hidden = true;
    if (folhaDe) {
      folhaDe.setAttribute('aria-expanded', 'false');
      if (devolverFoco && folhaDe.isConnected) folhaDe.focus({ preventScroll: true });
    }
    folhaDe = null;
  }
  document.addEventListener('click', ev => {
    const b = ev.target && ev.target.closest ? ev.target.closest('.resumo-bt') : null;
    if (b) { ev.preventDefault(); if (folhaDe === b && !folhaEl.hidden) fecharFolha(true); else abrirFolha(b); return; }
    // toque num termo do glossário: a definição abre na folha; o clique do mouse e o Enter seguem o link para o glossário
    const tm = ev.target && ev.target.closest ? ev.target.closest(TERMO) : null;
    if (tm && !foraDaDica(tm) && ultimoTipo && ultimoTipo !== 'mouse' && Date.now() - ultimoToque < 1500) {
      ev.preventDefault();
      if (folhaDe === tm && !folhaEl.hidden) { fecharFolha(true); return; }
      glossario().then(() => {
        const h = textoTermoDe(tm, true);
        if (h) mostrarFolha(tm, h + `<div class="folha__acoes"><a class="bt bt--pri" href="${esc(tm.getAttribute('href'))}">Ver no glossário</a><button class="bt" type="button" data-fechar>Fechar</button></div>`);
      });
      return;
    }
    if (folhaEl && !folhaEl.hidden && !folhaEl.contains(ev.target)) fecharFolha(false);   // toque fora fecha
  });
  document.addEventListener('keydown', ev => {
    if (ev.key !== 'Escape') return;
    if (folhaEl && !folhaEl.hidden) fecharFolha(true);
    if (dicaAlvo) esconderDica();
  });

  // ---------- glossário: termo com sublinhado pontilhado que abre a definição ----------
  // Textos escritos à mão a partir das fontes oficiais citadas em cada termo (textos/glossario), publicados por
  // scripts/montar_site.py em recortes/glossario.json. Nada é escrito por IA no site. Computador: dica ao parar o
  // cursor 0,3 s ou com o foco do teclado, e o clique leva ao glossário; toque: a definição abre na folha da base.
  // A página que usa P.termo, P.termoDoRotulo ou P.situacaoHtml espera P.glossario() antes de desenhar.
  const TERMO = 'a.termo';
  let glos = null, G = null;
  function glossario() {
    if (!glos) glos = json('glossario.json').then(g => {
      g.porId = {};
      g.termos.forEach(t => { g.porId[t.id] = t; });
      g.achar = g.termos.filter(t => t.achar).map(t => [new RegExp(t.achar, 'i'), t.id]);
      G = g;
      return g;
    }).catch(() => { glos = null; return null; });
    return glos;
  }
  function termo(id, texto) {
    const t = G && G.porId[id];
    const rot = texto == null ? (t ? t.termo : id) : texto;
    return t ? `<a class="termo" href="/sobre#g-${esc(id)}" data-termo="${esc(id)}">${esc(rot)}</a>` : esc(rot);
  }
  // rótulo que a fonte manda (regime, apreciação) com o termo que o explica, quando há
  function termoDoRotulo(texto) {
    if (!G || !texto) return esc(texto || '');
    const a = G.achar.find(([re]) => re.test(texto));
    return a ? termo(a[1], texto) : esc(texto);
  }
  const chaveSit = (casa, s) => casa + '|' + semAcento(s);
  // situações da Câmara em que o relator que ela informa é o atual (recortes/gerar.py, RELATA_AGORA); nas outras, é o último que relatou
  const relataAgora = s => /^(Aguardando Parecer|Pronta para Pauta|Aguardando Deliberação)$/.test(s || '');
  function explicaSituacao(casa, s) {
    if (!G || !s) return null;
    const i = G.indice[chaveSit(casa, s)];
    return i == null ? null : Object.assign({ n: i }, G.situacoes[i]);
  }
  // a situação como a fonte manda, com a explicação na dica (e na folha, no toque)
  function situacaoHtml(casa, s) {
    const e = explicaSituacao(casa, s);
    return e ? `<a class="termo" href="/sobre#s-${e.n}" data-sit="${esc(chaveSit(casa, s))}">${esc(frase(s))}</a>` : esc(frase(s));
  }
  const NOME_CASA = { camara: 'na Câmara', senado: 'no Senado', congresso: 'no Congresso' };
  function fonteTermo(t) {
    const nomes = [];
    t.fontes.forEach(f => { const n = f.nome + (/^Constitui/.test(f.nome) && f.ref ? ', ' + f.ref : ''); if (!nomes.includes(n)) nomes.push(n); });
    return nomes.length ? 'Fonte: ' + nomes.join('; ') : 'Definição do painel';
  }
  function textoTermo(t, folha) {
    const rot = esc(t.termo) + (t.nome && t.nome !== t.termo ? ' · ' + esc(t.nome) : '');
    return folha ? `<p class="folha__rot" id="folhaRot">${rot}</p><p class="folha__txt">${esc(t.def)}</p><p class="dica__selo">${esc(fonteTermo(t))}</p>`
      : `<p class="dica__rot">${rot}</p><p class="dica__txt">${esc(t.def)}</p><p class="dica__selo">${esc(fonteTermo(t))}</p>`;
  }
  function textoSituacao(e, s, casa, folha) {
    const cls = folha ? 'folha__txt' : 'dica__txt';
    return `<p class="${folha ? 'folha__rot" id="folhaRot' : 'dica__rot'}">Situação ${NOME_CASA[casa] || ''}: ${esc(frase(s))}</p>`
      + `<p class="${cls}">${esc(e.quer_dizer)}</p>${e.depois ? `<p class="${cls} dica__depois"><b>Depois:</b> ${esc(e.depois)}</p>` : ''}`
      + '<p class="dica__selo">Explicação do painel, com base nas regras citadas no glossário</p>';
  }
  function textoTermoDe(a, folha) {
    if (!G) return '';
    if (a.dataset.sit) {
      const [casa] = a.dataset.sit.split('|');
      const i = G.indice[a.dataset.sit];
      return i == null ? '' : textoSituacao(G.situacoes[i], a.textContent, casa, folha);
    }
    const t = G.porId[a.dataset.termo];
    return t ? textoTermo(t, folha) : '';
  }

  window.P = {
    CFG, VOLTANDO, CASAS, FONTES, VOTOS, esc, semAcento, json, num, pct, reais, reaisCsv, data, dataCurta, dataHora, diaSemana, hojeISO, faltam, noDia, rotProp, chaveDeTexto, outroNumero, frase, orgao, orgaoCurto, orgaoTxt, pares,
    UFS, partido, lParl, lPart, lProp, lVot, versao, lMun, lEst, tagCasa, fatia, fonte, fonteDe, param, params, tabela, naFolha, baixarCsv, lista, salvarLista, acoes,
    falha, grafico, cor, tons, indiceLeve, procurar, fichaDaProposicao, proposicaoDaBase, destinoBusca, irParaAncora, celular, recolhe, comoCalcula, resumoCompleto, seloResumo, resumosDe, doQueTrata,
    resumos, glossario, termo, termoDoRotulo, explicaSituacao, situacaoHtml, relataAgora, marcarAbas, aoTrocarAba, filtros, abasDaFicha, deUf, maiuscula, zoom, hora, nomeProprio, bandeira, fotoPar, quintos, mapa,
  };
})();
