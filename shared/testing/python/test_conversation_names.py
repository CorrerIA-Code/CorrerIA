"""A barra da Conversa larga leva o nome em cada botão (.cb-n), que só aparece com 600 px ou mais; estreita, só o ícone.. Conferido no código da
tela, sem navegador."""
import glob
import os
import re
import unittest

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")


def tela():
    out = []
    for nome in ("app.js", "styles.css", "style.css", "index.html"):
        for arq in glob.glob(os.path.join(APP, "w*", nome)):
            with open(arq, encoding="utf-8") as f:
                out.append(f.read())
    return "\n".join(out)


class ConversaComNomes(unittest.TestCase):
    def test_cada_botao_com_o_nome(self):
        fonte = tela()
        for nome in ("Cancelar", "Perguntas prontas", "Enviar"):
            self.assertRegex(fonte, r'class="cb-n"[^>]*>[^<]*' + re.escape(nome), nome)

    def test_o_nome_so_com_a_barra_larga(self):
        fonte = tela()
        self.assertTrue([c for c in re.findall(r"\.([\w-]+)\s*\{\s*container-type:\s*inline-size;?\s*\}", fonte)
                         if re.search(r"\." + c + r" \.cb-n\s*\{\s*display:\s*none;?\s*\}", fonte)], "estreita, só o ícone")
        self.assertRegex(fonte, r"@container \(min-width:\s*600px\)\s*\{[\s\S]*?\.cb-n\s*\{\s*display:\s*inline;?\s*\}")


if __name__ == "__main__":
    unittest.main()
