"""O TomTom no EconomIA: a Hora de sair do CronologIA e o Roteiro com a chave dele, o Google no que ele não deu, o limite do mês, a chave recusada e o
serviço fora do ar. As respostas têm a forma da documentação (docs.tomtom.com); os endereços e as lojas são inventados."""
import json
import os
import time
import unittest.mock
import urllib.parse

from test_api_flows import Server
from test_routes import ITEM_LIST, PLACE, OFFERS
from test_leave_time import FakeGoogle
from support import Scenario

TODAY = "2026-11-02"
KEY = "chaveTomTomInventada1234"


class TomTomFalso(dict):
    """As duas APIs do TomTom, em /tomtom/ do servidor das lojas falsas: o que chegou e o que responder. state vale para as duas; new_state, só para a nova (a Orbis)."""

    def __init__(self, stores):
        super().__init__(stores.route_list)
        stores.route_list = self
        self.requests, self.state, self.new_state, self.certeza, self.results = [], None, None, 0.98, True
        self.address = {"street": "Rua das Flores", "houseNumber": "100", "municipality": "Exemplópolis", "neighborhood": "Centro", "countrySubdivision": "Santa Catarina"}

    def __eq__(self, other):
        return self is other

    __hash__ = None

    def get(self, full_path, default_value=None):
        return self.answers if full_path.startswith("/tomtom/") else super().get(full_path, default_value)

    def answers(self, p):
        q, full_path = {k: v[0] for k, v in p.query.items()}, urllib.parse.unquote(p.full_path.removeprefix("/tomtom"))
        new = full_path.startswith("/maps/orbis/")
        self.requests.append((full_path, {**q, **({"body": p.json()} if p.body else {}), "headers": {k.lower(): v for k, v in p.header_map.items()}} if new else q))
        if new and self.new_state:
            return self.new_state if isinstance(self.new_state, tuple) else (self.new_state, {"detailedError": {"code": "x", "message": "x"}})
        if new and not self.state:
            return self.new_place() if full_path.endswith("/geocode") else self.new_route(p.json())
        if self.state:
            return (self.state, {"formatVersion": "0.0.12", "detailedError": {"code": "x", "message": "x"}})
        return self.place() if "/geocode/" in full_path else self.route(full_path, q)

    def new_place(self):
        found = {"type": "address" if self.address.get("street") else "area", "id": "x", "title": "Rua das Flores 100, Centro, Exemplópolis", "position": {"type": "Point", "coordinates": [-46.7, -23.55]}, "address": self.address}
        return {"results": [found] if self.results else []}

    def new_route(self, body):
        end = tuple(round(x, 3) for x in reversed(body["routePlanningLocations"]["destination"]["coordinates"]))
        m, s = PLACE.get(end, (12340, 2041))
        return {"routes": [{"summary": {"lengthInMeters": m, "travelDurationInSeconds": s, "trafficDelayDurationInSeconds": 541, "trafficLengthInMeters": 100}}]}

    def place(self):
        found = {"type": "Point Address", "id": "BR/PAD/p0/1", "score": 9.1, "matchConfidence": {"score": self.certeza},
                  "address": {"streetNumber": "100", "streetName": "Rua das Flores", "municipality": "Exemplópolis", "countryCode": "BR", "freeformAddress": "Rua das Flores, 100, Centro, Exemplópolis"},
                  "position": {"lat": -23.55, "lon": -46.7}}
        return {"summary": {"numResults": 1}, "results": [found] if self.results else []}

    def route(self, full_path, q):
        point_list = [tuple(round(float(x), 3) for x in p.split(",")) for p in full_path.split("/calculateRoute/")[1].split("/")[0].split(":")]
        m, s = PLACE.get(point_list[-1], (12340, 2041))
        n = len(point_list) - 2
        order = {"optimizedWaypoints": [{"providedIndex": i, "optimizedIndex": n - 1 - i} for i in range(n)]} if q.get("computeBestOrder") else {}
        return dict({"formatVersion": "0.0.12", "routes": [{"summary": {"lengthInMeters": m, "travelTimeInSeconds": s, "trafficDelayInSeconds": 15, "departureTime": "2026-11-02T10:00:00-03:00",
                                                                       "arrivalTime": "2026-11-02T10:34:01-03:00", "noTrafficTravelTimeInSeconds": 1500}}]}, **order)

    def route_list(self):
        return [p for p in self.requests if "/calculateRoute/" in p[0] or p[0].endswith("/routes/calculate")]


