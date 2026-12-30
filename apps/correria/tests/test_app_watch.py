"""Meia hora seguida sem resposta de um app que respondia → um aviso no sino do Home Assistant, que sai quando o app volta. O relógio é o do teste, e
o Home Assistant é de mentira. Casa inventada (Ana)."""
import json
import os
import threading
import unittest
import urllib.error
from datetime import datetime, timedelta
import unittest.mock as mock

from tests.base import FakeApp, temp_folder
from tests.test_rounds import Base, S
from services import app_watch

BEGINNING = datetime(2026, 12, 25, 14, 0)
GER = "O GerencIA não responde desde as 14:10. Abra Configurações › Aplicativos e veja se está ligado."


class Bell:
    """O sino do Home Assistant de mentira: o que está nele agora, e tudo o que passou por ele. aceita = False: fora do ar."""

    def __init__(self):
        self.now, self.everything, self.is_accepted = {}, [], True

    def create(self, app, text):
        self.everything.append(("criar", app))
        if self.is_accepted:
            self.now[app] = text
        return self.is_accepted

    def remove(self, app):
        self.everything.append(("tirar", app))
        if self.is_accepted:
            self.now.pop(app, None)
        return self.is_accepted


class TestWatchman(unittest.TestCase):
    def setUp(self):
        self.file = os.path.join(temp_folder(self), "apps_parados.json")
        self.min, self.logs, self.bell = 0, [], Bell()
        self.v = self.new_one()

    def new_one(self):
        """Outra vez que o CorrerIA abriu: a conta é só da memória, e o arquivo é o mesmo."""
        return app_watch.AppWatcher(self.file, lambda *a: self.logs.append(" ".join(str(x) for x in a)), clock=lambda: self.min * 60.0, now=lambda: BEGINNING + timedelta(minutes=self.min))

    def until(self, minute, **who):
        """De 5 em 5 minutos, da hora de agora até o minuto: quem respondeu (True) e quem não (False)."""
        names = {"gerencia": "GerencIA", "memoria": "MemorIA"}
        while self.min <= minute:
            self.v.check({a: (names[a], r) for a, r in who.items()}, self.bell.create, self.bell.remove)
            self.min += 5

    def test_meia_hora_seguida_avisa_uma_vez_com_a_hora_em_que_parou(self):
        self.until(5, gerencia=True, memoria=True)
        self.until(35, gerencia=False, memoria=True)
        self.assertEqual(self.bell.now, {}, "14:35: faltam 5 minutos")
        self.until(40, gerencia=False, memoria=True)
        self.assertEqual(self.bell.now, {"gerencia": GER})
        self.until(600, gerencia=False, memoria=True)
        self.assertEqual(self.bell.everything, [("criar", "gerencia")], "um aviso por parada")
        self.assertIn("GerencIA: sem resposta desde 14:10, avisado no sino", self.logs)

    def test_voltou_antes_da_meia_hora_recomeca_a_conta(self):
        self.until(0, gerencia=True)
        for _ in range(4):  # reiniciar, atualizar, o backup que para o app: volta em minutos
            self.until(self.min + 20, gerencia=False)
            self.until(self.min, gerencia=True)
        self.assertEqual(self.bell.everything, [])

    def test_voltou_o_aviso_sai_e_outra_parada_avisa_de_novo(self):
        self.until(5, gerencia=True)
        self.until(40, gerencia=False)
        self.assertEqual(list(self.bell.now), ["gerencia"])
        self.until(50, gerencia=True)
        self.assertEqual((self.bell.now, self.bell.everything), ({}, [("criar", "gerencia"), ("tirar", "gerencia")]), "tirado uma vez só")
        self.assertIn("GerencIA: voltou a responder", self.logs)
        self.until(85, gerencia=False)
        self.assertEqual(self.bell.now, {"gerencia": GER.replace("14:10", "14:55")})

    def test_dois_apps_um_aviso_cada(self):
        self.until(5, gerencia=True, memoria=True)
        self.until(40, gerencia=False, memoria=False)
        self.assertEqual(sorted(self.bell.now), ["gerencia", "memoria"])
        self.until(45, gerencia=True, memoria=False)
        self.assertEqual(self.bell.now, {"memoria": GER.replace("GerencIA", "MemorIA")})

    def test_um_app_que_nunca_respondeu_nao_avisa(self):
        self.until(120, gerencia=False)
        self.assertEqual(self.bell.everything, [])
        self.until(125, gerencia=True)
        self.until(160, gerencia=False)
        self.assertEqual(self.bell.now, {"gerencia": GER.replace("14:10", "16:10")}, "respondeu uma vez: daqui em diante, avisa")

    def test_abrir_o_correria_de_novo_recomeca_a_conta_e_nao_repete_o_aviso(self):
        self.until(5, gerencia=True)
        self.until(30, gerencia=False)
        self.v = self.new_one()
        self.until(60, gerencia=False)
        self.assertEqual(self.bell.everything, [], "25 minutos de antes não contam")
        self.until(65, gerencia=False)
        self.assertEqual(self.bell.now, {"gerencia": GER.replace("14:10", "14:35")}, "o arquivo lembra que ele respondia")
        self.v = self.new_one()
        self.until(130, gerencia=False)
        self.assertEqual(self.bell.everything, [("criar", "gerencia")], "a mesma parada")
        self.v = self.new_one()
        self.until(135, gerencia=True)
        self.assertEqual(self.bell.now, {}, "voltou com o CorrerIA recém-aberto: o aviso sai")

    def test_a_opcao_correria_desligada_no_app_tira_da_vigia(self):
        self.until(5, gerencia=True, memoria=True)
        self.until(40, gerencia=False, memoria=True)
        self.until(45, memoria=True)
        self.assertEqual(self.bell.now, {})
        self.until(120, gerencia=False, memoria=True)
        self.assertEqual(self.bell.now, {}, "ligada de novo, primeiro ele responde")

    def test_o_home_assistant_fora_do_ar_fica_para_a_proxima_volta(self):
        self.until(5, gerencia=True, memoria=True)
        self.bell.is_accepted = False
        self.until(50, gerencia=False, memoria=False)
        self.assertEqual((self.bell.now, self.bell.everything.count(("criar", "gerencia"))), ({}, 3), "tentou às 14:40, 14:45 e 14:50")
        self.bell.is_accepted = True
        self.until(55, gerencia=False, memoria=False)
        self.assertEqual(self.bell.now["gerencia"], GER, "com a hora em que parou")
        self.bell.is_accepted = False
        self.until(60, gerencia=True)
        self.assertEqual(sorted(self.bell.now), ["gerencia", "memoria"], "não saíram")
        self.bell.is_accepted = True
        self.until(65, gerencia=True)
        self.assertEqual(self.bell.now, {}, "saíram os dois: o que voltou e o que saiu da vigia")

    def test_desligar_a_chave_tira_os_avisos_e_ligar_recomeca(self):
        self.until(5, gerencia=True, memoria=True)
        self.until(40, gerencia=False, memoria=False)
        self.bell.is_accepted = False
        self.v.stop(self.bell.remove)
        self.assertEqual(len(self.bell.now), 2)
        self.bell.is_accepted = True
        self.v.stop(self.bell.remove)
        self.assertEqual(self.bell.now, {})
        self.bell.everything.clear()
        self.v.stop(self.bell.remove)
        self.assertEqual(self.bell.everything, [], "nada mais a tirar")
        self.until(70, gerencia=False, memoria=False)
        self.assertEqual(self.bell.now, {}, "a conta recomeça às 14:45")
        self.until(75, gerencia=False, memoria=False)
        self.assertEqual(len(self.bell.now), 2)

    def test_so_grava_quando_muda(self):
        with mock.patch.object(app_watch.C, "_write_json", side_effect=app_watch.C._write_json) as wrote:
            self.until(60, gerencia=True)
            self.assertEqual(wrote.call_count, 1)
            self.until(130, gerencia=False)
            self.assertEqual(wrote.call_count, 2, "o aviso")
        with open(self.file, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"ligados": ["gerencia"], "avisados": {"gerencia": "15:05"}})

    def test_o_arquivo_estragado_ou_o_disco_cheio_nao_param_a_vigia(self):
        for crooked in ("{", "[1]", '{"ligados": 3, "avisados": ["x"]}', '{"ligados": [1, null, "gerencia"], "avisados": 7}'):
            with open(self.file, "w", encoding="utf-8") as f:
                f.write(crooked)
            self.v, self.min, self.bell = self.new_one(), 0, Bell()
            self.until(5, gerencia=True)
            self.until(40, gerencia=False)
            self.assertEqual(self.bell.now, {"gerencia": GER}, crooked)
        os.remove(self.file)
        self.v, self.min = self.new_one(), 0
        with mock.patch.object(app_watch.C, "_write_json", side_effect=OSError("disco cheio")):
            self.until(5, gerencia=True)
        self.assertIn("Módulos parados: não consegui guardar: disco cheio", self.logs)

    def test_a_hora_no_texto(self):
        self.assertTrue(app_watch.text("GerencIA", "01:05").startswith("O GerencIA não responde desde a 01:05. "))
        self.assertTrue(app_watch.text("GerencIA", "00:05").startswith("O GerencIA não responde desde as 00:05. "))


