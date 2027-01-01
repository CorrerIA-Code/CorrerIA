"""Sensor.economia_melhor_loja (onde a lista toda sai mais barata) e binary_sensor.economia_oferta (uma oferta de um item da lista), com o Home
Assistant falso. O sensor.economia_hora_de_repor (SE-EC1), o sensor.economia_gasolina (SE-EC2) e a volta dos sensores depois de o Home Assistant
reiniciar (SE-VA2, o sensors_iteration)."""
import unittest
from datetime import datetime, timedelta

from support import Scenario, category

ITEM_LIST = [{"produto": "Arroz 5 kg", "qtd": 2}, {"produto": "Café Pilão 500 g"}, {"produto": "Detergente"}, {"produto": "Sem preço"}]


def offers_json(**more):
    groceries = category("mercados", [("sol", "Mercado Sol", 0.8), ("mar", "Mercado Mar", 1.5), ("longe", "Longe", 9.0)], offers=[
        {"id": "g-cafe", "rede": "sol", "produto": "Café Pilão 500 g", "preco_normal": 20.0, "preco_oferta": 15.0, "tipo": "promo", "valido_ate": "2099-12-31"},
        {"id": "b-arroz", "rede": "mar", "produto": "Arroz tipo 1 5 kg", "preco_normal": 30.0, "preco_oferta": 27.0, "tipo": "promo"},
        {"id": "b-leite", "rede": "mar", "produto": "Leite integral", "preco_normal": 6.0, "preco_oferta": 4.0, "tipo": "promo"}])
    online = category("online", [("mercadolivre", "Mercado Livre", None)])
    d = {"versao": 2, "gerado_em": "2026-11-09T08:00:00-03:00", "categorias": [groceries, online], "lista": [
        {"produto": "Arroz 5 kg", "precos": {"sol": 25.0, "mar": 28.0, "longe": 10.0, "mercadolivre": {"preco": 5.0, "frete": 0}}},
        {"produto": "Café Pilão 500 g", "precos": {"sol": 18.0, "mar": {"preco": 19.0, "clube": 16.0}}},
        {"produto": "Detergente", "precos": {"mar": 2.5}}]}
    d.update(more)
    return d


class BestStore(Scenario):
    def states(self, **cfg):
        self.config(lista=ITEM_LIST, categorias=["mercados", "online"], **cfg)
        self.offers(offers_json())
        return self.S.list_states()

    def test_a_loja_com_mais_itens_e_o_menor_total(self):
        m = self.states()["sensor.economia_melhor_loja"]
        a = m["attributes"]
        self.assertEqual(m["state"], "Mercado Mar", "tem os três itens com preço; o Mercado Sol, só dois")
        self.assertEqual((a["total"], a["itens"], a["faltam"], a["tipo"], a["distancia_km"]), (77.5, 3, 1, "Mercado", 1.5), "2 × 28 + 19 + 2,50")
        self.assertEqual(a["economia"], 0, "mais caro que a média nos dois que o Mercado Sol também tem")
        self.assertEqual(a["segunda"], {"loja": "Mercado Sol", "total": 68.0, "itens": 2})
        self.assertEqual(a["atualizado"], "2026-11-09T08:00:00-03:00")

    def test_o_preco_a_parte_nao_conta(self):
        """O Roteiro da tela deixa de fora o kit e o preço baixo demais; no sensor, na Conversa e no economia_roteiro, eles entravam no total da loja."""
        self.config(lista=ITEM_LIST, categorias=["mercados", "online"], correria=True)
        of = offers_json()
        of["lista"][0]["a_parte"] = {"mar": "kit"}
        of["lista"][2]["precos"]["sol"], of["lista"][2]["a_parte"] = 0.25, {"sol": "baixo"}
        self.offers(of)
        a = self.S.list_states()["sensor.economia_melhor_loja"]["attributes"]
        self.assertEqual((a["itens"], a["total"], a["segunda"]), (2, 21.5, {"loja": "Mercado Sol", "total": 68.0, "itens": 2}), "19 + 2,50 no Mar; o arroz dele é um kit")
        self.assertIn("- Mercado Sol: 2 itens, R$ 68,00", self.S.use_tool("roteiro", {}, "Claude"))

    def test_socio_do_clube_e_loja_longe_ou_online_ficam_de_fora(self):
        a = self.states(clubes=["mar"])["sensor.economia_melhor_loja"]["attributes"]
        self.assertEqual(a["total"], 74.5, "o café com o preço do clube")
        self.assertEqual(a["segunda"]["loja"], "Mercado Sol", "a loja a 9 km (fora do raio) e o Mercado Livre não contam")

    def test_a_economia_e_a_que_sai_mais_barata_com_os_mesmos_itens(self):
        """Café: 10 e 14, média 12; dois cafés economizam 4. Detergente: 3 e 2, média 2,50; perde 0,50. Ao todo, 3,50 no Mercado Sol."""
        self.config(lista=[{"produto": "Café Pilão 500 g", "qtd": 2}, {"produto": "Detergente"}], categorias=["mercados"])
        self.offers(offers_json(lista=[{"produto": "Café Pilão 500 g", "precos": {"mar": 14, "sol": 10}}, {"produto": "Detergente", "precos": {"mar": 2, "sol": 3}}]))
        m = self.S.list_states()["sensor.economia_melhor_loja"]
        a = m["attributes"]
        self.assertEqual((m["state"], a["itens"], a["total"], a["economia"]), ("Mercado Sol", 2, 23, 3.5), "2 × 10 + 3; o Mercado Mar fica em 2 × 14 + 2")
        self.assertEqual(a["segunda"], {"loja": "Mercado Mar", "total": 30, "itens": 2})

    def test_sem_preco_nenhum(self):
        self.config(lista=[{"produto": "Nada"}])
        self.offers({"categorias": [], "lista": []})
        m = self.S.list_states()["sensor.economia_melhor_loja"]
        self.assertEqual((m["state"], m["attributes"]["itens"], m["attributes"]["faltam"]), ("unknown", 0, 1))
        self.assertEqual(self.S.list_states()["binary_sensor.economia_oferta"]["state"], "off")


