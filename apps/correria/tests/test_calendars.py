"""CorrerIA 1.201.0: as agendas do Google e do Outlook e as listas do Google Tasks no site do CorrerIA: o login, as escolhas e o que vai à ponte.
Contra o Google de mentira (fake_google.py) e um site de mentira. A ponte de verdade tem os testes dela (site/tests/google.test.mjs)."""
import io
import json
import os
import unittest
import urllib.error
import zipfile
import unittest.mock as mock

from tests import fake_google
from tests.fake_google import CID, EMAIL, SECRET, FakeGoogle, FakeMicrosoft, InServer, FakeSite
from tests.base import temp_folder
from tests.test_rounds import Base as RBase, S
from integrations import cloud_calendars  # noqa: E402
from integrations import google_account  # noqa: E402
from integrations import microsoft_account  # noqa: E402

FAMILY, HOLIDAYS = "familia@group.calendar.google.com", "feriados@group.v.calendar.google.com"


class Base(InServer, unittest.TestCase):
    def setUp(self):
        self.g, self.ms = FakeGoogle(), FakeMicrosoft()
        self.addCleanup(self.g.close)
        self.addCleanup(self.ms.close)
        self.dir, self.time = temp_folder(self), [1798470000.0]
        self.account = google_account.Account(os.path.join(self.dir, "google.json"), log=lambda *a: None, now=lambda: self.time[0], snooze=lambda s: None, token=self.g.url + "/token")
        self.account.save_client(CID, SECRET)
        self.kept, self.site, self.log = {}, FakeSite("site"), []
        self.outlook = microsoft_account.Account(os.path.join(self.dir, "microsoft.json"), log=lambda *a: self.log.append(a), now=lambda: self.time[0], snooze=self.snooze, login=self.ms.url)
        self.a = cloud_calendars.Calendars({"google": self.account, "outlook": self.outlook}, lambda: json.loads(json.dumps(self.kept)), self.write, self.site, lambda *a: self.log.append(a), lambda: self.time[0])
        self.points_to(cloud_calendars)

    def snooze(self, s):
        self.time[0] += s

    def write(self, d):
        self.kept = json.loads(json.dumps(d))

    def enable(self, *which_ones):
        self.a.take()
        for k in which_ones or ("google_agenda",):
            self.a.do_change({"qual": k, "on": True})
        self.enter()

    def enter(self):
        self.g.enter(self.account, self.a.scopes("google"))
        self.a.entered("google")

    def items(self, k="google_agenda"):
        return self.a.public_item()[k]["itens"]

    def choose(self, name, k="google_agenda", yes=True):
        self.a.do_change({"qual": k, "id": next(i["id"] for i in self.items(k) if i["nome"] == name), "sim": yes})


