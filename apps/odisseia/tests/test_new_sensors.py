"""O sensor.odisseia_sai_hoje (SE-OD1), o binary_sensor.odisseia_promocao (SE-OD2) e a volta dos sensores depois de o Home Assistant reiniciar
(SE-VA2: o sensors_iteration). Títulos inventados."""
import io
import json
import os
import unittest
import urllib.error
from datetime import date
import unittest.mock as mock

from tests import support
from tests.support import S

TODAY = date(2026, 11, 24)


class Base(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)
        self.addCleanup(S._sensors.update, sig=None, em=0.0, tirados=set(), pub=set(), visto=0.0)
        S._sensors.update(sig=None, em=0.0, tirados=set(), pub=set(), visto=0.0)

    def home(self, *title_list, **settings):
        d = S.read()
        d["titulos"] = [S.R.clean_title(t) for t in title_list]
        d["ajustes"].update(settings)
        S.save_titles(d)
        return S.read()


class LeavesToday(Base):
    def test_os_episodios_e_os_jogos_de_hoje(self):
        d = self.home(
            {"id": "t00000001", "tipo": "serie", "nome": "Mar de Estrelas", "situacao": "quero", "temp": 1, "ep": 3,
             "temporadas": [{"n": 1, "episodios": 8}], "proximo": {"data": "2026-11-24", "temp": 1, "ep": 5}},
            {"id": "t00000002", "tipo": "serie", "nome": "Vale Quieto", "situacao": "visto", "temp": 1, "ep": 6,
             "temporadas": [{"n": 1, "episodios": 6}], "proximo": {"data": "2026-11-24", "temp": 2, "ep": 1}},
            {"id": "t00000003", "tipo": "serie", "nome": "Rio Lento", "situacao": "quero", "temp": 1, "ep": 1,
             "temporadas": [{"n": 1, "episodios": 8}], "proximo": {"data": "2026-11-25", "temp": 1, "ep": 2}},
            {"id": "t00000004", "tipo": "jogo", "nome": "Corrida no Vale", "situacao": "quero", "data": "2026-11-24"},
            {"id": "t00000005", "tipo": "jogo", "nome": "Ilha Antiga", "situacao": "visto", "data": "2026-11-24"},
            {"id": "t00000006", "tipo": "jogo", "nome": "Torre Alta", "situacao": "quero", "data": "2026-12-01"})
        s = S.sensor_states(d, TODAY)[S.SENSOR_OUT_TODAY]
        self.assertEqual(s["state"], 3)
        self.assertEqual(s["attributes"]["itens"], [
            {"titulo": "Mar de Estrelas", "episodio": "T1 E5", "tipo": "serie"},
            {"titulo": "Vale Quieto", "episodio": "T2 E1", "tipo": "serie"},
            {"titulo": "Corrida no Vale", "episodio": None, "tipo": "jogo"}], "a série em Visto entra; o jogo jogado, não")
        a = s["attributes"]
        self.assertEqual((a["friendly_name"], a["unit_of_measurement"], a["state_class"], a["icon"]),
                         ("OdisseIA: sai hoje", "itens", "measurement", "mdi:calendar-star"))

    def test_nada_sai_hoje(self):
        d = self.home({"id": "t00000004", "tipo": "jogo", "nome": "Corrida no Vale", "situacao": "quero", "data": "2026-11-30"})
        s = S.sensor_states(d, TODAY)[S.SENSOR_OUT_TODAY]
        self.assertEqual((s["state"], s["attributes"]["itens"], s["attributes"]["icon"]), (0, [], "mdi:calendar-blank"))

    def test_so_com_as_series_os_filmes_ou_os_jogos(self):
        d = self.home()
        d["ajustes"]["tipos"].update(serie=False, jogo=True)
        self.assertIn(S.SENSOR_OUT_TODAY, S.sensor_states(d, TODAY))
        d["ajustes"]["tipos"].update(serie=False, jogo=False, filme=True)
        self.assertIn(S.SENSOR_OUT_TODAY, S.sensor_states(d, TODAY), "0.85.0: a estreia dos filmes conta também")
        d["ajustes"]["tipos"].update(filme=False, livro=True)
        self.assertNotIn(S.SENSOR_OUT_TODAY, S.sensor_states(d, TODAY))
        self.assertIn(S.SENSOR_OUT_TODAY, S.outside_sensors(d))


