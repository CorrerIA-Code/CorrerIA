# EconomIA 1.1.0 (Mais é um menu): Mais › Sobre, a última linha do menu de Mais. CorrerIA Code (desenvolvimento de softwares) e por que o nome, os
# oito apps da família, cada um com a sua linha e o GitHub (este marcado com a versão), e Meu GitHub. A mesma página do CronologIA, nas cores e
# fontes daqui. O Voltar do celular, o ‹ Mais e arrastar para a direita voltam para o menu; de 320 px ao computador, claro e escuro, nada passando da
# borda. As Novidades da versão, com o que o CHANGELOG.md diz da que está rodando e, em Versões anteriores, as cinco de antes.
import asyncio
import os
import re
import sys
from pathlib import Path

from playwright.async_api import async_playwright

from base_e2e import APP, CEP, SHOTS, App, check, waits, page, summary

sys.path.insert(0, APP)
from shared import release_notes  # noqa: E402

GH = "https://github.com/CorrerIA-Code"


def page_of(app):
    """A página de cada módulo, no repositório que tem todos."""
    return f"{GH}/CorrerIA" + ("" if app == "correria" else f"/tree/main/apps/{app}")

APPS = [("CronologIA", "cronologia", "Agenda, remédios, rotinas e recompensas."),
        ("ResolvIA", "resolvia", "Listas de tarefas com prazos, pontos e repetição."),
        ("GerencIA", "gerencia", "Caixa, contas, cartões, investimentos, metas e benefícios."),
        ("InventarIA", "inventaria", "Itens, garantias, notas, manuais, consumíveis e bens."),
        ("EconomIA", "economia", "Lista de compras com o melhor preço perto de você."),
        ("MemorIA", "memoria", "Cadernos de anotação que abrem na hora certa."),
        ("OdisseIA", "odisseia", "Filmes, séries, jogos e livros, e onde assistir."),
        ("CorrerIA", "correria", "Pergunte e peça a qualquer módulo, aqui ou no WhatsApp.")]
REASON_WHY = ("Porque eu sou um programador sem tempo: vivo na correria. Então eu uso a IA para rodar tudo isso aqui. "
           "Ela escreve, testa e publica; eu dou as ideias e reclamo dos botões tortos.")
INFO = '<circle cx="12" cy="12" r="10"></circle><path d="M12 16v-4"></path><path d="M12 8h.01"></path>'  # o ícone de informação (Lucide)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
read = lambda *c: Path(os.path.join(ROOT, *c)).read_text(encoding="utf-8")  # noqa: E731
VERSION = re.search(r'^version:\s*"?([\d.]+)', read("config.yaml"), re.M).group(1)

# as Novidades: as versões à vista (com quantos itens e o que está em negrito) e onde o cartão está
NEW_LIST = """() => { const n = document.getElementById('novidades'), vis = (e) => e.getClientRects().length > 0; if (!n) return null;
  return {antes: n.previousElementSibling.className, tit: n.querySelector('h2').textContent.trim(), ic: !!n.querySelector('.h-ic svg'), abre: document.getElementById('news-before-list').getAttribute('aria-expanded'),
    versoes: [...n.querySelectorAll('.news-v')].filter(vis).map((h) => [h.textContent, h.nextElementSibling.children.length]), asteriscos: n.textContent.includes('**'), negritos: n.querySelectorAll('.news-l li b').length > 0,
    letra: [...new Set([...n.querySelectorAll('.news-l li')].filter(vis).map((e) => getComputedStyle(e).fontSize))], cabe: n.scrollWidth <= n.clientWidth + 1}; }"""

# o que está à vista: título, ‹ Mais, abas, painéis, linha do alto, aviso de exemplo, rodapé, Sobre e o menu de Mais
SCREEN = """() => { const vis = (el) => !!el && el.getClientRects().length > 0;
  return {titulo: document.getElementById('screenTitle').textContent, volta: vis(document.getElementById('more-back')),
    abas: vis(document.getElementById('more-tabs')), sobre: vis(document.getElementById('mp-sobre')),
    paineis: [...document.querySelectorAll('#v-mais > .more-panel')].filter(vis).map((p) => p.id),
    linha: vis(document.querySelector('.header .sync')), banner: vis(document.getElementById('banner')), pe: vis(document.getElementById('more-footer')),
    menu: vis(document.getElementById('more-menu')), hist: (history.state && history.state.tela) || '',
    guardado: (JSON.parse(localStorage.getItem('ofertas-bairro:ui') || '{}').maisTela) || ''}; }"""
