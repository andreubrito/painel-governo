/* Lê uma notícia para o dossiê: node ferramentas/dossie/ler.js endereço [endereço…]
   Mostra o título, a data que a página declara e os parágrafos. montar.js usa a mesma leitura para conferir se o trecho citado está lá. */
'use strict';
const { execFile } = require('child_process');
const AG = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36';
const ENT = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', ndash: '–', mdash: '—', ldquo: '“', rdquo: '”', lsquo: '‘', rsquo: '’', hellip: '…', ordm: 'º', ordf: 'ª', sect: '§', deg: '°' };
const letra = { acute: '\u0301', grave: '\u0300', circ: '\u0302', tilde: '\u0303', cedil: '\u0327', uml: '\u0308' };
const semEnt = t => t.replace(/&#x([0-9a-f]+);/gi, (_, h) => String.fromCodePoint(parseInt(h, 16))).replace(/&#(\d+);/g, (_, d) => String.fromCodePoint(+d)).replace(/&([a-zA-Z])(acute|grave|circ|tilde|cedil|uml);/g, (_, l, a) => (l + letra[a]).normalize('NFC')).replace(/&([a-z]+);/gi, (m, e) => ENT[e.toLowerCase()] || m);
const limpa = h => semEnt(h.replace(/<[^>]+>/g, ' ')).replace(/[\u00a0\u202f\s]+/g, ' ').trim();
const baixa = u => new Promise((ok, erro) => execFile('curl', ['-sSL', '--compressed', '-m', '45', '-A', AG, '-w', '\n%{http_code}', '--', u], { maxBuffer: 3e7 }, (e, s) => { if (e) return erro(new Error(String(e.message).split('\n')[0])); const i = s.lastIndexOf('\n'), c = s.slice(i + 1); return c === '200' ? ok(s.slice(0, i)) : erro(new Error(`resposta ${c}`)); }));

async function le(u) {
  if (!/^https?:\/\//.test(u)) throw new Error('endereço inválido');
  const h = (await baixa(u)).replace(/<(script|style|noscript|svg)\b(?![^>]*ld\+json)[\s\S]*?<\/\1>/gi, ' '), meta = k => { const m = h.match(new RegExp(`<meta[^>]+(?:property|name|itemprop)=["']${k}["'][^>]*>`, 'i')); return m ? limpa((m[0].match(/content=["']([^"']*)["']/i) || [])[1] || '') : ''; };
  const dia = meta('article:published_time') || (h.match(/"datePublished"\s*:\s*"([^"]+)"/) || [])[1] || (h.match(/<time[^>]+datetime=["']([^"']+)/i) || [])[1] || '';
  const corpo = h.replace(/<script[\s\S]*?<\/script>/gi, ' '), ps = [...corpo.matchAll(/<(p|h1|h2|h3|li)\b[^>]*>([\s\S]*?)<\/\1>/gi)].map(m => limpa(m[2])).filter(t => t.length > 60);
  return { titulo: meta('og:title') || limpa((h.match(/<title[^>]*>([\s\S]*?)<\/title>/i) || [])[1] || ''), veiculo: meta('og:site_name'), dia: dia.slice(0, 10), paragrafos: [...new Set(ps)], tudo: limpa(corpo) };
}
module.exports = { le };
if (require.main === module) (async () => { for (const u of process.argv.slice(2)) try { const x = await le(u); let k = 0; console.log(`\n=== ${x.titulo}\n${x.veiculo} | ${x.dia} | ${u}\n${x.paragrafos.filter(p => (k += p.length) < 5200).join('\n')}`); } catch (e) { console.log(`\n=== NÃO LEU ${u}: ${e.message}`); } })();
