"""As medidas e as chaves de teste do servidor: o tamanho do que se aceita, em bytes, e o que só vale quando o teste pede."""
import importlib
import importlib.util
import os
import unittest
from unittest import mock

from support import clean, server

FLAGS = {"SIMULATED_VOICE": "OFERTAS_VOZ_SIMULADA", "ALLOW_ALL": "OFERTAS_ALLOW_ALL", "LOCAL_TEST_NETWORK": "OFERTAS_REDE_LOCAL"}


class Settings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.S, cls.folder, cls.log = server()
        cls.addClassCleanup(clean, cls.folder)
        cls.file = importlib.import_module("settings").__file__

    def load(self, **env):
        """O settings.py lido de novo, com estas variáveis e sem as outras de teste."""
        spec = importlib.util.spec_from_file_location("settings_again", self.file)
        module = importlib.util.module_from_spec(spec)
        with mock.patch.dict(os.environ, env):
            for name in set(FLAGS.values()) - set(env):
                os.environ.pop(name, None)
            spec.loader.exec_module(module)
        return module

    def test_the_test_doors_are_shut(self):
        """Sem a variável, ninguém entra sem login, a rede da casa fica fechada e a voz é de verdade; cada uma só abre a dela, e só com 1."""
        self.assertEqual([getattr(self.load(), n) for n in FLAGS], [False] * 3)
        for name, variable in FLAGS.items():
            self.assertEqual([getattr(self.load(**{variable: "1"}), n) for n in FLAGS], [n == name for n in FLAGS])
            self.assertFalse(getattr(self.load(**{variable: "0"}), name))

    def test_how_much_fits(self):
        """Dois megas de um pedido, 24 da Conversa, 64 das fotos, 50 de uma planilha aberta e 300 de um backup."""
        settings = self.load()
        self.assertEqual((settings.MAX_BODY, settings.MAX_CHAT_BODY, settings.MAX_PHOTOS_BODY), (2_097_152, 25_165_824, 67_108_864))
        self.assertEqual((settings.MAX_OPEN, settings.MAX_BACKUP), (52_428_800, 314_572_800))


if __name__ == "__main__":
    unittest.main()
