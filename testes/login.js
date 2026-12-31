/* Confere o login por dentro, sem rede: node testes/login.js. A entrada por e-mail (api/auth), o que o site fechado deixa passar (middleware.js) e a
   página admin (api/admin). O Google, o Resend e o Claude são de mentira; o resto é o código que vai ao ar, até a ferramenta com que a tarefa do
   Claude entrega o texto (ferramentas/dossie/tarefa.js). */
'use strict';
const A = require('assert'), http = require('http'), fs = require('fs'), os = require('os'), path = require('path'), crypto = require('crypto'), { execFile } = require('child_process'), jwt = require('jsonwebtoken');
const carrega = require('./_middleware.js'), CFG = require('../config/site.json'), planilha = require('../api/_lib/planilha.js'), chave = require('../api/_lib/chave.js');
const ROTAS = Object.fromEntries(['auth/request', 'auth/verify', 'auth/me', 'auth/logout', 'admin/sessao', 'admin/dossie', 'admin/entrega'].map(r => [r, require(`../api/${r}.js`)]));
const par = crypto.generateKeyPairSync('rsa', { modulusLength: 2048, publicKeyEncoding: { type: 'spki', format: 'pem' }, privateKeyEncoding: { type: 'pkcs8', format: 'pem' } });
const CONTA = JSON.stringify({ type: 'service_account', client_email: 'leitora@projeto.exemplo.com', private_key: par.privateKey }, null, 2);
const VARS = { GOOGLE_SERVICE_ACCOUNT_KEY: CONTA, ALLOWLIST_SHEET_ID: 'planilha-de-mentira', RESEND_API_KEY: 're_de_mentira', EMAIL_FROM: 'Site <x@exemplo.com>' };
const TAREFA = { DOSSIE_TAREFA_URL: 'https://api.anthropic.com/v1/claude_code/routines/trig_de_mentira/fire', DOSSIE_TAREFA_TOKEN: 'chave-de-mentira' };
[...Object.keys(VARS), ...Object.keys(TAREFA), 'VERCEL_ENV'].forEach(k => { delete process.env[k]; });
console.log = (f => (...a) => { if (!/^\[dossie\]/.test(a[0])) f(...a); })(console.log); console.error = console.warn = () => 0;   // o registro das funções não interessa aqui

