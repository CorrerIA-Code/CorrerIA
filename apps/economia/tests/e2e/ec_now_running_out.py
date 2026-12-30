# EconomIA: no Agora, o cartão Acabando no InventarIA, com os consumíveis que acabaram ou acabam em até 7 dias, o Pôr na lista de cada um (que vira
# Tirar da lista quando ele já está na lista aberta, com o Desfazer) e o Pôr todos na lista. O Hora de repor olha a lista aberta (com as listas
# prontas, a selecionada) e ganha o Pôr todos na lista. Casa inventada. A foto, o botão de contorno, o toque que abre a ficha no InventarIA
# (<painel>/i/<id>), os Pôr todos na largura do cartão, o Para repor do vencido até 7 dias antes e a Reposição na barra lateral do computador. O
# número do Agora, na barra de baixo e na lateral, conta as linhas dos dois cartões que faltam pôr em alguma lista.
import asyncio
import datetime
import json
import os
import zoneinfo

from playwright.async_api import async_playwright

from base_e2e import CEP, SHOTS, App, check, waits, page, summary
from test_restocking import InventariaFalso

TODAY = datetime.datetime.now(zoneinfo.ZoneInfo("America/Sao_Paulo")).date()
day = lambda n: (TODAY + datetime.timedelta(days=n)).isoformat()  # noqa: E731
dm = lambda n: (TODAY + datetime.timedelta(days=n)).strftime("%d/%m")  # noqa: E731

CONSUMABLES = [
    {"id": "c1", "nome": "Pilhas AA", "categoria": "Casa", "duracao_dias": 90, "dura_ate": day(-3)},
    {"id": "c2", "nome": "Sabão em pó", "categoria": "Limpeza", "duracao_dias": 30, "dura_ate": day(0), "foto": True},
    {"id": "c3", "nome": "Esponja", "categoria": "Limpeza", "duracao_dias": 15, "dura_ate": day(1)},
    {"id": "c4", "nome": "Álcool 70", "categoria": "Limpeza", "duracao_dias": 60, "dura_ate": day(5), "foto": True},  # a foto não vem
    {"id": "c5", "nome": "Papel toalha", "categoria": "Cozinha", "duracao_dias": 30, "dura_ate": day(20)},
    {"id": "c6", "nome": "Filtro de água", "categoria": "Cozinha", "duracao_dias": 180, "dura_ate": day(-1)},
    {"id": "c7", "nome": "Vela", "categoria": "Casa"}]

CARD_ITEM = "() => [...document.querySelectorAll('#inventory-now-list .restock-turn')].map((l) => [l.querySelector('b').textContent, l.querySelector('small').textContent, l.querySelector('button').textContent.trim(), l.querySelector('button').getAttribute('aria-pressed')])"
TURN = "() => [...document.querySelectorAll('#restock-now-list .restock-turn')].map((l) => [l.querySelector('b').textContent, l.querySelector('button').textContent.trim()])"
WHEN = "() => [...document.querySelectorAll('#restock-now-list .restock-turn')].map((l) => [l.querySelector('b').textContent, l.querySelector('small').textContent])"
# a foto (e o tamanho dela) e o link de cada linha do Acabando no InventarIA
ROWS = """() => [...document.querySelectorAll('#inventory-now-list .restock-turn')].map((l) => {
  const im = l.querySelector('img.restock-photo'), a = l.querySelector('a.restock-ln');
  return [l.querySelector('b').textContent, im ? Math.round(im.getBoundingClientRect().width) : 0, a ? a.getAttribute('href') : '', a ? a.target : ''];
})"""
# todos os botões das linhas dos dois cartões: de contorno, nunca o verde
OUTLINE = "() => [...document.querySelectorAll('#restock-now-list button, #inventory-now-list button')].map((b) => b.className + '|' + getComputedStyle(b).backgroundColor)"
WIDTHS = """() => ['repAgora', 'invAgora'].map((k) => { const n = { repAgora: 'restock-now', invAgora: 'inventory-now' }[k], t = document.getElementById(n + '-all').getBoundingClientRect(), l = document.getElementById(n + '-list').getBoundingClientRect();
  return [Math.round(t.width), Math.round(l.width), Math.round(t.left - l.left)]; })"""
