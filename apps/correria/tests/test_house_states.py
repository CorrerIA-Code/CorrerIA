"""house_states.py: a lista dos aparelhos do Home Assistant, pedida uma vez para as pessoas, os celulares, as IAs, a fala para texto e o Quadro, cada um com a idade que aceita.
Depois de um comando, ela não vale mais. Um Home Assistant de mentira, com uma lâmpada que liga."""
import copy
import unittest
import unittest.mock as mock

from integrations import house_states
from tests.base import FakeServer, import_server
from tests.test_server import request_url

S = import_server()
HOUSE = [{"entity_id": "person.ana", "state": "home", "attributes": {"friendly_name": "Ana", "user_id": "u-ana", "device_trackers": ["device_tracker.celular_da_ana"]}},
         {"entity_id": "ai_task.ia_azul", "state": "unknown", "attributes": {"friendly_name": "IA azul", "supported_features": 2}},
         {"entity_id": "stt.fala", "state": "unknown", "attributes": {"friendly_name": "Fala da casa"}},
         {"entity_id": "light.sala", "state": "off", "attributes": {"friendly_name": "Luz da sala"}}]
ENGINE = {"formats": ["wav", "ogg"], "codecs": ["pcm", "opus"], "sample_rates": [16000], "languages": ["pt-BR"]}


class TheList(unittest.TestCase):
    def setUp(self):
        self.at, self.asked, self.answer = 1000.0, [], [{"entity_id": "light.sala"}]
        self.states = house_states.StateList(self.ask, lambda: self.at)

    def ask(self, timeout):
        self.asked.append(timeout)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer

    def test_each_one_says_the_age_it_accepts(self):
        first = self.states.read(60)
        self.assertEqual(first, (self.answer, 1000.0))
        self.at += 30
        self.assertEqual(self.states.read(60), first, "de meio minuto, serve")
        self.assertEqual(self.states.read(300, 15), first)
        self.assertEqual(self.asked, [10])
        self.assertEqual(self.states.read(10)[1], 1030.0, "quem só aceita 10 segundos pede")
        self.at += 40
        self.assertEqual(self.states.read(60)[1], 1030.0, "e o pedido dele serve para os outros")
        self.assertEqual(self.states.read(0, 15)[1], 1070.0, "zero: a de agora, sempre")
        self.assertEqual(self.asked, [10, 10, 15])
        self.at -= 500
        self.assertEqual(self.states.read(60)[1], 570.0, "o relógio que voltou não deixa uma lista velha valendo")

    def test_the_command_that_arrives_in_the_middle_of_the_request(self):
        def slow(timeout):
            self.states.forget()  # o comando sai enquanto a resposta vem: ela pode ser a de antes dele
            return self.answer
        self.states.ask = slow
        self.assertEqual(self.states.read(60)[0], self.answer)
        self.states.ask = self.ask
        self.states.read(60)
        self.assertEqual(len(self.asked), 1, "não ficou guardada")

    def test_nothing_is_kept_from_a_failure(self):
        for bad in (OSError("fora"), None, {"message": "x"}):
            self.answer = bad
            if isinstance(bad, Exception):
                self.assertRaises(OSError, self.states.read, 60)
            else:
                self.assertEqual(self.states.read(60)[0], bad)
        self.answer = []
        self.assertEqual((self.states.read(60)[0], len(self.asked)), ([], 4))
        self.states.read(60)
        self.assertEqual(len(self.asked), 4, "uma casa sem aparelho nenhum também fica guardada")


