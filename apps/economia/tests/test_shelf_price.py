"""Qual dos dois sai mais em conta: a conta da prateleira, a mesma na janela e na ferramenta da IA. Produtos inventados."""
import json
import random
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario

CFG = {"lista": []}


class ShelfPrice(Scenario):
    def asks(self, *options):
        return self.S.use_tool("qual_compensa", {"opcoes": list(options)}, "Claude")

    def test_o_maior_sai_mais_barato_e_diz_quanto(self):
        said = self.asks({"preco": 17.9, "tamanho": "800 g"}, {"preco": 24.9, "tamanho": "1,2 kg"})
        self.assertEqual(said, "O segundo sai mais barato: R$ 20,75 o quilo. O primeiro sai R$ 22,38: pela mesma quantidade, R$ 1,95 a mais.")

    def test_as_promocoes_entram_na_conta(self):
        self.assertIn("O primeiro sai mais barato, levando 3 por R$ 20,00", self.asks({"preco": 10, "tamanho": "500 g", "leve": 3, "pague": 2}, {"preco": 7, "tamanho": "500 g"}))
        self.assertIn("Dá no mesmo: R$ 15,00 o litro", self.asks({"preco": 20, "tamanho": "1 L", "segunda_com": 50}, {"preco": 7.5, "tamanho": "500 ml"}))

    def test_o_que_nao_da_para_comparar_diz_por_que(self):
        for options, why in (([{"preco": 5, "tamanho": "1 kg"}, {"preco": 5, "tamanho": "1 L"}], "não se comparam"), ([{"preco": 5, "tamanho": "grande"}, {"preco": 5, "tamanho": "1 L"}], "com a medida"),
                             ([{"preco": 5, "tamanho": "1 L"}], "dois ou três")):
            with self.assertRaisesRegex(self.S.schema.ToolError, why):
                self.asks(*options)
        self.assertEqual(self.S.shelf_price.read_shelf_size("6 x 350 ml"), (2.1, "L"))

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_a_mesma_conta_na_tela(self):
        rnd, cases = random.Random(7), []
        for _ in range(300):
            unit = rnd.choice(["g", "ml", "un", "m"])
            cases.append([{"preco": round(rnd.uniform(1, 60), 2), "q": rnd.choice([1, 12, 350, 500, 800, 1200]), "un": unit, "deal": rnd.randint(0, 8)} for _ in range(rnd.randint(2, 3))])
        run = """%s.map(function(c){ var f = compareShelf(c.map(function(o){ var d = SHELF_DEALS[o.deal]; return {preco:o.preco, tamanho:shelfSize(o.q, o.un), leve:d[1], pague:d[2]}; })); return {txt:shelfTxt(f).filter(Boolean).join(' ').replace(/\\u00a0/g, ' '), deals:SHELF_DEALS}; })"""
        for case, screen in zip(cases, on_screen({"cfg": CFG, "run": run % json.dumps(cases)})[0], strict=True):
            options = [{"preco": o["preco"], "tamanho": self.S.shelf_price.read_shelf_size(f'{o["q"]} {o["un"]}'), "leve": screen["deals"][o["deal"]][1], "pague": screen["deals"][o["deal"]][2]} for o in case]
            self.assertEqual(self.S.shelf_price.shelf_txt(self.S.shelf_price.compare_shelf(options)).strip(), screen["txt"], case)


if __name__ == "__main__":
    unittest.main()
