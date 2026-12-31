"""A Minha lista com a lista de tarefas do Home Assistant (todo.*): o que chega do HA (item novo, item concluído =
compra de hoje), o que vai para o HA (item novo do painel, item que está acabando), a primeira vez, opções desligadas,
o diário que junta as mudanças do HA com o painel (apply_daily) e o laço de cada minuto; na 1.153.0, a Reposição e o
InventarIA com o item concluído lá, e de volta com ele reaberto."""
import json
import types
import unittest.mock

from support import Scenario, clock, spoils
from test_purchases import InventariaFalso


class SyncBase(Scenario):
    ENT = "todo.compras"

    def setUp(self):
        super().setUp()
        self.ha.item_list(self.ENT, "Compras")
        self.ha.item_list("todo.casa", "Afazeres da casa")
        self.bread = self.ha.item(self.ENT, "Pão francês")
        self.ha.item(self.ENT, "Leite", "completed")

    def sync(self, **kw):
        return dict({"ativo": True, "entidade": self.ENT}, **kw)

    def item_list(self):
        return {i["produto"]: i for i in self.S.load_config()["lista"]}

    def in_ha(self):
        return [(i["summary"], i["status"]) for i in self.ha.all_items[self.ENT]]


class Sync(SyncBase):
    def test_listas_do_home_assistant(self):
        self.assertEqual(self.S.ha_lists(), [{"id": "todo.casa", "nome": "Afazeres da casa"}, {"id": "todo.compras", "nome": "Compras"}])
        self.assertEqual([i["summary"] for i in self.S.items_ha(self.ENT)], ["Pão francês", "Leite"])
        p = self.ha.requests_of("/services/todo/get_items")[-1]
        self.assertEqual(p[3], {"entity_id": self.ENT, "status": ["needs_action", "completed"]})

    def test_a_versao_que_voltou_nao_tira_do_ha(self):
        """O config.json estragou e o app voltou à versão de antes: o que entrou depois dela e está na lista do Home Assistant volta para a Minha
        lista, em vez de sair de lá como se alguém tivesse tirado."""
        S = self.S
        self.config(sync=self.sync(), lista=[{"produto": "Arroz", "compras": []}])
        S.store_version("importar", force=True)
        S.sync_list()
        cfg = S.load_config()
        cfg["lista"].append({"produto": "Detergente", "compras": []})
        S.write_config(cfg)
        S.sync_list()
        self.assertIn(("Detergente", "needs_action"), self.in_ha())
        spoils(S, S.CONFIG)
        S.sync_list()
        self.assertEqual(sorted(self.item_list()), ["Arroz", "Detergente", "Pão francês"])
        self.assertIn(("Detergente", "needs_action"), self.in_ha())

    def test_o_nome_comprido_nao_volta_como_outro_item(self):
        """O nome vai até 200 letras; lido de volta com 120, ele entrava na lista outra vez, cortado."""
        S, long = self.S, "Ração seca para gatos adultos castrados " * 4 + "sabor salmão, pacote de 10,1 kg"
        self.config(sync=self.sync(), lista=[{"produto": "Leite", "compras": []}])
        S.sync_list()
        cfg = S.load_config()
        cfg["lista"].append({"produto": long, "compras": []})
        S.write_config(cfg)
        for _ in range(3):
            S.sync_list()
        self.assertEqual(sorted(self.item_list()), sorted(["Leite", "Pão francês", long]))
        self.assertEqual([n for n, _ in self.in_ha()].count(long), 1, "uma vez só lá também")
        next(i for i in self.ha.all_items[self.ENT] if i["summary"] == long)["status"] = "completed"
        S.sync_list()
        self.assertEqual(self.item_list()[long]["compras"], [S.today_br()])
        # quem escreveu lá um nome maior que o daqui também tem um item só
        self.ha.item(self.ENT, "Arroz " * 40)
        for _ in range(2):
            S.sync_list()
        self.assertEqual(sum(1 for n in self.item_list() if n.startswith("Arroz")), 1)
        self.assertEqual(sum(1 for n, _ in self.in_ha() if n.startswith("Arroz")), 1)

    def test_ida_e_volta(self):
        S, ha = self.S, self.ha
        today = S.today_br()
        d = lambda n: (S.datetime.strptime(today, "%Y-%m-%d") - S.timedelta(days=n)).strftime("%Y-%m-%d")  # noqa: E731
        self.config(sync=self.sync(), lista=[{"produto": "Leite", "compras": []}, {"produto": "Café", "compras": [d(20), d(10)]},
                                             {"produto": "Arroz", "compras": [d(12), d(2)]}])
        rev0 = S.load_config()["rev"]
        S.sync_list()
        item_list = self.item_list()
        self.assertEqual(item_list["Pão francês"], {"produto": "Pão francês", "compras": [], "origem": "ha"}, "item novo do HA entra na lista")
        self.assertEqual(item_list["Leite"]["compras"], [], "o que já estava concluído na primeira vez não vira compra")
        self.assertEqual(self.in_ha(), [("Pão francês", "needs_action"), ("Leite", "completed"), ("Café", "needs_action")],
                         "o Café acaba hoje: vai para a lista do HA; o Arroz ainda tem 8 dias; os da primeira vez não são mandados")
        self.assertEqual(S.load_config()["rev"], rev0 + 1)
        self.assertEqual([(x["tipo"], x["produto"], x["rev"]) for x in S.JOURNAL], [("novo", "Pão francês", rev0 + 1)])
        self.assertEqual((S.SYNC["chegaram"], S.SYNC["enviados"], S.SYNC["erro"]), (1, 1, None))
        self.assertTrue(S.SYNC["ultima"])
        # no HA: o pão foi comprado; no painel: um item novo
        self.bread["status"] = "completed"
        cfg = S.load_config()
        cfg["lista"].append({"produto": "Detergente", "compras": []})
        S.write_config(cfg)
        S.sync_list()
        self.assertEqual(self.item_list()["Pão francês"]["compras"], [today], "concluído no HA = comprei hoje")
        self.assertEqual(S.JOURNAL[-1], {"tipo": "compra", "produto": "Pão francês", "data": today, "rev": S.load_config()["rev"]})
        self.assertIn(("Detergente", "needs_action"), self.in_ha(), "item novo do painel vai para o HA")
        n = len(ha.all_items[self.ENT])
        S.sync_list()
        self.assertEqual(len(ha.all_items[self.ENT]), n, "nada repetido na volta seguinte")
        self.assertEqual(S.SYNC["enviados"], 2)
        state = S.read_json(S.SYNC_FILE)
        self.assertEqual(state["entidade"], self.ENT)
        self.assertIn("cafe", state["acabando"])

    def test_1_152_0_o_concluido_no_ha_marca_na_lista_pronta(self):
        """O item marcado na lista do Home Assistant continuava para comprar na lista pronta dele."""
        S = self.S
        self.config(sync=self.sync(), opcoes={"listas": True}, listas=[{"id": "sem", "nome": "Semanal"}, {"id": "men", "nome": "Mensal"}],
                    lista=[{"produto": "Pão francês", "compras": [], "listas": ["sem"]}])
        S.sync_list()
        self.bread["status"] = "completed"
        S.sync_list()
        c = S.load_config()
        self.assertEqual((self.item_list()["Pão francês"]["compras"], [x.get("comprados") or [] for x in c["listas"]]), ([S.today_br()], [[S.norm("Pão francês")], []]))

    def test_1_152_0_reaberto_no_ha(self):
        """Concluir por engano na lista do Home Assistant e reabrir: o app concluía de novo lá no minuto seguinte, e a compra ficava."""
        S = self.S
        today, all_lists = S.today_br(), lambda: [x.get("comprados") or [] for x in S.load_config()["listas"]]
        bread = lambda: self.item_list()["Pão francês"]["compras"]  # noqa: E731
        la = lambda: dict(self.in_ha())["Pão francês"]  # noqa: E731
        def passes(situation=None):
            if situation:
                self.bread["status"] = situation
            S.sync_list()
            return bread(), all_lists(), la()
        k = S.norm("Pão francês")
        self.config(sync=self.sync(), opcoes={"listas": True}, listas=[{"id": "sem", "nome": "Semanal"}, {"id": "men", "nome": "Mensal", "comprados": ["cafe"]}],
                    lista=[{"produto": "Pão francês", "compras": ["2026-12-01"], "listas": ["sem", "men"]}])
        passes()
        self.assertEqual(passes("completed"), (["2026-12-01", today], [[k], ["cafe", k]], "completed"))
        page = json.loads(json.dumps(S.load_config()))
        is_missing = (["2026-12-01"], [[], ["cafe"]], "needs_action")
        self.assertEqual(passes("needs_action"), is_missing, "a compra de hoje que veio de lá sai, e o item volta a faltar")
        self.assertEqual(passes(), is_missing, "e fica assim na volta seguinte")
        S.apply_daily(page, S.JOURNAL[-1])
        self.assertEqual((page["lista"][0]["compras"], [x.get("comprados") or [] for x in page["listas"]]), is_missing[:2], "a página com a revisão velha junta")
        # concluído outra vez no mesmo dia: conta
        self.assertEqual(passes("completed"), (["2026-12-01", today], [[k], ["cafe", k]], "completed"))
        # o Comprei daqui, concluído lá pelo app e reaberto lá: a compra anotada aqui fica, e o item volta a faltar
        self.bread["status"] = "needs_action"
        passes()
        cfg = S.load_config()
        cfg["lista"][0]["compras"].append(today)
        S.mark_bought(cfg, "Pão francês")
        S.write_config(cfg)
        self.assertEqual(passes(), (["2026-12-01", today], [[k], ["cafe", k]], "completed"), "concluído lá pelo Comprei hoje")
        passes()
        self.assertEqual(passes("needs_action"), (["2026-12-01", today], [[], ["cafe"]], "needs_action"))
        self.assertEqual(passes()[2], "needs_action", "o app não conclui de novo")

    def test_1_152_0_o_que_o_app_poe_de_volta_nao_desfaz(self):
        """Um item de todo dia: concluído lá, o app o põe lá para amanhã. Numa lista com um item por nome (o mesmo uid), isso não é
        alguém reabrindo: a compra de hoje fica."""
        S = self.S
        today = S.today_br()
        d = lambda n: (S.datetime.strptime(today, "%Y-%m-%d") - S.timedelta(days=n)).strftime("%Y-%m-%d")  # noqa: E731
        self.config(sync=self.sync(), lista=[{"produto": "Pão francês", "compras": [d(3), d(2), d(1)]}])
        S.sync_list()
        n = len(self.ha.all_items[self.ENT])
        self.bread["status"] = "completed"
        S.sync_list()
        self.assertEqual(len(self.ha.all_items[self.ENT]), n + 1, "posto de volta, para amanhã")
        self.ha.all_items[self.ENT].pop()
        self.bread["status"] = "needs_action"
        S.sync_list()
        self.assertEqual(self.item_list()["Pão francês"]["compras"], [d(3), d(2), d(1), today])

    def test_as_duas_listas_ficam_iguais(self):
        """O Comprei do EconomIA conclui o item no HA; o Tirar da lista tira de lá; o que é apagado no HA sai da Minha lista (vai para o histórico,
        com as compras); se quase tudo some de uma vez, é o HA que falhou: nada sai."""
        S, today = self.S, self.S.today_br()
        self.config(sync=self.sync(), lista=[{"produto": "Leite", "compras": []}])
        S.sync_list()  # a primeira volta: o Pão francês chega
        self.assertIn("Pão francês", self.item_list())
        # Comprei no EconomIA -> concluído no HA
        cfg = S.load_config()
        next(i for i in cfg["lista"] if i["produto"] == "Pão francês")["compras"].append(today)
        S.write_config(cfg)
        S.sync_list()
        self.assertIn(("Pão francês", "completed"), self.in_ha(), "Comprei hoje conclui no HA")
        n = len(self.ha.requests_of("/services/todo/update_item"))
        S.sync_list()
        self.assertEqual(len(self.ha.requests_of("/services/todo/update_item")), n, "uma vez só")
        # um item novo no painel vai para o HA; tirar da lista tira de lá
        cfg = S.load_config()
        cfg["lista"].append({"produto": "Detergente", "compras": []})
        S.write_config(cfg)
        S.sync_list()
        self.assertIn(("Detergente", "needs_action"), self.in_ha())
        cfg = S.load_config()
        cfg["lista"] = [i for i in cfg["lista"] if i["produto"] != "Detergente"]
        S.write_config(cfg)
        S.sync_list()
        self.assertNotIn("Detergente", [x for x, _ in self.in_ha()], "tirado da Minha lista, tirado do HA")
        # apagado no HA -> sai da Minha lista, para o histórico
        self.ha.item(self.ENT, "Manteiga")
        S.sync_list()
        self.assertIn("Manteiga", self.item_list())
        self.ha.all_items[self.ENT] = [i for i in self.ha.all_items[self.ENT] if i["summary"] != "Manteiga"]
        S.sync_list()
        self.assertNotIn("Manteiga", self.item_list(), "apagado no HA: sai da Minha lista")
        self.assertIn("Manteiga", [h["produto"] for h in S.load_config().get("historico") or []], "e fica no histórico")
        self.assertEqual(S.JOURNAL[-1]["tipo"], "saiu")

    def test_comecar_do_zero_tira_da_lista_do_ha(self):
        """O que o app pôs na lista do HA sai de lá na sincronização logo depois do Começar do zero; o que já estava concluído lá fica; restaurar a
        versão põe de volta."""
        S = self.S
        self.config(sync=self.sync(), lista=[{"produto": "Leite", "compras": []}])
        S.sync_list()  # o Pão francês chega do HA
        cfg = S.load_config()
        cfg["lista"].append({"produto": "Detergente", "compras": []})
        S.write_config(cfg)
        S.sync_list()
        self.assertIn(("Detergente", "needs_action"), self.in_ha())
        new_item = S.reset()
        self.assertTrue(S.sync_enabled(new_item), "a ligação com a lista do HA é uma configuração: fica")
        S.sync_list()
        self.assertEqual(self.in_ha(), [("Leite", "completed")], "o Pão francês e o Detergente saem da lista do HA; o concluído fica")
        self.assertEqual(S.load_config().get("lista") or [], [], "e nada volta para a Minha lista")
        v = next(x for x in S.list_versions() if x["motivo"] == "antes de começar do zero")
        S.restore_version(v["nome"])
        S.sync_list()
        pending_items = sorted(x for x, st in self.in_ha() if st == "needs_action")
        self.assertIn("Pão francês", pending_items, "restaurar põe de volta na lista do HA")
        self.assertIn("Detergente", pending_items)
        self.assertEqual(sorted(self.item_list()), ["Detergente", "Leite", "Pão francês"], "e a Minha lista restaurada não perde os itens que o app tirou de lá")

    def test_o_ha_que_some_de_repente_nao_apaga_a_lista(self):
        S = self.S
        for n in ("Arroz", "Feijão", "Café", "Açúcar", "Sal"):
            self.ha.item(self.ENT, n)
        self.config(sync=self.sync(), lista=[])
        S.sync_list()
        self.assertEqual(len(self.item_list()), 6)
        self.ha.all_items[self.ENT] = [i for i in self.ha.all_items[self.ENT] if i["status"] == "completed"]  # o HA devolveu quase nada
        S.sync_list()
        self.assertEqual(len(self.item_list()), 6, "nada sai: fica para a próxima volta")

    def test_o_correria_sincroniza_na_hora(self):
        S = self.S
        self.config(sync=self.sync(), lista=[], correria=True)
        S.sync_list()
        done_list = []
        from unittest import mock
        with mock.patch.object(S, "_sync_soon", lambda: done_list.append(1) or S._sync()):
            t = S.use_tool("por_na_lista", {"produto": "Café 500 g"}, "WhatsApp")
        self.assertTrue(t.endswith("A lista do Home Assistant acompanha."), t)
        self.assertEqual(len(done_list), 1)
        self.assertIn(("Café 500 g", "needs_action"), self.in_ha(), "já está na lista do HA")
        self.config(sync={"ativo": False}, lista=[], correria=True)
        self.assertNotIn("Home Assistant", S.use_tool("por_na_lista", {"produto": "Pão"}, "WhatsApp"))

    def test_opcoes_desligadas(self):
        S, ha = self.S, self.ha
        self.config(sync=self.sync(enviar_novos=False, enviar_acabando=False), lista=[])
        S.sync_list()
        cfg = S.load_config()
        cfg["lista"].append({"produto": "Detergente"})
        S.write_config(cfg)
        S.sync_list()
        self.assertNotIn("Detergente", [i["summary"] for i in ha.all_items[self.ENT]])
        self.assertFalse(ha.requests_of("/services/todo/add_item"))
        for sync in ({"ativo": False, "entidade": self.ENT}, {"ativo": True, "entidade": "sensor.x"}, None):
            self.config(sync=sync)
            n = len(ha.requests)
            S.sync_list()
            self.assertEqual(len(ha.requests), n, f"{sync}: não fala com o HA")

    def _with_banana(self, **item):
        """A Banana criada na lista do Home Assistant e já na Minha lista, com estes campos; devolve o item de lá."""
        S = self.S
        self.config(sync=self.sync(), lista=[], listas=[{"id": "sem", "nome": "Semanal", "comprados": ["banana", "leite"]}])
        la = self.ha.item(self.ENT, "Banana")
        S.sync_list()
        cfg = S.load_config()
        next(i for i in cfg["lista"] if i["produto"] == "Banana").update(item)
        S.write_config(cfg)
        return la

    def test_renomear_no_home_assistant_troca_o_nome_aqui(self):
        """«Banana» virou «Banana prata» na lista do Home Assistant: é o mesmo item (o uid). Antes ficavam os dois na Minha lista, e o Comprei de lá
        valia só para o novo."""
        S, today = self.S, self.S.today_br()
        la = self._with_banana(qtd=3, listas=["sem"], compras=["2026-01-10"], ean="7891000000000", similares=True, escolha={"rede": "sol"})
        page = S.load_config()  # aberta desde antes
        la["summary"] = "Banana prata"
        S.sync_list()
        item_list = self.item_list()
        self.assertNotIn("Banana", item_list)
        self.assertEqual(item_list["Banana prata"], {"produto": "Banana prata", "compras": ["2026-01-10"], "origem": "ha", "qtd": 3, "listas": ["sem"]},
                         "o mesmo item, com as compras, a quantidade e a lista; a loja escolhida e o código eram do outro nome")
        self.assertEqual(S.load_config()["listas"][0]["comprados"], ["banana prata", "leite"])
        self.assertFalse(S.load_config().get("historico"), "não é um item que saiu")
        self.assertEqual([x for x in self.in_ha() if "Banana" in x[0]], [("Banana prata", "needs_action")], "lá, um só")
        self.assertEqual((S.JOURNAL[-1]["tipo"], S.JOURNAL[-1]["produto"], S.JOURNAL[-1]["para"]), ("nome", "Banana", "Banana prata"))
        # a página que estava aberta junta a troca ao gravar
        for d in [x for x in S.JOURNAL if x["rev"] > page["rev"]]:
            S.apply_daily(page, d)
        self.assertEqual([i["produto"] for i in page["lista"] if "Banana" in i["produto"]], ["Banana prata"])
        # concluída lá, é a compra dela
        la["status"] = "completed"
        S.sync_list()
        self.assertEqual(self.item_list()["Banana prata"]["compras"], ["2026-01-10", today])
        n = len(self.ha.requests_of("/services/todo/"))
        S.sync_list()
        self.assertEqual(len(self.ha.requests_of("/services/todo/")) - n, 1, "depois, nada a mandar: só a leitura")

    def test_renomear_e_concluir_na_mesma_volta(self):
        S, today = self.S, self.S.today_br()
        la = self._with_banana()
        la.update(summary="Banana prata", status="completed")
        S.sync_list()
        self.assertEqual([(n, i["compras"]) for n, i in self.item_list().items() if "Banana" in n], [("Banana prata", [today])])

    def test_renomear_leva_as_compras_do_nome_novo(self):
        """O nome novo já tinha compras no histórico: elas sumiam."""
        S = self.S
        cfg = {"lista": [{"produto": "Banana", "compras": ["2026-01-10"]}], "historico": [{"produto": "Banana Prata", "compras": ["2025-12-01", "2026-01-10", "torta"]}, "x"]}
        self.assertEqual(S.rename_item(cfg, "Banana", "Banana prata")["compras"], ["2025-12-01", "2026-01-10"])
        self.assertEqual(cfg["historico"], ["x"])

    def test_renomear_para_um_nome_que_ja_esta_na_lista(self):
        """O nome novo já é de outro item: o de antes sai da Minha lista, para o histórico, e fica um só. Apagar um dos dois
        repetidos lá não tira o que sobrou."""
        S = self.S
        la = self._with_banana(compras=["2026-01-10"])
        self.ha.item(self.ENT, "Maçã")
        S.sync_list()
        la["summary"] = "Maçã"
        S.sync_list()
        self.assertEqual(sorted(n for n in self.item_list() if n in ("Banana", "Maçã")), ["Maçã"])
        self.assertEqual([(h["produto"], h["compras"]) for h in S.load_config()["historico"]], [("Banana", ["2026-01-10"])])
        self.ha.all_items[self.ENT] = [i for i in self.ha.all_items[self.ENT] if i is not la]
        S.sync_list()
        self.assertIn("Maçã", self.item_list(), "a outra Maçã continua lá")
        self.assertIn(("Maçã", "needs_action"), self.in_ha())

    def test_renomear_um_que_ja_saiu_daqui(self):
        S = self.S
        la = self._with_banana()
        cfg = S.load_config()
        cfg["lista"] = [i for i in cfg["lista"] if i["produto"] != "Banana"]
        S.write_config(cfg)
        la["summary"] = "Banana prata"
        S.sync_list()
        self.assertIn("Banana prata", self.item_list(), "entra como um item novo de lá")
        self.assertIn(("Banana prata", "needs_action"), self.in_ha())
        self.assertIsNone(S.rename_item(S.load_config(), "Não existe", "Outro"))

    def test_o_repetido_ja_concluido_nao_muda_o_que_esta_a_fazer(self):
        """O mesmo nome duas vezes na lista de lá, um concluído há tempos: renomear o antigo não mexe no que está a fazer."""
        S = self.S
        stale = self.ha.item(self.ENT, "Banana", "completed")
        self._with_banana()
        stale["summary"] = "Banana da terra"
        S.sync_list()
        self.assertEqual([n for n in self.item_list() if "Banana" in n], ["Banana"])

    def test_nome_so_com_emoji(self):
        """Um emoji sozinho é um nome: entra, e dois diferentes são dois itens."""
        S, today = self.S, self.S.today_br()
        self.config(sync=self.sync(), lista=[])
        a = self.ha.item(self.ENT, "🍌")
        self.ha.item(self.ENT, "🍎")
        S.sync_list()
        self.assertEqual([n for n in self.item_list() if n in ("🍌", "🍎")], ["🍌", "🍎"])
        a["status"] = "completed"
        S.sync_list()
        self.assertEqual([self.item_list()[n]["compras"] for n in ("🍌", "🍎")], [[today], []])

    def test_a_frase_da_lista_so_quando_a_lista_muda(self):
        """«A lista do Home Assistant acompanha.» vinha também ao guardar um cupom ou deixar uma loja."""
        S = self.S
        self.config(sync=self.sync(), lista=[{"produto": "Leite", "compras": []}], correria=True)
        S.sync_list()
        from unittest import mock
        done_list = []
        with mock.patch.object(S, "_sync_soon", lambda: done_list.append(1)):
            uses = lambda n, **a: S.use_tool(n, a, "WhatsApp")  # noqa: E731
            for t in (uses("nunca_mostrar", palavra="cigarro"), uses("mudar_item", produto="Leite", quantidade=3), uses("mudar_opcoes", raio_km=3),
                      uses("repor", item="Leite", a_cada=30), uses("comprei", produto="Leite", data="2026-01-10")):
                self.assertNotIn("Home Assistant acompanha", t)
            self.assertEqual(done_list, [], "nada muda lá")
            for t in (uses("comprei", produto="Leite"), uses("tirar_da_lista", produto="Leite"), uses("por_na_lista", produto="Café 500 g")):
                self.assertTrue(t.endswith("A lista do Home Assistant acompanha."), t)
        self.assertEqual(len(done_list), 3)

    def test_trocar_de_lista_comeca_de_novo(self):
        S, ha = self.S, self.ha
        self.config(sync=self.sync(), lista=[])
        S.sync_list()
        ha.item("todo.casa", "Vassoura")
        self.config(sync=self.sync(entidade="todo.casa"), lista=self.S.load_config()["lista"])
        S.sync_list()
        self.assertIn("Vassoura", self.item_list())
        self.assertEqual(S.read_json(S.SYNC_FILE)["entidade"], "todo.casa")

    def test_diario(self):
        S = self.S
        cfg = {"lista": [{"produto": "Leite", "compras": ["2026-10-01"]}]}
        S.apply_daily(cfg, {"tipo": "novo", "produto": "Pão francês"})
        S.apply_daily(cfg, {"tipo": "compra", "produto": "leite", "data": "2026-11-02"})
        S.apply_daily(cfg, {"tipo": "compra", "produto": "Leite", "data": "2026-11-02"})
        S.apply_daily(cfg, {"tipo": "compra", "produto": "Ovos", "data": "2026-11-02"})
        self.assertEqual(cfg["lista"], [{"produto": "Leite", "compras": ["2026-10-01", "2026-11-02"]},
                                        {"produto": "Pão francês", "compras": [], "origem": "ha"},
                                        {"produto": "Ovos", "compras": ["2026-11-02"], "origem": "ha"}])
        empty = {}
        S.apply_daily(empty, {"tipo": "novo", "produto": "Sal"})
        self.assertEqual(empty, {"lista": [{"produto": "Sal", "compras": [], "origem": "ha"}]})

    def test_laco_de_cada_minuto(self):
        S = self.S

        class Stop(Exception):
            pass

        def to(_):
            raise Stop
        S.time = clock(S.time, sleep=to)
        self.config(sync=self.sync(), lista=[], sensores=True)
        with self.assertRaises(Stop):
            S.sync_loop()
        self.assertIn("Pão francês", self.item_list())
        self.assertIsNone(S.SYNC["erro"])
        self.assertIn("sensor.economia_ia_hoje", self.ha.states, "na virada do dia o sensor é publicado")
        S.items_ha = lambda e: [None]
        with self.assertRaises(Stop):
            S.sync_loop()
        self.assertEqual(S.SYNC["erro"], "Não consegui sincronizar agora. O EconomIA tenta de novo em um minuto.")
        S.HA_API = "http://127.0.0.1:9/api"
        S.items_ha = lambda e: S.ha_api("POST", "/services/todo/get_items", {})
        with self.assertRaises(Stop):
            S.sync_loop()
        self.assertEqual(S.SYNC["erro"], "O Home Assistant não respondeu. Espere um pouco e tente de novo.")
        outside = [m for m in self.log if m.startswith("Home Assistant: POST /services/todo/get_items")]
        with self.assertRaises(Stop):
            S.sync_loop()
        self.assertEqual((len(outside), [m for m in self.log if m.startswith("Home Assistant: POST /services/todo/get_items")]), (1, outside),
                         "1.144.0: o motivo no Registro uma vez, não a cada minuto")

    def test_duas_sincronizacoes_ao_mesmo_tempo_nao_duplicam(self):
        """A revisão: a volta de cada minuto, a do CorrerIA e a da tela podiam rodar juntas; as duas liam o mesmo estado e
        mandavam o mesmo item novo ao HA (duplicado lá, e o uid de um deles perdido). Agora uma espera a outra."""
        import threading
        S = self.S
        self.config(sync=self.sync(), lista=[{"produto": "Leite", "compras": []}])
        S.sync_list()  # a primeira volta
        cfg = S.load_config()
        cfg["lista"].append({"produto": "Ovos", "compras": []})
        S.write_config(cfg)
        inside, release, laps = threading.Event(), threading.Event(), []
        real = S.items_ha

        def slowly(ent):
            laps.append(ent)
            if len(laps) == 1:
                inside.set()
                release.wait(10)
            return real(ent)
        S.items_ha = slowly
        t1 = threading.Thread(target=S.sync_list)
        t1.start()
        self.assertTrue(inside.wait(10))
        t2 = threading.Thread(target=S.sync_list)
        t2.start()
        t2.join(0.5)
        self.assertTrue(t2.is_alive(), "a segunda espera a primeira terminar")
        release.set()
        t1.join(10)
        t2.join(10)
        self.assertEqual([x for x, _ in self.in_ha()].count("Ovos"), 1, "o Ovos vai uma vez só")

    def test_home_assistant_recusa(self):
        S, ha = self.S, self.ha
        ha.token = "outra-chave"
        self.config(sync=self.sync())
        with self.assertRaisesRegex(S.SearchError, r"^O Home Assistant recusou o pedido. Tente de novo.$"):
            S.sync_list()


