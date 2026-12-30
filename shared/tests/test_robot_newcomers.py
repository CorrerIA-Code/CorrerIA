"""O robô diz o que apareceu no mundo e não está nas tabelas, com listas de mentira."""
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
import newcomers as N  # noqa: E402
import update  # noqa: E402

DAY = "2030-03-13"
DATA = {"streamings": {"servicos": [{"nome": "Solaris+", "palavras": ["solaris*"]}, {"nome": "Max", "palavras": ["hbo"], "exatas": ["max"]}]}, "subscriptions": {"promocoes": [], "precos": []},
        "stores": {"lojas": [{"id": "sol", "nome": "Sol", "apelidos": ["loja do sol"]}], "redes": [{"nome": "Rede Lua"}], "clubes": [], "atacados": ["compra certa"], "postos": ["br"]},
        "starting-models": {}, "ai-prices": {"modelos": {"claude-exemplo-1": [{"entrada": 4.0, "saida": 20.0}]}}}


def service(name):
    return f'<li><a class="x" href="/br/provedor/nome-dele"><img src="a.webp" alt="{name}"></a></li>'


class NewcomersTest(unittest.TestCase):
    def setUp(self):
        self.services = [service("Solaris Plus"), service("Max"), service("Estrela Filmes"), service("Estrela Filmes Amazon Channel"), service("Cinemas do Sol"), '<a href="/br/provedor/a-la">Estrela Filmes</a>',
                         *(service(f"Solaris {n}") for n in range(60))]
        self.coupons = "".join(f"<loc>https://www.pelando.com.br/d/cupom-{slug}</loc>" for slug in (*["nova-loja-rdollar-100-off-1a"] * 3, *["sol-de-50-off-2b"] * 9, *["rara-10porcento-3c"] * 2, *["40-off-em-tudo-4d"] * 200))
        self.brands = {"shop/wholesale": ["Compra Certa Atacadista", "Atacado Novo"], "shop/supermarket": [f"Mercado {n}" for n in range(20)]}
        self.broken = ""

    def download(self, url):
        if self.broken and self.broken in url:
            raise fetch.FetchError("não respondeu")
        if url == N.JUSTWATCH:
            return "\n".join(self.services).encode()
        if url == N.COUPONS:
            return self.coupons.encode()
        names = self.brands.get(url.removeprefix(N.BRANDS).removesuffix(".json"), [])
        return json.dumps({"items": [{"displayName": n, "locationSet": {"include": ["br"]}} for n in names] + [{"displayName": "Rede de Fora", "locationSet": {"include": ["pt"]}}]}).encode()

    def review(self, state, day=DAY):
        return N.review(DATA, state, day, self.download)

    def test_the_first_time_only_writes_down(self):
        state, issues, failed = self.review({})
        self.assertEqual((issues, failed), ([], []))
        self.assertEqual((state["streamings"], state["lojas"], state["modelos"]), (["Estrela Filmes"], ["nova loja"], ["claude-exemplo-1"]))
        self.assertIn("Atacado Novo", state["redes"])
        self.assertFalse({"Compra Certa Atacadista", "Rede de Fora"} & set(state["redes"]))

    def test_each_new_thing_is_told_once_with_the_line_ready(self):
        state, issues, _ = self.review({"streamings": [], "lojas": [], "redes": [f"Mercado {n}" for n in range(20)], "modelos": []})
        self.assertEqual([x["title"] for x in issues], ["Streaming novo no Brasil: Estrela Filmes", "Loja nova nos cupons: nova loja", "Rede de rua nova no Brasil: Atacado Novo", "Modelo de IA novo: claude-exemplo-1"])
        self.assertTrue(all(x["mark"].startswith(x["follows"]) for x in issues))
        self.assertIn('{"nome": "Estrela Filmes", "palavras": ["estrela filmes"]}', issues[0]["body"])
        self.assertEqual(self.review(state)[1:], ([], []))

    def test_what_left_the_list_waits_two_weeks(self):
        page = self.services
        state = self.review({})[0]
        self.assertEqual(state["presenca"], {"Solaris+": "", "Max": ""})
        self.services = [x for x in page if x != service("Max")]
        state, issues, _ = self.review(state)
        self.assertEqual((state["presenca"], issues), ({"Solaris+": "", "Max": DAY}, []))
        state, issues, _ = self.review(state, "2030-03-27")
        self.assertEqual([x["title"] for x in issues], ["Streaming que saiu da página do Brasil: Max"])
        self.assertEqual(self.review({})[0]["presenca"], {"Solaris+": ""}, "o que nunca esteve na página não some dela")
        self.services = page
        self.assertEqual(self.review(state, "2030-04-03")[0]["presenca"]["Max"], "")

    def test_a_list_that_fails_does_not_forget_nor_stop_the_others(self):
        self.broken = "justwatch"
        state, issues, failed = self.review({"streamings": ["Estrela Filmes"]})
        self.assertEqual((state["streamings"], issues, len(failed)), (["Estrela Filmes"], [], 1))
        self.assertIn("nova loja", state["lojas"])
        self.services, self.broken = self.services[:5], ""
        self.assertIn("não entendi a lista (streamings)", self.review({})[1][0]["title"])

    def test_the_round_saves_what_was_seen(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            for name in N.TABLES:
                update.write(os.path.join(folder, f"{name}.json"), json.dumps({"data": DATA[name]}))
            update.run_newcomers(folder, DAY, False, self.review_with)
            self.assertFalse(os.path.exists(os.path.join(folder, "seen.json")))
            self.assertEqual(update.run_newcomers(folder, DAY, True, self.review_with), ([], [], ""))
            self.assertEqual(update.load(folder, "seen")["lojas"], ["nova loja"])
        self.assertIs(update.WEEKLY[N.NAME], update.run_newcomers)

    def review_with(self, data, state, today):
        return N.review(data, state, today, self.download)


if __name__ == "__main__":
    unittest.main()
