/* Hoje no Congresso: resumo do dia, o que vence primeiro, o que é novo desde o último dia útil, a agenda, o Governo no
   Plenário e a lista da pessoa. Nenhum texto é gerado por IA: as frases do resumo são montadas aqui, por regra fixa,
   com os números do recorte hoje.json (as regras de leitura estão em recortes/leitura.py e descritas em /sobre). */
(function () {
  'use strict';
  const { esc, json, num, data, dataHora, diaSemana, lParl, lPart, lProp, tagCasa, rotProp, frase } = P;
  const { fx, q, bh, cols, linha, lk, n, pc, plural, voto, marcas, pes, av, fotoPar } = Q;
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
  // "30/11 12h18"; andamento que a fonte registra só com a data fica "30/11"
  const quando = s => /T00:00/.test(s || '') || !/T/.test(s || '') ? ddmm(s) : dataHora(s).replace(/\/\d{4}/, '');
  // item sem ficha no painel (o coletor ainda não achou a origem) leva à página oficial dele
  const nomePrazo = p => p.chave ? lProp(p.chave, p.identificacao || undefined) : p.url ? `<a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.identificacao || 'matéria')}</a>` : esc(p.identificacao || 'matéria');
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
    const mud = h.mudancas || [];
    if (mud.length) {
      const trocas = mud.filter(m => m.de).length, outras = mud.length - trocas;
      poe(30, 6, 'Novo', 'novo', `<b>Bancadas</b>: ${[trocas ? pl(trocas, 'troca de partido', 'trocas de partido') : '', outras ? pl(outras, 'registro de posse ou afastamento', 'registros de posse ou afastamento') : ''].filter(Boolean).join(' e ')} desde ${ddmm(h.desde)}.`);
    }
    const hoje = h.pauta_hoje || [], fora = h.fora_hoje || [];
    const sessoes = hoje.filter(e => e.plenario && deliberativa(e));
    if (sessoes.length) {
      poe(90, 7, 'Pauta', 'pauta', `<b>Em pauta hoje</b>: ${enumera(sessoes.map(e => `${esc(nomeEvento(e))}${e.hora ? ', às ' + esc(P.hora(e.hora)) : ''}${e.n_itens ? `, com ${itensDe(e)}${comExecutivo(e) ? ` (${num(e.n_exec || e.executivo.length)} do Executivo)` : ''}` : ''}`), 3)}.`);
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
  const corPrazo = d => d <= 3 ? 'atencao' : '';
  const quandoVence = (fim, dias) => `<span class="item__quando">${ddmm(fim)}<br><b class="${corPrazo(dias)}">${faltam(dias)}</b></span>`;
  const oficial = u => u ? `<a href="${esc(u)}" target="_blank" rel="noopener">oficial</a>` : '';
  const TIPO_PRAZO = { mp: ['medida provisória', 'medidas provisórias'], sancao: ['projeto à espera de sanção ou veto', 'projetos à espera de sanção ou veto'], outro: ['outro prazo', 'outros prazos'] };
  const espera = p => p.tipo === 'MP' ? 'Fim da validade da MP' : 'Sanção ou veto';
  function linhaPrazo(p, semQuando) {
    return `<li class="item${semQuando ? ' item--sem-quando' : ''}">${semQuando ? '' : quandoVence(p.fim, p.dias)}
      <div class="item__o"><div class="item__tit">${nomePrazo(p)}</div><p class="item__txt">${espera(p)}. ${esc(p.apelido || p.ementa || '')}</p></div>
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
  // um dia por coluna: medida provisória e sanção na cor cheia, os outros prazos no tom claro
  function prazosPorDia(h) {
    const Qd = h.quadro, dias = [];
    if (!Qd || !Qd.dias.length) return '';
    for (let d = new Date(h.hoje + 'T12:00:00Z'); d.toISOString().slice(0, 10) <= Qd.ate; d = new Date(+d + 864e5)) dias.push(d.toISOString().slice(0, 10));
    const cont = dias.map(d => { const l = Qd.dias.filter(x => x[0] === d), k = t => l.filter(x => x[1] === t).length; return [d, l.length, k('mp') + k('sancao'), ['mp', 'sancao', 'outro'].filter(k).map(t => plural(k(t), ...TIPO_PRAZO[t])).join(', ')]; });
    const maior = cont.reduce((a, x) => x[1] > a[1] ? x : a, ['', 0]), outros = cont.some(x => x[1] > x[2]);
    if (!maior[1]) return '';
    const grafico = cols(cont.map(([d, t, c, txt]) => ['', t, c, `${ddmm(d)}: ${txt || 'nenhum prazo'}`]), 132, { c: 'mm', rot: 0, alt: `Prazos por dia, de ${data(h.hoje)} a ${data(Qd.ate)}. O dia com mais prazos é ${data(maior[0])}: ${maior[3]}` });
    return q('', `Prazos por dia até ${ddmm(Qd.ate)}`, `O dia mais cheio é ${ddmm(maior[0])}: ${maior[3]}`, `${grafico}<div class="eixo"><span>${ddmm(dias[0])}</span><span>${ddmm(dias[15])}</span><span>${ddmm(dias[dias.length - 1])}</span></div>${outros ? Q.leg2([['', 'Medida provisória, sanção ou veto'], ['l', 'Outros prazos']]) : ''}`);
  }
  // a validade que resta de cada medida provisória, na mesma escala
  function mpvsEmVigor(h) {
    const l = (h.quadro && h.quadro.mpvs || []).filter(m => m[3] != null && m[3] >= 0);
    if (!l.length) return '';
    const mx = Math.max(120, ...l.map(m => m[3])), k = 8, meio = Math.ceil(Math.min(l.length, k) / 2);
    const linhas = l.slice(0, k).map(([ch, nome, fim, dias]) => [`${lProp(ch, nome)} <span class="nada">${esc(rotProp(ch))}</span>`, `<span class="nada">${ddmm(fim)}</span>&ensp;<b class="${dias <= 15 ? 'atencao' : ''}">${plural(dias, 'dia', 'dias')}</b>`, dias, null, dias <= 15 ? 'v' : '']);
    return q('i', 'Medidas provisórias em vigor', 'Dias que faltam para perder a validade se o Congresso não votar', `<div class="duas">${bh(linhas.slice(0, meio), mx)}${linhas.length > meio ? bh(linhas.slice(meio), mx) : ''}</div>${l.length > k ? lk('/congresso/prazos', `Ver as ${n(l.length)} medidas provisórias`, 'ver') : ''}`);
  }
  function prazos(h, meta) {
    const ab = h.prazos_7 || [], res = h.prazos_resolvidos_7 || [], Qd = h.quadro;
    const nota = res.length ? `<p class="nota">${pl(res.length, 'prazo desta janela já teve desfecho e saiu', 'prazos desta janela já tiveram desfecho e saíram')} do alerta: ${enumera(res.map(p => `${nomePrazo(p)} (${esc(emFrase(p.desfecho))})`), 6)}.</p>` : '';
    const datas = [...new Set(ab.map(p => p.fim.slice(0, 10)))];
    const lista = ab.length ? `<ul class="itens">${datas.map(d => {
      const g = ab.filter(p => p.fim.slice(0, 10) === d);
      return g.length <= 2 ? g.map(p => linhaPrazo(p)).join('') : grupoPrazo(d, g);
    }).join('')}</ul>` : '<p class="vazio">Nenhum prazo em aberto de medida provisória ou de sanção vence nos próximos 7 dias.</p>';
    const fila = Qd ? `<div class="nums">${[[Qd.sancao, '/congresso/prazos?aba=sancao', 'à espera de sanção ou veto'], [Qd.vetos[0], '/congresso/prazos?aba=vetos', 'vetos que o Congresso não votou'], [Qd.vetos[1], '/congresso/prazos?aba=vetos', 'vetos que trancam a pauta']].map(([v, u, t]) => `<a href="${u}"><b>${n(v)}</b><span class="sub">${t}</span></a>`).join('')}</div>` : '';
    el('hojePrazos').innerHTML = fx(q('', 'Nos próximos 7 dias', '', lista + nota + fila), prazosPorDia(h), mpvsEmVigor(h)) + P.fonteDe(['congresso'], meta, 'prazos oficiais calculados pelo Congresso, já com o recesso');
  }

  // ---------- novo desde o último dia útil ----------
  let ORGAOS = {};   // sigla → nome dos órgãos da Câmara citados nos andamentos do dia (vem no recorte)
  // registro atrás do andamento principal: o que a fonte escreveu, sem leitura
  const registro = o => `<p class="item__txt">${quando(o.data)}${o.orgao ? ' · ' + P.orgao(o.orgao, ORGAOS) : ''} · <b>${esc(frase(o.rotulo))}</b>${o.texto ? ' · ' + esc(o.texto) : ''}</p>`;
  function andamento(a) {
    const k = a.n_outros || 0, rotina = a.nivel === 'rotina';
    const det = (!rotina && a.texto ? [`<p class="item__txt">${esc(a.texto)}</p>`] : []).concat((a.outros || []).map(registro));
    const chamada = !rotina && a.texto ? (k ? `Despacho e mais ${pl(k, 'registro', 'registros')}` : 'Despacho da fonte') : `Mais ${pl(k, 'registro', 'registros')}`;
    const nomeOrg = a.orgao ? P.orgao(a.orgao, ORGAOS) : '', longo = nomeOrg.replace(/<[^>]*>/g, '').length > 14;
    return `<li class="item"><span class="item__quando">${quando(a.data)}${nomeOrg && !longo ? `<span class="item__org">${nomeOrg}</span>` : ''}</span>
      <div class="item__o"><div class="item__tit">${lProp(a.chave)} <span class="andou${a.nivel === 'alto' ? ' andou--alto' : ''}">${esc(frase(a.rotulo))}</span></div>${longo ? `<p class="item__txt">${nomeOrg}</p>` : ''}
      ${rotina && a.texto ? `<p class="item__txt">${esc(a.texto)}</p>` : `<p class="item__txt">${esc(a.ementa || '')}</p>`}
      ${det.length ? `<details class="mais"><summary>${chamada}</summary>${det.join('')}</details>` : ''}</div>
      <span></span></li>`;
  }
  function blocoAndamentos(h) {
    const and = andamentosDe(h), frente = and.filter(a => a.nivel !== 'rotina'), rotina = and.filter(a => a.nivel === 'rotina');
    ORGAOS = h.orgaos || {};
    if (!and.length) return { vazio: 'tramitação de proposição do Executivo' };
    const total = h.n_andamentos || and.length;
    return {
      tit: 'Proposições do Executivo que andaram', sub: 'A ordem segue o peso do andamento, por regra fixa descrita em <a class="liga" href="/sobre#leitura">Sobre</a>',
      html: (frente.length ? `<ul class="itens">${frente.slice(0, 8).map(andamento).join('')}</ul>${frente.length > 8 ? `<details class="mais mais--bloco"><summary>Mais ${pl(frente.length - 8, 'proposição que andou', 'proposições que andaram')}</summary><ul class="itens">${frente.slice(8).map(andamento).join('')}</ul></details>` : ''}` : '<p class="vazio">Nenhum andamento além de registros de protocolo.</p>')
        + (rotina.length ? `<details class="mais mais--bloco"><summary>${pl(rotina.length, 'proposição só com registro de protocolo', 'proposições só com registro de protocolo')} (ofícios, mensagens e publicações)</summary><ul class="itens">${rotina.map(andamento).join('')}</ul></details>` : '')
        + (total > and.length ? `<p class="nota">Mostrando ${num(and.length)} de ${num(total)} proposições. <a href="/congresso/proposicoes?ordem=ult">Ver a carteira inteira</a></p>` : ''),
    };
  }
  function blocoMpvs(h) {
    const it = (h.mpvs_novas || []).map(m => [m.data, lProp(m.chave), `MP editada em ${ddmm(m.data)}, vale até ${data(m.prazo)}. ${esc(m.ementa)}`])
      .concat((h.vetos_novos || []).map(v => [v.data, `<a href="${esc(v.url)}" target="_blank" rel="noopener">${esc(rotProp(v.chave))}</a>`, `Veto ${v.total ? 'total' : 'parcial'} de ${ddmm(v.data)}. ${esc(v.ementa)}`]));
    if (!it.length) return { vazio: 'medida provisória editada ou veto novo' };
    return { tit: 'Medidas provisórias e vetos', html: `<ul class="itens">${it.sort((a, b) => b[0].localeCompare(a[0])).map(x => `<li class="item item--sem-quando"><div class="item__o"><div class="item__tit">${x[1]}</div><p class="item__txt">${x[2]}</p></div></li>`).join('')}</ul>` };
  }
  function blocoVotacoes(h) {
    const vs = h.votacoes || [], tipos = (h.quadro || {}).tipos;
    if (!vs.length) return { vazio: 'votação nominal em Plenário' };
    const linhas = vs.map(v => voto(v, tipos, `${v.casa === 'camara' ? 'Câmara' : 'Senado'}, ${ddmm(v.data)}${v.hora ? ' ' + v.hora : ''}`));
    return { tit: 'Votações nominais em Plenário', sub: 'A barra cheia é o Sim', html: `<ul class="vts">${linhas.slice(0, 6).join('')}</ul>${linhas.length > 6 ? `<details class="mais mais--bloco"><summary>Mais ${pl(linhas.length - 6, 'votação', 'votações')}</summary><ul class="vts">${linhas.slice(6).join('')}</ul></details>` : ''}` };
  }
  function blocoMudancas(h) {
    const ms = h.mudancas || [];
    if (!ms.length) return { vazio: 'troca de partido, posse ou afastamento' };
    return { tit: 'Mudanças nas bancadas', html: `${Q.abre(ms.length, 10, k => `<ol class="lid">${ms.slice(0, k).map(m => `<li>${pes(av(fotoPar(m.id), m.nome), lParl(m.id, m.nome), Q.trocou(m))}<span class="nada">${m.casa === 'camara' ? 'Câmara' : 'Senado'}, ${ddmm(m.data)}</span></li>`).join('')}</ol>`, { passo: 40 })}${ms.some(m => m.de) ? lk('/congresso/bancadas#trocas', 'Ver as trocas dos últimos 180 dias', 'ver') : ''}` };
  }
  function novo(h, meta) {
    const and = blocoAndamentos(h), lado = [blocoVotacoes(h), blocoMpvs(h), blocoMudancas(h)];
    const cheios = lado.filter(b => b.html), vazios = [and, ...lado].filter(b => !b.html);
    el('hojeDesde').textContent = `Desde ${diaSemana(h.desde)}, ${data(h.desde)}`;
    // os blocos sem novidade cabem juntos numa linha
    const semNada = vazios.length ? `<p class="${vazios.length < 4 ? 'nota' : 'vazio'}">Sem registro desde ${data(h.desde)}: ${vazios.map(b => b.vazio).join('; ')}.</p>` : '';
    const bloco = b => `<h2>${b.tit}</h2>${b.sub ? `<p class="sub">${b.sub}</p>` : ''}${b.html}`;
    const direita = cheios.map(bloco).join('');
    el('hojeNovo').innerHTML = (and.html && direita ? `<div class="fx"><div class="q g">${bloco(and)}</div><div class="q p q--pilha">${direita}</div></div>`
      : and.html ? `<div class="fx"><div class="q i">${bloco(and)}</div></div>` : cheios.length ? `<div class="fx">${cheios.map(b => `<div class="q">${bloco(b)}</div>`).join('')}</div>` : '')
      + semNada + P.fonteDe(['camara', 'senado', 'congresso'], meta, 'tramitação, votações e filiações oficiais de cada Casa', true);
  }

  // ---------- o Governo no Plenário: últimas votações, voto por ano e a carteira em andamento ----------
  function quadro(h, meta) {
    const Qd = h.quadro;
    if (!Qd) { el('quadro').hidden = true; return; }
    const CASAS = [['camara', 'Câmara'], ['senado', 'Senado']], anos = [...new Set(CASAS.flatMap(([c]) => Object.keys(Qd.ano[c])))].sort(), este = anos[anos.length - 1];
    const ult = CASAS.filter(([c]) => Qd.ultimas[c].length).map(([c, nome]) => {
      const l = Qd.ultimas[c], ig = l.filter(x => x[6] === true).length, com = l.filter(x => x[6] != null).length;
      return `<h3 class="tit3">${nome}: ${n(ig)} das últimas ${n(com)}</h3>${marcas(l, c, Qd.tipos, `${nome}: últimas ${l.length} votações com orientação do Governo; em ${ig} de ${com}, o resultado foi igual à orientação`)}<div class="eixo"><span>${data(l[0][1])}</span><span>${data(l[l.length - 1][1])}</span></div>`;
    }).join('');
    const taxa = (c, a) => { const x = Qd.ano[c][a]; return x && x[1] ? 100 * x[0] / x[1] : null; };
    const serie = CASAS.map(([c, nome]) => ({ v: anos.map(a => taxa(c, a)), c: Q.COR_CASA[c], n: `${nome} ${pc(taxa(c, este), 0)}` }));
    const dica = i => CASAS.map(([c, nome]) => { const x = Qd.ano[c][anos[i]]; return x ? `${nome} em ${anos[i]}: ${pc(taxa(c, anos[i]))} dos votos, em ${n(x[2])} votações` : ''; }).filter(Boolean).join('. ');
    const fases = Object.entries(Qd.fases), nFases = fases.reduce((t, [, x]) => t + Object.values(x).reduce((a, b) => a + b, 0), 0);
    const ROT = { 'Em tramitação': 'Medidas provisórias em tramitação', Congresso: 'Congresso, em sessão conjunta', 'Sanção': 'À espera de sanção' };
    el('hojeQuadro').innerHTML = fx(
      q('', 'Resultado das últimas votações', 'Para cima, saiu o que o Governo orientou; para baixo, o contrário', ult),
      q('', 'Votos dados com o governo, por ano', 'De todos os votos registrados, quantos seguiram a orientação', `${linha(serie, { h: 210, mn: 60, mx: 100, eixo: [60, 80, 100], fim: 1, dica, rot: anos, alt: serie.map(s => `${s.n} em ${este}`).join('; ') })}${lk('/congresso/votacoes', 'Ver as votações e os partidos', 'ver')}`),
    ) + fx(
      q('', `Proposições do Executivo em andamento: ${n(nFases)}`, 'Onde cada uma está agora', `${bh(fases.map(([f, x]) => { const t = Object.values(x).reduce((a, b) => a + b, 0); return [lk('/congresso/proposicoes?fase=' + encodeURIComponent(f), esc(ROT[f] || f)), `<span class="nada">${Object.entries(x).map(([k, v]) => `${n(v)} ${k}`).join(', ')}</span>&ensp;${n(t)}`, t]; }))}${lk('/congresso/proposicoes', 'Ver a carteira do Executivo', 'ver')}`),
      Qd.parados && Qd.parados.length ? q('', 'Sem andamento há mais tempo', 'Projetos do Executivo na Câmara ou no Senado, pela data do último registro', Q.tq([['Projeto'], ['Último registro', 1]], Qd.parados.map(([ch, em, f, ult]) => [`${lProp(ch)}<span class="sub">${esc(em)}</span>`, `${data(ult)}<span class="sub">${esc(f)}</span>`]))) : '',
    ) + P.fonteDe(['camara', 'senado', 'congresso'], meta, esc(Qd.definicao), true);
  }

  // ---------- em pauta hoje e semana ----------
  function evento(e, comData) {
    const sobra = (e.n_exec || 0) - (e.executivo || []).length;
    const exec = comExecutivo(e) ? `<p class="item__txt">Do Executivo: ${e.executivo.map(k => `<span class="nw">${lProp(k)}</span>`).join(', ')}${sobra > 0 ? ` e mais ${num(sobra)}` : ''}</p>` : '';
    // o título da sessão costuma repetir o tipo ("Sessão Deliberativa Extraordinária"): fica o mais completo dos dois
    const tipo = String(e.tipo || ''), tit = String(e.titulo || '').trim().replace(/SESSÃO/g, 'sessão').replace(/\.$/, '');
    const oque = !tit || /^Discussão e votação de propostas legislativas$/i.test(tit) ? tipo : P.semAcento(tit).startsWith(P.semAcento(tipo)) ? tit : `${tipo}. ${tit}`;
    return `<li class="item"><span class="item__quando">${comData ? ddmm(e.data) + ' ' : ''}${esc(P.hora(e.hora))}<br>${tagCasa(e.casa)}${e.situacao ? `<span class="item__org">${esc(e.situacao)}</span>` : ''}</span>
      <div class="item__o"><div class="item__tit">${esc(e.orgao_nome || e.orgao)}${e.plenario ? '' : ' <small>(' + esc(e.orgao) + ')</small>'}</div>
      <p class="item__txt">${esc(oque)}</p>${exec}</div>
      <span class="item__lado">${[e.n_itens ? pl(e.n_itens, 'item', 'itens') : '', oficial(e.url)].filter(Boolean).join(' · ')}</span></li>`;
  }
  function pauta(h, meta) {
    const hoje = h.pauta_hoje || [], fora = h.fora_hoje || [];
    const rel = hoje.filter(deliberativa), outros = hoje.length - rel.length;
    let topo;
    if (rel.length) {
      const peso = e => e.plenario ? 0 : comExecutivo(e) ? 1 : 2, ord = rel.slice().sort((a, b) => peso(a) - peso(b)), k = Math.max(4, ord.filter(e => peso(e) < 2).length), mais = ord.slice(k);
      topo = `<ul class="itens">${ord.slice(0, k).map(e => evento(e)).join('')}</ul>${mais.length ? `<details class="mais mais--bloco"><summary>Mais ${pl(mais.length, 'reunião deliberativa de comissão', 'reuniões deliberativas de comissão')}</summary><ul class="itens">${mais.map(e => evento(e)).join('')}</ul></details>` : ''}`;
    }
    else if (h.recesso && h.hoje >= h.recesso.inicio) topo = `<p class="vazio"><b>Recesso parlamentar</b> até ${data(h.recesso.fim)}. Sessões só com convocação extraordinária.</p>`;
    else topo = `<p class="vazio">Nenhuma sessão de Plenário ou reunião deliberativa ${fora.length ? 'mantida' : 'marcada'} para hoje.</p>`;
    // cancelamento e adiamento ditos com todas as letras: as sessões de Plenário e as reuniões com pauta pelo nome, o resto contado
    let canc = '';
    if (fora.length) {
      const nomeados = fora.filter(e => e.plenario || e.n_itens > 0).slice(0, 3), mais = fora.length - nomeados.length;
      const como = e => e.estado === 'adiada' ? 'adiada' : /n[aã]o realizad/i.test(e.situacao || '') ? 'não realizada' : 'cancelada';
      const nomes = nomeados.map(e => `<b>${esc(nomeEvento(e))}</b> (${[como(e), P.hora(e.hora), itensDe(e)].filter(Boolean).map(esc).join(', ')})`);
      const lista = nomes.length ? enumera(nomes.concat(mais ? [`${mais === 1 ? 'outro evento' : `outros ${num(mais)} eventos`}`] : [])) : pl(fora.length, 'evento', 'eventos');
      canc = `<p class="msg">Cancelados ou adiados hoje: ${lista}. <a href="/congresso/pauta?dia=${h.hoje}&todos=1&fora=1">Ver na pauta</a></p>`;
    }
    const semDelib = outros ? `<p class="nota">Mais ${pl(outros, 'evento mantido', 'eventos mantidos')} sem deliberação (audiências, seminários, solenidades). <a href="/congresso/pauta?dia=${h.hoje}&todos=1">Ver todos</a></p>` : '';
    el('hojePauta').innerHTML = canc + topo + semDelib;
    el('hojeAgendaFonte').innerHTML = P.fonteDe(['camara', 'senado', 'congresso'], meta, 'agenda oficial de cada Casa', true);
  }
  function semana(h) {
    const evs = h.pauta_semana || [], proximo = evs.length ? null : h.proximo_evento;
    const frente = evs.filter(e => (e.plenario && deliberativa(e)) || comExecutivo(e)), demais = evs.filter(e => !frente.includes(e));
    const porDia = lista => [...new Set(lista.map(e => e.data))].map(d => `<h3 class="dia">${esc(P.maiuscula(diaSemana(d)))}, ${data(d)}</h3><ul class="itens">${lista.filter(e => e.data === d).map(e => evento(e)).join('')}</ul>`).join('');
    const resto = demais.length ? `<details class="mais mais--bloco"><summary>Ver ${demais.length === 1 ? 'a outra reunião' : `as outras ${num(demais.length)} reuniões e sessões`} com pauta na semana</summary>${porDia(demais)}</details>` : '';
    el('hojeSemana').innerHTML = (frente.length ? porDia(frente) : `<p class="vazio">${proximo ? `Nada marcado até o fim da semana. O próximo evento conhecido é ${diaSemana(proximo.data)}, ${data(proximo.data)}${proximo.hora ? ' às ' + esc(P.hora(proximo.hora)) : ''}: <b>${esc(proximo.titulo || proximo.tipo || nomeEvento(proximo))}</b>, ${proximo.orgao === 'CN' ? 'no Congresso Nacional' : esc(nomeEvento(proximo))}.` : 'Nenhuma sessão deliberativa de Plenário nem reunião com proposição do Executivo marcada até o fim desta semana.'}</p>`) + resto;
  }

  // ---------- sua lista ----------
  async function minhaLista() {
    const caixa = el('hojeLista');
    const l = P.lista();
    if (!l.length) { caixa.innerHTML = '<p class="vazio">Sua lista está vazia. Use “Acompanhar” nas fichas de parlamentares, partidos, proposições, municípios e estados: ela fica guardada neste navegador.</p>'; return; }
    // as linhas de emenda da cidade guardam o número do autor e o dia contado de uma data zero: nomes.json traz os dois
    const nomes = l.some(x => x.tipo === 'municipio') ? await json('nomes.json').catch(() => null) : null;
    const linhas = await Promise.all(l.map(async x => {
      if (x.tipo === 'proposicao') {
        try { const p = (await P.fichaDaProposicao(x.id)) || {}; const ult = (p.tramitacao || []).slice(-1)[0];
          const sit = p.sit || (p.camara && p.camara.situacao);
          return { x, txt: `${esc(p.fase === '—' ? 'Sem desfecho na fonte' : p.fase || '')}${sit ? ' · ' + esc(frase(sit)) : ''}${ult ? ' · última tramitação em ' + data(ult.data) : ''}` }; } catch (e) { return { x, txt: '' }; }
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
      const [h, meta, saude] = await Promise.all([json('hoje.json').then(P.noDia), json('meta.json'), json('saude.json').catch(() => null)]);
      el('hojeData').textContent = `${P.maiuscula(diaSemana(h.hoje))}, ${data(h.hoje)}.${h.coleta ? ` Dados da atualização de ${data(h.coleta)}.` : ''}${h.recesso && h.hoje < h.recesso.inicio ? ` Recesso parlamentar de ${data(h.recesso.inicio)} a ${data(h.recesso.fim)}.` : ''}`;
      if (saude) {
        const falhas = Object.entries(saude.fontes).filter(([id, f]) => !f.ok && P.CASAS[id]);   // só as desta página: Câmara, Senado e Congresso
        if (falhas.length) el('hojeAlerta').innerHTML = `<p class="nota nota--falha"><b>Fonte com falha na última atualização:</b> ${falhas.map(([, f]) => esc(f.nome) + (f.ultimo_sucesso ? ' (vale o dado de ' + dataHora(f.ultimo_sucesso) + ')' : '')).join('; ')}. <a href="/dados">Detalhes</a></p>`;
      }
      resumo(h); prazos(h, meta); novo(h, meta); pauta(h, meta); semana(h); quadro(h, meta);
    } catch (e) { P.falha('#hojeResumo', e, 'o resumo de hoje'); document.querySelectorAll('#conteudo > .fch:not(#lista)').forEach(s => { s.hidden = true; }); }
    await minhaLista();
    P.irParaAncora();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
