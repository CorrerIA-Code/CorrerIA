"""A casa perguntada à IA, no limite: a conta de tempo ligado e de energia na virada do dia, a lista do tamanho exato, a cor da luz na divisa e cada visão pronta. Casa inventada."""
import unittest
from datetime import date, datetime, timedelta, timezone

from integrations import house_assist as H

BRT = timezone(timedelta(hours=-3))
NOW = datetime(2026, 11, 8, 9, 30, tzinfo=BRT)
MIDNIGHT = datetime(2026, 11, 7, tzinfo=BRT)
NEXT = MIDNIGHT + timedelta(days=1)


def thing(eid, state, name=None, **a):
    return {"entity_id": eid, "state": state, "attributes": {**({"friendly_name": name} if name else {}), **a}}


def home(states, **more):
    return H.Home(lambda full_path: states, lambda full_path, body: {}, lambda *a: None, **more)


def at(hour, minute=0, day=MIDNIGHT):
    return day + timedelta(hours=hour, minutes=minute)


class OneDay(unittest.TestCase):
    def row(self, s, *pts):
        return H.day_row(s, list(pts), MIDNIGHT, NEXT, "ontem")

    def test_how_long_it_was_on(self):
        """A que ficou ligada até o fim do dia conta até a meia-noite; a que já estava ligada não conta como uma vez a mais."""
        lamp = thing("light.sala", "on", "Luz da sala")
        self.assertIn(": 1 vez, 1 h 00 min ao todo.", self.row(lamp, (at(0), "off"), (at(8), "on"), (at(9), "off")))
        self.assertIn(": 1 vez, 59 min ao todo.", self.row(lamp, (at(0), "off"), (at(8), "on"), (at(8, 59), "off")))
        self.assertIn(": 1 vez, 2 h 30 min ao todo.", self.row(lamp, (at(0), "off"), (at(21, 30), "on")))
        self.assertIn(": 1 vez, 3 h 00 min ao todo.", self.row(lamp, (at(-5), "on"), (at(1), "off"), (at(22), "on")))
        self.assertIn(": nenhuma vez.", self.row(lamp, (at(0), "off")))

    def test_the_sensor_and_the_gate(self):
        """O sensor de movimento conta o ligado; o portão, o aberto."""
        self.assertIn(": 1 vez, 5 min ao todo.", self.row(thing("binary_sensor.sala", "off", "Movimento", device_class="motion"), (at(0), "off"), (at(8), "on"), (at(8, 5), "off")))
        self.assertIn(": 1 vez, 5 min ao todo.", self.row(thing("cover.portao", "closed", "Portão", device_class="gate"), (at(0), "closed"), (at(8), "open"), (at(8, 5), "closed")))

    def test_the_last_twelve_changes(self):
        for s, a, b in ((thing("light.sala", "on", "Luz"), "on", "off"), (thing("sensor.fase", "x", "Fase"), "lavar", "secar")):
            pts = [(at(n), a if n % 2 else b) for n in range(13)]
            self.assertNotIn("12 últimas", self.row(s, *pts[:12]))
            self.assertTrue(self.row(s, *pts).endswith("(as 12 últimas mudanças)"))

    def test_the_mean_by_the_time_of_each_value(self):
        """20° por 6 horas e 26° por 18: a média é 24,5°, e não 23°."""
        warm = thing("sensor.t", "26", "Quarto", unit_of_measurement="°C", device_class="temperature")
        self.assertEqual(self.row(warm, (at(0), "20"), (at(6), "26")), "- Quarto, ontem: mínima 20 °C às 00:00, máxima 26 °C às 06:00, média 24,5 °C; por último, 26 °C.")
        self.assertIn("média 25 °C", self.row(warm, (NEXT, "20"), (NEXT, "30")), "sem duração, a média simples")

    def test_numbers_or_words(self):
        """É um sensor de número quando ao menos metade das leituras é número, e só com a unidade."""
        half = thing("sensor.t", "20", "Quarto", unit_of_measurement="°C")
        self.assertIn("mínima", self.row(half, (at(0), "20"), (at(1), "fora"), (at(2), "21"), (at(3), "fora")))
        self.assertNotIn("mínima", self.row(half, (at(0), "20"), (at(1), "a"), (at(2), "21"), (at(3), "b"), (at(4), "c"), (at(5), "d")))
        self.assertNotIn("mínima", self.row(thing("sensor.fase", "2", "Fase"), (at(0), "1"), (at(1), "2")))

    def test_only_a_meter_adds_up(self):
        """O medidor que soma dá o que andou; o de energia que só mede agora, a mínima e a máxima."""
        pts = (at(0), "5"), (at(1), "8"), (at(2), "8"), (at(3), "1"), (at(4), "2")
        meter = {"unit_of_measurement": "kWh", "device_class": "energy"}
        self.assertEqual(self.row(thing("sensor.e", "2", "Tomada", state_class="total_increasing", **meter), *pts), "- Tomada: 4,00 kWh ontem.")
        self.assertIn("mínima 1 kWh", self.row(thing("sensor.e", "2", "Tomada", state_class="measurement", **meter), *pts))
        self.assertIn("mínima 1 L", self.row(thing("sensor.e", "2", "Água", state_class="total_increasing", unit_of_measurement="L", device_class="water"), *pts))

    def test_the_reading_of_midnight_is_of_today(self):
        """10 às 23h, 12 à meia-noite e 13 depois: hoje andou 3, e ontem não dá para saber."""
        self.assertEqual(H.day_and_before([(at(-1), "10"), (at(0), "12"), (at(10), "13")], MIDNIGHT), (3, None))
        self.assertEqual(H.day_and_before([(at(-3), "6"), (at(-1), "10"), (at(0), "12")], MIDNIGHT), (2, 4))


