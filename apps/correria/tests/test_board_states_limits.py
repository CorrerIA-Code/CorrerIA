"""O que os quadros guardam por um tempo, no limite: as áreas, o que está exposto ao Assist, a previsão do tempo, e a tradução da foto da NASA. Casa inventada."""
import unittest
import unittest.mock as mock
from datetime import date, datetime, timedelta

from tests.base import import_server
import_server()
from board import nasa, states as B  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.time = [100_000.0]
        self.swap(B.settings, "TOKEN", "inventado")
        self.swap(B, "time", mock.Mock(time=lambda: self.time[0]))

    def swap(self, where, name, new):
        p = mock.patch.object(where, name, new)
        p.start()
        self.addCleanup(p.stop)


class TheCopies(Base):
    def test_the_areas_for_five_minutes(self):
        asked = []
        self.swap(B, "_board_cache", {"estados": None, "ta": 0.0, "areas": None})
        self.swap(B.home_assistant, "STATES", mock.Mock(read=lambda age: ([{"entity_id": "light.sala"}, 5], 0)))
        self.swap(B.app_tools, "HOME", mock.Mock(areas=lambda: asked.append(1) or {"light.sala": "Sala"}))
        for after, times in ((0, 1), (1, 1), (300, 1), (301, 2)):
            self.time[0] = 100_000.0 + after
            self.assertEqual(B.board_states(), ([{"entity_id": "light.sala"}], {"light.sala": "Sala"}))
            self.assertEqual(len(asked), times, after)

    def test_what_is_exposed_for_one_minute(self):
        """O que a pessoa tira do Assist deixa de ser lido em até um minuto."""
        asked, exposed = [], {"light.sala": {"conversation": True}, "light.cofre": {"conversation": False}}
        self.swap(B, "_exposed_cache", {"t": 99_999.0, "v": None})
        self.swap(B.ws_ha, "ask", lambda *a: asked.append(1) or {"exposed_entities": exposed})
        for after, times in ((0, 1), (59, 1), (60, 2)):
            self.time[0] = 100_000.0 + after
            self.assertEqual((B.exposed_assist(), len(asked)), (frozenset(["light.sala"]), times))

    def test_the_forecast_for_fifteen_minutes(self):
        asked, days = [], [{"condition": "rainy"}]
        est = [{"entity_id": "weather.casa", "state": "sunny", "attributes": {}}]
        self.swap(B, "_weather_cache", {"t": 0.0, "id": "", "v": []})
        self.swap(B.home_assistant, "ha_post", lambda *a, **k: asked.append(1) or {"service_response": {"weather.casa": {"forecast": days}}})
        for after, times in ((0, 1), (899, 1), (900, 2)):
            self.time[0] = 100_000.0 + after
            self.assertEqual((B.weather_forecast(est), len(asked)), (days, times))

    def test_by_the_hour_or_by_the_day(self):
        """Por hora só quando a integração do tempo diz que tem."""
        self.swap(B, "weather_forecast", lambda est: ["dia"])
        self.swap(B.home_assistant, "ha_post", lambda *a, **k: {"service_response": {"weather.casa": {"forecast": ["hora"]}}})
        for features, got in ((1, ([], ["dia"])), (2, (["hora"], [])), (3, (["hora"], [])), (None, ([], ["dia"]))):
            self.assertEqual(B.rain_forecast([{"entity_id": "weather.casa", "state": "sunny", "attributes": {"supported_features": features}}]), got)

    def test_the_example_starts_today(self):
        now = datetime.now().date()
        days = [date.fromisoformat(d["datetime"][:10]) for d in B.sample_weather_forecast()]
        self.assertEqual([d - days[0] for d in days], [timedelta(days=n) for n in range(5)])
        self.assertIn(days[0] - now, (timedelta(0), timedelta(days=1)))


class ThePhotoOfNasa(Base):
    def ask(self, who, said):
        """O que a IA disse, e o que ficou no Uso da IA."""
        clock, kept = iter((100.0, 104.0)), []
        self.swap(nasa, "time", mock.Mock(time=lambda: next(clock)))
        self.swap(nasa.settings, "log", lambda *a: None)
        self.swap(nasa.answer, "who_answers", lambda c: who)
        self.swap(nasa.providers, "record_direct", lambda *a: kept.append(a))
        self.swap(nasa.home_assistant, "count_usage", lambda *a, ia="": kept.append(a))
        self.swap(nasa.home_assistant, "ai_name", lambda c: "IA da casa")
        self.swap(nasa.provider_apis, "generate", mock.Mock(side_effect=[said]))
        self.swap(nasa.home_assistant, "ha_post", mock.Mock(side_effect=[said]))
        return nasa._ask({"gemini_modelo": "modelo-a", "gemini_chave": "inventada", "ia_entidade": ""}, "texto"), kept[0]

    def test_the_usage(self):
        """Quanto levou, e o modelo que respondeu ou que falhou."""
        error = nasa.provider_apis.ProviderError
        said, kept = self.ask("gemini", ("Saturno", {"entrada": 1}, "modelo-b"))
        self.assertEqual((said, kept[1], kept[3]), ("Saturno", "modelo-b", 4))
        broken = error("caiu", "500")
        broken.usage = {"modelo": "modelo-c"}
        said, kept = self.ask("gemini", broken)
        self.assertEqual((said, kept[1], kept[2], kept[3]), ("", "modelo-c", {"modelo": "modelo-c"}, 4))
        said, kept = self.ask("gemini", ValueError("torto"))
        self.assertEqual((said, kept[1], kept[3]), ("", "modelo-a", 4))
        said, kept = self.ask("ha", {"service_response": {"data": "Saturno"}})
        self.assertEqual((said, kept[3]), ("Saturno", 4))
        said, kept = self.ask("ha", OSError("fora"))
        self.assertEqual((said, kept[3]), ("", 4))
