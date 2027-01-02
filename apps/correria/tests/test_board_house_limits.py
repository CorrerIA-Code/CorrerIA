"""Os quadros da casa, no limite: oito linhas em ponto, a ordem pelo cômodo, o valor bem na divisa e a resposta sem uma parte. Casa inventada (Ana, Beto)."""
import datetime
import unittest
import unittest.mock as mock

from tests.base import import_server
import_server()
from board import house as Q, preview  # noqa: E402

BRT = datetime.timezone(datetime.timedelta(hours=-3))
NOW = datetime.datetime(2026, 11, 9, 12, 0, tzinfo=BRT)  # uma segunda-feira


def thing(eid, state, name=None, **a):
    return {"entity_id": eid, "state": state, "attributes": {**({"friendly_name": name} if name else {}), **a}}


def names(rows):
    return [r["nome"] for r in rows]


def values(rows):
    return {r["nome"]: r["valor"] for r in rows}


def red(rows):
    return [r["nome"] for r in rows if r.get("tom") == "atrasado"]


class EightLines(unittest.TestCase):
    def test_the_title_and_seven_things(self):
        percent = {"device_class": "battery", "unit_of_measurement": "%"}
        for board, make in ((lambda s, m: Q._lights(s, m), lambda n, name: thing(f"light.l{n}", "on", name)),
                            (lambda s, m: Q._openings(s, m), lambda n, name: thing(f"binary_sensor.l{n}", "on", name, device_class="door")),
                            (lambda s, m: Q._battery_list(s), lambda n, name: thing(f"sensor.l{n}", str(n), name, **percent)),
                            (lambda s, m: Q._playing(s, m), lambda n, name: thing(f"media_player.l{n}", "playing", name)),
                            (lambda s, m: Q._air(s, m), lambda n, name: thing(f"climate.l{n}", "cool", name)),
                            (lambda s, m: Q._without_answer(s, m), lambda n, name: thing(f"light.l{n}", "unavailable", name)),
                            (lambda s, m: Q._movement(s, m, NOW), lambda n, name: thing(f"binary_sensor.l{n}", "on", name, device_class="motion")),
                            (lambda s, m: Q._enabled_items(s, m), lambda n, name: thing(f"switch.l{n}", "on", name)),
                            (lambda s, m: Q._alerts(s, m), lambda n, name: thing(f"binary_sensor.l{n}", "on", name, device_class="gas"))):
            rows = board([make(n, f"Coisa {n}") for n in range(9)], {})
            self.assertEqual(names(rows)[1:], [f"Coisa {n}" for n in range(7)])

    def test_the_fuel_leaves_a_place_for_the_advice(self):
        text = "\n".join(f"Tipo {n}: média R$ 5,0{n} em 9 postos" for n in range(9)) + "\nabasteça com etanol"
        self.assertEqual(names(Q._fuel(text)), [f"Tipo {n}" for n in range(7)] + ["Abasteça com"])

    def test_by_the_room(self):
        """Pela ordem do cômodo, e o que não tem cômodo no fim."""
        rooms = {"x.b": "Cozinha", "x.c": "Banheiro"}
        for board, domain, state, more in ((Q._lights, "light", "on", {}), (Q._playing, "media_player", "playing", {}), (Q._without_answer, "light", "unavailable", {}), (Q._enabled_items, "fan", "on", {})):
            states = [thing(f"{domain}.{k}", state, name, **more) for k, name in (("a", "Aba"), ("b", "Bola"), ("c", "Cesto"))]
            self.assertEqual(names(board(states, {k.replace("x", domain): v for k, v in rooms.items()}))[1:], ["Cesto", "Bola", "Aba"], board.__name__)
        states = [thing(f"binary_sensor.{k}", "on", name, device_class="motion") for k, name in (("a", "Aba"), ("b", "Bola"), ("c", "Cesto"))]
        self.assertEqual(names(Q._movement(states, {"binary_sensor.b": "Cozinha", "binary_sensor.c": "Banheiro"}, NOW))[1:], ["Banheiro", "Cozinha", "Aba"])


