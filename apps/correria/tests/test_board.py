"""O Quadro da Tela cheia (quadro.py): as listas de sensores do Home Assistant que se alternam no painel. As duas prontas (a energia de agora e por
cômodo) e as da pessoa; as rotas da tela e as ferramentas da IA. Sensores inventados."""
import json
import os
import unittest
import unittest.mock

from tests.test_rounds import Base, S
from tests.test_server import request_url
from tests.base import BOARD as Q, screen_source

W = {"device_class": "power", "unit_of_measurement": "W"}
STATES = [
    {"entity_id": "sensor.geladeira", "state": "92", "attributes": dict(W, friendly_name="Geladeira")},
    {"entity_id": "sensor.chuveiro", "state": "1.2", "attributes": {"friendly_name": "Chuveiro", "device_class": "power", "unit_of_measurement": "kW"}},
    {"entity_id": "sensor.tomada", "state": "0", "attributes": dict(W, friendly_name="Tomada")},
    {"entity_id": "sensor.caido", "state": "unavailable", "attributes": dict(W, friendly_name="Caído")},
    {"entity_id": "sensor.clientes", "state": "12", "attributes": {"friendly_name": "Total de clientes"}},
    {"entity_id": "sensor.cpu", "state": "20.0", "attributes": {"friendly_name": "Uso do CPU", "unit_of_measurement": "%"}},
    {"entity_id": "sensor.temp", "state": "23.46", "attributes": {"friendly_name": "Temperatura da sala", "unit_of_measurement": "°C"}},
    {"entity_id": "binary_sensor.porta", "state": "off", "attributes": {"friendly_name": "Porta da frente"}},
    {"entity_id": "person.ana", "state": "home", "attributes": {"friendly_name": "Ana"}},
    "lixo",
]
AREAS = {"sensor.geladeira": "Cozinha", "sensor.chuveiro": "Banheiro", "sensor.temp": "Sala"}


class TestBoards172(unittest.TestCase):
    """Cinco da casa (Tocando agora, Ar-condicionado, Fechaduras e alarme, Sem resposta, Casa em dia) e cinco dos apps (Remédios de hoje, Tarefas
    atrasadas, Episódios, Combustível, Saldo e mês)."""
    MAP = {"media_player.tv_sala": "Sala", "light.x": "Cozinha"}

    def L(self, t, states=(), apps=None):
        return Q.model_rows(t, list(states), self.MAP, apps)

    def test_os_novos_no_catalogo(self):
        new_ones = ("tocando", "ar", "seguranca", "sem_resposta", "casa_em_dia", "remedios", "atrasadas", "episodios", "combustivel", "saldo")
        self.assertTrue(all(t in Q.MODEL for t in new_ones))
        self.assertGreaterEqual(Q.MAX_LIST_COUNT, len(Q.BOARD_MODELS) + len(Q.READY_LIST), "cabem todos os prontos")
        self.assertTrue(all(Q.without_sensors(t) for t in new_ones))

    def test_tocando(self):
        e = [{"entity_id": "media_player.tv_sala", "state": "playing", "attributes": {"friendly_name": "TV da sala", "media_title": "Um filme", "app_name": "Streaming"}},
             {"entity_id": "media_player.caixa", "state": "idle", "attributes": {"friendly_name": "Caixa"}},
             {"entity_id": "media_player.velha", "state": "unavailable", "attributes": {}}]
        self.assertEqual(self.L("tocando", e), [{"nome": "Tocando", "valor": "1 de 2", "destaque": True}, {"nome": "TV da sala", "valor": "Um filme · Streaming", "tom": "tocando"}])
        self.assertEqual(self.L("tocando", e[1:])[0]["valor"], "nada agora")
        self.assertEqual(self.L("tocando", []), [], "sem tocadores, sem a página")

    def test_ar(self):
        e = [{"entity_id": "climate.quarto", "state": "cool", "attributes": {"friendly_name": "Ar do quarto", "temperature": 23, "current_temperature": 25.5}},
             {"entity_id": "climate.sala", "state": "off", "attributes": {"friendly_name": "Ar da sala"}}]
        self.assertEqual(self.L("ar", e), [{"nome": "Ligados", "valor": "1 de 2", "destaque": True}, {
            "nome": "Ar do quarto", "valor": "esfriando · 23° · agora 25,5°",
            "cartao": {"ic": "frio", "titulo": "esfriando", "grande": "23°", "pequeno": "agora 25,5°"}}])
        self.assertEqual(self.L("ar", e[1:])[0]["valor"], "todos desligados")
        self.assertEqual(self.L("ar", []), [])

    def test_seguranca(self):
        e = [{"entity_id": "alarm_control_panel.casa", "state": "armed_away", "attributes": {"friendly_name": "Alarme"}},
             {"entity_id": "lock.frente", "state": "locked", "attributes": {"friendly_name": "Porta da frente"}},
             {"entity_id": "lock.fundos", "state": "unlocked", "attributes": {"friendly_name": "Porta dos fundos"}}]
        L = self.L("seguranca", e)
        self.assertEqual([(x["nome"], x.get("destaque", False)) for x in L], [("Alarme", True), ("Fechaduras", False), ("Porta dos fundos", False), ("Porta da frente", False)],
                         "o alarme em destaque; a destrancada antes")
        self.assertEqual(L[1]["valor"], "1 destrancada")
        self.assertEqual(self.L("seguranca", e[1:2])[0], {"nome": "Fechaduras", "valor": "todas trancadas", "destaque": True}, "sem alarme, as fechaduras em destaque")
        self.assertEqual(self.L("seguranca", []), [])

    def test_sem_resposta(self):
        e = [{"entity_id": "light.x", "state": "unavailable", "attributes": {"friendly_name": "Luz da cozinha"}},
             {"entity_id": "button.reiniciar", "state": "unavailable", "attributes": {}},
             {"entity_id": "sensor.ok", "state": "3", "attributes": {}}]
        self.assertEqual(self.L("sem_resposta", e), [{"nome": "Sem resposta", "valor": "1", "destaque": True}, {"nome": "Luz da cozinha", "valor": "Cozinha", "tom": "atrasado"}])
        self.assertEqual(self.L("sem_resposta", e[2:])[0]["valor"], "tudo respondendo")

    def test_casa_em_dia(self):
        import datetime
        e = [{"entity_id": "update.core", "state": "on", "attributes": {"title": "Home Assistant Core", "latest_version": "2026.12.0"}},
             {"entity_id": "update.app", "state": "off", "attributes": {}},
             {"entity_id": "automation.a", "state": "off", "attributes": {}},
             {"entity_id": "sensor.backup_last_successful_automatic_backup", "state": "2026-11-27T03:00:00+00:00", "attributes": {}}]
        now = datetime.datetime(2026, 11, 29, 12, tzinfo=datetime.timezone.utc)
        self.assertEqual(Q._home_up_to_date(e, now), [{"nome": "Atualizações", "valor": "1", "destaque": True}, {"nome": "Home Assistant Core", "valor": "2026.12.0"},
                                                     {"nome": "Automações desligadas", "valor": "1"}, {"nome": "Último backup", "valor": "há 2 dias"}])
        self.assertEqual(self.L("casa_em_dia", [])[:2], [{"nome": "Atualizações", "valor": "em dia", "destaque": True}, {"nome": "Automações desligadas", "valor": "nenhuma"}])

    def test_partes_do_agora_dos_apps(self):
        apps = {"cronologia": {"linhas": [{"texto": "Lecitina", "detalhe": "8:00", "tom": "atrasado", "tipo": "remedio"}, {"texto": "Regar", "tipo": "rotina"}], "total": 2},
                "resolvia": {"linhas": [{"texto": "Trocar o filtro", "detalhe": "há 2 dias", "tom": "atrasado"}, {"texto": "Regar", "detalhe": "hoje", "tom": "hoje"}], "total": 2},
                "odisseia": {"linhas": [{"texto": "Série X", "detalhe": "T2E3", "tipo": "serie"}, {"texto": "Jogo Y", "tipo": "jogo"}], "total": 2}}
        # O tipo da linha vira o ícone do cartão
        self.assertEqual(self.L("remedios", apps=apps), [{"nome": "Lecitina", "valor": "8:00", "tom": "atrasado", "cartao": {"ic": "remedio"}}])
        self.assertEqual(self.L("atrasadas", apps=apps), [{"nome": "Trocar o filtro", "valor": "há 2 dias", "tom": "atrasado"}])
        self.assertEqual(self.L("episodios", apps=apps), [{"nome": "Série X", "valor": "T2E3", "cartao": {"ic": "serie"}}])
        self.assertEqual(self.L("remedios", apps={"cronologia": {"linhas": [{"texto": "Regar", "tipo": "rotina"}], "total": 1}}), [{"nome": "Nenhum remédio agora", "valor": "", "nada": True}])
        self.assertEqual(self.L("remedios", apps={}), [], "o app fora: sem a página")

    def test_combustivel(self):
        txt = ("Preços dos postos em Cidade Exemplo pela pesquisa semanal da ANP (nem todo posto entra toda semana):\n"
               "Gasolina: média R$ 6,190 em 12 postos (coleta de 20/11). Os mais baratos:\n- R$ 5,990: Posto A (Rua A)\n- R$ 6,050: Posto B\n"
               "Etanol: média R$ 4,390 em 1 posto (coleta de 20/11). Os mais baratos:\n- R$ 4,390: Posto C")
        self.assertEqual(self.L("combustivel", apps={"economia:combustivel": txt}),
                         [{"nome": "Gasolina", "valor": "R$ 6,190 · menor R$ 5,990"}, {"nome": "Etanol", "valor": "R$ 4,390 · menor R$ 4,390"}])
        self.assertEqual(self.L("combustivel", apps={"economia:combustivel": "Estou buscando os preços dos postos na ANP (o arquivo é grande)."}),
                         [{"nome": "Buscando os preços na ANP", "valor": "", "nada": True}])
        self.assertEqual(self.L("combustivel", apps={}), [])

    def test_saldo(self):
        res = "Hoje é sábado.\nCaixa: saldo de hoje R$ 3.240,50. Neste mês: entrou R$ 8.000,00, saiu R$ 4.759,50, a receber R$ 0,00, a pagar R$ 1.200,00. Atrasado: R$ 90,00."
        prev = "Previsão de gastos de novembro de 2026: R$ 6.300,00.\n- Até hoje (dia 29): R$ 4.759,50"
        L = self.L("saldo", apps={"gerencia:resumo": res, "gerencia:previsao_mes": prev})
        self.assertEqual([(x["nome"], x["valor"]) for x in L], [("Saldo de hoje", "R$ 3.240,50"), ("Entrou no mês", "R$ 8.000,00"), ("Saiu no mês", "R$ 4.759,50"),
                                                               ("A receber", "R$ 0,00"), ("A pagar", "R$ 1.200,00"), ("Atrasado", "R$ 90,00"), ("Gastos previstos no mês", "R$ 6.300,00")])
        self.assertNotIn("Atrasado", [x["nome"] for x in self.L("saldo", apps={"gerencia:resumo": res.replace("R$ 90,00", "R$ 0,00")})], "nada atrasado: sem a linha")
        self.assertEqual(self.L("saldo", apps={}), [])


class TestStyle173(unittest.TestCase):
    """Cada lista com o estilo (linhas ou cartoes) e as colunas; o Ar-condicionado começa em cartões; só fica guardado o que é diferente do de
    início."""
    AIR = [{"entity_id": "climate.q", "state": "dry", "attributes": {"friendly_name": "Ar do quarto", "temperature": 23}}]

    def test_de_inicio_e_guardado(self):
        q = Q.clear({"listas": [{"id": "ar", "pronta": "ar"}, {"id": "luzes", "pronta": "luzes"}, {"id": "tempo", "pronta": "tempo", "estilo": "cartoes"}]})
        air, lights, duration = (next(l for l in q["listas"] if l["id"] == i) for i in ("ar", "luzes", "tempo"))
        # Os prontos começam no desenho próprio; o do Ar-condicionado são os cartões, em 2 colunas
        self.assertEqual((Q.style_of(air), Q.style_of(lights)), (("proprio", 2), ("proprio", 1)))
        self.assertNotIn("estilo", air, "o de início não fica guardado")
        self.assertNotIn("estilo", duration, "o Tempo tem o desenho dele")
        q = Q.clear({"listas": [{"id": "ar", "pronta": "ar", "estilo": "linhas"}, {"id": "luzes", "pronta": "luzes", "estilo": "cartoes", "colunas": 3}]})
        self.assertEqual([(l.get("estilo"), l.get("colunas")) for l in q["listas"][:2]], [("linhas", None), ("cartoes", 3)])
        with self.assertRaises(ValueError):
            Q.check({"listas": [{"id": "ar", "pronta": "ar", "estilo": "animado"}]})
        with self.assertRaises(ValueError):
            Q.check({"listas": [{"id": "ar", "pronta": "ar", "colunas": 4}]})

    def test_a_pagina_leva_o_estilo(self):
        pgs = Q.board_pages({"listas": [{"id": "ar", "pronta": "ar"}, {"id": "luzes", "pronta": "luzes", "colunas": 2}]}, self.AIR + [
            {"entity_id": "light.a", "state": "on", "attributes": {"friendly_name": "Luz"}}])
        air, lights = (next(p for p in pgs if p["id"] == i) for i in ("ar", "luzes"))
        self.assertEqual((air.get("estilo"), air.get("vis"), air.get("colunas")), ("proprio", "cartoes", 2))
        self.assertEqual(air["linhas"][1]["cartao"], {"ic": "seco", "titulo": "secando", "grande": "23°"})
        self.assertEqual((lights.get("estilo"), lights.get("vis"), lights.get("colunas")), ("proprio", "estado", None), "1.97.0: o desenho próprio decide as colunas")
        pgs = Q.board_pages({"listas": [{"id": "luzes", "pronta": "luzes", "estilo": "linhas", "colunas": 2}]}, [
            {"entity_id": "light.a", "state": "on", "attributes": {"friendly_name": "Luz"}}])
        lights = next(p for p in pgs if p["id"] == "luzes")
        self.assertEqual((lights.get("estilo"), lights.get("colunas")), (None, 2), "linhas: o estilo não vai; as colunas, sim")

    def test_1_91_1_cartoes_numa_coluna_levam_o_1(self):
        # Sem as colunas, a tela desenha os cartões em duas
        pgs = Q.board_pages({"listas": [{"id": "ar", "pronta": "ar", "colunas": 1}]}, self.AIR)
        air = next(p for p in pgs if p["id"] == "ar")
        self.assertEqual((air.get("estilo"), air.get("vis"), air.get("colunas")), ("proprio", "cartoes", 1))
        pgs = Q.board_pages({"listas": [{"id": "ar", "pronta": "ar", "estilo": "cartoes", "colunas": 1}]}, self.AIR)
        air = next(p for p in pgs if p["id"] == "ar")
        self.assertEqual((air.get("estilo"), air.get("colunas")), ("cartoes", 1))
        one = Q._shape({"id": "luzes", "pronta": "luzes", "estilo": "linhas", "colunas": 1})
        self.assertNotIn("colunas", one, "linhas numa coluna: o de sempre")

    def test_mudar_pela_ia(self):
        q, txt = Q.do_change({"listas": [{"id": "luzes", "pronta": "luzes"}]}, {"lista": "Luzes acesas", "estilo": "cartoes", "colunas": 3}, [])
        self.assertEqual(Q.style_of(q["listas"][0]), ("cartoes", 3))
        self.assertIn("em cartões, 3 colunas", txt)
        with self.assertRaises(ValueError):
            Q.do_change(q, {"lista": "Tempo", "estilo": "cartoes"}, [])


class TestExtras172(unittest.TestCase):
    """O servidor pede a ferramenta do Combustível e do Saldo e mês só dos apps ligados, uma vez, e guarda."""
    def test_busca_uma_vez_e_guarda(self):
        calls = []
        stale = (S.APPS.item_list, S.APPS.use, S.TOKEN, dict(S._extras_cache))
        S.APPS.item_list = lambda: [{"app": "economia", "nome": "EconomIA"}]
        S.APPS.use = lambda a, name, args, person, client, timeout=0, maximum=0: calls.append(name) or f"texto do {name}"
        S.TOKEN = "x"
        S._extras_cache.clear()
        try:
            self.assertEqual(S.extras_board(["combustivel", "saldo"]), {"economia:combustivel": "texto do combustivel"}, "o GerencIA não está ligado")
            self.assertEqual(S.extras_board(["combustivel"]), {"economia:combustivel": "texto do combustivel"})
            self.assertEqual(calls, ["combustivel"], "guardado: não pede de novo")
        finally:
            S.APPS.item_list, S.APPS.use, S.TOKEN = stale[:3]
            S._extras_cache.clear()
            S._extras_cache.update(stale[3])

    def test_1_79_o_guardado_com_nome_e_a_energia_do_mes(self):
        """A agenda de amanhã fica guardada à parte da dos aniversários (a mesma ferramenta, outros argumentos); a Energia do mês vem das
        estatísticas do Home Assistant, com os reais pelo preço do kWh do GerencIA."""
        import unittest.mock as mock
        calls = []
        stale = (S.APPS.item_list, S.APPS.use, S.TOKEN, dict(S._extras_cache), dict(S._energy_month_cache))
        S.APPS.item_list = lambda: [{"app": "cronologia", "nome": "CronologIA"}, {"app": "gerencia", "nome": "GerencIA", "kwh_preco": 0.95}]
        S.APPS.use = lambda a, name, args, person, client, timeout=0, maximum=0: calls.append((name, args.get("de"))) or f"{name} {args.get('de') or args.get('busca')}"
        S.TOKEN = "x"
        S._extras_cache.clear()
        S._energy_month_cache.update(t=0.0, v=None)
        try:
            r = S.extras_board(["aniversarios", "amanha"])
            self.assertEqual(r, {"cronologia:agenda": "agenda aniversario", "cronologia:agenda_amanha": "agenda amanha"})
            est = [{"entity_id": "sensor.casa_kwh", "state": "1", "attributes": {"device_class": "energy", "state_class": "total_increasing", "friendly_name": "Casa toda"}},
                   {"entity_id": "sensor.parado", "state": "1", "attributes": {"device_class": "energy", "state_class": "total_increasing"}},
                   {"entity_id": "sensor.tv", "state": "1", "attributes": {"device_class": "power"}}]
            with mock.patch.object(S.ws_ha, "ask", return_value={"sensor.casa_kwh": [{"change": 200.0}, {"change": 12.4}], "sensor.parado": [{"change": 0}]}) as ws:
                d = S.energy_board_month(est)
                self.assertEqual(d, [{"nome": "Casa toda", "mes": 212.4, "un": "kWh", "reais": 201.78}])
                cmd = ws.call_args[0][2]
                self.assertEqual((cmd["type"], cmd["period"], cmd["statistic_ids"], cmd["types"]),
                                 ("recorder/statistics_during_period", "month", ["sensor.casa_kwh", "sensor.parado"], ["change"]))
                S.energy_board_month(est)
                self.assertEqual(ws.call_count, 1, "guardado")
            S._energy_month_cache.update(t=0.0, v=None)
            with mock.patch.object(S.ws_ha, "ask", side_effect=OSError("fora")):
                self.assertEqual(S.energy_board_month(est), [], "o Home Assistant fora: nada")
        finally:
            S.APPS.item_list, S.APPS.use, S.TOKEN = stale[:3]
            S._extras_cache.clear()
            S._extras_cache.update(stale[3])
            S._energy_month_cache.clear()
            S._energy_month_cache.update(stale[4])


