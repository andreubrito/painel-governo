/* O que se votou: as decisões dos Plenários da Câmara, do Senado e do Congresso em cada semana, com e sem votação
   nominal (recortes/gerar.py, _semanas). Cada proposição vem explicada pelo resumo já publicado (textos/resumos,
   escrito antes e conferido; nada de IA roda aqui) ou, sem resumo, pela ementa oficial, com esse rótulo. O que cada
   decisão quer dizer (texto-base, destaque, turno, urgência) abre no glossário. */
(function () {
  'use strict';
  const { esc, json, num, data, lProp, lVot, rotProp, tagCasa } = P;
  const NOME = { camara: 'Câmara', senado: 'Senado', congresso: 'Congresso' };
  const pl = (n, um, varios) => `${num(n)} ${n === 1 ? um : varios}`;
  const ddmm = s => data(s).slice(0, 5);
  const fimDe = s => { const d = new Date(s + 'T12:00:00'); d.setDate(d.getDate() + 6); return d.toISOString().slice(0, 10); };
  const intervalo = s => `${ddmm(s)} a ${data(fimDe(s))}`;
  // para a lista de semanas, que precisa caber no celular: "7 a 13/12/2026" ou "28/12 a 3/1/2027"
  const curto = s => { const a = new Date(s + 'T12:00:00'), b = new Date(fimDe(s) + 'T12:00:00');
    return a.getMonth() === b.getMonth() ? `${a.getDate()} a ${b.getDate()}/${b.getMonth() + 1}/${b.getFullYear()}` : `${a.getDate()}/${a.getMonth() + 1} a ${b.getDate()}/${b.getMonth() + 1}/${b.getFullYear()}`; };

  // o que a Câmara decidiu, em palavras: verbo pelo resultado e objeto pelo tipo de decisão (recortes/leitura.py)
  const VERBO = { aprovado: 'aprovou', rejeitado: 'rejeitou', mantido: 'manteve', retirado: 'retirou' };
  function objeto(t) {
    switch (t) {
      case 'texto': return 'o texto';
      case 'texto_base': return P.termo('texto-base', 'o texto-base') + ', com destaques a votar';
      case 'turno1': return P.termo('turno', 'em primeiro turno');
      case 'turno2': return P.termo('turno', 'em segundo turno');
      case 'emendas_senado': return P.termo('casa-revisora', 'as mudanças feitas pelo Senado');
      case 'redacao': return P.termo('redacao-final', 'a redação final');
      case 'urgencia': return P.termo('regime-urgencia', 'a urgência');
      case 'pressupostos': return P.termo('pressupostos-mp', 'a relevância e a urgência da medida provisória');
      case 'intersticio': return P.termo('intersticio', 'a dispensa do interstício');
      case 'preferencia': return P.termo('preferencia', 'uma preferência');
      case 'recurso': return P.termo('recurso', 'um recurso');
      case 'requerimento': return P.termo('requerimento', 'um requerimento');
      case 'emenda': return P.termo('emenda', 'uma emenda');
      default: return 'uma decisão';
    }
  }
  // o que veio junto da decisão principal, com a concordância de cada termo
  const EXTRA = { turno1: ['primeiro turno', 'o'], turno2: ['segundo turno', 'o'], emendas_senado: ['mudanças do Senado', 'as'], redacao: ['redação final', 'a'],
    urgencia: ['urgência', 'a'], pressupostos: ['relevância e urgência da medida provisória', 'as'], intersticio: ['dispensa do interstício', 'a'], recurso: ['recurso', 'o'] };
  const placar = v => v.secreta ? 'votação secreta' : `${num(v.s)} a ${num(v.n)}${v.o ? ` (${pl(v.o, 'outro', 'outros')})` : ''}`;
  const placares = vs => (vs || []).map(v => lVot(v.id, placar(v))).join(', ');
  // resultado de uma decisão, para a lista completa e o CSV
  function resultado(e) {
    if (e.t === 'destaque') return e.r === 'mantido' ? 'texto mantido' : e.r === 'retirado' ? 'trecho suprimido' : (e.r || '');
    return { aprovado: 'aprovado', rejeitado: 'rejeitado', retirado: 'retirado de pauta', adiado: 'adiado', discussao: 'em discussão', nao_concluida: 'discussão não concluída', prejudicado: 'prejudicado' }[e.r] || '';
  }

  // uma linha por passagem da proposição por uma Casa: o que se decidiu de principal e o que veio junto
  function passagem(c, tipos) {
    const ev = c.ev;
    if (c.casa === 'camara') {
      const pr = ev[c.principal || 0];
      // a Câmara vota as emendas do Senado em blocos: com um aprovado e outro rejeitado, o que passou foi uma parte
      const partes = pr.t === 'emendas_senado' && new Set(ev.filter(e => e.t === pr.t).map(e => e.r)).size > 1;
      const frase = partes ? `aprovou parte ${objeto(pr.t).replace('as mudanças', 'das mudanças')}` : `${VERBO[pr.r] || 'votou'} ${objeto(pr.t)}`;
      const resto = ev.filter(e => e !== pr && !(partes && e.t === pr.t));
      const conta = (t, f) => resto.filter(e => e.t === t && (!f || f(e))).length;
      const extras = [];
      const nd = conta('destaque');
      if (nd) {
        const m = conta('destaque', e => e.r === 'mantido'), sp = conta('destaque', e => e.r === 'retirado');
        extras.push(`${num(nd)} ${P.termo('destaque', nd === 1 ? 'destaque' : 'destaques')}${m || sp ? ' (' + [m ? pl(m, 'manteve o texto', 'mantiveram o texto') : '', sp ? pl(sp, 'suprimiu trecho', 'suprimiram trechos') : ''].filter(Boolean).join(', ') + ')' : ''}`);
      }
      const ne = conta('emenda');
      if (ne) { const a = conta('emenda', e => e.r === 'aprovado'); extras.push(`${num(ne)} ${P.termo('emenda', ne === 1 ? 'emenda' : 'emendas')} (${pl(a, 'aprovada', 'aprovadas')})`); }
      Object.entries(EXTRA).forEach(([t, [rot, fim]]) => {
        const x = resto.filter(e => e.t === t);
        if (!x.length) return;
        const r = [...new Set(x.map(e => e.r))];
        extras.push(`${rot} ${r.length === 1 && (r[0] === 'aprovado' || r[0] === 'rejeitado') ? (r[0] === 'aprovado' ? 'aprovad' : 'rejeitad') + fim : 'votad' + fim}`);
      });
      const nr = conta('requerimento') + conta('preferencia') + conta('outro');
      if (nr) extras.push(pl(nr, 'requerimento de procedimento', 'requerimentos de procedimento'));
      const vs = ev.filter(e => e.v).flatMap(e => e.v);
      const pv = (pr.v || [])[0];
      return `<li class="sv__casa">${tagCasa('camara')} <span>${frase}${pv ? ` · placar ${lVot(pv.id, placar(pv))}` : ''}${extras.length ? ' · ' + extras.join(' · ') : ''}${vs.length > (pv ? 1 : 0) ? ` · ${pl(vs.length, 'votação nominal', 'votações nominais')} ao todo` : ''}</span></li>`;
    }
    // Senado e Congresso: o resultado como a Casa escreve, o destino e o placar
    const decisivo = [...ev].reverse().find(e => e.r === 'aprovado' || e.r === 'rejeitado') || ev[ev.length - 1];
    const dest = [...ev].reverse().find(e => e.dest);
    const txt = decisivo.x || resultado(decisivo) || 'Decisão sem texto na fonte';
    return `<li class="sv__casa">${tagCasa(c.casa)} <span>${esc(txt)}${dest && dest.dest !== txt ? ' ' + esc(dest.dest) : ''}${decisivo.v ? ` · placar ${placares(decisivo.v)}` : ''}${ev.length > 1 ? ` · ${pl(ev.length, 'decisão registrada', 'decisões registradas')}, todas abaixo` : ''}</span></li>`;
  }

  // todas as decisões, na ordem, com o texto oficial e o placar
  function todas(m, tipos, termos) {
    const linhas = m.casas.flatMap(c => c.ev.map(e => ({ c, e })));
    return `<details class="mais"><summary>${linhas.length === 1 ? 'A decisão e o texto oficial' : `As ${num(linhas.length)} decisões e o texto oficial`}</summary><ol class="sv__todas">${linhas.map(({ c, e }) => {
      const rot = e.t ? (termos[e.t] ? P.termo(termos[e.t], tipos[e.t]) : esc(tipos[e.t] || '')) : '';
      return `<li><span class="sv__quando">${ddmm(e.d)}${e.h ? ' ' + esc(e.h) : ''}</span> ${tagCasa(c.casa)} ${rot ? `<b>${rot}</b>` : ''}${resultado(e) ? ` · ${esc(resultado(e))}` : ''}${e.v ? ` · placar ${placares(e.v)}` : ''}${e.p ? ` · ${esc(e.p === 'Iniciadora' ? 'Casa iniciadora' : e.p === 'Revisora' ? 'Casa revisora' : e.p)}` : ''}
        ${e.x ? `<p class="sv__of">${esc(e.x)}</p>` : ''}${e.l && e.l.length ? `<ul class="sv__linhas">${e.l.map(l => `<li>${esc(l)}</li>`).join('')}</ul>` : ''}</li>`;
    }).join('')}</ol></details>`;
  }

  function materiaHtml(m, sem, ds, compacto) {
    const r = ds[m.k];
    const url = m.casas[0].casa === 'camara' ? (m.url_camara || m.url_senado) : (m.url_senado || m.url_camara);
    const titulo = m.na_base ? lProp(m.k) : url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(m.rot)}</a> <small>página oficial</small>` : esc(m.rot);
    const explica = r ? `<p class="item__txt sv__txt">${esc(r[0])}</p><p class="sv__selo">Resumo · ${esc(P.seloResumo(r[1], r[2], r[3]))}</p>`
      : m.ementa ? `<p class="item__txt sv__txt"><span class="sv__rot">Ementa oficial</span> ${esc(m.ementa)}</p>` : '';
    const ult = m.casas[m.casas.length - 1].ev.slice(-1)[0].d;
    const sit = m.sit && m.sit_data && m.sit_data >= ult
      ? `<p class="item__txt">Situação em ${ddmm(m.sit_data)}: ${P.situacaoHtml(m.sit_casa || 'camara', m.sit)}</p>` : '';
    const reg = m.reg ? `<p class="item__txt sv__nota">Na Câmara, estas votações foram registradas na ${esc(rotProp(m.reg))}; a descrição oficial do resultado cita a ${esc(m.rot)}.</p>` : '';
    const prim = m.casas[0].ev[0].d;
    return `<li class="item sv" id="m-${esc(m.k)}"><span class="item__quando">${ddmm(prim)}<br><small>${esc(P.diaSemana(prim).replace('-feira', ''))}</small></span>
      <div class="item__o"><div class="item__tit">${titulo}${m.exec ? ' <span class="tag tag--exec">Executivo</span>' : ''}</div>
      ${compacto ? '' : explica}<ul class="sv__casas">${m.casas.map(c => passagem(c, sem.tipos)).join('')}</ul>${reg}${sit}${compacto ? '' : todas(m, sem.tipos, sem.termos)}</div><span></span></li>`;
  }

  async function iniciar() {
    const el = document.getElementById('semana');
    let idx, ds;
    try { [idx, , ds] = await Promise.all([json('semanas.json'), P.glossario(), P.resumos()]); } catch (e) { P.falha(el, e, 'as decisões do Plenário'); return; }
    const lista = idx.semanas.slice().reverse();   // da mais nova para a mais antiga
    if (!lista.length) { el.innerHTML = '<p class="vazio">Ainda não há decisões do Plenário registradas.</p>'; return; }
    const tem = s => lista.some(x => x.s === s);
    const pedida = P.param('semana');
    const sem0 = pedida && tem(pedida) ? pedida : tem(idx.atual) ? idx.atual : lista[0].s;
    const rec = (idx.recesso || []).find(([a, b]) => idx.hoje >= a && idx.hoje <= b);
    // semana sem decisão: recesso (Constituição, art. 57) ou semana que ainda não teve sessão de votação
    const aviso = !pedida && sem0 !== idx.atual
      ? `<p class="aviso-sv">${rec ? `O Congresso está em ${P.termo('recesso', 'recesso')} de ${data(rec[0])} a ${data(rec[1])}, e o Plenário só se reúne com ${P.termo('convocacao-extraordinaria', 'convocação extraordinária')}.` : `Nesta semana (${intervalo(idx.atual)}) os Plenários ainda não decidiram nada.`} Abaixo, a última semana com decisões.</p>` : '';
    el.innerHTML = `${aviso}<form class="filtros" id="f" onsubmit="return false">
      <label class="campo"><span>Semana</span><select class="sel" name="semana">${lista.map(x => `<option value="${x.s}">${curto(x.s)}${x.s === idx.atual ? ' (esta)' : ''}</option>`).join('')}</select></label>
      <label class="campo"><span>Casa</span><select class="sel" name="casa"><option value="">Todas</option><option value="camara">Câmara</option><option value="senado">Senado</option><option value="congresso">Congresso</option></select></label>
      <label class="chk"><input type="checkbox" name="exec"> Só do Executivo</label></form>
      <div id="sv"></div>`;
    const f = document.getElementById('f');
    f.semana.value = sem0;
    f.casa.value = P.param('casa', '');
    f.exec.checked = P.param('exec') === '1';
    const cache = {};
    async function desenhar() {
      const s = f.semana.value, casa = f.casa.value, exec = f.exec.checked;
      P.params({ semana: s === sem0 && !pedida ? '' : s, casa, exec });
      const alvo = document.getElementById('sv');
      let sem;
      try { sem = cache[s] || (cache[s] = await json(`semana/${s}.json`)); } catch (e) { P.falha(alvo, e, 'as decisões desta semana'); return; }
      if (f.semana.value !== s) return;   // trocou de semana enquanto carregava
      const mats = sem.materias.map(m => casa ? Object.assign({}, m, { casas: m.casas.filter(c => c.casa === casa) }) : m)
        .filter(m => m.casas.length && (!exec || m.exec));
      const grupo = g => mats.filter(m => m.grupo === g);
      const dec = grupo('decidida'), passo = grupo('passo'), outra = grupo('outra');
      const nominais = mats.reduce((a, m) => a + m.casas.reduce((b, c) => b + c.ev.reduce((x, e) => x + (e.v ? e.v.length : 0), 0), 0), 0);
      const nav = `<div class="sv-nav">${sem.anterior ? `<a class="bt bt--leve" href="?semana=${sem.anterior}" data-sem="${sem.anterior}">← Semana anterior</a>` : ''}${sem.seguinte ? `<a class="bt bt--leve" href="?semana=${sem.seguinte}" data-sem="${sem.seguinte}">Semana seguinte →</a>` : ''}<button class="bt bt--leve" type="button" id="csv"${mats.length ? '' : ' hidden'}>Baixar CSV</button></div>`;
      const dias = sem.dias.map(d => `${P.diaSemana(d).replace('-feira', '')} ${ddmm(d)}`).join(', ');
      alvo.innerHTML = `<section class="bloco"><div class="cifras cifras--faixa">
          <div class="cifra"><span class="cifra__n">${num(dec.length)}</span><span class="cifra__r">${dec.length === 1 ? 'proposição decidida' : 'proposições decididas'} (aprovadas ou rejeitadas)</span></div>
          <div class="cifra"><span class="cifra__n">${num(passo.length)}</span><span class="cifra__r">com passo de tramitação (urgência, adiamento, requerimento)</span></div>
          <div class="cifra"><span class="cifra__n">${num(nominais)}</span><span class="cifra__r">${P.termo('votacao-nominal', nominais === 1 ? 'votação nominal' : 'votações nominais')}; as demais foram ${P.termo('votacao-simbolica', 'simbólicas')}</span></div></div>
        <p class="nota">${intervalo(sem.semana)}${dias ? ` · Plenário com decisões em ${esc(dias)}` : ''}</p>${nav}</section>
        ${mats.length ? '' : '<section class="bloco"><p class="vazio">Nenhuma decisão do Plenário nesta semana com esses filtros.</p></section>'}
        ${dec.length ? `<section class="bloco"><div class="bloco__top"><h2>Decididas no Plenário</h2><span class="contagem">${pl(dec.length, 'proposição', 'proposições')}</span></div><ul class="itens">${dec.map(m => materiaHtml(m, sem, ds)).join('')}</ul></section>` : ''}
        ${passo.length ? `<section class="bloco"><div class="bloco__top"><h2>Passos de tramitação</h2><span class="contagem">${pl(passo.length, 'proposição', 'proposições')}</span></div><p class="bloco__sub">Urgência aprovada, matéria adiada ou retirada de pauta, requerimentos: o texto ainda não foi decidido.</p><ul class="itens">${passo.map(m => materiaHtml(m, sem, ds)).join('')}</ul></section>` : ''}
        ${outra.length ? `<section class="bloco"><details class="mais mais--bloco"><summary>Outras matérias: ${pl(outra.length, 'decisão interna', 'decisões internas')} das Casas (resoluções, como empréstimos autorizados pelo Senado, e mensagens)</summary><ul class="itens itens--dentro">${outra.map(m => materiaHtml(m, sem, ds, true)).join('')}</ul></details></section>` : ''}
        ${P.fonte(sem.fonte, 'resultado oficial de cada sessão; resumos escritos antes a partir do texto oficial, como explica a página <a href="/sobre#resumos">Sobre</a>')}`;
      alvo.querySelectorAll('[data-sem]').forEach(a => a.addEventListener('click', ev => { ev.preventDefault(); f.semana.value = a.dataset.sem; desenhar(); window.scrollTo(0, 0); }));
      const bt = document.getElementById('csv');
      if (bt) bt.onclick = () => P.baixarCsv(`o_que_se_votou_${s}`, [
        { rot: 'Data', id: 'd' }, { rot: 'Hora', id: 'h' }, { rot: 'Casa', v: l => NOME[l.casa] }, { rot: 'Proposição', v: l => l.rot },
        { rot: 'Decisão', v: l => l.t ? sem.tipos[l.t] : '' }, { rot: 'Resultado', v: l => resultado(l) }, { rot: 'Texto oficial', v: l => l.x || '' },
        { rot: 'Sim', v: l => l.v ? l.v.map(v => v.s).join(' | ') : '' }, { rot: 'Não', v: l => l.v ? l.v.map(v => v.n).join(' | ') : '' },
        { rot: 'Votação nominal', v: l => l.v ? l.v.map(v => v.id).join(' | ') : '' }, { rot: 'Destino', v: l => l.dest || '' }],
        mats.flatMap(m => m.casas.flatMap(c => c.ev.map(e => Object.assign({ casa: c.casa, rot: m.rot }, e)))));
    }
    f.addEventListener('change', desenhar);
    desenhar();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
