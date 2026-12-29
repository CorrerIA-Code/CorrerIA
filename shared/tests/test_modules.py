"""A pasta e o identificador de cada módulo (tools/modules.py): o InventarIA é «inventaria», e «inventario» só no que está gravado nas casas."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import modules  # noqa: E402


class Names(unittest.TestCase):
    def test_the_folder_and_the_identifier(self):
        self.assertEqual([modules.module_id(x) for x in ("inventaria", "economia")], ["inventario", "economia"])
        self.assertEqual([modules.folder_of(x) for x in ("inventario", "economia")], ["inventaria", "economia"])
        for folder in modules.IDS:
            self.assertTrue((ROOT / "apps" / folder / "config.yaml").is_file(), folder)

    def test_what_is_stored_in_the_houses_stays(self):
        for line in ('{"app": "inventario"}', "slug: inventario", 'os.path.join(share, "inventario", "integracao.json")', "grava em share/inventario/backups", "Use inventario_buscar_itens",
                     "if (estado.repor.inventario) return;", "http://a1b2c3d4-inventario:8099", "/app/a1b2c3d4_inventario/i/c3", 'reg["lancado_inventario"]', "inventario-2026-01-02-0304.zip",
                     "./dados/inventario:/data", 'z.read("../inventario.json")'):
            self.assertFalse(modules.wrong("apps/economia/app/x.py", line), line)
        self.assertFalse(modules.wrong("apps/inventaria/tests/unit/test_x.py", "def test_zip_sem_inventario(self):"))

    def test_the_name_of_the_module_is_refused(self):
        for line in ("apps/inventario/app", '"../inventario/app"', "/correria/inventario", "from ai import requests_inventario", "class InventarioFalso:", "def _tem_inventario():",
                     "import { inventario } from './wiring.js'", "def test_sem_o_inventario(self):", "integrations/inventario.js"):
            self.assertTrue(modules.wrong("apps/economia/app/x.py", line), line)
        self.assertTrue(modules.wrong("tools/ci_plan.py", 'APPS = ("inventario",)'), "em tools/, só a pasta")

    def test_the_repository_of_today(self):
        self.assertEqual(modules.main(), 0)


if __name__ == "__main__":
    unittest.main()
