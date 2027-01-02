"""O aplicativo do relógio (app/watch_app.py, a pasta apk/relogio): o dia só com o que é da pessoa, o Feito que não repete, a lista sem
preço, a pergunta com o Sim, e tudo o que não pode passar por ali. Os apps são de mentira; casa inventada (Ana, Beto; o Davi não tem login)."""
import json
import os
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
import unittest.mock as mock

from tests.base import FakeApp, temp_folder
from tests.test_server import POST, FakeAI, S
from tests.test_chat_apps import TOOL_DEF, TODAY, Home
from integrations import watch_app as R

ANA, BETO = {"id": "person.ana", "nome": "Ana"}, {"id": "person.beto", "nome": "Beto"}
FOLKS = [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana"}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto"}, {"id": "person.davi", "nome": "Davi", "usuario": ""}]
DAY = TODAY.isoformat()


class OnWatch(Home):
    def setUp(self):
        super().setUp()
        self.time, self.questions, self.response, self.closed, self.ia_on = 1000.0, [], {}, [], True
        self.c["compromissos"]["hoje"].append({"id": "a|3", "titulo": "Futebol", "inicio": "19:00", "de": "Beto"})
        self.c["remedios_hoje"].append({"id": "m4", "nome": "Remédio do Beto", "hora": "09:00", "quem": "Beto", "situacao": "na hora"})
        self.r["listas"] = [{"nome": "Casa"}, {"nome": "Do Beto", "de": "Beto"}]
        self.r["vencem_hoje"] += [{"id": "todo.beto:t9", "texto": "Do Beto", "lista": "Do Beto", "prazo": "2026-11-02"}, {"id": "todo.casa:t4", "texto": "Pagar a escola de R$ 1.200,00", "lista": "Casa", "de_quem": "Ana"},
                                  {"id": "todo.casa:t5", "texto": "Dividida", "lista": "Casa", "de_quem": "Beto"}]
        self.rel = R.Watch(self.t.tool_def, lambda: mock.Mock(closed=lambda: self.closed), lambda: FOLKS, self.conversation, lambda: self.ia_on, S.YES_RE.match, S.error_for_humans,
                             today=lambda: TODAY, now=lambda: self.time)

    def does(self, app, name, a):
        r = super().does(app, name, a)
        if r[0] == 200 and name == "marcar_feito":
            for x in self.c["remedios_hoje"] + self.c["rotinas_hoje"]:
                if x["id"] == a["id"]:
                    x["situacao"] = "tomado" if a.get("feito", True) else "na hora"
        if r[0] == 200 and name == "concluir_tarefa":  # como no ResolvIA: a feita sai do resumo, e a desfeita volta
            task = next((x for k in ("atrasadas", "vencem_hoje") for x in self.r[k] if x["id"] == a["id"]), None) or self.has_left
            self.has_left = task
            for k in ("atrasadas", "vencem_hoje"):
                self.r[k] = [x for x in self.r[k] if x is not task] + ([task] if a.get("concluida") is False and k == "vencem_hoje" else [])
        return r

    def conversation(self, body, person, login):
        self.questions.append((body, person["nome"], login))
        return self.response

    def day(self, person=ANA, login="u-ana"):
        return self.rel.today(person, login)

    def items(self, t):
        return {g["titulo"]: [(i["nome"], i["detalhe"], i["feito"]) for i in g["itens"]] for g in t["grupos"]}

    def brand(self, ident, done=True, person=ANA, login="u-ana", day=DAY, where="feito"):
        return self.rel.serve(where, "POST", {"id": ident, "feito": done, "dia": day}, person, login)


