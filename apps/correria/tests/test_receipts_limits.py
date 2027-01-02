"""A nota do cupom que vai ao InventarIA (integrations/receipts.py), as encomendas guardadas lá (services/parcels.py) e as frases da tabela (services/parcel_phrases.py). Módulos de mentira."""
import json
import unittest
import unittest.mock as mock

from tests.base import import_server

import_server()
from data import tables  # noqa: E402
from integrations import receipts as R  # noqa: E402
from services import parcel_phrases as F  # noqa: E402
from services import parcels as P  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.sent, self.answer = [], ("entrou", False)
        self.context = mock.Mock()
        self.context.TOOL_DEF.find.return_value = {"id": "x", "app": {"app": "inventario"}}
        self.context.TOOL_DEF.use.side_effect = lambda f, args, person, client, **k: self.sent.append((args, person)) or self.answer
        self.swap(R, "context", self.context)
        self.swap(P, "context", self.context)

    def swap(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)

    def refused(self, f, *a):
        with self.assertRaises(ValueError) as e:
            f(*a)
        return str(e.exception)


class TheReceipt(Base):
    def send(self, *items, **k):
        self.sent.clear()
        R.nfce_send({"itens": list(items), "comodo": "Cozinha", "emitente": "Mercado Exemplo", "data": "25/12/2026", **k}, {"id": "person.ana"})
        return [x for args, _ in self.sent for x in args["itens"]]

    def test_a_consumable(self):
        """A quantidade, o preço e de onde veio; «1 UN» não se escreve, e o preço zero também não."""
        origin = "Mercado Exemplo · 25/12/2026"
        for k, details in (({}, origin), ({"qtd": 2}, "2 UN · " + origin), ({"qtd": 1, "un": "kg"}, "1 KG · " + origin), ({"qtd": 0.5, "un": "kg", "valor": 0.5}, "0,5 KG · R$ 0,50 · " + origin), ({"qtd": 1.255, "un": "KG", "valor": 1}, "1,255 KG · R$ 1,00 · " + origin),
                           ({"qtd": 0, "valor": 0}, origin), ({"qtd": "x", "valor": 1234.5}, "R$ 1.234,50 · " + origin), ({"qtd": 2, "un": " "}, "2 UN · " + origin)):
            self.assertEqual(self.send({"nome": "Café", **k}), [{"nome": "Café", "detalhes": details}], k)
        self.assertEqual(self.send({"nome": "Café"}, emitente=None, data=None), [{"nome": "Café"}])

    def test_an_item_of_the_house(self):
        for k, entry in (({"valor": 0.5}, {"quantidade": "1", "valor": 0.5}), ({"qtd": 2, "un": "PC", "valor": 1}, {"quantidade": "2 PC", "valor": 1}), ({"valor": 0}, {"quantidade": "1"})):
            self.assertEqual(self.send({"nome": "Panela", "destino": "item", **k}), [{"nome": "Panela", **entry, "detalhes": "Cupom fiscal · Mercado Exemplo · 25/12/2026"}])
        self.assertEqual(self.sent[0][0]["comodo"], "Cozinha")

    def test_who_asked_and_what_came_back(self):
        """Quem mandou vai junto; a recusa do InventarIA chega com a frase dele, ou com a de sempre."""
        self.send({"nome": "Café"})
        self.assertEqual(self.sent[0][1], {"id": "person.ana"})
        R.nfce_send({"itens": [{"nome": "Café"}]})
        self.assertEqual(self.sent[-1][1], {})
        self.swap(R.answer, "error_for_humans", lambda text: text)
        for text, says in (("O cômodo não existe.", "O cômodo não existe."), ("", "O InventarIA não aceitou os itens.")):
            self.answer = (text, True)
            self.assertEqual(self.refused(R.nfce_send, {"itens": [{"nome": "Café"}]}), says)

    def test_nothing_to_send(self):
        for items in (None, [], "Café", 5):
            self.assertIn("pelo menos um item", self.refused(R.nfce_send, {"itens": items}))
        self.assertIn("Nenhum item válido", self.refused(R.nfce_send, {"itens": [5, {"nome": " "}]}))
        self.assertIn("Escolha o cômodo", self.refused(R.nfce_send, {"itens": [{"nome": "Panela", "destino": "item"}]}))

    def test_what_it_read(self):
        """O endereço é o da aba aberta; sem ele, o que a pessoa mandou. O nome da loja e o da aba aparecem."""
        self.swap(R.nfce, "parse_content", lambda text, url: {"emitente": "Mercado", "url": url} if text != "vazio" else {"url": url})
        self.assertEqual(R.nfce_read({"conteudo": "<nota>", "url": "https://a.exemplo"}), {"nota": {"emitente": "Mercado", "url": "https://a.exemplo"}, "url": "https://a.exemplo", "titulo": "Mercado"})
        self.assertEqual(R.nfce_read({"conteudo": "vazio"}), {"nota": {"url": ""}, "url": "", "titulo": ""})
        for tab, url, title in (({"html": "x", "url": "https://b.exemplo", "titulo": "Nota"}, "https://b.exemplo", "Nota"), ({"html": "x"}, "https://a.exemplo", "")):
            self.context.CHROME.read_html.return_value = tab
            r = R.nfce_read({"url": "https://a.exemplo"})
            self.assertEqual((r["url"], r["nota"]["url"], r["titulo"]), (url, url, title))

    def test_where_it_can_go(self):
        """Os cômodos com nome; os consumíveis, como a opção do InventarIA diz."""
        for inv, rooms, cons in (({"comodos": [5, {"nome": "Cozinha"}, {"id": "x"}], "opcoes": {"consumiveis": False}}, ["Cozinha"], False), ({}, [], True), ({"opcoes": {"consumiveis": True}}, [], True)):
            self.swap(R.rounds, "_resumo_inventaria", lambda *a, i=inv: i)
            d = R.nfce_destinations()["inventario"]
            self.assertEqual((d["comodos"], d["consumiveis"]), (rooms, cons))

    def test_the_tab_it_opened(self):
        self.swap(R.nfce, "normalize_destination", lambda v: {"url": f"https://nota.exemplo/{v}", "chave": v})
        self.context.CHROME.state.return_value = {"disponivel": True, "ligado": True, "pronto": True}
        for body, tab, name in (({"url": "a"}, {"aba": "t1"}, "t1"), ({"chave": "b"}, {}, "")):
            self.context.CHROME.open_url.return_value = tab
            r = R.nfce_open(body)
            self.assertEqual((r["aba"], r["chave"]), (name, "".join(body.values())))


