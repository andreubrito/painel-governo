/* Peças das fichas e da capa (window.Q): gráficos feitos de caixas e de SVG simples, sem biblioteca, para o texto nunca
   encolher com a tela. Todo número chega pronto dos recortes; aqui só se desenha. As cores ficam em painel.css. */
window.Q = (function () {
  'use strict';
  const { esc } = P;
  const n = (v, d = 0) => v == null || isNaN(v) ? '—' : Number(v).toLocaleString('pt-BR', { minimumFractionDigits: d, maximumFractionDigits: d });
  const NB = '\u00a0';
  // dinheiro curto: "R$ 2,51 tri", "R$ 1,23 bi", "R$ 12,3 mi", "R$ 345 mil"; d força as casas decimais. A unidade muda no ponto em
  // que o arredondamento chegaria a mil da menor: R$ 999.930 é "R$ 1,0 mi", não "R$ 1.000 mil"
  const R = (v, d) => v == null || isNaN(v) ? '—' : v < 0 ? '-' + R(-v, d) : v >= 999.995e9 ? `R$${NB}${n(v / 1e12, d ?? 2)}${NB}tri` : v >= 999.5e6 ? `R$${NB}${n(v / 1e9, d ?? 2)}${NB}bi` : v >= 999.5e3 ? `R$${NB}${n(v / 1e6, d ?? (v >= 1e8 ? 0 : 1))}${NB}mi` : v >= 1e3 ? `R$${NB}${n(v / 1e3)}${NB}mil` : `R$${NB}${n(v)}`;
  // por extenso, para título: "R$ 25,5 milhões"
  const Rx = (v, d) => { const t = R(v, d); return /tri$/.test(t) ? t.replace(/tri$/, v >= 2e12 ? 'trilhões' : 'trilhão') : /bi$/.test(t) ? t.replace(/bi$/, v >= 2e9 || v < 1e9 ? 'bilhões' : 'bilhão') : t.replace(/mi$/, v >= 2e6 || v < 1e6 ? 'milhões' : 'milhão'); };
  const inteiro = v => `R$${NB}${n(v)}`;
  const pc = (v, d = 1) => v == null || isNaN(v) ? '—' : `${n(v, d)}%`;
  const plural = (k, s, p) => `${n(k)} ${k === 1 ? s : p}`;
  const soma = (l, k) => l.reduce((a, x) => a + (x[k] || 0), 0);
  const MES = 'jan fev mar abr mai jun jul ago set out nov dez'.split(' ');
  const part = P.partido;
  // "Fulano (UNIÃO-MG)", como a Câmara escreve → "Fulano (União Brasil-MG)"
  const comPart = s => String(s || '').replace(/\(([^()/-]+)([-/][A-Z]{2})\)/g, (m, a, b) => `(${part(a)}${b})`);
  // artigo do nome do partido: "do PT", "da Rede"
  const FEM = ['REDE', 'DEMOCRACIA CRISTÃ', 'DC'], doPart = p => `${FEM.includes(p) ? 'da' : 'do'} ${part(p)}`, paraPart = p => `para ${FEM.includes(p) ? 'a' : 'o'} ${part(p)}`, peloPart = p => `${FEM.includes(p) ? 'pela' : 'pelo'} ${part(p)}`, noPart = p => `${FEM.includes(p) ? 'na' : 'no'} ${part(p)}`;
  // "R$ 2,3 mi, 5% a mais que em 2024": variação em palavras
  const variou = (a, b, ano) => { const d = b ? 100 * (a / b - 1) : null; return d == null || !isFinite(d) || Math.abs(d) > 200 ? '' : Math.abs(d) < 0.05 ? `, o mesmo que em ${ano}` : `, ${pc(Math.abs(d))} a ${d > 0 ? 'mais' : 'menos'} que em ${ano}`; };

  // ---------- ligações e fotos ----------
  const lk = (u, t, c) => `<a href="${u}"${c ? ` class="${c}"` : ''}>${t}</a>`;
  const lMun = (id, nome) => lk('/municipio?id=' + id, esc(nome));
  const lPar = (id, nome) => id ? lk('/parlamentar?id=' + encodeURIComponent(id), esc(nome)) : esc(nome);
  const iniciais = nome => esc(String(nome || '').split(/[\s-]+/).filter(x => x.length > 2).map(x => x[0]).slice(0, 2).join('').toUpperCase());
  // foto que não abre: vale a reserva (a miniatura guardada aqui, no lugar da foto grande do site da Casa) e, sem ela, as iniciais
  const semFoto = el => { const s = document.createElement('span'); s.className = el.classList[0]; s.setAttribute('aria-hidden', 'true'); s.textContent = el.dataset.i; el.replaceWith(s); };
  document.addEventListener('error', ev => { const i = ev.target, r = i.dataset && i.dataset.reserva; if (!i.matches || !i.matches('img[data-i]')) return; if (r) { delete i.dataset.reserva; i.src = r; } else semFoto(i); }, true);
  const av = (src, nome) => src ? `<img class="av" src="${esc(src)}" alt="" width="36" height="36" loading="lazy" data-i="${iniciais(nome)}">` : `<span class="av" aria-hidden="true">${iniciais(nome)}</span>`;
  const { fotoPar } = P;
  // filtros que não acham nada: uma frase e o atalho para limpar, no lugar de gráficos zerados
  const nada = t => `<p class="frase" id="total">${t} <button type="button" class="lnk" data-limpar>Limpar filtros</button></p>`;
  document.addEventListener('click', ev => { if (ev.target.closest('[data-limpar]')) document.getElementById('limpa').click(); });
  // retrato no alto da ficha; a reserva aparece enquanto a foto grande não chega
  const retrato = (src, alt, nome, { l = 120, reserva = '' } = {}) => src ? `<img class="quem__foto" src="${esc(src)}" alt="${alt} de ${esc(nome)}" width="${l}" height="${l * 4 / 3}" data-i="${iniciais(nome)}"${reserva ? ` data-reserva="${reserva}" style="background-image:url('${reserva}')"` : ''}>` : `<span class="quem__foto" aria-hidden="true">${iniciais(nome)}</span>`;
  // quadradinho de uma folha de fotos: { src, n: quantas fotos a folha tem, sem: posições sem foto }
  const COLUNAS = 16;
  const avFolha = (f, i, nome) => !f || i >= f.n || f.sem.has(i) ? av('', nome)
    : `<span class="av av--folha" aria-hidden="true" style="background-image:url(${f.src});--k:${Math.min(COLUNAS, f.n)};--c:${i % COLUNAS};--l:${Math.floor(i / COLUNAS)}"></span>`;
  const folha = (src, total, sem) => sem ? { src, n: total, sem: new Set(sem) } : null;

  // ---------- desenhos simples ----------
  const LUPA = '<svg class="lupa" viewBox="0 0 20 20" aria-hidden="true"><circle cx="8.5" cy="8.5" r="6"/><path d="M13 13l5 5"/></svg>';
  const AMPLIA = '<svg class="ampl" viewBox="0 0 14 14" aria-hidden="true"><path d="M8.5 1.5h4v4M12.5 1.5L8 6M5.5 12.5h-4v-4M1.5 12.5L6 8"/></svg>';
  const leg2 = l => `<div class="leg2">${l.map(x => `<span><i class="${x[0]}"></i>${x[1]}</span>`).join('')}</div>`;
  const EMP_PAGO = [['l', 'Empenhado'], ['', 'Já pago']];
  // colunas: x = [rótulo, total, parte cheia, dica, classe]; h em pixels; topo escreve o valor acima. A altura de cada coluna é
  // proporção da caixa, para o desenho continuar certo quando o estilo muda a altura (a capa no celular)
  function cols(l, h, { topo, mx, c = '', rot = 1, alt } = {}) {
    mx = mx || Math.max(...l.map(x => x[1]), 1);
    return `<div class="cols ${c}"${alt ? ` role="img" aria-label="${esc(alt)}"` : ''}>${l.map(x => `<div${x[3] ? ` data-d="${esc(x[3])}"` : ''}${x[4] ? ` class="${x[4]}"` : ''}><div class="h" style="height:${h}px">${topo ? `<span class="v">${topo(x[1])}</span>` : ''}<div class="e" style="height:${topo ? `calc((100% - 24px)*${(Math.max(0, x[1]) / mx).toFixed(4)})` : `${(100 * Math.max(0, x[1]) / mx).toFixed(2)}%`}"><i style="height:${x[1] > 0 ? Math.max(0, Math.min(100, 100 * x[2] / x[1])).toFixed(1) : 0}%"></i></div></div>${rot ? `<span class="r">${x[0]}</span>` : ''}</div>`).join('')}</div>`;
  }
  // os anos embaixo de um gráfico de meses ou de trimestres, [[ano, quantas colunas]]: cada um começa onde começam as suas colunas;
  // o último, enquanto tem poucas, encosta na direita para o rótulo caber
  function eixoAnos(l) {
    const t = l.reduce((a, x) => a + x[1], 0);
    return `<div class="anos" style="grid-template-columns:${l.map(x => `minmax(0,${x[1]}fr)`).join(' ')}">${l.map((x, i) => `<span${i && i === l.length - 1 && x[1] / t < .09 ? ' class="fim"' : ''}>${x[0]}</span>`).join('')}</div>`;
  }
  // colunas em que se toca: cada uma leva a um dia ou filtra a tabela. x = { a: atributos do link ou do botão (sem eles, a coluna
  // só diz que não há nada), t: total, p: parte cheia, rot, sub, dica }
  function toque(l, rotulo, tag = 'a') {
    const mx = Math.max(1, ...l.map(x => x.t || 0));
    return `<nav class="dias" aria-label="${esc(rotulo)}" style="--n:${l.length}">${l.map(x => `<${x.a ? `${tag} ${x.a}` : 'span class="dias__vazio"'}${x.dica ? ` data-d="${esc(x.dica)}"` : ''}><span class="dias__h">${x.a ? `<b>${n(x.t)}</b><i style="--v:${(x.t / mx).toFixed(4)}"><i style="height:${x.t ? (100 * (x.p || 0) / x.t).toFixed(1) : 0}%"></i></i>` : ''}</span><span class="dias__r">${x.rot}</span><span class="sub">${x.sub}</span></${x.a ? tag : 'span'}>`).join('')}</nav>`;
  }
  // barras deitadas: x = [rótulo, texto do valor, total, parte cheia ou null, cor, classe da linha]
  const larg = (v, mx) => (100 * Math.max(0, v) / (mx || 1)).toFixed(2);
  const trilho = (v, mx, cheio, cor) => `<span class="tr">${cheio != null ? `<i class="e" style="width:${larg(v, mx)}%"></i><i style="width:${larg(Math.min(cheio, v), mx)}%"></i>` : `<i class="${cor || ''}" style="width:${larg(v, mx)}%"></i>`}</span>`;
  const bh = (l, mx = Math.max(...l.map(x => x[2]), 1)) => `<ol class="bh">${l.map(x => `<li${x[5] ? ` class="${x[5]}"` : ''}><span>${x[0]}</span><span>${x[1]}</span>${trilho(x[2], mx, x[3], x[4])}</li>`).join('')}</ol>`;
  // ranking de uma linha por lugar, com o número de ordem: as mesmas colunas de bh
  const fila = (l, mx = Math.max(...l.map(x => x[2]), 1)) => `<ol class="fila">${l.map((x, i) => `<li${x[5] ? ` class="${x[5]}"` : ''}><i>${i + 1}</i><span>${x[0]}</span>${trilho(x[2], mx, x[3], x[4])}<span>${x[1]}</span></li>`).join('')}</ol>`;
  // ranking: x = { foto (html), nome, part, v, el, nota, url }; txt = o valor já escrito, pago = parte escura da barra, d = dica
  function rank(l, tot, de) {
    const mx = de || Math.max(...l.map(x => x.v), 1);
    return `<ol class="rk">${l.map((x, i) => { const d = x.d || (tot ? `${pc(100 * x.v / tot)} dos votos válidos` : ''); return `<li><span>${i + 1}</span>${x.foto}<div class="c"><span>${x.url ? lk(x.url, esc(x.nome)) : esc(x.nome)}<small>${esc(part(x.part))}</small></span><span${d ? ` data-d="${esc(d)}"` : ''}>${x.txt || n(x.v)}</span>${trilho(x.v, mx, x.pago == null ? null : x.pago, x.el ? '' : 'n')}${x.nota ? `<em>${x.nota}</em>` : ''}</div></li>`; }).join('')}</ol>`;
  }
  // troca de partido em palavras: "Foi do PDT para o Republicanos", "Saiu do PL e está sem partido", "Entrou no Novo"
  const SEM = ['S/PARTIDO', 'S.PART.'];
  const trocou = m => m.evento ? esc(m.evento) : SEM.includes(m.para) ? `Saiu ${esc(doPart(m.de))} e está sem partido` : SEM.includes(m.de) ? `Entrou n${esc(doPart(m.para).slice(1))}` : `Foi ${esc(doPart(m.de))} ${esc(paraPart(m.para))}`;
  // votação nominal: a barra do placar (Sim cheio, Não claro) e a linha com o que foi a voto, o resultado e a orientação do Governo
  const COR_CASA = { camara: 'cam', senado: 'sen' };
  // as fontes por assunto, na ordem das áreas do painel; a que nascer sem assunto cai em "Outras". Devolve [[assunto, [ids]]]
  const TEMAS = [['Congresso', ['camara', 'senado', 'congresso', 'discursos', 'supremo']], ['Governo federal', ['ministerios', 'titulares', 'agendas', 'viagens', 'publicacoes']], ['Dinheiro federal', ['orcamento', 'emendas', 'empenhos', 'transferencias']],
    ['Municípios e programas', ['municipios', 'perfil', 'mapas', 'carta', 'bolsa_familia', 'mcmv', 'mais_medicos', 'novo_pac', 'cauc']], ['Eleições', ['tse', 'eleicoes', 'historico', 'carreiras']],
    ['Quem é o prefeito', ['prefeitos_tse', 'cadsuas', 'digisus', 'diarios_municipais', 'noticias_prefeitos', 'sites_prefeituras']], ['Notícias', ['manchetes']]];
  function porTema(ids) {
    const tem = new Set(TEMAS.flatMap(t => t[1]));
    return TEMAS.concat([['Outras', ids.filter(k => !tem.has(k))]]).map(([t, l]) => [t, l.filter(k => ids.includes(k))]).filter(t => t[1].length);
  }
  // no fim da descrição a fonte repete o placar, que o painel mostra em lugar próprio
  const semPlacar = t => String(t || '').replace(/\s*Sim:\s*\d+;[^.]*Total:\s*\d+\.?\s*$/, '');
  const placar = (s, nao, casa) => `<span class="plc ${COR_CASA[casa] || ''}"${s + nao ? ` style="--s:${(100 * s / (s + nao)).toFixed(1)}%"` : ''} aria-hidden="true"></span>`;
  const orientou = v => v.sec ? 'Votação secreta' : v.og === 'S' || v.og === 'N' ? `Governo orientou ${P.VOTOS[v.og]}` : 'Sem orientação do Governo';
  // o resultado concorda com o que foi a voto: "Urgência: Aprovada", "Mudanças feitas pela outra Casa: Rejeitadas"
  const FEMININAS = ['urgencia', 'redacao', 'emenda', 'preferencia', 'intersticio', 'indicacao', 'outro'], PLURAIS = ['emendas_senado', 'pressupostos'];
  const resultado = v => !v.res ? 'Sem resultado' : !/^(Aprovado|Rejeitado)$/.test(v.res) ? v.res : FEMININAS.includes(v.tp) ? v.res.replace(/o$/, 'a') : PLURAIS.includes(v.tp) ? v.res.replace(/o$/, 'as') : v.res;
  /* As votações do mesmo projeto na mesma Casa, juntas (a regra está em recortes/gerar.py, _passagens): a que mais decide entre as que
     vieram fica à vista, e as outras vão em mais, da mais nova à mais antiga. */
  function porProjeto(vs) {
    const g = new Map();
    vs.forEach(v => { const k = v.g ?? v.id; if (g.has(k)) g.get(k).push(v); else g.set(k, [v]); });
    return [...g.values()].map(l => { const p = l.reduce((a, b) => (b.k || 0) < (a.k || 0) ? b : a); return { ...p, mais: l.filter(x => x !== p) }; });
  }
  /* O que o Plenário decidiu sobre o projeto vem pronto do recorte, na mesma frase em todas as telas: fim = [código, frase]. Na votação do
     próprio texto, a frase é o resultado, sem repetir o que foi a voto; na de um destaque ou de uma urgência, o resultado é o dela, e a
     frase vai embaixo. Devolve [resultado, como terminou]. */
  const DO_TEXTO = ['texto', 'texto_base', 'turno1', 'turno2', 'emendas_senado', 'indicacao', 'parecer', 'redacao'];
  const JA_DITO = { turno1: / em primeiro turno$/, turno2: / em segundo turno$/, emendas_senado: /^Mudanças do Senado /, indicacao: /^Indicação /, parecer: /^Parecer / };
  const minuscula = t => t.charAt(0).toLowerCase() + t.slice(1);
  function desfecho(v, fim) {
    const [cod, frase] = fim || [];
    if (frase && !v.k && DO_TEXTO.includes(v.tp) && cod === String(v.res).toLowerCase()) return [P.maiuscula(frase.replace(JA_DITO[v.tp] || '', '')), ''];
    return [resultado(v), cod === 'aprovado' || cod === 'rejeitado' ? `No fim: ${minuscula(frase)}` : ''];
  }
  // o projeto numa lista: o número com o link, o nome de uso e do que trata (P.doQueTrata), que na lista cabe em três linhas
  const projeto = (lig, ap, txt) => `${lig}${ap ? ` <b class="apl">${esc(ap)}</b>` : ''}${txt ? `<span class="sub dqt">${txt}</span>` : ''}`;
  // o projeto votado, na lista do celular e na página do dia: o que é, o que foi a voto, o resultado, o placar e o botão das outras votações
  const votoProjeto = (v, { tipos, txt, quando, fim, abre = '' }) => {
    const og = orientou(v), [r, no] = desfecho(v, fim);
    return `<li class="vt vt--p"><div class="vt__q">${projeto(P.lVot(v.id, v.rot), v.ap, txt)}</div><span class="nada">${esc((tipos && tipos[v.tp]) || '')}</span><b>${esc(r)}${no ? `<span class="sub">${esc(no)}</span>` : ''}</b>${placar(v.s, v.n, v.casa)}<div class="vt__m sub"><span>${quando}, ${/^Gov/.test(og) ? og : minuscula(og)}</span><span>${n(v.s)} a ${n(v.n)}</span></div>${abre}</li>`;
  };
  // uma das outras votações dele: o que foi a voto, com o link, o resultado e o placar
  const votoFilha = (v, tipos, quando) => `<li class="vt vt--f"><span>${P.lVot(v.id, v.tt || tipos[v.tp])} <span class="nada">${v.tt ? `${esc(tipos[v.tp])}, ` : ''}${quando}</span></span><b>${esc(resultado(v))}</b>${placar(v.s, v.n, v.casa)}<div class="vt__m sub"><span>${orientou(v)}</span><span>${n(v.s)} a ${n(v.n)}</span></div></li>`;
  // uma marca por votação, da mais antiga à mais nova: para cima, o resultado foi o que o Governo orientou; para baixo, não foi. O clique
  // vale na coluna inteira, de ponta a ponta; no toque, o primeiro mostra de qual votação é a marca e o segundo abre
  const marcas = (l, casa, tipos, alt) => `<div class="mks ${COR_CASA[casa] || ''}" role="group" aria-label="${esc(alt)}">${l.map(([id, dia, rot, tp, res, og, gv, s, nao]) => `<a href="/congresso/votacoes?id=${encodeURIComponent(id)}" class="${gv === false ? 'df' : gv ? 'ig' : 'sr'}" aria-label="${esc(rot)}, ${P.data(dia)}" data-d="${esc(`<b>${esc(rot)}</b>${tipos[tp] ? ' · ' + esc(tipos[tp]) : ''}<br>${P.data(dia)}. ${esc(res || 'Sem resultado')}, ${n(s)} a ${n(nao)}<br>Governo orientou ${P.VOTOS[og]}`)}"></a>`).join('')}</div>`;
  // pessoa, bancada ou lugar dentro de uma tabela: foto pequena, nome e uma linha de apoio
  const pes = (foto, nome, sub) => `<span class="pes">${foto || ''}<span>${nome}${sub ? `<span class="sub">${sub}</span>` : ''}</span></span>`;
  const avUf = uf => P.UFS[uf] ? `<span class="av av--uf" aria-hidden="true">${P.bandeira(uf, 'band--fio')}</span>` : av('', '');
  // linha curta das tabelas no celular: foto e nome, o número principal à direita e a barra embaixo
  const cel = ({ foto, nome, sub, v, vs, tr, pe }) => `<div class="lc${foto ? ' lc--foto' : ''}">${foto || ''}<div class="lc__n">${nome}${sub ? `<span class="sub">${sub}</span>` : ''}</div>${v != null ? `<div class="lc__v">${v}${vs ? `<span class="sub">${vs}</span>` : ''}</div>` : ''}${tr || ''}${pe ? `<div class="lc__p sub">${pe}</div>` : ''}</div>`;
  /* uma linha por assunto e, nela, um ponto para cada lugar na mesma régua de 0 a 100. cab = [título, ...colunas];
     l = [[assunto, [[valor, classe do ponto, nome do lugar]], [texto de cada coluna]]] */
  // o primeiro ponto de cada linha é o do lugar ou da Casa da página: desenhado por último, fica por cima quando coincide com outro
  const linhasDePontos = (cab, l, { fmt = pc, eixo = ['0%', '50%', '100%'], c = '' } = {}) => `<div class="dp ${c}" style="--k:${cab.length - 1}"><div class="dp__c"><span>${cab[0]}</span><span class="dp__e">${eixo.map(x => `<i>${x}</i>`).join('')}</span>${cab.slice(1).map(x => `<span>${x}</span>`).join('')}</div>${l.map(([rot, vs, cs]) => { const xs = vs.map(v => v[0]).filter(v => v != null); return `<div><span>${rot}</span><span class="dp__t">${xs.length > 1 ? `<b style="left:${Math.min(...xs).toFixed(1)}%;width:${(Math.max(...xs) - Math.min(...xs)).toFixed(1)}%"></b>` : ''}${vs.map(([v, k, nome]) => v == null ? '' : `<i class="${k}" style="left:${v.toFixed(1)}%" data-d="${esc(`<b>${nome}</b><br>${rot.replace(/<[^>]*>/g, '')}: ${fmt(v)}`)}"></i>`).reverse().join('')}</span>${cs.map(x => `<span>${x}</span>`).join('')}</div>`; }).join('')}</div>`;
  // filtro por tema: as opções vêm do arquivo da lista, [[código, nome]], só com os temas que ela tem; cada item traz os códigos dele em tm
  const opTemas = (l, sem) => `<option value="">Todos</option>${l.map(([k, nome]) => `<option value="${k}">${esc(nome)}</option>`).join('')}${sem ? '<option value="sem">Sem tema na Câmara</option>' : ''}`;
  const noTema = (x, t) => !t || (t === 'sem' ? !(x.tm || []).length : (x.tm || []).includes(+t));
  // "Temas: Saúde, Trabalho", com link para as votações de cada um
  const temasDe = (l, casa) => !(l || []).length ? '' : `${l.length > 1 ? 'Temas' : 'Tema'}: ${l.map(([k, nome]) => `<a class="liga" href="/congresso/votacoes?${casa ? `casa=${casa}&` : ''}tema=${k}">${esc(nome)}</a>`).join(', ')}`;
  // tabela pequena, sem ordenação: cab = [[título, à direita?]]
  const tq = (cab, ls, c = '') => `<table class="tq ${c}"><thead><tr>${cab.map(x => { const t = x[0] ? 'th' : 'td'; return `<${t}${x[0] ? ' scope="col"' : ''}${x[1] ? ' class="n"' : ''}>${x[0]}</${t}>`; }).join('')}</tr></thead><tbody>${ls.map(l => `<tr>${l.map((x, i) => `<td${cab[i][1] ? ' class="n"' : ''}>${x}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
  const mini = (v, f, anos, forte = v.length - 2) => { const mx = Math.max(...v, 1); return `<span class="mini" role="img" aria-label="${esc(v.map((x, i) => `${anos[i]}: ${f(x)}`).join(', '))}">${v.map((x, i) => `<i class="${i === forte ? 'u' : ''}" style="height:${(24 * Math.max(x, 0) / mx).toFixed(1)}px" data-d="${anos[i]}: ${f(x)}"></i>`).join('')}</span>`; };
  const mudou = (a, b, ano) => { const d = 100 * (b / a - 1); return !(a > 0) ? `<span class="nada">Nada em ${ano}</span>` : Math.abs(d) < .5 ? '0%' : d > 200 ? `<span class="nada">${n(b / a, 0)} vezes</span>` : `${d > 0 ? '+' : '−'}${n(Math.abs(d), 0)}%`; };
  // cadeiras por partido, um ponto para cada uma: [[partido, quantas]]
  function cadeiras(l) {
    const op = [1, .78, .6, .46, .34];
    return `<div class="cad" role="img" aria-label="${esc(l.map(p => `${part(p[0])}: ${p[1]}`).join(', '))}">${l.map((p, i) => `<i class="${i < 5 ? 'c1' : ''}"${i && i < 5 ? ` style="opacity:${op[i]}"` : ''} data-d="${esc(part(p[0]))}, ${plural(p[1], 'cadeira', 'cadeiras')}"></i>`.repeat(p[1])).join('')}</div>`;
  }
  const porPartido = ls => Object.entries(ls.reduce((a, p) => (p && (a[p] = (a[p] || 0) + 1), a), {})).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'pt-BR'));
  const tabPartidos = (l, k) => { const r = l.length > k + 1 ? l.slice(k) : []; return tq([['Partido'], ['Cadeiras', 1]], [...(r.length ? l.slice(0, k) : l).map(p => [P.lPart(p[0]), n(p[1])]), ...(r.length ? [[`Outros ${r.length} partidos`, n(soma(r, 1))]] : [])]); };
  // mapa de contagem: até cinco tons com limites inteiros, sem faixa vazia; com menos faixas, ficam os tons mais fortes
  function faixas(vs) {
    const l = vs.filter(v => v > 0).sort((a, b) => a - b), c = [...new Set([0, .3, .55, .75, .9].map(p => l[Math.floor(p * l.length)]))].filter(x => x != null), k = 5 - c.length;
    const rot = i => i === c.length - 1 ? (c[i] === l[l.length - 1] ? n(c[i]) : `${n(c[i])} ou mais`) : c[i + 1] - c[i] === 1 ? n(c[i]) : `${n(c[i])} a ${n(c[i + 1] - 1)}`;
    return { tom: v => v > 0 ? 't' + (k + c.filter(x => v >= x).length) : 't0', leg: c.length ? `<div class="leg2 leg2--mapa">${c.map((x, i) => `<span><i style="background:var(--mapa-${k + i + 1})"></i>${rot(i)}</span>`).join('')}</div>` : '' };
  }
  // mapa de valor: cinco faixas com o mesmo número de lugares, em números redondos (com um algarismo a mais quando dois limites
  // ficariam iguais). casas = a menor casa do arredondamento, em potência de dez (IDH: -3)
  const redondo = (x, c, casas = 0) => { const p = 10 ** Math.max(casas, Math.floor(Math.log10(x)) - c); return +(Math.round(x / p) * p).toFixed(6); };
  function cinco(vs, casas) {
    const s = vs.filter(x => x > 0).sort((a, b) => a - b), f = c => [1, 2, 3, 4].map(i => redondo(s[Math.floor(i * s.length / 5)] || 1, c, casas));
    return new Set(f(1)).size === 4 ? f(1) : f(2);
  }
  // a legenda das cinco faixas: em linha, ou numa barra só (barra), como nos mapas do país; com número inteiro (int), uma faixa
  // acaba um antes de a outra começar
  const legCinco = (f, t, { barra, int } = {}) => `<div class="${barra ? 'escala' : 'leg2'}">${[`até ${t(f[0] - (int ? 1 : 0))}`, ...f.slice(0, 3).map((x, i) => { const y = f[i + 1] - (int ? 1 : 0); return x === y ? t(x) : `${t(x)} a ${t(y)}`; }), `${t(f[3])} ou mais`].map((x, i) => `<span><i style="background:var(--mapa-${i + 1})"></i>${x}</span>`).join('')}</div>`;
  // no celular, a fila de botões .rola corre para o lado: o escolhido fica à vista
  function aVista(cx) {
    const b = cx.querySelector('.rola [aria-pressed="true"]'), f = b && b.parentNode;
    if (f) f.scrollLeft += (b.getBoundingClientRect().left - f.getBoundingClientRect().left) / P.zoom() - (f.clientWidth - b.offsetWidth) / 2;
  }
  /* como as cidades se distribuem: colunas do menor valor até onde cabem 99 de cada 100, e a última junta as que passam dali.
     t = como se escreve o valor, tom(valor) → 0 a 4, a mesma cor do mapa; com número inteiro, uma coluna para cada um */
  function histo(vs, t, tom, { int, nome = ['cidade', 'cidades'] } = {}) {
    const s = vs.slice().sort((a, b) => a - b), lo = s[0], hi = s[Math.floor(.99 * (s.length - 1))], k = int ? hi - lo + 1 : 32, passo = int ? 1 : (hi - lo) / k || 1, c = Array(k).fill(0), md = mediana(s);
    s.forEach(v => { c[Math.min(k - 1, Math.floor((v - lo) / passo))]++; });
    const mx = Math.max(...c), dica = (q, i) => { const a = lo + i * passo; return `${i === k - 1 ? `${t(a)} ou mais` : int ? t(a) : `De ${t(a)} a ${t(a + passo)}`}<br>${plural(q, ...nome)}`; };
    return `<div class="hst" role="img" aria-label="${esc(`${n(s.length)} ${nome[1]}, de ${t(lo)} a ${t(s[s.length - 1])}; a do meio, ${t(md)}`)}"><div>${c.map((q, i) => `<span data-d="${esc(dica(q, i))}"><i class="m${1 + tom(lo + (i + (int ? 0 : .5)) * passo)}" style="height:${(100 * q / mx).toFixed(1)}%"></i></span>`).join('')}<b style="left:${(100 * (md - lo + (int ? .5 : 0)) / (k * passo)).toFixed(1)}%"></b></div><p><span>${t(lo)}</span><span>${t(lo + (k - 1) * passo)} ou mais</span></p></div>`;
  }
  // as cidades de um estado: g = recortes/mapa/<UF>.json, com v = o pedaço do desenho a mostrar, se não for todo; tom(id) → 0 a 4, 'x' (sem o dado) ou 'f' (fora do filtro), com o que mais
  // a classe levar; dica(id, nome) → HTML. Cada contorno abre a ficha
  const cidades = (g, { tom, dica, alt, cls = '' }) => `<svg class="mv${cls}" viewBox="${g.v || `0 0 ${g.w} ${g.h}`}" role="group" aria-label="${esc(alt)}">${g.m.map(([id, d, nome]) => `<a href="/municipio?id=${id}" tabindex="-1" aria-label="${esc(nome)}"><path class="v${tom(id)}" d="${d}" data-d="${esc(dica(id, nome))}"/></a>`).join('')}</svg>`;
  // urna: v = {total, c:[[nome, partido, votos, pid, eleito]]}
  const urna = (v, k, eleito) => bh(v.c.slice(0, k).map(c => [`${lPar(c[3], c[0])} <span class="nada">${esc(part(c[1]))}${eleito && c[4] ? ', venceu' : ''}</span>`, pc(100 * c[2] / v.total), c[2] / v.total, null, c[4] || !eleito ? '' : 'n']), 1);

  // régua: onde o lugar está entre os seus pares. vs = [[nome, valor]], o de fora vem em eu
  const mediana = v => { const s = v.slice().sort((a, b) => a - b), k = s.length >> 1; return s.length % 2 ? s[k] : (s[k - 1] + s[k]) / 2; };
  function regua(vs, eu, fmt, alt) {
    const v = vs.map(x => x[1]).concat(eu[1]), mn = Math.min(...v), mx = Math.max(...v), X = x => (mx > mn ? 100 * (x - mn) / (mx - mn) : 50).toFixed(1), d = x => esc(`<b>${esc(x[0])}</b><br>${fmt(x[1])}`);
    return `<span class="regua" role="img" aria-label="${esc(alt)}"><svg viewBox="0 0 260 28" preserveAspectRatio="none" aria-hidden="true"><line x1="0" x2="260" y1="14" y2="14" vector-effect="non-scaling-stroke"/></svg><span class="rg-p">${vs.map(x => `<i style="left:${X(x[1])}%" data-d="${d(x)}"></i>`).join('')}<i class="md" style="left:${X(mediana(v))}%"></i><i class="eu" style="left:${X(eu[1])}%" data-d="${d(eu)}"></i></span></span>`;
  }
  // régua de traços, um para cada colega: vs = [[valor, é do mesmo partido?]]
  function reguaTracos(vs, eu, alt) {
    const X = x => x.toFixed(2);   // de 0 a 100% em todas: as réguas de uma ficha ficam uma embaixo da outra e só se comparam na mesma escala
    const tr = (b, c) => `<path class="tk ${c}" vector-effect="non-scaling-stroke" d="${vs.filter(x => !!x[1] === b).map(x => `M${X(x[0])} 4V24`).join('')}"/>`;
    return `<span class="regua rd"><svg viewBox="0 0 100 28" preserveAspectRatio="none" role="img" aria-label="${esc(alt)}">${tr(false, '')}${tr(true, 'b')}<path class="tk eu" vector-effect="non-scaling-stroke" d="M${X(eu)} 0V28"/></svg><span class="eixo"><span>0%</span><span>50%</span><span>100%</span></span></span>`;
  }
  // linhas com a mesma escala: séries {v, c, n}. O traço estica com a tela, o texto não
  // valores(v) escreve o número em cada ponto da primeira série, e os rótulos do eixo ficam embaixo dos pontos: para poucas datas
  function linha(ser, { h = 200, mn = 0, mx = 100, fmt = v => pc(v, 0), eixo = [0, 50, 100], fim, dica, rot, alt, valores }) {
    const u = Math.max(1, ser[0].v.length - 1), X = i => 100 * i / u, Y = v => 100 * (1 - (v - mn) / (mx - mn));
    const t = s => { let novo = 1; return s.v.map((v, i) => { if (v == null) { novo = 1; return ''; } const r = `${novo ? 'M' : 'L'}${X(i).toFixed(2)} ${Y(v).toFixed(2)}`; novo = 0; return r; }).join(''); };
    const ult = s => { let i = s.v.length - 1; while (i > 0 && s.v[i] == null) i--; return i; };
    // os nomes no fim da linha não se encostam: os que ficam a menos de 18 pixels se afastam por igual; a série que para antes leva o nome em cima do último ponto
    const ys = ser.map(s => Y(s.v[ult(s)]) * h / 100), antes = ser.map(s => ult(s) < u), cima = ys.map((_, i) => i).filter(i => !antes[i]).sort((a, b) => ys[a] - ys[b] || a - b);
    for (let volta = 0; volta < 24; volta++) cima.slice(1).forEach((i, k) => { const j = cima[k], falta = 18 - (ys[i] - ys[j]); if (falta > .1) { ys[i] += falta / 2; ys[j] -= falta / 2; } });
    const passa = cima.length ? Math.min(0, ys[cima[0]] - 4) || Math.max(0, ys[cima[cima.length - 1]] - h + 4) : 0;   // e não saem do desenho
    if (cima.length * 18 < h) cima.forEach(i => { ys[i] -= passa; });
    const pe = Math.round(Math.max(...eixo.map(v => String(fmt(v)).length)) * 7.4 + 8);   // a coluna dos números do eixo: a linha não passa por trás deles
    // o número fica acima do ponto; vai para baixo quando outra linha passa logo acima e o lado de baixo está livre
    const perto = (i, v, lado) => ser.slice(1).some(s => s.v[i] != null && (s.v[i] - v) * lado > 0 && Math.abs(Y(s.v[i]) - Y(v)) * h / 100 < 30);
    const pontos = !valores ? '' : ser[0].v.map((v, i) => { if (v == null) return ''; const baixo = v > mn + (mx - mn) * .2 && (perto(i, v, 1) && !perto(i, v, -1) || v > mx - (mx - mn) * .1); return `<i class="p ${ser[0].c}" style="left:${X(i).toFixed(2)}%;top:${Y(v).toFixed(2)}%"></i><b class="vl${baixo ? ' vl--b' : ''}" style="left:${X(i).toFixed(2)}%;top:${Y(v).toFixed(2)}%">${valores(v)}</b>`; }).join('');
    return `<div class="lin${fim ? ' r' : ''}${valores ? ' lin--v' : ''}" style="--y:${pe}px"${alt ? ` role="img" aria-label="${esc(alt)}"` : ''}><div style="position:relative;height:${h}px"><svg viewBox="0 0 100 100" preserveAspectRatio="none" style="height:100%" aria-hidden="true">${eixo.map(v => `<path class="g" d="M0 ${Y(v)}H100"/>`).join('')}${ser.slice().reverse().map(s => `<path class="${s.c}" d="${t(s)}"/>`).join('')}</svg>${eixo.map(v => `<span class="y" style="top:${Y(v)}%">${fmt(v)}</span>`).join('')}${ser.map((s, i) => `<i class="p ${s.c}" style="left:${X(ult(s)).toFixed(2)}%;top:${Y(s.v[ult(s)])}%"></i>${fim ? `<span class="f ${s.c}${antes[i] ? ' f--m' : ''}" style="top:${ys[i].toFixed(1)}px${antes[i] ? `;left:${X(ult(s)).toFixed(2)}%` : ''}">${esc(s.n)}</span>` : ''}`).reverse().join('')}${pontos}${ser[0].v.map((_, i) => { const a = Math.max(0, X(i - .5)); return `<span class="x" style="left:${a.toFixed(2)}%;width:${(Math.min(100, X(i + .5)) - a).toFixed(2)}%" data-d="${esc(dica(i))}"></span>`; }).join('')}</div>${rot ? `<div class="eixo">${rot.map((x, i) => `<span${valores ? ` style="left:${X(i).toFixed(2)}%"` : ''}>${x}</span>`).join('')}</div>` : ''}</div>`;
  }
  // nuvem de pontos: um traçado por cor, para ficar leve; PTS guarda o que cada ponto é, para a dica. p = [x, y, texto, endereço]
  // cada ponto é um traço de ponta redonda com um centésimo de comprimento: com zero, o Firefox o estica na tela ampliada (painel.css, --z)
  const PTS = {};
  let ptk = 0;
  function pontos(W, H, dia, camadas, alt, extra = '', c = '') {
    const k = 'g' + ptk++;
    PTS[k] = camadas.flatMap(x => x.pts.filter(p => p[2]));
    return `<svg class="pt ${c}" data-g="${k}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(alt)}">${camadas.map(x => `<path class="${x.c}" stroke-width="${x.d || dia}" d="${x.pts.map(p => `M${p[0]} ${p[1]}h.01`).join('')}"/>`).join('')}${extra}<circle class="z" r="${(dia * .85).toFixed(1)}"/></svg>`;
  }

  // uma Casa inteira, um ponto por pessoa, empilhados em faixas do valor (0 a 100): quem vota mais com o governo fica à direita.
  // o.v = valor, o.forte = destaque de cor, o.eu = a pessoa da página
  function nuvem(l, { v, forte, eu, alt, faixa = 2, lado = 3, W = 1100, H = 230, c = '', eixo = [0, 25, 50, 75, 100] }) {
    if (W > 600 && matchMedia('(max-width:860px)').matches) { W = 420; H = 260; faixa = 5; lado = 4; }
    const N = Math.round(100 / faixa), vao = W / N, col = Array.from({ length: N }, () => []);
    l.forEach(x => col[Math.min(N - 1, Math.floor(v(x) / faixa))].push(x));
    const linhas = Math.max(1, ...col.map(x => Math.ceil(x.length / lado))), passo = Math.min(vao / lado, H / linhas), A = [], B = [];
    H = Math.ceil(passo * linhas) + 2;
    let extra = '';
    col.forEach((xs, k) => xs.sort((a, b) => (forte(b) ? 1 : 0) - (forte(a) ? 1 : 0)).forEach((x, i) => {
      const px = +(k * vao + (vao - passo * lado) / 2 + passo * (i % lado + .5)).toFixed(1), py = +(H - passo * (Math.floor(i / lado) + .5)).toFixed(1);
      (forte(x) ? B : A).push([px, py, `<b>${esc(x.nome)}</b><br>${esc(part(x.partido))}${x.uf ? '-' + x.uf : ''}, ${pc(v(x))}`, eu && eu(x) ? null : '/parlamentar?id=' + encodeURIComponent(x.id)]);
      if (eu && eu(x)) extra = `<circle class="eu" cx="${px}" cy="${py}" r="${(passo * .62).toFixed(1)}"/>`;
    }));
    return `${pontos(W, H, +(passo * .74).toFixed(1), [{ c: 'c', pts: A }, { c: 'f', pts: B }], alt, extra, c)}<div class="eixo">${eixo.map(x => `<span>${x}%</span>`).join('')}</div>`;
  }

  // ---------- quadros ----------
  // dois quadros de um terço viram duas metades, e um sozinho ocupa a linha
  const TERCO = '<div class="q t"';
  const fx = (...q) => { const l = q.filter(Boolean), so = l.length < 3 && l.every(x => x.startsWith(TERCO)); return l.length ? `<section class="fx">${(so ? l.map(x => x.replace(TERCO, l.length === 1 ? '<div class="q i"' : '<div class="q "')) : l).join('')}</section>` : ''; };
  // faixa que no celular mostra só os cinco primeiros de cada ranking: precisa ter o atalho "Ver" para a lista inteira
  const curto = h => h.replace('<section class="fx', '<section class="fx cel5');
  // quadros secundários: no celular fica só o título de cada um, e o toque abre (P.recolhe). h = um quadro ou uma faixa inteira; k = o
  // nome deles na página. subrec: o mesmo para um pedaço de quadro, que começa num h3
  const rec = (k, h) => { let i = 0; return h && h.replace(/<div class="q [^"]*"/g, x => `${x} data-rec="${k}${i++ || ''}"`); };
  const subrec = (k, h3, corpo) => `<div data-rec="${k}">${h3}${corpo}</div>`;
  // "Clique em…", "Toque para…": instrução que só vale na tela e some na folha impressa
  const naTela = t => String(t).replace(/(^|[.:] )((?:Clique|Toque) [^.]*\.?)/, '$1<span class="so-tela">$2</span>');
  const q = (c, t, sub, corpo) => `<div class="q ${c}"><h2>${t}</h2>${sub ? `<p class="sub">${naTela(sub)}</p>` : ''}${corpo}</div>`;
  const vai = (k, t, sec) => `<button type="button" class="ver" data-ir="${k}"${sec ? ` data-sec="${sec}"` : ''}>${t}</button>`;
  // as últimas notícias das agências oficiais ligadas à ficha, até três (tratamento/manchetes.py): lado a lado no computador, em lista no celular.
  // O recorte guarda a agência e o resto do endereço, e assim o link só leva ao site dela. de = de quem é a ficha
  const AGENCIAS = { camara: ['Agência Câmara', 'https://www.camara.leg.br/noticias/'], senado: ['Agência Senado', 'https://www12.senado.leg.br/noticias/materias/'],
    gov: ['Agência Gov', 'https://agenciagov.ebc.com.br/noticias/'], brasil: ['Agência Brasil', 'https://agenciabrasil.ebc.com.br/'], agu: ['Advocacia-Geral da União', 'https://www.gov.br/agu/pt-br/comunicacao/noticias/'] };
  const noticias = (l, cls = '') => `<ul class="mch ${cls}">${l.map(([quando, tit, ag, fim]) => `<li><a href="${esc(AGENCIAS[ag][1] + fim)}" target="_blank" rel="noopener">${esc(tit)}</a><span class="sub">${AGENCIAS[ag][0]}, ${P.dataHora(quando)}</span></li>`).join('')}</ul>`;
  const manchetes = (l, de) => (l || []).length ? fx(q('i', 'Nas agências oficiais', `${l.length > 1 ? `As ${l.length === 2 ? 'duas' : 'três'} notícias mais novas` : 'A notícia mais nova'} ${l.length > 1 ? de : de.replace(/^que citam/, 'que cita')}. <a class="liga" href="/sobre#manchetes">Como são escolhidas</a>`, noticias(l))) : '';
  // quadros de número com o desenho embaixo: x = [rótulo, valor, desenho, frase, medida]. Com medida, o quadro inteiro é um botão que
  // abre a comparação em tamanho grande (paginas/comparar.js)
  const regs = (l, nota) => l.length ? `<div class="regs${l.some(x => x[4]) ? ' regs--a' : ''}">${l.map(x => { const t = `<span>${x[0]}${x[4] ? AMPLIA : ''}</span><strong>${x[1]}</strong>${x[2]}<span class="sub">${x[3]}</span>`; return x[4] ? `<button type="button" data-cmp="${x[4]}" aria-haspopup="dialog">${t}</button>` : `<div>${t}</div>`; }).join('')}${nota ? `<p class="fonte">${naTela(nota)}</p>` : ''}</div>` : '';
  // o que está em aberto: até três números que levam à aba certa. x = [aba, número, frase]
  const aberto = l => l.length ? `<div class="abt"><h3>Em andamento com a União</h3><div>${l.map(x => `<button type="button" data-ir="${x[0]}"><strong>${x[1]}</strong><span class="sub">${x[2]}</span></button>`).join('')}</div></div>` : '';
  // sem nome ainda, só a frase: o retrato vazio e o título grande anunciavam uma informação que não existe
  const preside = (foto, nome, p, txt) => !nome ? `<div class="pcam pcam--falta"><span class="sub">${txt}</span></div>` : `<div class="pcam">${foto}<div><b>${nome}</b>${p ? ` <span class="nada">${esc(part(p))}</span>` : ''}<span class="sub">${txt}</span></div></div>`;

  // encarte: c = {w, h, d}; marca = contorno do estado (texto) ou [x, y] da cidade; largura em pixels, com até 76 de altura
  const encarte = (c, marca, rot, largura, larg = c && Math.round(Math.min(largura, 76 * c.w / c.h))) => !c ? '' : `<div class="enc"><svg viewBox="0 0 ${c.w} ${c.h}" style="width:${larg}px" aria-hidden="true"><path d="${c.d}"/>${Array.isArray(marca) ? `<circle cx="${marca[0]}" cy="${marca[1]}" r="${(5 * c.w / larg).toFixed(1)}" style="stroke-width:${(1.6 * c.w / larg).toFixed(1)}"/>` : marca ? `<path class="eu" d="${marca}"/>` : ''}</svg><span>${rot}</span></div>`;

  // ---------- "Baixar CSV" fora das tabelas ordenáveis: cols = [[rótulo, linha => valor]] ----------
  const CSV = {};
  let csvk = 0;
  const csv = (nome, colunas, linhas) => { const k = 'c' + csvk++; CSV[k] = [nome, colunas, linhas]; return `<button type="button" class="ver" data-csvq="${k}">Baixar CSV</button>`; };
  document.addEventListener('click', ev => {
    const b = ev.target.closest('[data-csvq]');
    if (!b) return;
    const [nome, colunas, linhas] = CSV[b.dataset.csvq];
    P.baixarCsv(nome, colunas.map(([rot, v]) => ({ rot, v })), typeof linhas === 'function' ? linhas() : linhas);
  });

  // quantas linhas de cidade enchem a altura do mapa ao lado (no celular a lista vem embaixo dele)
  const aoLado = m => m && innerWidth > 860 ? Math.max(6, Math.min(12, Math.round(14 * m.h / m.w))) : 6;

  // ---------- lista que abre: mostra k itens e um botão que traz o resto; corpo(k) devolve o HTML dos k primeiros ----------
  const LST = {};
  let lstk = 0;
  function abre(total, k, corpo, { rotulo, passo, pe = '' } = {}) {
    const id = 'l' + lstk++, vis = Math.min(k, total);
    LST[id] = { total, corpo, passo, k: vis };
    return `<div data-lst="${id}"><div>${corpo(vis)}</div>${P.naFolha(vis, total)}${total > vis || pe ? `<div class="pe">${total > vis ? `<button type="button" class="ver" data-abre>${rotulo || `Mostrar os ${n(total)}`}</button>` : ''}${pe}</div>` : ''}</div>`;
  }
  /* Logo abaixo dos filtros: com até cinco resultados, os nomes, com link; com mais, o atalho até a lista, que começa depois dos gráficos.
     id = o da tabela; filtrado = há filtro escolhido; item = linha → [figura, nome com link, linha de apoio]; ir = o texto do atalho */
  function achados(form, id, l, filtrado, item, ir) {
    let cx = form.nextElementSibling;
    if (!cx.matches('.achados')) { cx = document.createElement('div'); cx.className = 'achados'; form.after(cx); }
    cx.innerHTML = !l.length ? '' : filtrado && l.length <= 5 ? `<ul class="ach">${l.map(x => `<li>${pes(...item(x))}</li>`).join('')}</ul>` : `<a class="ver" href="#${id}">${ir}</a>`;
    const a = cx.querySelector('.ver');
    if (a) a.onclick = ev => { ev.preventDefault(); document.getElementById(id).closest('.q,.bloco').scrollIntoView({ block: 'start' }); };
  }
  document.addEventListener('click', ev => {
    const b = ev.target.closest('[data-abre]');
    if (!b) return;
    const cx = b.closest('[data-lst]'), l = LST[cx.dataset.lst];
    l.k = Math.min(l.total, l.passo ? l.k + l.passo : l.total);
    cx.firstElementChild.innerHTML = l.corpo(l.k);
    cx.children[1].outerHTML = P.naFolha(l.k, l.total);
    if (l.k >= l.total) b.remove();
  });

  // ---------- janela por cima da página: Esc, o botão ou um clique fora fecham, e o foco volta para onde estava ----------
  let jan = null, aoFechar = null;
  const fecho = '<button type="button" class="jan__x" data-fecha aria-label="Fechar"><svg viewBox="0 0 14 14" aria-hidden="true"><path d="M2 2l10 10M12 2L2 12"/></svg></button>';
  // devolve o corpo da janela, já à vista (dá para medir). fecha() roda quando ela sai da tela
  function janela(titulo, sub, corpo, classe = '', fecha = null) {
    if (!jan) {
      jan = document.createElement('dialog');
      jan.setAttribute('aria-labelledby', 'janTit');
      jan.addEventListener('click', ev => { if (ev.target === jan || ev.target.closest('[data-fecha]')) jan.close(); });
      jan.addEventListener('close', () => { some(); jan.innerHTML = ''; const f = aoFechar; aoFechar = null; if (f) f(); });
      document.body.append(jan);
    }
    jan.className = 'jan ' + classe; aoFechar = fecha;
    jan.innerHTML = `<div class="jan__c fch"><header class="jan__h"><div><h2 id="janTit">${titulo}</h2>${sub ? `<p class="sub">${sub}</p>` : ''}</div>${fecho}</header>${corpo}</div>`;
    if (!jan.open) jan.showModal();
    jan.scrollTop = 0;
    return jan.firstElementChild;
  }

  // ---------- duas leituras do mesmo quadro, com um botão que troca: "1º turno" e "2º turno", "Total" e "Por habitante" ----------
  // opcoes = [[valor, rótulo]]; campo = o nome na URL; padrao fica fora dela. Quadros com o mesmo campo trocam juntos
  function troca(campo, opcoes, corpo, padrao = opcoes[0][0], rotulo = '') {
    const pedido = P.param(campo, padrao), eu = opcoes.some(o => o[0] === pedido) ? pedido : padrao;
    return `<div class="troca" role="group"${rotulo ? ` aria-label="${esc(rotulo)}"` : ''}>${opcoes.map(o => `<button type="button" data-troca="${campo}" data-v="${o[0]}" data-pd="${padrao}" aria-pressed="${o[0] === eu}">${o[1]}</button>`).join('')}</div>${opcoes.map(o => `<div data-troca-p="${campo}" data-v="${o[0]}"${o[0] === eu ? '' : ' hidden'}>${corpo(o[0])}</div>`).join('')}`;
  }
  document.addEventListener('click', ev => {
    const b = ev.target.closest('[data-troca]');
    if (!b) return;
    const { troca: c, v, pd } = b.dataset;
    P.params({ [c]: v === pd ? '' : v });
    document.querySelectorAll(`[data-troca="${c}"]`).forEach(x => x.setAttribute('aria-pressed', x.dataset.v === v));
    document.querySelectorAll(`[data-troca-p="${c}"]`).forEach(x => { x.hidden = x.dataset.v !== v; });
  });

  // ---------- dica curta: do próprio elemento (data-d) ou do ponto mais próximo ----------
  let dica = null, tocado = null;
  const some = () => { if (dica && !dica.hidden) { dica.hidden = true; document.querySelectorAll('.pt .z').forEach(z => { z.style.opacity = 0; }); } };
  function mostra(h, x, y) {
    if (!dica) { dica = document.createElement('div'); dica.id = 'dicaF'; }
    const casa = jan && jan.open ? jan : document.body;   // com a janela aberta, só o que está dentro dela fica por cima
    if (dica.parentNode !== casa) casa.append(dica);
    dica.innerHTML = h; dica.hidden = false;
    const r = dica.getBoundingClientRect(), k = P.zoom();
    dica.style.left = Math.max(8, Math.min(innerWidth - r.width - 8, x + 14)) / k + 'px';
    dica.style.top = (y + r.height + 26 > innerHeight ? y - r.height - 12 : y + 16) / k + 'px';
  }
  // o ponto da nuvem mais perto do cursor ou do dedo, com a dica dele
  function perto(s, ev, raio, extra) {
    const m = s.getScreenCTM(), z = s.querySelector('.z');
    if (!m) return some();
    const x = (ev.clientX - m.e) / m.a, y = (ev.clientY - m.f) / m.d, max = (raio / m.a) ** 2;
    let b = null, bd = 1e9;
    for (const p of PTS[s.dataset.g]) { const w = (p[0] - x) ** 2 + (p[1] - y) ** 2; if (w < bd) { bd = w; b = p; } }
    s.style.cursor = b && bd <= max && b[3] ? 'pointer' : '';
    if (!b || bd > max) { s._p = null; return some(); }
    s._p = b; z.setAttribute('cx', b[0]); z.setAttribute('cy', b[1]); z.style.opacity = 1;
    mostra(b[2] + (extra && b[3] ? extra : ''), ev.clientX, ev.clientY);
  }
  document.addEventListener('pointermove', ev => {
    if (ev.pointerType !== 'mouse' || !ev.target.closest) return;
    const d = ev.target.closest('[data-d]');
    if (d) return mostra(d.dataset.d, ev.clientX, ev.clientY);
    const s = ev.target.closest('.pt[data-g]');
    if (s) perto(s, ev, 14); else some();
  });
  document.addEventListener('click', ev => {
    const s = ev.target.closest('.pt[data-g]');
    if (!s || ev.target.closest('a')) return;
    if (matchMedia('(hover:none)').matches) { const antes = s._p; perto(s, ev, 24, '<br>Toque de novo para abrir'); if (s._p !== antes || !antes) return; }
    if (s._p && s._p[3]) location.href = s._p[3];
  });
  // no toque, o primeiro abre a dica; no mapa e nas marcas de votação, o segundo toque no mesmo lugar abre a página
  document.addEventListener('click', ev => {
    if (!matchMedia('(hover:none)').matches) return;
    const d = ev.target.closest('[data-cmp]') ? null : ev.target.closest('[data-d]');   // a régua inteira é um botão: o dedo abre a comparação
    if (!d) { tocado = null; return ev.target.closest('.pt[data-g]') ? undefined : some(); }
    const a = d.closest('svg a,.mks a');
    if (a && tocado !== d) ev.preventDefault();
    if (!a || tocado !== d) { tocado = d; mostra(d.dataset.d + (a ? '<br>Toque de novo para abrir' : ''), ev.clientX, ev.clientY); }
  });
  window.addEventListener('scroll', some, { passive: true });

  return { porTema, manchetes, noticias, n, R, Rx, inteiro, pc, plural, soma, MES, part, comPart, doPart, paraPart, peloPart, noPart, faixas, cinco, legCinco, histo, aVista, cidades, variou, lk, lMun, lPar, av, avFolha, folha, fotoPar, retrato, nada, LUPA, AMPLIA, leg2, EMP_PAGO, cols, eixoAnos, toque, trilho, bh, fila, rank, pes, avUf, cel, opTemas, noTema, temasDe, tq, mini, mudou, cadeiras, porPartido, tabPartidos, urna, mediana, regua, reguaTracos, linhasDePontos, linha, pontos, nuvem, fx, rec, subrec, curto, naTela, q, vai, aoLado, regs, aberto, preside, encarte, janela, troca, csv, abre, achados, semPlacar, placar, orientou, resultado, porProjeto, desfecho, projeto, votoProjeto, votoFilha, minuscula, trocou, marcas, COR_CASA };
})();
