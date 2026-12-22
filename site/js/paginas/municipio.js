/* Ficha do município: dados gerais, repasses, emendas (com foco no empenho), programas federais, parlamentares e eleições.
   Emenda paga já está dentro dos repasses: os dois números nunca são somados. Votos e emendas ficam lado a lado, sem índice. */
(function () {
  'use strict';
  const { esc, json, num, pct, reais, reaisCsv, data, lParl, lPart, lEst, fonte } = P;
  const { R, val, qtd, cifra, dado } = F;

  const SITUACAO = { eleito: 'Eleição de 2024', suplementar: 'Eleição suplementar', vice: 'Vice que assumiu o cargo', vice_exercicio: 'Vice em exercício, com o titular afastado', interino: 'Interino', outro: 'Assumiu depois da eleição' };
  const GRAU = { A: 'ato assinado no diário oficial ou matéria lida, com a data', B: 'dois cadastros ou mais com o mesmo nome', C: 'um cadastro só; uma troca das últimas semanas pode ainda não aparecer' };
  // "2026-10-14" → "14/10/2026"; "2026-10" → "10/2026"
  const quando = d => !d ? '' : d.length >= 10 ? data(d) : d.split('-').reverse().join('/');
  const comPartido = (nome, part) => `${esc(nome)}${part ? ` (${lPart(part)})` : ''}`;

  function eleito(m) {
    const p = m.prefeito;
    return p && p.nome ? comPartido(p.urna || p.nome, p.partido) : '';
  }

  // Quem está no cargo hoje, sempre com a fonte e a data; sem confirmação, "a confirmar" com o motivo. O eleito fica ao lado.
  function secaoPrefeitura(m, ref) {
    const n = m.no_cargo, p = m.prefeito || {};
    if (!n) return '';
    const certo = n.situacao !== 'a_confirmar';
    const daEleicao = p.nome ? `<dl class="dados">${dado(`Eleito em ${data(p.data)}${p.suplementar ? ', em eleição suplementar' : ''}`, comPartido(p.nome, p.partido))}${p.vice ? dado('Vice na chapa', comPartido(p.vice, p.vice_partido)) : ''}</dl>` : '<p class="vazio">O arquivo do TSE não traz prefeito eleito neste município.</p>';
    const notaPartido = !n.partido_fonte ? '' : n.partido_url ? `<a href="${esc(n.partido_url)}" target="_blank" rel="noopener">${esc(n.partido_fonte)}</a>, em ${quando(n.partido_data)}`
      : n.partido_atual ? `${esc(n.partido_fonte)}${n.partido_data ? `, desde ${quando(n.partido_data)}` : ''}` : `${esc(n.partido_fonte)}; pode ter mudado`;
    const hoje = certo ? `<dl class="dados">${dado('No cargo', esc(n.nome_completo))}${dado('Partido', n.partido ? `${lPart(n.partido)} <small class="dados__nota">${notaPartido}</small>` : notaPartido ? `Não encontrado <small class="dados__nota">${notaPartido}</small>` : 'Não informado nas fontes')}${dado('Situação', SITUACAO[n.situacao])}${n.desde ? dado('Desde', quando(n.desde)) : ''}</dl>
        ${n.obs ? `<p class="nota" style="color:var(--ink)">${esc(n.obs)}</p>` : ''}
        ${n.substituto ? `<p class="nota">${esc(n.substituto.nome)} assinou como prefeito em exercício em ${quando(n.substituto.data)}. Substituição curta, por férias ou viagem, não muda quem está no cargo. <a href="${esc(n.substituto.url)}" target="_blank" rel="noopener">Ver o diário</a></p>` : ''}
        ${n.processo ? `<p class="nota">No noticiário, em ${quando(n.processo.data)}: <a href="${esc(n.processo.url)}" target="_blank" rel="noopener">${esc(n.processo.titulo)}</a></p>` : ''}
        <p class="nota"><b>Confirmado por:</b> ${n.fontes.map(x => `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.nome)}</a>${x.data ? ` (${quando(x.data)})` : ''}`).join(' · ')}.${n.grau ? ` <b>Grau de prova ${n.grau}:</b> ${GRAU[n.grau]}.` : ''}</p>`
      : `<p class="msg" style="margin-top:12px"><b>A confirmar.</b> ${esc(n.motivo)}</p><p class="nota">O nome só aparece aqui com uma fonte que confirme quem está no cargo. Ao lado, o resultado da eleição.</p>`;
    return `<section class="bloco" id="prefeitura"><div class="bloco__top"><h2>Prefeitura</h2><span class="contagem">${certo ? `quem está no cargo, conferido em ${quando(n.conferido_em)}` : 'quem está no cargo: a confirmar'}</span></div>
      <div class="colunas"><div><h3>No cargo hoje</h3>${hoje}</div><div><h3>Na eleição</h3>${daEleicao}</div></div>
      <p class="nota">Não existe cadastro público de prefeitos em exercício. O painel cruza eleição, cadastros, diários oficiais, sites das prefeituras e imprensa. <a href="/sobre#prefeitos">Como é feito</a></p>${F.fontes(ref, ['eleicoes', 'prefeitos_tse', 'cadsuas', 'digisus', 'diarios_municipais', 'sites_prefeituras', 'noticias_prefeitos'])}</section>`;
  }

  function secaoRepasses(m, ref) {
    const r = m.rep;
    if (!ref.rep) return '<section class="bloco" id="repasses"><div class="bloco__top"><h2>Repasses da União</h2></div><p class="vazio">Fonte indisponível nesta atualização. Veja a <a href="/dados">saúde dos dados</a>.</p></section>';
    if (!r) return `<section class="bloco" id="repasses"><div class="bloco__top"><h2>Repasses da União</h2></div><p class="vazio">O Portal da Transparência não registra repasse a este município desde ${ref.rep.anos[0]}.</p>${fonte(ref.fontes.transferencias)}</section>`;
    const j = ref.rep.anos.indexOf(ref.rep.ano_cheio);
    return `<section class="bloco" id="repasses"><div class="bloco__top"><h2>Repasses da União</h2><span class="contagem">o que a União pagou à prefeitura e aos fundos municipais</span></div>
      <div class="cifras">${cifra(R(r.total[j]), `pagos em ${ref.rep.ano_cheio}, o último ano completo`)}${m.pop ? cifra(F.inteiro(r.total[j] / m.pop), `por habitante em ${ref.rep.ano_cheio}, com a população de ${ref.ibge.pop}`) : ''}${j < r.total.length - 1 ? cifra(R(r.total[r.total.length - 1]), `pagos em ${ref.rep.anos[r.total.length - 1]}${ref.rep.incompletos.length ? ' até agora*' : ' até agora'}`) : ''}</div>
      <div class="colunas colunas--tab" style="margin-top:22px"><div><div id="tRep"></div></div><div><h3>Mês a mês</h3><div class="grafico" id="gRep" role="img" aria-label="Repasses mês a mês, constitucionais e demais"></div></div></div>
      <h3 style="margin-top:26px">Por ação do orçamento</h3><div id="tRepAcoes"></div>
      <p class="nota">${F.avisoMeses(ref)} <b>As emendas já pagas estão dentro destes valores</b>, nos grupos Saúde, Transferências especiais e outros: não some com a seção de emendas. O Bolsa Família vai direto às famílias e também não está aqui.${m.rep_outros && m.rep_outros[j] ? ` Fora da conta: ${R(m.rep_outros[j])} pagos em ${ref.rep.ano_cheio} a entidades, universidades e empresas com sede no município, que não são receita da prefeitura.` : ''}${F.temNegativo(r) ? ' ' + F.NEGATIVO : ''} <a href="/sobre#municipios">Método</a></p>${fonte(ref.fontes.transferencias)}</section>`;
  }

  function secaoEmendas(m, ref) {
    if (!ref.em) return '';
    const e = m.em;
    const topo = `<section class="bloco" id="emendas"><div class="bloco__top"><h2>Emendas para o município</h2><span class="contagem">empenhos e pagamentos de ${ref.em.anos[0]} a ${data(ref.em.ate)}, pela data do documento</span></div>`;
    if (!e) return `${topo}<p class="vazio">Nenhum empenho ou pagamento de emenda com aplicação neste município no período.</p>${fonte(ref.fontes.empenhos)}</section>`;
    return `${topo}
      <div class="cifras">${e.anos.slice().reverse().map(([a, emp]) => cifra(R(emp), `empenhado em ${a}`)).join('')}${cifra(R(e.anos.reduce((s, x) => s + x[2], 0)), `pago desde ${ref.em.anos[0]}`)}</div>
      <div class="colunas colunas--tab" style="margin-top:22px"><div><h3>Autores das emendas</h3><div id="tAutores"></div></div><div><h3>Áreas</h3><div id="tAreas"></div></div></div>
      <h3 style="margin-top:26px">Últimos empenhos</h3><div id="tUlt"></div>
      <p class="nota">Empenho é a reserva do dinheiro para a despesa; o pagamento vem depois, às vezes anos depois. O arquivo não desconta empenho anulado. Entra o que a fonte diz que será aplicado no município, inclusive por entidade ou pelo estado; emenda sem município identificado aparece só na <a href="/estado?uf=${m.uf}#emendas">ficha do estado</a>. Partido: o atual. <a href="/emendas?aba=municipios&uf=${m.uf}">Comparar com outros municípios</a>.</p>${fonte(ref.fontes.empenhos)}</section>`;
  }

  function secaoProgramas(m, ref) {
    const g = m.prog || {}, partes = [], fs = ref.fontes;
    const j = ref.rep ? ref.rep.anos.indexOf(ref.rep.ano_cheio) : -1;
    if (ref.bf) {
      const u = ref.bf.meses[ref.bf.meses.length - 1];
      partes.push(`<div id="bolsa-familia"><h3>Bolsa Família</h3>${g.bf ? `<div class="cifras">${cifra(num(g.bf.familias), `famílias em ${F.mesAno(u)}`)}${cifra(num(g.bf.pessoas), `pessoas${m.pop ? `, ${pct(100 * g.bf.pessoas / m.pop, 0)} da população` : ''}`)}${cifra(R(g.bf.valor), 'pagos no mês')}</div>
        <div class="grafico grafico--baixo" id="gBf" role="img" aria-label="Famílias no Bolsa Família, mês a mês"></div><details class="mais mais--bloco"><summary>Mês a mês em tabela</summary><div id="tBf"></div></details>` : '<p class="vazio">Sem famílias registradas no último mês.</p>'}
        <p class="nota">${g.bf && g.bf.cadunico ? `${num(g.bf.cadunico)} famílias no Cadastro Único. ` : ''}O benefício vai direto às famílias.</p>${fonte(fs.bolsa_familia)}</div>`);
    }
    if (ref.mcmv) {
      const c = g.mcmv || {}, o = c.ogu, f = c.fgts || [];
      partes.push(`<div id="mcmv"><h3>Minha Casa, Minha Vida</h3>${o || f.length ? `<div class="cifras">${o ? cifra(num(o.uh), 'moradias subsidiadas contratadas desde 2009') + cifra(num(o.entregues), 'já entregues') : ''}${f.length ? cifra(num(f.reduce((s, x) => s + x[1], 0)), `moradias financiadas pelo FGTS desde ${f[0][0]}`) : ''}</div>
        ${f.length ? '<h4 class="sobretit" style="margin-top:16px">Financiadas pelo FGTS</h4><div id="tFgts"></div>' : ''}` : '<p class="vazio">Sem contrato registrado no município.</p>'}
        ${fonte(fs.mcmv, `subsidiadas até ${data(ref.mcmv.ogu)}, FGTS até ${data(ref.mcmv.fgts)}`)}</div>`);
    }
    if (ref.mm) {
      const v = g.mm;
      partes.push(`<div id="mais-medicos"><h3>Mais Médicos</h3>${v && v[0] ? `<div class="cifras">${cifra(num(v[1]), v[1] === 1 ? 'médico em atividade' : 'médicos em atividade')}${cifra(num(v[0]), v[0] === 1 ? 'vaga ativa' : 'vagas ativas')}</div>` : '<p class="vazio">Sem vaga ativa do programa no município.</p>'}
        ${fonte(fs.mais_medicos, `referência de ${data(ref.mm.em)}`)}</div>`);
    }
    if (ref.rep && m.rep) {
      const b = Object.fromEntries(m.rep.blocos);
      const v = k => (b[k] || [])[j] || 0;
      partes.push(`<div><h3>Saúde e educação</h3><div class="cifras">${cifra(R(v('saude')), `repassados à saúde em ${ref.rep.ano_cheio}`)}${cifra(R(v('educacao') + v('fundeb')), `à educação, com o Fundeb, em ${ref.rep.ano_cheio}`)}</div><p class="nota">São parte dos <a href="#repasses">repasses</a> acima, que trazem cada ação.</p>${fonte(fs.transferencias)}</div>`);
    }
    if (!partes.length) return '';
    return `<section class="bloco" id="programas"><div class="bloco__top"><h2>Programas federais</h2></div><div class="novo">${partes.join('')}</div>
      ${ref.pac ? `<div id="novo-pac" style="margin-top:28px"><h3>Novo PAC Seleções</h3>${g.pac ? `<p class="bloco__sub">${num(g.pac.n)} ${g.pac.n === 1 ? 'proposta da prefeitura selecionada' : 'propostas da prefeitura selecionadas'}, ${R(g.pac.valor)} no total.</p><div id="tPac"></div>` : m.id === '5300108' ? `<p class="vazio">As propostas do governo distrital estão na ${lEst('DF', 'ficha do Distrito Federal')}.</p>` : '<p class="vazio">Nenhuma proposta da prefeitura selecionada.</p>'}
        <p class="nota">Só as propostas que a prefeitura inscreveu. Obras do Novo PAC escolhidas pelo governo federal ou inscritas pelo estado não têm lista aberta por município. Valor é o da proposta, não o que já foi pago.</p>${fonte(fs.novo_pac)}</div>` : ''}
      ${g.mcmv && g.mcmv.lista && g.mcmv.lista.length ? `<div style="margin-top:28px"><h3>Moradias subsidiadas, por empreendimento</h3><div id="tMcmv"></div>${fonte(fs.mcmv, `até ${data(ref.mcmv.ogu)}`)}</div>` : ''}</section>`;
  }

  function secaoLado(m, ref) {
    if (!m.lado || !(ref.fontes.eleicoes || ref.fontes.empenhos)) return '';
    return `<section class="bloco" id="parlamentares"><div class="bloco__top"><h2>Parlamentares: votos e emendas</h2><span class="contagem">dois números, lado a lado</span></div>
      <p class="bloco__sub">Os dez parlamentares mais votados no município para o Congresso em 2026, entre os que exerceram mandato nesta legislatura, e todos os que tiveram emenda empenhada aqui desde ${ref.em ? ref.em.anos[0] : 2023}. A lista abre em ordem alfabética, e uma coluna não explica a outra.</p>
      <div id="tLado"></div><p class="nota">Sem voto na coluna: não foi candidato ao Congresso em 2026 ou concorreu em outro estado. O percentual é sobre os votos em candidatos ao mesmo cargo no município; para o Senado, cada eleitor votou em dois nomes.</p>${F.fontes(ref, ['eleicoes', 'empenhos'])}</section>`;
  }

  function secaoEleicoes(m, ref) {
    if (!ref.fontes.eleicoes) return '';
    const p = m.prefeito, vs = m.vereadores || [];
    let quem;
    if (p && p.nome) {
      quem = `<dl class="dados">${dado(`Prefeitura: eleito em ${data(p.data)}`, `${esc(p.nome)} (${lPart(p.partido)})`)}${p.vice ? dado('Vice na chapa', `${esc(p.vice)} (${lPart(p.vice_partido)})`) : ''}${p.suplementar ? dado('Tipo de eleição', 'Suplementar') : ''}</dl>
        <p class="nota"><b>É o resultado da eleição, não quem está no cargo hoje.</b> O TSE não registra renúncia, morte, cassação nem afastamento que vieram depois.${m.no_cargo ? ' <a href="#prefeitura">Ver quem está no cargo</a>' : ''}</p>`;
    } else if (m.id === '5300108') quem = '<p class="vazio">Brasília não elege prefeito nem vereadores: o Distrito Federal elege governador e deputados distritais.</p>';
    else if (m.id === '2605459') quem = '<p class="vazio">Fernando de Noronha é distrito estadual de Pernambuco e não elege prefeito.</p>';
    else quem = '<p class="vazio">O arquivo do TSE não traz prefeito eleito neste município. Acontece quando o resultado foi anulado ou espera decisão da Justiça Eleitoral.</p>';
    return `<section class="bloco" id="eleicoes"><div class="bloco__top"><h2>Eleições</h2><span class="contagem">resultado oficial do TSE</span></div>
      <div class="colunas"><div><h3>Prefeitura</h3>${quem}</div><div><h3>Câmara municipal</h3>${vs.length ? `<p class="bloco__sub">${num(vs.length)} vereadores eleitos em 2024</p><div id="tVer"></div>` : '<p class="vazio">Sem vereadores eleitos no arquivo do TSE.</p>'}</div></div>
      ${m.v26 ? `<div style="margin-top:26px">${F.secaoVotos(m.v26, 'no município')}</div>` : ''}${fonte(ref.fontes.eleicoes)}</section>`;
  }

  function tabelas(m, ref) {
    const nome = P.semAcento(`${m.nome}_${m.uf}`).replace(/[^a-z0-9]+/g, '_');
    if (ref.rep && m.rep) F.repasses({ blocos: '#tRep', acoes: '#tRepAcoes', grafico: '#gRep' }, m.rep, ref, nome);
    const e = m.em;
    if (ref.em && e) {
      P.tabela('#tAutores', {
        linhas: e.autores.map(a => ({ a, nome: a[0], tipo: F.tipoAutor(a), emp: a[5], pago: a[6], atual: a[7], n: a[8] })), nomeCsv: `emendas_autores_${nome}`, ordenar: 'emp', dir: 'desc', limite: 12, passo: 100,
        contagem: n => `${num(n)} ${n === 1 ? 'autor' : 'autores'}`,
        colunas: [{ id: 'nome', rot: 'Autor', html: x => F.rotAutor(x.a) }, { id: 'tipo', rot: 'Partido ou tipo' }, val(`Empenhado desde ${ref.em.anos[0]}`, 'emp'), val(`Em ${ref.ano}`, 'atual'), val('Pago', 'pago'), qtd('Empenhos', 'n')],
      });
      P.tabela('#tAreas', { linhas: e.areas.map(([area, emp]) => ({ area, emp })), nomeCsv: `emendas_areas_${nome}`, ordenar: 'emp', dir: 'desc', limite: 12, contagem: n => `${num(n)} ${n === 1 ? 'área' : 'áreas'}`, colunas: [{ id: 'area', rot: 'Área' }, val('Empenhado', 'emp')] });
      const tot = e.anos.reduce((s, x) => s + x[3], 0);
      P.tabela('#tUlt', {
        linhas: e.ult.map(u => ({ data: u[0], a: e.autores[u[1]], cod: u[2], area: u[3], acao: u[4], fav: u[5], doc: u[6], v: u[7] })), nomeCsv: `emendas_empenhos_${nome}`, ordenar: 'data', dir: 'desc', limite: 8, passo: 40,
        contagem: n => tot > n ? `${num(n)} mais recentes de ${num(tot)}` : `${num(n)} ${n === 1 ? 'empenho' : 'empenhos'}`,
        vazio: 'Sem empenho no período: só pagamentos de emendas empenhadas antes.',
        colunas: [{ id: 'data', rot: 'Data', cls: 'nw', html: x => data(x.data), ordem: 'desc' }, { id: 'autor', rot: 'Autor', v: x => x.a[0], html: x => F.rotAutor(x.a) }, { id: 'acao', rot: 'Para quê', cls: 'larga', v: x => x.acao || x.area },
          { id: 'fav', rot: 'Quem recebe' }, { id: 'cod', rot: 'Emenda', cls: 'nw', html: x => x.cod ? `<a href="${F.portalEmenda(x.cod)}" target="_blank" rel="noopener">${esc(x.cod)}</a>` : '—' }, val('Empenhado', 'v', { html: x => reais(x.v), bloco: 'dest' })],
        csvColunas: [{ id: 'data', rot: 'Data', v: x => data(x.data) }, { id: 'autor', rot: 'Autor', v: x => x.a[0] }, { id: 'area', rot: 'Área' }, { id: 'acao', rot: 'Ação' }, { id: 'fav', rot: 'Quem recebe' }, { id: 'cod', rot: 'Código da emenda' }, { id: 'doc', rot: 'Nota de empenho' }, val('Empenhado', 'v')],
      });
    }
    const g = m.prog || {};
    if (ref.bf && g.bf) {
      const linhas = ref.bf.meses.map((x, i) => ({ mes: x, fam: g.bf.fam[i], v: g.bf.val[i] })).filter(x => x.fam != null);
      P.tabela('#tBf', { linhas, nomeCsv: `bolsa_familia_${nome}`, ordenar: 'mes', dir: 'desc', limite: 12, colunas: [{ id: 'mes', rot: 'Mês', html: x => F.mesAno(x.mes), csv: x => `${String(x.mes % 100).padStart(2, '0')}/${Math.floor(x.mes / 100)}`, ordem: 'desc' }, qtd('Famílias', 'fam'), val('Pago no mês', 'v')] });
      P.grafico(document.getElementById('gBf'), {
        grid: { left: 52, right: 22, top: 12, bottom: 24 }, tooltip: { trigger: 'axis', valueFormatter: v => num(v) + ' famílias' },
        xAxis: { type: 'category', data: ref.bf.meses.map(F.mesCurto), axisTick: { show: false } },
        yAxis: { type: 'value', scale: true, axisLabel: { formatter: v => num(v), fontSize: 11, color: P.cor('sec') }, splitLine: { lineStyle: { color: P.cor('track') } } },
        series: [{ name: 'Famílias', type: 'line', symbol: 'none', lineStyle: { color: P.cor('marca'), width: 2 }, itemStyle: { color: P.cor('marca') }, data: g.bf.fam }],
      });
    }
    if (ref.mcmv && g.mcmv) {
      if (g.mcmv.fgts.length) P.tabela('#tFgts', { linhas: g.mcmv.fgts.map(x => ({ ano: x[0], uh: x[1], fin: x[2], sub: x[3] })), nomeCsv: `mcmv_fgts_${nome}`, ordenar: 'ano', dir: 'desc', limite: 4, passo: 20, colunas: [{ id: 'ano', rot: 'Ano', ordem: 'desc' }, qtd('Moradias', 'uh'), val('Financiado', 'fin'), val('Subsídio', 'sub')] });
      if (g.mcmv.lista.length) P.tabela('#tMcmv', {
        linhas: g.mcmv.lista.map(x => ({ nome: x[0], mod: x[1], sit: x[2], uh: x[3], ent: x[4], v: x[5], ass: x[6] })), nomeCsv: `mcmv_empreendimentos_${nome}`, ordenar: 'ass', dir: 'desc', limite: 8, passo: 60,
        contagem: n => g.mcmv.ogu.n > n ? `${num(n)} mais recentes de ${num(g.mcmv.ogu.n)}` : `${num(n)} ${n === 1 ? 'empreendimento' : 'empreendimentos'}`,
        colunas: [{ id: 'nome', rot: 'Empreendimento' }, { id: 'mod', rot: 'Modalidade' }, { id: 'sit', rot: 'Situação' }, { id: 'ass', rot: 'Contrato', cls: 'nw', html: x => data(x.ass), csv: x => data(x.ass), ordem: 'desc' }, qtd('Moradias', 'uh'), qtd('Entregues', 'ent'), val('Contratado', 'v')],
      });
    }
    if (ref.pac && g.pac) P.tabela('#tPac', {
      linhas: g.pac.lista.map(x => ({ n: x[0], prog: x[1], org: x[2], obj: x[3], v: x[4], em: x[5] })), nomeCsv: `novo_pac_${nome}`, ordenar: 'v', dir: 'desc', limite: 8, passo: 60,
      contagem: n => g.pac.n > n ? `${num(n)} maiores de ${num(g.pac.n)}` : `${num(n)} ${n === 1 ? 'proposta' : 'propostas'}`,
      colunas: [{ id: 'prog', rot: 'Programa' }, { id: 'obj', rot: 'Objeto', cls: 'larga' }, { id: 'n', rot: 'Proposta', cls: 'nw' }, val('Valor da proposta', 'v', { bloco: 'dest' })],
      csvColunas: [{ id: 'n', rot: 'Proposta' }, { id: 'prog', rot: 'Programa' }, { id: 'org', rot: 'Órgão' }, { id: 'obj', rot: 'Objeto' }, { id: 'em', rot: 'Selecionada em', v: x => data(x.em) }, val('Valor da proposta', 'v')],
    });
    if (document.getElementById('tLado')) P.tabela('#tLado', {
      linhas: m.lado.map(x => ({ pid: x[0], nome: x[1], partido: x[2], uf: x[3], cargo: { deputado: 'Deputado federal', senador: 'Senador', governador: 'Governador', presidente: 'Presidente' }[x[4]], v: x[5], p: x[6], emp: x[7], pago: x[8] })),
      nomeCsv: `parlamentares_${nome}`, ordenar: 'nome', dir: 'asc', limite: 15, passo: 100, contagem: n => `${num(n)} ${n === 1 ? 'parlamentar' : 'parlamentares'}`,
      colunas: [{ id: 'nome', rot: 'Parlamentar', html: x => lParl(x.pid, x.nome) }, { id: 'pu', rot: 'Partido e UF', v: x => [x.partido, x.uf].filter(Boolean).join('-') }, { id: 'cargo', rot: 'Concorreu em 2026 a' },
        qtd('Votos aqui em 2026', 'v'), { id: 'p', rot: '% dos votos', cls: 'n', ordem: 'desc', html: x => pct(x.p), csv: x => x.p == null ? '' : String(x.p).replace('.', ',') }, val(`Emendas empenhadas desde ${ref.em ? ref.em.anos[0] : 2023}`, 'emp'), val('Emendas pagas', 'pago')],
    });
    if (document.getElementById('tVer')) {
      P.tabela('#tVer', { linhas: m.vereadores.map(([n, p]) => ({ n, p })), nomeCsv: `vereadores_${nome}`, ordenar: 'p', dir: 'asc', limite: 9, passo: 60, contagem: n => `${num(n)} nomes`, colunas: [{ id: 'n', rot: 'Vereador' }, { id: 'p', rot: 'Partido', html: x => lPart(x.p) }] });
    }
    if (m.v26 && ref.fontes.eleicoes) F.votos(m.v26, nome, 'no município');
  }

  async function iniciar() {
    const alvo = document.getElementById('ficha'), id = P.param('id');
    if (!id || !/^\d{7}$/.test(id)) { alvo.innerHTML = '<div class="cab"><h1>Município</h1></div><p class="vazio">Escolha um município pela <a href="/municipios">lista</a> ou pela busca.</p>'; return; }
    let m, ref;
    try { [m, ref] = await Promise.all([json(`municipio/${id}.json`), json('municipios_ref.json')]); } catch (e) { P.falha(alvo, e, 'a ficha deste município'); return; }
    document.title = `${m.nome} (${m.uf}) · ${P.CFG.nome}`;
    const j = ref.rep ? ref.rep.anos.indexOf(ref.rep.ano_cheio) : -1, emAno = m.em && m.em.anos.find(x => x[0] === ref.ano);
    const secoes = [m.no_cargo && ['prefeitura', 'Prefeitura'], ref.rep && ['repasses', 'Repasses'], ref.em && ['emendas', 'Emendas'], ['programas', 'Programas federais'], m.lado && ['parlamentares', 'Parlamentares'], ref.fontes.eleicoes && ['eleicoes', 'Eleições']].filter(Boolean);
    alvo.innerHTML = `<div class="cab"><div><span class="sobretit">${m.capital ? 'Capital' : 'Município'} · ${lEst(m.uf, m.uf_nome)} · ${esc(m.regiao)}</span><h1>${esc(m.nome)}</h1>
        <p class="cab__sub">${m.pop ? `${num(m.pop)} habitantes em ${ref.ibge.pop}${m.pos_pop[1] > 1 ? `, ${m.pos_pop[0]}º mais populoso dos ${num(m.pos_pop[1])} municípios do estado` : ''}.` : ''}</p></div><div class="cab__acoes" id="acoes"></div></div>
      <nav class="atalhos" aria-label="Nesta ficha"><span class="atalhos__rot">Nesta ficha</span>${secoes.map(([a, r]) => `<a href="#${a}">${r}</a>`).join('')}</nav>
      ${m.id === '5300108' ? `<p class="msg">A União repassa ao governo do Distrito Federal uma parte como município, que está aqui, e outra como estado. As duas, as emendas e as propostas do Novo PAC estão na ${lEst('DF', 'ficha do Distrito Federal')}.</p>` : ''}
      <section class="bloco bloco--cifras" aria-label="Números do município"><div class="cifras cifras--ficha">
        ${m.rep ? cifra(R(m.rep.total[j]), `repasses da União em ${ref.rep.ano_cheio}`) : ''}${ref.em ? cifra(R(emAno ? emAno[1] : 0), `empenhado em emendas em ${ref.ano}`) : ''}${m.prog && m.prog.bf ? cifra(num(m.prog.bf.familias), 'famílias no Bolsa Família') : ''}${m.pib ? cifra(R(m.pib), `PIB de ${ref.ibge.pib}`) : ''}</div>
        <dl class="dados">${m.no_cargo ? dado('Prefeito hoje', m.no_cargo.nome ? comPartido(m.no_cargo.nome, m.no_cargo.partido) : '<a href="#prefeitura">A confirmar</a>') : ''}${m.prefeito && m.prefeito.nome && !(m.no_cargo && m.no_cargo.situacao === 'eleito') ? dado(`Eleito para a prefeitura em ${data(m.prefeito.data)}`, eleito(m)) : ''}${m.pib && m.pop ? dado('PIB por habitante', `${F.inteiro(m.pib / m.pop)}`) : ''}${dado('Área', m.area ? num(Math.round(m.area)) + ' km²' : null)}${dado('Densidade', m.densidade ? `${num(m.densidade)} hab./km²` : null)}${dado('Censo 2022', m.censo ? num(m.censo) + ' habitantes' : null)}${dado('Região imediata', esc(m.imediata))}${dado('Região intermediária', esc(m.intermediaria))}</dl>
        ${m.pib == null ? '<p class="nota">O IBGE ainda não publicou o PIB deste município.</p>' : `<p class="nota">PIB por habitante: PIB de ${ref.ibge.pib} dividido pela população de ${ref.ibge.pop}.</p>`}${F.fontes(ref, ['municipios', 'transferencias', 'empenhos', 'bolsa_familia', 'eleicoes'])}</section>
      ${secaoPrefeitura(m, ref)}${secaoRepasses(m, ref)}${secaoEmendas(m, ref)}${secaoProgramas(m, ref)}${secaoLado(m, ref)}${secaoEleicoes(m, ref)}`;
    document.getElementById('acoes').append(P.botaoAcompanhar('municipio', m.id, `${m.nome} (${m.uf})`));
    tabelas(m, ref);
    P.irParaAncora();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
