"""Falar nas caixas da casa: quais são as caixas, a voz, o que é falado (nunca o nome do remédio), o silêncio, o que não se repete e as rotas. Casa
inventada (Ana, Beto), sem Home Assistant de verdade."""
import json
import os
import threading
import unittest
from datetime import datetime
import unittest.mock as mock

from tests.base import temp_folder
from tests.test_rounds import Base, S

from integrations import house_speakers as M


def est(i, name, state="unknown", **a):
    return {"entity_id": i, "state": state, "attributes": {"friendly_name": name, **a}}


def reg(i, platform, key="", device="", **more):
    return {"entity_id": i, "platform": platform, "device_id": device, "unique_id": f"SERIE-{key}", "original_name": {"speak": "Speak", "announce": "Announce"}.get(key), **more}


STATES = [est("notify.echo_cozinha_speak", "Echo da cozinha Speak", "2026-12-26T10:00:00"), est("notify.echo_cozinha_announce", "Echo da cozinha Announce", supported_features=1),
           est("notify.echo_quarto_falar", "Echo do quarto Falar", "unavailable"), est("notify.todas_announce", "Todas as caixas Announce"),
           est("media_player.echo_cozinha", "Echo da cozinha", "idle", supported_features=512 | 4), est("media_player.caixa_sala", "Caixa da sala", "idle", supported_features=512 | 4, device_class="speaker"), est("media_player.som_quintal", "Som do quintal", "idle", supported_features=512),
           est("notify.celular_da_ana", "Celular da Ana", supported_features=1), est("notify.robo_do_chat", "Robô do chat"), est("media_player.anuncia", "Anuncia", "idle", supported_features=512 | 1 << 20),
           est("media_player.tv_sala", "TV da sala", "on", supported_features=512, device_class="tv"), est("media_player.musica_da_ana", "Música da Ana", "idle", supported_features=512),
           est("media_player.radio", "Rádio", "idle", supported_features=4), est("media_player.escondida", "Escondida", "idle", supported_features=512), est("light.sala", "Luz", "on")]
LOG = [reg("notify.echo_cozinha_speak", "alexa_devices", "speak", "d1", translation_key="speak"), reg("notify.echo_cozinha_announce", "alexa_devices", "announce", "d1", translation_key="announce"),
            reg("notify.echo_quarto_falar", "alexa_devices", "speak", "d2", name="Falar"), reg("notify.todas_announce", "alexa_devices", "announce", "d3"),
            reg("notify.ja_saiu_speak", "alexa_devices", "speak", "d4"), reg("notify.escondida", "alexa_devices", "speak", "d5", hidden_by="user"), reg("sensor.echo", "alexa_devices", "speak", "d1"),
            reg("media_player.echo_cozinha", "alexa_devices", "", "d1"), reg("media_player.caixa_sala", "cast", "", "d6"), reg("media_player.musica_da_ana", "spotify", "", "d7"), reg("notify.celular_da_ana", "mobile_app", "", "d8"), reg("device_tracker.celular_da_ana", "mobile_app", "", "d8"), reg("notify.robo_do_chat", "bate_papo", "", "d9"),
            reg("media_player.escondida", "cast", hidden_by="user"), "lixo", {}]
DEVICES = [{"id": "d7", "entry_type": "service"}, {"id": "d9", "entry_type": "service"}, {"id": "d1", "entry_type": None}, "lixo"]
VOICES = [{"engine_id": "tts.em_ingles", "supported_languages": []}, {"engine_id": "google_translate", "name": "Google", "supported_languages": ["pt-BR"], "deprecated": True},
         {"engine_id": "tts.google_pt_br", "supported_languages": ["pt-br", "pt"]}, None]


def medicine(detail, text="Remédio inventado", **more):
    return {"texto": text, "detalhe": detail, "tom": "atrasado", "tipo": "remedio", **more}


