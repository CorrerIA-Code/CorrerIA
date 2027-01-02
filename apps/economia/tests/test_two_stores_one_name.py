"""Duas lojas de mesmo nome, ou de nome parecido: a ferramenta diz o tipo, e a tela grava na certa. Casa inventada."""
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario, category


def house(**kinds):
    return {"versao": 2, "categorias": [category(c, rows) for c, rows in kinds.items()], "lista": []}


class TwoKinds(Scenario):
    """A mesma loja no bairro e na internet: a ferramenta diz o tipo e aceita o tipo."""
    def setUp(self):
        super().setUp()
        self.of = house(mercados=[("merc-mercado-sol", "Mercado Sol", 1.0)], online=[("onli-mercado-sol", "Mercado Sol", None)])
        self.net = {"lojas": {}, "categorias": ["mercados", "online"]}

    def test_it_says_the_kind_and_takes_it(self):
        S, cfg = self.S, self.net
        for call in (lambda **k: S._tool_change_store(dict(loja="Mercado Sol", acompanhar=False, **k), cfg, self.of), lambda **k: S._tool_club(dict(loja="Mercado Sol", ligado=True, **k), cfg, self.of),
                     lambda **k: S._tool_discount(dict(loja="Mercado Sol", pct=5, **k), cfg, self.of)):
            with self.assertRaisesRegex(S.ToolError, r"Mercado Sol \(do bairro\), Mercado Sol \(online\)\..*categoria"):
                call()
            self.assertIn("Mercado Sol (online)", call(categoria="online")[0])
        self.assertEqual((cfg["lojas"]["ignorar"], cfg["clubes"], list(cfg["descontos"])), (["onli-mercado-sol"], ["onli-mercado-sol"], ["onli-mercado-sol"]))
        self.assertIn("Mercado Sol (do bairro): inativa", S._tool_change_store({"loja": "Mercado Sol (do bairro)", "acompanhar": False}, cfg, self.of)[0])

    def test_one_store_has_no_kind_beside_it(self):
        text, _ = self.S._tool_change_store({"loja": "sol", "acompanhar": False}, self.net, house(mercados=[("merc-mercado-sol", "Mercado Sol", 1.0)]))
        self.assertTrue(text.startswith("Mercado Sol: inativa"))


@unittest.skipUnless(HAS_NODE, "sem o Node")
class OnTheScreen(unittest.TestCase):
    def test_the_site_goes_to_the_right_store(self):
        of = house(mercados=[("merc-mercado-sol", "Mercado Sol", 1.0), ("merc-extra", "Extra", 1.0)])
        cfg = {"lojas": {"adicionar": [{"nome": "Mercado Sol Atacado", "categoria": "mercados", "site": "https://atacado.exemplo"},
                                       {"nome": "Extra Centro, Rua A", "categoria": "mercados", "site": "https://extra.exemplo"}]}}
        run = ("(() => { const opened = [siteManual('Mercado Sol'), siteManual('Extra')].map((a) => a && a.site || ''); saveSite('merc-mercado-sol', 'mercados', 'https://sol.exemplo');"
               " return [opened, state.lojas.adicionar.map((a) => a.nome + ' ' + a.site), siteManual('Mercado Sol').site]; })()")
        self.assertEqual(on_screen({"cfg": cfg, "of": of, "run": run})[0], [["", "https://extra.exemplo"], [
            "Mercado Sol Atacado https://atacado.exemplo", "Extra Centro, Rua A https://extra.exemplo", "Mercado Sol https://sol.exemplo"], "https://sol.exemplo"])

    def test_a_new_password_does_not_mark_the_store_again(self):
        run = """((had) => { const taps = {}, real = $; $ = (id) => ({value: '123', addEventListener: (_, f) => { taps[id] = f; }, closest: () => null});
          inHA = () => true; keyIn = () => 'senha'; forgetTyped = kept = putInteg = () => {}; saveInteg = (st, name, body, done) => done({tem_senha: true});
          INTEG = had; state.online.marketplaces = ['amazon'];
          const marked = []; markInStores = (ids) => marked.push(...ids);
          enableStore('zz', () => {}, 'shopee', 'app_id', '', '', () => {}); taps['zz-save'](); $ = real; return marked; })(%s)"""
        before = ("{shopee: {app_id: '1', tem_senha: true}}", "{shopee: {app_id: '', tem_senha: false}}", "{}")
        self.assertEqual(on_screen(*({"cfg": {}, "run": run % had} for had in before)), [[], ["shopee"], ["shopee"]])

    def test_the_coupon_of_a_store_no_search_brought(self):
        self.assertEqual(on_screen({"cfg": {}, "run": "nameOfStoreId('merc-supermercado-mar-do-norte')"}), ["Supermercado Mar do Norte"])


if __name__ == "__main__":
    unittest.main()
