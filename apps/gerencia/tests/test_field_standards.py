"""GerencIA 1.119.0, três padrões da família:

- «Toda busca igual»: dentro de todo campo de busca, só «Procurar»; o nome para o leitor
  de tela diz o quê. Aqui as duas buscas (a de Invest e a rápida, o search_field) já tinham o mesmo visual, o .search.
- «Campo obrigatório» (no computador o foco vai para ele; no celular, nunca sozinho): o valor de um lançamento, de um
  investimento, de uma transferência e da cobrança anual, a taxa, o de quem, o nome de um banco, de uma categoria, de um
  benefício, de uma meta e de um fixo novo, e a senha de um PDF.
- O Tab não para no Abrir tudo e no Fechar tudo, no X da janela nem na lixeira de uma linha.
"""
import json
import os
import re
import shutil
import subprocess
import unittest

from tests.base import screen_source

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
WWW = os.path.join(ROOT, "app", "www")


def read(name):
    with open(os.path.join(WWW, name), encoding="utf-8") as f:
        return f.read()


APP = screen_source()
CSS = read("styles.css")


def func(name):
    """O texto de uma function do app.js (até a chave que fecha no começo da linha)."""
    m = re.search(r"^function %s\(.*?^\}" % re.escape(name), APP, re.M | re.S)
    if not m:
        raise AssertionError("sem a function " + name)
    return m.group(0)


def node(js):
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        raise AssertionError(r.stdout + r.stderr)
    return json.loads(r.stdout.strip().splitlines()[-1])


class Search(unittest.TestCase):
    def test_so_procurar_dentro_e_o_nome_diz_o_que(self):
        searches = re.findall(r"<input[^>]*type=\"search\"[^>]*>", APP)
        self.assertGreaterEqual(len(searches), 2)
        for b in searches:
            self.assertIn('placeholder="Procurar"', b)
            self.assertRegex(b, r'aria-label="(Procurar[^"]+|\$\{ph\})"')
        self.assertNotRegex(APP, r'placeholder="(Buscar|Filtrar)')
        self.assertIn('aria-label="Procurar por nome, banco ou pessoa"', APP)
        self.assertIn("searchField('mem', 'Procurar na memória'", APP)

    def test_o_mesmo_visual_nas_duas(self):
        self.assertIn('<div class="search invest-search">', APP)
        self.assertIn('<div class="search search-quick">', APP)
        self.assertRegex(CSS, r"\.search \{[^}]*background: var\(--card-2\)")


