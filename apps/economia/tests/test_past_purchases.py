"""As compras já feitas: ver, corrigir, apagar, desfazer a correção e repetir (A lista 26, 70 e 71). Lojas e itens inventados."""
import json
import unittest
from datetime import datetime, timedelta

from page_functions import HAS_NODE, on_screen
from test_charts import read_pdf
from support import Scenario
from services import charts_economia

TODAY = "2026-11-02"
SOAP, RICE = "Sabão Flor 1 kg", "Arroz Vale 5 kg"


def day(n):
    return (datetime(2026, 11, 2) + timedelta(days=n)).strftime("%Y-%m-%d")


class PastPurchases(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY

    def house(self, **kw):
        self.config(**{"lista": [{"produto": SOAP, "compras": [day(-60), day(-30), day(-2)]}, {"produto": RICE, "compras": [day(-2)]}], "correria": True, **kw})
        return self.S.load_config()

    def uses(self, tool, **a):
        return self.S.use_tool(tool, a, "Claude")

    def item(self, n=0):
        return self.S.load_config()["lista"][n]

    def month(self, d):
        return sum(e["total"] for e in self.S.expenses_read()["dias"].get(d) or [])

    def paid(self, name, d, price, store="Mercado Sol", count=1):
        return self.S.store_paid({"data": d, "loja": store, "itens": [{"produto": name, "preco": price, "qtd": count}]})

    def test_as_de_um_item_com_e_sem_o_preco(self):
        cfg = self.house()
        self.paid(SOAP, day(-2), 18.9, count=2)
        self.assertEqual(self.S.of_item(cfg, "sabao flor 1 kg"), [{"dia": day(-2), "quantos": 2, "loja": "Mercado Sol", "preco": 18.9},
                                                                  {"dia": day(-30), "quantos": 1}, {"dia": day(-60), "quantos": 1}])
        self.assertEqual(self.S.last_prices(cfg), {SOAP: {"dia": day(-2), "preco": 18.9, "loja": "Mercado Sol", "lojas": [{"dia": day(-2), "preco": 18.9, "loja": "Mercado Sol"}]}})

    def test_as_de_cada_dia_com_a_loja_dita(self):
        """O item sem preço vai para a única loja do dia; no dia sem loja nenhuma, os itens ficam juntos."""
        cfg = self.house()
        self.paid(SOAP, day(-2), 18.9)
        first, *rest = self.S.trips(cfg)
        self.assertEqual((first["dia"], first["loja"], first["total"], [i["produto"] for i in first["itens"]]), (day(-2), "Mercado Sol", 18.9, [RICE, SOAP]))
        self.assertEqual([(t["dia"], t["loja"], t["total"]) for t in rest], [(day(-30), "", 0), (day(-60), "", 0)])

    def test_duas_lojas_no_mesmo_dia_sao_duas_compras(self):
        cfg = self.house()
        self.paid(SOAP, day(-2), 18.9)
        self.paid(RICE, day(-2), 30, "Atacado Estrela")
        self.assertEqual([(t["loja"], t["total"], len(t["itens"])) for t in self.S.trips(cfg)[:2]], [("Atacado Estrela", 30, 1), ("Mercado Sol", 18.9, 1)])

    def test_o_preco_errado_sai_do_gasto(self):
        self.house()
        self.paid(SOAP, day(-2), 189)
        text = self.uses("corrigir_compra", produto=SOAP, preco_cada=18.9)
        self.assertIn("Corrigi a compra", text)
        self.assertEqual(self.month(day(-2)), 18.9)
        self.assertEqual(self.S.paid_for(SOAP), [[day(-2), 18.9, "Mercado Sol"]])
        self.assertEqual(self.item()["compras"], [day(-60), day(-30), day(-2)])

    def test_numa_nota_o_total_muda_pela_diferenca(self):
        self.house()
        self.S.store_paid({"data": day(-2), "loja": "Mercado Sol", "total": 219, "itens": [{"produto": SOAP, "preco": 189}, {"produto": RICE, "preco": 30}]}, "nota")
        self.uses("corrigir_compra", produto=SOAP, preco_cada=18.9)
        self.assertEqual(self.month(day(-2)), 48.9)
        self.uses("apagar_compra", produto=SOAP)
        self.assertEqual(self.month(day(-2)), 30)
        self.assertEqual(self.S.paid_for(SOAP), [])

    def test_o_dia_errado_muda_a_compra_o_gasto_e_a_reposicao(self):
        self.house(reposicao=[{"id": "aaaa1", "nome": SOAP, "cada": 30, "unidade": "dia", "desde": day(-2)}])
        self.paid(SOAP, day(-2), 18.9)
        self.uses("corrigir_compra", produto=SOAP, data=day(-2), nova_data=day(-5))
        cfg = self.S.load_config()
        self.assertEqual(cfg["lista"][0]["compras"], [day(-60), day(-30), day(-5)])
        self.assertEqual(cfg["reposicao"][0]["desde"], day(-5))
        self.assertEqual((self.month(day(-2)), self.month(day(-5))), (0, 18.9))

    def test_a_compra_que_nao_houve_sai_e_o_item_volta_a_faltar(self):
        self.house(reposicao=[{"id": "aaaa1", "nome": SOAP, "cada": 30, "unidade": "dia", "desde": day(-2)}], opcoes={"listas": True},
                   listas=[{"id": "l1", "nome": "Semanal", "comprados": [self.S.norm(SOAP)]}],
                   lista=[{"produto": SOAP, "compras": [day(-60), day(-30), day(-2)], "listas": ["l1"]}])
        self.uses("apagar_compra", produto=SOAP)
        cfg = self.S.load_config()
        self.assertEqual(cfg["lista"][0]["compras"], [day(-60), day(-30)])
        self.assertEqual(cfg["reposicao"][0]["desde"], day(-30))
        self.assertEqual(cfg["listas"][0]["comprados"], [])

    def test_o_desfazer_devolve_tudo(self):
        self.house(reposicao=[{"id": "aaaa1", "nome": SOAP, "cada": 30, "unidade": "dia", "desde": day(-2)}])
        self.paid(SOAP, day(-2), 18.9)
        before = (self.item(), self.S.load_config()["reposicao"], self.S.expenses_read()["dias"], self.S.paid_for(SOAP))
        out = self.S.purchases_write({"produto": SOAP, "dia": day(-2), "loja": "Mercado Sol", "apagar": True}, "ana")
        self.assertEqual(out["config"]["lista"][0]["compras"], [day(-60), day(-30)])
        self.S.purchases_write({"desfazer": out["id"]}, "ana")
        self.assertEqual((self.item(), self.S.load_config()["reposicao"], self.S.expenses_read()["dias"], self.S.paid_for(SOAP)), before)
        with self.assertRaises(self.S.SearchError):
            self.S.purchases_write({"desfazer": out["id"]}, "ana")

    def test_a_que_nao_existe_e_o_dia_que_nao_chegou(self):
        self.house()
        for bad in ({"produto": SOAP, "dia": day(-3), "apagar": True}, {"produto": "Café", "dia": day(-2), "apagar": True}, {"produto": SOAP, "dia": day(-2)},
                    {"produto": SOAP, "dia": day(-2), "para": {"dia": day(3)}}, {"produto": SOAP, "dia": day(-2), "para": {"preco": -1}}):
            with self.assertRaises(self.S.SearchError, msg=bad):
                self.S.purchases_write(bad, "ana")
        self.assertEqual(self.item()["compras"], [day(-60), day(-30), day(-2)])

    def test_o_item_que_muda_de_nome_leva_os_precos(self):
        self.house()
        self.paid(SOAP, day(-2), 18.9)
        self.uses("mudar_item", produto=SOAP, novo_nome="Sabão Lua 1 kg")
        self.assertEqual(self.S.last_prices(self.S.load_config())["Sabão Lua 1 kg"]["preco"], 18.9)
        self.S.purchases_write({"produto": "Sabão Lua 1 kg", "novo_nome": "Sabão Sol 1 kg"}, "ana")
        self.assertEqual(len(self.S.paid_for("Sabão Sol 1 kg")), 1)

    def test_repetir_poe_o_que_falta(self):
        """O que já está para comprar fica; o do Histórico volta."""
        self.house(lista=[{"produto": SOAP, "compras": [day(-40)], "falta": TODAY}], historico=[{"produto": RICE, "compras": [day(-40)], "saiu": day(-10)}])
        self.assertEqual(self.uses("repetir_compra", data=day(-40)), f"Pus na lista: {RICE}. Já estava: 1.")
        self.assertEqual([i["produto"] for i in self.S.load_config()["lista"]], [SOAP, RICE])
        self.assertIn("já está na lista", self.uses("repetir_compra", data=day(-40)))

    def test_o_relatorio_abre_com_elas(self):
        """Telas do celular 13: o que foi comprado vem antes dos números, na tela e no PDF; escondido, some dos dois."""
        cfg = self.house()
        self.paid(SOAP, day(-2), 18.9)
        d = self.S.charts_data(cfg, {}, TODAY)
        self.assertEqual(charts_economia.to_screen(d)["compras"][0], {"dia": day(-2), "loja": "Mercado Sol", "total": 18.9, "itens": [RICE, SOAP]})
        self.assertEqual(charts_economia.cards_to_show({}, "relatorio")[0], "compras")
        words = self.pdf_words(charts_economia.generate_pdf(d))
        self.assertLess(words.index("Mercado Sol"), words.index("Arroz Vale"))
        self.assertNotIn("Mercado Sol", self.pdf_words(charts_economia.generate_pdf(d, card_list=("numeros",))))

    def pdf_words(self, data):
        return " ".join(str(x) for sheet in read_pdf(data) for x in sheet)

    def test_a_ferramenta_de_ver(self):
        self.house()
        self.assertEqual(len(json.loads(self.uses("compras", produto="sabao"))["compras"]), 3)
        self.assertEqual([t["dia"] for t in json.loads(self.uses("compras", desde=day(-30)))["compras"]], [day(-2), day(-30)])


@unittest.skipUnless(HAS_NODE, "sem o Node para rodar a página")
class AnotherDay(Scenario):
    """O Foi outro dia (A lista 69): a tela e o servidor anotam a mesma compra."""

    def house(self, last):
        today = self.S.today_br()
        return {"lista": [{"produto": SOAP, "compras": [self.ago(60), self.ago(last)], "listas": ["l1"], "qtd": 2}], "opcoes": {"listas": True}, "listas": [{"id": "l1", "nome": "Semanal", "comprados": []}],
                "reposicao": [{"id": "aaaa1", "nome": SOAP, "cada": 30, "unidade": "dia", "desde": self.ago(last)}], "correria": True}, today

    def ago(self, n):
        return (datetime.strptime(self.S.today_br(), "%Y-%m-%d") - timedelta(days=n)).strftime("%Y-%m-%d")

    def both(self, last, bought):
        cfg, _ = self.house(last)
        run = f"(function(){{ purchaseToday([state.lista[0]], state.listas[0], '{self.ago(bought)}'); return [state.lista[0].compras, state.lista[0].levou, state.listas[0].comprados, state.reposicao[0].desde]; }})()"
        page = on_screen({"cfg": cfg, "run": run})[0]
        self.config(**cfg)
        self.S.use_tool("comprei", {"produto": SOAP, "data": self.ago(bought)}, "Claude")
        now = self.S.load_config()
        self.assertEqual(page, [now["lista"][0]["compras"], now["lista"][0]["levou"], now["listas"][0]["comprados"], now["reposicao"][0]["desde"]])
        return page

    def test_a_de_sexta_conta_de_sexta(self):
        page = self.both(30, 2)
        self.assertEqual((page[0][-1], page[2], page[3]), (self.ago(2), [self.S.norm(SOAP)], self.ago(2)))

    def test_a_de_antes_da_ultima_so_guarda_o_dia(self):
        """A Reposição não volta no tempo, e a lista de agora fica como está."""
        page = self.both(5, 20)
        self.assertEqual((page[0], page[2], page[3]), ([self.ago(60), self.ago(20), self.ago(5)], [], self.ago(5)))


if __name__ == "__main__":
    unittest.main()
