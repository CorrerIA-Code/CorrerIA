"""As redes do Claude e da Cloudflare: o que uma lista precisa ter para valer, a leitura uma vez por semana e a lista de antes quando a nova não serve."""
import io
import json
import os
import importlib
import unittest
import unittest.mock as mock
import urllib.error

from tests.base import temp_folder

importlib.import_module("tests.test_server")  # abre o servidor de teste, com o app no caminho

from data import tables
from services import access_log, known_networks as N

V4 = [f"20.{n}.0.0/16" for n in range(10)]
V6 = [f"2a10:{n}::/32" for n in range(1, 7)]
WEEK, HOUR = 7 * 86400, 3600


class Answer(io.BytesIO):
    def __init__(self, text, url):
        super().__init__(text.encode() if isinstance(text, str) else text)
        self.url = url

    def geturl(self):
        return self.url


class TestWhatCounts(unittest.TestCase):
    def refused(self, texts, company=N.CLOUDFLARE, before=()):
        with self.assertRaises(ValueError, msg=str(texts)[:80]):
            N.read(texts, company, before)

    def test_the_bundled_table_is_valid(self):
        data = tables.OTHERS.data(N.TABLE)
        N.check_table(data)
        self.assertEqual((len(N.read(data["cloudflare"], N.CLOUDFLARE)), len(N.read(data["claude"], N.CLAUDE))), (22, 3))

    def test_empty_short_or_huge(self):
        for texts in ([], None, "20.0.0.0/16", {}, [*V4, 5], V4, V6, V4[:7] + V6, V4 + V6[:3], [f"20.{a}.{b}.0/24" for a in range(2) for b in range(150)] + V6):
            self.refused(texts)
        self.assertEqual(len(N.read(V4 + V6, N.CLOUDFLARE)), 16)
        self.refused([], N.CLAUDE)
        self.refused(["2607:6bc0::/48"], N.CLAUDE)

    def test_half_of_the_old_list(self):
        old = N.read([f"20.{n}.0.0/16" for n in range(40)] + V6, N.CLOUDFLARE)
        self.refused(V4 + V6, before=old)
        self.assertEqual(len(N.read([f"20.{n}.0.0/16" for n in range(20)] + V6, N.CLOUDFLARE, old)), 26)

    def test_too_wide(self):
        for bad in ("0.0.0.0/0", "128.0.0.0/1", "20.0.0.0/7", "::/0", "2000::/3", "2a00::/18"):
            self.refused([*V4, *V6, bad])
        self.assertEqual(len(N.read([*V4, *V6, "23.0.0.0/8", "2a20::/19"], N.CLOUDFLARE)), 18, "o /8 e o /19 ainda valem")

    def test_never_inside_the_house(self):
        for bad in ("10.0.0.0/8", "192.168.0.0/24", "172.16.4.0/24", "172.0.0.0/8", "127.0.0.0/8", "169.254.1.0/24", "100.64.0.0/16", "240.0.0.0/8", "224.0.0.0/8", "203.0.113.0/24", "198.18.0.0/16", "0.0.0.0/8",
                    "fd00::/32", "fe80::/64", "::1/128", "::ffff:0:0/96", "::ffff:808:0/112", "64:ff9b::/96", "2002:808::/32", "2001:db8::/32", "ff02::/32"):
            self.refused([*V4, *V6, bad])

    def test_malformed(self):
        for bad in ("20.0.0.1/16", "20.0.0/16", "20.0.0.0/33", "20.0.0.0/-1", "20.0.0.0/255.255.0.0/1", "<html>", "", " ", "2a10::g/32", "20.0.0.0/16;", "1/8\n", "20.0.0.0/٨"):
            self.refused([*V4, *V6, bad])

    def test_a_bad_table_does_not_enter(self):
        good = tables.OTHERS.data(N.TABLE)
        for bad in ([], {}, {**good, "claude": ["0.0.0.0/0"]}, {**good, "claude": []}, {**good, "cloudflare": good["cloudflare"][:5]}, {"cloudflare": good["cloudflare"]}):
            with self.assertRaises(ValueError):
                tables.OTHERS.valid[N.TABLE](bad)


class TestClaudeHosts(unittest.TestCase):
    def check(self, hosts):
        tables.OTHERS.valid[N.TABLE]({**tables.OTHERS.data(N.TABLE), N.CLAUDE_HOSTS: hosts})

    def test_only_a_site_of_the_company(self):
        for good in (["claude.ai"], ["claude.ai", "claude.com", "conectores.claude.com", "claude.app"], ["login.anthropic.com"]):
            self.check(good)
        for bad in ([], "claude.ai", {"claude.ai": 1}, [None], [""], ["com"], ["claude"], ["*.claude.ai"], ["*"], [".claude.ai"], ["claude.ai."], ["https://claude.ai"], ["claude.ai/volta"], ["claude.ai:443"], ["Claude.ai"],
                    ["claude.ai", "exemplo.com"], ["claude.exemplo.com"], ["claude.ai.exemplo.com"], ["claude-login.com"], ["meuclaude.ai"], ["cl\u0430ude.ai"], ["claude.ai\n"], ["-x.claude.ai"], ["claude.ai"] * 11):
            with self.subTest(bad), self.assertRaises(ValueError):
                self.check(bad)

    def test_a_table_from_before_uses_the_ones_of_the_module(self):
        old = {k: v for k, v in tables.OTHERS.data(N.TABLE).items() if k != N.CLAUDE_HOSTS}
        tables.OTHERS.valid[N.TABLE](old)
        with mock.patch.object(tables.OTHERS, "data", lambda name: old):
            self.assertEqual(tables.claude_hosts(), ["claude.ai", "claude.com"])
        with mock.patch.object(tables.OTHERS, "data", lambda name: {**old, N.CLAUDE_HOSTS: ["claude.app"]}):
            self.assertEqual(tables.claude_hosts(), ["claude.app"], "o da tabela vale sem reiniciar")


