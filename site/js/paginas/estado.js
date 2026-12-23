/* Ficha do estado. No alto, bandeira, quem foi eleito para o governo, o mapa dos municípios em cinco tons (três medidas à
   escolha) e o caminho para uma cidade; abaixo, quatro abas: resumo, política, dinheiro e programas. */
(function () {
  'use strict';
  const { esc, json, num, data, pct, lParl, lPart, lMun, fonte } = P;
  const { R, val, qtd, cifra, dado } = F;

  function secaoRepasses(e, ref) {
    if (!ref.rep || !(e.rep || e.rep_mun)) return '';
    const df = e.uf === 'DF';
    return `<section class="bloco" id="repasses"><div class="bloco__top"><h2>Repasses da União</h2><span class="contagem">valores pagos, em reais de cada ano</span></div>
      <div class="seg" role="group" aria-label="Quem recebe"><button type="button" data-rep="rep">${df ? 'Parte de estado' : 'Governo do estado'}</button><button type="button" data-rep="rep_mun">${df ? 'Parte de município' : 'Municípios do estado, somados'}</button></div>
      <div class="colunas colunas--tab" style="margin-top:16px"><div><div id="tRep"></div></div><div><h3>Mês a mês</h3><div class="grafico" id="gRep" role="img" aria-label="Repasses mês a mês, constitucionais e demais"></div></div></div>
      <h3 style="margin-top:26px">Por ação do orçamento</h3><div id="tRepAcoes"></div>
      <p class="nota">${F.avisoMeses(ref)} As emendas já pagas estão dentro destes valores. O Bolsa Família vai direto às famílias e não está aqui.${df ? ' O governo distrital recebe como estado e como município. O Fundo Constitucional do Distrito Federal, que custeia segurança, saúde e educação, não aparece neste arquivo como repasse ao governo distrital.' : ''}${F.temNegativo(e.rep) || F.temNegativo(e.rep_mun) ? ' ' + F.NEGATIVO : ''} <a href="/sobre#municipios">Método</a></p>${fonte(ref.fontes.transferencias)}</section>`;
  }
  function secaoEmendas(e, ref) {
    if (!ref.em || !e.em) return '';
    const u = e.em.anos.find(x => x[0] === ref.ano) || [0, 0, 0, 0, 0], df = e.uf === 'DF';
    return `<section class="bloco" id="emendas"><div class="bloco__top"><h2>Emendas para o ${df ? 'Distrito Federal' : 'estado'}</h2><span class="contagem">empenhos e pagamentos até ${data(ref.em.ate)}, pela data do documento</span></div>
      <div class="cifras">${cifra(R(u[1] + u[3]), `empenhado em ${ref.ano}`)}${df ? '' : cifra(R(u[1]), 'com município identificado') + cifra(R(u[3]), 'sem município: a fonte só diz o estado')}</div>
      <div class="colunas" style="margin-top:22px"><div><h3>Por ano</h3><div id="tEm"></div></div><div>${e.em.muns.length ? `<h3>Municípios com mais empenho em ${ref.ano}</h3><div id="tEmMun"></div>` : ''}</div></div>
      <p class="nota">${df ? '<a href="/emendas?uf=DF">Ver no painel de emendas</a>' : `<a href="/emendas?aba=municipios&uf=${e.uf}">Ver todos os municípios, com filtro por autor, partido e área</a>`}. O arquivo não desconta empenho anulado.</p>${fonte(ref.fontes.empenhos)}</section>`;
  }
  function secaoProgramas(e, ref) {
    const g = e.prog || {}, fs = ref.fontes, ps = [];
    if (ref.bf && g.bf) ps.push(`<div><h3>Bolsa Família</h3><div class="cifras">${cifra(num(g.bf.familias), `famílias em ${F.mesAno(ref.bf.meses[ref.bf.meses.length - 1])}`)}${cifra(num(g.bf.pessoas), `pessoas, ${P.pct(100 * g.bf.pessoas / e.pop, 0)} da população`)}${cifra(R(g.bf.valor), 'pagos no mês')}</div>${fonte(fs.bolsa_familia)}</div>`);
    if (ref.mcmv && g.mcmv) { const o = g.mcmv.ogu, f = g.mcmv.fgts || []; ps.push(`<div><h3>Minha Casa, Minha Vida</h3><div class="cifras">${o ? cifra(num(o.uh), 'moradias subsidiadas contratadas desde 2009') + cifra(num(o.entregues), 'já entregues') : ''}${f.length ? cifra(num(f.reduce((s, x) => s + x[1], 0)), `moradias financiadas pelo FGTS desde ${f[0][0]}`) : ''}</div>${fonte(fs.mcmv, `subsidiadas até ${data(ref.mcmv.ogu)}, FGTS até ${data(ref.mcmv.fgts)}`)}</div>`); }
    if (ref.mm && g.mm) { const s = k => Object.values(g.mm).reduce((t, x) => t + x[k], 0), ind = g.mm.DSEI; ps.push(`<div><h3>Mais Médicos</h3><div class="cifras">${cifra(num(s(1)), 'médicos em atividade')}${cifra(num(s(0)), 'vagas ativas')}</div>${ind && ind[0] ? `<p class="nota">Inclui ${num(ind[1])} médicos em distritos de saúde indígena, que não pertencem a um município.</p>` : ''}${fonte(fs.mais_medicos, `referência de ${data(ref.mm.em)}`)}</div>`); }
    if (ref.pac && g.pac) { const m = g.pac.municipios || [0, 0], o = g.pac.outros || [0, 0]; ps.push(`<div><h3>Novo PAC Seleções</h3><div class="cifras">${cifra(num(m[0]), `propostas de prefeituras, ${R(m[1])}`)}${cifra(num(o[0]), `do estado e de outros, ${R(o[1])}`)}</div>${fonte(fs.novo_pac)}</div>`); }
    return ps.length ? `<section class="bloco" id="programas"><div class="bloco__top"><h2>Programas federais</h2></div><div class="novo">${ps.join('')}</div></section>` : '';
  }

  const eleito = e => { const v = e.v26 || {}, no = b => b && b.c.find(x => x[4]), b = no(v.governador2) ? v.governador2 : v.governador1, c = no(b); return c ? { nome: c[0], partido: c[1], turno: b === v.governador2 ? 2 : 1, p: 100 * c[2] / b.total } : null; };
  const casa = (e, c) => e.bancada.filter(b => b[3] === c);
  const doGoverno = e => e.uf === 'DF' ? 'ao governo do Distrito Federal, como estado' : 'ao governo do estado';

  function praca(e) {
    const g = eleito(e), df = e.uf === 'DF';
    return `<div class="praca praca--estado" style="${P.corpo(e.nome)}">
      <div class="praca__alto"><div class="trilha"><a href="/estados">Estados e municípios</a><a href="/estados?regiao=${encodeURIComponent(e.regiao)}">${esc(e.regiao)}</a><span id="acoes"></span></div>
        <h1>${esc(e.nome)}</h1>
        ${df ? '<p class="praca__sub">Não se divide em municípios. <a href="/municipio?id=5300108">Ver a página de Brasília</a></p>' : `<label class="ir-cidade"><span>Ir para uma das ${num(e.n_municipios)} cidades</span><select class="sel" id="irCidade" disabled><option value="">Escolha a cidade</option></select></label>`}</div>
      <div class="praca__forma">${P.bandeira(e.uf, 'band--grande')}</div>
      <div class="praca__quem">${g && e.governador_foto ? `<img class="arco" src="${e.governador_foto}" width="161" height="225" alt="${esc(g.nome)}">` : ''}<div class="praca__txt">${g ? `<span>Governo eleito em 2026</span><b>${esc(g.nome)}</b><a class="placa" href="/partido?sigla=${encodeURIComponent(g.partido)}">${esc(g.partido)}</a><p>Venceu no ${g.turno}º turno, com ${pct(g.p)} dos votos em candidatos.</p>` : ''}</div></div>
      <div class="praca__mapa"><div id="mapaUf"></div></div></div>`;
  }

  // três medidas para o mapa; x = [id, contorno, nome, habitantes, repasses do último ano completo, emendas do ano, famílias no Bolsa Família]
  const MEDIDAS = {
    '': ['Repasses por habitante', ref => ref.rep && `Repasses da União por habitante em ${ref.rep.ano_cheio}, em reais`, x => x[4] / x[3], F.inteiro],
    emendas: ['Emendas por habitante', ref => ref.em && `Emendas empenhadas por habitante em ${ref.ano}, em reais`, x => x[5] / x[3], F.inteiro],
    bolsa: ['Bolsa Família', ref => ref.bf && `Famílias no Bolsa Família a cada 100 habitantes em ${F.mesAno(ref.bf.meses[ref.bf.meses.length - 1])}`, x => 100 * x[6] / x[3], v => num(Math.round(v * 10) / 10)],
  };
  function mapaDoEstado(e, ref, M) {
    const cx = document.getElementById('mapaUf'), ks = Object.keys(MEDIDAS).filter(k => MEDIDAS[k][1](ref)), so = M.m.length < 5;
    cx.innerHTML = `${so ? '' : `<div class="seg seg--campo" role="group" aria-label="O que o mapa mostra">${ks.map(k => `<button type="button" data-med="${k}">${MEDIDAS[k][0]}</button>`).join('')}</div>`}<div id="mapaCx"></div><div id="mapaLeg"></div>`;
    const alvo = document.getElementById('mapaCx'), linha = x => x[3] ? `${num(x[3])} habitantes` : '';
    const pinta = k => {
      const [, titulo, valor, texto] = MEDIDAS[k], vs = M.m.map(valor), ordem = vs.filter(v => v > 0).sort((a, b) => a - b), cortes = [1, 2, 3, 4].map(i => ordem[Math.floor(ordem.length * i / 5)]);
      const tom = v => v > 0 ? 't' + (1 + cortes.filter(c => v >= c).length) : 't0';
      P.mapa(alvo, M.w, M.h, M.m.map((x, i) => [x[0], x[1], so ? '' : tom(vs[i]), '/municipio?id=' + x[0], x[2], so ? linha(x) : `${vs[i] > 0 ? texto(vs[i]) : 'sem registro'}<br>${linha(x)}`]), `Mapa ${P.deUf(e.uf)}: cada município abre a sua página`, so ? '' : 'mapa--tons');
      if (so) return;
      cx.querySelectorAll('[data-med]').forEach(b => b.setAttribute('aria-pressed', b.dataset.med === k));
      const t = v => texto(v).replace('R$ ', ''), faixa = ['menos de ' + t(cortes[0]), ...cortes.slice(0, 3).map((c, i) => `${t(c)} a ${t(cortes[i + 1])}`), t(cortes[3]) + ' ou mais'];
      document.getElementById('mapaLeg').innerHTML = `<div class="escala-cx"><p>${titulo(ref)}. Cada tom tem um quinto das cidades${vs.some(v => !(v > 0)) ? '; no tom escuro, as sem registro' : ''}.${M.ampliada ? ' Fernando de Noronha aparece ampliada e fora de escala.' : ''}</p><div class="escala">${faixa.map((f, i) => `<span><i class="m${i + 1}"></i>${f}</span>`).join('')}</div></div>`;
    };
    cx.onclick = ev => { const b = ev.target.closest('[data-med]'); if (b) { P.params({ mapa: b.dataset.med }); pinta(b.dataset.med); } };
    const pedida = P.param('mapa', '');
    pinta(ks.includes(pedida) ? pedida : ks[0] || '');
  }

  function numeros(e, ref) {
    const j = ref.rep ? ref.rep.anos.indexOf(ref.rep.ano_cheio) : -1, u = e.em && e.em.anos.find(x => x[0] === ref.ano), df = e.uf === 'DF';
    return P.numeros([[num(e.pop), `habitantes em ${ref.ibge.pop}, IBGE`], e.rep && j >= 0 && [R(e.rep.total[j]), `repasses da União ${df ? 'como estado' : 'ao governo do estado'} em ${ref.rep.ano_cheio}, CGU`],
      e.rep_mun && j >= 0 && [R(e.rep_mun.total[j]), `repasses da União ${df ? 'como município' : 'aos municípios'} em ${ref.rep.ano_cheio}, CGU`], ref.em && e.em && [R(u ? u[1] + u[3] : 0), `emendas empenhadas em ${ref.ano}, CGU`]].filter(Boolean));
  }

  // cada frase sai dos números das outras abas, por regra fixa
  function abaResumo(e, ref) {
    const its = [], g = e.prog || {}, dep = casa(e, 'camara'), sen = casa(e, 'senado'), v = e.v26 || {}, ele = eleito(e), df = e.uf === 'DF';
    const topo = b => b && b.c[0], pc = (c, b) => pct(100 * c[2] / b.total);
    if (ele) its.push(['Governo', `${esc(ele.nome)} (${esc(ele.partido)}) venceu a eleição de 2026 no ${ele.turno}º turno, com ${pct(ele.p)} dos votos em candidatos.`, 'politica', 'política']);
    if (e.bancada.length) {
      const n = {};
      dep.forEach(b => { n[b[2]] = (n[b[2]] || 0) + 1; });
      const [p, q] = Object.entries(n).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'pt-BR'))[0] || [];
      its.push(['Bancada no Congresso', `${num(dep.length)} deputados e ${num(sen.length)} senadores em exercício.${p ? ` O partido com mais deputados é ${esc(p)}: ${num(q)}.` : ''}${sen.length ? ` No Senado, ${F.lista(sen.map(b => `${lParl(b[0], b[1])} (${esc(b[2])})`))}.` : ''}`, 'politica', 'política']);
    }
    const pr = v.presidente2 || v.presidente1, c1 = topo(pr);
    if (c1) its.push(['Urnas de 2026', `Para presidente, ${esc(c1[0])} (${esc(c1[1])}) teve ${pc(c1, pr)} dos votos em candidatos no ${v.presidente2 ? 2 : 1}º turno no estado.`.replace('no estado', df ? 'no Distrito Federal' : 'no estado'), 'politica', 'política']);
    const j = ref.rep ? ref.rep.anos.indexOf(ref.rep.ano_cheio) : -1;
    if (j >= 0 && e.rep) its.push(['Repasses da União', `${R(e.rep.total[j])} ${doGoverno(e)} em ${ref.rep.ano_cheio}${e.rep_mun ? ` e ${R(e.rep_mun.total[j])} ${df ? 'como município' : 'às prefeituras, somadas'}` : ''}.`, 'dinheiro', 'dinheiro']);
    if (ref.em && e.em) {
      const u = e.em.anos.find(x => x[0] === ref.ano), a = e.em.anos.find(x => x[0] === ref.ano - 1), t = x => x ? x[1] + x[3] : 0, m = e.em.muns[0];
      its.push(['Emendas', `${R(t(u))} empenhados em ${ref.ano}${a ? `, contra ${R(t(a))} em ${ref.ano - 1}` : ''}.${m ? ` A cidade com mais empenho no ano é ${lMun(m[0], m[1])}: ${R(m[2])}.` : ''}`, 'dinheiro', 'dinheiro']);
    }
    if (ref.pac && g.pac) { const m = g.pac.municipios || [0, 0], o = g.pac.outros || [0, 0]; its.push(['Novo PAC', `${num(m[0])} propostas de prefeituras selecionadas, ${R(m[1])}, e ${num(o[0])} do estado e de outros, ${R(o[1])}.`, 'programas', 'programas']); }
    if (ref.mcmv && g.mcmv && g.mcmv.ogu) its.push(['Minha Casa, Minha Vida', `${num(g.mcmv.ogu.uh)} moradias subsidiadas contratadas desde 2009, ${num(g.mcmv.ogu.entregues)} já entregues.`, 'programas', 'programas']);
    if (ref.bf && g.bf) its.push(['Bolsa Família', `${num(g.bf.familias)} famílias em ${F.mesAno(ref.bf.meses[ref.bf.meses.length - 1])}, com ${pct(100 * g.bf.pessoas / e.pop, 0)} da população. ${R(g.bf.valor)} pagos no mês.`, 'programas', 'programas']);
    if (ref.mm && g.mm) { const s = k => Object.values(g.mm).reduce((t, x) => t + x[k], 0); its.push(['Mais Médicos', `${num(s(1))} médicos em atividade, de ${num(s(0))} vagas ativas.`, 'programas', 'programas']); }
    const anos = e.em ? e.em.anos : [];
    return `<div class="lado-a-lado"><section aria-labelledby="hConv"><h2 id="hConv">${df ? 'O Distrito Federal' : 'O estado'} em resumo</h2>${P.conversa(its)}</section>
      <div>${df ? '' : `<section><h2>As maiores cidades</h2><div id="maiores"></div><p class="nota">Habitantes em ${ref.ibge.pop}. <a href="/municipios?uf=${e.uf}">Ver os ${num(e.n_municipios)} municípios</a></p></section>`}
        ${anos.length ? `<section class="abaixo"><h2>Emendas por ano</h2>${P.colunasAno(anos.map(x => [x[0], x[1] + x[3], R(x[1] + x[3]).replace('R$ ', '')]), `Emendas empenhadas: ${anos.map(x => `${x[0]}, ${R(x[1] + x[3])}`).join('; ')}`)}<p class="nota">Empenhado em cada ano, em reais.</p></section>` : ''}
        <section class="abaixo"><h2>${df ? 'O território' : 'O estado'}</h2><dl class="dados">${dado('PIB', e.pib ? `${R(e.pib)} em ${ref.ibge.pib}` : null)}${dado('PIB por habitante', F.inteiro(e.pib / e.pop))}${dado('Área', e.area ? num(Math.round(e.area)) + ' km²' : null)}${dado('Censo 2022', e.censo ? num(e.censo) + ' habitantes' : null)}</dl></section></div></div>
      <p class="nota">Frases montadas por regra fixa, com os números das outras abas. Emenda paga já está dentro dos repasses. PIB por habitante: PIB de ${ref.ibge.pib} dividido pela população de ${ref.ibge.pop}.${e.governador_foto ? ' Foto: candidatura de 2026, TSE.' : ''}</p>${F.fontes(ref, ['municipios', 'eleicoes', 'transferencias', 'empenhos', 'novo_pac', 'mcmv', 'bolsa_familia', 'mais_medicos'])}`;
  }
  const secaoBancada = (e, ref) => e.bancada.length ? `<section class="bloco" id="bancada"><div class="bloco__top"><h2>Bancada no Congresso</h2><span class="contagem">${num(casa(e, 'camara').length)} deputados e ${num(casa(e, 'senado').length)} senadores em exercício</span></div>
    <div class="casas"><div class="casa casa--camara"><h3 class="casa__nome">Câmara dos Deputados</h3><div id="tDep"></div></div><div class="casa casa--senado"><h3 class="casa__nome">Senado Federal</h3><div id="tSen"></div></div></div>${ref.fonte_bancada ? fonte(ref.fonte_bancada) : ''}</section>` : '';
  const secaoUrnas = (e, ref) => e.v26 && ref.fontes.eleicoes ? `<section class="bloco" id="eleicoes">${F.secaoVotos(e.v26, 'no estado')}${fonte(ref.fontes.eleicoes)}</section>` : '';

  // as tabelas e os gráficos de uma aba, desenhados quando ela abre pela primeira vez
  function tabelas(aba, e, ref) {
    const uf = e.uf, tem = id => !!document.getElementById(id);
    if (aba === 'dinheiro' && tem('tRep')) {
      const bts = [...document.querySelectorAll('[data-rep]')], pinta = k => {
        bts.forEach(b => b.setAttribute('aria-pressed', b.dataset.rep === k));
        document.getElementById('gRep').outerHTML = '<div class="grafico" id="gRep" role="img" aria-label="Repasses mês a mês, constitucionais e demais"></div>';
        F.repasses({ blocos: '#tRep', acoes: '#tRepAcoes', grafico: '#gRep' }, e[k], ref, `${uf.toLowerCase()}_${k === 'rep' ? 'governo' : 'municipios'}`);
      };
      bts.forEach(b => { b.onclick = () => { P.params({ repasses: b.dataset.rep === 'rep' ? '' : 'municipios' }); pinta(b.dataset.rep); }; });
      pinta(e.rep_mun && P.param('repasses') === 'municipios' ? 'rep_mun' : e.rep ? 'rep' : 'rep_mun');
    }
    if (aba === 'dinheiro' && tem('tEm')) {
      P.tabela('#tEm', { linhas: e.em.anos.map(x => ({ ano: x[0], emp: x[1], sem: x[3], tudo: x[1] + x[3], pago: x[2] + x[4] })), nomeCsv: `emendas_${uf}`, ordenar: 'ano', dir: 'desc', limite: 10,
        colunas: [{ id: 'ano', rot: 'Ano', ordem: 'desc' }].concat(uf === 'DF' ? [val('Empenhado', 'tudo')] : [val('Empenhado com município', 'emp'), val('Empenhado sem município', 'sem')], [val('Pago', 'pago')]) });
      if (e.em.muns.length) P.tabela('#tEmMun', { linhas: e.em.muns.map(x => ({ id: x[0], nome: x[1], emp: x[2], pago: x[3], n: x[4] })), nomeCsv: `emendas_municipios_${uf}`, ordenar: 'emp', dir: 'desc', limite: 8, passo: 20, contagem: n => `${num(n)} com mais empenho`,
        colunas: [{ id: 'nome', rot: 'Município', html: x => lMun(x.id, x.nome) }, val('Empenhado', 'emp'), qtd('Emendas', 'n')] });
    }
    if (aba !== 'politica') return;
    if (tem('tDep')) for (const [alvo, c, nome] of [['#tDep', 'camara', 'deputados'], ['#tSen', 'senado', 'senadores']]) {
      P.tabela(alvo, { linhas: casa(e, c).map(b => ({ id: b[0], nome: b[1], partido: b[2] })), nomeCsv: `${nome}_${uf}`, ordenar: 'nome', dir: 'asc', limite: 12, passo: 100, vazio: 'Sem parlamentares em exercício.', contagem: n => `${num(n)} em exercício`,
        colunas: [{ id: 'nome', rot: 'Nome', html: x => lParl(x.id, x.nome) }, { id: 'partido', rot: 'Partido', html: x => lPart(x.partido) }] });
    }
    if (tem('segCargo')) F.votos(e.v26, uf.toLowerCase(), 'no estado');
  }

  const ABAS = { '': 'Resumo', politica: 'Política', dinheiro: 'Dinheiro', programas: 'Programas' };
  const ONDE = { bancada: 'politica', eleicoes: 'politica', votos: 'politica', repasses: 'dinheiro', emendas: 'dinheiro', programas: 'programas' };
  const CORPO = { '': abaResumo, politica: (e, ref) => secaoBancada(e, ref) + secaoUrnas(e, ref), dinheiro: (e, ref) => secaoRepasses(e, ref) + secaoEmendas(e, ref), programas: secaoProgramas };

  async function iniciar() {
    const alvo = document.getElementById('ficha'), uf = (P.param('uf', '') || '').toUpperCase();
    if (!P.UFS[uf]) { alvo.innerHTML = '<div class="cab"><div><h1>Estado</h1></div></div><p class="vazio">Escolha um estado no <a href="/estados">mapa</a> ou pela busca.</p>'; return; }
    let e, ref;
    try { [e, ref] = await Promise.all([json(`estado/${uf}.json`), json('municipios_ref.json')]); } catch (x) { P.falha(alvo, x, 'a ficha deste estado'); return; }
    document.title = `${e.nome} · ${P.CFG.nome}`;
    alvo.innerHTML = praca(e) + numeros(e, ref);
    document.getElementById('acoes').append(P.botaoAcompanhar('estado', uf, e.nome));
    P.abasDaFicha(alvo, { abas: ABAS, onde: ONDE, corpo: k => CORPO[k](e, ref), depois: k => tabelas(k, e, ref) });
    P.irParaAncora();
    json(`mapa/${uf}.json`).then(M => {
      mapaDoEstado(e, ref, M);
      const sel = document.getElementById('irCidade'), mai = document.getElementById('maiores');
      if (sel) {
        sel.insertAdjacentHTML('beforeend', M.m.map(x => [x[0], x[2]]).sort((a, b) => a[1].localeCompare(b[1], 'pt-BR')).map(([i, n]) => `<option value="${i}">${esc(n)}</option>`).join(''));
        sel.disabled = false;
        sel.onchange = () => { if (sel.value) location.href = '/municipio?id=' + sel.value; };
      }
      if (mai) mai.innerHTML = P.barras([...M.m].sort((a, b) => (b[3] || 0) - (a[3] || 0)).slice(0, 8).map(x => [lMun(x[0], x[2]), x[3]]));
    }).catch(() => { const c = document.querySelector('.ir-cidade'); if (c) c.outerHTML = `<p class="praca__sub"><a href="/municipios?uf=${uf}">Ver os ${num(e.n_municipios)} municípios</a></p>`; });
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
