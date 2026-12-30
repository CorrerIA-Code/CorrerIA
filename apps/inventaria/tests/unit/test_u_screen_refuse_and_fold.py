"""O app.js e o style.css lidos como texto, e o recusar e o fold-all.js pelo Node.

- «Toda busca igual»: dentro de
  todo campo de busca, só «Procurar»; o nome para o leitor de tela diz o quê; o fundo cinza dos campos de busca.
- «Campo obrigatório» (no computador o foco vai para ele; no celular, nunca sozinho): o nome de um item, de um cômodo, de
  uma categoria e de uma tarefa, e o valor de uma venda.
- O Tab não para no Abrir tudo e no Fechar tudo, no X das janelas, na alça de arrastar nem na lixeira de uma linha.
"""
import json
import os
import re
import shutil
import subprocess
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read()


def node(js):
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        raise AssertionError(r.stdout + r.stderr)
    return json.loads(r.stdout.strip().splitlines()[-1])


class Screen1137(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js, cls.css = helpers.screen_source(), read("style.css")

    def test_so_procurar_dentro_de_toda_busca(self):
        searches = re.findall(r'<input[^>]*type="search"[^>]*>', self.js)
        self.assertEqual(len(searches), 3)  # O procurar (o campo de toda tela e janela), o da barra lateral e o da foto na internet
        for b in searches:  # Também a busca de foto na internet (#wq)
            with self.subTest(busca=b[:90]):
                self.assertIn('placeholder="Procurar"', b)
                self.assertRegex(b, r'aria-label="(Procurar[^"]*|\$\{labelText\})"')
        self.assertNotRegex(self.js, r'placeholder="(Buscar|Filtrar|Nome, marca)')
        self.assertIn('`Procurar entre ${plural(n, "item", "itens")}`)', self.js)
        self.assertIn('"Procurar neste cômodo", roomFilter[id])', self.js)
        self.assertIn('searchField("pesq", "Procurar nas pesquisas"', self.js)  # Uma só, no alto

    def test_o_fundo_cinza_das_buscas(self):
        self.assertIn('.input[type="search"] { background: var(--surface-2); border-radius: var(--r); }', self.css)
        self.assertRegex(self.css, r"\.side-search \{[^}]*border: 1px solid var\(--field-line\); border-radius: var\(--r\);[^}]*background: var\(--surface-2\);")
        self.assertNotIn(".homesearch", self.css, "1.216.0: a busca do Agora com o desenho das outras")

    def test_os_campos_obrigatorios(self):
        for field in ('id="sale-form-value"', 'id="cn-name"', 'id="tn-nome"', 'id="f-name"', 'id="rn-name"', 'id="re-name"'):
            with self.subTest(campo=field):
                m = re.search(r"<(?:input|textarea)[^>]*%s[^>]*>" % re.escape(field), self.js)
                self.assertIsNotNone(m)
                self.assertIn('aria-required="true"', m.group(0))
        for refusal in ('refuse(form.name); return; }', 'refuse(form.tarefa); return; }', 'refuse(name ? form.value : form.name); return; }',
                       'refuse($("#re-name", dlg)); return; }', 'if (field) refuse(field); };'):
            self.assertIn(refusal, self.js)
        self.assertIn('.input[aria-required="true"] { border-color: color-mix(in srgb, var(--tag-edge) 55%, var(--field-line)); }', self.css)
        self.assertIn('.input[aria-required="true"][aria-invalid="true"] { border-color: var(--danger); }', self.css)
        self.assertIn('.input[aria-invalid="true"]:focus-visible { outline-color: var(--danger); }', self.css)

    @unittest.skipUnless(shutil.which("node"), "sem o Node")
    def test_recusar_o_foco_so_no_computador(self):
        m = re.findall(r"^function (?:refuse|focusRejected)\(.*?^\}", self.js, re.M | re.S)
        self.assertEqual(len(m), 2)
        js = "\n".join(m) + """
const campo = (top, bottom) => { const feito = [], attrs = {}, ouv = {}; return { feito, attrs, ouv, setAttribute: (k, v) => (attrs[k] = v), removeAttribute: (k) => delete attrs[k], addEventListener: (n, f) => (ouv[n] = f), focus: (o) => feito.push(['foco', o]), scrollIntoView: (o) => feito.push(['rolou', o]), getBoundingClientRect: () => ({ top, bottom }) }; };
const win = (fino) => ({ innerHeight: 800, matchMedia: (q) => ({ matches: q === '(hover: hover) and (pointer: fine)' && fino }) });
const pc = campo(100, 150), cel = campo(100, 150), fora = campo(900, 950);
const r = [refuse(pc, win(true)), refuse(cel, win(false)), refuse(fora, win(false)), refuse(null, win(true))];
const antes = pc.attrs['aria-invalid']; pc.ouv.input();
console.log(JSON.stringify({ r, pc: pc.feito, cel: cel.feito, fora: fora.feito, antes, depois: pc.attrs['aria-invalid'] || null }));
"""
        o = node(js)
        self.assertEqual(o["r"], ["foco", "", "rolou", ""])
        self.assertEqual(o["pc"], [["foco", {"preventScroll": True}], ["rolou", {"block": "center"}]])
        self.assertEqual(o["cel"], [], "no celular, à vista: nem o foco")
        self.assertEqual(o["fora"], [["rolou", {"block": "center"}]], "fora da tela: só a rolagem")
        self.assertEqual((o["antes"], o["depois"]), ("true", None), "escrever tira o vermelho")

    def test_fora_do_tab(self):
        close = re.findall(r'<button[^>]*aria-label="Fechar"[^>]*>', self.js)
        self.assertGreaterEqual(len(close), 30)
        for b in close:
            if "cam-btn" in b:  # a câmera, que não é uma janela
                continue
            with self.subTest(b=b):
                self.assertIn('tabindex="-1"', b)
        for row in ('data-act="app-del" data-id="${a.pacote}" tabindex="-1"', 'data-act="mem-del" data-mid="${x.id}" tabindex="-1"',
                      'data-re="rm" data-i="${i}" tabindex="-1"', 'class="btn ghost icon sm grip" data-arrasta="${group}" tabindex="-1"'):
            self.assertIn(row, self.js)

    @unittest.skipUnless(shutil.which("node"), "sem o Node")
    def test_o_abrir_tudo_e_o_fechar_tudo(self):
        js = "const vm = require('vm'); const ctx = { window: { requestAnimationFrame: (f) => f() } };\n"
        js += "vm.runInNewContext(require('fs').readFileSync(%s, 'utf8'), ctx);\n" % json.dumps(os.path.join(WEB, "fold-all.js"))
        js += """const attrs = {};
const b = { classList: { contains: () => false }, hidden: true, title: '', innerHTML: '', getAttribute: (k) => (k in attrs ? attrs[k] : null), setAttribute: (k, v) => (attrs[k] = String(v)), hasAttribute: (k) => k in attrs };
const h = { getAttribute: () => 'true', hasAttribute: () => true, getClientRects: () => [1] };
ctx.window.dobrarTudo.rotular({ querySelectorAll: (sel) => (sel === '.fold-all-button' ? [b] : [h, h]) });
console.log(JSON.stringify({ tab: attrs.tabindex, hidden: b.hidden }));
"""
        self.assertEqual(node(js), {"tab": "-1", "hidden": False})


if __name__ == "__main__":
    unittest.main()
