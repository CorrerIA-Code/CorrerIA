"""Saiu e esqueceu ligado. A casa (Ana, Beto, Carla, Davi), os relógios, os celulares e o Home Assistant são de mentira; nada dorme de verdade."""
import json
import os
import threading
import unittest
from datetime import datetime, timedelta
import unittest.mock as mock

from tests.base import pasta_temp, QUADRO
from tests.test_rounds import Base, S

M, Q = S.last_one_out, QUADRO


def est(eid, state, nome="", **a):
    return {"entity_id": eid, "state": state, "attributes": {"friendly_name": nome or eid, **a}}


LUZ = est("light.sala", "on", "Luz da sala")
AR = est("climate.quarto", "cool", "Ar do quarto")
JANELA = est("binary_sensor.janela", "on", "Janela da sala", device_class="window")
CASA = [LUZ, AR, JANELA, est("light.cozinha", "off", "Luz da cozinha"), est("weather.casa", "sunny", supported_features=2)]


class EmPalavras(unittest.TestCase):
    def test_quem_esta_em_casa(self):
        q = M.quem(json.dumps([["Ana", "home", 1], ["Beto", "Trabalho", 1], ["Carla", "unknown", 2], ["Davi", "unknown", 0]]))
        self.assertEqual(q, {"em": ["Ana"], "fora": ["Beto"], "mudas": ["Carla"], "sem": ["Davi"]})
        tem = lambda *g: M.tem_gente(M.quem([list(x) for x in g]))  # noqa: E731
        self.assertIs(tem(("Ana", "home", 1), ("Beto", "unavailable", 1)), True)
        self.assertIs(tem(("Ana", "not_home", 1), ("Beto", "Trabalho", 1), ("Davi", "unknown", 0)), False)
        self.assertIsNone(tem(("Ana", "not_home", 1), ("Beto", "unknown", 1)), "sem notícia do Beto, não dá para dizer que está vazia")
        self.assertIsNone(tem(("Davi", "unknown", 0)), "ninguém com localização")
        self.assertIsNone(tem())
        for ruim in ("não é json", "{}x", "[1]", "[[1]]", "null", None, 3):
            self.assertIsNone(M.quem(ruim))
        self.assertIsNone(M.tem_gente(None))

    def test_o_que_conta(self):
        casa = CASA + [est("light.todas", "on", entity_id=["light.sala"]), est("fan.teto", "on", "Teto"), est("fan.outro", "off"), est("climate.sala", "unavailable"), est("climate.escritorio", "off"),
                       est("lock.frente", "unlocked", "Porta da frente"), est("cover.garagem", "open", "Garagem", device_class="garage"), est("cover.cortina", "open", "Cortina", device_class="curtain"),
                       est("media_player.tv", "on", "TV da sala", device_class="tv"), est("media_player.echo", "playing", "Echo"), est("media_player.radio", "idle", "Rádio"), est("switch.bomba", "on")]
        ids = lambda conta, fora=(): [x["id"] for x in M.coisas(casa, conta, fora)]  # noqa: E731
        self.assertEqual(ids(M.TIPOS), ["light.sala", "climate.quarto", "fan.teto", "cover.garagem", "binary_sensor.janela", "lock.frente", "media_player.echo", "media_player.tv"])
        self.assertEqual(ids(("ar",)), ["climate.quarto", "fan.teto"])
        self.assertEqual(ids(("chuva",)), [])
        self.assertEqual(ids(("luzes", "tv"), ["light.sala", "media_player.tv"]), ["media_player.echo"], "o que pode ficar ligado sai")
        self.assertEqual([x["id"] for x in M.molham(M.coisas(casa, ("aberturas",)))], ["binary_sensor.janela"], "pela garagem e pela fechadura, não chove dentro")

    def test_as_frases(self):
        f = lambda nome, eid="light.x", como="acesa", tipo="luzes", dc="": M.frase({"id": eid, "nome": nome, "como": como, "tipo": tipo, "dc": dc})  # noqa: E731
        for args, espera in ((("Luz da sala",), "a luz da sala acesa"), (("Luzes da varanda",), "as luzes da varanda acesas"), (("Spots  da cozinha",), "os spots da cozinha acesos"),
                             (("Abajur",), "o abajur aceso"), (("LED da estante",), "o LED da estante aceso"), (("Varanda",), "a luz Varanda acesa"), (("Pés",), "a luz Pés acesa"),
                             (("Ar do quarto", "climate.x", "ligado", "ar"), "o ar do quarto ligado"), (("Quarto", "climate.x", "ligado", "ar"), "o ar Quarto ligado"), (("Teto", "fan.x", "ligado", "ar"), "o ventilador Teto ligado"),
                             (("Sala", "binary_sensor.x", "aberta", "aberturas", "window"), "a janela Sala aberta"), (("Fundos", "binary_sensor.x", "aberto", "aberturas", "opening"), "a porta Fundos aberta"),
                             (("Portão", "cover.x", "aberto", "aberturas", "gate"), "o portão aberto"), (("Porta da frente", "lock.x", "destrancada", "aberturas"), "a porta da frente destrancada"),
                             (("TV da sala", "media_player.x", "ligada", "tv", "tv"), "a TV da sala ligada"), (("Samsung", "media_player.x", "ligada", "tv", "tv"), "a TV Samsung ligada"), (("Echo", "media_player.x", "ligada", "tv"), "o som Echo ligado")):
            self.assertEqual(f(*args), espera)
        self.assertEqual(M.ficou(M.coisas(CASA, ("ar", "aberturas"))), "Ficou o ar do quarto ligado e a janela da sala aberta.")
        self.assertEqual(M.ficou(M.coisas(CASA, M.TIPOS)), "Ficou a luz da sala acesa, o ar do quarto ligado e a janela da sala aberta.")
        cinco = [est(f"light.l{i}", "on", f"Luz {i}") for i in range(5)]
        self.assertEqual(M.ficou(M.coisas([*cinco, AR], M.TIPOS)), "Ficaram 5 luzes acesas e o ar do quarto ligado.")
        self.assertEqual(M.ficou(M.coisas([est("light.v", "on", "Luzes da varanda")], M.TIPOS)), "Ficaram as luzes da varanda acesas.")
        self.assertEqual(M.ficou([]), "")
        self.assertEqual(M.teste(M.coisas([LUZ], M.TIPOS)), "Teste: se todos saíssem agora, ficaria a luz da sala acesa.")
        self.assertEqual(M.teste(M.coisas(cinco, M.TIPOS)), "Teste: se todos saíssem agora, ficariam 5 luzes acesas.")
        self.assertEqual(M.teste([]), "Teste: se todos saíssem agora, nada ficaria ligado nem aberto.")

    def test_a_chuva(self):
        agora = datetime(2026, 12, 26, 12, 30)
        hora = lambda h, prob=None, cond="cloudy": {"datetime": (datetime(2026, 12, 26) + timedelta(hours=h)).astimezone().isoformat(), "condition": cond, **({} if prob is None else {"precipitation_probability": prob})}  # noqa: E731
        c = lambda horas=(), dias=(), estado="sunny": M.chuva([est("weather.casa", estado)], list(horas), list(dias), agora)  # noqa: E731
        self.assertEqual(c(estado="pouring"), "Está chovendo")
        self.assertEqual(c([hora(16, 80), hora(15, 60), hora(14, 40, "rainy")]), "Vai chover às 15h", "a primeira hora com a chance de metade ou mais")
        self.assertEqual(c([hora(12, 90)]), "Vai chover daqui a pouco")
        self.assertEqual(c([hora(14, None, "rainy")]), "Vai chover às 14h", "sem a chance, vale a condição")
        self.assertEqual((c([hora(24, 90)]), c([hora(11, 90)]), c([hora(25, 90)])), ("Vai chover à meia-noite", "", ""), "nas próximas 12 horas")
        self.assertEqual(M.chuva([est("weather.casa", "sunny")], [hora(25, 90)], [], agora + timedelta(hours=2)), "Vai chover à 1h")
        dia = {"datetime": "2026-12-26T12:00:00", "condition": "rainy"}
        self.assertEqual(c(dias=[3, {"datetime": "x"}, {"datetime": "2026-12-25", "condition": "rainy"}, dia]), "Vai chover hoje")
        self.assertEqual(c([hora(14, 10)], [dia]), "", "com a previsão por hora, vale ela")
        self.assertEqual(c(dias=[{**dia, "precipitation_probability": 20}]), "")
        self.assertEqual(M.chuva([LUZ], [], [dia], agora), "", "sem a previsão no Home Assistant")


