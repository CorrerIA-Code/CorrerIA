"""Os preços oficiais das IAs (ai/official_prices.py): a tabela que o robô lê das páginas do Claude, do Gemini e do ChatGPT, o preço com dia marcado, o que ela
recusa, e o cartão Tabelas de Configurações › Dados. Sem rede: o lugar de onde a tabela desce é de mentira."""
import copy
import json
import os
import unittest
import unittest.mock as mock
from datetime import date, timedelta

from tests.base import RAIZ, ServidorFalso, importar_servidor, remover, with_official_prices
from tests.test_central import CLAUDE
from tests.test_rounds import Base

S = importar_servidor()
from ai import official_prices as OP  # noqa: E402
from ai import provider_apis as P  # noqa: E402
from data import tables  # noqa: E402
from shared import internet  # noqa: E402

with open(os.path.join(RAIZ, "app", "tables", "ai-prices.json"), encoding="utf-8") as f:
    BUNDLED = json.load(f)
TODAY = date.today()


def table():
    return copy.deepcopy(BUNDLED["data"])


class TestTable(unittest.TestCase):
    def test_what_comes_with_the_module(self):
        OP.check_table(table())
        for company, models in (("claude", P.CLAUDE_MODELOS), ("gemini", P.GEMINI_MODELOS), ("chatgpt", P.CHATGPT_MODELOS)):
            for model, _ in models:
                self.assertTrue(OP.model_price(model, TODAY), model)
            self.assertGreater(OP.extra_price(company, "busca", TODAY), 0)
        for model in (P.embedding_model(), P.speech_model("gemini")):
            self.assertTrue(OP.model_price(model, TODAY), model)
        self.assertGreater(OP.extra_price("chatgpt", "fala", TODAY), 0)

    def test_a_broken_one_is_refused(self):
        def row(**new):
            return lambda d: d["modelos"]["claude-opus-5-6"][0].update(new)

        def company(**new):
            return lambda d: d["empresas"]["chatgpt"].update(new)
        big = {"acima": 1000, "entrada": 1, "saida": 1}
        for change in (lambda d: d.pop("modelos"), lambda d: d.pop("empresas"), lambda d: d["empresas"].pop("gemini"), lambda d: d["empresas"].update(claude=3), lambda d: d["modelos"].clear(),
                       lambda d: d["modelos"].update({"mistral-large": d["modelos"]["claude-opus-5-6"]}), lambda d: d["modelos"].update({"claude-<img>": d["modelos"]["claude-opus-5-6"]}),
                       lambda d: d["modelos"].update({"claude-x": []}), lambda d: d["modelos"]["claude-opus-5-6"].append(3), lambda d: d["modelos"]["claude-opus-5-6"].append(dict(d["modelos"]["claude-opus-5-6"][0])),
                       row(desde="hoje"), row(desde="2027-02-31"), row(entrada=0), row(entrada="4"), row(entrada=True), row(entrada=float("nan")), row(entrada=2001), row(saida=None), row(saida=-1), row(cache_lido="x"),
                       row(grande=3), row(grande=dict(big, acima=10)), row(grande=dict(big, acima=True)), row(grande=dict(big, saida=None)),
                       company(lido="2999-01-01"), company(lido=None), company(fonte="http://developers.openai.com/x"), company(fonte="https://exemplo.org/"), company(fonte="javascript:alert(1)"), company(fonte=None),
                       company(busca=[]), company(fala=[{"desde": "2026-01-01", "preco": 0}]), company(fala=None)):
            data = table()
            change(data)
            with self.subTest(str(data)[:60]), self.assertRaises(ValueError):
                OP.check_table(data)
        with self.assertRaises(ValueError):
            OP.check_table([])


class TestPrice(unittest.TestCase):
    def test_the_price_changes_on_the_day(self):
        self.assertEqual([P.preco("gemini-3.8-flash", d)[:2] for d in (date(2026, 1, 1), date(2026, 12, 31), date(2027, 1, 1), date(2027, 6, 1))], [(0.75, 3.75)] * 2 + [(1.5, 7.5)] * 2)
        data = table()
        data["empresas"]["chatgpt"]["fala"].append({"desde": "2027-02-01", "preco": 0.01})
        with mock.patch.object(OP, "_table", data):
            self.assertEqual([OP.extra_price("chatgpt", "fala", d) for d in (date(2027, 1, 31), date(2027, 2, 1))], [0.0045, 0.01])

    def test_the_cache_and_the_big_request(self):
        self.assertEqual(P.preco("gemini-helium", TODAY)[2:], (0.0, 0.0), "no Gemini, o cache vem dentro da entrada")
        with with_official_prices({"gpt-9-sol": (3, 9)}):
            self.assertEqual(P.preco("gpt-9-sol"), (3.0, 9.0, 3.0, 3.0), "sem o preço do cache, o da entrada")
        self.assertAlmostEqual(P.custo("gpt-6.2-astra", {"entrada": 272_001}), 272_001 * 16 / 1e6, places=5)
        self.assertAlmostEqual(P.custo("gpt-6.2-astra", {"entrada": 272_000}), 272_000 * 8 / 1e6)

    def test_the_day_of_the_prices(self):
        with with_official_prices(read="2026-12-20"):
            OP.current()["empresas"]["gemini"]["lido"] = "2026-12-18"
            self.assertEqual(P.prices_day(date(2026, 12, 21)), "2026-12-18", "o da página lida há mais tempo")
            self.addCleanup(P.LATEST_DAY.update, day="")
            P.LATEST_DAY["day"] = "2027-01-10"
            self.assertEqual((P.prices_day(date(2026, 12, 25)), P.prices_day(date(2027, 1, 10))), ("2026-12-18", "2027-01-10"), "velhas, valem os do models.dev")


