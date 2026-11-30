/* Conferência no navegador: todas as rotas, sem erro no console e sem rolagem horizontal
   em 390, 768, 1280 e 1920 pixels. Opcionalmente grava capturas de tela.

   Uso: node testes/navegador.js [endereço-base] [--capturas pasta] [--rotas /,/busca?q=lula] [--falha-esperada regex]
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
  const larguras = args.includes('--so-celular') ? [390] : LARGURAS;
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
        // elementos que passam da borda direita (fora de caixas com rolagem própria)
        // (conteúdo dentro de uma caixa com rolagem horizontal própria, como as tabelas largas, fica alcançável e não conta)
        const fora = [];
        const emCaixaRolavel = el => { for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) { const o = getComputedStyle(a).overflowX; if (o === 'auto' || o === 'scroll') return true; } return false; };
        document.querySelectorAll('body *').forEach(el => {
          const r = el.getBoundingClientRect();
          if (r.width && r.right > larg + 1 && !el.closest('.tab-rol') && getComputedStyle(el).position !== 'fixed' && !emCaixaRolavel(el)) fora.push(el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : ''));
        });
        const carregando = [...document.querySelectorAll('.carregando')].filter(e => e.offsetParent !== null).length;
        const falhas = [...document.querySelectorAll('.erro')].filter(e => e.offsetParent !== null && !e.closest('[data-falha-esperada]')).map(e => e.textContent.slice(0, 120));
        return { sobra, fora: fora.slice(0, 5), carregando, falhas, titulo: document.title };
      });
      const falhasOk = falhaEsperada
        ? med.falhas.length > 0 && med.falhas.every(f => falhaEsperada.test(f))  // a queda simulada tem de aparecer, e só ela
        : !med.falhas.length;
      const ok = !erros.length && med.sobra <= 0 && !med.fora.length && !med.carregando && falhasOk;
      if (!ok) problemas++;
      const falta = falhaEsperada && !med.falhas.length ? ' (a falha esperada não apareceu)' : '';
      console.log(`${ok ? 'ok ' : 'ERRO'} ${String(w).padStart(4)} ${r}${ok ? (falhaEsperada ? '  aviso de falha visível: ' + med.falhas[0].slice(0, 80) : '') : '  ' + JSON.stringify({ erros: erros.slice(0, 3), sobra: med.sobra, fora: med.fora, carregando: med.carregando, falhas: med.falhas }) + falta}`);
      if (capturas) {
        const nome = (r.replace(/[^a-z0-9]+/gi, '_').replace(/^_|_$/g, '') || 'hoje') + `_${w}.png`;
        await pg.screenshot({ path: `${capturas}/${nome}`, fullPage: true });
      }
      await pg.close();
    }
    await ctx.close();
  }
  await nav.close();
  console.log(problemas ? `\n${problemas} verificação(ões) com problema` : '\nTodas as rotas sem erro e sem rolagem horizontal');
  process.exit(problemas ? 1 : 0);
})();
