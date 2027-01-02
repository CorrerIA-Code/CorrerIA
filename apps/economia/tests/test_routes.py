"""De carro, pelo Routes do Google (a chave do Google Places). A ida da casa a cada loja acompanhada (computeRouteMatrix), guardada por 30 dias e com
a casa só resumida; a melhor ordem do Roteiro (computeRoutes com optimizeWaypointOrder); a recusa (a linha na tela e uma hora sem pedir) e os
outros erros (só no registro); o Testar do Google Places; a ferramenta do CorrerIA e as rotas /api/rotas. Tudo com respostas falsas do Routes."""
import os

from support import Scenario, category
from test_api_flows import Server
from test_map import MapBase

TODAY = "2026-11-02"
PLACE = {(-23.509, -46.65): (1400, 300), (-23.5, -46.664): (2100, 420), (-23.518, -46.65): (3000, 600)}  # (metros, segundos)
OFFERS = {"versao": 2, "gerado_em": "2026-11-01T09:00:00-03:00", "categorias": [
    category("mercados", [("aurora", "Mercado Aurora", 1.0, {"lat": -23.509, "lon": -46.65}),
                           ("brisa", "Mercado Brisa", 1.5, {"lat": -23.5, "lon": -46.664}),
                           ("cedro", "Mercado Cedro", 2.0, {"lat": -23.518, "lon": -46.65}),
                           ("duna", "Mercado Duna", 1.2)])],  # a Duna sem o lugar no mapa
    "lista": [{"produto": "Café Vale 500 g", "precos": {"aurora": 19.9, "brisa": 18.5, "cedro": 21.0}},
              {"produto": "Arroz Campo 5 kg", "precos": {"aurora": 25.0, "brisa": 27.0}}]}
ITEM_LIST = [{"produto": "Café Vale 500 g", "compras": []}, {"produto": "Arroz Campo 5 kg", "compras": []}]
REFUSAL = (403, {"error": {"code": 403, "message": "Routes API has not been used in project 1 before or it is disabled.", "status": "PERMISSION_DENIED"}})


class FakeRoutes:
    """As duas rotas do Routes, com a chave conferida; recusa, erro 500 ou a resposta."""

    def __init__(self, stores):
        self.matrices, self.route_list, self.state, self.no_route = [], [], "ok", False
        stores.route_list["/rotas/matriz"], stores.route_list["/rotas/rota"] = self.matrix, self.route

    def _checks(self, p):
        if self.state == "recusa" or p.header_map.get("X-Goog-Api-Key") != "chave-google":
            return REFUSAL
        if self.state == "erro":
            return (500, {"error": {"code": 500}})
        return None

    def matrix(self, p):
        self.matrices.append((p.json(), p.header_map))
        error = self._checks(p)
        if error:
            return error
        out = []
        for i, d in enumerate(p.json()["destinations"]):
            ll = d["waypoint"]["location"]["latLng"]
            m, s = PLACE.get((round(ll["latitude"], 3), round(ll["longitude"], 3)), (900, 170))
            e = {"originIndex": 0, "destinationIndex": i, "distanceMeters": m, "duration": f"{s}s", "condition": "ROUTE_EXISTS", "status": {}}
            if self.no_route and round(ll["latitude"], 3) == -23.518:
                e = {"destinationIndex": i, "condition": "ROUTE_NOT_FOUND", "status": {}}
            if i == 0:
                del e["destinationIndex"], e["originIndex"]  # o zero vem sem o campo
            out.append(e)
        return out

    def route(self, p):
        self.route_list.append(p.json())
        error = self._checks(p)
        if error:
            return error
        n = len(p.json()["intermediates"])
        return {"routes": [{"distanceMeters": 7400, "duration": "1500s", "optimizedIntermediateWaypointIndex": list(range(n))[::-1]}]}


