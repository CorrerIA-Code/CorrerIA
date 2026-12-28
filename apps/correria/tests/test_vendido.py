"""O que era do item vendido nos outros apps, parar o escolhido e voltar. Os três apps são de mentira (AppFalso) e a casa é inventada."""
import json
import os
import tempfile
import threading
import unittest
from datetime import date
from http.server import ThreadingHTTPServer
import unittest.mock as mock

from tests.base import AppFalso
from tests.test_servidor import S, pedir_url  # antes: põe a pasta do app no caminho dos imports

from integrations import apps as A  # noqa: E402
from services import vendido as V  # noqa: E402


def f(nome, *campos, apaga=False):
    return {"nome": nome, "titulo": nome, "descricao": nome, "grava": True, "apaga": apaga,
            "entrada": {"type": "object", "properties": {c: {"type": "string"} for c in campos}, "required": [], "additionalProperties": False}}


CRONO = [f("cadastros"), f("apagar_compromisso", "id", "escopo", apaga=True), f("trazer_de_volta", "id"), f("anotar_quilometros", "carro", "tirar_carro", "voltar_carro")]
GER = [f("cadastros"), f("encerrar_fixo", "id", "a_partir", apaga=True), f("reabrir_fixo", "id")]
RES = [f("tarefas", "equipamento", "situacao"), f("apagar_tarefa", "id", apaga=True), f("trazer_de_volta", "id")]
CADASTRADOS = [
    {"id": "calendar.casa|oleo|2027-01-10", "tipo": "Manutenção", "nome": "Trocar o óleo", "repete": "a cada 6 meses", "proxima": "2027-01-10", "carro": "Solaris 1.0"},
    {"id": "calendar.casa|lava|1", "tipo": "Rotina", "nome": "Lavar o carro", "repete": "toda semana"},
    {"id": "calendar.casa|ipva|1", "tipo": "Conta", "nome": "IPVA", "repete": "todo ano"},
    {"id": "calendar.casa|ar|1", "tipo": "Manutenção", "nome": "Limpar o ar", "equipamentos": ["Ar da sala"], "repete": "a cada 3 meses"},
    {"id": "calendar.casa|outro|1", "tipo": "Manutenção", "nome": "Pneus", "carro": "Aurora 2.0"},
    {"id": "calendar.casa|rem|1", "tipo": "Remédio", "nome": "Solaris vitamina"}, {"nome": "sem id"}, "x"]
FIXOS = [
    {"id": "r-seg", "descricao": "Seguro do Solaris", "tipo": "despesa", "valor": 210.5, "repete": "mensal", "desde": "2025-01"},
    {"id": "r-tri", "descricao": "Garagem", "tipo": "despesa", "valor": 1300, "repete": "meses", "cada": 3, "desde": "2025-01"},
    {"id": "r-vida", "descricao": "Seguro de vida", "tipo": "despesa", "valor": 50, "repete": "mensal", "desde": "2025-01"},
    {"id": "r-fim", "descricao": "Seguro do Solaris", "tipo": "despesa", "valor": 1, "repete": "mensal", "desde": "2025-01", "ate": "2026-10"},
    {"id": "r-vem", "descricao": "Seguro do Solaris", "tipo": "despesa", "valor": 1, "repete": "mensal", "desde": "2027-05"},
    {"id": "r-rec", "descricao": "Aluguel do Solaris", "tipo": "receita", "valor": 1, "repete": "mensal", "desde": "2025-01"}]
TAREFAS = [{"id": "todo.casa:t1", "lista": "Casa", "texto": "Trocar o limpador", "prazo": "2026-11-20 08:00"},
           {"id": "todo.casa:t2", "lista": "Casa", "texto": "Trocar o óleo", "cronologia": "manutenção (vem do CronologIA)"},
           {"id": "todo.casa:t3", "lista": "Casa", "texto": "Achar o manual"}]
