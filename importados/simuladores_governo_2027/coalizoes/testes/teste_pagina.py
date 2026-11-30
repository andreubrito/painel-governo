# Testa o simulador (modelo A): números contra o resumo dos cenários, cada ferramenta, cada aba, erros de console e larguras de tela.
#   python3 testes/teste_pagina.py          -> arquivo único (saida/Simulador_de_Coalizoes_2027.html)
#   python3 testes/teste_pagina.py --site   -> versão do site (saida/site), servida com a folha de estilo real do site e a navegação
# A versão do site precisa de uma cópia de styles.css do site em /tmp/sitetest (o login é substituído por um arquivo vazio).
import asyncio, json, os, shutil, subprocess, sys, time
from playwright.async_api import async_playwright

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SITE = "--site" in sys.argv
ARQ = os.path.abspath(os.path.join(RAIZ, "saida", "Simulador_de_Coalizoes_2027.html"))
URL = "http://localhost:8765/coalizoes.html" if SITE else "file://" + ARQ
REF = json.load(open(os.path.join(RAIZ, "saida", "resumo_cenarios.json"), encoding="utf-8"))["cen"]
FOTOS = os.path.join(RAIZ, "testes", "fotos_site" if SITE else "fotos"); os.makedirs(FOTOS, exist_ok=True)
falhas = []


def confere(cond, msg):
    if not cond: falhas.append(msg); print("   FALHA:", msg)