class History(unittest.TestCase):
    def setUp(self):
        self.states, self.points = [], {}

    def get(self, full_path):
        return self.states if full_path == "/states" else [[{"entity_id": k, "state": s, "last_changed": t.isoformat()} for t, s in v] for k, v in self.points.items()]

    def log(self, *a, **k):
        return H.Home(self.get, lambda *x: {}, lambda *x: None, kwh_price=lambda: 1).history_log(*a, now=NOW, **k)

    def test_the_days_that_open(self):
        self.states, self.points = [thing("light.sala", "on", "Luz da sala")], {"light.sala": [(at(6, 0, NEXT), "on")]}
        self.assertIn("Luz da sala, hoje: ", self.log("luz", "2026-11-08"))
        self.assertIn("Luz da sala, 09/10/2026", self.log("luz", "2026-10-09"), "30 dias atrás")
        for bad in ("2026-10-08", "2026-11-09"):
            with self.assertRaisesRegex(H.HomeError, "até 30 dias atrás"):
                self.log("luz", bad)

    def test_how_many_things(self):
        """Até três, o dia de cada uma; de quatro em diante, pergunta qual, com os nomes das 12 primeiras."""
        lamps = [thing(f"light.l{n:02d}", "on", f"Luz {n:02d}") for n in range(13)]
        self.states = lamps[:3]
        self.assertEqual(len(self.log("luz").splitlines()), 3)
        for many, says, end in ((4, "4 coisas com “luz”: diga qual. Luz 00; Luz 01; Luz 02; Luz 03.", "."), (12, "12 coisas", "Luz 11."), (13, "13 coisas", "Luz 11…")):
            self.states = lamps[:many]
            text = self.log("luz")
            self.assertTrue(text.startswith(says) and text.endswith(end), text)

    def test_the_words_of_the_search(self):
        self.states = [thing("light.abajur", "on", "Abajur quarto"), thing("media_player.sala", "on", "TV sala"), thing("light.sala", "on", "Luz sala")]
        found = lambda q: [r.split(":")[0].split(",")[0][2:] for r in self.log(q).splitlines()]  # noqa: E731
        self.assertEqual([found(q) for q in ("abajur do quarto", "sala 2 tv", "tv")], [["Abajur quarto"], ["TV sala"], ["TV sala"]])

    def test_the_unit_of_the_meter(self):
        meter = {"device_class": "energy", "state_class": "total_increasing"}
        self.states = [thing("sensor.a", "9", "Forno", unit_of_measurement="Wh", **meter), thing("sensor.b", "9", "Ferro", **meter)]
        self.points = {"sensor.a": [(at(0), "1"), (at(3), "901")], "sensor.b": [(at(0), "1"), (at(3), "3")]}
        rows = self.log(day="ontem", kind="energia").splitlines()
        self.assertEqual({r[:r.index(" (")] for r in rows[1:3]}, {"- Forno: 900,00 Wh", "- Ferro: 2,00 kWh"})

    def test_a_row_without_the_name_at_the_start(self):
        rows = [[5, {"state": "1", "last_changed": at(0).isoformat()}, {"entity_id": "light.sala", "state": "on", "last_changed": at(1).isoformat()}], 7, []]
        got = H.Home(lambda p: rows, None, None)._date_range(MIDNIGHT, NEXT, ["light.sala"])
        self.assertEqual(got, {"light.sala": [(at(0), "1"), (at(1), "on")]})


