"""Tarefas no ResolvIA: só com Usar equipamentos ligado no ResolvIA (os equipamentos em share/resolvia/integracao.json); as listas do Home Assistant
que aceitam tarefa nova (e se aceitam prazo); a tarefa nova entra na lista (todo.add_item) e o evento resolvia_comodo a liga ao item e ao cômodo;
as tarefas abertas de cada item vêm pela ligação do ResolvIA (o nome da tarefa como ele guarda) e pelas tarefas abertas da lista. Listas e tarefas
inventadas."""
import json
import os
import tempfile
from unittest import mock

from _boot import UnitBase, server as S
from assistant import items  # noqa: E402

ALL_LISTS = [{"entity_id": "todo.casa", "state": "2", "attributes": {"friendly_name": "Casa", "supported_features": 1 | 16}},
          {"entity_id": "todo.mercado", "state": "0", "attributes": {"friendly_name": "Mercado", "supported_features": 1}},
          {"entity_id": "todo.so_leitura", "state": "0", "attributes": {"friendly_name": "Só leitura", "supported_features": 0}}]


REPAIR = {"id": "aaaaaaaaaaaa", "nome": "Carla Refrigeração", "fone": "51999991234", "valor": 250.5, "data": "2026-11-10", "garantia": "2027-02-08",
            "oque": "Trocar a borracha"}


