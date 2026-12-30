"""O que era do item vendido nos outros apps, parar o escolhido e voltar. Os três apps são de mentira (FakeApp) e a casa é inventada."""
import json
import os
import tempfile
import threading
import unittest
from datetime import date
from http.server import ThreadingHTTPServer
import unittest.mock as mock

from tests.base import FakeApp
from tests.test_server import S, request_url  # antes: põe a pasta do app no caminho dos imports

from integrations import apps as A  # noqa: E402
from services import sold_item as V  # noqa: E402


def f(name, *fields, deletes=False):
    return {"nome": name, "titulo": name, "descricao": name, "grava": True, "apaga": deletes,
            "entrada": {"type": "object", "properties": {c: {"type": "string"} for c in fields}, "required": [], "additionalProperties": False}}


CHRONO = [f("cadastros"), f("apagar_compromisso", "id", "escopo", deletes=True), f("trazer_de_volta", "id"), f("anotar_quilometros", "carro", "tirar_carro", "voltar_carro")]
GER = [f("cadastros"), f("encerrar_fixo", "id", "a_partir", deletes=True), f("reabrir_fixo", "id")]
RES = [f("tarefas", "equipamento", "situacao"), f("apagar_tarefa", "id", deletes=True), f("trazer_de_volta", "id")]
REGISTERED = [
    {"id": "calendar.casa|oleo|2027-01-10", "tipo": "Manutenção", "nome": "Trocar o óleo", "repete": "a cada 6 meses", "proxima": "2027-01-10", "carro": "Solaris 1.0"},
    {"id": "calendar.casa|lava|1", "tipo": "Rotina", "nome": "Lavar o carro", "repete": "toda semana"},
    {"id": "calendar.casa|ipva|1", "tipo": "Conta", "nome": "IPVA", "repete": "todo ano"},
    {"id": "calendar.casa|ar|1", "tipo": "Manutenção", "nome": "Limpar o ar", "equipamentos": ["Ar da sala"], "repete": "a cada 3 meses"},
    {"id": "calendar.casa|outro|1", "tipo": "Manutenção", "nome": "Pneus", "carro": "Aurora 2.0"},
    {"id": "calendar.casa|rem|1", "tipo": "Remédio", "nome": "Solaris vitamina"}, {"nome": "sem id"}, "x"]
RECURRINGS = [
    {"id": "r-seg", "descricao": "Seguro do Solaris", "tipo": "despesa", "valor": 210.5, "repete": "mensal", "desde": "2025-01"},
    {"id": "r-tri", "descricao": "Garagem", "tipo": "despesa", "valor": 1300, "repete": "meses", "cada": 3, "desde": "2025-01"},
    {"id": "r-vida", "descricao": "Seguro de vida", "tipo": "despesa", "valor": 50, "repete": "mensal", "desde": "2025-01"},
    {"id": "r-fim", "descricao": "Seguro do Solaris", "tipo": "despesa", "valor": 1, "repete": "mensal", "desde": "2025-01", "ate": "2026-10"},
    {"id": "r-vem", "descricao": "Seguro do Solaris", "tipo": "despesa", "valor": 1, "repete": "mensal", "desde": "2027-05"},
    {"id": "r-rec", "descricao": "Aluguel do Solaris", "tipo": "receita", "valor": 1, "repete": "mensal", "desde": "2025-01"}]
TASKS = [{"id": "todo.casa:t1", "lista": "Casa", "texto": "Trocar o limpador", "prazo": "2026-11-20 08:00"},
           {"id": "todo.casa:t2", "lista": "Casa", "texto": "Trocar o óleo", "cronologia": "manutenção (vem do CronologIA)"},
           {"id": "todo.casa:t3", "lista": "Casa", "texto": "Achar o manual"}]
CAR = {"id": "solaris1", "nome": "Solaris 1.0", "carro": True, "carros": ["Solaris"]}
TODAY = date(2026, 11, 2)


