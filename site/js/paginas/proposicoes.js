/* Proposições do Executivo: em que fase está cada uma, como terminaram as demais, por ano de apresentação e por tipo, e a lista
   inteira. Os números, as colunas e as barras do alto filtram a lista; os filtros ficam na URL. */
(function () {
  'use strict';
  const { esc, json, num, data, lParl, lProp, fonte } = P;
  const { fx, q, toque, leg2, trilho } = Q;
  const PADRAO = { tipo: '', fase: '', tema: '', ano: '', orgao: '', q: '', ordem: '' };
  // fase → [nome nos números do alto e no filtro, o que quer dizer]
  const FASE = {
    'Câmara': ['Câmara'], 'Senado': ['Senado'], 'Congresso': ['Congresso', 'projeto do orçamento, votado em sessão conjunta'],
    'Em tramitação': ['MP em tramitação', 'em vigor, à espera de votação'], 'Sanção': ['Sanção', 'aprovada, à espera do Presidente'],
    'Norma jurídica': ['Norma jurídica', 'projeto aprovado, já em lei'], 'Convertida em lei': ['Convertida em lei', 'medida provisória aprovada'],
    'Perdeu a eficácia': ['Perdeu a eficácia', 'medida provisória não aprovada no prazo'], 'Revogada': ['Revogada', 'medida provisória cancelada pelo Executivo'],
    'Rejeitada': ['Rejeitada'], 'Retirada': ['Retirada', 'a pedido do Executivo'], 'Arquivada': ['Arquivada'],
    'Encerrada': ['Encerrada de outra forma', 'prejudicada, devolvida ou sem desfecho na fonte'], '—': ['Sem situação na fonte'],
  };
  // os dois grupos somam o total: toda fase está em um deles (a que a regra criar depois entra em "com desfecho")
  const ANDAMENTO = ['Câmara', 'Senado', 'Congresso', 'Em tramitação', 'Sanção'], ORDEM = Object.keys(FASE);
  const GRUPOS = [{ id: 'andamento', rot: 'em andamento', tem: x => ANDAMENTO.includes(x) }, { id: 'desfecho', rot: 'com desfecho', tem: x => !ANDAMENTO.includes(x) }];
  const rotFase = x => (FASE[x] || [x])[0], ordemFase = x => (ORDEM.indexOf(x) + 1) || 99;
  const LEI = ['Norma jurídica', 'Convertida em lei'], virou = l => l.filter(x => LEI.includes(x.fase)).length;
  const TIPOS = { MPV: 'Medidas provisórias', PLN: 'Projetos do orçamento (PLN)', PL: 'Projetos de lei', PLP: 'Projetos de lei complementar', PEC: 'Propostas de emenda à Constituição' };
  const pl = (n, um, varios) => `${num(n)} ${n === 1 ? um : varios}`;
  const grupoDe = id => GRUPOS.find(g => g.id === id);

  // a segunda linha da fase: a lei gerada, o prazo que corre ou a situação que a Casa informa
  function detalhe(x) {
    if (x.norma) return esc(x.norma) + (/veto parcial/i.test(x.sit || '') ? ', com veto parcial' : '');
    if (x.sancao) return `prazo até ${data(x.sancao)}`;
    if (!ANDAMENTO.includes(x.fase) && x.fase !== 'Encerrada') return '';   // o nome da fase já diz tudo
    return [x.sit && esc(P.frase(x.sit)), x.prazo && `vence em ${data(x.prazo)}`].filter(Boolean).join(', ');
  }

  async function iniciar() {
    const el = document.getElementById('carteira');
    let d;
    try { d = await json('proposicoes.json'); } catch (e) { P.falha(el, e, 'as proposições do Executivo'); return; }
    const l0 = d.proposicoes, nomes = d.orgaos || {}, txtOrgao = sg => P.orgaoTxt(sg, nomes), nomeTema = Object.fromEntries(d.temas);
    const unicos = f => [...new Set(l0.map(f).filter(Boolean))];
    const tipos = unicos(x => x.tipo).sort(), anos = unicos(x => String(x.ano)).sort(), fases = unicos(x => x.fase).sort((a, b) => ordemFase(a) - ordemFase(b));
    const orgaos = unicos(x => x.orgao).sort((a, b) => txtOrgao(a).localeCompare(txtOrgao(b), 'pt-BR'));
    const op = (v, rot) => `<option value="${esc(v)}">${esc(rot == null ? v : rot)}</option>`;
    el.innerHTML = `<form class="filtros" id="f">
        <label class="campo"><span>Tipo</span><select class="sel" name="tipo"><option value="">Todos</option>${tipos.map(t => op(t)).join('')}</select></label>
        <label class="campo"><span>Fase</span><select class="sel" name="fase"><option value="">Todas</option>${GRUPOS.map(g => `<optgroup label="${P.maiuscula(g.rot)}">${op(g.id, 'Todas ' + g.rot)}${fases.filter(g.tem).map(t => op(t, rotFase(t))).join('')}</optgroup>`).join('')}</select></label>
        <label class="campo"><span>Tema</span><select class="sel" name="tema">${Q.opTemas(d.temas, l0.some(x => !x.tm))}</select></label>
        <label class="campo"><span>Ano</span><select class="sel" name="ano"><option value="">Todos</option>${anos.slice().reverse().map(t => op(t)).join('')}</select></label>
        <label class="campo"><span>Órgão na Câmara</span><select class="sel" name="orgao"><option value="">Todos</option>${orgaos.map(t => op(t, txtOrgao(t))).join('')}</select></label>
        <label class="campo campo--larga sempre" style="flex:1 1 220px"><span>Texto</span><input class="inp" name="q" type="search" placeholder="Número, assunto ou palavra da ementa"></label>
        <input type="hidden" name="ordem"><button class="lnk" type="button" id="limpa">Limpar filtros</button>
      </form>
      <div class="fch"><div id="cif"></div>${fx(q('i', 'Uma a uma', '', '<p class="sub" id="qual"></p><div id="t"></div>'))}</div>
      ${fonte(d.fonte, 'autoria do Poder Executivo segundo cada Casa')}
      <p class="nota">A fase diz onde a proposição está agora, pela situação que cada Casa informa. <a href="/sobre#fase">Como a fase é definida</a></p>`;
    const form = document.getElementById('f'), cif = document.getElementById('cif');
    Object.keys(PADRAO).forEach(k => { form.elements[k].value = P.param(k, PADRAO[k]); });
    const conta = P.filtros(form);
    let tab;

    const desenha = () => {
      const f = Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()]));
      const ch = P.chaveDeTexto(f.q), txt = P.semAcento(f.q);
      // cada gráfico conta o recorte dos outros filtros e marca o seu: tocar de novo tira o filtro
      const passa = {
        tipo: x => !f.tipo || x.tipo === f.tipo, ano: x => !f.ano || String(x.ano) === f.ano, orgao: x => !f.orgao || x.orgao === f.orgao, tema: x => Q.noTema(x, f.tema),
        q: x => !f.q || (ch ? x.chave === ch : P.semAcento(`${x.apelido || ''} ${x.ementa} ${P.rotProp(x.chave)} ${x.norma || ''}`).includes(txt)),
        fase: x => !f.fase || (grupoDe(f.fase) ? grupoDe(f.fase).tem(x.fase) : x.fase === f.fase),
      };
      const sem = k => l0.filter(x => Object.entries(passa).every(([n, ok]) => n === k || ok(x)));
      const semFase = sem('fase'), l = semFase.filter(passa.fase), porTipo = sem('tipo'), porAno = sem('ano');
      const conta1 = semFase.reduce((a, x) => { a[x.fase] = (a[x.fase] || 0) + 1; return a; }, {});
      const bt = (campo, v, corpo, cls) => `<button type="button" class="${cls}" data-${campo}="${esc(v)}" aria-pressed="${f[campo] === v}">${corpo}</button>`;
      const quadro = g => {
        const fs = Object.keys(conta1).filter(g.tem).sort((a, b) => ordemFase(a) - ordemFase(b)), n = fs.reduce((t, x) => t + conta1[x], 0), mx = Math.max(1, ...fs.map(x => conta1[x]));
        return `<div class="q" data-grupo="${g.id}"><h2>${bt('fase', g.id, `<b>${num(n)}</b> ${g.rot}`, 'pp-tit')}</h2>
          ${n ? `<ol class="bh">${fs.map(x => `<li>${bt('fase', x, `<span>${esc(rotFase(x))}${(FASE[x] || [])[1] ? ` <small>${FASE[x][1]}</small>` : ''}</span><b>${num(conta1[x])}</b>${trilho(conta1[x], mx)}`, 'pp')}</li>`).join('')}</ol>` : '<p class="vazio">Nenhuma com estes filtros.</p>'}</div>`;
      };
      const leis = virou(semFase), and = semFase.filter(x => ANDAMENTO.includes(x.fase)).length, filtrado = f.tipo || f.ano || f.orgao || f.tema || f.q;
      Q.achados(form, 't', l, filtrado || f.fase, x => ['', lProp(x.chave), esc([x.apelido, rotFase(x.fase)].filter(Boolean).join('. '))], `Ir para a lista de ${pl(l.length, 'proposição', 'proposições')}`);
      const mxT = Math.max(1, ...tipos.map(t => porTipo.filter(x => x.tipo === t).length));
      document.getElementById('t').closest('.fx').hidden = !semFase.length;
      cif.innerHTML = !semFase.length ? Q.nada('Nenhuma proposição do Executivo com estes filtros.') : `<p class="frase" id="total"><b>${num(semFase.length)}</b> ${semFase.length === 1 ? 'proposição' : 'proposições'} do Executivo${filtrado ? ' com estes filtros' : ''}: ${num(and)} em andamento e ${num(semFase.length - and)} com desfecho, ${leis === 1 ? 'das quais 1 virou lei' : `das quais ${num(leis)} viraram lei`}.</p>
        ${fx(...GRUPOS.map(quadro))}
        ${Q.rec('corte', fx(q('', 'Por ano de apresentação', '', toque(anos.map(a => { const v = porAno.filter(x => String(x.ano) === a), k = virou(v); return { a: `type="button" data-ano="${a}" aria-pressed="${f.ano === a}"`, t: v.length, p: k, rot: a, sub: pl(k, 'lei', 'leis'), dica: `${a}: ${pl(v.length, 'apresentada', 'apresentadas')}, ${pl(k, 'virou lei', 'viraram lei')}` }; }), 'Proposições por ano de apresentação', 'button') + leg2([['l', 'Apresentadas'], ['', 'Viraram lei']])),
          q('', 'Por tipo', '', `<ol class="bh">${tipos.map(t => [t, porTipo.filter(x => x.tipo === t)]).sort((a, b) => b[1].length - a[1].length).map(([t, v]) => `<li>${bt('tipo', t, `<span>${esc(TIPOS[t] || t)}</span><span><b>${num(v.length)}</b> <small>${pl(virou(v), 'lei', 'leis')}</small></span>${trilho(v.length, mxT, virou(v))}`, 'pp')}</li>`).join('')}</ol>`)))}`;
      P.recolhe(cif);
      document.getElementById('qual').innerHTML = f.fase ? `Só ${grupoDe(f.fase) ? 'as que estão ' + grupoDe(f.fase).rot : `a fase “${esc(rotFase(f.fase))}”`}. <button type="button" class="lnk" data-fase="${esc(f.fase)}" aria-pressed="true">Ver todas as fases</button>` : 'Da mudança mais recente para a mais antiga.';
      const relator = x => x.relator ? lParl(x.relator, x.relator_nome) : esc(Q.comPart(x.relator_texto));
      const colunas = [
        { id: 'chave', rot: 'Proposição', cls: 'nw', v: x => `${x.tipo} ${String(x.ano)} ${String(P.rotProp(x.chave).split(' ')[1]).padStart(9, '0')}`, html: x => lProp(x.chave) },
        { id: 'ementa', rot: 'Do que trata', cls: 'larga', v: x => x.apelido || x.ementa, html: x => x.apelido ? `<b>${esc(x.apelido)}</b><br><small>${esc(x.ementa)}</small>` : esc(x.ementa) },
        { id: 'fase', rot: 'Fase', v: x => ordemFase(x.fase), html: x => `<b>${esc(rotFase(x.fase))}</b>${detalhe(x) ? `<br><small>${detalhe(x)}</small>` : ''}` },
        { id: 'relator', rot: 'Relator na Câmara', v: x => x.relator_nome || Q.comPart(x.relator_texto) || null, html: x => `${relator(x) || '—'}${relator(x) && x.fase === 'Câmara' && !P.relataAgora(x.sit) ? ' <small>(o último)</small>' : ''}${x.orgao && ANDAMENTO.includes(x.fase) ? `<br><small>${P.orgaoCurto(x.orgao, nomes)}</small>` : ''}` },
        { id: 'ult', rot: 'Última mudança', cls: 'nw', ordem: 'desc', v: x => x.ult || null, html: x => data(x.ult) },
        { id: 'apres', rot: 'Apresentação', cls: 'nw', ordem: 'desc', v: x => x.apres || null, html: x => data(x.apres) },
      ];
      const csvColunas = [{ id: 'chave', rot: 'Proposição', v: x => P.rotProp(x.chave) }, { id: 'apelido', rot: 'Assunto' }, { id: 'ementa', rot: 'Ementa' }, { id: 'tm', rot: 'Temas', v: x => (x.tm || []).map(t => nomeTema[t]).join('; ') || null }, { id: 'fase', rot: 'Fase', v: x => rotFase(x.fase) },
        { id: 'sit', rot: 'Situação', v: x => x.sit ? P.frase(x.sit) : null }, { id: 'norma', rot: 'Lei gerada' }, { id: 'orgao', rot: 'Órgão na Câmara', v: x => x.orgao ? txtOrgao(x.orgao) : null }, { id: 'relator', rot: 'Último relator na Câmara', v: x => x.relator_nome || Q.comPart(x.relator_texto) || null },
        { id: 'prazo', rot: 'Prazo da MP' }, { id: 'sancao', rot: 'Prazo de sanção' }, { id: 'ult', rot: 'Última mudança' }, { id: 'apres', rot: 'Apresentação' }, { id: 'nvot', rot: 'Votações nominais' }, { id: 'ult_tram', rot: 'Último andamento na Câmara' }];
      const celular = x => `<div class="blk__l1"><span>${lProp(x.chave)}</span><b class="blk__dest">${esc(rotFase(x.fase))}</b></div>
        ${x.apelido ? `<div class="blk__tit">${esc(x.apelido)}</div>` : `<div class="blk__txt">${esc(x.ementa)}</div>`}
        ${P.pares([['', detalhe(x)], [x.fase === 'Câmara' && P.relataAgora(x.sit) ? 'Relator' : 'Último relator', relator(x)], ['Mudou em', x.ult && data(x.ult)]])}`;
      if (tab) tab.redesenhar(l);
      else tab = P.tabela('#t', { linhas: l, colunas, csvColunas, celular, contagem: n => pl(n, 'proposição', 'proposições'), nomeCsv: 'proposicoes_executivo', ordenar: f.ordem || 'ult', dir: 'desc', limite: 30, passo: 100, noCelular: [15, 50] });
    };

    form.oninput = form.onchange = () => { P.params(Object.fromEntries(Object.keys(PADRAO).map(k => [k, form.elements[k].value.trim()]))); conta(); desenha(); };
    form.onsubmit = ev => ev.preventDefault();
    el.addEventListener('click', ev => {
      const b = ev.target.closest('[data-fase],[data-ano],[data-tipo]');
      if (!b) return;
      const campo = ['fase', 'ano', 'tipo'].find(k => k in b.dataset), v = b.dataset[campo], doAlto = cif.contains(b);
      form.elements[campo].value = b.getAttribute('aria-pressed') === 'true' ? '' : v;
      form.onchange();
      const novo = cif.querySelector(`[data-${campo}="${CSS.escape(v)}"]`);
      if (!doAlto) return;
      if (novo) novo.focus({ preventScroll: true });   // os números são redesenhados: o foco volta ao mesmo botão
      const t = document.getElementById('t');
      if (t.getBoundingClientRect().top > window.innerHeight - 160) t.closest('.q').scrollIntoView({ block: 'start' });   // a lista começa abaixo dos gráficos
    });
    document.getElementById('limpa').onclick = () => { Object.keys(PADRAO).forEach(k => form.elements[k].value = ''); form.onchange(); };
    desenha();
  }
  document.addEventListener('DOMContentLoaded', iniciar);
})();
