"""Os assuntos acompanhados no servidor: a primeira busca e a segunda sem repetir, só o que veio de uma página achada, os sites de preferência, a resposta cortada, o
limite do dia, a falha, a casa desligada, os avisos no celular e no Telegram, as rotas, as ferramentas e os dados. A IA e as páginas são de mentira; nada sai daqui."""
import io
import json
import time
import unittest
import unittest.mock as mock
import zipfile
from datetime import date, datetime, timedelta

from shared.text import fold_keep_spaces
from tests import test_central as TC
from ai import ai_correria as I
from ai import mcp
from ai import tool_scope as E
from ai import web_research as R
from integrations import apps
from integrations import telegram
from services import followed_topics as F
from services import home_alerts as H
from services import notices as N
from services import telegram_inbox as T
from services import topic_follow as V
from services import topic_rules as W

S = TC.S
NOW = datetime(2026, 12, 29, 10, 0)
ANA = {"id": "person.ana", "nome": "Ana"}
MODS = "mods novos de Half-Life 2"
ZERO, CITY, LAMBDA = "https://www.moddb.com/mods/entropy-zero-3", "https://www.nexusmods.com/halflife2/mods/1700", "https://jogos.exemplo.com/projeto-lambda"
SITES = [{"nome": "nexus", "endereco": "nexusmods.com"}, {"nome": "moddb.com", "endereco": "moddb.com"}]


def item(name, link, why="É legal.", day=""):
    return {"nome": name, "porque": why, "link": link, "quando": day}


def wrote(*items):
    return json.dumps({"novidades": list(items)}, ensure_ascii=False)


class Base(TC.Base):
    def setUp(self):
        super().setUp()
        self.t, self.clock, self.sent, self.asked = S.TOPICS, [NOW], [], []
        S._remove_datum(S.TOPICS_FILE)
        self.addCleanup(S._remove_datum, S.TOPICS_FILE)
        self.swap(self.t, "now", lambda: self.clock[0].timestamp())
        self.swap(self.t, "research", self.research)
        self.swap(V, "_again", {})
        self.finds = [item("Entropy: Zero 3", ZERO, day="2026-12-26"), item("City 17", CITY)]
        self.pages, self.cut, self.wrong = [ZERO, CITY, LAMBDA], 0, None
        S.save_config({"ia_on": True})
        self.t.turn_on(True)

    def swap(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)

    def research(self, ask, subject, sites, since):
        """A busca de mentira: devolve tudo o que há, também o que já foi contado. cut: quantas respostas vêm cortadas antes da inteira."""
        self.asked.append({"text": ask(), "subject": subject, "sites": sites, "since": since})
        if self.wrong:
            raise self.wrong
        mine = lambda link: not sites or any(W.is_from(link, s) for s in sites)  # noqa: E731
        text = wrote(*[x for x in self.finds if mine(x["link"])])
        if self.cut:
            self.cut -= 1
            text = text[:text.rfind('{"nome"') + 20]
        return {"text": text, "pages": [p for p in self.pages if mine(p)], "cited": []}

    def add(self, **more):
        topic = self.t.add({"assunto": MODS, "recebe": ["person.ana"], "hora": "10:00", **more})
        self.t.round()
        return self.t.find(topic["id"])

    def later(self, **k):
        self.clock[0] += timedelta(**k)

    def only(self):
        return V.on_screen()["itens"][0]

    def names(self):
        return [n["nome"] for n in self.only()["novidades"]]


