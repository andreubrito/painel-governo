// ── Painel de Governo — Edge Middleware ─────────────────────────────
// Copiado do Panorama Eleitoral (login por link mágico), com uma diferença:
// sem AUTH_JWT_SECRET o site roda em MODO DE DEMONSTRAÇÃO — o middleware deixa
// passar e as páginas mostram a faixa "Modo de demonstração". Nesse modo o acesso
// fica protegido pela autenticação da Vercel (Deployment Protection).
//
// Com AUTH_JWT_SECRET definido: exige o cookie pg-session (JWT HS256). Páginas
// sem sessão vão para /login; dados (/recortes) e demais recursos recebem 401.

export const config = {
  // Roda em tudo, exceto login, rotas de autenticação e arquivos sem dado
  // (estilo, scripts, fontes e ícone) que a própria página de login usa.
  matcher: [
    "/((?!api/auth|login|estilo|vendor|js|favicon\\.svg|icone-|robots\\.txt).*)",
  ],
};

export default async function middleware(request) {
  const secret = process.env.AUTH_JWT_SECRET;
  if (!secret) return; // modo de demonstração

  const url = new URL(request.url);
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
