// ── GET /api/auth/verify?token=… ────────────────────────────────────
// O link do e-mail: confere, abre a sessão de 7 dias e leva à página que a pessoa queria. Com problema, volta ao login e diz qual é.

const A = require("../_lib/acesso");
const C = require("../_lib/chave");
const G = require("../_lib/planilha");

module.exports = async function handler(req, res) {
  if (req.method !== "GET") { res.setHeader("Allow", "GET"); return A.responde(res, 405, { erro: "método" }); }
  const { de, dado, erro } = C.le(new URL(req.url, "http://x").searchParams.get("token"), "link");
  if (erro) return A.leva(res, "/login?err=" + erro);
  let x;
  try { x = await G.acha(de); } catch (e) {
    console.error("[login] a planilha não respondeu:", e.message);
    return A.leva(res, "/login?err=lista");
  }
  if (!x) return A.leva(res, "/login?err=fora");
  const para = A.destino(dado.n);
  A.poeCookie(req, res, C.assina(x.email, "sessao", { acesso: x.acesso }), C.SESSAO_S);
  A.anota(req, x.email, "entrada", para.split("?")[0]);
  return A.leva(res, para);
};
