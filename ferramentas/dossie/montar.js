/* Passo 3 do dossiê de reunião: confere o texto e monta o arquivo.
     node ferramentas/dossie/montar.js <pasta do dossiê>        (--rascunho só confere os números, sem abrir as notícias nem gerar arquivo)
   Lê na pasta: texto.md, fatos.json, folha.html e, se houver, achados.json: [{ c: "E1", d: "2026-12-21", v: "veículo", t: "título", u: "endereço", tr: "trecho literal" }]
   Grava Dossie_<quem>_<dia>.html, um arquivo só, e o .pdf. Não grava se um número não estiver no fato citado, se um parágrafo não tiver
   fonte, se um trecho de notícia não estiver na página dela ou se o texto passar de duas páginas. */
'use strict';
const fs = require('fs'), path = require('path'), D = require('./texto.js'), { le } = require('./ler.js');
const dir = process.argv.slice(2).find(x => !x.startsWith('--')), RASCUNHO = process.argv.includes('--rascunho');
if (!dir) { console.error('Diga a pasta do dossiê: node ferramentas/dossie/montar.js <pasta>'); process.exit(1); }
const ler = f => fs.readFileSync(path.join(dir, f), 'utf8'), CFG = JSON.parse(fs.readFileSync(path.join(__dirname, '../../config/site.json'), 'utf8'));
const chato = t => String(t).normalize('NFKC').replace(/[“”«»]/g, '"').replace(/[‘’]/g, "'").replace(/[–—]/g, '-').replace(/\s+/g, ' ').replace(/ ([,.;:!?)])/g, '$1').trim().toLowerCase();

(async () => {
  const J = JSON.parse(ler('fatos.json')), ach = fs.existsSync(path.join(dir, 'achados.json')) ? JSON.parse(ler('achados.json')) : [], base = { ...J.fatos };
  ach.forEach(a => { base[a.c] = { t: `${a.t} ${a.tr}`, f: a.v, d: a.d, u: a.u, titulo: a.t, ext: true }; });
  const secoes = D.le(ler('texto.md')), { erros, avisos } = D.confere(secoes, base, `${J.nome} ${J.sub} ${CFG.nome || ''}`), usados = new Set(secoes.flatMap(s => s.b.flatMap(b => b.cit)));
  if (!RASCUNHO) await Promise.all(ach.filter(a => usados.has(a.c)).map(async a => {
    try { const p = await le(a.u), tudo = chato(p.tudo); a.tr.split(/\s*\[…\]\s*/).forEach(x => { if (!tudo.includes(chato(x))) erros.push(`${a.c}: o trecho não está em ${a.u}: “${x.slice(0, 80)}”`); }); if (p.dia && p.dia !== a.d) avisos.push(`${a.c}: a página diz ${p.dia}, achados.json diz ${a.d}`); }
    catch (e) { erros.push(`${a.c}: não consegui abrir a notícia (${e.message}): ${a.u}`); }
  }));
  const nums = secoes.flatMap(s => s.b.flatMap(b => D.numeros(b.t))).length;
  if (avisos.length) console.log('Para olhar:\n' + avisos.map(x => '  ' + x).join('\n'));
  if (erros.length) { console.error(`\n${erros.length} erro(s):\n` + erros.map(x => '  ' + x).join('\n')); process.exit(1); }
  console.log(`Conferido: ${nums} números e datas, todos nos fatos citados; ${usados.size} fatos usados${RASCUNHO ? '' : `; ${ach.filter(a => usados.has(a.c)).length} notícias abertas, com o trecho na página`}.`);
  if (RASCUNHO) return;

  const folha = ler('folha.html'), css = fs.readFileSync(path.join(__dirname, 'texto.css'), 'utf8'), topo = (folha.match(/<div class="d-pes">[\s\S]*?<\/h1>[\s\S]*?<\/div><\/div>/) || folha.match(/<h1>[\s\S]*?<\/h1>\s*(?:<p class="d-sub">[\s\S]*?<\/p>)?/) || [''])[0];
  if (!topo) throw new Error('não achei o alto da folha de dados');
  const art = D.desenha(secoes, base, { topo, marca: CFG.nome, dia: J.dia, folha: true });
  const html = folha.replace('</style>', () => `${css}</style>`).replace(/<title>[^<]*/, () => `<title>Dossiê de reunião: ${J.nome.replace(/[<&]/g, '')} · ${CFG.nome}`).replace('<article class="dossie"', () => `${art}\n<article class="dossie"`);
  const nome = `Dossie_${J.nome.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^A-Za-z0-9]+/g, '_').replace(/^_|_$/g, '')}_${J.dia}`, sai = path.join(dir, nome);
  const { chromium } = require('playwright'), b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1280, height: 900 } }), falhas = []; p.on('pageerror', e => falhas.push(e.message));
  try {
    await p.setContent(html, { waitUntil: 'load' }); await p.evaluate(() => document.fonts.ready);
    const pdf = await p.pdf({ preferCSSPageSize: true, printBackground: true }), pag = (pdf.toString('latin1').match(/\/Type\s*\/Page(?![s\w])/g) || []).length;
    for (const w of [390, 1280]) { await p.setViewportSize({ width: w, height: 900 }); const s = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth); if (s > 0) falhas.push(`rolagem horizontal de ${s} px em ${w}`); }
    if (falhas.length) throw new Error(falhas.join('; '));
    if (pag > 3) { console.error(`O documento tem ${pag} páginas: o texto passou de duas. Corte e rode de novo.`); process.exitCode = 1; fs.writeFileSync(path.join(require('os').tmpdir(), nome + '.pdf'), pdf); return; }
    fs.writeFileSync(sai + '.html', html); fs.writeFileSync(sai + '.pdf', pdf); console.log(`${pag} páginas\n${sai}.html\n${sai}.pdf`);
  } finally { await b.close(); }
})().catch(e => { console.error('Falhou:', e.message); process.exit(1); });
