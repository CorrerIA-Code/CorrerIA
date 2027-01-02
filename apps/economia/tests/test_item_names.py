"""«Este nome é aquele item?» em cada parte do módulo: a IA, a Reposição, o InventarIA, o CronologIA, os Gráficos, a foto, a busca e a tela. Casa inventada."""
import json
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario

TODAY = "2026-11-02"


class House(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY

    def house(self, *names, **kw):
        self.config(correria=True, lista=[{"produto": n, "compras": []} for n in names], historico=[], **kw)

    def names(self, part="lista"):
        return [i.get("produto") or i.get("nome") for i in self.S.load_config()[part]]

    def uses(self, tool, **a):
        return self.S.use_tool(tool, a, "Claude")

    def asked(self, tool, **a):
        with self.assertRaises(self.S.ToolError) as e:
            self.uses(tool, **a)
        return str(e.exception)


class EachPart(House):
    def rep(self, *names):
        return [{"id": f"r{i}", "nome": n, "cada": 30, "unidade": "dia", "desde": "2026-10-10"} for i, n in enumerate(names)]

    def test_uma_vitamina_nao_e_a_outra(self):
        self.house("Vitamina D", repor={"cronologia": True})
        self.assertFalse(self.S.purchases_of("Vitamina C", app="CronologIA")["na_lista"])
        self.S.shopping_do({"nome": "Vitamina C", "acao": "lista"}, "CronologIA")
        self.assertEqual(self.names(), ["Vitamina D", "Vitamina C"])
        self.assertIn("Tirei Vitamina C", self.S.shopping_do({"nome": "Vitamina C", "acao": "tirar_lista"}, "CronologIA")["texto"])
        self.assertIn("não está na lista", self.asked("tirar_da_lista", produto="Vitamina C"))
        self.assertEqual(self.names(), ["Vitamina D"])
        self.assertIsNone(self.S.match_item({"produto": "Vitamina C"}, ["Vitamina E", "Vitamina D"]), "nem no que a IA da busca responde")

    def test_a_busca_ve_a_letra(self):
        pills = ["Vitamina C 1 g Efervescente Lume", "Suplemento Vitamina E 400 UI"]
        self.assertEqual(self.S.home_list("Vitamina E", pills), [False, True])
        diapers = ["Fralda Pompom Confort P 80 unidades", "Fralda Pompom Confort G 60 unidades"]
        self.assertEqual([self.S.home_list(n, diapers) for n in ("Fralda P", "Fralda Pompom Confort G")], [[True, False], [False, True]])
        self.assertEqual(self.S.home_loose("Fralda", diapers, item="Fralda G"), [False, True])

    def test_o_nome_curto_que_so_pode_ser_e_perguntado(self):
        self.house("Leite de coco", repor={"inventario": True})
        self.assertEqual(self.asked("comprei", produto="leite"), '"leite" pode ser Leite de coco, ou outra coisa. Pergunte se é e, se for, use o nome inteiro.')
        self.assertEqual(self.S.load_config()["lista"][0]["compras"], [])
        self.assertFalse(self.S.purchases_of("Leite")["na_lista"])
        self.S.shopping_do({"nome": "Leite", "acao": "lista"})
        self.assertEqual(self.names(), ["Leite de coco", "Leite"], "o pedido do InventarIA entra")

    def test_a_reposicao_so_recomeca_com_o_proprio_item(self):
        pairs = (("Leite de coco", "Leite", False), ("Água sanitária", "Água", False), ("Limões 1 kg", "Limão", True), ("Pães", "Pão", True), ("Pincéis", "Pincel", True),
                 ("Bananas", "Banana", True), ("Leite integral 1 L", "Leite", True), ("Vitamina C", "Vitamina D", False), ("Óleo de soja 900 ml", "Óleo", True))
        houses = []
        for bought, kept, restarts in pairs:
            self.house(bought, reposicao=self.rep(kept))
            houses.append({"cfg": self.S.load_config(), "run": f"(repFromName({json.dumps(bought)}, null) || {{}}).nome || null"})
            self.uses("comprei", produto=bought)
            self.assertEqual(self.S.load_config()["reposicao"][0]["desde"], TODAY if restarts else "2026-10-10", (bought, kept))
        if HAS_NODE:
            self.assertEqual(on_screen(*houses), [kept if restarts else None for _, kept, restarts in pairs], "a tela escolhe o mesmo item")

    def test_tirar_o_sal_nao_tira_o_salame(self):
        self.house(reposicao=self.rep("Salame"))
        self.assertEqual(self.asked("tirar_da_reposicao", item="Sal"), '"Sal" não está na Reposição. Veja os nomes em economia_reposicao.')
        self.assertEqual(self.names("reposicao"), ["Salame"])

    def test_os_graficos_contam_o_item_certo(self):
        days, item = ["2026-10-01", "2026-10-04", "2026-10-07", "2026-10-10"], [{"nome": "Leite", "cada": 30, "unidade": "dia"}]
        self.assertFalse(self.S.charts._purchases_of("Leite", {"leite de coco": days}))
        self.assertEqual(self.S.charts._purchases_of("Leite", {"leite de coco": ["2026-09-09"], "leite integral 1 l": days}), days)
        self.assertEqual(self.S.charts.restock(item, {"leite de coco": days})["itens"], [])

    def test_a_foto_da_casa_e_a_do_proprio_item(self):
        photo = [{"nome": "Leite de coco", "foto": "x"}]
        self.assertIsNone(self.S.purchase_photos.finds("Leite", photo))
        self.assertEqual(self.S.purchase_photos.finds("Leite de coco 200 ml", photo), photo[0])

    def test_o_preco_guardado_de_outro_item_nao_e_dito(self):
        hist = {"leite de coco": {"nome": "Leite de coco", "dias": {}}}
        with self.assertRaisesRegex(self.S.ToolError, 'Não há preço guardado de "leite". Há de Leite de coco: pergunte'):
            self.S._history_key(hist, "leite", {})
        self.assertEqual(self.S._history_key(hist, "leites de coco", {}), "leite de coco")

    def test_o_apostrofo_do_iphone(self):
        """A tela e o servidor dão o mesmo nome: comprado numa, comprado na outra."""
        name = "Caixa d’água"
        self.house(name, opcoes={"listas": True}, listas=[{"id": "sem", "nome": "Semanal", "comprados": ["caixa d agua"]}])
        cfg = self.S.load_config()
        cfg["lista"][0]["listas"] = ["sem"]
        self.S.write_config(cfg)
        self.assertEqual(self.S.left_to_buy(self.S.load_config()), set())
        names = [name, "Caixa d'água", "Filtro nº8", "Coador – papel", "Café Lume®", "Ação 1ª", "牛乳", "ẞ", "İogurte"]
        if HAS_NODE:
            self.assertEqual(on_screen({"cfg": {"lista": []}, "run": f"{json.dumps(names)}.map(norm)"})[0], [self.S.norm(n) for n in names])

    def test_o_que_a_casa_guardou_com_o_nome_de_antes(self):
        S, name = self.S, "Caixa d’água"
        self.house(name, listas=[{"id": "sem", "nome": "Semanal", "comprados": ["caixa dagua", "leite"]}])
        S.write_json(S.PAID_ALL, {"caixa dagua": [["2026-10-01", 90, "Loja do Beto"]], "leite": []})
        S.move_house((S.DAY_PRICES, S.PAID_ALL))
        self.assertEqual(S.paid_for(name), [["2026-10-01", 90, "Loja do Beto"]])
        self.assertEqual(S.load_config()["listas"][0]["comprados"], ["caixa d agua", "leite"])
        rev = S.load_config()["rev"]
        S.move_house((S.DAY_PRICES, S.PAID_ALL))
        self.assertEqual(S.load_config()["rev"], rev, "a segunda vez não muda nada")


if __name__ == "__main__":
    unittest.main()
