/* O que a tarefa do Claude usa para escrever um dossiê pedido na página /admin e devolver o texto (o roteiro é TAREFA.md, ao lado):
     node ferramentas/dossie/tarefa.js comeca <pedido.json>      reúne os fatos numa pasta e diz qual é
     node ferramentas/dossie/tarefa.js le <pasta> <endereço…>    lê notícias, como ler.js, e conta à página o que foi lido
     node ferramentas/dossie/tarefa.js entrega <pasta>           confere tudo e devolve o texto; com --podar, deixa fora o que não passa
     node ferramentas/dossie/tarefa.js desiste <pasta> "motivo"  diz à página por que não vai sair
   pedido.json é o pedido como chegou: { pedido, tipo, id, nome, assunto, entrega, chave }. A chave vale para um pedido só, por 3 horas. */
'use strict';
const fs = require('fs'), os = require('os'), path = require('path'), { execFile } = require('child_process');
const D = require('../../site/js/dossie/texto.js'), { le, mostra } = require('./ler.js'), { confere } = require('./montar.js');
const CFG = JSON.parse(fs.readFileSync(path.join(__dirname, '../../config/site.json'), 'utf8'));
const [ordem, onde, ...resto] = process.argv.slice(2), dorme = ms => new Promise(r => setTimeout(r, ms));

// a chave só sai para o site do painel, uma prévia dele ou a máquina de teste
function pedido(arq) {
  const p = JSON.parse(fs.readFileSync(arq, 'utf8')), u = new URL(p.entrega), local = /^(localhost|127\.0\.0\.1)$/.test(u.hostname);
  if (u.pathname !== '/api/admin/entrega' || !(local || u.protocol === 'https:' && (u.host === new URL(CFG.endereco).host || /^painel-governo-[a-z0-9-]+\.vercel\.app$/.test(u.host)))) throw new Error('o endereço de entrega não é o do site');
  if (!p.chave || !p.tipo || !p.id) throw new Error('o pedido está incompleto');
  return p;
}
// pelo curl, que passa pela saída da máquina da nuvem. O corpo e a chave vão pela entrada, para não aparecerem na lista de processos
const envia = (p, corpo) => new Promise(ok => {
  const c = execFile('curl', ['-sS', '-m', '60', '-X', 'POST', '-K', '-', '-w', '\n%{http_code}'], (e, s) => { const i = String(s).lastIndexOf('\n'); ok({ cod: +String(s).slice(i + 1) || 0, txt: String(s).slice(0, Math.max(0, i)), erro: e && String(e.message).split('\n').pop() }); });
  const q = t => `"${String(t).replace(/\\/g, '\\\\').replace(/"/g, '\\"').replace(/\n/g, '\\n')}"`;
  c.stdin.end(`url = ${q(p.entrega)}\nheader = "content-type: application/json"\nheader = ${q('authorization: Bearer ' + p.chave)}\ndata-raw = ${q(JSON.stringify(corpo))}\n`);
});
// o aviso de andamento não pode atrapalhar a escrita: tenta uma vez e segue. A entrega insiste
async function passo(p, t) { const r = await envia(p, { e: 'passo', t: t.slice(0, 300) }); if (r.cod === 410) { console.error('O pedido foi apagado na página: pare aqui.'); process.exit(3); } }
async function insiste(p, corpo) {
  let r; for (const s of [0, 10, 30, 60, 120]) { await dorme(s * 1000); r = await envia(p, corpo); if (r.cod === 200) return r; if ([400, 401, 410].includes(r.cod)) break; }
  throw new Error(`o site não recebeu (${r.cod || r.erro}): ${r.txt.slice(0, 200)}`);
}

const ORDENS = {
  async comeca() {
    const p = pedido(onde), base = process.env.PAINEL_DOSSIES || path.join(os.tmpdir(), 'dossies'); fs.mkdirSync(base, { recursive: true });
    await passo(p, 'Reunindo os fatos no site');
    const r = await new Promise(ok => execFile(process.execPath, [path.join(__dirname, 'reunir.js'), p.id], { env: { ...process.env, PAINEL_DOSSIES: base }, maxBuffer: 1e7 }, (e, s, x) => ok({ e, s: String(s).trim(), x: String(x).trim() })));
    if (r.e) throw new Error(r.x || r.e.message);
    const [conta, dir] = r.s.split('\n'); fs.writeFileSync(path.join(dir, 'pedido.json'), JSON.stringify(p), { mode: 0o600 });
    await passo(p, `${(conta.match(/\d+ fatos/) || ['Fatos'])[0]} reunidos. Procurando notícias`);
    console.log(`${r.s}\nAssunto da reunião: ${p.assunto || '(não foi dito)'}`);
  },
  async le() {
    const p = pedido(path.join(onde, 'pedido.json'));
    for (const u of resto) try { const x = await le(u); console.log(mostra(u, x)); await passo(p, `Leu: ${x.titulo.slice(0, 200)}${x.veiculo ? ` (${x.veiculo.slice(0, 60)})` : ''}`); } catch (e) { console.log(`\n=== NÃO LEU ${u}: ${e.message}`); }
  },
  async entrega() {
    const p = pedido(path.join(onde, 'pedido.json')), c = await confere(onde); let { secoes, base, achados } = c, fora = 0;
    if (c.erros.length) {
      if (!resto.includes('--podar')) { console.error(`${c.erros.length} erro(s). Corrija texto.md ou achados.json e entregue de novo:\n${c.erros.map(x => '  ' + x).join('\n')}`); process.exitCode = 1; return; }
      const boa = Object.fromEntries(Object.entries(base).filter(([k]) => !c.ruins.has(k))); ({ secoes, fora } = D.poda(secoes, boa, c.conhecido));
      if (secoes.length < 3) { console.error('Sobrou pouco depois da poda. Reescreva ou desista, com o motivo.'); process.exitCode = 1; return; }
      achados = achados.filter(a => !c.ruins.has(a.c));
    }
    await insiste(p, { e: 'fim', nome: c.J.nome, sub: c.J.sub, dia: c.J.dia, fatos: c.J.fatos, achados, texto: D.escreve(secoes), fora });
    console.log(`Entregue${fora ? `, sem ${fora} parágrafo(s) que não passaram` : ''}. ${c.avisos.length ? `Avisos, que quem pediu também vê:\n${c.avisos.map(x => '  ' + x).join('\n')}` : ''}`);
  },
  async desiste() { await insiste(pedido(path.extname(onde) === '.json' ? onde : path.join(onde, 'pedido.json')), { e: 'erro', t: resto.join(' ').slice(0, 400) || 'A tarefa parou sem dizer o motivo.' }); console.log('A página foi avisada.'); },
};
if (!Object.hasOwn(ORDENS, ordem || '') || !onde) { console.error('Use: tarefa.js comeca|le|entrega|desiste. Veja o alto do arquivo.'); process.exit(1); }
ORDENS[ordem]().catch(e => { console.error('Falhou:', e.message); process.exit(1); });