class Which(unittest.TestCase):
    def test_as_caixas_da_casa(self):
        v = M.list_items([*STATES, "lixo"], LOG, True, DEVICES)
        self.assertEqual([(x["nome"], x["tipo"], x.get("sino"), x.get("fora"), x.get("outra", False)) for x in v],
                         [("Anuncia", "voz", None, None, False), ("Caixa da sala", "voz", None, None, False), ("Echo da cozinha", "alexa", "notify.echo_cozinha_announce", None, False),
                          ("Echo do quarto", "alexa", None, True, True), ("Som do quintal", "voz", None, None, True)],
                         "sem a TV, a conta de música, o que não toca arquivo, o grupo de todas as caixas, o celular, o robô do chat e as escondidas")
        other = [dict(r, platform="qualquer_uma") if isinstance(r, dict) and r else r for r in LOG]
        self.assertEqual(M.list_items(STATES, other, True, DEVICES), M.list_items(STATES, LOG, True, DEVICES), "o nome da integração não decide nada")
        group = M.list_items([*STATES, est("media_player.todas", "Todas as caixas", "idle", supported_features=512, device_class="speaker")], [*LOG, reg("media_player.todas", "alexa_devices", "", "d3")], True, DEVICES)
        self.assertEqual([x for x in group if x["nome"] == "Todas as caixas"], [{"id": "notify.todas_announce", "nome": "Todas as caixas", "tipo": "alexa", "outra": True}], "o grupo fala pela entidade dele, e só se a pessoa escolher")
        chosen = M.list_items(STATES, LOG, True, DEVICES, ["media_player.musica_da_ana", "media_player.som_quintal"])
        self.assertEqual([(x["nome"], x.get("outra")) for x in chosen if x["id"].startswith("media_player.")], [("Anuncia", None), ("Caixa da sala", None), ("Música da Ana", None), ("Som do quintal", None)], "a que a pessoa já usa fica")
        old = [dict(s, attributes={k: v for k, v in s["attributes"].items() if k != "supported_features"}) if str(s["entity_id"]).startswith("notify.") else s for s in STATES]
        self.assertEqual(next(x for x in M.list_items(old, LOG, True, DEVICES) if x["nome"] == "Echo da cozinha")["sino"], "notify.echo_cozinha_announce", "num Home Assistant que não diz o que a entidade aceita")
        is_muted = [dict(s, state="unavailable") if s["entity_id"] == "notify.echo_cozinha_announce" else s for s in STATES]
        self.assertNotIn("sino", next(x for x in M.list_items(is_muted, LOG, True, DEVICES) if x["nome"] == "Echo da cozinha"), "com as comunicações desligadas na Alexa, só a voz")
        self.assertEqual([x["nome"] for x in M.list_items(STATES, LOG, False, DEVICES)], ["Echo da cozinha", "Echo do quarto"], "sem a texto para fala, só os Echo")

    def test_o_nome_sem_o_da_voz(self):
        self.assertEqual(M._name({"attributes": {}}, {"entity_id": "notify.echo_sala"}), "echo sala")
        self.assertEqual(M._name({"attributes": {"friendly_name": "Speak"}}, {"entity_id": "notify.x"}), "Speak")
        self.assertEqual(M._name({"attributes": {"friendly_name": "Sala Voz da Ana"}}, {"entity_id": "notify.x", "name": "Voz da Ana"}), "Sala")

    def test_a_voz(self):
        self.assertEqual(M.speech_voice(VOICES), ("tts.google_pt_br", "pt-br"))
        self.assertEqual(M.speech_voice(VOICES[:2]), ("google_translate", "pt-BR"))
        self.assertIsNone(M.speech_voice([]))

    def test_o_silencio(self):
        h = lambda t: datetime.fromisoformat("2026-12-26T" + t)  # noqa: E731
        for t, src, until, quiet in (("22:00", "22:00", "07:00", True), ("06:59", "22:00", "07:00", True), ("07:00", "22:00", "07:00", False), ("21:59", "22:00", "07:00", False),
                                   ("13:00", "12:30", "14:00", True), ("14:00", "12:30", "14:00", False), ("03:00", "", "", False), ("03:00", "05:00", "05:00", False)):
            self.assertIs(M.in_silence(h(t), src, until), quiet, (t, src, until))


