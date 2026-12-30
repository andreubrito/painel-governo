/* Passo 3 do dossiê de reunião: confere o texto e monta o arquivo.
     node ferramentas/dossie/montar.js <pasta do dossiê>        (--rascunho só confere os números, sem abrir as notícias nem gerar arquivo)
   Lê na pasta: texto.md, fatos.json, folha.html e, se houver, achados.json: [{ c: "E1", d: "2026-12-21", v: "veículo", t: "título", u: "endereço", tr: "trecho literal" }]
   Grava Dossie_<quem>_<dia>.html, um arquivo só, e o .pdf. Não grava se um número não estiver no fato citado, se um parágrafo não tiver
   fonte, se um trecho de notícia não estiver na página dela ou se o documento passar de quatro páginas: duas de texto e duas de dados, com as fontes no fim. */
'use strict';
const fs = require('fs'), path = require('path'), D = require('../../site/js/dossie/texto.js'), { le } = require('./ler.js');
const CFG = JSON.parse(fs.readFileSync(path.join(__dirname, '../../config/site.json'), 'utf8'));

// lê a pasta e confere o texto. Com as notícias (padrão), abre cada uma das citadas e procura o trecho nela; fatos e notícias são o que o texto usa
async function confere(dir, { noticias = true } = {}) {
  const ler = f => fs.readFileSync(path.join(dir, f), 'utf8'), J = JSON.parse(ler('fatos.json')), ach = fs.existsSync(path.join(dir, 'achados.json')) ? JSON.parse(ler('achados.json')) : [], base = { ...J.fatos };
  ach.forEach(a => { base[a.c] = D.daNoticia(a); });
  const conhecido = `${J.nome} ${J.sub} ${CFG.nome || ''}`, secoes = D.le(ler('texto.md')), { erros, avisos } = D.confere(secoes, base, conhecido), ruins = new Set(), usados = new Set(secoes.flatMap(s => s.b.flatMap(b => b.cit))), tam = D.tamanho(secoes);
  if (tam > D.TAMANHO) erros.push(`o texto tem ${tam} caracteres; o limite é ${D.TAMANHO}`);
  if (noticias) await Promise.all(ach.filter(a => usados.has(a.c)).map(async a => {
    try { const p = await le(a.u); D.foraDaPagina(a.tr, p.tudo).forEach(x => { ruins.add(a.c); erros.push(`${a.c}: o trecho não está em ${a.u}: “${x.slice(0, 80)}”`); }); if (p.dia && p.dia !== a.d) avisos.push(`${a.c}: a página diz ${p.dia}, achados.json diz ${a.d}`); }
    catch (e) { ruins.add(a.c); erros.push(`${a.c}: não consegui abrir a notícia (${e.message}): ${a.u}`); }
  }));
  return { J, base, secoes, conhecido, erros, avisos, ruins, usados, achados: ach.filter(a => usados.has(a.c)) };
}
module.exports = { confere };

if (require.main === module) (async () => {
  const dir = process.argv.slice(2).find(x => !x.startsWith('--')), RASCUNHO = process.argv.includes('--rascunho');
  if (!dir) { console.error('Diga a pasta do dossiê: node ferramentas/dossie/montar.js <pasta>'); process.exit(1); }
  const { J, base, secoes, erros, avisos, usados, achados } = await confere(dir, { noticias: !RASCUNHO }), nums = secoes.flatMap(s => s.b.flatMap(b => D.numeros(b.t))).length;
  if (avisos.length) console.log('Para olhar:\n' + avisos.map(x => '  ' + x).join('\n'));
  if (erros.length) { console.error(`\n${erros.length} erro(s):\n` + erros.map(x => '  ' + x).join('\n')); process.exit(1); }
  console.log(`Conferido: ${nums} números e datas, todos nos fatos citados; ${usados.size} fatos usados${RASCUNHO ? '' : `; ${achados.length} notícias abertas, com o trecho na página`}.`);
  if (RASCUNHO) return;

  const css = fs.readFileSync(path.join(__dirname, '../../site/estilo/dossie-texto.css'), 'utf8'), folha = fs.readFileSync(path.join(dir, 'folha.html'), 'utf8'), nome = D.arquivo(J.nome, J.dia), sai = path.join(dir, nome);
  const { chromium } = require('playwright'), b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1280, height: 900 } }), falhas = []; p.on('pageerror', e => falhas.push(e.message));
  try {
    let html;
    for (const px of D.LETRAS) { html = D.monta(secoes, base, { folha, css, nome: J.nome, marca: CFG.nome, dia: J.dia, px }); await p.setContent(html, { waitUntil: 'load' }); await p.evaluate(() => document.fonts.ready); if (await p.evaluate(`(${D.cabe})(document)`)) { console.log(`Letra do texto: ${px}`); break; } }
    const pdf = await p.pdf({ preferCSSPageSize: true, printBackground: true }), pag = (pdf.toString('latin1').match(/\/Type\s*\/Page(?![s\w])/g) || []).length;
    for (const w of [390, 1280]) { await p.setViewportSize({ width: w, height: 900 }); const s = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth); if (s > 0) falhas.push(`rolagem horizontal de ${s} px em ${w}`); }
    if (falhas.length) throw new Error(falhas.join('; '));
    if (pag > 4) { console.error(`O documento tem ${pag} páginas, e o limite é quatro: duas de texto e duas de dados, com as fontes no fim. Corte e rode de novo.`); process.exitCode = 1; fs.writeFileSync(path.join(require('os').tmpdir(), nome + '.pdf'), pdf); return; }
    fs.writeFileSync(sai + '.html', html); fs.writeFileSync(sai + '.pdf', pdf); console.log(`${pag} páginas\n${sai}.html\n${sai}.pdf`);
  } finally { await b.close(); }
})().catch(e => { console.error('Falhou:', e.message); process.exit(1); });
