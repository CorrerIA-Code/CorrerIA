"""O api/nfce/lista leva ao EconomIA só o que ele precisa de cada linha da nota, confere o que volta e esquece quem estava na lista. Loja, produtos e
valores inventados."""
import unittest
import unittest.mock as mock

from _boot import UnitBase, server as S


class Request:
    def __init__(self, body):
        self.body, self.has_left = body, None

    def read_body(self):
        return self.body

    def send_json(self, x, *_a, **_k):
        self.has_left = x


class InvoiceInList(UnitBase):
    def setUp(self):
        super().setUp()
        self.info, self.was_done, self.back = {"nota": True}, [], {}
        for target, new_item in (("economia_on", lambda: True), ("economia_info", lambda: self.info), ("economia_request", self.economia)):
            p = mock.patch.object(S, target, new_item)
            p.start()
            self.addCleanup(p.stop)

    def economia(self, method, query="", body=None, due_date=8):
        self.assertEqual((method, due_date), ("POST", S.INVOICE_DEADLINE))
        self.was_done.append(body)
        if isinstance(self.back, Exception):
            raise self.back
        return self.back

    def asks(self, body):
        h = Request(body)
        S.r_nfce_list(h, {})
        return h.has_left

    def test_so_com_o_economia_que_recebe_a_nota(self):
        self.assertIs(S.economia_invoice_on(), True)
        for info in ({}, None, {"nota": False}, {"nota": "sim"}):
            self.info = info
            self.assertIs(S.economia_invoice_on(), False, info)
        with self.assertRaises(S.ApiError) as e:
            self.asks({"acao": "ver", "itens": []})
        self.assertEqual((e.exception.status, self.was_done), (409, []))
        self.info = {"nota": True}
        with mock.patch.object(S, "economia_on", lambda: False):
            self.assertIs(S.economia_invoice_on(), False, "a opção do InventarIA desligada")

    def test_ver_manda_o_necessario_e_confere_o_que_volta(self):
        self.back = {"certos": [{"produto": " Leite  integral ", "linhas": [0, 1, 7, -1, True, "0"]}, {"produto": "Café", "linhas": [9]}, {"produto": "", "linhas": [0]}, "x", {"produto": "Pão", "linhas": None}],
                      "duvidas": [{"linha": 1, "opcoes": ["Leite", "", "Café", "Pão", "Sal", "Mel"]}, {"linha": 8, "opcoes": ["Leite"]}, {"linha": 0, "opcoes": []}, {"opcoes": ["Leite"]}, None]}
        r = self.asks({"acao": "ver", "data": "03/11/2026", "itens": [
            {"nome": "Leite Integral Aurora 1L", "nome_original": "LEITE INTEGRAL AURORA 1L", "un": "UN", "ean": "123", "valor": 4.99}, "x", {"nome": "Leite Lume"}]})
        self.assertEqual(self.was_done, [{"acao": "nota_ver", "data": "2026-11-03", "itens": [
            {"nome": "Leite Integral Aurora 1L", "original": "LEITE INTEGRAL AURORA 1L", "un": "UN"}, {"nome": "Leite Lume", "original": "", "un": ""}]}])
        self.assertEqual(r, {"certos": [{"produto": "Leite integral", "linhas": [0, 1]}], "duvidas": [{"linha": 1, "opcoes": ["Leite", "Café", "Pão"]}]})
        self.back = {"certos": None}
        self.assertEqual(self.asks({"acao": "ver", "itens": [{"nome": "Sal"}]}), {"certos": [], "duvidas": []})
        self.asks({"acao": "ver", "itens": [{"nome": "Sal"}] * 300})
        self.assertEqual(len(self.was_done[-1]["itens"]), 300, "a nota inteira")

    def test_comprei_e_desfazer(self):
        with S._LIST_LOCK:
            S._item_list["con-1"] = ("Leite", 1.0, True)
        self.back = {"marcados": ["Leite integral", "Café"], "id": "abc123"}
        r = self.asks({"acao": "comprei", "data": "2026-11-03", "loja": "Loja  da Praça", "total": 28.88,
                       "itens": [{"produto": "Leite integral", "valor": 9.98, "qtd": 2, "linha": 0}, {"produto": "Café", "valor": 18.9, "qtd": 1}]})
        self.assertEqual(r, {"ok": True, "marcados": 2, "id": "abc123"})
        self.assertEqual(self.was_done[-1], {"acao": "nota_comprei", "data": "2026-11-03", "loja": "Loja da Praça", "total": 28.88,
                                        "itens": [{"produto": "Leite integral", "valor": 9.98, "qtd": 2}, {"produto": "Café", "valor": 18.9, "qtd": 1}]})
        self.assertEqual(S._item_list, {}, "o carrinho dos consumíveis pergunta de novo")
        self.back = {"ok": True}
        self.assertEqual(self.asks({"acao": "desfazer", "id": "abc123"}), {"ok": True, "marcados": 0, "id": ""})
        self.assertEqual(self.was_done[-1], {"acao": "nota_desfazer", "id": "abc123"})

    def test_o_que_nao_serve(self):
        for body in (None, {}, {"acao": "apagar"}):
            with self.assertRaises(S.ApiError) as e:
                self.asks(body)
            self.assertEqual(e.exception.status, 400)
        self.back = S.ApiError(400, "Estes itens não estão mais na lista do EconomIA.")
        with self.assertRaises(S.ApiError) as e:
            self.asks({"acao": "comprei", "itens": [{"produto": "Sal"}]})
        self.assertIn("não estão mais", str(e.exception))


if __name__ == "__main__":
    unittest.main()