class TestReadyBoards(unittest.TestCase):
    """Os quadros prontos (MODELOS), da casa pelo Home Assistant e dos apps pela ferramenta agora de cada um. Tudo inventado."""
    HOME = [
        {"entity_id": "sensor.sala_temp", "state": "23.4", "attributes": {"device_class": "temperature", "unit_of_measurement": "°C", "friendly_name": "Sala"}},
        {"entity_id": "sensor.sala_temp2", "state": "24.6", "attributes": {"unit_of_measurement": "°C", "friendly_name": "Termostato"}},
        {"entity_id": "sensor.sala_umid", "state": "61", "attributes": {"device_class": "humidity", "unit_of_measurement": "%", "friendly_name": "Umidade"}},
        {"entity_id": "sensor.roteador_cpu_temp", "state": "71", "attributes": {"device_class": "temperature", "unit_of_measurement": "°C", "friendly_name": "Roteador CPU"}},
        {"entity_id": "sensor.quarto_temp", "state": "21", "attributes": {"device_class": "temperature", "unit_of_measurement": "°C"}},
        {"entity_id": "sensor.sem_area_temp", "state": "30", "attributes": {"device_class": "temperature", "unit_of_measurement": "°C"}},
        {"entity_id": "light.sala", "state": "on", "attributes": {"friendly_name": "Luz da sala"}},
        {"entity_id": "light.quarto", "state": "off", "attributes": {"friendly_name": "Luz do quarto"}},
        {"entity_id": "light.todas", "state": "on", "attributes": {"friendly_name": "Todas", "entity_id": ["light.sala", "light.quarto"]}},
        {"entity_id": "binary_sensor.porta", "state": "on", "attributes": {"device_class": "door", "friendly_name": "Porta da frente"}},
        {"entity_id": "binary_sensor.janela", "state": "off", "attributes": {"device_class": "window", "friendly_name": "Janela"}},
        {"entity_id": "lock.fundos", "state": "unlocked", "attributes": {"friendly_name": "Fechadura dos fundos"}},
        {"entity_id": "sensor.controle_bat", "state": "12", "attributes": {"device_class": "battery", "unit_of_measurement": "%", "friendly_name": "Controle"}},
        {"entity_id": "sensor.sensor_bat", "state": "80", "attributes": {"device_class": "battery", "unit_of_measurement": "%", "friendly_name": "Sensor"}},
        {"entity_id": "binary_sensor.fumaca_bat", "state": "on", "attributes": {"device_class": "battery", "friendly_name": "Detector de fumaça"}},
    ]
    MAP = {"sensor.sala_temp": "Sala", "sensor.sala_temp2": "Sala", "sensor.sala_umid": "Sala", "sensor.roteador_cpu_temp": "Escritório",
            "sensor.quarto_temp": "Quarto", "light.sala": "Sala", "binary_sensor.porta": "Entrada"}

    def test_casa(self):
        L = lambda t: Q.model_rows(t, self.HOME, self.MAP)  # noqa: E731
        # Cada parte com o tipo dela (o ícone na tela) 1.73.0: e o cartão (a temperatura grande, a umidade embaixo)
        self.assertEqual(L("clima"), [
            {"nome": "Quarto", "valor": "21 °C", "partes": [{"ic": "temperatura", "texto": "21 °C"}], "cartao": {"ic": "temperatura", "grande": "21°"}},
            {"nome": "Sala", "valor": "24 °C · 61%", "partes": [{"ic": "temperatura", "texto": "24 °C"}, {"ic": "umidade", "texto": "61%"}],
             "cartao": {"ic": "temperatura", "grande": "24°", "pequeno": "umidade 61%"}}],
            "a média do cômodo; sem o do processador e sem o que não tem cômodo")
        self.assertEqual(L("luzes"), [{"nome": "Acesas", "valor": "1 de 2", "destaque": True}, {"nome": "Luz da sala", "valor": "Sala"}], "sem o grupo de luzes")
        self.assertEqual(L("aberturas"), [{"nome": "Abertas agora", "valor": "2", "destaque": True},
                                          {"nome": "Porta da frente", "valor": "Entrada · aberta"}, {"nome": "Fechadura dos fundos", "valor": "destrancada"}])
        self.assertEqual(L("baterias"), [{"nome": "Fracas", "valor": "2", "destaque": True},
                                         {"nome": "Detector de fumaça", "valor": "fraca", "cartao": {"ic": "bateria", "grande": "fraca"}, "tom": "atrasado"},
                                         {"nome": "Controle", "valor": "12%", "cartao": {"ic": "bateria", "grande": "12%"}, "tom": "atrasado", "n": 12.0, "de": 100}])
        self.assertEqual(Q.model_rows("luzes", [], {}), [], "sem nenhuma luz, sem o quadro")
        closed = [dict(s, state="off") if s["entity_id"] == "binary_sensor.porta" else dict(s, state="locked") if s["entity_id"] == "lock.fundos" else s for s in self.HOME]
        self.assertEqual(Q.model_rows("aberturas", closed, {}), [{"nome": "Abertas agora", "valor": "tudo fechado", "destaque": True}])

    def test_apps(self):
        apps = {"resolvia": {"linhas": [{"texto": "Trocar o filtro", "detalhe": "atrasada", "tom": "atrasado"}], "total": 1},
                "gerencia": {"linhas": [], "total": 0},
                "economia": {"linhas": [{"texto": f"Item {i}"} for i in range(8)], "total": 11}}
        self.assertEqual(Q.model_rows("tarefas", [], {}, apps), [{"nome": "Trocar o filtro", "valor": "atrasada", "tom": "atrasado"}])
        self.assertEqual(Q.model_rows("contas", [], {}, apps), [{"nome": "Tudo em dia", "valor": "", "nada": True}])
        purchases = Q.model_rows("compras", [], {}, apps)
        self.assertEqual((len(purchases), purchases[-1]["nome"]), (8, "E mais 4"))
        self.assertEqual(Q.model_rows("agenda", [], {}, apps), [], "o app fora: sem o quadro")

    def test_o_que_vem_depois_da_oitava_linha(self):
        """O CorrerIA guardava só as 8 primeiras linhas de cada app, e com 8 rotinas na frente
        as Manutenções diziam «Nenhuma manutenção para agora» com uma vencida logo abaixo."""
        rows = [{"texto": f"Rotina {i}", "detalhe": "atrasada", "tom": "atrasado", "tipo": "rotina"} for i in range(11)]
        rows.append({"texto": "Limpar o ar-condicionado", "detalhe": "vencida há 4 dias", "tom": "atrasado", "tipo": "manutencao"})
        apps = {"cronologia": S.clear_now({"linhas": rows, "total": 12})}
        self.assertEqual([(l["nome"], l["valor"]) for l in Q.model_rows("manutencoes", [], {}, apps)], [("Limpar o ar-condicionado", "vencida há 4 dias")])
        attention = Q._attention(apps)
        self.assertEqual((attention[0]["valor"], len(attention), attention[-1]["nome"]), ("12 atrasados", 8, "E mais 6"))
        self.assertEqual(Q.model_rows("atrasadas", [], {}, {"resolvia": apps["cronologia"]})[-1]["nome"], "E mais 5", "8 de 12, e o quadro diz quantas faltam")
        self.assertEqual([len(S.clear_now({"linhas": rows * n, "total": 12 * n})["linhas"]) for n in (10, 30)], [120, 300], "40 de cada tipo cabem")

    def test_um_app_de_antes_so_manda_8_linhas(self):
        """Sem todas as linhas na mão, o quadro não diz que não há nenhuma nem que o total é aquele."""
        def before(app, hue, total, kind="rotina", **more):
            v = {"linhas": [{"texto": f"Item {i}", "tom": hue, "tipo": kind} for i in range(8)] + more.pop("depois", []), "total": total, **more}
            return {app: dict(S.clear_now(v), nome={"cronologia": "CronologIA", "resolvia": "ResolvIA", "inventario": "InventarIA"}[app])}
        self.assertEqual(Q.model_rows("manutencoes", [], {}, before("cronologia", "hoje", 25)), [Q._nothing("São muitos itens: veja no CronologIA")])
        self.assertEqual(Q.model_rows("manutencoes", [], {}, before("cronologia", "hoje", 8)), [Q._nothing("Nenhuma manutenção para agora")], "vieram todas")
        # e com alguma entre as 8, diz que pode haver outra
        clear = {"texto": "Limpar o ar-condicionado", "tom": "hoje", "tipo": "manutencao"}
        self.assertEqual([l["nome"] for l in Q.model_rows("manutencoes", [], {}, before("cronologia", "hoje", 13, depois=[clear]))],
                         ["Limpar o ar-condicionado", "Pode haver mais: veja no CronologIA"])
        self.assertEqual([l["nome"] for l in Q.model_rows("manutencoes", [], {}, before("cronologia", "hoje", 9, depois=[clear]))], ["Limpar o ar-condicionado"])
        # as atrasadas vêm na frente: sem nenhuma entre as 8, não há nenhuma
        self.assertEqual(Q.model_rows("atrasadas", [], {}, before("resolvia", "hoje", 13)), [Q._nothing("Nenhuma atrasada")])
        self.assertEqual(Q._attention(before("cronologia", "hoje", 25)), [Q._nothing("Tudo em dia agora")])
        self.assertEqual(Q._attention(before("cronologia", "atrasado", 25))[0]["valor"], "pelo menos 8 atrasados")
        self.assertEqual(Q._attention(before("cronologia", "atrasado", 8))[0]["valor"], "8 atrasados")
        # as notas por lançar e as novidades do InventarIA não são garantias que faltaram
        note = [{"texto": "Mercado Exemplo", "tipo": "nota"}]
        notes_only = before("inventario", "", 28, "consumivel", depois=note, notas_por_lancar=20)
        self.assertEqual(Q.model_rows("garantias", [], {}, notes_only), [Q._nothing("Nenhuma garantia vencendo")])
        self.assertEqual(Q.model_rows("garantias", [], {}, before("inventario", "", 30, "consumivel", depois=note, notas_por_lancar=20)),
                         [Q._nothing("São muitos itens: veja no InventarIA")])
        self.assertEqual(Q._attention(before("inventario", "atrasado", 30, "consumivel", depois=note, notas_por_lancar=20))[0]["valor"], "pelo menos 8 atrasados")

    def test_o_app_que_nao_respondeu_no_atencao_agora(self):
        """Com o GerencIA fechado, o Atenção agora dizia «Tudo em dia agora» ou um total sem ele."""
        up_to_date, is_muted = {"resolvia": {"linhas": [], "total": 0}}, {"correria:mudos": {"gerencia": "GerencIA", "economia": "EconomIA"}}
        self.assertEqual(Q._attention({**up_to_date, **is_muted}), [Q._nothing("O GerencIA não respondeu agora")], "o EconomIA não entra no Atenção agora")
        self.assertEqual(Q._attention({**up_to_date, "correria:mudos": {"economia": "EconomIA"}}), [Q._nothing("Tudo em dia agora")])
        self.assertEqual(Q._attention({"correria:mudos": {"gerencia": "GerencIA", "cronologia": "CronologIA"}}),
                         [Q._nothing("CronologIA e GerencIA não responderam agora")], "nenhum respondeu: o quadro não some calado")
        many_list = {"resolvia": {"linhas": [{"texto": f"Tarefa {i}", "tom": "atrasado"} for i in range(9)], "total": 9}}
        rows = Q._attention({**many_list, **is_muted})
        self.assertEqual([l["nome"] for l in rows], ["Pedem atenção agora", "O GerencIA não respondeu agora", *(f"Tarefa {i}" for i in range(5)), "E mais 4"])
        q = Q.clear({"ligado": True, "listas": [{"id": t, "pronta": t, "ligada": True} for t in ("atencao", "contas", "tarefas", "agenda")]})
        text = Q.text(q, [], {}, apps={**up_to_date, **is_muted})
        self.assertIn("- Atenção agora (quadro pronto): O GerencIA não respondeu agora\n", text)
        self.assertIn("- Contas (quadro pronto): O GerencIA não respondeu agora\n", text, "a IA lia «nada para mostrar agora»")
        self.assertIn("- Tarefas (quadro pronto): Tudo em dia\n", text)
        self.assertIn("- Agenda de hoje (quadro pronto): nada para mostrar agora\n", text, "o CronologIA não está ligado")

    def test_consumiveis_e_garantias_so_com_os_dois(self):
        """O agora do InventarIA 1.215.0 traz também os recalls, as notas por lançar e as novidades para ler: o quadro Consumíveis e garantias mostra
        e conta só o que o nome dele diz, e cada linha tem o ícone do tipo."""
        def inv(n_cons, notes_list=0, new_list=0):
            rows = ([{"texto": "Aspirador", "detalhe": "Recall da bateria", "tom": "atrasado", "tipo": "recall"}] if new_list else [])
            rows += [{"texto": f"Consumível {i}", "detalhe": "acaba amanhã", "tipo": "garantia" if i == 1 else "consumivel"} for i in range(min(8, n_cons))]
            rows += [{"texto": "Mercado Exemplo", "detalhe": "nota por lançar", "tipo": "nota"}] * min(4, notes_list)
            rows += [{"texto": "Televisão", "detalhe": "novidade: som novo", "tipo": "novidade"}] * max(0, min(4, new_list) - 1)
            v = {"linhas": rows, "total": n_cons + notes_list + new_list, **({"notas_por_lancar": notes_list} if notes_list else {}), **({"novidades_para_ler": new_list} if new_list else {})}
            return {"inventario": S.clear_now(v)}
        three_items = Q.model_rows("estoque", [], {}, inv(3, 2, 3))
        self.assertEqual([(l["nome"], l["cartao"]["ic"]) for l in three_items], [("Consumível 0", "consumivel"), ("Consumível 1", "garantia"), ("Consumível 2", "consumivel")])
        self.assertEqual(Q.model_rows("estoque", [], {}, inv(0, 2, 3)), [{"nome": "Tudo em dia", "valor": "", "nada": True}], "nem acabando, nem vencendo")
        many = Q.model_rows("estoque", [], {}, inv(20))
        self.assertEqual((len(many), many[-1]["nome"]), (8, "E mais 13"), "as primeiras 7, e o resto na conta")
        # com as outras linhas junto (o recall na frente tira o lugar da oitava), a conta não inclui as notas nem as novidades
        together_list = Q.model_rows("estoque", [], {}, inv(20, 2, 3))
        self.assertEqual((len(together_list), together_list[-1]["nome"], together_list[-2]["nome"]), (8, "E mais 13", "Consumível 6"))
        self.assertEqual(S.clear_now({"linhas": [], "total": 5, "notas_por_lancar": True, "novidades_para_ler": -1}), {"linhas": [], "total": 5})
        self.assertEqual(S.clear_now({"linhas": [], "total": 5, "notas_por_lancar": 2, "novidades_para_ler": 3}),
                         {"linhas": [], "total": 5, "outros": 5, "por_fazer": {"notas": {"n": 2}, "novidades": {"n": 3}}})  # E cada um deles
        # o Atenção agora leva o recall, com o ícone dele
        self.assertEqual([(l["nome"], (l.get("cartao") or {}).get("ic")) for l in Q._attention(inv(2, 0, 1))][1:], [("Aspirador", "recall")])

    def test_adicionar_apagar_e_a_ia(self):
        q = Q.clear({"listas": [{"id": "x", "pronta": "luzes", "nome": "qualquer", "sensores": ["sensor.a"]}, {"id": "luzes", "pronta": "luzes"}]})
        l = [x for x in q["listas"] if x.get("pronta") == "luzes"]
        self.assertEqual((len(l), l[0]["nome"], l[0]["sensores"]), (1, "Luzes acesas", []), "uma vez só, com o nome do catálogo e sem sensores")
        self.assertEqual([x for x in Q.clear(None)["listas"] if x.get("pronta") in Q.MODEL], [], "de início, nenhum (o básico)")
        q, txt = Q.do_change(None, {"lista": "Clima da casa", "bloco": "meio"}, self.HOME)
        self.assertIn("«Clima da casa» adicionado", txt)
        self.assertEqual([(x["id"], x["bloco"]) for x in q["listas"] if x.get("pronta") == "clima"], [("clima", "meio_baixo")])
        with self.assertRaises(ValueError):
            Q.do_change(q, {"lista": "Clima da casa", "sensores": ["sensor.sala_temp"]}, self.HOME)
        q, _ = Q.do_change(q, {"lista": "Clima da casa", "apagar": True}, self.HOME)
        self.assertNotIn("clima", [x["id"] for x in q["listas"]], "o quadro pronto se apaga")
        with self.assertRaises(ValueError):
            Q.do_change(q, {"lista": "Tempo", "apagar": True}, self.HOME)
        Q.check(dict(q, listas=q["listas"] + [{"id": "tarefas", "pronta": "tarefas", "sensores": []}]))
        pgs = Q.board_pages(dict(q, listas=q["listas"] + [{"id": "luzes", "pronta": "luzes"}]), self.HOME, self.MAP)
        self.assertIn({"id": "luzes", "titulo": "Luzes acesas", "bloco": "esq_baixo", "linhas": Q.model_rows("luzes", self.HOME, self.MAP),
                       "estilo": "proprio", "vis": "estado", "ic": "luz"}, pgs)
        t = Q.text(q, self.HOME, self.MAP, enabled_apps={"resolvia"})
        self.assertIn("Quadros prontos para adicionar", t)
        self.assertIn("Tarefas (", t)
        self.assertNotIn("Contas (", t, "só os apps ligados")


class TestBoard(unittest.TestCase):
    def test_de_inicio_as_quatro_prontas(self):
        q = Q.clear(None)
        # Os nove blocos, cada um com o seu tempo, e o que era fixo na CronologIA também é pronta, no lugar de hoje
        self.assertEqual((q["ligado"], q["trocas"], [(l["id"], l["nome"], l["bloco"], l["ligada"]) for l in q["listas"]]),
                         (True, {b: 60 for b in Q.BLOCKS}, [("tempo", "Tempo", "esq_baixo", True), ("energia", "Energia agora", "esq_baixo", True), ("comodos", "Energia por cômodo", "esq_baixo", True),
                                                            ("placar", "Placar", "meio_baixo", True), ("aseguir", "A seguir", "esq_cima", True), ("depois", "Depois", "esq_meio", True),
                                                            ("tarefasdia", "Tarefas do dia", "meio_cima", True), ("folha", "Folha do MemorIA", "dir_cima", True),
                                                            ("agora", "Acontecendo agora", "meio_meio", False)]))
        p = Q.board_pages(q, STATES, AREAS)
        self.assertEqual([(x["titulo"], x["bloco"]) for x in p], [("Energia agora", "esq_baixo"), ("Energia por cômodo", "esq_baixo"), ("Placar", "meio_baixo"), ("A seguir", "esq_cima"),
                                                                 ("Depois", "esq_meio"), ("Tarefas do dia", "meio_cima"), ("Folha do MemorIA", "dir_cima")])
        self.assertEqual(p[3], {"id": "aseguir", "titulo": "A seguir", "bloco": "esq_cima", "fixo": "aseguir"}, "a CronologIA desenha os dela")
        self.assertEqual(p[0]["linhas"], [{"nome": "Agora", "valor": "1,29 kW", "destaque": True}, {"nome": "Chuveiro", "valor": "1,20 kW", "n": 1200.0},
                                          {"nome": "Geladeira", "valor": "92 W", "n": 92.0}])
        self.assertEqual(p[1]["linhas"], [{"nome": "Banheiro", "valor": "1,20 kW", "n": 1200.0}, {"nome": "Cozinha", "valor": "92 W", "n": 92.0},
                                          {"nome": "Outros", "valor": "0 W", "n": 0}])
        self.assertEqual(p[2], {"id": "placar", "titulo": "Placar", "bloco": "meio_baixo", "placar": True}, "a CronologIA desenha o Placar")
        # A soma de tudo vai junto
        self.assertEqual(p[0]["energia"], {"total": 1292.0, "valor": "1,29 kW"})
        self.assertEqual(("energia" in p[1], "energia" in p[2]), (False, False), "1.55.2: a Energia por cômodo fica com as barras de antes")

    def test_sem_o_que_mostrar_a_lista_nao_vira_pagina(self):
        so = [e for e in STATES if isinstance(e, dict) and e["entity_id"] in ("sensor.cpu", "person.ana")]
        recurrings = ["placar", "aseguir", "depois", "tarefasdia", "folha"]  # a CronologIA diz se tem o que mostrar
        self.assertEqual([p["id"] for p in Q.board_pages(None, so, {})], recurrings, "sem sensor de potência, nenhuma das prontas da energia")
        self.assertEqual([p["id"] for p in Q.board_pages(None, STATES, {})], ["energia"] + recurrings, "sem áreas, só o total")
        self.assertEqual(Q.board_pages({"ligado": False}, STATES, AREAS), [], "desligado")

    def test_a_lista_da_pessoa(self):
        q = Q.check({"segundos": 30, "listas": [{"id": "energia", "pronta": "energia", "ligada": False},
                                                    {"id": "q1", "nome": "  Rede  ", "sensores": ["sensor.clientes", {"id": "sensor.cpu", "nome": "CPU"}, "sensor.temp", "binary_sensor.porta", "sensor.caido", "sensor.sumiu"]}]})
        self.assertEqual((q["trocas"]["esq_baixo"], [l["id"] for l in q["listas"]]), (30, ["energia", "q1", "tempo", "comodos", "placar", "aseguir", "depois", "tarefasdia", "folha", "agora"]),
                         "as prontas que faltavam voltam; o segundos de antes é o bloco de baixo da esquerda")
        self.assertFalse(q["listas"][2]["ligada"], "1.52.0: o Tempo chega desligado num quadro que já existia")
        p = Q.board_pages(q, STATES, {})
        self.assertEqual([x["id"] for x in p], ["q1", "placar", "aseguir", "depois", "tarefasdia", "folha"])
        self.assertEqual(p[0]["linhas"], [
            {"nome": "Total de clientes", "valor": "12"}, {"nome": "CPU", "valor": "20%"}, {"nome": "Temperatura da sala", "valor": "23,5 °C"},
            {"nome": "Porta da frente", "valor": Q.state_txt(STATES[7])}, {"nome": "Caído", "valor": "sem resposta"}, {"nome": "sensor.sumiu", "valor": "não existe mais"}])

    def test_1_158_o_numero_e_a_palavra_de_cada_sensor(self):
        """O número pequeno não perde o valor (0,04 m³ saía «0 m³» e 0,35 kWh, «0,3 kWh»), o que é em reais sai como no resto do app («R$ 5,79/L»,
        «R$ 1.234,56»), e a porta e o tempo falam em português."""
        v = lambda st, unit="", i="sensor.x", **a: Q.value({"entity_id": i, "state": st, "attributes": {**({"unit_of_measurement": unit} if unit else {}), **a}})  # noqa: E731
        self.assertEqual([v("0.04", "m³"), v("0.35", "kWh"), v("0.5", "kWh"), v("0", "W"), v("0.0", "W"), v("0.00012", "m³"), v("-3.257", "°C")],
                         ["0,04 m³", "0,35 kWh", "0,5 kWh", "0 W", "0 W", "0,0001 m³", "-3,26 °C"])
        self.assertEqual([v("23.46", "°C"), v("20", "%"), v("20.5", "%"), v("100", "W"), v("9.999", "kWh"), v("7")], ["23,5 °C", "20%", "20,5%", "100 W", "10 kWh", "7"], "de 10 para cima, uma casa, como antes")
        self.assertEqual([v("5.79", "R$/L"), v("1234.56", "R$"), v("0.95", "BRL/kWh"), v("-12.5", "BRL")], ["R$ 5,79/L", "R$ 1.234,56", "R$ 0,95/kWh", "-R$ 12,50"])
        self.assertEqual([v("off", i="binary_sensor.p", device_class="door"), v("partlycloudy", i="weather.casa")], ["fechada", "parcialmente nublado"])

    def test_1_59_0_outro_tempo(self):
        """De 5 segundos a 60 minutos, não só os botões."""
        self.assertEqual(Q.check({"segundos": 45, "segundos_meio": 3600, "listas": []})["trocas"], dict({b: 60 for b in Q.BLOCKS}, esq_baixo=45, meio_baixo=3600))
        self.assertEqual((Q.clear({"segundos": 90})["trocas"]["esq_baixo"], Q.clear({"segundos": 4})["trocas"]["esq_baixo"]), (90, 60))
        self.assertEqual(Q.clear({"trocas": {"dir_meio": 20, "x": 30}, "segundos": 90})["trocas"], dict({b: 60 for b in Q.BLOCKS}, dir_meio=20, esq_baixo=90))
        self.assertEqual([Q.time_txt(v) for v in (45, 120, 90)], ["45 s", "2 min", "1 min 30 s"])
        self.assertIn("o bloco «Inferior esquerdo» troca a cada 1 min 30 s", Q.do_change({}, {"segundos": 90}, STATES)[1])
        q, t = Q.do_change({}, {"segundos": 20, "bloco": "dir_meio"}, STATES)  # O tempo de um bloco, sem a lista
        self.assertEqual((q["trocas"]["dir_meio"], t), (20, "Quadro: o bloco «Meio direito» troca a cada 20 s."))

    def test_o_que_nao_vale(self):
        for q, part in (("x", "formato"), ({"listas": "x"}, "listas"), ({"segundos": 4, "listas": []}, "de 5 segundos"), ({"segundos": True, "listas": []}, "de 5 segundos"),
                         ({"segundos": 3601, "listas": []}, "60 minutos"),
                         ({"listas": [{"nome": "", "sensores": ["sensor.a"]}]}, "nome"), ({"listas": [{"nome": "A", "sensores": []}]}, "pelo menos um"),
                         ({"listas": [{"nome": "A", "sensores": ["Sensor X"]}]}, "não é um sensor"), ({"listas": [1]}, "formato"),
                         ({"listas": [{"nome": "A", "sensores": [f"sensor.s{i}" for i in range(501)]}]}, "Até 500"),
                         ({"listas": [{"id": "a", "nome": "Rede", "sensores": ["sensor.a"]}, {"id": "b", "nome": "rede", "sensores": ["sensor.a"]}]}, "Já há"),
                         ({"listas": [{"nome": "A", "sensores": ["sensor.a"]}] * (Q.MAX_LIST_COUNT + 1)}, f"Até {Q.MAX_LIST_COUNT}")):
            with self.assertRaises(ValueError) as cm:
                Q.check(q)
            self.assertIn(part, str(cm.exception))
        # o limpar tira calado: id repetido, id de uma pronta numa lista comum, sensor repetido, nome vazio
        q = Q.clear({"segundos": 4, "listas": [{"id": "q1", "nome": "A", "sensores": ["sensor.a", "sensor.a", 5, "X"]}, {"id": "q1", "nome": "B"}, {"id": "energia", "nome": "C"},
                                                 {"id": "q2", "nome": " "}, {"id": "Q 3", "nome": "D"}, "x"]})
        self.assertEqual((q["trocas"]["esq_baixo"], [(l["id"], l["nome"], l["sensores"]) for l in q["listas"]]),
                         (60, [("q1", "A", [{"id": "sensor.a"}]), ("tempo", "Tempo", []), ("energia", "Energia agora", []), ("comodos", "Energia por cômodo", []), ("placar", "Placar", []),
                          ("aseguir", "A seguir", []), ("depois", "Depois", []), ("tarefasdia", "Tarefas do dia", []), ("folha", "Folha do MemorIA", []),
                          ("agora", "Acontecendo agora", [])]))

    def test_os_sensores_para_escolher(self):
        all_items = Q.sensor_list(STATES, "", AREAS)
        self.assertNotIn("person.ana", [s["id"] for s in all_items], "as pessoas ficam de fora")
        self.assertEqual(all_items[-1]["id"], "binary_sensor.porta", "os sensores primeiro")
        self.assertEqual([s["id"] for s in Q.sensor_list(STATES, "cozinha", AREAS)], ["sensor.geladeira"], "pela área")
        self.assertEqual(Q.sensor_list(STATES, "Uso do cpu", AREAS), [{"id": "sensor.cpu", "nome": "Uso do CPU", "valor": "20%", "area": ""}])
        self.assertEqual(len(Q.sensor_list(STATES, "", AREAS, limit=2)), 2)
        self.assertEqual(Q.sensor_list(STATES, "nada disso"), [])

    def test_mudar_pela_ia(self):
        q, t = Q.do_change(None, {"lista": "Rede", "sensores": ["Uso do CPU", "sensor.clientes", "sensor.cpu"]}, STATES)
        network = q["listas"][-1]
        self.assertEqual((network["nome"], [s["id"] for s in network["sensores"]], network["ligada"]), ("Rede", ["sensor.cpu", "sensor.clientes"], True))
        self.assertEqual(t, "Quadro: lista «Rede» criada; «Rede» com 2 sensores.")
        q, t = Q.do_change(q, {"lista": "rede", "novo_nome": "Internet", "ligada": False, "segundos": 15, "ligado": False}, STATES)
        self.assertEqual((q["ligado"], q["trocas"]["esq_baixo"], q["listas"][-1]["nome"], q["listas"][-1]["ligada"]), (False, 15, "Internet", False))
        self.assertIn("quadro desligado; o bloco «Inferior esquerdo» troca a cada 15 s; agora se chama «Internet»; «Internet» desligada", t)
        txt = Q.text(q, STATES, AREAS)
        self.assertIn("desligado; nove blocos (três colunas, cada uma com o de cima, o do meio e o de baixo)", txt)
        self.assertIn("Inferior esquerdo (esq_baixo, troca a cada 15 s):", txt)
        self.assertIn("No alto, no meio (meio_cima, troca a cada 1 min):\n- Tarefas do dia: o CronologIA desenha, só na Tela cheia", txt)
        self.assertIn("- Internet (desligada): Uso do CPU 20%; Total de clientes 12", txt)
        self.assertIn("- Energia agora (pronta, automática: todos os sensores de potência): Agora 1,29 kW", txt)
        self.assertIn("Embaixo, no meio (meio_baixo, troca a cada 1 min):\n- Placar: o Placar do CronologIA", txt)
        self.assertIn("a cada 2 min", Q.text({"segundos": 120}, [], {}))
        self.assertIn("nada para mostrar agora", Q.text(None, [], {}))
        q, t = Q.do_change(q, {"lista": "energia", "ligada": False}, STATES)
        self.assertFalse(next(l for l in q["listas"] if l["id"] == "energia")["ligada"])
        q, t = Q.do_change(q, {"lista": "Internet", "apagar": True}, STATES)
        self.assertEqual(([l["id"] for l in q["listas"] if l["id"] != "tempo"], t), (["energia", "comodos", "placar", "aseguir", "depois", "tarefasdia", "folha", "agora"], "Quadro: lista «Internet» apagada."))
        for args, part in (({}, "Nada a mudar"), ({"sensores": ["sensor.cpu"]}, "Falta a lista"), ({"lista": "Nova"}, "mande os sensores"),
                            ({"lista": "Nova", "apagar": True}, "Não há a lista"), ({"lista": "energia", "apagar": True}, "não se apaga"),
                            ({"lista": "energia", "sensores": ["sensor.cpu"]}, "Não achei"), ({"lista": "energia", "novo_nome": "X"}, "não muda de nome"),
                            ({"lista": "placar", "sensores": ["sensor.geladeira"]}, "não tem sensores"), ({"lista": "Internet2", "automatico": True}, "Não há a lista"),
                            ({"lista": "energia", "bloco": "cima"}, "esq_cima, esq_meio"), ({"bloco": "meio"}, "Falta a lista"),
                            ({"segundos_meio": 4}, "segundos_meio"),
                            ({"segundos": 4000}, "segundos"), ({"lista": "Nova", "sensores": ["sensor"]}, "Mais de um sensor"),
                            ({"lista": "Nova", "sensores": ["não existe"]}, "Não achei"), ({"lista": "Nova", "sensores": "x"}, "De 1 a 500")):
            with self.assertRaises(ValueError) as cm:
                Q.do_change(q, args, STATES)
            self.assertIn(part, str(cm.exception), args)
        full = Q.clear({"listas": [{"id": f"q{i}", "nome": f"L{i}", "sensores": ["sensor.cpu"]} for i in range(Q.MAX_LIST_COUNT - len(Q.READY_LIST))]})
        with self.assertRaises(ValueError) as cm:
            Q.do_change(full, {"lista": "Mais uma", "sensores": ["sensor.cpu"]}, STATES)
        self.assertIn(f"Já há {Q.MAX_LIST_COUNT}", str(cm.exception))
        q2, _ = Q.do_change(Q.do_change(None, {"lista": "A", "sensores": ["sensor.cpu"]}, STATES)[0], {"lista": "B", "sensores": ["sensor.cpu"]}, STATES)
        with self.assertRaises(ValueError) as cm:
            Q.do_change(q2, {"lista": "B", "novo_nome": "a"}, STATES)
        self.assertIn("Já há uma lista", str(cm.exception))


