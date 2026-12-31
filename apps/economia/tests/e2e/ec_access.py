# O cartão Quem abre este app, em Opções. - quem administra escolhe Todos da casa ou Só alguns, e cada login; ele mesmo aparece marcado e travado;
# cada toque com o Desfazer; - quem não administra não vê o cartão; quem não pode abrir vê só a página com o aviso, e a API não entrega nada; - o
# caminho /item/<nome> (o Procurar do CorrerIA) abre o item, também numa lista que não é a aberta. O Home Assistant e o app ficam na mesma origem,
# como no Ingress. Casa, pessoas e itens inventados.
import asyncio
import json
import urllib.request

from playwright.async_api import async_playwright

from base_e2e import CEP, App, FakeHA, open_more, check, waits, summary, shot
from who_can_open import HOME, closes, at_home

CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "opcoes": {"listas": True},
       "listas": [{"id": "semanal", "nome": "Semanal", "padrao": True, "comprados": []}, {"id": "festa", "nome": "Festa", "comprados": []}],
       "lista": [{"produto": "Arroz de Exemplo", "listas": ["semanal"]}, {"produto": "Bolo de Exemplo", "listas": ["festa"]}]}
BUTTONS = "() => [...document.querySelectorAll('#option-access-c .pick')].map((b) => [b.innerText.trim(), b.getAttribute('aria-pressed'), b.disabled])"
MEASURE_JS = """() => { const s = document.getElementById('opAcesso').getBoundingClientRect(), b = [...document.querySelectorAll('#option-access-c .pick')].map((x) => x.getBoundingClientRect());
  const g = document.querySelector('#option-access-c .sub-box').getBoundingClientRect(), t = document.querySelector('#option-access-c > .picks').getBoundingClientRect();
  return {sobra: document.documentElement.scrollWidth - innerWidth, baixos: b.filter((x) => x.height < 49).length, dentro: b.every((x) => x.right <= s.right && x.left >= s.left), vao: Math.round(g.top - t.bottom),
    corta: [...document.querySelectorAll('#option-access-c .pick')].filter((x) => x.scrollWidth > x.clientWidth + 1).length}; }"""


