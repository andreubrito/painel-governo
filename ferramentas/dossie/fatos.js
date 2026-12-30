/* Os fatos do dossiê de reunião. Roda na página /admin e, pela linha de comando, dentro da /dossie (ferramentas/dossie/reunir.js a abre e
   injeta este arquivo), com as mesmas funções das fichas (P, Q, T, TM, PP, GV): aqui não se refaz conta que a ficha já faz. Devolve [{ t: grupo, f: fonte, d: data, u: endereço, l: [fato] }];
   fato = texto ou { t: texto, u: endereço próprio, f: fonte própria, d: data própria }. É só destes textos que sai número para o dossiê. */
window.FATOS = (function () {
  'use strict';
  const { json, data } = P, { n, R, pc, part, plural, soma } = Q;
  const site = c => P.CFG.endereco + c, hoje = P.hojeISO(), ANO = +hoje.slice(0, 4);
  const lim = h => { const d = document.createElement('div'); d.innerHTML = String(h == null ? '' : h).replace(/<small>/g, ' · ').replace(/<br>/g, ', '); return d.textContent.replace(/[\u00a0\u202f]/g, ' ').replace(/\s+/g, ' ').trim(); };
  const corta = (t, k) => { t = lim(t); return t.length <= k ? t : t.slice(0, k).replace(/[\s,;:.]+\S*$/, '') + '…'; };
  const dia = f => String((f || {}).atualizado_em || '').slice(0, 10), quem = (nome, p, uf) => `${nome}${p ? ` (${part(p)}${uf ? `-${uf}` : ''})` : ''}`;
  const grupo = (t, f, d, u, l) => { l = l.flat().filter(Boolean); return l.length ? { t, f, d, u, l } : null; };
  const cem = v => v == null ? 'sem dado' : pc(v), menosAnos = k => { const d = new Date(hoje + 'T12:00:00Z'); d.setUTCMonth(d.getUTCMonth() - k); return d.toISOString().slice(0, 10); };
  const conta = (l, f) => { const o = {}; l.forEach(x => { const k = f(x); if (k) o[k] = (o[k] || 0) + 1; }); return Object.entries(o).sort((a, b) => b[1] - a[1]); };
  const talvez = c => json(c).catch(() => null);

  // do que trata cada proposição: o resumo aprovado do painel ou, sem ele, a ementa oficial inteira
  async function oQueE(chaves) {
    const o = {};
    await Promise.all([...new Set(chaves.filter(Boolean))].map(async k => {
      const r = await P.resumoCompleto(k).catch(() => null);
      if (r && r.dica) { o[k] = r.dica; return; }
      const f = await P.proposicaoDaBase(k); if (f && f.ementa) o[k] = `ementa: ${corta(f.ementa, 260)}`;
    }));
    return o;
  }
  const rotulo = k => { const m = String(k).match(/^([A-Z]+)-(\d+)-(\d{4})$/); return m ? `${m[1]} ${m[2]}/${m[3]}` : k; };
  const manchetes = l => (l || []).map(([h, t, ag, fim]) => ({ t: `${data(h.slice(0, 10))}, ${AG[ag] ? AG[ag][0] : ag}: “${lim(t)}”`, f: AG[ag] && AG[ag][0], d: h.slice(0, 10), u: linkManchete(ag, fim) }));
  const AG = { camara: ['Agência Câmara'], senado: ['Agência Senado'], gov: ['Agência Gov'], brasil: ['Agência Brasil'], agu: ['Advocacia-Geral da União'] };
  // o endereço da notícia sai da própria peça do site, para não repetir aqui o começo de cada um
  function linkManchete(ag, fim) { const d = document.createElement('div'); try { d.innerHTML = Q.manchetes([['2026-01-01T00:00', 'x', ag, fim]], 'que citam'); } catch (e) { return ''; } const a = [...d.querySelectorAll('a')].find(x => /^https?:/.test(x.getAttribute('href') || '')); return a ? a.href : ''; }

  // reuniões de ministros com parlamentares nos dois últimos anos que a agenda oficial cobre, já filtradas
  async function reunioes(filtro) {
    const g = await json('governo.json'), curto = Object.fromEntries(g.pastas.map(p => [p.slug, p.curto])), l = [], per = [];
    for (const a of g.anos.slice(-3)) {
      const D = await talvez(`governo/agenda/${a}.json`); if (!D || a < ANO - 1) continue;
      per.push(D); D.linhas.forEach(x => { if (filtro(x, D)) l.push({ dia: x[0], pasta: curto[x[2]] || x[2], min: D.ministros[x[3]][0], s: x[4], com: x[6].map(i => D.quem[i]) }); });
    }
    l.sort((a, b) => b.dia.localeCompare(a.dia));
    return { l, de: per.length && per[0].de, ate: per.length && per[per.length - 1].ate, em: per.length && dia(per[per.length - 1].fonte) };
  }
  const reuniao = (x, eu) => `${data(x.dia)}: ${x.min}, ${x.pasta}. Assunto na agenda: ${x.s ? `“${corta(x.s, 170)}”` : 'não informado'}${(() => { const o = x.com.filter(y => y[0] !== eu); return o.length ? `. Também: ${o.slice(0, 4).map(y => quem(y[1], y[2], y[3])).join(', ')}${o.length > 4 ? ` e mais ${n(o.length - 4)}` : ''}` : ''; })()}`;

  // requerimentos de informação sem resposta e pedidos de convocação, já filtrados
  async function cobrancas(filtro) {
    const [i, c] = await Promise.all([talvez('governo/informacoes.json'), talvez('governo/convocacoes.json')]), acha = (d, f) => d ? d.grupos.flatMap(g => g.q.filter(p => f(p, g)).map(p => ({ g, p, pasta: (g.p || []).map(s => d.pastas[s]).join(', ') }))).sort((a, b) => b.p[2].localeCompare(a.p[2])) : [];
    return { ric: acha(i, filtro), con: acha(c, filtro), sit: c ? c.situacoes : {}, em: (i && dia(i.fonte)) || hoje, hoje: i ? i.hoje : hoje };
  }
  const umRic = h => ({ g, p, pasta }) => { const [t, s] = GV.limite ? GV.limite(p, h) : [p[10] ? `prazo em ${data(p[10])}` : 'sem prazo na fonte', '']; return { t: `${p[1]}, de ${data(p[2])}, ${quem(p[4], p[5], p[6])}, a ${pasta || 'ministério não identificado'}: “${corta(p[13] || g.s || g.e, 200)}”. ${lim(t)}${s ? `, ${s}` : ''}`, u: oficial(p[0], p[12]) }; };
  const umaConv = sit => ({ g, p, pasta }) => ({ t: `${p[1]} (${p[3]}), de ${data(p[2])}, ${quem(p[4], p[5], p[6])}, convocação a ${pasta || 'mais de um ministério'}: “${corta(g.s || g.e, 200)}”. ${sit[p[9]] || p[9]}`, u: oficial(p[0], p[12]) });
  const oficial = (casa, k) => casa === 'c' ? `https://www.camara.leg.br/proposicoesWeb/fichadetramitacao?idProposicao=${k}` : `https://www25.senado.leg.br/web/atividade/materias/-/materia/${k}`;

  const FEITO = 'Portal da Transparência (CGU)';
  const porAutor = l => { const o = {}; l.forEach(x => { const a = o[x.autor] || (o[x.autor] = { x, emp: 0, pago: 0, n: 0 }); a.emp += x.emp; a.pago += x.pago; a.n++; }); return Object.values(o).sort((a, b) => b.emp - a.emp); };
  const somaPor = (l, k) => { const o = {}; l.forEach(x => { const c = x[k], a = o[c] || (o[c] = { c, emp: 0, pago: 0 }); a.emp += x.emp; a.pago += x.pago; }); return Object.values(o).sort((a, b) => b.emp - a.emp); };
  const pagas = (e, p) => `${R(e)} empenhados, ${R(p)} pagos${e - p > 1000 ? `, ${R(e - p)} por pagar` : ''}`;

  // ---------- parlamentar ----------
  async function parlamentar(id) {
    const p = await json(`parlamentar/${id}.json`), camara = p.casa === 'camara', Casa = camara ? 'Câmara' : 'Senado', oficialDele = camara ? 'Câmara dos Deputados' : 'Senado Federal', ficha = site('/parlamentar?id=' + id);
    const [idx, cid, votos, D, disc, u, est, prazos, pauta, ref] = await Promise.all([json('parlamentares.json'), talvez(`parlamentar_mun/${id}.json`), PP.todosOsVotos(p).catch(() => null), TM.carrega().catch(() => null), talvez(`discursos/${id}.json`),
      p.uf && talvez(`uf/${p.uf}.json`), p.uf && talvez(`estado/${p.uf}.json`), talvez('prazos.json'), talvez('pauta.json'), talvez('municipios_ref.json')]);
    const g = p.governismo || {}, gp = p.governismo_partido || {}, fid = p.fidelidade || {}, par = p.participacao || {}, reg = idx.reguas[p.casa] || {}, em = dia(p.fonte), des = p.desfecho || {};
    const traj = (p.trajetoria || {}).c || [], RES = { e: 'venceu', s: 'ficou como suplente', n: 'não venceu' };
    const meus = votos ? votos[1] : [], orient = meus.filter(v => (v.og === 'S' || v.og === 'N') && PP.REGISTRADO(v.voto)), temas = D && orient.length ? TM.daPessoa(D, p, orient).sort((a, b) => b.v - a.v) : [];
    const umPorProp = l => [...new Map(l.slice().sort((a, b) => b.data.localeCompare(a.data)).map(v => [v.prop || v.id, v])).values()];
    const contra = umPorProp(orient.filter(v => v.voto !== v.og)).slice(0, 8), semPart = umPorProp(meus.filter(v => PP.REGISTRADO(v.voto) && v.mp && v.voto !== v.mp && !contra.some(c => c.id === v.id))).slice(0, 5);
    const PESO = { norma: 0, aprovada: 1 }, interna = a => /^P(RC|RS|RN|DL|DN|DS)/.test(a.chave), aut = (p.autorias || []).slice().sort((a, b) => b.primeiro - a.primeiro || (PESO[a.desfecho] ?? 2) - (PESO[b.desfecho] ?? 2) || interna(a) - interna(b) || String(b.data).localeCompare(a.data)).slice(0, 12);
    const relAgora = (p.relatorias || []).filter(r => r.grupo === 'agora').sort((a, b) => interna(a) - interna(b)).slice(0, 8), relFeita = (p.relatorias || []).filter(r => r.grupo === 'norma' || r.grupo === 'aprovada').slice(0, 7);
    const res = await oQueE([...aut, ...relAgora, ...relFeita].map(x => x.chave).concat([...contra, ...semPart].map(v => v.prop))), trata = (k, e) => corta(res[k] || e, 300);
    const VOTO = { S: 'Sim', N: 'Não', A: 'Abstenção', O: 'Obstrução' }, umVoto = (v, ref2, rot2) => ({ t: `${data(v.data)}, ${v.rot}: votou ${VOTO[v.voto]}; ${rot2} ${VOTO[ref2] || ref2}. ${v.res ? `Resultado dessa votação: ${v.res.toLowerCase()}. ` : ''}${v.desc && v.tp !== 'texto' ? `O que se votou: ${corta(v.desc, 170)} ` : ''}O projeto trata de: ${trata(v.prop, v.ementa)}`, u: site('/congresso/votacoes?id=' + encodeURIComponent(v.id)) });
    const dele = new Set([...(p.autorias || []), ...(p.relatorias || [])].map(x => x.chave)), prazo = [...((prazos || {}).mpvs || []), ...((prazos || {}).sancao || []), ...((prazos || {}).outros || [])].filter(x => dele.has(x.chave));
    const d12 = menosAnos(12), itens = (disc ? disc.itens : []).filter(x => x.r), falas = [...itens.filter(x => x.d >= d12 && x.tom && !/^(nao_trata|sem_)/.test(x.tom)), ...itens.filter(x => x.d >= d12)].filter((x, i, l) => l.indexOf(x) === i).slice(0, 14).sort((a, b) => b.d.localeCompare(a.d));
    const TOM = { apoia: 'apoia o governo', critica: 'critica o governo', misto: 'apoia e critica', cita: 'cita o governo sem avaliar' }, s = p.discursos || {}, c = s.cont || {};
    const e = p.emendas && p.emendas.anos.length ? p.emendas : null, falta = e ? PP.faltaEm(e) : 0, lm = cid ? cid.linhas : [], mun = u ? Object.fromEntries(u.mun.map(x => { const m = T.linhaObj(u.campos, x); return [m.id, m]; })) : {}, comV = lm.some(l => l[1]);
    const cidade = l => { const m = mun[l[0]]; return `${cid.nomes[l[0]][0]}${m && m.pref ? `, prefeito(a) ${m.pref}${m.part ? ` (${part(m.part)})` : ''}` : ''}: ${comV && l[1] ? `${n(l[1])} votos em 2026 (${pc(100 * l[1] / l[2])} dos votos válidos da cidade)` : ''}${comV && l[1] && l[3] ? '; ' : ''}${l[3] ? `emendas desde 2023: ${pagas(l[3], l[4])}` : comV ? '; sem emenda desde 2023' : ''}`; };
    const top = [...new Set([...(comV ? lm.slice().sort((a, b) => (b[1] || 0) - (a[1] || 0)).slice(0, 10) : []), ...lm.slice().sort((a, b) => (b[3] || 0) - (a[3] || 0)).slice(0, 7), ...lm.filter(l => l[3] - l[4] > 1e5).sort((a, b) => (b[3] - b[4]) - (a[3] - a[4])).slice(0, 6)])];
    const [ag, cob] = await Promise.all([reunioes((x, D2) => x[6].some(i => D2.quem[i][0] === id)), cobrancas(q => q[7] === id)]), porPasta = conta(ag.l, x => x.pasta);
    const prefDele = u ? Object.values(mun).filter(m => m.part === p.partido).length : 0, sen = est && est.senado_posse;
    return [
      grupo('Quem é', oficialDele, em, p.url_oficial || ficha, [
        `${PP.cargoDe(p)}, ${p.partido ? part(p.partido) : 'sem partido'}, ${P.UFS[p.uf] || p.uf}. ${p.em_exercicio ? `Em exercício${p.condicao ? `, ${p.condicao.toLowerCase()}` : ''}` : 'Fora de exercício'}. Nome civil: ${P.nomeProprio(p.nome_civil || '')}`,
        PP.cargos(p).map(x => `${lim(x.rot)}${x.desde ? `, desde ${data(x.desde)}` : ''}`), lim(PP.em2027(p)), p.nascimento && `Nasceu em ${data(p.nascimento)}${p.naturalidade ? `, em ${p.naturalidade}` : ''}`,
        (p.partidos || []).length > 1 && `Partidos no mandato federal: ${p.partidos.map(x => `${part(x.sigla)} desde ${data(x.desde)}`).join('; ')}`,
        (p.eventos || []).length > 1 && `Idas e vindas no mandato: ${p.eventos.slice(-4).map(x => `${data(x.data)}, ${x.texto}`).join('; ')}`,
        (p.comissoes || []).length && `Comissões hoje: ${p.comissoes.slice(0, 12).map(x => `${x.nome || x.sigla} (${(x.cargo || '').toLowerCase()})`).join('; ')}`]),
      grupo('Eleições que disputou', 'TSE', em, ficha, traj.map(x => `${x[0]}: ${PP.vira(p, x[1])}${x[2] ? `, ${x[2]}` : ''}${x[4] ? `, pelo ${part(x[4])}` : ''}, ${RES[x[5]] || x[5]}${x[6] ? `, ${n(x[6])} votos` : ''}`)),
      grupo('Voto em Plenário', `${oficialDele}, votações nominais do Plenário`, em, ficha + '&aba=votos', [
        g.votos > 0 && `Votou como o governo orientou em ${pc(g.taxa)} das ${n(g.votos)} votações nominais com orientação, desde 2023 (${n(g.alinhados)} votos iguais, ${n(g.votos - g.alinhados)} diferentes). Bancada do partido na ${Casa}: ${cem(gp.taxa)}. O parlamentar do meio na ${Casa}: ${cem(reg.gov)}`,
        g.por_ano && `Por ano: ${Object.entries(g.por_ano).map(([a, x]) => `${a}, ${pc(x.taxa)} de ${n(x.votos)} votações`).join('; ')}`,
        fid.votos > 0 && `Votou como a maioria do próprio partido em ${pc(fid.taxa)} de ${n(fid.votos)} votações (o do meio na ${Casa}: ${cem(reg.fid)})`,
        par.votacoes > 0 && `Registrou voto em ${pc(par.taxa)} das votações nominais (${n(par.votou)} de ${n(par.votacoes)}); o do meio na ${Casa}: ${cem(reg.par)}. A fonte não separa o motivo da ausência (licença, missão, liderança)`,
        temas.slice(0, 14).map(x => `Tema ${x.nome}: ${pc(x.x, 0)} com o governo em ${n(x.v)} votações (bancada ${x.outros[0] == null ? 'sem dado' : pc(x.outros[0], 0)}, ${Casa} ${pc(x.outros[1], 0)})`)]),
      grupo('Últimos votos diferentes da orientação do governo (um por projeto)', `${oficialDele}, votações nominais do Plenário`, em, ficha + '&aba=votos&votos=governo', contra.map(v => umVoto(v, v.og, 'o governo orientou'))),
      grupo('Últimos votos diferentes da maioria do partido', `${oficialDele}, votações nominais do Plenário`, em, ficha + '&aba=votos&votos=partido', semPart.map(v => umVoto(v, v.mp, 'a maioria do partido votou'))),
      grupo('Discursos', `${oficialDele}, discursos em Plenário`, dia(s.fonte) || em, ficha + '&aba=discursos', [
        s.n > 0 && `${n(s.n)} discursos desde ${data(s.de)}${s.lidos ? `; em ${n(s.avaliam)} deles avaliou o governo: ${n(c.apoia || 0)} de apoio, ${n(c.critica || 0)} de crítica e ${n(c.misto || 0)} com os dois; em ${n(c.cita || 0)} citou sem avaliar e em ${n(c.nao_trata || 0)} não tratou do governo (leitura por IA, com trecho conferido)` : ''}`,
        s.apoio != null && `Apoio nos discursos que avaliam o governo: ${pc(s.apoio)}${s.partido && s.partido.media != null ? `; média do partido na ${Casa}: ${pc(s.partido.media)}` : ''}`,
        falas.map(x => ({ t: `${data(x.d)}, ${x.t || 'discurso'}: ${corta(x.r, 420)}${TOM[x.tom] ? ` [${TOM[x.tom]}${x.tr ? `; trecho: “${corta(x.tr, 230)}”` : ''}]` : ''}`, u: x.u, d: x.d }))]),
      grupo('Projetos de autoria', oficialDele, em, ficha + '&aba=projetos', [
        p.n_autorias > 0 && `${plural(p.n_autorias, 'projeto', 'projetos')} de autoria, ${n(p.n_primeiro_autor || 0)} como primeiro autor: ${[['norma', 'viraram norma'], ['aprovada', 'aprovados na Casa de origem'], ['tramitacao', 'em tramitação'], ['encerrada', 'arquivados ou encerrados']].filter(x => des[x[0]]).map(x => `${n(des[x[0]])} ${x[1]}`).join(', ')}`,
        aut.map(a => ({ t: `${rotulo(a.chave)}, de ${data(a.data)}, ${a.primeiro ? 'primeiro autor' : 'coautor'}. ${a.situacao ? P.frase(a.situacao) : 'Sem situação na fonte'}. Trata de: ${trata(a.chave, a.ementa)}`, u: site('/proposicao?id=' + a.chave) }))]),
      grupo('Relatorias', oficialDele, em, ficha + '&aba=projetos', [
        relAgora.map(a => ({ t: `Relata agora ${rotulo(a.chave)}, em ${a.orgao || 'órgão não informado'}. ${P.frase(a.situacao || '')}. Trata de: ${trata(a.chave, a.ementa)}`, u: site('/proposicao?id=' + a.chave) })),
        relFeita.map(a => ({ t: `Relatou ${rotulo(a.chave)}${a.grupo === 'norma' ? ', que virou norma' : ', aprovado na Casa de origem'}${a.data ? ` (última movimentação em ${data(a.data)})` : ''}. Trata de: ${trata(a.chave, a.ementa)}`, u: site('/proposicao?id=' + a.chave) }))]),
      grupo('Prazos do Congresso em projetos dele', 'Congresso Nacional', prazos && dia(prazos.fonte), site('/congresso/prazos'), prazo.slice(0, 6).map(x => `${x.identificacao || rotulo(x.chave)}: ${x.tipo || 'medida provisória'}${x.fim ? `, prazo até ${data(x.fim)}` : ''}. ${corta(x.ementa, 220)}`)),
      e && grupo('Emendas individuais', FEITO, dia(e.fonte), ficha + '&aba=emendas', [
        e.anos.map(x => `Orçamento de ${x[0]}: ${plural(x[1], 'emenda', 'emendas')}, ${R(x[2])} empenhados, ${R(x[4])} pagos no ano${x[5] ? ` e ${R(x[5])} pagos depois, como restos a pagar` : ''}`),
        `De ${e.anos[0][0]} a ${e.anos[e.anos.length - 1][0]}: ${R(soma(e.anos, 2))} empenhados e ${falta > 1000 ? `${R(falta)} ainda por pagar` : 'nada por pagar'}`,
        e.areas && `Por área: ${e.areas.map(a => `${a[0]}, ${pagas(a[1], a[2])}`).join('; ')}`]),
      grupo(comV ? 'Cidades: votos e emendas, lado a lado' : 'Cidades que receberam emendas', comV ? `TSE e ${FEITO}` : FEITO, cid && cid.ate, ficha + '&aba=cidades', top.map(cidade)),
      grupo('Reuniões com ministros', 'e-Agendas (CGU)', ag.em, site('/governo?aba=agenda'), [
        ag.de && `${plural(ag.l.length, 'reunião', 'reuniões')} com ministros na agenda oficial de ${data(ag.de)} a ${data(ag.ate)}${ag.l.length ? `: ${porPasta.map(([k, v]) => `${k}, ${n(v)}`).join('; ')}` : ''}`, ag.l.slice(0, 14).map(x => reuniao(x, id))]),
      grupo('O que pediu ao governo e segue aberto', 'Câmara dos Deputados e Senado Federal', cob.em, site('/governo?aba=requerimentos'), [
        `${cob.ric.length ? plural(cob.ric.length, 'requerimento de informação sem resposta', 'requerimentos de informação sem resposta') : 'Nenhum requerimento de informação sem resposta'} e ${cob.con.length ? plural(cob.con.length, 'pedido', 'pedidos') : 'nenhum pedido'} de convocação de ministro desde 2023, como primeiro autor`, cob.ric.slice(0, 6).map(umRic(cob.hoje)), cob.con.slice(0, 5).map(umaConv(cob.sit))]),
      u && est && grupo(`O estado: ${est.nome}`, 'TSE, IBGE e cadastros de prefeitos', em, site('/estado?uf=' + p.uf), [doEstado(est, u, ref), prefDele > 0 && `${part(p.partido)} governa ${n(prefDele)} das ${n(u.mun.length)} prefeituras do estado`, sen && `Senado a partir de ${data(sen[0])}: ${sen[1].map(x => quem(x[0], x[1])).join(', ')}`]),
      grupo('Notícias das agências oficiais que citam a pessoa', 'Agências oficiais', em, ficha, manchetes(p.manchetes)),
    ];
  }

  // quem governa o estado, em uma linha
  function doEstado(e) {
    const g = T.governador(e), a = g.atual, el = g.eleito;
    return [`${e.nome}: ${n(e.pop)} habitantes, ${n(e.n_municipios)} municípios`, a && `Governador(a) hoje: ${quem(a.nome, a.partido)}`, el && !g.mesmo && `Governador(a) ${g.empossado ? 'desde' : 'a partir de'} ${data(g.posse)}: ${quem(el[0], el[1])}, eleito(a) no ${g.turno}º turno`, g.mesmo && `Reeleito(a) no ${g.turno}º turno de 2026`];
  }

  // ---------- município e estado: o que têm em comum ----------
  function perfil(x, u, ref, casa) {
    const I = ref.perfil.indicadores, v = (o, k) => o && o.n ? o.n[I.indexOf(k)] : null, br = ref.perfil.br, p = x.perfil; if (!p || !p.n) return [];
    const lado = (rot, k, f) => v(p, k) == null ? null : `${rot}: ${f(v(p, k))} (${u ? `estado ${f(v(u.perfil, k))}, ` : ''}Brasil ${f(v(br, k))})`, POR = y => pc(y), ult = l => { for (let i = (l || []).length - 1; i >= 0; i--) if (l[i] != null) return i; return -1; };
    const ideb = [['ai', 'anos iniciais'], ['af', 'anos finais'], ['em', 'ensino médio']].map(([k, r]) => { const i = ult(p[k]); if (i < 0) return null; const med = u && u.medianas && u.medianas[k]; return `${r}, ${n(p[k][i] / 10, 1)} em ${ref.perfil.ideb[i]}${med ? ` (cidade do meio no estado, ${n(med[i] / 10, 1)})` : ''}`; }).filter(Boolean);
    const iv = ult(p.nv), ir = ult(p.rec), h = p.idh && p.idh.length === ref.perfil.idh.length ? [ref.perfil.idh, p.idh] : [ref.perfil.idh_uf, p.idh], ih = ult(h[1]), r = ir >= 0 && p.rec[ir];
    return [`População: ${n(x.pop)} (estimativa de ${ref.ibge.pop})${x.censo ? `; ${n(x.censo)} no Censo de ${ref.ibge.censo}` : ''}`, x.pib && `PIB por habitante em ${ref.ibge.pib}: R$ ${n(x.pib / x.pop)} (Brasil, R$ ${n(ref.ibge.pib_hab)})`,
      ih >= 0 && `IDH de ${h[0][ih]}: ${n(h[1][ih][0] / 1000, 3)}`, lado('Renda média por pessoa em casa, por mês, Censo 2022', 'renda', y => `R$ ${n(y)}`), lado('Casas com água da rede geral', 'agua', POR), lado('Casas com esgoto na rede', 'esg_rede', POR), lado('Pessoas de 15 anos ou mais que sabem ler e escrever', 'alfab', POR),
      ideb.length && `Ideb da rede pública: ${ideb.join('; ')}`, iv >= 0 && p.nv[iv] && `Mortalidade infantil em ${ref.perfil.saude[iv]}: ${n(1000 * p.ob[iv] / p.nv[iv], 1)} mortes por mil nascidos vivos (Brasil, ${n(1000 * br.ob[iv] / br.nv[iv], 1)})`,
      casa === 'm' && r && `Receita corrente da prefeitura em ${ref.perfil.rec[ir]}: ${R(r[0] * 1000)}, dos quais ${pc(100 * r[2] / r[0], 0)} de transferências e ${pc(100 * r[1] / r[0], 0)} de impostos e taxas da cidade`];
  }
  function repasses(rs, ref, rot) {
    rs = rs.filter(Boolean); if (!ref.rep || !rs.length) return [];
    const j = ref.rep.anos.indexOf(ref.rep.ano_cheio), t = i => rs.reduce((a, r) => a + (r.total[i] || 0), 0), o = {}; rs.forEach(r => r.blocos.forEach(([b, vs]) => { o[b] = (o[b] || 0) + (vs[j] || 0); })); const ac = j + 1 < ref.rep.anos.length ? j + 1 : -1;
    return [`Repasses da União ${rot} em ${ref.rep.anos[j]}: ${R(t(j))}${j > 0 ? `, contra ${R(t(j - 1))} em ${ref.rep.anos[j - 1]}` : ''}`, ac > 0 && `Em ${ref.rep.anos[ac]}, com o ano ainda incompleto na fonte: ${R(t(ac))}`, `Por tipo em ${ref.rep.anos[j]}: ${Object.entries(o).filter(x => x[1] > 0).sort((a, b) => b[1] - a[1]).slice(0, 7).map(([b, v]) => `${lim(T.nomeRepasse(ref, b))}, ${R(v)}`).join('; ')}`];
  }
  const voto26 = (v, rot, k) => v && `${rot}: ${v.c.slice(0, k).map(c => `${quem(c[0], c[1])} ${pc(100 * c[2] / v.total)}, ${n(c[2])} votos${c[4] ? ' (vencedor da eleição)' : ''}`).join('; ')}`;
  // presidente e governador em 2026, nos turnos que houve; na cidade, com o estado ao lado
  const TURNOS = [['presidente1', 'Presidente, 1º turno'], ['presidente2', 'Presidente, 2º turno'], ['governador1', 'Governador, 1º turno'], ['governador2', 'Governador, 2º turno']];
  const votos26 = (v, e) => TURNOS.map(([c, rot]) => [voto26((v || {})[c], rot, 3), e && voto26((e || {})[c], `No estado, ${rot.toLowerCase()}`, 2)]);
  const camGov = (dica, pid) => { if (!dica || !pid || !dica.itens[pid]) return null; return dica.itens[pid][dica.campos.indexOf('governismo')]; };
  const DEST = { m: 'à prefeitura', e: 'ao governo do estado', o: 'a entidades', f: 'gasto direto federal' };

  // ---------- município ----------
  async function municipio(id) {
    const m = await json(`municipio/${id}.json`), [ref, nomes, u, e, dica] = await Promise.all([json('municipios_ref.json'), json('nomes.json'), json(`uf/${m.uf}.json`), json(`estado/${m.uf}.json`), talvez('parlamentares_dica.json')]), ficha = site('/municipio?id=' + id);
    const em = T.emendas(m.emd || [], nomes), anos = ref.em.anos, aberto = em.filter(x => x.falta > 1000).sort((a, b) => b.falta - a.falta), g = m.prog || {}, og = g.mcmv && g.mcmv.ogu, pac = g.pac, [rot, nome, partido, frase] = T.quemGoverna(m), c = m.no_cargo || {}, p = m.prefeito || {}, [pres] = T.noMandato(m.presidente_camara), dt = k => dia(ref.fontes[k]);
    const vice = p.vice && (c.situacao === 'eleito' || c.situacao === 'suplementar') && `Vice: ${quem(P.nomeProprio(p.vice), p.vice_partido)}`, ver = Q.porPartido((m.vereadores || []).map(v => v[1])), k = u.cauc, fed = ((m.fed || {}).l || []).map(([i, v]) => ({ c: u.cand[i], v }));
    const daqui = pid => em.filter(x => pid && x.pid === pid), linhaFed = ({ c: x, v }) => { const s = daqui(x[4]), gv = camGov(dica, x[4]); return `${quem(x[0], x[1])}: ${n(v)} votos na cidade (${pc(100 * v / m.fed.total)})${x[3] === 1 ? ', eleito(a) para a Câmara de 2027' : x[3] === 2 ? ', suplente' : ', não eleito(a)'}${gv != null ? `; votou com o governo em ${pc(gv, 0)} das votações` : ''}${s.length ? `; emendas à cidade desde ${anos[0]}: ${pagas(soma(s, 'emp'), soma(s, 'pago'))}` : ''}`; };
    const casas = ((g.mcmv || {}).lista || []).filter(x => (x[3] || 0) > (x[4] || 0)), alvo = P.semAcento(m.nome), fala = t => new RegExp(`(^|[^a-z])${alvo.replace(/[^a-z ]/g, '.')}([^a-z]|$)`).test(P.semAcento(t || ''));
    const comum = alvo.length < 6 || (await json('busca_municipios.json')).itens.filter(x => P.semAcento(x[1]) === alvo).length > 1;   // nome curto ou repetido em outro estado: só com a sigla
    const cita = t => fala(t) && (!comum || new RegExp(`\\b${m.uf}\\b`).test(t || '')), [ag, cob] = await Promise.all([reunioes(x => cita(x[4])), cobrancas((q, gr) => cita(q[13] || gr.s || gr.e))]);
    const banc = (u.banc || []).filter(b => b[3] === 'senado');
    return [
      grupo('Quem é quem', 'TSE e cadastros federais, diários oficiais e imprensa', c.conferido_em || dt('prefeitos_tse'), ficha, [
        `${m.nome}, ${m.uf_nome}${m.capital ? ', capital' : m.imediata && m.imediata !== m.nome ? `, região de ${m.imediata}` : ''}`, `${lim(rot)}: ${quem(lim(nome), partido)}. ${lim(frase)}`, vice, pres && `Presidente da Câmara Municipal: ${quem(pres.nome, pres.partido)}`,
        ver.length && `Câmara Municipal eleita em 2024, ${n(m.vereadores.length)} vereadores: ${ver.map(x => `${part(x[0])} ${n(x[1])}`).join(', ')}`,
        (m.prefeitos || []).length && `Prefeitos eleitos: ${m.prefeitos.map(x => `${x[0]}, ${quem(x[4], x[5])}${x[6] ? `, ${pc(x[6])}` : ''}`).join('; ')}`]),
      grupo('O estado e a bancada', 'TSE, Câmara dos Deputados e Senado Federal', dt('camara'), site('/estado?uf=' + m.uf), [doEstado(e), `Senadores hoje: ${banc.map(b => { const s = daqui(b[0]); return `${quem(b[1], b[2])}${s.length ? `, emendas à cidade: ${pagas(soma(s, 'emp'), soma(s, 'pago'))}` : ''}`; }).join('; ')}`, e.senado_posse && `Senado a partir de ${data(e.senado_posse[0])}: ${e.senado_posse[1].map(x => quem(x[0], x[1])).join(', ')}`]),
      grupo('Deputados federais mais votados na cidade em 2026', `TSE, Câmara dos Deputados e ${FEITO}`, dt('eleicoes'), ficha + '&aba=politica', fed.slice(0, 7).map(linhaFed)),
      grupo(`Deputados ${m.uf === 'DF' ? 'distritais' : 'estaduais'} mais votados na cidade em 2026`, 'TSE', dt('eleicoes'), ficha + '&aba=politica', ((m.est || {}).l || []).slice(0, 5).map(([i, v]) => { const x = u.cand[i]; return `${quem(x[0], x[1])}: ${n(v)} votos na cidade (${pc(100 * v / m.est.total)}), ${{ 1: 'eleito(a)', 2: 'suplente' }[x[3]] || 'não eleito(a)'}`; })),
      grupo('Votação de 2026 na cidade (resultado oficial)', 'TSE', dt('eleicoes'), ficha + '&aba=politica', votos26(m.v26, e.v26)),
      grupo('Como é a cidade', 'IBGE, Atlas do Desenvolvimento Humano, Inep, Ministério da Saúde e Tesouro Nacional', dt('perfil'), ficha + '&aba=perfil', perfil(m, u, ref, 'm')),
      grupo('Repasses da União', FEITO, dt('transferencias'), ficha + '&aba=repasses', repasses([m.rep], ref, 'à cidade')),
      grupo('Emendas parlamentares à cidade', `${FEITO}, notas de empenho até ${data(ref.em.ate)}`, ref.em.ate, ficha + '&aba=emendas', em.length ? [
        `De ${anos[0]} a ${anos[anos.length - 1]}: ${plural(em.length, 'emenda', 'emendas')}, ${pagas(soma(em, 'emp'), soma(em, 'pago'))}`, anos.map(a => { const y = em.filter(x => x.ano === a); return y.length && `Orçamento de ${a}: ${pagas(soma(y, 'emp'), soma(y, 'pago'))}`; }),
        `Por área: ${somaPor(em, 'area').slice(0, 6).map(a => `${a.c}, ${pagas(a.emp, a.pago)}`).join('; ')}`, `Quem mais mandou: ${porAutor(em).slice(0, 8).map(a => `${quem(a.x.autor, a.x.part)}, ${pagas(a.emp, a.pago)}`).join('; ')}`,
        aberto.length ? `${plural(aberto.length, 'emenda ainda não paga', 'emendas ainda não pagas')} por inteiro, ${R(soma(aberto, 'falta'))} ao todo${(l => l.length ? `; à prefeitura, ${plural(l.length, 'emenda', 'emendas')}, ${R(soma(l, 'falta'))}` : '')(aberto.filter(x => x.dest === 'm'))}` : 'Nenhuma emenda empenhada por pagar',
        aberto.slice(0, 10).map(x => `Por pagar: ${R(x.falta)} de ${R(x.emp)}, ${x.acao} (${x.area}), ${quem(x.autor, x.part)}, orçamento de ${x.ano}, ${DEST[x.dest] || ''}${x.dia ? `, último empenho em ${data(x.dia)}` : ''}`)] : ['Nenhuma emenda empenhada para a cidade desde ' + anos[0]]),
      m.cauc && grupo('Requisitos fiscais (CAUC)', 'Tesouro Nacional, CAUC', ref.cauc.em, ficha + '&aba=repasses', [
        m.cauc.length ? `${plural(m.cauc.length, 'requisito', 'requisitos')} a comprovar pela prefeitura em ${data(ref.cauc.em)}: ${m.cauc.map(x => lim(T.requisito(ref, x))).join('; ')}` : `Nenhum requisito a comprovar pela prefeitura em ${data(ref.cauc.em)}`, `No estado, ${n(k.com)} das ${n(k.n)} prefeituras têm ao menos um requisito a comprovar`,
        `Vale para as transferências voluntárias; emenda individual ou de bancada não depende disso.${lim(m.cauc.length ? T.dispensa65(m.pop) : '')}`]),
      grupo('Programas federais', 'Ministério do Desenvolvimento e Assistência Social, Ministério das Cidades, Ministério da Saúde e Transferegov.br', dt('novo_pac'), ficha + '&aba=programas', [
        g.bf && ref.bf && `Bolsa Família em ${T.mesAno(ref.bf.meses[ref.bf.meses.length - 1])}: ${n(g.bf.familias)} famílias, ${n(g.bf.pessoas)} pessoas, ${R(g.bf.valor)} no mês. Há um ano eram ${n(g.bf.fam[g.bf.fam.length - 13])} famílias`,
        og && og.uh > 0 && `Minha Casa, Minha Vida com recursos do orçamento, até ${data(ref.mcmv.ogu)}: ${n(og.uh)} moradias contratadas, ${n(og.entregues)} entregues, ${n(og.vigentes)} por entregar`, casas.slice(0, 5).map(x => `Por entregar: ${P.nomeProprio(x[0])} (${x[1].toLowerCase()}), ${n(x[3])} moradias, ${n(x[4])} entregues. ${x[2]}`),
        g.mm && `Mais Médicos em ${data(ref.mm.em)}: ${n(g.mm[1])} de ${n(g.mm[0])} vagas ocupadas`, pac && `Novo PAC: ${plural(pac.n, 'proposta selecionada', 'propostas selecionadas')} da prefeitura, ${R(pac.valor)} ao todo (valor da proposta, não do que foi pago)`, ((pac || {}).lista || []).slice(0, 8).map(x => `${lim(T.nomePac(x[1]))}: ${corta(P.frase(x[3] || ''), 140)}, ${R(x[4])}`)]),
      grupo('Reuniões de ministros com parlamentares que citam a cidade', 'e-Agendas (CGU)', ag.em, site('/governo?aba=agenda'), ag.l.slice(0, 8).map(x => reuniao(x))),
      grupo('Requerimentos e convocações que citam a cidade', 'Câmara dos Deputados e Senado Federal', cob.em, site('/governo?aba=requerimentos'), [cob.ric.slice(0, 5).map(umRic(cob.hoje)), cob.con.slice(0, 3).map(umaConv(cob.sit))]),
      grupo('Notícias das agências oficiais', 'Agências oficiais', dt('municipios'), ficha, manchetes(m.manchetes)),
    ];
  }

  // ---------- estado ----------
  async function estado(uf) {
    const [e, ref, nomes, u, le, dica] = await Promise.all([json(`estado/${uf}.json`), json('municipios_ref.json'), json('nomes.json'), json(`uf/${uf}.json`), talvez(`estado_emendas/${uf}.json`), talvez('parlamentares_dica.json')]), ficha = site('/estado?uf=' + uf), dt = k => dia(ref.fontes[k]);
    const em = T.emendas((le || { linhas: [] }).linhas, nomes), anos = ref.em.anos, mun = u.mun.map(x => T.linhaObj(u.campos, x)), g = e.prog || {}, og = g.mcmv && g.mcmv.ogu, pac = g.pac, k = u.cauc, partidos = Q.porPartido(mun.map(m => m.part).filter(Boolean)), nomeUf = P.UFS[uf];
    const cita = t => new RegExp(`(^|[^a-z])${P.semAcento(nomeUf)}([^a-z]|$)`).test(P.semAcento(t || '')) || new RegExp(`[/-]\\s?${uf}\\b`).test(t || ''), [ag, cob] = await Promise.all([reunioes((x, D) => cita(x[4]) || x[6].length > 2 && x[6].every(i => D.quem[i][3] === uf)), cobrancas((q, gr) => cita(q[13] || gr.s || gr.e))]);
    const dest = (e.em_destino || []).map(x => [DEST[x[0]], x[1], x[2]]), [pres] = T.noMandato((e.autoridades || {}).assembleia);
    return [
      grupo('Quem é quem', 'TSE e cadastros oficiais', dt('eleicoes'), ficha, [doEstado(e), pres && `Presidente da ${uf === 'DF' ? 'Câmara Legislativa' : 'Assembleia'}: ${quem(pres.nome, pres.partido)}`, e.senado_posse && `Senado a partir de ${data(e.senado_posse[0])}: ${e.senado_posse[1].map(x => quem(x[0], x[1])).join(', ')}`,
        partidos.length > 1 && `Prefeituras por partido de quem está no cargo: ${partidos.slice(0, 8).map(x => `${part(x[0])} ${n(x[1])}`).join(', ')}`, mun.slice().sort((a, b) => b.pop - a.pop).slice(0, 7).map(m => `${m.nome}, ${n(m.pop)} habitantes: ${lim(T.governa(m))}${k && k.cidades ? `; requisitos do CAUC a comprovar: ${(k.cidades[m.id] || []).length || 'nenhum'}` : ''}`)]),
      grupo('A bancada no Congresso', 'Câmara dos Deputados, Senado Federal e ' + FEITO, dt('camara'), ficha + '&aba=politica', (u.banc || []).map(b => { const gv = camGov(dica, b[0]), d27 = dica && dica.itens[b[0]] && dica.itens[b[0]][dica.campos.indexOf('composicao_2027')]; return `${quem(b[1], b[2])}, ${b[3] === 'senado' ? 'Senado' : 'Câmara'}: ${gv == null ? 'sem votos na conta' : `${pc(gv, 0)} com o governo`}${b[5] ? `; emendas ao estado desde ${anos[0]}, ${R(b[5])}` : ''}${d27 ? `. ${lim(d27)}` : ''}`; })),
      grupo('Votação de 2026 no estado (resultado oficial)', 'TSE', dt('eleicoes'), ficha + '&aba=politica', votos26(e.v26)),
      grupo('Como é o estado', 'IBGE, Atlas do Desenvolvimento Humano, Inep, Ministério da Saúde e Tesouro Nacional', dt('perfil'), ficha + '&aba=perfil', perfil(e, null, ref, 'e')),
      grupo('Repasses da União', FEITO, dt('transferencias'), ficha + '&aba=repasses', [repasses([e.rep, e.rep_mun], ref, 'ao governo do estado e às prefeituras'), (e.rep_cidades || []).length && `Cidades que mais receberam: ${e.rep_cidades.slice(0, 5).map(x => `${x[1]}, ${R(x[2])}`).join('; ')}`]),
      grupo('Emendas parlamentares ao estado', `${FEITO}, notas de empenho até ${data(ref.em.ate)}`, ref.em.ate, ficha + '&aba=emendas', [e.em_anos && `De ${anos[0]} a ${anos[anos.length - 1]}: ${pagas(soma(e.em_anos, 1), soma(e.em_anos, 2))}`, (e.em_anos || []).map(x => `Orçamento de ${x[0]}: ${pagas(x[1], x[2])}`), dest.length && `Por destino: ${dest.map(x => `${x[0]}, ${pagas(x[1], x[2])}`).join('; ')}`,
        em.length && `Por área: ${somaPor(em, 'area').slice(0, 7).map(a => `${a.c}, ${pagas(a.emp, a.pago)}`).join('; ')}`, em.length && `Quem mais mandou: ${porAutor(em).slice(0, 8).map(a => `${quem(a.x.autor, a.x.part)}, ${pagas(a.emp, a.pago)}`).join('; ')}`]),
      ref.cauc && grupo('Requisitos fiscais (CAUC)', 'Tesouro Nacional, CAUC', ref.cauc.em, ficha + '&aba=repasses', [e.cauc && `Governo ${P.deUf(uf)} em ${data(ref.cauc.em)}: ${e.cauc.length ? `${plural(e.cauc.length, 'requisito', 'requisitos')} a comprovar: ${e.cauc.map(x => lim(T.requisito(ref, x))).join('; ')}` : 'nenhum requisito a comprovar'}`,
        k && k.n > 1 && `${n(k.com)} das ${n(k.n)} prefeituras têm ao menos um requisito a comprovar. Os mais comuns: ${Object.entries(k.itens).slice(0, 5).map(([x, v]) => `${lim(T.requisito(ref, x))}, ${n(v)}`).join('; ')}`, 'Vale para as transferências voluntárias; emenda individual ou de bancada não depende disso']),
      grupo('Programas federais', 'Ministério do Desenvolvimento e Assistência Social, Ministério das Cidades, Ministério da Saúde e Transferegov.br', dt('novo_pac'), ficha + '&aba=programas', [
        g.bf && ref.bf && `Bolsa Família em ${T.mesAno(ref.bf.meses[ref.bf.meses.length - 1])}: ${n(g.bf.familias)} famílias, ${R(g.bf.valor)} no mês. Há um ano eram ${n(g.bf.fam[g.bf.fam.length - 13])} famílias`, og && og.uh > 0 && `Minha Casa, Minha Vida com recursos do orçamento, até ${data(ref.mcmv.ogu)}: ${n(og.uh)} moradias contratadas, ${n(og.entregues)} entregues, ${n(og.vigentes)} por entregar`,
        pac && (() => { const t = T.tiposPac(pac, nomes), q = ['municipios', 'outros'].map(c => pac[c] || [0, 0]); return [`Novo PAC: ${n(q[0][0] + q[1][0])} propostas selecionadas, ${R(q[0][1] + q[1][1])} ao todo (valor da proposta, não do que foi pago)`, `Por tipo de obra: ${t.slice(0, 7).map(x => `${lim(x.t)}, ${R(x.v)}`).join('; ')}`]; })()]),
      grupo('Reuniões de ministros sobre o estado ou com a bancada dele', 'e-Agendas (CGU)', ag.em, site('/governo?aba=agenda'), ag.l.slice(0, 12).map(x => reuniao(x))),
      grupo('Requerimentos e convocações que citam o estado', 'Câmara dos Deputados e Senado Federal', cob.em, site('/governo?aba=requerimentos'), [cob.ric.slice(0, 6).map(umRic(cob.hoje)), cob.con.slice(0, 4).map(umaConv(cob.sit))]),
      grupo('Notícias das agências oficiais', 'Agências oficiais', dt('municipios'), ficha, manchetes(e.manchetes)),
    ];
  }

  // ---------- ministério ----------
  async function ministerio(slug) {
    const d = await json(`governo/${slug}.json`), ficha = site('/ministerio?id=' + slug), a = d.ano, o = d.orc[a], lv = o && GV.livre(o.cat), t = d.titular, x = d.anuncio, cn = d.cn, f = d.fontes, F = k => dia(f[k] || f.conv), autor = i => { const y = d.autores[i] || {}; return quem(y.n || 'Autor não informado', y.partido, y.uf); };
    const ag = await reunioes(l => l[2] === slug), rec = conta(ag.l.flatMap(l => l.com.map(y => quem(y[1], y[2], y[3]))), y => y), bancs = conta(ag.l.flatMap(l => [...new Set(l.com.map(y => part(y[2])))]), y => y), [esperam, venc] = GV.abertos(d.ric.grupos), hojeRic = dia(f.conv) || hoje, un = q => ({ g: q, p: q.q[0], pasta: d.curto });
    const res = cn ? await oQueE([...cn.ult.map(y => y.prop), ...cn.frente.map(y => y[1])]) : {}, conv = d.conv.map(g => ({ g, p: g.q.slice().sort((y, z) => z[2].localeCompare(y[2]))[0], pasta: d.curto })), via = Object.entries(d.viagens || {}).slice(-2);
    return [
      grupo('Quem é quem', 'e-Agendas (CGU), Siorg e Agência Gov', (t && t.data) || F('conv'), ficha, [t && `À frente: ${t.nome}${t.interino ? ', interinamente' : ''}${t.desde ? `, desde ${data(t.desde)}` : ''}`, x && { t: x.fica ? `${x.nome} continua no cargo depois de ${data(x.assume)}, segundo anúncio de ${data(x.data)}` : `A partir de ${data(x.assume)}: ${x.nome}, segundo anúncio de ${data(x.data)}`, u: x.url, f: x.fonte, d: x.data },
        d.ligadas.length && `Órgãos ligados: ${d.ligadas.map(y => y[1] || y[0]).join(', ')}`, d.divide && `Pasta dividida em ${data(d.divide.em)}: ${d.divide.com}`]),
      o && grupo(`Orçamento de ${a}`, (f.orc.fontes || [])[0] || 'Siop', F('orc'), ficha + '&aba=orcamento', [`Autorizado: ${R(o.t[0])}; empenhado: ${R(o.t[1])}; pago: ${R(o.t[2])} (${GV.fatia(o.t[2], o.t[0])})`, lv && lv[0] > 0 && `Dinheiro livre, com o Novo PAC: ${R(lv[0])} autorizados, ${R(lv[2])} pagos`,
        Object.entries(GV.CATEGORIAS).filter(([k]) => o.cat[k] && o.cat[k][0] > 0).map(([k, [nome]]) => `${nome}: ${R(o.cat[k][0])} autorizados, ${R(o.cat[k][2])} pagos`), o.livre.slice(0, 7).map(y => `Dinheiro livre, programa ${y[0]}: ${R(y[1])} autorizados, ${R(y[3])} pagos`), Object.keys(d.orc).filter(k => k !== a && k !== '2023').map(k => `Em ${k}: ${R(d.orc[k].t[0])} autorizados, ${R(d.orc[k].t[2])} pagos`)]),
      d.em[a] && grupo(`Emendas de ${a} executadas pelo ministério`, FEITO, F('em'), ficha + '&aba=emendas', [pagas(d.em[a].t[1], d.em[a].t[2]), `Quem mais mandou: ${d.em[a].aut.slice(0, 8).map(y => `${autor(y[0])}, ${pagas(y[2], y[3])}`).join('; ')}`, `Para quê: ${d.em[a].acao.slice(0, 6).map(y => `${y[0]}, ${pagas(y[2], y[3])}`).join('; ')}`]),
      cn && grupo('No Congresso, nos temas da pasta', 'Câmara dos Deputados, Senado Federal e Congresso Nacional', F('conv'), ficha + '&aba=congresso', [`Temas da pasta: ${d.temas.map(y => y[1]).join('; ')}`, cn.frente.slice(0, 8).map(([tipo, chave, rot, fim, , apelido, ementa]) => ({ t: `${rot}: ${tipo === 'mp' ? 'medida provisória, validade' : 'sanção ou veto'} até ${fim ? data(fim) : 'data não informada'}. ${corta(apelido || res[chave] || ementa, 220)}`, u: site('/proposicao?id=' + chave) })),
        cn.vetos.slice(0, 6).map(([, , rot, , , assunto, ementa, tranca]) => `${rot}, à espera do Congresso${tranca ? ', tranca a pauta' : ''}: ${corta(assunto || ementa, 200)}`), cn.ult.slice(0, 6).map(y => ({ t: `${data(y.data)}, ${y.casa === 'camara' ? 'Câmara' : 'Senado'}, ${y.rot}: ${y.res.toLowerCase()}${y.s != null && !y.sec ? `, ${n(y.s)} a ${n(y.n)}` : ''}. ${corta(res[y.prop] || y.ementa, 200)}`, u: site('/congresso/votacoes?id=' + encodeURIComponent(y.id)) }))]),
      grupo('Requerimentos de informação à espera de resposta', 'Câmara dos Deputados e Senado Federal', F('conv'), ficha + '&aba=requerimentos', [`${plural(esperam, 'requerimento à espera', 'requerimentos à espera')}, ${n(venc)} com o prazo vencido`, d.ric.grupos.slice(0, 8).map(un).map(umRic(hojeRic))]),
      grupo('Pedidos de convocação do ministro', 'Câmara dos Deputados e Senado Federal', F('conv'), ficha + '&aba=convocacoes', [Object.entries(d.nconv).map(([y, v]) => `${y}: ${plural(v[0], 'pedido', 'pedidos')} sobre ${plural(v[1], 'assunto', 'assuntos')}`).join('; '), conv.slice(0, 7).map(umaConv(d.situacoes))]),
      grupo('Indicações ao Senado', 'Senado Federal', F('ind'), site('/governo?aba=indicacoes'), d.ind.filter(y => y.sit === 'espera').slice(0, 6).map(y => `À espera do Senado desde ${data(y.data)}: ${y.nome || corta(y.ementa, 90)}, ${corta(y.cargo || '', 120)}`)),
      grupo('Reuniões com parlamentares', 'e-Agendas (CGU)', ag.em, ficha + '&aba=agenda', [ag.de && `${plural(ag.l.length, 'reunião', 'reuniões')} com parlamentares de ${data(ag.de)} a ${data(ag.ate)}`, rec.length && `Mais recebidos: ${rec.slice(0, 8).map(y => `${y[0]}, ${n(y[1])}`).join('; ')}`, bancs.length && `Por partido: ${bancs.slice(0, 8).map(y => `${y[0]}, ${n(y[1])}`).join('; ')}`, ag.l.slice(0, 6).map(y => reuniao(y))]),
      grupo('Viagens do ministro', FEITO, F('conv'), ficha + '&aba=agenda', via.map(([y, v]) => `${y}: ${plural(v[0], 'viagem', 'viagens')}, ${plural(v[1], 'estado', 'estados')}, ${plural(v[2], 'país', 'países')}, ${R(v[3])}`)),
      grupo('Notícias das agências oficiais', 'Agências oficiais', F('conv'), ficha, manchetes(d.manchetes)),
    ];
  }

  const TIPOS = { parlamentar, municipio, estado, ministerio };
  return { reune: async (tipo, id) => (await TIPOS[tipo](id)).filter(Boolean).map(g => ({ ...g, l: g.l.map(x => typeof x === 'string' ? { t: lim(x) } : { ...x, t: lim(x.t) }) })) };
})();