OUT_MARK = "() => document.documentElement.scrollWidth - innerWidth"
NUMBER = """() => [['#views [data-view="lista"]', '.badge'], ['#sidebar .side-nav [data-lado="lista"]', '.side-badge']].map(([b, n]) => {
  const e = document.querySelector(b), x = e.querySelector(n); return [x ? x.textContent : '', e.getAttribute('aria-label') || '', !!e.querySelector('.sl-num')]; })"""
DRAWING = """(s) => { const x = document.querySelector(s), c = getComputedStyle(x), r = x.getBoundingClientRect(), b = x.closest('button').getBoundingClientRect(), v = document.createElement('i');
  v.style.color = 'var(--deal)'; document.body.append(v); const verm = getComputedStyle(v).color; v.remove();
  return [Math.round(r.height), r.width >= 22, c.fontSize, c.fontWeight, c.backgroundColor === verm, r.left >= b.left && r.right <= b.right + 1 && r.top >= b.top - 1]; }"""


def number(n):
    return [["99+" if n > 99 else str(n) if n else "", f"Agora: {n} {'itens precisam' if n > 1 else 'item precisa'} de atenção" if n else "", False]] * 2


def config(**extra):
    return dict({"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "repor": {"cronologia": False, "inventario": True},
                 "lista": [{"produto": "Pilhas AA"}],
                 "reposicao": [{"id": "aaaa1", "nome": "Filtro de água", "cada": 190, "unidade": "dia", "desde": day(-200)}]}, **extra)


def home(app, inv):
    """O integracao.json do InventarIA como no Home Assistant (o nome do contêiner, que daqui não responde) e o endereço de
    reserva do InventarIA de mentira: o painel dele é /app/a1b2c3d4_inventario."""
    root = os.path.dirname(os.path.join(app.folder, "share"))
    os.makedirs(os.path.join(root, "inventario"), exist_ok=True)
    with open(os.path.join(root, "inventario", "integracao.json"), "w", encoding="utf-8") as f:
        json.dump({"url": "http://a1b2c3d4-inventario:8099", "ip_url": inv.url, "chave": inv.key}, f)


async def generated_photo(p):
    """Um JPEG desenhado aqui (um degradê), nunca uma foto de verdade."""
    b = await p.chromium.launch()
    pg = await b.new_page(viewport={"width": 120, "height": 120})
    await pg.set_content('<body style="margin:0"><div style="width:120px;height:120px;background:linear-gradient(135deg,#3de8a3,#7b3de8)"></div></body>')
    d = await pg.screenshot(type="jpeg", quality=80)
    await b.close()
    return d


async def notice(pg):
    await pg.wait_for_timeout(300)
    return " ".join((await pg.locator("#toast").inner_text()).split())


def item_list(app):
    return [i["produto"] for i in app.saved_config()["lista"]]


