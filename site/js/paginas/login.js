/* Login por link mágico (mesmo fluxo do Panorama Eleitoral) */
(function () {
  'use strict';
  const ERROS = {
    auth: 'Entre para continuar.', expired: 'O link expirou. Peça um novo.', invalid: 'Link inválido ou já usado. Peça um novo.',
    missing: 'Link incompleto. Peça um novo.', revoked: 'Seu acesso foi retirado da lista.', error: 'Não foi possível conferir a lista de acesso agora. Tente em alguns minutos.',
  };
  document.addEventListener('DOMContentLoaded', () => {
    const msg = document.getElementById('loginMsg');
    const form = document.getElementById('loginForm');
    const mostra = (txt, tipo) => { msg.innerHTML = `<p class="msg ${tipo ? 'msg--' + tipo : ''}" role="status">${P.esc(txt)}</p>`; };
    if (P.CFG.demo) {
      mostra('Modo de demonstração: o login por e-mail ainda não está ligado. Até lá, o endereço principal fica aberto, só com dado público.', '');
      form.querySelector('button').textContent = 'Entrar no painel';
      form.onsubmit = ev => { ev.preventDefault(); location.href = P.param('next') || '/'; };
      return;
    }
    const err = P.param('err');
    if (err && ERROS[err]) mostra(ERROS[err], err === 'auth' ? '' : 'erro');
    form.onsubmit = async ev => {
      ev.preventDefault();
      const email = document.getElementById('loginEmail').value.trim();
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { mostra('Digite um e-mail válido.', 'erro'); return; }
      const bt = document.getElementById('loginBt');
      bt.disabled = true; bt.textContent = 'Enviando…';
      try {
        const r = await fetch('/api/auth/request', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ email }) });
        const j = await r.json().catch(() => ({}));
        mostra(j.message || (r.ok ? 'Se este e-mail estiver autorizado, você receberá um link de acesso em instantes.' : 'Erro ao enviar. Tente de novo.'), r.ok ? 'ok' : 'erro');
      } catch (e) { mostra('Sem conexão. Tente de novo.', 'erro'); }
      bt.disabled = false; bt.textContent = 'Receber link de acesso';
    };
  });
})();
