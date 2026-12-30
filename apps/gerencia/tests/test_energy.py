"""Conta de luz pelo consumo: o energy_meter.py (os medidores, as estatísticas do Home Assistant, a conta), a escolha guardada, o fixo do mês com a
projeção (só enquanto não está pago), o preço pela IA e a ferramenta do CorrerIA. O Home Assistant é de mentira; o medidor, o consumo e o preço
são inventados."""
import json
import os
import unittest
from pathlib import Path
from datetime import datetime, timedelta
import unittest.mock as mock

from tests.base import import_server
from tests.fakes import FakeWS
S = import_server()
from tests.test_integration import data as dados_base  # noqa: E402
from integrations import energy_meter as E  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402
from assistant import energy  # noqa: E402

NOW = datetime(2026, 11, 16, 12, 0).astimezone()
MED = [{"id": "sensor.energia_da_casa", "nome": "Energia da casa"}]


class Base(unittest.TestCase):
    def setUp(self):
        if os.path.exists(S.ENERGY_FILE):
            os.remove(S.ENERGY_FILE)
        self.addCleanup(lambda: os.path.exists(S.ENERGY_FILE) and os.remove(S.ENERGY_FILE))
        before = S.load()
        self.addCleanup(lambda: S.save(before, version=False))
        S.save(dados_base(), version=False)
        self.kwh = [120]
        for name, val in (("energy_meters", lambda: MED), ("energy_kwh", lambda sensor, now: self.kwh[0])):
            p = mock.patch.object(S, name, val)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(E, "local_now", lambda: NOW)
        p.start()
        self.addCleanup(p.stop)

    def enable(self, **more):
        return S.change_energy({"fixo": "r-net", "sensor": "sensor.energia_da_casa", "preco": "0,95", "extra": "20%", "ligado": True, **more})

    def of_month(self):
        return next((l for l in S.load()["lancamentos"] if l.get("recorrencia") == "r-net" and l.get("competencia") == "2026-11"), None)


