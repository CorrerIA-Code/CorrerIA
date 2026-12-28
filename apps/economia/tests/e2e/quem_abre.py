# O EconomIA dentro do Home Assistant de mentira, com quem o Ingress diz que é: o ec_quem_administra.py e o ec_acesso.py.
import json

from base_e2e import espera, pagina

CASA = [{"id": "u-ana", "name": "Ana", "is_active": True, "is_owner": True, "group_ids": ["system-admin"]}, {"id": "u-beto", "name": "Beto", "is_active": True, "is_owner": False, "group_ids": ["system-users"]},
        {"id": "u-tablet", "name": "Tablet da sala", "is_active": True, "is_owner": False, "group_ids": ["system-users"]}]


async def na_casa(p, app, usuario, quem, largura=390, altura=844, escuro=False, abre=True):
    """O EconomIA dentro do Home Assistant: usuario é o hass.user da página em volta; quem, a pessoa que o Ingress diz ao servidor."""
    b, pg = await pagina(p, largura, altura, escuro=escuro, toque=largura < 1000)
    base = app.url.rstrip("/")
    volta = f"""<!doctype html><html><body style="margin:0"><home-assistant></home-assistant><iframe src="/app/" style="position:fixed;inset:0;width:100%;height:100%;border:0"></iframe>
<script>document.querySelector("home-assistant").hass = {{ themes: {{ darkMode: {json.dumps(escuro)} }}, user: {json.dumps(usuario)} }};</script></body></html>"""

    async def servir(route):
        url = route.request.url
        if url.rstrip("/") == "http://ha.test":
            await route.fulfill(body=volta, content_type="text/html")
        elif url.startswith("http://ha.test/app/"):
            r = await route.fetch(url=base + "/" + url[len("http://ha.test/app/"):], headers={**route.request.headers, "x-remote-user-id": quem})
            await route.fulfill(response=r)
        else:
            await route.fulfill(status=404, body="")

    await pg.context.route("http://ha.test/**", servir)
    await pg.goto("http://ha.test/")
    for _ in range(100):
        if len(pg.frames) > 1 and pg.frames[1].url.startswith("http://ha.test/app/"):
            break
        await pg.wait_for_timeout(50)
    fr = pg.frames[1]
    if abre:
        await espera(fr, "() => document.getElementById('v-lista') && !document.getElementById('v-lista').hidden && !!document.getElementById('heroData').textContent")
    return b, pg, fr


async def fecha(b, pg):
    await pg.context.unroute_all(behavior="ignoreErrors")  # um pedido que ainda estava no ar não derruba o teste
    await b.close()
