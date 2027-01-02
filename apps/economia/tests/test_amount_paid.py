"""O «Quanto pagou?» do aviso do Comprei hoje e do Comprar agora (POST /api/pago): o preço de um item (vezes a quantidade no gasto), o total de uma
compra de vários (a fonte «compra»), o Desfazer que desfaz os dois e os valores que não servem. E a ferramenta comprei do CorrerIA com vários
itens (outros) e o total deles (total_pago); na 1.153.0, o preço de um item só (preco_pago, preco_cada e quantidade) e a nota que diz quantos
vieram."""
import base64
import unittest.mock

from support import Scenario, category, exists
from test_api_routes import RouteList

TODAY = "2026-11-02"
COFFEE, MILK, RICE = "Café Pilão 500 g", "Leite integral", "Arroz 5 kg"


class Paid(RouteList):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY

    def pays(self, *items, **kw):
        st, r = self.asks("POST", "/api/pago", dict({"data": TODAY, "loja": "Mercado Solaris", "itens": list(items)}, **kw))
        self.assertEqual(st, 200, r)
        return r["id"]

    def undoes(self, k):
        return self.asks("POST", "/api/pago", {"desfazer": k})

    def paid_items(self):
        return self.S.read_json(self.S.PAID_ALL, {})

    def expenses(self, day=TODAY):
        return self.S.expenses_read(TODAY)["dias"].get(day, [])

    def test_um_item_o_preco_de_cada_um_e_o_gasto_vezes_a_quantidade(self):
        k = self.pays({"produto": MILK, "preco": 4.5, "qtd": 6})
        self.assertEqual(self.paid_items(), {"leite integral": [[TODAY, 4.5, "Mercado Solaris", 6]]})
        self.assertEqual(self.expenses(), [{"loja": "Mercado Solaris", "total": 27.0, "fonte": "item", "produto": MILK}])
        self.assertEqual(self.undoes(k), (200, {"ok": True}))
        self.assertEqual((self.paid_items(), self.expenses()), ({}, []), "o Desfazer tira os dois")
        self.assertEqual(self.undoes(k), (400, {"erro": "Este preço não dá mais para desfazer."}))

    def test_o_desfazer_poe_de_volta_o_que_havia(self):
        S = self.S
        S.note_paid(COFFEE, "2026-10-20", 23.9, "Mercado Lume")
        S.note_paid(COFFEE, TODAY, 21.5, "Mercado Solaris")
        S.expense_record(TODAY, "Mercado Solaris", 21.5, "item", COFFEE)
        before = (self.paid_items(), self.expenses())
        k = self.pays({"produto": COFFEE, "preco": 18.9})
        self.assertEqual(self.paid_items()["cafe pilao 500 g"], [["2026-10-20", 23.9, "Mercado Lume"], [TODAY, 18.9, "Mercado Solaris"]], "o preço do mesmo dia troca o de antes")
        self.assertEqual(self.expenses(), [{"loja": "Mercado Solaris", "total": 18.9, "fonte": "item", "produto": COFFEE}])
        S.expense_record(TODAY, "Farmácia Lar", 30, "item", "Vitamina D")
        self.undoes(k)
        self.assertEqual(self.paid_items(), before[0])
        self.assertEqual(sorted(e["total"] for e in self.expenses()), [21.5, 30.0], "o que entrou depois fica")

    def test_a_compra_de_varios_com_o_total_da_lista(self):
        S = self.S
        S.note_paid(RICE, "2026-10-01", 22, "Mercado Lume")  # sem o gastos.json, ele começa destes preços
        k = self.pays({"produto": COFFEE, "preco": 18.9, "qtd": 1}, {"produto": MILK, "preco": 4.5, "qtd": 6}, total=45.9)
        self.assertEqual(self.expenses(), [{"loja": "Mercado Solaris", "total": 45.9, "fonte": "compra", "produtos": {"cafe pilao 500 g": 18.9, "leite integral": 27.0}}], "o total uma vez só")
        self.assertEqual(self.expenses("2026-10-01"), [{"loja": "Mercado Lume", "total": 22.0, "fonte": "item", "produto": "arroz 5 kg"}])
        self.assertEqual((self.paid_items()["cafe pilao 500 g"], self.paid_items()["leite integral"]), ([[TODAY, 18.9, "Mercado Solaris"]], [[TODAY, 4.5, "Mercado Solaris", 6]]))
        from services import charts_economia as charts
        month = next(m for m in charts.expense(S.expenses_read(TODAY), TODAY)["meses"] if m["mes"] == "2026-11")
        self.assertEqual(month["total"], 45.9, "e nos Gráficos")
        self.undoes(k)
        self.assertEqual((self.expenses(), sorted(self.paid_items())), ([], ["arroz 5 kg"]))

    def test_o_total_diferente_do_da_lista_fica_sem_o_preco_de_cada(self):
        self.pays({"produto": COFFEE, "qtd": 1}, {"produto": MILK, "qtd": 6}, total="52,30", loja="")
        self.assertEqual(self.expenses(), [{"loja": "", "total": 52.3, "fonte": "compra", "produtos": {"cafe pilao 500 g": 0.0, "leite integral": 0.0}}], "como se escreve, e sem a loja")
        self.assertEqual(self.paid_items(), {})

    def test_o_mesmo_item_duas_vezes_volta_certo(self):
        self.S.note_paid(COFFEE, TODAY, 30, "Mercado Lume")
        k = self.pays({"produto": COFFEE, "preco": 18.9}, {"produto": COFFEE, "preco": 17}, total=35.9)
        self.assertEqual(self.paid_items()["cafe pilao 500 g"], [[TODAY, 17.0, "Mercado Solaris"], [TODAY, 30.0, "Mercado Lume"]], "o de outra loja é outra compra")
        self.undoes(k)
        self.assertEqual(self.paid_items()["cafe pilao 500 g"], [[TODAY, 30.0, "Mercado Lume"]])

    def test_o_dia_e_a_loja(self):
        self.pays({"produto": COFFEE, "preco": 18.9}, data="2026-11-03", loja="  Mercado   Solaris ")
        self.assertEqual(self.paid_items()["cafe pilao 500 g"], [[TODAY, 18.9, "Mercado Solaris"]], "o relógio do aparelho na frente: vale o dia daqui")
        self.pays({"produto": COFFEE, "preco": 20}, data="2026-10-30")
        self.assertEqual(self.paid_items()["cafe pilao 500 g"][0], ["2026-10-30", 20.0, "Mercado Solaris"])

    def test_o_que_nao_serve(self):
        sentence = {"erro": "Escreva quanto pagou, em reais."}
        for body in ({"itens": [{"produto": COFFEE}]}, {"itens": [{"produto": COFFEE, "preco": 0}]}, {"itens": [{"produto": COFFEE, "preco": -3}]},
                      {"itens": [{"produto": COFFEE, "preco": True}]}, {"itens": [{"produto": COFFEE, "preco": 1000000}]}, {"itens": [], "total": 10},
                      {"itens": [{"produto": " "}], "total": 10}, {"total": 10}, {"itens": "x", "total": 10}, {"itens": [7], "total": 10},
                      {"itens": [{"produto": COFFEE, "preco": 5}, {"produto": MILK, "preco": 5}]}, {"itens": [{"produto": COFFEE, "preco": 5}], "data": "2026-1-1"}):
            self.assertEqual(self.asks("POST", "/api/pago", body), (400, sentence), body)
        self.assertEqual((self.paid_items(), self.expenses()), ({}, []))
        self.assertEqual(self.asks("POST", "/api/pago", raw=b"")[0], 400, "o pedido vazio")
        self.assertEqual(self.undoes("nada")[0], 400)

    def test_o_disco_cheio_e_as_ultimas_trinta(self):
        S, correct = self.S, self.S.write_json

        def full(full_path, *a, **kw):
            if full_path == S.EXPENSES:
                raise OSError(28, "No space left on device")
            return correct(full_path, *a, **kw)
        S.write_json = full
        st, r = self.asks("POST", "/api/pago", {"itens": [{"produto": COFFEE, "preco": 5}]})
        self.assertEqual(st, 500)
        self.assertTrue(r["erro"].startswith("Não consegui guardar o preço."), r)
        S.write_json = correct
        self.assertEqual(self.paid_items(), {}, "nada pela metade")
        ks = [S.store_paid({"itens": [{"produto": COFFEE, "preco": 5 + n}]})["id"] for n in range(32)]
        self.assertEqual(len(S.PAID_DONE_LIST), 30)
        self.assertEqual(self.undoes(ks[0])[0], 400)
        self.assertEqual(self.undoes(ks[-1])[0], 200)


