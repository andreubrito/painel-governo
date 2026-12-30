// ── /api/admin/sessao ───────────────────────────────────────────────
// GET     diz se a página está ligada, quem está nela e, para quem entrou, o que falta para o dossiê sair
// DELETE  sai

const A = require("../_lib/admin");

module.exports = function handler(req, res) {
  if (req.method === "DELETE") {
    if (!A.mesmaOrigem(req)) return A.responde(res, 403, { erro: "Saia pela página /admin." });
    A.poeCookie(req, res, "", 0);
    return A.responde(res, 200, { ok: true });
  }
  if (req.method !== "GET") { res.setHeader("Allow", "GET, DELETE"); return A.responde(res, 405, { erro: "método" }); }
  const falta = A.falta();
  if (falta.length) return A.responde(res, 200, { ligado: false, falta });
  const email = A.quem(req);
  return A.responde(res, 200, email ? { ligado: true, email, tarefa: A.faltaTarefa() } : { ligado: true });
};
