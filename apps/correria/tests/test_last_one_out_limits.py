"""O Saiu e esqueceu ligado (services/last_one_out.py) no minuto certo: quanto espera para avisar, por quanto tempo tenta, quando desiste, a chuva que vem depois e o botão que ainda vale. A casa é de mentira."""
import os
import unittest
import unittest.mock as mock
from datetime import datetime, timedelta

from services import last_one_out as L
from tests.base import temp_folder

NOW = datetime(2026, 12, 25, 10, 0)
CHOSEN = {"saiu_aviso": True, "saiu_conta": ["luzes", "aberturas", "tv", "chuva"], "saiu_fora": [], "saiu_para": ["person.ana"]}


def state(i, value="on", **k):
    return {"entity_id": i, "state": value, "attributes": {"friendly_name": i.split(".")[1].capitalize(), **k}}


class TheWords(unittest.TestCase):
    def test_what_plays(self):
        """Uma caixa de som conta quando toca; a TV, também ligada ou pausada."""
        rows = [state("media_player.a", "paused"), state("media_player.b", "playing"), state("media_player.c", "paused", device_class="tv"), state("media_player.d", "on", device_class="tv"), state("media_player.e", "off", device_class="tv")]
        self.assertEqual([x["id"][-1] for x in L.things(rows, ["tv"])], ["b", "c", "d"])

    def test_how_many(self):
        """Três pelo nome; do quarto em diante, a conta."""
        lights = [{"id": f"light.{n}", "tipo": "luzes", "nome": f"Luz {n}", "como": "acesa", "dc": ""} for n in "abcd"]
        self.assertEqual(L.stayed(lights[:3]).count("luz"), 3)
        self.assertEqual(L.stayed(lights), "Ficaram 4 luzes acesas.")

    def rain(self, hours=(), days=()):
        row = lambda when, **k: {"datetime": when.isoformat(), **k}  # noqa: E731
        with mock.patch.object(L.house, "time_of", lambda states: {"state": "sunny"}):
            return L.rain([], [row(NOW + timedelta(hours=h), **k) for h, k in hours], [row(NOW + timedelta(days=d), **k) for d, k in days], NOW)

    def test_the_rain(self):
        """A partir de 50%; na hora de agora é «daqui a pouco»; sem a previsão por hora, só se for hoje."""
        for chance, says in ((49, ""), (50, "Vai chover às 15h"), (100, "Vai chover às 15h")):
            self.assertEqual(self.rain([(5, {"precipitation_probability": chance})]), says)
        self.assertEqual([self.rain([(h, {"condition": "rainy"})]) for h in (-1, -0.5, 0, 1, 12, 13)], ["", "Vai chover daqui a pouco", "Vai chover daqui a pouco", "Vai chover às 11h", "Vai chover às 22h", ""])
        self.assertEqual([self.rain(days=[(d, {"condition": "rainy"}), (2, {"condition": "sunny"})]) for d in (0, 1)], ["Vai chover hoje", ""])


class TheWait(unittest.TestCase):
    def setUp(self):
        self.seconds, self.now, self.home, self.sent, self.accepts, self.states = 0, NOW, True, [], True, [state("light.sala"), state("binary_sensor.janela", device_class="window")]
        self.forecast, self.asked = ([], []), 0
        self.o = L.LastOneOut(os.path.join(temp_folder(self), "saiu.json"), options=lambda: CHOSEN, folks=lambda: [["Ana", "home" if self.home else "not_home", 1]], states=self.read, forecast=lambda states: self.forecast,
                              people_list=lambda: [{"id": "person.ana", "nome": "Ana", "usuario": "u1", "celulares": ["mobile_app_ana"]}], do_send=lambda phone, body: self.sent.append(body) or self.accepts, delete=lambda lights: None,
                              listen=lambda *a: None, url=lambda: "", log=lambda *a: None, clock=lambda: self.seconds, now=lambda: self.now, snooze=lambda s: None)
        self.o._listening = lambda limit=8: True

    def read(self):
        self.asked += 1
        return self.states

    def at(self, seconds):
        """A volta deste segundo; quantos avisos saíram até aqui."""
        self.seconds, self.now = seconds, NOW + timedelta(seconds=seconds)
        self.o.back()
        return len(self.sent)

    def leave(self):
        self.at(0)
        self.home = False
        self.at(60)

    def test_five_minutes_after(self):
        """Avisa cinco minutos depois de a casa esvaziar, uma vez só."""
        self.leave()
        self.assertEqual([self.at(60 + s) for s in (299, 300, 360, 3600)], [0, 1, 1, 1])

    def test_how_long_it_tries(self):
        """O aviso que o Home Assistant não aceita tenta até meia hora depois da saída, e para."""
        self.leave()
        self.accepts = False
        tries = [self.at(60 + s) for s in (300, 1799, 1800, 1860, 4000)]
        self.assertEqual(tries, [1, 2, 3, 3, 3])

    def test_when_someone_is_back(self):
        """Quem volta tem cinco minutos em casa até o aviso sair do celular."""
        self.leave()
        self.at(360)
        self.home = True
        self.o._finished = mock.Mock()
        for passed, over in ((0, 0), (299, 0), (300, 1)):
            self.at(400 + passed)
            self.assertEqual(self.o._finished.call_count, over, passed)

    def test_the_rain_that_came_later(self):
        """Com a casa vazia, olha a previsão de meia em meia hora, e avisa quando ela passa a dizer que chove."""
        self.states = [self.states[1], state("weather.casa", "sunny")]
        self.leave()
        self.at(360)
        before = self.asked
        for passed, looks in ((1799, 0), (1800, 1), (1860, 1), (3600, 2)):
            self.at(360 + passed)
            self.assertEqual(self.asked - before, looks, passed)
        self.forecast = ([{"datetime": (NOW + timedelta(hours=3)).isoformat(), "condition": "rainy"}], [])
        n = len(self.sent)
        self.assertEqual(self.at(360 + 5400), n + 1)

    def test_how_long_the_button_works(self):
        """O botão de apagar vale por doze horas."""
        self.leave()
        self.at(360)
        self.assertEqual(self.o.data()["aviso"]["ate"] - self.now.timestamp(), 12 * 3600)
        for hours, works in ((11.9, True), (12.1, False)):
            self.now = NOW + timedelta(seconds=360, hours=hours)
            self.assertEqual(self.o._is_open() is not None, works, hours)

    def test_who_listens(self):
        """Um fio só escutando o toque; se ele morreu, sobe outro."""
        del self.o._listening
        self.o.is_ready.set()
        for alive, starts in ((True, 0), (False, 1)):
            self.o.row = mock.Mock(is_alive=lambda a=alive: a)
            with mock.patch.object(L.threading, "Thread") as thread:
                self.o._listening(0)
            self.assertEqual(thread.call_count, starts, alive)


if __name__ == "__main__":
    unittest.main()