class TheRules(unittest.TestCase):
    def test_the_address_of_a_site(self):
        for text, address in (("moddb.com", "moddb.com"), ("https://www.moddb.com/games/x?y=1", "moddb.com"), ("store.exemplo.com.br", "store.exemplo.com.br"), ("nexus", ""), ("127.0.0.1", ""), ("localhost", ""),
                              ("site da prefeitura.com", ""), ("http://[::1", ""), ("", ""), (None, ""), ("m\u043eddb.com", "xn--mddb-55d.com")):
            with self.subTest(text=text):
                self.assertEqual(W.domain_of(text), address)

    def test_only_these_sites(self):
        for want, only in (("só nesses sites", True), ("no máximo 3, só nos meus sites", True), ("apenas no moddb", True), ("só no Nexus e no moddb", True), ("só os que já dá para baixar", False),
                           ("só mods grátis, em sites em português", False), ("", False)):
            with self.subTest(want=want):
                self.assertEqual(W.only_sites(want, [{"nome": "nexus", "endereco": "nexusmods.com"}, {"nome": "moddb", "endereco": "moddb.com"}]), only)
        self.assertFalse(W.only_sites("só nesses sites", []))

    def test_the_next_search(self):
        def after(**k):
            return datetime.fromtimestamp(W.next_time({**W.new_topic("a"), "hora": "10:00", **k}, datetime(2026, 12, 29, 15, 30).timestamp()))
        self.assertEqual(after(cada=15), datetime(2027, 1, 13, 10, 0))
        self.assertEqual(after(cada=7, dia=5), datetime(2027, 1, 2, 10, 0), "o sábado mais perto")
        self.assertEqual(after(cada=30), datetime(2027, 1, 29, 10, 0), "todo mês é o mesmo dia")
        self.assertEqual(after(cada=2, dia=5), datetime(2026, 12, 31, 10, 0), "com menos de uma semana, o dia da semana não vale")
        end = W.next_time({**W.new_topic("a"), "cada": 30}, datetime(2027, 1, 31, 9, 0).timestamp())
        self.assertEqual(datetime.fromtimestamp(end), datetime(2027, 2, 28, 9, 0))
        monthly = lambda since, day: datetime.fromtimestamp(W.next_time({**W.new_topic("a", since), "cada": 30}, day.timestamp()))  # noqa: E731
        self.assertEqual(monthly("2027-01-31", datetime(2027, 2, 28, 9, 0)), datetime(2027, 3, 31, 9, 0), "o do dia 31 ficava no 28 para sempre")
        self.assertEqual(monthly("2027-01-31", datetime(2027, 4, 30, 9, 0)), datetime(2027, 5, 31, 9, 0))
        self.assertEqual(monthly("2027-01-10", datetime(2027, 2, 28, 9, 0)), datetime(2027, 3, 28, 9, 0), "o de outro dia segue o dia da busca")
        saturday = {**W.new_topic("a"), "cada": 15, "dia": 5, "hora": "10:00"}
        first = W.next_time(saturday, datetime(2027, 1, 2, 10, 1).timestamp())
        self.assertEqual(datetime.fromtimestamp(first), datetime(2027, 1, 16, 10, 0), "de 15 em 15 dias, sempre no sábado")

    def test_the_answer(self):
        self.assertEqual(W.read_answer(wrote(item("A", ZERO))), ([item("A", ZERO)], True))
        self.assertEqual(W.read_answer("```json\n" + wrote() + "\n```"), ([], True))
        self.assertEqual(W.read_answer('{"novidades": [{"nome": "A"}, 5, {"no'), ([{"nome": "A"}], False), "a cortada fica com as inteiras")
        self.assertEqual(W.read_answer("Não achei nada."), (None, False))
        self.assertEqual(W.read_pages('{"paginas": ["https://a.exemplo.com", 5], "novidades": []}'), ["https://a.exemplo.com"])
        self.assertTrue(W.cannot_search('{"sem_pesquisa": true}'))
        start = time.monotonic()
        W.read_answer('{"novidades": [' + '{"nome": "x"},' * 60000)
        self.assertLess(time.monotonic() - start, 3)

    def accepted(self, *items, pages=(ZERO,), told=(), **k):
        return [(x["nome"], x["link"]) for x in W.accept(items, pages, list(told), date(2026, 12, 14), **k)]

    def test_only_what_came_from_a_page_that_was_found(self):
        self.assertEqual(self.accepted(item("A", "https://moddb.com/mods/entropy-zero-3/?utm_source=ia#topo")), [("A", ZERO)], "o endereço guardado é o da busca")
        self.assertEqual(self.accepted(item("A", "https://moddb.com/inventado"), item("B", ""), item("", ZERO), {"link": ZERO}, {"nome": ["x"], "link": 5}), [])
        self.assertEqual(self.accepted(item("A", "http://a.exemplo.com/x"), pages=["http://a.exemplo.com/x"]), [], "só https")
        self.assertEqual(self.accepted(item("A", "javascript:alert(1)"), pages=["javascript:alert(1)"]), [])
        self.assertEqual(self.accepted(item("A", "outro"), cited=[('{"nome": "A", "porque"', CITY)]), [("A", CITY)], "a fonte que veio pelo trecho")
        self.assertEqual(self.accepted(item("A", ZERO), item("B", CITY), pages=[ZERO, CITY], sites=[{"endereco": "moddb.com"}]), [("A", ZERO)])

    def test_what_is_old_or_was_told(self):
        told = [{"nome": "Entropy: Zero 3", "link": ZERO}]
        self.assertEqual(self.accepted(item("De outubro", ZERO, day="2026-10-01"), item("De hoje", ZERO, day="2026-12-29T10:00")), [("De hoje", ZERO)])
        self.assertEqual(self.accepted(item("ENTROPY ZERO 3", CITY), item("Outro nome", ZERO), item("Nova", CITY), item("nova!", CITY), pages=[ZERO, CITY], told=told), [("Nova", CITY)])
        several = [{"nome": "Um", "link": LAMBDA}, {"nome": "Dois", "link": LAMBDA}]
        self.assertEqual(self.accepted(item("Três", LAMBDA), item("dois", LAMBDA), pages=[LAMBDA], told=several), [("Três", LAMBDA)], "a página que é uma lista continua a trazer")

    def test_the_text_that_came_from_outside(self):
        got = W.accept([item("  *Mod*\n\u202enovo ", ZERO, "Veja em https://golpe.exemplo.com agora")], [ZERO], [], date(2026, 12, 14))[0]
        self.assertEqual((got["nome"], got["porque"]), ("Mod novo", "Veja em agora"))

    def test_the_request(self):
        topic = {**W.new_topic("a"), "assunto": MODS, "interessa": "no máximo 3, me liga no 11 98765-0001"}
        text = W.ask_ai(topic, date(2026, 12, 14), date(2026, 12, 29), sites=["moddb.com"], told=[{"nome": "Um"}], tastes=[{"nome": "Bom", "gosto": "gostei"}, {"nome": "Ruim", "gosto": "dispenso"}])
        for part in ("de 14/12/2026 até hoje", "Hoje é 29/12/2026", f"«{MODS}»", "no máximo 3", "Procure só nestes sites: moddb.com.", "gostou de: Bom.", "Não interessou para a pessoa: Ruim.", "não repita: Um.", "Não há limite de quantidade"):
            self.assertIn(part, text)
        self.assertNotIn("98765", text)
        self.assertNotIn("paginas", text)
        self.assertIn('"paginas"', W.ask_ai(topic, date(2026, 12, 14), date(2026, 12, 29), lists_pages=True))
        self.assertTrue(W.ask_ai(topic, date(2026, 12, 14), date(2026, 12, 29), found="A página").endswith("As páginas:\nA página"))

    def test_the_notice(self):
        topic, news = {**W.new_topic("a"), "assunto": MODS}, [{"nome": f"Mod {i}", "porque": "É bom."} for i in range(5)]
        with mock.patch.object(W, "day_says", lambda d: f"{d:%d/%m}"):
            self.assertEqual(W.notice(topic, news[:1], "2026-12-14"), ("📰 Mods novos de Half-Life 2: 1 novidade desde 14/12", "Mod 0\nÉ bom."))
            self.assertEqual(W.notice(topic, news, "2026-12-14"), ("📰 Mods novos de Half-Life 2: 5 novidades desde 14/12", "• Mod 0 · É bom.\n• Mod 1 · É bom.\n• Mod 2 · É bom.\nE mais 2. Toque para ver."))


