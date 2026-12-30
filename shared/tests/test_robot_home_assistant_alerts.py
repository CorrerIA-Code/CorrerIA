"""A conferência semanal das duas listas de falhas do Home Assistant, com listas de mentira no formato das de verdade."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import fetch  # noqa: E402
import home_assistant_alerts as alert_list  # noqa: E402
import update  # noqa: E402

with open(os.path.join(ROOT, "shared", "tables", "service-addresses.json"), encoding="utf-8") as f:
    ADDRESSES = json.load(f)["data"]


def flaw(name="Home Assistant Core", ecosystem="", severity="high", fixed="2026.6.0", mark="GHSA-exem-plo0-0000"):
    return {"ghsa_id": mark, "html_url": f"https://github.com/exemplo/{mark}", "severity": severity, "state": "published", "withdrawn_at": None,
            "vulnerabilities": [{"package": {"ecosystem": ecosystem, "name": name}, "vulnerable_version_range": "< 2026.6.0", "patched_versions": fixed}]}


class HomeAssistantAlertsTest(unittest.TestCase):
    def setUp(self):
        self.alert_list = [{"title": "Exemplo", "integrations": [{"package": "homeassistant"}], "homeassistant": {"resolved_in_version": "2026.12.2"}}, {"title": "Outro", "integrations": []}]
        self.flaws = [flaw(), flaw("", "Home Assistant Core"), flaw("Home Assistant Companion app", "ios"), flaw("Home Assistant Supervisor"), flaw(severity="medium", fixed="N/A")]
        self.asked = []

    def get(self, url):
        self.asked.append(url)
        return json.dumps(self.alert_list if url == ADDRESSES["ha_alerts"] else self.flaws).encode()

    def run_it(self, get=None):
        run = update.WEEKLY[update.HOME_ASSISTANT]
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            return run(folder, "2026-12-30", True, review=lambda _folder, _today: alert_list.review(ADDRESSES, get or self.get))

    def test_everything_in_place(self):
        self.assertEqual(self.run_it(), ([], [], ""))
        self.assertEqual(self.asked, [ADDRESSES["ha_alerts"], ADDRESSES["ha_advisories"] + "?state=published&per_page=100"])

    def test_an_unknown_name_becomes_one_issue(self):
        self.flaws += [flaw("Home Assistant Nucleo"), flaw("home-assistant nucleo")]
        found = self.run_it()[0]
        self.assertEqual([x["mark"] for x in found], ["ha-alerts name homeassistantnucleo"], "o mesmo nome, uma vez só")
        self.assertIn("«Home Assistant Nucleo»", found[0]["title"])

    def test_a_fix_nobody_can_read(self):
        self.flaws.append(flaw(fixed="na próxima versão", mark="GHSA-exem-plo0-0009"))
        found = self.run_it()[0]
        self.assertEqual([x["mark"] for x in found], ["ha-alerts range GHSA-exem-plo0-0009"])
        self.assertIn("na próxima versão", found[0]["body"])

    def test_a_list_that_changed(self):
        for name, value, said in (("alert_list", [{"titulo": "x"}], "não tem mais os campos"), ("alert_list", {"message": "x"}, "não tem mais os campos"), ("flaws", [{"severity": "high"}], "não tem mais os campos"),
                                  ("flaws", [flaw("Home Assistant Supervisor")], "nenhuma falha da lista é do próprio Home Assistant")):
            self.setUp()
            setattr(self, name, value)
            with self.subTest(said=said, name=name):
                found = self.run_it()[0]
                self.assertEqual((len(found), found[0]["title"]), (1, "Falhas do Home Assistant: não entendi a página"))
                self.assertIn(said, found[0]["body"])
        self.assertIn("não veio uma lista", self.run_it(lambda url: b"<html>")[0][0]["body"])

    def test_a_site_that_did_not_answer(self):
        def offline(_url):
            raise fetch.FetchError("sem resposta (TimeoutError)")
        self.assertEqual(self.run_it(offline), ([], ["Falhas do Home Assistant: sem resposta (TimeoutError)"], ""))

    def test_the_module_reads_the_same_names(self):
        """O módulo e o robô reconhecem o Core pelo mesmo endereço."""
        self.assertEqual(alert_list.core_names(ADDRESSES["ha_advisories"]), {"homeassistant", "homeassistantcore"})
        with self.assertRaises(fetch.WrongPage):
            alert_list.core_names("https://exemplo.org/falhas")
        self.assertTrue(all(fetch.allowed(ADDRESSES[name]) for name in (alert_list.ALERTS, alert_list.ADVISORIES)))


if __name__ == "__main__":
    unittest.main()
