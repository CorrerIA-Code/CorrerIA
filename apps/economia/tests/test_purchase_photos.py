"""Qual consumível é o item da lista, o último preço pago, a foto que a pessoa põe num item (o que vale, onde fica, o que sai) e o caminho dela no
backup e no Começar do zero. Dados inventados."""
import base64
import json
import os
import sys
import time
import unittest

from support import APP
from test_api_routes import RouteList
from test_restocking import InventariaFalso

if APP not in sys.path:
    sys.path.insert(0, APP)
from services import purchase_photos as F  # noqa: E402

JPG = b"\xff\xd8\xff\xe0" + b"foto" * 20
EM64 = base64.b64encode(JPG).decode()
CONS = [{"nome": "Xampu Aurora 300 ml", "foto": "a1", "dura_ate": "2026-12-20", "dias": 60}, {"nome": "Xampu Lume 400 ml", "foto": "a2", "dura_ate": "2026-12-10", "dias": 20},
        {"nome": "Xampu Solaris", "dura_ate": "2027-01-10", "dias": 1}, {"nome": "Pasta de dente Lume", "foto": "a4", "tambem": ["Creme dental"]}]


class TheRules(unittest.TestCase):
    def test_qual_consumivel(self):
        name = lambda p: (F.finds(p, CONS) or {}).get("nome")  # noqa: E731
        self.assertEqual(name("Xampu"), "Xampu Lume 400 ml", "o comprado por último, entre os que têm foto")
        self.assertEqual(name("xampu AURORA 300 ml"), "Xampu Aurora 300 ml", "o do mesmo nome vem antes")
        self.assertEqual(name("Creme dental"), "Pasta de dente Lume", "pelo outro nome dele")
        self.assertEqual([name(p) for p in ("Xampu Solaris Extra", "Arroz", "", "Condicionador Lume")], [None] * 4)
        self.assertEqual(F._bought({"dura_ate": "2026-12-20", "dias": 5}), "2026-12-15")
        self.assertEqual([F._bought(x) for x in ({}, {"dura_ate": "x", "dias": 1}, {"dura_ate": "2026-12-20"})], [""] * 3)

    def test_o_ultimo_preco(self):
        self.assertEqual(F.last([[["2026-11-02", 9.9, "Mercado Sol"], ["2026-12-01", 10.5]], [["2026-11-20", 8, "Loja Lua"]]]), {"dia": "2026-12-01", "preco": 10.5, "loja": ""})
        self.assertEqual(F.last([[], []]), {})

    def test_a_foto_que_vale(self):
        self.assertEqual(F.le("data:image/jpeg;base64," + EM64), JPG)
        for pie in (None, 3, "", "não é base64", base64.b64encode(b"\x89PNG....").decode(), base64.b64encode(b"\xff\xd8\xff" + b"0" * F.MAX).decode()):
            with self.assertRaises(ValueError):
                F.le(pie)
        with self.assertRaisesRegex(ValueError, "grande demais"):
            F.le("x" * (F.MAX * 2))