class TheDay(OnWatch):
    def test_so_o_que_e_da_pessoa(self):
        t = self.day()
        self.assertEqual(self.items(t), {
            "Compromissos": [("Dentista", "15:00 · Ana · Rua das Flores, 10", False), ("Feriado", "dia todo", False)],
            "Remédios": [("Vitamina D", "08:00 · 2 gotas · Davi · atrasado (10 min)", False), ("Colírio", "20:00", False), ("Xarope", "07:00 · pulado", False)],
            "Rotinas": [("Levar o lixo", "atrasada 2 dias", False)],
            "Tarefas": [("Trocar a lâmpada", "venceu 31/10 · Casa", False), ("Ligar para o síndico", "14:30 · Casa", False), ("Pagar a escola", "Casa", False)]})
        self.assertEqual((t["titulo"], t["dia"], t["nome"], t["ia"], t["avisos"], t["vazio"]), ("Hoje, segunda 02/11", DAY, "Ana", True, [], ""))
        self.assertNotIn("R$", json.dumps(t, ensure_ascii=False))
        for n in ("Escola", "Luz"):
            self.assertNotIn(f'"{n}"', json.dumps(t, ensure_ascii=False), "as contas não vão para o pulso")
        beto = self.items(self.day(BETO, "u-beto"))
        self.assertIn(("Futebol", "19:00 · Beto", False), beto["Compromissos"])
        self.assertIn(("Arrumar a cama", "manhã · Beto", True), beto["Rotinas"])
        self.assertNotIn("Dentista", str(beto))

    def test_de_quem_e(self):
        other_items = {"beto", "carla"}
        for src, leaves in (("", False), (None, False), ("casa", False), ("Ana", False), ("ANA", False), ("Davi", False), ("Beto", True), ("Beto e Carla", True), ("Beto, Ana", False), ("Beto e Davi", False)):
            self.assertEqual(R.of_other(src, "Ana", other_items), leaves, src)

    def test_o_que_o_toque_faz(self):
        t = self.day()
        by = {i["nome"]: i for g in t["grupos"] for i in g["itens"]}
        self.assertEqual((by["Dentista"]["id"], by["Dentista"]["pode"]), ("", False), "o compromisso só se vê")
        self.assertEqual((by["Colírio"]["id"], by["Colírio"]["pode"], by["Colírio"]["volta"]), ("cronologia|m2", True, True))
        self.assertFalse(by["Xarope"]["pode"], "o pulado também")
        self.assertNotIn("liga", by["Colírio"], "o relógio não escolhe a ferramenta")

    def test_vazio_so_quando_os_dois_responderam(self):
        self.c = {"compromissos": {"hoje": []}}
        self.r = {}
        self.assertEqual((self.day()["grupos"], self.day()["vazio"]), ([], "Nada para hoje."))
        self.refusal = "resolvia"
        t = self.day()
        self.assertEqual((t["vazio"], t["avisos"]), ("", ["O calendário não respondeu."]))

    def test_a_agenda_que_nao_respondeu(self):
        self.c["calendarios_sem_resposta"] = ["Família"]
        self.assertEqual(self.day()["avisos"], ["A agenda Família não respondeu."])

    def test_sem_a_ia(self):
        self.ia_on = False
        self.assertFalse(self.day()["ia"])


class OneAppMissing(OnWatch):
    WITHOUT = ("resolvia", "economia")

    def test_dito_pelo_nome(self):
        self.assertEqual(self.day()["avisos"], ["O ResolvIA não está ligado ao CorrerIA."])
        self.assertEqual(self.rel.purchases(ANA)["avisos"], ["O EconomIA não está ligado ao CorrerIA."])
        self.assertEqual(self.rel.purchases(ANA)["vazio"], "", "não diz que a lista está vazia")
        self.closed = ["ResolvIA"]
        self.assertEqual(self.day()["avisos"], ["O ResolvIA não abre para você."])
        with self.assertRaisesRegex(ValueError, "O ResolvIA não está ligado"):
            self.closed = []
            self.brand("resolvia|todo.casa:t1")


