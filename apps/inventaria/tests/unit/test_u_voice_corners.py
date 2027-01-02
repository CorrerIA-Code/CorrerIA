"""O Falar no limite (o tamanho do áudio, por quanto tempo vale o assistente achado, o idioma) e uns restos: o Notebook noutra pasta, o nome de um
programa, as cópias antigas e o que vai à lista de compras. Casa de teste; chaves e áudios inventados."""
import http.client
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

from _ask import ask
from _boot import UnitBase, helpers

from ai import speech
from data import files
from routes import apps as routes_apps
from services import computer_apps
import settings


class Voice(UnitBase):
    def setUp(self):
        super().setUp()
        for p in (mock.patch.object(settings, "SUPERVISOR_TOKEN", "x"), mock.patch.dict(speech._voice_cache, at=0.0, value=None)):
            p.start()
            self.addCleanup(p.stop)

    def test_the_size_of_the_audio(self):
        """16 mil amostras de 2 bytes por segundo: de 0,4 segundo a 5 minutos e 5 segundos."""
        self.assertEqual((speech.VOICE_MIN, speech.VOICE_MAX), (12_800, 9_760_000))

    def engine(self, now, pipelines=(), engines=(), error=None):
        ws = mock.Mock(side_effect=error) if error else lambda c: {"pipelines": list(pipelines)}
        with mock.patch.object(speech.time, "time", lambda: now), mock.patch.object(speech.home_assistant, "ha_ws", ws), \
                mock.patch.object(speech, "stt_entities", lambda: list(engines)), mock.patch.object(speech, "stt_language", lambda engine, wanted: wanted):
            return speech.voice_engine_ha()

    def test_for_how_long(self):
        """O assistente achado vale um minuto; com o Home Assistant reiniciando, pergunta de novo em 30 segundos."""
        one, two = ({"id": "1", "stt_engine": f"stt.{n}", "language": "pt-BR", "name": n} for n in ("um", "dois"))
        self.assertEqual([self.engine(1000.0 + s, [p])["engine"] for s, p in ((0, one), (59, two), (60, two))], ["stt.um", "stt.um", "stt.dois"])
        down = settings.ApiError(504, "sem resposta")
        self.assertIsNone(self.engine(2000.0, error=down))
        self.assertIsNone(self.engine(2029.0, [one]))
        self.assertEqual(self.engine(2030.0, [one])["engine"], "stt.um")

    def test_the_language(self):
        """A fala escolhida usa o idioma do assistente da casa; sem assistente nenhum, português."""
        self.store.settings["voice_stt"] = "stt.escolhida"
        engines = [{"id": "stt.escolhida", "name": "Escolhida"}]
        self.assertEqual(self.engine(1000.0, [{"id": "1", "stt_engine": "stt.outra", "language": "es-ES", "name": "Casa"}], engines)["language"], "es-ES")
        self.assertEqual(self.engine(2000.0, [], engines)["language"], "pt-BR")

    def test_what_the_home_assistant_answered(self):
        """Só de 200 a 299 a fala foi aceita; um 300 é uma falha."""
        said = []
        for status in (200, 299, 300):
            conn = mock.Mock()
            conn.getresponse.return_value = mock.Mock(status=status, read=lambda: json.dumps({"result": "success", "text": "duas pilhas"}).encode())
            with mock.patch.object(http.client, "HTTPConnection", lambda *a, c=conn, **k: c), mock.patch.object(settings, "HA_API", "http://casa.exemplo/core/api"), \
                    mock.patch.object(speech, "voice_engine", lambda: {"engine": "stt.um", "name": "Um", "language": "pt-BR"}):
                try:
                    said.append(speech.voice_text(b"\0" * 20_000)["text"])
                except settings.ApiError as e:
                    said.append(e.status)
        self.assertEqual(said, ["duas pilhas", "duas pilhas", 502])


class Rest(UnitBase):
    def test_the_notebook_in_another_folder(self):
        """O endereço do estado do Notebook pode vir de fora."""
        out = subprocess.run([sys.executable, "-c", "import server; from integrations import notebook; print(notebook.NB_STATE_FILE)"], cwd=helpers.APP, capture_output=True, text=True, check=True,
                             env={**os.environ, "INV_NOTEBOOK": "/x/estado.json"})
        self.assertEqual(out.stdout.strip(), "/x/estado.json")

    def test_the_name_of_a_program(self):
        """Um nome do tamanho justo entra; uma letra a mais, não."""
        self.assertEqual(computer_apps.pc_name(" a " + "b" * (computer_apps.PC_NAME_MAX - 2)), "a " + "b" * (computer_apps.PC_NAME_MAX - 2))
        self.assertApiError(400, computer_apps.pc_name, "b" * (computer_apps.PC_NAME_MAX + 1))

    def test_the_copies_that_stay(self):
        """As cópias automáticas que passam do número da casa saem; a de antes de importar, com o motivo, fica."""
        self.store.settings["versoes_guardar"] = 2
        names = [f"inventario-202611{d:02d}-100000.json" for d in range(1, 6)]
        for n in names:
            files.write_json_atomic(os.path.join(settings.HISTORY_DIR, n), {"rooms": [], "items": []})
        files.write_json_atomic(os.path.join(settings.HISTORY_DIR, settings.HISTORY_REASONS), {names[0]: "import"})
        self.store.prune_history()
        self.assertEqual(sorted(n for n in os.listdir(settings.HISTORY_DIR) if n.startswith("inventario-")), [names[0], names[3], names[4]])
        self.assertEqual(files.read_json(os.path.join(settings.HISTORY_DIR, settings.HISTORY_REASONS)), {names[0]: "import"})

    def test_what_goes_to_the_shopping(self):
        """Pôr na lista leva a lista escolhida e o Desfazer; repor leva a duração; tirar não leva nada disso."""
        sent = []
        it = {"id": "con-001", "name": "Café", "dur": 30}
        body = {"item": "con-001", "lista": " Semanal  da casa ", "desfazer": True}
        asked = []
        with mock.patch.object(routes_apps.economia, "economia_consumable", lambda iid: asked.append(iid) or it), \
                mock.patch.object(routes_apps.economia, "economia_request", lambda m, q, r: sent.append(r) or {}), mock.patch.object(routes_apps.economia, "list_remember"):
            for action in ("lista", "repor", "tirar_lista"):
                self.assertEqual(ask("POST", "/api/economia/compras", {**body, "acao": action})[0], 200)
            ask("POST", "/api/economia/compras", {"acao": "lista", "lista": " "})
        self.assertEqual(sent, [{"nome": "Café", "acao": "lista", "lista": "Semanal da casa", "desfazer": True}, {"nome": "Café", "acao": "repor", "dias": 30},
                                {"nome": "Café", "acao": "tirar_lista"}, {"nome": "Café", "acao": "lista"}])
        self.assertEqual(asked, ["con-001"] * 3 + [""])


if __name__ == "__main__":
    unittest.main()
