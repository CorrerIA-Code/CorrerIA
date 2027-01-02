"""Onde dá para economizar: as trocas da lista inteira, com as regras do Similares, e o total da tela com as marcadas. Casa e produtos inventados."""
import json
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario, category

COFFEE, PILL, MILK, RICE = "Café Vale 500 g", "Losartana 50 mg 30 comprimidos", "Leite sem lactose Sol 1 L", "Arroz Lua 5 kg"


def similar(name, price, size=0.5, unit="kg", store="sol"):
    return {"rede": store, "nome": name, "preco": price, "quantidade": size, "unidade": unit}


class Swaps(Scenario):
    def house(self, coffee=None, similars=None, **kw):
        self.config(**{"lista": [{"produto": COFFEE, **(coffee or {})}, {"produto": PILL}, {"produto": MILK}, {"produto": RICE}], "categorias": ["mercados", "farmacias"], "correria": True, **kw})
        def entry(name, price, size, unit, near=(), store="sol"):
            return {"produto": name, "base": {"quantidade": size, "unidade": unit}, "precos": {store: price}, "similares": list(near)}
        self.offers({"versao": 2, "gerado_em": self.S.dates.now(), "categorias": [category("mercados", [("sol", "Mercado Sol", 0.8)]), category("farmacias", [("farm", "Farmácia Lua", 0.5)])], "lista": [
            entry(COFFEE, 24.9, 0.5, "kg", [similar("Café Lume 500 g", 17.5), similar("Café Flor 500 g", 19), similar("Café Lume 250 g", 6, 0.25)] if similars is None else similars),
            entry(PILL, 30, 30, "un", [similar("Losartana Rex 50 mg 30 comprimidos", 9, 30, "un", "farm")], "farm"),
            entry(MILK, 8, 1, "L", [similar("Leite Sol 1 L", 4, 1, "L")]), entry(RICE, 30, 5, "kg")]})

    def best(self):
        return self.S.best_swaps(self.S.load_config(), self.S.tastes.without_disliked(self.S.read_json(self.S.OFFERS, {})))

    def test_a_que_mais_vale_e_o_que_fica_de_fora(self):
        self.house()
        found = self.best()
        self.assertEqual([(s["item"], s["por"], s["menos"]) for s in found["trocas"]], [(COFFEE, "Café Lume 500 g", 7.4)], "o remédio, o sem lactose e o pacote pela metade não entram")
        self.assertEqual(found["faltam"], [RICE])
        self.S.tastes.home_tastes = lambda *a, **k: {"amados": [{"nome": "Café Vale", "tipo": "produto"}], "odiados": []}
        self.assertEqual(self.best()["trocas"], [], "o que a casa ama fica")

    def test_a_rota_da_tela(self):
        self.house()
        self.assertEqual(self.S.house_routes.READS["/api/trocas"]({}, ""), self.best())

    def test_trocar_e_recusar_pela_ia(self):
        self.house()
        self.assertIn(f"{COFFEE} por Café Lume 500 g, no Mercado Sol: R$ 17,50, R$ 7,40 a menos", self.S.use_tool("trocas", {}, "Claude"))
        self.S.use_tool("trocar", {"produto": COFFEE, "recusar": True}, "Claude")
        self.assertEqual(self.best()["trocas"][0]["por"], "Café Flor 500 g", "a recusada não volta; vale a próxima")
        self.S.use_tool("trocar", {"produto": COFFEE}, "Claude")
        item = self.S.load_config()["lista"][0]
        self.assertEqual((item["escolha"], item["trocas_nao"]), ({"rede": "sol", "q": 0.5, "obs": "Café Flor 500 g", "sim": True}, ["Café Lume 500 g"]))
        self.assertEqual(self.best()["trocas"], [], "com uma escolha, o item já foi decidido")

    def test_a_busca_pedida_traz_os_similares(self):
        self.house()
        self.assertEqual(self.S.barcodes.wants_similar(self.S.load_config()), set())
        self.S.swaps.ask_similars([RICE])
        self.assertEqual(self.S.barcodes.wants_similar(self.S.load_config()), {"arroz lua 5 kg"})
        self.S.swaps.state.SIMILARS_ASKED.clear()

    def test_quem_nao_pode_comer(self):
        self.house(similars=[similar("Café com leite Lume 500 g", 10)], comida=[{"nome": "Davi", "nao_pode": ["leite"]}])
        self.S.food_rules.people = lambda cfg: [{"nome": "Davi", "nao_pode": ["leite"], "evita": [], "outras": []}]
        self.assertEqual(self.best()["trocas"], [])

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_o_total_da_tela_com_as_marcadas(self):
        self.house({"trocas_nao": ["Café Sol 500 g"]})
        cfg, of = self.S.load_config(), self.S.tastes.without_disliked(self.S.read_json(self.S.OFFERS, {}))
        run = "[totalWith([]), totalWith(%s), state.lista[0].escolha || null, state.lista[0].trocas_nao, normalizes({historico:[{produto:'X', trocas_nao:['Y']}]}).historico[0].trocas_nao]" % json.dumps(self.best()["trocas"])
        before, after, choice, refused, kept = on_screen({"cfg": cfg, "of": of, "run": run})[0]
        self.assertEqual((round(before - after, 2), choice, refused, kept), (7.4, None, ["Café Sol 500 g"], ["Y"]), "a conta não deixa a troca no item")


if __name__ == "__main__":
    unittest.main()
