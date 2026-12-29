"""Quem abre este app (o access_control.py, igual nos cinco apps em Python): quem pode, a escolha de quem administra, o Home Assistant fora do ar,
o nome no menu e o que os outros apps leem. Casa inventada; o Home Assistant é de mentira."""
import glob
import json
import os
import shutil
import tempfile
import unittest
import unittest.mock as mock

from shared import access_control as A

APPS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "apps")

LOGINS = [{"id": "u-ana", "name": "ana", "is_owner": True, "is_active": True, "group_ids": []},
          {"id": "u-beto", "name": "beto", "is_active": True, "group_ids": ["system-users"]},
          {"id": "u-carla", "username": "carla", "is_active": True, "group_ids": ["system-admin"]},
          {"id": "u-tablet", "name": "Tablet da sala", "is_active": True, "group_ids": ["system-users"]},
          {"id": "u-velho", "name": "Antigo", "is_active": False, "group_ids": ["system-admin"]},
          {"id": "u-ha", "name": "Supervisor", "is_active": True, "system_generated": True, "group_ids": ["system-admin"]}]
PESSOAS = {"storage": [{"id": "ana", "name": "Ana", "user_id": "u-ana"}, {"id": "davi", "name": "Davi"}], "config": [{"name": "Beto", "user_id": "u-beto"}]}


