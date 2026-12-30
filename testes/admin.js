/* Confere a página admin por dentro (api/admin), sem rede: node testes/admin.js. O Resend e o Claude são de mentira; o resto é o código que vai ao ar,
   até a ferramenta com que a tarefa do Claude entrega o texto (ferramentas/dossie/tarefa.js). */
'use strict';
const A = require('assert'), http = require('http'), fs = require('fs'), os = require('os'), path = require('path'), { execFile } = require('child_process');
const ROTAS = Object.fromEntries(['entrar', 'sessao', 'dossie', 'entrega'].map(r => [r, require(`../api/admin/${r}.js`)]));
const VARS = { ADMIN_JWT_SECRET: 'segredo-de-mentira-com-mais-de-32-letras', ADMIN_EMAILS: 'dona@exemplo.com, outra@exemplo.com', RESEND_API_KEY: 're_de_mentira', EMAIL_FROM: 'Site <x@exemplo.com>' };
const TAREFA = { DOSSIE_TAREFA_URL: 'https://api.anthropic.com/v1/claude_code/routines/trig_de_mentira/fire', DOSSIE_TAREFA_TOKEN: 'chave-de-mentira' };
[...Object.keys(VARS), ...Object.keys(TAREFA)].forEach(k => { delete process.env[k]; });
console.log = (f => (...a) => { if (!/^\[dossie\]/.test(a[0])) f(...a); })(console.log); console.error = () => 0;   // o registro das funções não interessa aqui

// o que sairia para a internet para aqui
const emails = [], disparos = []; let claude = () => new Response(JSON.stringify({ claude_code_session_url: 'https://claude.ai/code/session_x' }), { status: 200 });
const fetchDeVerdade = globalThis.fetch;
globalThis.fetch = async (u, op) => {
  const h = new URL(u.url || u).hostname, op2 = op || u;
  if (h === '127.0.0.1') return fetchDeVerdade(u, op);
  if (h === 'api.resend.com') { emails.push(JSON.parse(op2.body)); return new Response('{"id":"1"}', { status: 200, headers: { 'content-type': 'application/json' } }); }
  if (h === 'api.anthropic.com') { const c = new Headers(op.headers); disparos.push({ u: String(u), aut: c.get('authorization'), beta: c.get('anthropic-beta'), t: JSON.parse(JSON.parse(op.body).text) }); return claude(); }
  throw new Error('pedido para fora: ' + h);
};
// a Vercel lê o JSON antes de chamar a função
const srv = http.createServer((q, r) => { let c = ''; q.on('data', x => { c += x; }); q.on('end', () => { try { q.body = c ? JSON.parse(c) : undefined; } catch (e) { q.body = undefined; } const f = ROTAS[(q.url.match(/^\/api\/admin\/(\w+)/) || [])[1]]; if (f) f(q, r); else { r.statusCode = 404; r.end(); } }); });

