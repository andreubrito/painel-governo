// ── POST /api/auth/request ──────────────────────────────────────────
// Recebe { email }. Se o email estiver na allow-list, envia magic link.
// Resposta SEMPRE 200 genérica (mesmo para emails inválidos / não autorizados)
// para impedir enumeração de quem tem acesso.

const { signMagicToken } = require("../_lib/jwt");
const { findActiveEntry, normalizeEmail } = require("../_lib/allowlist");
const { sendMagicLinkEmail } = require("../_lib/email");
const { checkEmail, checkIp } = require("../_lib/rate-limit");

const GENERIC = {
  ok: true,
  message:
    "Se este email estiver autorizado, você receberá um link de acesso em instantes.",
};

module.exports = async function handler(req, res) {
  res.setHeader("Cache-Control", "no-store");

  if (req.method === "OPTIONS") return res.status(204).end();
  if (!process.env.AUTH_JWT_SECRET) {
    return res.status(503).json({ ok: false, demo: true, message: "O login por e-mail ainda não está ligado neste ambiente (modo de demonstração)." });
  }
  if (req.method !== "POST") {
    return res.status(405).json({ error: "Method not allowed" });
  }

  const body =
    req.body && typeof req.body === "object" ? req.body : safeJson(req.body);
  const email = normalizeEmail(body.email);

  // Validação de formato. Resposta genérica se inválido (não diferenciamos).
  if (!email || !isValidEmail(email)) {
    return res.status(200).json(GENERIC);
  }

  // Rate limit por IP (proteção bruta contra abuso)
  const ip = getIp(req);
  const ipCheck = checkIp(ip);
  if (!ipCheck.ok) {
    return res.status(429).json({
      ok: false,
      message: "Muitas tentativas. Tente novamente em uma hora.",
    });
  }

  // Rate limit por email — silencioso (resposta genérica) para não revelar nada
  const emailCheck = checkEmail(email);
  if (!emailCheck.ok) {
    return res.status(200).json(GENERIC);
  }

  // Consulta allow-list
  let entry;
  try {
    entry = await findActiveEntry(email);
  } catch (err) {
    console.error("[auth/request] Erro lendo allow-list:", err.message || err);
    return res.status(500).json({
      ok: false,
      message: "Erro interno. Tente novamente em alguns minutos.",
    });
  }

  if (!entry) {
    // Email não está na allow-list (ou está com ativo=FALSE)
    console.log(`[auth/request] Tentativa de email não autorizado: ${email}`);
    return res.status(200).json(GENERIC);
  }

  // Autorizado: gera token e envia email
  const token = signMagicToken(entry.email);
  const baseUrl = (
    process.env.SITE_BASE_URL || `https://${req.headers.host}`
  ).replace(/\/$/, "");
  const link = `${baseUrl}/api/auth/verify?token=${encodeURIComponent(token)}`;

  try {
    await sendMagicLinkEmail({
      to: entry.email,
      link,
      nome: entry.nome,
    });
    console.log(`[auth/request] Magic link enviado para ${entry.email}`);
  } catch (err) {
    console.error(
      "[auth/request] Erro enviando email:",
      err.message || err
    );
    // Mesmo assim respondemos genérico — usuário tenta novamente, log fica registrado.
  }

  return res.status(200).json(GENERIC);
};

function safeJson(body) {
  if (typeof body !== "string") return {};
  try {
    return JSON.parse(body);
  } catch {
    return {};
  }
}

function isValidEmail(email) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
}

function getIp(req) {
  const fwd = req.headers["x-forwarded-for"];
  if (fwd) return String(fwd).split(",")[0].trim();
  return req.socket?.remoteAddress || "unknown";
}