async def main(fotos=True):
    erros = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox", "--allow-file-access-from-files"])
        ctx = await b.new_context(viewport={"width": 1440, "height": 900}); pg = await ctx.new_page()
        pg.on("console", lambda m: erros.append(m.text) if m.type == "error" else None); pg.on("pageerror", lambda e: erros.append(str(e)))
        await pg.route("**/echarts.min.js", lambda r: r.fulfill(path=os.path.join(RAIZ, "site", "vendor", "echarts.min.js"), content_type="application/javascript"))
        await pg.goto(URL); await pg.evaluate("document.fonts.ready"); await pg.wait_for_timeout(600)
        est = lambda: pg.evaluate("""() => { const P = window.__coalizoes, q = P.QUORUNS[P.S.quorum], c = P.ULT.C, s = P.ULT.S; const t = sel => { const e = document.querySelector(sel); return e ? e.textContent : null; };
            return { C: { sim: c.sim, nao: c.nao, nominal: c.nominal, p: P.chance(c, q).p, sd: c.sdSim }, S: { sim: s.sim, nao: s.nao, nominal: s.nominal, p: P.chance(s, q).p, sd: s.sdSim },
              numC: t('#coHemiC [data-k=val]'), numS: t('#coHemiS [data-k=val]'), saldoC: t('#coCasaC [data-k=saldo]'), saldoS: t('#coCasaS [data-k=saldo]'), frase: document.querySelector('#coConj').firstChild.textContent,
              linhas: document.querySelectorAll('#coEsplanada .co-pr').length, tab: document.querySelectorAll('#coPartidos tr[data-p]').length, cadC: document.querySelectorAll('#coHemiC circle[data-i]').length, cadS: document.querySelectorAll('#coHemiS circle[data-i]').length,
              simC: document.querySelectorAll('#coHemiC circle.s').length, simS: document.querySelectorAll('#coHemiS circle.s').length, nome: P.S.cen.nome, sujo: !document.querySelector('#coSujo').hidden,
              salvos: P.S.salvos.length, pastas: P.S.cen.pastas.length, estouro: document.documentElement.scrollWidth - window.innerWidth } }""")
        aviso = lambda: pg.evaluate("(() => { const e = document.querySelector('#coAviso'); return e.style.display === 'none' ? '' : e.textContent; })()")
        menu = lambda idb: pg.evaluate(f"document.querySelector('#coMenu').open = true; document.querySelector('#{idb}').click()")

        v = await est(); print("inicial:", v["numC"], v["numS"], "|", v["frase"], "|", v["saldoC"], ";", v["saldoS"], "| linhas", v["linhas"], "tabela", v["tab"], "estouro", v["estouro"])
        confere(v["numC"] == "270" and v["numS"] == "34", "números iniciais"); confere(v["cadC"] == 513 and v["cadS"] == 81, "cadeiras")
        confere(v["simC"] == round(v["C"]["sim"]) and v["simS"] == round(v["S"]["sim"]), "cadeiras em cor forte = votos esperados"); confere(v["linhas"] == 10 and v["tab"] == 21, "10 pastas e 21 partidos na tela")
        confere(v["estouro"] <= 0, "estouro em 1440")
        letra = await pg.evaluate("[getComputedStyle(document.querySelector('.tit h1')).fontFamily, document.fonts.check('800 40px Archivo'), getComputedStyle(document.body).backgroundColor, getComputedStyle(document.querySelector('.co-btn--pri')).backgroundColor]")
        confere("Archivo" in letra[0] and letra[1] and letra[2] == "rgb(255, 255, 255)" and letra[3] == "rgb(16, 21, 19)", f"letra, fundo e botão do modelo A ({letra})")
        if SITE:
            nav = await pg.evaluate("(() => { const n = document.querySelector('.site-nav'), a = n && n.querySelector('.int-sub a.ativa'); return n ? [Math.round(n.getBoundingClientRect().height), a ? a.textContent : '', n.querySelectorAll('a').length, getComputedStyle(n).backgroundColor] : null; })()")
            confere(bool(nav) and nav[1] == "Coalizões" and nav[2] >= 10 and nav[0] < 60, f"barra de navegação do site ({nav})")
            confere(await pg.evaluate("!!document.querySelector('script[src=\"auth.js\"]') && !!document.querySelector('link[href=\"styles.css\"]')"), "a página carrega o login e a folha de estilo do site")
        if fotos: await pg.screenshot(path=f"{FOTOS}/sim.png", full_page=True)

        # 1. números de todos os cenários prontos contra o resumo do simulador no ar
        ops = await pg.evaluate("[...document.querySelectorAll('#coCenSel option')].map(o => [o.value, o.textContent])"); n = dif = 0
        for cid, nome in ops:
            r = next((x for x in REF if x["nome"] == nome), None); confere(r is not None, "cenário sem referência: " + nome)
            await pg.select_option("#coCenSel", cid)
            for nivel, q in (("mediana", "q50"), ("dificil", "q75")):
                if not r or nivel not in r: continue
                await pg.select_option("#coDif", q); out = {}
                for qk in ("abs", "pec", "veto"):
                    await pg.select_option("#coQuorum", qk); e = await est(); out[qk] = [round(e["C"]["p"] * 100), round(e["S"]["p"] * 100)]
                m = r[nivel]; calc = dict(baseC=e["C"]["nominal"], baseS=e["S"]["nominal"], simC=round(e["C"]["sim"]), simS=round(e["S"]["sim"], 1), naoC=round(e["C"]["nao"]), naoS=round(e["S"]["nao"], 1),
                                          sdC=round(1.2816 * e["C"]["sd"]), sdS=round(1.2816 * e["S"]["sd"], 1), **out)
                for k in calc:
                    n += 1
                    if k in m and calc[k] != m[k]: dif += 1; print("   DIFERENÇA", nome, nivel, k, calc[k], "x", m[k])
            await pg.select_option("#coDif", "q50"); await pg.select_option("#coQuorum", "abs")
        print("1. números:", n, "comparações,", dif, "diferenças"); confere(dif == 0 and n >= 100, "números diferentes do simulador no ar")
        await pg.select_option("#coCenSel", ops[0][0])

        # 2. tipos de votação e dificuldade
        for qk in ["simples", "pec", "veto", "terco", "imp", "abs"]:
            await pg.select_option("#coQuorum", qk); e = await est(); print(f"   {qk}: {e['numC']} / {e['numS']} | {e['frase']} | {e['saldoC']} ; {e['saldoS']}")
            if fotos and qk in ("simples", "terco"): await pg.screenshot(path=f"{FOTOS}/vot_{qk}.png", clip={"x": 0, "y": 300, "width": 1440, "height": 760})
        a = await est(); await pg.select_option("#coDif", "q90"); d = await est(); confere(d["C"]["sim"] < a["C"]["sim"], "dificuldade maior reduz os votos")
        op = await pg.evaluate("document.querySelector('#coDif optgroup:nth-of-type(3) option').value"); await pg.select_option("#coDif", op)
        confere(len(await pg.inner_text("#coRefInfo")) > 60, "nota da votação de referência"); await pg.select_option("#coDif", "q50"); confere((await pg.inner_text("#coRefInfo")) == "", "nota some")
        print("2. votação e dificuldade ok")

        # 3. troca de partido, variação, salvar, recarregar
        a = await est(); await pg.locator("#coEsplanada select").first.select_option("PL"); m = await est()
        confere(abs(m["C"]["sim"] - a["C"]["sim"]) > 0.5 and m["sujo"] and "(variação)" in m["nome"], "troca de partido cria variação não salva")
        await pg.click("#coBtnSalvar"); confere(await pg.is_visible("#coFormSalvar"), "formulário de salvar"); await pg.fill("#coNomeNovo", "Teste Saúde no PL"); await pg.click("#coBtnSalvarOk")
        s1 = await est(); confere(s1["salvos"] == 1 and not s1["sujo"] and s1["nome"] == "Teste Saúde no PL", "cenário salvo"); confere("salvo" in (await aviso()), "aviso de salvo")
        confere(await pg.evaluate("document.querySelectorAll('#coCenSel optgroup').length") == 2, "grupo Seus cenários no seletor")
        await pg.reload(); await pg.wait_for_timeout(600); r2 = await est(); confere(r2["salvos"] == 1, "cenário salvo continua depois de recarregar")
        sid = await pg.evaluate("window.__coalizoes.S.salvos[0].id"); await pg.select_option("#coCenSel", sid); r3 = await est(); confere(abs(r3["C"]["sim"] - m["C"]["sim"]) < 1e-6, "cenário salvo reabre com os mesmos números")
        # alteração em cenário salvo e salvar direto
        await pg.locator("#coEsplanada select").nth(1).select_option("MDB"); confere((await est())["sujo"], "alteração marca não salvo"); await pg.click("#coBtnSalvar"); confere(not (await est())["sujo"], "salvar direto um cenário já salvo")
        print("3. salvar ok")

        # 4. mais ações: salvar como, novo em branco, exportar, importar (texto e arquivo), excluir
        await menu("coBtnDup"); confere(await pg.is_visible("#coFormSalvar"), "salvar como abre o formulário"); await pg.fill("#coNomeNovo", "Cópia de teste"); await pg.click("#coBtnSalvarOk"); confere((await est())["salvos"] == 2, "salvar como")
        async with pg.expect_download() as d: await menu("coBtnExp")
        baixado = await d.value; txt = open(await baixado.path(), encoding="utf-8").read(); confere(baixado.suggested_filename == "cenario_copia_de_teste.json" and '"panorama-coalizoes"' in txt and "Cópia de teste" in txt, "exportar baixa o arquivo do cenário (" + baixado.suggested_filename + ")")
        await menu("coBtnImpTxt"); await pg.fill("#coImpTxt", txt); await pg.click("#coBtnImpOk"); e = await est(); confere(e["salvos"] == 3 and e["nome"] == "Cópia de teste", "importar de texto colado")
        await menu("coBtnImpTxt"); await pg.fill("#coImpTxt", "isto não é um cenário"); await pg.click("#coBtnImpOk"); confere("não reconhecido" in (await aviso()) and (await est())["salvos"] == 3, "texto inválido é recusado")
        open("/tmp/cen_teste.json", "w", encoding="utf-8").write(txt.replace("Cópia de teste", "Vindo de arquivo")); await pg.set_input_files("#coArq", "/tmp/cen_teste.json"); await pg.wait_for_timeout(300)
        e = await est(); confere(e["salvos"] == 4 and e["nome"] == "Vindo de arquivo", "importar de arquivo")
        await menu("coBtnExcluir"); e = await est(); confere(e["salvos"] == 3 and e["nome"] == ops[0][1], "excluir cenário salvo")
        await menu("coBtnExcluir"); confere("Só os seus" in (await aviso()), "cenário pronto não pode ser excluído")
        await menu("coBtnNovo"); e = await est(); confere(e["C"]["nominal"] == 0 and e["nome"] == "Novo cenário", "novo cenário em branco")
        confere("Novo cenário (não salvo)" in await pg.evaluate("document.querySelector('#coCenSel').selectedOptions[0].textContent") and not await pg.is_visible("#coFormImp"), "seletor mostra o cenário novo e os formulários fecham")
        if fotos: await pg.screenshot(path=f"{FOTOS}/branco.png", clip={"x": 0, "y": 150, "width": 1440, "height": 900})
        print("4. mais ações ok")

        # 5. distribuir automaticamente
        await pg.click("#coBtnDist"); confere(await pg.is_visible("#coFormDist"), "formulário de distribuir")
        for pt in ("PT", "MDB", "PSD"): await pg.check(f'#coDistParts input[value="{pt}"]')
        if fotos: await pg.screenshot(path=f"{FOTOS}/form_dist.png", clip={"x": 0, "y": 1050, "width": 760, "height": 700}, full_page=True)
        await pg.click("#coBtnDistOk"); al = await pg.evaluate("(() => { const c = window.__coalizoes.S.cen; return c.pastas.filter(p => p.tipo === 'ministerio').map(p => c.aloc[p.id]); })()")
        confere(set(al) == {"PT", "MDB", "PSD"} and len(al) == 31, "distribuição pelos três partidos"); e1 = await est(); confere(e1["C"]["nominal"] > 0, "base depois de distribuir")
        await pg.click("#coBtnDist"); await pg.select_option("#coDistCrit", "fidelidade"); await pg.check('#coDistParts input[value="PT"]'); await pg.check('#coDistParts input[value="PP"]'); await pg.click("#coBtnDistOk")
        al2 = await pg.evaluate("(() => { const c = window.__coalizoes.S.cen; return c.pastas.filter(p => p.tipo === 'ministerio').map(p => c.aloc[p.id]); })()"); confere("PP" in al2, "distribuição pela fidelidade")
        print("5. distribuir ok")

        # 6. criar pasta, pesos
        await pg.click("#coBtnNovaPasta"); await pg.fill("#coNovaNome", "Segurança Pública"); await pg.fill("#coNovaPct", "3"); await pg.click("#coBtnNovaOk"); e = await est()
        confere(e["pastas"] == 40 and e["linhas"] == 40, f"pasta criada e lista aberta (pastas {e['pastas']}, linhas {e['linhas']})"); confere("Segurança Pública" in await pg.inner_text("#coEsplanada"), "pasta nova na lista")
        p0 = await pg.inner_text("#coEsplanada .co-pr__peso"); await pg.click("#coBtnPesos"); confere(await pg.is_visible("#coFormPesos"), "formulário de pesos"); await pg.select_option("#coPreset", "igual")
        p1 = await pg.inner_text("#coEsplanada .co-pr__peso"); confere(p0 != p1 and p1.strip().startswith("2,5"), f"critério 'uma pasta, um ponto' muda os pesos ({p0.strip()} → {p1.strip()})")
        await pg.select_option("#coPreset", "disc"); await pg.evaluate("(() => { const i = document.querySelector('#coSliders input[data-w=inv]'); i.value = 80; i.dispatchEvent(new Event('input', { bubbles: true })); })()")
        confere(await pg.input_value("#coPreset") == "livre", "mexer no peso passa o critério para livre"); await pg.select_option("#coPreset", "disc"); await pg.click("#coBtnPesos")
        print("6. criar pasta e pesos ok")

        # 7. editar pasta: titular parlamentar, dividir, fundir, remover
        await pg.select_option("#coCenSel", ops[0][0]); confere((await est())["linhas"] == 39, "a lista continua aberta depois de criar pasta")
        await pg.click("#coMais"); confere((await est())["linhas"] == 10, "recolher a lista"); await pg.click("#coMais"); confere((await est())["linhas"] == 39, "lista aberta com 39 pastas")
        a = await est(); await pg.locator("#coEsplanada .co-pr__ed").first.click(); confere(await pg.is_visible("#coFormEd"), "painel de edição da pasta")
        if fotos: await pg.screenshot(path=f"{FOTOS}/form_ed.png", clip={"x": 0, "y": 1100, "width": 760, "height": 760}, full_page=True)
        dep = await pg.evaluate("(() => { const o = [...document.querySelectorAll('#coEdParl option')].find(o => /\\(PT-/.test(o.textContent) && o.value[0] === 'C'); return [o.value, o.textContent]; })()")
        await pg.select_option("#coEdParl", dep[0]); await pg.click("#coEdOk"); t = await pg.inner_text("#coEsplanada .co-pr"); confere("titular:" in t, "titular parlamentar aparece na pasta")
        sup = await pg.evaluate("window.__coalizoes.ULT.C.seats.filter(s => s.sup).length"); confere(sup == 1, f"suplente assume a cadeira do titular ({sup})")
        await pg.locator("#coEsplanada .co-pr__ed").first.click(); await pg.fill("#coEdNome", "Vigilância Sanitária"); await pg.fill("#coEdPct", "20"); await pg.click("#coEdDividir"); e = await est(); confere(e["pastas"] == 40, "dividir cria pasta")
        await pg.locator("#coEsplanada .co-pr__ed").nth(1).click(); alvo = await pg.evaluate("document.querySelector('#coEdFundir option:nth-child(3)').value"); await pg.select_option("#coEdFundir", alvo); await pg.click("#coEdFundirOk"); e = await est(); confere(e["pastas"] == 39, "fundir junta duas pastas")
        await pg.locator("#coEsplanada .co-pr__ed").nth(5).click(); await pg.click("#coEdRemover"); e = await est(); confere(e["pastas"] == 38, "remover pasta")
        await pg.locator("#coEsplanada .co-pr__ed").nth(2).click(); await pg.click("#coEdFechar"); confere(not await pg.is_visible("#coFormEd"), "fechar edição")
        print("7. edição de pasta ok")

        # 8. modo completo, lista, colunas, parâmetros, indicadores
        await pg.select_option("#coCenSel", ops[0][0]); await pg.click("#coModo [data-modo=completo]"); e = await est(); confere(e["linhas"] == 39 + 39 + 14, f"modo completo com 92 linhas ({e['linhas']})")
        a = await est(); await pg.locator('#coEsplanada select[data-e2]').first.select_option("PL"); m = await est(); confere(m["C"]["nominal"] > a["C"]["nominal"], "cargo de segundo escalão põe o partido na coalizão")
        await pg.select_option("#coCenSel", ops[0][0]); await pg.click("#coModo [data-modo=min]"); await pg.click("#coMais"); confere((await est())["linhas"] == 10, "lista recolhida")
        await pg.click("#coBtnCols"); confere(await pg.evaluate("document.querySelector('#coPartidos table').classList.contains('is-full') && getComputedStyle(document.querySelector('#coPartidos th.co-x')).display !== 'none'"), "todas as colunas")
        if fotos: await pg.screenshot(path=f"{FOTOS}/cols.png", clip={"x": 500, "y": 1100, "width": 940, "height": 500}, full_page=True)
        await pg.click("#coBtnCols"); confere(len(await pg.inner_text("#coInd")) > 80 and await pg.evaluate("document.querySelectorAll('#coInd > div').length") == 6, "seis indicadores")
        a = await est(); await pg.click(".co-det summary"); await pg.evaluate("(() => { const i = document.querySelector('#coBetaC'); i.value = 1.2; i.dispatchEvent(new Event('input', { bubbles: true })); })()"); m = await est()
        confere(abs(m["C"]["sim"] - a["C"]["sim"]) > 0.3, "parâmetro do modelo muda o resultado"); await pg.evaluate("(() => { const i = document.querySelector('#coBetaC'); i.value = 0.628; i.dispatchEvent(new Event('input', { bubbles: true })); })()"); await pg.click(".co-det summary")
        print("8. modo completo, colunas, parâmetros ok")

        # 9. dica de cadeira, destaque, barra fixa
        c = pg.locator("#coHemiC circle[data-i]").nth(40); await c.scroll_into_view_if_needed(); await pg.wait_for_timeout(700); await c.hover(); await pg.wait_for_timeout(150)
        confere(await pg.is_visible(".co-tip") and "Chance de votar" in await pg.inner_text(".co-tip"), "dica de cadeira"); confere(await pg.evaluate("document.querySelector('#coHemiC svg').classList.contains('hl')"), "destaque do partido")
        await pg.mouse.move(5, 5); await pg.evaluate("window.scrollTo(0, 1500)"); await pg.wait_for_timeout(400); confere(await pg.evaluate("document.querySelector('#coFixa').classList.contains('on')"), "barra fixa aparece")
        if fotos: await pg.screenshot(path=f"{FOTOS}/fixa.png", clip={"x": 0, "y": 0, "width": 1440, "height": 300})
        await pg.evaluate("window.scrollTo(0, 0)"); await pg.wait_for_timeout(400); confere(not await pg.evaluate("document.querySelector('#coFixa').classList.contains('on')"), "barra fixa some no topo")
        print("9. dica e barra fixa ok")

        # 10. abas
        nsalvos = (await est())["salvos"]; await pg.click('.co-tab[data-aba=comparar]'); await pg.wait_for_timeout(500)
        lin = await pg.evaluate("document.querySelectorAll('#coCompTab tbody tr').length"); confere(lin == len(ops) + nsalvos, f"comparar: {lin} linhas para {len(ops) + nsalvos} cenários")
        confere(await pg.evaluate("!!document.querySelector('#coCompGraf canvas')") and "Maioria absoluta" in await pg.inner_text("#coCompRot"), "comparar: gráfico e rótulo da votação")
        confere(await pg.evaluate("location.hash") == "#comparar", "endereço da aba")
        if fotos: await pg.screenshot(path=f"{FOTOS}/comparar.png", full_page=True)
        await pg.click('.co-tab[data-aba=historico]'); await pg.wait_for_timeout(900)
        confere(await pg.evaluate("['coH1','coH2','coH3','coH4','coH5'].every(i => !!document.querySelector('#' + i + ' canvas'))"), "histórico: cinco gráficos")
        confere(await pg.evaluate("document.querySelectorAll('#coHCo tbody tr').length") >= 30 and await pg.evaluate("document.querySelectorAll('#coHEf tbody tr').length") >= 4 and await pg.evaluate("document.querySelectorAll('#coHL3 tbody tr').length") >= 10, "histórico: três tabelas")
        if fotos: await pg.screenshot(path=f"{FOTOS}/historico.png", full_page=True)
        await pg.click('#coCasaHist [data-casa=senado]'); await pg.wait_for_timeout(500); confere(await pg.evaluate("document.querySelector('#coCasaHist [data-casa=senado]').getAttribute('aria-pressed')") == "true", "histórico: troca para o Senado")
        if fotos: await pg.screenshot(path=f"{FOTOS}/historico_senado.png", clip={"x": 0, "y": 620, "width": 1440, "height": 1100}, full_page=True)
        await pg.click('.co-tab[data-aba=metodologia]'); await pg.wait_for_timeout(300)
        vazios = await pg.evaluate("[...document.querySelectorAll('#coPaneMet [id^=coM_]')].filter(e => !e.textContent.trim()).map(e => e.id)"); confere(not vazios, "metodologia: campos vazios " + ",".join(vazios))
        if fotos: await pg.screenshot(path=f"{FOTOS}/metodologia.png", full_page=True)
        await pg.goto(URL + "#historico"); await pg.wait_for_timeout(900); confere(await pg.evaluate("document.querySelector('#coPaneHist').classList.contains('is-on') && !!document.querySelector('#coH1 canvas')"), "abrir direto na aba pelo endereço")
        await pg.click('.co-tab[data-aba=simulador]'); await pg.wait_for_timeout(300); confere(await pg.is_visible("#coApoio"), "voltar ao simulador")
        print("10. abas ok")

        # 11. larguras de tela
        for w in (390, 768, 1024, 1920):
            await pg.set_viewport_size({"width": w, "height": 900}); await pg.wait_for_timeout(250)
            for aba in ("simulador", "comparar", "historico", "metodologia"):
                await pg.click(f'.co-tab[data-aba={aba}]'); await pg.wait_for_timeout(350 if aba != "historico" else 800)
                e = await pg.evaluate("document.documentElement.scrollWidth - window.innerWidth"); confere(e <= 0, f"estouro horizontal de {e} px em {w}, aba {aba}")
                if fotos and w in (390, 1024) and aba in ("simulador", "historico"): await pg.screenshot(path=f"{FOTOS}/{aba}_{w}.png", full_page=True)
        print("11. larguras ok")

        # 12. indicadores (Metodologia) e efeito do ministério (Histórico): conteúdo e atalhos entre abas
        await pg.set_viewport_size({"width": 1440, "height": 900}); await pg.click('.co-tab[data-aba=simulador]'); await pg.wait_for_timeout(300)
        await pg.click('#coIndTit + a[data-ir]'); await pg.wait_for_timeout(700)
        confere(await pg.evaluate("document.querySelector('#coPaneMet').classList.contains('is-on') && location.hash === '#metodologia'"), "atalho dos indicadores abre a Metodologia")
        confere(abs(await pg.evaluate("document.querySelector('#coMet8').getBoundingClientRect().top")) < 140, "atalho dos indicadores rola até o item 8")
        confere(await pg.evaluate("document.querySelectorAll('#coPaneMet .co-fic').length") == 3 and await pg.evaluate("document.querySelectorAll('#coPaneMet .co-fic dt').length") >= 22, "metodologia: três fichas de indicadores")
        confere(await pg.evaluate("document.querySelectorAll('#coM_mand tbody tr').length") >= 10 and await pg.evaluate("document.querySelectorAll('#coPaneMet .co-refs li').length") >= 10, "metodologia: tabela por mandato e referências")
        conta = await pg.evaluate("(() => { const n = s => parseFloat(document.getElementById(s).textContent.replace(',', '.')); return [n('coM_nep') * n('coM_fora') / 10, n('coM_icn'), n('coM_nep'), n('coM_ptp') + n('coM_fora')]; })()")
        confere(abs(conta[0] - conta[1]) < 1 and 5 < conta[2] < 20 and abs(conta[3] - 100) < 0.11, f"metodologia: conta da necessidade de coalizão {conta}")
        ind = await pg.evaluate("(() => { const d = [...document.querySelectorAll('#coInd > div')].find(x => /Necessidade/.test(x.textContent)); return d ? parseFloat(d.querySelector('dd').firstChild.textContent.replace(',', '.')) : null; })()")
        confere(ind is not None and abs(ind - conta[1]) < 0.6, f"necessidade de coalizão igual no quadro e na metodologia ({ind} e {conta[1]})")
        await pg.click('#coMet4 ~ p a[data-ir=coEfCard]'); await pg.wait_for_timeout(1200)
        confere(await pg.evaluate("document.querySelector('#coPaneHist').classList.contains('is-on') && location.hash === '#historico'"), "atalho do item 4 abre o Histórico")
        confere(abs(await pg.evaluate("document.querySelector('#coEfCard').getBoundingClientRect().top")) < 140, "atalho do item 4 rola até o quadro do ministério")
        ef = await pg.evaluate("""(() => { const e = window.__APL_COALIZOES__.hist.efeito[0], t = s => document.querySelector(s).textContent;
          return { lide: t('#coEfLide'), linhas: document.querySelectorAll('#coEfFig .efm__row').length, num: [...document.querySelectorAll('#coEfFig .efm__num b')].map(b => b.textContent), tab: document.querySelectorAll('#coHEf tbody tr').length, n: window.__APL_COALIZOES__.hist.efeito.length,
            minis: document.querySelectorAll('#coHEf tbody svg.efm__mini circle').length, dist: e.media_no_ministerio - e.media_fora, beta: e.beta_pp, fic: document.querySelectorAll('#coEfCard .co-fic dt').length, vazios: ['#coEfLide', '#coEfSub', '#coEfTabSub', '#coEfMet'].filter(s => !t(s).trim()) }; })()""")
        br = lambda v, d=0: f"{v:.{d}f}".replace(".", ",")
        confere(ef["linhas"] == 3 and ef["tab"] == ef["n"] and ef["minis"] == ef["n"] and ef["fic"] == 5 and not ef["vazios"], f"quadro do ministério: estrutura {ef}")
        confere(ef["num"][0] == br(ef["dist"]) + " pontos" and ef["num"][1].startswith("+" + br(ef["beta"], 1)) and ("+" + br(ef["beta"], 1)) in ef["lide"], f"quadro do ministério: números {ef['num']} {ef['lide']}")
        if fotos: await (await pg.query_selector("#coEfCard")).screenshot(path=f"{FOTOS}/efeito_ministerio.png")
        await pg.set_viewport_size({"width": 390, "height": 900}); await pg.wait_for_timeout(300)
        cab = await pg.evaluate("(() => { const r = document.querySelector('#coHEf table').getBoundingClientRect(), w = document.querySelector('#coHEf').getBoundingClientRect(); return [Math.round(r.width), Math.round(w.width), [...document.querySelectorAll('#coEfFig .efm__pt, #coEfFig .efm__mgr')].every(e => { const b = e.getBoundingClientRect(); return b.left >= 0 && b.right <= innerWidth; })]; })()")
        confere(cab[0] <= cab[1] + 1 and cab[2], f"quadro do ministério em 390 px: tabela {cab[0]} em {cab[1]}, rótulos dentro da tela {cab[2]}")
        if fotos: await (await pg.query_selector("#coEfCard")).screenshot(path=f"{FOTOS}/efeito_ministerio_390.png")
        await pg.set_viewport_size({"width": 1440, "height": 900}); await pg.click('.co-tab[data-aba=simulador]'); await pg.wait_for_timeout(300)
        print("12. indicadores e efeito do ministério ok")

        # 13. na página publicada no Claude, exportar passa pela confirmação de download; sem ela, o cenário sai como texto
        for modo in ("aceita", "recusa", "sem"):
            p2 = await (await b.new_context(viewport={"width": 1440, "height": 900})).new_page(); p2.on("pageerror", lambda e: erros.append(str(e)))
            await p2.route("**/echarts.min.js", lambda r: r.fulfill(path=os.path.join(RAIZ, "site", "vendor", "echarts.min.js"), content_type="application/javascript"))
            await p2.add_init_script("window.__modo = '" + modo + "'; window.claude = { use: async n => (n !== 'downloads' || window.__modo === 'sem') ? null : { save: async o => { if (window.__modo === 'recusa') { const e = new Error('x'); e.code = 'declined'; throw e; } window.__salvo = o.filename; return { status: 'saved' }; } } };")
            await p2.goto(URL); await p2.wait_for_timeout(500); await p2.evaluate("document.querySelector('#coMenu').open = true; document.querySelector('#coBtnExp').click()"); await p2.wait_for_timeout(300)
            salvo = await p2.evaluate("window.__salvo || null"); texto = await p2.is_visible("#coFormExp")
            confere({"aceita": salvo == "cenario_continuidade_de_lula_3.json" and not texto, "recusa": salvo is None and not texto, "sem": salvo is None and texto}[modo], f"exportar na página do Claude, caso {modo} (salvo={salvo}, texto={texto})")
            if modo == "sem": await p2.click("#coBtnCopiar"); await p2.wait_for_timeout(150); await p2.click("#coFormExp [data-fecha]"); confere(not await p2.is_visible("#coFormExp"), "fechar o texto exportado")
            await p2.close()
        print("13. exportar na página do Claude ok")
        await b.close()
    confere(not erros, "erros de console: " + " / ".join(erros[:4]))
    print("RESULTADO:", "tudo certo" if not falhas else f"{len(falhas)} falha(s)")
    return not falhas


if __name__ == "__main__":
    srv = None
    if SITE:                                   # monta uma cópia local do site: folha de estilo real, login vazio e os arquivos de saida/site
        raiz = "/tmp/sitetest"; assert os.path.exists(raiz + "/styles.css"), "falta /tmp/sitetest/styles.css (cópia da folha de estilo do site)"
        os.makedirs(raiz + "/data", exist_ok=True); open(raiz + "/auth.js", "w").write("/* stub local */\n")
        for f in ("coalizoes.html", "coalizoes.css", "coalizoes.js"): shutil.copy(os.path.join(RAIZ, "saida", "site", f), raiz)
        shutil.copy(os.path.join(RAIZ, "saida", "site", "data", "coalizoes_dados.js"), raiz + "/data")
        srv = subprocess.Popen([sys.executable, "-m", "http.server", "8765", "--directory", raiz], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    try: ok = asyncio.run(main())
    finally:
        if srv: srv.terminate()
    sys.exit(0 if ok else 1)
