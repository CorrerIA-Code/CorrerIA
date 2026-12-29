"""A qualidade do ar (air_quality.py): o índice com a palavra, a leitura guardada, o que acontece sem resposta, e onde ela aparece (o Tempo dos
Quadros, a casa_tempo e o cartão). A Open-Meteo é de mentira."""
import json
import unittest
import unittest.mock as mock
import urllib.parse

from integrations import air_quality as A
from integrations import house_assist
from board import house
from tests import test_server as TS
from tests.base import ServidorFalso

S = TS.S
HOME = {"entity_id": "zone.home", "state": "1", "attributes": {"latitude": -23.55123, "longitude": -46.63987}}
WEATHER = {"entity_id": "weather.casa", "state": "sunny", "attributes": {"temperature": 25, "temperature_unit": "°C"}}


def answer(index):
    # O formato da resposta de verdade (29/12/2026), com o lugar trocado
    return {"latitude": -23.6, "longitude": -46.6, "utc_offset_seconds": -10800, "timezone": "America/Sao_Paulo",
            "current_units": {"time": "iso8601", "interval": "seconds", "us_aqi": "USAQI"}, "current": {"time": "2026-12-29T09:00", "interval": 3600, "us_aqi": index}}


class AirQuality(unittest.TestCase):
    def setUp(self):
        self.reply, self.logs, self.on = (200, answer(61)), [], True
        self.server = ServidorFalso({"/v1/air-quality": lambda h, body: self.reply})
        self.addCleanup(self.server.fechar)
        p = mock.patch.object(A, "API", self.server.url)
        p.start()
        self.addCleanup(p.stop)

    @property
    def asked(self):
        return [path for _, path, _, _ in self.server.pedidos]

    def make(self, home=HOME):
        def get(path):
            if isinstance(home, Exception):
                raise home
            return home
        return A.AirQuality(get, lambda: self.on, lambda *a: self.logs.append(" ".join(map(str, a))))

    def test_words_and_what_to_avoid(self):
        self.assertEqual([A.describe(n)["palavra"] for n in (0, 50, 51, 100, 101, 150.4, 151, 200, 201, 300, 301, 999)],
                         ["Boa", "Boa", "Moderada", "Moderada", *["Ruim para quem é sensível"] * 2, "Ruim", "Ruim", "Muito ruim", "Muito ruim", "Péssima", "Péssima"])
        self.assertEqual([bool(A.describe(n)["evitar"]) for n in (20, 80, 120, 180, 250, 400)], [False, False, True, True, True, True], "só diz o que evitar quando está ruim")
        self.assertEqual(A.text(A.describe(61)), "Moderada (índice 61).")

    def test_reads_once_and_sends_only_the_rounded_place(self):
        air = self.make()
        self.assertEqual(air.now(wait=True)["indice"], 61)
        self.assertEqual(air.now(wait=True)["palavra"], "Moderada")
        self.assertEqual(len(self.asked), 1, "guardada por uma hora")
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.asked[0]).query)
        self.assertEqual(q, {"latitude": ["-23.55"], "longitude": ["-46.64"], "current": ["us_aqi"], "timezone": ["auto"]})

    def test_the_screen_never_waits(self):
        air = self.make()
        self.assertIsNone(air.now())
        air.thread.join(5)
        self.assertEqual(air.now()["indice"], 61)

    def test_silent_limit_and_wrong_format_keep_the_last_reading(self):
        air = self.make()
        air.now(wait=True)
        for reply, says in (((500, {}), A.SILENT), ((429, {}), A.LIMIT), ((200, {"error": True}), A.SILENT), ((200, answer(None)), A.SILENT)):
            with self.subTest(says=says):
                self.reply, air.tried_at = reply, 0.0
                self.assertEqual(air.now(wait=True)["indice"], 61, "a de antes continua")
                self.assertEqual(air.card()["erro"], says)
        air.air_at -= A.KEEPS
        self.assertIsNone(air.now(wait=True), "depois de 3 horas, não vale mais")
        self.assertNotIn("-23", " ".join(self.logs), "o lugar da casa nunca vai para o registro")

    def test_without_the_place_or_turned_off(self):
        for home in (OSError("fora"), {}, {"attributes": {"latitude": None}}):
            air = self.make(home)
            self.assertIsNone(air.now(wait=True))
            self.assertEqual(air.card(), {"on": True, "agora": None, "erro": A.NO_PLACE})
        self.on, air = False, self.make()
        self.assertEqual((air.now(wait=True), air.card(), self.asked), (None, {"on": False, "agora": None, "erro": ""}, []), "desligada, não pergunta nada")

    def test_in_the_board(self):
        bad = A.describe(180)
        self.assertEqual(house.tempo_info([WEATHER], ar=bad)["ar"], bad)
        self.assertNotIn("ar", house.tempo_info([WEATHER]))
        self.assertIn({"nome": "Qualidade do ar", "valor": "Ruim (índice 180). Evite exercício ao ar livre e deixe as janelas fechadas."}, house.linhas_tempo([WEATHER], ar=bad))

    def test_in_the_tool(self):
        def tool(states, air):
            return house_assist.Casa(lambda p: states, lambda p, b: {}, lambda *a: None, ar=lambda: air).usar("tempo", {})
        self.assertIn("Qualidade do ar: Moderada (índice 61).", tool([WEATHER], A.describe(61)))
        self.assertNotIn("Qualidade do ar", tool([WEATHER], None))
        self.assertEqual(tool([], A.describe(20)), "Qualidade do ar: Boa (índice 20).", "sem a previsão, só o ar")
        with self.assertRaises(house_assist.ErroCasa):
            tool([], None)


class AirQualityOption(TS.Base):
    def test_starts_off_and_turns_on(self):
        self.assertFalse(S.ler_config()["air_on"], "desligada de início")
        with mock.patch.object(S, "AIR", A.AirQuality(lambda p: HOME, lambda: S.ler_config()["air_on"], lambda *a: None, simulated=True)):
            self.assertEqual(S.estado()["air"], {"on": False, "agora": None, "erro": ""})
            S.salvar_config({"air_on": True})
            self.assertEqual(S.estado()["air"]["agora"]["palavra"], "Moderada", "o cartão já abre com o resultado")
            with self.assertRaises(ValueError):
                S.salvar_config({"air_on": "sim"})
            S.salvar_config({"air_on": False})
            self.assertEqual(S.estado()["air"], {"on": False, "agora": None, "erro": ""})


del TS  # os testes dela rodam lá
