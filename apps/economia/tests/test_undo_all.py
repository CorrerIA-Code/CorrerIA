"""Nada some sem volta: o X ao lado do preço e o X do Histórico têm o Desfazer. Casa inventada."""
import unittest

from page_functions import HAS_NODE, on_screen
from test_api_routes import RouteList

RICE, COFFEE = "Arroz Sol 5 kg", "Café Lume"


class ClearedPrices(RouteList):
    def prices(self):
        S = self.S
        return S.read_json(S.OFFERS), S.read_json(S.loose.SIMILAR, {}), S.read_json(S.SIMILAR_FILE, {})

    def setUp(self):
        super().setUp()
        S = self.S
        self.offers({"versao": 2, "categorias": [], "lista": [{"produto": RICE, "precos": {"sol": 20}}, {"produto": COFFEE, "precos": {"sol": 15}}],
                     "relatorio": {"sem_preco": [RICE, "Sal"], "sugestoes": {RICE: "Arroz"}}})
        S.write_json(S.loose.SIMILAR, {"arroz sol 5 kg": ["Mercado Sol"], "sal": ["Mercado Lua"]})
        S.write_json(S.SIMILAR_FILE, {"arroz sol 5 kg": {"itens": [1]}})

    def asks_clear(self, **body):
        return self.asks("POST", "/api/limpar-preco", body)

    def test_o_desfazer_traz_os_precos_de_volta(self):
        before = self.prices()
        st, r = self.asks_clear(produto=RICE)
        self.assertEqual(st, 200)
        now, similar, saved = self.prices()
        self.assertEqual(([i["produto"] for i in now["lista"]], now["relatorio"], similar, saved), ([COFFEE], {"sem_preco": ["Sal"], "sugestoes": {}}, {"sal": ["Mercado Lua"]}, {}))
        self.assertEqual(self.asks_clear(desfazer=r["id"]), (200, {"ok": True}))
        back = self.prices()
        self.assertEqual(sorted(i["produto"] for i in back[0]["lista"]), sorted(i["produto"] for i in before[0]["lista"]))
        self.assertEqual((sorted(back[0]["relatorio"]["sem_preco"]), back[0]["relatorio"]["sugestoes"], back[1], back[2]), (sorted([RICE, "Sal"]), {RICE: "Arroz"}, before[1], before[2]))
        self.assertEqual(self.asks_clear(desfazer=r["id"])[0], 400)

    def test_a_busca_nova_fica(self):
        r = self.asks_clear(produto=RICE)[1]
        found = self.S.read_json(self.S.OFFERS)
        found["lista"].append({"produto": RICE, "precos": {"sol": 18}})
        self.S.write_json(self.S.OFFERS, found)
        self.asks_clear(desfazer=r["id"])
        self.assertEqual([i["precos"] for i in self.prices()[0]["lista"] if i["produto"] == RICE], [{"sol": 18}])


@unittest.skipUnless(HAS_NODE, "sem o Node")
class OnScreen(unittest.TestCase):
    def test_na_tela_os_precos_e_a_escolha_voltam(self):
        house = {"cfg": {"lista": [{"produto": RICE, "escolha": {"rede": "sol", "q": None, "obs": ""}}]},
                 "of": {"versao": 2, "categorias": [], "lista": [{"produto": RICE, "precos": {"sol": 20}}], "relatorio": {"sem_preco": [], "sugestoes": {RICE: "Arroz"}}},
                 "similar": {"arroz sol 5 kg": ["Mercado Sol"]}}
        run = """(function(){
          var photo = function(){ return [D.lista.length, !!state.lista[0].escolha, Object.keys(D.relatorio.sugestoes).length]; }, back = takesPrices('Arroz Sol 5 kg'), gone = photo();
          back(); return [gone, photo()];
        })()"""
        self.assertEqual(on_screen({**house, "run": run})[0], [[0, False, 0], [1, True, 1]])

    def test_o_x_do_historico_tem_o_desfazer(self):
        """As compras de um ano voltam com ele."""
        run = """(function(){
          var photo = JSON.stringify(state.historico);
          changeList(function(){ state.historico.splice(0, 1); return 'saiu'; });
          var gone = state.historico.length, v = JSON.parse(SELL_UNDO);
          Object.keys(v).forEach(function(k){ state[k] = state[k] === undefined ? v[k] : mergeThree(SELL_AFTER[k], v[k], backup(state[k]), k); });
          return [gone, JSON.stringify(state.historico) === photo];
        })()"""
        self.assertEqual(on_screen({"cfg": {"historico": [{"produto": "Sabão", "compras": ["2026-01-02", "2026-06-02"]}]}, "run": run})[0], [0, True])


if __name__ == "__main__":
    unittest.main()
