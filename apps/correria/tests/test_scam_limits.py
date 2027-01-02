"""O «É golpe?», no limite: o site de quase cinco anos, a marca de nome curto, a chave do Pix de cada tipo, o pedaço da mensagem que aparece e o que fazer no fim. Lojas e bancos inventados."""
import unittest
import unittest.mock as mock
from datetime import date

from services import scam_signs as G
from tests import test_scam as T

TODAY = date(2026, 12, 26)
BRANDS = [("do Banco Exemplo", "bancoexemplo.com.br", (), ("bancoexemplo",), ("banco exemplo",)), ("do Banco Onça", "oncapg.com.br", (), ("oncapg",), ("banco onca",)),
          ("do Lojão", "lojao.com.br", (), ("lojao",), ("lojao",)), ("do Ouro", "ouropg7.com.br", (), ("ouropg7",), ()), T.G_BRANDS[-1]]


class Base(unittest.TestCase):
    def setUp(self):
        self.created = {}
        for name, new in (("BRANDS", BRANDS), ("BAIT_WORDS", {"seguro"})):
            self.swap(G, name, new)

    def swap(self, where, name, new):
        p = mock.patch.object(where, name, new)
        p.start()
        self.addCleanup(p.stop)

    def check(self, text, **k):
        return G.check(text, self.created.get, TODAY, **k)

    def signs(self, text, **k):
        return [s.replace("․", ".").replace("*", "") for s in self.check(text, **k)["sinais"]]


class TheSites(Base):
    def test_the_registered_name(self):
        """exemplo.com.br e exemplo.com.pt têm três partes; exemplo.io e exemplo.site, duas."""
        says = {"www.a.exemplo.com.br": "exemplo.com.br", "a.exemplo.com.pt": "exemplo.com.pt", "a.exemplo.io": "exemplo.io", "a.com.site": "com.site", "a.exemplo.site": "exemplo.site"}
        self.assertEqual({h: G.root(h) for h in says}, says)

    def test_a_word_that_is_also_an_ending(self):
        """Um final que também é palavra só vale com a barra ou com duas partes antes dele."""
        ending = sorted(G.ONLY_WITH_PATH)[0]
        found = lambda t: [d["host"] for d in G.addresses(t)]  # noqa: E731
        self.assertEqual([found(f"veja exemplo.{ending}"), found(f"veja exemplo.{ending}/x"), found(f"veja a.exemplo.{ending}"), found(f"veja a.b.exemplo.{ending}")],
                         [[], [f"exemplo.{ending}"], [f"a.exemplo.{ending}"], [f"a.b.exemplo.{ending}"]])

    def brand(self, host):
        found, its = G.address_brand({"host": host, "site": G.root(host)})
        return found and found[0], its

    def test_the_brand_it_imitates(self):
        """A troca que engana o olho vale também num nome curto; o nome dentro de outro, só a partir de seis letras; um site do governo não imita ninguém."""
        self.assertEqual([self.brand(h) for h in ("l0ja0.com.br", "meuoncapgnovo.com", "oncapg.com.br", "meulojaonovo.com", "lojaoseguro.com", "bancoexemplo.sp.gov.br", "meuouropg7.com", "oncopg.com", "lojax.com")],
                         [("do Lojão", False), ("do Banco Onça", False), ("do Banco Onça", True), (None, False), ("do Lojão", False), (None, False), ("do Ouro", False), ("do Banco Onça", False), (None, False)])
        self.assertEqual(G.address_brand({"host": "10.0.0.9", "site": "10.0.0.9", "ip": True}), (None, False))

    def test_how_old_the_site_is(self):
        """Menos de seis meses é sinal; com cinco anos, um site com o nome inteiro da marca costuma ser dela."""
        ages = {"2026-12-26": "foi criado hoje", "2026-12-25": "tem 1 dia", "2026-10-28": "tem 59 dias", "2026-10-26": "tem 2 meses", "2026-06-27": "tem 5 meses", "2026-06-26": ""}
        for day, says in ages.items():
            self.created["novinho.com.br"] = day
            got = [s for s in self.signs("https://novinho.com.br/x") if "foi criado" in s or "tem" in s]
            self.assertEqual([says in s for s in got], [True] if says else [], (day, got))
        text = " ".join(G.check("https://novinho.com.br/x", lambda site: "2024-01-01", date(2024, 3, 1))["sinais"])  # 60 dias, e dois meses certos
        self.assertIn("tem 2 meses", text)
        for day, imitates in (("2021-12-27", True), ("2021-12-26", False), ("2021-11-26", False)):
            self.created.update({"bancoexemplo.net": day, "oncapgseguro.com": day})
            self.assertEqual(any("imita o nome do Banco Exemplo" in s for s in self.signs("https://bancoexemplo.net/")), imitates, day)
            self.assertTrue(any("imita o nome do Banco Onça" in s for s in self.signs("https://oncapgseguro.com/")), "o nome colado em outra palavra não é o dela")

    def test_months(self):
        self.assertEqual([G._months(date(2024, 11, 15), date(2026, 1, d)) for d in (14, 15, 16)], [13, 14, 14])

    def test_the_official_ending(self):
        facts = [f.replace("․", ".") for f in self.check("https://www.receita.exemplo.jus.br/x")["fatos"]]
        self.assertTrue(any("termina em .jus.br, que só órgão público tem" in f for f in facts), facts)

    def test_the_first_three(self):
        says = lambda n: any("conferi os 3 primeiros" in f for f in self.check(" ".join(f"https://site{k}.com.br/x" for k in range(n)))["fatos"])  # noqa: E731
        self.assertEqual([says(n) for n in (2, 3, 4)], [False, False, True])

    def test_the_answer_of_the_registry_for_a_day(self):
        asked, time = [], [1000.0]
        self.addCleanup(G._sites.clear)
        G._sites.clear()
        self.swap(G, "REGISTRY", mock.Mock(created=lambda site, clock: asked.append(site) or "2026-01-01"))
        for at, times in ((1000, 1), (87_399, 1), (87_400, 2)):
            time[0] = float(at)
            self.assertEqual((G.created_at("exemplo.com", lambda: time[0]), len(asked)), ("2026-01-01", times))


