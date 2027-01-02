"""No site próprio, sem o Home Assistant, o servidor não fala dele nem manda a um menu que ali não existe (erro 52)."""
import os
import re
import sys
import unittest
from types import SimpleNamespace

from support import APP
sys.path.insert(0, APP)
import settings  # noqa: E402
from helpers import own_site  # noqa: E402

INSIDE, SITE = {"X-Ingress-Path": "/api/hassio_ingress/abc"}, {"X-Ingress-Path": "/economia"}
SAID = ["Não consegui salvar. Veja se há espaço livre no Home Assistant e tente de novo.", "Não consegui guardar a foto. Veja se há espaço livre no Home Assistant.", settings.NO_SHARE, settings.NO_RESTORE,
        settings.MEDIA_EXCLUDED, settings.NO_HA_ACCESS, settings.HA_MUTE, settings.HA_REFUSED, "Não achei a localização da Casa no Home Assistant. Confira em Configurações › Sistema › Geral.",
        "Usando a IA preferida do Home Assistant.", "A IA escolhida no Home Assistant não lê imagens. Use uma que leia, como a Anthropic, ou cole o texto da mensagem."]


class OwnSiteTest(unittest.TestCase):
    def test_each_phrase(self):
        for text in SAID:
            self.assertEqual(own_site.said(SimpleNamespace(headers=INSIDE), text), text)
            self.assertEqual(own_site.said(SimpleNamespace(headers={}), text), text, "sem o cabeçalho, não se sabe")
            here = own_site.said(SimpleNamespace(headers=SITE), text)
            self.assertNotIn("Home Assistant", here)
            self.assertNotIn("Configurações › Sistema", here)

    def test_each_phrase_of_the_list_is_in_the_code(self):
        """Uma frase mudada no servidor sem mudar aqui voltaria a citar o Home Assistant no site."""
        code = ""
        for folder, _, files in os.walk(APP):
            if "shared" not in folder:
                for name in files:
                    if name.endswith(".py") and name != "own_site.py":
                        with open(os.path.join(folder, name), encoding="utf-8") as f:
                            code += f.read()
        code = re.sub(r'"\s*\n\s*"', "", code)
        for there, _ in own_site.SAID:
            self.assertIn(there, code)


if __name__ == "__main__":
    unittest.main()
