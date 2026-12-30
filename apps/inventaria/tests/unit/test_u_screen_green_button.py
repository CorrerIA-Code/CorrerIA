"""O botão verde das janelas que criam (o item, o bem e o consumível novos ou duplicados, a categoria, o cômodo e a tarefa no ResolvIA) diz
Adicionar; o das que mudam o que já existe, Salvar. O app.js lido como texto."""
import os
import re
import unittest

from _boot import helpers

WEB = os.path.join(os.path.dirname(__file__), "..", "..", "app", "web")


def read(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


class Screen11571(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = helpers.screen_source()

    def test_o_item_novo_adiciona_e_o_que_existe_salva(self):
        self.assertIn('const saveLbl = F.id ? html`${ic("check")}Salvar` : html`${ic("plus")}Adicionar`;', self.js)
        self.assertIn('data-ed="save">${saveLbl}</button>', self.js)
        self.assertIn('html`<span class="spin"></span>Salvando` : saveLbl, b);', self.js, "depois do Salvando, o mesmo texto com o ícone")

    def test_categoria_comodo_e_tarefa(self):
        self.assertIn('${id ? "Salvar" : "Adicionar"}</button>', self.js, "a categoria")
        self.assertIn('data-ok disabled>${ic("plus")}Adicionar</button>', self.js, "a tarefa no ResolvIA")
        self.assertIn('data-ok>${ic("plus")}Adicionar</button>', self.js, "o cômodo")

    def test_nada_de_criar_nem_salvar_alguma_coisa(self):
        buttons = re.findall(r'class="btn primary"[^>]*>([^<]*)</button>', self.js)
        for b in buttons:
            self.assertNotRegex(b, r"Criar (?!backup)|Cadastrar|Salvar (item|bem|consumível|alterações)", b)


if __name__ == "__main__":
    unittest.main()