class TheValues(unittest.TestCase):
    def test_a_number_with_its_unit(self):
        value = lambda state, unit="", eid="sensor.x": Q.value(thing(eid, state, unit_of_measurement=unit))  # noqa: E731
        self.assertEqual([value(v, "kWh") for v in ("10.04", "10.46", "9.994", "0.35", "0.004")], ["10 kWh", "10,5 kWh", "9,99 kWh", "0,35 kWh", "0,004 kWh"])
        self.assertEqual([value("10.25", "kWh"), value("10.96", "kWh")], ["10,2 kWh", "11 kWh"])
        self.assertEqual(value("Lavando"), "Lavando")

    def test_the_power(self):
        self.assertEqual([Q._w(w) for w in (999, 1000, 9990)], ["999 W", "1,00 kW", "9,99 kW"])

    def test_the_text_that_is_too_long(self):
        self.assertEqual([Q._cuts("x" * 40), Q._cuts("x" * 41)], ["x" * 40, "x" * 39 + "…"])

    def test_the_weather_of_a_house_in_fahrenheit(self):
        """A unidade é a da casa; a previsão sem data conta um dia depois do outro."""
        states = [thing("weather.casa", "sunny", "Casa", temperature=77, temperature_unit="°F", wind_speed=9, wind_speed_unit="mph")]
        days = [{"temperature": 80}, {"temperature": 81}, {"temperature": 82}]
        info = Q.weather_info(states, days, NOW.date())
        self.assertEqual((info["un"], info["agora"]["vento_un"], [d["nome"] for d in info["dias"]]), ("°F", "mph", ["Hoje", "Amanhã", "Quarta"]))
        rows = Q.time_rows(states, days, NOW.date())
        self.assertEqual(names(rows)[1:4], ["Hoje", "Amanhã", "Quarta"])
        self.assertTrue(all("°F" in r["valor"] for r in rows[:2]), rows)
        dated = [{"datetime": "2026-11-10T09:00:00+00:00", "temperature": 80}]
        self.assertEqual(([d["nome"] for d in Q.weather_info(states, dated, NOW.date())["dias"]], names(Q.time_rows(states, dated, NOW.date()))[1:]), (["Amanhã"], ["Amanhã"]))
        plain = [thing("weather.casa", "sunny", "Casa", temperature=25, wind_speed=9)]
        self.assertEqual((Q.weather_info(plain)["un"], Q.weather_info(plain)["agora"]["vento_un"]), ("°C", "km/h"))

    def test_the_weather_of_each_room(self):
        """A média dos sensores do cômodo; a bateria em % não é umidade."""
        sensor = lambda k, v, dc, unit: thing(f"sensor.{k}", str(v), k, device_class=dc, unit_of_measurement=unit)  # noqa: E731
        states = [sensor("t1", 20, "temperature", "°C"), sensor("t2", 23, "temperature", "°C"), sensor("u1", 50, "humidity", "%"), sensor("u2", 60, "humidity", "%"), sensor("pilha", 9, None, "%"),
                  sensor("f", 75, "temperature", "°F"), sensor("s", 21, "temperature", "")]
        rooms = {"sensor.t1": "Sala", "sensor.t2": "Sala", "sensor.u1": "Sala", "sensor.u2": "Sala", "sensor.pilha": "Sala", "sensor.f": "Varanda", "sensor.s": "Quarto"}
        self.assertEqual(values(Q._weather(states, rooms)), {"Sala": "21,5 °C · 55%", "Varanda": "75 °F", "Quarto": "21 °C"})

    def test_the_battery_at_the_limit(self):
        sensor = lambda eid, v, unit="%": thing(eid, str(v), eid, device_class="battery", unit_of_measurement=unit)  # noqa: E731
        rows = Q._battery_list([sensor("sensor.vinte", 20), sensor("sensor.vazia", 0), sensor("sensor.boa", 21), sensor("sensor.volts", 3, "V"), sensor("number.alvo", 5)])
        self.assertEqual([(r["nome"], r.get("n")) for r in rows[1:]], [("sensor.vazia", 0), ("sensor.vinte", 20)])

    def test_the_phone_at_the_limit(self):
        people = [thing(f"person.{k}", "home", k, device_trackers=[f"device_tracker.{k}"]) for k in ("ana", "beto", "davi")]
        states = people + [thing(f"sensor.{k}_battery_level", v) for k, v in (("ana", "20"), ("beto", "15"), ("davi", "80"))] + [thing("sensor.beto_battery_state", "Charging")]
        rows = Q._phones(states, {})
        self.assertEqual((values(rows), red(rows)), ({"ana": "20%", "beto": "15% · carregando", "davi": "80%"}, ["ana"]))

    def test_the_air_and_the_plants_at_the_limit(self):
        air = [thing(f"sensor.a{v}", str(v), f"Sala {v}", device_class="carbon_dioxide") for v in (799, 800, 1199, 1200)]
        rows = Q._home_air(air, {}, {"co2_bom": 800, "co2_medio": 1200})
        self.assertEqual({r["nome"]: r["valor"].split(" · ")[1] for r in rows}, {"Sala 799": "bom", "Sala 800": "médio", "Sala 1199": "médio", "Sala 1200": "ruim"})
        two = [thing("sensor.a", "500", "Zinco", device_class="carbon_dioxide"), thing("sensor.b", "500", "Aba", device_class="carbon_dioxide")]
        self.assertEqual(names(Q._home_air(two, {"sensor.a": "Banheiro", "sensor.b": "Sala"}, {"co2_bom": 800})), ["Banheiro", "Sala"])
        rows = Q._plants([thing(f"sensor.p{v}", str(v), f"Vaso {v}", device_class="moisture") for v in (29, 30)], {}, {"terra_seca": 30})
        self.assertEqual((values(rows), red(rows)), ({"Pedem água": "1 de 2", "Vaso 29": "29% · regar", "Vaso 30": "30%"}, ["Vaso 29"]))

    def test_the_internet(self):
        states = [thing("sensor.download", "9.5", None, unit_of_measurement="Mbit/s"), thing("sensor.velocidade", "10.4", "Upload da casa", unit_of_measurement="Mbps"), thing("sensor.ping", "8.6", "Ping", unit_of_measurement="ms")]
        self.assertEqual(values(Q._internet(states, {})), {"Download": "9,5 Mbit/s", "Upload": "10 Mbps", "Ping": "9 ms"})
        self.assertEqual(Q._internet([thing("sensor.download", "10", None, unit_of_measurement="Mbps")], {})[0]["valor"], "10 Mbps")
        self.assertEqual(Q._internet([thing("sensor.download", "10.6", None, unit_of_measurement="Mbps")], {})[0]["valor"], "11 Mbps")

    def test_the_energy(self):
        self.assertEqual([f(x) for f in (Q._energy_today, Q._energy_month) for x in (5, None, [], {"nome": "x"})], [[]] * 8)
        self.assertEqual(names(Q._energy_today([5, {"nome": "Casa", "hoje": 1, "un": "kWh"}])), ["Casa"])
        self.assertEqual(values(Q._energy_month([5, {"nome": "Casa", "mes": 90}, {"nome": "Gás", "mes": 7, "un": "m³"}])), {"Casa": "90 kWh", "Gás": "7 m³"})
        self.assertEqual([Q._solar({"gerado": 5, **u})[0]["valor"] for u in ({}, {"un": "Wh"})], ["5 kWh", "5 Wh"])
        sources = Q.solar_sources({"energy_sources": [{"type": "grid", "flow_from": [5, {"stat_energy_from": "sensor.veio"}], "flow_to": [5, {"stat_energy_to": "sensor.foi"}]}]})
        self.assertEqual(sources, ([], ["sensor.veio"], ["sensor.foi"]))

    def test_a_device_inside_another(self):
        """O que está dentro de outro não soma duas vezes; o que diz estar dentro de um que não existe, sim."""
        power = lambda k: thing(f"sensor.{k}_w", "5", k, device_class="power", unit_of_measurement="W")  # noqa: E731
        device = lambda k, inside=None: {"stat_consumption": f"sensor.{k}", "stat_rate": f"sensor.{k}_w", "name": k, "included_in_stat": inside}  # noqa: E731
        got = Q.devices({"device_consumption": [device("quadro"), device("forno", "sensor.quadro"), device("tv", "sensor.sumiu"), device("bomba", "sensor.bomba")]}, [power(k) for k in ("quadro", "forno", "tv", "bomba")])
        self.assertEqual({d["nome"]: d["topo"] for d in got}, {"quadro": True, "forno": False, "tv": True, "bomba": True})