# aberto em Sobre, a página diz pelo console a entrada do histórico: o evaluate e o wait_for_function do Playwright contam como um
# toque para o navegador (o userGesture) e, antes de o servidor responder, faziam a entrada entrar
DID_OPEN = """(() => { let foi = false; const diz = () => { const t = document.getElementById('screenTitle');
    if (!foi && t && t.textContent === 'Sobre'){ foi = true; console.log('abriu em Sobre: ' + ((history.state && history.state.tela) || 'sem entrada')); } };
  new MutationObserver(diz).observe(document, {childList: true, subtree: true, characterData: true}); })()"""
DRAGS = """(dx) => { const el = document.querySelector('#por-que .sb-txt'), r = el.getBoundingClientRect();
  const x = innerWidth / 2 - dx / 2, y = r.top + r.height / 2, t0 = new Touch({identifier: 1, target: el, clientX: x, clientY: y});
  el.dispatchEvent(new TouchEvent('touchstart', {touches: [t0], changedTouches: [t0], bubbles: true}));
  const t1 = new Touch({identifier: 1, target: el, clientX: x + dx, clientY: y + 4});
  el.dispatchEvent(new TouchEvent('touchend', {touches: [], changedTouches: [t1], bubbles: true})); }"""


async def screen(pg):
    return await pg.evaluate(SCREEN)


async def go_to_more(pg, computer):
    await pg.click('#sidebar [data-lado="mais"]' if computer else '.tabbar [data-view="mais"]')
    await pg.wait_for_timeout(200)


async def open_about(pg):
    await pg.click("#about-btn")
    await waits(pg, "() => history.state && history.state.tela === 'sobre' && !document.getElementById('mp-sobre').hidden")


