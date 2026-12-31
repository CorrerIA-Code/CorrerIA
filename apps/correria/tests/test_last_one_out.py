"""Saiu e esqueceu ligado. A casa (Ana, Beto, Carla, Davi), os relógios, os celulares e o Home Assistant são de mentira; nada dorme de verdade."""
import json
import os
import threading
import unittest
from datetime import datetime, timedelta
import unittest.mock as mock

from tests.base import temp_folder, BOARD
from tests.test_rounds import Base, S

M, Q = S.last_one_out, BOARD


def est(eid, state, name="", **a):
    return {"entity_id": eid, "state": state, "attributes": {"friendly_name": name or eid, **a}}


LIGHT = est("light.sala", "on", "Luz da sala")
AIR = est("climate.quarto", "cool", "Ar do quarto")
DIALOG = est("binary_sensor.janela", "on", "Janela da sala", device_class="window")
HOME = [LIGHT, AIR, DIALOG, est("light.cozinha", "off", "Luz da cozinha"), est("weather.casa", "sunny", supported_features=2)]


class InWords(unittest.TestCase):
    def test_quem_esta_em_casa(self):
        q = M.who(json.dumps([["Ana", "home", 1], ["Beto", "Trabalho", 1], ["Carla", "unknown", 2], ["Davi", "unknown", 0]]))
        self.assertEqual(q, {"em": ["Ana"], "fora": ["Beto"], "mudas": ["Carla"], "sem": ["Davi"]})
        has = lambda *g: M.has_people(M.who([list(x) for x in g]))  # noqa: E731
        self.assertIs(has(("Ana", "home", 1), ("Beto", "unavailable", 1)), True)
        self.assertIs(has(("Ana", "not_home", 1), ("Beto", "Trabalho", 1), ("Davi", "unknown", 0)), False)
        self.assertIsNone(has(("Ana", "not_home", 1), ("Beto", "unknown", 1)), "sem notícia do Beto, não dá para dizer que está vazia")
        self.assertIsNone(has(("Davi", "unknown", 0)), "ninguém com localização")
        self.assertIsNone(has())
        for bad in ("não é json", "{}x", "[1]", "[[1]]", "null", None, 3):
            self.assertIsNone(M.who(bad))
        self.assertIsNone(M.has_people(None))

    def test_o_que_conta(self):
        home = HOME + [est("light.todas", "on", entity_id=["light.sala"]), est("fan.teto", "on", "Teto"), est("fan.outro", "off"), est("climate.sala", "unavailable"), est("climate.escritorio", "off"),
                       est("lock.frente", "unlocked", "Porta da frente"), est("cover.garagem", "open", "Garagem", device_class="garage"), est("cover.cortina", "open", "Cortina", device_class="curtain"),
                       est("media_player.tv", "on", "TV da sala", device_class="tv"), est("media_player.echo", "playing", "Echo"), est("media_player.radio", "idle", "Rádio"), est("switch.bomba", "on")]
        ids = lambda account, outside=(): [x["id"] for x in M.things(home, account, outside)]  # noqa: E731
        self.assertEqual(ids(M.KINDS), ["light.sala", "climate.quarto", "fan.teto", "cover.garagem", "binary_sensor.janela", "lock.frente", "media_player.echo", "media_player.tv"])
        self.assertEqual(ids(("ar",)), ["climate.quarto", "fan.teto"])
        self.assertEqual(ids(("chuva",)), [])
        self.assertEqual(ids(("luzes", "tv"), ["light.sala", "media_player.tv"]), ["media_player.echo"], "o que pode ficar ligado sai")
        self.assertEqual([x["id"] for x in M.get_wet(M.things(home, ("aberturas",)))], ["binary_sensor.janela"], "pela garagem e pela fechadura, não chove dentro")

    def test_as_frases(self):
        f = lambda name, eid="light.x", how="acesa", kind="luzes", dc="": M.sentence({"id": eid, "nome": name, "como": how, "tipo": kind, "dc": dc})  # noqa: E731
        for args, waits in ((("Luz da sala",), "a luz da sala acesa"), (("Luzes da varanda",), "as luzes da varanda acesas"), (("Spots  da cozinha",), "os spots da cozinha acesos"),
                             (("Abajur",), "o abajur aceso"), (("LED da estante",), "o LED da estante aceso"), (("Varanda",), "a luz Varanda acesa"), (("Pés",), "a luz Pés acesa"),
                             (("Ar do quarto", "climate.x", "ligado", "ar"), "o ar do quarto ligado"), (("Quarto", "climate.x", "ligado", "ar"), "o ar Quarto ligado"), (("Teto", "fan.x", "ligado", "ar"), "o ventilador Teto ligado"),
                             (("Sala", "binary_sensor.x", "aberta", "aberturas", "window"), "a janela Sala aberta"), (("Fundos", "binary_sensor.x", "aberto", "aberturas", "opening"), "a porta Fundos aberta"),
                             (("Portão", "cover.x", "aberto", "aberturas", "gate"), "o portão aberto"), (("Porta da frente", "lock.x", "destrancada", "aberturas"), "a porta da frente destrancada"),
                             (("TV da sala", "media_player.x", "ligada", "tv", "tv"), "a TV da sala ligada"), (("Samsung", "media_player.x", "ligada", "tv", "tv"), "a TV Samsung ligada"), (("Echo", "media_player.x", "ligada", "tv"), "o som Echo ligado")):
            self.assertEqual(f(*args), waits)
        self.assertEqual(M.stayed(M.things(HOME, ("ar", "aberturas"))), "Ficou o ar do quarto ligado e a janela da sala aberta.")
        self.assertEqual(M.stayed(M.things(HOME, M.KINDS)), "Ficou a luz da sala acesa, o ar do quarto ligado e a janela da sala aberta.")
        five = [est(f"light.l{i}", "on", f"Luz {i}") for i in range(5)]
        self.assertEqual(M.stayed(M.things([*five, AIR], M.KINDS)), "Ficaram 5 luzes acesas e o ar do quarto ligado.")
        self.assertEqual(M.stayed(M.things([est("light.v", "on", "Luzes da varanda")], M.KINDS)), "Ficaram as luzes da varanda acesas.")
        self.assertEqual(M.stayed([]), "")
        self.assertEqual(M.teste(M.things([LIGHT], M.KINDS)), "Teste: se todos saíssem agora, ficaria a luz da sala acesa.")
        self.assertEqual(M.teste(M.things(five, M.KINDS)), "Teste: se todos saíssem agora, ficariam 5 luzes acesas.")
        self.assertEqual(M.teste([]), "Teste: se todos saíssem agora, nada ficaria ligado nem aberto.")

    def test_a_chuva(self):
        now = datetime(2026, 12, 26, 12, 30)
        time = lambda h, prob=None, cond="cloudy": {"datetime": (datetime(2026, 12, 26) + timedelta(hours=h)).astimezone().isoformat(), "condition": cond, **({} if prob is None else {"precipitation_probability": prob})}  # noqa: E731
        c = lambda hour_list=(), days=(), state="sunny": M.rain([est("weather.casa", state)], list(hour_list), list(days), now)  # noqa: E731
        self.assertEqual(c(state="pouring"), "Está chovendo")
        self.assertEqual(c([time(16, 80), time(15, 60), time(14, 40, "rainy")]), "Vai chover às 15h", "a primeira hora com a chance de metade ou mais")
        self.assertEqual(c([time(12, 90)]), "Vai chover daqui a pouco")
        self.assertEqual(c([time(14, None, "rainy")]), "Vai chover às 14h", "sem a chance, vale a condição")
        self.assertEqual((c([time(24, 90)]), c([time(11, 90)]), c([time(25, 90)])), ("Vai chover à meia-noite", "", ""), "nas próximas 12 horas")
        self.assertEqual(M.rain([est("weather.casa", "sunny")], [time(25, 90)], [], now + timedelta(hours=2)), "Vai chover à 1h")
        day = {"datetime": "2026-12-26T12:00:00", "condition": "rainy"}
        self.assertEqual(c(days=[3, {"datetime": "x"}, {"datetime": "2026-12-25", "condition": "rainy"}, day]), "Vai chover hoje")
        self.assertEqual(c([time(14, 10)], [day]), "", "com a previsão por hora, vale ela")
        self.assertEqual(c(days=[{**day, "precipitation_probability": 20}]), "")
        self.assertEqual(M.rain([LIGHT], [], [day], now), "", "sem a previsão no Home Assistant")


