"""O Adicionar pelo CorrerIA, pelo HTTP com o servidor de verdade: cada pedido da tela pelo ingress diz o endereço dela no navegador
(X-Ingress-Path), que fica em /data/tela.txt e vai para o `tela` do share/inventario/correria.json; os `novos` seguem as opções; um pedido de fora
do ingress ou das rotas dos outros apps não muda nada; e a página abre dentro de um quadro (nada de X-Frame-Options nem frame-ancestors), também
como a janela de cadastro (?novo=<tipo>&janela=1)."""
import json
import os
import time
import unittest

from _boot import AppServer, ServerCase

SCREEN = "/api/hassio_ingress/Tk_teste-0123456789"


class IngressScreen(ServerCase):
    def setUp(self):
        self.app.ok("PUT", "api/settings", {"correria": True, "consumiveis": False, "bens": True})

    def tearDown(self):
        self.app.ok("PUT", "api/settings", {"correria": False})

    def info(self, app=None):
        with open((app or self.app).path("share", "correria.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_abrir_a_tela_grava_o_endereco(self):
        st, _, _html = self.app.get("", headers={"X-Ingress-Path": SCREEN})
        self.assertEqual(st, 200)
        self.assertEqual(self.info()["tela"], SCREEN)
        with open(self.app.path("data", "tela.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), SCREEN)
        # o token muda (o Home Assistant reiniciou): o arquivo acompanha no pedido seguinte
        self.app.get("api/rev", headers={"X-Ingress-Path": "/api/hassio_ingress/Outro_token_987"})
        self.assertEqual(self.info()["tela"], "/api/hassio_ingress/Outro_token_987")
        self.app.get("api/rev", headers={"X-Ingress-Path": SCREEN})

    def test_o_cabecalho_novo_do_home_assistant(self):
        """O X-Forwarded-Prefix (só ele no Home Assistant 2027.12) vale quando o X-Ingress-Path não vem."""
        new_item = "/api/hassio_ingress/Prefixo_novo_123"
        self.app.get("api/rev", headers={"X-Forwarded-Prefix": new_item})
        self.assertEqual(self.info()["tela"], new_item)
        self.app.get("api/rev", headers={"X-Ingress-Path": SCREEN, "X-Forwarded-Prefix": new_item})
        self.assertEqual(self.info()["tela"], SCREEN, "com os dois, o de sempre")

    def test_as_rotas_dos_outros_apps_nao_mudam_o_endereco(self):
        self.app.get("", headers={"X-Ingress-Path": SCREEN})
        key = self.info()["chave"]
        st, _, _ = self.app.get("api/integracao/ferramentas", headers={"Authorization": f"Bearer {key}", "X-Ingress-Path": "/api/hassio_ingress/Do_CorrerIA_000"})
        self.assertEqual(st, 200)
        self.assertEqual(self.info()["tela"], SCREEN, "o CorrerIA chama pela rede dos apps, não pela tela")

    def test_novos_seguem_as_opcoes(self):
        self.assertEqual([n["tipo"] for n in self.info()["novos"]], ["item", "catalog", "bem", "comodo", "categoria", "venda", "cupom"])
        self.app.ok("PUT", "api/settings", {"consumiveis": True})
        self.assertEqual(self.info()["novos"], [{"tipo": "item", "nome": "Item", "ic": "package"}, {"tipo": "catalog", "nome": "Catalogar itens com IA", "ic": "sparkles"},
                                                {"tipo": "bem", "nome": "Bem", "ic": "car"},
                                                {"tipo": "consumivel", "nome": "Consumível", "ic": "droplet"}, {"tipo": "comodo", "nome": "Cômodo", "ic": "door-open"},
                                                {"tipo": "categoria", "nome": "Categoria", "ic": "layers"}, {"tipo": "venda", "nome": "Item à venda", "ic": "tag"},
                                                {"tipo": "gosto", "nome": "Gostos", "ic": "heart"},
                                                {"tipo": "cupom", "nome": "Nota fiscal", "ic": "receipt"}])
        self.app.ok("PUT", "api/settings", {"bens": False, "itens": False})
        self.assertEqual([n["tipo"] for n in self.info()["novos"]], ["consumivel", "categoria", "gosto", "cupom"], "sem os itens da casa e sem os bens, o Consumível, a Categoria, os Gostos e o Cupom")
        self.app.ok("PUT", "api/settings", {"bens": True, "itens": True})

    def test_a_pagina_abre_num_quadro(self):
        for full_path in ("", "?novo=bem&janela=1", "app.js", "style.css"):
            with self.subTest(caminho=full_path):
                st, h, _out = self.app.get(full_path)
                self.assertEqual(st, 200)
                self.assertNotIn("X-Frame-Options", h)
                csp = h.get("Content-Security-Policy", "")
                self.assertNotIn("frame-ancestors 'none'", csp)
                if full_path in ("", "?novo=bem&janela=1"):
                    self.assertIn("frame-ancestors 'self'", csp)
        self.assertIn(b'<script src="app.js', self.app.get("?novo=bem&janela=1")[2], "a janela de cadastro é a página do app")


class OutsideIngress(unittest.TestCase):
    def test_fora_do_ingress_403_e_o_endereco_nao_fica(self):
        app = AppServer(dev=False)  # só o Supervisor entra; o teste chama de 127.0.0.1
        self.addCleanup(app.stop)
        st, _, _ = app.get("api/data", headers={"X-Ingress-Path": SCREEN})
        self.assertEqual(st, 403)
        time.sleep(0.1)
        with self.assertRaises(FileNotFoundError):
            open(app.path("data", "tela.txt"), encoding="utf-8").close()

    def test_pelo_ingress_fora_do_modo_dev(self):
        app = AppServer(dev=False, env={"INV_ALLOW": "127.0.0.1"})
        self.addCleanup(app.stop)
        app.ok("PUT", "api/settings", {"correria": True}, headers={"X-Ingress-Path": SCREEN})
        with open(app.path("share", "correria.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["tela"], SCREEN)
        # reiniciado: o endereço guardado volta para o arquivo, antes de a tela ser aberta de novo
        app.stop(clean=False)
        os.remove(app.path("share", "correria.json"))
        app2 = AppServer(dev=False, env={"INV_ALLOW": "127.0.0.1"}, root=app.root)
        self.addCleanup(app2.stop)
        end = time.time() + 10
        info = {}
        while time.time() < end and info.get("versao") is None:
            try:
                with open(app2.path("share", "correria.json"), encoding="utf-8") as f:
                    info = json.load(f)
            except (OSError, ValueError):
                time.sleep(0.05)
        self.assertEqual(info.get("tela"), SCREEN)