class TestChoices(Base):
    def test_so_no_site_com_a_base_nele(self):
        for base in ("", "ha"):
            self.site.base = base
            self.a.take()
            self.assertEqual((self.a.public_item(), self.a.scopes("google")), ({"disponivel": False}, []))
            self.assertRaisesRegex(ValueError, "só existe no site", self.a.do_change, {"qual": "google_agenda", "on": True})
            self.a.next_one = 0
        self.assertEqual(self.site.carried_items, [])
        self.site.base = "aparelhos"
        self.a.take()
        self.assertEqual([k for k, v in self.a.public_item().items() if k != "disponivel" and not v["on"]], list(cloud_calendars.KINDS))

    def test_no_home_assistant_pergunta_de_hora_em_hora(self):
        self.site.base, n = "", []
        self.a.site = lambda c: n.append(c)
        for minutes_count, how_many_of in ((0, 1), (1, 1), (59, 2)):
            self.time[0] += minutes_count * 60
            self.a.back()
            self.assertEqual(len(n), how_many_of)

    def test_a_pessoa_escolhe_e_so_as_escolhidas_vao(self):
        self.enable("google_agenda", "google_tarefas")
        self.assertEqual([(i["nome"], i["grava"], i["sim"]) for i in self.items()], [("Agenda do Google", True, False), ("Família", True, False), ("Feriados no Brasil", False, False)])
        self.assertEqual([i["nome"] for i in self.items("google_tarefas")], ["Minhas tarefas", "Mercado"])
        self.assertEqual(self.site.carried_items[-1], {}, "nenhuma escolhida: nada vai")
        self.choose("Família")
        self.choose("Feriados no Brasil")
        self.choose("Agenda do Google")
        self.choose("Mercado", "google_tarefas")
        d = self.site.carried_items[-1]["google"]
        self.assertEqual((d["acesso"], d["parou"], d["vale"]), (self.g.access, False, int((self.time[0] + 3539) * 1000)))
        self.assertEqual(d["itens"], [{"la": "primary", "tipo": "agenda", "nome": "Agenda do Google", "grava": True}, {"la": FAMILY, "tipo": "agenda", "nome": "Família", "grava": True},
                                      {"la": HOLIDAYS, "tipo": "agenda", "nome": "Feriados no Brasil", "grava": False}, {"la": "L2", "tipo": "lista", "nome": "Mercado", "grava": True}])
        self.choose("Família", yes=False)
        self.assertNotIn(FAMILY, json.dumps(self.site.carried_items[-1]))
        # desligar tira do site e guarda as escolhas
        self.a.do_change({"qual": "google_agenda", "on": False})
        self.assertEqual([i["la"] for i in self.site.carried_items[-1]["google"]["itens"]], ["L2"])
        self.a.do_change({"qual": "google_agenda", "on": True})
        self.assertEqual([i["la"] for i in self.site.carried_items[-1]["google"]["itens"]], ["primary", HOLIDAYS, "L2"])
        # nem a tela nem o arquivo das escolhas têm o acesso ou o e-mail
        everything = json.dumps([self.a.public_item(), self.kept])
        for x in (EMAIL, self.g.access, self.g.refresh, SECRET):
            self.assertNotIn(x, everything)

    def test_o_que_nao_vale(self):
        self.enable()
        for c, sentence in (({"qual": "x", "on": True}, "só existe no site"), ({"qual": "google_agenda", "on": 1}, "Ligado ou desligado"), ({"qual": "google_agenda", "id": "x", "sim": True}, "Não achei"),
                         ({"qual": "google_agenda", "id": self.items()[0]["id"]}, "Ligado ou desligado")):
            self.assertRaisesRegex(ValueError, sentence, self.a.do_change, c)
        self.assertRaisesRegex(ValueError, "Ligue antes", self.a.refresh, "google_tarefas")
        self.assertRaisesRegex(ValueError, "Ligue antes", self.a.refresh, None)

    def test_quantas_agendas_a_pessoa_quiser(self):
        self.enable()
        choices = self.a.choices()
        choices["google_agenda"]["itens"] = [{**choices["google_agenda"]["itens"][0], "la": f"a{n}", "nome": f"Agenda {n}", "sim": n < 45} for n in range(46)]
        self.a._write(choices)
        self.choose("Agenda 45")
        self.assertEqual(sum(i["sim"] for i in self.items()), 46)

    def test_cada_parte_pede_so_a_permissao_dela(self):
        self.enable("google_agenda")
        q = self.account.login_address(self.a.scopes("google"))
        self.assertIn("calendar.events", q)
        self.assertNotIn("tasks", q)
        self.a.do_change({"qual": "google_tarefas", "on": True})
        self.assertEqual([self.a.public_item()[k]["falta"] for k in ("google_agenda", "google_tarefas")], ["", "permitir"])
        self.assertRaisesRegex(ValueError, "Falta permitir o Google Tasks", self.a.refresh, "google_tarefas")
        self.g.does_not_mark = {fake_google.CALENDAR[1]}  # desmarcou uma das duas da agenda
        self.enter()
        self.assertEqual([self.a.public_item()[k]["falta"] for k in ("google_agenda", "google_tarefas")], ["permitir", ""])
        self.assertTrue(self.account.is_connected(), "o resto da conta continua")

    def test_uma_procura_que_falha_ou_volta_vazia_nao_muda_as_escolhas(self):
        self.enable()
        self.choose("Família")
        before, every_one = json.dumps(self.kept), self.g.calendars
        self.g.calendars = []
        self.a.refresh("google_agenda")
        self.assertEqual((json.dumps(self.kept), self.a.public_item()["google_agenda"]["erro"]), (before, "Não achei nenhuma agenda nesta conta."))
        self.g.errors = [fake_google.error(500)]
        self.a.refresh("google_agenda")
        self.assertEqual((json.dumps(self.kept), self.a.public_item()["google_agenda"]["erro"]), (before, "O Google não respondeu agora."))
        self.g.errors = [fake_google.error(403, "accessNotConfigured")]
        self.a.refresh("google_agenda")
        self.assertEqual(self.a.public_item()["google_agenda"]["erro"], "Falta ativar a API do Google Agenda. Depois de ativar, espere alguns minutos e toque em Atualizar agora.")
        self.assertRegex(self.a.public_item()["google_agenda"]["link"][1], r"calendar-json\.googleapis\.com$")
        self.assertEqual([i["la"] for i in self.site.carried_items[-1]["google"]["itens"]], [FAMILY])
        # voltou, com uma a menos e outra com outro nome
        self.g.calendars, self.g.per_page = [dict(every_one[1], summaryOverride="Casa"), every_one[0]], 1
        self.a.refresh("google_agenda")
        self.assertEqual([(i["nome"], i["sim"]) for i in self.items()], [("Agenda do Google", False), ("Casa", True)])
        self.assertEqual(self.site.carried_items[-1]["google"]["itens"][0]["nome"], "Casa")

    def test_a_permissao_tirada_no_google(self):
        self.enable()
        self.choose("Família")
        self.g.gave = set()
        self.a.refresh("google_agenda")
        p = self.a.public_item()["google_agenda"]
        self.assertEqual((p["falta"], p["erro"]), ("permitir", google_account.ALLOW_CALENDAR))
        self.assertTrue(self.account.is_connected())


