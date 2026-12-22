/* Ficha do estado: repasses ao governo estadual e aos municípios, emendas, programas, bancada no Congresso e votos de 2026 */
(function () {
  'use strict';
  const { esc, json, num, data, lParl, lPart, lMun, fonte } = P;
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

  async function iniciar() {
    const alvo = document.getElementById('ficha'), uf = (P.param('uf', '') || '').toUpperCase();
    if (!P.UFS[uf]) { alvo.innerHTML = '<div class="cab"><h1>Estado</h1></div><p class="vazio">Escolha um estado pela <a href="/municipios?aba=estados">lista</a> ou pela busca.</p>'; return; }
    let e, ref;
    try { [e, ref] = await Promise.all([json(`estado/${uf}.json`), json('municipios_ref.json')]); } catch (x) { P.falha(alvo, x, 'a ficha deste estado'); return; }
    document.title = `${e.nome} · ${P.CFG.nome}`;
    const j = ref.rep ? ref.rep.anos.indexOf(ref.rep.ano_cheio) : -1, dep = e.bancada.filter(b => b[3] === 'camara'), sen = e.bancada.filter(b => b[3] === 'senado');
    const secoes = [ref.rep && ['repasses', 'Repasses'], ref.em && e.em && ['emendas', 'Emendas'], e.prog && ['programas', 'Programas federais'], e.bancada.length && ['bancada', 'Bancada no Congresso'], e.v26 && ['eleicoes', 'Votos de 2026']].filter(Boolean);
    alvo.innerHTML = `<div class="cab"><div><span class="sobretit">${uf === 'DF' ? 'Distrito Federal' : 'Estado'} · ${esc(e.regiao)}</span><h1>${esc(e.nome)}</h1>
        <p class="cab__sub">${num(e.pop)} habitantes em ${ref.ibge.pop}${e.n_municipios > 1 ? `, em ${num(e.n_municipios)} municípios. <a href="/municipios?uf=${uf}">Ver os municípios</a>` : '.'}</p></div><div class="cab__acoes" id="acoes"></div></div>
      <nav class="atalhos" aria-label="Nesta ficha"><span class="atalhos__rot">Nesta ficha</span>${secoes.map(([a, r]) => `<a href="#${a}">${r}</a>`).join('')}</nav>
      <section class="bloco bloco--cifras" aria-label="Números do estado"><div class="cifras cifras--ficha">${e.rep ? cifra(R(e.rep.total[j]), `${uf === 'DF' ? 'repasses como estado' : 'repasses ao governo do estado'} em ${ref.rep.ano_cheio}`) : ''}${e.rep_mun ? cifra(R(e.rep_mun.total[j]), `${uf === 'DF' ? 'repasses como município' : 'repasses aos municípios'} em ${ref.rep.ano_cheio}`) : ''}${cifra(R(e.pib), `PIB de ${ref.ibge.pib}`)}${cifra(num(dep.length + sen.length), 'parlamentares em exercício')}</div>
        <dl class="dados">${dado('PIB por habitante', F.inteiro(e.pib / e.pop))}${dado('Área', e.area ? num(Math.round(e.area)) + ' km²' : null)}${dado('Censo 2022', e.censo ? num(e.censo) + ' habitantes' : null)}</dl><p class="nota">PIB por habitante: PIB de ${ref.ibge.pib} dividido pela população de ${ref.ibge.pop}.</p>${F.fontes(ref, ['municipios', 'transferencias'])}</section>
      ${secaoRepasses(e, ref)}${secaoEmendas(e, ref)}${secaoProgramas(e, ref)}
      <section class="bloco" id="bancada"><div class="bloco__top"><h2>Bancada no Congresso</h2><span class="contagem">${num(dep.length)} deputados e ${num(sen.length)} senadores em exercício</span></div>
        <div class="casas"><div class="casa casa--camara"><h3 class="casa__nome">Câmara dos Deputados</h3><div id="tDep"></div></div><div class="casa casa--senado"><h3 class="casa__nome">Senado Federal</h3><div id="tSen"></div></div></div>${ref.fonte_bancada ? fonte(ref.fonte_bancada) : ''}</section>
      ${e.v26 && ref.fontes.eleicoes ? `<section class="bloco" id="eleicoes">${F.secaoVotos(e.v26, 'no estado')}${fonte(ref.fontes.eleicoes)}</section>` : ''}`;
    document.getElementById('acoes').append(P.botaoAcompanhar('estado', uf, e.nome));
    if (document.getElementById('tRep')) {
      const bts = [...document.querySelectorAll('[data-rep]')], pinta = k => {
        bts.forEach(b => b.setAttribute('aria-pressed', b.dataset.rep === k));
        document.getElementById('gRep').outerHTML = '<div class="grafico" id="gRep" role="img" aria-label="Repasses mês a mês, constitucionais e demais"></div>';
        F.repasses({ blocos: '#tRep', acoes: '#tRepAcoes', grafico: '#gRep' }, e[k], ref, `${uf.toLowerCase()}_${k === 'rep' ? 'governo' : 'municipios'}`);
      };
      bts.forEach(b => { b.onclick = () => { P.params({ repasses: b.dataset.rep === 'rep' ? '' : 'municipios' }); pinta(b.dataset.rep); }; });
      pinta(e.rep_mun && P.param('repasses') === 'municipios' ? 'rep_mun' : e.rep ? 'rep' : 'rep_mun');
    }
    if (document.getElementById('tEm')) {
      P.tabela('#tEm', { linhas: e.em.anos.map(x => ({ ano: x[0], emp: x[1], sem: x[3], tudo: x[1] + x[3], pago: x[2] + x[4] })), nomeCsv: `emendas_${uf}`, ordenar: 'ano', dir: 'desc', limite: 10,
        colunas: [{ id: 'ano', rot: 'Ano', ordem: 'desc' }].concat(uf === 'DF' ? [val('Empenhado', 'tudo')] : [val('Empenhado com município', 'emp'), val('Empenhado sem município', 'sem')], [val('Pago', 'pago')]) });
      if (e.em.muns.length) P.tabela('#tEmMun', { linhas: e.em.muns.map(x => ({ id: x[0], nome: x[1], emp: x[2], pago: x[3], n: x[4] })), nomeCsv: `emendas_municipios_${uf}`, ordenar: 'emp', dir: 'desc', limite: 8, passo: 20, contagem: n => `${num(n)} com mais empenho`,
        colunas: [{ id: 'nome', rot: 'Município', html: x => lMun(x.id, x.nome) }, val('Empenhado', 'emp'), qtd('Emendas', 'n')] });
    }
    for (const [alvoT, ls, nome] of [['#tDep', dep, 'deputados'], ['#tSen', sen, 'senadores']]) {
      P.tabela(alvoT, { linhas: ls.map(b => ({ id: b[0], nome: b[1], partido: b[2] })), nomeCsv: `${nome}_${uf}`, ordenar: 'nome', dir: 'asc', limite: 12, passo: 100, vazio: 'Sem parlamentares em exercício.', contagem: n => `${num(n)} em exercício`,
        colunas: [{ id: 'nome', rot: 'Nome', html: x => lParl(x.id, x.nome) }, { id: 'partido', rot: 'Partido', html: x => lPart(x.partido) }] });
    }
    if (e.v26 && ref.fontes.eleicoes) F.votos(e.v26, uf.toLowerCase(), 'no estado');
    P.irParaAncora();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
