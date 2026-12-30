"""Falar nas caixas da casa: quais são as caixas, a voz, o que é falado (nunca o nome do remédio), o silêncio, o que não se repete e as rotas. Casa
inventada (Ana, Beto), sem Home Assistant de verdade."""
import json
import os
import threading
import unittest
from datetime import datetime
import unittest.mock as mock

from tests.base import pasta_temp
from tests.test_rounds import Base, S

from integrations import house_speakers as M


def est(i, nome, estado="unknown", **a):
    return {"entity_id": i, "state": estado, "attributes": {"friendly_name": nome, **a}}


def reg(i, plataforma, chave="", aparelho="", **mais):
    return {"entity_id": i, "platform": plataforma, "device_id": aparelho, "unique_id": f"SERIE-{chave}", "original_name": {"speak": "Speak", "announce": "Announce"}.get(chave), **mais}


ESTADOS = [est("notify.echo_cozinha_speak", "Echo da cozinha Speak", "2026-12-26T10:00:00"), est("notify.echo_cozinha_announce", "Echo da cozinha Announce", supported_features=1),
           est("notify.echo_quarto_falar", "Echo do quarto Falar", "unavailable"), est("notify.todas_announce", "Todas as caixas Announce"),
           est("media_player.echo_cozinha", "Echo da cozinha", "idle", supported_features=512 | 4), est("media_player.caixa_sala", "Caixa da sala", "idle", supported_features=512 | 4, device_class="speaker"), est("media_player.som_quintal", "Som do quintal", "idle", supported_features=512),
           est("notify.celular_da_ana", "Celular da Ana", supported_features=1), est("notify.robo_do_chat", "Robô do chat"), est("media_player.anuncia", "Anuncia", "idle", supported_features=512 | 1 << 20),
           est("media_player.tv_sala", "TV da sala", "on", supported_features=512, device_class="tv"), est("media_player.musica_da_ana", "Música da Ana", "idle", supported_features=512),
           est("media_player.radio", "Rádio", "idle", supported_features=4), est("media_player.escondida", "Escondida", "idle", supported_features=512), est("light.sala", "Luz", "on")]
REGISTRO = [reg("notify.echo_cozinha_speak", "alexa_devices", "speak", "d1", translation_key="speak"), reg("notify.echo_cozinha_announce", "alexa_devices", "announce", "d1", translation_key="announce"),
            reg("notify.echo_quarto_falar", "alexa_devices", "speak", "d2", name="Falar"), reg("notify.todas_announce", "alexa_devices", "announce", "d3"),
            reg("notify.ja_saiu_speak", "alexa_devices", "speak", "d4"), reg("notify.escondida", "alexa_devices", "speak", "d5", hidden_by="user"), reg("sensor.echo", "alexa_devices", "speak", "d1"),
            reg("media_player.echo_cozinha", "alexa_devices", "", "d1"), reg("media_player.caixa_sala", "cast", "", "d6"), reg("media_player.musica_da_ana", "spotify", "", "d7"), reg("notify.celular_da_ana", "mobile_app", "", "d8"), reg("device_tracker.celular_da_ana", "mobile_app", "", "d8"), reg("notify.robo_do_chat", "bate_papo", "", "d9"),
            reg("media_player.escondida", "cast", hidden_by="user"), "lixo", {}]
APARELHOS = [{"id": "d7", "entry_type": "service"}, {"id": "d9", "entry_type": "service"}, {"id": "d1", "entry_type": None}, "lixo"]
VOZES = [{"engine_id": "tts.em_ingles", "supported_languages": []}, {"engine_id": "google_translate", "name": "Google", "supported_languages": ["pt-BR"], "deprecated": True},
         {"engine_id": "tts.google_pt_br", "supported_languages": ["pt-br", "pt"]}, None]


def remedio(detalhe, texto="Remédio inventado", **mais):
    return {"texto": texto, "detalhe": detalhe, "tom": "atrasado", "tipo": "remedio", **mais}


