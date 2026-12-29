"""As listas do «É golpe?» vêm da tabela scam-signs: a errada não entra, e a nova vale sem versão nova."""
import copy
import unittest
from datetime import date

from tests import test_scam as TS
from data import tables
from services import scam_lists, scam_signs as G

TODAY = date(2026, 12, 29)


class TestScamLists(unittest.TestCase):
    def setUp(self):
        self.data = copy.deepcopy(tables.OTHERS.data(tables.SCAM))
        self.addCleanup(lambda: G.use_table(tables.OTHERS.data(tables.SCAM)))

    def test_the_table_of_today(self):
        scam_lists.check_table(self.data)
        self.assertEqual((G.MARCAS[0][:2], G.MARCAS[-1][1]), (("do Nubank", "nubank.com.br"), "gov.br"))
        for host in ("banco.bradesco", "www.itau-unibanco.com.br", "app.bancointer.com.br"):
            with self.subTest(host):
                self.assertTrue(G.marca_do_endereco(G.enderecos("https://" + host)[0])[1])
        self.assertFalse(G.ENCURTADORES & {site for brand in G.MARCAS for site in (brand[1], *brand[2])})

    def test_a_wrong_table_does_not_enter(self):
        first = lambda **k: lambda d: d["marcas"][0].update(k)  # noqa: E731
        for name, spoil in (("um final não é de ninguém", first(outros=["com.br"])), ("de outro país", first(outros=["co.uk"])), ("um serviço aberto", first(outros=["github.io"])),
                            ("um encurtador", first(outros=["bit.ly"])), ("o de outra marca", first(outros=["itau.com.br"])), ("um endereço inteiro", first(site="https://nubank.com.br")), ("sem o site", first(site="")),
                            ("o nome", first(nome="<b>Nubank</b>")), ("sem palavra", first(no_endereco=[])), ("palavra com acento", first(no_endereco=["itaú"])), ("repetido", first(outros=["nubank.com.br"])),
                            ("sem marcas", lambda d: d.update(marcas=[])), ("marca que não é uma", lambda d: d["marcas"].append("x")), ("sem encurtadores", lambda d: d.pop("encurtadores")),
                            ("encurtador", lambda d: d["encurtadores"].append("bit")), ("isca", lambda d: d["iscas"].append("a b")), ("final", lambda d: d["finais"].append(".com")),
                            ("final com barra", lambda d: d.update(finais_com_barra="me")), ("serviço", lambda d: d["servicos"].update({"x.test": "<i>"})), ("conversa", lambda d: d.update(conversas=[])),
                            ("o que abre", lambda d: d["abre"].update({"semponto": "um mapa"}))):
            data = copy.deepcopy(self.data)
            spoil(data)
            with self.subTest(name), self.assertRaises(ValueError):
                scam_lists.check_table(data)
        for data in (None, [], {}):
            with self.assertRaises(ValueError):
                scam_lists.check_table(data)

    def test_a_new_site_and_a_new_shortener(self):
        says = lambda link: G.conferir(f"Veja {link}", TS.criado, TODAY)["texto"]  # noqa: E731
        self.assertIn("imita o nome do Nubank", says("https://nubank-novo.com"))
        self.assertNotIn("encurtado", says("https://curtinho.ly/x"))
        self.data["marcas"][0]["outros"].append("nubank-novo.com")
        self.data["encurtadores"].append("curtinho.ly")
        scam_lists.check_table(self.data)
        G.use_table(self.data)
        self.assertIn("é o oficial do Nubank", says("https://nubank-novo.com"))
        self.assertIn("O link é encurtado", says("https://curtinho.ly/x"))


if __name__ == "__main__":
    unittest.main()
