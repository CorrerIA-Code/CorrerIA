# EconomIA: na Conversa, a pergunta de como usar o app traz a tela de que a resposta fala, com o Abrir, que fecha a Conversa, abre a tela, a aba e o
# cartão e mostra o lugar; a pergunta das compras não leva o manual; o endereço /ir/… (a Conversa do CorrerIA) faz o mesmo; e todo caminho escrito no
# manual existe na tela. 390 px escuro, 320 px claro e 1280 px claro.
import asyncio
import os
import sys

from playwright.async_api import async_playwright

from base_e2e import CEP, App, FakeHA, check, waits, state, page, summary, shot

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "app"))
from shared import manual  # noqa: E402

PHOTO = ["Mais", "Configurações", "Opções", "Lista de compras"]
QUESTION = "Como faço para ver a foto do que a gente compra?"
CONFIG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados"], "ia": {"conversa": "ai_task.claude"}, "lista": [{"produto": "Café Serra Azul 500 g"}]}
OF_HA = {"Aplicativo complementar", "Assistentes de voz", "Dispositivos e serviços", "Aplicativos", "Pessoas", "Tags", "Sistema"}  # telas do próprio Home Assistant
OPENS = """async (nomes) => { const mapa = abreCaminho.mapa(), sabe = abreCaminho.sabe(nomes, mapa); if (!sabe) return 'sem tela';
  const el = await abreCaminho.ir(nomes, Object.assign(mapa, {espera: 600})), d = (t) => t.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase();
  return !sabe.resto.length || (el && d(el.textContent).includes(d(nomes[nomes.length - 1]))) ? '' : 'não achei'; }"""
CARD_ITEM = """() => { const h = [...document.querySelectorAll('#mp-opcoes h2, #mp-opcoes h3')].find((x) => x.textContent.trim() === 'Lista de compras' && x.getClientRects().length); if (!h) return null;
  const r = h.getBoundingClientRect(); return {vista: r.top >= 0 && r.bottom <= innerHeight, chat: !document.getElementById('chat').hidden}; }"""
BALLOON = '[data-acao="chat"]:visible'
REQUESTS = []


def answers(body):
    REQUESTS.append(body["instructions"])
    if "Como faço" in body["instructions"].rsplit("\nPessoa: ", 1)[-1]:
        return {"resposta": "Ligue a Foto do que vocês compram em Mais › Configurações › Opções › Lista de compras.", "acoes": []}
    return {"resposta": "Falta o café.", "acoes": []}