class SyncBorders(SyncBase):
    """Nomes curtos demais, item concluído no HA que ninguém tinha na lista, e itens estranhos na lista do painel."""

    def test_nome_curto_e_concluido_fora_da_lista(self):
        S, ha = self.S, self.ha
        today = S.today_br()
        ha.item(self.ENT, "x")
        ha.item(self.ENT, "  ")
        soap = ha.item(self.ENT, "Sabão em pó", "needs_action")
        self.config(sync=self.sync(), lista=[])
        S.sync_list()
        self.assertNotIn("x", self.item_list(), "nome de uma letra fica de fora")
        cfg = S.load_config()
        cfg["lista"] = [i for i in cfg["lista"] if i["produto"] != "Sabão em pó"]  # tirado do painel
        S.write_config(cfg)
        soap["status"] = "completed"
        S.sync_list()
        self.assertEqual(self.item_list()["Sabão em pó"], {"produto": "Sabão em pó", "compras": [today], "origem": "ha"},
                         "concluído no HA sem estar na lista: volta, com a compra de hoje")

    def test_itens_estranhos_na_lista_do_painel(self):
        S = self.S
        self.config(sync=self.sync(), lista=["Café solto", {"produto": ""}])
        S.sync_list()
        self.config(sync=self.sync(), lista=["Café solto", {"produto": ""}, {"produto": "Detergente", "compras": []}])
        S.sync_list()
        self.assertIn(("Detergente", "needs_action"), self.in_ha())
        self.assertNotIn("", [s for s, _ in self.in_ha()])