# A Energia do Home Assistant (inventada): dois aparelhos de cima e um dentro do chuveiro (não soma de novo); a geladeira sem a potência guardada (o
# servidor acha a do mesmo aparelho)
ENERGY = {"device_consumption": [
    {"stat_consumption": "sensor.chuveiro_kwh", "stat_rate": "sensor.chuveiro", "name": "Banho"},
    {"stat_consumption": "sensor.geladeira_kwh"},
    {"stat_consumption": "sensor.resistencia_kwh", "stat_rate": "sensor.tomada", "included_in_stat": "sensor.chuveiro_kwh"},
    {"stat_consumption": "sensor.sumiu_kwh", "stat_rate": "sensor.nao_existe"},
    {"stat_consumption": "sensor.repetido_kwh", "stat_rate": "sensor.chuveiro"}, "lixo"]}
METER = {"entity_id": "sensor.casa_toda", "state": "3000", "attributes": dict(W, friendly_name="Casa toda")}


class TestEnergy150(unittest.TestCase):
    def test_os_aparelhos_da_energia(self):
        ap = Q.devices(ENERGY, STATES, {"sensor.geladeira_kwh": "sensor.geladeira"})
        self.assertEqual(ap, [{"id": "sensor.chuveiro", "nome": "Banho", "topo": True}, {"id": "sensor.geladeira", "nome": "Geladeira", "topo": True},
                              {"id": "sensor.tomada", "nome": "Tomada", "topo": False}])
        self.assertEqual(Q.devices(None, STATES), [])
        self.assertEqual(Q.devices({"device_consumption": "x"}, STATES), [])

    def test_o_automatico_usa_a_energia_e_nao_soma_o_medidor(self):
        est = STATES + [METER]
        ap = Q.devices(ENERGY, est, {"sensor.geladeira_kwh": "sensor.geladeira"})
        p = Q.board_pages(None, est, AREAS, ap)
        self.assertEqual(p[0]["linhas"], [{"nome": "Agora", "valor": "1,29 kW", "destaque": True}, {"nome": "Banho", "valor": "1,20 kW", "n": 1200.0},
                                          {"nome": "Geladeira", "valor": "92 W", "n": 92.0}], "o medidor da casa e o de dentro do chuveiro ficam de fora")
        without = Q.board_pages(None, est, AREAS)
        self.assertEqual(without[0]["linhas"][0]["valor"], "4,29 kW", "sem a Energia, todos os de potência (como antes)")
        self.assertIn("automática: os aparelhos da Energia do Home Assistant", Q.text(None, est, AREAS, ap))

    def test_a_pronta_com_os_sensores_escolhidos(self):
        est = STATES + [METER, {"entity_id": "sensor.sem_classe", "state": "40", "attributes": {"friendly_name": "Sem classe", "unit_of_measurement": "W"}}]
        q = Q.check({"segundos_meio": 15, "listas": [{"id": "energia", "pronta": "energia", "bloco": "meio", "sensores": ["sensor.casa_toda", "sensor.sem_classe"]},
                                                         {"id": "placar", "pronta": "placar", "bloco": "esquerda", "sensores": ["sensor.casa_toda"]}]})
        self.assertEqual((q["trocas"]["meio_baixo"], q["listas"][0]["bloco"], q["listas"][0]["sensores"], q["listas"][1]["bloco"], q["listas"][1]["sensores"]),
                         (15, "meio_baixo", [{"id": "sensor.casa_toda"}, {"id": "sensor.sem_classe"}], "esq_baixo", []), "o Placar não guarda sensores; o meio de antes é o de baixo do meio")
        p = Q.board_pages(q, est, AREAS, Q.devices(ENERGY, est))
        self.assertEqual(p[0]["linhas"], [{"nome": "Agora", "valor": "3,04 kW", "destaque": True}, {"nome": "Casa toda", "valor": "3,00 kW", "n": 3000.0},
                                          {"nome": "Sem classe", "valor": "40 W", "n": 40.0}], "os escolhidos valem, também sem o device_class")
        self.assertEqual([(x["id"], x["bloco"]) for x in p][:3], [("energia", "meio_baixo"), ("placar", "esq_baixo"), ("comodos", "esq_baixo")])
        self.assertIn("(pronta, com 2 sensores escolhidos)", Q.text(q, est, AREAS))
        self.assertIn("(pronta, com 1 sensor escolhido)", Q.text(dict(q, listas=[dict(q["listas"][0], sensores=[{"id": "sensor.casa_toda"}])]), est, AREAS))
        for q, part in (({"listas": [{"pronta": "energia", "sensores": ["binary_sensor.porta"]}]}, "só sensores de potência"),
                         ({"listas": [{"pronta": "energia", "sensores": "x"}]}, "Até 500"),
                         ({"listas": [{"pronta": "energia", "sensores": [f"sensor.s{i}" for i in range(501)]}]}, "Até 500"),
                         ({"listas": [{"pronta": "energia", "bloco": "cima"}]}, "nove blocos"), ({"segundos_meio": 4, "listas": []}, "de 5 segundos")):
            with self.assertRaises(ValueError) as cm:
                Q.check(q)
            self.assertIn(part, str(cm.exception))

    def test_barras_so_com_a_mesma_unidade(self):
        t = {"entity_id": "sensor.t2", "state": "19", "attributes": {"friendly_name": "Quarto", "unit_of_measurement": "°C"}}
        q = Q.clear({"listas": [{"id": "q1", "nome": "Temperaturas", "sensores": ["sensor.temp", "sensor.t2"]},
                                 {"id": "q2", "nome": "Mistura", "sensores": ["sensor.temp", "sensor.cpu"]},
                                 {"id": "q3", "nome": "Uma", "sensores": ["sensor.temp"]},
                                 {"id": "q4", "nome": "Com porta", "sensores": ["sensor.temp", "binary_sensor.porta"]},
                                 {"id": "q5", "nome": "Sumiu", "sensores": ["sensor.temp", "sensor.sumiu"]}]})
        p = {x["id"]: x for x in Q.board_pages(q, STATES + [t], AREAS)}
        self.assertEqual([l.get("n") for l in p["q1"]["linhas"]], [23.46, 19.0])
        for i in ("q2", "q3", "q4", "q5"):
            self.assertTrue(all("n" not in l for l in p[i]["linhas"]), i)
        zero = {"entity_id": "sensor.z", "state": "0", "attributes": {"unit_of_measurement": "W"}}
        neg = {"entity_id": "sensor.n", "state": "-3", "attributes": {"unit_of_measurement": "W"}}
        for pair in ([zero, zero], [zero, neg]):
            rows = [{"nome": "a"}, {"nome": "b"}]
            Q._bars(rows, pair)
            self.assertTrue(all("n" not in l for l in rows))

    def test_sensores_de_potencia_para_escolher(self):
        est = STATES + [METER]
        self.assertEqual([s["id"] for s in Q.sensor_list(est, "", AREAS, power=True)], ["sensor.caido", "sensor.casa_toda", "sensor.chuveiro", "sensor.geladeira", "sensor.tomada"])

    def test_mudar_as_prontas_pela_ia(self):
        est = STATES + [METER]
        q, t = Q.do_change(None, {"lista": "Energia agora", "sensores": ["Casa toda", "sensor.chuveiro"], "bloco": "meio", "segundos_meio": 30}, est)
        e = next(l for l in q["listas"] if l["id"] == "energia")
        self.assertEqual((e["sensores"], e["bloco"], q["trocas"]["meio_baixo"]), ([{"id": "sensor.casa_toda"}, {"id": "sensor.chuveiro"}], "meio_baixo", 30))
        self.assertEqual(t, "Quadro: o bloco «Embaixo, no meio» troca a cada 30 s; «Energia agora» com 2 sensores; «Energia agora» no bloco «Embaixo, no meio».")
        q, t = Q.do_change(q, {"lista": "energia", "automatico": True, "bloco": "esquerda"}, est)
        e = next(l for l in q["listas"] if l["id"] == "energia")
        self.assertEqual((e["sensores"], e["bloco"]), ([], "esq_baixo"))
        self.assertIn("com todos os sensores de potência", t)
        self.assertIn("no bloco «Inferior esquerdo»", t)
        q, t = Q.do_change(q, {"lista": "Placar", "bloco": "dir_meio"}, est)
        self.assertEqual(next(l for l in q["listas"] if l["id"] == "placar")["bloco"], "dir_meio")
        q, _ = Q.do_change(q, {"lista": "Rede", "sensores": ["sensor.cpu"]}, est)
        for args, part in (({"lista": "Rede", "automatico": True}, "só nas listas prontas"), ({"lista": "Placar", "automatico": True}, "não tem sensores"),
                            ({"lista": "energia", "sensores": [f"sensor.x{i}" for i in range(501)]}, "Não achei")):
            with self.assertRaises(ValueError) as cm:
                Q.do_change(q, args, est)
            self.assertIn(part, str(cm.exception), args)
        many = [{"entity_id": f"sensor.p{i}", "state": "1", "attributes": dict(W, friendly_name=f"P{i}")} for i in range(501)]
        with self.assertRaises(ValueError) as cm:
            Q.do_change(q, {"lista": "energia", "sensores": [f"sensor.p{i}" for i in range(501)]}, many)
        self.assertIn("De 1 a 500", str(cm.exception))


class TestOnServer(Base):
    def get(self, full_path):
        st, body = request_url(self.url + full_path, hdr=self.HDR)
        return st, json.loads(body)

    def post(self, full_path, body):
        st, r = request_url(self.url + full_path, "POST", body, hdr=self.HDR)
        return st, json.loads(r)

    def test_rotas_do_quadro(self):
        st, e = self.get("/api/estado")
        self.assertEqual((e["quadro"]["ligado"], e["quadro"]["trocas"]["esq_baixo"], e["quadro"]["disponivel"], e["quadro"]["tempos"], e["quadro"]["max_sensores"]), (True, 60, True, [15, 30, 60, 120, 300], 500))
        st, r = self.get("/api/quadro")
        self.assertEqual((st, r["trocas"]["esq_baixo"], [p["titulo"] for p in r["paginas"]]),
                         (200, 60, ["Tempo", "Energia agora", "Energia por cômodo", "Placar", "A seguir", "Depois", "Tarefas do dia", "Folha do MemorIA"]), "no computador, os sensores de exemplo")
        self.assertEqual(r["paginas"][1]["linhas"][0], {"nome": "Agora", "valor": "1,35 kW", "destaque": True},
                         "1.50.0: os aparelhos da Energia de exemplo, sem o medidor da casa toda")
        self.assertEqual(r["trocas"]["meio_baixo"], 60)
        st, r = self.get("/api/quadro/sensores?tipo=potencia")
        self.assertEqual(([s["id"] for s in r["sensores"]], [a["nome"] for a in r["automatico"]]),
                         (["sensor.casa_toda_potencia", "sensor.chuveiro_potencia", "sensor.geladeira_potencia", "sensor.tv_potencia"], ["Chuveiro", "Geladeira", "TV da sala"]))
        st, r = self.get("/api/quadro/sensores?q=roteador")
        self.assertEqual([s["id"] for s in r["sensores"]], ["sensor.roteador_clientes", "sensor.roteador_cpu"])
        q = dict(e["quadro"], trocas=dict(e["quadro"]["trocas"], esq_baixo=15), listas=e["quadro"]["listas"] + [{"id": "q1", "nome": "Rede", "ligada": True, "sensores": [{"id": "sensor.roteador_cpu", "nome": "CPU"}]}])
        st, e = self.post("/api/config", {"quadro": q})
        self.assertEqual((st, e["quadro"]["trocas"]["esq_baixo"], e["quadro"]["listas"][-1]["sensores"]), (200, 15, [{"id": "sensor.roteador_cpu", "nome": "CPU"}]))
        self.assertEqual(self.get("/api/quadro")[1]["paginas"][-1], {"id": "q1", "titulo": "Rede", "bloco": "esq_baixo", "linhas": [{"nome": "CPU", "valor": "20%"}]})
        st, r = self.post("/api/config", {"quadro": dict(q, listas=[{"nome": "Vazia", "sensores": []}])})
        self.assertEqual(st, 400)
        self.assertIn("pelo menos um sensor", r["erro"])
        self.post("/api/config", {"quadro": dict(q, ligado=False)})
        self.assertEqual(self.get("/api/quadro")[1], {"ligado": False, "trocas": dict({b: 60 for b in Q.BLOCKS}, esq_baixo=15), "visita": False, "paginas": []})

    def test_so_o_que_mudou(self):
        """A tela manda só a mudança, e ela vale na lista de agora: o quadro que outra tela
        acabou de criar fica, e o que ela mudou também."""
        do_change = lambda **m: self.post("/api/config", {"quadro_mudar": m})
        kept = lambda: S.load_config()["quadro"]
        ids = lambda: [l["id"] for l in kept()["listas"]]
        sensor = [{"id": "sensor.roteador_cpu"}]
        before = ids()
        st, e = do_change(lista={"id": "qbeto", "nome": "Quadro do Beto", "bloco": "dir_cima", "sensores": sensor})
        self.assertEqual((st, e["quadro"]["listas"][-1]["nome"]), (200, "Quadro do Beto"))
        do_change(lista={"id": "qana", "nome": "Quadro da Ana", "bloco": "esq_cima", "sensores": sensor})
        self.assertEqual(ids(), before + ["qbeto", "qana"], "o da outra tela fica")
        # a chave, o tempo e o Quadro inteiro: cada um só no que mudou
        do_change(ligada={"qbeto": False, "sumiu": True})
        do_change(trocas={"dir_cima": 15})
        do_change(trocas={"esq_cima": 30})
        self.assertEqual([(l["id"], l["ligada"]) for l in kept()["listas"][-2:]], [("qbeto", False), ("qana", True)])
        self.assertEqual((kept()["trocas"]["dir_cima"], kept()["trocas"]["esq_cima"]), (15, 30))
        # editar no lugar: a chave que a janela não tem fica como está agora
        do_change(lista={"id": "qbeto", "nome": "Rede", "bloco": "dir_meio", "sensores": sensor})
        self.assertEqual({k: kept()["listas"][-2][k] for k in ("id", "nome", "bloco", "ligada")}, {"id": "qbeto", "nome": "Rede", "bloco": "dir_meio", "ligada": False})
        # a ordem: depois ou antes de quem estava ali; um que sumiu não muda nada
        do_change(mover="qbeto", para="qana", depois=True)
        self.assertEqual(ids()[-2:], ["qana", "qbeto"])
        do_change(mover="qbeto", para=before[0], depois=False)
        self.assertEqual(ids()[:2], ["qbeto", before[0]])
        do_change(mover="qbeto", para="sumiu")
        self.assertEqual(ids()[0], "qbeto")
        do_change(apagar="qbeto")
        self.assertEqual(ids(), before + ["qana"])
        self.assertEqual(do_change(apagar="qbeto")[0], 200, "já apagado noutra tela: nada a dizer")
        do_change(ligado=False)
        self.assertFalse(kept()["ligado"])
        # o que não vale diz o porquê, e nada muda
        stayed = kept()
        for m, sentence in (({"lista": {"id": "q9", "nome": "Quadro da Ana", "sensores": sensor}}, "Já há uma lista «Quadro da Ana»."),
                         ({"lista": {"id": "q9", "nome": " ", "sensores": sensor}}, "Dê um nome ao quadro."), ({"lista": 3}, "formato"),
                         ({"trocas": {"esq_cima": 1}}, "O tempo vai de"), ({"trocas": 3}, "O tempo vai de")):
            st, r = do_change(**m)
            self.assertEqual(st, 400, m)
            self.assertIn(sentence, r["erro"])
        self.assertEqual(self.post("/api/config", {"quadro_mudar": "x"})[0], 400)
        self.assertEqual(kept(), stayed)

    def test_ferramentas_da_ia(self):
        self.assertIn("- Energia agora (pronta, automática: os aparelhos da Energia do Home Assistant): Agora 1,35 kW", S.board_text())
        self.assertEqual(S.board_change({"lista": "Rede", "sensores": ["Roteador Uso do CPU"]}), "Quadro: lista «Rede» criada; «Rede» com 1 sensor.")
        self.assertEqual(S.load_config()["quadro"]["listas"][-1]["sensores"], [{"id": "sensor.roteador_cpu"}])
        with self.assertRaises(ValueError):
            S.board_change("x")
        names = [d["nome"] for d, *_ in S.TOOL_DEF.own]
        self.assertEqual(names[3:5], ["quadro", "mudar_quadro"])
        fn = dict((d["nome"], f) for d, f, *_ in S.TOOL_DEF.own)
        self.assertIn("- Rede: Roteador Uso do CPU 20%", fn["quadro"]({}, None))
        self.assertIn("apagada", fn["mudar_quadro"]({"lista": "Rede", "apagar": True}, None))

    def test_dentro_do_home_assistant(self):
        """Os estados ficam guardados uns segundos; sem resposta, vale o que havia (ou nada)."""
        import unittest.mock as mock
        calls = []

        def ha(full_path, timeout=10):
            calls.append(full_path)
            if len(calls) > 1:
                raise OSError("fora do ar")
            return STATES
        S.STATES.forget()
        S._board_cache.update(estados=None, ta=0.0, areas=None)
        self.addCleanup(S._board_cache.update, estados=None, ta=0.0, areas=None)
        self.addCleanup(S.STATES.forget)
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "ha_get", ha), mock.patch.object(S.HOME, "areas", lambda: AREAS):
            est, map_data = S.board_states()
            self.assertEqual((len(est), map_data), (9, AREAS))
            S.board_states()
            self.assertEqual(len(calls), 1, "guardado por uns segundos")
            S.STATES.forget()
            self.assertEqual(len(S.board_states()[0]), 9, "sem resposta, o que havia")
            S._board_cache["estados"] = None
            self.assertEqual(S.board_states()[0], [])
        with mock.patch.object(S, "DEV", False):
            self.assertEqual(S.board_states(), ([], {}))


