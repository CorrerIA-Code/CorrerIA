"""Os streamings do Brasil: a lista do TMDB uma vez por semana, o que entra e o que fica de fora, e a tabela para quem não tem a chave. O TMDB é de mentira."""
import os
import unittest
import unittest.mock as mock
from datetime import datetime, timedelta

from tests import support
from tests.test_tmdb import client

from data import tables
from integrations import streaming_services as ST
from integrations import tmdb as T
from services import streaming_list as L
from services import title_rules as R

NOW = datetime(2026, 11, 24, 10)
BRAZIL = ["Netflix", "Amazon Prime Video", "Disney Plus", "Max", "Globoplay", "Loja Pipoca", "Cine Lumen", "Cine Lumen Amazon Channel", "Apple TV"]


class FakeTmdb:
    """Loja Pipoca só aluga; Cine Lumen é por assinatura."""

    def __init__(self, names=BRAZIL, error=None):
        self.names, self.error, self.checked = names, error, []

    def provedores(self):
        if self.error:
            raise T.TmdbError(self.error)
        return [{"id": i, "nome": n} for i, n in enumerate(self.names, 1)]

    def por_assinatura(self, provider_name):
        self.checked.append(self.names[provider_name - 1])
        return not self.names[provider_name - 1].startswith("Loja")


class Base(unittest.TestCase):
    def setUp(self):
        support.clear()
        self.addCleanup(ST.use_source, [])
        self.addCleanup(lambda: os.path.exists(L.FILE) and os.remove(L.FILE))
        self.key = "chave"
        patch = mock.patch.object(L.catalogs, "tmdb_key", lambda: self.key)
        patch.start()
        self.addCleanup(patch.stop)

    def refresh(self, client_value, now=NOW):
        with mock.patch.object(L.catalogs, "client", lambda: client_value):
            return L.refresh(now)


class TestList(Base):
    def test_a_new_service_enters_and_the_one_that_ended_leaves(self):
        tmdb = FakeTmdb()
        self.assertTrue(self.refresh(tmdb))
        self.assertEqual(ST.known(), ["Netflix", "Prime Video", "Disney+", "HBO Max", "Globoplay", "Apple TV+", "Cine Lumen"], "os conhecidos na ordem de sempre, sem a loja, o canal e os que o TMDB não tem")
        self.assertEqual(tmdb.checked, ["Loja Pipoca", "Cine Lumen"], "só os que o OdisseIA não conhece")
        self.assertEqual(ST.of_home({"servicos": {"Looke": True, "Cine Lumen": True}}), ["Cine Lumen", "Looke"], "o que a pessoa marcou continua")
        self.assertIn("Looke", ST.all_items({"servicos": {"Looke": True}}, []))
        ST.use_source([])
        ST.use_source(L.read()["nomes"])
        self.assertIn("Cine Lumen", ST.known(), "vale depois de reiniciar")

    def test_once_a_week_and_again_in_six_hours_after_an_error(self):
        self.refresh(FakeTmdb())
        again = FakeTmdb([*BRAZIL, "Serviço Novo"])
        self.assertFalse(self.refresh(again, NOW + timedelta(days=6)))
        self.assertEqual(again.checked, [])
        self.assertFalse(self.refresh(FakeTmdb(error="fora"), NOW + timedelta(days=7)))
        self.assertIn("Cine Lumen", ST.known(), "vale a lista de antes")
        self.assertFalse(self.refresh(again, NOW + timedelta(days=7, hours=5)))
        self.assertTrue(self.refresh(again, NOW + timedelta(days=7, hours=6)))
        self.assertEqual((ST.known()[-1], again.checked), ("Serviço Novo", ["Serviço Novo"]), "os outros já foram conferidos")

    def test_without_the_key_or_with_half_a_list_the_table_is_used(self):
        self.key = ""
        self.assertFalse(self.refresh(FakeTmdb()))
        self.assertEqual(ST.known(), ST.table_names())
        self.key = "chave"
        self.refresh(FakeTmdb(["Netflix", "Cine Lumen"]))
        self.assertEqual(ST.known(), ST.table_names())
        self.refresh(FakeTmdb(), NOW + timedelta(days=7))
        self.assertIn("Cine Lumen", ST.known())
        self.key = ""
        self.refresh(FakeTmdb(), NOW + timedelta(days=8))
        self.assertEqual(ST.known(), ST.table_names(), "tirou a chave: a tabela")
        with open(L.FILE, "w", encoding="utf-8") as f:
            f.write('{"nomes": "x", "conferidos": {"1": 3}, "em": 5}')
        self.assertEqual(L.read(), {"em": "5", "tentou": "", "nomes": [], "conferidos": {}})

    def test_no_more_than_a_few_checks_at_a_time(self):
        tmdb = FakeTmdb([*BRAZIL[:5], *[f"Serviço {n:02d}" for n in range(40)]])
        self.refresh(tmdb)
        self.assertEqual((len(tmdb.checked), len(ST.known())), (L.MAX_CHECKS, 5 + L.MAX_CHECKS))
        self.assertFalse(self.refresh(tmdb, NOW + timedelta(hours=5)))
        self.refresh(tmdb, NOW + timedelta(hours=6))
        self.assertEqual((len(tmdb.checked), len(set(tmdb.checked))), (2 * L.MAX_CHECKS, 2 * L.MAX_CHECKS), "o resto não espera a semana")
        for hours in (12, 18, 24):
            self.refresh(tmdb, NOW + timedelta(hours=hours))
        self.assertEqual((len(tmdb.checked), len(ST.known()), bool(L.read()["em"])), (40, 45, True), "todos os que o TMDB tem")


