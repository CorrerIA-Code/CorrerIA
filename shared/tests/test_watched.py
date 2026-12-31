"""tools/watched.py: tudo o que vem de fora tem quem vigie (os pacotes, as cópias e as tabelas), e o que fica sem ninguém aparece."""
import datetime
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tools", "tables", "robot")]
import update  # noqa: E402
import watched  # noqa: E402

BOT = '''updates:
  - package-ecosystem: docker
    directories: ["/apps/*"] # os módulos
  - package-ecosystem: npm
    directory: "/"
  - package-ecosystem: gradle
    directory: "/android"
'''


class Watched(unittest.TestCase):
    def test_everything_has_someone(self):
        found = watched.everything()
        self.assertEqual([name for rows in found.values() for name, who in rows if who == watched.NOBODY], [])
        self.assertGreater(len(found["Tabelas"]), 50)

    def test_a_package_file_outside_the_list_shows_up(self):
        places = watched.dependabot(BOT)
        self.assertEqual(places, [("docker", "/apps/*"), ("npm", "/"), ("gradle", "/android")])
        with mock.patch.object(watched, "read", return_value='{"devDependencies": {"x": "1.0.0"}}'):
            rows = dict(watched.packages(["apps/resolvia/Dockerfile", "site/Dockerfile", "package.json", "tools/nvda/package.json", "android/phone/build.gradle.kts", "README.md"], places))
        self.assertEqual([name for name, who in rows.items() if who == watched.NOBODY], ["site/Dockerfile", "tools/nvda/package.json"])
        with mock.patch.object(watched, "read", return_value='{"type": "module"}'):
            self.assertEqual(watched.packages(["apps/resolvia/package.json"], places), [], "sem pacote nenhum, nada a vigiar")

    def test_the_languages_of_the_actions_follow_the_images(self):
        texts = {"apps/a/Dockerfile": "FROM python:3.15-alpine\n", "apps/b/Dockerfile": "FROM ghcr.io/home-assistant/base:3.24\n", "site/Dockerfile": "FROM node:26-alpine\n",
                 "android/gradle/wrapper/gradle-wrapper.properties": "distributionUrl=https\\://x/gradle-9.9.4-bin.zip\n",
                 ".github/workflows/x.yml": 'python-version: "3.15"\n  node-version: 24\n  node-version: 26\n  gradle-version: "9.9.4"\n'}
        nobody = lambda: [name for name, who in watched.languages([*texts]) if who == watched.NOBODY]  # noqa: E731
        with mock.patch.object(watched, "read", lambda path: texts[path]):
            self.assertEqual(nobody(), [])
            texts["apps/a/Dockerfile"] = "FROM python:3.16-alpine\n"  # o Dependabot subiu a imagem, e a ação ficou
            self.assertEqual(nobody(), ["python 3.15 (.github/workflows/x.yml)", "python 3.16 (apps/a/Dockerfile), que nenhuma ação testa"])
            texts["apps/a/Dockerfile"] = "FROM python:3.15-alpine\n"
            texts["apps/b/Dockerfile"] = "FROM ghcr.io/home-assistant/base:9.99\n"  # a base nova, com um Node que ninguém disse qual é
            self.assertEqual(nobody(), ["node 24 (.github/workflows/x.yml)", "node da base 9.99 do Home Assistant (apps/b/Dockerfile), que nenhuma ação testa"])

    def test_a_program_copied_by_hand(self):
        rows = dict(watched.copies(["shared/vendor/lit-all.min.js", "shared/vendor/novo.min.js"]))
        self.assertIn("lit", rows["shared/vendor/lit-all.min.js"])
        self.assertEqual(rows["shared/vendor/novo.min.js"], watched.NOBODY)

    def test_only_opening_the_links_is_not_enough(self):
        with mock.patch.object(update, "sources", return_value={update.LINKS: ("x", ("stores",)), "A página": ("y", ("vaccines",))}), mock.patch.dict(update.BY_HAND, clear=True):
            rows = dict(watched.tables())
        self.assertEqual((rows["stores.json"], rows["vaccines.json"]), (watched.NOBODY, "o robô confere: A página"))


class YearlyReview(unittest.TestCase):
    def test_once_a_year_from_its_day_to_the_end_of_the_month(self):
        with tempfile.TemporaryDirectory() as folder:
            for title, day, what in update.REVIEWS:
                datetime.date.fromisoformat(f"2027-{day}")
                asked = lambda today, day=day: [i for i in update.check_by_hand(folder, {}, today) if i["mark"].startswith(f"review {day}")]  # noqa: E731
                self.assertEqual(asked(f"2027-{day[:2]}-01"), [], title)
                first, last = asked(f"2027-{day}"), asked(f"2027-{day[:2]}-28")
                self.assertEqual([i["mark"] for i in first + last], [f"review {day} 2027"] * 2, "a mesma marca: a issue abre uma vez")
                self.assertIn(what, first[0]["body"])


if __name__ == "__main__":
    unittest.main()
