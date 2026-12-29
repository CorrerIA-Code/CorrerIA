"""O banco na aba Dados: o Baixar banco (só de quem administra; o e2e_quem_administra confere que os outros não o veem) e o aviso de quando os dados
não passaram para o banco. A 390, 320 e 1280 px. Itens inventados."""
import json
import os
import shutil

from e2e_lib import OVERFLOW, SIZES, helpers, main

SIZES.update(c390=(390, 844, True))
AVISO = ("Os dados não mudaram de lugar\nNão consegui passar os dados para o banco. Nada se perdeu: o InventarIA continua com os arquivos de antes. "
         "Confira o espaço livre e reinicie o InventarIA.")
LINHAS = """() => [...document.querySelectorAll('#p-export li')].map((l) => { const b = l.querySelector('.btn').getBoundingClientRect();
    return [l.querySelector('b').textContent.trim(), [b.x, b.width, b.height].map(Math.round).join(' ')]; })"""


async def body(r, p):
    b = await r.browser(p)
    r.start(search=False)
    for tam, tema in (("c390", "dark"), ("estreito", "light"), ("pc", "light")):
        ctx, pg = await r.page(b, tam, tema)
        await r.open(pg, "#/config/dados", "#p-export")
        linhas = await pg.evaluate(LINHAS)
        r.eq([x[0] for x in linhas], ["Planilha (CSV)", "Dados completos (JSON)", "Tudo com fotos (ZIP)", "Banco de dados (SQLite)"], f"{tam}: as linhas do Exportar")
        r.eq(len({x[1] for x in linhas}), 1, f"{tam}: os quatro botões iguais e alinhados ({linhas})")
        r.eq(await pg.locator("#p-sem-banco").count(), 0, f"{tam}: passou, sem aviso")
        async with pg.expect_download() as dl:
            await pg.click('[data-act="export"][data-kind="db"]')
        d = await dl.value
        with open(await d.path(), "rb") as f:
            r.eq((d.suggested_filename.startswith("inventaria-"), d.suggested_filename[-3:], f.read(15)), (True, ".db", b"SQLite format 3"), f"{tam}: o Baixar banco ({d.suggested_filename})")
        r.check(await pg.evaluate(OVERFLOW), f"{tam}: sem rolagem para o lado")
        await pg.locator("#p-export").screenshot(path=r.shot_path(f"exportar-{tam}-{tema}"))
        await ctx.close()

    # os arquivos de antes que não passaram: o app segue com eles e avisa; ao reiniciar, passam
    raiz = r.app.root
    r.app.stop(clean=False)
    data = os.path.join(raiz, "data")
    os.unlink(os.path.join(data, "inventaria.db"))
    helpers.sem_copia_do_dia(raiz)
    helpers.write_file(os.path.join(data, "inventario.json"), json.dumps(helpers.fixture_data()))
    no_caminho = os.path.join(data, "inventaria.db.montando", "x")  # uma pasta no lugar do arquivo que o app monta
    os.makedirs(no_caminho)
    r.start(search=False, root=raiz)
    r.eq((r.data()["sem_banco"], len(r.data()["items"])), (True, 38), "a casa inteira, nos arquivos de antes")
    for tam, tema in (("c390", "light"), ("pc", "dark")):
        ctx, pg = await r.page(b, tam, tema)
        await r.open(pg, "#/config/dados", "#p-sem-banco")
        r.eq((await pg.inner_text("#p-sem-banco")).replace("\n\n", "\n"), AVISO, f"{tam}: o aviso")
        r.check(await pg.evaluate(OVERFLOW), f"{tam}: sem rolagem para o lado")
        await r.shot(pg, f"sem-banco-{tam}-{tema}")
        await ctx.close()
    r.app.stop(clean=False)
    shutil.rmtree(os.path.dirname(no_caminho))
    r.start(search=False, root=raiz)
    r.eq((r.data()["sem_banco"], len(r.data()["items"])), (False, 38), "reiniciado com o caminho livre, passou")
    await b.close()


main("banco", body)
