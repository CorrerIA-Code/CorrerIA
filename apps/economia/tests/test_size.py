"""A medida do produto, lida num lugar só (matching/size.py): a tabela de nomes com o total, quantos vêm e o que cabe, e o que a busca, as ofertas, o
Escolher a marca, a tela e a IA fazem com ela. Produtos e marcas inventados."""
import json
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario, prod

PAPER, FOIL, BAG, CUP, BEER, EGGS = "Papel Higiênico Flor", "Papel Alumínio Lume", "Saco de Lixo Lume", "Copo Descartável Lume", "Cerveja Serra Azul", "Ovos Brancos Aurora"

# (o nome, o total, quantos vêm); um jeito novo de a loja escrever entra aqui
TOTALS = (
    # os rolos: o metro é o de cada um, a não ser quando só pode ser o de todos
    (f"{PAPER} 12 rolos 30 metros", (360, "m"), 12), (f"{PAPER} 12 rolos 360 metros", (360, "m"), 12), (f"{PAPER} 4 Rolos 120m", (120, "m"), 4),
    (f"{PAPER} 12 Unidades 30m", (360, "m"), 12), (f"{PAPER} 30m Leve 12 Pague 11 Unidades", (360, "m"), 12), (f"{PAPER} Rolão 8 Rolos 300m", (2400, "m"), 8),
    (f"{PAPER} 60m 4 rolos", (240, "m"), 4), (f"{PAPER} 12 rolos", (12, "un"), 12), ("Barbante Flor 4 rolos 200m", (800, "m"), 4),
    # a largura não é quantos vêm
    (f"{FOIL} 7,5m x 30cm", (7.5, "m"), 1), (f"{FOIL} 30cm x 7,5m", (7.5, "m"), 1), (f"{FOIL} 30x7,5m", (7.5, "m"), 1), ("Filme PVC Lume 30m x 28cm", (30, "m"), 1),
    ("Fita Lume 10m x 25mm", (10, "m"), 1), ("Tapete Higiênico Rex 80 x 60 cm 30 unidades", (30, "un"), 30), ("Gaze Flor 7,5cm x 7,5cm 10 unidades", (10, "un"), 10),
    ("Tapete Flor 1,40 x 2,20m", None, 1), (f"{PAPER} 30m x 10cm 12 rolos", (360, "m"), 12),
    # o que rende não é o que vem
    ("Sabão Líquido Flor 500ml rende 3L", (0.5, "L"), 1), ("Sabão Líquido Flor rende até 20L 500 ml", (0.5, "L"), 1), ("Desinfetante Flor 1L faz 3 litros", (1, "L"), 1),
    ("Amaciante Flor 500ml equivale a 2L", (0.5, "L"), 1), ("Limpador Flor 120ml para diluir em 2 L", (0.12, "L"), 1), ("Detergente Flor para diluir 500ml", (0.5, "L"), 1),
    # latas, garrafas, caixas, sachês, pacotes e frascos
    (f"{BEER} 12 latas 350ml", (4.2, "L"), 12), (f"{BEER} 350ml 6 latas", (2.1, "L"), 6), (f"{BEER} 350ml 12 Unidades", (4.2, "L"), 12), (f"{BEER} Lata 350ml", (0.35, "L"), 1),
    ("Água Serra Azul 1,5L 6 garrafas", (9, "L"), 6), ("Água Serra Azul 2 caixas com 12 garrafas 500ml", (12, "L"), 24), ("Leite Vaca Feliz 1L 12 Caixas", (12, "L"), 12),
    ("Suco Flor 200ml 3 caixinhas", (0.6, "L"), 3), ("Ração Rex Sachê 85g 10 Sachês", (0.85, "kg"), 10), ("Biscoito Flor 400g 3 pacotes", (1.2, "kg"), 3),
    ("Xampu Flor 2 frascos 300ml", (0.6, "L"), 2), ("Lenço Umedecido Flor 4 pacotes com 48 unidades", (192, "un"), 192), ("Kit 3 Sabonetes Flor 90g", (0.27, "kg"), 3),
    ("Chá Flor 15 sachês 24g", (0.024, "kg"), 15), ("Açúcar Flor 200 sachês 1kg", (1, "kg"), 200),
    # por extenso, e o quilo sem número
    ("Presunto Aurora 500 gramas", (0.5, "kg"), 1), ("Queijo Aurora 1 grama", (0.001, "kg"), 1), ("Arroz Aurora 5 quilos", (5, "kg"), 1), ("Açúcar Aurora 1 quilo", (1, "kg"), 1),
    ("Banana Prata Kg", (1, "kg"), 1),
    # a dúzia e o que vem a mais
    (f"{EGGS} 1 Dúzia", (12, "un"), 12), ("Dúzia de Ovos Aurora", (12, "un"), 12), (f"{EGGS} meia dúzia", (6, "un"), 6), (f"{EGGS} 2 dúzias", (24, "un"), 24),
    (f"{EGGS} dúzia 12 unidades", (12, "un"), 12), ("Ração Rex 15 kg + 1,5 kg grátis", (16.5, "kg"), 1), ("Ração Rex 15kg Grátis 1,5kg", (16.5, "kg"), 1),
    ("Biscoito Flor 500g + 100g", (0.6, "kg"), 1), ("Xampu Flor 300ml + Condicionador 300ml", (0.3, "L"), 1),
    # o saco de lixo e o copo se contam; os litros são o que cabe
    (f"{BAG} 50L 30 unidades", (30, "un"), 30), (f"{BAG} 100 Litros c/ 15", (15, "un"), 15), (f"{BAG} 30L 2 rolos 60 sacos", (60, "un"), 60), (f"{BAG} 50 L", None, 1),
    (f"{CUP} 200ml com 100 unidades", (100, "un"), 100), ("100 Copos Descartáveis Lume 200ml", (100, "un"), 100), ("Saco de Arroz Aurora 5kg", (5, "kg"), 1),
    ("Copo de Água Mineral Serra Azul 200ml 48 unidades", (9.6, "L"), 48), ("Requeijão Aurora Copo 200g", (0.2, "kg"), 1),
    # o remédio: os comprimidos, e não o peso, que é a dose
    ("Losartana 50mg 30 comprimidos", (30, "un"), 30), ("Vitamina C Lume 1 g 10 comprimidos", (10, "un"), 10), ("Vitamina C Lume 1 g", None, 1),
    ("Losartana 50mg 2 caixas com 30 comprimidos", (60, "un"), 60), ("Losartana 50mg 30 comprimidos Leve 2 Pague 1", (60, "un"), 60), ("Dipirona 500mg c/ 10", (10, "un"), 10),
    ("Vitamina C Lume 30 comprimidos + 10 grátis", (40, "un"), 40), ("Ibuprofeno 100mg/5ml 120 ml", (0.12, "L"), 1), ("Ibuprofeno 100 mg/5 ml", None, 1),
    ("Ômega 3 Lume 60 cápsulas", (60, "un"), 60), ("Ômega 3 cápsulas", None, 1), ("Vitamina C Lume 0 comprimidos", None, 1), ("Vitamina B12 comprimidos", None, 1),
    # quantos vêm sem a palavra «unidades»
    (f"{EGGS} Bandeja com 30", (30, "un"), 30), ("Pilha Lume AA c/ 4", (4, "un"), 4), ("Luva Lume caixa com 100", (100, "un"), 100), ("Fralda Lume G com 30 unidades", (30, "un"), 30),
    ("Pão Aurora com 7 grãos", None, 1), ("Pizza Aurora com 4 queijos", None, 1),
)

