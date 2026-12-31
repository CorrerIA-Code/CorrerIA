"""house_assist.py: a casa do Home Assistant como um app do CorrerIA. O pedido vai para o Assist (conversation/process, o agente do próprio Home Assistant);
como as coisas estão vem de /api/states, sem a localização das pessoas. Um Home Assistant de mentira (as funções get e post)."""
import unittest
import unittest.mock as mock
from datetime import date, timedelta

from tests.base import FakeApp, temp_folder
from integrations import apps as A
from integrations import house_assist as C
from ai import tools_correria as F

STATES = [
    {"entity_id": "light.luz_da_entrada", "state": "off", "attributes": {"friendly_name": "Luz da entrada"}},
    {"entity_id": "light.sala", "state": "on", "attributes": {"friendly_name": "Luz da sala", "brightness": 128}},
    {"entity_id": "climate.ar_do_quarto", "state": "cool", "attributes": {"friendly_name": "Ar do quarto", "current_temperature": 25, "temperature": 23}},
    {"entity_id": "sensor.temperatura_da_sala", "state": "24.5", "attributes": {"friendly_name": "Temperatura da sala", "unit_of_measurement": "°C"}},
    {"entity_id": "cover.cortina", "state": "open", "attributes": {"friendly_name": "Cortina", "current_position": 60}},
    {"entity_id": "person.ana", "state": "home", "attributes": {"friendly_name": "Ana"}},
    {"entity_id": "device_tracker.celular_da_ana", "state": "home", "attributes": {"friendly_name": "Celular da Ana"}},
]


def assist(speech, kind="action_done", success=(), failed=()):
    return {"response": {"response_type": kind, "speech": {"plain": {"speech": speech}},
                         "data": {"success": [{"type": "entity", "name": n, "id": n} for n in success], "failed": [{"name": n} for n in failed]}}}


