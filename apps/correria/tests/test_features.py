"""CorrerIA: o `recursos` do correria.json de cada app ({id: true|false}; sem o mapa ou sem a chave, ligado). O que está desligado num app some daqui
também: as ferramentas (a rede de segurança: o app já tira da lista dele), as etapas das rondas, os quadros prontos e o placar. Sem a IA do
CorrerIA, o áudio e o arquivo do WhatsApp não vão para a IA; as ferramentas daqui (as Rondas, os Quadros, a Memória da IA) só aparecem com a chave
delas ligada. Apps de mentira."""
import shutil
import unittest
from types import SimpleNamespace
import unittest.mock as mock

from tests.base import FakeApp, temp_folder, free_port
from tests.test_rounds import Base, S, tool_def
from integrations import apps as A
from ai import tools_correria as F
from services import rounds


def list_with(**features):
    return [{"app": app, "recursos": r} for app, r in features.items()]


class TestAppFeatures(unittest.TestCase):
    def test_o_mapa_limpo_e_o_que_vale_sem_ele(self):
        self.assertEqual(A.features_of({"recursos": {"jogos": False, "livros": True, "Ruim": False, "x-y": True, "ia": "não", 3: True}}),
                         {"jogos": False, "livros": True})
        self.assertEqual(A.features_of({"recursos": ["jogos"]}), {})
        self.assertEqual(A.features_of({}), {})
        self.assertEqual(len(A.features_of({"recursos": {f"r{i}": True for i in range(60)}})), A.MAX_RESOURCES)
        item_list = list_with(odisseia={"jogos": False, "livros": True}, gerencia={})
        self.assertIs(A.feature(item_list, "odisseia.jogos"), False)
        self.assertIs(A.feature(item_list, "odisseia.livros"), True)
        self.assertIsNone(A.feature(item_list, "odisseia.filmes"), "sem a chave: o app não disse")
        self.assertIsNone(A.feature(item_list, "gerencia.horas"), "sem o mapa: o app de antes")
        self.assertIsNone(A.feature(item_list, "economia.online"), "o app fora da lista")
        self.assertFalse(A.feature_enabled(item_list, "odisseia.jogos"))
        for key in ("odisseia.livros", "odisseia.filmes", "gerencia.horas", "economia.online", "", None):
            self.assertTrue(A.feature_enabled(item_list, key), key)

    def test_a_lista_dos_apps_le_o_mapa(self):
        share = temp_folder(self)
        a = FakeApp("OdisseIA")
        self.addCleanup(a.close)
        a.publish(share, "odisseia", features={"jogos": False, "livros": True, "Errado": 1})
        b = FakeApp("GerencIA")
        self.addCleanup(b.close)
        b.publish(share, "gerencia")
        by_app = {x["app"]: x for x in A.Apps(share, print, cache=0).item_list()}
        self.assertEqual(by_app["odisseia"]["recursos"], {"jogos": False, "livros": True})
        self.assertEqual(by_app["gerencia"]["recursos"], {}, "o app de antes, sem o mapa: tudo ligado")


