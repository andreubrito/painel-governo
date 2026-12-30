/* Lê uma notícia para o dossiê: node ferramentas/dossie/ler.js endereço [endereço…]
   Mostra o título, a data que a página declara e os parágrafos. montar.js usa a mesma leitura para conferir se o trecho citado está lá. */
'use strict';
const { execFile } = require('child_process');

const AGENTE = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36";
const ENT = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " ", ndash: "–", mdash: "—", ldquo: "“", rdquo: "”", lsquo: "‘", rsquo: "’", hellip: "…", ordm: "º", ordf: "ª", sect: "§", deg: "°" };
const ACENTO = { acute: "\u0301", grave: "\u0300", circ: "\u0302", tilde: "\u0303", cedil: "\u0327", uml: "\u0308" };

const caractere = (n) => { try { return String.fromCodePoint(n); } catch (e) { return " "; } };
const semEnt = (t) => t
  .replace(/&#x([0-9a-f]+);/gi, (_, h) => caractere(parseInt(h, 16)))
  .replace(/&#(\d+);/g, (_, d) => caractere(+d))
  .replace(/&([a-zA-Z])(acute|grave|circ|tilde|cedil|uml);/g, (_, l, a) => (l + ACENTO[a]).normalize("NFC"))
  .replace(/&([a-z]+);/gi, (m, e) => ENT[e.toLowerCase()] || m);
const limpa = (h) => semEnt(h.replace(/<[^>]+>/g, " ")).replace(/[\u00a0\u202f\s]+/g, " ").trim();

// parte dos jornais ainda publica em ISO-8859-1, e o aviso vem no cabeçalho da resposta ou no alto da página
function decodifica(bytes, tipo) {
  const alto = Buffer.from(bytes.subarray(0, 3000)).toString("latin1");
  const nome = (/charset=["']?([\w-]+)/i.exec(tipo || "") || /<meta[^>]+charset=["']?([\w-]+)/i.exec(alto) || [])[1] || "utf-8";
  try { return new TextDecoder(nome).decode(bytes); } catch (e) { return new TextDecoder("utf-8").decode(bytes); }
}

function interpreta(html) {
  const h = html.replace(/<(script|style|noscript|svg)\b(?![^>]*ld\+json)[\s\S]*?<\/\1>/gi, " ");
  const meta = (k) => {
    const m = h.match(new RegExp(`<meta[^>]+(?:property|name|itemprop)=["']${k}["'][^>]*>`, "i"));
    return m ? limpa((m[0].match(/content="([^"]*)"/i) || m[0].match(/content='([^']*)'/i) || [])[1] || "") : "";
  };
  const dia = meta("article:published_time") || (h.match(/"datePublished"\s*:\s*"([^"]+)"/) || [])[1] || (h.match(/<time[^>]+datetime=["']([^"']+)/i) || [])[1] || "";
  const corpo = h.replace(/<script[\s\S]*?<\/script>/gi, " ");
  const ps = [...corpo.matchAll(/<(p|h1|h2|h3|li)\b[^>]*>([\s\S]*?)<\/\1>/gi)].map((m) => limpa(m[2])).filter((t) => t.length > 60);
  return {
    titulo: meta("og:title") || limpa((h.match(/<title[^>]*>([\s\S]*?)<\/title>/i) || [])[1] || ""),
    veiculo: meta("og:site_name"),
    dia: /^\d{4}-\d{2}-\d{2}/.test(dia) ? dia.slice(0, 10) : "",
    paragrafos: [...new Set(ps)],
    tudo: limpa(corpo),
  };
}

const baixa = u => new Promise((ok, erro) => execFile('curl', ['-sSL', '--compressed', '-m', '45', '-A', AGENTE, '-w', '\n%{http_code} %{content_type}', '--', u], { maxBuffer: 3e7, encoding: 'buffer' }, (e, s) => {
  if (e) return erro(new Error(String(e.message).split('\n')[0]));
  const i = s.lastIndexOf('\n'), [c, ...tipo] = s.subarray(i + 1).toString().split(' ');
  return c === '200' ? ok(decodifica(s.subarray(0, i), tipo.join(' '))) : erro(new Error(`resposta ${c}`));
}));
async function le(u) { if (!/^https?:\/\//.test(u)) throw new Error('endereço inválido'); return interpreta(await baixa(u)); }
const mostra = (u, x) => { let k = 0; return `\n=== ${x.titulo}\n${x.veiculo} | ${x.dia || 'sem data na página'} | ${u}\n${x.paragrafos.filter(p => (k += p.length) < 5200).join('\n')}`; };

module.exports = { le, mostra, decodifica, interpreta };
if (require.main === module) (async () => { for (const u of process.argv.slice(2)) try { console.log(mostra(u, await le(u))); } catch (e) { console.log(`\n=== NÃO LEU ${u}: ${e.message}`); } })();
