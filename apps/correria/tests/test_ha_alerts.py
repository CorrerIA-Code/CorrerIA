"""A correção urgente do Home Assistant. As duas listas oficiais têm o formato das de verdade, com falhas inventadas; a internet, o relógio e o Home
Assistant são de mentira. Casa inventada (Ana, Beto, Davi)."""
import io
import json
import os
import unittest
from datetime import datetime, timezone
import unittest.mock as mock

from tests.base import temp_folder, BOARD
from tests.test_rounds import Base, S

A, Q = S.ha_alerts, BOARD
NOON = datetime(2026, 12, 26, 12, 0)


def alert(fixed="2026.12.2", packages=("homeassistant",), title="Update Home Assistant Core to address example vulnerabilities", **ha):
    return {"id": "exemplo", "title": title, "created": "2026-12-11T00:06:59.000Z", "integrations": [{"package": p} for p in packages],
            "homeassistant": {"package": "homeassistant", **({"resolved_in_version": fixed, "max": fixed} if fixed else {}), **ha},
            "filename": "exemplo.markdown", "alert_url": "https://alerts.exemplo/alerts/exemplo/"}


def failure(vulnerable="< 2026.6.0", fixed_versions="2026.6.0", name="Home Assistant Core", where="", severity="high", **more):
    return {"ghsa_id": "GHSA-exem-plo0-0000", "severity": severity, "state": "published", "withdrawn_at": None, "summary": "Exemplo",
            "vulnerabilities": [{"package": {"ecosystem": where, "name": name}, "vulnerable_version_range": vulnerable, "patched_versions": fixed_versions}], **more}


class Versions(unittest.TestCase):
    def test_a_ordem(self):
        order = ["2025.12.9", "2026.1.0b2", "2026.1.0", "2026.1.3", "2026.2.0.dev20260101", "2026.2.0", "2026.12.2"]
        self.assertEqual(sorted(reversed(order), key=A.version), order)
        self.assertEqual(A.version("2026.01"), A.version("2026.1.0"))
        for x in (None, "", "17.1", "N/A", "September 5, 2023"):
            self.assertIsNone(A.version(x))

    def test_as_faixas_escritas_a_mao(self):
        for vulnerable, fixed_versions, waits in (
                ("< 2026.6.0", "2026.6.0", ("", "2026.6.0")), ("<2026.3.2", "2026.3.2", ("", "2026.3.2")), ("≤ 2026.5.2", "2026.5.3", ("", "2026.5.3")),
                ("2025.02 to 2026.01", "2026.01", ("2025.2.0", "2026.1.0")), ("2025.1.0 to 2025.10.1", "2025.10.2 and newer", ("2025.1.0", "2025.10.2")),
                ("2025.1.4<", ">2026.06", ("2025.1.4", "2026.6.1")), (">= 2026.1.0, < 2026.4.1", ">= 2026.4.1", ("2026.1.0", "2026.4.1")),
                ("> 2026.1.0", "2026.4.1", ("2026.1.0", "2026.4.1")), ("", "2026.4.1", ("", "2026.4.1"))):
            with self.subTest(vulneravel=vulnerable):
                src, until = A.band(vulnerable, fixed_versions)
                self.assertEqual((A.spelled_out(src) if src else "", A.spelled_out(until)), waits)
        for fixed_versions in ("N/A", "", None, "17.2", "September 5, 2023"):
            self.assertIsNone(A.band("< 2026.6.0", fixed_versions), "sem a versão que corrige, não há o que atualizar")


