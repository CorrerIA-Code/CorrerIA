# De 45 em 45 segundos a tela pergunta se algo mudou (api/rev), e só pede a casa inteira (api/estado) quando a lista mudou. O que muda sem mexer na
# revisão continua chegando sozinho no mesmo tempo: a sincronização pela pergunta, e o andamento da busca de 3 em 3 segundos.
import asyncio
import json

from playwright.async_api import async_playwright

from base_e2e import App, check, page, summary, waits
from fake_ha import FakeHA

SEARCH = {"rodando": True, "tipo": "tudo", "tudo": "buscando", "etapa": "mercados", "atual": 1, "total": 3, "erro": None, "avisos": [], "terminou_em": None, "fila": 0, "comparando": [], "itens": {}}


async def main():
    async with async_playwright() as p:
        with App({"cep": "01001-000", "lista": [{"produto": "Leite integral"}], "sync": {"ativo": True, "entidade": "todo.compras"}}, ha=FakeHA()) as app:
            b, pg = await page(p)
            await pg.clock.install()
            asked = []
            pg.on("request", lambda r: asked.append(r.url.rsplit("/api/", 1)[1]) if "/api/" in r.url else None)
            await pg.goto(app.url)
            await waits(pg, "() => /Leite integral/.test(document.getElementById('v-lista').textContent)")
            await pg.wait_for_timeout(1500)
            polls = lambda: [a for a in asked if a in ("rev", "estado")]  # noqa: E731

            async def ticks(times=1):
                asked.clear()
                for _ in range(times):
                    async with pg.expect_response("**/api/rev"):
                        await pg.clock.fast_forward(45000)
                await pg.wait_for_timeout(300)

            await ticks(3)
            check(polls() == ["rev"] * 3, f"sem mudança, só a pergunta curta ({polls()})")

            # a sincronização que falhou não mexe na revisão, e aparece na mesma volta
            app.ha.token = "outra-chave"
            said = app.api("POST", "/api/sincronizar-lista", {})["sync"]["erro"]
            check(bool(said), f"a sincronização tem o que dizer ({said})")
            await ticks()
            check(polls() == ["rev"] and await pg.text_content("#syncInfo") == said, f"o que a sincronização diz chega sem pedir a casa ({polls()}, {await pg.text_content('#syncInfo')})")

            # outro aparelho mudou a lista: a casa inteira, uma vez
            cfg = app.api("GET", "/api/estado")["config"]
            app.api("PUT", "/api/config", {**cfg, "lista": [*cfg["lista"], {"produto": "Pão de forma"}]})
            asked.clear()
            async with pg.expect_response("**/api/estado"):
                await pg.clock.fast_forward(45000)
            await waits(pg, "() => /Pão de forma/.test(document.getElementById('v-lista').textContent)")
            check(polls() == ["rev", "estado"] and await pg.text_content("#toast") == "Sua lista foi atualizada em outro aparelho", f"mudou: pede e mostra ({polls()})")
            await ticks(2)
            check(polls() == ["rev"] * 2, f"e volta a só perguntar ({polls()})")

            # a busca em andamento: de 3 em 3 segundos, sem esperar os 45
            now = dict(SEARCH)
            await pg.route("**/api/busca", lambda r: r.fulfill(content_type="application/json", body=json.dumps(now)))
            await pg.route("**/api/buscar", lambda r: r.fulfill(content_type="application/json", body='{"ok": true}'))
            asked.clear()
            await pg.evaluate("() => document.getElementById('fetch').click()")
            await waits(pg, "() => /mercados/.test(document.getElementById('search-msg').textContent)")
            for n, step in ((2, "farmácias"), (3, "pet shops")):
                now.update(atual=n, etapa=step)
                await pg.clock.fast_forward(3000)
                await waits(pg, f"() => /{step}.*{n} de 3/.test(document.getElementById('search-msg').textContent)")
            check(asked.count("busca") == 3 and "estado" not in asked, f"cada passo na sua volta de 3 segundos ({asked})")
            now.update(rodando=False, tudo="", terminou_em="2026-12-30T10:00:00")
            async with pg.expect_response("**/api/estado"):
                await pg.clock.fast_forward(3000)
            await waits(pg, "() => document.getElementById('search-msg').hidden")
            check(asked.count("estado") == 1, f"terminou: os preços novos chegam ({asked})")
            check(pg.errors == [], f"sem erros na página {pg.errors}")
            await b.close()


asyncio.run(main())
summary()