class TestRefresh(Base):
    def setUp(self):
        super().setUp()
        self.new = {**table(), "empresas": {k: {**v, "lido": TODAY.isoformat()} for k, v in table()["empresas"].items()}}
        self.site = ServidorFalso({"/ai-prices.json": lambda h, c: (200, {**BUNDLED, "updated": self.updated, "data": self.new})})
        self.addCleanup(self.site.fechar)
        self.updated = (TODAY + timedelta(days=1)).isoformat()
        for target, name, value in ((tables.TABLES, "base", self.site.url), (internet, "REDE_LOCAL_TESTE", True)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        weekly = mock.patch.object(tables.OTHERS, "refresh", lambda force=False: {"changed": [], "failed": []})  # as semanais, no test_weekly_tables
        weekly.start()
        self.addCleanup(weekly.stop)
        self.addCleanup(self.restore)
        self.restore()

    @staticmethod
    def restore():
        remover(os.path.join(tables.TABLES.saved, "ai-prices.json"))
        tables.TABLES._tables.clear()
        tables.TABLES._tried.clear()
        OP.use_table(tables.TABLES.data(tables.AI_PRICES))

    def test_update_now(self):
        self.assertEqual([t["nome"] for t in self.j("/api/dados")[1]["tables"]], ["Preços do Claude", "Preços do Gemini", "Preços do ChatGPT", "Cidades dos aeroportos", "Limites do ar e da terra", "Sites oficiais, para o É golpe?", "Preço do WhatsApp",
                                                   "Entrada na Amazon, para a Alexa", "Consulta da nota em cada estado", "Formas de pagamento da nota", "Para onde vai o áudio do Falar", "Limites do OpenRouter", "Frases dos e-mails de encomenda", "Limites do Google", "Fim dos modelos de IA"])
        st, r = self.j("/api/tables/refresh", {})
        self.assertEqual((st, r["changed"], r["failed"], {t["conferida"] for t in r["tables"][:3]}), (200, [], 0, {TODAY.isoformat()}), "só o dia da leitura andou")
        self.updated = (TODAY + timedelta(days=2)).isoformat()
        self.new["modelos"]["claude-opus-5-6"] = [{"desde": TODAY.isoformat(), "entrada": 3, "saida": 15, "cache_lido": 0.15, "cache_gravado": 3.75}]
        r = self.j("/api/tables/refresh", {})[1]
        self.assertEqual((r["changed"], P.preco("claude-opus-5-6")), (["Preços das IAs"], (3.0, 15.0, 0.15, 3.75)), "vale na hora")
        self.site.rotas.clear()
        r = self.j("/api/tables/refresh", {})[1]
        self.assertEqual((r["changed"], r["failed"], P.preco("claude-opus-5-6")[0]), ([], 1, 3.0))

    def test_once_a_day_and_only_with_a_key(self):
        with mock.patch.object(S.PRICES, "refresh") as models_dev:
            S.conferir_modelos()
            self.assertEqual(self.site.pedidos, [], "sem uma chave que gasta, nada sai")
            S.salvar_config({"claude_chave": CLAUDE})
            S.conferir_modelos()
            S.conferir_modelos()
            self.assertEqual((len(self.site.pedidos), models_dev.called), (1, False), "com a tabela em dia, o models.dev nem é lido")
            tables.TABLES._tried[tables.AI_PRICES] = (tables.TABLES.clock() - tables.TABLES.every - 1, True)
            for company in self.new["empresas"].values():
                company["lido"] = "2026-01-01"
            self.updated = (TODAY + timedelta(days=2)).isoformat()
            S.conferir_modelos()
            self.assertEqual((len(self.site.pedidos), models_dev.called), (2, True), "o robô parou: entra o models.dev")


if __name__ == "__main__":
    unittest.main()
