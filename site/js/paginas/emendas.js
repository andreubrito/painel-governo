/* Emendas parlamentares: empenho e pagamento por autor, partido, estado, município e área, com filtros na URL.
   Fonte: arquivos do Portal da Transparência (CGU). Nada aqui cruza emenda com voto. */
(function () {
  'use strict';
  const { esc, json, num, reais, reaisCsv, lParl, lPart, lMun, fonte, dataHora, data, UFS } = P;
  const PADRAO = { ano: '', tipo: '', casa: '', partido: '', uf: '', area: '', q: '', autor: '', aba: '' };
  const TIPO_PORTAL = { especial: 1, individual: 2 };   // codigoTipoEmenda da página da emenda no Portal (conferido em 15/12/2026)
  const portal = (c, tid) => `https://portaldatransparencia.gov.br/emendas/detalhe?codigoEmenda=${c}${TIPO_PORTAL[tid] ? '&codigoTipoEmenda=' + TIPO_PORTAL[tid] : ''}`;
  const R = (v) => reais(v, true);
  const val = (rot, id, extra) => Object.assign({ id, rot, cls: 'n', ordem: 'desc', html: x => reais(x[id]), csv: x => reaisCsv(x[id]) }, extra || {});
  // o empenhado com a barra: o comprimento compara as linhas da tabela e a parte escura é o que já foi pago
  const comBarra = (ls, pago) => { const mx = Math.max(...ls.map(x => x.emp), 1); return val('Empenhado', 'emp', { cls: 'n col-barra', htmlBloco: x => reais(x.emp),
    html: x => `${reais(x.emp)}<span class="prop" aria-hidden="true"><i style="width:${(100 * Math.max(0, x.emp) / mx).toFixed(2)}%"><b style="width:${x.emp > 0 ? Math.min(100, 100 * pago(x) / x.emp).toFixed(1) : 0}%"></b></i></span>` }); };
  const VALORES = ls => [ls ? comBarra(ls, x => x.pago + x.rap) : val('Empenhado', 'emp'), val('Liquidado', 'liq'), val('Pago no ano', 'pago'), val('Restos a pagar pagos', 'rap')];

  let D, anoCache = {};
  const carregaAno = a => anoCache[a] || (anoCache[a] = json(`emendas/ano-${a}.json`));

  function destino(loc, uf) {
    if (/^\d+$/.test(loc)) { const m = D.mun_ibge[loc]; return m ? `${m[0]} (${m[1]})` : `Município ${loc}`; }
    return { U: `Estado ${uf ? '(' + uf + ')' : ''}`, V: `Vários municípios${uf ? ' (' + uf + ')' : ''}`, N: 'Nacional', E: 'Exterior', R: 'Região' }[loc] || '—';
  }
  function soma(ls, chave) {
    const g = new Map();
    for (const l of ls) {
      const k = chave(l);
      if (k == null) continue;
      let s = g.get(k);
      if (!s) g.set(k, s = { k, cods: new Set(), emp: 0, liq: 0, pago: 0, rap: 0 });
      s.cods.add(l[0]); s.emp += l[6]; s.liq += l[7]; s.pago += l[8]; s.rap += l[9];
    }
    return [...g.values()].map(s => Object.assign(s, { n: s.cods.size }));
  }
  const rotAutor = a => a.t === 'parlamentar' ? (a.pid ? lParl(a.pid, a.n) : esc(a.n)) : esc(a.n);
  const tipoAutor = a => a.t === 'parlamentar' ? [a.casa === 'senado' ? 'Senado' : a.casa === 'camara' ? 'Câmara' : '', [a.partido, a.uf].filter(Boolean).join('-')].filter(Boolean).join(' · ') : { bancada: 'Bancada estadual', comissao: 'Comissão', relator: 'Relator-geral', outro: '—' }[a.t];

  async function iniciar() {
    const el = document.getElementById('emendas');
    try { D = await json('emendas/painel.json'); } catch (e) { P.falha(el, e, 'as emendas'); return; }
    const ult = D.anos_detalhe[D.anos_detalhe.length - 1];
    const partidos = [...new Set(D.autores.filter(a => a.pid && a.partido).map(a => a.partido))].sort();
    el.innerHTML = `<form class="filtros" id="f">
        <label class="campo"><span>Ano da emenda</span><select class="sel" name="ano">${D.anos_detalhe.slice().reverse().map(a => `<option value="${a === ult ? '' : a}">${a}</option>`).join('')}<option value="todos">${D.anos_detalhe[0]} a ${ult}</option></select></label>
        <label class="campo"><span>Tipo</span><select class="sel" name="tipo"><option value="">Todos</option><option value="ind">Individuais (as duas)</option>${D.tipos.map(t => `<option value="${t[0]}">${esc(t[1])}</option>`).join('')}</select></label>
        <label class="campo"><span>Casa do autor</span><select class="sel" name="casa"><option value="">Todas</option><option value="camara">Câmara</option><option value="senado">Senado</option></select></label>
        <label class="campo"><span>Partido atual do autor</span><select class="sel" name="partido"><option value="">Todos</option>${partidos.map(p => `<option>${esc(p)}</option>`).join('')}</select></label>
        <label class="campo"><span>Estado do destino</span><select class="sel" name="uf"><option value="">Todos</option>${Object.entries(UFS).map(([s, n]) => `<option value="${s}">${n}</option>`).join('')}<option value="-">Nacional, região ou exterior</option></select></label>
        <label class="campo"><span>Área</span><select class="sel" name="area"><option value="">Todas</option>${D.funcoes.map((f, i) => `<option value="${i}">${esc(f)}</option>`).join('')}</select></label>
        <label class="campo" style="flex:1 1 220px"><span>Autor ou código</span><input class="inp" name="q" type="search" placeholder="Nome do autor ou código da emenda"></label>
        <input type="hidden" name="autor"><input type="hidden" name="aba"><button class="lnk" type="button" id="limpa">Limpar filtros</button>
      </form>
      <p class="nota" id="autorSel" hidden></p>
      <div id="cif"></div>${fonte(D.fonte, `arquivo do Portal de ${dataHora(D.arquivo_modificado_em)}`)}
      <section class="bloco" id="corte"><div class="bloco__top"><h2 id="tituloCorte"></h2></div><p class="bloco__sub" id="subCorte"></p><div id="fig"></div><div id="t"></div></section>
      <section class="bloco"><div class="bloco__top"><h2>Empenhado por ano e tipo</h2><span class="contagem">${D.anos[0]} a ${ult}, em reais de cada ano</span></div>
        <div class="grafico" id="gSerie" role="img" aria-label="Valor empenhado das emendas por ano e tipo"></div><div id="tSerie"></div>${fonte(D.fonte)}</section>
      <section class="bloco"><p class="nota"><b>Empenho</b> é a reserva do dinheiro para a despesa: o primeiro passo da execução. Depois vêm a <b>liquidação</b> (a entrega conferida) e o <b>pagamento</b>. “Restos a pagar pagos”: o que foi pago em anos seguintes. Valores em reais correntes, sem correção pela inflação. Partido: o atual de cada parlamentar, não o da época da emenda. Detalhe por emenda de ${D.desde} em diante; antes disso, só os totais do gráfico. Nada aqui é comparado com os votos dados em Plenário. <a href="/sobre#emendas">Método</a></p></section>`;
    const form = document.getElementById('f');
    Object.keys(PADRAO).forEach(k => { form.elements[k].value = P.param(k, PADRAO[k]); });
    if (form.elements.ano.selectedIndex < 0) form.elements.ano.value = '';
    let grafSerie, tabSerie;
    serie();
    const doAno = (a, k) => D.serie.filter(s => s[0] === a).reduce((t, s) => t + s[k], 0), bi = v => num(Math.round(v / 1e9)), cols = D.anos.filter(a => a >= 2019);
    document.getElementById('cabColunas').innerHTML = P.colunasAno(cols.map(a => [a, doAno(a, 4), bi(doAno(a, 4)), Math.min(doAno(a, 4), doAno(a, 6) + doAno(a, 7))]), `Emendas empenhadas por ano, em bilhões de reais: ${cols.map(a => `${a}, ${bi(doAno(a, 4))}`).join('; ')}`)
      + '<figcaption>Empenhado por ano, em bilhões de reais. A parte escura já foi paga.</figcaption>';
    const desenha = async () => {
      const f = Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()]));
      const aba = f.aba || 'autores';
      const anos = f.ano === 'todos' ? D.anos_detalhe : [f.ano ? +f.ano : ult];
      let linhas;
      try { linhas = (await Promise.all(anos.map(carregaAno))).flatMap(x => x.linhas); } catch (e) { P.falha(document.getElementById('t'), e, 'as emendas do ano'); return; }
      const q = P.semAcento(f.q).trim(), cod = /^\d{8,12}$/.test(f.q) ? f.q : null;
      const ok = l => {
        const a = D.autores[l[2]] || {}, tid = (D.tipos[l[1]] || [])[0];
        return (!f.tipo || (f.tipo === 'ind' ? (tid === 'individual' || tid === 'especial') : tid === f.tipo))
          && (!f.casa || a.casa === f.casa) && (!f.partido || (a.pid && a.partido === f.partido))
          && (!f.uf || (f.uf === '-' ? !l[3] : l[3] === f.uf)) && (!f.area || l[5] === +f.area)
          && (!f.autor || a.id === f.autor)
          && (!f.q || (cod ? String(l[0]).startsWith(cod) : P.semAcento((a.n || '') + ' ' + (a.ex || '')).includes(q)));
      };
      const ls = linhas.filter(ok);
      const okNovos = l => ok(l.slice(0, 5).concat([+f.area || -1], l.slice(6)));
      const sel = f.autor && D.autores.find(a => a.id === f.autor);
      const as = document.getElementById('autorSel');
      as.hidden = !sel;
      if (sel) as.innerHTML = `Só as emendas de <b>${rotAutor(sel)}</b>${sel.ex ? ` (inclui as herdadas de ${esc(sel.ex)})` : ''}. <button class="lnk" type="button" id="tiraAutor">Ver todos os autores</button>`;
      const t = soma(ls, () => 1)[0] || { n: 0, emp: 0, liq: 0, pago: 0, rap: 0 };
      const rotAno = f.ano === 'todos' ? `${D.anos_detalhe[0]} a ${ult}` : String(anos[0]);
      document.getElementById('cif').innerHTML = P.numeros([[R(t.emp), `empenhado nas emendas de ${rotAno}`], [R(t.liq), 'liquidado'], [R(t.pago), 'pago no ano'],
        [R(t.rap), 'restos a pagar pagos depois'], [num(t.n), t.n === 1 ? 'emenda' : 'emendas']]);
      const filtroLink = (k, v) => { const p = new URLSearchParams(location.search); p.set(k, v); p.set('aba', 'emendas'); return '?' + p.toString(); };
      let linhasT, colunas, titulo, sub = '', nome = 'emendas_' + rotAno.replace(/ /g, '_'), ordenar = 'emp';
      const nLink = (k, v) => ({ id: 'n', rot: 'Emendas', cls: 'n', ordem: 'desc', html: x => `<a href="${filtroLink(k, typeof v === 'function' ? v(x) : x.k)}">${num(x.n)}</a>`, csv: x => x.n });
      if (aba === 'autores') {
        titulo = 'Por autor';
        sub = 'Parlamentares, bancadas estaduais e comissões. O número de emendas leva à lista delas. Na barra, a parte escura já foi paga.';
        linhasT = soma(ls, l => l[2]).map(s => Object.assign(s, { a: D.autores[s.k] }));
        colunas = [{ id: 'nome', rot: 'Autor', v: x => x.a.n, html: x => rotAutor(x.a) + (x.a.ex ? `<br><small>herdou emendas de ${esc(x.a.ex)}</small>` : '') },
          { id: 'tipo', rot: 'Casa, partido e UF', v: x => tipoAutor(x.a) }, nLink('autor', x => x.a.id)].concat(VALORES(linhasT));
        nome = 'emendas_por_autor_' + rotAno.replace(/ /g, '_');
      } else if (aba === 'partidos') {
        titulo = 'Por partido';
        sub = 'Só emendas individuais de parlamentares, pelo partido atual de cada um. Bancadas e comissões ficam fora. Na barra, a parte escura já foi paga.';
        const pls = ls.filter(l => D.autores[l[2]].pid && D.autores[l[2]].partido);
        linhasT = soma(pls, l => D.autores[l[2]].partido).map(s => Object.assign(s, { na: new Set(pls.filter(l => D.autores[l[2]].partido === s.k).map(l => l[2])).size }));
        colunas = [{ id: 'k', rot: 'Partido', html: x => lPart(x.k) }, { id: 'na', rot: 'Autores', cls: 'n', ordem: 'desc' }, nLink('partido')].concat(VALORES(linhasT));
        nome = 'emendas_por_partido_' + rotAno.replace(/ /g, '_');
      } else if (aba === 'estados') {
        titulo = 'Por estado do destino';
        sub = 'Estado onde a emenda vai ser gasta, segundo o orçamento. Emendas nacionais, para uma região ou para o exterior ficam numa linha só. Na barra, a parte escura já foi paga.';
        linhasT = soma(ls, l => l[3] || '-');
        colunas = [{ id: 'k', rot: 'Estado', v: x => x.k === '-' ? 'Nacional, região ou exterior' : UFS[x.k] || x.k, html: x => x.k === '-' ? 'Nacional, região ou exterior' : `<span class="com-band">${P.bandeira(x.k, 'band--fio')}${P.lEst(x.k, UFS[x.k])}</span>` }, nLink('uf')].concat(VALORES(linhasT));
        nome = 'emendas_por_estado_' + rotAno.replace(/ /g, '_');
      } else if (aba === 'areas') {
        titulo = 'Por área';
        sub = 'Função do orçamento a que a emenda se destina (saúde, urbanismo, agricultura...). Na barra, a parte escura já foi paga.';
        linhasT = soma(ls, l => l[5]);
        colunas = [{ id: 'k', rot: 'Área', v: x => D.funcoes[x.k] }, nLink('area', x => String(x.k))].concat(VALORES(linhasT));
        nome = 'emendas_por_area_' + rotAno.replace(/ /g, '_');
      } else if (aba === 'emendas') {
        titulo = 'Emendas';
        sub = 'Uma linha por emenda, ação e destino, como no Portal. O código leva à página oficial da emenda.';
        linhasT = ls.map(l => ({ c: l[0], ti: l[1], a: D.autores[l[2]], dest: destino(l[4], l[3]), area: D.funcoes[l[5]], emp: l[6], liq: l[7], pago: l[8], rap: l[9] }));
        colunas = [{ id: 'c', rot: 'Código', cls: 'nw', html: x => `<a href="${portal(x.c, (D.tipos[x.ti] || [])[0])}" rel="noopener" target="_blank">${x.c}</a>` },
          { id: 'autor', rot: 'Autor', v: x => x.a.n, html: x => rotAutor(x.a) }, { id: 'tipo', rot: 'Tipo', v: x => (D.tipos[x.ti] || [, '—'])[1] },
          { id: 'dest', rot: 'Destino' }, { id: 'area', rot: 'Área' }].concat(VALORES());
        nome = 'emendas_lista_' + rotAno.replace(/ /g, '_');
      }
      document.getElementById('tituloCorte').textContent = aba === 'novos' ? 'Empenhos e pagamentos novos' : aba === 'municipios' ? 'Por município' : titulo;
      document.getElementById('subCorte').textContent = sub;
      figura(aba, linhasT, f, rotAno);
      if (aba === 'novos') { return novos(f, f.area ? okNovos : ok); }
      if (aba === 'municipios') { return municipios(ok, anos, rotAno); }
      const op = { linhas: linhasT, colunas, nomeCsv: nome, ordenar, dir: 'desc', limite: aba === 'estados' ? 28 : 20, passo: 100,
        contagem: n => `${num(n)} ${aba === 'emendas' ? (n === 1 ? 'linha' : 'linhas') : (n === 1 ? 'item' : 'itens')}` };
      P.tabela('#t', op);
      const ta = document.getElementById('tiraAutor');
      if (ta) ta.onclick = () => { form.elements.autor.value = ''; form.onchange(); };
    };
    // mapa do país (por estado) ou de um estado (por município), por habitante, ao lado das barras com os maiores valores
    let desenhados = null;
    async function mapaEBarras(ls, uf, rotAno) {
      const alvo = document.getElementById('fig'), vez = desenhados = {};
      let areas, M;
      const porId = new Map(ls.map(x => [x.k || x.id, x]));
      try {
        if (uf) {
          M = await json(`mapa/${uf}.json`);
          areas = M.m.map(x => ({ id: x[0], d: x[1], nome: x[2], pop: x[3], href: '/municipio?id=' + x[0] }));
        } else {
          const [br, mun] = await Promise.all([json('mapa/BR.json'), json('municipios.json')]), c = mun.campos_estados, pop = Object.fromEntries(mun.estados.map(l => [l[c.indexOf('uf')], l[c.indexOf('pop')]]));
          M = br; areas = br.uf.map(([s, d]) => ({ id: s, d, nome: UFS[s], pop: pop[s], href: '/estado?uf=' + s }));
        }
      } catch (e) { alvo.innerHTML = ''; return; }
      if (vez !== desenhados) return;
      const vs = areas.map(a => { const x = porId.get(a.id); return x && a.pop ? x.emp / a.pop : 0; });
      const F0 = v => 'R$ ' + num(Math.round(v)), q = P.quintos(vs, F0);
      const maiores = ls.filter(x => uf || x.k !== '-').sort((a, b) => b.emp - a.emp).slice(0, 10);
      if (!maiores.length) { alvo.innerHTML = ''; return; }
      alvo.innerHTML = `<div class="colunas colunas--fig"><div><h3>Por habitante</h3><div id="figMapa"></div><div class="escala-cx escala-cx--claro"><p>Emendas de ${rotAno} empenhadas por habitante, em reais. Cada tom tem um quinto ${uf ? 'das cidades' : 'dos estados'}${vs.some(v => !(v > 0)) ? '; em cinza, sem registro' : ''}.${M.ampliada ? ' Fernando de Noronha aparece ampliada e fora de escala.' : ''}</p>${q.escala}</div></div>
        <div><h3>${uf ? 'As dez cidades com mais empenho' : 'Os dez estados com mais empenho'}</h3>${P.barras(maiores.map(x => [uf ? lMun(x.id, x.nome) : P.lEst(x.k, UFS[x.k]), x.emp, R(x.emp)]))}</div></div>`;
      P.mapa(document.getElementById('figMapa'), M.w, M.h, areas.map((a, i) => { const x = porId.get(a.id); return [a.id, a.d, areas.length > 4 ? q.tom(vs[i]) : 't5', a.href, a.nome, x ? `${R(x.emp)} empenhados<br>${F0(vs[i])} por habitante` : 'sem registro']; }), uf ? `Mapa ${P.deUf(uf)}: cada município abre a sua página` : 'Mapa do Brasil: cada estado abre a sua página', 'mapa--claro');
    }
    function figura(aba, linhasT, f, rotAno) {
      if (aba === 'estados' && !f.uf) { mapaEBarras(linhasT, '', rotAno); return; }
      desenhados = null;
      document.getElementById('fig').innerHTML = '';
    }
    // por município de aplicação: vem das notas de empenho, não do arquivo de emendas, que só traz o município em parte das linhas
    let nomesMun = null;
    const munAno = {};
    async function municipios(ok, anos, rotAno) {
      const alvo = document.getElementById('t'), vez = municipios.vez = (municipios.vez || 0) + 1;
      document.getElementById('subCorte').textContent = 'Município onde o dinheiro é aplicado, segundo as notas de empenho. O que a fonte não liga a um município fica numa linha à parte, sem rateio. Na barra, a parte escura já foi paga.' + (UFS[form.elements.uf.value] ? '' : ' Escolha um estado no filtro para ver o mapa das cidades.');
      let ds;
      try {
        ds = await Promise.all(anos.map(a => munAno[a] || (munAno[a] = json(`emendas/mun-${a}.json`))));
        nomesMun = nomesMun || new Map((await json('busca_municipios.json')).itens.map(x => [x[0], x]));
      } catch (e) { P.falha(alvo, e, 'as emendas por município'); return; }
      if (vez !== municipios.vez) return;   // o filtro mudou enquanto carregava
      const g = new Map();
      for (const l of ds.flatMap(d => d.linhas)) {
        if (!ok([l[5], l[2], l[1], l[4], '', l[3]])) continue;
        const k = l[0] || '-';
        let x = g.get(k);
        if (!x) g.set(k, x = { k, autores: new Set(), emp: 0, pago: 0 });
        x.autores.add(l[1]); x.emp += l[6]; x.pago += l[7];
      }
      const sem = g.get('-') || { emp: 0, pago: 0 };
      g.delete('-');
      const ls = [...g.values()].map(x => { const m = nomesMun.get(x.k) || [x.k, 'Município ' + x.k, '']; return { id: x.k, nome: m[1], uf: m[2], na: x.autores.size, emp: x.emp, pago: x.pago }; });
      const com = ls.reduce((t, x) => [t[0] + x.emp, t[1] + x.pago], [0, 0]);
      alvo.innerHTML = `<div class="cifras" style="margin-bottom:12px"><div class="cifra"><span class="cifra__n">${R(com[0])}</span><span class="cifra__r">empenhado com município identificado</span></div>
        <div class="cifra"><span class="cifra__n">${R(sem.emp)}</span><span class="cifra__r">empenhado sem município identificado</span></div></div><div id="tMun"></div>
        <p class="nota">Soma das notas de empenho das emendas de ${rotAno}, emitidas até ${data(ds[ds.length - 1].ate)}, sem descontar as anuladas: por isso o total fica um pouco acima do empenhado mostrado no alto da página. “Pago” é o que foi pago dessas notas, no ano e depois. <a href="/sobre#municipios">Método</a></p>${fonte(ds[ds.length - 1].fonte)}`;
      if (UFS[form.elements.uf.value]) mapaEBarras(ls, form.elements.uf.value, rotAno);
      P.tabela('#tMun', { linhas: ls, nomeCsv: 'emendas_por_municipio_' + rotAno.replace(/ /g, '_'), ordenar: 'emp', dir: 'desc', limite: 20, passo: 200, vazio: 'Nenhum município com estes filtros.',
        contagem: n => `${num(n)} ${n === 1 ? 'município' : 'municípios'}`,
        colunas: [{ id: 'nome', rot: 'Município', html: x => `${lMun(x.id, x.nome)} <small>${x.uf}</small>` }, { id: 'na', rot: 'Autores', cls: 'n', ordem: 'desc' }, comBarra(ls, x => x.pago), val('Pago', 'pago')],
        csvColunas: [{ id: 'id', rot: 'Código IBGE' }, { id: 'nome', rot: 'Município' }, { id: 'uf', rot: 'UF' }, { id: 'na', rot: 'Autores' }, val('Empenhado (R$)', 'emp'), val('Pago (R$)', 'pago')] });
    }
    // empenhos e pagamentos novos: o que mudou de um arquivo diário do Portal para o seguinte
    async function novos(f, ok) {
      const alvo = document.getElementById('t');
      let n;
      try { n = await json('emendas/novos.json'); } catch (e) { P.falha(alvo, e, 'os empenhos novos'); return; }
      document.getElementById('subCorte').textContent = `Diferença entre um arquivo diário do Portal e o anterior, nos últimos ${n.dias} dias, emenda por emenda. Vale qualquer ano de emenda e qualquer área; os outros filtros valem.`;
      if (!n.arquivos.length) { alvo.innerHTML = '<p class="vazio">Ainda não há dois arquivos do Portal para comparar. A primeira comparação aparece depois da próxima atualização do arquivo, que o Portal publica uma vez por dia.</p>'; return; }
      const its = n.itens.filter(x => ok([x[1], x[3], x[4] == null ? -1 : x[4], x[7], x[6], -1, 0, 0, 0, 0]))
        .map(x => ({ data: x[0], c: x[1], ano: x[2], ti: x[3], a: x[4] != null ? D.autores[x[4]] : { n: x[5] || '—', t: 'outro' }, dest: destino(x[6], x[7]), demp: x[8], dpago: x[9], nova: x[10] }));
      P.tabela(alvo, {
        linhas: its, nomeCsv: 'emendas_empenhos_novos', ordenar: 'data', dir: 'desc', limite: 50, passo: 100,
        vazio: 'Nenhuma mudança com estes filtros.',
        colunas: [{ id: 'data', rot: 'Arquivo do Portal', cls: 'nw', html: x => data(x.data), ordem: 'desc' },
          { id: 'c', rot: 'Emenda', cls: 'nw', html: x => `<a href="${portal(x.c, (D.tipos[x.ti] || [])[0])}" rel="noopener" target="_blank">${x.c}</a>${x.nova ? '<br><small>nova no arquivo</small>' : ''}` },
          { id: 'autor', rot: 'Autor', v: x => x.a.n, html: x => rotAutor(x.a) }, { id: 'dest', rot: 'Destino' },
          val('Empenho novo', 'demp'), val('Pagamento novo', 'dpago')],
      });
    }
    function serie() {
      const anos = D.anos, tids = D.tipos.map(t => t[0]);
      const f = form.elements.tipo.value;
      const usa = tids.map((t, i) => i).filter(i => !f || (f === 'ind' ? i < 2 : tids[i] === f));
      const v = (a, i, k) => D.serie.filter(s => s[0] === a && s[1] === i).reduce((t, s) => t + s[k], 0);
      const cores = P.tons('area').concat([P.cor('line')]);
      const opcao = {
        grid: { left: 64, right: 12, top: 34, bottom: 24 },
        legend: { top: 0, left: 0, itemWidth: 12, itemHeight: 10, textStyle: { fontSize: 12 } },
        tooltip: { trigger: 'axis', valueFormatter: x => R(x) },
        xAxis: { type: 'category', data: anos.map(String), axisTick: { show: false } },
        yAxis: { type: 'value', axisLabel: { formatter: x => R(x).replace('R$ ', ''), fontSize: 11, color: P.cor('sec') }, splitLine: { lineStyle: { color: P.cor('track') } } },
        series: usa.map(i => ({ name: D.tipos[i][1], type: 'bar', stack: 'e', barMaxWidth: 30, itemStyle: { color: cores[i] }, data: anos.map(a => v(a, i, 4) || null) })),
      };
      if (grafSerie) grafSerie.then(g => g && P.desenhar(g, opcao)); else grafSerie = P.grafico(document.getElementById('gSerie'), opcao);
      const linhas = anos.flatMap(a => usa.map(i => ({ ano: a, tipo: D.tipos[i][1], n: D.serie.filter(s => s[0] === a && s[1] === i).reduce((t, s) => t + s[3], 0), emp: v(a, i, 4), liq: v(a, i, 5), pago: v(a, i, 6), rap: v(a, i, 7) })).filter(x => x.emp || x.pago || x.rap));
      if (tabSerie) return tabSerie.redesenhar(linhas);
      tabSerie = P.tabela('#tSerie', { linhas, nomeCsv: 'emendas_serie_anual', ordenar: 'ano', dir: 'desc', limite: 10, passo: 100,
        colunas: [{ id: 'ano', rot: 'Ano', ordem: 'desc' }, { id: 'tipo', rot: 'Tipo' }, { id: 'n', rot: 'Emendas', cls: 'n', ordem: 'desc' }].concat(VALORES()) });
    }
    form.oninput = form.onchange = () => { P.params(Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()]))); desenha(); };
    form.onsubmit = ev => ev.preventDefault();
    form.elements.tipo.addEventListener('change', serie);
    P.aoTrocarAba(aba => { form.elements.aba.value = aba; form.onchange(); });
    document.getElementById('limpa').onclick = () => { Object.keys(PADRAO).forEach(k => { if (k !== 'aba') form.elements[k].value = ''; }); form.onchange(); };
    desenha();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
