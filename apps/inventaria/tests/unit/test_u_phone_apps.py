"""Novidades › Apps do celular: os apps usados nos celulares, pelo sensor Último app usado do app Home Assistant (o registro e o histórico do Home
Assistant), a escolha da IA, a busca das novidades de cada app, a conferência de todos e o aviso. Apps e pessoas inventados."""
import json
import os
import threading
import time
import unittest
from datetime import datetime, timedelta
import unittest.mock as mock

from _boot import UnitBase, server

SENSOR = "sensor.celular_da_ana_app_em_uso"  # o nome muda com a língua do celular: vale o unique_id do registro
HOME, MUSIC, GROCERY = "com.exemplo.casaconectada", "com.exemplo.musicaja", "com.exemplo.mercadinho"


def when(**delta) -> str:
    return (datetime.now().astimezone() - timedelta(**delta)).isoformat(timespec="seconds")


def state(pkg, t, label=""):
    return {"entity_id": SENSOR, "state": pkg, "last_changed": t, "last_updated": t, "attributes": {"Label": label} if label else {}}


class WithHA(UnitBase):
    """Com o Home Assistant de mentira: o sensor no registro (no celular da Ana) e o histórico dele."""

    def setUp(self):
        super().setUp()
        self.ha = self.fake_ha()
        self.ha.registry = [{"entity_id": "device_tracker.aparelho_ana", "device_id": "d-ana", "platform": "mobile_app", "unique_id": "abc123_location"},
                            {"entity_id": SENSOR, "device_id": "d-ana", "platform": "mobile_app", "unique_id": "abc123_last_used_app"},
                            {"entity_id": "sensor.celular_da_ana_bateria", "device_id": "d-ana", "platform": "mobile_app", "unique_id": "abc123_battery_level"}]
        self.ha.states.append({"entity_id": SENSOR, "state": HOME, "last_changed": when(days=1), "attributes": {"Label": "Casa Conectada"}})
        self.store.settings["news_sensores"] = [SENSOR]
        self.ha.history[SENSOR] = [state(HOME, when(days=3), "Casa Conectada"), state(MUSIC, when(days=2), "Música Já"),
                                   state("unavailable", when(days=2, hours=-1)), state(HOME, when(days=1), "Casa Conectada")]

    def histories(self):
        return [r for r in self.ha.requests if r["method"] == "GET" and r["path"].startswith("/core/api/history/period/")]


class Sensors(WithHA):
    def house(self):
        return [(x["entity"], x["agora"], x["pessoas"], x["on"], x["sugestao"]) for x in server.read_house()[0]]

    def test_quem_ja_usava_a_escolha_vem_uma_vez_so(self):
        self.store.settings.pop("news_sensores", None)
        self.ha.states.append({"entity_id": "sensor.tablet_da_sala_ultimo_aplicativo_usado", "state": "unavailable", "attributes": {}})
        self.assertEqual(self.house(), [(SENSOR, "Casa Conectada", ["Ana"], True, True), ("sensor.tablet_da_sala_ultimo_aplicativo_usado", "", [], True, False)], "não a bateria")
        self.assertEqual(self.store.settings["news_sensores"], [SENSOR, "sensor.tablet_da_sala_ultimo_aplicativo_usado"])
        self.ha.registry[1]["unique_id"] = "outra_coisa"
        self.assertTrue(self.house()[0][3], "o nome não decide mais nada")

    def test_sem_o_registro_a_escolha_de_antes_espera(self):
        self.store.settings.pop("news_sensores", None)
        self.ha.ws_fail = True
        self.assertEqual(self.house(), [(SENSOR, "Casa Conectada", [], False, True)], "sem a lista, o nome dele não diz nada")
        self.assertNotIn("news_sensores", self.store.settings, "a escolha de antes vem quando a lista responder")

    def test_desligado_no_registro_fica_de_fora(self):
        self.assertEqual(server.old_choice([], [dict(self.ha.registry[1], disabled_by="user")]), [])

    def test_a_sugestao_sai_do_que_o_sensor_diz(self):
        self.store.settings["news_sensores"] = ["sensor.saiu"]
        self.ha.states += [{"entity_id": "sensor.qualquer_nome", "state": GROCERY, "attributes": {"friendly_name": "Tela do Beto"}}, {"entity_id": "sensor.versao", "state": "1.2.3", "attributes": {}}, {"entity_id": "switch.x", "state": GROCERY}]
        self.assertEqual(self.house(), [("sensor.saiu", "", [], True, False), (SENSOR, "Casa Conectada", ["Ana"], False, True), ("sensor.qualquer_nome", GROCERY, [], False, False)])
        self.assertTrue(server.read_house()[0][0]["sumiu"])


