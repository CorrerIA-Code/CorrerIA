"""A conferência semanal das palavras dos aparelhos nas integrações do Home Assistant, com os textos delas de mentira."""
import contextlib
import io
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import appliance_states as A  # noqa: E402
import fetch  # noqa: E402
import update  # noqa: E402

DATA = {"trabalhando": ["run", "running_*"], "terminou": ["finished"], "parado": ["off"], "outros": ["pause"], "fontes": {"marca_a": ["washer_state"], "marca_b": ["status"]}}


def strings(**sensors):
    return json.dumps({"title": "x", "entity": {"sensor": {name: ({"name": name, "state": {s: s.title() for s in states}} if states else {"name": name}) for name, states in sensors.items()}}}).encode()


class ApplianceStatesTest(unittest.TestCase):
    def setUp(self):
        self.pages = {A.address("marca_a"): strings(washer_state=["run", "running_postcycle", "finished", "off", "pause"], temperature=None), A.address("marca_b"): strings(status=["run", "finished"], level=["low", "high"])}

    def get(self, url, _limit=0):
        page = self.pages[url]
        if isinstance(page, Exception):
            raise page
        return page

    def run_it(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return update.WEEKLY[A.NAME]("", "2026-12-30", True, review=lambda _folder, _today: A.review({"data": DATA}, self.get))[:2]

    def test_everything_known(self):
        self.assertEqual(self.run_it(), ([], []))

    def test_a_new_word_a_new_sensor_and_one_that_is_gone(self):
        self.pages[A.address("marca_a")] = strings(washer_state=["run", "end_of_cycle", "finished"])
        self.pages[A.address("marca_b")] = strings(dryer_state=["run", "finished", "steam"])
        issues, failed = self.run_it()
        self.assertEqual((len(issues), failed), (2, []))
        self.assertIn("`washer_state`: `end_of_cycle`", issues[0]["body"])
        self.assertIn("o sensor `status` não existe mais", issues[1]["body"])
        self.assertIn("um sensor novo que também diz quando termina: `dryer_state`", issues[1]["body"])
        self.assertEqual(self.run_it()[0][0]["mark"], issues[0]["mark"], "a mesma novidade, a mesma issue")

    def test_what_changed_shape_and_what_did_not_answer(self):
        self.pages[A.address("marca_a")] = b"[1]"
        self.pages[A.address("marca_b")] = fetch.FetchError("o site respondeu 404")
        issues, _ = self.run_it()
        self.assertEqual([("de outro jeito" in x["body"], "não existe mais" in x["body"]) for x in issues], [(True, False), (False, True)])
        self.pages = {url: fetch.FetchError("sem resposta (TimeoutError)") for url in self.pages}
        self.assertEqual(self.run_it(), ([], ["Estados dos aparelhos: sem resposta (TimeoutError)"]))

    def test_the_real_table_holds_every_word_once(self):
        with open(os.path.join(ROOT, "shared", "tables", f"{A.TABLE}.json"), encoding="utf-8") as f:
            data = json.load(f)["data"]
        words = [w for name in A.LISTS for w in data[name]]
        self.assertEqual(len(words), len(set(words)))
        for old in ("run", "running", "washing", "running_maincycle", "finish", "finished", "end", "cycle_complete", "program_ended", "stop", "stopped", "off", "idle", "ready"):
            self.assertTrue(A.known(old, words), f"{old}: o que já valia continua valendo")


if __name__ == "__main__":
    unittest.main()
