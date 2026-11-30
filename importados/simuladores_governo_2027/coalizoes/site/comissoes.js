/* Comissões e blocos (Congresso de 2027) — divisão proporcional das vagas das comissões por bancada e bloco.
   Dados: window.__APL_COMISSOES__ (scripts/20_comissoes.py). Só fontes públicas. */
(function () {
  "use strict";
  const D = window.__APL_COMISSOES__; if (!D) return;
  const $ = (s, r) => (r || document).querySelector(s), $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const fmt = (v, d) => Number(v).toLocaleString("pt-BR", { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 });
  const sinal = v => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v);
  const lista = a => a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " e " + a[a.length - 1];
  const CASAS = { S: { k: "senado", nome: "Senado", no: "no Senado", parl: "senadores", um: "senador", aba: "senado", cor: "var(--azul)" },
                  C: { k: "camara", nome: "Câmara", no: "na Câmara", parl: "deputados", um: "deputado", aba: "camara", cor: "var(--verde)" } };
  const LETRAS = ["A", "B", "C", "D", "E"];
  const PRESETS = {
    S: [["hoje", "Blocos de hoje, com as bancadas de 2027"], ["sos", "Cada bancada por si"], ["duas", "Dois blocos: coalizão e oposição"], ["tres", "Três blocos: esquerda, centro e direita"], ["livre", "Desenho próprio"]],
    C: [["blocao", "Blocão, como em 2023"], ["sos", "Cada bancada por si"], ["duas", "Dois blocos: coalizão e oposição"], ["tres", "Três blocos: esquerda, centro e direita"], ["livre", "Desenho próprio"]] };
  const DESC = {
    hoje: "Os cinco blocos registrados no Senado em 2025, com as bancadas eleitas para 2027. União Brasil e PP, hoje em blocos diferentes, entram juntos porque passaram a ser uma federação.",
    blocao: "Quase todos os partidos num bloco só, como na eleição da Mesa em 2023. PSOL-Rede, Novo e Missão ficam de fora. Dentro do blocão, as vagas são repartidas de novo pela mesma regra.",
    sos: "Nenhum bloco. Cada partido ou federação entra na conta com a própria bancada.",
    duas: "As bancadas da coalizão escolhida formam um bloco; PL, Novo e Missão formam outro. As demais ficam avulsas.",
    tres: "Esquerda (PT-PCdoB-PV, PSB, PDT, PSOL-Rede), centro (União-PP, PSD, MDB, Republicanos, Podemos, PSDB e os menores) e direita (PL, Novo, Missão).",
    livre: "Desenho montado à mão em “Montar os blocos à mão”." };
  const E = { casa: "S", cen: D.cenarios[0].id, preset: { S: "hoje", C: "blocao" }, mapa: { S: {}, C: {} }, nomes: { S: {}, C: {} }, banc: { S: "PL", C: "PL" }, com: { S: "CCJ", C: "CCJC" }, vista: "B" };
  const CHAVE = "pe-comissoes-desenho";

  /* ---------------- cálculo ---------------- */
  // quociente e maiores sobras (RICD, art. 27, caput e § 1º); no empate da última sobra, a vaga vai para a maior bancada
  function aloca(tam, vagas, total, rot) {
    const ks = Object.keys(tam), n = ks.length, idx = {}; total = total || ks.reduce((a, k) => a + tam[k], 0); rot = rot || 0;
    const q = {}, r = {}, f = {}; let usados = 0;
    ks.forEach((k, i) => { idx[k] = i; q[k] = total ? tam[k] * vagas / total : 0; r[k] = Math.floor(q[k] + 1e-9); f[k] = q[k] - r[k]; usados += r[k]; });
    // maiores sobras; fração igual: a maior bancada; tamanho igual: rodízio de uma comissão para a outra
    const sobra = vagas - usados, ordem = ks.slice().sort((a, b) => Math.abs(f[b] - f[a]) > 1e-9 ? f[b] - f[a] : (tam[b] - tam[a]) || ((idx[a] + rot) % n) - ((idx[b] + rot) % n));
    let empatados = [];
    if (sobra > 0 && sobra < n) { const corte = f[ordem[sobra - 1]]; const iguais = ks.filter(k => Math.abs(f[k] - corte) < 1e-9); if (iguais.some(k => ordem.indexOf(k) >= sobra)) empatados = iguais; }
    ordem.slice(0, Math.max(0, sobra)).forEach(k => r[k]++);
    return { r, q, empate: empatados.length > 0, empatados };
  }
  const cenario = () => D.cenarios.filter(c => c.id === E.cen)[0] || D.cenarios[0];
  const naCoal = (u, c) => Object.keys(u.partidos).some(p => c.coalizao.indexOf(p) >= 0);
  function taxa(u, c, casa) { const t = casa === "S" ? c.taxa_s : c.taxa_c; let s = 0; Object.keys(u.partidos).forEach(p => s += u.partidos[p] * (t[p] || 0)); return u.n ? s / u.n : 0; }
  function montar(casa, id) {
    const H = D[CASAS[casa].k], ids = H.bancadas.map(u => u.id), m = {}, n = {};
    const poe = (letra, nome, l) => { n[letra] = nome; l.filter(x => ids.indexOf(x) >= 0 && !m[x]).forEach(x => m[x] = letra); };
    if (id === "hoje") { poe("A", "Vanguarda", ["PL", "NOVO"]); poe("B", "Aliança", ["União Progressista", "REPUBLICANOS"]); poe("C", "Democracia", ["MDB", "PODE", "PSDB/Cidadania"]); poe("D", "Pelo Brasil", ["FE Brasil", "PDT"]); poe("E", "Resistência Democrática", ["PSD", "PSB"]); }
    else if (id === "blocao") poe("A", "Blocão", ids.filter(x => ["PSOL/Rede", "NOVO", "MISSÃO"].indexOf(x) < 0));
    else if (id === "duas") { const c = cenario(); poe("A", "Bloco do governo", H.bancadas.filter(u => naCoal(u, c)).map(u => u.id)); poe("B", "Bloco da oposição", ["PL", "NOVO", "MISSÃO"]); }
    else if (id === "tres") { poe("A", "Esquerda", ["FE Brasil", "PSB", "PDT", "PSOL/Rede"]); poe("B", "Centro", ["União Progressista", "PSD", "MDB", "REPUBLICANOS", "PODE", "PSDB/Cidadania", "AVANTE", "Renovação Solidária"]); poe("C", "Direita", ["PL", "NOVO", "MISSÃO"]); }
    return { m, n };
  }
  function aplicar(casa, id) { E.preset[casa] = id; if (id !== "livre") { const x = montar(casa, id); E.mapa[casa] = x.m; E.nomes[casa] = x.n; } }
  const nomeBloco = (casa, l) => E.nomes[casa][l] || "Bloco " + l;

  function resultado(casa) {
    const H = D[CASAS[casa].k], U = H.bancadas, mapa = E.mapa[casa], c = cenario(), porBloco = {};
    U.forEach(u => { const b = mapa[u.id]; if (b) (porBloco[b] = porBloco[b] || []).push(u); });
    const grupos = [], invalidos = [], emBloco = {};
    LETRAS.forEach(l => { const ms = porBloco[l]; if (!ms) return; const n = ms.reduce((a, u) => a + u.n, 0);
      if (ms.length >= 2 && n >= H.minimo_bloco) { grupos.push({ id: "bloco:" + l, letra: l, nome: nomeBloco(casa, l), membros: ms, n, bloco: true }); ms.forEach(u => emBloco[u.id] = l); }
      else invalidos.push({ nome: nomeBloco(casa, l), n, membros: ms, sozinho: ms.length < 2 }); });
    U.forEach(u => { if (!emBloco[u.id]) grupos.push({ id: u.id, nome: u.curto, membros: [u], n: u.n, bloco: false }); });
    grupos.sort((a, b) => b.n - a.n || (a.bloco ? -1 : 1));
    const tam = {}, tamU = {}; grupos.forEach(g => tam[g.id] = g.n); U.forEach(u => tamU[u.id] = u.n);
    const dentro = (g, vagas, rot) => { if (!g.bloco) { const o = {}; o[g.membros[0].id] = vagas; return o; } const t = {}; g.membros.forEach(u => t[u.id] = u.n); return aloca(t, vagas, g.n, rot).r; };
    const coms = H.comissoes.map((cm, i) => {
      const a = aloca(tam, cm.vagas, H.total, i), u = {}; grupos.forEach(g => Object.assign(u, dentro(g, a.r[g.id], i)));
      const so = aloca(tamU, cm.vagas, H.total, i); let coal = 0, apoio = 0;
      U.forEach(x => { if (naCoal(x, c)) coal += u[x.id]; apoio += u[x.id] * taxa(x, c, casa); });
      return { cm, i, g: a.r, q: a.q, empate: a.empate, empatados: a.empatados, u, so: so.r, soq: so.q, coal, apoio, maioria: Math.floor(cm.vagas / 2) + 1 };
    });
    const pres = aloca(tam, H.n_pres, H.total).r, mesa = aloca(tam, H.mesa, H.total).r;
    const tot = {}, totSo = {}, totG = {}; U.forEach(u => { tot[u.id] = 0; totSo[u.id] = 0; }); grupos.forEach(g => totG[g.id] = 0);
    coms.forEach(x => { U.forEach(u => { tot[u.id] += x.u[u.id]; totSo[u.id] += x.so[u.id]; }); grupos.forEach(g => totG[g.id] += x.g[g.id]); });
    return { casa, H, U, c, grupos, invalidos, emBloco, coms, pres, mesa, tot, totSo, totG, dentro };
  }

  /* ---------------- telas ---------------- */
  const opt = (v, t, sel) => `<option value="${esc(v)}"${sel ? " selected" : ""}>${esc(t)}</option>`;
  const ponto = cor => `<i class="cm-pt" style="background:${cor}"></i>`;
  const destaques = n => n >= 75 ? 4 : n >= 50 ? 3 : n >= 25 ? 2 : n >= 5 ? 1 : 0;
  const unidade = (R, id) => R.U.filter(u => u.id === id)[0];
  const grupoDe = (R, id) => R.grupos.filter(g => g.membros.some(u => u.id === id))[0];

  function render() {
    const casa = E.casa, K = CASAS[casa], R = resultado(casa);
    $$(".co-tab").forEach(b => { if (b.dataset.pane === "cmPaneCasa") b.setAttribute("aria-selected", String(b.dataset.aba === K.aba && $("#cmPaneCasa").classList.contains("is-on"))); });
    $("#cmPreset").innerHTML = PRESETS[casa].filter(p => p[0] !== "livre" || E.preset[casa] === "livre").map(p => opt(p[0], p[1], p[0] === E.preset[casa])).join("");
    $("#cmCen").innerHTML = D.cenarios.map(c => opt(c.id, c.nome, c.id === E.cen)).join("");
    $("#cmPresetDesc").textContent = DESC[E.preset[casa]];
    const av = $("#cmAviso");
    if (R.invalidos.length) { av.hidden = false; av.innerHTML = R.invalidos.map(b => b.sozinho ? `<b>${esc(b.nome)}</b> tem uma bancada só: não é bloco, e ela conta sozinha.` :
      `<b>${esc(b.nome)}</b> (${lista(b.membros.map(u => esc(u.curto)))}) soma ${b.n} ${K.parl}, abaixo do mínimo de ${R.H.minimo_bloco} para formar bloco ${K.no}. As bancadas dele foram contadas em separado.`).join("<br>"); }
    else { av.hidden = true; av.innerHTML = ""; }
    if (!unidade(R, E.banc[casa])) E.banc[casa] = R.U[0].id;
    $("#cmBanc").innerHTML = R.U.map(u => opt(u.id, u.curto + " (" + u.n + ")", u.id === E.banc[casa])).join("");
    $("#cmCom").innerHTML = R.coms.map(x => opt(x.cm.sigla, x.cm.sigla + " · " + x.cm.nome, x.cm.sigla === E.com[casa])).join("");
    resposta(R); editor(R); tabela(R); grupos(R); bancadas(R); prerrogativas(R);
    try { localStorage.setItem(CHAVE, JSON.stringify({ cen: E.cen, preset: E.preset, mapa: E.mapa, nomes: E.nomes })); } catch (e) { /* sem armazenamento: segue em memória */ }
  }

  function resposta(R) {
    const casa = R.casa, K = CASAS[casa], u = unidade(R, E.banc[casa]), x = R.coms.filter(y => y.cm.sigla === E.com[casa])[0] || R.coms[0], g = grupoDe(R, u.id), v = x.u[u.id], so = x.so[u.id];
    $("#cmRespTit").textContent = "Vagas de uma bancada " + K.no;
    let alt = v; if (x.empatados.indexOf(g.id) >= 0) { const levou = x.g[g.id] > Math.floor(x.q[g.id] + 1e-9); alt = R.dentro(g, x.g[g.id] + (levou ? -1 : 1), x.i)[u.id]; }
    const lo = Math.min(v, alt), hi = Math.max(v, alt);
    $("#cmFrase").innerHTML = `${esc(u.curto)}: <b>${lo === hi ? v : lo + " ou " + hi} das ${x.cm.vagas} vagas</b> na ${esc(x.cm.sigla)}.`;
    const conta = (n, vagas, total, q, r) => `${n} ${K.parl} × ${vagas} vagas ÷ ${total} = ${fmt(q, 2)}: parte inteira ${Math.floor(q + 1e-9)}${r > Math.floor(q + 1e-9) ? ", mais uma vaga pela sobra" : ""}`;
    let sub;
    if (g.bloco) { const outros = g.membros.filter(m => m.id !== u.id && x.u[m.id] > 0).map(m => `${x.u[m.id]} com ${esc(m.curto)}`);
      sub = `Entra pelo ${/^bloc/i.test(g.nome) ? "" : "bloco "}${esc(g.nome)} (${g.n} ${K.parl}), que leva ${x.g[g.id]} ${x.g[g.id] === 1 ? "vaga" : "vagas"} (${conta(g.n, x.cm.vagas, R.H.total, x.q[g.id], x.g[g.id])}). Na divisão proporcional dentro do bloco, ${v} ${v === 1 ? "fica" : "ficam"} com ${esc(u.curto)}${outros.length ? " e " + lista(outros) : ""}. Sem bloco nenhum na Casa, ${esc(u.curto)} teria ${so}.`; }
    else sub = `Bancada avulsa neste desenho. A conta: ${conta(u.n, x.cm.vagas, R.H.total, x.q[g.id], v)}.` + (so !== v ? ` Sem bloco nenhum na Casa, teria ${so}.` : "");
    if (x.empate) sub += ` Há empate na última sobra desta comissão entre ${lista(x.empatados.map(k => esc((R.grupos.filter(y => y.id === k)[0] || {}).nome || k)))}. A página dá a vaga ao maior; na prática, o empate se resolve por acordo` + (lo !== hi ? `, e por isso o resultado pode ser ${lo} ou ${hi}.` : ".");
    $("#cmFraseSub").innerHTML = sub;
    /* barra da comissão: bancadas da coalizão à esquerda, as demais à direita */
    const ord = R.U.filter(m => x.u[m.id] > 0).sort((a, b) => (naCoal(b, R.c) - naCoal(a, R.c)) || x.u[b.id] - x.u[a.id]);
    const pc = n => (n / x.cm.vagas * 100).toFixed(3) + "%";
    $("#cmFig").setAttribute("aria-label", `${x.cm.sigla}: ${ord.map(m => m.curto + " " + x.u[m.id]).join(", ")}. Coalizão ${x.coal} de ${x.cm.vagas}; maioria ${x.maioria}.`);
    $("#cmFig").innerHTML = `<div class="cm-fig__topo"><span class="cm-maj" style="left:${pc(x.maioria)}">maioria: ${x.maioria}</span></div>` +
      `<div class="cm-bar">${ord.map(m => `<span class="cm-seg${m.id === u.id ? " is-sel" : ""}${x.u[m.id] / x.cm.vagas < 0.075 ? " is-peq" : ""}" style="flex:${x.u[m.id]} 0 0;background:${m.cor}" title="${esc(m.curto)}: ${x.u[m.id]}"><b>${x.u[m.id]}</b><em>${esc(m.curto)}</em></span>`).join("")}<i class="cm-tick" style="left:${pc(x.maioria)}"></i></div>` +
      (x.coal ? `<div class="cm-chave" style="width:${pc(x.coal)}"><span>coalizão: ${x.coal} ${x.coal === 1 ? "vaga" : "vagas"}</span></div>` : "");
    $("#cmFigLeg").innerHTML = `Coalizão do cenário “${esc(R.c.nome)}”: <b class="${x.coal >= x.maioria ? "cm-ok" : "cm-bad"}">${x.coal} de ${x.cm.vagas}</b>, ${x.coal >= x.maioria ? "com maioria na comissão" : "sem maioria na comissão"} (precisa de ${x.maioria}). Apoio esperado em votação de dificuldade mediana: <b>${fmt(x.apoio, 1)}</b>. <span class="cm-legs">${ord.map(m => `<span>${ponto(m.cor)}${esc(m.curto)} ${x.u[m.id]}</span>`).join("")}</span>`;
  }

  function editor(R) {
    const casa = R.casa, K = CASAS[casa];
    $("#cmEdSub").textContent = `Escolha o bloco de cada bancada. Um bloco precisa de pelo menos duas bancadas e ${R.H.minimo_bloco} ${K.parl}. Federação entra inteira.`;
    $("#cmEdGrade").innerHTML = R.U.map(u => `<label class="cm-ed__it">${ponto(u.cor)}<span><b>${esc(u.curto)}</b> <small>${u.n}</small></span><select data-u="${esc(u.id)}" aria-label="Bloco de ${esc(u.curto)}">${opt("", "Sem bloco", !E.mapa[casa][u.id])}${LETRAS.map(l => opt(l, nomeBloco(casa, l), E.mapa[casa][u.id] === l)).join("")}</select></label>`).join("");
  }

  function tabela(R) {
    const casa = R.casa, porU = E.vista === "U", cols = porU ? [].concat.apply([], R.grupos.map(g => g.membros.slice().sort((a, b) => b.n - a.n).map(u => ({ id: u.id, nome: u.curto, n: u.n, g, u })))) : R.grupos.map(g => ({ id: g.id, nome: g.nome, n: g.n, g }));
    $("#cmVistaB").setAttribute("aria-pressed", String(!porU)); $("#cmVistaU").setAttribute("aria-pressed", String(porU));
    $("#cmTabSub").textContent = (porU ? "Uma coluna por partido ou federação, agrupada por bloco." : "Uma coluna por bloco ou bancada avulsa.") + ` A coluna “Coalizão” soma as vagas das bancadas do cenário “${R.c.nome}” e fica verde quando alcança a maioria da comissão. Toque numa linha para ver a comissão no quadro de cima.`;
    let h = `<table class="co-tbl cm-tab${porU ? " cm-tab--u" : ""}"><thead>`;
    if (porU && R.grupos.some(g => g.bloco)) h += `<tr class="cm-grp"><th></th><th></th>${R.grupos.map(g => `<th class="n${g.bloco ? " cm-b" : ""}" colspan="${g.membros.length}">${g.bloco ? esc(g.nome) + " <small>" + g.n + "</small>" : ""}</th>`).join("")}<th></th><th></th></tr>`;
    h += `<tr><th>Comissão</th><th class="n">Vagas</th>${cols.map(k => `<th class="n${k.g.bloco && !porU ? " cm-b" : ""}" title="${esc(k.nome)}: ${k.n}">${esc(k.nome)} <small>${k.n}</small></th>`).join("")}<th class="n cm-d">Coalizão</th><th class="n">Apoio esperado</th></tr></thead><tbody>`;
    h += R.coms.map(x => `<tr data-c="${esc(x.cm.sigla)}"${x.cm.sigla === E.com[casa] ? " class=\"is-sel\"" : ""}><td title="${esc(x.cm.nome)}"><b>${esc(x.cm.sigla)}</b>${x.empate ? "<sup title=\"Empate na última sobra\">*</sup>" : ""} <span class="co-mini">${esc(x.cm.nome)}</span></td><td class="n">${x.cm.vagas}</td>` +
      cols.map(k => { const v = porU ? x.u[k.id] : x.g[k.id]; return `<td class="n${v ? "" : " cm-z"}">${v || "·"}</td>`; }).join("") +
      `<td class="n cm-d"><b class="${x.coal >= x.maioria ? "cm-ok" : "cm-bad"}">${x.coal}</b> <span class="co-mini">de ${x.maioria}</span></td><td class="n">${fmt(x.apoio, 1)}</td></tr>`).join("");
    $("#cmTab").innerHTML = h + "</tbody></table>";
    const comMaioria = R.coms.filter(x => x.coal >= x.maioria).length;
    $("#cmTabNota").innerHTML = `Neste desenho, a coalizão tem maioria de vagas em <b>${comMaioria} das ${R.coms.length}</b> comissões.` + (R.coms.some(x => x.empate) ? " O asterisco marca comissões com empate na última sobra." : "") +
      (casa === "C" ? " Tamanhos das comissões: Ato da Mesa nº 11, de 2023." : " Tamanhos das comissões: Regimento Interno do Senado, art. 77.");
  }

  function grupos(R) {
    const casa = R.casa, tot = R.coms.reduce((a, x) => a + x.cm.vagas, 0);
    $("#cmGrupos").innerHTML = `<table class="co-tbl"><thead><tr><th>Bloco ou bancada</th><th class="n">Tamanho</th><th class="n">Vagas</th><th class="n">Presidências</th><th class="n">Mesa</th>${casa === "C" ? "<th class=\"n\">Destaques</th>" : ""}</tr></thead><tbody>` +
      R.grupos.map(g => `<tr><td><b>${esc(g.nome)}</b>${g.bloco ? `<span class="cm-memb">${lista(g.membros.map(u => esc(u.curto)))}</span>` : ""}</td><td class="n">${g.n} <span class="co-mini">${fmt(g.n / R.H.total * 100)}%</span></td><td class="n">${R.totG[g.id]}</td><td class="n">${R.pres[g.id] || "·"}</td><td class="n">${R.mesa[g.id] || "·"}</td>${casa === "C" ? `<td class="n">${destaques(g.n) || "·"}</td>` : ""}</tr>`).join("") +
      `<tr class="cm-tot"><td>Total</td><td class="n">${R.grupos.reduce((a, g) => a + g.n, 0)}${R.H.sem_partido ? ` <span class="co-mini">+ ${R.H.sem_partido} sem partido</span>` : ""}</td><td class="n">${tot}</td><td class="n">${R.H.n_pres}</td><td class="n">${R.H.mesa}</td>${casa === "C" ? "<td></td>" : ""}</tr></tbody></table>`;
  }

  function bancadas(R) {
    const K = CASAS[R.casa];
    $("#cmBancSub").textContent = `Soma das vagas de titular nas ${R.coms.length} comissões: com cada bancada por si e neste desenho. A diferença vem do arredondamento: juntar frações num bloco rende vagas a mais, e a divisão interna decide quem fica com elas.`;
    $("#cmBancTab").innerHTML = `<table class="co-tbl"><thead><tr><th>Bancada</th><th class="n">Tamanho</th><th>Bloco</th><th class="n">Por si</th><th class="n">Neste desenho</th><th class="n">Diferença</th></tr></thead><tbody>` +
      R.U.map(u => { const d = R.tot[u.id] - R.totSo[u.id], l = R.emBloco[u.id];
        return `<tr><td>${ponto(u.cor)}<b>${esc(u.curto)}</b>${u.fed && Object.keys(u.partidos).length > 1 ? ` <span class="co-mini">federação</span>` : ""}</td><td class="n">${u.n}</td><td>${l ? esc(nomeBloco(R.casa, l)) : "<span class=\"co-mini\">avulsa</span>"}</td><td class="n">${R.totSo[u.id]}</td><td class="n"><b>${R.tot[u.id]}</b></td><td class="n ${d > 0 ? "cm-ok" : d < 0 ? "cm-bad" : ""}">${d ? sinal(d) : "·"}</td></tr>`; }).join("") + "</tbody></table>";
  }

  function prerrogativas(R) {
    const casa = R.casa, K = CASAS[casa], H = R.H, g0 = R.grupos[0], abs = Math.floor(H.total / 2) + 1, it = [];
    it.push(`<b>Maioria.</b> O maior bloco ou bancada é ${esc(g0.nome)}, com ${g0.n} ${K.parl} (${fmt(g0.n / H.total * 100)}% da Casa). ` + (g0.n >= abs ? "Tem maioria absoluta e é a Maioria." : `Ninguém chega à maioria absoluta (${abs}), e por isso ele exerce as funções da Maioria. A Minoria é o maior bloco ou bancada que se opuser a ele.`));
    const soz = R.grupos.filter(g => g.n >= H.cpi).map(g => esc(g.nome)), coal = R.U.filter(u => naCoal(u, R.c)).reduce((a, u) => a + u.n, 0), opU = R.U.filter(u => ["PL", "NOVO", "MISSÃO"].indexOf(u.id) >= 0 && u.n > 0), opo = opU.reduce((a, u) => a + u.n, 0);
    it.push(`<b>CPI.</b> O requerimento pede um terço da Casa: ${H.cpi} ${K.parl}. ${soz.length ? "Alcançam sozinhos: " + lista(soz) + "." : "Nenhum bloco ou bancada alcança sozinho."} As bancadas da coalizão somam ${coal}; ${lista(opU.map(u => esc(u.curto)))} somam ${opo}, ${opo >= H.cpi ? "o suficiente para requerer sem outros apoios" : "e precisam de mais " + (H.cpi - opo) + " assinaturas"}.`);
    const curtos = R.invalidos.filter(g => !g.sozinho).map(g => esc(g.nome));
    it.push(`<b>Tamanho mínimo de bloco.</b> ${H.minimo_bloco} ${K.parl}, ${casa === "S" ? "um décimo" : "três centésimos"} da Casa. A soma das bancadas do bloco precisa chegar a esse número. ` + (curtos.length ? `Neste desenho, ${lista(curtos)} não ${curtos.length > 1 ? "chegam" : "chega"} lá, e as bancadas ${curtos.length > 1 ? "desses blocos" : "desse bloco"} foram contadas em separado.` : R.grupos.some(g => g.bloco) ? "Todos os blocos deste desenho chegam lá." : "Neste desenho não há blocos."));
    const zer = R.U.filter(u => R.tot[u.id] === 0).map(u => esc(u.curto));
    if (zer.length) it.push(`<b>Sem vaga pelo cálculo.</b> ${lista(zer)} ${zer.length > 1 ? "ficam" : "fica"} sem vaga de titular neste desenho.` + (casa === "C" ? " Na Câmara, todo deputado tem direito a uma comissão: a bancada escolhe um lugar pela opção do art. 27, § 2º." : " No Senado, a entrada depende de cessão de vaga por outro bloco."));
    if (casa === "C") it.push(`<b>Destaques.</b> Partidos em bloco perdem a liderança própria e passam a contar como uma bancada só: o bloco tem no máximo quatro destaques por votação, qualquer que seja o tamanho. Avulsas, as bancadas de 75 ou mais deputados têm quatro cada uma.`);
    else it.push(`<b>Lideranças.</b> No bloco, há um líder só; os líderes dos partidos que entram nele passam a vice-líderes e perdem as atribuições regimentais próprias.`);
    $("#cmPrerr").innerHTML = it.map(t => "<li>" + t + "</li>").join("");
  }

  /* ---------------- histórico e regras ---------------- */
  function historico() {
    const hs = D.hist.senado25, bl = Object.keys(hs.blocos), P = D.partidos, nomeP = p => (P[p] && P[p].curto) || p;
    $("#cmHsSub").textContent = `As 16 comissões permanentes foram divididas entre cinco blocos. O cálculo de quociente e maiores sobras reproduz ${hs.iguais} das ${hs.comissoes.length}. Em duas delas, CCJ e CAE, três blocos empataram na última sobra, e cada comissão deu a vaga a um bloco diferente.`;
    $("#cmHs").innerHTML = `<table class="co-tbl cm-tab"><thead><tr><th>Comissão</th><th class="n">Vagas</th>${bl.map(b => `<th class="n">${esc(b)} <small>${hs.blocos[b].n}</small></th>`).join("")}<th>Presidente</th></tr></thead><tbody>` +
      hs.comissoes.map(c => `<tr><td><b>${esc(c.sigla)}</b>${c.empate ? "<sup title=\"Empate na última sobra\">*</sup>" : ""}</td><td class="n">${c.vagas}</td>${bl.map(b => `<td class="n">${c.real[b] || 0}${c.calc[b] !== (c.real[b] || 0) ? ` <span class="co-mini">(${c.calc[b]})</span>` : ""}</td>`).join("")}<td>${c.pres && c.pres !== "VAGO" ? esc(c.pres) + (c.pres_banc && c.pres_banc !== "-" ? ` <span class="co-mini">${esc(c.pres_banc)}</span>` : "") : "<span class=\"co-mini\">vago</span>"}</td></tr>`).join("") +
      `</tbody></table>`;
    const p23 = hs.pres23, at = {}; hs.comissoes.forEach(c => at[c.sigla] = c);
    $("#cmHsPres").innerHTML = `<table class="co-tbl"><thead><tr><th>Comissão</th><th>2023–2024</th><th>2025–2026</th></tr></thead><tbody>` + Object.keys(p23).map(s => `<tr><td><b>${esc(s)}</b></td><td>${esc(p23[s][0])} <span class="co-mini">${esc(nomeP(p23[s][1]))}</span></td><td>${at[s] && at[s].pres !== "VAGO" ? esc(at[s].pres) + ` <span class="co-mini">${esc(at[s].pres_banc)}</span>` : "–"}</td></tr>`).join("") + "</tbody></table>";
    const hc = D.hist.camara23;
    $("#cmHcSub").textContent = `Em 2023, quase todos os partidos formaram um bloco só para a eleição da Mesa: ${Object.keys(hc.bancadas).reduce((a, k) => a + hc.bancadas[k], 0)} dos 513 deputados. A Mesa dividiu as vagas em dois níveis, entre o blocão, PSOL-Rede e Novo e, depois, entre as bancadas do blocão. O cálculo acerta o primeiro nível em ${hc.n1} das 30 comissões e a divisão interna inteira em ${hc.n2}; nas outras, ${hc.fora_do_lugar} das ${hc.total_vagas} vagas ficaram com bancada diferente da que o cálculo puro indicaria.`;
    $("#cmHc").innerHTML = `<table class="co-tbl"><thead><tr><th>Comissão</th><th class="n">Vagas</th><th class="n">Blocão</th><th class="n">PSOL-Rede</th><th class="n">Novo</th><th class="n">Vagas trocadas no blocão</th></tr></thead><tbody>` +
      hc.comissoes.map(c => `<tr><td><b>${esc(c.sigla)}</b></td><td class="n">${c.vagas}</td>${c.n1_real.map((v, i) => `<td class="n">${v}${c.n1_calc[i] !== v ? ` <span class="co-mini">(${c.n1_calc[i]})</span>` : ""}</td>`).join("")}<td class="n">${c.dif ? c.dif / 2 : "·"}</td></tr>`).join("") + "</tbody></table>";
    const q = D.hist.camara25.quadro, nb = { "FE Brasil": "PT-PCdoB-PV", "PSDB-CIDADANIA": "PSDB-Cidadania", "MAIS BRASIL": "PRD", "PSOL-REDE": "PSOL-Rede" };
    $("#cmHcPres").innerHTML = `<table class="co-tbl"><thead><tr><th>Bancada</th><th class="n">Eleitos em 2022</th><th class="n">Pelo cálculo</th><th class="n">Como ficou</th></tr></thead><tbody>` +
      q.map(x => `<tr><td><b>${esc(nb[x.banc] || nomeP(x.banc))}</b></td><td class="n">${x.n}</td><td class="n">${x.calc || "·"}</td><td class="n ${x.real > x.calc ? "cm-ok" : x.real < x.calc ? "cm-bad" : ""}"><b>${x.real || "·"}</b></td></tr>`).join("") + "</tbody></table>";
    const pr = D.hist.camara25.pres, nomes = {}; D.camara.comissoes.forEach(c => nomes[c.sigla] = c.nome);
    $("#cmHcLista").innerHTML = `<table class="co-tbl"><thead><tr><th>Comissão</th><th>Partido</th></tr></thead><tbody>` + D.camara.comissoes.map(c => `<tr><td><b>${esc(c.sigla)}</b> <span class="co-mini">${esc(c.nome)}</span></td><td>${esc(nomeP(pr[c.sigla]))}</td></tr>`).join("") + "</tbody></table>";
    $("#cmRegConf").textContent = `O método foi conferido com duas divisões reais. No Senado de 2025–2026, reproduz ${hs.iguais} das ${hs.comissoes.length} comissões, com os cinco blocos registrados em fevereiro de 2025. Na Câmara de 2023, reproduz a divisão entre o blocão, PSOL-Rede e Novo em ${hc.n1} das 30 comissões e a divisão dentro do blocão em ${hc.n2}; no total, ${hc.fora_do_lugar} das ${hc.total_vagas} vagas ficaram fora do lugar que o cálculo indicaria. Os detalhes estão na aba Histórico.`;
  }

  /* ---------------- abas e eventos ---------------- */
  const ABAS = { senado: ["cmPaneCasa", "S"], camara: ["cmPaneCasa", "C"], historico: ["cmPaneHist"], regras: ["cmPaneReg"] };
  function abrir(aba, semHash) {
    const a = ABAS[aba] || ABAS.senado; if (!ABAS[aba]) aba = "senado";
    $$(".co-pane").forEach(p => p.classList.toggle("is-on", p.id === a[0]));
    $$(".co-tab").forEach(b => b.setAttribute("aria-selected", String(b.dataset.aba === aba)));
    if (a[1]) { E.casa = a[1]; render(); }
    if (!semHash) try { history.replaceState(null, "", "#" + aba); } catch (e) { location.hash = aba; }
  }
  function iniciar() {
    $$(".cmGer").forEach(el => el.textContent = D.meta.gerado_em);
    try { const s = JSON.parse(localStorage.getItem(CHAVE) || "null"); if (s && s.preset && s.mapa) { if (D.cenarios.some(c => c.id === s.cen)) E.cen = s.cen; ["S", "C"].forEach(k => { if (s.preset[k] === "livre") { E.preset[k] = "livre"; E.mapa[k] = s.mapa[k] || {}; E.nomes[k] = (s.nomes && s.nomes[k]) || {}; } else if (PRESETS[k].some(p => p[0] === s.preset[k])) E.preset[k] = s.preset[k]; }); } } catch (e) { /* ignora */ }
    ["S", "C"].forEach(k => { if (E.preset[k] !== "livre") aplicar(k, E.preset[k]); });
    historico();
    $$(".co-tab").forEach(b => b.addEventListener("click", () => { abrir(b.dataset.aba); window.scrollTo(0, 0); }));
    $("#cmPreset").addEventListener("change", e => { aplicar(E.casa, e.target.value); render(); });
    $("#cmCen").addEventListener("change", e => { E.cen = e.target.value; ["S", "C"].forEach(k => { if (E.preset[k] === "duas") aplicar(k, "duas"); }); render(); });
    $("#cmBanc").addEventListener("change", e => { E.banc[E.casa] = e.target.value; render(); });
    $("#cmCom").addEventListener("change", e => { E.com[E.casa] = e.target.value; render(); });
    $("#cmVistaB").addEventListener("click", () => { E.vista = "B"; render(); });
    $("#cmVistaU").addEventListener("click", () => { E.vista = "U"; render(); });
    $("#cmEdGrade").addEventListener("change", e => { const s = e.target.closest("select[data-u]"); if (!s) return; const m = E.mapa[E.casa]; if (s.value) m[s.dataset.u] = s.value; else delete m[s.dataset.u]; E.preset[E.casa] = "livre"; render(); });
    $("#cmTab").addEventListener("click", e => { const tr = e.target.closest("tr[data-c]"); if (!tr) return; E.com[E.casa] = tr.dataset.c; render(); $("#cmRespTit").scrollIntoView({ block: "start", behavior: "smooth" }); });
    window.addEventListener("hashchange", () => abrir(location.hash.slice(1), true));
    abrir(location.hash.slice(1) || "senado", true);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar); else iniciar();
})();
