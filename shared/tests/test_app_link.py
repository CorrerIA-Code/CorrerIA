"""A ligação com os outros apps (o app_link.py): a chave, o endereço, o arquivo na pasta share e quem pode chamar."""
import json
import os
import shutil
import stat
import tempfile
import unittest

from shared import app_link


class TestConexao(unittest.TestCase):
    def setUp(self):
        self.data, self.share = (tempfile.mkdtemp(prefix="ligacao-teste-") for _ in range(2))
        for p in (self.data, self.share):
            self.addCleanup(shutil.rmtree, p, ignore_errors=True)
        self.logs = []
        self.c = self.nova()
        os.environ.pop("TESTE_URL_INTERNA", None)

    def nova(self, nome="integracao", share=None):
        return app_link.Conexao(self.data, share or self.share, nome, {"app": "casa", "nome": "Casa"}, "9.9.9", 8099, "TESTE_URL_INTERNA", self.logs.append)

    def tearDown(self):
        os.environ.pop("TESTE_URL_INTERNA", None)

    def test_chave_criada_uma_vez_e_so_para_o_dono(self):
        k = self.c.chave()
        self.assertGreaterEqual(len(k), 32)
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(stat.S_IMODE(os.stat(self.c.arq_chave).st_mode), 0o600)
        self.assertEqual(self.nova().chave(), k, "lida do arquivo")

    def test_chave_curta_e_trocada(self):
        with open(os.path.join(self.data, "integracao.key"), "w") as f:
            f.write("curta")
        self.assertNotEqual(self.c.chave(), "curta")

    def test_endereco(self):
        os.environ["TESTE_URL_INTERNA"] = "http://casa.local:8099/"
        self.assertEqual(self.c.endereco(), ("http://casa.local:8099", None))
        os.environ.pop("TESTE_URL_INTERNA")
        url, _ = self.c.endereco()
        self.assertTrue(url.startswith("http://") and url.endswith(":8099"))

    def test_publicar_e_apagar(self):
        os.environ["TESTE_URL_INTERNA"] = "http://g:8099"
        self.c.publicar()
        with open(self.c.arq_share, encoding="utf-8") as f:
            p = json.load(f)
        self.assertEqual((p["app"], p["versao"], p["url"], p["chave"]), ("casa", "9.9.9", "http://g:8099", self.c.chave()))
        self.assertIsNone(p["ip_url"])
        self.assertRegex(p["gravado_em"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$", "com o fuso, como nos outros apps")
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(stat.S_IMODE(os.stat(self.c.arq_share).st_mode), 0o600)
        self.c.publicar(ligado=False)
        self.assertFalse(os.path.exists(self.c.arq_share))
        self.c.publicar(ligado=False)  # de novo: nada a apagar

    def test_o_comeco_igual_ao_dos_outros_apps(self):
        """share/<app>/integracao.json começa igual em todos os apps: app (o id), nome, versao e gravado_em."""
        c = self.nova()
        c.publicar()
        with open(c.arq_share, encoding="utf-8") as f:
            p = json.load(f)
        self.assertEqual(list(p)[:2], ["app", "nome"])
        self.assertEqual((p["app"], p["nome"], p["versao"]), ("casa", "Casa", "9.9.9"))
        cor = self.nova("correria")
        cor.publicar()
        with open(cor.arq_share, encoding="utf-8") as f:
            self.assertRegex(json.load(f)["gravado_em"], r"T\d\d:\d\d:\d\d$", "o correria.json segue o contrato dele (a hora da casa)")

    def test_publicar_sem_pasta_avisa(self):
        arquivo = os.path.join(self.share, "um-arquivo")
        open(arquivo, "w").close()
        c = self.nova(share=os.path.join(arquivo, "sub"))
        c.publicar()
        self.assertTrue(self.logs and "não consegui gravar" in self.logs[0])

    def test_autorizado(self):
        k = self.c.chave()
        self.assertFalse(self.c.autorizado({}))
        self.assertFalse(self.c.autorizado({"Authorization": k}))
        self.assertFalse(self.c.autorizado({"Authorization": "Bearer errada"}))
        self.assertIsNone(self.c.ultimo)
        self.assertTrue(self.c.autorizado({"Authorization": f"Bearer {k} ", "X-App": "CronologIA" + "x" * 50}))
        self.assertEqual(self.c.ultimo["app"], ("CronologIA" + "x" * 50)[:40])
        self.assertTrue(self.c.autorizado({"Authorization": f"Bearer {k}"}))
        self.assertEqual(self.c.ultimo["app"], "outro módulo")
