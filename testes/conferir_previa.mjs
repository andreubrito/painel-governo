/* A prévia do link (middleware.js): quem monta o cartão do WhatsApp recebe o nome da cidade, do parlamentar, do ministério, do
   projeto ou da votação; gente e endereço errado recebem a página de sempre. Vale com o site aberto. O servidor local não roda o middleware: aqui ele é
   chamado direto, e lê as páginas e os recortes do site servido.

   Uso: node testes/conferir_previa.mjs http://localhost:8000 */
import carrega from './_middleware.js';
const middleware = await carrega({ fechado: false });
const base = (process.argv[2] || 'http://localhost:8000').replace(/\/$/, '');
const ler = async c => { const r = await fetch(`${base}/recortes/${c}.json`); if (!r.ok) throw new Error(`${c}: ${r.status}`); return r.json(); };
const pedir = (rota, quem) => middleware(new Request(base + rota, { headers: { 'user-agent': quem } }));
const ZAP = 'WhatsApp/2.24.6.77 A', CHROME = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36';
const semHtml = t => t.replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
const meta = (html, m) => { const l = [...html.matchAll(new RegExp(`<meta (?:name|property)="${m}" content="([^"]*)"`, 'g'))]; return l.length === 1 ? semHtml(l[0][1]) : `${l.length} vezes`; };

let ruins = 0;
const confere = (ok, o, veio) => { console.log(`${ok ? 'ok  ' : 'ERRO'} ${o}${ok ? '' : ': ' + JSON.stringify(veio)}`); if (!ok) ruins++; };

const [rec, lira, pt, sau] = await Promise.all([ler('municipio/2611606'), ler('parlamentar/camara-160541'), ler('partido/PT'), ler('governo/saude')]);
const projetos = [...new Set(JSON.stringify(await ler('prazos')).match(/"(?:PL|PLP|PLN|PEC|MPV)-\d+-\d{4}"/g))].map(x => x.slice(1, -1)), votacoes = (await ler('votacoes')).votacoes || [];
const casos = [
  ['/municipio?id=2611606&aba=emendas', `${rec.nome} (${rec.uf})`], ['/estado?uf=PE', 'Pernambuco'],
  ['/parlamentar?id=camara-160541', `${lira.nome} (${lira.partido}-${lira.uf})`], ['/partido?sigla=PT', `${pt.nome} (PT)`], ['/ministerio?id=saude', sau.nome], ['/dossie?ministerio=saude', `Dossiê: ${sau.nome}`],
  ['/dossie?estado=PE', 'Dossiê: Pernambuco'], ['/dossie?municipio=2611606', `Dossiê: ${rec.nome} (${rec.uf})`], ['/dossie?parlamentar=camara-160541', `Dossiê: ${lira.nome} (`],
  ...[0, .3, .6, .9].map(f => projetos[Math.floor(projetos.length * f)]).map(k => [`/proposicao?id=${k}`, k.replace(/-(\d+)-/, ' $1/'), true]),
  ...votacoes.slice(0, 2).map(v => [`/congresso/votacoes?id=${v.id}`, v.rot || 'Votação', true]),
];
for (const [rota, nome, comTexto] of casos) {
  const r = await pedir(rota, ZAP), html = r ? await r.text() : '', t = meta(html, 'og:title'), d = meta(html, 'og:description');
  confere(r && t.startsWith(nome) && html.includes(`<title>${t.replace(/&/g, '&amp;').replace(/"/g, '&quot;')} · `) && d.length > 20 && d.length <= 201 && d === meta(html, 'description') && html.includes('/js/painel.js'), `${rota} → ${t}${comTexto ? ` | ${d.slice(0, 70)}…` : ''}`, { esperava: nome, titulo: t, descricao: d });
}
confere(casos.length === 15, 'há projeto com prazo e votação para conferir', { projetos: projetos.length, votacoes: votacoes.length });
const iguais = ['/', '/emendas', '/municipio', '/municipio?id=9999999', '/municipio?id=../capa', '/parlamentar?id=camara-1', '/proposicao?id=PL-0-1900', '/partido?sigla=%3Cscript%3E', '/dossie', '/dossie?estado=XX', '/dossie?ministerio=nenhum', '/governo', '/ministerio', '/ministerio?id=nenhum', '/ministerio?id=../saude', '/dossie?uf=PE', '/recortes/hoje.json'];
const mudou = []; for (const r of iguais) if (await pedir(r, ZAP) !== undefined) mudou.push(r);
confere(!mudou.length, 'página sem ficha, endereço errado e registro que não existe ficam como estão', mudou);
confere(await pedir('/municipio?id=2611606', CHROME) === undefined, 'navegador comum recebe a página de sempre');
console.log(ruins ? `${ruins} com problema` : 'prévia do link conferida');
process.exit(ruins ? 1 : 0);
