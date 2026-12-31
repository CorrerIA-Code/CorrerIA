# EconomIA: Configurações › Opções › Lojas, o Encontrar lojas a cada e o Procurar os benefícios a cada, cada um com o Avisar no celular, o Quem
# recebe e o Testar no meu celular num quadro recuado. As pessoas da casa vêm de uma resposta de mentira (Ana, Beto). No mesmo cartão, a chave Item
# da lista baixou de preço, desligada de início, com o Quem recebe e o Testar no meu celular dela.
import asyncio
import json

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_more, did_notify, check, waits, listens_notices, page, summary, shot

PEOPLE_LIST = {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True}, {"id": "person.beto", "nome": "Beto", "celular": False, "eu": False}]}
PICKS = "(id) => [...document.querySelectorAll('#' + id + ' .pick')].map((x) => [x.textContent.trim(), x.getAttribute('aria-pressed')])"
# os vãos do cartão Lojas, de cima para baixo: o texto do alto e o Encontrar lojas a cada, o título e as escolhas, as escolhas
# e o quadro, a chave e o Quem recebe, o Quem recebe e as pessoas, o que vem antes do Testar e ele; o quadro e o Procurar os
# benefícios a cada; e o mesmo no quadro dos benefícios
GAPS = """(() => {
  const q = (s) => document.querySelector(s), r = (e) => e.getBoundingClientRect(), v = (a, b) => Math.round(r(q(b)).top - r(q(a)).bottom);
  const antesDoTestar = (k) => q(k + ' .row-form').previousElementSibling;
  const t = (k) => Math.round(r(q(k + ' .row-form')).top - r(antesDoTestar(k)).bottom);
  return [v('#opLojasSec .set-head .sec-meta', '#lbl-stores-every'), v('#lbl-stores-every', '#option-stores-every'), v('#option-stores-every', '#opLojas-notice-op .sub-box'),
    v('#opLojas-notice-op .set-row', '#opLojas-who .sub-lbl'), v('#opLojas-who .sub-lbl', '#opLojas-who .picks'), t('#opLojas-who'),
    v('#opLojas-notice-op .sub-box', '#lbl-ben-every'), v('#lbl-ben-every', '#option-ben-every'), v('#option-ben-every', '#opBen-notice-op .sub-box'),
    v('#opBen-notice-op .set-row', '#opBen-who .sub-lbl'), v('#opBen-who .sub-lbl', '#opBen-who .picks'), t('#opBen-who')];
})()"""


