"""As tabelas que mudam por fora (python/live_tables.py): a mais nova vale, a que não confere não entra, e sem internet fica a que estava. E as que vão
com os módulos (tables/) têm a forma que cada um espera."""
import contextlib
import datetime
import http.server
import json
import os
import tempfile
import threading
import unittest

from shared import internet, live_tables

SHARED = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DAY = 86400
NOW = datetime.datetime(2026, 12, 29, 12).timestamp()


def table(updated, value, name="taxes"):
    return {"name": name, "updated": updated, "source": "https://exemplo.org", "data": {"value": value}}


def valid(data):
    if not isinstance(data, dict) or not isinstance(data.get("value"), int):
        raise ValueError("o valor")


class LiveTablesTest(unittest.TestCase):
    def setUp(self):
        internet.LOCAL_TEST_NETWORK = True
        self.addCleanup(setattr, internet, "LOCAL_TEST_NETWORK", False)
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.bundled, self.saved = os.path.join(self.folder.name, "a"), os.path.join(self.folder.name, "b")
        os.makedirs(self.bundled)
        self.write(self.bundled, table("2026-12-01", 1))
        self.reply, self.asked, self.now, self.said, self.changed = table("2026-12-20", 2), [], NOW, [], []
        test = self

        class Site(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                test.asked.append((self.path, dict(self.headers)))
                body = test.reply if isinstance(test.reply, bytes) else json.dumps(test.reply).encode()
                self.send_response(404 if test.reply is None else 200)
                self.end_headers()
                with contextlib.suppress(OSError):
                    self.wfile.write(body)

            def log_message(self, *a):
                pass
        site = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=site.serve_forever, daemon=True).start()
        self.addCleanup(site.server_close)
        self.addCleanup(site.shutdown)
        self.base = f"http://127.0.0.1:{site.server_address[1]}"

    def write(self, folder, t):
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "taxes.json"), "w", encoding="utf-8") as f:
            json.dump(t, f)

    def tables(self):
        return live_tables.LiveTables({"taxes": valid}, self.bundled, self.saved, log=lambda *a: self.said.append(" ".join(a)), changed=self.changed.append,
                                    base=self.base, clock=lambda: self.now)

    def test_a_do_modulo_vale_ate_vir_uma_mais_nova(self):
        t = self.tables()
        self.assertEqual((t.data("taxes"), t.updated("taxes")), ({"value": 1}, "2026-12-01"))
        self.assertEqual(t.refresh(), {"changed": ["taxes"], "failed": []})
        self.assertEqual(t.list({"taxes": "Impostos"}), [{"nome": "Impostos", "conferida": "2026-12-20", "fonte": "https://exemplo.org"}])
        self.assertEqual((t.data("taxes"), self.changed), ({"value": 2}, ["taxes"]))
        self.assertEqual(self.asked[0][0], "/taxes.json")
        self.assertNotIn("Cookie", self.asked[0][1])
        self.assertEqual(self.tables().data("taxes"), {"value": 2}, "depois de reiniciar, a baixada continua valendo")

    def test_uma_vez_por_dia_e_de_novo_em_6_horas_quando_falha(self):
        t = self.tables()
        t.refresh()
        os.utime(os.path.join(self.saved, "taxes.json"), (NOW, NOW))
        for self.now in (NOW + 0.5 * DAY, NOW + 0.9 * DAY):
            self.assertEqual((t.refresh(), self.tables().refresh()), ({"changed": [], "failed": []},) * 2)
        self.assertEqual(len(self.asked), 1)
        self.now, self.reply = NOW + DAY, None
        t.refresh()
        self.now += 5 * 3600
        t.refresh()
        self.assertEqual(len(self.asked), 2, "falhou há menos de 6 horas")
        self.now += 3600
        t.refresh()
        self.assertEqual(len(self.asked), 3)
        self.assertEqual(t.data("taxes"), {"value": 2})
        self.assertIn("fica a de 2026-12-20", self.said[-1])

    def test_a_que_se_le_todo_dia(self):
        def daily():
            return live_tables.LiveTables({"taxes": valid}, self.bundled, self.saved, base=self.base, clock=lambda: self.now, every=DAY)
        daily().refresh()
        os.utime(os.path.join(self.saved, "taxes.json"), (NOW, NOW))
        for self.now, times in ((NOW + 0.9 * DAY, 1), (NOW + DAY, 2)):
            daily().refresh()
            self.assertEqual(len(self.asked), times)

    def test_a_que_nao_confere_nao_entra(self):
        t = self.tables()
        for self.reply in (table("2026-12-20", "2"), table("2027-01-20", 2), table("ontem", 2), table("2026-12-20", 2, "outra"), b"<html>", b"[]", b" " * (3 * 1024 * 1024)):
            self.assertEqual(t.refresh(force=True), {"changed": [], "failed": ["taxes"]})
            self.assertEqual(t.data("taxes"), {"value": 1})
        self.assertFalse(os.path.exists(os.path.join(self.saved, "taxes.json")))
        self.reply = table("2026-11-01", 9)
        self.assertEqual(t.refresh(force=True), {"changed": [], "failed": []}, "a mais velha não troca a do módulo")
        self.assertEqual(t.data("taxes"), {"value": 1})

    def test_corrected_twice_on_the_same_day(self):
        t = self.tables()
        t.refresh()
        self.assertEqual(t.data("taxes"), {"value": 2})
        self.reply = table("2026-12-20", 3)
        self.assertEqual(t.refresh(force=True)["changed"], ["taxes"])
        self.assertEqual((t.data("taxes"), self.tables().data("taxes")), ({"value": 3},) * 2, "vale já, e também depois de reiniciar")
        self.assertEqual(t.refresh(force=True)["changed"], [], "igual, não é nova")

    def test_the_one_that_came_with_the_module_counts_with_a_late_clock(self):
        self.now = NOW - 400 * DAY
        self.assertEqual(self.tables().data("taxes"), {"value": 1}, "um aparelho que ligou sem internet, com o relógio atrasado")

    def test_o_modulo_novo_traz_uma_mais_nova_do_que_a_baixada(self):
        self.write(self.saved, table("2026-11-01", 9))
        self.assertEqual(self.tables().data("taxes"), {"value": 1})
        with open(os.path.join(self.saved, "taxes.json"), "w", encoding="utf-8") as f:
            f.write("{")
        self.assertEqual(self.tables().data("taxes"), {"value": 1}, "um arquivo estragado não derruba o módulo")


