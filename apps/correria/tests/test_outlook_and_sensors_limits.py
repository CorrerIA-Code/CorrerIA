"""Os limites da Conta do Outlook, dos sensores do Home Assistant, das rondas guardadas e da correção urgente: a hora em que um acesso vence, o que
roda a cada minuto do laço e o que fica quando um arquivo vem estragado. Contas, rondas e endereços inventados."""
import contextlib
import io
import json
import os
import unittest
import unittest.mock as mock
import urllib.error
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from tests.base import import_server, temp_folder
import_server()
from ai import mcp as M  # noqa: E402
from ai import mcp_server as MS  # noqa: E402
from integrations import ha_alerts as H  # noqa: E402
from integrations import microsoft_account as O  # noqa: E402
from integrations import sensors as X  # noqa: E402
from services import round_steps as R  # noqa: E402

NOW = 1_800_000_000.0
APPLICATION = "00000000-1111-2222-3333-444444444444"


class Stop(Exception):
    pass


class TestOutlook(unittest.TestCase):
    def setUp(self):
        self.t, self.answers, self.log = [NOW], [], []
        self.a = O.Account(os.path.join(temp_folder(self), "microsoft.json"), log=lambda *a: self.log.append(" ".join(map(str, a))), open_=self.open, now=lambda: self.t[0])

    def open(self, req, timeout=0):
        code, body = self.answers.pop(0)
        if code == 200:
            return io.BytesIO(json.dumps(body).encode())
        raise urllib.error.HTTPError("https://exemplo", code, "erro", {}, io.BytesIO(json.dumps(body).encode()))

    def put(self, **k):
        self.a.write({"client_id": APPLICATION, "refresh_token": "duradouro", "access_token": "de-antes", **k})

    def test_who_is_connected(self):
        for d, on, due in (({"refresh_token": "r"}, True, ""), ({"refresh_token": "r", "vencido": "Venceu."}, False, "Venceu."), ({}, False, "")):
            self.a.write({**d, "escopos": ["agenda"]})
            self.assertEqual((self.a.is_connected(), self.a.allows("agenda"), self.a.allows("correio"), self.a.public_item()["vencido"]), (on, on, False, due))

    def test_what_goes_to_the_log(self):
        for body, line in (({"error": "invalid_grant", "error_description": "AADSTS70008: venceu para ana"}, ["Conta do Outlook: 400 invalid_grant AADSTS70008"]),
                           ({"error": "authorization_pending"}, []), ({}, ["Conta do Outlook: 400"])):
            self.log.clear()
            self.answers = [(400, body)]
            self.assertEqual(self.a._speak("common", "token", {}), (False, body))
            self.assertEqual(self.log, line)

    def test_which_answer_has_the_code(self):
        self.put()
        codes = {"device_code": "segredo", "user_code": "ABCD"}
        for first in ((200, {"device_code": "segredo"}), (400, {**codes, "error": "invalid_request"})):
            self.answers = [first, (200, {**codes, "expires_in": 600, "interval": 7})]
            p = self.a.ask_code()
            self.assertEqual((p["onde"], p["ate"], p["cada"]), ("consumers", NOW + 600, 7), "a primeira não servia")
        self.answers = [(200, codes)]
        p = self.a.ask_code()
        self.assertEqual((p["ate"], p["cada"]), (NOW + 900, 5), "sem dizer, quinze minutos e de cinco em cinco segundos")

    def test_until_when_the_access_lasts(self):
        for answer, seconds in (({}, 3540), ({"expires_in": 1800}, 1740)):
            token = {"access_token": "novo", "refresh_token": "r2", "scope": O.SCOPE, **answer}
            p = self.a.request = {"onde": "common", "cliente": APPLICATION, "segredo": "s", "ate": NOW + 900, "cada": 5}
            self.answers = [(200, token)]
            self.assertTrue(self.a.check(p))
            d = self.a.read()
            self.assertEqual((d["access_token"], d["expira"]), ("novo", NOW + seconds))
            self.put(expira=NOW)  # vence agora: já não vale
            self.answers = [(200, token)]
            self.assertEqual(self.a.access(), "novo")
            self.assertEqual(self.a.read()["expira"], NOW + seconds)

    def test_the_site_asks_for_another_in_the_last_five_minutes(self):
        self.put(expira=NOW + 300)
        self.assertEqual(self.a.access_until(), ("de-antes", NOW + 300))
        self.t[0] += 1
        self.answers = [(200, {"access_token": "novo"})]
        self.assertEqual(self.a.access_until(), ("novo", NOW + 3541))

    def test_which_refusals_are_to_try_again(self):
        for code, again in ((429, True), (430, False), (499, False), (500, True)):
            self.put(expira=NOW + 3000)
            self.answers = [(code, {})]
            with self.assertRaises(O.GoogleError) as e:
                self.a.ask_for("https://exemplo/me/calendars")
            self.assertEqual(bool(e.exception.after), again, code)


