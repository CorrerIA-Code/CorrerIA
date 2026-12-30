"""A conferência dos padrões de tela (tools/style.py): o que é caso, o que é número de destaque e o que sai do padrão de propósito."""
import contextlib
import importlib.util
import io
import unittest
import unittest.mock as mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("style", ROOT / "tools" / "style.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)


def left(text):
    """Os casos que nenhuma regra de propósito explica."""
    return [(kind, what) for kind, what, _, where in S.cases(text) if S.de_proposito(kind, what, where) is None]


class Style(unittest.TestCase):
    def test_a_size_out_of_the_scale_is_a_case(self):
        self.assertEqual(left(".x { font-size: 14.5px; }"), [("letra", "14.5px")])
        self.assertEqual(left(".x { font-size: 15px; }"), [])
        self.assertEqual(left('<text font-size="11">3</text>'), [("letra", "11px")])

    def test_the_corners_of_a_control_are_the_ones_of_the_app(self):
        for text in (".b { min-height: 50px; border-radius: 14px; }", ".b{height:var(--height, 50px);border-radius:999px}", "css`.b { border-radius: 10px; height: 44px; }`"):
            with self.subTest(text=text):
                self.assertEqual([kind for kind, _ in left(text)], ["cantos"])
        for text in (".b { min-height: 50px; border-radius: var(--r-ctl); }", ".b { min-height: 50px; border-radius: 12px; }", ".box { padding: 14px; border-radius: 14px; }", ".row { min-height: 40px; border-radius: 10px; }",
                     ".ic { width: 48px; height: 48px; border-radius: 14px; }", ".tab-row { min-height: 50px; border-radius: 14px; }"):
            with self.subTest(text=text):
                self.assertEqual(left(text), [])

    def test_an_icon_comes_from_the_shared_set(self):
        drawing, known = '<path d="M5 12h14"/>', {'<path d="M5 12h14"/>'}
        hand = f'html`<svg viewBox="0 0 24 24" aria-hidden="true">{drawing}</svg>`'
        for path, text, cases in (("apps/gerencia/web/screens/cash.js", hand, 1), ("apps/gerencia/web/components/icons.js", f"const P = {{ minus: '{drawing}' }}", 1),
                                  ("apps/gerencia/web/screens/cash.js", 'html`<svg viewBox="0 0 24 24">${desenhoSvg(icons.MINUS)}</svg>`', 0),
                                  ("apps/gerencia/web/screens/cash.js", "svg`<circle cx=\"${x}\" r=\"4\"/>`", 0),
                                  ("apps/gerencia/app/reports/common.py", f"IC = {{'minus': '{drawing}'}}", 0), ("apps/gerencia/app/reports/common.py", "IC = {'minus': '<path d=\"M4 12h16\"/>'}", 1)):
            with self.subTest(path=path, text=text):
                self.assertEqual(len(S.icon_list(path, text, known)), cases)

    def test_the_big_number_may_leave_the_scale_in_any_rule_of_its_class(self):
        self.assertEqual(left(".n { font: 700 40px/1 var(--font-d); font-variant-numeric: tabular-nums; }\n@media (min-width: 1000px) { .y .n { font-size: 52px; } }"), [])
        self.assertEqual(left(".n { font-variant-numeric: tabular-nums; }\n.n small { font-size: 18px; }"), [("letra", "18px")])

    def test_the_purpose_is_of_the_role_not_of_the_file(self):
        for text in (".eyebrow { text-transform: uppercase; }", ".wall-panel .hora { font-size: 44px; }", ".progress-ring.long b { font-size: 10px; }", "@media print { body { font-size: 11pt; } }",
                     "x = html`<svg class=\"app-ic\"><text font-size=\"10.5\">R$</text></svg>`", "css`.cover .sticker b { font-size: 25px; }`",
                     '<input type="checkbox" class="circle" data-x>', '<input type="checkbox" class="a"><span class="pk"></span>', '<input type="checkbox" role="switch">'):
            with self.subTest(text=text):
                self.assertEqual(left(text), [])
        for text, case in ((".card h3 { text-transform: uppercase; }", ("maiúsculas", "uppercase")), (".wall-panel small { font-size: 12.5px; }", ("letra", "12.5px")),
                           ("@media (max-width: 400px) { .t { font-size: 11px; } }", ("letra", "11px")), ('<input type="checkbox" data-x>', ("caixinha", 'type="checkbox"')),
                           ("<svg class=\"g\"><text font-size=\"10.5\">3</text></svg>", ("letra", "10.5px"))):
            with self.subTest(text=text):
                self.assertEqual(left(text), [case])

    def test_the_screens_of_today_have_no_old_case_and_no_idle_rule(self):
        self.assertEqual(S.read_base(), {})
        today, explained = S.measure()
        self.assertEqual(today, {})
        self.assertEqual([S.DE_PROPOSITO[i][1] for i, n in enumerate(explained) if not n], [])
        out = io.StringIO()
        with mock.patch.object(S, "measure", return_value=({}, [0] + explained[1:])), contextlib.redirect_stdout(out):
            self.assertEqual(S.main([]), 1)
        self.assertIn("apague-a", out.getvalue())


if __name__ == "__main__":
    unittest.main()