class OnLeave(unittest.TestCase):
    """A volta de minuto em minuto, com o relógio na mão."""
    FOLKS = [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["mobile_app_ana"]}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto", "celulares": ["mobile_app_beto"]},
             {"id": "person.davi", "nome": "Davi", "usuario": "", "celulares": ["mobile_app_davi"]}]

    def setUp(self):
        self.file = os.path.join(temp_folder(self), "saiu.json")
        self.c = {"saiu_aviso": True, "saiu_conta": list(M.KINDS), "saiu_para": ["person.ana"], "saiu_fora": []}
        self.t, self.time, self.where, self.home = 1000.0, datetime(2026, 12, 26, 12, 0), {"Ana": "home", "Beto": "home"}, [dict(x) for x in HOME]
        self.trips, self.deleted_rows, self.log, self.forecast, self.refusal, self.obeys = [], [], [], ([], []), False, True
        self.release = threading.Event()
        self.addCleanup(self.end)
        self.s = self.new_one()

    def end(self):
        self.time = datetime(2099, 1, 1)  # todo aviso venceu: ninguém mais ouve
        self.release.set()

    def new_one(self):
        return M.LastOneOut(self.file, options=lambda: self.c, folks=self.folks, states=lambda: self._home(), forecast=lambda e: self.forecast, people_list=lambda: self.FOLKS, do_send=self.do_send, delete=self.delete,
                       listen=self.listen, url=lambda: "/app/abc", log=lambda *a: self.log.append(" ".join(map(str, a))), clock=lambda: self.t, now=lambda: self.time, snooze=lambda s: None)

    def folks(self):
        if isinstance(self.where, Exception):
            raise self.where
        return json.dumps([[n, o, 1] for n, o in self.where.items()])

    def _home(self):
        if isinstance(self.home, Exception):
            raise self.home
        return self.home

    def do_send(self, cel, body):
        self.trips.append((cel, body))
        return not self.refusal

    def delete(self, lights):
        if isinstance(self.obeys, Exception):
            raise self.obeys
        self.deleted_rows.append(lights)
        if self.obeys:
            self.home = [dict(x, state="off") if x["entity_id"] in lights else x for x in self.home]

    def listen(self, is_ready, arrived, follows):
        is_ready()
        while follows() and not self.release.wait(0.01):
            pass

    def passes(self, minutes_count, **where):
        """Os minutos, um a um, com a casa como está; onde: quem mudou de lugar antes do primeiro."""
        if where:
            self.where = {**self.where, **where}
        for _ in range(minutes_count):
            self.s.back()
            self.t += 60
            self.time += timedelta(minutes=1)

    def texts(self):
        return [(x["title"].removeprefix("CorrerIA · "), x["message"]) if x["message"] != "clear_notification" else "tirou" for _, x in self.trips]

    ALL = ("🏠 Todos saíram", "Ficou a luz da sala acesa, o ar do quarto ligado e a janela da sala aberta.")

    def leaves(self):
        self.passes(1)
        self.passes(6, Ana="not_home", Beto="Trabalho")

    def test_o_ultimo_saiu(self):
        self.passes(2)
        self.passes(3, Ana="not_home")
        self.assertEqual(self.trips, [], "o Beto ainda está em casa")
        self.passes(5, Beto="Trabalho")
        self.assertEqual(self.trips, [], "ainda não deu 5 minutos")
        self.passes(1)
        self.assertEqual(self.texts(), [self.ALL])
        cel, body = self.trips[0]
        self.assertEqual((cel, body["data"]["tag"], body["data"]["url"], body["data"]["importance"]), ("mobile_app_ana", "correria-saiu", "/app/abc", "high"))
        self.assertRegex(json.dumps(body["data"]["actions"]), r'^\[\{"action": "CORRERIA_APAGAR_[0-9a-f]{32}", "title": "Apagar luzes"\}\]$')
        self.passes(200)
        self.assertEqual(len(self.trips), 1, "uma saída, um aviso")
        self.assertEqual(self.deleted_rows, [], "nada apaga sozinho")

    def test_quem_voltou_logo_nao_recebe_nada(self):
        self.passes(1)
        self.passes(2, Ana="not_home", Beto="not_home")
        self.passes(1, Ana="home")
        self.passes(4, Ana="not_home")
        self.assertEqual(self.trips, [], "a conta dos 5 minutos recomeçou")
        self.passes(2)
        self.assertEqual(len(self.trips), 1)

    def test_o_mesmo_aviso_nao_repete(self):
        self.leaves()
        self.passes(2, Ana="home")
        self.passes(8, Ana="not_home")
        self.assertEqual(self.texts(), [self.ALL], "voltou por 2 minutos e deixou tudo igual")
        self.passes(2, Ana="home")
        self.home.append(est("light.cozinha2", "on", "Abajur"))
        self.passes(8, Ana="not_home")
        self.assertEqual(self.texts()[1:], [("🏠 Todos saíram", "Ficou o abajur aceso, a luz da sala acesa, o ar do quarto ligado e a janela da sala aberta.")], "mas a luz que ela esqueceu na volta, sim")
        self.passes(2, Ana="home")
        self.home = [est("light.sala", "off")]
        self.passes(8, Ana="not_home")
        self.assertEqual(self.texts()[2:], ["tirou"], "apagou tudo na volta: o aviso sai do celular")

    def test_quem_voltou_para_ficar(self):
        self.leaves()
        self.passes(5, Ana="home")
        self.assertEqual(len(self.trips), 1)
        self.passes(1)
        self.assertEqual(self.trips[-1], ("mobile_app_ana", {"message": "clear_notification", "data": {"tag": "correria-saiu"}}))
        self.passes(20)
        self.assertEqual(len(self.trips), 2, "tira uma vez só")
        self.passes(7, Ana="not_home")
        self.assertEqual(self.texts()[2:], [self.ALL], "a próxima saída avisa de novo")

    def test_nada_ligado(self):
        self.home = [est("light.sala", "off", "Luz da sala")]
        self.leaves()
        self.assertEqual(self.trips, [])
        self.home = [LIGHT]
        self.passes(10)
        self.assertEqual(self.trips, [], "o que ligou depois (uma automação) não é de quem saiu")

    def test_a_casa_ja_vazia_e_o_home_assistant_reiniciando(self):
        self.where = {"Ana": "not_home", "Beto": "not_home"}
        self.passes(20)
        self.assertEqual(self.trips, [], "o CorrerIA abriu com a casa vazia")
        self.where = {"Ana": "home", "Beto": "home"}
        self.passes(3)
        for fell in (OSError("reiniciando"), {"Ana": "unavailable", "Beto": "unavailable"}, {"Ana": "unknown", "Beto": "not_home"}):
            self.where = fell
            self.passes(8)
        self.where = {"Ana": "not_home", "Beto": "not_home"}  # o rastreador do roteador começa sem ninguém
        self.passes(2)
        self.where = {"Ana": "home", "Beto": "home"}
        self.passes(3)
        self.assertEqual(self.trips, [])
        self.assertEqual(len(self.log), 1, self.log)
        self.assertIn("não consegui ver quem está em casa: reiniciando", self.log[0])

    def test_sem_noticia_de_alguem_nao_avisa(self):
        self.passes(2)
        self.passes(30, Ana="not_home", Beto="unknown")
        self.assertEqual(self.trips, [])
        self.passes(6, Beto="not_home")
        self.assertEqual(len(self.trips), 1, "a notícia chegou: os 5 minutos contam dali")

    def test_o_aviso_que_nao_foi_tenta_de_novo(self):
        self.refusal = True
        self.leaves()
        self.passes(3)
        self.assertEqual(len(self.trips), 4, "de minuto em minuto")
        self.assertIsNone(self.s.data()["aviso"])
        self.refusal = False
        self.passes(3)
        self.assertEqual(len(self.trips), 5)
        self.refusal = True
        self.passes(7, Ana="home")
        self.passes(90, Ana="not_home")
        n = len(self.trips)
        self.passes(10)
        self.assertEqual(len(self.trips), n, "por meia hora")

    def test_o_home_assistant_cai_na_hora_do_aviso(self):
        home, self.home = self.home, OSError("caiu")
        self.leaves()
        self.assertIn("o aviso não saiu: OSError('caiu')", self.log[0])
        self.home = home
        self.passes(1)
        self.assertEqual(self.texts(), [self.ALL])

    def test_quem_recebe(self):
        self.c["saiu_para"] = []
        self.leaves()
        self.assertEqual(self.trips, [])
        self.passes(7, Ana="home")
        self.c["saiu_para"] = ["person.ana", "person.beto", "person.davi"]
        self.passes(7, Ana="not_home")
        self.assertEqual([(cel, "actions" in x["data"]) for cel, x in self.trips], [("mobile_app_ana", True), ("mobile_app_beto", True), ("mobile_app_davi", False)], "sem login no Home Assistant, sem o botão")
        self.assertNotEqual(*(x["data"]["actions"][0]["action"] for _, x in self.trips[:2]))

    def test_sem_luz_acesa_sem_botao(self):
        self.home = [AIR]
        self.leaves()
        self.assertNotIn("actions", self.trips[0][1]["data"])
        self.assertIsNone(self.s.row, "sem botão, ninguém fica ouvindo")

    def test_a_chuva_na_saida(self):
        self.forecast = ([{"datetime": datetime(2026, 12, 26, 15).astimezone().isoformat(), "precipitation_probability": 70}], [])
        self.c["saiu_conta"] = ["chuva"]
        self.leaves()
        self.assertEqual(self.texts(), [("🏠 Todos saíram", "Ficou a janela da sala aberta. Vai chover às 15h.")], "só a chuva conta: a janela entra por causa dela")
        self.passes(200)
        self.assertEqual(len(self.trips), 1, "a chuva avisa uma vez por saída")

    def test_a_chuva_depois_da_saida(self):
        self.leaves()
        self.home = [dict(x, state="pouring") if x["entity_id"].startswith("weather.") else x for x in self.home]
        self.s = self.new_one()  # o CorrerIA reiniciou com a casa vazia
        self.passes(40)
        self.assertEqual(self.texts(), [self.ALL, ("🌧️ Está chovendo", "A casa está vazia. " + self.ALL[1])])
        self.passes(200)
        self.assertEqual(len(self.trips), 2)

    def test_sem_contar_a_chuva_ou_com_a_janela_fechada(self):
        self.forecast = ([], [{"datetime": "2026-12-26", "condition": "rainy"}])
        self.c["saiu_conta"] = ["luzes", "aberturas"]
        self.leaves()
        self.passes(70)
        self.assertEqual(self.texts(), [("🏠 Todos saíram", "Ficou a luz da sala acesa e a janela da sala aberta.")])
        self.c.update(saiu_conta=["luzes", "chuva"], saiu_fora=["binary_sensor.janela"])
        self.passes(70)
        self.assertEqual(len(self.trips), 1)

    def test_desligar_tira_o_aviso(self):
        self.leaves()
        self.c["saiu_aviso"] = False
        self.s.back()
        self.assertEqual(self.texts()[1:], ["tirou"])
        self.assertEqual(self.s.data(), {"saida": False, "chuva": False, "avisado": [], "aviso": None})
        self.c["saiu_aviso"] = True
        self.passes(20)
        self.assertEqual(len(self.trips), 2, "ligar com a casa vazia não avisa")

    def test_doze_horas_depois_o_aviso_sai(self):
        self.leaves()
        self.passes(12 * 60)
        self.assertEqual(self.texts()[1:], ["tirou"])

    def test_uma_volta_por_vez(self):
        with self.s.step:
            self.s.back()
            thread = threading.Thread(target=self.s.back, args=(True,))
            thread.start()
            self.assertIsNone(self.s.seen)
        thread.join(5)
        self.assertIs(self.s.seen, True, "a da chave que mudou espera a vez dela")
        with mock.patch.object(self.s, "_return", side_effect=ValueError("x")):
            self.s.back()
        self.assertIn("ValueError('x')", self.log[-1])

    # ---------- o botão
    def plays(self, i=-1, user_id="u-ana", action=None):
        """O toque no botão da i-ésima ida, como o Home Assistant conta."""
        done = []
        thread = threading.Thread  # A escuta que acabou bem nessa hora sobe outra, num fio de verdade: aqui dentro, ela não voltaria mais
        with_ = mock.patch.object(M.threading, "Thread", lambda target, args=(), daemon=None: thread(target=target, daemon=True) if target == self.s._loop_run else mock.Mock(start=lambda: done.append(target(*args))))
        with with_:
            was_valid = self.s.answer({"data": {"action": action or self.trips[i][1]["data"]["actions"][0]["action"]}, "context": {"user_id": user_id}})
        return was_valid

    def test_o_botao_apaga_as_luzes_do_aviso(self):
        self.c["saiu_para"] = ["person.ana", "person.beto"]
        self.leaves()
        self.home.append(est("light.externa", "on", "Luz externa"))  # acendeu sozinha depois: não estava no aviso
        self.assertTrue(self.plays(0))
        self.assertEqual(self.deleted_rows, [["light.sala"]])
        self.assertEqual(self.texts()[2:], [("💡 Luzes apagadas", "Ana apagou às 12:07. Ficou a luz externa acesa, o ar do quarto ligado e a janela da sala aberta.")] * 2, "e os dois celulares ficam sabendo")
        self.assertNotIn("actions", self.trips[-1][1]["data"])
        self.assertFalse(self.plays(0), "uma vez só")
        self.assertFalse(self.plays(1, "u-beto"), "nem no outro celular")
        self.assertEqual(len(self.deleted_rows), 1)

    def test_o_toque_que_nao_vale(self):
        self.leaves()
        for x in ({}, {"data": 1, "context": []}, {"data": {"action": "CORRERIA_APAGAR_" + "0" * 32}, "context": {"user_id": "u-ana"}}, {"data": {"action": "CORRERIA_SIM_" + "0" * 32}}):
            self.assertFalse(self.s.answer(x))
        self.assertFalse(self.plays(user_id="u-beto"), "o login de outra pessoa")
        self.assertIn("outro login", self.log[-1])
        self.time += timedelta(hours=13)
        self.assertFalse(self.plays(), "depois de 12 horas")
        self.assertEqual(self.deleted_rows, [])

    def test_alguem_ja_voltou(self):
        self.leaves()
        self.where["Beto"] = "home"
        self.assertTrue(self.plays())
        self.assertEqual((self.deleted_rows, self.texts()[-1]), ([], ("💡 Não apaguei", "Beto está em casa.")))

    def test_o_que_nao_apagou_volta_com_o_botao(self):
        self.leaves()
        self.obeys = False
        self.plays()
        self.assertEqual(self.texts()[-1], ("💡 Nem tudo apagou", "Ficou a luz da sala acesa."))
        self.obeys = OSError("fora")
        self.plays()
        self.assertEqual(self.texts()[-1], ("💡 As luzes não apagaram", "O Home Assistant não respondeu. Tente de novo."))
        self.obeys = True
        self.plays()
        self.assertEqual(self.texts()[-1], ("💡 Luzes apagadas", "Ana apagou às 12:07. Ficou o ar do quarto ligado e a janela da sala aberta."))
        self.assertEqual(self.deleted_rows, [["light.sala"]] * 2)

    def test_voltou_enquanto_apagava(self):
        self.leaves()
        with mock.patch.object(self.s, "delete", lambda lights: self.s._finished()):
            self.plays()
        self.assertEqual(self.texts()[-1], "tirou", "o aviso que saiu do celular não volta")

    def test_o_botao_vale_depois_de_o_app_reiniciar(self):
        self.leaves()
        self.s = self.new_one()
        self.passes(1)
        self.assertTrue(self.s.is_ready.wait(2), "e a escuta volta")
        self.assertTrue(self.plays(0))
        self.assertEqual(self.deleted_rows, [["light.sala"]])

    def test_a_escuta_que_cai_volta(self):
        times, came_back = [], threading.Event()

        def listen(is_ready, arrived, follows):
            times.append(follows())
            if len(times) < 4:
                raise OSError("caiu")
            is_ready()
            came_back.set()
            self.release.wait(5)
        with mock.patch.object(self.s, "listen", listen):
            self.leaves()
            self.assertTrue(came_back.wait(5))
            self.assertEqual(sum("a conexão com o Home Assistant caiu" in x for x in self.log), 1, "uma linha por queda")
            self.s._do_change(aviso=None)
            row = self.s.row
            self.release.set()
            row.join(5)
        self.assertIsNone(self.s.row)

    def test_o_arquivo_estragado(self):
        cleaned = {"saida": False, "chuva": False, "avisado": [], "aviso": None}
        for d in ("não é json", "[1]", json.dumps({"saida": 1, "avisado": 3, "aviso": {"ate": "x"}}), json.dumps({"avisado": [1], "aviso": 3})):
            with open(self.file, "w", encoding="utf-8") as f:
                f.write(d)
            self.assertEqual(self.new_one().data(), cleaned)
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump({"aviso": {"ate": 9e9, "luzes": ["light.a", "lock.b", 1], "celulares": {"mobile_app_a": {"u": "Ana"}, "../x": {}, "mobile_app_b": 3}, "segredos": {"0" * 32: "mobile_app_a", "1" * 32: "mobile_app_z", "x": "mobile_app_a"}}}, f)
        self.assertEqual(self.new_one().data()["aviso"], {"ate": 9e9, "luzes": ["light.a"], "celulares": {"mobile_app_a": {"u": "Ana"}, "mobile_app_b": {}}, "segredos": {"0" * 32: "mobile_app_a"}})
        with mock.patch.object(M.C, "_write_json", side_effect=OSError("disco cheio")):
            self.s._do_change(saida=True)
        self.assertIn("disco cheio", self.log[-1])


