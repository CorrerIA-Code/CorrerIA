"""Na Conversa, a pergunta de como usar o app traz a tela de que a resposta fala, com o Abrir, que fecha a Conversa, abre a tela, a aba e o cartão e
mostra o lugar; a pergunta do inventário não leva o manual; o endereço /ir/… (a Conversa do CorrerIA) faz o mesmo; e todo caminho escrito no
manual existe na tela. A busca no manual está no test_u_manual, e a ferramenta, no test_correria."""
import os
import sys
from urllib.parse import quote

from e2e_lib import OVERFLOW, FakeHA, main

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "app"))
from shared import manual  # noqa: E402

ZONAS = ["Mais", "Configurações", "Opções", "Zonas"]
PERGUNTA = "Como faço para dividir um cômodo em zonas?"
# as telas do próprio Home Assistant, que o manual também escreve
DO_HA = {"Aplicativo complementar", "Sistema"}
ABRE = """async (nomes) => { const mapa = abreCaminho.mapa(nomes), sabe = abreCaminho.sabe(nomes, mapa); if (!sabe) return 'sem tela';
  const el = await abreCaminho.ir(nomes, Object.assign(mapa, {espera: 900})), d = (t) => t.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase();
  return !sabe.resto.length || (el && d(el.textContent).includes(d(nomes[nomes.length - 1]))) ? '' : 'não achei'; }"""
CARTAO = """() => { const p = document.querySelector('#p-zones'), h = p && p.querySelector('h2'); if (!h) return null; const r = h.getBoundingClientRect();
  return { vista: r.top >= 0 && r.bottom <= innerHeight, aberto: !!p.querySelector('.ot').getClientRects().length, janelas: document.querySelectorAll('dialog[open]').length,
    aba: document.querySelector('[role="tab"][aria-selected="true"]').textContent.trim(), contorno: h.getAnimations({subtree: true}).length }; }"""
CABE = """() => { const b = (s) => document.querySelector(s).getBoundingClientRect(), c = b('dialog.chat .chat-b'), t = b('.msg-tela'), x = b('.msg-tela .btn');
  return t.left >= c.left && t.right <= c.right && x.left >= t.left && x.right <= t.right && x.height >= 44; }"""


async def pergunta(pg, texto, n):
    await pg.fill("dialog.chat textarea", texto)
    await pg.click('dialog.chat button[type="submit"]')
    await pg.wait_for_function("(n) => document.querySelectorAll('dialog.chat .msg.ai:not(.typing)').length === n", arg=n, timeout=15000)