async def main():
    cfg = {"cep": CEP, "raio_km": 2, "categorias": ["mercados"], "lista": []}
    async with async_playwright() as p:
        with App(cfg, fetch=False) as app:
            for w in (320, 1280, 390):  # a 390 muda as opções: por último
                pc = w >= 1000
                b, pg = await page(p, w, 900 if pc else 844, tap=not pc)
                testes = []
                await pg.route("**/api/avisos/pessoas", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(PEOPLE_LIST)))

                async def testar(r):
                    testes.append(json.loads(r.request.post_data or "{}"))
                    await r.fulfill(status=200, content_type="application/json", body=json.dumps({"enviados": 1}))
                await pg.route("**/api/avisos/testar", testar)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1000)
                await open_more(pg, "opcoes", computer=pc)
                sec = pg.locator("#opLojasSec")
                await sec.scroll_into_view_if_needed()
                check((await pg.text_content("#h-oplojas")).strip() == "Lojas", f"{w}: o cartão Lojas em Opções")
                check(await pg.evaluate(PICKS, "option-stores-every") == [["Nunca", "true"], ["7 dias", "false"], ["15 dias", "false"], ["30 dias", "false"], ["Outro", "false"]], f"{w}: o Encontrar lojas a cada, de início Nunca")
                check(await pg.evaluate(PICKS, "option-ben-every") == [["Nunca", "true"], ["30 dias", "false"], ["60 dias", "false"], ["90 dias", "false"], ["Outro", "false"]], f"{w}: o Procurar os benefícios a cada")
                check(not await pg.locator("#opLojas-notice-op").is_visible() and not await pg.locator("#opBen-notice-op").is_visible(), f"{w}: com Nunca, sem o aviso")
                lbl = await pg.evaluate("(() => { const l = document.getElementById('lbl-stores-every'), s = getComputedStyle(l); return [l.textContent.trim(), s.fontSize, s.fontWeight, l.querySelectorAll('svg').length]; })()")
                check(lbl == ["Encontrar lojas a cada", "14px", "500", 1], f"{w}: o título do campo, com o ícone ({lbl})")
                # no computador, o cartão fica da altura do vizinho (cfg-pairs): solto, dá para medir o vão dele
                g = await pg.evaluate("""() => { document.getElementById('opLojasSec').style.alignSelf = 'start'; const c = document.getElementById('opBaixou-notice-op'), s = document.getElementById('opLojasSec').getBoundingClientRect(), r = c.getBoundingClientRect(), k = document.getElementById('opBaixou-notice'), e = getComputedStyle(document.getElementById('opLojasSec'));
                  return {txt: c.innerText.replace(/\\s+/g, ' ').trim(), ligada: k.checked, quem: document.getElementById('opBaixou-who').hidden, antes: Math.round(r.top - c.previousElementSibling.getBoundingClientRect().bottom),
                    pe: Math.round(s.bottom - r.bottom - parseFloat(e.paddingBottom) - parseFloat(e.borderBottomWidth)), chave: Math.round(k.getBoundingClientRect().right - r.right)}; }""")
                await pg.evaluate("() => { document.getElementById('opLojasSec').style.alignSelf = ''; }")
                check(g == {"txt": "Item da lista baixou de preço Avisa no celular depois da busca o que ficou abaixo da média.", "ligada": False, "quem": True, "antes": 18, "pe": 0, "chave": 0},
                      f"{w}: a chave Item da lista baixou de preço, desligada de início, nos vãos do cartão ({g})")
                # Com a etiqueta do preço, como as outras opções com o ícone do assunto (era a chave, de quem não tem ícone)
                ic = await pg.evaluate("() => [...document.querySelectorAll('#opBaixou-notice-op .set-t svg.t-ic')].map((s) => s.innerHTML)")
                check(len(ic) == 1 and 'd="M12.586 2.586' in ic[0] and "<rect" not in ic[0], f"{w}: o ícone do preço ({ic})")
                if w == 390:
                    await pg.click('#option-stores-every .pick[data-v="15"]')
                    await waits(pg, "() => !document.getElementById('opLojas-notice-op').hidden")
                    for _ in range(50):
                        if app.saved_config().get("lojas_cada") == 15:
                            break
                        await pg.wait_for_timeout(100)
                    check(app.saved_config().get("lojas_cada") == 15, f"o prazo guardado ({app.saved_config().get('lojas_cada')})")
                    rec = await pg.evaluate("(() => { const s = document.querySelector('#opLojas-notice-op .sub-box'), c = document.getElementById('option-stores-every'); return [Math.round(s.getBoundingClientRect().left - c.getBoundingClientRect().left), getComputedStyle(s).borderStyle]; })()")
                    check(rec[0] >= 20 and rec[1] == "solid", f"o aviso num quadro recuado ({rec})")
                    check(not await pg.locator("#opLojas-who").is_visible(), "com o Avisar no celular desligado, sem o Quem recebe")
                    await pg.click("#opLojas-notice")
                    await waits(pg, "() => document.querySelectorAll('#opLojas-who .pick').length === 2")
                    who = await pg.evaluate("[...document.querySelectorAll('#opLojas-who .pick')].map((x) => x.innerText.replace(/\\s+/g, ' ').trim())")
                    check(who == ["Ana", "Beto sem celular"], f"uma pessoa por botão; o Beto sem celular ({who})")
                    deleted = await pg.evaluate("[...document.querySelectorAll('.picks.who .pick small')].map((e) => getComputedStyle(e).opacity)")
                    check(deleted and set(deleted) == {"1"}, f"1.144.0: o «sem celular» na cor da letra de apoio, sem apagar mais ({deleted})")
                    check("Escolha quem recebe." not in await pg.inner_text("#opLojas-who"), "nenhuma escolhida: sem a frase óbvia")
                    pos = await pg.evaluate("[...document.querySelectorAll('#opLojas-who .pick')].map((x) => Math.round(x.getBoundingClientRect().top))")
                    check(pos[0] == pos[1], f"as pessoas duas por linha ({pos})")
                    await pg.click('#opLojas-who .pick[data-v="person.ana"]')
                    await waits(pg, "() => document.querySelector('#opLojas-who .pick[data-v=\"person.ana\"]').getAttribute('aria-pressed') === 'true'")
                    await pg.wait_for_timeout(500)
                    c = app.saved_config()
                    check((c.get("lojas_aviso"), c.get("lojas_para")) == (True, ["person.ana"]), f"o aviso e quem recebe guardados ({c.get('lojas_aviso')}, {c.get('lojas_para')})")
                    await pg.click('#opLojas-who .pick[data-v="person.beto"]')
                    await waits(pg, "() => /Sem celular para Beto/.test(document.getElementById('opLojas-who').innerText)")
                    check(True, "o Beto escolhido sem celular: o aviso diz")
                    bt = pg.locator('#opLojas-who [data-testar="lojas"]')
                    check((await bt.inner_text()).strip() == "Testar no meu celular" and await bt.locator("svg").count() == 1, "o Testar no meu celular com ícone")
                    # Também no computador
                    lg = await bt.evaluate("b => [b.getBoundingClientRect().width, b.parentElement.getBoundingClientRect().width]")
                    check(abs(lg[0] - lg[1]) < 2, f"{w}: o Testar na largura toda ({lg})")
                    await bt.click()
                    await waits(pg, "() => document.getElementById('toast').textContent === 'Aviso enviado para o seu celular.'")
                    check(testes == [{"tipo": "lojas"}], f"o teste das lojas ({testes})")
                    await shot(pg, f"avisos-{w}")
                    # os benefícios: o mesmo componente
                    await pg.click('#option-ben-every .pick[data-v="60"]')
                    await waits(pg, "() => !document.getElementById('opBen-notice-op').hidden")
                    await pg.click("#opBen-notice")
                    await waits(pg, "() => document.querySelectorAll('#opBen-who .pick').length === 2")
                    await pg.click('#opBen-who [data-testar="beneficios"]')
                    await pg.wait_for_timeout(600)
                    check(testes[-1] == {"tipo": "beneficios"}, f"o teste dos benefícios ({testes})")
                    # 18 px entre os campos e do texto do alto, o título a 7 px das escolhas, o quadro a 14 px delas e, no quadro, 18 px da chave ao
                    # Quem recebe e dele ao Testar; os dois campos iguais
                    gaps = await pg.evaluate(GAPS)
                    check(gaps == [18, 7, 14, 18, 7, 18, 18, 7, 14, 18, 7, 18], f"os vãos do cartão Lojas ({gaps})")
                    await pg.wait_for_timeout(400)
                    c = app.saved_config()
                    check((c.get("ben_cada"), c.get("ben_aviso"), c.get("lojas_para")) == (60, True, ["person.ana", "person.beto"]), f"os benefícios guardados ({c.get('ben_cada')}, {c.get('ben_aviso')})")
                    await pg.click('#option-stores-every .pick[data-v="0"]')
                    await waits(pg, "() => document.getElementById('opLojas-notice-op').hidden")
                    check(True, "o Nunca tira o aviso da tela")
                    # O Item da lista baixou de preço: a chave, o Quem recebe e o Testar dele
                    await pg.click("#opBaixou-notice")
                    await waits(pg, "() => document.querySelectorAll('#opBaixou-who .pick').length === 2")
                    await pg.click('#opBaixou-who .pick[data-v="person.ana"]')
                    await waits(pg, "() => document.querySelector('#opBaixou-who .pick[data-v=\"person.ana\"]').getAttribute('aria-pressed') === 'true'")
                    gaps = await pg.evaluate("""() => { const q = (s) => document.querySelector(s).getBoundingClientRect(), v = (a, b) => Math.round(q(b).top - q(a).bottom), k = '#opBaixou-who ';
                      return [v('#opBaixou-notice-op .set-row', k + '.sub-lbl'), v(k + '.sub-lbl', k + '.picks'), v(k + '.picks', k + '.row-form'), Math.round(q(k + '.picks').left - q('#option-ben-every').left), Math.round(q(k + '.picks').right - q('#option-ben-every').right)]; }""")
                    check(gaps == [18, 7, 18, 0, 0], f"os vãos do Quem recebe, na largura do cartão ({gaps})")
                    await listens_notices(pg)
                    await pg.click('#opBaixou-who [data-testar="baixou"]')
                    sentence = "Aviso enviado para o seu celular."
                    check(await did_notify(pg, sentence) == sentence and testes[-1] == {"tipo": "baixou"}, f"o teste do que baixou ({testes})")
                    await pg.wait_for_timeout(400)
                    c = app.saved_config()
                    check((c.get("baixou_aviso"), c.get("baixou_para")) == (True, ["person.ana"]), f"guardado ({c.get('baixou_aviso')}, {c.get('baixou_para')})")
                    await shot(pg, f"avisos-baixou-{w}")
                    await pg.reload()
                    await waits(pg, "() => document.getElementById('opBaixou-notice').checked && !document.getElementById('opBaixou-who').hidden")
                    check(True, "aberto de novo, continua ligado")
                check(not await pg.evaluate("document.documentElement.scrollWidth > innerWidth"), f"{w}: nada passa da largura")
                check(not pg.errors, f"{w}: sem erros na página {pg.errors}")
                await b.close()