class TestFeatureTools(unittest.TestCase):
    def setUp(self):
        self.share = temp_folder(self)
        self.f = F.Tools(A.Apps(self.share, print, cache=0), print)

    def publish(self, app, name, names, features=None, route=None, extra=None):
        a = FakeApp(name, tools=[dict(tool_def(n), **(extra or {}).get(n, {})) for n in names])
        self.addCleanup(a.close)
        a.publish(self.share, app, route=route, features=features)
        self.f.apps._tool_def.clear()
        return a

    def ids(self):
        return [x["id"] for x in self.f.every_one()]

    def test_a_ferramenta_do_recurso_desligado_sai_da_lista(self):
        names = ["agenda", "placar", "recompensas", "dar_pontos", "definir_premio", "premio_entregue", "feriados", "ferias", "ler_arquivo"]
        self.publish("cronologia", "CronologIA", names)
        self.assertEqual(self.ids(), [f"cronologia_{n}" for n in names], "sem o mapa: tudo")
        self.publish("cronologia", "CronologIA", names, features={"recompensas": False, "feriados": True})
        self.assertEqual(self.ids(), ["cronologia_agenda", "cronologia_recompensas", "cronologia_feriados", "cronologia_ferias", "cronologia_ler_arquivo"],
                         "a recompensas fica: é ela que liga o placar de novo")
        self.publish("cronologia", "CronologIA", names, features={"recompensas": True, "feriados": False, "ia": False})
        self.assertEqual(self.ids(), ["cronologia_agenda", "cronologia_placar", "cronologia_recompensas", "cronologia_dar_pontos", "cronologia_definir_premio",
                                      "cronologia_premio_entregue", "cronologia_ferias"],
                         "o ia desligado tira o ler_arquivo (a IA do app); as férias não são os feriados")

    def test_o_que_o_app_faz_com_o_recurso_desligado_fica(self):
        """O CorrerIA escondia mais do que o próprio app esconde: o que o app oferece e faz, a IA e as rondas veem."""
        for app, name, names, features, they_leave in (
                ("economia", "EconomIA", ["buscar_agora", "promocoes", "repor", "repor_dias", "reposicao", "reposto", "tirar_da_reposicao", "combustivel"],
                 {"online": False, "repor": False}, []),
                ("economia", "EconomIA", ["buscar_agora", "combustivel"], {"postos": False}, ["combustivel"]),
                ("gerencia", "GerencIA", ["resumo", "faturas_do_email", "lancar_fatura_do_email", "ignorar_fatura_do_email", "regra_remetente"],
                 {"email": False}, ["regra_remetente"]),
                ("resolvia", "ResolvIA", ["tarefas", "por_pessoa", "pontos"], {"responsaveis": False, "pontos": False}, ["pontos"])):
            with self.subTest(app, recursos=features):
                shutil.rmtree(self.share)
                self.publish(app, name, names, features=features)
                self.assertEqual(self.ids(), [f"{app}_{n}" for n in names if n not in they_leave])

    def test_1_121_1_o_inventaria_como_ele_diz(self):
        """A tabela com os nomes do ONLY_WITH do InventarIA
        1.179.5. O Valor de hoje desligado não tira nada; os Consumíveis desligados tiram o avaliar e os pareceres."""
        names = ["buscar_itens", "avaliar", "pareceres", "avaliar_varios", "comprei", "fipe", "novo_comodo", "apps_computador", "buscar_recursos"]
        self.publish("inventario", "InventarIA", names, features={"valor_hoje": False})
        self.assertEqual(self.ids(), [f"inventario_{n}" for n in names])
        self.publish("inventario", "InventarIA", names, features={"consumiveis": False, "bens": False, "areas": False, "novidades": False, "ia": False})
        self.assertEqual(self.ids(), ["inventario_buscar_itens"])

    def test_o_app_diz_o_recurso_na_ferramenta(self):
        self.publish("odisseia", "OdisseIA", ["buscar", "buscar_jogos", "buscar_livro"], features={"jogos": False, "livros": False},
                      extra={"buscar_jogos": {"so_com": "jogos"}, "buscar": {"so_com": "Inválido!"}})
        self.assertEqual(self.ids(), ["odisseia_buscar"], "o so_com do app (jogos) e o da tabela (buscar_livro: livros)")

    def test_o_perguntar_do_app_sem_a_ia_dele(self):
        self.publish("memoria", "MemorIA", [], route="/api/conversa")
        a = A.Apps(self.share, print, cache=0).item_list()[0]
        a["ferramentas"] = ""
        self.f = F.Tools(SimpleNamespace(item_list=lambda: [a], tools=lambda x: {"ferramentas": []}), print)
        self.assertEqual(self.ids(), ["memoria_perguntar"])
        a["recursos"] = {"ia": False}
        self.assertEqual(self.ids(), [], "a IA do MemorIA desligada: nada de perguntar a ela")

    def test_as_proprias_so_com_a_chave_ligada(self):
        self.publish("cronologia", "CronologIA", ["agenda"])
        key = {"on": False}
        d = lambda n: {"nome": n, "titulo": n, "descricao": n, "entrada": {"type": "object", "properties": {}}, "grava": False, "apaga": False}  # noqa: E731
        self.f.own = [(d("rondas"), lambda a, p: "as rondas", lambda: key["on"]), (d("opcoes"), lambda a, p: "as opções")]
        self.assertEqual(self.ids(), ["cronologia_agenda", "correria_opcoes"], "as Rondas desligadas: só as Opções (para ligar)")
        key["on"] = True
        self.assertEqual(self.ids(), ["cronologia_agenda", "correria_rondas", "correria_opcoes"])
        self.assertEqual(self.f.use(self.f.find("correria_rondas"), {}, None, "CorrerIA"), ("as rondas", False))
        self.assertEqual(self.f.use(self.f.find("correria_opcoes"), {}, None, "CorrerIA"), ("as opções", False))