class Lists(unittest.TestCase):
    def test_so_os_alertas_do_proprio_home_assistant(self):
        self.assertEqual(A.of_alerts([alert(), alert(packages=("nuvem_exemplo",)), alert(fixed=None), {"homeassistant": 1, "integrations": [1]}, "x"]),
                         [{"de": "", "corrigido": "2026.12.2", "seguranca": True}])
        self.assertEqual(A.of_alerts([alert("2026.8.1", title="Database problem", affected_from_version="2026.8.0")]), [{"de": "2026.8.0", "corrigido": "2026.8.1", "seguranca": False}])
        self.assertEqual(A.of_alerts({"mudou": 1}), [])

    def test_so_as_falhas_graves_do_core(self):
        they_stay = [failure(), failure(name="homeassistant", where="pip"), failure(name="", where="Home Assistant Core"), failure(severity="critical")]
        self.assertEqual(len(A.of_failures(they_stay)), 4)
        for outside in (failure(severity="medium"), failure(severity="low"), failure(state="withdrawn"), failure(withdrawn_at="2026-01-01T00:00:00Z"), failure(name="Home Assistant Companion app", where="android"),
                     failure(name="Home Assistant Supervisor", fixed_versions="2026.03.2"), failure(name="Home Assistant Operating System"), failure(name="Home Assistant", where="ios"), failure(fixed_versions="N/A"),
                     failure(vulnerabilities=[None, {"package": None}]), failure(vulnerabilities=None), "x"):
            self.assertEqual(A.of_failures([outside]), [], outside)
        self.assertEqual(A.of_failures({"message": "API rate limit exceeded"}), [])

    def test_the_names_come_from_the_address(self):
        self.assertEqual(A.core_names(), {"homeassistant", "homeassistantcore"})
        data = {**S.tables.OTHERS.data("service-addresses"), "ha_advisories": "https://api.github.com/repos/home-assistant/nucleo/security-advisories"}
        S.tables.check_services(data)
        with mock.patch.object(S.tables, "address", data.get):
            self.assertEqual(len(A.of_failures([failure(name="Home Assistant Nucleo"), failure(name="Home Assistant Core")])), 1)
        for bad in ("https://api.github.com/repos/outra-pessoa/core/security-advisories", "http://api.github.com/repos/home-assistant/core/security-advisories", "https://api.github.com/repos/home-assistant/core",
                    "https://exemplo.org/repos/home-assistant/core/security-advisories"):
            with self.subTest(bad), self.assertRaises(ValueError):
                S.tables.check_services({**data, "ha_advisories": bad})
        with self.assertRaises(ValueError):
            S.tables.check_services({**data, "ha_alerts": "https://alertas.exemplo.org/alerts.json"})
        with self.assertRaises(ValueError):
            S.tables.check_services({**data, "safe_browsing_advisory": "https://exemplo.org/safe-browsing"})

    def test_o_que_atinge_a_casa(self):
        items = A.of_alerts([alert()]) + A.of_failures([failure("2025.1.0 to 2025.10.1", "2025.10.2"), failure()])
        self.assertIsNone(A.reaches("2026.12.2", items), "já atualizada")
        self.assertEqual(A.reaches("2026.12.2b1", items)["corrigido"], "2026.12.2", "a de teste vem antes da final")
        self.assertEqual(A.reaches("2025.10.0", items), {"corrigido": "2026.12.2", "seguranca": True}, "a que resolve todas")
        self.assertEqual(A.reaches("2024.5.0", items[1:]), {"corrigido": "2026.6.0", "seguranca": True}, "antes do começo de uma delas")
        self.assertIsNone(A.reaches(None, items), "sem saber a versão da casa")
        self.assertIsNone(A.reaches("2024.5.0", items[1:2]))

    def test_a_frase(self):
        self.assertEqual(A.sentence({"corrigido": "2026.12.2", "seguranca": True}), "A 2026.12.2 corrige uma falha de segurança grave da versão da casa.")
        self.assertEqual(A.sentence({"corrigido": "2026.8.1", "seguranca": False}), "A 2026.8.1 corrige um problema grave da versão da casa.")

    def test_o_pedido_nao_leva_nada_da_casa(self):
        requests = []

        def open_(req, timeout):
            requests.append((req.full_url, dict(req.header_items()), req.data))
            return io.BytesIO(b"[]")
        with mock.patch.object(A.urllib.request, "urlopen", open_):
            self.assertEqual([A.download(A.address(k)) for k in A.ALL_LISTS], [[], []])
        self.assertEqual([p[0] for p in requests], ["https://alerts.home-assistant.io/alerts.json", "https://api.github.com/repos/home-assistant/core/security-advisories?state=published&per_page=100"])
        self.assertTrue(all(p[1:] == ({"Accept": "application/json", "User-agent": "Mozilla/5.0"}, None) for p in requests), requests)


