# CronologIA: o dia da diarista: a opção em Opções, o cartão do Agora (por onde começar, o que falta comprar, o WhatsApp e o copiar), o pagamento em
# Contas a pagar e a guia do eSocial. Com um EconomIA e um GerencIA de mentira. Tudo inventado.
import os, sys, asyncio, datetime, json, threading, urllib.parse
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

P = "calendar.pessoal"
KEY = "k" * 40
requests, accounts = [], []
today = datetime.date.today()
class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, d):
        b = json.dumps(d).encode()
        self.send_response(200); self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        requests.append((self.path, self.headers.get("x-app")))
        self.send({"produtos": ["Água sanitária", "Esponja de aço"]} if "limpeza" in self.path else {"hoje": today.isoformat(), "contas": accounts, "categorias": [], "repete": [], "no_mes": []})
    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["content-length"])))
        requests.append((self.path, d)); accounts.append({"id": "n1", "tipo": "conta", "pago": False, "atrasada": False, "categoria": "", "conta": "", **{k: d.get(k) for k in ("descricao", "valor", "vencimento")}})
        self.send({"ok": True, "id": "n1", "rev": 2})
srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()
st = Stack("crdiarista", data={"app": {"gerencia_on": True, "people": {"Davi": {"cal": P}}, "default_calendar": P}}, app_env={"CRONOLOGIA_DEV_USER_ID": "u-davi", "CRONOLOGIA_DEV_USER_NAME": "Davi"})
def sharing(app, **more):
    os.makedirs(f"{st.dir}/share/{app}", exist_ok=True)
    Path(f"{st.dir}/share/{app}/integracao.json").write_text(json.dumps({"app": app, "nome": app, "url": f"http://127.0.0.1:{srv.server_port}", "ip_url": None, "chave": KEY, "versao": "9.0.0", **more}))
