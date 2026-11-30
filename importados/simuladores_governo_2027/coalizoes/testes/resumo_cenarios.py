import asyncio, json, os
from playwright.async_api import async_playwright
ARQ = "file://" + os.path.abspath("saida/Simulador_de_Coalizoes_2027.html")
JS = """() => { const A = window.__coalizoes, D = window.__APL_COALIZOES__, out = {cen: [], sen: {}};
  const difs = {mediana: {C: D.camara.dq['50'], S: D.senado.dq['50']}, dificil: {C: D.camara.dq['75'], S: D.senado.dq['75']}};
  A.PRE.forEach(c => { const pw = A.pesos(c), l = {nome: c.nome};
    Object.keys(difs).forEach(k => { const rC = A.calcula('C', c, difs[k].C, pw), rS = A.calcula('S', c, difs[k].S, pw);
      l[k] = {baseC: rC.nominal, baseS: rS.nominal, simC: Math.round(rC.sim), sdC: Math.round(1.2816*rC.sdSim), simS: +rS.sim.toFixed(1), sdS: +(1.2816*rS.sdSim).toFixed(1),
              abs: [A.chance(rC, A.QUORUNS.abs).p, A.chance(rS, A.QUORUNS.abs).p].map(x => Math.round(x*100)), pec: [A.chance(rC, A.QUORUNS.pec).p, A.chance(rS, A.QUORUNS.pec).p].map(x => Math.round(x*100)),
              veto: [A.chance(rC, A.QUORUNS.veto).p, A.chance(rS, A.QUORUNS.veto).p].map(x => Math.round(x*100)), naoC: Math.round(rC.nao), naoS: +rS.nao.toFixed(1)}; });
    out.cen.push(l); });
  const r = A.calcula('S', A.PRE[0], 0, A.pesos(A.PRE[0])); out.sen = r.nPart; const rc = A.calcula('C', A.PRE[0], 0, A.pesos(A.PRE[0])); out.cam = rc.nPart; return out; }"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"]); pg = await b.new_page(); await pg.goto(ARQ); await pg.wait_for_timeout(800)
        r = await pg.evaluate(JS); json.dump(r, open("saida/resumo_cenarios.json", "w"), ensure_ascii=False, indent=1)
        print("Senado 2027:", dict(sorted(r["sen"].items(), key=lambda kv: -kv[1])))
        for c in r["cen"]:
            m, d = c["mediana"], c["dificil"]
            print(f"{c['nome'][:28]:28s} base {m['baseC']}/{m['baseS']} | mediana: {m['simC']}±{m['sdC']} e {m['simS']}±{m['sdS']} | abs {m['abs']} pec {m['pec']} veto {m['veto']} | difícil: {d['simC']} e {d['simS']} abs {d['abs']} veto {d['veto']} contra {d['naoC']}/{d['naoS']}")
        await b.close()
asyncio.run(main())
