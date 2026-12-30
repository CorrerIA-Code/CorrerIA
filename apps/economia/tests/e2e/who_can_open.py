# O EconomIA dentro do Home Assistant de mentira, com quem o Ingress diz que é: o ec_who_is_admin.py e o ec_access.py.
import json

from base_e2e import waits, page

HOME = [{"id": "u-ana", "name": "Ana", "is_active": True, "is_owner": True, "group_ids": ["system-admin"]}, {"id": "u-beto", "name": "Beto", "is_active": True, "is_owner": False, "group_ids": ["system-users"]},
        {"id": "u-tablet", "name": "Tablet da sala", "is_active": True, "is_owner": False, "group_ids": ["system-users"]}]


async def at_home(p, app, user_id, who, width=390, height=844, dark_tone=False, opens=True):
    """O EconomIA dentro do Home Assistant: usuario é o hass.user da página em volta; quem, a pessoa que o Ingress diz ao servidor."""
    b, pg = await page(p, width, height, dark_tone=dark_tone, tap=width < 1000)
    base = app.url.rstrip("/")
    back = f"""<!doctype html><html><body style="margin:0"><home-assistant></home-assistant><iframe src="/app/" style="position:fixed;inset:0;width:100%;height:100%;border:0"></iframe>
<script>document.querySelector("home-assistant").hass = {{ themes: {{ darkMode: {json.dumps(dark_tone)} }}, user: {json.dumps(user_id)} }};</script></body></html>"""

    async def serve(route):
        url = route.request.url
        if url.rstrip("/") == "http://ha.test":
            await route.fulfill(body=back, content_type="text/html")
        elif url.startswith("http://ha.test/app/"):
            r = await route.fetch(url=base + "/" + url[len("http://ha.test/app/"):], headers={**route.request.headers, "x-remote-user-id": who})
            await route.fulfill(response=r)
        else:
            await route.fulfill(status=404, body="")

    await pg.context.route("http://ha.test/**", serve)
    await pg.goto("http://ha.test/")
    for _ in range(100):
        if len(pg.frames) > 1 and pg.frames[1].url.startswith("http://ha.test/app/"):
            break
        await pg.wait_for_timeout(50)
    fr = pg.frames[1]
    if opens:
        await waits(fr, "() => document.getElementById('v-lista') && !document.getElementById('v-lista').hidden && !!document.getElementById('heroData').textContent")
    return b, pg, fr


async def closes(b, pg):
    await pg.context.unroute_all(behavior="ignoreErrors")  # um pedido que ainda estava no ar não derruba o teste
    await b.close()
