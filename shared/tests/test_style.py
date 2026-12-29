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
    return [(kind, what) for kind, what, _, where in S.casos(text) if S.de_proposito(kind, what, where) is None]


class Style(unittest.TestCase):
    def test_a_size_out_of_the_scale_is_a_case(self):
        self.assertEqual(left(".x { font-size: 14.5px; }"), [("letra", "14.5px")])
        self.assertEqual(left(".x { font-size: 15px; }"), [])
        self.assertEqual(left('<text font-size="11">3</text>'), [("letra", "11px")])

    def test_the_big_number_may_leave_the_scale_in_any_rule_of_its_class(self):
        self.assertEqual(left(".n { font: 700 40px/1 var(--font-d); font-variant-numeric: tabular-nums; }\n@media (min-width: 1000px) { .y .n { font-size: 52px; } }"), [])
        self.assertEqual(left(".n { font-variant-numeric: tabular-nums; }\n.n small { font-size: 18px; }"), [("letra", "18px")])

    def test_the_purpose_is_of_the_role_not_of_the_file(self):
        for text in (".eyebrow { text-transform: uppercase; }", ".painel .hora { font-size: 44px; }", ".anel.longo b { font-size: 10px; }", "@media print { body { font-size: 11pt; } }",
                     "x = html`<svg class=\"app-ic\"><text font-size=\"10.5\">R$</text></svg>`", "css`.cover .sticker b { font-size: 25px; }`",
                     '<input type="checkbox" class="circle" data-x>', '<input type="checkbox" class="a"><span class="pk"></span>', '<input type="checkbox" role="switch">'):
            with self.subTest(text=text):
                self.assertEqual(left(text), [])
        for text, case in ((".card h3 { text-transform: uppercase; }", ("maiúsculas", "uppercase")), (".painel small { font-size: 12.5px; }", ("letra", "12.5px")),
                           ("@media (max-width: 400px) { .t { font-size: 11px; } }", ("letra", "11px")), ('<input type="checkbox" data-x>', ("caixinha", 'type="checkbox"')),
                           ("<svg class=\"g\"><text font-size=\"10.5\">3</text></svg>", ("letra", "10.5px"))):
            with self.subTest(text=text):
                self.assertEqual(left(text), [case])

    def test_the_screens_of_today_have_no_old_case_and_no_idle_rule(self):
        self.assertEqual(S.ler_base(), {})
        today, explained = S.medir()
        self.assertEqual(today, {})
        self.assertEqual([S.DE_PROPOSITO[i][1] for i, n in enumerate(explained) if not n], [])
        out = io.StringIO()
        with mock.patch.object(S, "medir", return_value=({}, [0] + explained[1:])), contextlib.redirect_stdout(out):
            self.assertEqual(S.main([]), 1)
        self.assertIn("apague-a", out.getvalue())


if __name__ == "__main__":
    unittest.main()
