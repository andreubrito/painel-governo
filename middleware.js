// ── Quem passa ──────────────────────────────────────────────────────
// Roda antes de cada pedido, na borda da Vercel. O desenho do login é o do Panorama Eleitoral: uma sessão de 7 dias num cookie, e a página
// /admin como camada a mais, só para quem é "admin" na planilha.
//   login.fechado em config/site.json = true   nada sai sem sessão: a página leva ao login, e o dado (/recortes) responde 401
//                                       false  o site fica aberto, e só /admin pede entrada; aqui também sai a prévia dos links (no fim)
// Com o site fechado e sem a chave do login, a produção responde 503 em vez de abrir. A prévia de teste segue: quem a protege é a Vercel.
// As tarefas do Claude leem o site com a chave de leitura (Authorization: Bearer), que a página /admin mostra e não abre a /admin.

import CONFIG from "./config/site.json";

export const config = {
  // tudo, menos o login, o que ele usa (estilo, scripts, letra e ícones, sem dado nenhum), as rotas que conferem o próprio acesso e a base
  // de prefeitos, que já é pública em andreubrito/prefeitos-em-exercicio: o robô de lá a lê daqui todo dia, sem chave
  matcher: ["/((?!api/auth/|api/admin/|login$|estilo/|vendor/|js/|_vercel/|favicon\\.(?:svg|ico)$|icone-\\d+\\.png$|robots\\.txt$|recortes/prefeitos_base\\.json$|recortes/prefeitos_cobertura\\.json$|recortes/prefeitos_saidas\\.json$).*)"],
};

const LOGIN = CONFIG.login;

export default async function middleware(request) {
  const url = new URL(request.url), admin = /^\/admin(\.html)?\/*$/i.test(url.pathname);
  if (!LOGIN.fechado && !admin) return previa(request, url);
  const chave = await segredo();
  if (!chave) {
    if (!LOGIN.fechado || process.env.VERCEL_ENV === "preview") return;   // a própria /admin diz o que falta
    return resposta(503, "O login do site está sem a chave dele. Avise quem administra o site.");
  }
  const sessao = await confere(biscoito(request.headers.get("cookie"), "pg-session"), chave, "sessao");
  if (sessao) return admin && sessao.acesso !== "admin" ? desvia(new URL("/", url)) : undefined;
  if (!admin && /^(GET|HEAD)$/.test(request.method)) {
    const tarefa = await confere((request.headers.get("authorization") || "").replace(/^Bearer\s+/i, ""), chave, "leitura");
    if (tarefa && tarefa.v === LOGIN.leitura) return;
  }
  if (!(request.headers.get("accept") || "").includes("text/html")) return resposta(401, "Entre no site para ver este dado.");
  const login = new URL("/login", url), quer = url.pathname + url.search;
  if (quer !== "/") { login.searchParams.set("err", "entre"); login.searchParams.set("next", quer); }
  return desvia(login);
}

const resposta = (status, texto) => new Response(texto, { status, headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex, nofollow" } });
const desvia = (para) => new Response(null, { status: 302, headers: { location: para.toString(), "cache-control": "no-store" } });

function biscoito(todos, nome) {
  for (const par of (todos || "").split(";")) {
    const i = par.indexOf("=");
    if (i > 0 && par.slice(0, i).trim() === nome) return par.slice(i + 1).trim();
  }
  return "";
}

// o mesmo segredo de api/_lib/chave.js, tirado da chave da conta de serviço
const hmac = (bytes, uso) => crypto.subtle.importKey("raw", bytes, { name: "HMAC", hash: "SHA-256" }, false, [uso]);
let guardado;
async function segredo() {
  if (guardado) return guardado;
  const corpo = (String(process.env.GOOGLE_SERVICE_ACCOUNT_KEY || "").match(/-----BEGIN PRIVATE KEY-----([\s\S]+?)-----END PRIVATE KEY-----/) || [])[1];
  const b64 = (corpo || "").replace(/\\[nr]|\s/g, ""), enc = new TextEncoder();
  if (b64.length < 1000) return null;
  return (guardado = await hmac(await crypto.subtle.sign("HMAC", await hmac(enc.encode(b64), "sign"), enc.encode(`quadro-politico-sessao-${LOGIN.sessao}`)), "verify"));
}

async function confere(token, chave, tipo) {
  const p = String(token || "").split(".");
  if (p.length !== 3) return null;
  try {
    if (!(await crypto.subtle.verify("HMAC", chave, bytes(p[2]), new TextEncoder().encode(`${p[0]}.${p[1]}`)))) return null;
    const d = JSON.parse(new TextDecoder().decode(bytes(p[1])));
    return d.kind === tipo && !(typeof d.exp === "number" && Date.now() >= d.exp * 1000) ? d : null;
  } catch {
    return null;
  }
}
const bytes = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));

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