class Base(Scenario):
    secrets = {"tomtom": {"key": KEY}}

    def setUp(self):
        super().setUp()
        self.today = TODAY
        self.S.today_br = lambda: self.today
        from integrations import tomtom
        self.T = tomtom
        self.fake = TomTomFalso(self.stores)
        self.S.write_secrets(self.secrets)
        tomtom.forget_refusal()

    def error(self, datum, text):
        with self.assertRaisesRegex(self.S.ToolError, text) as e:
            self.S.time_to_leave(datum)
        self.assertNotIn(KEY, str(e.exception))


class TimeToLeave(Base):
    def test_o_lugar_e_o_tempo_com_o_transito(self):
        at = time.time() + 7200
        r = self.S.time_to_leave({"local": "Rua das Flores, 100", "sair_em": at})
        self.assertEqual(r, {"lugar": "Rua das Flores 100", "endereco": "Rua das Flores 100, Centro, Exemplópolis", "lat": -23.55, "lon": -46.7, "minutos": 35, "sem_transito": 25, "km": 12.3, "credito": "© TomTom"})
        (where, q), (full_path, p) = self.fake.requests
        self.assertEqual((where, q["query"], q["countryCodesIso2"], q["maxResults"]), ("/maps/orbis/places/geocode", "Rua das Flores, 100", "BR", "1"))
        self.assertEqual((q["headers"]["tomtom-api-key"], q["headers"]["tomtom-api-version"], "key" in q), (KEY, "2", False), "a chave vai no cabeçalho, e não no endereço")
        self.assertLess(float(q["position"].split(",")[0]), -40, "a longitude vem primeiro")
        self.assertEqual((full_path, p["headers"]["tomtom-api-version"], p["headers"]["attributes"]), ("/maps/orbis/routing/routes/calculate", "3", "routes(summary)"))
        self.assertEqual(p["body"]["routePlanningLocations"]["destination"], {"type": "Point", "coordinates": [-46.7, -23.55]})
        self.assertNotIn("waypoints", p["body"]["routePlanningLocations"])
        self.assertEqual((p["body"]["traffic"], p["body"]["travelMode"], p["body"]["departureDateTime"]), ("live", "car", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at))))
        self.S.time_to_leave({"local": "rua das flores,  100"})
        self.assertEqual([len(self.fake.requests), "departureDateTime" in self.fake.requests[-1][1]["body"]], [4, False])
        self.assertFalse(os.path.exists(self.S.PLACES_FILE), "os termos do TomTom não deixam guardar o que ele responde")
        self.assertEqual(self.S.google_quota.state("tomtom_rotas"), {"usadas": 2, "limite": 18000, "restam": 17998, "padrao": 18000, "gratis": 20000})

    def test_o_que_nao_da_certo_diz_o_que_fazer(self):
        self.error({"local": "Clínica Aurora"}, "não achou este endereço. Escreva o Local com a rua")
        self.fake.results = False
        self.error({"local": "Clínica Aurora"}, "não achou este endereço")
        self.fake.results = True
        for state, says in ((429, "pediu um tempo"), (503, "não respondeu")):
            self.fake.state = state
            self.T.forget_refusal()
            with self.subTest(estado=state):
                self.error({"local": f"Rua {state}"}, says)
        with unittest.mock.patch.object(self.T, "API", "http://127.0.0.1:9"):
            self.error({"local": "Rua sem rede"}, "não respondeu")
        self.fake.state = 403
        self.error({"local": "Rua Nova, 1"}, "recusou a chave")
        n = len(self.fake.requests)
        self.error({"local": "Rua Nova, 1"}, "recusou a chave")
        self.assertEqual(len(self.fake.requests), n, "recusada, uma hora sem pedir")
        self.assertIn("recusou a chave", self.S.erro_das_rotas())

    def test_o_endereco_achado_tem_de_ser_o_escrito(self):
        """A API nova não diz a certeza: quem confere é o EconomIA."""
        found = lambda street="Rua das Flores", city="Exemplópolis", **more: {"street": street, "municipality": city, "neighborhood": "Centro", "countrySubdivision": "Santa Catarina", **more}  # noqa: E731
        for asked, address, ok in (
                ("Rua das Flores, 100", found(), True), ("rua das flores 100 exemplopolis", found(), True), ("R. das Flores, 100 - Centro, Exemplópolis - SC", found(), True), ("Av. Brasil, 20, apto 3, Exemplópolis", found("Avenida Brasil"), True),
                ("Rua das Flores, 100, Vila Nova", found(), False), ("Rua das Flores, 100, Outra Cidade", found(), False), ("Rua dos Ipês, 100, Exemplópolis", found(), False),
                ("Rua dos Ipês, 100, Exemplópolis", found(""), False), ("Centro, Exemplópolis", found(""), True), ("Clínica Aurora", found(), False), ("Exemplópolis", found(""), True), ("Centro, Campo Largo", found("", "Campo Largo"), True), ("Centro, Exemplópolis - AL", found("", countrySubdivision="Alagoas"), True),
                ("Mercado Cedro - Largo da Ordem, 5, Exemplópolis", found(""), False), ("Al. dos Ipês, 5, Exemplópolis", found(""), False), ("Praça da Matriz, Exemplópolis", found(""), False), ("Lua Azul", found(""), False),
                ("Rua Marechal Deodoro da Fonseca, 5", found("Rua Marechal Deodoro"), True), ("Rua XV de Novembro, 100, Exemplópolis", found("Rua Quinze de Novembro"), True)):
            with self.subTest(asked=asked, street=address["street"]):
                self.assertEqual(self.T._is_the_one(asked, address), ok)

    def test_sem_a_nova_a_de_antes_responde_por_um_dia(self):
        place = {"local": "Rua das Flores, 100"}
        old = ["/search/2/geocode/", "/routing/1/calculateRoute/"]
        for state in (403, 401, 429, 503, 400):
            self.fake.new_state = state
            self.fake.requests.clear()
            self.T.forget_refusal()
            with self.subTest(state=state):
                self.assertEqual(self.S.time_to_leave(place)["minutos"], 35)
                self.assertEqual([p[0].startswith("/maps/orbis/") for p in self.fake.requests], [True, False, True, False], "a nova e, na mesma hora, a de antes")
                self.assertIsNone(self.S.erro_das_rotas(), "a chave valeu na de antes: nada a dizer")
                self.fake.requests.clear()
                self.assertEqual(self.S.time_to_leave(place)["endereco"], "Rua das Flores, 100, Centro, Exemplópolis")
                self.assertTrue(all(p[0].startswith(o) for p, o in zip(self.fake.requests, old, strict=True)), "por um dia, direto na de antes")
        self.assertEqual(self.S.google_quota.state("tomtom_rotas")["usadas"], 10, "cada caminho conta uma vez, na conta dos caminhos")
        self.assertFalse(any(KEY in m for m in self.log), "a chave nunca vai para o registro")
        self.fake.new_state = None
        now = time.time()
        with unittest.mock.patch.object(self.T.time, "time", lambda: now + 24 * 3600 + 5):
            self.fake.requests.clear()
            self.S.time_to_leave(place)
        self.assertTrue(all(p[0].startswith("/maps/orbis/") for p in self.fake.requests), "no dia seguinte, a nova outra vez")

    def test_a_chave_nao_segue_um_desvio(self):
        self.stores.route_list["/outro-lugar"] = lambda p: self.fail("a chave foi a outro endereço")
        self.fake.new_state = (302, {}, "application/json", {"Location": f"{self.stores.base}/outro-lugar"})
        self.assertEqual(self.S.time_to_leave({"local": "Rua das Flores, 100"})["minutos"], 35)
        self.assertEqual([p[0].startswith("/maps/orbis/") for p in self.fake.requests], [True, False, True, False])

    def test_a_de_antes_ainda_confere_a_certeza(self):
        self.fake.new_state, self.fake.certeza = 403, 0.3
        self.error({"local": "Rua das Flores, 100"}, "não achou este endereço")

    def test_sem_caminho_de_carro_nao_pergunta_de_novo(self):
        with self.assertRaisesRegex(self.T.NotFound, "não achou um caminho de carro"):
            self.fake.new_state = (400, {"detailedError": {"code": "NO_ROUTE_FOUND", "message": "x"}})
            self.T.drive([(-23.5, -46.6), (-23.6, -46.7)])
        self.assertEqual(len(self.fake.requests), 1, "«não achei» é uma resposta: a de antes não é chamada")

    def test_para_antes_do_limite_gratis(self):
        self.S.write_json(self.S.API_QUOTAS, {"tomtom_rota": {"mes": self.S._month_br(), "usadas": 18000, "limite": 18000, "restam": 0}})
        self.error({"local": "Rua das Flores, 100"}, "consultas do TomTom chegaram ao limite do mês")
        self.assertEqual(len(self.fake.route_list()), 0)
        self.S.write_secrets(dict(self.secrets, tomtom_limites={"tomtom_rotas": 19000}))
        self.assertEqual(self.S.time_to_leave({"local": "Rua das Flores, 100"})["minutos"], 35, "o limite que a pessoa pôs vale no lugar do da tabela")
        self.S.write_secrets(dict(self.secrets, tomtom_limites={"tomtom_lugares": 1}))
        self.error({"local": "Rua das Flores, 100"}, "chegaram ao limite do mês")
        self.today = "2026-12-01"
        self.assertEqual(self.S.time_to_leave({"local": "Rua das Flores, 100"})["minutos"], 35, "no mês novo, volta")

    def test_com_as_duas_chaves_o_google_entra_no_que_faltou(self):
        g = FakeGoogle(self.stores)
        self.S.write_secrets(dict(self.secrets, google={"key": "chave-google"}))
        self.S.time_to_leave({"local": "Rua das Flores, 100"})
        self.assertEqual(len(g.route_list), 0, "o TomTom responde primeiro")
        self.fake.results = False
        self.assertEqual(self.S.time_to_leave({"local": "Clínica Aurora"})["lugar"], "Clínica Aurora")
        self.assertEqual((len(g.searches), len(g.route_list)), (1, 1), "o nome de um lugar, só o Google acha")