class TestBoards160(Base):
    """Os Quadros ligam e desligam; desligados, nada na tela Agora, no painel nem nas ferramentas."""
    def get(self, full_path):
        st, body = request_url(self.url + full_path, hdr=TestOnServer.HDR)
        return st, json.loads(body)

    def test_usar_os_quadros(self):
        st, e = self.get("/api/estado")
        self.assertTrue(e["quadro"]["usar"])
        self.assertTrue(self.get("/api/quadro")[1]["paginas"])
        S.save_config({"quadros_on": False})
        S._now_cache["v"] = None
        _st, e = self.get("/api/estado")
        self.assertFalse(e["quadro"]["usar"])
        self.assertEqual(self.get("/api/quadro")[1]["paginas"], [], "desligados, nada no painel da Tela cheia")
        self.assertFalse(self.get("/api/quadro")[1]["ligado"])
        self.assertEqual(S.now_data(None, force=True)["paginas"], [], "nem na tela Agora")
        self.assertEqual(S.board_text(), S.DISABLED_BOARDS)
        with self.assertRaisesRegex(ValueError, "Os Quadros estão desligados"):
            S.board_change({"segundos": 30})
        self.assertIn('"quadros": false', S.options_text())
        self.assertIn("os Quadros ligados", S.change_options({"quadros": True}))
        self.assertTrue(S.load_config()["quadros_on"])
        with self.assertRaisesRegex(ValueError, "Ligado ou desligado"):
            S.save_config({"quadros_on": "sim"})

    def test_quem_ja_usava_fica_com_os_quadros(self):
        S.write_config({"cheia": False, "rondas_on": False})  # uma casa de antes da 1.60.0
        S.migrate_options()
        self.assertIs(S.read_json(S.CONFIG_FILE)["quadros_on"], True)
        os.remove(S.CONFIG_FILE)
        self.assertIs(S.load_config()["quadros_on"], False, "uma instalação nova começa sem os Quadros")


class TestExposed174(Base):
    """O que está exposto ao Assist, pelo WebSocket, guardado um minuto; o texto do Quadro que vai para a IA, só com o que está exposto (a previsão
    do tempo fica)."""
    def test_o_que_esta_exposto(self):
        import unittest.mock as mock
        f = FakeHAWS(result={"exposed_entities": {"sensor.geladeira": {"conversation": True, "cloud.alexa": False},
                                                      "lock.porta": {"conversation": False}, "sensor.chuveiro": {}}})
        self.addCleanup(f.close)
        S._exposed_cache.update(t=0.0, v=None)
        self.addCleanup(S._exposed_cache.update, t=0.0, v=None)
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_WS", f.url):
            self.assertEqual(S.exposed_assist(), frozenset({"sensor.geladeira"}))
            S.exposed_assist()
            self.assertEqual(len(f.cmds), 1, "guardado por um minuto")
            self.assertEqual(f.cmds[0]["type"], "homeassistant/expose_entity/list")
        g = FakeHAWS(result={"outra": 1})
        self.addCleanup(g.close)
        S._exposed_cache.update(t=0.0, v=None)
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_WS", g.url):
            with self.assertRaises(S.house_assist.HomeError):
                S.exposed_assist()
        self.assertIsNone(S.exposed_assist(), "fora do Home Assistant, sem filtro")

    def test_o_quadro_da_ia_so_com_o_exposto(self):
        import unittest.mock as mock
        before = S.board_text()
        self.assertIn("1,35 kW", before)
        all_items = frozenset(x["entity_id"] for x in S.board_states()[0] if isinstance(x, dict))
        with mock.patch.object(S, "exposed_assist", lambda: all_items):
            self.assertEqual(S.board_text(), before, "tudo exposto: o mesmo texto")
        with mock.patch.object(S, "exposed_assist", frozenset):
            self.assertNotIn("1,35 kW", S.board_text(), "nada exposto: nenhum sensor")

        def failure():
            raise OSError("caiu")
        with mock.patch.object(S, "exposed_assist", failure), mock.patch.object(S, "log") as log, \
                self.assertRaisesRegex(ValueError, "^O Home Assistant não respondeu. Espere um pouco e tente de novo.$"):
            S.board_text()
        self.assertIn("exposto ao Assist (caiu)", log.call_args.args[0], "1.158.0: o motivo, só no registro")


class FakeHAWS:
    """Um Home Assistant de mentira só com o WebSocket (o aperto de mão, a autenticação e um comando)."""

    def __init__(self, result=None, success=True, auth="auth_ok", http101=True, ping=False, big=False):
        import socket
        import threading
        self.result, self.success, self.auth, self.http101, self.ping, self.big = result, success, auth, http101, ping, big
        self.cmds = []
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen(4)
        self.url = f"ws://127.0.0.1:{self.srv.getsockname()[1]}/api/websocket"
        threading.Thread(target=self._loop_run, daemon=True).start()

    def _loop_run(self):
        while True:
            try:
                s, _ = self.srv.accept()
            except OSError:
                return
            try:
                self._serve(s)
            except Exception:  # noqa: BLE001
                pass
            finally:
                s.close()

    @staticmethod
    def _board(data, op=1):
        import struct
        n = len(data)
        hdr = bytes([0x80 | op]) + (bytes([n]) if n < 126 else bytes([126]) + struct.pack(">H", n) if n < 65536 else bytes([127]) + struct.pack(">Q", n))
        return hdr + data

    def _serve(self, s):
        import base64
        import hashlib
        import struct
        buf = bytearray()

        def receive(n):
            while len(buf) < n:
                p = s.recv(65536)
                if not p:
                    raise ConnectionError
                buf.extend(p)
            out = bytes(buf[:n])
            del buf[:n]
            return out

        def read():
            b1, b2 = receive(2)
            n = b2 & 0x7F
            n = struct.unpack(">H", receive(2))[0] if n == 126 else struct.unpack(">Q", receive(8))[0] if n == 127 else n
            m = receive(4)
            return b1 & 0x0F, bytes(c ^ m[i % 4] for i, c in enumerate(receive(n)))
        request = b""
        while b"\r\n\r\n" not in request:
            request += s.recv(4096)
        if not self.http101:
            s.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
            return
        key = next(l.split(b":", 1)[1].strip() for l in request.split(b"\r\n") if l.lower().startswith(b"sec-websocket-key"))
        acceptance = base64.b64encode(hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
        s.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + acceptance + b"\r\n\r\n"
                  + self._board(json.dumps({"type": "auth_required"}).encode()))
        read()
        s.sendall(self._board(json.dumps({"type": self.auth}).encode()))
        if self.auth != "auth_ok":
            return
        _op, data = read()
        cmd = json.loads(data)
        self.cmds.append(cmd)
        if self.ping:
            s.sendall(self._board(b"oi", 9))
            read()  # o pong
        res = {"id": 99, "type": "event"}
        s.sendall(self._board(json.dumps(res).encode()))
        r = {"id": cmd["id"], "type": "result", "success": self.success, "result": self.result,
             **({} if self.success else {"error": {"message": "Sem a Energia."}})}
        body = json.dumps(r).encode()
        if self.big:  # em dois pedaços (o primeiro sem o FIN) e com o tamanho de 16 bits
            body = body + b" " * 200
            middle = len(body) // 2
            s.sendall(bytes([0x01, 126]) + struct.pack(">H", middle) + body[:middle])
            s.sendall(bytes([0x80, 126]) + struct.pack(">H", len(body) - middle) + body[middle:])
        else:
            s.sendall(self._board(body))
        try:
            read()  # o fechar
        except Exception:  # noqa: BLE001
            pass

    def close(self):
        self.srv.close()


class TestHAWS(unittest.TestCase):
    def test_um_comando(self):
        from shared import ws_ha
        f = FakeHAWS(result=ENERGY, ping=True, big=True)
        self.addCleanup(f.close)
        self.assertEqual(ws_ha.ask(f.url, "chave", {"type": "energy/get_prefs"}), ENERGY)
        self.assertEqual(f.cmds, [{"id": 1, "type": "energy/get_prefs"}])
        big = {"x": "a" * 70000}
        f2 = FakeHAWS(result=big)
        self.addCleanup(f2.close)
        self.assertEqual(ws_ha.ask(f2.url, "chave", {"type": "x", "dado": "b" * 70000}), big, "64 bits nos dois sentidos")

    def test_o_que_da_errado(self):
        from shared import ws_ha
        for fake, part in ((FakeHAWS(success=False), "Sem a Energia"), (FakeHAWS(auth="auth_invalid"), "recusou o acesso"),
                             (FakeHAWS(http101=False), "não aceitou")):
            self.addCleanup(fake.close)
            with self.assertRaises(ws_ha.WsError) as cm:
                ws_ha.ask(fake.url, "chave", {"type": "energy/get_prefs"})
            self.assertIn(part, str(cm.exception))
        import socket
        free = socket.socket()
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
        free.close()
        with self.assertRaises(OSError):
            ws_ha.ask(f"ws://127.0.0.1:{port}/", "chave", {"type": "x"}, timeout=2)

    def test_a_conexao_que_cai(self):
        import socket
        import threading
        from shared import ws_ha
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(2)
        self.addCleanup(srv.close)

        def falls(before):
            s, _ = srv.accept()
            while b"\r\n\r\n" not in s.recv(4096):
                pass
            s.sendall(before)
            s.close()
        url = f"ws://127.0.0.1:{srv.getsockname()[1]}/"
        for before, part in ((b"", "não aceitou"), (b"HTTP/1.1 101 OK\r\n\r\n", "fechou a conexão"), (b"HTTP/1.1 101 OK\r\n\r\n\x88\x00", "fechou a conexão")):
            t = threading.Thread(target=falls, args=(before,))
            t.start()
            with self.assertRaises(ws_ha.WsError) as cm:
                ws_ha.ask(url, "chave", {"type": "x"}, timeout=3)
            self.assertIn(part, str(cm.exception))
            t.join()


class TestEnergyOnServer(Base):
    def test_a_energia_do_home_assistant(self):
        import unittest.mock as mock
        f = FakeHAWS(result=ENERGY)
        self.addCleanup(f.close)
        S._energy_cache.update(t=0.0, v=None)
        self.addCleanup(S._energy_cache.update, t=0.0, v=None)
        model_list = []

        def text(full_path, body, timeout=15):
            model_list.append(body["template"])
            return "sensor.geladeira_kwh|sensor.geladeira\nsensor.geladeira_kwh|sensor.outro\nlixo\n"
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_WS", f.url), mock.patch.object(S, "ha_text", text):
            prefs, do_ap = S.energy_prefs()
            self.assertEqual((prefs, do_ap), (ENERGY, {"sensor.geladeira_kwh": "sensor.geladeira"}))
            self.assertIn('["sensor.geladeira_kwh"]', model_list[0], "só pergunta pela potência dos que não a guardam")
            S.energy_prefs()
            self.assertEqual(len(f.cmds), 1, "guardada por 5 minutos")
            self.assertEqual([a["id"] for a in S.energy_board(STATES)], ["sensor.chuveiro", "sensor.geladeira", "sensor.tomada"])
        g = FakeHAWS(success=False)
        self.addCleanup(g.close)
        S._energy_cache.update(t=0.0, v=None)

        def failure(*a, **k):
            raise OSError("fora do ar")
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_WS", g.url), mock.patch.object(S, "ha_text", failure):
            self.assertEqual(S.energy_prefs(), ({}, {}), "sem a Energia, nada")
        S._energy_cache.update(t=0.0, v=None)
        h = FakeHAWS(result={"device_consumption": [{"stat_consumption": "sensor.a_kwh"}]})
        self.addCleanup(h.close)
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_WS", h.url), mock.patch.object(S, "ha_text", failure):
            self.assertEqual(S.energy_prefs()[1], {}, "o modelo falhou: sem a potência do aparelho")
        with mock.patch.object(S, "DEV", False):
            self.assertEqual(S.energy_prefs(), ({}, {}))


class TestWeather152(unittest.TestCase):
    """A pronta Tempo (a previsão do Home Assistant), no Agora e na Tela cheia."""
    W = {"entity_id": "weather.casa", "state": "partlycloudy", "attributes": {"temperature": 23.4, "temperature_unit": "°C"}}
    PREV = [{"datetime": "2026-11-28T12:00:00+00:00", "condition": "rainy", "temperature": 26, "templow": 18, "precipitation_probability": 80},
            {"datetime": "2026-11-29", "condition": "sunny", "temperature": 29},
            {"datetime": "2026-11-30", "condition": "cloudy", "temperature": 24, "templow": 17, "precipitation_probability": 30},
            {"datetime": "2026-12-01", "condition": "sunny"}, "lixo"]

    def test_as_linhas(self):
        import datetime as dt
        today = dt.date(2026, 11, 28)
        self.assertEqual(Q.time_rows([self.W], self.PREV, today), [
            {"nome": "Agora", "valor": "Parcialmente nublado · 23 °C", "destaque": True}, {"nome": "Hoje", "valor": "Chuva (80%) · 18 a 26 °C"},
            {"nome": "Amanhã", "valor": "Sol · 29 °C"}, {"nome": "Segunda", "valor": "Nublado · 17 a 24 °C · 30% de chuva"}])
        self.assertEqual(Q.time_rows([], self.PREV, today), [], "sem o tempo no Home Assistant, nada")
        fallen = dict(self.W, state="unavailable")
        self.assertEqual(Q.time_rows([fallen, "x"], None, today), [])
        without = {"entity_id": "weather.b", "state": "exceptional", "attributes": {}}
        self.assertEqual(Q.time_rows([without], [{"datetime": "sem data", "condition": None}], today),
                         [{"nome": "Agora", "valor": "Tempo fora do comum", "destaque": True}, {"nome": "Hoje", "valor": "Sem previsão"}])

    def test_a_previsao_para_desenhar(self):
        """O agora e os dias, com a condição (o ícone)."""
        import datetime as dt
        today = dt.date(2026, 11, 28)
        w = dict(self.W, attributes=dict(self.W["attributes"], apparent_temperature=25.2, humidity=61, wind_speed=12.4, wind_speed_unit="km/h"))
        t = Q.weather_info([w], self.PREV, today)
        self.assertEqual(t["un"], "°C")
        self.assertEqual(t["agora"], {"cond": "partlycloudy", "texto": "Parcialmente nublado", "temp": 23, "sensacao": 25, "umidade": 61, "vento": 12, "vento_un": "km/h"})
        self.assertEqual(t["dias"][0], {"nome": "Hoje", "curto": "Hoje", "cond": "rainy", "texto": "Chuva", "max": 26, "min": 18, "chuva": 80})
        self.assertEqual(t["dias"][1], {"nome": "Amanhã", "curto": "Dom", "cond": "sunny", "texto": "Sol", "max": 29})
        self.assertEqual([d["curto"] for d in t["dias"]], ["Hoje", "Dom", "Seg", "Ter"], "o que não é um dia fica de fora")
        self.assertIsNone(Q.weather_info([], self.PREV, today))
        strange = Q.weather_info([{"entity_id": "weather.x", "state": "<b>", "attributes": {}}], [{"datetime": "x", "condition": 3}], today)
        self.assertEqual((strange["agora"]["cond"], strange["dias"][0]["cond"], strange["dias"][0]["texto"]), ("", "", "3"), "só uma condição de verdade vira ícone")

    def test_no_quadro(self):
        q = Q.clear(None)
        p = Q.board_pages(q, STATES + [self.W], AREAS, None, self.PREV[:1])
        self.assertEqual((p[0]["id"], p[0]["titulo"], len(p[0]["linhas"])), ("tempo", "Tempo", 2))
        self.assertEqual((p[0]["tempo"]["agora"]["cond"], len(p[0]["tempo"]["dias"])), ("partlycloudy", 1), "1.53.0: e a previsão para desenhar")
        with self.assertRaisesRegex(ValueError, "O Tempo não tem sensores"):
            Q.do_change(q, {"lista": "Tempo", "sensores": ["sensor.cpu"]}, STATES)
        q, _t = Q.do_change(q, {"lista": "tempo", "bloco": "meio", "ligada": False}, STATES)
        self.assertEqual((q["listas"][0]["bloco"], q["listas"][0]["ligada"]), ("meio_baixo", False))
        self.assertIn("- Tempo (desligada): Agora Parcialmente nublado", Q.text(q, STATES + [self.W], AREAS))
        self.assertEqual(Q.check({"listas": [{"id": "tempo", "pronta": "tempo", "sensores": ["sensor.cpu"]}]})["listas"][0]["sensores"], [], "sem sensores, calado")


