# CronologIA: as Alergias na janela da pessoa, em Mais › Família, e o que vai no integracao.json para o EconomIA. Tudo inventado.
import os, sys, asyncio, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

st = Stack("cralergias", data={"app": {"people": {"Davi": {"cor": "azul"}, "Mimi": {"pet": True, "perfil": "gato"}}}})
ESPERA = 160  # no Windows, a leitura daqui pode barrar a troca do arquivo: o app tenta de novo em 30 s
LARGA = "() => document.documentElement.scrollWidth > innerWidth + 1"

def daqui():
    for raiz, _, arqs in os.walk(SP):
        if "integracao.json" in arqs and raiz.replace("\\", "/").endswith("share/cronologia") and "cralergias" in raiz:
            try:
                with open(os.path.join(raiz, "integracao.json"), encoding="utf-8") as f: return json.load(f).get("alergias")
            except (OSError, ValueError): return None
    return None

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        for w, h, tema in ((390, 844, "light"), (320, 700, "dark"), (1280, 900, "light")):
            ctx = await b.new_context(viewport={"width": w, "height": h}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2 if w < 1000 else 1, color_scheme=tema, has_touch=w < 1000)
            ctx.set_default_timeout(8000)
            A = await ctx.new_page(); A.on("pageerror", lambda e: errs.append(str(e)))
            await A.goto(URL); await A.wait_for_timeout(1500)
            a = A.locator("cronologia-app"); janela = a.locator(".sheet"); campo = janela.locator(".pessoa-alergias")
            await a.evaluate("(e) => e._go('/mais/avisos')"); await A.wait_for_timeout(600)
            await a.locator(".person-row", has_text="Mimi").click(); await janela.wait_for()
            check(await campo.count() == 0, f"{w} px: um pet não tem Alergias")
            await a.evaluate("(e) => e._closeSheet()"); await janela.wait_for(state="detached")
            await a.locator(".person-row", has_text="Davi").click(); await campo.wait_for()
            for nome in ("Leite", "Glúten", "Outra"):
                await campo.locator(".pick", has_text=nome).click()
            await campo.locator("input").fill("kiwi, corante"); await A.wait_for_timeout(200)
            t = " ".join((await campo.locator(".fl-val").text_content()).split())
            check(t == "· Leite, Glúten, kiwi, corante", f"{w} px: o que foi marcado aparece no título ({t!r})")
            await campo.scroll_into_view_if_needed(); await A.wait_for_timeout(300)
            await A.screenshot(path=f"{SP}/shots/cralergias-{w}.png")
            cortados = await janela.locator(".btn, .pick").evaluate_all("(l) => l.filter((x) => x.scrollWidth > x.clientWidth + 1).map((x) => x.textContent.trim())")
            alturas = await campo.locator(".pick").evaluate_all("(l) => [...new Set(l.map((x) => Math.round(x.getBoundingClientRect().height)))]")
            check(not cortados and len(alturas) == 1 and not await A.evaluate(LARGA), f"{w} px: nenhum botão cortado, todos da mesma altura ({cortados}, {alturas})")
            await janela.locator(".sheet-actions .primary").click()
            await wait_for(lambda: daqui() == [{"nome": "Davi", "evita": ["leite", "gluten"], "outras": ["kiwi", "corante"]}], f"{w} px: vai para o EconomIA", ESPERA)
            await janela.wait_for(state="detached")
            await a.locator(".person-row", has_text="Davi").click(); await campo.wait_for()
            for nome in ("Leite", "Glúten", "Outra"):
                await campo.locator(".pick", has_text=nome).click()
            await janela.locator(".sheet-actions .primary").click()
            await wait_for(lambda: daqui() == [], f"{w} px: desmarcadas, somem de lá", ESPERA)
            await wait_for(lambda: st.stored()["app"]["people"]["Davi"] == {"cor": "azul"}, f"{w} px: o resto da pessoa fica como estava ({st.stored()['app']['people']['Davi']})")
            await ctx.close()
        check(not errs, f"sem erros na página ({errs[:3]})")
        await b.close()

try:
    asyncio.run(main())
finally:
    st.stop()
summary()
