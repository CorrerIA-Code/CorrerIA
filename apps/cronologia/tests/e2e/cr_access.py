# CronologIA: Opções › Quem abre este app, com o navegador e o servidor de verdade, em 390 px (claro e escuro), 320 e 1280: Todos da casa ou Só
# alguns, quem administra marcado e com o cadeado, o Desfazer, e a página de quem não pode. No Agora, as contas e os avisos do GerencIA (de mentira)
# somem na hora para quem deixou de abrir o GerencIA. E o caminho /evento/<id> (o Procurar do CorrerIA), que abre a ficha. Tudo inventado.
import os, sys, json, asyncio, datetime, hashlib, threading
from pathlib import Path
from urllib.parse import quote
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stack_lib import Stack, URL, SP, check, wait_for, summary
from playwright.async_api import async_playwright

today = datetime.date.today()
day = lambda n: (today + datetime.timedelta(days=n)).isoformat()
ACCOUNTS = {"versao": "1.222.0", "categorias": ["Casa"], "contas": [{"id": "c1", "descricao": "Mensalidade do judô", "valor": 210, "vencimento": day(2), "pago": False, "tipo": "fixo"}],
          "avisos": [{"id": "a1", "tipo": "vence", "titulo": "Investimento vence", "texto": "Veja onde pôr o dinheiro.", "valor": 5000, "caminho": "/investimentos"}]}


class GerencIA(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        body = json.dumps(ACCOUNTS).encode()
        self.send_response(200); self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(body))); self.end_headers()
        self.wfile.write(body)


srv = ThreadingHTTPServer(("127.0.0.1", 0), GerencIA)
threading.Thread(target=srv.serve_forever, daemon=True).start()
HOME = "calendar.casa"
st = Stack("cracesso", data={"app": {"gerencia_on": True}}, app_env={"CRONOLOGIA_DEV_USER_ID": "u-davi", "CRONOLOGIA_DEV_USER_NAME": "Davi", "CRONOLOGIA_HOST": "a1b2c3d4-cronologia", "CRONOLOGIA_ACESSO_MS": "700"})
os.makedirs(f"{st.dir}/share/gerencia", exist_ok=True)
Path(f"{st.dir}/share/gerencia/integracao.json").write_text(json.dumps({"url": f"http://127.0.0.1:{srv.server_port}", "chave": "segredo", "painel": "/app/a1b2c3d4_gerencia"}))
st.create(HOME, {"summary": "Dentista do Davi", "dtstart": f"{day(3)}T15:00:00", "dtend": f"{day(3)}T16:00:00", "description": "Levar os exames."})


def gerencia_opens(*logins):
    """Quem abre o GerencIA: nenhum, a casa toda."""
    Path(f"{st.dir}/share/gerencia/acesso.json").write_text(json.dumps({"versao": 1, "todos": not logins, "quem": [hashlib.sha256(x.encode()).hexdigest()[:16] for x in logins]}))


# pe: a folga embaixo; par: no computador, os dois cartões da linha têm a mesma altura (o cfg-pairs), e o mais baixo fica com sobra
MEASURE_JS = """(el) => { const c = el.renderRoot.querySelector('#quem-abre'), r = (x) => x.getBoundingClientRect(), box = r(c), bs = [...c.querySelectorAll('.seg button, .pick')];
  const linhas = (x) => { const g = document.createRange(); g.selectNodeContents([...x.childNodes].filter((n) => n.nodeType === 3 && n.data.trim()).pop() || x.querySelector('span')); return g.getClientRects().length; };
  return { h: bs.map((b) => Math.round(r(b).height)), y: [...c.querySelectorAll('.pick')].map((b) => Math.round(r(b).y)), pe: Math.round(box.bottom - r(c.lastElementChild).bottom), par: [...c.parentElement.children].some((x) => x !== c && Math.abs(r(x).top - box.top) < 1 && Math.abs(r(x).height - box.height) < 1), dentro: bs.every((b) => r(b).left >= box.left && r(b).right <= box.right + 0.5),
    corta: [...c.querySelectorAll('.seg button, .pick span')].filter((x) => x.scrollWidth > x.clientWidth + 1).length, linhas: Math.max(...[...c.querySelectorAll('.seg button')].map(linhas)), sai: document.documentElement.scrollWidth > innerWidth }; }"""
