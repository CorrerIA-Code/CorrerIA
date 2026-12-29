"""O limite do Google por tipo de pedido (integrations/google_quota.py): o SKU de cada chamada pelos campos que ela pede, onde o EconomIA para, o limite que a pessoa
põe e a busca de lojas sem o Google quando ele acaba. Google de mentira."""
import unittest
import unittest.mock as mock

from support import Cenario
from test_api_routes import Rotas


class Quota(Cenario):
    def setUp(self):
        super().setUp()
        self.Q = self.S.google_quota
        self.S.grava_segredos({"google": {"key": "g-k"}})
        self.lojas.rotas["/google/nearby"] = self.lojas.rotas["/google/texto"] = lambda p: {"places": []}

    def used(self):
        return {x["id"]: x["usadas"] for x in self.Q.for_screen()}

    def fill(self, kind):
        self.S.gravar_json(self.S.COTAS_API, {self.Q.KINDS[kind][1]: {"mes": self.S._mes_br(), "usadas": self.Q.state(kind)["limite"]}})

    def test_each_request_counts_where_google_charges_it(self):
        S = self.S
        S.google_lojas(-23.5, -46.6, 1000, ["farmacias"], "g-k")
        S.google_varredura(-23.5, -46.6, 1000, ["farmacias"], "g-k")
        S.google_site("Farmácia Sol", -23.5, -46.6, "g-k")
        self.assertEqual(self.used(), {"lojas": 4, "lugares": 0, "rotas": 0, "distancias": 0}, "com o site da loja: 1.000 grátis por mês")
        S.google_post(S.GOOGLE_TEXTO, {}, "g-k", "places.id,places.location")
        self.assertEqual(self.used()["lugares"], 1, "sem o site: 5.000")
        self.assertEqual(S.cota_ler("google")["usadas"], 5)
        self.assertEqual({x["id"]: (x["limite"], x["gratis"]) for x in self.Q.for_screen()}, {"lojas": (900, 1000), "lugares": (4500, 5000), "rotas": (4500, 5000), "distancias": (9000, 10000)})

    def test_the_distances_count_one_per_store(self):
        S = self.S
        with mock.patch.object(S, "ROTAS_MATRIZ", self.lojas.base + "/rotas/matriz"):
            self.lojas.rotas["/rotas/matriz"] = lambda p: []
            S._routes_post(S.ROTAS_MATRIZ, {"origins": [1], "destinations": [1, 2, 3]}, "g-k", "x")
            self.assertEqual(self.used()["distancias"], 3)
            self.S.gravar_json(S.COTAS_API, {"google_distancias": {"mes": S._mes_br(), "usadas": 8999}})
            with self.assertRaisesRegex(self.Q.LimitReached, "linha reta até o dia 1º"):
                S._routes_post(S.ROTAS_MATRIZ, {"origins": [1], "destinations": [1, 2]}, "g-k", "x")
        self.assertEqual(len(self.lojas.pedidos_de("/rotas/matriz")), 1)

    def test_the_store_search_goes_on_without_google(self):
        S = self.S
        self.fill("lojas")
        for ask in (lambda: S.google_lojas(-23.5, -46.6, 1000, ["farmacias"], "g-k"), lambda: S.google_varredura(-23.5, -46.6, 1000, ["farmacias"], "g-k"), lambda: S.google_site("Farmácia Sol", -23.5, -46.6, "g-k")):
            with self.assertRaisesRegex(S.ErroBusca, "chegaram ao limite do mês. O mapa continua"):
                ask()
        self.assertEqual(self.lojas.pedidos_de("/google/nearby") + self.lojas.pedidos_de("/google/texto"), [], "nada foi pedido")
        self.assertEqual(next(x["parou"] for x in self.Q.for_screen() if x["id"] == "lojas"), self.Q.stopped("lojas"))
        self.lojas.rotas["/overpass"] = lambda p: {"elements": [{"lat": -23.501, "lon": -46.601, "tags": {"name": "Farmácia Lua", "amenity": "pharmacy"}}]}
        cfg = self.config(categorias=["farmacias"])
        self.assertEqual([x["nome"] for x in S.lojas_do_mapa(cfg, ["farmacias"], forcar=True)["farmacias"]], ["Farmácia Lua"])

    def test_the_limit_of_the_person(self):
        secrets = {}
        self.Q.keep_own(secrets, {"google_limites": {"lojas": 3000, "rotas": 10}})
        self.S.grava_segredos(secrets)
        self.assertEqual((self.Q.state("lojas")["limite"], self.Q.state("lojas")["proprio"], self.Q.state("rotas")["limite"]), (3000, 3000, 10), "maior ou menor")
        self.Q.keep_own(secrets, {"google_limites": {"lojas": None}})
        self.assertEqual(secrets, {"google_limites": {"rotas": 10}})
        self.Q.keep_own(secrets, {"google_limites": {"rotas": None}})
        self.assertEqual(secrets, {})
        for wrong in ({"lojas": 0}, {"lojas": -1}, {"lojas": "900"}, {"lojas": True}, {"lojas": 1.5}, {"lojas": 10_000_000}, {"outro": 1}, [], None):
            self.assertTrue(self.Q.keep_own(secrets, {"google_limites": wrong}), wrong)
        self.S.grava_segredos({"google_limites": {"lojas": "muito"}})
        self.assertEqual(self.Q.state("lojas")["limite"], 900, "o arquivo mexido à mão não vale")


class Route(Rotas):
    def test_the_route(self):
        self.S.grava_segredos({"google": {"key": "g-k"}})
        st, d = self.pede("PUT", "/api/integracoes", {"google_limites": {"lojas": 2000}})
        self.assertEqual((st, d["google"]["limites"][0]["limite"], d["google"]["tem_chave"]), (200, 2000, True))
        self.assertEqual(self.pede("PUT", "/api/integracoes", {"google_limites": {"lojas": 0}}), (400, {"erro": "O limite vai de 1 a 1.000.000."}))
        self.assertTrue(self.S.mexe_nas_chaves({"google_limites": {"lojas": 1}}), "só quem administra")
        self.pede("PUT", "/api/integracoes", {"google_limites": {"lojas": None}, "google": None})


if __name__ == "__main__":
    unittest.main()