class TestSensors(unittest.TestCase):
    def setUp(self):
        self.c = {"sensores": True, "ia_on": True, "numero_id": "1", "token": "t", "segredo": "s", "ligado": True, "acesso_aviso": True, "saiu_aviso": False, "chegada_on": True,
                  "chegadas": ["a"]}
        self.kept = {"sig": None, "em": 0.0, "erro": False}
        for where, name, new in ((X.config, "load_config", lambda: self.c), (X.config, "wa_enabled", lambda c: True), (X.settings, "TOKEN", "token-inventado"), (X, "_sensors", self.kept)):
            p = mock.patch.object(where, name, new)
            p.start()
            self.addCleanup(p.stop)

    def test_the_name_in_the_certificate(self):
        found = {"subjectAltName": (("IP Address", "192.168.0.10"), ("DNS", "casa.exemplo"), ("DNS", "outra.exemplo")), "notAfter": "Jan 10 12:00:00 2027 GMT"}
        with mock.patch.object(X, "ssl", SimpleNamespace(_ssl=SimpleNamespace(_test_decode_cert=lambda p: found), cert_time_to_seconds=X.ssl.cert_time_to_seconds, SSLError=X.ssl.SSLError)):
            self.assertEqual(X.certificate_validity("x"), (datetime(2027, 1, 10, 12, tzinfo=timezone.utc), "casa.exemplo"))

    def test_what_the_certificate_and_whatsapp_say(self):
        now = datetime(2026, 12, 26, 12, tzinfo=timezone.utc)
        state = {"conta": {"nome": "Casa"}, "conta_em": None, "ultimo_webhook": None}
        both = {"sensor.correria_certificado", "binary_sensor.correria_whatsapp"}
        with mock.patch.object(X.public_door, "certificate", lambda: ("fullchain.pem", "privkey.pem")), mock.patch.object(X, "home_sensors", lambda *a: {}), \
                mock.patch.object(X, "valid_sensors", lambda c: both), mock.patch.object(X.settings, "STATE", state), \
                mock.patch.object(X, "certificate_validity", lambda p: (now + timedelta(days=days), domain)):
            for days, domain, icon in ((14, "", "mdi:certificate"), (15, "casa.exemplo", "mdi:certificate-outline")):
                a = X.sensor_states(now)["sensor.correria_certificado"]["attributes"]
                self.assertEqual((a["icon"], a["dominio"]), (icon, domain or None), days)
            for self.c["ligado"] in (True, False):
                r = X.sensor_states(now)["binary_sensor.correria_whatsapp"]
                self.assertEqual((r["state"], r["attributes"]["respondendo"]), ("on", self.c["ligado"]), "ligado à Meta, mas sem responder")

    def test_the_names_of_the_late_rounds(self):
        late = [{"ronda": "casa", "nome": "Ronda da Ana", "onde": "Sala"}, {"ronda": "casa", "onde": "Sala"}, {"ronda": "que-saiu"}]
        with mock.patch.object(X.settings, "STATE", {"rondas_atrasadas": late}), mock.patch.object(X.rounds, "ROUNDS", {"casa": {"nome": "Ronda da casa"}}):
            r = X.home_sensors(self.c, {"sensor.correria_rondas_atrasadas"})["sensor.correria_rondas_atrasadas"]
        self.assertEqual([x["ronda"] for x in r["attributes"]["itens"]], ["Ronda da Ana", "Ronda da casa", "Ronda"])

    def test_the_same_goes_again_after_fifteen_minutes(self):
        now, sent = [NOW], []
        with mock.patch.object(X, "sensor_states", lambda: {"sensor.x": {"state": 1}}), mock.patch.object(X.time, "time", lambda: now[0]), \
                mock.patch.object(X, "ALL_SENSORS", ()), mock.patch.object(X.home_assistant, "ha_post", lambda *a: sent.append(now[0])):
            for now[0] in (NOW, NOW + 899, NOW + 900):
                X.publish_app_sensors()
        self.assertEqual(sent, [NOW, NOW + 900])

    def test_how_often_it_checks(self):
        checks = []
        with mock.patch.object(X.whatsapp_account, "check_account", lambda: checks.append("conta")), mock.patch.object(X.home_assistant, "ha_get", lambda p: checks.append("sensor")), \
                mock.patch.object(X, "publish_app_sensors", lambda force: None):
            self.kept.update(pub={"sensor.x"}, conferido=NOW, visto=NOW)
            for seconds, done in ((299, []), (300, ["sensor"]), (1799, ["sensor"]), (1800, ["conta"])):
                checks.clear()
                X.sensors_iteration(NOW + seconds)
                self.assertEqual(checks, done, seconds)

    def loop(self, laps):
        """{o que começou: em quais minutos}, com o laço parado no fim destes minutos."""
        went, minute = {}, [0]
        mark = lambda name: lambda *a, **k: went.setdefault(name, []).append(minute[0])  # noqa: E731

        def sleep(seconds):
            self.assertEqual(seconds, 60)
            minute[0] += 1
            if minute[0] == laps:
                raise Stop
        names = ((X, "sensors_iteration"), (X.notices, "notify_rounds"), (X.notices, "notify_summary"), (X.notices, "check_rounds"), (X.backup, "auto_backup"),
                 (X.store.DATABASE, "daily_backup"), (X.providers, "check_models"), (X.tables.OTHERS, "refresh"), (X.home_alerts, "watch_apps"), (X.home_alerts, "check_urgent"),
                 (X.home_alerts, "notify_alarm_clock"), (X.home_alerts.BUTTONS, "resume"), (X.from_phone, "listen_phone"), (X.mcp_server.ACCESSES, "stash"),
                 (X.home_alerts, "speak_on_speakers"), (X.store, "move_to_rows"), (X.screen_chat, "clear_stale_conversations"), (X.arrivals.ARRIVALS, "back"))
        thread = lambda target, args=(), daemon=None: SimpleNamespace(start=lambda: target(*args))  # noqa: E731
        with mock.patch.object(X, "threading", SimpleNamespace(Thread=thread)), mock.patch.object(X, "time", SimpleNamespace(sleep=sleep, time=lambda: NOW)), \
                mock.patch.object(X.access_log, "CLOUDFLARE", SimpleNamespace(refresh=mark("redes"))):
            patches = [mock.patch.object(where, name, mark(name)) for where, name in names]
            for p in patches:
                p.start()
            try:
                with self.assertRaises(Stop):
                    X.sensors_loop()
            finally:
                for p in patches:
                    p.stop()
        return went

    def test_what_runs_in_each_minute(self):
        went = self.loop(66)
        for name, minutes in (("check_rounds", [0, 60]), ("auto_backup", [1, 61]), ("check_models", [0, 60]), ("check_urgent", [2, 62]), ("refresh", [3, 63]), ("redes", [4, 64]),
                              ("watch_apps", list(range(0, 66, 5))), ("speak_on_speakers", list(range(3, 66, 5))), ("move_to_rows", [0, 60]), ("clear_stale_conversations", [0, 60]),
                              ("sensors_iteration", list(range(66))), ("back", list(range(66)))):
            self.assertEqual(went.get(name), minutes, name)

    def test_what_is_off_does_not_run(self):
        self.c.update(acesso_aviso=False)
        self.assertNotIn("redes", self.loop(6))
        with mock.patch.object(X.settings, "TOKEN", ""):
            self.assertNotIn("back", self.loop(2), "sem o Home Assistant não há quem está em casa")


