// ── Envio de email via Resend ───────────────────────────────────────
// Envia o magic link via Resend. Template HTML + texto. O nome do site vem de config/site.json.
// Remetente padrão: EMAIL_FROM (env var) ou fallback abaixo.

const SITE = require("../../config/site.json").nome;
const FROM_DEFAULT = null; // o remetente vem só de EMAIL_FROM (domínio verificado no Resend)

// validade: por extenso ("15 minutos"), para o link que não é de uso único (o do /admin)
async function sendMagicLinkEmail({ to, link, nome, validade }) {
  const apiKey = process.env.RESEND_API_KEY;
  if (!apiKey) throw new Error("RESEND_API_KEY não configurado");

  // Resend v4 é ESM — usar dynamic import dentro de CJS
  const { Resend } = await import("resend");
  const resend = new Resend(apiKey);

  const from = process.env.EMAIL_FROM || FROM_DEFAULT;
  if (!from) throw new Error("EMAIL_FROM não configurado");
  const firstName = nome ? String(nome).trim().split(/\s+/)[0] : "";
  const greeting = firstName ? `Olá, ${firstName}` : "Olá";

  const subject = `Seu acesso: ${SITE}`;
  const regra = validade ? `Ele é válido por ${validade}.` : "Ele é válido por 7 dias e funciona uma única vez.";
  const html = renderHtml({ greeting, link, regra });
  const text = renderText({ greeting, link, regra });

  const result = await resend.emails.send({
    from,
    to,
    subject,
    html,
    text,
  });
  return result;
}

function renderHtml({ greeting, link, regra }) {
  return `<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Seu acesso: ${escapeHtml(SITE)}</title>
</head>
<body style="margin:0;padding:0;background:#f5f6f8;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif;color:#1a2734;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background:#f5f6f8;padding:40px 20px;">
    <tr>
      <td align="center">
        <table role="presentation" width="480" cellspacing="0" cellpadding="0" border="0" style="max-width:480px;background:#ffffff;border-radius:12px;padding:40px 36px;box-shadow:0 2px 8px rgba(0,0,0,0.04);">
          <tr><td>
            <p style="margin:0 0 16px 0;font-size:16px;line-height:1.5;color:#1a2734;">${escapeHtml(greeting)},</p>
            <p style="margin:0 0 28px 0;font-size:15px;line-height:1.6;color:#3d5468;">Use o link abaixo para entrar no site. ${escapeHtml(regra)}</p>
            <p style="margin:0 0 28px 0;">
              <a href="${escapeAttr(link)}" style="display:inline-block;padding:13px 26px;background:#0E3A46;color:#ffffff;text-decoration:none;border-radius:0;font-size:15px;font-weight:600;">Acessar ${escapeHtml(SITE)}</a>
            </p>
            <p style="margin:0;font-size:13px;line-height:1.5;color:#6b8299;">Se você não solicitou este acesso, ignore este email.</p>
            <hr style="border:0;border-top:1px solid #e6eaf0;margin:28px 0 16px 0;" />
            <p style="margin:0;font-size:12px;color:#8a9bb0;">${escapeHtml(SITE)}</p>
          </td></tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>`;
}

function renderText({ greeting, link, regra }) {
  return `${greeting},

Use o link abaixo para entrar no site. ${regra}

${link}

Se você não solicitou este acesso, ignore este email.

${SITE}`;
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[c]));
}

function escapeAttr(s) {
  return escapeHtml(s);
}

module.exports = { sendMagicLinkEmail };
