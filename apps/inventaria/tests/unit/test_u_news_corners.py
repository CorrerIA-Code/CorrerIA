"""As novidades dos equipamentos no limite de cada regra: o que é recente, o que é o mesmo aparelho, o que é a mesma notícia, e o que a IA respondeu torto. Produtos inventados, hoje 04/11/2026."""
import unittest
import unittest.mock as mock
from datetime import date

from _boot import UnitBase, server as S

from ai import requests_inventaria as requests, usage, web_answer
from services import news as N
import settings

TV, SOUND = "sal-007", "sal-009"


class Same(unittest.TestCase):
    def test_the_last_twelve_months(self):
        """A que só diz o mês vale até o último dia dele: em 1º de novembro, a de outubro do ano passado já é velha."""
        with mock.patch.object(N, "news_today", lambda: date(2026, 11, 1)):
            self.assertEqual([N.news_recent(d) for d in ("2025-10", "2025-11", "2025-11-01", "2025-10-31", "2024", "2025", "2025-12", "")], [False, True, True, False, False, True, True, True])

    def key(self, name):
        return N.news_group_key({"name": name})

    def test_the_same_appliance(self):
        """O plural some da palavra de quatro letras em diante, e o código do modelo vale a partir de três."""
        self.assertEqual([self.key(n) for n in ("Pias de inox", "Pia inox", "Fogão a gás")], ["inox pia", "inox pia", "fogao gas"])
        self.assertEqual([self.key(n) for n in ("Mouse sem fio G10 preto", "Mouse G10")], ["mouse|g10"] * 2)
        self.assertNotEqual(self.key("Mouse sem fio G5"), self.key("Mouse G5"), "com duas letras não é código")
        self.assertEqual(N.item_sig({"name": "Mouse", "details": "sem  fio"}), "mouse | sem fio")

    def test_the_words_of_the_title(self):
        self.assertEqual(N.news_words("Linha LED 4K ok da Orion", {"orion"}), {"linha", "led", "4k"})

    def same(self, a, b, **more):
        return N.news_same({"titulo": a, "fonte": "https://a.exemplo/1", **more}, {"titulo": b, "fonte": "https://b.exemplo/2", **more})

    def test_half_of_the_words(self):
        """Duas palavras em comum e metade do total; uma só, ou um terço, é outra notícia."""
        self.assertTrue(self.same("alfa beta gama", "alfa beta delta"))
        self.assertFalse(self.same("alfa beta gama zeta", "alfa beta delta teta"), "duas de seis")
        self.assertFalse(self.same("alfa", "alfa beta"), "uma de duas")

    def test_the_same_site_and_day(self):
        """Com títulos sem nada em comum: o mesmo site, o mesmo dia e o mesmo tipo são a mesma notícia."""
        a, b = {"titulo": "alfa", "fonte": "https://www.a.exemplo/1", "data": "2026-10-20", "tipo": "outro"}, {"titulo": "beta", "fonte": "https://a.exemplo/2", "data": "2026-10-20", "tipo": "outro"}
        self.assertTrue(N.news_same(a, b))
        for change in ({"data": "2026-10-21"}, {"data": None}, {"tipo": "recall"}, {"fonte": "https://b.exemplo/2"}, {"fonte": None}):
            self.assertFalse(N.news_same(a, {**b, **change}), change)
        for only in ({"data": "2026-10"}, {"data": None}, {"fonte": None}):
            self.assertFalse(N.news_same({**a, **only}, {**b, **only}), only)


class Kept(UnitBase):
    def test_the_last_check_of_the_group(self):
        """Do mesmo aparelho em dois cômodos vale a conferência mais nova; a que não diz quando perde."""
        for a, b, wins in (("2026-11-01", "2026-11-02", "b"), ("2026-11-03", "2026-11-02", "a"), (None, "2026-11-02", "b"), ("2026-11-02", None, "a")):
            S.write_json_atomic(settings.NEWS_FILE, {"itens": {TV: {"at": a, "news": {"produto": "a"}}, SOUND: {"at": b, "news": {"produto": "b"}}}})
            self.assertEqual(N.news_before([TV, SOUND])["produto"], wins, (a, b))


class Answers(UnitBase):
    def asked(self, fn, answer):
        """O que a IA respondeu: (o erro, os caracteres que o Uso da IA contou, a linha do Registro)."""
        used = []
        with mock.patch.object(requests, "ai_call_text", lambda *a, **k: answer), mock.patch.object(usage, "record_usage", lambda *a, **k: used.append(a[3])), mock.patch.object(settings.log, "info") as log:
            try:
                fn()
                error = ""
            except settings.ApiError as e:
                error = e.msg
        return error, used[0], log.call_args[0][-1] if log.call_args else None

    def test_what_the_ai_wrote_is_counted(self):
        """A resposta conta no Uso da IA, e a que não dá para ler fica no Registro."""
        news_, answer = (lambda: N.ai_find_news("TV Orion", "", "ai_task.x")), (lambda: web_answer.do_research("mercado", "preço", "p", "ai_task.x", {}))
        good = '{"produto": "TV", "novidades": []}'
        for fn in (news_, answer):
            self.assertEqual(self.asked(fn, good), ("", len(good), None))
            error, n, line = self.asked(fn, "não  achei nada")
            self.assertEqual((n, line), (15, "não achei nada"))
            self.assertTrue(error)
            self.assertEqual(self.asked(fn, None)[1:], (0, ""))


if __name__ == "__main__":
    unittest.main()
