/* Saúde dos dados: estado de cada fonte, regras de validação, histórico e casos sem ligação */
(function () {
  'use strict';
  const { esc, json, num, dataHora, rotProp, lProp } = P;
  const NIVEL = { ok: ['ok', 'Ok'], aviso: ['atencao', 'Aviso'], erro: ['ruim', 'Erro'] };

  function regras(rs) {
    if (!rs || !rs.length) return '<p class="nota">Sem regras registradas nesta execução.</p>';
    return `<ul class="itens">${rs.map(([n, m]) => `<li class="item item--sem-quando"><div class="item__o"><p class="item__txt" style="margin:0;color:var(--ink)">${esc(m)}</p></div><span class="item__lado"><span class="estado ${NIVEL[n] ? NIVEL[n][0] : ''}">${NIVEL[n] ? NIVEL[n][1] : esc(n)}</span></span></li>`).join('')}</ul>`;
  }
  // o que cada coletor contou, com o nome que se usa na tela (chave sem nome aqui aparece como veio, sem o sublinhado)
  const CONTAGENS = {
    discursos: 'discursos guardados', pendentes: 'parlamentares ainda sem a legislatura inteira',
    deputados_em_exercicio: 'deputados em exercício', senadores_em_exercicio: 'senadores em exercício', partidos: 'partidos', comissoes: 'comissões',
    votacoes: 'votações', votos: 'votos individuais', proposicoes: 'proposições', executivo: 'proposições do Executivo', orgaos_citados: 'órgãos com nome por extenso',
    eventos: 'eventos da agenda', votacoes_recentes: 'votações recentes', tramitacoes_atualizadas: 'tramitações atualizadas', orientacoes: 'orientações de bancada',
    processos_ligados: 'proposições da Câmara achadas no Senado', mpv_tramitando: 'medidas provisórias em tramitação', prazos: 'prazos', vetos: 'vetos',
    processos_presidencia: 'matérias de autoria da Presidência', deputados_2027: 'deputados eleitos para 2027', senadores_2027: 'senadores na composição de 2027',
    municipios: 'municípios', ufs: 'estados', ano_populacao: 'ano da população', ano_censo: 'ano do Censo', ano_pib: 'ano do PIB', populacao: 'habitantes', sem_pib: 'municípios sem PIB na fonte',
    empenhos: 'notas de empenho', baixados: 'arquivos baixados agora', codigos: 'códigos diferentes', plano_te: 'planos de trabalho de transferência especial', linhas: 'pagamentos lidos', municipios_com_prefeito_eleito: 'municípios com prefeito eleito',
    vereadores_2024: 'vereadores eleitos em 2024', suplementares: 'eleições suplementares', linhas_votos: 'somas de voto por candidato e município', municipios_2026: 'municípios com votos de 2026', votos_presidente_1t: 'votos para presidente no 1º turno',
    meses: 'meses', ultimo_mes: 'último mês (ano e mês)', familias: 'famílias no Bolsa Família', valor: 'valor (R$)', empreendimentos: 'empreendimentos', uh_ogu: 'moradias subsidiadas', uh_entregues: 'moradias entregues', linhas_fgts: 'linhas do FGTS', uh_fgts: 'moradias financiadas pelo FGTS',
    vagas: 'vagas ativas', ocupadas: 'vagas ocupadas', propostas: 'propostas selecionadas lidas', propostas_na_fonte: 'propostas na fonte', de_prefeituras: 'propostas de prefeituras', programas: 'programas', proponentes_pendentes: 'cadastros sem resposta',
    concorreram_2026: 'prefeitos candidatos a outro cargo em 2026', dirigentes: 'prefeitos e vices que dirigem partido', linhas_orgaos: 'dirigentes de partido lidos',
    prefeituras: 'prefeituras no cadastro', vistas: 'prefeituras já lidas', com_mandato: 'com prefeito informado', lidas_agora: 'lidas agora', sem_par: 'sem município correspondente',
    associacoes: 'diários de associações', com_edicao_recente: 'com edição recente', paginas_lidas: 'páginas lidas agora', atos_sc: 'atos de Santa Catarina lidos', assinaturas: 'assinaturas de prefeito guardadas',
    manchetes: 'manchetes guardadas', arquivos_lidos: 'arquivos lidos', sem_resposta: 'arquivos sem resposta', materias_em_portugues: 'matérias em português', megabytes: 'megabytes lidos',
    sites_vistos: 'sites já lidos', com_nome: 'com o nome do prefeito', recusam: 'recusam acesso automático', sem_site: 'sem site no endereço padrão', lidos_agora: 'lidos agora', fila: 'por ler',
    emendas: 'linhas de emenda', convenios: 'convênios', parcerias: 'parcerias', favorecidos: 'pagamentos por favorecido', movimentos: 'mudanças entre arquivos', arquivo_bytes: 'tamanho do arquivo (bytes)', bytes: 'tamanho do arquivo (bytes)',
  };
  function dur(s) { return s == null ? '—' : s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${s % 60} s`; }
  // atualização rápida dos horários do dia (agenda, pauta, votações recentes, tramitação), quando é mais nova que a completa
  function rapida(f) { return f.rapida_em && f.rapida_em > (f.ultimo_sucesso || '') ? f.rapida_em : null; }

  // quem está no cargo de prefeito: quantos confirmados, por quantas fontes, e o resultado da amostra conferida todo mês
  const PROVA = { A: 'Ato assinado no diário oficial, ou matéria lida, com a data', B: 'Dois cadastros ou mais com o mesmo nome', C: 'Um cadastro só' };
  function prefeitos(c, mud) {
    if (!c || !c.graus) return '';
    const cifra = (n, r) => `<div class="cifra"><span class="cifra__n">${n}</span><span class="cifra__r">${r}</span></div>`;
    return `<section class="bloco" id="prefeitos"><div class="bloco__top"><h2>Prefeitos no cargo</h2><span class="contagem">${num(c.municipios)} municípios, em ${P.data(c.calculado_em)}</span></div>
      <div class="cifras">${cifra(num(c.confirmados), 'com o prefeito confirmado')}${cifra(`<a href="/municipios?aba=prefeitos&prefeito=confirmar">${num(c.a_confirmar)}</a>`, 'a confirmar')}${cifra(`<a href="/municipios?aba=prefeitos&prefeito=mudou">${num(c.fora_do_eleito)}</a>`, 'trocaram de prefeito desde a eleição de 2024')}${cifra(num(c.partido_atual), 'com o partido atual conhecido')}</div>
      <p class="nota">${num(c.confirmados_30_dias)} foram conferidos nos últimos 30 dias e ${num(c.duas_fontes)} têm duas fontes ou mais. ${c.auditados ? `Na amostra conferida à mão até ${P.data(c.auditado_em)}, ${num(c.auditados_certos)} de ${num(c.auditados)} nomes estavam certos.` : ''}${c.leitura_em ? ` Última leitura dos casos em dúvida: ${P.data(c.leitura_em)}.` : ''} <a href="/sobre#prefeitos">Como é feito</a></p>
      <h3 style="margin-top:22px">Que prova sustenta cada nome</h3><div id="tProva"></div>
      <p class="nota">Acerto: nos municípios em que o prefeito também assinou ato no diário oficial, o painel refaz a conta só com os cadastros e compara o nome com o de quem assinou.</p>
      <h3 style="margin-top:22px">Trocas registradas na base</h3>${mud.linhas.length ? '<div id="tTrocas"></div>' : `<p class="vazio">Nenhuma troca de prefeito ou de partido desde ${P.data(mud.desde)}, quando o registro começou.</p>`}</section>`;
  }

  function tabelasPrefeitos(c, mud) {
    const parte = ([certos, total]) => total ? `${num(certos)} de ${num(total)}` : '';
    P.tabela('#tProva', {
      linhas: ['A', 'B', 'C'].map(g => ({ id: g, grau: g, prova: PROVA[g], n: c.graus[g], diario: c.diarios_graus[g] ? parte(c.diarios_graus[g]) : '', mao: parte(c.auditoria_graus[g]) })), nomeCsv: 'prefeitos_grau_de_prova', semOrdem: true,
      colunas: [{ id: 'grau', rot: 'Grau', cls: 'nw' }, { id: 'prova', rot: 'O que prova' }, { id: 'n', rot: 'Municípios', cls: 'n', html: x => `<a href="/municipios?aba=prefeitos&prova=${x.grau}">${num(x.n)}</a>` },
        { id: 'diario', rot: 'Acerto contra o diário', cls: 'n', html: x => x.diario || (x.grau === 'A' ? 'é a própria prova' : '—') }, { id: 'mao', rot: 'Acerto na amostra lida à mão', cls: 'n', html: x => x.mao || '—' }],
    });
    if (mud.linhas.length) P.tabela('#tTrocas', {
      linhas: mud.linhas.map(l => Object.fromEntries(['em', 'ibge', 'municipio', 'uf', 'tipo', 'antes', 'depois', 'desde', 'grau', 'fonte', 'url'].map((k, i) => [k, l[i]]))), nomeCsv: 'prefeitos_trocas', limite: 15, ordenar: 'em', dir: 'desc',
      colunas: [{ id: 'em', rot: 'Registrada em', cls: 'nw', html: x => P.data(x.em), ordem: 'desc' }, { id: 'municipio', rot: 'Município', v: x => `${x.municipio} (${x.uf})`, html: x => `<a href="/municipio?id=${x.ibge}#prefeitura">${esc(x.municipio)}</a> (${x.uf})` },
        { id: 'tipo', rot: 'O que mudou' }, { id: 'antes', rot: 'Antes' }, { id: 'depois', rot: 'Depois' }, { id: 'desde', rot: 'Desde', cls: 'nw', v: x => !x.desde ? '' : x.desde.length >= 10 ? P.data(x.desde) : x.desde.split('-').reverse().join('/') },
        { id: 'fonte', rot: 'Fonte', html: x => x.url ? `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.fonte)}</a>` : esc(x.fonte) }],
      csvColunas: [{ id: 'em', rot: 'Registrada em' }, { id: 'ibge', rot: 'Código do IBGE' }, { id: 'municipio', rot: 'Município' }, { id: 'uf', rot: 'UF' }, { id: 'tipo', rot: 'O que mudou' }, { id: 'antes', rot: 'Antes' }, { id: 'depois', rot: 'Depois' },
        { id: 'desde', rot: 'Desde' }, { id: 'grau', rot: 'Grau de prova' }, { id: 'fonte', rot: 'Fonte' }, { id: 'url', rot: 'Endereço' }],
    });
  }

  document.addEventListener('DOMContentLoaded', async () => {
    const el = document.getElementById('saude');
    let s, meta, pref, mud;
    try { [s, meta, pref, mud] = await Promise.all([json('saude.json'), json('meta.json'), json('prefeitos_cobertura.json').catch(() => null), json('prefeitos_mudancas.json').catch(() => ({ desde: null, linhas: [] }))]); } catch (e) { P.falha(el, e, 'o relatório de saúde'); return; }
    const fs = Object.entries(s.fontes);
    const ok = fs.filter(([, f]) => f.ok).length;
    const rec = s.execucao.recortes || {};
    el.innerHTML = `<section class="bloco"><div class="cifras cifras--faixa">
        <div class="cifra"><span class="cifra__n ${ok === fs.length ? 'ok' : 'ruim'}">${ok} de ${fs.length}</span><span class="cifra__r">fontes atualizadas na última execução</span></div>
        <div class="cifra"><span class="cifra__n">${dataHora(s.execucao.fim)}</span><span class="cifra__r">fim da última execução (horário de Brasília)</span></div>
        <div class="cifra"><span class="cifra__n ${rec.ok ? 'ok' : 'ruim'}">${rec.ok ? 'Aprovados' : 'Reprovados'}</span><span class="cifra__r">dados do site na conferência final${rec.ok ? '' : ': vale a versão anterior'}</span></div></div></section>
      <section class="bloco"><div class="bloco__top"><h2>Fontes</h2></div><div id="tFontes"></div></section>
      ${prefeitos(pref, mud)}
      ${fs.map(([id, f]) => `<section class="bloco"><div class="bloco__top"><h3>${esc(f.nome)}</h3><span class="estado ${f.ok ? 'ok' : 'ruim'}">${f.ok ? 'Atualizada' : 'Falhou'}</span></div>
        ${f.ok ? '' : `<p class="erro">${esc(f.mensagem || 'falha sem mensagem')}${f.ultimo_sucesso ? ` · vale o dado coletado em ${dataHora(f.ultimo_sucesso)}${rapida(f) ? `, com atualização rápida em ${dataHora(rapida(f))}` : ''}` : ' · sem dado anterior: os blocos desta fonte ficam vazios'}</p>`}
        <details><summary class="lnk">Regras de validação (${(f.regras || []).length})</summary>${regras(f.regras)}</details>
        ${f.resumo ? `<p class="nota">${Object.entries(f.resumo).filter(([k, v]) => typeof v === 'number').map(([k, v]) => `${esc(CONTAGENS[k] || k.replace(/_/g, ' '))}: <b>${/^(ano_|ultimo_mes)/.test(k) ? v : num(Math.round(v))}</b>`).join(' · ')}</p>` : ''}
        ${(f.resumo && f.resumo.avisos || []).map(a => `<p class="nota atencao">${esc(a)}</p>`).join('')}</section>`).join('')}
      <section class="bloco"><div class="bloco__top"><h2>Conferência final dos dados do site</h2></div><p class="bloco__sub">Feita depois de juntar as fontes e antes de publicar. Se uma regra falha, o site fica com a versão anterior.</p>${regras(rec.regras)}</section>
      <section class="bloco"><div class="bloco__top"><h2>Histórico de execuções</h2><span class="contagem">últimas ${num(s.historico.length)}</span></div><div id="tHist"></div></section>
      <section class="bloco"><div class="bloco__top"><h2>Proposições com pendência na fonte</h2></div>
        <p class="bloco__sub">Casos que o painel não resolve sozinho. Proposição do Executivo achada no Senado com o mesmo tipo, número e ano, mas sem indicação de que veio da Câmara: fica fora da ligação até conferência. Número repetido em dois registros da Câmara: vale o mais antigo.</p><div id="tLig"></div></section>`;
    if (pref && pref.graus) tabelasPrefeitos(pref, mud);
    P.tabela('#tFontes', {
      linhas: fs.map(([id, f]) => Object.assign({ id }, f)), nomeCsv: 'saude_fontes', semOrdem: true, limite: 10,
      colunas: [{ id: 'nome', rot: 'Fonte' }, { id: 'ok', rot: 'Estado', bloco: 'dest', v: f => f.ok ? 'Atualizada' : 'Falhou', html: f => `<span class="estado ${f.ok ? 'ok' : 'ruim'}">${f.ok ? 'Atualizada' : 'Falhou'}</span>` },
        { id: 'ultimo_sucesso', rot: 'Coleta completa em uso', cls: 'nw', html: f => dataHora(f.ultimo_sucesso) },
        { id: 'rapida_em', rot: 'Atualização rápida', cls: 'nw', v: f => rapida(f) || '', html: f => rapida(f) ? dataHora(rapida(f)) : '—' }, { id: 'ultima_tentativa', rot: 'Última tentativa', cls: 'nw', html: f => dataHora(f.ultima_tentativa) },
        { id: 'segundos', rot: 'Duração', cls: 'n', html: f => dur(f.segundos) }],
    });
    P.tabela('#tHist', {
      linhas: s.historico.slice().reverse(), nomeCsv: 'historico_execucoes', limite: 15, ordenar: 'inicio', dir: 'desc',
      colunas: [{ id: 'inicio', rot: 'Início', cls: 'nw', html: h => dataHora(h.inicio), ordem: 'desc' },
        { id: 'modo', rot: 'Tipo', v: h => ({ rapida: 'rápida', recortes: 'só montagem' })[h.modo] || 'completa' },
        { id: 'fontes', rot: 'Fontes', v: h => Object.entries(h.fontes).map(([f, r]) => `${f}: ${r.ok ? 'ok' : 'falhou'}`).join(', ') || 'sem coleta',
          html: h => Object.keys(h.fontes).length ? Object.entries(h.fontes).map(([f, r]) => `<span class="${r.ok ? '' : 'ruim'}">${esc(P.FONTES[f] || f)}: ${r.ok ? 'ok' : 'falhou'}</span>`).join('<br>') : '<small>sem coleta: só a montagem dos dados do site</small>' },
        { id: 'recortes_ok', rot: 'Conferência final', bloco: 'dest', htmlBloco: h => `<span class="${h.recortes_ok ? 'ok' : 'ruim'}">dados ${h.recortes_ok ? 'aprovados' : 'reprovados'}</span>`, v: h => h.recortes_ok ? 'aprovados' : 'reprovados', html: h => `<span class="${h.recortes_ok ? 'ok' : 'ruim'}">${h.recortes_ok ? 'aprovados' : 'reprovados'}</span>` },
        { id: 'fim', rot: 'Fim', cls: 'nw', html: h => dataHora(h.fim) }],
    });
    P.tabela('#tLig', {
      linhas: s.sem_ligacao || [], nomeCsv: 'proposicoes_com_pendencia', limite: 20, vazio: 'Nenhum caso pendente.',
      colunas: [{ id: 'chave', rot: 'Proposição', v: x => rotProp(x.chave), html: x => lProp(x.chave) }, { id: 'motivo', rot: 'Motivo', cls: 'larga' }],
    });
  });
})();
