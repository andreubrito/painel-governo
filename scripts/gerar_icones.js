// Os ícones do site a partir do símbolo de site/favicon.svg: node scripts/gerar_icones.js
//   favicon.ico     16, 32 e 48 pixels, sem fundo: a aba do Safari e de quem não lê SVG
//   icone-180.png   tela inicial do celular (o aparelho arredonda os cantos)
//   icone-512.png   prévia do link nas mensagens
// O símbolo também está escrito em site/parciais/topo.html, com as cores dos tokens. Mudou o desenho aqui, mude lá.
const fs = require('fs'), path = require('path'), { chromium } = require('playwright');
const SITE = path.join(__dirname, '..', 'site'), svg = fs.readFileSync(path.join(SITE, 'favicon.svg'), 'utf8');
const traco = svg.match(/<path d="([^"]+)"/)[1], cor = svg.match(/path\{fill:(#\w+)\}/)[1];
// o símbolo ocupa de 1 a 15 na malha de 16; no ícone com fundo, ele fica com pouco mais da metade do lado
const solto = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path fill="${cor}" d="${traco}"/></svg>`;
const cheio = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-4.5 -4.5 25 25"><path fill="${cor}" d="M-5-5h26v26H-5z"/><path fill="#fff" d="${traco}"/></svg>`;

(async () => {
  const nav = await chromium.launch();
  const png = async (desenho, lado) => {
    const pg = await nav.newPage({ viewport: { width: lado, height: lado }, deviceScaleFactor: 1 });
    await pg.setContent(`<style>*{margin:0}svg{display:block;width:${lado}px;height:${lado}px}</style>${desenho}`);
    const b = await pg.screenshot({ omitBackground: true }); await pg.close(); return b;
  };
  for (const lado of [180, 512]) fs.writeFileSync(path.join(SITE, `icone-${lado}.png`), await png(cheio, lado));
  const lados = [16, 32, 48], imgs = []; for (const l of lados) imgs.push(await png(solto, l));
  const cab = Buffer.alloc(6 + 16 * imgs.length); cab.writeUInt16LE(1, 2); cab.writeUInt16LE(imgs.length, 4);
  let onde = cab.length;
  imgs.forEach((b, i) => { const o = 6 + 16 * i; cab[o] = cab[o + 1] = lados[i]; cab.writeUInt16LE(1, o + 4); cab.writeUInt16LE(32, o + 6); cab.writeUInt32LE(b.length, o + 8); cab.writeUInt32LE(onde, o + 12); onde += b.length; });
  fs.writeFileSync(path.join(SITE, 'favicon.ico'), Buffer.concat([cab, ...imgs]));
  await nav.close();
})();