class TestFeatureStages(unittest.TestCase):
    def test_vale_e_as_opcoes_de_antes(self):
        item_list = list_with(cronologia={"recompensas": False}, inventario={"consumiveis": False, "bens": True}, gerencia={"horas": True})
        self.assertFalse(rounds.is_valid("cronologia.recompensas", set(), item_list))
        self.assertTrue(rounds.is_valid("economia.online", set(), item_list), "o app sem dizer: vale")
        self.assertTrue(rounds.is_valid("", set(), item_list))
        self.assertTrue(rounds.is_valid("garantia", {"garantia"}, item_list), "o nome curto de antes")
        self.assertFalse(rounds.is_valid("garantia", set(), item_list))
        from_before = {"consumiveis", "consumiveis_por_comodo", "novidades", "garantia"}
        self.assertEqual(rounds.with_resources(from_before, item_list), {"novidades", "garantia", "bens", "horas"},
                         "o false do InventarIA tira os consumíveis (e por cômodo); o true põe os bens e as horas")
        self.assertEqual(rounds.with_resources(from_before, []), from_before, "os apps de antes, sem o mapa: como era")

    def test_as_etapas_do_placar_e_da_promocao(self):
        ids = ["cronologia_placar", "cronologia_definir_premio", "cronologia_premio_entregue", "economia_historico_precos",
               "economia_escolher_marca", "economia_lista", "economia_por_na_lista", "economia_reposicao", "economia_buscar_agora",
               "gerencia_beneficios", "gerencia_oportunidades", "resolvia_tarefas", "resolvia_por_pessoa"]
        item_list = list_with(cronologia={}, economia={}, gerencia={}, resolvia={})
        tool_ = SimpleNamespace(every_one=lambda: [{"id": i, "app": {"app": i.split("_")[0]}} for i in ids],
                                apps=SimpleNamespace(item_list=lambda: item_list), use=lambda *a, **k: ("", True))
        stages = lambda: {e["id"] for r in rounds.available(tool_) for e in r["etapas"]}  # noqa: E731
        with_ = stages()
        they_leave = ("placar", "premio", "premio_entregue", "beneficios", "milhas", "oportunidades", "assinaturas", "por_pessoa")
        of_economia = ("promocao", "sem_marca", "repor_14", "precos_hoje")
        for e in they_leave + of_economia:
            self.assertIn(e, with_)
        item_list[:] = list_with(cronologia={"recompensas": False}, economia={"online": False, "repor": False}, resolvia={"responsaveis": False},
                             gerencia={"beneficios": False, "oportunidades": False, "promocoes": False})
        without = stages()
        for e in they_leave:
            self.assertNotIn(e, without)
        for e in of_economia:  # O EconomIA faz a Reposição e os preços do bairro com as duas chaves desligadas
            self.assertIn(e, without)