class ListOffer(Scenario):
    def test_oferta_que_bate_com_um_item(self):
        self.config(lista=ITEM_LIST, categorias=["mercados", "online"])
        self.offers(offers_json())
        o = self.S.list_states()["binary_sensor.economia_oferta"]
        a = o["attributes"]
        self.assertEqual((o["state"], a["itens"], a["maior_desconto"], a["icon"]), ("on", 2, 25, "mdi:sale"))
        self.assertEqual(a["ofertas"][0], {"item": "Café Pilão 500 g", "produto": "Café Pilão 500 g", "loja": "Mercado Sol", "preco": 15.0,
                                           "preco_normal": 20.0, "desconto": 25, "valido_ate": "2099-12-31"})
        self.assertEqual([x["item"] for x in a["ofertas"]], ["Café Pilão 500 g", "Arroz 5 kg"], "o leite não está na lista")

    def test_escondida_nao_conta(self):
        self.config(lista=[{"produto": "Café Pilão 500 g"}], ocultas=["g-cafe"])
        self.offers(offers_json())
        self.assertEqual(self.S.list_states()["binary_sensor.economia_oferta"]["state"], "off")


class Publish(Scenario):
    def test_liga_publica_os_dois_e_desliga_tira(self):
        S, ha = self.S, self.ha
        self.config(lista=ITEM_LIST, sensores=True)
        self.offers(offers_json())
        S.publishes_list_sensors()
        self.assertEqual(ha.states["sensor.economia_melhor_loja"]["state"], "Mercado Mar")
        self.assertEqual(ha.states["binary_sensor.economia_oferta"]["state"], "on")
        n = len(ha.requests_of("/states/sensor.economia_melhor_loja", "POST"))
        S.publishes_list_sensors()
        self.assertEqual(len(ha.requests_of("/states/sensor.economia_melhor_loja", "POST")), n, "nada mudou: não manda de novo")
        S._sensor_list["em"] -= 901
        S.publishes_list_sensors()
        self.assertEqual(len(ha.requests_of("/states/sensor.economia_melhor_loja", "POST")), n + 1, "a cada 15 minutos, de novo")
        self.config(lista=ITEM_LIST, sensores=False)
        S.publishes_usage_sensor()
        self.assertNotIn("sensor.economia_melhor_loja", ha.states)
        self.assertNotIn("binary_sensor.economia_oferta", ha.states)

    def test_desligado_ou_sem_home_assistant_nao_publica(self):
        S, ha = self.S, self.ha
        self.config(lista=ITEM_LIST)
        S.publishes_list_sensors()
        S.ha_token = lambda: None
        self.config(lista=ITEM_LIST, sensores=True)
        S.publishes_list_sensors()
        self.assertFalse(ha.requests_of("/states/sensor.economia_melhor_loja"))

    def test_home_assistant_fora_avisa_uma_vez(self):
        S = self.S
        self.config(lista=ITEM_LIST, sensores=True)
        S.HA_API = "http://127.0.0.1:9/api"
        S.publishes_list_sensors()
        S.publishes_list_sensors()
        self.assertEqual(len([m for m in self.log if m.startswith("sensores da lista:")]), 1)
        self.assertIsNone(S._sensor_list["sig"])


