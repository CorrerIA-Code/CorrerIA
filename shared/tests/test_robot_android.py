"""O lembrete do robô das tabelas sobre o Android dos aplicativos, com as páginas do Google e o repositório de mentira."""
import contextlib
import io
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import android_levels as android  # noqa: E402
import fetch  # noqa: E402
import update  # noqa: E402


class AndroidTest(unittest.TestCase):
    def setUp(self):
        self.targets, self.newest, self.required = {"phone": 40, "watch": 40}, 40, (39, 38)

    def get(self, url):
        app = next((a for a in android.APPS if url == android.BUILD.format(a)), None)
        if app:
            return f"compileSdk {{ version = release(41) }}\n minSdk = 31\n        targetSdk = {self.targets[app]}\n"
        if url == android.VERSIONS:
            levels = [*range(30, self.newest + 1)]
            return "<table><tr><th>Platform Version</th></tr>" + "".join(f'<tr><td><a href="/x">Android {n - 20}</a></td>\n<td><a>{n}</a></td><td><code>NOME_{n}</code></td></tr>' for n in levels) + "</table>"
        return (f"<p>Starting August 31: <b>New apps</b> and app updates must target Android 19 (API level {self.required[0]}) or higher to be submitted to Google Play; except for Wear OS and "
                f"Android Automotive OS apps, which must target Android 18 (API level {self.required[1]}) or higher.</p>")

    def run_it(self, get=None):
        with contextlib.redirect_stdout(io.StringIO()) as log:
            found = update.run_android("", "2026-12-30", True, lambda: android.review(get or self.get))
        return (*found, log.getvalue())

    def test_up_to_date_says_nothing(self):
        found, failed, message, log = self.run_it()
        self.assertEqual((found, failed, message), ([], [], ""))
        self.assertIn("o mais novo é o 40", log)

    def test_a_new_android_came_out(self):
        self.newest = 41
        found = self.run_it()[0]
        self.assertEqual([(x["mark"], x["title"]) for x in found], [("android new 41", "Aplicativos: saiu o Android 21")])
        for part in ("O aplicativo do celular mira o 40.", "O aplicativo do relógio mira o 40.", "versions/21/behavior-changes-21", "android/watch/build.gradle.kts"):
            self.assertIn(part, found[0]["body"])
        self.targets["phone"] = 41
        self.assertNotIn("celular", self.run_it()[0][0]["body"], "só quem ficou para trás")

    def test_the_target_is_too_old_for_google(self):
        self.required = (41, 40)
        found = self.run_it()[0]
        self.assertEqual([x["mark"] for x in found], ["android play phone-41"])
        self.assertIn("O aplicativo do celular mira o nível 40, e o Google Play pede o 41.", found[0]["body"])

    def test_a_page_with_another_shape_and_one_that_did_not_come(self):
        for wrong in (android.VERSIONS, android.REQUIRED, android.BUILD.format("watch")):
            with self.subTest(wrong):
                found, failed, *_ = self.run_it(lambda url, wrong=wrong: "<p>outra coisa</p>" if url == wrong else self.get(url))
                self.assertEqual((found[0]["title"], failed), ("Aplicativos: não entendi a página do Android", []))

        def offline(url):
            raise fetch.FetchError("sem resposta (TimeoutError)")
        self.assertEqual(self.run_it(offline)[:2], ([], ["Android: sem resposta (TimeoutError)"]))

    def test_seven_days_unread_says_no_table_depends_on_it(self):
        body = update.settle({"Android": {"since": "2026-12-20"}}, ["Android: sem resposta"], "2026-12-30", {"Android": (android.VERSIONS, ())})[2][0]["body"]
        self.assertIn("nenhuma tabela depende desta página", body)

    def test_the_repository_has_the_number_where_the_robot_looks(self):
        def get(url):
            with open(os.path.join(ROOT, *url.split("/main/")[1].split("/")), encoding="utf-8") as f:
                return f.read()
        self.assertEqual(set(android.read_targets(get)), set(android.APPS))


if __name__ == "__main__":
    unittest.main()