ORDER = "(el) => [...el.renderRoot.querySelectorAll('.more-head h2')].map((x) => x.textContent.trim())"
# o Home Assistant em volta: o painel do app passa o resto do endereço por mensagem
SHELL_UI = "<!doctype html><body style='margin:0'><iframe id=q src='./' style='position:fixed;inset:0;width:100%;height:100%;border:0'></iframe></body>"
PASSES = "(p) => document.getElementById('q').contentWindow.postMessage({ type: 'home-assistant/properties', route: { path: p } }, '*')"


async def screen(b, w, h, theme_name):
    tag = f"{w} px, {theme_name}"
    more = dict(viewport={"width": w, "height": h}, timezone_id="America/Sao_Paulo", locale="pt-BR", device_scale_factor=2 if w < 1000 else 1, color_scheme=theme_name, has_touch=w < 1000)
    ctx = await b.new_context(**more)
    ctx.set_default_timeout(8000)
    A = await ctx.new_page(); errs = []; A.on("pageerror", lambda e: errs.append(str(e)))
    a = A.locator("cronologia-app"); toast = a.locator(".toast")
    txt = lambda loc: loc.evaluate("(x) => x.innerText.replace(/\\s+/g, ' ').trim()")
    photo = lambda name: A.screenshot(path=f"{SP}/shots/cracesso-{name}-{theme_name}-{w}.png")
    gerencia_opens()
    await A.goto(URL); await A.wait_for_timeout(1500)

    # ---- no Agora: as contas e os avisos do GerencIA
    accounts, notices = a.locator("#contas"), a.locator("#gerencia-avisos")
    await wait_for(lambda: notices.count(), f"{tag}: os Avisos do GerencIA no Agora")
    check(await accounts.locator(".bill", has_text="Mensalidade do judô").count() == 1, f"{tag}: a conta do GerencIA")
    gerencia_opens("u-ana")

    async def disappeared(): return await notices.count() == 0 and await a.locator("text=Mensalidade do judô").count() == 0
    await wait_for(disappeared, f"{tag}: quem deixou de abrir o GerencIA não vê mais nada de lá, sem recarregar")
    await A.wait_for_timeout(300); await photo("agora")
    await a.evaluate("(e) => e._go('/config/integracoes')")
    card_item = a.locator("#gerencia"); await card_item.scroll_into_view_if_needed(); await A.wait_for_timeout(300)
    check("O GerencIA não está liberado para você As contas de lá só aparecem para quem abre o GerencIA." in await txt(card_item), f"{tag}: as Integrações dizem por quê ({await txt(card_item)})")
    await card_item.screenshot(path=f"{SP}/shots/cracesso-integracoes-{theme_name}-{w}.png")
    gerencia_opens()

    # ---- o cartão
    await a.evaluate("(e) => e._go('/config/opcoes')")
    card = a.locator("#quem-abre"); await card.locator(".seg button").first.wait_for()
    order = await a.evaluate(ORDER)
    check(order[-2:] == ["Quem abre este módulo", "Atalho no celular"], f"{tag}: logo antes do Atalho no celular {order}")
    async def marked_items(): return [x.strip() for x in await card.locator("[aria-pressed=true]").all_inner_texts()]
    await card.scroll_into_view_if_needed(); await A.wait_for_timeout(250)
    check(await marked_items() == ["Todos da casa"] and await card.locator(".pick").count() == 0, f"{tag}: a casa toda {await marked_items()}")
    await card.screenshot(path=f"{SP}/shots/cracesso-todos-{theme_name}-{w}.png")
    await card.locator(".seg button", has_text="Só alguns").click(); await card.locator(".pick").first.wait_for()
    davi = card.locator(".pick", has_text="Davi")
    check(await marked_items() == ["Só alguns", "Ana", "Davi"] and await davi.is_disabled() and await davi.evaluate("(x) => getComputedStyle(x).opacity") == "1", f"{tag}: quem administra, marcado e travado {await marked_items()}")
    await card.locator(".pick", has_text="Beto").click(); await A.wait_for_timeout(400)
    await wait_for(lambda: toast.get_by_text("Beto abre o CronologIA").count(), "o aviso novo no lugar do de antes")
    check(sorted(await marked_items()) == ["Ana", "Beto", "Davi", "Só alguns"] and await txt(toast) == "Beto abre o CronologIA Desfazer", f"{tag}: Beto marcado, com o aviso ({await txt(toast)})")
    m = await a.evaluate(MEASURE_JS)
    check(min(m["h"]) >= 44 and m["pe"] >= 16 and (m["pe"] <= 20 or m["par"]) and m["dentro"] and not m["corta"] and not m["sai"] and m["linhas"] == 1 and m["y"][0] == m["y"][1], f"{tag}: as medidas {m}")
    await card.scroll_into_view_if_needed(); await A.wait_for_timeout(250); await photo("tela")
    await toast.locator("button", has_text="Desfazer").click(); await A.wait_for_timeout(400)
    check(await marked_items() == ["Só alguns", "Ana", "Davi"], f"{tag}: Desfazer {await marked_items()}")
    d = json.loads(Path(f"{st.dir}/share/cronologia/acesso.json").read_text(encoding="utf-8"))
    check(d["todos"] is False and len(d["quem"]) == 2, f"{tag}: os outros apps leem {d}")
    # o tablet da sala, que não foi escolhido
    no = await b.new_context(**more, extra_http_headers={"x-remote-user-id": "u-tablet"})
    t = await no.new_page(); r = await t.goto(URL); read_data = await txt(t.locator("body"))
    check(r.status == 403 and read_data.startswith("CronologIA Este módulo não está liberado para você.") and await t.locator("cronologia-app").count() == 0, f"{tag}: quem não pode vê só o aviso ({read_data})")
    await t.screenshot(path=f"{SP}/shots/cracesso-nao-{theme_name}-{w}.png"); await no.close()
    await card.locator(".seg button", has_text="Todos da casa").click(); await A.wait_for_timeout(400)
    await wait_for(lambda: toast.get_by_text("Todos da casa abrem o CronologIA").count(), "o aviso novo no lugar do de antes")
    check(await txt(toast) == "Todos da casa abrem o CronologIA Desfazer", f"{tag}: de volta para a casa toda ({await txt(toast)})")

    # ---- /evento/<id>, com o id que a ferramenta cronologia_agenda devolve
    async def shell_ui(route): await route.fulfill(body=SHELL_UI, content_type="text/html")
    await ctx.route("**/casa.html", shell_ui)
    e = st.events(HOME, f"{day(3)}T00:00:00-03:00", f"{day(4)}T00:00:00-03:00", "Dentista do Davi")[0]
    key = f"{HOME}|{e['uid']}|{e.get('recurrence_id') or e['start']}"
    await A.goto(URL + "casa.html"); await A.wait_for_timeout(700)
    q = A.frame_locator("#q").locator("cronologia-app")
    await A.evaluate(PASSES, "/evento/" + quote(key, safe=""))
    await q.locator(".sheet").wait_for(); await A.wait_for_timeout(400)
    info_card = await txt(q.locator(".sheet"))
    check("Dentista do Davi" in info_card and "Levar os exames." in info_card and "Editar" in info_card, f"{tag}: /evento/<id> abre a ficha ({info_card[:90]})")
    await photo("evento")
    await q.locator(".sheet [aria-label='Fechar']").first.click(); await A.wait_for_timeout(500)
    await A.evaluate(PASSES, "/evento/" + quote(f"{HOME}|nao-existe|{day(3)}", safe=""))
    await wait_for(lambda: q.locator(".toast", has_text="Este compromisso não existe mais.").count(), f"{tag}: o que não existe mais")
    check(await q.locator(".sheet").count() == 0 and not errs, f"{tag}: sem janela e sem erro na página ({errs})")
    await ctx.close()


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for w, h, theme_name in ((390, 844, "light"), (390, 844, "dark"), (320, 640, "light"), (1280, 900, "dark")): await screen(b, w, h, theme_name)
        await b.close()

try: asyncio.run(main())
finally: st.stop(); srv.shutdown()
summary()