class Collection(WithHA):
    def test_junta_os_apps_do_historico(self):
        d = server.apps_collect(force=True)
        self.assertEqual(sorted(d["apps"]), [HOME, MUSIC], "unavailable não é app")
        a = d["apps"][HOME]
        self.assertEqual((a["nome"], a["vezes"], a["dias"], a["pessoas"]), ("Casa Conectada", 2, 2, ["Ana"]))
        self.assertEqual((d["apps"][MUSIC]["nome"], d["apps"][MUSIC]["vezes"]), ("Música Já", 1))
        self.assertEqual(d["sensores"], 1)
        self.assertEqual([(x["entity"], x["pessoas"], x["on"]) for x in d["celulares"]], [(SENSOR, ["Ana"], True)], "os celulares, para as Opções")
        with mock.patch.object(server, "apps_collect", lambda force=False: d):
            self.assertEqual(server.apps_overview()["celulares"], ["Ana"])
        self.assertEqual(server.DATABASE.read("apps")["apps"], d["apps"])
        self.assertIn("filter_entity_id=" + SENSOR, self.histories()[0]["path"])

    def test_a_segunda_leitura_so_traz_o_que_veio_depois(self):
        server.apps_collect(force=True)
        self.ha.history[SENSOR].append(state(GROCERY, when(seconds=-30), "Mercadinho"))  # depois da primeira leitura
        d = server.apps_collect(force=True)
        self.assertEqual(d["apps"][HOME]["vezes"], 2, "o estado de antes da leitura (o primeiro do histórico) não conta de novo")
        self.assertEqual(d["apps"][GROCERY]["vezes"], 1)

    def test_apagar_um_app_volta_so_se_for_usado_depois(self):
        """Apagado da lista, sai com o que foi achado, a escolha e o nome dado; o uso de antes não traz de volta, um uso depois de apagar traz (como
        novo); adicionado de novo pela pessoa, volta também."""
        server.apps_collect(force=True)
        n = server.news_read()
        n["apps"][HOME] = {"at": when(hours=1), "news": {"novidades": []}}
        n["apps_triagem"][HOME] = {"conferir": True}
        n["apps_nomes"][HOME] = "Casa Esperta"
        server.write_json_atomic(server.NEWS_FILE, n)
        with mock.patch.object(server, "need_apps_on", lambda: None), mock.patch.object(server, "news_overview", lambda: {}):
            server.app_remove(HOME)
            with self.assertRaises(server.ApiError) as e:
                server.app_remove(HOME)
            self.assertEqual(e.exception.status, 404)
        n = server.news_read()
        self.assertEqual((HOME in n["apps"], HOME in n["apps_triagem"], HOME in n["apps_nomes"]), (False, False, False))
        d = server.apps_collect(force=True)
        self.assertNotIn(HOME, d["apps"], "o uso de antes não traz de volta")
        self.assertIn(HOME, d["apagados"])
        self.ha.history[SENSOR].append(state(HOME, when(seconds=-30), "Casa Conectada"))
        d = server.apps_collect(force=True)
        self.assertEqual((HOME in d["apps"], HOME in d["apagados"]), (True, False), "usado depois de apagar: volta")

    def test_um_app_so_por_nome(self):
        """O app que a IA achou num print (outro pacote) e o que o celular usa, com o mesmo nome, viram um só: fica o visto no celular, com o nome
        dado, a escolha e as novidades do outro; um uso do outro pacote depois conta nele."""
        IA = "com.palpite.casaconectada"
        server.apps_collect(force=True)
        a = server.apps_read()
        a["apps"][IA] = {"nome": "Casa Conectada", "vezes": 0, "dias": 0, "dia": "", "primeiro": when(days=5), "ultimo": "",
                         "pessoas": ["Beto"], "origem": "ia", "adicionado": when(days=5)}
        server.write_json_atomic(server.APPS_FILE, a)
        n = server.news_read()
        n["apps_triagem"][IA] = {"conferir": True, "nome": "Casa Conectada", "manual": True}
        n["apps_triagem"][HOME] = {"conferir": False, "nome": "casa conectada"}
        n["apps"][IA] = {"at": when(hours=1), "news": {"novidades": []}}
        n["apps_nomes"][IA] = "Casa Conectada"
        server.write_json_atomic(server.NEWS_FILE, n)
        with mock.patch.object(server, "apps_collect", lambda force=False: server.apps_read()):
            item_list = server.apps_overview()["lista"]
        self.assertEqual(sorted(x["pacote"] for x in item_list), [HOME, MUSIC], "um só, o do celular")
        home = next(x for x in item_list if x["pacote"] == HOME)
        self.assertEqual((home["nome"], home["conferir"], home["pessoas"], bool(home["res"])), ("Casa Conectada", True, ["Ana", "Beto"], True))
        n = server.news_read()
        self.assertEqual([IA in n[k] for k in ("apps", "apps_triagem", "apps_nomes")], [False, False, False])
        self.assertEqual(server.apps_read()["iguais"], {IA: HOME})
        self.assertFalse(server.apps_dedupe(), "nada mais a juntar")
        self.ha.history[SENSOR].append(state(IA, when(seconds=-30), "Casa Conectada"))
        d = server.apps_collect(force=True)
        self.assertNotIn(IA, d["apps"], "um uso do outro pacote não traz o repetido de volta")
        self.assertEqual(d["apps"][HOME]["vezes"], 3)
        # adicionado de novo pela IA com o nome de um que já está (qualquer nome: o dado, o da IA ou o do celular): não entra
        with mock.patch.object(server, "need_apps_on", lambda: None), mock.patch.object(server, "news_overview", lambda: {}):
            r = server.apps_add({"apps": [{"id": "com.outro.palpite", "nome": "casa conectada"}, {"id": "com.exemplo.novo", "nome": "Novo"}]})
        self.assertEqual(r["adicionados"], 1)

    def test_le_o_historico_de_novo_so_depois_de_10_minutos(self):
        server.apps_collect()
        server.apps_collect()
        self.assertEqual(len(self.histories()), 1)
        server.apps_collect(force=True)
        self.assertEqual(len(self.histories()), 2)

    def test_sem_historico_vale_o_estado_de_agora(self):
        del self.ha.history[SENSOR]  # o sensor fora do registro do Home Assistant (recorder)
        self.assertEqual(sorted(server.apps_collect(force=True)["apps"]), [HOME])

    def test_sem_sensor_nada(self):
        self.store.settings["news_sensores"], self.ha.registry = [], []
        self.ha.states = [s for s in self.ha.states if s["entity_id"] != SENSOR]
        d = server.apps_collect(force=True)
        self.assertEqual((d["apps"], d["sensores"]), ({}, 0))

    def test_historico_que_falha_nao_derruba(self):
        original = server.ha_request

        def failure(method, path, *a, **k):
            if path.startswith("/history/"):
                raise server.ApiError(504, "O Home Assistant não respondeu.")
            return original(method, path, *a, **k)
        with mock.patch.object(server, "ha_request", failure):
            self.assertEqual(sorted(server.apps_collect(force=True)["apps"]), [HOME], "vale o estado de agora")
            self.assertEqual(server.apps_collect(force=True)["apps"][HOME]["vezes"], 1, "sem contar de novo o mesmo uso a cada falha")
        with_history = server.apps_collect(force=True)
        self.assertGreater(len(with_history["apps"]), 1, "voltou: o que foi usado enquanto ele não respondia também entra")
        server.write_json_atomic(server.APPS_FILE, {})
        self.assertEqual(with_history["apps"][HOME]["vezes"], server.apps_collect(force=True)["apps"][HOME]["vezes"], "o uso que já tinha contado não conta de novo")
        self.assertEqual(with_history["contado"], {})