class TestTable(Base):
    def test_the_other_names(self):
        for name, service in (("Amazon Prime Video with Ads", "Prime Video"), ("Max", "HBO Max"), ("HBO Max Amazon Channel", "HBO Max"), ("Disney Plus", "Disney+"), ("Paramount Plus Premium", "Paramount+"), ("Apple TV", "Apple TV+"),
                              ("Claro video", "Claro tv+"), ("Looker Studio", ""), ("Amazon Video", ""), ("Cine Lumen", "")):
            with self.subTest(name):
                self.assertEqual(ST.recognize(name), service)

    def test_a_new_table_is_used_at_once(self):
        good = tables.TABLES.data(ST.TABLE)
        self.addCleanup(ST.use_table, good)
        new = {**good, "servicos": [*good["servicos"], {"nome": "Cine Lumen", "palavras": ["cine lumen"], "saida": "lumen"}]}
        with mock.patch.object(tables.TABLES, "data", lambda name: new):
            tables.TABLES.changed(ST.TABLE)
        self.assertEqual((ST.known()[-1], ST.leaving_ids()["Cine Lumen"], ST.from_subscriptions(["Cine Lumen mensal"])), ("Cine Lumen", "lumen", ["Cine Lumen"]))

    def test_a_service_that_changes_its_name(self):
        """O outro nome vem da tabela: nenhum fica preso no código."""
        good = tables.TABLES.data(ST.TABLE)
        self.addCleanup(ST.use_table, good)
        ST.use_table({**good, "servicos": [{**r, "nome": "Max"} if r["nome"] == "HBO Max" else r for r in good["servicos"]], "iguais": {"hbo max": "Max", "max": "Max"}})
        self.assertEqual((R.platform_name("HBO Max"), R.platform_name("Max"), R.platform_name("PS5")), ("Max", "Max", "PlayStation 5"))
        ST.use_table({k: v for k, v in good.items() if k != "lojas"})
        self.assertEqual(R.platform_name("Star Plus"), "Disney+", "uma tabela de antes, sem as lojas, vale")

    def test_a_bad_table_does_not_enter(self):
        good = tables.TABLES.data(ST.TABLE)
        rows = good["servicos"]
        ST.check_table(good)
        for bad in ([], {}, {**good, "servicos": rows[:3]}, {**good, "servicos": [*rows, rows[0]]}, {**good, "servicos": [*rows, {"nome": "X1", "palavras": []}]}, {**good, "servicos": [*rows, {"nome": "X1", "palavras": ["(a+)+"]}]},
                    {**good, "servicos": [*rows, {"nome": "<b>", "palavras": ["abc"]}]}, {**good, "servicos": [*rows, {"nome": "X1", "palavras": ["abc"], "saida": "a/b"}]}, {**good, "iguais": {"max": "Outro"}}, {**good, "iguais": []},
                    {**good, "lojas": ["loja que não é de iguais"]}, {**good, "lojas": "max"}):
            with self.assertRaises(ValueError):
                ST.check_table(bad)


class TestTmdbClient(unittest.TestCase):
    def client(self, answers):
        c = client()
        self.asked = []
        c._ask_for = lambda path, params=None: self.asked.append((path, params)) or answers.get(path, {})
        return c

    def test_the_services_of_brazil_in_the_order_of_the_source(self):
        row = lambda i, name, order: {"provider_id": i, "provider_name": name, "display_priorities": {"BR": order, "US": 1}, "display_priority": 0}  # noqa: E731
        c = self.client({"/watch/providers/movie": {"results": [row(1, "Cine Lumen", 9), row(2, "Netflix", 3), {"provider_id": "x", "provider_name": "Torto"}, {"provider_name": ""}, None]},
                         "/watch/providers/tv": {"results": [row(1, "Cine Lumen", 1), {"provider_id": 7, "provider_name": "Sem ordem"}]}})
        self.assertEqual(c.provedores(), [{"id": 1, "nome": "Cine Lumen"}, {"id": 2, "nome": "Netflix"}, {"id": 7, "nome": "Sem ordem"}])
        self.assertEqual([p["watch_region"] for _, p in self.asked], ["BR", "BR"])

    def test_by_subscription(self):
        self.assertTrue(self.client({"/discover/movie": {"total_results": 0}, "/discover/tv": {"total_results": 4}}).por_assinatura(1))
        self.assertEqual({(p["with_watch_providers"], p["with_watch_monetization_types"], p["watch_region"]) for _, p in self.asked}, {(1, "flatrate", "BR")})
        self.assertFalse(self.client({}).por_assinatura(1))


if __name__ == "__main__":
    unittest.main()
