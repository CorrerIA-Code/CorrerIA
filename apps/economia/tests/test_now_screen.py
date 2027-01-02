"""O Agora: o cupom diz quanto a lista dá em cada loja e de quando são os preços; no computador, a lista por loja, o campo de montar a lista e a seleção com o
Shift; as Oportunidades abrem só os itens delas (Telas celular 1, 9 e 17; Telas computador 1, 2, 3, 7, 8 e 12; As outras telas 11 e 21). Casa inventada."""
import os
import re
import unittest

from page_functions import HAS_NODE, WRITTEN, on_screen
from support import category

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
SOAP, COFFEE, TRUFFLE = "Sabão em pó 1 kg", "Café 500 g", "Trufa negra"


def offers():
    market = category("mercados", [("sol", "Mercado Sol", 1), ("lua", "Mercado Lua", 2)])
    market["ofertas"] = []
    comparisons = [{"produto": SOAP, "precos": {"sol": 20, "lua": 10}}, {"produto": COFFEE, "precos": {"sol": 15, "lua": 25}}]
    return {"gerado_em": "2026-11-02T10:52:00+00:00", "categorias": [market], "lista": comparisons}


def read(path):
    with open(os.path.join(WEB, path), encoding="utf-8") as f:
        return f.read()


@unittest.skipUnless(HAS_NODE, "sem o Node")
class Now(unittest.TestCase):
    def run_it(self, run, items=(SOAP, COFFEE), **cfg):
        return on_screen({"cfg": {"cep": "01001-000", "categorias": ["mercados"], "lista": [{"produto": i} for i in items], **cfg}, "of": offers(), "run": run})[0]

    def test_o_cupom_diz_cada_loja_e_o_total(self):
        stores, total, without = self.run_it("(() => { var c = computeRoute(true), pl = c.rec.pl; return [couponStores(pl), pl.total, c.semPreco.length]; })()", (SOAP, COFFEE, TRUFFLE))
        self.assertEqual(round(sum(s[1] for s in stores), 2), total)
        self.assertTrue(all(s[0].startswith("Mercado") for s in stores), stores)
        self.assertEqual(without, 1)

    def test_de_quando_sao_os_precos(self):
        def said(ago):
            return self.run_it(f"(() => {{ D.gerado_em = new Date(Date.now() - {ago} * 864e5).toISOString(); return pricesFrom(); }})()")
        self.assertRegex(said(0), r"^Preços de hoje, \d{1,2}h\d\d$")
        self.assertEqual(said(1), "Preços de ontem")
        self.assertRegex(said(3), r"^Preços de \d\d/\d\d, há 3 dias$")

    def test_a_lista_por_loja_marca_o_mais_barato_e_soma_cada_uma(self):
        cols, best = self.run_it("(() => { var t = storeTable(state.lista.map(it => ({it:it}))); return [t.cols.map(c => [c.name, c.n, c.total]), t.rows.map(r => r.best)]; })()", (SOAP, COFFEE, TRUFFLE))
        self.assertEqual(cols, [["Mercado Lua", 2, 35], ["Mercado Sol", 2, 35]])
        self.assertEqual(best, ["lua", "sol", ""])

    def test_o_por_loja_so_existe_no_computador(self):
        self.assertEqual(self.run_it("(() => { window.matchMedia = q => ({matches:false}); var phone = seesByStore('lojas', 3); window.matchMedia = q => ({matches:true}); return [phone, seesByStore('lojas', 3), seesByStore('lojas', 1)]; })()"),
                         [False, True, False])

    def test_o_campo_do_alto_le_varios_itens_e_a_quantidade(self):
        said = self.run_it("['detergente, 2 esponjas', 'arroz e feijão', '1,5 kg de batata; leite', 'Café 500 g'].map(readQuick)")
        self.assertEqual(said[0], [{"name": "Detergente", "much": ""}, {"name": "Esponjas", "much": "2"}])
        self.assertEqual(said[1], [{"name": "Arroz e feijão", "much": ""}])
        self.assertEqual([x["much"] for x in said[2]], ["1,5 kg", ""])
        self.assertEqual(said[3], [{"name": "Café 500 g", "much": ""}])

    def test_o_campo_do_alto_poe_o_novo_e_diz_o_que_ja_estava(self):
        done, items = self.run_it(f"(() => {{ var d = putQuick('{SOAP}, 3 detergente'); return [d, state.lista.map(i => [i.produto, i.qtd || 1])]; }})()")
        self.assertEqual(done, {"entered": ["Detergente"], "there": [SOAP]})
        self.assertEqual(items[-1], ["Detergente", 3])
        self.assertEqual(len(items), 3)

    def test_o_shift_marca_tudo_entre_os_dois(self):
        marked = self.run_it("""(() => { var keys = ['a','b','c','d','e'], on = () => Object.keys(SELL.sel).sort().join(''), out = []; setSELL({sel:{}});
            markSel(keys, 'b', false); markSel(keys, 'd', true); out.push(on()); markSel(keys, 'c', false); out.push(on());
            markSel(keys, 'e', true); out.push(on()); markSel(keys, 'a', false); out.push(on()); return out; })()""")
        self.assertEqual(marked, ["bcd", "bd", "b", "ab"])

    def test_as_oportunidades_abrem_so_os_itens_delas(self):
        seen = self.run_it(f"""(() => {{ var rows = () => state.lista.map(it => ({{it:it}})); showOnly('acabando', ['{COFFEE}']);
            var one = keepOnly(rows()).map(x => x.it.produto), open = RES_OPEN[norm('{COFFEE}')]; showAllItems(); return [one, open, keepOnly(rows()).length]; }})()""")
        self.assertEqual(seen, [[COFFEE], True, 2])
        gone = self.run_it("(() => { showOnly('tamanho', ['Nada']); return keepOnly(state.lista.map(it => ({it:it}))).length; })()")
        self.assertEqual(gone, 2)

    def test_o_preco_do_clube_traz_o_botao(self):
        said = self.run_it(f"({WRITTEN})(clubHint([{{id:'sol', v:15, precoClube:12}}], {{v:14}}))")
        self.assertIn('data-join="sol"', said)
        self.assertNotIn("Mais › Lojas", said)
        self.assertIn("switchClub(b.dataset.join)", read("screens/list-events.js"))

    def test_a_lista_vem_logo_depois_do_cupom_e_as_oportunidades_descem(self):
        page = read("markup/home-and-list.html")
        places = [page.index(x) for x in ('id="receipt"', 'id="wish"', 'id="fetch"', 'id="heroChips"')]
        self.assertEqual(places, sorted(places))

    def test_o_fundo_colorido_saiu(self):
        """O ícone e a etiqueta dizem a situação: nem o Mais barato, nem a linha marcada, nem o aviso têm o quadro pintado."""
        css = "".join(read("styles/" + n) for n in os.listdir(os.path.join(WEB, "styles")))
        for name in (r"\.i-best", r"\.route-total", r"\.route-notice", r"\.notice-verdict", r"\.ticket", r"\.item\.mini\.sel\.on", r"\.restock-sel\.on"):
            for rule in re.findall(r"(?:^|[},\s])" + name + r"\{([^}]*)\}", css):
                self.assertNotIn("-soft)", rule, name)
                self.assertNotIn("var(--ticket)", rule, name)


if __name__ == "__main__":
    unittest.main()
