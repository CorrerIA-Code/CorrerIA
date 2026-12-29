"""CorrerIA 1.201.0: a conta da Microsoft para a agenda do Outlook no site do CorrerIA: o login pelo código, o acesso que se renova, as agendas e o
que cada recusa diz. Contra a Microsoft de mentira (fake_google.py). A leitura e a gravação têm os testes da ponte (site/tests/outlook.test.mjs)."""
import io
import json
import os
import time
import unittest
import urllib.error
import urllib.request

from tests.fake_google import APLICATIVO, NoServidor
from tests.test_calendars import Base
from tests.test_rounds import Base as RBase, S
from integrations import microsoft_account  # noqa: E402
from integrations.google_account import ErroGoogle  # noqa: E402

SEGREDOS = ("segredo-", "refresh-ms", "acesso-ms", "ana.inventada")


class DoOutlook(Base):
    def setUp(self):
        super().setUp()
        self.c = self.outlook
        self.a.levar()
        self.a.mudar({"qual": "outlook", "on": True})
        self.c.salvar_cliente(APLICATIVO)

    def entra(self):
        self.ms.aceitou = True
        self.c.esperar(self.c.pedir_codigo(), lambda: self.a.entrou("outlook"))

    def frase(self, f, *a):
        with self.assertRaises(ErroGoogle) as e:
            f(*a)
        return str(e.exception)


class TestLogin(DoOutlook):
    def test_o_id_do_aplicativo(self):
        self.c.esquecer()
        for x, frase in (("", "Cole o ID"), ("abc", "36 letras e números"), (APLICATIVO + "x", "36 letras")):
            self.assertIn(frase, self.frase(self.c.salvar_cliente, x))
        self.assertIn("Primeiro o ID", self.frase(self.c.pedir_codigo))
        self.c.salvar_cliente(f" {APLICATIVO.upper()} ")
        self.assertEqual(self.c.publico(), {"cliente": "••••4444", "conectado": False, "vencido": "", "email": "", "codigo": "", "pagina": "", "erro": ""})

    def test_do_codigo_as_agendas(self):
        p = self.c.pedir_codigo()
        d = dict(x.split("=") for x in self.ms.pedidos[-1][3].decode().split("&"))
        self.assertEqual((self.ms.pedidos[-1][1], d["client_id"], d["scope"]),
                         ("/common/oauth2/v2.0/devicecode", APLICATIVO, "offline_access+openid+email+https%3A%2F%2Fgraph.microsoft.com%2FCalendars.ReadWrite"))
        self.assertEqual((self.c.publico()["codigo"], self.c.publico()["pagina"]), ("ABCD1EFG", "https://microsoft.com/devicelogin"))
        self.assertFalse(self.c.conferir(p), "a pessoa ainda não colou")
        self.assertEqual(self.c.publico()["codigo"], "ABCD1EFG")
        self.ms.erros = [(503, {}), (200, b"cortad")]
        self.assertFalse(self.c.conferir(p) or self.c.conferir(p), "um instante sem resposta não acaba com o código")
        self.ms.aceitou, entrou = True, []
        self.c.esperar(p, lambda: (entrou.append(1), self.a.entrou("outlook")))
        self.assertEqual((entrou, self.c.publico()), ([1], {"cliente": "••••4444", "conectado": True, "vencido": "", "email": "a…@exemplo.com", "codigo": "", "pagina": "", "erro": ""}))
        self.assertEqual([(i["nome"], i["grava"], i["sim"]) for i in self.itens("outlook")], [("Agenda do Outlook", True, False), ("Trabalho", True, False), ("Feriados", False, False)], "de duas páginas")
        self.escolher("Agenda do Outlook", "outlook")
        d = self.site.levados[-1]["outlook"]
        self.assertEqual((d["acesso"], d["itens"]), (self.ms.acesso, [{"la": "AAMkC/1=", "tipo": "agenda", "nome": "Agenda do Outlook", "grava": True}]))
        self.assertFalse(any(s in str(x) for s in SEGREDOS for x in (self.registro, self.a.publico(), self.c.publico(), self.guardado)))
        self.assertNotIn("codigo", self.c.ler())

    def test_o_registro_so_para_contas_pessoais(self):
        self.ms.so_pessoal = True
        self.entra()
        self.assertEqual((self.c.conectado(), self.c.ler()["onde"]), (True, "consumers"))
        self.c.acesso(novo=True)
        self.assertEqual(self.ms.pedidos[-1][1], "/consumers/oauth2/v2.0/token")

    def test_o_que_cada_recusa_diz(self):
        for recusa, frase in ((("invalid_client", "AADSTS7000218: client_secret"), "ligue Permitir fluxos de clientes públicos"), (("unauthorized_client", "AADSTS700016"), "não achou este aplicativo"),
                              (("invalid_request", "AADSTS50194: not multi-tenant"), "só aceita as contas da organização"), (("outra", ""), "A Microsoft recusou o login.")):
            self.ms.recusa_codigo = recusa
            self.assertIn(frase, self.frase(self.c.pedir_codigo))
        self.ms.recusa_codigo = None
        self.ms.erros = [(429, {})]
        self.assertIn("não respondeu agora", self.frase(self.c.pedir_codigo))
        for recusa, frase in ((("authorization_declined", ""), "A permissão não foi dada."), (("expired_token", ""), "O código venceu."), (("invalid_client", "AADSTS7000218"), "fluxos de clientes públicos")):
            self.ms.recusa = recusa
            self.c.esperar(self.c.pedir_codigo())
            self.assertIn(frase, self.c.publico()["erro"])
            self.assertEqual(self.c.publico()["codigo"], "")
        # aceitou, mas sem a agenda
        self.ms.recusa, self.ms.escopo = None, "openid email"
        self.entra()
        self.assertEqual((self.c.conectado(), self.c.publico()["erro"]), (False, microsoft_account.FALTOU))

    def test_o_codigo_que_vence_ou_se_cancela(self):
        self.c.esperar(self.c.pedir_codigo())
        self.assertEqual(self.c.publico()["erro"], "O código venceu. Toque em Entrar com o Outlook de novo.")
        self.assertEqual(self.hora[0], 1798470000.0 + 900, "15 minutos, de 5 em 5 segundos")
        self.assertEqual(sum(p[1].endswith("/token") for p in self.ms.pedidos), 179)
        p = self.c.pedir_codigo()
        self.assertEqual(self.c.publico()["erro"], "")
        self.ms.recusa = ("slow_down", "")
        self.c.conferir(p)
        self.assertEqual(p["cada"], 10, "a Microsoft pediu mais devagar")
        self.ms.recusa = None
        self.c.cancelar()
        n = len(self.ms.pedidos)
        self.c.esperar(p)
        self.assertEqual((len(self.ms.pedidos), self.c.publico()["codigo"]), (n, ""))
        # um código novo encerra a espera do outro; a resposta do antigo não entra
        self.ms.aceitou, outro = True, self.c.pedir_codigo()
        self.ms.n -= 1
        self.assertFalse(self.c.conferir({**outro}))
        self.assertFalse(self.c.conectado())

    def test_a_pagina_so_vale_se_for_da_microsoft(self):
        for veio, fica in (("https://golpe.com/microsoft.com", microsoft_account.PAGINA), ("http://microsoft.com/x", microsoft_account.PAGINA), ("https://login.microsoft.com/device", "https://login.microsoft.com/device"),
                           ("https://naomicrosoft.com/", microsoft_account.PAGINA)):
            self.ms.pagina = veio
            self.c.pedir_codigo()
            self.assertEqual(self.c.publico()["pagina"], fica)


