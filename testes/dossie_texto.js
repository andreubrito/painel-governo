/* Confere a conferência do dossiê: node testes/dossie_texto.js. Número fora do fato citado tem de reprovar; o mesmo número escrito de outro jeito, não. */
'use strict';
const A = require('assert'), D = require('../ferramentas/dossie/texto.js');
const base = {
  F1: { t: 'Votou como o governo orientou em 89,4% das 284 votações (254 votos iguais)', f: 'Câmara', d: '2026-12-30', u: 'https://exemplo/a' },
  F2: { t: 'De 2023 a 2026: R$ 140 mi empenhados e R$ 4,8 mi ainda por pagar; 10.362 votos', f: 'CGU', d: '2026-12-16', u: 'https://exemplo/b' },
  F3: { t: '24/11/2026: orientou no Projeto de Lei Complementar nº 299, de 2026, em Santana do Ipanema', f: 'Câmara', d: '2026-11-24', u: 'https://exemplo/c' },
};
const roda = (t, sec = 'Em resumo') => D.confere(D.le(`# ${sec}\n\n${t}`), base, '');
const passa = t => A.deepStrictEqual(roda(t).erros, [], t), reprova = (t, re) => { const e = roda(t).erros.join('\n'); A.ok(re.test(e), `${t}\n→ ${e || 'passou, e não podia'}`); };

passa('Votou com o governo em 89,4% das 284 votações [F1].');
passa('Votou com o governo em 89% das votações [F1].');                         // arredondado para menos casas
passa('Faltam R$ 4,8 milhões dos R$ 140 milhões, com 10.362 votos [F2].');       // mi e milhões
passa('Em 24 de novembro de 2026, falou do PLP 299/2026 [F3].');                 // data por extenso e número do projeto
passa('Em novembro de 2026, falou [F3]. De 2023 em diante, R$ 140 milhões [F2].');
reprova('Votou com o governo em 88% das votações [F1].', /88%/);
reprova('Votou com o governo em 89,6% das votações [F1].', /89,6%/);
reprova('São R$ 140,3 milhões [F2].', /140,3/);                                  // mais preciso que a fonte
reprova('Faltam R$ 4,8 bilhões [F2].', /4,8 bilhões/);
reprova('Teve 10.363 votos [F2].', /10\.363/);
reprova('Teve 89,4 votos [F1].', /89,4/);                                        // percentual não vira contagem
reprova('Em 25/11/2026, falou [F3].', /25\/11\/2026/);
reprova('Falou do PLP 300/2026 [F3].', /300\/2026/);
reprova('Votou com o governo em 89,4% das votações.', /sem fonte/);
reprova('Votou em 284 votações [F1]. É muito influente na bancada.', /última frase/);
reprova('Votou em 284 votações [F9].', /código sem fato/);
reprova('## Os 300 votos\n\nVotou em 284 votações [F1].', /título/);
A.deepStrictEqual(roda('- Não achamos quem assume.', 'O que falta saber').erros, []);
A.ok(/número sem fonte/.test(roda('- Não achamos os 12 nomes.', 'O que falta saber').erros.join()));
A.ok(/Fulano Beltrano/.test(roda('Votou ao lado de Fulano Beltrano em 284 votações [F1].').avisos.join()));
passa('## Emendas\n\nFaltam R$ 4,8 milhões [F2].\n\n> Quando saem os R$ 4,8 milhões?');   // a pergunta usa os fatos do assunto

const h = D.desenha(D.le('# Em resumo\n\nVotou <b>x</b> em 284 votações [F1 F3]. Faltam R$ 4,8 milhões [F2 F1].'), base, { topo: '<h1>x</h1>', marca: 'Site', dia: '2026-12-30', folha: true });
A.ok(h.includes('&lt;b&gt;x&lt;/b&gt;') && h.includes('<a href="#f1">1</a> <a href="#f2">2</a>') && h.includes('<a href="#f1">1</a> <a href="#f3">3</a>') && (h.match(/<li id="f/g) || []).length === 3);
console.log('dossiê: a conferência do texto reprova o que tem de reprovar');