class Promotion(Base):
    def price_values(self, games):
        with open(S.PRICES_FILE, "w", encoding="utf-8") as f:
            json.dump({"jogos": games}, f)
        self.addCleanup(lambda: os.path.exists(S.PRICES_FILE) and os.remove(S.PRICES_FILE))

    def test_os_jogos_em_promocao_o_maior_desconto_primeiro(self):
        d = self.home({"id": "t00000004", "tipo": "jogo", "nome": "Corrida no Vale", "situacao": "quero"},
                      {"id": "t00000005", "tipo": "jogo", "nome": "Torre Alta", "situacao": "quero"},
                      {"id": "t00000006", "tipo": "jogo", "nome": "Ilha Antiga", "situacao": "quero"}, precos=True)
        self.price_values({
            "t00000004": {"atual": {"valor": 19.9, "moeda": "BRL", "loja": "Loja Azul", "corte": 50}, "menor": {"valor": 19.9, "moeda": "BRL"}},
            "t00000005": {"atual": {"valor": 9.9, "moeda": "BRL", "loja": "Loja Verde", "corte": 80}, "menor": {"valor": 9.5, "moeda": "BRL"}},
            "t00000006": {"atual": {"valor": 50.0, "moeda": "BRL", "loja": "Loja Azul", "corte": 10}, "menor": {"valor": 20.0, "moeda": "BRL"}}})
        s = S.sensor_states(d, TODAY)[S.SENSOR_PROMOTION]
        self.assertEqual((s["state"], s["attributes"]["quantidade"], s["attributes"]["icon"]), ("on", 2, "mdi:sale"))
        self.assertEqual(s["attributes"]["itens"], [
            {"nome": "Torre Alta", "loja": "Loja Verde", "preco": 9.9, "moeda": "BRL", "desconto": 80},
            {"nome": "Corrida no Vale", "loja": "Loja Azul", "preco": 19.9, "moeda": "BRL", "desconto": 50}], "a Ilha Antiga está longe do menor de todos")
        self.assertEqual(s["attributes"]["friendly_name"], "OdisseIA: jogo em promoção")

    def test_sem_promocao_fica_desligado(self):
        d = self.home({"id": "t00000004", "tipo": "jogo", "nome": "Corrida no Vale", "situacao": "quero"}, precos=True)
        s = S.sensor_states(d, TODAY)[S.SENSOR_PROMOTION]
        self.assertEqual((s["state"], s["attributes"]["quantidade"], s["attributes"]["itens"], s["attributes"]["icon"]),
                         ("off", 0, [], "mdi:tag-outline"))

    def test_so_com_o_menor_preco_e_os_jogos(self):
        d = self.home()
        self.assertNotIn(S.SENSOR_PROMOTION, S.sensor_states(d, TODAY))
        d["ajustes"]["precos"] = True
        self.assertIn(S.SENSOR_PROMOTION, S.sensor_states(d, TODAY))
        d["ajustes"]["tipos"]["jogo"] = False
        self.assertIn(S.SENSOR_PROMOTION, S.outside_sensors(d))

    def test_ligar_o_menor_preco_publica_de_novo(self):
        self.home(sensores=True)
        run_list = []
        with mock.patch.object(S.threading, "Thread", lambda target, **k: mock.Mock(start=lambda: run_list.append((target, k.get("kwargs"))))):
            S.change_settings({"precos": True})
        self.assertIn((S.publish_app_sensors, {"force": True}), run_list)


