"""Uma tela do EconomIA em muitos estados (os ec_cob_*.py): a página do add-on com a API de mentira (o api_falsa.py) e o window.ECO_T (o
por_dentro.py), sem servidor nem lojas. O caso muda o que o servidor responde e confere o que a pessoa vê.

async with tela(config={...}, ofertas={...}) as (pg, api):
        api.respostas["POST api/avisos"] = (500, {}) # sem o `erro`: a frase daqui
        r = await pg.evaluate("async => {... return txt('#toast'); }")

Na página, além do ECO_T (também como T) e das ajudas (dorme, quieto, clica, txt): `el(id)`, `muda(sel, valor)` (escreve ou escolhe e avisa) e
`aviso(fn)` (faz e devolve o aviso que veio, esperando até 2 s). Sem erro nenhum na página, no fim."""
import contextlib
import copy

from playwright.async_api import async_playwright

from api_falsa import PAGINA, URL, ApiFalsa
from base_e2e import check, espera, pagina
from por_dentro import por_dentro

MAIS_AJUDAS = """() => { window.T = window.ECO_T; window.el = (id) => document.getElementById(id);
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
async def tela(modo="vazio", config=None, ofertas=None, estado=None, respostas=None, caminho="", init="", **kw):
    """config: por cima da do exemplo; ofertas: por cima das do exemplo (None: as dele); estado: o resto do api/estado."""
    with open(PAGINA, encoding="utf-8") as f:
        html = f.read()
    async with async_playwright() as p:
        b, pg = await pagina(p, sem_csp=True, **kw)
        api = ApiFalsa(modo)
        api.estado = copy.deepcopy(api.estado)
        api.estado["config"].update(config or {})
        api.estado["ofertas"].update(ofertas or {})
        api.estado.update(estado or {})
        api.respostas.update(respostas or {})
        await pg.context.route(URL + "**", api.servir)
        if init:
            await pg.context.add_init_script(init)
        await por_dentro(pg, URL + caminho, html=html)
        await espera(pg, "() => window.ECO_T && ECO_T.estado")
        await pg.evaluate(MAIS_AJUDAS)
        yield pg, api
        check(not pg.erros, f"nenhum erro na página ({pg.erros})")
        await b.close()
