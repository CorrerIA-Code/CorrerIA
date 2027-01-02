"""A nota fiscal no limite de cada regra: o que a IA lê de cada linha, o que entra em cada item, a nota guardada e o gasto que vai ao GerencIA. Nota, loja e chave inventadas."""
import json
import os
import unittest
import unittest.mock as mock

from _ask import ask
from _boot import UnitBase

from routes import receipts as routes
from services import receipts as R
import settings

KEY = "42261212345678000190650020000123451000123456"


class Names(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(ai=True, consumiveis=True)

    def identify(self, items, rows):
        """O que a IA devolveu para cada linha: (os itens, as linhas que ela recebeu)."""
        seen = []
        with mock.patch.object(routes.barcodes, "enrich_by_ean", lambda *a, **k: 0), mock.patch.object(routes.requests, "chat_entity", lambda: "conversation.x"), \
                mock.patch.object(routes.requests, "ai_call_text", lambda _t, prompt, *a, **k: seen.append(prompt.split("Linhas do cupom:\n")[1]) or json.dumps({"itens": rows})):
            return ask("POST", "/api/nfce/identificar", {"itens": items})[1]["itens"], seen

    def test_which_rows_it_reads(self):
        """O nome da nota ou, sem ele, o da tela; o que o código de barras já disse e a linha sem nome não vão."""
        rows = [{"nome": "Café", "ean_achado": True}, {"nome": "arroz", "nome_original": "ARROZ T1"}, {"nome": "Feijão"}, {"nome": " "}]
        self.assertEqual(self.identify(rows, [])[1], ["1: ARROZ T1\n2: Feijão"])
        for bad in ("x", [], {"a": 1}, None):
            self.assertEqual(ask("POST", "/api/nfce/identificar", {"itens": bad})[0], 400, bad)

    def test_the_category_of_each_side(self):
        """A categoria da casa só entra num item da casa, e a dos consumíveis só num consumível; a linha torta não derruba."""
        rows = [{"nome": str(n), "cat": "antes"} for n in range(5)]
        said = ["torto", {"i": "0", "nome": "X"}, {"i": 0, "destino": "item", "cat": "cozinha"}, {"i": 1, "destino": "item", "cat": "c-limpeza"}, {"i": 2, "destino": "consumivel", "cat": "c-limpeza"},
                {"i": 3, "destino": "consumivel", "cat": "cozinha"}, {"i": 4, "nome": "Sabão", "cat": None}]
        got = self.identify(rows, said)[0]
        self.assertEqual([x["cat"] for x in got], ["cozinha", "antes", "c-limpeza", "antes", "antes"])
        self.assertEqual((got[0]["nome"], got[4]["nome"]), ("0", "Sabão"))


class Routes(UnitBase):
    def test_the_chrome_that_is_off(self):
        """Com o Chrome desligado, ninguém pergunta a ele; a tela é a do arquivo."""
        for available, on, asked in ((True, False, 0), (False, True, 0), (True, True, 1)):
            with mock.patch.object(routes.correria_browser, "correria_chrome_info", lambda available=available, on=on: {"disponivel": available, "ligado": on, "tela": "/tela"}), \
                    mock.patch.object(routes.correria_browser, "correria_chrome_call", return_value={}) as call:
                r = ask("GET", "/api/nfce/estado")[1]["chrome"]
            self.assertEqual((sum(c.args[1].endswith("/chrome/estado") for c in call.call_args_list), r["tela"], r["disponivel"], r["ligado"]), (asked, "/tela", available, on))

    def test_the_photo_lasts_a_day(self):
        file = os.path.join(settings.TMP_DIR, "ean-7891000100103.img")
        os.makedirs(settings.TMP_DIR, exist_ok=True)
        for age, downloads in ((86399, 0), (86400, 1)):
            with open(file, "wb") as f:
                f.write(b"\xff\xd8\xff")
            with mock.patch.object(routes.barcodes, "ean_photo", lambda *a: "https://x.exemplo/a.jpg"), mock.patch.object(routes.time, "time", lambda age=age: os.path.getmtime(file) + age), \
                    mock.patch.object(routes.web_pages, "fetch_image", return_value=("", "jpeg", None, b"\xff\xd8\xff")) as fetch:
                self.assertEqual(ask("GET", "/api/nfce/foto?ean=7891000100103")[0], 200)
            self.assertEqual(fetch.call_count, downloads, age)

    def test_five_hundred_rows(self):
        with mock.patch.object(routes.split_receipt, "suggest", lambda entries, cats, *a: [len(entries)]):
            for n, status in ((500, 200), (501, 400)):
                self.assertEqual(ask("POST", "/api/nfce/separar", {"itens": [{}] * n, "categorias": []})[0], status)

    def test_the_expense_says_where(self):
        """O gasto que faltou leva a loja, o dia e o modelo da nota guardada."""
        note = {"falta_gasto": True, "emitente": "Mercado Sol", "data": "01/11/2026", "modelo": "55"}
        seen = []
        with mock.patch.object(R, "_nfce_cache_read", lambda key: note), mock.patch.object(R, "_nfce_post_expense", lambda *a: seen.append(a) or {}), mock.patch.object(R, "_nfce_cache_refresh"), \
                mock.patch.object(routes.access, "needs_gerencia"):
            self.assertEqual(ask("POST", "/api/nfce/gasto", {"chave": KEY, "gerencia": {"valor": 10}})[0], 200)
        self.assertEqual(seen, [({"valor": 10}, "Mercado Sol", "01/11/2026", "55", KEY if routes.nfce.access_key(KEY) else "", False)])

    def test_what_goes_into_each_item(self):
        """A unidade que não é UN vai na quantidade, a categoria da casa fica, e o valor entra a partir de um centavo."""
        rows = [{"nome": "Arroz", "qtd": 2, "un": "kg", "valor": 0.01, "cat": "cozinha"}, {"nome": "Jarra", "qtd": 3, "valor": 0, "cat": "c-limpeza"}, {"nome": "Pote", "qtd": 0.5, "valor": 1}]
        st, r = ask("POST", "/api/nfce/salvar", {"room": "cozinha", "itens": [{**x, "destino": "item"} for x in rows]})
        self.assertEqual((st, [(i["name"], i["qty"], i["value"], i["cat"]) for i in r["items"]]), (201, [("Arroz", "2 KG", 0.01, "cozinha"), ("Jarra", "3", 0, "outros"), ("Pote", "0,5", 1, "outros")]))


if __name__ == "__main__":
    unittest.main()
