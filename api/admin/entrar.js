// ── /api/admin/entrar ───────────────────────────────────────────────
// POST { email }  manda o link de acesso, se o e-mail estiver em ADMIN_EMAILS. A resposta é a mesma para quem não está.
// GET ?token=…    confere o link, abre a sessão e volta para /admin.

const A = require("../_lib/admin");
const { check } = require("../_lib/rate-limit");
const { sendMagicLinkEmail } = require("../_lib/email");

const RESPOSTA = "Se este e-mail estiver na lista, o link chega em instantes. Ele vale por 15 minutos.";

module.exports = async function handler(req, res) {
  if (A.falta().length) return A.responde(res, 503, { erro: "desligado", falta: A.falta() });

  if (req.method === "GET") {
    const volta = (q) => { res.statusCode = 302; res.setHeader("Cache-Control", "no-store"); res.setHeader("Location", "/admin" + q); res.end(); };
    const token = new URL(req.url, "http://x").searchParams.get("token");
    const { de: email, erro } = A.le(token, "admin-link");
    if (erro) return volta("?erro=" + erro);
    if (!A.autorizado(email)) return volta("?erro=fora");
    A.poeCookie(req, res, A.assina(email, "admin"), A.SESSAO_S);
    return volta("");
  }

  if (req.method !== "POST") { res.setHeader("Allow", "GET, POST"); return A.responde(res, 405, { erro: "método" }); }
  if (!A.mesmaOrigem(req)) return A.responde(res, 403, { erro: "Peça o link pela página /admin." });
  const email = A.normaliza(A.corpo(req).email);
  if (email.length > 200 || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return A.responde(res, 400, { erro: "Digite um e-mail válido." });
  if (!check("admin-ip:" + A.ip(req), 20, A.HORA).ok || !check("admin-email:" + email, 5, A.HORA).ok) return A.responde(res, 429, { erro: "Muitos pedidos em pouco tempo. Tente de novo em uma hora." });

  const pausa = new Promise((r) => setTimeout(r, 900));   // o tempo da resposta não pode dizer quem está na lista
  if (A.autorizado(email)) {
    try {
      const r = await sendMagicLinkEmail({ to: email, link: `${A.base(req)}/api/admin/entrar?token=${A.assina(email, "admin-link")}`, validade: "15 minutos" });
      if (r && r.error) throw new Error(r.error.message || r.error.name);
    } catch (e) {
      console.error("[admin] o e-mail não saiu:", String(e.message).replace(/[^\s@]+@[^\s@]+/g, "(e-mail)"));
      return A.responde(res, 502, { erro: "O e-mail não saiu. Confira RESEND_API_KEY e EMAIL_FROM na Vercel." });
    }
  }
  await pausa;
  return A.responde(res, 200, { ok: true, mensagem: RESPOSTA });
};
