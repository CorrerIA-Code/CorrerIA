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
from tests.fake_google import CID, EMAIL, SEGREDO, GoogleFalso, MicrosoftFalsa, NoServidor, SiteFalso
from tests.base import pasta_temp
from tests.test_rounds import Base as RBase, S
from integrations import cloud_calendars  # noqa: E402
from integrations import google_account  # noqa: E402
from integrations import microsoft_account  # noqa: E402

FAMILIA, FERIADOS = "familia@group.calendar.google.com", "feriados@group.v.calendar.google.com"


class Base(NoServidor, unittest.TestCase):
    def setUp(self):
        self.g, self.ms = GoogleFalso(), MicrosoftFalsa()
        self.addCleanup(self.g.fechar)
        self.addCleanup(self.ms.fechar)
        self.dir, self.hora = pasta_temp(self), [1798470000.0]
        self.conta = google_account.Conta(os.path.join(self.dir, "google.json"), log=lambda *a: None, agora=lambda: self.hora[0], dormir=lambda s: None, token=self.g.url + "/token")
        self.conta.salvar_cliente(CID, SEGREDO)
        self.guardado, self.site, self.registro = {}, SiteFalso("site"), []
        self.outlook = microsoft_account.Conta(os.path.join(self.dir, "microsoft.json"), log=lambda *a: self.registro.append(a), agora=lambda: self.hora[0], dormir=self.dormir, login=self.ms.url)
        self.a = cloud_calendars.Agendas({"google": self.conta, "outlook": self.outlook}, lambda: json.loads(json.dumps(self.guardado)), self.gravar, self.site, lambda *a: self.registro.append(a), lambda: self.hora[0])
        self.aponta(cloud_calendars)

    def dormir(self, s):
        self.hora[0] += s

    def gravar(self, d):
        self.guardado = json.loads(json.dumps(d))

    def ligar(self, *quais):
        self.a.levar()
        for k in quais or ("google_agenda",):
            self.a.mudar({"qual": k, "on": True})
        self.entrar()

    def entrar(self):
        self.g.entrar(self.conta, self.a.escopos("google"))
        self.a.entrou("google")

    def itens(self, k="google_agenda"):
        return self.a.publico()[k]["itens"]

    def escolher(self, nome, k="google_agenda", sim=True):
        self.a.mudar({"qual": k, "id": next(i["id"] for i in self.itens(k) if i["nome"] == nome), "sim": sim})


