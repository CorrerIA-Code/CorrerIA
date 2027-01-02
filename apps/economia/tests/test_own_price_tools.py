"""As ferramentas da IA do que é só desta casa no preço: o Não é este, o desconto de um produto só, a faixa da quantidade, o cupom que entra na conta e sai depois
de usado, e o Aqui eu não compro. Casa inventada."""
import unittest

from support import Scenario, category

MILK, MEAT = "Leite Aurora 1 L", "Carne moída"


class OwnPriceTools(Scenario):
    def setUp(self):
        super().setUp()
        self.config(lista=[{"produto": MILK, "qtd": 2}, {"produto": MEAT}], categorias=["mercados"], correria=True)
        self.offers({"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [category("mercados", [("merc-sol", "Mercado Sol", 0.8), ("merc-lua", "Mercado Lua", 1)])],
                     "lista": [{"produto": MILK, "precos": {"merc-sol": {"preco": 6, "obs": "Bebida Lume 1 L"}, "merc-lua": 8}, "links": {"merc-sol": "https://mercadosol.exemplo/1"}},
                               {"produto": MEAT, "precos": {"merc-sol": 30, "merc-lua": 35}}]})

    def use(self, name, **a):
        return self.S.use_tool(name, a, "Claude")

    def item(self, k=0):
        return self.S.load_config()["lista"][k]

    def refused(self, name, **a):
        with self.assertRaises(self.S.ToolError) as error:
            self.use(name, **a)
        return str(error.exception)

    def test_nao_e_este_e_a_volta(self):
        self.assertIn("Bebida Lume 1 L do Mercado Sol não é este: fora da conta", self.use("mudar_item", produto=MILK, nao_e="Mercado Sol"))
        kept = self.item()["recusados"][0]
        self.assertEqual((kept["rede"], kept["nome"], kept["link"]), ("merc-sol", "Bebida Lume 1 L", "https://mercadosol.exemplo/1"))
        self.assertIn("mais barato no Mercado Lua, R$ 8,00", self.use("lista"))
        self.assertIn("não tem preço no Mercado Sol", self.refused("mudar_item", produto=MILK, nao_e="Mercado Sol"))
        self.assertIn("Os tirados: Bebida Lume 1 L.", self.refused("mudar_item", produto=MILK, volta_a_contar="Café"))
        self.assertIn("de volta na conta", self.use("mudar_item", produto=MILK, volta_a_contar="bebida lume"))
        self.assertNotIn("recusados", self.item())
        self.assertIn("mais barato no Mercado Sol, R$ 6,00", self.use("lista"))

    def test_o_desconto_de_um_produto_so(self):
        said = self.use("desconto_loja", produto=MILK, loja="Mercado Lua", pct=50, como="assinatura")
        self.assertIn("50% de desconto no Mercado Lua (assinatura)", said)
        self.assertEqual(self.item()["desconto"], {"pct": 50, "rede": "merc-lua", "como": "assinatura"})
        self.assertIn("mais barato no Mercado Lua, R$ 4,00", self.use("lista"))
        self.assertIn("já com o seu desconto", self.use("lista"))
        self.assertIn("R$ 2,00 de desconto em todas as lojas", self.use("desconto_loja", produto=MILK, valor=2))
        self.assertIn("Diga quanto", self.refused("desconto_loja", produto=MILK))
        self.assertIn("sem desconto", self.use("desconto_loja", produto=MILK, tirar=True))
        self.assertIn("não tinha desconto", self.use("desconto_loja", produto=MILK, tirar=True))
        self.assertIn("Falta a loja", self.refused("desconto_loja", pct=5))

    def test_a_faixa_da_quantidade(self):
        self.assertIn("a partir de 3, R$ 4,00 cada", self.use("mudar_item", produto=MILK, faixa={"loja": "Mercado Sol", "unidades": 3, "preco": 4}))
        self.assertIn("com mais 1, cada um sai R$ 4,00", self.use("lista"), "3 dão os mesmos R$ 12,00 de 2")
        self.assertIn("com mais 1, cada um sai R$ 4,00", self.use("preco", produto=MILK))
        self.assertIn("de 2 a 99", self.refused("mudar_item", produto=MILK, faixa={"loja": "Mercado Sol", "unidades": 1, "preco": 4}))
        self.assertIn("quanto sai cada uma", self.refused("mudar_item", produto=MILK, faixa={"loja": "Mercado Sol", "unidades": 3, "preco": "x"}))
        self.use("mudar_item", produto=MILK, faixa={"loja": "Mercado Sol", "unidades": 3, "preco": 0})
        self.assertNotIn("faixas", self.item())

    def test_o_cupom_entra_na_conta_e_sai_depois_de_usado(self):
        self.assertIn("Entra na conta do mais barato: leite aurora.", self.use("guardar_cupom", loja="Mercado Lua", beneficio="50% em leite Aurora"))
        self.assertIn("mais barato no Mercado Lua, R$ 4,00", self.use("lista"))
        self.assertIn("com o seu cupom", self.use("preco", produto=MILK))
        self.assertIn("Cupom usado", self.use("apagar_cupom", cupom="50% em leite", usado=True))
        self.assertIn("mais barato no Mercado Sol, R$ 6,00", self.use("lista"))
        self.assertNotIn("50%", self.use("cupons"))
        self.assertIn("fica como lembrete", self.use("guardar_cupom", loja="Mercado Sol", beneficio="Leve 3 pague 2"))
        self.assertIn("quando a compra na loja passa de R$ 40,00", self.use("guardar_cupom", loja="Mercado Sol", beneficio="R$ 5 acima de R$ 40", codigo="SOL5"))
        said = self.use("roteiro")
        self.assertIn("Mercado Sol, R$ 37,00", said)
        self.assertIn("Já com o cupom «R$ 5 acima de R$ 40» (código SOL5): R$ 5,00 a menos.", said)
        self.assertIn("para lembrar: «Leve 3 pague 2»", said)

    def test_o_valor_minimo_que_falta(self):
        self.use("guardar_cupom", loja="Mercado Sol", beneficio="R$ 5 acima de R$ 60")
        self.assertIn("Faltam R$ 18,00 para usar o cupom «R$ 5 acima de R$ 60».", self.use("roteiro"))

    def test_aqui_eu_nao_compro(self):
        said = self.use("mudar_loja", loja="Mercado Sol", nao_compro=["Carne", "hortifrúti", "queijo"])
        self.assertIn("não compra carne, hortifrúti, queijo ali", said)
        self.assertEqual(self.S.load_config()["lojas"]["nao_compro"], {"merc-sol": ["carne", "hortifruti", "queijo"]})
        said = self.use("lista")
        self.assertIn("mais barato no Mercado Lua, R$ 35,00", said)
        self.assertIn("Mercado Sol R$ 30,00 fora da conta: a casa não compra carne ali", said)
        self.assertIn("tudo vale ali", self.use("mudar_loja", loja="Mercado Sol", nao_compro=[]))
        self.assertIn("mais barato no Mercado Sol, R$ 30,00", self.use("lista"))
        self.assertIn("nao_compro", self.refused("mudar_loja", loja="Mercado Sol"))


if __name__ == "__main__":
    unittest.main()
