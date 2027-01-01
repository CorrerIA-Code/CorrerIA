"""A loja pelo nome nas ferramentas da IA: um pedaço que serve para mais de uma pergunta qual, e a oferta escondida de outra loja não volta."""
from support import Scenario, category
import test_correria


class StoreByName(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: test_correria.TODAY
        test_correria.Tools.prepares(self)

    def uses(self, _name, **a):
        return self.S.use_tool(_name, a, "Claude")

    def test_a_piece_of_the_name_asks_which_store(self):
        S, which = self.S, "Mais de uma loja com esse nome: .*Mercado Lua, .*Mercado Sol. Pergunte qual é"
        before = S.load_config()["lista"]
        for tool, args in (("escolher_loja", {"produto": "café pilão"}), ("guardar_cupom", {"beneficio": "10% na feira"}), ("clube", {"ligado": True}),
                           ("desconto_loja", {"pct": 5})):
            with self.subTest(tool), self.assertRaisesRegex(S.ToolError, which):
                self.uses(tool, loja="mercado", **args)
        cfg = S.load_config()
        self.assertEqual(cfg["lista"], before, "nada foi escolhido")
        self.assertEqual([k["id"] for k in cfg["cupons_meus"]], ["m1"], "nenhum cupom entrou")
        self.assertFalse(cfg.get("clubes") or cfg.get("descontos"))
        # o pedaço de uma só, e o nome inteiro, seguem valendo
        self.assertIn("Escolhido: Mercado Lua", self.uses("escolher_loja", produto="café pilão", loja="lua"))
        self.assertIn("Cupom guardado: Mercado Sol", self.uses("guardar_cupom", loja="Mercado Sol", beneficio="10% na feira"))

    def test_the_whole_name_wins_over_a_longer_one(self):
        self.offers({"categorias": [category("mercados", [("a", "Sol Nascente", 1.0), ("b", "Sol", 1.5)])], "lista": []})
        self.assertIn("Cupom guardado: Sol, ", self.uses("guardar_cupom", loja="sol", beneficio="5% na feira"))

    def test_showing_again_with_a_store_that_does_not_match(self):
        S = self.S
        cfg = S.load_config()
        cfg["ocultas"] = ["g2", "lua|Café Forte 500 g", "extinta|Café Velho 500 g", "sol-cafe-moido-250-g"]
        S.write_config(cfg)
        with self.assertRaisesRegex(S.ToolError, "Nenhuma oferta escondida com café na loja Amazon. Com esse nome, há escondida em: Mercado Lua, Mercado Sol, extinta"):
            self.uses("esconder_oferta", produto="café", loja="Amazon", mostrar=True)
        self.assertEqual(S.load_config()["ocultas"], cfg["ocultas"], "nada voltou a aparecer")
        self.assertEqual(self.uses("esconder_oferta", produto="café", loja="Mercado Lua", mostrar=True), "Volta a aparecer: café.")
        self.assertEqual(self.uses("esconder_oferta", produto="g2", loja="Mercado Sol", mostrar=True), "Volta a aparecer: g2.")
        self.assertEqual(self.uses("esconder_oferta", produto="café moído", loja="mercado sol", mostrar=True), "Volta a aparecer: café moído.")
        self.assertEqual(S.load_config()["ocultas"], ["extinta|Café Velho 500 g"])