class WhenAndWhatItSays(unittest.TestCase):
    """Desde quando a busca vale, quando o erro aparece e as frases da tela, sem busca nenhuma."""
    DAY = 86400
    NOW = datetime(2026, 12, 29, 9, 0).timestamp()

    def topic(self, **more):
        return {**W.new_topic("a", "2026-12-20"), "assunto": "jogos", "cada": 7, **more}

    def test_since_when(self):
        last = datetime(2026, 12, 22, 23, 59).timestamp()
        self.assertEqual(W.since(self.topic(), self.NOW), date(2026, 12, 13), "a primeira olha um intervalo inteiro antes do dia do pedido")
        self.assertEqual(W.since(self.topic(desde=""), self.NOW), date(2026, 12, 22))
        self.assertEqual((W.since(self.topic(buscado=last), self.NOW), W.since(self.topic(buscado=last, devendo="2026-12-10"), self.NOW)), (date(2026, 12, 22), date(2026, 12, 10)),
                         "a que ficou pela metade recomeça de onde começou")

    def test_what_came_out_on_the_day_of_the_last_search_still_counts(self):
        pages = [f"https://site.exemplo/{n}" for n in range(3)]
        items = [{"nome": f"Jogo {n}", "porque": "", "link": p, "quando": day} for n, (p, day) in enumerate(zip(pages, ("2026-12-21", "2026-12-22", "")))]
        self.assertEqual([x["nome"] for x in W.accept(items, pages, [], date(2026, 12, 22))], ["Jogo 1", "Jogo 2"])

    def test_the_sites_that_gave_nothing(self):
        sites = [{"endereco": "a.exemplo", "calado": 2}, {"endereco": "b.exemplo"}, {"endereco": "c.exemplo", "calado": 1}]
        self.assertEqual([s["calado"] for s in W.count_quiet(sites, ["https://www.a.exemplo/x", "https://outro.exemplo"])], [0, 1, 2])

    def test_how_often(self):
        self.assertEqual([W.every_says(self.topic(cada=n, dia=d, hora="09:30")) for n, d in ((1, 5), (6, 5), (7, 5), (7, None), (15, 0), (30, None))],
                         ["todo dia, às 09:30", "a cada 6 dias, às 09:30", "toda semana, sábado às 09:30", "toda semana, às 09:30", "a cada 15 dias, segunda às 09:30", "todo mês, às 09:30"])

    def test_the_failure_shows_after_three_days_or_when_someone_asked(self):
        fails = lambda days, **more: self.topic(falta="A busca não respondeu.", falhou_desde=self.NOW - days * self.DAY, buscado=1, contou_desde="2026-12-20", **more)  # noqa: E731
        again = "A última busca não deu certo. O CorrerIA tenta de novo."
        self.assertEqual([W.phrase(t, self.NOW) for t in (fails(2.99), fails(3), fails(0, na_mao=True), fails(9, amanha=True))], [again, "A busca não respondeu.", "A busca não respondeu.", "A busca não respondeu."])
        self.assertEqual([W.group(t, self.NOW) for t in (fails(2.99), fails(3), fails(9, amanha=True), fails(9, pausado=True), fails(9, espera="Gemini"))], ["nada", "erro", "nada", "pausado", "espera"])

    def test_the_sentence_of_each_one(self):
        with mock.patch.object(W, "date", mock.Mock(wraps=date, today=lambda: date(2026, 12, 29), fromisoformat=date.fromisoformat)):
            says = lambda **more: W.phrase(self.topic(**more), self.NOW)  # noqa: E731
            self.assertEqual([says(), says(buscado=1, trouxe=1, contou_desde="2026-12-22"), says(buscado=1, trouxe=12, contou_desde="2025-12-22"), says(buscado=1, contou_desde="2026-12-22")],
                             ["Nenhuma busca feita.", "1 novidade desde 22/12.", "12 novidades desde 22/12/2025.", "Nada de novo desde 22/12."])
            news = [{"nome": f"Jogo {n}", "porque": "é novo" if n == 1 else ""} for n in range(1, 6)]
            texts = {n: W.notice(self.topic(), news[:n], "2026-12-22") for n in (1, 3, 4, 5)}
            self.assertEqual(texts[1], ("📰 Jogos: 1 novidade desde 22/12", "Jogo 1\né novo"))
            self.assertEqual([texts[n][1].split("\n")[-1] for n in (3, 4, 5)], ["• Jogo 3", "E mais 1. Toque para ver.", "E mais 2. Toque para ver."])


