"""O mais barato de um item com várias unidades, no servidor: a conta da tela (o costOf e o byCost do price-math.js). Um frete só por loja online, e o
parecido nunca ganha do produto certo. Na ferramenta da IA, na Conversa, na linha do Agora, na planilha e no Relatório. Casa inventada."""
import io
import zipfile

from support import Scenario, category

COFFEE, WING = "Café Lume", "Coxinha da asa"


class SameBill(Scenario):
    def prepared(self, **coffee):
        self.config(lista=[{"produto": COFFEE, **coffee}, {"produto": WING}], categorias=["mercados", "online"], correria=True)
        self.offers({"versao": 2, "gerado_em": "2026-11-02T10:00:00-03:00", "categorias": [
            category("mercados", [("sol", "Mercado Sol", 0.8)]), category("online", [("onli-amazon", "Amazon", None), ("onli-loja-b", "Loja B", None)])], "lista": [
                {"produto": COFFEE, "precos": {"sol": 10, "onli-amazon": {"preco": 6, "frete": 9}}},
                {"produto": WING, "precos": {"sol": 20, "onli-loja-b": {"preco": 10, "frete": 0}}}]})
        self.S.write_json(self.S.loose.SIMILAR, {"coxinha da asa": ["Loja B"]})
        return {i["produto"]: i for i in self.S.list_data()[0]}

    def test_tres_unidades_pagam_um_frete(self):
        i = self.prepared(qtd=3)[COFFEE]
        self.assertEqual((i["mais_barato"]["loja"], i["mais_barato"]["preco"], i["mais_barato"]["total"]), ("Amazon", 15, 27), "3 × 6 + 9, e não 3 × 15")
        self.assertEqual([p["total"] for p in i["precos"]], [30, 27])
        self.assertEqual(i["economia"], 1, "3 reais nas 3")
        self.assertIn("- 3 × Café Lume: mais barato no Amazon, R$ 27,00 as 3 unidades (Mercado Sol R$ 30,00)", self.S.use_tool("lista", {}, "Claude"))
        self.assertIn("mais barato no Amazon por R$ 27,00 as 3 unidades (também Mercado Sol R$ 30,00)", self.S.chat_context("lista"))
        self.assertIn("3 unidades · R$ 27,00 ao todo · Amazon", self.S.use_tool("agora", {}, "Claude"))

    def test_uma_unidade_fica_como_era(self):
        i = self.prepared()[COFFEE]
        self.assertEqual(i["mais_barato"], {"loja": "Mercado Sol", "tipo": "Mercado", "preco": 10})
        self.assertEqual(i["economia"], 5)
        self.assertIn("- Café Lume: mais barato no Mercado Sol, R$ 10,00 (Amazon R$ 15,00)", self.S.use_tool("lista", {}, "Claude"))

    def test_o_parecido_nao_ganha(self):
        i = self.prepared()[WING]
        self.assertEqual((i["mais_barato"]["loja"], i["economia"]), ("Mercado Sol", None), "a Loja B só tem um parecido")
        self.assertIn("Coxinha da asa: mais barato no Mercado Sol, R$ 20,00", self.S.use_tool("lista", {}, "Claude"))

    def test_o_meio_centavo_do_desconto_sobe(self):
        cfg = {"descontos": {"sol": {"pct": 3}}}
        self.assertEqual(self.S.store_value(cfg, "sol", 7.5), 7.28, "R$ 7,275, como na tela")
        self.assertEqual(self.S.store_value(cfg, "sol", {"preco": 7.5, "frete": 2.5}), 9.78, "o frete fica de fora")

    def test_a_planilha_e_o_relatorio(self):
        self.prepared(qtd=3)
        body = self.S.export_data("xlsx")[0]
        sheet = zipfile.ZipFile(io.BytesIO(body)).read("xl/worksheets/sheet1.xml").decode()
        self.assertIn("Mercado Sol R$ 10,00", sheet)
        self.assertNotIn("Amazon R$", sheet, "a mais barata não volta nas Outras lojas")
        self.assertIn("<v>9.0</v>", sheet, "cada uma, com a parte dela do frete")
        self.assertIn({"produto": COFFEE, "loja": "Amazon", "preco": 9.0}, self.S.charts_data()["lista"])
