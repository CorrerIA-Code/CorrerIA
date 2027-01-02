"""A nota fiscal guardada e o gasto dela no limite: a leitura mais completa, as já lançadas, os nomes que a pessoa conferiu, o valor e a foto do
produto. Nota, loja e chave inventadas."""
import unittest
from unittest import mock

from _boot import UnitBase

from integrations import receipt_mail
from services import receipts
import settings
from shared import safe_files

KEY, OTHER = "42261212345678000190650020000123451000123456", "42261212345678000190650020000123461000123467"
EAN = "7891000100103"


class Base(UnitBase):
    def write(self, key=KEY, when=1000, **note):
        with mock.patch.object(receipts.time, "time", lambda: when):
            return receipts._nfce_cache_write({"chave": key, "emitente": "Loja Lua", "itens": [{"nome": "Café"}], **note})

    def saved(self, key=KEY):
        return safe_files.read_dict(settings.NFCE_CACHE_FILE).get(key) or {}

    def items(self, key=KEY):
        return [i.get("nome") for i in (self.saved(key).get("nota") or {}).get("itens", ["(sem)"]) if isinstance(i, dict)]


class Kept(Base):
    def test_what_is_a_note(self):
        """Sem a chave ou sem os itens, não é uma nota para guardar; a de antes continua."""
        self.write()
        for note in ({"key": ""}, {"key": "123"}, {"itens": []}, {"itens": None}):
            self.write(**note)
        self.assertEqual((list(safe_files.read_dict(settings.NFCE_CACHE_FILE)), self.items()), ([KEY], ["Café"]))

    def test_the_fullest_reading_stays(self):
        """Lida de novo com menos códigos de barras, fica a leitura de antes; com os mesmos ou mais, a nova."""
        two = lambda a, b, name: [{"nome": name, "ean": a}, {"nome": "Sabão", "ean": b}, "torto"]  # noqa: E731
        self.write(itens=two(EAN, "", "Um código"))
        for codes, name, stays in ((("", ""), "Nenhum", "Um código"), ((EAN, ""), "Um de novo", "Um de novo"), ((EAN, EAN), "Dois", "Dois"), ((EAN, ""), "Um outra vez", "Dois")):
            self.write(itens=two(*codes, name))
            self.assertEqual(self.items()[0], stays)

    def test_the_settled_ones(self):
        """Das já lançadas, as mais novas guardam os itens; das mais velhas fica o resto: a loja e o que já entrou."""
        with mock.patch.object(receipts, "SETTLED_KEPT", 1):
            for key, when in ((KEY, 1000), (OTHER, 2000)):
                self.write(key, when)
                receipts._nfce_cache_refresh(key, {"lancado_inventario": {"linhas": ["Café"]}, "em": when})
            self.write("42261212345678000190650020000123471000123478", 3000)
        self.assertEqual((self.items(), self.items(OTHER)), ([], ["Café"]))
        self.assertEqual((self.saved()["nota"]["emitente"], self.saved()["lancado_inventario"]), ("Loja Lua", {"linhas": ["Café"]}))

    def test_what_the_person_checked(self):
        """Cada nome conferido volta para a linha dele: pelo número dela ou, sem ele, pela ordem."""
        names = ["Café", "Sabão", "Vela"]
        for indices, want in ((None, ["A", "B", "Vela"]), ([2, 0], ["B", "Sabão", "A"]), ([1], ["Café", "B", "Vela"]), ([5, -1], names), (["x", 2], ["A", "Sabão", "B"])):
            safe_files.delete(settings.NFCE_CACHE_FILE)
            self.write(itens=[{"nome": n} for n in names])
            receipts._nfce_cache_blend_items(KEY, indices, [{"nome": "A"}, {"nome": "B"}])
            self.assertEqual(self.items(), want, indices)

    def test_a_torn_note(self):
        """Uma nota guardada torta, ou uma linha torta, não derruba o Adicionar."""
        for note in ("torto", {"itens": "torto"}, {"itens": ["torto"]}, None):
            receipts._nfce_cache_refresh(KEY, {"nota": note})
            receipts._nfce_cache_blend_items(KEY, None, [{"nome": "A"}])
            self.assertEqual(self.saved()["nota"], note)
        receipts._nfce_cache_blend_items(KEY, None, None)

    def test_the_waiting_ones(self):
        """A lista das pendentes diz o modelo da nota (65: cupom; 55: nota)."""
        self.write(modelo="65")
        self.write(OTHER, 2000)
        self.assertEqual([(x["chave"], x["modelo"]) for x in receipts._nfce_pending()], [(OTHER, ""), (KEY, "65")])

    def test_the_photo_of_the_product(self):
        """A foto só entra se existe aqui."""
        name = "sala-1.jpg"
        self.assertEqual([receipts._nfce_item_photo({"foto": f}) for f in (name, "nao-existe.jpg", 5, None)], [{"photos": [name]}, {}, {}, {}])