class Quais(unittest.TestCase):
    def test_as_caixas_da_casa(self):
        v = M.listar([*ESTADOS, "lixo"], REGISTRO, True, APARELHOS)
        self.assertEqual([(x["nome"], x["tipo"], x.get("sino"), x.get("fora"), x.get("outra", False)) for x in v],
                         [("Anuncia", "voz", None, None, False), ("Caixa da sala", "voz", None, None, False), ("Echo da cozinha", "alexa", "notify.echo_cozinha_announce", None, False),
                          ("Echo do quarto", "alexa", None, True, True), ("Som do quintal", "voz", None, None, True)],
                         "sem a TV, a conta de música, o que não toca arquivo, o grupo de todas as caixas, o celular, o robô do chat e as escondidas")
        other = [dict(r, platform="qualquer_uma") if isinstance(r, dict) and r else r for r in REGISTRO]
        self.assertEqual(M.listar(ESTADOS, other, True, APARELHOS), M.listar(ESTADOS, REGISTRO, True, APARELHOS), "o nome da integração não decide nada")
        group = M.listar([*ESTADOS, est("media_player.todas", "Todas as caixas", "idle", supported_features=512, device_class="speaker")], [*REGISTRO, reg("media_player.todas", "alexa_devices", "", "d3")], True, APARELHOS)
        self.assertEqual([x for x in group if x["nome"] == "Todas as caixas"], [{"id": "notify.todas_announce", "nome": "Todas as caixas", "tipo": "alexa", "outra": True}], "o grupo fala pela entidade dele, e só se a pessoa escolher")
        chosen = M.listar(ESTADOS, REGISTRO, True, APARELHOS, ["media_player.musica_da_ana", "media_player.som_quintal"])
        self.assertEqual([(x["nome"], x.get("outra")) for x in chosen if x["id"].startswith("media_player.")], [("Anuncia", None), ("Caixa da sala", None), ("Música da Ana", None), ("Som do quintal", None)], "a que a pessoa já usa fica")
        old = [dict(s, attributes={k: v for k, v in s["attributes"].items() if k != "supported_features"}) if str(s["entity_id"]).startswith("notify.") else s for s in ESTADOS]
        self.assertEqual(next(x for x in M.listar(old, REGISTRO, True, APARELHOS) if x["nome"] == "Echo da cozinha")["sino"], "notify.echo_cozinha_announce", "num Home Assistant que não diz o que a entidade aceita")
        mudo = [dict(s, state="unavailable") if s["entity_id"] == "notify.echo_cozinha_announce" else s for s in ESTADOS]
        self.assertNotIn("sino", next(x for x in M.listar(mudo, REGISTRO, True, APARELHOS) if x["nome"] == "Echo da cozinha"), "com as comunicações desligadas na Alexa, só a voz")
        self.assertEqual([x["nome"] for x in M.listar(ESTADOS, REGISTRO, False, APARELHOS)], ["Echo da cozinha", "Echo do quarto"], "sem a texto para fala, só os Echo")

    def test_o_nome_sem_o_da_voz(self):
        self.assertEqual(M._nome({"attributes": {}}, {"entity_id": "notify.echo_sala"}), "echo sala")
        self.assertEqual(M._nome({"attributes": {"friendly_name": "Speak"}}, {"entity_id": "notify.x"}), "Speak")
        self.assertEqual(M._nome({"attributes": {"friendly_name": "Sala Voz da Ana"}}, {"entity_id": "notify.x", "name": "Voz da Ana"}), "Sala")

    def test_a_voz(self):
        self.assertEqual(M.voz(VOZES), ("tts.google_pt_br", "pt-br"))
        self.assertEqual(M.voz(VOZES[:2]), ("google_translate", "pt-BR"))
        self.assertIsNone(M.voz([]))

    def test_o_silencio(self):
        h = lambda t: datetime.fromisoformat("2026-12-26T" + t)  # noqa: E731
        for t, de, ate, quieta in (("22:00", "22:00", "07:00", True), ("06:59", "22:00", "07:00", True), ("07:00", "22:00", "07:00", False), ("21:59", "22:00", "07:00", False),
                                   ("13:00", "12:30", "14:00", True), ("14:00", "12:30", "14:00", False), ("03:00", "", "", False), ("03:00", "05:00", "05:00", False)):
            self.assertIs(M.em_silencio(h(t), de, ate), quieta, (t, de, ate))


