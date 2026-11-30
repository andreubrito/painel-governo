// ── Painel de Governo — Helpers de JWT ──────────────────────────────
// Assina e verifica tokens de magic link (uso único, 7d) e de sessão (cookie, 7d).
// Algoritmo: HS256 (HMAC-SHA256). Segredo via env var AUTH_JWT_SECRET.
//
// O token de sessão carrega o claim "acesso" ("admin" ou "viewer"), que o
// middleware Edge usa para gatear a rota /admin sem precisar consultar a
// allow-list em cada requisição. Promoção/rebaixamento de role propaga
// para o JWT só no próximo login (logout + login).

const jwt = require("jsonwebtoken");
const crypto = require("crypto");

const SECRET = process.env.AUTH_JWT_SECRET;
const SEVEN_DAYS = 7 * 24 * 60 * 60; // segundos

function ensureSecret() {
  if (!SECRET) {
    throw new Error("AUTH_JWT_SECRET não configurado");
  }
}

function signMagicToken(email) {
  ensureSecret();
  const jti = crypto.randomUUID();
  return jwt.sign(
    { sub: email, kind: "magic", jti },
    SECRET,
    { algorithm: "HS256", expiresIn: SEVEN_DAYS }
  );
}

function signSessionToken(email, acesso) {
  ensureSecret();
  const role = acesso === "admin" ? "admin" : "viewer";
  return jwt.sign(
    { sub: email, kind: "session", acesso: role },
    SECRET,
    { algorithm: "HS256", expiresIn: SEVEN_DAYS }
  );
}

function verifyToken(token, expectedKind) {
  ensureSecret();
  try {
    const payload = jwt.verify(token, SECRET, { algorithms: ["HS256"] });
    if (expectedKind && payload.kind !== expectedKind) {
      return { ok: false, error: "kind_mismatch" };
    }
    return { ok: true, payload };
  } catch (err) {
    return { ok: false, error: err.name || "invalid_token" };
  }
}

module.exports = {
  signMagicToken,
  signSessionToken,
  verifyToken,
  SESSION_TTL: SEVEN_DAYS,
};