class Module(unittest.TestCase):
    def test_medidores_pedido_e_resposta(self):
        est = [{"entity_id": "sensor.b", "attributes": {"friendly_name": "Zeta", "device_class": "energy", "state_class": "total_increasing", "unit_of_measurement": "kWh"}},
               {"entity_id": "sensor.a", "attributes": {"device_class": "energy", "state_class": "total", "unit_of_measurement": "Wh"}},
               {"entity_id": "sensor.potencia", "attributes": {"device_class": "power", "state_class": "measurement", "unit_of_measurement": "W"}},
               {"entity_id": "sensor.gas", "attributes": {"device_class": "energy", "state_class": "total", "unit_of_measurement": "m³"}},
               {"entity_id": "light.sala", "attributes": {}}, "ruim", {"entity_id": "sensor.sem"}]
        self.assertEqual(E.meters(est), [{"id": "sensor.a", "nome": "sensor.a"}, {"id": "sensor.b", "nome": "Zeta"}])
        self.assertEqual(E.meters(None), [])
        p = E.request("sensor.a", NOW)
        self.assertEqual((p["type"], p["statistic_ids"], p["period"], p["types"], p["units"], p["start_time"][:19]),
                         ("recorder/statistics_during_period", ["sensor.a"], "day", ["change"], {"energy": "kWh"}, "2026-11-01T00:00:00"))
        self.assertEqual(E.kwh_from_response({"sensor.a": [{"change": 10.5}, {"change": 2}, {"change": -1}, {"change": None}, {"change": True}, "x"]}, "sensor.a"), 12.5)
        for empty in ({}, {"sensor.a": []}, {"sensor.a": [{"change": 0}]}, None, {"sensor.a": "x"}):
            self.assertIsNone(E.kwh_from_response(empty, "sensor.a"))

    def test_1_133_2_o_aparelho_e_o_comodo_no_nome(self):
        def med(eid, name):
            return {"entity_id": eid, "attributes": {"friendly_name": name, "device_class": "energy", "state_class": "total_increasing", "unit_of_measurement": "kWh"}}
        est = [med("sensor.geladeira_consumo", "Consumo total"), med("sensor.chuveiro_consumo", "Consumo total"),
               med("sensor.tomada_a", "Consumo total"), med("sensor.tomada_b", "Consumo total"),
               med("sensor.forno", "Forno Consumo total"), med("sensor.sem_onde", "Casa")]
        self.assertEqual(E.meter_ids(est), [x["entity_id"] for x in est])
        where = {"sensor.geladeira_consumo": ["Geladeira", "Cozinha"], "sensor.chuveiro_consumo": ["Chuveiro", "Banheiro"],
                "sensor.tomada_a": ["Tomada", ""], "sensor.tomada_b": ["Tomada", None], "sensor.forno": ["Forno", "Cozinha"],
                "sensor.sem_onde": "x"}
        self.assertEqual(E.meters(est, where), [
            {"id": "sensor.sem_onde", "nome": "Casa"},
            {"id": "sensor.chuveiro_consumo", "nome": "Consumo total · Chuveiro · Banheiro"},
            {"id": "sensor.geladeira_consumo", "nome": "Consumo total · Geladeira · Cozinha"},
            {"id": "sensor.tomada_a", "nome": "Consumo total · Tomada (tomada_a)"},
            {"id": "sensor.tomada_b", "nome": "Consumo total · Tomada (tomada_b)"},
            {"id": "sensor.forno", "nome": "Forno Consumo total · Cozinha"}])
        self.assertEqual([x["nome"] for x in E.meters(est[:2])],
                         ["Consumo total (chuveiro_consumo)", "Consumo total (geladeira_consumo)"], "sem o onde, o id distingue")
        self.assertEqual(E.label("Sala", "  sala ", "Sala de estar"), "Sala · Sala de estar")
        self.assertEqual(len(E.label("x" * 80, "y" * 30)), 100)

    def test_conta_atual_e_projetada(self):
        c = E.account(120, 0.95, 20, datetime(2026, 11, 16, 12, 0))
        self.assertEqual(c, {"kwh": 120, "atual": 136.8, "projetado": 264.77, "dia": 16, "dias": 30, "kwh_projetado": 232.3})
        self.assertEqual(E.obs(c), "Energia: 120,0 kWh até o dia 16 (R$ 136,80) · projeção do mês: 232,3 kWh (R$ 264,77)")
        self.assertEqual(E.account(10, 1, 0, datetime(2026, 11, 1, 6, 0))["projetado"], 300.0, "no primeiro dia, a conta é de um dia inteiro")
        self.assertEqual(E.account(300, 1, 0, datetime(2026, 11, 30, 23, 59))["projetado"], 300.01)
        self.assertEqual([E.number(v, 0, 200) for v in ("20%", "0,5", 3, "abc", None, True, 500, "-1", [], {}, float("nan"), float("inf"))],
                         [20.0, 0.5, 3.0, None, None, None, None, None, None, None, None, None])
        self.assertIsNotNone(E.local_now().tzinfo)


