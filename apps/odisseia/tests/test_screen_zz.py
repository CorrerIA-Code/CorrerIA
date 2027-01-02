import datetime
import unittest

from tests import test_leaving as D, test_screen as T
from tests.test_screen_leaving import LeavingTitles


class Night(unittest.TestCase):
    for k in ("setUpClass", "tearDownClass", "home", "open_", "default_value", "setUp", "without_anything", "item_list", "le"):
        locals()[k] = LeavingTitles.__dict__.get(k) or getattr(LeavingTitles, k)
    del k

    def test_noite(self):
        now = datetime.datetime.now().replace(hour=23, minute=57, second=30)
        t = datetime.date.today() + datetime.timedelta(days=1)
        self.item_list(ser_saida=True)
        self.api.pages = [([D.change(1, "netflix", t.isoformat()), D.change(2, "hbo", (t + datetime.timedelta(days=3)).isoformat())], {"1": {"tmdbId": "movie/101"}, "2": {"tmdbId": "tv/202"}})]
        self.le()
        pg = self.open_(390, "light")
        pg.clock.install(time=now.astimezone())
        pg.reload()
        pg.wait_for_selector(".t-out")
        texts = lambda: pg.evaluate("() => [...document.querySelectorAll('.t-out')].map((x) => x.innerText.trim())")
        print("\nantes", texts())
        for _ in range(8):
            pg.clock.run_for(30000)
            pg.wait_for_timeout(80)
        pg.evaluate("() => { dispatchEvent(new Event('focus')); document.dispatchEvent(new Event('visibilitychange')); }")
        pg.clock.run_for(25000)
        pg.wait_for_timeout(300)
        print("meia-noite", pg.evaluate("() => new Date().toString()"), texts())
        pg.evaluate("() => location.reload()")
        pg.wait_for_selector(".t-out")
        print("recarregada", texts())
