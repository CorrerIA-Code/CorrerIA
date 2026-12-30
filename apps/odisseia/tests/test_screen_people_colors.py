"""A cor de cada pessoa vem do `pessoas` do integracao.json da CronologIA (um arquivo de mentira), achada pelo nome. O botão da pessoa com cor (Quem,
Quem recebe, Alterar vários, o filtro Quem) tem o pontinho na cor dela e, marcado, o fundo clarinho nessa cor; o da pessoa que não está lá fica
neutro, como antes. A bolinha na linha do título usa a da CronologIA e, sem ela, a da ordem da casa (sem as que a CronologIA já deu). A régua
contra o botão Todos (o mesmo papel); o tema não muda. Pessoas inventadas (Ana, Beto) e o Rex, o cachorro."""
import json
import os
import tempfile
import unittest

from tests import test_screen as T
from tests.support import S

PINK, PINK_RGB = "rosa", "rgb(255, 119, 169)"  # a Ana (Ana Souza na CronologIA)
BLUE_RGB = "rgb(98, 181, 255)"  # a bolinha do Beto, que não está lá: a 1ª da ordem da casa que ninguém da CronologIA tem
RULER = """([novo, ref]) => {
  const P = ['font-size', 'font-weight', 'line-height', 'font-family', 'text-transform', 'letter-spacing', 'padding-top',
    'padding-bottom', 'border-top-width', 'border-top-left-radius', 'column-gap', 'min-height'];
  const med = (e) => { const c = getComputedStyle(e), o = {}; for (const p of P) o[p] = c.getPropertyValue(p);
    o.altura = Math.round(e.getBoundingClientRect().height); return o; };
  const a = document.querySelector(novo), b = document.querySelector(ref);
  if (!a || !b) return ['não achei ' + (a ? ref : novo)];
  const A = med(a), B = med(b);
  return Object.keys(A).filter(k => A[k] !== B[k]).map(k => `${k}: ${A[k]} ≠ ${B[k]} (referência)`);
}"""
BUTTON = """(sel) => { const e = document.querySelector(sel); if (!e) return null; const d = e.querySelector('.dot'), s = getComputedStyle(e);
  return { ponto: d ? getComputedStyle(d).backgroundColor : '', icone: !!e.querySelector('svg'), fundo: s.backgroundColor, borda: s.borderTopColor }; }"""
INK = """([cor, perto]) => { const t = document.createElement('span'); t.style.cssText = `display:block;border-top:1.5px solid ${cor};background:color-mix(in srgb, ${cor} 18%, transparent)`;
  document.querySelector(perto).append(t); const s = getComputedStyle(t), o = [s.borderTopColor, s.backgroundColor]; t.remove(); return o; }"""
