"""No Quem recebe (o Resumo do dia em Configurações › Opções), a pessoa com a cor da CronologIA (a `cor` que o servidor põe, achada pelo nome) tem o
pontinho no lugar do ícone e, marcada, o fundo com 18% da cor e a borda na cor; a sem cor fica como antes. A régua contra a pessoa sem cor (o
mesmo papel); a cor do app não muda; 390 e 1280 px, escuro e claro. Pessoas inventadas (Ana, Beto)."""
import os
import unittest
import unittest.mock as mock

from tests import test_screen as T
from tests.test_screen_states import Base

S = T.S
PINK = "rgb(255, 119, 169)"
FOLKS = {"pessoas": [{"id": "person.ana", "nome": "Ana", "celular": True, "eu": True, "cor": "rosa"},
                     {"id": "person.beto", "nome": "Beto", "celular": False, "eu": False}]}
ANA, BETO = '#summary-notice [data-v="person.ana"]', '#summary-notice [data-v="person.beto"]'
BUTTON = """(sel) => { const e = document.querySelector(sel), d = e.querySelector('.pdot'), s = getComputedStyle(e);
  return { ponto: d ? getComputedStyle(d).backgroundColor : '', icone: !!e.querySelector('svg'), fundo: s.backgroundColor, borda: s.borderTopColor }; }"""
INK = """([cor, perto]) => { const t = document.createElement('span'); t.style.cssText = `display:block;border-top:1px solid ${cor};background:color-mix(in srgb, ${cor} 18%, var(--card))`;
  document.querySelector(perto).append(t); const s = getComputedStyle(t), o = [s.borderTopColor, s.backgroundColor]; t.remove(); return o; }"""
DO_APP = "(perto) => { const t = document.createElement('span'); t.style.cssText = 'display:block;background:var(--accent)'; document.querySelector(perto).append(t); const c = getComputedStyle(t).backgroundColor; t.remove(); return c; }"
RULER = """([novo, ref]) => {
  const P = ['font-size', 'font-weight', 'line-height', 'font-family', 'text-transform', 'letter-spacing', 'padding-top',
    'padding-bottom', 'border-top-width', 'border-top-left-radius', 'column-gap', 'flex-direction'];
  const med = (e) => { const c = getComputedStyle(e), o = {}; for (const p of P) o[p] = c.getPropertyValue(p);
    o.altura = Math.round(e.getBoundingClientRect().height); return o; };
  const A = med(document.querySelector(novo)), B = med(document.querySelector(ref));
  return Object.keys(A).filter(k => A[k] !== B[k]).map(k => `${k}: ${A[k]} ≠ ${B[k]} (referência)`);
}"""
APP_COLOR = "() => getComputedStyle(document.documentElement).getPropertyValue('--accent').trim()"


class PeopleColor(Base):
    def setUp(self):
        Base.setUp(self)
        self.publish_app()  # o Resumo do dia só com a IA (um app com ferramentas)
        p = mock.patch.object(S, "people_of_notice", lambda u: FOLKS)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(S.save_config, {"resumo": False, "resumo_semana": False, "resumo_para": []})
        S.save_config({"resumo": True, "resumo_para": []})

    def test_quem_recebe(self):
        for width, theme_name in ((390, "dark"), (390, "light"), (1280, "dark")):
            with self.subTest(largura=width, tema=theme_name):
                S.save_config({"resumo_para": []})
                self.open_(width=width, height=900, before=lambda pg: pg.emulate_media(color_scheme=theme_name))
                if width < 1000:
                    self.options("opcoes")
                else:  # no computador, Configurações fica na barra lateral
                    self.pg.click('#sidebar [data-a="lado-ir"][data-v="mais"]')
                    self.pg.click('.more-list [data-a="opcoes"]')
                    self.pg.click('.tab-row [data-v="opcoes"]')
                    self.pg.wait_for_selector('.tab-row [data-v="opcoes"].on')
                self.pg.wait_for_selector(ANA)
                color0 = self.pg.evaluate(APP_COLOR)
                a, b = self.pg.evaluate(BUTTON, ANA), self.pg.evaluate(BUTTON, BETO)
                self.assertEqual([a["ponto"], a["icone"], b["ponto"], b["icone"]], [PINK, False, "", True], "a Ana com o pontinho rosa; o Beto com o ícone")
                self.assertEqual(self.pg.evaluate(RULER, [ANA, BETO]), [], "a pessoa com cor igual à sem cor (o mesmo papel)")
                self.pg.click(ANA)
                self.pg.wait_for_selector(ANA + '[aria-pressed="true"]')
                a = self.pg.evaluate(BUTTON, ANA)
                self.assertEqual([a["borda"], a["fundo"]], self.pg.evaluate(INK, [PINK, "#summary-notice"]), "a Ana marcada no fundo e na borda rosa")
                self.pg.click(BETO)
                self.pg.wait_for_selector(BETO + '[aria-pressed="true"]')
                self.assertEqual(self.pg.evaluate(BUTTON, BETO)["fundo"], self.pg.evaluate(DO_APP, "#summary-notice"), "o Beto, sem cor, marcado na cor do app como antes")
                self.assertEqual(self.pg.evaluate(RULER, [ANA, BETO]), [], "as duas marcadas, iguais")
                self.assertEqual(self.pg.evaluate(APP_COLOR), color0, "a cor do app não muda")
                self.assertFalse(self.pg.evaluate("document.documentElement.scrollWidth > innerWidth"), "nada passa da largura")
                if os.environ.get("CORRERIA_PRINTS"):  # os prints para conferir a olho
                    self.pg.locator("#summary-notice").scroll_into_view_if_needed()
                    self.pg.screenshot(path=os.path.join(os.environ["CORRERIA_PRINTS"], f"correria-pessoas-cor-{theme_name}-{width}.png"))
                self.pg.close()


if __name__ == "__main__":
    unittest.main()