CARRO = {"id": "solaris1", "nome": "Solaris 1.0", "carro": True, "carros": ["Solaris"]}
HOJE = date(2026, 11, 2)


class Casa(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.logs, self.apps = [], {}

    def app(self, qual, ferramentas, respostas):
        a = AppFalso(V.NOME[qual], ferramentas)
        self.addCleanup(a.fechar)
        de_antes = a.rotas["/api/integracao/ferramentas"]

        def rota(h, c):
            if h.command == "GET":
                return de_antes(h, c)
            a.feitos.append(c)
            r = respostas.get(c["nome"], "Feito.")
            r = r(c["argumentos"]) if callable(r) else r
            return r if isinstance(r, tuple) else (200, {"texto": r if isinstance(r, str) else json.dumps(r)})
        a.rotas["/api/integracao/ferramentas"] = rota
        a.publicar(self.t.name, qual)
        self.apps[qual] = a
        return a

    def os_tres(self, **mais):
        self.app("cronologia", CRONO, {"cadastros": {"cadastrados": CADASTRADOS}, "apagar_compromisso": "Apagado (este e os próximos): X. Para desfazer: cronologia_trazer_de_volta, id ab12.",
                                       "anotar_quilometros": "Solaris: fora da lista. Para desfazer: cronologia_anotar_quilometros, carro c77, voltar_carro true.", **mais.get("cronologia", {})})
        self.app("gerencia", GER, {"cadastros": {"fixos": FIXOS}, "encerrar_fixo": "Fixo encerrado. Para desfazer: gerencia_reabrir_fixo, id r-seg.", **mais.get("gerencia", {})})
        self.app("resolvia", RES, {"tarefas": {"tarefas": TAREFAS}, "apagar_tarefa": "Apagada: X (Casa). Para desfazer: resolvia_trazer_de_volta, id 9f9f.", **mais.get("resolvia", {})})

    def venda(self, **k):
        return V.Venda(A.Apps(self.t.name, lambda *a: self.logs.append(a)), lambda *a: self.logs.append(a), hoje=lambda: HOJE, **k)

    def chamou(self, qual):
        return [(c["nome"], c["argumentos"]) for c in self.apps[qual].feitos if c["nome"] not in ("cadastros", "tarefas")]


class OQueFicou(Casa):
    def test_o_carro(self):
        self.os_tres()
        d = self.venda().ver(CARRO)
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
        self.assertEqual(self.apps["resolvia"].feitos[0]["argumentos"], {"equipamento": "solaris1", "situacao": "pendentes"})

    def test_um_item_da_casa_nao_leva_o_que_e_de_outro(self):
        self.os_tres()
        d = self.venda().ver({"id": "ar1", "nome": "Ar da sala"})
        self.assertEqual([i["nome"] for i in d["itens"] if i["app"] != "ResolvIA"], ["Limpar o ar"])

    def test_sem_o_app_de_antes_ou_mudo(self):
        self.assertEqual(self.venda().ver(CARRO), {"itens": [], "mudos": []})
        self.app("gerencia", GER[:2], {"cadastros": {"fixos": FIXOS}})  # sem o voltar, não se oferece
        self.app("resolvia", [f("tarefas", "situacao"), *RES[1:]], {})
        self.app("cronologia", CRONO, {"cadastros": (500, {"erro": "caiu"})})
        d = self.venda().ver(CARRO)
        self.assertEqual((d["itens"], d["mudos"]), ([], ["CronologIA"]))
        self.assertTrue(self.logs)

    def test_a_resposta_estranha_e_o_pedido_errado(self):
        self.os_tres(gerencia={"cadastros": "oi"}, resolvia={"tarefas": "[1]"})
        self.assertEqual({i["app"] for i in self.venda().ver(CARRO)["itens"]}, {"CronologIA"})
        for ruim in ({}, {"id": "a b", "nome": "X"}, {"id": "a", "nome": " "}, {"id": 3, "nome": "X"}):
            with self.assertRaisesRegex(ValueError, "Diga o item"):
                self.venda().ver(ruim)

    def test_parecido(self):
        for nome, texto, eq, carro, sim in (
                ("Geladeira Aurora", "Limpar a geladeira", (), False, True), ("TV Lume 55", "Limpar a tela", (), False, False), ("Sofá azul da sala", "Pintar a sala de azul", (), False, False),
                ("Moto Solaris 160", "Seguro da moto", (), True, True), ("Moto Solaris 160", "Seguro residencial", (), True, False), ("Geladeira", "Seguro", (), False, False),
                ("Ar da sala", "Trocar o gás", ("ar da SALA",), False, True), ("Ar da sala", "Ar da sala: gás", ("Ar do quarto",), False, False), ("de", "de casa", (), False, False)):
            self.assertEqual(V.parecido(nome, texto, eq, carro), sim, (nome, texto))
        self.assertEqual([V.mes_que_vem(date(2026, 11, 30)), V.mes_que_vem(date(2026, 12, 1))], ["2026-12", "2027-01"])


class PararEVoltar(Casa):
    def test_para_so_o_escolhido_e_volta(self):
        self.os_tres()
        v = self.venda()
        ids = {i["nome"]: i["id"] for i in v.ver(CARRO)["itens"]}
        r = v.encerrar({**CARRO, "ids": [ids["Solaris"], ids["Trocar o óleo"], ids["Seguro do Solaris"], ids["Trocar o limpador"], ids["Trocar o óleo"], "cronologia|evento|calendar.casa|rem|1"]})
        self.assertEqual(r["feitos"], [{"app": "CronologIA", "tipo": "evento", "nome": "Trocar o óleo", "volta": "ab12"}, {"app": "GerencIA", "tipo": "fixo", "nome": "Seguro do Solaris", "volta": "r-seg"},
                                       {"app": "ResolvIA", "tipo": "tarefa", "nome": "Trocar o limpador", "volta": "9f9f"}, {"app": "CronologIA", "tipo": "carro", "nome": "Solaris", "volta": "c77"}])
        self.assertEqual(r["falhas"], [{"app": "CronologIA", "nome": "", "erro": "não está mais lá"}], "o que o ver não mostra não se para")
        self.assertEqual(self.chamou("cronologia"), [("apagar_compromisso", {"id": "calendar.casa|oleo|2027-01-10", "escopo": "este_e_proximos"}), ("anotar_quilometros", {"carro": "Solaris", "tirar_carro": True})])
        self.assertEqual(self.chamou("gerencia"), [("encerrar_fixo", {"id": "r-seg", "a_partir": "2026-12"})])
        self.assertEqual(self.chamou("resolvia"), [("apagar_tarefa", {"id": "todo.casa:t1"})])
        self.assertEqual(v.voltar({"feitos": [*r["feitos"], {"tipo": "x", "volta": "1"}, {"tipo": "fixo", "volta": ""}, 3]}), {"voltaram": 4, "falhas": []})
        self.assertEqual(self.chamou("cronologia")[2:], [("anotar_quilometros", {"carro": "c77", "voltar_carro": True}), ("trazer_de_volta", {"id": "ab12"})], "o carro volta antes da manutenção")
        self.assertEqual(self.chamou("gerencia")[1:], [("reabrir_fixo", {"id": "r-seg"})])
        self.assertEqual(self.chamou("resolvia")[1:], [("trazer_de_volta", {"id": "9f9f"})])

    def test_o_que_nao_deu_e_dito(self):
        self.os_tres(cronologia={"apagar_compromisso": (400, {"erro": "O calendário Casa não deixa apagar eventos."})}, gerencia={"encerrar_fixo": "Encerrado."})
        v = self.venda()
        ids = [i["id"] for i in v.ver(CARRO)["itens"] if i["nome"] in ("Trocar o óleo", "Garagem")]
        r = v.encerrar({**CARRO, "ids": ids})
        self.assertEqual(r["falhas"], [{"app": "CronologIA", "nome": "Trocar o óleo", "erro": "O calendário Casa não deixa apagar eventos."}])
        self.assertEqual(r["feitos"], [{"app": "GerencIA", "tipo": "fixo", "nome": "Garagem", "volta": ""}], "sem o como desfazer, o InventarIA não oferece")
        os.remove(os.path.join(self.t.name, "gerencia", "correria.json"))
        self.apps["resolvia"].fechar()
        d = self.venda().voltar({"feitos": [{"tipo": "fixo", "volta": "r1", "nome": "Garagem"}, {"tipo": "tarefa", "volta": "t", "nome": "Achar"}]})
        self.assertEqual(d, {"voltaram": 0, "falhas": [{"app": "ResolvIA", "nome": "Achar", "erro": "o ResolvIA não respondeu"}, {"app": "GerencIA", "nome": "Garagem", "erro": "o GerencIA não está ligado ao CorrerIA"}]})
        for rota, corpo, diz in (("encerrar", CARRO, "Diga o que parar"), ("voltar", {}, "Nada para voltar")):
            with self.assertRaisesRegex(ValueError, diz):
                getattr(v, rota)(corpo)

    def test_sem_tempo_nao_some(self):
        self.os_tres()
        horas = iter([0, 1, V.PRAZO + 1, V.PRAZO + 2])
        v = self.venda(agora=lambda: next(horas))
        ids = [i["id"] for i in v.ver(CARRO)["itens"] if i["tipo"] == "fixo"]
        r = v.encerrar({**CARRO, "ids": ids})
        self.assertEqual((len(r["feitos"]), r["falhas"]), (1, [{"app": "GerencIA", "nome": "Garagem", "erro": "não deu tempo"}]))


class PelaRede(Casa):
    def test_so_o_inventaria_com_a_chave(self):
        self.os_tres()
        chaves = {"inventario": "chave-inv", "gerencia": "chave-ger"}
        h = ThreadingHTTPServer(("127.0.0.1", 0), S.Tela)
        threading.Thread(target=h.serve_forever, daemon=True).start()
        self.addCleanup(h.server_close)
        self.addCleanup(h.shutdown)
        url = f"http://127.0.0.1:{h.server_address[1]}/api/central/venda/"
        with mock.patch.object(S.CENTRAL, "chave_do_app", side_effect=lambda a: chaves.get(a, "")), mock.patch.object(S, "VENDA", self.venda()):
            def vai(rota, corpo, app="inventario", chave="chave-inv"):
                st, b = pedir_url(url + rota, "POST", corpo, {"X-App": app, "Authorization": f"Bearer {chave}"})
                return st, json.loads(b)
            st, d = vai("ver", CARRO)
            self.assertEqual((st, len(d["itens"])), (200, 8))
            self.assertEqual(vai("ver", CARRO, chave="errada")[0], 401)
            self.assertEqual(vai("ver", CARRO, "gerencia", "chave-ger")[0], 403)
            self.assertEqual(vai("encerrar", CARRO), (400, {"erro": "Diga o que parar."}))
            self.assertEqual(vai("encerrar", {**CARRO, "ids": [d["itens"][0]["id"]]})[1]["feitos"][0]["volta"], "ab12")
            self.assertEqual(vai("voltar", {"feitos": [{"tipo": "evento", "volta": "ab12"}]})[1], {"voltaram": 1, "falhas": []})
            self.assertEqual(vai("nada", {})[0], 404)

    def test_o_inventaria_fica_sabendo(self):
        with mock.patch.object(S, "SHARE_DIR", self.t.name), mock.patch.object(S, "nao_abriu", return_value=False):
            self.assertEqual(S.publicar_chrome({"chrome_on": False})["venda"], 1)


if __name__ == "__main__":
    unittest.main()