class InTheHouse(unittest.TestCase):
    def setUp(self):
        self.house = copy.deepcopy(HOUSE)
        self.at = [1_800_000_000.0]  # uma data de verdade: um .zip não aceita nada antes de 1980
        self.ha = FakeServer({"/api/states": lambda h, c: (200, self.house), "/api/services": (200, [{"domain": "notify", "services": {"mobile_app_celular_da_ana": {}}}]), "/api/stt/stt.fala": lambda h, c: (400, {}) if h.command == "POST" else (200, ENGINE),
                              "/api/template": (200, ""), "/api/services/light/turn_on": self.turn_on, "/api/conversation/process": self.turn_on,
                              "/api/services/weather/get_forecasts": (200, {}), "/api/services/light/turn_off": (500, {})})
        self.addCleanup(self.ha.close)
        self.addCleanup(self.forget)
        for name, value in (("TOKEN", "t"), ("HA_API", self.ha.url + "/api")):
            p = mock.patch.object(S, name, value)
            p.start()
            self.addCleanup(p.stop)
        for p in (mock.patch("time.time", lambda: self.at[0]), mock.patch.object(S.STATES, "now", lambda: self.at[0]), mock.patch.object(S.HOME, "areas", lambda: {}),
                  mock.patch.object(S, "exposed_assist", lambda: None)):
            p.start()
            self.addCleanup(p.stop)
        self.speech = S.speech_text.Speech(self.ha.url + "/api", "t", lambda *a: None, states=S.STATES)
        self.forget()

    def forget(self):
        S.forget_ais()
        S._cached_people.update(t=0, v=None)
        S._phones_cache.update(t=0, v=None)
        S._board_cache.update(estados=None, ta=0.0, areas=None)

    def turn_on(self, h, c):
        self.house = [dict(s, state="on") if s["entity_id"] == "light.sala" else s for s in self.house]
        return 200, {}

    def asked(self):
        return len([r for r in self.ha.requests if r[1] == "/api/states"])

    def light(self):
        return next(s["state"] for s in S.board_states()[0] if s["entity_id"] == "light.sala")

    def test_the_same_screen_asks_once(self):
        self.assertEqual([p["nome"] for p in S.ha_people()], ["Ana"])
        self.assertEqual([x["nome"] for x in S.ha_ais()], ["IA azul"])
        self.assertEqual((self.speech.status("wav")["nome"], self.speech.status("ogg")["nome"]), ("Fala da casa",) * 2)
        self.assertEqual(len(S.board_states()[0]), 4)
        self.assertEqual(len(S.people_with_phone()), 1)
        self.assertEqual(self.asked(), 1, "eram cinco, um de cada parte")

    def test_each_part_keeps_the_age_it_always_accepted(self):
        S.ha_people(), S.ha_ais(), self.speech.status("wav"), S.people_with_phone()
        self.at[0] += 11
        S.board_states()
        self.assertEqual(self.asked(), 2, "o Quadro só aceita a de 10 segundos")
        self.at[0] += 48
        S.ha_people(), S.ha_ais(), S.people_with_phone()
        self.assertEqual(self.asked(), 2)
        self.house[0]["attributes"]["friendly_name"] = "Ana Maria"
        self.at[0] += 2  # 61 s da primeira, 50 s da do Quadro
        self.assertEqual((S.ha_people()[0]["nome"], self.asked()), ("Ana", 2), "a do Quadro serve")
        self.at[0] += 10
        self.assertEqual((S.ha_people()[0]["nome"], self.asked()), ("Ana Maria", 3), "e vale 60 segundos desde que ela veio, não desde que foi usada")
        self.at[0] += 200
        self.speech.status("wav")
        self.assertEqual(self.asked(), 3, "a fala para texto, 5 minutos")
        self.at[0] += 40  # 311 s da primeira, 240 s da das pessoas
        self.speech.status("wav")
        self.assertEqual(self.asked(), 3, "a das pessoas serve para ela")
        self.at[0] += 100
        self.speech.status("wav")
        self.assertEqual(self.asked(), 4)

    def test_after_a_command_the_kept_list_is_not_worth(self):
        for command in (("/services/light/turn_on", {"entity_id": "light.sala"}), ("/conversation/process", {"text": "liga a luz da sala"})):
            with self.subTest(command=command[0]):
                self.house = copy.deepcopy(HOUSE)
                S.STATES.forget()
                self.assertEqual(self.light(), "off")
                S.ha_post(*command)
                self.assertEqual(self.light(), "on", "no mesmo segundo")
        before = self.asked()
        S.ha_post("/services/weather/get_forecasts?return_response", {})
        self.light()
        self.assertEqual(self.asked(), before, "a previsão do tempo não mexe em nada")
        with self.assertRaises(OSError):
            S.ha_post("/services/light/turn_off", {})
        self.light()
        self.assertEqual(self.asked(), before + 1, "o que falhou pode ter sido feito")

    def test_who_needs_the_state_of_now(self):
        S.ha_people()
        S.people_with_phone(True)
        self.assertEqual(self.asked(), 2, "o Testar no meu celular pede agora")
        S.HOME.state("")
        self.assertEqual(self.asked(), 3, "e a ferramenta que lê a casa também")

    def test_check_again(self):
        S.ha_ais(), self.speech.status("wav")
        self.house = [s for s in self.house if s["entity_id"] not in ("ai_task.ia_azul", "stt.fala")]
        self.assertEqual((len(S.ha_ais()), self.speech.status("wav")["pronta"]), (1, True))
        S.forget_ais()
        self.assertEqual(S.ha_ais(), [])
        self.house = copy.deepcopy(HOUSE)
        self.assertTrue(self.speech.status("wav")["pronta"])
        self.speech.forget()
        self.assertEqual((self.speech.status("wav")["pronta"], self.asked()), (True, 3))
        # o motor que recusou o áudio: a lista dele é conferida de novo na próxima vez
        with self.assertRaises(S.speech_text.SpeechError):
            self.speech.text(bytes(32000), "wav")
        self.speech.status("wav")
        self.assertEqual(self.asked(), 4)

    def test_the_speech_waits_half_a_minute_after_a_request_that_took_long(self):
        def slow(h, c):
            self.at[0] += 14  # o Home Assistant reiniciando: demora e não responde
            return 502, {}
        self.ha.route_list["/api/states"] = slow
        self.assertTrue(self.speech.status("wav")["fora"])
        self.ha.route_list["/api/states"] = lambda h, c: (200, self.house)
        self.at[0] += 29
        self.assertTrue(self.speech.status("wav")["fora"], "ainda dentro dos 30 segundos, contados de quando ele desistiu")
        self.at[0] += 2
        self.assertTrue(self.speech.status("wav")["pronta"])

    def test_the_buttons_of_the_screen(self):
        ha_calls = {"/api/ia/verificar": mock.Mock(), "/api/fala/verificar": mock.Mock()}
        with mock.patch.object(S, "forget_ais", ha_calls["/api/ia/verificar"]), mock.patch.object(S.SPEECH, "forget", ha_calls["/api/fala/verificar"]), mock.patch.object(S, "TOKEN", ""):
            srv = S.ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
            self.addCleanup(srv.server_close)
            self.addCleanup(srv.shutdown)
            S.threading.Thread(target=srv.serve_forever, daemon=True).start()
            for route, call in ha_calls.items():
                st, _body = request_url(f"http://127.0.0.1:{srv.server_address[1]}{route}", "POST", {})
                self.assertEqual((st, call.call_count), (200, 1), route)

    def test_without_home_assistant(self):
        with mock.patch.object(S, "TOKEN", ""), mock.patch.object(S, "ha_get", side_effect=AssertionError("fora do Home Assistant, nada é pedido")):
            self.assertEqual([p["nome"] for p in S.ha_people()], ["Ana", "Beto"])
            self.assertTrue(S.ha_ais() and S.board_states()[0])
            self.assertEqual(S.people_with_phone(), [])
            self.assertFalse(S.speech_text.Speech("http://x/api", "", print, states=S.STATES).status()["pronta"])
        self.assertEqual(self.asked(), 0)


if __name__ == "__main__":
    unittest.main()
