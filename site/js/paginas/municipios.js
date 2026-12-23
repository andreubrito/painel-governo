/* Municípios em quatro cortes (?aba=): todos, prefeitos, repasses da União e programas federais. Os filtros valem em
   todos e ficam na URL. Cada nome abre a ficha. */
(function () {
  'use strict';
  const { esc, json, num, reaisCsv, lPart, lMun, fonte, UFS } = P;
  const { R, val, qtd, cifra } = F;
  const PADRAO = { uf: '', regiao: '', porte: '', partido: '', prefeito: '', prova: '', q: '', aba: '' };
  const PORTES = [['1', 'Até 10 mil', 0, 1e4], ['2', '10 mil a 50 mil', 1e4, 5e4], ['3', '50 mil a 100 mil', 5e4, 1e5], ['4', '100 mil a 500 mil', 1e5, 5e5], ['5', 'Mais de 500 mil', 5e5, Infinity]];
  // situação de quem está no cargo (recortes/prefeitos.py); a lista usa a forma curta
  const SITUACAO = { eleito: '', suplementar: 'eleição suplementar', vice: 'vice que assumiu', vice_exercicio: 'vice em exercício', interino: 'interino', outro: 'assumiu depois', a_confirmar: 'a confirmar' };
  const NO_CARGO = [['eleito', 'Quem foi eleito em 2024', s => s === 'eleito'], ['mudou', 'Mudou desde a eleição de 2024', s => !!s && s !== 'eleito' && s !== 'a_confirmar'],
    ['temporario', 'Vice em exercício ou interino', s => s === 'vice_exercicio' || s === 'interino'], ['confirmar', 'A confirmar', s => s === 'a_confirmar']];
  // grau de prova do nome (tratamento/prefeitos.py)
  const PROVA = [['A', 'A: ato assinado ou matéria lida'], ['B', 'B: dois cadastros ou mais'], ['C', 'C: um cadastro só']];
  const REGIOES = ['Norte', 'Nordeste', 'Sudeste', 'Sul', 'Centro-Oeste'];
  const ABAS = {
    '': ['Municípios', 'Todos os municípios, com população, repasses da União, emendas e quem está na prefeitura. Cada nome abre a ficha.'],
    prefeitos: ['Prefeitos', 'Quem está no cargo hoje em cada prefeitura, com o partido, a situação, a data da conferência e o grau de prova.'],
    repasses: ['Repasses da União', 'O que a União pagou a cada prefeitura e aos fundos municipais, e para onde foi o dinheiro no país.'],
    programas: ['Programas federais', 'Bolsa Família, Minha Casa, Minha Vida, Mais Médicos e Novo PAC em cada município.'],
  };

  // endereços de antes da reforma de dezembro de 2026
  function abaPedida() {
    const aba = P.param('aba', '');
    if (aba === 'estados') { location.replace('/estados'); return null; }
    if (P.param('ver') === 'programas') return 'programas';
    if (aba === 'pais') return 'repasses';
    if (!aba && (P.param('prefeito') || P.param('prova'))) return 'prefeitos';
    return aba in ABAS ? aba : '';
  }

  async function iniciar() {
    const el = document.getElementById('municipios'), pedida = abaPedida();
    if (pedida === null) return;
    P.params({ aba: pedida, ver: '' }); P.marcarAbas();
    const titulo = aba => { document.getElementById('munTit').textContent = ABAS[aba][0]; document.getElementById('munSub').textContent = ABAS[aba][1]; document.title = `${ABAS[aba][0]} · ${P.CFG.nome}`; };
    titulo(pedida);
    let D, ref;
    try { [D, ref] = await Promise.all([json('municipios.json'), json('municipios_ref.json')]); } catch (e) { P.falha(el, e, 'os municípios'); return; }
    const M = D.linhas.map(l => { const o = Object.fromEntries(D.campos.map((c, i) => [c, l[i]])); o.k = P.semAcento(o.nome); o.hab = o.rep && o.pop ? o.rep / o.pop : null; return o; });
    const iUf = D.campos_estados.indexOf('uf'), iReg = D.campos_estados.indexOf('regiao');
    const regiaoDe = Object.fromEntries(D.estados.map(l => [l[iUf], l[iReg]]));
    const tem = !!D.prefeitos;          // sem a conferência de quem está no cargo, a lista mostra só o eleito
    const partidoDe = m => tem ? m.cargo_part : m.pref_part;
    const partidos = [...new Set(M.map(partidoDe).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'pt-BR'));
    const cheio = ref.rep ? ref.rep.ano_cheio : ref.ano - 1, desdeEm = ref.em ? ref.em.anos[0] : 2023;
    const faltam = [!ref.rep && 'os repasses', !ref.em && 'as emendas'].filter(Boolean).join(' e ');
    const aviso = faltam ? `<b>Nesta atualização faltam ${faltam}</b>: a fonte não respondeu. Veja a <a href="/dados">saúde dos dados</a>. ` : '';
    el.innerHTML = `<form class="filtros" id="f">
        <label class="campo"><span>Estado</span><select class="sel" name="uf"><option value="">Todos</option>${Object.entries(UFS).map(([s, n]) => `<option value="${s}">${n}</option>`).join('')}</select></label>
        <label class="campo"><span>Região</span><select class="sel" name="regiao"><option value="">Todas</option>${REGIOES.map(r => `<option>${r}</option>`).join('')}</select></label>
        <label class="campo"><span>População</span><select class="sel" name="porte"><option value="">Todas</option>${PORTES.map(([v, r]) => `<option value="${v}">${r}</option>`).join('')}</select></label>
        <label class="campo"><span>${tem ? 'Partido do prefeito' : 'Partido do eleito'}</span><select class="sel" name="partido"><option value="">Todos</option>${partidos.map(p => `<option>${esc(p)}</option>`).join('')}</select></label>
        <label class="campo" data-so="prefeitos"><span>Prefeito hoje</span><select class="sel" name="prefeito"><option value="">Todos</option>${NO_CARGO.map(([v, r]) => `<option value="${v}">${r}</option>`).join('')}</select></label>
        <label class="campo" data-so="prefeitos"><span>Grau de prova</span><select class="sel" name="prova"><option value="">Todos</option>${PROVA.map(([v, r]) => `<option value="${v}">${r}</option>`).join('')}</select></label>
        <label class="campo" style="flex:1 1 200px"><span>Município</span><input class="inp" name="q" type="search" placeholder="Nome do município"></label>
        <input type="hidden" name="aba"><button class="lnk" type="button" id="limpa">Limpar filtros</button>
      </form>
      <div id="corpo"></div>`;
    const form = document.getElementById('f'), corpo = document.getElementById('corpo');
    Object.keys(PADRAO).forEach(k => { form.elements[k].value = P.param(k, PADRAO[k]); });
    let tab, forma = null;
    const soma = (ls, k) => ls.reduce((t, x) => t + (x[k] || 0), 0);
    const dia = d => !d ? '' : d.length >= 10 ? P.data(d) : d.split('-').reverse().join('/');
    const nome = { id: 'nome', rot: 'Município', html: m => `${lMun(m.id, m.nome)} <small>${m.uf}</small>` };
    const aConfirmar = x => `<a href="/municipio?id=${x.id}&aba=politica">a confirmar</a>${x.pref ? ` <small>eleito: ${esc(x.pref)}</small>` : ''}`;
    const quem = tem ? { id: 'cargo', rot: 'Prefeito hoje', v: x => x.cargo, html: x => !x.cargo_sit ? '—' : x.cargo ? `${esc(x.cargo)} <small>${[x.cargo_part ? lPart(x.cargo_part) : '', SITUACAO[x.cargo_sit]].filter(Boolean).join(', ')}</small>` : aConfirmar(x) }
      : { id: 'pref', rot: 'Eleito para a prefeitura', v: x => x.pref, html: x => x.pref ? `${esc(x.pref)} <small>${lPart(x.pref_part)}</small>` : '—' };
    const CSV = [{ id: 'id', rot: 'Código IBGE' }, { id: 'nome', rot: 'Município' }, { id: 'uf', rot: 'UF' }, { id: 'pop', rot: `População ${ref.ibge.pop}` }, { id: 'pib', rot: `PIB ${ref.ibge.pib} (R$)` },
      val(`Repasses ${cheio} (R$)`, 'rep'), val(`Repasses ${ref.ano} até agora (R$)`, 'rep_ano'), val(`Emendas empenhadas em ${ref.ano} (R$)`, 'emp_ano'), val(`Emendas empenhadas desde ${desdeEm} (R$)`, 'emp'),
      { id: 'bf', rot: 'Famílias no Bolsa Família' }, { id: 'mcmv', rot: 'Moradias subsidiadas' }, { id: 'mm', rot: 'Mais Médicos ocupadas' }].concat(ref.pac ? [{ id: 'pac', rot: 'Propostas no Novo PAC' }] : [], tem ? [{ id: 'cargo', rot: 'Prefeito hoje' }, { id: 'cargo_part', rot: 'Partido do prefeito' }, { id: 'cargo_part_atual', rot: 'De onde vem o partido', v: x => !x.cargo_part ? '' : ['partido na eleição; pode ter mudado', 'notícia ou ato de filiação', 'registro do TSE'][x.cargo_part_atual] },
      { id: 'cargo_sit', rot: 'Situação', v: x => x.cargo_sit === 'eleito' ? 'eleito em 2024' : SITUACAO[x.cargo_sit] || '' }, { id: 'cargo_desde', rot: 'Desde', v: x => dia(x.cargo_desde) }, { id: 'cargo_em', rot: 'Conferido em', v: x => dia(x.cargo_em) },
      { id: 'cargo_grau', rot: 'Grau de prova', v: x => x.cargo_grau || '' }, { id: 'cargo_fontes', rot: 'Fontes' }, { id: 'cargo_motivo', rot: 'Por que está a confirmar' }] : [], [{ id: 'pref', rot: 'Eleito para a prefeitura' }, { id: 'pref_part', rot: 'Partido do eleito' }, { id: 'pref_supl', rot: 'Eleição suplementar', v: x => x.pref_supl ? 'sim' : 'não' }]);

    const PREF_IDS = ['municipios', 'eleicoes'].concat(tem ? ['prefeitos_tse', 'cadsuas', 'digisus', 'diarios_municipais', 'sites_prefeituras', 'noticias_prefeitos'] : []);
    const notaPref = tem ? `Prefeito hoje: ${num(D.prefeitos.confirmados)} de ${num(D.prefeitos.municipios)} municípios confirmados por fonte com data; os outros aparecem “a confirmar”. O partido é o atual em ${num(D.prefeitos.partido_atual)} deles; nos demais, o da eleição. <a href="/sobre#prefeitos">Como é feito</a>`
      : 'O nome é o de quem foi <b>eleito</b> em 2024 ou em eleição suplementar, não de quem está no cargo hoje. <a href="/sobre#municipios">Método</a>';
    const porAno = (ls, k) => cifra(R(soma(ls, k)), k === 'rep' ? `repassados em ${cheio}` : `empenhados em emendas em ${ref.ano}`);
    // cada corte: título da lista, colunas, números do alto, nota e fontes
    const CORTES = {
      '': { h2: 'Todos os municípios', cols: [nome, qtd('População', 'pop'), val(`Repasses de ${cheio}`, 'rep'), val('Por habitante', 'hab'), val(`Emendas empenhadas em ${ref.ano}`, 'emp_ano'), val(`Emendas desde ${desdeEm}`, 'emp'), quem],
        cifras: ls => (ref.rep ? porAno(ls, 'rep') : '') + (ref.em ? porAno(ls, 'emp_ano') : ''),
        nota: `${aviso}Repasses: o que a União pagou à prefeitura e aos fundos municipais em ${cheio}, o último ano completo. Emendas: empenhos com aplicação no município em ${ref.ano}, até ${ref.em ? P.data(ref.em.ate) : '—'}. As emendas pagas já estão dentro dos repasses, então as duas colunas não se somam. ${notaPref}`, fontes: ['transferencias', 'empenhos'].concat(PREF_IDS) },
      prefeitos: { h2: 'Quem está em cada prefeitura', cols: tem ? [nome, qtd('População', 'pop'), { id: 'cargo', rot: 'Prefeito hoje', v: x => x.cargo, html: x => x.cargo ? esc(x.cargo) : x.cargo_sit ? aConfirmar(x) : '—' }, { id: 'cargo_part', rot: 'Partido', html: x => x.cargo_part ? lPart(x.cargo_part) : '—' },
          { id: 'cargo_sit', rot: 'Como chegou ao cargo', v: x => x.cargo_sit === 'eleito' ? 'Eleição de 2024' : x.cargo_sit === 'a_confirmar' ? null : P.frase((SITUACAO[x.cargo_sit] || '').toUpperCase()) || null }, { id: 'cargo_em', rot: 'Conferido em', cls: 'nw', ordem: 'desc', html: x => dia(x.cargo_em) || '—' }, { id: 'cargo_grau', rot: 'Grau de prova', html: x => x.cargo_grau || '—' }] : [nome, qtd('População', 'pop'), quem],
        cifras: ls => !tem ? '' : cifra(num(ls.filter(x => x.cargo_sit && x.cargo_sit !== 'a_confirmar').length), 'com o prefeito confirmado') + cifra(num(ls.filter(x => NO_CARGO[1][2](x.cargo_sit)).length), 'mudaram desde a eleição de 2024') + cifra(num(ls.filter(x => x.cargo_sit === 'a_confirmar').length), 'a confirmar'),
        partidos: true, nota: `${notaPref} Grau A: ato assinado no diário oficial ou matéria lida. B: dois cadastros ou mais com o mesmo nome. C: um cadastro só.`, fontes: PREF_IDS },
      repasses: { h2: 'Repasses por município', cols: [nome, qtd('População', 'pop'), val(`Repasses de ${cheio}`, 'rep'), val('Por habitante', 'hab'), val(`Repasses de ${ref.ano} até agora`, 'rep_ano'), val(`Emendas empenhadas em ${ref.ano}`, 'emp_ano')],
        cifras: ls => (ref.rep ? porAno(ls, 'rep') + (soma(ls, 'pop') ? cifra(F.inteiro(soma(ls, 'rep') / soma(ls, 'pop')), 'por habitante, na soma da lista') : '') + cifra(R(soma(ls, 'rep_ano')), `repassados em ${ref.ano} até agora`) : ''),
        nota: `${aviso}O que a União pagou à prefeitura e aos fundos municipais. ${cheio} é o último ano completo. ${F.avisoMeses(ref).replace('* ', '')} As emendas pagas já estão dentro dos repasses, então as colunas não se somam. <a href="/sobre#municipios">Método</a>`, fontes: ['transferencias', 'empenhos', 'municipios'], pais: true },
      programas: { h2: 'Programas por município', cols: [nome, qtd('População', 'pop'), qtd('Famílias no Bolsa Família', 'bf'), qtd('Moradias subsidiadas', 'mcmv'), qtd('Médicos do Mais Médicos', 'mm')].concat(ref.pac ? [qtd('Propostas no Novo PAC', 'pac')] : []),
        cifras: ls => (ref.bf ? cifra(num(soma(ls, 'bf')), 'famílias no Bolsa Família') : '') + (ref.mcmv ? cifra(num(soma(ls, 'mcmv')), 'moradias subsidiadas contratadas') : '') + (ref.mm ? cifra(num(soma(ls, 'mm')), 'vagas ocupadas no Mais Médicos') : '') + (ref.pac ? cifra(num(soma(ls, 'pac')), 'propostas no Novo PAC') : ''),
        nota: `Bolsa Família: famílias em ${ref.bf ? F.mesAno(ref.bf.meses[ref.bf.meses.length - 1]) : '—'}. Moradias: as subsidiadas do Minha Casa, Minha Vida contratadas desde 2009. Mais Médicos: vagas ocupadas. ${ref.pac ? 'Novo PAC: propostas da prefeitura selecionadas.' : 'Novo PAC: lista em leitura, entra quando estiver completa.'}`, fontes: ['bolsa_familia', 'mcmv', 'mais_medicos', 'novo_pac', 'municipios'] },
    };

    function porPartido(ls) {
      const n = {};
      ls.forEach(m => { const p = partidoDe(m); if (p && (!tem || m.cargo_sit !== 'a_confirmar')) n[p] = (n[p] || 0) + 1; });
      const xs = Object.entries(n).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'pt-BR')), topo = xs.length > 13 ? xs.slice(0, 12) : xs, resto = xs.slice(topo.length);
      return P.barras(topo.map(([p, q]) => [lPart(p), q]).concat(resto.length ? [[`Outros ${num(resto.length)} partidos`, resto.reduce((t, x) => t + x[1], 0), null, 'resto']] : []));
    }
    function lista(f) {
      const c = CORTES[f.aba], q = P.semAcento(f.q), faixa = PORTES.find(p => p[0] === f.porte), noPref = f.aba === 'prefeitos' && tem, sit = noPref && NO_CARGO.find(x => x[0] === f.prefeito);
      const ls = M.filter(m => (!f.uf || m.uf === f.uf) && (!f.regiao || regiaoDe[m.uf] === f.regiao) && (!faixa || (m.pop > faixa[2] && m.pop <= faixa[3])) && (!f.partido || partidoDe(m) === f.partido) && (!sit || sit[2](m.cargo_sit)) && (!noPref || !f.prova || m.cargo_grau === f.prova) && (!q || m.k.includes(q)));
      if (forma !== f.aba) {
        corpo.innerHTML = `<section class="bloco bloco--cifras" aria-label="Soma da lista"><div class="cifras cifras--faixa" id="cif"></div></section>
          <section class="bloco"><div class="${c.partidos ? 'lado-a-lado' : ''}"><div><div class="bloco__top"><h2>${c.h2}</h2></div><div id="t"></div></div>${c.partidos ? '<div><h2>Prefeituras por partido</h2><p class="bloco__sub">Com os filtros do alto.</p><div id="porPart"></div></div>' : ''}</div>
          <p class="nota">${c.nota}</p>${F.fontes(ref, c.fontes)}</section>${c.pais ? pais() : ''}`;
        tab = null;
      }
      document.getElementById('cif').innerHTML = cifra(num(ls.length), ls.length === 1 ? 'município' : 'municípios') + cifra(num(soma(ls, 'pop')), `habitantes em ${ref.ibge.pop}`) + c.cifras(ls);
      if (c.partidos) document.getElementById('porPart').innerHTML = ls.length ? porPartido(ls) : '';
      if (tab) tab.redesenhar(ls);
      else {
        tab = P.tabela('#t', { linhas: ls, colunas: c.cols, csvColunas: CSV, nomeCsv: 'municipios' + (f.aba ? '_' + f.aba : ''), ordenar: 'pop', dir: 'desc', limite: c.partidos ? 30 : 50, passo: 200, vazio: 'Nenhum município com estes filtros.', contagem: n => `${num(n)} ${n === 1 ? 'município' : 'municípios'}` });
        if (c.pais) tabelasPais();
      }
      forma = f.aba;
    }
    // o país inteiro, abaixo da lista de repasses: não depende dos filtros
    const n = D.nacional && D.nacional.repasses;
    const pais = () => `${n ? `<section class="bloco" id="destino"><div class="bloco__top"><h2>No país: para onde a União transferiu dinheiro</h2><span class="contagem">valores pagos, em reais de cada ano</span></div><div id="tDest"></div>
        <p class="nota">“Entidades e empresas com endereço em um município”: subsídios, universidades, organizações sociais e outros. Não entram na conta de nenhuma prefeitura. “Sem destino informado”: o arquivo não diz estado nem município. ${F.avisoMeses(ref)}</p>${fonte(ref.fontes.transferencias)}</section>` : ''}
      ${D.sem_municipio.length ? `<section class="bloco"><div class="bloco__top"><h2>No país: emendas com e sem município</h2></div><p class="bloco__sub">Parte do dinheiro das emendas não chega a um município na fonte: vai para o estado, para vários municípios, para o país inteiro ou aparece sem destino. O painel mostra essa parte à parte, em vez de distribuir por estimativa.</p><div id="tSem"></div>
        <p class="nota">Soma das notas de empenho por ano da emenda, sem descontar as anuladas: fica um pouco acima do empenhado no <a href="/emendas">painel de emendas</a>. <a href="/emendas?aba=municipios">Ver por município</a></p>${fonte(ref.fontes.empenhos)}</section>` : ''}`;
    function tabelasPais() {
      if (n) {
        const ROT = { M: 'Prefeituras e fundos municipais', E: 'Governos estaduais e do Distrito Federal', O: 'Entidades e empresas com endereço em um município', N: 'Sem destino informado' };
        P.tabela('#tDest', { linhas: ['M', 'E', 'O', 'N'].map(d => Object.assign({ rot: ROT[d] }, Object.fromEntries(n.anos.map(a => ['a' + a, (n.por_destino.find(x => x[0] === a && x[1] === d) || [])[2] || 0])))), nomeCsv: 'repasses_por_destino', semOrdem: true, limite: 10,
          colunas: [{ id: 'rot', rot: 'Quem recebeu' }].concat(n.anos.map(a => val(a + (ref.rep.incompletos.some(m => Math.floor(m / 100) === a) ? '*' : ''), 'a' + a, { html: x => R(x['a' + a]) }))) });
      }
      if (D.sem_municipio.length) P.tabela('#tSem', { linhas: D.sem_municipio.map(([ano, tot, sem]) => ({ ano, tot, com: tot - sem, sem, p: tot ? 100 * sem / tot : null })), nomeCsv: 'emendas_sem_municipio', ordenar: 'ano', dir: 'desc', limite: 10,
        colunas: [{ id: 'ano', rot: 'Ano da emenda', ordem: 'desc' }, val('Empenhado', 'tot', { html: x => R(x.tot) }), val('Com município', 'com', { html: x => R(x.com) }), val('Sem município', 'sem', { html: x => R(x.sem) }), { id: 'p', rot: 'Parte sem município', cls: 'n', html: x => P.pct(x.p), csv: x => reaisCsv(x.p) }] });
    }
    const valores = () => Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()]));
    const desenha = () => {
      const f = valores();
      titulo(f.aba);
      form.querySelectorAll('[data-so]').forEach(c => { c.hidden = !tem || c.dataset.so !== f.aba; });
      lista(f);
    };
    // "Prefeito hoje" e "Grau de prova" só existem na aba Prefeitos: ao sair dela, saem também da URL
    const muda = () => { if (form.elements.aba.value !== 'prefeitos') ['prefeito', 'prova'].forEach(k => { form.elements[k].value = ''; }); P.params(valores()); desenha(); };
    form.oninput = form.onchange = muda;
    form.onsubmit = ev => ev.preventDefault();
    P.aoTrocarAba(aba => { form.elements.aba.value = aba in ABAS ? aba : ''; muda(); });
    document.getElementById('limpa').onclick = () => { Object.keys(PADRAO).forEach(k => { if (k !== 'aba') form.elements[k].value = ''; }); muda(); };
    desenha();
    P.irParaAncora();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
