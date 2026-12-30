"""IN-R02 (o consumível que acabou, ou está acabando, resolvido direto no Agora): cada linha do cartão Consumíveis acabando é a linha da tela
Consumíveis, com os mesmos botões na mesma ordem, e as duas ganham o **Comprei hoje**: a mesma duração, contada de hoje, com o Desfazer. No
celular os botões ficam embaixo e o nome sai inteiro. A linha do Agora fica no lugar enquanto a pessoa toca no − e no +, e o foco do teclado fica
no botão. O EconomIA é de mentira; itens e datas inventados."""
import json
import os
import sys
import tempfile
import threading
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "integration"))
from test_economia import KEY, FakeEconomia  # noqa: E402  o mesmo EconomIA de mentira dos testes do servidor

from e2e_lib import CONTRAST, OVERFLOW, SIZES, main  # noqa: E402

SIZES.update(c360=(360, 780, True), c375=(375, 812, True), c390=(390, 844, True), t1000=(1000, 800, False))
FILTER, CREAM, BATTERIES, SOAP = "Filtro de água da geladeira", "Creme de barbear para o rosto e o pescoço da casa inteira", "Pilhas do controle", "Sabão em pó"
# os botões à vista da linha de um item: a ação, o nome, a classe e o ícone
BUTTONS = """([raiz, id]) => { const li = [...document.querySelectorAll(raiz + ' li')].find((l) => l.querySelector(`a.irow[href="#/i/${id}"]`));
  return [...li.querySelectorAll('.iv-btn, .iacts .ia-b')].filter((b) => b.offsetParent).map((b) => [b.dataset.act, b.getAttribute('aria-label') || b.title || '', [...b.classList].sort().join(' '), b.querySelector('use')?.getAttribute('href') || '']); }"""
# cada linha: os botões numa linha só, embaixo do nome e do código, dentro da linha, com a altura do dedo; o nome inteiro
ROWS = """(raiz) => [...document.querySelectorAll(raiz + ' li.ia-li')].map((li) => { const R = (e) => e.getBoundingClientRect(), nm = li.querySelector('.nm'), bs = [...li.querySelectorAll('.iacts .ia-b')].filter((b) => b.offsetParent).map(R), c = R(li);
  return { nome: nm.textContent.trim(), larg: Math.round(R(nm).width), inteiro: nm.scrollHeight <= nm.clientHeight + 1 && nm.scrollWidth <= nm.clientWidth + 1 && getComputedStyle(nm).webkitLineClamp === 'none',
    n: bs.length, filas: new Set(bs.map((b) => Math.round(b.top))).size, embaixo: Math.min(...bs.map((b) => b.top)) >= R(li.querySelector('.meta')).bottom - 1,
    dentro: bs[0].left >= c.left - 1 && bs[bs.length - 1].right <= c.right + 1, vao: Math.min(...bs.slice(1).map((b, i) => b.left - bs[i].right)), lado: Math.round(Math.min(...bs.map((b) => Math.min(b.width, b.height)))), esq: Math.round(c.left) }; })"""
CONS = "[...document.querySelectorAll('#home-cons li .nm')].map((e) => e.textContent.trim())"
ACCOUNT = "[document.querySelector('#home-cons .cnt')?.textContent.trim() || '', document.querySelector('#tabbar .badge')?.textContent || '', document.querySelector('#side .side-badge')?.textContent || '']"
FOCUS = "[document.activeElement.dataset?.act || '', document.activeElement.dataset?.id || '']"


