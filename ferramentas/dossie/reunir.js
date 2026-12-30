/* Passo 1 do dossiê de reunião: reúne os fatos de um parlamentar, município, estado ou ministério.
     node ferramentas/dossie/reunir.js "Isnaldo Bulhões"      (ou "Arapiraca/AL", "Alagoas", "AL", "Ministério da Saúde", "camara-204436")
   Abre /dossie no site publicado, roda fatos.js dentro da página e grava, em <pasta>/<quem>_<dia>/:
     fatos.md    o que se lê para escrever: cada fato com um código (F1, F2…), por assunto, com fonte e data
     fatos.json  os mesmos fatos, com endereço, para montar.js conferir e citar
     folha.html  as folhas de dados do site, com letra e fotos dentro, que vêm depois do texto
   Pasta: PAINEL_DOSSIES ou /mnt/project-files/dossies. Outro endereço do site (prévia, cópia local): PAINEL_SITE. Nada vai para o repositório. */
'use strict';
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const CFG = JSON.parse(fs.readFileSync(path.join(__dirname, '../../config/site.json'), 'utf8'));
const SITE = process.env.PAINEL_SITE || CFG.endereco, PASTA = process.env.PAINEL_DOSSIES || '/mnt/project-files/dossies';
const pedido = process.argv.slice(2).join(' ').trim();
if (!pedido) { console.error('Diga de quem é o dossiê: node ferramentas/dossie/reunir.js "nome"'); process.exit(1); }

// de um nome ao registro do site; mais de um candidato, quem chamou escolhe
async function acha(p, q) {
  return p.evaluate(async q => {
    const s = P.semAcento, lim = s(q).replace(/^(dossie )?(d[aoe] )?/, '').replace(/^(deputad[oa]( federal)?|senador[a]?|ministerio d[aoe]s?|prefeitura de|municipio de|cidade de|estado d[aoe]) /, ''), m = lim.match(/^(.*?)[\s,/(-]+([a-z]{2})\)?$/), pal = lim.split(' ').filter(Boolean);
    if (/^(camara|senado)-\d+$/.test(q)) return [['parlamentar', q, q]];
    if (/^\d{7}$/.test(q)) return [['municipio', q, q]];
    const uf = Object.entries(P.UFS).find(([k, n]) => k === q.toUpperCase() || s(n) === lim); if (uf && !/^(municipio|cidade|prefeitura)/.test(s(q))) return [['estado', uf[0], uf[1]]];
    const [b, c, g] = await Promise.all([P.json('busca.json'), P.json('busca_municipios.json'), P.json('governo.json')]);
    const min = g.pastas.filter(x => [x.slug, x.nome, x.curto, x.sigla].some(y => s(y) === lim || s(y) === s(q))); if (min.length === 1) return [['ministerio', min[0].slug, min[0].nome]];
    const cid = c.itens.filter(x => m && P.UFS[m[2].toUpperCase()] ? s(x[1]) === m[1] && x[2] === m[2].toUpperCase() : s(x[1]) === lim).map(x => ['municipio', x[0], `${x[1]} (${x[2]})`]);
    const par = b.itens.filter(x => x[0] === 'p').map(x => [x, s(x[2]), x[4] || '']), igual = par.filter(x => x[1] === lim), tem = igual.length ? igual : par.filter(x => pal.every(w => (' ' + x[2] + ' ' + x[1]).includes(' ' + w)));
    return [...cid, ...(/^(municipio|cidade|prefeitura)/.test(s(q)) || m && cid.length ? [] : tem.map(x => ['parlamentar', x[0][1], `${x[0][2]}, ${x[0][3]}`]))];
  }, q);
}

// o site às vezes recusa a máquina da nuvem por alguns segundos (403): espera e tenta de novo
async function insiste(f) { for (let i = 0; ; i++) try { return await f(); } catch (e) { if (i === 3 || e.fechado) throw e; await new Promise(r => setTimeout(r, 8000 * (i + 1))); } }
const abre = (p, rota, sel) => insiste(async () => { await p.goto(SITE + rota, { waitUntil: 'load', timeout: 60000 });
  if (new URL(p.url()).pathname === '/login') throw Object.assign(new Error('O site está fechado e pediu entrada: falta a chave de leitura no ambiente do Claude (CONTEXTO.md, "Login").'), { fechado: true });
  await p.waitForSelector(sel, { timeout: 25000 }); });

(async () => {
  const b = await chromium.launch(), ctx = await b.newContext({ locale: 'pt-BR', timezoneId: 'America/Sao_Paulo', viewport: { width: 1280, height: 900 }, acceptDownloads: true }), p = await ctx.newPage();
  try {
    await abre(p, '/dossie', '#dossie section');
    const l = await insiste(() => acha(p, pedido));
    if (l.length !== 1) { console.error(l.length ? `Mais de um registro serve. Rode de novo com o código:\n${l.slice(0, 20).map(x => `  ${x[1]}  ${x[2]}`).join('\n')}` : `Nada encontrado para "${pedido}". Tente o nome como está no site, "Cidade/UF" ou o código da ficha.`); process.exitCode = 2; return; }
    const [tipo, id] = l[0], rota = `/dossie?${tipo}=${encodeURIComponent(id)}`;
    await abre(p, rota + '&junto=1', '#dHtml');
    const nome = await p.evaluate(() => document.querySelector('.dossie h1').textContent.trim()), hoje = await p.evaluate(() => P.hojeISO());
    const slug = nome.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''), dir = path.join(PASTA, `${slug}_${hoje}`);
    fs.mkdirSync(dir, { recursive: true });
    const [baixa] = await Promise.all([p.waitForEvent('download', { timeout: 60000 }), p.click('#dHtml')]); await baixa.saveAs(path.join(dir, 'folha.html'));
    await p.evaluate(fs.readFileSync(path.join(__dirname, 'fatos.js'), 'utf8'));
    const gs = await insiste(() => p.evaluate(([t, i]) => FATOS.reune(t, i), [tipo, id]));
    const meta = await p.evaluate(() => ({ sub: document.querySelector('.dossie .d-sub').textContent.trim() }));
    let k = 0; const fatos = {}; gs.forEach(g => g.l.forEach(x => { const c = 'F' + ++k; x.c = c; fatos[c] = { t: x.t, f: x.f || g.f, d: x.d || g.d, u: x.u || g.u }; }));
    fs.writeFileSync(path.join(dir, 'fatos.json'), JSON.stringify({ tipo, id, nome, sub: meta.sub, dia: hoje, ficha: CFG.endereco + rota, fatos }, null, 1));
    const dt = d => d ? d.split('-').reverse().join('/') : 'sem data';
    fs.writeFileSync(path.join(dir, 'fatos.md'), `# Fatos: ${nome} (${tipo}, ${id}), reunidos em ${dt(hoje)}\n\n${gs.map(g => `## ${g.t}\nFonte: ${g.f}, ${dt(g.d)}\n${g.l.map(x => `${x.c} ${x.t}`).join('\n')}`).join('\n\n')}\n`);
    const tam = fs.statSync(path.join(dir, 'fatos.md')).size;
    console.log(`${nome}: ${k} fatos em ${gs.length} assuntos (${Math.round(tam / 1024)} KB, cerca de ${Math.round(tam / 3300)} mil tokens)\n${dir}`);
  } finally { await b.close(); }
})().catch(e => { console.error('Falhou:', e.message); process.exit(1); });
