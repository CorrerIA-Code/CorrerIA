"""A ligação com os outros apps (o app_link.py): a chave, o endereço, o arquivo na pasta share e quem pode chamar."""
import json
import os
import shutil
import stat
import tempfile
import unittest

from shared import app_link


class TestConnection(unittest.TestCase):
    def setUp(self):
        self.data, self.share = (tempfile.mkdtemp(prefix="ligacao-teste-") for _ in range(2))
        for p in (self.data, self.share):
            self.addCleanup(shutil.rmtree, p, ignore_errors=True)
        self.logs = []
        self.c = self.new_one()
        os.environ.pop("TESTE_URL_INTERNA", None)

    def new_one(self, name="integracao", share=None):
        return app_link.Connection(self.data, share or self.share, name, {"app": "casa", "nome": "Casa"}, "9.9.9", 8099, "TESTE_URL_INTERNA", self.logs.append)

    def tearDown(self):
        os.environ.pop("TESTE_URL_INTERNA", None)

    def test_chave_criada_uma_vez_e_so_para_o_dono(self):
        k = self.c.key()
        self.assertGreaterEqual(len(k), 32)
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(stat.S_IMODE(os.stat(self.c.key_file).st_mode), 0o600)
        self.assertEqual(self.new_one().key(), k, "lida do arquivo")

    def test_chave_curta_e_trocada(self):
        with open(os.path.join(self.data, "integracao.key"), "w") as f:
            f.write("curta")
        self.assertNotEqual(self.c.key(), "curta")

    def test_endereco(self):
        os.environ["TESTE_URL_INTERNA"] = "http://casa.local:8099/"
        self.assertEqual(self.c.own_address(), ("http://casa.local:8099", None))
        os.environ.pop("TESTE_URL_INTERNA")
        url, _ = self.c.own_address()
        self.assertTrue(url.startswith("http://") and url.endswith(":8099"))

    def test_publicar_e_apagar(self):
        os.environ["TESTE_URL_INTERNA"] = "http://g:8099"
        self.c.publish()
        with open(self.c.share_file, encoding="utf-8") as f:
            p = json.load(f)
        self.assertEqual((p["app"], p["versao"], p["url"], p["chave"]), ("casa", "9.9.9", "http://g:8099", self.c.key()))
        self.assertIsNone(p["ip_url"])
        self.assertRegex(p["gravado_em"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$", "com o fuso, como nos outros apps")
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(stat.S_IMODE(os.stat(self.c.share_file).st_mode), 0o600)
        self.c.publish(is_enabled=False)
        self.assertFalse(os.path.exists(self.c.share_file))
        self.c.publish(is_enabled=False)  # de novo: nada a apagar

    def test_o_comeco_igual_ao_dos_outros_apps(self):
        """share/<app>/integracao.json começa igual em todos os apps: app (o id), nome, versao e gravado_em."""
        c = self.new_one()
        c.publish()
        with open(c.share_file, encoding="utf-8") as f:
            p = json.load(f)
        self.assertEqual(list(p)[:2], ["app", "nome"])
        self.assertEqual((p["app"], p["nome"], p["versao"]), ("casa", "Casa", "9.9.9"))
        color = self.new_one("correria")
        color.publish()
        with open(color.share_file, encoding="utf-8") as f:
            self.assertRegex(json.load(f)["gravado_em"], r"T\d\d:\d\d:\d\d$", "o correria.json segue o contrato dele (a hora da casa)")

    def test_publicar_sem_pasta_avisa(self):
        file = os.path.join(self.share, "um-arquivo")
        open(file, "w").close()
        c = self.new_one(share=os.path.join(file, "sub"))
        c.publish()
        self.assertTrue(self.logs and "não consegui gravar" in self.logs[0])

    def test_autorizado(self):
        k = self.c.key()
        self.assertFalse(self.c.authorized({}))
        self.assertFalse(self.c.authorized({"Authorization": k}))
        self.assertFalse(self.c.authorized({"Authorization": "Bearer errada"}))
        self.assertIsNone(self.c.last)
        self.assertTrue(self.c.authorized({"Authorization": f"Bearer {k} ", "X-App": "CronologIA" + "x" * 50}))
        self.assertEqual(self.c.last["app"], ("CronologIA" + "x" * 50)[:40])
        self.assertTrue(self.c.authorized({"Authorization": f"Bearer {k}"}))
        self.assertEqual(self.c.last["app"], "outro módulo")

    def test_the_file_of_another_app(self):
        file = os.path.join(self.share, "outro.json")
        self.assertIsNone(app_link.read_link(file), "sem o arquivo")
        good = {"url": "http://exemplo:8099", "chave": "inventada", "compras": "/api/integracao/compras"}
        for data, route, reads in ((good, None, True), (good, "compras", True), (good, "recebimentos", False), (dict(good, compras="http://fora"), "compras", False), (dict(good, chave=""), None, False),
                                   ({"ip_url": "http://10.0.0.2:8099", "chave": "inventada"}, None, True), ({"chave": "inventada"}, None, False), ([good], None, False)):
            with self.subTest(data=data, route=route):
                with open(file, "w", encoding="utf-8") as f:
                    json.dump(data, f)
                self.assertEqual(app_link.read_link(file, route), data if reads else None)