class TheDone(OnWatch):
    def test_o_remedio_vai_e_volta(self):
        self.assertEqual(self.brand("cronologia|m2"), (200, {"feito": True}))
        self.assertEqual(self.brand("cronologia|m2"), (200, {"feito": True}), "o toque repetido")
        self.assertEqual(self.done, [("cronologia_marcar_feito", {"id": "m2"})], "uma vez só no app")
        self.assertIn(("Colírio", "20:00", True), self.items(self.day())["Remédios"])
        self.assertEqual(self.brand("cronologia|m2", False), (200, {"feito": False}))
        self.assertEqual(self.done[-1], ("cronologia_marcar_feito", {"id": "m2", "feito": False}))

    def test_a_tarefa_feita_fica_com_o_desfazer(self):
        """O ResolvIA tira a tarefa feita do resumo: por dez minutos ela continua no relógio."""
        self.brand("resolvia|todo.casa:t1")
        self.assertIn(("Trocar a lâmpada", "venceu 31/10 · Casa", True), self.items(self.day())["Tarefas"])
        self.assertNotIn("Trocar a lâmpada", str(self.day(BETO, "u-beto")), "só no de quem fez")
        self.assertEqual(self.brand("resolvia|todo.casa:t1"), (200, {"feito": True}), "a resposta que se perdeu no caminho: o pedido de novo não repete")
        self.assertEqual(len(self.done), 1)
        self.brand("resolvia|todo.casa:t1", False)
        self.assertEqual(self.done[-1], ("resolvia_concluir_tarefa", {"id": "todo.casa:t1", "concluida": False}))
        self.assertIn(("Trocar a lâmpada", "venceu 31/10 · Casa", False), self.items(self.day())["Tarefas"])
        self.brand("resolvia|todo.casa:t1")
        self.time += R.UNDO_SEC + 1
        self.assertNotIn("Trocar a lâmpada", str(self.day()))
        with self.assertRaisesRegex(ValueError, "não está mais na sua lista"):
            self.brand("resolvia|todo.casa:t1", False)
        self.assertEqual(self.rel.done_list, {}, "e nada sobra na memória")

    def test_o_unico_item_do_grupo(self):
        self.r = {"atrasadas": [], "vencem_hoje": [{"id": "todo.casa:t1", "texto": "Só esta", "lista": "Casa"}]}
        self.brand("resolvia|todo.casa:t1")
        self.assertEqual(self.items(self.day())["Tarefas"], [("Só esta", "Casa", True)])

    def test_o_que_nao_e_do_dia_dela_nao_passa(self):
        """Por cima da tela: a tarefa do Beto, uma conta, uma ferramenta, o que não existe."""
        for ident in ("resolvia|todo.beto:t9", "resolvia|todo.casa:t5", "cronologia|m4", "cronologia|b1", "cronologia|gerencia|v:1", "gerencia|v:1", "resolvia_apagar_tarefa|todo.casa:t1", "cronologia|a|1",
                      "economia|Arroz 5 kg", "x", "|"):
            with self.assertRaises(ValueError, msg=ident):
                self.brand(ident)
        for body in ({}, {"id": "cronologia|m2"}, {"id": "cronologia|m2", "feito": "sim", "dia": DAY}, {"id": "", "feito": True, "dia": DAY}, {"id": "cronologia|m2", "feito": 1, "dia": DAY}):
            with self.assertRaisesRegex(ValueError, "Pedido inválido"):
                self.rel.done(body, ANA, "u-ana")
        with self.assertRaises(ValueError):
            self.brand("cronologia|m2", where="comprei")
        self.assertEqual(self.done, [])

    def test_o_que_esperou_a_rede_ate_o_dia_seguinte(self):
        for day in ("2026-11-01", "", None):
            with self.assertRaisesRegex(ValueError, "O dia virou"):
                self.brand("cronologia|m2", day=day)
        self.assertEqual(self.done, [])

    def test_o_app_que_recusou_ou_sumiu(self):
        self.refusal = "marcar"
        with self.assertRaisesRegex(ValueError, "Diga quem fez"):
            self.brand("cronologia|m2")
        self.assertEqual(self.rel.done_list, {})
        self.refusal = "cronologia"
        with self.assertRaisesRegex(ValueError, "O calendário não respondeu"):
            self.brand("cronologia|m2")

    def test_dois_toques_ao_mesmo_tempo(self):
        queue = [threading.Thread(target=self.brand, args=("cronologia|m2",)) for _ in range(4)]
        [f.start() for f in queue]
        [f.join(20) for f in queue]
        self.assertEqual(len(self.done), 1)


