"""Os limites do Google, do TomTom e da OMDb: o robô que lê as páginas (tools/tables/robot/google_limits.py, com trechos guardados delas), a rodada dele no update.py e o que os módulos fazem
com a tabela (python/google_limits.py)."""
import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from shared import google_limits as limits

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import fetch  # noqa: E402
import google_limits as robot  # noqa: E402
import update  # noqa: E402

TODAY = "2027-01-06"


def saved():
    with open(os.path.join(ROOT, "shared", "tables", "google-limits.json"), encoding="utf-8") as f:
        return json.load(f)


def site(**changed):
    """As páginas, com o que muda em cada uma: {página: função do texto, ou None para não abrir}."""
    pages = {}
    for name, file in ((robot.MAPS, "google-maps.md"), (robot.VISION, "google-vision.html"), (robot.YOUTUBE, "google-youtube.md"), (robot.TOMTOM, "tomtom-pricing.md"), (robot.OMDB, "omdb-key.html")):
        with open(os.path.join(HERE, "pages", file), encoding="utf-8") as f:
            pages[robot.PAGES[name]] = changed.get(name, lambda text: text), f.read()

    def get(url):
        change, text = pages[url]
        if change is None:
            raise fetch.FetchError("sem resposta (TimeoutError)")
        return change(text)
    return get