def day(S, k):
    """Hoje mais k dias (AAAA-MM-DD), pelo hoje do app."""
    return (datetime.strptime(S.today_br(), "%Y-%m-%d") + timedelta(days=k)).date().isoformat()


class RestockTime(Scenario):
    def restock(self, S):
        return [{"nome": "Papel-toalha", "cada": 7, "unidade": "dia", "desde": day(S, -10)},  # na hora desde 3 dias atrás
                {"nome": "Detergente", "cada": 7, "unidade": "dia", "desde": day(S, -10)},  # na hora, mas já na lista
                {"nome": "Água sanitária", "cada": 1, "unidade": "semana", "desde": day(S, -7)},  # na hora hoje
                {"nome": "Sabão em pó", "cada": 7, "unidade": "dia", "desde": day(S, -3)},  # volta em 4 dias
                {"nome": "Esponja", "cada": 1, "unidade": "mes", "desde": day(S, -1)}]  # volta em um mês: fora

    def test_os_da_reposicao_na_hora_que_nao_estao_na_lista(self):
        S = self.S
        self.config(lista=[{"produto": "Detergente"}], reposicao=self.restock(S))
        self.offers({"categorias": [], "lista": []})
        e = S.list_states()[S.SENSOR_RESTOCK]
        a = e["attributes"]
        self.assertEqual(e["state"], 2)
        self.assertEqual(a["itens"], [{"nome": "Papel-toalha", "desde": day(S, -3)}, {"nome": "Água sanitária", "desde": day(S, 0)}])
        self.assertEqual(a["proximos_7_dias"], [{"nome": "Sabão em pó", "quando": day(S, 4)}])
        self.assertEqual((a["friendly_name"], a["unit_of_measurement"], a["state_class"], a["icon"]),
                         ("EconomIA: hora de repor", "itens", "measurement", "mdi:cart-arrow-down"))
        self.assertEqual(S.charts_data(S.load_config())["hora_de_repor"], 2, "a mesma conta do indicadores hora_de_repor")

    def test_reposicao_vazia(self):
        self.config()
        e = self.S.restock_time_state(self.S.load_config())
        self.assertEqual((e["state"], e["attributes"]["itens"], e["attributes"]["proximos_7_dias"], e["attributes"]["icon"]), (0, [], [], "mdi:cart-check"))


