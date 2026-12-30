// ── Acesso à página /admin ──────────────────────────────────────────
// Só /api/admin/* é fechado; o resto do site segue aberto e não passa por aqui (middleware.js é do login geral, que é outro).
// Entra quem está em ADMIN_EMAILS (e-mails separados por vírgula), por um link que chega no e-mail e vale 15 minutos. A sessão dura
// 7 dias num cookie que o JavaScript não lê, e a lista é conferida de novo a cada pedido: tirar um e-mail dela corta o acesso na hora
// da publicação seguinte. Sem planilha e sem banco.
//
// Variáveis na Vercel: ADMIN_JWT_SECRET (32 caracteres ou mais), ADMIN_EMAILS, RESEND_API_KEY e EMAIL_FROM, para entrar;
// DOSSIE_TAREFA_URL e DOSSIE_TAREFA_TOKEN, para acionar a tarefa do Claude que escreve o dossiê.

const jwt = require("jsonwebtoken");
const ENDERECO = new URL(require("../../config/site.json").endereco).host;

const COOKIE = "qp-admin";
const SESSAO_S = 7 * 24 * 60 * 60;
const PRAZO = { "admin-link": 15 * 60, admin: SESSAO_S, entrega: 3 * 60 * 60 };   // entrega: a chave que a tarefa do Claude recebe para um pedido só
const HORA = 60 * 60 * 1000;

const normaliza = (e) => String(e || "").trim().toLowerCase();
const lista = () => String(process.env.ADMIN_EMAILS || "").split(/[\s,;]+/).map(normaliza).filter((e) => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(e));
const autorizado = (e) => lista().includes(normaliza(e));

// o que ainda falta para a página funcionar, pelo nome da variável
function falta() {
  const f = [];
  if (String(process.env.ADMIN_JWT_SECRET || "").length < 32) f.push("ADMIN_JWT_SECRET");
  if (!lista().length) f.push("ADMIN_EMAILS");
  if (!process.env.RESEND_API_KEY) f.push("RESEND_API_KEY");
  if (!process.env.EMAIL_FROM) f.push("EMAIL_FROM");
  return f;
}

// só o endereço de disparo do Claude recebe a chave da tarefa
const TAREFA = /^https:\/\/api\.anthropic\.com\/v1\/claude_code\/routines\/trig_\w+\/fire$/;
function faltaTarefa() {
  const f = [];
  if (!TAREFA.test(String(process.env.DOSSIE_TAREFA_URL || "").trim())) f.push("DOSSIE_TAREFA_URL");
  if (!process.env.DOSSIE_TAREFA_TOKEN) f.push("DOSSIE_TAREFA_TOKEN");
  return f;
}

const assina = (de, tipo) => jwt.sign({ sub: normaliza(de), kind: tipo }, process.env.ADMIN_JWT_SECRET, { algorithm: "HS256", expiresIn: PRAZO[tipo] });
function le(token, tipo) {
  try {
    const p = jwt.verify(String(token || ""), process.env.ADMIN_JWT_SECRET, { algorithms: ["HS256"] });
    return p.kind === tipo ? { de: p.sub } : { erro: "invalido" };
  } catch (e) {
    return { erro: e.name === "TokenExpiredError" ? "expirado" : "invalido" };
  }
}

function cookie(req, nome) {
  for (const par of String(req.headers.cookie || "").split(";")) {
    const i = par.indexOf("=");
    if (i > 0 && par.slice(0, i).trim() === nome) return par.slice(i + 1).trim();
  }
  return "";
}
// quem está pedindo, ou null: cookie válido e e-mail ainda na lista
function quem(req) {
  if (falta().includes("ADMIN_JWT_SECRET")) return null;
  const { de } = le(cookie(req, COOKIE), "admin");
  return de && autorizado(de) ? de : null;
}
const naMaquina = (req) => /^(localhost|127\.0\.0\.1)(:\d+)?$/.test(String(req.headers.host || ""));
function poeCookie(req, res, valor, segundos) {
  const partes = [`${COOKIE}=${valor}`, "Path=/api/admin", "HttpOnly", "SameSite=Lax", `Max-Age=${segundos}`];
  if (!naMaquina(req)) partes.push("Secure");
  res.setHeader("Set-Cookie", partes.join("; "));
}

// pedido que muda ou gasta só vale vindo da própria página: o cookie Lax já não segue num POST de outro site, e isto confere de novo
const corpo = (req) => { try { return req.body && typeof req.body === "object" ? req.body : {}; } catch (e) { return {}; } };   // a Vercel já lê o JSON
const mesmaOrigem = (req) => { try { return new URL(req.headers.origin).host === req.headers.host; } catch (e) { return false; } };
// o link do e-mail volta para onde a pessoa está: o site, uma prévia (a Vercel só entrega aqui os nomes deste projeto) ou a máquina de teste
function base(req) {
  const h = String(req.headers.host || "");
  return naMaquina(req) ? `http://${h}` : `https://${/^[a-z0-9-]+\.vercel\.app$/.test(h) ? h : ENDERECO}`;
}
const ip = (req) => String(req.headers["x-real-ip"] || String(req.headers["x-forwarded-for"] || "").split(",")[0]).trim() || "sem-ip";

function responde(res, codigo, dados) {
  res.statusCode = codigo;
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.setHeader("Cache-Control", "no-store");
  res.end(JSON.stringify(dados));
}

module.exports = { SESSAO_S, HORA, normaliza, autorizado, falta, faltaTarefa, assina, le, quem, poeCookie, corpo, mesmaOrigem, base, ip, responde };
