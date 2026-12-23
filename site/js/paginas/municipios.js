/* Municípios e estados: lista com filtros na URL. Cada nome abre a ficha. */
(function () {
  'use strict';
  const { esc, json, num, reaisCsv, lPart, lMun, lEst, fonte, UFS } = P;
  const { R, val, qtd, cifra } = F;
  const PADRAO = { uf: '', regiao: '', porte: '', partido: '', prefeito: '', prova: '', ver: '', q: '', aba: '' };
  const PORTES = [['1', 'Até 10 mil', 0, 1e4], ['2', '10 mil a 50 mil', 1e4, 5e4], ['3', '50 mil a 100 mil', 5e4, 1e5], ['4', '100 mil a 500 mil', 1e5, 5e5], ['5', 'Mais de 500 mil', 5e5, Infinity]];
  // situação de quem está no cargo (recortes/prefeitos.py); a lista usa a forma curta
  const SITUACAO = { eleito: '', suplementar: 'eleição suplementar', vice: 'vice que assumiu', vice_exercicio: 'vice em exercício', interino: 'interino', outro: 'assumiu depois', a_confirmar: 'a confirmar' };
  const NO_CARGO = [['eleito', 'Quem foi eleito em 2024', s => s === 'eleito'], ['mudou', 'Mudou desde a eleição de 2024', s => !!s && s !== 'eleito' && s !== 'a_confirmar'],
    ['temporario', 'Vice em exercício ou interino', s => s === 'vice_exercicio' || s === 'interino'], ['confirmar', 'A confirmar', s => s === 'a_confirmar']];
  // grau de prova do nome (tratamento/prefeitos.py)
  const PROVA = [['A', 'A: ato assinado ou matéria lida'], ['B', 'B: dois cadastros ou mais'], ['C', 'C: um cadastro só']];
  const REGIOES = ['Norte', 'Nordeste', 'Sudeste', 'Sul', 'Centro-Oeste'];

  async function iniciar() {
    const el = document.getElementById('municipios');
    let D, ref;
    try { [D, ref] = await Promise.all([json('municipios.json'), json('municipios_ref.json')]); } catch (e) { P.falha(el, e, 'os municípios'); return; }
    const M = D.linhas.map(l => { const o = Object.fromEntries(D.campos.map((c, i) => [c, l[i]])); o.k = P.semAcento(o.nome); return o; });
    const E = D.estados.map(l => Object.fromEntries(D.campos_estados.map((c, i) => [c, l[i]])));
    const regiaoDe = Object.fromEntries(E.map(e => [e.uf, e.regiao]));
    const tem = !!D.prefeitos;          // sem a conferência de quem está no cargo, a lista mostra só o eleito
    const partidos = [...new Set(M.map(m => tem ? m.cargo_part : m.pref_part).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'pt-BR'));
    const cheio = ref.rep ? ref.rep.ano_cheio : ref.ano - 1;
    const faltam = [!ref.rep && 'os repasses', !ref.em && 'as emendas'].filter(Boolean).join(' e ');
    const aviso = faltam ? `<b>Nesta atualização faltam ${faltam}</b>: a fonte não respondeu. Veja a <a href="/dados">saúde dos dados</a>. ` : '';
    M.forEach(m => { m.hab = m.rep && m.pop ? m.rep / m.pop : null; });
    E.forEach(e => { e.hab = e.rep_mun && e.pop ? e.rep_mun / e.pop : null; });
    el.innerHTML = `<form class="filtros" id="f">
        <label class="campo"><span>Estado</span><select class="sel" name="uf"><option value="">Todos</option>${Object.entries(UFS).map(([s, n]) => `<option value="${s}">${n}</option>`).join('')}</select></label>
        <label class="campo"><span>Região</span><select class="sel" name="regiao"><option value="">Todas</option>${REGIOES.map(r => `<option>${r}</option>`).join('')}</select></label>
        <label class="campo"><span>População</span><select class="sel" name="porte"><option value="">Todas</option>${PORTES.map(([v, r]) => `<option value="${v}">${r}</option>`).join('')}</select></label>
        <label class="campo"><span>${tem ? 'Partido do prefeito' : 'Partido do eleito'}</span><select class="sel" name="partido"><option value="">Todos</option>${partidos.map(p => `<option>${esc(p)}</option>`).join('')}</select></label>
        <label class="campo"${tem ? '' : ' hidden'}><span>Prefeito hoje</span><select class="sel" name="prefeito"><option value="">Todos</option>${NO_CARGO.map(([v, r]) => `<option value="${v}">${r}</option>`).join('')}</select></label>
        <label class="campo"${tem ? '' : ' hidden'}><span>Grau de prova</span><select class="sel" name="prova"><option value="">Todos</option>${PROVA.map(([v, r]) => `<option value="${v}">${r}</option>`).join('')}</select></label>
        <label class="campo"><span>Mostrar</span><select class="sel" name="ver"><option value="">Repasses e emendas</option><option value="programas">Programas federais</option></select></label>
        <label class="campo" style="flex:1 1 200px"><span>Município</span><input class="inp" name="q" type="search" placeholder="Nome do município"></label>
        <input type="hidden" name="aba"><button class="lnk" type="button" id="limpa">Limpar filtros</button>
      </form>
      <div id="corpo"></div>`;
    const form = document.getElementById('f'), corpo = document.getElementById('corpo');
    Object.keys(PADRAO).forEach(k => { form.elements[k].value = P.param(k, PADRAO[k]); });
    let tab, forma;
    const soma = (ls, k) => ls.reduce((t, x) => t + (x[k] || 0), 0);
    const eleito = { id: 'pref', rot: 'Eleito para a prefeitura', v: x => x.pref, html: x => x.pref ? `${esc(x.pref)} <small>${lPart(x.pref_part)}</small>` : '—' };
    const atual = { id: 'cargo', rot: 'Prefeito hoje', v: x => x.cargo, html: x => !x.cargo_sit ? '—' : x.cargo ? `${esc(x.cargo)} <small>${[x.cargo_part ? lPart(x.cargo_part) : '', SITUACAO[x.cargo_sit]].filter(Boolean).join(' · ')}</small>`
      : `<a href="/municipio?id=${x.id}#prefeitura">a confirmar</a>${x.pref ? ` <small>eleito: ${esc(x.pref)}</small>` : ''}` };
    const quem = tem ? atual : eleito, dia = d => !d ? '' : d.length >= 10 ? P.data(d) : d.split('-').reverse().join('/');

    function municipios(f) {
      const q = P.semAcento(f.q), faixa = PORTES.find(p => p[0] === f.porte), sit = tem && NO_CARGO.find(x => x[0] === f.prefeito);
      const ls = M.filter(m => (!f.uf || m.uf === f.uf) && (!f.regiao || regiaoDe[m.uf] === f.regiao) && (!faixa || (m.pop > faixa[2] && m.pop <= faixa[3])) && (!f.partido || (tem ? m.cargo_part : m.pref_part) === f.partido) && (!sit || sit[2](m.cargo_sit)) && (!tem || !f.prova || m.cargo_grau === f.prova) && (!q || m.k.includes(q)));
      const nova = 'm' + f.ver;
      if (forma !== nova) corpo.innerHTML = `<section class="bloco" style="padding-top:16px"><div class="cifras" id="cif"></div></section>
        <section class="bloco"><div class="bloco__top"><h2>Municípios</h2></div><div id="t"></div>
        <p class="nota">${f.ver === 'programas' ? '' : aviso}${f.ver === 'programas' ? `Bolsa Família: famílias em ${ref.bf ? F.mesAno(ref.bf.meses[ref.bf.meses.length - 1]) : '—'}. Moradias: as subsidiadas do Minha Casa, Minha Vida contratadas desde 2009. Mais Médicos: vagas ocupadas. ${ref.pac ? 'Novo PAC: propostas da prefeitura selecionadas.' : 'Novo PAC: lista em leitura, entra quando estiver completa.'}` : `Repasses: o que a União pagou à prefeitura e aos fundos municipais em ${cheio}, o último ano completo. Emendas: empenhos com aplicação no município em ${ref.ano}, até ${ref.em ? P.data(ref.em.ate) : '—'}. As emendas pagas já estão dentro dos repasses, então as duas colunas não se somam.`} ${tem ? `Prefeito hoje: ${num(D.prefeitos.confirmados)} de ${num(D.prefeitos.municipios)} municípios confirmados por fonte com data; os outros aparecem “a confirmar”. O partido é o atual em ${num(D.prefeitos.partido_atual)} deles; nos demais, o da eleição. <a href="/sobre#prefeitos">Como é feito</a>` : 'O nome é o de quem foi <b>eleito</b> em 2024 ou em eleição suplementar, não de quem está no cargo hoje. <a href="/sobre#municipios">Método</a>'}</p>
        ${F.fontes(ref, (f.ver === 'programas' ? ['bolsa_familia', 'mcmv', 'mais_medicos', 'novo_pac'] : ['transferencias', 'empenhos']).concat(['municipios', 'eleicoes'], tem ? ['prefeitos_tse', 'cadsuas', 'digisus', 'diarios_municipais', 'sites_prefeituras', 'noticias_prefeitos'] : []))}</section>`;
      document.getElementById('cif').innerHTML = cifra(num(ls.length), ls.length === 1 ? 'município' : 'municípios') + cifra(num(soma(ls, 'pop')), `habitantes em ${ref.ibge.pop}`)
        + (f.ver === 'programas' ? (ref.bf ? cifra(num(soma(ls, 'bf')), 'famílias no Bolsa Família') : '') + (ref.mm ? cifra(num(soma(ls, 'mm')), 'vagas ocupadas no Mais Médicos') : '')
          : (ref.rep ? cifra(R(soma(ls, 'rep')), `repassados em ${cheio}`) : '') + (ref.em ? cifra(R(soma(ls, 'emp_ano')), `empenhados em emendas em ${ref.ano}`) : ''));
      const nome = { id: 'nome', rot: 'Município', html: m => `${lMun(m.id, m.nome)} <small>${m.uf}</small>` };
      const cols = f.ver === 'programas' ? [nome, qtd('População', 'pop'), qtd('Famílias no Bolsa Família', 'bf'), qtd('Moradias subsidiadas', 'mcmv'), qtd('Médicos do Mais Médicos', 'mm')].concat(ref.pac ? [qtd('Propostas no Novo PAC', 'pac')] : [], [quem])
        : [nome, qtd('População', 'pop'), val(`Repasses de ${cheio}`, 'rep'), val('Por habitante', 'hab'), val(`Emendas empenhadas em ${ref.ano}`, 'emp_ano'), val(`Emendas desde ${ref.em ? ref.em.anos[0] : 2023}`, 'emp'), quem];
      const csv = [{ id: 'id', rot: 'Código IBGE' }, { id: 'nome', rot: 'Município' }, { id: 'uf', rot: 'UF' }, { id: 'pop', rot: `População ${ref.ibge.pop}` }, { id: 'pib', rot: `PIB ${ref.ibge.pib} (R$)` },
        val(`Repasses ${cheio} (R$)`, 'rep'), val(`Repasses ${ref.ano} até agora (R$)`, 'rep_ano'), val(`Emendas empenhadas em ${ref.ano} (R$)`, 'emp_ano'), val(`Emendas empenhadas desde ${ref.em ? ref.em.anos[0] : 2023} (R$)`, 'emp'),
        { id: 'bf', rot: 'Famílias no Bolsa Família' }, { id: 'mcmv', rot: 'Moradias subsidiadas' }, { id: 'mm', rot: 'Mais Médicos ocupadas' }].concat(ref.pac ? [{ id: 'pac', rot: 'Propostas no Novo PAC' }] : [], tem ? [{ id: 'cargo', rot: 'Prefeito hoje' }, { id: 'cargo_part', rot: 'Partido do prefeito' }, { id: 'cargo_part_atual', rot: 'De onde vem o partido', v: x => !x.cargo_part ? '' : ['partido na eleição; pode ter mudado', 'notícia ou ato de filiação', 'registro do TSE'][x.cargo_part_atual] },
          { id: 'cargo_sit', rot: 'Situação', v: x => x.cargo_sit === 'eleito' ? 'eleito em 2024' : SITUACAO[x.cargo_sit] || '' }, { id: 'cargo_desde', rot: 'Desde', v: x => dia(x.cargo_desde) }, { id: 'cargo_em', rot: 'Conferido em', v: x => dia(x.cargo_em) },
          { id: 'cargo_grau', rot: 'Grau de prova', v: x => x.cargo_grau || '' }, { id: 'cargo_fontes', rot: 'Fontes' }, { id: 'cargo_motivo', rot: 'Por que está a confirmar' }] : [], [{ id: 'pref', rot: 'Eleito para a prefeitura' }, { id: 'pref_part', rot: 'Partido do eleito' }, { id: 'pref_supl', rot: 'Eleição suplementar', v: x => x.pref_supl ? 'sim' : 'não' }]);
      if (tab && forma === nova) tab.redesenhar(ls);
      else tab = P.tabela('#t', { linhas: ls, colunas: cols, csvColunas: csv, nomeCsv: 'municipios', ordenar: 'pop', dir: 'desc', limite: 50, passo: 200, vazio: 'Nenhum município com estes filtros.', contagem: n => `${num(n)} ${n === 1 ? 'município' : 'municípios'}` });
      forma = nova;
    }
    function estados(f) {
      const ls = E.filter(e => (!f.uf || e.uf === f.uf) && (!f.regiao || e.regiao === f.regiao));
      corpo.innerHTML = `<section class="bloco"><div class="bloco__top"><h2>Estados</h2></div><p class="bloco__sub">Os filtros de estado e de região valem aqui. O nome abre a ficha do estado, com os repasses ao governo estadual, os municípios, a bancada no Congresso e as eleições.</p><div id="t"></div>
        <p class="nota">${aviso}Repasses de ${cheio}, o último ano completo. Emendas empenhadas em ${ref.ano}, até ${ref.em ? P.data(ref.em.ate) : '—'}. “Sem município”: a fonte só diz o estado.</p>${F.fontes(ref, ['transferencias', 'empenhos', 'municipios', 'bolsa_familia'])}</section>`;
      forma = 'e'; tab = null;
      P.tabela('#t', { linhas: ls, nomeCsv: 'estados', ordenar: 'pop', dir: 'desc', limite: 27, contagem: n => `${num(n)} ${n === 1 ? 'estado' : 'estados'}`,
        colunas: [{ id: 'nome', rot: 'Estado', html: e => lEst(e.uf, e.nome) }, { id: 'municipios', rot: 'Municípios', cls: 'n', ordem: 'desc', html: e => `<a href="/municipios?uf=${e.uf}">${num(e.municipios)}</a>` }, qtd('População', 'pop'),
          val('Repasses ao governo estadual', 'rep', { html: e => R(e.rep) }), val('Repasses aos municípios', 'rep_mun', { html: e => R(e.rep_mun) }), val('Emendas com município', 'emp_ano', { html: e => R(e.emp_ano) }), val('Emendas sem município', 'emp_ano_sem', { html: e => R(e.emp_ano_sem) }), qtd('Famílias no Bolsa Família', 'bf')] });
    }
    function pais() {
      const n = D.nacional.repasses;
      corpo.innerHTML = `${n ? `<section class="bloco"><div class="bloco__top"><h2>Para onde a União transferiu dinheiro</h2><span class="contagem">valores pagos, em reais de cada ano</span></div><div id="tDest"></div>
          <p class="nota">“Entidades e empresas com endereço em um município”: subsídios, universidades, organizações sociais e outros. Não entram na conta de nenhuma prefeitura. “Sem destino informado”: o arquivo não diz estado nem município. ${F.avisoMeses(ref)}</p>${fonte(ref.fontes.transferencias)}</section>` : ''}
        ${D.sem_municipio.length ? `<section class="bloco"><div class="bloco__top"><h2>Emendas: o que tem município e o que não tem</h2></div><p class="bloco__sub">Parte do dinheiro das emendas não chega a um município na fonte: vai para o estado, para vários municípios, para o país inteiro ou aparece sem destino. O painel mostra essa parte à parte, em vez de distribuir por estimativa.</p><div id="tSem"></div>
          <p class="nota">Soma das notas de empenho por ano da emenda, sem descontar as anuladas: fica um pouco acima do empenhado no <a href="/emendas">painel de emendas</a>. <a href="/emendas?aba=municipios">Ver por município</a></p>${fonte(ref.fontes.empenhos)}</section>` : ''}`;
      forma = 'p'; tab = null;
      if (n) {
        const ROT = { M: 'Prefeituras e fundos municipais', E: 'Governos estaduais e do Distrito Federal', O: 'Entidades e empresas com endereço em um município', N: 'Sem destino informado' };
        P.tabela('#tDest', { linhas: ['M', 'E', 'O', 'N'].map(d => Object.assign({ rot: ROT[d] }, Object.fromEntries(n.anos.map(a => ['a' + a, (n.por_destino.find(x => x[0] === a && x[1] === d) || [])[2] || 0])))), nomeCsv: 'repasses_por_destino', semOrdem: true, limite: 10,
          colunas: [{ id: 'rot', rot: 'Quem recebeu' }].concat(n.anos.map(a => val(a + (ref.rep.incompletos.some(m => Math.floor(m / 100) === a) ? '*' : ''), 'a' + a, { html: x => R(x['a' + a]) }))) });
      }
      if (D.sem_municipio.length) P.tabela('#tSem', { linhas: D.sem_municipio.map(([ano, tot, sem]) => ({ ano, tot, com: tot - sem, sem, p: tot ? 100 * sem / tot : null })), nomeCsv: 'emendas_sem_municipio', ordenar: 'ano', dir: 'desc', limite: 10,
        colunas: [{ id: 'ano', rot: 'Ano da emenda', ordem: 'desc' }, val('Empenhado', 'tot', { html: x => R(x.tot) }), val('Com município', 'com', { html: x => R(x.com) }), val('Sem município', 'sem', { html: x => R(x.sem) }), { id: 'p', rot: 'Parte sem município', cls: 'n', html: x => P.pct(x.p), csv: x => reaisCsv(x.p) }] });
    }
    const desenha = () => {
      const f = Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()])), aba = f.aba || 'municipios';
      document.querySelectorAll('[data-aba]').forEach(b => b.setAttribute('aria-pressed', b.dataset.aba === aba));
      form.hidden = aba === 'pais';
      ['porte', 'partido', 'ver', 'q'].concat(tem ? ['prefeito', 'prova'] : []).forEach(k => { form.elements[k].closest('.campo').hidden = aba !== 'municipios'; });
      if (aba === 'estados') estados(f); else if (aba === 'pais') pais(); else municipios(f);
    };
    form.oninput = form.onchange = () => { P.params(Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()]))); desenha(); };
    form.onsubmit = ev => ev.preventDefault();
    document.querySelectorAll('[data-aba]').forEach(b => { b.onclick = () => { form.elements.aba.value = b.dataset.aba === 'municipios' ? '' : b.dataset.aba; form.onchange(); }; });
    document.getElementById('limpa').onclick = () => { Object.keys(PADRAO).forEach(k => { if (k !== 'aba') form.elements[k].value = ''; }); form.onchange(); };
    desenha();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