class TestRounds(unittest.TestCase):
    def patch(self, *more):
        for where, name, new in more:
            p = mock.patch.object(where, name, new)
            p.start()
            self.addCleanup(p.stop)

    def test_which_rounds_go_on_after_a_restart(self):
        one = {"id": "casa", "onde": "Sala", "i": 0, "etapas": ["e1"], "opcoes": []}
        logs, kept = [], {}
        self.patch((R.config, "enabled_rounds", lambda *a: True), (R.store, "read_json", lambda f: kept), (R.rounds, "stage_of", lambda *a: {"id": "e1"}), (R, "_write_now", lambda d: None),
                   (R.settings, "log", logs.append), (R, "ACTIVE_ROUNDS", {}))
        for ages, stay, says in (({"wa:1": 7200, "u-ana": 43_200}, ["wa:1", "u-ana"], "Rondas: 2 em andamento continuam de onde pararam."),
                                 ({"wa:1": 7201, "u-ana": 43_200}, ["u-ana"], "Rondas: 1 em andamento continua de onde parou."), ({"tg:1": 7201, "u-ana": 43_201}, [], None)):
            kept.clear()
            kept.update({k: {**one, "em": NOW - age} for k, age in ages.items()})
            R.ACTIVE_ROUNDS.clear()
            logs.clear()
            R.back_rounds(NOW)
            self.assertEqual((list(R.ACTIVE_ROUNDS), logs), (stay, [says] if says else []))

    def test_the_rooms_of_the_inventory(self):
        self.assertEqual(R.home_rooms(inv={"comodos": ["solto", {"id": "x"}, {"nome": "Sala"}]}), ["Sala"])

    def test_when_the_rooms_are_needed(self):
        got = []

        def check(r, before, advanced, readings, rooms):
            got.append(rooms)
            raise Stop
        self.patch((R, "read_mine", lambda: {"avancado": False, "rondas": {}}), (R, "home_rooms", lambda: ["Sala"]), (R.rounds, "check_round", check))
        for where, when, rooms in ((True, "na Sala", ["Sala"]), (False, "na Sala", None), (True, "", None)):
            with self.assertRaises(Stop):
                R.edit_rounds({"acao": "salvar", "ronda": {"nome": "Nova", "onde": where, "etapas": ["solta", {"quando": when}]}})
            self.assertEqual(got.pop(), rooms, (where, when))

    def test_each_round_has_its_own_rooms(self):
        done = [{"ronda": "casa", "onde": "Sala", "em": "2026-12-20T10:00:00"}, {"ronda": "noite", "onde": "Cozinha", "em": "2026-12-25T10:00:00"}, {"ronda": "casa", "onde": "", "em": "2026-12-25"}]
        self.patch((R, "rounds_history", lambda: done))
        self.assertEqual(R.latest_rounds("casa", datetime(2026, 12, 26)), {"Sala": 6})

    def test_a_skip_keeps_the_others(self):
        now, written = datetime(2026, 12, 26, 9), []
        before = {"noite": {"": (now - timedelta(days=400)).isoformat(), "Sala": (now - timedelta(days=401)).isoformat()}}
        self.patch((R.config, "load_config", lambda: {"ronda_prazos": {"casa": 7}}), (R.rounds, "ROUNDS", {"casa": {}}), (R, "latest_of_all", lambda now: {"casa": {"": 7}}),
                   (R.store, "read_json", lambda f: kept and json.loads(json.dumps(kept))), (R.store, "write_file", lambda f, d: written.append(d)))
        for kept, stays in ((before, {"noite": {"": before["noite"][""]}}), (None, {})):
            with contextlib.suppress(AttributeError, KeyError, TypeError):  # o que vem depois de gravar não interessa aqui
                R.skip_round({"ronda": "casa"}, now)
            self.assertEqual(written.pop(), {**stays, "casa": {"": "2026-12-26T09:00:00"}})

    def test_the_names_and_the_year(self):
        self.patch((R.rounds, "ROUNDS", {"casa": {"nome": "Ronda da casa"}, "x1": {}}), (R, "rounds_history", lambda: []), (R.year, "own", lambda *a: "as daqui"),
                   (R.context, "YEAR", SimpleNamespace(all_items=lambda n, money, here: here)))
        self.assertEqual(R.round_names(), {"casa": "Ronda da casa", "x1": "x1"})
        for on, ai, here in ((True, True, "as daqui"), (True, False, None), (False, True, None)):
            with mock.patch.object(R.config, "load_config", lambda on=on, ai=ai: {"rondas_on": on, "ia_on": ai}):
                self.assertEqual(R.home_year(), here)

    def test_one_step_back(self):
        r = {"id": "casa", "onde": "Sala", "i": 2, "etapas": ["a", "b", "c"], "opcoes": []}
        self.patch((R, "ACTIVE_ROUNDS", {"u-ana": r}), (R.answer, "store_pending", mock.Mock(side_effect=Stop)))
        with self.assertRaises(Stop):
            R.round_step({"acao": "voltar"}, {}, "u-ana")
        self.assertEqual(r["i"], 1)

    def test_what_a_step_asks(self):
        asked = []

        def request(*a):
            asked.append((a[0], a[1], a[2], *a[4:]))
            raise Stop
        self.patch((R.rounds, "request", request), (R.context, "TOOL_DEF", SimpleNamespace(every_one=lambda: [])))
        for more, options in (({"opcoes": ["rapida"]}, ["rapida"]), ({}, ())):
            with self.assertRaises(Stop):
                R._round_stage({"id": "casa", "onde": "Sala", "i": 1, "etapas": ["a", "b", "c"], **more}, "k", [], {}, "", "")
            self.assertEqual(asked.pop(), ("casa", "b", "Sala", 2, 3, options), "a segunda de três")