class StoredList(unittest.TestCase):
    def setUp(self):
        self.file = os.path.join(temp_folder(self), "alertas_ha.json")
        self.site = {"alertas": [alert()], "falhas": [failure()]}
        self.read_items, self.log, self.t, self.time = [], [], 1_000_000.0, NOON
        self.a = self.new_one()

    def new_one(self):
        return A.Alerts(self.file, lambda *a: self.log.append(" ".join(map(str, a))), self.download, lambda: self.t, lambda: self.time)

    def download(self, url):
        k = next(k for k in A.ALL_LISTS if A.address(k) == url)
        self.read_items.append(k)
        if isinstance(self.site[k], Exception):
            raise self.site[k]
        return self.site[k]

    def test_uma_vez_por_dia(self):
        self.assertIsNone(self.a.to("2026.12.1"), "nada lido ainda")
        self.a.check()
        self.a.check()
        self.assertEqual(self.read_items, ["alertas", "falhas"])
        self.a = self.new_one()  # o app reiniciou
        self.a.check()
        self.assertEqual(len(self.read_items), 2, "guardadas no arquivo")
        self.assertEqual(self.a.to("2026.12.1"), {"corrigido": "2026.12.2", "seguranca": True})
        self.t += A.DAY_MON
        self.site["alertas"] = []
        self.a.check()
        self.assertEqual(len(self.read_items), 4)
        self.assertIsNone(self.a.to("2026.12.1"), "o alerta saiu da lista")
        self.t -= 10 * A.DAY_MON
        self.a.check()
        self.assertEqual(len(self.read_items), 6, "o relógio voltou: lê de novo")

    def test_sem_internet(self):
        self.site["falhas"] = OSError("sem rede")
        self.a.check()
        self.a.check()
        self.assertEqual(self.read_items, ["alertas", "falhas", "falhas"], "a que veio espera um dia; a outra, a próxima hora")
        self.assertEqual(self.log, ["Correção urgente do Home Assistant: não consegui ler a lista de falhas: sem rede"], "no registro, uma vez")
        self.assertEqual(self.a.to("2026.12.1")["corrigido"], "2026.12.2")
        self.site.update(alertas=OSError(), falhas={"message": "API rate limit exceeded"})
        self.t += A.DAY_MON
        self.a.check()
        self.assertEqual(self.a.to("2026.12.1")["corrigido"], "2026.12.2", "vale o que já se sabia")
        self.site.update(alertas=[], falhas=[failure()])
        self.a.check()
        self.assertEqual(self.a.to("2026.5.0")["corrigido"], "2026.6.0")

    def test_days_without_reading(self):
        self.site["falhas"] = OSError("sem rede")
        self.a.check()
        self.t += (A.STALE_DAYS - 1) * A.DAY_MON
        self.a.check()
        self.assertEqual(self.a.stale_since(), "", "um dia ou dois fora do ar não preocupam ninguém")
        self.t += A.DAY_MON
        self.assertEqual(self.new_one().stale_since(), datetime.fromtimestamp(1_000_000).strftime("%Y-%m-%d"), "o app reiniciou, e o primeiro dia continua")
        self.site["falhas"] = [failure()]
        self.a.check()
        self.assertEqual(self.a.stale_since(), "", "voltou")

    def test_a_list_with_another_shape_is_not_read(self):
        self.site["alertas"] = [{"titulo": "Exemplo", "integracoes": []}]
        self.a.check()
        self.assertIn("a lista mudou de formato", self.log[0])
        self.site["alertas"] = []
        self.a.check()
        self.assertEqual(self.a._read()["alertas_sem_ler_desde"], 0, "nenhum alerta hoje é uma resposta boa")

    def test_o_arquivo_estragado(self):
        for d in ("não é json", json.dumps([1]), json.dumps({"alertas": 3, "falhas": [1, {"corrigido": "x"}, {"corrigido": "2026.1.0", "de": "y"}], "alertas_em": True, "avisado": "z"})):
            with open(self.file, "w", encoding="utf-8") as f:
                f.write(d)
            self.assertIsNone(self.a.to("2020.1.0"))
            self.assertEqual(self.a._read()["alertas_em"], 0)
        with mock.patch.object(A.C, "_write_json", side_effect=OSError("disco cheio")):
            self.a.check()
        self.assertIn("disco cheio", self.log[-1])

    def test_o_mesmo_avisa_uma_vez_so(self):
        were, u = [], {"corrigido": "2026.12.2", "seguranca": True}
        send = lambda: were.append(1) or True  # noqa: E731
        self.assertFalse(self.a.notify(None, send))
        self.time = NOON.replace(hour=3)
        self.assertFalse(self.a.notify(u, send), "de madrugada, espera")
        self.time = NOON
        self.assertFalse(self.a.notify(u, lambda: False), "nenhum celular recebeu: tenta de novo")
        self.assertTrue(self.a.notify(u, send))
        self.assertFalse(self.a.notify(u, send))
        self.assertFalse(self.new_one().notify({"corrigido": "2026.6.0", "seguranca": True}, send), "a que ele já mandou resolve essa também")
        self.assertTrue(self.a.notify({"corrigido": "2027.1.1", "seguranca": True}, send), "uma correção nova")
        self.assertEqual(len(were), 2)
        self.a.check()
        self.assertEqual(self.a._read()["avisado"], "2027.1.1", "ler as listas não esquece")