async def body(r, p):
    echo = ThreadingHTTPServer(("127.0.0.1", 0), FakeEconomia)
    threading.Thread(target=echo.serve_forever, daemon=True).start()
    FakeEconomia.state = {"na_lista": False, "vezes": 0, "ultima": None, "compras": [], "reposicao": None}
    FakeEconomia.names = set()
    file = os.path.join(tempfile.mkdtemp(prefix="inv-comprei-"), "integracao.json")
    with open(file, "w", encoding="utf-8") as f:
        json.dump({"app": "economia", "nome": "EconomIA", "versao": "1.47.0", "url": f"http://127.0.0.1:{echo.server_address[1]}", "ip_url": None,
                   "chave": KEY, "compras": "/api/integracao/compras"}, f)
    # o servidor dos testes fixa o hoje (INV_HOJE); aqui, o hoje da tela, para as duas contas baterem
    today = datetime.now(ZoneInfo(os.environ.get("TZ") or "America/Sao_Paulo")).date()
    r.start(search=False, env={"INV_ECONOMIA": file, "INV_HOJE": today.isoformat()})
    r.api("PUT", "api/settings", {"consumiveis": True})
    r.api("POST", "api/rooms", {"kind": "consumiveis"})

    def at(days):
        return (today + timedelta(days=days)).strftime("%d/%m")

    def cons(name, dur=0, ha=0):
        """Um consumível com a duração contada de `ha` dias atrás."""
        return r.api("POST", "api/items", {"room": "consumiveis", "name": name, "_restore": True,
                                           **({"dur": dur, "durAt": f"{(today - timedelta(days=ha)).isoformat()}T08:00:00"} if dur else {})})["item"]["id"]
    filter_sel, cream, batteries, soap = cons(FILTER, 30, 40), cons(CREAM, 30, 29), cons(BATTERIES, 5, 3), cons(SOAP, 30, 26)
    sponge = cons("Esponja de aço")
    cons("Café em grãos", 60)
    order = [FILTER, CREAM, BATTERIES, SOAP]

    def item(k):
        return next(i for i in r.data()["items"] if i["id"] == k)

    def lasts(k):
        i = item(k)
        return i["dur"], i["durAt"][:10]
    before = {k: lasts(k) for k in (filter_sel, cream, batteries, soap)}

    def bt(k, act, root="#home-cons"):
        return f'{root} [data-act="{act}"][data-id="{k}"]'

    b = await r.browser(p)

    # -- as mesmas linhas nas duas telas, em todas as larguras
    for size, scheme in (("estreito", "light"), ("c360", "dark"), ("c375", "light"), ("cel", "dark"), ("c390", "light"), ("t1000", "dark"), ("pc", "light")):
        tag = f"[{size} {scheme}]"
        ctx, pg = await r.page(b, size, scheme)
        await r.open(pg, "#/", "#home-cons .iacts")
        r.eq(await pg.evaluate(CONS), order, f"{tag} do que acabou há mais tempo ao que acaba por último")
        of_now = {k: await pg.evaluate(BUTTONS, ["#home-cons", k]) for k in before}
        rows = await pg.evaluate(ROWS, "#home-cons")
        for li in rows:
            r.check(li["inteiro"] and li["filas"] == 1 and li["embaixo"] and li["dentro"] and li["vao"] >= 3.5 and li["lado"] >= 34,
                    f"{tag} «{li['nome'][:28]}»: o nome inteiro e os botões numa linha só, embaixo dele, sem encostar ({li})")
        columns = len({li["esq"] for li in rows})
        r.eq(columns, 2 if size == "pc" else 1, f"{tag} as colunas do cartão")
        r.eq([x for x in await pg.evaluate(CONTRAST, ["#home-cons .ia-comprei", "#home-cons .iv-btn .val"]) if x is None or x < (3 if scheme == "dark" else 3)], [], f"{tag} o ícone e a data se veem")
        r.check(await pg.evaluate(OVERFLOW), f"{tag} nada passa da largura")
        await pg.locator("#home-cons").scroll_into_view_if_needed()
        await r.shot(pg, f"agora-{size}")
        await r.open(pg, "#/consumiveis", ".mscreen.cons .ia-li")
        for k in before:
            r.eq(of_now[k], await pg.evaluate(BUTTONS, [".mscreen.cons", k]), f"{tag} «{item(k)['name'][:28]}»: os mesmos botões da tela Consumíveis")
        acts = [x[0] for x in of_now[filter_sel]]
        r.eq(acts, ["linha-dur", "dur-menos", "dur-mais", "linha-comprei", "item-substituir", "linha-compra", "linha-amei", *(["item-edit"] if SIZES[size][0] > 380 else [])], f"{tag} a data, o −, o +, o Comprei hoje, o Substituir, o carrinho, o Amei e o lápis")
        r.eq([x for x in of_now[filter_sel] if x[0] == "linha-comprei"], [["linha-comprei", "Comprei hoje", "ia-b ia-comprei so-ic", "#i-comprei"]], f"{tag} o nome e o ícone do Comprei hoje")
        r.check("linha-comprei" not in [x[0] for x in await pg.evaluate(BUTTONS, [".mscreen.cons", sponge])], f"{tag} sem duração, não há o que contar: sem o Comprei hoje")
        r.check(await pg.evaluate(OVERFLOW), f"{tag} a tela Consumíveis também cabe")
        await ctx.close()

    # -- no Agora, pelo celular
    ctx, pg = await r.page(b, "c390", "dark")
    await r.open(pg, "#/", "#home-cons .iacts")

    async def account(n):
        await pg.wait_for_function("(n) => document.querySelectorAll('#home-cons li').length === n", arg=n, timeout=6000)
        r.eq((await pg.evaluate(ACCOUNT))[:2], [str(n), str(n)], f"o número do título e o da aba: {n}")

    async def notice(text):
        t = pg.locator(".toast", has_text=text)
        await t.first.wait_for(timeout=6000)
        return t.first
    await account(4)
    await pg.click(f'#home-cons a.irow[href="#/i/{filter_sel}"] .nm')
    await pg.wait_for_selector("dialog.sheet[open]")
    r.check(pg.url.endswith(f"#/i/{filter_sel}"), "o toque no nome continua abrindo a ficha")
    await pg.keyboard.press("Escape")
    await pg.wait_for_selector("dialog.sheet[open]", state="detached")
    await pg.click(bt(filter_sel, "linha-dur"))
    await pg.wait_for_selector("dialog[open] .linha-dur")
    r.check(True, "o toque na data abre a Duração, como nos Consumíveis")
    await pg.keyboard.press("Escape")
    await pg.wait_for_selector("dialog[open]", state="detached")

    # o Comprei hoje: a mesma duração, contada de hoje; a linha sai, o número cai, e o Desfazer volta como era
    await pg.click(bt(filter_sel, "linha-comprei"))
    t = await notice(f"Compra registrada: {FILTER}, até {at(30)}")
    r.eq(lasts(filter_sel), (30, today.isoformat()), "gravou: 30 dias, contados de hoje")
    r.eq(await pg.evaluate(CONS), order[1:], "com a compra registrada, a linha sai do Agora")
    await account(3)
    await r.shot(pg, "comprei-390")
    await t.locator("button", has_text="Desfazer").click()
    await account(4)
    r.eq((lasts(filter_sel), await pg.evaluate(CONS)), (before[filter_sel], order), "o Desfazer volta a duração de antes e a linha, no lugar dela")

    # dois toques seguidos: uma compra só
    requests = []
    pg.on("request", lambda q: requests.append(q.url) if q.method == "PUT" and q.url.endswith(f"/api/items/{filter_sel}") else None)
    await pg.evaluate("(s) => { const b = document.querySelector(s); b.click(); b.click(); }", bt(filter_sel, "linha-comprei"))
    await account(3)
    r.eq(len(requests), 1, "dois toques seguidos no Comprei hoje gravam uma vez só")
    await pg.locator(".toast", has_text=f"Compra registrada: {FILTER}").last.locator("button", has_text="Desfazer").click()
    await account(4)

    # o que dura até 5 dias continua no cartão, com a data nova
    await pg.click(bt(batteries, "linha-comprei"))
    t = await notice(f"Compra registrada: {BATTERIES}, até {at(5)}")
    r.eq(await pg.evaluate(CONS), [FILTER, CREAM, SOAP, BATTERIES], "as pilhas de 5 dias acabam em 5 dias: ficam no cartão, por último")
    await t.locator("button", has_text="Desfazer").click()
    await pg.wait_for_function("(q) => [...document.querySelectorAll('#home-cons li .nm')].map((e) => e.textContent.trim()).join('|') === q", arg="|".join(order), timeout=6000)

    # o − e o +: enquanto a pessoa toca, a linha fica onde estava; gravado, ela vai para o lugar dela
    for _ in range(3):
        await pg.click(bt(batteries, "dur-mais"))
    r.eq(await pg.evaluate(CONS), order, "tocando no +, a linha não sai do lugar")
    r.check("8 dias" in " ".join((await pg.text_content(f'#home-cons li:has(> a.irow[href="#/i/{batteries}"])')).split()), "e o quanto dura muda na hora")
    r.eq(lasts(batteries), before[batteries], "grava só depois do último toque")
    t = await notice(f"{BATTERIES}: 8 dias, até {at(5)}")
    r.eq(lasts(batteries), (8, before[batteries][1]), "gravou uma vez, mais 3 dias")
    await t.locator("button", has_text="Desfazer").click()
    await pg.wait_for_timeout(600)
    r.eq(lasts(batteries), before[batteries], "e o Desfazer volta")
    for _ in range(3):
        await pg.click(bt(soap, "dur-mais"))
    r.eq(await pg.evaluate(CONS), order, "passou dos 5 dias: a linha fica à mão até gravar")
    t = await notice(f"{SOAP}: 33 dias, até {at(7)}")
    await account(3)
    r.eq(await pg.evaluate(CONS), order[:3], "gravado, ela sai")
    await t.locator("button", has_text="Desfazer").click()
    await account(4)

    # o + e, em seguida, o Comprei hoje: os dias postos valem, e o Desfazer volta só a compra
    await pg.click(bt(soap, "dur-mais"))
    await pg.click(bt(soap, "linha-comprei"))
    t = await notice(f"Compra registrada: {SOAP}, até {at(31)}")
    r.eq(lasts(soap), (31, today.isoformat()), "31 dias, contados de hoje")
    await t.locator("button", has_text="Desfazer").click()
    await account(4)
    r.eq(lasts(soap), (31, before[soap][1]), "o Desfazer da compra guarda o dia a mais")
    r.api("POST", "api/items/bulk", {"items": [{"id": soap, "dur": 30, "durAt": f"{before[soap][1]}T08:00:00"}]})

    # o servidor recusa: o aviso, o botão volta a valer e nada muda
    await r.open(pg, "#/", "#home-cons .iacts")
    await pg.route(f"**/api/items/{filter_sel}", lambda route: route.fulfill(status=500, json={"error": "Sem espaço no disco."}))
    await pg.click(bt(filter_sel, "linha-comprei"))
    await notice("Sem espaço no disco.")
    r.eq([await pg.is_disabled(bt(filter_sel, "linha-comprei")), lasts(filter_sel), await pg.evaluate(CONS)], [False, before[filter_sel], order], "com o erro, o botão continua valendo e nada muda")
    await pg.unroute(f"**/api/items/{filter_sel}")

    # -- na tela Consumíveis, o mesmo botão
    await r.open(pg, "#/consumiveis", ".mscreen.cons .ia-li")
    await pg.click(bt(filter_sel, "linha-comprei", ".mscreen.cons"))
    t = await notice(f"Compra registrada: {FILTER}, até {at(30)}")
    r.eq(lasts(filter_sel), (30, today.isoformat()), "nos Consumíveis: gravou igual")
    r.check(f"até {at(30)}" in " ".join((await pg.text_content(f'.mscreen.cons li:has(> a.irow[href="#/i/{filter_sel}"])')).split()), "e a linha já diz a data nova")
    await t.locator("button", has_text="Desfazer").click()
    await pg.wait_for_timeout(600)
    r.eq(lasts(filter_sel), before[filter_sel], "o Desfazer volta")
    await ctx.close()

    # -- pelo teclado, no computador: o foco fica no botão; quando a linha sai, no mesmo botão da seguinte
    ctx, pg = await r.page(b, "pc", "light")
    await r.open(pg, "#/", "#home-cons .iacts")
    await pg.focus(bt(batteries, "dur-mais"))
    for _ in range(3):
        await pg.keyboard.press("Enter")
    r.eq(await pg.evaluate(FOCUS), ["dur-mais", batteries], "tocando no + pelo teclado, o foco fica no +")
    t = await notice(f"{BATTERIES}: 8 dias, até {at(5)}")
    r.eq(await pg.evaluate(FOCUS), ["dur-mais", batteries], "e continua nele depois de gravar")
    await t.locator("button", has_text="Desfazer").click()
    await pg.wait_for_timeout(600)
    await pg.focus(bt(filter_sel, "linha-comprei"))
    await pg.keyboard.press("Enter")
    await notice(f"Compra registrada: {FILTER}, até {at(30)}")
    r.eq(await pg.evaluate(FOCUS), ["linha-comprei", cream], "a linha saiu: o foco vai para o Comprei hoje da seguinte")
    await ctx.close()

    # -- sem o EconomIA (ele parou de compartilhar): os mesmos botões, sem o carrinho
    os.remove(file)
    ctx, pg = await r.page(b, "c390", "light")
    await r.open(pg, "#/", "#home-cons .iacts")
    r.eq([x[0] for x in await pg.evaluate(BUTTONS, ["#home-cons", cream])], ["linha-dur", "dur-menos", "dur-mais", "linha-comprei", "item-substituir", "linha-amei", "item-edit"], "sem o EconomIA, sem o carrinho")
    await ctx.close()
    await b.close()
    echo.shutdown()


main("comprei-linha", body)
