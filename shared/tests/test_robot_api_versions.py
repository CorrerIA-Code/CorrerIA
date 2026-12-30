"""A conferência semanal das versões das APIs, com as páginas do Google, da Microsoft e do Spotify de mentira."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import api_versions as robot  # noqa: E402
import fetch  # noqa: E402
import update  # noqa: E402

with open(os.path.join(ROOT, "shared", "tables", "api-versions.json"), encoding="utf-8") as _file:
    DATA = json.load(_file)["data"]


class RobotApiVersionsTest(unittest.TestCase):
    def setUp(self):
        self.pages = {robot.MICROSOFT: "<p>The <b>current version</b> of Microsoft Graph is v1.0. These APIs…</p>", robot.SPOTIFY: "servers:\n  - url: https://api.spotify.com/v1\npaths:\n",
                      robot.NOTEBOOK.format("v1"): '{"title": "API"}', robot.NOTEBOOK.format("v2"): fetch.FetchError("o site respondeu 404"),
                      robot.GEMINI.format("v1beta"): '{"title": "API"}', robot.GEMINI.format("v2"): fetch.FetchError("o site respondeu 404"), robot.GEMINI.format("v2beta"): fetch.FetchError("o site respondeu 404"),
                      robot.ROUTES.format("v2"): "<h1>computeRoutes</h1>", robot.ROUTES.format("v3"): fetch.FetchError("o site respondeu 404")}
        for service, (api, _, notes) in robot.GOOGLE.items():
            self.catalog(api, DATA[service])
            self.pages[notes] = "<p>Nothing about versions.</p>"

    def catalog(self, api, *versions):
        self.pages[robot.DIRECTORY.format(api)] = json.dumps({"items": [{"version": v} for v in versions]})

    def get(self, url):
        page = self.pages[url]
        if isinstance(page, Exception):
            raise page
        return page

    def run_it(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            update.write(os.path.join(folder, "api-versions.json"), json.dumps({"data": DATA}))
            return update.WEEKLY[robot.NAME](folder, "2026-12-30", True, review=lambda data: robot.review(data, self.get))

    def test_nothing_new(self):
        self.catalog("drive", "v2", "v3")
        self.catalog("calendar", "v3", "v4beta", "v4alpha1")
        self.assertEqual(self.run_it(), ([], [], ""), "a de antes e a de teste não contam")

    def test_a_new_version_is_one_issue(self):
        self.catalog("safebrowsing", "v4", "v5", "v6")
        self.pages[robot.MICROSOFT] = "The current version of Microsoft Graph is v2.0."
        self.pages[robot.SPOTIFY] = "servers:\n  - url: https://api.spotify.com/v1\n  - url: https://api.spotify.com/v2\n"
        self.pages[robot.NOTEBOOK.format("v2")] = '{"title": "API"}'
        issues, failed, _ = self.run_it()
        self.assertEqual([(x["mark"], x["title"]) for x in issues],
                         [("api-versions new safe_browsing v6", "Google Safe Browsing: saiu a versão v6 da API"), ("api-versions new gemini_notebook v2", "Gemini Notebook: saiu a versão v2 da API"),
                          ("api-versions new microsoft_graph v2.0", "Microsoft Graph: saiu a versão v2.0 da API"), ("api-versions new spotify v2", "Spotify: saiu a versão v2 da API")])
        self.assertEqual(failed, [])
        self.assertIn("`safe_browsing` em `tables/api-versions.json`", issues[0]["body"])

    def test_the_ones_told_version_by_version(self):
        """O Gemini usa a de teste: a de teste seguinte conta como nova. As Rotas, pelo manual de cada versão."""
        self.pages[robot.GEMINI.format("v2beta")] = '{"title": "API"}'
        self.pages[robot.ROUTES.format("v3")], self.pages[robot.ROUTES.format("v2")] = "<h1>computeRoutes</h1>", fetch.FetchError("o site respondeu 404")
        self.assertEqual([x["title"] for x in self.run_it()[0]], ["Gemini: saiu a versão v2beta da API", "Google Routes: saiu a versão v3 da API", "Google Routes: a versão v2 da API vai sair do ar"])
        self.assertLess(robot.rank("v1beta"), robot.rank("v1"))
        self.assertLess(robot.rank("v1"), robot.rank("v2beta"))

    def test_the_end_of_ours(self):
        notes = {service: x[2] for service, x in robot.GOOGLE.items()}
        self.pages[notes["google_sheets"]] = "<li>Google <b>Sheets API v4</b> will be turned down on August 2, 2030. For more information…</li>"
        self.pages[notes["safe_browsing"]] = "Warning: The Safe Browsing APIs (v5) are deprecated. Visit the migration guide."
        self.catalog("tasks", "v2")
        self.assertEqual([x["mark"] for x in self.run_it()[0]], ["api-versions new google_tasks v2", "api-versions end google_tasks v1", "api-versions end google_sheets v4", "api-versions end safe_browsing v5"])
        self.assertIn("turned down on August 2, 2030", self.run_it()[0][2]["body"])

    def test_the_end_of_something_else(self):
        for text in ("Google Sheets API v3 is turned down.", "The enforceExpansiveAccess parameter is now deprecated for all methods (v2 and v4).", "Versions v4 of the Sheets Postmaster API are deprecated.",
                     "Sheets API v4 is now available. The old one is deprecated.", "Sheets API v40 is deprecated."):
            self.assertEqual(robot.says_the_end(text, "Sheets", "v4"), "", text)

    def test_a_page_that_changed_or_did_not_answer_does_not_hide_the_others(self):
        self.pages[robot.DIRECTORY.format("gmail")] = "{}"
        self.pages[robot.MICROSOFT] = "Outra página"
        self.pages[robot.SPOTIFY] = fetch.FetchError("o site respondeu 503")
        self.catalog("youtube", "v3", "v4")
        issues, failed, _ = self.run_it()
        self.assertEqual([x["title"] for x in issues], ["Versões das APIs: não entendi a página do Gmail", "YouTube: saiu a versão v4 da API", "Versões das APIs: não entendi a página do Microsoft Graph"])
        self.assertEqual(failed, ["Versões das APIs: Spotify (o site respondeu 503)"])

    def test_every_service_has_who_watches(self):
        self.assertEqual({*robot.READ, "meta_graph"}, set(DATA))
        self.assertIn(robot.TABLE, update.BY_HAND, "a da Meta, à mão")
        self.assertTrue(all(fetch.allowed(url) for url in self.pages))


if __name__ == "__main__":
    unittest.main()