class ThePix(Base):
    def test_the_kind_of_key(self):
        """O CPF com o resto 1 (o dígito é 0) e com o resto 2 (o dígito é 9); um número só, repetido, não é um CPF; com dois números diferentes, é."""
        self.assertEqual([G.key_kind(k) for k in ("000.000.037-00", "000.000.001-91", "050.000.000-05", "111.111.111-11", "000.000.001-01")], ["cpf", "cpf", "cpf", "", ""])

    def test_a_key_near_the_word(self):
        """A chave vale até 90 letras depois da palavra Pix."""
        self.assertEqual([G.loose_key("pix" + " " * n + "52998224725") for n in (1, 79, 80)], ["cpf", "cpf", ""])

    def test_the_key_of_a_person(self):
        """A empresa de que a mensagem fala não recebe na chave de uma pessoa; sem empresa, ou na chave de uma empresa, é só um fato."""
        said = lambda text: (any("chave do Pix" in s for s in self.signs(text)), any("chave do Pix" in f for f in self.check(text)["fatos"]))  # noqa: E731
        self.assertEqual([said(t) for t in ("Banco Exemplo: chave pix 529.982.247-25", "A chave pix é 529.982.247-25", "Banco Exemplo: chave pix 11.222.333/0001-81")], [(True, False), (False, True), (False, True)])


class TheMessage(Base):
    def test_what_is_around_the_signal(self):
        """Até 25 letras antes e 30 depois, sem cortar uma palavra no meio."""
        def cut(before, after):
            return G._excerpt(before + "SINAL" + after, len(before), len(before) + 5)
        self.assertEqual(cut("primeiro segunda terceir ", ""), "primeiro segunda terceir SINAL")
        self.assertEqual(cut("primeira segunda terceira ", ""), "segunda terceira SINAL")
        self.assertEqual(cut("abc primeiro segunda terceir ", ""), "segunda terceir SINAL")
        self.assertEqual(cut("x" * 40, ""), "SINAL")
        self.assertEqual(cut("", " primeiro segunda terceira qua"), "SINAL primeiro segunda terceira qua")
        self.assertEqual(cut("", " primeiro segunda terceira quar"), "SINAL primeiro segunda terceira")
        self.assertEqual(cut("", " primeiro segunda terceira qua fim"), "SINAL primeiro segunda terceira")
        self.assertEqual([G._cleaned("a" * n, 10) for n in (10, 11)], ["a" * 10, "a" * 10 + "…"])

    def test_what_the_ai_points_out(self):
        """O trecho que a IA diz ter visto precisa estar na mensagem, e ter de 6 a 200 letras."""
        text = "corre! " + "y" * 200 + "z"
        self.assertEqual([bool(G.checks({"pressa": p}, text)) for p in ("corre!", "orre!", "y" * 200, "y" * 200 + "z", "corram")], [True, False, True, False, False])

    def test_the_question_of_the_person(self):
        """Uma frase curta (até 90 letras) é a pergunta; uma comprida é da mensagem."""
        question = "isso e golpe" + " " * 0 + "?"
        for n, kind in ((90, "forte"), (91, "")):
            sentence = "x" * (n - len(question) - 1) + " " + question
            self.assertEqual(G.separate(sentence + "\nPague já")[0], kind)

    def test_something_to_check(self):
        self.assertEqual([G.has_something_to_check(t) for t in ("https://exemplo.com/x", "000201010212", "chave pix 529.982.247-25", "mudei de numero", "bom dia", "", None)], [True, True, True, True, False, False, False])

    def test_without_the_day(self):
        """Sem dizer o dia, vale o de hoje."""
        asked = []
        G.suspicious("https://novinho.com.br/x", lambda site: asked.append(site) or date.today().isoformat())
        self.assertEqual(asked, ["novinho.com.br"])
        self.assertTrue(G.suspicious("https://novinho.com.br/x", lambda site: date.today().isoformat()))
        self.assertFalse(G.suspicious("https://novinho.com.br/x", lambda site: "2015-01-01", TODAY))

    def test_what_to_do_in_the_end(self):
        """«Não toque no link» só com um link e um sinal; «Na dúvida» quando não há o que mais dizer; e o nome no banco antes de pagar."""
        self.created["antigo.com.br"], self.created["novo.com.br"] = "2010-01-01", "2026-12-20"
        touch, doubt, pay = "Não toque no link", "Na dúvida", "Antes de pagar"
        for text, says in (("https://novo.com.br/x", [touch]), ("https://antigo.com.br/x", [doubt]), ("bom dia", [doubt]), ("urgente", [doubt]), ("mudei de numero", []), ("chave pix 529.982.247-25", [pay]),
                           (T.pix(), [pay]), ("https://antigo.com.br/x chave pix 529.982.247-25", [doubt, pay])):
            got = self.check(text)["texto"]
            self.assertEqual([t for t in (touch, doubt, pay) if t in got], says, text)

    def test_the_words_of_the_signal(self):
        """O trecho entre aspas só com oito letras ou mais: «Ligue» sozinho não diz nada."""
        says = lambda words: self.signs("bom dia", from_ai={"pressa": words})[0]  # noqa: E731
        self.assertEqual([says("corra já"), says("corra j")], ["Tem pressa: «corra já».", "Tem pressa."])
