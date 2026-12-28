# CronologIA: os remédios da viagem, com o navegador e um EconomIA de mentira, no celular (390 px, claro e escuro, e 320 px) e no computador: a chave
# nas Opções, o botão na ficha da viagem (e não no de um dia só, nem na festa que passa da meia-noite), quem vai, a reserva com o Outro, quanto levar
# e quantos faltam, o Pôr na lista com o Desfazer, o que já foi para a mala, o Copiar a lista e o botão dos Dias fora. Tudo inventado.
import os, sys, json, asyncio, datetime, threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

hoje = datetime.date.today()
dia = lambda n: (hoje + datetime.timedelta(days=n)).isoformat()
LISTA = set()


class Economia(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _manda(self, nome, texto=None):
        b = json.dumps({"versao": "1.151.0", "nome": nome, "na_lista": nome in LISTA, **({"texto": texto} if texto else {})}).encode()
        self.send_response(200); self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self._manda(parse_qs(urlsplit(self.path).query)["nome"][0])
    def do_POST(self):
        c = json.loads(self.rfile.read(int(self.headers["content-length"])))
        (LISTA.add if c["acao"] == "lista" else LISTA.discard)(c["nome"])
        self._manda(c["nome"], f"{c['nome']} {'na lista Semanal' if c['acao'] == 'lista' else 'saiu da lista'}.")


srv = ThreadingHTTPServer(("127.0.0.1", 0), Economia)
threading.Thread(target=srv.serve_forever, daemon=True).start()
CAL, REM = "calendar.pessoal", "calendar.remedios"
VIAGEM, MET = "Praia com a família toda", "Metformina 850 mg"
casa = lambda nome, quem, tem, **o: {f"{nome.lower()}|{quem.lower()}": {"nome": nome, "quem": quem, "tem": tem, "em": "2026-12-01T12:00:00.000Z", **o}}
st = Stack("crmala", data={"app": {"people": {"Ana": {}, "Beto": {}, "Maria Aparecida": {}, "Mel": {"pet": True}}}, "estoque": {**casa("Losartana 50 mg", "Ana", 36), **casa(MET, "Ana", 30), **casa("Xarope para a tosse", "Beto", 100)}})
os.makedirs(f"{st.dir}/share/economia", exist_ok=True)
Path(f"{st.dir}/share/economia/integracao.json").write_text(json.dumps({"app": "economia", "url": f"http://127.0.0.1:{srv.server_port}", "ip_url": "", "chave": "k" * 40, "compras": "/api/integracao/compras", "compras_de": ["CronologIA"]}))
# os remédios que o Home Assistant de mentira já traz saem: a casa do teste é só a de baixo
for uid in {e["uid"] for e in st.events(REM, f"{dia(-30)}T00:00:00-03:00", f"{dia(60)}T00:00:00-03:00")}: st._ws({"type": "calendar/event/delete", "entity_id": REM, "uid": uid})
st.create(CAL, {"summary": VIAGEM, "dtstart": dia(12), "dtend": dia(22)})
st.create(CAL, {"summary": "Dentista", "dtstart": dia(3), "dtend": dia(4)})
st.create(CAL, {"summary": "Festa na chácara", "dtstart": f"{dia(5)}T20:00:00", "dtend": f"{dia(6)}T02:00:00"})
def remedio(nome, quem, dose, hora, regra="FREQ=DAILY", de=-3):
    st.create(REM, {"summary": nome, "dtstart": f"{dia(de)}T{hora}:00", "dtend": f"{dia(de)}T{hora[:2]}:{int(hora[3:]) + 15:02d}:00", "description": f"#remedio\nDose: {dose}\nQuem toma: {quem}", **({"rrule": regra} if regra else {})})
remedio("Losartana 50 mg", "Ana", "1 comprimido", "08:00")
for h in ("08:00", "20:00"): remedio(MET, "Ana", "1 comprimido", h)
for h in ("06:00", "14:00", "22:00"): remedio("Xarope para a tosse", "Beto", "5 ml", h, f"FREQ=DAILY;UNTIL={dia(15).replace('-', '')}T235959")
remedio("Vitamina D 2.000 UI", "Maria Aparecida", "2.000 UI", "09:00", "FREQ=WEEKLY")
remedio("Antipulgas", "Mel", "1 pipeta", "10:00", "FREQ=DAILY;INTERVAL=30", 14)
remedio("Dipirona em gotas", "Ana", "30 gotas", "15:00", "", -2)
remedio("Soro para o nariz", "Beto", "", "15:00", "", -10)
LARGA = "() => document.documentElement.scrollWidth > innerWidth + 1"
ABRE = """async (e, nome) => { const [de, ate] = [new Date(), new Date(Date.now() + 60 * 86400000)];
  for (let i = 0; i < 40; i++) { e._store.ensure(de, ate); const ev = e._store.query(de, ate).find((x) => x.summary === nome); if (ev) return void e._openEvent(ev); await new Promise((r) => setTimeout(r, 100)); } }"""
CORTADOS = "(e) => [...e.querySelectorAll('.bring-tx b, .bring-tx small, .pick span, .btn, .dose-btn')].filter((x) => x.scrollWidth > x.clientWidth + 1).map((x) => x.textContent.trim())"
malas = lambda: st.stored().get("malas", {})


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        for n, (w, h, tema) in enumerate(((390, 844, "light"), (390, 844, "dark"), (320, 640, "dark"), (1280, 900, "light"), (1280, 800, "dark"))):
            ctx = await b.new_context(viewport={"width": w, "height": h}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2 if w < 1000 else 1, color_scheme=tema, has_touch=w < 1000, permissions=["clipboard-read", "clipboard-write"])
            ctx.set_default_timeout(8000)
            A = await ctx.new_page(); A.on("pageerror", lambda e: errs.append(str(e)))
            await A.goto(URL); await A.wait_for_timeout(1500)
            a = A.locator("cronologia-app"); janela = a.locator(".sheet"); toast = a.locator(".toast")
            async def foto(nome, loc=None):
                if loc: await loc.scroll_into_view_if_needed()
                await A.wait_for_timeout(300); await A.screenshot(path=f"{SP}/shots/crmala-{nome}-{w}-{tema}.png")
                check(not await A.evaluate(LARGA), f"{w} px: {nome} não passa da largura")
            async def txt(loc): return " ".join((await loc.inner_text()).split())
            item = lambda nome: janela.locator(".mala-item", has_text=nome)
            async def linhas(): return [await txt(x.locator(".bring-tx")) for x in await janela.locator(".mala-item").all()]
            async def abre(nome):
                await a.evaluate(ABRE, nome); await janela.wait_for(); await A.wait_for_timeout(300)
            async def fecha():
                await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(400)
            if n == 0:
                await abre(VIAGEM)
                check(await janela.locator("#mala").count() == 0, "desligado, sem o botão"); await fecha()
                await a.evaluate("(e) => e._go('/config/opcoes')"); await A.wait_for_timeout(700)
                sw = a.locator("#saude-familia input[aria-label='Remédios da viagem']")
                check(not await sw.is_checked(), "a chave, no cartão Família, desligada de início")
                await sw.locator("xpath=..").click()
                await wait_for(lambda: st.stored()["app"].get("mala_on") is True, "a chave ligada")
                await foto("opcoes", sw)
                await a.evaluate("(e) => e._go('/agora')"); await A.wait_for_timeout(500)
                for nome in ("Dentista", "Festa na chácara"):
                    await abre(nome); check(await janela.locator("#mala").count() == 0, f"{nome}: sem o botão"); await fecha()
            else:
                await a.evaluate("(e) => e._go('/agora')"); await A.wait_for_timeout(700)
            await abre(VIAGEM); await foto("ficha", janela.locator("#mala"))
            await janela.locator("#mala").click(); await janela.locator(".mala-item").first.wait_for(); await A.wait_for_timeout(300)
            cortados = await janela.evaluate(CORTADOS)
            check(not cortados, f"{w} px {tema}: nada cortado ({cortados})")
            cx = [round((await x.bounding_box())["x"]) for x in await janela.locator(".mala-item .chk").all()]
            check(len(set(cx)) == 1, f"{w} px: os círculos alinhados ({cx})")
            await foto("janela"); await foto("janela-fim", janela.locator(".mala-item").last)
            if n == 0:
                quem = [await txt(x) for x in await janela.locator("[aria-label='Quem vai'] .pick").all()]
                check(quem == ["Ana", "Beto", "Maria Aparecida", "Mel"], f"Quem vai: as pessoas e o pet ({quem})")
                ls = await linhas()
                check(ls == ["Losartana 50 mg 10 comprimidos, e 2 de reserva Em casa na saída: 24", f"{MET} 20 comprimidos, e 4 de reserva Em casa na saída: 6 · Faltam 18",
                             "Xarope para a tosse 60 ml em 12 doses Acaba antes da saída · Faltam 140 ml até a volta", ls[3], "Antipulgas 1 pipeta", "Dipirona em gotas Ana", "Soro para o nariz Beto"], f"a conta de cada um ({ls})")
                check(ls[3].startswith("Vitamina D 2.000 UI ") and "dose" in ls[3], f"sem a quantidade na dose, só as doses ({ls[3]})")
                # quem vai, a reserva e o Outro
                await janela.get_by_role("checkbox", name="Beto", exact=True).click()
                await wait_for(lambda: [m.get("quem") for m in malas().values()] == [["Ana", "Maria Aparecida", "Mel"]], "sem o Beto, gravado com a viagem")
                check(not [x for x in await linhas() if "Xarope" in x or "Soro" in x], "os remédios dele saem, também o de vez em quando")
                await janela.get_by_role("radio", name="Sem reserva").click()
                check((await linhas())[1] == f"{MET} 20 comprimidos Em casa na saída: 6 · Faltam 14", "sem reserva, a conta muda na hora")
                await janela.get_by_role("button", name="Outro").click()
                campo = janela.get_by_label("Dias de reserva"); await campo.fill("5"); await A.wait_for_timeout(900)
                check((await linhas())[1] == f"{MET} 20 comprimidos, e 10 de reserva Em casa na saída: 6 · Faltam 24", f"com 5 dias, pelo Outro ({(await linhas())[1]})")
                await foto("outro", campo)
                await wait_for(lambda: [m.get("reserva") for m in malas().values()] == [5], "os 5 dias gravados")
                await janela.get_by_role("radio", name="2 dias").click()
                check(await campo.count() == 0, "uma das prontas fecha o Outro")
                # a lista de compras
                bt = item(MET).locator(".na-lista")
                check(await txt(bt) == "Pôr na lista" and await item("Losartana").locator(".na-lista").count() == 0, "o Pôr na lista, só no que falta")
                await bt.click(); await wait_for(lambda: LISTA == {MET}, "na lista do EconomIA")
                await item(MET).get_by_text("Na lista", exact=True).wait_for(); await foto("na-lista", item(MET))
                await toast.get_by_role("button", name="Desfazer").click(); await wait_for(lambda: not LISTA, "o Desfazer tira")
                await item(MET).get_by_text("Pôr na lista", exact=True).wait_for()
                # o que já foi para a mala
                for nome in ("Losartana", MET, "Dipirona"): await item(nome).get_by_role("checkbox").click()
                await wait_for(lambda: [len(m["na"]) for m in malas().values()] == [3], "três na mala, gravados com a viagem")
                check((await linhas())[1] == f"{MET} Na mala: 20 comprimidos, e 4 de reserva", f"o que foi diz Na mala ({(await linhas())[1]})")
                await foto("na-mala", item("Losartana"))
                await janela.get_by_role("radio", name="3 dias").click()
                check(await item(MET).get_by_role("checkbox").get_attribute("aria-checked") == "false" and await item("Dipirona").get_by_role("checkbox").get_attribute("aria-checked") == "true", "com mais reserva, o que foi não chega: desmarca")
                await janela.get_by_role("radio", name="2 dias").click()
                check(await item(MET).get_by_role("checkbox").get_attribute("aria-checked") == "true", "de volta aos 2 dias, continua marcado")
                await janela.get_by_role("button", name="Copiar a lista").click(); await toast.get_by_text("Lista copiada").wait_for()
                copia = (await A.evaluate("() => navigator.clipboard.readText()")).replace("\r\n", "\n")
                check(copia.startswith(f"Remédios da viagem: {VIAGEM}, ") and f"\n\nAna\n- Losartana 50 mg: 10 comprimidos, e 2 de reserva\n- {MET}: 20 comprimidos, e 4 de reserva\n" in copia and copia.endswith("De vez em quando: leve também\n- Dipirona em gotas (Ana)"), f"o texto copiado ({copia!r})")
                # o Voltar é o da ficha; fechado e aberto de novo, tudo como estava
                await janela.get_by_role("button", name="Voltar").click(); await janela.locator("#mala").wait_for()
                await janela.locator("#mala").click(); await janela.locator(".mala-item").first.wait_for()
                check(await janela.locator(".mala-item [aria-checked='true']").count() == 3, "aberta de novo, os três na mala")
                await fecha()
            else:
                await fecha()
            # os Dias fora
            if n == 0:
                await a.evaluate("(e, away) => e._saveAppPrefs({ away })", {"from": dia(1), "to": dia(5), "ferias": True})
                await wait_for(lambda: (st.stored()["app"].get("away") or {}).get("ferias") is True, "as férias marcadas")
            if n in (0, 3):
                await a.evaluate("(e) => e._go('/mais/ferias')"); await A.wait_for_timeout(700)
                bt = a.locator("#mala-fora"); await bt.wait_for(); await foto("dias-fora", bt)
                await bt.click(); await janela.locator(".mala-item").first.wait_for()
                check("Férias" in await txt(janela.locator(".sheet-note.top")) and await janela.locator("[aria-label='Quem vai'] .pick.on").count() == 4, "nas férias, todos vão")
                await foto("ferias"); await fecha()
            if n == 4:
                await a.evaluate("(e) => e._saveAppPrefs({ mala_on: null })"); await wait_for(lambda: not st.stored()["app"].get("mala_on"), "desligada")
                await abre(VIAGEM); check(await janela.locator("#mala").count() == 0, "desligada, o botão some")
                check(len(malas()) == 1, "e o que foi para a mala continua guardado")
            await ctx.close()
        check(not errs, f"sem erro na página ({errs})")
        await b.close()

try:
    asyncio.run(main())
finally:
    st.stop(); srv.shutdown()
summary()
