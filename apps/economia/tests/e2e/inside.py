"""O window.ECO_T dos testes da cobertura da tela (ec_cov_*.py): qualquer função ou variável de dentro do script da página pelo nome (ECHO_T.estado,
ECHO_T.pintaLista, ECHO_T.MODO =...), sem mexer na página. O depurador do Chromium para na linha do `var ctrl` (antes do fetch do api/estado, com
todas as funções já declaradas), e o Proxy é criado ali dentro: o eval enxerga o escopo da página. É o Run.por_dentro do InventarIA. Só nos
testes."""
import asyncio
import re
import urllib.request

BRAND = "var ctrl = window.AbortController ? new AbortController() : null;"

# Um ícone do icon-set.js com o nome de uma variável da tela (STORE, TARGET): na página montada, o esbuild chama a da tela de STORE2
ECHO_T = """window.ECO_T = ((real) => new Proxy({}, {
  get: (_, k) => { if (typeof k !== 'string' || !/^[A-Za-z_$][\\w$]*$/.test(k) || k === 'then') return undefined;
    try { return eval(real(k)); } catch (e) { return undefined; } },
  set: (_, k, v) => { if (/^[A-Za-z_$][\\w$]*$/.test(k)) eval(real(k) + ' = v'); return true; },
}))((k) => { try { const v = eval(k); if (typeof v === 'string' && v.startsWith('<')) { eval(k + '2'); return k + '2'; } } catch (e) { /* só há um */ } return k; }), true"""

# pequenas ajudas na página: sleeps(ms), quieto, clicks(sel, ms) e txt(sel). O quieto espera a página acabar de gravar: o aviso de um salvar vem com a
# resposta do servidor, que numa máquina lenta chegava na medida da ação seguinte. Quem limpa e lê o #toast chama antes de limpar e outra vez antes
# de ler. O renderDetached(m) desenha o que uma função da tela devolve (o html`…` do Lit) num elemento solto, sem as marcas do Lit
HELPS = """() => {
  window.dorme = (ms) => new Promise((r) => setTimeout(r, ms));
  window.quieto = async () => { for (let i = 0; i < 500 && window.ECO_T && (ECO_T.RECORDING || (ECO_T.QUEUE || []).length); i++) await dorme(20); };
  window.clica = async (sel, ms = 150) => { const e = typeof sel === 'string' ? document.querySelector(sel) : sel; if (!e) return false; e.click(); await dorme(ms); return true; };
  window.renderDetached = (m, el = 'div') => { const d = document.createElement(el), l = []; ECO_T.draw(m, d); const w = document.createTreeWalker(d, NodeFilter.SHOW_COMMENT); while (w.nextNode()) l.push(w.currentNode); l.forEach((c) => c.remove()); return d; };
  window.txt = (sel) => { const e = document.querySelector(sel); return e ? e.textContent.replace(/\\s+/g, ' ').trim() : null; };
  return true;
}"""


async def on_the_inside(pg, url, wait_js="() => !!document.querySelector('.tabbar')", html=None):
    """Abre a página em `url` com o window.ECO_T e as ajudas (a página vem do pagina(p, without_csp=True): o eval do ECHO_T).
    html: a página, quando quem a serve é o próprio Chromium (o states.py)."""
    if html is None:
        with urllib.request.urlopen(url, timeout=20) as r:
            html = r.read().decode("utf-8")
    row = next(i for i, l in enumerate(html.split("\n")) if l.strip() == BRAND)
    cdp = await pg.context.new_cdp_session(pg)
    has_stopped = asyncio.Event()
    board = {}

    def pause(ev):
        board["id"] = ev["callFrames"][0]["callFrameId"]
        has_stopped.set()
    cdp.on("Debugger.paused", pause)
    await cdp.send("Debugger.enable")
    base = re.escape(url.split("?")[0].split("#")[0])
    bp = await cdp.send("Debugger.setBreakpointByUrl", {"urlRegex": "^" + base + r"(\?.*)?(#.*)?$", "lineNumber": row})
    going = asyncio.ensure_future(pg.goto(url))
    await asyncio.wait_for(has_stopped.wait(), 15)
    res = await cdp.send("Debugger.evaluateOnCallFrame", {"callFrameId": board["id"], "expression": ECHO_T})
    if res.get("exceptionDetails"):
        raise RuntimeError(f"ECO_T: {res['exceptionDetails']}")
    await cdp.send("Debugger.removeBreakpoint", {"breakpointId": bp["breakpointId"]})
    await cdp.send("Debugger.resume")
    await going
    await cdp.send("Debugger.disable")
    await cdp.detach()
    await pg.wait_for_function(wait_js, timeout=15000)
    await pg.wait_for_timeout(600)
    await pg.evaluate(HELPS)
