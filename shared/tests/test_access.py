"""Quem abre este app (o access_control.py, igual nos cinco apps em Python): quem pode, a escolha de quem administra, o Home Assistant fora do ar,
o nome no menu e o que os outros apps leem. Casa inventada; o Home Assistant é de mentira."""
import glob
import json
import os
import re
import shutil
import tempfile
import unittest
import unittest.mock as mock

from shared import access_control as A

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APPS = os.path.join(ROOT, "apps")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


LOGINS = [{"id": "u-ana", "name": "ana", "is_owner": True, "is_active": True, "group_ids": []},
          {"id": "u-beto", "name": "beto", "is_active": True, "group_ids": ["system-users"]},
          {"id": "u-carla", "username": "carla", "is_active": True, "group_ids": ["system-admin"]},
          {"id": "u-tablet", "name": "Tablet da sala", "is_active": True, "group_ids": ["system-users"]},
          {"id": "u-velho", "name": "Antigo", "is_active": False, "group_ids": ["system-admin"]},
          {"id": "u-ha", "name": "Supervisor", "is_active": True, "system_generated": True, "group_ids": ["system-admin"]}]
PEOPLE_LIST = {"storage": [{"id": "ana", "name": "Ana", "user_id": "u-ana"}, {"id": "davi", "name": "Davi"}], "config": [{"name": "Beto", "user_id": "u-beto"}]}


