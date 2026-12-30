"""Só quem administra o Home Assistant importa, restaura e apaga tudo. Quem não administra não vê o Importar, as Versões anteriores, o Começar do
zero, o Ver backups nem o Importar backup do Vamos começar; o Criar backup, sozinho, fica como os outros botões da aba; o aviso dos dados que não
abriram diz a quem pedir. Quem administra, e quando o app não sabe quem é, vê tudo; aí o servidor confere, e a tela mostra a frase dele, sem mudar
nada. O Home Assistant e o app ficam na mesma origem (http://ha.test), como no Ingress. Casa, pessoas e itens inventados."""
import json
import os
import shutil

from e2e_lib import SIZES, FakeHA, helpers, main

SIZES.update(c390=(390, 844, True), t1000=(1000, 800, False))
ANA, BETO = {"id": "u-ana", "is_admin": True}, {"id": "u-beto", "is_admin": False}
ALL = ["p-export", "p-backup", "p-tables", "p-apagados", "p-import", "p-history", "p-where", "p-zero"]
SO = "Só quem administra "
DID_NOT_OPEN = "Não consegui abrir os dados guardados. Nada foi apagado. "
RESTORE_PROMPT, ASKS = "Restaure um backup ou importe um arquivo.", "Quem administra pode restaurar uma versão."
DATA = """() => { const v = (e) => !!(e && e.getClientRects().length), t = (e) => e.textContent.replace(/\\s+/g, ' ').trim(), c = document.querySelector('[data-act="backup-create"]'), s = c.closest('section'), e = getComputedStyle(s),
    p = parseFloat(e.paddingLeft) + parseFloat(e.borderLeftWidth), r = c.getBoundingClientRect(), k = s.getBoundingClientRect(), nao = document.querySelector('#p-nao-abriu');
  return { cartoes: [...document.querySelectorAll('#mp > section')].filter(v).map((x) => x.id), bk: [...s.querySelectorAll('.sec-action .btn')].map(t), texto: document.querySelector('#mp').innerText,
    largura: Math.round(r.width), dentro: Math.round(k.width - 2 * p), direita: Math.round(k.right - p - r.right), aviso: nao ? [...nao.querySelectorAll('p')].map(t) : [], sobra: document.documentElement.scrollWidth - innerWidth }; }"""
NOW = """() => { const t = (e) => e.textContent.replace(/\\s+/g, ' ').trim(), c = document.querySelector('#home-dados'), w = document.querySelector('.welcome');
  const f = c && c.getBoundingClientRect(), u = c && [...c.children].at(-1).getBoundingClientRect();
  return { texto: c ? t(c.querySelector('.lead')) : '', botoes: c ? [...c.querySelectorAll('.btn')].map(t) : [], embaixo: c ? Math.round(f.bottom - u.bottom) : 0,
    convite: w ? t(w.querySelector('.welcome-text > p')) : '', comecar: w ? [...w.querySelectorAll('.intro-acts .btn')].map(t) : [], sobra: document.documentElement.scrollWidth - innerWidth }; }"""


async def at_home(r, b, size, theme_name, user_id, who, hash_="#/", waits="#view section"):
    """O InventarIA dentro do Home Assistant: usuario é o hass.user da página em volta; quem, a pessoa que o Ingress diz ao servidor."""
    ctx, pg = await r.page(b, size, theme_name)
    back = f"""<!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"></head><body style="margin:0"><home-assistant></home-assistant><iframe src="/app/{hash_}" style="position:fixed;inset:0;width:100%;height:100%;border:0"></iframe>
<script>document.querySelector("home-assistant").hass = {{ themes: {{ darkMode: {json.dumps(theme_name == "dark")} }}, user: {json.dumps(user_id)} }};</script></body></html>"""

    async def serve(route):
        url = route.request.url
        if url.rstrip("/") == "http://ha.test":
            await route.fulfill(body=back, content_type="text/html")
        elif url.startswith("http://ha.test/app/"):
            res = await route.fetch(url=r.base.rstrip("/") + "/" + url[len("http://ha.test/app/"):], headers={**route.request.headers, "x-remote-user-id": who})
            await route.fulfill(response=res)
        else:
            await route.fulfill(status=404, body="")

    await ctx.route("http://ha.test/**", serve)
    await pg.goto("http://ha.test/")
    fr = pg.frames[1]
    await fr.wait_for_selector(waits, timeout=15000)
    await pg.wait_for_timeout(250)
    return ctx, pg, fr


