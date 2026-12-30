"""tools/fixed_values.py acha o que está fixo. A prova são 441 linhas de verdade, dos dois levantamentos de 30/12/2026 (134 valores fixos e 152 máximos), lidos à mão: cada uma
tem de aparecer. Quem achar outro caso que o programa não viu põe a linha em fixtures/fixed_lines.tsv e ensina o programa."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import fixed_values as F  # noqa: E402


class Country(unittest.TestCase):
    def test_what_supposes_brazil(self):
        for line in ('n = "55" + n', "return `55${d}`;", 'return "+55" + n', 'n.startswith("55")', 'tz = "America/Sao_Paulo"', '{"countrySet": "BR"}', "language: 'pt-BR'"):
            self.assertTrue(F.COUNTRY.search(line), line)
        for line in ("width: 55px", 'model = "550"', '"1555"', "rows[55]", 'name = "BRASIL"'):
            self.assertFalse(F.COUNTRY.search(line), line)


class KnownLines(unittest.TestCase):
    def test_every_line_people_found_by_hand(self):
        with open(os.path.join(ROOT, "shared", "tests", "fixtures", "fixed_lines.tsv"), encoding="utf-8") as f:
            known = [row.split("\t", 1) for row in f.read().split("\n") if row]
        self.assertGreater(len(known), 400)
        missed = []
        for kind, line in known:
            _, read = F.module_of({"kt": "android/phone/src/main/java/a.kt", "html": "apps/economia/web/a.html"}.get(kind, f"apps/economia/{'app' if kind == 'py' else 'web'}/a.{kind}"))
            try:
                found = read(line)
            except SyntaxError:  # um pedaço de uma linha maior, em Python
                found = F.inline(line, set())
            if not any(F.suspect(text, values) for _, text, values in found):
                missed.append(line[:120])
        self.assertEqual(missed, [])

    def test_a_piece_of_a_date_or_of_a_code_is_not_a_limit(self):
        for line in ('day = now_iso()[:10]', "const ym = iso(today()).slice(0, 7);", "mark = hashlib.sha256(name).hexdigest()[:16]", "log(str(error)[:200])", "first = rows[:1]", "if len(rows) > 0:"):
            self.assertEqual(F.inline(line, set()), [], line)
        for line in ("rows = sorted(rows, key=lambda x: x['data'])[:30]", "names.slice(0, 50)", "if (days.length > 12) return;"):
            self.assertEqual(len(F.inline(line, set())), 1, line)


if __name__ == "__main__":
    unittest.main()