class RouteList(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY
        self.g = FakeRoutes(self.stores)
        self.config(lista=ITEM_LIST, categorias=["mercados"], correria=True)
        self.offers(OFFERS)
        self.S.write_secrets({"google": {"key": "chave-google"}})

    def cfg_of(self):
        return self.S.load_config(), self.S.read_json(self.S.OFFERS, {})

    def test_a_ida_de_carro_guardada(self):
        S = self.S
        r = S.store_routes(*self.cfg_of())
        self.assertEqual(r, {"aurora": {"km": 1.4, "min": 5}, "brisa": {"km": 2.1, "min": 7}, "cedro": {"km": 3.0, "min": 10}})
        body, hdr = self.g.matrices[0]
        self.assertEqual(body["origins"], [{"waypoint": {"location": {"latLng": {"latitude": -23.5, "longitude": -46.65}}}}])
        self.assertEqual(len(body["destinations"]), 3, "a loja sem o lugar no mapa não vai")
        self.assertEqual(body["travelMode"], "DRIVE")
        self.assertIn("distanceMeters", hdr.get("X-Goog-Fieldmask") or hdr.get("X-Goog-FieldMask"))
        self.assertEqual(S.store_routes(*self.cfg_of()), r)
        self.assertEqual(len(self.g.matrices), 1, "guardada: não pede de novo")
        with open(S.ROUTES_FILE, encoding="utf-8") as f:
            txt = f.read()
        self.assertNotIn("23.5", txt, "a casa entra só resumida")
        self.assertNotIn("46.6", txt)
        if os.name != "nt":
            self.assertEqual(os.stat(S.ROUTES_FILE).st_mode & 0o777, 0o600)

    def test_sem_rota_de_carro(self):
        S = self.S
        self.g.no_route = True
        self.assertNotIn("cedro", S.store_routes(*self.cfg_of()), "sem rota: fica sem os km de carro")
        S.store_routes(*self.cfg_of())
        self.assertEqual(len(self.g.matrices), 1, "e não pede de novo")

    def test_30_dias_e_outra_casa(self):
        S = self.S
        S.store_routes(*self.cfg_of())
        d = S.read_json(S.ROUTES_FILE, {})
        d["lojas"]["brisa"]["em"] = "2026-10-02"  # 31 dias
        S.write_json(S.ROUTES_FILE, d)
        S.store_routes(*self.cfg_of())
        self.assertEqual(len(self.g.matrices[1][0]["destinations"]), 1, "só a de mais de 30 dias")
        S.TEST_HOME = "-23.4000,-46.6000"
        self.assertEqual(S.store_routes(*self.cfg_of()), {}, "as lojas da casa antiga não valem")
        self.offers(OFFERS)
        S.store_routes(*self.cfg_of())
        self.assertEqual(len(self.g.matrices[2][0]["destinations"]), 3, "outra casa: tudo de novo")

    def test_a_loja_que_mudou_de_endereco(self):
        """A distância até o endereço antigo não vale: só a loja que mudou é perguntada de novo, e a melhor ordem dela também."""
        S = self.S
        before = S.store_routes(*self.cfg_of())
        S.itinerary_route(*self.cfg_of(), ["aurora", "brisa"])
        of = S.read_json(S.OFFERS)
        store = next(l for c in of["categorias"] for l in c["lojas"] if l["rede"] == "brisa")
        store["lat"] += 0.02
        S.write_json(S.OFFERS, of)
        self.assertEqual(S.store_routes(*self.cfg_of()), {**before, "brisa": {"km": 0.9, "min": 3}})
        S.itinerary_route(*self.cfg_of(), ["aurora", "brisa"])
        self.assertEqual(([len(m[0]["destinations"]) for m in self.g.matrices], len(self.g.route_list)), ([3, 1], 2))

    def test_o_guardado_sem_o_endereco_da_loja_vale_ate_vencer(self):
        S = self.S
        before = S.store_routes(*self.cfg_of())
        d = S.read_json(S.ROUTES_FILE)
        for x in d["lojas"].values():
            del x["ate"]
        S.write_json(S.ROUTES_FILE, d)
        self.assertEqual((S.store_routes(*self.cfg_of()), len(self.g.matrices)), (before, 1))

    def test_sem_chave_nada_sai(self):
        S = self.S
        S.write_secrets({"google": None})
        self.assertEqual(S.store_routes(*self.cfg_of()), {})
        self.assertIsNone(S.itinerary_route(*self.cfg_of(), ["aurora", "brisa"]))
        self.assertEqual((self.g.matrices, self.g.route_list), ([], []))
        self.assertNotIn("De carro", S.use_tool("roteiro", {}, "Claude"))

    def test_recusa_vira_a_linha_e_pausa(self):
        S = self.S
        self.g.state = "recusa"
        self.assertEqual(S.store_routes(*self.cfg_of()), {})
        self.assertEqual(S._ROUTE_LIST["erro"], S.ROUTES_REFUSAL)
        self.assertIn("ative também a Routes API", S.ROUTES_REFUSAL)
        self.assertIsNone(S.itinerary_route(*self.cfg_of(), ["aurora", "brisa"]))
        S.store_routes(*self.cfg_of())
        self.assertEqual((len(self.g.matrices), len(self.g.route_list)), (1, 0), "uma hora sem pedir depois da recusa")
        t = S.use_tool("roteiro", {}, "Claude")
        self.assertIn(S.ROUTES_REFUSAL, t)
        self.assertNotIn("De carro", t)
        self.assertTrue(any("Routes: O Google recusou o Routes" in str(x) for x in self.log))
        self.assertFalse(any("23.5" in str(x) for x in self.log), "a casa nunca no registro")

    def test_outro_erro_so_no_registro(self):
        S = self.S
        self.g.state = "erro"
        self.assertEqual(S.store_routes(*self.cfg_of()), {})
        self.assertIsNone(S._ROUTE_LIST["erro"])
        self.assertTrue(any("(erro 500)" in str(x) for x in self.log))
        self.assertNotIn("Routes", S.use_tool("roteiro", {}, "Claude"))
        self.g.state = "ok"
        self.assertIn("aurora", S.store_routes(*self.cfg_of()), "sem pausa depois de um erro comum")

    def test_a_melhor_ordem(self):
        S = self.S
        r = S.itinerary_route(*self.cfg_of(), ["aurora", "brisa", "cedro", "duna"])
        self.assertEqual(r, {"ordem": ["cedro", "brisa", "aurora"], "km": 7.4, "min": 25})
        c = self.g.route_list[0]
        self.assertEqual(c["origin"], c["destination"], "ida e volta")
        self.assertEqual((len(c["intermediates"]), c["optimizeWaypointOrder"]), (3, True))
        self.assertEqual(S.itinerary_route(*self.cfg_of(), ["cedro", "aurora", "brisa"]), r, "a mesma: guardada")
        self.assertEqual(len(self.g.route_list), 1)
        self.assertEqual(S.itinerary_route(*self.cfg_of(), ["aurora"])["ordem"], ["aurora"])
        self.assertFalse(self.g.route_list[1]["optimizeWaypointOrder"], "uma loja só: nada para ordenar")
        self.assertIsNone(S.itinerary_route(*self.cfg_of(), ["duna"]), "sem o lugar no mapa")

    def test_a_ferramenta_do_correria(self):
        t = self.S.use_tool("roteiro", {}, "Claude")
        self.assertIn("De carro, da casa até a loja (só a ida), pelo Google: Mercado Aurora 1,4 km, 5 min; Mercado Brisa 2,1 km, 7 min; "
                      "Mercado Cedro 3 km, 10 min.", t)
        self.assertIn("Para passar nas 3 de menor total, a melhor ordem: Mercado Cedro › Mercado Brisa › Mercado Aurora, 7,4 km e 25 min, "
                      "ida e volta, de carro.", t)
        f = next(x for x in self.S.CORRERIA_TOOLS if x["nome"] == "roteiro")
        self.assertIn("em que ordem eu passo?", f["descricao"])

    def test_textos(self):
        S = self.S
        self.assertEqual([S._min_txt(m) for m in (5, 60, 75)], ["5 min", "1 h", "1 h 15"])
        self.assertEqual((S._km_txt(3.0), S._km_txt(7.4)), ("3", "7,4"))
        self.assertEqual((S._seconds("90s"), S._seconds(None), S._seconds("x")), (90, 0, 0))


class TestGoogle(MapBase):
    def test_o_testar_pede_o_routes(self):
        S = self.S
        g = FakeRoutes(self.stores)
        self.with_google()
        base = "Pronta: 1 farmácias a até 1 km, a mais perto é Drogaria Margarida (0,8 km)."
        r = S.testar_google()
        self.assertEqual((r["ok"], r["msg"]), (True, base + " De carro até ela, pelo Routes: 0,9 km, 3 min."))
        self.assertGreaterEqual(r["cota"]["usadas"], 2)
        g.state = "recusa"
        self.assertEqual(S.testar_google()["msg"], base + " O Routes recusou: ative também a Routes API e inclua na restrição da chave, para os km de carro.")
        g.state = "erro"
        self.assertEqual(S.testar_google()["msg"], base, "outro erro: a mensagem de antes")
        self.assertEqual(len(g.matrices), 3, "o Testar pede de novo mesmo depois da recusa")


class RoutesViaAPI(Server):
    @classmethod
    def prepares(cls):
        cls.S.write_config({"cep": "00000-000", "raio_km": 2, "categorias": ["mercados"], "lista": ITEM_LIST})
        cls.S.write_json(cls.S.OFFERS, OFFERS)
        cls.S.write_secrets({"google": {"key": "chave-google"}})

    def test_as_rotas(self):
        g = FakeRoutes(self.stores)
        st, j = self.asks("GET", "/api/rotas")
        self.assertEqual((st, j["ligado"], j["erro"]), (200, True, None))
        self.assertEqual(j["lojas"]["brisa"], {"km": 2.1, "min": 7})
        st, j = self.asks("POST", "/api/rotas/roteiro", {"ids": ["aurora", "brisa"]})
        self.assertEqual((st, j["ordem"], j["km"]), (200, ["brisa", "aurora"], 7.4))
        st, j = self.asks("POST", "/api/rotas/roteiro", {"ids": "aurora"})
        self.assertEqual((st, j), (200, {"erro": None}))
        self.assertEqual(len(g.matrices), 1)
