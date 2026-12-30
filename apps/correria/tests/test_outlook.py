"""CorrerIA 1.201.0: a conta da Microsoft para a agenda do Outlook no site do CorrerIA: o login pelo código, o acesso que se renova, as agendas e o
que cada recusa diz. Contra a Microsoft de mentira (fake_google.py). A leitura e a gravação têm os testes da ponte (site/tests/outlook.test.mjs)."""
import io
import json
import os
import time
import unittest
import urllib.error
import urllib.request

from tests.fake_google import APPLICATION, InServer
from tests.test_calendars import Base
from tests.test_rounds import Base as RBase, S
from integrations import microsoft_account  # noqa: E402
from integrations.google_account import GoogleError  # noqa: E402

SECRETS = ("segredo-", "refresh-ms", "acesso-ms", "ana.inventada")


class FromOutlook(Base):
    def setUp(self):
        super().setUp()
        self.c = self.outlook
        self.a.take()
        self.a.do_change({"qual": "outlook", "on": True})
        self.c.save_client(APPLICATION)

    def enters(self):
        self.ms.did_accept = True
        self.c.wait(self.c.ask_code(), lambda: self.a.entered("outlook"))

    def sentence(self, f, *a):
        with self.assertRaises(GoogleError) as e:
            f(*a)
        return str(e.exception)


class TestLogin(FromOutlook):
    def test_o_id_do_aplicativo(self):
        self.c.forget()
        for x, sentence in (("", "Cole o ID"), ("abc", "36 letras e números"), (APPLICATION + "x", "36 letras")):
            self.assertIn(sentence, self.sentence(self.c.save_client, x))
        self.assertIn("Primeiro o ID", self.sentence(self.c.ask_code))
        self.c.save_client(f" {APPLICATION.upper()} ")
        self.assertEqual(self.c.public_item(), {"cliente": "••••4444", "conectado": False, "vencido": "", "email": "", "codigo": "", "pagina": "", "erro": ""})

    def test_do_codigo_as_agendas(self):
        p = self.c.ask_code()
        d = dict(x.split("=") for x in self.ms.requests[-1][3].decode().split("&"))
        self.assertEqual((self.ms.requests[-1][1], d["client_id"], d["scope"]),
                         ("/common/oauth2/v2.0/devicecode", APPLICATION, "offline_access+openid+email+https%3A%2F%2Fgraph.microsoft.com%2FCalendars.ReadWrite"))
        self.assertEqual((self.c.public_item()["codigo"], self.c.public_item()["pagina"]), ("ABCD1EFG", "https://microsoft.com/devicelogin"))
        self.assertFalse(self.c.check(p), "a pessoa ainda não colou")
        self.assertEqual(self.c.public_item()["codigo"], "ABCD1EFG")
        self.ms.errors = [(503, {}), (200, b"cortad")]
        self.assertFalse(self.c.check(p) or self.c.check(p), "um instante sem resposta não acaba com o código")
        self.ms.did_accept, entered = True, []
        self.c.wait(p, lambda: (entered.append(1), self.a.entered("outlook")))
        self.assertEqual((entered, self.c.public_item()), ([1], {"cliente": "••••4444", "conectado": True, "vencido": "", "email": "a…@exemplo.com", "codigo": "", "pagina": "", "erro": ""}))
        self.assertEqual([(i["nome"], i["grava"], i["sim"]) for i in self.items("outlook")], [("Agenda do Outlook", True, False), ("Trabalho", True, False), ("Feriados", False, False)], "de duas páginas")
        self.choose("Agenda do Outlook", "outlook")
        d = self.site.carried_items[-1]["outlook"]
        self.assertEqual((d["acesso"], d["itens"]), (self.ms.access, [{"la": "AAMkC/1=", "tipo": "agenda", "nome": "Agenda do Outlook", "grava": True}]))
        self.assertFalse(any(s in str(x) for s in SECRETS for x in (self.log, self.a.public_item(), self.c.public_item(), self.kept)))
        self.assertNotIn("codigo", self.c.read())

    def test_o_registro_so_para_contas_pessoais(self):
        self.ms.personal_only = True
        self.enters()
        self.assertEqual((self.c.is_connected(), self.c.read()["onde"]), (True, "consumers"))
        self.c.access(new_item=True)
        self.assertEqual(self.ms.requests[-1][1], "/consumers/oauth2/v2.0/token")

    def test_o_que_cada_recusa_diz(self):
        for refusal, sentence in ((("invalid_client", "AADSTS7000218: client_secret"), "ligue Permitir fluxos de clientes públicos"), (("unauthorized_client", "AADSTS700016"), "não achou este aplicativo"),
                              (("invalid_request", "AADSTS50194: not multi-tenant"), "só aceita as contas da organização"), (("outra", ""), "A Microsoft recusou o login.")):
            self.ms.refuse_code = refusal
            self.assertIn(sentence, self.sentence(self.c.ask_code))
        self.ms.refuse_code = None
        self.ms.errors = [(429, {})]
        self.assertIn("não respondeu agora", self.sentence(self.c.ask_code))
        for refusal, sentence in ((("authorization_declined", ""), "A permissão não foi dada."), (("expired_token", ""), "O código venceu."), (("invalid_client", "AADSTS7000218"), "fluxos de clientes públicos")):
            self.ms.refusal = refusal
            self.c.wait(self.c.ask_code())
            self.assertIn(sentence, self.c.public_item()["erro"])
            self.assertEqual(self.c.public_item()["codigo"], "")
        # aceitou, mas sem a agenda
        self.ms.refusal, self.ms.scope = None, "openid email"
        self.enters()
        self.assertEqual((self.c.is_connected(), self.c.public_item()["erro"]), (False, microsoft_account.WAS_MISSING))

    def test_o_codigo_que_vence_ou_se_cancela(self):
        self.c.wait(self.c.ask_code())
        self.assertEqual(self.c.public_item()["erro"], "O código venceu. Toque em Entrar com o Outlook de novo.")
        self.assertEqual(self.time[0], 1798470000.0 + 900, "15 minutos, de 5 em 5 segundos")
        self.assertEqual(sum(p[1].endswith("/token") for p in self.ms.requests), 179)
        p = self.c.ask_code()
        self.assertEqual(self.c.public_item()["erro"], "")
        self.ms.refusal = ("slow_down", "")
        self.c.check(p)
        self.assertEqual(p["cada"], 10, "a Microsoft pediu mais devagar")
        self.ms.refusal = None
        self.c.cancel()
        n = len(self.ms.requests)
        self.c.wait(p)
        self.assertEqual((len(self.ms.requests), self.c.public_item()["codigo"]), (n, ""))
        # um código novo encerra a espera do outro; a resposta do antigo não entra
        self.ms.did_accept, other = True, self.c.ask_code()
        self.ms.n -= 1
        self.assertFalse(self.c.check({**other}))
        self.assertFalse(self.c.is_connected())

    def test_a_pagina_so_vale_se_for_da_microsoft(self):
        for came, stays in (("https://golpe.com/microsoft.com", microsoft_account.PAGE), ("http://microsoft.com/x", microsoft_account.PAGE), ("https://login.microsoft.com/device", "https://login.microsoft.com/device"),
                           ("https://naomicrosoft.com/", microsoft_account.PAGE)):
            self.ms.page = came
            self.c.ask_code()
            self.assertEqual(self.c.public_item()["pagina"], stays)


