# EconomIA 1.116.0: Comparar pelo sentido. Só o Gemini pelo CorrerIA. A caixa «Para achar parecidos» («Para reconhecer o mesmo produto nas lojas e
# ofertas») no cartão da IA, com Gemini pelo CorrerIA ou Nenhuma; o cartão próprio saiu. Sem o CorrerIA, a caixa fica em Nenhuma, sem toque, e a
# frase diz o que fazer; com a central sem os vetores, o caminho no CorrerIA; com ela, o Gemini sozinho. Nenhuma grava «desligado»; o Gemini grava
# «correria» e testa um pedido.
import asyncio
import json
import os

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, open_more, check, waits, page, summary

HERE = "Ligue o Usar com o CorrerIA, aqui em Integrações."
LA = "No CorrerIA, ligue Dividir com os outros módulos em Configurações › Integrações › Chaves para os módulos."
SENTENCE = "Acerta qual oferta é de cada item: «ovo» não traz «Ovomaltine»."
REQUESTS = []


def prepares(stores):
    def emb(p):
        REQUESTS.append(p.header_map.get("X-App"))
        return {"modelo": "gemini-embedding-001", "dim": 768, "vetores": [[0.1] * 768 for _ in json.loads(p.body)["textos"]]}
    stores.route_list["/api/central/embeddings"] = emb


def central(app, with_=True):
    file = os.path.join(app.folder, "correria", "central.json")
    os.makedirs(os.path.dirname(file), exist_ok=True)
    with open(file, "w", encoding="utf-8") as f:
        json.dump({"versao": 1, "url": app.stores.base,
                   **({"embeddings": {"modelo": "gemini-embedding-001", "dim": 768, "rota": "/api/central/embeddings"}} if with_ else {})}, f)


async def box(pg):
    return await pg.evaluate("""() => { const s = document.getElementById('ai-direction'), t = document.getElementById('sentSt');
      return [s.value, s.disabled, t.textContent, t.classList.contains('error')]; }""")


async def opens(pg, url):
    await pg.goto(url)
    await pg.wait_for_timeout(1200)
    await open_more(pg, "integracoes")
    await pg.wait_for_timeout(600)


async def main():
    with App({"cep": CEP, "categorias": ["mercados"], "lista": []}, fetch=False, prepare=prepares, service_list=True) as app:
        async with async_playwright() as p:
            b, pg = await page(p)
            await opens(pg, app.url)
            check(await pg.locator('#v-mais section[aria-labelledby="h-sentido"]').count() == 0 and await pg.locator("#sentOn").count() == 0,
                  "o cartão próprio saiu")
            name = (await pg.text_content('label[for="ai-direction"]')).strip()
            ops = await pg.evaluate("[...document.querySelectorAll('#ai-direction option')].map(o => [o.value, o.textContent])")
            check(name == "Para reconhecer o mesmo produto nas lojas e ofertas" and ops == [["correria", "Gemini pelo CorrerIA"], ["desligado", "Nenhuma"]], f"a caixa no cartão da IA ({name} · {ops})")
            check(await pg.locator("#ai-detail #ai-direction").count() == 1, "dentro do cartão da IA, com as outras escolhas")
            c = await box(pg)
            check(c == ["desligado", True, HERE, True], f"sem o CorrerIA: Nenhuma, sem toque, e o que fazer ({c})")
            # ligar o CorrerIA aqui: sem a central, o caminho no CorrerIA (sem recarregar)
            await pg.click("#correria")
            await waits(pg, f"() => document.getElementById('sentSt').textContent === {json.dumps(LA)}")
            c = await box(pg)
            check(c == ["desligado", True, LA, True], f"o CorrerIA sem a central: o caminho de lá ({c})")
            central(app, with_=False)
            await opens(pg, app.url)
            check((await box(pg))[2] == LA, "a central sem os vetores: o mesmo caminho")
            central(app)
            await opens(pg, app.url)
            c = await box(pg)
            check(c == ["correria", False, SENTENCE, False], f"com a central: o Gemini sozinho, com o que ele faz ({c})")
            await pg.locator('#v-mais section[aria-labelledby="h-ia"]').screenshot(path=SHOTS + "/ecs-sentido.png")
            await pg.select_option("#ai-direction", "desligado")
            await waits(pg, "() => document.getElementById('toast').textContent === 'IA para reconhecer o mesmo produto nas lojas e ofertas: Nenhuma'")
            check(app.saved_config().get("sentido") == "desligado", "Nenhuma grava «desligado»")
            await pg.select_option("#ai-direction", "correria")
            await waits(pg, "() => document.getElementById('sentSt').textContent === 'Pronto para comparar.'", 20000)
            check(app.saved_config().get("sentido") == "correria", "o Gemini grava «correria»")
            check("ok" in await pg.get_attribute("#sentSt", "class") and REQUESTS and REQUESTS[-1] == "economia", f"escolher testa um pedido pela central ({REQUESTS})")
            check(await pg.text_content("#toast") == "IA para reconhecer o mesmo produto nas lojas e ofertas: Gemini pelo CorrerIA", "o aviso da escolha")
            await pg.set_viewport_size({"width": 320, "height": 700})
            wid = await pg.evaluate("(() => { const s = document.querySelector('#v-mais section[aria-labelledby=\"h-ia\"]'); return s.scrollWidth <= s.clientWidth + 1; })()")
            check(wid, "em 320 px o cartão cabe")
            check(not pg.errors, f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
