// ── Painel de Governo — Rate Limit em memória ──────────────────────
// Sliding window: cada hit é uma timestamp. Limpa hits fora da janela.
// Sobrevive warm starts da function. NÃO é perfeito (cold start zera, instâncias
// paralelas têm contadores separados), mas suficiente para reduzir abuso.

const store = new Map();

function check(key, max, windowMs) {
  const now = Date.now();
  const entry = store.get(key) || { hits: [] };
  // Mantém só os hits ainda dentro da janela
  entry.hits = entry.hits.filter((t) => now - t < windowMs);

  if (entry.hits.length >= max) {
    const retryInMs = windowMs - (now - entry.hits[0]);
    return { ok: false, remaining: 0, retryInMs };
  }

  entry.hits.push(now);
  store.set(key, entry);

  // Limpeza preguiçosa para evitar leak de memória
  if (store.size > 500) {
    const cutoff = now - windowMs;
    for (const [k, v] of store) {
      if (v.hits.length === 0 || v.hits[v.hits.length - 1] < cutoff) {
        store.delete(k);
      }
    }
  }

  return { ok: true, remaining: max - entry.hits.length };
}

const HOUR = 60 * 60 * 1000;

function checkEmail(email) {
  return check(`email:${email}`, 5, HOUR); // 5 magic links por hora por email
}

function checkIp(ip) {
  return check(`ip:${ip}`, 20, HOUR); // 20 requests por hora por IP
}

module.exports = { check, checkEmail, checkIp };
