"""O texto de uma página (helpers/page_text.py) e as datas de um e-mail (services/email_events.py) em HTML torto: comentários colados, marcas a mais, o que é menu e as letras de antes."""
import unittest
from datetime import date

from helpers import page_text as T
from services import email_events as M

LONG = "Este é o miolo da página, com letras de sobra."


def lines(html):
    return [(x.text, x.side) for x in T.parse(html).lines]


class ThePage(unittest.TestCase):
    def test_the_comments(self):
        """Um comentário vazio e dois colados saem, e o texto em volta fica; o que não fecha leva o resto."""
        self.assertEqual(lines("<p>um<!---->dois<!-- a --><!-- b -->três</p>"), [("um dois três", False)])
        self.assertEqual(lines("<p>um</p><!-- aberto <p>dois</p>"), [("um", False)])

    def test_the_title(self):
        """O primeiro <title>, e nunca o que está num script ou num campo."""
        self.assertEqual([T.parse(h).title for h in ("<script>var a</script><p>oi</p>", "<script>var a</script><title>Loja &amp; Cia</title><title>outro</title>", "<textarea>x</textarea>")], ["", "Loja & Cia", ""])

    def test_what_is_the_core(self):
        """O cabeçalho da página é volta; o de dentro do artigo, não. O resto fora do miolo também se lê, e o <h1> vale em qualquer lugar."""
        html = f"<header>Entrar <h1>Ração <b>do</b> Rex</h1><p>Sair</p></header><main><header>Novidade</header><p>{LONG}</p></main><div>Loja de Ana</div><nav>Menu</nav>"
        self.assertEqual(lines(html), [("Entrar", True), ("Ração do Rex", False), ("Sair", True), ("Novidade", False), (LONG, False), ("Loja de Ana", False), ("Menu", True)])

    def test_a_mark_without_an_end(self):
        """A imagem de um anúncio e uma quebra escondida não levam junto o que vem depois delas."""
        self.assertEqual(lines(f'<p>{LONG}</p><img class="publicidade">Depois da imagem<br hidden>Depois da quebra'), [(LONG, False), ("Depois da imagem", False), ("Depois da quebra", False)])

    def test_an_end_too_many(self):
        """O </p> a mais não fecha a caixa escondida em volta dele."""
        self.assertEqual(lines(f'<p>{LONG}</p><div style="display:none"><p>a</p></p>segredo</div><p>fim</p>'), [(LONG, False), ("fim", False)])

    def test_how_much_is_a_core(self):
        """Com 20 letras de miolo, o menu continua menu; com menos, a página não separa e vale tudo."""
        for n, side in ((20, True), (19, False)):
            self.assertEqual(lines(f"<p>{'a' * n}</p><nav>Menu</nav>"), [("a" * n, False), ("Menu", side)])

    def test_the_letters(self):
        """Uns poucos pedaços estragados não trocam a letra da página inteira; a toda em Latin-1 troca."""
        self.assertEqual(T.decode("ação é ã".encode() + b" \xff \xff"), "ação é ã \ufffd \ufffd")
        self.assertEqual([T.decode("Prefeitura: sessão às 10h".encode(c)) for c in ("latin-1", "utf-8")], ["Prefeitura: sessão às 10h"] * 2)


class TheEmail(unittest.TestCase):
    def test_the_year_that_is_written(self):
        """O ano escrito vale, com quatro ou dois algarismos; sem ele, o dia mais perto."""
        for text, day in (("12 jan 2029", date(2029, 1, 12)), ("12/jan/29", date(2029, 1, 12)), ("12 jan", date(2027, 1, 12)), ("Jan 12, 2029", date(2029, 1, 12))):
            self.assertEqual(M.dates(text, date(2026, 12, 25)), {day}, text)

    def test_what_goes_to_the_ai(self):
        """O e-mail vazio diz que está vazio, e nunca «None»."""
        self.assertIn("Consulta na terça", M.instructions("Clínica", "Oi", "Consulta na terça", date(2026, 12, 25)))
        for empty in ("", None):
            asked = M.instructions("Clínica", empty, empty, date(2026, 12, 25))
            self.assertIn("(sem texto)", asked)
            self.assertNotIn("None", asked)


if __name__ == "__main__":
    unittest.main()