class TestAccess(FromOutlook):
    def test_renova_e_guarda_o_novo_acesso_duradouro(self):
        self.enters()
        a, until = self.c.access_until()
        self.assertEqual((a, self.c.access()), (self.ms.access, self.ms.access))
        self.time[0] = until - 200
        b, _ = self.c.access_until()
        self.assertNotEqual(a, b, "com menos de 5 minutos, outro")
        self.assertEqual(self.c.read()["refresh_token"], self.ms.refresh)
        self.time[0] += 7200
        self.c.access()
        self.ms.errors = [(500, {})]
        self.assertIn("não respondeu", self.sentence(self.c.access, True))
        self.assertTrue(self.c.is_connected(), "fora do ar não é login vencido")

    def test_o_login_que_venceu(self):
        self.enters()
        self.choose("Trabalho", "outlook")
        self.ms.refresh = "outro"
        self.time[0] += 4000
        self.a.back()
        self.assertEqual((self.c.public_item()["vencido"], self.site.carried_items[-1]["outlook"]["parou"], self.site.carried_items[-1]["outlook"]["acesso"]), (microsoft_account.EXPIRED, True, ""))
        n = len(self.ms.requests)
        self.assertIn("venceu", self.sentence(self.c.access))
        self.assertEqual(len(self.ms.requests), n, "não tenta mais até entrar de novo")
        self.ms.refresh = "x"
        self.enters()
        self.assertEqual([i["nome"] for i in self.items("outlook") if i["sim"]], ["Trabalho"], "a escolhida continua")

    def test_a_lista_que_nao_vem(self):
        self.enters()
        for errors, sentence, after in (([(503, {})], "não respondeu agora", True), ([(403, {})], "não deixou ver as agendas", False), ([(200, b"cort")], "Não consegui falar", True)):
            self.ms.errors = list(errors)
            self.a.search_for("outlook")
            self.assertIn(sentence, self.a.public_item()["outlook"]["erro"])
            self.assertEqual((self.a.errors["outlook"]["depois"], len(self.items("outlook"))), (after, 3), "as de antes ficam")
        # o acesso que a Microsoft tirou antes da hora: renova uma vez; de novo, o login venceu
        self.ms.access = "outro"
        self.a.search_for("outlook")
        self.assertEqual(self.a.public_item()["outlook"]["erro"], "")
        self.ms.errors = [(401, {})]
        self.a.search_for("outlook")
        self.assertEqual(self.a.public_item()["outlook"]["erro"], "")
        self.c.open_ = lambda req, timeout: (_ for _ in ()).throw(urllib.error.HTTPError(req.full_url, 401, "", {}, io.BytesIO())) if "calendars" in req.full_url else urllib.request.urlopen(req, timeout=timeout)
        self.a.search_for("outlook")
        self.assertIn("venceu", self.a.public_item()["outlook"]["erro"])

    def test_sair_e_esquecer(self):
        self.enters()
        self.choose("Trabalho", "outlook")
        self.c.leave()
        self.a.take()
        self.assertEqual((self.site.carried_items[-1], self.c.read(), self.items("outlook")), ({}, {"client_id": APPLICATION}, []))
        self.assertIn("Entre com o Outlook em", self.sentence(self.c.access))
        self.enters()
        self.assertEqual([i["nome"] for i in self.items("outlook") if i["sim"]], ["Trabalho"], "a mesma conta: as escolhas voltam")
        self.c.leave()
        self.ms.sub = "beto"
        self.enters()
        self.assertEqual([i for i in self.items("outlook") if i["sim"]], [], "outra conta: começa de novo")
        self.c.forget()
        self.c.forget()
        self.assertEqual((self.c.read(), os.path.exists(self.c.file), self.c.who()), ({}, False, ""))


