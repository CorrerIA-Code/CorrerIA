# CronologIA: Como se faz, com o navegador e um MemorIA de mentira, no celular (390 px, claro e escuro, e 320 px) e no computador: a chave em
# Integrações › MemorIA, a folha escolhida ao editar e ao cadastrar, o botão no Agora, na ficha e na Tela cheia (o toque abre a folha, sem marcar nem
# abrir a ficha), o Tirar e a chave desligada. Tudo inventado.
import os, sys, json, asyncio, datetime, threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

hoje = datetime.date.today()
dia = lambda n: (hoje + datetime.timedelta(days=n)).isoformat()
TITULOS = [("f1", "Limpar o filtro do ar-condicionado", "Casa"), ("f2", "Regar as plantas", "Casa"), ("f3", "Remédio da Mimi: como dar sem ela cuspir", "Bichos"), ("f4", "Ligar a máquina de lavar", "Lavanderia"),
           ("f5", "Dar banho na Mimi", "Bichos"), ("f6", "Arrumar o quarto", "Crianças"), ("f7", "Separar o lixo reciclável", "Casa"), ("f8", "Limpar a geladeira por dentro", "Cozinha")]
FOLHAS = [{"id": i, "titulo": t, "bloco": b, "bloco_id": b.lower(), "cor": "lilas", "fotos": 2} for i, t, b in TITULOS]
PEDIDOS = []


class Memoria(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        ok = self.path == "/api/integracao/folhas" and self.headers.get("authorization") == "Bearer segredo"
        PEDIDOS.append((self.path, ok))
        corpo = json.dumps({"versao": "1.140.0", "folhas": FOLHAS} if ok else {"erro": "Chave inválida."}).encode()
        self.send_response(200 if ok else 401)
        self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(corpo))); self.end_headers()
        self.wfile.write(corpo)


srv = ThreadingHTTPServer(("127.0.0.1", 0), Memoria)
threading.Thread(target=srv.serve_forever, daemon=True).start()
CASA, REM = "calendar.casa", "calendar.remedios"
st = Stack("crcomo", data={"app": {"score": {"enabled": True, "participants": ["Davi"]}, "people": {"Ana": {}, "Davi": {}}}})
os.makedirs(f"{st.dir}/share/memoria", exist_ok=True)
Path(f"{st.dir}/share/memoria/integracao.json").write_text(json.dumps({"app": "memoria", "nome": "MemorIA", "url": f"http://127.0.0.1:{srv.server_port}", "ip_url": None, "chave": "segredo", "versao": "1.140.0", "agora": "/api/integracao/agora",
           "folhas": "/api/integracao/folhas", "abre_folha": "/folha/", "painel": "/app/a1b2c3d4_memoria"}))