class Server(Base):
    def test_1_133_1_os_fixos_que_valem_pelo_nome(self):
        """Os fixos de despesa que valem neste mês ou depois, pelo nome; o que acabou sai, menos o escolhido."""
        d = S.load()
        d["recorrencias"] += [
            {"id": "r-agua", "tipo": "despesa", "descricao": "Água", "valor": 80, "dia": 5, "inicio": "2026-01", "fim": "2099-12"},
            {"id": "r-velho", "tipo": "despesa", "descricao": "Aluguel antigo", "valor": 900, "dia": 1, "inicio": "2000-01", "fim": "2001-01"},
            {"id": "r-luz", "tipo": "despesa", "descricao": "Luz Exemplo", "valor": 0.01, "dia": 10, "inicio": "2026-01"}]
        S.save(d, version=False)
        names = [f["nome"] for f in S.energy_state()["fixos"]]
        self.assertEqual(names, ["Água", "Internet", "Luz Exemplo"], "pelo nome; o que acabou sai; a receita não entra")
        S.change_energy({"fixo": "r-velho"})
        self.assertIn("Aluguel antigo", [f["nome"] for f in S.energy_state()["fixos"]], "o escolhido fica, mesmo acabado")

    def test_escolher_ligar_e_o_fixo_do_mes(self):
        e = S.energy_state()
        self.assertEqual((e["ligado"], e["fixos"], e["medidores"], e["ultimo"]), (False, [{"id": "r-net", "nome": "Internet"}], MED, None))
        for body, sentence in (({"ligado": True}, "Antes de ligar"), ({"fixo": "nao-existe"}, "um fixo que exista"), ({"fixo": "r-sal"}, "um fixo que exista"),
                             ({"sensor": "light.sala"}, "um medidor de energia"), ({"preco": "50"}, "entre R$ 0,01 e R$ 10,00"), ({"extra": "900"}, "de 0 a 200")):
            with self.assertRaises(ValueError) as cm:
                S.change_energy(body)
            self.assertIn(sentence, str(cm.exception))
        self.assertIsNone(self.of_month())
        rev = S.load()["rev"]
        e = self.enable()
        self.assertEqual((e["ligado"], e["preco"], e["extra"], e["erro"]), (True, 0.95, 20.0, ""))
        self.assertEqual(e["ultimo"], {"kwh": 120.0, "atual": 136.8, "projetado": 264.77, "dia": 16, "dias": 30, "kwh_projetado": 232.3, "mes": "2026-11", "pago": False})
        x = self.of_month()
        self.assertEqual((x["valor"], x["pago"], x["descricao"], x["categoria"]), (264.77, False, "Internet", "c-casa"), "o fixo do mês fica com a projeção")
        self.assertEqual(x["obs"], "Energia: 120,0 kWh até o dia 16 (R$ 136,80) · projeção do mês: 232,3 kWh (R$ 264,77)")
        self.assertEqual(S.load()["rev"], rev + 1)
        self.assertEqual(next(r for r in S.load()["recorrencias"] if r.get("id") == "r-net")["valor"], 120, "o fixo dos outros meses não muda")
        S.refresh_energy()
        self.assertEqual(S.load()["rev"], rev + 1, "sem mudança, não regrava")
        self.kwh[0] = 150
        S.refresh_energy()
        x = self.of_month()
        self.assertEqual((x["valor"], x["obs"].count("Energia:")), (330.97, 1), "o consumo andou: o valor e a linha são trocados")
        self.assertEqual(len([l for l in S.load()["lancamentos"] if l.get("recorrencia") == "r-net"]), 1)

    def test_desligar_enquanto_le_o_medidor(self):
        """Uma trava só e ler-mudar-gravar: desligar a Conta de luz (ou outro pedido trocar o preço) enquanto a rotina lê o
        medidor fica como a pessoa deixou (antes, a rotina gravava por cima o energia.json lido antes e a conta voltava
        ligada), e a leitura de antes da mudança não muda nada."""
        def new_price():
            c = S._energy_read()
            c["preco"] = 1.5
            S._energy_write(c)
        self.enable()
        value = self.of_month()["valor"]
        for change, awaited in ((lambda: S.change_energy({"ligado": False}), {"ligado": False, "preco": 0.95}),
                               (new_price, {"ligado": True, "preco": 1.5})):
            with self.subTest(esperado=awaited):
                self.enable()
                before = S._energy_read()

                def read_meter(sensor, now, change=change):
                    change()  # muda enquanto o Home Assistant responde
                    return 999
                with mock.patch.object(S, "energy_kwh", read_meter):
                    S.refresh_energy()
                c = S._energy_read()
                self.assertEqual({k: c.get(k) for k in awaited}, awaited, "fica o que mudou")
                self.assertEqual((c.get("ultimo"), c.get("em")), (before.get("ultimo"), before.get("em")), "a leitura de antes da mudança não vale")
                self.assertEqual(self.of_month()["valor"], value, "o fixo não muda")

    def test_pago_nao_muda_e_os_erros(self):
        self.enable()
        d = S.load()
        x = next(l for l in d["lancamentos"] if l.get("recorrencia") == "r-net")
        x.update(pago=True, obs="paga no dia 20")
        S.save(d, version=False)
        self.kwh[0] = 400
        e = S.refresh_energy()
        self.assertEqual((self.of_month()["valor"], self.of_month()["obs"], e["ultimo"]["pago"], e["ultimo"]["kwh"]), (264.77, "paga no dia 20", True, 400.0), "pago: o valor fica; o atual e o projetado continuam à vista")
        self.kwh[0] = None
        self.assertEqual(S.refresh_energy()["erro"], "O medidor ainda não tem consumo guardado neste mês.")
        with mock.patch.object(S, "energy_kwh", side_effect=RuntimeError("x")):
            self.assertEqual(S.refresh_energy()["erro"], "Não consegui ler o medidor no Home Assistant agora.")
        self.kwh[0] = 10
        d = S.load()
        d["recorrencias"] = [r for r in d["recorrencias"] if r.get("id") != "r-net"]
        S.save(d, version=False)
        self.assertIn("não existe mais", S.refresh_energy()["erro"])
        S.change_energy({"ligado": False})
        self.assertFalse(S.refresh_energy()["ligado"])
        self.assertFalse(S.live_energy())
        with mock.patch.object(S, "refresh_energy", side_effect=RuntimeError("x")):
            S.energy_without_error()

    def test_de_tempos_em_tempos_e_a_obs_de_antes(self):
        d = S.load()
        d["lancamentos"].append({"id": "l-net", "tipo": "despesa", "descricao": "Internet", "valor": 120, "data": "2026-11-25", "pago": False, "recorrencia": "r-net",
                                 "competencia": "2026-11", "obs": "plano novo"})
        S.save(d, version=False)
        self.enable(extra="")
        x = self.of_month()
        self.assertEqual((x["id"], x["valor"]), ("l-net", 220.65))
        self.assertTrue(x["obs"].startswith("plano novo · Energia: 120,0 kWh"), "o que a pessoa escreveu fica")
        self.assertFalse(S.live_energy())
        c = S._energy_read()
        c["em"] = "2026-01-01T00:00:00"
        S._energy_write(c)
        self.assertTrue(S.live_energy())
        c["em"] = "ruim"
        S._energy_write(c)
        self.assertTrue(S.live_energy())
        with open(S.ENERGY_FILE, "w", encoding="utf-8") as f:
            f.write("[1]")
        self.assertEqual(S._energy_read(), {})

    def test_preco_pela_ia_ou_escrito(self):
        d = S.load()
        d["ajustes"]["ia"] = False
        S.save(d, version=False)
        with self.assertRaises(ValueError) as cm:
            S.change_energy({"buscar_preco": True, "onde": "Cidade Exemplo, EX"})
        self.assertIn("A IA está desligada: escreva o preço", str(cm.exception))
        self.assertEqual(S.change_energy({"preco": "1,10"})["preco"], 1.1, "sem a IA, o campo é livre")
        d = S.load()
        d["ajustes"]["ia"] = True
        S.save(d, version=False)
        with self.assertRaises(ValueError) as cm:
            S.change_energy({"buscar_preco": True, "onde": "x"})
        self.assertIn("Diga a cidade", str(cm.exception))
        response = {"service_response": {"data": json.dumps({"preco_kwh": 0.87, "sem_impostos": 0.7, "distribuidora": "Luz Exemplo", "bandeira": "verde",
                                                               "como": "0,70 com os impostos", "fonte": "https://luz.exemplo/tarifas"})}}
        with mock.patch.object(S, "IA_MOCK", False), mock.patch.object(S, "ai_call", return_value=response) as ia:
            e = S.change_energy({"buscar_preco": True, "onde": "  Cidade   Exemplo, EX "})
            self.assertIn("Cidade Exemplo, EX", ia.call_args[0][1]["instructions"])
            self.assertIn("com o ICMS, o PIS e a COFINS", ia.call_args[0][1]["instructions"])
        self.assertEqual((e["preco"], e["onde"], e["tarifa"]["distribuidora"], e["tarifa"]["fonte"], e["tarifa"]["sem_impostos"]), (0.87, "Cidade Exemplo, EX", "Luz Exemplo", "https://luz.exemplo/tarifas", 0.7))
        for bad in ({"service_response": {"data": '{"erro": "sem_tarifa"}'}}, {"service_response": {"data": '{"preco_kwh": 900}'}}, None):
            with mock.patch.object(S, "IA_MOCK", False), mock.patch.object(S, "ai_call", return_value=bad), self.assertRaises(ValueError) as cm:
                S.change_energy({"buscar_preco": True, "onde": "Cidade Exemplo"})
            self.assertIn("não achou o preço do kWh", str(cm.exception))
        with mock.patch.object(S, "IA_MOCK", False), mock.patch.object(S, "ai_call", side_effect=S.HaError("fora do ar")), self.assertRaises(ValueError):
            S.change_energy({"buscar_preco": True, "onde": "Cidade Exemplo"})
        self.assertEqual(S._energy_read()["preco"], 0.87, "o que falhou não troca o preço")
        with mock.patch.object(S, "IA_MOCK", True):
            self.enable()
            e = S.change_energy({"buscar_preco": True, "onde": "Cidade Exemplo"})
        self.assertEqual((e["preco"], e["ultimo"]["atual"]), (0.98, 141.12), "ligado: a conta já sai com o preço novo")

    def test_1_158_o_preco_sozinho_e_o_aviso(self):
        def settings(**aj):
            d = S.load()
            d["ajustes"].update(aj)
            S.save(d, version=False)
            return S.load()["ajustes"]
        self.assertEqual(settings(ia=True, en_cada=7, en_aviso=True, en_para=["person.ana", "person.ana", "luz", 3])["en_para"], ["person.ana"])
        self.assertEqual(settings(en_cada=9)["en_cada"], 9, "1.192.0: o Outro aceita o número livre")
        for bad in (-1, 366, 7.5, True, "7"):
            self.assertEqual(settings(en_cada=bad)["en_cada"], 0, "fora de 1 a 365 dias, nunca")
        self.assertEqual(settings(en_cada=30, en_aviso="sim")["en_aviso"], False)
        settings(en_cada=7, en_aviso=True)
        self.assertFalse(S.energy_live_price(), "sem a cidade, não busca")
        with mock.patch.object(S, "IA_MOCK", True):
            self.enable(onde="Cidade Exemplo, EX")  # 0,95; a IA simulada acha 0,98
        self.assertTrue(S.energy_live_price(), "nunca buscou")
        sent = []
        people_list = [{"id": "person.ana", "celulares": ["mobile_app_ana"]}, {"id": "person.beto", "celulares": ["mobile_app_beto"]}]
        submit = lambda targets, text, tag, **k: sent.append((targets, text, tag, k)) or len(targets)  # noqa: E731
        with mock.patch.object(S.TIP_NOTICES, "people_list", return_value=people_list), mock.patch.object(S.TIP_NOTICES, "submit", side_effect=submit), \
                mock.patch.object(S, "IA_MOCK", True):
            self.assertEqual(S.energy_price_auto(), 1)
            self.assertEqual(sent[0][0], ["mobile_app_ana"], "só quem foi escolhido")
            self.assertEqual(sent[0][1]["message"], "O kWh foi de R$ 0,95 para R$ 0,98 (Distribuidora Exemplo). A conta de luz já usa o novo.")
            self.assertEqual((sent[0][2], sent[0][3]), ("gerencia-kwh", {"group": "gerencia-kwh", "channel": "Conta de luz"}))
            u = S._energy_read()["ultimo"]
            self.assertEqual((S._energy_read()["preco"], u["atual"], self.of_month()["valor"]), (0.98, 141.12, u["projetado"]), "a conta já usa o novo")
            self.assertFalse(S.energy_live_price(), "acabou de buscar")
            self.assertTrue(S.energy_live_price(datetime.now() + timedelta(days=7, minutes=1)), "7 dias depois")
            self.assertEqual(S.energy_price_auto(), 0, "o mesmo preço: nada de aviso")
            S.change_energy({"preco": "0,5"})
            settings(en_aviso=False)
            self.assertEqual(S.energy_price_auto(), 0, "sem o Avisar, só troca o preço")
            self.assertEqual((S._energy_read()["preco"], len(sent)), (0.98, 1))
            settings(en_aviso=True, en_para=[])
            S.change_energy({"preco": "0,5"})
            self.assertEqual(S.energy_price_auto(), 0, "sem ninguém escolhido")
        with mock.patch.object(S, "IA_MOCK", False), mock.patch.object(S, "ai_call", side_effect=S.HaError("fora do ar")):
            c = S._energy_read()
            c.update(preco_auto_em="2026-01-01T00:00:00", tarifa=None)
            S._energy_write(c)
            self.assertTrue(S.energy_live_price())
            self.assertEqual(S.energy_price_auto(), 0, "a IA fora do ar: fica o preço de antes")
            self.assertFalse(S.energy_live_price(), "e não tenta de novo a cada minuto")
        c = S._energy_read()
        c["preco_auto_em"] = "estragado"
        S._energy_write(c)
        self.assertTrue(S.energy_live_price(), "uma data que não abre conta como nunca")
        settings(en_cada=0)
        self.assertFalse(S.energy_live_price(), "Nunca")
        settings(en_cada=15, ia=False)
        self.assertFalse(S.energy_live_price(), "sem a IA")

    def test_1_102_1_o_preco_do_kwh_vai_para_o_correria(self):
        """O preço do kWh é escrito só aqui; com a opção CorrerIA ligada, vai no correria.json, e o CorrerIA usa."""
        d = S.load()
        d.setdefault("ajustes", {})["correria"] = True
        S.save(d, version=False)
        self.addCleanup(lambda: S.CORRERIA.publish(False))
        S.publish_to_correria()
        read = lambda: json.loads(Path(S.CORRERIA.share_file).read_text(encoding="utf-8"))  # noqa: E731
        self.assertNotIn("kwh_preco", read(), "sem o preço, nada")
        S.change_energy({"preco": "0,95"})
        self.assertEqual(read()["kwh_preco"], 0.95)
        S.change_energy({"extra": "10"})
        self.assertEqual(read()["kwh_preco"], 0.95)
        S.change_energy({"preco": "1,10"})
        self.assertEqual(read()["kwh_preco"], 1.1)
        S.change_energy({"preco": ""})
        self.assertNotIn("kwh_preco", read())
        # o arquivo do CorrerIA que não dá para gravar não impede de guardar o preço
        with mock.patch.object(S, "publish_to_correria", side_effect=OSError("sem a pasta")), mock.patch.object(S, "log") as log:
            S.change_energy({"preco": "0,80"})
        self.assertEqual(S.energy_state()["preco"], 0.8)
        self.assertIn("kWh", str(log.call_args[0][0]))

    def test_1_217_0_o_preco_do_kwh_vai_para_o_integracao(self):
        """O InventarIA 1.232.0 conta em reais o que cada item gasta de luz, com o preço daqui; não depende do CorrerIA."""
        S.publish_integration()
        read = lambda: json.loads(Path(S.CONNECTION.share_file).read_text(encoding="utf-8"))  # noqa: E731
        self.assertNotIn("kwh_preco", read(), "sem o preço, nada")
        S.change_energy({"preco": "0,95"})
        self.assertEqual(read()["kwh_preco"], 0.95, "o preço novo vai na hora")
        S.change_energy({"preco": ""})
        self.assertNotIn("kwh_preco", read())
        with mock.patch.object(S, "publish_to_correria", side_effect=OSError("sem a pasta")), mock.patch.object(S, "log"):
            S.change_energy({"preco": "0,80"})
        self.assertEqual(read()["kwh_preco"], 0.8, "um arquivo que falha não segura o outro")

    def test_ferramenta_e_rotas(self):
        t = S.use_tool({"nome": "conta_de_luz", "argumentos": {}})["texto"]
        self.assertIn("está desligada", t)
        self.enable()
        t = S.use_tool({"nome": "conta_de_luz", "argumentos": {}})["texto"].split("\n")
        self.assertEqual(t[:4], ["Internet, pelo consumo de energia deste mês:", "- Até hoje (dia 16 de 30): 120,0 kWh, R$ 136,80", "- Projeção do mês: 232,3 kWh, R$ 264,77",
                                 "Conta: kWh × R$ 0,9500 + 20%."])
        self.assertEqual(t[4], "O fixo deste mês fica com a projeção até ser pago.")
        with self.assertRaises(LookupError):
            F.call_fn("conta_de_luz", {}, dados_base())
        self.assertEqual(energy.electricity_bill_text({"ligado": True, "ultimo": None, "erro": ""}, {}), "Ainda não há consumo lido neste mês.")
        self.assertIn("já está pago", energy.electricity_bill_text({"ligado": True, "fixo": "x", "preco": 1, "extra": 0, "erro": "Aviso.",
                                                           "ultimo": {"kwh": 1, "atual": 1, "projetado": 2, "dia": 1, "dias": 30, "kwh_projetado": 2, "pago": True}}, {}))
        from tests.base import Server as Srv
        s = Srv(env={"GERENCIA_ENERGIA_MOCK": json.dumps({"medidores": MED, "kwh": 50})})
        self.addCleanup(s.stop)
        e = s.get("/api/energia")[2]
        self.assertEqual((e["ligado"], e["medidores"], e["disponivel"]), (False, MED, True))
        st, _, r = s.post("/api/energia", {"ligado": True})
        self.assertEqual((st, r["erro"]), (400, "Antes de ligar, escolha o fixo, o medidor e o preço do kWh."))


    def test_1_143_1_o_valor_do_mes_travado(self):
        """O /api/state diz o fixo (energia_auto, só ligada) e o editar_lancamento não muda o valor deste mês dele sem o pago."""
        from datetime import date
        self.assertEqual(S.energy_auto(), "")
        self.enable()
        self.assertEqual(S.energy_auto(), "r-net")
        today = date(2026, 11, 16)
        d = S.load()
        x = self.of_month()
        for args in ({"id": x["id"], "valor": 99}, {"id": x["id"], "valor": 99, "pago": False}, {"id": "v:r-net:2026-11", "valor": 99}):
            with self.assertRaises(definitions.ToolError) as cm:
                F.call_fn("editar_lancamento", args, d, today=today, light_power="r-net")
            self.assertIn("vem do consumo de energia", str(cm.exception))
        F.call_fn("editar_lancamento", {"id": x["id"], "descricao": "Luz"}, d, today=today, light_power="r-net")  # sem o valor, muda
        # O mês que vem também (o valor entra pelo consumo quando o mês começa)
        with self.assertRaises(definitions.ToolError):
            F.call_fn("editar_lancamento", {"id": "v:r-net:2026-12", "valor": 99}, d, today=today, light_power="r-net")
        F.call_fn("editar_lancamento", {"id": "v:r-net:2026-12", "valor": 99, "pago": True}, d, today=today, light_power="r-net")  # pago, muda
        t, _ = F.call_fn("editar_lancamento", {"id": x["id"], "valor": 201.3, "pago": True}, d, today=today, light_power="r-net")
        self.assertIn("201,30", t)
        F.call_fn("editar_lancamento", {"id": x["id"], "valor": 205}, d, today=today, light_power="r-net")  # já pago, muda
        F.call_fn("editar_lancamento", {"id": x["id"], "valor": 206, "pago": False}, d, today=today)  # desligada, muda
        # pelo servidor: o deste mês de verdade
        ym = date.today().strftime("%Y-%m")
        d = S.load()
        d["lancamentos"].append({"id": "l-mes", "tipo": "despesa", "descricao": "Internet", "valor": 50, "data": ym + "-25", "pago": False,
                                 "recorrencia": "r-net", "competencia": ym})
        S.save(d, version=False)
        with self.assertRaises(definitions.ToolError):
            S.use_tool({"nome": "editar_lancamento", "argumentos": {"id": "l-mes", "valor": 70}})
        S.use_tool({"nome": "editar_lancamento", "argumentos": {"id": "l-mes", "valor": 70, "pago": True}})
        self.assertEqual(next(l for l in S.load()["lancamentos"] if l["id"] == "l-mes")["valor"], 70)
        S.change_energy({"ligado": False})
        self.assertEqual(S.energy_auto(), "")
        from tests.base import Server as Srv
        s = Srv(env={"GERENCIA_ENERGIA_MOCK": json.dumps({"medidores": MED, "kwh": 50})})
        self.addCleanup(s.stop)
        self.assertEqual((s.get("/api/state")[2]["energia_auto"], s.get("/api/rev")[2]["energia_auto"]), ("", ""))


