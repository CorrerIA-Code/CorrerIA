"""O arquivo dos dados estragado, na tela. Com uma versão boa, o app volta sozinho a ela e o Agora avisa no alto, até alguém da casa tocar em Entendi
(vale para todos os aparelhos). Sem nenhuma, nada é gravado por cima: as telas dos dados mostram só o cartão, com o Ver backups; o Exportar e o
Criar backup ficam desligados, com o porquê em cima; o Adicionar diz a frase em vez de abrir; importar resolve. A 390, 320, 1000 e 1280 px, no
claro e no escuro. Itens e valores inventados."""
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import support as helpers  # noqa: E402

from e2e_lib import OVERFLOW, SIZES, main  # noqa: E402

SIZES.update(c390=(390, 844, True), t1000=(1000, 800, False))
WAYS = (("c390", "dark"), ("estreito", "light"), ("t1000", "dark"), ("pc", "light"))
SENTENCE = "Não consegui abrir os dados guardados. Nada foi apagado. Restaure um backup ou importe um arquivo."
# o cartão do aviso: onde está, o que diz, os botões (nome, x, largura, altura) e o que passa da borda dele
CARD_ITEM = """(s) => { const c = document.querySelector(s); if (!c) return null; const f = c.getBoundingClientRect(), t = (e) => e.textContent.replace(/\\s+/g, ' ').trim();
  return { primeiro: c === document.querySelector('#view section, #view .hero, #mp > *'), titulo: t(c.querySelector('h2')), textos: [...c.querySelectorAll('p')].map(t),
    botoes: [...c.querySelectorAll('.btn')].map((b) => { const r = b.getBoundingClientRect(); return [t(b), Math.round(r.x - f.x), Math.round(r.width), Math.round(r.height)]; }), largura: Math.round(f.width),
    fora: [...c.querySelectorAll('button, p, h2')].filter((e) => { const r = e.getBoundingClientRect(); return r.right > f.right + 1 || e.scrollWidth > e.clientWidth + 1; }).map(t) }; }"""


