"""Cada compra conta uma vez, pelo que custou de verdade: o preço pago com a quantidade e com a loja, a nota e o que a pessoa disse, o pedido que chegou e ficou
sem resposta, e a compra feita sem sinal que chega no dia seguinte. Casa inventada."""
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario
from test_sync import SyncBase

TODAY, YESTERDAY = "2026-11-02", "2026-11-01"
COFFEE, MILK, RICE = "Café Lume 500 g", "Leite Aurora", "Arroz Sol 5 kg"
LEGAL_NAME = "SUPERMERCADO AURORA LTDA"


class House(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY

    def pays(self, *items, source="compra", store="Mercado Sol", day=TODAY, **more):
        from services import spending
        return spending.store_paid({"data": day, "loja": store, "itens": [{"produto": n, "preco": p, "qtd": q} for n, p, q in items], **more}, source)["id"]

    def month(self):
        """O gasto do mês no gráfico: {loja: total}."""
        from services import charts_economia, spending
        now = charts_economia.expense(spending.expenses_read(TODAY), TODAY)["meses"][-1]
        return {**now["lojas"], **({"": now["outras"]} if now["outras"] else {})}

    def paid(self):
        return self.S.read_json(self.S.PAID_ALL, {})


class HowMany(House):
    def test_doze_leites_a_um_real_a_mais_sao_doze_reais(self):
        from services import charts_economia, year_economia
        self.pays((MILK, 6, 12))
        self.pays((COFFEE, 21, 1))
        self.assertEqual(self.paid(), {"leite aurora": [[TODAY, 6.0, "Mercado Sol", 12]], "cafe lume 500 g": [[TODAY, 21.0, "Mercado Sol"]]})
        days = {"leite aurora": {"nome": MILK, "dias": {TODAY: [5, "Mercado Lua", 7]}}, "cafe lume 500 g": {"nome": COFFEE, "dias": {TODAY: [20, "Mercado Lua", 22]}}}
        comps = charts_economia.comparisons(self.paid(), days)
        self.assertEqual((charts_economia.paid_above(comps, TODAY)["acima"], charts_economia.economia(comps, TODAY)["v90"]), (13, 13))
        self.assertIn("R$ 13 a menos", str(year_economia.of_home({"dias": {}}, self.paid(), days, 2026, TODAY, money=True)["dinheiro"][0]).replace("\xa0", " "))

    def test_o_que_foi_guardado_antes_vale_uma_unidade(self):
        from services import charts_economia
        days = {"cafe": {"nome": "Café", "dias": {TODAY: [20, "Mercado Lua", 22]}}}
        self.assertEqual([c["n"] for c in charts_economia.comparisons({"cafe": [[TODAY, 21.0, "Mercado Sol"], [TODAY, 21.0]]}, days)], [1, 1])

    def test_a_ia_e_a_nota_guardam_quantos(self):
        self.config(lista=[{"produto": MILK}, {"produto": COFFEE}], correria=True, baixou_aviso=True)
        self.S.use_tool("comprei", {"produto": MILK, "preco_cada": 6, "quantidade": 12, "loja": "Mercado Sol"}, "CorrerIA")
        self.S.invoice_bought({"data": TODAY, "loja": "Mercado Lua", "itens": [{"produto": COFFEE, "valor": 42, "qtd": 2}]})
        self.assertEqual(self.paid(), {"leite aurora": [[TODAY, 6.0, "Mercado Sol", 12]], "cafe lume 500 g": [[TODAY, 21.0, "Mercado Lua", 2]]})


class TwoStores(House):
    def test_o_mesmo_item_em_duas_lojas_no_mesmo_dia(self):
        """São duas compras, e as duas ficam; a mesma loja outra vez é a correção do preço."""
        self.pays((COFFEE, 28, 1), store="Mercado Lua")
        undo = self.pays((COFFEE, 20, 1))
        self.assertEqual(self.paid(), {"cafe lume 500 g": [[TODAY, 20.0, "Mercado Sol"], [TODAY, 28.0, "Mercado Lua"]]})
        self.pays((COFFEE, 19, 1))
        self.assertEqual([x[1] for x in self.paid()["cafe lume 500 g"]], [19.0, 28.0])
        from services import spending
        spending.paid_undo(undo)
        self.assertEqual([x[1] for x in self.paid()["cafe lume 500 g"]], [19.0, 28.0], "o que entrou depois fica")


class SaidAndRead(House):
    """A compra dita pela pessoa e a mesma compra lida na nota."""
    BOTH = ((COFFEE, 20, 1), (MILK, 6, 2), (RICE, 29.4, 1))

    def test_a_razao_social_da_nota(self):
        self.pays(*self.BOTH, total=61.4)
        self.pays(*self.BOTH, source="nota", store=LEGAL_NAME, total=61.4)
        self.assertEqual(self.month(), {"Mercado Sol": 61.4}, "uma compra só, na loja como a casa a chama")
        self.pays((COFFEE, 20, 1), source="nota", store=LEGAL_NAME, total=33, day=YESTERDAY)
        self.assertEqual(self.month(), {"Mercado Sol": 94.4}, "a razão social fica sabida")
        self.assertEqual({x[2] for x in self.paid()["cafe lume 500 g"]}, {"Mercado Sol"})

    def test_a_nota_antes_e_o_terminar_depois(self):
        self.pays(*self.BOTH, source="nota", store=LEGAL_NAME, total=61.4)
        self.pays(*self.BOTH, total=61.4)
        self.assertEqual(self.month(), {"Mercado Sol": 61.4})

    def test_um_item_dito_sem_a_loja(self):
        from services import spending
        self.pays((COFFEE, 18.9, 1), store="")
        undo = self.pays((COFFEE, 18.9, 1), source="nota", store="Mercado Sol", total=18.9)
        self.assertEqual(self.month(), {"Mercado Sol": 18.9})
        self.assertEqual(self.paid(), {"cafe lume 500 g": [[TODAY, 18.9, "Mercado Sol"]]})
        spending.paid_undo(undo)
        self.assertEqual((self.month(), self.paid()), ({"": 18.9}, {"cafe lume 500 g": [[TODAY, 18.9, ""]]}), "desfeita a nota, volta o que a pessoa disse")

    def test_o_item_dito_depois_da_nota_sem_a_loja(self):
        self.pays(*self.BOTH, source="nota", store="Mercado Sol", total=61.4)
        self.pays((COFFEE, 20, 1), store="")
        self.assertEqual(self.month(), {"Mercado Sol": 61.4})

    def test_duas_compras_de_verdade_continuam_duas(self):
        self.pays((COFFEE, 20, 1), store="Mercado Lua")
        self.pays((COFFEE, 21, 1), (MILK, 6, 1), source="nota", store=LEGAL_NAME, total=27)
        self.assertEqual(self.month(), {LEGAL_NAME: 27, "Mercado Lua": 20})


class SentTwice(House):
    def test_o_pedido_que_chegou_e_ficou_sem_resposta(self):
        first = self.pays((COFFEE, 20, 1), (MILK, 6, 1), total=26, k="abcdefgh1")
        self.assertEqual(self.pays((COFFEE, 20, 1), (MILK, 6, 1), total=26, k="abcdefgh1"), first)
        self.assertEqual(self.month(), {"Mercado Sol": 26})
        self.pays((COFFEE, 20, 1), (MILK, 6, 1), total=26, k="abcdefgh2")
        self.assertEqual(self.month(), {"Mercado Sol": 52}, "outro pedido é outra compra")

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_a_tela_manda_o_mesmo_carimbo(self):
        """A resposta que se perdeu: o pedido vai para a fila e volta com o mesmo carimbo; a fila de uma versão de antes também vai."""
        run = """(async function(){
          var kept = {}, asked = [], works = false;
          setMODE('addon'); localStorage = {getItem:function(k){ return kept[k] || null; }, setItem:function(k, v){ kept[k] = v; }, removeItem:function(k){ delete kept[k]; }};
          fetch = function(route, o){ asked.push([route, JSON.parse(o.body)]); return works ? Promise.resolve({ok:true, json:function(){ return Promise.resolve({ok:true, id:'x'}); }}) : Promise.reject(new TypeError()); };
          var rest = function(){ return new Promise(function(r){ var n = 40; (function turn(){ n-- ? Promise.resolve().then(turn) : r(); })(); }); };
          var f = await storePaid({loja:'Mercado Sol', itens:[]}), waiting = PAID_QUEUE.all().length;
          works = true; PAID_QUEUE.go(); await rest();
          kept[KEY_PAID] = JSON.stringify([{k:'antigo12', corpo:{loja:'Mercado Lua'}}]); PAID_QUEUE.go(); await rest();
          kept['ofertas-bairro:inventario-por-avisar'] = JSON.stringify([{rota:'comprado', corpo:{nome:'Sabonete', k:'antigo34'}}]); INV_QUEUE.go(); await rest();
          return {iguais: asked[0][1].k === asked[1][1].k && asked[0][1].k === f.k, espera: waiting, depois: PAID_QUEUE.all().length, antigos: asked.slice(2).map(function(x){ return [x[0], x[1].k]; })};
        })()"""
        self.assertEqual(on_screen({"cfg": {}, "run": run})[0],
                         {"iguais": True, "espera": 1, "depois": 0, "antigos": [["api/pago", "antigo12"], ["api/reposicao/comprado", "antigo34"]]})


class ArrivesLater(SyncBase):
    def test_a_compra_de_ontem_que_chega_hoje(self):
        """Feita sem sinal à noite, ela conclui o item no Home Assistant no dia seguinte; a compra antiga de um item que voltou para lá, não."""
        S = self.S
        S.today_br = lambda: TODAY
        self.config(sync=self.sync(), lista=[{"produto": "Pão francês", "compras": ["2026-10-20"]}])
        S.sync_list()
        self.assertIn(("Pão francês", "needs_action"), self.in_ha())
        cfg = S.load_config()
        next(i for i in cfg["lista"] if i["produto"] == "Pão francês")["compras"].append(YESTERDAY)
        S.write_config(cfg)
        S.sync_list()
        self.assertIn(("Pão francês", "completed"), self.in_ha())


if __name__ == "__main__":
    unittest.main()
