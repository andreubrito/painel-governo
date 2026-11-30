#!/usr/bin/env python3
"""Teste da página "Comissões e blocos" em Chrome headless: arquivo único (padrão) ou versão do site (--site).
A versão do site precisa de /tmp/sitetest/styles.css (cópia da folha de estilo do site); o login vira um arquivo vazio."""
import asyncio, os, shutil, subprocess, sys, time, json
from playwright.async_api import async_playwright
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); SITE = "--site" in sys.argv
ARQ = os.path.abspath(os.path.join(RAIZ, "saida", "Comissoes_e_Blocos_2027.html"))
URL = "http://localhost:8766/comissoes.html" if SITE else "file://" + ARQ
FOTOS = os.path.join(RAIZ, "testes", "fotos_site" if SITE else "fotos"); os.makedirs(FOTOS, exist_ok=True)
falhas = []
def confere(ok, msg):
    if not ok: falhas.append(msg); print("   FALHA:", msg)

async def roda():
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={"width": 1440, "height": 900}); erros = []
        pg.on("console", lambda m: erros.append(m.text) if m.type == "error" else None); pg.on("pageerror", lambda e: erros.append(str(e)))
        await pg.goto(URL); await pg.wait_for_timeout(900)
        confere(await pg.evaluate("document.fonts.check('16px Archivo')"), "letra Archivo carregada")
        if SITE: confere(await pg.evaluate("!!document.querySelector('script[src=\"auth.js\"]') && !!document.querySelector('link[href=\"styles.css\"]') && !!document.querySelector('.site-nav a.ativa[href=\"comissoes.html\"]')"), "login, folha de estilo e menu do site")
        print("1. abre ok")
        # 2. somas: em cada comissão, blocos e bancadas somam o número de vagas; a coalizão não passa das vagas
        soma = """(() => { const L = [...document.querySelectorAll('#cmTab tbody tr')]; return L.map(tr => { const t = [...tr.children].map(c => c.textContent.trim()); const n = t.length; const v = +t[1]; const cols = t.slice(2, n - 2).map(x => x === '·' ? 0 : +x); return [t[0].slice(0, 8), v, cols.reduce((a, x) => a + x, 0), parseInt(t[n - 2]), parseFloat(t[n - 1].replace(',', '.'))]; }); })()"""
        for aba, ncom, tot in (("senado", 16, 300), ("camara", 30, 877)):
            await pg.click(f'.co-tab[data-aba={aba}]'); await pg.wait_for_timeout(300)
            ops = await pg.evaluate("[...document.querySelector('#cmPreset').options].map(o => o.value)")
            for pr in ops:
                await pg.select_option("#cmPreset", pr); await pg.wait_for_timeout(150)
                for vista in ("#cmVistaB", "#cmVistaU"):
                    await pg.click(vista); await pg.wait_for_timeout(120)
                    L = await pg.evaluate(soma)
                    confere(len(L) == ncom and all(x[1] == x[2] for x in L) and sum(x[1] for x in L) == tot, f"{aba}/{pr}/{vista}: soma das colunas igual às vagas ({[x for x in L if x[1] != x[2]][:3]})")
                    confere(all(0 <= x[3] <= x[1] and 0 <= x[4] <= x[1] for x in L), f"{aba}/{pr}: coalizão e apoio dentro do número de vagas")
                g = await pg.evaluate("[...document.querySelectorAll('#cmGrupos tbody tr.cm-tot td')].map(c => c.textContent.trim())")
                confere(g[2] == str(tot) and g[3] == str(ncom), f"{aba}/{pr}: totais do quadro de blocos {g}")
        print("2. somas ok")
        # 3. Senado, blocos de hoje: PL na CCJ, aviso do bloco abaixo do mínimo
        await pg.click('.co-tab[data-aba=senado]'); await pg.select_option("#cmPreset", "hoje"); await pg.select_option("#cmBanc", "PL"); await pg.select_option("#cmCom", "CCJ"); await pg.wait_for_timeout(200)
        fr = await pg.inner_text("#cmFrase"); av = await pg.inner_text("#cmAviso")
        confere("PL" in fr and "27 vagas" in fr and "CCJ" in fr, f"frase do PL na CCJ: {fr}"); confere("abaixo do mínimo de 9" in av, f"aviso do bloco pequeno: {av[:80]}")
        await pg.select_option("#cmPreset", "sos"); await pg.wait_for_timeout(200)
        confere(await pg.evaluate("document.querySelector('#cmAviso').hidden"), "sem blocos, sem aviso")
        fr2 = await pg.inner_text("#cmFrase"); confere("9 ou 10" in fr2 or "9 das" in fr2 or "10 das" in fr2, f"PL sozinho na CCJ: {fr2}")
        print("3. Senado ok:", fr, "|", fr2)
        # 4. desenho próprio: mover uma bancada muda o cenário para "Desenho próprio" e fica guardado
        await pg.click("#cmEd summary"); await pg.wait_for_timeout(150)
        await pg.select_option('#cmEdGrade select[data-u="PL"]', "A"); await pg.select_option('#cmEdGrade select[data-u="NOVO"]', "A"); await pg.wait_for_timeout(200)
        confere(await pg.evaluate("document.querySelector('#cmPreset').value") == "livre", "editar blocos vira desenho próprio")
        confere(await pg.evaluate("[...document.querySelectorAll('#cmGrupos tbody tr td:first-child b')].map(b => b.textContent)[0]") == "Bloco A", "bloco montado à mão aparece no quadro")
        await pg.reload(); await pg.wait_for_timeout(700)
        confere(await pg.evaluate("document.querySelector('#cmPreset').value") == "livre", "desenho próprio volta depois de recarregar")
        await pg.select_option("#cmPreset", "hoje"); await pg.wait_for_timeout(150)
        print("4. desenho próprio ok")
        # 5. coalizão: trocar o cenário muda a coluna e o bloco do governo
        await pg.select_option("#cmPreset", "duas"); await pg.wait_for_timeout(150); a = await pg.evaluate(soma)
        await pg.select_option("#cmCen", "nucleo"); await pg.wait_for_timeout(200); c = await pg.evaluate(soma)
        confere(a[0][3] > c[0][3], f"governo de minoria tem menos vagas na CCJ ({a[0][3]} e {c[0][3]})")
        await pg.select_option("#cmCen", "lula3"); await pg.select_option("#cmPreset", "hoje"); await pg.wait_for_timeout(150)
        # 6. clique na linha leva a comissão para o quadro de cima
        await pg.click('#cmTab tbody tr[data-c="CAE"]'); await pg.wait_for_timeout(500)
        confere("CAE" in await pg.inner_text("#cmFrase"), "clique na linha escolhe a comissão")
        print("5-6. coalizão e clique ok")
        # 7. histórico e regras
        await pg.click('.co-tab[data-aba=historico]'); await pg.wait_for_timeout(300)
        h = await pg.evaluate("['#cmHs', '#cmHsPres', '#cmHc', '#cmHcPres', '#cmHcLista'].map(s => document.querySelectorAll(s + ' tbody tr').length)")
        confere(h == [16, 8, 30, 16, 30], f"tabelas do histórico {h}"); confere("16 das 16" in await pg.inner_text("#cmHsSub"), "histórico do Senado: 16 de 16")
        if not SITE: await pg.screenshot(path=FOTOS + "/cm_historico.png", full_page=True)
        await pg.click('.co-tab[data-aba=regras]'); await pg.wait_for_timeout(300)
        confere(len(await pg.inner_text("#cmRegConf")) > 200 and await pg.evaluate("document.querySelectorAll('#cmPaneReg h3').length") == 8 and await pg.evaluate("location.hash") == "#regras", "regras: oito itens e endereço da aba")
        confere(not await pg.evaluate("[...document.querySelectorAll('.cmGer')].some(e => !e.textContent.trim())"), "data dos dados preenchida")
        print("7. histórico e regras ok")
        # 8. larguras: nada estoura em nenhuma aba
        for w in (390, 768, 1024, 1440, 1920):
            await pg.set_viewport_size({"width": w, "height": 900})
            for aba in ("senado", "camara", "historico", "regras"):
                await pg.click(f'.co-tab[data-aba={aba}]'); await pg.wait_for_timeout(200)
                est = await pg.evaluate("document.documentElement.scrollWidth - innerWidth"); confere(est <= 1, f"estouro de {est} px em {w} px, aba {aba}")
                if aba in ("senado", "camara"):
                    fora = await pg.evaluate("[...document.querySelectorAll('#cmFig .cm-maj, #cmFig .cm-chave span, #cmFrase')].filter(e => { const r = e.getBoundingClientRect(); return r.right > innerWidth + 1 || r.left < -1; }).length")
                    confere(fora == 0, f"rótulo fora da tela em {w} px, aba {aba}")
            if w in (390, 1440):
                await pg.click('.co-tab[data-aba=senado]'); await pg.wait_for_timeout(200); await pg.screenshot(path=f"{FOTOS}/cm_senado_{w}.png", full_page=True)
                await pg.click('.co-tab[data-aba=camara]'); await pg.wait_for_timeout(200); await pg.screenshot(path=f"{FOTOS}/cm_camara_{w}.png", full_page=True)
        print("8. larguras ok")
        confere(not erros, f"erros de console: {erros[:3]}")
        await b.close()

if SITE:
    raiz = "/tmp/sitetest"; assert os.path.exists(raiz + "/styles.css"), "falta /tmp/sitetest/styles.css"
    os.makedirs(raiz + "/data", exist_ok=True); open(raiz + "/auth.js", "w").write("/* stub local */\n")
    for f in ("comissoes.html", "comissoes.css", "comissoes.js", "coalizoes.css"): shutil.copy(os.path.join(RAIZ, "saida", "site", f), raiz)
    shutil.copy(os.path.join(RAIZ, "saida", "site", "data", "comissoes_dados.js"), raiz + "/data")
    srv = subprocess.Popen([sys.executable, "-m", "http.server", "8766", "--directory", raiz], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    try: asyncio.run(roda())
    finally: srv.terminate()
else: asyncio.run(roda())
print("RESULTADO:", "tudo certo" if not falhas else f"{len(falhas)} falha(s)")
sys.exit(1 if falhas else 0)