sharing("gerencia", painel="/app/a1b2c3d4_gerencia")
day = lambda n: (today + datetime.timedelta(days=n)).isoformat()
WIDE = "() => document.documentElement.scrollWidth > innerWidth + 1"

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        async def page(w, h, theme_name="light"):
            ctx = await b.new_context(viewport={"width": w, "height": h}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2 if w < 1000 else 1, color_scheme=theme_name, has_touch=w < 1000)
            await ctx.grant_permissions(["clipboard-read", "clipboard-write"])
            ctx.set_default_timeout(8000)
            A = await ctx.new_page(); A.on("pageerror", lambda e: errs.append(str(e)))
            await A.goto(URL); await A.wait_for_timeout(1500)
            return A, A.locator("cronologia-app")
        A, a = await page(390, 844)
        card, options = a.locator("#diarista"), a.locator("#dia-diarista")
        async def txt(loc): return " ".join((await loc.inner_text()).split())
        async def goes(route, pg=None): await (pg or a).evaluate("(e, r) => e._go(r)", route); await A.wait_for_timeout(600)
        async def photo(name, loc, pg=None):
            await loc.scroll_into_view_if_needed(); await (pg or A).wait_for_timeout(300); await (pg or A).screenshot(path=f"{SP}/shots/crdiarista-{name}.png")
        kept = lambda: st.stored()["app"].get("diarista") or {}

        # a casa: uma rotina atrasada em cada cômodo e a diarista amanhã
        for name, room in (("Limpar o box", "Banheiro"), ("Lavar o piso", "Banheiro"), ("Limpar o forno", "Cozinha")):
            st.create(P, {"summary": name, "dtstart": day(-3), "dtend": day(-2), "rrule": "FREQ=DAILY", "description": f"#rotina\nCômodo: {room}"})
        st.create(P, {"summary": "Diarista", "dtstart": f"{day(1)}T08:00:00", "dtend": f"{day(1)}T16:00:00"})
        await A.wait_for_timeout(1500)
        check(await card.count() == 0, "desligado: nada no Agora")
        await goes("/config/opcoes"); await options.wait_for()
        check(await options.locator(".field").count() == 0, "desligado: só a chave")
        await photo("desligado", options)
        await options.locator(".switch").first.click()
        await wait_for(lambda: kept().get("on") is True, "ligado")
        await wait_for(lambda: options.locator("[data-sem-economia]").count(), "sem o EconomIA: o que ligar lá")
        await options.locator("#cleaner-phone").fill("51 99999-1234"); await options.locator("#cleaner-phone").blur()
        await wait_for(lambda: kept().get("fone") == "5551999991234", "o telefone, com o país")
        check(await options.locator("#cleaner-phone").input_value() == "(51) 99999-1234", "e escrito como se lê")
        await options.locator(".switch-row", has_text="Pôr o pagamento no GerencIA").locator(".switch").click()
        await options.locator("#cleaner-value").fill("180,50"); await options.locator("#cleaner-value").blur()
        await wait_for(lambda: kept().get("valor") == 180.5, "o valor do dia")
        # o dia da guia: em cinza, o da tabela, que aparece em Dados › Tabelas com a diarista ligada
        await wait_for(lambda: options.locator("#cleaner-day[placeholder='20']").count(), "o dia da lei, em cinza")
        await options.locator("#cleaner-day").fill("7"); await options.locator("#cleaner-day").blur()
        await wait_for(lambda: kept().get("dia") == 7, "o dia da pessoa")
        check(round((await options.locator("#cleaner-day").bounding_box())["height"]) == round((await options.locator("#cleaner-word").bounding_box())["height"]), "o campo como os outros")
        await photo("opcoes", options)
        await goes("/config/dados")
        await wait_for(lambda: A.locator("#tabelas").count(), "o cartão Tabelas")
        check("Guia do eSocial" in await txt(A.locator("#tabelas")) and "vacinas" not in await txt(A.locator("#tabelas")), "só a tabela que a casa usa")
        await photo("tabelas", A.locator("#tabelas"))
        await goes("/config/opcoes"); await options.wait_for()
        await A.set_viewport_size({"width": 320, "height": 844}); await A.wait_for_timeout(300)
        check(not await A.evaluate(WIDE), "320 px: nada passa da largura nas opções")
        await photo("opcoes-320", options); await A.set_viewport_size({"width": 390, "height": 844})

        # o EconomIA passa a dizer os produtos
        sharing("economia", compras="/api/integracao/compras", compras_de=["CronologIA"], limpeza="/api/integracao/limpeza")
        await goes("/agora"); await card.wait_for()
        await wait_for(lambda: ("/api/integracao/limpeza", "CronologIA") in requests, "pergunta ao EconomIA", tries=300)
        await wait_for(lambda: card.locator("text=Esponja de aço").count(), "e o cartão diz o que falta")
        t = await txt(card)
        check("Diarista" in t and "amanhã às 08:00" in t and "Banheiro" in t and "Limpar o forno" in t, f"o cartão ({t!r})")
        link = await card.locator("a.btn", has_text="Mandar no WhatsApp").get_attribute("href")
        check(link.startswith("https://wa.me/5551999991234?text=") and "- Banheiro: " in urllib.parse.unquote(link) and "- Esponja de aço" in urllib.parse.unquote(link), f"o WhatsApp abre com a mensagem pronta ({urllib.parse.unquote(link)!r})")
        await card.locator("button.btn", has_text="Copiar mensagem").click(); await A.wait_for_timeout(300)
        check((await A.evaluate("() => navigator.clipboard.readText()")).replace("\r", "") == urllib.parse.unquote(link.split("text=")[1]), "copia a mesma mensagem")
        check(not [x for x in requests if x[0].endswith("/nova")], "na véspera, nenhuma conta")
        for w in (390, 320):
            await A.set_viewport_size({"width": w, "height": 844}); await A.wait_for_timeout(300)
            clipped = await card.locator(".btn").evaluate_all("(l) => l.filter((x) => x.scrollWidth > x.clientWidth + 1).length")
            check(clipped == 0 and not await A.evaluate(WIDE), f"{w} px: nenhum botão cortado e nada passa da largura")
            await photo(f"cartao-{w}", card)

        # a guia do eSocial (a data depende do dia: a do servidor está em tests/cleaner.test.mjs)
        await A.set_viewport_size({"width": 390, "height": 844})
        await a.evaluate("(e, v) => { e._home = { ...e._home, diarista: { ...e._home.diarista, guia: { mes: '2026-11', vence: v, dias: 1 } } }; }", day(1)); await A.wait_for_timeout(300)
        check("Guia do eSocial" in await txt(card) and "vence amanhã" in await txt(card), "a guia no mesmo cartão")
        await photo("guia", card)
        await card.locator("button.btn", has_text="Já paguei").click()
        await wait_for(lambda: st.stored().get("faxina", {}).get("guia") == "2026-11", "Já paguei: guardado")
        await a.locator(".toast button", has_text="Desfazer").click()
        await wait_for(lambda: st.stored().get("faxina", {}).get("guia") == "", "e o Desfazer")

        # hoje também tem: a conta do dia vai para o GerencIA, uma vez
        st.create(P, {"summary": "Diarista", "dtstart": day(0), "dtend": day(1)})
        await wait_for(lambda: [x for x in requests if x[0].endswith("/nova")], "a conta do dia", tries=300)
        await A.wait_for_timeout(1500)
        new_list = [x[1] for x in requests if x[0].endswith("/nova")]
        check(len(new_list) == 1 and new_list[0]["descricao"] == "Diarista" and new_list[0]["valor"] == 180.5 and new_list[0]["vencimento"] == day(0), f"uma só ({new_list})")
        check("hoje" in await txt(card), "e o cartão é o de hoje")

        # o computador, no escuro
        B, a2 = await page(1280, 900, "dark")
        await a2.locator("#diarista").wait_for(); await photo("pc", a2.locator("#diarista"), B)
        check(not await B.evaluate(WIDE), "1280 px: nada passa da largura")
        await a2.evaluate("(e) => e._go('/config/opcoes')"); await B.wait_for_timeout(600); await photo("pc-opcoes", a2.locator("#dia-diarista"), B)
        check(not errs, f"nenhum erro na página {errs}")
        await b.close()
try:
    asyncio.run(main())
finally:
    st.stop(); srv.shutdown()
summary()
