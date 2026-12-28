"""Mais › Configurações › Opções › Quem abre este app: todos ou só alguns, quem administra sempre, cada toque com o Desfazer, e a página de quem não
pode abrir. Dados inventados."""
import e2e_lib
from e2e_lib import CONTRASTE, OVERFLOW, FakeHA, main

e2e_lib.SIZES.setdefault("cel390", (390, 844, True))
NOMES = "[...document.querySelectorAll('#p-acesso .quem-p')].map(b => [b.innerText.trim(), b.getAttribute('aria-pressed'), b.disabled])"
LADO = """(() => { const g = document.querySelector('#p-acesso .quem').getBoundingClientRect(), m = {};
  document.querySelectorAll('#p-acesso .quem-p').forEach(b => { const r = b.getBoundingClientRect(); m[Math.round(r.top)] = Math.max(m[Math.round(r.top)] || 0, r.right); });
  return Object.values(m).every(d => Math.abs(d - g.right) < 1.5); })()"""


async def body(r, p):
    ha = FakeHA()
    ha.users.append({"id": "u-tablet", "name": "Tablet da sala", "is_owner": False, "group_ids": ["system-users"]})
    r.start(search=False, ha=ha)
    b = await r.browser(p)
    for tam, tema in (("cel390", "dark"), ("estreito", "light"), ("pc", "light")):
        r.api("POST", "/api/acesso", {"todos": True, "quem": []})
        ctx, pg = await r.page(b, tam, tema, accent="ouro", user_id="u-ana")
        await r.open(pg, "#/config/opcoes", "#p-acesso .seg")
        r.eq(await pg.evaluate("[...document.querySelectorAll('#p-acesso .seg button')].map(b => [b.innerText.trim(), b.getAttribute('aria-pressed')])"), [["Todos da casa", "true"], ["Só alguns", "false"]], f"{tam}: como nasce no teste")
        await pg.click('#p-acesso [data-act="acesso-todos"][data-v=""]')
        await pg.wait_for_selector("#p-acesso .quem-p")
        r.eq(await pg.evaluate(NOMES), [["Ana", "true", True], ["Beto", "false", False], ["Tablet da sala", "false", False]], f"{tam}: quem administra sempre")
        await pg.click('#p-acesso [data-id="u-beto"]')
        await pg.wait_for_selector('#p-acesso [data-id="u-beto"][aria-pressed="true"]')
        await pg.locator(".toast", has_text="Beto abre o InventarIA").locator("button", has_text="Desfazer").click()
        await pg.wait_for_selector('#p-acesso [data-id="u-beto"][aria-pressed="false"]')
        await pg.wait_for_timeout(500)
        r.check(await pg.evaluate(LADO), f"{tam}: os nomes vão até a borda")
        r.check(await pg.evaluate(OVERFLOW), f"{tam}: nada passa da largura")
        r.check(min(await pg.evaluate(CONTRASTE, ["#p-acesso .quem-p", "#p-acesso .help", "#p-acesso .seg button"])) >= 4.5, f"{tam}: contraste")
        await pg.locator("#p-acesso").scroll_into_view_if_needed()
        await r.shot(pg, f"acesso-{tam}-{tema}")
        await ctx.close()
    ctx, pg = await r.page(b, "cel390", "dark", user_id="u-beto")
    await pg.goto(r.base)
    r.eq((await pg.inner_text("main")).split("\n")[0], "InventarIA", "quem não pode: só o nome do app e o aviso")
    r.check("Este app não está liberado para você." in await pg.inner_text("main"), "a frase")
    await r.shot(pg, "nao-pode")
    await ctx.close()


if __name__ == "__main__":
    main("acesso", body)
