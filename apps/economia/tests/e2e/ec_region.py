# EconomIA 1.22.0: Mercados da região que entregam. Em Mais › Lojas, no alto da aba Online (Compras online), a distância (só as maiores que a da
# casa, e só com o interruptor ligado); em Online, cada mercado da região com a distância e a entrega (pelo site, sem
# resposta ou não entrega), o Como foi testado e o Entrega no meu CEP, que confirma à mão (e desfaz).
import asyncio

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_more, check, page, summary

STEPS_WITHOUT = ["✗ O site comum.exemplo não tem a consulta de entrega por CEP.", "Confirme se entrega."]
OFFERS = {"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "lista": [], "categorias": [
    {"id": "mercados", "nome": "Mercados", "singular": "Mercado", "redes": [{"id": "merc-mercado-sol", "nome": "Mercado Sol"}],
     "lojas": [{"rede": "merc-mercado-sol", "distancia_km": 1.1, "endereco": "Rua C, 3", "fontes": ["Mapa"]}], "cupons": [], "ofertas": []},
    {"id": "online", "nome": "Online", "singular": "Online",
     "redes": [{"id": "onli-rede-entrega", "nome": "Rede Entrega"}, {"id": "onli-rede-comum", "nome": "Rede Comum"},
               {"id": "onli-rede-longe", "nome": "Rede Longe"}],
     "lojas": [{"rede": "onli-rede-entrega", "regional": True, "distancia_km": 8.0, "fontes": ["Mapa"], "lat": -23.57, "lon": -46.65,
                "entrega": {"atende": True, "passos": ["✓ O site entrega.exemplo tem a consulta de entrega por CEP.", "✓ Entrega no CEP 01001-000."]}},
               {"rede": "onli-rede-comum", "regional": True, "distancia_km": 6.0, "fontes": ["Mapa"], "entrega": {"atende": None, "passos": STEPS_WITHOUT}},
               {"rede": "onli-rede-longe", "regional": True, "distancia_km": 9.0, "fontes": ["Mapa"],
                "entrega": {"atende": False, "passos": ["✗ Não entrega no CEP 01001-000."]}}], "cupons": [], "ofertas": []}]}


KM = "() => [...document.querySelectorAll('#delivery-km .pick')].map((b) => [b.textContent.trim(), b.getAttribute('aria-pressed') === 'true'])"


def before(S):
    S.write_json(S.OFFERS, OFFERS)


async def row(pg, name):
    return (await pg.locator("#mp-lojas li.row", has=pg.locator(".r-name", has_text=name)).first.inner_text()).replace("\xa0", " ").lower()