class TheHome(unittest.TestCase):
    def test_what_was_done(self):
        """Só o nome do que ligou; a área que vem junto não é uma coisa."""
        answer = {"response": {"response_type": "action_done", "speech": {"plain": {"speech": "Ligado"}}, "data": {"success": [{"type": "area", "name": "Sala"}, 5, {"type": "entity", "name": "Abajur"}]}}}
        self.assertEqual(H.Home(lambda p: [], lambda p, b: answer, lambda *a: None).command("liga a sala"), "Ligado (Abajur)")

    def test_the_price_of_the_energy(self):
        self.assertEqual([home([], kwh_price=lambda v=v: v)._price() for v in (10, 10.5, 0, -1, "x", "0.95")], [10, 0, 0, 0, 0, .95])

    def test_the_weather(self):
        weather = [thing("weather.casa", "sunny", "Casa", temperature=77, temperature_unit="°F")]
        self.assertTrue(home(weather).duration().startswith("Agora (Casa): sol, 77 °F."))
        without_days = home(weather, air=lambda: {"palavra": "boa", "indice": 20, "evitar": ""}).duration()
        self.assertEqual((len(without_days.splitlines()), without_days.splitlines()[-1]), (3, "Essa previsão do tempo não dá os próximos dias."))

    def test_the_upkeep(self):
        ups = [thing(f"update.u{n:02d}", "on", f"U{n:02d}") for n in range(13)]
        autos = [thing(f"automation.a{n:02d}", "off", f"A{n:02d}") for n in range(11)]
        twelve, thirteen = (home(x).upkeep(NOW).splitlines() for x in (ups[:12] + autos[:10], ups + autos))
        self.assertEqual((twelve[12], twelve[13][-5:]), ("- U11", " A09."))
        self.assertEqual((thirteen[12:14], thirteen[14][-6:]), (["- U11", "- e mais 1"], " A09…."))
        for days, late in ((7, False), (8, True)):
            text = home([thing("sensor.backup_last_successful_automatic_backup", (NOW - timedelta(days=days)).isoformat())]).upkeep(NOW)
            self.assertEqual("faz mais de uma semana" in text, late, text)

    def test_the_areas(self):
        h = home([], text=lambda t: "light.a|Sala de estar\nlight.b|\n|Quarto\nlight.c|Cozinha\n")
        self.assertEqual(h.areas(), {"light.a": "Sala de estar", "light.c": "Cozinha"})
        self.assertEqual([h.area_of(x) for x in ("SALA", "Sala de Estar da casa", "Quarto")], [{"light.a": "Sala de estar"}] * 2 + [None])

    def test_the_search(self):
        h = home([thing("light.abajur", "on", "Abajur quarto", brightness=190), thing("media_player.sala", "off", "TV sala"), thing("light.sala", "on", "Luz sala"), thing("cover.persiana", "open", "Persiana")])
        ids = lambda q: [r.rpartition("(")[2][:-1] for r in h.state(q).splitlines()]  # noqa: E731
        self.assertEqual([ids(q) for q in ("abajur do quarto", "sala 2 tv", "tv sala")], [["light.abajur"], ["media_player.sala"], ["media_player.sala"]])
        self.assertIn("75%", h.state("abajur"))  # 190 de 255
        self.assertEqual(h.state("persiana"), "- Persiana: aberto (cover.persiana)")

    def test_the_forty_first(self):
        for kind in ("", "luzes"):
            rows = [thing(f"light.l{n:02d}", "on", f"Luz {n:02d}") for n in range(41)]
            self.assertEqual(len(home(rows[:40]).state("luz", kind=kind).splitlines()), 40)
            self.assertEqual(home(rows).state("luz", kind=kind).splitlines()[40:], ["… e mais 1."])


