# EconomIA 0.19.0: o botão Buscar com o Home Assistant falso: do exemplo para as ofertas do CEP, o andamento enquanto a IA pensa ("Buscando
# mercados…", botão girando), a caixa some quando termina, os preços na lista (o do site vale mais), o limite da IA acabando (mensagem de erro, o
# resultado anterior fica), "Buscar item" e Buscar sem CEP.
import asyncio
import threading

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, Err, FakeHA, add, check, waits, page, prod, summary


def prepares(stores):
    stores.catalog["giassi"] = [prod("Coxinha da Asa de Frango Resfriada Kg", 21.90, "Açougue/Aves", "kg", 1)]


async def item(pg, name):
    return (await pg.locator("#wish li.item", has_text=name).first.inner_text()).replace("\xa0", " ")


async def main():
    ha = FakeHA()
    release = threading.Event()

    def groceries(body):
        release.wait(30)
        return {"lojas": [{"rede": "Giassi", "distancia_km": 1.0}, {"rede": "Mercado Mar", "distancia_km": 2.0}],
                "lista": [{"item": 1, "precos": [{"rede": "Giassi", "preco": 25.0}]}, {"item": 2, "precos": [{"rede": "Mercado Mar", "preco": 8.9}]}]}
    ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), groceries, times=1)
    cfg = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "lista": [{"produto": "Coxinha da asa"}, {"produto": "Abacaxi pérola"}],
           "opcoes": {"itens_sem_preco": False}}
    with App(cfg, fetch=False, prepare=prepares, ha=ha, service_list=True) as app:
        async with async_playwright() as p:
            b, pg = await page(p, open_items=True)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            check(await pg.text_content("#bannerTxt") == "As lojas e os preços daqui são inventados. Toque em Buscar ofertas para ver os do seu bairro.", "sem busca ainda: o exemplo, com o aviso")
            check(await pg.locator("#syncText").count() == 0, "sem a linha da última busca no alto")
            await pg.click('.tabbar [data-view="lista"]')
            await pg.click("#fetch")
            await waits(pg, "() => /Buscando mercados/.test(document.getElementById('search-msg').textContent)")
            msg = await pg.text_content("#search-msg")
            check("Buscando mercados" in msg, f"andamento enquanto a IA pensa ({msg})")
            check(await pg.is_disabled("#fetch") and await pg.text_content("#fetch-txt") == "Buscando ofertas…", "o botão fica Buscando ofertas…, desligado")
            check(await pg.locator("#fetch .ic-rotate").is_visible() and await pg.locator("#fetch .ic-search").is_hidden(), "o ícone gira")
            await pg.locator("#fetch").screenshot(path=SHOTS + "/ecb-botao-girando.png")
            await pg.screenshot(path=SHOTS + "/ecb-buscando.png")
            release.set()
            await waits(pg, "() => !document.getElementById('fetch').disabled", 20000)
            check(await pg.locator("#search-msg").is_hidden(), "1.25.2: concluída sem aviso: a caixa some (sem o Busca concluída)")
            check(not await pg.is_disabled("#fetch") and await pg.text_content("#fetch-txt") == "Buscar ofertas", "o botão volta")
            await waits(pg, "() => document.getElementById('banner').hidden")
            check(await pg.locator("#banner").is_hidden(), "o exemplo sai")
            cox = await item(pg, "Coxinha da asa")
            check("R$ 21,90" in cox and "Giassi" in cox and "R$ 25,00" not in cox, "o preço do site vale mais que o da busca na web")
            check("R$ 8,90" in await item(pg, "Abacaxi") and "Mercado Mar" in await item(pg, "Abacaxi"), "o abacaxi pela IA")
            await pg.locator("#wish").screenshot(path=SHOTS + "/ecb-lista.png")
            # o limite da IA: a mensagem fica, o resultado anterior também
            ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), Err(429, "Too Many Requests"))
            await pg.click("#fetch")
            await waits(pg, "() => document.getElementById('search-msg').classList.contains('err')", 20000)
            error = await pg.text_content("#search-msg")
            check(error == "A IA chegou ao limite de uso por agora. Tente de novo mais tarde.", f"erro de cota ({error[:80]})")
            check("R$ 8,90" in await item(pg, "Abacaxi"), "o resultado anterior continua")
            # O site do Giassi fora do ar: o preço dele continua, e o aviso diz o porquê (a tela dizia «Ofertas atualizadas», com o preço apagado)
            ha.ai_rules.clear()
            ha.ai_answers(("Pesquisar preços", "de supermercados, hipermercados"), {
                "lojas": [{"rede": "Mercado Mar", "distancia_km": 2.0}], "lista": [{"item": 2, "precos": [{"rede": "Mercado Mar", "preco": 8.5}]}]})
            for_real = app.stores._get
            app.stores._get = lambda h: h._out({"erro": 1}, 500) if "/giassi/" in h.path else for_real(h)
            await pg.evaluate("""() => { window._avisos = []; const t = document.getElementById('toast');
                new MutationObserver(() => window._avisos.push(t.textContent)).observe(t, {childList: true, characterData: true, subtree: true}); }""")
            await pg.click("#fetch")
            await waits(pg, "() => document.getElementById('search-msg').classList.contains('ok')", 20000)
            await waits(pg, "() => /R\\$\\s8,50/.test(document.getElementById('wish').textContent)", 20000)
            check(await pg.locator("#search-msg .ra-t:visible").all_inner_texts() == ["Giassi não respondeu. Os preços de antes continuam."],
                  f"o aviso inteiro, sem precisar abrir ({await pg.inner_text('#search-msg')})")
            check("R$ 21,90" in await item(pg, "Coxinha da asa") and "Giassi" in await item(pg, "Coxinha da asa"), "o preço do Giassi continua na lista")
            await pg.wait_for_timeout(400)
            check("Ofertas atualizadas" not in await pg.evaluate("window._avisos"), f"não diz Ofertas atualizadas ({await pg.evaluate('window._avisos')})")
            await pg.locator("#search-msg").scroll_into_view_if_needed()
            await pg.screenshot(path=SHOTS + "/ecb-loja-fora-do-ar.png")
            app.stores._get = for_real
            # Buscar item
            ha.ai_rules.clear()
            ha.ai_answers("os itens sem preço", {"lista": [{"item": 1, "precos": [{"rede": "Mercado Mar", "categoria": "mercados", "preco": 2.49}]}]})
            await add(pg, "Detergente Ypê neutro")
            await pg.wait_for_timeout(800)
            det = pg.locator("#wish li.item", has_text="Detergente Ypê neutro")
            check("SEM PREÇO" in (await det.inner_text()).upper(), "item novo sem preço")
            # Nas Ações, a quantidade e o Comprei hoje lado a lado e, embaixo, o Buscar preço e o Buscar item lado a lado, da mesma largura e da
            # altura do Comprei hoje
            bx = [await det.locator(".i-search").bounding_box(), await det.locator(".i-brand").bounding_box()]
            cq = [await det.locator(".i-actions .quantity").bounding_box(), await det.locator("[data-comprei]").bounding_box()]
            check((await det.locator(".i-search").inner_text()).strip() == "Buscar preço" and (await det.locator(".i-brand").inner_text()).strip() == "Buscar item"
                  and abs(bx[0]["width"] - bx[1]["width"]) < 1.5 and abs(bx[0]["height"] - cq[1]["height"]) < 1.5, f"Buscar preço e Buscar item como o Comprei hoje ({bx}, {cq})")
            check(cq[1]["height"] == 50 and cq[0]["height"] == 50, "a quantidade e o Comprei hoje com os 50 px do app")
            check(abs(cq[0]["y"] - cq[1]["y"]) < 1 and cq[0]["x"] < cq[1]["x"] and abs(bx[0]["y"] - bx[1]["y"]) < 1 and bx[0]["x"] < bx[1]["x"]
                  and cq[0]["y"] + cq[0]["height"] <= bx[0]["y"], f"a quantidade e o Comprei hoje em cima, os dois botões de busca embaixo ({cq}, {bx})")
            check(await det.locator(".i-best .i-search").count() == 0 and "Home Assistant" not in await det.inner_text(), "o quadro só com o aviso")
            # cada texto do aviso fica anotado: a busca de um item é rápida e o aviso seguinte pode chegar logo
            await pg.evaluate("""() => { window._avisos = []; const t = document.getElementById('toast');
                new MutationObserver(() => window._avisos.push(t.textContent)).observe(t, {childList: true, characterData: true, subtree: true}); }""")
            await det.locator(".i-search").click()
            try:
                await waits(pg, "() => window._avisos.some(a => a.includes('Procurando o preço de Detergente Ypê neutro'))", 5000)
                did_notify = True
            except Exception:  # noqa: BLE001
                did_notify = False
            check(did_notify, f"avisa que está procurando ({await pg.evaluate('window._avisos')})")
            await waits(pg, "() => /R\\$\\s2,49/.test((document.querySelector('#wish') || {}).textContent || '')", 20000)
            check("Mercado Mar" in await item(pg, "Detergente Ypê neutro"), "o item ganhou preço sem uma busca completa")
            request = ha.ai_calls[-1]["instructions"]
            check("1) Detergente Ypê neutro" in request and "Coxinha" not in request, "a IA só pergunta desse item")
            # sem CEP: vai para Configurações › Casa
            st = app.api("GET", "api/estado")
            app.api("PUT", "api/config", dict(st["config"], cep=""))
            await pg.reload()
            await pg.wait_for_timeout(1200)
            await pg.click("#fetch")
            await pg.wait_for_timeout(300)
            check(await pg.text_content("#toast") == "Salve o CEP antes de buscar." and await pg.locator("#mp-casa").is_visible(), "sem CEP: pede para salvar, em Configurações › Casa")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