async def main():
    ha = FakeHA()
    ha.task_ai("ai_task.claude", "Claude")
    ha.ai_answers("Conversa", answers)
    ha.states["stt.home_assistant_cloud"] = state("stt.home_assistant_cloud", "unknown", friendly_name="Home Assistant Cloud")  # a escolha da fala para texto só aparece com uma
    ha.pipelines = {"pipelines": [{"id": "p1", "name": "Casa", "stt_engine": "stt.home_assistant_cloud", "stt_language": "pt-BR"}], "preferred_pipeline": "p1"}
    with App(CONFIG, fetch=False, ha=ha, env={"OFERTAS_HOST": "a1b2c3d4-ofertas-do-bairro"}) as app:  # como na casa: o Atalho no celular aparece
        async with async_playwright() as p:
            for width, height, dark_tone in ((390, 844, True), (320, 700, False), (1280, 860, False)):
                b, pg = await page(p, width, height, dark_tone, tap=width < 1000)
                await pg.goto(app.url)
                await pg.locator(BALLOON).first.wait_for()
                await pg.locator(BALLOON).first.click()
                await pg.click("#chatTxt")
                await pg.fill("#chatTxt", QUESTION)
                await pg.click("#chatEnv")
                await waits(pg, "() => !!document.querySelector('.chat-msg-screen')")
                txt = (await pg.locator(".chat-msg-screen").inner_text()).split("\n")
                check(txt == ["Lista de compras", "Mais › Configurações › Opções", "Abrir"], f"{width}: a tela da resposta, com o Abrir ({txt})")
                check(await pg.evaluate("""() => { const m = document.querySelector('.chat-msg-body.ai-mark:last-child').getBoundingClientRect(), t = document.querySelector('.chat-msg-screen').getBoundingClientRect(),
                    x = document.querySelector('.chat-msg-screen button').getBoundingClientRect(); return t.right <= m.right && x.right <= t.right && x.height >= 44; }"""), f"{width}: nada passa da largura")
                await shot(pg, f"como-usar-resposta-{width}")
                await pg.click(".chat-msg-screen [data-chat-tela]")
                await waits(pg, "() => document.getElementById('chat').hidden")
                await pg.wait_for_timeout(700)
                c = await pg.evaluate(CARD_ITEM)
                check(c == {"vista": True, "chat": False}, f"{width}: o Abrir leva ao cartão, à vista ({c})")
                await shot(pg, f"como-usar-abriu-{width}")
                if width == 390:
                    check("Manual do EconomIA:\n[Foto do que vocês compram]" in REQUESTS[-1] and "O que está ligado agora: {" in REQUESTS[-1], "o manual e o que está ligado vão no pedido")
                    await pg.reload()
                    await pg.locator(BALLOON).first.wait_for()
                    await pg.locator(BALLOON).first.click()
                    check(await pg.locator(".chat-msg-screen").count() == 1, "depois de recarregar, o Abrir continua na resposta")
                    await pg.click("#chatTxt")
                    await pg.fill("#chatTxt", "O que falta comprar?")
                    await pg.click("#chatEnv")
                    await waits(pg, "() => document.querySelectorAll('.chat-msg-body.ai-mark:not(.thinking)').length === 2")
                    check("Manual do EconomIA" not in REQUESTS[-1] and await pg.locator(".chat-msg-screen").count() == 1, "a pergunta das compras não leva o manual")
                    bad = []
                    for names in manual.Manual("EconomIA").known_items():
                        r = await pg.evaluate(OPENS, list(names))
                        if r and not (r == "sem tela" and names[2:3] and names[2] in OF_HA):
                            bad.append(" › ".join(names) + ": " + r)
                    check(not bad, f"os caminhos do manual existem na tela ({bad})")
                check(not pg.errors, f"{width}: sem erro na página ({pg.errors})")
                await b.close()
            # o Abrir da Conversa do CorrerIA, pelo endereço que o Home Assistant passa; um endereço quebrado não faz nada
            b, pg = await page(p, 1280, 860)
            await pg.route("**/casa-falsa.html", lambda r: r.fulfill(content_type="text/html", body="<iframe id='app' src='/' style='width:1200px;height:760px'></iframe>"))
            await pg.goto(app.url.rstrip("/") + "/casa-falsa.html")
            q = pg.frame_locator("#app")
            await q.locator(BALLOON).first.wait_for()
            for cam in ("/ir/%", "/ir/Mais/Configura%C3%A7%C3%B5es/Op%C3%A7%C3%B5es/Lista%20de%20compras"):
                await pg.evaluate("(p) => document.querySelector('#app').contentWindow.postMessage({type: 'home-assistant/properties', route: {path: p}}, '*')", cam)
            await q.locator("#mp-opcoes").wait_for()
            check(await q.locator("#mp-opcoes").is_visible(), "o endereço /ir/… abre a tela")
            await b.close()
    st = app.S.use_tool("como_usar", {"pergunta": "foto do que a gente compra"})
    check("Telas: Mais › Configurações › Opções › Lista de compras" in st, "a ferramenta como_usar diz a tela")
    try:
        app.S.use_tool("como_usar", {"pergunta": " "})
        check(False, "sem a pergunta, recusa")
    except app.S.ToolError as e:
        check(str(e) == "pergunta: o que a pessoa quer saber fazer no EconomIA.", f"sem a pergunta, recusa ({e})")
    summary()


asyncio.run(main())