async def body(r, p):
    b = await r.browser(p)

    def spoils(root):
        helpers.write_file(os.path.join(root, "data", "inventaria.db"), '{"rooms": [{"id": "sala", "name": "Sala de es')

    async def buttons_of(card, size, names):
        r.eq([x[0] for x in card["botoes"]], names, f"{size}: os botões do aviso")
        r.check(not card["fora"], f"{size}: nada cortado no aviso ({card['fora']})")
        wid = {x[2] for x in card["botoes"]}
        r.check(len(wid) == 1 and all(x[3] == 50 for x in card["botoes"]), f"{size}: os botões do mesmo tamanho ({card['botoes']})")
        if size in ("c390", "estreito"):  # no celular, na largura do cartão
            x0, xn = card["botoes"][0], card["botoes"][-1]
            r.check(abs(x0[1] - (card["largura"] - xn[1] - xn[2])) <= 1 and x0[1] <= 20, f"{size}: de uma borda à outra ({card['botoes']}, {card['largura']})")

    # 1. há uma versão boa: o app volta a ela e avisa
    r.start(search=False)
    r.api("POST", "api/items", {"room": "sala", "name": "Luminária de mesa"})  # a primeira mudança guarda a versão de antes
    root = r.app.root
    r.app.stop(clean=False)
    spoils(root)
    r.start(search=False, root=root)
    version = r.api("GET", "api/history")["history"][0]["date"]
    day = f"{version[8:10]}/{version[5:7]}/{version[:4]}, {version[11:16]}"
    for size, theme_name in WAYS:
        ctx, pg = await r.page(b, size, theme_name)
        await r.open(pg)
        c = await pg.evaluate(CARD_ITEM, "#home-dados")
        r.eq((c["primeiro"], c["titulo"], c["textos"]), (True, "Os dados não abriram", [f"O arquivo dos dados estragou. Voltei à versão de {day}. O que mudou depois dela se perdeu."]), f"{size}: o aviso no alto do Agora")
        await buttons_of(c, size, ["Ver versões", "Entendi"])
        r.check(await pg.evaluate(OVERFLOW), f"{size}: sem rolagem para o lado")
        r.eq(await pg.locator("#home-comodos .rrow").count(), 6, f"{size}: a casa da versão continua embaixo")
        await r.shot(pg, f"voltou-{size}-{theme_name}")
        await pg.click('#home-dados [data-act="versions"]')
        await pg.wait_for_selector('dialog [data-slot="versions"] li')
        r.check("38 itens" in await pg.inner_text('dialog [data-slot="versions"] li >> nth=0'), f"{size}: o Ver versões abre a lista")
        await ctx.close()
    # o Entendi de um aparelho tira o aviso dos outros
    (ctx, pg), (ctx2, other) = await r.page(b, "c390"), await r.page(b, "pc")
    await r.open(pg)
    await r.open(other)
    await pg.click('[data-act="dados-entendi"]')
    await pg.wait_for_selector("#home-dados", state="detached")
    r.eq(r.data()["voltou"], "", "o Entendi fica gravado para a casa")
    await other.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    await other.wait_for_selector("#home-dados", state="detached", timeout=10000)
    r.check(await other.locator("#home-comodos").count() == 1, "no outro aparelho o aviso saiu e o Agora continua")
    await ctx.close()
    await ctx2.close()

    # 2. nenhuma versão boa: nada é gravado por cima
    r.app.stop(clean=False)
    r.start(search=False, root=root)
    r.api("PUT", "api/settings", {"consumiveis": True, "bens": True})
    r.app.stop(clean=False)
    shutil.rmtree(os.path.join(root, "data", "history"))
    helpers.no_daily_copy(root)
    bad = helpers.one_bad_item(root)
    r.start(search=False, root=root)
    for size, theme_name in WAYS:
        ctx, pg = await r.page(b, size, theme_name)
        await r.open(pg, "#/", "#home-dados")
        c = await pg.evaluate(CARD_ITEM, "#home-dados")
        r.eq((c["titulo"], c["textos"]), ("Os dados não abriram", [SENTENCE]), f"{size}: o aviso, sem prometer o que não há")
        await buttons_of(c, size, ["Ver backups"])
        r.eq(await pg.evaluate("[document.querySelectorAll('#view > *').length, document.querySelectorAll('.side-badge, #tabbar .badge').length]"), [1, 0], f"{size}: só o aviso, sem o convite de casa nova nem o número")
        await r.shot(pg, f"nao-abriu-{size}-{theme_name}")
        # o Adicionar diz por que não abre
        await pg.click(".tab-add" if size in ("c390", "estreito") else '.top-actions [data-act="add-menu"]')
        await pg.wait_for_selector("#toasts .err")
        r.eq((await pg.inner_text("#toasts .err .tmsg"), await pg.locator("dialog[open]").count()), (SENTENCE, 0), f"{size}: o Adicionar diz a frase e não abre a janela")
        # a aba Dados: o porquê em cima, e o que guardaria a casa vazia desligado
        await r.open(pg, "#/config/dados", '[data-act="backup-create"]')
        c = await pg.evaluate(CARD_ITEM, "#p-nao-abriu")
        r.eq((c["primeiro"], c["titulo"], c["textos"]), (True, "Os dados não abriram", [SENTENCE, "Até lá, o Exportar e o Criar backup ficam desligados, para não guardar uma cópia vazia."]), f"{size}: o aviso no alto da aba Dados")
        r.check(not c["fora"] and await pg.evaluate(OVERFLOW), f"{size}: a aba Dados inteira na tela ({c['fora']})")
        r.eq(await pg.evaluate("""[...document.querySelectorAll('#mp [data-act]')].filter((e) => e.matches('.btn')).map((e) => [e.dataset.act, e.disabled])"""),
             [["export", True], ["export", True], ["export", True], ["export", True], ["backup-create", True], ["backups", False], ["tables-refresh", False], ["apagados", False], ["import-file", False], ["versions", False], ["erase-all", False]], f"{size}: o que fica desligado")
        # O Ver apagados diz a frase (o que volta não teria onde entrar)
        await pg.wait_for_selector("#toasts .err", state="detached")
        await pg.click('[data-act="apagados"]')
        await pg.wait_for_selector("#toasts .err")
        r.eq((await pg.inner_text("#toasts .err .tmsg"), await pg.locator("dialog[open]").count()), (SENTENCE, 0), f"{size}: o Ver apagados também")
        await r.shot(pg, f"dados-{size}-{theme_name}", full_page=True)
        await pg.click('[data-act="backups"]')
        await pg.wait_for_selector('[data-slot="bks"]:has-text("Nenhum")')
        r.eq(await pg.inner_text('[data-slot="bks"]'), "Nenhum backup. Importe um arquivo em Mais › Configurações › Dados.", f"{size}: sem backup, o próximo passo é o que existe")
        await ctx.close()
    # as outras telas: só o aviso onde há dados; o Mais, as Configurações e o Sobre como sempre
    ctx, pg = await r.page(b, "pc")
    for h in ("#/buscar", "#/itens", "#/bens", "#/consumiveis", "#/amados", "#/vendas", "#/comodos", "#/c/sala", "#/graficos", "#/relatorio", "#/categorias", "#/pesquisas"):
        await r.open(pg, h, "#home-dados")
        r.eq(await pg.evaluate("document.querySelectorAll('#view > *').length"), 1, f"{h}: só o aviso")
    for h, s in (("#/mais", ".menu-list"), ("#/config", ".more-tabs"), ("#/sobre", ".about")):
        await r.open(pg, h, s)
        r.eq(await pg.locator("#home-dados").count(), 0, f"{h}: abre como sempre")
    await r.open(pg, "#/i/sal-001", "#home-dados")
    r.eq((await pg.locator("#toasts .toast").count(), await pg.evaluate("location.hash")), (0, "#/"), "o link de um item não diz que ele não existe mais")
    # o Conversar e o Falar também não veem uma casa vazia
    st, _, out = r.app.post("api/chat", {"messages": [{"role": "user", "text": "O que tem na sala?"}]})
    r.check(st == 409 and out["error"].startswith("Não consegui abrir os dados guardados"), f"a Conversa não responde por uma casa vazia ({st}, {out})")
    r.check(helpers.database_items(root) == bad, "o que estragou continua como estava")
    # importar resolve, sem perguntar se troca o que não abriu
    await r.open(pg, "#/config/dados", '[data-act="import-file"]')
    await pg.set_input_files("#pick-import", {"name": "casa.json", "mimeType": "application/json", "buffer": json.dumps(helpers.fixture_data()).encode()})
    await pg.wait_for_selector("#p-nao-abriu", state="detached", timeout=20000)
    r.eq(await pg.evaluate("[...document.querySelectorAll('#p-export .btn')].some((e) => e.disabled)"), False, "importado: o Exportar volta")
    r.eq((r.data()["nao_abriu"], len(r.data()["items"])), (False, 38), "e a casa volta inteira")
    r.check(any(re.fullmatch(r"inventaria\.db\.corrompido-\d{8}-\d{6}", n) for n in os.listdir(os.path.join(root, "data"))), "a cópia do arquivo estragado fica ao lado")
    await b.close()


main("dados_estragados", body)
