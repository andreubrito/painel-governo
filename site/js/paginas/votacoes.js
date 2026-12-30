/* Votações nominais e voto com o governo: a lista com filtros, a tabela por tema (?aba=temas) e a página de cada votação (?id=).
   Quem precisa de quantos votos (308 numa emenda à Constituição, por exemplo) vem do recorte: recortes/leitura.py. */
(function () {
  'use strict';
  const { esc, json, num, pct, data, lParl, lPart, lProp, lVot, VOTOS, fonte } = P;
  const { fx, q, n, pc, plural, part, tq, marcas, placar, semPlacar, orientou, COR_CASA } = Q;
  const PADRAO = { casa: '', ano: '', tema: '', tipo: '', ori: '', res: '', q: '' };
  const CASAS = [['camara', 'Câmara'], ['senado', 'Senado']], NOME = Object.fromEntries(CASAS);
  const comGov = v => v.og === 'S' || v.og === 'N';
  // votação apertada: o resultado seria outro se até 20 deputados, ou 3 senadores, tivessem trocado de lado. Quando a votação exige um mínimo
  // de votos Sim (308 numa emenda à Constituição), vale a distância até ele; nas outras, a diferença entre Sim e Não
  const POUCOS = { camara: 20, senado: 3 };
  const apertada = v => !v.sec && v.s + v.n > 0 && (v.min ? Math.abs(v.s - v.min) <= POUCOS[v.casa] : Math.abs(v.s - v.n) <= 2 * POUCOS[v.casa]);

  // ---------- lista ----------
  // uma linha por partido, um ponto por Casa: quanto dos votos seguiu a orientação do Governo
  function porPartido(l, casas) {
    const soma = {};
    l.filter(x => x.pp).forEach(x => Object.entries(x.pp).forEach(([s, [a, t]]) => { const c = (soma[s] || (soma[s] = {}))[x.casa] || (soma[s][x.casa] = [0, 0]); c[0] += a; c[1] += t; }));
    const MIN = { camara: 50, senado: 10 };
    const taxa = (s, c) => soma[s][c] && soma[s][c][1] >= MIN[c] ? 100 * soma[s][c][0] / soma[s][c][1] : null;
    const ls = Object.keys(soma).map(s => [s, ...casas.map(([c]) => taxa(s, c))]).filter(x => x.slice(1).some(v => v != null))
      .sort((a, b) => (b[1] ?? b[2]) - (a[1] ?? a[2]) || a[0].localeCompare(b[0]));
    if (!ls.length) return '<p class="vazio">Sem votações com orientação do Governo com estes filtros.</p>';
    // no celular, primeiro os dez partidos com mais votos, na mesma ordem; o botão traz os outros
    const votos = s => casas.reduce((t, [c]) => t + (soma[s][c] ? soma[s][c][1] : 0), 0), maiores = ls.map(x => x[0]).sort((a, b) => votos(b) - votos(a));
    const linhas = k => { const quais = new Set(maiores.slice(0, k)); return ls.filter(x => quais.has(x[0])); };
    return Q.abre(ls.length, P.celular() ? 10 : ls.length, k => `<div class="dp" style="--k:${casas.length}"><div class="dp__c"><span>Partido</span><span class="dp__e"><i>0%</i><i>50%</i><i>100%</i></span>${casas.map(([, nome]) => `<span>${nome}</span>`).join('')}</div>${linhas(k).map(([s, ...ts]) => {
      const vs = ts.filter(v => v != null);
      return `<div><span>${lPart(s)}</span><span class="dp__t">${vs.length > 1 ? `<b style="left:${Math.min(...vs)}%;width:${Math.abs(vs[0] - vs[1])}%"></b>` : ''}${ts.map((v, i) => v == null ? '' : `<i class="${COR_CASA[casas[i][0]]}" style="left:${v.toFixed(1)}%" data-d="${esc(`<b>${esc(part(s))}</b><br>${casas[i][1]}: ${pc(v)} de ${n(soma[s][casas[i][0]][1])} votos`)}"></i>`).join('')}</span>${ts.map(v => `<span>${v == null ? '<span class="nada">–</span>' : pc(v, 0)}</span>`).join('')}</div>`;
    }).join('')}</div>`, { rotulo: `Mostrar os ${ls.length} partidos` }) + `<p class="sub" style="margin-top:12px">Partidos com pelo menos ${casas.map(([c, nome]) => `${MIN[c]} votos ${c === 'camara' ? 'na' : 'no'} ${nome}`).join(' ou ')} nas votações filtradas. Vale o partido de cada um no dia da votação.</p>`;
  }
  function resultados(l, casas, tipos, grupos) {
    const blocos = casas.map(([c, nome]) => {
      const com = l.filter(x => x.casa === c && comGov(x)), res = com.filter(x => x.gv != null), ig = res.filter(x => x.gv).length;
      if (!com.length) return `<h3 class="tit3">${nome}</h3><p class="sub">Nenhuma votação com orientação do Governo com estes filtros.</p>`;
      const ult = com.slice(0, 40).reverse();
      return `<h3 class="tit3">${nome}: ${n(ig)} de ${n(res.length)}, ou ${pc(100 * ig / res.length, 0)}</h3>${marcas(ult.map(x => [x.id, x.data, x.rot, x.tp, x.res, x.og, x.gv, x.s, x.n]), c, tipos, `${nome}: em ${ig} de ${res.length} votações o resultado foi igual à orientação do Governo. As marcas são as últimas ${ult.length}`)}<div class="eixo"><span>${data(ult[0].data)}</span>${ult.length < com.length ? `<span>as ${ult.length} mais recentes</span>` : ''}<span>${data(ult[ult.length - 1].data)}</span></div>`;
    }).join('');
    const anos = [...new Set(l.filter(comGov).map(x => x.data.slice(0, 4)))].sort().reverse();
    const cel = (a, c) => { const r = l.filter(x => x.casa === c && comGov(x) && x.gv != null && x.data.startsWith(a)), ig = r.filter(x => x.gv).length; return r.length ? `${pc(100 * ig / r.length, 0)}<span class="sub">${n(ig)} de ${n(r.length)}</span>` : '<span class="nada">–</span>'; };
    // o mesmo resultado, por tipo de votação: texto, partes do texto, urgência e requerimentos
    const porTipo = grupos.map(([k, nome, ts]) => [nome, ...casas.map(([c]) => { const r = l.filter(x => x.casa === c && comGov(x) && x.gv != null && ts.includes(x.tp)), ig = r.filter(x => x.gv).length; return [r.length, ig]; })]).filter(x => x.slice(1).some(([t]) => t));
    const cel2 = ([t, ig]) => t ? `${pc(100 * ig / t, 0)}<span class="sub">${n(ig)} de ${n(t)}</span>` : '<span class="nada">–</span>';
    // no celular, as duas tabelas ficam recolhidas, cada uma com o seu título
    const cab = p => [[p], ...casas.map(([, nome]) => [nome, 1])], quadro = (k, tit, tab) => `<div class="abaixo">${Q.subrec(k, `<h3 class="tit3 so-cel">${tit}</h3>`, tab)}</div>`;
    return blocos + (anos.length > 1 ? quadro('ano', 'Ano a ano', tq(cab('Ano'), anos.map(a => [a, ...casas.map(([c]) => cel(a, c))]))) : '')
      + (porTipo.length > 1 ? quadro('tipo', 'Pelo que foi a voto', tq(cab('O que foi a voto'), porTipo.map(([nome, ...xs]) => [esc(nome), ...xs.map(cel2)]))) : '');
  }

  async function lista() {
    const el = document.getElementById('vista');
    let d, trata;
    try {
      const [l, pps, res] = await Promise.all([json('votacoes.json'), json('votacoes_partidos.json'), P.resumosDe('votacoes')]);
      d = { ...l, votacoes: l.votacoes.map(x => ({ ...x, pp: pps[x.id], resumo: res[x.prop], busca: P.semAcento(`${x.rot} ${x.reg || ''} ${x.ap || ''} ${x.tt || ''} ${x.desc} ${x.ementa} ${res[x.prop] || ''}`) })) };
      trata = x => P.doQueTrata(res, x.prop, x.ementa);
    } catch (e) { P.falha(el, e, 'as votações'); return; }
    // o que o Plenário decidiu sobre o projeto naquela passagem: a frase é a mesma da Pauta e de O que se votou
    const fim = x => (d.passagens || [])[x.g], desf = x => Q.desfecho(x, fim(x));
    const anos = [...new Set(d.votacoes.map(v => (v.data || '').slice(0, 4)))].filter(Boolean).sort().reverse();
    const doGrupo = Object.fromEntries(d.grupos.map(([k, , ts]) => [k, new Set(ts)])), nomeTema = Object.fromEntries(d.temas);
    el.innerHTML = `<form class="filtros" id="fVot">
        <label class="campo campo--fixo"><span>Casa</span><select class="sel" name="casa"><option value="">Câmara e Senado</option><option value="camara">Câmara</option><option value="senado">Senado</option></select></label>
        <label class="campo campo--fixo"><span>Ano</span><select class="sel" name="ano"><option value="">Todos</option>${anos.map(a => `<option>${a}</option>`).join('')}</select></label>
        <label class="campo"><span>Tema</span><select class="sel" name="tema">${Q.opTemas(d.temas, 1)}</select></label>
        <label class="campo"><span>O que foi a voto</span><select class="sel" name="tipo"><option value="">Tudo</option>${d.grupos.map(([k, nome]) => `<option value="${k}">${esc(nome)}</option>`).join('')}</select></label>
        <label class="campo"><span>Orientação do Governo</span><select class="sel" name="ori"><option value="">Todas</option><option value="com">Orientou Sim ou Não</option><option value="S">Orientou Sim</option><option value="N">Orientou Não</option><option value="sem">Sem orientação ou liberou</option></select></label>
        <label class="campo"><span>Resultado</span><select class="sel" name="res"><option value="">Todos</option><option>Aprovado</option><option>Rejeitado</option><option>Texto mantido</option><option>Texto suprimido</option><option value="contra">Diferente do que o Governo orientou</option><option value="apertada">Apertado, por até 20 votos (3 no Senado)</option></select></label>
        <label class="campo campo--larga"><span>Texto</span><input class="inp" name="q" type="search" placeholder="Proposição ou palavra"></label>
        <button class="lnk" type="button" id="limpa">Limpar filtros</button>
      </form>
      <div class="fch"><div id="painelVot"></div>${P.comoCalcula(esc(d.definicao), 'governo')}${fonte(d.fonte)}</div>
      <section class="bloco"><div class="bloco__top"><h2>Votações</h2></div><div id="tVot"></div>${fonte(d.fonte)}</section>`;
    const form = document.getElementById('fVot');
    Object.keys(PADRAO).forEach(k => { form.elements[k].value = P.param(k, PADRAO[k]); });
    const conta = P.filtros(form);
    const filtra = () => {
      const f = Object.fromEntries(Object.keys(PADRAO).map(k => [k, P.param(k, PADRAO[k])])), t = P.semAcento(f.q);
      return d.votacoes.filter(x => (!f.casa || x.casa === f.casa) && (!f.ano || (x.data || '').startsWith(f.ano)) && (!f.tipo || (doGrupo[f.tipo] || new Set()).has(x.tp))
        && (!f.ori || (f.ori === 'com' ? comGov(x) : f.ori === 'sem' ? !comGov(x) : x.og === f.ori))
        && Q.noTema(x, f.tema)
        && (!f.res || (f.res === 'contra' ? x.gv === false : f.res === 'apertada' ? apertada(x) : x.res === f.res)) && (!t || x.busca.includes(t)));
    };
    let tab, op;
    const desenha = () => {
      const l = filtra(), casas = CASAS.filter(([c]) => !P.param('casa') || P.param('casa') === c);
      document.querySelector('#vista > .bloco').hidden = !l.length;
      const projetos = Q.porProjeto(l);
      Q.achados(form, 'tVot', projetos, Object.keys(PADRAO).some(k => P.param(k)), x => ['', Q.projeto(lVot(x.id, x.rot), x.ap), `${NOME[x.casa]}, ${data(x.data)}. ${esc(desf(x)[0])}, ${n(x.s)} a ${n(x.n)}`], `Ir para a lista de ${plural(l.length, 'votação', 'votações')}`);
      document.getElementById('painelVot').innerHTML = !l.length ? Q.nada('Nenhuma votação com estes filtros.') : fx(
        q('p', 'Resultado igual à orientação do Governo', 'Uma marca por votação: para cima, saiu o que o Governo orientou; para baixo, o contrário', resultados(l, casas, d.tipos, d.grupos)),
        q('g', 'Voto com o governo, por partido', 'De todos os votos do partido, quantos seguiram a orientação', porPartido(l, casas)));
      P.recolhe(document.getElementById('painelVot'));
      const colunas = [
        { id: 'data', rot: 'Data', cls: 'nw', ordem: 'desc', v: x => x.data + ' ' + (x.hora || ''), html: x => `${data(x.data)}<span class="sub">${NOME[x.casa]}${x.hora ? ', ' + esc(x.hora) : ''}</span>`, filha: x => `${P.dataCurta(x.data)}${x.hora ? ', ' + esc(x.hora) : ''}` },
        { id: 'rot', rot: 'Votação', cls: 'larga', html: x => Q.projeto(lVot(x.id, x.rot), x.ap, trata(x)), filha: x => lVot(x.id, x.tt || semPlacar(x.desc)) },
        { id: 'tp', rot: 'O que foi a voto', v: x => d.tipos[x.tp], html: (x, abre) => `${esc(d.tipos[x.tp])}${abre}` },
        { id: 'res', rot: 'Resultado', v: x => desf(x)[0], html: x => (([r, no]) => `${esc(r)}${no ? `<span class="sub">${esc(no)}</span>` : ''}`)(desf(x)), filha: x => esc(Q.resultado(x)) },
        { id: 's', rot: 'Placar', cls: 'n col-barra', ordem: 'desc', html: x => `${n(x.s)} a ${n(x.n)}${placar(x.s, x.n, x.casa)}`, csv: x => x.s },
        { id: 'og', rot: 'Governo orientou', v: x => x.sec ? 'Votação secreta' : (VOTOS[x.og] || 'Não orientou'), html: x => `${x.sec || !VOTOS[x.og] ? `<span class="nada">${x.sec ? 'Votação secreta' : 'Não orientou'}</span>` : VOTOS[x.og]}${x.gv === false ? '<span class="sub diverge">saiu o contrário</span>' : ''}` },
        { id: 'tx', rot: 'Seguiram', cls: 'n', ordem: 'desc', v: x => x.base ? Math.round(1000 * x.al / x.base) / 10 : null, html: x => x.base ? pc(100 * x.al / x.base, 0) : '<span class="nada">–</span>' },
      ];
      // no arquivo, uma linha por votação: a principal de cada projeto e, logo depois, as outras dele
      const csvLinhas = ls => ls.flatMap(x => [x, ...x.mais]);
      const csvColunas = [{ rot: 'Data', v: x => x.data }, { rot: 'Hora', v: x => x.hora }, { rot: 'Casa', v: x => NOME[x.casa] }, { rot: 'Votação', v: x => x.rot }, { rot: 'Nome de uso', v: x => x.ap }, { rot: 'Do que trata', v: x => x.resumo || x.ementa }, { rot: 'Temas', v: x => (x.tm || []).map(t => nomeTema[t]).join('; ') }, { rot: 'O que foi a voto', v: x => d.tipos[x.tp] }, { rot: 'Assunto do trecho ou do requerimento', v: x => x.tt },
        { rot: 'Descrição', v: x => x.desc }, { rot: 'Resultado', v: x => x.res }, { rot: 'Resultado do projeto na Casa', v: x => (fim(x) || [])[1] }, { rot: 'Sim', v: x => x.s }, { rot: 'Não', v: x => x.n }, { rot: 'Outros', v: x => x.o },
        { rot: 'Governo orientou', v: x => x.sec ? 'Secreta' : (VOTOS[x.og] || 'Sem orientação') }, { rot: 'Votos com o governo (%)', v: x => x.base ? Math.round(1000 * x.al / x.base) / 10 : null }];
      const dia = x => x.data.startsWith(anos[0]) ? P.dataCurta(x.data) : data(x.data);
      const celular = (x, abre) => `<ul class="vts">${Q.votoProjeto(x, { tipos: d.tipos, txt: trata(x), quando: `${NOME[x.casa]}, ${dia(x)}`, fim: fim(x), abre })}</ul>`;
      const celularFilha = x => `<ul class="vts">${Q.votoFilha(x, d.tipos, `${dia(x)}${x.hora ? ', ' + esc(x.hora) : ''}`)}</ul>`;
      const contagem = () => `${plural(l.length, 'votação nominal', 'votações nominais')}${projetos.length < l.length ? ', <a href="/sobre#votacoes">juntadas por projeto</a>' : ''}`;
      if (tab) { op.contagem = contagem; tab.redesenhar(projetos); }
      else tab = P.tabela('#tVot', op = { linhas: projetos, colunas, csvColunas, csvLinhas, celular, celularFilha, contagem, filhas: x => x.mais, nomeFilhas: k => plural(k, 'votação', 'votações'), nomeCsv: 'votacoes_nominais', ordenar: 'data', dir: 'desc', limite: 50, passo: 100, noCelular: [12, 50] });
      conta();
    };
    form.oninput = form.onchange = () => { P.params(Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()]))); desenha(); };
    form.onsubmit = ev => ev.preventDefault();
    document.getElementById('limpa').onclick = () => { Object.keys(PADRAO).forEach(k => form.elements[k].value = ''); form.onchange(); };
    desenha();
    // de volta da aba Por tema, com outra Casa ou outro ano no endereço
    relista = () => { Object.keys(PADRAO).forEach(k => { form.elements[k].value = P.param(k, PADRAO[k]); }); desenha(); };
  }
  let relista = null;

  // ---------- por tema: a tabela de temas por partido; a Casa e o ano são os mesmos filtros da lista ----------
  async function porTema() {
    const el = document.getElementById('vistaTemas');
    let D;
    if (!el.firstElementChild) el.innerHTML = '<p class="carregando">Carregando os temas…</p>';
    try { D = await TM.carrega(); } catch (e) { P.falha(el, e, 'os temas'); return; }
    if (!document.getElementById('fTema')) {
      const anos = [...new Set(['camara', 'senado'].flatMap(c => Object.keys(D.casas[c].temas[TM.TODAS] || {})))].sort();
      el.innerHTML = `<form class="filtros" id="fTema"><label class="campo sempre"><span>Casa</span><select class="sel" name="casa" data-fixo>${CASAS.map(([c, nome]) => `<option value="${c}">${nome}</option>`).join('')}</select></label>
        <label class="campo sempre"><span>Período</span><select class="sel" name="ano" data-fixo><option value="">${anos[0]} a ${anos[anos.length - 1]}</option>${anos.slice().reverse().map(a => `<option>${a}</option>`).join('')}</select></label></form><div class="fch" id="corpoTema"></div>`;
      const f = document.getElementById('fTema');
      f.onsubmit = ev => ev.preventDefault();
      f.onchange = () => { P.params({ casa: f.elements.casa.value, ano: f.elements.ano.value }); porTema(); };
    }
    const f = document.getElementById('fTema'), casa = P.param('casa') === 'senado' ? 'senado' : 'camara', ano = P.param('ano', '');
    f.elements.casa.value = casa; f.elements.ano.value = ano;
    TM.aba(document.getElementById('corpoTema'), D, casa, f.elements.ano.value);
  }
  function secao(nome) {
    const temas = nome === 'temas';
    document.querySelectorAll('#segVot [data-aba]').forEach(b => b.setAttribute('aria-pressed', b.dataset.aba === (temas ? 'temas' : 'lista')));
    document.getElementById('vista').hidden = temas; document.getElementById('vistaTemas').hidden = !temas;
    if (temas) porTema(); else if (relista) relista(); else lista();
  }

  // ---------- uma votação ----------
  // barra de um partido: Sim na cor da Casa, Não em cinza, abstenção e ausência em tons claros; a largura segue o tamanho da bancada
  const PARTES = [['S', 's', 'Sim'], ['N', 'n', 'Não'], ['A', 'a', 'Abstenção ou obstrução'], ['X', 'x', 'Não votou']];
  const pilha = (x, mx) => `<span class="pil" style="width:${(100 * x.t / mx).toFixed(1)}%" data-d="${esc(`<b>${esc(part(x.s))}</b><br>${PARTES.filter(([k]) => x[k]).map(([k, , r]) => `${r}: ${x[k]}`).join('<br>')}`)}">${PARTES.map(([k, c]) => x[k] ? `<i class="${c}" style="flex:${x[k]}"></i>` : '').join('')}</span>`;

  async function detalhe(id) {
    const el = document.getElementById('vista');
    let v, idx, res;
    try { [v, idx, res] = await Promise.all([json(`votacao/${id}.json`), json('parlamentares.json'), P.resumosDe('votacoes'), P.glossario()]); } catch (e) { P.falha(el, e, 'esta votação'); return; }
    const pessoas = {}, casa = v.casa, cor = COR_CASA[casa];
    idx.parlamentares.forEach(p => { pessoas[p.id] = p; });
    const votos = v.votos.map(([cod, vt, partido, uf]) => { const pid = `${casa}-${cod}`; return { pid, nome: (pessoas[pid] || {}).nome || pid, partido, uf, voto: vt }; });
    document.title = `${v.rot} · ${P.CFG.nome}`;
    const og = comGov(v);
    let volta = '/congresso/votacoes';
    try { volta = sessionStorage.getItem('painel:votacoes') || volta; } catch (e) { /* sem armazenamento */ }
    const conta = k => votos.filter(x => k.includes(x.voto)).length, sem = votos.length - conta('SNAO');
    const partidos = Object.entries(v.por_partido).map(([s, c]) => ({ s, S: c.S || 0, N: c.N || 0, A: (c.A || 0) + (c.O || 0), X: (c.X || 0) + (c.P || 0), t: Object.values(c).reduce((a, b) => a + b, 0), gp: v.governismo_partidos && v.governismo_partidos[s] }))
      .sort((a, b) => b.t - a.t || a.s.localeCompare(b.s));
    const maior = Math.max(...partidos.map(x => x.t), 1);
    // orientações: as bancadas agrupadas pelo que orientaram
    const grupos = {};
    v.orientacoes.forEach(([b, o]) => { const k = /^sim$/i.test(o) ? 'Sim' : /^n[aã]o$/i.test(o) ? 'Não' : P.frase(o || '') || 'Sem orientação'; (grupos[k] || (grupos[k] = [])).push(b); });
    const ordem = k => ({ Sim: 0, 'Não': 1 }[k] ?? 2);
    const ors = Object.entries(grupos).sort((a, b) => ordem(a[0]) - ordem(b[0]) || b[1].length - a[1].length);
    // quem votou diferente da maioria do próprio partido, entre Sim e Não, nos partidos com pelo menos cinco votos
    const maioria = {};
    partidos.forEach(x => { if (x.S + x.N >= 5 && x.S !== x.N) maioria[x.s] = [x.S > x.N ? 'S' : 'N', Math.max(x.S, x.N), x.S + x.N]; });
    const dif = v.sec ? [] : votos.filter(x => 'SN'.includes(x.voto) && maioria[x.partido] && maioria[x.partido][0] !== x.voto)
      .sort((a, b) => maioria[b.partido][1] / maioria[b.partido][2] - maioria[a.partido][1] / maioria[a.partido][2] || a.partido.localeCompare(b.partido) || a.nome.localeCompare(b.nome, 'pt-BR'));
    const pessoa = x => Q.pes(Q.av(Q.fotoPar(x.pid), x.nome), lParl(x.pid, x.nome), `${esc(part(x.partido))}-${x.uf}`);
    // o que é a proposição, o resultado (a frase do projeto, quando a votação é a do texto) e o caminho para as outras votações dela
    const trata = P.doQueTrata(res, v.prop, v.ementa_prop), [r, noFim] = Q.desfecho(v, v.fim), fem = /^(PEC|MPV|MSF|MSC|REP|SAP|CMC)/.test(v.prop || v.rot);
    const daProp = `d${fem ? 'a' : 'o'} ${esc(v.rot)} ${casa === 'camara' ? 'na Câmara' : 'no Senado'}`, todas = `/congresso/votacoes?casa=${casa}&q=${encodeURIComponent(v.rot)}`;
    const total = v.s + v.n, casaTxt = `três quintos ${casa === 'camara' ? 'dos deputados' : 'dos senadores'}`;
    // o que o sim e o não faziam, por regra (recortes/em_jogo.py), e o que diz o trecho votado, com o texto oficial de onde saiu
    const jg = v.jogo, jogo = !jg ? '' : q('i', 'O que estava em jogo', '', `${jg.titulo ? `<p class="jogo__t">${esc(jg.titulo)}</p>` : ''}<dl class="jogo"><div><dt>Votar sim</dt><dd>${esc(P.maiuscula(jg.sim))}.</dd></div><div><dt>Votar não</dt><dd>${esc(P.maiuscula(jg.nao))}.</dd></div></dl>${jg.texto ? `<p class="sub jogo__x">${esc(jg.texto)}</p>` : ''}${jg.fonte ? `<p class="fonte">Fonte: ${P.versao(jg.fonte)}.</p>` : ''}`);
    const quorum = v.min ? `Precisava de ${n(v.min)} votos Sim, ${/^PEC/.test(v.prop || '') ? casaTxt : 'a maioria absoluta da Casa'}` : '';
    el.className = 'fch';
    el.innerHTML = `<div class="cabf"><div class="trilha"><a href="/congresso">Congresso</a><a href="${esc(volta)}" id="volta">Votações</a><span>${P.CASAS[casa]}, ${data(v.data)}${v.hora ? ' às ' + esc(v.hora) : ''}</span><span>${v.termo ? P.termo(v.termo, v.tipo) : esc(v.tipo)}</span></div>
        <h1>${esc(v.rot)}</h1>${v.ap ? `<p class="cabf__ap">${esc(v.ap)}</p>` : ''}${trata ? `<p class="cabf__sub">${trata}</p>` : ''}
        <p class="sub cabf__de">${esc(semPlacar(v.descricao))}${v.juntas > 1 ? ` <a class="liga" href="${todas}">As ${n(v.juntas)} votações ${daProp}</a>` : ''}</p>${(v.temas || []).length ? `<p class="sub cabf__de">${Q.temasDe(v.temas, casa)}</p>` : ''}${v.reg ? `<p class="sub cabf__de">A Câmara registrou esta votação ${/^(PEC|MPV|MSC)/.test(v.reg) ? 'na' : 'no'} ${esc(v.reg)}. O resultado oficial diz que foi a voto ${/^(PEC|MPV|MSC)/.test(v.prop) ? 'a' : 'o'} ${esc(v.rot)}.</p>` : ''}
        ${v.sec ? '' : `<form class="comovotou" id="comoVotou" role="search"><label class="campo"><span>Como votou</span><input class="inp" id="fNome" type="search" autocomplete="off" spellcheck="false" placeholder="Nome, estado ou partido"></label></form><div id="achou" aria-live="polite"></div>`}</div>
      ${fx(jogo)}
      ${fx(q('p', esc(v.res ? r : 'Sem resultado na fonte'), [noFim && esc(noFim), v.provisoria ? 'Registro do dia, ainda sem o arquivo consolidado' : 'Resultado registrado pela Casa'].filter(Boolean).join('. '), `
          <div class="placar"><div><b>${n(v.s)}</b><span class="sub">Sim</span></div><div><b>${n(v.n)}</b><span class="sub">Não</span></div></div>
          <span class="plc plc--g ${cor}" style="--s:${total ? (100 * v.s / total).toFixed(1) : 0}%" aria-hidden="true"></span>
          <p class="sub" style="margin-top:12px">${[quorum, v.o ? plural(v.o, 'abstenção ou obstrução', 'abstenções e obstruções') : '', !v.sec && sem ? `${n(sem)} não votaram` : ''].filter(Boolean).join('. ')}.</p>
          ${og ? `<div class="regs" style="margin-top:28px"><div><span>Governo orientou</span><strong>${VOTOS[v.og]}</strong><span class="sub">${v.gv === false ? 'O resultado foi o contrário' : v.gv ? 'O resultado foi o mesmo' : ''}</span></div>${v.base ? `<div><span>Seguiram a orientação</span><strong>${pc(100 * v.al / v.base)}</strong><span class="sub">${n(v.al)} de ${n(v.base)} votos</span></div>` : ''}</div>` : ''}${og && !v.sec ? '' : `<p class="sub" style="margin-top:20px">${v.sec ? 'Votação secreta: a fonte não publica o voto de cada parlamentar.' : 'O Governo não orientou o voto.'}</p>`}
          ${ors.length ? `<h3 class="tit3">Orientação das bancadas</h3>${tq([['Orientou'], ['Bancadas']], ors.map(([o, bs]) => [`<b>${esc(o)}</b>`, bs.map(esc).join('; ')]), 'ors')}` : ''}
          ${v.ementa_prop && res[v.prop] ? `<h3 class="tit3">Ementa oficial</h3><p style="font-size:15px;line-height:22px">${esc(v.ementa_prop)}</p>` : ''}
          <div class="pe" style="margin-top:14px">${v.prop ? `<a class="ver" href="/proposicao?id=${encodeURIComponent(v.prop)}">Ficha da proposição</a>` : ''}${v.url ? `<a class="ver" href="${esc(v.url)}" target="_blank" rel="noopener">Página oficial</a>` : ''}</div>`),
        v.sec ? '' : q('g', 'Votos por partido', '', `<div class="leg2" style="margin:10px 0 4px">${PARTES.filter(([k]) => partidos.some(x => x[k])).map(([, c, r]) => `<span><i class="pil-${c} ${cor}"></i>${r}</span>`).join('')}</div><div id="tPart" class="${cor}"></div>`))}
      ${dif.length ? fx(q('i', `Votaram diferente da maioria do próprio partido: ${n(dif.length)}`, 'Nos partidos com pelo menos cinco votos Sim ou Não, dos mais unidos aos mais divididos', Q.abre(dif.length, 12, k => `<ol class="dif">${dif.slice(0, k).map(x => `<li>${pessoa(x)}<span class="sub"><b>${VOTOS[x.voto]}</b><br>${n(maioria[x.partido][1])} de ${n(maioria[x.partido][2])} votaram ${VOTOS[maioria[x.partido][0]]}</span></li>`).join('')}</ol>`))) : ''}
      ${fonte(v.fonte)}
      ${v.sec ? '' : `<section class="bloco"><div class="bloco__top"><h2>Voto de cada parlamentar</h2></div>
        <div class="filtros"><label class="campo"><span>Partido</span><select class="sel" id="fPart"><option value="">Todos</option>${Object.keys(v.por_partido).sort().map(s => `<option value="${esc(s)}">${esc(part(s))}</option>`).join('')}</select></label>
        <label class="campo"><span>Voto</span><select class="sel" id="fVoto"><option value="">Todos</option>${Object.entries(VOTOS).filter(([k]) => votos.some(x => x.voto === k)).map(([k, r]) => `<option value="${k}">${r}</option>`).join('')}</select></label>
        ${og ? '<label class="chk"><input type="checkbox" id="fDiv"> Só quem votou contra a orientação do Governo</label>' : ''}</div>
        <div id="tVotos"></div>${fonte(v.fonte)}</section>`}`;
    const aVolta = document.getElementById('volta');
    aVolta.onclick = ev => {
      let ant = '';
      try { const u = new URL(document.referrer); if (u.origin === location.origin) ant = u.pathname + u.search; } catch (e) { /* sem página anterior */ }
      if (ant === volta && history.length > 1 && !ev.metaKey && !ev.ctrlKey && !ev.shiftKey) { ev.preventDefault(); history.back(); }
    };
    if (v.sec) return;
    comoVotou(v, votos, idx.parlamentares, pessoa);
    const taxaGp = x => x.gp && x.gp[1] ? Math.round(1000 * x.gp[0] / x.gp[1]) / 10 : null;
    P.tabela('#tPart', {
      linhas: partidos, nomeCsv: `votos_por_partido_${v.id}`, ordenar: 't', dir: 'desc', limite: 40, contagem: k => plural(k, 'partido', 'partidos'),
      celular: x => `<div class="lc"><div class="lc__n">${lPart(x.s)}</div><div class="lc__v">${n(x.S)} Sim, ${n(x.N)} Não${og ? `<span class="sub">${taxaGp(x) == null ? '' : pc(taxaGp(x), 0) + ' com o governo'}</span>` : ''}</div><div class="lc__p">${pilha(x, maior)}</div></div>`,
      csvColunas: [{ rot: 'Partido', v: x => x.s }, { rot: 'Sim', v: x => x.S }, { rot: 'Não', v: x => x.N }, { rot: 'Abstenção ou obstrução', v: x => x.A }, { rot: 'Não votou', v: x => x.X }, { rot: 'Total', v: x => x.t }, { rot: 'Com o governo (%)', v: taxaGp }],
      colunas: [{ id: 's', rot: 'Partido', html: x => lPart(x.s) }, { id: 't', rot: 'Bancada', cls: 'larga', ordem: 'desc', html: x => pilha(x, maior) },
        { id: 'S', rot: 'Sim', cls: 'n', ordem: 'desc' }, { id: 'N', rot: 'Não', cls: 'n', ordem: 'desc' }, { id: 'X', rot: 'Não votou', cls: 'n', ordem: 'desc' },
        ...(og ? [{ id: 'gp', rot: 'Com o governo', cls: 'n', ordem: 'desc', v: taxaGp, html: x => taxaGp(x) == null ? '<span class="nada">–</span>' : pc(taxaGp(x), 0) }] : [])],
    });
    const segue = x => og && 'SNAO'.includes(x.voto) ? (x.voto === v.og ? 'Sim' : 'Não') : null;
    const tab = P.tabela('#tVotos', {
      linhas: votos, nomeCsv: `votos_${v.id}`, ordenar: 'nome', dir: 'asc', limite: 30, passo: 100, contagem: k => plural(k, 'parlamentar', 'parlamentares'),
      celular: x => Q.cel({ foto: Q.av(Q.fotoPar(x.pid), x.nome), nome: lParl(x.pid, x.nome), sub: `${esc(part(x.partido))}-${x.uf}`, v: esc(VOTOS[x.voto] || x.voto), vs: segue(x) === 'Não' ? '<span class="diverge">contra a orientação</span>' : '' }),
      colunas: [{ id: 'nome', rot: 'Parlamentar', cls: 'larga', html: x => Q.pes(Q.av(Q.fotoPar(x.pid), x.nome), lParl(x.pid, x.nome)) }, { id: 'partido', rot: 'Partido', html: x => lPart(x.partido) }, { id: 'uf', rot: 'Estado' },
        { id: 'voto', rot: 'Voto', v: x => VOTOS[x.voto] || x.voto },
        ...(og ? [{ id: 'com', rot: 'Com o governo', v: segue, html: x => ({ Sim: 'Sim', 'Não': '<span class="diverge">Não</span>' }[segue(x)] || '<span class="nada">–</span>') }] : [])],
    });
    const fP = document.getElementById('fPart'), fV = document.getElementById('fVoto'), fD = document.getElementById('fDiv');
    const refiltra = () => {
      P.params({ partido: fP.value, voto: fV.value, contra: !!(fD && fD.checked) });
      tab.redesenhar(votos.filter(x => (!fP.value || x.partido === fP.value) && (!fV.value || x.voto === fV.value) && (!fD || !fD.checked || ('SNAO'.includes(x.voto) && x.voto !== v.og))));
    };
    [fP, fV, fD].forEach(e => { if (e) e.onchange = refiltra; });
    if (['partido', 'voto', 'contra'].some(k => P.param(k))) {
      fP.value = P.param('partido', ''); fV.value = P.param('voto', ''); if (fD) fD.checked = P.param('contra') === '1';
      refiltra();
    }
  }

  // "como votou o Pedro?", "e a bancada de Pernambuco?": o campo no alto da votação responde ali mesmo, sem descer até a lista
  function comoVotou(v, votos, todos, pessoa) {
    const campo = document.getElementById('fNome'), sai = document.getElementById('achou'), limpo = t => P.semAcento(t).replace(/['’-]/g, ' ').trim();
    const eles = v.casa === 'camara' ? 'deputados' : 'senadores', um = v.casa === 'camara' ? 'deputado' : 'senador';
    const uf = t => Object.keys(P.UFS).find(s => s.toLowerCase() === t || limpo(P.UFS[s]) === t), sigla = t => Object.keys(v.por_partido).find(s => limpo(s) === t || limpo(part(s)) === t);
    const conta = l => Object.entries(VOTOS).map(([k, r]) => [l.filter(x => x.voto === k).length, k, r]).filter(([q]) => q)
      .map(([q, k, r]) => `${n(q)} ${k !== 'X' ? r : q === 1 ? 'não votou' : 'não votaram'}`).join(', ');
    const procura = () => {
      const t = limpo(campo.value), ts = t.split(' ').filter(Boolean);
      P.params({ nome: campo.value.trim() });
      if (!t) { sai.innerHTML = ''; return; }
      // a frase inteira é um estado ou um partido; senão, cada termo é a sigla de um deles ou o começo de uma palavra do nome
      const u = uf(t), s = u ? '' : sigla(t), nome = x => limpo(x.nome).split(' ');
      const l = votos.filter(x => u ? x.uf === u : s ? x.partido === s : ts.every(w => (ts.length > 1 && (x.uf.toLowerCase() === w || limpo(x.partido) === w)) || nome(x).some(p => p.startsWith(w))))
        .sort((a, b) => a.nome.localeCompare(b.nome, 'pt-BR'));
      if (!l.length) {
        const fora = ts.join('').length > 2 ? todos.filter(p => p.casa === v.casa && ts.every(w => nome(p).some(x => x.startsWith(w)))).slice(0, 3).map(p => lParl(p.id, p.nome)) : [];
        sai.innerHTML = `<p class="vazio">${fora.length ? `${fora.join(', ')}: fora de exercício no dia desta votação.` : `Nenhum ${um} com “${esc(campo.value.trim())}” nesta votação.`}</p>`;
        return;
      }
      const quem = u ? `${plural(l.length, um, eles)} ${P.deUf(u)}` : s ? `${plural(l.length, um, eles)} ${Q.doPart(s)}` : plural(l.length, um, eles);
      const contra = x => comGov(v) && 'SNAO'.includes(x.voto) && x.voto !== v.og;
      sai.innerHTML = `${l.length > 1 ? `<p class="comovotou__n"><b>${esc(quem)}</b>: ${conta(l)}.</p>` : ''}<div id="achouL"></div>`;
      document.getElementById('achouL').innerHTML = Q.abre(l.length, 12, k => `<ol class="dif">${l.slice(0, k).map(x => `<li>${pessoa(x)}<span class="sub"><b>${VOTOS[x.voto] || x.voto}</b>${contra(x) ? '<br><span class="diverge">contra a orientação</span>' : ''}</span></li>`).join('')}</ol>`);
    };
    campo.value = P.param('nome', '');
    campo.oninput = procura;
    document.getElementById('comoVotou').onsubmit = ev => ev.preventDefault();
    if (campo.value) procura();
  }

  document.addEventListener('DOMContentLoaded', () => {
    const id = P.param('id');
    if (id) { ['cabLista', 'segVot', 'vistaTemas'].forEach(x => document.getElementById(x).remove()); detalhe(id); }
    else {
      document.querySelectorAll('#segVot [data-aba]').forEach(b => { b.onclick = () => { P.params({ aba: b.dataset.aba === 'temas' ? 'temas' : '' }); secao(b.dataset.aba); }; });
      secao(P.param('aba', ''));
      document.addEventListener('click', ev => { const a = ev.target.closest('a[href*="votacoes?id="]'); if (a) try { sessionStorage.setItem('painel:votacoes', location.pathname + location.search); } catch (e) { /* sem armazenamento */ } });
    }
  });
})();