class SyncRestock(SyncBase):
    """Concluir um item na lista do Home Assistant é o Comprei hoje da tela: a Reposição dele recomeça de hoje e o InventarIA fica sabendo. Reabrir
    no mesmo dia desfaz. Antes, só a compra entrava, e o item seguia na hora de repor."""
    TODAY = "2026-11-02"

    def setUp(self):
        super().setUp()
        S = self.S
        S.today_br = lambda: self.TODAY
        self.inv = InventariaFalso([{"id": "con-001", "nome": "Creme de mãos", "duracao_dias": 180, "dura_ate": "2026-11-05"}])
        self.inv.turns_on(S)
        self.addCleanup(self.inv.closes)
        self.cream = self.ha.item(self.ENT, "Creme de mãos Lume 50 g")
        self.config(sync=self.sync(), repor={"inventario": True}, lista=[{"produto": "Creme de mãos Lume 50 g", "compras": []}, {"produto": "Pão francês", "compras": []}],
                    reposicao=[{"id": "r1", "nome": "Creme de mãos", "cada": 6, "unidade": "mes", "desde": "2026-05-05", "origem": "inventario"},
                               {"id": "r2", "nome": "Pão francês", "cada": 3, "unidade": "dia", "desde": "2026-10-29"}])
        S.sync_list()

    def passes(self, item=None, situation=None):
        if item:
            item["status"] = situation
        self.S.sync_list()

    def since(self, cfg=None):
        return {r["nome"]: r["desde"] for r in (cfg or self.S.load_config())["reposicao"]}

    def purchases(self, name="Creme de mãos Lume 50 g"):
        return self.item_list()[name]["compras"]

    def ao_inventaria(self):
        return [(p["caminho"].rsplit("/", 1)[1], p["corpo"]) for p in self.inv.requests]

    def test_concluir_recomeca_e_avisa_e_reabrir_desfaz(self):
        S = self.S
        before, bought = {"Creme de mãos": "2026-05-05", "Pão francês": "2026-10-29"}, {"Creme de mãos": self.TODAY, "Pão francês": "2026-10-29"}
        notice, back = ("comprado", {"nome": "Creme de mãos"}), ("desfazer", {"nome": "Creme de mãos", "dura_ate": "2026-11-05"})
        page = json.loads(json.dumps(S.load_config()))
        self.passes(self.cream, "completed")
        self.assertEqual((self.purchases(), self.since(), self.ao_inventaria()), ([self.TODAY], bought, [notice]))
        self.assertEqual(self.inv.requests[-1]["chave"], "Bearer chave-do-inventaria")
        S.apply_daily(page, S.JOURNAL[-1])
        self.assertEqual((page["lista"][0]["compras"], self.since(page)), ([self.TODAY], bought), "a página com a revisão velha junta")
        self.passes()
        self.assertEqual(self.ao_inventaria(), [notice], "uma vez só")
        self.passes(self.cream, "needs_action")
        self.assertEqual((self.purchases(), self.since(), self.ao_inventaria()), ([], before, [notice, back]))
        S.apply_daily(page, S.JOURNAL[-1])
        self.assertEqual((page["lista"][0]["compras"], self.since(page)), ([], before))
        self.passes()
        self.assertEqual((self.purchases(), self.since(), len(self.inv.requests)), ([], before, 2), "e fica assim")
        self.passes(self.cream, "completed")
        self.assertEqual((self.purchases(), self.since(), self.ao_inventaria()[2:]), ([self.TODAY], bought, [notice]), "concluído outra vez: conta")

    def test_o_inventaria_so_quando_ha_uma_compra_nova(self):
        """Ele responde em até 6 s por endereço: só é chamado quando há o que dizer, e fora da cfg_lock (o Salvar da tela esperava)."""
        S, times = self.S, []
        for name in ("consumiveis_inventaria", "inventaria_comprado", "inventaria_desfazer"):
            def does(*a, _name=name, _src=getattr(S, name)):
                times.append((_name, S.cfg_lock.locked()))
                return _src(*a)
            setattr(S, name, does)
        self.passes()
        self.assertEqual(times, [])
        self.passes(self.cream, "completed")
        self.passes(self.cream, "needs_action")
        self.assertEqual(times, [("consumiveis_inventaria", False), ("inventaria_comprado", False), ("inventaria_desfazer", False)])
        del times[:]
        # o Comprei daqui já avisou: o item que o app conclui lá não avisa outra vez
        cfg = S.load_config()
        cfg["lista"][0]["compras"].append(self.TODAY)
        S.write_config(cfg)
        self.passes()
        self.assertEqual(self.cream["status"], "completed")
        self.passes()
        # desligado em Opções › Reposição, só a Reposição daqui
        self.config(**dict(S.load_config(), repor={"inventario": False}))
        self.passes(self.bread, "completed")
        self.assertEqual((times, self.since()["Pão francês"]), ([], self.TODAY))

    def test_reabrir_noutro_dia_nao_desfaz(self):
        self.passes(self.cream, "completed")
        day, self.S.today_br = self.TODAY, lambda: "2026-11-03"
        self.passes(self.cream, "needs_action")
        self.assertEqual((self.purchases(), self.since()["Creme de mãos"], len(self.inv.requests)), ([day], day, 1), "é para comprar outra vez")

    def test_o_que_a_pessoa_mudou_depois_fica(self):
        S = self.S
        for mud, stays in ((dict(desde="2026-11-01"), "2026-11-01"), (dict(cada=2), "2026-05-05")):
            self.passes(self.cream, "completed")
            cfg = S.load_config()
            cfg["reposicao"][0].update(mud)
            S.write_config(cfg)
            self.passes(self.cream, "needs_action")
            self.assertEqual((self.purchases(), self.since()["Creme de mãos"]), ([], stays), mud)
            cfg = S.load_config()
            cfg["reposicao"][0]["desde"] = "2026-05-05"
            S.write_config(cfg)
        self.assertEqual(S.load_config()["reposicao"][0]["cada"], 2, "o intervalo novo fica")
        # tirado da Reposição no meio
        self.passes(self.cream, "completed")
        self.config(**dict(S.load_config(), reposicao=[]))
        self.passes(self.cream, "needs_action")
        self.assertEqual((self.purchases(), S.load_config()["reposicao"], S.SYNC["erro"]), ([], [], None))

    def test_dois_itens_com_a_mesma_reposicao(self):
        """O Leite integral e o Leite desnatado concluídos no mesmo dia, com um Leite só na Reposição: reabrir um não desfaz o outro."""
        S, before = self.S, "2026-10-01"
        self.inv.consumables = [{"nome": "Leite", "duracao_dias": 5, "dura_ate": "2026-10-06"}]
        milks = [self.ha.item(self.ENT, "Leite integral"), self.ha.item(self.ENT, "Leite desnatado")]
        self.config(**dict(S.load_config(), reposicao=[{"id": "r3", "nome": "Leite", "cada": 5, "unidade": "dia", "desde": before}]))
        self.passes()
        for first, second in (milks, milks[::-1]):
            del self.inv.requests[:]
            milks[0]["status"] = "completed"
            self.passes(milks[1], "completed")
            self.assertEqual((self.since(), self.ao_inventaria()), ({"Leite": self.TODAY}, [("comprado", {"nome": "Leite"})]))
            self.passes(first, "needs_action")
            self.assertEqual((self.since(), len(self.inv.requests)), ({"Leite": self.TODAY}, 1), "o outro continua comprado")
            self.passes(second, "needs_action")
            self.assertEqual((self.since(), self.ao_inventaria()[1:]), ({"Leite": before}, [("desfazer", {"nome": "Leite", "dura_ate": "2026-10-06"})]))

    def test_sem_duracao_a_validade_volta(self):
        """Lá, a compra tira a validade da embalagem antiga: o Desfazer vai também com o Dura até vazio."""
        S = self.S
        self.inv.consumables = [{"nome": "Creme de mãos"}]
        self.passes(self.cream, "completed")
        self.passes(self.cream, "needs_action")
        back = ("desfazer", {"nome": "Creme de mãos", "dura_ate": ""})
        self.assertEqual((self.purchases(), self.ao_inventaria(), S.SYNC["erro"]), ([], [("comprado", {"nome": "Creme de mãos"}), back], None))
        # o de antes recusa o vazio, e o de agora diz que não havia nada para devolver: nenhum dos dois é «não respondeu»
        for status, response in ((400, None), (409, None), (200, {"ok": False, "aviso": "Ficou como estava."})):
            del self.inv.requests[:]
            self.inv.status, self.inv.response = status, response
            self.assertEqual((S.inventaria_desfazer("Creme de mãos", ""), len(self.inv.requests)), ({"ok": False, "aviso": ""}, 1), status)

    def test_o_arquivo_da_1_152_0(self):
        """A 1.152.0 guardava só o dia: o item concluído antes de atualizar e reaberto depois desfaz a compra, como antes."""
        S = self.S
        self.passes(self.cream, "completed")
        state = S.read_json(S.SYNC_FILE, {})
        state["de_la"] = {k: self.TODAY for k in state["de_la"]}
        S.write_json(S.SYNC_FILE, state)
        self.passes()
        self.assertEqual(S.read_json(S.SYNC_FILE, {})["de_la"], state["de_la"])
        self.passes(self.cream, "needs_action")
        self.assertEqual((self.purchases(), len(self.inv.requests), S.SYNC["erro"]), ([], 1, None))

    def test_o_inventaria_que_nao_responde(self):
        S = self.S
        with unittest.mock.patch.object(S, "consumiveis_inventaria", return_value={"itens": [], "aviso": "O InventarIA não respondeu."}):
            self.passes(self.cream, "completed")
        self.assertEqual((self.purchases(), self.since()["Creme de mãos"], self.inv.requests), ([self.TODAY], self.TODAY, []))
        self.passes(self.cream, "needs_action")
        self.passes(self.cream, "completed")
        self.inv.status = 404  # o InventarIA sem a rota de desfazer
        self.passes(self.cream, "needs_action")
        self.assertEqual((self.purchases(), self.since()["Creme de mãos"], S.SYNC["erro"]), ([], "2026-05-05", None))

    def test_o_home_assistant_que_para_no_meio(self):
        """A compra já entrou aqui, e o Home Assistant para antes de receber o item novo do painel: reabrir continua desfazendo."""
        S, correct = self.S, self.S.ha_api

        def to(method, full_path, body=None, **kw):
            if full_path.endswith("/add_item"):
                raise S.SearchError(S.HA_MUTE)
            return correct(method, full_path, body, **kw)
        cfg = S.load_config()
        cfg["lista"].append({"produto": "Detergente", "compras": []})
        S.write_config(cfg)
        self.cream["status"] = "completed"
        with unittest.mock.patch.object(S, "ha_api", side_effect=to), self.assertRaises(S.SearchError):
            S.sync_list()
        self.assertEqual((self.purchases(), self.since()["Creme de mãos"], len(self.inv.requests)), ([self.TODAY], self.TODAY, 1))
        self.passes(self.cream, "needs_action")
        self.assertEqual((self.purchases(), self.since()["Creme de mãos"], len(self.inv.requests)), ([], "2026-05-05", 2))
        self.assertIn(("Detergente", "needs_action"), self.in_ha(), "e o item novo vai na volta seguinte")

    def test_reaberto_com_outro_nome(self):
        self.passes(self.bread, "completed")
        self.bread["summary"] = "Pão francês fresco"
        self.passes()
        self.passes(self.bread, "needs_action")
        self.assertEqual((self.purchases("Pão francês fresco"), self.since()["Pão francês"]), ([], "2026-10-29"))
