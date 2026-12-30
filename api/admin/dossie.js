// ── /api/admin/dossie ───────────────────────────────────────────────
// O pedido de um dossiê. Quem escreve é uma tarefa do Claude, na assinatura do dono do site: aqui ela só é acionada, com uma chave que
// vale para este pedido, por 3 horas. Ela segue ferramentas/dossie/TAREFA.md e entrega em /api/admin/entrega.
// POST   { tipo, id, nome, assunto }   aciona a tarefa e devolve o pedido
// GET                                  os pedidos dos últimos 7 dias
// GET    ?pedido=…                     como está um deles; com &texto=1, o texto pronto
// DELETE ?pedido=…                     apaga do site

const { randomUUID } = require("crypto");
const A = require("../_lib/acesso");
const { assina } = require("../_lib/chave");
const G = require("../_lib/pedidos");
const { check } = require("../_lib/rate-limit");

const POR_HORA = 6;
const ID = { parlamentar: /^(camara|senado)-\d{1,9}$/, municipio: /^\d{7}$/, estado: /^[A-Z]{2}$/, ministerio: /^[a-z0-9-]{2,60}$/ };

// a resposta do Claude, em português; o corpo do erro dele só vai para o registro
function recusa(r) {
  if (r.status === 401) return "O Claude não aceitou a chave da tarefa. Gere outra e troque DOSSIE_TAREFA_TOKEN na Vercel.";
  if (r.status === 404) return "A tarefa do Claude não existe mais. Confira DOSSIE_TAREFA_URL na Vercel.";
  if (r.status === 400) return "O Claude recusou o pedido. Veja se a tarefa está pausada em claude.ai/code/routines.";
  if (r.status === 403) return "Sua conta do Claude não tem acesso ao acionamento por endereço.";
  if (r.status === 429) { const s = Number(r.headers.get("retry-after")); return `O Claude está no limite de uso. Tente de novo ${s > 0 ? `em ${Math.ceil(s / 60)} min` : "mais tarde"}.`; }
  return "O Claude não respondeu. Tente de novo em alguns minutos.";
}

async function pede(req, res, email) {
  if (!A.mesmaOrigem(req)) return A.responde(res, 403, { erro: "Peça pela página /admin." });
  if (A.faltaTarefa().length) return A.responde(res, 503, { erro: `Falta criar na Vercel: ${A.faltaTarefa().join(" e ")}.` });
  const b = A.corpo(req), nome = String(b.nome || "").replace(/\s+/g, " ").trim(), assunto = String(b.assunto || "").replace(/\s+/g, " ").trim();
  if (!Object.hasOwn(ID, b.tipo) || !ID[b.tipo].test(b.id) || !nome || nome.length > 160 || assunto.length > 400) return A.responde(res, 400, { erro: "O pedido chegou incompleto. Recarregue a página e tente de novo." });
  if (!check("dossie:" + email, POR_HORA, A.HORA).ok) return A.responde(res, 429, { erro: `São no máximo ${POR_HORA} pedidos por hora. Tente mais tarde.` });

  const p = { pedido: randomUUID(), tipo: b.tipo, id: b.id, nome, assunto, quando: new Date().toISOString(), estado: "pedido", passos: [], sessao: "" };
  // guarda antes de acionar: sem onde receber o texto, a tarefa gastaria a assinatura à toa
  await G.poe(p); await G.soma(p.pedido);
  if (!(await G.pega(p.pedido))) return A.responde(res, 503, { erro: "O site não conseguiu guardar o pedido. Nada foi acionado. Tente de novo em alguns minutos." });

  let r;
  try {
    r = await fetch(process.env.DOSSIE_TAREFA_URL.trim(), {
      method: "POST",
      signal: AbortSignal.timeout(25000),
      headers: { authorization: `Bearer ${process.env.DOSSIE_TAREFA_TOKEN.trim()}`, "anthropic-version": "2023-06-01", "anthropic-beta": "experimental-cc-routine-2026-04-01", "content-type": "application/json" },
      body: JSON.stringify({ text: JSON.stringify({ pedido: p.pedido, tipo: p.tipo, id: p.id, nome, assunto, entrega: `${A.base(req)}/api/admin/entrega`, chave: assina(p.pedido, "entrega") }) }),
    });
  } catch (e) {
    // sem resposta não se sabe se a tarefa começou: o pedido fica, para ela ter onde entregar, e não se repete sozinho
    console.error("[dossie] o acionamento não respondeu:", e.name);
    return A.responde(res, 200, { ...p, aviso: "O Claude não confirmou o pedido. Espere alguns minutos antes de pedir de novo: ele pode ter começado." });
  }
  if (!r.ok) {
    console.error("[dossie] acionamento recusado:", r.status, (await r.text().catch(() => "")).slice(0, 300));
    await G.apaga(p.pedido);
    return A.responde(res, 502, { erro: recusa(r) });
  }
  const j = await r.json().catch(() => ({}));
  // a tarefa pode ter avisado o primeiro passo enquanto a resposta voltava
  const agora = (await G.pega(p.pedido)) || p;
  agora.sessao = /^https:\/\/claude\.ai\//.test(j.claude_code_session_url) ? j.claude_code_session_url : "";
  await G.poe(agora);
  console.log("[dossie] pedido:", p.tipo);
  return A.responde(res, 200, agora);
}

module.exports = async function handler(req, res) {
  const email = await A.admin(req);
  if (!email) return A.responde(res, 401, { erro: "A sessão acabou. Recarregue a página para entrar de novo." });
  try {
    if (req.method === "POST") return await pede(req, res, email);
    const q = new URL(req.url, "http://x").searchParams, id = q.get("pedido");
    if (req.method === "GET" && !id) return A.responde(res, 200, { pedidos: (await Promise.all((await G.lista()).map(G.pega))).filter(Boolean) });
    if (req.method === "GET") {
      const x = await (q.get("texto") ? G.pegaTexto(id) : G.pega(id));
      return x ? A.responde(res, 200, x) : A.responde(res, 404, { erro: "O site não guarda mais este pedido." });
    }
    if (req.method === "DELETE") {
      if (!A.mesmaOrigem(req)) return A.responde(res, 403, { erro: "Apague pela página /admin." });
      await G.apaga(id);
      return A.responde(res, 200, { ok: true });
    }
  } catch (e) {
    console.error("[dossie]", e.name, String(e.message).slice(0, 200));
    return A.responde(res, 500, { erro: "O site falhou. Tente de novo." });
  }
  res.setHeader("Allow", "GET, POST, DELETE");
  return A.responde(res, 405, { erro: "método" });
};
