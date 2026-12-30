// ── Edge Middleware ─────────────────────────────────────────────────
// Copiado do Panorama Eleitoral (login por link mágico), com uma diferença:
// sem AUTH_JWT_SECRET o site roda em MODO DE DEMONSTRAÇÃO — o middleware deixa
// passar, e o rodapé avisa que o login ainda não está ligado. Nesse modo ele também
// põe o nome certo na prévia dos links (ver "prévia do link", no fim).
//
// Com AUTH_JWT_SECRET definido: exige o cookie pg-session (JWT HS256). Páginas
// sem sessão vão para /login; dados (/recortes) e demais recursos recebem 401.

export const config = {
  // Roda em tudo, exceto login, rotas de autenticação e arquivos sem dado
  // (estilo, scripts, fontes e ícone) que a própria página de login usa.
  // /api/admin confere o próprio acesso (api/_lib/admin.js) e recebe a entrega do Claude, que não tem a sessão do site.
  matcher: [
    "/((?!api/auth|api/admin|login|estilo|vendor|js|favicon\\.svg|icone-|robots\\.txt).*)",
  ],
};

export default async function middleware(request) {
  const secret = process.env.AUTH_JWT_SECRET;
  const url = new URL(request.url);
  if (!secret) return previa(request, url); // modo de demonstração

  const cookies = parseCookies(request.headers.get("cookie") || "");
  const token = cookies["pg-session"];
  const payload = token ? await verifyJWT(token, secret, "session") : null;
  if (payload) return;

  const accept = request.headers.get("accept") || "";
  if (accept.includes("text/html")) {
    const login = new URL("/login", url);
    login.searchParams.set("err", "auth");
    const next = url.pathname + url.search;
    if (next !== "/" && !next.startsWith("/login")) login.searchParams.set("next", next);
    return Response.redirect(login.toString(), 302);
  }
  return new Response("Unauthorized", { status: 401, headers: { "content-type": "text/plain; charset=utf-8" } });
}

function parseCookies(header) {
  const out = {};
  for (const part of (header || "").split(";")) {
    const i = part.indexOf("=");
    if (i > -1) out[part.slice(0, i).trim()] = part.slice(i + 1).trim();
  }
  return out;
}

async function verifyJWT(token, secret, kind) {
  const parts = String(token).split(".");
  if (parts.length !== 3) return null;
  try {
    const enc = new TextEncoder();
    const key = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["verify"]);
    const ok = await crypto.subtle.verify("HMAC", key, b64ToBytes(parts[2]), enc.encode(`${parts[0]}.${parts[1]}`));
    if (!ok) return null;
    const payload = JSON.parse(new TextDecoder().decode(b64ToBytes(parts[1])));
    if (typeof payload.exp === "number" && Date.now() >= payload.exp * 1000) return null;
    if (kind && payload.kind !== kind) return null;
    return payload;
  } catch {
    return null;
  }
}