class NoHA(UnitBase):
    def test_sem_home_assistant_os_apps_de_exemplo(self):
        with mock.patch.object(server, "AI_MOCK", True):
            d = server.apps_collect(force=True)
        self.assertEqual(len(d["apps"]), len(server.MOCK_APPS))
        self.assertEqual(d["apps"]["com.exemplo.musicaja"]["pessoas"], ["Pessoa de Teste"])

    def test_opcao_desligada_de_inicio_e_depende_das_novidades(self):
        self.assertFalse(server.apps_enabled())
        self.store.settings["news_apps"] = True
        self.assertTrue(server.apps_enabled())
        self.store.settings["news"] = False
        self.assertFalse(server.apps_enabled(), "sem as Novidades")
        self.store.settings.update(news=True, ai=False)
        self.assertFalse(server.apps_enabled(), "sem a IA")

    def test_nome_do_app(self):
        self.assertEqual(server.app_name(HOME, {HOME: {"nome": "Do sensor"}}, {HOME: {"nome": "Da IA"}}), "Da IA")
        self.assertEqual(server.app_name(HOME, {HOME: {"nome": "Do sensor"}}, {}), "Do sensor")
        self.assertEqual(server.app_name(HOME, {}, {}), "casaconectada")

    def test_nome_do_celular(self):
        self.assertEqual(server.phone_name({"entity": "sensor.x_last_used_app", "pessoas": ["Ana"]}), "Ana")
        self.assertEqual(server.phone_name({"entity": "sensor.x_last_used_app", "pessoas": ["Ana", "Beto", "Carla"]}), "Ana, Beto e Carla")
        self.assertEqual(server.phone_name({"entity": "sensor.x", "nome": "Tablet da sala", "pessoas": []}), "Tablet da sala", "sem pessoa: o nome do sensor")
        self.assertEqual(server.phone_name({}), "um celular")

    def test_rotulo_do_sensor(self):
        self.assertEqual(server.app_label({"Label": "  Casa   Conectada "}), "Casa Conectada")
        self.assertEqual(server.app_label({"label": "Música"}), "Música")
        self.assertEqual(server.app_label({"Label": ""}), "")
        self.assertEqual(server.app_label(None), "")