class Real(unittest.TestCase):
    def test_o_consumo_pelas_estatisticas_do_home_assistant(self):
        def answer(c):
            return [{"id": c["id"], "type": "result", "success": True, "result": {"sensor.e": [{"start": 1, "end": 2, "change": 4.5}, {"change": 5.5}]}}]
        ws = FakeWS(answer)
        self.addCleanup(ws.close)
        with mock.patch.object(S, "HA_WS", ws.url), mock.patch.object(S, "TOKEN", "token-teste"):
            self.assertEqual(S.energy_kwh("sensor.e", NOW), 10.0)
        request = next(m for m in (json.loads(x[2]) for x in ws.received if x[0] == 1) if m.get("type") == "recorder/statistics_during_period")
        self.assertEqual((request["statistic_ids"], request["period"]), (["sensor.e"], "day"))
        est = [{"entity_id": "sensor.e", "attributes": {"friendly_name": "Medidor", "device_class": "energy", "state_class": "total", "unit_of_measurement": "kWh"}}]
        with mock.patch.object(S, "ha_request", return_value=est):
            self.assertEqual(S.energy_meters(), [{"id": "sensor.e", "nome": "Medidor"}])
        with mock.patch.object(S, "ha_request", side_effect=S.HaError("x")):
            self.assertEqual(S.energy_meters(), [])
        # O aparelho e o cômodo, num pedido só (o modelo do Home Assistant)
        requests = []

        def ha(method, full_path, body=None):
            requests.append((method, full_path, body))
            return est if full_path == "/states" else '{"sensor.e": ["Geladeira", "Cozinha"], "ruim": "x"}'
        with mock.patch.object(S, "ha_request", side_effect=ha):
            self.assertEqual(S.energy_meters(), [{"id": "sensor.e", "nome": "Medidor · Geladeira · Cozinha"}])
        self.assertEqual((requests[1][0], requests[1][1], requests[1][2]["variables"]), ("POST", "/template", {"ids": ["sensor.e"]}))
        self.assertIn("area_name(e)", requests[1][2]["template"])
        with mock.patch.object(S, "ha_request", side_effect=lambda m, c, b=None: est if c == "/states" else (_ for _ in ()).throw(S.HaError("sem modelo"))):
            self.assertEqual(S.energy_meters(), [{"id": "sensor.e", "nome": "Medidor"}], "sem o modelo, o nome de sempre")
        with mock.patch.object(S, "ha_request", side_effect=lambda m, c, b=None: est if c == "/states" else {"sensor.e": ["Aparelho", ""]}):
            self.assertEqual(S.energy_meters(), [{"id": "sensor.e", "nome": "Medidor · Aparelho"}])
        self.assertEqual(S.energy_where([]), {})
        with mock.patch.object(S, "ENERGY_MOCK", "ruim"):
            self.assertIsNone(S._energy_mock())
        with mock.patch.object(S, "ENERGY_MOCK", json.dumps({"medidores": [{"id": "sensor.x", "nome": "X"}, 1], "kwh": 7})):
            self.assertEqual((S.energy_meters(), S.energy_kwh("sensor.x", NOW)), ([{"id": "sensor.x", "nome": "X"}], 7))