// o que sairia para a internet para aqui
const emails = [], disparos = []; let claude = () => new Response(JSON.stringify({ claude_code_session_url: 'https://claude.ai/code/session_x' }), { status: 200 });
// a planilha: a caixa de seleção chega como verdadeiro ou falso, e a coluna pode mudar de lugar
const lista = [['Email', 'nome', 'acesso', 'origem', 'ativo'], ['Dona@Exemplo.com ', 'Dona Maria', 'admin', '', true], ['leitora@exemplo.com', '', 'viewer', '', 'TRUE'], ['saiu@exemplo.com', '', 'admin', '', false]], registros = []; let google = true, leituras = 0;
function planilhas(u, op) {
  if (!google) return new Response('{"error":"fora do ar"}', { status: 503 });
  const x = new URL(u), j = (d, s = 200) => new Response(JSON.stringify(d), { status: s, headers: { 'content-type': 'application/json' } });
  if (x.hostname === 'oauth2.googleapis.com') { const p = jwt.verify(new URLSearchParams(op.body).get('assertion'), par.publicKey, { algorithms: ['RS256'], audience: 'https://oauth2.googleapis.com/token', issuer: 'leitora@projeto.exemplo.com' }); A.strictEqual(p.scope, 'https://www.googleapis.com/auth/spreadsheets'); return j({ access_token: 'ficha', expires_in: 3599 }); }
  A.strictEqual(new Headers(op.headers).get('authorization'), 'Bearer ficha'); A.ok(x.pathname.startsWith('/v4/spreadsheets/planilha-de-mentira/values/'));
  if (op.method === 'POST') { A.ok(/Acessos!A%3AF:append$/.test(x.pathname) && x.searchParams.get('valueInputOption') === 'RAW'); registros.push(...JSON.parse(op.body).values); return j({}); }
  leituras++; return j({ values: lista });
}
const fetchDeVerdade = globalThis.fetch;
globalThis.fetch = async (u, op) => {
  const h = new URL(u.url || u).hostname, op2 = op || u;
  if (h === '127.0.0.1') return fetchDeVerdade(u, op);
  if (/^(oauth2|sheets)\.googleapis\.com$/.test(h)) return planilhas(String(u), op);
  if (h === 'api.resend.com') { emails.push(JSON.parse(op2.body)); return new Response('{"id":"1"}', { status: 200, headers: { 'content-type': 'application/json' } }); }
  if (h === 'api.anthropic.com') { const c = new Headers(op.headers); disparos.push({ u: String(u), aut: c.get('authorization'), beta: c.get('anthropic-beta'), t: JSON.parse(JSON.parse(op.body).text) }); return claude(); }
  throw new Error('pedido para fora: ' + h);
};
// como na Vercel: primeiro o middleware, depois a função, que recebe o JSON já lido, ou a página
let borda = async () => undefined;
const srv = http.createServer((q, r) => { let c = ''; q.on('data', x => { c += x; }); q.on('end', async () => {
  const d = await borda(new Request(`http://${q.headers.host}${q.url}`, { method: q.method, headers: q.headers })); if (d) { r.writeHead(d.status, Object.fromEntries(d.headers)); r.end(await d.text()); return; }
  try { q.body = c ? JSON.parse(c) : undefined; } catch (e) { q.body = undefined; } const f = ROTAS[(q.url.match(/^\/api\/(\w+\/\w+)/) || [])[1]]; if (f) f(q, r); else r.end('página');
}); });