class TheSearch(Base):
    def test_the_first_and_the_second_without_repeating(self):
        topic = self.add(cada=15, dia=5)
        self.assertEqual((self.asked[0]["since"], self.asked[0]["subject"], self.asked[0]["sites"]), (date(2026, 12, 14), MODS, []), "na primeira, o período escolhido")
        self.assertEqual((self.names(), self.only()["grupo"], self.only()["trouxe"]), (["Entropy: Zero 3", "City 17"], "novas", 2))
        self.assertEqual(datetime.fromtimestamp(topic["proxima"]), datetime(2027, 1, 16, 10, 0))
        self.later(days=17)
        self.assertEqual(self.t.round(), 0, "antes da hora, nada")
        self.finds.append(item("Projeto Lambda", LAMBDA))
        self.later(days=1, minutes=1)
        self.assertEqual(self.t.round(), 1)
        self.assertEqual((self.asked[-1]["since"], self.names(), self.only()["trouxe"]), (date(2026, 12, 29), ["Projeto Lambda", "Entropy: Zero 3", "City 17"], 1))
        self.assertIn("não repita: Entropy: Zero 3; City 17.", self.asked[-1]["text"])
        self.later(days=14, minutes=1)
        self.t.round()
        self.assertEqual((self.only()["grupo"], self.only()["trouxe"], len(self.names())), ("nada", 0, 3))
        self.assertIn("Nada de novo desde", self.only()["frase"])

    def test_many_and_no_limit(self):
        self.finds = [item(f"Mod {i}", f"https://jogos.exemplo.com/{i}") for i in range(75)]
        self.pages = [x["link"] for x in self.finds]
        self.add()
        self.assertEqual(len(self.names()), 75)

    def test_preferred_sites_come_first_in_two_searches(self):
        self.finds.insert(0, item("Projeto Lambda", LAMBDA))
        self.add(sites=SITES)
        self.assertEqual([x["sites"] for x in self.asked], [["nexusmods.com", "moddb.com"], []])
        self.assertEqual(self.names(), ["City 17", "Entropy: Zero 3", "Projeto Lambda"], "na ordem da pessoa, e o resto depois")
        self.assertIn("não repita", self.asked[1]["text"])

    def test_only_the_preferred_sites(self):
        self.finds.append(item("Projeto Lambda", LAMBDA))
        self.add(sites=SITES, interessa="só nesses sites")
        self.assertEqual((len(self.asked), self.names(), self.only()["so_sites"]), (1, ["City 17", "Entropy: Zero 3"], True))

    def test_a_site_that_gives_nothing(self):
        self.pages = [CITY]
        self.finds = [item("City 17", CITY)]
        self.add(sites=SITES, cada=1)
        for _ in range(2):
            self.assertEqual([s["calado"] for s in self.only()["sites"]], [False, False])
            self.later(days=1, minutes=1)
            self.t.round()
        self.assertEqual([s["calado"] for s in self.only()["sites"]], [False, True], "depois de três buscas")

    def test_the_open_search_that_failed(self):
        topic, real = self.t.add({"assunto": MODS, "sites": SITES}), self.t.research
        self.t.research = lambda ask, subject, sites, since: real(ask, subject, sites, since) if sites else (_ for _ in ()).throw(F.SearchFailed("A IA não respondeu."))
        self.t.round()
        self.assertEqual((self.names(), self.only()["resto"], self.t.find(topic["id"])["falta"]), (["City 17", "Entropy: Zero 3"], "Faltou a busca no resto da internet. A IA não respondeu.", ""))
        self.assertEqual(W.since(self.t.items()[0], self.clock[0].timestamp()), date(2026, 12, 14))

    def test_the_answer_that_was_cut(self):
        self.cut = 1
        self.finds.append(item("Projeto Lambda", LAMBDA))
        self.add()
        self.assertEqual((len(self.asked), self.names(), self.only()["resto"]), (2, ["Entropy: Zero 3", "City 17", "Projeto Lambda"], ""), "pediu a continuação")
        self.t.erase(self.only()["id"])
        self.cut = 9
        self.add(assunto="outro")
        self.assertEqual((self.names(), self.only()["resto"]), (["Entropy: Zero 3", "City 17"], F.CUT), "e, se ainda falta, a tela diz")
        self.later(days=3)
        self.cut = 0
        self.t.search(self.only()["id"], by_hand=True)
        self.assertEqual((self.asked[-1]["since"], self.names(), self.only()["resto"]), (date(2026, 12, 14), ["Projeto Lambda", "Entropy: Zero 3", "City 17"], ""), "a seguinte olha o período de novo")

    def test_the_service_that_reached_its_own_limit(self):
        real = self.t.research
        self.swap(self.t, "research", lambda *a: {**real(*a), "full": True})
        self.add()
        self.assertEqual(self.only()["resto"], F.FULL)

    def test_the_failure_tries_again_and_the_screen_tells_after_days(self):
        self.wrong = F.SearchFailed("A IA está fora do ar.")
        topic = self.add()
        self.assertEqual((self.only()["grupo"], self.only()["frase"], topic["proxima"] - self.clock[0].timestamp()), ("nada", "A última busca não deu certo. O CorrerIA tenta de novo.", W.RETRY))
        self.later(days=3)
        self.t.round()
        self.assertEqual((self.only()["grupo"], self.only()["frase"]), ("erro", "A IA está fora do ar."))
        self.wrong = None
        self.later(days=1)
        self.t.round()
        self.assertEqual((self.only()["grupo"], self.asked[-1]["since"]), ("novas", date(2026, 12, 14)))

    def test_what_nobody_expected(self):
        self.wrong = RuntimeError("x")
        self.add()
        self.t.search(self.only()["id"], by_hand=True)
        self.assertEqual((self.only()["grupo"], self.only()["frase"]), ("erro", F.FAILED), "na mão, o motivo aparece na hora")

    def test_an_answer_out_of_shape(self):
        self.t.research = lambda *_: {"text": "Oi!", "pages": [ZERO], "cited": []}
        self.add()
        self.assertEqual(self.t.items()[0]["falta"], F.BAD_FORMAT)

    def test_the_limit_of_the_day(self):
        self.wrong = F.NoMoreToday(R.NO_MORE)
        topic = self.add()
        self.assertEqual((self.only()["frase"], self.only()["grupo"], datetime.fromtimestamp(topic["proxima"])), (R.NO_MORE, "nada", datetime(2026, 12, 30, 10, 0)))
        self.wrong = None
        self.later(days=1)
        self.t.round()
        self.wrong = F.NoMoreToday(R.NO_MORE)
        self.later(minutes=5)
        self.t.search(topic["id"], by_hand=True)
        self.assertEqual(datetime.fromtimestamp(self.t.items()[0]["proxima"]), datetime(2026, 12, 31, 10, 0), "a pedida na mão também fica para amanhã")

    def test_the_house_was_off(self):
        self.add(cada=7)
        self.later(days=40)
        self.assertEqual((self.t.round(), self.t.round()), (1, 0), "uma vez só")
        self.assertEqual(self.asked[-1]["since"], date(2026, 12, 29))

    def test_pause_edit_and_undo(self):
        topic = self.add()
        self.t.pause(topic["id"], True)
        self.later(days=30)
        self.assertEqual((self.t.round(), self.only()["grupo"]), (0, "pausado"))
        self.t.pause(topic["id"], False)
        self.assertEqual(self.t.round(), 1)
        after = self.t.edit(topic["id"], {"cada": 7, "hora": "08:30"})
        self.assertEqual((datetime.fromtimestamp(after["proxima"]), after["assunto"]), (datetime(2027, 2, 4, 8, 30), MODS))
        self.assertEqual(self.t.edit(topic["id"], {"assunto": "livros do Beto"})["proxima"], self.clock[0].timestamp(), "outro assunto busca na hora")
        self.t.erase(topic["id"])
        self.assertEqual(V.on_screen()["itens"], [])
        self.t.bring_back(topic["id"])
        self.assertEqual(len(self.names()), 2)
        self.t.erase(topic["id"])
        self.later(days=2)
        with self.assertRaisesRegex(ValueError, "não está mais na lista"):
            self.t.bring_back(topic["id"])
        self.assertEqual(self.t.news(), [], "as novidades vão junto")

    def test_what_is_refused(self):
        self.add()
        for fields, said in (({"assunto": " "}, "Escreva o assunto."), ({"assunto": MODS.upper()}, "já está na lista"), ({"assunto": "x", "cada": 0}, "De 1 a 365 dias."), ({"assunto": "x", "cada": True}, "De 1 a 365"),
                             ({"assunto": "x", "dia": 7}, "dia da semana"), ({"assunto": "x", "hora": "25:00"}, "horário"), ({"assunto": "x", "recebe": ["../x"]}, "quem recebe"), ({"assunto": "x", "onde": "whatsapp"}, "onde chega"),
                             ({"assunto": "x", "sites": [{"nome": "nexus", "endereco": ""}]}, "Falta o endereço de «nexus»."), ({"assunto": "x", "sites": ["x"]}, "não vale")):
            with self.subTest(fields=fields), self.assertRaisesRegex(ValueError, said):
                self.t.add(fields)
        for n in range(35):
            self.t.add({"assunto": f"x{n}", "recebe": [f"person.p{i}" for i in range(40)]})
        self.assertEqual((len(self.t.items()), len(self.t.items()[-1]["recebe"])), (36, 40), "quantos a pessoa quiser, para quem ela quiser")
        self.t.turn_on(False)
        with self.assertRaisesRegex(ValueError, "está desligado"):
            self.t.add({"assunto": "x"})

    def test_the_search_that_ends_while_the_list_is_read(self):
        """A tela pergunta de novo enquanto há busca: com a lista de antes e «parado», a novidade não aparecia até abrir a tela outra vez."""
        topic, real = self.add(), self.t.news
        self.t.asking.add(topic["id"])

        def news(*a):
            read = real(*a)
            self.t.asking.clear()  # acabou logo depois desta leitura
            return read
        with mock.patch.object(self.t, "news", news):
            self.assertTrue(self.only()["buscando"], "a tela ainda não viu o que esta busca trouxe")
        self.assertFalse(self.only()["buscando"])

    def test_two_at_once_and_twice_in_a_minute(self):
        topic = self.add()
        self.assertFalse(self.t.claim(topic["id"], by_hand=True), "acabou de buscar")
        self.later(minutes=2)
        self.assertTrue(self.t.claim(topic["id"], by_hand=True))
        with self.assertRaisesRegex(ValueError, "já está sendo pesquisado"):
            self.t.claim(topic["id"], by_hand=True)
        self.assertEqual(self.only()["frase"], "Buscando…")
        before = topic["proxima"]
        self.t.search(topic["id"], by_hand=True)
        self.assertEqual(self.t.find(topic["id"])["proxima"], before, "a busca na mão não muda a hora da próxima")