class Expense(Base):
    def post(self, answer, **ger):
        with mock.patch.object(receipts.correria_browser, "correria_chrome_call", lambda *a, **k: answer):
            return receipts._nfce_post_expense({"valor": 10, **ger}, "Loja Lua", "01/11/2026", "65", KEY)

    def test_from_one_real(self):
        """R$ 1 e R$ 0,01 entram; zero, não. A nota guarda o resumo do gasto."""
        self.write()
        for value, text in ((1, "R$ 1,00 · À vista"), (0.01, "R$ 0,01 · À vista")):
            self.assertEqual(self.post({}, valor=value)["gerencia_resumo"], text)
            self.assertEqual(self.saved()["lancado_gerencia"]["resumo"], text)
        self.assertIn("maior que zero", self.post({}, valor=0)["gerencia_erro"])

    def test_what_the_gerencia_said(self):
        """A frase do GerencIA chega à tela; sem frase, nada no lugar."""
        self.assertEqual([self.post(a)["gerencia_texto"] for a in ({"texto": "Lançado em Mercado."}, {}, None)], ["Lançado em Mercado.", "", ""])


class Xml(unittest.TestCase):
    """O que a nota em XML do e-mail diz do item."""

    def read(self, rows, it, units=1, store="Loja Lua"):
        with mock.patch.object(receipt_mail.nfce, "parse_xml", lambda t: {"data": "01/11/2026", "emitente": store, "itens": rows}):
            return receipt_mail.do_xml(b"<x/>", it, units)

    def test_the_store(self):
        """O nome da loja, menos quando a nota não diz qual é."""
        self.assertEqual([self.read([{}], {}, store=s).get("loja") for s in ("Loja Lua", "Estabelecimento", "", None)], ["Loja Lua", None, None, None])

    def test_the_row_of_the_item(self):
        """A linha que tem mais palavras do item, no nome, na marca ou no modelo; palavras de até duas letras não contam."""
        rows = [{"nome": "TV Sol", "preco_unit": 10}, {"nome": "Cabo Lua", "preco_unit": 20}, {"nome": "x", "nome_original": "RACK ZX100", "preco_unit": 30}]
        value = lambda **it: self.read(rows, it).get("valor")  # noqa: E731
        self.assertEqual([value(name="TV Lua"), value(name="Cabo"), value(name="TV", brand="Lua"), value(name="Móvel", model="ZX100"), value(name="Rack"), value(name="Mesa")], [20, 20, 20, 30, 30, None])

    def test_the_value_of_one_and_of_many(self):
        """O preço de uma unidade, ou o total dividido pelas unidades; vezes quantas o item tem, até as que a nota traz."""
        value = lambda units=1, **row: self.read([row], {"name": "TV"}, units).get("valor")  # noqa: E731
        self.assertEqual([value(preco_unit=50, preco_total=300, qtd=3), value(preco_total=300, qtd=3), value(preco_total=300), value(preco_total=300, qtd=3, units=2), value(preco_total=300, qtd=3, units=5)],
                         [50, 100, 300, 200, 300])
        self.assertEqual([value(preco_unit=0), value(), value(preco_unit=1), value(preco_unit=0.5)], [None, None, 1, 0.5])


if __name__ == "__main__":
    unittest.main()