(async () => {
  await new Promise(ok => srv.listen(0, '127.0.0.1', ok));
  const B = `http://127.0.0.1:${srv.address().port}`; let biscoito = '';
  const vai = async (rota, { metodo = 'GET', corpo, origem = B, sem, aut, entrega, html } = {}) => { const r = await fetchDeVerdade(B + rota, { method: metodo, redirect: 'manual', headers: { ...(origem ? { origin: origem } : {}), ...(biscoito && !sem ? { cookie: 'outro=1; ' + biscoito } : {}), ...(aut ? { authorization: 'Bearer ' + aut } : {}), ...(entrega ? { 'x-qp-entrega': entrega } : {}), ...(html ? { accept: 'text/html,*/*' } : {}), ...(corpo ? { 'content-type': 'application/json' } : {}) }, body: corpo && JSON.stringify(corpo) }); const t = await r.text(); let j = null; try { j = JSON.parse(t); } catch (e) { /* página ou desvio */ } return { s: r.status, j, h: r.headers, para: (r.headers.get('location') || '').replace(B, '') }; };
  const pede = (rota, op) => vai('/api/admin/' + rota, op), auth = (rota, op) => vai('/api/auth/' + rota, op);
  const post = (rota, corpo, op) => pede(rota, { metodo: 'POST', corpo, ...op });

  const pedeLink = (email, op) => auth('request', { metodo: 'POST', corpo: { email, ...(op || {}).mais }, ...op }), tokenDe = m => m.text.match(/http:\S+\?token=(\S+)/)[1], segundos = n => new Promise(ok => setTimeout(ok, n * 1000));

  // sem as variáveis, a página diz o que falta e nada funciona
  let r = await pede('sessao'); A.deepStrictEqual([r.s, r.j.ligado, r.j.falta], [200, false, Object.keys(VARS)]); A.deepStrictEqual((await auth('me')).j, { ligado: false });
  A.strictEqual((await pedeLink('dona@exemplo.com')).s, 503); A.strictEqual((await post('dossie', {})).s, 401); A.strictEqual((await post('entrega', { e: 'passo', t: 'x' }, { entrega: 'x' })).s, 503); A.strictEqual((await auth('verify?token=x')).para, '/login?err=invalido');
  process.env.GOOGLE_SERVICE_ACCOUNT_KEY = CONTA.slice(0, 400); A.ok((await pede('sessao')).j.falta.includes('GOOGLE_SERVICE_ACCOUNT_KEY'));   // chave colada pela metade

  // o segredo da sessão é o mesmo com a chave colada de qualquer jeito, e muda com login.sessao
  Object.assign(process.env, VARS); const segredo = chave.segredo().toString('hex'); process.env.GOOGLE_SERVICE_ACCOUNT_KEY = CONTA.replace(/\\n/g, '\n'); A.strictEqual(chave.segredo().toString('hex'), segredo);
  process.env.GOOGLE_SERVICE_ACCOUNT_KEY = CONTA.replace(/\\n/g, '\r\n'); A.strictEqual(chave.segredo().toString('hex'), segredo); Object.assign(process.env, VARS);

  // a entrada: quem não está na lista, ou está sem o "ativo", recebe a mesma resposta, e nenhum e-mail sai
  A.deepStrictEqual((await pede('sessao')).j, { ligado: true }); A.deepStrictEqual((await auth('me')).j, { ligado: true });
  const [fora, saiu, dentro] = await Promise.all([pedeLink('intrusa@exemplo.com'), pedeLink('saiu@exemplo.com'), pedeLink(' Dona@Exemplo.com\u200b', { mais: { next: '/municipio?id=2700300' } })]);
  A.deepStrictEqual([dentro.s, dentro.j], [200, fora.j]); A.deepStrictEqual(saiu.j, fora.j); A.strictEqual(emails.length, 1); A.deepStrictEqual([].concat(emails[0].to), ['dona@exemplo.com']); A.ok(/Olá, Dona/.test(emails[0].text) && emails[0].subject.includes(CFG.nome) && emails[0].from === VARS.EMAIL_FROM);
  A.strictEqual((await pedeLink('dona@exemplo.com', { origem: 'https://outro.exemplo' })).s, 403); A.strictEqual((await pedeLink('sem arroba')).s, 400); A.strictEqual((await auth('request')).s, 405);
  const token = tokenDe(emails[0]); A.ok(emails[0].text.includes(`${B}/api/auth/verify?token=`)); A.strictEqual((await auth('verify?token=' + token + 'x')).para, '/login?err=invalido');
  r = await auth('verify?token=' + token); A.strictEqual(r.para, '/municipio?id=2700300'); const c = r.h.get('set-cookie'); A.ok(/^pg-session=/.test(c) && /HttpOnly/.test(c) && /SameSite=Lax/.test(c) && /Path=\/;/.test(c) && /Max-Age=604800/.test(c)); biscoito = c.split(';')[0];
  A.deepStrictEqual((await auth('me')).j, { ligado: true, email: 'dona@exemplo.com', acesso: 'admin' });
  await segundos(.1); A.strictEqual(registros.length, 1); A.ok(/^\d{4}-\d\d-\d\d \d\d:/.test(registros[0][0])); A.deepStrictEqual(registros[0].slice(1, 4), ['dona@exemplo.com', 'entrada', '/municipio']);
  // o link não serve de sessão, nem a sessão de link; vencido é vencido; e o site não leva ninguém para outro endereço
  const sessao = biscoito.split('=')[1], comBiscoito = async (t, f) => { const b = biscoito; biscoito = 'pg-session=' + t; const x = await f(); biscoito = b; return x; };
  A.strictEqual((await comBiscoito(token, () => auth('me'))).j.email, undefined); A.strictEqual((await auth('verify?token=' + sessao)).para, '/login?err=invalido');
  A.strictEqual((await auth('verify?token=' + jwt.sign({ sub: 'dona@exemplo.com', kind: 'link', exp: 1 }, chave.segredo()))).para, '/login?err=vencido'); A.strictEqual((await auth('verify?token=' + jwt.sign({ sub: 'dona@exemplo.com', kind: 'link' }, 'outro segredo'))).para, '/login?err=invalido');
  for (const n of ['//mau.exemplo', '/\\mau.exemplo', 'https://mau.exemplo', '/login?next=/x', '/api/auth/logout', '/a b', '/%0d%0aX: y\n', undefined]) A.strictEqual((await auth('verify?token=' + chave.assina('dona@exemplo.com', 'link', { n: require('../api/_lib/acesso.js').destino(n) }))).para, '/', String(n));

  // o site fechado: a página leva ao login e o dado responde 401; com sessão, tudo abre. A conta do segredo no middleware dá no mesmo
  const SITE = ['/', '/municipio?id=2700300', '/sobre', '/ferramentas/Simulador_de_Coalizoes_2027', '/loginx', '/estilos'], DADO = ['/recortes/meta.json', '/recortes/municipio/2700300.json', '/recortes/prefeitos_base.jsonx', '/recortes/x/prefeitos_base.json'], LIVRE = ['/login', '/login?err=entre', '/estilo/painel.css', '/js/painel.js', '/vendor/letra.woff2', '/favicon.svg', '/favicon.ico', '/icone-180.png', '/robots.txt', '/api/auth/me', '/api/admin/sessao', '/recortes/prefeitos_base.json', '/recortes/prefeitos_cobertura.json', '/recortes/prefeitos_saidas.json'];
  const abertas = async (rs, op) => { const x = []; for (const u of rs) x.push((await vai(u, op)).s); return x; }, todas = (rs, s) => rs.map(() => s);
  borda = await carrega({ fechado: true });
  for (const u of SITE.slice(1)) { r = await vai(u, { sem: true, html: true }); A.deepStrictEqual([r.s, r.para], [302, `/login?err=entre&next=${encodeURIComponent(u)}`]); } A.strictEqual((await vai('/', { sem: true, html: true })).para, '/login');
  A.deepStrictEqual(await abertas(DADO, { sem: true }), todas(DADO, 401)); A.deepStrictEqual(await abertas(LIVRE, { sem: true, html: true }), todas(LIVRE, 200)); A.deepStrictEqual(await abertas([...SITE, ...DADO, '/admin'], { html: true }), todas([...SITE, ...DADO, 1], 200));
  for (const t of [token, sessao.slice(0, -4) + 'AAAA', jwt.sign({ sub: 'x', kind: 'sessao', exp: 1 }, chave.segredo()), sessao.split('.').slice(0, 2).join('.') + '.', 'x.y.z', '']) A.strictEqual((await comBiscoito(t, () => vai(DADO[0]))).s, 401);
  // a chave de leitura das tarefas: abre página e dado, só para ler, e nunca a página admin; a sessão não serve de chave, nem a chave de sessão
  const leitura = (await pede('sessao?leitura=1')).j.leitura; A.deepStrictEqual(await abertas([...SITE, ...DADO], { sem: true, aut: leitura, html: true }), todas([...SITE, ...DADO], 200));
  A.strictEqual((await vai('/admin', { sem: true, aut: leitura, html: true })).s, 302); A.strictEqual((await vai(DADO[0], { sem: true, aut: leitura, metodo: 'POST' })).s, 401); A.strictEqual((await vai(DADO[0], { sem: true, aut: sessao })).s, 401); A.strictEqual((await comBiscoito(leitura, () => vai(DADO[0]))).s, 401); A.strictEqual((await pede('sessao', { sem: true, aut: leitura })).j.email, undefined);
  // a chave se confere também com o site aberto, e a sessão não passa por ela
  for (const [aut, v] of [[leitura, true], [sessao, false], ['x', false]]) A.deepStrictEqual((await auth('me', { sem: true, aut })).j, { ligado: true, leitura: v });
  // trocar login.leitura derruba a chave, e trocar login.sessao derruba todo mundo
  borda = await carrega({ fechado: true, leitura: CFG.login.leitura + 1 }); A.strictEqual((await vai(DADO[0], { sem: true, aut: leitura })).s, 401); A.strictEqual((await vai(DADO[0])).s, 200);
  borda = await carrega({ fechado: true, sessao: CFG.login.sessao + 1 }); A.strictEqual((await vai(DADO[0])).s, 401);
  // sem a chave do Google, o site fechado não abre para ninguém; a prévia de teste, que a Vercel protege, segue
  delete process.env.GOOGLE_SERVICE_ACCOUNT_KEY; borda = await carrega({ fechado: true }); A.deepStrictEqual(await abertas(['/', DADO[0], '/admin'], { html: true }), [503, 503, 503]); process.env.VERCEL_ENV = 'preview'; A.deepStrictEqual(await abertas(['/', DADO[0], '/admin'], { html: true }), [200, 200, 200]); delete process.env.VERCEL_ENV;
  // o site aberto: tudo abre, e só a página admin pede entrada; sem a chave, ela mesma diz o que falta
  borda = await carrega({ fechado: false }); A.deepStrictEqual(await abertas(['/', DADO[0], '/admin'], { sem: true, html: true }), [200, 200, 200]); Object.assign(process.env, VARS);
  A.deepStrictEqual(await abertas([...SITE, ...DADO], { sem: true, html: true }), todas([...SITE, ...DADO], 200)); A.strictEqual((await vai('/admin?x=1', { sem: true, html: true })).para, '/login?err=entre&next=%2Fadmin%3Fx%3D1'); A.strictEqual((await vai('/admin', { html: true })).s, 200);

  // a camada a mais: quem é "viewer" entra no site e não na página admin, nem nas funções dela
  await pedeLink('leitora@exemplo.com', { mais: { next: '/admin' } }); const dela = (await auth('verify?token=' + tokenDe(emails.at(-1)))).h.get('set-cookie').split(';')[0].split('=')[1];
  await comBiscoito(dela, async () => {
    A.deepStrictEqual((await auth('me')).j, { ligado: true, email: 'leitora@exemplo.com', acesso: 'viewer' }); for (const fechado of [true, false]) { borda = await carrega({ fechado }); A.strictEqual((await vai('/recortes/meta.json')).s, 200); for (const u of ['/admin', '/admin.html', '/Admin', '/admin/']) { r = await vai(u, { html: true }); A.deepStrictEqual([u, r.s, r.para], [u, 302, '/']); } }
    A.deepStrictEqual((await pede('sessao')).j, { ligado: true, outro: 'leitora@exemplo.com' }); A.strictEqual((await pede('sessao?leitura=1')).j.leitura, undefined); A.strictEqual((await pede('dossie')).s, 401); A.strictEqual((await post('dossie', { tipo: 'municipio', id: '2700300', nome: 'Arapiraca' })).s, 401);
  });
  r = await pede('sessao'); A.deepStrictEqual([r.j.email, r.j.tarefa, r.j.planilha], ['dona@exemplo.com', Object.keys(TAREFA), 'https://docs.google.com/spreadsheets/d/planilha-de-mentira/edit']);
  // a planilha é lida uma vez a cada cinco minutos, e a falha do Google não derruba quem está dentro nem deixa ninguém entrar
  A.strictEqual(leituras, 1); google = false; planilha.esquece(); A.strictEqual((await auth('me')).j.acesso, 'admin'); A.strictEqual((await comBiscoito(dela, () => pede('dossie'))).s, 401); A.strictEqual((await pedeLink('dona@exemplo.com')).s, 502); A.strictEqual((await auth('verify?token=' + token)).para, '/login?err=lista'); google = true;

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
  A.strictEqual((await post('entrega', { e: 'passo', t: 'x' }, { entrega: sessao })).s, 401);
  A.strictEqual((await post('entrega', { e: 'passo', t: 'Lendo' }, { entrega: d.t.chave, origem: '' })).s, 200); A.deepStrictEqual((await pede('dossie?pedido=' + id)).j.passos, ['Lendo']);
  A.strictEqual((await post('entrega', { e: 'fim', texto: 'x' }, { entrega: d.t.chave })).s, 400);
  const pasta = fs.mkdtempSync(path.join(os.tmpdir(), 'dossie-')), poe = (f, x) => fs.writeFileSync(path.join(pasta, f), typeof x === 'string' ? x : JSON.stringify(x)), entrega = (...a) => new Promise(ok => execFile(process.execPath, [path.join(__dirname, '../ferramentas/dossie/tarefa.js'), 'entrega', pasta, ...a], (e, s, x) => ok({ cod: e ? e.code : 0, t: s + x })));
  poe('pedido.json', d.t); poe('fatos.json', { tipo: 'municipio', id: '2700300', nome: 'Arapiraca', sub: 'Alagoas.', dia: '2026-12-30', fatos: { F1: { t: 'População: 243.998', f: 'IBGE', d: '2026-12-30', u: 'https://exemplo.com/a' } } });
  const texto = n => `# Em resumo\n\nTem ${n} habitantes [F1].\n\n# Quem governa\n\nSão 243.998 pessoas [F1].\n\n# O que falta saber\n\n- Quem assume.\n`;
  poe('texto.md', texto('250.000')); r = await entrega(); A.ok(r.cod === 1 && /250\.000/.test(r.t), r.t); A.strictEqual((await pede('dossie?pedido=' + id)).j.estado, 'andamento');
  poe('texto.md', texto('243.998')); r = await entrega(); A.ok(r.cod === 0 && /^Entregue/.test(r.t), r.t);
  r = await pede('dossie?pedido=' + id); A.ok(r.j.estado === 'pronto' && r.j.pronto && !r.j.texto); r = await pede(`dossie?pedido=${id}&texto=1`); A.ok(/243\.998 habitantes/.test(r.j.texto) && r.j.fatos.F1.f === 'IBGE'); A.strictEqual((await pede(`dossie?pedido=${id}&texto=1`, { sem: true })).s, 401);

  // apagar corta a entrega; sair da lista corta o acesso, e a página sabe que a pessoa saiu; e sair encerra a sessão
  A.strictEqual((await pede('dossie?pedido=' + id, { metodo: 'DELETE' })).s, 200); A.strictEqual((await pede('dossie?pedido=' + id)).s, 404); A.strictEqual((await post('entrega', { e: 'passo', t: 'x' }, { entrega: d.t.chave })).s, 410);
  lista[1][2] = 'viewer'; planilha.esquece(); A.strictEqual((await pede('dossie')).s, 401); A.strictEqual((await auth('me')).j.acesso, 'viewer');
  lista[1][4] = false; planilha.esquece(); A.deepStrictEqual((await auth('me')).j, { ligado: true, fora: true }); A.deepStrictEqual((await pede('sessao')).j, { ligado: true }); A.strictEqual((await auth('verify?token=' + token)).para, '/login?err=fora');
  lista[1][4] = true; planilha.esquece(); A.strictEqual((await auth('logout')).s, 405); A.strictEqual((await auth('logout', { metodo: 'POST', origem: 'https://outro.exemplo' })).s, 403); r = await auth('logout', { metodo: 'POST' }); A.ok(r.s === 200 && /^pg-session=;.*Max-Age=0/.test(r.h.get('set-cookie')));
  await segundos(.1); A.deepStrictEqual(registros.map(x => x[2]), ['entrada', ...registros.slice(1, -1).map(() => 'entrada'), 'saida']);
  // o sexto pedido de link do mesmo e-mail em uma hora não sai
  let ultimo; for (let i = 0; i < 6; i++) ultimo = await pedeLink('intrusa2@exemplo.com', { mais: {} }); A.strictEqual(ultimo.s, 429);
  fs.rmSync(pasta, { recursive: true }); srv.close(); srv.closeAllConnections(); console.log('login: entrada, site aberto e fechado, camada admin, dossiê e saída conferidos');
})().catch(e => { process.stdout.write(`FALHA: ${e.stack}\n`); process.exit(1); });