async def main():
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "online"], "lista": [], "online": {"mercados_entrega": True, "entrega_km": 10}}
    with App(cfg, fetch=False, before=before) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1500)
            # Mercados que entregam e a distância ficam em Configurações › Casa › Onde (fora de Mais › Lojas)
            await open_more(pg, "lojas")
            await pg.wait_for_timeout(400)
            check(await pg.locator("#lojasSec #online-options, #onlineSec, #pMkt").count() == 0, "em Mais › Lojas, sem a configuração de distância")
            await open_more(pg, "casa")
            await pg.wait_for_timeout(400)
            check(await pg.locator("#mp-casa #online-options").is_visible(), "em Configurações › Casa › Onde: as opções de mercados que entregam")
            # Em botões, com o Outro (era uma caixa fechada)
            km = lambda: (app.saved_config().get("online") or {}).get("entrega_km")  # noqa: E731
            opts = await pg.evaluate(KM)
            check([o[0] for o in opts] == ["10 km", "15 km", "20 km", "30 km", "50 km", "Outro"], f"a distância: só maiores que os 5 km da casa, com o Outro no fim ({opts})")
            check([o[0] for o in opts if o[1]] == ["10 km"], f"a escolhida ({opts})")
            w = await pg.evaluate("() => { const e = document.getElementById('delivery-km'), bs = [...e.children].map((b) => b.getBoundingClientRect()); return [Math.round(e.getBoundingClientRect().right - Math.max(...bs.map((b) => b.right))), Math.round(e.parentElement.getBoundingClientRect().width - e.getBoundingClientRect().width), ...new Set(bs.map((b) => Math.round(b.height)))]; }")
            check(w == [0, 0, 50], f"na largura do cartão, com 50 px ({w})")
            await pg.locator("#where-form").screenshot(path=SHOTS + "/ecr-online.png")
            await pg.click('#on-delivery')
            await pg.wait_for_timeout(600)
            check(await pg.locator("#delivery-km-g").is_hidden(), "desligado: sem a distância")
            check((app.saved_config().get("online") or {}).get("mercados_entrega") is False, "desligado fica gravado")
            await pg.click('#on-delivery')
            await pg.wait_for_timeout(600)
            # todos os avisos desde o toque: o «Ofertas atualizadas» que chega logo depois passa por cima deste
            await pg.evaluate("() => { const t = document.getElementById('toast'); window._avisos = []; new MutationObserver(() => window._avisos.push(t.textContent.replace(/\\s+/g, ' ').trim())).observe(t, { childList: true, characterData: true, subtree: true }); }")
            await pg.click('#delivery-km [data-v="15"]')
            notices = []
            for _ in range(50):
                notices = await pg.evaluate("() => window._avisos")
                if "Mercados que entregam: até 15 km" in notices: break
                await pg.wait_for_timeout(100)
            check("Mercados que entregam: até 15 km" in notices, f"o aviso ({notices})")
            await pg.wait_for_timeout(800)
            check(km() == 15, f"a distância fica gravada ({km()})")
            await pg.click('#delivery-km [data-v="outro"]')
            await pg.fill("#delivery-km-n", "5")
            await pg.press("#delivery-km-n", "Enter")
            check(await pg.text_content("#delivery-km-strip") == "De 6 a 200 km." and km() == 15, f"o Outro só vale maior que a da casa ({await pg.text_content('#delivery-km-strip')}, {km()})")
            await pg.fill("#delivery-km-n", "12,5")
            await pg.press("#delivery-km-n", "Enter")
            await pg.wait_for_timeout(800)
            check(km() == 12.5 and [o[0] for o in await pg.evaluate(KM) if o[1]] == ["Outro"], f"o Outro fica gravado ({km()})")
            await pg.fill("#delivery-km-n", "80")
            await pg.press("#delivery-km-n", "Enter")
            await pg.wait_for_timeout(800)
            typed = [km(), await pg.input_value("#delivery-km-n"), [o[0] for o in await pg.evaluate(KM) if o[1]]]
            check(typed == [80, "80", ["Outro"]], f"uma distância maior que a última pronta também vale ({typed})")
            # a da casa muda: só as maiores que ela continuam à vista
            await pg.click('#raio [data-v="outro"]')
            await pg.fill("#raio-n", "10")
            await pg.press("#raio-n", "Enter")
            await pg.wait_for_timeout(500)
            check([o[0] for o in await pg.evaluate(KM)] == ["15 km", "20 km", "30 km", "50 km", "Outro"], f"com 10 km de casa, a partir dos 15 ({await pg.evaluate(KM)})")
            await pg.click('#raio [data-v="5"]')
            await pg.click('#delivery-km [data-v="15"]')
            await pg.wait_for_timeout(500)
            check((km(), app.saved_config()["raio_km"]) == (15, 5), f"de volta aos 5 km e aos 15 ({km()}, {app.saved_config()['raio_km']})")
            # as lojas em Online
            await open_more(pg, "lojas")
            await pg.wait_for_timeout(400)
            await pg.click('#stores-tabs [data-loja-aba="online"]')
            await pg.wait_for_timeout(400)
            ent = await row(pg, "Rede Entrega")
            check("entrega no seu cep" in ent and "8 km" in ent.replace(",0", "") and "entrega no meu cep" not in ent, f"pelo site: entrega ({ent[:120]})")
            with_ = await row(pg, "Rede Comum")
            bt = pg.locator("#mp-lojas li.row", has=pg.locator(".r-name", has_text="Rede Comum")).first.locator("[data-entrega]")
            check("sem preços" in with_ and "não sei se entrega no seu cep" in with_ and (await bt.inner_text()).strip() == "Entrega aqui"
                  and await bt.get_attribute("aria-pressed") == "false", f"sem resposta: sem preço, para confirmar ({with_[:160]})")
            check(await bt.evaluate("b => b.classList.contains('store-btn') && !!b.querySelector('svg rect')"), "1.36.1: um botão com a caixinha, como o Sou do clube")
            border_off = await bt.evaluate("b => { const s = getComputedStyle(b); return [s.borderTopWidth, s.borderTopStyle, s.borderTopColor]; }")
            check(border_off[0] == "1px" and border_off[1] == "solid", f"1.126.2: Entrega aqui desmarcado com borda ({border_off})")
            det = pg.locator("#mp-lojas li.row", has=pg.locator(".r-name", has_text="Rede Comum")).first.locator("details.source-detail")
            await det.locator("summary").click()
            check(STEPS_WITHOUT[0] in await det.inner_text(), "Como foi testado diz o porquê")
            inat = pg.locator("#mp-lojas details.inactive")
            check(await inat.count() == 1 and "Rede Longe" in await inat.text_content(), "não entrega: em Inativas")
            await pg.screenshot(path=SHOTS + "/ecr-lojas.png", full_page=True)
            # Só sem fonte de preço mostra o que ainda não tem a entrega confirmada
            await pg.check("#only-no-source")
            await pg.wait_for_timeout(400)
            names = [n.strip() for n in await pg.locator("#mp-lojas .group > ul.rows .r-name").all_inner_texts()]
            check("Rede Comum" in names and "Rede Entrega" not in names, f"Só sem fonte de preço: o mercado sem a entrega confirmada ({names})")
            await pg.uncheck("#only-no-source")
            await pg.wait_for_timeout(400)
            # confirmar à mão
            await pg.locator("#mp-lojas li.row", has=pg.locator(".r-name", has_text="Rede Comum")).first.locator("[data-entrega]").click()
            await pg.wait_for_timeout(800)
            check("Rede Comum" in (app.saved_config().get("online") or {}).get("entrega_sim", []), "confirmada: gravado em online.entrega_sim")
            with_ = await row(pg, "Rede Comum")
            check("entrega no seu cep" not in with_ and await bt.get_attribute("aria-pressed") == "true" and await bt.locator("svg path").count() == 1,
                  f"confirmada: a caixinha marcada, sem o selo repetido (1.36.3) ({with_[:160]})")
            border_on = await bt.evaluate("b => { const s = getComputedStyle(b); return [s.borderTopWidth, s.borderTopStyle, s.borderTopColor]; }")
            check(border_on[0] == "1px" and border_on[1] == "solid" and border_on[2] != border_off[2],
                  f"1.126.2: Entrega aqui marcado com a borda na cor do app ({border_on} vs {border_off})")
            await pg.locator("#mp-lojas li.row", has=pg.locator(".r-name", has_text="Rede Comum")).first.locator("[data-entrega]").click()
            await pg.wait_for_timeout(800)
            check("Rede Comum" not in (app.saved_config().get("online") or {}).get("entrega_sim", []) and await bt.get_attribute("aria-pressed") == "false", "e desfaz")
            check(not pg.errors, f"sem erros na página {pg.errors[:2]}")
            await b.close()
    summary()


asyncio.run(main())
