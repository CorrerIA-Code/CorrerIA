"""O Preciso hoje: a loja mais perto que tem, com as fechadas no fim, igual no servidor, na tela e na IA."""
import unittest
from datetime import datetime

from page_functions import on_screen
from support import Scenario, category

ALL = ("dom", "seg", "ter", "qua", "qui", "sex", "sab")
NIGHT = "2026-10-28 21:00"  # uma quarta
LATE, EARLY = dict.fromkeys(ALL, "00:00-24:00"), dict.fromkeys(ALL, "08:00-20:00")


class NeedToday(Scenario):
    def setUp(self):
        super().setUp()
        self.cfg = self.config(lista=[{"produto": "Dipirona 1 g", "qtd": 2}, {"produto": "Carne moída"}, {"produto": "Coisa qualquer"}], categorias=["farmacias", "mercados", "online"], correria=True, lojas={"nao_compro": {"merc-sol": ["carne"]}})
        self.of = {"versao": 2, "categorias": [
            category("farmacias", [("farm-sol", "Farmácia Sol", 0.4, {"horas": EARLY, "fone": "(11) 5555-0101", "endereco": "Rua das Flores, 10"}), ("farm-lua", "Farmácia Lua", 1.9, {"horas": LATE}), ("farm-mar", "Farmácia Mar", 0.9)]),
            category("mercados", [("merc-sol", "Mercado Sol", 0.2), ("merc-lua", "Mercado Lua", 0.8)]),
            category("online", [("onli-aurora", "Aurora", None)])],
            "lista": [{"produto": "Dipirona 1 g", "precos": {"farm-lua": 9, "onli-aurora": 5}}, {"produto": "Carne moída", "precos": {"merc-lua": 35}}]}
        self.offers(self.of)

    def here(self, product):
        return [{k: v for k, v in s.items() if k != "tipo"} for s in self.S.need_today.stores(self.S.load_config(), self.of, product, moment=datetime.fromisoformat(NIGHT))]

    def test_a_mais_perto_primeiro_e_as_fechadas_no_fim(self):
        rows = self.here("Dipirona 1 g")
        self.assertEqual([(s["nome"], s["preco"], s["horario"]) for s in rows], [("Farmácia Mar", None, ""), ("Farmácia Lua", 18, "Aberta 24 horas (confira)"), ("Farmácia Sol", None, "Fechada, abre amanhã às 8h (confira)")])
        self.assertEqual([s["nome"] for s in self.here("Carne moída")], ["Mercado Lua"], "onde a casa não compra carne, não vale")
        self.assertEqual(len(self.here("Coisa qualquer")), 5, "sem saber o tipo, todas as da rua")
        self.assertEqual([s["nome"] for s in self.here("Losartana 50 mg")][0], "Farmácia Mar", "um remédio fora da lista vai à farmácia")

    def test_a_tela_responde_igual(self):
        for product in ("Dipirona 1 g", "Carne moída", "Coisa qualquer", "Losartana 50 mg"):
            page = on_screen({"cfg": self.S.load_config(), "of": self.of, "run": f"storesToday('{product}', new Date('{NIGHT.replace(' ', 'T')}'))"})[0]
            self.assertEqual(page, self.here(product), product)

    def test_a_ferramenta(self):
        said = self.S.use_tool("preciso_hoje", {"produto": "dipirona"}, "Conversa")
        self.assertIn("Dipirona 1 g, para hoje", said)
        self.assertIn("Farmácia Sol (Farmácia, 0,4 km): vende esse tipo de coisa, sem preço guardado", said)
        self.assertIn("telefone (11) 5555-0101; Rua das Flores, 10.", said)
        self.assertIn("Mercado Sol", self.S.use_tool("preciso_hoje", {"produto": "Coisa qualquer", "categoria": "mercados"}, "Claude"))
        self.assertIn("Nenhuma loja da rua", self.S.use_tool("preciso_hoje", {"produto": "Ração", "categoria": "petshops"}, "Claude"))


if __name__ == "__main__":
    unittest.main()
