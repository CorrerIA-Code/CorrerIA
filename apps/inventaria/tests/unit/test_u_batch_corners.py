"""A conferência de todas as novidades, de ponta a ponta com a IA imitada: o que entra, a conta do que foi feito, o prazo justo, o aviso só da que roda
sozinha e o que se diz quando para no meio. Casa de teste, hoje 04/11/2026."""
import unittest
from datetime import datetime, timedelta
from unittest import mock

from _boot import UnitBase

from data import files
from services import news, news_batch
import settings

NOW = datetime(2026, 11, 4, 12, 0).astimezone()
TV, SOUND, RACK = "sal-007", "sal-009", "sal-008"


class Batch(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(ai=True, news=True)
        for it in self.store.data["items"]:
            it["cat"] = "moveis"
        for iid, name in ((TV, "TV Lua"), (SOUND, "Som Lua"), (RACK, "Roteador Lua")):
            self.store.item(iid).update(cat="eletronicos", name=name, details=f"Detalhes  de {name}", brand="", model="")
        self.ago = {TV: 99, SOUND: 99, RACK: 0, "com.velho": 99, "com.novo": 0, "pc-velho": 99, "pc-novo": 0}
        self.calls, self.messages, self.stop_at, self.pc_on = [], [], None, True
        rows = [[self.store.item(TV)], [self.store.item(SOUND)]]
        nothing = lambda *a, **k: None  # noqa: E731
        for module, patches in ((news_batch.news, {"news_cats": lambda: {"eletronicos"}, "news_mark": lambda old, res, outside=None: res, "news_save_result": nothing, "ai_find_news": self.ask_item}),
                                (news_batch.phone_apps, {"apps_enabled": lambda: True, "apps_collect": nothing, "apps_triage_pending": nothing, "apps_dedupe": nothing, "app_news_save": nothing,
                                                         "apps_read": lambda: {"apps": {"com.velho": {}, "com.novo": {}}}, "apps_selected": lambda d, apps: list(apps),
                                                         "app_name": lambda p, *a: p, "ai_find_app_news": self.ask_app}),
                                (news_batch.computer_apps, {"pc_enabled": lambda: self.pc_on, "pc_read": lambda: {"apps": {"pc-velho": {"nome": "Editor"}, "pc-novo": {"nome": "Leitor"}}}}),
                                (news_batch.features, {"rec_pending": lambda: rows, "rec_of": lambda i: {}, "rec_save": nothing, "ai_find_rec": self.ask_rec}),
                                (news_batch.web_photos, {"search_entity": lambda: "ai_task.x"}), (news_batch.requests, {"need_ai_on": nothing}),
                                (news_batch.time, {"time": NOW.timestamp})):
            p = mock.patch.multiple(module, **patches)
            p.start()
            self.addCleanup(p.stop)

    def called(self, *what):
        self.calls.append(what)
        self.messages.append(self.job["msg"])
        if len(self.calls) == self.stop_at:
            raise settings.ApiError(429, "A cota acabou.")
        return {"novidades": [{"titulo": "Nova"}], "novas_agora": 1}

    def ask_item(self, name, details, _entity):
        return self.called("item", name, details)

    def ask_rec(self, name, details, _entity):
        return self.called("rec", name, details)

    def ask_app(self, name, target, _entity):
        return self.called("app", name)

    def save(self):
        """O que estava guardado: cada um conferido há tantos dias."""
        at = lambda k: (NOW - timedelta(days=self.ago[k])).isoformat()  # noqa: E731
        files.write_json_atomic(settings.NEWS_FILE, {
            "triagem": {i: {"sig": news.item_sig(self.store.item(i)), "conferir": True} for i in (TV, SOUND, RACK)},
            "itens": {i: {"at": at(i), "sig": news.item_sig(self.store.item(i)), "news": {"novidades": []}} for i in (TV, SOUND, RACK)},
            "apps": {p: {"at": at(p), "news": {}} for p in ("com.velho", "com.novo", "pc-velho", "pc-novo")}})

    def run_all(self, **job):
        self.save()
        self.calls.clear()
        self.messages.clear()
        self.job = {"stage": "busy", "msg": "", "kind": "lote", "so": "", "auto": False, **job}
        with mock.patch.dict(news_batch.web_pages.WEB_JOBS, {"j": self.job}), mock.patch.object(news_batch.usage, "ai_stopped", lambda e: e.status == 429):
            news_batch._news_batch_run("j")
        return self.job

    def test_the_whole_count(self):
        """Dois itens, um app, um programa e os recursos de dois: seis ao todo; o que já estava em dia e as novidades, contados à parte."""
        job = self.run_all()
        self.assertEqual(self.calls, [("item", "TV Lua", "Detalhes de TV Lua"), ("item", "Som Lua", "Detalhes de Som Lua"), ("app", "com.velho"), ("app", "Editor"),
                                      ("rec", "TV Lua", "Detalhes de TV Lua"), ("rec", "Som Lua", "Detalhes de Som Lua")])
        self.assertEqual((self.messages[0], self.messages[-1]), ("Conferindo 1 de 6: TV Lua", "Conferindo 6 de 6: Som Lua"))
        self.assertEqual(job["summary"], {"selecionados": 7, "conferidos": 4, "com_novidades": 4, "em_dia": 3, "erros": 0, "novos": 4, "recursos": 2, "recursos_total": 2})

    def test_the_computer_off(self):
        """Com os apps do computador desligados, nenhum programa é conferido."""
        self.pc_on = False
        self.run_all()
        self.assertNotIn(("app", "Editor"), self.calls)

    def test_the_exact_age(self):
        """O conferido há justos tantos dias ainda vale; um segundo a mais, confere de novo. O mesmo para os apps."""
        days = news.NEWS_FRESH_DAYS
        self.ago = dict.fromkeys(self.ago, days)
        self.assertEqual(self.run_all(so="itens")["summary"]["conferidos"], 0)
        self.assertEqual(self.run_all(so="apps")["summary"]["conferidos"], 0)
        self.ago = dict.fromkeys(self.ago, days + 1 / 86400)
        self.assertEqual([self.run_all(so=s)["summary"]["conferidos"] for s in ("itens", "apps")], [3, 4])

    def test_the_same_one_in_two_rooms(self):
        """Do mesmo aparelho em dois cômodos, o conferido há justos tantos dias não é trocado pelo do outro."""
        self.store.item(SOUND).update({k: self.store.item(TV)[k] for k in ("name", "details")})
        self.ago.update({TV: 0, SOUND: news.NEWS_FRESH_DAYS})
        self.run_all(so="itens")
        before = (NOW - timedelta(days=news.NEWS_FRESH_DAYS)).isoformat()
        self.assertEqual(news.news_read()["itens"][SOUND]["at"], before)

    def test_who_is_told(self):
        """O aviso no celular é só da conferência que roda sozinha: quem tocou em Conferir já está vendo."""
        told = []
        with mock.patch.object(news_batch.notify, "send_news_notice", lambda n, apps=0: told.append((n, apps))), mock.patch.multiple(
                news_batch.news_settings, news_notice_text=lambda: True, news_for=lambda: ["person.ana"]):
            self.run_all()
            self.assertEqual(told, [])
            self.run_all(auto=True)
        self.assertEqual(told, [(2, 2)])

    def test_when_the_quota_ends(self):
        """A cota que acaba no meio: diz quantos já foram conferidos, com os recursos na conta."""
        self.ago.update({SOUND: 0, "com.velho": 0, "pc-velho": 0})
        self.stop_at = 3
        job = self.run_all()
        self.assertEqual((job["stage"], job["msg"]), ("error", "A cota acabou. O que já foi conferido (2) ficou salvo."))
        self.stop_at = 1
        self.assertEqual(self.run_all()["msg"], "A cota acabou.")


class Start(UnitBase):
    def test_what_the_ai_chooses_from(self):
        """A IA que escolhe os equipamentos recebe o nome e os detalhes."""
        text = news_batch.triage_prompt([{"id": "a", "name": "TV", "details": "Tela  de 50", "cat": "x"}, {"id": "b", "name": "Rack", "cat": "x"}])
        self.assertIn("\na: TV — Tela de 50 [Outros]\nb: Rack [Outros]", text)

    def test_six_hours_after_an_error(self):
        """Depois de uma tentativa que deu erro, a conferência sozinha espera 6 horas justas."""
        with mock.patch.multiple(news_batch.news_settings, news_every=lambda: 1, news_enabled=lambda: True, news_hour=lambda: "08:00"), \
                mock.patch.object(news_batch.requests, "ai_enabled", lambda: True):
            for ago, due in ((6 * 3600, True), (6 * 3600 - 1, False)):
                with mock.patch.object(news_batch.news, "news_read", lambda a=ago: {"auto_tentativa": (NOW - timedelta(seconds=a)).isoformat()}):
                    self.assertEqual(news_batch.news_auto_due(NOW.timestamp()), due)

    def test_two_thousand(self):
        """Escolher quais vai até 2000 de uma vez."""
        self.store.settings.update(ai=True)
        self.store.item(TV)["cat"] = news_batch.features.REC_BATCH_CAT
        start = lambda n: news_batch.news_batch_start(so="recursos", items=[TV] * n)  # noqa: E731
        self.assertApiError(503, start, 2000)  # a lista serve; falta o Home Assistant
        self.assertApiError(400, start, 2001, msg_part="numa lista")


if __name__ == "__main__":
    unittest.main()
