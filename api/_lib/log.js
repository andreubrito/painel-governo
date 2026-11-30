// ── Painel de Governo — Log de acessos na planilha ──────────────────
// Anexa linhas na aba "Acesso" da planilha Allow-list.
// Colunas: timestamp | email | tipo | path | ip | user_agent
// Tipos: login_magic, login_senha, pageview, logout
//
// Usa a MESMA planilha e a MESMA service account da allow-list, com
// permissão "Editor". A escrita é fire-and-forget — qualquer erro é
// logado no console, NUNCA propagado pro request do usuário.

const { google } = require("googleapis");

const TAB = process.env.ACCESS_LOG_TAB || "Acesso";

function getAuth() {
  const email = process.env.GOOGLE_SERVICE_ACCOUNT_EMAIL;
  const rawKey = process.env.GOOGLE_SERVICE_ACCOUNT_KEY || "";
  const key = rawKey.replace(/\\n/g, "\n");
  if (!email || !key) throw new Error("Service account não configurada");
  return new google.auth.JWT({
    email,
    key,
    scopes: ["https://www.googleapis.com/auth/spreadsheets"],
  });
}

function nowIsoSP() {
  // Timestamp em horário de Brasília (UTC-3), formato "YYYY-MM-DD HH:mm:ss"
  const d = new Date();
  const offset = -3 * 60; // UTC-3 em minutos
  const local = new Date(d.getTime() + (offset + d.getTimezoneOffset()) * 60000);
  const yyyy = local.getFullYear();
  const mm = String(local.getMonth() + 1).padStart(2, "0");
  const dd = String(local.getDate()).padStart(2, "0");
  const hh = String(local.getHours()).padStart(2, "0");
  const mi = String(local.getMinutes()).padStart(2, "0");
  const ss = String(local.getSeconds()).padStart(2, "0");
  return `${yyyy}-${mm}-${dd} ${hh}:${mi}:${ss}`;
}

async function logAccess({ email, tipo, path, ip, userAgent }) {
  const sheetId = process.env.ALLOWLIST_SHEET_ID;
  if (!sheetId) {
    console.warn("[log] ALLOWLIST_SHEET_ID não configurado; pulando log");
    return;
  }
  try {
    const auth = getAuth();
    const sheets = google.sheets({ version: "v4", auth });
    await sheets.spreadsheets.values.append({
      spreadsheetId: sheetId,
      range: `${TAB}!A:F`,
      valueInputOption: "USER_ENTERED",
      insertDataOption: "INSERT_ROWS",
      requestBody: {
        values: [[
          nowIsoSP(),
          String(email || "").slice(0, 200),
          String(tipo || "").slice(0, 40),
          String(path || "").slice(0, 500),
          String(ip || "").slice(0, 80),
          String(userAgent || "").slice(0, 500),
        ]],
      },
    });
  } catch (err) {
    console.warn("[log] Falha ao registrar acesso:", err.message || err);
  }
}

function getIp(req) {
  const fwd = req.headers["x-forwarded-for"];
  if (fwd) return String(fwd).split(",")[0].trim();
  return req.socket?.remoteAddress || "";
}

function getUserAgent(req) {
  return String(req.headers["user-agent"] || "").slice(0, 500);
}

module.exports = { logAccess, getIp, getUserAgent };