ITEM_NAMES = ("Café 500 g", "Leite 1 L", "Presunto 500 gramas", "Arroz 5 quilos", "Papel higiênico 12 rolos", "Ovos 1 dúzia", "Ovos bandeja com 30", "Cerveja 12 latas", "Saco de lixo 50 L",
              "Losartana 30 comprimidos", "Chá 10 sachês", "Pilha c/ 4", "Peito de frango", "Vitamina B12", "Pão com 7 grãos", "Ovos")


class Table(Scenario):
    def test_cada_jeito_de_escrever(self):
        for name, total, count in TOTALS:
            with self.subTest(name=name):
                got = self.S.size.read(name)
                self.assertEqual((got.total, got.count), (total and (float(total[0]), total[1]), count))
                self.assertEqual(self.S.name_size(name), got.total)

    def test_o_que_cabe_nao_e_o_que_vem(self):
        self.assertEqual([self.S.size.read(n).capacity for n in (f"{BAG} 50L 30 unidades", f"{CUP} 200 ml", "Leite Aurora 1 L", "Arroz Aurora 5kg")],
                         [(50.0, "L"), (0.2, "L"), None, None])
        self.assertEqual(self.S.stated(f"{BAG} 50 L"), (50.0, "L"), "a IA e o Esse preço está bom? continuam a dizer os litros")

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_a_tela_sabe_que_o_nome_ja_diz_o_tamanho(self):
        here, = on_screen({"cfg": {"lista": []}, "run": json.dumps(ITEM_NAMES) + ".map(hasSize)"})
        self.assertEqual(dict(zip(ITEM_NAMES, here)), {n: bool(self.S.stated(n)) for n in ITEM_NAMES})