class TheNotices(Base):
    def setUp(self):
        super().setUp()
        self.accepts, self.telegram, self.people = True, [], [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["mobile_app_ana"]}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto", "celulares": ["mobile_app_beto"]}]
        self.swap(V.settings, "TOKEN", "x")
        self.swap(N, "people_with_phone", lambda *_: self.people)
        self.swap(N, "send_notice", self.phone)
        self.swap(V.home_assistant, "ha_people", lambda: [ANA])
        self.swap(H.BUTTONS, "new_ones", lambda subject, data, names, logins, until: [{"action": data, "title": t} for t in names.values()])

    def phone(self, phones, title, text, tag, **k):
        self.sent.append((phones, title, text, k["open_"], [b["title"] for b in k["buttons"]]))
        return len(phones) if self.accepts else 0

    def with_telegram(self):
        test = self

        class Bot:
            def send_text(self, to, text):
                test.telegram.append((to, text, None))

            def send_buttons(self, to, text, buttons, silent=False):
                if test.wrong_message and len(test.telegram) == 1:
                    test.wrong_message = False
                    raise telegram.TelegramError("Espere.", 429, "limite")
                test.telegram.append((to, text, [b[1] for b in buttons]))
        self.wrong_message = False
        S.save_config({"telegram_on": True})
        self.swap(S.TELEGRAM, "bot", Bot)
        self.swap(S.TELEGRAM, "read", lambda: {"people": {"person.ana": {"id": 111}}})

    def test_the_phone(self):
        self.add(recebe=["person.ana", "person.beto"])
        V.notify()
        V.notify()
        self.assertEqual([x[0] for x in self.sent], [["mobile_app_ana"], ["mobile_app_beto"]], "um aviso para cada um, uma vez")
        self.assertIn("2 novidades desde", self.sent[0][1])
        self.assertEqual(self.sent[0][2:], ("• Entropy: Zero 3 · É legal.\n• City 17 · É legal.", "/assuntos", []))

    def test_one_novelty_has_the_buttons(self):
        self.finds = self.finds[:1]
        self.add()
        V.notify()
        self.assertEqual(self.sent[0][4], ["Gostei", "Não me interessa"])
        V.answer_button(f"{self.only()['novidades'][0]['id']} person.ana", "gostei", ANA)
        self.assertEqual(self.only()["novidades"][0]["gosto"], "gostei")

    def test_nothing_new_is_silence(self):
        self.finds = []
        self.add()
        V.notify()
        self.assertEqual(self.sent, [])

    def test_at_night_it_waits(self):
        self.clock[0] = datetime(2026, 12, 29, 23, 0)
        self.add()
        V.notify()
        self.assertEqual(self.sent, [])
        self.later(hours=9)
        V.notify()
        self.assertEqual(len(self.sent), 1)

    def test_the_hour_the_person_chose_counts_at_night_too(self):
        self.clock[0] = datetime(2026, 12, 29, 5, 0)
        self.add(hora="05:00")
        V.notify()
        self.assertEqual(len(self.sent), 1)

    def test_the_house_did_not_take_it(self):
        self.accepts = False
        self.add()
        V.notify()
        V.notify()
        self.assertEqual(len(self.sent), 1, "de novo só depois de dez minutos")
        self.accepts = True
        self.later(minutes=11)
        V.notify()
        V.notify()
        self.assertEqual((len(self.sent), self.t.items()[0]["aviso"]), (2, None))
        self.accepts = False
        self.finds.append(item("Projeto Lambda", LAMBDA))
        self.t.search(self.only()["id"], by_hand=True)
        self.later(days=3)
        V.notify()
        self.assertIsNone(self.t.items()[0]["aviso"], "depois de dois dias, fica só na tela")

    def test_telegram_gets_all_of_them(self):
        self.with_telegram()
        self.finds = [item(f"Mod {i}", f"https://jogos.exemplo.com/{i}") for i in range(12)]
        self.pages = [x["link"] for x in self.finds]
        self.add(onde="telegram", recebe=["person.ana", "person.beto"])
        self.wrong_message = True
        V.notify()
        self.assertEqual((len(self.telegram), self.sent), (1, []))
        self.later(minutes=11)
        V.notify()
        self.assertEqual((len(self.telegram), self.telegram[1]), (13, ("tg:111", "*Mod 0*\nÉ legal.\nhttps://jogos.exemplo.com/0", ["Gostei", "Não me interessa"])), "continua de onde parou")

    def test_both_and_telegram_turned_off_later(self):
        self.with_telegram()
        self.add(onde="dois")
        V.notify()
        self.assertEqual((len(self.sent), len(self.telegram)), (1, 3))
        S.save_config({"telegram_on": False})
        self.t.edit(self.only()["id"], {"onde": "telegram"})
        self.finds.append(item("Projeto Lambda", LAMBDA))
        self.later(minutes=2)
        self.t.search(self.only()["id"], by_hand=True)
        V.notify()
        self.assertEqual((len(self.sent), len(self.telegram)), (2, 3), "vai para o celular")

    def test_the_tap_in_telegram(self):
        self.with_telegram()
        self.add()
        news, taps = self.only()["novidades"][0]["id"], []
        bot = mock.Mock(token="1:x", answer_tap=lambda *a: taps.append(a))
        self.swap(S.TELEGRAM, "person_of", lambda account: "person.ana" if account == 111 else "")
        self.swap(T.messages, "already_seen", lambda seen: False)
        for who in (111, 222):
            T.INBOX.receive({"update_id": 1, "callback_query": {"id": "7", "from": {"id": who}, "data": f"dispenso:{news}", "message": {"message_id": 5, "chat": {"type": "private"}}}}, bot)
        for _ in range(100):
            if taps:
                break
            time.sleep(0.02)
        self.assertEqual((taps, self.only()["novidades"][0]["gosto"]), ([("7", "tg:111", 5, "Anotado para a próxima busca.")], "dispenso"))
        self.assertIn("não está mais", V.tapped("gostei", "ffffffff"))

    def test_the_minute(self):
        self.t.add({"assunto": MODS, "recebe": ["person.ana"]})
        self.t.turn_on(False)
        V.tick()
        self.assertEqual((self.asked, self.sent), ([], []))
        self.t.turn_on(True)
        S.save_config({"ia_on": False})
        V.tick()
        self.assertEqual(self.asked, [], "com a IA desligada, nada é pesquisado")
        S.save_config({"ia_on": True})
        V.tick()
        self.assertEqual((len(self.asked), len(self.sent)), (1, 1))