async def body(r, p):
    ha = FakeHA()
    r.start(search=False, mock_ai=False, ha=ha, env={"INV_HOST": "a1b2c3d4-inventario"})  # o INV_HOST: o cartão Atalho no celular
    pedidos = []

    def responde(kind, payload):
        pedidos.append(payload.get("instructions", ""))
        if "Como faço" in pedidos[-1].rsplit("\nPessoa: ", 1)[-1]:
            return "Primeiro, ligue **Usar zonas** em Mais › Configurações › Opções › Zonas. Depois, no Editar de cada item, escreva a zona."
        return "A casa toda vale R$ 7.630."
    ha.ai_reply = responde
    b = await r.browser(p)

    for largura, tamanho, tema in ((390, "cel", "dark"), (320, "cel", "light"), (1280, "pc", "light")):
        ctx, pg = await r.page(b, tamanho, tema)
        await pg.set_viewport_size({"width": largura, "height": 844 if largura < 1000 else 860})
        await r.open(pg, "#/", ".tag")
        await pg.evaluate("localStorage.setItem('inv:fechadas', JSON.stringify(['p-zones']))")
        await pg.click(".chat-top:visible")
        await pg.wait_for_selector("dialog.chat .chat-ideas")
        await pergunta(pg, PERGUNTA, 1)
        r.eq((await pg.locator(".msg-tela").inner_text()).split("\n"), ["Zonas", "Mais › Configurações › Opções", "Abrir"], f"{largura}: a tela da resposta, com o Abrir")
        r.check(await pg.evaluate(CABE) and await pg.evaluate(OVERFLOW), f"{largura}: nada passa da largura, e o botão tem 44 px")
        await r.shot(pg, f"resposta-{largura}")
        if largura == 390:
            r.check("Manual do InventarIA:\n[" in pedidos[-1] and 'O que está ligado agora: {' in pedidos[-1] and '"zonas": false' in pedidos[-1], "o manual e o que está ligado vão no pedido")
            await pergunta(pg, "Quanto vale a casa toda?", 2)
            r.check("Manual do InventarIA" not in pedidos[-1], "a pergunta do inventário não leva o manual")
            r.eq(await pg.locator(".msg-tela").count(), 1, "nem o Abrir")
        await pg.click(".msg-tela [data-abrir]")
        await pg.wait_for_selector("#p-zones")
        await pg.wait_for_timeout(900)
        r.eq(await pg.evaluate(CARTAO), {"vista": True, "aberto": True, "janelas": 0, "aba": "Opções", "contorno": 1}, f"{largura}: o Abrir fecha a Conversa e leva ao cartão, aberto, à vista e com o contorno")
        r.eq(r.data()["settings"].get("zones", False), False, f"{largura}: nada é ligado sozinho")
        await r.shot(pg, f"abriu-{largura}")
        if largura == 390:
            await pg.go_back()
            await pg.wait_for_selector(".tag")
            r.eq(await pg.evaluate("location.hash || '#/'"), "#/", "o Voltar volta para a tela de antes, sem abrir a Conversa de novo")
        await ctx.close()

    # o Abrir da Conversa do CorrerIA, pelo endereço que o Home Assistant passa; um endereço quebrado não faz nada
    ctx, pg = await r.page(b, "pc", "light")
    await ctx.route(r.base + "moldura.html", lambda rota: rota.fulfill(status=200, content_type="text/html; charset=utf-8",
                                                                       body='<!doctype html><body style="margin:0"><iframe id="q" src="./" style="border:0;width:1200px;height:760px"></iframe>'))
    await pg.goto(r.base + "moldura.html")
    q = await (await pg.wait_for_selector("#q")).content_frame()
    await q.wait_for_selector(".tag")
    for cam in ("/ir/%", "/ir/Mais/Foguetes", "/ir/" + "/".join(quote(n) for n in ZONAS)):
        await pg.evaluate("(p) => document.querySelector('#q').contentWindow.postMessage({type: 'home-assistant/properties', route: {prefix: '/app/a1_inv', path: p}}, '*')", cam)
        await pg.wait_for_timeout(150)
        if "Mais/Conf" not in cam:
            r.check(await q.locator(".tag").count() == 1 and not await q.locator("#p-zones").count(), f"{cam}: nada muda")
    await q.wait_for_selector("#p-zones")
    await pg.wait_for_timeout(900)
    r.eq((await q.evaluate(CARTAO))["vista"], True, "o endereço /ir/… abre o cartão")
    await ctx.close()

    # todo caminho do manual, com tudo ligado
    r.api("PUT", "api/settings", {k: True for k in ("itens", "bens", "consumiveis", "zones", "news", "news_apps", "news_pc", "garantia", "anexos", "pecas")})
    ctx, pg = await r.page(b, "cel", "light")
    await r.open(pg, "#/", ".tag")
    ruins = []
    for nomes in manual.Manual("InventarIA").conhecidos():
        x = await pg.evaluate(ABRE, list(nomes))
        if x and not (x == "sem tela" and nomes[2:3] and nomes[2] in DO_HA):
            ruins.append(" › ".join(nomes) + ": " + x)
    r.eq(ruins, [], "os caminhos do manual existem na tela")
    await ctx.close()
    await b.close()
    ha.stop()


main("como_usar", body)
