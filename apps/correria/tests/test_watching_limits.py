"""Os assuntos acompanhados, as páginas vigiadas e o despertador no limite: a busca que falhou, a resposta cortada, a linha que só saiu e até quando o aviso da véspera tenta. Sem rede."""
import unittest
import unittest.mock as mock
from datetime import datetime, timedelta, timezone

from tests import test_followed_topics as T
from services import alarm_clock, home_alerts, watched_pages
from services.page_reading import Refused

F, W = T.F, T.W
BRT = timezone(timedelta(hours=-3))


class TheTopics(T.Base):
    def setUp(self):
        super().setUp()
        self.logs = []
        self.swap(self.t, "log", lambda *a: self.logs.append(" ".join(map(str, a))))

    def next_in(self):
        return self.t.items()[0]["proxima"] - self.clock[0].timestamp()

    def test_the_name_of_a_site(self):
        """O nome que a pessoa deu; sem ele, o endereço."""
        topic = self.t.add({"assunto": "a", "sites": [{"nome": "Nexus", "endereco": "nexusmods.com"}, {"endereco": "moddb.com"}]})
        self.assertEqual([s["nome"] for s in topic["sites"]], ["Nexus", "moddb.com"])

    def test_what_changes_the_next_search(self):
        """Mudar quem recebe não mexe na próxima busca; mudar o horário, sim, mas não a de um assunto que ainda não foi buscado."""
        topic = self.t.add({"assunto": "a", "recebe": ["person.ana"], "hora": "10:00"})
        first = topic["proxima"]
        self.t.edit(topic["id"], {"hora": "18:00"})
        self.assertEqual(self.t.find(topic["id"])["proxima"], first, "a primeira é já, seja qual for o horário")
        self.t.round()
        self.later(days=40)
        self.wrong = F.SearchFailed("fora do ar")
        self.t.round()
        again = self.t.find(topic["id"])["proxima"]
        self.assertEqual(again - self.clock[0].timestamp(), W.RETRY)
        self.t.edit(topic["id"], {"recebe": []})
        self.assertEqual(self.t.find(topic["id"])["proxima"], again, "a nova tentativa fica")
        self.t.edit(topic["id"], {"hora": "08:00"})
        self.assertNotEqual(self.t.find(topic["id"])["proxima"], again)

    def test_the_answer_cut_again_and_again(self):
        """Pede o que faltou até três vezes depois da primeira, e diz que pode ter faltado."""
        asked = []

        def research(ask, subject, sites, since):
            asked.append(1)
            link = f"https://a.exemplo/{len(asked)}"
            return {"text": T.wrote(T.item(f"Novidade {len(asked)}", link), T.item("x", link))[:-25], "pages": [link], "cited": []}
        self.swap(self.t, "research", research)
        self.add()
        self.assertEqual((len(asked), self.only()["resto"]), (1 + F.MORE, F.CUT))

    def test_what_was_missing_in_one_of_the_two(self):
        """Com sites de preferência são duas buscas: a que veio cortada aparece, seja qual for."""
        for cut in (True, False):
            topic = {"id": "x", "sites": T.SITES, "interessa": "", "buscado": 0, "devendo": "", "desde": "2026-12-20", "contou_desde": ""}
            with mock.patch.object(self.t, "_gather", lambda topic, since, told, sites, only, c=cut: ([], F.CUT if bool(sites) is c else "", [])), mock.patch.object(F.rules, "since", lambda *a: None):
                self.assertEqual(self.t._look(topic)[2], F.CUT)

    def test_the_app_that_falls_in_the_middle(self):
        """Antes de gastar a busca, a próxima já fica marcada para daqui a 15 minutos."""
        seen, real = [], self.t.research
        self.swap(self.t, "research", lambda *a: seen.append(self.next_in()) or real(*a))
        self.add()
        self.assertEqual(seen, [900])

    def test_when_it_tries_again(self):
        """O que ninguém esperava vai ao registro; o que falha há três dias só tenta uma vez por dia."""
        self.wrong = F.SearchFailed("fora do ar")
        self.add()
        self.assertEqual((self.next_in(), self.logs), (W.RETRY, []))
        self.later(seconds=W.SAYS_AFTER)
        self.t.round()
        self.assertEqual(self.next_in(), 86400)
        self.wrong = KeyError("x")
        self.later(days=1)
        self.t.round()
        self.assertTrue(self.logs and self.logs[0].endswith("KeyError"))

    def test_each_one_its_news(self):
        """O que se achou de um assunto fica nele, e não no primeiro da lista."""
        self.wrong = F.SearchFailed("fora do ar")
        self.t.add({"assunto": "primeiro"})
        self.t.round()
        self.wrong = None
        other = self.t.add({"assunto": "segundo"})
        self.t.round()
        self.assertEqual({t["assunto"]: (t["trouxe"], t["buscado"] > 0) for t in self.t.items()}, {"primeiro": (0, False), "segundo": (2, True)})
        self.assertEqual(len(self.t.news(other["id"])), 2)

    def test_how_long_the_notice_waits(self):
        """O aviso que não saiu tenta por dois dias."""
        self.add()
        self.assertEqual(self.t.items()[0]["aviso"]["ate"] - self.clock[0].timestamp(), 2 * 86400)


