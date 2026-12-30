# O Agora: o Vamos começar só na instalação nova de verdade, o Buscar ofertas logo depois do cupom e antes das Oportunidades, com 18 px em volta, e o
# Ofertas para você fechando junto com o cartão das Oportunidades. O que o cupom diz sem economia para somar. As casas são inventadas.
import asyncio
import datetime
import zoneinfo

from playwright.async_api import async_playwright

from base_e2e import CEP, App, check, waits, page, summary, shot

TODAY = datetime.datetime.now(zoneinfo.ZoneInfo("America/Sao_Paulo")).date()
DAY = lambda n: (TODAY + datetime.timedelta(days=n)).isoformat()  # noqa: E731
BASE = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias"]}
HOMES = {
    "nova": ({}, True),
    "com reposição": ({"reposicao": [{"id": "r1", "nome": "Ração Rex", "cada": 1, "unidade": "mes", "desde": DAY(-10)}]}, False),
    "com o perfil": ({"perfil": {"adultos": 2, "pets": {"cachorro": 1}}}, False),
    "com o histórico": ({"historico": [{"produto": "Sabão Coral", "compras": [DAY(-40)], "saiu": DAY(-5)}]}, False),
    "com a lista": ({"lista": [{"produto": "Café Sol 500 g"}]}, False),
}
TOPS = """() => { const r = (s) => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null; const q = e.getBoundingClientRect(); return [Math.round(q.top), Math.round(q.bottom)]; };
  const hero = [...document.querySelector('#v-lista .hero').children].filter((e) => e.getClientRects().length).map((e) => e.id || (e.classList.contains('agora-buscar') ? 'agora-buscar' : e.className.split(' ')[0]));
  return {hero, cupom: r('.recibo-wrap'), buscar: r('.agora-buscar'), opps: r('#heroChips')}; }"""
# O valor do cupom numa linha só, em qualquer largura, também com a letra um pouco mais larga (o Linux e o Android)
VALUE = """(texto) => { if (!document.getElementById('larga')) { const s = document.createElement('style'); s.id = 'larga'; s.textContent = '#heroValor { letter-spacing: .3px }'; document.head.append(s); }
  const e = document.getElementById('heroValor'), diz = [e.textContent, e.style.getPropertyValue('--letras')]; if (texto) { e.textContent = texto; e.style.setProperty('--letras', texto.length); }
  const g = document.createRange(); g.selectNodeContents(e); const l = new Set([...g.getClientRects()].map((r) => Math.round(r.top))).size, px = Math.round(parseFloat(getComputedStyle(e).fontSize));
  e.textContent = diz[0]; e.style.setProperty('--letras', diz[1]); return [...diz, l, px]; }"""
OFFERS = "() => [...document.querySelectorAll('#heroChips *')].filter((e) => !e.children.length && /Ofertas para você/.test(e.textContent)).map((e) => e.getClientRects().length > 0)"

# Sem economia para somar, o cupom diz o que houve. O «Toque em Buscar…» saía também depois da busca, com um preço só em cada item
COFFEE, SOAP = "Café Sol 500 g", "Sabão Coral"
NO_SEARCH = "Toque em Buscar para descobrir quanto dá para economizar na sua lista"
COUPON = [
    ("um preço em cada item", {COFFEE: {"merc-solaris": 19.9}, SOAP: {"merc-lume": 8.9}}, [], "Nenhum item da sua lista tem preço em mais de uma loja"),
    ("um preço e um parecido", {COFFEE: {"merc-solaris": 19.9, "merc-lume": 25.9}}, [], "Nenhum item da sua lista tem preço em mais de uma loja"),
    ("nenhum preço", {}, [COFFEE, SOAP], "Nenhum item da sua lista tem preço nas lojas que você acompanha"),
    ("o mesmo preço nas duas", {COFFEE: {"merc-solaris": 19.9, "merc-lume": 19.9}}, [SOAP], "Os itens da sua lista custam o mesmo nas lojas"),
    ("economia", {COFFEE: {"merc-solaris": 19.9, "merc-lume": 22.9}}, [], ""),
]


def offers(price_values, without):
    networks = [("merc-solaris", "Mercado Solaris", 0.4), ("merc-lume", "Mercado Lume", 0.9)]
    return {"versao": 2, "gerado_em": DAY(0) + "T09:00:00-03:00", "relatorio": {"sem_preco": without}, "lista": [{"produto": n, "precos": v} for n, v in price_values.items()], "categorias": [
        {"id": "mercados", "nome": "Mercados", "singular": "Mercado", "redes": [{"id": i, "nome": n} for i, n, _ in networks],
         "lojas": [{"rede": i, "distancia_km": km, "fontes": ["Mapa"]} for i, _, km in networks], "cupons": [], "ofertas": []}]}