class Triage(UnitBase):
    def test_instrucoes(self):
        p = server.apps_triage_prompt([(HOME, "Casa Conectada"), ("com.android.launcher3", "")])
        self.assertIn(f"{HOME}: Casa Conectada", p)
        self.assertIn("com.android.launcher3", p)
        for t in ("tela inicial", "configurações", "teclado", '"conferir": true'):
            self.assertIn(t, p)

    def test_simulada_deixa_o_sistema_de_fora(self):
        with mock.patch.object(server, "AI_MOCK", True):
            got = server.ai_apps_triage([(HOME, "Casa Conectada"), ("com.android.launcher3", ""), ("com.android.settings", "Configurações")])
        self.assertEqual({p: v["conferir"] for p, v in got.items()}, {HOME: True, "com.android.launcher3": False, "com.android.settings": False})
        self.assertEqual(got["com.android.launcher3"]["nome"], "Launcher3", "sem nome, a simulada usa o fim do pacote")

    def test_com_o_home_assistant(self):
        ha = self.fake_ha()
        ha.ai_reply = lambda kind, payload: json.dumps({"apps": [{"pacote": HOME, "nome": "Casa Conectada", "conferir": True},
                                                                 {"pacote": "com.nao.estava", "nome": "X", "conferir": True}]})
        got = server.ai_apps_triage([(HOME, ""), (MUSIC, "Música Já")])
        self.assertEqual(got[HOME], {"conferir": True, "nome": "Casa Conectada"})
        self.assertEqual(got[MUSIC], {"conferir": False, "nome": "Música Já", "faltou": True}, "o que a IA não devolveu fica para a próxima")
        self.assertNotIn("com.nao.estava", got)
        self.assertEqual(ha.calls("POST", "/core/api/services/ai_task")[-1]["body"]["task_name"], "InventarIA: escolher apps")

    def test_resposta_fora_do_formato_e_erro(self):
        ha = self.fake_ha()
        ha.ai_reply = lambda kind, payload: "não sei"
        self.assertApiError(502, server.ai_apps_triage, [(HOME, "")])

    def test_muitos_em_blocos(self):
        ha = self.fake_ha()
        ha.ai_reply = lambda kind, payload: json.dumps({"apps": []})
        with mock.patch.object(server, "TRIAGE_CHUNK", 2):
            server.ai_apps_triage([(f"com.exemplo.app{i}", "") for i in range(5)])
        self.assertEqual(len(ha.calls("POST", "/core/api/services/ai_task")), 3)


