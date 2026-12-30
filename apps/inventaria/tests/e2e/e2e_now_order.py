"""Agora › Ordem dos cartões: o botão no fim do Agora, a mesma janela dos Gráficos com a frase do Agora, arrastar, desligar um cartão (sai do Agora e
fica apagado na janela), o Voltar à ordem de sempre (volta só a ordem) e a ordem dos Gráficos sem mudar. O alto (o Procurar e o Resumo) fica em
cima. Casa e nomes inventados (Ana, Beto)."""
import sys
import time

from e2e_lib import OVERFLOW, main
import support as helpers

sys.path.insert(0, helpers.APP)
from services import charts_inventaria as G  # noqa: E402

IDS = list(G.NOW_CARDS)
SCREEN = "[...document.querySelectorAll('#view section.sec[id^=\"home-\"]:not(#home-resumo)')].map(s => s.id.slice(5))"
ROWS = "[...document.querySelectorAll('dialog[open] .ord-linha')].map(l => l.dataset.id)"


def move(order, src, to):
    o = list(order)
    j = o.index(to)
    o.remove(src)
    o.insert(j, src)
    return o


async def body(r, p):
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True})
    cons = r.api("POST", "api/rooms", {"kind": "consumiveis"})["room"]["id"]
    r.api("POST", "api/items", {"room": cons, "name": "Pilhas da Ana", "cat": "c-limpeza", "dur": 3})  # acaba nos próximos 5 dias

    def server():
        s = r.data()["settings"]
        return s.get("agora_ordem", []), s.get("agora_ocultos", [])

    def wait_server(wants, label):
        end = time.time() + 5
        while server() != wants and time.time() < end:
            time.sleep(0.1)
        r.eq(server(), wants, label)

    async def dialog(pg):
        await pg.click("#view > .ordem-fim")
        await pg.wait_for_selector("dialog[open] .ord-lista li")
        await pg.wait_for_timeout(300)

    b = await r.browser(p)
    _ctx, pg = await r.page(b, "cel", "light")
    await pg.set_viewport_size({"width": 390, "height": 844})
    await r.open(pg, "#/", ".tag")
    screen = await pg.evaluate(SCREEN)
    CARDS = [x for x in IDS if x in screen]
    r.eq(screen, CARDS, "de início, a ordem de sempre")
    r.check({"comodos", "cons", "recentes"} <= set(screen), f"a casa com três cartões ou mais ({screen})")
    r.eq(await pg.evaluate("""(b => [b.tagName, b.textContent.trim(), b.querySelector('use').getAttribute('href'), b === b.parentElement.lastElementChild])(document.querySelector('#view > .ordem-fim'))"""),
         ["BUTTON", "Ordem dos cartões", "#i-sliders-horizontal", True], "o botão Ordem dos cartões no fim do Agora, com o ícone")
    r.check(await pg.evaluate("!!document.querySelector('.hero #home-resumo')"), "o Resumo fica no alto, fora da ordem")

    await dialog(pg)
    r.eq((await pg.text_content("dialog[open] .ord-nota")).strip(), "A ordem do Agora e quais cartões aparecem, para todos da casa.", "a frase do Agora")
    r.eq(await pg.evaluate(ROWS), CARDS, "uma linha por cartão do Agora, na ordem dele")
    r.eq(await pg.evaluate("document.querySelector('dialog[open] .ord-voltar').disabled"), True, "na ordem de sempre, o Voltar desativado")
    r.check(await pg.evaluate(OVERFLOW), "nada passa da largura")

    # arrastar: os Últimos cadastros no lugar dos Cômodos
    await r.drag(pg, 'dialog[open] .ord-linha[data-id="recentes"] .grip', 'dialog[open] .ord-linha[data-id="comodos"]')
    order = move(IDS, "recentes", "comodos")
    seen_items = [x for x in order if x in CARDS]
    r.eq(await pg.evaluate(ROWS), seen_items, "arrastar e soltar: a linha vai para o lugar da outra")
    r.eq(await pg.evaluate(SCREEN), seen_items, "o Agora atrás já na ordem nova")
    wait_server((order, []), "a ordem do Agora no servidor")
    # desligar os Consumíveis: sai do Agora e fica apagado na janela
    await pg.click('dialog[open] input[data-mostrar="cons"]')
    await pg.wait_for_function("document.querySelector('dialog[open] .ord-linha[data-id=\"cons\"]').classList.contains('off')")
    r.eq(await pg.evaluate(SCREEN), [x for x in seen_items if x != "cons"], "o desligado sai do Agora")
    wait_server((order, ["cons"]), "o escondido no servidor")
    # Voltar à ordem de sempre: só a ordem
    await pg.click("dialog[open] .ord-voltar")
    await pg.wait_for_function("document.querySelector('dialog[open] .ord-voltar').disabled")
    wait_server(([], ["cons"]), "volta só a ordem; o escondido continua")
    r.eq(await pg.evaluate(SCREEN), [x for x in CARDS if x != "cons"], "o Agora na ordem de sempre, sem o escondido")
    s = r.data()["settings"]
    r.eq((s.get("graficos_ordem", []), s.get("graficos_ocultos", [])), ([], []), "a ordem dos Gráficos não muda")
    await pg.keyboard.press("Escape")
    await pg.wait_for_selector("dialog[open]", state="detached")
    r.api("PUT", "api/settings", {"agora_ocultos": ["x", "comodos", "comodos"], "agora_ordem": list(IDS)})
    wait_server(([], ["comodos"]), "o servidor guarda só os cartões que existem; a ordem de sempre fica vazia")
    await b.close()


if __name__ == "__main__":
    main("e2e_now_order", body)
