// ── /api/auth/logout ────────────────────────────────────────────────
// Limpa o cookie de sessão (pg-session). Registra "logout" na planilha
// se conseguir extrair o email do cookie antes de limpar.

const { verifyToken } = require("../_lib/jwt");
const { logAccess, getIp, getUserAgent } = require("../_lib/log");

module.exports = function handler(req, res) {
  res.setHeader("Cache-Control", "no-store");

  // Tenta extrair email do cookie antes de limpar (para o log)
  const cookies = parseCookies(req.headers.cookie || "");
  let email = null;
  const sessionToken = cookies["pg-session"];
  if (sessionToken) {
    const r = verifyToken(sessionToken, "session");
    if (r.ok) email = r.payload.sub;
  }

  const isProd = process.env.VERCEL_ENV === "production";
  const expireCookie = (name) => {
    const parts = [`${name}=`, "Path=/", "HttpOnly", "SameSite=Lax", "Max-Age=0"];
    if (isProd) parts.push("Secure");
    return parts.join("; ");
  };

  // Limpa o cookie de sessão
  res.setHeader("Set-Cookie", [expireCookie("pg-session")]);

  if (email) {
    logAccess({
      email,
      tipo: "logout",
      path: "/api/auth/logout",
      ip: getIp(req),
      userAgent: getUserAgent(req),
    }).catch(() => {});
  }

  if (req.method === "GET") {
    res.statusCode = 302;
    res.setHeader("Location", "/login");
    return res.end();
  }
  return res.status(200).json({ ok: true });
};

function parseCookies(cookieHeader) {
  const out = {};
  if (!cookieHeader) return out;
  for (const pair of cookieHeader.split(";")) {
    const idx = pair.indexOf("=");
    if (idx === -1) continue;
    out[pair.slice(0, idx).trim()] = pair.slice(idx + 1).trim();
  }
  return out;
}