class InServer(RouteList):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.inv = InventariaFalso()

    @classmethod
    def tearDownClass(cls):
        cls.inv.srv.shutdown()
        cls.inv.srv.server_close()
        super().tearDownClass()

    def setUp(self):
        super().setUp()
        folder = os.path.join(self.S.SHARE_HOME, "inventario")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"url": self.inv.url, "chave": self.inv.key}, f)
        self.S._STORED_CONS.update(t=0.0, itens=None)
        self.inv.response, self.inv.requests = (200, {"ligado": True, "consumiveis": [{"id": "a2", "nome": "Xampu Lume 400 ml", "foto": True, "duracao_dias": 30, "dura_ate": "2026-12-30"}]}), []

    def turns_on(self, **k):
        self.S.write_config(dict(self.S.load_config(), repor={"fotos": True}, **k))

    def test_a_foto_e_o_preco_de_cada_item(self):
        S = self.S
        self.assertEqual(S.list_photos(["Xampu"], {}), {"tem": True, "ligado": False, "aviso": "", "total": 0, "itens": {}})
        self.assertEqual(self.inv.requests, [], "desligado, nada é pedido")
        self.turns_on()
        S.note_paid("Xampu Lume 400 ml", "2026-11-20", 23.9, "Drogaria Sol")
        S.note_paid("Sal", "2026-11-21", 3.5, "")
        st, j = self.asks("POST", "/api/fotos-da-lista", {"nomes": ["Xampu", "Sal", "Arroz", 3]})
        self.assertEqual((st, j["total"], j["aviso"]), (200, 1, ""))
        self.assertEqual(j["itens"], {"Xampu": {"foto": "a2", "nome": "Xampu Lume 400 ml", "dia": "2026-11-20", "preco": 23.9, "loja": "Drogaria Sol"}, "Sal": {"dia": "2026-11-21", "preco": 3.5, "loja": ""}})
        self.assertEqual(self.asks("POST", "/api/fotos-da-lista", {"nomes": "x"})[0], 400)
        self.assertEqual(self.asks("POST", "/api/fotos-da-lista", [1])[0], 400)
        S._STORED_CONS.update(t=0.0, itens=None)
        self.inv.response = (200, {"ligado": False, "consumiveis": []})
        self.assertEqual(S.list_photos(["Xampu"])["aviso"], "Ligue Usar consumíveis no InventarIA.")
        os.remove(os.path.join(S.SHARE_HOME, "inventario", "integracao.json"))
        self.assertEqual(S.list_photos(["Sal"]), {"tem": False, "ligado": True, "aviso": "", "total": 0, "itens": {"Sal": {"dia": "2026-11-21", "preco": 3.5, "loja": ""}}})

    def test_a_foto_da_pessoa(self):
        S = self.S
        st, j = self.asks("POST", "/api/foto-item", {"foto": EM64})
        self.assertEqual((st, len(j["id"])), (200, 16))
        file = os.path.join(S.ITEM_PHOTOS, j["id"] + ".jpg")
        self.assertEqual(F.opens(S.ITEM_PHOTOS, j["id"]), JPG)
        self.assertEqual(self.asks("GET", "/api/foto-item?id=" + j["id"])[0], 200)
        for crooked in ("", "../config", "0" * 16):
            self.assertEqual(self.asks("GET", "/api/foto-item?id=" + crooked)[0], 404)
        self.assertEqual(self.asks("POST", "/api/foto-item", {"foto": "x"}), (400, {"erro": "Não consegui ler essa foto. Tente outra."}))
        # a que ninguém usa espera dois dias (o Desfazer) e sai; a de um item, da lista ou do histórico, fica
        stale = time.time() - F.REMAINDER - 60
        os.utime(file, (stale, stale))
        S.write_config(dict(S.load_config(), lista=[], historico=[{"produto": "Xampu", "compras": [], "saiu": "2026-12-01", "foto": j["id"]}]))
        another = self.asks("POST", "/api/foto-item", {"foto": EM64})[1]["id"]
        self.assertTrue(os.path.exists(file))
        S.write_config(dict(S.load_config(), historico=[]))
        self.asks("POST", "/api/foto-item", {"foto": EM64})
        self.assertEqual((os.path.exists(file), F.opens(S.ITEM_PHOTOS, another)), (False, JPG))
        before, F.HOW_MANY_LIST = F.HOW_MANY_LIST, 1
        try:
            self.assertIn("já tem 1 fotos", self.asks("POST", "/api/foto-item", {"foto": EM64})[1]["erro"])
        finally:
            F.HOW_MANY_LIST = before
        F.stashes, from_before = (lambda *a: (_ for _ in ()).throw(OSError(28, "sem espaço"))), F.stashes
        try:
            self.assertEqual(self.asks("POST", "/api/foto-item", {"foto": EM64})[0], 507)
        finally:
            F.stashes = from_before

    def test_o_item_leva_a_foto(self):
        S, cfg = self.S, {"lista": [{"produto": "Xampu", "foto": "a" * 16}], "historico": []}
        S.goes_to_history(cfg, cfg["lista"].pop(), "2026-12-01")
        self.assertEqual(cfg["historico"][0]["foto"], "a" * 16)
        S.goes_to_history(cfg, {"produto": "Xampu", "foto": "b" * 16}, "2026-12-02")
        self.assertEqual(cfg["historico"][0]["foto"], "b" * 16)
        S._tool_put({"produto": "xampu"}, cfg, {})
        self.assertEqual(cfg["lista"][0]["foto"], "b" * 16)

    def test_no_backup_e_no_comecar_do_zero(self):
        S = self.S
        fid = F.stashes(S.ITEM_PHOTOS, EM64, {})
        release = F.stashes(S.ITEM_PHOTOS, EM64, {})
        S.write_config(dict(S.load_config(), cep="01001-000", lista=[{"produto": "Xampu", "foto": fid}, {"produto": "Sal", "foto": "c" * 16}]))
        name = S.create_backup()
        S.reset()
        self.assertFalse(os.path.exists(S.ITEM_PHOTOS))
        S.restore_backup(name)
        self.assertEqual((F.opens(S.ITEM_PHOTOS, fid), F.opens(S.ITEM_PHOTOS, release)), (JPG, None), "só a de um item vai no backup")
        self.assertEqual(S.load_config()["lista"][0]["foto"], fid)

    def test_pelas_ias(self):
        S = self.S
        S.use_tool("mudar_opcoes", {"foto_do_que_compram": True})
        self.assertIn('"foto_do_que_compram": true', S.use_tool("opcoes", {}).replace("True", "true"))
        S.use_tool("mudar_opcoes", {"foto_do_que_compram": False})
        self.assertFalse(S.restock_enabled(S.load_config(), "fotos"))


if __name__ == "__main__":
    unittest.main()
