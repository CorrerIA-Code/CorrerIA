"""O desconto fixo também na loja que ainda não tem a rede (o marketplace que a busca não trouxe, a loja posta à mão), guardado pelo nome
(`desc_key`) e achado pelo nome quando a loja aparece. Lojas inventadas."""
import unittest

from support import clean, server


class DiscountByName(unittest.TestCase):
    def setUp(self):
        self.S, self.folder, self.log = server()
        self.addCleanup(clean, self.folder)

    def test_pelo_nome_e_pela_rede(self):
        S = self.S
        self.assertEqual(S.desc_key("Mercado Azul Exemplo"), "nome:mercado azul exemplo")
        cfg = {"descontos": {"nome:mercado azul exemplo": {"pct": 5}, "r-verde": {"pct": 3}, "nome:loja ruim": {"pct": 90}}}
        self.assertEqual(S.discount_pct(cfg, "r-azul", "Mercado Azul Exemplo"), 5, "a rede nova acha pelo nome")
        self.assertEqual(S.discount_pct(cfg, "r-azul"), 0, "sem o nome, só a rede")
        self.assertEqual(S.discount_pct(cfg, "r-verde", "Mercado Azul Exemplo"), 3, "o da rede vem primeiro")
        self.assertEqual(S.discount_pct(cfg, "r-x", "Loja Ruim"), 0, "fora de 0,5 a 50, nada")
        self.assertEqual(S.store_value(cfg, "r-azul", 10.0, name="Mercado Azul Exemplo"), 9.5)

    def test_o_desconto_sai_do_produto_e_nao_do_frete(self):
        S = self.S
        cfg = {"descontos": {"r-azul": {"pct": 10}, "r-no-limite": {"pct": 50}, "r-pouco": {"pct": 0.5}, "r-passou": {"pct": 51}}}
        self.assertEqual(S.store_value(cfg, "r-azul", {"preco": 100, "frete": 20}), 110, "10% de 100, e o frete de 20 inteiro")
        self.assertEqual(S.store_value(cfg, "r-azul", {"preco": 100}), 90, "sem dizer o frete, nada a somar")
        self.assertEqual(S.store_value(cfg, "r-azul", {"preco": 100, "clube": 80, "frete": 20}, partner=True), 92, "10% do preço do clube (80) e o frete")
        self.assertEqual([S.store_value(cfg, r, 100) for r in ("r-no-limite", "r-pouco", "r-passou", "r-sem")], [50, 99.5, 100, 100], "de 0,5% a 50%")

    def test_a_ferramenta_com_uma_loja_que_a_busca_nao_trouxe(self):
        S = self.S
        cfg = {"cep": "00000-000", "raio_km": 2, "categorias": ["mercados"], "lista": []}
        text, redoes = S._tool_discount({"loja": "Loja Exemplo Online", "pct": 4, "como": "cashback"}, cfg, {})
        self.assertIn("Desconto fixo de 4% em Loja Exemplo Online (cashback)", text)
        self.assertEqual(cfg["descontos"], {"nome:loja exemplo online": {"pct": 4.0, "como": "cashback"}})
        self.assertIsNotNone(redoes)
        self.assertIn('"loja exemplo online": {"pct": 4.0', S._tool_options({}, cfg, {}), "nas opções, pelo nome")
        text, _ = S._tool_discount({"loja": "Loja Exemplo Online", "tirar": True}, cfg, {})
        self.assertEqual((text, cfg["descontos"]), ("Sem desconto fixo: Loja Exemplo Online.", {}))
        text, redoes = S._tool_discount({"loja": "Loja Exemplo Online", "tirar": True}, cfg, {})
        self.assertEqual((text, redoes), ("Loja Exemplo Online não tinha desconto fixo.", None))
        with self.assertRaises(S.ToolError):
            S._tool_discount({"loja": "!!!", "pct": 4}, cfg, {})


if __name__ == "__main__":
    unittest.main()