async def closes(ctx):
    await ctx.unroute_all(behavior="ignoreErrors")  # um pedido que ainda estava no ar não derruba o teste
    await ctx.close()


async def the_cards(r, b):
    for size, theme_name in (("estreito", "light"), ("c390", "dark"), ("t1000", "dark"), ("pc", "light")):
        for user_id, owner in ((BETO, False), (ANA, True), (None, True)):
            if user_id is None and size != "c390":
                continue
            who = f"[{size}] " + ("quem administra" if user_id and owner else "sem saber quem é" if owner else "quem não administra")
            ctx, pg, fr = await at_home(r, b, size, theme_name, user_id, (user_id or ANA)["id"], "#/config/dados", '[data-act="backup-create"]')
            d = await fr.evaluate(DATA)
            r.eq(d["cartoes"], ALL if owner else ["p-export", "p-backup", "p-tables", "p-apagados", "p-where"], f"{who}: os cartões")
            r.eq([d["bk"], max(d["sobra"], 0)], [["Criar backup", "Ver backups"] if owner else ["Criar backup"], 0], f"{who}: os botões do Backup")
            r.eq("Baixar banco de dados" in d["texto"], owner, f"{who}: o Baixar banco de dados (1.245.0) só para quem administra")
            if not owner:
                r.eq([t for t in ("Importar", "Versões anteriores", "Ver versões", "Começar do zero", "Apagar tudo", "Ver backups") if t in d["texto"]], [], f"{who}: nada na aba fala do que a pessoa não vê")
                r.eq([d["largura"], d["direita"]], [min(280, d["dentro"]) if size in ("t1000", "pc") else d["dentro"], 0], f"{who}: o Criar backup sozinho, como os outros botões")
                await r.shot(pg, f"dados-{size}")
            await closes(ctx)


async def the_server_refuses(r, b):
    """Sem saber quem é, os botões aparecem; o servidor diz não, e a tela mostra a frase dele, sem mudar nada."""
    new_one = {"rooms": [{"id": "r", "name": "Só um"}], "items": [{"id": "i", "room": "r", "name": "Item de exemplo"}]}
    file = {"name": "casa.json", "mimeType": "application/json", "buffer": json.dumps(new_one).encode()}
    ctx, pg, fr = await at_home(r, b, "c390", "light", None, "u-beto", "#/config/dados", '[data-act="backup-create"]')

    async def sentence():
        await fr.wait_for_selector("#toasts .err .tmsg")
        txt = await fr.inner_text("#toasts .err .tmsg")
        await fr.evaluate("document.querySelectorAll('#toasts > *').forEach((x) => x.remove())")
        return txt

    await fr.set_input_files("#pick-import", file)
    r.eq(await sentence(), SO + "importa dados.", "o Importar: a frase do servidor")
    await fr.wait_for_selector("dialog[open]", state="detached")
    await fr.click('[data-act="erase-all"]')
    await fr.click('dialog[aria-label="Apagar tudo?"] [data-r="1"]')
    r.eq(await sentence(), SO + "apaga tudo.", "o Apagar tudo")
    for act, item_list, title in (("versions", "[data-ver='0']", "Restaurar esta versão?"), ("backups", "[data-bk='0']", "Restaurar este backup?")):
        await fr.click(f'#mp [data-act="{act}"]')
        await fr.click(item_list)
        await fr.click(f'dialog[aria-label="{title}"] [data-r="1"]')
        r.eq(await sentence(), SO + "restaura uma cópia.", title)
        await fr.click("dialog[open] [data-x]")
        await fr.wait_for_selector("dialog[open]", state="detached")
    r.eq((len(r.data()["items"]), len(r.data()["rooms"])), (39, 6), "e a casa continua a mesma")
    await closes(ctx)
    ctx, _pg, fr = await at_home(r, b, "c390", "light", ANA, "u-ana", "#/config/dados", '[data-act="backup-create"]')
    await fr.set_input_files("#pick-import", file)
    await fr.click('dialog[aria-label="Trocar o inventário atual?"] [data-r="1"]')
    await fr.wait_for_selector("#toasts .toast:has-text('Inventário importado')")
    r.eq((len(r.data()["items"]), len(r.data()["rooms"])), (1, 1), "quem administra importa")
    await closes(ctx)