class TestNow152(Base):
    """GET /api/agora, as listas ligadas do Quadro, o Placar da CronologIA e Hoje nos apps."""

    def setUp(self):
        super().setUp()
        S._now_cache.update(t=0.0, v=None)
        self.addCleanup(S._now_cache.update, t=0.0, v=None)
        self.addCleanup(S.APPS._tool_def.clear)

    def get(self, full_path):
        st, body = request_url(self.url + full_path, hdr=self.HDR)
        return st, json.loads(body)

    def test_1_53_uma_lista_ligada_aparece_na_hora(self):
        """Gravar as configurações limpa o que o Agora guardou."""
        st, r = self.get("/api/agora")
        self.assertIn("tempo", [p["id"] for p in r["paginas"]])
        q = S.load_config()["quadro"]
        q["listas"] = [dict(l, ligada=l["id"] != "tempo") for l in q["listas"]]
        S.save_config({"quadro": q})
        _st, r = self.get("/api/agora")
        self.assertNotIn("tempo", [p["id"] for p in r["paginas"]], "sem esperar o tempo do que ficou guardado")
        self.assertLess(S.NOW_SEC, 10, "quem recarrega a página recebe o de agora")

    def test_a_ia_le_os_quadros_de_outra_ferramenta_do_app(self):
        """O Saldo e mês e a Lista de compras leem outra ferramenta do app: a IA lia «nada para mostrar agora» para eles."""
        import unittest.mock as mock
        from tests.test_rounds import tool_def
        stale, S.TOKEN = (S.TOKEN, dict(S._extras_cache)), "token-de-teste"
        S._extras_cache.clear()

        def back():
            S.TOKEN = stale[0]
            S._extras_cache.clear()
            S._extras_cache.update(stale[1])
        self.addCleanup(back)
        self.enable("economia", "EconomIA", [tool_def("lista")], {"lista": "Lista Semanal (1 item):\n- 2 × Café: mais barato no Mercado Azul, R$ 14,90"})
        q = {"ligado": True, "listas": [{"id": t, "pronta": t, "ligada": True} for t in ("lista_compras", "solar", "combustivel")]}
        S.save_config({"quadro": q})
        with mock.patch.object(S, "board_states", return_value=([], {})), mock.patch.object(S, "exposed_assist", return_value=None), \
                mock.patch.object(S, "energy_board", return_value=[]), mock.patch.object(S, "weather_forecast", return_value=None), \
                mock.patch.object(S, "board_disabled", side_effect=lambda t, item_list=None: t == "combustivel"):
            txt = S.board_text()
        self.assertIn("- Lista de compras (quadro pronto): 2 × Café R$ 14,90 cada · Mercado Azul", txt)
        self.assertRegex(txt, r"- Energia solar \(quadro pronto\): o valor aparece só na tela\n")
        self.assertRegex(txt, r"- Combustível \(quadro pronto\): desligado no módulo(?:\n|$)")

    def test_agora(self):
        from tests.test_rounds import tool_def
        scoreboard = {"periodo": {"nome": "23 a 29 de nov", "de": "2026-11-23"}, "pontos": {"Ana": 42, "Beto": 30, "": 5, "Caio": "x"}, "lider": "Ana", "premio": "Pizza"}
        chrono = self.enable("cronologia", "CronologIA", [tool_def("agora"), tool_def("placar")], {
            "agora": {"linhas": [{"texto": "Vitamina D", "detalhe": "atrasado 2 h", "tom": "atrasado"}, {"texto": "  Tirar   o lixo ", "tom": "outro"}, {"texto": ""}, "x"]
                      + [{"texto": f"Item {i}"} for i in range(10)], "total": 30, "placar": scoreboard}})
        self.enable("gerencia", "GerencIA", [tool_def("agora")], {"agora": {"linhas": []}})
        self.enable("resolvia", "ResolvIA", [tool_def("agora")], {"agora": "Texto que não é o formato."})
        self.enable("inventario", "InventarIA", [tool_def("resumo")], {"resumo": "sem agora"})
        st, r = self.get("/api/agora")
        self.assertEqual(st, 200)
        self.assertEqual([p["id"] for p in r["paginas"]], ["tempo", "energia", "comodos", "placar"], "as listas ligadas do Quadro, e o Placar com os pontos")
        self.assertEqual(r["paginas"][0]["linhas"][0], {"nome": "Agora", "valor": "Parcialmente nublado · 23 °C", "destaque": True})
        self.assertEqual(r["paginas"][-1]["placar"], {"periodo": "23 a 29 de nov", "pessoas": [{"nome": "Ana", "pontos": 42}, {"nome": "Beto", "pontos": 30}], "lider": "Ana", "premio": "Pizza"})
        self.assertEqual(len(r["apps"]), 1)
        a = r["apps"][0]
        self.assertEqual((a["app"], a["nome"], a["total"], len(a["linhas"])), ("cronologia", "CronologIA", 30, 8))
        self.assertEqual(a["linhas"][:2], [{"texto": "Vitamina D", "detalhe": "atrasado 2 h", "tom": "atrasado"}, {"texto": "Tirar o lixo"}])
        self.assertEqual(r["em_dia"], ["GerencIA"], "sem nada, numa linha; o ResolvIA (fora do formato) e o InventarIA (sem a ferramenta) ficam de fora")
        self.assertEqual([c["nome"] for c in chrono.done], ["agora"], "o placar vem junto do agora da CronologIA 1.126.0")
        self.assertEqual(chrono.done[0]["cliente"], "CorrerIA")
        # guardado 60 s; ?novo=1 lê de novo; sem o Placar ligado, sem pedir o placar
        self.get("/api/agora")
        self.assertEqual(len(chrono.done), 1)
        q = S.load_config()["quadro"]
        S.save_config({"quadro": dict(q, listas=[dict(l, ligada=l["id"] != "placar") for l in q["listas"]])})
        st, r = self.get("/api/agora?novo=1")
        self.assertEqual(([p["id"] for p in r["paginas"]], [c["nome"] for c in chrono.done]), (["tempo", "energia", "comodos"], ["agora", "agora"]))

    def test_o_placar_de_uma_cronologia_de_antes(self):
        from tests.test_rounds import tool_def
        chrono = self.enable("cronologia", "CronologIA", [tool_def("placar")], {"placar": {"pontos": {"Ana": 3}, "lider": "Ana"}})
        _st, r = self.get("/api/agora")
        self.assertEqual((r["paginas"][-1]["placar"]["pessoas"], [c["nome"] for c in chrono.done]), ([{"nome": "Ana", "pontos": 3}], ["placar"]))

    def test_o_que_nao_vale(self):
        self.assertIsNone(S.clear_now("x"))
        self.assertIsNone(S.clear_now({"linhas": "x"}))
        self.assertEqual(S.clear_now({"linhas": [{"texto": "A"}], "total": True}), {"linhas": [{"texto": "A"}], "total": 1})
        self.assertEqual(S.clear_now({"linhas": [], "total": 5}), {"linhas": [], "total": 5})
        # O tipo de cada linha (o ícone), só um nome de verdade
        self.assertEqual(S.clear_now({"linhas": [{"texto": "A", "tipo": "remedio"}, {"texto": "B", "tipo": "<x>"}, {"texto": "C", "tipo": 3}]})["linhas"],
                         [{"texto": "A", "tipo": "remedio"}, {"texto": "B"}, {"texto": "C"}])
        # O novo da linha (o cadastro do Adicionar que o botão dela abre), só um nome de verdade
        self.assertEqual(S.clear_now({"linhas": [{"texto": "A", "tipo": "horas", "novo": "horas"}, {"texto": "B", "novo": "<x>"}, {"texto": "C", "novo": 3}]})["linhas"],
                         [{"texto": "A", "tipo": "horas", "novo": "horas"}, {"texto": "B"}, {"texto": "C"}])
        self.assertIsNone(S.clear_scoreboard({"pontos": "x"}))
        self.assertIsNone(S.clear_scoreboard({"pontos": {"": 1, "Ana": "x", "Beto": True}}))
        self.assertEqual(S.clear_scoreboard({"pontos": {"Ana": 0}, "periodo": "x", "lider": "ninguém pontuou"}),
                         {"periodo": "", "pessoas": [{"nome": "Ana", "pontos": 0}], "lider": "ninguém pontuou"})
        self.assertIsNone(S._read_json("não é json"))

    def test_placar_desligado_e_app_fora_do_ar(self):
        from tests.test_rounds import tool_def
        self.enable("cronologia", "CronologIA", [tool_def("placar")], {"placar": "O placar está desligado no CronologIA."})
        a = self.enable("gerencia", "GerencIA", [tool_def("agora")], {})  # responde 404 para a ferramenta
        _st, r = self.get("/api/agora")
        self.assertEqual(([p["id"] for p in r["paginas"]], r["apps"], r["em_dia"]), (["tempo", "energia", "comodos"], [], []), "sem o placar, sem a página")
        a.close()
        S._now_cache.update(t=0.0, v=None)
        S.APPS._tool_def.clear()
        self.assertEqual(self.get("/api/agora")[1]["apps"], [], "o app fora do ar fica de fora")

    def test_diz_qual_app_nao_respondeu(self):
        """Um app fechado sumia do Hoje nos apps sem uma palavra, e o Atenção agora dizia «Tudo em dia agora»."""
        import unittest.mock as mock
        from tests.test_rounds import tool_def
        for p in (mock.patch.object(S, "TOKEN", "x"), mock.patch.object(S, "board_states", lambda: ([], {})), mock.patch.object(S, "energy_board", lambda est: []),
                  mock.patch.object(S, "weather_forecast", lambda est: None), mock.patch.object(S, "exposed_assist", lambda: None),
                  mock.patch.object(S, "quotas_board", lambda force=False: []), mock.patch.dict(S._apps_cache, t=0.0, v=None, indo=False)):
            p.start()
            self.addCleanup(p.stop)
        self.enable("cronologia", "CronologIA", [tool_def("agora")], {"agora": {"linhas": [{"texto": f"Item {i}", "tom": "hoje"} for i in range(12)], "total": 12}})
        ger = self.enable("gerencia", "GerencIA", [tool_def("agora")], {"agora": {"linhas": []}})
        self.enable("inventario", "InventarIA", [tool_def("resumo")], {"resumo": "sem agora"})
        S.save_config({"quadro": {"ligado": True, "listas": [{"id": "atencao", "pronta": "atencao", "ligada": True}]}})
        attention = lambda r: next(p["linhas"] for p in r["paginas"] if p["id"] == "atencao")  # noqa: E731
        r = self.get("/api/agora?novo=1")[1]
        self.assertEqual((r.get("sem_resposta"), r["em_dia"], attention(r)), (None, ["GerencIA"], [Q._nothing("Tudo em dia agora")]), "o InventarIA de antes, sem o agora, não é um app mudo")
        self.assertEqual((len(r["apps"][0]["linhas"]), r["apps"][0]["total"], len(S._apps_cache["v"]["cronologia"]["linhas"])), (8, 12, 12), "8 no Hoje nos apps, e todas para os quadros")
        ger.close()
        self.get("/api/agora?novo=1")
        r = self.get("/api/agora?novo=1")[1]
        self.assertEqual((r["sem_resposta"], r["em_dia"], attention(r)), ("O GerencIA não respondeu agora.", [], [Q._nothing("O GerencIA não respondeu agora")]))
        self.assertIn("- Atenção agora (quadro pronto): O GerencIA não respondeu agora\n", S.board_text(), "sozinho no Quadro, a IA lia «nada para mostrar agora»")
        self.assertEqual(S.home_sensors({}, {"sensor.correria_hoje_nos_apps"})["sensor.correria_hoje_nos_apps"]["state"], 12)
        full = {a: {"linhas": [{"texto": f"{a} {i}", "tom": "atrasado"} for i in range(n)], "total": n} for a, n in (("cronologia", 40), ("gerencia", 1), ("inventario", 3))}
        with mock.patch.object(S, "apps_board", lambda: full):
            h = S.home_sensors({}, {"sensor.correria_hoje_nos_apps"})["sensor.correria_hoje_nos_apps"]
        items = [x["texto"] for x in h["attributes"]["itens"]]
        self.assertEqual((h["state"], len(items), items[:2], items[15:]), (44, 20, ["cronologia 0", "cronologia 1"], ["cronologia 15", "gerencia 0", "inventario 0", "inventario 1", "inventario 2"]),
                         "os 20 itens do sensor têm os de todos os apps")
        # o que responde fora do formato também não disse o que tem
        self.enable("resolvia", "ResolvIA", [tool_def("agora")], {"agora": "Texto que não é o formato."})
        self.assertEqual(self.get("/api/agora?novo=1")[1]["sem_resposta"], "GerencIA e ResolvIA não responderam agora.")

    def test_previsao_do_tempo(self):
        import unittest.mock as mock
        S._weather_cache.update(t=0.0, id=None, v=[])
        sent_posts = []

        def post(full_path, body, timeout=20):
            sent_posts.append(full_path)
            if len(sent_posts) == 2:
                raise OSError("fora do ar")
            return {"service_response": {"weather.casa": {"forecast": [{"condition": "sunny"}, "x"]}}}
        w = [{"entity_id": "weather.casa", "state": "sunny", "attributes": {}}]
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "ha_post", post):
            self.assertEqual(S.weather_forecast(w), [{"condition": "sunny"}])
            self.assertEqual(S.weather_forecast(w), [{"condition": "sunny"}], "guardada 15 minutos")
            S._weather_cache["t"] = 0.0
            self.assertEqual(S.weather_forecast(w), [{"condition": "sunny"}], "sem resposta, a de antes")
            self.assertEqual(S.weather_forecast([]), [], "sem o tempo no Home Assistant")
        self.assertEqual(sent_posts, ["/services/weather/get_forecasts?return_response"] * 2)
        S._weather_cache.update(t=0.0, id=None, v=[])


class TestBlocks176(unittest.TestCase):

    def test_os_blocos_de_antes_viram_os_de_baixo(self):
        q = Q.clear({"segundos": 30, "segundos_meio": 45, "listas": [{"id": "energia", "pronta": "energia", "bloco": "meio"}, {"id": "placar", "pronta": "placar", "bloco": "esquerda"}]})
        self.assertEqual([(l["id"], l["bloco"]) for l in q["listas"]][:2], [("energia", "meio_baixo"), ("placar", "esq_baixo")])
        self.assertEqual((q["trocas"]["esq_baixo"], q["trocas"]["meio_baixo"], q["trocas"]["dir_cima"]), (30, 45, 60))
        self.assertEqual({l["id"]: l["bloco"] for l in q["listas"] if l["id"] in Q.RECURRINGS},
                         {"placar": "esq_baixo", "aseguir": "esq_cima", "depois": "esq_meio", "tarefasdia": "meio_cima", "folha": "dir_cima", "agora": "meio_meio"},
                         "os fixos que faltavam chegam ligados, no lugar de hoje")
        self.assertTrue(all(l["ligada"] for l in q["listas"] if l["id"] in Q.RECURRINGS and l["id"] != "agora"))
        self.assertFalse(next(l for l in q["listas"] if l["id"] == "agora")["ligada"], "1.84.0: o Acontecendo agora chega desligado")

    def test_o_placar_compacto(self):
        q = Q.clear({"listas": [{"id": "placar", "pronta": "placar", "tamanho": "compacto"}, {"id": "energia", "pronta": "energia", "tamanho": "compacto"}]})
        self.assertEqual((q["listas"][0].get("tamanho"), q["listas"][1].get("tamanho")), ("compacto", None), "só o Placar tem o tamanho")
        self.assertEqual(next(p for p in Q.board_pages(q, STATES, AREAS) if p["id"] == "placar"),
                         {"id": "placar", "titulo": "Placar", "bloco": "meio_baixo", "placar": True, "tamanho": "compacto"})
        self.assertNotIn("tamanho", Q.clear({"listas": [{"id": "placar", "pronta": "placar", "tamanho": "conforto"}]})["listas"][0], "o confortável é o de sempre")
        with self.assertRaises(ValueError) as cm:
            Q.check({"listas": [{"id": "placar", "pronta": "placar", "tamanho": "grande"}]})
        self.assertIn("conforto ou compacto", str(cm.exception))
        q, t = Q.do_change(None, {"lista": "Placar", "tamanho": "compacto"}, STATES)
        self.assertEqual((next(l for l in q["listas"] if l["id"] == "placar")["tamanho"], t), ("compacto", "Quadro: «Placar» compacto."))
        for args, part in (({"lista": "Energia agora", "tamanho": "compacto"}, "só no Placar"), ({"lista": "Placar", "tamanho": "x"}, "conforto ou compacto")):
            with self.assertRaises(ValueError) as cm:
                Q.do_change(None, args, STATES)
            self.assertIn(part, str(cm.exception))

    def test_um_fixo_muda_de_bloco_e_vai_como_fixo(self):
        q, t = Q.do_change(None, {"lista": "Tarefas do dia", "bloco": "dir_meio"}, STATES)
        self.assertEqual(t, "Quadro: «Tarefas do dia» no bloco «Meio direito».")
        self.assertIn({"id": "tarefasdia", "titulo": "Tarefas do dia", "bloco": "dir_meio", "fixo": "tarefasdia"}, Q.board_pages(q, STATES, AREAS))
        with self.assertRaises(ValueError) as cm:
            Q.do_change(None, {"lista": "Depois", "sensores": ["sensor.cpu"]}, STATES)
        self.assertIn("não tem sensores", str(cm.exception))


class TestNow184(unittest.TestCase):
    """O Acontecendo agora é uma pronta à parte, que a CronologIA 1.148.0 desenha."""

    def test_chega_desligado_numa_casa_nova_e_numa_que_ja_tinha_o_quadro(self):
        new_one = next(l for l in Q.clear(None)["listas"] if l["id"] == "agora")
        self.assertEqual(new_one, {"id": "agora", "nome": "Acontecendo agora", "pronta": "agora", "bloco": "meio_meio", "ligada": False, "sensores": []},
                         "numa instalação nova, desligado: o A seguir continua com os dois")
        self.assertEqual(next(l for l in Q.DEFAULT["listas"] if l["id"] == "agora")["ligada"], False)
        # a casa que já tinha o quadro (as listas de antes, ligadas ou não, ficam como estavam)
        before = {"listas": [{"id": "aseguir", "pronta": "aseguir", "bloco": "esq_cima"}, {"id": "tempo", "pronta": "tempo", "ligada": False},
                            {"id": "q1", "nome": "Rede", "sensores": ["sensor.cpu"]}]}
        q = Q.clear(before)
        by = {l["id"]: l for l in q["listas"]}
        self.assertEqual((by["agora"]["ligada"], by["agora"]["bloco"], by["aseguir"]["ligada"], by["tempo"]["ligada"], by["q1"]["ligada"]),
                         (False, "meio_meio", True, False, True))
        self.assertEqual([l["id"] for l in q["listas"]][:3], ["aseguir", "tempo", "q1"], "a ordem de antes; a pronta nova no fim")
        self.assertNotIn("agora", [p["id"] for p in Q.board_pages(q, STATES, AREAS)], "desligado, não vai para o painel")
        # ligado (pela tela ou pela IA), fica ligado e vai como fixo, no bloco escolhido
        q["listas"] = [dict(l, ligada=True, bloco="esq_cima") if l["id"] == "agora" else dict(l, bloco="esq_meio") if l["id"] == "aseguir" else l for l in q["listas"]]
        q = Q.check(q)
        self.assertIn({"id": "agora", "titulo": "Acontecendo agora", "bloco": "esq_cima", "fixo": "agora"}, Q.board_pages(q, STATES, AREAS))
        self.assertTrue(next(l for l in Q.clear(q)["listas"] if l["id"] == "agora")["ligada"], "guardado ligado, continua ligado")

    def test_pela_ia(self):
        q, t = Q.do_change(None, {"lista": "Acontecendo agora", "ligada": True, "bloco": "meio_cima"}, STATES)
        self.assertEqual(t, "Quadro: «Acontecendo agora» no bloco «No alto, no meio»; «Acontecendo agora» ligada.")
        self.assertIn({"id": "agora", "titulo": "Acontecendo agora", "bloco": "meio_cima", "fixo": "agora"}, Q.board_pages(q, STATES, AREAS))
        for args, part in (({"lista": "agora", "sensores": ["sensor.cpu"]}, "não tem sensores"), ({"lista": "agora", "estilo": "cartoes"}, "tem o desenho dele"),
                            ({"lista": "Acontecendo agora", "apagar": True}, "não se apaga"), ({"lista": "agora", "novo_nome": "Agora"}, "não muda de nome")):
            with self.assertRaises(ValueError) as cm:
                Q.do_change(q, args, STATES)
            self.assertIn(part, str(cm.exception))
        txt = Q.text(None, STATES, AREAS)
        self.assertIn("Acontecendo agora, A seguir, Depois, Tarefas do dia, a Folha do MemorIA e o Placar são do CronologIA", txt)
        self.assertIn("com o Acontecendo agora num bloco, o A seguir fica sem ele", txt)
        self.assertIn("Centro (meio_meio, troca a cada 1 min):\n- Acontecendo agora (desligada): o CronologIA desenha, só na Tela cheia e só com algo acontecendo", txt)


class TestBoards177(unittest.TestCase):
    import datetime as _dt
    NOW = _dt.datetime(2026, 11, 30, 21, 0, tzinfo=_dt.timezone(_dt.timedelta(hours=-3)))
    HOME = [
        {"entity_id": "person.ana", "state": "home", "attributes": {"friendly_name": "Ana", "device_trackers": ["device_tracker.celular_ana"]}},
        {"entity_id": "person.beto", "state": "Trabalho", "attributes": {"friendly_name": "Beto", "device_trackers": ["device_tracker.fone_b"]}},
        {"entity_id": "sensor.celular_ana_next_alarm", "state": "2026-12-01T09:30:00+00:00", "attributes": {"device_class": "timestamp"}},
        {"entity_id": "sensor.fone_b_next_alarm", "state": "unavailable", "attributes": {}},
        {"entity_id": "sensor.tablet_next_alarm", "state": "2026-12-01T10:00:00+00:00", "attributes": {}},
        {"entity_id": "binary_sensor.mov_sala", "state": "on", "last_changed": "2026-11-30T23:55:00+00:00", "attributes": {"device_class": "motion", "friendly_name": "Movimento da sala"}},
        {"entity_id": "binary_sensor.pres_quarto", "state": "off", "attributes": {"device_class": "occupancy"}},
        {"entity_id": "switch.cafeteira", "state": "on", "attributes": {"friendly_name": "Cafeteira"}},
        {"entity_id": "fan.quarto", "state": "off", "attributes": {"friendly_name": "Ventilador"}},
        {"entity_id": "vacuum.robo", "state": "cleaning", "attributes": {"friendly_name": "Robô", "battery_level": 64}},
    ]
    MAP = {"binary_sensor.mov_sala": "Sala", "switch.cafeteira": "Cozinha"}

    def test_os_da_casa(self):
        self.assertEqual(Q.model_rows("presenca", self.HOME, self.MAP),
                         [{"nome": "Em casa", "valor": "1 de 2", "destaque": True}, {"nome": "Ana", "valor": "em casa", "tom": "hoje"}, {"nome": "Beto", "valor": "Trabalho"}])
        self.assertEqual(Q._movement(self.HOME, self.MAP, self.NOW), [{"nome": "Com movimento", "valor": "1 de 2", "destaque": True}, {"nome": "Sala", "valor": "há 5 min"}])
        self.assertEqual(Q.model_rows("ligados", self.HOME, self.MAP), [{"nome": "Ligados", "valor": "1 de 2", "destaque": True}, {"nome": "Cafeteira", "valor": "Cozinha"}])
        self.assertEqual(Q.model_rows("aspirador", self.HOME, {}), [{"nome": "Robô", "valor": "limpando · bateria 64%", "n": 64.0}])
        self.assertEqual(Q._wake_alarms(self.HOME, {}, self.NOW), [{"nome": "Ana", "valor": "amanhã 06:30"}],
                         "pelo rastreador da pessoa; o alarme de um aparelho sem pessoa (o tablet) e o sem hora ficam de fora")
        for t in ("presenca", "movimento", "ligados", "aspirador", "despertadores", "energia_hoje"):
            self.assertEqual(Q.model_rows(t, [], {}, {}), [], f"{t}: sem nada na casa, sem página")
        self.assertEqual(Q.model_rows("energia_hoje", [], {}, {"casa:energia_hoje": [{"nome": "Casa toda", "hoje": 8.4, "antes": 11.2, "un": "kWh"}]}),
                         [{"nome": "Casa toda", "valor": "8,4 kWh · ontem 11,2", "n": 8.4, "ref": 11.2}])

    def test_os_dos_apps(self):
        today = self._dt.date(2026, 11, 30)
        calendar = json.dumps({"eventos": [{"titulo": "Aniversário da Ana", "data": "2026-11-30"}, {"titulo": "Aniversário do Beto", "data": "2026-12-03"}]})
        self.assertEqual(Q._birthdays(calendar, today), [{"nome": "Aniversário da Ana", "valor": "hoje", "tom": "hoje", "cartao": {"ic": "evento"}},
                                                         {"nome": "Aniversário do Beto", "valor": "qui 03/12", "cartao": {"ic": "evento"}}])
        self.assertEqual(Q._birthdays(json.dumps({"eventos": []}), today), [{"nome": "Nenhum aniversário nesta semana", "valor": "", "nada": True}])
        accounts = json.dumps({"contas": [{"tipo": "fatura", "descricao": "Cartão Azul", "valor": 1234.5, "vencimento": "2026-12-01", "situacao": "a pagar"},
                                        {"tipo": "fatura", "descricao": "Cartão Verde", "valor": 80, "vencimento": "2026-11-28", "situacao": "atrasada"},
                                        {"tipo": "fixo", "descricao": "Internet", "valor": 99, "vencimento": "2026-12-02", "situacao": "a pagar"},
                                        {"tipo": "fatura", "descricao": "Paga", "valor": 1, "vencimento": "2026-11-20", "situacao": "paga"}]})
        self.assertEqual(Q._statements(accounts, today), [{"nome": "Cartão Azul", "valor": "R$ 1.234,50 · vence amanhã", "cartao": {"ic": "fatura"}},
                                                    {"nome": "Cartão Verde", "valor": "R$ 80,00 · atrasada", "tom": "atrasado", "cartao": {"ic": "fatura"}}])
        inv = json.dumps({"patrimonio": {"patrimonio": 50000}, "investimentos": [{"nome": "CDB", "valor_hoje": 1000, "de_quem": "meu"},
                                                                                {"nome": "Tesouro", "valor_hoje": 9000.5, "de_quem": "meu"},
                                                                                {"nome": "Do Beto", "valor_hoje": 99999, "de_quem": "Beto"}]})
        self.assertEqual(Q._investments(inv), [{"nome": "Patrimônio", "valor": "R$ 50.000,00", "destaque": True}, {"nome": "Tesouro", "valor": "R$ 9.000,50", "n": 9000.5},
                                                 {"nome": "CDB", "valor": "R$ 1.000,00", "n": 1000.0}])
        item_list = "Lista de compras (2 itens).\n- 2 × Arroz: mais barato no Mercado Bom, R$ 25,90 (Outro R$ 27,00); comprado 1 vez\n- Leite: sem preço na última busca"
        self.assertEqual(Q._shopping_list(item_list), [{"nome": "2 × Arroz", "valor": "R$ 25,90 cada · Mercado Bom", "cartao": {"ic": "compras"}}, {"nome": "Leite", "valor": "", "cartao": {"ic": "compras"}}])
        self.assertEqual(Q._shopping_list("A lista de compras está vazia."), [{"nome": "A lista está vazia", "valor": "", "nada": True}])
        # Com mais de uma, o preço é sempre o de cada uma, venha o total ao lado (o EconomIA de hoje) ou não (o de antes); o Parecido diz que é um
        item_list = ("- 3 × Café: mais barato no Amazon, R$ 9,00 (Mercado Sol R$ 14,00); esse é o preço de cada uma, e as 3 unidades dão R$ 27,00\n"
                     "- 3 × Arroz: mais barato no Mercado Sol, R$ 10,00\n- Asinha: mais barato no Atacado Norte, R$ 9,00; é um parecido: nenhuma loja tem o produto certo")
        self.assertEqual([(x["nome"], x["valor"]) for x in Q._shopping_list(item_list)], [
            ("3 × Café", "R$ 9,00 cada · Amazon"), ("3 × Arroz", "R$ 10,00 cada · Mercado Sol"), ("Asinha", "R$ 9,00 · Atacado Norte (parecido)")])
        # O nome com dois-pontos inteiro, e o preço sem a vírgula do «visto em»; a loja com vírgula no nome
        item_list = ("Lista de compras (4 itens).\n- 2 × Pilhas AA: em cartela: em Semanal; mais barato no Atacado Mar, R$ 4,89, visto em 21/12 (Outro R$ 5,00), 4 unidades\n"
                 "- Pilhas AA: em cartela: sem preço na última busca\n- Kit: arroz e feijão: sem lista; mais barato no Mercado Sol, Centro, R$ 1.234,56; comprado 1 vez\n"
                 "- Chá: um começo que não conheço")
        self.assertEqual([(x["nome"], x["valor"]) for x in Q._shopping_list(item_list)],
                         [("2 × Pilhas AA: em cartela", "R$ 4,89 cada · Atacado Mar"), ("Pilhas AA: em cartela", ""), ("Kit: arroz e feijão", "R$ 1.234,56 · Mercado Sol, Centro"), ("Chá", "")])
        summary = "3 títulos (Séries: 1 vendo).\nSéries em andamento:\n- s1 | Série Boa (2024) · série · vendo · parou em T2E3 · faltam 5\nEpisódios que saem nos próximos 14 dias:\n- 01/12: Outra"
        self.assertEqual(Q._continue(summary), [{"nome": "Série Boa", "valor": "parou em T2E3 · faltam 5", "cartao": {"ic": "serie"}}])
        self.assertEqual(Q._continue("A lista da casa está vazia."), [{"nome": "Nenhuma série em andamento", "valor": "", "nada": True}])
        for fn in (Q._birthdays, Q._statements, Q._investments, Q._shopping_list, Q._continue):
            self.assertEqual(fn(None), [], "o app fora: sem página")
        # pelos tipos do agora (FILTRO): as manutenções da CronologIA e as garantias do InventarIA
        apps = {"cronologia": {"linhas": [{"texto": "Filtro do ar", "detalhe": "venceu", "tom": "atrasado", "tipo": "manutencao"}, {"texto": "Remédio", "tipo": "remedio"}]},
                "inventario": {"linhas": [{"texto": "Geladeira", "detalhe": "garantia até 05/12", "tipo": "garantia"}]}}
        self.assertEqual([l["nome"] for l in Q.model_rows("manutencoes", [], {}, apps)], ["Filtro do ar"])
        self.assertEqual([l["nome"] for l in Q.model_rows("garantias", [], {}, apps)], ["Geladeira"])
        self.assertEqual(Q.model_rows("faturas", [], {}, {"gerencia:contas_a_pagar": accounts})[0]["nome"], "Cartão Azul")

    def test_o_codigo_com_traco_baixo_fica_guardado(self):
        """O limpar descartava os quadros prontos com «_» no código (Sem resposta e Casa em dia, da 1.72.0)."""
        q = Q.clear({"listas": [{"id": "sem_resposta", "pronta": "sem_resposta"}, {"id": "energia_hoje", "pronta": "energia_hoje"}]})
        self.assertEqual([l["id"] for l in q["listas"]][:2], ["sem_resposta", "energia_hoje"])
        q, t = Q.do_change(None, {"lista": "Lista de compras"}, [])
        self.assertIn("quadro pronto «Lista de compras» adicionado", t)
        self.assertIn("lista_compras", [l["id"] for l in Q.clear(q)["listas"]])


