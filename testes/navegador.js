/* Conferência no navegador: todas as rotas, sem erro no console e sem rolagem horizontal
   em 390, 768, 1280 e 1920 pixels. Nenhuma tabela pode ficar mais larga que a sua caixa: a que não cabe
   tem de virar lista (painel.js), em vez de esconder colunas à direita. Opcionalmente grava capturas de tela.
   Depois das rotas, confere as interações: voltar do detalhe reabre a lista no mesmo ponto e com as mesmas
   linhas; Hoje abre com o resumo do dia, em ordem de urgência, com bloco vazio em uma linha e sem prazo resolvido
   nem evento cancelado nos alertas; a Pauta recolhe cancelados e adiados; o cabeçalho acompanha a rolagem e é o
   mesmo nos simuladores; a busca sugere ao digitar, tolera erro de digitação, acha MP pelo apelido, abre a ficha
   pelo número e só baixa o índice de proposições quando precisa; os atalhos das páginas longas levam ao lugar; e o
   atalho "Pular para o conteúdo" aparece ao receber o foco do teclado; o resumo das proposições abre com o cursor e
   com o Tab no computador, no botão Resumo no celular, e aparece na ficha; e a dica do nome do parlamentar abre com o
   cursor e com o Tab, com a miniatura da foto, cargo, situação e fonte com data; e a ficha do parlamentar mostra os
   números com a mediana da Casa, os gráficos de posição e por trimestre, os filtros de voto, o desfecho das autorias e
   os discursos, com o tom quando lido (apoio igual ao da base, gráfico por trimestre, botões que somam e filtram).
   Em tela estreita (até 860 px), cada rota do painel é medida: nenhum texto abaixo de 13 px, todo controle com pelo
   menos 44 px de altura de toque e todo link fora de frase com pelo menos 24 px, nos simuladores aba por aba. E o acabamento: faixas de cadeiras
   com a sigla onde cabe, números de Proposições que somam, tabela vazia em frase, situação em caixa normal, órgão por
   extenso, "em dia" sem cor e biblioteca de gráficos baixada só onde há gráfico. A busca acha toda página do menu, quem ocupa
   um cargo e quem está na prefeitura; a votação responde como votou um nome ou um estado; e a ficha acha o voto por projeto. As votações vêm juntas por
   projeto, com o resumo e a frase de resultado, e o CSV com uma linha por votação. O voto por tema é refeito da lista de votações, na aba, nas
   fichas e no CSV. Os ministérios, os pedidos de convocação, os requerimentos de informação, as reuniões, as viagens e as indicações são
   refeitos do recorte, e a troca de ministro é conferida antes e depois da posse. As decisões do Supremo são somadas do recorte na aba, e a etapa da ficha, as cadeiras, os prazos
   e o bloco de Hoje são conferidos um a um. Quando config/site.json tem endereço
   antigo, quem o abre chega à mesma página no endereço novo, com o que guardou no navegador. A página admin é conferida do pedido ao arquivo, com o servidor de mentira. No celular, as abas da ficha ficam
   logo abaixo do nome, os números numa faixa que desliza e os quadros secundários recolhidos, que abrem no título, pelo índice da
   página e na impressão; em qualquer tela, "Baixar CSV" e o método têm um estilo só, e as réguas da ficha, a mesma escala.

   Uso: node testes/navegador.js [endereço-base] [--capturas pasta] [--rotas /,/busca?q=lula] [--falha-esperada regex]
        [--so-interacoes] (pula as rotas e repete só as interações) [--blocos semana,municipios] (só estes blocos de interações)
        [--parte 1/3] (um terço das rotas e das interações, para rodar três processos ao mesmo tempo)
   Exemplo: node testes/navegador.js http://localhost:8000 --capturas /tmp/capturas
   Com --falha-esperada (depois de uma queda simulada de fonte), cada rota tem de mostrar ao menos um aviso de falha
   visível, e todos os avisos visíveis têm de casar com a expressão. Sem a opção, qualquer aviso de falha é problema.
   Para uma prévia protegida da Vercel, passe o cabeçalho de acesso em PAINEL_BYPASS, ou um link de compartilhamento
   da prévia em PAINEL_COMPARTILHAR (ele grava o cookie de acesso antes das rotas). Nunca no código. */
const fs = require('fs');
const { chromium } = require('playwright');

const LARGURAS = [390, 768, 1280, 1920];
// os blocos de interações, do mais demorado para o mais rápido: assim cada parte recebe um pouco de cada tamanho
const BLOCOS = ['navegacao', 'municipios', 'semana', 'parlamentar', 'hoje', 'resumo', 'projeto', 'juntas', 'temas', 'governo', 'ministros', 'publicacoes', 'supremo', 'manchetes', 'dossie', 'admin', 'discursos', 'voltar', 'cabecalho', 'meio', 'dica', 'atalho', 'abas', 'apresentar', 'nota', 'briefing', 'achar', 'endereco', 'acabamento'];
const FOTO_OFICIAL = /^https?:\/\/www\.(camara|senado)\.(leg|gov)\.br\/.*\.(jpe?g|png)$/i;
// selo do resumo: só a fonte e a data, sem aviso de IA nem "em revisão" (pedido do André em 04/12/2026)
const liso = t => String(t || '').replace(/\s+/g, ' ').trim();   // o valor em reais vem com espaço que não quebra
const SELO_RESUMO = /^Fonte: texto[^,]*, lido em \d\d\/\d\d\/\d{4}$/;   // "texto oficial" ou qual texto foi lido e a data dele
const ROTAS_PADRAO = [
  '/', '/congresso', '/busca?q=lira', '/busca?q=PL%201087%2F2025', '/congresso/bancadas', '/congresso/bancadas?casa=senado&aba=comissoes',
  '/congresso/votacoes', '/congresso/votacoes?aba=temas', '/congresso/votacoes?aba=temas&casa=senado&ano=2025', '/congresso/semana', '/congresso/semana?semana=2026-12-07&casa=camara', '/congresso/proposicoes', '/congresso/pauta', '/congresso/prazos', '/congresso/prazos?aba=supremo', '/congresso/supremo', '/congresso/supremo?ano=todos&resultado=derrubou', '/proposicao?id=PLP-68-2024',
  '/parlamentar?id=camara-160541', '/parlamentar?id=senado-5672', '/parlamentar?id=camara-160541&aba=votos', '/parlamentar?id=camara-160541&aba=discursos',
  '/parlamentar?id=camara-160541&aba=emendas', '/parlamentar?id=senado-5672&aba=proposicoes', '/parlamentar?id=camara-74784&aba=emendas', '/partido?sigla=PT', '/partido?sigla=PT&aba=governo', '/partido?sigla=PT&aba=prefeitos', '/proposicao?id=MPV-1381-2026',
  '/emendas', '/emendas?casa=senado&ano=todos', '/emendas?aba=autores', '/emendas?aba=partidos&ano=todos', '/emendas?aba=estados', '/emendas?aba=areas', '/emendas?aba=emendas&uf=PI&tipo=ind', '/emendas?aba=novos', '/emendas?aba=municipios&uf=PE',
  '/estados', '/municipios', '/municipios?aba=prefeitos&uf=PE', '/municipios?aba=repasses', '/municipios?aba=programas&uf=PE',
  '/municipio?id=2611606', '/municipio?id=2611606&aba=politica', '/municipio?id=1301209&aba=politica', '/municipio?id=2611606&aba=emendas', '/municipio?id=2611606&aba=repasses', '/municipio?id=2611606&aba=programas', '/municipio?id=2611606&aba=perfil', '/municipio?id=5300108', '/municipio?id=2605459',
  '/municipio?id=1100015&aba=politica&cargo=senador', '/estado?uf=PE', '/estado?uf=SP&aba=municipios', '/estado?uf=PE&aba=politica', '/estado?uf=PE&aba=emendas', '/estado?uf=PE&aba=repasses', '/estado?uf=PE&aba=programas', '/estado?uf=PE&aba=perfil', '/estado?uf=PE&por=imediata', '/estado?uf=MG&aba=municipios&por=intermediaria', '/estado?uf=PE&aba=municipios&mapa=repasses&imediata=Garanhuns', '/estado?uf=PE&aba=emendas&por=imediata', '/estado?uf=PE&aba=politica&por=intermediaria', '/estado?uf=PE&aba=programas&por=imediata', '/estado?uf=DF', '/busca?q=recife',
  '/governo', '/governo?ano=2024', '/governo?aba=convocacoes', '/governo?aba=indicacoes', '/governo?aba=requerimentos', '/governo?aba=agenda', '/governo?aba=agenda&ano=2023&partido=PT', '/governo?aba=viagens', '/governo?aba=publicacoes', '/governo?aba=publicacoes&tipo=relatorio', '/ministerio?id=saude', '/ministerio?id=saude&aba=orcamento', '/ministerio?id=saude&aba=emendas', '/ministerio?id=saude&aba=convocacoes', '/ministerio?id=saude&aba=requerimentos', '/ministerio?id=saude&aba=agenda', '/ministerio?id=relacoes-exteriores&aba=agenda', '/ministerio?id=saude&aba=publicacoes', '/ministerio?id=relacoes-exteriores&aba=publicacoes', '/ministerio?id=saude&aba=congresso',
  '/ministerio?id=casa-civil', '/ministerio?id=relacoes-exteriores&aba=congresso', '/ministerio?id=seguranca-publica', '/busca?q=fazenda',
  '/briefing', '/dossie', '/dossie?estado=PE', '/dossie?estado=SP', '/dossie?municipio=2611606', '/dossie?parlamentar=camara-160541', '/dossie?ministerio=saude',
  '/coalizoes', '/comissoes', '/dados', '/sobre', '/login',
];

// letra abaixo de 13 px e toque abaixo de 44 px (controle) ou 24 px (link fora de frase), no que está à vista
const letraEToque = () => {
  const letra = [], toque = [];
  const nome = el => el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/)[0] : '');
  const vis = el => { const r = el.getBoundingClientRect(); return r.width > 1 && r.height > 1 && getComputedStyle(el).visibility !== 'hidden' && !el.closest('.vis-oculto'); };
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = tw.nextNode(); n; n = tw.nextNode()) {
    const el = n.parentElement;
    if (!n.textContent.trim() || !el || el.closest('script,style,svg') || !vis(el)) continue;
    const t = parseFloat(getComputedStyle(el).fontSize);
    if (t < 12.99) letra.push(`${nome(el)} ${t}px “${n.textContent.trim().slice(0, 20)}”`);
  }
  // a área que responde ao toque: o elemento ou o pseudoelemento que a aumenta
  const altura = e => { const r = e.getBoundingClientRect(); let h = r.height; for (const ps of ['::after', '::before']) { const a = getComputedStyle(e, ps); if (a.content !== 'none' && a.position === 'absolute') h = Math.max(h, r.height - (parseFloat(a.top) || 0) - (parseFloat(a.bottom) || 0)); } return Math.round(h); };
  const emFrase = e => [...e.parentElement.childNodes].some(c => c.nodeType === 3 && c.textContent.trim().length > 1);
  document.querySelectorAll('a,button,select,summary,input:not([type=hidden])').forEach(e => {
    if (!vis(e) || e.closest('svg') || (e.tagName === 'INPUT' && e.closest('label') && /checkbox|radio/.test(e.type))) return;   // a caixa de marcar responde pelo rótulo
    const controle = e.tagName !== 'A' || e.classList.contains('bt'), h = altura(e);
    if (controle ? h < 44 : !emFrase(e) && h < 24) toque.push(`${nome(e)} ${h}px “${(e.textContent || e.value || e.placeholder || '').trim().slice(0, 20)}”`);
  });
  return { letra: [...new Set(letra)].slice(0, 6), toque: [...new Set(toque)].slice(0, 6) };
};

(async () => {
  const args = process.argv.slice(2);
  const base = (args.find(a => /^https?:/.test(a)) || 'http://localhost:8000').replace(/\/$/, '');
  const iCap = args.indexOf('--capturas');
  const capturas = iCap >= 0 ? args[iCap + 1] : null;
  const iRot = args.indexOf('--rotas');
  const iPar = args.indexOf('--parte'), [parte, partes] = iPar >= 0 ? args[iPar + 1].split('/').map(Number) : [1, 1];
  const naParte = (_, i) => i % partes === parte - 1;
  const rotas = (iRot >= 0 ? args[iRot + 1].split(',') : ROTAS_PADRAO).filter(naParte);
  const iBlo = args.indexOf('--blocos'), blocos = iBlo >= 0 ? args[iBlo + 1].split(',') : BLOCOS.filter(naParte);
  const semBloco = blocos.filter(b => !BLOCOS.includes(b));
  if (semBloco.length) { console.error(`bloco desconhecido: ${semBloco.join(', ')}. Os que existem: ${BLOCOS.join(', ')}`); process.exit(2); }
  const so = (bloco, ls) => blocos.includes(bloco) ? ls : [];
  const larguras = args.includes('--so-interacoes') || iBlo >= 0 ? [] : args.includes('--so-celular') ? [390] : LARGURAS;
  const iFal = args.indexOf('--falha-esperada');
  const falhaEsperada = iFal >= 0 ? new RegExp(args[iFal + 1]) : null;
  const extra = process.env.PAINEL_BYPASS ? { 'x-vercel-protection-bypass': process.env.PAINEL_BYPASS } : {};
  const nav = await chromium.launch();
  // A foto da ficha vem do site de cada Casa. Quando ele não responde (o do Senado, para as máquinas do GitHub, várias vezes
  // em 22/12/2026), a página abre sem a foto, mas o navegador segue esperando e a rota seria reprovada por um serviço de
  // fora. Aqui a foto é uma imagem local; se o endereço de cada foto responde, quem confere é a rotina (recortes/fotos.py).
  // As páginas contam "hoje" e "faltam 3 dias" pelo relógio de quem abre (P.noDia). O teste roda horas depois da coleta, às vezes
  // já no dia seguinte: aqui o relógio do navegador fica no dia do dado, e "virada" o adianta para conferir a madrugada.
  const diaDoDado = await fetch(base + '/recortes/hoje.json', { headers: extra }).then(r => r.json()).then(h => h.hoje).catch(() => null);
  // Servidor do governo fora do ar não é defeito do site (o do MDS, na madrugada de 24/12/2026). Aí a página /dados tem de mostrar
  // a falha, fonte por fonte, e os blocos dela são conferidos vazios. Falha por outro motivo (código, validação, endereço) reprova.
  const FORA_DO_AR = /O servidor da fonte (não respondeu a tempo|encerrou a conexão sem responder|respondeu com erro)|O certificado de segurança do servidor da fonte está vencido/;
  const falharam = await fetch(base + '/recortes/saude.json', { headers: extra }).then(r => r.json()).then(s => Object.values(s.fontes).filter(f => !f.ok).map(f => f.nome)).catch(() => []);
  const abrirContexto = nav.newContext.bind(nav);
  nav.newContext = async ({ virada = 0, ...opcoes }) => {
    const ctx = await abrirContexto(opcoes);
    if (diaDoDado) await ctx.addInitScript(d => { const agora = Date.now.bind(Date); Date.now = () => agora() + d; }, Date.parse(diaDoDado + 'T15:00:00-03:00') + virada * 864e5 - Date.now());
    await ctx.route(FOTO_OFICIAL, r => r.fulfill({ contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="114" height="152"/>' }));
    return ctx;
  };
  // o que os dois blocos da área Governo usam: ler um recorte, abrir a página, abrir os filtros do celular e ler o CSV baixado em linhas {coluna: valor}
  const daArea = pg => ({
    recorte: a => fetch(`${base}/recortes/${a}.json`, { headers: extra }).then(r => r.json()), vai: (r, p = pg) => p.goto(base + r, { waitUntil: 'networkidle', timeout: 60000 }),
    br: k => k.toLocaleString('pt-BR'), sem: s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase(), num: x => x === '' || x == null ? null : +x.replace(',', '.'), cento: (v, t) => Math.round(100 * v / t),
    abreFiltros: async () => { const b = pg.locator('.filtros__bt').first(); if (await b.isVisible() && await b.getAttribute('aria-expanded') === 'false') await b.click(); },
    lerCsv: async botao => {
      const [arq] = await Promise.all([pg.waitForEvent('download', { timeout: 20000 }), pg.locator(botao).first().click()]), t = fs.readFileSync(await arq.path(), 'utf8').replace(/^\ufeff/, '').split(/\r\n\r\n/)[0];
      const [cab, ...ls] = t.split('\r\n').map(l => [...l.matchAll(/(?:^|;)(?:"((?:[^"]|"")*)"|([^;]*))/g)].map(m => (m[1] ?? m[2]).replace(/""/g, '"')));
      return { nome: arq.suggestedFilename(), ls: ls.map(l => Object.fromEntries(cab.map((c, i) => [c, l[i]]))) };
    },
  });
  let problemas = 0, feitas = 0;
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
      const med = await pg.evaluate(esperada => {
        const larg = document.documentElement.clientWidth;
        const sobra = document.documentElement.scrollWidth - larg;
        // elementos que passam da borda direita (fora de caixas com rolagem própria, onde o conteúdo fica alcançável)
        const fora = [];
        const emCaixaRolavel = el => { for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) { const o = getComputedStyle(a).overflowX; if (o === 'auto' || o === 'scroll') return true; } return false; };
        document.querySelectorAll('body *').forEach(el => {
          const r = el.getBoundingClientRect();
          if (r.width && r.right > larg + 1 && getComputedStyle(el).position !== 'fixed' && !emCaixaRolavel(el) && !(el.ownerSVGElement && getComputedStyle(el.ownerSVGElement).overflowX === 'hidden')) fora.push(el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : ''));
        });
        // tabela mais larga que a caixa: coluna escondida à direita (ou por cima da coluna vizinha)
        const tabelas = [...document.querySelectorAll('.tab-rol')].filter(c => c.offsetParent !== null).map(c => {
          const t = c.querySelector('table');
          const passa = t ? Math.round(t.getBoundingClientRect().width - c.getBoundingClientRect().width) : 0;
          const dono = c.closest('[id]');
          return passa > 1 || c.scrollWidth - c.clientWidth > 1 ? `#${dono ? dono.id : '?'} passa ${Math.max(passa, c.scrollWidth - c.clientWidth)} px` : null;
        }).filter(Boolean);
        // texto que passa da própria coluna de uma lista e cobre a coluna vizinha: a página não rola, mas as letras se
        // sobrepõem (03/12/2026: nome por extenso de um órgão na coluna da data, na Hoje)
        const transborda = [...document.querySelectorAll('.item > *')].filter(e => e.offsetParent !== null && getComputedStyle(e).overflowX === 'visible' && e.scrollWidth - e.clientWidth > 1)
          .map(e => `${e.className || e.tagName.toLowerCase()} passa ${e.scrollWidth - e.clientWidth} px “${e.textContent.trim().slice(0, 30)}”`);
        const carregando = [...document.querySelectorAll('.carregando')].filter(e => e.offsetParent !== null).length;
        const falhas = [...document.querySelectorAll(esperada ? '.erro, .nota--falha' : '.erro')].filter(e => e.offsetParent !== null && !e.closest('[data-falha-esperada]')).map(e => e.textContent.slice(0, 120));
        // conta ou nome que não chegou e foi parar na frase (24/12/2026: "concorreu a undefined" em quem disputou a Assembleia)
        const vazios = [...new Set((document.body.innerText.match(/[^\n]{0,30}(?:undefined|\bNaN\b|\bnull\b|\[object|Infinity)[^\n]{0,20}/g) || []))].slice(0, 3);
        // partido que não tem página (só com prefeitos, ou que já não existe) aparece sem link
        const mortos = window.P && P.CFG.partidos ? [...new Set([...document.querySelectorAll('a[href*="/partido?sigla="]')].map(a => new URL(a.getAttribute('href'), location.href).searchParams.get('sigla')).filter(s => !P.CFG.partidos.includes(s)))] : [];
        return { mortos, sobra, vazios, fora: fora.slice(0, 5), tabelas, transborda: [...new Set(transborda)].slice(0, 4), carregando, falhas, titulo: document.title };
      }, !!falhaEsperada);
      Object.assign(med, w <= 860 ? await pg.evaluate(letraEToque) : { letra: [], toque: [] });
      const daSaude = /^\/dados\b/.test(r), sobram = daSaude ? med.falhas.filter(f => !FORA_DO_AR.test(f)) : med.falhas;
      const falhasOk = (falhaEsperada
        ? med.falhas.length > 0 && sobram.every(f => falhaEsperada.test(f))  // a queda simulada tem de aparecer, e só ela
        : !sobram.length) && (!daSaude || med.falhas.length === falharam.length);
      if (daSaude && w === larguras[0] && med.falhas.length && !sobram.length) console.log(`::warning::Fora do ar nesta coleta, com a falha à vista em /dados e os blocos conferidos sem o dado: ${falharam.join('; ')}`);
      const ok = !erros.length && !med.vazios.length && !med.mortos.length && med.sobra <= 0 && !med.fora.length && !med.tabelas.length && !med.transborda.length && !med.carregando && falhasOk && !med.letra.length && !med.toque.length;
      feitas++; if (!ok) problemas++;
      const falta = falhaEsperada && !med.falhas.length ? ' (a falha esperada não apareceu)' : '';
      console.log(`${ok ? 'ok ' : 'ERRO'} ${String(w).padStart(4)} ${r}${ok ? (falhaEsperada ? '  aviso de falha visível: ' + med.falhas[0].slice(0, 80) : '') : '  ' + JSON.stringify({ erros: erros.slice(0, 3), vazios: med.vazios, partidosSemPagina: med.mortos, sobra: med.sobra, fora: med.fora, tabelas: med.tabelas, transborda: med.transborda, carregando: med.carregando, falhas: med.falhas, letraAbaixoDe13: med.letra, toquePequeno: med.toque }) + falta}`);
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
    const confere = (ok, nome, det) => { feitas++; if (!ok) problemas++; console.log(`${ok ? 'ok ' : 'ERRO'} ${nome}${ok ? '' : '  ' + JSON.stringify(det)}`); };
    for (const w of so('voltar', [390, 1280])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra });
      const pg = await ctx.newPage();
      try {
        // voltar do detalhe: abre mais linhas, entra numa votação e volta
        await pg.goto(base + '/congresso/votacoes', { waitUntil: 'networkidle', timeout: 60000 });
        const item = await pg.evaluate(() => (document.querySelector('#tVot .blocos') ? '#tVot .blk' : '#tVot tbody tr'));
        let antes = 0;
        do { await pg.click('#tVot [data-mais]'); antes = await pg.locator(item).count(); } while (antes < 100);   // no celular a lista começa mais curta
        const alvo = pg.locator(item).nth(80).locator('a').first();
        await alvo.scrollIntoViewIfNeeded();
        const y = await pg.evaluate(() => Math.round(scrollY));
        await alvo.click(); await pg.waitForLoadState('networkidle');
        await pg.goBack(); await pg.waitForLoadState('networkidle'); await pg.waitForTimeout(1500);
        const d1 = await pg.evaluate(i => ({ y: Math.round(scrollY), itens: document.querySelectorAll(i).length }), item);
        confere(antes >= 100 && d1.itens === antes && Math.abs(d1.y - y) <= 40, `${String(w).padStart(4)} voltar do detalhe mantém as linhas abertas e o ponto da página`, { antes, y, depois: d1 });
        // o mesmo pelo link “Votações” da trilha da página da votação
        await pg.locator(item).nth(80).locator('a').first().click(); await pg.waitForLoadState('networkidle');
        await pg.click('.trilha a[href="/congresso/votacoes"]'); await pg.waitForLoadState('networkidle'); await pg.waitForTimeout(1500);
        const d2 = await pg.evaluate(i => ({ y: Math.round(scrollY), itens: document.querySelectorAll(i).length }), item);
        confere(d2.itens === antes && Math.abs(d2.y - y) <= 40, `${String(w).padStart(4)} o link “Votações” da trilha volta ao mesmo ponto`, { antes, y, depois: d2 });
      } catch (e) { confere(false, `${String(w).padStart(4)} voltar do detalhe`, { erro: e.message.slice(0, 200) }); }
      await ctx.close();
    }
    // Hoje e Pauta: os três quadros do dia, uma faixa por assunto, bloco vazio em uma linha, cancelados e prazos resolvidos fora do alerta
    for (const w of so('hoje', [390, 1280])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra });
      const pg = await ctx.newPage();
      const L = String(w).padStart(4);
      try {
        await pg.goto(base + '/congresso', { waitUntil: 'networkidle', timeout: 60000 });
        await pg.waitForTimeout(400);
        const h = await pg.evaluate(async () => {
          const d = await (await fetch('/recortes/hoje.json')).json();
          const larg = document.documentElement.clientWidth;
          const visivel = e => { const r = e.getBoundingClientRect(); return r.width > 40 && r.height > 10 && r.left >= 0 && r.right <= larg + 1; };
          const quadros = [...document.querySelectorAll('#hojeResumo > section')], faixas = [...document.querySelectorAll('#conteudo > .banda, main > .banda')];
          const topo = id => { const e = document.getElementById(id); return e ? Math.round(e.getBoundingClientRect().top + scrollY) : -1; };
          const naLista = new Set([...document.querySelectorAll('#hojePrazos .itens a[href^="/proposicao"]')].map(a => new URLSearchParams(a.search).get('id')));
          const msg = document.querySelector('#hojePauta .msg');
          // três ou mais prazos no mesmo dia viram uma linha com o botão que abre a lista dele; o calendário conta todos
          const abertos = P.noDia(d).prazos_7 || [], grupos = new Set([...document.querySelectorAll('#prazosDia .itens [data-dia]')].map(b => b.dataset.dia));
          const noDia = f => abertos.filter(p => p.fim.slice(0, 10) === f).length, cal = f => { const b = document.querySelector(`#hojePrazos .cal [data-dia="${f}"] b`); return b ? +b.textContent.replace(/\D/g, '') : 0; };
          return {
            quadros: quadros.length, visiveis: quadros.filter(visivel).length, cheios: quadros.filter(q => q.classList.contains('cheio')).length,
            letra: Math.min(...quadros.map(q => parseFloat(getComputedStyle(q.querySelector('.tres__f')).fontSize))), semNumero: quadros.filter(q => !q.querySelector('.tres__f strong').textContent.trim()).length,
            cortados: [...document.querySelectorAll('#hojeResumo :is(.tres__f,.tres__f strong,.tres__i)')].filter(e => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== 'inline').map(e => e.textContent.trim().slice(0, 40)),
            alvosSemBloco: [...document.querySelectorAll('#hojeResumo a.tres__ir')].map(a => a.getAttribute('href')).filter(x => !document.querySelector(x)), alvos: document.querySelectorAll('#hojeResumo a.tres__ir').length,
            ordem: ['hojeResumo', 'vence', 'novo', 'agenda', 'quadro', 'carteira', 'lista'].map(topo), agenda: ['pauta', 'semana'].map(topo),
            iguais: faixas.filter((f, i) => i && f.classList.contains('banda--cinza') === faixas[i - 1].classList.contains('banda--cinza')).map(f => f.id), faixas: faixas.length,
            vazios: ['vence', 'novo', 'pauta', 'semana'].map(id => document.querySelectorAll(`#${id} .vazio`).length),
            abertosForaDaLista: abertos.filter(p => p.chave && !naLista.has(p.chave) && !grupos.has(p.fim.slice(0, 10))).map(p => p.chave),
            calendarioErrado: [...new Set(abertos.map(p => p.fim.slice(0, 10)))].filter(f => cal(f) !== noDia(f)),
            resolvidosNaLista: (d.prazos_resolvidos_7 || []).filter(p => naLista.has(p.chave)).map(p => p.chave),
            resolvidos: (d.prazos_resolvidos_7 || []).length, notaResolvidos: [...document.querySelectorAll('#hojePrazos .nota')].some(e => /saiu do alerta|saíram do alerta/.test(e.textContent)),   // o calendário também tem nota
            fora: (d.fora_hoje || []).length, avisoFora: !!msg && visivel(msg) && /Cancelados ou adiados hoje/.test(msg.textContent),
            naPauta: document.querySelectorAll('#hojePauta .itens > .item').length, mantidos: (d.pauta_hoje || []).length,
            canceladoNaPauta: [...document.querySelectorAll('#hojePauta .itens .item__lado, #hojeSemana .itens .item__lado')].filter(e => /cancelad|adiad|não realizada/i.test(e.textContent)).length,
          };
        });
        confere(h.quadros === 3 && h.visiveis === 3 && h.cheios === 1 && h.letra >= 16 && !h.semNumero && !h.cortados.length && h.alvos === 3 && !h.alvosSemBloco.length, `${L} Hoje abre com três quadros (prazos, novo e agenda), cada um com o número do dia e o caminho para o bloco`, h);
        // no computador, a pauta de hoje e o resto da semana ficam lado a lado
        confere(h.ordem.every((y, i) => y >= 0 && (i === 0 || y > h.ordem[i - 1])) && (w > 860 ? h.agenda[0] === h.agenda[1] : h.agenda[0] < h.agenda[1]) && h.faixas === 6 && !h.iguais.length,
          `${L} uma faixa por assunto, com o fundo alternado: prazos, novo, agenda (hoje e semana), o Governo no Plenário, proposições do Executivo, sua lista`, h);
        confere(h.vazios.every(n => n <= 1), `${L} bloco sem conteúdo ocupa uma linha só`, h.vazios);
        confere(!h.abertosForaDaLista.length && !h.calendarioErrado.length && !h.resolvidosNaLista.length && (!h.resolvidos || h.notaResolvidos), `${L} prazo em aberto na lista de alerta e contado no calendário; prazo já resolvido fora dos dois e citado na nota`, h);
        confere((h.fora ? h.avisoFora : true) && h.naPauta <= h.mantidos && !h.canceladoNaPauta, `${L} cancelamento e adiamento ditos por extenso, fora da pauta de hoje e da semana`, h);
        // o calendário: o dia mais cheio abre a lista dele, inteira, fica no endereço e volta aos próximos
        const cheio = await pg.evaluate(() => { const l = [...document.querySelectorAll('#hojePrazos .cal [data-dia]')].map(b => [b.dataset.dia, +b.querySelector('b').textContent.replace(/\D/g, '')]); return l.sort((a, b) => b[1] - a[1])[0] || null; });
        if (cheio) {
          const lista = () => pg.evaluate(() => { const l = document.getElementById('prazosDia'), r = l.getBoundingClientRect(); return { url: location.search, tit: l.querySelector('h2').textContent, itens: l.querySelectorAll('.itens > .item').length, topo: Math.round(r.top), alt: innerHeight, marcado: [...document.querySelectorAll('.cal [aria-pressed="true"]')].map(b => b.dataset.dia).join(), sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth }; });
          await pg.click(`.cal [data-dia="${cheio[0]}"]`); await pg.waitForTimeout(300);
          const d1 = await lista(), mais = pg.locator('#prazosDia button', { hasText: /^Mostrar/ });
          if (await mais.count()) { await mais.first().click(); await pg.waitForTimeout(200); }
          const d2 = await lista(), br = cheio[0].split('-').reverse().join('/');
          confere(d1.url === `?dia=${cheio[0]}` && d1.marcado === cheio[0] && d1.tit.includes(br) && d1.topo >= 0 && d1.topo < d1.alt - 100 && d2.itens === cheio[1] && d2.sobra <= 0, `${L} calendário: o dia mais cheio (${br}) abre a lista com os ${cheio[1]} prazos dele, à vista`, { cheio, d1, d2 });
          await pg.goto(base + `/congresso?dia=${cheio[0]}`, { waitUntil: 'networkidle', timeout: 60000 }); await pg.waitForTimeout(300);
          const d3 = await lista();
          await pg.click('#prazosDia button[data-dia=""]'); await pg.waitForTimeout(200);
          const d4 = await lista();
          confere(d3.marcado === cheio[0] && d3.tit.includes(br) && d4.url === '' && !d4.marcado && /próximos/.test(d4.tit), `${L} calendário: o dia fica no endereço, e “Voltar aos próximos” o tira`, { d3, d4 });
        }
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
        // licença, posse e troca de partido em palavras: quase nunca há as três no dia do teste, por isso entram aqui
        // (24/12/2026: a licença viraria "Giacobo foi do para o" na capa)
        // o resto do dia sai: o quadro da capa mostra até três linhas por assunto
        const so3 = Object.fromEntries(['votacoes', 'andamentos', 'mpvs_novas', 'vetos_novos', 'prazos_7', 'prazos_folga', 'pauta_hoje', 'pauta_semana', 'fora_hoje'].map(k => [k, []]).concat([['proximo_evento', null]]));
        await pg.route('**/recortes/hoje.json', async r => {
          const resp = await r.fetch(), j = await resp.json(), m = (id, nome, x) => ({ id, nome, data: j.desde, casa: 'camara', ...x });
          await r.fulfill({ response: resp, json: { ...j, ...so3, mudancas: [m('camara-74383', 'Giacobo', { evento: 'Tirou licença para ser secretário de Estado' }),
            m('camara-226075', 'Priscila Costa', { evento: 'Tomou posse' }), m('camara-160541', 'Arthur Lira', { de: 'PP', para: 'UNIÃO' })] } });
        });
        for (const [rota, sel] of [['/', '#capaHoje'], ['/congresso', 'main']]) {
          await pg.goto(base + rota, { waitUntil: 'networkidle', timeout: 60000 }); await pg.waitForTimeout(300);
          const t = await pg.evaluate(s => document.querySelector(s).innerText.replace(/\s+/g, ' '), sel);
          confere(['Giacobo tirou licença para ser secretário de Estado', 'Priscila Costa tomou posse', 'Arthur Lira foi do PP para o União Brasil'].every(f => t.toLowerCase().includes(f.toLowerCase())) && !/undefined|do para o/.test(t),
            `${L} ${rota} licença, posse e troca de partido em palavras`, { t: t.slice(0, 400) });
        }
        await pg.unroute('**/recortes/hoje.json');
      } catch (e) { confere(false, `${L} Hoje e Pauta`, { erro: e.message.slice(0, 200) }); }
      await ctx.close();
      // depois da meia-noite, antes da rotina da manhã: o dado é o de ontem, mas o dia, os prazos e a pauta são os de hoje
      const cv = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra, virada: 1 }), pv = await cv.newPage();
      try {
        const le = async (rota, f) => { await pv.goto(base + rota, { waitUntil: 'networkidle', timeout: 60000 }); await pv.waitForTimeout(300); return pv.evaluate(f); };
        const dado = async () => {
          const [h, z] = await Promise.all(['hoje', 'prazos'].map(x => fetch(`/recortes/${x}.json`).then(r => r.json()))), dia = P.hojeISO(), falta = d => Math.round((Date.parse(d.slice(0, 10)) - Date.parse(dia)) / 864e5);
          const br = d => d.split('-').reverse().join('/'), ids = l => [...new Set(l.map(a => new URLSearchParams(a.search).get('id')))].sort().join();
          const esperados = [...h.prazos_7, ...(h.prazos_folga || [])].filter(p => falta(p.fim) >= 0 && falta(p.fim) <= 7), cont = l => l.reduce((o, d) => ({ ...o, [d]: (o[d] || 0) + 1 }), {});
          return { dia: br(dia), coleta: br(h.hoje), capa: (document.querySelector('#capaHoje') || {}).innerText, venceJa: [...document.querySelectorAll('#capaHoje .ja > span:first-child')].some(x => x.textContent === 'Hoje'), data: (document.querySelector('#hojeData') || {}).textContent, hojeVence: esperados.filter(p => falta(p.fim) === 0).length,
            // os prazos de hoje a daqui a sete dias, por data, e o que o calendário mostra; na lista, nenhum que já passou
            esperados: JSON.stringify(Object.entries(cont(esperados.map(p => p.fim.slice(0, 10)))).sort()), calendario: JSON.stringify([...document.querySelectorAll('.cal [data-dia]')].map(b => [b.dataset.dia, +b.querySelector('b').textContent.replace(/\D/g, '')]).filter(x => falta(x[0]) <= 7).sort()),
            passados: [...h.prazos_7].filter(p => p.chave && falta(p.fim) < 0 && ids([...document.querySelectorAll('#prazosDia .item__tit a[href^="/proposicao"]')]).split(',').includes(p.chave)).map(p => p.chave), primeiro: (c => c && `${c.dateTime} ${c.textContent}`)(document.querySelector('.cal .hoje .cal__d')),
            falta: z.mpvs.length ? falta(z.mpvs.map(m => m.prazo_fim).filter(Boolean).sort()[0]) : null, tabela: (document.querySelector('#prazos') || {}).innerText };
        };
        const a = await le('/', dado), b = await le('/congresso', dado), c = await le('/congresso/prazos?aba=mpv', dado);
        const dd = Number(a.dia.slice(0, 2)), [cd, cm] = a.coleta.split('/');
        confere(new RegExp(`Hoje, ${dd}º? de `).test(a.capa) && a.capa.includes(`Dados de ${cd}/${cm}`) && (!a.hojeVence || a.venceJa), `${L} capa depois da meia-noite: o dia é o de hoje e o dado diz que é de ontem`, { dia: a.dia, capa: (a.capa || '').slice(0, 160) });
        confere(b.data.includes(b.dia) && b.data.includes(b.coleta) && b.calendario === b.esperados && !b.passados.length && b.primeiro === `${b.dia.split('/').reverse().join('-')} hoje`, `${L} Congresso depois da meia-noite: calendário e prazos contados de hoje, sem os que passaram`, { data: b.data, calendario: b.calendario, esperados: b.esperados, passados: b.passados, primeiro: b.primeiro });
        const t = c.falta == null ? '' : c.falta < 0 ? 'venceu há' : c.falta === 0 ? 'vence hoje' : c.falta === 1 ? '1 dia' : `${c.falta} dias`;
        confere(c.tabela.includes(t), `${L} Prazos depois da meia-noite: "faltam" contado de hoje (${t})`, { falta: c.falta });
      } catch (e) { confere(false, `${L} depois da meia-noite`, { erro: e.message.slice(0, 200) }); }
      await cv.close();
    }
    // Navegação e busca (lote 3 de UX): cabeçalho fixo e igual nos simuladores, busca com sugestões e atalhos
    for (const w of so('navegacao', [390, 1280])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra });
      const pg = await ctx.newPage();
      const L = String(w).padStart(4);
      const pedidos = [];
      pg.on('request', r => pedidos.push(r.url()));
      const pesado = () => pedidos.some(u => u.includes('busca_proposicoes.json'));
      const abrir = async rota => { await pg.goto(base + rota, { waitUntil: 'networkidle', timeout: 60000 }); await pg.waitForTimeout(300); };
      // ação que troca de página: espera o endereço mudar e a página nova assentar
      const ir = async acao => { const antes = pg.url(); await acao(); await pg.waitForURL(u => u.toString() !== antes, { timeout: 15000 }); await pg.waitForLoadState('networkidle'); await pg.waitForTimeout(300); };
      // o campo de busca do cabeçalho: no celular estreito fica atrás do botão Buscar
      const campo = async () => { if (!(await pg.locator('#buscaTopo').isVisible())) await pg.click('#buscaBt'); await pg.click('#buscaTopo'); };
      const digitar = async txt => { await campo(); await pg.fill('#buscaTopo', ''); await pg.keyboard.type(txt, { delay: 15 }); await pg.waitForSelector('#csSug [role="option"]', { timeout: 8000 }); await pg.waitForTimeout(250); };
      const sugestoes = () => pg.evaluate(() => {
        const larg = document.documentElement.clientWidth, cx = document.getElementById('csSug');
        const ops = [...cx.querySelectorAll('[role="option"]')];
        const r = cx.getBoundingClientRect();
        return { n: ops.length, href: ops.map(o => o.getAttribute('href')), txt: ops.map(o => o.textContent.trim().slice(0, 70)), nota: (cx.querySelector('.cs__sug-nota') || {}).textContent || '',
          primeira: ops.length ? ops[0].getAttribute('aria-selected') : null,
          naTela: r.left >= 0 && r.right <= larg + 1 && r.width >= 240 && r.top >= 0 && ops.every(o => o.getBoundingClientRect().width >= 200),
          naFrente: ops.length > 0 && ops[0].contains(document.elementFromPoint(r.left + 30, ops[0].getBoundingClientRect().top + 10)) };
      });
      try {
        // 1. o que acompanha a rolagem: no celular a linha da marca com Buscar e Menu; no computador o menu
        await abrir('/congresso/votacoes');
        await pg.evaluate(() => window.scrollTo(0, 2400)); await pg.waitForTimeout(400);
        const c = await pg.evaluate(() => {
          const larg = document.documentElement.clientWidth, q = s => document.querySelector(s);
          const r = e => { const b = e.getBoundingClientRect(); return { t: Math.round(b.top), b: Math.round(b.bottom), l: Math.round(b.left), r: Math.round(b.right), w: Math.round(b.width), h: Math.round(b.height) }; };
          const naTela = e => { if (!e || e.offsetParent === null) return false; const b = e.getBoundingClientRect(); return b.width >= 20 && b.height >= 20 && b.top >= 0 && b.left >= 0 && b.right <= larg + 1 && e.contains(document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2)); };
          const th = [...document.querySelectorAll('.tab th')].find(e => e.offsetParent !== null);
          return { y: Math.round(scrollY), cs: r(q('#cs')), nav: q('#nav').offsetParent === null ? null : r(q('#nav')), fixo: parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--topo-fixo')),
            marca: naTela(q('.cs__marca')), buscar: naTela(q('#buscaBt')), menu: naTela(q('#menuBt')), areas: [...document.querySelectorAll('.cs-nav__area')].filter(naTela).length, atual: naTela(q('.cs-nav__area[aria-current]')), campo: naTela(q('#buscaTopo')),
            th: th ? r(th) : null };
        });
        if (w < 861) confere(c.y > 2000 && c.cs.t === 0 && c.cs.h <= 64 && c.fixo === c.cs.h && c.marca && c.buscar && c.menu, `${L} ao rolar, a linha da marca fica no alto, com Buscar e Menu ao alcance (${c.cs.h} px)`, c);
        else confere(c.y > 2000 && c.cs.t === 0 && c.cs.h <= 76 && c.fixo === c.cs.h && c.marca && (w <= 1010 ? c.menu : c.areas === 7 && c.atual) && (w <= 1240 ? c.buscar : c.campo) && (!c.th || c.th.t >= c.cs.b - 1), `${L} ao rolar, o cabeçalho fica no alto em uma linha, com a marca, a busca e as sete áreas (ou os botões, em tela menor), e o cabeçalho da tabela logo abaixo (${c.cs.h} px)`, c);
        if (w < 861) {
          await pg.click('#menuBt'); await pg.waitForTimeout(250);
          const m = await pg.evaluate(() => {
            const larg = document.documentElement.clientWidth, n = document.getElementById('nav'), b = n.getBoundingClientRect(), cs = document.getElementById('cs').getBoundingClientRect();
            const links = [...n.querySelectorAll('a')].map(a => a.getBoundingClientRect());
            const areas = [...n.querySelectorAll('.cs-nav__area')].map(a => a.getBoundingClientRect());
            return { aberto: document.getElementById('menuBt').getAttribute('aria-expanded'), topo: Math.round(b.top), base: Math.round(cs.bottom), links: links.length, visiveis: links.filter(x => x.width > 60 && x.height >= 44 && x.left >= 16 && x.right <= larg + 1 && x.top >= cs.bottom - 1).length, areas: areas.filter(x => x.top >= cs.bottom - 1 && x.bottom <= innerHeight).length, y: Math.round(scrollY) };
          });
          await pg.keyboard.press('Escape'); await pg.waitForTimeout(150);
          const fechou = await pg.evaluate(() => document.getElementById('nav').offsetParent === null);
          confere(m.aberto === 'true' && Math.abs(m.topo - m.base) <= 1 && m.links === 39 && m.visiveis === 39 && m.areas === 7 && fechou, `${L} no meio da página, o Menu abre logo abaixo da linha fixa, com as sete áreas à vista sem rolar e os 39 links, e fecha com Esc`, { ...m, fechou });
          // no alto da página, com a faixa de aviso acima do cabeçalho, o último link do menu também chega à tela
          await pg.evaluate(() => scrollTo(0, 0)); await pg.waitForTimeout(400); await pg.click('#menuBt'); await pg.waitForTimeout(250);
          const fim = await pg.evaluate(() => { const n = document.getElementById('nav'), ls = n.querySelectorAll('a'); n.scrollTop = 1e5; return { cabecalho: Math.round(document.getElementById('cs').getBoundingClientRect().top), base: Math.round(ls[ls.length - 1].getBoundingClientRect().bottom), tela: innerHeight }; });
          await pg.keyboard.press('Escape');
          confere(fim.base <= fim.tela, `${L} no alto da página, o Menu rola até o último link`, fim);
          // filtros abertos: rótulo comprido não empurra o campo para fora da coluna
          await pg.click('.filtros__bt'); await pg.waitForTimeout(250);
          const fora = await pg.evaluate(() => [...document.querySelectorAll('.filtros .campo')].filter(c => c.offsetParent).filter(c => [...c.children].some(e => e.getBoundingClientRect().right > c.getBoundingClientRect().right + 1)).map(c => c.textContent.trim().slice(0, 30)));
          confere(!fora.length, `${L} Votações: com os filtros abertos, cada campo cabe na sua coluna`, fora);
        }

        // 2. busca: sugestões ao digitar, tolerância a erro, apelido de MP, número de proposição, índice pesado só quando preciso
        await abrir('/');
        const alvo = await pg.evaluate(async () => {
          const sem = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
          const it = (await (await fetch('/recortes/busca.json')).json()).itens;
          const props = (await (await fetch('/recortes/proposicoes.json')).json()).proposicoes;
          // parlamentar em exercício com letra dobrada no nome: tira uma das duas e confere que, ao pé da letra, nada casa
          let erro = null;
          for (const x of it) {
            if (x[0] !== 'p' || /fora de exerc/.test(x[3])) continue;
            const nome = sem(x[2]), m = nome.match(/([a-z])\1/);
            if (!m || nome.split(' ').length < 2) continue;
            const q = nome.replace(m[0], m[1]), termos = q.split(' ');
            if (it.some(y => termos.every(t => y[4].includes(t)))) continue;
            erro = { q, id: x[1], nome: x[2] }; break;
          }
          const mp = it.find(x => x[0] === 'm' && it.filter(y => y[0] === 'm' && y[3] === x[3]).length === 1 && x[3].split(' ').length <= 6);
          const p = props.find(x => /^(PL|PLP|PEC|MPV)-/.test(x.chave));
          return { erro, mp: mp && { id: mp[1], q: mp[3] }, prop: p && p.chave, nomes: it.filter(x => x[0] === 'p').length };
        });
        if (alvo.erro) {
          await digitar(alvo.erro.q);
          const s = await sugestoes();
          const esperado = '/parlamentar?id=' + encodeURIComponent(alvo.erro.id);
          confere(s.href.includes(esperado) && /parecid/.test(s.nota) && s.primeira === 'true' && s.naTela && s.naFrente && !pesado(), `${L} busca tolera erro de digitação: “${alvo.erro.q}” sugere ${alvo.erro.nome}, sem baixar o índice de proposições`, { alvo: alvo.erro, s, pesado: pesado() });
          await ir(() => pg.keyboard.press('Enter'));
          const u = await pg.evaluate(() => location.pathname + location.search);
          confere(u === s.href[0], `${L} Enter abre a primeira sugestão`, { u, primeira: s.href[0] });
          await abrir('/');
        } else confere(false, `${L} busca tolera erro de digitação`, { erro: 'nenhum nome com letra dobrada no índice' });
        if (alvo.mp) {
          await digitar(alvo.mp.q.toLowerCase());
          const s = await sugestoes();
          confere(s.href[0] === '/proposicao?id=' + encodeURIComponent(alvo.mp.id) && s.naTela, `${L} busca acha a medida provisória pelo apelido (“${alvo.mp.q}”)`, { alvo: alvo.mp, s });
        } else confere(false, `${L} busca acha a medida provisória pelo apelido`, { erro: 'nenhuma MP com apelido no índice' });
        if (alvo.prop) {
          const [t, n, a] = alvo.prop.split('-');
          await digitar(`${t.toLowerCase()} ${n}/${a}`);
          await ir(() => pg.keyboard.press('Enter'));
          const u = await pg.evaluate(() => location.pathname + location.search);
          confere(u === '/proposicao?id=' + alvo.prop && !pesado(), `${L} número de proposição no cabeçalho abre a ficha direto (${t} ${n}/${a})`, { u, pesado: pesado() });
          if (alvo.mp) {
            // a lista na tela ainda é a do texto anterior e a resposta do novo demora (rede lenta): o Enter abre o que está digitado
            await abrir('/');
            await digitar(alvo.mp.q.toLowerCase());
            await pg.route('**/recortes/prop/*.json', async r => { await new Promise(ok => setTimeout(ok, 1200)); await r.continue(); });
            await pg.fill('#buscaTopo', ''); await pg.keyboard.type(`${t} ${n}/${a}`, { delay: 5 });
            const antiga = await pg.evaluate(() => { const o = document.querySelector('#csSug [role="option"]'); return o ? o.getAttribute('href') : ''; });
            await ir(() => pg.keyboard.press('Enter'));
            await pg.unroute('**/recortes/prop/*.json');
            const u2 = await pg.evaluate(() => location.pathname + location.search);
            confere(u2 === '/proposicao?id=' + alvo.prop && antiga.includes(encodeURIComponent(alvo.mp.id)), `${L} Enter dado antes de a lista se refazer abre o que está digitado, não a sugestão anterior`, { u2, antiga });
          }
        }
        // o botão Buscar leva à página de resultados, que tem uma caixa de busca só
        await abrir('/');
        await campo(); await pg.keyboard.type(alvo.erro ? alvo.erro.nome.split(' ')[0] : 'silva', { delay: 15 });
        await ir(() => pg.click('#csBusca > button'));
        await pg.waitForSelector('#buscaRes .res-grupo, #buscaRes .vazio', { timeout: 15000 });
        const b = await pg.evaluate(() => ({ u: location.pathname, caixas: [...document.querySelectorAll('input[type="search"]')].filter(e => e.offsetParent !== null).length, doTopo: !!document.getElementById('buscaTopo'),
          grupos: document.querySelectorAll('#buscaRes .res-grupo').length, mais: !!document.getElementById('buscaEmentas'), sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth }));
        confere(b.u === '/busca' && b.caixas === 1 && !b.doTopo && b.grupos >= 1 && b.mais && !pesado() && b.sobra <= 0, `${L} o botão Buscar leva aos resultados: uma caixa de busca só, nomes sem baixar o índice de proposições`, { ...b, pesado: pesado() });
        await pg.click('#buscaEmentas'); await pg.waitForFunction(() => !document.getElementById('buscaEmentas') && !document.querySelector('#buscaRes .carregando'), null, { timeout: 20000 });
        const b2 = await pg.evaluate(() => ({ ementas: new URLSearchParams(location.search).get('ementas'), mais: !!document.getElementById('buscaEmentas') }));
        confere(pesado() && b2.ementas === '1' && !b2.mais, `${L} as ementas das proposições entram na busca a pedido, com o filtro no endereço`, { ...b2, pesado: pesado() });

        // texto sem sentido não devolve a lista inteira como parecida
        await abrir('/busca?q=zzzzzz');
        const semNada = await pg.evaluate(() => ({ grupos: document.querySelectorAll('#buscaRes .res-grupo').length, frase: (document.querySelector('#buscaRes .vazio') || {}).textContent || '' }));
        confere(!semNada.grupos && semNada.frase.includes('Nada encontrado'), `${L} busca sem sentido diz que nada foi encontrado`, semNada);

        // 3. simuladores: o mesmo cabeçalho, com busca, e a paleta do painel
        for (const rota of ['/coalizoes', '/comissoes']) {
          await abrir(rota);
          const s = await pg.evaluate(() => {
            const larg = document.documentElement.clientWidth, q = s => document.querySelector(s), raiz = getComputedStyle(document.documentElement);
            const vis = e => { if (!e || e.offsetParent === null) return false; const b = e.getBoundingClientRect(); return b.width >= 20 && b.height >= 16 && b.left >= 0 && b.right <= larg + 1; };
            const cor = v => { const d = document.createElement('i'); d.style.color = v; document.body.appendChild(d); const c = getComputedStyle(d).color; d.remove(); return c; };
            return { marca: vis(q('.cs__marca')), nome: (q('.cs__nome') || {}).textContent, selo: vis(q('.cs__selo')), atual: (q('#nav a[aria-current="page"]') || {}).textContent || '', antigo: !!q('.site-nav'),
              menu: vis(q('#menuBt')) || vis(q('.cs-nav__area')), busca: vis(q('#buscaTopo')) || vis(q('#buscaBt')), duasMarcas: vis(q('.co-wrap > .topo .marca')),
              fundo: getComputedStyle(document.body).backgroundColor === cor(raiz.getPropertyValue('--fundo')), titulo: getComputedStyle(q('h1')).color === cor(raiz.getPropertyValue('--ink')),
              sobra: document.documentElement.scrollWidth - larg };
          });
          confere(s.marca && s.nome && s.selo && s.atual && !s.antigo && s.menu && s.busca && !s.duasMarcas && s.fundo && s.titulo && s.sobra <= 0, `${L} ${rota} tem o cabeçalho do painel (marca, menu em “${s.atual}”, busca) e o título na cor do painel`, s);
          // o arquivo único é o que se manda por WhatsApp: tem de chegar inteiro e com nome de página
          const [arq] = await Promise.all([pg.waitForEvent('download', { timeout: 20000 }).catch(() => null), pg.locator('a[download]', { hasText: 'em arquivo único' }).click()]);
          const unico = arq ? { nome: arq.suggestedFilename(), bytes: fs.statSync(await arq.path()).size } : { nome: 'não baixou', bytes: 0 };
          confere(/^\w+_2027\.html$/.test(unico.nome) && unico.bytes > 1e5, `${L} ${rota}: o arquivo único baixa inteiro, com nome terminado em .html`, unico);
          // cada aba: nada sai da tela, nenhuma lista escondida em caixa com rolagem própria, legenda acima do desenho
          const abas = [];
          for (let i = 0, n = await pg.locator('.co-tab').count(); i < n; i++) {
            await pg.locator('.co-tab').nth(i).click(); await pg.waitForTimeout(500);
            const m = await pg.evaluate(() => ({ aba: document.querySelector('.co-tab[aria-selected="true"]').textContent.trim(), sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth,
              escondida: [...document.querySelectorAll('.co-wrap *')].filter(e => e.offsetParent !== null && /auto|scroll/.test(getComputedStyle(e).overflowY) && e.scrollHeight - e.clientHeight > 2).map(e => e.id || e.className),
              legenda: window.echarts ? [...document.querySelectorAll('.co-chart')].filter(e => e.offsetParent !== null).filter(e => { const g = echarts.getInstanceByDom(e); if (!g) return true; const o = g.getOption(), l = o.legend && o.legend[0]; return l && (l.type === 'scroll' || g.getViewOfComponentModel(g.getModel().getComponent('legend')).group.getBoundingRect().height > o.grid[0].top - 8); }).map(e => e.id) : [] }));
            if (w <= 860) Object.assign(m, await pg.evaluate(letraEToque));
            abas.push(m);
          }
          const ruins = abas.filter(a => a.sobra > 0 || a.escondida.length || a.legenda.length || (a.letra || []).length || (a.toque || []).length);
          confere(abas.length === 4 && !ruins.length, `${L} ${rota}: as ${abas.length} abas cabem na tela, com listas inteiras e legenda acima do gráfico${w <= 860 ? ', letra de 13 px e toque de 44 px' : ''}`, ruins);
        }
        await digitar(alvo.erro ? alvo.erro.nome.toLowerCase() : 'pt');
        const ss = await sugestoes();
        confere(ss.n >= 2 && ss.naTela && ss.naFrente, `${L} a busca com sugestões funciona dentro do simulador`, ss);

        // 4. atalhos das páginas longas
        await abrir('/congresso/bancadas');
        await pg.click('.atalhos a[href="#senado-blocos"]'); await pg.waitForTimeout(400);
        const a1 = await pg.evaluate(() => ({ t: Math.round(document.getElementById('senado-blocos').getBoundingClientRect().top), fixo: parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--topo-fixo')), y: Math.round(scrollY), n: document.querySelectorAll('.atalhos a').length }));
        confere(a1.n === 7 && a1.y > 300 && a1.t >= a1.fixo && a1.t <= a1.fixo + 60, `${L} Bancadas: o atalho leva a “Blocos e federações” do Senado, logo abaixo do que fica fixo`, a1);
        // a semana mais cheia do arquivo: no recesso, a de hoje não tem sessão nenhuma
        const cheia = await pg.evaluate(() => fetch('/recortes/pauta.json').then(r => r.json()).then(p => {
          const n = s => { const fim = new Date(Date.parse(s + 'T12:00:00Z') + 6 * 864e5).toISOString().slice(0, 10); return p.eventos.filter(e => e.data >= s && e.data <= fim).length; };
          return p.semanas.map(s => [s, n(s)]).sort((a, b) => b[1] - a[1])[0] || ['', 0]; }));
        await abrir('/congresso/pauta?todos=1&semana=' + cheia[0]);
        const dias = await pg.locator('.dias a').count();
        if (dias) {
          await pg.locator('.dias a').last().click(); await pg.waitForTimeout(400);
          const a2 = await pg.evaluate(() => { const e = document.querySelector(location.hash); return { hash: location.hash, t: e ? Math.round(e.querySelector('h2').getBoundingClientRect().top) : -1, fixo: parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--topo-fixo')), secoes: document.querySelectorAll('#lista > section.bloco').length,
            fim: scrollY + innerHeight >= document.documentElement.scrollHeight - 2, alt: innerHeight }; });
          // o último dia pode ser curto: aí a página chega ao fim antes de o título encostar no alto
          confere(dias === a2.secoes && a2.t >= a2.fixo && (a2.t <= a2.fixo + 80 || (a2.fim && a2.t < a2.alt - 60)), `${L} Pauta: uma coluna por dia com sessão (${dias}), e ela leva ao dia`, { dias, ...a2 });
        } else confere(!cheia[1] && await pg.locator('#lista .vazio').count() === 1, `${L} Pauta: nenhuma sessão no arquivo, e a página diz isso`, { cheia });
        await abrir('/congresso/proposicoes');
        const fase = await pg.evaluate(() => { const b = document.querySelector('#cif .pp[data-fase]'); return { fase: b.dataset.fase, n: b.querySelector('b').textContent.trim() }; });
        await pg.click('#cif .pp[data-fase]'); await pg.waitForTimeout(400);
        const a3 = await pg.evaluate(() => ({ url: new URLSearchParams(location.search).get('fase'), apertado: document.querySelector('#cif .pp[data-fase]').getAttribute('aria-pressed'), contagem: (document.querySelector('#t .contagem') || {}).textContent || '',
          t: Math.round(document.getElementById('t').getBoundingClientRect().top), alt: innerHeight }));
        confere(a3.url === fase.fase && a3.apertado === 'true' && a3.contagem.startsWith(fase.n + ' ') && a3.t < a3.alt, `${L} Proposições: o número da fase “${fase.fase}” filtra a lista (${fase.n}) e a lista fica à vista`, { fase, ...a3 });

        // ----- acabamento
        // os números do alto somam: total = grupos, grupo = fases, e o total é o tamanho da lista sem filtro de fase
        await abrir('/congresso/proposicoes');
        const soma = await pg.evaluate(() => {
          const n = e => +e.textContent.replace(/\D/g, '');
          return { total: n(document.querySelector('#total b')), lista: +(document.querySelector('#t .contagem').textContent.split(' ')[0].replace(/\D/g, '')),
            grupos: [...document.querySelectorAll('#cif [data-grupo]')].map(g => ({ id: g.querySelector('.pp-tit').dataset.fase, n: n(g.querySelector('.pp-tit b')), partes: [...g.querySelectorAll('.pp > b')].map(n) })) };
        });
        const mais = (x, y) => x + y;
        confere(soma.grupos.length === 2 && soma.total === soma.lista && soma.total === soma.grupos.map(g => g.n).reduce(mais, 0) && soma.grupos.every(g => g.partes.length && g.n === g.partes.reduce(mais, 0)),
          `${L} Proposições: os números do alto somam (${soma.total} = ${soma.grupos.map(g => g.n).join(' + ')}, e cada grupo é a soma das suas fases)`, soma);
        await pg.click('#cif [data-grupo="desfecho"] .pp-tit'); await pg.waitForTimeout(400);
        const desf = await pg.evaluate(() => ({ lista: +(document.querySelector('#t .contagem').textContent.split(' ')[0].replace(/\D/g, '')), total: +document.querySelector('#total b').textContent.replace(/\D/g, ''), url: new URLSearchParams(location.search).get('fase') }));
        confere(desf.lista === soma.grupos[1].n && desf.total === soma.total && desf.url === soma.grupos[1].id, `${L} Proposições: o grupo “com desfecho” filtra a lista (${soma.grupos[1].n}) e o total continua ${soma.total}`, desf);
        // situação em caixa normal e órgão por extenso (quando a coleta trouxe o nome)
        await abrir('/congresso/proposicoes');
        const ling = await pg.evaluate(async () => {
          const nomes = (await (await fetch('/recortes/proposicoes.json')).json()).orgaos || {};
          const gritos = [...document.querySelectorAll('#t td small, #t .blk__txt--sec')].map(e => e.textContent.trim()).filter(t => t.length > 12 && /[A-ZÀ-Ý]{5}/.test(t) && t === t.toUpperCase());
          const ops = [...document.querySelectorAll('#f [name=orgao] option')].filter(o => o.value);
          return { gritos: gritos.slice(0, 3), comNome: Object.keys(nomes).length, emSigla: ops.filter(o => nomes[o.value] && !o.textContent.includes(nomes[o.value])).map(o => o.value) };
        });
        confere(!ling.gritos.length && !ling.emSigla.length, `${L} Proposições: situação em caixa normal e órgão por extenso (${ling.comNome} órgãos com nome)`, ling);
        // filtro que não acha nada: uma frase e o atalho que traz a lista de volta, sem tabela vazia nem conta zerada
        for (const rota of ['/congresso/proposicoes?', '/municipios?', '/congresso/votacoes?', '/emendas?aba=emendas&', '/emendas?aba=municipios&']) {
          await abrir(rota + 'q=zzzqqq');
          const ver = () => pg.evaluate(() => { const v = s => [...document.querySelectorAll(s)].filter(e => e.offsetParent), f = v('#total, .frase')[0]; return { frase: f ? f.textContent.trim().slice(0, 70) : '', atalho: v('[data-limpar]').length, linhas: v('#conteudo tbody tr, #conteudo .blk, #conteudo .lc, #conteudo .cel').length, zero: v('#conteudo b').filter(b => /^(R\$ )?0$/.test(b.textContent.trim())).length, q: new URLSearchParams(location.search).get('q') }; });
          const vz = await ver();
          if (vz.atalho === 1) { await pg.click('[data-limpar]'); await pg.waitForTimeout(700); }
          const volta = await ver();
          confere(/^Nenhum/.test(vz.frase) && vz.atalho === 1 && !vz.linhas && !vz.zero && volta.linhas > 5 && !volta.atalho && !volta.q, `${L} ${rota.replace(/[?&]$/, '')}: filtro sem resultado vira uma frase, e “Limpar filtros” traz ${volta.linhas} linhas de volta`, { vz, volta });
        }
        // faixas de cadeiras: a sigla aparece onde cabe, sem sair do segmento nem encostar na vizinha
        await abrir('/congresso/bancadas');
        const fx = await pg.evaluate(() => [...document.querySelectorAll('.faixa')].map(fa => {
          const vis = [...fa.querySelectorAll(':scope > span')].filter(sg => !sg.firstElementChild.hidden);
          const rs = vis.map(sg => ({ r: sg.firstElementChild.getBoundingClientRect(), seg: sg.getBoundingClientRect() }));
          return { partidos: fa.children.length, siglas: vis.length, cabem: rs.every(x => x.r.width > 5 && x.r.right <= x.seg.right + 1), separadas: rs.every((x, k) => !k || x.r.left >= rs[k - 1].r.right),
            // o trecho sem nome é de partido que está na tabela logo abaixo e na leitura em voz alta da faixa
            lida: (fa.getAttribute('aria-label') || '').split(',').length === fa.children.length };
        }));
        confere(fx.length >= 4 && fx.every(x => x.siglas >= 2 && x.cabem && x.separadas && x.lida), `${L} Bancadas: faixas de cadeiras com a sigla onde cabe (${fx.map(x => x.siglas + ' de ' + x.partidos).join(', ')}) e todos os partidos na leitura em voz alta`, fx);
        // o que está em dia não tem cor: fica na cor do texto
        await abrir('/dados');
        const emDia = await pg.evaluate(() => { const e = document.querySelector('.estado.ok, .cifra__n.ok'); const t = document.createElement('span'); t.style.color = 'var(--ink)'; document.body.appendChild(t); const ink = getComputedStyle(t).color; t.remove(); return { tem: !!e, cor: e && getComputedStyle(e).color, ink }; });
        confere(!emDia.tem || emDia.cor === emDia.ink, `${L} Saúde dos dados: o estado em dia fica na cor do texto`, emDia);
        // a falha diz o que houve com o servidor da fonte, também quando ela é lida em muitos pedidos (mensagens de verdade, de dezembro de 2026)
        const MOTIVOS = [['RuntimeError: diários: 16 de 17 sem resposta (aam, aemerj); https://www.diariomunicipal.com.br/aam/: URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: certificate has expired (_ssl.c:1011)>', 'O certificado de segurança do servidor da fonte está vencido.'],
          ['RuntimeError: notícias: 90 de 288 arquivos do GDELT sem resposta; https://data.gdeltproject.org/gdeltv3/gal/20261224150100.gal.json.gz: TimeoutError: timed out', 'O servidor da fonte não respondeu a tempo.'],
          ['FalhaDeColeta: https://aplicacoes.mds.gov.br/sagi/servicos/misocial: RemoteDisconnected: Remote end closed connection without response', 'O servidor da fonte encerrou a conexão sem responder.'],
          ["KeyError: 'dados'", 'O painel não conseguiu ler o que a fonte enviou.']], ditos = [];
        for (const [mensagem] of MOTIVOS) {
          await pg.route('**/recortes/saude.json', async r => { const resp = await r.fetch(), d = await resp.json(); Object.assign(d.fontes.diarios_municipais, { ok: false, mensagem }); await r.fulfill({ response: resp, json: d }); });
          await abrir('/dados');
          ditos.push(await pg.evaluate(() => { const e = document.querySelector('#f-diarios_municipais .erro'); return e && e.offsetParent ? e.textContent.trim() : ''; }));
          await pg.unroute('**/recortes/saude.json');
        }
        confere(MOTIVOS.every(([, frase], i) => ditos[i].startsWith(frase)), `${L} Saúde dos dados: a falha de uma fonte diz o motivo em português, do certificado vencido ao formato que mudou`, ditos);
        // a biblioteca de gráficos só é baixada onde há gráfico
        const n0 = pedidos.length;
        await abrir('/congresso/votacoes');
        await ir(() => pg.locator('#tVot a[href*="votacoes?id="]').first().click());
        await pg.waitForSelector('.placar', { timeout: 15000 }).catch(() => {});
        const placar = await pg.evaluate(() => { const e = document.querySelector('.placar'); return !!e && e.getBoundingClientRect().height > 30; });
        await abrir('/emendas');
        const antes = pedidos.slice(n0).some(u => u.includes('echarts'));
        if (w <= 860) await pg.locator('.rec', { hasText: 'Empenhado por ano' }).click();   // no celular o quadro começa recolhido
        await pg.locator('#gSerie').scrollIntoViewIfNeeded();
        await pg.waitForSelector('#gSerie svg', { timeout: 15000 }).catch(() => {});
        const graf = await pg.evaluate(() => ({ svg: !!document.querySelector('#gSerie svg'), menor: Math.min(...[...document.querySelectorAll('#gSerie svg text')].map(t => parseFloat(getComputedStyle(t).fontSize))) }));
        confere(placar && !antes && pedidos.slice(n0).some(u => u.includes('echarts')) && graf.svg && (w > 860 || graf.menor >= 13), `${L} a biblioteca de gráficos só é baixada quando o gráfico está perto de aparecer, e ele é desenhado`, { placar, antes, ...graf });
        // linha do tempo da ficha: a situação aparece no passo em que muda, sem repetir
        const comTram = await pg.evaluate(async () => { const d = await (await fetch('/recortes/proposicoes.json')).json(); const x = d.proposicoes.find(p => p.tipo === 'MPV' && p.ult_tram && p.orgao); return x ? x.chave : null; });
        if (comTram) {
          await abrir('/proposicao?id=' + comTram);
          if (await pg.locator('#tramTudo').count()) await pg.click('#tramTudo');
          const lt = await pg.evaluate(async id => {
            const p = (await (await fetch(`/recortes/prop/${P.fatia(id)}.json`)).json())[id];
            const sits = [...document.querySelectorAll('.tempo__sit b')].map(e => e.textContent.trim());
            const orgs = [...document.querySelectorAll('.tempo li > small')].map(e => e.textContent.trim());
            return { passos: document.querySelectorAll('.tempo li').length, sits: sits.length, repetida: sits.some((t, k) => k && t === sits[k - 1]), emSigla: orgs.filter(o => (p.orgaos || {})[o]).slice(0, 3), traco: [...document.querySelectorAll('.cifra__n')].some(e => e.textContent.trim() === '—') };
          }, comTram);
          confere(lt.passos > 0 && lt.sits <= lt.passos && !lt.repetida && !lt.emSigla.length && !lt.traco, `${L} ficha de ${comTram}: ${lt.passos} andamentos, a situação aparece ${lt.sits} vez(es), só quando muda, com o órgão por extenso`, lt);
        } else confere(false, `${L} ficha com tramitação`, { erro: 'nenhuma MP do Executivo com tramitação na carteira' });
      } catch (e) { confere(false, `${L} navegação e busca`, { erro: e.message.slice(0, 300) }); }
      await ctx.close();
    }
    if (blocos.includes('atalho')) {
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
    // a página de um projeto: a que espera sanção abre inteira; o número antigo leva à do atual, no endereço e na busca; o veto total
    // diz como está; quem apresentou leva à ficha do senador; e o que só a Câmara decide abre sem o caminho entre as Casas. Os desfechos
    // do veto e a troca de número são conferidos sobre a mesma ficha, com o dado trocado na resposta
    for (const w of so('projeto', [1280, 390])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 900 }, extraHTTPHeaders: extra });
      const pg = await ctx.newPage();
      const L = String(w).padStart(4);
      try {
        await pg.goto(base + '/congresso/prazos?aba=sancao', { waitUntil: 'networkidle', timeout: 60000 });
        const D = await pg.evaluate(async () => {
          const pz = await P.json('prazos.json'), aberta = pz.sancao.find(x => x.chave && !x.resolvido), total = pz.vetos.find(v => v.total && v.materia_vetada);
          let antiga = null;
          for (const k of [...pz.sancao.map(x => x.chave), ...pz.vetos.map(v => v.materia_vetada)]) {
            const p = k && await P.fichaDaProposicao(k), o = p && (p.outros || [])[0];
            if (o) { antiga = [o, p.chave, P.rotProp(o), P.rotProp(p.chave)]; break; }
          }
          const votadas = [...new Set((await P.json('votacoes.json')).votacoes.map(v => v.prop).filter(Boolean))];
          let senador = null;
          for (const k of votadas.slice(0, 120)) {
            const a = ((await P.fichaDaProposicao(k) || {}).autores || [])[0] || {};
            if (/^senado-/.test(a.pid || '')) { senador = [k, a.pid, a.nome]; break; }
          }
          return { sancao: aberta && aberta.chave, total: total && total.materia_vetada, antiga, fatia: total && P.fatia(total.materia_vetada), senador, daCamara: votadas.find(k => /^(REP|SAP|CMC|MSC)-/.test(k)) };
        });
        const le = async id => {
          await pg.goto(base + '/proposicao?id=' + id, { waitUntil: 'networkidle', timeout: 60000 });
          return pg.evaluate(() => { const t = s => ((document.querySelector(s) || {}).textContent || '').trim();
            return { id: new URLSearchParams(location.search).get('id'), h1: t('h1'), de: t('.cabf__de'), autor: (document.querySelector('.cabf__de a[href^="/parlamentar"]') || { search: '' }).search, onde: t('.onde'), atual: t('.passos [aria-current] h3'), passos: [...document.querySelectorAll('.passos h3')].map(e => e.textContent), vazia: !!document.querySelector('#ficha > .vazio') }; });
        };
        if (D.sancao) {
          const s = await le(D.sancao);
          confere(!s.vazia && s.onde === 'À espera de sanção' && s.atual === 'Sanção ou veto' && s.de.length > 20, `${L} projeto à espera de sanção (${D.sancao}): a página abre inteira`, s);
        }
        if (D.antiga) {
          const [velho, novo, rotVelho, rotNovo] = D.antiga, a = await le(velho);
          if (!(await pg.locator('#buscaTopo').isVisible())) await pg.click('#buscaBt');
          await pg.click('#buscaTopo'); await pg.keyboard.type(rotVelho, { delay: 5 });
          const op = await pg.waitForSelector('#csOp0', { timeout: 15000 }).then(e => e.getAttribute('href')).catch(() => null);
          confere(a.id === novo && a.h1 === rotNovo && (a.de.includes(`Antes, ${rotVelho}`) || a.de.includes(`No Senado, ${rotVelho}`)) && op === '/proposicao?id=' + novo, `${L} número antigo (${rotVelho}) leva ao atual (${rotNovo}), no endereço e na busca`, { a, op });
        }
        if (D.senador) {
          const s = await le(D.senador[0]);
          confere(s.autor === '?id=' + D.senador[1] && new RegExp(`d(o senador|a senadora) ${D.senador[2]}`).test(s.de), `${L} projeto de senador (${D.senador[0]}): quem apresentou leva à ficha dele`, s);
        }
        if (D.daCamara) {
          const c = await le(D.daCamara);
          confere(!c.vazia && c.onde && !c.passos.length && !/Senado/.test(c.onde), `${L} o que só a Câmara decide (${D.daCamara}) abre com a situação e sem o caminho entre as Casas`, c);
        }
        if (D.total) {
          const v = await le(D.total);
          confere(v.onde === 'Vetada, à espera do Congresso' && v.atual === 'Congresso vota o veto', `${L} veto total por votar (${D.total}): a página diz que espera o Congresso`, v);
          const com = async troca => {
            await pg.route(`**/recortes/prop/${D.fatia}.json`, async r => { const resp = await r.fetch(), d = await resp.json(); troca(d[D.total]); await r.fulfill({ response: resp, json: d }); });
            const x = await le(D.total);
            await pg.unroute(`**/recortes/prop/${D.fatia}.json`);
            return x;
          };
          const veto = (resultado, fase, sit) => com(p => { p.fase = fase; p.sit = sit; Object.assign(p.veto, { resultado, data: '2026-12-17' }); });
          const caiu = await veto('derrubado', 'Congresso', 'Veto derrubado, à espera da promulgação'), ficou = await veto('mantido', 'Encerrada', 'Veto mantido pelo Congresso'), sem = await veto('prejudicado', 'Encerrada', 'Veto prejudicado, sem votação');
          confere(caiu.onde === 'Veto derrubado, falta promulgar' && caiu.atual === 'Lei' && caiu.passos.includes('Congresso derrubou o veto') && [ficou, sem].every(x => x.onde === 'Vetada' && !x.atual) && ficou.passos.slice(-1)[0] === 'Congresso manteve o veto' && sem.passos.slice(-1)[0] === 'Veto prejudicado',
            `${L} veto total já votado: derrubado espera a promulgação; mantido e prejudicado encerram o caminho`, { caiu, ficou, sem });
          const virou = await com(p => { p.virou = 'PLP-1-2026'; p.fase = 'Encerrada'; p.sit = 'Transformado em nova proposição'; delete p.veto; });
          confere(virou.onde === 'Virou o PLP 1/2026' && virou.passos.slice(-1)[0] === 'Virou o PLP 1/2026', `${L} projeto renumerado pela Câmara: a página diz o número novo`, virou);
        }
      } catch (e) { confere(false, `${L} página do projeto`, { erro: e.message.slice(0, 300) }); }
      await ctx.close();
    }
    // votações juntas por projeto: uma linha por projeto em cada Casa, com o resumo no lugar da ementa e a frase de resultado que a Pauta e O que
    // se votou usam; "mais N votações" abre e fecha as outras; o CSV sai com uma linha por votação; a página da votação traz o nome de uso, o
    // resumo e o caminho para as outras; e a ficha do parlamentar junta do mesmo jeito
    for (const w of so('juntas', [1280, 390])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra, acceptDownloads: true });
      const pg = await ctx.newPage(), L = String(w).padStart(4);
      const linhasCsv = async (onde, colunas) => {   // quantas linhas de dado o arquivo traz e se todas as colunas pedidas estão no cabeçalho
        const [arq] = await Promise.all([pg.waitForEvent('download', { timeout: 20000 }), pg.locator(`${onde} [data-csv]`).click()]);
        const [cab, ...ls] = fs.readFileSync(await arq.path(), 'utf8').split(/\r\n\r\n/)[0].split('\r\n');
        return { n: ls.length, colunas: colunas.every(c => cab.split(';').includes(c)) };
      };
      try {
        await pg.goto(base + '/congresso/votacoes', { waitUntil: 'networkidle', timeout: 60000 });
        const larga = w > 860, inicio = await pg.locator('#tVot tbody tr, #tVot .blk').count();   // no celular a lista começa com 12 linhas e abre as demais de 50 em 50
        if (!larga) await pg.click('#tVot [data-mais]');
        const a = await pg.evaluate(async () => {
          const [d, res] = await Promise.all(['votacoes', 'resumos/votacoes'].map(async n => (await fetch(`/recortes/${n}.json`)).json()));
          const l = t => String(t || '').replace(/\s+/g, ' ').trim().toLowerCase(), g = {}, idDe = x => new URL(x.href).searchParams.get('id');
          d.votacoes.forEach(v => { v.g = v.g ?? v.id; (g[v.g] || (g[v.g] = [])).push(v); });   // a que não é de um projeto (um calendário, uma indicação) fica sozinha na linha
          const tela = [...document.querySelectorAll('#tVot tbody tr, #tVot .blk')].map(x => ({ x, t: l(x.textContent), v: d.votacoes.find(v => v.id === idDe(x.querySelector('a[href*="votacoes?id="]'))) }));
          const erros = tela.filter(({ x, t, v }) => {
            const gr = g[v.g], [cod, frase] = d.passagens[v.g] || [], b = x.querySelector('[data-filhas]'), fim = l(frase).replace(/ em (primeiro|segundo) turno$|^mudanças do senado |^(indicação|parecer) /, '');
            return gr.some(y => (y.k || 0) < (v.k || 0)) || (res[v.prop] ? !t.includes(l(res[v.prop])) : !t.includes('ementa: ')) || (v.ap && !t.includes(l(v.ap)))
              || (/aprovado|rejeitado/.test(cod) && !t.includes(fim)) || (b ? l(b.textContent) !== `mais ${gr.length - 1} ${gr.length === 2 ? 'votação' : 'votações'}` : gr.length > 1);
          }).map(e => [e.v.id, e.t.slice(0, 160)]);
          const com = tela.find(e => g[e.v.g].length > 2), um = tela.find(e => e.v.ap && res[e.v.prop] && g[e.v.g].length > 1);
          return { linhas: tela.length, unicas: new Set(tela.map(e => e.v.g)).size, erros, total: d.votacoes.length, grupos: Object.keys(g).length, conta: document.querySelector('#tVot .contagem').textContent,
            abrir: com && com.v.id, filhas: com && g[com.v.g].length - 1, votacao: um && { id: um.v.id, ap: um.v.ap, resumo: l(res[um.v.prop]), n: g[um.v.g].length } };
        });
        confere(inicio === (larga ? 50 : 12) && a.linhas === (larga ? 50 : 62) && a.unicas === a.linhas && !a.erros.length && a.conta === `${a.total.toLocaleString('pt-BR')} votações nominais, juntadas por projeto`, `${L} votações juntas: ${a.total} votações em ${a.grupos} linhas, cada uma com o resumo, o nome de uso e a frase de resultado do projeto`, { inicio, ...a });
        const abre = pg.locator(`#tVot [data-filhas="${a.abrir}"]`), conta = () => pg.evaluate(() => ({ filhas: document.querySelectorAll('#tVot tr.filha, #tVot .vt--f').length, foco: (document.activeElement.dataset || {}).filhas, sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth }));
        const alto = (await abre.boundingBox()).height;
        await abre.click(); const c1 = { ...await conta(), aberta: await abre.getAttribute('aria-expanded'), txt: await abre.textContent() };
        await abre.click(); const c2 = { ...await conta(), aberta: await abre.getAttribute('aria-expanded') };
        confere(c1.filhas === a.filhas && c1.aberta === 'true' && c1.txt === 'esconder' && c1.foco === a.abrir && c1.sobra <= 0 && c2.filhas === 0 && c2.aberta === 'false' && (w > 860 || alto >= 44), `${L} votações juntas: "mais ${a.filhas} votações" abre e fecha as outras do projeto, com o foco no botão`, { c1, c2, alto });
        const csv = await linhasCsv('#tVot', ['Nome de uso', 'Do que trata', 'Resultado', 'Resultado do projeto na Casa']);
        confere(csv.n === a.total && csv.colunas, `${L} votações juntas: o CSV traz uma linha por votação (${csv.n}), com o nome de uso, do que trata e o resultado do projeto`, csv);
        await pg.goto(base + '/congresso/votacoes?id=' + encodeURIComponent(a.votacao.id), { waitUntil: 'networkidle', timeout: 60000 });
        const v = await pg.evaluate(() => { const t = s => ((document.querySelector(s) || {}).textContent || '').replace(/\s+/g, ' ').trim(), lig = document.querySelector('.cabf__de .liga'); return { ap: t('.cabf__ap'), resumo: t('.cabf__sub').toLowerCase(), ementa: [...document.querySelectorAll('.tit3')].some(x => x.textContent === 'Ementa oficial'), outras: lig && lig.textContent, vai: lig && lig.getAttribute('href') }; });
        confere(v.ap === a.votacao.ap && v.resumo === a.votacao.resumo && v.ementa && /^As \d+ votações d[ao] [A-Z]+ [\d.]+\/\d{4} n[ao] (Câmara|Senado)$/.test(v.outras || '') && +v.outras.match(/\d+/)[0] >= a.votacao.n, `${L} votações juntas: a página de ${a.votacao.id} abre com o nome de uso, o resumo e o caminho para as outras votações do projeto`, { v, esperado: a.votacao });
        await pg.goto(base + '/parlamentar?id=camara-160541&aba=votos', { waitUntil: 'networkidle', timeout: 60000 });
        await pg.waitForSelector('#tVotos .contagem', { timeout: 20000 });
        const p = await pg.evaluate(() => ({ conta: document.querySelector('#tVotos .contagem').textContent, linhas: document.querySelectorAll('#tVotos tbody tr, #tVotos .blk').length, resumos: document.querySelectorAll('#tVotos .dqt').length, mais: document.querySelectorAll('#tVotos [data-filhas]').length }));
        const pc = await linhasCsv('#tVotos', ['Do que trata', 'Descrição', 'Voto']), nv = +(p.conta.match(/^[\d.]+/) || ['0'])[0].replace(/\./g, '');
        confere(/^[\d.]+ votações nominais, juntadas por projeto$/.test(p.conta) && nv > 100 && p.resumos === p.linhas && p.mais > 0 && pc.n === nv && pc.colunas, `${L} votações juntas: a ficha do parlamentar traz o resumo em cada linha e as ${nv} votações no CSV`, { p, pc });
      } catch (e) { confere(false, `${L} votações juntas por projeto`, { erro: e.message.slice(0, 300) }); }
      await ctx.close();
    }
    // voto com o governo por tema: a tabela da aba é refeita aqui da lista de votações (mesmas votações, mesmos votos); o tema leva à lista já
    // filtrada, com a mesma contagem; o período muda a conta e fica no endereço; a ficha do parlamentar e a do partido trazem os mesmos números,
    // e o tema da ficha filtra os votos; proposições, pauta e prazos filtram pelo tema do arquivo; e Bancadas mostra um traço por parlamentar
    for (const w of so('temas', [1280, 390])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra, acceptDownloads: true });
      const pg = await ctx.newPage(), L = String(w).padStart(4), larga = w > 860, vai = r => pg.goto(base + r, { waitUntil: 'networkidle', timeout: 60000 });
      const baixado = async onde => {
        const [arq] = await Promise.all([pg.waitForEvent('download', { timeout: 20000 }), pg.locator(`${onde} [data-csv]`).first().click()]);
        return fs.readFileSync(await arq.path(), 'utf8').replace(/^\ufeff/, '').split(/\r\n\r\n/)[0].split('\r\n').map(l => l.split(';').map(x => x.replace(/^"|"$/g, '')));
      };
      try {
        const [D, V, PP, PRAZOS, PROPS, B, FICHA] = await Promise.all(['temas', 'votacoes', 'votacoes_partidos', 'prazos', 'proposicoes', 'bancadas', 'parlamentar/camara-204534'].map(n => fetch(`${base}/recortes/${n}.json`, { headers: extra }).then(r => r.json())));
        const conta = (casa, ano, tema) => {
          const o = { v: 0, al: 0, t: 0, p: {} };
          V.votacoes.filter(v => v.casa === casa && PP[v.id] && (!ano || v.data.startsWith(ano)) && (!tema || (v.tm || []).includes(+tema))).forEach(v => {
            o.v++;
            Object.entries(PP[v.id]).forEach(([s, [al, t]]) => { const x = o.p[s] || (o.p[s] = [0, 0]); x[0] += al; x[1] += t; o.al += al; o.t += t; });
          });
          return o;
        };
        const p100 = (al, t) => `${Math.round(100 * al / t)}`, br = k => k.toLocaleString('pt-BR');
        const esperados = (casa, ano) => Object.keys(D.temas).filter(t => conta(casa, ano, t).v >= D.minimo[casa][ano ? 1 : 0]);
        const tabela = () => pg.evaluate(() => [...document.querySelectorAll('#tCalor tbody tr, #tCalor .blk')].map(x => {
          const a = x.querySelector('a'), t = x.textContent.replace(/\s+/g, ' '), hc = [...x.querySelectorAll('.hc')];
          return { tema: new URL(a.href).searchParams.get('tema') || '', url: a.getAttribute('href'), v: (x.cells ? x.cells[1].textContent : (t.match(/([\d.]+) votaç/) || [])[1]).replace(/\./g, ''), casa: hc.length ? hc[0].textContent : (x.querySelector('.lc__v').textContent.match(/^(\d+)%/) || [])[1],
            tons: hc.filter(c => c.textContent !== '–' && !c.classList.contains('h' + Math.min(5, 1 + Math.floor((+c.textContent + .5) / 20))) && !c.classList.contains('h' + Math.min(5, 1 + Math.floor((+c.textContent - .5) / 20)))).length };
        }));
        const difere = (ls, casa, ano) => ls.filter(x => { const c = conta(casa, ano, x.tema); return +x.v !== c.v || x.casa !== p100(c.al, c.t) || x.tons; });
        await vai('/congresso/votacoes?aba=temas');
        await pg.waitForSelector('#tCalor .contagem', { timeout: 20000 });
        const a = await tabela(), quais = esperados('camara', '');
        confere(a.length === quais.length + 1 && a[0].tema === '' && quais.every(t => a.some(x => x.tema === t)) && !difere(a, 'camara', '').length, `${L} por tema: ${quais.length} temas da Câmara com ${D.minimo.camara[0]} ou mais votações, com a contagem e a porcentagem refeitas da lista`, { linhas: a.length, difere: difere(a, 'camara', '').slice(0, 3) });
        const [cab, ...ls] = await baixado('#tCalor'), T = conta('camara', '', '');
        const errosCsv = ls.flatMap((l, i) => { const c = conta('camara', '', a[i].tema); return cab.map((k, j) => [k, l[j]]).filter(([k]) => / \(%\)$/.test(k) && !/^Câmara/.test(k)).filter(([k, x]) => { const y = c.p[k.replace(' (%)', '')]; return y ? Math.abs(+x.replace(',', '.') - 100 * y[0] / y[1]) > .051 : x !== ''; }).map(x => [l[0], ...x]); });
        confere(ls.length === a.length && cab.filter(k => / \(%\)$/.test(k)).length === Object.keys(T.p).length + 1 && !errosCsv.length, `${L} por tema: o CSV traz os ${Object.keys(T.p).length} partidos, com a porcentagem de cada um em cada tema igual à da lista`, { linhas: ls.length, erros: errosCsv.slice(0, 4) });
        const um = a[1 + Math.floor(a.length / 2)];
        await pg.locator(`#tCalor a[href*="tema=${um.tema}&"]`).first().click();
        await pg.waitForSelector('#tVot .contagem', { timeout: 20000 });
        const li = await pg.evaluate(() => ({ url: location.search, conta: document.querySelector('#tVot .contagem').textContent, tema: document.querySelector('#fVot [name=tema]').value }));
        confere(li.tema === um.tema && li.conta.startsWith(`${br(+um.v)} `) && /ori=com/.test(li.url), `${L} por tema: o nome do tema abre a lista com as mesmas ${um.v} votações`, { li, um });
        await vai('/congresso/votacoes?aba=temas');
        await pg.waitForSelector('#tCalor .contagem', { timeout: 20000 });
        await pg.selectOption('#fTema [name=casa]', 'senado'); await pg.selectOption('#fTema [name=ano]', '2025');
        await pg.waitForFunction(() => /2025/.test(location.search) && /senado/.test(location.search));
        const s = await tabela(), qs = esperados('senado', '2025');
        await pg.click('#segVot [data-aba="lista"]'); await pg.waitForSelector('#tVot .contagem', { timeout: 20000 });
        const volta = await pg.evaluate(() => [document.querySelector('#fVot [name=casa]').value, document.querySelector('#fVot [name=ano]').value, document.getElementById('vistaTemas').hidden]);
        confere(s.length === qs.length + 1 && !difere(s, 'senado', '2025').length && volta.join() === 'senado,2025,true', `${L} por tema: Senado em 2025, com ${qs.length} temas, e a lista abre com a mesma Casa e o mesmo ano`, { linhas: s.length, qs: qs.length, volta });
        // ficha do parlamentar: os votos dele por tema, refeitos da ficha e da lista
        await vai('/parlamentar?id=camara-204534&aba=votos');
        await pg.waitForSelector('#porTema .dp--t', { timeout: 20000 });
        const lc = V.votacoes.filter(x => x.casa === 'camara'), dele = t => { const o = [0, 0]; lc.forEach((x, i) => { const v = FICHA.votos.v[i]; if ((x.tm || []).includes(t) && 'SN'.includes(x.og || '-') && 'SNAO'.includes(v)) { o[1]++; o[0] += v === x.og; } }); return o; };
        const quadro = () => pg.evaluate(() => [...document.querySelectorAll('#porTema .dp--t')].map(q => [...q.children].slice(1).map(l => ({ tema: (l.querySelector('[data-tema]') || {}).dataset?.tema || new URL(l.querySelector('a').href).searchParams.get('tema'), n: (l.querySelector('.sub') || l.lastElementChild).textContent.replace(/[^\d]/g, ''), x: l.children[2].textContent.replace('%', ''), p: l.children[3].textContent.replace('%', '') }))));
        const q1 = (await quadro())[0], errosP = q1.filter(x => { const [al, t] = dele(+x.tema), c = conta('camara', '', x.tema).p[FICHA.partido]; return +x.n !== t || x.x !== p100(al, t) || x.p !== p100(...c); });
        const metodo = await pg.evaluate(() => [...document.querySelectorAll('details')].map(x => x.textContent.replace(/\s+/g, ' ')).join(' '));
        confere(q1.length === (larga ? 12 : 6) && !errosP.length && metodo.includes(`pelo menos ${D.minimo_pessoa} votos com orientação do governo`), `${L} por tema: a ficha de ${FICHA.nome} traz ${q1.length} temas, com os votos da pessoa e os da bancada, e o mínimo de ${D.minimo_pessoa} votos do arquivo`, { q1: q1.length, erros: errosP.slice(0, 3) });
        const sobre = (await fetch(base + '/sobre', { headers: extra }).then(r => r.text())).replace(/<[^>]+>/g, '');
        confere([`pelo menos ${D.minimo.camara[0]} votações na Câmara e ${D.minimo.senado[0]} no Senado desde 2023, ou ${D.minimo.camara[1]} e ${D.minimo.senado[1]} quando`, `tem pelo menos ${D.minimo_pessoa} votos`, `pelo menos ${B.minimo_votos} votos desde 2023`, `mais de ${Object.keys(D.temas).length} temas`].every(t => sobre.includes(t)), `${L} por tema: os mínimos escritos no método são os do arquivo`, { minimo: D.minimo, pessoa: D.minimo_pessoa, bancada: B.minimo_votos, temas: Object.keys(D.temas).length });
        await pg.locator('#porTema [data-tema]').first().click();
        const nt = lc.filter((x, i) => (x.tm || []).includes(+q1[0].tema) && FICHA.votos.v[i] !== '.').length;
        const f = await pg.evaluate(() => ({ sel: document.getElementById('temaVoto').value, conta: document.querySelector('#tVotos .contagem').textContent, url: new URLSearchParams(location.search).get('tema'), topo: Math.round(document.getElementById('votos').getBoundingClientRect().top) }));
        confere(f.sel === q1[0].tema && f.url === f.sel && f.conta.startsWith(`${br(nt)} `) && f.topo > -40 && f.topo < 300, `${L} por tema: o tema da ficha filtra os votos (${f.conta})`, { f, nt });
        await vai('/partido?sigla=PSD&aba=governo');
        await pg.waitForSelector('#porTema .dp--t', { timeout: 20000 });
        const qp = await quadro(), errosPt = ['camara', 'senado'].flatMap((c, i) => (qp[i] || []).filter(x => { const y = conta(c, '', x.tema); return +x.n !== y.v || x.x !== p100(...y.p.PSD) || x.p !== p100(y.al, y.t); }));
        confere(qp.length === 2 && qp.every(x => x.length > 5) && !errosPt.length, `${L} por tema: a ficha do PSD traz as duas Casas com os números da aba`, { temas: qp.map(x => x.length), erros: errosPt.slice(0, 3) });
        // as listas: o tema mais frequente de cada arquivo
        const maisComum = l => Object.entries(l.flatMap(x => x.tm || []).reduce((o, t) => (o[t] = (o[t] || 0) + 1, o), {})).sort((x, y) => y[1] - x[1])[0][0];
        const tp = maisComum(PROPS.proposicoes), np = PROPS.proposicoes.filter(x => (x.tm || []).includes(+tp)).length;
        await vai(`/congresso/proposicoes?tema=${tp}`);
        await pg.waitForSelector('#t .contagem', { timeout: 20000 });
        const pr = await pg.evaluate(() => [document.querySelector('#t .contagem').textContent, document.querySelector('#f [name=tema]').value]);
        const tz = maisComum([...PRAZOS.vetos, ...PRAZOS.sancao]), nz = ['mpvs', 'sancao', 'vetos', 'outros'].map(k => PRAZOS[k].filter(x => (x.tm || []).includes(+tz)).length);
        await vai('/congresso/prazos?aba=vetos');
        await pg.selectOption('#tema', tz);
        const pz = await pg.evaluate(() => [[...document.querySelectorAll('.segs [data-aba] small')].map(x => +x.textContent.replace('.', '')), new URLSearchParams(location.search).get('tema'), document.querySelector('.segs [aria-pressed="true"]').dataset.aba]);
        confere(pr[0].startsWith(`${br(np)} `) && pr[1] === tp && pz[0].slice(0, 4).join() === nz.join() && pz[1] === tz && pz[2] === 'vetos', `${L} por tema: ${np} proposições e ${nz.join(', ')} prazos com o tema escolhido, como no arquivo`, { pr, np, pz, nz });
        // Bancadas: um traço por deputado com o mínimo de votos, e o maior e o menor de cada partido
        await vai('/congresso/bancadas');
        const bc = await pg.evaluate(() => [...document.querySelectorAll('.dp--f')].map(q => [...q.children].slice(1).map(l => [l.querySelectorAll('path')[0] ? (l.querySelector('path').getAttribute('d').match(/M/g) || []).length : 0, l.lastElementChild.textContent])));
        const emTela = larga ? B.camara.partidos.filter(x => x.faixa).length : Math.min(8, B.camara.partidos.filter(x => x.faixa).length), tracos = B.camara.partidos.map(x => (x.faixa || { v: [] }).v.length);
        confere(bc.length === 2 && bc[0].length === emTela && bc[0].every(([k]) => tracos.includes(k)) && (!larga || bc[0].reduce((x, y) => x + y[0], 0) === tracos.reduce((x, y) => x + y, 0)), `${L} por tema: Bancadas mostra a divergência dentro de ${bc[0].length} partidos da Câmara, um traço por deputado`, { bc: bc[0].slice(0, 3), emTela });
      } catch (e) { confere(false, `${L} voto por tema`, { erro: e.message.slice(0, 300) }); }
      await ctx.close();
    }
    // área Governo: a lista, a soma de cada ano e o CSV refeitos do recorte; a troca de ministro antes da posse, depois dela com o registro ainda
    // velho e com o registro novo, e uma pasta recém-criada sem número nenhum; os pedidos de convocação e as indicações refeitos de cada filtro;
    // a ficha com os números da lista, os anos, os CSV que somam o total e o caminho dos órgãos ligados; e o ministério na lista pessoal
    for (const w of so('governo', [1280, 390])) {
      const opcoes = { viewport: { width: w, height: 844 }, extraHTTPHeaders: extra, acceptDownloads: true }, ctx = await nav.newContext(opcoes);
      const pg = await ctx.newPage(), L = `${String(w).padStart(4)} Governo:`, larga = w > 860, defeitos = [], { recorte, vai, br, sem, num, cento, abreFiltros, lerCsv } = daArea(pg);
      const igual = (x, v) => v == null ? num(x) === null : num(x) !== null && Math.abs(num(x) - v) < .01;
      const lista = (p = pg) => p.evaluate(() => { const l = [...document.querySelectorAll('#t tbody tr, #t .blk')]; return { h2: document.querySelector('#governo h2').textContent.replace(/\s+/g, ' '), conta: document.querySelector('#t .contagem').textContent, linhas: l.map(x => x.querySelector('a[href^="/ministerio"]').textContent), texto: l.map(x => x.textContent.replace(/\s+/g, ' ')), fatos: document.querySelectorAll('.fatos a').length, botoes: document.querySelectorAll('[data-so]').length, sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth, vazio: /undefined|NaN|null|Infinity/.test(document.querySelector('#governo').textContent) }; });
      pg.on('pageerror', e => defeitos.push(String(e)));
      try {
        const [G, C, I] = await Promise.all(['governo', 'governo/convocacoes', 'governo/indicacoes'].map(recorte));
        const soma = (ano, k) => G.pastas.reduce((a, p) => a.map((x, i) => x + (((p[k] || {})[ano] || [])[i] || 0)), [0, 0, 0]);

        // 1. a lista, no ano corrente e em outro
        await vai('/governo'); await pg.waitForSelector('#t .contagem', { timeout: 20000 });
        for (const ano of [G.ano, G.anos[1]]) {
          if (ano !== G.ano) { await pg.click(`#governo [data-ano="${ano}"]`); await pg.waitForFunction(a => new RegExp(`em ${a},`).test(document.querySelector('#governo h2').textContent), ano); }
          const v = await lista(), t = soma(ano, 'orc'), ordem = G.pastas.filter(p => p.orc[ano]).sort((a, b) => b.orc[ano][0] - a.orc[ano][0]).map(p => p.curto), { nome, ls } = await lerCsv('#t [data-csv]');
          const difere = ls.filter(l => { const p = G.pastas.find(x => x.curto === l['Ministério']), o = p && p.orc[ano] || [], e = p && p.em[ano] || [], c = p && p.conv[ano] || []; return !p || l['À frente'] !== ((p.titular || {}).nome || '') || !igual(l['Autorizado (R$)'], o[0]) || !igual(l['Pago no ano (R$)'], o[2]) || !igual(l['Emendas empenhadas (R$)'], e[1]) || !igual(l['Pedidos de convocação'], c[0]) || (ano === G.ano && num(l['Requerimentos à espera de resposta']) !== (p.ric || [0])[0]); });
          confere(v.conta.startsWith(`${G.pastas.length} ministérios`) && v.linhas.length === (larga ? G.pastas.length : 12) && v.linhas.every((x, i) => i >= ordem.length || x === ordem[i]) && v.h2.includes(`em ${ano}, ${cento(t[2], t[0])}% já pagos`) && ls.length === G.pastas.length && !difere.length && nome.startsWith(`ministerios_${ano}`) && !v.sobra && !v.vazio && (ano === G.ano || new URL(pg.url()).searchParams.get('ano') === ano),
            `${L} ${v.linhas.length} ministérios do maior orçamento de ${ano} para o menor, com ${cento(t[2], t[0])}% pagos, e o CSV igual ao recorte`, { ...v, texto: undefined, nome, difere: difere.slice(0, 2) });
        }
        const com = await pg.evaluate(() => [...document.querySelectorAll('.fatos a')].map(a => a.textContent.replace(/\s+/g, ' ')));
        const pedidos = G.pedidos[G.anos[1]], em = soma(G.anos[1], 'em');
        confere(com.some(x => x.includes(`Pedidos de convocação${br(pedidos[0])}em ${br(pedidos[1])} assuntos`)) && com.some(x => /^Emendas empenhadas/.test(x) && x.includes(`${cento(em[2], em[1])}% já pagos`)) && (!G.ind.n || com.some(x => x.startsWith(`Indicações à espera${br(G.ind.espera)}`))), `${L} os números do alto são os do ano escolhido`, com);

        // 2. a troca de ministro
        const trocas = G.pastas.filter(p => p.anuncio && !p.anuncio.fica);
        await vai('/governo?troca=1'); await pg.waitForSelector('#t .contagem', { timeout: 20000 });
        const tr = await lista();
        if (trocas.length && diaDoDado <= G.assume) confere(tr.linhas.length === Math.min(trocas.length, larga ? 60 : 12) && tr.texto.every(x => /, assume /.test(x)) && tr.botoes === 2, `${L} as ${trocas.length} trocas anunciadas dizem quem assume e quando`, tr);
        if (!trocas.length) confere(tr.linhas.length === (larga ? G.pastas.length : 12) && !tr.botoes && !tr.texto.some(x => /, assume |marcada para/.test(x)), `${L} sem troca anunciada, a lista vem inteira e sem o filtro das trocas`, { ...tr, texto: tr.texto.slice(0, 3) });
        // o recorte de cada situação é montado aqui: pessoas e pasta fictícias, com o relógio do navegador no dia certo
        const posse = new Date(Date.parse(diaDoDado) + 5 * 864e5).toISOString().slice(0, 10), modelo = { ...G, assume: posse, anuncios_ate: diaDoDado, novas: [], pastas: G.pastas.map((p, i) => ({ ...p, titular: { nome: `Pessoa ${i}`, desde: '2025-01-01' }, anuncio: i < 3 ? { nome: `Nova Pessoa ${i}`, assume: posse } : null })) };
        const nova = { slug: 'hipoteses', nome: 'Ministério das Hipóteses', curto: 'Hipóteses', sigla: 'MHIP', titular: { nome: 'Caio Suposto', desde: posse, fonte: 'e-Agendas, da Controladoria-Geral da União', data: diaDoDado }, anuncio: null, orc_em: null, orc: {}, livre: {}, em: {}, conv: {}, ind: 0 };
        const depois = { ...modelo, assume: null, anuncios_ate: null, pastas: [...modelo.pastas.map((p, i) => i < 3 ? { ...p, titular: { nome: `Nova Pessoa ${i}`, desde: posse }, anuncio: null } : p), nova] };
        const fichaNova = { ...(await recorte(`governo/${G.pastas[0].slug}`)), assume: null, ...nova, divide: null, ligadas: [], autores: {}, conv: [], nconv: {}, partidos: {}, orgaos: {}, ind: [], temas: [], cn: null, desde: null, antes: null, ric: { grupos: [], anos: {} }, agenda: {}, viagens: {}, ano_ag: null, pub: null };
        const passo = async (virada, dado) => {
          const c = await nav.newContext({ ...opcoes, virada }), p = await c.newPage();
          p.on('pageerror', e => defeitos.push(String(e)));
          await c.route('**/recortes/governo.json*', r => r.fulfill({ json: dado })); await c.route('**/recortes/governo/hipoteses.json*', r => r.fulfill({ json: fichaNova }));
          await vai('/governo', p); await p.waitForSelector('#t .contagem', { timeout: 20000 });
          return { c, p, l: await lista(p) };
        };
        const a1 = await passo(6, modelo); await a1.c.close();
        const a2 = await passo(6, depois); await vai('/ministerio?id=hipoteses', a2.p); await a2.p.waitForSelector('.abas--pg', { state: 'attached', timeout: 20000 });
        const fn = await a2.p.evaluate(() => ({ h1: document.querySelector('h1').textContent, abas: document.querySelectorAll('.abas--pg [role="tab"]').length, texto: document.querySelector('#ficha').textContent.replace(/\s+/g, ' '), sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth }));
        await a2.c.close();
        const marcadas = a1.l.texto.filter(x => /Posse de Nova Pessoa \d marcada para \d\d\/\d\d/.test(x)).length, visiveis = modelo.pastas.slice(0, 3).filter(p => a1.l.linhas.includes(p.curto)).length;
        confere(marcadas === visiveis && !a1.l.texto.some(x => /, assume /.test(x)) && a1.l.botoes === 2, `${L} passada a posse, com o registro ainda velho, a página diz que a posse estava marcada, e não que houve`, { ...a1.l, texto: a1.l.texto.slice(0, 4) });
        confere(!a2.l.botoes && !a2.l.texto.some(x => /marcada para|, assume /.test(x)) && a2.l.conta.startsWith(`${G.pastas.length + 1} ministérios`) && !a2.l.vazio && a2.l.texto.filter(x => /Nova Pessoa \d/.test(x)).length === visiveis && fn.h1 === nova.nome && fn.abas === 1 && /Caio Suposto/.test(fn.texto) && !/undefined|NaN|null|Infinity/.test(fn.texto) && !fn.sobra, `${L} com o registro novo, os nomes trocam sozinhos, e a pasta recém-criada entra na lista e tem ficha`, { l: { ...a2.l, texto: a2.l.texto.slice(0, 4) }, fn: { ...fn, texto: fn.texto.slice(0, 200) } });

        // 3. os pedidos de convocação, com os filtros refeitos aqui
        await vai('/governo'); await pg.click('.cab .abas a[href="/governo?aba=convocacoes"]'); await pg.waitForSelector('#f [name=pasta]', { state: 'attached', timeout: 20000 });
        const ult = Object.keys(C.por_ano).pop(), filtra = f => C.grupos.filter(g => (f.ano === 'todos' || g.a === (f.ano || ult)) && (!f.pasta || (g.p || []).includes(f.pasta))).map(g => g.q.filter(p => (!f.casa || p[0] === f.casa) && (!f.situacao || p[9] === f.situacao) && (!f.partido || p[5] === f.partido) && (!f.q || sem(`${g.s || g.e} ${p[4]} ${p[1]}`).includes(sem(f.q))))).filter(q => q.length);
        const frase = () => pg.evaluate(() => (document.querySelector('#graf .frase') || document.querySelector('#graf')).textContent.replace(/\s+/g, ' ')), dito = async f => { const gs = filtra(f), n = gs.reduce((a, q) => a + q.length, 0), t = await frase(); return [t.startsWith(`${br(n)} pedido`) && t.includes(`em ${br(gs.length)} assunto`), t, n, gs.length]; };
        const chamadas = Object.entries(C.grupos.reduce((m, g) => { (g.p || []).forEach(s => { m[s] = (m[s] || 0) + g.q.length; }); return m; }, {})).sort((x, y) => y[1] - x[1])[0][0], palavra = 'fraude';
        const casos = [await dito({})];
        await abreFiltros(); await pg.selectOption('#f [name=ano]', 'todos'); casos.push(await dito({ ano: 'todos' }));
        await pg.selectOption('#f [name=pasta]', chamadas); casos.push(await dito({ ano: 'todos', pasta: chamadas }));
        const { ls: linhasP, nome: arqC } = await lerCsv('#listaConv [data-csv]'), np = casos[2][2];
        await pg.selectOption('#f [name=casa]', 's'); casos.push(await dito({ ano: 'todos', pasta: chamadas, casa: 's' }));
        await pg.selectOption('#f [name=pasta]', ''); await pg.selectOption('#f [name=casa]', ''); await pg.fill('#f [name=q]', palavra); casos.push(await dito({ ano: 'todos', q: palavra }));
        const uc = await pg.evaluate(() => location.search);
        confere(casos.every(x => x[0]) && casos[2][2] > 10 && casos[4][2] > 0 && linhasP.length === np && arqC.startsWith(`convocacoes_${G.anos[0]}_a_${ult}`) && linhasP.every(l => l['Pedido'] && l['Situação'] && /^https:\/\//.test(l['Página oficial'])) && /aba=convocacoes/.test(uc) && /ano=todos/.test(uc) && /q=fraude/.test(uc), `${L} pedidos de convocação: o ano, a pasta mais chamada, o Senado e a palavra “${palavra}” dão as contas do recorte (${casos.map(x => br(x[2])).join(', ')}), e o CSV traz um pedido por linha`, { casos, csv: linhasP.length, arqC, uc });
        await pg.fill('#f [name=q]', 'zzzz'); const nada = await pg.evaluate(() => [document.getElementById('listaConv').hidden, document.getElementById('graf').textContent]);
        await pg.goBack({ waitUntil: 'networkidle' }).catch(() => {});
        confere(nada[0] && /Nenhum pedido/.test(nada[1]), `${L} filtro sem pedido nenhum diz isso, e a tabela vazia some`, nada);

        // 4. as indicações ao Senado
        await vai('/governo?aba=indicacoes'); await pg.waitForSelector('#decididas .contagem', { timeout: 20000 });
        const esp = I.itens.filter(x => x.sit === 'espera').sort((a, b) => a.data.localeCompare(b.data)), dec = I.itens.filter(x => x.sit !== 'espera'), dias = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 864e5);
        const tempos = dec.filter(x => ['aprovada', 'rejeitada'].includes(x.sit) && x.quando).map(x => dias(x.data, x.quando)).sort((a, b) => a - b), k = tempos.length, meio = k % 2 ? tempos[(k - 1) / 2] : (tempos[k / 2 - 1] + tempos[k / 2]) / 2;
        const ig = await pg.evaluate(() => ({ h2: [...document.querySelectorAll('#governo h2')].map(e => e.textContent.replace(/\s+/g, ' ')), espera: [...document.querySelectorAll('#esperaI tbody tr, #esperaI .blk')].map(e => e.textContent.replace(/\s+/g, ' ')), vazio: /undefined|NaN|Infinity/.test(document.querySelector('#governo').textContent) }));
        await abreFiltros(); await pg.selectOption('#f [name=grupo]', 'embaixada');
        const { ls: linhasI } = await lerCsv('#decididas [data-csv]'), emb = dec.filter(x => x.g === 'embaixada').length;
        confere(ig.h2.includes(esp.length ? `${br(esp.length)} ${esp.length === 1 ? 'indicação espera' : 'indicações esperam'} o Senado` : 'Nenhuma indicação à espera do Senado') && ig.h2.includes(`O Senado leva ${Math.round(meio)} dias para decidir`) && ig.espera.every((x, i) => x.includes(esp[i].nome)) && linhasI.length === emb && /grupo=embaixada/.test(pg.url()) && !ig.vazio, `${L} indicações: ${esp.length} à espera, da mais antiga à mais nova, ${Math.round(meio)} dias na do meio e ${emb} embaixadas já decididas no CSV`, { h2: ig.h2, espera: ig.espera.slice(0, 3), csv: linhasI.length, emb });

        // 5. a ficha: os números da lista, os anos nas duas abas de dinheiro e as partes que somam o total
        const F = await recorte('governo/saude'), daLista = G.pastas.find(p => p.slug === 'saude'), outro = G.anos[1];
        await vai('/ministerio?id=saude'); await pg.waitForSelector('.abas--pg [role="tab"]', { timeout: 20000 });
        const f0 = await pg.evaluate(() => ({ h1: document.querySelector('h1').textContent, texto: document.querySelector('#ficha').textContent.replace(/\s+/g, ' '), abas: [...document.querySelectorAll('.abas--pg [role="tab"]')].map(b => b.id), altura: document.querySelector('[data-ligados]').textContent }));
        await pg.click('[data-ligados]'); await pg.waitForTimeout(300);
        const lig = await pg.evaluate(() => { const d = document.getElementById('ligados'), r = d.getBoundingClientRect(); return { aberto: d.open, n: d.querySelectorAll('li').length, naTela: r.bottom > 0 && r.top < innerHeight }; });
        confere(f0.h1 === F.nome && f0.texto.includes(daLista.titular.nome) && f0.texto.includes(`${cento(F.orc[G.ano].t[2], F.orc[G.ano].t[0])}% já pagos`) && f0.abas.length === (F.pub ? 8 : 7) && lig.aberto && lig.n === F.ligadas.length && lig.naTela && !/undefined|NaN|Infinity/.test(f0.texto), `${L} ficha da Saúde: quem está à frente, os números da lista e os ${F.ligadas.length} órgãos ligados a um toque`, { ...f0, texto: f0.texto.slice(0, 300), lig });
        await pg.click('#aba-orcamento'); await pg.click(`#cOrc [data-ano="${outro}"]`); await pg.waitForFunction(a => document.querySelector('#cOrc h2').textContent.includes(`orçamento de ${a}`), outro);
        const { ls: prog, nome: arqP } = await lerCsv('#cOrc [data-csvq]'), totP = prog.reduce((a, l) => a + num(l['Autorizado (R$)']), 0);
        await pg.click('#aba-emendas'); const h2e = await pg.evaluate(() => document.querySelector('#cEm h2').textContent.replace(/\s+/g, ' ')), { ls: aut } = await lerCsv('#autores [data-csv]'), E = F.em[outro];
        const daEmenda = await recorte('emendas/resumo').catch(() => null);
        confere(Math.abs(totP - F.orc[outro].t[0]) <= prog.length && prog.length === F.orc[outro].prog.length && arqP.startsWith(`programas_saude_${outro}`) && h2e.includes(`${br(E.t[0])} emendas de ${outro}, ${cento(E.t[2], E.t[1])}% já pagos`) && aut.length === E.aut.length && /ano=\d{4}/.test(pg.url()), `${L} ficha da Saúde: os ${prog.length} programas de ${outro} somam o orçamento, e a aba Emendas abre no mesmo ano, com ${aut.length} autores no CSV`, { totP, total: F.orc[outro].t[0], h2e, aut: aut.length, url: pg.url(), arqP, daEmenda: !!daEmenda });
        await pg.click('#aba-convocacoes'); await pg.waitForSelector('#tConv .contagem'); const { ls: conv } = await lerCsv('#tConv [data-csv]'), nc = F.conv.reduce((a, g) => a + g.q.length, 0);
        await pg.click('#aba-congresso'); await pg.waitForSelector('#noTema table, #noTema .tq', { timeout: 20000 });
        const cg = await pg.evaluate(() => ({ h2: document.querySelector('#painel-congresso h2').textContent.replace(/\s+/g, ' '), prazos: document.querySelectorAll('#frente .item').length, vazio: /undefined|NaN|Infinity/.test(document.querySelector('#painel-congresso').textContent), url: location.search, sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth }));
        confere(conv.length === nc && conv.length === Object.values(daLista.conv).reduce((a, x) => a + x[0], 0) && cg.h2.startsWith(F.cn.frente.length ? `${br(F.cn.frente.length)} prazo` : '') && cg.prazos === Math.min(4, F.cn.frente.length) && !cg.vazio && /aba=congresso/.test(cg.url) && !cg.sobra, `${L} ficha da Saúde: ${br(nc)} pedidos de convocação no CSV, os da lista, e ${F.cn.frente.length} prazos do tema no Congresso`, { conv: conv.length, cg });

        // 6. sem orçamento próprio, a ficha diz de onde vem o dinheiro e não abre aba vazia; e o ministério na lista pessoal
        await vai('/ministerio?id=casa-civil'); await pg.waitForSelector('.abas--pg', { state: 'attached', timeout: 20000 });
        const cc = await pg.evaluate(() => ({ abas: [...document.querySelectorAll('.abas--pg [role="tab"]')].map(b => b.id), texto: document.querySelector('#ficha').textContent }));
        await pg.click('.acomp'); await vai('/congresso');
        const naHoje = await pg.evaluate(() => { const a = [...document.querySelectorAll('#hojeLista a[href="/ministerio?id=casa-civil"]')].pop(), it = a && a.closest('li'); return it ? it.textContent.replace(/\s+/g, ' ') : ''; });
        await vai('/'); const naCapa = await pg.evaluate(() => { const a = document.querySelector('#capaItens a[href="/ministerio?id=casa-civil"]'); return a ? a.textContent : ''; });
        confere(!cc.abas.includes('aba-orcamento') && /Não tem orçamento próprio na lei/.test(cc.texto) && /Casa Civil/.test(naHoje) && /Ministério/.test(naHoje) && naHoje.includes(`À frente: ${G.pastas.find(p => p.slug === 'casa-civil').titular.nome}`) && /Casa Civil/.test(naCapa), `${L} a Casa Civil não abre aba de orçamento vazia e, acompanhada, aparece na capa e na lista com quem está à frente`, { cc: cc.abas, naHoje, naCapa });
        confere(!defeitos.length, `${L} nenhum erro nas páginas`, defeitos.slice(0, 4));
      } catch (e) { confere(false, `${L} área inteira`, { erro: e.message.slice(0, 400), defeitos: defeitos.slice(0, 3) }); }
      await ctx.close();
    }
    // requerimentos de informação, reuniões e viagens dos ministros: os totais, os filtros e o CSV refeitos do recorte; na lista dos requerimentos, o
    // que venceu há mais de um ano fica no fim; o ano escolhido vale em todas as abas da ficha; e os números são os mesmos na lista, na ficha e no dossiê
    for (const w of so('ministros', [1280, 390])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra, acceptDownloads: true }), pg = await ctx.newPage(), L = `${String(w).padStart(4)} Ministros:`, larga = w > 860, defeitos = [];
      const { recorte, vai, br, sem, num, cento, abreFiltros, lerCsv } = daArea(pg), dias = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 864e5), maior = l => Object.entries(l.reduce((m, x) => { m[x] = (m[x] || 0) + 1; return m; }, {})).sort((x, y) => y[1] - x[1])[0][0];
      const tela = (alvo = '#governo') => pg.evaluate(a => { const e = document.querySelector(a), liso = x => x ? x.textContent.replace(/\s+/g, ' ').trim() : ''; return { h2: liso(e.querySelector('h2')), fatos: [...e.querySelectorAll('.fatos--k > *')].map(liso), frase: liso(e.querySelector('.frase')), conta: liso(e.querySelector('.contagem')), sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth, vazio: /undefined|NaN|null|Infinity/.test(e.textContent) }; }, alvo);
      // escolhe os filtros, na ordem dada, e devolve o que a tela passou a dizer
      const escolhe = async f => { await abreFiltros(); for (const [k, v] of Object.entries(f)) await (k === 'q' ? pg.fill('#f [name=q]', v) : pg.selectOption(`#f [name=${k}]`, v)); return tela(); };
      const abre = async (aba, onde) => { await vai('/governo?aba=' + aba); await pg.waitForSelector(`${onde} .contagem`, { timeout: 20000 }); };
      pg.on('pageerror', e => defeitos.push(String(e)));
      try {
        const [G, R, F] = await Promise.all(['governo', 'governo/informacoes', 'governo/saude'].map(recorte)), curto = Object.fromEntries(G.pastas.map(p => [p.slug, p.curto]));

        // 1. os requerimentos de informação
        const quando = p => p[9] === 'vencido' && dias(p[10], R.hoje) > 365 ? 'antigo' : p[9], q0 = R.grupos.flatMap(g => g.q), quantos = f => q0.filter(p => quando(p) === f).length, soma = i => Object.values(R.anos).reduce((a, v) => a + v[i], 0), venc = quantos('vencido') + quantos('antigo');
        const pedidos = f => R.grupos.filter(g => !f.pasta || g.p.includes(f.pasta)).map(g => g.q.filter(p => (!f.situacao || quando(p) === f.situacao) && (!f.partido || p[5] === f.partido) && (!f.q || sem(`${p[13] || g.s || g.e} ${p[4]} ${p[1]}`).includes(sem(f.q))))).filter(q => q.length);
        await vai('/governo'); await pg.click('.cab .abas a[href="/governo?aba=requerimentos"]'); await pg.waitForSelector('#listaReq .contagem', { timeout: 20000 });
        const r0 = await tela(), { ls: csvR, nome: arqR } = await lerCsv('#listaReq [data-csv]'), cabeca = new Map(R.grupos.map(g => [g.q[0][1] + g.q[0][0], g.q[0]])), ordem = csvR.map(l => cabeca.get(l['Requerimento'] + (l['Casa'] === 'Senado' ? 's' : 'c'))).filter(Boolean);
        const chave = p => !p[10] ? '3' : (quando(p) === 'antigo' ? '2' : '1') + p[10];
        confere(r0.h2 === `${br(q0.length)} respostas que o Congresso espera dos ministérios, ${br(venc)} com o prazo vencido` && G.ric.join() === [q0.length, venc].join() && [[`Vencidos no último ano${br(quantos('vencido'))}`], [`Vencidos antes disso${br(quantos('antigo'))}`], [`Ainda no prazo${br(quantos('prazo'))}`], [`A caminho${br(soma(5))}`], [`Já respondidos${br(soma(2))}`, br(soma(0))]].every((x, i) => r0.fatos[i].startsWith(x[0]) && (!x[1] || r0.fatos[i].includes(x[1]))) && !r0.sobra && !r0.vazio,
          `${L} ${br(q0.length)} requerimentos à espera, ${br(venc)} vencidos, ${br(quantos('antigo'))} deles há mais de um ano: as contas são as do recorte`, r0);
        confere(csvR.length === q0.length && ordem.length === R.grupos.length && ordem.every((p, i) => !i || chave(ordem[i - 1]) <= chave(p)) && csvR.filter(l => l['Situação'] === 'Prazo vencido').length === venc && csvR.every(l => /^https:\/\//.test(l['Página oficial']) && l['Autor']) && arqR.startsWith('requerimentos_a_espera'),
          `${L} a lista vai do prazo mais perto ao mais longe, com o que venceu há mais de um ano no fim, e o CSV traz um requerimento por linha`, { csv: csvR.length, grupos: ordem.length, fora: ordem.findIndex((p, i) => i && chave(ordem[i - 1]) > chave(p)), arqR });
        const pasta = maior(R.grupos.flatMap(g => g.p.flatMap(s => g.q.map(() => s)))), partido = maior(q0.map(p => p[5]).filter(Boolean)), nome = maior(q0.map(p => p[4])), casos = [];
        for (const f of [{ pasta }, { pasta, situacao: 'vencido' }, { pasta: '', situacao: 'antigo' }, { situacao: '', partido }, { partido: '', q: nome }]) {
          const t = await escolhe(f), eu = await pg.evaluate(() => Object.fromEntries(['pasta', 'situacao', 'partido', 'q'].map(k => [k, document.querySelector('#f').elements[k].value]))), k = pedidos(eu).length;
          casos.push([k > 0 && t.conta === `${br(k)} ${k === 1 ? 'assunto' : 'assuntos'}`, eu, t.conta, k, Object.entries(eu).every(([c, v]) => (new URL(pg.url()).searchParams.get(c) || '') === v)]);
        }
        const nada = await (await escolhe({ q: 'zzzz' }), pg.evaluate(() => [document.querySelector('#t').textContent, document.querySelector('#graf').textContent]));
        await vai('/governo?aba=requerimentos'); await pg.click('.fatos--k a[href*="situacao=vencido"]'); await pg.waitForLoadState('networkidle'); await pg.waitForSelector('#listaReq .contagem');
        const ir = await pg.evaluate(() => [document.querySelector('#f').elements.situacao.value, document.querySelector('#listaReq .contagem').textContent, Math.round(document.querySelector('#listaReq').getBoundingClientRect().top)]);
        confere(casos.every(c => c[0] && c[4]) && /Nenhum requerimento/.test(nada[0]) && !nada[1] && ir[0] === 'vencido' && ir[1].startsWith(br(pedidos({ situacao: 'vencido' }).length)) && Math.abs(ir[2]) < 400, `${L} ministério, prazo, partido e nome filtram os requerimentos (${casos.map(c => br(c[3])).join(', ')} assuntos), o endereço guarda a escolha, e o número do alto leva à lista já filtrada`, { casos, nada, ir });

        // 2. as reuniões com parlamentares
        const anos = Object.keys(G.agenda), ult = anos[anos.length - 1], [A, A0] = await Promise.all([ult, anos[0]].map(a => recorte('governo/agenda/' + a)));
        const reunioes = (D, f) => { const b = sem(f.q || ''), serve = D.quem.map(x => (!f.casa || x[4] === f.casa) && (!f.partido || x[2] === f.partido) && (!f.uf || x[3] === f.uf)), nomes = D.quem.map(x => sem(x[1])), no = l => sem(l[4] || '').includes(b), ls = D.linhas.filter(l => (!f.pasta || l[2] === f.pasta) && l[6].some(i => serve[i]) && (!b || no(l) || l[6].some(i => serve[i] && nomes[i].includes(b)))); return [ls.length, new Set(ls.flatMap(l => l[6].filter(i => serve[i] && (!b || no(l) || nomes[i].includes(b))))).size]; };
        const recebidos = (D, c) => new Set(D.linhas.flatMap(l => l[6]).filter(i => D.quem[i][5] && D.quem[i][4] === c)).size;
        await abre('agenda', '#listaAg');
        const a1 = await tela(), { ls: csvA } = await lerCsv('#listaAg [data-csv]'), mais = pg.locator('#t [data-filhas]').first(), temMais = await mais.count() > 0, conta = () => pg.locator(larga ? '#t tbody tr' : '#t .blk__meta').count();
        const antes = temMais && await conta(), diz = temMais ? +(await mais.textContent()).match(/\d+/)[0] : 0; if (temMais) await mais.click();
        const depois = temMais && await conta();
        confere(a1.h2 === `${br(A.conta[0])} reuniões de ministros com deputados e senadores em ${ult}` && A.linhas.length === A.conta[0] && G.agenda[ult].join() === A.conta.join() && a1.fatos[0].includes(`${cento(A.conta[0], A.conta[2])}%`) && a1.fatos[1].startsWith(`Deputados recebidos${recebidos(A, 'c')}dos ${br(A.casas.c)}`) && a1.fatos[2].startsWith(`Senadores recebidos${recebidos(A, 's')}dos ${br(A.casas.s)}`) && csvA.length === A.conta[0] && csvA.reduce((k, l) => k + l['Parlamentares'].split('; ').length, 0) === A.linhas.reduce((k, l) => k + l[6].length, 0) && depois - antes === diz && !a1.sobra && !a1.vazio,
          `${L} ${br(A.conta[0])} reuniões em ${ult}, com ${recebidos(A, 'c')} deputados e ${recebidos(A, 's')} senadores em exercício; o CSV traz todas, com todos os nomes`, { ...a1, csv: csvA.length, mais: [antes, depois, diz] });
        await pg.click(`#governo [data-ano="${anos[0]}"]`); await pg.waitForFunction(a => document.querySelector('#governo h2').textContent.endsWith('em ' + a), anos[0]);
        const a2 = await tela(), b1 = maior(A0.linhas.flatMap(l => l[6]).map(i => A0.quem[i][2]).filter(Boolean)), n1 = A0.quem[maior(A0.linhas.flatMap(l => l[6]))][1], ditos = [];
        for (const f of [{ partido: b1 }, { casa: 's' }, { partido: '', casa: '', uf: 'BA' }, { uf: '', q: n1 }]) { const t = await escolhe(f), eu = await pg.evaluate(() => Object.fromEntries(['pasta', 'casa', 'partido', 'uf', 'q'].map(k => [k, document.querySelector('#f').elements[k].value]))), [k, p] = reunioes(A0, eu); ditos.push([t.frase === `${br(k)} ${k === 1 ? 'reunião' : 'reuniões'} com ${br(p)} ${p === 1 ? 'parlamentar' : 'parlamentares'}, em ${anos[0]}`, t.frase, k, p]); }
        confere(a2.h2.startsWith(br(A0.conta[0])) && A0.linhas.length === A0.conta[0] && new URL(pg.url()).searchParams.get('ano') === anos[0] && ditos.every(x => x[0]) && ditos[3][2] > 5, `${L} o ano de ${anos[0]} e os filtros de partido, Casa, estado e nome dão as reuniões do recorte (${ditos.map(x => br(x[2])).join(', ')})`, { a2: a2.h2, ditos, url: pg.url() });

        // 3. as viagens a serviço
        const V = await recorte('governo/viagens/' + Object.keys(G.viagens).pop()), ehUf = x => /^[A-Z]{2}$/.test(x || ''), destinos = V.linhas.map(l => [...new Set(l[4].map(x => x[1]).filter(Boolean))]);
        await abre('viagens', '#listaVi');
        const v1 = await tela(), { ls: csvV } = await lerCsv('#listaVi [data-csv]'), gasto = csvV.reduce((k, l) => k + num(l['Custo (R$)']), 0), uf = maior(destinos.flat().filter(ehUf)), pais = maior(destinos.flat().filter(x => !ehUf(x))), idas = [];
        for (const f of [{ uf }, { uf: '', pais }]) { const t = await escolhe(f), k = destinos.filter(d => d.includes(f.pais || f.uf)).length; idas.push([t.frase.startsWith(`${br(k)} ${k === 1 ? 'viagem' : 'viagens'} em ${V.ano},`), t.frase, k]); }
        confere(v1.h2 === `${br(V.conta[0])} viagens de ministros a serviço em ${V.ano}` && V.linhas.length === V.conta[0] && G.viagens[V.ano].join() === V.conta.join() && v1.fatos[0].startsWith(`Estados visitados${V.conta[1]}`) && v1.fatos[1].startsWith(`Países visitados${V.conta[2]}`) && new Set(destinos.flat().filter(x => !ehUf(x))).size === V.conta[2] && csvV.length === V.conta[0] && Math.abs(gasto - V.conta[3]) < 1 && idas.every(x => x[0]) && !v1.sobra && !v1.vazio,
          `${L} ${br(V.conta[0])} viagens em ${V.ano} a ${V.conta[1]} estados e ${V.conta[2]} países; o CSV soma o custo do alto, e estado e país filtram (${idas.map(x => br(x[2])).join(', ')})`, { ...v1, csv: csvV.length, gasto, custo: V.conta[3], idas });

        // 4. a ficha do ministério e o dossiê: os mesmos números, com o ano escolhido valendo em todas as abas
        const esp = F.ric.grupos.reduce((k, g) => k + g.q.length, 0), vs = F.ric.grupos.reduce((k, g) => k + g.q.filter(p => p[9] === 'vencido').length, 0), [k, pess] = F.agenda[ult], [vi] = F.viagens[ult], outro = anos[1];
        await vai('/ministerio?id=saude'); await pg.waitForSelector('.abas--pg [role="tab"]', { timeout: 20000 });
        const s0 = await tela('#ficha');
        await pg.click('#aba-requerimentos'); await pg.waitForSelector('#tReq .contagem'); const s1 = await tela('#painel-requerimentos'), { ls: csvQ } = await lerCsv('#tReq [data-csv]');
        await pg.click('#aba-agenda'); await pg.waitForSelector('#tAg .contagem', { timeout: 20000 }); const s2 = await tela('#cAg'), { ls: csvG } = await lerCsv('#tAg [data-csv]'), { ls: csvI } = await lerCsv('#tVi [data-csv]');
        await pg.click(`#cAg [data-ano="${outro}"]`); await pg.waitForFunction(a => document.querySelector('#cAg h2') && document.querySelector('#cAg h2').textContent.includes('em ' + a), outro);
        const s3 = await tela('#cAg'); await pg.click('#aba-orcamento'); const s4 = await tela('#cOrc'), url = pg.url();
        confere(s0.fatos.length === 3 && s0.fatos[0] === `Requerimentos à espera de resposta${br(esp)}${vs ? `${br(vs)} ${vs === 1 ? 'vencido' : 'vencidos'}` : 'todos no prazo'}` && s0.fatos[1] === `Parlamentares recebidos em ${ult}${br(pess)}em ${br(k)} reuniões` && s0.fatos[2].startsWith(`Viagens a serviço em ${ult}${br(vi)}`) && s1.h2.startsWith(`O Congresso espera ${br(esp)} respostas da pasta`) && csvQ.length === esp && !('Ministério' in csvQ[0])
          && s2.h2 === `${br(k)} reuniões com ${br(pess)} parlamentares em ${ult}` && csvG.length === k && csvI.length === vi && k === A.linhas.filter(l => l[2] === 'saude').length && [s0, s1, s2, s3].every(x => !x.sobra && !x.vazio),
          `${L} ficha da Saúde: ${br(esp)} requerimentos à espera, ${br(k)} reuniões e ${br(vi)} viagens no alto, nas abas e no CSV`, { s0, s1, s2, csv: [csvQ.length, csvG.length, csvI.length] });
        confere(s3.h2.startsWith(`${br(F.agenda[outro][0])} reuniões com ${br(F.agenda[outro][1])} parlamentares`) && s4.h2.includes(`orçamento de ${outro}`) && new URL(url).searchParams.get('ano') === outro, `${L} o ano de ${outro}, escolhido na Agenda, vale também no Orçamento e fica no endereço`, { s3: s3.h2, s4: s4.h2, url });
        // a pasta que trocou de ministro no ano diz quem recebeu; a que não recebeu ninguém não abre lista vazia; e o número de viagens do resumo leva a elas
        const dois = [ult, outro, anos[2]].filter(Boolean), Ds = await Promise.all(dois.map(a => recorte('governo/agenda/' + a))), troca = Ds.flatMap((D, i) => Object.entries(D.linhas.reduce((m, l) => { (m[l[2]] = m[l[2]] || new Set()).add(l[3]); return m; }, {})).filter(x => x[1].size > 1).map(([s, x]) => [s, dois[i], [...x].map(j => D.ministros[j][0])]))[0];
        const semNinguem = G.pastas.map(p => p.slug).find(s => !A.linhas.some(l => l[2] === s) && V.ano === ult && V.linhas.some(l => l[2] === s)), so1 = {};
        if (troca) { await vai(`/ministerio?id=${troca[0]}&aba=agenda&ano=${troca[1]}`); await pg.waitForSelector('#tAg .contagem', { timeout: 20000 }); const { ls } = await lerCsv('#tAg [data-csv]'); so1.troca = [new Set(ls.map(l => l['Ministro'])).size === troca[2].length, !larga || await pg.locator('#tAg th', { hasText: 'Ministro' }).count() === 1]; }
        if (semNinguem) { await vai(`/ministerio?id=${semNinguem}&aba=agenda`); await pg.waitForSelector('#tVi .contagem', { timeout: 20000 }); so1.ninguem = [(await tela('#cAg')).h2 === `Nenhuma reunião com parlamentar em ${ult}`, !await pg.locator('#tAg').count()]; }
        await vai('/ministerio?id=saude#viagens'); await pg.waitForSelector('#tVi .contagem', { timeout: 20000 }); await pg.waitForTimeout(600);
        const onde = await pg.evaluate(() => Math.round(document.getElementById('viagens').getBoundingClientRect().top));
        await vai('/dossie?ministerio=saude'); await pg.waitForSelector('.dossie:not(.d-sonda)', { timeout: 20000 }); const folha = await pg.evaluate(() => document.querySelector('.dossie').textContent.replace(/\s+/g, ' '));
        if (larga) { await pg.setViewportSize({ width: 1440, height: 900 }); await vai('/ministerio?id=saude'); await pg.waitForSelector('.abas--pg [role="tab"]'); so1.notas = [await pg.evaluate(() => !document.querySelector('.abas--pg').classList.contains('abas--so'))]; }
        confere(Object.values(so1).flat().every(Boolean) && onde > -50 && onde < 500 && [`${br(esp)} requerimentos`, `${br(pess)}`, `${br(vi)}`].every(x => folha.includes(x)) && /Com o Congresso/.test(folha), `${L} a pasta que trocou de ministro diz quem recebeu, a que não recebeu ninguém não abre lista vazia, o endereço das viagens leva a elas e o dossiê traz os três números`, { so1, troca, semNinguem, onde, folha: folha.slice(folha.indexOf('Com o Congresso'), folha.indexOf('Com o Congresso') + 220) });
        confere(!defeitos.length, `${L} nenhum erro nas páginas`, defeitos.slice(0, 4));
      } catch (e) { confere(false, `${L} requerimentos, agenda e viagens`, { erro: e.message.slice(0, 400), defeitos: defeitos.slice(0, 3) }); }
      await ctx.close();
    }
    // notícias das agências oficiais: cada tipo de ficha mostra as linhas do recorte com o crédito, a hora e o link do site da agência; lado a lado
    // no computador e em lista no celular; título com sinal de marcação sai como texto; ficha sem notícia não tem o quadro; e o método abre no lugar
    for (const w of so('publicacoes', [1280, 390])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra, acceptDownloads: true }), L = `${String(w).padStart(4)} Publicações:`, larga = w > 860;
      try {
        const pg = await ctx.newPage(), vai = r => pg.goto(base + r, { waitUntil: 'networkidle', timeout: 60000 });
        await vai('/governo'); const link = await pg.$('.cab .abas a[href="/governo?aba=publicacoes"]');
        const D = await pg.evaluate(() => P.json('governo/publicacoes.json').catch(() => null));
        confere(!!link, `${L} a aba está na página Governo`);
        if (!D || !D.itens.length) { await vai('/governo?aba=publicacoes'); confere(D && await pg.isVisible('#governo .vazio'), `${L} sem a fonte nesta coleta, a aba diz que falta`); await ctx.close(); continue; }
        await link.click(); await pg.waitForSelector('.pub', { timeout: 20000 });
        const le = () => pg.evaluate(() => [...document.querySelectorAll('.pub')].filter(x => x.offsetParent).map(li => { const a = li.querySelector('.pub__t'), c = li.querySelector('.pub__c'), i = c.querySelector('img'), r = li.getBoundingClientRect();
          return { t: a.textContent, h: a.getAttribute('href'), c: c.getAttribute('href'), i: i && i.getAttribute('src'), nova: a.target === '_blank' && a.rel.includes('noopener'), x: Math.round(r.left), fim: Math.round(r.right), y: Math.round(r.top) }; }));
        let l = await le(), k = larga ? 24 : 12;
        confere(l.length === Math.min(k, D.itens.length) && l.every((x, i) => x.t === D.itens[i].t && x.h === D.itens[i].u && x.c === x.h && x.nova && (x.i || '') === (D.itens[i].c ? '/recortes/capas/' + D.itens[i].c : '')), `${L} as ${k} mais novas, com título, capa e link para o documento`, l.slice(0, 2));
        confere(l.every(x => x.x >= 0 && x.fim <= w) && (larga ? new Set(l.map(x => x.x)).size >= 4 : new Set(l.map(x => x.x)).size === 1), `${L} ${larga ? 'em grade' : 'em lista'}, dentro da tela`, l.slice(0, 3).map(x => [x.x, x.fim]));
        const vazias = await pg.evaluate(async () => { const is = [...document.querySelectorAll('.pub img')].filter(x => x.offsetParent); for (const i of is) { i.loading = 'eager'; await i.decode().catch(() => 0); } return is.filter(i => !i.naturalWidth || i.clientWidth < 40).length; });
        confere(!vazias, `${L} todas as capas à vista carregam`, vazias);
        if (D.itens.length > k) { await pg.click('.pubs-l [data-abre]'); l = await le(); confere(l.length === Math.min(k + 48, D.itens.length), `${L} “Mostrar mais” traz outras 48`, l.length); }
        // os filtros: contagem igual à do recorte, e a escolha fica no endereço
        const tipo = Object.keys(D.tipos).sort((a, b) => D.itens.filter(x => x.k === b).length - D.itens.filter(x => x.k === a).length)[0], pasta = D.itens.find(x => x.k === tipo).p, abre = async () => { const b = await pg.$('.filtros__bt'); if (b && await b.isVisible() && await b.getAttribute('aria-expanded') === 'false') await b.click(); };
        await abre(); await pg.selectOption('#f [name=tipo]', tipo); await pg.selectOption('#f [name=pasta]', pasta);
        const dois = D.itens.filter(x => x.k === tipo && x.p === pasta).length, conta = await pg.textContent('.pubs-k');
        confere(parseInt(conta.replace(/\D/g, ''), 10) === dois && pg.url().includes('tipo=' + tipo) && pg.url().includes('pasta=' + pasta), `${L} filtro por tipo e ministério conta ${dois} e fica no endereço`, conta);
        const [baixa] = await Promise.all([pg.waitForEvent('download', { timeout: 15000 }), pg.click('.pubs-l [data-csvq]')]), linhas = fs.readFileSync(await baixa.path(), 'utf8').split(/\r\n\r\n/)[0].split('\r\n').length;
        confere(linhas === dois + 1, `${L} o CSV sai com as ${dois} filtradas`, linhas);
        await pg.fill('#f [name=q]', 'zzzz'); confere(await pg.isVisible('.pubs-l .frase'), `${L} busca sem resultado diz que não há`);
        await pg.click('#limpa'); confere(!/tipo=|pasta=|q=/.test(pg.url()) && (await le()).length === Math.min(k, D.itens.length), `${L} “Limpar filtros” volta à lista inteira`);
        // as fichas: a que tem mais, a do Itamaraty e a primeira sem nenhuma, que diz o motivo
        const n = s => D.itens.filter(x => x.p === s).length, todas = Object.keys(D.pastas), cheia = todas.slice().sort((a, b) => n(b) - n(a))[0], vazia = todas.find(s => !n(s));
        for (const s of [...new Set([cheia, 'relacoes-exteriores', vazia].filter(Boolean))]) {
          await vai(`/ministerio?id=${s}&aba=publicacoes`); await pg.waitForSelector('#cPu .q', { timeout: 20000 });
          const v = await pg.evaluate(() => ({ h: document.querySelector('#cPu h2').textContent, n: document.querySelectorAll('#cPu .pub').length, nota: (document.querySelector('#cPu .vazio') || {}).textContent || '', aba: document.querySelector('#aba-publicacoes').getAttribute('aria-selected'), sobra: document.documentElement.scrollWidth - innerWidth }));
          confere(v.aba === 'true' && v.sobra <= 0 && (n(s) ? parseInt(v.h, 10) === n(s) && v.n === Math.min(k, n(s)) : v.nota.length > 40), `${L} a ficha de ${D.pastas[s]} ${n(s) ? `mostra as ${n(s)} dela` : 'diz por que não tem'}`, v);
        }
        await vai('/sobre#publicacoes'); confere(await pg.evaluate(() => { const d = document.getElementById('publicacoes'), r = d.getBoundingClientRect(); return d.open && r.top >= 0 && r.top < innerHeight; }), `${L} o método abre no lugar certo`);
      } catch (e) { confere(false, `${L} publicações dos ministérios`, { erro: e.message.slice(0, 300) }); }
      await ctx.close();
    }
    // o Supremo: a aba soma o recorte, os botões filtram, o CSV traz uma linha por norma; a última etapa da ficha, as cadeiras, os prazos e Hoje dizem o mesmo
    for (const w of so('supremo', [1280, 390])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra, acceptDownloads: true }), pg = await ctx.newPage(), L = `${String(w).padStart(4)} Supremo:`, larga = w > 860, defeitos = [], { recorte, vai, br, num, abreFiltros, lerCsv } = daArea(pg);
      const limpo = `document.documentElement.scrollWidth <= document.documentElement.clientWidth && !/undefined|NaN|null|Infinity/.test(document.querySelector('main').textContent)`;
      pg.on('pageerror', e => defeitos.push(String(e)));
      try {
        const D = await recorte('supremo');
        if (!D.itens.length) {   // o servidor do Senado não respondeu nesta coleta
          await vai('/congresso/supremo'); confere(/não vieram nesta atualização/.test(await pg.textContent('#supremo')), `${L} sem a fonte, a aba diz o que falta`, falharam);
          await vai('/congresso/prazos'); confere(await pg.evaluate(() => document.querySelector('.segs [data-aba="supremo"]').hidden), `${L} sem a fonte, Prazos não abre a parte do Supremo`);
          await ctx.close(); continue;
        }
        const acoes = l => l.reduce((a, j) => a + j.a.length, 0), ano = D.itens.map(j => j.d.slice(0, 4)).sort().pop(), doAno = D.itens.filter(j => j.d.startsWith(ano));
        const le = () => pg.evaluate(l => ({ h2: document.querySelector('#resumo h2').textContent.replace(/\s+/g, ' '), barras: [...document.querySelectorAll('#resumo [data-resultado]')].map(b => [b.dataset.resultado, +b.querySelector('b').textContent.replace('.', ''), b.getAttribute('aria-pressed')]), conta: document.querySelector('#t .contagem').textContent,
          linhas: document.querySelectorAll('#t tbody tr, #t .blk').length, normas: [...document.querySelectorAll('#t tbody tr td:first-child b, #t .blk__tit')].map(x => x.textContent), limpo: eval(l) }), limpo);

        // 1. a aba: o ano mais novo, somado do recorte
        await vai('/congresso/supremo'); await pg.waitForSelector('#t .contagem', { timeout: 20000 });
        const v = await le(), por = k => acoes(doAno.filter(j => j.r === k));
        confere(v.h2 === `Em ${ano}, o Supremo julgou ${br(acoes(doAno))} ações sobre normas federais` && v.barras.reduce((a, x) => a + x[1], 0) === acoes(doAno) && v.barras.every(x => x[1] === por(x[0])) && v.conta.startsWith(`${doAno.length} julgamentos`) && v.linhas === Math.min(doAno.length, larga ? 15 : 8) && v.limpo, `${L} ${acoes(doAno)} ações de ${ano}, em ${doAno.length} julgamentos, repartidas pelo resultado`, v);
        // 2. a barra filtra, marca o botão e vai para a URL; de novo, desfaz
        const [k] = v.barras[0];
        await pg.click(`#resumo [data-resultado="${k}"]`);
        const f1 = await le(), url1 = new URL(pg.url()).searchParams.get('resultado');
        await pg.click(`#resumo [data-resultado="${k}"]`);
        const f2 = await le(), url2 = new URL(pg.url()).searchParams.get('resultado');
        confere(f1.conta.startsWith(`${doAno.filter(j => j.r === k).length} `) && f1.barras[0][2] === 'true' && url1 === k && f2.conta === v.conta && !url2, `${L} a barra “${D.resultados[k]}” filtra a lista e, de novo, desfaz`, { f1, f2, url1, url2 });
        // 3. todos os anos, só as normas feitas desde 2023, com o CSV
        await vai('/congresso/supremo?ano=todos&feita=nova'); await pg.waitForSelector('#t .contagem', { timeout: 20000 });
        const novas = D.itens.filter(j => j.n.some(x => x.y >= 2023)), n = await le(), c = await lerCsv('#t [data-csv]');
        confere(n.h2.startsWith('Desde 2023, o Supremo julgou ' + br(acoes(D.itens))) && n.conta.startsWith(`${novas.length} julgamentos`) && n.normas.every(x => D.itens.some(j => j.n.some(y => y.n === x))) && c.ls.length === novas.reduce((a, j) => a + j.n.length, 0) && c.ls.every(l => l['Texto da decisão'].startsWith('https://') && /^\d{4}-/.test(l['Julgado em'])) && c.nome.startsWith('leis_no_supremo_todos'), `${L} ${novas.length} julgamentos de normas feitas desde 2023, e o CSV com ${c.ls.length} linhas, uma por norma`, { ...n, nome: c.nome, ls: c.ls.length, l0: c.ls[0] });
        // 4. a busca acha pelo número da ação, com e sem ponto, e pela lei
        const alvo = D.itens.find(j => /\d\.\d{3}/.test(j.a[0][0])), num1 = alvo.a[0][0];
        await vai('/congresso/supremo?ano=todos'); await pg.waitForSelector('#t .contagem', { timeout: 20000 }); await abreFiltros();
        const achou = [];
        for (const t of [num1, num1.replace('.', ''), alvo.n[0].n]) { await pg.fill('#f [name=q]', t); await pg.waitForTimeout(150); achou.push((await le()).normas.includes(alvo.n[0].n)); }
        await pg.fill('#f [name=q]', 'zzzz'); await pg.waitForTimeout(150);
        confere(achou.every(Boolean) && /Nenhuma decisão com estes filtros/.test(await pg.textContent('#t')), `${L} a busca acha ${num1} com e sem ponto e pela norma`, achou);
        // 5. as notícias da AGU, na ordem e com o endereço do portal
        const nt = await pg.evaluate(() => [...document.querySelectorAll('#resumo .mch li')].map(li => [li.querySelector('a').textContent, li.querySelector('a').href, li.querySelector('.sub').textContent]));
        confere(nt.length === D.noticias.length && nt.every((x, i) => x[0] === D.noticias[i][1] && x[1].startsWith('https://www.gov.br/agu/') && x[2].startsWith('Advocacia-Geral da União, ')), `${L} ${nt.length} notícias da Advocacia-Geral da União`, nt);

        // 6. a ficha: toda norma ligada a um projeto abre nele a última etapa, com a data e o texto da decisão
        const fichas = [...new Set(D.itens.flatMap(j => j.n.map(x => x.k)).filter(Boolean))];
        for (const id of fichas.slice(0, larga ? 40 : 3)) {
          await vai(`/proposicao?id=${id}`); await pg.waitForSelector('.passos', { timeout: 20000 });
          const js = D.itens.filter(j => j.n.some(x => x.k === id)), s = await pg.evaluate(l => { const li = [...document.querySelectorAll('.passos > li')], u = li[li.length - 1], r = u.getBoundingClientRect(); return { h3: u.querySelector('h3').textContent, t: u.textContent, a: [...u.querySelectorAll('a')].map(a => a.href), w: Math.round(r.width), fim: Math.round(r.right), n: li.length, limpo: eval(l) }; }, limpo);
          const d = js[0].d.split('-').reverse().join('/');
          confere(s.h3 === 'No Supremo' && s.t.includes(d) && s.a.includes(js[0].a[0][1]) && s.w >= 120 && s.fim <= w && s.limpo, `${L} ${id}: “No Supremo” é a última de ${s.n} etapas, com a decisão de ${d}`, s);
        }

        // 7. as cadeiras, na aba Indicações
        const S = (await recorte('governo/indicacoes')).supremo;
        await vai('/governo?aba=indicacoes#supremo'); await pg.waitForSelector('#supremo .cds', { timeout: 20000 });
        const cd = await pg.evaluate(l => { const q = document.getElementById('supremo'), i = [...q.querySelectorAll('.cds i')]; return { n: i.length, vagas: i.filter(x => x.classList.contains('vaga')).length, larg: i.map(x => Math.round(x.getBoundingClientRect().width)), nomes: [...q.querySelectorAll('tbody tr')].map(r => r.textContent.replace(/\s+/g, ' ')), limpo: eval(l) }; }, limpo);
        confere(cd.n === S.total && cd.vagas === S.vagas.length && S.ocupadas + S.vagas.length === S.total && Math.min(...cd.larg) >= 12 && cd.nomes.length === S.nomes.length && S.nomes.every((x, i) => cd.nomes[i].includes(x.n) && (!x.v || cd.nomes[i].includes(`${x.v[0]} a ${x.v[1]}`))) && cd.limpo, `${L} ${S.ocupadas} de ${S.total} cadeiras ocupadas e os ${S.nomes.length} nomes indicados`, cd);

        // 8. os prazos dados ao Congresso
        const Z = (await recorte('prazos')).supremo;
        await vai('/congresso/prazos?aba=supremo'); await pg.waitForSelector('#t .contagem', { timeout: 20000 });
        const pz = await pg.evaluate(l => ({ h2: document.querySelector('#t').closest('.q').querySelector('h2').textContent, conta: document.querySelector('.segs [data-aba="supremo"] small').textContent, texto: [...document.querySelectorAll('#t tbody tr, #t .blk')].map(x => x.textContent.replace(/\s+/g, ' ')), limpo: eval(l) }), limpo), cz = await lerCsv('#t [data-csv]');
        confere(pz.h2.startsWith(`${Z.length} prazos`) && num(pz.conta) === Z.length && pz.texto.length === Z.length && Z.every((x, i) => pz.texto[i].includes(x.s) && pz.texto[i].includes(x.a) && pz.texto[i].includes({ corre: 'Ainda corre', passou: 'Prazo terminado', lei: 'Virou lei' }[x.st])) && cz.ls.length === Z.length && pz.limpo, `${L} os ${Z.length} prazos do Supremo, com o que o Congresso fez`, pz);

        // 9. Hoje: a decisão que saiu no Diário Oficial entra em Novo desde, e sem nenhuma a página diz
        const uma = { d: '2026-12-18', p: diaDoDado, r: 'derrubou', a: [['ADI 7.633', 'https://legis.senado.leg.br/norma/1/publicacao/2']], n: 'Lei 14.784/2023', u: 'Prorroga a desoneração', f: 'Derrubou (art. 1º)', mais: 2 };
        for (const l of [[uma], []]) {
          const p = await ctx.newPage(); p.on('pageerror', e => defeitos.push(String(e)));
          await p.route('**/recortes/hoje.json*', async r => { const x = await r.fetch(), j = await x.json(); await r.fulfill({ response: x, json: { ...j, supremo: l } }); });
          await vai('/congresso', p); await p.waitForFunction(() => document.getElementById('hojeDesde').textContent.length > 5, null, { timeout: 20000 });
          const h = await p.evaluate(() => ({ t: document.getElementById('hojeNovo').textContent.replace(/\s+/g, ' '), d: document.getElementById('hojeDesde').textContent }));
          confere(l.length ? /decisão do Supremo no Diário Oficial/i.test(h.d) && h.t.includes('Lei 14.784/2023') && h.t.includes('Derrubou (art. 1º)') && h.t.includes('com efeito em mais 2 normas') : /decisão do Supremo sobre norma federal/.test(h.d) && !h.t.includes('No Supremo'), `${L} Hoje ${l.length ? 'mostra a decisão publicada' : 'diz que não houve decisão'}`, h);
          await p.close();
        }
        confere(!defeitos.length, `${L} sem erro de programa`, defeitos);
      } catch (e) { confere(false, `${L} as decisões do Supremo`, { erro: e.message.slice(0, 300), defeitos }); }
      await ctx.close();
    }
    for (const w of so('manchetes', [1280, 390])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra }), L = `${String(w).padStart(4)} Manchetes:`, larga = w > 860;
      const tres = [['2026-12-29T09:05', 'Comissão aprova <b>texto</b> & "prazo" de um projeto com título comprido o bastante para ocupar mais de uma linha', 'camara', '1-comissao-aprova'],
        ['2026-12-28T18:40', 'Senado recebe a proposta', 'senado', '2026/12/28/senado-recebe'], ['2026-12-27T07:00', 'Programa começa em janeiro', 'gov', '202612/programa']];
      const sai = [['Agência Câmara, 29/12/2026 09h05', 'https://www.camara.leg.br/noticias/1-comissao-aprova'], ['Agência Senado, 28/12/2026 18h40', 'https://www12.senado.leg.br/noticias/materias/2026/12/28/senado-recebe'],
        ['Agência Gov, 27/12/2026 07h00', 'https://agenciagov.ebc.com.br/noticias/202612/programa']];
      const le = p => p.evaluate(() => { const m = document.querySelector('.mch'); return m && { de: m.parentElement.querySelector('.sub').textContent, sobra: document.documentElement.scrollWidth - innerWidth,
        l: [...m.children].map(li => { const a = li.querySelector('a'), r = li.getBoundingClientRect(); return { t: a.textContent, h: a.href, s: li.querySelector('.sub').textContent, nova: a.target === '_blank' && a.rel.includes('noopener'), x: Math.round(r.left), y: Math.round(r.top + scrollY), w: Math.round(r.width), fim: Math.round(r.right) }; }) }; });
      try {
        const pg = await ctx.newPage(), vai = (r, p = pg) => p.goto(base + r, { waitUntil: 'networkidle', timeout: 60000 });
        await vai('/sobre#manchetes');
        const met = await pg.evaluate(() => { const d = document.getElementById('manchetes'), r = d.getBoundingClientRect(); return [d.open, r.top >= 0 && r.top < innerHeight, d.textContent.includes('até completar um ano')]; });
        confere(met.every(Boolean), `${L} “Como são escolhidas” abre o método no lugar certo`, met);
        const chave = await pg.evaluate(async () => { const pz = await P.json('prazos.json'); return pz.sancao.concat(pz.vetos).map(x => x.chave || x.materia_chave).find(Boolean) || 'PEC-18-2025'; });
        for (const [rota, arq, de] of [['/parlamentar?id=camara-204534', 'parlamentar/', 'que citam'], [`/proposicao?id=${chave}`, 'prop/', 'sobre'], ['/ministerio?id=saude', 'governo/saude', 'da pasta ou sobre ela'], ['/municipio?id=3516200', 'municipio/3516200', 'que citam Franca']]) {
          for (const n of rota.startsWith('/parl') ? [3, 1, 0] : [3]) {
            const p = await ctx.newPage();
            await p.route(`**/recortes/${arq}*`, async r => {
              const x = await r.fetch(), j = await x.json();
              for (const f of arq === 'prop/' ? Object.values(j) : [j]) { delete f.manchetes; if (n) f.manchetes = tres.slice(0, n); }
              await r.fulfill({ response: x, json: j });
            });
            await vai(rota, p); await p.waitForSelector('h1', { timeout: 20000 });
            const v = await le(p), l = v ? v.l : [], certo = l.length === n && l.every((x, i) => x.t === tres[i][1] && x.s === sai[i][0] && x.h === sai[i][1] && x.nova);
            const lugar = l.every((x, i) => x.w > 200 && x.x >= 0 && x.fim <= w && (!i || (larga ? x.y === l[0].y && x.x > l[i - 1].fim : x.x === l[0].x && x.y > l[i - 1].y)));
            confere(certo && lugar && (!v ? !n : v.sobra <= 0 && v.de.startsWith(n > 1 ? 'As três notícias mais novas ' : 'A notícia mais nova ') && v.de.includes(n > 1 ? de : de.replace('citam', 'cita '))), `${L} ${rota.split('?')[0]} ${n ? `mostra ${n} com agência, hora e link, ${larga ? 'lado a lado' : 'em lista'}` : 'sem notícia não abre o quadro'}`, v);
            await p.close();
          }
        }
        // as de verdade: a primeira ficha de parlamentar que tem notícia mostra as mesmas linhas do recorte
        const F = await pg.evaluate(async () => {
          const ids = (await P.json('parlamentares.json')).parlamentares.filter(x => x.ex).map(x => x.id);
          for (let i = 0; i < 160; i += 16) { const l = await Promise.all(ids.slice(i, i + 16).map(k => P.json(`parlamentar/${k}.json`))), x = l.findIndex(f => (f.manchetes || []).length); if (x >= 0) return [ids[i + x], l[x].manchetes]; }
          return null;
        });
        if (F) { await vai(`/parlamentar?id=${F[0]}`); await pg.waitForSelector('.mch', { timeout: 20000 }); }
        const r = F && await le(pg);
        confere(F && r.l.length === F[1].length && r.l.every((x, i) => x.t === F[1][i][1] && x.h.endsWith(encodeURI(decodeURI(F[1][i][3]))) && /^https:\/\/(www\.camara\.leg\.br|www12\.senado\.leg\.br|agencia(gov|brasil)\.ebc\.com\.br)\//.test(x.h)), `${L} a ficha ${F ? F[0] : ''} mostra as ${F ? F[1].length : 0} notícias do dia`, { F, r });
      } catch (e) { confere(false, `${L} notícias das agências oficiais`, { erro: e.message.slice(0, 300) }); }
      await ctx.close();
    }
    // dossiê para imprimir: sai do botão da ficha, cabe em uma página de verdade (o do município, em duas), repete os números da ficha e da
    // base e vira um arquivo que abre sem internet; sem ficha, diz o que falta
    for (const w of so('dossie', [1280, 390])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra, acceptDownloads: true });
      const pg = await ctx.newPage(), L = `${String(w).padStart(4)} dossiê:`, vai = r => pg.goto(base + r, { waitUntil: 'networkidle', timeout: 60000 }), recorte = a => fetch(`${base}/recortes/${a}.json`, { headers: extra }).then(r => r.json());
      const texto = () => pg.evaluate(() => document.querySelector('main').innerText.replace(/\s+/g, ' '));
      try {
        for (const [ficha, folha, tipo, folhas] of [['/estado?uf=PE', 'estado=PE', 'Dossiê de viagem', 1], ['/municipio?id=2611606', 'municipio=2611606', '', 2], ['/ministerio?id=saude', 'ministerio=saude', 'Dossiê de reunião', 1], ['/parlamentar?id=camara-160541', 'parlamentar=camara-160541', 'Dossiê de audiência', 1]]) {
          await vai(ficha);
          const naFicha = await texto(), bt = pg.locator('#acoes a[href^="/dossie?"]'), cx = await bt.boundingBox();
          await Promise.all([pg.waitForURL(/\/dossie\?/, { timeout: 15000 }), bt.click()]);
          await pg.waitForSelector('.dossie:not(.d-sonda)', { timeout: 20000 });
          const d = await pg.evaluate(async () => {
            const fs = [...document.querySelectorAll('.dossie:not(.d-sonda)')], f = fs[0], todos = q => fs.flatMap(x => [...x.querySelectorAll(q)]), liso = e => e.textContent.replace(/\s+/g, ' ').trim(), foto = f.querySelector('img');
            if (foto) await foto.decode().catch(() => {});
            return { url: location.search.slice(1), tipo: liso(f.querySelector('.d-topo')), h1: liso(f.querySelector('h1')), folhas: fs.length, nums: todos('.d-nums b').map(liso), quadros: Math.min(...fs.map(x => [...x.querySelectorAll('.d-q')].filter(q => q.getBoundingClientRect().height > 20).length)), letra: Math.min(...fs.map(x => +x.style.getPropertyValue('--px'))),
              sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth, foto: !foto || foto.naturalWidth > 0, sondas: document.querySelectorAll('.d-sonda').length, vazio: fs.some(x => /undefined|NaN|null|Infinity/.test(liso(x))), fontes: fs.map(x => x.querySelectorAll('.d-fontes').length).join(), fonte: /^Fontes: .+\d\d\/\d\d\/\d{4}/.test(liso(fs[fs.length - 1].querySelector('.d-fontes'))) };
          });
          const paginas = ((await pg.pdf({ preferCSSPageSize: true, printBackground: true })).toString('latin1').match(/\/Type\s*\/Page[^s]/g) || []).length;
          confere(cx && cx.x >= 0 && cx.x + cx.width <= w && d.url === folha && (tipo ? d.tipo.startsWith(tipo) : !/dossiê/i.test(d.tipo)) && d.folhas === folhas && d.fontes === (folhas > 1 ? '0,1' : '1') && d.nums.length >= 1 && d.nums.every(x => naFicha.includes(x)) && d.quadros >= 2 && d.letra >= 10.5 && !d.sobra && d.foto && !d.sondas && !d.vazio && d.fonte && paginas === folhas, `${L} o de ${d.h1} abre pelo botão da ficha, com os mesmos números dela (${d.nums.join(', ')}), em ${folhas > 1 ? 'duas páginas' : 'uma página'} A4`, { ...d, fora: d.nums.filter(x => !naFicha.includes(x)), paginas, botao: cx });
        }
        // o arquivo: a mesma folha, com a letra e a foto dentro, sem pedir nada à rede
        const naTela = await pg.evaluate(() => document.querySelector('.dossie').textContent.replace(/\s+/g, ' ').trim());
        const [arq] = await Promise.all([pg.waitForEvent('download', { timeout: 20000 }), pg.click('#dHtml')]), html = fs.readFileSync(await arq.path(), 'utf8');
        const so1 = await nav.newContext({ viewport: { width: w, height: 844 }, offline: true }), p1 = await so1.newPage(), pedidos = [];
        p1.on('request', r => { if (/^https?:/.test(r.url())) pedidos.push(r.url()); });
        await p1.setContent(html, { waitUntil: 'load' });
        const av = await p1.evaluate(async () => { await document.fonts.ready; const f = document.querySelector('.dossie'), i = f.querySelector('img'); return { texto: f.textContent.replace(/\s+/g, ' ').trim(), letra: [...document.fonts].some(x => /Geist/.test(x.family) && x.status === 'loaded'), foto: !i || i.naturalWidth > 0, sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth, soltos: [...f.querySelectorAll('a[href]')].filter(a => !/^https:\/\//.test(a.getAttribute('href'))).length, titulo: document.title }; });
        await so1.close();
        confere(/^dossie_arthur_lira_\d{4}-\d\d-\d\d\.html$/.test(arq.suggestedFilename()) && av.texto === naTela && av.letra && av.foto && !av.sobra && !av.soltos && !pedidos.length && /^Dossiê de audiência: Arthur Lira/.test(av.titulo), `${L} o arquivo HTML traz a mesma folha e abre sem internet (${Math.round(html.length / 1024)} KB)`, { ...av, texto: av.texto === naTela, nome: arq.suggestedFilename(), pedidos: pedidos.slice(0, 3) });
        // a bancada inteira, com o voto e a emenda de cada um, e os requisitos do CAUC, refeitos da base
        const [uf, ref, dica, est] = await Promise.all(['uf/PE', 'municipios_ref', 'parlamentares_dica', 'estado/PE'].map(recorte)), gov = dica.campos.indexOf('governismo');
        await vai('/dossie?estado=PE'); await pg.waitForSelector('.dossie .d-banc');
        const b = await pg.evaluate(() => ({ l: Object.fromEntries([...document.querySelectorAll('.d-banc tbody a[href^="/parlamentar"]')].map(a => [new URL(a.href).searchParams.get('id'), [...a.closest('tr').querySelectorAll('.d-n')].map(x => x.textContent)])), t: document.querySelector('.dossie').textContent.replace(/\s+/g, ' ') }));
        const difere = uf.banc.filter(x => { const y = b.l[x[0]], g = (dica.itens[x[0]] || [])[gov]; return !y || y[0] !== (g == null ? '–' : `${Math.round(g)}%`) || y[1] !== (x[5] ? (x[5] / 1e6).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) : '–'); });
        confere(uf.banc.length > 20 && Object.keys(b.l).length === uf.banc.length && !difere.length, `${L} a folha de Pernambuco traz os ${uf.banc.length} da bancada, com o voto e as emendas da base`, { n: Object.keys(b.l).length, difere: difere.slice(0, 3).map(x => [x[1], x[5], b.l[x[0]]]) });
        if (ref.cauc) {
          const com = Object.entries(uf.cauc.cidades).filter(x => x[1].length), soma = com.reduce((o, [, cs]) => (cs.forEach(c => { o[c] = (o[c] || 0) + 1; }), o), {}), [id, cs] = com.slice().sort((x, y) => y[1].length - x[1].length)[0], nome = c => ref.cauc.itens[c][0];
          const certo = uf.cauc.com === com.length && Object.entries(uf.cauc.itens).every(([c, v]) => soma[c] === v) && Object.keys(soma).length === Object.keys(uf.cauc.itens).length;
          await vai('/estado?uf=PE&aba=repasses'); const te = await texto();
          await vai(`/municipio?id=${id}&aba=repasses`); const tm = await texto(), daCidade = (await recorte(`municipio/${id}`)).cauc;
          confere(certo && b.t.includes(`${com.length} das ${uf.cauc.n} prefeituras têm requisito fiscal a comprovar`) && te.includes(`${com.length} das ${uf.cauc.n} prefeituras`) && daCidade.join() === cs.join() && cs.every(c => tm.includes(nome(c))) && est.cauc.length === 0 === /Governo do estado: tudo comprovado/.test(b.t), `${L} CAUC: ${com.length} das ${uf.cauc.n} prefeituras de Pernambuco na folha e na ficha; a cidade com mais requisitos lista os ${cs.length}`, { certo, id, cs, falta: cs.filter(c => !tm.includes(nome(c))), est: est.cauc });
        }
        // sem ficha, com o caminho; Brasília é a folha do Distrito Federal; sem nada no endereço, a escolha
        const casos = [];
        for (const r of ['estado=XX', 'municipio=9999999', 'parlamentar=camara-1', 'ministerio=nenhum']) { await vai('/dossie?' + r); casos.push(await pg.evaluate(() => [!document.querySelector('.dossie'), /não encontrado/.test(document.querySelector('main').textContent), !!document.querySelector('main a[href^="/busca"], main a[href="/estados"], main a[href="/governo"]')])); }
        await vai('/dossie?municipio=5300108'); await pg.waitForSelector('.dossie:not(.d-sonda)', { timeout: 20000 });
        const df = await pg.evaluate(() => [location.search, document.querySelector('.dossie h1').textContent]);
        await vai('/dossie');
        const esc = await pg.evaluate(() => [document.querySelectorAll('a[href^="/dossie?estado="]').length, !!document.querySelector('main a[href="/municipios"]'), !!document.querySelector('main a[href="/congresso/bancadas"]'), !!document.querySelector('main a[href="/governo"]')]);
        confere(casos.every(c => c.every(Boolean)) && df.join() === '?estado=DF,Distrito Federal' && esc.join() === '27,true,true,true', `${L} endereço sem ficha diz onde procurar, Brasília abre a folha do Distrito Federal e a página sem nada oferece os 27 estados`, { casos, df, esc });
      } catch (e) { confere(false, `${L} dossiê`, { erro: e.message.slice(0, 300) }); }
      await ctx.close();
    }
    // login: a página entende cada resposta do servidor. admin: desligada, diz o que falta; sem sessão, leva ao login; por dentro, pede, espera, monta o arquivo, corrige o texto e apaga. O servidor é de
    // mentira: o de verdade é conferido em testes/login.js
    for (const w of so('admin', [1280, 390])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra, acceptDownloads: true }), pg = await ctx.newPage(), L = `${String(w).padStart(4)} admin:`, erros = [], id = '11111111-1111-4111-8111-111111111111';
      pg.on('console', m => { if (m.type() === 'error') erros.push(m.text()); }); pg.on('pageerror', e => erros.push(String(e)));
      let sessao = { ligado: false, falta: ['GOOGLE_SERVICE_ACCOUNT_KEY', 'RESEND_API_KEY'] }, eu = { ligado: false }, pedido = null, saiu = 0, segura = null; const mandados = [];
      const texto = '# Em resumo\n\nRecife tem **1.487.526** habitantes [F1].\n\n# Para a conversa\n\n## Água\n\nA obra foi retomada em dezembro de 2026 [E1].\n\n# Quem governa\n\nO prefeito tomou posse em 2025 [F2].\n\n# O que falta saber\n\n- Quem recebe.\n';
      const pronto = { texto, fora: 0, sub: 'Pernambuco.', dia: '2026-12-30', fatos: { F1: { t: 'População: 1.487.526', f: 'IBGE', d: '2026-12-30', u: 'https://exemplo.com/a' }, F2: { t: 'Posse em 2025', f: 'TSE', d: '2026-12-30', u: 'https://exemplo.com/b' } }, achados: [{ c: 'E1', d: '2026-12-22', v: 'Jornal', t: 'Obra retomada', u: 'https://exemplo.com/c', tr: 'a obra foi retomada em dezembro de 2026' }] };
      const agora = () => pg.evaluate(() => new Date(Date.now()).toISOString());   // o relógio do navegador, que o teste acerta pelo dia do dado
      await ctx.route('**/api/admin/**', async r => {
        const q = r.request(), u = new URL(q.url()), m = q.method(), j = x => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(x) });
        if (m === 'POST') mandados.push([u.pathname.split('/').pop(), q.postDataJSON()]);
        if (/sessao$/.test(u.pathname)) return j(u.search ? { leitura: 'chave-de-leitura' } : sessao);
        if (m === 'POST') { pedido = { pedido: id, ...q.postDataJSON(), quando: await agora(), estado: 'pedido', passos: [], sessao: '' }; return j(pedido); }
        if (m === 'DELETE') { pedido = null; return j({ ok: true }); }
        if (u.searchParams.get('texto')) return j(pronto);
        if (pedido) Object.assign(pedido, { estado: 'pronto', pronto: await agora() });
        return j({ pedidos: pedido ? [pedido] : [] });
      });
      // a página ouve que o site está fechado, ou aberto quando o teste pede, seja qual for o config do dia
      await ctx.addInitScript(() => { let p; Object.defineProperty(window, 'PAINEL', { configurable: true, get: () => p, set: v => { p = { ...v, demo: localStorage.getItem('teste:aberto') === 's' }; } }); });
      await ctx.route('**/api/auth/**', async r => {
        const q = r.request(), j = x => r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(x) });
        if (/me$/.test(q.url())) { if (segura) await segura; return j(eu); }
        if (/logout$/.test(q.url())) { saiu++; eu = { ligado: true }; return j({ ok: true }); }
        mandados.push(['request', q.postDataJSON()]); return j({ ok: true, mensagem: 'Se este e-mail estiver na lista de acesso, o link chega em instantes.' });
      });
      const mede = async () => { const x = await pg.evaluate(letraEToque), s = await pg.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth); return [s, ...(w <= 860 ? [...x.letra, ...x.toque] : [])].filter(Boolean); }, medidas = [];
      const abre = async (r, q) => { await pg.goto(base + r, { waitUntil: 'networkidle', timeout: 60000 }); await pg.waitForSelector(q, { timeout: 15000 }); medidas.push(...await mede()); };
      try {
        await abre('/admin', '#admin .msg'); const des = await pg.evaluate(() => document.querySelector('#admin').innerText);
        const dizLogin = async (r, re) => { await abre(r, '#loginMsg .msg'); await pg.waitForFunction(x => new RegExp(x).test(document.querySelector('#loginMsg').textContent), re, { timeout: 8000 }); return pg.evaluate(() => { const c = document.querySelector('#loginEmail'); return { form: c.offsetParent !== null, bt: document.querySelector('#loginBt').textContent }; }); };
        const desl = [await dizLogin('/login', 'está desligado')]; await pg.evaluate(() => localStorage.setItem('teste:aberto', 's')); desl.push(await dizLogin('/login', 'ainda não está ligado'));
        await pg.click('#loginBt'); await pg.waitForURL(u => u.pathname === '/', { timeout: 10000 }); await pg.evaluate(() => localStorage.removeItem('teste:aberto')); eu = { ligado: true };
        const erros5 = []; for (const [k, re] of [['vencido', '7 dias'], ['invalido', 'incompleto'], ['lista', 'não conseguiu ler'], ['fora', 'não está mais'], ['entre', 'Entre para continuar']]) erros5.push((await dizLogin('/login?err=' + k, re)).form);
        await pg.goto(base + '/login?err=entre&next=%2Fmunicipio%3Fid%3D2611606', { waitUntil: 'networkidle' }); await pg.fill('#loginEmail', 'sem arroba'); await pg.click('#loginBt'); const semArroba = await pg.evaluate(() => /e-mail válido/.test(document.querySelector('#loginMsg').textContent) || !document.querySelector('#loginEmail').checkValidity());
        await pg.fill('#loginEmail', ' dona@exemplo.com '); await pg.click('#loginBt'); await pg.waitForSelector('#loginMsg .msg--ok', { timeout: 10000 }); medidas.push(...await mede());
        confere(/ainda não está ligada/.test(des) && /GOOGLE_SERVICE_ACCOUNT_KEY/.test(des) && /RESEND_API_KEY/.test(des) && desl[0].form && !desl[1].form && desl[1].bt === 'Abrir o site' && erros5.every(Boolean) && semArroba && mandados.length === 1 && mandados[0][1].email === 'dona@exemplo.com' && mandados[0][1].next === '/municipio?id=2611606', `${L} desligada, diz o que falta; o login explica cada recusa e manda o link com a página que a pessoa queria`, { des: des.slice(0, 200), desl, erros5, semArroba, mandados });
        // sem sessão, a página admin leva ao login e volta para o mesmo lugar; quem só vê o site lê que não entra aqui; quem saiu da lista sai do site
        sessao = { ligado: true }; await pg.goto(base + '/admin?x=1', { waitUntil: 'networkidle' }); await pg.waitForURL(/\/login/, { timeout: 10000 }); const volta = new URL(pg.url()).searchParams.get('next');
        sessao = { ligado: true, outro: 'leitora@exemplo.com' }; eu = { ligado: true, email: 'leitora@exemplo.com', acesso: 'viewer' }; await abre('/admin', '#admin .msg'); const soVe = await pg.evaluate(() => /leitora@exemplo\.com entra no site, mas não nesta página/.test(document.querySelector('#admin').textContent) && !document.querySelector('#adPede'));
        const cabeca = () => pg.evaluate(() => { const c = [document.querySelector('#conta'), document.querySelector('#contaMenu')].map(x => x.innerHTML); return [/leitora@|dona@/.test(c[0]) && c[0] === c[1], /href="\/admin"/.test(c[0])]; });
        await pg.waitForFunction(() => document.querySelector('#conta').innerHTML, null, { timeout: 8000 }); const v1 = await cabeca(); const jaEntrou = await dizLogin('/login', 'Você já entrou como leitora@exemplo');
        eu = { ligado: true, fora: true }; await pg.goto(base + '/sobre', { waitUntil: 'networkidle' }); await pg.waitForURL(/\/login\?err=fora/, { timeout: 10000 });
        confere(volta === '/admin?x=1' && soVe && v1.join() === 'true,false' && !jaEntrou.form && saiu === 1, `${L} sem sessão, vai ao login e volta; quem não é admin lê isso; quem saiu da lista sai do site`, { volta, soVe, v1, jaEntrou, saiu });
        sessao = { ligado: true, email: 'dona@exemplo.com', tarefa: [], planilha: 'https://docs.google.com/spreadsheets/d/x/edit' }; eu = { ligado: true, email: 'dona@exemplo.com', acesso: 'admin' }; await abre('/admin', '#adQ'); await pg.waitForFunction(() => document.querySelector('#conta').innerHTML, null, { timeout: 8000 }); const v2 = await cabeca();
        await ctx.grantPermissions(['clipboard-read', 'clipboard-write']); await pg.click('#adLeitura'); await pg.waitForSelector('#adChave :is(.msg,input)', { timeout: 8000 }); const chave = await pg.evaluate(async () => ({ copiou: await navigator.clipboard.readText().catch(() => ''), campo: (document.querySelector('#adLe') || {}).value || '', tela: document.querySelector('#adChave').textContent })), folhaAcesso = await pg.getAttribute('.ad-q a[target="_blank"]', 'href');
        confere(v2.join() === 'true,true' && (chave.copiou || chave.campo) === 'chave-de-leitura' && !/chave-de-leitura/.test(chave.tela) && folhaAcesso === sessao.planilha, `${L} o cabeçalho leva o admin à página, que abre a planilha de acesso e copia a chave de leitura`, { v2, chave, folhaAcesso });
        // da segunda página em diante, os dois nascem com ela, sem esperar o servidor, e o menu não anda quando ele responde; o e-mail não fica no navegador
        let solta; segura = new Promise(r => { solta = r; }); await pg.goto(base + '/', { waitUntil: 'domcontentloaded' }); await pg.waitForFunction(() => document.querySelector('#conta').innerHTML, null, { timeout: 8000 });
        const lugar = () => pg.evaluate(() => [[...document.querySelectorAll('#conta :is(a,button)')].map(x => x.textContent).join(), Math.round(document.querySelector('.cs__conta').getBoundingClientRect().left), Math.round(document.querySelector('.cs-nav').getBoundingClientRect().left)].join(' ')), cedo = await lugar(), guardado = await pg.evaluate(() => JSON.stringify({ ...localStorage }));
        solta(); segura = null; await pg.waitForFunction(() => /dona@/.test(document.querySelector('#conta').textContent), null, { timeout: 8000 }); const tarde = await lugar();
        confere(/^Admin,Sair /.test(cedo) && cedo === tarde && !/@/.test(guardado), `${L} “Admin” e “Sair” nascem com a página, e o menu não anda quando o servidor responde`, { cedo, tarde, guardado });
        // com o site aberto, quem entrou vê "Admin" e "Sair" no canto direito da capa (no celular, no fim do menu), e sair deixa a pessoa na capa, sem os dois
        await pg.evaluate(() => localStorage.setItem('teste:aberto', 's')); await pg.goto(base + '/', { waitUntil: 'networkidle' }); await pg.waitForFunction(() => document.querySelector('#conta').innerHTML, null, { timeout: 8000 });
        if (w <= 1010) await pg.click('#menuBt');
        const canto = await pg.evaluate(() => { const c = [...document.querySelectorAll('#conta, #contaMenu')].find(x => x.getBoundingClientRect().width), r = c.getBoundingClientRect(), l = document.querySelector('.cs__linha'), m = l.getBoundingClientRect().right - parseFloat(getComputedStyle(l).paddingRight), y = document.querySelector('.cs__marca').getBoundingClientRect(); return { onde: c.id, itens: [...c.querySelectorAll('a,button')].map(x => x.textContent).join(), folga: Math.round(Math.abs(m - r.right)), mesmaLinha: r.top < y.bottom && r.bottom > y.top }; });
        medidas.push(...await mede()); const antes = saiu; await pg.click(`#${canto.onde} button`); await pg.waitForFunction(() => !document.querySelector('#conta').innerHTML, null, { timeout: 10000 }); await pg.waitForLoadState('networkidle'); const depois = await pg.evaluate(() => [location.pathname, document.querySelector('#conta').innerHTML, document.querySelector('#contaMenu').hidden]);
        confere(canto.itens === 'Admin,Sair' && (w <= 1010 ? canto.onde === 'contaMenu' : canto.onde === 'conta' && canto.folga <= 1 && canto.mesmaLinha) && saiu === antes + 1 && depois.join() === '/,,true', `${L} com o site aberto, “Admin” e “Sair” ficam no alto à direita, e sair deixa a pessoa na capa`, { canto, saiu, depois });
        await pg.evaluate(() => localStorage.removeItem('teste:aberto')); eu = { ligado: true, email: 'dona@exemplo.com', acesso: 'admin' }; await abre('/admin', '#adQ');
        await pg.click('#adVai'); const semAlvo = await pg.evaluate(() => /Escolha primeiro/.test(document.querySelector('#adAviso').textContent));
        await pg.fill('#adQ', 'recife'); await pg.waitForSelector('#adSug [role="option"]', { timeout: 20000 }); const so = await pg.evaluate(() => [...document.querySelectorAll('#adSug .cs__op-tipo')].map(x => x.textContent));
        await pg.press('#adQ', 'Enter'); await pg.waitForSelector('.ad-de'); await pg.fill('#adPede textarea', 'água'); const folha = await pg.getAttribute('#adFolha', 'href');
        await pg.click('#adVai'); await pg.waitForSelector('.ad-anda li.agora', { timeout: 10000 }); medidas.push(...await mede());
        const ped = mandados[mandados.length - 1][1];
        confere(semAlvo && so[0] === 'Município' && so.every(x => /^(Parlamentar|Município|Estado|Ministério)$/.test(x)) && folha === '/dossie?municipio=2611606' && ped.tipo === 'municipio' && ped.id === '2611606' && ped.nome === 'Recife' && ped.assunto === 'água', `${L} a busca só traz o que vira dossiê, e o pedido leva o alvo e o assunto`, { semAlvo, so, folha, ped });
        await pg.waitForSelector('#adDoc', { timeout: 30000 }); await pg.waitForTimeout(600); medidas.push(...await mede());
        const [arq] = await Promise.all([pg.waitForEvent('download', { timeout: 20000 }), pg.click('#adHtml')]), html = fs.readFileSync(await arq.path(), 'utf8');
        const so1 = await nav.newContext({ viewport: { width: w, height: 844 }, offline: true }), p1 = await so1.newPage(); await p1.setContent(html, { waitUntil: 'load' });
        const d = await p1.evaluate(() => { const f = [...document.querySelectorAll('.dossie')], t = document.body.textContent; return { folhas: f.length, sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth, fontes: /exemplo\.com\/c/.test(f[f.length - 1].innerHTML) && f.slice(0, -1).every(x => !x.querySelector('.d-fontes')), codigo: /\[[FE]\d/.test(t), ia: /escrito por IA|inteligência artificial|Claude/i.test(t), dados: document.querySelectorAll('.d-nums').length }; });
        const paginas = ((await p1.pdf({ preferCSSPageSize: true, printBackground: true })).toString('latin1').match(/\/Type\s*\/Page[^s]/g) || []).length; await so1.close();
        confere(/^Dossie_Recife_2026-12-30\.html$/.test(arq.suggestedFilename()) && d.folhas === 4 && paginas === 4 && !d.sobra && d.fontes && !d.codigo && !d.ia && d.dados >= 1, `${L} o dossiê abre sozinho quando fica pronto, em quatro páginas A4, com as fontes na última`, { ...d, paginas, nome: arq.suggestedFilename() });
        // a correção à mão passa pela mesma conferência; apagar pede confirmação
        await pg.click('#adEdita'); medidas.push(...await mede()); await pg.fill('#adTxt', texto.replace('1.487.526', '1.500.000')); await pg.click('#adRefaz'); const barrou = await pg.evaluate(() => /1\.500\.000/.test(document.querySelector('#adEdMsg').textContent));
        await pg.fill('#adTxt', texto.replace('Quem recebe', 'Quem abre a reunião')); await pg.click('#adRefaz'); await pg.waitForFunction(() => { const f = document.querySelector('#adDoc'); return f && /Quem abre a reunião/.test(f.srcdoc); }, null, { timeout: 15000 });
        await pg.reload({ waitUntil: 'networkidle' }); await pg.click('[data-abre]'); await pg.waitForSelector('#adDoc', { timeout: 15000 }); const guardou = await pg.evaluate(() => /Quem abre a reunião/.test(document.querySelector('#adDoc').srcdoc));
        await pg.click('[data-apaga]'); const ainda = !!pedido; await pg.click('[data-apaga]'); await pg.waitForFunction(() => document.querySelector('#adTodos').hidden && document.querySelector('#adPronto').hidden, null, { timeout: 10000 });
        confere(barrou && guardou && ainda && !pedido, `${L} número errado na correção não passa, a certa fica guardada no navegador, e apagar pede confirmação`, { barrou, guardou, ainda, pedido });
        confere(!erros.length && !medidas.length, `${L} sem erro no console, sem rolagem horizontal e com letra e toque no tamanho`, { erros: erros.slice(0, 4), medidas: medidas.slice(0, 8) });
      } catch (e) { confere(false, `${L} admin`, { erro: e.message.slice(0, 300), erros: erros.slice(0, 4), tela: await pg.evaluate(() => document.querySelector('#admin').innerText.slice(-600)).catch(() => '') }); }
      await ctx.close();
    }
    // resumo das proposições: no computador, a dica abre com o cursor parado e com o foco do teclado; no celular, o
    // botão Resumo abre a folha na base da tela; na ficha, o resumo curto está no alto, o longo em "Em detalhe", com a fonte e a ementa oficial
    for (const w of so('resumo', [1280, 390])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra });
      const pg = await ctx.newPage();
      const L = String(w).padStart(4);
      try {
        await pg.goto(base + '/congresso/proposicoes', { waitUntil: 'networkidle', timeout: 60000 });
        if (w <= 860) await pg.waitForSelector('.resumo-bt', { state: 'visible', timeout: 15000 });
        await pg.waitForTimeout(400);
        const alvo = await pg.evaluate(async celular => {
          const d = (await (await fetch('/recortes/resumos/dicas.json')).json()).itens;
          const idDe = a => new URL(a.href).searchParams.get('id');
          const a = celular
            ? [...document.querySelectorAll('.resumo-bt')].map(b => b.previousElementSibling).find(x => x && x.getBoundingClientRect().width > 0)
            : [...document.querySelectorAll('#conteudo a[href^="/proposicao?id="]')].find(x => d[idDe(x)] && x.getBoundingClientRect().width > 0);
          if (!a) return null;
          a.setAttribute('data-teste-resumo', '1');
          return { k: idDe(a), dica: (d[idDe(a)] || [])[0], n: Object.keys(d).length };
        }, w <= 860);
        if (!alvo || !alvo.dica) confere(false, `${L} resumo: a carteira tem proposição com resumo`, alvo);
        else if (w > 860) {
          const a = pg.locator('[data-teste-resumo]');
          await a.scrollIntoViewIfNeeded();
          const mede = () => pg.evaluate(() => {
            const e = document.getElementById('dicaProp');
            if (!e || e.hidden) return { aberta: false };
            const r = e.getBoundingClientRect();
            return { aberta: true, texto: e.querySelector('.dica__txt').textContent, selo: (e.querySelector('.dica__selo') || {}).textContent, dentro: r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight, descrito: document.querySelector('[data-teste-resumo]').getAttribute('aria-describedby') === 'dicaProp' };
          });
          await a.hover(); await pg.waitForTimeout(800);
          const m1 = await mede();
          confere(m1.aberta && liso(m1.texto) === liso(alvo.dica) && SELO_RESUMO.test(m1.selo) && m1.dentro && m1.descrito, `${L} resumo: o cursor parado sobre ${alvo.k} abre a dica com o resumo, a fonte e a data, dentro da tela (${alvo.n} resumos publicados)`, m1);
          await pg.mouse.move(2, 400); await pg.waitForTimeout(200);
          const m2 = await mede();
          confere(!m2.aberta, `${L} resumo: a dica fecha quando o cursor sai`, m2);
          await a.focus(); await pg.waitForTimeout(800);
          const m3 = await mede();
          await pg.keyboard.press('Escape'); await pg.waitForTimeout(150);
          const m4 = await mede();
          confere(m3.aberta && liso(m3.texto) === liso(alvo.dica) && !m4.aberta, `${L} resumo: o foco do teclado abre a dica e Esc fecha`, { m3, m4 });
        } else {
          const b = pg.locator('[data-teste-resumo] + .resumo-bt');
          await b.scrollIntoViewIfNeeded();
          const bt = await b.evaluate(e => { const r = e.getBoundingClientRect(); return { dentro: r.left >= 0 && r.right <= document.documentElement.clientWidth, letra: parseFloat(getComputedStyle(e).fontSize) }; });
          await b.click(); await pg.waitForTimeout(300);
          const f = await pg.evaluate(() => {
            const e = document.querySelector('.folha');
            if (!e || e.hidden) return { aberta: false };
            const r = e.getBoundingClientRect(), ab = e.querySelector('a.bt');
            return { aberta: true, texto: e.querySelector('.folha__txt').textContent, selo: (e.querySelector('.dica__selo') || {}).textContent, dentro: r.left >= 0 && r.right <= document.documentElement.clientWidth + 1 && r.bottom <= innerHeight + 1, ficha: ab && ab.getAttribute('href'), alturas: [...e.querySelectorAll('.bt')].map(x => Math.round(x.getBoundingClientRect().height)), letra: Math.min(...[...e.querySelectorAll('p')].map(x => parseFloat(getComputedStyle(x).fontSize))), sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth };
          });
          confere(bt.dentro && bt.letra >= 13 && f.aberta && liso(f.texto) === liso(alvo.dica) && SELO_RESUMO.test(f.selo) && f.dentro && f.ficha === '/proposicao?id=' + encodeURIComponent(alvo.k) && f.alturas.length === 2 && f.alturas.every(h => h >= 44) && f.letra >= 13 && f.sobra <= 0, `${L} resumo: o botão Resumo de ${alvo.k} abre a folha com o resumo, a fonte, a data e o caminho da ficha`, { bt, f });
          await pg.click('.folha [data-fechar]'); await pg.waitForTimeout(150);
          const g = await pg.evaluate(() => ({ fechada: document.querySelector('.folha').hidden, foco: !!document.activeElement && document.activeElement.classList.contains('resumo-bt') }));
          confere(g.fechada && g.foco, `${L} resumo: Fechar recolhe a folha e devolve o foco ao botão`, g);
        }
        if (alvo && alvo.dica) {
          await pg.goto(base + '/proposicao?id=' + encodeURIComponent(alvo.k), { waitUntil: 'networkidle', timeout: 60000 });
          await pg.waitForTimeout(300);
          const fi = await pg.evaluate(async k => {
            const r = (await (await fetch(`/recortes/resumos/${parseInt(k.split('-')[1], 10) % P.CFG.resumos.fatias}.json`)).json())[k];
            const e = document.getElementById('emPoucas'), t = e && e.querySelector('.em-poucas'), l = x => x.replace(/\s+/g, ' ').trim(), alto = document.querySelector('.cabf__sub');
            return { visivel: !!e && !e.hidden && e.getBoundingClientRect().height > 20, igual: !!r && !!alto && l(alto.textContent) === l(r.dica) && (r.ficha === r.dica ? !t : !!t && l(t.textContent) === l(r.ficha)), ementa: !!e && /^Ementa oficial: .{10}/.test(l((e.querySelector('.emenof') || {}).textContent || '')), fonte: !!e && /^Fonte: texto[^,]*, lido em \d\d\/\d\d\/\d{4}\.$/.test(((e.querySelector('.fonte') || {}).textContent || '').trim()) && !!e.querySelector('.fonte a[href^="http"]') };
          }, alvo.k);
          confere(fi.visivel && fi.igual && fi.fonte && fi.ementa, `${L} resumo: a ficha de ${alvo.k} traz o resumo no alto e, em "Em detalhe", o texto longo, o link do texto oficial e a ementa`, fi);
        }
      } catch (e) { confere(false, `${L} resumo das proposições`, { erro: e.message.slice(0, 300) }); }
      await ctx.close();
    }
    // ficha do parlamentar: números do alto com a mediana da Casa (a mesma de parlamentares.json), os dois gráficos
    // desenhados, os filtros de voto (contra o Governo, contra a maioria do partido) só com as linhas do filtro e na URL,
    // e o desfecho das autorias somando o total e filtrando a lista. No celular, os números ficam dois a dois
    for (const w of so('parlamentar', [1280, 390])) {
      const L = String(w);
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra });
      const pg = await ctx.newPage();
      try {
        // um deputado em exercício com muitas autorias, para o desfecho ter mais de um grupo (o primeiro em ordem alfabética)
        await pg.goto(base + '/sobre', { waitUntil: 'networkidle', timeout: 60000 });
        const id = await pg.evaluate(async () => ((await (await fetch('/recortes/parlamentares.json')).json()).parlamentares
          .find(x => x.casa === 'camara' && x.ex && x.na >= 20 && x.nv >= 100 && x.nr) || {}).id);
        // as posições e o histórico abrem o Resumo; a nuvem dos colegas e os trimestres ficam na aba Votos
        await pg.goto(base + '/parlamentar?id=' + id, { waitUntil: 'networkidle', timeout: 60000 });
        await pg.waitForTimeout(500);
        const alto = await pg.evaluate(async id => {
          const [f, idx] = await Promise.all([fetch(`/recortes/parlamentar/${id}.json`).then(r => r.json()), fetch('/recortes/parlamentares.json').then(r => r.json())]);
          const fmt = v => v.toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '%', min = idx.minimo_votos;
          const cif = [...document.querySelectorAll('#ficha .regs > div')], caixas = cif.map(c => c.getBoundingClientRect());
          // a posição entre os colegas em exercício, refeita aqui a partir da base
          const colegas = idx.parlamentares.filter(x => x.casa === f.casa && x.ex && x.id !== id);
          const pos = (k, kn, v) => { const l = colegas.filter(x => x[k] != null && (x[kn] || 0) >= min); return `${1 + l.filter(x => x[k] > v).length}º entre ${l.length + 1} deputados`; };
          const bate = (c, v, k, kn) => !!c && c.querySelector('strong').textContent === fmt(v) && c.querySelector('.sub').textContent.startsWith(pos(k, kn, v)) && !!c.querySelector('svg, i');
          return {
            cifras: cif.length, gov: bate(cif[0], f.governismo.taxa, 'gov', 'nv'), fid: bate(cif[1], f.fidelidade.taxa, 'fid', 'nf'), par: bate(cif[2], f.participacao.taxa, 'par', 'np'),
            dentro: caixas.every(b => b.left >= 0 && b.right <= innerWidth + 1 && b.width > 0),
            doisAdois: caixas.length > 1 && Math.abs(caixas[0].top - caixas[1].top) < 2,
            fileiras: new Set([...document.querySelectorAll('.elei__cols > div')].filter(e => e.offsetParent).map(e => Math.round(e.getBoundingClientRect().top))).size,
            cargos: document.querySelectorAll('#ficha .traj li').length, naBase: ((f.trajetoria || {}).c || []).length,
            nContra: f.n_votos_contra_governo, nPartido: f.n_votos_contra_partido, desf: f.desfecho, total: f.n_autorias, rel: f.relatorias_n,
          };
        }, id);
        await pg.goto(base + '/parlamentar?id=' + id + '&aba=votos', { waitUntil: 'networkidle', timeout: 60000 });
        await pg.waitForTimeout(500);
        const a = Object.assign(alto, await pg.evaluate(() => {
          const alt = s => { const e = document.querySelector(s); return e ? Math.round(e.getBoundingClientRect().height) : 0; };
          return { posicao: alt('#gPos svg'), trimestre: alt('#governo .lin svg'), barras: document.querySelectorAll('#governo .cc > div').length, frase: ((document.getElementById('posFrase') || {}).textContent || '').length > 20 };
        }));
        confere(a.cifras >= 3 && a.gov && a.fid && a.par && a.dentro && (w > 860 || a.doisAdois),
          `${L} ficha do parlamentar: voto com o governo, com o partido e participação iguais aos da base, com a posição entre os colegas${w <= 860 ? ', dois a dois' : ''}`, a);
        confere(a.posicao >= 60 && a.trimestre >= 120 && a.barras >= 8 && a.frase, `${L} ficha do parlamentar: a nuvem dos colegas, a linha e as colunas por trimestre desenhadas`, a);
        confere(a.fileiras <= 1, `${L} ficha do parlamentar: os votos de cada eleição cabem numa fileira só`, a);
        confere(a.naBase ? a.cargos >= 1 : true, `${L} ficha do parlamentar: o histórico de cargos e candidaturas aparece (${a.cargos} cargos, ${a.naBase} candidaturas na base)`, a);
        // filtros de voto: cada um mostra só as linhas dele, com a contagem do total, e fica na URL
        for (const [fil, col, n] of [['governo', 'Com o governo', a.nContra], ['partido', 'Maioria do partido', a.nPartido]]) {
          await pg.click(`#votos [data-votos="${fil}"]`); await pg.waitForTimeout(200);
          const v = await pg.evaluate(([fil, col]) => {
            const ehLista = !!document.querySelector('#tVotos .blocos');
            const linhas = ehLista ? [...document.querySelectorAll('#tVotos .blk')] : [...document.querySelectorAll('#tVotos tbody tr')];
            const iCol = [...document.querySelectorAll('#tVotos th')].findIndex(th => th.textContent.trim() === col);
            const marcadas = linhas.filter(l => (ehLista ? l : l.children[iCol]).querySelector('.diverge')).length;
            return { url: new URL(location.href).searchParams.get('votos') === fil, apertado: document.querySelector(`#votos [data-votos="${fil}"]`).getAttribute('aria-pressed') === 'true',
              linhas: linhas.length, marcadas, contagem: (document.querySelector('#tVotos .contagem') || {}).textContent || '' };
          }, [fil, col]);
          const okCont = n ? new RegExp(`(de ${n.toLocaleString('pt-BR')} votos|^${n.toLocaleString('pt-BR')} votos?) contra`).test(v.contagem) : true;
          confere(v.url && v.apertado && (n ? v.linhas > 0 && v.marcadas === v.linhas && okCont : true),
            `${L} ficha do parlamentar: o filtro "${fil}" mostra só os votos dele (${v.linhas} na tela, ${n} no total) e fica na URL`, v);
        }
        // desfecho das autorias: os números somam o total e cada um filtra a lista
        await pg.click('#aba-proposicoes'); await pg.waitForSelector('#desf [data-aut]', { timeout: 15000 });
        confere(await pg.evaluate(() => new URL(location.href).searchParams.get('aba') === 'proposicoes' && document.getElementById('painel-votos').hidden), `${L} ficha do parlamentar: a aba troca o assunto e fica na URL`, pg.url());
        const d = await pg.evaluate(() => [...document.querySelectorAll('#desf [data-aut]')].map(b => ({ id: b.dataset.aut, n: +b.querySelector('b').textContent.replace(/\D/g, '') })));
        const soma = d.reduce((t, x) => t + x.n, 0);
        confere(d.length > 0 && soma === a.total, `${L} ficha do parlamentar: os desfechos das autorias somam o total (${soma} de ${a.total})`, { d, total: a.total });
        if (d.length) {
          const alvo = d[d.length - 1];
          await pg.click(`#desf [data-aut="${alvo.id}"]`); await pg.waitForTimeout(200);
          const e = await pg.evaluate(id => {
            const ehLista = !!document.querySelector('#tAut .blocos');
            const iCol = [...document.querySelectorAll('#tAut th')].findIndex(th => /^Onde está/.test(th.textContent.trim()));
            const valores = ehLista ? [...document.querySelectorAll('#tAut .blk__dest')].map(b => b.textContent.trim())
              : [...document.querySelectorAll('#tAut tbody tr')].map(tr => tr.children[iCol].firstChild.textContent.trim());
            return { url: new URL(location.href).searchParams.get('aut') === id, apertado: document.querySelector(`#desf [data-aut="${id}"]`).getAttribute('aria-pressed') === 'true', valores: [...new Set(valores)] };
          }, alvo.id);
          confere(e.url && e.apertado && e.valores.length === 1, `${L} ficha do parlamentar: o desfecho "${alvo.id}" filtra a lista das autorias e fica na URL`, e);
          await pg.click(`#desf [data-aut="${alvo.id}"]`); await pg.waitForTimeout(150);
          const e2 = await pg.evaluate(() => !new URL(location.href).searchParams.get('aut'));
          confere(e2, `${L} ficha do parlamentar: tocar de novo no desfecho tira o filtro`, e2);
        }
        // relatorias: a lista abre com os projetos que estão com a pessoa agora, e não com tudo o que ela já relatou
        const r = await pg.evaluate(() => ({ barras: Object.fromEntries([...document.querySelectorAll('#relB [data-rel]')].map(b => [b.dataset.rel, +b.querySelector('b').textContent.replace(/\D/g, '')])),
          marcada: (document.querySelector('#relB [aria-pressed="true"]') || { dataset: {} }).dataset.rel, lista: +document.querySelector('#tRel .contagem').textContent.replace(/\D/g, ''),
          titulo: +(document.querySelector('#relatorias h2 b') || { textContent: '0' }).textContent.replace(/\D/g, '') }));
        confere(JSON.stringify(Object.entries(r.barras).sort()) === JSON.stringify(Object.entries(a.rel).sort()) && r.marcada === 'agora' && r.lista === a.rel.agora && r.titulo === a.rel.agora,
          `${L} ficha do parlamentar: ${a.rel.agora} projetos na relatoria agora, separados dos que já saíram dela`, { r, base: a.rel });
        // carreira comprida: os votos de cada eleição não se partem em fileiras: ou os cargos cabem lado a lado, ou é uma linha por eleição.
        // Aqui os votos antigos são lidos em partes (PAINEL_CARREIRAS_SEGUNDOS), e o número de eleições muda de uma rodada para outra;
        // e a escala do mapa separa as cidades também de quem teve poucos votos em cada uma
        const longa = await pg.evaluate(async () => { for (const i of ['camara-74784', 'camara-204559', 'camara-204553']) { const r = await fetch(`/recortes/parlamentar/${i}.json`); if (r.ok && ((await r.json()).trajetoria || { c: [] }).c.length > 9) return i; } return null; });
        if (longa) {
          await pg.goto(`${base}/parlamentar?id=${longa}`, { waitUntil: 'networkidle', timeout: 60000 }); await pg.waitForSelector('.elei', { timeout: 15000 });
          const c = await pg.evaluate(async id => {
            const f = await (await fetch(`/recortes/parlamentar/${id}.json`)).json(), ls = [...document.querySelectorAll('.elei__ls li')].filter(e => e.offsetParent);
            const cargos = [...document.querySelectorAll('.elei__cols > div')].filter(e => e.offsetParent), votos = f.trajetoria.c.filter(x => x[6]);
            return { nome: f.nome, eleicoes: votos.length, cargos: votos.filter((x, i) => !i || votos[i - 1][1] !== x[1]).length, linhas: ls.length, alta: Math.max(0, ...ls.map(e => e.offsetHeight)),
              colunas: cargos.reduce((s, e) => s + e.querySelectorAll('.cols > div').length, 0), fileiras: new Set(cargos.map(e => Math.round(e.getBoundingClientRect().top))).size };
          }, longa);
          await pg.click('#aba-emendas'); await pg.waitForSelector('#painel-emendas .mv path', { timeout: 15000 });
          Object.assign(c, await pg.evaluate(() => {
            const tons = {}, ms = [...document.querySelectorAll('#painel-emendas .mv path[class^=v]')]; ms.forEach(m => { tons[m.className.baseVal] = (tons[m.className.baseVal] || 0) + 1; });
            return { tons, maior: Math.max(...Object.values(tons)) / ms.length };
          }));
          confere(c.colunas && c.cargos < 10 ? c.colunas === c.eleicoes && c.fileiras === 1 && !c.linhas : c.linhas === c.eleicoes && c.alta <= 32 && !c.colunas,
            `${L} ficha do parlamentar: ${c.nome}, com ${c.eleicoes} eleições e ${c.cargos} cargos, ${c.colunas ? 'tem os cargos lado a lado, numa fileira só' : 'tem uma linha para cada uma'}`, c);
          confere(Object.keys(c.tons).length > 1 && c.maior < 0.95, `${L} ficha do parlamentar: o mapa de votos de ${c.nome} separa as cidades em ${Object.keys(c.tons).length} tons`, c);
        }
      } catch (e) { confere(false, `${L} ficha do parlamentar`, { erro: e.message.slice(0, 300) }); }
      await ctx.close();
    }
    // discursos na ficha: a contagem bate com a base, a lista abre; com o tom lido, a porcentagem de apoio é a da base,
    // o gráfico por trimestre é desenhado, os botões do tom somam o total e cada um filtra a lista e fica na URL
    for (const w of so('discursos', [1280, 390])) {
      const L = String(w);
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra });
      const pg = await ctx.newPage();
      try {
        await pg.goto(base + '/sobre', { waitUntil: 'networkidle', timeout: 60000 });
        const id = await pg.evaluate(async () => {
          const ps = (await (await fetch('/recortes/parlamentares.json')).json()).parlamentares.filter(x => x.ex);
          return (ps.find(x => x.tav >= 5) || ps.find(x => x.casa === 'camara') || {}).id;
        });
        await pg.goto(base + '/parlamentar?id=' + id + '&aba=discursos', { waitUntil: 'networkidle', timeout: 60000 });
        await pg.waitForTimeout(600);
        const a = await pg.evaluate(async id => {
          const f = await fetch(`/recortes/parlamentar/${id}.json`).then(r => r.json());
          const R = f.discursos;
          if (!R) return { sem: true };
          const fmt = v => v.toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '%';
          const sec = document.getElementById('discursos');
          const ehLista = !!sec.querySelector('#tDisc .blocos');
          const linhas = ehLista ? sec.querySelectorAll('#tDisc .blk').length : sec.querySelectorAll('#tDisc tbody tr').length;
          const cols = [...sec.querySelectorAll('.ct > div')], txt = [...sec.querySelectorAll('.q .fonte')].map(e => e.textContent).join(' ');
          const bts = [...sec.querySelectorAll('.seg--tom [data-tom]')].map(b => ({ id: b.dataset.tom, n: +b.textContent.split('(').pop().replace(/\D/g, '') }));
          const cif = [...sec.querySelectorAll('.bh li')].map(c => c.getBoundingClientRect());
          return { n: R.n, rot: R.rotulados, linhas, cab: (sec.querySelector('.contagem') || {}).textContent || '',
            apoio: R.apoio == null || txt.includes(fmt(R.apoio) + ' de apoio'),
            grafico: cols.length ? Math.round(cols[0].parentElement.getBoundingClientRect().height) : 0, bts,
            dentro: cif.every(b => b.left >= 0 && b.right <= innerWidth + 1) };
        }, id);
        if (a.sem) confere(true, `${L} discursos na ficha: ${id} sem discursos coletados`, a);
        else {
          confere(a.linhas > 0 && a.cab.startsWith(`${a.n.toLocaleString('pt-BR')} discurso`), `${L} discursos na ficha: ${a.n} discursos na base, a lista abre (${a.linhas} na tela)`, a);
          if (a.rot) {
            const total = (a.bts.find(b => b.id === '') || {}).n, soma = a.bts.filter(b => b.id).reduce((t, b) => t + b.n, 0);
            confere(a.apoio && a.grafico >= 150 && a.dentro && total === a.n && soma === a.n,
              `${L} discursos na ficha: apoio igual ao da base, gráfico por trimestre desenhado e botões do tom somando ${a.n}`, a);
            const alvo = a.bts.find(b => b.id === 'critica') || a.bts.find(b => b.id === 'apoia');
            if (alvo) {
              await pg.click(`#discursos [data-tom="${alvo.id}"]`); await pg.waitForTimeout(250);
              const e = await pg.evaluate(id => {
                const ehLista = !!document.querySelector('#tDisc .blocos');
                const linhas = ehLista ? [...document.querySelectorAll('#tDisc .blk')] : [...document.querySelectorAll('#tDisc tbody tr')];
                const marcas = linhas.map(l => (l.querySelector('.tom__q') || {}).className || '');
                return { url: new URL(location.href).searchParams.get('tom') === id, linhas: linhas.length, todas: marcas.every(m => m.includes('tom--' + id)) };
              }, alvo.id);
              confere(e.url && e.linhas > 0 && e.todas, `${L} discursos na ficha: o botão "${alvo.id}" mostra só esses discursos e fica na URL`, e);
            }
          }
        }
      } catch (e) { confere(false, `${L} discursos na ficha`, { erro: e.message.slice(0, 300) }); }
      await ctx.close();
    }
    // dica do parlamentar: no computador, o cursor parado ou o foco do teclado sobre o nome abre foto, cargo, partido,
    // situação e voto com o governo, com fonte e data; a foto é a miniatura servida pelo próprio site, leve
    if (blocos.includes('dica')) {
      const ctx = await nav.newContext({ viewport: { width: 1280, height: 844 }, extraHTTPHeaders: extra });
      const pg = await ctx.newPage();
      try {
        await pg.goto(base + '/congresso/bancadas', { waitUntil: 'networkidle', timeout: 60000 });
        await pg.waitForTimeout(300);
        const alvos = await pg.evaluate(async () => {
          const d = await (await fetch('/recortes/parlamentares_dica.json')).json();
          const idDe = a => new URL(a.href).searchParams.get('id');
          const temFoto = a => !PAINEL.sem_foto.includes(idDe(a));   // sem a miniatura, a dica abre só com o texto
          const achar = casa => { const l = [...document.querySelectorAll('#conteudo a[href^="/parlamentar?id="]')].filter(x => idDe(x).startsWith(casa) && d.itens[idDe(x)] && x.getBoundingClientRect().width > 0); return l.find(temFoto) || l[0]; };
          return ['camara-', 'senado-'].map((casa, i) => { const a = achar(casa); if (!a) return null; a.setAttribute('data-teste-parl', String(i)); return { id: idDe(a), nome: d.itens[idDe(a)][0], foto: temFoto(a) }; });
        });
        for (const [i, alvo] of alvos.entries()) {
          if (!alvo) { confere(false, `1280 dica do parlamentar: Bancadas tem nome ${i ? 'de senador' : 'de deputado'} com dica`, alvos); continue; }
          const a = pg.locator(`[data-teste-parl="${i}"]`);
          await a.scrollIntoViewIfNeeded();
          const mede = () => pg.evaluate(([id, i]) => {
            const e = document.getElementById('dicaProp');
            if (!e || e.hidden) return { aberta: false };
            const r = e.getBoundingClientRect(), img = e.querySelector('.dica-p__foto');
            const foto = img && performance.getEntriesByName(img.src)[0];
            return { aberta: true, nome: (e.querySelector('.dica-p__nome') || {}).textContent, linhas: e.querySelectorAll('.dica-p__lin').length,
              foto: img && img.complete && img.naturalWidth > 0 && new URL(img.src).pathname === `/recortes/fotos/${id}.webp`,
              kb: foto ? Math.round((foto.encodedBodySize || foto.transferSize || 0) / 102.4) / 10 : null,
              fonte: /^Fonte: .+ · dados coletados em \d{2}\/\d{2}\/\d{4}$/.test((e.querySelector('.dica__selo') || {}).textContent || ''),
              dentro: r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight,
              descrito: document.querySelector(`[data-teste-parl="${i}"]`).getAttribute('aria-describedby') === 'dicaProp' };
          }, [alvo.id, i]);
          await a.hover(); await pg.waitForTimeout(900);
          const m1 = await mede();
          confere(m1.aberta && m1.nome === alvo.nome && m1.linhas >= 1 && (alvo.foto ? m1.foto && m1.kb != null && m1.kb <= 8 : m1.foto === null) && m1.fonte && m1.dentro && m1.descrito,
            `1280 dica do parlamentar: o cursor parado sobre ${alvo.nome} abre ${alvo.foto ? `foto (${m1.kb} KB)` : 'sem foto, que não baixou'}, cargo, situação e fonte com data, dentro da tela`, m1);
          await pg.mouse.move(2, 400); await pg.waitForTimeout(200);
          const m2 = await mede();
          confere(!m2.aberta, `1280 dica do parlamentar: fecha quando o cursor sai de ${alvo.nome}`, m2);
          await a.focus(); await pg.waitForTimeout(900);
          const m3 = await mede();
          await pg.keyboard.press('Escape'); await pg.waitForTimeout(150);
          const m4 = await mede();
          confere(m3.aberta && m3.nome === alvo.nome && !m4.aberta, `1280 dica do parlamentar: o foco do teclado abre a dica de ${alvo.nome} e Esc fecha`, { m3, m4 });
        }
      } catch (e) { confere(false, '1280 dica do parlamentar', { erro: e.message.slice(0, 300) }); }
      await ctx.close();
    }

    // O que se votou: as contas do alto batem com a base; cada decidida traz o resumo (com fonte e data) ou a ementa oficial
    // com o rótulo; o filtro de Casa fica na URL; os botões de semana trocam a semana; semana sem decisão (recesso ou
    // semana que ainda não teve sessão) diz isso e mostra a última com decisões. Glossário: o termo abre a dica (cursor
    // e teclado) no computador e a folha no toque; a Sobre tem os termos e as situações com fonte, filtro na URL e âncora;
    // a ficha explica a situação
    for (const w of so('semana', [1280, 390])) {
      const L = String(w).padStart(4);
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, hasTouch: w <= 860, extraHTTPHeaders: extra });
      const pg = await ctx.newPage();
      try {
        await pg.goto(base + '/sobre', { waitUntil: 'networkidle', timeout: 60000 });
        const sem = await pg.evaluate(async () => {
          const idx = await (await fetch('/recortes/semanas.json')).json();
          const x = idx.semanas.slice().reverse().find(y => y.d >= 5 && y.sf > 0 && y.c > 0);   // semana cheia, com as duas Casas
          return x ? x.s : null;
        });
        if (!sem) throw new Error('nenhuma semana com cinco ou mais proposições decididas e decisões nas duas Casas');
        await pg.goto(base + '/congresso/semana?semana=' + sem, { waitUntil: 'networkidle', timeout: 60000 });
        await pg.waitForSelector('#sv .cifras', { timeout: 15000 });
        const todas = pg.locator('#sv section.bloco:has(> .bloco__top h2:text-is("Decididas no Plenário")) [data-abre]');
        if (await todas.count()) await todas.click();   // a lista abre com 20
        const s1 = await pg.evaluate(async sem => {
          const d = await (await fetch(`/recortes/semana/${sem}.json`)).json();
          const dicas = (await (await fetch('/recortes/resumos/dicas.json')).json()).itens;
          const n = e => +e.textContent.replace(/\D/g, '');
          const seloRe = /^Resumo · Fonte: texto[^,]*, lido em \d\d\/\d\d\/\d{4}$/;
          const cif = [...document.querySelectorAll('#sv .cifra__n')].map(n);
          const sec = [...document.querySelectorAll('#sv section.bloco')].find(x => (x.querySelector('h2') || {}).textContent === 'Decididas no Plenário');
          const itens = sec ? [...sec.querySelectorAll('.itens--sv > li.sv')] : [];
          const porK = Object.fromEntries(d.materias.map(m => [m.k, m]));
          const sem_explica = [], resumoDiferente = [];
          let resumos = 0, ementas = 0;
          for (const li of itens) {
            const k = li.id.slice(2), m = porK[k], selo = li.querySelector('.sv__selo'), rot = li.querySelector('.sv__rot');
            if (selo && seloRe.test(selo.textContent.trim())) { resumos++; if (!dicas[k] || li.querySelector('.sv__txt').textContent !== dicas[k][0]) resumoDiferente.push(k); }
            else if (rot && rot.textContent === 'Ementa oficial') ementas++;
            else if (m && m.ementa) sem_explica.push(k);
          }
          const nominais = d.materias.reduce((a, m) => a + m.casas.reduce((b, c) => b + c.ev.reduce((x, e) => x + (e.v ? e.v.length : 0), 0), 0), 0);
          return { decididas: d.materias.filter(m => m.grupo === 'decidida').length, passo: d.materias.filter(m => m.grupo === 'passo').length, nominais, cif, itens: itens.length, resumos, ementas, sem_explica, resumoDiferente,
            csv: !!document.getElementById('csv') && !document.getElementById('csv').hidden, anterior: d.anterior, url: location.search };
        }, sem).catch(e => ({ erro: String(e) }));
        confere(!s1.erro && s1.cif[0] === s1.decididas && s1.cif[1] === s1.passo && s1.cif[2] === s1.nominais && s1.itens === s1.decididas && s1.resumos + s1.ementas >= s1.itens - s1.sem_explica.length && !s1.sem_explica.length && !s1.resumoDiferente.length && s1.csv,
          `${L} O que se votou (${sem}): ${s1.decididas} decididas, ${s1.passo} com passo de tramitação e ${s1.nominais} votações nominais como na base; ${s1.resumos} com resumo e fonte, ${s1.ementas} com a ementa oficial`, s1);
        // filtro de Casa na URL e só aquela Casa nas passagens
        await pg.selectOption('#f [name=casa]', 'senado'); await pg.waitForTimeout(400);
        const s2 = await pg.evaluate(() => ({ url: new URLSearchParams(location.search).get('casa'), tags: [...document.querySelectorAll('#sv .sv__casa > .tag')].map(t => t.className), vazio: !!document.querySelector('#sv .vazio') }));
        confere(s2.url === 'senado' && (s2.tags.length ? s2.tags.every(c => c.includes('tag--senado')) : s2.vazio), `${L} O que se votou: o filtro de Casa fica na URL e deixa só o Senado (${s2.tags.length} passagens)`, s2);
        await pg.selectOption('#f [name=casa]', ''); await pg.waitForTimeout(300);
        if (s1.anterior) {
          await pg.click('#sv [data-sem]'); await pg.waitForTimeout(500);
          const s3 = await pg.evaluate(() => ({ sel: document.querySelector('#f [name=semana]').value, url: new URLSearchParams(location.search).get('semana'), cif: !!document.querySelector('#sv .cifras') }));
          confere(s3.sel === s1.anterior && s3.url === s1.anterior && s3.cif, `${L} O que se votou: "Semana anterior" troca para ${s1.anterior} e guarda na URL`, s3);
        }
        // semana sem decisão: recesso (hoje dentro do recesso) e semana que ainda não teve sessão
        for (const [caso, hoje, frase] of [['recesso', null, /recesso de \d\d\/\d\d\/\d{4} a \d\d\/\d\d\/\d{4}/], ['semana sem sessão', '2027-03-03', /ainda não decidiram nada/]]) {
          await pg.route('**/recortes/semanas.json', async r => {
            const resp = await r.fetch(); const j = await resp.json();
            const ult = j.semanas[j.semanas.length - 1].s, seg = new Date(ult + 'T12:00:00Z'); seg.setUTCDate(seg.getUTCDate() + 7);
            j.atual = seg.toISOString().slice(0, 10);
            j.hoje = hoje || (j.recesso && j.recesso.length ? j.recesso[j.recesso.length - 1][0] : j.atual);
            if (!hoje && !(j.recesso || []).length) j.recesso = [[j.hoje, j.hoje]];
            await r.fulfill({ response: resp, json: j });
          });
          await pg.goto(base + '/congresso/semana', { waitUntil: 'networkidle', timeout: 60000 });
          await pg.waitForSelector('#sv .cifras', { timeout: 15000 }).catch(() => {});
          const v = await pg.evaluate(() => {
            const a = document.querySelector('.aviso-sv'), r = a && a.getBoundingClientRect();
            const ult = [...document.querySelectorAll('#f [name=semana] option')][0];
            return { aviso: a ? a.textContent : '', visivel: !!r && r.height > 10 && r.right <= document.documentElement.clientWidth + 1, termo: !!(a && a.querySelector('a.termo[data-termo="recesso"]')),
              sel: document.querySelector('#f [name=semana]').value, ultima: ult && ult.value, cif: !!document.querySelector('#sv .cifras') };
          });
          await pg.unroute('**/recortes/semanas.json');
          confere(v.visivel && frase.test(v.aviso) && /última semana com decisões/.test(v.aviso) && (caso !== 'recesso' || v.termo) && v.sel === v.ultima && v.cif,
            `${L} O que se votou: ${caso} avisa e mostra a última semana com decisões (${v.sel})`, v);
        }
        // glossário na página: dica no computador, folha no toque
        await pg.goto(base + '/congresso/semana?semana=' + sem, { waitUntil: 'networkidle', timeout: 60000 });
        await pg.waitForSelector('#sv a.termo', { timeout: 15000 });
        const t = await pg.evaluate(async () => {
          const g = await (await fetch('/recortes/glossario.json')).json();
          const a = [...document.querySelectorAll('#sv a.termo[data-termo]')].find(x => x.getBoundingClientRect().width > 0);
          a.setAttribute('data-teste-termo', '1');
          const def = (g.termos.find(x => x.id === a.dataset.termo) || {}).def;
          return { id: a.dataset.termo, def, href: a.getAttribute('href'), n: document.querySelectorAll('a.termo').length };
        });
        const a = pg.locator('[data-teste-termo]');
        await a.scrollIntoViewIfNeeded();
        if (w > 860) {
          const mede = () => pg.evaluate(() => {
            const e = document.getElementById('dicaProp');
            if (!e || e.hidden) return { aberta: false };
            const r = e.getBoundingClientRect();
            return { aberta: true, texto: (e.querySelector('.dica__txt') || {}).textContent, fonte: (e.querySelector('.dica__selo') || {}).textContent, dentro: r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight };
          });
          await a.hover(); await pg.waitForTimeout(800);
          const m1 = await mede();
          confere(m1.aberta && m1.texto === t.def && /^Fonte: /.test(m1.fonte || '') && m1.dentro, `${L} glossário: o cursor parado sobre “${t.id}” abre a definição com a fonte, dentro da tela (${t.n} termos marcados na página)`, { t, m1 });
          await pg.mouse.move(2, 400); await pg.waitForTimeout(200);
          await a.focus(); await pg.waitForTimeout(800);
          const m2 = await mede();
          await pg.keyboard.press('Escape'); await pg.waitForTimeout(150);
          const m3 = await mede();
          confere(m2.aberta && m2.texto === t.def && !m3.aberta, `${L} glossário: o foco do teclado abre a definição e Esc fecha`, { m2, m3 });
        } else {
          const u0 = await pg.evaluate(() => location.href);
          await a.tap(); await pg.waitForTimeout(400);
          const f = await pg.evaluate(() => {
            const e = document.querySelector('.folha');
            if (!e || e.hidden) return { aberta: false, url: location.href };
            const r = e.getBoundingClientRect(), ab = e.querySelector('a.bt');
            return { aberta: true, url: location.href, texto: (e.querySelector('.folha__txt') || {}).textContent, ver: ab && ab.textContent.trim(), href: ab && ab.getAttribute('href'),
              alturas: [...e.querySelectorAll('.bt')].map(x => Math.round(x.getBoundingClientRect().height)), dentro: r.left >= 0 && r.right <= document.documentElement.clientWidth + 1 && r.bottom <= innerHeight + 1 };
          });
          confere(f.aberta && f.url === u0 && f.texto === t.def && f.ver === 'Ver no glossário' && f.href === t.href && f.alturas.length === 2 && f.alturas.every(h => h >= 44) && f.dentro,
            `${L} glossário: tocar em “${t.id}” abre a folha com a definição e o caminho do glossário, sem sair da página`, { t, f });
          await pg.click('.folha [data-fechar]'); await pg.waitForTimeout(150);
        }
        // a página Sobre: termos e situações com fonte, filtro na URL e âncora
        await pg.goto(base + '/sobre#glossario', { waitUntil: 'networkidle', timeout: 60000 });
        await pg.waitForSelector('#glos [id^="g-"]', { state: 'attached', timeout: 15000 });   // os grupos começam recolhidos
        const so = await pg.evaluate(async () => {
          const g = await (await fetch('/recortes/glossario.json')).json();
          const termos = [...document.querySelectorAll('#glos [id^="g-"]')];
          return { termos: termos.length, base: g.termos.length, comFonte: termos.filter(e => e.querySelector('a[href^="http"]')).length, semFonte: g.termos.filter(x => !x.fontes.length).length,
            situacoes: document.querySelectorAll('#sits [id^="s-"]').length, baseSit: g.situacoes.length };
        });
        confere(so.termos >= 60 && so.termos === so.base && so.comFonte === so.termos - so.semFonte && so.situacoes === so.baseSit && so.situacoes >= 40,
          `${L} Sobre: ${so.termos} termos no glossário, ${so.comFonte} com link da fonte, e ${so.situacoes} situações explicadas`, so);
        await pg.fill('#glosFiltro [name=q]', 'destaque'); await pg.waitForTimeout(400);
        const fq = await pg.evaluate(() => {
          const vis = [...document.querySelectorAll('#glos [id^="g-"]')].filter(e => e.offsetParent !== null && e.getBoundingClientRect().height > 0).map(e => e.id);
          return { url: new URLSearchParams(location.search).get('q'), vis: vis.length, tem: vis.includes('g-destaque') };
        });
        confere(fq.url === 'destaque' && fq.tem && fq.vis >= 1 && fq.vis < so.termos, `${L} Sobre: o filtro do glossário fica na URL e deixa ${fq.vis} termo(s), entre eles “destaque”`, fq);
        await pg.goto(base + '/sobre#g-destaque', { waitUntil: 'networkidle', timeout: 60000 }); await pg.waitForTimeout(600);
        const an = await pg.evaluate(() => { const e = document.getElementById('g-destaque'); return { t: e ? Math.round(e.getBoundingClientRect().top) : -1, fixo: parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--topo-fixo')) || 0, alt: innerHeight }; });
        confere(an.t >= an.fixo - 2 && an.t < an.alt / 2, `${L} Sobre: o link do glossário leva ao termo, logo abaixo do que fica fixo`, an);
        // a ficha explica a situação na Câmara
        const k = await pg.evaluate(async () => { await P.glossario(); const d = await (await fetch('/recortes/proposicoes.json')).json(); const x = d.proposicoes.find(p => /^(PL|PLP|MPV)$/.test(p.tipo) && p.sit && P.explicaSituacao('camara', p.sit)); return x && x.chave; });
        if (k) {
          await pg.goto(base + '/proposicao?id=' + k, { waitUntil: 'networkidle', timeout: 60000 }); await pg.waitForTimeout(400);
          const fi = await pg.evaluate(() => { const e = document.querySelector('.sit-exp'); return { tem: !!e && e.getBoundingClientRect().height > 10, texto: e ? e.textContent.slice(0, 80) : '', link: !!(e && e.querySelector('a[href^="/sobre#s-"]')) }; });
          confere(fi.tem && /^O que quer dizer:/.test(fi.texto) && fi.link, `${L} ficha de ${k}: a situação vem explicada, com o caminho de todas as situações`, fi);
        } else confere(false, `${L} ficha com situação explicada`, { erro: 'nenhuma proposição da carteira com situação no dicionário' });
      } catch (e) { confere(false, `${L} O que se votou e glossário`, { erro: e.message.slice(0, 300) }); }
      await ctx.close();
    }
    // o estado por região do IBGE: a escolha troca o mapa e a tabela, com a soma das cidades dividida pelos habitantes da região; vale para as
    // outras abas, fica na URL, e clicar numa região mostra só as cidades dela
    for (const w of so('municipios', [390, 1280])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 900 }, extraHTTPHeaders: extra, acceptDownloads: true });
      const pg = await ctx.newPage(), L = `${w === 390 ? ' ' : ''}${w} regiões:`, falhas = [];
      pg.on('pageerror', e => falhas.push(e.message));
      const vai = async r => { await pg.goto(base + r, { waitUntil: 'networkidle', timeout: 60000 }); await pg.waitForTimeout(300); };
      try {
        await vai('/estado?uf=PE&aba=municipios&mapa=repasses'); await pg.waitForSelector('#mapaE svg a', { timeout: 15000 });
        await pg.click('#porE [data-por="imediata"]'); await pg.waitForTimeout(500);
        const lerReg = nv => pg.evaluate(async nv => {
          const [r, u] = await Promise.all(['regioes/PE', 'uf/PE'].map(async a => (await fetch(`/recortes/${a}.json`)).json())), c = Object.fromEntries(r.campos.map((k, i) => [k, i])), i = u.campos.indexOf('pop');
          const pop = r[nv].map((_, k) => u.mun.filter(m => r.de[m[0]][nv === 'imediata' ? 0 : 1] === k).reduce((a, m) => a + m[i], 0)), certo = r[nv].map((x, k) => [x[c.nome], Math.round(x[c.rep] / pop[k])]).sort((a, b) => b[1] - a[1]);
          const num = t => +t.replace(/\D/g, ''), tr = [...document.querySelectorAll('#tCidades tbody tr')].map(t => [t.querySelector('a').textContent, num(t.lastElementChild.textContent)]);
          return { url: location.search, foco: (document.activeElement.dataset || {}).por, mapa: document.querySelectorAll('#mapaE svg a').length, nomes: document.querySelectorAll('#mapaE .nms text').length, tit: document.getElementById('mapaT').textContent, n: r[nv].length, certo, tr, igual: tr.length === Math.min(certo.length, certo.length > 18 ? 12 : 99) && tr.every((x, k) => x[1] === certo[k][1]) };
        }, nv);
        const r1 = await lerReg('imediata');
        await pg.click('#porE [data-por="intermediaria"]'); await pg.waitForTimeout(500);
        const r2 = await lerReg('intermediaria');
        confere([r1, r2].every(x => x.igual && x.mapa === x.n && x.nomes > 0 && /mapa=repasses/.test(x.url)) && /por=imediata/.test(r1.url) && /por=intermediaria/.test(r2.url) && r1.foco === 'imediata' && r1.n > r2.n, `${L} o mapa e a tabela do estado por região: ${r1.n} imediatas e ${r2.n} intermediárias, com a soma dividida pelos habitantes`, { r1, r2 });
        const outras = {};
        for (const [ab, sel] of [['resumo', '[data-par="resumo"]'], ['emendas', '[data-par="emendas"]'], ['politica', '[data-par="votos"]'], ['programas', '#por-cidade']]) {
          await pg.click('#aba-' + ab); await pg.waitForTimeout(400);
          outras[ab] = await pg.evaluate(s => { const q = document.querySelector(s), larg = document.documentElement.clientWidth; return { liga: q.querySelectorAll('.troca--r [data-por="intermediaria"][aria-pressed="true"]').length, reg: q.querySelectorAll('a[href*="intermediaria="]').length, dentro: [...q.querySelectorAll('.troca--r')].every(t => { const b = t.getBoundingClientRect(); return !b.width || b.right <= larg + 1; }) }; }, sel);
        }
        confere(Object.values(outras).every(x => x.liga === 1 && x.reg >= 4 && x.dentro), `${L} a mesma divisão vale nas abas Resumo, Emendas, Política e Programas`, outras);
        await vai('/estado?uf=PE&aba=municipios&por=imediata'); await pg.waitForSelector('#mapaE svg a');
        await pg.fill('#qCidade', 'caruaru'); await pg.waitForTimeout(400);
        const achou = await pg.evaluate(() => [...document.querySelectorAll('#tCidades tbody tr')].map(t => t.textContent));
        await pg.locator('#tCidades tbody a').first().click(); await pg.waitForSelector('#mapaE .mv--z');
        const zona = await pg.evaluate(async () => {
          const [r, u] = await Promise.all(['regioes/PE', 'uf/PE'].map(async a => (await fetch(`/recortes/${a}.json`)).json())), nm = new URLSearchParams(location.search).get('imediata'), k = r.imediata.findIndex(x => x[1] === nm), ids = Object.keys(r.de).filter(i => r.de[i][0] === k);
          return { nm, n: ids.length, acesas: document.querySelectorAll('#mapaE path.sim').length, tit: document.getElementById('mapaT').textContent, linhas: [...document.querySelectorAll('#tCidades tbody a[href^="/municipio"]')].filter(a => !ids.includes(a.getAttribute('href').split('=')[1])).length, abre: (document.querySelector('#tCidades [data-abre]') || {}).textContent };
        });
        await pg.click('#mapaE .zona [data-por="imediata"]'); await pg.waitForTimeout(400);
        await pg.fill('#qCidade', ''); await pg.waitForTimeout(300);
        const volta = await pg.evaluate(() => ({ url: location.search, mapa: document.querySelectorAll('#mapaE svg.mv--r a').length }));
        confere(achou.length >= 1 && /Caruaru/.test(achou[0]) && zona.n > 1 && zona.acesas === zona.n && zona.tit.startsWith(zona.nm) && !zona.linhas && /por=imediata/.test(volta.url) && !/imediata=/.test(volta.url.replace('por=imediata', '')) && volta.mapa > 10, `${L} o filtro acha a região pela cidade, e a região ${zona.nm} mostra só as ${zona.n} cidades dela`, { achou, zona, volta });
        // a planilha leva todas as regiões, com o código do IBGE e a soma, e não só as da tela
        const [baixa] = await Promise.all([pg.waitForEvent('download', { timeout: 15000 }), pg.click('#tCidades [data-csvq]')]);
        const csv = fs.readFileSync(await baixa.path(), 'utf8').trim().split(/\r?\n/), linhas = csv.filter(x => /^"?\d{6}"?;/.test(x)).length, quantas = await pg.evaluate(async () => (await (await fetch('/recortes/regioes/PE.json')).json()).imediata.length);
        confere(/regioes_imediatas/.test(baixa.suggestedFilename()) && linhas === quantas && /Código IBGE/.test(csv[0]) && /Região intermediária/.test(csv[0]), `${L} o CSV traz as ${quantas} regiões imediatas`, { nome: baixa.suggestedFilename(), linhas, topo: csv[0] });
        // o Distrito Federal é uma cidade só, e o Acre tem duas intermediárias: a página funciona nos dois
        await vai('/estado?uf=DF&por=imediata');
        const df = await pg.evaluate(() => document.querySelectorAll('.troca--r').length);
        await vai('/estado?uf=AC&aba=municipios&por=intermediaria'); await pg.waitForSelector('#mapaE svg a');
        const ac = await pg.evaluate(() => ({ mapa: document.querySelectorAll('#mapaE svg a').length, tr: document.querySelectorAll('#tCidades tbody tr').length }));
        confere(!df && ac.mapa === 2 && ac.tr === 2 && !falhas.length, `${L} o Distrito Federal fica sem a escolha, e o Acre mostra as duas intermediárias`, { df, ac, falhas });
      } catch (e) { confere(false, `${L} o estado por região do IBGE`, { erro: e.message.slice(0, 300), falhas }); }
      await ctx.close();
    }
    // municípios: busca, lista com filtros, ficha, estado, emendas por município e a volta pela ficha do parlamentar
    for (const w of so('municipios', [390, 1280])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 900 }, extraHTTPHeaders: extra });
      const pg = await ctx.newPage();
      const L = `${w === 390 ? ' ' : ''}${w} municípios:`;
      const vai = async r => { await pg.goto(base + r, { waitUntil: 'networkidle', timeout: 60000 }); await pg.waitForTimeout(300); };
      try {
        await vai('/dados');
        if (w === 390) await pg.click('#buscaBt');
        await pg.fill('#buscaTopo', 'recife'); await pg.waitForSelector('#csSug [role="option"]', { timeout: 15000 });
        await pg.waitForFunction(() => /Município/.test((document.querySelector('#csSug [role="option"]') || {}).textContent || ''), null, { timeout: 15000 }).catch(() => {});
        const sug = await pg.textContent('#csSug [role="option"]');
        await Promise.all([pg.waitForURL(/municipio|busca/, { timeout: 15000 }), pg.press('#buscaTopo', 'Enter')]); await pg.waitForLoadState('networkidle');
        confere(/Recife/.test(sug) && /Município/.test(sug) && /\/municipio\?id=2611606/.test(pg.url()), `${L} a busca sugere o município e abre a ficha`, { sug, url: pg.url() });
        // abre no resumo: quem governa com foto, o mapa desenhado, os números básicos, os que se comparam entre as capitais (quatro, com todas as fontes lidas), o que está em andamento e as abas
        await pg.waitForSelector('#ficha .regs', { timeout: 15000 });
        const al = await pg.evaluate(async () => {
          const larg = document.documentElement.clientWidth, [m, ref] = await Promise.all(['municipio/2611606', 'municipios_ref'].map(async a => (await fetch(`/recortes/${a}.json`)).json()));
          const vis = (s, min) => { const e = document.querySelector(s); if (!e) return false; const r = e.getBoundingClientRect(); return r.width >= min && r.height >= min && r.left >= 0 && r.right <= larg + 1; };
          const foto = document.querySelector('img.quem__foto');   // sem foto na base, o lugar dela traz as iniciais, que não são imagem
          if (foto) await foto.decode().catch(() => {});
          const cartaNaBase = !!((await (await fetch('/recortes/meta.json')).json()).fontes || {}).carta;   // sem a base do IBGE, o mapa sai só com o contorno e os vizinhos
          const abre = s => { const e = document.querySelector(s); return e ? e.getBoundingClientRect() : { width: 0 }; }, mapa = abre('.carta svg'), eu = abre('.carta path.eu'), nomes = [...document.querySelectorAll('.carta .nms text')].map(x => x.textContent), br = x => x.toLocaleString('pt-BR');
          return { cartaNaBase, h1: document.querySelector('.cabf h1').textContent, bandeira: vis('.cabf .band', 14), mapa: vis('.carta--ok svg', 200), encarte: vis('.carta .enc svg', 40), camara: !!document.querySelector('.pcam'),
            // o contorno da cidade cai dentro do mapa, com os vizinhos em volta e o nome dela escrito
            dentro: eu.width > 20 && eu.left >= mapa.left - 1 && eu.right <= mapa.right + 1 && eu.top >= mapa.top - 1 && eu.bottom <= mapa.bottom + 1, vizinhos: new Set([...document.querySelectorAll('.carta .lug a[data-i]')].map(a => a.dataset.i)).size, nome: nomes[0], nomes: nomes.length, vias: !!document.querySelector('.carta .br[d], .carta .br path'),
            fatos: [...document.querySelectorAll('.fatos strong')].map(x => x.textContent.replace(/\s+/g, ' ')), base: ref.perfil ? [br(m.pop), String((m.perfil.idh[2][0] / 1000).toFixed(3)).replace('.', ','), `${m.perfil.n[0]} anos`, `R$ ${br(Math.round(m.perfil.n[13]))}`] : [br(m.pop)],
            fotoNaBase: !!(m.no_cargo && m.no_cargo.foto), foto: !!foto && foto.complete && foto.naturalWidth > 0, abas: document.querySelectorAll('.abas--pg [role="tab"]').length, comPerfil: ref.perfil ? 6 : 5, numeros: document.querySelectorAll('.regs > button').length,
            naBase: 1 + ['rep', 'em', 'bf'].filter(k => ref[k]).length,   // PIB, repasses, emendas e Bolsa Família: a fonte que nunca foi lida não vira número
            aberto: document.querySelectorAll('.abt button').length };
        });
        confere(al.h1 === 'Recife' && al.bandeira && al.mapa && al.encarte && al.dentro && al.vizinhos >= 6 && (!al.cartaNaBase || al.nome === 'Recife' && al.nomes >= 4 && al.vias) && al.camara && al.foto === al.fotoNaBase && al.abas === al.comPerfil && al.numeros === al.naBase && al.aberto >= 1, `${L} a cidade abre com quem governa${al.fotoNaBase ? ' e a foto' : ''}, o mapa com ${al.nomes} nomes, ${al.numeros} comparações, o que está em andamento e ${al.abas} abas`, al);
        confere(al.base.every((v, i) => al.fatos[i] === v) && (al.base.length < 4 || al.fatos.length === 6), `${L} os números básicos do alto são os da base (${al.fatos.join(', ')})`, { tela: al.fatos, base: al.base });
        // na folha impressa, que no celular é o PDF, as notas ficam e a instrução de clique some
        await pg.emulateMedia({ media: 'print' });
        const papel = await pg.evaluate(() => { const t = [...document.querySelectorAll('.pg p')].map(e => e.innerText); return { nota: t.some(x => /O risco marca a do meio/.test(x)), clique: t.filter(x => /(^|\. )(Clique|Toque) /.test(x)) }; });
        await pg.emulateMedia({ media: null });
        confere((papel.nota || al.numeros < 1) && !papel.clique.length, `${L} a folha impressa traz as notas, sem instrução de clique`, papel);
        // cada comparação abre maior: a sigla em cada ponto, sem um em cima do outro, a posição certa e a volta para o botão
        await pg.click('.regs > button[data-cmp="pib"]'); await pg.waitForSelector('dialog[open] .cmpl');
        const lerJanela = () => pg.evaluate(async () => {
          const c = await (await fetch('/recortes/comparar.json')).json(), k = c.campos.indexOf('pib'), v = c.capitais.map(x => x[k]).filter(x => x != null), eu = c.capitais.find(x => x[0] === '2611606')[k], cx = document.querySelector('dialog[open]'), r = cx.getBoundingClientRect();
          const cs = [...cx.querySelectorAll('.cmpl a[data-i]')].map(a => { const b = a.querySelector('circle').getBoundingClientRect(), t = a.querySelector('text'); return { x: b.left + b.width / 2, y: b.top + b.height / 2, r: b.width / 2, t: t ? t.textContent : '' }; }), sobre = cs.reduce((a, x, i) => a + cs.slice(i + 1).filter(y => Math.hypot(x.x - y.x, x.y - y.y) < x.r + y.r - .5).length, 0);
          return { url: location.search, tit: cx.querySelector('h2').textContent, pontos: cx.querySelectorAll('.cmpl a[data-i]').length, siglas: new Set(cs.map(x => x.t).filter(t => /^[A-Z]{2}$/.test(t))).size, sobre, lista: cx.querySelectorAll('.cmp__l li').length, base: v.length, lugar: v.filter(x => x > eu).length + 1, dito: cx.querySelector('.cmp__eu').textContent, valor: cx.querySelector('.cmp__eu strong').textContent.replace(/\D/g, ''), eu, cabe: r.left >= 0 && r.right <= innerWidth + 1, csv: cx.querySelectorAll('[data-csvq]').length };
        });
        const j1 = await lerJanela();
        await pg.keyboard.press('Escape'); await pg.waitForTimeout(150);
        const j2 = await pg.evaluate(() => ({ aberta: !!document.querySelector('dialog[open]'), foco: document.activeElement.dataset.cmp, url: location.search }));
        confere(/comparar=pib/.test(j1.url) && j1.pontos === j1.base && j1.lista === j1.base && j1.siglas === j1.base && !j1.sobre && j1.dito.includes(`${j1.lugar}ª de ${j1.base} capitais`) && +j1.valor === j1.eu && j1.cabe && j1.csv === 1 && !j2.aberta && j2.foco === 'pib' && !/comparar/.test(j2.url), `${L} a comparação abre maior, com as ${j1.pontos} capitais na linha, cada uma com a sigla do estado, e o Recife em ${j1.lugar}º, e o Esc devolve ao botão`, { j1, j2 });
        // o mapa abre maior, com mais nomes, e leva à ficha do vizinho
        await pg.click('.carta__bt'); await pg.waitForSelector(`dialog[open] .carta--ok ${al.cartaNaBase ? '.nms text' : 'path.eu'}`);
        const mg = await pg.evaluate(() => { const d = document.querySelector('dialog[open]'), s = d.querySelector('.carta svg').getBoundingClientRect(); return { larg: Math.round(s.width), nomes: d.querySelectorAll('.nms text').length, olinda: (d.querySelector('.lug a[data-i="2609600"]') || { getAttribute() {} }).getAttribute('href') }; });
        await pg.click('dialog[open] [data-fecha]');
        confere(mg.larg >= (w === 390 ? 700 : 900) && (!al.cartaNaBase || mg.nomes > al.nomes) && mg.olinda === '/municipio?id=2609600', `${L} o mapa abre maior (${mg.larg} pixels), com ${mg.nomes} nomes, e leva à ficha do vizinho`, mg);
        if (al.comPerfil === 6) {
          await pg.click('#aba-perfil'); await pg.waitForSelector('#painel-perfil .pir');
          const pf = await pg.evaluate(async () => {
            const [m, ref] = await Promise.all(['municipio/2611606', 'municipios_ref'].map(async a => (await fetch(`/recortes/${a}.json`)).json())), t = document.getElementById('painel-perfil'), tits = [...t.querySelectorAll('.q h2')].map(x => x.textContent), h = p => p.reduce((a, x) => a + x, 0), k = ref.perfil.indicadores.indexOf('agua');
            const pib = [...t.querySelectorAll('.bh li')].map(l => `${l.children[0].textContent} ${(l.children[1] || {}).textContent}`.replace(/\s+/g, ' ')).filter(x => /R\$ [\d.]+$/.test(x));
            return { tits, faixas: t.querySelectorAll('.pir > div[data-d]').length, moradores: h(m.perfil.pir), agua: Math.round(m.perfil.n[k]), linhaAgua: (([...t.querySelectorAll('.dp > div')].find(x => /Água/.test(x.textContent)) || {}).textContent || ''), oficial: pib.filter(x => /^(Recife|Brasil) R\$ (4|5)\d\.\d{3}$/.test(x)), brasil: ref.ibge.pib_hab, csv: t.querySelectorAll('[data-csvq]').length, linhas: t.querySelectorAll('.lin svg').length, vazios: [...t.querySelectorAll('.q')].filter(q => q.getBoundingClientRect().height < 60).length };
          });
          confere(pf.tits.length >= 9 && ['Idade dos moradores', 'Condições de vida', 'Renda por pessoa', 'IDH', 'A economia por setor'].every(x => pf.tits.includes(x)) && pf.faixas === 18 && pf.moradores > 1.4e6 && pf.linhaAgua.includes(`${pf.agua}%`) && pf.oficial.length === 2 && pf.oficial[1].includes(pf.brasil.toLocaleString('pt-BR')) && pf.csv >= 4 && pf.linhas >= 4 && !pf.vazios, `${L} a aba Perfil traz ${pf.tits.length} quadros, com o PIB por habitante oficial (${pf.oficial.join(', ')})`, pf);
        }
        // o estado de nome mais comprido no botão, e o ponto da cidade, que é maior: nada passa da janela nem encosta em outro
        await vai('/municipio?id=2408003&comparar=pop'); await pg.waitForSelector('dialog[open] .cmpl');
        const j3 = await pg.evaluate(() => {
          const d = document.querySelector('dialog[open]'), c = d.querySelector('.jan__c'), ps = [...d.querySelectorAll('.cmpl circle')].map(e => { const b = e.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2, b.width / 2]; });
          return { botoes: d.querySelector('.cmp__eu .troca').textContent, sobra: Math.max(d.scrollWidth - d.clientWidth, c.scrollWidth - c.clientWidth), pontos: ps.length, sobre: ps.reduce((a, x, i) => a + ps.slice(i + 1).filter(y => Math.hypot(x[0] - y[0], x[1] - y[1]) < x[2] + y[2] - .5).length, 0) };
        });
        confere(/Todas do Rio Grande do Norte/.test(j3.botoes) && j3.sobra <= 0 && j3.pontos > 5 && !j3.sobre, `${L} a comparação de Mossoró cabe na janela, com as ${j3.pontos} cidades sem um ponto em cima do outro`, j3);
        await vai('/municipio?id=2611606'); await pg.waitForSelector('#ficha .regs');
        await pg.click('#aba-politica'); await pg.waitForSelector('#prefeitura');
        const f = await pg.evaluate(() => { const p = document.getElementById('prefeitura'), tp = p.textContent, cx = p.closest('.fx').textContent;
          return { aba: new URLSearchParams(location.search).get('aba'), eleito: /Na eleição/.test(cx) && /\d\d\/\d\d\/20\d\d/.test(cx), aviso: /Não existe cadastro público de prefeitos em exercício/.test(cx),
          hoje: /Confirmado por/.test(tp) ? p.querySelectorAll('.fonte a[href^="https://"]').length > 0 && /Conferido em \d\d\/\d\d\/20\d\d/.test(tp) : /a confirmar/.test(tp),
          estado: !!document.querySelector('#ficha a[href="/estado?uf=PE"]'), parl: document.querySelectorAll('#parlamentares a[href^="/parlamentar?id="]').length, csv: document.querySelectorAll('#painel-politica [data-csvq]').length }; });
        confere(f.aba === 'politica' && f.eleito && f.aviso && f.hoje && f.estado && f.parl > 3 && f.csv >= 1, `${L} a aba Política separa quem foi eleito de quem está no cargo, com fonte e data, e liga com estado e parlamentares`, f);
        // prefeitos desde 2004 e PT no 2º turno desde 2002: a tela contra a base, e nada por cima de nada
        const hi = await pg.evaluate(async () => {
          const pega = async a => (await fetch('/recortes/' + a)).json(), [m, comp] = await Promise.all([pega('municipio/2611606.json'), pega('comparar.json')]), cx = document.getElementById('historico'), pc = v => v.toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '%';
          const ls = [...cx.querySelectorAll('.bh--ano li')], vl = [...cx.querySelectorAll('.vl')], caixa = e => e.getBoundingClientRect(), rot = [...cx.querySelectorAll('.lin--v .eixo span')], junta = l => l.some((e, i) => i && caixa(e).left < caixa(l[i - 1]).right - .5 && caixa(e).top < caixa(l[i - 1]).bottom && caixa(e).bottom > caixa(l[i - 1]).top), pt = comp.pres.pt;
          return { n: ls.length, anos: ls.map(l => l.firstChild.textContent).join(' '), batem: m.prefeitos.length === ls.length && m.prefeitos.every((x, i) => ls[i].textContent.includes(x[4]) && ls[i].textContent.includes(pc(x[6])) && Math.abs(ls[i].querySelector('.tr i').offsetWidth / ls[i].querySelector('.tr').offsetWidth - x[6] / 100) < .01),
            pt: vl.map(e => e.textContent).join(' '), ptBate: vl.length === 7 && vl.every((e, i) => +e.textContent === Math.round(m.pt[i])), eixo: rot.map(e => e.textContent).join(' ') === pt.anos.map((a, i) => a + pt.nomes[i]).join(' '), colado: junta(vl) || junta(rot), fora: [...vl, ...rot].some(e => caixa(e).right > innerWidth || caixa(e).left < 0),
            pais: pt.br.join(' '), fim: Math.abs(m.pt[6] - 100 * m.v26.presidente2.c.find(c => c[1] === 'PT')[2] / m.v26.presidente2.total) < .06, csv: cx.querySelectorAll('[data-csvq]').length };
        });
        confere(hi.batem && hi.n >= 6 && hi.ptBate && hi.eixo && !hi.colado && !hi.fora && hi.fim && hi.csv === 2 && hi.pais.startsWith('61.27 60.83 56.05 51.64 44.87 50.9 '), `${L} Recife: ${hi.n} prefeitos eleitos (${hi.anos}) e o PT no 2º turno (${hi.pt}), iguais à base`, hi);
        for (let k = 0; k < 6 && await pg.locator('#camara-municipal .q:first-child [data-abre]').count(); k++) await pg.locator('#camara-municipal .q:first-child [data-abre]').first().click();
        const ve = await pg.evaluate(async () => {
          const m = await (await fetch('/recortes/municipio/2611606.json')).json(), base = m.vereadores.map(v => v[2]);
          const ls = [...document.querySelector('#camara-municipal .rk').querySelectorAll('li')], nomes = ls.map(l => l.textContent);
          return { n: base.length, ordem: base.every((v, i) => !i || v <= base[i - 1]), na: ls.length, batem: nomes.every((t, i) => t.includes(m.vereadores[i][0]) && t.includes(m.vereadores[i][2].toLocaleString('pt-BR'))) };
        });
        confere(ve.n === 37 && ve.ordem && ve.na === 37 && ve.batem, `${L} os ${ve.n} vereadores do Recife vão do mais votado ao menos votado, com os votos da base`, ve);
        await pg.click('#aba-emendas'); await pg.waitForSelector('#emLista a[href*="portaldatransparencia"]');
        const di = await pg.evaluate(async () => {
          const cent = s => +s.replace(/\D/g, ''), n = [...document.querySelectorAll('#emTipos [data-tipo]')].map(b => cent(b.querySelector('.sub').textContent));
          return { url: location.search, emenda: document.querySelectorAll('#emLista a[href*="portaldatransparencia"]').length, politica: document.getElementById('painel-politica').hidden, csv: document.querySelectorAll('#painel-emendas [data-csvq]').length, n, soma: n.slice(1).reduce((a, b) => a + b, 0) === n[0] };
        });
        confere(/aba=emendas/.test(di.url) && di.emenda > 3 && di.politica && di.csv >= 1 && di.n.length >= 3 && di.soma, `${L} a aba Emendas traz cada emenda com o link do Portal, e os tipos de autor somam o total (${di.n.join(', ')})`, di);
        await pg.locator('#emTipos [data-tipo]').nth(1).click(); await pg.waitForTimeout(200);
        const ti = await pg.evaluate(() => ({ url: location.search, marcado: document.querySelectorAll('#emTipos [aria-pressed="true"]').length }));
        confere(/tipo=/.test(ti.url) && ti.marcado === 1, `${L} o tipo de autor filtra as emendas da cidade e fica na URL`, ti);
        // âncora de antes das abas: leva à aba certa e à seção
        await vai('/municipio?id=2611606#prefeitura'); await pg.waitForSelector('#prefeitura');
        const anc = await pg.evaluate(() => { const e = document.getElementById('prefeitura'), t = e.getBoundingClientRect().top; return { aberta: !document.getElementById('painel-politica').hidden, t: Math.round(t), alt: innerHeight }; });
        confere(anc.aberta && anc.t >= 0 && anc.t < anc.alt, `${L} o link antigo de uma seção abre a aba em que ela está`, anc);
        await pg.click('.acomp'); await vai('/congresso');
        const ac = await pg.evaluate(() => { const a = [...document.querySelectorAll('#hojeLista a[href="/municipio?id=2611606"]')].pop(); const it = a && a.closest('li'); return it ? it.textContent : ''; });
        await vai('/');
        const ac2 = await pg.evaluate(() => { const a = document.querySelector('#capaItens a[href="/municipio?id=2611606"]'); return a && a.getBoundingClientRect().height >= 44 ? a.textContent : ''; });
        confere(/Recife/.test(ac) && /Município/.test(ac) && /Recife/.test(ac2), `${L} o município acompanhado aparece na capa e na Hoje`, { ac, ac2 });
        // capa: a busca, o dia, dois blocos grandes (Governo Federal à esquerda, Congresso ao lado) e quatro menores, à direita no computador,
        // na ordem que o André pediu em 31/12/2026; os 27 estados com bandeira. Os números são os das páginas de onde vieram
        await pg.evaluate(() => document.getElementById('capaUfs').scrollIntoView());   // as bandeiras só são pedidas quando a tela chega perto
        await pg.waitForFunction(() => [...document.querySelectorAll('#capaUfs img')].every(i => i.complete), null, { timeout: 10000 }).catch(() => {});
        await pg.evaluate(() => scrollTo(0, 0));
        const cp = await pg.evaluate(async () => {
          const j = u => fetch('/recortes/' + u).then(r => r.json()), c = await j('capa.json'), g = await j('governo.json'), sup = await j('supremo.json'), larg = document.documentElement.clientWidth;
          const cx = e => { const r = e.getBoundingClientRect(); return { id: e.id, w: Math.round(r.width), h: Math.round(r.height), t: Math.round(r.top), l: Math.round(r.left), b: Math.round(r.bottom), dentro: r.left >= 0 && r.right <= larg + 1 && [...e.querySelectorAll('h2, strong, p, .porta__fig > *, li')].every(x => { const y = x.getBoundingClientRect(); return y.left >= r.left && y.right <= r.right + 1 && y.bottom <= r.bottom + 1; }) }; };
          const cruza = [...document.querySelectorAll('.portas section')].filter(e => { const f = e.querySelector('.porta__fig > *'), ps = [...e.querySelectorAll('p:not(.porta__leg), strong')]; if (!f) return false; const r = f.getBoundingClientRect(); return ps.some(p => { const g = document.createRange(); g.selectNodeContents(p); const y = g.getBoundingClientRect(); return y.width && y.right > r.left + 1 && y.left < r.right - 1 && y.bottom > r.top + 2 && y.top < r.bottom - 2; }); }).map(e => e.id);
          const conta = s => +(document.querySelector(s).firstChild.textContent.replace(/[^\d,]/g, '').replace(',', '.')), ano = c.supremo && c.supremo.ano;
          const ufs = [...document.querySelectorAll('#capaUfs a')], bands = [...document.querySelectorAll('#capaUfs .band')];
          return { grandes: [...document.querySelectorAll('.portas > section')].map(cx), menores: [...document.querySelectorAll('.portas__lado > section')].map(cx), cruza, figs: document.querySelectorAll('#pGoverno .bh li, #pCongresso svg, #pEmendas .cols, #pCidades svg, #pSupremo li').length,
            links: [...document.querySelectorAll('.portas__lado h2 a')].map(a => a.getAttribute('href')).join(), caminhos: [...document.querySelectorAll('.portas > section')].map(e => e.querySelectorAll('.porta__ir a').length).join(),
            ufs: ufs.length, bands: bands.length, imgs: [...document.querySelectorAll('#capaUfs img')].filter(i => !i.complete || !i.naturalWidth).length, busca: document.querySelectorAll('#buscaTopo').length, hoje: document.querySelectorAll('#capaHoje li').length,
            maioria: [c.congresso.deputados.filter(d => d[4] >= 50).length, conta('#pCongresso strong')], livre: [Q.R(g.pastas.reduce((a, p) => a + (((p.livre || {})[g.ano] || [])[0] || 0), 0)), document.querySelector('#pGoverno strong').textContent],
            stf: [ano ? sup.itens.filter(x => x.d.startsWith(ano)).reduce((a, x) => a + x.a.length, 0) : 0, ano ? conta('#pSupremo strong') : 0] };
        });
        const [ga, gb] = cp.grandes, me = cp.menores, larga = w > 1080, bate = l => l[0] === l[1];
        confere(cp.grandes.map(x => x.id).join() === 'pGoverno,pCongresso' && me.map(x => x.id).join() === 'pEmendas,pCidades,pSupremo,pBriefing' && [...cp.grandes, ...me].every(x => x.dentro) && !cp.cruza.length && cp.links === '/emendas,/estados,/congresso/supremo,/briefing' && cp.caminhos === '4,4' && cp.figs >= 9
          && (!larga || (ga.w === gb.w && ga.h === gb.h && ga.l < gb.l && me.every(x => x.l > gb.l + gb.w && x.w < ga.w && x.h === me[0].h) && Math.abs(me[0].t - ga.t) <= 1 && Math.abs(me[3].b - ga.b) <= 1)), `${L} a capa traz Governo Federal e Congresso grandes e, menores, Emendas, Estados e municípios, STF e Briefing, sem nada por cima nem para fora${larga ? ', na mesma altura' : ''}`, cp);
        confere(bate(cp.maioria) && bate(cp.livre) && bate(cp.stf) && cp.ufs === 27 && cp.bands === 27 && !cp.imgs && cp.busca === 1 && cp.hoje >= 1, `${L} os números dos blocos são os das páginas (${cp.livre[1]}, ${cp.maioria[1]} deputados, ${cp.stf[1]} ações), com a busca, o dia e os 27 estados`, cp);
        await vai('/municipios?uf=PE&porte=5');
        const n1 = await pg.textContent('#total b');
        if (await pg.isVisible('.filtros__bt')) await pg.click('.filtros__bt');   // no celular os campos ficam atrás do botão
        await pg.selectOption('[name="porte"]', ''); await pg.waitForTimeout(200);
        const li = await pg.evaluate(() => ({ url: location.search, n: document.querySelector('#total b').textContent, links: document.querySelectorAll('#t a[href^="/municipio?id=26"]:not([href*="aba="])').length }));   // o "a confirmar" também leva à ficha
        confere(+n1 >= 1 && +n1 < 10 && li.n === '185' && li.url === '?uf=PE' && li.links === (w > 860 ? 50 : 15), `${L} os filtros da lista valem e vão para a URL`, { n1, ...li });
        // a página abre com a primeira parte dos dados: a frase, o mapa e os gráficos não esperam a lista, que chega depois; quem troca de corte antes disso espera
        const segunda = '**/recortes/municipios_2.json*'; let solta; await pg.route(segunda, async r => { await new Promise(k => { solta = k; }); r.continue(); });
        await pg.goto(base + '/municipios', { waitUntil: 'domcontentloaded', timeout: 60000 }); await pg.waitForFunction(() => { const c = document.querySelector('#mapaM canvas'); return c && c.width > 300; }, null, { timeout: 20000 }); await pg.waitForTimeout(300);
        const parteUm = await pg.evaluate(() => ({ total: document.querySelector('#total b').textContent, barras: document.querySelectorAll('#cif [data-f="regiao"]').length, lista: document.getElementById('t').textContent, partido: document.querySelector('[name="partido"]').disabled }));
        await pg.click('.cab .abas a[href="/municipios?aba=prefeitos"]'); await pg.waitForTimeout(200); const espera = await pg.evaluate(() => document.getElementById('corpo').textContent.trim());
        solta(); await pg.waitForSelector('#t a'); const parteDois = await pg.evaluate(() => ({ url: location.search, tit: document.querySelector('#cif h2').textContent, partidos: document.querySelectorAll('[name="partido"] option').length, livre: !document.querySelector('[name="partido"]').disabled }));
        await pg.unroute(segunda);
        confere(parteUm.total === '5.571' && parteUm.barras === 5 && parteUm.lista === 'Carregando a lista…' && parteUm.partido && espera === 'Carregando os municípios…' && /aba=prefeitos/.test(parteDois.url) && /prefeito de hoje/.test(parteDois.tit) && parteDois.partidos > 15 && parteDois.livre, `${L} Municípios: a frase, o mapa e os gráficos abrem antes da lista, e o corte pedido antes dela aparece quando ela chega`, { parteUm, espera, parteDois });
        // os gráficos do alto somam o total e filtram a lista
        await vai('/municipios?medida=populacao');
        const ba = await pg.evaluate(() => { const k = t => +t.replace(/\D/g, ''), b = [...document.querySelectorAll('#cif [data-f="porte"] > b')].map(x => k(x.textContent)); return { total: k(document.querySelector('#total b').textContent), soma: b.reduce((a, x) => a + x, 0), maiores: b[4], regioes: [...document.querySelectorAll('#cif [data-f="regiao"] > b')].reduce((a, x) => a + k(x.textContent), 0) }; });
        if (w <= 860) await pg.click('#cif [data-rec="porte"] .rec');   // no celular o quadro por tamanho começa recolhido
        await pg.click('#cif [data-f="porte"][data-v="5"]'); await pg.waitForTimeout(200);
        const bb = await pg.evaluate(() => ({ url: location.search, lista: document.querySelector('#t .contagem').textContent, ligado: document.querySelector('#cif [data-f="porte"][data-v="5"]').getAttribute('aria-pressed') }));
        confere(ba.total > 5500 && ba.total === ba.soma && ba.total === ba.regioes && /porte=5/.test(bb.url) && /medida=populacao/.test(bb.url) && bb.lista.startsWith(`${ba.maiores} `) && bb.ligado === 'true', `${L} Municípios: as barras por tamanho e por região somam o total (${ba.total}) e filtram a lista`, { ...ba, ...bb });
        // o mapa do país por município: a tela pintada nos cinco tons, 27 estados que se clicam, a cidade embaixo do cursor, a medida na
        // URL, os números por região iguais aos da base e um quadro por estado
        await vai('/municipios'); await pg.waitForFunction(() => { const c = document.querySelector('#mapaM canvas'); return c && c.width > 300; });
        const mp = await pg.evaluate(async () => {
          const c = document.querySelector('#mapaM canvas'), px = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, r = document.getElementById('mapaM').getBoundingClientRect();
          const tons = [1, 2, 3, 4, 5].map(x => P.cor('mapa-' + x).match(/\w\w/g).map(h => parseInt(h, 16))), quantos = [0, 0, 0, 0, 0]; let pintados = 0;   // na tela pequena a borda mistura os tons: vale o mais perto
          for (let i = 0; i < px.length; i += 4 * 13) if (px[i + 3] > 250) { pintados++; const j = tons.findIndex(t => t.every((v, k) => Math.abs(v - px[i + k]) < 5)); if (j >= 0) quantos[j]++; }
          const g = await (await fetch('/recortes/mapa/municipios.json')).json(), b = await (await fetch('/recortes/municipios.json')).json(), pos = Object.fromEntries(b.campos.map((k, i) => [k, i]));
          const fila = document.querySelector('.rola'), f = fila.getBoundingClientRect();
          return { partes: quantos.map(q => +(100 * q / pintados).toFixed(1)), ufs: document.querySelectorAll('#mapaM a[data-uf]').length, bts: fila.children.length, umaFila: innerWidth > 860 || f.height < 60, legenda: document.querySelectorAll('#cif .escala span').length, larg: Math.round(r.width), desenho: g.m.length, base: b.linhas.length, fora: b.linhas.filter(l => !g.m.some(m => m[0] === l[pos.id])).map(l => l[pos.nome]), aviso: document.getElementById('mapaFora').textContent };
        });
        confere(mp.partes.every(x => x >= 2) && mp.ufs === 27 && mp.bts === 9 && mp.umaFila && mp.legenda === 5 && mp.larg > 300 && mp.fora.length <= 3 && mp.desenho + mp.fora.length === mp.base && mp.fora.every(x => mp.aviso.includes(x)), `${L} o mapa do país pinta ${mp.desenho} das ${mp.base} cidades em cinco tons, com nove medidas, e diz quem ficou fora do desenho (${mp.fora.join(', ')})`, mp);
        if (w > 860) {   // no computador o cursor diz a cidade
          const q = await pg.evaluate(() => { const c = document.querySelector('#mapaM .mbr'); c.scrollIntoView({ block: 'center' }); const r = c.getBoundingClientRect(); return [r.left + r.width * .42, r.top + r.height * .3]; });
          await pg.mouse.move(q[0], q[1]); await pg.mouse.move(q[0] + 2, q[1] + 2); await pg.waitForTimeout(250);
          const dc = await pg.evaluate(() => { const t = document.querySelector('#dicaF:not([hidden])'); return { d: document.querySelector('#mapaM .mbr').dataset.d || '', risco: (document.querySelector('.mbr__m').getAttribute('d') || '').length, vista: !!t && t.getBoundingClientRect().width > 60 && t.textContent }; });
          confere(/ PA<br>|<\/b> PA/.test(dc.d) && /habitantes/.test(dc.d) && dc.risco > 20 && dc.vista, `${L} o cursor no mapa diz a cidade e o valor dela (${dc.vista})`, dc);
        }
        await pg.click('[data-med="idh"]'); await pg.waitForTimeout(250);
        const lerMed = () => pg.evaluate(async () => {
          const b = await (await fetch('/recortes/municipios.json')).json(), r = await (await fetch('/recortes/municipios_ref.json')).json(), k = Object.fromEntries(b.campos.map((x, i) => [x, i])), meio = v => { v.sort((a, c) => a - c); const h = v.length >> 1; return v.length % 2 ? v[h] : (v[h - 1] + v[h]) / 2; };
          const nordeste = ['AL', 'BA', 'CE', 'MA', 'PB', 'PE', 'PI', 'RN', 'SE'], ls = b.linhas.filter(l => nordeste.includes(l[k.uf]) && l[k.idh] != null).map(l => l[k.idh]), sel = document.querySelector('.rola [aria-pressed="true"]'), s = sel.getBoundingClientRect();
          const colunas = [...document.querySelectorAll('.hst [data-d]')].map(x => +x.dataset.d.split('<br>')[1].replace(/\D/g, ''));
          return { url: location.search, tit: document.querySelector('#cif h2').textContent, sel: sel.textContent, vista: s.left >= 0 && s.right <= innerWidth, tela: document.querySelector('#cif [data-f="regiao"][data-v="Nordeste"] b').textContent, base: meio(ls).toFixed(3).replace('.', ','),
            soma: colunas.reduce((a, x) => a + x, 0), com: b.linhas.filter(l => l[k.idh] != null).length, faixas: [...document.querySelectorAll('#cif h2')].some(h => h.textContent === 'Quantas cidades em cada faixa'), coluna: [...document.querySelectorAll('#t th')].map(x => x.textContent).join('|') };
        });
        const md = await lerMed();
        confere(/medida=idh/.test(md.url) && /IDH/.test(md.tit) && md.sel === 'IDH' && md.vista && md.tela === md.base && md.soma === md.com && md.faixas && (w < 861 || /IDH, 2010/.test(md.coluna)), `${L} a medida escolhida vai para a URL e troca o mapa, as regiões (Nordeste, ${md.tela}), a distribuição (${md.soma} cidades) e a coluna da lista`, md);
        await pg.evaluate(() => document.querySelector('#mapaM a[data-uf="TO"]').dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }))); await pg.waitForSelector('#mapaM svg a[href^="/municipio?id=17"]');
        const uc = await pg.evaluate(() => ({ url: location.search, campo: document.querySelector('[name="uf"]').value, cidades: document.querySelectorAll('#mapaM svg a[href^="/municipio?id=17"]').length, larg: Math.round(document.querySelector('#mapaM svg').getBoundingClientRect().width), total: document.querySelector('#total b').textContent, estado: !!document.querySelector('#cif a[href="/estado?uf=TO"]') }));
        await pg.click('[data-pais]'); await pg.waitForSelector('#mapaM a[data-uf]');
        const vo = await pg.evaluate(() => ({ url: location.search, campo: document.querySelector('[name="uf"]').value }));
        confere(/uf=TO/.test(uc.url) && /medida=idh/.test(uc.url) && uc.campo === 'TO' && uc.cidades === 139 && uc.total === '139' && uc.larg > 200 && uc.estado && !/uf=/.test(vo.url) && !vo.campo, `${L} clicar num estado do mapa mostra as ${uc.cidades} cidades dele, e dá para voltar ao país`, { uc, vo });
        // o mapa de quem governa: a barra do partido troca o desenho, e o que falta confirmar aparece à parte, com os números da base
        await vai('/municipios?aba=prefeitos'); await pg.waitForFunction(() => { const c = document.querySelector('#mapaM canvas'); return c && c.width > 300; });
        const g0 = await pg.evaluate(() => ({ tit: document.querySelector('#cif h2').textContent, leg: document.querySelectorAll('#cif .escala-cx .leg2 span').length, p: document.querySelector('#cif [data-f="partido"]').dataset.v }));
        await pg.click('#cif [data-f="partido"]'); await pg.waitForTimeout(300);
        const g1 = await pg.evaluate(async p => {
          const b = await (await fetch('/recortes/municipios.json')).json(), k = Object.fromEntries(b.campos.map((x, i) => [x, i])), ns = [...document.querySelectorAll('#total b')].map(x => +x.textContent.replace(/\D/g, ''));
          return { url: location.search, tit: document.querySelector('#cif h2').textContent, ns, base: [b.linhas.filter(l => l[k.cargo_part] === p).length, b.linhas.filter(l => l[k.cargo_sit] === 'a_confirmar' && l[k.pref_part] === p).length], leg: document.querySelectorAll('#cif .escala-cx .leg2 span').length };
        }, g0.p);
        confere(/prefeito de hoje/.test(g0.tit) && g0.leg === 3 && /partido=/.test(g1.url) && /^Prefeituras d/.test(g1.tit) && g1.ns[0] === g1.base[0] && g1.ns[1] === g1.base[1] && g1.leg === 2, `${L} o mapa dos prefeitos acompanha o partido: ${g1.tit}, ${g1.ns[0]} conferidas e ${g1.ns[1]} a confirmar`, { g0, g1 });
        await vai('/estados?medida=idade'); await pg.waitForSelector('#mapaPais svg a');
        const et = await pg.evaluate(async () => {
          const b = await (await fetch('/recortes/estados.json')).json(), k = Object.fromEntries(b.campos.map((x, i) => [x, i])), l = b.linhas.slice().sort((a, c) => c[k.idade] - a[k.idade] || c[k.pop] - a[k.pop]), s = document.querySelector('.rola [aria-pressed="true"]').getBoundingClientRect();
          return { tit: document.querySelector('#ordem h2').textContent, li: document.querySelectorAll('#ordem li').length, topo: document.querySelector('#ordem li').textContent, valor: `${l[0][k.idade]} anos`, vista: s.left >= 0 && s.right <= innerWidth, legenda: [...document.querySelectorAll('#mapaPais .escala span')].map(x => x.textContent), tons: new Set([...document.querySelectorAll('#mapaPais svg path')].map(p => getComputedStyle(p).fill)).size, coluna: /IDH, 20\d\d/.test(document.querySelector('#t').textContent) };
        });
        confere(/Idade mediana/.test(et.tit) && et.li >= 12 && et.topo.includes(et.valor) && et.vista && et.legenda.length === 5 && new Set(et.legenda).size === 5 && et.tons >= 4 && (w < 861 || et.coluna), `${L} Estados: a idade no mapa e na ordem (primeiro, ${et.topo.replace(/(\d+ anos)$/, ', $1')}), com faixas que não se repetem (${et.legenda.join(' | ')})`, et);
        await vai('/municipios?prefeito=mudou'); await pg.waitForSelector('#t a');
        const mu = await pg.evaluate(() => { const ls = [...document.querySelectorAll('#t tbody tr, #t .blk')].map(x => x.textContent); return { url: location.search, sel: document.querySelector('[name="prefeito"]').value, n: +document.querySelector('#total b').textContent.replace(/\D/g, ''),
          certos: ls.length > 0 && ls.every(t => /eleição suplementar|vice que assumiu|vice em exercício|interino|assumiu depois/i.test(t)) }; });
        if (await pg.isVisible('.filtros__bt')) await pg.click('.filtros__bt'); await pg.selectOption('[name="prefeito"]', 'confirmar'); await pg.waitForTimeout(200);
        const du = await pg.evaluate(() => ({ url: location.search, links: document.querySelectorAll('#t a[href$="aba=politica"]').length }));
        confere(mu.sel === 'mudou' && mu.n > 20 && mu.n < 600 && mu.certos && /prefeito=confirmar/.test(du.url) && du.links > 0, `${L} a lista separa quem mudou desde a eleição e quem está a confirmar`, { ...mu, ...du });
        await vai('/dados');
        const co = await pg.evaluate(() => { const b = document.getElementById('prefeitos'); return b ? [...b.querySelectorAll('.regs strong')].map(x => x.textContent).concat([...b.querySelectorAll('#tProva tbody tr, #tProva .blk')].map(x => x.textContent)) : []; });
        confere(co.length === 7 && co.every(x => /\d/.test(x)), `${L} a saúde dos dados mostra quantos prefeitos estão confirmados e com que prova`, co);
        await vai('/emendas?aba=municipios&uf=PE'); await pg.waitForSelector('#tMun a');
        const em = await pg.evaluate(() => ({ sem: /R\$ [\d,]+ [bm]ilh(ão|ões) com cidade definida, em \d+ municípios/.test(document.getElementById('cif').innerText.replace(/\s+/g, ' ')), links: document.querySelectorAll('#tMun a[href^="/municipio?id=26"]').length, fora: document.querySelectorAll('#tMun a[href^="/municipio?id="]:not([href*="=26"])').length }));
        confere(em.sem && em.links >= 20 && !em.fora, `${L} emendas por município, com a frase do que tem cidade definida`, em);
        // resumo das emendas: o cartão de quem mandou e o ano trocam a página inteira e ficam na URL; os cartões somam o total; cada
        // autor aparece com a foto, ou com as iniciais quando a foto não baixou (PAINEL.sem_foto)
        await vai('/emendas'); await pg.waitForSelector('#emTipos [data-tipo]');
        const lerResumo = () => pg.evaluate(() => ({ url: location.search, tit: document.querySelector('#resumo h2').textContent, n: [...document.querySelectorAll('#emTipos .sub')].map(x => +x.textContent.replace(/\D/g, '')), marcado: document.querySelector('#emTipos [aria-pressed="true"]').dataset.tipo, rostos: document.querySelectorAll('#resumo .rk .av').length, trocados: [...document.querySelectorAll('#resumo .rk li')].filter(li => { const a = li.querySelector('a[href^="/parlamentar?id="]'); return a && !!li.querySelector('img.av') === PAINEL.sem_foto.includes(new URL(a.href).searchParams.get('id')); }).length, ufs: document.querySelectorAll('#resumo .mapa-em svg a').length, novos: document.querySelectorAll('#resumo .emt tbody tr').length }));
        const r0 = await lerResumo();
        await pg.click('#emTipos [data-tipo="s"]'); await pg.waitForFunction(t => document.querySelector('#resumo h2').textContent !== t, r0.tit, { timeout: 15000 });
        const r1 = await lerResumo();
        await pg.click('#resumo [data-ano="2024"]'); await pg.waitForFunction(t => document.querySelector('#resumo h2').textContent !== t, r1.tit, { timeout: 15000 });
        const r2 = await lerResumo();
        confere(r0.n[0] === r0.n.slice(1).reduce((a, b) => a + b, 0) && r0.rostos >= 16 && !r0.trocados && !r1.trocados && r0.ufs === 27 && r0.novos === 10 && r1.marcado === 's' && /casa=senado/.test(r1.url) && /ano=2024/.test(r2.url) && /casa=senado/.test(r2.url) && /em 2024/.test(r2.tit), `${L} o resumo das emendas troca de autor e de ano, e os tipos somam o total (${r0.n.join(', ')})`, { r0, r1, r2 });
        // do Resumo para as outras abas, sem recarregar: o mapa aparece na aba, e a lista por habitante abre inteira, com os mesmos valores da tabela
        // (André, 25/12/2026: o mapa saía em branco, desenhado no Resumo escondido, e a lista parava nos dez primeiros). 2025 é ano com os 27
        await vai('/emendas?ano=2025'); await pg.waitForSelector('#resumo .mapa-em svg a');
        const irPara = k => pg.evaluate(k => [...document.querySelectorAll('.cab .abas a')].find(a => new URL(a.href).searchParams.get('aba') === k).click(), k);
        const lerFig = () => pg.evaluate(() => { const fig = document.getElementById('fig'), m = fig.querySelector('.mapa-em').getBoundingClientRect(), v = [...fig.querySelectorAll('.bh li')].map(li => li.children[1].textContent), num = v.map(t => +t.replace(/\D/g, '')), tab = document.getElementById('t').textContent;
          return { areas: fig.querySelectorAll('.mapa-em svg a').length, mapa: [Math.round(m.width), Math.round(m.height)], linhas: v.length, ordem: num.every((x, i) => !i || x <= num[i - 1]), naTabela: v.filter(t => tab.includes(t)).length, falta: fig.querySelectorAll('[data-abre]').length, csv: fig.querySelectorAll('[data-csvq]').length }; });
        await irPara('estados'); await pg.waitForSelector('#fig .mapa-em svg a', { timeout: 15000 });
        const emUf = [await lerFig()]; await pg.click('#fig [data-abre]'); emUf.push(await lerFig());
        confere(emUf.every(x => x.areas === 27 && x.mapa[0] > 300 && x.mapa[1] > 300 && x.ordem && x.csv === 1 && x.naTabela === x.linhas) && emUf[0].linhas === 10 && emUf[0].falta === 1 && emUf[1].linhas === 27 && !emUf[1].falta, `${L} do Resumo para "Por estado", o mapa aparece, e a lista por habitante abre com os 27`, emUf);
        await irPara('municipios'); await pg.waitForSelector('#tMun a');
        if (w === 390) await pg.click('.filtros__bt');
        await pg.selectOption('#f [name="uf"]', 'PE'); await pg.waitForSelector('#fig .mapa-em svg a', { timeout: 15000 });
        const emPe = [await lerFig()]; await pg.click('#fig [data-abre]'); emPe.push(await lerFig());
        confere(emPe.every(x => x.areas === 185 && x.mapa[0] > 300 && x.mapa[1] > 90 && x.ordem) && emPe[0].linhas === 10 && emPe[1].linhas > 100 && !emPe[1].falta, `${L} e com um estado escolhido, o mapa dele, com a lista de todas as cidades (${emPe[1].linhas})`, emPe);
        // as listas por estado da página do partido também abrem inteiras: a soma é a bancada da Câmara e o total de eleitos
        const doPartido = [];
        for (const [ab, tit] of [['bancada', 'Estados com mais deputados'], ['prefeitos', 'Estados com mais prefeitos']]) {
          await vai('/partido?sigla=PT&aba=' + ab);
          const q = pg.locator('.q:visible', { has: pg.locator(`h2:text-is("${tit}")`) }); await q.locator('[data-abre]').click();
          doPartido.push(await q.evaluate((q, ab) => { const v = e => +e.textContent.replace(/ de .*/, '').replace(/\D/g, ''); return { linhas: q.querySelectorAll('.bh li').length, soma: [...q.querySelectorAll('.bh li')].reduce((t, li) => t + v(li.children[1]), 0), total: v(ab === 'bancada' ? q.closest('.fx').querySelector('.bh li').children[1] : q.closest('.fx').querySelector('h2 b')), falta: q.querySelectorAll('[data-abre]').length }; }, ab));
        }
        confere(doPartido.every(x => x.linhas > 9 && x.soma === x.total && !x.falta), `${L} no partido, as listas por estado abrem inteiras e somam o total (${doPartido.map(x => x.soma).join(' e ')})`, doPartido);
        await vai('/emendas?aba=autores'); await pg.waitForSelector('#t .pes, #t .lc');
        const fechado = await pg.evaluate(() => ({ bt: document.querySelector('.filtros__bt').offsetHeight, campo: document.querySelector('#f [name="uf"]').offsetHeight, limpa: document.getElementById('limpa').offsetHeight }));
        if (w === 390) await pg.click('.filtros__bt');
        await pg.selectOption('#f [name="uf"]', 'PE'); await pg.waitForTimeout(300);
        const aberto = await pg.evaluate(() => ({ url: location.search, bt: document.querySelector('.filtros__bt').textContent, campo: document.querySelector('#f [name="uf"]').offsetHeight, limpa: document.getElementById('limpa').offsetHeight, linhas: document.querySelectorAll('#t a[href^="/parlamentar"]').length }));
        confere((w === 390 ? fechado.bt >= 44 && !fechado.campo : !fechado.bt && fechado.campo >= 44) && !fechado.limpa && aberto.limpa > 0 && aberto.campo >= 44 && /uf=PE/.test(aberto.url) && /1/.test(aberto.bt) && aberto.linhas > 5, `${L} os filtros ficam ${w === 390 ? 'atrás de um botão que diz quantos estão em uso' : 'à vista, em linha'}, e "Limpar" só aparece com filtro ligado`, { fechado, aberto });
        await vai('/parlamentar?id=senado-5008&aba=emendas'); await pg.waitForSelector('#tMun a', { timeout: 15000 });
        const pa = await pg.evaluate(() => ({ links: document.querySelectorAll('#tMun a[href^="/municipio?id="]').length, txt: document.getElementById('municipios').textContent }));
        confere(pa.links === 10 && /sem município identificado/.test(pa.txt) && /Uma coluna não explica a outra/.test(pa.txt), `${L} a ficha do parlamentar traz votos e emendas por município`, { links: pa.links });
        // mapa de estado comprido: cabe numa tela e a lista ao lado acompanha a altura dele; no Amapá, as faixas da legenda não se repetem
        await vai('/estado?uf=TO'); await pg.waitForSelector('.mv path', { timeout: 15000 });
        const alto = await pg.evaluate(() => { const m = document.querySelector('.mv').getBoundingClientRect(), g = document.querySelector('.mv').closest('.q').getBoundingClientRect(), l = document.querySelector('.mv').closest('.q').nextElementSibling, u = l.lastElementChild.getBoundingClientRect(); return { mapa: Math.round(m.height), vazio: Math.round(g.bottom - u.bottom), linhas: l.querySelectorAll('.bh > *').length }; });
        confere(alto.mapa <= 640 && (w === 390 || alto.vazio < 130), `${L} o mapa do Tocantins cabe na tela (${alto.mapa} px) e a lista ao lado acompanha`, alto);
        await vai('/estado?uf=AP&aba=municipios&mapa=bolsa'); await pg.waitForSelector('#mapaE svg a', { timeout: 15000 });
        const lg = await pg.evaluate(() => [...document.querySelectorAll('#mapaE .leg2 span')].map(x => x.textContent.trim()));
        confere(lg.length >= 5 && new Set(lg).size === lg.length && !lg.some(t => { const m = t.replace(/R\$ /g, '').match(/^(.+) a (.+)$/); return m && m[1] === m[2]; }), `${L} a legenda do mapa do Amapá não repete limite`, { lg });
        await vai('/estado?uf=PE&aba=politica');
        const nBanc = await pg.evaluate(async () => { const d = await (await fetch('/recortes/uf/PE.json')).json(); return { tela: document.querySelectorAll('#bancada a[href^="/parlamentar"]').length, base: d.banc.length }; });
        if (nBanc.base > 12) {   // no papel, a lista cortada diz de quantos; aberta, a nota some
          const nota = async () => { await pg.emulateMedia({ media: 'print' }); const x = await pg.evaluate(() => { const e = document.querySelector('#bancada .so-papel'); return e && e.getClientRects().length ? e.innerText : ''; }); await pg.emulateMedia({ media: null }); return x; }, cortada = await nota();
          await pg.click('#bancada [data-abre]');
          const inteira = await nota();
          confere(cortada.startsWith(`${nBanc.tela} de ${nBanc.base} nesta folha`) && !inteira, `${L} na folha impressa, a lista cortada diz quantos foram (${cortada.split('.')[0]})`, { cortada, inteira });
        }
        await pg.click('#aba-municipios'); await pg.waitForSelector('#mapaE svg a'); await pg.click('[data-med="repasses"]'); await pg.waitForTimeout(300);
        await pg.fill('#qCidade', 'olinda'); await pg.waitForTimeout(400);
        const es = await pg.evaluate(() => ({ url: location.search, cidades: document.querySelectorAll('#mapaE svg a').length, linhas: [...document.querySelectorAll('#tCidades tbody tr')].map(t => t.textContent) }));
        confere(/mapa=repasses/.test(es.url) && /q=olinda/.test(es.url) && es.cidades >= 184 && es.linhas.length === 1 && /Olinda/.test(es.linhas[0]) && nBanc.tela === Math.min(12, nBanc.base), `${L} a ficha do estado traz a bancada, o mapa de ${es.cidades} cidades troca de assunto e a lista filtra pelo nome`, { ...es, nBanc });
        await pg.click('#aba-repasses'); await pg.waitForTimeout(300);
        const re = await pg.evaluate(() => ({ url: location.search, fpm: /Fundo de Participação dos (Municípios|Estados)/.test(document.getElementById('painel-repasses').textContent) }));
        confere(/aba=repasses/.test(re.url) && re.fpm, `${L} os repasses do estado aparecem por tipo de transferência`, re);
        // os programas do estado: o mapa e a lista das 15 cidades trocam juntos e ficam na URL, por habitante a ordem é outra, as colunas
        // somam o total de moradias e os tipos de obra somam o Novo PAC. Sem uma das quatro fontes nesta coleta, vale o que houver
        await vai('/estado?uf=PE&aba=programas'); await pg.waitForSelector('#progL .fila li, #progL li');
        const lerProg = () => pg.evaluate(async () => {
          const [d, ref, nm] = await Promise.all(['estado/PE', 'municipios_ref', 'nomes'].map(async a => (await fetch(`/recortes/${a}.json`)).json())), p = d.prog, k = new URLSearchParams(location.search).get('programa') || 'bolsa', hab = !!document.querySelector('#progL [data-v="habitante"][aria-pressed="true"]');
          const c = p.cid[k === 'bolsa' ? 'bf' : k], t = document.getElementById('painel-programas'), larg = document.documentElement.clientWidth;
          return { url: location.search, fontes: ['bf', 'mcmv', 'pac', 'mm'].filter(x => ref[x]).length, reguas: t.querySelectorAll('.regs > button').length, mapa: t.querySelectorAll('#progM svg a').length, tit: t.querySelector('#progL h2').textContent,
            ids: [...t.querySelectorAll('#progL li a')].filter(a => a.offsetParent).map(a => a.getAttribute('href').split('=')[1]), base: (hab ? c[1] : c[0]).slice(0, 15).map(x => x[0]), hab,
            anos: ref.mcmv ? p.mcmv.anos.reduce((a, x) => a + x[1], 0) === p.mcmv.ogu.uh : true, colunas: t.querySelectorAll('#mcmv .cols--18 > *').length,
            pac: ref.pac ? Math.abs(p.pac.programas.reduce((a, x) => a + x[2], 0) - (p.pac.municipios || [0, 0])[1] - (p.pac.outros || [0, 0])[1]) < 1 : true, tipos: ref.pac ? new Set(p.pac.programas.map(x => nm.pac[x[0]][1])).size : 0, linhas: t.querySelectorAll('#novo-pac .bh li').length,
            csv: t.querySelectorAll('[data-csvq]').length, dentro: [...t.querySelectorAll('.q')].every(q => { const r = q.getBoundingClientRect(); return !r.width || r.left >= 0 && r.right <= larg + 1; }) };
        });
        const p1 = await lerProg(), bts = await pg.locator('#painel-programas [data-prog]').count();
        await pg.locator('#painel-programas [data-prog]').last().click(); await pg.waitForTimeout(250);
        const p2 = await lerProg();
        await pg.locator('#progL button', { hasText: /^Por / }).click(); await pg.waitForTimeout(250);
        const p3 = await lerProg(), igual = x => x.ids.length === 15 && x.ids.join() === x.base.join();
        confere(p1.fontes === 4 ? p1.reguas === 4 && bts === 4 && p1.anos && p1.colunas >= 18 && p1.pac && p1.linhas === Math.min(8, p1.tipos) && p1.csv >= 4 : p1.reguas === p1.fontes, `${L} os programas do estado: ${p1.reguas} comparações, moradias por ano e ${p1.tipos} tipos de obra que somam o total`, p1);
        confere(p1.mapa >= 184 && igual(p1) && /programa=/.test(p2.url) && p2.tit !== p1.tit && igual(p2) && p3.hab && igual(p3) && p3.ids.join() !== p2.ids.join() && [p1, p2, p3].every(x => x.dentro), `${L} o mapa e as 15 cidades trocam de programa, com a opção por habitante (${p2.tit})`, { p1: p1.ids, p2, p3: p3.ids });
        // a cidade ao lado do estado e do país; o valor que a fonte traz com zeros a mais aparece sem número e fora da soma
        const duvida = await pg.evaluate(async () => { for (const uf of ['PA', 'SP', 'PR']) { const d = await (await fetch(`/recortes/estado/${uf}.json`)).json(), x = ((d.prog || {}).pac || {}).a_conferir; if (x && x.length) return x[0][0]; } return null; });
        await vai(`/municipio?id=${duvida || '2611606'}&aba=programas`); await pg.waitForSelector('#painel-programas .q');
        const cd = await pg.evaluate(async id => {
          const m = await (await fetch(`/recortes/municipio/${id}.json`)).json(), pac = m.prog.pac, t = document.getElementById('painel-programas'), pares = [...t.querySelectorAll('h3')].filter(h => /Parte da população|por mil habitantes|por 10 mil/.test(h.textContent)).map(h => h.nextElementSibling.querySelectorAll('li').length);
          return { pares, duvidas: pac ? pac.lista.filter(x => x[6]).length : 0, soma: pac ? Math.abs(pac.lista.filter(x => !x[6]).reduce((a, x) => a + x[4], 0) - pac.valor) < 1 : true, tela: [...t.querySelectorAll('#novo-pac .bh li')].filter(l => /valor a conferir/.test(l.textContent)).length, nota: /Fora da soma/.test(t.textContent) };
        }, duvida || '2611606');
        confere(cd.pares.length >= 1 && cd.pares.every(x => x === 3) && (!duvida || cd.duvidas > 0) && cd.tela === cd.duvidas && cd.nota === cd.duvidas > 0 && (!cd.duvidas || cd.soma), `${L} os programas da cidade ao lado do estado e do país${cd.duvidas ? `, com ${cd.duvidas} valor(es) a conferir fora da soma` : ''}`, cd);
        // moradias: entregues e por entregar somam as contratadas; as de contrato desfeito ficam fora da conta, e a página diz quantas são
        for (const [rota, arq] of [['/municipio?id=3304557', 'municipio/3304557'], ['/estado?uf=PA', 'estado/PA']]) {
          await vai(`${rota}&aba=programas`); await pg.waitForSelector('#painel-programas .q');
          const mo = await pg.evaluate(async arq => {
            const x = ((await (await fetch(`/recortes/${arq}.json`)).json()).prog || {}).mcmv, o = x && x.ogu, c = document.getElementById('mcmv'), fmt = v => v.toLocaleString('pt-BR');
            return !o || !c ? null : { soma: o.entregues + o.vigentes === o.uh, tit: c.querySelector('h2').textContent, certo: `${fmt(o.entregues)} de ${fmt(o.uh)}`, desfeitas: o.desfeitas || 0, aviso: (c.textContent.match(/Fora da conta, ([\d.]+) moradia/) || [0, '0'])[1], quer: fmt(o.desfeitas || 0) };
          }, arq);
          if (mo) confere(mo.soma && mo.tit.includes(mo.certo) && mo.aviso === mo.quer, `${L} ${rota}: ${mo.certo} moradias entregues${mo.desfeitas ? `, com ${mo.quer} de contrato desfeito fora da conta` : ''}`, mo);
        }
        // as contas da prefeitura: uma coluna por ano declarado, e o ano que não se sustenta sai do desenho com a página dizendo qual foi
        await vai('/municipio?id=3170701&aba=repasses'); await pg.waitForSelector('#painel-repasses .q');
        const ct = await pg.evaluate(async () => {
          const p = (await (await fetch('/recortes/municipio/3170701.json')).json()).perfil || {}, t = document.getElementById('painel-repasses'), h = [...t.querySelectorAll('h3')].find(x => /receita, ano a ano/.test(x.textContent));
          return { anos: (p.rec || []).filter(Boolean).length, fora: p.rec_fora || [], colunas: h ? [...h.parentElement.querySelectorAll('.cols--18 .e')].filter(e => getComputedStyle(e).visibility === 'visible' && e.getBoundingClientRect().height >= 2).length : 0, nota: (t.textContent.match(/Fora dos gráficos[^.]*/) || [''])[0] };
        });
        confere(ct.colunas === ct.anos && !!ct.nota === ct.fora.length > 0 && ct.fora.every(a => ct.nota.includes(a)), `${L} a receita da prefeitura em ${ct.colunas} anos${ct.fora.length ? `, e a página diz por que ${ct.fora.join(' e ')} ${ct.fora.length > 1 ? 'saíram' : 'saiu'}` : ''}`, ct);
      } catch (e) { confere(false, `${L} interações`, { erro: e.message.slice(0, 300) }); }
      await ctx.close();
    }
    // larguras entre os pontos medidos nas rotas: nenhuma tabela, barra ou texto sai do próprio bloco e cobre o vizinho
    // (24/12/2026: a tabela das cinco regiões passava 43 pixels para cima da coluna ao lado, em 900)
    for (const r of so('meio', ['/', '/congresso', '/estados', '/emendas', '/municipios?aba=programas', '/parlamentar?id=camara-160541', '/municipio?id=2611606', '/estado?uf=SP', '/partido?sigla=PT', '/congresso/bancadas'])) {
      const pg = await nav.newPage({ extraHTTPHeaders: extra }), ruins = [];
      try {
        await pg.setViewportSize({ width: 1280, height: 900 });
        await pg.goto(base + r, { waitUntil: 'networkidle', timeout: 60000 });
        for (const w of [640, 900, 1000, 1081, 1180, 1200, 1366]) {
          await pg.setViewportSize({ width: w, height: 900 }); await pg.waitForTimeout(150);
          ruins.push(...await pg.evaluate(w => [...document.querySelectorAll('.tq,.q > *,.bh li,.rk li')].filter(e => e.offsetParent !== null).map(e => {
            const p = e.closest('.q') || e.parentElement, sai = Math.round(e.getBoundingClientRect().right - p.getBoundingClientRect().right);
            return sai > 1 ? `${w}: ${e.className || e.tagName} passa ${sai} px em “${(p.querySelector('h2') || {}).textContent || ''}”` : null;
          }).filter(Boolean).slice(0, 4).concat([...document.querySelectorAll('.abas--pg :is(span,small)')].filter(e => e.offsetParent !== null && e.scrollWidth > e.clientWidth).map(e => `${w}: “${e.textContent}” cortado na aba`)), w));
        }
      } catch (e) { ruins.push(e.message.slice(0, 200)); }
      confere(!ruins.length, `${r}: nada sai do próprio bloco nem é cortado na aba entre 640 e 1.366 pixels`, ruins);
      await pg.close();
    }
    // as abas trocam sem recarregar, e o endereço direto, que as rotas conferem, não mostra o que uma aba deixa para a outra: aqui se passa por todas e
    // se volta às duas primeiras, e nenhuma pode ter id repetido nem desenho em branco à vista (25/12/2026: o mapa das emendas)
    if (blocos.includes('abas')) {
      const ctx = await nav.newContext({ viewport: { width: 1280, height: 900 }, extraHTTPHeaders: extra }), ruins = [], vistas = [];
      await Promise.all(['/emendas', '/municipios', '/municipio?id=2611606', '/estado?uf=PE', '/parlamentar?id=camara-160541', '/partido?sigla=PT'].map(async rota => {
        const pg = await ctx.newPage();
        const passo = i => pg.evaluate(i => {
          const l = [...document.querySelectorAll('.cab .abas a, .abas--pg [role="tab"]')].filter(a => a.offsetParent && (a.tagName === 'BUTTON' || new URL(a.href).pathname === location.pathname));
          if (i !== null) l[i % l.length].click();
          return l.length;
        }, i);
        try {
          await pg.goto(base + rota, { waitUntil: 'networkidle', timeout: 60000 }); await pg.waitForTimeout(400);
          const n = await passo(null);
          for (let i = 0; i < n + 2; i++) {
            await passo(i); await pg.waitForLoadState('networkidle'); await pg.waitForTimeout(500);
            const r = await pg.evaluate(async () => {
              for (let y = 0; y < document.documentElement.scrollHeight; y += 700) { scrollTo(0, y); await new Promise(z => setTimeout(z, 30)); }
              await new Promise(z => setTimeout(z, 250));
              const ids = [...document.querySelectorAll('[id]')].map(e => e.id), cxs = [...document.querySelectorAll('.mapa-em, .mapa-pais, .mapa-m, .mapa__cx, .grafico, .carta')].filter(e => e.offsetParent !== null);
              const pintado = e => [...e.querySelectorAll('svg, canvas, img')].some(d => { const b = d.getBoundingClientRect(); return b.width >= 30 && b.height >= 30 && (d.tagName !== 'svg' || d.querySelector('path, circle, rect')); });
              return { aba: document.querySelector('.cab .abas [aria-current], .abas--pg [aria-selected="true"]').textContent.trim().slice(0, 30), desenhos: cxs.length, repetidos: [...new Set(ids.filter((x, i) => ids.indexOf(x) !== i))], brancos: cxs.filter(e => !pintado(e)).map(e => e.id || e.className) };
            });
            vistas.push(r.desenhos);
            if (r.repetidos.length || r.brancos.length) ruins.push({ rota, ...r });
          }
        } catch (e) { ruins.push({ rota, erro: e.message.slice(0, 200) }); }
        await pg.close();
      }));
      confere(!ruins.length && vistas.length > 30 && vistas.reduce((a, b) => a + b, 0) >= 10, `de aba em aba, sem recarregar, em seis páginas: nenhum desenho em branco nem nome repetido (${vistas.reduce((a, b) => a + b, 0)} desenhos em ${vistas.length} trocas)`, ruins);
      await ctx.close();
    }
    // cabeçalho do computador numa linha só, de 861 a 1.920 pixels, no alto da página e depois de rolar
    if (blocos.includes('cabecalho')) {
      const ctx = await nav.newContext({ viewport: { width: 1280, height: 900 }, extraHTTPHeaders: extra });
      const pg = await ctx.newPage();
      const ruins = [];
      try {
        await pg.goto(base + '/congresso/votacoes', { waitUntil: 'networkidle', timeout: 60000 });
        for (const w of [861, 900, 980, 1011, 1024, 1100, 1161, 1180, 1241, 1280, 1366, 1440, 1536, 1680, 1920]) {
          await pg.setViewportSize({ width: w, height: 900 });
          for (const y of [0, 2400]) {
            await pg.evaluate(y => window.scrollTo(0, y), y); await pg.waitForTimeout(250);
            const m = await pg.evaluate(() => {
              const links = [...document.querySelectorAll('.cs-nav__area')].filter(a => a.offsetParent !== null).map(a => a.getBoundingClientRect());
              const tops = links.map(r => Math.round(r.top)), menu = document.getElementById('menuBt').offsetParent !== null, marca = document.querySelector('.cs__marca').getBoundingClientRect(), busca = [document.getElementById('buscaTopo'), document.getElementById('buscaBt')].some(e => e.offsetParent !== null);
              return { n: links.length, menu, busca, alt: Math.round(document.getElementById('cs').getBoundingClientRect().height / P.zoom()), encosta: links.concat([...document.querySelectorAll('.cs__busca, #buscaBt')].filter(e => e.offsetParent !== null).map(e => e.getBoundingClientRect())).some(r => r.left < marca.right), simbolo: document.querySelector('.cs__simbolo').getBoundingClientRect().width / P.zoom() >= 27, linhas: new Set(tops.map(t => Math.round(t / 8))).size, dif: Math.max(...tops) - Math.min(...tops), sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth };
            });
            if (!(m.n === 7 ? m.dif <= 4 && !m.menu && !m.encosta : m.n === 0 && m.menu) || !m.busca || !m.simbolo || m.alt > 76 || m.sobra > 0) ruins.push({ w, y, ...m });
          }
        }
      } catch (e) { ruins.push({ erro: e.message.slice(0, 200) }); }
      confere(!ruins.length, 'cabeçalho do computador numa linha só, com as sete áreas (ou o botão Menu, nas telas menores) e a busca, sem encostar no nome, de 861 a 1.920 pixels, no alto e depois de rolar', ruins);
      // o ícone da aba (o .ico é o do Safari), o do celular e o da prévia do link chegam como imagem, no painel e nos simuladores
      const icones = [];
      for (const rota of ['/', '/coalizoes']) {
        const txt = await (await ctx.request.get(base + rota)).text(), hrefs = [...txt.matchAll(/<link rel="(?:icon|apple-touch-icon)" href="([^"]+)"/g)].map(m => m[1]);
        for (const h of hrefs) { const r = await ctx.request.get(base + h); icones.push({ rota, h, ok: r.status() === 200 && /^image\//.test(r.headers()['content-type'] || '') && (await r.body()).length > 200 }); }
      }
      confere(icones.length === 6 && icones.every(i => i.ok), 'ícones da aba e do celular chegam como imagem, no painel e nos simuladores', icones);
      await ctx.close();
      // as abas das fichas aparecem assim que a página abre, no computador pequeno e no celular, e o endereço com uma aba já mostra o conteúdo
      // dela; o retrato, o mapa e as posições são o começo da primeira aba
      const fora = [];
      for (const [w, h] of [[1366, 768], [390, 844]]) {
        const cx = await nav.newContext({ viewport: { width: w, height: h }, extraHTTPHeaders: extra }), dep = (await (await cx.request.get(base + '/recortes/parlamentares.json')).json()).parlamentares.find(x => x.casa === 'camara' && x.ex && x.nv > 100);
        await Promise.all(['/municipio?id=2611606', '/estado?uf=PE', '/parlamentar?id=' + dep.id, '/partido?sigla=PT'].map(async rota => {
          const pf = await cx.newPage();
          const ler = () => pf.evaluate(() => {
            const b = document.querySelector('.abas--pg').getBoundingClientRect(), on = document.querySelector('.abas--pg [aria-selected="true"]'), painel = document.getElementById(on.getAttribute('aria-controls')), a = document.querySelector('.abre');
            return { y: scrollY, aba: on.dataset.ab, barra: b.top >= 0 && b.bottom <= innerHeight, conteudo: painel.firstElementChild.getBoundingClientRect().top < innerHeight, abre: a.offsetHeight > 100 && painel.contains(a) };
          });
          try {
            await pf.goto(base + rota, { waitUntil: 'networkidle', timeout: 60000 }); await pf.waitForSelector('.abas--pg', { timeout: 15000 });
            const [um, k] = [await ler(), await pf.evaluate(() => document.querySelectorAll('.abas--pg [role="tab"]')[2].dataset.ab)];
            await pf.goto(`${base}${rota}&aba=${k}`, { waitUntil: 'networkidle', timeout: 60000 }); await pf.waitForSelector('.abas--pg', { timeout: 15000 });
            const dois = await ler();
            await pf.locator('.abas--pg [role="tab"]').first().click(); await pf.waitForTimeout(150);
            const tres = await ler();
            if (![um, dois, tres].every(x => x.y === 0 && x.barra && x.conteudo) || !um.abre || dois.aba !== k || dois.abre || tres.aba || !tres.abre) fora.push({ w, rota, um, dois, tres });
          } catch (e) { fora.push({ w, rota, erro: e.message.slice(0, 200) }); }
        }));
        await cx.close();
      }
      confere(!fora.length, 'as abas da cidade, do estado, do parlamentar e do partido aparecem assim que a página abre, no computador e no celular, e o endereço com uma aba mostra o conteúdo dela', fora);
    }
    // nota do dia (30/12/2026): só a de hoje aparece, no alto do quadro Hoje; a de ontem, a que falta, a quebrada e a que demora deixam o
    // quadro como sempre foi. O texto vai escapado e a ligação só leva ao site ou a agência oficial
    if (blocos.includes('nota')) {
      const br = k => new Date(Date.now() - 3 * 36e5 + k * 864e5).toISOString().slice(0, 10), LONGA = 'O Congresso aprovou ontem o projeto de teste que define regras para as praças de todos os municípios, e o texto vai agora à sanção. ';
      const certa = k => ({ dia: br(k), hora: '07:12', frases: [[LONGA, ['A ligação do site', '/congresso/prazos'], ' abre a página.'], ['A outra leva à ', ['agência oficial', 'https://agenciabrasil.ebc.com.br/politica/x'], '.', LONGA.trim()]] });
      const CASOS = [['a de hoje', certa(0), true], ['a de ontem', certa(-1), false], ['a de amanhã', certa(1), false], ['vazia', {}, false], ['sem frases', { dia: br(0), hora: '07:12', frases: [] }, false], ['fora do formato', { dia: br(0), hora: '07:12', frases: [[7, null], 'x'] }, false],
        ['com marcação e endereço de fora', { dia: br(0), hora: '07:12', frases: [['<img src=x onerror=window.furou=1> texto ', ['fora', 'https://exemplo.com/'], ['duplo', '//exemplo.com'], ['script', 'javascript:window.furou=1'], '.']] }, true], ['que não existe', 404, false], ['cortada no meio', '{"dia":"', false], ['que não chega', null, false]];
      await Promise.all([390, 860, 1280, 1920].map(async w => {
        for (const [nome, d, aparece] of w === 390 || w === 1280 ? CASOS : CASOS.slice(0, 1)) {
          const ctx = await nav.newContext({ viewport: { width: w, height: 900 }, extraHTTPHeaders: extra }), pg = await ctx.newPage(), erros = [];
          pg.on('pageerror', e => erros.push(String(e)));
          await pg.route('**/recortes/nota.json*', r => d === null ? undefined : d === 404 ? r.fulfill({ status: 404, body: '' }) : r.fulfill({ contentType: 'application/json', body: typeof d === 'string' ? d : JSON.stringify(d) }));
          try {
            await pg.goto(base + '/', { waitUntil: 'domcontentloaded', timeout: 60000 }); await pg.waitForSelector('#capaHoje h3', { timeout: 20000 });
            const r = await pg.evaluate(() => {
              const q = document.getElementById('capaHoje'), n = q.querySelector('.agora__nota'), cx = q.getBoundingClientRect(), c = n && n.getBoundingClientRect(), ps = n ? [...n.querySelectorAll('p')] : [];
              return { nota: !!n, texto: n ? n.innerText.replace(/\s+/g, ' ') : '', links: n ? [...n.querySelectorAll('a')].map(a => a.getAttribute('href')) : [], assuntos: q.querySelectorAll(':scope > div > h3').length, imgs: n ? n.querySelectorAll('img').length : 0, furou: !!window.furou,
                dentro: !n || (c.left >= cx.left && c.right <= cx.right && c.height > 60 && ps.every(p => p.scrollWidth <= p.clientWidth + 1)), antes: !n || c.bottom <= q.querySelector('h3').getBoundingClientRect().top + 1,
                letra: ps.map(p => parseFloat(getComputedStyle(p).fontSize)), rola: document.documentElement.scrollWidth > innerWidth };
            });
            const boa = nome === 'a de hoje' ? r.links.join() === '/congresso/prazos,https://agenciabrasil.ebc.com.br/politica/x,/sobre#nota-do-dia' && /Escrita às 7h12\./.test(r.texto) && r.letra[0] >= 16 && r.letra[1] >= 13 : !aparece || (r.links.join() === '/sobre#nota-do-dia' && !r.imgs && !r.furou && r.texto.includes('<img'));
            confere(r.nota === aparece && r.assuntos === 3 && r.dentro && r.antes && !r.rola && boa && !erros.length, `${String(w).padStart(4)} nota do dia ${nome}: ${aparece ? 'aparece no alto do quadro' : 'não aparece, e o quadro abre igual'}`, { ...r, erros });
          } catch (e) { confere(false, `${w} nota do dia ${nome}`, { erro: e.message.slice(0, 200) }); }
          await ctx.close();
        }
      }));
    }
    // briefing (31/12/2026): a edição inteira na página, com o link de cada notícia; o título dela na capa, com a data quando não é de hoje;
    // o texto escapado; e a página que não quebra sem edição, com a edição pela metade ou com a que não chega
    if (blocos.includes('briefing')) {
      const br = k => new Date(Date.now() - 3 * 36e5 + k * 864e5).toISOString().slice(0, 10), TXT = 'O governo anunciou uma medida de teste que muda a regra das praças em todos os municípios, com prazo até março para a adesão das prefeituras. '.repeat(4).trim();
      const nt = (i, k = 0) => ({ t: `Notícia de teste número ${i}, com um título do tamanho de um título de jornal`, u: `https://jornal.exemplo/${i}`, v: 'Jornal de Teste', h: `${br(k - 1)}T21:05`, x: [TXT] });
      const ed = (k, muda = {}) => ({ dia: br(k), hora: '06:48', n: 14, veiculos: 3, tempo: { max: 30, min: 20, x: 'Chuva: 61%. Nublado.' }, mercado: [['Dólar', 'R$ 5,71', '0,00%', ''], ['Euro', 'R$ 6,05', '0,02%', 'cai'], ['Ibovespa', '167.972 pts', '1,15%', 'sobe']], abre: { ...nt(1, k), x: [TXT, TXT] }, segundos: [nt(2, k), nt(3, k)],
        secoes: [{ id: 'politica', t: 'Política brasileira', n: [4, 5, 6, 7].map(i => nt(i, k)) }, { id: 'mundo', t: 'Geopolítica', n: [8, 9, 10].map(i => nt(i, k)) }, { id: 'economia', t: 'Economia brasileira', n: [11, 12, 13, 14].map(i => nt(i, k)) }],
        colunas: [{ ...nt(20, k), a: 'Fulana de Tal' }], substack: [nt(21, k)], ouvir: [nt(22, k)], agenda: [['5 jan', 'Posse em Brasília.']], posts: [{ v: 'Fulano', c: '@fulano', h: `${br(k)}T05:00`, x: ['O que ele escreveu.'], ctx: 'O contexto.', u: 'https://x.com/fulano/status/1' }], agencias: [{ t: 'Governo federal', n: [{ t: 'Manchete oficial', u: 'https://agenciabrasil.ebc.com.br/x', v: 'Agência Brasil', h: `${br(k)}T05:00` }] }], ...muda });
      const indice = (l, x = l[l.length - 1]) => ({ dias: l.map(e => e.dia), dia: x.dia, hora: x.hora, n: x.n, veiculos: x.veiculos, t: x.abre.t, v: x.abre.v });
      const magra = ed(0, { segundos: [], mercado: [], tempo: undefined, colunas: [], substack: [], ouvir: [], agenda: [], posts: [], agencias: [] });
      const suja = ed(0, { abre: { ...nt(1), t: '<img src=x onerror=window.furou=1> título', u: 'javascript:window.furou=1' } });
      const CASOS = [['de hoje, com a de ontem guardada', [ed(-1), ed(0)], ''], ['de ontem pelo endereço', [ed(-1), ed(0)], `?dia=${br(-1)}`], ['que já saiu', [ed(-1), ed(0)], '?dia=2020-01-01'], ['de ontem, com a de hoje por vir', [ed(-1)], ''], ['só com o essencial', [magra], ''], ['com marcação e endereço que não é de reportagem', [suja], ''], ['nenhuma', [], ''], ['que não chega', null, '']];
      await Promise.all([390, 860, 1280, 1920].map(async w => {
        for (const [nome, l, busca] of w === 390 || w === 1280 ? CASOS : CASOS.slice(0, 1)) {
          const ctx = await nav.newContext({ viewport: { width: w, height: 900 }, extraHTTPHeaders: extra }), pg = await ctx.newPage(), erros = [], L = `${String(w).padStart(4)} briefing: a edição ${nome}`;
          pg.on('pageerror', e => erros.push(String(e)));
          await pg.route(/\/recortes\/briefing(\.json|\/)/, r => { const d = (r.request().url().match(/briefing\/([\d-]+)\.json/) || [])[1], x = !l ? null : d ? l.find(e => e.dia === d) : l.length ? indice(l) : { dias: [] }; return x ? r.fulfill({ contentType: 'application/json', body: JSON.stringify(x) }) : r.fulfill({ status: 404, body: '' }); });
          try {
            await pg.goto(base + '/briefing' + busca, { waitUntil: 'domcontentloaded', timeout: 60000 }); await pg.waitForSelector('#briefing :is(.bri, .vazio, .erro)', { timeout: 20000 });
            const m = await pg.evaluate(() => {
              const larg = document.documentElement.clientWidth, as = [...document.querySelectorAll('.bri article')], vis = e => { const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1; };
              return { n: as.length, tits: as.filter(a => a.querySelector(':is(h2,h3) a[href^="https://"][target="_blank"][rel="noopener"]')).length, rola: document.documentElement.scrollWidth > larg, h2: (document.querySelector('.bri__alto h2') || {}).textContent, sub: (document.querySelector('.bri__alto .sub') || {}).textContent, saltos: [...document.querySelectorAll('.bri__ir a')].map(a => [a.textContent, !!document.querySelector(a.getAttribute('href'))]), outras: [...document.querySelectorAll('.bri__alto nav a')].map(a => a.getAttribute('href')),
                fatos: document.querySelectorAll('.bri .fatos > div').length, alta: Math.max(0, ...as.map(a => Math.round(a.querySelector('p:not(.bri__m)').getBoundingClientRect().width))), estreita: Math.min(9e9, ...as.map(a => Math.round(a.getBoundingClientRect().width))), mais: [...document.querySelectorAll('.bri__n .ver')].filter(vis).length, aviso: (document.querySelector('#briefing .aviso') || {}).textContent, texto: document.getElementById('briefing').innerText, furou: !!window.furou, imgs: document.querySelectorAll('.bri img').length, corta: as.some(a => a.getBoundingClientRect().right > larg + 1), marcada: (document.querySelector('.cs-nav__area[aria-current]') || {}).textContent };
            });
            const extenso = k => new Date(br(k) + 'T12:00:00').toLocaleDateString('pt-BR', { day: 'numeric', month: 'long', year: 'numeric' }).replace(/^1 de/, '1º de');
            const inteira = l && l.length, eu = busca.includes(br(-1)) || (inteira && l.length === 1 && l[0].dia === br(-1)) ? -1 : 0, suj = nome.startsWith('com marcação'), qtd = inteira ? (nome.startsWith('só com') ? 12 : 14) : 0;
            const certa = !inteira ? (l ? /Nenhuma edição guardada/.test(m.texto) : !m.n) : m.n === qtd && m.tits === qtd - suj && m.h2.toLowerCase().endsWith(extenso(eu)) && /Edição das 6h48, 14 notícias de 3 veículos/.test(m.sub) && /A de hoje entra/.test(m.sub) === (nome.startsWith('de ontem, com')) && m.saltos.every(x => x[1]) && m.saltos.length === (qtd === 12 ? 3 : 5)
              && m.outras.join() === (l.length > 1 ? (eu ? `/briefing?dia=${br(0)}` : `/briefing?dia=${br(-1)}`) : '') && m.fatos === (qtd === 12 ? 0 : 4) && m.estreita >= 240 && m.mais === (w <= 700 ? 11 : 0) && /não está mais no site/.test(m.aviso || '') === busca.includes('2020') && (!suj || m.texto.includes('<img src=x'));
            confere(certa && !m.rola && !m.corta && !m.furou && !m.imgs && m.marcada === 'Briefing' && !erros.length, `${L} ${inteira ? 'aparece inteira, com o link de cada notícia' : 'é dita na página, sem quebrar'}`, { ...m, texto: m.texto.slice(0, 200), erros });
            if (w <= 700 && inteira) {
              const h = () => pg.evaluate(() => Math.round(document.querySelector('.bri__g .bri__n').getBoundingClientRect().height)), a = await h(); await pg.click('.bri__g .bri__n .ver'); const b = await h(); await pg.click('.bri__g .bri__n .ver'); const c = await h();
              confere(b > a + 40 && c === a, `${L}: no celular, o resumo abre inteiro e fecha`, { a, b, c });
            }
            await pg.goto(base + '/', { waitUntil: 'domcontentloaded', timeout: 60000 }); await pg.waitForFunction(() => document.querySelector('#pBriefing p').textContent, null, { timeout: 20000 });
            const c = await pg.evaluate(() => { const e = document.getElementById('pBriefing'), r = e.getBoundingClientRect(); return { txt: e.innerText.replace(/\s+/g, ' '), href: (e.querySelector('.porta__man a') || { getAttribute() { return ''; } }).getAttribute('href'), dentro: [...e.querySelectorAll('p')].every(p => p.getBoundingClientRect().bottom <= r.bottom), furou: !!window.furou }; }), ult = inteira && l[l.length - 1];
            confere(!c.furou && c.dentro && !erros.length && (ult ? c.href === '/briefing' && c.txt.includes(ult.abre.t) && /14 notícias de 3 veículos, às 6h48/.test(c.txt) && /Edição de ontem/.test(c.txt) === (ult.dia === br(-1)) : /Nenhuma edição guardada/.test(c.txt)), `${L}: na capa, ${ult ? 'o título dela, com a data quando não é de hoje' : 'o bloco diz que não há edição'}`, { ...c, erros });
          } catch (e) { confere(false, L, { erro: e.message.slice(0, 200) }); }
          await ctx.close();
        }
      }));
    }
    // pronto para apresentar (27/12/2026): a capa diz os próximos prazos, o valor das emendas é o mesmo em todas as telas, a tela grande
    // aumenta tudo sem soltar o desenho do cursor, e o programa que não chega vira aviso com o botão de tentar de novo
    if (blocos.includes('apresentar')) {
      const abrir = async (w, h = 900) => { const ctx = await nav.newContext({ viewport: { width: w, height: h }, extraHTTPHeaders: extra }), pg = await ctx.newPage(), erros = []; pg.on('pageerror', e => erros.push(String(e))); return { ctx, pg, erros, vai: async r => { await pg.goto(base + r, { waitUntil: 'networkidle', timeout: 60000 }); await pg.waitForTimeout(300); } }; };
      const frase = (pg, s) => pg.evaluate(s => [...document.querySelectorAll(s)].map(e => e.innerText).join(' ').replace(/\s+/g, ' ').trim(), s);
      for (const w of [390, 1280]) {
        const { ctx, pg, vai } = await abrir(w), L = String(w).padStart(4);
        try {
          await vai('/');
          const c = await pg.evaluate(async () => {
            const h = await (await fetch('/recortes/hoje.json')).json(), l = ((h.quadro || {}).dias || []).filter(x => x[0] >= h.hoje && (x[1] === 'mp' || x[1] === 'sancao')), nota = document.getElementById('semLogin');
            const datas = [...new Set(l.map(x => x[0]))].sort().slice(0, 2).map(d => ({ d, n: l.filter(x => x[0] === d).length })), linhas = [...document.querySelectorAll('.agora > div:first-of-type li')].map(x => x.innerText.replace(/\s+/g, ' '));
            const certa = ({ d, n }) => linhas.some(t => (P.faltam(d) === 0 ? /^Hoje/ : P.faltam(d) === 1 ? /^Amanhã/ : new RegExp(`^${d.slice(8)}/${d.slice(5, 7)}`)).test(t) && (n === 1 || t.includes(` ${n} `) || /medida/.test(t)));
            return { datas, linhas, faltam: datas.filter(x => !certa(x)), links: [...document.querySelectorAll('.agora a[href^="/congresso?dia="]')].map(a => a.getAttribute('href')), antes: /demonstração/i.test(document.body.innerText), nota: !!nota && nota.offsetParent !== null && /o site está aberto/.test(nota.innerText), fechado: !(window.PAINEL || {}).demo };
          });
          confere(!c.faltam.length && !c.antes && (c.nota || c.fechado), `${L} capa: as próximas datas com prazo, com a conta do dia (${c.linhas.slice(0, 2).join(' | ')}), e o aviso de site aberto no rodapé, não no alto`, c);
          // o quadro do dia: três assuntos com título, sempre os mesmos, cada um com até três linhas ou a frase de que não há nada; a data
          // numa coluna só e o texto, que quebra embaixo do texto, dentro do contorno
          const qd = await pg.evaluate(() => {
            const cx = document.getElementById('capaHoje').getBoundingClientRect(), dentro = r => r.left >= cx.left && r.right <= cx.right && r.bottom <= cx.bottom;
            return [...document.querySelectorAll('#capaHoje > div')].map(d => { const li = [...d.querySelectorAll('li')], x = i => new Set(li.map(l => Math.round(l.children[i].getBoundingClientRect().left))).size;
              return { tit: d.querySelector('h3').textContent, linhas: li.length, nada: li.length ? '' : (d.querySelector('p') || {}).textContent, alinhado: !li.length || (x(0) === 1 && x(1) === 1), dentro: [d, ...d.querySelectorAll('li > span, p')].every(e => dentro(e.getBoundingClientRect())) }; });
          });
          confere(qd.map(q => q.tit).join() === 'Sessões e prazos,Novo no Congresso,Emendas' && qd.every(q => (q.linhas ? q.linhas <= 3 : q.nada) && q.alinhado && q.dentro), `${L} capa: o dia em três assuntos com título, datas alinhadas e tudo dentro do contorno`, qd);
          if (c.links.length) {
            await vai(c.links[0]);
            const d = await pg.evaluate(() => ({ dia: P.param('dia', ''), aberto: (document.querySelector('.cal [aria-pressed="true"]') || { dataset: {} }).dataset.dia, itens: document.querySelectorAll('#prazosDia .itens > *').length, topo: Math.round(document.getElementById('vence').getBoundingClientRect().top) }));
            confere(d.dia && d.aberto === d.dia && d.itens > 0 && d.topo < 844, `${L} a data da capa abre a lista daquele dia`, d);
          }
        } catch (e) { confere(false, `${L} capa pronta para apresentar`, { erro: e.message.slice(0, 200) }); }
        await ctx.close();
      }
      {
        const { ctx, pg, vai } = await abrir(1280);
        try {
          // [valor, unidade] de cada tela, em bilhões ou milhões, como está escrito
          const real = (t, re) => { const m = t.match(re); return m ? m[1].replace(/[^\d,]/g, '') : 'não achei em: ' + t.slice(0, 160); };
          await vai('/'); const capa = await frase(pg, '#pEmendas'), semana = await frase(pg, '.agora > div:last-of-type'), cidades = await frase(pg, '#pCidades');
          await vai('/emendas'); const resumo = await frase(pg, '#resumo');
          await vai('/emendas?aba=autores'); const autores = await frase(pg, '#cif');
          await vai('/emendas?aba=municipios'); const porCidade = await frase(pg, '#cif');
          await vai('/emendas?aba=novos'); const novos = await frase(pg, '#fig');
          await vai('/municipios'); const lista = await frase(pg, '#total');
          const ano = [real(capa, /R\$ ([\d,]+) bi/), real(resumo, /R\$ ([\d,]+) bilhões empenhados/), real(autores, /R\$ ([\d,]+) bilhões empenhados/), real(porCidade, /dos R\$ ([\d,]+) bilhões empenhados/)];
          const comCidade = [real(porCidade, /^R\$ ([\d,]+) bilhões com cidade definida/), real(lista, /R\$ ([\d,]+) bi foram empenhados em emendas de \d{4} com cidade definida/)], partes = [comCidade[0], real(porCidade, /R\$ ([\d,]+) bilhões sem cidade/), ano[3]].map(x => +x.replace(',', '.'));
          confere(ano.every(x => x === ano[0] && /^\d/.test(x)) && comCidade.every(x => x === comCidade[0] && /^\d/.test(x)) && Math.abs(partes[0] + partes[1] - partes[2]) < .011, `o empenhado do ano é o mesmo na capa, em Emendas e em Municípios (${ano[0]} bi, ${comCidade[0]} com cidade)`, { ano, comCidade, partes });
          const w1 = (semana.match(/([\d.]+) empenhos?,/) || [])[1], w2 = (novos.match(/entre ([\d.]+) empenhos?/) || [])[1];
          if (w1 || w2) confere(w1 === w2, `a semana de empenhos é a mesma na capa e em Emendas (${w1})`, { semana, novos: novos.slice(0, 200), cidades });
          // o ranking abre pelo empenhado; "Falta pagar" é a segunda ordem, e o endereço antigo continua valendo
          await vai('/emendas'); const abre = await pg.evaluate(() => (document.querySelector('#resumo .seg [aria-pressed="true"], #resumo [data-ordem][aria-pressed="true"]') || {}).textContent);
          await vai('/emendas?ordem=falta'); const falta = await pg.evaluate(() => (document.querySelector('#resumo .seg [aria-pressed="true"], #resumo [data-ordem][aria-pressed="true"]') || {}).textContent);
          confere(/Empenhado/.test(abre) && /Falta pagar/.test(falta), 'Emendas abre pelo valor empenhado, e ?ordem=falta pelo que falta pagar', { abre, falta });
          // o Senado de 2027 do simulador é um retrato de novembro; se o do painel mudar, o aviso pede para refazer o pacote
          await vai('/comissoes');
          const sen = await pg.evaluate(async () => { const b = (await (await fetch('/recortes/bancadas.json')).json()).senado.partidos.filter(p => p.eleitos_2027), s = Object.assign({}, ...window.__APL_COMISSOES__.senado.bancadas.map(x => x.partidos)); return b.filter(p => p.sigla !== 'S/PARTIDO' && s[p.sigla] !== p.eleitos_2027).map(p => `${p.sigla}: ${p.eleitos_2027} no painel, ${s[p.sigla] || 0} no simulador`); });
          if (sen.length) console.log(`::warning::O Senado de 2027 do simulador não bate com o do painel: ${sen.join('; ')}. Refaça o pacote (importados/simuladores_governo_2027/LEIA-ME.md).`);
        } catch (e) { confere(false, 'o mesmo número em todas as telas', { erro: e.message.slice(0, 200) }); }
        await ctx.close();
      }
      // tela grande: tudo 25% maior a partir de 1.800 pixels, e o gráfico e o mapa respondem no ponto em que o cursor está. No navegador que não
      // informa a ampliação (Safari até o 26.3, Chrome até o 127), a página fica no tamanho normal, com as dicas no lugar
      const dicas = {};
      for (const [w, h, sem] of [[1366, 768], [1920, 1080], [2560, 1440], [1920, 1080, 'sem a medida']]) {
        const { ctx, pg, erros, vai } = await abrir(w, h);
        if (sem) await ctx.addInitScript(() => { delete Element.prototype.currentCSSZoom; });
        try {
          await vai('/emendas');
          await pg.evaluate(() => { document.getElementById('gSerie').scrollIntoView({ block: 'center' }); }); await pg.waitForSelector('#gSerie [_echarts_instance_], #gSerie[_echarts_instance_]', { timeout: 15000 }); await pg.waitForTimeout(300);
          const g = pg.locator('#gSerie'); await g.scrollIntoViewIfNeeded(); await pg.waitForTimeout(150); const b = await g.boundingBox();
          await pg.mouse.move(b.x + b.width * .5, b.y + b.height * .5); await pg.mouse.move(b.x + b.width * .52, b.y + b.height * .6); await pg.waitForTimeout(300);
          const ano = await g.evaluate(e => { const d = [...e.querySelectorAll('div')].find(c => c.style.position === 'absolute' && c.innerText && c.style.visibility !== 'hidden'); return d ? d.innerText.trim().slice(0, 4) : 'sem dica'; });
          await vai('/congresso/votacoes');
          const a = pg.locator('#conteudo a[href^="/proposicao?id="]').first(); let perto = true;
          if (await a.count()) { await a.scrollIntoViewIfNeeded(); await a.hover(); await pg.waitForSelector('#dicaProp:not([hidden])', { timeout: 5000 }); perto = await pg.evaluate(() => { const d = document.getElementById('dicaProp').getBoundingClientRect(), l = document.querySelector('[aria-describedby="dicaProp"]').getBoundingClientRect(); return d.left >= 0 && d.right <= innerWidth && Math.min(Math.abs(d.top - l.bottom), Math.abs(l.top - d.bottom)) < 24 && Math.abs(d.left - l.left) < 400; }); }
          const mk = pg.locator('.mks a').nth(30); await mk.scrollIntoViewIfNeeded(); const m = await mk.boundingBox(), X = m.x + m.width / 2, Y = m.y + m.height / 2; await pg.mouse.move(X - 3, Y); await pg.mouse.move(X, Y); await pg.waitForTimeout(150);
          perto = perto && await pg.evaluate(([X, Y]) => { const d = document.getElementById('dicaF'), r = d && !d.hidden && d.getBoundingClientRect(); return !!r && r.right <= innerWidth && Math.max(r.left - X, X - r.right, r.top - Y, Y - r.bottom) < 40; }, [X, Y]);
          dicas[sem || w] = { ano, perto, ...await pg.evaluate(() => ({ z: P.zoom(), largura: Math.round(document.querySelector('main').getBoundingClientRect().width / innerWidth * 100), sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth })), erros: erros.slice(0, 2) };
        } catch (e) { dicas[sem || w] = { erro: e.message.slice(0, 200) }; }
        await ctx.close();
      }
      const dl = Object.values(dicas);
      confere(dl.every(x => /^\d{4}$/.test(x.ano) && x.ano === dl[0].ano && x.perto && x.sobra <= 0 && !x.erros.length) && dicas[1366].z === 1 && dicas[1920].z === 1.25 && dicas[2560].z === 1.25 && dicas['sem a medida'].z === 1, `telão: 25% maior a partir de 1.800 pixels, e o gráfico (${dl[0].ano}) e as dicas respondem no lugar do cursor, também no navegador que não informa a ampliação`, dicas);
      // ponto feito com traço de comprimento zero: na tela ampliada, o Firefox o estica e o gráfico vira um borrão (visto no 162, em 27/12/2026)
      {
        const { ctx, pg, vai } = await abrir(1920, 1080), r = {};
        try {
          for (const rota of ['/', '/parlamentar?id=camara-160541&aba=votos']) { await vai(rota); r[rota] = await pg.evaluate(() => { const l = [...document.querySelectorAll('svg path')].map(e => e.getAttribute('d') || ''); return [l.filter(d => /h\.01/.test(d)).length, l.filter(d => /[hvHVlL] ?-?0(?![.\d])(?=[mMzZ]|$)/.test(d)).length]; }); }
          confere(Object.values(r).every(([pontos, zero]) => pontos > 0 && zero === 0), 'os pontos dos gráficos têm comprimento, para o Firefox não os esticar no telão', r);
        } catch (e) { confere(false, 'pontos dos gráficos no telão', { erro: e.message.slice(0, 200) }); }
        await ctx.close();
      }
      // a foto de quem governa que não chega (ou que o navegador não sabe abrir) dá lugar às iniciais, sem quadro quebrado
      {
        const { ctx, pg, vai } = await abrir(1280), r = {};
        try {
          await pg.route(/\/recortes\/fotos\/(pref|gov)\//, x => x.abort());
          for (const rota of ['/municipio?id=2611606', '/estado?uf=PE']) { await vai(rota); r[rota] = await pg.evaluate(() => [...document.querySelectorAll('.quem__foto')].map(e => e.tagName + ' ' + e.textContent.trim())); }
          confere(Object.values(r).every(l => l.length && l.every(x => /^SPAN \S/.test(x))), 'foto do prefeito e do governador que não chega vira as iniciais', r);
        } catch (e) { confere(false, 'foto de quem governa que não chega', { erro: e.message.slice(0, 200) }); }
        await ctx.close();
      }
      // o programa que não chega: aviso no lugar de "Carregando…", e o botão refaz a página
      for (const [rota, arquivo] of [['/', /\/js\/paginas\/capa\.js/], ['/emendas', /\/js\/painel\.js/]]) {
        const { ctx, pg, vai } = await abrir(1280);
        try {
          await pg.route(arquivo, r => r.abort()); await vai(rota);
          const f = await pg.evaluate(() => ({ aviso: [...document.querySelectorAll('#conteudo .erro')].map(e => e.innerText.replace(/\s+/g, ' ')), preso: document.querySelectorAll('#conteudo .carregando').length }));
          await pg.unroute(arquivo); await Promise.all([pg.waitForNavigation({ waitUntil: 'networkidle', timeout: 60000 }), pg.locator('#conteudo .erro button').first().click()]); await pg.waitForTimeout(300);
          const depois = await pg.evaluate(() => document.querySelectorAll('#conteudo .erro, #conteudo .carregando').length);
          confere(f.aviso.length > 0 && f.aviso.every(t => /não chegou/.test(t) && /Tentar de novo/.test(t)) && !f.preso && !depois, `${rota}: programa que não chega vira aviso com "Tentar de novo", e o botão traz a página`, { ...f, depois });
        } catch (e) { confere(false, `${rota}: aviso de programa que não chegou`, { erro: e.message.slice(0, 200) }); }
        await ctx.close();
      }
    }
    // achar e responder: a busca chega a pessoas pelo cargo, a prefeitos e às páginas; a votação e a ficha do parlamentar dizem como cada um votou;
    // a lista está a um toque dos filtros; e os prazos abrem na aba do que vence primeiro
    if (blocos.includes('achar')) {
      for (const w of [390, 1280]) {
        const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, extraHTTPHeaders: extra }), pg = await ctx.newPage(), L = String(w).padStart(4);
        const vai = r => pg.goto(base + r, { waitUntil: 'networkidle', timeout: 60000 });
        try {
          await vai('/');
          const casos = await pg.evaluate(async () => {
            const j = u => fetch('/recortes/' + u).then(r => r.json()), b = (await j('busca.json')).itens, m = (await j('busca_municipios.json')).itens, h = await j('busca_prefeitos.json').catch(() => null), l = [];
            const cargo = (nome, q) => { const x = b.filter(x => x[0] === 'p' && (x[5] || []).some(c => c[0].startsWith(nome))); if (x.length) l.push([q, x.map(x => '/parlamentar?id=' + x[1])]); };
            cargo('Presidente da Câmara', 'presidente da câmara'); cargo('Presidente do Senado', 'presidente do senado'); cargo('Líder do Governo', 'líder do governo');
            if (h) { let id = 0; const i = h.id.findIndex((d, i) => { id += d; return h.situacao[i] === '1' && m.slice(0, 200).some(x => +x[0] === id); }), c = m.find(x => +x[0] === id); if (i >= 0) l.push([`prefeito de ${c[1]} ${c[2]}`, ['/municipio?id=' + c[0]]]); }
            l.push(['emendas', ['/emendas']], ['vetos', ['/congresso/prazos?aba=vetos']], ['glossário', ['/sobre#glossario']]);
            for (const [q, id] of [['fazenda', 'fazenda'], ['mec', 'educacao'], ['itamaraty', 'relacoes-exteriores'], ['ministro da saúde', 'saude']]) l.push([q, ['/ministerio?id=' + id]]);
            const ind = await P.indiceLeve(), menu = [...document.querySelectorAll('#nav a[href^="/"]')].map(a => [a.textContent.trim(), a.getAttribute('href')]).filter(([t]) => t !== 'Resumo');   // "Resumo" é a primeira aba de Emendas, e não o nome de uma página
            return { l, menu: menu.length, semPagina: menu.filter(([t, u]) => !P.procurar(ind, t).itens.slice(0, 7).some(x => x.t === 'a' && (x.id === u || x.id.split('#')[0] === u))) };
          });
          confere(casos.menu > 20 && !casos.semPagina.length, `${L} a busca acha pelo nome cada uma das ${casos.menu} páginas do menu`, casos.semPagina);
          const ruins = [];
          for (const [q, certos] of casos.l) {
            if (!(await pg.locator('#buscaTopo').isVisible())) await pg.click('#buscaBt');
            await pg.fill('#buscaTopo', ''); await pg.fill('#buscaTopo', q);
            await pg.waitForFunction(certos => { const o = document.querySelector('#csSug [role="option"]'); return o && certos.includes(o.getAttribute('href')); }, certos, { timeout: 6000 }).catch(async () => ruins.push([q, await pg.evaluate(() => (document.querySelector('#csSug') || {}).innerText)]));
          }
          confere(!ruins.length, `${L} a primeira sugestão da busca é a certa em ${casos.l.map(x => `“${x[0]}”`).join(', ')}`, ruins);
          const pref = casos.l.find(x => /^prefeito/.test(x[0]));
          if (pref) {
            await vai('/busca?q=' + encodeURIComponent(pref[0]));
            const r = await pg.evaluate(() => { const g = document.querySelector('#buscaRes .res-grupo'); return { grupo: g && g.dataset.grupo, link: g && g.querySelector('a').getAttribute('href'), texto: g && g.querySelector('li').innerText.replace(/\s+/g, ' ') }; });
            confere(r.grupo === 'h' && r.link === pref[1][0] && /Prefeit[oa] de /.test(r.texto), `${L} a página de resultados abre por quem está na prefeitura (${r.texto})`, r);
          }

          // como votou: pelo nome, no alto da votação; o estado inteiro também
          const v = await pg.evaluate(async () => {
            const j = u => fetch('/recortes/' + u).then(r => r.json()), x = (await j('votacoes.json')).votacoes.find(x => x.casa === 'camara' && !x.sec && x.s + x.n > 200), d = await j(`votacao/${x.id}.json`), nomes = Object.fromEntries((await j('parlamentares.json')).parlamentares.map(p => [p.id, p.nome]));
            const l = d.votos.map(([c, voto, , uf]) => ({ nome: nomes['camara-' + c] || '', voto, uf })), n = {};
            l.forEach(x => { const p = P.semAcento(x.nome).split(' ')[0]; if (p.length > 3) n[p] = (n[p] || 0) + 1; });
            const q = Object.keys(n).sort((a, b) => n[b] - n[a])[0], sao = l.filter(x => P.semAcento(x.nome).split(/[ '’-]/).some(p => p.startsWith(q)));
            return { id: x.id, q, sao: sao.map(x => `${x.nome}|${P.VOTOS[x.voto]}`).sort(), pe: l.filter(x => x.uf === 'PE').length };
          });
          const achou = () => pg.evaluate(() => ({ l: [...document.querySelectorAll('#achou li')].map(e => `${e.querySelector('a').textContent}|${e.querySelector('b').textContent}`).sort(), frase: (document.querySelector('#achou .comovotou__n') || {}).innerText || '', nome: P.param('nome'), topo: Math.round((document.querySelector('#achou li') || document.body).getBoundingClientRect().top), sobra: document.documentElement.scrollWidth - document.documentElement.clientWidth }));
          await vai('/congresso/votacoes?id=' + encodeURIComponent(v.id));
          await pg.fill('#fNome', v.q); await pg.waitForSelector('#achou li'); if (await pg.locator('#achou [data-abre]').count()) await pg.click('#achou [data-abre]');
          const a = await achou();
          confere(a.l.length > 1 && a.l.join() === v.sao.join() && a.nome === v.q && a.frase.startsWith(String(a.l.length)) && a.topo < 844 && a.sobra <= 0, `${L} votação: o campo do alto diz como votou cada “${v.q}” (${a.frase})`, { a, v });
          await vai(`/congresso/votacoes?id=${encodeURIComponent(v.id)}&nome=pernambuco`); await pg.waitForSelector('#achou li');
          const pe = await achou();
          confere(pe.frase.startsWith(`${v.pe} deputados de Pernambuco:`), `${L} votação: o nome de um estado mostra a bancada dele, também pelo endereço (${pe.frase})`, { pe, v });

          // na ficha, todos os votos e a procura por projeto: o voto é o mesmo da página da votação
          const p = await pg.evaluate(async () => {
            const j = u => fetch('/recortes/' + u).then(r => r.json()), id = 'camara-160541', f = await j(`parlamentar/${id}.json`), l = (await j('votacoes.json')).votacoes.filter(x => x.casa === 'camara'), i = f.votos.v.search(/[SN][^SN]*$/), x = l[i];
            return { id, n: f.votos.v.replace(/\./g, '').length, rot: x.rot, vid: x.id, voto: P.VOTOS[(await j(`votacao/${x.id}.json`)).votos.find(v => 'camara-' + v[0] === id)[1]] };
          });
          await vai(`/parlamentar?id=${p.id}&aba=votos`); await pg.waitForSelector('#tVotos .contagem');
          const todos = await pg.evaluate(() => document.querySelector('#tVotos .contagem').textContent);
          await pg.fill('#qVoto', p.rot); await pg.waitForFunction(() => /com “/.test((document.querySelector('#tVotos .contagem') || {}).textContent));
          const u = await pg.evaluate(vid => { const a = document.querySelector(`#tVotos a[href*="${vid}"]`), l = a && a.closest('tr,.blk'); return { linha: l && l.innerText.replace(/\s+/g, ' '), projeto: P.param('projeto'), rots: [...new Set([...document.querySelectorAll('#tVotos a[href*="votacoes?id="]')].map(a => a.textContent))] }; }, p.vid);
          confere(todos.startsWith(p.n.toLocaleString('pt-BR') + ' votações') && u.linha && u.linha.includes(p.voto) && u.projeto === p.rot && u.rots.includes(p.rot), `${L} ficha do parlamentar: ${todos}, e o campo de projeto acha a mais antiga (${p.rot}: ${p.voto})`, { todos, u, p });

          // poucos resultados aparecem logo abaixo dos filtros; com muitos, um atalho desce até a lista
          await vai('/municipios?q=caruaru');
          const c = await pg.evaluate(() => { const a = document.querySelector('.achados a'), r = a.getBoundingClientRect(); return { texto: a.textContent, topo: Math.round(r.top), alto: Math.round(a.closest('li').getBoundingClientRect().height) }; });
          confere(c.texto === 'Caruaru' && c.topo < 844 && c.alto >= 44, `${L} Municípios: com um resultado só, o nome dele está logo abaixo dos filtros`, c);
          for (const r of ['/congresso/votacoes', '/municipios', '/congresso/proposicoes', '/congresso/bancadas?aba=comissoes']) {
            await vai(r); await pg.click('.achados .ver'); await pg.waitForTimeout(150);
            const s = await pg.evaluate(() => { const t = [...document.querySelectorAll('.tab-caixa')].find(e => e.offsetParent), c = document.getElementById('cs').getBoundingClientRect(); return { atalho: document.querySelector('.achados .ver').textContent, lista: Math.round(t.getBoundingClientRect().top), cabecalho: Math.round(c.bottom) }; });
            confere(s.lista >= s.cabecalho && s.lista < 420, `${L} ${r}: o atalho “${s.atalho}” leva à lista`, s);
          }

          // prazos: abre no que vence primeiro, e cada aba tem endereço próprio
          await vai('/congresso/prazos');
          const z = await pg.evaluate(async () => { const d = await (await fetch('/recortes/prazos.json')).json(), m = (l, k) => l.map(x => x[k]).filter(x => x && P.faltam(x) >= 0).sort()[0] || '9'; return { aba: document.querySelector('[data-aba][aria-pressed="true"]').dataset.aba, certa: m(d.sancao, 'fim') <= m(d.mpvs, 'prazo_fim') && d.sancao.length ? 'sancao' : 'mpv' }; });
          await pg.click('[data-aba="mpv"]'); const clicada = await pg.evaluate(() => P.param('aba'));
          confere(z.aba === z.certa && clicada === 'mpv', `${L} Prazos: sem aba no endereço, abre a do prazo mais próximo (${z.aba})`, { z, clicada });
        } catch (e) { confere(false, `${L} achar e responder`, { erro: e.message.slice(0, 300) }); }
        await ctx.close();
      }
    }
    // o endereço antigo e o novo são atendidos aqui pelo site em teste, com os cabeçalhos dele
    const { endereco: novo, enderecos_antigos: antigos } = require('../config/site.json');
    for (const velho of so('endereco', antigos.map(a => 'https://' + a))) {
      const ctx = await nav.newContext({ viewport: { width: 1280, height: 900 }, extraHTTPHeaders: extra }), pg = await ctx.newPage();
      for (const site of [velho, novo]) await ctx.route(site + '/**', async r => r.fulfill({ response: await ctx.request.get(base + r.request().url().slice(site.length)) }));
      const CHAVES = ['painel-governo:acompanhar', 'pe-coalizoes-cenarios', 'pe-comissoes-desenho'];
      const a = { tipo: 'parlamentar', id: 'camara-160541' }, b = { tipo: 'proposicao', id: 'MPV-1381-2026' }, cen = { id: 'teste', nome: 'Teste' }, des = { preset: 'teste' };
      const abrir = async u => { await pg.goto(u, { waitUntil: 'networkidle', timeout: 60000 }); return [pg.url(), ...await pg.evaluate(ks => ks.map(k => JSON.parse(localStorage.getItem(k))), CHAVES)]; };
      // guarda pela página de um recorte, que as rotinas leem no endereço antigo e por isso não muda de endereço
      const guardar = async (site, ...vs) => { const [u] = await abrir(site + '/recortes/hoje.json'); await pg.evaluate(ps => ps.forEach(([k, v]) => localStorage.setItem(k, JSON.stringify(v))), CHAVES.map((k, i) => [k, vs[i]])); return [u]; };
      const cidade = '/municipio?id=2611606&aba=politica', trazido = '#trouxe=' + encodeURIComponent(JSON.stringify({ [CHAVES[0]]: [b] })) + '&';
      const veio = {}, certo = {
        'sem nada guardado': [novo + cidade, null, null, null], 'recorte no endereço antigo': [velho + '/recortes/hoje.json'],
        'junta sem repetir': [novo + '/sobre#fontes', [a, b], [cen], des], 'uma vez só': [novo + '/', [a], [], des], 'link de outro lugar': [novo + '/sobre', [a], [], des],
      };
      try {
        veio['sem nada guardado'] = await abrir(velho + cidade);
        await guardar(novo, [a], null, null);
        veio['recorte no endereço antigo'] = await guardar(velho, [a, b], [cen], des);
        veio['junta sem repetir'] = await abrir(velho + '/sobre#fontes');
        await guardar(novo, [a], [], des);
        veio['uma vez só'] = await abrir(velho + '/');
        veio['link de outro lugar'] = await abrir(novo + '/sobre' + trazido);
      } catch (e) { veio.erro = e.message.slice(0, 200); }
      const ruins = Object.keys(certo).filter(k => JSON.stringify(veio[k]) !== JSON.stringify(certo[k]));
      confere(!ruins.length, `${velho} leva à mesma página em ${novo}, com o que a pessoa guardou`, { erro: veio.erro, ...Object.fromEntries(ruins.map(k => [k, { veio: veio[k], certo: certo[k] }])) });
      await ctx.close();
    }
    // a contagem de visitas: só no endereço publicado, e com o caminho da página sem busca, filtro nem ficha
    for (const w of so('endereco', [1280])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 900 }, extraHTTPHeaders: extra }), pg = await ctx.newPage(), pedidos = [];
      pg.on('request', r => new URL(r.url()).pathname.startsWith('/_vercel/') && pedidos.push(r.url()));
      await ctx.route(novo + '/**', async r => r.request().url().includes('/_vercel/') ? r.fulfill({ contentType: 'text/javascript', body: '' }) : r.fulfill({ response: await ctx.request.get(base + r.request().url().slice(novo.length)) }));
      let v = {};
      try {
        await pg.goto(base + '/sobre', { waitUntil: 'networkidle', timeout: 60000 }); const fora = pedidos.length;
        await pg.goto(novo + '/municipio?id=2611606&aba=politica#votos', { waitUntil: 'networkidle', timeout: 60000 });
        v = { fora, pedidos, enviado: await pg.evaluate(() => { const [tipo, muda] = [...window.vaq[0]]; return [tipo, muda({ type: 'pageview', url: location.href })]; }) };
      } catch (e) { v.erro = e.message.slice(0, 200); }
      confere(v.fora === 0 && JSON.stringify(v.pedidos) === JSON.stringify([novo + '/_vercel/insights/script.js']) && JSON.stringify(v.enviado) === JSON.stringify(['beforeSend', { type: 'pageview', url: novo + '/municipio' }]), `${w} a visita só é contada no endereço publicado, e vai só o caminho da página`, v);
      await ctx.close();
    }
    // ---------- celular e acabamento ----------
    // cidade e estado: as abas logo abaixo do nome, os números numa faixa que desliza e os quadros secundários recolhidos
    const textoVisivel = re => [...document.querySelectorAll('main p')].filter(p => p.checkVisibility() && new RegExp(re).test(p.textContent)).length;
    for (const rota of so('acabamento', ['/municipio?id=2611606', '/estado?uf=PE'])) {
      const ctx = await nav.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, reducedMotion: 'reduce', extraHTTPHeaders: extra }), pg = await ctx.newPage(), v = { erros: [] };
      pg.on('pageerror', e => v.erros.push(String(e))); pg.on('console', m => m.type() === 'error' && v.erros.push(m.text()));
      const escondidos = () => pg.evaluate(() => [...document.querySelectorAll('.aba-pg:not([hidden]) [data-rec]')].filter(x => [...x.children].slice(1).some(e => !e.matches('.sub,.num,.ver,.pe,.troca,.acoes') && !e.hidden && !e.getClientRects().length)).length);
      try {
        await pg.goto(base + rota, { waitUntil: 'networkidle', timeout: 60000 });
        Object.assign(v, await pg.evaluate(() => {
          const y = s => Math.round(document.querySelector(s).getBoundingClientRect().top + scrollY), fx = document.querySelector('.fatos'), rec = [...document.querySelectorAll('.rec')];
          return { abas: y('.abas--pg'), faixa: y('.fatos'), altoFaixa: fx.offsetHeight, desliza: fx.scrollWidth - fx.clientWidth, sobra: document.documentElement.scrollWidth - innerWidth, telas: +(document.documentElement.scrollHeight / 844).toFixed(1),
            quadros: rec.length, fechados: rec.filter(b => b.getAttribute('aria-expanded') === 'false').length, toque: Math.min(...rec.map(b => Math.round(b.getBoundingClientRect().height))) };
        }));
        v.recolhidos = await escondidos();
        await pg.locator('.rec').first().tap(); v.abriu = await escondidos();
        await pg.locator('.abas--pg [role="tab"], .abas--pg button').nth(1).tap(); await pg.waitForTimeout(400);
        await pg.locator('.abas--pg [role="tab"], .abas--pg button').nth(0).tap(); await pg.waitForTimeout(400); v.voltou = await escondidos();
        await pg.emulateMedia({ media: 'print' }); v.papel = await escondidos(); await pg.emulateMedia({ media: 'screen' });
        await pg.setViewportSize({ width: 1280, height: 900 }); await pg.waitForTimeout(300); v.largo = [await pg.locator('.rec').count(), await escondidos(), await pg.evaluate(() => !!document.querySelector('.cabf > .fatos'))];
      } catch (e) { v.erro = e.message.slice(0, 200); }
      confere(!v.erros.length && v.abas < 340 && v.faixa > v.abas && v.altoFaixa < 140 && v.desliza > 100 && v.sobra <= 0 && v.telas < 9, `390 ${rota}: as abas ficam logo abaixo do nome e os números, numa faixa que desliza`, v);
      confere(v.quadros >= 8 && v.fechados === v.quadros && v.toque >= 44 && v.recolhidos >= v.quadros - 1 && v.abriu === v.recolhidos - 1 && v.voltou === v.abriu && v.papel === 0 && JSON.stringify(v.largo) === '[0,0,true]', `390 ${rota}: os quadros secundários abrem no título, ficam abertos ao voltar à aba e saem inteiros no papel e na tela larga`, v);
      await ctx.close();
    }
    // Votações: o gráfico diz que traz as 40 mais recentes, e a marca se acerta com o dedo: o primeiro toque diz qual é, o segundo abre
    for (const w of so('acabamento', [390, 1280])) {
      const cel = w < 860, ctx = await nav.newContext({ viewport: { width: w, height: 844 }, hasTouch: cel, isMobile: cel, reducedMotion: 'reduce', extraHTTPHeaders: extra }), pg = await ctx.newPage(); let v = {};
      try {
        await pg.goto(base + '/congresso/votacoes', { waitUntil: 'networkidle', timeout: 60000 });
        v = await pg.evaluate(() => {
          const l = [...document.querySelectorAll('.mks')].map(m => [...m.querySelectorAll('a')]), alvo = a => { const r = a.getBoundingClientRect(); for (const d of [-4, r.height + 4]) if (document.elementFromPoint(r.left + r.width / 2, r.top + d) !== a) return false; return true; };
          l[0][0].scrollIntoView({ block: 'center' });
          return { linhas: l.length, marcas: l.map(x => x.length), vao: Math.max(...l[0].slice(1).map((a, i) => Math.round(10 * (a.getBoundingClientRect().left - l[0][i].getBoundingClientRect().right)) / 10)), alvo: l[0].filter(alvo).length,
            recentes: [...document.querySelectorAll('.mks + .eixo')].map(e => (e.textContent.match(/as (\d+) mais recentes/) || [])[1]).join(), url: l[0][5].getAttribute('href') };
        });
        if (cel) {
          const m = pg.locator('.mks a').nth(5); await m.tap(); await pg.waitForTimeout(200);
          v.dica = await pg.evaluate(() => (document.querySelector('#dicaF:not([hidden])') || {}).textContent || ''); v.ficou = new URL(pg.url()).search === '';
          await m.tap(); await pg.waitForTimeout(600); v.abriu = new URL(pg.url()).pathname + new URL(pg.url()).search === v.url;
        }
      } catch (e) { v.erro = e.message.slice(0, 200); }
      confere(v.linhas === 2 && v.recentes === v.marcas.join() && v.vao <= 0 && v.alvo === v.marcas[0] && (!cel || /Toque de novo/.test(v.dica) && v.ficou && v.abriu), `${w} a marca de cada votação tem área de clique inteira, e o gráfico diz que são as mais recentes`, v);
      await ctx.close();
    }
    // o índice "Nesta página" abre o que está recolhido, e o gráfico de um quadro recolhido se desenha quando ele se abre
    for (const w of so('acabamento', [390])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 844 }, hasTouch: true, isMobile: true, reducedMotion: 'reduce', extraHTTPHeaders: extra }), pg = await ctx.newPage(), v = {};
      const alto = s => pg.evaluate(x => Math.round((document.querySelector(x) || { getBoundingClientRect: () => ({ height: -1 }) }).getBoundingClientRect().height), s);
      try {
        await pg.goto(base + '/congresso/bancadas', { waitUntil: 'networkidle', timeout: 60000 });
        for (const [rot, alvo] of [['Lideranças', '#liderancas .lid'], ['Blocos da Câmara', '#camara .blc'], ['Trocas de partido', '[data-rec="movimentos"] > :last-child']]) { const antes = await alto(alvo); await pg.locator('.atalhos a', { hasText: rot }).tap(); await pg.waitForTimeout(250); v[rot] = [antes, await alto(alvo)]; }
        await pg.goto(base + '/emendas', { waitUntil: 'networkidle', timeout: 60000 }); const antes = await alto('#gSerie svg');
        await pg.locator('.rec', { hasText: 'Empenhado por ano' }).tap(); await pg.waitForSelector('#gSerie svg', { timeout: 15000 }); v.grafico = [antes, await alto('#gSerie svg')];
      } catch (e) { v.erro = e.message.slice(0, 200); }
      confere(!v.erro && Object.values(v).length === 4 && Object.values(v).every(([a, d]) => a <= 0 && d > 40), `${w} o índice da página abre o quadro recolhido, e o gráfico dele se desenha ao abrir`, v);
      await ctx.close();
    }
    // um estilo para cada coisa: "Baixar CSV" igual em todas as páginas, o método recolhido com o caminho para Sobre, e "página oficial" em uma linha
    for (const w of so('acabamento', [390, 1280])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 900 }, extraHTTPHeaders: extra }), pg = await ctx.newPage(), v = { csv: {}, metodo: {} };
      try {
        for (const r of ['/congresso/bancadas', '/congresso/semana', '/congresso/pauta', '/congresso/prazos', '/emendas?aba=estados', '/municipios?aba=prefeitos', '/dados']) {
          await pg.goto(base + r, { waitUntil: 'networkidle', timeout: 60000 });
          for (const k of await pg.evaluate(() => [...document.querySelectorAll('main button')].filter(b => b.textContent.trim() === 'Baixar CSV' && b.getClientRects().length).map(b => { const s = getComputedStyle(b); return [s.color, s.fontSize, s.fontWeight, s.borderTopWidth, s.backgroundColor].join(' '); }))) (v.csv[k] = v.csv[k] || new Set()).add(r);
          // semana sem sessão nem reunião (o recesso): a Pauta não tem lista para baixar
          if (r.endsWith('pauta')) v.semPauta = await pg.evaluate(() => /Nenhuma sessão ou reunião/.test(document.querySelector('main').innerText));
          if (r.endsWith('prazos')) v.oficial = await pg.evaluate(() => { const l = [...document.querySelectorAll('main a.ext')].filter(a => a.getClientRects().length); return [l.length, Math.max(...l.map(a => a.getClientRects().length))]; });
        }
        for (const r of ['/congresso', '/congresso/votacoes', '/congresso/bancadas', '/partido?sigla=PT&aba=governo', '/parlamentar?id=camara-160541&aba=votos']) {
          await pg.goto(base + r, { waitUntil: 'networkidle', timeout: 60000 });
          const antes = await pg.evaluate(textoVisivel, 'Taxa = votos iguais'), c = pg.locator('.calc > summary').first(); await c.click();
          v.metodo[r] = [antes, await pg.evaluate(textoVisivel, 'Taxa = votos iguais'), await pg.locator('.calc a[href="/sobre#governo"]').count() > 0];
        }
      } catch (e) { v.erro = e.message.slice(0, 200); }
      v.csv = Object.entries(v.csv).map(([k, l]) => `${k}: ${[...l].join(' ')}`);
      confere(v.csv.length === 1 && v.csv[0].split(' /').length === (v.semPauta ? 7 : 8) && v.oficial[0] > 0 && v.oficial[1] === 1, `${w} "Baixar CSV" tem um estilo só, e "página oficial" cabe em uma linha`, v);
      confere(!v.erro && Object.values(v.metodo).length === 5 && Object.values(v.metodo).every(([a, d, s]) => a === 0 && d === 1 && s), `${w} o método do voto com o governo fica recolhido, com o caminho para Sobre`, v.metodo);
      await ctx.close();
    }
    // réguas da ficha na mesma escala, partidos sem nome no desenho escritos embaixo e a sigla da comissão com o nome na dica
    for (const w of so('acabamento', [390, 1280])) {
      const ctx = await nav.newContext({ viewport: { width: w, height: 900 }, extraHTTPHeaders: extra }), pg = await ctx.newPage(), v = {};
      try {
        for (const id of ['camara-160541', 'senado-5672']) {
          await pg.goto(`${base}/parlamentar?id=${id}`, { waitUntil: 'networkidle', timeout: 60000 });
          v[id] = await pg.evaluate(() => [...document.querySelectorAll('.regua.rd')].map(r => { const li = r.closest('li, div'), pcs = [...(li.textContent.matchAll(/(\d+,\d)%/g))].map(x => +x[1].replace(',', '.')), eu = +r.querySelector('.tk.eu').getAttribute('d').match(/M([\d.]+)/)[1]; return [[...r.querySelectorAll('.eixo span')].map(x => x.textContent).join(' '), pcs.some(p => Math.abs(p - eu) < .06)]; }));
        }
        await pg.goto(base + '/congresso/bancadas', { waitUntil: 'networkidle', timeout: 60000 });
        v.cadeiras = await pg.evaluate(async () => { const b = await fetch('/recortes/bancadas.json').then(r => r.json()); return ['camara', 'senado'].map(c => { const s = document.getElementById(c), des = [...s.querySelectorAll('.plen__l:first-child .faixa i:not([hidden]) b')].map(x => +x.textContent), txt = [...s.querySelector('.plen__sem').textContent.matchAll(/\((\d+)\)/g)].map(x => +x[1]); return [des.length > 2, txt.length > 2, des.concat(txt).reduce((a, x) => a + x, 0) === b[c].em_exercicio, des.length + txt.length === b[c].partidos.filter(p => p.atual).length]; }); });
        await pg.goto(base + '/congresso/proposicoes', { waitUntil: 'networkidle', timeout: 60000 });
        v.sigla = await pg.evaluate(async () => { const d = await fetch('/recortes/proposicoes.json').then(r => r.json()), x = document.createElement('div'); x.innerHTML = P.orgaoCurto('CMO', d.orgaos) + P.orgaoCurto('PLEN', d.orgaos); const s = x.querySelector('.abr'); return [s.firstChild.textContent, s.dataset.d, x.lastChild.textContent, d.orgaos.CMO]; });
      } catch (e) { v.erro = e.message.slice(0, 200); }
      confere(['camara-160541', 'senado-5672'].every(k => (v[k] || []).length === 3 && v[k].every(([e, ok]) => e === '0% 50% 100%' && ok)), `${w} as três réguas da ficha vão de 0 a 100%, com o traço no número escrito`, v);
      confere(v.cadeiras && v.cadeiras.flat().every(Boolean) && v.sigla[0] === 'CMO' && v.sigla[1] === v.sigla[3] && v.sigla[2] === 'Plenário', `${w} em Bancadas, todo partido tem o nome no desenho ou embaixo dele; em Proposições, a comissão vem pela sigla`, v);
      await ctx.close();
    }
  }
  await nav.close();
  if (!feitas) { console.error('Nenhuma verificação foi feita: --rotas confere só rotas e --blocos só interações, um de cada vez.'); process.exit(2); }
  console.log(problemas ? `\n${problemas} de ${feitas} verificações com problema` : `\n${feitas} verificações: rotas sem erro, sem rolagem horizontal e sem tabela cortada; interações conferidas`);
  process.exit(problemas ? 1 : 0);
})();