async def coupon(p):
    with App(dict(BASE, categorias=["mercados"], lista=[{"produto": COFFEE}, {"produto": SOAP}]), fetch=False) as app:
        for width, dark_tone in ((390, True), (320, False), (1280, False)):
            b, pg = await page(p, width, 844, dark_tone=dark_tone, tap=width < 1000)
            app.S.write_json(app.S.OFFERS, {})
            await pg.goto(app.url)
            await waits(pg, "() => document.querySelectorAll('#wish li.item').length === 2")
            check(await pg.inner_text("#heroSub") == NO_SEARCH, f"[{width}] sem busca, o convite ({await pg.inner_text('#heroSub')})")
            for name, price_values, without, sentence in COUPON:
                app.S.write_json(app.S.SIMILAR, {app.S.norm(COFFEE): ["Mercado Lume"]} if "parecido" in name else {})
                app.S.write_json(app.S.OFFERS, offers(price_values, without))
                await pg.reload()
                await waits(pg, "() => document.querySelectorAll('#wish li.item').length === 2 && document.getElementById('banner').hidden")
                m = await pg.evaluate("() => { const s = document.getElementById('heroSub'); return [s.hidden ? '' : s.textContent, document.getElementById('heroValor').textContent, s.scrollWidth <= s.clientWidth, document.documentElement.scrollWidth <= innerWidth]; }")
                check(m == [sentence, "EconomIA" if sentence else "R$\xa03,00", True, True], f"[{width}] {name}: o cupom diz o que houve ({m})")
                if name == "nenhum preço":  # a frase mais comprida
                    await waits(pg, "() => document.querySelector('.recibo').getAnimations().every((a) => a.playState === 'finished')")
                    await shot(pg, f"cupom-{width}")
            check(not pg.errors, f"[{width}] sem erros na página {pg.errors}")
            await b.close()


async def main():
    async with async_playwright() as p:
        await coupon(p)
        for name, (extra, shows_own) in HOMES.items():
            with App(dict(BASE, **extra), fetch=False) as app:
                b, pg = await page(p)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                vis = await pg.locator("#comecar").is_visible()
                check(vis == shows_own, f"casa {name}: o Vamos começar {'aparece' if shows_own else 'não aparece'}")
                if shows_own:
                    t = " ".join((await pg.inner_text("#comecar")).split())
                    # Uma frase, o passo certo (o primeiro item, com o CEP desta casa já salvo) e as opções
                    check("Adicione o que vocês compram sempre, como café ou sabão." in t, f"a frase ({t})")
                    bt = await pg.evaluate("""() => [...document.querySelectorAll('#comecar .comeco-acts button')].map((b) => { const r = b.getBoundingClientRect(); return [b.textContent.trim(), Math.round(r.left), Math.round(r.width), Math.round(r.height)]; })""")
                    check([x[0] for x in bt] == ["Adicionar item", "Preencher o perfil", "Importar lista"] and len({x[3] for x in bt}) == 1, f"os botões, da mesma altura ({bt})")
                    check(not await pg.locator("#comecar.dobra").count() and await pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "o cartão não dobra nem passa da tela")
                await b.close()

        with App(BASE, fetch=False) as app:
            for width in (320, 390, 768, 1000, 1100, 1280):
                b, pg = await page(p, width, 900)
                await pg.goto(app.url)
                await pg.wait_for_timeout(900)
                for text in ("", "R$\xa025,43", "R$\xa01.250,43", "R$\xa012.250,43"):
                    v = await pg.evaluate(VALUE, text)
                    check(v[:3] == ["EconomIA", "8", 1] and v[3] >= 38, f"[{width}] o cupom diz «{text or 'EconomIA'}» numa linha só ({v})")
                await b.close()

        # o Buscar ofertas e o Ofertas para você, numa casa com a lista e as ofertas do exemplo
        cfg = dict(BASE, lista=[{"produto": "Café Sol 500 g"}, {"produto": "Sabão Coral"}, {"produto": "Ração Rex"}])
        with App(cfg, fetch=False) as app:
            for width in (390, 320):
                b, pg = await page(p, width)
                await pg.goto(app.url)
                await pg.wait_for_timeout(1200)
                m = await pg.evaluate(TOPS)
                i = m["hero"].index("agora-buscar") if "agora-buscar" in m["hero"] else -1
                check(i > 0 and m["hero"][i - 1] == "recibo-wrap" and m["hero"][i + 1] == "heroChips", f"[{width}] o Buscar ofertas entre o cupom e as Oportunidades ({m['hero']})")
                check(m["buscar"][0] - m["cupom"][1] == 18 and m["opps"][0] - m["buscar"][1] == 18, f"[{width}] 18 px em cima e embaixo ({m})")
                before = await pg.evaluate(OFFERS)
                check(before and all(before), f"[{width}] o Ofertas para você no cartão das Oportunidades ({before})")
                await pg.click("#heroChips .sec-head")
                await pg.wait_for_timeout(200)
                after = await pg.evaluate(OFFERS)
                check("fechada" in await pg.get_attribute("#heroChips", "class") and after and not any(after), f"[{width}] fechado o cartão, o Ofertas para você some junto ({after})")
                await pg.click("#heroChips .sec-head")
                await b.close()
            b, pg = await page(p, 1280, 900)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            check(await pg.locator(".agora-buscar").is_hidden() and await pg.locator("#buscarTop").is_visible(), "no computador, o Buscar ofertas do alto")
            await pg.click("#heroChips .sec-head")
            await pg.wait_for_timeout(200)
            check(not any(await pg.evaluate(OFFERS)), "no computador também, o Ofertas para você fecha com o cartão")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()
    summary()


asyncio.run(main())
