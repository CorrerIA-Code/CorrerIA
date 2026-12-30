# MemorIA 1.141.0 (FA-N01): Mais › Configurações › Opções › Quem abre este app. Todos da casa or Só alguns, with the logins of the
# house; who administers Home Assistant is on, with the padlock, and does not answer to the tap; the Desfazer; only who administers
# sees it; and /bloco/<id> of a block that is gone says so. 390 (light and dark), 320 and 1280 px, on the preview.
#   python3 tests/access_check.py [folder for the screenshots]
import os, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent
PREVIEW = os.environ.get("MEMORIA_PREVIEW_URL") or (REPO / "preview" / "memoria-preview.html").as_uri()
SHOTS = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MEMORIA_SHOTS", Path(tempfile.gettempdir()) / "memoria-shots"))
SHOTS.mkdir(parents=True, exist_ok=True)
n_ok, failed = 0, []


def check(c, label):
    global n_ok
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c:
        n_ok += 1
    else:
        failed.append(label)


MEASURE_JS = """(el) => { const c = el.renderRoot.querySelector('#quem-abre'), r = (x) => x.getBoundingClientRect(), box = r(c);
  const bs = [...c.querySelectorAll('.seg button, .pick')].map(r), sub = c.querySelector('.sub-box');
  return { h: bs.map((b) => Math.round(b.height)), y: [...c.querySelectorAll('.pick')].map((b) => Math.round(r(b).y)), pe: Math.round(box.bottom - r(c.lastElementChild).bottom), dentro: bs.every((b) => b.left >= box.left && b.right <= box.right + 0.5),
    corta: [...c.querySelectorAll('.seg button, .pick span')].filter((x) => x.scrollWidth > x.clientWidth + 1).length, seg: Math.round(r(c.querySelector('.seg')).width), sub: sub && Math.round(r(sub).width),
    linhas: Math.max(...[...c.querySelectorAll('.seg button')].map((x) => { const g = document.createRange(); g.selectNodeContents([...x.childNodes].filter((n) => n.nodeType === 3 && n.data.trim()).pop()); return g.getClientRects().length; })),
    sai: document.documentElement.scrollWidth > innerWidth }; }"""
ORDER = "(el) => [...el.renderRoot.querySelectorAll('[role=tabpanel] .mais-head h2')].map((x) => x.textContent.trim())"

with sync_playwright() as p:
    b = p.chromium.launch()
    for scheme, w, h in (("light", 390, 844), ("dark", 390, 844), ("light", 320, 700), ("dark", 1280, 900)):
        tag = f"{scheme} {w}px"
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2 if w < 1000 else 1, color_scheme=scheme, has_touch=w < 1000, is_mobile=w < 1000)
        ctx.set_default_timeout(8000)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(PREVIEW)
        a = pg.locator("memoria-app")
        a.locator(".page-title, nav .tab").locator("visible=true").first.wait_for()
        a.evaluate("(el) => el._go('/config/opcoes')")
        card = a.locator("#quem-abre")
        card.locator(".seg button").first.wait_for()
        card.scroll_into_view_if_needed()
        check(a.evaluate(ORDER)[-1] == "Quem abre este módulo", f"{tag}: o último antes do Atalho no celular {a.evaluate(ORDER)}")
        marked_items = lambda: [x.strip() for x in card.locator("[aria-pressed=true]").all_inner_texts()]
        check(marked_items() == ["Todos da casa"] and card.locator(".pick").count() == 0, f"{tag}: nasce para a casa toda {marked_items()}")
        card.screenshot(path=str(SHOTS / f"acesso-todos-{scheme}-{w}.png"))
        card.locator(".seg button", has_text="Só alguns").click()
        card.locator(".pick").first.wait_for()
        check(marked_items() == ["Só alguns", "Ana"], f"{tag}: Só alguns: quem administra já marcado {marked_items()}")
        ana = card.locator(".pick", has_text="Ana")
        check(ana.is_disabled() and ana.evaluate("(x) => getComputedStyle(x).opacity") == "1", f"{tag}: Ana travada, sem apagar")
        card.locator(".pick", has_text="Beto").click()
        pg.wait_for_timeout(350)
        notice = " ".join(a.locator(".toast").inner_text().split())
        check(marked_items() == ["Só alguns", "Ana", "Beto"] and notice == "Beto abre o MemorIA Desfazer", f"{tag}: Beto marcado, com o aviso ({notice})")
        m = a.evaluate(MEASURE_JS)
        check(min(m["h"]) >= 44 and 16 <= m["pe"] <= 20 and m["dentro"] and not m["corta"] and not m["sai"] and m["linhas"] == 1 and m["y"][0] == m["y"][1] and (m["y"][1] < m["y"][2]) == (w < 1000), f"{tag}: as medidas {m}")
        card.scroll_into_view_if_needed()
        pg.wait_for_timeout(300)
        card.screenshot(path=str(SHOTS / f"acesso-alguns-{scheme}-{w}.png"))
        pg.screenshot(path=str(SHOTS / f"acesso-tela-{scheme}-{w}.png"))
        a.locator(".toast button", has_text="Desfazer").click()
        pg.wait_for_timeout(350)
        check(marked_items() == ["Só alguns", "Ana"], f"{tag}: Desfazer {marked_items()}")
        # quem não administra não vê o cartão
        some = a.evaluate("(el) => { el._manages = () => false; el.requestUpdate(); return el.updateComplete.then(() => !el.renderRoot.querySelector('#quem-abre')); }")
        check(some, f"{tag}: só quem administra vê")
        # o caminho de um bloco que não existe mais
        a.evaluate("(el) => el._ofBlock('naoexiste00')")
        pg.wait_for_timeout(350)
        end = [a.evaluate("(el) => el._path"), " ".join(a.locator(".toast").inner_text().split())]
        check(end == ["/blocos", "Esse bloco não existe mais."], f"{tag}: /bloco/<id> que não existe {end}")
        check(not errs, f"{tag}: sem erros {errs}")
        ctx.close()
    b.close()

print(f"{n_ok} checks passed" if not failed else f"{len(failed)} failed")
sys.exit(1 if failed else 0)
