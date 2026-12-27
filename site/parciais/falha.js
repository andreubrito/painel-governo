/* Se um arquivo de programa não chega (rede ruim ou bloqueio do órgão) ou para por um erro, a página não fica em "Carregando…" para
   sempre: no lugar entra o aviso com "Tentar de novo". Entra escrito em cada página, antes dos outros scripts. A falta de um
   dado é outra coisa e já tem aviso próprio (P.falha). */
(function () {
  let motivo = '';
  const avisa = () => motivo && document.querySelectorAll('#conteudo .carregando').forEach(e => {
    e.className = 'erro';
    e.innerHTML = motivo + ' <button type="button" class="lnk">Tentar de novo</button>';
    e.querySelector('button').onclick = () => location.reload();
  });
  const pronta = f => document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', f) : f();
  addEventListener('error', ev => {
    const arq = ev.target && ev.target.tagName === 'SCRIPT' ? ev.target.src : '';
    if (arq.includes('/js/')) { motivo = 'Parte desta página não chegou. Pode ser a conexão ou um bloqueio da rede.'; pronta(avisa); }
    // erro no meio do programa: espera um pouco, porque o conteúdo ainda pode chegar
    else if (!arq && !motivo && String(ev.filename).includes('/js/')) { motivo = 'Esta página parou por um erro.'; pronta(() => setTimeout(avisa, 2000)); }
  }, true);
})();
