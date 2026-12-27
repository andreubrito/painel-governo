/* O painel mudou de endereço. Quem abre um endereço antigo vai para a mesma página no novo e leva o que guardou neste navegador
   (itens acompanhados, cenários e desenho de blocos), que o navegador separa por endereço. Entra escrito em cada página, antes dos
   outros scripts, enquanto config/site.json tiver "enderecos_antigos". */
(function () {
  const { endereco, antigos } = window.PAINEL, L = location, LEVADO = 'painel-governo:levado';
  // o que identifica um item de cada lista; o desenho de blocos é um só
  const CHAVES = { 'painel-governo:acompanhar': x => x.tipo + '|' + x.id, 'pe-coalizoes-cenarios': x => x.id, 'pe-comissoes-desenho': null };
  const ler = ch => JSON.parse(localStorage.getItem(ch));

  if (antigos.includes(L.host)) {
    let ancora = L.hash;
    try {
      const txt = JSON.stringify(Object.fromEntries(Object.keys(CHAVES).map(ch => [ch, ler(ch)]).filter(([, v]) => v && v.length !== 0)));
      // o mesmo conteúdo vai uma vez só: o que a pessoa apagar no endereço novo não volta quando ela abrir um link antigo
      if (txt !== '{}' && txt !== localStorage.getItem(LEVADO)) {
        localStorage.setItem(LEVADO, txt);
        ancora = `#trouxe=${encodeURIComponent(txt)}&${ancora.slice(1)}`;
      }
    } catch (e) { /* navegador sem armazenamento: não há o que levar */ }
    // o endereço novo só aceita o que vem daqui, e para saber isso precisa receber a origem, que o cabeçalho do site esconde
    document.head.insertAdjacentHTML('beforeend', '<meta name="referrer" content="origin">');
    L.replace(endereco + L.pathname + L.search + ancora);
    return;
  }

  const m = /^#trouxe=([^&]*)&(.*)$/.exec(L.hash);
  if (!m) return;
  history.replaceState(null, '', L.pathname + L.search + (m[2] && '#' + m[2]));
  if (!antigos.some(a => document.referrer === `https://${a}/`)) return;
  try {
    const veio = JSON.parse(decodeURIComponent(m[1]));
    Object.keys(CHAVES).filter(ch => veio[ch]).forEach(ch => {
      const id = CHAVES[ch], ja = ler(ch);
      if (id) localStorage.setItem(ch, JSON.stringify((ja || []).concat(veio[ch].filter(x => !(ja || []).some(y => id(x) === id(y))))));
      else if (!ja) localStorage.setItem(ch, JSON.stringify(veio[ch]));
    });
  } catch (e) { /* navegador sem armazenamento, ou lista estragada: a página abre sem ela */ }
})();
