"""O Adicionar pelo CorrerIA: o share/inventario/correria.json diz `tela` (o endereço desta tela no navegador, o X-Ingress-Path do ingress, guardado
em /data/tela.txt com 600) e `novos` (o que o + daqui cria, na ordem do menu, só o que está ligado). Sem servidor: a CorrerIAConnection e as
Configurações (r_settings) chamadas direto."""
import json
import os
import stat
import threading
from unittest import mock

from _boot import UnitBase, server as S

SCREEN = "/api/hassio_ingress/AbC-123_xyz789"


class NewOnes(UnitBase):
    def kinds(self):
        return [n["tipo"] for n in S.correria_new()]

    def test_de_inicio_item_bem_comodo_e_venda(self):
        # de início: itens da casa e bens ligados, consumíveis desligados
        self.assertEqual(S.correria_new(), [
            {"tipo": "item", "nome": "Item", "ic": "package"},
            {"tipo": "catalog", "nome": "Catalogar itens com IA", "ic": "sparkles"},  # Com a IA ligada (de início)
            {"tipo": "bem", "nome": "Bem", "ic": "car"},
            {"tipo": "comodo", "nome": "Cômodo", "ic": "door-open"},
            {"tipo": "categoria", "nome": "Categoria", "ic": "layers"},
            {"tipo": "venda", "nome": "Item à venda", "ic": "tag"},  # O Pôr à venda
            {"tipo": "cupom", "nome": "Nota fiscal", "ic": "receipt"},  # 1.196.0 / 1.216.0
        ])

    def test_consumivel_so_com_os_consumiveis_ligados_na_ordem_do_menu(self):
        self.store.settings["consumiveis"] = True
        self.assertEqual(self.kinds(), ["item", "catalog", "bem", "consumivel", "comodo", "categoria", "venda", "gosto", "cupom"], "como no menu do +: item, catalogar, bem, consumível; o cômodo no fim")
        self.assertEqual(S.correria_new()[3], {"tipo": "consumivel", "nome": "Consumível", "ic": "droplet"})

    def test_gostos_com_a_tela_amados_e_odiados(self):
        # Com a mesma condição da tela Amados e odiados, os consumíveis ligados. Um só, os Gostos
        self.assertNotIn("gosto", self.kinds(), "de início, sem os consumíveis, sem os Gostos")
        self.store.settings["consumiveis"] = True
        self.assertEqual(S.correria_new()[-2], {"tipo": "gosto", "nome": "Gostos", "ic": "heart"}, "depois do item à venda")
        self.assertNotIn("amado", self.kinds())
        self.assertNotIn("odiado", self.kinds())
        self.store.settings.update(itens=False, bens=False)
        self.assertEqual(self.kinds(), ["consumivel", "categoria", "gosto", "cupom"], "só com os consumíveis, também a Categoria e os Gostos")

    def test_catalogar_so_com_os_itens_e_a_ia(self):
        self.assertIn("catalog", self.kinds())
        self.store.settings["ai"] = False
        self.assertNotIn("catalog", self.kinds(), "sem a IA")
        self.store.settings.update(ai=True, itens=False)
        self.assertNotIn("catalog", self.kinds(), "sem os itens da casa")

    def test_opcao_desligada_some(self):
        self.store.settings.update(consumiveis=True, bens=False)
        self.assertEqual(self.kinds(), ["item", "catalog", "consumivel", "comodo", "categoria", "venda", "gosto", "cupom"], "sem os bens, sem Bem")
        self.store.settings.update(itens=False, bens=True)
        self.assertEqual(self.kinds(), ["bem", "consumivel", "categoria", "venda", "gosto", "cupom"], "sem os itens da casa, sem Item, sem Catalogar e sem Cômodo")
        self.store.settings.update(itens=False, bens=False)
        self.assertEqual(self.kinds(), ["consumivel", "categoria", "gosto", "cupom"], "1.142.0: só os consumíveis, sem o item à venda (um consumível não vai à venda)")

    def test_formato_do_contrato(self):
        self.store.settings["consumiveis"] = True
        for n in S.correria_new():
            self.assertRegex(n["tipo"], r"^[a-z_]{1,20}$")
            self.assertTrue(0 < len(n["nome"]) <= 30)
            self.assertRegex(n["ic"], r"^[a-z0-9-]{1,30}$")
        self.assertLessEqual(len(S.correria_new()), 12)


