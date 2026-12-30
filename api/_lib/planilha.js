// ── A planilha de quem tem acesso (Google Sheets) ───────────────────
// Lida e escrita direto pela interface do Google, sem o pacote dele, que pesava 5,5 MB na publicação. A planilha está no Drive do dono do
// site, compartilhada com a conta de serviço, que só enxerga o que é compartilhado com ela. ALLOWLIST_SHEET_ID diz qual é.
//   aba Lista     email | nome | acesso | origem | adicionado_em | adicionado_por | ativo     (as colunas da do Panorama)
//   aba Acessos   quando | email | tipo | pagina | ip | navegador
//
// Documentação lida em 30/12/2026:
//   token    https://developers.google.com/identity/protocols/oauth2/service-account
//   valores  https://developers.google.com/sheets/api/reference/rest/v4/spreadsheets.values

const jwt = require("jsonwebtoken");
const { conta } = require("./chave");

const TOKEN = "https://oauth2.googleapis.com/token";
const SHEETS = "https://sheets.googleapis.com/v4/spreadsheets";
const GUARDA_MS = 5 * 60 * 1000;   // quem sai da lista perde o acesso em até 5 minutos

let ficha = null, lista = null;

async function pede(url, op) {
  const r = await fetch(url, { signal: AbortSignal.timeout(8000), ...op });
  if (!r.ok) throw new Error(`Google ${r.status}: ${(await r.text().catch(() => "")).replace(/\s+/g, " ").slice(0, 200)}`);
  return r.json();
}

async function autoriza() {
  if (ficha && Date.now() < ficha.ate) return ficha.t;
  const c = conta();
  if (!c) throw new Error("GOOGLE_SERVICE_ACCOUNT_KEY ausente ou incompleta");
  const assertion = jwt.sign({ scope: "https://www.googleapis.com/auth/spreadsheets" }, c.pem, { algorithm: "RS256", issuer: c.email, audience: TOKEN, expiresIn: 3600 });
  const j = await pede(TOKEN, { method: "POST", body: new URLSearchParams({ grant_type: "urn:ietf:params:oauth:grant-type:jwt-bearer", assertion }) });
  ficha = { t: j.access_token, ate: Date.now() + (Number(j.expires_in) - 300) * 1000 };
  return ficha.t;
}

const faixa = (f) => `${SHEETS}/${encodeURIComponent(String(process.env.ALLOWLIST_SHEET_ID || "").trim())}/values/${encodeURIComponent(f)}`;

// e-mail copiado de uma conversa costuma trazer espaço ou marca invisível
const normaliza = (e) => String(e || "").normalize("NFKC").replace(/[\s\u200b-\u200f\u2060\ufeff]/g, "").toLowerCase();
const formato = (e) => e.length <= 200 && /^[^@]+@[^@]+\.[^@]+$/.test(e);

async function linhas() {
  if (lista && Date.now() - lista.em < GUARDA_MS) return lista.l;
  // sem formato: a caixa de seleção chega como verdadeiro ou falso, e não na língua da planilha
  const { values = [] } = await pede(`${faixa("Lista!A1:Z")}?valueRenderOption=UNFORMATTED_VALUE`, { headers: { authorization: `Bearer ${await autoriza()}` } });
  const cab = (values[0] || []).map((c) => String(c).trim().toLowerCase());
  if (!["email", "acesso", "ativo"].every((c) => cab.includes(c))) throw new Error("a aba Lista está sem as colunas email, acesso e ativo");
  lista = { em: Date.now(), l: values.slice(1).map((v) => Object.fromEntries(cab.map((c, i) => [c, v[i] ?? ""]))) };
  return lista.l;
}

// quem é, se está na lista e ativo; null se não está. Falha do Google vira erro: quem chama decide
async function acha(email) {
  const e = normaliza(email), x = e && (await linhas()).find((l) => normaliza(l.email) === e);
  if (!x || !/^(true|verdadeiro)$/i.test(String(x.ativo).trim())) return null;
  return { email: e, nome: String(x.nome || "").trim(), acesso: String(x.acesso).trim().toLowerCase() === "admin" ? "admin" : "viewer" };
}

// o registro de entradas e saídas. O valor vai cru (RAW): texto que começa com "=" não vira fórmula na planilha
async function registra(linha) {
  await pede(`${faixa("Acessos!A:F")}:append?valueInputOption=RAW&insertDataOption=INSERT_ROWS`, {
    method: "POST", headers: { authorization: `Bearer ${await autoriza()}`, "content-type": "application/json" }, body: JSON.stringify({ values: [linha] }),
  });
}

const esquece = () => { ficha = lista = null; };   // para o teste

module.exports = { normaliza, formato, acha, registra, esquece };