class TestCloudflare(unittest.TestCase):
    def setUp(self):
        self.path, self.logs, self.when, self.asked = os.path.join(temp_folder(self), "redes.json"), [], 1_800_000_000.0, []
        self.answers = {"ips-v4": "\n".join(V4) + "\n", "ips-v6": "\n".join(V6)}
        self.final = "https://www.cloudflare.com/x"

    def new(self):
        return N.CloudflareList(self.path, lambda: "https://www.cloudflare.com", lambda: tables.networks(N.CLOUDFLARE), lambda *a: self.logs.append(" ".join(map(str, a))), lambda: self.when)

    def refresh(self, c):
        def opened(request, timeout):
            self.asked.append(request.full_url)
            answer = self.answers[request.full_url.rsplit("/", 1)[1]]
            if isinstance(answer, Exception):
                raise answer
            return Answer(answer, self.final)
        with mock.patch.object(N.urllib.request, "urlopen", opened):
            return c.refresh()

    def test_once_a_week_and_kept_after_a_restart(self):
        c = self.new()
        self.assertEqual(len(c.networks()), 22, "antes de ler, a da tabela")
        self.assertTrue(self.refresh(c))
        self.assertEqual((self.asked, len(c.networks())), (["https://www.cloudflare.com/ips-v4", "https://www.cloudflare.com/ips-v6"], 16))
        self.when += WEEK - 1
        c = self.new()
        self.assertFalse(self.refresh(c))
        self.assertEqual((len(self.asked), len(c.networks())), (2, 16), "a guardada vale depois de reiniciar")
        self.when += 1
        self.assertFalse(self.refresh(c), "leu de novo, e a lista é a mesma")
        self.assertEqual(len(self.asked), 4)

    def test_what_does_not_serve_leaves_the_old_one(self):
        c = self.new()
        self.refresh(c)
        kept = c.networks()
        for which, bad in (("ips-v4", "0.0.0.0/0\n" + "\n".join(V4)), ("ips-v4", ""), ("ips-v4", "\n".join(V4[:4])), ("ips-v4", "10.0.0.0/8\n" + "\n".join(V4)), ("ips-v6", "<html>Just a moment</html>"), ("ips-v6", "é".encode()),
                           ("ips-v6", "x" * (N.MAX_BYTES + 1)), ("ips-v4", urllib.error.URLError("fora")), ("ips-v6", TimeoutError())):
            self.when += WEEK
            with mock.patch.dict(self.answers, {which: bad}):
                self.assertFalse(self.refresh(c), str(bad)[:30])
            self.assertEqual((c.networks(), self.new().networks()), (kept, kept), "a da memória e a do arquivo")
        self.assertTrue(all("vale a lista de antes" in x for x in self.logs[1:]), self.logs)

    def test_only_from_cloudflare(self):
        for final in ("https://outro.exemplo/ips-v4", "http://www.cloudflare.com/ips-v4", "https://cloudflare.com.outro.exemplo/", "https://falsacloudflare.com/"):
            self.final = final
            c = self.new()
            self.assertFalse(self.refresh(c), final)
            self.assertEqual(len(c.networks()), 22)
        self.assertFalse(os.path.exists(self.path))

    def test_after_an_error_it_waits(self):
        self.answers["ips-v4"] = urllib.error.URLError("fora")
        c = self.new()
        self.refresh(c)
        self.when += 6 * HOUR - 1
        self.refresh(c)
        self.assertEqual(len(self.asked), 1)
        self.when += 1
        self.refresh(c)
        self.assertEqual(len(self.asked), 2)

    def test_a_broken_or_poisoned_file(self):
        for saved in ("{", "[]", json.dumps({"em": self.when, "redes": ["0.0.0.0/0", *V4, *V6]}), json.dumps({"em": self.when, "redes": []}), json.dumps({"redes": V4 + V6}), json.dumps({"em": None, "redes": V4 + V6})):
            with open(self.path, "w", encoding="utf-8") as f:
                f.write(saved)
            self.assertEqual(len(self.new().networks()), 22, saved[:40])

    def test_a_full_disk(self):
        c = self.new()
        with mock.patch.object(N.safe_files, "write", side_effect=OSError("cheio")):
            self.assertTrue(self.refresh(c))
        self.assertEqual(len(c.networks()), 16)
        self.assertIn("não guardei", self.logs[0])


class TestAccessLog(unittest.TestCase):
    def test_the_new_lists_decide_at_once(self):
        where = lambda ip: str(access_log.from_where(ip) or "")  # noqa: E731
        self.assertEqual((where("20.3.1.1"), where("172.71.1.1")), ("20.3.1.1", ""))
        with mock.patch.object(access_log.CLOUDFLARE, "_kept", (0.0, N.read(V4 + V6, N.CLOUDFLARE))):
            self.assertEqual((where("20.3.1.1"), where("172.71.1.1"), where("192.168.0.9")), ("", "172.71.1.1", ""), "a rede de casa nunca depende da lista")
        self.assertFalse(access_log.from_claude(access_log._ip("20.3.1.1")))
        with mock.patch.object(tables, "networks", lambda company: ["20.3.0.0/16"]):
            self.assertTrue(access_log.from_claude(access_log._ip("20.3.1.1")))


if __name__ == "__main__":
    unittest.main()
