"""Beto está no mercado: a casa é avisada, e o que um marca o outro vê, também com um celular sem sinal no meio."""
import json
import time
import unittest

from page_functions import HAS_NODE, on_screen
from support import OneServer, category

KEY = "merc-sol|"
OFFERS = {"categorias": [category("mercados", [("merc-sol", "Mercado Sol", 0.5)])]}


class AtMarket(OneServer):
    def setUp(self):
        S = self.S
        S.write_json(S.at_market.TRIPS, {})
        S.write_json(S.OFFERS, OFFERS)
        S.at_market._TOLD.clear()
        self.told = []
        self.swap(S.notices, notify=lambda cfg, k, message, *a, **kw: self.told.append((k, message["title"], kw["without"])) or 1)
        S.write_config({"cep": "01001-000", "categorias": ["mercados"], "correria": True, "lista": [{"produto": "Café"}, {"produto": "Leite"}, {"produto": "Bola", "surpresa": {"por": "Beto", "para": ["Ana"], "ate": "2099-01-01"}}]})

    def visit(self, who, marks=None, **more):
        now = time.time()
        return self.S.visit({"chave": KEY, "loja": "merc-sol", "nome": "Mercado Sol", "marcas": {k: {"sim": sim, "em": now + at} for k, (sim, at) in (marks or {}).items()}, **more}, who)

    def marks(self, who="Ana"):
        return {k: (m["sim"], m["por"]) for k, m in self.S.trips_now(who)[0]["marcas"].items()}

    def test_what_one_marks_the_other_sees(self):
        self.visit("Beto", {"cafe": (True, -50)}, abre=True)
        seen = self.visit("Ana", {"leite": (True, -40)})
        self.assertEqual({k: m["por"] for k, m in seen["marcas"].items()}, {"cafe": "Beto", "leite": "Ana"})
        self.visit("Ana", {"cafe": (False, -10)})
        self.visit("Beto", {"cafe": (True, -50)})
        self.assertEqual(self.marks(), {"cafe": (False, "Ana"), "leite": (True, "Ana")}, "a marca velha de quem ficou sem sinal não volta")
        self.visit("Beto", {"cafe": (True, 9999)})
        self.assertLessEqual(self.S.trips_now("Ana")[0]["marcas"]["cafe"]["em"], time.time(), "o relógio adiantado não trava o item")
        self.visit("Beto", {"bola": (True, -1)})
        self.assertEqual(("bola" in self.marks("Ana"), "bola" in self.marks("Beto")), (False, True), "a surpresa continua surpresa")

    def test_the_end(self):
        self.visit("Beto", {"cafe": (True, -5)}, abre=True)
        self.visit("Beto", fim=True)
        self.assertEqual(self.S.trips_now("Ana"), [])
        late = self.visit("Ana", {"leite": (True, -1)})
        self.assertEqual((late["fim"], late["acabou"], list(late["marcas"])), (True, "Beto", ["cafe"]), "quem ainda está com a janela aberta fica sabendo")
        self.assertEqual(self.visit("Ana", abre=True)["marcas"], {}, "outra compra na mesma loja começa vazia")
        self.assertIsNone(self.S.visit({"chave": "x|y", "so_ver": True}, "Ana"), "quem só acompanha não abre uma compra")
        with self.assertRaises(self.S.SearchError):
            self.S.visit({"chave": "sem barra"}, "Ana")

    def test_the_old_ones_leave(self):
        self.visit("Beto", abre=True)
        kept = self.S.read_json(self.S.at_market.TRIPS)
        kept[KEY]["em"] -= 13 * 3600
        self.S.write_json(self.S.at_market.TRIPS, kept)
        self.assertEqual(self.S.trips_now(), [])

    def test_the_house_is_told_once(self):
        self.visit("Beto", abre=True)
        self.visit("Beto", {"cafe": (True, -1)})
        self.visit("Beto", fim=True)
        self.visit("Beto", abre=True)
        end = time.time() + 3
        while not self.told and time.time() < end:
            time.sleep(0.02)
        self.assertEqual(self.told, [("mercado", "EconomIA: Beto está no Mercado Sol", "Beto")])

    def test_by_the_assistant(self):
        uses = lambda **a: self.S.use_tool("no_mercado", a, "Claude")
        self.assertEqual(uses(), "Ninguém está comprando agora.")
        self.assertIn("Beto está no Mercado Sol", uses(loja="Mercado Sol", quem="Beto"))
        self.visit("Beto", {"cafe": (True, -1)})
        self.assertRegex(uses(), r"^Beto está no Mercado Sol desde \d\d:\d\d, com 1 item no carrinho: Café\.$")
        uses(terminou=True, quem="Beto")
        self.assertEqual(uses(), "Ninguém está comprando agora.")

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_on_the_page(self):
        run = """(() => { const said = []; pullState = () => {}; toastAlone = (t) => said.push(t); save = saveUI = storePurchase = closeDialog = () => {}; user = 'Ana'; MODE = 'addon'; sendJson = () => new Promise(() => {}); setInterval = () => 0;
          marketHooks.does = {draws: () => said.push('desenha'), joins: (it) => { said.push('entra ' + it.produto); PURCHASE.itens.push({k: norm(it.produto)}); }};
          PURCHASE = {chave: 'merc-sol|', loja: 'merc-sol', lista: '', itens: [{k: 'cafe'}, {k: 'leite'}], ok: ['cafe']};
          startsVisit(PURCHASE, 5000); const v = VISIT, t = (marcas, fim) => ({marcas, fim: !!fim, acabou: 'Beto'});
          takesVisit(v, t({leite: {sim: true, em: 9, por: 'Beto'}, cafe: {sim: false, em: 2, por: 'Beto'}, outro: {sim: true, em: 9, por: 'Beto'}}));
          const first = [PURCHASE.ok.slice(), takenBy('leite'), takenBy('cafe')];
          takesVisit(v, t({cafe: {sim: false, em: 8, por: 'Beto'}})); const second = PURCHASE.ok.slice();
          state.lista.push({produto: 'Pão'}); joinsNewOnes(v); joinsNewOnes(v);
          const over = takesVisit(v, t({}, true)); return [first, second, said, over, PURCHASE, VISIT]; })()"""
        first, second, said, over, purchase, visit = on_screen({"cfg": {"lista": [{"produto": "Café"}, {"produto": "Leite"}]}, "run": run})[0]
        self.assertEqual((first, second), ([["cafe", "leite"], "Beto", ""], ["leite"]))
        self.assertEqual(said, ["desenha", "desenha", "entra Pão", "Entrou agora: Pão", "Beto terminou esta compra"])
        self.assertEqual((over, purchase, visit), (True, None, None))


if __name__ == "__main__":
    unittest.main()
