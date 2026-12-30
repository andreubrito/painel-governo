// ── Quem está entrando ──────────────────────────────────────────────
// O que as rotas do login (api/auth) e as da página /admin (api/admin) usam em comum. A entrada é uma só, como no Panorama: um link por
// e-mail para quem está na planilha, e uma sessão de 7 dias. A página /admin é uma camada a mais: pede "admin" na coluna acesso.
//
// Variáveis na Vercel: GOOGLE_SERVICE_ACCOUNT_KEY, ALLOWLIST_SHEET_ID, RESEND_API_KEY e EMAIL_FROM, para entrar;
// DOSSIE_TAREFA_URL e DOSSIE_TAREFA_TOKEN, para acionar a tarefa do Claude que escreve o dossiê.

const { waitUntil } = require("@vercel/functions");
const C = require("./chave");
const G = require("./planilha");
const ENDERECO = new URL(require("../../config/site.json").endereco).host;

const COOKIE = "pg-session";
const HORA = 60 * 60 * 1000;

// o que ainda falta para o login funcionar, pelo nome da variável
function falta() {
  const f = [];
  if (!C.conta()) f.push("GOOGLE_SERVICE_ACCOUNT_KEY");
  return f.concat(["ALLOWLIST_SHEET_ID", "RESEND_API_KEY", "EMAIL_FROM"].filter((v) => !String(process.env[v] || "").trim()));
}

// só o endereço de disparo do Claude recebe a chave da tarefa
const TAREFA = /^https:\/\/api\.anthropic\.com\/v1\/claude_code\/routines\/trig_\w+\/fire$/;
function faltaTarefa() {
  const f = [];
  if (!TAREFA.test(String(process.env.DOSSIE_TAREFA_URL || "").trim())) f.push("DOSSIE_TAREFA_URL");
  if (!process.env.DOSSIE_TAREFA_TOKEN) f.push("DOSSIE_TAREFA_TOKEN");
  return f;
}

function cookie(req) {
  for (const par of String(req.headers.cookie || "").split(";")) {
    const i = par.indexOf("=");
    if (i > 0 && par.slice(0, i).trim() === COOKIE) return par.slice(i + 1).trim();
  }
  return "";
}
// quem está pedindo: { email, acesso }, { fora: true } se saiu da lista, ou null. A planilha é conferida de novo a cada pedido; se o Google
// não responde, vale o que a sessão dizia, para uma falha dele não derrubar quem está dentro
async function quem(req) {
  const { de, dado } = C.le(cookie(req), "sessao");
  if (!de) return null;
  try {
    const x = await G.acha(de);
    return x ? { email: x.email, acesso: x.acesso } : { fora: true };
  } catch (e) {
    console.warn("[login] a planilha não respondeu; vale a sessão:", e.message);
    return { email: de, acesso: dado.acesso === "admin" ? "admin" : "viewer" };
  }
}
const admin = async (req) => { const x = await quem(req); return x && x.acesso === "admin" ? x.email : null; };

const naMaquina = (req) => /^(localhost|127\.0\.0\.1)(:\d+)?$/.test(String(req.headers.host || ""));
function poeCookie(req, res, valor, segundos) {
  const partes = [`${COOKIE}=${valor}`, "Path=/", "HttpOnly", "SameSite=Lax", `Max-Age=${segundos}`];
  if (!naMaquina(req)) partes.push("Secure");
  res.setHeader("Set-Cookie", partes.join("; "));
}

// pedido que muda ou gasta só vale vindo da própria página: o cookie Lax já não segue num POST de outro site, e isto confere de novo
const corpo = (req) => { try { return req.body && typeof req.body === "object" ? req.body : {}; } catch (e) { return {}; } };   // a Vercel já lê o JSON
const mesmaOrigem = (req) => { try { return new URL(req.headers.origin).host === req.headers.host; } catch (e) { return false; } };
// o link do e-mail volta para onde a pessoa está: o site, uma prévia (a Vercel só entrega aqui os nomes deste projeto) ou a máquina de teste
function base(req) {
  const h = String(req.headers.host || "");
  return naMaquina(req) ? `http://${h}` : `https://${/^painel-governo-[a-z0-9-]+\.vercel\.app$/.test(h) ? h : ENDERECO}`;
}
// a página para onde ir depois de entrar: só caminho deste site, e nunca de volta ao login
function destino(x) {
  const t = String(x || "");
  if (t.length > 600 || !/^\/(?![/\\])[^\\\s]*$/.test(t) || /^\/(login|api)\b/.test(t)) return "/";
  try { const u = new URL(t, "http://site"); return u.host === "site" ? u.pathname.replace(/^\/+/, "/") + u.search : "/"; } catch (e) { return "/"; }
}
const ip = (req) => String(req.headers["x-real-ip"] || String(req.headers["x-forwarded-for"] || "").split(",")[0]).trim() || "sem-ip";

// entrada e saída vão para a aba Acessos; as páginas vistas, não. A resposta não espera a planilha, e a falha dela só vai para o registro
function anota(req, email, tipo, pagina) {
  const quando = new Date().toLocaleString("sv-SE", { timeZone: "America/Sao_Paulo" });
  waitUntil(G.registra([quando, email, tipo, pagina, ip(req).slice(0, 80), String(req.headers["user-agent"] || "").slice(0, 300)]).catch((e) => console.warn("[login] o registro não foi à planilha:", e.message)));
}

function responde(res, codigo, dados) {
  res.statusCode = codigo;
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.setHeader("Cache-Control", "no-store");
  res.end(JSON.stringify(dados));
}
function leva(res, para) {
  res.statusCode = 302;
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("Referrer-Policy", "no-referrer");
  res.setHeader("Location", para);
  res.end();
}

module.exports = { HORA, falta, faltaTarefa, quem, admin, poeCookie, corpo, mesmaOrigem, base, destino, ip, anota, responde, leva };
