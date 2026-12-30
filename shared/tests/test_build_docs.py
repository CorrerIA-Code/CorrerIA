"""O montador dos manuais (tools/build_docs.py): os trechos de cada módulo e o índice do alto."""
import importlib.util
import sys
import unittest
from pathlib import Path

from shared import manual

TOOLS = Path(__file__).resolve().parents[2] / "tools"
sys.path.insert(0, str(TOOLS))
spec = importlib.util.spec_from_file_location("build_docs", TOOLS / "build_docs.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)

NAMES = {"gerencia": "GerencIA", "economia": "EconomIA", "correria": "CorrerIA"}
TOPIC = f"""{B.NOTE} E o resto da nota.

## IA

Vale para todos.
###### Só: GerencIA, EconomIA
- só dos dois

###### Menos: CorrerIA
- de quem não é a central
###### Em todos
Fim."""


class Cut(unittest.TestCase):
    def of(self, app, text=TOPIC):
        return B.cut(text, app, NAMES, "ia.md").strip().split("\n")

    def test_each_manual_gets_only_its_own(self):
        self.assertEqual(self.of("gerencia"), ["## IA", "", "Vale para todos.", "- só dos dois", "", "- de quem não é a central", "Fim."])
        self.assertEqual(self.of("correria"), ["## IA", "", "Vale para todos.", "", "Fim."], "o vão antes de uma marca é de todos")

    def test_a_wrong_mark_stops(self):
        for bad in ("###### Só: Ninguém", "###### Outra coisa", "<!-- only: gerencia -->"):
            with self.assertRaises(B.Wrong, msg=bad):
                self.of("gerencia", f"## IA\n{bad}\nx")


class Index(unittest.TestCase):
    TEXT = "# App\n\nPara quê.\n\n## O **título**\n\n```\n## não é\n```\n\n### Mais fundo\n\n## Dados & cópias\n\n## Mais fundo"

    def test_the_anchor_is_the_one_of_github(self):
        self.assertEqual(B.titles(self.TEXT), [("O título", "o-título"), ("Dados & cópias", "dados--cópias"), ("Mais fundo", "mais-fundo-1")])

    def test_it_comes_before_the_first_topic_in_one_line(self):
        lines = B.with_index(self.TEXT).split("\n")
        self.assertTrue(lines[4].startswith("<table>"))
        self.assertIn('<a href="#dados--cópias">Dados &amp; cópias</a>', lines[4])
        self.assertEqual(lines[6], "## O **título**")
        self.assertEqual(B.with_index("# App\n\nSem assunto."), "# App\n\nSem assunto.")

    def test_the_answers_of_how_to_do_it_skip_the_index(self):
        plain = "# App\n\nPara quê.\n\n## Caixa\n\nEm **Mais › Caixa**, toque em Adicionar."
        self.assertIn("<table>", B.with_index(plain))
        self.assertEqual(manual.separate(B.with_index(plain)), manual.separate(plain))
        self.assertEqual(manual.separate(B.with_index(plain, "gerencia")), manual.separate(plain), "nem o ícone da seção")

    def test_the_icon_keeps_the_address_of_the_section(self):
        text = B.with_index("# App\n\n## Caixa\n\nx\n\n## Dados\n\ny", "gerencia")
        self.assertRegex(text, r'## <img src="[^"]+/apps/gerencia/docs/icons/wallet\.svg" [^>]*>&nbsp;Caixa\n')
        self.assertEqual(B.titles(text), [("Caixa", "caixa"), ("Dados", "dados")])
        with self.assertRaises(B.Wrong):
            B.with_index("## Seção sem ícone", "gerencia")

    def test_every_section_and_topic_has_its_icon_and_name(self):
        apps, titles = B.index(), B.json.loads((B.TOPICS / "index.json").read_text(encoding="utf-8"))["titles"]
        self.assertEqual(set(B.COLORS), set(apps))
        self.assertFalse(set(titles) - {t for c in apps.values() for t in c["topics"]}, "um nome de assunto que nenhum manual usa")
        self.assertEqual(B.write_icons(apps, check=True), [])


if __name__ == "__main__":
    unittest.main()