async def without_lists(p, inv):
    with App(config(), fetch=False) as app:
        home(app, inv)
        b, pg = await page(p)
        await pg.goto(app.url)
        await waits(pg, "() => !document.getElementById('invAgora').hidden")
        card = pg.locator("#invAgora")
        check((await pg.locator("#h-invagora").inner_text()).strip() == "Acabando no InventarIA" and await pg.locator("#h-invagora .h-ic svg").count() == 1,
              "o cartão Acabando no InventarIA, com o ícone")
        check((await pg.locator("#inventory-now-n").inner_text()).strip().lower() == "4 itens", "a contagem: 4 itens")
        c = await pg.evaluate(CARD_ITEM)
        check(c == [["Pilhas AA", f"Acabou em {dm(-3)}", "Tirar da lista", "true"], ["Sabão em pó", "Acaba hoje", "Pôr na lista", "false"],
                    ["Esponja", "Acaba amanhã", "Pôr na lista", "false"], ["Álcool 70", f"Acaba em {dm(5)}", "Pôr na lista", "false"]],
              f"o que acabou e o que acaba em até 7 dias, o mais perto primeiro; o que já está no Hora de repor fica só lá ({c})")
        order = await pg.evaluate("() => [...document.querySelectorAll('#v-lista > section')].filter((s) => s.getClientRects().length).map((s) => s.id || s.getAttribute('aria-labelledby') || s.className)")
        check(order.index("repAgora") < order.index("invAgora") < order.index("h-lista"), f"depois do Hora de repor, antes dos Itens da lista ({order})")
        check(await pg.evaluate(TURN) == [["Filtro de água", "Pôr na lista"]] and await pg.locator("#restock-now-all").is_hidden(), "o Hora de repor com um só: sem o Pôr todos")
        bt = await pg.evaluate("() => { const r = document.getElementById('inventory-now-all').getBoundingClientRect(), l = document.getElementById('inventory-now-list').getBoundingClientRect(); return [document.getElementById('inventory-now-all').textContent.trim(), Math.round(r.height), Math.round(r.width) === Math.round(l.width)]; }")
        check(bt == ["Pôr todos na lista", 50, True], f"o Pôr todos na lista, na largura do cartão, com 50 px ({bt})")
        check(await pg.evaluate(OUT_MARK) <= 0, "nada passa da largura")
        # A foto (a que não veio sai), o link para a ficha no InventarIA e o botão de contorno
        await waits(pg, "() => !document.querySelector('#inventory-now-list img[data-foto=\"c4\"]') && [...document.querySelectorAll('#inventory-now-list img.restock-photo')].every((i) => i.complete && i.naturalWidth > 0)")
        ls = await pg.evaluate(ROWS)
        pn = "/app/a1b2c3d4_inventario/i/"
        check(ls == [["Pilhas AA", 0, pn + "c1", "_top"], ["Sabão em pó", 48, pn + "c2", "_top"], ["Esponja", 0, pn + "c3", "_top"], ["Álcool 70", 0, pn + "c4", "_top"]],
              f"a foto de 48 px no celular só no que tem (a do Álcool 70 não veio e saiu); cada linha abre a ficha no InventarIA ({ls})")
        bs = await pg.evaluate(OUTLINE)
        check(len(bs) == 6 and all(x.split("|")[0] == "ghost big" for x in bs) and not any("26, 127, 55" in x for x in bs), f"Pôr na lista e Tirar da lista de contorno, sem o verde ({bs})")
        check(await pg.evaluate(WHEN) == [["Filtro de água", f"Venceu em {dm(-10)}"]] and (await pg.locator("#h-repagora").inner_text()).strip() == "Para repor",
              "o cartão Para repor, com o quando na linha")
        await card.screenshot(path=f"{SHOTS}/ec-agora-acabando-390.png")
        check(await pg.evaluate(NUMBER) == number(4), f"o número do Agora: o filtro e os 3 que não estão na lista ({await pg.evaluate(NUMBER)})")
        ds = await pg.evaluate(DRAWING, "#views .badge")
        check(ds == [20, True, "13px", "600", True, True], f"o número em vermelho, com 20 px, dentro da aba ({ds})")
        # o Pôr na lista vira o Tirar da lista; o Desfazer volta
        await pg.click('[data-inv-por="Esponja"]')
        check(await notice(pg) == '"Esponja" entrou na lista Desfazer', f"Pôr na lista: o aviso com o Desfazer ({await notice(pg)})")
        check(await pg.get_attribute('[data-inv-por="Esponja"]', "aria-pressed") == "true" and (await pg.inner_text('[data-inv-por="Esponja"]')).strip() == "Tirar da lista",
              "e o botão vira Tirar da lista")
        await pg.wait_for_timeout(300)
        check("Esponja" in item_list(app), f"guardado na lista ({item_list(app)})")
        check(await pg.evaluate(NUMBER) == number(3), "posto na lista, sai do número na mesma hora")
        await pg.click("#sel-undo")
        await waits(pg, "() => document.querySelector('[data-inv-por=\"Esponja\"]').getAttribute('aria-pressed') === 'false'")
        await pg.wait_for_timeout(300)
        check("Esponja" not in item_list(app), f"o Desfazer tira de novo ({item_list(app)})")
        check(await pg.evaluate(NUMBER) == number(4), "e volta para o número")
        # o Tirar da lista do que já estava: vai para o histórico
        await pg.click('[data-inv-por="Pilhas AA"]')
        check(await notice(pg) == '"Pilhas AA" saiu da lista Desfazer', f"Tirar da lista: o aviso ({await notice(pg)})")
        await pg.wait_for_timeout(300)
        cs = app.saved_config()
        check("Pilhas AA" not in item_list(app) and any(h.get("produto") == "Pilhas AA" for h in cs.get("historico") or []), "saiu da lista, para o histórico")
        check(await pg.locator("#inventory-now-list .restock-turn").count() == 4, "e continua no cartão")
        # o Pôr todos: os 4 que faltam
        await pg.click("#inventory-now-all")
        check(await notice(pg) == "4 itens entraram na lista Desfazer", f"Pôr todos: quantos entraram ({await notice(pg)})")
        await pg.wait_for_timeout(300)
        check(sorted(item_list(app)) == sorted(["Pilhas AA", "Sabão em pó", "Esponja", "Álcool 70"]), f"os 4 na lista ({item_list(app)})")
        check([x[2] for x in await pg.evaluate(CARD_ITEM)] == ["Tirar da lista"] * 4 and await pg.locator("#inventory-now-all").is_hidden(), "todos com o Tirar da lista, sem o Pôr todos")
        check(await pg.evaluate(NUMBER) == number(1), f"só falta o filtro ({await pg.evaluate(NUMBER)})")
        # o Pôr na lista do Hora de repor: entra na lista e a contagem recomeça
        await pg.click('[data-rep-por="aaaa1"]')
        check(await notice(pg) == '"Filtro de água" entrou na lista Desfazer' and await pg.locator("#repAgora").is_hidden(), f"o Hora de repor: entrou, e o cartão some ({await notice(pg)})")
        await pg.wait_for_timeout(300)
        check({r["id"]: r["desde"] for r in app.saved_config()["reposicao"]}["aaaa1"] == day(0), "e a contagem recomeça")
        check(await pg.evaluate(NUMBER) == number(0), f"nada a fazer: sem número, com os 4 do InventarIA ainda no cartão ({await pg.evaluate(NUMBER)})")
        await pg.click('#views button[data-view="mais"]')
        check(await pg.locator("#menu-restock").is_visible() and await pg.locator("#sidebar").is_hidden(), "no celular, a Reposição continua no Mais, sem a barra lateral")
        check(await pg.locator("#menu-charts").is_visible() and await pg.locator("#menu-report").is_visible(), "no celular, os Gráficos e o Relatório também (1.135.0)")
        check(not pg.errors, f"sem erros na página {pg.errors}")
        await b.close()