class Casa(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.share = os.path.join(self.dir, "share")
        os.makedirs(os.path.join(self.dir, "data"))
        self.logins, self.paineis, self.pedidos, self.fora = [dict(u) for u in LOGINS], {"a1b2_app": {"require_admin": False}}, [], False

    def ws(self, c):
        self.pedidos.append(c)
        if self.fora:
            raise OSError("fora do ar")
        t = c["type"]
        if t == "frontend/update_panel":
            self.paineis[c["url_path"]]["require_admin"] = bool(c["require_admin"])
        return {"config/auth/list": self.logins, "person/list": PESSOAS, "get_panels": self.paineis}.get(t)

    def acesso(self, todos=False, **k):
        return A.Acesso(os.path.join(self.dir, "data"), self.share, "app", self.ws, todos=todos, maquina="a1b2-app", **k)

    def publicado(self):
        with open(os.path.join(self.share, "app", "acesso.json"), encoding="utf-8") as f:
            return json.load(f)


class QuemPode(Casa):
    def test_so_quem_administra(self):
        a = self.acesso()
        self.assertEqual([a.pode(x) for x in ("u-ana", "u-carla", "u-beto", "u-tablet", "u-velho", "u-outro", "")], [True, True, False, False, False, False, False])

    def test_todos(self):
        a = self.acesso(todos=True)
        self.assertTrue(all(a.pode(x) for x in ("u-ana", "u-beto", "", None)))
        self.assertEqual(self.pedidos, [], "sem perguntar nada ao Home Assistant")

    def test_a_previa_e_os_testes(self):
        self.assertTrue(self.acesso(dev=True).pode(""))

    def test_quem_passou_a_administrar(self):
        a = self.acesso()
        self.assertFalse(a.pode("u-beto"))
        self.logins[1]["group_ids"] = ["system-admin"]
        self.assertFalse(a.pode("u-beto"), "a lista tem poucos segundos")
        a._em -= A.DE_NOVO + 1
        self.assertTrue(a.pode("u-beto"))

    def test_quem_acabou_de_ser_cadastrado(self):
        a = self.acesso()
        self.assertFalse(a.pode("u-beto"))
        self.logins.append({"id": "u-davi", "name": "Davi", "is_active": True, "group_ids": ["system-admin"]})
        a._em -= A.NOVATO + 1
        self.assertFalse(a.pode("u-beto"), "de quem já está na lista, ela vale mais")
        self.assertNotIn("u-davi", [u["id"] for u in a.logins()])
        self.assertTrue(a.pode("u-davi"), "um login que a lista não tem: lida de novo na hora")

    def test_o_home_assistant_fora_do_ar(self):
        self.acesso().mudar("u-ana", {"quem": ["u-beto"]})
        self.fora = True
        a = self.acesso()
        self.assertEqual([a.pode(x) for x in ("u-ana", "u-beto", "u-tablet")], [True, True, None], "quem administra e quem foi escolhido seguem entrando")
        with self.assertRaises(A.ErroAcesso) as cm:
            a.estado("u-ana")
        self.assertEqual((cm.exception.status, cm.exception.frase), (503, A.NAO_SEI))
        with self.assertRaises(A.ErroAcesso):
            a.estado("u-tablet")

    def test_cada_pedido_da_tela(self):
        a = self.acesso()
        com = lambda q: {"X-Remote-User-Id": q}  # noqa: E731
        self.assertEqual([a.barra(com("u-ana"), A.INGRESS), a.barra(com("u-beto"), A.INGRESS), a.barra({}, "::ffff:" + A.INGRESS)], [None, (403, A.NAO_PODE), (403, A.NAO_PODE)])
        self.assertIsNone(a.barra({}, "127.0.0.1"), "o próprio aparelho")
        self.fora = True
        self.assertEqual(self.acesso().barra(com("u-tablet"), A.INGRESS), (503, A.NAO_SEI))

    def test_um_arquivo_estragado(self):
        for t in ("{", "[]", '{"todos": 3, "quem": "x"}'):
            with open(os.path.join(self.dir, "data", "acesso.json"), "w", encoding="utf-8") as f:
                f.write(t)
            self.assertEqual([self.acesso().pode(x) for x in ("u-ana", "u-beto")], [True, False], t)


class AEscolha(Casa):
    def test_o_que_a_tela_mostra(self):
        a = self.acesso()
        self.assertEqual(a.estado("u-beto"), {"administra": False})
        e = a.estado("u-ana")
        self.assertEqual((e["administra"], e["todos"]), (True, False))
        self.assertEqual(e["logins"], [{"id": "u-ana", "nome": "Ana", "admin": True, "pode": True}, {"id": "u-beto", "nome": "Beto", "admin": False, "pode": False},
                                       {"id": "u-carla", "nome": "carla", "admin": True, "pode": True}, {"id": "u-tablet", "nome": "Tablet da sala", "admin": False, "pode": False}])

    def test_mudar(self):
        a = self.acesso()
        e = a.mudar("u-ana", {"quem": ["u-beto", "u-beto"]})
        self.assertEqual([u["id"] for u in e["logins"] if u["pode"]], ["u-ana", "u-beto", "u-carla"])
        self.assertEqual([a.pode("u-beto"), a.pode("u-tablet")], [True, False])
        self.assertEqual([self.acesso().pode("u-beto"), self.acesso().pode("u-tablet")], [True, False], "guardado")
        a.mudar("u-ana", {"todos": True})
        self.assertTrue(self.acesso().pode("u-tablet"))
        self.assertEqual(self.acesso().quem, ["u-beto"], "a escolha de antes volta com o Só alguns")

    def test_as_recusas(self):
        a = self.acesso()
        for quem, corpo, status in (("u-beto", {"todos": True}, 403), ("u-ana", {"todos": "sim"}, 400), ("u-ana", {"quem": ["u-outro"]}, 400), ("u-ana", {"quem": "u-beto"}, 400), ("u-ana", {"quem": [3]}, 400)):
            with self.assertRaises(A.ErroAcesso) as cm:
                a.mudar(quem, corpo)
            self.assertEqual(cm.exception.status, status)
        self.assertEqual((a.mudar("u-ana", None)["todos"], a.quem), (False, []))

    def test_um_login_que_saiu_da_casa(self):
        self.acesso().mudar("u-ana", {"quem": ["u-beto"]})
        del self.logins[1]
        a = self.acesso()
        self.assertEqual(a.mudar("u-ana", {"quem": ["u-beto", "u-tablet"]})["logins"][-1]["pode"], True)
        self.assertEqual(a.quem, ["u-tablet"])


class ForaDaqui(Casa):
    def test_os_outros_apps_leem_quem_abre(self):
        self.assertTrue(A.abre(self.share, "app", "u-beto"), "um app de antes: sim")
        a = self.acesso()
        a.mudar("u-ana", {"quem": ["u-beto"]})
        self.assertNotIn("u-beto", json.dumps(self.publicado()), "só o começo do sha256")
        self.assertEqual([A.abre(self.share, "app", x) for x in ("u-ana", "u-beto", "u-carla", "u-tablet", "", None)], [True, True, True, False, False, False])
        a.mudar("u-ana", {"todos": True})
        self.assertEqual(self.publicado(), {"versao": 1, "todos": True, "quem": []})
        self.assertTrue(A.abre(self.share, "app", "u-tablet"))

    def test_o_nome_no_menu(self):
        a = self.acesso()
        a.conferir()
        self.assertTrue(self.paineis["a1b2_app"]["require_admin"], "só quem administra abre: o nome some do menu dos outros")
        a.mudar("u-ana", {"quem": ["u-beto"]})
        self.assertFalse(self.paineis["a1b2_app"]["require_admin"])
        a.mudar("u-ana", {"quem": ["u-carla"]})
        self.assertTrue(self.paineis["a1b2_app"]["require_admin"], "quem administra não conta")
        n = len(self.pedidos)
        a.conferir()
        self.assertEqual(len(self.pedidos), n, "só de tempos em tempos")

    def test_num_app_de_todos_o_menu_fica_como_esta(self):
        self.paineis["a1b2_app"]["require_admin"] = True
        a = self.acesso(todos=True)
        a.conferir()
        self.assertTrue(self.paineis["a1b2_app"]["require_admin"], "ninguém mexeu aqui: vale o que está no Home Assistant")
        self.assertEqual(self.publicado()["todos"], True)
        a.mudar("u-ana", {"todos": True})
        self.assertFalse(self.paineis["a1b2_app"]["require_admin"])

    def test_sem_o_painel_e_num_home_assistant_de_antes(self):
        self.paineis = {}
        self.acesso().conferir()
        with mock.patch.object(self, "ws", side_effect=OSError("comando desconhecido")):
            self.acesso().painel()
        A.Acesso(os.path.join(self.dir, "data"), self.share, "app", self.ws, maquina="localhost", todos=False).painel()

    def test_quem_administra_mudou(self):
        a = self.acesso()
        a.conferir()
        self.logins[1]["group_ids"] = ["system-admin"]
        a.conferir(cada=0)
        self.assertTrue(A.abre(self.share, "app", "u-beto"))

    def test_sem_a_pasta_share(self):
        with mock.patch.object(A.os, "makedirs", side_effect=OSError("não")):
            self.acesso().publicar()

    def test_a_pagina_de_quem_nao_pode(self):
        t = A.pagina("App <b>")
        self.assertIn(A.NAO_PODE, t)
        self.assertIn("App &lt;b&gt;", t)
        self.assertIn("nas Opções do módulo", t)
        self.assertNotIn("nas Opções do módulo", A.pagina("App", A.NAO_SEI))

    def test_a_protecao_do_app_deixa_ler_o_dos_outros(self):
        """O Home Assistant barra o que não está no apparmor.txt: sem isto, o caminho para um app fechado continuava na tela."""
        perfis = glob.glob(os.path.join(APPS, "*", "apparmor.txt"))
        self.assertGreaterEqual(len(perfis), 5)
        for arq in perfis:
            with self.subTest(arq), open(arq, encoding="utf-8") as f:
                self.assertRegex(f.read(), r"/share/\*/\{[a-z,]*\bacesso\b[a-z,]*\}\.json r,")

    def test_o_laco_confere_de_minuto_em_minuto(self):
        """Quem administra pode mudar, e o menu do Home Assistant também."""
        a = A.Acesso.__new__(A.Acesso)
        with mock.patch.object(A.time, "sleep", side_effect=[None, KeyboardInterrupt]) as dorme, mock.patch.object(a, "conferir", create=True) as c, self.assertRaises(KeyboardInterrupt):
            a.laco()
        self.assertEqual((c.call_count, dorme.call_args.args), (2, (60,)))
