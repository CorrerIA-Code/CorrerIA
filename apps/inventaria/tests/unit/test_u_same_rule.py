"""O que no InventarIA segue a mesma regra e mora numa função só: cada um que a usa continua com as frases e o lugar dele."""
from datetime import timedelta
import unittest.mock as mock

from _boot import UnitBase, server as S

from data import clean
from integrations import web_pages
from services import jobs, news


class TheSameRule(UnitBase):
    def test_the_two_days_until_today(self):
        """O dia em que chegou e o do empréstimo: o mesmo que vale, com as recusas de cada um."""
        tomorrow = max(news.news_today(), clean.date.today()) + timedelta(days=1)
        for day, sentences in ((clean.clean_arrived, ("Comprei pela internet: o dia em que chegou, como 20/12/2026.", "O dia em que chegou não pode ser no futuro.", "Comprei pela internet: um ano a partir de 2000.")),
                               (clean.clean_lent_at, ("Emprestado desde: uma data, como 20/12/2026.", "O dia do empréstimo não pode ser no futuro.", "Emprestado desde: um ano a partir de 2000."))):
            with self.subTest(day=day.__name__):
                self.assertEqual([day(v) for v in ("", None, " 3/9/2026 ", "2026-09-03", tomorrow.isoformat(), "2000-01-01")], ["", "", "2026-09-03", "2026-09-03", tomorrow.isoformat(), "2000-01-01"])
                for bad, sentence in zip(("31/02/2026", (tomorrow + timedelta(days=1)).isoformat(), "31/12/1999"), sentences):
                    self.assertApiError(400, day, bad, msg_part=sentence)
                self.assertApiError(400, day, "ontem", msg_part=sentences[0])

    def test_the_two_lists_of_categories(self):
        raw = [{"id": "c-limpeza", "name": " Limpeza  da casa ", "anos": 5, "cor": "azul"}, {"id": "salas", "name": "Salas", "anos": 7}, {"id": "salas", "name": "De novo"}, {"id": "vazia", "name": " "}, "lixo"]
        house, supplies = clean.clean_cats(raw), clean.clean_cons_cats(raw)
        self.assertEqual([(c["id"], c["name"], c.get("anos")) for c in house], [("c-limpeza", "Limpeza da casa", 5), ("salas", "Salas", 7), ("outros", "Outros", None)])
        self.assertEqual([(c["id"], c["name"], c.get("anos")) for c in supplies], [("c-limpeza", "Limpeza da casa", None), ("c-outros", "Outros", None)], "só as que começam por c-, e sem os anos")
        self.assertTrue(all(c.get("cor") for c in house + supplies))
        self.assertEqual((clean.clean_cons_cats([{"id": "salas", "name": "Salas"}]), clean.clean_cats(None)), (None, None))

    def test_clearing_stops_only_the_work_of_its_own(self):
        for clear, mine in ((S.rec_clear, {"recursos", "lote:recursos"}), (S.manual_clear, {"manual-lote"}), (S.market_clear, {"mercado", "merc-lote"}), (S.par_clear, {"parecer", "par-lote"}),
                            (S.news_clear, {"lote:recursos", "lote:itens"})):
            with self.subTest(clear=clear.__name__), mock.patch.object(web_pages, "WEB_JOBS", {}):
                for kind in ("recursos", "manual-lote", "mercado", "merc-lote", "parecer", "par-lote", "foto"):
                    web_pages.WEB_JOBS[kind] = {"kind": kind, "stage": "busy"}
                for so in ("recursos", "itens"):
                    web_pages.WEB_JOBS["lote:" + so] = {"kind": "lote", "so": so, "stage": "busy"}
                before = dict(web_pages.WEB_JOBS)
                clear()
                gone = set(before) - set(web_pages.WEB_JOBS)
                self.assertEqual(gone, mine)
                self.assertEqual({k for k, job in before.items() if job.get("cancelled") and job.get("cleared")}, mine, "o que ele achar depois não é gravado")

    def test_what_the_item_window_sends_to_search(self):
        it = self.items_in("sala")[0]
        self.store.update_item(it["id"], {"details": "  Modelo   de exemplo "}, "Ana")
        with mock.patch.object(S.settings, "AI_MOCK", True):
            self.assertEqual(news.item_to_search({"item": it["id"]}, {it["cat"]}, "não")[:2], (self.item(it["id"]), "Modelo de exemplo"))
        self.assertApiError(404, news.item_to_search, {}, {it["cat"]}, "não", msg_part="Item não encontrado.")
        self.assertApiError(400, news.item_to_search, {"item": it["id"]}, (), "Só dos outros.", msg_part="Só dos outros.")
        with mock.patch.object(S.settings, "SUPERVISOR_TOKEN", ""), mock.patch.object(S.settings, "AI_MOCK", False):
            self.assertApiError(503, news.item_to_search, {"item": it["id"]}, {it["cat"]}, "não")

    def test_dismissed_news_of_an_item_and_of_an_app(self):
        v = {"news": {"novidades": [{"titulo": "Versão 2", "url": "https://loja.example/2"}, {"titulo": "Versão 3", "url": "https://loja.example/3"}], "apagadas": "1", "resto": 5}}
        dismissed = {"pc:jogo": ["antiga", 7]}
        news._dismiss(v, dismissed, "pc:jogo")
        self.assertEqual(v["news"], {"novidades": [], "apagadas": 3, "resto": 5})
        self.assertEqual(dismissed["pc:jogo"][0], "antiga")
        self.assertLessEqual(set(news.news_keys({"titulo": "Versão 3", "url": "https://loja.example/3"})), set(dismissed["pc:jogo"]))
        self.assertNotIn(7, dismissed["pc:jogo"])

    def test_stop_forgets_and_marks(self):
        with mock.patch.object(web_pages, "WEB_JOBS", {"a": {"kind": "x"}, "b": {"kind": "y"}}):
            job = web_pages.WEB_JOBS["a"]
            jobs.stop(lambda j: j["kind"] == "x")
            self.assertEqual((list(web_pages.WEB_JOBS), job), (["b"], {"kind": "x", "cancelled": True, "cleared": True}))
