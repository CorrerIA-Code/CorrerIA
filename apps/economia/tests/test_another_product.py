"""O produto com as palavras do item que é outra coisa, e o mesmo produto com outro nome na loja. Marcas inventadas; os 5 mil cenários estão em tests/simulation."""
import unittest

from support import OneServer


class AnotherProduct(OneServer):
    def setUp(self):
        import importlib
        self.A = importlib.import_module("matching.another_product")

    def test_another_kind(self):
        for item, product in (("Batata", "Batata palha Corvelo 120 g"), ("Tomate", "Tomate seco Corvelo 200 g"), ("Álcool 70", "Álcool 46 INPM Corvelo 1 L"), ("Água com gás", "Água mineral sem gás Corvelo 500 ml"),
                              ("Leite sem lactose", "Leite integral Corvelo 1 L"), ("Vassoura", "Vassoura sanitária Corvelo"), ("Ovos", "Ovos de codorna Corvelo 30 un"), ("Lixa de unha", "Lixa d'água Corvelo 220"),
                              ("Aveia", "Barra de aveia Corvelo 25 g"), ("Creme de leite", "Creme corporal de leite de cabra Corvelo 200 g")):
            self.assertTrue(self.A.is_another(item, product), (item, product))

    def test_the_item_itself(self):
        for item, product in (("Batata", "Batata inglesa Corvelo 1 kg"), ("Tomate seco", "Tomate seco Corvelo 200 g"), ("Leite sem lactose", "Leite integral 0% lactose Corvelo 1 L"), ("Água com gás", "Água mineral com gás Corvelo"),
                              ("Tábua de carne", "Tábua de madeira Corvelo"), ("Sabonete íntimo", "Sabonete líquido íntimo Corvelo"), ("Café", "Café em pó Corvelo 500 g"), ("Álcool", "Álcool líquido 46 INPM Corvelo 1 L")):
            self.assertFalse(self.A.is_another(item, product), (item, product))

    def test_the_name_the_store_uses(self):
        for item, product, said in (("Creme dental", "Pasta de Dente Menta Corvelo 90 g", "creme dental menta corvelo 90 g"), ("Biscoito maisena", "Bolacha Maisena Corvelo", "biscoito maisena corvelo"),
                                    ("Leite", "Lte UHT Corvelo 1 L", "leite UHT Corvelo 1 L"), ("Hidratante corporal", "Loção Hidratante Corporal Corvelo", "hidratante corporal corvelo"), ("Arroz", "Arroz Corvelo 5 kg", "Arroz Corvelo 5 kg")):
            self.assertEqual(self.A.as_item(item, product), said)
        self.assertEqual(self.A.as_items("Biscoito maisena", ["Bolacha Maisena Corvelo Biscoitos"], ["Bolacha Maisena"]), (["biscoito maisena Corvelo Biscoitos"], ["biscoito maisena"]), "a seção da loja não conta")
        self.assertEqual(self.A.other_terms("Biscoito maisena"), ["bolacha maisena"])
        self.assertEqual(self.A.other_terms("Arroz"), [])

    def test_with_a_brand_or_in_bulk(self):
        import importlib
        generic = importlib.import_module("search.brands").generic_item
        self.assertEqual([generic(n) for n in ("Ovos", "Camarão", "Ração para gatos", "Coxa e sobrecoxa", "Tomate")], [True, True, True, False, False])


if __name__ == "__main__":
    unittest.main()