async def with_lists(p, inv):
    """As listas prontas: o «na lista» é na lista aberta; pôr numa entra também nela, tirar tira só dela."""
    cfg = config(opcoes={"listas": True}, listas=[{"id": "semanal", "nome": "Compra semanal", "padrao": True}, {"id": "mensal", "nome": "Compra mensal"}],
                 lista=[{"produto": "Pilhas AA", "listas": ["mensal"]}, {"produto": "Leite integral", "listas": ["mensal"]}],
                 reposicao=[{"id": "aaaa1", "nome": "Filtro de água", "cada": 190, "unidade": "dia", "desde": day(-200)},
                            {"id": "bbbb2", "nome": "Leite integral", "cada": 1, "unidade": "semana", "desde": day(-9)}])
    with App(cfg, fetch=False) as app:
        home(app, inv)
        b, pg = await page(p, width=1280, height=900, tap=False)
        await pg.goto(app.url)
        await waits(pg, "() => !document.getElementById('invAgora').hidden")
        occasion = await pg.evaluate(TURN)
        check(occasion == [["Filtro de água", "Pôr na lista"], ["Leite integral", "Pôr na lista"]], f"o leite está só na Compra mensal: Pôr na lista na semanal ({occasion})")
        check(await pg.locator("#restock-now-all").is_visible(), "dois faltando: o Pôr todos na lista")
        lg = await pg.evaluate(WIDTHS)
        check(all(t == l and x == 0 and t > 600 for t, l, x in lg), f"no computador, os dois Pôr todos na largura do cartão ({lg})")
        c = await pg.evaluate(CARD_ITEM)
        check(c[0][:3] == ["Pilhas AA", f"Acabou em {dm(-3)}", "Pôr na lista"], f"as pilhas da mensal: Pôr na lista na semanal ({c[0]})")
        check(await pg.evaluate(NUMBER) == number(4), f"o leite e as pilhas já estão na Compra mensal: contam os outros 4 ({await pg.evaluate(NUMBER)})")
        ds = await pg.evaluate(DRAWING, "#sidebar .side-badge")
        check(ds == [20, True, "13px", "600", True, True], f"o mesmo número na barra lateral ({ds})")
        await pg.click('[data-inv-por="Pilhas AA"]')
        check(await notice(pg) == '"Pilhas AA" entrou em Compra semanal Desfazer', f"o aviso diz a lista ({await notice(pg)})")
        await pg.wait_for_timeout(300)
        it = {i["produto"]: i for i in app.saved_config()["lista"]}
        check(it["Pilhas AA"]["listas"] == ["mensal", "semanal"], f"entra também na semanal ({it['Pilhas AA']})")
        await pg.click('[data-inv-por="Pilhas AA"]')
        check(await notice(pg) == '"Pilhas AA" saiu de Compra semanal Desfazer', f"o Tirar da lista diz a lista ({await notice(pg)})")
        await pg.wait_for_timeout(300)
        it = {i["produto"]: i for i in app.saved_config()["lista"]}
        check(it["Pilhas AA"]["listas"] == ["mensal"], f"sai só da semanal; na mensal fica ({it.get('Pilhas AA')})")
        await pg.click("#restock-now-all")
        check(await notice(pg) == "2 itens entraram em Compra semanal Desfazer", f"o Pôr todos do Hora de repor ({await notice(pg)})")
        await pg.wait_for_timeout(300)
        cs = app.saved_config()
        it = {i["produto"]: i for i in cs["lista"]}
        check(it["Filtro de água"]["listas"] == ["semanal"] and it["Leite integral"]["listas"] == ["mensal", "semanal"]
              and {r["id"]: r["desde"] for r in cs["reposicao"]} == {"aaaa1": day(0), "bbbb2": day(0)} and await pg.locator("#repAgora").is_hidden(),
              f"os dois na semanal, a contagem recomeça e o cartão some ({[(k, v.get('listas')) for k, v in it.items()]})")
        await pg.click("#sel-undo")
        await waits(pg, "() => !document.getElementById('repAgora').hidden")
        await pg.wait_for_timeout(300)
        cs = app.saved_config()
        check({r["id"]: r["desde"] for r in cs["reposicao"]} == {"aaaa1": day(-200), "bbbb2": day(-9)} and "Filtro de água" not in [i["produto"] for i in cs["lista"]],
              "o Desfazer volta a lista e a contagem")
        await pg.locator("#invAgora").screenshot(path=f"{SHOTS}/ec-agora-acabando-pc.png")
        # a Reposição na barra lateral: antes do Mais, com o ícone, marcada quando aberta; no Mais, ela some
        nav = await pg.evaluate("() => [...document.querySelectorAll('#sidebar .side-nav .side-link')].map((b) => [b.querySelector('span').textContent.trim(), !!b.querySelector('svg > *'), b.getAttribute('aria-current') || ''])")
        check([n[0] for n in nav] == ["Agora", "Roteiro", "Ofertas", "Reposição", "Gráficos", "Relatório", "Mais"] and all(n[1] for n in nav), f"a barra: Agora, Roteiro, Ofertas, Reposição, Gráficos, Relatório e Mais ({nav})")
        await pg.click('#sidebar [data-lado="reposicao"]')
        await waits(pg, "() => !document.getElementById('mp-reposicao').hidden")
        nav = await pg.evaluate("() => [...document.querySelectorAll('#sidebar .side-link[aria-current=\"page\"]')].map((b) => b.dataset.lado)")
        check(nav == ["reposicao"] and (await pg.locator("#screenTitle").inner_text()).strip() == "Reposição", f"abre a Reposição, marcada (e o Mais, não) ({nav})")
        check(await pg.get_attribute('#sidebar [data-lado="reposicao"]', "data-caminho") == "/mais/reposicao", "a aba nova pelo botão do meio abre a Reposição")
        await pg.click('#sidebar [data-lado="mais"]')
        await waits(pg, "() => !document.getElementById('more-menu').hidden")
        check(await pg.locator("#menu-restock").is_hidden() and await pg.locator("#menu-stores").is_visible(), "no computador, o Mais não repete a Reposição da barra")
        nav = await pg.evaluate("() => [...document.querySelectorAll('#sidebar .side-link[aria-current=\"page\"]')].map((b) => b.dataset.lado)")
        check(nav == ["mais"], f"no menu do Mais, o Mais marcado ({nav})")
        # Os Gráficos e o Relatório na barra, fora do Mais
        more = await pg.evaluate("() => [...document.querySelectorAll('#more-menu .menu-row')].filter((b) => b.offsetParent).map((b) => b.dataset.mais)")
        check(more == ["lojas", "combustivel", "config", "sobre"], f"no computador, o Mais sem as telas da barra ({more})")
        for k, name in (("graficos", "Gráficos"), ("relatorio", "Relatório")):
            await pg.click(f'#sidebar [data-lado="{k}"]')
            await waits(pg, f"() => !document.getElementById('mp-{k}').hidden")
            nav = await pg.evaluate("() => [...document.querySelectorAll('#sidebar .side-link[aria-current=\"page\"]')].map((b) => b.dataset.lado)")
            check(nav == [k] and (await pg.locator("#screenTitle").inner_text()).strip() == name, f"abre {name}, marcado (e o Mais, não) ({nav})")
            check(await pg.get_attribute(f'#sidebar [data-lado="{k}"]', "data-caminho") == f"/{k}", f"{name}: a aba nova pelo botão do meio")
        check(not pg.errors, f"sem erros na página {pg.errors}")
        await b.close()


