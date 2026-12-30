"""Os bloqueadores de anúncio do navegador escondem elementos pelas regras genéricas, e classes começadas por «ad-» (o `.ad-t`, o nome do app no
menu) caem nelas. O menu passou a usar o prefixo «nv-»; aqui se confere que nenhuma classe ou id da tela volta a começar por «ad-» (o
`data-a="ad-novo"` é uma ação, não uma classe, e fica)."""
import os
import re
import unittest

WWW = os.path.join(os.path.dirname(os.path.abspath(__file__)), *['..', 'app', 'www'])
# toda palavra que começa por «ad-», menos a ação `ad-novo`
CLASS_NAME = re.compile(r"(?<![\w-])ad-(?!novo\b)[\w-]+")


class NoAdClasses(unittest.TestCase):
    def test_nenhuma_classe_ou_id_com_ad(self):
        for name in ("app.js", "styles.css", "index.html"):
            with open(os.path.join(WWW, name), encoding="utf-8") as f:
                s = f.read()
            findings = sorted(set(m.group(0) for m in CLASS_NAME.finditer(s)))
            self.assertEqual(findings, [], f"{name}: classes ou ids com «ad-», que os bloqueadores de anúncio escondem")

    def test_o_menu_usa_nv(self):
        with open(os.path.join(WWW, "app.js"), encoding="utf-8") as f:
            s = f.read()
        for c in ("add-menu-list", "add-menu-box", "add-menu-app", "add-menu-t", "add-menu-sub", "add-menu-op", "add-menu-window"):
            self.assertIn(c, s)


if __name__ == "__main__":
    unittest.main()