class TestEscolhas(Base):
    def test_so_no_site_com_a_base_nele(self):
        for base in ("", "ha"):
            self.site.base = base
            self.a.levar()
            self.assertEqual((self.a.publico(), self.a.escopos("google")), ({"disponivel": False}, []))
            self.assertRaisesRegex(ValueError, "só existe no site", self.a.mudar, {"qual": "google_agenda", "on": True})
            self.a.proxima = 0
        self.assertEqual(self.site.levados, [])
        self.site.base = "aparelhos"
        self.a.levar()
        self.assertEqual([k for k, v in self.a.publico().items() if k != "disponivel" and not v["on"]], list(cloud_calendars.TIPOS))

    def test_no_home_assistant_pergunta_de_hora_em_hora(self):
        self.site.base, n = "", []
        self.a.site = lambda c: n.append(c)
        for minutos, quantas in ((0, 1), (1, 1), (59, 2)):
            self.hora[0] += minutos * 60
            self.a.volta()
            self.assertEqual(len(n), quantas)

    def test_a_pessoa_escolhe_e_so_as_escolhidas_vao(self):
        self.ligar("google_agenda", "google_tarefas")
        self.assertEqual([(i["nome"], i["grava"], i["sim"]) for i in self.itens()], [("Agenda do Google", True, False), ("Família", True, False), ("Feriados no Brasil", False, False)])
        self.assertEqual([i["nome"] for i in self.itens("google_tarefas")], ["Minhas tarefas", "Mercado"])
        self.assertEqual(self.site.levados[-1], {}, "nenhuma escolhida: nada vai")
        self.escolher("Família")
        self.escolher("Feriados no Brasil")
        self.escolher("Agenda do Google")
        self.escolher("Mercado", "google_tarefas")
        d = self.site.levados[-1]["google"]
        self.assertEqual((d["acesso"], d["parou"], d["vale"]), (self.g.acesso, False, int((self.hora[0] + 3539) * 1000)))
        self.assertEqual(d["itens"], [{"la": "primary", "tipo": "agenda", "nome": "Agenda do Google", "grava": True}, {"la": FAMILIA, "tipo": "agenda", "nome": "Família", "grava": True},
                                      {"la": FERIADOS, "tipo": "agenda", "nome": "Feriados no Brasil", "grava": False}, {"la": "L2", "tipo": "lista", "nome": "Mercado", "grava": True}])
        self.escolher("Família", sim=False)
        self.assertNotIn(FAMILIA, json.dumps(self.site.levados[-1]))
        # desligar tira do site e guarda as escolhas
        self.a.mudar({"qual": "google_agenda", "on": False})
        self.assertEqual([i["la"] for i in self.site.levados[-1]["google"]["itens"]], ["L2"])
        self.a.mudar({"qual": "google_agenda", "on": True})
        self.assertEqual([i["la"] for i in self.site.levados[-1]["google"]["itens"]], ["primary", FERIADOS, "L2"])
        # nem a tela nem o arquivo das escolhas têm o acesso ou o e-mail
        tudo = json.dumps([self.a.publico(), self.guardado])
        for x in (EMAIL, self.g.acesso, self.g.refresh, SEGREDO):
            self.assertNotIn(x, tudo)

    def test_o_que_nao_vale(self):
        self.ligar()
        for c, frase in (({"qual": "x", "on": True}, "só existe no site"), ({"qual": "google_agenda", "on": 1}, "Ligado ou desligado"), ({"qual": "google_agenda", "id": "x", "sim": True}, "Não achei"),
                         ({"qual": "google_agenda", "id": self.itens()[0]["id"]}, "Ligado ou desligado")):
            self.assertRaisesRegex(ValueError, frase, self.a.mudar, c)
        self.assertRaisesRegex(ValueError, "Ligue antes", self.a.atualizar, "google_tarefas")
        self.assertRaisesRegex(ValueError, "Ligue antes", self.a.atualizar, None)
        with mock.patch.object(cloud_calendars, "MAX_ITENS", 1):
            self.escolher("Família")
            self.assertRaisesRegex(ValueError, "até 1", self.escolher, "Feriados no Brasil")

    def test_cada_parte_pede_so_a_permissao_dela(self):
        self.ligar("google_agenda")
        q = self.conta.endereco_login(self.a.escopos("google"))
        self.assertIn("calendar.events", q)
        self.assertNotIn("tasks", q)
        self.a.mudar({"qual": "google_tarefas", "on": True})
        self.assertEqual([self.a.publico()[k]["falta"] for k in ("google_agenda", "google_tarefas")], ["", "permitir"])
        self.assertRaisesRegex(ValueError, "Falta permitir o Google Tasks", self.a.atualizar, "google_tarefas")
        self.g.nao_marca = {fake_google.AGENDA[1]}  # desmarcou uma das duas da agenda
        self.entrar()
        self.assertEqual([self.a.publico()[k]["falta"] for k in ("google_agenda", "google_tarefas")], ["permitir", ""])
        self.assertTrue(self.conta.conectado(), "o resto da conta continua")

    def test_uma_procura_que_falha_ou_volta_vazia_nao_muda_as_escolhas(self):
        self.ligar()
        self.escolher("Família")
        antes, todas = json.dumps(self.guardado), self.g.agendas
        self.g.agendas = []
        self.a.atualizar("google_agenda")
        self.assertEqual((json.dumps(self.guardado), self.a.publico()["google_agenda"]["erro"]), (antes, "Não achei nenhuma agenda nesta conta."))
        self.g.erros = [fake_google.erro(500)]
        self.a.atualizar("google_agenda")
        self.assertEqual((json.dumps(self.guardado), self.a.publico()["google_agenda"]["erro"]), (antes, "O Google não respondeu agora."))
        self.g.erros = [fake_google.erro(403, "accessNotConfigured")]
        self.a.atualizar("google_agenda")
        self.assertEqual(self.a.publico()["google_agenda"]["erro"], "Falta ativar a API do Google Agenda. Depois de ativar, espere alguns minutos e toque em Atualizar agora.")
        self.assertTrue(self.a.publico()["google_agenda"]["link"][1].endswith("calendar-json.googleapis.com"))
        self.assertEqual([i["la"] for i in self.site.levados[-1]["google"]["itens"]], [FAMILIA])
        # voltou, com uma a menos e outra com outro nome
        self.g.agendas, self.g.por_pagina = [dict(todas[1], summaryOverride="Casa"), todas[0]], 1
        self.a.atualizar("google_agenda")
        self.assertEqual([(i["nome"], i["sim"]) for i in self.itens()], [("Agenda do Google", False), ("Casa", True)])
        self.assertEqual(self.site.levados[-1]["google"]["itens"][0]["nome"], "Casa")

    def test_a_permissao_tirada_no_google(self):
        self.ligar()
        self.escolher("Família")
        self.g.deu = set()
        self.a.atualizar("google_agenda")
        p = self.a.publico()["google_agenda"]
        self.assertEqual((p["falta"], p["erro"]), ("permitir", google_account.PERMITIR_AGENDA))
        self.assertTrue(self.conta.conectado())


