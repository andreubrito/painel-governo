/* Saúde dos dados: uma linha por fonte, que abre com o que se contou e conferiu; os prefeitos no cargo; a conferência final;
   o histórico das execuções e as proposições com pendência na fonte. */
(function () {
  'use strict';
  const { esc, json, num, data, dataHora, rotProp, lProp } = P;
  const { fx, q } = Q;
  const NIVEL = { ok: ['ok', 'Ok'], aviso: ['atencao', 'Aviso'], erro: ['ruim', 'Erro'] };

  // a conferência sai da coleta com o nome interno do campo e o número cru; aqui vira português
  const CAMPO = { camara: 'Câmara', senado: 'Senado', siglaTipo: 'tipo', numero: 'número', id: 'identificador' };
  function legivel(m) {
    let t = String(m).replace(/(^|; )(\w+)(?=: )/g, (_, a, k) => a + (CAMPO[k] || CONTAGENS[k] || k)).replace(/ sem (siglaTipo|numero|id)(?=:)/, (_, k) => ` sem ${CAMPO[k]}`);
    if (/meses, de|último mês/.test(t)) t = t.replace(/\b(20\d\d)(0[1-9]|1[0-2])\b/g, '$2/$1');
    return P.maiuscula(t.replace(/(\d)\.(\d+)(?=%| bilh)/g, '$1,$2').replace(/(^|[^\d./,-])(\d{4,})(?![\d/]|[.,]\d)/g, (_, a, x) => a + (/^20\d\d$/.test(x) ? x : num(+x))).replace(/(^|\D)1 dias\b/, (_, a) => a + '1 dia'));
  }
  const regras = rs => !rs || !rs.length ? '<p class="nota">Sem regras registradas nesta execução.</p>'
    : `<ul class="rgr">${rs.map(([n, m]) => `<li><span>${esc(legivel(m))}</span><span class="estado ${(NIVEL[n] || [''])[0]}">${NIVEL[n] ? NIVEL[n][1] : esc(n)}</span></li>`).join('')}</ul>`;
  // o que cada coletor contou, com o nome que se usa na tela (chave sem nome aqui aparece como veio, sem o sublinhado)
  const CONTAGENS = {
    discursos: 'discursos guardados', pendentes: 'parlamentares ainda sem a legislatura inteira',
    deputados_em_exercicio: 'deputados em exercício', senadores_em_exercicio: 'senadores em exercício', senadores_legislaturas: 'senadores das três últimas legislaturas', resultados_plenario: 'itens apreciados no Plenário do Senado', partidos: 'partidos', comissoes: 'comissões',
    votacoes: 'votações', votos: 'votos individuais', proposicoes: 'proposições', executivo: 'proposições do Executivo', orgaos_citados: 'órgãos com nome por extenso',
    eventos: 'eventos da agenda', votacoes_recentes: 'votações recentes', tramitacoes_atualizadas: 'tramitações atualizadas', orientacoes: 'orientações de bancada',
    processos_ligados: 'proposições da Câmara achadas no Senado', mpv_tramitando: 'medidas provisórias em tramitação', prazos: 'prazos', vetos: 'vetos',
    processos_presidencia: 'matérias de autoria da Presidência', deputados_2027: 'deputados eleitos para 2027', senadores_2027: 'senadores na composição de 2027',
    municipios: 'municípios', ufs: 'estados', ano_populacao: 'ano da população', ano_censo: 'ano do Censo', ano_pib: 'ano do PIB', populacao: 'habitantes', sem_pib: 'municípios sem PIB na fonte',
    municipios_min: 'municípios no mapa do país', pontos: 'pontos dos contornos', candidaturas: 'candidaturas', parlamentares: 'pessoas com histórico', procurados: 'pessoas procuradas', cargos: 'deputados com os cargos lidos',
    empenhos: 'notas de empenho', baixados: 'arquivos baixados agora', codigos: 'códigos diferentes', plano_te: 'planos de trabalho de transferência especial', linhas: 'pagamentos lidos', municipios_com_prefeito_eleito: 'municípios com prefeito eleito',
    vereadores_2024: 'vereadores eleitos em 2024', vereadores_com_votos: 'vereadores com os votos lidos', suplementares: 'eleições suplementares', linhas_votos: 'somas de voto por candidato e município', municipios_2026: 'municípios com votos de 2026', votos_presidente_1t: 'votos para presidente no 1º turno',
    meses: 'meses', ultimo_mes: 'último mês', familias: 'famílias no Bolsa Família', valor: 'valor (R$)', empreendimentos: 'empreendimentos', uh_ogu: 'moradias subsidiadas', uh_entregues: 'moradias entregues', linhas_fgts: 'linhas do FGTS', uh_fgts: 'moradias financiadas pelo FGTS',
    vagas: 'vagas ativas', ocupadas: 'vagas ocupadas', propostas: 'propostas selecionadas lidas', propostas_na_fonte: 'propostas na fonte', de_prefeituras: 'propostas de prefeituras', programas: 'programas', proponentes_pendentes: 'cadastros sem resposta',
    estados: 'estados e Distrito Federal', estados_com: 'estados com requisito a comprovar', municipios_com: 'municípios com requisito a comprovar', itens: 'requisitos fiscais',
    concorreram_2026: 'prefeitos candidatos a outro cargo em 2026', dirigentes: 'prefeitos e vices que dirigem partido', com_registro: 'municípios com registro de partido depois da eleição', linhas_orgaos: 'dirigentes de partido lidos',
    prefeituras: 'prefeituras no cadastro', vistas: 'prefeituras já lidas', com_mandato: 'com prefeito informado', lidas_agora: 'lidas agora', sem_par: 'sem município correspondente',
    associacoes: 'diários de associações', com_edicao_recente: 'com edição recente', paginas_lidas: 'páginas lidas agora', atos_sc: 'atos de Santa Catarina lidos', assinaturas: 'assinaturas de prefeito guardadas',
    decisoes: 'decisões do Supremo', com_norma: 'com a norma julgada', normas_citadas: 'normas julgadas', acordaos_lidos: 'decisões lidas agora', projetos: 'projetos acompanhados',
    publicacoes: 'publicações na página', com_publicacao: 'ministérios com publicação', capas: 'capas das publicações', candidatas: 'arquivos que podem ser publicação', acervo_por_ler: 'portais com acervo por ler', arquivos_abertos: 'arquivos abertos agora', sairam_do_portal: 'arquivos que saíram do portal',
    manchetes: 'manchetes guardadas', arquivos_lidos: 'arquivos lidos', sem_resposta: 'arquivos sem resposta', materias_em_portugues: 'matérias em português', megabytes: 'megabytes lidos',
    vistos: 'municípios já lidos', relatorios_novos: 'relatórios novos', sites_vistos: 'sites já lidos', com_nome: 'com o nome do prefeito', recusam: 'recusam acesso automático', sem_site: 'sem site no endereço padrão', lidos_agora: 'lidos agora', fila: 'por ler',
    emendas: 'linhas de emenda', convenios: 'convênios', parcerias: 'parcerias', favorecidos: 'pagamentos por favorecido', movimentos: 'mudanças entre arquivos', arquivo_bytes: 'tamanho do arquivo', bytes: 'tamanho do arquivo',
  };
  const contagem = (k, v) => /^ano_/.test(k) ? v : /^ultimo_mes/.test(k) ? `${String(v).slice(4)}/${String(v).slice(0, 4)}` : /^(arquivo_)?bytes$/.test(k) ? `${Q.n(v / 1e6, 1)} MB` : num(Math.round(v));
  const dur = s => s == null ? '' : (s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${s % 60} s`).replace(/ /g, '\u00a0');
  // atualização rápida dos horários do dia (agenda, pauta, votações recentes, tramitação), quando é mais nova que a completa
  const rapida = f => f.rapida_em && f.rapida_em > (f.ultimo_sucesso || '') ? f.rapida_em : null;

  // por que a fonte falhou, em português: [padrão do registro, frase]; o registro técnico, com o endereço, vai embaixo, menor
  const MOTIVOS = [[/validação: (.+)/s, m => `O dado veio, mas não passou na conferência: ${legivel(m[1])}`, true], [/sem tempo para coletar/, () => 'Não houve tempo de ler esta fonte nesta atualização', true],
    [/HTTP (?:Error )?(4\d\d)/, m => `O servidor da fonte recusou o pedido (erro ${m[1]})`], [/HTTP (?:Error )?(5\d\d)/, m => `O servidor da fonte respondeu com erro (${m[1]})`],
    [/timed out|esgotado/, () => 'O servidor da fonte não respondeu a tempo'], [/RemoteDisconnected|Connection (?:reset|refused|aborted)|IncompleteRead/, () => 'O servidor da fonte encerrou a conexão sem responder'],
    [/CERTIFICATE_VERIFY_FAILED.*expired/, () => 'O certificado de segurança do servidor da fonte está vencido'], [/download incompleto/, () => 'O arquivo da fonte chegou incompleto'], [/https?:.*(?:URLError|OSError|ConnectionError)/, () => 'O painel não conseguiu abrir a conexão com a fonte'],
    [/^(?:RuntimeError|FalhaDeColeta): (?!https?:)(.+)/s, m => `A leitura parou: ${m[1]}`, true], [/^ainda não foi lida$/, () => 'Esta fonte ainda não foi lida', true], [/^/, () => 'O painel não conseguiu ler o que a fonte enviou']];
  function motivo(m) {
    const t = String(m || 'sem registro'), [re, frase, basta] = MOTIVOS.find(([r]) => r.test(t));
    return [`${esc(frase(t.match(re)))}.`, basta ? '' : `<p class="sub fnt__m">Registro técnico: ${esc(t.replace(/(https?:[^\s?]+)\?\S*?(?=:?\s|$)/g, '$1').slice(0, 400))}</p>`];
  }

  // ---------- fontes ----------
  function linhaFonte([id, f]) {
    const [nome, ...resto] = f.nome.split(' — '), avisos = (f.regras || []).filter(r => r[0] !== 'ok').map(r => r[1]).concat((f.resumo && f.resumo.avisos) || []);
    const [porque, tecnico] = f.ok ? ['', ''] : motivo(f.mensagem);
    const nums = Object.entries(f.resumo || {}).filter(([k, v]) => typeof v === 'number' && !/^formato_/.test(k));   // formato_: versão do arquivo guardado, uso interno
    return `<details class="fnt" id="f-${esc(id)}"${f.ok ? '' : ' open'}><summary><span><b>${esc(nome)}</b>${resto.length ? `<span class="sub">${esc(resto.join(', '))}</span>` : ''}</span>
        <span class="fnt__d">${f.ultimo_sucesso ? dataHora(f.ultimo_sucesso) : 'sem dado'}${rapida(f) ? `<span class="sub">rápida em ${dataHora(rapida(f))}</span>` : ''}</span>
        <span class="estado ${f.ok ? avisos.length ? 'atencao' : 'ok' : 'ruim'}">${f.ok ? avisos.length ? `${num(avisos.length)} ${avisos.length === 1 ? 'aviso' : 'avisos'}` : 'Atualizada' : 'Falhou'}</span></summary>
      <div class="fnt__c">${f.ok ? '' : `<p class="erro">${porque} ${f.ultimo_sucesso ? `Vale o dado coletado em ${dataHora(f.ultimo_sucesso)}${rapida(f) ? `, com atualização rápida em ${dataHora(rapida(f))}` : ''}.` : 'Sem dado anterior: os blocos desta fonte ficam vazios.'}</p>`}
        ${nums.length ? `<dl>${nums.map(([k, v]) => `<div><dt>${esc(CONTAGENS[k] || k.replace(/_/g, ' '))}</dt><dd>${contagem(k, v)}</dd></div>`).join('')}</dl>` : ''}
        <h4>O que se conferiu</h4>${regras(f.regras)}${((f.resumo && f.resumo.avisos) || []).map(a => `<p class="nota atencao">${esc(a)}</p>`).join('')}
        <p class="sub">Última tentativa em ${dataHora(f.ultima_tentativa)}${f.segundos != null ? `, em ${dur(f.segundos)}` : ''}.</p>${tecnico}</div></details>`;
  }
  function fontes(fs) {
    return Q.porTema(fs.map(x => x[0])).map(([t, ids]) => `<h3 class="tit3">${t}</h3>${ids.map(k => linhaFonte(fs.find(x => x[0] === k))).join('')}`).join('');
  }

  // ---------- quem está no cargo de prefeito: quantos confirmados, por quantas fontes, e o resultado da amostra conferida todo mês ----------
  const PROVA = { A: 'Ato assinado no diário oficial, ou matéria lida, com a data', B: 'Dois cadastros ou mais com o mesmo nome', C: 'Um cadastro só' };
  function prefeitos(c, mud, sai) {
    if (!c || !c.graus) return '';
    const l = (k, v) => `<a href="/municipios?aba=prefeitos&prefeito=${k}">${num(v)}</a>`;
    const sig = (c.auditoria_partido || []).reduce((t, x) => t + x, 0);
    return `<div id="prefeitos">${fx(q('', 'Prefeitos no cargo', `${num(c.municipios)} municípios, em ${data(c.calculado_em)}`, Q.regs([['Com o prefeito confirmado', num(c.confirmados), '', `${num(c.confirmados_30_dias)} nos últimos 30 dias`], ['A confirmar', l('confirmar', c.a_confirmar), '', 'sem fonte com data, ou com fontes que divergem'],
        ['Trocaram de prefeito', l('mudou', c.fora_do_eleito), '', 'desde a eleição de 2024'], ['Com o partido atual conhecido', num(c.partido_atual), '', c.lista_filiados ? `lista de filiados de ${data(c.lista_filiados)} e provas mais novas` : 'nos demais vale o da eleição']])
        + `<p class="fonte">${c.auditados ? `Na amostra conferida à mão até ${data(c.auditado_em)}, ${num(c.auditados_certos)} de ${num(c.auditados)} nomes estavam certos${sig ? `, e ${num(c.auditoria_partido[0])} de ${num(sig)} siglas de partido` : ''}. ` : ''}${c.leitura_em ? `Última leitura dos casos em dúvida: ${data(c.leitura_em)}. ` : ''}<a href="/sobre#prefeitos">Como é feito</a></p>`),
      q('', 'Que prova sustenta cada nome', '', '<div id="tProva"></div><p class="fonte">Acerto: onde o prefeito também assinou ato no diário oficial, o painel refaz a conta só com os cadastros e compara o nome com o de quem assinou.</p>'))}
      ${sai.linhas.length ? fx(q('', 'Por que o prefeito eleito saiu', `${num(c.fora_do_eleito)} cidades em que quem venceu em 2024 não está no cargo hoje`, `<div id="tMotivos"></div><p class="fonte">Uma cidade conta uma vez, pelo que tirou do cargo quem venceu em 2024. Afastamento já desfeito não entra. A renúncia para concorrer vem do registro de candidaturas do TSE; as outras, de notícia ou ato lido, com o endereço.</p>`),
        q('', 'Cidade por cidade', 'Quem saiu, quando e onde está escrito', '<div id="tSaidas"></div><p class="fonte">“Até” é o prazo da renúncia de quem concorreu em 2026, ou a posse de quem assumiu, se veio antes: o TSE não publica o dia.</p>')) : ''}
      ${fx(q('i', 'Trocas registradas na base', '', mud.linhas.length ? '<div id="tTrocas"></div>' : `<p class="vazio">Nenhuma troca de prefeito ou de partido desde ${data(mud.desde)}, quando o registro começou.</p>`))}</div>`;
  }
  function tabelasPrefeitos(c, mud, sai) {
    const dia = d => !d ? '' : d.length >= 10 ? data(d) : d.split('-').reverse().join('/');
    if (sai.linhas.length) {
      const nome = k => sai.motivos[k] || 'ainda sem leitura';
      P.tabela('#tMotivos', {
        linhas: Object.entries(c.saidas_por || {}).map(([k, v]) => ({ id: k, motivo: P.maiuscula(nome(k)), n: v })), nomeCsv: 'prefeitos_saidas_por_motivo', ordenar: 'n', dir: 'desc', semOrdem: true, contagem: () => '',
        colunas: [{ id: 'motivo', rot: 'O que houve' }, { id: 'n', rot: 'Cidades', cls: 'n', html: x => num(x.n) }],
      });
      P.tabela('#tSaidas', {
        linhas: sai.linhas.map(l => Object.fromEntries(sai.campos.map((k, i) => [k, l[i]]))).map(x => Object.assign(x, { dia: x.saiu_em || x.saiu_ate || '' })), nomeCsv: 'prefeitos_saidas', limite: 10, ordenar: 'dia', dir: 'desc', contagem: n => `${num(n)} saídas`,
        colunas: [{ id: 'dia', rot: 'Quando', cls: 'nw', bloco: 'dest', html: x => x.saiu_em ? dia(x.saiu_em) : x.saiu_ate ? `até ${dia(x.saiu_ate)}` : 'sem data', ordem: 'desc' },
          { id: 'municipio', rot: 'Município', bloco: 'tit', v: x => `${x.municipio} (${x.uf})`, html: x => `<a href="/municipio?id=${x.ibge}&aba=politica#prefeitura">${esc(x.municipio)}</a> (${x.uf})` },
          { id: 'saiu', rot: 'Quem saiu', html: x => `${esc(x.saiu)}${x.partido ? ` <span class="nada">${esc(P.partido(x.partido))}</span>` : ''}` },
          { id: 'motivo', rot: 'O que houve', html: x => `${esc(P.maiuscula(x.motivo))}<span class="sub"><a href="${esc(x.endereco)}" target="_blank" rel="noopener">${esc(x.fonte)}</a></span>` }],
        csvColunas: [['ibge', 'Código do IBGE'], ['municipio', 'Município'], ['uf', 'UF'], ['saiu', 'Quem saiu'], ['partido', 'Partido na eleição'], ['motivo', 'O que houve'], ['pode_voltar', 'Pode voltar', x => x.pode_voltar ? 'sim' : 'não'], ['saiu_em', 'Saiu em'],
          ['saiu_ate', 'Saiu até'], ['tomou_posse', 'Tomou posse', x => x.tomou_posse ? 'sim' : 'não'], ['detalhe', 'Detalhe'], ['fonte', 'Fonte'], ['endereco', 'Endereço'], ['fonte_data', 'Data da fonte']].map(([id, rot, v]) => v ? { id, rot, v } : { id, rot, v: x => x[id] || '' }),
      });
    }
    const parte = ([certos, total]) => total ? `${num(certos)} de ${num(total)}` : '';
    P.tabela('#tProva', {
      linhas: ['A', 'B', 'C'].map(g => ({ id: g, grau: g, prova: PROVA[g], n: c.graus[g], diario: c.diarios_graus[g] ? parte(c.diarios_graus[g]) : '', mao: parte(c.auditoria_graus[g]) })), nomeCsv: 'prefeitos_grau_de_prova', semOrdem: true, contagem: () => '',
      colunas: [{ id: 'prova', rot: 'O que prova' }, { id: 'n', rot: 'Municípios', cls: 'n', html: x => `<a href="/municipios?aba=prefeitos&prova=${x.grau}">${num(x.n)}</a>` },
        { id: 'diario', rot: 'Acerto contra o diário', cls: 'n', html: x => x.diario || (x.grau === 'A' ? 'é a própria prova' : '—') }].concat(c.auditados ? [{ id: 'mao', rot: 'Acerto na amostra lida à mão', cls: 'n', html: x => x.mao || '—' }] : []),
    });
    if (mud.linhas.length) P.tabela('#tTrocas', {
      linhas: mud.linhas.map(l => Object.fromEntries(['em', 'ibge', 'municipio', 'uf', 'tipo', 'antes', 'depois', 'desde', 'grau', 'fonte', 'url'].map((k, i) => [k, l[i]]))), nomeCsv: 'prefeitos_trocas', limite: 15, ordenar: 'em', dir: 'desc',
      colunas: [{ id: 'em', rot: 'Registrada em', cls: 'nw', html: x => data(x.em), ordem: 'desc' }, { id: 'municipio', rot: 'Município', v: x => `${x.municipio} (${x.uf})`, html: x => `<a href="/municipio?id=${x.ibge}#prefeitura">${esc(x.municipio)}</a> (${x.uf})` },
        { id: 'tipo', rot: 'O que mudou' }, { id: 'antes', rot: 'Antes' }, { id: 'depois', rot: 'Depois' }, { id: 'desde', rot: 'Desde', cls: 'nw', v: x => !x.desde ? '' : x.desde.length >= 10 ? data(x.desde) : x.desde.split('-').reverse().join('/') },
        { id: 'fonte', rot: 'Fonte', html: x => x.url ? `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.fonte)}</a>` : esc(x.fonte) }],
      csvColunas: [{ id: 'em', rot: 'Registrada em' }, { id: 'ibge', rot: 'Código do IBGE' }, { id: 'municipio', rot: 'Município' }, { id: 'uf', rot: 'UF' }, { id: 'tipo', rot: 'O que mudou' }, { id: 'antes', rot: 'Antes' }, { id: 'depois', rot: 'Depois' },
        { id: 'desde', rot: 'Desde' }, { id: 'grau', rot: 'Grau de prova' }, { id: 'fonte', rot: 'Fonte' }, { id: 'url', rot: 'Endereço' }],
    });
  }

  document.addEventListener('DOMContentLoaded', async () => {
    const el = document.getElementById('saude');
    let s, pref, mud, sai;
    try { [s, pref, mud, sai] = await Promise.all([json('saude.json'), json('prefeitos_cobertura.json').catch(() => null), json('prefeitos_mudancas.json').catch(() => ({ desde: null, linhas: [] })), json('prefeitos_saidas.json').catch(() => ({ linhas: [] }))]); } catch (e) { P.falha(el, e, 'o relatório de saúde'); return; }
    const fs = Object.entries(s.fontes), ruins = fs.filter(([, f]) => !f.ok), rec = s.execucao.recortes || {}, rs = rec.regras || [], fora = rs.filter(r => r[0] !== 'ok');
    const curto = f => f.nome.split(' — ')[0].replace(/ \(.*\)/, '');
    el.innerHTML = `<div class="fch"><p class="frase">${ruins.length ? `<b class="ruim">${num(ruins.length)}</b> de ${num(fs.length)} fontes ${ruins.length === 1 ? 'falhou' : 'falharam'} (${ruins.map(([, f]) => esc(curto(f))).join(', ')}): vale o último dado bom.` : `As <b>${num(fs.length)}</b> fontes estão atualizadas.`} A última execução terminou em ${dataHora(s.execucao.fim)}, e os dados do site ${rec.ok ? `passaram na conferência final, com ${num(rs.length)} regras` : 'não passaram na conferência final: o site continua com a versão anterior'}.</p>
      ${fx(q('i', 'Fontes', 'Toque numa fonte para ver o que ela trouxe e o que se conferiu. A data é a da coleta em uso no site.', fontes(fs) + `<div class="acoes">${Q.csv('saude_fontes', [['Fonte', x => x[1].nome], ['Estado', x => x[1].ok ? 'Atualizada' : 'Falhou'], ['Coleta completa em uso', x => x[1].ultimo_sucesso], ['Atualização rápida', x => rapida(x[1])], ['Última tentativa', x => x[1].ultima_tentativa], ['Duração em segundos', x => x[1].segundos], ['Mensagem', x => x[1].ok ? '' : x[1].mensagem]], fs)}</div>`))}
      ${prefeitos(pref, mud, sai)}
      ${fx(q('', 'Conferência final dos dados do site', 'Feita depois de juntar as fontes e antes de publicar. Se uma regra falha, o site fica com a versão anterior.', `${fora.length ? regras(fora) : ''}<details class="fnt fnt--s"><summary><span>${fora.length ? `As outras ${num(rs.length - fora.length)} regras passaram` : `As ${num(rs.length)} regras passaram`}</span></summary><div class="fnt__c">${regras(rs.filter(r => r[0] === 'ok'))}</div></details>`),
        q('', 'Últimas execuções', 'Completa todo dia às 6h07; rápida às 13h07 e às 18h07, de segunda a quinta, com agenda, pauta, votações recentes, tramitação do Executivo, prazos e as fontes que falharam na última leitura', '<div id="tHist"></div>'))}
      ${fx(q('i', 'Proposições com pendência na fonte', 'Casos que o painel não resolve sozinho: a do Executivo achada no Senado com o mesmo número, mas sem indicação de que veio da Câmara, e o número repetido em dois registros da Câmara, em que vale o mais antigo.', '<div id="tLig"></div>'))}</div>`;
    if (pref && pref.graus) tabelasPrefeitos(pref, mud, sai);
    P.tabela('#tHist', {
      linhas: s.historico.slice().reverse(), nomeCsv: 'historico_execucoes', limite: 6, ordenar: 'inicio', dir: 'desc', semOrdem: true, contagem: () => '',
      colunas: [{ id: 'inicio', rot: 'Início', cls: 'nw', html: h => dataHora(h.inicio), ordem: 'desc' },
        { id: 'fontes', rot: 'O que rodou', v: h => Object.entries(h.fontes).map(([f, r]) => `${f}: ${r.ok ? 'ok' : 'falhou'}`).join(', ') || 'só a montagem',
          html: h => { const l = Object.entries(h.fontes), r = l.filter(x => !x[1].ok); return !l.length ? 'só a montagem' : `${{ rapida: 'rápida' }[h.modo] || 'completa'}, ${num(l.length)} ${l.length === 1 ? 'fonte' : 'fontes'}${r.length ? `<span class="sub ruim">falhou: ${r.map(x => esc(P.FONTES[x[0]] || x[0])).join(', ')}</span>` : ''}`; } },
        { id: 'recortes_ok', rot: 'Conferência', bloco: 'dest', htmlBloco: h => `<span class="${h.recortes_ok ? 'ok' : 'ruim'}">dados ${h.recortes_ok ? 'aprovados' : 'reprovados'}</span>`, v: h => h.recortes_ok ? 'aprovados' : 'reprovados', html: h => `<span class="${h.recortes_ok ? 'ok' : 'ruim'}">${h.recortes_ok ? 'aprovados' : 'reprovados'}</span>` }],
      csvColunas: [{ id: 'inicio', rot: 'Início' }, { id: 'fim', rot: 'Fim' }, { id: 'modo', rot: 'Tipo', v: h => ({ rapida: 'rápida', recortes: 'só montagem' })[h.modo] || 'completa' }, { id: 'fontes', rot: 'Fontes', v: h => Object.entries(h.fontes).map(([f, r]) => `${f}: ${r.ok ? 'ok' : 'falhou'}`).join(', ') }, { id: 'ok', rot: 'Conferência final', v: h => h.recortes_ok ? 'aprovados' : 'reprovados' }],
    });
    P.tabela('#tLig', {
      linhas: s.sem_ligacao || [], nomeCsv: 'proposicoes_com_pendencia', limite: 20, vazio: 'Nenhum caso pendente.', contagem: n => `${num(n)} ${n === 1 ? 'caso' : 'casos'}`,
      colunas: [{ id: 'chave', rot: 'Proposição', v: x => rotProp(x.chave), html: x => lProp(x.chave) }, { id: 'motivo', rot: 'Motivo', cls: 'larga' }],
    });
    P.irParaAncora();
  });
})();
