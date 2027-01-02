"""Os quadros da Tela cheia (board/pages.py), os guardados da energia (board/energy.py) e a lista de rádios (integrations/radio_browser.py) no limite: o que cabe, o que é pedido de novo e o que não serve."""
import io
import json
import unittest
import unittest.mock as mock
import urllib.parse

from tests.base import import_server

import_server()
from board import energy as E  # noqa: E402
from board import pages as P  # noqa: E402
from board import settings as board_settings  # noqa: E402
from integrations import radio_browser as R  # noqa: E402

NOW = 1_800_000_000.0


def sensor(i, value, unit="W", name=None, **k):
    return {"entity_id": f"sensor.{i}", "state": str(value), "attributes": {"friendly_name": name or i, "unit_of_measurement": unit, **k}}


class ThePages(unittest.TestCase):
    def board(self, kind, states, **k):
        pages = P.board_pages(board_settings.clear({"ligado": True, "listas": [{"id": kind, "pronta": kind, "ligada": True}]}), states, **k)
        return [p for p in pages if p["id"] == kind]

    def test_the_power_of_now(self):
        """O total no alto e os sete maiores ligados: um aparelho de 1 W aparece, e o de 0 não."""
        one = lambda *watts: [sensor(f"s{n}", w, device_class="power") for n, w in enumerate(watts)]  # noqa: E731
        for watts, names in ((range(1, 11), ["Agora", "s9", "s8", "s7", "s6", "s5", "s4", "s3"]), ((1, 0, 0.5), ["Agora", "s0", "s2"])):
            (page,) = self.board("energia", one(*watts))
            self.assertEqual([x["nome"] for x in page["linhas"]], names)

    def test_the_weather(self):
        """O quadro Tempo leva o desenho quando há; sem ele, só as linhas; sem linhas, não aparece."""
        for rows, info, shown in (([{"nome": "Agora"}], {"un": "°C"}, [True]), ([{"nome": "Agora"}], None, [False]), ([], {"un": "°C"}, [])):
            with mock.patch.object(P.house, "time_rows", lambda *a, r=rows, **k: r), mock.patch.object(P.house, "weather_info", lambda *a, i=info, **k: i):
                self.assertEqual(["tempo" in p for p in self.board("tempo", [])], shown)

    def test_what_fits_in_the_full_screen(self):
        """A lista do tamanho da tela fica numa página só; com uma linha a mais, vira duas."""
        page = lambda n, **k: {"id": "x", "titulo": "Casa", "linhas": [{"nome": str(i), **k} for i in range(n)]}  # noqa: E731
        for p, titles in ((page(P.PER_PAGE), ["Casa"]), (page(P.PER_PAGE + 1), ["Casa (1 de 2)", "Casa (2 de 2)"]), (page(P.FLIGHTS_A_PAGE, voo=1), ["Casa"]), (page(P.FLIGHTS_A_PAGE + 1, voo=1), ["Casa (1 de 2)", "Casa (2 de 2)"])):
            self.assertEqual([x["titulo"] for x in P.for_screen([p])], titles)

    def test_the_bars(self):
        """Zero e meio são números como os outros; um negativo tira as barras."""
        for values, bars in (((0, 5), [0, 5]), ((0.5, 5), [0.5, 5]), ((-1, 5), [None, None])):
            rows = [{}, {}]
            P._bars(rows, [sensor("a", values[0]), sensor("b", values[1])])
            self.assertEqual([x.get("n") for x in rows], bars)

    def test_the_sensor_by_its_name(self):
        """O nome igual vale mais que os parecidos; com dois iguais, pede o id."""
        states = [sensor("a", 1, name="Sala"), sensor("b", 1, name="Sala de estar")]
        self.assertEqual([P.find_sensor(v, states) for v in ("sala", "sensor.b", "estar")], ["sensor.a", "sensor.b", "sensor.b"])
        for states in ([*states, sensor("c", 1, name="Sala")], []):
            self.assertRaises(ValueError, P.find_sensor, "sala", states)