class WhatTheHouseSays(unittest.TestCase):
    def test_the_air_that_does_not_answer(self):
        rows = Q._air([thing("climate.a", "cool", "Sala"), thing("climate.b", "unavailable", "Quarto"), thing("light.c", "on", "Luz")], {})
        self.assertEqual(rows[0]["valor"], "1 de 1")

    def test_only_the_alarm(self):
        rows = Q._security([thing("alarm_control_panel.casa", "armed_away", "Alarme")], {})
        self.assertEqual(names(rows), ["Alarme"])
        locks = lambda *st: Q._security([thing(f"lock.{n}", s, f"Porta {n}") for n, s in enumerate(st)], {})[0]["valor"]  # noqa: E731
        self.assertEqual([locks("unlocked", "locked"), locks("unlocked", "open"), locks("locked")], ["1 destrancada", "2 destrancadas", "todas trancadas"])

    def test_what_is_playing(self):
        says = lambda **a: Q._playing([thing("media_player.a", "playing", "Sala", **a)], {})[1]["valor"]  # noqa: E731
        self.assertEqual([says(media_title="Maré", media_artist="Lume", app_name="Rádio"), says(media_title="Maré", media_series_title="Farol"), says(media_title="Maré", app_name="Rádio"), says()],
                         ["Maré · Lume", "Maré · Farol", "Maré · Rádio", "tocando"])

    def test_the_urgent_update(self):
        """A versão que o Home Assistant oferece, se já tem a correção; senão, a da correção."""
        says = lambda v: Q._home_up_to_date([thing("update.home_assistant_core_update", "on", "Core", title="Home Assistant Core", latest_version=v)], NOW, None, {"corrigido": "2026.11.2"})[1]["valor"]  # noqa: E731
        self.assertEqual([says(v) for v in ("2026.11.1", "2026.11.2", "2026.11.4")], ["Atualize hoje · 2026.11.2", "Atualize hoje · 2026.11.2", "Atualize hoje · 2026.11.4"])

    def test_only_what_moves(self):
        rows = Q._movement([thing("binary_sensor.a", "on", "Sala", device_class="motion"), thing("binary_sensor.b", "on", "Porta", device_class="door"), thing("sensor.c", "on", "Som", device_class="motion")], {}, NOW)
        self.assertEqual(rows[0]["valor"], "1 de 1")

    def test_the_wake_alarms(self):
        """O de agora há pouco ainda aparece por um minuto; em seis dias, o dia da semana; em sete, a data."""
        def says(at):
            states = [thing("person.ana", "home", "Ana", device_trackers=["device_tracker.cel"]), thing("sensor.cel_next_alarm", at.isoformat())]
            return [r["valor"] for r in Q._wake_alarms(states, {}, NOW)]
        day = datetime.timedelta(days=1)
        self.assertEqual([says(NOW + d) for d in (-datetime.timedelta(seconds=61), -datetime.timedelta(seconds=60), datetime.timedelta(seconds=30), day, 6 * day, 7 * day)],
                         [[], ["hoje 11:59"], ["hoje 12:00"], ["amanhã 12:00"], ["dom 12:00"], ["16/11 12:00"]])

    def test_the_hour_of_a_day(self):
        self.assertEqual([Q._time_of((NOW + datetime.timedelta(days=d)).isoformat(), NOW) for d in (-2, -1, 0, 1, 2)], ["07/11 12:00", "ontem 12:00", "hoje 12:00", "amanhã 12:00", "11/11 12:00"])

    def test_the_doorbell(self):
        """Pela classe ou pelo nome, e só a campainha."""
        at = NOW.isoformat()
        states = [thing("event.portao", at, None, device_class="doorbell"), thing("event.frente", at, "Campainha da frente"), thing("event.botao", at, "Botão", device_class="button"), {"entity_id": "event.doorbell_2", "state": at, "attributes": None},
                  {"entity_id": "event.campainha", "state": at}]
        self.assertEqual(values(Q._doorbell(states, {}, NOW)), {"event.portao": "hoje 12:00", "Campainha da frente": "hoje 12:00", "event.doorbell_2": "hoje 12:00", "event.campainha": "hoje 12:00"})

    def test_the_sun(self):
        self.assertEqual(names(Q._sun([thing("sun.sun", "above_horizon", next_rising="2026-11-10T05:00:00-03:00")], {}, NOW)), ["Agora", "Nasce"])
        self.assertEqual(Q._sun([thing("sun.sun", "above_horizon")], {}, NOW), [])