async def in_home_assistant(p, inv):
    """Dentro do Home Assistant (a página num quadro da mesma origem), o toque na linha abre a ficha no InventarIA sem
    recarregar: o pushState e o location-changed na página em volta, como o CorrerIA nas Rondas."""
    with App(config(lista=[]), fetch=False) as app:
        home(app, inv)
        b, pg = await page(p)
        back = app.url.rstrip("/") + "/casa-ha"
        await pg.route(back, lambda r: r.fulfill(content_type="text/html", body=(
            '<!doctype html><body style="margin:0"><script>window.mudou = [];'
            'addEventListener("location-changed", () => mudou.push(location.pathname));</script>'
            '<iframe src="/" style="border:0;width:100vw;height:100vh"></iframe></body>')))
        await pg.goto(back)
        fr = pg.frame_locator("iframe")
        await fr.locator('#inventory-now-list a.restock-ln[href$="/i/c3"]').wait_for(timeout=8000)
        await fr.locator('#inventory-now-list a.restock-ln[href$="/i/c3"] b').click()
        await pg.wait_for_timeout(300)
        r = await pg.evaluate("() => [location.pathname, window.mudou]")
        check(r == ["/app/a1b2c3d4_inventario/i/c3", ["/app/a1b2c3d4_inventario/i/c3"]], f"o toque na Esponja abre a ficha dela no InventarIA, sem recarregar ({r})")
        check(not pg.errors, f"sem erros na página {pg.errors}")
        await b.close()


