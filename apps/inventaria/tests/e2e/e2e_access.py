"""Mais › Configurações › Opções › Quem abre este app: todos ou só alguns, quem administra sempre, cada toque com o Desfazer, e a página de quem não
pode abrir. Dados inventados."""
from e2e_lib import CONTRAST, OVERFLOW, SIZES, FakeHA, main

SIZES.setdefault("cel390", (390, 844, True))
NAMES = "[...document.querySelectorAll('#p-acesso .who-p')].map(b => [b.innerText.trim(), b.getAttribute('aria-pressed'), b.disabled])"
SIDE = """(() => { const g = document.querySelector('#p-acesso .who').getBoundingClientRect(), m = {};
  document.querySelectorAll('#p-acesso .who-p').forEach(b => { const r = b.getBoundingClientRect(); m[Math.round(r.top)] = Math.max(m[Math.round(r.top)] || 0, r.right); });
  return Object.values(m).every(d => Math.abs(d - g.right) < 1.5); })()"""


async def body(r, p):
    ha = FakeHA()
    ha.users.append({"id": "u-tablet", "name": "Tablet da sala", "is_owner": False, "group_ids": ["system-users"]})
    r.start(search=False, ha=ha)
    b = await r.browser(p)
    for size, theme_name in (("cel390", "dark"), ("estreito", "light"), ("pc", "light")):
        r.api("POST", "/api/acesso", {"todos": True, "quem": []})
        ctx, pg = await r.page(b, size, theme_name, accent="ouro", user_id="u-ana")
        await r.open(pg, "#/config/opcoes", "#p-acesso .seg")
        r.eq(await pg.evaluate("[...document.querySelectorAll('#p-acesso .seg button')].map(b => [b.innerText.trim(), b.getAttribute('aria-pressed')])"), [["Todos da casa", "true"], ["Só alguns", "false"]], f"{size}: como nasce no teste")
        await pg.click('#p-acesso [data-act="acesso-todos"][data-v=""]')
        await pg.wait_for_selector("#p-acesso .who-p")
        r.eq(await pg.evaluate(NAMES), [["Ana", "true", True], ["Beto", "false", False], ["Tablet da sala", "false", False]], f"{size}: quem administra sempre")
        await pg.click('#p-acesso [data-id="u-beto"]')
        await pg.wait_for_selector('#p-acesso [data-id="u-beto"][aria-pressed="true"]')
        await pg.locator(".toast", has_text="Beto abre o InventarIA").locator("button", has_text="Desfazer").click()
        await pg.wait_for_selector('#p-acesso [data-id="u-beto"][aria-pressed="false"]')
        await pg.locator(".toast", has_text="Desfeito").wait_for()
        for state in ("true", "false"):  # dois toques seguidos em pessoas diferentes valem os dois, também no servidor
            await pg.evaluate("['u-beto', 'u-tablet'].forEach(id => document.querySelector(`#p-acesso [data-id=\"${id}\"]`).click())")
            ok = await pg.evaluate("""async open => { for (let i = 0; i < 60; i++) { const r = await (await fetch('api/acesso', { cache: 'no-store' })).json();
                if (r.logins.filter(u => !u.admin).every(u => String(u.pode) === open)) return true; await new Promise(f => setTimeout(f, 50)); } return false; }""", state)
            r.check(ok and await pg.locator(f'#p-acesso .who-p:not([disabled])[aria-pressed="{state}"]').count() == 2, f"{size}: os dois toques valem ({state})")
        await pg.wait_for_timeout(500)
        r.check(await pg.evaluate(SIDE), f"{size}: os nomes vão até a borda")
        r.check(await pg.evaluate(OVERFLOW), f"{size}: nada passa da largura")
        r.check(min(await pg.evaluate(CONTRAST, ["#p-acesso .who-p", "#p-acesso .help", "#p-acesso .seg button"])) >= 4.5, f"{size}: contraste")
        await pg.locator("#p-acesso").scroll_into_view_if_needed()
        await r.shot(pg, f"acesso-{size}-{theme_name}")
        await ctx.close()
    ctx, pg = await r.page(b, "cel390", "dark", user_id="u-beto")
    await pg.goto(r.base)
    r.eq((await pg.inner_text("main")).split("\n")[0], "InventarIA", "quem não pode: só o nome do app e o aviso")
    r.check("Este módulo não está liberado para você." in await pg.inner_text("main"), "a frase")
    await r.shot(pg, "nao-pode")
    await ctx.close()


if __name__ == "__main__":
    main("acesso", body)