(async () => {
  await new Promise(ok => srv.listen(0, '127.0.0.1', ok));
  const B = `http://127.0.0.1:${srv.address().port}`; let biscoito = '';
  const pede = async (rota, { metodo = 'GET', corpo, origem = B, sem, aut } = {}) => { const r = await fetchDeVerdade(`${B}/api/admin/${rota}`, { method: metodo, redirect: 'manual', headers: { ...(origem ? { origin: origem } : {}), ...(biscoito && !sem ? { cookie: biscoito } : {}), ...(aut ? { authorization: 'Bearer ' + aut } : {}), ...(corpo ? { 'content-type': 'application/json' } : {}) }, body: corpo && JSON.stringify(corpo) }); const t = await r.text(); let j = null; try { j = JSON.parse(t); } catch (e) { /* desvio */ } return { s: r.status, j, h: r.headers }; };
  const post = (rota, corpo, op) => pede(rota, { metodo: 'POST', corpo, ...op });

  // sem as variáveis, a página diz o que falta e nada funciona
  let r = await pede('sessao'); A.deepStrictEqual([r.s, r.j.ligado, r.j.falta], [200, false, Object.keys(VARS)]);
  A.strictEqual((await post('entrar', { email: 'dona@exemplo.com' })).s, 503); A.strictEqual((await post('dossie', {})).s, 401); A.strictEqual((await post('entrega', { e: 'passo', t: 'x' }, { aut: 'x' })).s, 503);
  process.env.ADMIN_JWT_SECRET = 'curto'; A.ok((await pede('sessao')).j.falta.includes('ADMIN_JWT_SECRET'));

  // a entrada: quem não está na lista recebe a mesma resposta, e nenhum e-mail sai
  Object.assign(process.env, VARS); A.deepStrictEqual((await pede('sessao')).j, { ligado: true });
  const fora = await post('entrar', { email: 'intrusa@exemplo.com' }); A.strictEqual(emails.length, 0);
  const dentro = await post('entrar', { email: ' Dona@Exemplo.com ' }); A.deepStrictEqual([dentro.s, dentro.j], [fora.s, fora.j]); A.strictEqual(emails.length, 1); A.deepStrictEqual([].concat(emails[0].to), ['dona@exemplo.com']);
  A.strictEqual((await post('entrar', { email: 'dona@exemplo.com' }, { origem: 'https://outro.exemplo' })).s, 403);
  const link = emails[0].text.match(/http:\S+token=\S+/)[0], rota = link.slice(`${B}/api/admin/`.length); A.ok(link.startsWith(B));
  A.strictEqual((await pede(rota + 'x')).h.get('location'), '/admin?erro=invalido');
  r = await pede(rota); A.strictEqual(r.h.get('location'), '/admin'); const c = r.h.get('set-cookie'); A.ok(/HttpOnly/.test(c) && /SameSite=Lax/.test(c) && /Path=\/api\/admin/.test(c)); biscoito = c.split(';')[0];
  // o link do e-mail não serve de sessão, nem a sessão de link
  A.strictEqual((await pede('sessao', { sem: true })).j.email, undefined); { const b = biscoito; biscoito = 'qp-admin=' + rota.split('token=')[1]; A.strictEqual((await pede('sessao')).j.email, undefined); biscoito = b; }
  A.strictEqual((await pede('entrar?token=' + biscoito.split('=')[1])).h.get('location'), '/admin?erro=invalido');
  r = await pede('sessao'); A.deepStrictEqual([r.j.email, r.j.tarefa], ['dona@exemplo.com', Object.keys(TAREFA)]);

  // o pedido: só de quem entrou, da própria página, com as variáveis da tarefa e um alvo que existe
  const alvo = { tipo: 'municipio', id: '2700300', nome: 'Arapiraca', assunto: 'água' };
  A.strictEqual((await post('dossie', alvo)).s, 503); process.env.DOSSIE_TAREFA_TOKEN = 'x'; process.env.DOSSIE_TAREFA_URL = 'https://outro.exemplo/fire'; A.strictEqual((await post('dossie', alvo)).s, 503);
  Object.assign(process.env, TAREFA); A.strictEqual((await post('dossie', alvo, { sem: true })).s, 401); A.strictEqual((await post('dossie', alvo, { origem: 'https://outro.exemplo' })).s, 403);
  for (const x of [{ tipo: 'constructor' }, { id: '../x' }, { nome: '' }, { assunto: 'x'.repeat(401) }]) A.strictEqual((await post('dossie', { ...alvo, ...x })).s, 400);
  A.strictEqual(disparos.length, 0);
  claude = () => new Response('{}', { status: 429, headers: { 'retry-after': '600' } }); r = await post('dossie', alvo); A.ok(r.s === 502 && /em 10 min/.test(r.j.erro), JSON.stringify(r.j)); A.deepStrictEqual((await pede('dossie')).j.pedidos, []);
  claude = () => new Response(JSON.stringify({ claude_code_session_url: 'https://claude.ai/code/session_x' }), { status: 200 });
  r = await post('dossie', alvo); A.deepStrictEqual([r.s, r.j.estado, r.j.sessao], [200, 'pedido', 'https://claude.ai/code/session_x']); const id = r.j.pedido, d = disparos.at(-1);
  A.deepStrictEqual([d.u, d.aut, d.beta, d.t.pedido, d.t.id, d.t.assunto, d.t.entrega], [TAREFA.DOSSIE_TAREFA_URL, 'Bearer chave-de-mentira', 'experimental-cc-routine-2026-04-01', id, '2700300', 'água', `${B}/api/admin/entrega`]);
  A.ok(!JSON.stringify(r.j).includes(d.t.chave));   // a chave da entrega não volta para o navegador

  // a entrega, pela mesma ferramenta que a tarefa usa. A chave vale para um pedido só, e texto com número errado não passa
  A.strictEqual((await post('entrega', { e: 'passo', t: 'x' }, { aut: biscoito.split('=')[1] })).s, 401);
  A.strictEqual((await post('entrega', { e: 'passo', t: 'Lendo' }, { aut: d.t.chave, origem: '' })).s, 200); A.deepStrictEqual((await pede('dossie?pedido=' + id)).j.passos, ['Lendo']);
  A.strictEqual((await post('entrega', { e: 'fim', texto: 'x' }, { aut: d.t.chave })).s, 400);
  const pasta = fs.mkdtempSync(path.join(os.tmpdir(), 'dossie-')), poe = (f, x) => fs.writeFileSync(path.join(pasta, f), typeof x === 'string' ? x : JSON.stringify(x)), entrega = (...a) => new Promise(ok => execFile(process.execPath, [path.join(__dirname, '../ferramentas/dossie/tarefa.js'), 'entrega', pasta, ...a], (e, s, x) => ok({ cod: e ? e.code : 0, t: s + x })));
  poe('pedido.json', d.t); poe('fatos.json', { tipo: 'municipio', id: '2700300', nome: 'Arapiraca', sub: 'Alagoas.', dia: '2026-12-30', fatos: { F1: { t: 'População: 243.998', f: 'IBGE', d: '2026-12-30', u: 'https://exemplo.com/a' } } });
  const texto = n => `# Em resumo\n\nTem ${n} habitantes [F1].\n\n# Quem governa\n\nSão 243.998 pessoas [F1].\n\n# O que falta saber\n\n- Quem assume.\n`;
  poe('texto.md', texto('250.000')); r = await entrega(); A.ok(r.cod === 1 && /250\.000/.test(r.t), r.t); A.strictEqual((await pede('dossie?pedido=' + id)).j.estado, 'andamento');
  poe('texto.md', texto('243.998')); r = await entrega(); A.ok(r.cod === 0 && /^Entregue/.test(r.t), r.t);
  r = await pede('dossie?pedido=' + id); A.ok(r.j.estado === 'pronto' && r.j.pronto && !r.j.texto); r = await pede(`dossie?pedido=${id}&texto=1`); A.ok(/243\.998 habitantes/.test(r.j.texto) && r.j.fatos.F1.f === 'IBGE'); A.strictEqual((await pede(`dossie?pedido=${id}&texto=1`, { sem: true })).s, 401);

  // apagar corta a entrega; sair e sair da lista cortam o acesso
  A.strictEqual((await pede('dossie?pedido=' + id, { metodo: 'DELETE' })).s, 200); A.strictEqual((await pede('dossie?pedido=' + id)).s, 404); A.strictEqual((await post('entrega', { e: 'passo', t: 'x' }, { aut: d.t.chave })).s, 410);
  A.ok(/Max-Age=0/.test((await pede('sessao', { metodo: 'DELETE' })).h.get('set-cookie')));
  process.env.ADMIN_EMAILS = 'outra@exemplo.com'; A.deepStrictEqual((await pede('sessao')).j, { ligado: true }); A.strictEqual((await pede('dossie')).s, 401); A.strictEqual((await pede(rota)).h.get('location'), '/admin?erro=fora');
  fs.rmSync(pasta, { recursive: true }); srv.close(); srv.closeAllConnections(); console.log('admin: entrada, pedido, entrega e saída conferidos');
})().catch(e => { process.stdout.write(`FALHA: ${e.stack}\n`); process.exit(1); });