class Search(UnitBase):
    def test_instrucoes(self):
        p = server.app_news_prompt("Casa Conectada", HOME)
        for t in ("Aplicativo: Casa Conectada", HOME, "Use a busca na web agora.", "Google Play", "Só o que vale no Brasil", "beta",
                  "correções de erros", '"novidades"', "Hoje é 2026-11-04"):
            self.assertIn(t, p)

    def test_com_o_home_assistant(self):
        ha = self.fake_ha()
        ha.ai_reply = lambda kind, payload: json.dumps({"produto": "Casa Conectada", "novidades": [
            {"tipo": "atualizacao", "titulo": "Modo escuro", "data": "2026-10-02", "fonte": "https://exemplo.com/modo-escuro"},
            {"tipo": "atualizacao", "titulo": "Sem fonte"},
            {"tipo": "outro", "titulo": "Antiga", "data": "2024-01", "fonte": "https://exemplo.com/antiga"}]})
        got = server.ai_find_app_news("Casa Conectada", HOME, "ai_task.google_ai_task")
        self.assertEqual([n["titulo"] for n in got["novidades"]], ["Modo escuro"], "sem fonte e de anos atrás ficam de fora")
        self.assertEqual(ha.calls("POST", "/core/api/services/ai_task")[-1]["body"]["task_name"], "InventarIA: novidades de app")

    def test_sem_busca_na_web_e_erro(self):
        ha = self.fake_ha()
        ha.ai_reply = lambda kind, payload: '{"erro": "sem_busca"}'
        self.assertApiError(502, server.ai_find_app_news, "Casa Conectada", HOME, "ai_task.google_ai_task", msg_part="busca na web")

    def test_simulada(self):
        with mock.patch.object(server, "AI_MOCK", True), mock.patch.object(server.time, "sleep", lambda s: None):
            got = server.ai_find_app_news("Casa Conectada", HOME, "")
        self.assertEqual(len(got["novidades"]), 2)


