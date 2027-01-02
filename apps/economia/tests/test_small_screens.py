"""O que é pequeno e vale em toda tela: a Conversa ao lado no monitor, a janela de um campo só, os Filtros para dentro, a chave sem quadro, os dois links do fim do
Mais e o teclado dentro de outra página (Telas celular 15 e 16; Telas computador 10, 11, 13 e 15). Casa inventada."""
import json
import os
import re
import shutil
import subprocess
import unittest

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(APP))
WEB = os.path.join(APP, "web")


def read(*path):
    with open(os.path.join(*path), encoding="utf-8") as f:
        return f.read()


class Small(unittest.TestCase):
    def test_a_conversa_no_monitor_encolhe_a_tela(self):
        css = read(WEB, "styles", "now.css")
        self.assertRegex(css, r"min-width:1600px\)\{body:has\(#chat:not\(\[hidden\]\)\) \.wrap\{margin-right:")

    def test_os_filtros_ficam_para_dentro_e_a_chave_sem_quadro(self):
        css = read(WEB, "styles", "folds-and-charts.css")
        self.assertIn("border-left:2px solid", re.search(r"#filters,#report-filters-body\{([^}]*)\}", css)[1])
        rule = re.search(r"\.report-items\{([^}]*)\}", css)[1]
        self.assertNotIn("border", rule)
        for page in (read(WEB, "markup", "settings.html"), read(WEB, "screens", "offers.js")):
            label = re.search(r'<label class="([^"]*report-items[^"]*)">', page)[1]
            self.assertEqual(label, "report-items")

    def test_relatar_problema_e_meu_github_lado_a_lado(self):
        self.assertRegex(read(WEB, "screens", "about.js"), r'(?s)sb-links">.*Relatar problema.*Meu GitHub.*</div>')
        self.assertIn(".sb-links{display:grid;grid-template-columns:repeat(2", read(WEB, "styles", "now.css"))


@unittest.skipUnless(shutil.which("node"), "sem o Node")
class Keyboard(unittest.TestCase):
    def takes(self, inside=True, typing="BODY", has_focus=False, width=800):
        """Abre o own-keyboard.js numa página de mentira e diz se ela pegou o teclado."""
        code = read(ROOT, "shared", "web", "own-keyboard.js")
        run = """const on = {}; let took = 0; const o = %s;
            const win = {innerWidth:o.width, focus:() => took++, addEventListener:(n, f) => on[n] = f, parent:{document:{activeElement:{tagName:o.typing}}}, frameElement:{}};
            win.top = o.inside ? {} : win;
            const doc = {hidden:false, hasFocus:() => o.has, addEventListener:(n, f) => on[n] = f};
            new Function('window', 'document', %s)(win, doc); on.load && on.load(); console.log(took);"""
        opts = json.dumps({"inside": inside, "typing": typing, "has": has_focus, "width": width})
        return int(subprocess.run(["node", "-e", run % (opts, json.dumps(code))], capture_output=True, text=True, check=True).stdout)

    def test_o_modulo_ouve_o_teclado_assim_que_abre(self):
        self.assertEqual(self.takes(), 1)
        self.assertEqual(self.takes(inside=False), 0, "sozinho na aba, o navegador já cuida")
        self.assertEqual(self.takes(typing="INPUT"), 0, "não tira o cursor de quem escreve na página de fora")
        self.assertEqual(self.takes(has_focus=True), 0)
        self.assertEqual(self.takes(width=0), 0, "escondido, fica quieto")
        self.assertIn("own-keyboard.js", read(APP, "page", "painel.html") if os.path.exists(os.path.join(APP, "page", "painel.html")) else read(WEB, "page.html"))

    def test_a_janela_de_um_campo_so(self):
        code = read(WEB, "components", "small-window.js").replace("export function", "function").split("document.addEventListener")[0]
        run = code + """;const body = (fields, more) => ({querySelectorAll:() => ({length:fields}), querySelector:() => more ? {} : null});
            console.log(JSON.stringify([isOneField(body(1, false)), isOneField(body(2, false)), isOneField(body(1, true)), isOneField(body(0, false))]));"""
        out = subprocess.run(["node", "-e", run], capture_output=True, text=True, check=True).stdout
        self.assertEqual(json.loads(out), [True, False, False, False])


if __name__ == "__main__":
    unittest.main()