class TasksInResolvia(UnitBase):
    def setUp(self):
        super().setUp()
        self.file = os.path.join(tempfile.mkdtemp(prefix="inv-rv-"), "integracao.json")
        p = mock.patch.object(S, "RESOLVIA_FILE", self.file)
        p.start()
        self.addCleanup(p.stop)
        S._rv.update(mtime=None, info=None)
        self.queue = os.path.join(os.path.dirname(self.file), "resolvia-ligar.json")
        for target, new_item in (("LINK_FILE", self.queue), ("LINK_WAIT", 0.3)):
            p = mock.patch.object(S, target, new_item)
            p.start()
            self.addCleanup(p.stop)
        self.it = next(i for i in self.store.data["items"] if i.get("room"))
        self.ha = self.fake_ha()
        self.ha.states += [dict(x) for x in ALL_LISTS]
        self.ha.on_event = self.receives

    def test_os_consertos_do_item(self):
        """Quem consertou, do ResolvIA 2.192.0, só os deste item e do mais novo para o mais antigo."""
        id_ = self.it["id"]
        def publishes(repairs, **more):
            when = os.path.getmtime(self.file) + 1 if os.path.exists(self.file) else 1000
            with open(self.file, "w", encoding="utf-8") as f:
                json.dump({"equipamentos": {"lista": [], "tarefas": {}}, "consertos": repairs, **more}, f)
            os.utime(self.file, (when, when))
        self.assertEqual(S.resolvia_repairs(id_), [], "sem o ResolvIA")
        publishes([{**REPAIR, "itens": [id_]}, {**REPAIR, "itens": ["outro"]}, {**REPAIR, "itens": [id_], "data": "2026-12-01", "nome": "Beto", "fone": "x", "valor": True, "garantia": None},
                 {**REPAIR, "itens": [id_], "data": "ontem"}, {"nome": "sem itens", "data": "2026-12-02"}, "lixo"])
        l = S.resolvia_repairs(id_)
        self.assertEqual([(c["nome"], c["fone"], c["valor"], c["garantia"]) for c in l], [("Beto", "", None, ""), ("Carla Refrigeração", "51999991234", 250.5, "2027-02-08")])
        self.assertEqual(S.resolvia_repairs(""), [])

        class H:
            out = None

            def send_json(self, o):
                H.out = o
        S.r_resolvia_tasks(H(), {"item": [id_]})
        self.assertEqual(len(H.out["consertos"]), 2)
        S.r_resolvia_tasks(H(), {"item": ["nenhum"]})
        self.assertNotIn("consertos", H.out)
        # a ferramenta Ver item: tudo, menos o telefone
        from ai import tools_inventaria as F
        v = json.loads(items._view({"id": id_}))
        self.assertEqual(v["consertos"][1], {"quem": "Carla Refrigeração", "oque": "Trocar a borracha", "data": "2026-11-10", "valor": 250.5, "garantia_ate": "2027-02-08"})
        self.assertNotIn("99999", json.dumps(v))
        # o WhatsApp vai com o código do país que o ResolvIA sabe; um ResolvIA de antes só mandava o do Brasil sem ele
        publishes([{**REPAIR, "itens": [id_]}, {**REPAIR, "itens": [id_], "data": "2026-12-01", "fone": "912345678", "zap": "351912345678", "nome": "x" * 90}, {**REPAIR, "itens": [id_], "data": "2026-12-02", "fone": "", "zap": "<b>"}])
        self.assertEqual([(c["zap"], len(c["nome"])) for c in S.resolvia_repairs(id_)], [("", 18), ("351912345678", 90), ("5551999991234", 18)])
        publishes("lixo")
        self.assertEqual(S.resolvia_repairs(id_), [])

    def receives(self, kind, d):
        """O ResolvIA aberto: guarda o que veio no resolvia_comodo e publica na hora."""
        with open(self.file, encoding="utf-8") as f:
            info = json.load(f)
        key = S.task_key(d["tarefa"])
        info["equipamentos"]["tarefas"].setdefault(d["entity_id"], {})[key] = d["equipamento"]
        if d.get("prazo"):
            info.setdefault("prazos_app", {}).setdefault(d["entity_id"], {})[key] = d["prazo"]
        when = os.path.getmtime(self.file) + 1
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump(info, f)
        os.utime(self.file, (when, when))

    def missing(self):
        return [(x["ev"]["entity_id"], x["chave"], x["ev"]["equipamento"]) for x in S._link_queue()]

    def resolvia(self, equipment_list=True, tasks=None, when=None, **more):
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"app": "ResolvIA", "nome": "ResolvIA", **({"equipamentos": {"lista": [], "tarefas": tasks or {}}} if equipment_list else {}), **more}, f)
        os.utime(self.file, (when or 1000, when or 1000))

    def test_so_com_os_equipamentos_ligados_la(self):
        self.assertFalse(S.resolvia_on(), "sem o ResolvIA")
        self.resolvia(equipment_list=False)
        self.assertFalse(S.resolvia_on(), "o ResolvIA sem Usar equipamentos")
        self.assertApiError(409, S.resolvia_new, {"item": self.it["id"], "lista": "todo.casa", "tarefa": "Trocar o filtro"}, msg_part="Usar equipamentos")
        self.resolvia(when=2000)
        self.assertTrue(S.resolvia_on())

    def test_as_listas_que_aceitam_tarefa(self):
        # um ResolvIA de antes da 2.57.0 (sem "listas"): as do Home Assistant que aceitam tarefa nova
        self.assertEqual(S.resolvia_lists(), [{"id": "todo.casa", "nome": "Casa", "cor": None, "prazo": True}, {"id": "todo.mercado", "nome": "Mercado", "cor": None, "prazo": False}])
        self.resolvia(sem_prazo=["todo.casa"])
        self.assertFalse(S.resolvia_lists()[0]["prazo"], "datas só como informação na lista: sem prazo")
        self.resolvia(prazos=False, when=2000)
        self.assertEqual([x["prazo"] for x in S.resolvia_lists()], [False, False], "Controlar prazos desligado lá: sem prazo")

    def test_1_48_as_listas_como_o_resolvia_mostra(self):
        # o ResolvIA 2.57.0 publica as listas dele: os nomes e as cores de lá, na ordem de lá, sem as desmarcadas
        self.resolvia(listas=[{"id": "todo.mercado", "nome": "Compras  da casa", "cor": "#4ED3A6", "prazo": False},
                              {"id": "todo.casa", "nome": "Casa", "cor": "vermelho", "prazo": True}, {"id": "light.sala"}, "x"])
        self.assertEqual(S.resolvia_lists(), [{"id": "todo.mercado", "nome": "Compras da casa", "cor": "#4ED3A6", "prazo": False},
                                               {"id": "todo.casa", "nome": "Casa", "cor": None, "prazo": True}])
        self.assertEqual(self.ha.calls("GET", "/core/api/states"), [], "sem perguntar ao Home Assistant")
        self.resolvia(prazos=False, when=2000, listas=[{"id": "todo.casa", "nome": "Casa", "cor": "#FF5A4F", "prazo": True}])
        self.assertEqual(S.resolvia_lists(), [{"id": "todo.casa", "nome": "Casa", "cor": "#FF5A4F", "prazo": False}], "Controlar prazos desligado lá")

    def test_1_48_so_as_listas_do_resolvia_e_o_prazo_so_com_controlar_prazos(self):
        base = {"item": self.it["id"], "lista": "todo.casa", "tarefa": "Trocar o filtro"}
        self.resolvia(listas=[{"id": "todo.casa", "nome": "Minha casa", "cor": "#FF5A4F", "prazo": True}])
        self.assertApiError(400, S.resolvia_new, {**base, "lista": "todo.mercado"}, msg_part="Escolha uma lista")
        self.assertEqual(S.resolvia_new(base)["nome_lista"], "Minha casa")
        self.resolvia(prazos=False, when=2000, listas=[{"id": "todo.casa", "nome": "Minha casa", "cor": "#FF5A4F", "prazo": False}])
        self.assertApiError(400, S.resolvia_new, {**base, "prazo": "2026-11-20"}, msg_part="Controlar prazos")
        self.assertEqual(self.ha.todo_items["todo.casa"], [{"summary": "Trocar o filtro", "uid": "u1", "status": "needs_action"}])

    def test_cria_e_liga_ao_item(self):
        self.resolvia()
        r = S.resolvia_new({"item": self.it["id"], "lista": "todo.casa", "tarefa": "  Trocar   o filtro ", "prazo": "2026-11-20"}, "Ana")
        self.assertEqual((r["tarefa"], r["nome_lista"], r["ligada"]), ("Trocar o filtro", "Casa", True))
        self.assertEqual(self.ha.todo_items["todo.casa"], [{"summary": "Trocar o filtro", "uid": "u1", "status": "needs_action", "due": "2026-11-20"}])
        self.assertEqual(self.ha.events, [("resolvia_comodo", {"entity_id": "todo.casa", "tarefa": "Trocar o filtro", "equipamento": self.it["id"],
                                                               "origem": "InventarIA", "comodo": self.it["room"]})])

    def test_erros(self):
        self.resolvia()
        base = {"item": self.it["id"], "lista": "todo.casa", "tarefa": "Trocar o filtro"}
        self.assertApiError(404, S.resolvia_new, {**base, "item": "nada"})
        self.assertApiError(400, S.resolvia_new, {**base, "tarefa": "  "}, msg_part="nome")
        self.assertApiError(400, S.resolvia_new, {**base, "lista": "todo.so_leitura"}, msg_part="lista")
        self.assertApiError(400, S.resolvia_new, {**base, "prazo": "amanhã"}, msg_part="Prazo")
        self.assertApiError(400, S.resolvia_new, {**base, "lista": "todo.mercado", "prazo": "2026-11-20"}, msg_part="não aceita prazo")
        self.assertEqual(self.ha.todo_items, {}, "nada foi criado")

    def test_sem_o_evento_a_tarefa_fica_sem_a_ligacao(self):
        self.resolvia()
        self.ha.events_status = 500
        r = S.resolvia_new({"item": self.it["id"], "lista": "todo.mercado", "tarefa": "Comprar pilhas"})
        self.assertEqual((r["ligada"], len(self.ha.todo_items["todo.mercado"])), (False, 1))
        # A ligação fica guardada, vale na ficha e vai quando o Home Assistant voltar
        self.assertEqual([t["tarefa"] for t in S.resolvia_tasks(self.it["id"])], ["Comprar pilhas"])
        with self.assertRaises(S.ApiError):
            S.link_again()
        self.ha.events_status = 200
        self.assertEqual((S.link_again(), self.missing()), (0, []))
        self.assertEqual(S._of_resolvia("todo.mercado", "comprar pilhas"), ([self.it["id"]], ""))

    APP_LIST = {"id": "todo.mercado", "nome": "Mercado", "cor": "#FF5A4F", "prazo": False, "prazo_app": True}

    def test_1_226_1_com_o_resolvia_fechado_o_item_e_o_prazo_vao_depois(self):
        other = next(i for i in self.store.data["items"] if i.get("room") and i["id"] != self.it["id"])
        self.resolvia(listas=[self.APP_LIST])
        self.ha.on_event = None  # fechado: o Home Assistant aceita o evento, e ninguém recebe
        new_one = {"lista": "todo.mercado", "tarefa": "Lavar o carro"}
        r = S.resolvia_new({**new_one, "item": self.it["id"], "prazo": "2026-11-20"})
        self.assertEqual((r["ligada"], r["prazo_depois"]), (False, True))
        self.assertEqual([(t["tarefa"], t["prazo"]) for t in S.resolvia_tasks(self.it["id"])], [("Lavar o carro", "2026-11-20")], "a ficha já mostra")
        r = S.resolvia_new({**new_one, "item": other["id"]})
        self.assertEqual((r["ja_existia"], r["ligada"], "prazo_depois" in r), (True, False, False))
        self.assertEqual(self.missing(), [("todo.mercado", "lavar o carro", [self.it["id"], other["id"]])], "o outro item entra junto")
        # enquanto o arquivo do ResolvIA não muda, tenta umas vezes e para
        before = len(self.ha.events)
        for _ in range(S.LINK_TIMES + 3):
            self.assertEqual(S.link_again(), 1)
        self.assertEqual(len(self.ha.events) - before, S.LINK_TIMES)
        # ele abriu de novo e gravou o arquivo dele
        self.ha.on_event = self.receives
        self.resolvia(when=5000, listas=[self.APP_LIST])
        self.assertEqual((S.link_again(), self.missing()), (0, []))
        self.assertEqual(S._of_resolvia("todo.mercado", "lavar o carro"), ([self.it["id"], other["id"]], "2026-11-20"))
        self.assertEqual([(t["tarefa"], t["prazo"]) for t in S.resolvia_tasks(other["id"])], [("Lavar o carro", "2026-11-20")], "agora, do arquivo dele")
        before = len(self.ha.events)
        self.assertEqual((S.link_again(), len(self.ha.events)), (0, before), "nada mais a mandar")

    def test_1_226_1_o_prazo_de_uma_tarefa_ja_concluida_nao_vai(self):
        self.resolvia(listas=[self.APP_LIST])
        self.ha.on_event = None
        S.resolvia_new({"item": self.it["id"], "lista": "todo.mercado", "tarefa": "Lavar o carro", "prazo": "2026-11-20"})
        self.ha.todo_items["todo.mercado"][0]["status"] = "completed"
        self.ha.on_event = self.receives
        self.assertEqual(S.link_again(), 0)
        self.assertEqual(S._of_resolvia("todo.mercado", "lavar o carro"), ([self.it["id"]], ""), "a próxima com este nome não nasce com o prazo velho")

    def test_1_226_1_o_que_ficou_guardado_demais_sai(self):
        self.resolvia()
        ev = {"entity_id": "todo.casa", "tarefa": "Varrer", "equipamento": self.it["id"], "origem": "InventarIA"}
        S.write_json_atomic(self.queue, [{"ev": ev, "chave": "varrer", "em": "2020-01-01"}, "x", {"ev": {}, "chave": "y"}])
        self.assertEqual((S.link_again(), self.ha.events, S.read_json(self.queue)), (0, [], []))
        S.write_json_atomic(self.queue, {"nada": 1})
        self.assertEqual(S._link_queue(), [])
        # sem o Usar equipamentos no ResolvIA, espera
        S.write_json_atomic(self.queue, [{"ev": ev, "chave": "varrer", "em": S.now_iso()[:10]}])
        self.resolvia(equipment_list=False, when=2000)
        self.assertEqual((S.link_again(), self.ha.events), (1, []))

    def test_1_226_1_o_comecar_do_zero_esquece_o_que_esperava(self):
        self.resolvia()
        self.ha.on_event = None
        S.resolvia_new({"item": self.it["id"], "lista": "todo.mercado", "tarefa": "Lavar o carro"})
        self.assertEqual(len(self.missing()), 1)
        S.keep_waiting("recall", "Geladeira", "Resumo", ["coz-001"])
        S.r_erase(mock.Mock(read_body=lambda: {"confirm": True}), {})
        self.assertFalse(os.path.exists(S.WAITING_FILE), "o aviso que esperava também sai")
        self.assertEqual((self.missing(), S.link_again()), ([], 0))

    def edits_there(self, key, entries=None, due_date=None, item_list="todo.mercado"):
        """Alguém mudou a tarefa no ResolvIA."""
        self.receives("x", {"tarefa": key, "entity_id": item_list, "equipamento": S._of_resolvia(item_list, key)[0] if entries is None else entries, "prazo": due_date})

    def test_1_226_2_a_ligacao_que_o_resolvia_nao_aceita_nao_volta_para_sempre(self):
        """O ResolvIA recebe, regrava o arquivo e não guarda a ligação: a conta de vezes recomeçava a cada arquivo, por 30 dias."""
        self.resolvia()
        times = []

        def refusal(kind, d):
            times.append(d["tarefa"])
            when = os.path.getmtime(self.file) + 1
            os.utime(self.file, (when, when))
        self.ha.on_event = refusal
        r = S.resolvia_new({"item": self.it["id"], "lista": "todo.casa", "tarefa": "Limpar os vidros"})
        self.assertFalse(r["ligada"])
        still_missing = [S.link_again() for _ in range(S.LINK_TIMES + 4)]
        self.assertEqual((still_missing[0], still_missing[-1], self.missing()), (1, 0, []))
        self.assertEqual(len(times), S.LINK_TIMES + 1, "a da criação e mais cinco")

    def test_1_226_2_o_que_mudaram_no_resolvia_depois_fica(self):
        other, third = [i["id"] for i in self.store.data["items"] if i.get("room") and i["id"] != self.it["id"]][:2]
        new_one = {"lista": "todo.mercado", "tarefa": "Trocar o filtro", "item": self.it["id"], "prazo": "2026-12-30"}
        self.resolvia(listas=[self.APP_LIST])
        self.ha.on_event = None  # fechado
        S.resolvia_new(new_one)
        self.edits_there("trocar o filtro", other, "2027-01-15")  # ele abriu, e a pessoa escolheu outro item e outro dia
        self.assertEqual((S.resolvia_tasks(self.it["id"]), [t["prazo"] for t in S.resolvia_tasks(other)]), ([], ["2027-01-15"]), "a ficha já diz o de lá")
        self.ha.on_event = self.receives
        self.assertEqual((S.link_again(), S._of_resolvia("todo.mercado", "trocar o filtro")), (0, ([other], "2027-01-15")))
        # só o prazo mudou lá: o item vai, e o prazo fica o de lá
        self.ha.on_event = None
        S.resolvia_new({**new_one, "tarefa": "Lavar o carro"})
        self.receives("x", {"tarefa": "lavar o carro", "entity_id": "todo.mercado", "equipamento": [], "prazo": "2027-02-01"})
        self.ha.on_event = self.receives
        self.assertEqual((S.link_again(), S._of_resolvia("todo.mercado", "lavar o carro")), (0, ([self.it["id"]], "2027-02-01")))
        self.assertNotIn("prazo", self.ha.events[-1][1])
        # o Juntar (a ligação de antes trocada por outra), e a pessoa muda a tarefa antes da volta seguinte
        self.ha.on_event = None
        self.assertFalse(S._link_tasks([("todo.mercado", "lavar o carro", [other])]))
        self.edits_there("lavar o carro", third)
        self.ha.on_event = self.receives
        self.assertEqual((S.link_again(), S._of_resolvia("todo.mercado", "lavar o carro")[0]), (0, [third]))
        # duas mudanças daqui seguidas: o que a primeira já pôs lá não é uma mudança de ninguém
        self.ha.on_event = None
        S._link_tasks([("todo.mercado", "lavar o carro", [other])])
        S._link_tasks([("todo.mercado", "lavar o carro", [self.it["id"]])])
        self.edits_there("lavar o carro", other)
        self.ha.on_event = self.receives
        self.assertEqual((S.link_again(), S._of_resolvia("todo.mercado", "lavar o carro")[0]), (0, [self.it["id"]]))

    def test_1_226_2_o_resolvia_abrindo_nao_conta_como_mudanca(self):
        """Nos primeiros segundos ele grava o arquivo sem os equipamentos: não é alguém que tirou o item."""
        self.resolvia(tasks={"todo.casa": {"varrer": "velho"}})
        self.ha.on_event = None
        S._link_tasks([("todo.casa", "varrer", [self.it["id"]])])
        self.resolvia(equipment_list=False, when=2000)
        self.assertEqual((S.link_again(), len(self.missing())), (1, 1))
        self.resolvia(tasks={"todo.casa": {"varrer": "velho"}}, when=3000)
        self.ha.on_event = self.receives
        self.assertEqual((S.link_again(), S._of_resolvia("todo.casa", "varrer")[0]), (0, [self.it["id"]]))

    def test_1_226_2_uma_lista_que_nao_responde_nao_segura_as_outras(self):
        self.resolvia(listas=[self.APP_LIST, {"id": "todo.casa", "nome": "Casa", "prazo": True}])
        self.ha.on_event = None
        S.resolvia_new({"item": self.it["id"], "lista": "todo.mercado", "tarefa": "Lavar o carro", "prazo": "2026-11-20"})
        S.resolvia_new({"item": self.it["id"], "lista": "todo.casa", "tarefa": "Varrer"})
        self.ha.on_event = self.receives
        for_real = S._open_ones

        def open_ones(eid):
            if eid == "todo.mercado":
                raise S.technical_error(502, S.HA_REFUSED, "500: x")
            return for_real(eid)
        with mock.patch.object(S, "_open_ones", open_ones):
            self.assertEqual((S.link_again(), self.missing()), (1, [("todo.mercado", "lavar o carro", self.it["id"])]), "a da lista fora do ar espera")
            self.assertApiError(502, S.resolvia_tasks, self.it["id"])
            self.ha.states = [x for x in self.ha.states if x["entity_id"] != "todo.mercado"]  # apagada no Home Assistant
            self.assertEqual([t["tarefa"] for t in S.resolvia_tasks(self.it["id"])], ["Varrer"], "a ficha segue com as outras")
            self.assertEqual((S.link_again(), self.missing()), (0, []))
        with mock.patch.object(S, "ha_request", side_effect=S.technical_error(504, S.HA_MUTE, "sem rede")):
            self.assertFalse(S._without_the_list("todo.mercado"), "sem o Home Assistant, não se sabe")
        self.assertFalse(S._without_the_list("todo.casa"))

    def test_1_226_2_a_tarefa_nova_nao_herda_o_prazo_da_de_antes(self):
        self.resolvia(listas=[self.APP_LIST])
        self.ha.on_event = None
        new_one = {"item": self.it["id"], "lista": "todo.mercado", "tarefa": "Trocar o filtro"}
        S.resolvia_new({**new_one, "prazo": "2026-12-30"})
        self.ha.todo_items["todo.mercado"][0]["status"] = "completed"
        self.assertFalse(S.resolvia_new(new_one)["ja_existia"])
        self.assertEqual([t["prazo"] for t in S.resolvia_tasks(self.it["id"])], [""])
        self.ha.on_event = self.receives
        self.assertEqual((S.link_again(), S._of_resolvia("todo.mercado", "trocar o filtro")), (0, ([self.it["id"]], "")))

    def test_1_226_2_o_limite_de_itens_de_uma_tarefa(self):
        ten = [f"x-{n:03d}" for n in range(10)]
        self.resolvia(tasks={"todo.casa": {"limpar os vidros": ten, "varrer": [*ten[:9], self.it["id"]]}})
        self.ha.todo_items["todo.casa"] = [{"summary": n, "uid": n, "status": "needs_action"} for n in ("Limpar os vidros", "Varrer")]
        self.assertApiError(409, S.resolvia_new, {"item": self.it["id"], "lista": "todo.casa", "tarefa": "limpar os vidros"}, msg_part="já tem 10 itens")
        self.assertEqual((self.missing(), self.ha.events), ([], []))
        self.assertTrue(S.resolvia_new({"item": self.it["id"], "lista": "todo.casa", "tarefa": "Varrer"})["ligada"], "o item já é um dos dez")

    def test_o_resolvia_de_agora_aceita_o_decimo_primeiro_item(self):
        ten = [f"x-{n:03d}" for n in range(10)]
        self.ha.todo_items["todo.casa"] = [{"summary": "Limpar os vidros", "uid": "1", "status": "needs_action"}]
        new_one = {"item": self.it["id"], "lista": "todo.casa", "tarefa": "limpar os vidros"}
        self.resolvia(tasks={"todo.casa": {"limpar os vidros": ten}}, versao="2.211.9")
        self.assertApiError(409, S.resolvia_new, new_one, msg_part="já tem 10 itens")
        self.resolvia(tasks={"todo.casa": {"limpar os vidros": ten}}, versao="2.212.0", when=2000)
        self.assertTrue(S.resolvia_new(new_one)["ja_existia"])
        self.assertEqual(self.ha.events[-1][1]["equipamento"], [*ten, self.it["id"]])

    def test_1_226_1_o_laco_nao_para_com_um_erro(self):
        laps = []

        def back():
            laps.append(1)
            if len(laps) == 3:
                raise KeyboardInterrupt
            raise S.ApiError(502, "sem resposta")
        with mock.patch.object(S.time, "sleep", lambda s: self.assertEqual(s, S.LINK_EVERY)), mock.patch.object(S, "link_again", back), \
                self.assertLogs(S.log, "INFO") as lg, self.assertRaises(KeyboardInterrupt):
            S.link_loop()
        self.assertEqual(len(lg.output), 2)

    def test_as_tarefas_abertas_do_item(self):
        iid = self.it["id"]
        self.ha.todo_items = {
            "todo.casa": [{"summary": "Trocar o Filtro", "uid": "a", "status": "needs_action", "due": "2026-11-20"},
                          {"summary": "Limpar a coifa", "uid": "b", "status": "needs_action"},
                          {"summary": "Revisão", "uid": "c", "status": "completed"},
                          {"summary": "Outra coisa", "uid": "d", "status": "needs_action"}],
            "todo.mercado": [{"summary": "Pilhas", "uid": "e", "status": "needs_action"}]}
        self.resolvia(tasks={"todo.casa": {"trocar o filtro": iid, "limpar a coifa": [iid, "outro"], "revisao": iid, "outra coisa": "outro"},
                               "todo.mercado": {"pilhas": "outro"}, "sensor.x": {"a": iid}})
        self.assertEqual(S.resolvia_tasks(iid), [
            {"lista": "todo.casa", "nome_lista": "Casa", "tarefa": "Trocar o Filtro", "prazo": "2026-11-20", "uid": "a"},
            {"lista": "todo.casa", "nome_lista": "Casa", "tarefa": "Limpar a coifa", "prazo": "", "uid": "b"}],
            "as abertas ligadas ao item, as com prazo primeiro; a concluída e as de outro item ficam fora")
        self.assertEqual(len(self.ha.calls("POST", "/core/api/services/todo/get_items")), 1, "só pergunta à lista que tem tarefa do item")
        # com as listas do ResolvIA: o nome de lá (uma lista desmarcada lá fica com o do Home Assistant)
        self.resolvia(when=2000, listas=[{"id": "todo.casa", "nome": "Minha casa", "cor": "#FF5A4F", "prazo": True}],
                      tasks={"todo.casa": {"trocar o filtro": iid}, "todo.mercado": {"pilhas": iid}})
        self.assertEqual({(t["lista"], t["nome_lista"]) for t in S.resolvia_tasks(iid)}, {("todo.casa", "Minha casa"), ("todo.mercado", "Mercado")})

    def test_1_49_o_prazo_que_o_resolvia_guarda(self):
        # uma lista sem data (a da Alexa) com o prazo guardado no ResolvIA 2.59.0: o prazo vai no evento, não para o
        # Home Assistant (que recusa)
        self.resolvia(listas=[{"id": "todo.mercado", "nome": "Mercado", "cor": "#FF5A4F", "prazo": False, "prazo_app": True}])
        self.assertEqual(S.resolvia_lists(), [{"id": "todo.mercado", "nome": "Mercado", "cor": "#FF5A4F", "prazo": True, "app": True}])
        S.resolvia_new({"item": self.it["id"], "lista": "todo.mercado", "tarefa": "Comprar pilhas", "prazo": "2026-11-20"})
        self.assertEqual(self.ha.todo_items["todo.mercado"], [{"summary": "Comprar pilhas", "uid": "u1", "status": "needs_action"}], "sem data no Home Assistant")
        self.assertEqual(self.ha.events[-1][1]["prazo"], "2026-11-20")
        # E volta do ResolvIA (o prazos_app): a ficha mostrava a tarefa sem a data
        self.assertEqual([(t["tarefa"], t["prazo"]) for t in S.resolvia_tasks(self.it["id"])], [("Comprar pilhas", "2026-11-20")])
        self.resolvia(when=2000, prazos=False, listas=[{"id": "todo.mercado", "nome": "Mercado", "cor": "#FF5A4F", "prazo": False, "prazo_app": True}])
        self.assertEqual(S.resolvia_lists()[0]["prazo"], False, "Controlar prazos desligado lá")

    def test_1_48_1_a_mesma_tarefa_uma_vez_so(self):
        # no ResolvIA, as tarefas de mesmo nome numa lista são uma só (a taskKey): aparece uma vez, com quantas há
        iid = self.it["id"]
        self.ha.todo_items = {"todo.casa": [{"summary": "Limpar filtros", "uid": k, "status": "needs_action"} for k in "abc"]
                              + [{"summary": "limpar  Filtros", "uid": "d", "status": "needs_action", "due": "2026-11-20"}]}
        self.resolvia(tasks={"todo.casa": {"limpar filtros": [iid, "outro", "mais_um"]}})
        self.assertEqual(S.resolvia_tasks(iid), [{"lista": "todo.casa", "nome_lista": "Casa", "tarefa": "Limpar filtros", "prazo": "2026-11-20", "uid": "a", "iguais": 4}])

    def test_1_48_1_nova_com_o_nome_de_uma_aberta_liga_a_ela(self):
        # já há "Limpar filtros" aberta na lista, ligada a outros equipamentos: não cria outra igual; este item entra
        # junto dos outros (antes, a nova trocava os equipamentos da que já existia)
        other = next(i for i in self.store.data["items"] if i.get("room") and i["id"] != self.it["id"] and i["room"] != self.it["room"])
        self.ha.todo_items = {"todo.casa": [{"summary": "Limpar filtros", "uid": "a", "status": "needs_action"}]}
        self.resolvia(tasks={"todo.casa": {"limpar filtros": [other["id"], "sumiu"]}})
        r = S.resolvia_new({"item": self.it["id"], "lista": "todo.casa", "tarefa": "limpar filtros", "prazo": "2026-11-20"})
        self.assertEqual((r["tarefa"], r["ja_existia"], r["ligada"]), ("Limpar filtros", True, True))
        self.assertEqual(len(self.ha.todo_items["todo.casa"]), 1, "nada de tarefa repetida")
        self.assertEqual(self.ha.events, [("resolvia_comodo", {"entity_id": "todo.casa", "tarefa": "Limpar filtros", "equipamento": [other["id"], "sumiu", self.it["id"]],
                                                               "origem": "InventarIA", "comodo": [other["room"], self.it["room"]]})])
        # já ligada a este item: continua uma só, sem repetir o item
        self.resolvia(when=2000, tasks={"todo.casa": {"limpar filtros": [other["id"], self.it["id"]]}})
        S.resolvia_new({"item": self.it["id"], "lista": "todo.casa", "tarefa": "Limpar filtros"})
        self.assertEqual(self.ha.events[-1][1]["equipamento"], [other["id"], self.it["id"]])
        self.assertEqual(len(self.ha.todo_items["todo.casa"]), 1)

    def test_o_nome_como_o_resolvia_guarda(self):
        self.assertEqual(S.task_key("  Trocar   o FILTRO da Cozinha  "), "trocar o filtro da cozinha")
        self.assertEqual(S.task_key("Revisão do ar-condicionado"), "revisao do ar-condicionado")

    def test_1_156_concluir(self):
        # o ✓ da ficha: marca a tarefa aberta como concluída no Home Assistant, pelo uid; sem ele, pelo nome
        iid = self.it["id"]
        self.assertApiError(409, S.resolvia_complete, {"item": iid, "lista": "todo.casa", "uid": "a"}, msg_part="Usar equipamentos")
        self.ha.todo_items = {"todo.casa": [{"summary": "Trocar o filtro", "uid": "a", "status": "needs_action"},
                                            {"summary": "Limpar a coifa", "uid": "b", "status": "needs_action"}],
                              "todo.mercado": [{"summary": "Pilhas", "status": "needs_action"}]}
        self.resolvia(tasks={"todo.casa": {"trocar o filtro": iid, "limpar a coifa": "outro"}, "todo.mercado": {"pilhas": iid}})
        self.assertApiError(404, S.resolvia_complete, {"item": iid, "lista": "todo.casa", "uid": "b"}, msg_part="não está mais aberta")
        self.assertApiError(404, S.resolvia_complete, {"item": iid, "lista": "todo.mercado", "uid": "a"}, msg_part="não está mais aberta")
        r = S.resolvia_complete({"item": iid, "lista": "todo.casa", "uid": "a", "tarefa": "outro nome"}, "Ana")
        self.assertEqual(r, {"ok": True, "tarefa": "Trocar o filtro", "nome_lista": "Casa"})
        self.assertEqual(self.ha.calls("POST", "/core/api/services/todo/update_item")[-1]["body"], {"entity_id": "todo.casa", "item": "a", "status": "completed"})
        self.assertEqual(self.ha.todo_items["todo.casa"][0]["status"], "completed")
        S.resolvia_complete({"item": iid, "lista": "todo.mercado", "tarefa": "Pilhas"})
        self.assertEqual(self.ha.calls("POST", "/core/api/services/todo/update_item")[-1]["body"]["item"], "Pilhas", "sem o uid, pelo nome")
        self.assertEqual(S.resolvia_tasks(iid), [], "nenhuma aberta")
        self.assertApiError(404, S.resolvia_complete, {"item": iid, "lista": "todo.casa", "uid": "a"})


