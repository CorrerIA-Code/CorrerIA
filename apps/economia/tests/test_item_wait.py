"""O que está na lista e não é para comprar agora: o comprado que está em casa, o pedido, o sem pressa e o que só entra num certo dia; e o quanto com medida, o recado e a feira."""
import unittest

from page_functions import HAS_NODE, on_screen
from support import Scenario, category

TODAY = "2026-11-10"


class Base(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY

    def why(self, **item):
        cfg = {"lista": [{"produto": "Café", **item}], "reposicao": item.pop("reposicao", [])}
        return self.S.why_waits(cfg, cfg["lista"][0])


class Waiting(Base):
    def test_what_was_bought_is_at_home_until_it_is_running_out(self):
        self.assertEqual(self.why(compras=[TODAY]), "casa")
        self.assertEqual(self.why(compras=["2026-10-20"]), "casa", "comprado uma vez, sem ritmo: espera alguém dizer que acabou")
        self.assertEqual(self.why(compras=["2026-10-01", "2026-11-01"]), "casa", "acaba em dezembro")
        self.assertEqual(self.why(compras=["2026-10-06", "2026-10-22"]), "", "acaba hoje")
        self.assertEqual(self.why(compras=[]), "")

    def test_somebody_says_it_is_over(self):
        self.assertEqual(self.why(compras=["2026-11-01"], falta="2026-11-05"), "")
        self.assertEqual(self.why(compras=["2026-11-08"], falta="2026-11-05"), "casa", "a compra de depois resolve")
        self.assertEqual(self.why(compras=["2026-10-20"], desde="2026-11-02T12:00:00+00:00"), "", "voltou para a lista depois da compra")

    def test_later_calm_and_asked(self):
        self.assertEqual([self.why(a_partir=w) for w in ("2026-11-11", "2026-11-10", "12", "11", "01", "x")], ["depois", "", "depois", "", "depois", ""])
        self.assertEqual(self.why(a_partir="11", compras=["2025-11-20"]), "", "o de todo ano: o do ano passado já acabou")
        self.assertEqual(self.why(a_partir="11", compras=["2026-11-03"]), "casa")
        self.assertEqual((self.why(calma=True), self.why(pedido={"por": "Davi"})), ("calma", "pedido"))

    def test_the_purchase_and_its_undo(self):
        cfg = {"lista": [{"produto": "Panela", "compras": [], "calma": True}]}
        done = self.S.buy(cfg, 0, TODAY)
        self.assertNotIn("calma", cfg["lista"][0])
        self.S.undo(cfg, done)
        self.assertIs(cfg["lista"][0]["calma"], True)

    def test_the_start_over_of_an_older_version(self):
        """Marcado em todas as listas dele, sem o dia da compra: continua comprado, até alguém dizer que acabou."""
        cfg = {"opcoes": {"listas": True}, "listas": [{"id": "s", "nome": "Semanal", "comprados": ["cafe"]}], "lista": [{"produto": "Café", "compras": [], "listas": ["s"]}, {"produto": "Sal", "compras": [], "listas": ["s"]}]}
        self.assertEqual(self.S.names_to_buy(cfg), {"sal"})
        self.S.wants_now(cfg["lista"][0])
        self.assertEqual(self.S.names_to_buy(cfg), {"sal", "cafe"})


class Fields(Base):
    def test_how_much(self):
        said = {"1,5 kg": "1,5 kg", "1.5kg": "1,5 kg", "meio quilo": "0,5 kg", "600 g": "600 g", "2 dúzias": "2 dúzias", "1 quilo e meio": "1,5 kg", "3 maços": "3 maços", "1 L": "1 L", "muito": None, "": None, "0 kg": None}
        self.assertEqual({k: (self.S.read_much(k) or {}).get("txt") for k in said}, said)

    def test_how_many_times_the_price(self):
        times = lambda much, q, u, qtd=None: self.S.price_times({"quanto": much, "qtd": qtd}, {"quantidade": q, "unidade": u})  # noqa: E731
        self.assertEqual(times("1,5 kg", 1, "kg"), 1.5, "vendido por quilo: o peso")
        self.assertEqual(times("600 g", 1, "kg"), 0.6)
        self.assertEqual(times("2 kg", 5, "kg"), 1, "um pacote de 5 kg dá para os 2")
        self.assertEqual(times("7 kg", 5, "kg"), 2)
        self.assertEqual(times("2 dúzias", 1, "kg", 3), 3, "sem a mesma medida, a quantidade")

    def test_the_tools(self):
        cats = [category("mercados", [("sol", "Mercado Sol", 1.0)])]
        self.config(lista=[{"produto": "Tomate", "compras": []}], categorias=["mercados"])
        self.offers({"versao": 2, "gerado_em": "2026-11-10T09:00:00-03:00", "categorias": cats, "lista": [{"produto": "Tomate", "precos": {"sol": 8.0}, "base": {"quantidade": 1, "unidade": "kg"}}]})
        use = lambda name, **a: self.S.use_tool(name, a, "CorrerIA")  # noqa: E731
        self.assertIn("1,5 kg, com o recado «bem maduro»", use("mudar_item", produto="Tomate", quanto="1,5 kg", recado="bem maduro"))
        self.assertIn("R$ 12,00", use("roteiro"))
        row = next(x for x in use("lista").split("\n") if x.startswith("- ") and "Tomate" in x)
        self.assertIn("1,5 kg; recado: «bem maduro»", row)
        use("por_na_lista", produto="Panetone", a_partir="dezembro")
        self.assertIn("só entra em dezembro, todo ano", use("lista"))
        use("mudar_item", produto="Panetone", acabou=True)
        self.assertNotIn("dezembro", use("lista"))
        use("mudar_item", produto="Tomate", setor="feira")
        self.assertNotIn("Tomate", use("roteiro"), "a feira não tem preço e não conta como faltando")
        self.assertIn("compra na feira", use("lista"))
        self.assertRaisesRegex(self.S.ToolError, "quanto: um número e a medida", use, "mudar_item", produto="Tomate", quanto="bastante")


@unittest.skipUnless(HAS_NODE, "sem o Node")
class SameOnScreen(Base):
    def test_the_same_reason(self):
        from datetime import date, timedelta
        today = date.today()
        self.S.today_br = lambda: today.isoformat()
        ago = lambda n: (today - timedelta(days=n)).isoformat()  # noqa: E731
        items = [{"compras": [ago(0)]}, {"compras": [ago(20)]}, {"compras": [ago(40), ago(8)]}, {"compras": [ago(33), ago(17)]}, {"compras": []}, {"compras": [ago(9)], "falta": ago(5)}, {"compras": [ago(3)], "falta": ago(5)},
                 {"compras": [ago(20)], "desde": ago(9) + "T12:00:00+00:00"}, {"compras": [], "a_partir": ago(-1)}, {"compras": [], "a_partir": ago(0)}, {"compras": [], "calma": True}, {"compras": [], "pedido": {"por": "Davi"}},
                 {"compras": [], "a_partir": f"{today.month:02d}"}, {"compras": [ago(300)], "a_partir": f"{today.month:02d}"}, {"compras": [], "a_partir": f"{today.month % 12 + 1:02d}"}]
        cfg = {"lista": [{"produto": f"Item {k}", **i} for k, i in enumerate(items)]}
        here = [self.S.why_waits(cfg, i) for i in cfg["lista"]]
        self.assertEqual(on_screen({"cfg": cfg, "run": "state.lista.map(function(i){ return whyWaits(i); })"})[0], here)
        self.assertEqual(set(here), {"", "casa", "depois", "calma", "pedido"})

    def test_the_same_amount(self):
        said = ["1,5 kg", "1.5kg", "meio quilo", "600 g", "2 dúzias", "1 quilo e meio", "3 maços", "1 L", "muito", "0 kg", "12"]
        self.assertEqual(on_screen({"cfg": {}, "run": f"{said!r}.map(function(t){{ return (readMuch(t) || {{}}).txt || null; }})"})[0], [(self.S.read_much(t) or {}).get("txt") for t in said])
        cats = [category("mercados", [("sol", "Mercado Sol", 1.0)])]
        for much, q, times in (("1,5 kg", 1, 1.5), ("2 kg", 5, 1), ("7 kg", 5, 2)):
            of = {"categorias": cats, "lista": [{"produto": "Arroz", "precos": {"sol": 8.0}, "base": {"quantidade": q, "unidade": "kg"}}]}
            got = on_screen({"cfg": {"categorias": ["mercados"], "lista": [{"produto": "Arroz", "compras": [], "quanto": much}]}, "of": of, "run": "(function(){ var t = takeOf(state.lista[0]); return [t.n, t.v, takeTxt(t)]; })()"})[0]
            self.assertEqual(got, [times, times * 8, f"{much} · Mercado Sol"])


if __name__ == "__main__":
    unittest.main()
