"""Os tamanhos e os prazos escritos no código, com o número feito à mão: quanto espera um Sim, o maior corpo de um pedido, quando um módulo conta como parado."""
import os
import subprocess
import sys
import unittest

from tests.base import import_server
S = import_server()
import settings  # noqa: E402
from services import app_watch  # noqa: E402

APP = os.path.dirname(os.path.abspath(settings.__file__))


class TheSizes(unittest.TestCase):
    def test_in_numbers(self):
        for where, name, number in ((settings, "PENDING_VALID", 1800), (settings, "MAX_MCP", 1048576), (settings, "MAX_BODY", 3145728), (app_watch, "STOPPED_SEC", 1800)):
            self.assertEqual(getattr(where, name), number, name)

    def test_on_the_computer_only_when_asked(self):
        """Sem a variável, é o módulo de verdade: nada de Ana e Beto na tela de ninguém, e cada pedido no registro."""
        said = []
        for more in ({}, {"CORRERIA_DEV": "1", "CORRERIA_LOG_HTTP": "0"}):
            env = {**{k: v for k, v in os.environ.items() if k not in ("CORRERIA_DEV", "CORRERIA_LOG_HTTP")}, **more}
            said.append(subprocess.run([sys.executable, "-B", "-c", "import settings as s; print(s.DEV, s.LOG_HTTP)"], cwd=APP, env=env, capture_output=True, text=True, check=True).stdout.split())
        self.assertEqual(said, [["False", "True"], ["True", "False"]])
