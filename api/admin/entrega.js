// ── POST /api/admin/entrega ─────────────────────────────────────────
// Por onde a tarefa do Claude fala com a página /admin (ferramentas/dossie/tarefa.js). Cada chave serve a um pedido só, e vem num
// cabeçalho próprio: o Authorization é o da chave de leitura do site, que a máquina da nuvem põe sozinha.
//   { e: "passo", t }                                               o que está fazendo
//   { e: "fim", nome, sub, dia, fatos, achados, texto, fora }       o texto conferido, com os fatos e as notícias que ele cita
//   { e: "erro", t }                                                por que não vai sair

const A = require("../_lib/acesso");
const { conta, le } = require("../_lib/chave");
const G = require("../_lib/pedidos");

const txt = (x, k, vazio) => typeof x === "string" && x.length <= k && (vazio || x.length > 0);
const dia = (x) => x == null || x === "" || /^\d{4}-\d{2}-\d{2}$/.test(x);
const link = (x) => x == null || x === "" || (txt(x, 1000) && /^https?:\/\//.test(x));

// só passa o que a página sabe mostrar; o resto do corpo é descartado
function confere(b) {
  if (!txt(b.nome, 160) || !txt(b.sub, 600, true) || !b.dia || !dia(b.dia) || !txt(b.texto, 30000) || !b.fatos || typeof b.fatos !== "object" || !Array.isArray(b.achados) || b.achados.length > 40) return null;
  const fatos = {}, l = Object.entries(b.fatos);
  if (!l.length || l.length > 400) return null;
  for (const [c, f] of l) {
    if (!/^F\d{1,3}$/.test(c) || !f || !txt(f.t, 4000) || !txt(f.f, 300) || !dia(f.d) || !link(f.u)) return null;
    fatos[c] = { t: f.t, f: f.f, d: f.d || "", u: f.u || "" };
  }
  const achados = [];
  for (const a of b.achados) {
    if (!a || !/^E\d{1,3}$/.test(a.c) || !txt(a.t, 400) || !txt(a.v, 200) || !dia(a.d) || !a.u || !link(a.u) || !txt(a.tr, 4000)) return null;
    achados.push({ c: a.c, t: a.t, v: a.v, d: a.d || "", u: a.u, tr: a.tr });
  }
  return { nome: b.nome, sub: b.sub, dia: b.dia, texto: b.texto, fora: Math.max(0, Math.min(99, Number(b.fora) || 0)), fatos, achados };
}

module.exports = async function handler(req, res) {
  if (req.method !== "POST") { res.setHeader("Allow", "POST"); return A.responde(res, 405, { erro: "método" }); }
  if (!conta()) return A.responde(res, 503, { erro: "a página admin está desligada" });
  const { de: id, erro } = le(req.headers["x-qp-entrega"], "entrega");
  if (erro) return A.responde(res, 401, { erro: `chave ${erro === "vencido" ? "vencida" : "inválida"}` });
  try {
    const p = await G.pega(id), b = A.corpo(req);
    if (!p) return A.responde(res, 410, { erro: "o pedido foi apagado: pode parar" });
    if (b.e === "passo" && txt(b.t, 300)) {
      if (p.estado !== "pronto") await G.poe({ ...p, estado: "andamento", passos: [...p.passos, b.t].slice(-40) });
      return A.responde(res, 200, { ok: true });
    }
    if (b.e === "erro" && txt(b.t, 400)) {
      await G.poe({ ...p, estado: "erro", erro: b.t });
      return A.responde(res, 200, { ok: true });
    }
    const t = b.e === "fim" ? confere(b) : null;
    if (!t) return A.responde(res, 400, { erro: "a entrega veio incompleta" });
    await G.poeTexto(id, t);
    await G.poe({ ...p, estado: "pronto", erro: "", pronto: new Date().toISOString() });
    console.log("[dossie] entregue:", p.tipo, `${Math.round((Date.now() - Date.parse(p.quando)) / 60000)} min`);
    return A.responde(res, 200, { ok: true });
  } catch (e) {
    console.error("[entrega]", e.name, String(e.message).slice(0, 200));
    return A.responde(res, 500, { erro: "o site falhou: tente de novo" });
  }
};