class Gasoline(Scenario):
    def series(self, months):
        self.S.write_json(self.S.COMB_MONTH, {"versao": 1, "cidade": "Cidade Exemplo", "uf": "ES", "meses": months})

    def test_o_preco_o_etanol_e_a_variacao(self):
        S = self.S
        month = S.today_br()[:7]
        a, m = int(month[:4]), int(month[5:])
        before = f"{a - (m == 1):04d}-{(m - 2) % 12 + 1:02d}"
        self.series({before: {"gasolina": [6.0, 10]}, month: {"gasolina": [6.2, 10], "etanol": [4.2, 8]}})
        self.config()
        e = S.list_states()[S.SENSOR_GASOLINE]
        a = e["attributes"]
        self.assertEqual((e["state"], a["etanol"], a["abasteca_com"], a["variacao_mes"]), (6.2, 4.2, "etanol", 3.3), "o etanol a 68% da gasolina")
        self.assertEqual((a["friendly_name"], a["unit_of_measurement"], a["state_class"]), ("EconomIA: gasolina", "R$/L", "measurement"))
        self.assertNotIn("device_class", a, "o monetary não aceita por litro")
        self.series({month: {"gasolina": [6.0, 10], "etanol": [4.5, 8]}})
        a = S.gas_state()["attributes"]
        self.assertEqual((a["abasteca_com"], a["variacao_mes"]), ("gasolina", None), "75%: gasolina; sem o mês de antes, sem a variação")
        self.config(etanol_ate=76)
        self.assertEqual(S.list_states()[S.SENSOR_GASOLINE]["attributes"]["abasteca_com"], "etanol", "o número do carro da casa")

    def test_sem_preco_e_sem_os_postos(self):
        S = self.S
        self.config()
        e = S.gas_state()
        self.assertEqual((e["state"], e["attributes"]["etanol"], e["attributes"]["abasteca_com"]), ("unknown", None, None))
        self.series({day(S, -70)[:7]: {"gasolina": [5.8, 3]}, S.today_br()[:7]: {"gasolina": [6.0, 3]}})
        self.assertIsNone(S.gas_state()["attributes"]["variacao_mes"], "o mês de antes sem preço: sem a variação")
        self.config(postos=False)
        self.assertNotIn(S.SENSOR_GASOLINE, S.list_states())

    def test_desligar_os_postos_tira_do_home_assistant(self):
        S, ha = self.S, self.ha
        self.config(sensores=True)
        S.publishes_list_sensors()
        self.assertIn(S.SENSOR_GASOLINE, ha.states)
        self.config(sensores=True, postos=False)
        S.publishes_list_sensors()
        self.assertNotIn(S.SENSOR_GASOLINE, ha.states)
        n = len(ha.requests_of("/states/" + S.SENSOR_GASOLINE, "DELETE"))
        S._sensor_list["em"] -= 901
        S.publishes_list_sensors()
        self.assertEqual(len(ha.requests_of("/states/" + S.SENSOR_GASOLINE, "DELETE")), n, "já tirado: não pede de novo")
        S.publishes_list_sensors(force=True)
        self.assertEqual(len(ha.requests_of("/states/" + S.SENSOR_GASOLINE, "DELETE")), n + 1, "forçado: o que ficou de antes")


class Return(Scenario):
    """SE-VA2: o Home Assistant que reiniciou esquece os sensores; o laço confere a cada 5 minutos."""

    def test_um_sumido_manda_todos_de_novo(self):
        S, ha = self.S, self.ha
        self.config(lista=ITEM_LIST, sensores=True)
        self.offers(offers_json())
        S.publishes_usage_sensor()
        S.sensors_iteration(now=1000.0)
        self.assertEqual(S.sent_sensors(), sorted(S.SENSOR_LIST + (S.SENSOR_USAGE,)))
        ha.states.clear()  # o Home Assistant reiniciou
        S.sensors_iteration(now=1100.0)
        self.assertEqual(ha.states, {}, "antes dos 5 minutos: nem pergunta")
        S.sensors_iteration(now=1400.0)
        self.assertTrue(ha.requests_of("/states/binary_sensor.economia_oferta", "GET"), "pergunta pelo primeiro, em ordem alfabética")
        for ent in S.SENSOR_LIST + (S.SENSOR_USAGE,):
            self.assertIn(ent, ha.states, f"{ent} volta na hora")

    def test_o_que_existe_ou_fora_do_ar_nao_manda(self):
        S, ha = self.S, self.ha
        self.config(lista=ITEM_LIST, sensores=True)
        S.sensors_iteration(now=1000.0)
        n = len(ha.requests_of("/states/sensor.economia_melhor_loja", "POST"))
        S.sensors_iteration(now=1400.0)
        self.assertEqual(len(ha.requests_of("/states/sensor.economia_melhor_loja", "POST")), n, "está lá: nada muda")
        S.HA_API = "http://127.0.0.1:9/api"
        S.sensors_iteration(now=1800.0)  # fora do ar: a volta seguinte vê
        self.assertEqual(len(ha.requests_of("/states/sensor.economia_melhor_loja", "POST")), n)

    def test_sem_nada_mandado_ou_sem_home_assistant_nao_pergunta(self):
        S, ha = self.S, self.ha
        self.config(lista=ITEM_LIST)
        S.sensors_iteration(now=1000.0)
        S.ha_token = lambda: None
        S.sensors_iteration(now=2000.0)
        self.assertFalse([p for p in ha.requests_of("/states/sensor.economia_melhor_loja")])

    def test_desligar_esquece_os_mandados(self):
        S = self.S
        self.config(lista=ITEM_LIST, sensores=True)
        S.publishes_usage_sensor()
        self.assertTrue(S.sent_sensors())
        self.config(lista=ITEM_LIST, sensores=False)
        S.publishes_usage_sensor()
        self.assertEqual(S.sent_sensors(), [])


if __name__ == "__main__":
    unittest.main()