class TestHome(Base):
    """O servidor: quem responde, o sino do Home Assistant e a chave App parado."""

    def setUp(self):
        super().setUp()
        self.sent_posts, self.refusal = [], False
        self.min = 0

        def ha_post(route, body):
            if self.refusal:
                raise urllib.error.URLError("fora do ar")
            self.sent_posts.append((route.rsplit("/", 1)[-1], body))
        file = os.path.join(temp_folder(self), "apps_parados.json")
        for k, v in (("TOKEN", "t"), ("ha_post", ha_post), ("ha_get", mock.Mock(side_effect=OSError("fora do ar"))),
                     ("WATCHMAN", app_watch.AppWatcher(file, S.log, clock=lambda: self.min * 60.0, now=lambda: BEGINNING + timedelta(minutes=self.min)))):
            p = mock.patch.object(S, k, v)
            p.start()
            self.addCleanup(p.stop)

    def app(self, app="gerencia", name="GerencIA"):
        a = FakeApp(name)
        a.publish(S.SHARE_DIR, app)
        return a

    def back(self, minutes_count=0, answers=None):
        """Uma volta do laço, sem o que o CorrerIA guardou da última leitura dos apps (nos 5 minutos entre duas, vence). responde:
        o que o GerencIA faz, sem perguntar a ele (no Windows, uma porta fechada leva 2 segundos)."""
        self.min += minutes_count
        S.APPS = S.apps.Apps(S.SHARE_DIR, S.log, cache=0)
        with mock.patch.object(S.TOOL_DEF, "they_answer", S.TOOL_DEF.they_answer if answers is None else lambda: {"gerencia": ("GerencIA", answers)}):
            S.watch_apps()

    def test_parou_avisa_no_sino_e_voltou_o_aviso_sai(self):
        a = self.app()
        self.back()
        a.close()
        self.back(10)
        self.back(25)
        self.assertEqual(self.sent_posts, [])
        self.back(5)
        self.assertEqual(self.sent_posts, [("create", {"notification_id": "correria_parado_gerencia", "title": "CorrerIA", "message": GER})])
        self.back(30)
        self.assertEqual(len(self.sent_posts), 1)
        a = self.app()
        self.addCleanup(a.close)
        self.back(5)
        self.assertEqual(self.sent_posts[1:], [("dismiss", {"notification_id": "correria_parado_gerencia"})])

    def test_quem_responde_com_erro_esta_no_ar(self):
        a, b = self.app(), self.app("memoria", "MemorIA")
        self.addCleanup(a.close)
        self.addCleanup(b.close)
        a.route_list["/api/integracao/ferramentas"] = lambda h, c: (500, {"erro": "interno"})
        c = self.app("economia", "EconomIA")
        c.close()
        d = self.app("cronologia", "CronologIA")
        d.close()
        file = os.path.join(S.SHARE_DIR, "cronologia", "correria.json")
        with open(file, encoding="utf-8") as f:
            without = json.load(f)
        del without["ferramentas"]
        with open(file, "w", encoding="utf-8") as f:
            json.dump(without, f)
        S.APPS = S.apps.Apps(S.SHARE_DIR, S.log, cache=0)
        self.assertEqual(S.TOOL_DEF.they_answer(), {"gerencia": ("GerencIA", True), "memoria": ("MemorIA", True), "economia": ("EconomIA", False)}, "quem não publica ferramentas não é perguntado")

    def test_sem_o_home_assistant_nada(self):
        with mock.patch.object(S, "TOKEN", ""), mock.patch.object(S.TOOL_DEF, "they_answer") as asked_question:
            self.assertIsNone(S.watch_apps())
        asked_question.assert_not_called()

    def test_a_chave_comeca_ligada_e_desligar_tira_o_aviso_na_hora(self):
        self.assertIs(S._config_of({})["avisa_parado"], True)
        self.back(0, True)
        self.back(5, False)
        self.back(30, False)
        self.assertEqual([s for s, _ in self.sent_posts], ["create"])
        end = threading.Event()
        keep_watch = S.watch_apps
        with mock.patch.object(S, "watch_apps", lambda: (keep_watch(), end.set())):
            st, r = self.j("/api/config", {"avisa_parado": False})
            self.assertEqual((st, r["avisos"]["parado"]), (200, False))
            self.assertTrue(end.wait(10))
        self.assertEqual(self.sent_posts[1:], [("dismiss", {"notification_id": "correria_parado_gerencia"})])
        self.back(60, False)
        self.back(60, False)
        self.assertEqual(len(self.sent_posts), 2, "desligada, não avisa")
        self.assertEqual(self.j("/api/config", {"avisa_parado": "sim"}), (400, {"erro": "Ligado ou desligado."}))

    def test_desligada_enquanto_os_apps_respondiam(self):
        def they_answer():
            S.write_config(dict(S.load_config(), avisa_parado=False))
            return {"gerencia": ("GerencIA", False)}
        with mock.patch.object(S.TOOL_DEF, "they_answer", they_answer), mock.patch.object(S.WATCHMAN, "check") as did_check, mock.patch.object(S.WATCHMAN, "stop") as has_stopped:
            S.watch_apps()
        did_check.assert_not_called()
        has_stopped.assert_called_once()

    def test_o_home_assistant_fora_do_ar_e_um_erro_qualquer_nao_param_o_laco(self):
        self.back(0, True)
        self.back(5, False)
        self.refusal = True
        self.back(30, False)
        self.refusal = False
        self.back(5, False)
        self.assertEqual([s for s, _ in self.sent_posts], ["create"], "o que não foi aceito vai na volta seguinte")
        logs = []
        with mock.patch.object(S.TOOL_DEF, "they_answer", side_effect=RuntimeError("torto")), mock.patch.object(S, "log", lambda *x: logs.append(" ".join(str(y) for y in x))):
            S.watch_apps()
        self.assertEqual(logs, ["Módulos parados: torto"])

    def test_o_laco_pergunta_de_5_em_5_minutos(self):
        class End(Exception):
            pass
        laps, questions, came = [], [], threading.Semaphore(0)

        def snooze(s):
            laps.append(s)
            if len(laps) >= 11:
                raise End

        def keep_watch():
            questions.append(1)
            came.release()
        nothing_val = lambda *a, **k: None  # noqa: E731
        with mock.patch.multiple(S, sensors_iteration=nothing_val, notify_rounds=nothing_val, notify_summary=nothing_val, check_rounds=nothing_val, clear_stale_conversations=nothing_val, check_models=nothing_val, auto_backup=nothing_val, watch_apps=keep_watch), \
                mock.patch.object(S.time, "sleep", snooze), self.assertRaises(End):
            S.sensors_loop()
        for _ in range(3):
            self.assertTrue(came.acquire(timeout=5))
        self.assertEqual(len(questions), 3, "ao abrir, aos 5 e aos 10 minutos")

    def test_as_ferramentas_mostram_e_mudam(self):
        self.assertIs(json.loads(S.options_text())["aviso_app_parado"], True)
        with mock.patch.object(S, "watch_apps"):
            self.assertEqual(S.change_options({"aviso_app_parado": False}), "Opções mudadas: o aviso de módulo parado desligado.")
        self.assertIs(json.loads(S.options_text())["aviso_app_parado"], False)

    def test_o_arquivo_fica_fora_do_backup(self):
        """É do aparelho: restaurado noutro, avisaria de uma parada de antes."""
        self.assertNotIn("apps_parados.json", S.backups.FILES)


if __name__ == "__main__":
    unittest.main()