class RobotTest(unittest.TestCase):
    def free(self, table):
        return {name: row["gratis"] for name, row in table["data"]["servicos"].items()}

    def test_what_each_page_says(self):
        table, wrong, failed = robot.update(saved(), TODAY, site())
        self.assertEqual((wrong, failed, table["updated"]), ({}, {}, TODAY))
        self.assertEqual(self.free(table), {"lojas_perto": 1000, "lojas_texto": 1000, "lugares": 5000, "rotas": 5000, "distancias": 10000, "fotos": 1000, "videos": 100, "livros": 1000,
                                            "tomtom_lugares": 20000, "tomtom_rotas": 20000, "omdb": 1000})
        self.assertEqual({row["lido"] for name, row in table["data"]["servicos"].items() if name != "livros"}, {TODAY})
        self.assertEqual(table["data"]["servicos"]["livros"], saved()["data"]["servicos"]["livros"], "o que o Google não publica fica como está")
        limits.check_table(table["data"])
        self.assertEqual(json.loads(robot.dump(table)), table)
        self.assertEqual(robot.dump(saved()), Path(os.path.join(ROOT, "shared", "tables", "google-limits.json")).read_text(encoding="utf-8"))

    def test_a_limit_that_went_up_or_down(self):
        table, wrong, _ = robot.update(saved(), TODAY, site(youtube=lambda t: t.replace("100 `search", "40 `search"), maps=lambda t: t.replace("| 10,000 |", "| 20,000 |")))
        self.assertEqual((wrong, self.free(table)["videos"], self.free(table)["distancias"]), ({}, 40, 20000))
        self.assertEqual(robot.changes(saved()["data"], table["data"]), ["distancias: 10000 → 20000", "videos: 100 → 40"])
        table, wrong, _ = robot.update(saved(), TODAY, site(tomtom=lambda t: t.replace("Orbis Maps | 20K |", "Orbis Maps | 2.5K |"), omdb=lambda t: t.replace("1,000", "500")))
        self.assertEqual((wrong, self.free(table)["tomtom_lugares"], self.free(table)["tomtom_rotas"], self.free(table)["omdb"]), ({}, 2500, 2500, 500))

    def test_the_page_that_is_not_understood_changes_nothing(self):
        for page, change, why in ((robot.MAPS, lambda t: t.replace("Places API Text Search Pro", "Outro nome"), "Text Search Pro"), (robot.MAPS, lambda t: "<html>", "Free Usage Cap"),
                                  (robot.MAPS, lambda t: t.replace("| Pro | 5,000 |", "| Pro | Unlimited |"), "não achei"), (robot.MAPS, lambda t: t.replace("| 5,000 |", "| 500,000 |"), "salto"),
                                  (robot.MAPS, lambda t: t + t.replace("| 5,000 |", "| 6,000 |"), "não achei"), (robot.VISION, lambda t: t.replace("1000", "0"), "estranho"),
                                  (robot.VISION, lambda t: t + t.replace("1000", "900"), "não achei"), (robot.YOUTUBE, lambda t: t.replace("search.list", "x"), "YouTube"),
                                  (robot.TOMTOM, lambda t: t.replace("Free per month", "Free"), "Geocoding API"), (robot.TOMTOM, lambda t: t.replace("[Routing API]", "[Rotas]"), "Routing API"),
                                  (robot.TOMTOM, lambda t: t.replace("| 20K |", "| Contact sales |"), "não achei"), (robot.TOMTOM, lambda t: t.replace("| 20K |", "| 900M |"), "estranho"),
                                  (robot.OMDB, lambda t: t.replace("daily limit", "por dia"), "OMDb")):
            with self.subTest(page, why=why):
                table, wrong, _ = robot.update(saved(), TODAY, site(**{page: change}))
                self.assertIn(why, wrong[page])
                self.assertEqual(self.free(table), self.free(saved()))
                old = [s for s, row in table["data"]["servicos"].items() if row["lido"] != TODAY]
                self.assertEqual(set(old) - {"livros"}, {robot.MAPS: set(robot.SKUS), robot.VISION: {"fotos"}, robot.YOUTUBE: {"videos"},
                                                         robot.TOMTOM: set(robot.TOMTOM_APIS), robot.OMDB: {"omdb"}}[page], "só a página dela para")

    def test_the_round(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            path = os.path.join(folder, "google-limits.json")
            update.write(path, robot.dump(saved()))
            self.assertEqual(update.run_google_limits(folder, TODAY, False, get=site()), ([], [], "Limites grátis: lidos, sem mudança"))
            self.assertEqual(update.load(folder, "google-limits"), saved(), "sem o --out, nada é gravado")
            issues, failed, message = update.run_google_limits(folder, TODAY, True, get=site(maps=lambda t: "", vision=None, youtube=lambda t: t.replace("100 `search", "40 `search")))
            self.assertEqual(([x["title"] for x in issues], failed, message), (["Limites do Google Maps: não entendi a página"], ["Limites do Google Vision: sem resposta (TimeoutError)"], "Limites grátis: videos: 100 → 40"))
            self.assertEqual(self.free(update.load(folder, "google-limits"))["videos"], 40)
            asked = []
            update.run_google_limits(folder, TODAY, True, lambda name: name == "Limites do Google Vision", lambda url: asked.append(url) or site()(url))
            self.assertEqual(asked, [robot.PAGES[robot.VISION]], "no outro dia, só a que não respondeu")


class ModulesTest(unittest.TestCase):
    def test_where_each_module_stops(self):
        data = saved()["data"]
        self.assertEqual([limits.default_limit(data, s) for s in ("lojas_perto", "lugares", "distancias", "fotos", "videos", "livros", "tomtom_rotas", "omdb")], [900, 4500, 9000, 900, 100, 1000, 18000, 1000],
                         "onde o que passa custa dinheiro, para antes do fim")
        data["servicos"]["lojas_texto"]["gratis"] = 500
        self.assertEqual(limits.quota(data, 460, None, "lojas_perto", "lojas_texto"), {"usadas": 460, "limite": 450, "restam": 0, "padrao": 450, "gratis": 500}, "dois juntos: o menor")
        self.assertEqual(limits.quota(data, 460, 3000, "lojas_texto"), {"usadas": 460, "limite": 3000, "restam": 2540, "padrao": 450, "gratis": 500, "proprio": 3000})
        for wrong in (None, "", "900", 0, -5, 1.5, True, 10**9, [900]):
            self.assertEqual(limits.limit_of(data, wrong, "videos"), 100)

    def test_the_house_says_how_much_of_the_free_to_use(self):
        """A casa em que a chave não é de mais ninguém pode usar o grátis inteiro; onde não há cobrança, sempre foi o inteiro."""
        self.addCleanup(limits.use_percent, lambda: 90)
        data = {"servicos": {"fotos": {"gratis": 1000}, "livros": {"gratis": 1000}}}
        found = []
        for percent in (90, 100, 50):
            limits.use_percent(lambda n=percent: n)
            found.append((limits.default_limit(data, "fotos"), limits.default_limit(data, "livros"), limits.limit_of(data, 700, "fotos")))
        self.assertEqual(found, [(900, 1000, 700), (1000, 1000, 700), (500, 1000, 700)])
        spec = limits.NUMBERS["google_pct"]
        self.assertEqual((spec.start, spec.low, spec.high), (90, 10, 100))

    def test_the_table_that_is_not_right_does_not_enter(self):
        limits.check_table(saved()["data"])
        for change in (lambda s: s.pop("fotos"), lambda s: s["fotos"].update(gratis=0), lambda s: s["fotos"].update(gratis="1000"), lambda s: s["fotos"].update(gratis=True), lambda s: s["fotos"].update(gratis=10**9),
                       lambda s: s["fotos"].update(periodo=["mes"]), lambda s: s["fotos"].update(lido="29/12/2026"), lambda s: s["fotos"].update(lido=None), lambda s: s["fotos"].update(lido="2026-13-01"),
                       lambda s: s["fotos"].update(fonte="https://outro.exemplo.org/"), lambda s: s["fotos"].update(fonte="javascript:x"), lambda s: s.update(fotos=[])):
            data = copy.deepcopy(saved()["data"])
            change(data["servicos"])
            with self.assertRaises(ValueError):
                limits.check_table(data)
        for data in (None, [], {}, {"servicos": []}):
            with self.assertRaises(ValueError):
                limits.check_table(data)

    def test_the_tables_card(self):
        with tempfile.TemporaryDirectory() as folder:
            books = limits.OnlyTable(os.path.join(ROOT, "shared", "tables"), folder, lambda *a: None, "livros")
            self.assertEqual((books.for_screen()[0]["nome"], books.for_screen()[0]["conferida"]), ("Limites do Google", ""))
            books.tables.base = "http://127.0.0.1:9"
            self.assertEqual((books.refresh_now()["changed"], books.refresh_now()["failed"]), ([], 1))
            shown = limits.OnlyTable(os.path.join(ROOT, "shared", "tables"), folder, lambda *a: None, "livros", others={"consumer-law": lambda data: None, "airports": lambda data: None}, titles={"consumer-law": "Prazos"})
            self.assertEqual([row["nome"] for row in shown.for_screen()], ["Prazos", "Limites do Google"], "a que não tem nome para a pessoa não aparece")
            with unittest.mock.patch.object(shown.tables, "refresh", lambda force: {"changed": ["airports", "consumer-law"], "failed": ["google-limits"]}):
                self.assertEqual((shown.refresh_now()["changed"], shown.refresh_now()["failed"]), (["Prazos"], 1))
            both = limits.OnlyTable(os.path.join(ROOT, "shared", "tables"), folder, lambda *a: None, "livros", more={"Limite da OMDb": ("omdb",)})
            self.assertEqual([(row["nome"], row["fonte"]) for row in both.for_screen()][1], ("Limite da OMDb", robot.READABLE[robot.OMDB]))
            self.assertEqual((both.quota(3, None)["limite"], both.quota(3, 50, "omdb")["restam"]), (1000, 47))
            self.assertEqual(limits.row_for_screen(saved(), "lojas_perto", "rotas")["fonte"], robot.READABLE[robot.MAPS])


if __name__ == "__main__":
    unittest.main()