class Required(unittest.TestCase):
    FIELDS = ['id="lf-value"', 'id="f-value"', 'data-f="taxa"', 'data-f="terceiro"', 'data-f="nb-nome"', 'id="transfer-v"',
              'id="da-value"', 'id="b-name"', 'id="cat-nome"', 'id="fmeta-gain"', 'id="fmeta-value"', 'id="frem-name"',
              'id="password-form-value"', 'id="apply-v"']

    def test_os_campos_com_aria_required(self):
        for c in self.FIELDS:
            with self.subTest(campo=c):
                ms = re.findall(r"<(?:input|textarea)[^>]*%s[^>]*>" % re.escape(c), APP)
                self.assertTrue(ms, c)
                for m in ms:  # O valor da conta de luz travado (readonly) não é recusado vazio
                    if " readonly" not in m:
                        self.assertIn('aria-required="true"', m)
                self.assertTrue(any('aria-required="true"' in m for m in ms), c)
        self.assertEqual(len(re.findall(r'data-fben="nome" aria-required="true"', APP)), 2, "o nome do benefício e o das milhas")

    def test_a_borda_na_cor_do_app_e_a_vermelha(self):
        self.assertRegex(CSS, r'\.inp\[aria-required="true"\], \.prefix:has\(> input\[aria-required="true"\]\) \{ border-color: color-mix\(in srgb, var\(--accent\) 55%, var\(--field-line\)\); \}')
        self.assertRegex(CSS, r'\.prefix:has\(> input\[aria-invalid="true"\]\):focus-within \{ border-color: var\(--danger\); \}')
        self.assertRegex(CSS, r'\.inp\.error, \.inp\.error:focus, \.inp\[aria-invalid="true"\]')
        # a vermelha vem depois da do app (a mesma força: a de baixo vale)
        self.assertLess(CSS.index('.inp[aria-required="true"], .prefix:has'), CSS.index('.inp.error, .inp.error:focus'))

    def test_a_recusa_logo_depois_de_salvar(self):
        self.assertIn("refusedItems(el);\n  ovSync();", APP.replace("\r\n", "\n"))
        self.assertIn("closest('.page-sheet .dialog-footer button, .page-sheet .btn.pri')) hasSaved();", APP)
        r = func("refusedItems")
        self.assertIn("if (!fields.length || !HAS_SAVED) return;", r, "o foco só logo depois de um Salvar, nunca ao escrever")

    @unittest.skipUnless(shutil.which("node"), "sem o Node")
    def test_o_foco_so_no_computador(self):
        js = func("focusRejected") + """
const campo = (top, bottom) => { const feito = []; return { feito, focus: (o) => feito.push(['foco', o]), scrollIntoView: (o) => feito.push(['rolou', o]), getBoundingClientRect: () => ({ top, bottom }) }; };
const win = (fino) => ({ innerHeight: 800, matchMedia: (q) => ({ matches: q === '(hover: hover) and (pointer: fine)' && fino }) });
const pc = campo(100, 150), cel = campo(100, 150), fora = campo(900, 950);
const r = [focusRejected(pc, win(true)), focusRejected(cel, win(false)), focusRejected(fora, win(false))];
console.log(JSON.stringify({ r, pc: pc.feito, cel: cel.feito, fora: fora.feito }));
"""
        o = node(js)
        self.assertEqual(o["r"], ["foco", "", "rolou"])
        self.assertEqual(o["pc"], [["foco", {"preventScroll": True}], ["rolou", {"block": "center"}]])
        self.assertEqual(o["cel"], [], "no celular, à vista: nem o foco")
        self.assertEqual(o["fora"], [["rolou", {"block": "center"}]], "fora da tela: só a rolagem")


class Tab(unittest.TestCase):
    def test_o_x_da_janela_e_as_lixeiras_das_linhas(self):
        self.assertIn('<button class="icbtn" data-a="fechar" tabindex="-1" aria-label="Fechar">', APP)
        for a in ("mem-del", "email-regra-rm", "senha-apagar", "bc-rm", "bc-adic-rm"):
            with self.subTest(a=a):
                m = re.search(r'<button class="icbtn" data-a="%s"[^>]*>' % a, APP)
                self.assertIsNotNone(m)
                self.assertIn('tabindex="-1"', m.group(0))

    @unittest.skipUnless(shutil.which("node"), "sem o Node")
    def test_o_abrir_tudo_e_o_fechar_tudo(self):
        js = "const vm = require('vm'); const ctx = { window: { requestAnimationFrame: (f) => f() } };\n"
        js += "vm.runInNewContext(require('fs').readFileSync(%s, 'utf8'), ctx);\n" % json.dumps(os.path.join(WWW, "fold-all.js"))
        js += """const attrs = {};
const b = { classList: { contains: () => false }, hidden: true, title: '', innerHTML: '', getAttribute: (k) => (k in attrs ? attrs[k] : null), setAttribute: (k, v) => (attrs[k] = String(v)), hasAttribute: (k) => k in attrs };
const h = { getAttribute: () => 'true', hasAttribute: () => true, getClientRects: () => [1] };
ctx.window.dobrarTudo.rotular({ querySelectorAll: (sel) => (sel === '.fold-all-button' ? [b] : [h, h]) });
console.log(JSON.stringify({ tab: attrs.tabindex, hidden: b.hidden }));
"""
        self.assertEqual(node(js), {"tab": "-1", "hidden": False})


if __name__ == "__main__":
    unittest.main()