class AoSair(unittest.TestCase):
    """A volta de minuto em minuto, com o relógio na mão."""
    GENTE = [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["mobile_app_ana"]}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto", "celulares": ["mobile_app_beto"]},
             {"id": "person.davi", "nome": "Davi", "usuario": "", "celulares": ["mobile_app_davi"]}]

    def setUp(self):
        self.arq = os.path.join(pasta_temp(self), "saiu.json")
        self.c = {"saiu_aviso": True, "saiu_conta": list(M.TIPOS), "saiu_para": ["person.ana"], "saiu_fora": []}
        self.t, self.hora, self.onde, self.casa = 1000.0, datetime(2026, 12, 26, 12, 0), {"Ana": "home", "Beto": "home"}, [dict(x) for x in CASA]
        self.idas, self.apagadas, self.log, self.previsao, self.recusa, self.obedece = [], [], [], ([], []), False, True
        self.solta = threading.Event()
        self.addCleanup(self.fim)
        self.s = self.nova()

    def fim(self):
        self.hora = datetime(2099, 1, 1)  # todo aviso venceu: ninguém mais ouve
        self.solta.set()

    def nova(self):
        return M.Saida(self.arq, opcoes=lambda: self.c, gente=self.gente, estados=lambda: self._casa(), previsao=lambda e: self.previsao, pessoas=lambda: self.GENTE, mandar=self.mandar, apagar=self.apagar,
                       ouvir=self.ouvir, url=lambda: "/app/abc", log=lambda *a: self.log.append(" ".join(map(str, a))), relogio=lambda: self.t, agora=lambda: self.hora, dormir=lambda s: None)

    def gente(self):
        if isinstance(self.onde, Exception):
            raise self.onde
        return json.dumps([[n, o, 1] for n, o in self.onde.items()])

    def _casa(self):
        if isinstance(self.casa, Exception):
            raise self.casa
        return self.casa

    def mandar(self, cel, corpo):
        self.idas.append((cel, corpo))
        return not self.recusa

    def apagar(self, luzes):
        if isinstance(self.obedece, Exception):
            raise self.obedece
        self.apagadas.append(luzes)
        if self.obedece:
            self.casa = [dict(x, state="off") if x["entity_id"] in luzes else x for x in self.casa]

    def ouvir(self, pronto, chegou, segue):
        pronto()
        while segue() and not self.solta.wait(0.01):
            pass

    def passa(self, minutos, **onde):
        """Os minutos, um a um, com a casa como está; onde: quem mudou de lugar antes do primeiro."""
        if onde:
            self.onde = {**self.onde, **onde}
        for _ in range(minutos):
            self.s.volta()
            self.t += 60
            self.hora += timedelta(minutes=1)

    def textos(self):
        return [(x["title"].removeprefix("CorrerIA · "), x["message"]) if x["message"] != "clear_notification" else "tirou" for _, x in self.idas]

    TODOS = ("🏠 Todos saíram", "Ficou a luz da sala acesa, o ar do quarto ligado e a janela da sala aberta.")

    def sai(self):
        self.passa(1)
        self.passa(6, Ana="not_home", Beto="Trabalho")

    def test_o_ultimo_saiu(self):
        self.passa(2)
        self.passa(3, Ana="not_home")
        self.assertEqual(self.idas, [], "o Beto ainda está em casa")
        self.passa(5, Beto="Trabalho")
        self.assertEqual(self.idas, [], "ainda não deu 5 minutos")
        self.passa(1)
        self.assertEqual(self.textos(), [self.TODOS])
        cel, corpo = self.idas[0]
        self.assertEqual((cel, corpo["data"]["tag"], corpo["data"]["url"], corpo["data"]["importance"]), ("mobile_app_ana", "correria-saiu", "/app/abc", "high"))
        self.assertRegex(json.dumps(corpo["data"]["actions"]), r'^\[\{"action": "CORRERIA_APAGAR_[0-9a-f]{32}", "title": "Apagar luzes"\}\]$')
        self.passa(200)
        self.assertEqual(len(self.idas), 1, "uma saída, um aviso")
        self.assertEqual(self.apagadas, [], "nada apaga sozinho")

    def test_quem_voltou_logo_nao_recebe_nada(self):
        self.passa(1)
        self.passa(2, Ana="not_home", Beto="not_home")
        self.passa(1, Ana="home")
        self.passa(4, Ana="not_home")
        self.assertEqual(self.idas, [], "a conta dos 5 minutos recomeçou")
        self.passa(2)
        self.assertEqual(len(self.idas), 1)

    def test_o_mesmo_aviso_nao_repete(self):
        self.sai()
        self.passa(2, Ana="home")
        self.passa(8, Ana="not_home")
        self.assertEqual(self.textos(), [self.TODOS], "voltou por 2 minutos e deixou tudo igual")
        self.passa(2, Ana="home")
        self.casa.append(est("light.cozinha2", "on", "Abajur"))
        self.passa(8, Ana="not_home")
        self.assertEqual(self.textos()[1:], [("🏠 Todos saíram", "Ficou o abajur aceso, a luz da sala acesa, o ar do quarto ligado e a janela da sala aberta.")], "mas a luz que ela esqueceu na volta, sim")
        self.passa(2, Ana="home")
        self.casa = [est("light.sala", "off")]
        self.passa(8, Ana="not_home")
        self.assertEqual(self.textos()[2:], ["tirou"], "apagou tudo na volta: o aviso sai do celular")

    def test_quem_voltou_para_ficar(self):
        self.sai()
        self.passa(5, Ana="home")
        self.assertEqual(len(self.idas), 1)
        self.passa(1)
        self.assertEqual(self.idas[-1], ("mobile_app_ana", {"message": "clear_notification", "data": {"tag": "correria-saiu"}}))
        self.passa(20)
        self.assertEqual(len(self.idas), 2, "tira uma vez só")
        self.passa(7, Ana="not_home")
        self.assertEqual(self.textos()[2:], [self.TODOS], "a próxima saída avisa de novo")

    def test_nada_ligado(self):
        self.casa = [est("light.sala", "off", "Luz da sala")]
        self.sai()
        self.assertEqual(self.idas, [])
        self.casa = [LUZ]
        self.passa(10)
        self.assertEqual(self.idas, [], "o que ligou depois (uma automação) não é de quem saiu")

    def test_a_casa_ja_vazia_e_o_home_assistant_reiniciando(self):
        self.onde = {"Ana": "not_home", "Beto": "not_home"}
        self.passa(20)
        self.assertEqual(self.idas, [], "o CorrerIA abriu com a casa vazia")
        self.onde = {"Ana": "home", "Beto": "home"}
        self.passa(3)
        for caiu in (OSError("reiniciando"), {"Ana": "unavailable", "Beto": "unavailable"}, {"Ana": "unknown", "Beto": "not_home"}):
            self.onde = caiu
            self.passa(8)
        self.onde = {"Ana": "not_home", "Beto": "not_home"}  # o rastreador do roteador começa sem ninguém
        self.passa(2)
        self.onde = {"Ana": "home", "Beto": "home"}
        self.passa(3)
        self.assertEqual(self.idas, [])
        self.assertEqual(len(self.log), 1, self.log)
        self.assertIn("não consegui ver quem está em casa: reiniciando", self.log[0])

    def test_sem_noticia_de_alguem_nao_avisa(self):
        self.passa(2)
        self.passa(30, Ana="not_home", Beto="unknown")
        self.assertEqual(self.idas, [])
        self.passa(6, Beto="not_home")
        self.assertEqual(len(self.idas), 1, "a notícia chegou: os 5 minutos contam dali")

    def test_o_aviso_que_nao_foi_tenta_de_novo(self):
        self.recusa = True
        self.sai()
        self.passa(3)
        self.assertEqual(len(self.idas), 4, "de minuto em minuto")
        self.assertIsNone(self.s.dados()["aviso"])
        self.recusa = False
        self.passa(3)
        self.assertEqual(len(self.idas), 5)
        self.recusa = True
        self.passa(7, Ana="home")
        self.passa(90, Ana="not_home")
        n = len(self.idas)
        self.passa(10)
        self.assertEqual(len(self.idas), n, "por meia hora")

    def test_o_home_assistant_cai_na_hora_do_aviso(self):
        casa, self.casa = self.casa, OSError("caiu")
        self.sai()
        self.assertIn("o aviso não saiu: OSError('caiu')", self.log[0])
        self.casa = casa
        self.passa(1)
        self.assertEqual(self.textos(), [self.TODOS])

    def test_quem_recebe(self):
        self.c["saiu_para"] = []
        self.sai()
        self.assertEqual(self.idas, [])
        self.passa(7, Ana="home")
        self.c["saiu_para"] = ["person.ana", "person.beto", "person.davi"]
        self.passa(7, Ana="not_home")
        self.assertEqual([(cel, "actions" in x["data"]) for cel, x in self.idas], [("mobile_app_ana", True), ("mobile_app_beto", True), ("mobile_app_davi", False)], "sem login no Home Assistant, sem o botão")
        self.assertNotEqual(*(x["data"]["actions"][0]["action"] for _, x in self.idas[:2]))

    def test_sem_luz_acesa_sem_botao(self):
        self.casa = [AR]
        self.sai()
        self.assertNotIn("actions", self.idas[0][1]["data"])
        self.assertIsNone(self.s.linha, "sem botão, ninguém fica ouvindo")

    def test_a_chuva_na_saida(self):
        self.previsao = ([{"datetime": datetime(2026, 12, 26, 15).astimezone().isoformat(), "precipitation_probability": 70}], [])
        self.c["saiu_conta"] = ["chuva"]
        self.sai()
        self.assertEqual(self.textos(), [("🏠 Todos saíram", "Ficou a janela da sala aberta. Vai chover às 15h.")], "só a chuva conta: a janela entra por causa dela")
        self.passa(200)
        self.assertEqual(len(self.idas), 1, "a chuva avisa uma vez por saída")

    def test_a_chuva_depois_da_saida(self):
        self.sai()
        self.casa = [dict(x, state="pouring") if x["entity_id"].startswith("weather.") else x for x in self.casa]
        self.s = self.nova()  # o CorrerIA reiniciou com a casa vazia
        self.passa(40)
        self.assertEqual(self.textos(), [self.TODOS, ("🌧️ Está chovendo", "A casa está vazia. " + self.TODOS[1])])
        self.passa(200)
        self.assertEqual(len(self.idas), 2)

    def test_sem_contar_a_chuva_ou_com_a_janela_fechada(self):
        self.previsao = ([], [{"datetime": "2026-12-26", "condition": "rainy"}])
        self.c["saiu_conta"] = ["luzes", "aberturas"]
        self.sai()
        self.passa(70)
        self.assertEqual(self.textos(), [("🏠 Todos saíram", "Ficou a luz da sala acesa e a janela da sala aberta.")])
        self.c.update(saiu_conta=["luzes", "chuva"], saiu_fora=["binary_sensor.janela"])
        self.passa(70)
        self.assertEqual(len(self.idas), 1)

    def test_desligar_tira_o_aviso(self):
        self.sai()
        self.c["saiu_aviso"] = False
        self.s.volta()
        self.assertEqual(self.textos()[1:], ["tirou"])
        self.assertEqual(self.s.dados(), {"saida": False, "chuva": False, "avisado": [], "aviso": None})
        self.c["saiu_aviso"] = True
        self.passa(20)
        self.assertEqual(len(self.idas), 2, "ligar com a casa vazia não avisa")

    def test_doze_horas_depois_o_aviso_sai(self):
        self.sai()
        self.passa(12 * 60)
        self.assertEqual(self.textos()[1:], ["tirou"])

    def test_uma_volta_por_vez(self):
        with self.s.passo:
            self.s.volta()
            fio = threading.Thread(target=self.s.volta, args=(True,))
            fio.start()
            self.assertIsNone(self.s.visto)
        fio.join(5)
        self.assertIs(self.s.visto, True, "a da chave que mudou espera a vez dela")
        with mock.patch.object(self.s, "_volta", side_effect=ValueError("x")):
            self.s.volta()
        self.assertIn("ValueError('x')", self.log[-1])

    # ---------- o botão
    def toca(self, i=-1, usuario="u-ana", acao=None):
        """O toque no botão da i-ésima ida, como o Home Assistant conta."""
        feito = []
        fio = threading.Thread  # A escuta que acabou bem nessa hora sobe outra, num fio de verdade: aqui dentro, ela não voltaria mais
        com = mock.patch.object(M.threading, "Thread", lambda target, args=(), daemon=None: fio(target=target, daemon=True) if target == self.s._laco else mock.Mock(start=lambda: feito.append(target(*args))))
        with com:
            valeu = self.s.responder({"data": {"action": acao or self.idas[i][1]["data"]["actions"][0]["action"]}, "context": {"user_id": usuario}})
        return valeu

    def test_o_botao_apaga_as_luzes_do_aviso(self):
        self.c["saiu_para"] = ["person.ana", "person.beto"]
        self.sai()
        self.casa.append(est("light.externa", "on", "Luz externa"))  # acendeu sozinha depois: não estava no aviso
        self.assertTrue(self.toca(0))
        self.assertEqual(self.apagadas, [["light.sala"]])
        self.assertEqual(self.textos()[2:], [("💡 Luzes apagadas", "Ana apagou às 12:07. Ficou a luz externa acesa, o ar do quarto ligado e a janela da sala aberta.")] * 2, "e os dois celulares ficam sabendo")
        self.assertNotIn("actions", self.idas[-1][1]["data"])
        self.assertFalse(self.toca(0), "uma vez só")
        self.assertFalse(self.toca(1, "u-beto"), "nem no outro celular")
        self.assertEqual(len(self.apagadas), 1)

    def test_o_toque_que_nao_vale(self):
        self.sai()
        for x in ({}, {"data": 1, "context": []}, {"data": {"action": "CORRERIA_APAGAR_" + "0" * 32}, "context": {"user_id": "u-ana"}}, {"data": {"action": "CORRERIA_SIM_" + "0" * 32}}):
            self.assertFalse(self.s.responder(x))
        self.assertFalse(self.toca(usuario="u-beto"), "o login de outra pessoa")
        self.assertIn("outro login", self.log[-1])
        self.hora += timedelta(hours=13)
        self.assertFalse(self.toca(), "depois de 12 horas")
        self.assertEqual(self.apagadas, [])

    def test_alguem_ja_voltou(self):
        self.sai()
        self.onde["Beto"] = "home"
        self.assertTrue(self.toca())
        self.assertEqual((self.apagadas, self.textos()[-1]), ([], ("💡 Não apaguei", "Beto está em casa.")))

    def test_o_que_nao_apagou_volta_com_o_botao(self):
        self.sai()
        self.obedece = False
        self.toca()
        self.assertEqual(self.textos()[-1], ("💡 Nem tudo apagou", "Ficou a luz da sala acesa."))
        self.obedece = OSError("fora")
        self.toca()
        self.assertEqual(self.textos()[-1], ("💡 As luzes não apagaram", "O Home Assistant não respondeu. Tente de novo."))
        self.obedece = True
        self.toca()
        self.assertEqual(self.textos()[-1], ("💡 Luzes apagadas", "Ana apagou às 12:07. Ficou o ar do quarto ligado e a janela da sala aberta."))
        self.assertEqual(self.apagadas, [["light.sala"]] * 2)

    def test_voltou_enquanto_apagava(self):
        self.sai()
        with mock.patch.object(self.s, "apagar", lambda luzes: self.s._acabou()):
            self.toca()
        self.assertEqual(self.textos()[-1], "tirou", "o aviso que saiu do celular não volta")

    def test_o_botao_vale_depois_de_o_app_reiniciar(self):
        self.sai()
        self.s = self.nova()
        self.passa(1)
        self.assertTrue(self.s.pronto.wait(2), "e a escuta volta")
        self.assertTrue(self.toca(0))
        self.assertEqual(self.apagadas, [["light.sala"]])

    def test_a_escuta_que_cai_volta(self):
        vezes, voltou = [], threading.Event()

        def ouvir(pronto, chegou, segue):
            vezes.append(segue())
            if len(vezes) < 4:
                raise OSError("caiu")
            pronto()
            voltou.set()
            self.solta.wait(5)
        with mock.patch.object(self.s, "ouvir", ouvir):
            self.sai()
            self.assertTrue(voltou.wait(5))
            self.assertEqual(sum("a conexão com o Home Assistant caiu" in x for x in self.log), 1, "uma linha por queda")
            self.s._mudar(aviso=None)
            linha = self.s.linha
            self.solta.set()
            linha.join(5)
        self.assertIsNone(self.s.linha)

    def test_o_arquivo_estragado(self):
        limpo = {"saida": False, "chuva": False, "avisado": [], "aviso": None}
        for d in ("não é json", "[1]", json.dumps({"saida": 1, "avisado": 3, "aviso": {"ate": "x"}}), json.dumps({"avisado": [1], "aviso": 3})):
            with open(self.arq, "w", encoding="utf-8") as f:
                f.write(d)
            self.assertEqual(self.nova().dados(), limpo)
        with open(self.arq, "w", encoding="utf-8") as f:
            json.dump({"aviso": {"ate": 9e9, "luzes": ["light.a", "lock.b", 1], "celulares": {"mobile_app_a": {"u": "Ana"}, "../x": {}, "mobile_app_b": 3}, "segredos": {"0" * 32: "mobile_app_a", "1" * 32: "mobile_app_z", "x": "mobile_app_a"}}}, f)
        self.assertEqual(self.nova().dados()["aviso"], {"ate": 9e9, "luzes": ["light.a"], "celulares": {"mobile_app_a": {"u": "Ana"}, "mobile_app_b": {}}, "segredos": {"0" * 32: "mobile_app_a"}})
        with mock.patch.object(M.C, "_gravar_json", side_effect=OSError("disco cheio")):
            self.s._mudar(saida=True)
        self.assertIn("disco cheio", self.log[-1])


