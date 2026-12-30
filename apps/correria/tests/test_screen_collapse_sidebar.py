"""CorrerIA 1.161.0: no computador, o botão ao lado do nome recolhe a barra do lado para só os ícones das telas, a tela ganha a largura e o aparelho
lembra. No celular, nada muda. Recolhida, as conversas saem e fica o Nova conversa. Pessoas inventadas (Ana, Beto)."""
import unittest

from tests import test_screen as T
from tests.test_screen_states import Base

MEASURE_JS = """(lado) => { const c = lado.getBoundingClientRect(), b = lado.querySelector('.side-fold'), t = b.getBoundingClientRect();
  const ve = (e) => !!e && e.getClientRects().length > 0 && e.getBoundingClientRect().width > 2;
  const links = [...lado.querySelectorAll('.side-link')].map((a) => { const m = a.getBoundingClientRect(), i = a.querySelector('svg').getBoundingClientRect(), s = a.querySelector('.n-behind'), q = s && s.getBoundingClientRect(), n = a.querySelector('span:not(.n-behind)');
    return { nome: n.textContent.trim(), ve: ve(n), dica: a.getAttribute('title') || '', reto: Math.abs(i.left + i.width / 2 - m.left - m.width / 2) <= 1, selo: !q || !q.width || (q.width >= 18 && q.right <= c.right) }; });
  return { larg: Math.round(c.width), nome: b.getAttribute('aria-label'), dica: b.title, tab: b.tabIndex, dentro: t.left >= c.left && t.right <= c.right, links,
    resto: [...lado.children].filter((e) => !e.matches('.side-upper, .side-nav') && ve(e)).length, rola: lado.scrollWidth > lado.clientWidth }; }"""


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Side(Base):
    def test_a_barra_recolhe(self):
        self.open_(width=1280, height=900)
        pg = self.pg
        pg.wait_for_selector("#sidebar .side-nav")
        a = pg.locator("#sidebar").evaluate(MEASURE_JS)
        before = pg.locator("#app").evaluate("e => e.getBoundingClientRect().width")
        self.assertEqual((a["larg"], a["nome"], a["dica"], a["tab"], a["dentro"]), (272, "Recolher o menu", "Recolher o menu", -1, True))
        self.assertTrue(all(x["ve"] and not x["dica"] for x in a["links"]), a["links"])
        self.assertGreater(a["resto"], 0)
        pg.click("#sidebar .side-fold")
        f = pg.locator("#sidebar").evaluate(MEASURE_JS)
        self.assertEqual((f["larg"], f["nome"], f["tab"], f["dentro"], f["resto"], f["rola"]), (72, "Abrir o menu", -1, True, 0, False))
        self.assertEqual([x["nome"] for x in f["links"]][:len(a["links"])], [x["nome"] for x in a["links"]])
        for x in f["links"]:  # só o ícone, no meio, com o nome na dica
            self.assertEqual((x["ve"], x["dica"], x["reto"], x["selo"]), (False, x["nome"], True, True))
        self.assertEqual(pg.locator("#app").evaluate("e => e.getBoundingClientRect().width") - before, 200)
        self.assertEqual([x["nome"] for x in f["links"]][len(a["links"]):], ["Nova conversa"])
        pg.reload()
        pg.wait_for_selector("#sidebar .side-nav")
        self.assertEqual(pg.locator("#sidebar").evaluate(MEASURE_JS)["larg"], 72)
        pg.click("#sidebar .side-link[title=Mais]")
        self.assertEqual(pg.locator("#sidebar [aria-current=page]").get_attribute("title"), "Mais")
        pg.click("#sidebar [data-a=ch-nova]")  # daqui, uma conversa nova
        pg.wait_for_selector("#ch-txt")
        self.assertEqual(pg.locator("#sidebar [aria-current=page]").get_attribute("title"), "Conversa")
        pg.click("#sidebar .side-fold")
        a = pg.locator("#sidebar").evaluate(MEASURE_JS)
        self.assertEqual((a["larg"], "Nova conversa" in [x["nome"] for x in a["links"]]), (272, False))
        self.assertTrue(pg.locator("#sidebar .side-new").is_visible())
        pg.set_viewport_size({"width": 390, "height": 800})
        pg.wait_for_selector("#sidebar", state="detached")
        self.assertEqual(self.errors, [])

    def test_a_tecla_barra(self):
        """A tecla «/» leva ao Procurar da tela; sem ele, ao das conversas, mesmo com o menu recolhido. Com a dica no campo vazio, só no computador."""
        self.open_(width=1280, height=900)
        pg = self.pg
        pg.wait_for_selector("#sidebar #search-conv")
        focus = "() => [document.activeElement.id, document.activeElement.value]"
        pg.click("#sidebar .side-link:has-text('Mais')")
        pg.click("#app >> text=Configurações")
        pg.wait_for_selector("#search-config:focus")  # a tela abre com o cursor no Procurar
        # a tela é desenhada de novo com o que chega do servidor, e o cursor volta ao Procurar: espera tudo chegar e tira o cursor
        pg.wait_for_load_state("networkidle")
        pg.wait_for_function("() => { const i = document.getElementById('search-config'); if (!i) return false; if (document.activeElement === i) i.blur(); return i.parentElement.querySelector('kbd').offsetParent !== null; }")
        pg.keyboard.press("/")
        self.assertEqual(pg.evaluate(focus), ["search-config", ""])
        self.assertFalse(pg.is_visible("#search-config ~ kbd"))
        pg.keyboard.type("a/b")  # escrevendo, a barra é uma letra
        self.assertEqual(pg.evaluate(focus), ["search-config", "a/b"])
        pg.click("#sidebar .side-link:has-text('Mais')")
        pg.wait_for_selector("#search-config", state="detached")
        pg.click("#sidebar .side-fold")
        self.assertFalse(pg.is_visible("#search-conv"))
        pg.keyboard.press("/")
        self.assertEqual(pg.evaluate(focus), ["search-conv", ""])
        self.assertEqual(self.errors, [])
