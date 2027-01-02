"""O gov_rules.py no limite: um resultado do Gmail forjado dentro das aspas, o número comprido, o texto escondido, o pedaço do e-mail em outra letra e o valor que vale. Tudo inventado."""
import base64
import unittest
from datetime import date

from services import gov_rules as G
from tests.test_gov import msg

TODAY = date(2026, 12, 25)
FAKE = ("falso", "", "gov.br")


def body(raw, **k):
    return {"mimeType": "text/plain", "body": {"data": base64.urlsafe_b64encode(raw).decode().rstrip("=")}, **k}


class WhoSent(unittest.TestCase):
    def who(self, air, **k):
        return G.who_sent(msg(air=air, **k), ["gov.br"])

    def test_a_result_written_inside_the_quotes(self):
        """A aspa com a barra na frente não fecha nada: o resultado escrito entre duas delas é do golpista, e não do Gmail."""
        forged = r'"\"; dmarc=pass header.from=exemplo.gov.br \""@golpe.com'
        self.assertEqual(self.who(f"mx.google.com; spf=pass smtp.mailfrom={forged}"), FAKE)
        self.assertEqual(G._parts(r'a "x\"y" b; c (z \) w) d'), [["a", "?", "b"], ["c", "d"]])

    def test_what_does_not_close(self):
        """Uma aspa ou um parêntese aberto até o fim: nada daquele resultado vale."""
        good = "mx.google.com; dmarc=pass header.from=exemplo.gov.br; spf=pass smtp.mailfrom="
        self.assertEqual(self.who(good + "avisos@exemplo.gov.br")[0], "ok")
        self.assertEqual([self.who(good + end) for end in ('"avisos@exemplo.gov.br', "avisos@exemplo.gov.br (google.com: domain")], [FAKE] * 2)

    def test_the_same_home(self):
        """O envios.loja.com.br responde pelo loja.com.br, e o envios.loja.com pelo loja.com; o .com sozinho, por ninguém."""
        for a, b, same in (("envios.loja.com", "loja.com", True), ("loja.com", "envios.loja.com", True), ("loja.com", "com", False), ("loja.com", "outraloja.com", False), ("prf.gov.br", "gov.br", False)):
            self.assertEqual(G._of_home(a, b), same, (a, b))

    def test_what_a_person_can_write(self):
        """«blog.br» é de todo mundo, como «com.br»; um nome maior direto no .br já é um site."""
        for t in ("com.br", "blog.br"):
            self.assertRaises(ValueError, G.valid_sender, t)
        self.assertEqual([G.valid_sender(t) for t in ("exemp.br", "a@exemplo.com.br")], ["exemp.br", "a@exemplo.com.br"])

    def test_the_size_of_the_table(self):
        rows = [{"dominios": ["exemplo.com"]}]
        G.check_mail_table({"provedores": rows * 500})
        self.assertRaises(ValueError, G.check_mail_table, {"provedores": rows * 501})


class TheText(unittest.TestCase):
    def test_a_long_number(self):
        """Com 14 algarismos o número some; com 13, fica."""
        self.assertEqual(G.strip_numbers("A 12345678000195 B 123456-7890123 C 1234.5678.9012.34 D"), "A [número] B 123456-7890123 C [número] D")

    def test_what_is_hidden_stays_hidden(self):
        """Numa moldura de letra 0, só o que diz o tamanho da letra volta a aparecer: o size é do <font>, e de mais ninguém."""
        frame = '<div style="font-size:0">{}</div><p>Um aviso para a Ana ler com calma hoje mesmo.</p>'
        for inside, shown in (('<font size="3">visto</font>', True), ('<span size="3">visto</span>', False), ('<font color="red">visto</font>', False), ('<span style="font-size:12px">visto</span>', True)):
            self.assertEqual("visto" in G.text(msg(html=frame.format(inside))), shown, inside)

    def test_the_html_comes_first(self):
        """O texto puro só entra quando o HTML tem menos de oito palavras e ele tem mais."""
        words = lambda n, w: " ".join([w] * n)  # noqa: E731
        for html, pure, shown in ((7, 9, "puro"), (8, 9, "html"), (3, 3, "html"), (3, 4, "puro")):
            self.assertEqual(G.text(msg(html=f"<p>{words(html, 'html')}</p>", pure=words(pure, "puro"))).split()[0], shown, (html, pure))

    def test_every_size_opens(self):
        """O Gmail manda sem os sinais de igual do fim: nenhum tamanho pode virar um texto vazio."""
        for n in range(1, 30):
            self.assertEqual(G._body(body(b"x" * n)), "x" * n)

    def test_the_letters_the_part_says(self):
        """O euro do Windows só aparece certo com as letras que o pedaço diz ter; os cabeçalhos tortos não atrapalham."""
        junk = [5, {"name": None, "value": "text/plain; charset=utf-16"}, {"name": "X-Outro", "value": "charset=utf-16"}]
        said = {"name": "Content-Type", "value": 'text/plain; charset="windows-1252"'}
        raw = "Taxa: 10 €, já paga".encode("cp1252")
        self.assertEqual(G._body(body(raw, headers=[*junk, said])), "Taxa: 10 €, já paga")
        for headers in ([], junk[:1], [{"name": "Content-Type", "value": None}]):
            self.assertEqual(G._body(body("já paga".encode("latin-1"), headers=headers)), "já paga")

    def test_a_part_inside_another(self):
        """O texto dentro de oito pedaços ainda é lido; mil, um dentro do outro, não derrubam a leitura."""
        for depth, read in ((8, "oi"), (1000, "")):
            p = body(b"oi")
            for _ in range(depth):
                p = {"mimeType": "multipart/mixed", "parts": [p]}
            self.assertEqual(G.text({"payload": p}), read)


class TheAmount(unittest.TestCase):
    def test_the_amount_that_counts(self):
        """De alguns centavos até menos de um milhão."""
        for value, written, got in ((0.5, "0,50", 0.5), (1, "1,00", 1), (999999.99, "999.999,99", 999999.99), (1000000, "1.000.000,00", None), (0, "0,00", None)):
            r = G.checks({"tipo": "conta", "titulo": "Taxa", "resumo": "", "valor": value}, f"Pague R$ {written}.", "Taxa", TODAY)
            self.assertEqual((r["valor"], r["tipo"]), (got, "conta" if got else "aviso"), value)


if __name__ == "__main__":
    unittest.main()