class InServer(Base):
    FOLKS = [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["mobile_app_ana"]}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto", "celulares": ["mobile_app_beto"]},
             {"id": "person.carla", "nome": "Carla", "usuario": "u-carla", "celulares": []}, {"id": "person.davi", "nome": "Davi", "usuario": "", "celulares": ["mobile_app_davi"]}]
    LOGINS = [{"id": "u-ana", "is_owner": True, "group_ids": ["system-admin"]}, {"id": "u-beto", "group_ids": ["system-users"]}, {"id": "u-carla", "group_ids": ["system-admin"]}]
    HOME_UP_TO_DATE = {"ligado": True, "listas": [{"id": "c1", "nome": "Casa em dia", "pronta": "casa_em_dia", "bloco": "esq_meio", "ligada": True}]}

    def setUp(self):
        super().setUp()
        self.sent_posts, self.read_items, self.version, self.logins = [], [], "2026.12.1", self.LOGINS
        file = os.path.join(temp_folder(self), "alertas_ha.json")

        def download(url):
            self.read_items.append(url)
            return [alert()] if "alerts" in url else [failure()]

        def ha_get(full_path, timeout=10):
            if isinstance(self.version, Exception):
                raise self.version
            return {"version": self.version} if full_path == "/config" else []

        def command(url, token, cmd, timeout=10):
            if isinstance(self.logins, Exception):
                raise self.logins
            return self.logins if cmd["type"] == "config/auth/list" else {}
        for p in (mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_ALERTS", A.Alerts(file, S.log, download, now=lambda: NOON)), mock.patch.object(S, "ha_get", ha_get),
                  mock.patch.object(S.ws_ha, "ask", command), mock.patch.object(S, "people_with_phone", lambda force=False: self.FOLKS), mock.patch.object(S, "shortcut", lambda: "/app/abc_correria"), mock.patch.object(S, "exposed_assist", lambda: None),
                  mock.patch.object(S, "ha_post", lambda c, body, *a: self.sent_posts.append((c, body)))):
            p.start()
            self.addCleanup(p.stop)
        S._ha_version.update(t=0.0, v="")
        self.addCleanup(S._ha_version.update, t=0.0, v="")

    def test_desligado_nao_sai_para_a_internet(self):
        self.assertIs(S.load_config()["urgente_aviso"], False, "de início, desligado")
        S.write_config({"quadros_on": True, "quadro": {"listas": [dict(self.HOME_UP_TO_DATE["listas"][0], ligada=False)]}})
        S.check_urgent()
        S.write_config({"quadros_on": False, "quadro": self.HOME_UP_TO_DATE})
        S.check_urgent()
        with mock.patch.object(S, "TOKEN", ""):
            S.write_config({"urgente_aviso": True})
            S.check_urgent()
            self.assertIsNone(S.urgent_fix())
        self.assertEqual((self.read_items, self.sent_posts), ([], []))

    def test_so_com_o_quadro_mostra_sem_avisar(self):
        S.write_config({"quadros_on": True, "quadro": self.HOME_UP_TO_DATE})
        S.check_urgent()
        self.assertEqual((len(self.read_items), self.sent_posts), (2, []))
        self.assertEqual(S._board_readings(lambda *p: "casa_em_dia" in p)["casa:urgente"], {"corrigido": "2026.12.2", "seguranca": True})
        self.assertIn("Atualize o Home Assistant hoje. A 2026.12.2 corrige uma falha de segurança grave da versão da casa.", S.HOME.upkeep())
        self.version = "2026.12.2"
        S._ha_version["t"] = 0.0
        self.assertIsNone(S.urgent_fix(), "atualizou: a linha some")
        self.assertNotIn("Atualize o Home Assistant", S.HOME.upkeep())

    def test_o_aviso_vai_para_quem_administra_uma_vez(self):
        S.write_config({"urgente_aviso": True})
        S.check_urgent()
        S.check_urgent()
        self.assertEqual(self.sent_posts, [("/services/notify/mobile_app_ana", {
            "title": "CorrerIA · ⚠️ Atualize o Home Assistant hoje", "message": "A 2026.12.2 corrige uma falha de segurança grave da versão da casa.",
            "data": {"tag": "correria-urgente", "group": "correria-urgente", "channel": "Correção urgente", "notification_icon": "mdi:lightning-bolt",
                     "url": "/config/updates", "clickAction": "/config/updates"}})])

    def test_o_que_nao_deu_fica_para_a_hora_seguinte(self):
        S.write_config({"urgente_aviso": True})
        self.logins = OSError("reiniciando")
        S.check_urgent()
        self.assertEqual(self.sent_posts, [])
        self.logins = self.LOGINS[1:]
        S.check_urgent()
        self.assertEqual(self.sent_posts, [], "quem administra está sem celular")
        self.version, self.logins = OSError("reiniciando"), self.LOGINS
        S.check_urgent()
        self.assertEqual(self.sent_posts, [], "sem saber a versão da casa, nada")
        self.version = "2026.12.1"
        S.check_urgent()
        self.assertEqual(len(self.sent_posts), 1)

    def test_the_screen_says_it_cannot_read(self):
        with mock.patch.object(S.HA_ALERTS, "stale_since", lambda: "2026-12-20"):
            self.assertNotIn("urgente_sem_ler", S.app_state()["avisos"], "desligado, ninguém procura")
            S.write_config({"urgente_aviso": True})
            self.assertEqual(S.app_state()["avisos"]["urgente_sem_ler"], "2026-12-20")
            S.write_config({"urgente_aviso": False, "quadros_on": True, "quadro": self.HOME_UP_TO_DATE})
            read = S._board_readings(lambda *p: "casa_em_dia" in p)
            self.assertEqual(read["casa:urgente_sem_ler"], "2026-12-20")
            self.assertIn({"nome": "Falhas graves do Home Assistant", "valor": "sem resposta desde 20/12"}, Q.model_rows("casa_em_dia", [], {}, read))
        S.write_config({"urgente_aviso": True})
        self.assertNotIn("urgente_sem_ler", S.app_state()["avisos"], "em dia")

    def test_a_chave(self):
        with mock.patch.object(S, "check_urgent") as checks:
            st, e = self.j("/api/config", {"urgente_aviso": True})
            self.assertEqual((st, e["avisos"]["urgente"]), (200, True))
            self.assertTrue(waits(lambda: checks.called), "ligou: confere agora")
            self.assertEqual(self.j("/api/config", {"urgente_aviso": 1}), (400, {"erro": "Ligado ou desligado."}))
            self.assertIs(json.loads(S.options_text())["aviso_correcao_urgente"], True)
            self.assertEqual(S.change_options({"aviso_correcao_urgente": False}), "Opções mudadas: o aviso de correção urgente do Home Assistant desligado.")
        self.assertIs(S.load_config()["urgente_aviso"], False)
        self.assertEqual(S.CHANGE_OPTIONS_F["entrada"]["properties"]["aviso_correcao_urgente"], {"type": "boolean"})
        self.assertNotIn("alertas_ha.json", S.backups.FILES)

    def test_a_tela_diz_para_quem_vai(self):
        self.assertNotIn("urgente", S.people_of_notice("u-ana"), "desligado, não pergunta")
        S.write_config({"urgente_aviso": True})
        self.assertEqual(S.people_of_notice("u-ana")["urgente"], ["Ana"])
        self.logins = OSError("fora")
        r = S.people_of_notice("u-ana")
        self.assertEqual(("urgente" in r, len(r["pessoas"])), (False, 4), "sem a resposta, as pessoas continuam")

    def test_o_laco_chama_de_hora_em_hora(self):
        class End(Exception):
            pass
        laps, when = [], []

        def snooze(_s):
            waits(lambda: len(when) >= (len(laps) + 57) // 60)
            laps.append(1)
            if len(laps) >= 64:
                raise End
        nothing_val = lambda *a, **k: None  # noqa: E731
        with mock.patch.multiple(S, sensors_iteration=nothing_val, notify_rounds=nothing_val, notify_summary=nothing_val, check_rounds=nothing_val, clear_stale_conversations=nothing_val, check_models=nothing_val, auto_backup=nothing_val,
                                 watch_apps=nothing_val, check_urgent=lambda: when.append(len(laps))), mock.patch.object(S.time, "sleep", snooze), self.assertRaises(End):
            S.sensors_loop()
        self.assertEqual(when, [2, 62])


class OnBoard(unittest.TestCase):
    U = {"corrigido": "2026.12.2", "seguranca": True}

    @staticmethod
    def update(title, new_one, is_enabled="on"):
        return {"entity_id": f"update.{title.lower().replace(' ', '_')}", "state": is_enabled, "attributes": {"title": title, "latest_version": new_one, "friendly_name": title}}

    def rows(self, states, u=U):
        return [(x["nome"], x["valor"]) for x in Q._home_up_to_date(states, datetime(2026, 12, 26, tzinfo=timezone.utc), urgent=u)]

    def test_o_home_assistant_vem_primeiro(self):
        apps = [self.update(f"App {i}", f"1.{i}.0") for i in range(5)]
        self.assertEqual(self.rows(apps + [self.update("Home Assistant Core", "2026.12.3")]),
                         [("Atualizações", "6"), ("Home Assistant", "Atualize hoje · 2026.12.3"), ("App 0", "1.0.0"), ("App 1", "1.1.0"), ("App 2", "1.2.0"), ("Automações desligadas", "nenhuma")])
        self.assertEqual(self.rows([]), [("Atualizações", "1"), ("Home Assistant", "Atualize hoje · 2026.12.2"), ("Automações desligadas", "nenhuma")], "a atualização pulada ou sem a entidade")
        self.assertEqual(self.rows([self.update("Home Assistant Core", "2026.11.0")])[1][1], "Atualize hoje · 2026.12.2", "a entidade ainda não viu a nova")
        self.assertEqual(self.rows([self.update("Home Assistant Core", "2026.12.3")], None)[:2], [("Atualizações", "1"), ("Home Assistant Core", "2026.12.3")], "sem a falha, a linha de sempre")
        l = Q.model_rows("casa_em_dia", [], {}, {"casa:urgente": self.U})[1]
        self.assertEqual((l["tom"], l["urgente"]), ("atrasado", self.U))


def waits(done, sec=5):
    until = A.time.monotonic() + sec
    while not done() and A.time.monotonic() < until:
        A.time.sleep(0.01)
    return done()


if __name__ == "__main__":
    unittest.main()
