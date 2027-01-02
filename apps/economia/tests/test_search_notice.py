"""O aviso da busca diz quem não respondeu e o que continua valendo, com um botão que busca só essas e o X (As outras telas 26). Casa inventada."""
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario, category


class OnlyTheSilent(Scenario):
    def house(self):
        self.config(categorias=["mercados", "farmacias"], lista=[{"produto": "Café"}], cep="01001-000")
        self.S.write_json(self.S.OFFERS, {"versao": 2, "gerado_em": self.S.now(), "lista": [], "categorias": [
            category("mercados", [("sol", "Mercado Sol", 1)], offers=[{"id": "o1", "rede": "sol", "produto": "Café", "preco_oferta": 10}]), category("farmacias", [("azul", "Farmácia Azul", 1)])]})

    def test_so_as_que_faltaram_sao_perguntadas_e_as_outras_ficam(self):
        self.house()
        R, asked = self.S.FullSearch, []
        old = R.asks_waiting

        def answers(search, cat, _):
            asked.append(cat)
            return category(cat, [("azul", "Farmácia Azul", 1)], offers=[{"id": "o2", "rede": "azul", "produto": "Dipirona", "preco_oferta": 5}]), {}
        R.asks_waiting = answers
        try:
            self.S.fetch(only=["farmacias"])
        finally:
            R.asks_waiting = old
        self.assertEqual(asked, ["farmacias"])
        self.assertEqual((self.S.SEARCH["erro"], self.S.SEARCH["falhou"]), (None, []))
        kept = {c["id"]: [o["produto"] for o in c["ofertas"]] for c in self.S.read_json(self.S.OFFERS)["categorias"]}
        self.assertEqual(kept, {"mercados": ["Café"], "farmacias": ["Dipirona"]})

    def test_o_pedido_so_aceita_tipos_que_existem(self):
        seen = []
        queue = self.S.queue
        old, queue.request_search = queue.request_search, lambda kind, arg=None: seen.append((kind, arg)) or "agora"
        try:
            for kinds in (["petshops", "lua"], [], None, "online", ["lua"]):
                queue.request_all(kinds)
        finally:
            queue.request_search = old
        self.assertEqual(seen, [("so", ["petshops"]), ("tudo", None), ("tudo", None), ("tudo", None), ("tudo", None)])


@unittest.skipUnless(HAS_NODE, "sem o Node")
class Notice(unittest.TestCase):
    def said(self, failed, fine=()):
        st = {"falhou": [{"id": n.lower(), "nome": n, "motivo": m} for n, m in failed], "em_dia": [{"nome": n} for n in fine]}
        return on_screen({"cfg": {"lista": []}, "run": f"whoFailedTxt({__import__('json').dumps(st)})"})[0]

    def test_quem_nao_respondeu_e_o_que_continua(self):
        two = self.said([("Pet shops", "A IA recusou o pedido."), ("Online", "A IA recusou o pedido.")], ["Farmácias", "Mercados"])
        self.assertEqual(two, {"title": "Pet shops e Online não responderam", "text": "Os preços de antes continuam. Farmácias e Mercados estão em dia.", "button": "Buscar só essas duas"})
        one = self.said([("Online", "A IA chegou ao limite de uso por agora. Tente de novo mais tarde.")])
        self.assertEqual((one["title"], one["button"]), ("Online não respondeu", "Buscar só essa"))
        self.assertTrue(one["text"].startswith("A IA chegou ao limite de uso por agora."))


if __name__ == "__main__":
    unittest.main()