class Roteiro(Base):
    def setUp(self):
        super().setUp()
        self.config(lista=ITEM_LIST)
        self.S.write_json(self.S.OFFERS, OFFERS)

    def test_a_melhor_ordem_sem_guardar(self):
        S, cfg = self.S, self.S.load_config()
        self.assertEqual(S.store_routes(cfg, OFFERS), {}, "a distância até cada loja fica 30 dias guardada: é só do Google")
        for _ in range(2):
            self.assertEqual(S.itinerary_route(cfg, OFFERS, ["aurora", "brisa", "duna"]), {"ordem": ["brisa", "aurora"], "km": 12.3, "min": 34, "credito": "© TomTom"})
        self.assertEqual([(p.split("/")[1], q["computeBestOrder"]) for p, q in self.fake.requests], [("routing", "true")] * 2, "a melhor ordem só a API de antes sabe")
        self.assertFalse(os.path.exists(S.ROUTES_FILE))
        self.assertIn("a melhor ordem: Mercado Cedro › Mercado Brisa › Mercado Aurora, 12,3 km e 34 min, ida e volta, de carro (© TomTom).", S.use_tool("roteiro", {}, "CorrerIA"))

    def test_a_chave_que_so_abre_a_nova(self):
        """A API de antes recusa: o caminho sai pela nova, na ordem da lista, e a chave não é dada como recusada."""
        self.fake.get = lambda path, default=None, get=self.fake.get: (lambda p: (403, {})) if path.startswith("/tomtom/routing/") else get(path, default)
        r = self.S.itinerary_route(self.S.load_config(), OFFERS, ["aurora", "brisa"])
        self.assertEqual((r["ordem"], r["credito"]), (["aurora", "brisa"], "© TomTom"))
        self.assertEqual(len(self.fake.requests[-1][1]["body"]["routePlanningLocations"]["waypoints"]["coordinates"]), 2)
        self.assertIsNone(self.S.erro_das_rotas())

    def test_sem_resposta_fica_a_linha_reta(self):
        self.fake.state = 503
        self.assertIsNone(self.S.itinerary_route(self.S.load_config(), OFFERS, ["aurora", "brisa"]))
        self.assertNotIn("melhor ordem", self.S.use_tool("roteiro", {}, "CorrerIA"))
        self.assertIsNone(self.S.erro_das_rotas(), "só a chave recusada vira aviso")


