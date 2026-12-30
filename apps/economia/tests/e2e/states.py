"""Uma tela do EconomIA em muitos estados (os ec_cov_*.py): a página do add-on com a API de mentira (o fake_api.py) e o window.ECO_T (o
inside.py), sem servidor nem lojas. O caso muda o que o servidor responde e confere o que a pessoa vê.

async with tela(config={...}, ofertas={...}) as (pg, api):
        api.respostas["POST api/avisos"] = (500, {}) # sem o `erro`: a frase daqui
        r = await pg.evaluate("async => {... return txt('#toast'); }")

Na página, além do ECHO_T (também como T) e das ajudas (dorme, quieto, clica, txt): `el(id)`, `muda(sel, valor)` (escreve ou escolhe e avisa) e
`aviso(fn)` (faz e devolve o aviso que veio, esperando até 2 s). Sem erro nenhum na página, no fim."""
import contextlib
import copy

from playwright.async_api import async_playwright

from fake_api import PAGE, URL, FakeApi
from base_e2e import check, waits, page
from inside import on_the_inside

MORE_HELPS = """() => { window.T = window.ECO_T; window.el = (id) => document.getElementById(id);
  window.ate = async (f, ms = 3000) => { for (let i = 0; i < ms / 20; i++) { let v; try { v = f(); } catch (e) { v = null; } if (v) return v; await dorme(20); } return null; };
  window.muda = (sel, v) => { const e = typeof sel === 'string' ? document.querySelector(sel) : sel; if (e.type === 'checkbox') e.checked = v; else e.value = v;
    e.dispatchEvent(new Event('input', {bubbles: true})); e.dispatchEvent(new Event('change', {bubbles: true})); return e; };
  window.aviso = async (f) => { await quieto(); const t = el('toast'); t.hidden = true; t.textContent = ''; await f(); await ate(() => !t.hidden && t.textContent, 2000); await quieto();
    return (t.querySelector('.toast-m') || t).textContent.replace(/\\s+/g, ' ').trim(); };
  return true; }"""

# uma câmera e um microfone de mentira (e o endereço seguro, sem o qual o navegador não os dá): uma folha que muda de cor e um silêncio
CAMERA = """(() => { Object.defineProperty(window, 'isSecureContext', {get: () => true, configurable: true});
  Object.defineProperty(navigator, 'mediaDevices', {configurable: true, value: {getUserMedia: async (c) => {
    if (window.MIDIA_ERRO) throw new DOMException('Recusado', window.MIDIA_ERRO);
    if (c.audio) { const a = new AudioContext(), d = a.createMediaStreamDestination(); return d.stream; }
    const cv = document.createElement('canvas'); cv.width = 320; cv.height = 240; const g = cv.getContext('2d'); let n = 0;
    const t = setInterval(() => { g.fillStyle = n++ % 2 ? '#c33' : '#3c3'; g.fillRect(0, 0, 320, 240); }, 50); const s = cv.captureStream(20); s.getTracks()[0].addEventListener('ended', () => clearInterval(t)); return s; }}}); })()"""


@contextlib.asynccontextmanager
async def screen(mode="vazio", config=None, offers=None, state=None, responses=None, full_path="", init="", **kw):
    """config: por cima da do exemplo; ofertas: por cima das do exemplo (None: as dele); estado: o resto do api/estado."""
    with open(PAGE, encoding="utf-8") as f:
        html = f.read()
    async with async_playwright() as p:
        b, pg = await page(p, without_csp=True, **kw)
        api = FakeApi(mode)
        api.state = copy.deepcopy(api.state)
        api.state["config"].update(config or {})
        api.state["ofertas"].update(offers or {})
        api.state.update(state or {})
        api.responses.update(responses or {})
        await pg.context.route(URL + "**", api.serve)
        if init:
            await pg.context.add_init_script(init)
        await on_the_inside(pg, URL + full_path, html=html)
        await waits(pg, "() => window.ECO_T && ECO_T.state")
        await pg.evaluate(MORE_HELPS)
        yield pg, api
        check(not pg.errors, f"nenhum erro na página ({pg.errors})")
        await b.close()
