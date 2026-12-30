"""MemorIA 1.122.0: no computador, o botão ao lado do nome recolhe a barra do lado para só os ícones das telas, a tela ganha a largura e o aparelho
lembra. No celular, nada muda. Na prévia, com a casa inventada dela."""
import os
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent
PREVIEW = os.environ.get("MEMORIA_PREVIEW_URL") or (REPO / "preview" / "memoria-preview.html").as_uri()
SHOTS = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MEMORIA_SHOTS", Path(tempfile.gettempdir()) / "memoria-shots"))
SHOTS.mkdir(parents=True, exist_ok=True)
SCREEN = ".page"
MEASURE_JS = """(lado) => { const c = lado.getBoundingClientRect(), b = lado.querySelector('.side-fold'), t = b.getBoundingClientRect();
  const ve = (e) => !!e && e.getClientRects().length > 0 && e.getBoundingClientRect().width > 2;
  const links = [...lado.querySelectorAll('.side-link')].map((a) => { const m = a.getBoundingClientRect(), i = a.querySelector('svg').getBoundingClientRect(), s = a.querySelector('.side-badge'), q = s && s.getBoundingClientRect(), n = a.querySelector('span:not(.side-badge)');
    return { nome: n.textContent.trim(), ve: ve(n), dica: a.getAttribute('title') || '', reto: Math.abs(i.left + i.width / 2 - m.left - m.width / 2) <= 1, selo: !q || !q.width || (q.width >= 18 && q.right <= c.right) }; });
  return { larg: Math.round(c.width), nome: b.getAttribute('aria-label'), dica: b.title, tab: b.tabIndex, dentro: t.left >= c.left && t.right <= c.right, links,
    resto: [...lado.children].filter((e) => !e.matches('.side-upper, .side-nav') && ve(e)).length, rola: lado.scrollWidth > lado.clientWidth }; }"""
passed, failed = 0, []


def check(cond, label):
    global passed
    print(("PASS " if cond else "FAIL ") + label, flush=True)
    if cond:
        passed += 1
    else:
        failed.append(label)


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        for tag in ("light", "dark"):
            ctx = b.new_context(viewport={"width": 1280, "height": 860}, color_scheme=tag)
            pg = ctx.new_page()
            pg.set_default_timeout(8000)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(PREVIEW)
            side = pg.locator("memoria-app .side")
            side.locator(".side-link").first.wait_for(); pg.wait_for_timeout(500)
            a = side.evaluate(MEASURE_JS)
            before = pg.locator(SCREEN).first.evaluate("e => e.getBoundingClientRect().width")
            check((a["larg"], a["nome"], a["dica"], a["tab"], a["dentro"]) == (272, "Recolher o menu", "Recolher o menu", -1, True), f"{tag}: aberta, com o botão ao lado do nome, fora do Tab ({a['larg']}, {a['nome']}, {a['tab']})")
            check(all(x["ve"] and not x["dica"] for x in a["links"]) and a["resto"] > 0, f"{tag}: os nomes à vista e, embaixo, a lista ({a['resto']})")
            side.locator(".side-fold").click(); pg.wait_for_timeout(300)
            f = side.evaluate(MEASURE_JS)
            check((f["larg"], f["nome"], f["tab"], f["dentro"], f["resto"], f["rola"]) == (72, "Abrir o menu", -1, True, 0, False), f"{tag}: recolhida, só os ícones ({f['larg']}, {f['nome']}, resto {f['resto']}, rola {f['rola']})")
            check([x["nome"] for x in f["links"]] == [x["nome"] for x in a["links"]] and len(f["links"]) >= 5, f"{tag}: as mesmas telas ({[x['nome'] for x in f['links']]})")
            check(all((x["ve"], x["dica"], x["reto"], x["selo"]) == (False, x["nome"], True, True) for x in f["links"]), f"{tag}: cada ícone no meio, com o nome na dica ({[x for x in f['links'] if not x['reto'] or not x['selo'] or x['ve'] or x['dica'] != x['nome']]})")
            after = pg.locator(SCREEN).first.evaluate("e => e.getBoundingClientRect().width")
            check(after - before == 200, f"{tag}: a tela ganha a largura ({before} → {after})")
            pg.screenshot(path=f"{SHOTS}/lado-curto-{tag}.png")
            pg.reload(); side.locator(".side-link").first.wait_for(); pg.wait_for_timeout(400)
            f = side.evaluate(MEASURE_JS)
            check(f["larg"] == 72, f"{tag}: o aparelho lembra ({f['larg']})")
            side.locator('.side-link[title="Mais"]').click(); pg.wait_for_timeout(300)
            check(side.locator('[aria-current="page"]').get_attribute("title") == "Mais", f"{tag}: o ícone leva à tela")
            side.locator(".side-fold").click(); pg.wait_for_timeout(300)
            a = side.evaluate(MEASURE_JS)
            check(a["larg"] == 272 and a["resto"] > 0, f"{tag}: aberta de novo ({a['larg']})")
            # A tecla «/» leva ao Procurar da tela; sem ele, ao das Folhas
            focus = "() => { const a = document.querySelector('memoria-app').shadowRoot.activeElement; return a ? [a.getAttribute('aria-label'), a.value] : null; }"
            pg.keyboard.press("/"); pg.wait_for_timeout(400)
            f = pg.evaluate(focus)
            check(f == ["Procurar nas folhas", ""], f"{tag}: a tecla / leva ao Procurar das Folhas ({f})")
            pg.keyboard.type("a/b")
            check(pg.evaluate(focus) == ["Procurar nas folhas", "a/b"], f"{tag}: escrevendo, a barra é uma letra")
            pg.keyboard.press("Control+a"); pg.keyboard.press("Delete")
            pg.evaluate("document.querySelector('memoria-app').shadowRoot.activeElement.blur()"); pg.wait_for_timeout(100)
            check(pg.is_visible(".search-box kbd"), f"{tag}: a dica no campo vazio")
            side.locator(".side-link", has_text="Blocos").click(); pg.wait_for_timeout(400)
            pg.evaluate("document.querySelector('memoria-app').shadowRoot.activeElement?.blur()")  # a tela abre com o cursor no Procurar
            pg.keyboard.press("/")
            f = pg.evaluate(focus)
            check(f == ["Procurar bloco", ""] and not pg.is_visible("#search-blocos ~ kbd"), f"{tag}: nos Blocos, ao Procurar deles ({f})")
            pg.evaluate("document.querySelector('memoria-app').shadowRoot.activeElement.blur()")
            pg.set_viewport_size({"width": 390, "height": 844}); pg.wait_for_timeout(200)
            check(not pg.is_visible("#search-blocos ~ kbd"), f"{tag}: no celular, sem a dica")
            check(not side.is_visible() and not errors, f"{tag}: no celular, sem a barra do lado ({errors})")
            ctx.close()
        b.close()


main()
print(f"{passed} checks passed" if not failed else f"{len(failed)} FALHAS: {failed}")
raise SystemExit(1 if failed else 0)