class Frases(unittest.TestCase):
    AGORA = datetime(2026, 12, 26, 8, 40)

    def test_os_remedios_sem_o_nome(self):
        linhas = [remedio("atrasado 35 min · Ana"), remedio("atrasado 40 min · Beto"), remedio("atrasado 1 h · Ana", "Outro")]
        itens = M.atrasados(linhas, self.AGORA)
        frase = M.frase_remedios(itens)
        self.assertEqual(frase, "Está na hora dos remédios da manhã de Ana e Beto.")
        self.assertNotIn("inventado", frase + json.dumps(itens, ensure_ascii=False))

    def test_um_remedio(self):
        for detalhe, hora, frase in (("atrasado 10 min · Ana", 8, "Está na hora do remédio da manhã de Ana."), ("atrasado 10 min", 13, "Está na hora do remédio da tarde."),
                                     ("atrasado 10 min · Todos", 20, "Está na hora do remédio da noite."), ("atrasado 1 h · Rex", 3, "Está na hora do remédio da noite de Rex."),
                                     ("atrasado 5 min · <break/>Ana", 9, "Está na hora do remédio da manhã de break/ Ana.")):
            self.assertEqual(M.frase_remedios(M.atrasados([remedio(detalhe)], datetime(2026, 12, 26, hora, 30))), frase)
        self.assertEqual(M.frase_remedios(M.atrasados([remedio("atrasado 5 min", "A"), remedio("atrasado 5 min", "B")], self.AGORA)), "Está na hora dos remédios da manhã.")
        self.assertEqual(M.frase_remedios(M.atrasados([remedio("atrasado 5 min · Ana", "A"), remedio("atrasado 5 min", "B")], self.AGORA)), "Está na hora dos remédios da manhã.")
        self.assertEqual(M.frase_remedios([{"de": "Ana", "periodo": "manhã"}, {"de": "Beto", "periodo": "tarde"}]), "Está na hora do remédio da manhã de Ana. Está na hora do remédio da tarde de Beto.")

    def test_o_que_nao_e_remedio_atrasado(self):
        fora = [remedio("atrasado 2 h · Ana"), remedio("atrasado 14 h"), remedio("acaba hoje · Ana"), remedio("agora · Ana", tom="hoje"), remedio("às 20:00", tom=""), remedio(None),
                {"texto": "Rotina", "detalhe": "atrasada 3 dias", "tom": "atrasado", "tipo": "rotina"}]
        self.assertEqual(M.atrasados(fora, self.AGORA), [], "a dose muito velha, o remédio que acaba e o que está na hora não são falados")
        self.assertEqual(M.atrasados(None, self.AGORA), [])

    def test_a_ronda(self):
        self.assertEqual(M.frase_ronda("Ronda da casa", "Cozinha", "Ana", ["Sala", "Quarto"]), "Ronda da casa concluída por Ana: Cozinha. Ainda atrasadas: Sala e Quarto.")
        self.assertEqual(M.frase_ronda("Rotina da manhã", "", "", []), "Rotina da manhã concluída.")
        self.assertEqual(M.frase_ronda("Ronda da casa", "Sala", "", list("ABCDEFG")), "Ronda da casa concluída: Sala. Ainda atrasadas: A, B, C, D, E e mais 2.")