class TestAcesso(DoOutlook):
    def test_renova_e_guarda_o_novo_acesso_duradouro(self):
        self.entra()
        a, ate = self.c.acesso_ate()
        self.assertEqual((a, self.c.acesso()), (self.ms.acesso, self.ms.acesso))
        self.hora[0] = ate - 200
        b, _ = self.c.acesso_ate()
        self.assertNotEqual(a, b, "com menos de 5 minutos, outro")
        self.assertEqual(self.c.ler()["refresh_token"], self.ms.refresh)
        self.hora[0] += 7200
        self.c.acesso()
        self.ms.erros = [(500, {})]
        self.assertIn("não respondeu", self.frase(self.c.acesso, True))
        self.assertTrue(self.c.conectado(), "fora do ar não é login vencido")

    def test_o_login_que_venceu(self):
        self.entra()
        self.escolher("Trabalho", "outlook")
        self.ms.refresh = "outro"
        self.hora[0] += 4000
        self.a.volta()
        self.assertEqual((self.c.publico()["vencido"], self.site.levados[-1]["outlook"]["parou"], self.site.levados[-1]["outlook"]["acesso"]), (microsoft_account.VENCEU, True, ""))
        n = len(self.ms.pedidos)
        self.assertIn("venceu", self.frase(self.c.acesso))
        self.assertEqual(len(self.ms.pedidos), n, "não tenta mais até entrar de novo")
        self.ms.refresh = "x"
        self.entra()
        self.assertEqual([i["nome"] for i in self.itens("outlook") if i["sim"]], ["Trabalho"], "a escolhida continua")

    def test_a_lista_que_nao_vem(self):
        self.entra()
        for erros, frase, depois in (([(503, {})], "não respondeu agora", True), ([(403, {})], "não deixou ver as agendas", False), ([(200, b"cort")], "Não consegui falar", True)):
            self.ms.erros = list(erros)
            self.a.procurar("outlook")
            self.assertIn(frase, self.a.publico()["outlook"]["erro"])
            self.assertEqual((self.a.erros["outlook"]["depois"], len(self.itens("outlook"))), (depois, 3), "as de antes ficam")
        # o acesso que a Microsoft tirou antes da hora: renova uma vez; de novo, o login venceu
        self.ms.acesso = "outro"
        self.a.procurar("outlook")
        self.assertEqual(self.a.publico()["outlook"]["erro"], "")
        self.ms.erros = [(401, {})]
        self.a.procurar("outlook")
        self.assertEqual(self.a.publico()["outlook"]["erro"], "")
        self.c.abrir = lambda req, timeout: (_ for _ in ()).throw(urllib.error.HTTPError(req.full_url, 401, "", {}, io.BytesIO())) if "calendars" in req.full_url else urllib.request.urlopen(req, timeout=timeout)
        self.a.procurar("outlook")
        self.assertIn("venceu", self.a.publico()["outlook"]["erro"])

    def test_sair_e_esquecer(self):
        self.entra()
        self.escolher("Trabalho", "outlook")
        self.c.sair()
        self.a.levar()
        self.assertEqual((self.site.levados[-1], self.c.ler(), self.itens("outlook")), ({}, {"client_id": APLICATIVO}, []))
        self.assertIn("Entre com o Outlook em", self.frase(self.c.acesso))
        self.entra()
        self.assertEqual([i["nome"] for i in self.itens("outlook") if i["sim"]], ["Trabalho"], "a mesma conta: as escolhas voltam")
        self.c.sair()
        self.ms.sub = "beto"
        self.entra()
        self.assertEqual([i for i in self.itens("outlook") if i["sim"]], [], "outra conta: começa de novo")
        self.c.esquecer()
        self.c.esquecer()
        self.assertEqual((self.c.ler(), os.path.exists(self.c.arquivo), self.c.quem()), ({}, False, ""))


