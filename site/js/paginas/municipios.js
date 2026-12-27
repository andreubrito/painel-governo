/* Municípios em quatro cortes (?aba=): todos, prefeitos, repasses da União e programas federais. Os filtros valem em todos, ficam
   na URL e também nos gráficos: tocar numa barra filtra a lista, tocar de novo tira o filtro. Cada nome abre a ficha.
   O mapa mostra uma medida por vez (?medida=), e os gráficos e as listas em volta dele acompanham a medida.
   Os dados vêm em duas partes (recortes/municipios.py): com a primeira, a página já desenha a frase, o mapa e os gráficos de emendas,
   repasses e população; a lista, os outros cortes e as outras medidas esperam a segunda. */
(function () {
  'use strict';
  const { esc, json, num, reaisCsv, lPart, lMun, fonte, UFS } = P;
  const { val, qtd } = F, { R, n, pc, fx, q, trilho, part, plural } = Q;
  const PADRAO = { uf: '', regiao: '', porte: '', partido: '', prefeito: '', prova: '', q: '', aba: '' };
  const PORTES = [['1', 'Até 10 mil', 0, 1e4], ['2', '10 mil a 50 mil', 1e4, 5e4], ['3', '50 mil a 100 mil', 5e4, 1e5], ['4', '100 mil a 500 mil', 1e5, 5e5], ['5', 'Mais de 500 mil', 5e5, Infinity]];
  // situação de quem está no cargo (recortes/prefeitos.py); a lista usa a forma curta
  const SITUACAO = { eleito: '', suplementar: 'eleição suplementar', vice: 'vice que assumiu', vice_exercicio: 'vice em exercício', interino: 'interino', outro: 'assumiu depois', a_confirmar: 'a confirmar' };
  const NO_CARGO = [['eleito', 'Quem foi eleito em 2024', s => s === 'eleito'], ['mudou', 'Mudou desde a eleição de 2024', s => !!s && s !== 'eleito' && s !== 'a_confirmar'],
    ['temporario', 'Vice em exercício ou interino', s => s === 'vice_exercicio' || s === 'interino'], ['confirmar', 'A confirmar', s => s === 'a_confirmar']];
  // como o nome foi conferido (tratamento/prefeitos.py): do mais forte para o mais fraco
  const PROVA = [['A', 'Ato assinado no diário oficial ou matéria lida', 'ato ou matéria'], ['B', 'Dois cadastros ou mais com o mesmo nome', 'dois cadastros'], ['C', 'Um cadastro só', 'um cadastro']];
  const REGIOES = ['Norte', 'Nordeste', 'Sudeste', 'Sul', 'Centro-Oeste'];
  const ABAS = {
    '': ['Municípios', 'Todos os municípios no mapa e na lista: emendas, repasses da União, PIB, IDH, renda e quem está na prefeitura. Cada nome abre a ficha.'],
    prefeitos: ['Prefeitos', 'Quem está no cargo hoje em cada prefeitura, o partido e como o nome foi conferido.'],
    repasses: ['Repasses da União', 'O que a União pagou a cada prefeitura e aos fundos municipais, e para onde foi o dinheiro no país.'],
    programas: ['Programas federais', 'Bolsa Família, Minha Casa, Minha Vida, Mais Médicos e Novo PAC em cada município.'],
  };
  const BRASILIA = '5300108', SEM_PREFEITURA = [BRASILIA, '2605459'];   // Brasília e Fernando de Noronha são administrados pelo Governo do Distrito Federal e pelo de Pernambuco
  const cidades = k => `${num(k)} ${k === 1 ? 'município' : 'municípios'}`, reais0 = v => 'R$\u00a0' + num(Math.round(v));
  // "213,4 milhões", "8,9 mil", "640"
  const curto = v => v >= 1e6 ? `${n(v / 1e6, 1)} ${v >= 2e6 ? 'milhões' : 'milhão'}` : v >= 1e4 ? `${n(v / 1e3, v >= 1e5 ? 0 : 1)} mil` : num(v);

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
    // só espera pela segunda parte, antes de desenhar, quem pede um filtro, um corte ou uma medida que está nela
    const COM_A_PRIMEIRA = ['', 'emendas', 'repasses', 'populacao'], ja = !pedida && !P.VOLTANDO && !['partido', 'prefeito', 'prova'].some(k => P.param(k)) && COM_A_PRIMEIRA.includes(P.param('medida', ''));
    let D, ref, resto, inteira = false;
    try { [D, ref, resto] = await Promise.all([json('municipios_1.json'), json('municipios_ref.json'), ja ? null : json('municipios_2.json')]); } catch (e) { P.falha(el, e, 'os municípios'); return; }
    const regiaoDe = Object.fromEntries(D.estados), M = D.colunas[0].map(() => ({}));
    const junta = X => X.campos.forEach((c, j) => X.colunas[j].forEach((v, i) => { M[i][c] = v; }));
    junta(D);
    M.forEach(o => { const hab = v => v && o.pop ? v / o.pop : null; Object.assign(o, { k: P.semAcento(o.nome), reg: regiaoDe[o.uf], hab: o.id === BRASILIA ? null : hab(o.rep), ehab: hab(o.emp_ano) }); });
    const tem = !!D.prefeitos;          // sem a conferência de quem está no cargo, a lista mostra só o eleito
    const partidoDe = m => tem ? m.cargo_part : m.pref_part;
    // os anos vêm do dado publicado, não do calendário: em janeiro, o último ano com repasse e com emenda ainda é o que terminou
    const cheio = ref.rep ? ref.rep.ano_cheio : ref.ano - 1, anoRep = (ref.rep && ref.rep.ano) || ref.ano, parcial = anoRep > cheio;
    const anoEm = (ref.em && ref.em.ano) || ref.ano, desdeEm = ref.em ? ref.em.anos[0] : 2023;
    const faltam = [!ref.rep && 'os repasses', !ref.em && 'as emendas'].filter(Boolean).join(' e ');
    const aviso = faltam ? `<b>Nesta atualização faltam ${faltam}</b>: a fonte não respondeu. Veja a <a href="/dados">saúde dos dados</a>. ` : '';
    el.innerHTML = `<form class="filtros" id="f">
        <label class="campo"><span>Estado</span><select class="sel" name="uf"><option value="">Todos</option>${Object.entries(UFS).map(([s, x]) => `<option value="${s}">${x}</option>`).join('')}</select></label>
        <label class="campo"><span>Região</span><select class="sel" name="regiao"><option value="">Todas</option>${REGIOES.map(r => `<option>${r}</option>`).join('')}</select></label>
        <label class="campo"><span>População</span><select class="sel" name="porte"><option value="">Todas</option>${PORTES.map(([v, r]) => `<option value="${v}">${r}</option>`).join('')}</select></label>
        <label class="campo"><span>${tem ? 'Partido do prefeito' : 'Partido do eleito'}</span><select class="sel" name="partido" disabled><option value="">Todos</option></select></label>
        <label class="campo" data-so="prefeitos"><span>Prefeito hoje</span><select class="sel" name="prefeito"><option value="">Todos</option>${NO_CARGO.map(([v, r]) => `<option value="${v}">${r}</option>`).join('')}</select></label>
        <label class="campo" data-so="prefeitos"><span>Como foi conferido</span><select class="sel" name="prova"><option value="">Todos</option>${PROVA.map(([v, r]) => `<option value="${v}">${r}</option>`).join('')}</select></label>
        <label class="campo campo--larga sempre" style="flex:1 1 200px"><span>Município</span><input class="inp" name="q" type="search" placeholder="Nome da cidade"></label>
        <input type="hidden" name="aba"><button class="lnk" type="button" id="limpa">Limpar filtros</button>
      </form>
      <div id="corpo"></div>`;
    const form = document.getElementById('f'), corpo = document.getElementById('corpo');
    // com a segunda parte, o filtro de partido ganha as opções
    function completa(X) {
      junta(X); inteira = true;
      const s = form.elements.partido, partidos = [...new Set(M.map(partidoDe).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'pt-BR'));
      s.insertAdjacentHTML('beforeend', partidos.map(p => `<option value="${esc(p)}">${esc(part(p))}</option>`).join('')); s.disabled = false;
    }
    if (resto) completa(resto);
    Object.keys(PADRAO).forEach(k => { form.elements[k].value = P.param(k, PADRAO[k]); });
    const conta = P.filtros(form);
    let tab, forma = null, f = {}, desenhado;
    const soma = (ls, k) => ls.reduce((t, x) => t + (x[k] || 0), 0), hab = (ls, k) => { const l = /^(rep|emp)/.test(k) ? ls.filter(m => m.id !== BRASILIA) : ls, p = soma(l, 'pop'); return p ? soma(l, k) / p : 0; };
    const dia = d => !d ? '' : d.length >= 10 ? P.data(d) : d.split('-').reverse().join('/');
    const comUf = m => `<span class="com-band">${P.bandeira(m.uf, 'band--fio')}<span>${lMun(m.id, m.nome)} <small>${m.uf}</small></span></span>`;
    const nome = { id: 'nome', rot: 'Município', html: comUf };
    const aConfirmar = x => `<a href="/municipio?id=${x.id}&aba=politica">A confirmar</a>${x.pref ? `<span class="sub">eleito: ${esc(x.pref)}</span>` : ''}`;
    const semPref = x => SEM_PREFEITURA.includes(x.id) ? '<span class="nada">Não tem prefeitura</span>' : '—';
    // na lista do celular, sem traço solto: quem está no cargo, quem foi eleito ou o que falta saber
    const semNome = x => SEM_PREFEITURA.includes(x.id) ? 'não tem prefeitura' : x.pref ? `eleito: ${esc(x.pref)}` : tem ? 'prefeito a confirmar' : '';
    const quem = tem ? { id: 'cargo', rot: 'Prefeito hoje', v: x => x.cargo, html: x => !x.cargo_sit ? semPref(x) : x.cargo ? `${esc(x.cargo)}<span class="sub">${[x.cargo_part ? lPart(x.cargo_part, part(x.cargo_part)) : '', SITUACAO[x.cargo_sit]].filter(Boolean).join(', ')}</span>` : aConfirmar(x) }
      : { id: 'pref', rot: 'Eleito para a prefeitura', v: x => x.pref, html: x => x.pref ? `${esc(x.pref)}<span class="sub">${lPart(x.pref_part, part(x.pref_part))}</span>` : '—' };
    // valor em cima e a mesma conta por habitante embaixo
    const comHab = (rot, id) => ({ id, rot, cls: 'n', ordem: 'desc', v: x => x[id], html: x => `${R(x[id])}${x[id] && x.pop && !(id === 'rep' && x.id === BRASILIA) ? `<span class="sub">${reais0(x[id] / x.pop)} por habitante</span>` : ''}` });
    const taxa = (rot, id, por, txt) => ({ id, rot, cls: 'n', ordem: 'desc', v: x => x[id], html: x => `${num(x[id])}${x[id] && x.pop ? `<span class="sub">${n(por * x[id] / x.pop, por * x[id] / x.pop < 10 ? 1 : 0)} ${txt}</span>` : ''}` });
    const perf = ref.perfil, dec = v => v == null ? '' : String(v).replace('.', ',');
    const CSV = [{ id: 'id', rot: 'Código IBGE' }, { id: 'nome', rot: 'Município' }, { id: 'uf', rot: 'UF' }, { id: 'pop', rot: `População ${ref.ibge.pop}` }, { id: 'pib', rot: `PIB ${ref.ibge.pib} (R$)` },
      val(`Repasses ${cheio} (R$)`, 'rep'), parcial && val(`Repasses ${anoRep} até agora (R$)`, 'rep_ano'), val(`Emendas de ${anoEm}, empenhado (R$)`, 'emp_ano'), val(`Emendas desde ${desdeEm}, empenhado (R$)`, 'emp'),
      { id: 'pib_hab', rot: `PIB por habitante ${ref.ibge.pib} (R$)` }, ...(perf ? [{ id: 'idh', rot: `IDH ${perf.idh[perf.idh.length - 1]}`, csv: x => dec(x.idh) }, { id: 'idade', rot: `Idade mediana ${perf.censo}` }, { id: 'renda', rot: `Renda por pessoa ${perf.censo} (R$ por mês)` }, { id: 'esgoto', rot: `Moradores com esgoto na rede ${perf.censo} (%)`, csv: x => dec(x.esgoto) }] : []),
      { id: 'bf', rot: 'Famílias no Bolsa Família' }, { id: 'mcmv', rot: 'Moradias subsidiadas' }, { id: 'mm', rot: 'Mais Médicos ocupadas' }].filter(Boolean).concat(ref.pac ? [{ id: 'pac', rot: 'Propostas no Novo PAC' }] : [], tem ? [{ id: 'cargo', rot: 'Prefeito hoje' }, { id: 'cargo_part', rot: 'Partido do prefeito' }, { id: 'cargo_part_atual', rot: 'De onde vem o partido', v: x => !x.cargo_part ? '' : ['partido na eleição; pode ter mudado', 'notícia ou ato de filiação', 'registro do TSE'][x.cargo_part_atual] },
      { id: 'cargo_sit', rot: 'Situação', v: x => x.cargo_sit === 'eleito' ? 'eleito em 2024' : SITUACAO[x.cargo_sit] || '' }, { id: 'cargo_desde', rot: 'Desde', v: x => dia(x.cargo_desde) }, { id: 'cargo_em', rot: 'Conferido em', v: x => dia(x.cargo_em) },
      { id: 'cargo_grau', rot: 'Como foi conferido', v: x => (PROVA.find(p => p[0] === x.cargo_grau) || [])[1] || '' }, { id: 'cargo_fontes', rot: 'Fontes' }, { id: 'cargo_motivo', rot: 'Por que está a confirmar' }] : [], [{ id: 'pref', rot: 'Eleito para a prefeitura' }, { id: 'pref_part', rot: 'Partido do eleito' }, { id: 'pref_supl', rot: 'Eleição suplementar', v: x => x.pref_supl ? 'sim' : 'não' }]);

    // ---------- gráficos que filtram: cada um conta o recorte dos outros filtros e marca o seu ----------
    const passa = {
      uf: m => !f.uf || m.uf === f.uf, regiao: m => !f.regiao || m.reg === f.regiao, porte: m => { const p = PORTES.find(x => x[0] === f.porte); return !p || (m.pop > p[2] && m.pop <= p[3]); },
      partido: m => !f.partido || partidoDe(m) === f.partido, prefeito: m => { const s = f.aba === 'prefeitos' && tem && NO_CARGO.find(x => x[0] === f.prefeito); return !s || s[2](m.cargo_sit); },
      prova: m => f.aba !== 'prefeitos' || !tem || !f.prova || m.cargo_grau === f.prova, q: m => !f.q || m.k.includes(P.semAcento(f.q)),
    };
    const sem = (...ks) => M.filter(m => Object.entries(passa).every(([k, ok]) => ks.includes(k) || ok(m)));
    // linhas = [valor do filtro, rótulo, explicação, texto do valor, tamanho da barra]
    const barras = (campo, linhas) => { const mx = Math.max(...linhas.map(l => l[4]), 1e-9); return `<ol class="bh">${linhas.map(([v, rot, peq, txt, t]) => `<li><button type="button" class="pp" data-f="${campo}" data-v="${esc(v)}" aria-pressed="${f[campo] === v}"><span>${rot}${peq ? ` <small>${peq}</small>` : ''}</span><b>${txt}</b>${trilho(t, mx)}</button></li>`).join('')}</ol>`; };
    // g = { txt: ls => valor escrito, v: ls => tamanho da barra, peq: ls => explicação }
    const porPorte = g => { const l = sem('porte'); return barras('porte', PORTES.map(([v, rot, a, b]) => { const ls = l.filter(m => m.pop > a && m.pop <= b); return [v, rot, g.peq(ls, l), g.txt(ls), g.v(ls)]; })); };
    // as cinco regiões; com região ou estado escolhido, os estados dela
    const lugar = () => f.regiao || (f.uf && regiaoDe[f.uf]) || '';
    function porLugar(g) {
      const r = lugar(), l = sem('uf', 'regiao');
      if (!r) return barras('regiao', REGIOES.map(x => { const ls = l.filter(m => m.reg === x); return [x, x, g.peq(ls, l), g.txt(ls), g.v(ls)]; }));
      const doR = l.filter(m => m.reg === r);
      return barras('uf', Object.keys(UFS).filter(s => regiaoDe[s] === r).map(s => { const ls = l.filter(m => m.uf === s); return [s, `<span class="com-band">${P.bandeira(s, 'band--fio')}<span>${esc(UFS[s])}</span></span>`, g.peq(ls, doR), g.txt(ls), g.v(ls)]; }).sort((a, b) => b[4] - a[4]));
    }
    const titLugar = (t = 'Por região') => lugar() ? `${t.replace(/por região/i, m => m[0] === 'P' ? 'Por estado' : 'por estado')}, ${esc(lugar())}` : t;
    const parteHab = (ls, l) => { const t = soma(l, 'pop'); return ls.length && t ? `${pc(100 * soma(ls, 'pop') / t, 0)} dos habitantes` : ''; };
    // os primeiros da lista filtrada numa medida; com poucos municípios a própria lista basta
    const sete = (ls, v, fmt, crescente, zero) => { const l = ls.filter(m => v(m) > 0 || (zero && v(m) === 0)); return l.length < 10 ? '' : Q.bh(l.sort((a, b) => (crescente ? v(a) - v(b) : v(b) - v(a)) || b.pop - a.pop).slice(0, 7).map(m => [`${lMun(m.id, m.nome)} <span class="nada">${m.uf}</span>`, fmt(v(m)), v(m)])); };

    // ---------- o mapa e o que o acompanha, uma medida por vez ----------
    /* rot = o botão; tit = o nome da medida; nota = o que ela é; v = o valor da cidade; f = como se escreve; g = o valor de um
       grupo de cidades (gf, se escreve de outro jeito) e de = como ele foi feito; mais e menos = os títulos das duas listas;
       total = [título, valor, formato] da terceira, ou faixas = os limites que dividem as cidades nela; casas = a menor casa
       dos limites do mapa; zero = o zero é um valor, não falta do dado; int = só números inteiros; em = a unidade, na legenda; col = o título da coluna na lista */
    const TOTAL = 'A soma das cidades dividida pelos habitantes', MEIO = 'O valor da cidade do meio de cada grupo', maior = m => m.pop > 1e5;
    const meio = k => ls => { const v = ls.map(m => m[k]).filter(x => x != null); return v.length ? Q.mediana(v) : 0; }, taxaDe = (k, por) => ({ v: m => m[k] && m.pop ? por * m[k] / m.pop : null, g: ls => por * hab(ls, k) });
    const pibDe = ls => { const l = ls.filter(m => m.pib && m.pib_hab); return l.length ? soma(l, 'pib') / l.reduce((t, m) => t + m.pib / m.pib_hab, 0) : 0; };
    const MED = Object.fromEntries([
      ref.em && ['emendas', { rot: 'Emendas', tit: 'Emendas por habitante', nota: `Emendas dos orçamentos de ${desdeEm} a ${anoEm} empenhadas na cidade, divididas pelos habitantes`, v: m => m.pop && m.id !== BRASILIA ? (m.emp || 0) / m.pop : null, g: ls => hab(ls, 'emp'), f: reais0, em: 'Em reais por habitante. ', de: TOTAL, mais: 'Mais emendas por habitante', menos: 'Menos emendas por habitante', sub: `De ${desdeEm} a ${anoEm}, empenhado`, total: ['Mais emendas no total', m => m.emp, R] }],
      ref.rep && ['repasses', { rot: 'Repasses', tit: 'Repasses por habitante', nota: `O que a União pagou à prefeitura e aos fundos municipais em ${cheio}, dividido pelos habitantes`, v: m => m.hab, g: ls => hab(ls, 'rep'), f: reais0, em: 'Em reais por habitante. ', de: TOTAL, mais: 'Mais repasses por habitante', menos: 'Menos repasses por habitante', sub: `Pago à prefeitura em ${cheio}`, total: ['Mais repasses no total', m => m.rep, R] }],
      ref.bf && ['bolsa', { rot: 'Bolsa Família', tit: 'Famílias no Bolsa Família por mil habitantes', nota: `Famílias atendidas em ${F.mesAno(ref.bf.meses[ref.bf.meses.length - 1])} para cada mil habitantes`, ...taxaDe('bf', 1e3), f: v => n(v, 0), em: 'Famílias por mil habitantes. ', de: TOTAL, mais: 'Mais famílias por mil habitantes', menos: 'Menos famílias por mil habitantes', sub: 'Bolsa Família', total: ['Mais famílias no total', m => m.bf, num], col: 'Bolsa Família, por mil hab.' }],
      ['pib', { rot: 'PIB', tit: 'PIB por habitante', nota: `Tudo o que se produziu em ${ref.ibge.pib}, dividido pela população. Não é a renda de quem mora ali`, v: m => m.pib_hab, g: pibDe, f: reais0, em: 'Em reais por habitante. ', de: TOTAL, mais: 'PIB por habitante mais alto', menos: 'PIB por habitante mais baixo', sub: `Em ${ref.ibge.pib}`, faixas: [1e4, 2e4, 4e4, 8e4], col: `PIB por habitante, ${ref.ibge.pib}` }],
      perf && ['idh', { rot: 'IDH', tit: 'IDH municipal', nota: `De 0 a 1, junta escola, tempo de vida e renda. O de ${perf.idh[perf.idh.length - 1]} é o último publicado por cidade`, v: m => m.idh, g: meio('idh'), f: v => n(v, 3), de: MEIO, mais: 'IDH mais alto', menos: 'IDH mais baixo', sub: `Em ${perf.idh[perf.idh.length - 1]}`, faixas: [.5, .6, .7, .8], nomes: ['Muito baixo', 'Baixo', 'Médio', 'Alto', 'Muito alto'], casas: -3, col: `IDH, ${perf.idh[perf.idh.length - 1]}` }],
      perf && ['renda', { rot: 'Renda por pessoa', tit: 'Renda por pessoa', nota: `Rendimento de todos em casa, por mês, dividido pelos moradores: a média, no Censo de ${perf.censo}`, v: m => m.renda, g: meio('renda'), f: reais0, em: 'Em reais por mês. ', de: MEIO, mais: 'Renda mais alta', menos: 'Renda mais baixa', sub: `Por pessoa e por mês, em ${perf.censo}`, faixas: [500, 1000, 1500, 2000], col: `Renda por pessoa, ${perf.censo}` }],
      perf && ['idade', { rot: 'Idade', tit: 'Idade mediana', nota: `Metade dos moradores tem menos que essa idade e metade tem mais, no Censo de ${perf.censo}`, v: m => m.idade, g: meio('idade'), f: v => `${n(v, v % 1 ? 1 : 0)} anos`, em: 'Em anos. ', int: 1, de: MEIO, mais: 'População mais velha', menos: 'População mais jovem', sub: `Idade mediana em ${perf.censo}`, faixas: [25, 30, 35, 40], col: `Idade mediana, ${perf.censo}` }],
      perf && ['esgoto', { rot: 'Esgoto na rede', tit: 'Moradores com esgoto na rede', nota: `Parte dos moradores em casa ligada à rede de esgoto, no Censo de ${perf.censo}`, v: m => m.esgoto, g: meio('esgoto'), f: v => pc(v, 0), em: 'Parte dos moradores. ', de: MEIO, mais: 'Mais esgoto na rede', menos: 'Menos esgoto na rede', so: maior, sub: `Parte dos moradores, em ${perf.censo}`, faixas: [20, 40, 60, 80], zero: 1, col: `Esgoto na rede, ${perf.censo}` }],
      ref.mcmv && ['moradias', { rot: 'Minha Casa, Minha Vida', tit: 'Moradias subsidiadas por mil habitantes', nota: 'Moradias subsidiadas do Minha Casa, Minha Vida contratadas desde 2009, para cada mil habitantes', ...taxaDe('mcmv', 1e3), f: v => n(v, 1), em: 'Moradias por mil habitantes. ', de: TOTAL, mais: 'Mais moradias por mil habitantes', total: ['Mais moradias no total', m => m.mcmv, num] }],
      ref.mm && ['medicos', { rot: 'Mais Médicos', tit: 'Médicos do programa por 10 mil habitantes', nota: 'Vagas ocupadas no Mais Médicos, para cada 10 mil habitantes', ...taxaDe('mm', 1e4), f: v => n(v, 1), em: 'Médicos por 10 mil habitantes. ', de: TOTAL, mais: 'Mais médicos por 10 mil habitantes', total: ['Mais médicos no total', m => m.mm, num] }],
      ref.pac && ['pac', { rot: 'Novo PAC', tit: 'Propostas no Novo PAC', nota: 'Propostas da prefeitura selecionadas no Novo PAC', v: m => m.pac, g: ls => ls.length ? soma(ls, 'pac') / ls.length : 0, f: v => n(v, v % 1 ? 1 : 0), em: 'Propostas por cidade. ', de: 'Propostas por prefeitura, em média', mais: 'Mais propostas no Novo PAC' }],
      ['populacao', { rot: 'População', tit: 'População', nota: `Habitantes, na estimativa do IBGE de ${ref.ibge.pop}`, v: m => m.pop, g: ls => ls.length, f: num, em: 'Habitantes. ', peq: parteHab, de: 'Municípios e a parte dos habitantes', mais: 'As mais populosas', menos: 'As menos populosas', sub: `Habitantes em ${ref.ibge.pop}`, faixas: [1e4, 5e4, 1e5, 5e5] }],
    ].filter(Boolean));
    const NO_MAPA = { '': ['emendas', 'repasses', 'bolsa', 'pib', 'idh', 'renda', 'idade', 'esgoto', 'populacao'], repasses: ['repasses'], programas: ['bolsa', 'moradias', 'medicos', 'pac'] };
    const medidas = () => (NO_MAPA[f.aba] || []).filter(k => MED[k]), qual = () => { const l = medidas(), k = P.param('medida', ''); return l.includes(k) ? k : l[0]; };
    const grupo = X => ({ txt: ls => ls.length ? X.f(X.g(ls)) : '—', v: X.g, peq: X.peq || (ls => cidades(ls.length)) });
    const PID = new Map(M.map(m => [m.id, m]));
    // as cinco faixas do mapa; com poucas cidades, valem as do país
    function faixas(ls, X) {
      const v = ls.map(X.v).filter(x => x > 0), poucas = v.length < 25, lim = Q.cinco(poucas ? M.map(X.v) : v, X.casas);
      return { lim, poucas, tom: x => lim.filter(y => x >= y).length };
    }
    // o desenho das cidades da lista: tom(m) e dica(m) de cada uma. Quem os filtros deixam de fora perde a cor
    const desenho = (ls, tit, tom, dica) => () => {
      const dentro = new Set(ls.map(m => m.id)), onde = f.uf ? P.deUf(f.uf) : f.regiao ? `da região ${f.regiao}` : 'do Brasil';
      return B.desenha({ cx: document.getElementById('mapaM'), uf: f.uf, ufs: f.regiao ? Object.keys(UFS).filter(s => regiaoDe[s] === f.regiao) : null, uf_de: i => (PID.get(i) || {}).uf, marca: ls.length <= 40 ? ls.map(m => m.id) : null, rotulo: `Mapa ${onde} por município: ${tit}`,
        tom: i => dentro.has(i) ? tom(PID.get(i)) : null, dica: i => { const m = PID.get(i); return m && `<b>${esc(m.nome)}</b> ${m.uf}<br>${dica(m)}${num(m.pop)} habitantes`; },
        endereco: s => { const u = new URLSearchParams(location.search); u.set('uf', s); return '?' + u; }, escolhe: s => { form.elements.uf.value = s; muda(); }, desenhadas: ids => { document.getElementById('mapaFora').textContent = F.foraDoMapa(ls, ids); } });
    };
    const lugarMapa = () => f.uf ? `, ${esc(UFS[f.uf])}` : f.regiao ? `, ${esc(f.regiao)}` : '', peDoMapa = () => `${Q.naTela(f.uf ? `Clique em uma cidade para abrir a ficha.${f.uf === 'PE' ? ' Fernando de Noronha aparece ampliada e fora de escala.' : ''}` : 'Clique em um estado para ver só as cidades dele.')} <span id="mapaFora"></span></p>
        ${f.uf ? `<div class="pe"><button type="button" class="ver" data-pais>Ver o país inteiro</button><a class="ver" href="/estado?uf=${f.uf}">Página ${P.deUf(f.uf)}</a></div>` : ''}`;
    let pinta = null;
    function bloco(ls, tipo = 'g') {
      const ks = medidas(), k = qual(), X = MED[k], { lim, poucas, tom } = faixas(ls, X), vazio = x => x == null || (!x && !X.zero);
      const botao = ks.length > 1 ? `<div class="ord rola" role="group" aria-label="O que o mapa mostra">${ks.map(x => `<button type="button" data-med="${x}" aria-pressed="${x === k}">${MED[x].rot}</button>`).join('')}</div>` : '';
      pinta = desenho(ls, X.tit, m => vazio(X.v(m)) ? 'x' : tom(X.v(m)), m => k === 'populacao' ? '' : `${X.tit}: ${vazio(X.v(m)) ? 'sem registro' : X.f(X.v(m))}<br>`);
      return q(tipo, X.tit + lugarMapa(), `${X.nota}.`, `${botao}<div class="mapa-m" id="mapaM"></div>
        <div class="escala-cx">${Q.legCinco(lim, v => X.f(v).replace(/^R\$\s| anos$/g, ''), { barra: 1, int: X.int })}<p>${X.em || ''}Cada tom tem um quinto dos municípios ${poucas ? 'do país' : 'da lista'}. ${peDoMapa()}</div>`);
    }
    // quem governa: sem partido escolhido, a situação de cada prefeitura; com um partido, onde ele governa e, em tom mais claro,
    // onde ele elegeu o prefeito e ainda não se conferiu quem está no cargo (sem isso, o partido sumiria de estados inteiros)
    const aConfirmarDe = () => !f.partido || !tem ? [] : sem('partido', 'prova', 'prefeito').filter(m => m.cargo_sit === 'a_confirmar' && m.pref_part === f.partido);
    function governo(ls) {
      const p = f.partido, falta = aConfirmarDe(), faltam = new Set(falta), sit = m => tem ? m.cargo_sit : m.pref && 'eleito', cor = [['1', 'A confirmar'], ['3', 'Eleito em 2024, conferido'], ['5', 'Mudou desde a eleição']];
      pinta = desenho(ls.concat(falta), p ? `prefeituras ${Q.doPart(p)}` : 'o prefeito de hoje', m => !sit(m) ? 'x' : p ? (faltam.has(m) ? 2 : 4) : sit(m) === 'a_confirmar' ? 0 : sit(m) === 'eleito' ? 2 : 4,
        m => SEM_PREFEITURA.includes(m.id) ? 'Não tem prefeitura<br>' : tem && !m.cargo ? `Prefeito a confirmar${m.pref ? `<br>Eleito em 2024: ${esc(m.pref)}, ${esc(part(m.pref_part))}` : ''}<br>` : `${[esc(tem ? m.cargo : m.pref), esc(part(partidoDe(m))), tem && SITUACAO[m.cargo_sit]].filter(Boolean).join(', ')}<br>`);
      return q(f.uf ? 'i' : 'g', (p ? `Prefeituras ${esc(Q.doPart(p))}` : 'O prefeito de hoje, cidade por cidade') + lugarMapa(), p ? (tem ? 'O prefeito de hoje, onde já foi conferido, e o eleito em 2024 nas demais' : 'Pelo partido de quem foi eleito') : 'Escolha um partido para ver onde ele governa', `<div class="mapa-m" id="mapaM"></div>
        <div class="escala-cx"><div class="leg2">${(p ? [['5', tem ? `Prefeito ${esc(Q.doPart(p))}, conferido` : `Eleito ${esc(Q.peloPart(p))}`], tem && ['3', `Eleito ${esc(Q.peloPart(p))} em 2024, a confirmar`]].filter(Boolean) : tem ? cor : [['3', 'Prefeito eleito']]).map(([c, r]) => `<span><i style="background:var(--mapa-${c})"></i>${r}</span>`).join('')}</div><p>${peDoMapa()}</div>`);
    }
    // o mapa e, em volta dele, a mesma medida por região (ou estado), por tamanho de cidade, nos extremos e no total (ou quantas
    // cidades há em cada faixa). O país divide a linha com os gráficos; um estado sozinho ocupa a largura toda, e eles vêm embaixo
    function explora(ls) {
      const X = MED[qual()], g = grupo(X), lista = (tipo, t, sub, v, fmt, de = ls, crescente) => { const l = sete(de, v, fmt, crescente, X.zero); return l && q(tipo, t, sub, l); }, a = X.faixas, ate = x => X.f(X.int ? x - 1 : x), corta = a && a.map((x, i) => i ? `${X.f(a[i - 1]).replace(' anos', '')} a ${ate(x)}` : `Até ${ate(x)}`).concat(`${X.f(a[a.length - 1])} ou mais`), v = ls.map(X.v).filter(x => x != null && (x > 0 || X.zero));
      const terceira = X.total ? lista('t', X.total[0], X.sub || '', X.total[1], X.total[2]) : a && v.length >= 10 ? q('t', 'Quantas cidades em cada faixa', X.tit, Q.bh(corta.map((r, i) => { const c = v.filter(x => (i ? x >= a[i - 1] : true) && (i < a.length ? x < a[i] : true)).length; return [X.nomes ? `${X.nomes[i]} <span class="nada">${r.toLowerCase()}</span>` : r, num(c), c]; }).reverse())) : '';
      // no celular ficam abertos o mapa, a divisão por região e a primeira lista; o resto abre no título
      const mais = t => lista(t, X.mais, X.sub || '', X.v, X.f), menos = t => X.menos ? Q.rec('menos', lista(t, X.menos, X.so ? 'Entre as cidades com mais de 100 mil habitantes' : X.sub || '', X.v, X.f, X.so ? ls.filter(X.so) : ls, true)) : '', outra = Q.rec('terceira', terceira);
      return f.uf ? fx(bloco(ls, 'i')) + fx(q('t', titLugar(), X.de, porLugar(g)), Q.rec('porte', q('t', 'Por tamanho da cidade', X.de, porPorte(g))), outra) + (mais('') ? fx(mais(''), menos('')) : '')
        : fx(bloco(ls), q('p', titLugar(), X.de, `${porLugar(g)}<div class="abaixo">${Q.subrec('porte', '<h3 class="tit3">Por tamanho da cidade</h3>', porPorte(g))}</div>${v.length < 25 || X === MED.populacao ? '' : `<div class="abaixo">${Q.subrec('valores', '<h3 class="tit3">Quantas cidades em cada valor</h3>', `<p class="sub">O risco marca a cidade do meio: ${X.f(Q.mediana(v))}</p>${Q.histo(v, X.f, faixas(ls, X).tom, { int: X.int })}`)}</div>`}`)) + (mais('t') ? fx(mais('t'), menos('t'), outra) : '');
    }

    const PREF_IDS = ['municipios', 'eleicoes'].concat(tem ? ['prefeitos_tse', 'cadsuas', 'digisus', 'diarios_municipais', 'sites_prefeituras', 'noticias_prefeitos'] : []);
    const frase = t => `<p class="frase" id="total">${t}</p>`, comFiltro = () => ['uf', 'regiao', 'porte', 'partido', 'prefeito', 'prova', 'q'].some(k => f[k] && (f.aba === 'prefeitos' || !['prefeito', 'prova'].includes(k)));
    const quantos = ls => `<b>${num(ls.length)}</b> ${ls.length === 1 ? 'município' : 'municípios'}${comFiltro() ? ' com estes filtros' : ''}`;
    // cada corte: a frase com os totais, os gráficos, a lista (no computador e no celular), a nota e as fontes
    const CORTES = {
      '': { h2: 'Todos, um a um', cols: () => [nome, qtd('População', 'pop'), MED[qual()].col && { id: 'med', rot: MED[qual()].col, cls: 'n', ordem: 'desc', v: MED[qual()].v, html: x => { const X = MED[qual()], v = X.v(x); return v == null || (!v && !X.zero) ? '—' : X.f(v); } }, ref.rep && comHab(`Repasses de ${cheio}`, 'rep'), ref.em && comHab(`Emendas de ${anoEm}`, 'emp_ano'), ref.em && { id: 'emp', rot: `Emendas desde ${desdeEm}`, cls: 'n', ordem: 'desc', html: x => R(x.emp) }, quem].filter(Boolean),
        celular: x => Q.cel({ nome: comUf(x), sub: x.cargo ? `${esc(x.cargo)}${x.cargo_part ? `, ${esc(part(x.cargo_part))}` : ''}` : semNome(x), v: num(x.pop), vs: 'habitantes', pe: [x.rep && `${R(x.rep)} em repasses de ${cheio}`, x.emp_ano && `${R(x.emp_ano)} em emendas de ${anoEm}`].filter(Boolean).join(', ') }),
        alto: ls => frase(`${quantos(ls)}, ${ls.length === 1 ? 'com' : 'onde vivem'} ${curto(soma(ls, 'pop'))}${soma(ls, 'pop') >= 1e6 ? ' de' : ''} pessoas.${ref.rep ? ` A União repassou <b>${R(soma(ls, 'rep'))}</b> às prefeituras em ${cheio}, ${reais0(hab(ls, 'rep'))} por habitante` : ''}${ref.em ? `${ref.rep ? ', e' : ''} <b>${R(soma(ls, 'emp_ano'))}</b> foram empenhados em emendas de ${anoEm} com cidade definida` : ''}.`)
          + explora(ls),
        nota: `${aviso}Repasses: o que a União pagou à prefeitura e aos fundos municipais em ${cheio}, o último ano completo. Emendas: empenhos com aplicação no município${ref.em ? ` até ${P.data(ref.em.ate)}` : ''}.${ref.em && ref.em.df && ref.em.df[0] > 0 ? ` As de Brasília vão quase todas para o Distrito Federal, que é outro destino na fonte: ${R(ref.em.df[0])} desde ${desdeEm}, <a href="/estado?uf=DF&aba=emendas">na página dele</a>.` : ''} As emendas pagas já estão dentro dos repasses: as duas colunas não se somam. <a href="/sobre#municipios">Método</a>`, fontes: ['transferencias', 'empenhos'].concat(PREF_IDS) },
      prefeitos: { h2: 'Prefeitura por prefeitura', cols: tem ? [nome, qtd('População', 'pop'), { id: 'cargo', rot: 'Prefeito hoje', v: x => x.cargo, html: x => x.cargo ? `${esc(x.cargo)}${SITUACAO[x.cargo_sit] ? `<span class="sub">${SITUACAO[x.cargo_sit]}${x.cargo_desde ? ` em ${dia(x.cargo_desde)}` : ''}</span>` : ''}` : x.cargo_sit ? aConfirmar(x) : semPref(x) },
          { id: 'cargo_part', rot: 'Partido', html: x => x.cargo_part ? `${lPart(x.cargo_part, part(x.cargo_part))}${x.cargo_part_atual ? '' : '<span class="sub">na eleição</span>'}` : '—' }, { id: 'cargo_em', rot: 'Conferido em', cls: 'nw', ordem: 'desc', html: x => x.cargo_em ? `${dia(x.cargo_em)}<span class="sub">${(PROVA.find(p => p[0] === x.cargo_grau) || [])[2] || ''}</span>` : '—' }] : [nome, qtd('População', 'pop'), quem],
        celular: x => Q.cel({ nome: comUf(x), sub: x.cargo ? [esc(x.cargo), SITUACAO[x.cargo_sit]].filter(Boolean).join(', ') : x.cargo_sit ? aConfirmar(x) : semNome(x), v: partidoDe(x) ? lPart(partidoDe(x), part(partidoDe(x))) : '', pe: x.cargo_em ? `Conferido em ${dia(x.cargo_em)}, ${(PROVA.find(p => p[0] === x.cargo_grau) || [])[2] || ''}` : '' }),
        alto: ls => {
          const k = v => ls.filter(m => NO_CARGO.find(c => c[0] === v)[2](m.cargo_sit)).length, ok = ls.filter(m => m.cargo_sit && m.cargo_sit !== 'a_confirmar').length, semP = sem('prefeito'), semV = sem('prova').filter(m => m.cargo_grau), por = Q.porPartido(sem('partido').filter(m => !tem || m.cargo_sit !== 'a_confirmar').map(partidoDe));
          const falta = aConfirmarDe().length, um = ls.length === 1;
          return (tem && f.partido ? frase(`<b>${num(ls.length)}</b> ${um ? 'prefeitura' : 'prefeituras'} ${esc(Q.doPart(f.partido))} com o prefeito de hoje conferido em fonte com data.${falta ? ` Em ${falta === 1 ? 'outra' : `outras <b>${num(falta)}</b>`}, o eleito em 2024 era ${esc(Q.doPart(f.partido))} e o prefeito de hoje está a confirmar.` : ''}`)
            : tem ? frase(`${quantos(ls)}: <b>${num(ok)}</b> com o prefeito de hoje conferido em fonte com data, <b>${num(k('confirmar'))}</b> a confirmar. ${k('mudou') === 1 ? 'Um mudou' : `${num(k('mudou'))} mudaram`} de prefeito desde a eleição de 2024.`) : frase(`${quantos(ls)}, com o nome de quem foi eleito em 2024 ou em eleição suplementar.`))
            + (l => f.uf ? fx(governo(ls)) + fx(...l('t')) : fx(governo(ls), l('p')[0]) + (tem ? fx(...l('').slice(1)) : ''))(t => [
              q(t, 'Prefeituras por partido', tem ? 'Só as que têm o prefeito conferido' : 'Pelo partido do eleito', Q.abre(por.length, 11, i => barras('partido', por.slice(0, i).map(([p, c]) => [p, esc(part(p)), '', num(c), c])), { rotulo: `Mostrar os ${por.length} partidos` })),
              tem && q(t, 'Quem está no cargo', 'Toque para filtrar a lista', barras('prefeito', NO_CARGO.map(([v, rot, s]) => { const c = semP.filter(m => s(m.cargo_sit)).length; return [v, rot, v === 'temporario' ? 'estão entre os que mudaram' : '', num(c), c]; }))),
              tem && Q.rec('prova', q(t, 'Como o nome foi conferido', 'Da prova mais forte para a mais fraca', barras('prova', PROVA.map(([v, rot]) => { const c = semV.filter(m => m.cargo_grau === v).length; return [v, rot, '', num(c), c]; }))))]);
        },
        nota: tem ? `Não existe cadastro oficial de prefeitos em exercício: o painel compara ato publicado, cadastros federais e notícia, e só afirma o que tem fonte com data. O partido é o atual em ${num(D.prefeitos.partido_atual)} municípios; nos demais, o da eleição. <a href="/sobre#prefeitos">Como é feito</a>`
          : 'O nome é o de quem foi <b>eleito</b> em 2024 ou em eleição suplementar, não de quem está no cargo hoje. <a href="/sobre#municipios">Método</a>', fontes: PREF_IDS },
      repasses: { h2: 'Município por município', cols: [nome, qtd('População', 'pop'), { id: 'rep', rot: `Repasses de ${cheio}`, cls: 'n', ordem: 'desc', html: x => R(x.rep) }, { id: 'hab', rot: 'Por habitante', cls: 'n col-barra', ordem: 'desc', html: x => x.hab == null ? '—' : `${reais0(x.hab)}${trilho(x.hab, teto)}` },
          parcial && { id: 'rep_ano', rot: `Repasses de ${anoRep} até agora`, cls: 'n', ordem: 'desc', html: x => R(x.rep_ano) }, ref.em && { id: 'emp_ano', rot: `Emendas de ${anoEm}`, cls: 'n', ordem: 'desc', html: x => R(x.emp_ano) }].filter(Boolean),
        celular: x => Q.cel({ nome: comUf(x), sub: `${num(x.pop)} habitantes`, v: x.rep == null ? undefined : R(x.rep), vs: x.hab == null ? '' : `${reais0(x.hab)} por hab.`, tr: x.hab == null ? '' : trilho(x.hab, teto), pe: parcial && x.rep_ano != null ? `${R(x.rep_ano)} em ${anoRep} até agora` : SEM_PREFEITURA.includes(x.id) ? 'não tem prefeitura' : parcial ? `sem repasse registrado em ${anoRep}` : '' }),
        alto: ls => !ref.rep ? frase(`${quantos(ls)}. ${aviso}`) : frase(`<b>${R(soma(ls, 'rep'))}</b> da União para ${ls.length === 1 ? 'a prefeitura' : `as prefeituras de ${cidades(ls.length)}`} em ${cheio}: ${reais0(hab(ls, 'rep'))} por habitante.${parcial ? ` Em ${anoRep}, até agora, <b>${R(soma(ls, 'rep_ano'))}</b>.` : ''}`)
          + explora(ls),
        nota: `${aviso}O que a União pagou à prefeitura e aos fundos municipais. ${cheio} é o último ano completo. ${F.avisoMeses(ref).replace('* ', '')} As emendas pagas já estão dentro dos repasses: as colunas não se somam. Brasília não tem prefeitura e fica fora da conta por habitante: ali o dinheiro vai para o Governo do Distrito Federal. <a href="/sobre#municipios">Método</a>`, fontes: ['transferencias', 'empenhos', 'municipios'], pais: true },
      programas: { h2: 'Município por município', cols: [nome, qtd('População', 'pop'), ref.bf && taxa('Famílias no Bolsa Família', 'bf', 1e3, 'por mil hab.'), ref.mcmv && taxa('Moradias subsidiadas', 'mcmv', 1e3, 'por mil hab.'), ref.mm && taxa('Médicos do Mais Médicos', 'mm', 1e4, 'por 10 mil hab.'), ref.pac && qtd('Propostas no Novo PAC', 'pac')].filter(Boolean),
        celular: x => Q.cel({ nome: comUf(x), sub: `${num(x.pop)} habitantes`, v: num(x.bf), vs: 'famílias no Bolsa Família', pe: [x.mcmv && plural(x.mcmv, 'moradia subsidiada', 'moradias subsidiadas'), x.mm && plural(x.mm, 'vaga no Mais Médicos', 'vagas no Mais Médicos'), x.pac && plural(x.pac, 'proposta no Novo PAC', 'propostas no Novo PAC')].filter(Boolean).join(', ') }),
        alto: ls => {
          const G = (k, por, d = 1) => ({ txt: l => l.length ? n(por * hab(l, k), d) : '—', v: l => por * hab(l, k), peq: l => curto(soma(l, k)) });
          const PAC = { txt: l => l.length ? n(soma(l, 'pac') / l.length, 1) : '—', v: l => l.length ? soma(l, 'pac') / l.length : 0, peq: l => curto(soma(l, 'pac')) };
          return frase(`${quantos(ls)}: ${[ref.bf && `<b>${curto(soma(ls, 'bf'))}</b> de famílias no Bolsa Família`.replace(/(mil|\d)(<\/b>) de famílias/, '$1$2 famílias'), ref.mcmv && `<b>${curto(soma(ls, 'mcmv'))}</b> ${/milh/.test(curto(soma(ls, 'mcmv'))) ? 'de ' : ''}moradias subsidiadas contratadas`, ref.mm && `<b>${curto(soma(ls, 'mm'))}</b> vagas ocupadas no Mais Médicos`, ref.pac && `<b>${curto(soma(ls, 'pac'))}</b> propostas no Novo PAC`].filter(Boolean).join(', ').replace(/, (?!.*, )/, ' e ')}.`)
            + (medidas().length ? fx(bloco(ls), q('p', 'Por tamanho da cidade', MED[qual()].de, `${porPorte(grupo(MED[qual()]))}${sete(ls, MED[qual()].v, MED[qual()].f) && `<h3 class="tit3">${MED[qual()].mais}</h3>${sete(ls, MED[qual()].v, MED[qual()].f)}`}`)) : '')
            + Q.rec('programa', fx(ref.bf && q('', 'Bolsa Família', `Famílias por mil habitantes, ${titLugar('por região').toLowerCase().replace(/, .*/, '')}. Toque para filtrar a lista.`, porLugar(G('bf', 1e3, 0))), ref.mcmv && q('', 'Minha Casa, Minha Vida', 'Moradias subsidiadas contratadas desde 2009, por mil habitantes', porLugar(G('mcmv', 1e3))))
            + fx(ref.mm && q('', 'Mais Médicos', 'Vagas ocupadas por 10 mil habitantes', porLugar(G('mm', 1e4))), ref.pac && q('', 'Novo PAC', 'Propostas selecionadas por prefeitura, em média', porLugar(PAC))));
        },
        nota: `Bolsa Família: famílias em ${ref.bf ? F.mesAno(ref.bf.meses[ref.bf.meses.length - 1]) : '—'}. Moradias: as subsidiadas do Minha Casa, Minha Vida contratadas desde 2009, sem as de contrato desfeito. Mais Médicos: vagas ocupadas. ${ref.pac ? 'Novo PAC: propostas da prefeitura selecionadas.' : 'Novo PAC: lista em leitura, entra quando estiver completa.'}`, fontes: ['bolsa_familia', 'mcmv', 'mais_medicos', 'novo_pac', 'municipios'] },
    };
    // a barra "por habitante" da lista vai até o valor que deixa de fora só o 1% mais alto, para um município muito pequeno não achatar os outros
    let teto = 1;

    function lista() {
      if (!inteira && (f.aba || !COM_A_PRIMEIRA.includes(qual()))) { corpo.innerHTML = '<p class="carregando carregando--alto">Carregando os municípios…</p>'; forma = null; return; }
      const c = CORTES[f.aba], ls = sem(), habs = ls.map(m => m.hab || 0).sort((a, b) => a - b), X = f.aba ? null : MED[qual()], nova = f.aba + (X && X.col ? '|' + qual() : '');   // a medida que não é coluna fixa entra na lista
      teto = habs[Math.floor(.99 * (habs.length - 1))] || 1;
      if (forma !== nova) {
        corpo.innerHTML = `<div class="fch"><div id="cif"></div>${fx(q('i', c.h2, '', '<div id="t"><p class="carregando">Carregando a lista…</p></div>'))}</div><p class="nota">${c.nota}</p>${F.fontes(ref, c.fontes)}${c.pais ? pais() : ''}`;
        tab = null;
      }
      document.getElementById('cif').innerHTML = ls.length ? c.alto(ls) : Q.nada('Nenhum município com estes filtros.');
      P.recolhe(corpo);
      if (document.getElementById('mapaM')) {
        desenhado = pinta();
        Q.aVista(corpo);
      }
      document.getElementById('t').closest('.fx').hidden = !ls.length;
      umaAUma(ls);
      forma = nova;
    }
    // a lista e as sugestões embaixo do campo, que trazem o prefeito e por isso esperam a segunda parte
    function umaAUma(ls) {
      const c = CORTES[f.aba], X = f.aba ? null : MED[qual()];
      Q.achados(form, 't', ls, comFiltro(), x => [P.bandeira(x.uf, 'band--fio'), lMun(x.id, x.nome), esc([UFS[x.uf], tem ? x.cargo && `Prefeito: ${x.cargo}` : x.pref && `Eleito: ${x.pref}`].filter(Boolean).join('. '))], `Ir para a lista de ${cidades(ls.length)}`);
      if (tab) tab.redesenhar(ls);
      else if (inteira) {
        tab = P.tabela('#t', { linhas: ls, colunas: typeof c.cols === 'function' ? c.cols() : c.cols, csvColunas: CSV, celular: c.celular, nomeCsv: 'municipios' + (f.aba ? '_' + f.aba : ''), ordenar: X && X.col ? 'med' : 'pop', dir: 'desc', limite: 50, passo: 200, noCelular: [15, 50], vazio: 'Nenhum município com estes filtros.', contagem: cidades });
        if (c.pais) tabelasPais();
      }
    }

    // ---------- o país inteiro, abaixo da lista de repasses: não depende dos filtros ----------
    const nac = D.nacional && D.nacional.repasses, aberto = a => ref.rep && ref.rep.incompletos.some(m => Math.floor(m / 100) === a);
    const ROT = { M: 'Prefeituras e fundos municipais', E: 'Governos estaduais e do Distrito Federal', O: 'Entidades e empresas com endereço em um município', N: 'Sem destino informado' };
    const destino = (a, d) => (nac.por_destino.find(x => x[0] === a && x[1] === d) || [])[2] || 0;
    const pais = () => `<div class="fch" id="destino">${nac ? fx(q('p', 'No país, ano a ano', 'Tudo o que a União transferiu, em reais de cada ano', Q.cols(nac.anos.map(a => { const t = Object.keys(ROT).reduce((s, d) => s + destino(a, d), 0); return [`${a}${aberto(a) ? '*' : ''}`, t, destino(a, 'M'), `${a}: ${R(t)}, ${pc(100 * destino(a, 'M') / t, 0)} para prefeituras`]; }), 170, { topo: v => R(v, 0), alt: 'Transferências da União por ano' }) + Q.leg2([['l', 'Estados, entidades e sem destino'], ['', 'Prefeituras e fundos municipais']])),
        q('g', 'Quem recebeu', '', `<div id="tDest"></div><p class="fonte">Entidades com endereço em um município são subsídios, universidades, organizações sociais e outros: não entram na conta de nenhuma prefeitura. ${F.avisoMeses(ref)}</p>${fonte(ref.fontes.transferencias)}`)) : ''}
      ${D.sem_municipio.length ? Q.rec('sem', fx(q('p', 'Emendas que chegam a um município', 'Empenhado por ano da emenda', Q.cols(D.sem_municipio.map(([a, t, s]) => [String(a), t, t - s, `${a}: ${R(t)}, ${pc(100 * (t - s) / t, 0)} com município na fonte`]), 170, { topo: v => R(v, 0), alt: 'Emendas por ano, com e sem município' }) + Q.leg2([['l', 'Sem município na fonte'], ['', 'Com município']])),
        q('g', 'Com e sem município', '', `<div id="tSem"></div><p class="fonte">Parte das emendas vai para o estado, para vários municípios ou para o país inteiro. O painel mostra essa parte à vista, em vez de distribuir por estimativa. O total é o mesmo da página <a href="/emendas">Emendas</a>; a parte com município vem das notas de empenho.</p>${fonte(ref.fontes.empenhos)}`))) : ''}</div>`;
    function tabelasPais() {
      if (nac) P.tabela('#tDest', { linhas: Object.keys(ROT).map(d => Object.assign({ rot: ROT[d] }, Object.fromEntries(nac.anos.map(a => ['a' + a, destino(a, d)])))), nomeCsv: 'repasses_por_destino', semOrdem: true, limite: 10, contagem: () => '',
        colunas: [{ id: 'rot', rot: 'Destino' }].concat(nac.anos.map(a => val(a + (aberto(a) ? '*' : ''), 'a' + a, { html: x => R(x['a' + a]) }))) });
      if (D.sem_municipio.length) P.tabela('#tSem', { linhas: D.sem_municipio.map(([ano, tot, s]) => ({ ano, tot, com: tot - s, sem: s, p: tot ? 100 * s / tot : null })), nomeCsv: 'emendas_sem_municipio', ordenar: 'ano', dir: 'desc', limite: 10, contagem: () => '',
        colunas: [{ id: 'ano', rot: 'Ano da emenda', ordem: 'desc' }, val('Empenhado', 'tot', { html: x => R(x.tot) }), val('Com município', 'com', { html: x => R(x.com) }), val('Sem município', 'sem', { html: x => R(x.sem) }), { id: 'p', rot: 'Parte sem município', cls: 'n', html: x => pc(x.p, 0), csv: x => reaisCsv(x.p) }] });
    }

    const valores = () => Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()]));
    const desenha = () => {
      f = valores();
      titulo(f.aba);
      form.querySelectorAll('[data-so]').forEach(c => { c.hidden = !tem || c.dataset.so !== f.aba; });
      lista(); conta();
    };
    // "Prefeito hoje" e "Como foi conferido" só existem na aba Prefeitos: ao sair dela, saem também da URL
    const muda = () => { if (form.elements.aba.value !== 'prefeitos') ['prefeito', 'prova'].forEach(k => { form.elements[k].value = ''; }); P.params(valores()); desenha(); };
    form.oninput = form.onchange = muda;
    form.onsubmit = ev => ev.preventDefault();
    P.aoTrocarAba(aba => { form.elements.aba.value = aba in ABAS ? aba : ''; muda(); });
    document.getElementById('limpa').onclick = () => { Object.keys(PADRAO).forEach(k => { if (k !== 'aba') form.elements[k].value = ''; }); muda(); };
    corpo.addEventListener('click', ev => {
      if (ev.target.closest('[data-pais]')) { form.elements.uf.value = ''; return muda(); }
      const md = ev.target.closest('[data-med]');
      if (md) {
        const k = md.dataset.med;
        P.params({ medida: k === medidas()[0] ? '' : k }); lista();
        return corpo.querySelector(`[data-med="${k}"]`)?.focus({ preventScroll: true });
      }
      const b = ev.target.closest('[data-f]');
      if (!b) return;
      const { f: campo, v } = b.dataset, ligado = b.getAttribute('aria-pressed') === 'true';
      form.elements[campo].value = ligado ? '' : v;
      muda();
      const novo = corpo.querySelector(`[data-f="${campo}"][data-v="${CSS.escape(v)}"]`);   // os gráficos são redesenhados: o foco volta à mesma barra
      if (novo) novo.focus({ preventScroll: true });
    });
    desenha();
    P.irParaAncora();
    if (inteira) return;
    try {
      await desenhado;   // o mapa, que está na primeira tela, vem antes da lista
      completa(await json('municipios_2.json'));
      if (forma === null) lista(); else umaAUma(sem());
    } catch (e) { P.falha(document.getElementById('t') || corpo, e, 'a lista de municípios'); }
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
