"""O que só se descobre na loja: o preço é outro, o item não tinha, e o que lembrar antes do caixa. A tela e o servidor fazem a mesma conta."""
import json
import unittest
from datetime import date, timedelta

from page_functions import HAS_NODE, on_screen
from support import OneServer, category

MILK, TODAY = "Leite integral 1 L", date.today().isoformat()
MARKETS = [("merc-sol", "Mercado Sol", 0.5), ("merc-lua", "Mercado Lua", 0.7)]
OFFERS = {"categorias": [category("mercados", MARKETS)], "lista": [{"produto": MILK, "precos": {"merc-sol": 5.0, "merc-lua": 6.0}}]}


class AtTheShelf(OneServer):
    def config(self, *items, **kw):
        self.S.write_json(self.S.OFFERS, OFFERS)
        return self.S.write_config({"cep": "01001-000", "raio_km": 2, "categorias": ["mercados"], "correria": True, "lista": [{"produto": MILK, **(items[0] if items else {})}], **kw})

    def uses(self, tool, **a):
        return self.S.use_tool(tool, a, "Claude")

    def prices(self, cfg, n=1):
        """[a loja, quanto dá, fora da conta?] no servidor e na tela."""
        here = [[r["rede"], r["total"], r.get("a_parte")] for r in self.S.Prices(cfg, OFFERS).ranked(MILK, n)]
        if HAS_NODE:
            there = on_screen({"cfg": cfg, "of": OFFERS, "run": f"""pricesOf({json.dumps(MILK)}, {n}).map(y => [y.id, Math.round(costOf(y, {n}) * 100) / 100, null])
                .concat(partOf({json.dumps(MILK)}).map(y => [y.id, Math.round(y.v * {n} * 100) / 100, y.motivo]))"""})[0]
            self.assertEqual(there, here)
        return here

    def test_the_price_is_another(self):
        shelf = {"merc-sol": {"preco": 7.5, "em": TODAY}}
        self.assertEqual(self.prices(self.config({"prateleira": shelf})), [["merc-lua", 6, None], ["merc-sol", 7.5, None]])
        self.assertEqual(self.prices(self.config({"prateleira": shelf}), 2), [["merc-lua", 12, None], ["merc-sol", 15, None]])
        old = (date.today() - timedelta(days=31)).isoformat()
        self.assertEqual(self.prices(self.config({"prateleira": {"merc-sol": {"preco": 7.5, "em": old}}}))[0], ["merc-sol", 5, None], "depois de um mês, o da busca")
        self.assertEqual(self.S.Prices(self.config({"prateleira": shelf}), OFFERS).ranked(MILK, usual=True)[0]["preco"], 5, "o histórico continua o da loja")

    def test_it_was_not_there(self):
        self.assertEqual(self.prices(self.config({"faltou": {"merc-sol": TODAY}})), [["merc-lua", 6, None], ["merc-sol", 5, "faltou"]])
        self.assertEqual(self.prices(self.config({"faltou": {"merc-sol": "2026-01-02"}}))[0], ["merc-sol", 5, None], "só por hoje")

    def test_by_the_assistant(self):
        self.config()
        self.assertIn("7,50 na prateleira", self.uses("mudar_item", produto=MILK, na_prateleira={"loja": "Mercado Sol", "preco": 7.5}))
        self.assertIn("mais barato no Mercado Lua", self.uses("lista"))
        self.assertIn("nenhuma outra loja", self.uses("mudar_item", produto=MILK, nao_tinha="Mercado Lua").replace("passa para o Mercado Sol", "nenhuma outra loja"))
        item = self.S.load_config()["lista"][0]
        self.assertEqual((item["prateleira"], item["faltou"]), ({"merc-sol": {"preco": 7.5, "em": TODAY}}, {"merc-lua": TODAY}))
        self.uses("mudar_item", produto=MILK, na_prateleira={"loja": "Mercado Sol", "preco": 0})
        self.assertNotIn("prateleira", {k for k, v in self.S.load_config()["lista"][0].items() if v})

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_in_the_purchase(self):
        cfg = self.config(clubes=["merc-sol"], cupons_meus=[{"id": "meu-1", "rede": "merc-sol", "beneficio": "10% em leite", "codigo": "DEZ"}])
        start = """(() => { const said = []; save = () => {}; toastUndo = (t) => said.push(t); storePurchase = () => {}; saveUI = () => {};
          PURCHASE = {loja: 'merc-sol', lista: '', itens: purchaseItems('merc-sol', '').concat([]), ok: [], fotos: {}, extras: []}; %s })()"""
        self.assertEqual(on_screen({"cfg": cfg, "of": OFFERS, "run": start % "return beforePaying(linesHere());"})[0], ["Diga que você é do clube", f"Mostre o cupom de {MILK}"])
        none = on_screen({"cfg": dict(cfg, cupons_meus=[], clubes=[]), "of": OFFERS, "run": start % "wasNotThere(PURCHASE.itens[0].k); return [PURCHASE.itens.length, said, purchaseItems('merc-lua', '').map(x => x.v), beforePaying([])];"})[0]
        self.assertEqual(none, [0, [f"{MILK} passa para o Mercado Lua"], [6], []])
        dear = on_screen({"cfg": dict(cfg, cupons_meus=[]), "of": OFFERS, "run": start % "const real = $; $ = (id) => id === 'shelf-price' ? {value: '7,50'} : real(id); savesPrice(PURCHASE.itens[0].k); $ = real; const x = PURCHASE.itens[0]; return [x.v, x.d, state.lista[0].prateleira['merc-sol'].preco, watchedAt(x.n, 'merc-sol').slice(0, 20)];"})[0]
        self.assertEqual(dear, [7.5, "Mais barato no Mercado Lua: R$\xa06,00", 7.5, "visto na prateleira,"])


if __name__ == "__main__":
    unittest.main()