class InServer(Base):
    def setUp(self):
        super().setUp()
        self.sent_posts = []
        for p in (mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "people_with_phone", lambda force=False: OnLeave.FOLKS), mock.patch.object(S, "shortcut", lambda: "/app/abc"),
                  mock.patch.object(S, "ha_post", self.ha_post), mock.patch.object(S, "ha_get", lambda c, *a: HOME if c == "/states" else []),
                  mock.patch.object(S, "ha_text", lambda c, body, *a: json.dumps([["Ana", "home", 1], ["Beto", "unknown", 1], ["Davi", "unknown", 0]])), mock.patch.object(S, "board_states", lambda: (HOME, {}))):
            p.start()
            self.addCleanup(p.stop)

    def ha_post(self, full_path, body, timeout=0):
        self.sent_posts.append((full_path, body))
        if "get_forecasts" in full_path:
            if self.time is None:
                raise OSError("sem ela")
            return {"service_response": {"weather.casa": {"forecast": self.time}}}
        return {}

    def test_as_opcoes(self):
        c = S.load_config()
        self.assertEqual({k: c[k] for k in c if k.startswith("saiu_")}, {"saiu_aviso": False, "saiu_conta": list(M.KINDS), "saiu_para": [], "saiu_fora": []}, "de início, desligado")
        with mock.patch.object(S.EXIT, "back") as back:
            st, e = self.j("/api/config", {"saiu_aviso": True, "saiu_conta": ["chuva", "luzes"], "saiu_para": ["person.ana"], "saiu_fora": ["light.sala", "light.sala"]})
            self.assertEqual((st, e["avisos"]["saiu"]), (200, {"on": True, "conta": ["luzes", "chuva"], "para": ["person.ana"], "fora": ["light.sala"]}))
            for _ in range(200):
                if back.called:
                    break
                S.time.sleep(0.01)
            back.assert_called_once_with(True)
        many = [f"light.luz{n}" for n in range(120)]
        self.assertEqual(self.j("/api/config", {"saiu_fora": many})[1]["avisos"]["saiu"]["fora"], many, "nenhum aparelho escolhido some calado")
        self.assertEqual(self.j("/api/config", {"saiu_conta": ["gatos"]}), (400, {"erro": "O que conta: luzes, ar, aberturas, tv, chuva."}))
        self.assertEqual(self.j("/api/config", {"saiu_fora": ["<b>"]}), (400, {"erro": "O que pode ficar ligado: os aparelhos do Home Assistant."}))
        self.assertEqual(self.j("/api/config", {"saiu_conta": 3})[0], 400)
        S.write_config(dict(S.load_config(), saiu_conta=["x", "ar"], saiu_fora=["light.a", 3, "ruim"]))
        self.assertEqual((S.load_config()["saiu_conta"], S.load_config()["saiu_fora"]), (["ar"], ["light.a"]))
        self.assertNotIn("saiu.json", S.backups.FILES)

    def test_pela_conversa(self):
        with mock.patch.object(S.EXIT, "back"), mock.patch.object(S, "_people_by_names", lambda v, k: ["person.ana"]), mock.patch.object(S, "_names_of", lambda ids: ["Ana"] if ids else []):
            self.assertEqual(S.change_options({"aviso_saiu_e_esqueceu": True, "saiu_conta": ["luzes", "chuva"], "saiu_para": ["Ana"]}),
                             "Opções mudadas: o aviso ao sair de casa ligado; o aviso ao sair de casa para Ana; o aviso ao sair de casa conta as luzes, a chuva com janela aberta.")
            o = json.loads(S.options_text())
            self.assertEqual((o["aviso_saiu_e_esqueceu"], o["saiu_conta"], o["saiu_para"]), (True, ["luzes", "chuva"], ["Ana"]))
            self.assertIn("conta nada", S.change_options({"saiu_conta": []}))
            with self.assertRaises(ValueError):
                S.change_options({"saiu_conta": "luzes"})
        self.assertEqual(S.CHANGE_OPTIONS_F["entrada"]["properties"]["saiu_conta"]["items"]["enum"], list(M.KINDS))

    def test_a_tela(self):
        S.write_config(dict(S.load_config(), saiu_conta=["luzes", "chuva"], saiu_fora=["light.cozinha", "light.sala", "light.sumiu"]))
        self.assertEqual(self.j("/api/saiu"), (200, {"agora": [{"id": "light.sala", "nome": "Luz da sala", "tipo": "luzes"}, {"id": "binary_sensor.janela", "nome": "Janela da sala", "tipo": "aberturas"},
                                                               {"id": "light.cozinha", "nome": "Luz da cozinha", "tipo": ""}, {"id": "light.sumiu", "nome": "light.sumiu", "tipo": ""}],
                                                     "sem": ["Davi"], "mudas": ["Beto"], "ninguem": False}))
        with mock.patch.object(S, "ha_text", side_effect=OSError("fora")):
            self.assertEqual(set(self.j("/api/saiu")[1]), {"agora"}, "sem saber das pessoas, não inventa")
        with mock.patch.object(S, "board_states", lambda: ([], {})):
            self.assertEqual(self.j("/api/saiu"), (502, {"erro": "O Home Assistant não respondeu. Espere um pouco e tente de novo."}))

    def test_testar_no_meu_celular(self):
        S.write_config(dict(S.load_config(), saiu_fora=["climate.quarto"]))
        self.assertEqual(self.j("/api/saiu/testar", {}), (200, {"ok": True, "celulares": 1}))
        (full_path, body), = self.sent_posts
        self.assertEqual((full_path, body["title"], body["message"], "actions" in body["data"]),
                         ("/services/notify/mobile_app_ana", "CorrerIA · 🏠 Todos saíram", "Teste: se todos saíssem agora, ficaria a luz da sala acesa e a janela da sala aberta.", False))
        with mock.patch.object(S, "send_notice", lambda *a, **k: 0):
            self.assertEqual(self.j("/api/saiu/testar", {}), (400, {"erro": "O Home Assistant não aceitou o aviso."}))

    def test_a_previsao(self):
        self.time = [{"datetime": "2026-12-26T15:00:00+00:00"}]
        self.assertEqual(S.rain_forecast(HOME), (self.time, []))
        with mock.patch.object(S, "weather_forecast", lambda e: ["dia"]):
            for self.time in (None, []):
                self.assertEqual(S.rain_forecast(HOME), ([], ["dia"]), "sem a de hora em hora, a do dia")
            n = len(self.sent_posts)
            self.assertEqual(S.rain_forecast([est("weather.casa", "sunny")]), ([], ["dia"]))
            self.assertEqual(len(self.sent_posts), n, "a integração que não tem por hora nem é perguntada")

    def test_de_ponta_a_ponta(self):
        """As ligações do server.py: quem, os estados, o celular, as luzes e a escuta."""
        d = S.EXIT
        self.assertEqual(d.who(), {"em": ["Ana"], "fora": [], "mudas": ["Beto"], "sem": ["Davi"]})
        self.assertEqual((d.states(), d.people_list(), d.url()), (HOME, OnLeave.FOLKS, "/app/abc"))
        self.assertTrue(d.do_send("mobile_app_ana", {"message": "oi"}))
        with mock.patch.object(S, "ha_post", side_effect=OSError("fora")):
            self.assertFalse(d.do_send("mobile_app_ana", {"message": "oi"}))
        d.delete(["light.sala"])
        self.assertEqual(self.sent_posts, [("/services/notify/mobile_app_ana", {"message": "oi"}), ("/services/light/turn_off", {"entity_id": ["light.sala"]})])
        with mock.patch.object(S, "weather_forecast", lambda e: []):
            self.assertEqual(d.forecast([]), ([], []))
        with mock.patch.object(S.ws_ha, "listen") as listen:
            d.listen(1, 2, 3)
        listen.assert_called_once_with(S.HA_WS, "t", "mobile_app_notification_action", 1, 2, 3)
        self.assertIs(d.options()["saiu_aviso"], False)

    def test_o_laco_so_olha_com_o_aviso_ligado(self):
        class End(Exception):
            pass
        nothing_val, laps, here = (lambda *a, **k: None), [], threading.get_ident()

        def snooze(_s):
            if threading.get_ident() != here:  # o time.sleep é de todos: só o laço deste teste conta
                return
            laps.append(1)
            if len(laps) == 3:
                S.write_config(dict(S.load_config(), saiu_aviso=True))
            if len(laps) >= 6:
                raise End
        with mock.patch.multiple(S, sensors_iteration=nothing_val, notify_rounds=nothing_val, notify_summary=nothing_val, check_rounds=nothing_val, clear_stale_conversations=nothing_val, check_models=nothing_val, auto_backup=nothing_val, watch_apps=nothing_val,
                                 check_urgent=nothing_val), mock.patch.object(S.EXIT, "back") as back, mock.patch.object(S.time, "sleep", snooze), self.assertRaises(End):
            S.sensors_loop()
        self.assertEqual(back.call_count, 3)


if __name__ == "__main__":
    unittest.main()