class CronologiaTask(UnitBase):
    """Uma manutenção ou rotina que a CronologIA leva ao ResolvIA vem com o calendário e o evento de lá (o espelho do
    share/cronologia/integracao.json, CronologIA 1.183.0), e o /api/data leva a tela dela. Tudo inventado."""
    SCREEN = "/api/hassio_ingress/CrTeste_12345"

    def setUp(self):
        super().setUp()
        folder = tempfile.mkdtemp(prefix="inv-cr-")
        self.rv, self.cr = os.path.join(folder, "resolvia.json"), os.path.join(folder, "cronologia.json")
        for name, file in (("RESOLVIA_FILE", self.rv), ("CRONOLOGIA_FILE", self.cr)):
            p = mock.patch.object(S, name, file)
            p.start()
            self.addCleanup(p.stop)
        S._rv.update(mtime=None, info=None)
        S._cr.update(mtime=None, info=None)
        self.iid = next(i for i in self.store.data["items"] if i.get("room"))["id"]
        self.ha = self.fake_ha()
        self.ha.states += [dict(x) for x in ALL_LISTS]
        self.ha.todo_items = {"todo.casa": [{"summary": "Trocar o filtro", "uid": "u-manut", "status": "needs_action"},
                                            {"summary": "Varrer a garagem", "uid": "u-rv", "status": "needs_action"}]}
        with open(self.rv, "w", encoding="utf-8") as f:
            json.dump({"app": "ResolvIA", "equipamentos": {"lista": [], "tarefas": {"todo.casa": {"trocar o filtro": self.iid, "varrer a garagem": self.iid}}}}, f)
        self.when = 1000

    def cronologia(self, **more):
        self.when += 1000
        body = {"app": "CronologIA", "nome": "CronologIA", "tela": self.SCREEN,
                 "espelho": {"todo.casa": {"u-manut": {"pontos": 5, "tipo": "manutencao", "cal": "calendar.casa", "ev": "ev-123"}}}}
        body.update(more)
        with open(self.cr, "w", encoding="utf-8") as f:
            json.dump(body, f)
        os.utime(self.cr, (self.when, self.when))

    def where(self):
        return {t["tarefa"]: (t.get("cal"), t.get("ev")) for t in S.resolvia_tasks(self.iid)}

    def test_sem_a_cronologia_nada_muda(self):
        self.assertIsNone(S.cronologia_screen())
        self.assertEqual(S.cronologia_mirror(), {})
        self.assertEqual(self.where(), {"Trocar o filtro": (None, None), "Varrer a garagem": (None, None)})

    def test_a_tarefa_da_cronologia_com_o_evento_de_la(self):
        self.cronologia()
        self.assertEqual(S.cronologia_screen(), self.SCREEN)
        self.assertEqual(self.where(), {"Trocar o filtro": ("calendar.casa", "ev-123"), "Varrer a garagem": (None, None)},
                         "só a que a CronologIA leva ao ResolvIA")
        self.cronologia(app="cronologia")
        self.assertEqual(S.cronologia_screen(), self.SCREEN, "o id, como a CronologIA vai gravar")

    def test_so_com_a_tela_e_as_tarefas_do_resolvia_ligadas_la(self):
        self.cronologia(resolvia=False)
        self.assertEqual(S.cronologia_mirror(), {}, "as Tarefas do ResolvIA desligadas na CronologIA")
        self.cronologia(tela=None)
        self.assertEqual(S.cronologia_mirror(), {}, "sem a tela, nada para abrir")
        for bad in ("/app/cronologia", "/api/hassio_ingress/a b", "/api/hassio_ingress/curta", 12):
            self.cronologia(tela=bad)
            self.assertIsNone(S.cronologia_screen(), bad)
        self.cronologia(app="OutroApp")
        self.assertIsNone(S.cronologia_screen(), "outro app no arquivo")
        self.when += 1000
        with open(self.cr, "w", encoding="utf-8") as f:
            f.write("{quebrado")
        os.utime(self.cr, (self.when, self.when))
        self.assertIsNone(S.cronologia_info(), "um arquivo que não abre")

    def test_o_espelho_so_com_o_que_vale(self):
        self.cronologia(espelho={"todo.casa": {"a": {"cal": "calendar.casa", "ev": "  ev-1  "}, "b": {"cal": "Calendar.X", "ev": "e"},
                                               "c": {"cal": "calendar.casa", "ev": " "}, "d": {"cal": "calendar.casa"}, "e": "x"},
                                 "sensor.x": {"f": {"cal": "calendar.casa", "ev": "e"}}, "todo.vazia": []})
        self.assertEqual(S.cronologia_mirror(), {"todo.casa": {"a": {"cal": "calendar.casa", "ev": "ev-1"}}})
        self.cronologia(espelho=["todo.casa"])
        self.assertEqual(S.cronologia_mirror(), {})

    def test_o_api_data_leva_a_tela(self):
        class H:
            out, headers = None, {}

            def user(self):
                return None

            def send_json(self, o):
                H.out = o
        S.r_data(H(), {})
        self.assertIsNone(H.out["cronologia_tela"])
        self.cronologia()
        S.r_data(H(), {})
        self.assertEqual(H.out["cronologia_tela"], self.SCREEN)