class TheParcel(Base):
    def test_the_rooms(self):
        self.context.APPS.use.return_value = json.dumps({"comodos": [5, {"id": 1, "nome": "Sala"}, {"id": 2}, {"nome": "Sem id"}], "opcoes": {"consumiveis": True}})
        self.assertEqual(P.comodos_do_inventaria(), [{"id": "1", "nome": "Sala"}, {"id": "Consumíveis", "nome": "Consumíveis"}])

    def test_why_it_is_out(self):
        """Desligado é uma coisa; ligado e sem responder, outra."""
        self.context.TOOL_DEF.find.return_value = None
        for apps, silent in ((["inventario"], True), (["gerencia"], False), ([], False)):
            self.context.APPS.item_list.return_value = [{"app": a} for a in apps]
            self.assertEqual("não respondeu" in self.refused(P._do_inventaria, "resumo"), silent, apps)

    def test_undo(self):
        """Desfazer apaga lá só o item que se sabe qual é."""
        self.swap(P, "_change", lambda eid, **k: None)
        for kept, erased in (("item-1", 1), ("sim", 0), ("", 0), (None, 0)):
            self.sent.clear()
            self.swap(P, "_parcel", lambda eid, k=kept: {"guardado": k})
            P.tirar_do_inventaria("e1", None)
            self.assertEqual(len(self.sent), erased, kept)


class ThePhrases(unittest.TestCase):
    def good(self, *phrases):
        try:
            F._check(list(phrases), "x")
        except ValueError:
            return False
        return True

    def test_a_phrase(self):
        """O tamanho certo passa: o máximo de letras, o mínimo de letras e o mínimo de uma palavra só; e no máximo um pedaço que varia."""
        least, one = "a" * (F.LEAST_LETTERS - 3) + " bcd", "x" * F.LEAST_IN_ONE_WORD
        self.assertEqual([self.good(p) for p in (least, least.replace("bcd", "bc"), one, one[:-1])], [True, False, True, False])
        long = ("palavra " * 99)[:F.MAX_LETTERS].rstrip().ljust(F.MAX_LETTERS, "z")
        self.assertEqual([len(long), self.good(long), self.good(long + "z")], [F.MAX_LETTERS, True, False])
        self.assertEqual([self.good(f"encomenda {F.NUMBER}"), self.good(f"encomenda {F.GAP} chegou"), self.good(f"encomenda {F.GAP} chegou {F.NUMBER}"), self.good()], [True, True, False, False])

    def table(self, **k):
        return {**tables.OTHERS.data(F.TABLE), **k}

    def test_the_table(self):
        """Uma frase só já é uma lista; nenhuma, não."""
        F.check_table(self.table(chegada=["chega em"], procura=["pedido"]))
        F.check_table(self.table(chegada=["chega em"] * 40, procura=["pedido"] * 20))
        for k in ({"chegada": []}, {"procura": []}, {"chegada": ["chega em"] * 41}, {"procura": ["pedido"] * 21}, {"chegada": "chega em"}):
            self.assertRaises(ValueError, F.check_table, self.table(**k))


if __name__ == "__main__":
    unittest.main()
