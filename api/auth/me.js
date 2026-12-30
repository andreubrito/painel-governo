// ── GET /api/auth/me ────────────────────────────────────────────────
// { ligado, email, acesso } de quem está com sessão; { ligado, fora: true } de quem saiu da planilha, e a página encerra a sessão.
// O cabeçalho do site chama a cada página: é o que faz a mudança na planilha valer em até 5 minutos.

const A = require("../_lib/acesso");

module.exports = async function handler(req, res) {
  if (req.method !== "GET") { res.setHeader("Allow", "GET"); return A.responde(res, 405, { erro: "método" }); }
  const ligado = !A.falta().length;
  return A.responde(res, 200, { ligado, ...(ligado ? await A.quem(req) : {}) });
};
