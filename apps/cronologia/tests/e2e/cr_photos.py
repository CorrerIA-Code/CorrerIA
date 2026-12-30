# CronologIA 1.261.0 (com o CorrerIA 1.196.0): o quadro Fotos na Tela cheia (?painel=1&conversa=1). O CorrerIA manda {foto}, o caminho
# de uma cópia no servidor dele; aqui ela enche o bloco, inteira, e a de antes fica embaixo enquanto a nova entra. Fotos desenhadas.
import sys, os, asyncio
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, summary
from playwright.async_api import async_playwright

st = Stack("crfotos", data={"app": {}})
A1, B1, C1 = (f"/correria/api/fotos/{x * 16}" for x in "abc")
SVG = {"a" * 16: (1600, 900, "#4a90c2"), "b" * 16: (900, 1600, "#5c8f7b"), "c" * 16: (1600, 1200, "#b5654a")}
SEND = """(m) => postMessage({ blocos: { esq_cima: { fixo: 'aseguir', titulo: 'A seguir' }, meio_cima: { fixo: 'tarefasdia', titulo: 'Tarefas do dia' }, meio_baixo: null,
  esq_meio: null, esq_baixo: null, meio_meio: null, dir_cima: null, dir_baixo: { titulo: 'Rede', n: 1, de: 1, linhas: [{ nome: 'CPU', valor: '20%' }] }, dir_meio: { titulo: 'Fotos', n: 1, de: 1, ...m } } }, location.origin)"""
MEASURE_JS = """() => { const r = document.querySelector('cronologia-app').renderRoot, q = r.querySelector('.wall-photos'), c = q.parentElement.getBoundingClientRect(), b = q.getBoundingClientRect();
  const ims = [...q.querySelectorAll('.wall-ft')].map((x) => ({ src: x.lastElementChild.getAttribute('src').slice(-1), entra: x.classList.contains('enter'), fit: getComputedStyle(x.lastElementChild).objectFit, ok: x.lastElementChild.naturalWidth > 0,
    igual: Math.abs(x.lastElementChild.getBoundingClientRect().width - q.clientWidth) < 1 && Math.abs(x.lastElementChild.getBoundingClientRect().height - q.clientHeight) < 1 }));
  return { w: b.width, h: b.height, col: c.width, alto: c.height, passa: b.bottom > innerHeight + 1, ims, setas: q.querySelectorAll('.wall-nav-bt').length }; }"""


async def photo(r):
    w, h, color = SVG[r.request.url[-16:]]
    await r.fulfill(content_type="image/svg+xml", body=f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}"><rect width="100%" height="100%" fill="{color}"/><circle cx="{w / 2}" cy="{h / 3}" r="{min(w, h) / 6}" fill="#ffd76a"/></svg>')


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        errs = []
        for w, h, theme_name in ((1920, 1080, "dark"), (1280, 800, "light"), (390, 844, "dark")):
            ctx = await b.new_context(viewport={"width": w, "height": h}, color_scheme=theme_name, timezone_id="America/Sao_Paulo", locale="pt-BR", reduced_motion="reduce")
            ctx.set_default_timeout(8000)
            A = await ctx.new_page()
            A.on("pageerror", lambda e: errs.append(str(e)))
            await A.route("**/correria/api/fotos/*", photo)
            await A.add_init_script("window.__p = null; addEventListener('message', (e) => { if (e.data && e.data.painel === 'pronto') window.__p = e.data; });")
            await A.goto(URL + "?painel=1&conversa=1"); await A.wait_for_timeout(1800)
            check(await A.evaluate("window.__p && window.__p.fotos === true"), f"{w}: diz ao CorrerIA que desenha fotos")
            await A.evaluate(SEND, {"foto": A1}); await A.wait_for_timeout(500)
            m = await A.evaluate(MEASURE_JS)
            check(len(m["ims"]) == 1 and m["ims"][0]["ok"] and m["ims"][0]["igual"] and m["ims"][0]["fit"] == "contain", f"{w}: a foto inteira, do tamanho do bloco ({m['ims']})")
            check(abs(m["w"] - m["col"]) < 2 and m["h"] >= 219, f"{w}: a largura da coluna, sem ficar baixo ({m['w']:.0f}x{m['h']:.0f} de {m['col']:.0f}x{m['alto']:.0f})")
            if w >= 1100:
                check(m["h"] > m["alto"] * 0.55 and not m["passa"], f"{w}: enche o que sobra da coluna, sem passar da tela")
            check(m["setas"] == 0, f"{w}: sozinha no lugar, sem setas")
            await A.screenshot(path=f"{SP}/shots/crfotos-{w}-deitada.png")
            await A.evaluate(SEND, {"foto": B1, "de": 2}); await A.wait_for_timeout(500)
            m = await A.evaluate(MEASURE_JS)
            check([(x["src"], x["entra"]) for x in m["ims"]] == [("a", False), ("b", True)] and m["setas"] == 2, f"{w}: a nova por cima da de antes, com as setas ({m['ims']})")
            await A.screenshot(path=f"{SP}/shots/crfotos-{w}-em-pe.png")
            await A.evaluate(SEND, {"foto": C1}); await A.wait_for_timeout(400)
            check([x["src"] for x in (await A.evaluate(MEASURE_JS))["ims"]] == ["b", "c"], f"{w}: só duas de cada vez")
            check(await A.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{w}: nada passa da largura")
            await A.evaluate(SEND, {"foto": "https://fora.example/api/fotos/" + "a" * 16}); await A.wait_for_timeout(300)
            check(await A.evaluate("!document.querySelector('cronologia-app').renderRoot.querySelector('.wall-photos')"), f"{w}: um endereço de fora não é uma foto")
            await ctx.close()
        check(not errs, f"sem erro na página ({errs[:2]})")
        await b.close()

asyncio.run(main())
st.stop()
summary()
