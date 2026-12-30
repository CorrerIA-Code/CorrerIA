"""Toda escolha em botões (o chip) tem o ícone antes do nome."""
import os
import re
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "app", "web")
# o que conta como ícone dentro de uma escolha: o ic, o ic_txt, o ícone passado à chip e a bolinha da cor
ICON_DEFAULT = re.compile(r"\bic\(|icTxt\(|\biconName\b|catPoint\(|class=\"dot\"|class=\"sw\"")


def _calls(js):
    """Os argumentos de cada chip("…", …), separados pelas vírgulas de fora dos parênteses e dos textos."""
    out = []
    for m in re.finditer(r'(?<![\w.])chip\("', js):
        i, level, arg, args, quotes = m.end() - 1, 1, "", [], None
        while level:
            c = js[i]
            if quotes:
                quotes = None if c == quotes else quotes
            elif c in "\"'`":
                quotes = c
            elif c in "([{":
                level += 1
            elif c in ")]}":
                level -= 1
            if level == 1 and c == "," and not quotes:
                args.append(arg.strip()); arg = ""
            elif level:
                arg += c
            i += 1
        args.append(arg.strip())
        out.append(args)
    return out


class Choices(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = helpers.screen_source()

    def test_toda_escolha_tem_icone(self):
        without = []
        for m in re.finditer(r'<(label|button)[^>]*class="chip[ "][^`]*?</(label|button)>', self.js):
            if not ICON_DEFAULT.search(m.group(0)):
                without.append(f"{self.js.count(chr(10), 0, m.start()) + 1}: {m.group(0)[:90]}")
        self.assertEqual(without, [], "escolhas sem ícone")

    def test_a_chip_de_cada_janela_recebe_o_icone(self):
        # as chip(name, value, label, on) das janelas em lote: o Manter e as outras com o ícone no 5º
        defs = re.findall(r"const chip = \(name, value, label, on = false(, iconName = \"\")?\)", self.js)
        self.assertTrue(defs)
        self.assertEqual([d for d in defs if not d], [], "toda chip() aceita o ícone")
        without = [", ".join(a) for a in _calls(self.js) if len(a) < 5 and not ICON_DEFAULT.search(a[2])]
        self.assertEqual(without, [], "chip() chamada sem o ícone (o 5º, ou o ícone já no nome)")

    def test_nenhum_css_esconde_o_icone_de_um_botao(self):
        # Por falta de lugar, só o no-clipping.js tira, medindo, e só
        # no fim (o texto em duas linhas, a letra até 80%); as abas das Configurações são as únicas sem o ícone no celular
        with open(os.path.join(WEB, "style.css"), encoding="utf-8") as f:
            css = re.sub(r"/\*.*?\*/", "", f.read(), flags=re.S)
        they_hide = []
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            if re.search(r"(?:^|;)\s*(?:display:\s*none|visibility:\s*hidden)", body.strip()):
                they_hide += [s.strip() for s in re.split(r",(?![^(]*\))", selectors) if re.search(r"(?:^|[\s>])(?:\.ic|svg|\.dot)\S*$", s.strip())]
        self.assertEqual([s for s in they_hide if not s.startswith(".more-tabs")], [])

    def test_a_medida_do_semcorte_vale_com_o_movimento_reduzido(self):
        # com 0,01 ms (e não 0 s), a letra e a altura mudadas pelo no-clipping.js ainda eram as de antes na hora de medir
        with open(os.path.join(WEB, "style.css"), encoding="utf-8") as f:
            css = f.read()
        self.assertIn("transition-duration: 0s !important", css)
        self.assertNotRegex(css, r"transition-duration:\s*0?\.\d+ms")

    def test_o_botao_que_conta_nao_perde_o_icone(self):
        # o Usar fotos e o Usar foto: o nome muda no span, e o check fica
        self.assertNotIn("okBtn.textContent", self.js)
        self.assertNotIn('ok.textContent = "Usar foto"', self.js)
        self.assertIn('$("span", okBtn).textContent = n > 1 ? `Usar ${n} fotos` : "Usar foto";', self.js)
        self.assertIn('data-ok disabled>${ic("check")}<span>Usar foto</span></button>', self.js)

    def test_os_icones_das_duracoes(self):
        self.assertIn('${icTxt("check", "A mesma")}', self.js)
        self.assertIn('${icTxt("calendar", t)}', self.js)
        self.assertIn('${icTxt("edit", "Outra")}', self.js)
        self.assertIn('icTxt(k === "" ? "close" : k === "outra" ? "edit" : "calendar", t)', self.js)

    def test_os_valiosos_sem_a_nota_e_sem_o_amados_odiados(self):
        for outside in ("Valiosos sem foto ou nota", "gostosData", "duplas(", '"Amados × odiados"', "sem foto e nota"):
            self.assertNotIn(outside, self.js, outside)
        self.assertIn('title: "Valiosos sem foto", d: v,', self.js)


if __name__ == "__main__":
    unittest.main()