class TestLevar(Base):
    def test_o_acesso_se_renova_e_o_recusado_e_trocado_na_hora(self):
        self.ligar()
        self.escolher("Família")
        self.hora[0] += 3400  # faltam menos de 5 minutos
        self.g.acesso = "at-inventado-2"
        self.a.volta()
        self.assertEqual(self.site.levados[-1]["google"]["acesso"], "at-inventado-2")
        self.site.recusa, self.g.acesso, n = "at-inventado-2", "at-inventado-3", len(self.site.levados)
        self.a.volta()
        self.assertEqual([x["google"]["acesso"] for x in self.site.levados[n:]], ["at-inventado-2", "at-inventado-3"])

    def test_o_login_que_venceu_deixa_a_vista_o_que_ja_se_via(self):
        self.ligar()
        self.escolher("Família")
        self.g.refresh = "outro"
        self.hora[0] += 4000
        self.a.volta()
        d = self.site.levados[-1]["google"]
        self.assertEqual((d["acesso"], d["parou"], [i["la"] for i in d["itens"]]), ("", True, [FAMILIA]))
        self.assertEqual([i["nome"] for i in self.itens() if i["sim"]], ["Família"])
        # entrou de novo com a mesma conta: tudo como estava
        self.entrar()
        self.assertEqual((self.site.levados[-1]["google"]["parou"], len(self.site.levados[-1]["google"]["itens"])), (False, 1))

    def test_o_google_fora_do_ar_na_renovacao_nao_pede_para_entrar(self):
        self.ligar()
        self.escolher("Família")
        self.hora[0] += 4000
        self.conta.token_url = "http://127.0.0.1:9/token"
        self.a.volta()
        d = self.site.levados[-1]["google"]
        self.assertEqual((d["acesso"], d["parou"], len(d["itens"])), ("", False, 1))

    def test_sair_tira_do_site_e_outra_conta_comeca_de_novo(self):
        self.ligar("google_agenda", "google_tarefas")
        self.escolher("Família")
        self.escolher("Mercado", "google_tarefas")
        self.conta.sair()
        self.a.levar()
        self.assertEqual((self.site.levados[-1], self.itens()), ({}, []))
        self.entrar()
        self.assertEqual(len(self.site.levados[-1]["google"]["itens"]), 2, "a mesma conta: as escolhas voltam")
        self.conta.sair()
        self.g.sub, self.g.email = "2002", "beto@exemplo.com"
        self.entrar()
        self.assertEqual((self.site.levados[-1], [i["sim"] for i in self.itens() + self.itens("google_tarefas")]), ({}, [False] * 5))

    def test_o_site_que_nao_responde(self):
        self.ligar()
        self.site.caiu = True
        self.a.volta()
        self.a.volta()
        self.assertEqual(len(self.registro), 1, "uma vez no registro, e não a cada minuto")
        self.assertTrue(self.a.publico()["disponivel"])
        self.site.caiu = False
        self.a.volta()
        self.site.base = "ha"  # a base voltou para o Home Assistant
        self.a.volta()
        self.assertEqual(self.a.publico(), {"disponivel": False})

    def test_uma_vez_por_dia_procura_e_a_que_falhou_tenta_de_novo(self):
        self.ligar()
        n = lambda: len(self.g.pedidos_a("calendarList"))  # noqa: E731
        ja = n()
        self.a.volta()
        self.assertEqual(n(), ja)
        self.hora[0] += 86401
        self.g.erros = [fake_google.erro(503)]
        self.a.volta()
        self.assertEqual((n(), self.a.publico()["google_agenda"]["erro"]), (ja + 1, "O Google não respondeu agora."))
        self.hora[0] += 601
        self.a.volta()
        self.assertEqual((n(), self.a.publico()["google_agenda"]["erro"]), (ja + 2, ""))

    def test_o_erro_de_cada_uma_aparece_na_escolhida(self):
        self.ligar()
        self.escolher("Família")
        self.site.erros[FAMILIA] = "O Google não respondeu. Tente de novo daqui a pouco."
        self.a.volta()
        self.assertEqual([i["erro"] for i in self.itens()], ["", self.site.erros[FAMILIA], ""])