class Home(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.logs, self.apps = [], {}

    def app(self, which, tools, responses):
        a = FakeApp(V.NAME[which], tools)
        self.addCleanup(a.close)
        from_before = a.route_list["/api/integracao/ferramentas"]

        def route(h, c):
            if h.command == "GET":
                return from_before(h, c)
            a.done.append(c)
            r = responses.get(c["nome"], "Feito.")
            r = r(c["argumentos"]) if callable(r) else r
            return r if isinstance(r, tuple) else (200, {"texto": r if isinstance(r, str) else json.dumps(r)})
        a.route_list["/api/integracao/ferramentas"] = route
        a.publish(self.t.name, which)
        self.apps[which] = a
        return a

    def the_three(self, **more):
        self.app("cronologia", CHRONO, {"cadastros": {"cadastrados": REGISTERED}, "apagar_compromisso": "Apagado (este e os próximos): X. Para desfazer: cronologia_trazer_de_volta, id ab12.",
                                       "anotar_quilometros": "Solaris: fora da lista. Para desfazer: cronologia_anotar_quilometros, carro c77, voltar_carro true.", **more.get("cronologia", {})})
        self.app("gerencia", GER, {"cadastros": {"fixos": RECURRINGS}, "encerrar_fixo": "Fixo encerrado. Para desfazer: gerencia_reabrir_fixo, id r-seg.", **more.get("gerencia", {})})
        self.app("resolvia", RES, {"tarefas": {"tarefas": TASKS}, "apagar_tarefa": "Apagada: X (Casa). Para desfazer: resolvia_trazer_de_volta, id 9f9f.", **more.get("resolvia", {})})

    def sale(self, **k):
        return V.Sale(A.Apps(self.t.name, lambda *a: self.logs.append(a)), lambda *a: self.logs.append(a), today=lambda: TODAY, **k)

    def did_call(self, which):
        return [(c["nome"], c["argumentos"]) for c in self.apps[which].done if c["nome"] not in ("cadastros", "tarefas")]


class WhatStayed(Home):
    def test_o_carro(self):
        self.the_three()
        d = self.sale().view(CAR)
        self.assertEqual([(i["app"], i["tipo"], i["nome"], i["diz"]) for i in d["itens"]], [
            ("CronologIA", "evento", "Trocar o óleo", "Manutenção · a cada 6 meses · próxima em 10/01/2027"),
            ("CronologIA", "evento", "Lavar o carro", "Rotina · toda semana"),
            ("CronologIA", "evento", "IPVA", "Conta · todo ano"),
            ("CronologIA", "carro", "Solaris", "Carro na lista dos quilômetros"),
            ("GerencIA", "fixo", "Seguro do Solaris", "R$ 210,50 por mês · fica até 11/2026"),
            ("GerencIA", "fixo", "Garagem", "R$ 1.300,00 a cada 3 meses · fica até 11/2026"),
            ("ResolvIA", "tarefa", "Trocar o limpador", "Tarefa em Casa · até 20/11/2026"),
            ("ResolvIA", "tarefa", "Achar o manual", "Tarefa em Casa")])
        self.assertEqual(d["mudos"], [])
        self.assertEqual(self.apps["resolvia"].done[0]["argumentos"], {"equipamento": "solaris1", "situacao": "pendentes"})

    def test_um_item_da_casa_nao_leva_o_que_e_de_outro(self):
        self.the_three()
        d = self.sale().view({"id": "ar1", "nome": "Ar da sala"})
        self.assertEqual([i["nome"] for i in d["itens"] if i["app"] != "ResolvIA"], ["Limpar o ar"])

    def test_sem_o_app_de_antes_ou_mudo(self):
        self.assertEqual(self.sale().view(CAR), {"itens": [], "mudos": []})
        self.app("gerencia", GER[:2], {"cadastros": {"fixos": RECURRINGS}})  # sem o voltar, não se oferece
        self.app("resolvia", [f("tarefas", "situacao"), *RES[1:]], {})
        self.app("cronologia", CHRONO, {"cadastros": (500, {"erro": "caiu"})})
        d = self.sale().view(CAR)
        self.assertEqual((d["itens"], d["mudos"]), ([], ["CronologIA"]))
        self.assertTrue(self.logs)

    def test_a_resposta_estranha_e_o_pedido_errado(self):
        self.the_three(gerencia={"cadastros": "oi"}, resolvia={"tarefas": "[1]"})
        self.assertEqual({i["app"] for i in self.sale().view(CAR)["itens"]}, {"CronologIA"})
        for bad in ({}, {"id": "a b", "nome": "X"}, {"id": "a", "nome": " "}, {"id": 3, "nome": "X"}):
            with self.assertRaisesRegex(ValueError, "Diga o item"):
                self.sale().view(bad)

    def test_parecido(self):
        for name, text, eq, car, yes in (
                ("Geladeira Aurora", "Limpar a geladeira", (), False, True), ("TV Lume 55", "Limpar a tela", (), False, False), ("Sofá azul da sala", "Pintar a sala de azul", (), False, False),
                ("Moto Solaris 160", "Seguro da moto", (), True, True), ("Moto Solaris 160", "Seguro residencial", (), True, False), ("Geladeira", "Seguro", (), False, False),
                ("Ar da sala", "Trocar o gás", ("ar da SALA",), False, True), ("Ar da sala", "Ar da sala: gás", ("Ar do quarto",), False, False), ("de", "de casa", (), False, False)):
            self.assertEqual(V.similar(name, text, eq, car), yes, (name, text))
        self.assertEqual([V.next_month(date(2026, 11, 30)), V.next_month(date(2026, 12, 1))], ["2026-12", "2027-01"])


class StopAndReturn(Home):
    def test_para_so_o_escolhido_e_volta(self):
        self.the_three()
        v = self.sale()
        ids = {i["nome"]: i["id"] for i in v.view(CAR)["itens"]}
        r = v.terminate({**CAR, "ids": [ids["Solaris"], ids["Trocar o óleo"], ids["Seguro do Solaris"], ids["Trocar o limpador"], ids["Trocar o óleo"], "cronologia|evento|calendar.casa|rem|1"]})
        self.assertEqual(r["feitos"], [{"app": "CronologIA", "tipo": "evento", "nome": "Trocar o óleo", "volta": "ab12"}, {"app": "GerencIA", "tipo": "fixo", "nome": "Seguro do Solaris", "volta": "r-seg"},
                                       {"app": "ResolvIA", "tipo": "tarefa", "nome": "Trocar o limpador", "volta": "9f9f"}, {"app": "CronologIA", "tipo": "carro", "nome": "Solaris", "volta": "c77"}])
        self.assertEqual(r["falhas"], [{"app": "CronologIA", "nome": "", "erro": "não está mais lá"}], "o que o ver não mostra não se para")
        self.assertEqual(self.did_call("cronologia"), [("apagar_compromisso", {"id": "calendar.casa|oleo|2027-01-10", "escopo": "este_e_proximos"}), ("anotar_quilometros", {"carro": "Solaris", "tirar_carro": True})])
        self.assertEqual(self.did_call("gerencia"), [("encerrar_fixo", {"id": "r-seg", "a_partir": "2026-12"})])
        self.assertEqual(self.did_call("resolvia"), [("apagar_tarefa", {"id": "todo.casa:t1"})])
        self.assertEqual(v.go_back({"feitos": [*r["feitos"], {"tipo": "x", "volta": "1"}, {"tipo": "fixo", "volta": ""}, 3]}), {"voltaram": 4, "falhas": []})
        self.assertEqual(self.did_call("cronologia")[2:], [("anotar_quilometros", {"carro": "c77", "voltar_carro": True}), ("trazer_de_volta", {"id": "ab12"})], "o carro volta antes da manutenção")
        self.assertEqual(self.did_call("gerencia")[1:], [("reabrir_fixo", {"id": "r-seg"})])
        self.assertEqual(self.did_call("resolvia")[1:], [("trazer_de_volta", {"id": "9f9f"})])

    def test_o_que_nao_deu_e_dito(self):
        self.the_three(cronologia={"apagar_compromisso": (400, {"erro": "O calendário Casa não deixa apagar eventos."})}, gerencia={"encerrar_fixo": "Encerrado."})
        v = self.sale()
        ids = [i["id"] for i in v.view(CAR)["itens"] if i["nome"] in ("Trocar o óleo", "Garagem")]
        r = v.terminate({**CAR, "ids": ids})
        self.assertEqual(r["falhas"], [{"app": "CronologIA", "nome": "Trocar o óleo", "erro": "O calendário Casa não deixa apagar eventos."}])
        self.assertEqual(r["feitos"], [{"app": "GerencIA", "tipo": "fixo", "nome": "Garagem", "volta": ""}], "sem o como desfazer, o InventarIA não oferece")
        os.remove(os.path.join(self.t.name, "gerencia", "correria.json"))
        self.apps["resolvia"].close()
        d = self.sale().go_back({"feitos": [{"tipo": "fixo", "volta": "r1", "nome": "Garagem"}, {"tipo": "tarefa", "volta": "t", "nome": "Achar"}]})
        self.assertEqual(d, {"voltaram": 0, "falhas": [{"app": "ResolvIA", "nome": "Achar", "erro": "o ResolvIA não respondeu"}, {"app": "GerencIA", "nome": "Garagem", "erro": "o GerencIA não está ligado ao CorrerIA"}]})
        for route, body, says in (("terminate", CAR, "Diga o que parar"), ("go_back", {}, "Nada para voltar")):
            with self.assertRaisesRegex(ValueError, says):
                getattr(v, route)(body)

    def test_sem_tempo_nao_some(self):
        self.the_three()
        hour_list = iter([0, 1, V.DUE_DATE + 1, V.DUE_DATE + 2])
        v = self.sale(now=lambda: next(hour_list))
        ids = [i["id"] for i in v.view(CAR)["itens"] if i["tipo"] == "fixo"]
        r = v.terminate({**CAR, "ids": ids})
        self.assertEqual((len(r["feitos"]), r["falhas"]), (1, [{"app": "GerencIA", "nome": "Garagem", "erro": "não deu tempo"}]))


class ViaNetwork(Home):
    def test_so_o_inventaria_com_a_chave(self):
        self.the_three()
        keys = {"inventario": "chave-inv", "gerencia": "chave-ger"}
        h = ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
        threading.Thread(target=h.serve_forever, daemon=True).start()
        self.addCleanup(h.server_close)
        self.addCleanup(h.shutdown)
        url = f"http://127.0.0.1:{h.server_address[1]}/api/central/venda/"
        with mock.patch.object(S.CENTRAL, "app_key", side_effect=lambda a: keys.get(a, "")), mock.patch.object(S, "SALE", self.sale()):
            def goes(route, body, app="inventario", key="chave-inv"):
                st, b = request_url(url + route, "POST", body, {"X-App": app, "Authorization": f"Bearer {key}"})
                return st, json.loads(b)
            st, d = goes("ver", CAR)
            self.assertEqual((st, len(d["itens"])), (200, 8))
            self.assertEqual(goes("ver", CAR, key="errada")[0], 401)
            self.assertEqual(goes("ver", CAR, "gerencia", "chave-ger")[0], 403)
            self.assertEqual(goes("encerrar", CAR), (400, {"erro": "Diga o que parar."}))
            self.assertEqual(goes("encerrar", {**CAR, "ids": [d["itens"][0]["id"]]})[1]["feitos"][0]["volta"], "ab12")
            self.assertEqual(goes("voltar", {"feitos": [{"tipo": "evento", "volta": "ab12"}]})[1], {"voltaram": 1, "falhas": []})
            self.assertEqual(goes("nada", {})[0], 404)

    def test_o_inventaria_fica_sabendo(self):
        with mock.patch.object(S, "SHARE_DIR", self.t.name), mock.patch.object(S, "did_not_open", return_value=False):
            self.assertEqual(S.publish_chrome({"chrome_on": False})["venda"], 1)


if __name__ == "__main__":
    unittest.main()