class TestGoals178(unittest.TestCase):
    """O quadro Metas, pelo gerencia_metas do GerencIA 1.117.0."""

    def test_metas(self):
        t = json.dumps({"metas": [
            {"ganha": "Sala VIP", "tipo": "investido", "pede": 50000, "tem": 20000, "falta": 30000, "pct": 40, "ja": False},
            {"ganha": "Anuidade grátis", "tipo": "gasto", "pede": 4000, "tem": 4100, "falta": 0, "pct": 100, "ja": True, "por": "mês"},
            {"ganha": "Ouro", "tipo": "milhas", "pede": 20000, "tem": 18000, "falta": 2000, "pct": 90, "ja": False, "programa": "Voa Mais"},
            {"ganha": "4 telas", "tipo": "plano", "pede": 45, "tem": 30, "falta": 15, "pct": 0, "ja": False, "por": "mês"},
            {"ganha": "Sem conta", "tipo": "investido", "pede": 1, "falta": 1, "pct": 0, "ja": False, "sem_como_saber": "a conta saiu"}]})
        self.assertEqual(Q._goals(t), [
            {"nome": "Anuidade grátis", "valor": "já dá", "tom": "hoje", "n": 100.0},
            {"nome": "Ouro · Voa Mais", "valor": "faltam 2000 qualificáveis", "n": 90.0},
            {"nome": "Sala VIP", "valor": "faltam R$ 30.000,00", "n": 40.0},
            {"nome": "4 telas", "valor": "R$ 15,00 a mais por mês"}])
        self.assertEqual(Q._goals(json.dumps({"metas": []})), [{"nome": "Nenhuma meta", "valor": "", "nada": True}])
        self.assertEqual(Q._goals(None), [], "o GerencIA fora, ou de antes (sem a ferramenta): sem página")
        self.assertEqual(Q.model_rows("metas", [], {}, {"gerencia:metas": t})[0]["nome"], "Anuidade grátis")
        self.assertEqual(Q.EXTRAS["metas"], (("gerencia", "metas", {}),))


class TestBoards179(unittest.TestCase):
    import datetime as _dt
    NOW = _dt.datetime(2026, 11, 30, 21, 0, tzinfo=_dt.timezone(_dt.timedelta(hours=-3)))
    HOME = [
        {"entity_id": "binary_sensor.fumaca_cozinha", "state": "off", "attributes": {"device_class": "smoke", "friendly_name": "Fumaça"}},
        {"entity_id": "binary_sensor.vaz_lav", "state": "on", "attributes": {"device_class": "moisture", "friendly_name": "Vazamento"}},
        {"entity_id": "sensor.co2_sala", "state": "1350", "attributes": {"device_class": "carbon_dioxide", "friendly_name": "CO2 sala"}},
        {"entity_id": "sensor.pm_quarto", "state": "8", "attributes": {"device_class": "pm25", "friendly_name": "PM quarto"}},
        {"entity_id": "sensor.speed_download", "state": "512.3", "attributes": {"unit_of_measurement": "Mbit/s", "friendly_name": "Download"}},
        {"entity_id": "sensor.speed_upload", "state": "8.42", "attributes": {"unit_of_measurement": "Mbit/s", "friendly_name": "Upload"}},
        {"entity_id": "sensor.speed_ping", "state": "12", "attributes": {"unit_of_measurement": "ms", "friendly_name": "Ping"}},
        {"entity_id": "person.ana", "state": "home", "attributes": {"friendly_name": "Ana", "device_trackers": ["device_tracker.cel_ana"]}},
        {"entity_id": "person.beto", "state": "home", "attributes": {"friendly_name": "Beto", "device_trackers": ["device_tracker.cel_b"]}},
        {"entity_id": "sensor.cel_ana_battery_level", "state": "15", "attributes": {}},
        {"entity_id": "sensor.cel_b_battery_level", "state": "80", "attributes": {}},
        {"entity_id": "sensor.cel_b_battery_state", "state": "charging", "attributes": {}},
        {"entity_id": "sensor.solo_samambaia", "state": "18", "attributes": {"device_class": "moisture", "friendly_name": "Samambaia"}},
        {"entity_id": "sensor.solo_cacto", "state": "40", "attributes": {"device_class": "moisture", "friendly_name": "Cacto"}},
        {"entity_id": "event.campainha_portao", "state": "2026-11-30T23:30:00+00:00", "attributes": {"device_class": "doorbell", "friendly_name": "Campainha do portão"}},
        {"entity_id": "sun.sun", "state": "below_horizon", "attributes": {"next_rising": "2026-12-01T08:05:00+00:00", "next_setting": "2026-12-01T22:40:00+00:00"}},
    ]
    MAP = {"binary_sensor.vaz_lav": "Lavanderia", "sensor.co2_sala": "Sala", "sensor.pm_quarto": "Quarto"}

    def test_os_da_casa(self):
        self.assertEqual(Q.model_rows("alertas", self.HOME, self.MAP),
                         [{"nome": "Alertas", "valor": "1", "destaque": True, "tom": "atrasado"}, {"nome": "Lavanderia", "valor": "vazamento", "tom": "atrasado"}])
        self.assertEqual(Q.model_rows("alertas", [dict(self.HOME[0])], {}), [{"nome": "Tudo certo", "valor": "1 sensor", "destaque": True}])
        self.assertEqual(Q.model_rows("ar_casa", self.HOME, self.MAP),
                         [{"nome": "Sala", "valor": "CO₂ 1350 ppm · ruim", "tom": "atrasado"}, {"nome": "Quarto", "valor": "PM2,5 8 µg/m³ · bom"}])
        self.assertEqual(Q.model_rows("internet", self.HOME, {}),
                         [{"nome": "Download", "valor": "512 Mbit/s"}, {"nome": "Upload", "valor": "8,4 Mbit/s"}, {"nome": "Ping", "valor": "12 ms"}])
        self.assertEqual(Q.model_rows("celulares", self.HOME, {}),
                         [{"nome": "Ana", "valor": "15%", "n": 15.0, "de": 100, "tom": "atrasado"}, {"nome": "Beto", "valor": "80% · carregando", "n": 80.0, "de": 100}])
        self.assertEqual(Q.model_rows("plantas", self.HOME, {}),
                         [{"nome": "Pedem água", "valor": "1 de 2", "destaque": True}, {"nome": "Samambaia", "valor": "18% · regar", "n": 18.0, "de": 100, "tom": "atrasado"}, {"nome": "Cacto", "valor": "40%", "n": 40.0, "de": 100}])
        self.assertEqual(Q._doorbell(self.HOME, {}, self.NOW), [{"nome": "Campainha do portão", "valor": "hoje 20:30"}])
        old = lambda st: Q._doorbell([{"entity_id": "binary_sensor.campainha", "state": st, "last_changed": self.NOW.isoformat(), "attributes": {"friendly_name": "Campainha"}}], {}, self.NOW)[0]["valor"]  # noqa: E731
        self.assertEqual((old("off")[:4], old("unavailable")), ("hoje", "sem resposta"), "a hora em que ela ficou sem sinal não é a do toque")
        self.assertEqual(Q._sun(self.HOME, {}, self.NOW), [{"nome": "Agora", "valor": "de noite", "destaque": True}, {"nome": "Nasce", "valor": "amanhã 05:05"},
                                                             {"nome": "Põe", "valor": "amanhã 19:40"}])
        for t in ("alertas", "ar_casa", "internet", "celulares", "plantas", "campainha", "sol", "agua_hoje", "energia_mes"):
            self.assertEqual(Q.model_rows(t, [], {}, {}), [], f"{t}: sem nada na casa, sem página")
        self.assertEqual(Q.model_rows("energia_mes", [], {}, {"casa:energia_mes": [{"nome": "Casa toda", "mes": 212.4, "un": "kWh", "reais": 201.78}]}),
                         [{"nome": "Casa toda", "valor": "212 kWh · R$ 201,78", "n": 212.4}])
        self.assertEqual(Q.model_rows("agua_hoje", [], {}, {"casa:agua_hoje": [{"nome": "Hidrômetro", "hoje": 312.0, "antes": 405.0, "un": "L"}]}),
                         [{"nome": "Hidrômetro", "valor": "312 L · ontem 405", "n": 312.0, "ref": 405.0}])

    def test_os_dos_apps(self):
        self.assertEqual(Q._exchange("Cotação de venda do Banco Central (PTAX):\n- Dólar: R$ 5,1234 (28/11)\n- Euro: R$ 5,9 (28/11)"),
                         [{"nome": "Dólar", "valor": "R$ 5,12"}, {"nome": "Euro", "valor": "R$ 5,90"}])
        ben = "Benefícios…\n\nMilhas (programa | de quem | saldo | nível | vencem | trocas que já dão):\nVoa Mais | Ana | 12.345 | Ouro | 1.000 em 2026-12-15 | -\nOutro | - | 500 | - | - | -"
        self.assertEqual(Q._miles(ben), [{"nome": "Voa Mais · Ana", "valor": "12.345 milhas · vencem 1.000 em 15/12"}, {"nome": "Outro", "valor": "500 milhas"}])
        sales = json.dumps({"a_venda": [{"nome": "Bicicleta", "preco_pedido": 800}, {"nome": "Mesa"}], "total_a_venda": 2, "soma_pedida": 800})
        self.assertEqual(Q._on_sale(sales), [{"nome": "À venda", "valor": "2 · R$ 800,00", "destaque": True}, {"nome": "Bicicleta", "valor": "R$ 800,00"},
                                              {"nome": "Mesa", "valor": "sem preço"}])
        i_want = "3 títulos:\n- f1 | Um Filme (2024) · filme · quero ver\n- s1 | Uma Série · série · quero ver\n- j1 | Um Jogo (2025) · jogo · quero jogar"
        self.assertEqual(Q._want_to_see(i_want), [{"nome": "Um Filme", "valor": "filme · 2024", "cartao": {"ic": "filme"}}, {"nome": "Uma Série", "valor": "série", "cartao": {"ic": "serie"}}])
        today = self._dt.date(2026, 11, 30)
        calendar = json.dumps({"eventos": [{"titulo": "Dentista", "data": "2026-12-01", "inicio": "15:00"}, {"titulo": "Feriado", "data": "2026-12-01", "dia_todo": True},
                                         {"titulo": "Depois", "data": "2026-12-02", "inicio": "09:00"}]})
        self.assertEqual(Q._tomorrow(calendar, today), [{"nome": "Feriado", "valor": "dia todo", "cartao": {"ic": "evento"}}, {"nome": "Dentista", "valor": "15:00", "cartao": {"ic": "evento"}}])
        self.assertEqual(Q.EXTRAS["amanha"][0][3], "cronologia:agenda_amanha", "a agenda de amanhã é guardada à parte da dos aniversários")
        expenses = json.dumps({"mes": "2026-11", "total": 1500, "categorias": [{"nome": "Mercado", "valor": 900}, {"nome": "Casa", "valor": 600}]})
        self.assertEqual(Q._expenses_month(expenses), [{"nome": "Total", "valor": "R$ 1.500,00", "destaque": True}, {"nome": "Mercado", "valor": "R$ 900,00", "n": 900.0},
                                                 {"nome": "Casa", "valor": "R$ 600,00", "n": 600.0}])
        sig = json.dumps({"total_mes": 89.8, "assinaturas": [{"nome": "Filmes Mais", "valor_mes": 49.9, "dia": 12, "plano": "Família"}, {"nome": "Música", "valor_mes": 39.9}]})
        self.assertEqual(Q._subscriptions(sig), [{"nome": "Por mês", "valor": "R$ 89,80", "destaque": True}, {"nome": "Filmes Mais · Família", "valor": "R$ 49,90 · dia 12", "n": 49.9},
                                               {"nome": "Música", "valor": "R$ 39,90", "n": 39.9}])
        promo = json.dumps({"itens": [{"produto": "Arroz 5 kg", "loja": "Mercado Bom", "preco": 22.9, "preco_normal": 27.5}]})
        self.assertEqual(Q._promotions(promo), [{"nome": "Arroz 5 kg", "valor": "R$ 22,90 · Mercado Bom · era R$ 27,50 (−17%)", "cartao": {"ic": "compras"}}])
        people_list = json.dumps({"pessoas": [{"nome": "Ana", "pendentes": 7, "atrasadas": 2, "hoje": 1}, {"nome": "Beto", "pendentes": 1, "atrasadas": 0}],
                              "da_casa": {"pendentes": 10, "atrasadas": 0}})
        self.assertEqual(Q._per_person(people_list), [{"nome": "Ana", "valor": "7 pendentes · 2 atrasadas", "n": 7, "tom": "atrasado"},
                                                  {"nome": "Beto", "valor": "1 pendente", "n": 1}, {"nome": "Da casa", "valor": "10 pendentes", "n": 10}])
        reminders_in = json.dumps({"hoje": [{"bloco": "Treino", "hora": "07:00", "passou": True}, {"bloco": "Jantar", "hora": "19:00", "titulo": "Cardápio", "passou": False}]})
        self.assertEqual(Q._reminders(reminders_in), [{"nome": "Jantar · Cardápio", "valor": "19:00", "cartao": {"ic": "bloco"}},
                                             {"nome": "Treino", "valor": "07:00 · passou", "cartao": {"ic": "bloco"}}])
        for fn in (Q._exchange, Q._miles, Q._on_sale, Q._want_to_see, Q._tomorrow, Q._expenses_month, Q._subscriptions, Q._promotions, Q._per_person, Q._reminders):
            self.assertEqual(fn(None), [], f"{fn.__name__}: o app fora, ou de antes (sem a ferramenta): sem página")


class TestBoards181(unittest.TestCase):
    """Rondas para fazer, Gás de hoje, Energia solar, Benefícios, Gastos fora do padrão, Cupons, Por onde começar, Próximos 7 dias, Quero jogar e
    Quero ler."""

    def test_no_catalogo_com_icone_e_leitura(self):
        new_ones = ["rondas", "gas_hoje", "solar", "beneficios", "fora_padrao", "cupons", "comece", "semana", "quero_jogar", "quero_ler"]
        i = [m[0] for m in Q.BOARD_MODELS].index("rondas")
        self.assertEqual([m[0] for m in Q.BOARD_MODELS][i:i + 10], new_ones)
        self.assertLessEqual(len(Q.BOARD_MODELS), Q.MAX_LIST_COUNT)
        for t in new_ones:
            self.assertIn(t, Q.IC_PAGE, t)
        self.assertEqual(Q.EXTRAS["semana"][0][3], "cronologia:agenda_semana")
        self.assertEqual((Q.EXTRAS["quero_jogar"][0][2]["tipo"], Q.EXTRAS["quero_ler"][0][2]["tipo"]), ("jogo", "livro"))
        self.assertEqual(Q.EXTRAS["beneficios"][0][:2], Q.EXTRAS["milhas"][0][:2], "a mesma leitura das Milhas")

    def test_os_da_casa_e_as_rondas(self):
        self.assertEqual(Q.model_rows("gas_hoje", [], {}, {"casa:gas_hoje": [{"nome": "Medidor de gás", "hoje": 0.42, "antes": 0.55, "un": "m³"}]}),
                         [{"nome": "Medidor de gás", "valor": "0,4 m³ · ontem 0,6", "n": 0.42, "ref": 0.55}])
        self.assertEqual(Q.model_rows("solar", [], {}, {"casa:solar": {"gerado": 18.4, "para_rede": 6.1, "da_rede": 4.3, "un": "kWh"}}),
                         [{"nome": "Gerado hoje", "valor": "18,4 kWh", "destaque": True}, {"nome": "Usado do sol", "valor": "12,3 kWh", "n": 12.3},
                          {"nome": "Foi para a rede", "valor": "6,1 kWh", "n": 6.1}, {"nome": "Veio da rede", "valor": "4,3 kWh", "n": 4.3}])
        self.assertEqual(Q._solar({"gerado": 2.0, "un": "kWh"}), [{"nome": "Gerado hoje", "valor": "2 kWh", "destaque": True}], "sem a rede")
        self.assertEqual((Q._solar(None), Q._solar({})), ([], []), "sem painel solar: sem página")
        prefs = {"energy_sources": [{"type": "solar", "stat_energy_from": "sensor.solar"},
                                    {"type": "grid", "flow_from": [{"stat_energy_from": "sensor.rede_in"}], "flow_to": [{"stat_energy_to": "sensor.rede_out"}]},
                                    {"type": "grid", "stat_energy_from": "sensor.rede2_in", "stat_energy_to": "sensor.rede2_out"}, "lixo"]}
        self.assertEqual(Q.solar_sources(prefs), (["sensor.solar"], ["sensor.rede_in", "sensor.rede2_in"], ["sensor.rede_out", "sensor.rede2_out"]))
        self.assertEqual(Q.solar_sources(None), ([], [], []))
        r = [{"ronda": "casa", "nome": "Ronda da casa", "onde": "Cozinha", "dias": 34, "prazo": 30},
             {"ronda": "semana", "nome": "Ronda da semana", "onde": "", "dias": None, "prazo": 7},
             {"ronda": "casa", "nome": "Ronda da casa", "onde": "Sala", "dias": 1, "prazo": 0}]
        self.assertEqual(Q.model_rows("rondas", [], {}, {"correria:rondas": r}),
                         [{"nome": "Ronda da semana", "valor": "nunca feita", "tom": "atrasado", "cartao": {"ic": "tarefa"}},
                          {"nome": "Ronda da casa · Cozinha", "valor": "há 34 dias", "tom": "atrasado", "cartao": {"ic": "tarefa"}},
                          {"nome": "Ronda da casa · Sala", "valor": "há 1 dia", "tom": "atrasado", "cartao": {"ic": "tarefa"}}])
        self.assertEqual(Q._rounds([]), [{"nome": "Nenhuma ronda atrasada", "valor": "", "nada": True}])
        self.assertEqual(Q._rounds(None), [], "as Rondas desligadas: sem página")

    def test_os_dos_apps(self):
        ben = ("Benefícios (nome | de onde | o que é | situação):\nCrédito | Cartão Exemplo | - | sobra R$ 30,00 de R$ 50,00, até 2026-12-10\n"
               "Cashback | Banco Exemplo | - | sobra R$ 5,00 de R$ 10,00, até 2026-11-01 (vencido)\n\n"
               "Milhas (programa | de quem | saldo | nível | vencem | trocas que já dão):\nProg | Ana | 1.000 | - | - | -")
        self.assertEqual(Q._benefits(ben), [{"nome": "Crédito", "valor": "sobra R$ 30,00 de R$ 50,00, até 10/12/2026", "cartao": {"ic": "beneficio"}},
                                              {"nome": "Cashback", "valor": "sobra R$ 5,00 de R$ 10,00, até 01/11/2026", "tom": "atrasado", "cartao": {"ic": "beneficio"}}])
        self.assertEqual(Q._benefits("Milhas (programa | de quem | saldo | nível | vencem | trocas que já dão):\nProg | Ana | 1.000 | - | - | -"),
                         [{"nome": "Nenhum benefício", "valor": "", "nada": True}], "só milhas")
        outside = ("Fora do padrão nos gastos de novembro de 2026 (até o dia 30): 3.\nMais caro que o costume (1):\n"
                "- Mercado: R$ 980,00 (a média de 3 meses é R$ 700,00; +R$ 280,00, +40%)\nParece repetido (1):\n- Padaria: Centro: 2 vezes de R$ 18,50 em 28/11/2026\n"
                "Compra grande, fora do costume (1):\n- Geladeira: R$ 4.000,00 em 20/11/2026 (uma compra de costume fica perto de R$ 80,00)")
        self.assertEqual(Q._off_default(outside), [{"nome": "Mercado", "valor": "R$ 980,00 · +40%", "cartao": {"ic": "aviso"}},
                                                {"nome": "Padaria: Centro", "valor": "2 vezes de R$ 18,50 em 28/11/2026", "cartao": {"ic": "aviso"}},
                                                {"nome": "Geladeira", "valor": "R$ 4.000,00 em 20/11/2026", "cartao": {"ic": "aviso"}}])
        self.assertEqual(Q._off_default("Nada fora do padrão nos gastos de novembro de 2026 (até o dia 30)."), [{"nome": "Nada fora do padrão", "valor": "", "nada": True}])
        coup = ("Cupons válidos:\n- Loja Exemplo: R$ 20 de desconto (código BEMVINDO20) (Acima de R$ 200) até 15/12/2026\n"
               "- Outra Loja: Frete grátis, guardado pela pessoa")
        self.assertEqual(Q._coupons(coup), [{"nome": "Loja Exemplo · R$ 20 de desconto", "valor": "BEMVINDO20 · até 15/12", "cartao": {"ic": "beneficio"}},
                                          {"nome": "Outra Loja · Frete grátis", "valor": "", "cartao": {"ic": "beneficio"}}])
        self.assertEqual(Q._coupons("Nenhum cupom válido nas lojas acompanhadas."), [{"nome": "Nenhum cupom válido", "valor": "", "nada": True}])
        with_ = "Comece por aqui (escolhidas pela IA hoje):\n- Trocar o filtro (da cozinha) (Casa; id todo.casa:1): atrasada\n- Regar (Jardim; id todo.j:2)"
        self.assertEqual(Q._begin(with_), [{"nome": "Trocar o filtro (da cozinha)", "valor": "Casa", "cartao": {"ic": "tarefa"}},
                                          {"nome": "Regar", "valor": "Jardim", "cartao": {"ic": "tarefa"}}])
        self.assertEqual([Q._begin(t)[0]["nome"] for t in ("As tarefas que a IA escolheu (hoje) já foram feitas. Abra o Agora.",
                                                            "Nenhuma tarefa pendente nas listas ativas: nada para escolher.",
                                                            "A IA ainda não escolheu por onde começar: abra o Agora no ResolvIA.")],
                         ["Tudo feito", "Nenhuma tarefa pendente", "Nada escolhido ainda"])
        import datetime as dt
        today = dt.date(2026, 11, 30)
        without = json.dumps({"eventos": [{"titulo": "Hoje", "data": "2026-11-30", "inicio": "10:00"},
                                      {"titulo": "Vitamina", "data": "2026-12-01", "inicio": "08:00", "modelo": "Remédio"},
                                      {"titulo": "Dentista", "data": "2026-12-02", "inicio": "09:30"},
                                      {"titulo": "Aniversário da Ana", "data": "2026-12-01", "dia_todo": True},
                                      {"titulo": "Conta de luz", "data": "2026-12-05", "modelo": "Conta a pagar", "dia_todo": True}]})
        self.assertEqual(Q._week(without, today), [{"nome": "Aniversário da Ana", "valor": "amanhã", "cartao": {"ic": "evento"}},
                                                {"nome": "Dentista", "valor": "qua 02/12 · 09:30", "cartao": {"ic": "evento"}},
                                                {"nome": "Conta de luz", "valor": "sáb 05/12", "cartao": {"ic": "evento"}}])
        self.assertEqual(Q._week(json.dumps({"eventos": []}), today), [{"nome": "Nada marcado nos próximos dias", "valor": "", "nada": True}])
        od = ("3 títulos:\n- j1 | Jogo Exemplo (2025) · jogo · quero jogar\n- f1 | Filme (2024) · filme · quero ver\n"
              "- l1 | Livro Exemplo (2023) · livro · quero ler · Autora Exemplo")
        self.assertEqual(Q.model_rows("quero_jogar", [], {}, {"odisseia:buscar_jogos": od}), [{"nome": "Jogo Exemplo", "valor": "2025", "cartao": {"ic": "jogo"}}])
        self.assertEqual(Q.model_rows("quero_ler", [], {}, {"odisseia:buscar_livros": od}), [{"nome": "Livro Exemplo", "valor": "Autora Exemplo", "cartao": {"ic": "livro"}}])
        self.assertEqual(Q.model_rows("quero_ler", [], {}, {"odisseia:buscar_livros": "0 títulos."}), [{"nome": "Nada em Quero ler", "valor": "", "nada": True}])
        for fn in (Q._benefits, Q._off_default, Q._coupons, Q._begin, Q._week, Q._i_want("jogo", "x")):
            self.assertEqual(fn(None), [], "o app fora, ou de antes (sem a ferramenta): sem página")


