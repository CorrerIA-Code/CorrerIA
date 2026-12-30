"""O Claude e o Gemini do CorrerIA nas caixas das IAs (Integrações). Com «Usar com o CorrerIA» ligado e o central.json, as caixas Para conversar e
Para ler fotos e PDFs mostram «Claude pelo CorrerIA» e «Gemini pelo CorrerIA» (a de pesquisar, não); escolhido, a Conversa vai pelo CorrerIA (de
mentira, sem rede) e o Uso da IA mostra os tokens e o custo; o central.json some, «Verificar de novo»: a escolhida fica na caixa só com o nome,
que cabe fechada no celular de 390 px, e o porquê vai no alto do cartão. Com o CorrerIA que pesquisa (gerar.pesquisar), a caixa Para pesquisar na
internet também mostra os dois e a busca vai com o pesquisar; com o CorrerIA antigo, não, e a escolhida para pesquisar fica na caixa só com o
nome. Dados inventados."""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from e2e_lib import OVERFLOW, SIZES, TMP, main

SIZES["c390"] = (390, 844, True)  # um celular comum
REQUESTS = []
CENTRAL_INVOICE = "Claude, Gemini e ChatGPT pelo CorrerIA: o consumo e o custo ficam no Uso da IA do CorrerIA; o limite de cada módulo, em Chaves para os módulos."
GEMINI = "Gemini: veja o consumo e o limite no Google AI Studio, em Dashboard › Usage. O saldo fica em Billing."
NOTES = "[...document.querySelectorAll('#p-usage .usage-remark')].flatMap(p => p.innerHTML.split('<br>')).map(l => l.replace(/<[^>]+>/g, '').trim())"
LEFT = "O Claude pelo CorrerIA não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os módulos no CorrerIA."
# Embaixo da caixa de pesquisar, com o CorrerIA antigo (a de conversar pelo CorrerIA) e com o que pesquisa
OLD_INVOICE = "Para o Claude pelo CorrerIA pesquisar na internet, atualize o CorrerIA. Ou escolha aqui uma IA do Home Assistant com a busca na web."
RESEARCH_NOTE = "Para pesquisar, as IAs do Home Assistant precisam da busca na web ligada lá."
PRICE = {"preco_medio": 980, "preco_min": 850, "preco_max": 1100, "resumo": "A média dos anúncios de usados."}
# o texto da opção escolhida cabe na caixa fechada (sem a seta): a largura do texto na fonte da caixa
FITS = """(sel) => { const s = document.querySelector(sel), c = getComputedStyle(s), o = s.options[s.selectedIndex];
  const g = document.createElement('canvas').getContext('2d'); g.font = `${c.fontWeight} ${c.fontSize} ${c.fontFamily}`;
  const livre = s.clientWidth - parseFloat(c.paddingLeft) - parseFloat(c.paddingRight);
  return { texto: o.textContent, largura: Math.ceil(g.measureText(o.textContent).width), livre: Math.floor(livre) }; }"""


class Correria(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        REQUESTS.append((self.path, self.headers.get("X-App"), body))
        out = {"data": PRICE if body.get("pesquisar") else "A casa tem 38 itens.", "ia": body.get("ia"), "modelo": "modelo-de-teste",
               "uso": {"entrada": 1800, "saida": 200, "custo_usd": 0.0042}}
        datum = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(datum)))
        self.end_headers()
        self.wfile.write(datum)


def txt(s):
    return " ".join((s or "").replace("\xa0", " ").split())


async def options(pg, k):
    return await pg.evaluate(f"[...document.querySelectorAll('[data-input={k}] option')].map(o => o.textContent.trim())")