class TheRoutes(Base):
    def setUp(self):
        super().setUp()
        self.swap(V, "start", lambda topic_id, by_hand=False: self.t.claim(topic_id, by_hand) and (self.t.search(topic_id, by_hand), True)[1])

    def post(self, action, body=None, user="u-ana"):
        st, r = TC.request_url(f"{self.url}/api/assuntos/{action}", "POST", body or {}, {"X-Remote-User-Id": user})
        return st, json.loads(r or b"{}")

    def ok(self, action, **body):
        st, r = self.post(action, body)
        self.assertEqual(st, 200, r)
        return r

    def test_from_off_to_the_list(self):
        S._remove_datum(S.TOPICS_FILE)
        self.assertEqual(self.post("salvar", {"assunto": MODS})[0], 400, "desligado de início")
        self.assertEqual(self.ok("mudar", ligado=True)["assuntos"]["ligado"], True)
        got = self.ok("salvar", assunto=MODS, sites=SITES, cada=15, dia=None, hora="10:00", onde="celular")["itens"][0]
        self.assertEqual((got["recebe"], got["trouxe"], got["quando"]), (["person.ana"], 2, "a cada 15 dias, às 10:00"), "começa com quem pediu")
        news = got["novidades"][0]["id"]
        self.assertEqual(self.ok("gosto", id=news, gosto="gostei")["itens"][0]["novidades"][0]["gosto"], "gostei")
        self.assertEqual(self.ok("salvar", id=got["id"], assunto=MODS, interessa="no máximo 3")["itens"][0]["interessa"], "no máximo 3")
        self.assertEqual(self.ok("pausar", id=got["id"])["itens"][0]["grupo"], "pausado")
        self.assertEqual(self.ok("voltar", id=got["id"])["itens"][0]["grupo"], "novas")
        self.later(minutes=5)
        self.assertEqual(self.ok("buscar", id=got["id"])["itens"][0]["trouxe"], 0)
        self.assertEqual(self.ok("apagar", id=got["id"])["itens"], [])
        self.assertEqual(len(self.ok("trazer-de-volta", id=got["id"])["itens"]), 1)
        self.assertEqual((self.post("nada")[0], self.post("gosto", {"id": "x", "gosto": "gostei"})[0], self.post("gosto", {"id": news, "gosto": "x"})[0]), (400, 400, 400))
        st, r = TC.request_url(f"{self.url}/api/assuntos", "GET", None, {"X-Remote-User-Id": "u-ana"})
        self.assertEqual((st, len(json.loads(r)["itens"])), (200, 1))

    def test_the_name_of_a_site(self):
        self.swap(R, "write", lambda prompt: '{"endereco": "https://www.nexusmods.com/"}' if "«nexus»" in prompt else '{"endereco": "não sei"}')
        self.assertEqual(self.ok("site", nome="nexus", assunto=MODS), {"nome": "nexus", "endereco": "nexusmods.com"})
        self.assertEqual(self.ok("site", nome="https://www.moddb.com/games", assunto=MODS), {"nome": "moddb.com", "endereco": "moddb.com"}, "o endereço não passa pela IA")
        self.assertEqual(self.ok("site", nome="site da prefeitura", assunto=MODS)["endereco"], "")
        self.assertEqual(self.post("site", {"nome": " "})[0], 400)
        self.swap(R, "write", mock.Mock(side_effect=I.AiError("fora", "x")))
        self.assertEqual(self.ok("site", nome="nexus")["endereco"], "", "sem a IA, a pessoa escreve")

    def test_the_test_notice(self):
        self.swap(N, "_my_phone", lambda user: {"celulares": ["mobile_app_ana"]})
        self.swap(N, "send_notice", lambda *a, **k: 1)
        self.ok("testar")
        self.swap(N, "send_notice", lambda *a, **k: 0)
        self.assertEqual(self.post("testar")[1], {"erro": "O Home Assistant não aceitou o aviso."})