class Falando(unittest.TestCase):
    def setUp(self):
        self.pasta = pasta_temp(self)
        self.op = {"falar_on": True, "falar_onde": ["notify.echo_cozinha_speak", "media_player.caixa_sala"], "falar_que": list(M.TIPOS), "falar_sino": False, "falar_de": "22:00", "falar_ate": "07:00"}
        self.quando, self.rel, self.chamadas, self.logs, self.falha, self.lidas = datetime(2026, 12, 26, 9, 0), 0.0, [], [], None, 0
        self.estados, self.vozes = ESTADOS, VOZES
        self.C = M.Caixas(os.path.join(self.pasta, "caixas.json"), opcoes=lambda: self.op, estados=self._estados, registro=lambda: REGISTRO, aparelhos=lambda: APARELHOS, motores=lambda: self.vozes,
                          chamar=self._chamar, log=lambda *a: self.logs.append(" ".join(map(str, a))), agora=lambda: self.quando, relogio=lambda: self.rel)

    def _estados(self):
        self.lidas += 1
        if isinstance(self.estados, Exception):
            raise self.estados
        return self.estados

    def _chamar(self, servico, corpo):
        if self.falha == servico:
            raise OSError("não aceitou")
        self.chamadas.append((servico, corpo))

    def test_cada_caixa_do_seu_jeito(self):
        self.assertEqual(self.C.falar("Oi."), ["Echo da cozinha", "Caixa da sala"])
        self.assertEqual(self.chamadas, [("notify/send_message", {"entity_id": ["notify.echo_cozinha_speak"], "message": "Oi."}),
                                         ("tts/speak", {"entity_id": "tts.google_pt_br", "media_player_entity_id": ["media_player.caixa_sala"], "message": "Oi.", "language": "pt-br", "cache": False})])
        self.op["falar_sino"], self.op["falar_onde"] = True, ["notify.echo_cozinha_speak"]
        self.C.falar("Oi.")
        self.assertEqual(self.chamadas[-1][1]["entity_id"], ["notify.echo_cozinha_announce"], "com o sininho, a que anuncia")

    def test_a_que_falha_nao_cala_as_outras(self):
        self.falha = "notify/send_message"
        self.assertEqual(self.C.falar("Oi."), ["Caixa da sala"])
        self.assertIn("não aceitou", self.logs[-1])
        self.op["falar_onde"] = ["notify.echo_quarto_falar"]
        self.assertEqual((self.C.falar("Oi."), len(self.chamadas)), ([], 1), "a que está sem resposta fica de fora")

    def test_a_lista_fica_guardada_por_5_minutos(self):
        self.C.ver()
        self.C.ver()
        self.assertEqual(self.lidas, 1)
        self.rel = 301
        self.C.ver()
        self.assertEqual(self.lidas, 2)
        self.op["falar_onde"] = ["notify.que_mudou"]
        self.assertEqual((self.C.falar("Oi."), self.lidas), ([], 3), "a que sumiu olha a casa de novo")

    def test_quando_fala(self):
        self.assertTrue(self.C.fala("remedio"))
        for muda in ({"falar_on": False}, {"falar_onde": []}, {"falar_que": ["ronda"]}):
            with mock.patch.dict(self.op, muda):
                self.assertFalse(self.C.fala("remedio"), muda)
        self.quando = datetime(2026, 12, 26, 23, 0)
        self.assertFalse(self.C.fala("remedio"), "no silêncio, quieta")
        self.assertEqual((self.C.dizer("remedio", "Oi."), self.C.dizer("ronda", "")), ([], []))
        self.assertEqual(self.chamadas, [])

    def test_o_remedio_e_falado_uma_vez(self):
        L = [remedio("atrasado 5 min · Ana")]
        self.C.remedios(L)
        self.C.remedios([remedio("atrasado 10 min · Ana")])
        self.assertEqual([c[1]["message"] for c in self.chamadas if c[0] == "notify/send_message"], ["Está na hora do remédio da manhã de Ana."])
        self.C.remedios([remedio("atrasado 15 min · Ana"), remedio("atrasado 5 min · Ana", "Outro")])
        self.assertEqual(len(self.chamadas), 4, "o segundo que atrasou, sim")
        self.C.remedios([])
        self.C.remedios(L)
        self.assertEqual(len(self.chamadas), 6, "tomado e atrasado de novo, é outra dose")
        self.assertNotIn("inventado", " ".join(self.logs))
        self.assertIn("Falei o remédio atrasado em: Echo da cozinha, Caixa da sala", self.logs)

    def test_o_remedio_que_a_caixa_nao_aceitou_tenta_de_novo(self):
        self.estados = OSError("fora do ar")
        self.C.remedios([remedio("atrasado 5 min · Ana")])
        self.assertEqual(self.chamadas, [])
        self.estados = ESTADOS
        self.C.remedios([remedio("atrasado 10 min · Ana")])
        self.assertEqual(len(self.chamadas), 2)

    def test_a_ronda_atrasada_uma_vez_por_dia(self):
        textos = []
        t = lambda: textos.append(1) or "A cozinha está sem ronda há mais de 30 dias."  # noqa: E731
        self.assertEqual(self.C.ronda_atrasada("09:30", t), [])
        self.assertEqual(textos, [], "antes da hora, nem olha")
        self.quando = datetime(2026, 12, 26, 9, 31)
        self.assertEqual(self.C.ronda_atrasada("09:30", t), ["Echo da cozinha", "Caixa da sala"])
        self.assertEqual(self.C.ronda_atrasada("09:30", t), [])
        self.assertEqual((len(textos), len(self.chamadas)), (1, 2))
        self.quando = datetime(2026, 12, 27, 9, 31)
        self.assertEqual(self.C.ronda_atrasada("09:30", lambda: ""), [], "nada atrasado")
        self.assertEqual(self.C.ronda_atrasada("09:30", t), [], "e o dia fica visto")

    def test_a_ronda_que_ninguem_ouviu_tenta_por_duas_horas(self):
        self.op["falar_onde"] = ["notify.echo_quarto_falar"]
        for seg, visto in ((0, False), (3600, False), (7200, True)):
            self.rel = seg
            self.assertEqual(self.C.ronda_atrasada("08:00", lambda: "Atrasada."), [])
            self.assertEqual(os.path.exists(self.C.arq), visto, seg)

    def test_testar(self):
        self.quando = datetime(2026, 12, 26, 23, 0)
        self.assertEqual(self.C.testar(), ["Echo da cozinha", "Caixa da sala"])
        self.assertEqual(self.chamadas[0][1]["message"], M.TESTE)
        for muda, frase in (({"falar_onde": []}, "Escolha uma caixa."), ({"falar_onde": ["notify.echo_quarto_falar"]}, "A caixa não respondeu")):
            with mock.patch.dict(self.op, muda), self.assertRaisesRegex(ValueError, frase):
                self.C.testar()
        self.estados = OSError("fora do ar")
        with self.assertRaisesRegex(ValueError, "O Home Assistant não respondeu"):
            self.C.testar()