class TheList(OnWatch):
    def test_sem_preco(self):
        t = self.rel.serve("compras", "GET", {}, ANA, "u-ana")[1]
        self.assertEqual(self.items(t), {"Para comprar": [("2 × Arroz 5 kg", "", False), ("Leite: integral", "", False)], "Já comprado": [("Café", "", True)]})
        self.assertNotIn("R$", json.dumps(t, ensure_ascii=False))
        self.item_list = {}
        self.assertEqual(self.rel.purchases(ANA)["vazio"], "A lista está vazia.")

    def test_comprado_e_de_volta(self):
        self.assertEqual(self.brand("economia|Arroz 5 kg", where="comprei"), (200, {"feito": True}))
        self.brand("economia|Arroz 5 kg", where="comprei")
        self.assertEqual(self.done, [("economia_comprei", {"produto": "Arroz 5 kg"})])
        self.assertNotIn("Arroz", str(self.day()), "o comprado não aparece no dia")
        self.brand("economia|Arroz 5 kg", False, where="comprei")
        self.assertEqual(self.done[-1], ("economia_comprei", {"produto": "Arroz 5 kg", "desfazer": True}))
        with self.assertRaisesRegex(ValueError, "não está mais"):
            self.brand("economia|Feijão", where="comprei")

    def test_com_o_economia_que_nao_desfaz(self):
        tool_def = dict(TOOL_DEF["economia"][1][1], entrada={"type": "object", "properties": {"produto": {"type": "string"}}})
        find = self.t.tool_def.find
        with mock.patch.object(self.t.tool_def, "find", lambda fid, l=None: dict(find(fid, l), entrada=tool_def["entrada"]) if fid == "economia_comprei" else find(fid, l)):
            self.item_list = {"Café": (1, "sem preço", False)}
            self.assertFalse(self.rel.purchases(ANA)["grupos"][0]["itens"][0]["volta"])
            self.item_list = {"Café": (1, "sem preço", True)}
            today = self.t.tool_def.use
            with mock.patch.object(self.t.tool_def, "use", lambda f, *a: ("- Café: sem preço na última busca; comprado 1 vez, a última em 02/11/2026", False) if f["id"] == "economia_lista" else today(f, *a)):
                self.assertFalse(self.rel.purchases(ANA)["grupos"][0]["itens"][0]["pode"])
                with self.assertRaisesRegex(ValueError, "não está mais"):
                    self.brand("economia|Café", False, where="comprei")


