/* Conferência no navegador: todas as rotas, sem erro no console e sem rolagem horizontal
   em 390, 768, 1280 e 1920 pixels. Nenhuma tabela pode ficar mais larga que a sua caixa: a que não cabe
   tem de virar lista (painel.js), em vez de esconder colunas à direita. Opcionalmente grava capturas de tela.
   Depois das rotas, confere as interações: voltar do detalhe reabre a lista no mesmo ponto e com as mesmas
   linhas; Hoje abre com o resumo do dia, em ordem de urgência, com bloco vazio em uma linha e sem prazo resolvido
   nem evento cancelado nos alertas; a Pauta recolhe cancelados e adiados; e o atalho "Pular para o conteúdo"
   aparece ao receber o foco do teclado.

   Uso: node testes/navegador.js [endereço-base] [--capturas pasta] [--rotas /,/busca?q=lula] [--falha-esperada regex]
        [--so-interacoes] (pula as rotas e repete só as interações)
   Exemplo: node testes/navegador.js http://localhost:8000 --capturas /tmp/capturas
   Com --falha-esperada (depois de uma queda simulada de fonte), cada rota tem de mostrar ao menos um aviso de falha
   visível, e todos os avisos visíveis têm de casar com a expressão. Sem a opção, qualquer aviso de falha é problema.
   Para uma prévia protegida da Vercel, passe o cabeçalho de acesso em PAINEL_BYPASS, ou um link de compartilhamento
   da prévia em PAINEL_COMPARTILHAR (ele grava o cookie de acesso antes das rotas). Nunca no código. */
const { chromium } = require('playwright');

const LARGURAS = [390, 768, 1280, 1920];
const ROTAS_PADRAO = [
  '/', '/busca?q=lira', '/busca?q=PL%201087%2F2025', '/congresso/bancadas', '/congresso/bancadas?casa=senado&aba=comissoes',
  '/congresso/votacoes', '/congresso/proposicoes', '/congresso/pauta', '/congresso/prazos',
  '/parlamentar?id=camara-160541', '/parlamentar?id=senado-5672', '/partido?sigla=PT', '/proposicao?id=MPV-1381-2026',
  '/coalizoes', '/comissoes', '/dados', '/sobre', '/login',
];

