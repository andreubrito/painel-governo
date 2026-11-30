// ── GET /api/auth/me ────────────────────────────────────────────────
// Devolve { authenticated, email, kind, acesso } se a sessão for válida.
// Aceita só o cookie pg-session (link mágico). Sem AUTH_JWT_SECRET, responde { demo: true }.
//
// Re-confere a allow-list a cada chamada (com cache de 5min na lib).
// Isso permite revogar acesso em ≤5min: basta marcar ativo=FALSE na
// planilha que, na próxima checagem do cliente, o servidor responde
// authenticated:false. Mesma latência vale para mudanças na coluna
// "acesso" (admin ↔ viewer): o cliente esconde o link de admin em
// ≤5min mesmo sem relogar. O gate da URL /admin no middleware, porém,
// usa o claim do JWT — requer relogar para refletir a nova role.

const { verifyToken } = require("../_lib/jwt");
const { findActiveEntry } = require("../_lib/allowlist");

module.exports = async function handler(req, res) {
  res.setHeader("Cache-Control", "no-store");

  if (!process.env.AUTH_JWT_SECRET) {
    return res.status(200).json({ authenticated: false, demo: true });
  }
  const cookies = parseCookies(req.headers.cookie || "");

  const sessionToken = cookies["pg-session"];
  if (!sessionToken) {
    return res.status(200).json({ authenticated: false });
  }

  const r = verifyToken(sessionToken, "session");
  if (!r.ok) {
    return res.status(200).json({ authenticated: false });
  }

  const email = r.payload.sub;
  const jwtAcesso = r.payload.acesso === "admin" ? "admin" : "viewer";

  // Re-confere allow-list (com cache de 5min na lib)
  try {
    const entry = await findActiveEntry(email);
    if (!entry) {
      // Foi revogado: responde como não autenticado para o cliente
      // poder reagir (logout + redirect)
      return res.status(200).json({
        authenticated: false,
        reason: "revoked",
      });
    }
    return res.status(200).json({
      authenticated: true,
      email,
      kind: "session",
      acesso: entry.acesso,
    });
  } catch (err) {
    // Erro lendo allow-list: NÃO derruba o usuário válido —
    // confia no JWT como fallback temporário (inclusive na role)
    console.warn(
      "[auth/me] Allow-list indisponível, confiando no JWT:",
      err.message || err
    );
    return res.status(200).json({
      authenticated: true,
      email,
      kind: "session",
      acesso: jwtAcesso,
    });
  }
};

function parseCookies(cookieHeader) {
  const out = {};
  if (!cookieHeader) return out;
  for (const pair of cookieHeader.split(";")) {
    const idx = pair.indexOf("=");
    if (idx === -1) continue;
    const k = pair.slice(0, idx).trim();
    const v = pair.slice(idx + 1).trim();
    try {
      out[k] = decodeURIComponent(v);
    } catch {
      out[k] = v;
    }
  }
  return out;
}
