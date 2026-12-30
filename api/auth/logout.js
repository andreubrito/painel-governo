// ── POST /api/auth/logout ───────────────────────────────────────────
// Encerra a sessão neste navegador.

const A = require("../_lib/acesso");

module.exports = async function handler(req, res) {
  if (req.method !== "POST") { res.setHeader("Allow", "POST"); return A.responde(res, 405, { erro: "método" }); }
  if (!A.mesmaOrigem(req)) return A.responde(res, 403, { erro: "Saia pela página do site." });
  const x = A.falta().length ? null : await A.quem(req);
  if (x && x.email) A.anota(req, x.email, "saida", "");
  A.poeCookie(req, res, "", 0);
  return A.responde(res, 200, { ok: true });
};
