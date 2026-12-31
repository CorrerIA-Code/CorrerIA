"""As prévias (a demonstração) guardam a Memória da IA com o mesmo tamanho dos módulos: uma frase comprida não sai cortada."""
import re
import unittest
from pathlib import Path

from shared import ai_memory

ROOT = Path(__file__).resolve().parents[2]
PREVIEWS = ("apps/inventaria/preview/preview.js", "apps/gerencia/web/api/demo.js", "apps/cronologia/frontend/preview/mock-api.js", "apps/memoria/frontend/preview/mock-api.js",
            "apps/resolvia/frontend/preview/mock-hass.js")


class MemoryOfTheAi(unittest.TestCase):
    def test_o_tamanho_de_uma_frase_e_quantas_cabem(self):
        for path in PREVIEWS:
            code = (ROOT / path).read_text(encoding="utf-8")
            with self.subTest(path):
                self.assertEqual(set(re.findall(r"texto\)? \|\| [\"']{2}\)[^;\n]{0,60}\.slice\(0, (\d+)\)", code)), {str(ai_memory.MAX_LETTERS)})
                self.assertEqual(set(re.findall(r"\bmax: (\d+) \}", code)), {str(ai_memory.MAX_SENTENCES)})


if __name__ == "__main__":
    unittest.main()