class TestUrgentFix(unittest.TestCase):
    def test_from_which_version_it_is_needed(self):
        item = {"de": "2026.12.1", "corrigido": "2026.12.3", "seguranca": True}
        for version, needs in (("2026.12.0", False), ("2026.12.1", True), ("2026.12.2", True), ("2026.12.3", False)):
            self.assertEqual(bool(H.reaches(version, [item])), needs, version)
        self.assertTrue(H.reaches("2026.1.0", [{**item, "de": ""}]), "sem dizer desde quando, vale para todas")

    def made(self, download):
        self.t = [NOW]
        kind = next(v for v in vars(H).values() if isinstance(v, type) and hasattr(v, "stale_since"))
        return kind(os.path.join(temp_folder(self), "correcoes.json"), log=lambda *a: None, download=download, clock=lambda: self.t[0])

    def test_once_a_day(self):
        reads = []
        a = self.made(lambda url: reads.append(self.t[0]) or [])
        for self.t[0] in (NOW, NOW + 86_399, NOW + 86_400):
            a.check()
        self.assertEqual(reads, [NOW] * 2 + [NOW + 86_400] * 2, "as duas listas")

    def test_a_list_with_only_the_fields_it_needs(self):
        exact = {"alertas": {"integrations": [], "homeassistant": {}}, "falhas": {"severity": "", "state": "", "vulnerabilities": []}}
        a = self.made(lambda url: [exact["falhas" if "per_page" in url else "alertas"]])
        a.check()
        d = a._read()
        self.assertEqual([d[f"{k}_em"] for k in exact], [NOW, NOW])
        self.assertEqual([d[f"{k}_sem_ler_desde"] for k in exact], [0, 0])

    def test_what_was_kept(self):
        a = self.made(lambda url: [])
        a._write({"alertas": [{"de": "2026.12.1", "corrigido": "2026.12.3"}, {"corrigido": "2026.12.4"}]})
        self.assertEqual([x["de"] for x in a._read()["alertas"]], ["2026.12.1", ""])


