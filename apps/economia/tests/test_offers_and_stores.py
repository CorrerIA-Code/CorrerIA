"""Ofertas e Lojas: a oferta vai para a lista com o preço e a loja, as ofertas vêm primeiro, os cupons num lugar só, uma linha por loja e a casa nova sem nada
inventado (Telas celular 5 e 12; Telas computador 4 e 5; As outras telas 8, 9, 10 e 20). Casa inventada."""
import os
import unittest

from page_functions import HAS_NODE, WRITTEN, on_screen
from support import Scenario, category

WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
SOAP = "Sabonete líquido · 1 L"


def read(path):
    with open(os.path.join(WEB, path), encoding="utf-8") as f:
        return f.read()


def market(**more):
    return category("mercados", [("sol", "Mercado Sol", 0.8, {"fontes": ["Site", "Encarte", "Mapa"]}), ("lua", "Mercado Lua", 1.5)],
                    offers=[{"rede": "sol", "produto": SOAP, "preco_oferta": 9.9, "preco_normal": 15, **more}])


def soon(days=5):
    from datetime import datetime, timedelta
    return (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")


class OfferOnTheList(Scenario):
    def house(self, items=(), **more):
        self.config(categorias=["mercados"], correria=True, lista=list(items))
        self.S.write_json(self.S.OFFERS, {"versao": 2, "gerado_em": self.S.now(), "categorias": [market(**more)], "lista": []})

    def item(self):
        return next(i for i in self.S.load_config()["lista"] if i["produto"] == SOAP)

    def test_a_ferramenta_leva_o_preco_e_a_loja(self):
        self.house(valido_ate=soon())
        said = self.S.use_tool("por_na_lista", {"produto": "Sabonete líquido", "oferta_da_loja": "Mercado Sol"}, "Claude")
        self.assertIn("R$ 9,90", said)
        self.assertNotIn("próxima busca", said)
        item = self.item()
        self.assertEqual(item["escolha"]["rede"], "sol")
        self.assertEqual((item["prateleira"]["sol"]["preco"], item["prateleira"]["sol"]["ate"]), (9.9, soon()))
        self.assertIn("9,90", self.S.use_tool("lista", {}, "Claude"))

    def test_a_oferta_que_nao_existe_e_dita(self):
        self.house()
        with self.assertRaisesRegex(self.S.ToolError, "Não achei essa oferta"):
            self.S.use_tool("por_na_lista", {"produto": "Caviar", "oferta_da_loja": "Mercado Sol"}, "Claude")
        self.assertEqual(self.S.load_config()["lista"], [])

    def test_passado_o_dia_o_preco_da_oferta_sai_da_conta(self):
        self.house([{"produto": SOAP, "prateleira": {"sol": {"preco": 9.9, "em": soon(-3), "oferta": True, "ate": soon(-1)}}}])
        self.assertEqual(self.S.shelf_rows(self.item()), [])
        self.house([{"produto": SOAP, "prateleira": {"sol": {"preco": 9.9, "em": soon(-3), "oferta": True, "ate": soon(1)}}}])
        self.assertEqual(self.S.shelf_rows(self.item())[0]["preco"], 9.9)


@unittest.skipUnless(HAS_NODE, "sem o Node")
class OnThePage(unittest.TestCase):
    def run_it(self, run, items=(), **cfg):
        of = {"gerado_em": "2026-11-02T10:52:00+00:00", "categorias": [market()], "lista": []}
        return on_screen({"cfg": {"cep": "01001-000", "categorias": ["mercados"], "lista": list(items), **cfg}, "of": of, "run": run})[0]

    def test_o_toque_poe_a_oferta_e_o_segundo_tira(self):
        on, item, text, off = self.run_it("(() => { var o = D.categorias.find(c => c.id === 'mercados').ofertas[0], out = []; putOffer(o); var it = state.lista[0]; out.push(offerOnList(o), {e:it.escolha.rede, p:it.prateleira.sol.preco}, pricesOf(o.produto, 1)[0].v);"
                                         " putOffer(o); out.push(state.lista.length); return out; })()")
        self.assertEqual((on, item, text, off), (True, {"e": "sol", "p": 9.9}, 9.9, 0))

    def test_a_linha_da_loja_diz_a_distancia_o_clube_e_se_tem_preco(self):
        said = self.run_it(f"({WRITTEN})(storeRowHead({{id:'sol', name:'Mercado Sol', on:true, far:'0,8 km', said:'', has:true, own:true}}))", clubes=["sol"])
        self.assertIn("0,8 km · clube · tem preço", said)
        self.assertIn('data-club-of="sol"', said)
        bare = self.run_it(f"({WRITTEN})(storeRowHead({{id:'lua', name:'Mercado Lua', on:true, far:'1,5 km', said:'', has:false, own:true}}))")
        self.assertIn("1,5 km · sem preços", bare)

    def test_o_desconto_muda_na_linha(self):
        self.assertEqual(self.run_it("['7,5%', '5', '', '0', '80', 'x'].map(readPct)"), [7.5, 5, 0, 0, None, None])
        kept = self.run_it("(() => { keepPct('sol', '5%'); var a = discountOf('sol').pct; keepPct('sol', ''); return [a, discountOf('sol') || null, keepPct('sol', '90')]; })()")
        self.assertEqual(kept, [5, None, False])

    def test_a_casa_nova_nao_mostra_nada_inventado(self):
        new, stores, offers, after = self.run_it("(() => { setMODE('addon'); useNothing(); var c = D.categorias; return [isNewHouse(), c.reduce((n, x) => n + x.redes.length, 0), c.reduce((n, x) => n + x.ofertas.length, 0), (setD({categorias:[{id:'mercados', redes:[{id:'sol', nome:'Sol'}]}]}), isNewHouse())]; })()")
        self.assertEqual((new, stores, offers, after), (True, 0, 0, False))
        asks = self.run_it(f"({WRITTEN})(askCep())")
        self.assertIn("Achar lojas", asks)

    def test_as_lojas_sem_preco_saem_das_ofertas(self):
        offers, stores = read("markup/top-and-offers.html"), read("markup/more-and-stores.html")
        self.assertNotIn("no-prices", offers)
        self.assertLess(stores.index('id="no-price-sec"'), stores.index('id="lojasSec"'))
        self.assertNotIn("only-no-source", stores)

    def test_os_cupons_moram_nas_ofertas(self):
        offers, stores = read("markup/top-and-offers.html"), read("markup/more-and-stores.html")
        for what in ('id="coupon-photo"', 'id="coupon-new"', 'id="tickets"', 'id="open-coupons"'):
            self.assertIn(what, offers)
            self.assertNotIn(what, stores)
        self.assertNotIn('id="resumo"', offers)


if __name__ == "__main__":
    unittest.main()