class TheQuestion(OnWatch):
    def question(self, text="O que tem hoje?", **body):
        return self.rel.serve("perguntar", "POST", {"texto": text, "pedido": "p1", **body}, ANA, "u-ana")[1]

    def answers(self, text, **m):
        self.response = {"mensagens": [{"papel": "eu", "texto": "x"}, {"papel": "ia", "texto": text, **m}]}

    def test_curta(self):
        self.answers("*Dentista* às _15h_.\n- E o lixo.\nhttps://casa.exemplo/x")
        self.assertEqual(self.question(), {"texto": "Dentista às 15h.\nE o lixo.", "mais": False})
        self.assertEqual(self.questions, [({"texto": "O que tem hoje?", "pedido": "p1", "mudanca": None, "relogio": True}, "Ana", "u-ana")])
        self.answers("Uma frase com umas quarenta e poucas letras. " * 12)
        r = self.question()
        self.assertTrue(r["mais"] and len(r["texto"]) <= R.LETTERS and r["texto"].endswith("."))
        self.answers("palavra " * 90)
        self.assertTrue(self.question()["texto"].endswith("palavra…"))
        self.response = {}
        self.assertEqual(self.question()["texto"], "Não veio resposta. Pergunte de novo.")

    def test_o_sim_vai_com_o_codigo(self):
        long = "Vou fazer isto:\n" + "- Criar a tarefa de regar as plantas\n" * 12 + "Toque em *Sim* para confirmar."
        self.answers(long, confirmar=True, mudanca="ab12")
        r = self.question()
        self.assertEqual((r["mudanca"], r["mais"]), ("ab12", False))
        self.assertTrue(r["texto"].endswith("para confirmar."), "o que pede o Sim é lido inteiro")
        self.answers("Feito!")
        self.question("Sim", mudanca="ab12")
        self.assertEqual(self.questions[-1][0]["mudanca"], "ab12")
        self.response = {"mensagens": [], "aviso": S.SWAPPED}
        self.assertEqual(self.question("Sim", mudanca="ab12"), {"texto": S.SWAPPED, "mais": False})

    def test_um_sim_falado_sem_mudanca_na_tela(self):
        n = len(self.questions)
        for t in ("sim", "Pode!", "ok", "Beleza."):
            self.assertEqual(self.question(t)["texto"], R.NO_YES)
        self.assertEqual(len(self.questions), n, "nem chega à Conversa")

    def test_dinheiro_nao_aparece(self):
        for t in ("O saldo é R$ 1.234,56.", "Você gastou 300 reais.", "Uns US$ 20", "São € 5", "Custou 12,90 no mercado", "Faltam 50 centavos", "Deu mil Reais"):
            self.answers(t, confirmar=True, mudanca="ab12")
            self.assertEqual(self.question(), {"texto": R.MONEY, "mais": False}, t)
        for t in ("São 3 tarefas.", "A temperatura é 23,5 graus.", "Choveu 12,25% mais.", "Às 15h30, dentista."):
            self.answers(t)
            self.assertEqual(self.question()["texto"], t)


class TheRoutes(OnWatch):
    def test_o_que_nao_existe(self):
        for route, method in (("hoje", "POST"), ("feito", "GET"), ("conversa", "GET"), ("", "GET"), ("hoje/x", "GET")):
            self.assertEqual(self.rel.serve(route, method, {}, ANA, "u-ana")[0], 404, route)
        for route, method in (("hoje", "GET"), ("perguntar", "POST")):
            self.assertEqual(self.rel.serve(route, method, {}, ANA, "")[0], 403, "sem quem é a pessoa")