class TestConnectedAI(unittest.TestCase):
    def test_only_reading_can_be_repeated(self):
        for writes in (True, False):
            t = M.mcp_tool({"id": "x", "app": {"nome": "MemorIA"}, "titulo": "X", "descricao": "x", "entrada": {}, "grava": writes, "apaga": False})
            self.assertEqual((t["annotations"]["idempotentHint"], t["annotations"]["readOnlyHint"]), (not writes, not writes))

    def test_what_a_view_only_ai_tried_is_noted(self):
        noted = []
        f = {"id": "memoria_apagar", "nome": "apagar", "app": {"nome": "MemorIA"}, "entrada": {"type": "object", "properties": {}}, "grava": True, "apaga": True}
        server = M.Server(SimpleNamespace(find=lambda name: f), "1", "", on_write=lambda who, f, args, text, error: noted.append((args, error)))
        for args, kept in (({"id": "b1"}, {"id": "b1"}), (None, {})):
            server._method("tools/call", {"name": "memoria_apagar", "arguments": args}, {"so_ver": True})
            self.assertEqual(noted.pop(), (kept, True))

    def test_the_name_of_the_connection_in_the_notice(self):
        for name, says in (("IA da Ana", "IA da Ana"), ("", "Claude")):
            texts = []
            with mock.patch.object(MS, "ACCESSES", SimpleNamespace(remove=lambda i: ["cel"], notified_items=lambda *a: None)), \
                    mock.patch.object(MS, "AUT", SimpleNamespace(disconnect=lambda i, name=name: {"nome": name})), \
                    mock.patch.object(MS, "send_for_approval", lambda cel, body, channel: texts.append(body["title"] + body["message"]) or True), \
                    mock.patch.object(MS.home_alerts, "who_manages", lambda: [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["cel"]}]), \
                    mock.patch.object(MS.home_alerts.BUTTONS, "new_ones", lambda *a: []):
                MS.answer_access("c1", "desconectar", {"nome": "Ana"})
                MS.notify_access({"id": "c1", "nome": name}, "1.1.1.1")
            self.assertIn(f"🔐 {says} desconectado", texts[0])
            self.assertIn(f"A conexão do {says} foi usada", texts[1])


if __name__ == "__main__":
    unittest.main()
