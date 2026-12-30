"""A Hora de sair do CronologIA. O CronologIA manda o Local de um compromisso; daqui saem o lugar achado pelo Google (Text Search, guardado 30 dias)
e o tempo de carro da casa até ele com o trânsito (computeRoutes, TRAFFIC_AWARE). Só com a chave do Google e a opção ligada; as consultas são
contadas à parte e param antes do limite grátis. Tudo com respostas falsas do Google."""
import json
import os
import time
import unittest.mock
import urllib.error
import urllib.request

from support import Scenario
from test_api_flows import Server

TODAY = "2026-11-02"


class FakeGoogle:
    """O Text Search e o Routes: o que chegou, a recusa e o vazio."""

    def __init__(self, stores):
        self.searches, self.route_list, self.fields, self.state = [], [], [], "ok"
        stores.route_list["/google/texto"], stores.route_list["/rotas/rota"] = self.text, self.route

    def text(self, p):
        self.searches.append(p.json())
        self.fields.append(p.header_map.get("X-Goog-Fieldmask"))
        if self.state == "erro":
            return (500, {"error": {"code": 500}})
        if "Lugar Nenhum" in p.json()["textQuery"]:
            return {}
        return {"places": [{"id": "pl1", "displayName": {"text": "Clínica Aurora"}, "formattedAddress": "Rua das Flores, 100 - Centro, Exemplópolis",
                            "location": {"latitude": -23.55, "longitude": -46.7}}]}

    def route(self, p):
        self.route_list.append(p.json())
        self.fields.append(p.header_map.get("X-Goog-Fieldmask"))
        if self.state == "recusa":
            return (403, {"error": {"code": 403, "message": "Routes API has not been used"}})
        if self.state == "sem caminho":
            return {}
        return {"routes": [{"duration": "2041s", "staticDuration": "1500s", "distanceMeters": 12340}]}


class TimeToLeave(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: self.today
        self.today = TODAY
        self.g = FakeGoogle(self.stores)
        self.S.write_secrets({"google": {"key": "chave-google"}})

    def error(self, datum, text):
        with self.assertRaisesRegex(self.S.ToolError, text):
            self.S.time_to_leave(datum)

    def test_o_lugar_e_o_tempo_com_o_transito(self):
        r = self.S.time_to_leave({"local": "Clínica Aurora, Rua das Flores"})
        self.assertEqual(r, {"lugar": "Clínica Aurora", "endereco": "Rua das Flores, 100 - Centro, Exemplópolis", "lat": -23.55, "lon": -46.7,
                             "minutos": 35, "sem_transito": 25, "km": 12.3})
        b, c = self.g.searches[0], self.g.route_list[0]
        self.assertEqual((b["textQuery"], b["locationBias"]["circle"]["radius"]), ("Clínica Aurora, Rua das Flores", 50000.0))
        self.assertEqual((c["routingPreference"], c["travelMode"], "departureTime" in c), ("TRAFFIC_AWARE", "DRIVE", False))
        self.assertEqual(self.g.fields, ["places.id,places.displayName,places.formattedAddress,places.location", "routes.duration,routes.staticDuration,routes.distanceMeters"])
        # o lugar fica guardado: só o trânsito é pedido de novo; 30 dias depois, os dois
        self.S.time_to_leave({"local": "clinica aurora,  rua das flores"})
        self.assertEqual((len(self.g.searches), len(self.g.route_list)), (1, 2))
        self.today = "2026-12-05"
        self.S.time_to_leave({"local": "Clínica Aurora, Rua das Flores", "so_lugar": True})
        self.assertEqual((len(self.g.searches), len(self.g.route_list)), (2, 2))
        self.assertEqual(len(self.S.read_json(self.S.PLACES_FILE, {})), 1, "o de antes saiu")

    def test_a_hora_prevista_vai_ao_google(self):
        at = time.time() + 7200
        self.S.time_to_leave({"local": "Clínica Aurora", "sair_em": at})
        self.assertEqual(self.g.route_list[0]["departureTime"], time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at)))
        for bad in (time.time() - 5, time.time() + 9 * 86400, True, "amanhã"):
            self.S.time_to_leave({"local": "Clínica Aurora", "sair_em": bad})
            self.assertNotIn("departureTime", self.g.route_list[-1])

    def test_para_antes_do_limite_gratis(self):
        S = self.S
        S.time_to_leave({"local": "Clínica Aurora"})
        self.assertEqual({k: S.google_quota.state("rotas")[k] for k in ("usadas", "limite", "restam")}, {"usadas": 1, "limite": 4500, "restam": 4499})
        self.assertEqual(S.read_quota("google_lugar")["usadas"], 1)
        for _ in range(3):
            S.write_json(S.API_QUOTAS, {"google_transito": {"mes": S._month_br(), "usadas": 4500, "limite": 4500, "restam": 0}})
            self.error({"local": "Clínica Aurora"}, "consultas do Google chegaram ao limite do mês. A Hora de sair volta no dia 1º")
        self.assertEqual(len(self.g.route_list), 1, "não pediu mais")
        self.today = "2026-12-01"
        S.time_to_leave({"local": "Clínica Aurora"})
        self.assertEqual(len(self.g.route_list), 2, "no mês novo, volta")

    def test_o_que_nao_da_certo_diz_o_que_fazer(self):
        self.error({}, "Mande o local")
        self.error({"local": "Lugar Nenhum"}, "não achou este lugar. Escreva o Local com a rua")
        self.g.state = "sem caminho"
        self.error({"local": "Clínica Aurora"}, "não achou um caminho de carro")
        self.g.state = "recusa"
        self.error({"local": "Clínica Aurora"}, "como ativar a Routes API")
        self.S._ROUTE_LIST["recusou"] = 0.0
        self.g.state = "erro"
        self.error({"local": "Outra clínica"}, "O Google não respondeu")
        with unittest.mock.patch.object(self.S, "google_post", side_effect=OSError("rede")):
            self.error({"local": "Mais uma clínica"}, "Sem conexão com o Google")
        with unittest.mock.patch.object(self.S, "home", side_effect=KeyError("latitude")):
            self.error({"local": "Clínica Aurora"}, "onde fica a casa")

    def test_pelo_correria(self):
        S = self.S
        option = lambda: json.loads(S.use_tool("opcoes", {}, "CorrerIA"))["hora_de_sair_do_cronologia"]  # noqa: E731
        self.config(correria=True)
        self.assertIs(option(), False)
        S.use_tool("mudar_opcoes", {"hora_de_sair_do_cronologia": True}, "CorrerIA")
        self.assertEqual((option(), os.path.exists(S.INTEGRATION_FILE)), (True, True))
        S.use_tool("mudar_opcoes", {"hora_de_sair_do_cronologia": False}, "CorrerIA")
        self.assertEqual((option(), os.path.exists(S.INTEGRATION_FILE)), (False, False))

    def test_guarda_ate_200_lugares(self):
        S = self.S
        S.write_json(S.PLACES_FILE, {f"lugar {i}": {"nome": "x", "endereco": "", "lat": 1, "lon": 1, "em": "2026-11-01"} for i in range(200)})
        S.time_to_leave({"local": "Clínica Aurora", "so_lugar": True})
        d = S.read_json(S.PLACES_FILE, {})
        self.assertEqual((len(d), "clinica aurora" in d), (200, True))
        S.write_json(S.PLACES_FILE, ["estragado"])
        self.assertEqual(S.time_to_leave({"local": "Clínica Aurora", "so_lugar": True})["lugar"], "Clínica Aurora")


