"""A lista vista por cada pessoa: o item surpresa, o pedido de quem só pede e quem pôs. Casa inventada: Ana, Beto e Davi."""
import json
import unittest

from support import Scenario
from test_api_flows import Server

TODAY = "2026-11-10"
GIFT = {"produto": "Fone azul", "compras": [], "foto": "0123456789abcdef", "surpresa": {"id": "s1", "por": "Ana", "ate": "2026-12-25"}}


class View(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY

    def house(self, **more):
        return {"lista": [{"produto": "Leite", "compras": []}, json.loads(json.dumps(GIFT))], **more}

    def test_the_surprise_has_no_name_for_the_others(self):
        S, cfg = self.S, self.house()
        self.assertEqual(S.hidden(cfg, "Ana"), cfg, "quem preparou vê")
        for who in ("Beto", ""):
            self.assertEqual(S.hidden(cfg, who)["lista"][1], {"produto": "Surpresa de Ana", "compras": [], "oculto": "s1", "calma": True})
        cfg["lista"][1]["surpresa"]["ate"] = TODAY
        self.assertEqual(S.hidden(cfg, "Beto"), cfg, "no dia, aparece inteiro")

    def test_nothing_else_tells(self):
        """O preço, a foto e o histórico também contariam."""
        S, names = self.S, self.S.secrets_for(self.house(), "Beto")
        seen = S.without_names({"ofertas": {"lista": [{"produto": "Fone azul", "precos": {"sol": 9}}, {"produto": "Leite"}]}, "precos_dia": {"fone azul": {"nome": "Fone azul"}, "leite": 1}, "sem_preco": ["Fone azul", "Leite"]}, names)
        self.assertEqual(seen, {"ofertas": {"lista": [{"produto": "Leite"}]}, "precos_dia": {"leite": 1}, "sem_preco": ["Leite"]})

    def test_what_comes_back_from_who_does_not_know(self):
        S, cfg = self.S, self.house()
        page = json.loads(json.dumps(S.hidden(cfg, "Beto")))
        page["lista"][0]["qtd"] = 2
        self.assertEqual(S.back(page, cfg, "Beto")["lista"], [{"produto": "Leite", "compras": [], "qtd": 2}, GIFT])
        page["lista"].pop()
        self.assertEqual(S.back(page, cfg, "Beto")["lista"][-1], GIFT, "nem tirar o que não sabe que é")
        mixed = S.hidden(cfg, "")
        self.assertEqual(S.back(mixed, cfg, "Ana")["lista"][1], GIFT, "a resposta da Conversa volta pela tela da Ana")

    def test_who_only_asks(self):
        S, before = self.S, {"lista": [], "so_pedem": ["Davi"]}
        got = S.from_page({"lista": [{"produto": "Chocolate", "compras": []}], "so_pedem": []}, before, "Davi")
        self.assertEqual((got["lista"][0]["pedido"]["por"], got["so_pedem"], S.names_to_buy(got)), ("Davi", ["Davi"], set()), "nem se tira da regra")
        again = S.from_page({"lista": [{k: v for k, v in got["lista"][0].items() if k != "pedido"}]}, got, "Davi")
        self.assertEqual(again["lista"][0]["pedido"]["por"], "Davi", "não aceita o próprio pedido")
        put = S.from_page({"lista": [{k: v for k, v in got["lista"][0].items() if k != "pedido"}], "so_pedem": ["Davi"]}, got, "Ana")
        self.assertNotIn("pedido", put["lista"][0])
        self.assertEqual(S.answers_to_asks(got, put), [("Davi", "Chocolate", True)])
        self.assertEqual(S.answers_to_asks(got, {"lista": []}), [("Davi", "Chocolate", False)])

    def test_who_put_it(self):
        got = self.S.from_page({"lista": [{"produto": "Pilha", "compras": []}, {"produto": "Leite", "compras": []}]}, {"lista": ["Leite"]}, "Aurora")
        self.assertEqual(([i.get("posto", {}).get("por") for i in got["lista"]]), ["Aurora", None], "o que já estava fica sem")

    def test_the_options_of_the_ai(self):
        self.config(lista=[], cotidiano={"mercado": ["sab"]})
        use = lambda **a: self.S.use_tool("mudar_opcoes", a, "CorrerIA")  # noqa: E731
        self.assertIn("Davi", use(quem_so_pede=["Davi"], dias_de_feira=["terça-feira", "Sábado"]))
        cfg = self.S.load_config()
        self.assertEqual((cfg["so_pedem"], cfg["cotidiano"]), (["Davi"], {"mercado": ["sab"], "feira": ["ter", "sab"]}))
        self.assertRaisesRegex(self.S.ToolError, "dias da semana", use, dias_de_mercado=["amanhã"])


class ByRoute(Server):
    def test_each_login_sees_its_list(self):
        people = {n: {"X-Remote-User-Id": n.lower(), "X-Remote-User-Name": n.lower(), "X-Remote-User-Display-Name": n} for n in ("Ana", "Beto")}
        ask = lambda who, method, path, body=None: self.asks(method, path, body, hdr=people[who])  # noqa: E731
        rev = ask("Ana", "GET", "/api/estado")[1]["config"] or {}
        st, r = ask("Ana", "PUT", "/api/config", dict(rev, lista=[{"produto": "Fone azul", "compras": [], "surpresa": {"ate": "2099-12-25"}}]))
        self.assertEqual((st, r["config"]["lista"][0]["produto"], r["config"]["lista"][0]["surpresa"]["por"]), (200, "Fone azul", "Ana"))
        seen = ask("Beto", "GET", "/api/estado")[1]
        self.assertEqual(seen["config"]["lista"][0]["produto"], "Surpresa de Ana")
        self.assertNotIn("Fone", json.dumps(seen, ensure_ascii=False))
        st, r = ask("Beto", "PUT", "/api/config", seen["config"])
        self.assertEqual((st, r["config"]["lista"][0]["produto"]), (200, "Surpresa de Ana"))
        self.assertEqual(ask("Ana", "GET", "/api/estado")[1]["config"]["lista"][0]["produto"], "Fone azul")


if __name__ == "__main__":
    unittest.main()
