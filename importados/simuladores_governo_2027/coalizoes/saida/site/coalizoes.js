/* Simulador de coalizões, modelo A (Dois plenários). JavaScript puro e ECharts. Dados em window.__APL_COALIZOES__.
   O mesmo arquivo serve ao site, ao arquivo único e à página publicada no Claude (lá, o download passa pela confirmação do Claude). */
(function () {
  "use strict";
  const D = window.__APL_COALIZOES__;
  if (!D) { document.body.insertAdjacentHTML("beforeend", "<p style='padding:24px'>Dados do simulador não carregados.</p>"); return; }
  const TEC = "—", SEGUE = "=";
  const U = { aberto: false, topo: 10 };           // lista de cargos: só os 10 maiores ministérios, ou todos
  const $ = (s, e) => (e || document).querySelector(s);
  const $$ = (s, e) => Array.from((e || document).querySelectorAll(s));
  const fmt = (x, d) => (x == null || isNaN(x)) ? "–" : Number(x).toLocaleString("pt-BR", { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 });
  const pct = (x, d) => fmt(x * 100, d == null ? 0 : d) + "%";
  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const sig = x => 1 / (1 + Math.exp(-x));
  const clone = o => JSON.parse(JSON.stringify(o));
  function Phi(z) { // distribuição normal acumulada
    const t = 1 / (1 + 0.2316419 * Math.abs(z)), d = 0.3989423 * Math.exp(-z * z / 2);
    const p = d * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274))));
    return z > 0 ? 1 - p : p;
  }
  const P = D.partidos;
  const cor = p => (P[p] && P[p].cor) || "#9e9e9e";
  const ORDEM = Object.keys(P).filter(p => p !== "S/PART").sort((a, b) => (P[a].ideo || 9) - (P[b].ideo || 9));
  const PRESETS = {
    disc: { rot: "Orçamento que o ministro decide (padrão)", w: { disc: 0.5, inv: 0.2, total: 0.1, reg: 0.1, uos: 0.1 } },
    mp: { rot: "Mauerberg Jr. e Pereira (2020)", w: { total: 0.2236, disc: 0.2110, reg: 0.2178, uos: 0.1719, pessoal: 0.1752 } },
    orc: { rot: "Só o orçamento total", w: { total: 1 } },
    igual: { rot: "Uma pasta, um ponto", w: {} }
  };
  const DIMS = { disc: "Despesa discricionária", inv: "Investimento", total: "Orçamento total", reg: "Agência reguladora vinculada", uos: "Rede de entidades vinculadas", pessoal: "Folha de pessoal" };
  const QUORUNS = {
    simples: { rot: "Maioria simples: projeto de lei, medida provisória", tipo: "simples", C: 257, S: 41, txt: "mais votos sim do que não" },
    abs: { rot: "Maioria absoluta: lei complementar (257 e 41)", tipo: "aprovar", C: 257, S: 41 },
    pec: { rot: "Três quintos: emenda constitucional (308 e 49)", tipo: "aprovar", C: 308, S: 49 },
    veto: { rot: "Manter um veto: a oposição precisa de 257 e 41", tipo: "barrar", C: 257, S: 41 },
    terco: { rot: "Barrar um terço: CPI, com 171 e 27 assinaturas", tipo: "barrar", C: 171, S: 27 },
    imp: { rot: "Barrar dois terços: impeachment, com 342 e 54", tipo: "barrar", C: 342, S: 54 }
  };
  /* ---------------- estado ---------------- */
  const pastasBase = () => D.pastas.map(p => ({ id: p.id, nome: p.nome, tipo: p.tipo, d: clone(p.d) }));
  function novoCenario(base) {
    return { id: "u" + Date.now().toString(36), nome: base.nome, desc: base.desc || "", pre: false, pastas: base.pastas ? clone(base.pastas) : pastasBase(),
      aloc: clone(base.aloc || {}), tit: clone(base.tit || {}), e2: clone(base.e2 || {}), lg: clone(base.lg || {}) };
  }
  const PRE = D.cenarios.map(c => Object.assign(novoCenario(c), { id: c.id, pre: true }));
  const S = { cen: null, modo: "min", preset: "disc", w: clone(PRESETS.disc.w), quorum: "abs", dif: { C: D.camara.dq["50"], S: D.senado.dq["50"] }, difRot: "mediana", ref: "",
    beta: { C: D.camara.beta, S: D.camara.beta }, gamma: 0, extra: 0.01, incert: 1, salvos: [], ed: null, sujo: false, cols: false };
  try { S.salvos = JSON.parse(localStorage.getItem("pe-coalizoes-cenarios") || "[]"); } catch (e) { S.salvos = []; }
  const persistir = () => { try { localStorage.setItem("pe-coalizoes-cenarios", JSON.stringify(S.salvos)); } catch (e) {} };
  /* ---------------- pesos ---------------- */
  function pesos(cen) {
    const ps = cen.pastas, w = S.w, ks = Object.keys(w).filter(k => w[k] > 0), sw = ks.reduce((a, k) => a + w[k], 0);
    const tot = {}; ks.forEach(k => tot[k] = ps.reduce((a, p) => a + (p.d[k] || 0), 0));
    const score = d => ks.length ? ks.reduce((a, k) => a + w[k] * (tot[k] ? (d[k] || 0) / tot[k] : 0), 0) / sw : 0;
    const itens = [];
    ps.forEach(p => itens.push({ id: p.id, nome: p.nome, grupo: p.tipo, w: ks.length ? score(p.d) : 1 / ps.length, part: cen.aloc[p.id] || TEC }));
    if (S.modo === "completo") {
      const idx = {}; itens.forEach(i => idx[i.id] = i);
      D.esc2.forEach(e => {
        const part = cen.e2[e.id] || SEGUE; if (part === SEGUE) return;
        if (e.orc && e.d) { let we = ks.length ? score(e.d) : 0.25 / ps.length; const pai = idx[e.pasta]; if (pai) { we = Math.min(we, pai.w * 0.9); pai.w -= we; }
          itens.push({ id: e.id, nome: e.nome, grupo: "esc2", w: we, part: part }); }
        else itens.push({ id: e.id, nome: e.nome, grupo: "esc2", w: S.extra, part: part });
      });
      D.legis.forEach(l => { const part = cen.lg[l.id]; if (part && part !== TEC) itens.push({ id: l.id, nome: l.nome, grupo: "legis", w: S.extra, part: part }); });
    }
    const soma = itens.reduce((a, i) => a + i.w, 0) || 1; itens.forEach(i => i.w /= soma);
    const porPart = {}, n = {}; itens.forEach(i => { porPart[i.part] = (porPart[i.part] || 0) + i.w; n[i.part] = (n[i.part] || 0) + 1; });
    return { itens: itens, porPart: porPart, n: n, mapa: Object.fromEntries(itens.map(i => [i.id, i.w])) };
  }
  const FEDS = {}; Object.keys(P).forEach(p => { if (P[p].fed) (FEDS[P[p].fed] = FEDS[P[p].fed] || []).push(p); });
  // um partido está na coalizão se tem pasta ou se o parceiro de federação tem (a federação atua como uma só bancada)
  function coalizao(pw) { const s = new Set(Object.keys(pw.porPart).filter(p => p !== TEC && P[p])); Array.from(s).forEach(p => { const f = P[p].fed; if (f) FEDS[f].forEach(q => s.add(q)); }); return s; }
  /* ---------------- assentos de cada Casa no cenário ---------------- */
  function assentos(casa, cen) {
    const out = [];
    if (casa === "C") {
      const C = D.camara, usados = {}, fora = new Set(Object.values(cen.tit).filter(v => v && v[0] === "C").map(v => +v.slice(2)));
      C.assentos.forEach((a, i) => {
        if (!fora.has(i)) { out.push({ uf: a[0], nome: a[1], p: a[2], th: a[3], pr: a[4], hist: a[5], i: i }); return; }
        const k = a[0] + "|" + a[6], fila = C.sup[k] || [], j = usados[k] || 0; usados[k] = j + 1;
        if (fila[j]) { const sp = fila[j][1], th = (C.thPU[sp] && C.thPU[sp][a[0]] != null) ? C.thPU[sp][a[0]] : a[3];
          out.push({ uf: a[0], nome: fila[j][0] + " (suplente de " + a[1] + ")", p: sp, th: th, pr: C.presP[sp] || 0.75, hist: 0, i: i, sup: true }); }
      });
    } else {
      const fora = new Set(Object.values(cen.tit).filter(v => v && v[0] === "S").map(v => +v.slice(2)));
      D.senado.assentos.forEach((a, i) => {
        const gov = a[13] === 1, lic = fora.has(i);
        if (!gov && !lic) out.push({ uf: a[0], nome: a[1], p: a[2], th: a[3], pr: a[4], hist: a[6], i: i, nota: a[14] });
        else if (gov && lic) out.push({ uf: a[0], nome: a[10] + " (2º suplente)", p: a[11], th: a[12], pr: 0.8, hist: 0, i: i, sup: true });
        else out.push({ uf: a[0], nome: a[7] + " (suplente de " + a[1] + ")", p: a[8], th: a[9], pr: 0.8, hist: 0, i: i, sup: true, nota: a[14] });
      });
    }
    return out;
  }
  /* ---------------- motor ---------------- */
  function calcula(casa, cen, d, pw) {
    pw = pw || pesos(cen); const dentro = coalizao(pw), C = casa === "C" ? D.camara : D.senado, beta = S.beta[casa], seats = assentos(casa, cen);
    const nPart = {}; seats.forEach(s => nPart[s.p] = (nPart[s.p] || 0) + 1);
    let cadCoal = 0, pesoCoal = 0; dentro.forEach(p => { cadCoal += nPart[p] || 0; pesoCoal += pw.porPart[p] || 0; });
    const delta = {};
    Object.keys(nPart).forEach(p => {
      let dl = beta * ((dentro.has(p) ? 1 : 0) - (D.c0[p] || 0));
      if (S.gamma && dentro.has(p) && cadCoal && pesoCoal && nPart[p]) { const r = (pw.porPart[p] / pesoCoal) / (nPart[p] / cadCoal); dl += S.gamma * Math.max(-1, Math.min(1, Math.log(Math.max(r, 0.05)))); }
      delta[p] = dl;
    });
    let sim = 0, nao = 0, vSim = 0, vNao = 0, vDif = 0, nominal = 0; const bp = {};
    seats.forEach(s => {
      const pi = sig(s.th + (delta[s.p] || 0) - d), a = s.pr, y = a * pi, n = a * (1 - pi), q = 2 * pi - 1;
      s.prob = pi; sim += y; nao += n; vSim += y * (1 - y); vNao += n * (1 - n); vDif += a - a * a * q * q;
      const b = bp[s.p] || (bp[s.p] = { n: 0, sim: 0, nao: 0, sens: 0, dentro: dentro.has(s.p) }); b.n++; b.sim += y; b.nao += n; b.sens += a * pi * (1 - pi);
      if (dentro.has(s.p)) nominal++;
    });
    let vCh = 0; Object.keys(bp).forEach(p => { const sg = Math.min(C.choque[p] != null ? C.choque[p] : C.choque._, 1.2) * S.incert; vCh += Math.pow(sg * bp[p].sens, 2); });
    return { casa: casa, total: seats.length, nominal: nominal, sim: sim, nao: nao, aus: seats.length - sim - nao, sdSim: Math.sqrt(vSim + vCh), sdNao: Math.sqrt(vNao + vCh), sdDif: Math.sqrt(vDif + 4 * vCh),
      bp: bp, seats: seats, dentro: dentro, delta: delta, nPart: nPart };
  }
  function chance(r, q) {
    const T = q[r.casa];
    if (q.tipo === "simples") return { p: Phi((r.sim - r.nao - 0.5) / r.sdDif), alvo: null, val: r.sim, sd: r.sdSim, rot: "sim" };
    if (q.tipo === "aprovar") return { p: Phi((r.sim - (T - 0.5)) / r.sdSim), alvo: T, val: r.sim, sd: r.sdSim, rot: "votos com o governo" };
    return { p: Phi(((T - 0.5) - r.nao) / r.sdNao), alvo: T, val: r.nao, sd: r.sdNao, rot: "votos contra o governo" };
  }
  function banzhaf(nPart, T) {
    const ps = Object.keys(nPart), out = {}; let tot = 0;
    ps.forEach(pi => {
      const dp = new Float64Array(T + 1); dp[0] = 1;
      ps.forEach(pj => { if (pj === pi) return; const w = nPart[pj]; for (let s = T; s >= w; s--) dp[s] += dp[s - w]; });
      let sw = 0; const lo = Math.max(0, T - nPart[pi]); for (let s = lo; s < T; s++) sw += dp[s];
      out[pi] = sw; tot += sw;
    });
    ps.forEach(p => out[p] = tot ? out[p] / tot : 0); return out;
  }
  function indicadores(cen, pw, rc) {
    const dentro = rc.dentro, ps = Array.from(dentro), n = rc.nPart, cad = ps.reduce((a, p) => a + (n[p] || 0), 0);
    const nItens = pw.itens.length, pesoPart = ps.reduce((a, p) => a + (pw.porPart[p] || 0), 0);
    let c1 = (pw.n[TEC] || 0) / nItens, c2 = pw.porPart[TEC] || 0;
    ps.forEach(p => { const s = cad ? (n[p] || 0) / cad : 0; c1 += Math.abs((pw.n[p] || 0) / nItens - s); c2 += Math.abs((pw.porPart[p] || 0) - s); });
    const ids = ps.map(p => P[p].ideo).filter(x => x != null), m = ids.reduce((a, b) => a + b, 0) / (ids.length || 1);
    const dp = Math.sqrt(ids.reduce((a, b) => a + (b - m) * (b - m), 0) / (ids.length || 1));
    const tot = rc.total, nep = 1 / Object.values(n).reduce((a, v) => a + Math.pow(v / tot, 2), 0);
    return { coal: (1 - c1 / 2) * 100, coalPond: (1 - c2 / 2) * 100, nPart: ps.length, cad: cad, ideoMin: ids.length ? Math.min.apply(null, ids) : null, ideoMax: ids.length ? Math.max.apply(null, ids) : null,
      ideoCv: m ? dp / m * 100 : 0, nep: nep, icn: nep * (100 - (n.PT || 0) / tot * 100) / 10, tecPeso: pw.porPart[TEC] || 0, pesoPart: pesoPart };
  }
  /* ---------------- distribuição automática ---------------- */
  function distribuir(cen, parts, criterio) {
    const pw0 = pesos(cen); let alvo = {};
    if (criterio === "fidelidade") { const tmp = clone(cen); tmp.aloc = {}; tmp.pastas.forEach(p => tmp.aloc[p.id] = TEC); parts.forEach((p, i) => tmp.aloc[tmp.pastas[i % tmp.pastas.length].id] = p);
      const r = calcula("C", tmp, S.dif.C, pesos(tmp)); parts.forEach(p => alvo[p] = r.bp[p] ? r.bp[p].sim : 0); }
    else { const n = {}; D.camara.assentos.forEach(a => n[a[2]] = (n[a[2]] || 0) + 1); parts.forEach(p => alvo[p] = n[p] || 0); }
    const st = parts.reduce((a, p) => a + alvo[p], 0) || 1; parts.forEach(p => alvo[p] /= st);
    const livres = cen.pastas.filter(p => p.tipo === "ministerio").sort((a, b) => pw0.mapa[b.id] - pw0.mapa[a.id]), wl = livres.reduce((a, p) => a + pw0.mapa[p.id], 0) || 1, dado = {}; parts.forEach(p => dado[p] = 0);
    livres.forEach(p => { let best = parts[0], bv = -1e9; parts.forEach(q => { const v = alvo[q] - dado[q]; if (v > bv) { bv = v; best = q; } }); cen.aloc[p.id] = best; dado[best] += pw0.mapa[p.id] / wl; });
  }
  /* cenário "pela fidelidade", montado no carregamento */
  (function () { const b = PRE.find(c => c.id === "noticiado"); if (!b) return; const c = Object.assign(novoCenario(b), { id: "fidelidade", pre: true, nome: "Repartição pela fidelidade",
    desc: "Mesmos partidos do desenho noticiado, mas os ministérios são repartidos na proporção dos votos que cada partido tende a entregar numa votação mediana, e não do tamanho da bancada. O núcleo da Presidência não entra na partilha." });
    const parts = Array.from(coalizao(pesos(b))); S.cen = c; distribuir(c, parts, "fidelidade"); PRE.push(c); })();
  /* ---------------- interface: simulador ---------------- */
  const todosCen = () => PRE.concat(S.salvos);
  const NOMES = { "UNIÃO": "União", REPUBLICANOS: "Republicanos", PODE: "Podemos", SOLIDARIEDADE: "Solidariedade", AVANTE: "Avante", NOVO: "Novo", REDE: "Rede", "MISSÃO": "Missão", "S/PART": "Sem partido" };
  const CURTOS = { REPUBLICANOS: "Rep.", PODE: "Pode", SOLIDARIEDADE: "SD", "S/PART": "s/ part." };
  const nomeP = p => NOMES[p] || p, curtoP = p => CURTOS[p] || NOMES[p] || p;
  const ALFA = Object.keys(P).filter(p => p !== "S/PART").sort((a, b) => nomeP(a).localeCompare(nomeP(b), "pt-BR"));
  const escuro = () => false;                 // o modelo A só tem versão clara
  // no tema escuro, clareia as cores muito fechadas (PL, PP, PCdoB) para que não sumam no fundo
  function corT(p) {
    const c = cor(p); if (!escuro()) return c;
    const n = parseInt(c.slice(1), 16), r = n >> 16, g = (n >> 8) & 255, b = n & 255, L = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255, k = Math.max(0, Math.min(0.5, (0.36 - L) * 1.9));
    return k ? "rgb(" + [r, g, b].map(v => Math.round(v + (255 - v) * k)).join(",") + ")" : c;
  }
  function optsPart(sel, extra) {
    let h = (extra || []).map(e => `<option value="${e[0]}"${sel === e[0] ? " selected" : ""}>${e[1]}</option>`).join("");
    h += `<option value="${TEC}"${sel === TEC ? " selected" : ""}>Sem partido</option>`;
    ALFA.forEach(p => h += `<option value="${p}"${sel === p ? " selected" : ""}>${nomeP(p)}</option>`); return h;
  }
  function selPart(id, sel, cls, extra, rot) {
    const vazio = sel === TEC || sel === SEGUE;
    return `<span class="co-pp${vazio ? " co-pp--vazio" : ""}"${vazio ? "" : ` style="--c:${corT(sel)}"`}><select data-${cls}="${id}" aria-label="Partido: ${esc(rot)}">${optsPart(sel, extra)}</select></span>`;
  }
  function listaParl() {
    let h = '<option value="">Nenhum parlamentar</option>';
    D.camara.assentos.forEach((a, i) => h += `<option value="C:${i}">Dep. ${esc(a[1])} (${a[2]}-${a[0]})</option>`);
    D.senado.assentos.forEach((a, i) => { if (a[13] !== 1) h += `<option value="S:${i}">Sen. ${esc(a[1])} (${a[2]}-${a[0]})</option>`; });
    return h;
  }
  let LISTA_PARL = null;
  function nomeParl(t) { const i = +t.slice(2), a = t[0] === "C" ? D.camara.assentos[i] : D.senado.assentos[i]; return a ? (t[0] === "C" ? "dep. " : "sen. ") + a[1] + " (" + a[2] + "-" + a[0] + ")" : ""; }
  function renderEsplanada() {
    const cen = S.cen, pw = pesos(cen), host = $("#coEsplanada"), ed = $("#coFormEd");
    $("#coEdHolder").appendChild(ed); ed.classList.remove("is-on");      // guarda o painel de edição antes de refazer a lista
    const wmax = Math.max.apply(null, pw.itens.map(i => i.w).concat([1e-9])); let h = "", total = 0;
    const peso = w => w == null ? '<div class="co-pr__peso">–</div>' : `<div class="co-pr__peso" title="Peso no total das pastas">${fmt(w * 100, 1)}%<i><b style="width:${Math.max(2, w / wmax * 100).toFixed(1)}%"></b></i></div>`;
    const grupo = (rot, n) => `<div class="co-grp"><span>${rot}<em>${n}</em></span><span class="co-grp__c n">Peso</span><span class="co-grp__c">Partido</span><span></span></div>`;
    [["ministerio", "Ministérios"], ["presidencia", "Presidência da República"], ["controle", "Controle e Banco Central"]].forEach((g, gi) => {
      const todas = cen.pastas.filter(p => p.tipo === g[0]).sort((a, b) => pw.mapa[b.id] - pw.mapa[a.id]); if (!todas.length) return; total += todas.length;
      if (!U.aberto && gi) return; const ps = U.aberto ? todas : todas.slice(0, U.topo);
      h += grupo(g[1], todas.length);
      ps.forEach(p => { const t = cen.tit[p.id];
        h += `<div class="co-pr" data-id="${p.id}"><div class="co-pr__nome">${esc(p.nome)}${t ? `<small>titular: ${esc(nomeParl(t))}</small>` : ""}</div>${peso(pw.mapa[p.id] || 0)}${selPart(p.id, cen.aloc[p.id] || TEC, "pasta", null, p.nome)}` +
          `<button class="co-pr__ed" type="button" data-ed="${p.id}" aria-label="Mais opções: ${esc(p.nome)}" title="Titular parlamentar, dividir, fundir ou remover">⋯</button></div>`; });
    });
    if (S.modo === "completo") total += D.esc2.length + D.legis.length;
    if (S.modo === "completo" && U.aberto) {
      h += grupo("Segundo escalão", D.esc2.length);
      D.esc2.forEach(e => { const part = cen.e2[e.id] || SEGUE;
        h += `<div class="co-pr" data-id="${e.id}"><div class="co-pr__nome">${esc(e.nome)}<small>${e.orc ? "com orçamento próprio" : "sem orçamento fiscal"}</small></div>${peso(pw.mapa[e.id])}${selPart(e.id, part, "e2", [[SEGUE, "Do ministro"]], e.nome)}<span></span></div>`; });
      h += grupo("Cargos no Legislativo", D.legis.length);
      D.legis.forEach(l => { const part = cen.lg[l.id] || TEC;
        h += `<div class="co-pr" data-id="${l.id}"><div class="co-pr__nome">${esc(l.nome)}</div>${peso(pw.mapa[l.id])}${selPart(l.id, part, "lg", null, l.nome)}<span></span></div>`; });
    }
    host.innerHTML = h;
    const resto = total - Math.min(U.topo, total), bm = $("#coMais"); bm.hidden = resto <= 0 && !U.aberto; bm.setAttribute("aria-expanded", U.aberto);
    bm.textContent = U.aberto ? "Mostrar só os " + U.topo + " maiores ministérios" : "Ver " + (resto === 1 ? "o outro cargo" : "os outros " + resto + " cargos");
    if (S.ed) { const row = host.querySelector('.co-pr[data-id="' + S.ed + '"]'); if (row) { row.classList.add("is-ed"); row.after(ed); ed.classList.add("is-on"); } else S.ed = null; }
  }
  /* veredito, régua e números de cada Casa */
  const Z80 = 1.2816;
  const nivel = p => p >= 0.75 ? "ok" : p >= 0.25 ? "mid" : "bad";
  const corChance = p => "co-" + nivel(p);
  const ico = d => `<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="${d}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  const ICO = { ok: ico("M3 7.4 5.8 10 11 4.4"), mid: ico("M3.2 7h7.6"), bad: ico("M4 4l6 6M10 4l-6 6") };

  /* ---------------- cada Casa: textos para qualquer tipo de votação e placa da cor da Casa ---------------- */
  const votosTxt = n => n + (n === 1 ? " voto" : " votos");
  const GLIFO = { C: '<svg width="21" height="15" viewBox="0 0 22 16" aria-hidden="true" style="flex:none"><path d="M1 3 A10 10 0 0 0 21 3 Z" fill="#fff"/></svg>',
    S: '<svg width="21" height="15" viewBox="0 0 22 16" aria-hidden="true" style="flex:none"><path d="M1 13 A10 10 0 0 1 21 13 Z" fill="#fff"/></svg>' };
  function dadosCasa(casa, r, q, c) {
    const N = r.total, v = Math.round(c.val), sim = Math.round(r.sim), nao = Math.round(r.nao), lo = Math.max(0, c.val - Z80 * c.sd), hi = Math.min(N, c.val + Z80 * c.sd), nv = nivel(c.p);
    const d = { casa: casa, nome: casa === "C" ? "Câmara" : "Senado", N: N, tipo: q.tipo, alvo: c.alvo, val: fmt(c.val), nivel: nv, p: pct(c.p), acao: q.tipo === "barrar" ? "barrar" : "aprovar",
      lo: fmt(lo), hi: fmt(hi), sim: fmt(r.sim), nao: fmt(r.nao), aus: fmt(r.aus), nominal: r.nominal };
    if (q.tipo === "aprovar") { const k = v - c.alvo; d.rotNum = "com o governo";
      d.saldo = k > 0 ? (k === 1 ? "Sobra 1 voto" : "Sobram " + k + " votos") : k < 0 ? (k === -1 ? "Falta 1 voto" : "Faltam " + (-k) + " votos") : "No limite do quórum";
      d.linha = votosTxt(v) + " com o governo. Precisa de " + c.alvo + "."; }
    else if (q.tipo === "barrar") { const k = c.alvo - v; d.rotNum = "contra o governo";
      d.saldo = k > 0 ? (k === 1 ? "Falta 1 voto à oposição" : "Faltam " + k + " votos à oposição") : k < 0 ? (k === -1 ? "Sobra 1 voto à oposição" : "Sobram " + (-k) + " votos à oposição") : "Oposição no limite do quórum";
      d.linha = votosTxt(v) + " contra o governo. A oposição precisa de " + c.alvo + "."; }
    else { const k = sim - nao; d.rotNum = "com o governo";
      d.saldo = k > 0 ? "Vantagem de " + votosTxt(k) : k < 0 ? "Desvantagem de " + votosTxt(-k) : "Empate";
      d.linha = sim + " a favor e " + nao + " contra. Basta ter mais sim do que não."; }
    d.stats = [["Faixa de 80%", d.lo + " a " + d.hi, "faixa"], q.tipo === "barrar" ? ["Com o governo", d.sim, "sim"] : ["Contra", d.nao, "nao"], ["Ausentes", d.aus, "aus"],
      ["Base nominal", `<span data-k="nominal">${r.nominal}</span> de ${N} <small>(${pct(r.nominal / N)})</small>`, ""]];
    return d;
  }
  function painelCasa(casa, r, q) {
    const el = $("#coCasa" + casa), c = chance(r, q), d = dadosCasa(casa, r, q, c); el.dataset.nivel = d.nivel;
    $(".placa", el).innerHTML = `<div class="placa__top"><div><div class="placa__nome">${GLIFO[casa]}${d.nome}</div><div class="placa__lin">${d.linha}</div></div>` +
      `<div class="placa__dir"><div class="placa__saldo" data-k="saldo">${d.saldo}</div><div class="placa__lin"><span data-k="chance">${d.p}</span> de chance de ${d.acao}</div></div></div>` +
      `<dl class="placa__nums">${d.stats.map(s => `<div><dt>${s[0]}</dt><dd${s[2] ? ` data-k="${s[2]}"` : ""}>${s[1]}</dd></div>`).join("")}</dl>`;
    hemiciclo(casa, r, q, c, d); return c;
  }
  function legenda(q) {
    const it = (svg, t) => `<span>${svg}${t}</span>`, arco = (cor, w) => `<svg width="26" height="12" viewBox="0 0 26 12" aria-hidden="true"><path d="M2 10 Q13 -2 24 10" fill="none" stroke="${cor}" stroke-width="${w}"${w < 3 ? ' stroke-linecap="round"' : ""}/></svg>`;
    return it('<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="5" fill="#101513"/></svg>', "vota com o governo") +
      it('<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="5" fill="#101513" fill-opacity=".22"/></svg>', "vota contra ou falta") +
      (q.tipo !== "barrar" ? it(arco("#0E6B45", 5), "votos esperados com o governo, com a faixa de 80% em linha fina") : "") +
      (q.tipo !== "aprovar" ? it(arco("#101513", 5), "votos esperados contra o governo" + (q.tipo === "barrar" ? ", com a faixa de 80% em linha fina" : "")) : "") +
      it(arco("#101513", 2), "base nominal da coalizão");
  }

  /* ---------------- hemiciclo (SVG) ---------------- */
  const CH = {};
  function tema() { return { txt: "#101513", mut: "#55605A", lin: "#D5D9D4", sup: "#fff" }; }
  function grafico(id, opt) {
    const el = document.getElementById(id); if (!el || !window.echarts) return;
    if (!CH[id]) CH[id] = echarts.init(el, null, { renderer: "canvas" });
    const t = tema(); opt.textStyle = { fontFamily: "Archivo, Arial, sans-serif", color: t.txt }; opt.animation = false;
    opt.tooltip = Object.assign({ backgroundColor: "#101513", borderWidth: 0, padding: [8, 12], textStyle: { color: "#fff", fontFamily: "Archivo, Arial, sans-serif", fontSize: 13 }, extraCssText: "border-radius:0;box-shadow:none" }, opt.tooltip || {});
    CH[id].setOption(opt, true);
  }
  const POS = {}, TIPS = { C: [], S: [] }, RIN = 0.44;       // RIN: raio da fileira interna, em fração do raio externo
  // cadeiras em fileiras concêntricas, da esquerda para a direita; raio em fração do raio externo
  function posicoes(N, linhas) {
    const k = N + ":" + linhas; if (POS[k]) return POS[k];
    const rs = []; for (let i = 0; i < linhas; i++) rs.push(RIN + (1 - RIN) * i / (linhas - 1));
    const soma = rs.reduce((a, b) => a + b, 0), ex = rs.map(r => N * r / soma), n = ex.map(Math.floor); let falta = N - n.reduce((a, b) => a + b, 0);
    ex.map((e, i) => [e - n[i], i]).sort((a, b) => b[0] - a[0]).slice(0, falta).forEach(x => n[x[1]]++);
    const pts = []; rs.forEach((r, i) => { for (let j = 0; j < n[i]; j++) pts.push({ a: Math.PI * (1 - (n[i] === 1 ? 0.5 : j / (n[i] - 1))), r: r }); });
    pts.sort((p, q) => q.a - p.a || q.r - p.r);
    return (POS[k] = { pts: pts, passo: Math.min((1 - RIN) / (linhas - 1), Math.PI * soma / N) });
  }
  // votos esperados de cada partido em números inteiros, somando o total arredondado da Casa
  function inteiros(r) {
    const ps = Object.keys(r.bp), o = {}, fr = (p, k) => r.bp[p][k] - Math.floor(r.bp[p][k]);
    ps.forEach(p => o[p] = { sim: Math.floor(r.bp[p].sim), nao: 0, aus: 0 });
    let falta = Math.round(r.sim) - ps.reduce((a, p) => a + o[p].sim, 0);
    ps.slice().sort((a, b) => fr(b, "sim") - fr(a, "sim")).forEach(p => { if (falta > 0 && o[p].sim < r.bp[p].n) { o[p].sim++; falta--; } });
    ps.forEach(p => o[p].nao = Math.min(Math.floor(r.bp[p].nao), r.bp[p].n - o[p].sim));
    falta = Math.round(r.nao) - ps.reduce((a, p) => a + o[p].nao, 0);
    ps.slice().sort((a, b) => fr(b, "nao") - fr(a, "nao")).forEach(p => { if (falta > 0 && o[p].sim + o[p].nao < r.bp[p].n) { o[p].nao++; falta--; } });
    ps.forEach(p => o[p].aus = r.bp[p].n - o[p].sim - o[p].nao);
    return o;
  }

  /* Hemiciclo de largura total. Sobre as cadeiras correm dois arcos na mesma escala delas: o grosso mostra os votos esperados
     (com a faixa de 80% em linha fina) e o fino, a base nominal. O traço que corta os dois é o quórum. */
  function hemiciclo(casa, r, q, c, d) {
    c = c || chance(r, q); d = d || dadosCasa(casa, r, q, c);
    const el = $("#coHemi" + casa), N = r.seats.length, L = posicoes(N, casa === "C" ? 12 : 5), pts = L.pts, larg = 600;
    const RO = (larg / 2 - 46) / (1 + 0.41 * L.passo), raio = 0.41 * L.passo * RO, RA = RO + raio + 5, cx = larg / 2, cy = RA + 36;
    const Rv = RA + 4, Rb = RA + 14.5, DR = 16;                 // arco dos votos, arco da base, afastamento dos rótulos
    const cw = el.clientWidth || 600, fs = cw < 400 ? 1.7 : cw < 520 ? 1.3 : 1;      // em tela estreita o desenho encolhe: as letras crescem para compensar
    const pol = (R, a) => (cx + R * Math.cos(a)).toFixed(1) + " " + (cy - R * Math.sin(a)).toFixed(1);
    const angV = v => Math.PI * (1 - Math.max(0, Math.min(N, v)) / N);
    const arco = (R, v0, v1) => `M${pol(R, angV(v0))} A${R.toFixed(1)} ${R.toFixed(1)} 0 0 1 ${pol(R, angV(v1))}`;            // a partir da esquerda
    const arcoD = (R, v0, v1) => `M${pol(R, angV(N - v0))} A${R.toFixed(1)} ${R.toFixed(1)} 0 0 0 ${pol(R, angV(N - v1))}`;   // a partir da direita
    const faixa = (v, sd) => [Math.max(0, v - Z80 * sd), Math.min(N, v + Z80 * sd)];
    let g = `<path class="trilho" d="${arco(Rv, 0, N)}"/>`;
    if (q.tipo !== "barrar") { const f = faixa(r.sim, r.sdSim);
      if (r.sim > 0.01) g += `<path class="votos votos--${casa}" d="${arco(Rv, 0, r.sim)}"/>`;
      g += `<path class="fio fio--dentro" d="${arco(Rv, f[0], r.sim)}"/><path class="fio fio--${casa}" d="${arco(Rv, r.sim, f[1])}"/>`; }
    if (q.tipo !== "aprovar") { const f = faixa(r.nao, r.sdNao);
      if (r.nao > 0.01) g += `<path class="votos contra" d="${arcoD(Rv, 0, r.nao)}"/>`;
      g += `<path class="fio fio--dentro" d="${arcoD(Rv, f[0], r.nao)}"/><path class="fio fio--contra" d="${arcoD(Rv, r.nao, f[1])}"/>`; }
    if (r.nominal) g += `<path class="base" d="${arco(Rb, 0, r.nominal)}"/>`;
    /* cadeiras: a coalizão primeiro; dentro de cada partido, de fora para dentro, quem mais vota com o governo */
    const taxa = p => r.bp[p].sim / r.bp[p].n;
    const ordem = Object.keys(r.bp).sort((a, b) => (r.dentro.has(b) - r.dentro.has(a)) || (taxa(b) - taxa(a)) || (a < b ? -1 : 1));
    const cont = inteiros(r), tips = TIPS[casa] = [], labs = []; let k0 = 0;
    ordem.forEach(p => {
      const n = r.bp[p].n, pos = pts.slice(k0, k0 + n), am = pos.reduce((a, b) => a + b.a, 0) / n, ct = cont[p]; k0 += n;
      pos.sort((a, b) => b.r - a.r || b.a - a.a);
      const mem = r.seats.filter(s => s.p === p).sort((a, b) => b.pr * b.prob - a.pr * a.prob), resto = mem.slice(ct.sim).sort((a, b) => a.pr - b.pr);
      const fila = mem.slice(0, ct.sim).map(s => [s, "s"]).concat(resto.slice(0, ct.aus).map(s => [s, "a"]), resto.slice(ct.aus).map(s => [s, "n"]));
      let h = "";
      fila.forEach((f, i) => { tips.push(f);
        h += `<circle class="${f[1]}" cx="${(cx + RO * pos[i].r * Math.cos(pos[i].a)).toFixed(1)}" cy="${(cy - RO * pos[i].r * Math.sin(pos[i].a)).toFixed(1)}" r="${raio.toFixed(2)}" data-i="${tips.length - 1}"/>`; });
      g += `<g class="co-hp" data-p="${p}" style="--c:${corT(p)}">${h}</g>`;
      if (n / N >= (fs > 1.5 ? 0.08 : 0.05)) labs.push({ a: am, l1: curtoP(p), l2: String(n), w: (Math.max(curtoP(p).length * 7.3, String(n).length * 6.8) + 2) * fs, h: 27 * fs });
    });
    /* marca do quórum: na escala do governo (da esquerda) ou da oposição (da direita) */
    let aT = null;
    if (c.alvo) { aT = angV(q.tipo === "aprovar" ? c.alvo : N - c.alvo); labs.push({ a: aT, w: 14, h: 30, fixo: true }); }
    const rc = l => RA + 9 + DR + (Math.abs(Math.cos(l.a)) * l.w + Math.abs(Math.sin(l.a)) * l.h) / 2, meia = l => (Math.abs(Math.sin(l.a)) * l.w + Math.abs(Math.cos(l.a)) * l.h) / 2 / rc(l) + 0.014;
    labs.sort((x, y) => y.a - x.a);
    for (let it = 0; it < 8; it++) for (let i = 1; i < labs.length; i++) { const A = labs[i - 1], B = labs[i], f = meia(A) + meia(B) - (A.a - B.a);
      if (f > 0) { if (A.fixo) B.a -= f; else if (B.fixo) A.a += f; else { A.a += f / 2; B.a -= f / 2; } } }
    let rot = "";
    labs.forEach(l => { if (l.fixo) return; l.a = Math.max(0.03, Math.min(Math.PI - 0.03, l.a)); const R = rc(l), x = (cx + R * Math.cos(l.a)).toFixed(1), y = cy - R * Math.sin(l.a);
      rot += `<text class="rot" x="${x}" y="${(y - 2).toFixed(1)}" text-anchor="middle">${esc(l.l1)}<tspan x="${x}" dy="${(13.5 * fs).toFixed(1)}">${l.l2}</tspan></text>`; });
    if (aT != null) {
      const t1 = q.tipo === "aprovar" ? "quórum" : "quórum da oposição", wq = ((t1.length + 1 + String(c.alvo).length) * 6.5 + 4) * fs;
      const ca = Math.abs(Math.cos(aT)), sa = Math.abs(Math.sin(aT)), meiaR = (ca * wq + sa * 12 * fs) / 2, Rq = RA + 9 + DR + (ca * 44 + sa * 27) * fs + 3 + meiaR;
      const qx = Math.max(-8 + wq / 2, Math.min(larg + 8 - wq / 2, cx + Rq * Math.cos(aT))), qy = cy - Rq * Math.sin(aT);
      g += `<path class="marca" d="M${pol(Rv - 4.6, aT)} L${pol(Rq - meiaR - 2, aT)}"/>`;
      rot += `<text class="qrot" x="${qx.toFixed(1)}" y="${(qy + 4 * fs).toFixed(1)}" text-anchor="middle"><tspan class="qrot__p">${t1} </tspan>${c.alvo}</text>`;
    }
    const nome = casa === "C" ? "da Câmara" : "do Senado", topo = Math.round(44 + (fs - 1) * 56);
    el.innerHTML = `<svg viewBox="-10 ${-topo} ${larg + 20} ${312 + topo}" role="img" style="--fs:${fs};--fn:${Math.min(fs, 1.5)}" aria-label="Hemiciclo ${nome}: ${fmt(r.sim)} votos esperados com o governo e ${fmt(r.nao)} contra, em ${N} cadeiras${c.alvo ? "; quórum de " + c.alvo : ""}; a coalizão tem ${r.nominal} cadeiras">` +
      g + rot + `<text class="num" x="${cx}" y="${cy - 17}" text-anchor="middle" data-k="val">${d.val}</text><text class="numrot" x="${cx}" y="${cy - 1}" text-anchor="middle">${d.rotNum}</text></svg>`;
    el.dataset.larg = cw;
  }

  /* destaque de um partido nos dois hemiciclos e dica de cada cadeira */
  function destacar(p) { $$(".co-hemi svg").forEach(s => { s.classList.toggle("hl", !!p); $$(".co-hp", s).forEach(x => x.classList.toggle("on", x.dataset.p === p)); }); }
  let TIP = null;
  function dica(e, casa) {
    const c = e.target.closest && e.target.closest("circle[data-i]");
    if (!c) { if (TIP) TIP.style.display = "none"; destacar(null); return; }
    const f = TIPS[casa][+c.dataset.i]; if (!f) return; const s = f[0], r = ULT[casa], b = r.bp[s.p], k = inteiros(r)[s.p];
    if (!TIP) { TIP = document.createElement("div"); TIP.className = "co-tip"; document.body.appendChild(TIP); }
    TIP.innerHTML = `<b>${esc(s.nome)}</b><br>${esc(nomeP(s.p))} · ${s.uf}${r.dentro.has(s.p) ? " · na coalizão" : ""}<br>Chance de votar com o governo: <b>${pct(s.prob)}</b><br>Presença esperada: ${pct(s.pr)}<br>` +
      `<span>${s.hist ? "Histórico próprio de votação" : "Estimado pelo partido e pela UF"}<br>${esc(nomeP(s.p))}: ${k.sim} de ${b.n} com o governo</span>`;
    TIP.style.display = "block"; const w = TIP.offsetWidth, h = TIP.offsetHeight;
    TIP.style.left = Math.max(8, Math.min(window.innerWidth - w - 8, e.clientX + 14)) + "px"; TIP.style.top = Math.max(8, e.clientY + 16 + h > window.innerHeight ? e.clientY - h - 12 : e.clientY + 16) + "px";
    destacar(s.p);
  }
  const ULT = { C: null, S: null, q: null };
  function frase(q, a, b) {
    const F = q.tipo === "barrar" ? { ok: "o governo tende a barrar", mid: "há disputa aberta", bad: "a oposição tende a alcançar o quórum" } : { ok: "tende a passar", mid: "há disputa aberta", bad: "faltam votos" };
    const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
    if (a === b) return cap(F[a]) + " nas duas Casas.";
    return cap(F[a]) + " na Câmara" + ((a === "ok" && b === "bad") || (a === "bad" && b === "ok") ? ", mas " : " e ") + F[b] + " no Senado.";
  }
  function renderResultado() {
    const cen = S.cen, pw = pesos(cen), q = QUORUNS[S.quorum], rC = calcula("C", cen, S.dif.C, pw), rS = calcula("S", cen, S.dif.S, pw);
    ULT.C = rC; ULT.S = rS; ULT.q = q;
    const cC = painelCasa("C", rC, q), cS = painelCasa("S", rS, q), ind = indicadores(cen, pw, rC), barrar = q.tipo === "barrar";
    const conj = barrar ? 1 - (1 - cC.p) * (1 - cS.p) : cC.p * cS.p;
    $("#coConj").innerHTML = `${frase(q, nivel(cC.p), nivel(cS.p))}<span><b class="${corChance(conj)}">${pct(conj)}</b> ${barrar ? "de chance de o governo barrar em ao menos uma das Casas. Para derrubar, a oposição precisa vencer nas duas" : "de chance de aprovar nas duas Casas, tratando-as como independentes"}.</span>`;
    const st = (rot, r, c) => `<a class="co-st co-st--${nivel(c.p)}" href="#coApoio" title="${rot}: ${fmt(c.val)} votos ${barrar ? "contra o governo" : "com o governo"}${c.alvo ? ", limite " + c.alvo : ""}; ${pct(c.p)} de chance de ${barrar ? "barrar" : "aprovar"}"><b>${rot}</b>${fmt(c.val)}<i>${c.alvo ? (barrar ? "contra, de " : "de ") + c.alvo : "× " + fmt(r.nao)}</i><em>${pct(c.p)}</em></a>`;
    $("#coStatus").innerHTML = st("Câmara", rC, cC) + st("Senado", rS, cS); $("#coLeg").innerHTML = legenda(q);
    $("#coInd").innerHTML = [
      ["Partidos na coalizão", ind.nPart, `${ind.cad} deputados e ${rS.nominal} senadores`],
      ["Coalescência", fmt(ind.coal), "equilíbrio entre pastas e cadeiras, pelo número de pastas (0 a 100)"],
      ["Coalescência ponderada", fmt(ind.coalPond), "a mesma conta, pelo peso das pastas"],
      ["Amplitude ideológica", ind.ideoMin == null ? "–" : fmt(ind.ideoMin, 1) + " a " + fmt(ind.ideoMax, 1), "na escala de 0 (esquerda) a 10 (direita)"],
      ["Pastas sem partido", pct(ind.tecPeso), "do peso total da Esplanada"],
      ["Necessidade de coalizão", fmt(ind.icn), `${fmt(ind.nep, 1)} partidos efetivos × cadeiras fora do PT`]
    ].map(i => `<div><dt>${i[0]}</dt><dd>${i[1]}<small>${i[2]}</small></dd></div>`).join("");
    // tabela de partidos
    const T = q.tipo === "simples" ? 257 : q.C, bz = banzhaf(rC.nPart, Math.min(T, 512));
    const parts = Object.keys(Object.assign({}, rC.nPart, rS.nPart)).sort((a, b) => (rC.dentro.has(b) - rC.dentro.has(a)) || ((rC.nPart[b] || 0) - (rC.nPart[a] || 0)));
    const votos = (b, d) => b.n ? `<span class="co-vt"><span class="co-mb"><i style="width:${(b.sim / b.n * 100).toFixed(0)}%"></i></span><b>${fmt(b.sim, d)}</b><span class="co-mini">de ${b.n}</span></span>` : '<span class="co-vt"><span></span><b>–</b><span></span></span>';
    const linha = p => {
      const b = rC.bp[p] || { n: 0, sim: 0 }, s = rS.bp[p] || { n: 0, sim: 0 }, den = rC.dentro.has(p), w = pw.porPart[p] || 0, sh = den && ind.cad ? b.n / ind.cad : null, wp = den && ind.pesoPart ? w / ind.pesoPart : null, dv = den ? (wp - sh) * 100 : null;
      return `<tr data-p="${p}"><td><span class="co-dot" style="background:${corT(p)}"></span> <b>${esc(nomeP(p))}</b></td><td>${votos(b, 0)}</td><td>${votos(s, 1)}</td>` +
        `<td class="n">${den ? fmt(w * 100, 1) + "%" : "–"}</td><td class="n ${dv == null ? "" : dv > 3 ? "co-mid" : dv < -3 ? "co-bad" : ""}">${dv == null ? "–" : ((dv > 0 ? "+" : "") + fmt(dv, 1)).replace("-", "−")}</td>` +
        `<td class="n co-x">${den ? fmt(sh * 100, 1) + "%" : "–"}</td><td class="n co-x">${den && w > 0.001 ? fmt(b.sim / (w * 100), 1) : "–"}</td><td class="n co-x">${fmt((bz[p] || 0) * 100, 1)}%</td></tr>`;
    };
    const den = parts.filter(p => rC.dentro.has(p)), fora = parts.filter(p => !rC.dentro.has(p)), nC = ps => ps.reduce((a, p) => a + (rC.nPart[p] || 0), 0), nS = ps => ps.reduce((a, p) => a + (rS.nPart[p] || 0), 0);
    const grp = (rot, ps) => ps.length ? `<tr class="grp"><td colspan="8">${rot}<em>${ps.length} ${ps.length === 1 ? "partido" : "partidos"} · ${nC(ps)} deputados · ${nS(ps)} senadores</em></td></tr>` + ps.map(linha).join("") : "";
    $("#coPartidos").innerHTML = `<table class="co-tbl${S.cols ? " is-full" : ""}"><thead><tr><th>Partido</th><th>Votos na Câmara</th><th>Votos no Senado</th><th class="n" title="Parcela do peso total das pastas">Peso das pastas</th>` +
      `<th class="n" title="Peso entre os partidos da coalizão menos a fatia das cadeiras da coalizão, em pontos percentuais">Desvio</th><th class="n co-x" title="Parcela das cadeiras da coalizão na Câmara">Cadeiras</th>` +
      `<th class="n co-x" title="Votos esperados na Câmara por ponto percentual de peso">Retorno</th><th class="n co-x" title="Índice de Banzhaf na Câmara para o quórum escolhido">Poder</th></tr></thead><tbody>${grp("Na coalizão", den)}${grp("Fora da coalizão", fora)}</tbody></table>`;
    $("#coPartNota").innerHTML = "<b>Votos</b>: votos esperados com o governo, sobre o tamanho da bancada. <b>Peso das pastas</b>: fatia do peso total da Esplanada. <b>Desvio</b>: quanto o partido recebe a mais (+) ou a menos (−) do que a sua fatia das cadeiras da coalizão, em pontos percentuais." +
      (S.cols ? " <b>Cadeiras</b>: fatia das cadeiras da coalizão na Câmara. <b>Retorno</b>: votos esperados na Câmara por ponto de peso. <b>Poder</b>: frequência com que o partido decide uma votação (índice de Banzhaf) no quórum escolhido." : "");
  }
  function render() {
    renderEsplanada(); renderResultado(); const c = S.cen;
    $("#coCenDesc").textContent = c.desc || ""; $("#coFixaCen").textContent = c.nome; marcaSeletor(); $("#coCenNome").textContent = c.pre ? "" : c.nome; $("#coSujo").hidden = !(S.sujo || (!c.pre && !S.salvos.find(x => x.id === c.id)));
  }
  function renderCenSel() {
    let h = '<optgroup label="Cenários prontos">' + PRE.map(c => `<option value="${c.id}">${esc(c.nome)}</option>`).join("") + "</optgroup>";
    if (S.salvos.length) h += '<optgroup label="Seus cenários">' + S.salvos.map(c => `<option value="${c.id}">${esc(c.nome)}</option>`).join("") + "</optgroup>";
    $("#coCenSel").innerHTML = h; $("#coCenSel").value = S.cen.origem || S.cen.id; ajusta($("#coCenSel"));
  }
  function carregar(id) { const c = todosCen().find(x => x.id === id); if (!c) return; S.cen = clone(c); S.cen.origem = c.id; S.sujo = false; S.ed = null; render(); renderCenSel(); }
  function salvarComo(nome) {
    const c = clone(S.cen); delete c.origem; c.pre = false; c.nome = nome; c.id = "u" + Date.now().toString(36); S.salvos.push(c); persistir(); S.cen = clone(c); S.cen.origem = c.id; S.sujo = false; renderCenSel(); render(); renderComparar();
  }
  function salvar() {
    if (S.cen.pre || !S.salvos.find(c => c.id === S.cen.id)) { abrirForm("coFormSalvar", true); $("#coNomeNovo").value = S.cen.pre ? S.cen.nome + " (variação)" : S.cen.nome; $("#coNomeNovo").focus(); return; }
    const i = S.salvos.findIndex(c => c.id === S.cen.id); const c = clone(S.cen); delete c.origem; S.salvos[i] = c; persistir(); S.sujo = false; render(); renderComparar(); aviso("Cenário salvo neste navegador.");
  }
  function aviso(t) { const el = $("#coAviso"); el.textContent = t; el.style.display = "block"; clearTimeout(aviso.t); aviso.t = setTimeout(() => el.style.display = "none", 3500); }
  const BOTAO_FORM = { coFormDist: "coBtnDist", coFormNova: "coBtnNovaPasta", coFormPesos: "coBtnPesos" };
  function abrirForm(id, manter) {
    $$(".co-form").forEach(f => f.classList.toggle("is-on", f.id === id && (manter || !f.classList.contains("is-on"))));
    Object.keys(BOTAO_FORM).forEach(k => $("#" + BOTAO_FORM[k]).setAttribute("aria-expanded", $("#" + k).classList.contains("is-on")));
    if (BOTAO_FORM[id]) $(".co-esp__corpo").scrollTop = 0;
  }
  /* edição de pasta: o painel abre logo abaixo da linha */
  function editar(id) {
    const cen = S.cen, p = cen.pastas.find(x => x.id === id); if (!p) return;
    if (S.ed === id) { fecharEd(); return; }
    if (!LISTA_PARL) LISTA_PARL = listaParl();
    const outros = cen.pastas.filter(x => x.id !== id && x.tipo === p.tipo).map(x => `<option value="${x.id}">${esc(x.nome)}</option>`).join("");
    $("#coEdTit").textContent = p.nome; const f = $("#coFormEd"); f.dataset.id = id;
    $("#coEdParl").innerHTML = LISTA_PARL; $("#coEdParl").value = cen.tit[id] || ""; $("#coEdFundir").innerHTML = '<option value="">Escolha a pasta</option>' + outros; $("#coEdNome").value = ""; $("#coEdPct").value = 30;
    S.ed = id; renderEsplanada(); f.scrollIntoView({ block: "nearest" });
  }
  function fecharEd() { S.ed = null; renderEsplanada(); }
  function marcaProprio() { S.sujo = true; if (S.cen.pre) { S.cen.pre = false; S.cen.desc = "Variação criada a partir de “" + S.cen.nome + "”."; S.cen.nome = S.cen.nome + " (variação)"; S.cen.id = "tmp"; } }
  /* ---------------- comparar ---------------- */
  function renderComparar() {
    const q = QUORUNS[S.quorum], guard = S.cen; let h = "", linhas = [];
    todosCen().concat(guard.pre === false && !S.salvos.find(c => c.id === guard.id) ? [Object.assign(clone(guard), { nome: guard.nome + " (em edição)" })] : []).forEach(c => {
      const pw = pesos(c), rC = calcula("C", c, S.dif.C, pw), rS = calcula("S", c, S.dif.S, pw), i = indicadores(c, pw, rC), cC = chance(rC, q), cS = chance(rS, q);
      linhas.push({ nome: c.nome, rC: rC, rS: rS, cC: cC, cS: cS });
      h += `<tr><td><b>${esc(c.nome)}</b></td><td class="n">${i.nPart}</td><td class="n">${rC.nominal}</td><td class="n">${rS.nominal}</td><td class="n">${fmt(rC.sim)} <span class="co-mini">±${fmt(1.2816 * rC.sdSim)}</span></td>
        <td class="n ${corChance(cC.p)}">${pct(cC.p)}</td><td class="n">${fmt(rS.sim, 1)} <span class="co-mini">±${fmt(1.2816 * rS.sdSim, 1)}</span></td><td class="n ${corChance(cS.p)}">${pct(cS.p)}</td><td class="n">${fmt(i.coal)}</td><td class="n">${fmt(i.coalPond)}</td><td class="n">${i.ideoMin == null ? "–" : fmt(i.ideoMax - i.ideoMin, 1)}</td></tr>`;
    });
    $("#coCompTab").innerHTML = `<table class="co-tbl"><thead><tr><th>Cenário</th><th class="n">Partidos</th><th class="n">Base Câm.</th><th class="n">Base Sen.</th><th class="n">Votos Câm.</th><th class="n">Chance Câm.</th><th class="n">Votos Sen.</th><th class="n">Chance Sen.</th><th class="n">Coalesc.</th><th class="n">Coal. pond.</th><th class="n">Amplitude</th></tr></thead><tbody>${h}</tbody></table>`;
    $("#coCompRot").textContent = q.rot + " · dificuldade: " + S.difRot;
    const t = tema(), nomes = linhas.map(l => l.nome), alvo = q.tipo === "simples" ? null : q.C, val = l => q.tipo === "barrar" ? l.rC.nao : l.rC.sim, sd = l => q.tipo === "barrar" ? l.rC.sdNao : l.rC.sdSim;
    grafico("coCompGraf", { grid: { left: 190, right: 40, top: 16, bottom: 36 }, tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      xAxis: { type: "value", min: v => Math.floor((Math.min(v.min, alvo || v.min) - 20) / 30) * 30, max: v => Math.ceil((Math.max(v.max, alvo || v.max) + 20) / 30) * 30, interval: 30, axisLabel: { color: t.mut }, splitLine: { lineStyle: { color: t.lin } }, name: (q.tipo === "barrar" ? "votos contra o governo" : "votos com o governo") + " na Câmara", nameLocation: "middle", nameGap: 24, nameTextStyle: { color: t.mut } },
      yAxis: { type: "category", data: nomes, inverse: true, axisLabel: { color: t.txt, width: 170, overflow: "truncate" }, axisLine: { lineStyle: { color: t.lin } } },
      series: [{ type: "custom", data: linhas.map((l, i) => [val(l) - 1.2816 * sd(l), val(l) + 1.2816 * sd(l), i, val(l)]), encode: { x: [0, 1, 3], y: 2 },
        renderItem: (p, api) => { const y = api.coord([0, api.value(2)])[1], x0 = api.coord([api.value(0), 0])[0], x1 = api.coord([api.value(1), 0])[0], xm = api.coord([api.value(3), 0])[0];
          return { type: "group", children: [{ type: "rect", shape: { x: x0, y: y - 5, width: x1 - x0, height: 10 }, style: { fill: "#0E6B45", opacity: 0.28 } }, { type: "rect", shape: { x: xm - 2, y: y - 9, width: 4, height: 18 }, style: { fill: "#0E6B45" } },
            { type: "text", style: { text: Math.round(api.value(3)), x: x1 + 6, y: y - 6, fill: t.txt, font: "700 13px Archivo, Arial, sans-serif" } }] }; },
        markLine: alvo ? { symbol: "none", silent: true, lineStyle: { color: t.txt, type: "dashed" }, label: { formatter: String(alvo), color: t.txt }, data: [{ xAxis: alvo }] } : undefined }] });
  }
  /* ---------------- histórico ---------------- */
  const MAND = ["FHC 1", "FHC 2", "Lula 1", "Lula 2", "Dilma 1", "Dilma 2", "Temer", "Bolsonaro", "Lula 3"];
  let casaHist = "camara";
  /* ---------------- quanto vale entrar no ministério: distância entre partidos × mudança do mesmo partido ---------------- */
  const sinal = (v, d) => (v > 0 ? "+" : v < 0 ? "−" : "") + fmt(Math.abs(v), d);
  function efeitoMin(E) {
    if (!E || !E.length || !$("#coEfFig")) return;
    const e = E[0], a = e.media_fora, b = e.media_no_ministerio, be = e.beta_pp, c = a + be, sen = x => /^Senado/.test(x.amostra);
    const per = x => { const m = /(\d{4})–(\d{4})/.exec(x.amostra); return m ? "de " + m[1] + " a " + m[2] : "em " + x.amostra.replace(/^[^,]+,\s*/, ""); };
    const pts = v => Math.round(Math.abs(v) * 10) / 10 < 2 ? "ponto" : "pontos", L = v => Math.max(0, Math.min(100, v)).toFixed(2) + "%";
    $("#coEfLide").innerHTML = `Ganhar uma pasta ${Math.abs(be) < 8 ? "muda pouco" : "muda"} o voto de um partido: <b>${sinal(be, 1)} ${pts(be)}</b>, em média.`;
    $("#coEfSub").textContent = `${sen(e) ? "No Senado" : "Na Câmara"}, ${per(e)}, os partidos com ministério acompanharam o governo em ${fmt(b, 1)}% dos votos, e os partidos sem ministério, em ${fmt(a, 1)}%. A distância é de ${fmt(b - a)} pontos, mas a pasta explica só uma parte pequena dela. O desenho separa as duas coisas.`;
    const fig = $("#coEfFig");
    fig.setAttribute("aria-label", `Distância entre partidos com e sem pasta: ${fmt(b - a)} pontos. Mudança do mesmo partido ao ganhar a pasta: ${sinal(be, 1)} ${pts(be)}, com margem de ${sinal(e.ic95[0], 1)} a ${sinal(e.ic95[1], 1)}.`);
    fig.innerHTML =
      `<div class="efm__row"><div class="efm__rot"><b>Partidos diferentes</b><span>quem tem pasta e quem não tem</span></div>` +
      `<div class="efm__tr"><i class="efm__seg" style="left:${L(a)};width:${L(b - a)}"></i><i class="efm__dot" style="left:${L(a)}"></i><i class="efm__dot" style="left:${L(b)}"></i>` +
      `<span class="efm__pt" style="left:${L(a)}"><b>${fmt(a, 1)}%</b>sem pasta</span><span class="efm__pt" style="left:${L(b)}"><b>${fmt(b, 1)}%</b>com pasta</span></div>` +
      `<div class="efm__num"><b>${fmt(b - a)} pontos</b><span>de distância entre os dois grupos</span></div></div>` +
      `<div class="efm__row"><div class="efm__rot"><b>O mesmo partido</b><span>antes e depois de ganhar ou perder a pasta</span></div>` +
      `<div class="efm__tr"><i class="efm__seg efm__seg--g" style="left:${L(Math.min(a, c))};width:${L(Math.abs(be))}"></i><i class="efm__mg" style="left:${L(a + e.ic95[0])};width:${L(e.ic95[1] - e.ic95[0])}"></i>` +
      `<span class="efm__pt" style="left:${L((a + c) / 2)}"><b>${fmt(a, 1)}% → ${fmt(c, 1)}%</b>ao ganhar a pasta</span><span class="efm__mgr" style="left:${L(a + (e.ic95[0] + e.ic95[1]) / 2)}">margem de erro</span></div>` +
      `<div class="efm__num"><b>${sinal(be, 1)} ${pts(be)}</b><span>margem de erro: ${sinal(e.ic95[0], 1)} a ${sinal(e.ic95[1], 1)}</span></div></div>` +
      `<div class="efm__row efm__row--eixo"><div></div><div class="efm__eixo"><span style="left:0">0%</span><span style="left:50%">50% dos votos com o governo</span><span style="left:100%">100%</span></div><div></div></div>`;
    /* tabela dos recortes, com o efeito e a margem desenhados na mesma escala */
    const lo = Math.floor(Math.min.apply(null, E.map(x => x.ic95[0]))) - 1, hi = Math.ceil(Math.max.apply(null, E.map(x => x.ic95[1]))) + 1, W = 190, X = v => ((v - lo) / (hi - lo) * W).toFixed(1);
    const mini = x => `<svg class="efm__mini efm__mini--${sen(x) ? "S" : "C"}" viewBox="0 0 ${W} 22" width="${W}" height="22" role="img" aria-label="Efeito de ${sinal(x.beta_pp, 1)}, margem de ${sinal(x.ic95[0], 1)} a ${sinal(x.ic95[1], 1)}"><line class="z" x1="${X(0)}" y1="0" x2="${X(0)}" y2="22"/><line class="m" x1="${X(x.ic95[0])}" y1="11" x2="${X(x.ic95[1])}" y2="11"/><circle cx="${X(x.beta_pp)}" cy="11" r="5"/></svg>`;
    let eixo = ""; for (let v = Math.ceil(lo / 5) * 5; v <= hi; v += 5) eixo += `<text x="${X(v)}" y="11" text-anchor="middle">${v ? sinal(v) : "0"}</text>`;
    $("#coHEf").innerHTML = `<table class="co-tbl efm__tbl"><thead><tr><th class="efm__g"></th><th class="efm__g n" colspan="3">Partidos diferentes</th><th class="efm__g efm__d" colspan="4">O mesmo partido, com e sem pasta</th></tr>` +
      `<tr><th>Recorte</th><th class="n efm__x">Sem pasta</th><th class="n efm__x">Com pasta</th><th class="n">Distância</th><th class="n efm__d">Efeito de entrar<small class="efm__m2">e margem de erro</small></th><th class="efm__x"><svg class="efm__mini" viewBox="0 0 ${W} 14" width="${W}" height="14" aria-hidden="true">${eixo}</svg></th><th class="n efm__x">Margem de erro</th><th class="n">Trocas observadas</th></tr></thead><tbody>` +
      E.map(x => `<tr><td>${esc(x.amostra)}</td><td class="n efm__x">${fmt(x.media_fora, 1)}%</td><td class="n efm__x">${fmt(x.media_no_ministerio, 1)}%</td><td class="n">${fmt(x.media_no_ministerio - x.media_fora, 1)}</td>` +
        `<td class="n efm__d"><b>${sinal(x.beta_pp, 1)}</b><small class="efm__m2">${sinal(x.ic95[0], 1)} a ${sinal(x.ic95[1], 1)}</small></td><td class="efm__x">${mini(x)}</td><td class="n efm__x">${sinal(x.ic95[0], 1)} a ${sinal(x.ic95[1], 1)}</td><td class="n">${x.partido_mandato_com_mudanca}</td></tr>`).join("") + "</tbody></table>";
    const ds = E.map(x => x.media_no_ministerio - x.media_fora), bs = E.map(x => x.beta_pp), zeros = E.filter(x => x.ic95[0] <= 0 && x.ic95[1] >= 0).length;
    $("#coEfTabSub").textContent = `A primeira linha é o recorte do desenho. Nos ${E.length} recortes, a distância entre partidos vai de ${fmt(Math.min.apply(null, ds))} a ${fmt(Math.max.apply(null, ds))} pontos, e o efeito de entrar, de ${sinal(Math.min.apply(null, bs), 1)} a ${sinal(Math.max.apply(null, bs), 1)}. ` +
      (zeros === E.length ? "Em todos, a margem de erro passa pelo zero: os dados não permitem afirmar que o efeito existe; mostram que, se existe, é pequeno." : `Em ${zeros} deles, a margem de erro passa pelo zero.`) +
      " No traço de cada linha, o ponto é o efeito, a linha é a margem de erro e a tracejada marca o zero.";
    $("#coEfMet").textContent = `Cada linha da base é um partido numa votação nominal contestada em que o governo tomou posição: ${fmt(e.n_partido_votacao)} linhas e ${fmt(e.n_partido_mandato)} pares de partido e mandato ${sen(e) ? "no Senado" : "na Câmara"} ${per(e)}. Mede-se a parcela dos votos do partido que acompanhou o governo. O efeito sai de uma regressão com efeitos fixos de partido em cada mandato e de votação, ponderada pelo número de votos do partido. Na prática, o primeiro efeito fixo faz a comparação ser sempre do partido com ele mesmo, e o segundo desconta o fato de umas votações serem mais fáceis do que outras. A margem usa erros agrupados por partido e mandato. Entram os partidos com ao menos três votos na votação; o partido do presidente fica de fora.`;
  }
  function renderHistorico() {
    const H = D.hist, t = tema(), eixo = { axisLabel: { color: t.mut }, axisLine: { lineStyle: { color: t.lin } }, splitLine: { lineStyle: { color: t.lin } } };
    const co = H.coalizoes, fimSerie = co[co.length - 1].fim;
    const passo = k => co.map(c => [c.inicio, c[k]]).concat([[fimSerie, co[co.length - 1][k]]]);
    const areas = MAND.map((m, i) => { const xs = co.filter(c => c.mandato === m); return [{ xAxis: xs[0].inicio, name: m, itemStyle: { color: i % 2 ? "rgba(128,128,128,0.07)" : "rgba(128,128,128,0)" } }, { xAxis: xs[xs.length - 1].fim }]; });
    grafico("coH1", { grid: { left: 44, right: 40, top: 56, bottom: 28 }, legend: { top: 0, textStyle: { color: t.txt } }, tooltip: { trigger: "axis", valueFormatter: v => fmt(v, 1) + "%" },
      xAxis: Object.assign({ type: "time" }, eixo), yAxis: Object.assign({ type: "value", min: 0, max: 100, axisLabel: { color: t.mut, formatter: "{value}%" } }, { splitLine: eixo.splitLine }),
      series: [{ name: "Câmara", type: "line", step: "end", showSymbol: false, data: passo("cadeiras_camara_pct"), lineStyle: { width: 2.5 }, color: "#0E6B45",
        markArea: { silent: true, label: { color: t.mut, fontSize: 10.5 }, data: areas }, markLine: { symbol: "none", silent: true, lineStyle: { color: t.mut, type: "dashed" }, label: { color: t.mut, formatter: "{c}%" }, data: [{ yAxis: 50 }, { yAxis: 60 }] } },
        { name: "Senado", type: "line", step: "end", showSymbol: false, data: passo("cadeiras_senado_pct"), lineStyle: { width: 2.5 }, color: "#1B4B9B" }] });
    // governismo
    const g = casaHist === "camara" ? H.gov_camara : H.gov_senado, tot = {}; g.forEach(r => tot[r[1]] = (tot[r[1]] || 0) + r[4]);
    const ps = Object.keys(tot).sort((a, b) => tot[b] - tot[a]).slice(0, 18), media = {}; ps.forEach(p => { const xs = g.filter(r => r[1] === p && (r[0] === "Lula 1" || r[0] === "Lula 2" || r[0] === "Lula 3")); media[p] = xs.length ? xs.reduce((a, r) => a + r[2], 0) / xs.length : 50; });
    ps.sort((a, b) => media[a] - media[b]);
    grafico("coH2", { grid: { left: 110, right: 16, top: 28, bottom: 46 }, tooltip: { position: "top", formatter: p => `<b>${ps[p.value[1]]}</b> · ${MAND[p.value[0]]}<br>Com o governo: <b>${fmt(p.value[2], 1)}%</b><br>${p.data.gab >= 50 ? "no ministério" : "fora do ministério"} · bancada média ${fmt(p.data.b)}` },
      xAxis: { type: "category", data: MAND, position: "top", axisLabel: { color: t.txt, interval: 0 }, axisLine: { show: false }, axisTick: { show: false } }, yAxis: { type: "category", data: ps, axisLabel: { color: t.txt }, axisLine: { show: false }, axisTick: { show: false } },
      visualMap: { min: 0, max: 100, orient: "horizontal", left: "center", bottom: 0, itemWidth: 12, itemHeight: 220, text: ["vota com o governo", "vota contra"], textStyle: { color: t.mut }, inRange: { color: casaHist === "camara" ? ["#D9705E", "#EDB5A8", "#F4F5F2", "#A6D0BA", "#4FA27A"] : ["#D9705E", "#EDB5A8", "#F4F5F2", "#A9BDE2", "#5B82C4"] } },
      series: [{ type: "heatmap", data: g.filter(r => ps.indexOf(r[1]) >= 0).map(r => ({ value: [MAND.indexOf(r[0]), ps.indexOf(r[1]), r[2]], gab: r[3], b: r[4], itemStyle: { borderColor: r[3] >= 50 ? t.txt : t.sup, borderWidth: r[3] >= 50 ? 1.5 : 1 } })),
        label: { show: true, formatter: p => Math.round(p.value[2]), color: "#111", fontSize: 11 } }] });
    // sucesso
    const su = H.sucesso.filter(r => r[0] === casaHist && r[2] >= 8);
    grafico("coH3", { grid: { left: 44, right: 16, top: 34, bottom: 28 }, legend: { top: 0, textStyle: { color: t.txt } }, tooltip: { trigger: "axis", valueFormatter: v => fmt(v, 1) + "%" },
      xAxis: Object.assign({ type: "category", data: su.map(r => r[1]) }, eixo), yAxis: { type: "value", min: 40, max: 100, axisLabel: { color: t.mut, formatter: "{value}%" }, splitLine: eixo.splitLine },
      series: [{ name: "Vitórias do governo nas votações contestadas", type: "line", data: su.map(r => r[3]), color: "#101513", symbolSize: 5 }, { name: "Apoio médio (votos com o governo)", type: "line", data: su.map(r => r[4]), color: casaHist === "camara" ? "#0E6B45" : "#1B4B9B", symbolSize: 5 }] });
    // pastas por partido
    const anos = Array.from(new Set(H.gabinete.map(r => r[0]))).sort(), tp = {}; H.gabinete.forEach(r => tp[r[1]] = (tp[r[1]] || 0) + r[2]);
    const top = Object.keys(tp).filter(p => p !== "sem partido").sort((a, b) => tp[b] - tp[a]).slice(0, 11), CG = { DEM: "#1e88e5", PTB: "#6d4c41", CIDADANIA: "#ec407a" };
    const serie = (p, fn) => ({ name: p, type: "bar", stack: "a", barCategoryGap: "12%", color: p === "sem partido" ? "#bdbdbd" : p === "outros" ? "#757575" : (P[p] ? cor(p) : CG[p] || "#8d6e63"), data: anos.map(a => H.gabinete.filter(r => r[0] === a && fn(r[1])).reduce((s, r) => s + r[2], 0)) });
    grafico("coH4", { grid: { left: 36, right: 16, top: 56, bottom: 28 }, legend: { top: 0, textStyle: { color: t.txt }, type: "scroll" }, tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      xAxis: Object.assign({ type: "category", data: anos }, eixo), yAxis: Object.assign({ type: "value" }, eixo),
      series: top.map(p => serie(p, x => x === p)).concat([serie("outros", x => x !== "sem partido" && top.indexOf(x) < 0), serie("sem partido", x => x === "sem partido")]) });
    // orçamento
    const NO = { "36000": "Saúde", "26000": "Educação", "39000": "Transportes", "56000": "Cidades", "52000": "Defesa", "53000": "Integração", "55000": "Desenv. Social", "24000": "Ciência e Tecnologia", "22000": "Agricultura", "25000": "Fazenda" };
    grafico("coH5", { color: ["#101513", "#0E6B45", "#1B4B9B", "#B3261E", "#C28A00", "#6B4FA0", "#2A8C9A", "#C0562B", "#7A8A2E", "#8A4A6B"], grid: { left: 44, right: 16, top: 56, bottom: 28 }, legend: { top: 0, textStyle: { color: t.txt }, type: "scroll" }, tooltip: { trigger: "axis", valueFormatter: v => fmt(v, 1) + "%" },
      xAxis: Object.assign({ type: "category", data: Array.from({ length: 27 }, (_, i) => 2000 + i) }, eixo), yAxis: { type: "value", axisLabel: { color: t.mut, formatter: "{value}%" }, splitLine: eixo.splitLine },
      series: Object.keys(H.orc).map(o => ({ name: NO[o] || o, type: "line", showSymbol: false, data: Array.from({ length: 27 }, (_, i) => { const r = H.orc[o].find(x => x[0] === 2000 + i); return r ? r[1] : null; }) })) });
    // tabelas
    efeitoMin(H.efeito);
    $("#coHCo").innerHTML = `<table class="co-tbl"><thead><tr><th>Início</th><th>Mandato</th><th>Partidos com pasta</th><th class="n">Pastas</th><th class="n">Sem partido</th><th class="n">Câmara</th><th class="n">Senado</th><th class="n">Coalesc.</th><th class="n">Necess.</th></tr></thead><tbody>` +
      co.map(c => `<tr><td class="n">${c.inicio.split("-").reverse().join("/")}</td><td>${c.mandato}</td><td class="co-mini">${esc(c.partidos)}</td><td class="n">${c.n_pastas}</td><td class="n">${fmt(c.sem_partido_pct)}%</td><td class="n">${fmt(c.cadeiras_camara_pct, 1)}%</td><td class="n">${fmt(c.cadeiras_senado_pct, 1)}%</td><td class="n">${fmt(c.coalescencia_camara)}</td><td class="n">${fmt(c.necessidade_coalizao)}</td></tr>`).join("") + "</tbody></table>";
    const l3 = casaHist === "camara" ? H.lula3_camara : H.lula3_senado;
    $("#coHL3").innerHTML = `<table class="co-tbl"><thead><tr><th>Partido</th><th class="n">Parlamentares</th><th class="n">Com o governo</th><th class="n">Presença</th></tr></thead><tbody>` + l3.filter(r => r[1] >= 2).map(r => `<tr><td><span class="co-dot" style="background:${cor(r[0])}"></span> ${r[0]}</td><td class="n">${r[1]}</td><td class="n">${fmt(r[2], 1)}%</td><td class="n">${r[4]}%</td></tr>`).join("") + "</tbody></table>";
  }
  /* ---------------- controles ---------------- */
  function renderControles() {
    $("#coQuorum").innerHTML = Object.keys(QUORUNS).map(k => `<option value="${k}">${QUORUNS[k].rot}</option>`).join(""); $("#coQuorum").value = S.quorum;
    let h = '<optgroup label="Nível de dificuldade (votações contestadas de 2023 a 2026)"><option value="q25">Fácil: quartil mais favorável</option><option value="q50" selected>Mediana</option><option value="q75">Difícil: quartil mais adverso</option><option value="q90">Muito difícil: décimo mais adverso</option></optgroup><optgroup label="Como uma votação da Câmara">';
    D.camara.ref.forEach(r => h += `<option value="rC:${r.id}">${esc(r.rot)} (${r.sim}×${r.nao})</option>`);
    h += '</optgroup><optgroup label="Como uma votação do Senado">'; D.senado.ref.forEach(r => h += `<option value="rS:${r.id}">${esc(r.rot)} (${r.sim}×${r.nao})</option>`); h += "</optgroup>";
    $("#coDif").innerHTML = h;
    $("#coPreset").innerHTML = Object.keys(PRESETS).map(k => `<option value="${k}">${PRESETS[k].rot}</option>`).join("") + '<option value="livre">Pesos livres</option>';
    $("#coSliders").innerHTML = Object.keys(DIMS).map(k => `<div class="co-slider"><label for="coW_${k}">${DIMS[k]}</label><input type="range" id="coW_${k}" data-w="${k}" min="0" max="100" step="1" value="${Math.round((S.w[k] || 0) * 100)}"><output>${Math.round((S.w[k] || 0) * 100)}</output></div>`).join("");
    $("#coDistParts").innerHTML = ORDEM.filter(p => (D.camara.assentos.some(a => a[2] === p))).map(p => `<label class="co-chk"><input type="checkbox" value="${p}"><span class="co-dot" style="background:${corT(p)}"></span>${esc(nomeP(p))}</label>`).join("");
  }
  function refInfo() {
    const v = $("#coDif").value, el = $("#coRefInfo");
    if (v[0] === "q") { const k = v.slice(1); S.dif = { C: D.camara.dq[k], S: D.senado.dq[k] }; S.difRot = $("#coDif").selectedOptions[0].textContent.split(":")[0].toLowerCase(); el.textContent = ""; return; }
    const casa = v[1], id = v.slice(3), C = casa === "C" ? D.camara : D.senado, O = casa === "C" ? D.senado : D.camara, r = C.ref.find(x => x.id === id);
    const ds = C.ref.map(x => x.d).concat(Object.values(C.dq)); // posição relativa -> outra Casa pelo mesmo percentil aproximado
    const qs = [10, 25, 50, 75, 90], xs = qs.map(k => C.dq[k]), ys = qs.map(k => O.dq[k]); let d2;
    if (r.d <= xs[0]) d2 = ys[0] + (r.d - xs[0]); else if (r.d >= xs[4]) d2 = ys[4] + (r.d - xs[4]); else { let i = 0; while (r.d > xs[i + 1]) i++; d2 = ys[i] + (ys[i + 1] - ys[i]) * (r.d - xs[i]) / (xs[i + 1] - xs[i]); }
    S.dif = casa === "C" ? { C: r.d, S: d2 } : { C: d2, S: r.d }; S.difRot = "como " + r.rot;
    el.innerHTML = `<b>${esc(r.rot)}</b> · ${r.data.split("-").reverse().join("/")} · governo orientou <b>${r.gov}</b> · placar ${r.sim}×${r.nao} · ${r.com_gov} votos com o governo · ${r.venceu ? "governo venceu" : "governo perdeu"}.<br><span class="co-mini">${esc(r.ementa)}</span><br><span class="co-mini">Na outra Casa, usa-se a dificuldade de mesmo percentil.</span>`;
  }
  function ligar() {
    $$(".co-tab").forEach(b => b.addEventListener("click", () => { $$(".co-tab").forEach(x => x.setAttribute("aria-selected", x === b)); $$(".co-pane").forEach(p => p.classList.toggle("is-on", p.id === b.dataset.pane)); $("#coStatus").style.display = b.dataset.pane === "coPaneHist" || b.dataset.pane === "coPaneMet" ? "none" : "";
      if (b.dataset.pane === "coPaneComp") renderComparar(); if (b.dataset.pane === "coPaneHist") renderHistorico(); Object.values(CH).forEach(c => c.resize()); }));
    $("#coCenSel").addEventListener("change", e => carregar(e.target.value));
    $("#coEsplanada").addEventListener("change", e => { const t = e.target, cen = S.cen;
      if (t.dataset.pasta) { marcaProprio(); cen.aloc[t.dataset.pasta] = t.value; } else if (t.dataset.e2) { marcaProprio(); cen.e2[t.dataset.e2] = t.value; } else if (t.dataset.lg) { marcaProprio(); cen.lg[t.dataset.lg] = t.value; } else return;
      const k = t.dataset.pasta ? "pasta" : t.dataset.e2 ? "e2" : "lg", id = t.dataset[k]; render();
      const de_novo = $(`#coEsplanada select[data-${k}="${id}"]`); if (de_novo) de_novo.focus({ preventScroll: true }); });
    $("#coEsplanada").addEventListener("click", e => { const b = e.target.closest("[data-ed]"); if (b) editar(b.dataset.ed); });
    $("#coBtnSalvar").addEventListener("click", salvar);
    $("#coBtnDup").addEventListener("click", () => { abrirForm("coFormSalvar", true); $("#coNomeNovo").value = S.cen.nome.replace(/ \(variação\)$/, "") + " (cópia)"; $("#coNomeNovo").focus(); });
    $("#coBtnSalvarOk").addEventListener("click", () => { const n = $("#coNomeNovo").value.trim(); if (!n) return; salvarComo(n); abrirForm(""); aviso("Cenário salvo neste navegador."); });
    $("#coBtnNovo").addEventListener("click", () => { const c = novoCenario({ nome: "Novo cenário", desc: "Cenário em branco: todas as pastas sem partido." }); c.pastas.forEach(p => c.aloc[p.id] = TEC); c.id = "tmp"; S.cen = c; S.sujo = false; S.ed = null; render(); aviso("Cenário em branco. Atribua as pastas e salve."); });
    $("#coBtnExcluir").addEventListener("click", () => { const i = S.salvos.findIndex(c => c.id === S.cen.id); if (i < 0) { aviso("Só os seus cenários salvos podem ser excluídos."); return; } S.salvos.splice(i, 1); persistir(); carregar(PRE[0].id); aviso("Cenário excluído."); });
    $("#coBtnExp").addEventListener("click", () => { const c = clone(S.cen); delete c.origem; exportar(c); });
    $("#coBtnImp").addEventListener("click", () => $("#coArq").click());
    $("#coArq").addEventListener("change", e => { const f = e.target.files[0]; if (!f) return; const rd = new FileReader(); rd.onload = () => importarTxt(String(rd.result)); rd.readAsText(f); e.target.value = ""; });
    $("#coBtnDist").addEventListener("click", () => abrirForm("coFormDist"));
    $("#coBtnDistOk").addEventListener("click", () => { const ps = $$("#coDistParts input:checked").map(i => i.value); if (!ps.length) { aviso("Marque ao menos um partido."); return; } marcaProprio(); distribuir(S.cen, ps, $("#coDistCrit").value); abrirForm(""); render(); });
    $("#coBtnNovaPasta").addEventListener("click", () => abrirForm("coFormNova"));
    $("#coBtnPesos").addEventListener("click", () => abrirForm("coFormPesos"));
    $("#coBtnCols").addEventListener("click", e => { S.cols = !S.cols; e.currentTarget.setAttribute("aria-pressed", S.cols); e.currentTarget.textContent = S.cols ? "Mostrar menos colunas" : "Mostrar todas as colunas"; renderResultado(); });
    // menu "Mais ações": fecha ao escolher um item, ao clicar fora e com Esc
    const menu = $("#coMenu"); menu.addEventListener("click", e => { if (e.target.closest(".co-menu__pop button")) menu.open = false; });
    document.addEventListener("click", e => { if (menu.open && !menu.contains(e.target)) menu.open = false; });
    document.addEventListener("keydown", e => { if (e.key === "Escape") menu.open = false; });
    // hemiciclos: dica de cada cadeira e destaque do partido (também a partir da tabela)
    ["C", "S"].forEach(casa => { const h = $("#coHemi" + casa); h.addEventListener("mousemove", e => dica(e, casa)); h.addEventListener("click", e => dica(e, casa)); h.addEventListener("mouseleave", () => { if (TIP) TIP.style.display = "none"; destacar(null); }); });
    $("#coPartidos").addEventListener("mouseover", e => { const tr = e.target.closest("tr[data-p]"); destacar(tr ? tr.dataset.p : null); });
    $("#coPartidos").addEventListener("mouseleave", () => destacar(null));
    window.addEventListener("scroll", () => { if (TIP) TIP.style.display = "none"; }, { passive: true });
    $("#coStatus").addEventListener("click", e => { if (!e.target.closest("a")) return; e.preventDefault(); const aba = $('.co-tab[data-pane="coPaneSim"]'); if (aba.getAttribute("aria-selected") !== "true") aba.click(); $("#coApoio").scrollIntoView({ behavior: "smooth", block: "start" }); });
    if (window.ResizeObserver) { let t = null; new ResizeObserver(() => { clearTimeout(t); t = setTimeout(() => { const w = $("#coHemiC").clientWidth; if (w > 60 && ULT.C && Math.abs(w - (+$("#coHemiC").dataset.larg || 0)) > 3) { hemiciclo("C", ULT.C, ULT.q); hemiciclo("S", ULT.S, ULT.q); } }, 80); }).observe($("#coHemiC")); }
    $("#coBtnNovaOk").addEventListener("click", () => { const n = $("#coNovaNome").value.trim(), pc = Math.max(0, Math.min(20, +$("#coNovaPct").value || 0)) / 100; if (!n) return; marcaProprio(); const cen = S.cen, d = {};
      Object.keys(DIMS).forEach(k => { const tot = cen.pastas.reduce((a, p) => a + (p.d[k] || 0), 0); d[k] = k === "reg" ? 0 : tot * pc / (1 - pc || 1); }); d.emend = 0;
      const id = "N" + Date.now().toString(36); cen.pastas.push({ id: id, nome: n, tipo: "ministerio", d: d }); cen.aloc[id] = TEC; U.aberto = true; $("#coNovaNome").value = ""; abrirForm(""); render(); });
    $("#coEdOk").addEventListener("click", () => { const id = $("#coFormEd").dataset.id; marcaProprio(); const v = $("#coEdParl").value; if (v) S.cen.tit[id] = v; else delete S.cen.tit[id]; fecharEd(); render(); });
    $("#coEdDividir").addEventListener("click", () => { const id = $("#coFormEd").dataset.id, n = $("#coEdNome").value.trim(), f = Math.max(1, Math.min(95, +$("#coEdPct").value || 0)) / 100; if (!n) { aviso("Dê um nome à pasta nova."); return; } marcaProprio();
      const cen = S.cen, p = cen.pastas.find(x => x.id === id), d = {}; Object.keys(p.d).forEach(k => { if (k === "reg") { d[k] = 0; return; } d[k] = p.d[k] * f; p.d[k] -= d[k]; });
      const nid = "N" + Date.now().toString(36); cen.pastas.push({ id: nid, nome: n, tipo: p.tipo, d: d }); cen.aloc[nid] = cen.aloc[id] || TEC; U.aberto = true; fecharEd(); render(); });
    $("#coEdFundirOk").addEventListener("click", () => { const id = $("#coFormEd").dataset.id, o = $("#coEdFundir").value; if (!o) return; marcaProprio(); const cen = S.cen, p = cen.pastas.find(x => x.id === id), q = cen.pastas.find(x => x.id === o);
      Object.keys(q.d).forEach(k => p.d[k] = k === "reg" ? Math.max(p.d[k] || 0, q.d[k] || 0) : (p.d[k] || 0) + (q.d[k] || 0)); p.nome = p.nome + " e " + q.nome; cen.pastas = cen.pastas.filter(x => x.id !== o); delete cen.aloc[o]; delete cen.tit[o]; fecharEd(); render(); });
    $("#coEdRemover").addEventListener("click", () => { const id = $("#coFormEd").dataset.id; marcaProprio(); const cen = S.cen; cen.pastas = cen.pastas.filter(x => x.id !== id); delete cen.aloc[id]; delete cen.tit[id]; fecharEd(); render(); });
    $("#coEdFechar").addEventListener("click", fecharEd);
    $$("#coModo button").forEach(b => b.addEventListener("click", () => { S.modo = b.dataset.modo; if (S.modo === "completo") U.aberto = true; $$("#coModo button").forEach(x => x.setAttribute("aria-pressed", x === b)); render(); }));
    $("#coQuorum").addEventListener("change", e => { S.quorum = e.target.value; renderResultado(); });
    $("#coDif").addEventListener("change", () => { refInfo(); renderResultado(); });
    $("#coPreset").addEventListener("change", e => { const k = e.target.value; if (k === "livre") return; S.preset = k; S.w = clone(PRESETS[k].w); $$("#coSliders input").forEach(i => { i.value = Math.round((S.w[i.dataset.w] || 0) * 100); i.nextElementSibling.textContent = i.value; }); render(); });
    $("#coSliders").addEventListener("input", e => { const i = e.target; if (!i.dataset.w) return; S.w[i.dataset.w] = +i.value / 100; i.nextElementSibling.textContent = i.value; $("#coPreset").value = "livre"; render(); });
    [["coBetaC", v => S.beta.C = v], ["coBetaS", v => S.beta.S = v], ["coGamma", v => S.gamma = v], ["coExtra", v => S.extra = v / 100], ["coIncert", v => S.incert = v]].forEach(([id, fn]) => {
      const el = document.getElementById(id); el.addEventListener("input", () => { fn(+el.value); el.nextElementSibling.textContent = fmt(+el.value, 2); render(); }); });
    $$("#coCasaHist button").forEach(b => b.addEventListener("click", () => { casaHist = b.dataset.casa; $$("#coCasaHist button").forEach(x => x.setAttribute("aria-pressed", x === b)); renderHistorico(); }));
    window.addEventListener("resize", () => Object.values(CH).forEach(c => c.resize()));
  }
  function metodologia() {
    const H = D.hist, bt = H.backtest, e3 = H.efeito.find(e => /Lula 3/.test(e.amostra)) || H.efeito[0], set = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
    set("coM_nvC", fmt(D.camara.n_votacoes)); set("coM_nvS", fmt(D.senado.n_votacoes)); set("coM_nvS2", fmt(D.senado.n_votacoes)); set("coM_nohist", fmt(D.camara.assentos.filter(a => a[5] !== 1).length)); set("coM_hist", fmt(D.camara.assentos.filter(a => a[5] === 1).length)); set("coM_beta", fmt(D.camara.beta, 2));
    set("coM_betaIc", fmt(D.camara.beta_ic90[0], 2) + " a " + fmt(D.camara.beta_ic90[1], 2)); set("coM_betaS", fmt(D.senado.beta, 2)); set("coM_bt", fmt(bt.erro_abs_medio, 1)); set("coM_btn", fmt(bt.n_votacoes_teste)); set("coM_btg", fmt(bt.n_medio_deputados_previstos));
    set("coM_btr", fmt(bt.correlacao, 3)); set("coM_ef", (e3.beta_pp > 0 ? "+" : "") + fmt(e3.beta_pp, 1)); set("coM_efic", fmt(e3.ic95[0], 1) + " a " + fmt(e3.ic95[1], 1)); set("coM_ger", D.meta.gerado_em); set("coM_orc", D.meta.orcamento_ref);
    set("coM_disc", fmt(D.meta.discricionario_total / 1e9, 1)); $$(".coGer").forEach(el => el.textContent = D.meta.gerado_em);
    /* item 8: exemplos com a Câmara eleita e médias por mandato */
    const nC = {}; D.camara.assentos.forEach(a => nC[a[2]] = (nC[a[2]] || 0) + 1);
    const totC = D.camara.total, nep = 1 / Object.values(nC).reduce((a, v) => a + Math.pow(v / totC, 2), 0), ptp = (nC.PT || 0) / totC * 100, icn = nep * (100 - ptp) / 10, bz = banzhaf(nC, 257);
    set("coM_nep", fmt(nep, 1)); set("coM_nep2", fmt(nep, 1)); set("coM_ptp", fmt(ptp, 1)); set("coM_fora", fmt(100 - ptp, 1)); set("coM_fora2", fmt(100 - ptp, 1)); set("coM_icn", fmt(icn));
    set("coM_plc", fmt((nC.PL || 0) / totC * 100, 1)); set("coM_plp", fmt((bz.PL || 0) * 100, 1)); set("coM_ptc", fmt(ptp, 1)); set("coM_ptpo", fmt((bz.PT || 0) * 100, 1));
    const co = H.coalizoes || [], cs = co.map(c => c.coalescencia_camara).filter(v => v != null && !isNaN(v));
    set("coM_nco", fmt(co.length)); set("coM_coMin", fmt(Math.min.apply(null, cs))); set("coM_coMax", fmt(Math.max.apply(null, cs)));
    const ag = {}, ordem = [];
    co.forEach(c => { let g = ag[c.mandato]; if (!g) { g = ag[c.mandato] = { d: 0, co: 0, nep: 0, pp: 0, icn: 0, ini: c.inicio }; ordem.push(c.mandato); }
      g.d += c.dias; g.co += c.dias * c.coalescencia_camara; g.nep += c.dias * c.nep_camara; g.pp += c.dias * c.partido_pres_camara_pct; g.icn += c.dias * c.necessidade_coalizao; g.fim = c.fim; });
    const tm = document.getElementById("coM_mand");
    if (tm) tm.innerHTML = `<table class="co-tbl"><thead><tr><th>Mandato</th><th class="n">Coalescência</th><th class="n co-mx">Partidos efetivos</th><th class="n co-mx">Cadeiras do partido do presidente</th><th class="n">Necessidade de coalizão</th></tr></thead><tbody>` +
      ordem.map(m => { const g = ag[m], fy = g.fim.slice(5) === "01-01" ? +g.fim.slice(0, 4) - 1 : +g.fim.slice(0, 4);
        return `<tr><td>${esc(m)} <span class="co-mini">${g.ini.slice(0, 4)}–${fy}</span></td><td class="n">${fmt(g.co / g.d)}</td><td class="n co-mx">${fmt(g.nep / g.d, 1)}</td><td class="n co-mx">${fmt(g.pp / g.d, 1)}%</td><td class="n"><b>${fmt(g.icn / g.d)}</b></td></tr>`; }).join("") +
      `<tr><td>Câmara de 2027</td><td class="n"><span class="co-mini">depende do cenário</span></td><td class="n co-mx">${fmt(nep, 1)}</td><td class="n co-mx">${fmt(ptp, 1)}%</td><td class="n"><b>${fmt(icn)}</b></td></tr></tbody></table>`;
    ["coBetaC", "coBetaS"].forEach(id => { const el = document.getElementById(id); el.value = D.camara.beta; el.nextElementSibling.textContent = fmt(D.camara.beta, 2); });
  }

  /* ---------------- exportar e importar o cenário ---------------- */
  async function exportar(c) {
    const txt = JSON.stringify({ tipo: "panorama-coalizoes", versao: 1, cenario: c }, null, 1);
    const nome = "cenario_" + (c.nome.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "") || "coalizao") + ".json";
    if (!(window.claude && window.claude.use)) {                // site e arquivo único: download comum
      const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([txt], { type: "application/json" })); a.download = nome; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); return;
    }
    let dl = null; try { dl = await window.claude.use("downloads"); } catch (e) { dl = null; }
    if (dl) { try { await dl.save({ filename: nome, data: txt }); aviso("Arquivo do cenário salvo."); return; } catch (e) { if (e && e.code === "declined") return; } }
    abrirForm("coFormExp", true); const ta = $("#coExpTxt"); ta.value = txt; ta.focus(); ta.select();      // sem download nesta tela: o cenário sai como texto
  }
  function importarTxt(txt) {
    try { const o = JSON.parse(txt), c = o.cenario || o; if (!c || !c.aloc || !Array.isArray(c.pastas)) throw 0; c.pre = false; c.id = "u" + Date.now().toString(36); c.nome = String(c.nome || "Cenário importado"); c.tit = c.tit || {}; c.e2 = c.e2 || {}; c.lg = c.lg || {};
      S.salvos.push(c); persistir(); carregar(c.id); aviso("Cenário importado."); return true; }
    catch (x) { aviso("Arquivo ou texto não reconhecido."); return false; }
  }
  /* ---------------- o que esta versão acrescenta à interface ---------------- */
  const medidor = document.createElement("canvas").getContext("2d");
  function ajusta(sel) {                       // a caixa de seleção fica do tamanho do texto escolhido
    if (!sel) return; const cs = getComputedStyle(sel), o = sel.selectedOptions[0]; medidor.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
    sel.style.width = Math.ceil(medidor.measureText(o ? o.textContent : "").width + parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight) + 3) + "px";
  }
  const ajustaTodos = () => ["#coCenSel", "#coQuorum", "#coDif"].forEach(s => ajusta($(s)));
  function marcaSeletor() {                    // cenário que ainda não está na lista (novo, em branco) aparece no seletor como "não salvo"
    const sel = $("#coCenSel"), c = S.cen, alvo = c.origem || c.id, tmp = sel.querySelector("option[data-tmp]"); if (tmp) tmp.remove();
    if (!todosCen().some(x => x.id === alvo)) sel.insertAdjacentHTML("afterbegin", `<option data-tmp value="${esc(alvo)}">${esc(c.nome)} (não salvo)</option>`);
    sel.value = alvo; ajusta(sel);
  }
  const ABAS = { simulador: "coPaneSim", comparar: "coPaneComp", historico: "coPaneHist", metodologia: "coPaneMet" };
  function daHash() { const k = (location.hash || "").slice(1), b = ABAS[k] && $('.co-tab[data-pane="' + ABAS[k] + '"]'); if (b && b.getAttribute("aria-selected") !== "true") b.click(); }
  function ligarExtra() {
    document.addEventListener("change", e => { if (e.target.matches && e.target.matches("#coCenSel,#coQuorum,#coDif")) ajusta(e.target); });
    $("#coMais").addEventListener("click", () => { U.aberto = !U.aberto; renderEsplanada(); });
    $("#coBtnImpTxt").addEventListener("click", () => { abrirForm("coFormImp", true); const ta = $("#coImpTxt"); ta.value = ""; ta.focus(); });
    $("#coBtnImpOk").addEventListener("click", () => { if (importarTxt($("#coImpTxt").value)) abrirForm(""); });
    $("#coBtnCopiar").addEventListener("click", () => { const ta = $("#coExpTxt"), ok = () => aviso("Texto copiado."), manual = () => { ta.focus(); ta.select(); try { document.execCommand("copy") ? ok() : aviso("Selecione o texto e copie."); } catch (e) { aviso("Selecione o texto e copie."); } };
      try { navigator.clipboard.writeText(ta.value).then(ok, manual); } catch (e) { manual(); } });
    $$("[data-fecha]").forEach(b => b.addEventListener("click", () => abrirForm("")));
    ["coBtnNovo", "coBtnExcluir", "coBtnImp"].forEach(id => $("#" + id).addEventListener("click", () => abrirForm("")));
    $("#coCenSel").addEventListener("change", () => abrirForm(""));
    document.addEventListener("click", e => { if (TIP && !e.target.closest(".co-hemi")) { TIP.style.display = "none"; destacar(null); } });
    $$(".co-tab").forEach(b => b.addEventListener("click", () => { try { if ((location.hash || "").slice(1) !== b.dataset.aba && (b.dataset.aba !== "simulador" || location.hash)) location.hash = b.dataset.aba; } catch (e) {} window.scrollTo(0, 0); }));
    window.addEventListener("hashchange", daHash);
    document.addEventListener("click", e => { const a = e.target.closest && e.target.closest("[data-ir]"); if (!a) return; e.preventDefault();      // atalho para um trecho de outra aba
      const k = (a.getAttribute("href") || "").slice(1), b = ABAS[k] && $('.co-tab[data-pane="' + ABAS[k] + '"]'), alvo = document.getElementById(a.dataset.ir);
      if (b && b.getAttribute("aria-selected") !== "true") b.click();
      if (alvo) setTimeout(() => alvo.scrollIntoView({ block: "start", behavior: "instant" }), 90); });
    if (window.IntersectionObserver) new IntersectionObserver(es => $("#coFixa").classList.toggle("on", !es[0].isIntersecting && es[0].boundingClientRect.top < 0 && $("#coPaneSim").classList.contains("is-on")), { threshold: 0 }).observe($("#coCasas"));
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(ajustaTodos);
  }

  /* ---------------- início ---------------- */
  renderControles(); metodologia(); ligar(); S.cen = clone(PRE[0]); S.cen.origem = PRE[0].id; refInfo(); renderCenSel(); render(); ligarExtra(); ajustaTodos(); daHash();
  window.__coalizoes = { S: S, calcula: calcula, pesos: pesos, chance: chance, PRE: PRE, QUORUNS: QUORUNS, ULT: ULT, inteiros: inteiros };
})();