class Sentences(unittest.TestCase):
    NOW = datetime(2026, 12, 26, 8, 40)

    def test_os_remedios_sem_o_nome(self):
        rows = [medicine("atrasado 35 min · Ana"), medicine("atrasado 40 min · Beto"), medicine("atrasado 1 h · Ana", "Outro")]
        items = M.overdue(rows, self.NOW)
        sentence = M.medicines_sentence(items)
        self.assertEqual(sentence, "Está na hora dos remédios da manhã de Ana e Beto.")
        self.assertNotIn("inventado", sentence + json.dumps(items, ensure_ascii=False))

    def test_um_remedio(self):
        for detail, time, sentence in (("atrasado 10 min · Ana", 8, "Está na hora do remédio da manhã de Ana."), ("atrasado 10 min", 13, "Está na hora do remédio da tarde."),
                                     ("atrasado 10 min · Todos", 20, "Está na hora do remédio da noite."), ("atrasado 1 h · Rex", 3, "Está na hora do remédio da noite de Rex."),
                                     ("atrasado 5 min · <break/>Ana", 9, "Está na hora do remédio da manhã de break/ Ana.")):
            self.assertEqual(M.medicines_sentence(M.overdue([medicine(detail)], datetime(2026, 12, 26, time, 30))), sentence)
        self.assertEqual(M.medicines_sentence(M.overdue([medicine("atrasado 5 min", "A"), medicine("atrasado 5 min", "B")], self.NOW)), "Está na hora dos remédios da manhã.")
        self.assertEqual(M.medicines_sentence(M.overdue([medicine("atrasado 5 min · Ana", "A"), medicine("atrasado 5 min", "B")], self.NOW)), "Está na hora dos remédios da manhã.")
        self.assertEqual(M.medicines_sentence([{"de": "Ana", "periodo": "manhã"}, {"de": "Beto", "periodo": "tarde"}]), "Está na hora do remédio da manhã de Ana. Está na hora do remédio da tarde de Beto.")

    def test_o_que_nao_e_remedio_atrasado(self):
        outside = [medicine("atrasado 2 h · Ana"), medicine("atrasado 14 h"), medicine("acaba hoje · Ana"), medicine("agora · Ana", tom="hoje"), medicine("às 20:00", tom=""), medicine(None),
                {"texto": "Rotina", "detalhe": "atrasada 3 dias", "tom": "atrasado", "tipo": "rotina"}]
        self.assertEqual(M.overdue(outside, self.NOW), [], "a dose muito velha, o remédio que acaba e o que está na hora não são falados")
        self.assertEqual(M.overdue(None, self.NOW), [])

    def test_a_ronda(self):
        self.assertEqual(M.round_sentence("Ronda da casa", "Cozinha", "Ana", ["Sala", "Quarto"]), "Ronda da casa concluída por Ana: Cozinha. Ainda atrasadas: Sala e Quarto.")
        self.assertEqual(M.round_sentence("Rotina da manhã", "", "", []), "Rotina da manhã concluída.")
        self.assertEqual(M.round_sentence("Ronda da casa", "Sala", "", list("ABCDEFG")), "Ronda da casa concluída: Sala. Ainda atrasadas: A, B, C, D, E e mais 2.")