async def the_keys(r, b):
    """As chaves da casa. Quem não administra vê o estado, o Testar e onde o SerpApi é usado, sem o campo, o Salvar e o Apagar."""
    view = """() => Object.fromEntries(['vision', 'serpapi', 'si5'].map((k) => { const s = document.querySelector(`[data-slot="${k}-panel"]`), t = (e) => e.textContent.replace(/\\s+/g, ' ').trim();
      return [k, [t(s.querySelector('.api-st')), s.querySelectorAll('input[type=password]').length, [...s.querySelectorAll('.btn')].map(t), [...s.querySelectorAll('.help')].filter((e) => !e.closest('.field:has(#vis-limit)')).map(t), s.querySelectorAll('[data-input], #vis-limit').length]]; }))"""
    hint, all_items = SO + "muda as chaves e as contas da casa.", ["Salvar e testar", "Testar", "Apagar"]
    r.api("PUT", "api/integracoes", {"vision": {"key": "vision-de-teste"}, "serpapi": {"key": "serp-de-teste"}})
    for size, theme_name in (("estreito", "light"), ("c390", "dark"), ("pc", "light")):
        for user_id in (BETO, ANA):
            owner = user_id["is_admin"]
            ctx, pg, fr = await at_home(r, b, size, theme_name, user_id, user_id["id"], "#/config/integracoes", "#si5-st")
            v = await fr.evaluate(view)
            r.eq(v["vision"], ["Ligado · usado como pista para a IA nas fotos.", int(owner), all_items if owner else ["Testar"], [] if owner else [hint], int(owner)], f"[{size}] a chave guardada e o limite do mês, administra {owner}")
            r.eq(v["serpapi"][1:], [int(owner), all_items if owner else ["Testar"], [] if owner else [hint], 2], f"[{size}] o SerpApi, com as duas opções, administra {owner}")
            r.eq(v["si5"], ["Desligado.", int(owner), all_items[:2] if owner else [], [] if owner else [hint], 0], f"[{size}] sem chave, administra {owner}")
            r.check(await fr.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"[{size}] nada sobra para o lado, administra {owner}")
            await fr.locator('[data-slot="serpapi-panel"]').scroll_into_view_if_needed()
            await r.shot(pg, f"chaves-{size}-{user_id['id']}")
            if size == "c390" and not owner:  # a opção de todos não leva a chave junto: o servidor aceita
                async with pg.expect_response(lambda x: x.url.endswith("api/integracoes") and x.request.method == "PUT") as resp:
                    await fr.evaluate("""() => { const c = document.querySelector('[data-input="serp-fotos"]'); c.checked = false; c.dispatchEvent(new Event('change', { bubbles: true })); }""")
                x = await resp.value
                r.eq([x.status, x.request.post_data_json], [200, {"serpapi": {"fotos": False}}], "quem não administra desliga as Fotos da internet")
            await closes(ctx)
    # sem saber quem é, os botões aparecem, e o servidor diz não
    ctx, pg, fr = await at_home(r, b, "c390", "light", None, "u-beto", "#/config/integracoes", '[data-api-act="vis-del"]')
    await fr.click('[data-api-act="vis-del"]')
    await fr.wait_for_selector("#toasts .tmsg")
    r.eq(await fr.inner_text("#toasts .tmsg"), hint, "o Apagar: a frase do servidor")
    r.check(r.api("GET", "api/integracoes")["vision"]["tem_chave"], "e a chave continua")
    await closes(ctx)
    r.api("PUT", "api/integracoes", {"vision": None, "serpapi": None})