class LeaveViaAPI(Server):
    @classmethod
    def prepares(cls):
        cls.S.write_config({"cep": "00000-000", "raio_km": 2, "categorias": ["mercados"]})

    def leave(self, body, key=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/integracao/sair", method="POST", data=json.dumps(body).encode(),
                                     headers={"Authorization": f"Bearer {key or self.S.integration_key()}", "Content-Type": "application/json", "X-App": "CronologIA"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def file(self):
        if not os.path.exists(self.S.INTEGRATION_FILE):
            return None
        with open(self.S.INTEGRATION_FILE, encoding="utf-8") as f:
            return json.load(f)

    def test_so_com_a_opcao_e_a_chave(self):
        FakeGoogle(self.stores)
        turns_on = lambda **r: self.assertEqual(self.asks("PUT", "/api/config", dict(self.asks("GET", "/api/estado")[1]["config"], repor=r))[0], 200)  # noqa: E731
        self.assertEqual(self.leave({"local": "Clínica Aurora"})[0], 401)
        turns_on(sair=True)
        self.assertIsNone(self.file(), "sem a chave do Google, nada é oferecido")
        st, r = self.leave({"local": "Clínica Aurora"})
        self.assertEqual((st, r["erro"]), (401, "O EconomIA recusou. Lá, ligue Mais › Configurações › Integrações › Mais fontes de preço › TomTom › Hora de sair do CronologIA."))
        self.assertNotIn("sair", self.asks("GET", "/api/integracoes")[1]["google"])
        self.assertEqual(self.asks("PUT", "/api/integracoes", {"google": {"key": "chave-google"}})[0], 200)
        a = self.file()
        self.assertEqual((a["sair"], a["compras_de"]), ("/api/integracao/sair", []), "a chave guardada já oferece")
        self.assertNotIn("chave-google", json.dumps(a), "a chave do Google fica aqui")
        st, r = self.leave({"local": "Clínica Aurora"})
        self.assertEqual((st, r["minutos"], r["lugar"]), (200, 35, "Clínica Aurora"))
        self.assertEqual(self.asks("GET", "/api/integracoes")[1]["google"]["limites"][2]["usadas"], 1)
        self.assertEqual(self.leave({"local": "x"})[0], 400)
        self.assertEqual(self.leave(["x"])[0], 400)
        self.assertEqual(self.leave({"local": "Clínica Aurora"}, key="errada")[0], 401)
        turns_on()
        self.assertIsNone(self.file(), "desligada, o arquivo some")
        turns_on(sair=True)
        self.assertEqual(self.asks("PUT", "/api/integracoes", {"google": None})[0], 200)
        self.assertIsNone(self.file(), "sem a chave, também")
