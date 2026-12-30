// ── GET /api/admin/sessao ───────────────────────────────────────────
// O que a página /admin precisa saber ao abrir: se o login está ligado, quem está nela, o que falta para o dossiê sair e onde fica a
// planilha. Com ?leitura=1, a chave com que as tarefas do Claude leem o site fechado. Só para quem é "admin" na planilha.

const A = require("../_lib/acesso");
const { leitura } = require("../_lib/chave");

module.exports = async function handler(req, res) {
  if (req.method !== "GET") { res.setHeader("Allow", "GET"); return A.responde(res, 405, { erro: "método" }); }
  const falta = A.falta();
  if (falta.length) return A.responde(res, 200, { ligado: false, falta });
  const x = await A.quem(req);
  if (!x || x.acesso !== "admin") return A.responde(res, 200, { ligado: true, ...(x && x.email ? { outro: x.email } : {}) });
  if (new URL(req.url, "http://x").searchParams.get("leitura")) return A.responde(res, 200, { leitura: leitura() });
  return A.responde(res, 200, { ligado: true, email: x.email, tarefa: A.faltaTarefa(), planilha: `https://docs.google.com/spreadsheets/d/${encodeURIComponent(process.env.ALLOWLIST_SHEET_ID.trim())}/edit` });
};