async def people_came_later():
    """A leitura das pessoas falhou uma vez: abrir as Opções de novo traz quem recebe."""
    cfg = {"cep": CEP, "raio_km": 2, "categorias": ["mercados"], "lista": [], "lojas_cada": 15, "lojas_aviso": True}
    asked, back = [], []
    async with async_playwright() as p:
        with App(cfg, fetch=False) as app:
            b, pg = await page(p)

            async def people(r):
                asked.append(1)
                await (r.abort() if not back else r.fulfill(status=200, content_type="application/json", body=json.dumps(PEOPLE_LIST)))
            await pg.route("**/api/avisos/pessoas", people)
            await pg.goto(app.url)
            await pg.wait_for_timeout(800)
            await open_more(pg, "opcoes")
            await waits(pg, "() => /Não consegui ver as pessoas da casa/.test(document.getElementById('opLojas-who').innerText)")
            await pg.wait_for_timeout(500)
            check(len(asked) <= 2, f"pede ao abrir, e não sem parar ({len(asked)})")
            back.append(1)
            await pg.click('.tabbar [data-view="lista"]')
            await open_more(pg, "opcoes")
            await pg.wait_for_timeout(800)
            who = await pg.inner_text("#opLojas-who")
            check(await pg.locator("#opLojas-who .pick").count() == 2, f"abrir de novo traz as pessoas ({who})")
            await b.close()


asyncio.run(main())
asyncio.run(people_came_later())
summary()