ROTINA, MANUT, REMEDIO = "Regar as plantas da varanda e da sala", "Limpar o filtro do ar-condicionado", "Remédio da Mimi"
st.create(CASA, {"summary": ROTINA, "dtstart": dia(0), "dtend": dia(1), "rrule": "FREQ=DAILY", "description": "#rotina\nQuem faz: Davi\nPontos: 5\nCômodo: Varanda"})
st.create(CASA, {"summary": "Tirar o lixo", "dtstart": dia(0), "dtend": dia(1), "rrule": "FREQ=DAILY", "description": "#rotina\nQuem faz: Davi\nPontos: 5"})
st.create(CASA, {"summary": MANUT, "dtstart": dia(0), "dtend": dia(1), "description": "#manutencao\nA cada: 6 meses\nAvisar: 7 dias antes\nQuem faz: Beto"})
st.create(REM, {"summary": REMEDIO, "dtstart": f"{dia(0)}T00:01:00", "dtend": f"{dia(0)}T00:16:00", "rrule": "FREQ=DAILY", "description": "#remedio\nDose: 1 comprimido\nQuem toma: Mimi"})
LARGA = "() => document.documentElement.scrollWidth > innerWidth + 1"
# a ficha de um item do índice da casa, pelo nome
ITEM = "async (e, nome) => { const acha = () => { const ix = e._ix(); return [...ix.routines, ...ix.maint, ...ix.meds].find((i) => i.summary === nome); }; for (let i = 0; i < 60 && !acha(); i++) await new Promise((ok) => setTimeout(ok, 100)); e._openIndexItem(acha()); }"  # (o novo leva um instante para chegar)
guardada = lambda titulo: [k for k, f in st.stored()["folhas"].items() if f["titulo"] == titulo]


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        for n, (w, h, tema) in enumerate(((390, 844, "dark"), (390, 844, "light"), (320, 640, "light"), (1280, 900, "light"), (1280, 800, "dark"))):
            ctx = await b.new_context(viewport={"width": w, "height": h}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2 if w < 1000 else 1, color_scheme=tema, has_touch=w < 1000)
            ctx.set_default_timeout(8000)
            await ctx.add_init_script("Element.prototype.requestFullscreen = () => Promise.resolve();")
            A = await ctx.new_page(); A.on("pageerror", lambda e: errs.append(str(e)))
            await A.goto(URL); await A.wait_for_timeout(1500)
            a = A.locator("cronologia-app"); janela = a.locator(".sheet"); toast = a.locator(".toast")
            await a.evaluate("(e) => { window.abriu = []; e.env = { ...e.env, openInHA: (p) => window.abriu.push(p) }; }")
            async def foto(nome, loc=None):
                if loc: await loc.scroll_into_view_if_needed()
                await A.wait_for_timeout(350); await A.screenshot(path=f"{SP}/shots/crcomo-{nome}-{w}-{tema}.png")
                check(not await A.evaluate(LARGA), f"{w} px: {nome} não passa da largura")
            async def txt(loc): return " ".join((await loc.inner_text()).split())
            async def edita(nome):
                await a.evaluate(ITEM, nome); await janela.wait_for(); await A.wait_for_timeout(300)
                await janela.get_by_role("button", name="Editar", exact=True).click(); await janela.locator(".ev-title-input").wait_for(); await A.wait_for_timeout(300)
            campo = janela.locator(".folha-campo")
            if n == 0:
                check(await a.locator(".tag.como, .como-linha").count() == 0, "desligado: nada no Agora")
                await edita(ROTINA)
                check(await campo.count() == 0, "desligado: a janela sem o campo")
                await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(400)
                await a.evaluate("(e) => e._go('/config/integracoes')"); await A.wait_for_timeout(900)
                sw = a.locator("input[aria-label='Como se faz']")
                check(not await sw.is_checked() and await sw.is_enabled(), "a chave desligada de início, e pronta para ligar")
                check(not any(x for x, _ in PEDIDOS), f"desligado, o MemorIA não é chamado ({PEDIDOS})")
                await sw.locator("xpath=..").click()
                await wait_for(lambda: st.stored()["app"].get("folhas_on") is True, "a chave ligada")
                await foto("integracoes", sw)
                await a.evaluate("(e) => e._go('/agora')"); await A.wait_for_timeout(600)
                # a rotina: pela janela do Editar; só ela muda, sem a pergunta «só este dia?»
                uid = st.events(CASA, dia(0), dia(1), ROTINA)[0]["uid"]
                await edita(ROTINA); await campo.locator(".eq-row").first.wait_for()
                check(await campo.locator(".eq-row").count() == 6 and "Ver mais (2)" in await txt(campo), f"seis folhas e o Ver mais ({await campo.locator('.eq-row').count()})")
                await foto("escolher", campo)
                await campo.locator("input[type='search']").fill("regar"); await A.wait_for_timeout(200)
                check(await campo.locator(".eq-row").count() == 1, "a procura acha pelo nome")
                await campo.locator(".eq-row").click(); await A.wait_for_timeout(200)
                await foto("escolhida", campo)
                await janela.get_by_role("button", name="Salvar", exact=True).click()
                await wait_for(lambda: len(guardada("Regar as plantas")) == 1, "a rotina guarda a folha")
                await toast.wait_for(); check("Rotina salva" in await txt(toast), f"sem perguntar o dia ({await txt(toast)})")
                check(st.events(CASA, dia(0), dia(1), ROTINA)[0]["uid"] == uid, "o evento é o mesmo")
                # a manutenção e o remédio
                for nome, titulo in ((MANUT, "Limpar o filtro do ar-condicionado"), (REMEDIO, "Remédio da Mimi: como dar sem ela cuspir")):
                    await A.wait_for_timeout(300); await edita(nome); await campo.get_by_text(titulo, exact=True).click()
                    await janela.get_by_role("button", name="Salvar", exact=True).click()
                    await wait_for(lambda: len(guardada(titulo)) == 1, f"{nome}: guardada")
                await A.wait_for_timeout(500)
            else:
                await a.evaluate("(e) => e._go('/agora')"); await A.wait_for_timeout(700)
            # o Agora: um botão em cada um dos três, numa linha só dele, que não corta nada, e que abre a folha sem mais nada
            botoes = a.locator(".tag.como"); await botoes.first.wait_for()
            check(await botoes.count() == 3, f"{w} px: os três no Agora ({await botoes.count()})")
            for i, (linha, titulo, fid) in enumerate(((".dose", "Remédio da Mimi: como dar sem ela cuspir", "f3"), (".chore", "Regar as plantas", "f2"), (".maint", "Limpar o filtro do ar-condicionado", "f1"))):
                l = a.locator(f"{linha}:has(.tag.como)"); bt = l.locator(".tag.como")
                check(await bt.get_attribute("aria-label") == f"Como se faz: {titulo}", f"{w} px, {linha}: o nome para quem ouve")
                m = await l.evaluate("""(e) => { const r = (s) => e.querySelector(s).getBoundingClientRect(); const c = r('.tag.como'); const t = e.querySelector('.dose-tx, .chore-tx, .maint-main, .maint-tx') || e.querySelector('b'); const b = t.querySelector('b') || t;
                  const n = document.createRange(); n.selectNodeContents(b); const x = n.getBoundingClientRect(); return { y: c.top, x: c.left, w: c.width, h: c.height, nomeY: x.bottom, nomeX: x.left, corta: b.scrollWidth > b.clientWidth + 1 && getComputedStyle(b).display !== 'inline', dir: c.right, fim: e.getBoundingClientRect().right }; }""")
                check(m["y"] >= m["nomeY"] and abs(m["x"] - m["nomeX"]) <= 1 and m["dir"] <= m["fim"] and not m["corta"], f"{w} px, {linha}: embaixo do nome e alinhado com ele ({m})")
                inteiro = await bt.evaluate("(b) => { const n = document.createRange(); n.selectNodeContents(b); const t = n.getBoundingClientRect(), r = b.getBoundingClientRect(); return t.left >= r.left && t.right <= r.right && [...b.querySelectorAll('span')].every((x) => x.scrollWidth <= x.clientWidth + 1 || getComputedStyle(x).display === 'inline'); }")
                check(inteiro and await txt(bt) == "Como se faz", f"{w} px, {linha}: «Como se faz» inteiro ({await txt(bt)})")
                await bt.click(); await A.wait_for_timeout(150)
                check((await A.evaluate("abriu")) == [f"/app/a1b2c3d4_memoria/folha/{fid}"], f"{w} px, {linha}: abre a folha ({await A.evaluate('abriu')})")
                await A.evaluate("abriu.length = 0")
                check(await janela.count() == 0 and not st.stored().get("checks"), f"{w} px, {linha}: sem marcar nem abrir a ficha")
            await foto("remedio", a.locator(".dose:has(.tag.como)")); await foto("rotina", a.locator(".chore:has(.tag.como)")); await foto("manutencao", a.locator(".maint:has(.tag.como)"))
            # a ficha dos três
            for nome, chave in ((ROTINA, "rotina"), (MANUT, "manutencao"), (REMEDIO, "remedio")):
                await a.evaluate(ITEM, nome); bt = janela.locator(".como-btn"); await bt.wait_for(); await A.wait_for_timeout(350)
                m = await janela.evaluate("(e) => { const r = (s) => e.querySelector(s).getBoundingClientRect(); const c = r('.como-btn'), v = r('.ev-acts'); return { vao: Math.round(v.top - c.bottom), h: Math.round(c.height), largo: Math.abs(c.width - v.width) < 1 }; }")
                check(m == {"vao": 10, "h": 50, "largo": True}, f"{w} px, ficha da {chave}: numa linha só dele, a 10 px dos outros ({m})")
                await foto(f"ficha-{chave}", bt)
                if chave == "rotina":
                    await bt.click(); await A.wait_for_timeout(300)
                    check((await A.evaluate("abriu")) == ["/app/a1b2c3d4_memoria/folha/f2"], f"{w} px: a ficha abre a folha"); await A.evaluate("abriu.length = 0")
                await a.evaluate("(e) => e._closeSheet()"); await A.wait_for_timeout(400)
            if w >= 1000:
                await a.evaluate("(e) => e._setFull(true)"); await A.wait_for_timeout(900)
                pn = a.locator(".pn-line .tag.como"); await pn.first.wait_for()
                check(await pn.count() == 3, f"{tema}: os três na Tela cheia ({await pn.count()})")
                await pn.first.click(); await A.wait_for_timeout(200)
                check(len(await A.evaluate("abriu")) == 1 and await janela.count() == 0, f"{tema}: na Tela cheia, só abre a folha"); await A.evaluate("abriu.length = 0")
                await foto("cheia")
                m = await pn.evaluate_all("(l) => l.map((e) => { const c = e.getBoundingClientRect(), t = e.closest('.pn-main').querySelector('.pn-tx').getBoundingClientRect(); return [Math.round(c.left - t.left), c.top >= t.bottom]; })")
                check(m == [[0, True]] * 3, f"{tema}: na Tela cheia, embaixo do nome e alinhado com ele ({m})")
                # num tablet, com as colunas estreitas: nada por cima de nada
                await A.set_viewport_size({"width": 1100, "height": h}); await A.wait_for_timeout(500)
                m = await pn.evaluate_all("""(l) => l.map((e) => { const c = e.getBoundingClientRect(); const li = e.closest('.pn-line');
                  return [...li.querySelectorAll('.pn-tx, .pn-tx *, .pn-h, .pn-time, button')].filter((x) => x !== e && !x.contains(e) && !e.contains(x)).filter((x) => { const r = x.getBoundingClientRect(); return r.width && r.left < c.right - 1 && r.right > c.left + 1 && r.top < c.bottom - 1 && r.bottom > c.top + 1; }).map((x) => x.className); })""")
                check(m == [[]] * 3, f"{tema}: na Tela cheia de 1100 px, sem nada por cima ({m})")
                await A.screenshot(path=f"{SP}/shots/crcomo-cheia-1100-{tema}.png")
                await A.set_viewport_size({"width": w, "height": h}); await A.wait_for_timeout(300)
                await a.evaluate("(e) => e._setFull(false)"); await A.wait_for_timeout(500)
            if n == 1:
                # uma nova já com a folha
                await a.evaluate("(e) => e._openKindForm({ kind: 'rotina' })"); await janela.locator(".ev-title-input").wait_for()
                await janela.locator(".ev-title-input").fill("Arrumar o quarto"); await campo.get_by_text("Arrumar o quarto", exact=True).click()
                await janela.get_by_role("button", name="Adicionar", exact=True).click()
                await wait_for(lambda: len(guardada("Arrumar o quarto")) == 1, "a rotina nova já com a folha")
                check(any("#rotina" in e["description"] for e in st.events(CASA, dia(0), dia(8), "Arrumar o quarto")), "e é uma rotina, no calendário da casa")
                await A.wait_for_timeout(500)
                # e o Tirar
                await edita("Arrumar o quarto"); await campo.get_by_role("button", name="Tirar Arrumar o quarto").click()
                await janela.get_by_role("button", name="Salvar", exact=True).click()
                await wait_for(lambda: not guardada("Arrumar o quarto"), "o X tira")
            if n in (2, 3):
                # os cartões que acabam num botão: o respiro de baixo igual ao de cima
                vistos = 0
                for aba in ("dados", "integracoes"):
                    await a.evaluate("(e, aba) => e._go('/config/' + aba)", aba); await A.wait_for_timeout(700)
                    for x in await a.evaluate("""(e) => [...e.renderRoot.querySelectorAll('.panel > .ai-actions:last-child')].map((x) => x.parentElement).filter((p) => p.getClientRects().length).map((p) => { const r = p.getBoundingClientRect(); const c = p.firstElementChild, l = p.lastElementChild;
                        const topo = c.firstElementChild.getBoundingClientRect().top; return { id: p.id || c.textContent.trim().slice(0, 30), cima: Math.round(topo - r.top), baixo: Math.round(r.bottom - l.lastElementChild.getBoundingClientRect().bottom) }; })"""):
                        if x["id"] in ("memoria-ia", "football") and w >= 1000: continue  # no computador, da altura do cartão ao lado
                        vistos += 1
                        check(abs(x["cima"] - x["baixo"]) <= 2, f"{w} px, {aba}: o respiro do fim do cartão ({x})")
                await foto("ia-memoria", a.locator("#memoria-ia"))
                check(vistos > 0, f"{w} px: cartões que acabam num botão ({vistos})")
            if n == 4:
                await a.evaluate("(e) => e._saveAppPrefs({ folhas_on: null })"); await A.wait_for_timeout(600)
                check(await a.locator(".tag.como").count() == 0 and len(st.stored()["folhas"]) == 3, "desligada, some da tela e fica guardada")
            await ctx.close()
        check(not errs, f"sem erro na página ({errs})")
        await b.close()

try:
    asyncio.run(main())
finally:
    st.stop(); srv.shutdown()
summary()
