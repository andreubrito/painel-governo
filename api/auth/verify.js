// ── GET /api/auth/verify?token=... ──────────────────────────────────
// Valida o magic link. Se OK, seta cookie de sessão de 7d e redireciona para /.
// Se inválido/expirado: redireciona para /login?err=...
// Registra evento "login_magic" na aba Acesso da planilha.

const {
  verifyToken,
  signSessionToken,
  SESSION_TTL,
} = require("../_lib/jwt");
const { findActiveEntry } = require("../_lib/allowlist");
const { logAccess, getIp, getUserAgent } = require("../_lib/log");

const COOKIE_NAME = "pg-session";

module.exports = async function handler(req, res) {
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("Referrer-Policy", "no-referrer");

  if (req.method !== "GET") {
    return res.status(405).send("Method not allowed");
  }

  const token = req.query && req.query.token;
  if (!token) {
    return redirectToLogin(res, "missing");
  }

  const result = verifyToken(token, "magic");
  if (!result.ok) {
    const reason =
      result.error === "TokenExpiredError" ? "expired" : "invalid";
    return redirectToLogin(res, reason);
  }

  const email = result.payload.sub;

  // Re-confirma na planilha
  let entry;
  try {
    entry = await findActiveEntry(email);
  } catch (err) {
    console.error("[auth/verify] Erro lendo allow-list:", err.message || err);
    return redirectToLogin(res, "error");
  }

  if (!entry) {
    console.log(`[auth/verify] Acesso revogado para ${email}`);
    return redirectToLogin(res, "revoked");
  }

  // Tudo certo: emite sessão (com role embutida no JWT)
  const sessionToken = signSessionToken(entry.email, entry.acesso);
  setSessionCookie(res, sessionToken);

  console.log(`[auth/verify] Sessão criada para ${entry.email} (acesso=${entry.acesso})`);

  // Log fire-and-forget (não bloqueia o redirect)
  logAccess({
    email: entry.email,
    tipo: "login_magic",
    path: "/api/auth/verify",
    ip: getIp(req),
    userAgent: getUserAgent(req),
  }).catch(() => {});

  res.statusCode = 302;
  res.setHeader("Location", "/");
  return res.end();
};

function setSessionCookie(res, token) {
  const isProd = process.env.VERCEL_ENV === "production";
  const parts = [
    `${COOKIE_NAME}=${token}`,
    "Path=/",
    "HttpOnly",
    "SameSite=Lax",
    `Max-Age=${SESSION_TTL}`,
  ];
  if (isProd) parts.push("Secure");
  res.setHeader("Set-Cookie", parts.join("; "));
}

function redirectToLogin(res, reason) {
  res.statusCode = 302;
  res.setHeader(
    "Location",
    `/login?err=${encodeURIComponent(reason || "invalid")}`
  );
  res.end();
}