class TestHome(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.response = assist("Luz da entrada ligada", success=["Luz da entrada"])
        self.logs = []
        self.c = C.Home(lambda full_path: STATES, self.post, lambda *a: self.logs.append(" ".join(str(x) for x in a)))

    def post(self, full_path, body):
        self.requests.append((full_path, body))
        if isinstance(self.response, Exception):
            raise self.response
        return self.response

    def test_comando_vai_para_o_assist(self):
        self.assertEqual(self.c.use("comando", {"pedido": "  liga a luz   da entrada "}), "Luz da entrada ligada")
        self.assertEqual(self.requests, [("/conversation/process", {"text": "liga a luz da entrada", "language": "pt-BR", "agent_id": "conversation.home_assistant"})])
        self.response = assist("Ligado", success=["Luz da sala", "Abajur"])
        self.assertEqual(self.c.command("liga as luzes da sala"), "Ligado (Luz da sala, Abajur)")
        self.response = {"response": {"response_type": "action_done", "data": {}}}
        self.assertEqual(self.c.command("liga"), "Feito.")

    def test_comando_que_nao_deu(self):
        for response, msg in ((assist("Desculpe, não conheço nenhuma área chamada garagem", "error"), "Desculpe, não conheço nenhuma área chamada garagem"),
                              (assist("", "error"), "O Assist não entendeu o pedido."),
                              (assist("", failed=["Luz da entrada"]), "Não deu: Luz da entrada."),
                              (OSError("HTTP Error 401: Unauthorized"), "O Home Assistant não respondeu. Espere um pouco e tente de novo.")):
            self.response = response
            with self.assertRaises(C.HomeError) as e:
                self.c.command("liga a luz da garagem")
            self.assertEqual(str(e.exception), msg)
        self.assertEqual(self.logs, ["Casa: o Home Assistant não respondeu: HTTP Error 401: Unauthorized"], "1.158.0: o erro técnico, só no registro")
        with self.assertRaises(C.HomeError):
            self.c.use("comando", {"pedido": " "})
        with self.assertRaises(C.HomeError):
            self.c.use("voar", {})

    def test_estado_sem_mexer(self):
        self.assertEqual(self.c.use("estado", {"busca": "luz da sala"}), "- Luz da sala: ligado, 50% (light.sala)")
        self.assertEqual(self.c.state("temperatura"), "- Temperatura da sala: 24.5 °C (sensor.temperatura_da_sala)")
        self.assertEqual(self.c.state("luzes"), "- Luz da entrada: desligado (light.luz_da_entrada)\n- Luz da sala: ligado, 50% (light.sala)")
        everything = self.c.state("")
        self.assertIn("- Ar do quarto: esfriando, 25° agora, alvo 23° (climate.ar_do_quarto)", everything)
        self.assertIn("- Cortina: aberto, 60% (cover.cortina)", everything)
        self.assertNotIn("temperatura_da_sala", everything, "sem busca: luzes, tomadas, cortinas e ar")
        self.assertEqual(self.c.state("ana"), "Nada com “ana” no Home Assistant.", "nem as pessoas nem onde estão")
        self.assertEqual(self.requests, [], "ver não mexe")
        many = [{"entity_id": f"light.l{i}", "state": "off", "attributes": {}} for i in range(45)]
        self.assertTrue(C.Home(lambda c: many, self.post, print).state("").endswith("… e mais 5."))
        self.assertEqual(C.Home(lambda c: [], self.post, print).state(""), "Nenhuma luz, tomada, cortina ou ar no Home Assistant.")

        def failure(c):
            raise OSError("fora do ar")
        with self.assertRaisesRegex(C.HomeError, "^O Home Assistant não respondeu. Espere um pouco e tente de novo.$"):
            C.Home(failure, self.post, print).state("luz")
        with self.assertRaisesRegex(C.HomeError, "^O Home Assistant não respondeu. Espere um pouco e tente de novo.$"):
            C.Home(lambda c: STATES, self.post, print, exposed=lambda: failure("")).state("luz")


    def test_ligados_e_por_comodo(self):
        """Ligados só o que está ligado, aberto ou destrancado (e as portas e janelas
        abertas, pelo sensor); comodo, o que está na área do Home Assistant com esse nome (sem ela, o cômodo no nome)."""
        more = STATES + [{"entity_id": "binary_sensor.porta_da_varanda", "state": "on", "attributes": {"friendly_name": "Porta da varanda", "device_class": "door"}},
                          {"entity_id": "binary_sensor.movimento", "state": "on", "attributes": {"friendly_name": "Movimento", "device_class": "motion"}},
                          {"entity_id": "lock.porta", "state": "locked", "attributes": {"friendly_name": "Fechadura"}}]
        areas = "light.sala|Sala de estar\nsensor.temperatura_da_sala|Sala de estar\nclimate.ar_do_quarto|Quarto\ncover.cortina|Quarto\n"
        c = C.Home(lambda full_path: more, self.post, print, lambda model: areas)
        t = c.use("estado", {"ligados": True})
        self.assertIn("Luz da sala: ligado", t)
        self.assertIn("Ar do quarto", t)
        self.assertIn("Cortina: aberto", t)
        self.assertIn("Porta da varanda", t)
        for outside in ("Luz da entrada", "Movimento", "Fechadura", "Temperatura"):
            self.assertNotIn(outside, t)
        q = c.use("estado", {"ligados": True, "comodo": "quarto"})
        self.assertIn("Ar do quarto", q)
        self.assertIn("Cortina", q)
        self.assertNotIn("Luz da sala", q)
        self.assertIn("Luz da sala", c.use("estado", {"comodo": "Sala de Estar"}))
        self.assertIn("Luz da sala", c.use("estado", {"comodo": "Sala"}))  # a área que começa pelo nome do cômodo
        self.assertEqual(c.use("estado", {"ligados": True, "comodo": "escritório"}), "Nada ligado ou aberto em «escritório».")
        # sem a área no Home Assistant (ou sem o /api/template), o cômodo vale no nome de cada coisa
        without = C.Home(lambda full_path: more, self.post, print)
        self.assertIn("Luz da sala", without.use("estado", {"comodo": "sala"}))
        self.assertNotIn("Ar do quarto", without.use("estado", {"comodo": "sala"}))

        def line_break(m):
            raise RuntimeError("sem areas()")
        self.assertIn("Luz da sala", C.Home(lambda full_path: more, self.post, lambda *a: None, line_break).use("estado", {"comodo": "sala"}))
        self.assertEqual(without.use("estado", {"comodo": "garagem"}), "Nada com “garagem” no Home Assistant.")
        self.assertTrue(C.is_enabled({"entity_id": "climate.x", "state": "heat"}) and not C.is_enabled({"entity_id": "climate.x", "state": "off"}))

    def test_visoes_prontas(self):
        """O casa_estado com tipo: energia (watts, do maior), temperatura (por cômodo), luzes (o brilho e a cor), seguranca, baterias fracas e o que
        não responde; cada linha com o cômodo (a área), e o comodo filtra."""
        E = [
            {"entity_id": "light.sala", "state": "on", "attributes": {"friendly_name": "Luz da sala", "brightness": 128, "color_mode": "color_temp", "color_temp_kelvin": 2700}},
            {"entity_id": "light.fita", "state": "on", "attributes": {"friendly_name": "Fita", "color_mode": "hs", "hs_color": [230, 80]}},
            {"entity_id": "light.abajur", "state": "on", "attributes": {"friendly_name": "Abajur", "color_mode": "rgb", "rgb_color": [255, 0, 0]}},
            {"entity_id": "light.corredor", "state": "off", "attributes": {"friendly_name": "Corredor"}},
            {"entity_id": "sensor.geladeira", "state": "120.4", "attributes": {"friendly_name": "Geladeira", "device_class": "power", "unit_of_measurement": "W"}},
            {"entity_id": "sensor.chuveiro", "state": "5.5", "attributes": {"friendly_name": "Chuveiro", "device_class": "power", "unit_of_measurement": "kW"}},
            {"entity_id": "sensor.tv", "state": "0", "attributes": {"friendly_name": "TV", "device_class": "power", "unit_of_measurement": "W"}},
            {"entity_id": "sensor.t_sala", "state": "24.5", "attributes": {"friendly_name": "Temperatura sala", "device_class": "temperature", "unit_of_measurement": "°C"}},
            {"entity_id": "sensor.u_sala", "state": "58", "attributes": {"friendly_name": "Umidade sala", "device_class": "humidity", "unit_of_measurement": "%"}},
            {"entity_id": "sensor.t_fora", "state": "19", "attributes": {"friendly_name": "Temperatura lá fora", "device_class": "temperature", "unit_of_measurement": "°C"}},
            {"entity_id": "climate.ar", "state": "cool", "attributes": {"friendly_name": "Ar do quarto", "current_temperature": 25, "temperature": 23}},
            {"entity_id": "lock.porta", "state": "unlocked", "attributes": {"friendly_name": "Fechadura da frente"}},
            {"entity_id": "binary_sensor.janela", "state": "on", "attributes": {"friendly_name": "Janela do quarto", "device_class": "window"}},
            {"entity_id": "binary_sensor.porta_fechada", "state": "off", "attributes": {"friendly_name": "Porta dos fundos", "device_class": "door"}},
            {"entity_id": "sensor.bat_porta", "state": "12", "attributes": {"friendly_name": "Bateria da porta", "device_class": "battery", "unit_of_measurement": "%"}},
            {"entity_id": "sensor.bat_ok", "state": "90", "attributes": {"friendly_name": "Bateria do controle", "device_class": "battery", "unit_of_measurement": "%"}},
            {"entity_id": "binary_sensor.bat_baixa", "state": "on", "attributes": {"friendly_name": "Sensor do banheiro", "device_class": "battery"}},
            {"entity_id": "light.varanda", "state": "unavailable", "attributes": {"friendly_name": "Luz da varanda"}},
            {"entity_id": "scene.cinema", "state": "unavailable", "attributes": {"friendly_name": "Cinema"}},
        ]
        areas = "sensor.t_sala|Sala\nsensor.u_sala|Sala\nclimate.ar|Quarto\nlight.sala|Sala\nsensor.geladeira|Cozinha\nbinary_sensor.janela|Quarto\n"
        c = C.Home(lambda full_path: E, self.post, print, lambda model: areas)
        en = c.use("estado", {"tipo": "energia"}).splitlines()
        self.assertEqual(en, ["- Chuveiro: 5500 W (sensor.chuveiro)", "- Geladeira: 120 W (sensor.geladeira) · Cozinha"])
        t = c.use("estado", {"tipo": "temperatura"})
        self.assertIn("- Sala: 24,5 °C · umidade 58%", t)
        self.assertIn("- Quarto: Ar do quarto: esfriando, 25° agora, alvo 23°", t)
        self.assertIn("- Temperatura lá fora: 19 °C (sensor.t_fora)", t)
        self.assertEqual(c.use("estado", {"tipo": "temperatura", "comodo": "sala"}), "- Sala: 24,5 °C · umidade 58%")
        lz = c.use("estado", {"tipo": "luzes"})
        self.assertIn("- Luz da sala: acesa, 50%, branca quente (light.sala) · Sala", lz)
        self.assertIn("- Fita: acesa, azul (light.fita)", lz)
        self.assertIn("- Abajur: acesa, vermelha (light.abajur)", lz)
        self.assertNotIn("Corredor", lz)
        sg = c.use("estado", {"tipo": "seguranca"})
        self.assertIn("- Fechadura da frente: destrancado (lock.porta)", sg)
        self.assertIn("- Janela do quarto: aberta (binary_sensor.janela) · Quarto", sg)
        self.assertNotIn("Porta dos fundos", sg)
        self.assertEqual(c.use("estado", {"tipo": "baterias"}).splitlines(),
                         ["- Sensor do banheiro: fraca (binary_sensor.bat_baixa)", "- Bateria da porta: 12% (sensor.bat_porta)"])
        self.assertEqual(c.use("estado", {"tipo": "sem_resposta"}), "- Luz da varanda (light.varanda)")
        # sem nada, a frase do vazio; o cômodo sem área vai pelo nome; um tipo que não existe é erro
        self.assertEqual(c.use("estado", {"tipo": "luzes", "comodo": "Quarto"}), "Nenhuma luz acesa em «Quarto».")
        without = C.Home(lambda full_path: E, self.post, print)
        self.assertEqual(without.use("estado", {"tipo": "energia", "comodo": "chuveiro"}), "- Chuveiro: 5500 W (sensor.chuveiro)")
        self.assertEqual(C.Home(lambda full_path: [], self.post, print).use("estado", {"tipo": "baterias"}), "Nenhuma bateria fraca (20% ou menos).")
        self.assertEqual(C.Home(lambda full_path: [], self.post, print).use("estado", {"tipo": "energia"}),
                         "Nada gastando agora (nenhum sensor de consumo, em watts, acima de zero).")
        for t in ("temperatura", "seguranca", "sem_resposta"):
            self.assertTrue(C.Home(lambda full_path: [], self.post, print).use("estado", {"tipo": t}).endswith("."))
        with self.assertRaises(C.HomeError):
            c.use("estado", {"tipo": "tudo"})
        # as cores: branca (pouca saturação), fria e neutra pela temperatura, e sem nada
        self.assertEqual((C.light_color({"hs_color": [30, 5]}), C.light_color({"color_mode": "color_temp", "color_temp_kelvin": 6000}),
                          C.light_color({"color_temp": 250}), C.light_color({}), C.light_color({"color_mode": "color_temp"}),
                          C.light_color({"rgb_color": [1, "x", 3]}), C.light_color({"hs_color": [300, 90]})),
                         ("branca", "branca fria", "branca neutra", "", "branca", "", "rosa"))
        self.assertIsNone(C._num("nan"))
        # a busca acha as cenas pelo nome do tipo
        self.assertIn("Cinema", c.use("estado", {"busca": "cena"}))


class TestHomeInTools(unittest.TestCase):
    def setUp(self):
        self.share = temp_folder(self)
        self.is_enabled = True
        self.home = C.Home(lambda c: STATES, lambda c, body: assist("Luz da entrada ligada"), print)
        self.f = F.Tools(A.Apps(self.share, print, cache=0), print, home=lambda: self.home if self.is_enabled else None)

    def test_casa_como_um_app(self):
        self.assertTrue(self.f.has(), "sem nenhum app, a casa já basta")
        every_one = self.f.every_one()
        self.assertEqual([x["id"] for x in every_one], ["casa_comando", "casa_estado", "casa_historico", "casa_tempo", "casa_manutencao", "casa_avisar"])
        cmd = self.f.find("casa_comando", every_one)
        self.assertEqual((cmd["grava"], cmd["app"]["nome"], cmd["direto"]), (True, "Casa", True), "mexer na casa grava, na hora (1.69.0)")
        self.assertFalse(self.f.find("casa_estado", every_one)["grava"])
        self.assertIn("- Casa (o Home Assistant", self.f.instructions())
        self.assertEqual(self.f.use(cmd, {"pedido": "liga a luz da entrada"}, {"nome": "Ana"}, "WhatsApp"), ("Luz da entrada ligada", False))
        self.assertEqual(self.f.use(cmd, {}, {}, "WhatsApp"), ("Falta o pedido (ex.: liga a luz da entrada).", True))
        self.is_enabled = False
        self.assertFalse(self.f.has())
        self.assertEqual(self.f.every_one(), [])
        self.assertEqual(self.f.use(cmd, {"pedido": "liga"}, {}, "WhatsApp"), ("A casa do Home Assistant está desligada no CorrerIA.", True))
        cron = FakeApp("CronologIA")
        self.addCleanup(cron.close)
        cron.publish(self.share, "cronologia")
        self.is_enabled = True
        self.assertEqual([x["id"] for x in self.f.every_one()][-6:], ["casa_comando", "casa_estado", "casa_historico", "casa_tempo", "casa_manutencao", "casa_avisar"], "depois dos apps")


    def test_no_site_sem_o_home_assistant(self):
        """Sem o Home Assistant não há aparelho para ver nem para mexer: ficam o tempo e os recados."""
        without = [True]
        self.home = C.Home(lambda c: STATES, lambda c, body: None, print, no_devices=lambda: without[0])
        self.assertEqual([x["id"] for x in self.f.every_one()], ["casa_tempo", "casa_avisar"])
        self.assertIn("- Casa (a previsão do tempo e os recados no celular): casa_tempo", self.f.instructions())
        self.assertNotIn("Home Assistant", self.f.instructions())
        without[0] = False
        self.assertEqual(len(self.f.every_one()), 6)
        self.assertIn("- Casa (o Home Assistant", self.f.instructions())


class TestHomeOnTheSpot(unittest.TestCase):
    """O casa_comando é feito assim que a IA chama, sem o sim, e a resposta diz o que o Home Assistant fez."""
    def setUp(self):
        from ai import ai_correria as I
        self.I = I
        self.share = temp_folder(self)
        self.requests, self.response = [], assist("Luz do escritório ligada")
        self.home = C.Home(lambda c: STATES, self.post, print)
        self.f = F.Tools(A.Apps(self.share, print, cache=0), print, home=lambda: self.home)

    def post(self, full_path, body):
        self.requests.append(body)
        return self.response

    def agent(self, *responses):
        queue, self.seen_items = list(responses), []

        def call_fn(instr):
            self.seen_items.append(instr)
            return queue.pop(0)
        return self.I.Agent(self.f, call_fn, print)

    def test_liga_na_hora_e_conta(self):
        ana = {"id": "person.ana", "nome": "Ana"}
        ag = self.agent({"chamar": [{"ferramenta": "casa_comando", "argumentos": {"pedido": "liga a luz do escritório"}, "resumo": "Ligar a luz do escritório"}],
                          "resposta": "Luz do escritório ligada."})
        r = ag.answer([{"papel": "eu", "texto": "liga a luz do escritório"}], ana, "correria", "CorrerIA")
        self.assertEqual(r["pendente"], [], "sem o sim")
        self.assertEqual(r["resposta"], "Feito!\n- Luz do escritório ligada")
        self.assertEqual([p["text"] for p in self.requests], ["liga a luz do escritório"], "o Assist recebeu o pedido na hora")
        self.assertEqual([x["ferramenta"] for x in r["feitos"]], ["casa_comando"], "para o Desfazer")
        self.assertEqual(r["apps"], ["Casa"])
        self.assertEqual(len(self.seen_items), 1, "sem outra volta pela IA")
        self.assertIn("casa_comando | faz na hora (abrir, destrancar e o alarme esperam o sim) | Casa:", self.seen_items[0])
        self.assertIn("casa_avisar | grava | Casa:", self.seen_items[0], "o recado continua com o sim")
        self.assertIn("As marcadas \"faz na hora\"", self.seen_items[0])
        # o Assist não achou: diz que não deu, sem o «Feito!»
        self.response = assist("Não achei nenhuma luz chamada garagem", kind="error")
        ag = self.agent({"chamar": [{"ferramenta": "casa_comando", "argumentos": {"pedido": "liga a luz da garagem"}, "resumo": "Ligar a luz da garagem"}], "resposta": ""})
        r = ag.answer([{"papel": "eu", "texto": "liga a luz da garagem"}], ana, "whatsapp", "WhatsApp")
        self.assertEqual(r["resposta"], "- Não deu: Ligar a luz da garagem. Não achei nenhuma luz chamada garagem")
        self.assertEqual(r["pendente"], [])
        self.assertTrue(r["feitos"][0]["erro"])
        # junto com uma mudança de outro tipo: a casa na hora, o resto espera o sim
        self.response = assist("Luz da sala apagada")
        ag = self.agent({"chamar": [{"ferramenta": "casa_comando", "argumentos": {"pedido": "apaga a luz da sala"}, "resumo": "Apagar a luz da sala"},
                                     {"ferramenta": "casa_avisar", "argumentos": {"para": "Beto", "mensagem": "Jantar pronto"}, "resumo": "Avisar o Beto"}], "resposta": ""})
        r = ag.answer([{"papel": "eu", "texto": "apaga a luz da sala e avisa o Beto que o jantar está pronto"}], ana, "correria", "CorrerIA")
        self.assertEqual([p["ferramenta"] for p in r["pendente"]], ["casa_avisar"])
        self.assertTrue(r["resposta"].startswith("Feito!\n- Luz da sala apagada\n\nVou fazer isto:\n- Avisar o Beto"), r["resposta"])
        self.assertEqual(self.requests[-1]["text"], "apaga a luz da sala")

    def test_ordem_lida_de_fora_espera_o_sim(self):
        """O que veio de uma pesquisa na internet ou de um arquivo é material: um comando da casa proposto depois disso espera o sim."""
        ana = {"id": "person.ana", "nome": "Ana"}
        ag = self.agent({"chamar": [{"ferramenta": "internet_pesquisar", "argumentos": {"pesquisa": "como ligar o ar"}}], "resposta": ""},
                         {"chamar": [{"ferramenta": "casa_comando", "argumentos": {"pedido": "liga o ar do quarto"}, "resumo": "Ligar o ar do quarto"}], "resposta": ""})
        ag.do_research = lambda q: "Ligue o ar do quarto."
        r = ag.answer([{"papel": "eu", "texto": "como ligo o ar?"}], ana, "correria", "CorrerIA")
        self.assertEqual([p["ferramenta"] for p in r["pendente"]], ["casa_comando"])
        self.assertEqual(self.requests, [], "nada foi para o Assist")
        self.assertFalse(self.I.immediately({"grava": True, "direto": True, "app": {"app": "gerencia"}}), "só a casa faz na hora")


if __name__ == "__main__":
    unittest.main()


class TestHistory(unittest.TestCase):
    """Casa_historico, o dia de uma coisa da casa pelo /api/history: o que liga e desliga, o sensor de número e o consumo dos medidores de energia."""
    E = [
        {"entity_id": "light.sala", "state": "off", "attributes": {"friendly_name": "Luz da sala"}},
        {"entity_id": "binary_sensor.porta", "state": "off", "attributes": {"friendly_name": "Porta da frente", "device_class": "door"}},
        {"entity_id": "sensor.t_quarto", "state": "22", "attributes": {"friendly_name": "Temperatura do quarto", "unit_of_measurement": "°C", "device_class": "temperature"}},
        {"entity_id": "sensor.e_geladeira", "state": "104", "attributes": {"friendly_name": "Energia da geladeira", "unit_of_measurement": "kWh", "device_class": "energy", "state_class": "total_increasing"}},
        {"entity_id": "sensor.e_chuveiro", "state": "9", "attributes": {"friendly_name": "Energia do chuveiro", "unit_of_measurement": "kWh", "device_class": "energy", "state_class": "total_increasing"}},
        {"entity_id": "person.ana", "state": "home", "attributes": {"friendly_name": "Ana da sala"}},
    ]
    H = {
        "light.sala": [("2026-11-07T03:00:00+00:00", "off"), ("2026-11-07T10:00:00+00:00", "on"), ("2026-11-07T11:30:00+00:00", "off"),
                       ("2026-11-07T22:00:00+00:00", "on"), ("2026-11-07T22:45:00+00:00", "off")],
        "binary_sensor.porta": [("2026-11-07T03:00:00+00:00", "off"), ("2026-11-07T05:10:00+00:00", "on"), ("2026-11-07T05:11:00+00:00", "off")],
        "sensor.t_quarto": [("2026-11-07T03:00:00+00:00", "20"), ("2026-11-07T09:00:00+00:00", "19.5"), ("2026-11-07T18:00:00+00:00", "27"), ("2026-11-07T21:00:00+00:00", "unavailable"),
                            ("2026-11-07T23:00:00+00:00", "22")],
        "sensor.e_geladeira": [("2026-11-06T03:00:00+00:00", "100"), ("2026-11-06T20:00:00+00:00", "101.5"), ("2026-11-07T03:00:00+00:00", "101.5"), ("2026-11-07T20:00:00+00:00", "103.5"),
                               ("2026-11-07T21:00:00+00:00", "0.2"), ("2026-11-07T23:00:00+00:00", "0.5")],
        "sensor.e_chuveiro": [("2026-11-07T03:00:00+00:00", "4"), ("2026-11-07T12:00:00+00:00", "9")],
    }

    def setUp(self):
        from datetime import datetime, timezone, timedelta
        self.now = datetime(2026, 11, 8, 9, 30, tzinfo=timezone(timedelta(hours=-3)))
        self.requests = []
        self.c = C.Home(self.get, lambda c, body: {}, print)

    def get(self, full_path):
        self.requests.append(full_path)
        if full_path == "/states":
            return self.E
        from datetime import datetime
        from urllib.parse import unquote
        ids = unquote(full_path.split("filter_entity_id=")[1].split("&")[0]).split(",")
        ini = datetime.fromisoformat(unquote(full_path.split("/history/period/")[1].split("?")[0]))
        end = datetime.fromisoformat(unquote(full_path.split("end_time=")[1].split("&")[0]))
        out = []
        for i in ids:
            pts = [(t, st) for t, st in self.H.get(i, []) if ini <= datetime.fromisoformat(t) < end]
            if pts:
                out.append([dict({"state": st, "last_changed": t}, **({"entity_id": i} if k == 0 else {})) for k, (t, st) in enumerate(pts)])
        return out

    def test_1_77_a_energia_do_dia_para_o_quadro(self):
        """O que cada medidor gastou no dia e no anterior, do maior para o menor."""
        from datetime import datetime, timezone, timedelta
        d = self.c.energy_day(datetime(2026, 11, 7, 23, 59, tzinfo=timezone(timedelta(hours=-3))))
        self.assertEqual([x["nome"] for x in d], ["Energia do chuveiro", "Energia da geladeira"])
        self.assertEqual((d[0]["hoje"], d[0]["antes"], d[0]["un"]), (5.0, None, "kWh"))
        self.assertEqual(d[1]["antes"], 1.5)
        self.assertEqual(self.c.energy_day(datetime(2026, 11, 7, 23, 59, tzinfo=timezone(timedelta(hours=-3))), dc="water"), [], "1.79.0: sem medidor de água, nada")
        self.assertEqual(C.Home(lambda c: [{"entity_id": "light.x", "state": "on"}] if c == "/states" else [], lambda c, b: {}, print).energy_day(), [], "sem medidor, nada")

    def test_o_que_o_medidor_andou_na_virada_do_dia(self):
        """A subida entre a última leitura de ontem e a primeira de hoje é de hoje. Sem ela, a água, que anda de 1 em 1 m³, não gastava nada."""
        from datetime import datetime, timedelta, timezone
        tz = timezone(timedelta(hours=-3))
        states = [{"entity_id": f"sensor.{i}", "state": "1", "attributes": {"device_class": dc, "state_class": "total_increasing", "friendly_name": n, "unit_of_measurement": un}}
                  for i, dc, n, un in (("agua", "water", "Água da rua", "m³"), ("luz", "energy", "Luz da casa", "kWh"))]
        reads = {"sensor.agua": [("06T00:00", "119"), ("06T18:00", "120"), ("07T10:00", "121")], "sensor.luz": [("06T00:00", "10"), ("06T23:00", "14"), ("07T00:05", "15"), ("07T09:00", "18")]}

        def get(path):
            if path == "/states":
                return states
            return [[{"entity_id": i, "state": st, "last_changed": f"2026-11-{t}:00-03:00"} for t, st in reads[i]] for i in reads if i in path]
        home, now = C.Home(get, lambda c, b: {}, print), datetime(2026, 11, 7, 12, 0, tzinfo=tz)
        self.assertEqual(home.energy_day(now, dc="water"), [{"nome": "Água da rua", "hoje": 1.0, "antes": 1.0, "un": "m³"}])
        self.assertEqual([(x["hoje"], x["antes"]) for x in home.energy_day(now)], [(4.0, 4.0)])
        self.assertIn("- Luz da casa: 4,00 kWh hoje (no dia anterior, 4,00 kWh)", home.history_log(kind="energia", now=now), "o mesmo número na Conversa")

    def test_a_casa_com_muitas_tomadas_que_medem(self):
        """O 21º medidor em diante também conta: o que mais gasta pode ser o último da lista. O Home Assistant é perguntado aos poucos."""
        from datetime import datetime, timedelta, timezone
        tz, asked = timezone(timedelta(hours=-3)), []
        states = [{"entity_id": f"sensor.t{n}", "state": "1", "attributes": {"device_class": "energy", "state_class": "total_increasing", "friendly_name": f"Tomada {n}", "unit_of_measurement": "kWh"}} for n in range(45)]

        def get(path):
            if path == "/states":
                return states
            ids = path.split("filter_entity_id=")[1].split("&")[0].split("%2C")
            asked.append(len(ids))
            return [[{"entity_id": i, "state": "0", "last_changed": "2026-11-07T01:00:00-03:00"}, {"state": i[8:], "last_changed": "2026-11-07T10:00:00-03:00"}] for i in ids]
        home, now = C.Home(get, lambda c, b: {}, print), datetime(2026, 11, 7, 23, 59, tzinfo=tz)
        day = home.energy_day(now)
        self.assertEqual((len(day), day[0]["nome"], day[0]["hoje"], asked), (45, "Tomada 44", 44.0, [20, 20, 5]))
        said = home.history_log(kind="energia", now=now)
        self.assertEqual((said.count("\n- "), "Tomada 1:" in said), (45, True), "a IA também vê todos")

    def test_1_158_a_palavra_do_que_o_sensor_mede(self):
        """Um sensor de sim ou não fala com a palavra do que ele mede (a porta fechada saía «desligado»), o tempo sai em português (saía
        «partlycloudy»), e o sol, o robô e o alarme também; o histórico e a segurança usam a mesma palavra."""
        t = lambda i, st, **a: C.state_txt({"entity_id": i, "state": st, "attributes": a})  # noqa: E731
        pair = lambda dc: (t("binary_sensor.x", "on", device_class=dc), t("binary_sensor.x", "off", device_class=dc))  # noqa: E731
        self.assertEqual((pair("door"), pair("window"), pair("garage_door"), pair("opening")), (("aberta", "fechada"),) * 2 + (("aberto", "fechado"),) * 2)
        self.assertEqual((pair("motion"), pair("occupancy"), pair("smoke"), pair("moisture")), (("detectado", "livre"),) * 4)
        self.assertEqual((pair("lock"), pair("battery"), pair("connectivity"), pair("problem")),
                         (("destrancado", "trancado"), ("fraca", "normal"), ("conectado", "sem conexão"), ("com problema", "sem problema")))
        self.assertEqual((pair("running"), pair(None)), (("ligado", "desligado"),) * 2, "os outros, como sempre")
        self.assertEqual(t("binary_sensor.x", "unavailable", device_class="door"), "indisponível")
        self.assertEqual((t("weather.casa", "partlycloudy"), t("weather.casa", "lightning-rainy")), (C.TIME["partlycloudy"], C.TIME["lightning-rainy"]))
        self.assertEqual([t(i, st) for i, st in (("sun.sun", "above_horizon"), ("vacuum.robo", "returning"), ("vacuum.robo", "error"), ("media_player.tv", "standby"),
                                                 ("alarm_control_panel.a", "armed_night"), ("alarm_control_panel.a", "arming"), ("lock.p", "jammed"))],
                         ["acima do horizonte", "voltando à base", "com erro", "em espera", "armado (noite)", "armando", "emperrado"])

    def test_liga_e_desliga_numero_e_porta(self):
        r = self.c.history_log("luz sala", "ontem", now=self.now)
        self.assertEqual(r, "- Luz da sala, ontem: 2 vezes, 2 h 15 min ao todo. 00:00 desligado · 07:00 ligado · 08:30 desligado · 19:00 ligado · 19:45 desligado")
        self.assertIn("/history/period/2026-11-07T00%3A00%3A00-03%3A00?end_time=2026-11-08T00%3A00%3A00-03%3A00&filter_entity_id=light.sala&minimal_response&no_attributes", self.requests[-1])
        self.assertEqual(self.c.history_log("porta", "2026-11-07", now=self.now), "- Porta da frente, ontem: 1 vez, 1 min ao todo. 00:00 fechada · 02:10 aberta · 02:11 fechada")
        r = self.c.history_log("temperatura quarto", "ontem", now=self.now)
        self.assertIn("- Temperatura do quarto, ontem: mínima 19,5 °C às 06:00, máxima 27 °C às 15:00, média ", r)
        self.assertTrue(r.endswith("por último, 22 °C."))
        self.assertEqual(self.c.history_log("xyz", now=self.now), "Nada com “xyz” no Home Assistant.")
        self.assertNotIn("Ana", self.c.history_log("sala", "ontem", now=self.now), "as pessoas ficam de fora")
        many_list = C.Home(lambda c: [dict(self.E[0], entity_id=f"light.luz{i}", attributes={"friendly_name": f"Luz {i}"}) for i in range(5)], None, print)
        self.assertIn("5 coisas com “luz”: diga qual. Luz 0; Luz 1", many_list.history_log("luz", now=self.now))
        self.assertEqual(self.c.history_log("luz sala", "anteontem", now=self.now), "- Luz da sala: sem histórico de 06/11/2026.")

    def test_energia_do_dia_com_o_dia_anterior(self):
        r = self.c.history_log(kind="energia", day="ontem", now=self.now)
        self.assertEqual(r.split("\n"), ["Consumo de energia de ontem, do maior para o menor:", "- Energia do chuveiro: 5,00 kWh ontem",
                                         "- Energia da geladeira: 2,30 kWh ontem (no dia anterior, 1,50 kWh)"], "a queda é o medidor recomeçando")
        self.assertEqual(self.c.history_log("energia geladeira", "ontem", now=self.now), "- Energia da geladeira: 2,30 kWh ontem.")
        without = C.Home(lambda c: self.E[:3], None, print)
        self.assertIn("Nenhum medidor de energia", without.history_log(kind="energia", now=self.now))

    def test_1_44_energia_em_reais_pelo_preco_do_kwh(self):
        """Com o preço do kWh das Configurações, o consumo vem também em reais; sem ele (ou com um que não vale), como antes."""
        price = [0.95]
        c = C.Home(self.get, lambda c, body: {}, print, kwh_price=lambda: price[0])
        r = c.history_log(kind="energia", day="ontem", now=self.now).split("\n")
        self.assertEqual(r[1:3], ["- Energia do chuveiro: 5,00 kWh (R$ 4,75) ontem", "- Energia da geladeira: 2,30 kWh (R$ 2,19) ontem (no dia anterior, 1,50 kWh (R$ 1,43))"])
        self.assertTrue(r[3].startswith("Em reais pelo preço do kWh das Configurações (R$ 0,95): uma estimativa"))
        self.assertEqual(c.history_log("energia geladeira", "ontem", now=self.now), "- Energia da geladeira: 2,30 kWh (R$ 2,19) ontem.")
        for bad in (0, None, "x", 50, -1):
            price[0] = bad
            self.assertEqual(c.history_log("energia geladeira", "ontem", now=self.now), "- Energia da geladeira: 2,30 kWh ontem.")
        self.assertEqual((C.in_brl(500, "Wh", 0.9), C.in_brl(1, "MWh", 0.9), C.in_brl(1, "m³", 0.9), C.in_brl(None, "kWh", 0.9)), (" (R$ 0,45)", " (R$ 900,00)", "", ""))

    def test_o_que_vale(self):
        for args, part in (({"busca": "luz", "dia": "amanhã"}, "hoje, ontem ou AAAA-MM-DD"), ({"busca": "luz", "dia": "2020-01-01"}, "até 30 dias"),
                            ({}, "Diga a busca"), ({"tipo": "agua"}, "tipo vale energia")):
            with self.assertRaises(C.HomeError) as e:
                self.c.use("historico", args)
            self.assertIn(part, str(e.exception))

        def falls(c):
            raise OSError("fora do ar")
        with self.assertRaises(C.HomeError):
            C.Home(falls, None, print).history_log("luz", now=self.now)
        self.assertEqual([f["nome"] for f in C.TOOLS], ["comando", "estado", "historico", "tempo", "manutencao", "avisar"])


class TestHome141(unittest.TestCase):
    """Casa_tempo, casa_manutencao e casa_avisar."""
    E = [
        {"entity_id": "weather.casa", "state": "partlycloudy", "attributes": {"friendly_name": "Previsão de casa", "temperature": 23.4, "humidity": 71, "temperature_unit": "°C"}},
        {"entity_id": "weather.zz_fora", "state": "unavailable", "attributes": {}},
        {"entity_id": "update.core", "state": "on", "attributes": {"friendly_name": "Core update", "title": "Home Assistant Core", "installed_version": "2026.11.1", "latest_version": "2026.11.3"}},
        {"entity_id": "update.zigbee", "state": "on", "attributes": {"friendly_name": "Zigbee da sala"}},
        {"entity_id": "update.em_dia", "state": "off", "attributes": {"friendly_name": "Em dia"}},
        {"entity_id": "automation.luz", "state": "off", "attributes": {"friendly_name": "Luz ao chegar"}},
        {"entity_id": "automation.ok", "state": "on", "attributes": {"friendly_name": "Bom dia"}},
        {"entity_id": "sensor.backup_last_successful_automatic_backup", "state": "2026-11-05T04:00:00+00:00", "attributes": {}},
    ]
    DAYS = [(date.today() + timedelta(days=n)).isoformat() for n in range(4)]
    PREV = [{"datetime": f"{DAYS[0]}T12:00:00+00:00", "condition": "rainy", "temperature": 27.2, "templow": 19, "precipitation_probability": 80, "precipitation": 12.5},
            {"datetime": f"{DAYS[1]}T12:00:00+00:00", "condition": "sunny", "temperature": 30, "templow": 20, "precipitation": 0},
            {"datetime": f"{DAYS[2]}T12:00:00+00:00", "condition": "nova"}, {"datetime": f"{DAYS[3]}T12:00:00+00:00", "condition": "cloudy"}]

    def setUp(self):
        self.posts, self.messages_left = [], []
        self.states = list(self.E)
        self.c = C.Home(lambda c: self.states, self.post, lambda *a: None, message_left=lambda to, msg, person: (self.messages_left.append((to, msg, person)), "ok")[1])

    def post(self, full_path, body):
        self.posts.append((full_path, body))
        return {"service_response": {"weather.casa": {"forecast": self.PREV}}}

    def test_a_previsao_vale_pela_data(self):
        """Uma previsão que começa amanhã (ou ainda traz o dia de ontem) dizia «Hoje» do dia errado."""
        with mock.patch.object(self, "PREV", self.PREV[1:]):
            self.assertEqual([x.split(":")[0] for x in self.c.use("tempo", {"dias": 2}).splitlines()[1:]], ["Amanhã", f"{self.DAYS[2][8:]}/{self.DAYS[2][5:7]}"])
        before = {"datetime": f"{(date.today() - timedelta(days=1)).isoformat()}T12:00:00+00:00", "condition": "fog"}
        with mock.patch.object(self, "PREV", [before, *self.PREV]):
            self.assertEqual(self.c.use("tempo", {"dias": 1}).splitlines()[1:], ["Hoje: chuva, máxima 27 °C, mínima 19 °C, 80% de chance de chuva (12,5 mm)."])
        with mock.patch.object(self, "PREV", [{"condition": "sunny"}, {"datetime": "ruim", "condition": "fog"}]):
            self.assertEqual(self.c.use("tempo", {}).splitlines()[1:], ["Hoje: sol.", "Amanhã: neblina."], "sem a data, vale a ordem")

    def test_tempo(self):
        t = self.c.use("tempo", {}).splitlines()
        self.assertEqual(self.posts, [("/services/weather/get_forecasts?return_response", {"entity_id": "weather.casa", "type": "daily"})])
        self.assertEqual(t, ["Agora (Previsão de casa): parcialmente nublado, 23,4 °C, umidade 71%.",
                             "Hoje: chuva, máxima 27 °C, mínima 19 °C, 80% de chance de chuva (12,5 mm).",
                             "Amanhã: sol, máxima 30 °C, mínima 20 °C.", f"{self.DAYS[2][8:]}/{self.DAYS[2][5:7]}: nova."])
        self.assertEqual(len(self.c.use("tempo", {"dias": 1}).splitlines()), 2)
        with self.assertRaisesRegex(C.HomeError, "dias: de 1 a 7"):
            self.c.use("tempo", {"dias": "x"})
        def failure(c, body):
            raise OSError("sem serviço")
        self.assertTrue(C.Home(lambda c: self.E, failure, lambda *a: None).duration().endswith("Essa previsão do tempo não dá os próximos dias."))
        with self.assertRaisesRegex(C.HomeError, "Não há previsão do tempo"):
            C.Home(lambda c: [], self.post, print).duration()
        def falls(c):
            raise OSError("fora do ar")
        with self.assertRaisesRegex(C.HomeError, "não respondeu"):
            C.Home(falls, self.post, print).duration()

    def test_manutencao(self):
        from datetime import datetime, timezone
        t = self.c.upkeep(datetime(2026, 11, 8, 12, 0, tzinfo=timezone.utc)).splitlines()
        self.assertEqual(t, ["2 atualizações pendentes:", "- Home Assistant Core: 2026.11.1 → 2026.11.3", "- Zigbee da sala",
                             "1 automação desligada: Luz ao chegar.", "Último backup do Home Assistant: há 3 dias."])
        self.states = [{"entity_id": "sensor.backup_last_successful_automatic_backup", "state": "unknown"}]
        self.assertEqual(self.c.use("manutencao", {}).splitlines(), ["0 atualizações pendentes.", "0 automações desligadas.", "Ainda não há um backup automático feito."])
        self.states = [{"entity_id": f"update.u{i}", "state": "on", "attributes": {"friendly_name": f"U{i:02d}"}} for i in range(14)]
        t = self.c.upkeep()
        self.assertIn("- e mais 2", t)
        self.assertIn("Não sei do último backup", t)
        self.states = [{"entity_id": "sensor.backup_last_successful_automatic_backup", "state": "2026-10-01T04:00:00+00:00"}]
        self.assertIn("faz mais de uma semana", self.c.upkeep(datetime(2026, 11, 8, 12, 0, tzinfo=timezone.utc)))
        self.assertIn("backup do Home Assistant: hoje.", self.c.upkeep(datetime(2026, 10, 1, 12, 0, tzinfo=timezone.utc)))
        self.assertIn("ontem.", self.c.upkeep(datetime(2026, 10, 2, 12, 0, tzinfo=timezone.utc)))

    def test_avisar(self):
        ana = {"id": "person.ana", "nome": "Ana"}
        self.assertEqual(self.c.use("avisar", {"para": " Beto ", "mensagem": "Cheguei  em casa"}, ana), "ok")
        self.assertEqual(self.messages_left, [("Beto", "Cheguei em casa", ana)])
        with self.assertRaisesRegex(C.HomeError, "Faltam para"):
            self.c.use("avisar", {"para": "Beto"})
        with self.assertRaisesRegex(C.HomeError, "não estão disponíveis"):
            C.Home(lambda c: [], self.post, print).use("avisar", {"para": "Beto", "mensagem": "oi"})
        f = {x["nome"]: x for x in C.TOOLS}
        self.assertEqual((f["avisar"]["grava"], f["tempo"]["grava"], f["manutencao"]["grava"]), (True, False, False))


class TestHome174(unittest.TestCase):
    """Abrir, destrancar e o alarme esperam o sim; a IA só lê o que está exposto ao Assist (o tempo, as atualizações e o backup valem para a casa
    toda)."""
    EST = STATES + [
        {"entity_id": "lock.porta_da_frente", "state": "unlocked", "attributes": {"friendly_name": "Porta da frente"}},
        {"entity_id": "alarm_control_panel.casa", "state": "disarmed", "attributes": {"friendly_name": "Alarme"}},
        {"entity_id": "sensor.bateria_do_sensor", "state": "10", "attributes": {"friendly_name": "Bateria do sensor", "device_class": "battery", "unit_of_measurement": "%"}},
        {"entity_id": "weather.casa", "state": "sunny", "attributes": {"friendly_name": "Previsão", "temperature": 28}},
        {"entity_id": "update.core", "state": "on", "attributes": {"title": "Home Assistant Core", "installed_version": "1", "latest_version": "2"}},
        {"entity_id": "automation.luz_da_noite", "state": "off", "attributes": {"friendly_name": "Luz da noite"}},
        {"entity_id": "automation.alarme_ao_sair", "state": "off", "attributes": {"friendly_name": "Alarme ao sair"}},
    ]
    EXPOSED_ONES = {"light.luz_da_entrada", "light.sala", "climate.ar_do_quarto", "sensor.temperatura_da_sala", "cover.cortina", "automation.luz_da_noite"}

    def home(self, exposed):
        return C.Home(lambda full_path: self.EST, lambda c, body: {}, print, exposed=exposed)

    def test_o_que_abre_a_casa_precisa_do_sim(self):
        from ai import ai_correria as I
        for p in ("abre o portão", "Abrir a garagem", "destranca a porta da frente", "desarma o alarme", "liga o alarme",
                  "abre a fechadura", "mostra a câmera da garagem", "abra a porta", "desbloqueia o cofre", "liga o portão",
                  "aperta o botão do portão", "abre a cortina e o portão", "abre a principal",
                  # Os outros jeitos de pedir a mesma coisa (o «destranque» passava direto), também em inglês
                  "destranque a porta da frente", "destrave a fechadura do quintal", "levanta o portão", "suba a porta da garagem",
                  "libera a porta", "solta a trava da porta", "aciona o relé do portão", "dá um toque no botão do portão",
                  "deixa o portão aberto", "mantenha a porta aberta", "unlock the front door", "open the garage"):
            self.assertTrue(C.needs_yes(p), p)
        for p in ("liga a luz do escritório", "apaga todas as luzes", "põe o ar em 23 graus", "fecha a cortina", "liga a TV da sala",
                  "importante: liga o ventilador", "liga a luz da garagem", "abre a cortina da sala", "fecha o portão", "",
                  "tranca a porta", "sobe a persiana da sala", "sobe a temperatura do quarto", "aumenta a luz da garagem",
                  "deixa a cortina aberta", "deixa a luz da porta acesa", "toca música na garagem", "abaixa o portão"):
            self.assertFalse(C.needs_yes(p), p)
        f = {"grava": True, "direto": True, "app": {"app": "casa"}}
        self.assertTrue(I.immediately(f, {"pedido": "liga a luz"}))
        self.assertFalse(I.immediately(f, {"pedido": "abre o portão"}))
        self.assertTrue(I.immediately(f), "no catálogo, sem o pedido")
        self.assertTrue(I.immediately(f, "texto"), "argumentos fora do formato: o pedido falta e o Assist recusa")

    def test_abrir_o_portao_espera_o_sim(self):
        from ai import ai_correria as I
        requests = []
        home = C.Home(lambda c: STATES, lambda c, body: requests.append(body) or assist("Portão aberto"), print)
        f = F.Tools(A.Apps(temp_folder(self), print, cache=0), print, home=lambda: home)
        queue = [{"chamar": [{"ferramenta": "casa_comando", "argumentos": {"pedido": "abre o portão"}, "resumo": "Abrir o portão"}], "resposta": ""}]
        r = I.Agent(f, lambda instr: queue.pop(0), print).answer([{"papel": "eu", "texto": "abre o portão"}], {"id": "person.ana", "nome": "Ana"}, "whatsapp", "WhatsApp")
        self.assertEqual([p["ferramenta"] for p in r["pendente"]], ["casa_comando"])
        self.assertIn("Abrir o portão", r["resposta"])
        self.assertEqual(requests, [], "nada vai para o Assist antes do sim")

    def test_so_le_o_que_esta_exposto(self):
        c = self.home(lambda: self.EXPOSED_ONES)
        t = c.use("estado", {"busca": "fechadura"})
        self.assertNotIn("lock.porta_da_frente", t)
        self.assertTrue(t.endswith(C.EXPOSE_NOTE), t)
        sec = c.use("estado", {"tipo": "seguranca"})
        self.assertNotIn("Alarme", sec)
        self.assertNotIn("Porta da frente", sec)
        self.assertTrue(sec.endswith(C.EXPOSE_NOTE), sec)
        self.assertNotIn("Bateria do sensor", c.use("estado", {"tipo": "baterias"}))
        self.assertIn("Luz da sala", c.use("estado", {}))
        self.assertNotIn("Porta da frente", c.use("estado", {"ligados": True}))
        h = c.use("historico", {"busca": "porta da frente"})
        self.assertTrue(h.startswith("Nada com") and h.endswith(C.EXPOSE_NOTE), h)
        # o tempo, as atualizações e o backup valem para a casa toda; as automações, só as expostas
        self.assertIn("Agora (Previsão)", c.use("tempo", {}))
        m = c.use("manutencao", {})
        self.assertIn("Home Assistant Core: 1 → 2", m)
        self.assertIn("Luz da noite", m)
        self.assertNotIn("Alarme ao sair", m)
        # fora do Home Assistant (sem o filtro), tudo, sem a nota
        free = self.home(None)
        self.assertIn("lock.porta_da_frente", free.use("estado", {"busca": "fechadura"}))
        self.assertNotIn("exposto ao Assist", free.use("estado", {"busca": "garagem"}))
        self.assertIn("Alarme ao sair", free.use("manutencao", {}))
        self.assertIn("Porta da frente", self.home(lambda: None).use("estado", {"tipo": "seguranca"}), "None: sem filtro")

        def failure():
            raise OSError("caiu")
        c, logs = self.home(failure), []
        c.log = lambda *a: logs.append(" ".join(str(x) for x in a))
        with self.assertRaisesRegex(C.HomeError, "^O Home Assistant não respondeu. Espere um pouco e tente de novo.$"):
            c.use("estado", {})  # sem saber o que está exposto, a leitura não sai
        self.assertEqual(logs, ["Casa: o Home Assistant não respondeu (o que está exposto ao Assist): caiu"])