# As que não vêm do governo; as frases dos bancos não estão em página nenhuma: a fonte é a própria tabela, no GitHub
SOURCES = {"calendar-services.json": r"^https://www\.home-assistant\.io/integrations/", "service-errors.json": r"^https://learn\.microsoft\.com/en-us/entra/identity-platform/reference-error-codes$", "ai-errors.json": r"^https://ai\.google\.dev/gemini-api/docs/troubleshooting$", "service-limits.json": r"^https://developers\.google\.com/notebook/docs/rate-limits$", "known-networks.json": r"^https://platform\.claude\.com/docs/en/api/ip-addresses$", "starting-models.json": r"^https://github\.com/CorrerIA-Code/\.github/", "streamings.json": r"^https://github\.com/CorrerIA-Code/\.github/", "savings-rule.json": r"^https://www2\.camara\.leg\.br/", "card-iof.json": r"^https://www2\.camara\.leg\.br/",
           "suggested-names.json": r"^https://github\.com/CorrerIA-Code/\.github/", "video-sites.json": r"^https://github\.com/CorrerIA-Code/\.github/", "speech-privacy.json": r"^https://ai\.google\.dev/gemini-api/terms$", "robot-walls.json": r"^https://developers\.cloudflare\.com/",
           "ai-prices.json": r"^https://platform\.claude\.com/", "airports.json": r"^https://ourairports\.com/", "home-limits.json": r"^https://www\.epa\.gov/",
           "holidays.json": r"^https://brasilapi\.com\.br/", "service-addresses.json": r"^https://github\.com/CorrerIA-Code/\.github/", "api-versions.json": r"^https://github\.com/CorrerIA-Code/\.github/", "google-limits.json": r"^https://developers\.google\.com/",
           "bank-notices.json": r"^https://github\.com/CorrerIA-Code/\.github/", "scam-signs.json": r"^https://registro\.br/", "whatsapp-price.json": r"^https://developers\.facebook\.com/",
           "consumer-law.json": r"^https://www2\.camara\.leg\.br/", "amazon-app.json": r"^https://github\.com/chemelli74/aioamazondevices$", "store-codes.json": r"^https://github\.com/lutris/lutris$", "google-photos.json": r"^https://github\.com/eyalgal/album_slideshow$",
           "ai-models.json": r"^https://ai\.google\.dev/", "giveaway-stores.json": r"^https://www\.gamerpower\.com/", "windows-zones.json": r"^https://github\.com/unicode-org/cldr$", "weather-codes.json": r"^https://www\.weatherapi\.com/docs/", "phone-codes.json": r"^https://github\.com/google/libphonenumber$", "browser.json": r"^https://versionhistory\.googleapis\.com/", "openrouter-limits.json": r"^https://openrouter\.ai/docs/", "receipt-portals.json": r"^https://nfce\.encat\.org/",
           "appliance-states.json": r"^https://github\.com/home-assistant/core/", "mail-servers.json": r"^https://github\.com/thunderbird/autoconfig/", "push-services.json": r"^https://chromium\.googlesource\.com/",
           **dict.fromkeys(("stores.json", "subscriptions.json", "flyer-sites.json", "parcel-phrases.json"), r"^https://github\.com/CorrerIA-Code/\.github/")}