class NoServidor(Base):
    def setUp(self):
        super().setUp()
        self.idos = []
        for p in (mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "pessoas_com_celular", lambda forcar=False: AoSair.GENTE), mock.patch.object(S, "atalho", lambda: "/app/abc"),
                  mock.patch.object(S, "ha_post", self.ha_post), mock.patch.object(S, "ha_get", lambda c, *a: CASA if c == "/states" else []),
                  mock.patch.object(S, "ha_texto", lambda c, corpo, *a: json.dumps([["Ana", "home", 1], ["Beto", "unknown", 1], ["Davi", "unknown", 0]])), mock.patch.object(S, "quadro_estados", lambda: (CASA, {}))):
            p.start()
            self.addCleanup(p.stop)

    def ha_post(self, caminho, corpo, timeout=0):
        self.idos.append((caminho, corpo))
        if "get_forecasts" in caminho:
            if self.hora is None:
                raise OSError("sem ela")
            return {"service_response": {"weather.casa": {"forecast": self.hora}}}
        return {}

    def test_as_opcoes(self):
        c = S.ler_config()
        self.assertEqual({k: c[k] for k in c if k.startswith("saiu_")}, {"saiu_aviso": False, "saiu_conta": list(M.TIPOS), "saiu_para": [], "saiu_fora": []}, "de início, desligado")
        with mock.patch.object(S.SAIDA, "volta") as volta:
            st, e = self.j("/api/config", {"saiu_aviso": True, "saiu_conta": ["chuva", "luzes"], "saiu_para": ["person.ana"], "saiu_fora": ["light.sala", "light.sala"]})
            self.assertEqual((st, e["avisos"]["saiu"]), (200, {"on": True, "conta": ["luzes", "chuva"], "para": ["person.ana"], "fora": ["light.sala"]}))
            for _ in range(200):
                if volta.called:
                    break
                S.time.sleep(0.01)
            volta.assert_called_once_with(True)
        self.assertEqual(self.j("/api/config", {"saiu_conta": ["gatos"]}), (400, {"erro": "O que conta: luzes, ar, aberturas, tv, chuva."}))
        self.assertEqual(self.j("/api/config", {"saiu_fora": ["<b>"]}), (400, {"erro": "O que pode ficar ligado: os aparelhos do Home Assistant."}))
        self.assertEqual(self.j("/api/config", {"saiu_conta": 3})[0], 400)
        S.gravar_config(dict(S.ler_config(), saiu_conta=["x", "ar"], saiu_fora=["light.a", 3, "ruim"]))
        self.assertEqual((S.ler_config()["saiu_conta"], S.ler_config()["saiu_fora"]), (["ar"], ["light.a"]))
        self.assertNotIn("saiu.json", S.copias.ARQUIVOS)

    def test_pela_conversa(self):
        with mock.patch.object(S.SAIDA, "volta"), mock.patch.object(S, "_pessoas_por_nomes", lambda v, k: ["person.ana"]), mock.patch.object(S, "_nomes_de", lambda ids: ["Ana"] if ids else []):
            self.assertEqual(S.mudar_opcoes({"aviso_saiu_e_esqueceu": True, "saiu_conta": ["luzes", "chuva"], "saiu_para": ["Ana"]}),
                             "Opções mudadas: o aviso ao sair de casa ligado; o aviso ao sair de casa para Ana; o aviso ao sair de casa conta as luzes, a chuva com janela aberta.")
            o = json.loads(S.texto_opcoes())
            self.assertEqual((o["aviso_saiu_e_esqueceu"], o["saiu_conta"], o["saiu_para"]), (True, ["luzes", "chuva"], ["Ana"]))
            self.assertIn("conta nada", S.mudar_opcoes({"saiu_conta": []}))
            with self.assertRaises(ValueError):
                S.mudar_opcoes({"saiu_conta": "luzes"})
        self.assertEqual(S.MUDAR_OPCOES_F["entrada"]["properties"]["saiu_conta"]["items"]["enum"], list(M.TIPOS))

    def test_a_tela(self):
        S.gravar_config(dict(S.ler_config(), saiu_conta=["luzes", "chuva"], saiu_fora=["light.cozinha", "light.sala", "light.sumiu"]))
        self.assertEqual(self.j("/api/saiu"), (200, {"agora": [{"id": "light.sala", "nome": "Luz da sala", "tipo": "luzes"}, {"id": "binary_sensor.janela", "nome": "Janela da sala", "tipo": "aberturas"},
                                                               {"id": "light.cozinha", "nome": "Luz da cozinha", "tipo": ""}, {"id": "light.sumiu", "nome": "light.sumiu", "tipo": ""}],
                                                     "sem": ["Davi"], "mudas": ["Beto"], "ninguem": False}))
        with mock.patch.object(S, "ha_texto", side_effect=OSError("fora")):
            self.assertEqual(set(self.j("/api/saiu")[1]), {"agora"}, "sem saber das pessoas, não inventa")
        with mock.patch.object(S, "quadro_estados", lambda: ([], {})):
            self.assertEqual(self.j("/api/saiu"), (502, {"erro": "O Home Assistant não respondeu. Espere um pouco e tente de novo."}))

    def test_testar_no_meu_celular(self):
        S.gravar_config(dict(S.ler_config(), saiu_fora=["climate.quarto"]))
        self.assertEqual(self.j("/api/saiu/testar", {}), (200, {"ok": True, "celulares": 1}))
        (caminho, corpo), = self.idos
        self.assertEqual((caminho, corpo["title"], corpo["message"], "actions" in corpo["data"]),
                         ("/services/notify/mobile_app_ana", "CorrerIA · 🏠 Todos saíram", "Teste: se todos saíssem agora, ficaria a luz da sala acesa e a janela da sala aberta.", False))
        with mock.patch.object(S, "mandar_aviso", lambda *a, **k: 0):
            self.assertEqual(self.j("/api/saiu/testar", {}), (400, {"erro": "O Home Assistant não aceitou o aviso."}))

    def test_a_previsao(self):
        self.hora = [{"datetime": "2026-12-26T15:00:00+00:00"}]
        self.assertEqual(S.previsao_da_chuva(CASA), (self.hora, []))
        with mock.patch.object(S, "tempo_previsao", lambda e: ["dia"]):
            for self.hora in (None, []):
                self.assertEqual(S.previsao_da_chuva(CASA), ([], ["dia"]), "sem a de hora em hora, a do dia")
            n = len(self.idos)
            self.assertEqual(S.previsao_da_chuva([est("weather.casa", "sunny")]), ([], ["dia"]))
            self.assertEqual(len(self.idos), n, "a integração que não tem por hora nem é perguntada")

    def test_de_ponta_a_ponta(self):
        """As ligações do server.py: quem, os estados, o celular, as luzes e a escuta."""
        d = S.SAIDA
        self.assertEqual(d.quem(), {"em": ["Ana"], "fora": [], "mudas": ["Beto"], "sem": ["Davi"]})
        self.assertEqual((d.estados(), d.pessoas(), d.url()), (CASA, AoSair.GENTE, "/app/abc"))
        self.assertTrue(d.mandar("mobile_app_ana", {"message": "oi"}))
        with mock.patch.object(S, "ha_post", side_effect=OSError("fora")):
            self.assertFalse(d.mandar("mobile_app_ana", {"message": "oi"}))
        d.apagar(["light.sala"])
        self.assertEqual(self.idos, [("/services/notify/mobile_app_ana", {"message": "oi"}), ("/services/light/turn_off", {"entity_id": ["light.sala"]})])
        with mock.patch.object(S, "tempo_previsao", lambda e: []):
            self.assertEqual(d.previsao([]), ([], []))
        with mock.patch.object(S.ws_ha, "ouvir") as ouvir:
            d.ouvir(1, 2, 3)
        ouvir.assert_called_once_with(S.HA_WS, "t", "mobile_app_notification_action", 1, 2, 3)
        self.assertIs(d.opcoes()["saiu_aviso"], False)

    def test_o_laco_so_olha_com_o_aviso_ligado(self):
        class Fim(Exception):
            pass
        nada, voltas, aqui = (lambda *a, **k: None), [], threading.get_ident()

        def dormir(_s):
            if threading.get_ident() != aqui:  # o time.sleep é de todos: só o laço deste teste conta
                return
            voltas.append(1)
            if len(voltas) == 3:
                S.gravar_config(dict(S.ler_config(), saiu_aviso=True))
            if len(voltas) >= 6:
                raise Fim
        with mock.patch.multiple(S, rodada_sensores=nada, avisar_rondas=nada, avisar_resumo=nada, conferir_rondas=nada, limpar_conversas_velhas=nada, conferir_modelos=nada, backup_sozinho=nada, vigiar_apps=nada,
                                 conferir_urgente=nada), mock.patch.object(S.SAIDA, "volta") as volta, mock.patch.object(S.time, "sleep", dormir), self.assertRaises(Fim):
            S.laco_sensores()
        self.assertEqual(volta.call_count, 3)


if __name__ == "__main__":
    unittest.main()