class ViaServer(OnWatch):
    """A Tela de verdade: a pessoa vem do cabeçalho que o site põe, e vale o que ela abre."""

    def setUp(self):
        super().setUp()
        srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.url = f"http://127.0.0.1:{srv.server_address[1]}"
        for target, with_ in ((S, {"WATCH": self.rel, "SHARE_DIR": self.share}),):
            p = mock.patch.multiple(target, **with_)
            p.start()
            self.addCleanup(p.stop)
        self.rel.apps = lambda: self.t.tool_def.apps

    def http(self, route, body=None, who="u-ana"):
        q = urllib.request.Request(f"{self.url}/api/relogio/{route}", data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json", **({"X-Remote-User-Id": who} if who else {})})
        try:
            with urllib.request.urlopen(q, timeout=20) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_cada_um_o_seu(self):
        self.assertIn("Dentista", str(self.http("hoje")[1]))
        self.assertNotIn("Dentista", str(self.http("hoje", who="u-beto")[1]))
        self.assertEqual(self.http("feito", {"id": "cronologia|m2", "feito": True, "dia": DAY}), (200, {"feito": True}))
        self.assertEqual(self.http("feito", {"id": "cronologia|m2", "feito": True, "dia": DAY}, "u-beto")[0], 200)
        self.assertEqual(self.http("feito", {"id": "cronologia|m4", "feito": True, "dia": DAY}), (400, {"erro": R.LEFT}))
        self.assertEqual(self.http("hoje", {})[0], 404)
        self.assertEqual(self.http("nada")[0], 404)
        self.assertEqual(self.http("hoje", who="")[0], 403)

    def test_o_app_que_a_pessoa_nao_abre(self):
        os.makedirs(os.path.join(self.share, "resolvia"), exist_ok=True)
        with open(os.path.join(self.share, "resolvia", "acesso.json"), "w", encoding="utf-8") as f:
            json.dump({"todos": False, "quem": []}, f)
        r = self.http("hoje", who="u-beto")[1]
        self.assertEqual((r["avisos"], "Tarefas" in str(r["grupos"])), (["O ResolvIA não abre para você."], False))
        self.assertEqual(self.http("feito", {"id": "resolvia|todo.beto:t9", "feito": True, "dia": DAY}, "u-beto"), (400, {"erro": "O ResolvIA não abre para você."}))
        self.assertEqual(self.done, [])

    def test_quem_nao_abre_o_correria(self):
        with mock.patch.object(S.ACCESS, "bar", return_value=(403, "Você não abre este app.")):
            self.assertEqual(self.http("hoje")[0], 403)
            self.assertEqual(self.http("perguntar", {"texto": "oi"})[0], 403)
        self.assertEqual(self.questions, [])

    def test_um_erro_na_leitura(self):
        with mock.patch.object(self.rel, "purchases", side_effect=ValueError("Pedido inválido.")):
            self.assertEqual(self.http("compras"), (400, {"erro": "Pedido inválido."}))


class TheRealConversation(OnWatch):
    def test_a_ia_sabe_que_e_o_relogio_e_o_sim_faz_a_mudanca(self):
        self.addCleanup(S._write_screen, "u-ana", [])
        share, app = temp_folder(self), FakeApp()
        self.addCleanup(app.close)
        app.publish(share)
        delete = {"chamar": [{"ferramenta": "gerencia_apagar", "argumentos": {"id": "l1"}, "resumo": "Apagar a padaria de ontem"}]}
        fake = FakeAI(delete, POST)
        with mock.patch.object(S, "APPS", S.apps.Apps(share, S.log, cache=0)), mock.patch.object(S, "AGENT", S.ia.Agent(S.TOOL_DEF, fake, S.log)), mock.patch.object(S, "load_config", lambda le=S.load_config: dict(le(), ia_on=True)):
            r = S.WATCH.ask({"texto": "apaga a padaria de ontem", "pedido": "relogio-1"}, ANA, "u-ana")
            self.assertIn("relógio", fake.requests[0])
            self.assertIn("Apagar a padaria de ontem", r["texto"])
            self.assertEqual(app.done, [], "espera o Sim")
            self.assertEqual(S.WATCH.ask({"texto": "Sim", "mudanca": "outra", "pedido": "relogio-2"}, ANA, "u-ana")["texto"], S.SWAPPED)
            r = S.WATCH.ask({"texto": "Sim", "mudanca": r["mudanca"], "pedido": "relogio-3"}, ANA, "u-ana")
            self.assertIn("Feito", r["texto"])
            self.assertEqual([(f["nome"], f["pessoa"]["nome"]) for f in app.done], [("apagar", "Ana")])
            self.assertEqual(S.WATCH.ask({"texto": "lança a feira", "pedido": "relogio-4"}, ANA, "u-ana"), {"texto": R.MONEY, "mais": False}, "com valor, o Sim fica no celular")
            self.assertEqual(S.WATCH.ask({"texto": "sim", "pedido": "relogio-5"}, ANA, "u-ana")["texto"], R.NO_YES)
            self.assertEqual(len(app.done), 1)


if __name__ == "__main__":
    import unittest
    unittest.main()