class TheColor(unittest.TestCase):
    def test_white_by_the_temperature(self):
        says = {3300: "branca quente", 3301: "branca neutra", 4600: "branca neutra", 4601: "branca fria"}
        self.assertEqual({k: H.light_color({"color_mode": "color_temp", "color_temp_kelvin": k}) for k in says}, says)
        self.assertEqual([H.light_color({"color_temp": m}) for m in (400, 250, 200)], ["branca quente", "branca neutra", "branca fria"])  # 2500, 4000 e 5000 K

    def test_the_hue_at_the_border(self):
        says = {(0, 20): "vermelha", (0, 19.9): "branca", (14.9, 100): "vermelha", (15, 100): "laranja", (70, 100): "verde", (250, 100): "roxa", (345, 100): "vermelha", (360, 100): "vermelha"}
        self.assertEqual({k: H.light_color({"hs_color": list(k)}) for k in says}, says)
        says = {(42, 0, 255): "azul", (0, 255, 0): "verde", (151, 101, 101): "branca", (160, 100, 100): "vermelha"}  # o primeiro fica a 249,9 graus; o terceiro tem 19,8% de cor
        self.assertEqual({k: H.light_color({"rgb_color": k}) for k in says}, says)


class ReadyViews(unittest.TestCase):
    def view(self, kind, states, **more):
        return home(states, **more).state("", kind=kind, room=more.pop("room", "")).splitlines()

    def test_the_room_in_the_name(self):
        """Sem as áreas, o cômodo vale no nome da coisa ou, sem nome, no id dela."""
        states = [thing("light.sala_teto", "on"), {"entity_id": "light.sala_canto", "state": "on"}, thing("light.x1", "on", "Abajur da sala"), thing("light.cozinha", "on", "Luz da pia")]
        got = home(states).state("", kind="luzes", room="Sala").splitlines()
        self.assertEqual([r.rpartition("(")[2].split(")")[0] for r in got], ["light.sala_teto", "light.sala_canto", "light.x1"])

    def test_the_energy_of_now(self):
        power = {"device_class": "power", "unit_of_measurement": "W"}
        states = [thing("sensor.a", "1", "Rádio", **power), thing("sensor.b", "1.2", "Forno", **{**power, "unit_of_measurement": "kW"}), thing("sensor.c", "0", "TV", **power), thing("number.d", "50", "Limite", **power),
                  thing("sensor.e", "50", "Corrente", unit_of_measurement="W", device_class="current")]
        self.assertEqual(self.view("energia", states), ["- Forno: 1200 W (sensor.b)", "- Rádio: 1 W (sensor.a)"])

    def test_the_temperatures(self):
        """Em cada cômodo, a temperatura, a umidade e o ar, nesta ordem; a unidade é a do sensor."""
        states = [thing("climate.sala", "cool", "Ar da sala", temperature=22), thing("sensor.u", "60", "Umidade", device_class="humidity", unit_of_measurement="%"), thing("sensor.t", "24", "Sensor", device_class="temperature"),
                  thing("sensor.f", "75", "Varanda", device_class="temperature", unit_of_measurement="°F"), thing("number.alvo", "21", "Alvo", device_class="temperature"), thing("climate.quarto", "off", "Ar do quarto"),
                  {"entity_id": "sensor.nu", "state": "3"}]
        rows = self.view("temperatura", states, text=lambda t: "climate.sala|Sala\nsensor.u|Sala\nsensor.t|Sala\n")
        self.assertEqual(rows[0].split(" · ")[:2], ["- Sala: 24 °C", "umidade 60%"])
        self.assertIn("alvo 22°", rows[0].split(" · ")[2])
        self.assertEqual(rows[1:], ["- Varanda: 75 °F (sensor.f)", "- Ar do quarto: desligado (climate.quarto)"])

    def test_the_lights(self):
        self.assertEqual(self.view("luzes", [thing("light.a", "on", "Abajur", brightness=190), thing("light.b", "off", "Teto")])[0].split("(")[0].strip(), "- Abajur: acesa, 75%")

    def test_what_opens_the_house(self):
        states = [thing("lock.a", "locked", "Porta"), thing("cover.g", "open", "Garagem", device_class="garage"), thing("cover.c", "open", "Cortina", device_class="curtain"), thing("cover.f", "closed", "Portão", device_class="gate"),
                  thing("switch.p", "open", "Tomada", device_class="door")]
        self.assertEqual([r.rpartition("(")[2] for r in self.view("seguranca", states)], ["lock.a)", "cover.g)"])

    def test_the_weak_batteries(self):
        states = [thing(f"sensor.b{n}", str(n), f"Pilha {n}", device_class="battery") for n in (19, 20, 21)] + [thing("binary_sensor.boa", "off", "Porta", device_class="battery"), thing("binary_sensor.fraca", "on", "Janela", device_class="battery"),
                                                                                                            thing("sensor.muda", "on", "Muda", device_class="battery")]
        self.assertEqual([r.split(":")[0] for r in self.view("baterias", states)], ["- Janela", "- Pilha 19", "- Pilha 20"])