class Screen(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings["correria"] = True
        self.c = S.CORRERIA

    def info(self):
        with open(self.c.share_file, encoding="utf-8") as f:
            return json.load(f)

    def test_sem_saber_ainda_sem_a_chave(self):
        S.correria_publish()
        self.assertNotIn("tela", self.info(), "o app nunca foi aberto: sem o tela")
        self.assertEqual(self.c.screen(), "")

    def test_o_cabecalho_do_ingress_vai_para_o_arquivo(self):
        S.correria_publish()
        self.c.invoice_screen(SCREEN + "/")
        self.assertEqual(self.info()["tela"], SCREEN, "sem a barra do fim")
        with open(self.c.screen_file, encoding="utf-8") as f:
            self.assertEqual(f.read(), SCREEN)
        if os.name != "nt":  # a permissão 600 só vale no Linux (o Home Assistant)
            self.assertEqual(stat.S_IMODE(os.stat(self.c.screen_file).st_mode), 0o600)

    def test_regrava_so_quando_muda(self):
        self.c.invoice_screen(SCREEN)
        self.assertEqual(self.info()["tela"], SCREEN)
        with mock.patch.object(S, "correria_publish") as pub:
            self.c.invoice_screen(SCREEN)
            self.c.invoice_screen(SCREEN + "/")
            pub.assert_not_called()
            self.c.invoice_screen("/api/hassio_ingress/OutroToken9876")
            pub.assert_called_once()
        self.c.invoice_screen(SCREEN)  # e de volta: grava de novo
        self.assertEqual(self.info()["tela"], SCREEN)

    def test_cabecalho_que_nao_e_do_ingress_fica_de_fora(self):
        for bad in (None, "", "/", "/api/hassio_ingress/", "/api/hassio_ingress/curto", "/outro/AbC-123_xyz789", "https://x/api/hassio_ingress/AbC-123_xyz789",
                     SCREEN + "/../data", SCREEN + "?a=1", "/api/hassio_ingress/" + "a" * 129):
            with self.subTest(ruim=bad):
                self.c.invoice_screen(bad)
                self.assertEqual(self.c.screen(), "")
        self.assertFalse(os.path.exists(self.c.screen_file))

    def test_guardado_vale_depois_de_reiniciar(self):
        self.c.invoice_screen(SCREEN)
        another = S.correria_connection()  # o app reiniciado
        self.assertEqual(another.screen(), SCREEN)
        another.publish(True)
        self.assertEqual(self.info()["tela"], SCREEN)

    def test_arquivo_estragado_e_ignorado(self):
        os.makedirs(S.DATA_DIR, exist_ok=True)
        with open(os.path.join(S.DATA_DIR, "tela.txt"), "w", encoding="utf-8") as f:
            f.write("http://fora/do/ingress")
        self.assertEqual(S.correria_connection().screen(), "")

    def test_sem_conseguir_guardar_ainda_vale_ate_reiniciar(self):
        with mock.patch.object(S, "write_private", side_effect=OSError("disco cheio")) as w, \
                mock.patch.object(S, "correria_publish") as pub, self.assertLogs("inventaria", "WARNING") as logs:
            self.c.invoice_screen(SCREEN)
        self.assertEqual(w.call_count, 1)
        pub.assert_called_once()
        self.assertEqual(self.c.screen(), SCREEN)
        self.assertIn("endereço da tela", logs.output[0])

    def test_desligado_guarda_mas_nao_grava_o_arquivo(self):
        self.store.settings["correria"] = False
        self.c.invoice_screen(SCREEN)
        self.assertFalse(os.path.exists(self.c.share_file))
        self.assertTrue(os.path.exists(self.c.screen_file), "ligar depois já sabe o endereço")
        self.store.settings["correria"] = True
        S.correria_publish()
        self.assertEqual(self.info()["tela"], SCREEN)

    def test_varios_pedidos_juntos_gravam_um_arquivo_inteiro(self):
        # ao abrir, a tela pede vários arquivos ao mesmo tempo, todos com o endereço novo
        ts = [threading.Thread(target=self.c.invoice_screen, args=(SCREEN,)) for _ in range(12)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.assertEqual(self.info()["tela"], SCREEN)
        self.assertFalse(os.path.exists(self.c.share_file + ".tmp"))


class Configurations(UnitBase):
    """Ligar e desligar um tipo grava o correria.json de novo na hora (os novos)."""

    def setUp(self):
        super().setUp()
        self.store.settings["correria"] = True

    def new_ones(self):
        with open(S.CORRERIA.share_file, encoding="utf-8") as f:
            return [n["tipo"] for n in json.load(f)["novos"]]

    def test_ligar_os_consumiveis_regrava(self):
        S.correria_publish()
        self.assertEqual(self.new_ones(), ["item", "catalog", "bem", "comodo", "categoria", "venda", "cupom"])
        S.apply_settings({"consumiveis": True})
        self.assertEqual(self.new_ones(), ["item", "catalog", "bem", "consumivel", "comodo", "categoria", "venda", "gosto", "cupom"])
        S.apply_settings({"bens": False})
        self.assertEqual(self.new_ones(), ["item", "catalog", "consumivel", "comodo", "categoria", "venda", "gosto", "cupom"])

    def test_outra_opcao_nao_regrava(self):
        S.correria_publish()
        with mock.patch.object(S, "correria_publish") as pub:
            S.apply_settings({"accent": "verde", "accent_daily": True})  # As Zonas vão no recursos e regravam
            pub.assert_not_called()
            S.apply_settings({"itens": True})
            pub.assert_called_once()