class Batch(UnitBase):
    """Conferir novidades com os apps: a IA simulada e os apps de exemplo (sem Home Assistant)."""

    def setUp(self):
        super().setUp()
        for p in (mock.patch.object(server, "AI_MOCK", True), mock.patch.object(server.time, "sleep", lambda s: None)):
            p.start()
            self.addCleanup(p.stop)

    def run_batch(self, auto=False, so=""):
        jid = server.news_batch_start(auto=auto, so=so)["id"]
        t0 = time.time()
        waits = threading.Event()  # o time.sleep está trocado por um que não espera
        while server.WEB_JOBS[jid]["stage"] == "busy":
            if time.time() - t0 > 60:  # no Windows, a conferência leva mais
                self.fail("a conferência não terminou")
            waits.wait(0.05)
        return server.WEB_JOBS[jid]

    def test_sem_a_opcao_so_os_eletronicos(self):
        job = self.run_batch()
        self.assertFalse(os.path.exists(server.APPS_FILE), "nem lê os apps")
        self.assertEqual(server.news_read()["apps"], {})
        self.assertIsNone(server.news_overview()["apps"])
        self.assertEqual(job["summary"]["selecionados"], job["summary"]["conferidos"])

    def test_com_a_opcao_confere_os_apps_que_a_ia_escolheu(self):
        self.store.settings["news_apps"] = True
        before = self.run_batch_without_apps()
        job = self.run_batch()
        d = server.news_read()
        self.assertEqual(sorted(d["apps"]), sorted([HOME, MUSIC, GROCERY]), "a tela inicial e as configurações ficam de fora")
        self.assertEqual(job["summary"]["conferidos"], before + 3)
        ov = server.news_overview()["apps"]
        outside = sorted(a["pacote"] for a in ov["lista"] if a["conferir"] is False)
        self.assertEqual(outside, ["com.android.launcher3", "com.android.settings"])
        home = next(a for a in ov["lista"] if a["pacote"] == HOME)
        self.assertEqual((home["nome"], home["pessoas"], len(home["res"]["news"]["novidades"])), ("Casa Conectada", ["Pessoa de Teste"], 2))

    def run_batch_without_apps(self):
        self.store.settings["news_apps"] = False
        n = self.run_batch()["summary"]["conferidos"]
        server.news_clear()
        self.store.settings["news_apps"] = True
        return n

    def test_so_apps_e_so_equipamentos(self):
        """Só apps confere só os apps; Só equipamentos, só os equipamentos."""
        self.store.settings["news_apps"] = True
        job = self.run_batch(so="apps")
        d = server.news_read()
        self.assertEqual((sorted(d["apps"]), d["itens"], d["triagem"]), (sorted([HOME, MUSIC, GROCERY]), {}, {}), "nenhum equipamento")
        self.assertEqual(job["summary"]["conferidos"], 3)
        server.news_clear()
        job = self.run_batch(so="itens")
        d = server.news_read()
        self.assertEqual(d["apps"], {}, "nenhum app")
        self.assertTrue(d["itens"])
        self.assertGreater(job["summary"]["conferidos"], 0)
        self.assertApiError(400, server.news_batch_start, so="tudo", msg_part="Escolha o que conferir")
        self.store.settings["news_apps"] = False
        self.assertApiError(409, server.news_batch_start, so="apps", msg_part="Ligue Apps do celular")

    def test_na_semana_nao_confere_de_novo(self):
        self.store.settings["news_apps"] = True
        self.run_batch()
        job = self.run_batch()
        self.assertEqual(job["summary"]["conferidos"], 0)

    def test_aviso_conta_os_apps(self):
        self.store.settings.update(news_apps=True, news_aviso=True, news_para=["person.pessoa_de_teste"])
        has_left = threading.Event()  # o aviso sai logo depois de a conferência acabar
        with mock.patch.object(server, "send_news_notice", side_effect=lambda *a, **k: has_left.set()) as notice:
            self.run_batch(auto=True)
            self.assertTrue(has_left.wait(20), "o aviso não saiu")
        n, k = notice.call_args.args[0], notice.call_args.kwargs
        self.assertEqual(k, {"apps": 3})
        self.assertGreater(n, 0)

    def test_o_aviso_que_nenhum_celular_recebeu_vai_na_volta_seguinte(self):
        """Com o Home Assistant reiniciando na hora, as novidades já não eram novas na conferência seguinte, e o aviso se perdia."""
        self.store.settings.update(news_apps=True, news_aviso=True, news_para=["person.pessoa_de_teste"])
        waits = threading.Event()
        keep = server.keep_waiting
        self.addCleanup(lambda: os.path.exists(server.WAITING_FILE) and os.remove(server.WAITING_FILE))
        with mock.patch.object(server, "send_news_notice", side_effect=server.ApiError(502, "O Home Assistant não respondeu.")), \
                mock.patch.object(server, "keep_waiting", side_effect=lambda *a: (keep(*a), waits.set())):
            self.run_batch(auto=True)
            self.assertTrue(waits.wait(20), "o aviso não ficou esperando")
        with mock.patch.object(server, "send_news_notice", return_value=1) as notice:
            self.assertEqual((server.waiting_tick(), server.waiting_tick()), (1, 0))
            self.store.settings["news_aviso"] = False
            server.keep_waiting("novidades", 1, 0, [])
            self.assertEqual(server.waiting_tick(), 0, "o Avisar desligado")
        self.assertEqual(notice.call_args.kwargs, {"apps": 3})
        self.assertFalse(os.path.exists(server.WAITING_FILE))

    def test_escolha_da_pessoa(self):
        self.store.settings["news_apps"] = True
        self.run_batch()
        ov = server.app_choice({"pacote": HOME, "acompanhar": False})
        home = next(a for a in ov["apps"]["lista"] if a["pacote"] == HOME)
        self.assertEqual((home["conferir"], home["manual"], home["res"]), (False, True, None), "deixado de fora: sai o que foi achado")
        server.app_choice({"pacote": "com.android.launcher3", "acompanhar": True})
        server.news_clear()
        tri = server.news_read()["apps_triagem"]
        self.assertEqual(sorted(tri), sorted([HOME, "com.android.launcher3"]), "Limpar apaga as escolhas da IA, não as da pessoa")
        self.run_batch()
        d = server.news_read()
        self.assertIn("com.android.launcher3", d["apps"], "a pessoa escolheu acompanhar")
        self.assertNotIn(HOME, d["apps"], "a pessoa deixou de fora: a IA não muda")

    def test_conferir_um_app(self):
        self.store.settings["news_apps"] = True
        server.apps_collect(force=True)
        jid = server.app_news_job_start({"pacote": "com.android.settings"})["id"]
        t0 = time.time()
        while server.WEB_JOBS[jid]["stage"] == "busy" and time.time() - t0 < 5:
            time.sleep(0.05)
        self.assertEqual(server.WEB_JOBS[jid]["stage"], "done")
        self.assertIn("com.android.settings", server.news_read()["apps"], "um deixado de fora conferido passa para a lista")

    def test_recusas(self):
        self.assertApiError(409, server.app_news_job_start, {"pacote": HOME}, msg_part="apps do celular estão desligados")
        self.store.settings["news_apps"] = True
        server.apps_collect(force=True)
        self.assertApiError(404, server.app_news_job_start, {"pacote": "com.nao.existe"})
        self.assertApiError(404, server.app_choice, {"pacote": "com.nao.existe", "acompanhar": True})
        self.assertApiError(400, server.app_choice, {"pacote": HOME, "acompanhar": "sim"})