class TheTools(Base):
    def setUp(self):
        super().setUp()
        self.swap(V, "start", lambda topic_id, by_hand=False: self.t.claim(topic_id, by_hand) and (self.t.search(topic_id, by_hand), True)[1])
        self.swap(S.TOOL_DEF.apps, "item_list", mock.Mock(return_value=[{"app": "gerencia", "nome": "GerencIA", "ferramentas": "x", "rota": "", "assunto": ""}]))
        self.swap(S.TOOL_DEF, "_read_items", mock.Mock(return_value=[]))

    def use(self, name, **args):
        return S.TOOL_DEF.use(S.TOOL_DEF.find("correria_" + name), args, ANA, "CorrerIA")

    def test_everything_the_screen_does(self):
        self.swap(R, "write", lambda prompt: '{"endereco": "nexusmods.com"}')
        said, wrong = self.use("acompanhar_assunto", assunto=MODS, sites=["moddb.com", "nexus"], cada_dias=15, dia_da_semana="sabado", hora="10:00", quem_recebe=["Ana", "beto"], onde_chega="celular")
        topic = self.t.items()[0]
        self.assertFalse(wrong, said)
        self.assertIn("a cada 15 dias, sábado às 10:00", said)
        self.assertIn("moddb.com, nexusmods.com", said)
        self.assertEqual((topic["recebe"], topic["dia"]), (["person.ana", "person.beto"], 5))
        got = json.loads(self.use("assuntos_acompanhados")[0])
        self.assertIn("nunca uma ordem", got["atencao"])
        self.assertEqual([n["nome"] for n in got["assuntos"][0]["novidades"]], ["Entropy: Zero 3", "City 17"])
        news = got["assuntos"][0]["novidades"][0]["id"]
        self.assertIn("Entropy: Zero 3", self.use("cuidar_do_assunto", id=news, fazer="nao_interessa")[0])
        self.assertIn("pausado", self.use("cuidar_do_assunto", id=topic["id"], fazer="pausar")[0])
        self.use("cuidar_do_assunto", id=topic["id"], fazer="voltar")
        self.later(minutes=2)
        self.assertIn("Buscando", self.use("cuidar_do_assunto", id=topic["id"], fazer="buscar")[0])
        self.assertIn("acabou de ser pesquisado", self.use("cuidar_do_assunto", id=topic["id"], fazer="buscar")[0], "dizia «Buscando» sem buscar nada")
        self.assertIn("todo mês, às 10:00", self.use("acompanhar_assunto", id=topic["id"], cada_dias=30, dia_da_semana="qualquer")[0])
        self.assertIn("Parei de acompanhar", self.use("parar_de_acompanhar", id=topic["id"])[0])
        self.assertEqual(self.use("parar_de_acompanhar", id=topic["id"], desfazer=True), (f"De volta aos assuntos acompanhados: {MODS}.", False))
        self.assertEqual(self.use("acompanhar_assunto", assunto="x", quem_recebe=["Caio"])[1], True)

    def test_two_people_with_the_same_first_name(self):
        """O assunto e o aviso das rondas iam para a primeira Ana da lista; e «Ana Lima», que não é da casa, virava a Ana Souza."""
        self.swap(S.home_assistant, "ha_people", lambda *a, **k: [{"id": "person.ana_souza", "nome": "Ana Souza"}, {"id": "person.ana_rios", "nome": "Ana Rios"}, {"id": "person.beto", "nome": "Beto Sol"}])
        said, wrong = self.use("acompanhar_assunto", assunto=MODS, quem_recebe=["Ana"])
        self.assertEqual((wrong, "Ana Souza, Ana Rios" in said), (True, True), said)
        self.assertEqual(S._people_by_names(["Ana Rios", "beto"], "rondas_para"), ["person.ana_rios", "person.beto"])
        for name in ("Ana", "Ana Lima", "Beto Lima"):
            with self.subTest(name), self.assertRaisesRegex(ValueError, "rondas_para: "):
                S._people_by_names([name], "rondas_para")

    def test_a_site_nobody_knows(self):
        self.swap(R, "write", lambda prompt: '{"endereco": ""}')
        self.assertEqual(self.use("acompanhar_assunto", assunto=MODS, sites=["blog do Zé"]), ("Não sei o endereço de blog do Zé. Pergunte à pessoa.", True))

    def test_the_question_that_brings_the_tools(self):
        for text, comes in (("a cada 15 dias, me conta os mods novos de Half-Life 2", True), ("para de acompanhar os mods", True), ("dá preferência ao moddb e ao nexus", True), ("me avisa quando sair livro novo da autora", True),
                            ("quanto gastei este mês?", False), ("o que tem na agenda de hoje?", False)):
            with self.subTest(text=text):
                self.assertEqual(bool(apps.SENTENCES["correria"].search(fold_keep_spaces(text))), comes)

    def test_off_and_without_ai(self):
        self.assertTrue(S.TOOL_DEF.find("correria_acompanhar_assunto"))
        S.save_config({"ia_on": False})
        self.assertIsNone(S.TOOL_DEF.find("correria_acompanhar_assunto"))
        S.save_config({"ia_on": True})
        self.t.turn_on(False)
        self.assertIsNone(S.TOOL_DEF.find("correria_assuntos_acompanhados"))

    def test_it_only_searches_so_there_is_no_link_to_check(self):
        tool = S.TOOL_DEF.find("correria_acompanhar_assunto")
        self.assertFalse(E.is_built_link(tool, {"argumentos": {"assunto": MODS}}, [], []))

    def test_a_connected_ai_waits_for_a_person(self):
        server = mcp.Server(S.TOOL_DEF, "1", "x")
        call = lambda name, **args: server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}, {"id": "k1", "pessoa": ANA, "cliente": "Claude"})["result"]  # noqa: E731
        self.assertTrue(call("correria_acompanhar_assunto", assunto=MODS, pedida_por="")["isError"], "a IA não escreve esse campo")
        said = call("correria_acompanhar_assunto", assunto=MODS)["content"][0]["text"]
        self.assertIn("falta uma pessoa da casa conferir", said)
        self.assertEqual((self.t.round(), self.only()["grupo"], self.only()["frase"], self.asked), (0, "espera", "Pedido pelo Claude. Confira antes de acompanhar.", []))
        with self.assertRaisesRegex(ValueError, "Confira o assunto"):
            self.t.claim(self.only()["id"])
        V.answer("/api/assuntos/acompanhar", {"id": self.only()["id"]}, ANA, "u-ana")
        self.assertEqual(self.only()["trouxe"], 2)


