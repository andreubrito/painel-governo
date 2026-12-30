// ── POST /api/auth/request ──────────────────────────────────────────
// { email, next }  manda o link de entrada, se o e-mail estiver na planilha e ativo. next é a página que a pessoa queria abrir.
// A resposta é a mesma para quem não está na lista, e leva o mesmo tempo: não dá para descobrir daqui quem tem acesso.

const A = require("../_lib/acesso");
const C = require("../_lib/chave");
const G = require("../_lib/planilha");
const { check } = require("../_lib/rate-limit");
const { mandaLink } = require("../_lib/email");

const RESPOSTA = "Se este e-mail estiver na lista de acesso, o link chega em instantes. Olhe também a caixa de spam.";
const PAUSA = 1500;

module.exports = async function handler(req, res) {
  if (req.method !== "POST") { res.setHeader("Allow", "POST"); return A.responde(res, 405, { erro: "método" }); }
  if (A.falta().length) return A.responde(res, 503, { erro: "O login por e-mail ainda não está ligado." });
  if (!A.mesmaOrigem(req)) return A.responde(res, 403, { erro: "Peça o link pela página de entrada do site." });
  const b = A.corpo(req), email = G.normaliza(b.email);
  if (!G.formato(email)) return A.responde(res, 400, { erro: "Digite um e-mail válido." });
  if (!check("ip:" + A.ip(req), 20, A.HORA).ok || !check("email:" + email, 5, A.HORA).ok) return A.responde(res, 429, { erro: "Muitos pedidos em pouco tempo. Tente de novo em uma hora." });

  const pausa = new Promise((r) => setTimeout(r, PAUSA));
  let x;
  try { x = await G.acha(email); } catch (e) {
    console.error("[login] a planilha não respondeu:", e.message);
    return A.responde(res, 502, { erro: "O site não conseguiu ler a lista de acesso. Tente de novo em alguns minutos." });
  }
  if (x) {
    try {
      await mandaLink({ para: x.email, nome: x.nome, link: `${A.base(req)}/api/auth/verify?token=${C.assina(x.email, "link", { n: A.destino(b.next) })}` });
    } catch (e) {
      // o motivo pode trazer o e-mail da pessoa, e o registro não precisa dele
      console.error("[login] o e-mail não saiu:", String(e.message).replace(/[^\s@]+@[^\s@]+/g, "(e-mail)"));
      return A.responde(res, 502, { erro: "O e-mail não saiu. Tente de novo em alguns minutos." });
    }
  }
  await pausa;
  return A.responde(res, 200, { ok: true, mensagem: RESPOSTA });
};
