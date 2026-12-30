"""O botão verde (btn pri) das janelas que criam diz Adicionar, também o que a IA leu; o das que mudam o que já existe, Salvar. A tela lida como
texto."""
import re
import unittest

from tests.base import screen_source


class AddOrSave(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = screen_source()

    def test_as_janelas_de_criar_e_mudar(self):
        for src, id_ in (("cat-salvar", "FC.id"), ("b-salvar", "FB.id"), ("fmeta-salvar", "f.id")):
            self.assertIn(f"data-a=\"{src}\">${{{id_} ? html`${{ic('check')}}Salvar` : html`${{ic('plus')}}Adicionar`}}</button>", self.js, src)
        self.assertEqual(self.js.count("data-a=\"fben-salvar\">${f.id ? html`${ic('check')}Salvar` : html`${ic('plus')}Adicionar`}</button>"), 2,
                         "as milhas e o benefício")
        self.assertIn("${otherButton('senha-salvar')}<button class=\"btn pri\" data-a=\"senha-salvar\">${ic('plus')}Adicionar</button>", self.js, "a Nova senha só cria, com o outro")

    def test_o_novo_lancamento_e_o_novo_investimento(self):
        self.assertIn("${f.duplicando ? '' : otherButton('lf-salvar', 'Adicionar e abrir outro')}<button class=\"btn pri\" data-a=\"lf-salvar\">${ic('plus')}Adicionar</button>", self.js)
        self.assertIn("${f.duplicando ? '' : otherButton('f-salvar')}<button class=\"btn pri\" data-a=\"f-salvar\">${ic('plus')}Adicionar</button>", self.js)
        self.assertIn("<button class=\"btn pri\" data-a=\"lf-salvar\">${ic('check')}Salvar</button>`;", self.js, "o que já existe: Salvar")

    def test_1_163_o_adicionar_e_abrir_outro_em_toda_janela_que_cria(self):
        """O botão com contorno, com o +, à esquerda do Adicionar verde, em toda janela que cria; não ao editar, no Duplicar nem no banco por cima do
        Conferir."""
        self.assertIn("const otherButton = (action, name = 'Adicionar e abrir outro', disabled = false) => html`<button class=\"btn other\" data-a=\"${action}\" data-mais=\"1\" ?disabled=${disabled}>${ic('plus')}${name}</button>`;", self.js)
        for before in ("${FC.id ? '' : otherButton('cat-salvar')}<button class=\"btn pri\" data-a=\"cat-salvar\">",
                      "${FB.id || about ? '' : otherButton('b-salvar')}<button class=\"btn pri\" data-a=\"b-salvar\">",
                      "${f.id ? trashFooter('fmeta-excluir') : otherButton('fmeta-salvar')}<button class=\"btn pri\" data-a=\"fmeta-salvar\">",
                      "${f.id ? trashFooter('horas-apagar') : otherButton('horas-salvar')}<button class=\"btn pri is-wide\" data-a=\"horas-salvar\">"):
            self.assertIn(before, self.js)
        self.assertEqual(self.js.count("${f.id ? trashFooter('fben-excluir') : otherButton('fben-salvar')}<button class=\"btn pri\" data-a=\"fben-salvar\">"), 2,
                         "as milhas e o benefício")
        self.assertEqual(self.js.count("const ADDED = 'Adicionado. Pode adicionar o próximo.';"), 1, "o aviso do PADROES.md")

    def test_o_que_a_ia_leu(self):
        self.assertIn("`Atualizar ${n}` : nl && !ni ? `Adicionar ${n}\\u00a0· ", self.js, "1.192.0: o ponto fica no fim da linha, na quebra")
        self.assertIn("${ic('plus')}Adicionar${n ? ' ' + n : ''}</button>", self.js, "os benefícios encontrados")

    def test_nenhum_verde_cria_com_outro_nome(self):
        greens = re.findall(r'class="btn pri"[^>]*data-a="[a-z-]*salvar"[^>]*>(\$\{[^}]*\}\)?\}?)?([^<$]*)', self.js)
        self.assertGreater(len(greens), 5)
        for _, txt in greens:
            self.assertNotRegex(txt.strip(), r"^(Criar|Cadastrar|Lançar|Salvar e)\b", txt)


if __name__ == "__main__":
    unittest.main()