class NoServidor(Base):
    ONDE = ["notify.echo_da_cozinha_speak"]

    def setUp(self):
        super().setUp()
        self.ditos = []
        for onde, nome, v in ((S, "TOKEN", "t"), (S.CAIXAS, "dizer", lambda tipo, texto: self.ditos.append((tipo, texto)) or ["Echo"]), (S.CAIXAS, "ver", lambda forcar=False: S.CAIXAS_EXEMPLO)):
            p = mock.patch.object(onde, nome, v)
            p.start()
            self.addCleanup(p.stop)

    def test_a_config(self):
        c = S.ler_config()
        self.assertEqual((c["falar_on"], c["falar_onde"], c["falar_que"], c["falar_sino"], c["falar_de"], c["falar_ate"]), (False, [], ["remedio", "ronda"], False, "22:00", "07:00"))
        S.salvar_config({"falar_on": True, "falar_onde": self.ONDE * 2, "falar_que": ["ronda_atrasada", "remedio"], "falar_sino": True, "falar_de": "23:15", "falar_ate": "06:40"})
        c = S.ler_config()
        self.assertEqual((c["falar_on"], c["falar_onde"], c["falar_que"], c["falar_sino"], c["falar_de"], c["falar_ate"]), (True, self.ONDE, ["remedio", "ronda_atrasada"], True, "23:15", "06:40"))
        self.assertEqual(S.estado()["caixas"], {"on": True, "onde": self.ONDE, "que": ["remedio", "ronda_atrasada"], "sino": True, "de": "23:15", "ate": "06:40"})
        S.salvar_config({"falar_de": "", "falar_ate": ""})
        self.assertEqual((S.ler_config()["falar_de"], S.ler_config()["falar_ate"]), ("", ""))
        for ruim in ({"falar_on": 1}, {"falar_onde": "notify.x"}, {"falar_onde": ["light.sala"]}, {"falar_que": ["dinheiro"]}, {"falar_de": "22:00"}, {"falar_de": "25:00", "falar_ate": "07:00"}, {"falar_de": "07:00", "falar_ate": "07:00"}):
            with self.assertRaises(ValueError, msg=ruim):
                S.salvar_config(ruim)

    def test_a_volta(self):
        S.salvar_config({"falar_on": True, "falar_onde": self.ONDE, "falar_que": list(M.TIPOS), "falar_de": "", "falar_ate": ""})
        vistos = []
        with mock.patch.object(S, "cronologia_agora", lambda: [remedio("atrasado 5 min · Ana")]), mock.patch.object(S.CAIXAS, "remedios", vistos.append), \
                mock.patch.object(S.CAIXAS, "ronda_atrasada", lambda hora, texto: vistos.append((hora, texto()))), mock.patch.object(S, "rondas_ligadas", lambda c=None: True), \
                mock.patch.object(S, "conferir_rondas", lambda: [{"ronda": "casa", "nome": "Ronda da casa", "onde": "Sala", "prazo": 30}]):
            S.falar_nas_caixas()
            self.assertEqual(len(vistos), 2)
            self.assertEqual(vistos[1], ("09:00", "Sala está sem ronda há mais de 30 dias."))
            S.salvar_config({"falar_on": False})
            S.falar_nas_caixas()
            self.assertEqual(len(vistos), 2, "desligado, nem pergunta")
        with mock.patch.object(S, "cronologia_agora", lambda: None), mock.patch.object(S.CAIXAS, "remedios", vistos.append):
            S.salvar_config({"falar_on": True})
            S.falar_nas_caixas()
        self.assertEqual(len(vistos), 2, "o CronologIA fora do ar não esquece o que já foi falado")

    def test_no_laco_de_5_em_5_minutos(self):
        chamou, nada, sono = threading.Event(), lambda *a, **k: None, mock.Mock(side_effect=[None, None, None, StopIteration])
        outras = {k: nada for k in ("rodada_sensores", "avisar_rondas", "avisar_resumo", "conferir_rondas", "limpar_conversas_velhas", "conferir_modelos", "backup_sozinho", "vigiar_apps", "conferir_urgente")}
        with mock.patch.multiple(S, falar_nas_caixas=chamou.set, **outras), mock.patch.object(S.time, "sleep", sono), self.assertRaises(StopIteration):
            S.laco_sensores()
        self.assertTrue(chamou.wait(5))

    def test_o_cronologia(self):
        app = {"app": "cronologia", "nome": "CronologIA"}
        with mock.patch.object(S.APPS, "lista", lambda: [app]), mock.patch.object(S.APPS, "ferramentas", lambda a, *x: {"ferramentas": [{"nome": "agora"}]}):
            for resposta, v in ((json.dumps({"linhas": [remedio("atrasado 5 min")], "total": 1}), [remedio("atrasado 5 min")]), ("nada", None), ("[]", None)):
                with mock.patch.object(S.APPS, "usar", lambda *a, **k: resposta):  # noqa: B023
                    self.assertEqual(S.cronologia_agora(), v)
            with mock.patch.object(S.APPS, "usar", mock.Mock(side_effect=OSError("fora"))):
                self.assertIsNone(S.cronologia_agora())
        with mock.patch.object(S.APPS, "lista", lambda: []):
            self.assertIsNone(S.cronologia_agora())

    def test_a_ronda_que_acaba(self):
        with mock.patch.object(S, "conferir_rondas", lambda: [{"ronda": "casa", "nome": "Ronda da casa", "onde": "Sala"}, {"ronda": "manha", "nome": "Rotina da manhã", "onde": ""}]):
            S.ronda_acabou("casa", "Cozinha", {"nome": "Ana"})
        self.assertEqual(self.ditos, [("ronda", "Ronda da casa concluída por Ana: Cozinha. Ainda atrasadas: Sala e Rotina da manhã.")])

    def test_as_rotas(self):
        with mock.patch.object(S.APPS, "lista", lambda: [{"app": "cronologia"}]):
            v = S.caixas_tela()
        self.assertEqual(v["caixas"][0], {"id": "notify.echo_da_cozinha_speak", "nome": "Echo da cozinha", "tipo": "alexa", "sino": True, "fora": False, "outra": False})
        self.assertEqual((v["voz"], v["pode"][0]), (True, "remedio"))
        with mock.patch.object(S.CAIXAS, "ver", mock.Mock(side_effect=OSError("fora"))), self.assertRaisesRegex(ValueError, "O Home Assistant não respondeu"):
            S.caixas_tela()

    def test_pelas_ias(self):
        S.mudar_opcoes({"falar_nas_caixas": True, "caixas": ["echo da COZINHA"], "caixas_falam": ["remedio"], "caixas_silencio": "23:00-06:30", "caixas_sininho": True})
        v = json.loads(S.texto_opcoes())
        self.assertEqual((v["falar_nas_caixas"], v["caixas"], v["caixas_falam"], v["caixas_silencio"], v["caixas_sininho"]), (True, ["Echo da cozinha"], ["remedio"], "23:00-06:30", True))
        r = S.mudar_opcoes({"caixas_silencio": "nunca", "caixas": [], "caixas_falam": []})
        self.assertEqual(r, "Opções mudadas: as caixas que falam: nenhuma; as caixas falam nada; as caixas sem horário de silêncio.")
        self.assertEqual(json.loads(S.texto_opcoes())["caixas_silencio"], "nunca")
        with self.assertRaisesRegex(ValueError, "não achei «Varanda» .Echo da cozinha, Caixa da sala."):
            S.mudar_opcoes({"caixas": ["Varanda"]})
        with self.assertRaises(ValueError):
            S.mudar_opcoes({"caixas": "Echo"})
        S.salvar_config({"falar_onde": self.ONDE})
        with mock.patch.object(S.CAIXAS, "ver", mock.Mock(side_effect=OSError("fora"))):
            self.assertEqual(json.loads(S.texto_opcoes())["caixas"], self.ONDE)


if __name__ == "__main__":
    unittest.main()
