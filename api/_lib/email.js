// ── O e-mail com o link de entrada, pelo Resend ─────────────────────
// Remetente: EMAIL_FROM, num domínio verificado no Resend. O nome do site vem de config/site.json.

const SITE = require("../../config/site.json").nome;
const REGRA = "Ele vale por 7 dias, só para você: não encaminhe este e-mail.";

async function mandaLink({ para, nome, link }) {
  const { Resend } = await import("resend");   // o pacote é ESM
  const oi = nome ? `Olá, ${nome.split(/\s+/)[0]}` : "Olá";
  const { error } = await new Resend(process.env.RESEND_API_KEY.trim()).emails.send({ from: process.env.EMAIL_FROM.trim(), to: para, subject: `Seu acesso ao ${SITE}`, html: html(oi, link), text: texto(oi, link) });
  if (error) throw new Error(error.message || error.name);
}

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const texto = (oi, link) => `${oi},

Use o link abaixo para entrar no ${SITE}. ${REGRA}

${link}

Se você não pediu este acesso, ignore este e-mail.
`;

const html = (oi, link) => `<!DOCTYPE html>
<html lang="pt-BR">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Seu acesso ao ${esc(SITE)}</title></head>
<body style="margin:0;padding:0;background:#ffffff;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif;color:#17191C;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0"><tr><td align="center" style="padding:40px 20px;">
    <table role="presentation" width="480" cellspacing="0" cellpadding="0" border="0" style="width:100%;max-width:480px;text-align:left;"><tr><td>
      <p style="margin:0 0 24px;font-size:15px;color:#17191C;">${esc(SITE)}</p>
      <p style="margin:0 0 14px;font-size:16px;line-height:1.5;">${esc(oi)},</p>
      <p style="margin:0 0 26px;font-size:16px;line-height:1.5;">Use o botão abaixo para entrar no site. ${esc(REGRA)}</p>
      <p style="margin:0 0 30px;"><a href="${esc(link)}" style="display:inline-block;padding:13px 24px;background:#0A6B7E;color:#ffffff;text-decoration:none;font-size:16px;border-radius:6px;">Entrar no ${esc(SITE)}</a></p>
      <p style="margin:0;font-size:14px;line-height:1.5;color:#5B6066;">Se você não pediu este acesso, ignore este e-mail.</p>
    </td></tr></table>
  </td></tr></table>
</body>
</html>`;

module.exports = { mandaLink };