class IBought(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY
        self.config(categorias=["mercados"], correria=True, lista=[{"produto": COFFEE, "compras": ["2026-10-05", "2026-10-19"]}, {"produto": MILK}, {"produto": RICE}],
                    reposicao=[{"id": "r1", "nome": MILK, "cada": 10, "unidade": "dia", "desde": "2026-10-20"}])
        self.offers({"versao": 2, "gerado_em": "2026-11-01T09:00:00-03:00", "categorias": [category("mercados", [("m-solaris", "Mercado Solaris", 0.8)])],
                      "lista": [{"produto": COFFEE, "precos": {"m-solaris": 18.9}}]})

    def uses(self, **a):
        return self.S.use_tool("comprei", a, "Claude")

    def purchases(self):
        return {i["produto"]: i.get("compras") or [] for i in self.S.load_config()["lista"]}


class IBoughtSeveral(IBought):
    def test_varios_itens_e_o_total(self):
        S, rev = self.S, self.S.load_config()["rev"]
        t = self.uses(produto="café", outros=["leite", "Café Pilão 500 g"], total_pago=45.9, loja="Mercado  Solaris").split("\n")
        self.assertEqual(len(t), 3, t)
        self.assertTrue(t[0].startswith(f"Anotei a compra de {COFFEE} em 02/11/2026"), t)
        self.assertIn("Na Reposição, Leite integral volta em 12/11/2026.", t[1])
        self.assertEqual(t[2], "Total da compra: R$ 45,90 (Mercado Solaris).")
        self.assertEqual(self.purchases(), {COFFEE: ["2026-10-05", "2026-10-19", TODAY], MILK: [TODAY], RICE: []})
        self.assertEqual(S.expenses_read(TODAY)["dias"], {TODAY: [{"loja": "Mercado Solaris", "total": 45.9, "fonte": "compra"}]})
        # a página aberta com a lista de antes grava por cima: as duas compras voltam pelo diário
        t = self.uses(produto="café", outros=["arroz"], total_pago="30,00")
        self.assertIn("já estava anotada.", t)
        self.assertTrue(t.endswith("Total da compra: R$ 30,00."), t)
        self.assertEqual(self.purchases()[RICE], [TODAY])

    def test_nada_pela_metade(self):
        E = self.S.ToolError
        before = self.purchases()
        for args, error in ((dict(produto="café", outros=["leite", "sabão em pó"]), "sabão em pó"), (dict(produto="café", total_pago=10), "outros"),
                           (dict(produto="café", outros=["leite"], preco_pago=5), "preco_pago é de um item só"),
                           (dict(produto="café", outros=["leite"], preco_cada=5), "preco_cada é de um item só"),
                           (dict(produto="café", outros=["leite"], quantidade=2), "quantidade é de um item só"),
                           (dict(produto="café", outros=["leite"], dura_dias=5), "dura_dias é de um item só"),
                           (dict(produto="café", outros=["leite"], total_pago=0), "total_pago"), (dict(produto="café", outros=["leite"], total_pago="caro"), "total_pago")):
            with self.assertRaisesRegex(E, error):
                self.uses(**args)
        self.assertEqual(self.purchases(), before)
        self.assertFalse(exists(self.S, self.S.EXPENSES))
        self.assertNotIn("Total", self.uses(produto="café", outros=["leite"]), "sem o total, só as compras")


class IBoughtThePrice(IBought):
    """O preco_pago é o total do item, e o histórico de preços compara o preço de um com o das lojas: o total de 3 leites entrava nele como o preço
    de um."""

    def paid_items(self, product=MILK):
        return self.S.paid_for(product)

    def expenses(self):
        return [(e["loja"], e["total"], e["fonte"], e["produto"]) for e in self.S.expenses_read(TODAY)["dias"].get(TODAY, [])]

    def in_list(self, qty_count):
        c = self.S.load_config()
        next(i for i in c["lista"] if i["produto"] == MILK)["qtd"] = qty_count
        self.S.write_config(c)

    def test_o_total_o_de_um_e_a_quantidade(self):
        self.in_list(3)
        solaris = {"produto": "leite", "loja": "Mercado Solaris"}
        for args, sentence, one, total in (
                # só o total, como o CorrerIA de antes manda: a quantidade é a do item na lista
                (dict(preco_pago=15), "Pago: R$ 15,00 por 3, R$ 5,00 cada (Mercado Solaris).", 5.0, 15.0),
                (dict(preco_cada=5.5), "Pago: R$ 16,50 por 3, R$ 5,50 cada (Mercado Solaris).", 5.5, 16.5),
                (dict(preco_pago="11,00", quantidade=2), "Pago: R$ 11,00 por 2, R$ 5,50 cada (Mercado Solaris).", 5.5, 11.0),
                (dict(preco_cada=4.99, quantidade="12"), "Pago: R$ 59,88 por 12, R$ 4,99 cada (Mercado Solaris).", 4.99, 59.88),
                (dict(preco_pago=6, quantidade=1), "Pago: R$ 6,00 (Mercado Solaris).", 6.0, 6.0),
                (dict(preco_cada="0,25", quantidade=2), "Pago: R$ 0,50 por 2, R$ 0,25 cada (Mercado Solaris).", 0.25, 0.5),
                # o vendido por peso: a quantidade em quilos
                (dict(preco_pago=7.27, quantidade=1.215), "Pago: R$ 7,27 por 1,215 kg, R$ 5,98 o quilo (Mercado Solaris).", 5.98, 7.27),
                (dict(preco_cada=39.9, quantidade="0,532"), "Pago: R$ 21,23 por 0,532 kg, R$ 39,90 o quilo (Mercado Solaris).", 39.9, 21.23),
                # os dois ditos: cada um no seu lugar
                (dict(preco_pago=10, preco_cada=5), "Pago: R$ 10,00, R$ 5,00 cada (Mercado Solaris).", 5.0, 10.0),
                (dict(preco_pago=10, preco_cada=5, quantidade=3), "Pago: R$ 10,00 por 3, R$ 5,00 cada (Mercado Solaris).", 5.0, 10.0),
                (dict(preco_pago=5, preco_cada=5), "Pago: R$ 5,00 (Mercado Solaris).", 5.0, 5.0)):
            with self.subTest(args):
                self.assertIn(sentence, self.uses(**solaris, **args))
                count = round(total / one) if "quilo" not in sentence else args["quantidade"]
                count = float(str(3 if args.get("quantidade") == 3 else count).replace(",", "."))
                self.assertEqual(self.paid_items(), [[TODAY, one, "Mercado Solaris"] + ([count] if count != 1 else [])])
                self.assertEqual(self.expenses(), [("Mercado Solaris", total, "item", MILK)], "o gasto é o total, uma vez só")
        self.S.write_json(self.S.DAY_PRICES, {"leite integral": {"nome": MILK, "dias": {"2026-10-30": [4.79, "Mercado Lume"], TODAY: [4.89, "Mercado Lume"]}}})
        self.assertIn("Você pagou: R$ 5,00 em 02/11/2026 (Mercado Solaris).", self.S.use_tool("historico_precos", {"produto": MILK}, "Claude"))

    def test_a_quantidade_sem_o_preco_so_anota_a_compra(self):
        self.assertNotIn("Pago", self.uses(produto="leite", quantidade=2))
        self.assertEqual((self.purchases()[MILK], self.paid_items(), exists(self.S, self.S.EXPENSES)), ([TODAY], [], False))

    def test_o_item_antigo_em_texto(self):
        self.config(lista=[MILK], correria=True)
        self.assertIn(" Pago: R$ 5,00.", self.uses(produto="leite", preco_pago=5))
        self.assertEqual(self.paid_items(), [[TODAY, 5.0, ""]])

    def test_o_valor_que_nao_serve_nao_anota_nada(self):
        E, before = self.S.ToolError, self.purchases()
        for field, bad in (("preco_pago", (0, -1, "-3,00", "caro", True, 1000000)), ("preco_cada", (0, -2, "-2,00", "caro", True, 1000000)),
                             ("quantidade", (0, -1, "muitos", True, 1000, [2], float("nan"), float("inf")))):
            for v in bad:
                with self.subTest(campo=field, v=v), self.assertRaisesRegex(E, f"^{field}: "):
                    self.uses(**dict({"produto": "leite", "preco_pago": 9}, **{field: v}))
        self.assertEqual((self.purchases(), self.paid_items(), exists(self.S, self.S.EXPENSES)), (before, [], False))

    def test_a_ferramenta_diz_qual_campo_serve(self):
        f = next(x for x in self.S.CORRERIA_TOOLS if x["nome"] == "comprei")
        fields = f["entrada"]["properties"]
        self.assertIn("preco_pago é o total do item, e preco_cada, o de uma unidade", f["descricao"])
        self.assertIn("no total, com todas as unidades", fields["preco_pago"]["description"])
        self.assertIn("O preço de uma unidade", fields["preco_cada"]["description"])
        self.assertIn("vale a quantidade do item na lista", fields["quantidade"]["description"])

    def read_invoice(self, **note):
        photo = {"tipo": "image/png", "nome": "nota.png", "b64": base64.b64encode(b"\x89PNG" + b"x" * 50).decode()}
        with unittest.mock.patch.object(self.S, "call_ai_task", return_value=note):
            return self.S.use_tool("ler_arquivo", {"nota": True}, "Claude", attachment=photo).split("\n")

    def test_a_nota_diz_quantos_vieram(self):
        """A lista pede 1 leite, e vieram 3: o preço de um sai da nota."""
        rows = self.read_invoice(loja="Mercado Solaris", data=TODAY, total=22.27, itens=[
            {"produto": MILK, "quantidade": 3, "preco": 15}, {"produto": "Banana prata", "quantidade": 1.215, "preco": 7.27}])
        self.assertEqual(rows[1:3], [f"- {MILK} (3): R$ 15,00 [na lista: «{MILK}»]", "- Banana prata (1,215): R$ 7,27"])
        self.assertIn("preco_pago (o valor da linha), quantidade (o número entre parênteses; sem ele, 1), loja e a data da nota", rows[3])
        self.uses(produto=MILK, preco_pago=15, quantidade=3, loja="Mercado Solaris", data=TODAY)
        self.assertEqual(self.paid_items(), [[TODAY, 5.0, "Mercado Solaris", 3]])

    def test_a_nota_com_os_numeros_em_texto(self):
        """A IA às vezes manda «43,00» no lugar de 43: a leitura inteira parava. O desconto não vira um item."""
        rows = self.read_invoice(loja="Mercado Solaris", data=TODAY, total="61,40", itens=[
            {"produto": COFFEE, "quantidade": "2", "preco": "43,00"}, {"produto": "Biscoito", "quantidade": "um", "preco": "R$ 21,40"},
            {"produto": "Desconto", "quantidade": 1, "preco": "-3,00"}])
        self.assertEqual(rows[0], f"Nota de compra (lida pela IA do EconomIA; loja: Mercado Solaris; data: {TODAY}; total: R$ 61,40), 2 itens:")
        self.assertEqual(rows[1:3], [f"- {COFFEE} (2): R$ 43,00 [na lista: «{COFFEE}»]", "- Biscoito: R$ 21,40"])
