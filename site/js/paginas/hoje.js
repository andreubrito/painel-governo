/* Hoje: resumo do dia, o que vence primeiro, o que é novo desde o último dia útil, a pauta de hoje, a lista da
   pessoa e a semana resumida. Nenhum texto é gerado por IA: as frases do resumo são montadas aqui, por regra fixa,
   com os números do recorte hoje.json (as regras de leitura estão em recortes/leitura.py e descritas em /sobre). */
(function () {
  'use strict';
  const { esc, json, num, data, dataHora, dataCurta, diaSemana, lParl, lPart, lProp, lVot, tagCasa, rotProp, VOTOS, frase } = P;
  const el = id => document.getElementById(id);

  // ---------- texto ----------
  const pl = (n, um, varios) => `${num(n)} ${n === 1 ? um : varios}`;
  const ddmm = s => data(s).slice(0, 5);
  // "A, B e C"; passando do limite, "A, B, C e mais 4"
  function enumera(itens, limite) {
    const mostra = itens.slice(0, limite || itens.length), resto = itens.length - mostra.length;
    if (resto) return `${mostra.join(', ')} e mais ${num(resto)}`;
    return mostra.length > 1 ? `${mostra.slice(0, -1).join(', ')} e ${mostra[mostra.length - 1]}` : (mostra[0] || '');
  }
  // texto da fonte para o meio de uma frase: "TRANSFORMADA EM NORMA JURÍDICA" → "transformada em norma jurídica"
  const emFrase = s => { const t = frase(s || ''); return /^[A-ZÀ-Ý][a-zà-ÿ]/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t; };
  const faltam = d => d === 0 ? 'vence hoje' : d === 1 ? 'falta 1 dia' : `faltam ${d} dias`;
  const horaFrase = h => h ? String(h).replace(/:00$/, 'h').replace(':', 'h') : '';
  // "30/11 12h18"; andamento que a fonte registra só com a data fica "30/11"
  const quando = s => /T00:00/.test(s || '') || !/T/.test(s || '') ? ddmm(s) : dataHora(s).replace(/\/\d{4}/, '');
  const nomePrazo = p => p.chave ? lProp(p.chave, p.identificacao || undefined) : esc(p.identificacao || 'matéria');
  const PLENARIO = { camara: 'Plenário da Câmara', senado: 'Plenário do Senado', congresso: 'Congresso Nacional' };
  const nomeEvento = e => e.plenario ? `${e.tipo || 'Sessão'} do ${PLENARIO[e.casa] || e.orgao_nome}` : `${e.tipo || 'Reunião'} (${e.orgao || e.orgao_nome})`;
  const itensDe = e => e.n_itens ? pl(e.n_itens, 'item em pauta', 'itens em pauta') : '';
  // sessão de Plenário ou reunião que delibera; "Sessão não deliberativa", solene e especial ficam fora, a não ser que tragam pauta
  const deliberativa = e => e.n_itens > 0 || (!/n[aã]o deliberativa|solene|especial/i.test(e.tipo || '') && (e.plenario || /delibera/i.test(e.tipo || '')));
  const comExecutivo = e => e.executivo && e.executivo.length > 0;
  // dado no formato anterior (vale o recorte antigo quando a validação reprova o novo): a página continua de pé
  const andamentosDe = h => h.andamentos || (h.tramitacoes || []).map(t => ({ chave: t.chave, ementa: t.ementa, data: t.data, orgao: t.orgao, nivel: 'normal', codigo: null, rotulo: t.descricao, texto: t.despacho, outros: [], n_outros: 0 }));

  // ---------- resumo do dia: de uma a cinco frases, cada uma só quando há o que dizer ----------
  // peso decide quais frases entram quando há mais de cinco; ordem é a da página (prazos, novo, pauta)
  function frasesDoResumo(h) {
    const F = [], poe = (peso, ordem, grupo, alvo, html) => F.push({ peso, ordem, grupo, alvo, html });
    const abertos = h.prazos_7 || [];
    if (abertos.length) {
      const urg = abertos.filter(p => p.dias <= 1), resto = abertos.filter(p => p.dias > 1);
      const tipo = p => p.tipo === 'MP' ? 'vigência da medida provisória' : 'sanção ou veto';
      if (urg.length) {
        const dias = [...new Set(urg.map(p => p.dias))];
        const dia = dias.length > 1 ? 'entre hoje e amanhã' : dias[0] === 0 ? 'hoje' : 'amanhã';
        let t = `<b>${pl(urg.length, 'prazo vence', 'prazos vencem')} ${dia}</b>: ${enumera(urg.map(p => `${nomePrazo(p)} (${tipo(p)})`), 3)}.`;
        if (resto.length) {
          const ultimas = [...new Set(resto.map(p => p.fim.slice(0, 10)))];
          t += ` ${resto.length === 1 ? 'Outro vence' : `Outros ${num(resto.length)} vencem`} ${ultimas.length === 1 ? 'em ' + ddmm(ultimas[0]) : 'até ' + ddmm(ultimas[ultimas.length - 1])}.`;
        }
        poe(100, 1, 'Prazos', 'vence', t);
      } else {
        const p = abertos[0];
        poe(60, 1, 'Prazos', 'vence', `<b>${pl(abertos.length, 'prazo vence', 'prazos vencem')} nos próximos 7 dias</b>, ${abertos.length === 1 ? '' : 'o primeiro '}em ${ddmm(p.fim)}: ${nomePrazo(p)} (${tipo(p)}).`);
      }
    }
    const and = andamentosDe(h);
    const tem = (a, cod) => a.codigo === cod || (a.outros || []).some(o => o.codigo === cod);
    const perdas = and.filter(a => tem(a, 'perdeu_eficacia'));
    if (perdas.length) {
      const dias = [...new Set(perdas.map(a => (a.data || '').slice(0, 10)))];
      poe(80, 2, 'Novo', 'novo', `<b>${pl(perdas.length, 'medida provisória perdeu', 'medidas provisórias perderam')} a eficácia</b> ${dias.length === 1 ? 'em ' + ddmm(dias[0]) : 'desde ' + ddmm(h.desde)}: ${enumera(perdas.map(a => lProp(a.chave)), 4)}.`);
    }
    const mps = h.mpvs_novas || [], vetos = h.vetos_novos || [];
    if (mps.length || vetos.length) {
      const partes = [];
      if (mps.length) {
        const dias = [...new Set(mps.map(m => (m.data || '').slice(0, 10)))];
        partes.push(`<b>${pl(mps.length, 'medida provisória editada', 'medidas provisórias editadas')}</b> ${dias.length === 1 ? 'em ' + ddmm(dias[0]) : 'desde ' + ddmm(h.desde)}: ${enumera(mps.map(m => lProp(m.chave)), 4)}.`);
      }
      if (vetos.length) partes.push(`<b>${pl(vetos.length, 'veto novo', 'vetos novos')}</b>: ${enumera(vetos.map(v => `<a href="${esc(v.url)}" target="_blank" rel="noopener">${esc(rotProp(v.chave))}</a>`), 4)}.`);
      poe(75, 3, 'Novo', 'novo', partes.join(' '));
    }
    const altos = and.filter(a => a.nivel === 'alto' && !tem(a, 'perdeu_eficacia'));
    if (altos.length) {
      poe(70, 4, 'Novo', 'novo', `<b>${altos.length === 1 ? 'Andamento de peso' : pl(altos.length, '', 'andamentos de peso')}</b> em proposição do Executivo: ${enumera(altos.map(a => `${lProp(a.chave)} (${esc(emFrase(a.rotulo))})`), 3)}.`);
    }
    const vots = h.votacoes || [];
    if (vots.length) {
      const com = vots.filter(v => v.og === 'S' || v.og === 'N'), igual = com.filter(v => v.gv === true).length, comRes = com.filter(v => v.gv != null).length;
      poe(65, 5, 'Novo', 'novo', `<b>${pl(vots.length, 'votação nominal', 'votações nominais')} em Plenário</b> desde ${ddmm(h.desde)}${comRes ? `; em ${num(igual)} de ${num(comRes)} com orientação do Governo, o resultado foi igual à orientação` : ''}.`);
    }
    const em = h.emendas;
    if (em && !em.sem_comparacao && (em.d_empenhado || em.d_pago)) {
      poe(60, 5.5, 'Novo', 'novo', `<b>Emendas</b>: ${[em.d_empenhado > 0 ? `${P.reais(em.d_empenhado, true)} em empenhos novos` : '', em.d_pago > 0 ? `${P.reais(em.d_pago, true)} em pagamentos` : ''].filter(Boolean).join(' e ')} no arquivo do Portal da Transparência de ${ddmm(em.data_arquivo)}, em ${pl(em.n, 'emenda', 'emendas')}. <a href="/emendas?aba=novos">Ver quais</a>.`);
    }
    const mun = h.municipios && h.municipios.empenhos;
    if (mun && mun.n && mun.top.length) {
      const [id, nome, uf, v] = mun.top[0];
      poe(45, 5.7, 'Novo', 'novo', `<b>Municípios</b>: ${P.reais(mun.com, true)} empenhados em emendas para ${pl(mun.municipios, 'município', 'municípios')} entre ${ddmm(mun.de)} e ${ddmm(mun.ate)}. O maior valor foi para ${P.lMun(id, nome)} (${uf}), ${P.reais(v, true)}.`);
    }
    const mud = h.mudancas || [];
    if (mud.length) {
      const trocas = mud.filter(m => m.de).length, outras = mud.length - trocas;
      poe(30, 6, 'Novo', 'novo', `<b>Bancadas</b>: ${[trocas ? pl(trocas, 'troca de partido', 'trocas de partido') : '', outras ? pl(outras, 'registro de posse ou afastamento', 'registros de posse ou afastamento') : ''].filter(Boolean).join(' e ')} desde ${ddmm(h.desde)}.`);
    }
    const hoje = h.pauta_hoje || [], fora = h.fora_hoje || [];
    const sessoes = hoje.filter(e => e.plenario && deliberativa(e));
    if (sessoes.length) {
      poe(90, 7, 'Pauta', 'pauta', `<b>Em pauta hoje</b>: ${enumera(sessoes.map(e => `${esc(nomeEvento(e))}${e.hora ? ', às ' + esc(horaFrase(e.hora)) : ''}${e.n_itens ? `, com ${itensDe(e)}${comExecutivo(e) ? ` (${num(e.executivo.length)} do Executivo)` : ''}` : ''}`), 3)}.`);
    }
    if (fora.length) {
      const sessao = fora.find(e => e.plenario && deliberativa(e));
      if (sessao) {
        const como = sessao.estado === 'adiada' ? 'adiada' : /n[aã]o realizad/i.test(sessao.situacao || '') ? 'não realizada' : 'cancelada';
        const mais = fora.length - 1;
        poe(85, 8, 'Pauta', 'pauta', `<b>${esc(nomeEvento(sessao))} ${como}</b>${sessao.n_itens ? `, com ${itensDe(sessao)}` : ''}.${mais ? ` ${mais === 1 ? 'Outro evento de hoje também foi cancelado ou adiado' : `Outros ${num(mais)} eventos de hoje também foram cancelados ou adiados`}.` : ''}`);
      } else {
        poe(40, 8, 'Pauta', 'pauta', `<b>${pl(fora.length, 'evento de hoje foi cancelado ou adiado', 'eventos de hoje foram cancelados ou adiados')}</b>, nenhum deles sessão deliberativa de Plenário.`);
      }
    }
    const reunioes = hoje.filter(e => !e.plenario && deliberativa(e));
    if (reunioes.length) {
      const comExec = reunioes.filter(comExecutivo).length;
      poe(sessoes.length ? 35 : 55, 7.5, 'Pauta', 'pauta', `<b>${pl(reunioes.length, 'reunião deliberativa de comissão', 'reuniões deliberativas de comissão')}</b> hoje${comExec ? `, ${num(comExec)} com proposição do Executivo` : ''}.`);
    }
    if (h.recesso && h.hoje >= h.recesso.inicio) poe(50, 9, 'Pauta', 'pauta', `<b>Recesso parlamentar</b> até ${data(h.recesso.fim)}. Sessões só com convocação extraordinária.`);
    else if (!sessoes.length && !reunioes.length) poe(20, 9, 'Pauta', 'pauta', `Nenhuma sessão de Plenário nem reunião deliberativa ${fora.length ? 'mantida' : 'marcada'} para hoje.`);
    return F.sort((a, b) => b.peso - a.peso).slice(0, 5).sort((a, b) => a.ordem - b.ordem);
  }
  function resumo(h) {
    const F = frasesDoResumo(h);
    el('hojeResumo').innerHTML = `<ul class="resumo__lista">${F.map((f, i) => `<li class="resumo__l">${i && F[i - 1].grupo === f.grupo ? '<span class="resumo__rot"></span>' : `<a class="resumo__rot" href="#${f.alvo}">${f.grupo}</a>`}<p class="resumo__txt">${f.html}</p></li>`).join('')}</ul>`;
  }

  // ---------- vence primeiro ----------
  const corPrazo = d => d <= 1 ? 'ruim' : d <= 3 ? 'atencao' : '';
  const quandoVence = (fim, dias) => `<span class="item__quando">${data(fim)}<br><b class="${corPrazo(dias)}">${faltam(dias)}</b></span>`;
  const oficial = u => u ? `<a href="${esc(u)}" target="_blank" rel="noopener">oficial</a>` : '';
  function linhaPrazo(p, semQuando) {
    return `<li class="item${semQuando ? ' item--sem-quando' : ''}">${semQuando ? '' : quandoVence(p.fim, p.dias)}
      <div class="item__o"><div class="item__tit">${nomePrazo(p)} <span class="tag tag--congresso">${esc(p.tipo)}</span></div><p class="item__txt">${p.apelido ? `<b>${esc(p.apelido)}</b> · ` : ''}${esc(p.ementa || '')}</p></div>
      <span class="item__lado">${oficial(p.url)}</span></li>`;
  }
  // três ou mais prazos na mesma data viram uma linha só, com as ementas a um toque
  function grupoPrazo(d, g) {
    const tipos = [...new Set(g.map(p => p.tipo))];
    const tit = tipos.length === 1 ? `${num(g.length)} prazos de ${tipos[0] === 'MP' ? 'medida provisória' : 'sanção ou veto'}`
      : `${num(g.length)} prazos: ${tipos.map(t => `${num(g.filter(p => p.tipo === t).length)} de ${t === 'MP' ? 'medida provisória' : 'sanção ou veto'}`).join(' e ')}`;
    return `<li class="item">${quandoVence(d, g[0].dias)}
      <div class="item__o"><div class="item__tit">${tit}</div><p class="item__txt item__txt--forte">${g.map(nomePrazo).join(' · ')}</p>
      <details class="mais"><summary>Ver as ementas</summary><ul class="itens itens--dentro">${g.map(p => linhaPrazo(p, true)).join('')}</ul></details></div>
      <span></span></li>`;
  }
  function prazos(h, meta) {
    const ab = h.prazos_7 || [], res = h.prazos_resolvidos_7 || [];
    const fonteP = P.fonteDe(['congresso'], meta, 'prazos oficiais calculados pelo Congresso, já com o recesso');
    const nota = res.length ? `<p class="nota">${pl(res.length, 'prazo desta janela já teve desfecho e saiu', 'prazos desta janela já tiveram desfecho e saíram')} do alerta: ${enumera(res.map(p => `${nomePrazo(p)} (${esc(emFrase(p.desfecho))})`), 6)}.</p>` : '';
    if (!ab.length) { el('hojePrazos').innerHTML = `<p class="vazio">Nenhum prazo em aberto de medida provisória ou de sanção vence nos próximos 7 dias.</p>${nota}${fonteP}`; return; }
    const datas = [...new Set(ab.map(p => p.fim.slice(0, 10)))];
    el('hojePrazos').innerHTML = `<ul class="itens">${datas.map(d => {
      const g = ab.filter(p => p.fim.slice(0, 10) === d);
      return g.length <= 2 ? g.map(p => linhaPrazo(p)).join('') : grupoPrazo(d, g);
    }).join('')}</ul>${nota}${fonteP}`;
  }

  // ---------- novo desde o último dia útil ----------
  function blocoMpvs(h, meta) {
    const it = (h.mpvs_novas || []).map(m => ({ data: m.data, html: `<div class="item__tit">${lProp(m.chave)} <span class="tag tag--congresso">MP editada</span></div><p class="item__txt">${esc(m.ementa)}</p><p class="item__txt">Prazo final: ${data(m.prazo)}</p>` }))
      .concat((h.vetos_novos || []).map(v => ({ data: v.data, html: `<div class="item__tit"><a href="${esc(v.url)}" target="_blank" rel="noopener">${esc(rotProp(v.chave))}</a> <span class="tag tag--congresso">Veto ${v.total ? 'total' : 'parcial'}</span></div><p class="item__txt">${esc(v.ementa)}</p>${v.materia ? `<p class="item__txt">Projeto vetado: ${lProp(v.materia)}</p>` : ''}` })));
    if (!it.length) return { vazio: 'medida provisória editada ou veto novo', fontes: ['congresso'] };
    return { tit: 'Medidas provisórias editadas e vetos novos', html: `<ul class="itens">${it.map(x => `<li class="item"><span class="item__quando">${data(x.data)}</span><div class="item__o">${x.html}</div><span></span></li>`).join('')}</ul>` + P.fonteDe(['congresso'], meta) };
  }
  // linha de um registro atrás do andamento principal: o que a fonte escreveu, sem leitura
  let ORGAOS = {};   // sigla → nome dos órgãos da Câmara citados nos andamentos do dia (vem no recorte)
  const registro = o => `<p class="item__txt">${quando(o.data)}${o.orgao ? ' · ' + P.orgao(o.orgao, ORGAOS) : ''} · <b>${esc(frase(o.rotulo))}</b>${o.texto ? ' · ' + esc(o.texto) : ''}</p>`;
  function andamento(a) {
    const n = a.n_outros || 0, rotina = a.nivel === 'rotina';
    const det = (!rotina && a.texto ? [`<p class="item__txt">${esc(a.texto)}</p>`] : []).concat((a.outros || []).map(registro));
    const chamada = !rotina && a.texto ? (n ? `Despacho e mais ${pl(n, 'registro', 'registros')}` : 'Despacho da fonte') : `Mais ${pl(n, 'registro', 'registros')}`;
    return `<li class="item"><span class="item__quando">${quando(a.data)}${a.orgao ? `<span class="item__org">${P.orgao(a.orgao, ORGAOS)}</span>` : ''}</span>
      <div class="item__o"><div class="item__tit">${lProp(a.chave)} <span class="andou${a.nivel === 'alto' ? ' andou--alto' : ''}">${esc(frase(a.rotulo))}</span></div>
      ${rotina && a.texto ? `<p class="item__txt">${esc(a.texto)}</p>` : `<p class="item__txt">${esc(a.ementa || '')}</p>`}
      ${det.length ? `<details class="mais"><summary>${chamada}</summary>${det.join('')}</details>` : ''}</div>
      <span></span></li>`;
  }
  function blocoAndamentos(h, meta) {
    const and = andamentosDe(h), frente = and.filter(a => a.nivel !== 'rotina'), rotina = and.filter(a => a.nivel === 'rotina');
    ORGAOS = h.orgaos || {};
    if (!and.length) return { vazio: 'tramitação de proposição do Executivo', fontes: ['camara', 'senado'] };
    const total = h.n_andamentos || and.length;
    return {
      tit: 'Proposições do Executivo que andaram',
      html: (frente.length ? `<ul class="itens">${frente.map(andamento).join('')}</ul>` : '<p class="vazio">Nenhum andamento além de registros de protocolo.</p>')
        + (rotina.length ? `<details class="mais mais--bloco"><summary>${pl(rotina.length, 'proposição só com registro de protocolo', 'proposições só com registro de protocolo')} (ofícios, mensagens e publicações)</summary><ul class="itens">${rotina.map(andamento).join('')}</ul></details>` : '')
        + (total > and.length ? `<p class="nota">Mostrando ${num(and.length)} de ${num(total)} proposições. <a href="/congresso/proposicoes?ordem=ult">Ver a carteira inteira</a></p>` : '')
        + P.fonteDe(['camara', 'senado', 'congresso'], meta, 'tramitação oficial; o destaque segue regra fixa, descrita em <a href="/sobre#leitura">Sobre</a>', true),
    };
  }
  function blocoVotacoes(h, meta) {
    const vs = h.votacoes || [];
    if (!vs.length) return { vazio: 'votação nominal em Plenário', fontes: ['camara', 'senado'] };
    return { tit: 'Votações nominais em Plenário', html: `<ul class="itens">${vs.map(v => {
      const og = v.og === 'S' || v.og === 'N' ? `Governo orientou <b>${VOTOS[v.og]}</b>${v.base ? ` · ${P.pct(100 * v.al / v.base)} votaram com a orientação` : ''}` : (v.sec ? 'Votação secreta' : 'Sem orientação do Governo');
      return `<li class="item"><span class="item__quando">${dataCurta(v.data)} ${esc(v.hora || '')}<br>${tagCasa(v.casa)}</span>
      <div class="item__o"><div class="item__tit">${lVot(v.id, v.rot)}</div><p class="item__txt">${esc(v.desc)}</p><p class="item__txt">${og}</p></div>
      <span class="item__lado"><b>${esc(v.res || '')}</b><br>${num(v.s)} sim · ${num(v.n)} não</span></li>`;
    }).join('')}</ul>` + P.fonteDe(['camara', 'senado'], meta, '', true) };
  }
  function blocoMudancas(h, meta) {
    const ms = h.mudancas || [];
    if (!ms.length) return { vazio: 'troca de partido, posse ou afastamento', fontes: ['camara', 'senado'] };
    return { tit: 'Mudanças nas bancadas', html: `<ul class="itens">${ms.map(m => `<li class="item"><span class="item__quando">${data(m.data)}<br>${tagCasa(m.casa)}</span>
      <div class="item__o"><div class="item__tit">${lParl(m.id, m.nome)}</div><p class="item__txt">${m.de ? `Mudou de partido: ${lPart(m.de)} → ${lPart(m.para)}` : esc(m.evento) + (m.situacao ? ' · ' + esc(m.situacao) : '')}</p></div><span></span></li>`).join('')}</ul>` + P.fonteDe(['camara', 'senado'], meta) };
  }
  // o arquivo do Portal anda alguns dias atrás: o bloco diz de quando a quando são os empenhos
  function blocoMunicipios(h) {
    const m = h.municipios || {}, e = m.empenhos, r = m.mes;
    if (!e || !e.n) return null;
    const mes = r && `${['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'][r.mes % 100 - 1]} de ${Math.floor(r.mes / 100)}`;
    return { tit: 'Empenhos de emendas nos municípios', html: `<p class="bloco__sub">De ${data(e.de)} a ${data(e.ate)}: ${P.reais(e.com, true)} para ${pl(e.municipios, 'município', 'municípios')} e ${P.reais(e.sem, true)} sem município identificado. Os cinco com mais valor:</p>
      <ul class="itens">${e.top.slice(0, 5).map(([id, nome, uf, v, n]) => `<li class="item item--sem-quando"><div class="item__o"><div class="item__tit">${P.lMun(id, nome)} <small>${uf}</small></div><p class="item__txt">${pl(n, 'emenda', 'emendas')}</p></div><span class="item__lado"><b>${P.reais(v, true)}</b></span></li>`).join('')}</ul>
      ${r ? `<p class="nota">Repasses da União às prefeituras em ${mes}, o último mês completo: <b>${P.reais(r.total, true)}</b>, dos quais ${P.reais(r.fpm, true)} do Fundo de Participação dos Municípios. <a href="/municipios">Ver por município</a></p>` : ''}${P.fonte(m.fontes.empenhos)}` };
  }
  function novo(h, meta) {
    const blocos = [blocoMpvs(h, meta), blocoAndamentos(h, meta), blocoVotacoes(h, meta), blocoMudancas(h, meta), blocoMunicipios(h)].filter(Boolean);
    const cheios = blocos.filter(b => b.html), vazios = blocos.filter(b => !b.html);
    el('hojeDesde').textContent = `desde ${diaSemana(h.desde)}, ${data(h.desde)}`;
    // os blocos sem novidade cabem juntos numa linha
    const semNada = vazios.length ? `<p class="${cheios.length ? 'nota' : 'vazio'}">Sem registro desde ${data(h.desde)}: ${vazios.map(b => b.vazio).join('; ')}.</p>${cheios.length ? '' : P.fonteDe([...new Set(vazios.flatMap(b => b.fontes))], meta, '', true)}` : '';
    el('hojeNovo').innerHTML = (cheios.length ? `<div class="novo">${cheios.map(b => `<div><h3>${b.tit}</h3>${b.html}</div>`).join('')}</div>` : '') + semNada;
  }

  // ---------- em pauta hoje e semana ----------
  function evento(e, comData) {
    const exec = comExecutivo(e) ? `<p class="item__txt">Do Executivo: ${e.executivo.map(k => lProp(k)).join(', ')}</p>` : '';
    const estado = e.estado && e.estado !== 'marcada' ? `<b>${esc(e.situacao || '')}</b>` : esc(e.situacao || '');
    return `<li class="item"><span class="item__quando">${comData ? ddmm(e.data) + ' ' : ''}${esc(e.hora || '')}<br>${tagCasa(e.casa)}</span>
      <div class="item__o"><div class="item__tit">${esc(e.orgao_nome || e.orgao)}${e.plenario ? '' : ' <small>(' + esc(e.orgao) + ')</small>'}</div>
      <p class="item__txt">${esc(e.tipo || '')}${e.titulo ? ' · ' + esc(e.titulo) : ''}</p>${exec}</div>
      <span class="item__lado">${[e.n_itens ? pl(e.n_itens, 'item', 'itens') : '', oficial(e.url)].filter(Boolean).join(' · ')}<br><small>${estado}</small></span></li>`;
  }
  function pauta(h, meta) {
    const hoje = h.pauta_hoje || [], fora = h.fora_hoje || [];
    const rel = hoje.filter(deliberativa), outros = hoje.length - rel.length;
    let topo;
    if (rel.length) topo = `<ul class="itens">${rel.map(e => evento(e)).join('')}</ul>`;
    else if (h.recesso && h.hoje >= h.recesso.inicio) topo = `<p class="vazio"><b>Recesso parlamentar</b> até ${data(h.recesso.fim)}. Sessões só com convocação extraordinária.</p>`;
    else if (!hoje.length && !fora.length && h.proximo_evento) topo = `<p class="vazio">Nada marcado para hoje. Próximo evento conhecido: <b>${esc(h.proximo_evento.orgao_nome)}</b>, ${diaSemana(h.proximo_evento.data)} ${data(h.proximo_evento.data)} às ${esc(h.proximo_evento.hora || '')}.</p>`;
    else topo = `<p class="vazio">Nenhuma sessão de Plenário ou reunião deliberativa ${fora.length ? 'mantida' : 'marcada'} para hoje.</p>`;
    // cancelamento e adiamento ditos com todas as letras: as sessões de Plenário e as reuniões com pauta pelo nome, o resto contado
    let canc = '';
    if (fora.length) {
      const nomeados = fora.filter(e => e.plenario || e.n_itens > 0).slice(0, 3), mais = fora.length - nomeados.length;
      const como = e => e.estado === 'adiada' ? 'adiada' : /n[aã]o realizad/i.test(e.situacao || '') ? 'não realizada' : 'cancelada';
      const nomes = nomeados.map(e => `<b>${esc(nomeEvento(e))}</b> (${[como(e), horaFrase(e.hora), itensDe(e)].filter(Boolean).map(esc).join(', ')})`);
      const lista = nomes.length ? enumera(nomes.concat(mais ? [`${mais === 1 ? 'outro evento' : `outros ${num(mais)} eventos`}`] : [])) : pl(fora.length, 'evento', 'eventos');
      canc = `<p class="msg">Cancelados ou adiados hoje: ${lista}. <a href="/congresso/pauta?dia=${h.hoje}&todos=1&fora=1">Ver na pauta</a></p>`;
    }
    const semDelib = outros ? `<p class="nota">Mais ${pl(outros, 'evento mantido', 'eventos mantidos')} sem deliberação (audiências, seminários, solenidades). <a href="/congresso/pauta?dia=${h.hoje}&todos=1">Ver todos</a></p>` : '';
    el('hojePauta').innerHTML = canc + topo + semDelib + P.fonteDe(['camara', 'senado', 'congresso'], meta, 'agenda oficial de cada Casa', true);
  }
  function semana(h, meta) {
    const evs = h.pauta_semana || [];
    const frente = evs.filter(e => (e.plenario && deliberativa(e)) || comExecutivo(e)), demais = evs.filter(e => !frente.includes(e));
    const fonteS = P.fonteDe(['camara', 'senado', 'congresso'], meta, '', true);
    const porDia = lista => [...new Set(lista.map(e => e.data))].map(d => `<h3 class="dia">${esc(diaSemana(d))}, ${data(d)}</h3><ul class="itens">${lista.filter(e => e.data === d).map(e => evento(e)).join('')}</ul>`).join('');
    const resto = demais.length ? `<details class="mais mais--bloco"><summary>Ver ${demais.length === 1 ? 'a outra reunião' : `as outras ${num(demais.length)} reuniões e sessões`} com pauta na semana</summary>${porDia(demais)}</details>` : '';
    el('hojeSemana').innerHTML = (frente.length ? porDia(frente) : `<p class="vazio">Nenhuma sessão deliberativa de Plenário nem reunião com proposição do Executivo marcada até o fim desta semana.</p>`) + resto + fonteS;
  }

  // ---------- sua lista ----------
  async function minhaLista() {
    const caixa = el('hojeLista');
    const l = P.lista();
    if (!l.length) { caixa.innerHTML = '<p class="vazio">Sua lista está vazia. Nas fichas, use o botão “Acompanhar”.</p>'; return; }
    // as linhas de emenda da cidade guardam o número do autor e o dia contado de uma data zero: nomes.json traz os dois
    const nomes = l.some(x => x.tipo === 'municipio') ? await json('nomes.json').catch(() => null) : null;
    const linhas = await Promise.all(l.map(async x => {
      if (x.tipo === 'proposicao') {
        try { const d = await json(`prop/${P.fatia(x.id)}.json`); const p = d[x.id] || {}; const ult = (p.tramitacao || []).slice(-1)[0];
          const sit = p.sit || (p.camara && p.camara.situacao);
          return { x, txt: `${esc(p.fase || '')}${sit ? ' · ' + esc(frase(sit)) : ''}${ult ? ' · última tramitação em ' + data(ult.data) : ''}` }; } catch (e) { return { x, txt: '' }; }
      }
      if (x.tipo === 'municipio') {
        try { const m = await json(`municipio/${x.id}.json`), u = nomes && (m.emd || []).filter(e => e[6] != null).sort((a, b) => b[6] - a[6])[0];
          return { x, txt: u ? `Empenho de emenda mais novo em ${data(new Date(Date.parse(nomes.dia_zero + 'T00:00:00Z') + u[6] * 864e5).toISOString().slice(0, 10))}: ${esc(nomes.autores[u[3]][0])}, ${P.reais(u[4], true)} empenhados na cidade` : nomes ? 'Sem empenho de emenda desde 2023' : '' }; } catch (e) { return { x, txt: '' }; }
      }
      return { x, txt: '' };
    }));
    const link = x => x.tipo === 'parlamentar' ? lParl(x.id, x.rotulo) : x.tipo === 'partido' ? lPart(x.id) : x.tipo === 'municipio' ? P.lMun(x.id, x.rotulo) : x.tipo === 'estado' ? P.lEst(x.id, x.rotulo) : lProp(x.id, x.rotulo);
    caixa.innerHTML = `<ul class="itens">${linhas.map(({ x, txt }) => `<li class="item"><span class="item__quando">${esc({ parlamentar: 'Parlamentar', partido: 'Partido', municipio: 'Município', estado: 'Estado', proposicao: 'Proposição' }[x.tipo] || '')}</span><div class="item__o"><div class="item__tit">${link(x)}</div>${txt ? `<p class="item__txt">${txt}</p>` : ''}</div><span class="item__lado"><button class="lnk" type="button" data-tira="${esc(x.tipo + '|' + x.id)}">Tirar</button></span></li>`).join('')}</ul>
      <p class="nota"><button class="lnk" type="button" id="listaExp">Exportar a lista</button> · <label class="lnk" style="cursor:pointer">Importar lista<input type="file" id="listaImp" accept=".json,application/json" hidden></label> <span id="listaMsg" role="status"></span></p>`;
    caixa.querySelectorAll('[data-tira]').forEach(b => b.onclick = () => { const [t, i] = b.dataset.tira.split('|'); P.salvarLista(P.lista().filter(x => !(x.tipo === t && x.id === i))); minhaLista(); });
    el('listaExp').onclick = () => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(P.lista(), null, 1)], { type: 'application/json' })); a.download = 'minha_lista_painel.json'; a.click(); };
    el('listaImp').onchange = ev => { const f = ev.target.files[0]; if (!f) return; f.text().then(t => { try { const n = JSON.parse(t); if (Array.isArray(n)) { const atual = P.lista(); n.forEach(i => { if (i && i.tipo && i.id && !atual.some(a => a.tipo === i.tipo && a.id === i.id)) atual.push(i); }); P.salvarLista(atual); minhaLista(); } else throw new Error('formato'); } catch (e) { el('listaMsg').textContent = 'Este arquivo não é uma lista exportada daqui.'; } }); };
  }

  async function iniciar() {
    try {
      const [h, meta, saude] = await Promise.all([json('hoje.json'), json('meta.json'), json('saude.json').catch(() => null)]);
      el('hojeData').textContent = `${P.maiuscula(diaSemana(h.hoje))}, ${data(h.hoje)}.`;
      if (saude) {
        const falhas = Object.entries(saude.fontes).filter(([, f]) => !f.ok);
        if (falhas.length) el('hojeAlerta').innerHTML = `<p class="nota nota--falha"><b>Fonte com falha na última atualização:</b> ${falhas.map(([, f]) => esc(f.nome) + (f.ultimo_sucesso ? ' (vale o dado de ' + dataHora(f.ultimo_sucesso) + ')' : '')).join('; ')}. <a href="/dados">Detalhes</a></p>`;
      }
      if (h.recesso && h.hoje < h.recesso.inicio) el('hojeAlerta').insertAdjacentHTML('beforeend', `<p class="nota">Recesso parlamentar de ${data(h.recesso.inicio)} a ${data(h.recesso.fim)}.</p>`);
      resumo(h); prazos(h, meta); novo(h, meta); pauta(h, meta); semana(h, meta);
    } catch (e) { P.falha('#hojeResumo', e, 'o resumo de hoje'); }
    await minhaLista();
    P.irParaAncora();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