class TestBoards181OnServer(Base):
    """A Energia solar pelas estatísticas do Home Assistant, as Rondas para fazer do aviso das rondas e as leituras guardadas com nome (a mesma
    ferramenta, outros argumentos)."""

    def test_solar_rondas_e_extras(self):
        import unittest.mock as mock
        stale = (S.TOKEN, S.APPS.item_list, S.APPS.use)
        S.TOKEN = "x"
        S._solar_cache.update(t=0.0, v=None)
        S._extras_cache.clear()
        try:
            prefs = {"energy_sources": [{"type": "solar", "stat_energy_from": "sensor.solar"}, {"type": "grid", "flow_to": [{"stat_energy_to": "sensor.out"}]}]}
            with mock.patch.object(S, "energy_prefs", return_value=(prefs, {})), \
                    mock.patch.object(S.ws_ha, "ask", return_value={"sensor.solar": [{"change": 12.5}], "sensor.out": [{"change": 3.25}]}) as ws:
                self.assertEqual(S.solar_board(), {"gerado": 12.5, "un": "kWh", "para_rede": 3.25})
                cmd = ws.call_args[0][2]
                self.assertEqual((cmd["period"], cmd["statistic_ids"]), ("day", ["sensor.solar", "sensor.out"]))
                S.solar_board()
                self.assertEqual(ws.call_count, 1, "guardado")
            S._solar_cache.update(t=0.0, v=None)
            with mock.patch.object(S, "energy_prefs", return_value=({"energy_sources": [{"type": "grid"}]}, {})):
                self.assertIsNone(S.solar_board(), "sem painel solar: nada")
            S._solar_cache.update(t=0.0, v=None)
            with mock.patch.object(S, "energy_prefs", return_value=(prefs, {})), mock.patch.object(S.ws_ha, "ask", side_effect=OSError("fora")):
                self.assertIsNone(S.solar_board(), "o Home Assistant fora: nada")
            behind = [{"ronda": "casa", "nome": "Ronda da casa", "onde": "Sala", "dias": 40, "prazo": 30}]
            with mock.patch.dict(S.STATE, {"rondas_atrasadas": behind}):
                with mock.patch.object(S, "enabled_rounds", return_value=True):
                    self.assertEqual(S.rounds_board(), behind)
                with mock.patch.object(S, "enabled_rounds", return_value=False):
                    self.assertIsNone(S.rounds_board(), "as Rondas desligadas: sem página")
            S.APPS.item_list = lambda: [{"app": "odisseia", "nome": "OdisseIA"}]
            S.APPS.use = lambda a, name, args, person, client, timeout=0, maximum=0: f"{name} {args.get('tipo') or '-'}"
            self.assertEqual(S.extras_board(["quero_ver", "quero_jogar", "quero_ler"]),
                             {"odisseia:buscar": "buscar -", "odisseia:buscar_jogos": "buscar jogo", "odisseia:buscar_livros": "buscar livro"})
        finally:
            S.TOKEN, S.APPS.item_list, S.APPS.use = stale
            S._solar_cache.update(t=0.0, v=None)
            S._extras_cache.clear()


class TestPreview183(Base):
    """POST /api/quadro/previa, a página de uma lista só, com o que está escolhido na janela, sem gravar nada."""

    def setUp(self):
        super().setUp()
        self.addCleanup(S.APPS._tool_def.clear)

    def preview_data(self, item_list):
        st, r = request_url(self.url + "/api/quadro/previa", "POST", {"lista": item_list}, hdr=self.HDR)
        return st, json.loads(r)

    def test_um_quadro_pronto_em_linhas_e_em_cartoes(self):
        before = json.dumps(S.load_config(), sort_keys=True)
        st, r = self.preview_data({"nome": "Clima da casa", "pronta": "clima", "sensores": [], "estilo": "linhas", "colunas": 1})
        self.assertEqual(st, 200)
        p = r["pagina"]
        self.assertEqual((p["id"], p["titulo"], p["linhas"][0]["nome"], p["linhas"][0]["valor"]), ("clima", "Clima da casa", "Sala", "23,4 °C"))
        self.assertNotIn("estilo", p, "em linhas, numa coluna: o de sempre")
        st, r = self.preview_data({"pronta": "clima", "estilo": "cartoes", "colunas": 3})
        p = r["pagina"]
        self.assertEqual((p["estilo"], p["ic"], p["colunas"], p["linhas"][0]["cartao"]["grande"]), ("cartoes", "temperatura", 3, "23,4°"))
        st, r = self.preview_data({"pronta": "clima", "estilo": "cartoes", "colunas": 1})
        self.assertEqual((r["pagina"]["estilo"], r["pagina"]["colunas"]), ("cartoes", 1), "cartões numa coluna: o 1 vai")
        st, r = self.preview_data({"pronta": "saldo", "estilo": "linhas", "colunas": 2})
        self.assertEqual((r["pagina"]["titulo"], r["pagina"]["colunas"], r["pagina"]["linhas"][0]["valor"]), ("Saldo e mês", 2, "R$ 3.240,50"),
                         "um quadro de app, pelo mesmo que os Gráficos leem")
        self.assertEqual(json.dumps(S.load_config(), sort_keys=True), before, "a prévia não grava nada")

    def test_meus_sensores_e_as_prontas(self):
        st, r = self.preview_data({"nome": "  Rede  ", "sensores": [{"id": "sensor.roteador_cpu"}, {"id": "sensor.roteador_clientes", "nome": "Clientes"}]})
        self.assertEqual(r["pagina"]["titulo"], "Rede")
        self.assertEqual(r["pagina"]["linhas"], [{"nome": "Roteador Uso do CPU", "valor": "20%"}, {"nome": "Clientes", "valor": "12"}])
        st, r = self.preview_data({"nome": "", "sensores": [{"id": "sensor.roteador_cpu"}]})
        self.assertEqual(r["pagina"]["titulo"], "Novo quadro", "ainda sem nome, a prévia já aparece")
        st, r = self.preview_data({"nome": "Rede", "sensores": []})
        self.assertEqual((r["exemplo"], r["pagina"]["exemplo"], r["pagina"]["titulo"]), (True, True, "Rede"),
                         "1.89.0: sem sensores ainda, o exemplo com os sensores da casa inventada")
        st, r = self.preview_data({"pronta": "energia", "sensores": []})
        self.assertEqual((r["pagina"]["energia"]["valor"], [l["nome"] for l in r["pagina"]["linhas"]]), ("1,35 kW", ["Agora", "Chuveiro", "Geladeira", "TV da sala"]),
                         "a Energia agora no Automático: os aparelhos da Energia do Home Assistant, com o total da rosca")
        st, r = self.preview_data({"pronta": "energia", "sensores": [{"id": "sensor.geladeira_potencia"}]})
        self.assertEqual([l["nome"] for l in r["pagina"]["linhas"]], ["Agora", "Geladeira"], "só os escolhidos")
        st, r = self.preview_data({"pronta": "tempo"})
        self.assertEqual((r["pagina"]["tempo"]["agora"]["texto"], len(r["pagina"]["tempo"]["dias"])), ("Parcialmente nublado", 5))
        self.assertEqual(self.preview_data({"pronta": "aseguir"})[1]["pagina"], {"id": "aseguir", "titulo": "A seguir", "bloco": "esq_cima", "fixo": "aseguir"},
                         "o que só a Tela cheia da CronologIA desenha vai como fixo")
        self.assertEqual(self.preview_data({"pronta": "agora"})[1]["pagina"], {"id": "agora", "titulo": "Acontecendo agora", "bloco": "meio_meio", "fixo": "agora"},
                         "1.84.0: o Acontecendo agora também, mesmo desligado (a prévia mostra a lista da janela)")
        _st, r = self.preview_data({"pronta": "luzes"})
        self.assertTrue(r["exemplo"], "1.89.0: nenhuma luz acesa agora: as da casa inventada")
        self.assertIn("Luz da sala", [l["nome"] for l in r["pagina"]["linhas"]])

    def test_o_placar_pela_cronologia(self):
        from tests.test_rounds import tool_def
        st, r = self.preview_data({"pronta": "placar"})
        self.assertEqual((r["exemplo"], r["pagina"]["placar"]["lider"]), (True, "Ana"), "1.89.0: sem a CronologIA ligada, o placar de exemplo")
        chrono = self.enable("cronologia", "CronologIA", [tool_def("agora")], {
            "agora": {"linhas": [{"texto": "Vitamina D"}], "placar": {"periodo": {"nome": "23 a 29 de nov"}, "pontos": {"Ana": 42, "Beto": 30}, "lider": "Ana"}}})
        other = self.enable("gerencia", "GerencIA", [tool_def("agora")], {"agora": {"linhas": []}})
        _st, r = self.preview_data({"pronta": "placar", "tamanho": "compacto"})
        p = r["pagina"]
        self.assertEqual((p["tamanho"], p["placar"]["pessoas"], p["placar"]["lider"]), ("compacto", [{"nome": "Ana", "pontos": 42}, {"nome": "Beto", "pontos": 30}], "Ana"))
        self.assertNotIn("tamanho", self.preview_data({"pronta": "placar", "tamanho": "conforto"})[1]["pagina"])
        self.assertEqual(([c["nome"] for c in chrono.done], other.done), (["agora", "agora"], []), "pergunta só à CronologIA")

    def test_o_que_nao_vale(self):
        for item_list, part in (({"pronta": "clima", "estilo": "grade"}, "linhas ou cartões"), ({"pronta": "clima", "colunas": 4}, "Colunas: 1, 2 ou 3"),
                             ({"pronta": "placar", "tamanho": "enorme"}, "conforto ou compacto"), ({"pronta": "nao_existe"}, "não existe"),
                             ({"pronta": ["clima"]}, "não existe"), ({"pronta": {"x": 1}}, "não existe"), ({"pronta": 7}, "não existe"),  # Era 500
                             ({"nome": "Rede", "sensores": [{"id": "não é um sensor"}]}, "não é um sensor"),
                             ({"pronta": "energia", "sensores": ["light.sala"]}, "só sensores de potência"), ("x", "formato")):
            st, r = self.preview_data(item_list)
            self.assertEqual(st, 400, item_list)
            self.assertIn(part, r["erro"], item_list)
        S.write_config({"quadros_on": False})
        st, r = self.preview_data({"pronta": "clima"})
        self.assertEqual((st, r["erro"]), (400, S.DISABLED_BOARDS), "os Quadros desligados")

    def test_1_89_todo_quadro_sem_nada_tem_o_exemplo(self):
        """Todo tipo de quadro, sem nada na casa, ganha a página com a casa inventada."""
        import unittest.mock as mock
        before = json.dumps(S.load_config(), sort_keys=True)
        with mock.patch.object(S, "_board_of", return_value=[]):  # a casa sem nada para nenhum quadro
            for t in [None] + [m[0] for m in Q.BOARD_MODELS] + [p[0] for p in Q.READY_LIST]:
                st, r = self.preview_data({"nome": "X", **({"pronta": t} if t else {}), "sensores": []})
                self.assertEqual((st, r.get("exemplo")), (200, True), t)
                self.assertTrue(r["pagina"]["exemplo"], t)
                if t not in Q.RECURRINGS and t not in ("tempo", "fotos", "nasa"):  # As Fotos, uma paisagem desenhada
                    self.assertTrue(r["pagina"].get("linhas") or r["pagina"].get("placar"), t)
        self.assertEqual(json.dumps(S.load_config(), sort_keys=True), before, "o exemplo não grava nada")
        with mock.patch.object(S, "board_sample", return_value=None):
            self.assertEqual(self.preview_data({"nome": "Rede", "sensores": []}), (200, {"vazio": "Nada para mostrar agora."}), "sem o exemplo: o de antes")
        st, r = self.preview_data({"pronta": "clima"})
        self.assertNotIn("exemplo", r, "com o que mostrar, a casa de verdade")

    def test_1_134_2_so_o_nada_tambem_mostra_o_exemplo(self):
        """O quadro que só diz que não há nada (Nenhuma promoção agora) mostra o exemplo."""
        import unittest.mock as mock
        nothing_val = lambda t: [{"id": t, "titulo": "X", "bloco": 1, "linhas": [Q._nothing("Nenhuma promoção agora")]}]  # noqa: E731
        for t in [m[0] for m in Q.BOARD_MODELS] + [p[0] for p in Q.READY_LIST]:
            with mock.patch.object(S, "_board_of", return_value=nothing_val(t)):
                st, r = self.preview_data({"nome": "X", "pronta": t})
            self.assertEqual((st, r.get("exemplo")), (200, True), t)
            self.assertFalse(Q.only_nothing(r["pagina"]), f"{t}: o exemplo tem o que mostrar")
        self.assertEqual(Q._promotions(json.dumps({"itens": []})), [{"nome": "Nenhuma promoção agora", "valor": "", "nada": True}])
        middle = [{"id": "saude", "titulo": "X", "bloco": 1, "linhas": Q._home_health({"nota": 90, "linhas": []})}]
        with mock.patch.object(S, "_board_of", return_value=middle):
            st, r = self.preview_data({"nome": "X", "pronta": "saude"})
        self.assertNotIn("exemplo", r, "com a nota de verdade e o nada: a casa de verdade")
        self.assertEqual(r["pagina"]["linhas"][0]["valor"], "90 de 100")
        self.assertFalse(Q.only_nothing({"linhas": []}) or Q.only_nothing(None) or Q.only_nothing({"linhas": [Q._nothing("x")], "placar": {"a": 1}}))


class TestBoards1117(unittest.TestCase):
    """Horas do mês (o gerencia_horas) e Contas de hoje e amanhã (a mesma leitura das Faturas do cartão). Tudo inventado."""
    HOURS = ("Salário por hora: R$ 50,00 a hora, estimativa de 160 h por mês, no fixo Salário Exemplo (f1).\n"
             "Horas de dezembro: 52,5 h em 9 de 22 dias úteis, 5,8 h por dia útil.\n"
             "Previsão do mês: 128 h (pela média), R$ 6.400,00 no salário de dezembro (entra em 05/01/2027).\n"
             "Lançadas:\n- seg 01/12: 8 h · id: h1")

    def test_no_catalogo(self):
        i = [m[0] for m in Q.BOARD_MODELS].index("horas")  # A Saúde da casa veio depois
        self.assertEqual([m[0] for m in Q.BOARD_MODELS][i:i + 2], ["horas", "contas_hoje"])
        self.assertEqual([m[3] for m in Q.BOARD_MODELS][i:i + 2], ["gerencia", "gerencia"])
        self.assertLessEqual(len(Q.BOARD_MODELS) + len(Q.READY_LIST), Q.MAX_LIST_COUNT)
        self.assertEqual((Q.IC_PAGE["horas"], Q.IC_PAGE["contas_hoje"]), ("horas", "conta"))
        self.assertEqual((Q.VIS["horas"], Q.VIS["contas_hoje"]), ("numeros", "lista"))
        self.assertEqual(Q.EXTRAS["horas"], (("gerencia", "horas", {}),))
        self.assertEqual(Q.EXTRAS["contas_hoje"], Q.EXTRAS["faturas"], "a mesma leitura das Faturas do cartão")
        self.assertIn("horas: 'clock', contas_hoje: 'receipt'", screen_source(), "o ícone de cada um no Novo quadro")

    def test_a_previa_das_horas(self):
        self.assertEqual([x["nome"] for x in S.board_sample({"pronta": "horas"}, "horas")["linhas"]], ["Horas lançadas", "Dias úteis", "Por dia útil", "Previsão do mês", "No salário"])

    def test_horas(self):
        self.assertEqual(Q.model_rows("horas", [], {}, {"gerencia:horas": self.HOURS}),
                         [{"nome": "Horas lançadas", "valor": "52,5 h", "destaque": True}, {"nome": "Dias úteis", "valor": "9 de 22"},
                          {"nome": "Por dia útil", "valor": "5,8 h"}, {"nome": "Previsão do mês", "valor": "128 h"},
                          {"nome": "No salário", "valor": "R$ 6.400,00 · entra 05/01"}])
        without = "Horas de dezembro: 0 h em 1 de 22 dias úteis.\nPrevisão do mês: 160 h (pela estimativa), R$ 8.000,00 no salário de dezembro."
        self.assertEqual(Q._hours(without), [{"nome": "Horas lançadas", "valor": "0 h", "destaque": True}, {"nome": "Dias úteis", "valor": "1 de 22"},
                                         {"nome": "Previsão do mês", "valor": "160 h"}, {"nome": "No salário", "valor": "R$ 8.000,00"}],
                         "sem média e sem o dia em que entra")
        disabled = "O Salário por hora está desligado (Mais › Configurações › Integrações). Com ele, um fixo de recebimento vem das horas lançadas."
        self.assertEqual((Q._hours(disabled), Q._hours(None), Q._hours("")), ([], [], []), "desligado no GerencIA ou sem a ferramenta: sem página")

    def test_contas_de_hoje_e_amanha(self):
        accounts = {"hoje": "2026-12-13", "contas": [
            {"tipo": "conta", "descricao": "Luz Exemplo", "valor": 187.4, "vencimento": "2026-12-13", "situacao": "a pagar"},
            {"tipo": "fatura", "descricao": "Cartão Exemplo", "valor": 900, "vencimento": "2026-12-14", "situacao": "a pagar"},
            {"tipo": "fixo", "descricao": "Água Exemplo", "valor": 80, "vencimento": "2026-12-02", "situacao": "atrasada"},
            {"tipo": "conta", "descricao": "Já paga", "valor": 10, "vencimento": "2026-12-13", "situacao": "paga"},
            {"tipo": "conta", "descricao": "Depois", "valor": 10, "vencimento": "2026-12-20", "situacao": "a pagar"},
            {"tipo": "conta", "descricao": "Sem data", "valor": 10, "vencimento": "", "situacao": "a pagar"}, "lixo"]}
        self.assertEqual(Q.model_rows("contas_hoje", [], {}, {"gerencia:contas_a_pagar": json.dumps(accounts)}),
                         [{"nome": "Água Exemplo", "valor": "R$ 80,00 · atrasada", "tom": "atrasado", "cartao": {"ic": "conta"}},
                          {"nome": "Luz Exemplo", "valor": "R$ 187,40 · vence hoje", "tom": "hoje", "cartao": {"ic": "conta"}},
                          {"nome": "Cartão Exemplo", "valor": "R$ 900,00 · vence amanhã", "cartao": {"ic": "fatura"}}])
        yesterday = {"contas": [{"tipo": "conta", "descricao": "Gás Exemplo", "valor": 50, "vencimento": "2026-12-12", "situacao": "a pagar"}]}
        self.assertEqual(Q._bills_today(json.dumps(yesterday), today=Q.datetime.date(2026, 12, 13)),
                         [{"nome": "Gás Exemplo", "valor": "R$ 50,00 · atrasada", "tom": "atrasado", "cartao": {"ic": "conta"}}], "venceu ontem: atrasada")
        self.assertEqual(Q._bills_today(json.dumps({"hoje": "x", "contas": []})), [{"nome": "Nenhuma conta para hoje ou amanhã", "valor": "", "nada": True}])
        many_list = {"hoje": "2026-12-13", "contas": [{"tipo": "conta", "descricao": f"Conta {i}", "valor": i, "vencimento": "2026-12-13",
                                                    "situacao": "a pagar"} for i in range(1, Q.MAX_SENSORS + 3)]}
        ls = Q._bills_today(json.dumps(many_list))
        self.assertEqual((len(ls), ls[-1]), (Q.MAX_SENSORS, {"nome": "E mais 3", "valor": ""}))
        self.assertEqual((Q._bills_today(None), Q._bills_today("{}"), Q._bills_today("não é json")), ([], [], []))