THEME = "() => [document.documentElement.dataset.theme, getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()]"
DO_APP = "(perto) => { const t = document.createElement('span'); t.style.cssText = 'display:block;background:var(--accent)'; document.querySelector(perto).append(t); const c = getComputedStyle(t).backgroundColor; t.remove(); return c; }"


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class PeopleColor(unittest.TestCase):
    setUpClass = classmethod(T.TestScreen.setUpClass.__func__)
    tearDownClass = classmethod(T.TestScreen.tearDownClass.__func__)
    default_value = T.TestScreen.default_value

    def setUp(self):
        T.TestScreen.setUp(self)
        os.makedirs(os.path.dirname(S.CRONOLOGIA_FILE), exist_ok=True)
        with open(S.CRONOLOGIA_FILE, "w", encoding="utf-8") as f:
            json.dump({"app": "cronologia", "pessoas": [{"nome": "Ana Souza", "pet": False, "cor": PINK}, {"nome": "Rex", "pet": True, "cor": "ouro"}]}, f)
        self.tid = S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "person.ana")["titulo"]["id"]
        S.add({"tipo": "filme", "tmdb": 103, "situacao": "quero"}, "person.beto")

    def open_(self, width=390, theme_name="dark"):
        pg = T.TestScreen.open_(self, width, theme_name)
        self.addCleanup(lambda: self.assertEqual(self.errors, [], "nenhum erro na página"))
        return pg

    def colors(self, pg, sel_ana, sel_beto, where):
        """A Ana com o pontinho rosa no lugar do ícone; o Beto, sem cor lá, sem pontinho."""
        ana, beto = pg.evaluate(BUTTON, sel_ana), pg.evaluate(BUTTON, sel_beto)
        self.assertEqual([ana["ponto"], ana["icone"], beto["ponto"]], [PINK_RGB, False, ""], where + ": os pontinhos")
        return ana, beto

    def test_o_servidor_manda_a_cor_achada_pelo_nome(self):
        self.assertEqual(S.options_state()["pessoas"], [{"id": "person.ana", "nome": "Ana", "cor": PINK}, {"id": "person.beto", "nome": "Beto"}])
        os.remove(S.CRONOLOGIA_FILE)
        self.assertEqual(S.options_state()["pessoas"], [{"id": "person.ana", "nome": "Ana"}, {"id": "person.beto", "nome": "Beto"}], "sem o arquivo, sem cor")

    def test_quem_na_ficha_e_no_filtro(self):
        for width, theme_name in ((390, "dark"), (390, "light"), (1280, "dark")):
            with self.subTest(largura=width, tema=theme_name):
                pg = self.open_(width, theme_name)
                theme0 = pg.evaluate(THEME)
                nav = "#nav" if width < 1000 else "#sidebar"
                pg.click(f"{nav} [data-v=buscar]")
                pg.wait_for_selector(f"[data-a=abrir][data-id='{self.tid}']")
                styles = pg.evaluate("[...document.querySelectorAll('.people-mini .av')].map(a => getComputedStyle(a).backgroundColor)")
                self.assertEqual(sorted(set(styles)), sorted([BLUE_RGB, PINK_RGB]), "as bolinhas: a Ana no rosa de lá, o Beto no azul da ordem")
                # o filtro Quem: o chip da Ana com o pontinho na cor; o do Beto como antes
                chip_ana, chip_beto = "[data-a=filtro-set][data-k=quem][data-v='person.ana']", "[data-a=filtro-set][data-k=quem][data-v='person.beto']"
                pg.wait_for_selector(chip_ana, state="attached")
                self.colors(pg, chip_ana, chip_beto, f"{width} {theme_name} filtro")
                # a ficha: Quem com a Ana marcada (no fundo rosa a 18% e a borda rosa) e o Todos ao lado (a régua)
                pg.click(f"[data-a=abrir][data-id='{self.tid}']")
                pg.wait_for_selector(".page-sheet [data-a=quem]")
                ana, beto = self.colors(pg, ".page-sheet [data-a=quem][data-v='person.ana']", ".page-sheet [data-a=quem][data-v='person.beto']", f"{width} {theme_name} ficha")
                self.assertTrue(beto["icone"], "o Beto com o ícone de sempre")
                self.assertEqual([ana["borda"], ana["fundo"]], pg.evaluate(INK, [PINK_RGB, ".page-sheet .choices"]), "a Ana marcada no fundo clarinho e na borda rosa")
                self.assertEqual(pg.evaluate(RULER, [".page-sheet [data-a=quem][data-v='person.ana']", ".page-sheet [data-a=sit].on"]), [], "a pessoa marcada igual à Situação marcada")
                b = ".page-sheet [data-a=quem][data-v='person.beto']"
                pg.wait_for_selector(b + ":not(.on)")
                pg.click(b)
                pg.wait_for_selector(b + ".on")
                self.assertEqual(pg.evaluate(BUTTON, b)["fundo"], pg.evaluate(DO_APP, ".page-sheet .choices"), "o Beto, sem cor, marcado na cor do app")
                pg.click(b)  # tira de novo (a próxima largura começa igual)
                pg.wait_for_selector(b + ":not(.on)")
                self.assertEqual(pg.evaluate(THEME), theme0, "o tema e a cor do app não mudam")
                self.default_value(pg, f"{width} {theme_name} ficha")
                pg.locator(".page-sheet [data-a=quem]").first.scroll_into_view_if_needed()
                pg.screenshot(path=os.path.join(os.environ.get("ODISSEIA_SHOTS") or tempfile.gettempdir(), f"pessoas-cor-ficha-{theme_name}-{width}.png"))

    def test_alterar_varios(self):
        pg = self.open_()
        pg.click("#nav [data-v=buscar]")
        pg.click("[data-a=sel-comecar]")
        pg.click("[data-a=sel-todos]")
        pg.click("[data-a=sel-alterar]")
        pg.wait_for_selector(".page-sheet [data-a=lote-quem][data-v='person.ana']")
        self.colors(pg, ".page-sheet [data-a=lote-quem][data-v='person.ana']", ".page-sheet [data-a=lote-quem][data-v='person.beto']", "Alterar vários")
        self.assertEqual(pg.evaluate(RULER, [".page-sheet [data-a=lote-quem][data-v='person.ana']", ".page-sheet [data-a=lote-quem][data-v='__todos__']"]), [], "a pessoa igual ao Todos")
        pg.click(".page-sheet [data-a=lote-quem][data-v='person.ana']")
        pg.wait_for_selector(".page-sheet [data-a=lote-quem][data-v='person.ana'].on")
        ana = pg.evaluate(BUTTON, ".page-sheet [data-a=lote-quem][data-v='person.ana']")
        self.assertEqual([ana["borda"], ana["fundo"]], pg.evaluate(INK, [PINK_RGB, ".page-sheet .choices"]))
        self.default_value(pg, "Alterar vários")

    def test_quem_recebe(self):
        """O Quem recebe das Novidades: a Ana com o pontinho rosa; marcada, no fundo rosa."""
        S.store_igdb(T.support.IGDB_ID, T.support.IGDB_SECRET)
        d = S.read()
        d["ajustes"].update(novidades=True, nov_cada=7, nov_aviso=True)
        S.save_titles(d)
        pg = self.open_()
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=opcoes]")
        a, b = "[data-a=nov-pessoa][data-v='person.ana']", "[data-a=nov-pessoa][data-v='person.beto']"
        pg.wait_for_selector(a)
        self.colors(pg, a, b, "Quem recebe")
        self.assertEqual(pg.evaluate(RULER, [a, b]), [], "a pessoa com cor igual à sem cor (o mesmo papel)")
        pg.click(a)
        pg.wait_for_selector(a + ".on")
        ana = pg.evaluate(BUTTON, a)
        self.assertEqual([ana["borda"], ana["fundo"]], pg.evaluate(INK, [PINK_RGB, "#novidades"]))
        self.default_value(pg, "Quem recebe")


if __name__ == "__main__":
    unittest.main()
