"""O banco na aba Dados: o Baixar banco de dados (só de quem administra; o e2e_who_is_admin confere que os outros não o veem) e o aviso de quando os dados
não passaram para o banco. A 390, 320 e 1280 px. Itens inventados."""
import json
import os
import shutil

from e2e_lib import OVERFLOW, SIZES, helpers, main

SIZES.update(c390=(390, 844, True))
NOTICE = ("Os dados não mudaram de lugar\nNão consegui atualizar onde os dados ficam guardados. Nada se perdeu. "
         "Confira o espaço livre e reinicie o InventarIA.")
ROWS = """() => [...document.querySelectorAll('#p-export li')].map((l) => { const b = l.querySelector('.btn').getBoundingClientRect();
    return [l.querySelector('b').textContent.trim(), [b.x, b.width, b.height].map(Math.round).join(' ')]; })"""


async def body(r, p):
    b = await r.browser(p)
    r.start(search=False)
    for size, theme_name in (("c390", "dark"), ("estreito", "light"), ("pc", "light")):
        ctx, pg = await r.page(b, size, theme_name)
        await r.open(pg, "#/config/dados", "#p-export")
        rows = await pg.evaluate(ROWS)
        r.eq([x[0] for x in rows], ["Planilha (CSV)", "Dados completos (JSON)", "Tudo com fotos (ZIP)", "Banco de dados (SQLite)"], f"{size}: as linhas do Exportar")
        r.eq(len({x[1] for x in rows}), 1, f"{size}: os quatro botões iguais e alinhados ({rows})")
        r.eq(await pg.locator("#p-sem-banco").count(), 0, f"{size}: passou, sem aviso")
        async with pg.expect_download() as dl:
            await pg.click('[data-act="export"][data-kind="db"]')
        d = await dl.value
        with open(await d.path(), "rb") as f:
            r.eq((d.suggested_filename.startswith("inventaria-"), d.suggested_filename[-3:], f.read(15)), (True, ".db", b"SQLite format 3"), f"{size}: o Baixar banco de dados ({d.suggested_filename})")
        r.check(await pg.evaluate(OVERFLOW), f"{size}: sem rolagem para o lado")
        await pg.locator("#p-export").screenshot(path=r.shot_path(f"exportar-{size}-{theme_name}"))
        await ctx.close()

    # os arquivos de antes que não passaram: o app segue com eles e avisa; ao reiniciar, passam
    root = r.app.root
    r.app.stop(clean=False)
    data = os.path.join(root, "data")
    os.unlink(os.path.join(data, "inventaria.db"))
    helpers.no_daily_copy(root)
    helpers.write_file(os.path.join(data, "inventario.json"), json.dumps(helpers.fixture_data()))
    on_the_way = os.path.join(data, "inventaria.db.montando", "x")  # uma pasta no lugar do arquivo que o app monta
    os.makedirs(on_the_way)
    r.start(search=False, root=root)
    r.eq((r.data()["sem_banco"], len(r.data()["items"])), (True, 38), "a casa inteira, nos arquivos de antes")
    for size, theme_name in (("c390", "light"), ("pc", "dark")):
        ctx, pg = await r.page(b, size, theme_name)
        await r.open(pg, "#/config/dados", "#p-sem-banco")
        r.eq((await pg.inner_text("#p-sem-banco")).replace("\n\n", "\n"), NOTICE, f"{size}: o aviso")
        r.check(await pg.evaluate(OVERFLOW), f"{size}: sem rolagem para o lado")
        await r.shot(pg, f"sem-banco-{size}-{theme_name}")
        await ctx.close()
    r.app.stop(clean=False)
    shutil.rmtree(os.path.dirname(on_the_way))
    r.start(search=False, root=root)
    r.eq((r.data()["sem_banco"], len(r.data()["items"])), (False, 38), "reiniciado com o caminho livre, passou")
    await b.close()


main("banco", body)
