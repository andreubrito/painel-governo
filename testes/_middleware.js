/* middleware.js no Node. A Vercel junta o config/site.json ao programa na montagem, e o Node não aceita essa linha: aqui o conteúdo entra no
   lugar dela, e o teste escolhe se o site está aberto ou fechado. */
'use strict';
const fs = require('fs'), os = require('os'), path = require('path'), { pathToFileURL } = require('url');
const LINHA = 'import CONFIG from "./config/site.json";';
module.exports = async function carrega(login = {}) {
  const raiz = path.join(__dirname, '..'), fonte = fs.readFileSync(path.join(raiz, 'middleware.js'), 'utf8'), cfg = JSON.parse(fs.readFileSync(path.join(raiz, 'config/site.json'), 'utf8'));
  if (fonte.split(LINHA).length !== 2) throw new Error('middleware.js não lê mais config/site.json na linha esperada');
  const pasta = fs.mkdtempSync(path.join(os.tmpdir(), 'mw-')), arq = path.join(pasta, 'middleware.mjs');
  fs.writeFileSync(arq, fonte.replace(LINHA, `const CONFIG = ${JSON.stringify({ ...cfg, login: { ...cfg.login, ...login } })};`));
  try {
    const m = await import(pathToFileURL(arq)), vale = m.config.matcher.map(x => new RegExp(`^${x}$`));
    // como na Vercel: só passa pelo middleware o endereço que o matcher pega
    return async pedido => vale.some(r => r.test(new URL(pedido.url).pathname)) ? m.default(pedido) : undefined;
  } finally { fs.rmSync(pasta, { recursive: true }); }
};