class TheExample(unittest.TestCase):
    """A prévia de um quadro com a casa inventada."""

    def test_when_things_happened(self):
        """O que já foi fica para trás, e o que vem, para a frente: a campainha de há pouco não tocou amanhã."""
        now = datetime.datetime.now().astimezone()
        states, _, modules, _ = preview.preview_sample()
        by = {s["entity_id"]: s for s in states}
        at = lambda text: (datetime.datetime.fromisoformat(text) - now).total_seconds() / 60  # noqa: E731
        self.assertAlmostEqual(at(by["event.campainha"]["state"]), -120, delta=2)
        self.assertAlmostEqual(at(by["binary_sensor.movimento_corredor"]["last_changed"]), -5, delta=2)
        sun = by["sun.sun"]["attributes"]
        self.assertTrue(all(at(sun[k]) > 0 for k in ("next_rising", "next_setting")), sun)
        days = [(now.date() + datetime.timedelta(days=d)).strftime("%d/%m") for d in (19, 20, 21)]  # a meia-noite no meio do teste
        self.assertIn(modules["inventario"]["linhas"][1]["detalhe"].rsplit(" ", 1)[1], days)

    def test_the_score_only_where_it_is(self):
        """O placar é do quadro dele; o que não existe não vira uma página."""
        self.assertNotIn("placar", preview.board_sample({"id": "luzes", "pronta": "luzes", "ligada": True}, "luzes"))
        self.assertIsNone(preview.board_sample({"id": "luzes", "pronta": "luzes", "ligada": True}, "outra"))

    def test_the_pictures(self):
        """As fotos são as da pasta ou as do Google, como está no quadro; a da NASA é a de hoje."""
        asked = []
        with mock.patch.object(preview.config, "load_config", lambda: {"quadros_on": True}), mock.patch.object(preview.photos, "ids", lambda folder: asked.append(folder) or ["a"]):
            for src in (preview.photos.FROM_FOLDER, "google", None):
                self.assertEqual(preview.board_preview({"pronta": "fotos", "origem": src}, None)["pagina"]["fotos"], {"n": 1, "uma": "a"})
            self.assertEqual(asked, [True, False, False])
            for page, shown in (({"titulo": "Saturno"}, {"titulo": "Saturno"}), (None, {})):
                with mock.patch.object(preview.nasa, "PHOTO", mock.Mock(page=lambda page=page: page)):
                    r = preview.board_preview({"pronta": "nasa"}, None)
                self.assertEqual((r["pagina"]["nasa"], r.get("exemplo")), (shown, None if page else True))