class TheSearch(Scenario):
    def found(self, item, *products, kind="Mercearia/Geral"):
        """O que a busca nas lojas deixa no item, junto e gravado como numa busca de verdade."""
        self.stores.catalog["giassi"] = [p if isinstance(p, dict) else prod(p[0], p[1], kind) for p in products]
        cfg = self.config(lista=[{"produto": item}], usar_ia=False)
        self.S.blend_result(self.S.direct_search(cfg), cfg)
        self.cfg, self.of = self.S.load_config(), self.S.read_json(self.S.OFFERS, {})
        return next((i for i in self.of["lista"] if i["produto"] == item), {})

    def price(self, ent):
        v, = ent["precos"].values()
        return self.S.total_value(v), ent["base"]["quantidade"], ent["base"]["unidade"]

    def test_o_papel_pelos_rolos_do_item(self):
        ent = self.found("Papel higiênico 12 rolos", (f"{PAPER} 12 rolos 30m", 21.90), (f"{PAPER} 4 rolos 20m", 6.90), (f"{PAPER} 6 rolos 60m", 19.90))
        self.assertEqual(self.price(ent), (21.9, 360, "m"))
        self.assertEqual([t["quantidade"] for t in ent["tamanhos"]], [80], "o de 4 rolos é outro tamanho; o de 6 com os mesmos metros não é o de 12")

    def test_sem_a_medida_do_item_vale_a_da_loja(self):
        ent = self.found("Banana 6 unidades", prod("Banana Prata Kg", 5.99, "Hortifruti/Frutas", unit="kg"), kind="Hortifruti/Frutas")
        self.assertEqual((self.price(ent), ent["base"]["da_loja"]), ((5.99, 1, "kg"), True))
        ent = self.found("Ovos 30 unidades", (f"{EGGS} Bandeja com 30", 19.90), (f"{EGGS} 12 unidades", 9.90))
        self.assertEqual((self.price(ent), "da_loja" in ent["base"]), ((19.9, 30, "un"), False))

    def test_o_preco_do_quilo_diz_que_e_do_quilo(self):
        self.found("Banana 6 unidades", prod("Banana Prata Kg", 5.99, "Hortifruti/Frutas", unit="kg"))
        for text in (self.S.use_tool("lista", {}, "Claude"), self.S.use_tool("preco", {"produto": "Banana"}, "Claude"), self.S.chat_context("lista", self.cfg, self.of)):
            self.assertIn("o preço é do quilo", text)
        if HAS_NODE:
            measure, brief = on_screen({"cfg": self.cfg, "of": self.of, "run": "storeMeasure('Banana 6 unidades')"},
                                       {"cfg": self.cfg, "of": self.of, "run": "summaryPrice({it:state.lista[0], r:{}}, pricesOf('Banana 6 unidades')).onde"})
            self.assertEqual((measure, brief), ("o quilo", "o quilo · Giassi"))

    def test_o_saco_de_lixo_por_unidade_e_do_mesmo_tamanho(self):
        ent = self.found("Saco de lixo 50 L", (f"{BAG} 50L 30 unidades", 12), (f"{BAG} 50L 100 unidades", 25), (f"{BAG} 15L 100 unidades", 9), (f"{BAG} 50L c/ 30", 11))
        self.assertEqual(self.price(ent), (11, 30, "un"))
        self.assertEqual([(t["quantidade"], t["preco"]) for t in ent["tamanhos"]], [(100, 25)], "o pacote maior entra na conta, e o de 15 litros não")

    def test_as_latas_e_o_concentrado_na_conta_certa(self):
        ent = self.found("Cerveja", (f"{BEER} 12 latas 350ml", 35.88), (f"{BEER} Lata 350ml", 3.99), (f"{BEER} 350ml", 4.09))
        self.assertEqual((self.price(ent), [t["quantidade"] for t in ent["tamanhos"]], "a_parte" in ent), ((3.99, 0.35, "L"), [4.2], False))
        ent = self.found("Sabão líquido 3 L", ("Sabão Líquido Flor 500ml rende 3L", 19.90), ("Sabão Líquido Lume 3L", 29.90))
        self.assertEqual(self.price(ent), (29.9, 3, "L"))

    def test_a_racao_com_o_quilo_gratis_nao_e_kit(self):
        ent = self.found("Ração Rex", ("Ração Rex 15 kg + 1,5 kg grátis", 150), ("Ração Rex 15 kg", 149), ("Ração Rex 15 kg + Pote", 99))
        self.assertEqual(sorted([self.price(ent)[1], *[t["quantidade"] for t in ent["tamanhos"]]]), [15, 16.5])

    def test_a_caixa_de_10_comprimidos_nao_e_a_de_30(self):
        ent = self.found("Losartana 50 mg 30 comprimidos", ("Losartana 50mg 10 comprimidos", 5), ("Losartana 50mg 30 comprimidos", 12))
        self.assertEqual((self.price(ent), [t["quantidade"] for t in ent["tamanhos"]]), ((12, 30, "un"), [10]))

    def test_a_medida_do_item_ganha_da_da_loja(self):
        seen = {"via": "site", "em": "2026-11-02T10:00:00+00:00"}
        by_kilo = {"precos": {"merc-sol": 5.99, "merc-lume": 6.5}, "base": {"quantidade": 1, "unidade": "kg"}, "tamanhos": [], "links": {}, "vistos": {"merc-sol": seen, "merc-lume": seen}}
        by_unit = {"precos": {"merc-flor": 4}, "base": {"quantidade": 6, "unidade": "un"}, "tamanhos": [], "links": {}, "vistos": {"merc-flor": seen}}
        out = self.S.merge_categories([{"Banana 6 unidades": by_kilo}, {"Banana 6 unidades": by_unit}])["Banana 6 unidades"]
        self.assertEqual((out["base"]["unidade"], out["a_parte"]), ("un", {"merc-sol": "tamanho", "merc-lume": "tamanho"}))

    def test_a_oferta_do_mesmo_tamanho_do_item(self):
        names = [f"{BAG} 50L 30 unidades", f"{BAG} 100L 30 unidades"]
        rows = [{"produto": n, "preco_oferta": 10} for n in names]
        same, others = self.S.offers_for_item("Saco de lixo 50 L", rows)
        self.assertEqual(([o["produto"] for o in same], [o["produto"] for o in others]), (names[:1], names[1:]))
        rows = [{"produto": f"{PAPER} 12 rolos 30m", "preco_oferta": 20}, {"produto": f"{PAPER} 4 rolos 30m", "preco_oferta": 8}]
        self.assertEqual([len(x) for x in self.S.offers_for_item("Papel higiênico 12 rolos", rows)], [1, 1])


