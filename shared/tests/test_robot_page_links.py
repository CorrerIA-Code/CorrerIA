"""A conferência mensal dos links das telas e do manual, sem abrir nenhum de verdade."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import fetch  # noqa: E402
import links  # noqa: E402
import page_links as robot  # noqa: E402
import update  # noqa: E402

GOOD, GONE, SCREEN = "https://um.exemplo/ajuda", "https://dois.exemplo/passos", "https://www.gov.br/esocial/pt-br"


class PageLinksTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder, self.list = folder.name, os.path.join(folder.name, "lista.json")
        update.write(self.list, json.dumps({GOOD: ["docs/topics/a.md"], GONE: [f"apps/a/web/{n}.js" for n in range(6)]}))
        update.write(os.path.join(self.folder, "service-addresses.json"), json.dumps({"data": {"esocial": SCREEN, "ms365_calendar": ""}}))
        self.dead, self.asked = {}, []

    def run_it(self, day, save=True):
        def visit(urls):
            self.asked.append(urls)
            if isinstance(self.dead, Exception):
                raise self.dead
            return {url: self.dead.get(url, (links.OPENED, "")) for url in urls}
        with contextlib.redirect_stdout(io.StringIO()):
            return update.run_page_links(self.folder, day, save, visit=visit, path=self.list)

    def test_once_a_month_with_the_pages_of_the_table(self):
        self.assertEqual(self.run_it("2027-01-06"), ([], [], ""))
        self.assertEqual(self.asked, [[GOOD, GONE, SCREEN]], "a vazia já saiu da tela")
        self.run_it("2027-01-13")
        self.assertEqual(len(self.asked), 1)
        self.run_it("2027-02-03")
        self.assertEqual(len(self.asked), 2)

    def test_one_issue_with_all_and_where_each_one_is(self):
        self.dead = {GONE: (links.DEAD, "a página não existe (404)"), SCREEN: (links.DEAD, "manda para outro site: x.exemplo"), GOOD: (links.UNKNOWN, "o site respondeu 403")}
        issue, = self.run_it("2027-01-06")[0]
        self.assertEqual(issue["title"], "2 endereços das telas e do manual não existem mais")
        self.assertIn(f"- {GONE}\n  a página não existe (404), desde 06/01/2027. Em apps/a/web/0.js, apps/a/web/1.js, apps/a/web/2.js, apps/a/web/3.js e mais 2", issue["body"])
        self.assertIn("`esocial` em tables/service-addresses.json", issue["body"])
        self.assertNotIn(GOOD, issue["body"], "um site que recusa robô não está parado")
        self.assertEqual(self.run_it("2027-02-03")[0][0]["mark"], issue["mark"], "a mesma lista não abre outra")
        self.dead = {}
        self.assertEqual(self.run_it("2027-03-03")[0], [{"mark": issue["mark"], "close": "Todos os endereços voltaram a abrir em 03/03/2027."}])

    def test_the_ones_that_refuse_a_robot_go_to_a_person_every_six_months(self):
        self.dead = {GONE: (links.UNKNOWN, links.NO_ROBOTS), GOOD: (links.UNKNOWN, "o site respondeu 403")}
        first, = self.run_it("2027-01-06")[0]
        self.assertEqual((first["mark"], first["title"]), ("page-links by-hand 2027-01-06", "Abrir à mão os links que não deixam um robô entrar"))
        self.assertIn(GONE, first["body"])
        self.assertNotIn(GOOD, first["body"])
        self.assertEqual(self.run_it("2027-02-03")[0][0]["mark"], first["mark"], "a mesma marca: a fechada não volta")
        self.assertEqual(self.run_it("2027-07-07")[0][0]["mark"], "page-links by-hand 2027-07-07")

    def test_a_failure_tries_again_and_says(self):
        self.dead = fetch.FetchError("9 de 10 endereços pareceram mortos de uma vez")
        self.assertEqual(self.run_it("2027-01-06")[1], [f"{robot.NAME}: 9 de 10 endereços pareceram mortos de uma vez"])
        self.dead = {}
        self.run_it("2027-01-07")
        self.assertEqual(len(self.asked), 2, "não contou como conferido")
        os.remove(self.list)
        self.assertIn("page-links.json", self.run_it("2027-02-03")[1][0])

    def test_the_short_address_of_the_company_may_send_to_the_product(self):
        pages = {"https://go.microsoft.com/robots.txt": (404, "", b""), "https://go.microsoft.com/fwlink/?linkid=1": (302, "https://portal.azure.exemplo/", b""),
                 "https://go.microsoft.com/outra": (302, "https://portal.azure.exemplo/", b"")}
        visitor = robot.Visitor(get=lambda url, limit=0, cookies=None: pages[url], sleep=lambda s: None, clock=lambda: 0)
        self.assertEqual([visitor.check(url)[0] for url in ("https://go.microsoft.com/fwlink/?linkid=1", "https://go.microsoft.com/outra")], [links.OPENED, links.DEAD])

    def test_the_robot_runs_it(self):
        self.assertIs(update.WEEKLY[robot.NAME], update.run_page_links)


if __name__ == "__main__":
    unittest.main()
