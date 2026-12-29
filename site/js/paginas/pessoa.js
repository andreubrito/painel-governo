/* O que a ficha do parlamentar e o dossiê de audiência dizem do mesmo jeito (window.PP): os cargos na Casa, o que acontece com o
   mandato em 2027, a situação dos projetos de autoria e os votos em Plenário. */
window.PP = (function () {
  'use strict';
  const { json, data, esc } = P, { n, part } = Q;

  const REGISTRADO = v => v === 'S' || v === 'N' || v === 'A' || v === 'O';
  // desfecho das proposições de autoria (recortes/gerar.py, _desfecho), na ordem da barra
  const DESFECHOS = [
    { id: 'norma', rot: 'viraram norma', curto: 'Virou norma', um: 'Viraram lei ou outra norma' },
    { id: 'aprovada', rot: 'aprovadas na Casa de origem', curto: 'Aprovada na Casa de origem', um: 'Aprovados na Casa de origem' },
    { id: 'tramitacao', rot: 'em tramitação na Casa de origem', curto: 'Em tramitação', um: 'Em tramitação' },
    { id: 'encerrada', rot: 'arquivadas, retiradas ou prejudicadas', curto: 'Arquivada ou encerrada', um: 'Arquivados ou encerrados' },
    { id: 'sem', rot: 'sem situação na fonte', curto: 'Sem situação na fonte', um: 'Sem situação na fonte' },
  ];
  const cargoDe = p => p.casa === 'camara' ? (p.sexo === 'F' ? 'Deputada federal' : 'Deputado federal') : p.sexo === 'F' ? 'Senadora' : 'Senador';
  // "Líder" + "Governo na CD" → "Líder do Governo na Câmara"; "Líder do Senado Federal" + "Liderança de Partido no Senado Federal" → "Líder do partido no Senado"
  function fraseLider(l) {
    const b = String(l.bancada || '').replace(/^Liderança /, '').replace('de Partido', 'do partido').replace('de Bloco', 'do bloco')
      .replace(/ na CD$/, ' na Câmara').replace(/ no (CN|Congresso Nacional)$/, ' no Congresso').replace(/ no Senado Federal$/, ' no Senado');
    const partes = b.split(', ').map(x => part(x)), bloco = partes.length > 1;
    const de = /^d[oa] /.test(b) ? '' : bloco ? 'do bloco que reúne ' : /^(Federação|Maioria|Minoria|Oposição|Bancada|REDE)/.test(b) ? 'da ' : 'do ';
    const cargo = l.cargo.replace(/ do (Senado Federal|Congresso Nacional)$/, '').replace('-Líder', '-líder').replace(' Vice-', ' vice-').replace(' Administrativo', ' administrativo');
    return `${cargo} ${de}${bloco ? partes.slice(0, -1).join(', ') + ' e ' + partes[partes.length - 1] : partes[0]}`.replace(/\b(PSDB|PSOL) (CIDADANIA|REDE)\b/, (m, a, c) => `${a} ${part(c)}`);
  }
  const minusc = t => t[0].toLowerCase() + t.slice(1);
  const vira = (p, t) => p.sexo === 'F' ? t.replace(/(Deputad|Prefeit|Eleit|eleit|efetivad)o/g, '$1a').replace(/^(Senador|Vereador|Governador)/, '$1a').replace(/(Vice-)(prefeit|governador)o?/, (m, a, b) => a + b + 'a').replace(/ federala/, ' federal') : t;
  // os cargos em ordem de peso: a presidência da Casa, a liderança, o cargo na Mesa e o resto. O Senado não informa desde quando a Mesa está no cargo
  function cargos(p) {
    const l = (p.liderancas || []).map(x => ({ rot: fraseLider(x), desde: x.desde, peso: /^l[íi]der/i.test(x.cargo) ? 1 : 3 }));
    if (p.mesa) l.push({ rot: p.mesa.cargo, desde: p.mesa.desde, peso: /^Presidente/.test(p.mesa.cargo) ? 0 : 2 });
    return l.sort((a, b) => a.peso - b.peso);
  }
  // o que a eleição de 2026 decidiu sobre a pessoa, em uma frase
  function em2027(p) {
    const camara = p.casa === 'camara', e27 = p.eleito_2027, s27 = p.senado_2027;
    const v26 = ((p.trajetoria || {}).c || []).find(c => c[0] === 2026 && c[5] === 'e'), venceu26 = !e27 && v26 && !(s27 && v26[1] === 'Senador')
      ? `${vira(p, 'Eleito')} ${esc(minusc(vira(p, v26[1])))} em 2026${v26[6] ? `, com ${n(v26[6])} votos` : ''}.` : '';
    return venceu26 ? venceu26 + (s27 && /^mandato até/.test(s27.origem || '') ? ` Tem ${esc(s27.origem)} no Senado.` : '') : e27 ? `${p.sexo === 'F' ? 'Eleita' : 'Eleito'} em 2026 para a Câmara de 2027${e27.partido && e27.partido !== p.partido ? `, pelo ${esc(part(e27.partido))}` : ''}${e27.votos ? `, com ${n(e27.votos)} votos` : ''}.`
      : s27 ? `No Senado de 2027: ${esc(minusc(s27.origem || ''))}.` : camara && p.em_exercicio ? 'Fora da Câmara eleita para 2027.' : p.mandato_ate ? `Mandato até ${data(p.mandato_ate)}.` : '';
  }
  const faltaEm = e => Math.max(0, e.anos.reduce((a, x) => a + x[2] - x[4] - x[5], 0));

  // a ficha traz uma letra por votação (recortes/gerar.py, _votos_em_fila); o que foi a voto vem da lista da página Votações
  async function todosOsVotos(p) {
    const [d, res] = await Promise.all([json('votacoes.json'), P.resumosDe('votacoes')]), l = d.votacoes.filter(x => x.casa === p.casa), F = p.votos;
    if (!F) return [l, [], d.tipos, res, d.temas];
    if (F.v.length !== l.length || F.u !== l[0].id) throw new Error('a ficha e a lista de votações são de coletas diferentes');
    let k = 0;
    return [l, l.map((x, i) => {
      while (F.p[k + 1] && F.p[k + 1][0] <= i) k++;
      return { ...x, voto: F.v[i], mp: F.m[i] === '.' ? null : F.m[i], partido: F.p[k][1] };
    }).filter(x => x.voto !== '.'), d.tipos, res, d.temas];
  }

  return { REGISTRADO, DESFECHOS, cargoDe, cargos, vira, minusc, em2027, faltaEm, todosOsVotos };
})();