class TestServidor(NoServidor, RBase):
    def setUp(self):
        super().setUp()
        self.ligar_google(S)

    def test_do_desligado_a_agenda_escolhida(self):
        self.assertEqual(self.j("/api/outlook/login", {}), (400, {"erro": "Ligue antes a Agenda do Outlook."}))
        self.site.base = "site"
        self.agendas.levar()
        self.assertEqual(self.j("/api/agendas/mudar", {"qual": "outlook", "on": True})[0], 200)
        self.assertEqual(self.j("/api/outlook/cliente", {"client_id": "x"}), (400, {"erro": microsoft_account.NAO_E_ID}))
        self.assertEqual(self.j("/api/outlook/cliente", {"client_id": APLICATIVO})[1]["outlook"]["cliente"], "••••4444")
        self.assertEqual(self.j("/api/outlook/login", {})[1]["outlook"]["codigo"], "ABCD1EFG")
        self.assertEqual(self.j("/api/outlook/cancelar", {})[1]["outlook"]["codigo"], "")
        self.ms.aceitou = True
        self.j("/api/outlook/login", {})
        self.espera(lambda: self.agendas.publico()["outlook"]["itens"])
        e = self.j("/api/estado")[1]
        self.assertEqual((e["outlook"]["conectado"], e["outlook"]["email"], len(e["agendas"]["outlook"]["itens"])), (True, "a…@exemplo.com", 3))
        self.assertFalse(any(s in json.dumps(e) for s in SEGREDOS))
        self.assertIn("Outlook", json.loads(S.texto_opcoes())["agendas_de_fora"])
        self.assertEqual(self.j("/api/outlook/sair", {})[1]["outlook"]["conectado"], False)
        self.assertEqual(self.j("/api/outlook/esquecer", {})[1]["outlook"]["cliente"], "")
        self.assertEqual(self.j("/api/outlook/nada", {}), (400, {"erro": "Não achei."}))

    def espera(self, f):
        for _ in range(200):
            if f():
                return
            time.sleep(0.02)
        self.fail("não chegou")


if __name__ == "__main__":
    unittest.main()
