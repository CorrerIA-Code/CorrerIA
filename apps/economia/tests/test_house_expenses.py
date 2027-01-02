"""A compra vira gasto no GerencIA, e segue o que mudar aqui. O GerencIA de mentira lança e tira pelas mesmas rotas do de verdade (o split_purchase.py de lá)."""
import json
import os
import threading
import unittest
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

from page_functions import HAS_NODE, on_screen
from support import OneServer, category

TODAY = date.today().isoformat()
CATS = [{"id": "c-lazer", "nome": "Lazer"}, {"id": "c-merc", "nome": "Mercado"}, {"id": "c-saude", "nome": "Saúde"}]
OFFERS = {"categorias": [category("mercados", [("merc-sol", "Mercado Sol", 0.5)]), category("farmacias", [("farm-lua", "Farmácia Lua", 0.5)])]}


class Gerencia:
    """O que o GerencIA guarda: {número da compra: o que veio}."""

    def __init__(self):
        self.kept, self.calls, self.closed, me = {}, [], False, self

        class Answers(BaseHTTPRequestHandler):
            def log_message(self, *a): ...

            def reply(self, d, code=200):
                body = json.dumps(d).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                self.reply({"categorias": CATS} if self.path.startswith("/api/integracao/contas?") and not me.closed else {}, 503 if me.closed else 200)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                me.calls.append(self.path.rsplit("/", 1)[1])
                if me.closed:
                    return self.reply({}, 503)
                if self.path.endswith("/desfazer"):
                    me.kept.pop(body["id"].removeprefix("compra:"), None)
                else:
                    me.kept.setdefault(body["compra"], body)
                return self.reply({"ok": True, "id": "compra:x"})
        self.http = HTTPServer(("127.0.0.1", 0), Answers)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def expenses(self):
        return sorted((b["descricao"], b["data"], b["partes"]) for b in self.kept.values())


class HouseExpenses(OneServer):
    def setUp(self):
        self.there, S = Gerencia(), self.S
        self.addCleanup(self.there.http.server_close)
        self.addCleanup(self.there.http.shutdown)
        path = os.path.join(S.settings.SHARE_HOME, "gerencia", "integracao.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"app": "gerencia", "url": f"http://127.0.0.1:{self.there.http.server_port}", "chave": "k"}, f)
        self.swap(S.house_expenses, settle_soon=lambda: None)  # aqui, a volta é dada à mão
        S.house_expenses._LIST["categorias"] = None
        for name in (S.house_expenses.TOLD, S.EXPENSES):
            S.write_json(name, {"dias": {}})
        S.write_json(S.OFFERS, OFFERS)
        self.config()

    def config(self, **repor):
        self.S.write_config({"cep": "01001-000", "categorias": ["mercados", "farmacias"], "correria": True, "lista": [{"produto": "Café", "compras": [TODAY]}], "repor": {"gasto": True, **repor}})

    def pays(self, total, store="Mercado Sol", product="Café", source="compra"):
        return self.S.store_paid({"data": TODAY, "loja": store, "itens": [{"produto": product, "preco": total}], **({"total": total} if source == "nota" else {})}, source=source)["id"]

    def part(self, cat, value):
        return [{"categoria": cat, "valor": value}]

    def test_it_goes_and_it_follows(self):
        S = self.S
        k = self.pays(21.9)
        self.pays(40, "Farmácia Lua", "Vitamina C")
        self.assertEqual(S.settle_expenses(), 2)
        both = [("Farmácia Lua: Vitamina C", TODAY, self.part("c-saude", 40)), ("Mercado Sol: Café", TODAY, self.part("c-merc", 21.9))]
        self.assertEqual(self.there.expenses(), both)
        self.assertEqual((S.settle_expenses(), self.there.calls), (0, ["nova", "nova"]), "sem nada novo, ninguém pergunta")
        cfg = S.load_config()
        S.fix_purchase(cfg, "Café", TODAY, "Mercado Sol", {"preco": 19.9})
        S.settle_expenses()
        self.assertEqual(self.there.expenses()[1], ("Mercado Sol: Café", TODAY, self.part("c-merc", 19.9)), "a correção vai junto")
        S.fix_purchase(cfg, "Café", TODAY, "Mercado Sol")
        S.settle_expenses()
        self.assertEqual(self.there.expenses(), both[:1], "a compra que não houve sai de lá")
        self.assertTrue(k)

    def test_undo(self):
        k = self.pays(21.9)
        self.S.settle_expenses()
        self.S.paid_undo(k)
        self.S.settle_expenses()
        self.assertEqual(self.there.expenses(), [])

    def test_closed_it_goes_later(self):
        self.there.closed = True
        self.pays(21.9)
        self.assertEqual(self.S.settle_expenses(), 0)
        self.assertIn("quando ele voltar", self.S.expense_option()["aviso"])
        self.there.closed = False
        self.assertEqual((self.S.settle_expenses(), len(self.there.kept)), (1, 1))
        self.assertEqual((self.S.expense_option()["aviso"], self.S.expense_option()["quantos"]), ("", 1))

    def test_what_does_not_go(self):
        self.pays(99, source="nota")
        self.config(gasto=False)
        self.pays(21.9)
        self.config()
        self.assertEqual(self.S.settle_expenses(), 0, "a nota, quem leu lança; a de antes de ligar, fica fora")
        self.assertEqual(self.there.kept, {})

    def test_starting_over_erases_nothing_there(self):
        S = self.S
        for n in range(7):
            self.pays(10 + n, product=f"Item {n}")
        S.settle_expenses()
        S.write_json(S.EXPENSES, {"dias": {}})
        S.settle_expenses()
        self.assertEqual(len(self.there.kept), 7)
        self.pays(5, product="Velho")
        S.settle_expenses()
        told = S.read_json(S.house_expenses.TOLD)
        old = (date.today() - timedelta(days=120)).isoformat()
        S.write_json(S.house_expenses.TOLD, {"ditos": {g: dict(v, data=old) for g, v in told["ditos"].items()}, "erro": ""})
        S.write_json(S.EXPENSES, {"dias": {}})
        S.settle_expenses()
        self.assertEqual(len(self.there.kept), 8, "o registro velho que sai daqui continua lá")

    def test_the_category(self):
        self.config(gasto_cats={"mercados": "c-lazer", "farmacias": "não existe"})
        x = self.S.expense_option()
        self.assertEqual(x["escolhidas"], {"mercados": "c-lazer", "farmacias": "c-saude", "petshops": "c-lazer", "online": "c-lazer"})
        self.assertEqual([c["nome"] for c in x["categorias"]], ["Lazer", "Mercado", "Saúde"])
        self.assertEqual(json.loads(self.S.use_tool("opcoes", {}, "Claude"))["compra_vira_gasto"], True)

    @unittest.skipUnless(HAS_NODE, "sem o Node")
    def test_the_page_keeps_it(self):
        keeps = "[state.repor.gasto, state.repor.gasto_cats]"
        self.assertEqual(on_screen({"cfg": {}, "run": keeps}, {"cfg": {"repor": {"gasto": True, "gasto_cats": {"mercados": "c1", "outro": "x"}}}, "run": keeps}), [[False, {}], [True, {"mercados": "c1"}]])


if __name__ == "__main__":
    unittest.main()