class Home(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.share = os.path.join(self.dir, "share")
        os.makedirs(os.path.join(self.dir, "data"))
        self.logins, self.panels, self.requests, self.outside = [dict(u) for u in LOGINS], {"a1b2_app": {"require_admin": False}}, [], False

    def ws(self, c):
        self.requests.append(c)
        if self.outside:
            raise OSError("fora do ar")
        t = c["type"]
        if t == "frontend/update_panel":
            self.panels[c["url_path"]]["require_admin"] = bool(c["require_admin"])
        return {"config/auth/list": self.logins, "person/list": PEOPLE_LIST, "get_panels": self.panels}.get(t)

    def access(self, all_items=False, **k):
        return A.Access(os.path.join(self.dir, "data"), self.share, "app", self.ws, all_items=all_items, machine="a1b2-app", **k)

    def was_published(self):
        with open(os.path.join(self.share, "app", "acesso.json"), encoding="utf-8") as f:
            return json.load(f)


class WhoCan(Home):
    def test_so_quem_administra(self):
        a = self.access()
        self.assertEqual([a.can(x) for x in ("u-ana", "u-carla", "u-beto", "u-tablet", "u-velho", "u-outro", "")], [True, True, False, False, False, False, False])

    def test_todos(self):
        a = self.access(all_items=True)
        self.assertTrue(all(a.can(x) for x in ("u-ana", "u-beto", "", None)))
        self.assertEqual(self.requests, [], "sem perguntar nada ao Home Assistant")

    def test_a_previa_e_os_testes(self):
        self.assertTrue(self.access(dev=True).can(""))

    def test_quem_passou_a_administrar(self):
        a = self.access()
        self.assertFalse(a.can("u-beto"))
        self.logins[1]["group_ids"] = ["system-admin"]
        self.assertFalse(a.can("u-beto"), "a lista tem poucos segundos")
        a._at -= A.AGAIN + 1
        self.assertTrue(a.can("u-beto"))

    def test_quem_acabou_de_ser_cadastrado(self):
        a = self.access()
        self.assertFalse(a.can("u-beto"))
        self.logins.append({"id": "u-davi", "name": "Davi", "is_active": True, "group_ids": ["system-admin"]})
        a._at -= A.NEWCOMER + 1
        self.assertFalse(a.can("u-beto"), "de quem já está na lista, ela vale mais")
        self.assertNotIn("u-davi", [u["id"] for u in a.logins()])
        self.assertTrue(a.can("u-davi"), "um login que a lista não tem: lida de novo na hora")

    def test_o_home_assistant_fora_do_ar(self):
        self.access().do_change("u-ana", {"quem": ["u-beto"]})
        self.outside = True
        a = self.access()
        self.assertEqual([a.can(x) for x in ("u-ana", "u-beto", "u-tablet")], [True, True, None], "quem administra e quem foi escolhido seguem entrando")
        with self.assertRaises(A.AccessError) as cm:
            a.state("u-ana")
        self.assertEqual((cm.exception.status, cm.exception.sentence), (503, A.DONT_KNOW))
        with self.assertRaises(A.AccessError):
            a.state("u-tablet")

    def test_cada_pedido_da_tela(self):
        a = self.access()
        with_ = lambda q: {"X-Remote-User-Id": q}  # noqa: E731
        self.assertEqual([a.bar(with_("u-ana"), A.INGRESS), a.bar(with_("u-beto"), A.INGRESS), a.bar({}, "::ffff:" + A.INGRESS)], [None, (403, A.CANNOT), (403, A.CANNOT)])
        self.assertIsNone(a.bar({}, "127.0.0.1"), "o próprio aparelho")
        self.outside = True
        self.assertEqual(self.access().bar(with_("u-tablet"), A.INGRESS), (503, A.DONT_KNOW))

    def test_um_arquivo_estragado(self):
        for t in ("{", "[]", '{"todos": 3, "quem": "x"}'):
            with open(os.path.join(self.dir, "data", "acesso.json"), "w", encoding="utf-8") as f:
                f.write(t)
            self.assertEqual([self.access().can(x) for x in ("u-ana", "u-beto")], [True, False], t)


class TheChoice(Home):
    def test_o_que_a_tela_mostra(self):
        a = self.access()
        self.assertEqual(a.state("u-beto"), {"administra": False})
        e = a.state("u-ana")
        self.assertEqual((e["administra"], e["todos"]), (True, False))
        self.assertEqual(e["logins"], [{"id": "u-ana", "nome": "Ana", "admin": True, "pode": True}, {"id": "u-beto", "nome": "Beto", "admin": False, "pode": False},
                                       {"id": "u-carla", "nome": "carla", "admin": True, "pode": True}, {"id": "u-tablet", "nome": "Tablet da sala", "admin": False, "pode": False}])

    def test_mudar(self):
        a = self.access()
        e = a.do_change("u-ana", {"quem": ["u-beto", "u-beto"]})
        self.assertEqual([u["id"] for u in e["logins"] if u["pode"]], ["u-ana", "u-beto", "u-carla"])
        self.assertEqual([a.can("u-beto"), a.can("u-tablet")], [True, False])
        self.assertEqual([self.access().can("u-beto"), self.access().can("u-tablet")], [True, False], "guardado")
        a.do_change("u-ana", {"todos": True})
        self.assertTrue(self.access().can("u-tablet"))
        self.assertEqual(self.access().who, ["u-beto"], "a escolha de antes volta com o Só alguns")

    def test_as_recusas(self):
        a = self.access()
        for who, body, status in (("u-beto", {"todos": True}, 403), ("u-ana", {"todos": "sim"}, 400), ("u-ana", {"quem": ["u-outro"]}, 400), ("u-ana", {"quem": "u-beto"}, 400), ("u-ana", {"quem": [3]}, 400)):
            with self.assertRaises(A.AccessError) as cm:
                a.do_change(who, body)
            self.assertEqual(cm.exception.status, status)
        self.assertEqual((a.do_change("u-ana", None)["todos"], a.who), (False, []))

    def test_um_login_que_saiu_da_casa(self):
        self.access().do_change("u-ana", {"quem": ["u-beto"]})
        del self.logins[1]
        a = self.access()
        self.assertEqual(a.do_change("u-ana", {"quem": ["u-beto", "u-tablet"]})["logins"][-1]["pode"], True)
        self.assertEqual(a.who, ["u-tablet"])


class AwayFromHere(Home):
    def test_os_outros_apps_leem_quem_abre(self):
        self.assertTrue(A.opens(self.share, "app", "u-beto"), "um app de antes: sim")
        a = self.access()
        a.do_change("u-ana", {"quem": ["u-beto"]})
        self.assertNotIn("u-beto", json.dumps(self.was_published()), "só o começo do sha256")
        self.assertEqual([A.opens(self.share, "app", x) for x in ("u-ana", "u-beto", "u-carla", "u-tablet", "", None)], [True, True, True, False, False, False])
        a.do_change("u-ana", {"todos": True})
        self.assertEqual(self.was_published(), {"versao": 1, "todos": True, "quem": []})
        self.assertTrue(A.opens(self.share, "app", "u-tablet"))

    def test_o_nome_no_menu(self):
        a = self.access()
        a.check()
        self.assertTrue(self.panels["a1b2_app"]["require_admin"], "só quem administra abre: o nome some do menu dos outros")
        a.do_change("u-ana", {"quem": ["u-beto"]})
        self.assertFalse(self.panels["a1b2_app"]["require_admin"])
        a.do_change("u-ana", {"quem": ["u-carla"]})
        self.assertTrue(self.panels["a1b2_app"]["require_admin"], "quem administra não conta")
        n = len(self.requests)
        a.check()
        self.assertEqual(len(self.requests), n, "só de tempos em tempos")

    def test_num_app_de_todos_o_menu_fica_como_esta(self):
        self.panels["a1b2_app"]["require_admin"] = True
        a = self.access(all_items=True)
        a.check()
        self.assertTrue(self.panels["a1b2_app"]["require_admin"], "ninguém mexeu aqui: vale o que está no Home Assistant")
        self.assertEqual(self.was_published()["todos"], True)
        a.do_change("u-ana", {"todos": True})
        self.assertFalse(self.panels["a1b2_app"]["require_admin"])

    def test_sem_o_painel_e_num_home_assistant_de_antes(self):
        self.panels = {}
        self.access().check()
        with mock.patch.object(self, "ws", side_effect=OSError("comando desconhecido")):
            self.access().dashboard()
        A.Access(os.path.join(self.dir, "data"), self.share, "app", self.ws, machine="localhost", all_items=False).dashboard()

    def test_quem_administra_mudou(self):
        a = self.access()
        a.check()
        self.logins[1]["group_ids"] = ["system-admin"]
        a.check(each=0)
        self.assertTrue(A.opens(self.share, "app", "u-beto"))

    def test_sem_a_pasta_share(self):
        with mock.patch.object(A.os, "makedirs", side_effect=OSError("não")):
            self.access().publish()

    def test_a_pagina_de_quem_nao_pode(self):
        t = A.page("App <b>")
        self.assertIn(A.CANNOT, t)
        self.assertIn("App &lt;b&gt;", t)
        self.assertIn("nas Opções do módulo", t)
        self.assertNotIn("nas Opções do módulo", A.page("App", A.DONT_KNOW))

    def test_a_protecao_do_app_deixa_ler_o_dos_outros(self):
        """O Home Assistant barra o que não está no apparmor.txt: sem isto, o caminho para um app fechado continuava na tela."""
        profiles = glob.glob(os.path.join(APPS, "*", "apparmor.txt"))
        self.assertGreaterEqual(len(profiles), 5)
        for file in profiles:
            with self.subTest(file), open(file, encoding="utf-8") as f:
                self.assertRegex(f.read(), r"/share/\*/\{[a-z,]*\bacesso\b[a-z,]*\}\.json r,")

    def test_a_protecao_do_app_deixa_ler_o_que_o_correria_escreve_para_ele(self):
        """O que a casa escolhe no CorrerIA (casa.json: o Não avisar entre, a bateria, Esperar a IA por até) chega aos outros pela pasta share."""
        files = json.loads(read(os.path.join(ROOT, "shared", "manifest.json")))["files"]
        common = {f"shared/{kind}/{name}": apps for kind in ("python", "node") for name, apps in files[kind].items()}
        said = {name for file in glob.glob(os.path.join(APPS, "correria", "app", "**", "*.py"), recursive=True) for name in re.findall(r'SHARE_DIR, "correria", "(\w+\.json)"', read(file))}
        self.assertIn("casa.json", said)
        for profile in glob.glob(os.path.join(APPS, "*", "apparmor.txt")):
            app = os.path.basename(os.path.dirname(profile))
            code = [f for ext in ("app/**/*.py", "rootfs/app/**/*.js") for f in glob.glob(os.path.join(APPS, app, ext), recursive=True) if "/www/" not in f.replace(os.sep, "/")]
            code += [os.path.join(ROOT, src) for src, apps in common.items() if app in apps]
            wanted = {name for file in code for name in said if re.search(rf"[\"']{re.escape(name)}[\"']", read(file))} if app != "correria" else set()
            allowed = {f"{name}.json" for names in re.findall(r"/share/correria/\{([a-z,]+)\}\.json r,", read(profile)) for name in names.split(",")}
            with self.subTest(app):
                self.assertEqual(sorted(wanted - allowed), [])

    def test_o_laco_confere_de_minuto_em_minuto(self):
        """Quem administra pode mudar, e o menu do Home Assistant também."""
        a = A.Access.__new__(A.Access)
        with mock.patch.object(A.time, "sleep", side_effect=[None, KeyboardInterrupt]) as sleeps, mock.patch.object(a, "check", create=True) as c, self.assertRaises(KeyboardInterrupt):
            a.loop()
        self.assertEqual((c.call_count, sleeps.call_args.args), (2, (60,)))
