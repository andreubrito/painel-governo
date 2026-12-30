/* Entrada por link no e-mail (api/auth), como no Panorama Eleitoral. ?next= é a página que a pessoa queria abrir. */
(function () {
  'use strict';
  const ERROS = {
    entre: 'Entre para continuar.', vencido: 'O link passou dos 7 dias. Peça outro.', invalido: 'O link chegou incompleto ou é antigo. Peça outro.', fora: 'Este e-mail não está mais na lista de acesso.',
    lista: 'O site não conseguiu ler a lista de acesso. Abra o link de novo em alguns minutos.',
  };
  document.addEventListener('DOMContentLoaded', async () => {
    const msg = document.getElementById('loginMsg'), form = document.getElementById('loginForm'), bt = document.getElementById('loginBt'), campo = document.getElementById('loginEmail');
    const mostra = (txt, tipo) => { msg.innerHTML = `<p class="msg ${tipo ? 'msg--' + tipo : ''}" role="${tipo === 'erro' ? 'alert' : 'status'}">${P.esc(txt)}</p>`; };
    const next = /^\/(?![/\\])/.test(P.param('next') || '') ? P.param('next') : '/', err = P.param('err');
    // sem o que pedir, o formulário vira um botão só, que abre o site
    const soAbre = txt => { mostra(txt); campo.closest('.campo').hidden = true; bt.textContent = 'Abrir o site'; form.onsubmit = ev => { ev.preventDefault(); location.href = next; }; };
    if (ERROS[err]) mostra(ERROS[err], err === 'entre' ? '' : 'erro');
    form.onsubmit = async ev => {
      ev.preventDefault();
      const email = campo.value.trim();
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { mostra('Digite um e-mail válido.', 'erro'); campo.focus(); return; }
      bt.disabled = true; bt.textContent = 'Enviando…';
      try {
        const r = await fetch('/api/auth/request', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ email, next }) }), j = await r.json().catch(() => ({}));
        mostra(j.mensagem || j.erro || 'O pedido falhou. Tente de novo.', r.ok ? 'ok' : 'erro');
      } catch (e) { mostra('Sem conexão. Tente de novo.', 'erro'); }
      bt.disabled = false; bt.textContent = 'Receber o link';
    };
    const eu = await fetch('/api/auth/me', { cache: 'no-store' }).then(r => r.ok ? r.json() : null).catch(() => null);
    if (eu && eu.email) soAbre(`Você já entrou como ${eu.email}.`);
    else if (eu && !eu.ligado) { if (P.CFG.demo) soAbre('O login por e-mail ainda não está ligado. Até lá, o site fica aberto, só com dado público.'); else mostra('O login por e-mail está desligado. Avise quem administra o site.', 'erro'); }
  });
})();
