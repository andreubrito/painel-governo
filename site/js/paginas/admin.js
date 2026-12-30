/* Página /admin: só abre para quem é "admin" na planilha de acesso (middleware.js e api/admin). A ferramenta, por enquanto, é uma, o dossiê de reunião.
   O caminho de um dossiê: a página faz o pedido (api/admin/dossie.js); uma tarefa do Claude, na assinatura do dono do site, reúne os fatos,
   lê as notícias, escreve e entrega (ferramentas/dossie/TAREFA.md); aqui o texto é conferido de novo (dossie/texto.js), junta-se à folha
   de dados, que sai da própria página /dossie, e vira um arquivo HTML só. O pronto fica neste navegador; o site guarda o pedido por 7 dias,
   para abrir em outro aparelho. */
(function () {
  'use strict';
  const { esc, num } = P, D = window.DOSSIE, cx = document.getElementById('admin');
  const el = id => document.getElementById(id), br = d => d ? d.split('-').reverse().join('/') : '';
  const TIPO = { p: 'parlamentar', u: 'municipio', e: 'estado', o: 'ministerio' }, LETRA = Object.fromEntries(Object.entries(TIPO).map(([k, v]) => [v, k]));
  const msg = (t, tipo) => `<p class="msg${tipo ? ' msg--' + tipo : ''}" role="${tipo === 'erro' ? 'alert' : 'status'}">${t}</p>`;
  const api = async (rota, op = {}) => { const r = await fetch('/api/admin/' + rota, { cache: 'no-store', credentials: 'same-origin', ...op, ...(op.body ? { headers: { 'content-type': 'application/json' }, body: JSON.stringify(op.body) } : {}) }); return r; };

  // ---------- quem não chega às ferramentas ----------
  const PARA = { GOOGLE_SERVICE_ACCOUNT_KEY: 'arquivo da chave que lê a planilha de acesso', ALLOWLIST_SHEET_ID: 'código da planilha de acesso', RESEND_API_KEY: 'chave do serviço que manda o e-mail', EMAIL_FROM: 'remetente do e-mail', DOSSIE_TAREFA_URL: 'endereço de disparo da tarefa do Claude', DOSSIE_TAREFA_TOKEN: 'chave de disparo da tarefa do Claude' };
  const lista = l => `<ul class="ad-lista">${l.map(f => `<li><code>${esc(f)}</code>: ${PARA[f] || ''}</li>`).join('')}</ul>`;
  const so = corpo => { cx.innerHTML = `<div class="login"><h1>Admin</h1>${corpo}</div>`; };

  // ---------- os dossiês feitos neste navegador ----------
  const banco = () => new Promise((ok, erro) => { const q = indexedDB.open('quadro-politico-admin', 1); q.onupgradeneeded = () => q.result.createObjectStore('dossies', { keyPath: 'pedido' }); q.onsuccess = () => ok(q.result); q.onerror = () => erro(q.error); });
  const noBanco = async (modo, f) => { const b = await banco(); try { return await new Promise((ok, erro) => { const t = b.transaction('dossies', modo), q = f(t.objectStore('dossies')); t.oncomplete = () => ok(q && q.result); t.onerror = t.onabort = () => erro(t.error); }); } finally { b.close(); } };
  const guarda = d => noBanco('readwrite', s => s.put(d)).catch(() => 0), apaga = k => noBanco('readwrite', s => s.delete(k)), guardados = () => noBanco('readonly', s => s.getAll()).catch(() => []);

  // ---------- a tela de quem entrou ----------
  let falta = [], alvo = null, atual = null, foco = null, pedidos = [], relogio = 0;
  function tela(s) {
    falta = s.tarefa || [];
    cx.innerHTML = `<div class="ad-cab"><h1>Admin</h1><p class="ad-quem"><span>${esc(s.email)}</span><button type="button" class="ad-lk" id="adSai">Sair</button></p></div>
      <section class="ad-q"><h2>Dossiê de reunião</h2><p>Quatro páginas, duas de texto e duas de dados, sobre um parlamentar, um município, um estado ou um ministério. O texto leva cerca de 10 minutos e usa a sua assinatura do Claude.</p>
        <form class="ad-form" id="adPede" novalidate><div id="adAlvo"></div>
          <label class="campo"><span>Assunto da reunião, se houver</span><textarea class="inp" name="assunto" maxlength="400" aria-describedby="adPublico"></textarea></label>
          <p class="nota" id="adPublico">Escreva só o que pode ser público: o assunto vai para o Claude e para a busca de notícias.</p>
          <div class="ad-bts"><button class="bt bt--pri" id="adVai">Pedir o dossiê</button><a class="bt" id="adFolha" hidden>Só a folha de dados</a></div></form>
        <div id="adAviso">${falta.length ? msg('O texto ainda não sai por aqui. Falta criar na Vercel:') + lista(falta) : ''}</div></section>
      <section class="ad-q" id="adAndamento" aria-live="polite" hidden></section>
      <section class="ad-q" id="adPronto" hidden></section>
      <section class="ad-q" id="adTodos" hidden></section>
      <section class="ad-q"><h2>Quem tem acesso</h2><p>A lista é uma planilha no Google Drive. Incluir ou tirar alguém vale em até 5 minutos. Na coluna acesso, “viewer” abre o site, e “admin” abre também esta página.</p>
        <div class="ad-bts" style="margin-top:16px"><a class="bt" href="${esc(s.planilha)}" target="_blank" rel="noopener">Abrir a planilha</a></div></section>
      <section class="ad-q"><h2>Chave de leitura</h2><p>As tarefas do Claude (resumos, discursos e dossiê) usam esta chave para ler o site quando ele está fechado. Ela não abre esta página.</p>
        <div class="ad-bts" style="margin-top:16px"><button type="button" class="bt" id="adLeitura">Copiar a chave de leitura</button></div><div id="adChave" aria-live="polite"></div></section>`;
    el('adSai').onclick = () => fetch('/api/auth/logout', { method: 'POST', credentials: 'same-origin' }).finally(() => { location.href = '/login'; });
    el('adLeitura').onclick = copiaLeitura;
    el('adPede').onsubmit = ev => { ev.preventDefault(); pede(ev.currentTarget); };
    document.addEventListener('visibilitychange', () => { if (!document.hidden && relogio) atualiza(); });
    procura(); doEndereco(); atualiza(true);
  }
  // o Safari só deixa copiar o que chega depois do clique se a cópia já tiver começado: por isso a promessa vai dentro dela
  async function copiaLeitura() {
    const vem = api('sessao?leitura=1').then(r => r.json()).then(j => j.leitura || Promise.reject(new Error('sem chave'))), onde = el('adChave');
    try {
      if (window.ClipboardItem) await navigator.clipboard.write([new ClipboardItem({ 'text/plain': vem.then(t => new Blob([t], { type: 'text/plain' })) })]);
      else await navigator.clipboard.writeText(await vem);
      onde.innerHTML = msg('Copiada. Cole no ambiente do Claude, em Network secrets, para quadropolitico.com.br.', 'ok');
    } catch (e) {
      const t = await vem.catch(() => ''); if (!t) { onde.innerHTML = msg('A chave não chegou. Recarregue a página e tente de novo.', 'erro'); return; }
      onde.innerHTML = `<label class="campo" style="max-width:640px;margin-top:14px"><span>Copie daqui</span><input class="inp" id="adLe" readonly></label>`; el('adLe').value = t; el('adLe').focus(); el('adLe').select();
    }
  }
  const cara = it => it.t === 'p' ? (P.fotoPar(it.id) ? `<img src="${P.fotoPar(it.id)}" alt="" width="36" height="36">` : '<span class="cs__sem"></span>') : it.uf ? P.bandeira(it.uf, 'band--fio') : '';
  const linha = it => it.t === 'u' ? (it.desc.split(' · ')[1] || it.desc) : it.t === 'e' ? 'Estado' : it.desc;
  const NOME = { p: 'Parlamentar', u: 'Município', e: 'Estado', o: 'Ministério' };

  // o campo de escolha: a mesma busca do cabeçalho, só com o que vira dossiê
  function procura(foco) {
    const onde = el('adAlvo'); let ops = [], ativo = -1, vez = 0, espera;
    onde.innerHTML = `<div class="ad-acha"><label class="campo"><span>Sobre quem ou o quê</span><input class="inp" id="adQ" type="search" autocomplete="off" spellcheck="false" role="combobox" aria-expanded="false" aria-controls="adSug" aria-autocomplete="list" placeholder="Nome, cidade, estado ou ministério"></label><div class="cs__sug" id="adSug" role="listbox" aria-label="Sugestões" hidden></div></div>`;
    const q = el('adQ'), s = el('adSug');
    const fecha = () => { vez++; ops = []; ativo = -1; s.hidden = true; s.innerHTML = ''; q.setAttribute('aria-expanded', 'false'); q.removeAttribute('aria-activedescendant'); };
    const marca = i => { ativo = i; [...s.querySelectorAll('[role="option"]')].forEach((o, j) => { o.setAttribute('aria-selected', j === i); if (j === i) { q.setAttribute('aria-activedescendant', o.id); o.scrollIntoView({ block: 'nearest' }); } }); };
    const sugere = async () => {
      const t = q.value.trim(), minha = ++vez; if (t.length < 2) { fecha(); return; }
      let l; try { l = await P.indiceLeve(); } catch (e) { if (minha === vez) { s.innerHTML = '<p class="cs__sug-nota">A lista de nomes não chegou. Tente de novo.</p>'; s.hidden = false; } return; }
      if (minha !== vez) return;
      ops = P.procurar(l.filter(x => TIPO[x.t]), t).itens.slice(0, 8);
      s.innerHTML = ops.length ? ops.map((it, i) => { const c = cara(it); return `<div class="cs__op${c ? ' cs__op--foto' : ''}" role="option" id="adOp${i}" data-i="${i}" aria-selected="false">${c}<span class="cs__op-rot">${esc(it.rot)}</span><span class="cs__op-desc">${esc(linha(it))}</span><span class="cs__op-tipo">${NOME[it.t]}</span></div>`; }).join('') : '<p class="cs__sug-nota">Nada com esse nome.</p>';
      s.querySelectorAll('img').forEach(im => { im.onerror = () => { im.style.visibility = 'hidden'; }; });
      s.hidden = false; q.setAttribute('aria-expanded', 'true'); if (ops.length) marca(0);
    };
    q.oninput = () => { clearTimeout(espera); espera = setTimeout(sugere, 90); };
    q.onfocus = () => { if (s.hidden) sugere(); }; q.onblur = () => setTimeout(fecha, 120);
    q.onkeydown = ev => {
      if (ev.key === 'Escape') { if (!s.hidden) { fecha(); ev.stopPropagation(); } }
      else if (ev.key === 'Enter') { ev.preventDefault(); if (ops[ativo]) escolhe(ops[ativo]); }
      else if ((ev.key === 'ArrowDown' || ev.key === 'ArrowUp') && ops.length) { ev.preventDefault(); marca((ativo + (ev.key === 'ArrowDown' ? 1 : ops.length - 1)) % ops.length); }
    };
    s.onmousedown = ev => ev.preventDefault();
    s.onclick = ev => { const o = ev.target.closest('[data-i]'); if (o) escolhe(ops[+o.dataset.i]); };
    if (foco) q.focus();
  }
  function escolhe(it, quieto) {
    alvo = it; const c = cara(it), u = new URLSearchParams({ [TIPO[it.t]]: it.id });
    el('adAlvo').innerHTML = `<div class="ad-de">${c}<p>${esc(it.rot)}<small>${esc(it.t === 'e' ? 'Estado' : linha(it))}</small></p><button type="button" class="bt" id="adTroca">Trocar</button></div>`;
    el('adAlvo').querySelectorAll('img').forEach(im => { im.onerror = () => { im.style.visibility = 'hidden'; }; });
    el('adTroca').onclick = () => { alvo = null; el('adFolha').hidden = true; history.replaceState(null, '', '/admin'); procura(true); };
    el('adFolha').hidden = false; el('adFolha').href = '/dossie?' + u;
    if (!quieto) { history.replaceState(null, '', '/admin?' + u); el('adPede').assunto.focus(); }
  }
  async function doEndereco() {
    const t = Object.keys(LETRA).find(k => P.param(k)); if (!t) return;
    const it = (await P.indiceLeve().catch(() => [])).find(x => x.t === LETRA[t] && String(x.id) === P.param(t));
    if (it && !alvo) escolhe(it, true);
  }

  // ---------- o pedido ----------
  const VELHO = 25 * 60e3, idade = p => Date.now() - Date.parse(p.quando), vivo = p => (p.estado === 'pedido' || p.estado === 'andamento') && idade(p) < 3 * 36e5;
  async function pede(f) {
    const aviso = el('adAviso'), vai = el('adVai'); if (vai.disabled) return;
    if (!alvo) { aviso.innerHTML = msg('Escolha primeiro sobre quem é o dossiê.', 'erro'); if (el('adQ')) el('adQ').focus(); return; }
    if (falta.length) { aviso.innerHTML = msg('O texto ainda não sai por aqui. Falta criar na Vercel:', 'erro') + lista(falta); return; }
    aviso.innerHTML = ''; vai.disabled = true; vai.textContent = 'Pedindo…';
    try {
      const r = await api('dossie', { method: 'POST', body: { tipo: TIPO[alvo.t], id: String(alvo.id), nome: alvo.rot, assunto: f.assunto.value } }), j = await r.json().catch(() => ({}));
      if (r.ok) { foco = j.pedido; f.assunto.value = ''; if (j.aviso) aviso.innerHTML = msg(esc(j.aviso)); pedidos = [j, ...pedidos]; andamento(); todos(); marca(); el('adAndamento').scrollIntoView({ block: 'nearest' }); }
      else aviso.innerHTML = msg(esc(j.erro || 'O pedido falhou. Tente de novo.'), 'erro');
    } catch (e) { aviso.innerHTML = msg('Sem conexão. Tente de novo.', 'erro'); }
    vai.disabled = false; vai.textContent = 'Pedir o dossiê';
  }
  const marca = () => { clearTimeout(relogio); relogio = pedidos.some(vivo) ? setTimeout(atualiza, 10000) : 0; };
  // o que está no site, mais o que este navegador já guardou. O pedido em foco abre sozinho quando fica pronto
  async function atualiza(comeco) {
    if (document.hidden && !comeco) { marca(); return; }
    clearTimeout(relogio); const antes = pedidos;
    let site = null, aviso = '';
    try { const r = await api('dossie'); if (r.ok) site = (await r.json()).pedidos; else if (r.status === 401) aviso = 'A sessão acabou. Recarregue a página para entrar de novo.'; } catch (e) { /* sem rede: tenta na próxima volta */ }
    if (aviso) { el('adAviso').innerHTML = msg(aviso, 'erro'); relogio = 0; return; }
    const meus = await guardados();
    if (site) pedidos = [...site.map(p => meus.find(m => m.pedido === p.pedido) || p), ...meus.filter(m => !site.some(p => p.pedido === m.pedido))].sort((a, b) => b.quando.localeCompare(a.quando));
    else if (!antes.length) pedidos = meus;
    if (comeco && !foco) foco = (pedidos.find(vivo) || {}).pedido || null;
    andamento(); todos(); marca();
    const p = pedidos.find(x => x.pedido === foco); if (p && p.estado === 'pronto') { foco = null; el('adAndamento').hidden = true; abre(p, true); }
  }
  function andamento() {
    const p = pedidos.find(x => x.pedido === foco), sec = el('adAndamento'); sec.hidden = !p || p.estado === 'pronto'; if (sec.hidden) return;
    const passos = p.passos && p.passos.length ? p.passos : ['O Claude recebeu o pedido. Começa em um ou dois minutos'], parado = p.estado === 'erro', demora = vivo(p) && idade(p) > VELHO;
    const html = `<h2>${esc(p.nome)}</h2><p>Pedido às ${P.dataHora(local(p.quando)).slice(-5)}. ${parado ? '' : 'Pode fechar a página: o dossiê aparece aqui quando você voltar.'}</p>
      <ul class="ad-anda">${passos.map((x, i) => `<li${!parado && i === passos.length - 1 ? ' class="agora"' : ''}>${esc(x)}</li>`).join('')}</ul>
      ${parado ? msg(`O dossiê não saiu: ${esc(p.erro)}`, 'erro') : demora ? msg('Está demorando mais que o normal. Veja na conversa do Claude o que houve.') : ''}
      ${p.sessao ? `<p style="margin-top:10px"><a class="ad-lk" href="${esc(p.sessao)}" target="_blank" rel="noopener">Ver a conversa no Claude</a></p>` : ''}`;
    if (sec.dataset.html !== html) { sec.innerHTML = html; sec.dataset.html = html; }
  }
  // o site guarda a hora em UTC; aqui ela aparece na hora de Brasília
  const local = s => new Date(s).toLocaleString('sv-SE', { timeZone: 'America/Sao_Paulo' });
  function todos() {
    const sec = el('adTodos'), l = pedidos; sec.hidden = !l.length; if (!l.length) return;
    const como = p => p.estado === 'pronto' ? '' : p.estado === 'erro' ? 'não saiu' : vivo(p) ? 'escrevendo' : 'não chegou';
    sec.innerHTML = `<h2>Pedidos</h2><p>O que você abriu fica neste navegador. O site guarda cada pedido por 7 dias.</p><ul class="ad-ult">${l.map(p => `<li><button type="button" class="ad-lk" data-abre="${esc(p.pedido)}"><span>${esc(p.nome)} <small>${esc(P.dataHora(local(p.quando)))}${como(p) ? `, ${como(p)}` : ''}</small></span></button><button type="button" class="ad-lk" data-apaga="${esc(p.pedido)}" aria-label="Apagar o dossiê de ${esc(p.nome)}">Apagar</button></li>`).join('')}</ul>`;
    sec.onclick = async ev => {
      const b = ev.target.closest('button'); if (!b) return;
      if (b.dataset.abre) { const p = pedidos.find(x => x.pedido === b.dataset.abre); if (p.estado === 'pronto') abre(p); else { foco = p.pedido; andamento(); el('adAndamento').scrollIntoView(); } return; }
      if (b.textContent === 'Apagar') { b.textContent = 'Apagar mesmo?'; setTimeout(() => { if (b.isConnected) b.textContent = 'Apagar'; }, 4000); return; }
      const id = b.dataset.apaga; b.disabled = true;
      try { const r = await api('dossie?pedido=' + id, { method: 'DELETE' }); if (!r.ok) throw 0; await apaga(id); } catch (e) { b.disabled = false; b.textContent = 'Não apagou. Tentar de novo'; return; }
      pedidos = pedidos.filter(x => x.pedido !== id); if (foco === id) foco = null; if (atual && atual.pedido === id) { atual = null; el('adPronto').hidden = true; }
      andamento(); todos();
    };
  }
  async function abre(p, sozinho) {
    const sec = el('adPronto'); sec.hidden = false; atual = p;
    if (!p.texto) {
      sec.innerHTML = `<h2>${esc(p.nome)}</h2><p class="carregando">Juntando o texto e a folha de dados…</p>`;
      try {
        const r = await api(`dossie?pedido=${p.pedido}&texto=1`), t = await r.json().catch(() => ({})); if (!r.ok) throw Object.assign(new Error(t.erro || 'O texto não chegou.'), { meu: true });
        const d = { ...p, ...t, folha: await folhaDeDados(p.tipo, p.id) }; await guarda(d); pedidos = pedidos.map(x => x.pedido === d.pedido ? d : x);
        if (atual !== p) return; atual = d;
      } catch (e) { if (atual === p) sec.innerHTML = `<h2>${esc(p.nome)}</h2>${msg(`${esc(e.meu ? e.message : 'O dossiê não abriu.')} Tente de novo na lista de pedidos.`, 'erro')}`; if (!e.meu) console.warn('[admin]', e); return; }
    }
    await mostra(); if (!sozinho || sec.getBoundingClientRect().top > innerHeight) sec.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' });
  }
  // a folha de dados sai da página /dossie de verdade, aberta fora da vista
  async function folhaDeDados(tipo, id) {
    const f = document.createElement('iframe'); f.className = 'ad-oculta'; f.tabIndex = -1; f.title = 'Folha de dados'; f.setAttribute('aria-hidden', 'true'); f.src = `/dossie?${tipo}=${encodeURIComponent(id)}&junto=1`;
    document.body.append(f);
    try {
      for (let i = 0; i < 300; i++) {
        const w = f.contentWindow, d = f.contentDocument;
        if (w && w.P && w.P.folha) return await w.P.folha();
        if (d && d.querySelector('#dossie .erro, #dossie .ausente')) break;
        await new Promise(r => setTimeout(r, 200));
      }
      throw Object.assign(new Error('A folha de dados não abriu.'), { meu: true });
    } finally { f.remove(); }
  }

  // ---------- o documento ----------
  // a maior letra em que o texto cabe nas duas páginas dele; se nem na menor couber, quem lê fica sabendo
  async function letraQueCabe(d, secoes, base, css) {
    const f = document.createElement('iframe'); f.className = 'ad-oculta'; f.setAttribute('aria-hidden', 'true'); f.tabIndex = -1; f.title = 'Medida do texto'; f.setAttribute('sandbox', 'allow-same-origin'); document.body.append(f);
    try {
      for (const px of D.LETRAS) {
        await new Promise(ok => { f.onload = ok; f.srcdoc = D.monta(secoes, base, { folha: d.folha, css, nome: d.nome, marca: P.CFG.nome, dia: d.dia, px }); });
        await f.contentDocument.fonts.ready;
        if (D.cabe(f.contentDocument)) return [px, true];
      }
      return [D.LETRAS[D.LETRAS.length - 1], false];
    } finally { f.remove(); }
  }
  let folhaCss = null;
  const cssDoTexto = () => folhaCss || (folhaCss = fetch(document.querySelector('link[href*="/dossie-texto.css"]').href).then(r => r.ok ? r.text() : Promise.reject(new Error('estilo'))).catch(e => { folhaCss = null; throw e; }));
  function confere(d, texto) {
    const base = { ...d.fatos }; d.achados.forEach(a => { base[a.c] = D.daNoticia(a); });
    let secoes; try { secoes = D.le(texto); } catch (e) { return { erros: [e.message], avisos: [] }; }
    return { base, secoes, ...D.confere(secoes, base, `${d.nome} ${d.sub} ${P.CFG.nome}`), ...(secoes.length ? {} : { erros: ['o texto está vazio'] }) };
  }
  async function mostra() {
    const d = atual, sec = el('adPronto'), c = confere(d, d.texto); sec.hidden = false;
    if (c.erros.length) { sec.innerHTML = `<h2>${esc(d.nome)}</h2>${msg('O texto não passou na conferência e não foi montado.', 'erro')}<ul class="ad-lista">${c.erros.map(x => `<li>${esc(x)}</li>`).join('')}</ul>`; return; }
    let px, coube, html;
    try { const css = await cssDoTexto(); [px, coube] = await letraQueCabe(d, c.secoes, c.base, css); html = D.monta(c.secoes, c.base, { folha: d.folha, css, nome: d.nome, marca: P.CFG.nome, dia: d.dia, px }); }
    catch (e) { sec.innerHTML = msg('O texto está pronto, mas a página não conseguiu montar o arquivo. Recarregue e abra o dossiê na lista de pedidos.', 'erro'); console.warn('[admin]', e); return; }
    if (d !== atual) return;
    const nums = c.secoes.flatMap(s => s.b.flatMap(b => D.numeros(b.t))).length, arq = D.arquivo(d.nome, d.dia), toque = matchMedia('(pointer:coarse)').matches;
    sec.innerHTML = `<h2>${esc(d.nome)}</h2><p>${num(nums)} números e datas conferidos com ${num(Object.keys(d.fatos).length)} fatos do site e ${d.achados.length === 1 ? '1 notícia' : `${num(d.achados.length)} notícias`}. Levou ${num(Math.max(1, Math.round((Date.parse(d.pronto) - Date.parse(d.quando)) / 6e4)))} min.</p>
      ${d.fora ? msg(`${d.fora === 1 ? 'Um parágrafo não passou' : `${num(d.fora)} parágrafos não passaram`} na conferência e ${d.fora === 1 ? 'ficou' : 'ficaram'} de fora.`) : ''}${coube ? '' : msg('O texto passa das duas páginas dele na impressão. Corte um pouco em “Editar o texto”.')}
      <div class="ad-bts" style="margin-top:18px"><button type="button" class="bt bt--pri" id="adImp">Imprimir ou PDF</button><button type="button" class="bt" id="adHtml">Baixar em HTML</button><button type="button" class="bt" id="adEnv" hidden>Enviar</button><button type="button" class="bt" id="adEdita" aria-expanded="false">Editar o texto</button></div>
      <div class="ad-ed" id="adEd" hidden></div><iframe class="ad-doc" id="adDoc" sandbox="allow-same-origin allow-modals allow-popups allow-popups-to-escape-sandbox" title="Dossiê: ${esc(d.nome)}"></iframe>
      ${c.avisos.length ? `<details class="mais" style="margin-top:18px"><summary class="lnk">Para olhar antes de usar (${num(c.avisos.length)})</summary><ul class="ad-lista" style="margin-top:8px">${c.avisos.map(x => `<li>${esc(x)}</li>`).join('')}</ul></details>` : ''}`;
    const doc = el('adDoc'), blob = () => new Blob([html], { type: 'text/html' }); doc.srcdoc = html;
    el('adHtml').onclick = () => { const x = URL.createObjectURL(blob()), a = document.createElement('a'); a.href = x; a.download = arq + '.html'; a.click(); setTimeout(() => URL.revokeObjectURL(x), 6e4); };
    // no telefone, imprimir um quadro dentro da página imprime a página inteira: o documento abre sozinho numa aba
    el('adImp').onclick = () => {
      if (toque) { const x = URL.createObjectURL(blob()), w = window.open(x); if (w) w.addEventListener('load', () => setTimeout(() => w.print(), 300)); else el('adHtml').click(); setTimeout(() => URL.revokeObjectURL(x), 6e5); return; }
      const t = document.title; document.title = arq; doc.contentWindow.focus(); doc.contentWindow.print(); setTimeout(() => { document.title = t; }, 500);
    };
    const leva = () => new File([html], arq + '.html', { type: 'text/html' });
    if (toque && navigator.canShare && navigator.canShare({ files: [leva()] })) { el('adEnv').hidden = false; el('adEnv').onclick = () => navigator.share({ files: [leva()], title: `Dossiê: ${d.nome}` }).catch(e => { if (e.name !== 'AbortError') el('adHtml').click(); }); }
    el('adEdita').onclick = () => edita(d);
  }
  function edita(d) {
    const e = el('adEd'), b = el('adEdita'), abre = e.hidden; e.hidden = !abre; b.setAttribute('aria-expanded', abre); if (!abre) { e.innerHTML = ''; return; }
    e.innerHTML = `<p class="nota">Os códigos entre colchetes ligam a frase à fonte: F é fato do site, E é notícia. Número que não está na fonte citada não passa.</p><textarea id="adTxt" aria-label="Texto do dossiê" spellcheck="true"></textarea><div id="adEdMsg"></div><div class="ad-bts"><button type="button" class="bt bt--pri" id="adRefaz">Conferir e montar</button><button type="button" class="bt" id="adVolta">Desistir</button></div>`;
    el('adTxt').value = d.texto; el('adTxt').focus(); el('adVolta').onclick = () => edita(d);
    el('adRefaz').onclick = async () => {
      const t = el('adTxt').value, c = confere(d, t);
      if (c.erros.length) { el('adEdMsg').innerHTML = msg('Corrija ou apague estes pontos:', 'erro') + `<ul class="ad-lista" style="margin-top:10px">${c.erros.map(x => `<li>${esc(x)}</li>`).join('')}</ul>`; return; }
      atual = { ...d, texto: t, fora: 0 }; pedidos = pedidos.map(x => x.pedido === d.pedido ? atual : x); await guarda(atual); mostra();
    };
  }
  // ---------- começo ----------
  (async () => {
    let s; try { const r = await api('sessao'); s = r.status === 404 ? { ligado: false } : r.ok ? await r.json() : null; } catch (e) { s = null; }
    if (!s) { so(msg('A entrada não respondeu. Recarregue a página.', 'erro')); return; }
    if (!s.ligado) so(msg('Esta página ainda não está ligada.') + (s.falta && s.falta.length ? `<p style="margin:18px 0 8px">Falta criar na Vercel:</p>${lista(s.falta)}` : ''));
    else if (s.outro) so(msg(`${esc(s.outro)} entra no site, mas não nesta página.`));
    else if (!s.email) location.replace('/login?err=entre&next=' + encodeURIComponent(location.pathname + location.search));
    else tela(s);
  })();
})();
