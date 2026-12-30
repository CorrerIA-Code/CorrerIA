# EconomIA 1.46.5: o teclado do celular não deixa a página em volta do app (a do Home Assistant) rolada. Ao abrir uma janela,
# o campo recebe o foco enquanto ela ainda sobe e o navegador rola as páginas em volta para mostrar o campo. Aqui o app fica
# dentro de um quadro, numa página rolada, e um campo de texto recebe o foco: a página de fora volta para o começo.
import asyncio

from playwright.async_api import async_playwright

from base_e2e import App, check, page, summary

KEYBOARD_BOARD = """async (alvo) => {
  const f = document.createElement('iframe');
  f.src = location.href; f.style.cssText = 'display:block;width:320px;height:320px';
  const alto = document.createElement('div'); alto.style.height = '3000px';
  document.documentElement.style.cssText = 'height:auto;overflow:visible';
  document.body.style.cssText = 'height:auto;overflow:visible;display:block';
  document.body.append(f, alto);
  await new Promise((r) => (f.onload = r));
  await new Promise((r) => setTimeout(r, 400));
  window.scrollTo(0, 80);
  const antes = window.scrollY;
  const d = f.contentDocument, el = d.createElement(alvo);
  d.body.appendChild(el);
  el.dispatchEvent(new f.contentWindow.FocusEvent('focusin', { bubbles: true, composed: true }));
  await new Promise((r) => setTimeout(r, 200));
  const depois = window.scrollY;
  f.remove(); alto.remove();
  return [antes, depois];
}"""


async def main():
    async with async_playwright() as p:
        with App({}, fetch=False) as app:
            b, pg = await page(p)
            await pg.goto(app.url)
            await pg.wait_for_timeout(1200)
            check(await pg.evaluate("window.__tecladoCalmo === true"), "o app liga a guarda do teclado")
            r = await pg.evaluate(KEYBOARD_BOARD, "button")
            check(r == [80, 80], f"um botão não mexe na página de fora ({r})")
            r = await pg.evaluate(KEYBOARD_BOARD, "textarea")
            check(r == [80, 0], f"um campo de texto põe a página de fora no começo ({r})")

            # No celular, num campo da própria página (sem Shadow DOM, como nos cinco em Python): o foco que o app põe não abre o teclado; o toque da
            # pessoa abre, e dali o app leva ao campo seguinte
            await pg.evaluate("""() => { const d = document.createElement('div'); d.style.cssText = 'position:fixed;inset:0;z-index:99999;background:#fff';
              d.innerHTML = '<input id="p1"><br><br><textarea id="p2"></textarea><br><br><button id="p3">Ok</button>'; document.body.append(d); }""")

            async def app_focus(name):
                return await pg.evaluate("(n) => { document.getElementById(n).focus(); return document.activeElement.id; }", name)
            check([await app_focus("p1"), await app_focus("p3")] == ["", "p3"], "o app põe o foco num botão, e num campo não")
            await pg.tap("#p1")
            check([await pg.evaluate("document.activeElement.id"), await app_focus("p2")] == ["p1", "p2"], "o toque abre o teclado, e o app leva ao campo seguinte")
            await pg.evaluate("document.activeElement.blur()")
            check(await app_focus("p1") == "p1", "saiu do campo agora mesmo: ainda vale")
            await pg.evaluate("document.activeElement.blur()")
            await pg.wait_for_timeout(1700)
            check(await app_focus("p1") == "", "depois de um tempo, não")
            await b.close()


asyncio.run(main())
summary()