async def to_restock(p):
    """O Para repor do vencido até 7 dias antes, o mais atrasado primeiro; nunca antes de um dia da contagem."""
    rep = [{"id": "rrrr1", "nome": "Arroz", "cada": 20, "unidade": "dia", "desde": day(-35)},  # venceu há 15 dias
           {"id": "rrrr2", "nome": "Café", "cada": 14, "unidade": "dia", "desde": day(-14)},  # hoje
           {"id": "rrrr3", "nome": "Feijão", "cada": 30, "unidade": "dia", "desde": day(-29)},  # amanhã
           {"id": "rrrr4", "nome": "Açúcar", "cada": 30, "unidade": "dia", "desde": day(-23)},  # daqui a 7 dias
           {"id": "rrrr5", "nome": "Sabonete", "cada": 30, "unidade": "dia", "desde": day(-22)},  # daqui a 8: fora
           {"id": "rrrr6", "nome": "Pão", "cada": 1, "unidade": "semana", "desde": day(0)},  # recomeçou hoje: fora
           {"id": "rrrr7", "nome": "Leite", "cada": 1, "unidade": "semana", "desde": day(-1)}]  # daqui a 6, o de 1 semana entra
    with App(config(repor={"cronologia": False, "inventario": False}, lista=[], reposicao=rep), fetch=False) as app:
        b, pg = await page(p)
        await pg.goto(app.url)
        await waits(pg, "() => !document.getElementById('repAgora').hidden")
        q = await pg.evaluate(WHEN)
        check(q == [["Arroz", f"Venceu em {dm(-15)}"], ["Café", "Hora de repor"], ["Feijão", "Repor amanhã"], ["Leite", f"Repor em {dm(6)}"], ["Açúcar", f"Repor em {dm(7)}"]],
              f"o vencido, o do dia e o que vence em até 7 dias, o mais atrasado primeiro; o Sabonete (8 dias) e o Pão (recomeçou hoje) fora ({q})")
        check((await pg.locator("#restock-now-n").inner_text()).strip().lower() == "5 itens" and await pg.locator("#restock-now-all").is_visible(), "5 itens, com o Pôr todos")
        await pg.click('[data-rep-tenho="rrrr7"]')
        await waits(pg, "() => !document.querySelector('[data-rep-tenho=\"rrrr7\"]')")
        check([x[0] for x in await pg.evaluate(WHEN)] == ["Arroz", "Café", "Feijão", "Açúcar"], "o Já tenho do Leite (1 semana) tira ele do cartão")
        await pg.click('[data-rep-por="rrrr3"]')
        await waits(pg, "() => !document.querySelector('[data-rep-por=\"rrrr3\"]')")
        await pg.wait_for_timeout(300)
        check("Feijão" in item_list(app) and {r["id"]: r["desde"] for r in app.saved_config()["reposicao"]}["rrrr3"] == day(0), "o Pôr na lista adiantado: entra na lista, a contagem recomeça e sai do cartão")
        await pg.locator("#repAgora").screenshot(path=f"{SHOTS}/ec-agora-para-repor-390.png")
        check(not pg.errors, f"sem erros na página {pg.errors}")
        await b.close()


