# CronologIA 1.240.0: a Mesada pelos pontos: a chave e os valores em Configurações › Opções › Placar, o cartão Mesada em
# Recompensas, o que falta na Tela cheia e o placar que fecha e manda para o cofrinho, com um GerencIA de mentira. Em 390, 320
# e 1280 px, no claro e no escuro. Pessoas e valores inventados.
import os, sys, asyncio, json, threading, datetime
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright
from more_lib import open_more

SAFE_BOXES = [{"nome": "Davi", "saldo": 33.2, "quer": "Patins", "custa": 180, "falta": 146.8}]
REQUESTS = []
class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, content):
        body = json.dumps(content).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(body))); self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        self.send({"hoje": datetime.date.today().isoformat(), "contas": [], "categorias": [], "repete": [], "no_mes": [], "cofrinhos": SAFE_BOXES})
    def do_POST(self):
        c = json.loads(self.rfile.read(int(self.headers["content-length"])))
        REQUESTS.append((self.path, c))
        d = next((x for x in SAFE_BOXES if x["nome"] == c["pessoa"]), None)
        if not d: d = {"nome": c["pessoa"], "saldo": 0}; SAFE_BOXES.append(d)
        d["saldo"] = round(d["saldo"] + c["valor"], 2)
        if d.get("custa"): d["falta"] = round(d["custa"] - d["saldo"], 2)
        self.send({"ok": True})

srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()
today = datetime.date.today()
sec = today - datetime.timedelta(days=today.weekday())
p0 = sec - datetime.timedelta(days=7)
middle = lambda d: f"{d.isoformat()}T12:00:00-03:00"
extra = lambda k, d, who, n: {"key": f"extra|{k}", "at": middle(d), "who": who, "points": n, "title": "Lavou o carro", "kind": "extra"}
st = Stack("crmes", data={
    "app": {"gerencia_on": True, "week_start": 1, "score": {"enabled": True, "participants": ["Davi", "Aurora"], "period": "semana", "mesada": {"on": True, "pessoas": {"Davi": {"fixo": 5, "ponto": 0.5}}}}},
    "score": {"current": {"key": p0.isoformat(), "start": p0.isoformat(), "end": sec.isoformat()},
              "entries": [extra("a", p0, "Davi", 30), extra("b", p0, "Aurora", 1)]}})
os.makedirs(f"{st.dir}/share/gerencia", exist_ok=True)
Path(f"{st.dir}/share/gerencia/integracao.json").write_text(json.dumps({"app": "gerencia", "nome": "GerencIA", "url": f"http://127.0.0.1:{srv.server_port}", "ip_url": None, "chave": "segredo", "versao": "1.209.0"}))
WIDE = "() => document.documentElement.scrollWidth > innerWidth + 1"
plain = lambda t: " ".join(t.split())

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        for w, h, theme_name in ((390, 844, "light"), (320, 700, "dark"), (1280, 900, "light")):
            tag = f"{w} px"
            ctx = await b.new_context(viewport={"width": w, "height": h}, color_scheme=theme_name, timezone_id="America/Sao_Paulo", locale="pt-BR")
            ctx.set_default_timeout(8000)
            A = await ctx.new_page()
            A.on("pageerror", lambda e: errs.append(str(e)))
            await A.goto(URL)
            a = A.locator("cronologia-app")
            if w == 390:
                await wait_for(lambda: any(c.get("ref") for _, c in REQUESTS), "o placar fechou e mandou a mesada", tries=60)
                refs = [c for _, c in REQUESTS if c.get("ref")]
                check(len(refs) == 1 and refs[0]["pessoa"] == "Davi" and refs[0]["valor"] == 20 and refs[0]["ref"] == f"{p0}|{sec}|Davi", f"o fixo e os 30 pontos: R$ 20,00, uma vez ({refs})")
                await wait_for(lambda: any("Mesada: Davi R$" in (n.get("message") or "") for n in st.notifications()), "o resultado no celular diz a mesada")
            await a.locator(".side-link" if w == 1280 else ".tab", has_text="Recompensas").first.click()
            card = a.locator("#mesada")
            await card.wait_for(timeout=15000)
            async def paid(): return "53,20" in await card.inner_text()
            await wait_for(paid, f"{tag}: o cofrinho já com a mesada")
            t = plain(await card.inner_text())
            check("Mesada desta semana" in t and "No cofrinho: R$ 53,20" in t and "Faltam R$ 126,80 para Patins" in t, f"{tag}: o cartão Mesada ({t})")
            check(not await A.evaluate(WIDE), f"{tag}: nada passa da largura")
            await card.scroll_into_view_if_needed()
            await A.wait_for_timeout(300)
            await card.screenshot(path=f"{SP}/shots/cr_mesada_cartao_{w}.png")
            await open_more(a, "Opções"); await A.wait_for_timeout(600)
            op = a.locator("#placar .allowance-op")
            if not await op.count():
                await a.locator("#placar .fold-head, #placar .sec-head").first.click(); await A.wait_for_timeout(400)
            await op.scroll_into_view_if_needed()
            field = a.locator("input[aria-label='Por ponto, Aurora']")
            check(await a.locator("input[aria-label='Por semana, Davi']").input_value() == "5,00", f"{tag}: o valor guardado")
            cx = [await x.bounding_box() for x in await op.locator(".allowance-fields").first.locator(".money").all()]
            check(abs(cx[0]["width"] - cx[1]["width"]) < 1 and cx[0]["height"] >= 50 and cx[0]["x"] == cx[1]["x"], f"{tag}: os dois campos iguais e alinhados ({cx})")
            check(await op.locator("input").evaluate_all("(l) => l.every((i) => i.scrollWidth <= i.clientWidth + 1)"), f"{tag}: o valor inteiro no campo")
            check(not await A.evaluate(WIDE), f"{tag}: Configurações, nada passa da largura")
            await A.wait_for_timeout(300)
            await a.locator("#placar").screenshot(path=f"{SP}/shots/cr_mesada_opcao_{w}.png")
            if w == 390:
                await field.fill("0,25"); await field.press("Tab")
                await wait_for(lambda: any(c["pessoa"] == "Aurora" and c["valor"] == 0 for _, c in REQUESTS), "quem ganhou uma mesada já tem o cofrinho")
            await ctx.close()
        ctx = await b.new_context(viewport={"width": 1280, "height": 800}, timezone_id="America/Sao_Paulo", locale="pt-BR")
        ctx.set_default_timeout(8000)
        A = await ctx.new_page(); A.on("pageerror", lambda e: errs.append(str(e)))
        await A.goto(f"{URL}?painel=1"); a = A.locator("cronologia-app")  # a Tela cheia, como no CorrerIA
        await a.locator("#placar-agora").wait_for(timeout=15000); await A.wait_for_timeout(500)
        target = a.locator("#placar-agora")
        check(await target.count() == 1 and "Faltam R$ 126,80 para Patins" in plain(await target.inner_text()), "Tela cheia: o Placar diz quanto falta")
        await target.screenshot(path=f"{SP}/shots/cr_mesada_cheia.png")
        check(not errs, f"sem erro na página {errs[:2]}")
        await b.close()

try:
    asyncio.run(main())
finally:
    st.stop()
summary()