class Speaking(unittest.TestCase):
    def setUp(self):
        self.folder = temp_folder(self)
        self.op = {"falar_on": True, "falar_onde": ["notify.echo_cozinha_speak", "media_player.caixa_sala"], "falar_que": list(M.KINDS), "falar_sino": False, "falar_de": "22:00", "falar_ate": "07:00"}
        self.when, self.rel, self.calls, self.logs, self.failure, self.read_items = datetime(2026, 12, 26, 9, 0), 0.0, [], [], None, 0
        self.states, self.voices = STATES, VOICES
        self.C = M.Speakers(os.path.join(self.folder, "caixas.json"), options=lambda: self.op, states=self._states, registry=lambda: LOG, devices=lambda: DEVICES, engines=lambda: self.voices,
                          call_fn=self._call, log=lambda *a: self.logs.append(" ".join(map(str, a))), now=lambda: self.when, clock=lambda: self.rel)

    def _states(self):
        self.read_items += 1
        if isinstance(self.states, Exception):
            raise self.states
        return self.states

    def _call(self, service, body):
        if self.failure == service:
            raise OSError("não aceitou")
        self.calls.append((service, body))

    def test_cada_caixa_do_seu_jeito(self):
        self.assertEqual(self.C.speak("Oi."), ["Echo da cozinha", "Caixa da sala"])
        self.assertEqual(self.calls, [("notify/send_message", {"entity_id": ["notify.echo_cozinha_speak"], "message": "Oi."}),
                                         ("tts/speak", {"entity_id": "tts.google_pt_br", "media_player_entity_id": ["media_player.caixa_sala"], "message": "Oi.", "language": "pt-br", "cache": False})])
        self.op["falar_sino"], self.op["falar_onde"] = True, ["notify.echo_cozinha_speak"]
        self.C.speak("Oi.")
        self.assertEqual(self.calls[-1][1]["entity_id"], ["notify.echo_cozinha_announce"], "com o sininho, a que anuncia")

    def test_a_que_falha_nao_cala_as_outras(self):
        self.failure = "notify/send_message"
        self.assertEqual(self.C.speak("Oi."), ["Caixa da sala"])
        self.assertIn("não aceitou", self.logs[-1])
        self.op["falar_onde"] = ["notify.echo_quarto_falar"]
        self.assertEqual((self.C.speak("Oi."), len(self.calls)), ([], 1), "a que está sem resposta fica de fora")

    def test_a_lista_fica_guardada_por_5_minutos(self):
        self.C.view()
        self.C.view()
        self.assertEqual(self.read_items, 1)
        self.rel = 301
        self.C.view()
        self.assertEqual(self.read_items, 2)
        self.op["falar_onde"] = ["notify.que_mudou"]
        self.assertEqual((self.C.speak("Oi."), self.read_items), ([], 3), "a que sumiu olha a casa de novo")

    def test_quando_fala(self):
        self.assertTrue(self.C.speech("remedio"))
        for change in ({"falar_on": False}, {"falar_onde": []}, {"falar_que": ["ronda"]}):
            with mock.patch.dict(self.op, change):
                self.assertFalse(self.C.speech("remedio"), change)
        self.when = datetime(2026, 12, 26, 23, 0)
        self.assertFalse(self.C.speech("remedio"), "no silêncio, quieta")
        self.assertEqual((self.C.say("remedio", "Oi."), self.C.say("ronda", "")), ([], []))
        self.assertEqual(self.calls, [])

    def test_o_remedio_e_falado_uma_vez(self):
        L = [medicine("atrasado 5 min · Ana")]
        self.C.medicines(L)
        self.C.medicines([medicine("atrasado 10 min · Ana")])
        self.assertEqual([c[1]["message"] for c in self.calls if c[0] == "notify/send_message"], ["Está na hora do remédio da manhã de Ana."])
        self.C.medicines([medicine("atrasado 15 min · Ana"), medicine("atrasado 5 min · Ana", "Outro")])
        self.assertEqual(len(self.calls), 4, "o segundo que atrasou, sim")
        self.C.medicines([])
        self.C.medicines(L)
        self.assertEqual(len(self.calls), 6, "tomado e atrasado de novo, é outra dose")
        self.assertNotIn("inventado", " ".join(self.logs))
        self.assertIn("Falei o remédio atrasado em: Echo da cozinha, Caixa da sala", self.logs)

    def test_o_remedio_que_a_caixa_nao_aceitou_tenta_de_novo(self):
        self.states = OSError("fora do ar")
        self.C.medicines([medicine("atrasado 5 min · Ana")])
        self.assertEqual(self.calls, [])
        self.states = STATES
        self.C.medicines([medicine("atrasado 10 min · Ana")])
        self.assertEqual(len(self.calls), 2)

    def test_a_ronda_atrasada_uma_vez_por_dia(self):
        texts = []
        t = lambda: texts.append(1) or "A cozinha está sem ronda há mais de 30 dias."  # noqa: E731
        self.assertEqual(self.C.late_round("09:30", t), [])
        self.assertEqual(texts, [], "antes da hora, nem olha")
        self.when = datetime(2026, 12, 26, 9, 31)
        self.assertEqual(self.C.late_round("09:30", t), ["Echo da cozinha", "Caixa da sala"])
        self.assertEqual(self.C.late_round("09:30", t), [])
        self.assertEqual((len(texts), len(self.calls)), (1, 2))
        self.when = datetime(2026, 12, 27, 9, 31)
        self.assertEqual(self.C.late_round("09:30", lambda: ""), [], "nada atrasado")
        self.assertEqual(self.C.late_round("09:30", t), [], "e o dia fica visto")

    def test_a_ronda_que_ninguem_ouviu_tenta_por_duas_horas(self):
        self.op["falar_onde"] = ["notify.echo_quarto_falar"]
        for sec, seen in ((0, False), (3600, False), (7200, True)):
            self.rel = sec
            self.assertEqual(self.C.late_round("08:00", lambda: "Atrasada."), [])
            self.assertEqual(os.path.exists(self.C.file), seen, sec)

    def test_testar(self):
        self.when = datetime(2026, 12, 26, 23, 0)
        self.assertEqual(self.C.testar(), ["Echo da cozinha", "Caixa da sala"])
        self.assertEqual(self.calls[0][1]["message"], M.TEST)
        for change, sentence in (({"falar_onde": []}, "Escolha uma caixa."), ({"falar_onde": ["notify.echo_quarto_falar"]}, "A caixa não respondeu")):
            with mock.patch.dict(self.op, change), self.assertRaisesRegex(ValueError, sentence):
                self.C.testar()
        self.states = OSError("fora do ar")
        with self.assertRaisesRegex(ValueError, "O Home Assistant não respondeu"):
            self.C.testar()


