"""CorrerIA 1.80.0, três padrões da família, conferidos no código da tela (sem navegador; o que só se vê desenhado fica no tests/test_screen.py):

- «Toda busca igual»: todas as buscas são o search_field (o visual do Procurar das
  Configurações, também na barra lateral); dentro, só «Procurar», e o nome para o leitor de tela diz o quê.
- «Campo obrigatório» (no computador o foco vai para ele; no celular, nunca sozinho): o nome da ronda e o do quadro.
- O Tab não para no Abrir tudo e no Fechar tudo, no X da janela (o Esc fecha), na alça nem na lixeira de uma linha.
"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from tests.base import screen_source

ROOT = Path(__file__).resolve().parent.parent
WWW = ROOT / "app" / "www"
APP = screen_source()
CSS = (WWW / "styles.css").read_text(encoding="utf-8")


def node(js):
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        raise AssertionError(r.stdout + r.stderr)
    return json.loads(r.stdout.strip().splitlines()[-1])


class Search(unittest.TestCase):
    def test_so_procurar_dentro(self):
        searches = re.findall(r'<input[^>]*type="search"[^>]*>', APP)
        self.assertEqual(len(searches), 1, "toda busca é o campoBusca")
        self.assertIn('placeholder="Procurar" aria-label="${ph}"', searches[0])
        self.assertIn("searchField('conv', 'Procurar nas conversas')}</div>", APP, "a da barra lateral diz o quê")
        for ph in re.findall(r"searchField\('\w+', '([^']+)'", APP):
            self.assertTrue(ph.startswith("Procurar"), ph)


class Required(unittest.TestCase):
    def test_o_nome_da_ronda_e_do_quadro(self):
        self.assertIn('''<textarea id="rd-nome" class="inp one-line" rows="1" maxlength="200" aria-required="true" aria-invalid=${ed.falta ? 'true' : nothing}''', APP)
        self.assertIn('''<input id="qd-nome" class="inp" maxlength="200" aria-required="true" aria-invalid=${qd.falta ? 'true' : nothing}''', APP)
        self.assertIn("if (save && ed && !String(ed.nome || '').trim()) { ed.falta = true; toast('Dê um nome à ronda.'); render(); refuse($('#rd-nome')); return; }", APP)
        self.assertIn("if (a !== 'qd-apagar' && !qd.pronta && !String(qd.nome || '').trim()) { qd.falta = true; toast('Dê um nome ao quadro.'); render(); refuse($('#qd-nome')); return; }", APP)
        self.assertIn("{ S.qd.nome = el.value; S.qd.falta = false; }", APP, "escrever tira o vermelho")
        self.assertIn("{ S.ed.nome = el.value; S.ed.falta = false; }", APP)
        self.assertIn('.inp[aria-required="true"] { border-color: color-mix(in srgb, var(--accent) 55%, var(--field-line)); }', CSS)
        self.assertIn('.inp[aria-invalid="true"], .inp[aria-invalid="true"]:focus { border-color: var(--danger); }', CSS)

    @unittest.skipUnless(shutil.which("node"), "sem o Node")
    def test_recusar_o_foco_so_no_computador(self):
        js = "\n".join(re.search(rf"^function {f}\(.*?^\}}", APP, re.M | re.S).group(0) for f in ("focusRejected", "refuse")) + """
const campo = (top, bottom) => { const feito = [], attrs = {}, ouv = {}; return { feito, attrs, ouv, setAttribute: (k, v) => (attrs[k] = v), removeAttribute: (k) => delete attrs[k], addEventListener: (n, f) => (ouv[n] = f), focus: (o) => feito.push(['foco', o]), scrollIntoView: (o) => feito.push(['rolou', o]), getBoundingClientRect: () => ({ top, bottom }) }; };
const win = (fino) => ({ innerHeight: 800, matchMedia: (q) => ({ matches: q === '(hover: hover) and (pointer: fine)' && fino }) });
const pc = campo(100, 150), cel = campo(100, 150), fora = campo(900, 950);
const r = [refuse(pc, win(true)), refuse(cel, win(false)), refuse(fora, win(false))];
const antes = pc.attrs['aria-invalid']; pc.ouv.input();
console.log(JSON.stringify({ r, pc: pc.feito, cel: cel.feito, fora: fora.feito, antes, depois: pc.attrs['aria-invalid'] || null }));
"""
        o = node(js)
        self.assertEqual(o["r"], ["foco", "", "rolou"])
        self.assertEqual(o["pc"], [["foco", {"preventScroll": True}], ["rolou", {"block": "center"}]])
        self.assertEqual(o["cel"], [], "no celular, à vista: nem o foco")
        self.assertEqual(o["fora"], [["rolou", {"block": "center"}]])
        self.assertEqual((o["antes"], o["depois"]), ("true", None), "escrever tira o vermelho")


class Tab(unittest.TestCase):
    def test_fora_do_tab(self):
        self.assertIn('<button class="bt-icon" data-a="janela-fechar" tabindex="-1" aria-label="Fechar">', APP)
        for b in ('data-a="lembrar-apagar" data-v="${x.id}" tabindex="-1"', 'data-a="rd-tira" data-i="${i}" tabindex="-1"',
                  'class="bt-icon small risk" data-a="conv-apagar" data-v="${x.id}" tabindex="-1"',
                  'class="side-x" data-a="conv-apagar" data-v="${x.id}" tabindex="-1"', 'class="bt-icon grip" data-arrasta="${group}" tabindex="-1"'):
            self.assertIn(b, APP)

    def test_o_esc_fecha_a_janela(self):
        self.assertRegex(APP, r"if \(ev\.key === 'Escape' && document\.getElementById\('window'\) && !CAM[^\n]*\) \{\s*ev\.preventDefault\(\);\s*if \(S\.sair\) \{ S\.sair = false; render\(\); \} else if \(S\.qdVer\) \{ S\.qdVer = false; render\(\); \} else closeWindow\(\);")

    @unittest.skipUnless(shutil.which("node"), "sem o Node")
    def test_o_abrir_tudo_e_o_fechar_tudo(self):
        js = "const vm = require('vm'); const ctx = { window: { requestAnimationFrame: (f) => f() } };\n"
        js += "vm.runInNewContext(require('fs').readFileSync(%s, 'utf8'), ctx);\n" % json.dumps(str(WWW / "fold-all.js"))
        js += """const attrs = {};
const b = { classList: { contains: () => false }, hidden: true, title: '', innerHTML: '', getAttribute: (k) => (k in attrs ? attrs[k] : null), setAttribute: (k, v) => (attrs[k] = String(v)), hasAttribute: (k) => k in attrs };
const h = { getAttribute: () => 'true', hasAttribute: () => true, getClientRects: () => [1] };
ctx.window.dobrarTudo.rotular({ querySelectorAll: (sel) => (sel === '.fold-all-button' ? [b] : [h, h]) });
console.log(JSON.stringify({ tab: attrs.tabindex }));
"""
        self.assertEqual(node(js), {"tab": "-1"})


if __name__ == "__main__":
    unittest.main()
