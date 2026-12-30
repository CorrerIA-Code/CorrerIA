"""A barra da Conversa larga leva o nome em cada botão (.cb-n), que só aparece com 600 px ou mais; estreita, só o ícone.. Conferido no código da
tela, sem navegador."""
import glob
import os
import re
import unittest

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")


def screen():
    out = []
    for name in ("app.js", "styles.css", "style.css", "index.html"):
        for file in glob.glob(os.path.join(APP, "w*", name)):
            with open(file, encoding="utf-8") as f:
                out.append(f.read())
    return "\n".join(out)


class ConversationWithNames(unittest.TestCase):
    def test_cada_botao_com_o_nome(self):
        source = screen()
        for name in ("Cancelar", "Perguntas prontas", "Enviar"):
            self.assertRegex(source, r'class="cb-n"[^>]*>[^<]*' + re.escape(name), name)

    def test_o_nome_so_com_a_barra_larga(self):
        source = screen()
        self.assertTrue([c for c in re.findall(r"\.([\w-]+)\s*\{\s*container-type:\s*inline-size;?\s*\}", source)
                         if re.search(r"\." + c + r" \.cb-n\s*\{\s*display:\s*none;?\s*\}", source)], "estreita, só o ícone")
        self.assertRegex(source, r"@container \(min-width:\s*600px\)\s*\{[\s\S]*?\.cb-n\s*\{\s*display:\s*inline;?\s*\}")


if __name__ == "__main__":
    unittest.main()
