"""Qual consumível é o item da lista, o último preço pago, a foto que a pessoa põe num item (o que vale, onde fica, o que sai) e o caminho dela no
backup e no Começar do zero. Dados inventados."""
import base64
import json
import os
import sys
import time
import unittest

from support import APP
from test_api_routes import Rotas
from test_restocking import InventariaFalso

if APP not in sys.path:
    sys.path.insert(0, APP)
from services import purchase_photos as F  # noqa: E402

JPG = b"\xff\xd8\xff\xe0" + b"foto" * 20
EM64 = base64.b64encode(JPG).decode()
CONS = [{"nome": "Xampu Aurora 300 ml", "foto": "a1", "dura_ate": "2026-12-20", "dias": 60}, {"nome": "Xampu Lume 400 ml", "foto": "a2", "dura_ate": "2026-12-10", "dias": 20},
        {"nome": "Xampu Solaris", "dura_ate": "2027-01-10", "dias": 1}, {"nome": "Pasta de dente Lume", "foto": "a4", "tambem": ["Creme dental"]}]


class AsRegras(unittest.TestCase):
    def test_qual_consumivel(self):
        nome = lambda p: (F.acha(p, CONS) or {}).get("nome")  # noqa: E731
        self.assertEqual(nome("Xampu"), "Xampu Lume 400 ml", "o comprado por último, entre os que têm foto")
        self.assertEqual(nome("xampu AURORA 300 ml"), "Xampu Aurora 300 ml", "o do mesmo nome vem antes")
        self.assertEqual(nome("Creme dental"), "Pasta de dente Lume", "pelo outro nome dele")
        self.assertEqual([nome(p) for p in ("Xampu Solaris Extra", "Arroz", "", "Condicionador Lume")], [None] * 4)
        self.assertEqual(F._comprado({"dura_ate": "2026-12-20", "dias": 5}), "2026-12-15")
        self.assertEqual([F._comprado(x) for x in ({}, {"dura_ate": "x", "dias": 1}, {"dura_ate": "2026-12-20"})], [""] * 3)

    def test_o_ultimo_preco(self):
        self.assertEqual(F.ultimo([[["2026-11-02", 9.9, "Mercado Sol"], ["2026-12-01", 10.5]], [["2026-11-20", 8, "Loja Lua"]]]), {"dia": "2026-12-01", "preco": 10.5, "loja": ""})
        self.assertEqual(F.ultimo([[], []]), {})

    def test_a_foto_que_vale(self):
        self.assertEqual(F.le("data:image/jpeg;base64," + EM64), JPG)
        for torta in (None, 3, "", "não é base64", base64.b64encode(b"\x89PNG....").decode(), base64.b64encode(b"\xff\xd8\xff" + b"0" * F.MAX).decode()):
            with self.assertRaises(ValueError):
                F.le(torta)
        with self.assertRaisesRegex(ValueError, "grande demais"):
            F.le("x" * (F.MAX * 2))