class Notice(UnitBase):
    def test_texto(self):
        self.assertEqual(server.news_notice(2, apps=1)["message"], "Novidades em 2 itens e 1 app. Toque para abrir.")
        self.assertEqual(server.news_notice(0, apps=3)["message"], "Novidades em 3 apps. Toque para abrir.")
        self.assertEqual(server.news_notice(1)["message"], "Novidades em 1 item. Toque para abrir.")


if __name__ == "__main__":
    unittest.main()


PNG = "data:image/png;base64," + __import__("base64").b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32).decode()


class Locate(UnitBase):
    """Encontrar apps com IA: os prints (ou os nomes colados) lidos pela IA, a pessoa escolhe e eles entram em Apps detectados, acompanhados. Apps e
    nomes inventados."""

    def setUp(self):
        super().setUp()
        self.store.settings["news_apps"] = True

    def test_simulada_marca_o_que_ja_esta(self):
        with mock.patch.object(server, "AI_MOCK", True), mock.patch.object(server.time, "sleep", lambda s: None):
            server.apps_collect(force=True)
            got = server.read_phone_apps({"texto": "Banco Lua, Mapa Fácil"})["apps"]
        self.assertEqual([(x["nome"], x["id"], x["ja"], x["sistema"]) for x in got], [
            ("Casa Conectada", HOME, True, False), ("Banco Lua", "com.exemplo.bancolua", False, False),
            ("Mapa Fácil", "ia.mapa_facil", False, False), ("Configurações", "com.android.settings", True, True)])

    def test_validacoes(self):
        self.assertApiError(400, server.read_phone_apps, {}, msg_part="Escolha os prints")
        self.assertApiError(400, server.read_phone_apps, {"fotos": ["não é base64!"]}, msg_part="não abriu")
        self.assertApiError(400, server.read_phone_apps, {"fotos": [__import__("base64").b64encode(b"GIF89a....").decode()]}, msg_part="JPG ou PNG")
        self.store.settings["news_apps"] = False
        self.assertApiError(409, server.read_phone_apps, {"texto": "x"})
        self.assertApiError(409, server.apps_add, {"apps": [{"nome": "x"}]})

    def test_com_o_home_assistant(self):
        ha = self.fake_ha()
        ha.ai_reply = lambda kind, payload: json.dumps({"apps": [
            {"nome": "Banco  Lua", "pacote": "com.exemplo.bancolua"}, {"nome": "banco lua", "pacote": ""},
            {"nome": "Mapa Fácil", "pacote": "não é pacote"}, {"nome": "", "pacote": "com.x.y"}, "lixo",
            {"nome": "Relógio", "pacote": "ia.truque", "sistema": True}]})
        got = server.read_phone_apps({"fotos": [PNG], "texto": "e o Mapa Fácil"})["apps"]
        self.assertEqual([(x["nome"], x["id"], x["sistema"]) for x in got],
                         [("Banco Lua", "com.exemplo.bancolua", False), ("Mapa Fácil", "ia.mapa_facil", False), ("Relógio", "ia.relogio", True)],
                         "sem repetir, sem nome vazio; o pacote que não parece de verdade vira ia.<nome>")
        request = ha.calls("POST", "/core/api/services/ai_task")[-1]
        b = request["body"]
        self.assertEqual((b["task_name"], len(b["attachments"]), b["attachments"][0]["media_content_type"]), ("InventarIA: encontrar apps", 1, "image/png"))
        self.assertEqual(request.get("attachments_present"), [True], "o print existe em /media enquanto a IA lê")
        self.assertIn("e o Mapa Fácil", b["instructions"])
        self.assertEqual(os.listdir(os.path.join(server.MEDIA_ROOT, server.AI_TMP_REL)), [], "e sai de lá depois")
        ha.ai_reply = lambda kind, payload: "isto não é JSON"
        self.assertApiError(502, server.read_phone_apps, {"texto": "Banco Lua"})
        self.assertIn("Aplicativo: Mapa Fácil (Android)", server.app_news_prompt("Mapa Fácil", "ia.mapa_facil"))
        self.assertIn("pacote com.exemplo.bancolua", server.app_news_prompt("Banco Lua", "com.exemplo.bancolua"))

    def test_adicionar(self):
        with mock.patch.object(server, "AI_MOCK", True):
            server.apps_collect(force=True)
            r = server.apps_add({"apps": [{"id": "ia.mapa_facil", "nome": "Mapa Fácil", "pacote": ""},
                                                {"nome": "Banco Lua", "pacote": "com.exemplo.bancolua"},
                                                {"nome": "Casa Conectada", "pacote": HOME}]}, "u-qualquer")
        self.assertEqual(r["adicionados"], 2, "o que já estava fica como estava")
        item_list = {a["pacote"]: a for a in r["apps"]["lista"]}
        bank = item_list["com.exemplo.bancolua"]
        self.assertEqual((bank["nome"], bank["ia"], bank["conferir"], bank["manual"], bank["ultimo"], bank["pessoas"]),
                         ("Banco Lua", True, True, True, None, ["Pessoa de Teste"]), "acompanhado, de quem adicionou, sem uso")
        self.assertIn("ia.mapa_facil", item_list)
        self.assertNotIn("ia", item_list[HOME])
        self.assertIn("ia.mapa_facil", server.apps_selected(server.news_read(), server.apps_read()["apps"]), "entra na próxima conferência")
        self.assertApiError(400, server.apps_add, {"apps": []}, msg_part="Escolha os apps")