class TestCarry(Base):
    def test_o_acesso_se_renova_e_o_recusado_e_trocado_na_hora(self):
        self.enable()
        self.choose("Família")
        self.time[0] += 3400  # faltam menos de 5 minutos
        self.g.access = "at-inventado-2"
        self.a.back()
        self.assertEqual(self.site.carried_items[-1]["google"]["acesso"], "at-inventado-2")
        self.site.refusal, self.g.access, n = "at-inventado-2", "at-inventado-3", len(self.site.carried_items)
        self.a.back()
        self.assertEqual([x["google"]["acesso"] for x in self.site.carried_items[n:]], ["at-inventado-2", "at-inventado-3"])

    def test_o_login_que_venceu_deixa_a_vista_o_que_ja_se_via(self):
        self.enable()
        self.choose("Família")
        self.g.refresh = "outro"
        self.time[0] += 4000
        self.a.back()
        d = self.site.carried_items[-1]["google"]
        self.assertEqual((d["acesso"], d["parou"], [i["la"] for i in d["itens"]]), ("", True, [FAMILY]))
        self.assertEqual([i["nome"] for i in self.items() if i["sim"]], ["Família"])
        # entrou de novo com a mesma conta: tudo como estava
        self.enter()
        self.assertEqual((self.site.carried_items[-1]["google"]["parou"], len(self.site.carried_items[-1]["google"]["itens"])), (False, 1))

    def test_o_google_fora_do_ar_na_renovacao_nao_pede_para_entrar(self):
        self.enable()
        self.choose("Família")
        self.time[0] += 4000
        self.account.token_url = "http://127.0.0.1:9/token"
        self.a.back()
        d = self.site.carried_items[-1]["google"]
        self.assertEqual((d["acesso"], d["parou"], len(d["itens"])), ("", False, 1))

    def test_sair_tira_do_site_e_outra_conta_comeca_de_novo(self):
        self.enable("google_agenda", "google_tarefas")
        self.choose("Família")
        self.choose("Mercado", "google_tarefas")
        self.account.leave()
        self.a.take()
        self.assertEqual((self.site.carried_items[-1], self.items()), ({}, []))
        self.enter()
        self.assertEqual(len(self.site.carried_items[-1]["google"]["itens"]), 2, "a mesma conta: as escolhas voltam")
        self.account.leave()
        self.g.sub, self.g.email = "2002", "beto@exemplo.com"
        self.enter()
        self.assertEqual((self.site.carried_items[-1], [i["sim"] for i in self.items() + self.items("google_tarefas")]), ({}, [False] * 5))

    def test_o_site_que_nao_responde(self):
        self.enable()
        self.site.fell = True
        self.a.back()
        self.a.back()
        self.assertEqual(len(self.log), 1, "uma vez no registro, e não a cada minuto")
        self.assertTrue(self.a.public_item()["disponivel"])
        self.site.fell = False
        self.a.back()
        self.site.base = "ha"  # a base voltou para o Home Assistant
        self.a.back()
        self.assertEqual(self.a.public_item(), {"disponivel": False})

    def test_uma_vez_por_dia_procura_e_a_que_falhou_tenta_de_novo(self):
        self.enable()
        n = lambda: len(self.g.requests_to("calendarList"))  # noqa: E731
        already = n()
        self.a.back()
        self.assertEqual(n(), already)
        self.time[0] += 86401
        self.g.errors = [fake_google.error(503)]
        self.a.back()
        self.assertEqual((n(), self.a.public_item()["google_agenda"]["erro"]), (already + 1, "O Google não respondeu agora."))
        self.time[0] += 601
        self.a.back()
        self.assertEqual((n(), self.a.public_item()["google_agenda"]["erro"]), (already + 2, ""))

    def test_o_erro_de_cada_uma_aparece_na_escolhida(self):
        self.enable()
        self.choose("Família")
        self.site.errors[FAMILY] = "O Google não respondeu. Tente de novo daqui a pouco."
        self.a.back()
        self.assertEqual([i["erro"] for i in self.items()], ["", self.site.errors[FAMILY], ""])