(async () => {
  const args = process.argv.slice(2);
  const base = (args.find(a => /^https?:/.test(a)) || 'http://localhost:8000').replace(/\/$/, '');
  const iCap = args.indexOf('--capturas');
  const capturas = iCap >= 0 ? args[iCap + 1] : null;
  const iRot = args.indexOf('--rotas');
  const rotas = iRot >= 0 ? args[iRot + 1].split(',') : ROTAS_PADRAO;
  const larguras = args.includes('--so-interacoes') ? [] : args.includes('--so-celular') ? [390] : LARGURAS;
  const iFal = args.indexOf('--falha-esperada');
  const falhaEsperada = iFal >= 0 ? new RegExp(args[iFal + 1]) : null;
  const extra = process.env.PAINEL_BYPASS ? { 'x-vercel-protection-bypass': process.env.PAINEL_BYPASS } : {};
  const nav = await chromium.launch();
  let problemas = 0;
  for (const w of larguras) {
    const ctx = await nav.newContext({ viewport: { width: w, height: 900 }, deviceScaleFactor: 1, extraHTTPHeaders: extra });
    if (process.env.PAINEL_COMPARTILHAR) {
      const p0 = await ctx.newPage();
      await p0.goto(process.env.PAINEL_COMPARTILHAR, { waitUntil: 'networkidle', timeout: 60000 }).catch(() => {});
      await p0.close();
    }
    for (const r of rotas) {
      const pg = await ctx.newPage();
      const erros = [];
      pg.on('console', m => { if (m.type() === 'error') erros.push(m.text()); });
      pg.on('pageerror', e => erros.push(String(e)));
      pg.on('response', resp => { if (resp.status() >= 400 && !resp.url().includes('/api/auth/me')) erros.push(`${resp.status()} ${resp.url()}`); });
      try {
        await pg.goto(base + r, { waitUntil: 'networkidle', timeout: 60000 });
        await pg.waitForTimeout(400);
      } catch (e) { erros.push('carregamento: ' + e.message); }
      const med = await pg.evaluate(() => {
        const larg = document.documentElement.clientWidth;
        const sobra = document.documentElement.scrollWidth - larg;
        // elementos que passam da borda direita (fora de caixas com rolagem própria, onde o conteúdo fica alcançável)
        const fora = [];
        const emCaixaRolavel = el => { for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) { const o = getComputedStyle(a).overflowX; if (o === 'auto' || o === 'scroll') return true; } return false; };
        document.querySelectorAll('body *').forEach(el => {
          const r = el.getBoundingClientRect();
          if (r.width && r.right > larg + 1 && getComputedStyle(el).position !== 'fixed' && !emCaixaRolavel(el)) fora.push(el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : ''));
        });
        // tabela mais larga que a caixa: coluna escondida à direita (ou por cima da coluna vizinha)
        const tabelas = [...document.querySelectorAll('.tab-rol')].filter(c => c.offsetParent !== null).map(c => {
          const t = c.querySelector('table');
          const passa = t ? Math.round(t.getBoundingClientRect().width - c.getBoundingClientRect().width) : 0;
          const dono = c.closest('[id]');
          return passa > 1 || c.scrollWidth - c.clientWidth > 1 ? `#${dono ? dono.id : '?'} passa ${Math.max(passa, c.scrollWidth - c.clientWidth)} px` : null;
        }).filter(Boolean);
        const carregando = [...document.querySelectorAll('.carregando')].filter(e => e.offsetParent !== null).length;
        const falhas = [...document.querySelectorAll('.erro')].filter(e => e.offsetParent !== null && !e.closest('[data-falha-esperada]')).map(e => e.textContent.slice(0, 120));
        return { sobra, fora: fora.slice(0, 5), tabelas, carregando, falhas, titulo: document.title };
      });
      const falhasOk = falhaEsperada
        ? med.falhas.length > 0 && med.falhas.every(f => falhaEsperada.test(f))  // a queda simulada tem de aparecer, e só ela
        : !med.falhas.length;
      const ok = !erros.length && med.sobra <= 0 && !med.fora.length && !med.tabelas.length && !med.carregando && falhasOk;
      if (!ok) problemas++;
      const falta = falhaEsperada && !med.falhas.length ? ' (a falha esperada não apareceu)' : '';
      console.log(`${ok ? 'ok ' : 'ERRO'} ${String(w).padStart(4)} ${r}${ok ? (falhaEsperada ? '  aviso de falha visível: ' + med.falhas[0].slice(0, 80) : '') : '  ' + JSON.stringify({ erros: erros.slice(0, 3), sobra: med.sobra, fora: med.fora, tabelas: med.tabelas, carregando: med.carregando, falhas: med.falhas }) + falta}`);
      if (capturas) {
        const nome = (r.replace(/[^a-z0-9]+/gi, '_').replace(/^_|_$/g, '') || 'hoje') + `_${w}.png`;
        await pg.screenshot({ path: `${capturas}/${nome}`, fullPage: true });
      }
      await pg.close();
    }
    await ctx.close();
  }
  // ---------- interações (só na conferência completa) ----------
  if (iRot < 0 && !falhaEsperada) {
    const confere = (ok, nome, det) => { if (!ok) problemas++; console.log(`${ok ? 'ok ' : 'ERRO'} ${nome}${ok ? '' : '  ' + JSON.stringify(det)}`); };
    for (const w of [390, 1280]) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra });
      const pg = await ctx.newPage();
      try {
        // voltar do detalhe: abre mais linhas, entra numa votação e volta
        await pg.goto(base + '/congresso/votacoes', { waitUntil: 'networkidle', timeout: 60000 });
        await pg.click('#tVot [data-mais]');
        const item = await pg.evaluate(() => (document.querySelector('#tVot .blocos') ? '#tVot .blk' : '#tVot tbody tr'));
        const antes = await pg.locator(item).count();
        const alvo = pg.locator(item).nth(80).locator('a').first();
        await alvo.scrollIntoViewIfNeeded();
        const y = await pg.evaluate(() => Math.round(scrollY));
        await alvo.click(); await pg.waitForLoadState('networkidle');
        await pg.goBack(); await pg.waitForLoadState('networkidle'); await pg.waitForTimeout(1500);
        const d1 = await pg.evaluate(i => ({ y: Math.round(scrollY), itens: document.querySelectorAll(i).length }), item);
        confere(antes >= 150 && d1.itens === antes && Math.abs(d1.y - y) <= 40, `${String(w).padStart(4)} voltar do detalhe mantém as linhas abertas e o ponto da página`, { antes, y, depois: d1 });
        // o mesmo pelo link "← Votações" da página da votação
        await pg.locator(item).nth(80).locator('a').first().click(); await pg.waitForLoadState('networkidle');
        await pg.click('.sobretit a'); await pg.waitForLoadState('networkidle'); await pg.waitForTimeout(1500);
        const d2 = await pg.evaluate(i => ({ y: Math.round(scrollY), itens: document.querySelectorAll(i).length }), item);
        confere(d2.itens === antes && Math.abs(d2.y - y) <= 40, `${String(w).padStart(4)} o link "← Votações" volta ao mesmo ponto`, { antes, y, depois: d2 });
      } catch (e) { confere(false, `${String(w).padStart(4)} voltar do detalhe`, { erro: e.message.slice(0, 200) }); }
      await ctx.close();
    }
    // Hoje e Pauta: resumo do dia, ordem por urgência, bloco vazio em uma linha, cancelados e prazos resolvidos fora do alerta
    for (const w of [390, 1280]) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra });
      const pg = await ctx.newPage();
      const L = String(w).padStart(4);
      try {
        await pg.goto(base + '/', { waitUntil: 'networkidle', timeout: 60000 });
        await pg.waitForTimeout(400);
        const h = await pg.evaluate(async () => {
          const d = await (await fetch('/recortes/hoje.json')).json();
          const larg = document.documentElement.clientWidth;
          const visivel = e => { const r = e.getBoundingClientRect(); return r.width > 40 && r.height > 10 && r.left >= 0 && r.right <= larg + 1; };
          const frases = [...document.querySelectorAll('#hojeResumo .resumo__l')];
          const topo = id => { const e = document.getElementById(id); return e ? Math.round(e.getBoundingClientRect().top + scrollY) : -1; };
          const naLista = new Set([...document.querySelectorAll('#hojePrazos .itens a[href^="/proposicao"]')].map(a => new URLSearchParams(a.search).get('id')));
          const msg = document.querySelector('#hojePauta .msg');
          return {
            frases: frases.length, visiveis: frases.filter(visivel).length,
            letra: frases.length ? parseFloat(getComputedStyle(frases[0].querySelector('.resumo__txt')).fontSize) : 0,
            alvosSemBloco: [...document.querySelectorAll('#hojeResumo a.resumo__rot')].map(a => a.getAttribute('href')).filter(x => !document.querySelector(x)),
            ordem: ['hojeResumo', 'vence', 'novo', 'pauta', 'lista', 'semana'].map(topo),
            vazios: ['vence', 'novo', 'pauta', 'semana'].map(id => document.querySelectorAll(`#${id} .vazio`).length),
            abertosForaDaLista: (d.prazos_7 || []).filter(p => p.chave && !naLista.has(p.chave)).map(p => p.chave),
            resolvidosNaLista: (d.prazos_resolvidos_7 || []).filter(p => naLista.has(p.chave)).map(p => p.chave),
            resolvidos: (d.prazos_resolvidos_7 || []).length, notaResolvidos: /saiu do alerta|saíram do alerta/.test((document.querySelector('#hojePrazos .nota') || {}).textContent || ''),
            fora: (d.fora_hoje || []).length, avisoFora: !!msg && visivel(msg) && /Cancelados ou adiados hoje/.test(msg.textContent),
            naPauta: document.querySelectorAll('#hojePauta .itens > .item').length, mantidos: (d.pauta_hoje || []).length,
            canceladoNaPauta: [...document.querySelectorAll('#hojePauta .itens .item__lado, #hojeSemana .itens .item__lado')].filter(e => /cancelad|adiad|não realizada/i.test(e.textContent)).length,
          };
        });
        confere(h.frases >= 1 && h.frases <= 5 && h.visiveis === h.frases && h.letra >= 16 && !h.alvosSemBloco.length, `${L} Hoje abre com o resumo do dia: de 1 a 5 frases visíveis, cada uma com o bloco a que leva`, h);
        confere(h.ordem.every((y, i) => y >= 0 && (i === 0 || y > h.ordem[i - 1])), `${L} Hoje em ordem de urgência: resumo, prazos, novo, pauta de hoje, sua lista, semana`, h.ordem);
        confere(h.vazios.every(n => n <= 1), `${L} bloco sem conteúdo ocupa uma linha só`, h.vazios);
        confere(!h.abertosForaDaLista.length && !h.resolvidosNaLista.length && (!h.resolvidos || h.notaResolvidos), `${L} prazo em aberto na lista de alerta; prazo já resolvido fora dela e citado na nota`, h);
        confere((h.fora ? h.avisoFora : true) && h.naPauta <= h.mantidos && !h.canceladoNaPauta, `${L} cancelamento e adiamento ditos por extenso, fora da pauta de hoje e da semana`, h);
        // o despacho da fonte fica a um toque do andamento
        const sum = pg.locator('#hojeNovo details.mais > summary').first();
        if (await sum.count()) {
          await sum.click();
          const ab = await pg.evaluate(() => { const d = document.querySelector('#hojeNovo details.mais'); const p = d.querySelector('p, ul'); return { aberto: d.open, altura: p ? Math.round(p.getBoundingClientRect().height) : 0, sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth }; });
          confere(ab.aberto && ab.altura > 10 && ab.sobra <= 0, `${L} um toque abre o despacho da fonte ou os registros de protocolo`, ab);
        }
        await pg.goto(base + '/congresso/pauta?todos=1', { waitUntil: 'networkidle', timeout: 60000 });
        await pg.waitForTimeout(400);
        const medePauta = () => pg.evaluate(() => ({
          recolhidos: document.querySelectorAll('.itens--recuo > .item').length,
          // conteúdo de <details> fechado continua na árvore de desenho do navegador: vale o estado do próprio <details>
          visiveis: [...document.querySelectorAll('.itens--recuo > .item')].filter(e => e.closest('details').open && e.getBoundingClientRect().height > 0).length,
          misturados: [...document.querySelectorAll('#lista .bloco > .itens > .item > .item__lado')].filter(e => /cancelad|adiad|não realizada/i.test(e.textContent)).length,
          marcado: document.querySelector('#f [name=fora]').checked, sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth,
        }));
        const p1 = await medePauta();
        confere(!p1.misturados && !p1.visiveis && !p1.marcado, `${L} Pauta: cancelados e adiados fora da lista do dia e recolhidos (${p1.recolhidos} na semana)`, p1);
        await pg.goto(base + '/congresso/pauta?todos=1&fora=1', { waitUntil: 'networkidle', timeout: 60000 });
        await pg.waitForTimeout(400);
        const p2 = await medePauta();
        confere(p2.marcado && p2.visiveis === p2.recolhidos && p2.sobra <= 0, `${L} Pauta: o filtro da URL abre os cancelados e adiados`, p2);
      } catch (e) { confere(false, `${L} Hoje e Pauta`, { erro: e.message.slice(0, 200) }); }
      await ctx.close();
    }
    {
      const ctx = await nav.newContext({ viewport: { width: 1280, height: 900 }, extraHTTPHeaders: extra });
      const pg = await ctx.newPage();
      try {
        await pg.goto(base + '/congresso/prazos', { waitUntil: 'networkidle', timeout: 60000 });
        await pg.keyboard.press('Tab');
        const f = await pg.evaluate(() => { const e = document.activeElement, r = e.getBoundingClientRect(); return { texto: (e.textContent || '').trim(), x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height), naFrente: document.elementFromPoint(r.left + 4, r.top + 4) === e }; });
        confere(/Pular para o conteúdo/.test(f.texto) && f.y >= 0 && f.x >= 0 && f.w >= 100 && f.h >= 24 && f.naFrente, '1280 o atalho "Pular para o conteúdo" aparece no primeiro Tab', f);
        await pg.keyboard.press('Enter'); await pg.keyboard.press('Tab');
        const g = await pg.evaluate(() => ({ dentro: !!(document.activeElement && document.activeElement.closest('main')), tag: document.activeElement && document.activeElement.tagName }));
        confere(g.dentro, '1280 depois do atalho, o Tab seguinte cai dentro do conteúdo', g);
      } catch (e) { confere(false, '1280 atalho de teclado', { erro: e.message.slice(0, 200) }); }
      await ctx.close();
    }
  }
  await nav.close();
  console.log(problemas ? `\n${problemas} verificação(ões) com problema` : '\nTodas as rotas sem erro, sem rolagem horizontal e sem tabela cortada; interações conferidas');
  process.exit(problemas ? 1 : 0);
})();