function b64ToBytes(s) {
  s = s.replace(/-/g, "+").replace(/_/g, "/");
  while (s.length % 4) s += "=";
  const bin = atob(s);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

// ── Prévia do link ──────────────────────────────────────────────────
// WhatsApp, Telegram, Teams e os outros montam o cartão do link só com o HTML, sem rodar script, e o HTML da ficha é
// um só para todas as cidades, parlamentares e projetos. Para eles, a mesma página sai com o nome do que o link abre,
// lido do recorte da própria ficha. Quem não é mensageiro recebe a página como sempre, sem passar por aqui.
const MENSAGEIROS = /whatsapp|facebookexternalhit|facebot|telegrambot|twitterbot|slackbot|linkedinbot|discordbot|skypeuripreview|microsoftpreview|google-pagerenderer|applebot|embedly|iframely/i;
const CASAS = { camara: "na Câmara", senado: "no Senado", congresso: "no Congresso" };
const rotulo = (k) => k.replace(/^([A-Z]+)-(\d+)-(\d{4})$/, "$1 $2/$3");

// página → [formato do que vem no endereço, como achar o título e a descrição]. O dossiê de uma folha usa o leitor da ficha de que ele é o resumo. As fatias são as de recortes/gerar.py
// (N_FATIAS) e de scripts/montar_site.py (FATIAS_RESUMO); testes/conferir_previa.mjs confere que continuam certas.
const FICHAS = {
  "/municipio": ["id", /^\d{7}$/, async (id, ler) => { const m = await ler(`municipio/${id}`); return [`${m.nome} (${m.uf})`]; }],
  "/estado": ["uf", /^[A-Z]{2}$/, async (uf, ler) => [(await ler(`estado/${uf}`)).nome]],
  "/parlamentar": ["id", /^(camara|senado)-\d+$/, async (id, ler) => { const p = await ler(`parlamentar/${id}`); return [`${p.nome} (${p.partido || "sem partido"}-${p.uf})`]; }],
  "/ministerio": ["id", /^[a-z0-9-]{2,80}$/, async (id, ler) => [(await ler(`governo/${id}`)).nome]],
  "/partido": ["sigla", /^[\p{L} ]{2,20}$/u, async (sigla, ler) => { const p = await ler(`partido/${encodeURIComponent(sigla)}`); return [p.nome && p.nome !== p.sigla ? `${p.nome} (${p.sigla})` : p.sigla]; }],
  "/proposicao": ["id", /^[A-Z]+-\d+-\d{4}$/, async (id, ler) => {
    const achar = async (k) => (await ler(`prop/${k.split("-")[1] % 512}`))[k];
    let k = id, p = await achar(k);
    if (p.ficha) p = await achar((k = p.ficha)); // o projeto que voltou da outra Casa com número novo
    return [`${rotulo(k)}${p.apelido ? `: ${p.apelido}` : ""}`, (await resumo(k, ler)) || p.ementa];
  }],
  "/congresso/votacoes": ["id", /^[a-z]+-[\w-]+$/, async (id, ler) => {
    const v = await ler(`votacao/${id}`);
    return [`${v.rot || "Votação"}: votação de ${v.data.split("-").reverse().join("/")} ${CASAS[v.casa] || ""}`.trim(), (v.prop && (await resumo(v.prop, ler))) || v.ementa_prop || v.ementa || v.desc];
  }],
};

async function resumo(k, ler) {
  try { return (await ler(`resumos/${k.split("-")[1] % 64}`))[k].dica; } catch { return null; }
}

async function previa(request, url) {
  const dossie = url.pathname === "/dossie" && ["estado", "municipio", "parlamentar", "ministerio"].find((k) => url.searchParams.has(k)), ficha = FICHAS[dossie ? "/" + dossie : url.pathname];
  if (!ficha || !MENSAGEIROS.test(request.headers.get("user-agent") || "")) return;
  const [param, formato, achar] = ficha, id = url.searchParams.get(dossie || param) || "";
  if (!formato.test(id)) return;
  try {
    const ler = async (c) => { const r = await fetch(new URL(`/recortes/${c}.json`, url)); if (!r.ok) throw new Error(c); return r.json(); };
    const [pagina, [titulo, descricao]] = await Promise.all([fetch(new URL(url.pathname, url)), achar(id, ler)]);
    if (!pagina.ok || !titulo) return;
    const nome = dossie ? `Dossiê: ${titulo}` : titulo;
    const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
    const curto = (t) => (t.length > 200 ? t.slice(0, 200).replace(/[\s,;:.]+\S*$/, "") + "…" : t);
    const poe = (html, marca, txt) => html.replace(new RegExp(`(<meta (?:name|property)="${marca}" content=")[^"]*`), (_, a) => a + esc(txt));
    let html = poe(await pagina.text(), "og:title", nome).replace(/<title>[^<]*?( · [^<·]*)?<\/title>/, (_, site) => `<title>${esc(nome)}${site || ""}</title>`);
    if (descricao) html = ["og:description", "description"].reduce((h, m) => poe(h, m, curto(descricao)), html);
    return new Response(html, { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "public, max-age=0, must-revalidate", "x-robots-tag": "noindex, nofollow" } });
  } catch {
    return; // sem o recorte, vale a página comum
  }
}