class TestOnServer(InServer, RBase):
    def setUp(self):
        super().setUp()
        self.connect_google(S)
        self.site.base = "site"
        self.calendars.take()

    def test_pela_tela(self):
        self.assertEqual(self.j("/api/google/login", {}), (400, {"erro": "Ligue antes uma parte da Conta do Google."}))
        self.assertEqual(self.j("/api/agendas/mudar", {"qual": "google_agenda", "on": True})[0], 200)
        self.assertEqual(self.j("/api/google/cliente", {"client_id": CID, "client_secret": SECRET})[0], 200)
        url = self.j("/api/google/login", {})[1]["url"]
        self.assertIn("calendar.events", url)
        self.assertNotIn("gmail", url)
        st, e = self.j("/api/google/concluir", {"endereco": self.g.consent(url)})
        self.assertEqual((st, len(e["agendas"]["google_agenda"]["itens"])), (200, 3))
        fam = e["agendas"]["google_agenda"]["itens"][1]
        st, e = self.j("/api/agendas/mudar", {"qual": "google_agenda", "id": fam["id"], "sim": True})
        self.assertEqual((st, e["agendas"]["google_agenda"]["itens"][1]["sim"], len(self.site.carried_items[-1]["google"]["itens"])), (200, True, 1))
        self.assertEqual(self.j("/api/agendas/atualizar", {"qual": "google_agenda"})[0], 200)
        self.assertEqual(self.j("/api/agendas/atualizar", {"qual": "google_tarefas"})[0], 400)
        self.assertEqual(self.j("/api/agendas/nada", {})[0], 400)
        for x in (EMAIL, FAMILY, self.g.access, self.g.refresh, SECRET):
            self.assertNotIn(x, json.dumps(e))
        self.assertIn('"agendas_de_fora": ["Google Agenda"]', S.options_text())
        # o backup leva as escolhas, e nunca o login
        z = zipfile.ZipFile(io.BytesIO(S.export_zip()))
        self.assertIn(FAMILY, z.read("agendas.json").decode())
        self.assertFalse([n for n in z.namelist() if self.g.refresh.encode() in z.read(n) or SECRET.encode() in z.read(n)])
        self.j("/api/google/sair", {})
        self.assertEqual(self.site.carried_items[-1], {})

    def test_comecar_do_zero_tira_tudo(self):
        self.j("/api/agendas/mudar", {"qual": "google_agenda", "on": True})
        self.account.save_client(CID, SECRET)
        self.g.enter(self.account, self.calendars.scopes("google"))
        self.calendars.entered("google")
        self.calendars.do_change({"qual": "google_agenda", "id": self.calendars.public_item()["google_agenda"]["itens"][1]["id"], "sim": True})
        self.assertTrue(self.site.carried_items[-1])
        S.start_from_scratch()
        self.assertFalse(os.path.exists(S.CALENDARS_FILE))
        for _ in range(200):
            if not self.site.carried_items[-1]:
                break
            __import__("time").sleep(0.01)
        self.assertEqual((self.site.carried_items[-1], self.calendars.public_item()["google_agenda"]["on"]), ({}, False))

    def test_o_caminho_ate_a_ponte(self):
        seen_items = []

        def fake(full_path, body=None, timeout=0):
            seen_items.append((full_path, body))
            return {"base": "site"}
        with mock.patch.object(S, "TOKEN", ""):
            self.assertIsNone(S.site_calendars(None))
        with mock.patch.object(S, "TOKEN", "x"), mock.patch.object(S, "ha_get", fake), mock.patch.object(S, "ha_post", fake):
            S.site_calendars(None)
            S.site_calendars({"google": {}})
        self.assertEqual(seen_items, [("/correria/agendas", None), ("/correria/agendas", {"contas": {"google": {}}})])
        for code, back in ((404, None), (502, "erro")):
            def falls(*a, **k):
                raise urllib.error.HTTPError("x", code, "x", {}, io.BytesIO(b""))
            with mock.patch.object(S, "TOKEN", "x"), mock.patch.object(S, "ha_get", falls):
                if back is None:
                    self.assertIsNone(S.site_calendars(None))
                else:
                    self.assertRaises(OSError, S.site_calendars, None)


class TestLoop(unittest.TestCase):
    def test_um_erro_nao_para_o_laco(self):
        from integrations import calendars
        with mock.patch.object(calendars.context, "CALENDARS", mock.Mock(back=mock.Mock(side_effect=[OSError("disco"), None]))) as c, mock.patch.object(calendars.settings, "log") as log, \
                mock.patch.object(calendars, "time", mock.Mock(sleep=mock.Mock(side_effect=[None, SystemExit]))), self.assertRaises(SystemExit):
            calendars.calendars_loop()
        self.assertEqual((c.back.call_count, log.call_args.args[0]), (2, "Agendas de fora:"))


if __name__ == "__main__":
    unittest.main()
