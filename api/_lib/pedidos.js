// ── Pedidos de dossiê ───────────────────────────────────────────────
// O pedido fica no Runtime Cache da Vercel (gratuito no plano Hobby, sobrevive a uma publicação nova), só pelo tempo de ir e voltar:
// quem guarda o dossiê é o navegador de quem pediu. O cache pode soltar um item antes do prazo; a página avisa quando isso acontece.
// Fora da Vercel, o mesmo pacote guarda na memória do processo, e é assim que o teste roda.

const { getCache } = require("@vercel/functions");

const DIAS_S = 7 * 24 * 60 * 60;
const cache = () => getCache({ namespace: "qp-dossie" });
const vale = (id) => /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(String(id));

const pega = async (id) => (vale(id) && (await cache().get("pedido:" + id))) || null;
const poe = (p) => cache().set("pedido:" + p.pedido, p, { ttl: DIAS_S });
const pegaTexto = async (id) => (vale(id) && (await cache().get("texto:" + id))) || null;
const poeTexto = (id, t) => cache().set("texto:" + id, t, { ttl: DIAS_S });

// a lista serve para abrir no celular o que foi pedido no computador
const lista = async () => (await cache().get("lista")) || [];
const soma = async (id) => cache().set("lista", [id, ...(await lista()).filter((x) => x !== id)].slice(0, 20), { ttl: DIAS_S });
async function apaga(id) {
  if (!vale(id)) return;
  await cache().set("lista", (await lista()).filter((x) => x !== id), { ttl: DIAS_S });
  await Promise.all([cache().delete("pedido:" + id), cache().delete("texto:" + id)]);
}

module.exports = { vale, pega, poe, pegaTexto, poeTexto, lista, soma, apaga };