class TestServer(InServer, RBase):
    def setUp(self):
        super().setUp()
        self.connect_google(S)

    def test_do_desligado_a_agenda_escolhida(self):
        self.assertEqual(self.j("/api/outlook/login", {}), (400, {"erro": "Ligue antes a Agenda do Outlook."}))
        self.site.base = "site"
        self.calendars.take()
        self.assertEqual(self.j("/api/agendas/mudar", {"qual": "outlook", "on": True})[0], 200)
        self.assertEqual(self.j("/api/outlook/cliente", {"client_id": "x"}), (400, {"erro": microsoft_account.NOT_AN_ID}))
        self.assertEqual(self.j("/api/outlook/cliente", {"client_id": APPLICATION})[1]["outlook"]["cliente"], "••••4444")
        self.assertEqual(self.j("/api/outlook/login", {})[1]["outlook"]["codigo"], "ABCD1EFG")
        self.assertEqual(self.j("/api/outlook/cancelar", {})[1]["outlook"]["codigo"], "")
        self.ms.did_accept = True
        self.j("/api/outlook/login", {})
        self.waits(lambda: self.calendars.public_item()["outlook"]["itens"])
        e = self.j("/api/estado")[1]
        self.assertEqual((e["outlook"]["conectado"], e["outlook"]["email"], len(e["agendas"]["outlook"]["itens"])), (True, "a…@exemplo.com", 3))
        self.assertFalse(any(s in json.dumps(e) for s in SECRETS))
        self.assertIn("Outlook", json.loads(S.options_text())["agendas_de_fora"])
        self.assertEqual(self.j("/api/outlook/sair", {})[1]["outlook"]["conectado"], False)
        self.assertEqual(self.j("/api/outlook/esquecer", {})[1]["outlook"]["cliente"], "")
        self.assertEqual(self.j("/api/outlook/nada", {}), (400, {"erro": "Não achei."}))

    def waits(self, f):
        for _ in range(200):
            if f():
                return
            time.sleep(0.02)
        self.fail("não chegou")


if __name__ == "__main__":
    unittest.main()