class NoServidor(Rotas):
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
        pasta = os.path.join(self.S.SHARE_CASA, "inventario")
        os.makedirs(pasta, exist_ok=True)
        with open(os.path.join(pasta, "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"url": self.inv.url, "chave": self.inv.chave}, f)
        self.S._CONS_GUARDADOS.update(t=0.0, itens=None)
        self.inv.resposta, self.inv.pedidos = (200, {"ligado": True, "consumiveis": [{"id": "a2", "nome": "Xampu Lume 400 ml", "foto": True, "duracao_dias": 30, "dura_ate": "2026-12-30"}]}), []

    def liga(self, **k):
        self.S.gravar_config(dict(self.S.ler_config(), repor={"fotos": True}, **k))

    def test_a_foto_e_o_preco_de_cada_item(self):
        S = self.S
        self.assertEqual(S.fotos_da_lista(["Xampu"], {}), {"tem": True, "ligado": False, "aviso": "", "total": 0, "itens": {}})
        self.assertEqual(self.inv.pedidos, [], "desligado, nada é pedido")
        self.liga()
        S.anotar_pago("Xampu Lume 400 ml", "2026-11-20", 23.9, "Drogaria Sol")
        S.anotar_pago("Sal", "2026-11-21", 3.5, "")
        st, j = self.pede("POST", "/api/fotos-da-lista", {"nomes": ["Xampu", "Sal", "Arroz", 3]})
        self.assertEqual((st, j["total"], j["aviso"]), (200, 1, ""))
        self.assertEqual(j["itens"], {"Xampu": {"foto": "a2", "nome": "Xampu Lume 400 ml", "dia": "2026-11-20", "preco": 23.9, "loja": "Drogaria Sol"}, "Sal": {"dia": "2026-11-21", "preco": 3.5, "loja": ""}})
        self.assertEqual(self.pede("POST", "/api/fotos-da-lista", {"nomes": "x"})[0], 400)
        self.assertEqual(self.pede("POST", "/api/fotos-da-lista", [1])[0], 400)
        S._CONS_GUARDADOS.update(t=0.0, itens=None)
        self.inv.resposta = (200, {"ligado": False, "consumiveis": []})
        self.assertEqual(S.fotos_da_lista(["Xampu"])["aviso"], "Ligue Usar consumíveis no InventarIA.")
        os.remove(os.path.join(S.SHARE_CASA, "inventario", "integracao.json"))
        self.assertEqual(S.fotos_da_lista(["Sal"]), {"tem": False, "ligado": True, "aviso": "", "total": 0, "itens": {"Sal": {"dia": "2026-11-21", "preco": 3.5, "loja": ""}}})

    def test_a_foto_da_pessoa(self):
        S = self.S
        st, j = self.pede("POST", "/api/foto-item", {"foto": EM64})
        self.assertEqual((st, len(j["id"])), (200, 16))
        arq = os.path.join(S.FOTOS_ITEM, j["id"] + ".jpg")
        self.assertEqual(F.abre(S.FOTOS_ITEM, j["id"]), JPG)
        self.assertEqual(self.pede("GET", "/api/foto-item?id=" + j["id"])[0], 200)
        for torto in ("", "../config", "0" * 16):
            self.assertEqual(self.pede("GET", "/api/foto-item?id=" + torto)[0], 404)
        self.assertEqual(self.pede("POST", "/api/foto-item", {"foto": "x"}), (400, {"erro": "Não consegui ler essa foto. Tente outra."}))
        # a que ninguém usa espera dois dias (o Desfazer) e sai; a de um item, da lista ou do histórico, fica
        velha = time.time() - F.SOBRA - 60
        os.utime(arq, (velha, velha))
        S.gravar_config(dict(S.ler_config(), lista=[], historico=[{"produto": "Xampu", "compras": [], "saiu": "2026-12-01", "foto": j["id"]}]))
        outra = self.pede("POST", "/api/foto-item", {"foto": EM64})[1]["id"]
        self.assertTrue(os.path.exists(arq))
        S.gravar_config(dict(S.ler_config(), historico=[]))
        self.pede("POST", "/api/foto-item", {"foto": EM64})
        self.assertEqual((os.path.exists(arq), F.abre(S.FOTOS_ITEM, outra)), (False, JPG))
        antes, F.QUANTAS = F.QUANTAS, 1
        try:
            self.assertIn("já tem 1 fotos", self.pede("POST", "/api/foto-item", {"foto": EM64})[1]["erro"])
        finally:
            F.QUANTAS = antes
        F.guarda, de_antes = (lambda *a: (_ for _ in ()).throw(OSError(28, "sem espaço"))), F.guarda
        try:
            self.assertEqual(self.pede("POST", "/api/foto-item", {"foto": EM64})[0], 507)
        finally:
            F.guarda = de_antes

    def test_o_item_leva_a_foto(self):
        S, cfg = self.S, {"lista": [{"produto": "Xampu", "foto": "a" * 16}], "historico": []}
        S.vai_pro_historico(cfg, cfg["lista"].pop(), "2026-12-01")
        self.assertEqual(cfg["historico"][0]["foto"], "a" * 16)
        S.vai_pro_historico(cfg, {"produto": "Xampu", "foto": "b" * 16}, "2026-12-02")
        self.assertEqual(cfg["historico"][0]["foto"], "b" * 16)
        S._ferr_por({"produto": "xampu"}, cfg, {})
        self.assertEqual(cfg["lista"][0]["foto"], "b" * 16)

    def test_no_backup_e_no_comecar_do_zero(self):
        S = self.S
        fid = F.guarda(S.FOTOS_ITEM, EM64, {})
        solta = F.guarda(S.FOTOS_ITEM, EM64, {})
        S.gravar_config(dict(S.ler_config(), cep="01001-000", lista=[{"produto": "Xampu", "foto": fid}, {"produto": "Sal", "foto": "c" * 16}]))
        nome = S.criar_backup()
        S.zerar()
        self.assertFalse(os.path.exists(S.FOTOS_ITEM))
        S.restaurar_backup(nome)
        self.assertEqual((F.abre(S.FOTOS_ITEM, fid), F.abre(S.FOTOS_ITEM, solta)), (JPG, None), "só a de um item vai no backup")
        self.assertEqual(S.ler_config()["lista"][0]["foto"], fid)

    def test_pelas_ias(self):
        S = self.S
        S.usar_ferramenta("mudar_opcoes", {"foto_do_que_compram": True})
        self.assertIn('"foto_do_que_compram": true', S.usar_ferramenta("opcoes", {}).replace("True", "true"))
        S.usar_ferramenta("mudar_opcoes", {"foto_do_que_compram": False})
        self.assertFalse(S.repor_ligado(S.ler_config(), "fotos"))


if __name__ == "__main__":
    unittest.main()
