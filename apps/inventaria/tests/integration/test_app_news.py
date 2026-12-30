"""Novidades › Apps do celular pelo HTTP: a opção (desligada de início), os apps lidos do histórico do Home Assistant de mentira (o sensor Último app
usado do celular da Ana), conferir um app, Deixar de fora e Acompanhar."""
import time
import unittest
from datetime import datetime, timedelta

from _boot import AppServer, FakeHA

SENSOR = "sensor.celular_da_ana_last_used_app"
HOME, MUSIC = "com.exemplo.casaconectada", "com.exemplo.musicaja"
DISABLED_SET = "Os apps do celular estão desligados. Para usar, ligue em Mais › Configurações › Opções."


def when(**delta) -> str:
    return (datetime.now().astimezone() - timedelta(**delta)).isoformat(timespec="seconds")


class Apps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ha = FakeHA()
        cls.ha.registry = [{"entity_id": "device_tracker.aparelho_ana", "device_id": "d-ana", "platform": "mobile_app", "unique_id": "abc_location"},
                           {"entity_id": SENSOR, "device_id": "d-ana", "platform": "mobile_app", "unique_id": "abc_last_used_app"}]
        cls.ha.states.append({"entity_id": SENSOR, "state": MUSIC, "attributes": {"Label": "Música Já"}})
        cls.ha.history[SENSOR] = [
            {"entity_id": SENSOR, "state": HOME, "last_changed": when(days=2), "attributes": {"Label": "Casa Conectada"}},
            {"entity_id": SENSOR, "state": MUSIC, "last_changed": when(hours=5), "attributes": {"Label": "Música Já"}}]
        cls.app = AppServer(mock_ai=True, ha=cls.ha)

    @classmethod
    def tearDownClass(cls):
        cls.app.stop()
        cls.ha.stop()

    def error(self, method, path, body, status, msg):
        st, _, out = self.app.request(method, path, body)
        self.assertEqual((st, out.get("error") if isinstance(out, dict) else out), (status, msg), (method, path, body))

    def enable(self):
        self.app.ok("PUT", "api/settings", {"news_apps": True, "news_sensores": [SENSOR]})
        self.addCleanup(self.app.ok, "PUT", "api/settings", {"news_apps": False})

    def test_1_opcao_desligada_de_inicio(self):
        self.assertIs(self.app.data()["settings"]["news_apps"], False)
        self.assertIsNone(self.app.ok("GET", "api/news")["apps"])
        self.error("POST", "api/news/app", {"pacote": HOME}, 409, DISABLED_SET)
        self.error("PUT", "api/news/app", {"pacote": HOME, "acompanhar": True}, 409, DISABLED_SET)
        for v in ("sim", 1, None):
            with self.subTest(v=v):
                self.error("PUT", "api/settings", {"news_apps": v}, 400, "Use verdadeiro ou falso nesta opção.")

    def test_1b_quem_liga_agora_escolhe_o_celular(self):
        self.app.ok("PUT", "api/settings", {"news_apps": True})
        self.addCleanup(self.app.ok, "PUT", "api/settings", {"news_apps": False})
        apps = self.app.ok("GET", "api/news")["apps"]
        self.assertEqual((apps["sensores"], apps["lista"]), (0, []), "o nome do sensor não escolhe por ninguém")
        self.assertEqual([(x["entity"], x["agora"], x["pessoas"], x["on"], x["sugestao"]) for x in apps["da_casa"]], [(SENSOR, "Música Já", ["Ana"], False, True)])
        self.error("PUT", "api/settings", {"news_sensores": SENSOR}, 400, "Escolha os sensores da lista.")
        self.app.ok("PUT", "api/settings", {"news_sensores": [SENSOR, "light.x", 3]})
        self.assertEqual(self.app.ok("GET", "api/news")["apps"]["sensores"], 1, "a escolha vale na hora")

    def test_2_ligada_le_os_apps_do_celular(self):
        self.enable()
        self.assertIs(self.app.data()["settings"]["news_apps"], True)
        apps = self.app.ok("GET", "api/news")["apps"]
        self.assertEqual(apps["sensores"], 1)
        got = {a["pacote"]: (a["nome"], a["pessoas"], a["conferir"], a["res"]) for a in apps["lista"]}
        self.assertEqual(got, {HOME: ("Casa Conectada", ["Ana"], None, None), MUSIC: ("Música Já", ["Ana"], None, None)},
                         "de quem é o celular; a IA ainda não escolheu")

    def test_3_conferir_um_app_e_deixar_de_fora(self):
        self.enable()
        self.app.ok("GET", "api/news")
        jid = self.app.ok("POST", "api/news/app", {"pacote": HOME})["id"]
        t0 = time.time()
        while (st := self.app.ok("GET", f"api/news/{jid}"))["stage"] == "busy" and time.time() - t0 < 10:
            time.sleep(0.1)
        self.assertEqual(st["stage"], "done", st)
        self.assertTrue(st["news"]["novidades"])
        home = next(a for a in self.app.ok("GET", "api/news")["apps"]["lista"] if a["pacote"] == HOME)
        self.assertTrue(home["res"]["news"]["novidades"], "fica guardado")
        ov = self.app.ok("PUT", "api/news/app", {"pacote": HOME, "acompanhar": False})
        home = next(a for a in ov["apps"]["lista"] if a["pacote"] == HOME)
        self.assertEqual((home["conferir"], home["manual"], home["res"]), (False, True, None))
        ov = self.app.ok("PUT", "api/news/app", {"pacote": HOME, "acompanhar": True})
        self.assertIs(next(a for a in ov["apps"]["lista"] if a["pacote"] == HOME)["conferir"], True)
        self.error("POST", "api/news/app", {"pacote": "com.nao.existe"}, 404, "App não encontrado.")
        self.error("PUT", "api/news/app", {"pacote": HOME}, 400, "Diga se é para acompanhar o app.")

    def check(self, package):
        jid = self.app.ok("POST", "api/news/app", {"pacote": package})["id"]
        t0 = time.time()
        while (st := self.app.ok("GET", f"api/news/{jid}"))["stage"] == "busy" and time.time() - t0 < 10:
            time.sleep(0.1)
        self.assertEqual(st["stage"], "done", st)

    def test_6_abrir_um_app_deixa_de_ser_nova(self):
        self.enable()
        self.app.ok("GET", "api/news")
        self.check(MUSIC)
        res = lambda: next(a for a in self.app.ok("GET", "api/news")["apps"]["lista"] if a["pacote"] == MUSIC)["res"]  # noqa: E731
        self.assertTrue(any(n.get("nova") for n in res()["news"]["novidades"]))
        self.assertGreater(self.app.ok("POST", "api/news/visto", {"pacote": MUSIC})["vistas"], 0)
        self.assertFalse(any(n.get("nova") for n in res()["news"]["novidades"]))

    def test_7_apagar_um_app(self):
        """Sai de Apps detectados com o que foi achado."""
        self.enable()
        self.app.ok("GET", "api/news")
        self.check(MUSIC)
        ov = self.app.ok("DELETE", f"api/news/app?pacote={MUSIC}")
        self.assertNotIn(MUSIC, [a["pacote"] for a in ov["apps"]["lista"]])
        self.error("DELETE", f"api/news/app?pacote={MUSIC}", None, 404, "App não encontrado.")

    def test_8_apagar_as_novidades_de_um_app(self):
        """DELETE api/news?pacote= apaga as novidades achadas do app (como as de um equipamento); elas não voltam ao buscar de novo, e Limpar só apps
        começa do zero."""
        self.enable()
        self.app.ok("GET", "api/news")
        self.check(HOME)
        n = len(next(a for a in self.app.ok("GET", "api/news")["apps"]["lista"] if a["pacote"] == HOME)["res"]["news"]["novidades"])
        self.assertGreater(n, 0)
        r = self.app.ok("DELETE", f"api/news?pacote={HOME}")
        self.assertEqual((r["news"]["novidades"], r["news"]["apagadas"]), ([], n))
        home = lambda: next(a for a in self.app.ok("GET", "api/news")["apps"]["lista"] if a["pacote"] == HOME)  # noqa: E731
        self.assertEqual(home()["res"]["news"]["novidades"], [], "a lista também")
        self.check(HOME)
        self.assertEqual((home()["res"]["news"]["novidades"], home()["res"]["news"]["apagadas"]), ([], n), "buscar de novo: não voltam")
        self.error("DELETE", f"api/news?pacote={MUSIC}", None, 404, "Este app não tem novidades.")
        self.app.ok("DELETE", "api/news?so=apps")
        self.check(HOME)
        self.assertEqual(len(home()["res"]["news"]["novidades"]), n, "Limpar só apps começa do zero: voltam")

    def test_5_renomear_um_app(self):
        """O nome que a pessoa dá vale na lista e na busca; vazio volta ao de antes; fica depois de Limpar."""
        self.enable()
        self.app.ok("GET", "api/news")
        ov = self.app.ok("PUT", "api/news/app/nome", {"pacote": HOME, "nome": "  Casa   Esperta "})
        home = next(a for a in ov["apps"]["lista"] if a["pacote"] == HOME)
        self.assertEqual((home["nome"], home["renomeado"]), ("Casa Esperta", True))
        self.app.ok("DELETE", "api/news")
        self.assertEqual(next(a for a in self.app.ok("GET", "api/news")["apps"]["lista"] if a["pacote"] == HOME)["nome"], "Casa Esperta", "fica depois de Limpar")
        ov = self.app.ok("PUT", "api/news/app/nome", {"pacote": HOME, "nome": ""})
        home = next(a for a in ov["apps"]["lista"] if a["pacote"] == HOME)
        self.assertEqual((home["nome"], "renomeado" in home), ("Casa Conectada", False), "vazio: o nome de antes")
        self.error("PUT", "api/news/app/nome", {"pacote": "com.nao.existe", "nome": "X"}, 404, "App não encontrado.")
        self.error("PUT", "api/news/app/nome", {"pacote": HOME, "nome": "x" * 61}, 400, "Use um nome de até 60 letras.")

    def test_4_limpar_novidades_limpa_as_dos_apps(self):
        """Limpar novidades apaga também as dos apps (o Acompanhar e o Deixar de fora da pessoa ficam)."""
        self.enable()
        self.app.ok("GET", "api/news")
        self.check(HOME)
        ov = self.app.ok("DELETE", "api/news")
        self.assertEqual({a["pacote"]: a["res"] for a in ov["apps"]["lista"]}, {HOME: None, MUSIC: None}, "na resposta")
        self.assertEqual({a["pacote"]: a["res"] for a in self.app.ok("GET", "api/news")["apps"]["lista"]}, {HOME: None, MUSIC: None}, "e ao abrir de novo")


if __name__ == "__main__":
    unittest.main()
