"""O robô que abre os endereços das tabelas (tools/tables/robot/links.py): o que é um endereço morto, o que não dá para saber, o robots.txt, a pausa, a issue única com a lista e a
conferência dos bancos nos dados do Banco Central. Sem rede: os sites são inventados."""
import contextlib
import io
import json
import os
import socket
import ssl
import sys
import tempfile
import unittest
import urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
TABLES = os.path.join(ROOT, "shared", "tables")
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import fetch  # noqa: E402
import links  # noqa: E402
import update  # noqa: E402

STORE = "https://www.loja.com.br"
NO_DOMAIN = urllib.error.URLError(socket.gaierror(socket.EAI_NONAME, "x"))


class Site:
    """{endereço: (código, para onde manda) ou o erro}; o robots.txt que não está aqui responde 404."""

    def __init__(self, pages, robots=b""):
        self.pages, self.robots, self.asked, self.slept, self.now = pages, robots, [], [], 0.0

    def get(self, url, limit=0, cookies=None):
        self.asked.append(url)
        self.now += 1
        if url.endswith("/robots.txt") and url not in self.pages:
            return (200, "", self.robots) if self.robots else (404, "", b"")
        answer = self.pages[url]
        if isinstance(answer, list):
            answer = answer.pop(0)
        if isinstance(answer, Exception):
            raise answer
        code, place = answer
        return code, place, b""

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds

    def visitor(self):
        return links.Visitor(self.get, self.sleep, lambda: self.now)


class LookTest(unittest.TestCase):
    def look(self, answer, url=f"{STORE}/planos", **more):
        return Site({url: answer, **more.pop("others", {})}, **more).visitor().check(url)

    def test_open_dead_or_unknown(self):
        for answer, state, why in (((200, ""), links.OPENED, ""), ((404, ""), links.DEAD, "não existe (404)"), ((410, ""), links.DEAD, "não existe (410)"), ((403, ""), links.UNKNOWN, "respondeu 403"), ((429, ""), links.UNKNOWN, "respondeu 429"),
                                   ((500, ""), links.UNKNOWN, "respondeu 500"), (NO_DOMAIN, links.DEAD, "o domínio não existe"), (urllib.error.URLError(socket.gaierror(socket.EAI_AGAIN, "x")), links.UNKNOWN, "sem resposta"),
                                   (urllib.error.URLError(ssl.SSLCertVerificationError("x")), links.UNKNOWN, "SSLCertVerificationError"), (TimeoutError(), links.UNKNOWN, "sem resposta"), ((302, "https://outraloja.com.br/"), links.DEAD, "outro site: outraloja.com.br"),
                                   ((302, "app://abrir"), links.DEAD, "manda para outro site"), ((302, "/planos"), links.UNKNOWN, "sem parar")):
            with self.subTest(answer=str(answer)):
                got = self.look(answer)
                self.assertEqual(got[0], state)
                self.assertIn(why, got[1])

    def test_the_same_owner_is_not_another_site(self):
        self.assertEqual(self.look((301, "https://assine.loja.com.br/"), others={"https://assine.loja.com.br/": (200, "")})[0], links.OPENED)
        self.assertEqual(self.look((302, "https://notas.rs.gov.br/"), url="https://nota.sefaz.es.gov.br/", others={"https://notas.rs.gov.br/": (200, "")})[0], links.OPENED, "o governo é um só")
        self.assertEqual(self.look((302, "https://sefaz.es.gov.br.exemplo.com/"), url="https://nota.sefaz.es.gov.br/")[0], links.DEAD)

    def test_the_second_look(self):
        self.assertEqual(self.look([(404, ""), (200, "")])[0], links.OPENED, "foi um tropeço")
        self.assertEqual(self.look([(404, ""), (503, "")])[0], links.UNKNOWN)

    def test_what_the_site_does_not_allow(self):
        rules = b"User-agent: *\nDisallow: /planos"
        site = Site({f"{STORE}/planos": (404, ""), f"{STORE}/": (200, "")}, robots=rules)
        self.assertEqual(site.visitor().check(f"{STORE}/planos"), (links.UNKNOWN, "o site não deixa robô abrir"))
        self.assertNotIn(f"{STORE}/planos", site.asked, "nem pede")
        self.assertEqual(site.visitor().check(f"{STORE}/")[0], links.OPENED)
        for answer in ((503, ""), (429, "")):
            self.assertEqual(self.look((200, ""), others={f"{STORE}/robots.txt": answer})[0], links.UNKNOWN, "sem saber o que ele deixa, não abre")

    def test_a_pause_between_two_requests_to_the_same_site(self):
        site = Site({f"{STORE}/planos": (200, ""), f"{STORE}/a": (200, "")})
        visitor = site.visitor()
        visitor.check(f"{STORE}/planos")
        visitor.check(f"{STORE}/a")
        self.assertEqual((site.asked, site.slept), ([f"{STORE}/robots.txt", f"{STORE}/planos", f"{STORE}/a"], [links.PAUSE] * 2), "o robots.txt uma vez só")