async def body(r, p):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Correria)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    central = os.path.join(TMP, f"central-{os.getpid()}.json")

    def write(do_research=False, chatgpt=False):  # chatgpt: o CorrerIA 1.195.0; pesquisar: o CorrerIA 1.138.0 (o gerar.pesquisar); sem ele, o antigo
        with open(central, "w", encoding="utf-8") as f:
            json.dump({"versao": 1, "url": url, "ip_url": None, "gerar": {"rota": "/api/central/gerar", **({"pesquisar": True} if do_research else {})},
                       "ia": [{"id": "correria.claude", "nome": "Claude (pelo CorrerIA)", "modelo": "modelo-claude"},
                              {"id": "correria.gemini", "nome": "Gemini (pelo CorrerIA)", "modelo": "modelo-gemini"},
                              *([{"id": "correria.chatgpt", "nome": "ChatGPT (pelo CorrerIA)", "modelo": "modelo-chatgpt"}] if chatgpt else [])],
                       **({"falas": {"rota": "/api/central/transcrever", "ia": [{"id": i, "nome": i} for i in ("correria.gemini", "correria.chatgpt")]}} if chatgpt else {}),
                       "transcrever": {"id": "correria.gemini", "nome": "Gemini (pelo CorrerIA)", "rota": "/api/central/transcrever", "aviso": "O áudio vai para o Google, na frase da tabela."}}, f)
    write()
    r.start(search=False, env={"INV_CENTRAL": central})
    b = await r.browser(p)
    ctx, pg = await r.page(b, "c390", "dark", accent="azul")
    # -- sem a opção CorrerIA: nada do CorrerIA nas caixas
    await r.open(pg, "#/config/integracoes", ".more-tabs")
    await pg.wait_for_selector('#p-ai [data-input="ai-chat"]', timeout=10000)
    r.eq(await options(pg, "ai-chat"), ["Padrão do Home Assistant", "IA simulada (teste)"], "sem «Usar com o CorrerIA»: só as do Home Assistant")
    r.eq(await pg.text_content("#p-ai .lead"), "Usa a IA do Home Assistant.", "sem «Usar com o CorrerIA», o texto de cima não fala das de lá")
    # -- liga «Usar com o CorrerIA»: as entradas vêm
    await pg.locator('label.switch:has([data-input="correria-on"])').click()
    await pg.locator(".toast", has_text="CorrerIA ligado").wait_for(timeout=5000)
    await pg.wait_for_selector('[data-input="ai-chat"] option[value="correria.claude"]', state="attached", timeout=10000)
    r.eq(await options(pg, "ai-chat"), ["Padrão do Home Assistant", "IA simulada (teste)", "Claude pelo CorrerIA", "Gemini pelo CorrerIA"],
         "Para conversar: o Claude e o Gemini pelo CorrerIA, no fim")
    r.eq(await options(pg, "ai-entity"), ["Igual à de conversar", "IA simulada (teste)", "Claude pelo CorrerIA", "Gemini pelo CorrerIA"],
         "Para ler fotos e PDFs: também")
    r.check(not any("CorrerIA" in o for o in await options(pg, "ai-search")), "Para pesquisar na internet: não (pelo CorrerIA, a IA não busca na web)")
    await pg.select_option('[data-input="ai-chat"]', "correria.claude")
    await pg.locator(".toast", has_text="IA para conversar atualizada").wait_for(timeout=5000)
    r.eq(r.data()["settings"]["ai_chat"], "correria.claude", "a escolha fica gravada")
    await pg.wait_for_selector("#p-ai .status.ok", timeout=5000)
    r.check("Usando Claude pelo CorrerIA." in txt(await pg.text_content("#p-ai .sub-box")), "o cartão diz qual")
    await pg.locator('[data-input="ai-chat"]').scroll_into_view_if_needed()
    await r.shot(pg, "central-caixas")
    # -- 1.221.0: o Gemini do CorrerIA na fala para texto; escolhido, a tela diz para onde o áudio vai
    await pg.wait_for_selector('[data-input="voice-stt"] option[value="correria.gemini"]', state="attached", timeout=10000)
    r.eq((await options(pg, "voice-stt"))[-1], "Gemini pelo CorrerIA", "Falar: o Gemini no fim da lista")
    r.eq(await pg.locator('[data-slot="voice-panel"] .help').count(), 0, "sem a nota do áudio")
    await pg.select_option('[data-input="voice-stt"]', "correria.gemini")
    await pg.locator(".toast", has_text="Falar agora transcreve com Gemini pelo CorrerIA").wait_for(timeout=5000)
    r.eq(txt(await pg.text_content('[data-slot="voice-panel"] .help')), "O áudio vai para o Google, na frase da tabela.", "a nota: para onde o áudio vai")
    r.check(await pg.evaluate(OVERFLOW), "Falar pelo Gemini: nada passa da largura")
    await pg.locator('[data-input="voice-stt"]').scroll_into_view_if_needed()
    await r.shot(pg, "central-falar")
    # -- 1.244.0: o ChatGPT, nas caixas das IAs e na fala para texto
    write(chatgpt=True)
    await r.open(pg, "#/", ".tag, .welcome, .rooms, .kpis")
    await r.open(pg, "#/config/integracoes", ".more-tabs")
    await pg.wait_for_selector('[data-input="voice-stt"] option[value="correria.chatgpt"]', state="attached", timeout=10000)
    await pg.wait_for_selector('[data-input="ai-chat"] option[value="correria.chatgpt"]', state="attached", timeout=10000)
    r.eq((await options(pg, "ai-chat"))[-3:], ["Claude pelo CorrerIA", "Gemini pelo CorrerIA", "ChatGPT pelo CorrerIA"], "as três pelo CorrerIA")
    r.check("Usa a IA do Home Assistant ou o Claude, o Gemini e o ChatGPT pelo CorrerIA." in txt(await pg.text_content("#p-ai")), "o texto de cima diz as três")
    await pg.select_option('[data-input="voice-stt"]', "correria.chatgpt")
    await pg.locator(".toast", has_text="Falar agora transcreve com ChatGPT pelo CorrerIA").wait_for(timeout=5000)
    r.eq(txt(await pg.text_content('[data-slot="voice-panel"] .help')), "O áudio vai para a OpenAI.", "o ChatGPT: para onde o áudio vai")
    r.check(await pg.evaluate(OVERFLOW), "Falar pelo ChatGPT: nada passa da largura")
    write()
    await pg.select_option('[data-input="voice-stt"]', "")
    await pg.wait_for_function("() => !document.querySelector('[data-slot=\"voice-panel\"] .help')")
    # -- a Conversa vai pelo CorrerIA
    await r.open(pg, "#/", ".tag, .welcome, .rooms, .kpis")
    await pg.click(".chat-top")
    await pg.wait_for_selector("dialog.chat textarea")
    await pg.fill("dialog.chat textarea", "Quantos itens tem a casa?")
    await pg.click('dialog.chat .chat-in button[type="submit"]')
    await pg.wait_for_selector("dialog.chat .msg.ai:not(.typing)", timeout=15000)
    r.check("A casa tem 38 itens." in txt(await pg.text_content("dialog.chat .msg.ai:not(.typing)")), "a resposta do CorrerIA na Conversa")
    r.eq([(c, a, x["ia"]) for c, a, x in REQUESTS], [("/api/central/gerar", "inventario", "correria.claude")], "um pedido à central, com o X-App daqui")
    await pg.keyboard.press("Escape")
    await pg.wait_for_timeout(300)
    # -- o Uso da IA: os tokens de verdade, o custo e onde ver o consumo
    await r.open(pg, "#/config/integracoes", ".more-tabs")
    await pg.wait_for_selector(".usage-last", timeout=10000)
    await pg.click(".usage-last summary")
    last = txt(await pg.text_content(".usage-last li"))
    r.check("Conversa por chat" in last and "Claude pelo CorrerIA" in last and "2 mil tokens" in last and "≈" not in last and "US$ 0,0042" in last,
            f"Uso da IA: a chamada com o Claude, os tokens de verdade e o custo ({last})")
    help_ = " ".join(await pg.evaluate(NOTES))  # As notas são parágrafos .usage-remark
    r.check("o consumo e o custo ficam no Uso da IA do CorrerIA" in help_ and "Claude Console" not in help_, f"a nota do CorrerIA, sem a do Claude Console ({help_[:90]})")
    await pg.evaluate("document.querySelector('#p-usage').scrollIntoView()")
    await r.shot(pg, "central-uso")
    # As IAs em uso todas pelo CorrerIA: só a nota do CorrerIA, mesmo com pedidos de antes ao Gemini do Home Assistant no mês; a de pesquisar pelo
    # Home Assistant: a nota do Gemini também
    u = r.app.kept("uso_ia")
    for d in u["days"].values():
        d.setdefault("entities", {})["ai_task.google_ai_task"] = 2
    r.app.stash("uso_ia", u)
    await r.open(pg, "#/config/integracoes", ".more-tabs")
    await pg.wait_for_selector(".usage-last", timeout=10000)
    r.eq(await pg.evaluate(NOTES), [CENTRAL_INVOICE], "todas pelo CorrerIA: só a nota do CorrerIA (o Gemini de antes não conta; 1.205.0: sem a do custo estimado)")
    r.api("PUT", "api/settings", {"ai_search": "ai_task.simulado"})
    await r.open(pg, "#/config/integracoes", ".more-tabs")
    await pg.wait_for_selector(".usage-last", timeout=10000)
    r.eq(await pg.evaluate(NOTES), [CENTRAL_INVOICE, GEMINI], "a de pesquisar pelo Home Assistant: a nota do Gemini também")
    r.eq(await pg.evaluate("document.querySelector('#p-usage .usage-last').nextElementSibling"), None, "e os Últimos pedidos continuam por último")
    r.api("PUT", "api/settings", {"ai_search": ""})
    await r.open(pg, "#/config/integracoes", ".more-tabs")
    await pg.wait_for_selector("#p-ai .status.ok", timeout=8000)
    # -- 1.188.0: o CorrerIA antigo não pesquisa; a frase embaixo da caixa diz para atualizar
    note = lambda: pg.evaluate("document.querySelector('[data-input=ai-search]').closest('.field').querySelector('.help').textContent")  # noqa: E731
    r.eq(txt(await note()), OLD_INVOICE, "o CorrerIA antigo: a frase diz para atualizar o CorrerIA")
    # o CorrerIA que pesquisa: a caixa de pesquisar também mostra os dois, e a busca vai com o pesquisar, sem anexos
    write(do_research=True)
    await pg.locator('#p-ai [data-act="ai-refresh"]').click()
    await pg.wait_for_selector('[data-input="ai-search"] option[value="correria.gemini"]', state="attached", timeout=8000)
    r.eq(await options(pg, "ai-search"), ["Igual à de conversar", "IA simulada (teste)", "Claude pelo CorrerIA", "Gemini pelo CorrerIA", "Assistente simulado (teste)"],
         "Para pesquisar na internet: o Claude e o Gemini pelo CorrerIA, com o mesmo nome das outras caixas")
    r.eq(txt(await note()), RESEARCH_NOTE, "a frase fala só das IAs do Home Assistant")
    await pg.select_option('[data-input="ai-search"]', "correria.gemini")
    await pg.locator(".toast", has_text="IA para pesquisar na internet atualizada").wait_for(timeout=5000)
    r.eq(r.data()["settings"]["ai_search"], "correria.gemini", "a de pesquisar fica gravada")
    r.check(await pg.evaluate(OVERFLOW), "o cartão sem rolagem para o lado")
    await pg.locator('[data-input="ai-search"]').scroll_into_view_if_needed()
    await r.shot(pg, "central-pesquisar")
    tv = r.api("POST", "/api/items", {"room": "sala", "name": "TV de exemplo", "cat": "eletronicos"})["item"]

    async def grocery():
        jid = r.api("POST", "api/mercado", {"item": tv["id"]})["id"]
        for _ in range(100):
            job = r.api("GET", f"api/mercado/{jid}")
            if job["stage"] != "busy":
                return job
            await pg.wait_for_timeout(100)
        return job
    before = len(REQUESTS)
    job = await grocery()
    body = REQUESTS[-1][2]
    r.eq((job["stage"], len(REQUESTS) - before, body["task_name"], body["ia"], body.get("pesquisar"), "anexos" in body),
         ("done", 1, "InventarIA: Preço de mercado do item", "correria.gemini", True, False), "o preço de mercado pelo Gemini do CorrerIA, com o pesquisar")
    # o CorrerIA voltou a ser o antigo: a escolhida para pesquisar fica na caixa, só com o nome, e nada vai
    write()
    await pg.locator('#p-ai [data-act="ai-refresh"]').click()
    await pg.wait_for_function("() => !document.querySelector('[data-input=ai-search] option[value=\"correria.claude\"]')", timeout=8000)
    LEFT_G = LEFT.replace("Claude", "Gemini")
    r.check(LEFT_G in txt(await pg.text_content("#p-ai .sub-box li .ot")), "o porquê no alto do cartão")
    r.eq(await pg.evaluate("(() => { const s = document.querySelector('[data-input=ai-search]'); return [s.value, s.options[s.selectedIndex].textContent, [...s.options].filter(o => o.value.startsWith('correria.')).length]; })()"),
         ["correria.gemini", "Gemini pelo CorrerIA", 1], "a escolhida fica na caixa só com o nome; as do CorrerIA saem dela")
    before = len(REQUESTS)
    job = await grocery()
    r.eq((job["stage"], job["msg"], len(REQUESTS)), ("error", LEFT_G, before), "nada vai, nem outra IA no lugar")
    await r.shot(pg, "central-pesquisar-saiu")
    r.api("PUT", "api/settings", {"ai_search": ""})
    await r.open(pg, "#/config/integracoes", ".more-tabs")
    await pg.wait_for_selector("#p-ai .status.ok", timeout=8000)
    # -- o central.json some (a chave saiu do CorrerIA): Verificar de novo
    os.unlink(central)
    await pg.locator('#p-ai [data-act="ai-refresh"]').click()
    await pg.wait_for_selector("#p-ai .status.bad", timeout=8000)
    top = txt(await pg.text_content("#p-ai .sub-box li .ot"))
    r.check(LEFT in top, f"o porquê no alto do cartão ({top[:80]})")
    r.eq(await pg.evaluate("(() => { const s = document.querySelector('[data-input=ai-chat]'); return [s.value, s.options[s.selectedIndex].textContent]; })()"),
         ["correria.claude", "Claude pelo CorrerIA"], "a escolhida fica na caixa, só com o nome (sem «(não encontrada)»)")
    fits = await pg.evaluate(FITS, '[data-input="ai-chat"]')
    r.check(fits["largura"] <= fits["livre"], f"390 px: o nome cabe na caixa fechada ({fits})")
    r.check(await pg.evaluate(OVERFLOW), "o cartão sem rolagem para o lado")
    await pg.locator('[data-input="ai-chat"]').scroll_into_view_if_needed()
    await r.shot(pg, "central-saiu")
    # nunca outra no lugar: a Conversa diz por quê
    before = len(REQUESTS)
    st, _, out = r.app.request("POST", "api/chat", {"messages": [{"role": "user", "text": "oi"}]})
    r.eq((st, out.get("error")), (409, LEFT), "a Conversa recusa, com o texto")
    r.eq(len(REQUESTS), before, "nada vai ao CorrerIA")
    # tema claro: o mesmo cartão
    ctx2, pg2 = await r.page(b, "c390", "light", accent="azul")
    await r.open(pg2, "#/config/integracoes", ".more-tabs")
    await pg2.wait_for_selector("#p-ai .status.bad", timeout=10000)
    fits = await pg2.evaluate(FITS, '[data-input="ai-chat"]')
    r.check(fits["largura"] <= fits["livre"] and fits["texto"] == "Claude pelo CorrerIA", f"claro: o nome cabe ({fits})")
    await pg2.locator('[data-input="ai-chat"]').scroll_into_view_if_needed()
    await r.shot(pg2, "central-saiu-claro")
    await ctx2.close()
    await ctx.close()
    await b.close()
    srv.shutdown()
    srv.server_close()


main("central", body)
