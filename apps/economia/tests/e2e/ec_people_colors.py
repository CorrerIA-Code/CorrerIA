# EconomIA: no Quem recebe (Configurações › Opções › Lojas), a pessoa com a cor da CronologIA (a `cor` que o servidor põe, achada pelo nome) tem o
# pontinho na cor no lugar do ícone e, marcada, o fundo com 18% da cor e a borda na cor; a sem cor fica como antes. A régua contra a pessoa sem cor
# (o mesmo papel); a cor do app não muda; 390 e 1280 px, escuro e claro. As pessoas vêm de uma resposta de mentira (Ana, Beto).
import asyncio
import json

from playwright.async_api import async_playwright

from base_e2e import CEP, App, open_more, check, waits, page, summary, shot

PEOPLE_LIST = {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True, "cor": "rosa"},
                       {"id": "person.beto", "nome": "Beto", "celular": True, "eu": False}]}
PINK = "rgb(255, 119, 169)"
ANA, BETO = '#opLojas-who .pick[data-v="person.ana"]', '#opLojas-who .pick[data-v="person.beto"]'
# o botão é o mesmo antes e depois do toque: a cor muda com a transição do CSS, e a medida espera ela acabar
BUTTON = """async (sel) => { const e = document.querySelector(sel); await Promise.all(e.getAnimations().map((x) => x.finished.catch(() => {}))); const d = e.querySelector('.pdot'), s = getComputedStyle(e);
  return { ponto: d ? getComputedStyle(d).backgroundColor : '', icone: !!e.querySelector('svg'), fundo: s.backgroundColor, borda: s.borderTopColor }; }"""
INK = """([cor, perto]) => { const t = document.createElement('span'); t.style.cssText = `display:block;border-top:1px solid ${cor};background:color-mix(in srgb, ${cor} 18%, transparent)`;
  document.querySelector(perto).append(t); const s = getComputedStyle(t), o = [s.borderTopColor, s.backgroundColor]; t.remove(); return o; }"""
RULER = """([novo, ref]) => {
  const P = ['font-size', 'font-weight', 'line-height', 'font-family', 'text-transform', 'letter-spacing', 'padding-top',
    'padding-bottom', 'border-top-width', 'border-top-left-radius', 'column-gap', 'flex-direction'];
  const med = (e) => { const c = getComputedStyle(e), o = {}; for (const p of P) o[p] = c.getPropertyValue(p);
    o.altura = Math.round(e.getBoundingClientRect().height); return o; };
  const a = document.querySelector(novo), b = document.querySelector(ref), A = med(a), B = med(b);
  return Object.keys(A).filter(k => A[k] !== B[k]).map(k => `${k}: ${A[k]} ≠ ${B[k]} (referência)`);
}"""
APP_COLOR = "() => getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()"


async def main():
    cfg = {"cep": CEP, "raio_km": 2, "categorias": ["mercados"], "lista": []}
    async with async_playwright() as p:
        with App(cfg, fetch=False) as app:
            for w, dark_tone in ((390, True), (390, False), (1280, True)):
                pc = w >= 1000
                where = f"{w} {'escuro' if dark_tone else 'claro'}"
                b, pg = await page(p, w, 900 if pc else 844, dark_tone=dark_tone, tap=not pc)
                await pg.route("**/api/avisos/pessoas", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(PEOPLE_LIST)))
                await pg.goto(app.url)
                await pg.wait_for_timeout(1000)
                await open_more(pg, "opcoes", computer=pc)
                await pg.locator("#opLojasSec").scroll_into_view_if_needed()
                if await pg.locator("#opLojas-notice-op").is_hidden():
                    await pg.click('#option-stores-every .pick[data-v="15"]')
                    await waits(pg, "() => !document.getElementById('opLojas-notice-op').hidden")
                if not await pg.locator("#opLojas-notice").is_checked():
                    await pg.click("#opLojas-notice")
                await waits(pg, "() => document.querySelectorAll('#opLojas-who .pick').length === 2")
                color0 = await pg.evaluate(APP_COLOR)
                if await pg.get_attribute(ANA, "aria-pressed") == "true":  # o ligar começa com quem está usando: a Ana
                    await pg.click(ANA)
                    await waits(pg, f"() => document.querySelector('{ANA}').getAttribute('aria-pressed') === 'false'")
                if await pg.get_attribute(BETO, "aria-pressed") == "true":  # o Beto, da largura de antes
                    await pg.click(BETO)
                    await waits(pg, f"() => document.querySelector('{BETO}').getAttribute('aria-pressed') === 'false'")
                a, bt = await pg.evaluate(BUTTON, ANA), await pg.evaluate(BUTTON, BETO)
                check([a["ponto"], a["icone"], bt["ponto"], bt["icone"]] == [PINK, False, "", True], f"{where}: a Ana com o pontinho rosa, o Beto com o ícone ({a}, {bt})")
                r = await pg.evaluate(RULER, [ANA, BETO])
                check(r == [], f"{where}: a régua, a Ana igual ao Beto ({r})")
                await pg.click(ANA)
                await waits(pg, f"() => document.querySelector('{ANA}').getAttribute('aria-pressed') === 'true'")
                a, ink = await pg.evaluate(BUTTON, ANA), await pg.evaluate(INK, [PINK, "#opLojas-who"])
                check([a["borda"], a["fundo"]] == ink, f"{where}: a Ana marcada no fundo e na borda rosa ({a}, {ink})")
                await pg.click(BETO)
                await waits(pg, f"() => document.querySelector('{BETO}').getAttribute('aria-pressed') === 'true'")
                bt = await pg.evaluate(BUTTON, BETO)
                app_background = await pg.evaluate("(p) => { const t = document.createElement('span'); t.style.cssText = 'display:block;background:var(--accent)'; document.querySelector(p).append(t); const c = getComputedStyle(t).backgroundColor; t.remove(); return c; }", "#opLojas-who")
                check(bt["fundo"] == app_background, f"{where}: o Beto, sem cor, marcado na cor do app como antes ({bt['fundo']}, {app_background})")
                r = await pg.evaluate(RULER, [ANA, BETO])
                check(r == [], f"{where}: a régua, as duas marcadas ({r})")
                check(await pg.evaluate(APP_COLOR) == color0, f"{where}: a cor do app não muda")
                await pg.locator("#opLojas-who").scroll_into_view_if_needed()
                await shot(pg, f"pessoas-cor-{'escuro' if dark_tone else 'claro'}-{w}")
                check(not await pg.evaluate("document.documentElement.scrollWidth > innerWidth"), f"{where}: nada passa da largura")
                check(not pg.errors, f"{where}: sem erros na página {pg.errors}")
                await b.close()
    summary()


asyncio.run(main())
