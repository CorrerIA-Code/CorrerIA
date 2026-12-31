"""Os números que a casa escolhe (services/number_options.py): a gravação, a tela, a IA, o arquivo dos outros módulos e a bateria fraca em cada lugar."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock as mock

from tests import test_server as TS

S = TS.S
from ai import round_tools  # noqa: E402
from board import house  # noqa: E402
from integrations import home_assistant, house_assist  # noqa: E402
from services import arrival_rules, number_options as N  # noqa: E402

BATTERY = {"entity_id": "sensor.porta_bateria", "state": "27", "attributes": {"device_class": "battery", "unit_of_measurement": "%", "friendly_name": "Porta"}}


class OnlyOneFile(unittest.TestCase):
    def test_the_page_reader_opened_by_itself(self):
        """A prova do contêiner (tests/running.sh) abre só o leitor de página, sem o servidor."""
        app = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run([sys.executable, "-c", "from integrations import page_reader; print(page_reader.patience())"], cwd=app, capture_output=True, text=True, encoding="utf-8", timeout=60, check=False,
                                  env={**os.environ, "CORRERIA_DATA": folder, "CORRERIA_SHARE": folder, "PYTHONUTF8": "1"})
        self.assertEqual((done.returncode, done.stdout.strip()[-2:]), (0, "40"), done.stderr[-600:])


class NumberOptions(TS.Base):
    def setUp(self):
        super().setUp()
        self.addCleanup(S.save_config, {"numeros": {k: spec.start for k, spec in N.NUMBERS.items()}})

    def house_file(self):
        with open(os.path.join(S.SHARE_DIR, "correria", "casa.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_saved_shown_and_read_by_the_other_modules(self):
        S.save_config({"numeros": {"bateria_fraca": 30}})
        self.assertEqual((S.load_config()["numeros"]["bateria_fraca"], S.app_state()["numeros"]["bateria_fraca"], self.house_file()["bateria_fraca"]), (30, 30, 30))
        for bad in ({"bateria_fraca": 51}, {"bateria_fraca": "30"}, {"outro": 1}, 30, None):
            with self.subTest(numeros=bad), self.assertRaises(ValueError):
                S.save_config({"numeros": bad})
        self.assertEqual(N.chosen("bateria_fraca"), 30)
        with mock.patch.object(N.settings, "SHARE_DIR", __file__):  # a pasta que não grava não derruba o Salvar
            S.save_config({"numeros": {"bateria_fraca": 15}})
        self.assertEqual(N.chosen("bateria_fraca"), 15)

    def test_the_ai_sees_and_changes(self):
        self.assertIn({"qual": "bateria_fraca", "o_que_e": "Avisar a bateria com", "valor": "20%", "aceita": "De 5 a 50%."}, json.loads(round_tools.options_text())["numeros"])
        self.assertEqual(round_tools.change_options({"numeros": {"bateria_fraca": 35}}), "Opções mudadas: Avisar a bateria com: 35%.")
        for bad in ({}, {"outro": 1}, {"bateria_fraca": 0}):
            with self.subTest(numeros=bad), self.assertRaises(ValueError):
                round_tools.change_options({"numeros": bad})

    def test_how_long_to_wait_for_the_ai(self):
        """A IA em casa, num computador fraco: com 10 minutos, os pedidos à IA esperam isso, aqui e nos outros módulos; os curtos não mudam."""
        self.assertEqual([N.patience(s) for s in (20, 60, 150, 240)], [20, 60, 150, 240], "Automático: o de cada pedido")
        S.save_config({"numeros": {"ia_espera": 10}})
        self.assertEqual([N.patience(s) for s in (20, 60, 150, 900)], [20, 600, 600, 900])
        self.assertEqual(self.house_file()["ia_espera"], 10)
        asked = []
        with mock.patch.object(home_assistant.urllib.request, "urlopen", side_effect=lambda req, timeout: asked.append(timeout) or io.BytesIO(b"{}")):
            home_assistant.ha_post("/services/ai_task/generate_data?return_response", {}, timeout=150)
            home_assistant.ha_post("/services/light/turn_on", {}, timeout=20)
        self.assertEqual(asked, [600, 20])
        with self.assertRaises(ValueError):
            S.save_config({"numeros": {"ia_espera": 16}})

    def test_the_space_the_album_leaves(self):
        self.assertEqual(N.copy("fotos_livre"), 1000)
        S.save_config({"fotos_livre": 5000})
        self.addCleanup(S.save_config, {"fotos_livre": 1000})
        self.assertEqual(N.copy("fotos_livre"), 5000)

    def test_the_weak_battery_in_each_place(self):
        """Uma fechadura que para com 25%: com 30, ela aparece fraca em todo lugar."""
        ask = lambda: house_assist.Home(lambda path: [BATTERY], lambda *a: None, print).use("estado", {"tipo": "baterias"})  # noqa: E731
        phone = {"noticia": None, "bateria": 27}
        late = lambda: arrival_rules.was_delayed("Ana", "Casa", {"ate": "22:00"}, "", phone, None)[1]  # noqa: E731
        self.assertEqual(([r["nome"] for r in house._battery_list([BATTERY])], ask()), (["Fracas"], "Nenhuma bateria fraca (20% ou menos)."))
        self.assertNotIn("bateria", late())
        S.save_config({"numeros": {"bateria_fraca": 30}})
        self.assertEqual([r["nome"] for r in house._battery_list([BATTERY])], ["Fracas", "Porta"])
        self.assertIn("Porta: 27%", ask())
        self.assertIn("A bateria estava em 27%.", late())


if __name__ == "__main__":
    unittest.main()