class TestEightFit(Base):
    """Compromissos de amanhã e Próximos 7 dias cortavam em oito sem dizer, e a agenda vinha só com os 100 primeiros (com os remédios e as rotinas
    junto): o que era de noite, ou do fim da semana, não aparecia nem era contado."""
    TODAY = Q.datetime.date(2026, 11, 30)

    @staticmethod
    def calendar(n, day, **fields):
        return [{"titulo": f"Compromisso {k}", "data": day, "inicio": f"{7 + k // 60:02d}:{k % 60:02d}", **fields} for k in range(1, n + 1)]

    def test_o_que_nao_coube_e_contado(self):
        for fn, value in ((Q._tomorrow, "07:01"), (Q._week, "amanhã · 07:01")):
            ls = fn(json.dumps({"eventos": self.calendar(21, "2026-12-01")}), self.TODAY)
            self.assertEqual((len(ls), ls[0]["valor"], ls[-1]), (Q.MAX_SENSORS, value, {"nome": "E mais 14", "valor": ""}), fn.__name__)
            ls = fn(json.dumps({"eventos": self.calendar(Q.MAX_SENSORS, "2026-12-01")}), self.TODAY)
            self.assertEqual((len(ls), ls[-1]["nome"]), (Q.MAX_SENSORS, "Compromisso 8"), "os oito cabem: sem o E mais")

    def test_a_agenda_inteira(self):
        """Os 500 do CronologIA passam das 60 mil letras em que uma resposta é cortada, e o JSON cortado não se lê."""
        from tests.test_rounds import tool_def
        events = self.calendar(450, "2026-12-01", modelo="Remédio", calendario="Remédios da casa " + "x" * 120) + self.calendar(3, "2026-12-02")
        a = self.enable("cronologia", "CronologIA", [tool_def("agenda")], {"agenda": {"encontrados": 453, "mostrando": 453, "eventos": events}})
        S._extras_cache.clear()
        self.addCleanup(S._extras_cache.clear)
        with unittest.mock.patch.object(S, "TOKEN", "x"):
            r = S.extras_board(["semana", "amanha"])
        self.assertEqual([c["argumentos"]["limite"] for c in a.done], [500, 500])
        self.assertGreater(len(r["cronologia:agenda_semana"]), 60000)
        self.assertEqual([x["valor"] for x in Q._week(r["cronologia:agenda_semana"], self.TODAY)], ["qua 02/12 · 07:01", "qua 02/12 · 07:02", "qua 02/12 · 07:03"])

    def test_os_outros_quadros_de_lista(self):
        """Também nas faturas, nas promoções, no que está à venda, nas assinaturas, nos lembretes, nos cupons e nos benefícios."""
        n = range(1, 13)
        for fn, datum, they_fit in (
                (Q._statements, {"contas": [{"tipo": "fatura", "descricao": f"Cartão {i}", "valor": i, "vencimento": "2026-12-20"} for i in n]}, 5),
                (Q._promotions, {"itens": [{"produto": f"Item {i}", "preco": i} for i in n]}, 5),
                (Q._on_sale, {"a_venda": [{"nome": f"Item {i}"} for i in n]}, 6),  # a 1ª linha é a do total
                (Q._subscriptions, {"total_mes": 78, "assinaturas": [{"nome": f"Serviço {i}", "valor_mes": i} for i in n]}, 6),
                (Q._reminders, {"hoje": [{"bloco": f"Bloco {i}", "hora": f"{i:02d}:00"} for i in n]}, 5),
                (Q._coupons, "\n".join(f"- Loja {i}: 10% (código C{i})" for i in n), 5),
                (Q._benefits, "Benefícios (nome | de onde | o que é | situação):\n" + "\n".join(f"Vale {i} | Banco | desconto | sobram {i}" for i in n), 5)):
            ls = fn(datum if isinstance(datum, str) else json.dumps(datum))
            self.assertEqual((len(ls), ls[-1]), (Q.MAX_SENSORS, {"nome": f"E mais {they_fit}", "valor": ""}), fn.__name__)

    def test_o_app_que_nao_respondeu_e_perguntado_de_novo_logo(self):
        from tests.test_rounds import tool_def
        a = self.enable("cronologia", "CronologIA", [tool_def("agenda")], {"agenda": {"eventos": self.calendar(1, "2026-12-01")}})
        S._extras_cache.clear()
        self.addCleanup(S._extras_cache.clear)
        with unittest.mock.patch.object(S, "TOKEN", "x"):
            with unittest.mock.patch.object(S.APPS, "use", side_effect=OSError("fechado")):
                self.assertEqual(S.extras_board(["amanha"]), {})
            c = S._extras_cache["cronologia:agenda_amanha"]
            self.assertAlmostEqual(S.EXTRAS_BOARD_SEC - (S.time.time() - c["t"]), S.MUTED_BOARD_SEC, delta=5)
            c["t"] -= S.MUTED_BOARD_SEC + 1  # um minuto depois, com o app de volta
            S.extras_board(["amanha"])
            end = S.time.time() + 10
            while c["indo"] and S.time.time() < end:
                S.time.sleep(.05)
            self.assertIn("Compromisso 1", S.extras_board(["amanha"])["cronologia:agenda_amanha"])
            self.assertGreater(S.EXTRAS_BOARD_SEC - (S.time.time() - c["t"]), S.MUTED_BOARD_SEC * 5, "a boa vale os 10 minutos")
        self.assertEqual(len(a.done), 1)

    def test_um_cronologia_que_manda_menos(self):
        only_hundred = {"encontrados": 171, "mostrando": 100, "eventos": self.calendar(100, "2026-12-01")}
        self.assertEqual(Q._week(json.dumps(only_hundred), self.TODAY)[-1], {"nome": "E mais 93", "valor": ""})


class TestBoards1125(unittest.TestCase):
    """Os quadros dos números de cada app (a leitura guardada dos Gráficos da casa) e os das Rotinas esquecidas e das Novidades dos jogos. Tudo
    inventado."""
    NEW_ONES = ("piorou", "acaba", "orcamento", "pendencias", "paradas_mem", "puladas", "novidades_jogos")

    def rows(self, kind, data=None):
        return Q.model_rows(kind, [], {}, {"correria:casa": S.HOME_BOARD_SAMPLE, **S.EXTRAS_BOARD_SAMPLE} if data is None else data)

    def test_no_catalogo(self):
        for t in self.NEW_ONES:
            self.assertTrue(t in Q.MODEL and t in Q.VIS and t in Q.IC_PAGE, t)
        self.assertEqual((Q.ONLY_WITH["pendencias"], Q.ONLY_WITH["novidades_jogos"]), ("resolvia.prazos", "odisseia.jogos"))
        self.assertEqual((Q.EXTRAS["puladas"], Q.EXTRAS["novidades_jogos"]), ((("cronologia", "rotinas_esquecidas", {}),), (("odisseia", "novidades", {}),)))
        self.assertEqual(set(Q.HOME_Q), {"piorou", "acaba", "orcamento", "pendencias", "paradas_mem"})

    def test_as_linhas(self):
        self.assertIn({"nome": "Atrasadas · ResolvIA", "valor": "2 → 5", "tom": "atrasado", "cartao": {"ic": "aviso"}}, self.rows("piorou"))
        ac = self.rows("acaba")
        self.assertEqual([l["nome"] for l in ac], ["Caixa negativo · GerencIA", "Acabam em 14 dias · InventarIA"])
        self.assertEqual(ac[0]["valor"], "−R$ 320 · no dia 20/12")
        self.assertEqual(self.rows("orcamento")[0], {"nome": "Mercado", "valor": "R$ 1.300 de R$ 950", "n": 1300, "tom": "atrasado"})
        self.assertEqual(self.rows("pendencias"), [{"nome": "Atrasadas", "valor": "5", "tom": "atrasado"}, {"nome": "Vencem hoje", "valor": "2"},
                                                     {"nome": "Paradas há mais de 30 dias", "valor": "3", "tom": "atrasado"}])
        self.assertEqual(self.rows("paradas_mem")[0], {"nome": "Dias sem escrever", "valor": "16", "tom": "atrasado"})
        self.assertEqual(self.rows("puladas"), [{"nome": "Regar as plantas", "valor": "pulada 18 de 20", "tom": "atrasado", "cartao": {"ic": "rotina"}},
                                                  {"nome": "Limpar o filtro do ar", "valor": "4 vezes sem fazer", "cartao": {"ic": "rotina"}}])
        nj = self.rows("novidades_jogos")
        self.assertEqual(nj[0], {"nome": "Jogo Exemplo · Temporada 5 começa", "valor": "Nova · Temporada, 12/12/2026", "cartao": {"ic": "jogo"}})
        self.assertEqual(nj[1]["valor"], "Atualização, 01/12/2026", "as velhas depois das novas")

    def test_sem_nada(self):
        for t in self.NEW_ONES:
            self.assertEqual(self.rows(t, {}), [], f"{t}: sem a leitura, nada")
        empty = {"correria:casa": {"apps": [{"app": "resolvia", "nome": "ResolvIA", "itens": [{"id": "atrasados", "titulo": "Atrasadas", "valor": 0, "sinal": "bom"}], "mensal": []}]},
                 "cronologia:rotinas_esquecidas": "Nenhuma rotina esquecida, nem pulada em 80% ou mais das vezes nos últimos 120 dias.",
                 "odisseia:novidades": "Novidades dos jogos: conferir só quando eu pedir; sem aviso no celular.\nNenhum jogo acompanhado."}
        self.assertEqual(self.rows("piorou", empty), [{"nome": "Nada piorou no último mês", "valor": "", "nada": True}])
        self.assertEqual(self.rows("acaba", empty), [{"nome": "Nada acaba nos próximos 14 dias", "valor": "", "nada": True}])
        self.assertEqual(self.rows("orcamento", empty), [{"nome": "Sem os gastos dos meses no GerencIA", "valor": "", "nada": True}])
        self.assertEqual(self.rows("pendencias", empty), [{"nome": "Atrasadas", "valor": "0"}, {"nome": "Nada atrasado", "valor": "", "nada": True}])
        self.assertEqual(self.rows("paradas_mem", empty), [], "sem o MemorIA, nada")
        self.assertEqual(self.rows("puladas", empty), [{"nome": "Nenhuma rotina esquecida", "valor": "", "nada": True}])
        self.assertEqual(self.rows("novidades_jogos", empty), [{"nome": "Nada novo dos jogos", "valor": "", "nada": True}])

    def test_desligado_some(self):
        import unittest.mock as mock
        item_list = [{"app": "resolvia", "nome": "ResolvIA", "recursos": {"prazos": False}}, {"app": "odisseia", "nome": "OdisseIA", "recursos": {"jogos": False}},
                 {"app": "cronologia", "nome": "CronologIA"}, {"app": "gerencia", "nome": "GerencIA"}]
        with mock.patch.object(S.APPS, "item_list", return_value=item_list):
            m = {x["tipo"]: x for x in S.board_models()}
        self.assertEqual({t: m[t]["disponivel"] for t in self.NEW_ONES},
                         {"piorou": True, "acaba": True, "orcamento": True, "pendencias": False, "paradas_mem": S.DEV and not S.TOKEN,
                          "puladas": True, "novidades_jogos": False})
        self.assertEqual(m["pendencias"]["porque"], "Desligado no ResolvIA.")

    def test_a_leitura_guardada(self):
        """Os quadros dos números leem a mesma leitura guardada (home_board, 10 minutos): um quadro sem eles não pergunta nada."""
        import unittest.mock as mock
        from services import indicators
        S._board_home.update(t=0.0, v=None, indo=False)
        self.addCleanup(S._board_home.update, t=0.0, v=None, indo=False)
        with mock.patch.object(S.IND, "all_items", return_value=S.HOME_BOARD_SAMPLE) as all_items:
            self.assertEqual(S.home_board(wait=True), S.HOME_BOARD_SAMPLE)
            self.assertEqual(S.home_board(), S.HOME_BOARD_SAMPLE, "guardada")
            self.assertEqual(S.health_board()["nota"], indicators.health(S.HOME_BOARD_SAMPLE["apps"])["nota"], "a Saúde lê a mesma")
        self.assertEqual(all_items.call_count, 1)
        q = {"ligado": True, "trocas": {}, "listas": [{"id": "pendencias", "nome": "Pendências atrasadas", "pronta": "pendencias", "ligada": True, "sensores": []}]}
        with mock.patch.object(S, "home_board", return_value=S.HOME_BOARD_SAMPLE) as home, mock.patch.object(S, "apps_board") as of_apps:
            pgs = S._board_of(q, [], {})
        self.assertEqual((home.call_count, of_apps.call_count), (1, 0), "não lê o agora dos apps")
        self.assertEqual(pgs[0]["linhas"][0]["nome"], "Atrasadas")


class TestBoards1128(unittest.TestCase):
    """Gastos que subiram, Preço subiu ou caiu, Compras da semana e Feriados e pontes, dos textos das ferramentas como cada app devolve (o GerencIA
    1.96.0, o EconomIA, a CronologIA 1.190.0). Tudo inventado; os feriados são os nacionais."""
    NEW_ONES = ("subiram", "precos", "compras_semana", "feriados")

    def setUp(self):
        import datetime
        self.today = datetime.date(2026, 12, 14)  # uma segunda

    def test_no_catalogo(self):
        for t in self.NEW_ONES:
            self.assertTrue(t in Q.MODEL and t in Q.VIS and t in Q.IC_PAGE and t in Q.EXTRAS, t)
        self.assertEqual(Q.ONLY_WITH["feriados"], "cronologia.feriados")
        self.assertEqual(Q.EXTRAS["compras_semana"], (("economia", "reposicao", {}), ("economia", "roteiro", {})))
        self.assertEqual(Q.EXTRAS["feriados"], (("cronologia", "feriados", {"quantos": 6}),))
        self.assertEqual({Q.VIS[t] for t in ("precos", "feriados")}, {"estado"}, "o verde e o vermelho do desenho estado")
        self.assertLessEqual(len(Q.BOARD_MODELS) + len(Q.READY_LIST), Q.MAX_LIST_COUNT)

    def test_gastos_que_subiram(self):
        ls = Q.model_rows("subiram", [], {}, S.EXTRAS_BOARD_SAMPLE)
        self.assertEqual(ls[0], {"nome": "Este mês até hoje", "valor": "R$ 1.450,00 · +21%", "destaque": True})
        self.assertEqual(ls[1], {"nome": "Mercado", "valor": "+R$ 200,00 · +29% · antes R$ 700,00", "tom": "atrasado", "n": 200.0})
        self.assertEqual([l["nome"] for l in ls], ["Este mês até hoje", "Mercado", "Farmácia"], "as que caíram ficam de fora")
        new_one = ("Gastos de dezembro de 2026 (até o dia 3): R$ 150,00; de novembro de 2026 (até o dia 3): R$ 0,00.\nSubiram (1):\n"
                "- Farmácia: R$ 150,00 (antes R$ 0,00; +R$ 150,00)")
        self.assertEqual(Q._rose_items(new_one)[0]["valor"], "R$ 150,00", "sem o mês de antes, sem a porcentagem")
        self.assertEqual(Q._rose_items(new_one)[1]["valor"], "+R$ 150,00 · antes R$ 0,00")
        none_found = ("Gastos de novembro de 2026: R$ 900,00; de outubro de 2026: R$ 1.000,00, −10%.\nNenhuma categoria subiu.\nCaíram (1):\n"
                   "- Lazer: R$ 100,00 (antes R$ 200,00; −R$ 100,00)")
        self.assertEqual(Q._rose_items(none_found), [{"nome": "Este mês", "valor": "R$ 900,00 · −10%", "destaque": True},
                                               {"nome": "Nenhuma categoria subiu", "valor": "", "nada": True}])
        without = "Gastos de dezembro de 2026 (até o dia 2): R$ 0,00; de novembro de 2026 (até o dia 2): R$ 0,00. Nenhum gasto nos dois."
        self.assertEqual(Q._rose_items(without), [{"nome": "Nenhum gasto nos dois meses", "valor": "", "nada": True}])
        self.assertEqual((Q._rose_items(None), Q._rose_items(""), Q._rose_items("mes: um mês, AAAA-MM.")), ([], [], []))

    def test_preco_subiu_ou_caiu(self):
        ls = Q.model_rows("precos", [], {}, S.EXTRAS_BOARD_SAMPLE)
        self.assertEqual(ls, [{"nome": "Abaixo da média hoje", "valor": "1 de 3", "destaque": True},
                              {"nome": "Arroz 5 kg", "valor": "R$ 22,90 · 12% abaixo da média · Mercado Sol", "tom": "hoje", "cartao": {"ic": "compras"}},
                              {"nome": "Leite integral", "valor": "R$ 5,40 · 8% acima da média", "tom": "atrasado", "cartao": {"ic": "compras"}},
                              {"nome": "Café em pó", "valor": "R$ 18,00 · na média", "cartao": {"ic": "compras"}}])
        many = "25 itens da lista com histórico de preços; 6 abaixo da média hoje:\n" + "\n".join(
            [f"- Caiu {i}: R$ 10,00, {20 - i}% abaixo da média de 9 dias (R$ 12,00); o menor foi R$ 9,00." for i in range(6)]
            + [f"- Subiu {i}: R$ 10,00, {i + 1}% acima da média de 9 dias (R$ 9,00); o menor foi R$ 8,00." for i in range(6)])
        ls = Q._prices(many)
        self.assertEqual(len(ls), Q.MAX_SENSORS)
        self.assertEqual(ls[0]["valor"], "6 de 25", "os números de cima da ferramenta (ela lista só 20)")
        self.assertEqual([l["nome"] for l in ls[1:]], ["Caiu 0", "Caiu 1", "Caiu 2", "Caiu 3", "Subiu 5", "Subiu 4", "Subiu 3"],
                         "os que mais caíram e os que mais subiram")
        self.assertEqual(Q._prices("Ainda não há dias bastantes de preço guardado dos itens da lista. O CorrerIA guarda o menor preço de cada item a cada busca."),
                         [{"nome": "Ainda juntando os preços", "valor": "o EconomIA guarda o menor preço a cada busca"}])
        self.assertEqual((Q._prices(None), Q._prices(""), Q._prices("Outra coisa.")), ([], [], []))

    def test_compras_da_semana(self):
        rep = ("Reposição (4 itens; 1 na hora de repor).\n- Café em pó: a cada 2 semanas; na hora de repor, desde 12/12/2026\n"
               "- Papel toalha: a cada 1 mês; volta em 17/12/2026\n- Detergente (consumível do InventarIA): a cada 30 dias; volta em 21/12/2026\n"
               "- Sabão em pó: a cada 2 meses; volta em 10/01/2027")
        label_text = S.EXTRAS_BOARD_SAMPLE["economia:roteiro"]
        self.assertEqual(Q._week_purchases(rep, label_text, self.today), [
            {"nome": "Mais barato: Mercado Sol", "valor": "R$ 230,50 · economiza R$ 25,10", "destaque": True},
            {"nome": "Café em pó", "valor": "na hora de repor", "tom": "atrasado", "cartao": {"ic": "repor"}},
            {"nome": "Papel toalha", "valor": "volta qui 17/12", "cartao": {"ic": "repor"}},
            {"nome": "Detergente", "valor": "volta 21/12", "cartao": {"ic": "repor"}}])
        one_only = "Lojas acompanhadas: Mercado Sol (1,2 km).\nTotal da lista em cada loja física (de 3 itens):\n- Mercado Sol: 3 itens, R$ 30,00"
        self.assertEqual(Q._week_purchases("A Reposição está vazia.", one_only, self.today),
                         [{"nome": "Mais barato: Mercado Sol", "valor": "R$ 30,00", "destaque": True}, {"nome": "Nada para repor nesta semana", "valor": "", "nada": True}],
                         "uma loja só: sem a economia")
        self.assertEqual(Q._week_purchases("", "Nenhuma loja acompanhada ainda.", self.today), [{"nome": "Nada para comprar nesta semana", "valor": "", "nada": True}])
        self.assertEqual(Q._week_purchases("- Errado: a cada 2 dias; volta em 99/99/2026", "", self.today), [{"nome": "Nada para repor nesta semana", "valor": "", "nada": True}])
        self.assertEqual(Q._week_purchases(None, None), [])
        self.assertEqual(Q.model_rows("compras_semana", [], {}, S.EXTRAS_BOARD_SAMPLE)[0]["nome"], "Mais barato: Mercado Sol")

    def test_feriados_e_pontes(self):
        txt = ("2026-12-08 (terça): Passado Exemplo\n2026-12-14 (segunda): Hoje Exemplo\n2026-12-19 (sábado): Feriado Exemplo\n"
               "2026-12-25 (sexta): Natal\n2027-02-09 (terça): Carnaval\n2027-04-21 (quarta): Tiradentes\n2027-05-27 (quinta): Corpus Christi")
        self.assertEqual(Q._holidays(txt, self.today), [
            {"nome": "Hoje Exemplo", "valor": "hoje · fim de semana de 3 dias", "tom": "hoje", "cartao": {"ic": "evento"}},
            {"nome": "Feriado Exemplo", "valor": "sáb 19/12 · cai no sábado", "cartao": {"ic": "evento"}},
            {"nome": "Natal", "valor": "sex 25/12 · fim de semana de 3 dias", "tom": "hoje", "cartao": {"ic": "evento"}},
            {"nome": "Carnaval", "valor": "ter 09/02 · ponte na segunda", "tom": "hoje", "cartao": {"ic": "evento"}},
            {"nome": "Tiradentes", "valor": "qua 21/04 · no meio da semana", "cartao": {"ic": "evento"}},
            {"nome": "Corpus Christi", "valor": "qui 27/05 · ponte na sexta", "tom": "hoje", "cartao": {"ic": "evento"}}])
        self.assertEqual(Q._holidays("2026-12-15 (terça): Amanhã Exemplo", self.today)[0]["valor"], "amanhã · ponte na segunda")
        self.assertEqual(Q._holidays("Nenhum feriado nacional nesse período.", self.today), [{"nome": "Nenhum feriado nacional à vista", "valor": "", "nada": True}])
        self.assertEqual(Q._holidays("2026-13-40 (x): Errado", self.today), [{"nome": "Nenhum feriado nacional à vista", "valor": "", "nada": True}])
        self.assertEqual((Q._holidays(None), Q._holidays("")), ([], []))
        self.assertEqual(len(Q.model_rows("feriados", [], {}, S.EXTRAS_BOARD_SAMPLE)), 4)

    def test_feriados_desligados_somem(self):
        import unittest.mock as mock
        item_list = [{"app": "cronologia", "nome": "CronologIA", "recursos": {"feriados": False}}, {"app": "gerencia", "nome": "GerencIA"},
                 {"app": "economia", "nome": "EconomIA"}]
        with mock.patch.object(S.APPS, "item_list", return_value=item_list):
            m = {x["tipo"]: x for x in S.board_models()}
        self.assertEqual({t: m[t]["disponivel"] for t in self.NEW_ONES}, {"subiram": True, "precos": True, "compras_semana": True, "feriados": False})
        self.assertEqual(m["feriados"]["porque"], "Desligado no CronologIA.")