async def the_now(r, b, ha):
    r.app.stop()
    r.start(seed=False, search=False, ha=ha)  # a casa nova: o Vamos começar
    for user_id in (BETO, ANA):
        owner = user_id["is_admin"]
        for size in ("estreito", "pc"):
            ctx, pg, fr = await at_home(r, b, size, "light", user_id, user_id["id"], "#/", ".welcome")
            v = await fr.evaluate(NOW)
            r.eq([v["convite"], v["comecar"], max(v["sobra"], 0)], ["Crie o primeiro cômodo." + (" Se você já tem um backup, importe." if owner else ""), ["Criar o primeiro cômodo"] + (["Importar backup"] if owner else []), 0],
                 f"[{size}] Vamos começar, administra {owner}")
            await r.shot(pg, f"comecar-{size}-{user_id['id']}")
            await closes(ctx)
    # o arquivo dos dados estragado: com uma versão boa, o app volta a ela
    r.app.stop()
    r.start(search=False, ha=ha)
    r.api("POST", "api/items", {"room": "sala", "name": "Luminária de mesa"})
    root = r.app.root
    for with_version in (True, False):
        r.app.stop(clean=False)
        if not with_version:
            shutil.rmtree(os.path.join(root, "data", "history"))
            helpers.no_daily_copy(root)
            helpers.one_bad_item(root)
        else:
            helpers.write_file(os.path.join(root, "data", "inventaria.db"), '{"rooms": [{"id": "sala", "name": "Sala de es')
        r.start(search=False, ha=ha, root=root)
        for user_id in (BETO, ANA):
            owner = user_id["is_admin"]
            for size, theme_name in (("c390", "dark"), ("pc", "light")):
                ctx, pg, fr = await at_home(r, b, size, theme_name, user_id, user_id["id"], "#/", "#home-dados")
                v = await fr.evaluate(NOW)
                if with_version:
                    r.check("Voltei à versão de" in v["texto"], f"[{size}] voltou a uma versão ({v['texto']})")
                    r.eq(v["botoes"], (["Ver versões"] if owner else []) + ["Entendi"], f"[{size}] voltou a uma versão, administra {owner}: os botões")
                else:
                    r.eq([v["texto"], v["botoes"]], [DID_NOT_OPEN + (RESTORE_PROMPT if owner else ASKS), ["Ver backups"] if owner else []], f"[{size}] não abriram, administra {owner}")
                r.check(14 <= v["embaixo"] <= 34 and v["sobra"] <= 0, f"[{size}] o cartão com o respiro de baixo ({v['embaixo']} px)")
                await r.shot(pg, f"{'voltou' if with_version else 'nao-abriu'}-{size}-{user_id['id']}")
                await closes(ctx)
    for user_id in (BETO, ANA):
        ctx, pg, fr = await at_home(r, b, "c390", "dark", user_id, user_id["id"], "#/config/dados", '[data-act="backup-create"]')
        d = await fr.evaluate(DATA)
        r.eq([d["aviso"], d["cartoes"]], [[DID_NOT_OPEN + (RESTORE_PROMPT if user_id["is_admin"] else ASKS), "Até lá, o Exportar e o Criar backup ficam desligados, para não guardar uma cópia vazia."],
                                          ["p-nao-abriu"] + (ALL if user_id["is_admin"] else ["p-export", "p-backup", "p-tables", "p-apagados", "p-where"])], f"a aba Dados sem abrir, administra {user_id['is_admin']}")
        await fr.click(".tab-add")
        await fr.wait_for_selector("#toasts .err .tmsg")
        r.eq(await fr.inner_text("#toasts .err .tmsg"), DID_NOT_OPEN + (RESTORE_PROMPT if user_id["is_admin"] else ASKS), "e o Adicionar diz a mesma frase")
        await closes(ctx)


async def body(r, p):
    ha = FakeHA()
    r.start(search=False, ha=ha)
    r.api("POST", "api/items", {"room": "sala", "name": "Luminária"})  # a primeira mudança guarda a versão de antes
    r.api("POST", "api/backups", {})
    b = await r.browser(p)
    await the_cards(r, b)
    await the_keys(r, b)
    await the_server_refuses(r, b)
    await the_now(r, b, ha)
    await b.close()
    ha.stop()


main("quem_administra", body)