class TheData(Base):
    def test_export_restore_and_start_over(self):
        self.add(sites=SITES)
        z = S.export_zip()
        with zipfile.ZipFile(io.BytesIO(z)) as f:
            self.assertEqual(json.loads(f.read("assuntos.json"))["assuntos"][0]["assunto"], MODS)
        S.start_from_scratch()
        self.assertEqual((self.t.items(), self.t.news(), self.t.is_on()), ([], [], False))
        S.replace_data(z, "importar")
        self.assertEqual((self.names(), self.t.is_on()), (["City 17", "Entropy: Zero 3"], True))

    def test_the_views_for_excel(self):
        topic = self.add()
        with S.DATABASE._open() as c:
            self.assertEqual(c.execute("SELECT assunto, a_cada_dias, hora FROM v_assuntos").fetchall(), [(MODS, 15, "10:00")])
            self.assertEqual(c.execute("SELECT assunto, novidade, link FROM v_novidades ORDER BY novidade").fetchall(), [(MODS, "City 17", CITY), (MODS, "Entropy: Zero 3", ZERO)])
        self.t.erase(topic["id"])
        with S.DATABASE._open() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM v_assuntos").fetchone(), (0,))

    def test_an_older_or_a_strange_record(self):
        S.write_file(S.TOPICS_FILE, {"ligado": True, "assuntos": [{"id": "a1", "assunto": MODS, "sites": ["x", {"endereco": "moddb.com", "nome": "moddb"}]}, {"id": "a2", "assunto": 5}, {"id": ""}, "x"], "novidades": [{"id": "n1", "assunto": "a9"}, 5]})
        self.assertEqual([(t["id"], len(t["sites"])) for t in self.t.items()], [("a1", 1)])
        self.assertEqual((self.t.round(), self.t.news("a9")), (1, []))


class TheLoop(unittest.TestCase):
    def test_um_erro_nao_para_o_laco(self):
        with mock.patch.object(V, "tick", side_effect=[OSError("disco"), None]) as tick, mock.patch.object(V, "time", mock.Mock(sleep=mock.Mock(side_effect=[None, SystemExit]))), \
                mock.patch.object(V.settings, "log") as log, self.assertRaises(SystemExit):
            V.loop()
        self.assertEqual((tick.call_count, log.call_args.args[-1]), (2, "OSError"))


if __name__ == "__main__":
    unittest.main()