class ThePages(unittest.TestCase):
    def setUp(self):
        self.kept, self.html, self.browser = {}, "<p>Edital aberto</p><p>Prazo em maio</p>", None
        write = lambda d: self.kept.update(v=d)  # noqa: E731
        self.p = watched_pages.WatchedPages(lambda: self.kept.get("v"), write, write, lambda link: {"html": self.html}, self.open, lambda: self.browser is not None, lambda *a: "", log=lambda *a: None, now=lambda: 1_800_000_000.0)

    def open(self, link):
        if isinstance(self.browser, Exception):
            raise self.browser
        return {"html": self.browser}

    def page(self, **k):
        return {**watched_pages.watch_rules.new_page("p1", "https://prefeitura.exemplo", "", "", 24, "2026-12-25"), **k}

    def test_a_line_that_only_left(self):
        """Uma linha que saiu, sem nenhuma nova, também é uma mudança."""
        page = self.page()
        self.p._look_at(page)
        self.assertFalse(self.p._look_at(page)[0])
        self.html = "<p>Edital aberto</p>"
        self.assertTrue(self.p._look_at(page)[0])
        self.html = "<p>Edital aberto</p><p>Resultado saiu</p>"
        self.assertTrue(self.p._look_at(page)[0])

    def test_the_page_only_the_browser_opens(self):
        """A que precisa do navegador não vale vazia quando ele não abre; a que já tem texto vale o que veio."""
        self.browser = Refused("não abriu", "nao_abriu")
        empty, full = "<script>x</script><div id=root></div>", self.html
        for html, needs, refused in ((empty, False, True), (full, True, True), (full, False, False)):
            self.html = html
            page = self.page(navegador=needs, olhar="palavra que não está")
            if refused:
                self.assertRaises(Refused, self.p._read_page, page)
            else:
                self.assertEqual(self.p._read_page(page)[2], False)


class TheAlarm(unittest.TestCase):
    def test_how_long(self):
        self.assertEqual([alarm_clock.duration(n) for n in (1, 2, 59, 60, 61, 122)], ["1 minuto", "2 minutos", "59 minutos", "1 hora", "1 hora e 1 minuto", "2 horas e 2 minutos"])

    def test_until_when_it_tries(self):
        """O aviso da véspera sai no horário e por duas horas; antes e depois, não."""
        c = {"desp_on": True, "desp_para": ["person.ana"], "desp_hora": "20:30", "desp_folga": 30}
        H = home_alerts
        for when, tries in (((20, 29), False), ((20, 30), True), ((22, 29), True), ((22, 30), False)):
            with mock.patch.object(H.config, "load_config", lambda: c), mock.patch.object(H.settings, "TOKEN", "x"), mock.patch.object(H.store, "read_json", lambda f: {}), mock.patch.object(H.store, "write_file"), \
                    mock.patch.object(H.notices, "people_with_phone", lambda *a: []):
                self.assertEqual(H.notify_alarm_clock(datetime(2026, 12, 25, *when, tzinfo=BRT)) is not None, tries, when)


if __name__ == "__main__":
    unittest.main()
