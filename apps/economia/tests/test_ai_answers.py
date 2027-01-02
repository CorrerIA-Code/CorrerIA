"""O que a IA responde e faz sem trocar uma coisa por outra: o pedido no tipo errado, o já comprado no Agora, o preço de outro dia, o mês que ainda corre, o
frete de todos os itens e os queijos pelo nome. Casa e lojas inventadas."""
import importlib
import json
import unittest

from support import CEP, Scenario

COFFEE, MILK, TODAY = "Café Lume", "Leite Aurora", "2026-12-20"


class Asked(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY
        self.config(lista=[{"produto": COFFEE, "compras": []}, {"produto": MILK, "compras": []}], correria=True, baixou_aviso=True)

    def uses(self, name, **a):
        return self.S.use_tool(name, a, "Claude")

    def item(self, name):
        return next(i for i in self.S.load_config()["lista"] if i["produto"] == name)

    def test_desfazer_escrito_como_texto_desfaz(self):
        self.uses("comprei", produto=COFFEE)
        self.assertEqual(self.item(COFFEE)["compras"], [TODAY])
        self.uses("comprei", produto=COFFEE, desfazer="true")
        self.assertEqual(self.item(COFFEE)["compras"], [], "antes, anotava outra vez")

    def test_uma_lista_de_nomes_nao_vira_um_item(self):
        with self.assertRaisesRegex(self.S.ToolError, "um de cada vez"):
            self.uses("por_na_lista", produto=["Arroz", "Sal"])
        self.assertEqual(len(self.S.load_config()["lista"]), 2)
        self.uses("por_na_lista", produto=["Arroz"])
        self.assertEqual(self.S.load_config()["lista"][-1]["produto"], "Arroz", "uma lista de um é ele")
        with self.assertRaisesRegex(self.S.ToolError, "true ou false"):
            self.uses("comprei", produto=COFFEE, desfazer="talvez")

    def test_tirar_do_nunca_mostrar(self):
        self.uses("nunca_mostrar", palavra="cerveja")
        self.uses("nunca_mostrar", palavra="cerveja", tirar="true")
        self.assertNotIn("cerveja", json.dumps(self.S.load_config().get("perfil") or {}))

    def test_sem_lista_pronta_a_lista_e_uma_so(self):
        """Apagar a única lista pronta deixa os itens na lista da casa."""
        self.config(lista=[{"produto": COFFEE, "listas": ["s"]}], listas=[{"id": "s", "nome": "Semanal", "padrao": True}], opcoes={"listas": True}, correria=True, baixou_aviso=True)
        self.uses("editar_lista", lista="Semanal", apagar=True)
        cfg = self.S.load_config()
        self.assertEqual((cfg["listas"], "listas" in cfg["lista"][0], self.S.enabled_lists(cfg)), ([], False, False))

    def test_o_comprado_hoje_sai_do_agora(self):
        self.uses("comprei", produto=MILK)
        now = json.loads(self.uses("agora"))
        self.assertEqual(([x["texto"] for x in now["linhas"] if x["tipo"] == "compras"], now["total"]), ([COFFEE], 1))

    def test_o_preco_de_outro_dia_diz_o_dia(self):
        """O café foi visto pela última vez em julho: não é «abaixo da média hoje»."""
        self.offers({"versao": 2, "gerado_em": "2026-12-20T09:00:00-03:00", "categorias": [], "lista": []})
        days = lambda *ds: {d: [p, "Mercado Sol"] for d, p in ds}  # noqa: E731
        self.S.write_json(self.S.DAY_PRICES, {"cafe lume": {"nome": COFFEE, "dias": days(("2026-07-01", 20), ("2026-07-02", 10))},
                                              "leite aurora": {"nome": MILK, "dias": days(("2026-12-10", 6), ("2026-12-20", 4))}})
        rows = self.uses("historico_precos").split("\n")
        self.assertIn("1 abaixo da média na última busca, de 20/12/2026", rows[0])
        self.assertTrue(rows[1].startswith(f"- {MILK}: R$ 4,00 (Mercado Sol), 20% abaixo"), rows)
        self.assertIn(f"- {COFFEE}: R$ 10,00 (Mercado Sol), visto pela última vez em 02/07/2026, não é o preço de agora", rows[2])

    def test_os_folhetos_dizem_o_que_desligam(self):
        text = next(f["descricao"] for f in self.S.CORRERIA_TOOLS if f["nome"] == "mudar_opcoes")
        self.assertIn("os dos sites de folhetos e os que as lojas postam no Instagram", text)


class Month(unittest.TestCase):
    def test_o_mes_que_ainda_corre(self):
        """R$ 130 em dezembro não é ruim porque novembro passou da média; passar da média, é."""
        charts = importlib.import_module("services.charts_economia")
        buys = lambda *ms: {"dias": {f"2026-{m}-05": [{"loja": "Sol", "total": v, "fonte": "compra"}] for m, v in ms}}  # noqa: E731
        before = (("08", 100), ("09", 100), ("10", 100), ("11", 200))
        for now, signal in ((130, "ruim"), (105, "neutro"), (20, "neutro")):
            g = charts.expense(buys(*before, ("12", now)), TODAY)
            self.assertEqual((g["sinal"], charts.running_signal(g)), ("ruim", signal), now)


class Cart(Scenario):
    def cart(self, *slas, products=("Arroz", "Leite", "Sal")):
        cart = importlib.import_module("stores.cart")
        body = {"items": [{"id": str(100 + i), "quantity": 1, "sellingPrice": 1000, "price": 1000, "availability": "available"} for i in range(len(products))],
                "logisticsInfo": [{"itemIndex": i, "slas": s} for i, s in enumerate(slas)]}
        ids = {n.lower(): str(100 + i) for i, n in enumerate(products)}
        self.offers({"lista": [{"produto": n, "links": {"sol": f"https://sol.example/{n.lower()}/p"}} for n in products]})
        S = self.S
        S.all_direct = lambda: {"sol": {"nome": "Sol", "site": "https://sol.example"}}
        S.vtex_seller = lambda k, cep: "1"
        S.vtex_sku = lambda key, link: ids[link.split("/")[-2]]
        S.http_json = lambda *a, **k: body
        return cart.simulate_cart({"cep": CEP}, "onli-sol", [{"produto": n} for n in products])

    def test_o_frete_e_de_todos_os_itens(self):
        by_post = lambda price, days: {"id": "normal", "price": price, "shippingEstimate": days}  # noqa: E731
        at_store = lambda name, price: {"id": name, "name": name, "deliveryChannel": "pickup-in-point", "price": price, "shippingEstimate": "1bd"}  # noqa: E731
        r = self.cart([by_post(400, "2bd"), at_store("Centro", 0)], [by_post(400, "10bd"), by_post(900, "1bd"), at_store("Centro", 100), at_store("Norte", 0)], [by_post(400, "3bd"), at_store("Centro", 0)])
        self.assertEqual((r["entrega"], r["retirada"]), ({"preco": 12.0, "prazo": "10bd"}, {"preco": 1.0, "prazo": "1bd", "onde": "Centro"}), "o lugar que tem os três")
        self.assertNotIn("sem_entrega", r)
        r = self.cart([], [by_post(400, "2bd")], [by_post(400, "2bd")])
        self.assertEqual((r["entrega"]["preco"], r["sem_entrega"]), (8.0, ["Arroz"]), "a entrega não some porque o primeiro não é entregue")
        self.assertNotIn("entrega", self.cart([], [], []))


class Cheeses(Scenario):
    def test_os_queijos_e_os_doces_pelo_nome(self):
        rules = importlib.import_module("services.allergy_rules")
        ana = lambda what: [{"nome": "Davi", "nao_pode": [what], "evita": [], "outras": []}]  # noqa: E731
        for name in ("Cheddar fatiado", "Provolone", "Gorgonzola", "Brie", "Catupiry", "Burrata", "Kefir", "Cappuccino", "Brigadeiro", "Bombom"):
            self.assertTrue(rules.notifies(name, None, ana("leite")), name)
        for name in ("Quindim", "Gemada"):
            self.assertTrue(rules.notifies(name, None, ana("ovo")), name)
        for name in ("Leite de rosas", "Leite de coco"):
            self.assertFalse(rules.notifies(name, None, ana("leite")), name)


if __name__ == "__main__":
    unittest.main()
