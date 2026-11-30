// ── Painel de Governo — Leitura da Allow-list (Google Sheets) ──────
// Lê a planilha definida em ALLOWLIST_SHEET_ID, aba ALLOWLIST_SHEET_TAB.
// Cache em memória da function por 5 min (sobrevive warm starts).
//
// Estrutura esperada (linha 1 = cabeçalhos):
//   email | nome | acesso | origem | adicionado_em | adicionado_por | ativo
//
// A coluna "ativo" deve conter "TRUE" (case-insensitive) para liberar acesso.
// A coluna "acesso" controla o nível: "admin" libera /admin; qualquer outra
// coisa (inclusive vazio) é tratada como "viewer". A leitura é case-insensitive.

const { google } = require("googleapis");

const CACHE_TTL_MS = 5 * 60 * 1000;
let cache = null;

function getAuth() {
  const email = process.env.GOOGLE_SERVICE_ACCOUNT_EMAIL;
  const rawKey = process.env.GOOGLE_SERVICE_ACCOUNT_KEY || "";
  // Suporte tanto a chave com \n literais (env var) quanto com quebras reais.
  const key = rawKey.replace(/\\n/g, "\n");
  if (!email || !key) {
    throw new Error("GOOGLE_SERVICE_ACCOUNT_EMAIL/KEY não configurado");
  }
  return new google.auth.JWT({
    email,
    key,
    scopes: ["https://www.googleapis.com/auth/spreadsheets.readonly"],
  });
}

async function fetchSheet() {
  const sheetId = process.env.ALLOWLIST_SHEET_ID;
  const tab = process.env.ALLOWLIST_SHEET_TAB || "Página1";
  if (!sheetId) throw new Error("ALLOWLIST_SHEET_ID não configurado");

  const auth = getAuth();
  const sheets = google.sheets({ version: "v4", auth });
  const range = `${tab}!A1:Z`;

  const res = await sheets.spreadsheets.values.get({
    spreadsheetId: sheetId,
    range,
  });

  const rows = res.data.values || [];
  if (rows.length === 0) return [];

  const headers = rows[0].map((h) => String(h || "").trim().toLowerCase());
  const out = [];
  for (let i = 1; i < rows.length; i++) {
    const r = rows[i];
    if (!r || r.length === 0) continue;
    const obj = {};
    for (let j = 0; j < headers.length; j++) {
      obj[headers[j]] = r[j] !== undefined ? r[j] : "";
    }
    out.push(obj);
  }
  return out;
}

async function getAllowList() {
  if (cache && Date.now() - cache.ts < CACHE_TTL_MS) {
    return cache.data;
  }
  const data = await fetchSheet();
  cache = { ts: Date.now(), data };
  return data;
}

function normalizeEmail(email) {
  return String(email || "").trim().toLowerCase();
}

function normalizeAcesso(raw) {
  const v = String(raw || "").trim().toLowerCase();
  return v === "admin" ? "admin" : "viewer";
}

async function findActiveEntry(email) {
  const target = normalizeEmail(email);
  if (!target) return null;
  const rows = await getAllowList();
  for (const row of rows) {
    const rowEmail = normalizeEmail(row.email);
    if (rowEmail === target) {
      const isActive = String(row.ativo || "").trim().toUpperCase() === "TRUE";
      if (!isActive) return null;
      return {
        email: rowEmail,
        nome: row.nome || "",
        origem: row.origem || "",
        acesso: normalizeAcesso(row.acesso),
      };
    }
  }
  return null;
}

function invalidateCache() {
  cache = null;
}

module.exports = {
  getAllowList,
  findActiveEntry,
  normalizeEmail,
  normalizeAcesso,
  invalidateCache,
};