class TestOnServer(Base):
    def setUp(self):
        super().setUp()
        self.addCleanup(S.APPS._tool_def.clear)

    def publish(self, app, name, item_list, responses, features=None):
        a = self.enable(app, name, item_list, responses)
        a.publish(S.SHARE_DIR, app, features=features)
        S.APPS.item_list(force=True)
        S.APPS._tool_def.clear()
        return a

    def test_os_quadros_prontos_e_o_placar(self):
        scoreboard = {"periodo": {"nome": "Esta semana"}, "pontos": {"Ana": 12, "Beto": 9}, "lider": "Ana", "premio": "Pizza"}
        self.publish("cronologia", "CronologIA", [tool_def("agora")], {"agora": {"linhas": [], "placar": scoreboard}})
        self.publish("odisseia", "OdisseIA", [tool_def("agora"), tool_def("buscar_jogos"), tool_def("buscar_livros")], {"agora": {"linhas": []}},
                      features={"jogos": False, "livros": True})
        with mock.patch.object(S, "TOKEN", "x"):
            m = {x["tipo"]: x for x in S.board_models()}
            self.assertEqual((m["quero_jogar"]["disponivel"], m["quero_jogar"]["porque"]), (False, "Desligado no OdisseIA."))
            self.assertEqual((m["quero_ler"]["disponivel"], m["quero_ler"]["porque"]), (True, ""))
            self.assertEqual((m["saldo"]["disponivel"], m["saldo"]["porque"]), (False, "Módulo desligado: o GerencIA sem o CorrerIA ligado."))
            self.assertIsNotNone(S.now_apps(None, scoreboard=True)[1], "as Recompensas ligadas: o placar")
            used_items = []
            with mock.patch.object(S.APPS, "use", lambda a, name, *x, **k: used_items.append(name) or "Jogo de Exemplo"):
                S._extras_cache.clear()
                self.assertEqual(S.extras_board(["quero_jogar", "quero_ler"]), {"odisseia:buscar_livros": "Jogo de Exemplo"})
                self.assertEqual(used_items, ["buscar"], "só o Quero ler: nada pergunta ao app sobre os jogos desligados")
                S._extras_cache.clear()
            free_list = S.models_text(S.load_config()["quadro"], {"odisseia", "cronologia"}, {t for t in S.ONLY_WITH if S.board_disabled(t)})
            self.assertIn("Quero ler", free_list)
            self.assertNotIn("Quero jogar", free_list, "a IA não oferece o quadro do que está desligado")
            # As promoções e os cupons do bairro vêm com o Online desligado; o Combustível é que precisa da chave dele
            self.publish("economia", "EconomIA", [tool_def("promocoes"), tool_def("cupons"), tool_def("combustivel")], {}, features={"online": False, "postos": False})
            m = {x["tipo"]: x for x in S.board_models()}
            self.assertEqual([(m[t]["disponivel"], m[t]["porque"]) for t in ("promocoes", "cupons", "combustivel")],
                             [(True, ""), (True, ""), (False, "Desligado no EconomIA.")])
            self.publish("cronologia", "CronologIA", [tool_def("agora")], {"agora": {"linhas": [], "placar": scoreboard}}, features={"recompensas": False})
            self.assertIsNone(S.now_apps(None, scoreboard=True)[1], "as Recompensas desligadas: sem placar")
            self.assertTrue(S.board_disabled("placar"))

    def test_a_lista_do_recurso_desligado_nao_vira_pagina(self):
        self.publish("odisseia", "OdisseIA", [tool_def("agora"), tool_def("buscar_jogos")], {"agora": {"linhas": []}, "buscar_jogos": "Jogo A"},
                      features={"jogos": False})
        q = S.load_config()["quadro"]
        q["listas"] = q["listas"] + [{"id": "quero_jogar", "nome": "Quero jogar", "pronta": "quero_jogar", "sensores": [], "ligada": True}]
        S.save_config({"quadro": q})
        def pages():
            with mock.patch.object(S, "TOKEN", "x"):
                S._extras_cache.clear()
                ids = [p["id"] for p in S._board_of(S.load_config()["quadro"], [], {}, every_one=True)]
                S._extras_cache.clear()
            return ids
        self.assertNotIn("quero_jogar", pages())
        self.publish("odisseia", "OdisseIA", [tool_def("agora"), tool_def("buscar")], {"agora": {"linhas": []},
                      "buscar": "Na lista Quero jogar:\n- Jogo de Exemplo (jogo)"}, features={"jogos": True})
        self.assertIn("quero_jogar", pages(), "ligado de novo no app, a página volta")
        self.assertIn("quero_jogar", [l["id"] for l in S.load_config()["quadro"]["listas"]], "a lista fica guardada")

    def test_o_quadro_do_que_e_daqui_sai_com_a_opcao(self):
        """O «Rondas para fazer» sem as Rondas e o «Encomendas» sem as encomendas ficavam no Novo quadro, sempre vazios."""
        self.publish("cronologia", "CronologIA", [tool_def("agora")], {"agora": {"linhas": []}})
        rounds = lambda: next(m for m in S.board_models() if m["tipo"] == "rondas")  # noqa: E731
        S.save_config({"rondas_on": True, "quadros_on": True, "ia_on": True})
        self.assertEqual((rounds()["disponivel"], rounds()["porque"], "fora" in rounds()), (True, "", False))
        self.assertIn("Rondas para fazer", S.board_text())
        for off in ({"rondas_on": False}, {"rondas_on": True, "ia_on": False}):
            with self.subTest(off):
                S.save_config(off)
                self.assertEqual((rounds()["disponivel"], rounds()["porque"], rounds()["fora"]), (False, "As Rondas estão desligadas.", True))
                self.assertNotIn("Rondas para fazer", S.board_text())
        S.save_config({"ia_on": True})
        self.assertTrue(rounds()["disponivel"], "ligada de novo, volta")
        parcels = next(m for m in S.board_models() if m["tipo"] == "encomendas")
        self.assertEqual((parcels["porque"], parcels["fora"]), ("As Encomendas estão desligadas.", True), "dizia «Desligado no .»")

    def test_o_app_fechado_nao_e_um_app_desligado(self):
        """Com o app fechado há mais de um minuto, a lista dele não vem: o Sim e o cupom diziam que ele não está ligado."""
        yes = lambda: S.execute([{"ferramenta": "gerencia_lancar", "resumo": "Lançar Feira."}], {"id": "person.ana", "nome": "Ana"}, "WhatsApp")  # noqa: E731
        coupon = {"itens": [{"nome": "Café"}]}
        self.assertEqual(yes(), ("- Não deu: Lançar Feira. (o módulo não está mais ligado).", []))
        with self.assertRaisesRegex(ValueError, "^Ligue o InventarIA nas integrações"):
            S.nfce_send(coupon)
        for app, name in (("gerencia", "GerencIA"), ("inventario", "InventarIA")):
            a = self.enable(app, name, [tool_def("lancar", writes=True)], {})
            a.url = f"http://127.0.0.1:{free_port()}"
            a.publish(S.SHARE_DIR, app)
        self.assertEqual(yes(), ("- Não deu: Lançar Feira. O GerencIA não respondeu agora. Espere um pouco e tente de novo.", []))
        with self.assertRaisesRegex(ValueError, "^O InventarIA não respondeu agora. Espere um pouco e tente de novo.$"):
            S.nfce_send(coupon)

    def test_as_ferramentas_daqui_seguem_as_chaves(self):
        self.publish("cronologia", "CronologIA", [tool_def("agenda")], {})
        S.save_config({"rondas_on": True, "quadros_on": True, "ia_on": True})
        ids = {f["id"] for f in S.TOOL_DEF.every_one()}
        for i in ("correria_rondas", "correria_lembrancas", "correria_quadro", "correria_mudar_quadro", "correria_opcoes", "correria_mudar_opcoes"):
            self.assertIn(i, ids)
        S.save_config({"rondas_on": False, "quadros_on": False})
        ids = {f["id"] for f in S.TOOL_DEF.every_one()}
        for i in ("correria_rondas", "correria_ver_ronda", "correria_editar_ronda", "correria_etapas_prontas", "correria_quadro", "correria_mudar_quadro"):
            self.assertNotIn(i, ids)
        self.assertIn("correria_lembrancas", ids)
        self.assertIn("correria_mudar_opcoes", ids, "para a pessoa poder pedir para ligar de novo")
        S.save_config({"ia_on": False})
        ids = {f["id"] for f in S.TOOL_DEF.every_one()}
        self.assertNotIn("correria_lembrancas", ids)
        self.assertNotIn("correria_esquecer", ids)
        self.assertIn("correria_opcoes", ids)

    def test_o_true_em_texto_e_o_null_nao_desligam_o_quadro(self):
        """Uma IA de fora que mandava "true" em texto, ou null no que não queria mudar, desligava o Quadro da Tela cheia."""
        self.publish("cronologia", "CronologIA", [tool_def("agenda")], {})
        S.save_config({"quadros_on": True})
        is_enabled = lambda: S.load_config()["quadro"]["ligado"]  # noqa: E731
        call_fn = lambda **args: S.MCP.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {  # noqa: E731
            "name": "correria_mudar_quadro", "arguments": args}}, {"cliente": "Claude"})["result"]["content"][0]["text"]
        self.assertEqual((call_fn(ligado=False), is_enabled()), ("Quadro: quadro desligado.", False))
        self.assertEqual((call_fn(ligado="true"), is_enabled()), ("Quadro: quadro ligado.", True))
        self.assertEqual((call_fn(lista="Placar", tamanho="conforto", ligado=None), is_enabled()), ("Quadro: «Placar» confortável.", True))
        self.assertEqual((call_fn(ligado="false"), is_enabled()), ("Quadro: quadro desligado.", False))

    def test_sem_a_ia_o_audio_e_o_arquivo_nao_vao_para_a_ia(self):
        S.save_config({"ia_on": False})
        c = S.load_config()
        sent, wa = [], mock.Mock()
        person = {"nome": "Ana", "numero": "5511999990000"}
        for m in ({"id": "w1", "from": "5511999990000", "type": "audio", "audio": {"id": "m1"}},
                  {"id": "w2", "from": "5511999990000", "type": "image", "image": {"id": "m2"}},
                  {"id": "w3", "from": "5511999990000", "type": "document", "document": {"id": "m3", "filename": "nota.pdf"}}):
            with mock.patch.object(S, "person_of_number", lambda src, c: person), mock.patch.object(S, "wa_enabled", lambda c: True), \
                    mock.patch.object(S, "account", lambda c: wa), mock.patch.object(S, "submit", lambda *a, **k: sent.append(a[3])), \
                    mock.patch.object(S.SPEECH, "text", side_effect=AssertionError("a fala para texto não pode ser chamada")), \
                    mock.patch.object(S, "handle_attachment", side_effect=AssertionError("o arquivo não vai para a IA")):
                S.handle(m, "Ana", dict(c, ligado=True))
        self.assertEqual(sent, [S.AI_DISABLED] * 3)
        wa.media.assert_not_called()