async def in_more(pg, txt):
    """Voltou para o menu de Mais, com o rodapé; sem o ‹ Mais, as abas, os painéis e a entrada de Sobre."""
    await waits(pg, "() => !(history.state && history.state.tela) && !document.getElementById('more-menu').hidden")
    t = await screen(pg)
    check(t["titulo"] == "Mais" and t["menu"] and not t["abas"] and not t["volta"] and not t["sobre"] and t["paineis"] == []
          and t["pe"] and not t["linha"] and t["guardado"] == "", f"{txt}: volta para o menu de Mais ({t})")


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Leite integral"}]}
    with App(cfg, fetch=False) as app:
        async with async_playwright() as p:
            for dark_tone, w in ((True, 390), (False, 320), (True, 1280)):
                pc = w >= 1000
                b, pg = await page(p, width=w, height=900 if pc else 844, dark_tone=dark_tone, tap=not pc)
                tag = f"{'escuro' if dark_tone else 'claro'} {w}px"
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                await go_to_more(pg, pc)
                if not dark_tone:
                    await pg.click('#more-menu [data-mais="config"]')
                    await pg.click("#tab-aparencia")
                    await pg.click('#theme [data-v="claro"]')
                    check(await pg.get_attribute("html", "data-theme") == "light", f"{tag}: tema claro")
                    await pg.click("#more-back")
                    await in_more(pg, f"{tag}: depois do tema")
                # ----- Sobre, a última linha do menu de Mais -----
                last = await pg.evaluate("""() => [...document.querySelectorAll('#v-mais > *')].filter((x) => x.getClientRects().length).map((x) => x.id)""")
                check(last == ["more-menu", "more-footer"], f"{tag}: em Mais, só o menu e o rodapé ({last})")
                rows = [" ".join(x.split()) for x in await pg.locator("#more-menu .menu-row").all_inner_texts()]
                check(len(rows) == 7 and rows[-1] == "Sobre CorrerIA Code, os módulos e o GitHub.", f"{tag}: Sobre, CorrerIA Code, os módulos e o GitHub., a última linha ({rows})")
                check(await pg.evaluate("document.querySelector('#more-menu li:last-child .menu-row').id") == "about-btn", f"{tag}: o Sobre é a última linha")
                check(await pg.evaluate("document.querySelector('#about-btn .h-ic svg').innerHTML") == INFO, f"{tag}: com o ícone de informação")
                # o Mais é um cartão: a linha vai de uma borda à outra de dentro do cartão (sem o respiro dele)
                rb, lb = await pg.evaluate("""() => [document.getElementById('about-btn'), document.querySelector('#more-menu .menu-list')]
                    .map((x, i) => { const b = x.getBoundingClientRect(), s = getComputedStyle(x), d = (p) => i ? parseFloat(s['padding' + p]) + parseFloat(s['border' + p + 'Width']) : 0;
                      return {x: b.left + d('Left'), w: b.width - d('Left') - d('Right'), y: b.top, fim: b.bottom - d('Bottom')}; })""")
                check(abs(rb["w"] - lb["w"]) <= 1 and abs(rb["x"] - lb["x"]) <= 1 and abs(rb["fim"] - lb["fim"]) <= 1, f"{tag}: a linha na largura do menu, embaixo de todas ({rb}, {lb})")
                check(await pg.locator("#more-back").is_hidden(), f"{tag}: em Mais, sem o ‹ Mais")
                await pg.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await pg.screenshot(path=f"{SHOTS}/ecsobre-mais-{'escuro' if dark_tone else 'claro'}-{w}.png")
                # ----- Sobre -----
                await open_about(pg)
                t = await screen(pg)
                check(t["titulo"] == "Sobre" and t["volta"] and t["sobre"] and not t["abas"] and t["paineis"] == ["mp-sobre"] and not t["menu"]
                      and t["guardado"] == "sobre", f"{tag}: a tela Sobre, com o ‹ Mais no alto e sem o menu ({t})")
                check(not t["linha"] and not t["banner"] and not t["pe"], f"{tag}: sem a linha do alto, o aviso de exemplo e o rodapé (a versão está em Este app)")
                check(" ".join((await pg.locator("#more-back").inner_text()).split()) == "Mais", f"{tag}: ‹ Mais")
                check(await pg.evaluate("window.scrollY") == 0, f"{tag}: abre no alto")
                check(await pg.evaluate("document.querySelector('.sb-name').innerHTML") == "Correr<span>IA</span> Code", f"{tag}: CorrerIA Code")
                colors = await pg.evaluate("[getComputedStyle(document.querySelector('.sb-name span')).color, getComputedStyle(document.querySelector('#hello .brand > span')).color]")
                check(colors[0] == colors[1], f"{tag}: o IA na cor do IA de EconomIA no alto ({colors})")
                what = await pg.evaluate("(x => [x.textContent, getComputedStyle(x).textTransform, x.getBoundingClientRect().height, parseFloat(getComputedStyle(x).fontSize)])(document.querySelector('.sb-what'))")
                check(what[:2] == ["desenvolvimento de softwares", "uppercase"], f"{tag}: desenvolvimento de softwares, em maiúsculas ({what[:2]})")
                check(what[2] < what[3] * 2, f"{tag}: numa linha só ({what[2]:.0f} px, fonte {what[3]:.0f} px)")
                motto = await pg.evaluate("(x => [x.textContent, getComputedStyle(x).fontStyle])(document.querySelector('.sb-motto'))")
                check(motto == ["Feito na correria, rodado pela IA.", "italic"], f"{tag}: o lema em itálico ({motto})")
                check(await pg.locator(".about-top .sb-bolt svg").count() == 1, f"{tag}: o raio")
                check((await pg.locator("#por-que h2").inner_text()).strip() == "Por que CorrerIA?" and await pg.text_content("#por-que .sb-txt") == REASON_WHY,
                      f"{tag}: Por que CorrerIA?")
                check((await pg.locator("#os-apps h2").inner_text()).strip() == "Os módulos", f"{tag}: Os apps")
                # ----- as Novidades da versão, embaixo do cartão CorrerIA Code -----
                await waits(pg, "() => !!document.getElementById('novidades')")
                nv, n = release_notes.read(), await pg.evaluate(NEW_LIST)
                check(n["antes"] == "about-top" and n["tit"] == "Novidades da versão" and n["ic"], f"{tag}: as Novidades embaixo do cartão CorrerIA Code ({n})")
                check(nv[0]["versao"] == VERSION and n["versoes"] == [[f"Versão {VERSION}", len(nv[0]["itens"])]], f"{tag}: a versão que está rodando, um item por linha ({n['versoes']})")
                check(n["negritos"] and not n["asteriscos"] and len(n["letra"]) == 1 and n["cabe"], f"{tag}: os nomes em negrito, sem os asteriscos ({n})")
                check(n["abre"] == "false" and " ".join((await pg.locator("#news-before-list").inner_text()).split()) == "Versões anteriores", f"{tag}: as Versões anteriores, fechadas")
                await pg.click("#news-before-list")
                n = await pg.evaluate(NEW_LIST)
                check(n["abre"] == "true" and n["versoes"] == [[f"Versão {v['versao']}", len(v["itens"])] for v in nv] and len(nv) == 6, f"{tag}: abertas, as cinco de antes ({n['versoes']})")
                await pg.screenshot(path=f"{SHOTS}/ecsobre-novidades-{w}.png", full_page=True)
                await pg.click("#news-before-list")
                # Os cartões do Sobre dobram pelo título, com a seta e o Fechar tudo no alto
                check((await pg.locator("#mp-sobre .fold-all-button").inner_text()).strip() == "Fechar tudo", f"{tag}: o Fechar tudo")
                await pg.locator("#os-apps .sec-head").click()
                check(await pg.locator("#mp-sobre .panel.fold").count() == 3 and not await pg.locator("#os-apps .sb-app").first.is_visible(), f"{tag}: um toque no título fecha o cartão")
                await pg.locator("#os-apps .sec-head").click()
                check(await pg.locator("#os-apps .sb-app").first.is_visible(), f"{tag}: e outro abre")
                await pg.locator("#mp-sobre .fold-all-button").click()
                n = await pg.evaluate("[...document.querySelectorAll('#mp-sobre .panel > .sec-head ~ *')].filter((e) => e.getClientRects().length).length")
                check(n == 0 and (await pg.locator("#mp-sobre .fold-all-button").inner_text()).strip() == "Abrir tudo", f"{tag}: o Fechar tudo fecha os três ({n})")
                await pg.locator("#mp-sobre .fold-all-button").click()
                check(await pg.locator("#novidades .news-v").first.is_visible() and await pg.locator("#os-apps .sb-app").first.is_visible(), f"{tag}: o Abrir tudo abre")
                rows = await pg.evaluate("[...document.querySelectorAll('#os-apps .sb-app')].map(a => [a.querySelector('.sb-wm').textContent, a.getAttribute('href'), a.querySelector('.mb > span').textContent])")
                check([tuple(x) for x in rows] == [(n, page_of(r), t) for n, r, t in APPS], f"{tag}: os oito apps, na ordem, cada um com a sua linha e o GitHub ({rows})")
                wms = await pg.evaluate("[...document.querySelectorAll('#os-apps .sb-wm')].map(w => w.innerHTML.replace(/<!--.*?-->/g, ''))")
                check(wms == [f"{n[:-2]}<span>IA</span>" for n, _, _ in APPS], f"{tag}: o IA de cada nome na cor de destaque, sem espaço no meio")
                check(await pg.locator("#os-apps .sb-app .h-ic svg").count() == 8, f"{tag}: cada app com o seu ícone")
                here = pg.locator("#os-apps .sb-app.here")
                check(await here.count() == 1 and await here.get_attribute("href") == page_of("economia")
                      and [x.strip() for x in await pg.locator("#os-apps .sb-here").all_inner_texts()] == [f"Este módulo · v{VERSION}"],
                      f"{tag}: o EconomIA marcado, Este app · v{VERSION}")
                links = await pg.evaluate("[...document.querySelectorAll('#mp-sobre a')].map(a => [a.getAttribute('href'), a.target, a.rel])")
                report = links.pop(8)
                check(report[0].startswith(f"{GH}/CorrerIA/issues/new?template=bug_report.yml&module=") and "=EconomIA&version=" in report[0] and report[1:] == ["_blank", "noopener"], f"{tag}: Relatar problema abre o formulário preenchido ({report})")
                check(links == [[page_of(r), "_blank", "noopener"] for _, r, _ in APPS] + [[GH, "_blank", "noopener"]], f"{tag}: os 8 links abrem fora ({links})")
                gh = pg.locator("#mp-sobre a.sb-github")
                check((await gh.inner_text()).strip() == "Meu GitHub" and "btn" in await gh.get_attribute("class"), f"{tag}: Meu GitHub")
                gb, pb = await gh.bounding_box(), await pg.locator("#os-apps").bounding_box()
                check(abs(gb["width"] - pb["width"]) <= 1, f"{tag}: Meu GitHub na largura dos quadros ({gb['width']:.0f} / {pb['width']:.0f})")
                outside = await pg.evaluate("""() => { const pg = document.getElementById('mp-sobre').getBoundingClientRect();
                  return [document.documentElement.scrollWidth - innerWidth, [...document.querySelectorAll('#mp-sobre *')].filter((x) => { const b = x.getBoundingClientRect();
                    return b.width && (b.left < pg.left - 1 || b.right > pg.right + 1); }).length]; }""")
                check(outside == [0, 0], f"{tag}: nada passando da borda ({outside})")
                name = f"{SHOTS}/ecsobre-{'escuro' if dark_tone else 'claro'}-{w}"
                await pg.screenshot(path=name + ".png")
                await pg.screenshot(path=name + "-inteira.png", full_page=True)
                # ----- voltar -----
                await pg.go_back()
                await in_more(pg, f"{tag}: o Voltar")
                await open_about(pg)
                await pg.click("#more-back")
                await in_more(pg, f"{tag}: o ‹ Mais")
                if not pc:
                    await open_about(pg)
                    await pg.evaluate(DRAGS, -120)
                    await pg.wait_for_timeout(300)
                    check((await screen(pg))["sobre"], f"{tag}: arrastar para a esquerda fica em Sobre")
                    await pg.evaluate(DRAGS, 120)
                    await in_more(pg, f"{tag}: arrastar para a direita")
                # saindo por outra tela, a entrada de Sobre é desfeita e Mais volta no menu
                await open_about(pg)
                await pg.click('#sidebar [data-lado="ofertas"]' if pc else '.tabbar [data-view="ofertas"]')
                await waits(pg, "() => !(history.state && history.state.tela) && !document.getElementById('v-ofertas').hidden")
                # sem a linha de status embaixo do título: só o ‹ Mais some
                check(await pg.locator("#more-back").is_hidden(), f"{tag}: Ofertas, sem o ‹ Mais")
                await go_to_more(pg, pc)
                await in_more(pg, f"{tag}: Mais de novo, depois de Ofertas")
                if w == 390:
                    # um app abre o GitHub dele em outra aba; o EconomIA fica em Sobre
                    await open_about(pg)
                    await pg.context.route("https://github.com/**", lambda r: r.fulfill(body="<title>GitHub</title>ok", content_type="text/html"))
                    async with pg.context.expect_page() as new_one:
                        await pg.locator("#os-apps .sb-app").nth(1).click()
                    new_one = await new_one.value
                    await new_one.wait_for_load_state()
                    check(new_one.url == page_of("resolvia"), f"{tag}: um toque abre o GitHub do app noutra aba ({new_one.url})")
                    await new_one.close()
                    check((await screen(pg))["sobre"], f"{tag}: e o app fica em Sobre")
                    # recarregar (ou abrir o app de novo) volta em Sobre, e o Voltar ainda leva para Mais
                    await pg.reload()
                    await waits(pg, "() => document.getElementById('screenTitle').textContent === 'Sobre'")
                    check((await screen(pg))["hist"] == "sobre", f"{tag}: recarregado, abre em Sobre")
                    another = await pg.context.new_page()
                    await another.add_init_script(DID_OPEN)
                    async with another.expect_console_message(lambda m: m.text.startswith("abriu em Sobre: ")) as note:
                        await another.goto(app.url)
                    # Aberto sem um toque, a entrada da tela vai no primeiro toque (o Chrome pula a posta sem toque)
                    note = (await note.value).text
                    check(note == "abriu em Sobre: sem entrada", f"{tag}: aberto de novo, a entrada espera o toque ({note})")
                    await another.click("#screenTitle")
                    await waits(another, "() => history.state && history.state.tela === 'sobre'")
                    await another.go_back()
                    await in_more(another, f"{tag}: aberto de novo em Sobre, o Voltar")
                    await another.close()
                    # sem resposta, a tela fica sem o cartão, e a próxima abertura pede de novo
                    await pg.route("**/api/novidades", lambda r: r.abort())
                    await pg.reload()
                    await waits(pg, "() => document.getElementById('screenTitle').textContent === 'Mais'")  # onde a outra página parou
                    await open_about(pg)
                    await pg.wait_for_timeout(500)
                    check(await pg.locator("#novidades").count() == 0 and await pg.locator("#os-apps .sb-app").count() == 8, f"{tag}: sem resposta, o Sobre sem as Novidades")
                    await pg.unroute("**/api/novidades")
                    await pg.click('.tabbar [data-view="ofertas"]')
                    await pg.wait_for_timeout(300)
                    await go_to_more(pg, pc)
                    await open_about(pg)
                    await waits(pg, "() => !!document.getElementById('novidades')")
                    check(True, f"{tag}: aberto de novo, elas chegam")
                if pc:
                    side = (await pg.locator("#sidebar .side-foot").inner_text()).strip()
                    check(side.startswith(f"EconomIA {VERSION}"), f"{tag}: a mesma versão na barra lateral ({side})")
                check('server_version = "EconomIA/" + settings.VERSION' in read("app", "server.py") and 'var VERSION = "__VERSAO__";' in read("page", "painel.html"),
                      f"{tag}: a versão só no config.yaml (o servidor lê; a página recebe no build_page.py)")
                check(not pg.errors, f"{tag}: sem erros na página {pg.errors}")
                await b.close()


asyncio.run(main())
summary()