class PageTest(unittest.TestCase):
    def test_what_is_the_address_of_a_page(self):
        for url, domain, good in (("https://www.loja.com.br/a?b=c", "", True), ("https://nota.sc.gov.br/x", "sc.gov.br", True), ("https://sc.gov.br", "sc.gov.br", True), ("https://nota.sc.gov.br.exemplo.com/", "sc.gov.br", False),
                                  ("https://outrosc.gov.br/", "sc.gov.br", False), ("http://www.loja.com.br/", "", False), ("https://127.0.0.1/", "", False), ("https://localhost/", "", False), ("https://ana:1@loja.com.br/", "", False),
                                  ("https://loja.com.br:8080/", "", False), ("https://loja.com.br/a b", "", False), ("https://loja.com.br/é", "", False), ("javascript:alert(1)", "", False), (None, "", False), ("https://loja.com.br/" + "a" * 300, "", False)):
            with self.subTest(url=url):
                self.assertIs(live_tables.is_page(url, domain), good)
        self.assertTrue(live_tables.is_page("http://nota.sc.gov.br/", "sc.gov.br", ("https", "http")))


class BundledTest(unittest.TestCase):
    def test_cada_tabela_diz_o_nome_o_dia_e_a_fonte(self):
        folder = os.path.join(SHARED, "tables")
        names = sorted(os.listdir(folder))
        self.assertGreaterEqual(len(names), 4)
        for n in names:
            with self.subTest(n), open(os.path.join(folder, n), encoding="utf-8") as f:
                t = json.load(f)
                self.assertEqual(t["name"] + ".json", n)
                datetime.date.fromisoformat(t["updated"])
                self.assertRegex(t["source"], SOURCES[n] if n in SOURCES else r"^https://[^/]+\.gov\.br/")
                self.assertTrue(t["about"])

    def test_the_data_of_the_one_that_came_with_the_module(self):
        with open(os.path.join(SHARED, "tables", "browser.json"), encoding="utf-8") as f:
            self.assertEqual(live_tables.bundled("browser"), json.load(f)["data"])
        with self.assertRaises(FileNotFoundError):
            live_tables.bundled("no-such-table")

    def test_what_is_a_day(self):
        for value, good in (("2026-12-30", True), ("2024-02-29", True), ("2026-02-29", False), ("20261230", False), ("2026-12-30T10:00", False), ("", False), (None, False), (20261230, False)):
            with self.subTest(value=value):
                self.assertIs(live_tables.is_day(value), good)


if __name__ == "__main__":
    unittest.main()