class TestNoServidor(NoServidor, RBase):
    def setUp(self):
        super().setUp()
        self.ligar_google(S)
        self.site.base = "site"
        self.agendas.levar()

    def test_pela_tela(self):
        self.assertEqual(self.j("/api/google/login", {}), (400, {"erro": "Ligue antes uma parte da Conta do Google."}))
        self.assertEqual(self.j("/api/agendas/mudar", {"qual": "google_agenda", "on": True})[0], 200)
        self.assertEqual(self.j("/api/google/cliente", {"client_id": CID, "client_secret": SEGREDO})[0], 200)
        url = self.j("/api/google/login", {})[1]["url"]
        self.assertIn("calendar.events", url)
        self.assertNotIn("gmail", url)
        st, e = self.j("/api/google/concluir", {"endereco": self.g.consentir(url)})
        self.assertEqual((st, len(e["agendas"]["google_agenda"]["itens"])), (200, 3))
        fam = e["agendas"]["google_agenda"]["itens"][1]
        st, e = self.j("/api/agendas/mudar", {"qual": "google_agenda", "id": fam["id"], "sim": True})
        self.assertEqual((st, e["agendas"]["google_agenda"]["itens"][1]["sim"], len(self.site.levados[-1]["google"]["itens"])), (200, True, 1))
        self.assertEqual(self.j("/api/agendas/atualizar", {"qual": "google_agenda"})[0], 200)
        self.assertEqual(self.j("/api/agendas/atualizar", {"qual": "google_tarefas"})[0], 400)
        self.assertEqual(self.j("/api/agendas/nada", {})[0], 400)
        for x in (EMAIL, FAMILIA, self.g.acesso, self.g.refresh, SEGREDO):
            self.assertNotIn(x, json.dumps(e))
        self.assertIn('"agendas_de_fora": ["Google Agenda"]', S.texto_opcoes())
        # o backup leva as escolhas, e nunca o login
        z = zipfile.ZipFile(io.BytesIO(S.exportar_zip()))
        self.assertIn(FAMILIA, z.read("agendas.json").decode())
        self.assertFalse([n for n in z.namelist() if self.g.refresh.encode() in z.read(n) or SEGREDO.encode() in z.read(n)])
        self.j("/api/google/sair", {})
        self.assertEqual(self.site.levados[-1], {})

    def test_comecar_do_zero_tira_tudo(self):
        self.j("/api/agendas/mudar", {"qual": "google_agenda", "on": True})
        self.conta.salvar_cliente(CID, SEGREDO)
        self.g.entrar(self.conta, self.agendas.escopos("google"))
        self.agendas.entrou("google")
        self.agendas.mudar({"qual": "google_agenda", "id": self.agendas.publico()["google_agenda"]["itens"][1]["id"], "sim": True})
        self.assertTrue(self.site.levados[-1])
        S.comecar_do_zero()
        self.assertFalse(os.path.exists(S.AGENDAS_ARQ))
        for _ in range(200):
            if not self.site.levados[-1]:
                break
            __import__("time").sleep(0.01)
        self.assertEqual((self.site.levados[-1], self.agendas.publico()["google_agenda"]["on"]), ({}, False))

    def test_o_caminho_ate_a_ponte(self):
        vistos = []

        def falso(caminho, corpo=None, timeout=0):
            vistos.append((caminho, corpo))
            return {"base": "site"}
        with mock.patch.object(S, "TOKEN", ""):
            self.assertIsNone(S.site_agendas(None))
        with mock.patch.object(S, "TOKEN", "x"), mock.patch.object(S, "ha_get", falso), mock.patch.object(S, "ha_post", falso):
            S.site_agendas(None)
            S.site_agendas({"google": {}})
        self.assertEqual(vistos, [("/correria/agendas", None), ("/correria/agendas", {"contas": {"google": {}}})])
        for codigo, volta in ((404, None), (502, "erro")):
            def cai(*a, **k):
                raise urllib.error.HTTPError("x", codigo, "x", {}, io.BytesIO(b""))
            with mock.patch.object(S, "TOKEN", "x"), mock.patch.object(S, "ha_get", cai):
                if volta is None:
                    self.assertIsNone(S.site_agendas(None))
                else:
                    self.assertRaises(OSError, S.site_agendas, None)


if __name__ == "__main__":
    unittest.main()