class Return(Base):
    """SE-VA2: o Home Assistant que reiniciou esquece os sensores; o laço confere a cada 5 minutos."""

    def runs(self, now, get=None):
        sent = []
        with mock.patch.object(S, "TOKEN", "x"), mock.patch.object(S, "ha_post", lambda c, body, timeout=0: sent.append(c)), \
                mock.patch.object(S, "ha_get", side_effect=get) as g, mock.patch.object(S.urllib.request, "urlopen", lambda req, timeout=0: io.BytesIO(b"")):
            S.sensors_iteration(now=now)
        return sent, g

    def test_um_sumido_manda_todos_de_novo(self):
        self.home(sensores=True)
        sent, g = self.runs(1000.0)
        self.assertEqual(len(sent), 6, "a primeira volta manda todos")
        self.assertEqual(g.call_count, 0, "ainda nenhum mandado: nada a conferir")
        sent, g = self.runs(1100.0, get=urllib.error.HTTPError("u", 404, "Not Found", None, io.BytesIO(b"")))
        self.assertEqual((len(sent), g.call_count), (0, 0), "antes dos 5 minutos: nem pergunta")
        sent, g = self.runs(1400.0, get=urllib.error.HTTPError("u", 404, "Not Found", None, io.BytesIO(b"")))
        self.assertEqual(g.call_args[0][0], "/states/sensor.odisseia_concluidos_no_mes", "o primeiro em ordem alfabética")
        self.assertEqual(len(sent), 6, "sumiu: manda todos de novo na hora")

    def test_o_que_existe_ou_fora_do_ar_nao_manda(self):
        self.home(sensores=True)
        self.runs(1000.0)
        sent, g = self.runs(1400.0, get=lambda c: {"state": "1"})
        self.assertEqual((len(sent), g.call_count), (0, 1), "está lá: nada muda")
        sent, g = self.runs(1800.0, get=urllib.error.URLError("fora"))
        self.assertEqual((len(sent), g.call_count), (0, 1), "fora do ar: a volta seguinte vê")
        sent, g = self.runs(2200.0, get=urllib.error.HTTPError("u", 500, "Erro", None, io.BytesIO(b"")))
        self.assertEqual(len(sent), 0, "outro erro não é sumido")

    def test_sem_home_assistant_nao_pergunta(self):
        with mock.patch.object(S, "ha_get") as g:
            S.sensors_iteration(now=1000.0)
        self.assertEqual(g.call_count, 0)

    def test_tirar_esquece_os_mandados(self):
        self.home(sensores=True)
        self.runs(1000.0)
        self.assertTrue(S._sensors["pub"])
        with mock.patch.object(S, "TOKEN", "x"), mock.patch.object(S.urllib.request, "urlopen", lambda req, timeout=0: io.BytesIO(b"")):
            S.remove_app_sensors()
        self.assertEqual(S._sensors["pub"], set())

    def test_restaurar_um_backup_sem_os_sensores_tira_os_de_agora(self):
        self.home(sensores=False)
        name = S.make_backup()
        S.change_settings({"sensores": True})
        run_list = []
        with mock.patch.object(S.threading, "Thread", lambda target, **k: mock.Mock(start=lambda: run_list.append(target))):
            S.restore("backup", name)
            self.assertEqual(run_list, [S.remove_app_sensors], "ficavam parados no Home Assistant, com o valor daquela hora")
            S.restore("backup", name)
        self.assertEqual(run_list, [S.remove_app_sensors], "já desligados: nada a tirar")

    def test_o_laco_chama_a_rodada(self):
        class Stop(BaseException):
            pass
        with mock.patch.object(S.time, "sleep", side_effect=[None, None, Stop()]), \
                mock.patch.object(S, "sensors_iteration", side_effect=[RuntimeError("falhou"), None]) as r, mock.patch.object(S, "log"):
            with self.assertRaises(Stop):
                S.sensors_loop()
        self.assertEqual(r.call_count, 2, "o erro de uma volta não para o laço")


if __name__ == "__main__":
    unittest.main()