class TheKept(unittest.TestCase):
    def setUp(self):
        self.now, self.asked = NOW, []
        for target, name, value in ((E.time, "time", lambda: self.now), (E.settings, "TOKEN", "x"), (E.settings, "log", lambda *a: None), (E, "_energy_cache", {"t": 0.0, "v": None}), (E, "_energy_month_cache", {"t": 0.0, "v": None}),
                                    (E, "_solar_cache", {"t": 0.0, "v": None}), (E, "_consumption_caches", {"energy": {"t": 0.0, "v": None}}), (E.ws_ha, "ask", self.ask)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.says = {}

    def ask(self, url, token, body, **k):
        self.asked.append(body["type"])
        if isinstance(self.says, Exception):
            raise self.says
        return self.says

    def again(self, f, seconds):
        """(o que veio logo antes e depois do prazo, quantas vezes pediu): dentro dele, nenhuma."""
        first = f()
        self.now += seconds - 1
        self.assertEqual((f(), len(self.asked)), (first, 1))
        self.now += 2
        f()
        self.assertEqual(len(self.asked), 2)
        return first

    def test_the_devices_of_the_energy(self):
        self.says = {"device_consumption": [{"stat_consumption": "sensor.a", "stat_rate": "sensor.b"}]}
        self.assertEqual(self.again(E.energy_prefs, 300), (self.says, {}))

    def test_the_month(self):
        """Meio kWh aparece, e zero não; o preço só quando o GerencIA diz."""
        meters = [sensor(i, 1, "kWh", device_class="energy", state_class="total_increasing") for i in "abc"]
        self.says = {"sensor.a": [{"change": 0.5}], "sensor.b": [{"change": 2}, {"change": None}, 5], "sensor.c": [{"change": 0}]}
        with mock.patch.object(E.config, "kwh_from_gerencia", lambda: 2):
            got = self.again(lambda: E.energy_board_month(meters), E.feeds.EXTRAS_BOARD_SEC)
        self.assertEqual([(x["nome"], x["mes"], x["reais"]) for x in got], [("b", 2, 4), ("a", 0.5, 1)])

    def test_the_sun(self):
        """O de hoje, guardado dez minutos; com a casa fora do ar, vale o de antes; sem painel, nada."""
        self.says = {"s": [{"change": 3.5}]}
        with mock.patch.object(E, "energy_prefs", lambda: ({}, {})), mock.patch.object(E.house, "solar_sources", lambda prefs: self.sources):
            self.sources = (["s"], [], [])
            self.assertEqual(self.again(E.solar_board, E.feeds.EXTRAS_BOARD_SEC), {"gerado": 3.5, "un": "kWh"})
            self.now += 9999
            self.says = OSError("fora do ar")
            self.assertEqual(E.solar_board(), {"gerado": 3.5, "un": "kWh"})
            self.sources = ([], [], [])
            self.assertEqual([E.solar_board(), E.solar_board()], [None, None])
            self.assertEqual(E._solar_cache["v"], {})

    def test_today(self):
        """O de hoje também vale dez minutos; o que não veio deixa o de antes, ou nada."""
        home = mock.Mock(energy_day=mock.Mock(side_effect=[OSError("x"), [1], OSError("x"), [2]]))
        with mock.patch.object(E.app_tools, "HOME", home):
            for passed, shown, times in ((0, [], 1), (E.feeds.EXTRAS_BOARD_SEC - 1, [], 1), (1, [1], 2), (E.feeds.EXTRAS_BOARD_SEC, [1], 3), (E.feeds.EXTRAS_BOARD_SEC, [2], 4)):
                self.now += passed
                self.assertEqual((E.energy_board_today(), home.energy_day.call_count), (shown, times))
        for token, dev, sample in (("", True, True), ("", False, False), ("x", True, False)):
            home = mock.Mock(energy_day=lambda dc: [])
            with mock.patch.object(E.settings, "TOKEN", token), mock.patch.object(E.settings, "DEV", dev), mock.patch.object(E.app_tools, "HOME", home), mock.patch.object(E, "_consumption_caches", {"energy": {"t": 0.0, "v": None}}):
                self.assertEqual(E.energy_board_today() == E.ENERGY_BOARD_TODAY_SAMPLE, sample)


def radio(n=0, **k):
    return {"stationuuid": f"00000000-0000-0000-0000-{n:012d}", "name": "Rádio Exemplo", "url": "http://radio.exemplo/a", **k}


class TheRadios(unittest.TestCase):
    def setUp(self):
        self.now, self.asked, self.answer = NOW, [], []
        self.r = R.RadioBrowser(lambda: "http://lista.exemplo", "CorrerIA/1", lambda *a: None, now=lambda: self.now)
        p = mock.patch.object(R.internet, "open_", self.open)
        p.start()
        self.addCleanup(p.stop)

    def open(self, request, timeout):
        self.asked.append(request.full_url)
        a = self.answer(request.full_url) if callable(self.answer) else self.answer
        return io.BytesIO(a if isinstance(a, bytes) else json.dumps(a).encode())

    def test_a_station(self):
        """O endereço que toca de verdade vale mais que o cadastrado; o que falta fica vazio, e o número absurdo também."""
        for k, field, value in (({"url_resolved": "http://radio.exemplo/b"}, "url", "http://radio.exemplo/b"), ({}, "url", "http://radio.exemplo/a"), ({"countrycode": "BR"}, "country", "BR"), ({"countrycode": None}, "country", ""),
                                ({"hls": 1}, "hls", True), ({"hls": 0}, "hls", False), ({"bitrate": 1}, "bitrate", 1), ({"bitrate": 128}, "bitrate", 128), ({"bitrate": 0}, "bitrate", 0), ({"bitrate": 99999}, "bitrate", 0)):
            self.assertEqual(R.station(radio(**k))[field], value, k)

    def test_an_address_that_plays(self):
        base = "http://radio.exemplo"
        for url, plays in ((base + ":1/a", True), (base + ":0/a", False), (base + "/" + "a" * (999 - len(base)), True), (base + "/" + "a" * (1000 - len(base)), False), ("ftp://radio.exemplo", False), ("http://ana@radio.exemplo", False)):
            self.assertEqual(R.is_stream(url), plays, (url[:40], len(url)))

    def test_the_biggest_answer(self):
        """Quatro megabytes inteiros ainda são lidos; com um byte a mais, não."""
        text = lambda n: b'"' + b"a" * (n - 2) + b'"'  # noqa: E731
        self.answer = text(4 * 1024 * 1024)
        self.assertEqual(len(self.r._get("http://lista.exemplo")), 4 * 1024 * 1024 - 2)
        self.answer = text(4 * 1024 * 1024 + 1)
        self.assertRaises(ValueError, self.r._get, "http://lista.exemplo")

    def test_the_servers_last_an_hour(self):
        self.answer = [{"name": "a1.api.radio-browser.info"}, {"name": "golpe.exemplo"}, 5]
        for passed, times in ((0, 1), (R.SERVERS_LAST - 1, 1), (2, 2)):
            self.now += passed
            self.assertEqual((self.r.servers(), len(self.asked)), (["https://a1.api.radio-browser.info"], times))

    def test_what_it_looks_for(self):
        """O gênero vai em minúsculas, como a lista o guarda; o nome e a cidade, como a pessoa escreveu. Duas letras já bastam."""
        self.r.servers = lambda: ["http://lista.exemplo"]
        self.r.search("FM")
        asked = [dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(u).query)) for u in self.asked]
        self.assertEqual({(k, q[k]) for q in asked for k in ("name", "state", "tag") if k in q}, {("name", "FM"), ("state", "FM"), ("tag", "fm")})
        self.assertRaises(R.RadioError, self.r.search, "F")


if __name__ == "__main__":
    unittest.main()