class TheKey(Server):
    @classmethod
    def prepares(cls):
        cls.S.write_config({"cep": "00000-000", "raio_km": 2, "categorias": ["mercados"], "repor": {"sair": True}, "correria": True})

    def test_guardar_testar_e_apagar(self):
        fake = TomTomFalso(self.stores)
        self.assertEqual(self.asks("GET", "/api/integracoes")[1]["tomtom"], {"tem_chave": False})
        self.assertEqual(self.asks("PUT", "/api/integracoes", {"tomtom": {"key": f" {KEY} "}})[0], 200)
        fake.state = 403
        r = self.asks("POST", "/api/integracoes/testar", {"servico": "tomtom"})[1]
        self.assertEqual((r["ok"], "recusou a chave" in r["recusada"]), (False, True))
        fake.state = None
        r = self.asks("POST", "/api/integracoes/testar", {"servico": "tomtom"})[1]
        self.assertEqual((r["ok"], r["msg"]), (True, "Pronta: o tempo de carro vem do TomTom, com o trânsito."))
        st, everything = self.asks("GET", "/api/integracoes")
        self.assertEqual((everything["tomtom"]["tem_chave"], everything["tomtom"]["cota"]["limite"], KEY in json.dumps(everything)), (True, 18000, False), "a chave não volta")
        with open(self.S.INTEGRATION_FILE, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["sair"], "/api/integracao/sair", "o CronologIA já pode pedir, sem a chave do Google")
        names = [x["nome"] for x in json.loads(self.S.use_tool("cotas", {}, "CorrerIA"))["apis"]]
        self.assertEqual(names, ["TomTom (Caminho de carro)", "TomTom (Achar endereços)"])
        self.assertNotIn("lugares", everything["tomtom"])
        self.assertEqual([(x["id"], x["nome"], x["limite"]) for x in everything["tomtom"]["limites"]], [("tomtom_rotas", "Caminho de carro", 18000), ("tomtom_lugares", "Achar endereços", 18000)])
        st, d = self.asks("PUT", "/api/integracoes", {"tomtom_limites": {"tomtom_rotas": 500}})
        self.assertEqual((st, d["tomtom"]["limites"][0]["limite"], d["tomtom"]["limites"][0]["proprio"]), (200, 500, 500))
        self.assertEqual(self.asks("PUT", "/api/integracoes", {"tomtom_limites": {"lojas": 5}}), (400, {"erro": "Não entendi o limite."}), "cada cartão com os dele")
        self.assertTrue(self.S.touches_keys({"tomtom_limites": {"tomtom_rotas": 1}}), "só quem administra")
        self.asks("PUT", "/api/integracoes", {"tomtom": None})
        self.assertEqual(self.asks("GET", "/api/integracoes")[1]["tomtom"], {"tem_chave": False})
        self.assertEqual(self.asks("POST", "/api/integracoes/testar", {"servico": "tomtom"})[1]["msg"], "Falta a chave do TomTom.")
