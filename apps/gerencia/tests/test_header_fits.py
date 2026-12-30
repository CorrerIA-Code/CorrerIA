"""No computador, o alto é uma grade como o do CorrerIA: o Olá e o título à esquerda, os botões à direita, que quebram a linha e, sem lugar para os
nomes (a janela estreita, o zoom), ficam só com o ícone. A coluna dos botões guarda o lugar deles só com o ícone, e um título comprido quebra em
vez de ficar embaixo deles."""
import os
import re
import unittest

from tests.base import screen_source

WWW = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "www")


def read(name):
    with open(os.path.join(WWW, name), encoding="utf-8") as f:
        return re.sub(r"\s+", " ", f.read())


CSS = read("styles.css")
APP = re.sub(r"\s+", " ", screen_source())


class TestHeaderAdjusts(unittest.TestCase):
    def test_a_grade_com_o_minimo_dos_botoes(self):
        self.assertRegex(CSS, r"\.header \{ display: grid; grid-template-columns: minmax\(0, max-content\) minmax\(280px, 1fr\);")

    def test_os_botoes_quebram_a_linha_e_medem_a_largura(self):
        self.assertRegex(CSS, r"\.top-acts \{ grid-column: 2;[^}]*flex-wrap: wrap; justify-content: flex-end;[^}]*min-width: 0; container-type: inline-size; \}")

    def test_sem_lugar_so_o_icone(self):
        m = re.search(r"@container \(max-width: 560px\) \{(.*?)\} \}", CSS)
        self.assertTrue(m)
        block = m.group(1)
        self.assertIn('.top-acts .mic-top .top-lbl, .top-acts .btn[data-a="ia"] .top-lbl { display: none; }', block)
        self.assertIn(".top-acts .mic-top { width: 44px; padding: 0;", block)

    def test_sem_o_ler_com_ia_no_alto(self):
        # O alto sem o Ler com IA; ele fica no Adicionar
        top = APP[APP.index("function topActions("):APP.index("// Placar de cotações")]
        self.assertNotIn("ia-top", top)
        self.assertNotIn("Ler com IA", top[top.index("return html`"):])
        self.assertIn('<button class="op" data-a="ia" data-v="caixa"><span class="op-ic">${ic(\'ia\')}</span><span class="op-t"><b>Ler com IA</b>', APP)


if __name__ == "__main__":
    unittest.main()