class InServer(Base):
    WHERE = ["notify.echo_da_cozinha_speak"]

    def setUp(self):
        super().setUp()
        self.spoken_list = []
        for where, name, v in ((S, "TOKEN", "t"), (S.SPEAKERS, "say", lambda kind, text: self.spoken_list.append((kind, text)) or ["Echo"]), (S.SPEAKERS, "view", lambda force=False: S.SAMPLE_SPEAKERS)):
            p = mock.patch.object(where, name, v)
            p.start()
            self.addCleanup(p.stop)

    def test_a_config(self):
        c = S.load_config()
        self.assertEqual((c["falar_on"], c["falar_onde"], c["falar_que"], c["falar_sino"], c["falar_de"], c["falar_ate"]), (False, [], ["remedio", "ronda"], False, "22:00", "07:00"))
        S.save_config({"falar_on": True, "falar_onde": self.WHERE * 2, "falar_que": ["ronda_atrasada", "remedio"], "falar_sino": True, "falar_de": "23:15", "falar_ate": "06:40"})
        c = S.load_config()
        self.assertEqual((c["falar_on"], c["falar_onde"], c["falar_que"], c["falar_sino"], c["falar_de"], c["falar_ate"]), (True, self.WHERE, ["remedio", "ronda_atrasada"], True, "23:15", "06:40"))
        self.assertEqual(S.app_state()["caixas"], {"on": True, "onde": self.WHERE, "que": ["remedio", "ronda_atrasada"], "sino": True, "de": "23:15", "ate": "06:40"})
        S.save_config({"falar_de": "", "falar_ate": ""})
        self.assertEqual((S.load_config()["falar_de"], S.load_config()["falar_ate"]), ("", ""))
        for bad in ({"falar_on": 1}, {"falar_onde": "notify.x"}, {"falar_onde": ["light.sala"]}, {"falar_que": ["dinheiro"]}, {"falar_de": "22:00"}, {"falar_de": "25:00", "falar_ate": "07:00"}, {"falar_de": "07:00", "falar_ate": "07:00"}):
            with self.assertRaises(ValueError, msg=bad):
                S.save_config(bad)

    def test_a_volta(self):
        S.save_config({"falar_on": True, "falar_onde": self.WHERE, "falar_que": list(M.KINDS), "falar_de": "", "falar_ate": ""})
        seen_items = []
        with mock.patch.object(S, "cronologia_now", lambda: [medicine("atrasado 5 min · Ana")]), mock.patch.object(S.SPEAKERS, "medicines", seen_items.append), \
                mock.patch.object(S.SPEAKERS, "late_round", lambda time, text: seen_items.append((time, text()))), mock.patch.object(S, "enabled_rounds", lambda c=None: True), \
                mock.patch.object(S, "check_rounds", lambda: [{"ronda": "casa", "nome": "Ronda da casa", "onde": "Sala", "prazo": 30}]):
            S.speak_on_speakers()
            self.assertEqual(len(seen_items), 2)
            self.assertEqual(seen_items[1], ("09:00", "Sala está sem ronda há mais de 30 dias."))
            S.save_config({"falar_on": False})
            S.speak_on_speakers()
            self.assertEqual(len(seen_items), 2, "desligado, nem pergunta")
        with mock.patch.object(S, "cronologia_now", lambda: None), mock.patch.object(S.SPEAKERS, "medicines", seen_items.append):
            S.save_config({"falar_on": True})
            S.speak_on_speakers()
        self.assertEqual(len(seen_items), 2, "o CronologIA fora do ar não esquece o que já foi falado")

    def test_no_laco_de_5_em_5_minutos(self):
        did_call, nothing_val, sleep = threading.Event(), lambda *a, **k: None, mock.Mock(side_effect=[None, None, None, StopIteration])
        other_ones = {k: nothing_val for k in ("sensors_iteration", "notify_rounds", "notify_summary", "check_rounds", "clear_stale_conversations", "check_models", "auto_backup", "watch_apps", "check_urgent")}
        with mock.patch.multiple(S, speak_on_speakers=did_call.set, **other_ones), mock.patch.object(S.time, "sleep", sleep), self.assertRaises(StopIteration):
            S.sensors_loop()
        self.assertTrue(did_call.wait(5))

    def test_o_cronologia(self):
        app = {"app": "cronologia", "nome": "CronologIA"}
        with mock.patch.object(S.APPS, "item_list", lambda: [app]), mock.patch.object(S.APPS, "tools", lambda a, *x: {"ferramentas": [{"nome": "agora"}]}):
            for response, v in ((json.dumps({"linhas": [medicine("atrasado 5 min")], "total": 1}), [medicine("atrasado 5 min")]), ("nada", None), ("[]", None)):
                with mock.patch.object(S.APPS, "use", lambda *a, **k: response):  # noqa: B023
                    self.assertEqual(S.cronologia_now(), v)
            with mock.patch.object(S.APPS, "use", mock.Mock(side_effect=OSError("fora"))):
                self.assertIsNone(S.cronologia_now())
        with mock.patch.object(S.APPS, "item_list", lambda: []):
            self.assertIsNone(S.cronologia_now())

    def test_a_ronda_que_acaba(self):
        with mock.patch.object(S, "check_rounds", lambda: [{"ronda": "casa", "nome": "Ronda da casa", "onde": "Sala"}, {"ronda": "manha", "nome": "Rotina da manhã", "onde": ""}]):
            S.round_ended("casa", "Cozinha", {"nome": "Ana"})
        self.assertEqual(self.spoken_list, [("ronda", "Ronda da casa concluída por Ana: Cozinha. Ainda atrasadas: Sala e Rotina da manhã.")])

    def test_as_rotas(self):
        with mock.patch.object(S.APPS, "item_list", lambda: [{"app": "cronologia"}]):
            v = S.speakers_screen()
        self.assertEqual(v["caixas"][0], {"id": "notify.echo_da_cozinha_speak", "nome": "Echo da cozinha", "tipo": "alexa", "sino": True, "fora": False, "outra": False})
        self.assertEqual((v["voz"], v["pode"][0]), (True, "remedio"))
        with mock.patch.object(S.SPEAKERS, "view", mock.Mock(side_effect=OSError("fora"))), self.assertRaisesRegex(ValueError, "O Home Assistant não respondeu"):
            S.speakers_screen()

    def test_pelas_ias(self):
        S.change_options({"falar_nas_caixas": True, "caixas": ["echo da COZINHA"], "caixas_falam": ["remedio"], "caixas_silencio": "23:00-06:30", "caixas_sininho": True})
        v = json.loads(S.options_text())
        self.assertEqual((v["falar_nas_caixas"], v["caixas"], v["caixas_falam"], v["caixas_silencio"], v["caixas_sininho"]), (True, ["Echo da cozinha"], ["remedio"], "23:00-06:30", True))
        r = S.change_options({"caixas_silencio": "nunca", "caixas": [], "caixas_falam": []})
        self.assertEqual(r, "Opções mudadas: as caixas que falam: nenhuma; as caixas falam nada; as caixas sem horário de silêncio.")
        self.assertEqual(json.loads(S.options_text())["caixas_silencio"], "nunca")
        with self.assertRaisesRegex(ValueError, "não achei «Varanda» .Echo da cozinha, Caixa da sala."):
            S.change_options({"caixas": ["Varanda"]})
        with self.assertRaises(ValueError):
            S.change_options({"caixas": "Echo"})
        S.save_config({"falar_onde": self.WHERE})
        with mock.patch.object(S.SPEAKERS, "view", mock.Mock(side_effect=OSError("fora"))):
            self.assertEqual(json.loads(S.options_text())["caixas"], self.WHERE)


if __name__ == "__main__":
    unittest.main()