class VisitTest(unittest.TestCase):
    class Fake:
        state = links.OPENED

        def check(self, url):
            return (self.state if "ruim" in url else links.OPENED), ""

    def test_all_dead_at_once_is_a_problem_here(self):
        class Dead(self.Fake):
            state = links.DEAD
        few = [f"https://ruim{i}.com.br/" for i in range(5)]
        self.assertEqual({r[0] for r in links.visit(few, Dead).values()}, {links.DEAD})
        with self.assertRaisesRegex(fetch.FetchError, "6 de 6"):
            links.visit([*few, "https://ruim9.com.br/"], Dead)

    def test_out_of_time(self):
        clock = iter([0.0, 0.0, links.TOTAL_TIME + 1.0])
        self.assertEqual([r[0] for r in links.visit(["https://a.com.br/1", "https://a.com.br/2"], self.Fake, lambda: next(clock)).values()], [links.OPENED, links.UNKNOWN])

    def test_every_address_of_the_modules(self):
        found = links.addresses({name: update.load(TABLES, name)["data"] for name in links.TABLES})
        self.assertEqual({table for table, _ in found.values()}, set(links.TABLES))
        self.assertIn("https://www.amazon.com.br/s?k=arroz", found)
        self.assertGreater(len(found), 70)
        self.assertFalse([url for url in found if "{" in url])


class RunTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        for name in links.TABLES:
            with open(os.path.join(TABLES, f"{name}.json"), encoding="utf-8") as f:
                update.write(os.path.join(self.folder, f"{name}.json"), f.read())
        self.urls = list(links.addresses({name: update.load(self.folder, name)["data"] for name in links.TABLES}))

    def run_links(self, today, states, save=True):
        """states: {a posição do endereço: o estado}; os outros abrem."""
        def visit(urls):
            if isinstance(states, Exception):
                raise states
            return {url: (states.get(i, links.OPENED), "a página não existe (404)" if states.get(i) == links.DEAD else "") for i, url in enumerate(urls)}
        with contextlib.redirect_stdout(io.StringIO()):
            return update.run_links(self.folder, today, save, visit)

    def test_one_issue_with_the_list_that_closes_itself(self):
        self.assertEqual(self.run_links("2027-01-06", {}), ([], [], ""))
        self.assertFalse(os.path.exists(os.path.join(self.folder, "links.json")))
        (first,), *_ = self.run_links("2027-01-06", {3: links.DEAD, 50: links.UNKNOWN})
        self.assertEqual(first["title"], "1 endereço dos módulos não existe mais")
        self.assertIn(self.urls[3], first["body"])
        self.assertNotIn(self.urls[50], first["body"], "o que recusa robô não está parado")
        (same,), *_ = self.run_links("2027-01-13", {3: links.UNKNOWN})
        self.assertEqual(same["mark"], first["mark"], "não deu para saber: continua como estava")
        self.assertIn("desde 06/01/2027", same["body"])
        both, *_ = self.run_links("2027-01-20", {3: links.DEAD, 60: links.DEAD})
        self.assertEqual((both[0]["title"], both[1]["mark"]), ("2 endereços dos módulos não existem mais", first["mark"]))
        self.assertIn("a de hoje está em outra issue", both[1]["close"])
        (done,), *_ = self.run_links("2027-01-27", {})
        self.assertEqual((done["mark"], done["close"]), (both[0]["mark"], "Todos os endereços voltaram a abrir em 27/01/2027."))
        self.assertEqual(self.run_links("2027-02-03", {}), ([], [], ""))
        self.assertNotIn("links", update.neglected(self.folder, update.sources(TABLES)))

    def test_the_round_that_did_not_work(self):
        self.assertEqual(self.run_links("2027-01-06", fetch.FetchError("40 de 80 endereços pareceram mortos de uma vez")), ([], ["Endereços dos módulos: 40 de 80 endereços pareceram mortos de uma vez"], ""))

    def test_the_banks_in_the_central_bank(self):
        rows = update.load(self.folder, "banks")["data"]["bancos"]
        with contextlib.redirect_stdout(io.StringIO()):
            def run(*missing, fails=False):
                def banks():
                    if fails:
                        raise fetch.FetchError("sem resposta")
                    return [{"cnpj": r["ispb"]} for r in rows if r["nome"] not in missing]
                return update.run_banks(self.folder, "2027-01-06", True, banks, lambda: {})
            self.assertEqual(run(fails=True), ([], ["Bancos em funcionamento: sem resposta"], ""))
            issues, _, message = run("Inter", "PagBank")
            self.assertEqual([x["title"] for x in issues], ["Inter saiu da lista do Banco Central"], "o PagBank nunca esteve lá")
            self.assertIn("Cora", message)
            self.assertEqual({r["nome"] for r in update.load(self.folder, "banks")["data"]["bancos"] if not r.get("no_bc")}, {"PagBank"})
            self.assertEqual(run("PagBank"), ([], [], ""))

    def test_the_files_as_the_robot_writes_them(self):
        for name in ("banks", "stores", "subscriptions"):
            with open(os.path.join(TABLES, f"{name}.json"), encoding="utf-8") as f:
                text = f.read()
            self.assertEqual(links.dump(json.loads(text)), text)


class SameOwner(unittest.TestCase):
    def test_the_same_name_in_another_country_is_the_same_site(self):
        self.assertTrue(links.same_owner("pt.loja.com", "www.loja.us"))
        self.assertFalse(links.same_owner("www.loja.com.br", "www.outra.com.br"))
        self.assertTrue(links.same_owner("nota.fazenda.gov.br", "www.sefaz.gov.br"))


if __name__ == "__main__":
    unittest.main()