async def many(p, inv):
    """Mais de 99 para repor, com a chave do InventarIA desligada (não conta, e o cartão não aparece) e um comprado nesta rodada da
    lista pronta, que falta de novo."""
    cfg = config(repor={"cronologia": False, "inventario": False}, opcoes={"listas": True}, listas=[{"id": "semanal", "nome": "Compra semanal", "padrao": True, "comprados": ["item 0"]}],
                 lista=[{"produto": "Item 0", "listas": ["semanal"]}, {"produto": "Item 1", "listas": ["semanal"]}],
                 reposicao=[{"id": f"it{i}", "nome": f"Item {i}", "cada": 1, "unidade": "semana", "desde": day(-9)} for i in range(121)])
    with App(cfg, fetch=False) as app:
        home(app, inv)
        b, pg = await page(p)
        await pg.goto(app.url)
        await waits(pg, "() => !document.getElementById('repAgora').hidden")
        check(await pg.evaluate(NUMBER) == number(120), f"120 para repor: 99+, e o nome lido diz quantos ({await pg.evaluate(NUMBER)})")
        check(await pg.locator("#invAgora").is_hidden() and (await pg.evaluate(DRAWING, "#views .badge"))[5], "a chave desligada não conta; o 99+ cabe na aba")
        check(not pg.errors, f"99+: sem erros na página {pg.errors}")
        await b.close()


async def main():
    inv = InventariaFalso()
    inv.response = (200, {"versao": "1.180.0", "ligado": True, "consumiveis": CONSUMABLES})
    try:
        async with async_playwright() as p:
            inv.photos = {"c2": await generated_photo(p)}
            await without_lists(p, inv)
            await with_lists(p, inv)
            await in_home_assistant(p, inv)
            await to_restock(p)
            await many(p, inv)
    finally:
        inv.closes()


asyncio.run(main())
summary()