def put(app, all_items, who=()):
    """Quem abre, pela Ana, direto no servidor; devolve o que ficou."""
    req = urllib.request.Request(app.url + "api/acesso", method="POST", data=json.dumps({"todos": all_items, "quem": list(who)}).encode(), headers={"Content-Type": "application/json", "X-Remote-User-Id": "u-ana"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())


ANA, BETO = {"id": "u-ana", "is_admin": True}, {"id": "u-beto", "is_admin": False}


async def the_card(p, app):
    for width, height, dark_tone in ((390, 844, False), (390, 844, True), (320, 700, True), (1280, 900, False)):
        if width != 390 or dark_tone:
            put(app, False)
        tag = f"[{width}{' escuro' if dark_tone else ''}]"
        b, pg, fr = await at_home(p, app, ANA, "u-ana", width, height, dark_tone)
        await open_more(fr, "opcoes", width > 999)
        await fr.wait_for_selector("#option-access-c .pick")
        check(await fr.evaluate(BUTTONS) == [["Todos da casa", "false", False], ["Só alguns", "true", False], ["Ana", "true", True], ["Beto", "false", False], ["Tablet da sala", "false", False]], f"{tag} nasce só para quem administra ({await fr.evaluate(BUTTONS)})")
        await fr.click('#option-access-c [data-acesso-quem="u-beto"]')
        await fr.wait_for_selector('#option-access-c [data-acesso-quem="u-beto"][aria-pressed="true"]')
        await fr.wait_for_function("() => /Beto abre/.test(document.getElementById('toast').textContent)")
        check("Beto abre o EconomIA" in await fr.inner_text("#toast") and await fr.locator("#toast button").count() == 1, f"{tag} o aviso, com um botão só ({await fr.inner_text('#toast')})")
        await fr.click("#toast button")
        await fr.wait_for_selector('#option-access-c [data-acesso-quem="u-beto"][aria-pressed="false"]')
        await fr.wait_for_function("() => /Desfeito/.test(document.getElementById('toast').textContent)")
        # dois toques seguidos em pessoas diferentes valem os dois, também no servidor
        for state in ("true", "false"):
            await fr.evaluate("() => { for (const id of ['u-beto', 'u-tablet']) document.querySelector(`#option-access-c [data-acesso-quem=\"${id}\"]`).click(); }")
            await fr.wait_for_function("(open) => fetch('api/acesso', {cache: 'no-store'}).then((r) => r.json()).then((r) => r.logins.filter((u) => !u.admin).every((u) => String(u.pode) === open))", arg=state)
            check(await fr.locator(f'#option-access-c [data-acesso-quem]:not([disabled])[aria-pressed="{state}"]').count() == 2, f"{tag} os dois toques valem ({state})")
        m = await fr.evaluate(MEASURE_JS)
        check(m["sobra"] <= 0 and not m["baixos"] and m["dentro"] and not m["corta"] and 10 <= m["vao"] <= 20, f"{tag} as medidas ({m})")
        await fr.evaluate("() => { document.getElementById('toast').hidden = true; document.getElementById('opAcesso').scrollIntoView({block: 'center'}); }")
        await shot(pg, f"acesso-{width}{'-escuro' if dark_tone else ''}")
        await fr.click('#option-access-c [data-acesso-todos="1"]')
        await fr.wait_for_selector("#option-access-c .sub-box", state="detached")
        check((await fr.evaluate("() => fetch('api/acesso', {cache: 'no-store'}).then((r) => r.json())"))["todos"], f"{tag} todos da casa")
        check(not pg.errors, f"{tag} sem erros na página {pg.errors}")
        await closes(b, pg)


async def who_cannot(p, app):
    put(app, False, ["u-beto"])
    b, pg, fr = await at_home(p, app, BETO, "u-beto")
    await open_more(fr, "opcoes")
    await waits(fr, "() => document.getElementById('opAcesso').hidden")
    check(True, "o Beto abre, e não vê o cartão")
    await closes(b, pg)
    b, pg, fr = await at_home(p, app, {"id": "u-tablet", "is_admin": False}, "u-tablet", opens=False)
    await fr.wait_for_selector("h1")
    txt = await fr.inner_text("body")
    check("Este módulo não está liberado para você." in txt and "Arroz" not in await fr.content(), f"o tablet vê só o aviso ({txt})")
    st = await fr.evaluate("() => fetch('api/estado', {cache: 'no-store'}).then((r) => r.json().then((j) => [r.status, j.codigo]))")
    check(st == [403, "sem_acesso"], f"e a API não entrega nada ({st})")
    await shot(pg, "acesso-nao-pode")
    await closes(b, pg)


async def the_path(p, app):
    b, pg, fr = await at_home(p, app, ANA, "u-ana")
    send = lambda c: pg.evaluate("(c) => document.querySelector('iframe').contentWindow.postMessage({type: 'home-assistant/properties', route: {path: c}}, '*')", c)  # noqa: E731
    await send("/item/Bolo%20de%20Exemplo")
    await waits(fr, "() => { const l = document.querySelector('#wish li.found'); return l && l.dataset.k === 'bolo de exemplo'; }")
    check(await fr.evaluate("() => [...document.querySelectorAll('#wish li[data-k]')].map((l) => l.dataset.k)") == ["bolo de exemplo"], "o item de outra lista: a lista dele abre")
    await send("/item/Vela%20que%20saiu")
    await waits(fr, "() => document.getElementById('toast').textContent === 'Este item não está mais na lista.'")
    check(not pg.errors, f"sem erros na página {pg.errors}")
    await closes(b, pg)


async def main():
    ha = FakeHA()
    ha.users = HOME
    async with async_playwright() as p:
        with App(CFG, fetch=False, ha=ha, env={"OFERTAS_ALLOW_ALL": ""}) as app:  # como na casa: só o Ingress, que diz quem é
            await the_card(p, app)
            await who_cannot(p, app)
            await the_path(p, app)
    summary()


asyncio.run(main())
