// ── A chave do login ────────────────────────────────────────────────
// Uma variável só, GOOGLE_SERVICE_ACCOUNT_KEY, com o arquivo JSON que o Google entrega ao criar a chave da conta de serviço. Ela serve a
// duas coisas: ler a planilha de quem tem acesso (planilha.js) e assinar o que o login emite. O segredo da assinatura sai dela por conta
// (HMAC-SHA256), e middleware.js faz a mesma conta: testes/login.js confere que dá igual. Assim não há um segundo segredo para criar.
// Trocar a chave no Google, ou somar 1 a login.sessao em config/site.json, faz todo mundo entrar de novo e pede outra chave de leitura.

const jwt = require("jsonwebtoken");
const { createHmac } = require("crypto");
const { login: LOGIN } = require("../../config/site.json");

const DIA = 24 * 60 * 60;
// link e sessão: 7 dias, como no Panorama. entrega: o que a tarefa do Claude recebe para um pedido de dossiê só. leitura: sem prazo
const PRAZO = { link: 7 * DIA, sessao: 7 * DIA, entrega: 3 * 60 * 60 };

// lê o que importa por busca, e não como JSON: colada numa variável, a chave pode chegar com quebras de linha de verdade no lugar de \n
function conta() {
  const t = String(process.env.GOOGLE_SERVICE_ACCOUNT_KEY || "");
  const email = (t.match(/"client_email"\s*:\s*"([^"\s]+@[^"\s]+)"/) || [])[1], corpo = (t.match(/-----BEGIN PRIVATE KEY-----([\s\S]+?)-----END PRIVATE KEY-----/) || [])[1];
  if (!email || !corpo) return null;
  const b64 = corpo.replace(/\\[nr]|\s/g, "");
  return b64.length < 1000 ? null : { email, b64, pem: `-----BEGIN PRIVATE KEY-----\n${b64.match(/.{1,64}/g).join("\n")}\n-----END PRIVATE KEY-----\n` };
}

function segredo() {
  const c = conta();
  return c && createHmac("sha256", c.b64).update(`quadro-politico-sessao-${LOGIN.sessao}`).digest();
}

const assina = (de, tipo, mais) => jwt.sign({ sub: de, kind: tipo, ...mais }, segredo(), { algorithm: "HS256", ...(PRAZO[tipo] ? { expiresIn: PRAZO[tipo] } : {}) });
function le(token, tipo) {
  const s = segredo();
  if (!s) return { erro: "invalido" };
  try {
    const p = jwt.verify(String(token || ""), s, { algorithms: ["HS256"] });
    return p.kind === tipo ? { de: p.sub, dado: p } : { erro: "invalido" };
  } catch (e) {
    return { erro: e.name === "TokenExpiredError" ? "vencido" : "invalido" };
  }
}
// a chave com que as tarefas do Claude leem o site fechado: só leitura, nunca a página admin. Somar 1 a login.leitura derruba a anterior
const leitura = () => assina("tarefas", "leitura", { v: LOGIN.leitura });
const valeLeitura = (token) => { const { dado } = le(token, "leitura"); return !!dado && dado.v === LOGIN.leitura; };

module.exports = { conta, segredo, assina, le, leitura, valeLeitura, SESSAO_S: PRAZO.sessao };