class ChooseTheBrand(Scenario):
    def test_o_pacote_tem_o_preco_de_cada_um(self):
        self.stores.catalog["giassi"] = [prod(n, p, "Bebês/Fraldas") for n, p in (("Fralda Lume G com 30 unidades", 27), ("Fralda Flor G 20 unidades", 24), ("Fralda Aurora G 10 unidades", 15))]
        self.config(lista=[{"produto": "Fralda"}], usar_ia=False)
        self.S.request_brands("Fralda")
        self.waits(lambda: self.S.item_brands("Fralda")["estado"] == "pronto", 15)
        self.assertEqual([(l["nome"], l["por_unidade"]) for l in self.S.item_brands("Fralda")["linhas"]],
                         [("Fralda Lume G com 30 unidades", 0.9), ("Fralda Flor G 20 unidades", 1.2), ("Fralda Aurora G 10 unidades", 1.5)])

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_o_papel_diz_por_metro(self):
        row = {"chave": "a", "nome": f"{PAPER} 12 rolos 30m", "loja": "Mercado Sol", "lojas": 1, "preco": 21.6, "quantidade": 360, "unidade": "m", "por_unidade": 0.06, "contra": 20}
        out, = on_screen({"cfg": {"lista": []}, "run": "JSON.stringify(brandRow(" + json.dumps(row) + ", false))"})
        self.assertIn("+20% por metro", out)
        self.assertIn("por metro", self.S._brand_row(1, row))


if __name__ == "__main__":
    unittest.main()
