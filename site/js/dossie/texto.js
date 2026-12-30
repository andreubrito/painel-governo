/* O texto do dossiê de reunião: lê o texto.md, confere cada número com os fatos citados e desenha as páginas.
   Só trabalha com texto, sem arquivo nem navegador: a mesma regra vale na página /admin e na linha de comando (ferramentas/dossie/montar.js).

   texto.md:  # Seção  |  ## Assunto  |  parágrafo com a origem no fim da frase [F3 F7 E1]  |  - item  |  **número em destaque**
   F = fato do site (fatos.json); E = notícia ou documento lido fora dele (com o trecho literal). */
(function (raiz, f) { if (typeof module === 'object') module.exports = f(); else raiz.DOSSIE = f(); })(typeof window === 'undefined' ? this : window, function () {
  'use strict';
  const CIT = /\s*\[((?:[FE]\d+[\s,]*)+)\]/g, MES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
  const codigos = t => [...t.matchAll(CIT)].flatMap(m => m[1].match(/[FE]\d+/g)), semCit = t => t.replace(CIT, ''), p2 = x => String(x).padStart(2, '0');
  const plano = t => String(t).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[“”"'’‘]/g, '').replace(/\s+/g, ' ');

  function le(md) {
    const s = []; let sec = null, ass = null;
    md.replace(/<!--[\s\S]*?-->/g, '').split(/\n\s*\n|\n(?=[#-])/).map(x => x.trim().replace(/\s*\n\s*/g, ' ')).filter(Boolean).forEach(b => {
      const m = b.match(/^(##?|-)\s+(.*)$/), k = m ? m[1] : 'p', t = m ? m[2] : b;
      if (k === '#') { s.push(sec = { t, b: [] }); ass = null; return; }
      if (!sec) throw new Error('o texto começa antes da primeira seção (# título)');
      if (k === '##') { sec.b.push(ass = { k: 'h', t, cit: [] }); return; }
      const c = codigos(t); if (ass) ass.cit.push(...c);
      sec.b.push({ k: k === '-' ? 'i' : 'p', t, cit: c });
    });
    return s;
  }

  // datas, projetos e números de um trecho, com a precisão com que foram escritos
  function numeros(t) {
    const o = []; t = semCit(t).replace(/[\u00a0\u202f]/g, ' ').replace(/nº (\d[\d.]*), ?de (\d{4})/g, '$1/$2');   // “Projeto de Lei nº 4.675, de 2025” é o PL 4675/2025
   
    const tira = (re, f) => { t = t.replace(re, (...m) => { o.push(f(m)); return ' ; '; }); };
    tira(/\b(\d{1,2})\/(\d{1,2})\/(\d{4})\b/g, m => ({ k: 'dia', a: m[3], m: p2(m[2]), d: p2(m[1]), t: m[0] }));
    tira(new RegExp(`\\b(\\d{1,2})º? de (${MES.join('|')})(?: de (\\d{4}))?`, 'gi'), m => ({ k: 'dia', a: m[3] || '', m: p2(MES.indexOf(m[2].toLowerCase()) + 1), d: p2(m[1]), t: m[0] }));
    tira(new RegExp(`\\b(${MES.join('|')}) de (\\d{4})\\b`, 'gi'), m => ({ k: 'dia', a: m[2], m: p2(MES.indexOf(m[1].toLowerCase()) + 1), d: '', t: m[0] }));
    tira(/\b(\d{1,3}(?:\.\d{3})+|\d+)\/(\d{4})\b/g, m => ({ k: 'proj', v: `${m[1].replace(/\./g, '')}/${m[2]}`, t: m[0] }));
    tira(/(R\$ ?|US\$ ?)?(\d{1,3}(?:\.\d{3})+|\d+)(,\d+)?(?:\s?(%|por cento)|\s(mil|mi|milhão|milhões|bi|bilhão|bilhões)(?![\wà-ú]))?/g, m => {
      const esc = { mil: 1e3, mi: 1e6, milhão: 1e6, milhões: 1e6, bi: 1e9, bilhão: 1e9, bilhões: 1e9 }[m[5]] || 1, dec = m[3] ? m[3].length - 1 : 0;
      return { k: m[4] ? 'pct' : 'num', v: parseFloat(m[2].replace(/\./g, '') + (m[3] || '').replace(',', '.')) * esc, p: esc / 10 ** dec, arred: !!(m[4] || esc > 1 || dec), t: m[0].trim() };
    });
    return o;
  }
  const bate = (x, y) => {
    if (x.k === 'dia') return y.k === 'dia' && (!x.a || x.a === y.a) && x.m === y.m && (!x.d || x.d === y.d);
    if (x.k === 'proj') return y.k === 'proj' && x.v === y.v;
    if (y.k === 'dia') return x.k === 'num' && !x.arred && String(x.v) === y.a;               // só o ano
    if (y.k === 'proj') return x.k === 'num' && !x.arred && y.v.endsWith('/' + x.v);
    if ((x.k === 'pct') !== (y.k === 'pct')) return false;
    return x.arred || y.arred ? Math.abs(x.v - y.v) <= x.p / 2 + 1e-9 * Math.max(1, x.v) : x.v === y.v;
  };

  // erros impedem o documento de sair; avisos são para quem escreveu olhar
  const PALAVRA = /\b(dois|duas|três|quatro|cinco|seis|sete|oito|nove|dez|onze|doze|metade|dobro|triplo|maioria|terço|quarto|único|única|primeir[oa]|últim[oa])\b/gi;
  function confere(secoes, base, conhecido) {
    const erros = [], avisos = [], ruins = new Set(), inicio = t => `“${semCit(t).slice(0, 70)}…”`;
    secoes.forEach(s => s.b.forEach(b => {
      const antes = erros.length; trecho(s, b); if (erros.length > antes) ruins.add(b);
    }));
    function trecho(s, b) {
      if (/^o que falta/i.test(s.t) && !b.cit.length) { const x = numeros(b.t); if (x.length) erros.push(`${inicio(b.t)}: número sem fonte: ${x.map(y => y.t).join(', ')}`); return; }   // o que não se achou não tem fonte, e por isso não leva número
      const falta = b.cit.filter(c => !base[c]); if (falta.length) erros.push(`${inicio(b.t)}: código sem fato: ${[...new Set(falta)].join(', ')}`);
      const fs = [...new Set(b.cit)].map(c => base[c]).filter(Boolean), txt = fs.map(f => `${f.t} ${f.d ? f.d.split('-').reverse().join('/') : ''}`).join(' \n '), ys = numeros(txt);
      if (b.k === 'h') { numeros(b.t).forEach(x => { if (!numeros(s.b.filter(y => y.cit).flatMap(y => y.cit).map(c => (base[c] || {}).t || '').join(' ')).some(y => bate(x, y))) erros.push(`título ${inicio(b.t)}: ${x.t} não está nos fatos`); }); return; }
      if (!b.cit.length) erros.push(`${inicio(b.t)}: parágrafo sem fonte`);
      const ultima = semCit(b.t.slice(b.t.lastIndexOf(']') + 1)).replace(/[\s.”"*]/g, ''); if (b.cit.length && ultima.length > 3) erros.push(`${inicio(b.t)}: a última frase não tem fonte`);
      numeros(b.t).forEach(x => { if (!ys.some(y => bate(x, y))) erros.push(`${inicio(b.t)}: “${x.t}” não está nos fatos citados (${[...new Set(b.cit)].join(' ')})`); });
      const pal = [...new Set((semCit(b.t).match(PALAVRA) || []).map(x => x.toLowerCase()))]; if (pal.length) avisos.push(`${inicio(b.t)}: confira ${pal.join(', ')}`);
      const onde = plano(`${txt} ${fs.map(f => f.f).join(' ')} ${conhecido} Câmara Senado Plenário Congresso Nacional Brasil governo`), nomes = [...semCit(b.t).matchAll(/(?<![.!?:“]\s|^)\b[A-ZÀ-Ú][\wà-ú]+(?:\s(?:d[aeo]s?\s|e\s)?[A-ZÀ-Ú][\wà-ú]+)*/g)].flatMap(m => m[0].split(' e ')).filter(x => !onde.includes(plano(x)));
      if (nomes.length) avisos.push(`${inicio(b.t)}: nome fora dos fatos citados: ${[...new Set(nomes)].join(', ')}`);
    }
    return { erros, avisos, ruins };
  }

  const escreve = secoes => secoes.map(s => `# ${s.t}\n\n${s.b.map(b => ({ h: '## ', i: '- ' }[b.k] || '') + b.t).join('\n\n')}`).join('\n\n') + '\n';
  // quanto texto o leitor vê, sem os códigos: o documento é para ler de passagem
  const TAMANHO = 3300, tamanho = secoes => secoes.reduce((a, s) => a + s.b.reduce((x, b) => x + semCit(b.t).replace(/\*\*/g, '').length, 0), 0);
  // fica só o que passa na conferência. O assunto com título reprovado, ou que ficou sem texto, sai inteiro
  function poda(secoes, base, conhecido) {
    let fora = 0;
    for (let s = secoes; ; s = le(escreve(s))) {
      const { ruins } = confere(s, base, conhecido); if (!ruins.size) return { secoes: s, fora };
      fora += ruins.size;
      s = s.map(x => {
        const assuntos = x.b.reduce((l, b) => { if (b.k === 'h' || !l.length) l.push([]); l[l.length - 1].push(b); return l; }, []);
        return { t: x.t, b: assuntos.filter(a => !(a[0].k === 'h' && ruins.has(a[0]))).map(a => a.filter(b => !ruins.has(b))).filter(a => a.some(b => b.k === 'p' || b.k === 'i')).flat() };
      }).filter(x => x.b.length);
    }
  }

  // o trecho citado tem de estar na página da notícia, palavra por palavra; aspas, travessões e espaços não contam. […] separa pedaços
  const chato = t => String(t).normalize('NFKC').replace(/[“”«»]/g, '"').replace(/[‘’]/g, "'").replace(/[–—]/g, '-').replace(/\s+/g, ' ').replace(/ ([,.;:!?)])/g, '$1').trim().toLowerCase();
  const foraDaPagina = (trecho, pagina) => { const p = chato(pagina); return String(trecho).split(/\s*(?:\[…\]|\[\.\.\.\])\s*/).filter(x => x.trim() && !p.includes(chato(x))); };
  const daNoticia = a => ({ t: `${a.t} ${a.tr}`, f: a.v, d: a.d, u: a.u, titulo: a.t, ext: true });

  const LETRAS = [15, 14.5, 14, 13.5, 13, 12.5, 12];   // a letra das páginas de texto: a maior que cabe
  const esc = t => String(t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const liga = t => t.replace(/(R\$|US\$) (?=\d)/g, '$1\u00a0').replace(/(\d) (mil|mi|milhão|milhões|bi|bilhões|bilhão)(?![\wà-ú])/g, '$1\u00a0$2').replace(/\b(PLP|PLN|PDL|PEC|PRC|MPV|PLV|PL|RIC|REQ|art\.|nº) (?=\d)/g, '$1\u00a0');
  // cada assunto tem um tom, o mesmo das folhas de dados: emendas em ocre, dinheiro da União em azul, obras e programas em verde, requisitos em ameixa
  const TOM = [[/emenda/i, 'ocre'], [/repasse|dinheiro|or[çc]ament|contas p[úu]blicas/i, 'azul'], [/moradia|habita|obra|vlt|creche|sa[úu]de|escola|[áa]gua|saneamento|programa|cidade em comp/i, 'verde'], [/cauc|fisca|requisit|relatori|projeto/i, 'ameixa']], TONS = ['', 'azul', 'ocre', 'verde', 'ameixa'];
  const tomDe = (t, usados) => { const c = (TOM.find(x => x[0].test(t)) || [])[1], v = c != null && !usados.includes(c) ? c : TONS.find(x => !usados.includes(x)); usados.push(v == null ? '' : v); return v ? ` tom-${v}` : ''; };
  // topo: o alto da folha de dados (foto, nome e cargo), já em HTML. Devolve o artigo do texto e a lista das fontes dele
  function desenha(secoes, base, { topo, nome: quem, marca, dia, px }) {
    const ordem = new Map(), dt = d => d ? d.split('-').reverse().join('/') : '', num = c => { const f = base[c], k = `${f.f}|${f.u || ''}`; if (!ordem.has(k)) ordem.set(k, { n: ordem.size + 1, f, cs: [] }); const o = ordem.get(k); if (!o.cs.includes(c)) o.cs.push(c); return o.n; };
    const texto = t => liga(esc(t)).replace(CIT, (_, l) => `<sup>${[...new Set(l.match(/[FE]\d+/g).map(num))].sort((a, b) => a - b).map(n => `<a href="#f${n}">${n}</a>`).join(' ')}</sup>`).replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>');
    const bloco = b => b.k === 'i' ? `<p class="t-i">${texto(b.t)}</p>` : `<p>${texto(b.t)}</p>`, usados = [''];
    const partes = secoes.map((s, i) => {
      if (!s.b.some(b => b.k === 'h')) return i ? `<section class="t-q${tomDe(s.t, usados)}"><h2>${esc(s.t)}</h2><div>${s.b.map(bloco).join('')}</div></section>` : `<section class="t-res"><h2>${esc(s.t)}</h2>${s.b.map(bloco).join('')}</section>`;
      const de = [], l = s.b.reduce((o, b) => { if (b.k === 'h' || !o.length) o.push([]); o[o.length - 1].push(b); return o; }, []);
      return `<section class="t-ass"><h2>${esc(s.t)}</h2><div>${l.map(a => `<section class="t-a${tomDe(a[0].t, de)}">${a.map(b => b.k === 'h' ? `<h3>${texto(b.t)}</h3>` : bloco(b)).join('')}</section>`).join('')}</div></section>`;
    });
    // a primeira página fica com o resumo e os assuntos; a segunda, com o que se consulta. Sem assuntos, o texto corre
    const k = secoes.findIndex(s => s.b.some(b => b.k === 'h')) + 1, folhas = k && k < secoes.length ? [partes.slice(0, k), partes.slice(k)] : [partes];
    const folha = (esq, alto, l) => `<article class="dossie t-texto" style="--px:${px || LETRAS[0]}"><div class="d-topo"><span>${esq}</span><span>${esc(marca)}, ${dt(dia)}</span></div>${alto}\n${l.join('\n')}</article>`;
    const nome = ({ f, cs }) => { if (f.ext) return `${esc(f.f)}, “${esc(f.titulo)}”, ${f.d ? dt(f.d) : 'sem data na página'}`; const proj = cs.length === 1 && (f.t.match(/\b(?:PLP|PLN|PDL|PEC|PRC|MPV|PL|SAP|RIC|REQ) \d+\/\d{4}/) || [])[0]; return `${esc(f.f)}${proj ? `, ${proj}` : ''}${f.d && f.d !== dia && !f.f.includes(dt(f.d)) ? `, ${dt(f.d)}` : ''}`; };
    const fontes = [...ordem.values()].map(o => `<li id="f${o.n}"><span>${o.n}</span> ${/^https?:\/\//.test(o.f.u || '') ? `<a href="${esc(o.f.u)}">${nome(o)}</a>` : nome(o)}</li>`).join('');
    return { artigo: folhas.map((l, i) => i ? folha(quem || '', '<h1 class="d-tit">Contexto</h1>', l) : folha('Dossiê de reunião', topo, l)).join('\n'), fontes: `<ol>${fontes}</ol>`, semData: `Fonte sem data: dado coletado em ${dt(dia)}.` };
  }
  // roda dentro do documento montado: o texto está nas duas páginas A4 dele? Vai como texto para o navegador da linha de comando, e por isso não usa nada de fora
  function cabe(doc) {
    const l = [...doc.querySelectorAll('.t-texto')], h = l.map(e => { e.classList.add('d-sonda'); const r = e.getBoundingClientRect(), x = r.height * 718 / r.width; e.classList.remove('d-sonda'); return x; });
    return l.length > 1 ? h.every(x => x <= 1012) : h[0] <= 2 * 1012 - 70;   // a folga é o que se perde quando um parágrafo não se parte entre as páginas
  }
  // o documento: o texto, as folhas de dados que a página /dossie baixa com &junto=1 e, no pé da última, as fontes das duas partes
  function monta(secoes, base, { folha, css, nome, marca, dia, px }) {
    const id = folha.match(/<!--id-->([\s\S]*?)<!--\/id-->/), pe = folha.match(/<!--fontes-->([\s\S]*?)<!--\/fontes-->/); if (!id || !pe) throw new Error('a folha de dados não veio de /dossie com &junto=1');
    const lado = folha.match(/<div class="d-topo"><span>([^<]+)/), t = desenha(secoes, base, { topo: id[1], nome: lado && lado[1] !== marca ? lado[1] : esc(nome), marca, dia, px });
    return folha.replace(id[0], '').replace('</style>', () => `${css}</style>`).replace(/<title>[^<]*/, () => `<title>Dossiê de reunião: ${esc(nome)} · ${esc(marca)}`)
      .replace(/<div class="d-fontes"><!--fontes-->[\s\S]*?<!--\/fontes--><\/div>/, () => `<section class="d-fontes t-fontes"><h2>Fontes</h2><h3>Do texto</h3>${t.fontes}<h3>Das páginas de dados</h3><p>${pe[1].replace(/^\s*Fontes: /, '')}</p><p>${t.semData}</p></section>`)
      .replace('<article class="dossie', () => `${t.artigo}\n<article class="dossie`);
  }
  const arquivo = (nome, dia) => `Dossie_${nome.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^A-Za-z0-9]+/g, '_').replace(/^_|_$/g, '')}_${dia}`;
  return { le, escreve, numeros, confere, poda, foraDaPagina, daNoticia, desenha, monta, cabe, arquivo, tamanho, TAMANHO, LETRAS };
});
