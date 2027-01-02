"""Uma mensagem ou uma lista colada, separada em itens sem a IA, e várias linhas coladas no campo Item (erro 36)."""
import json
import re
import unittest

from page_functions import on_screen
from support import ROOT

ASKED = {
    "traz 2 leites, detergente e pão de forma": [("Leites", "2"), ("Detergente", ""), ("Pão de forma", "")],
    "Oi amor, por favor compra dois sabonetes e meio quilo de queijo, obrigada": [("Sabonetes", "2"), ("Queijo", "meio quilo")],
    "Lista:\n- Sabonete de erva doce e camomila\n- 500 g de café\n3x Leite 1,5 L\nIogurte (4)\n\n1. Arroz 5 kg": [
        ("Sabonete de erva doce e camomila", ""), ("Café", "500 g"), ("Leite 1,5 L", "3x"), ("Iogurte", "4"), ("Arroz 5 kg", "")],
    "2 pacotes de macarrão; 7 Belo azeite": [("Macarrão", "2 pacotes"), ("Belo azeite", "7")],
    "mercado: banana, maçã": [("Banana", ""), ("Maçã", "")],
    "bom dia": [],
}


class SplitMessageTest(unittest.TestCase):
    def test_each_message(self):
        got = on_screen({"cfg": {}, "run": json.dumps(list(ASKED)) + ".map(function(t){ return splitMessage(t).map(function(i){ return [i.produto, i.quantidade]; }); })"})[0]
        for said, items in zip(ASKED, got):
            self.assertEqual([tuple(i) for i in items], ASKED[said], said)

    def test_paste_in_the_item_field_and_without_ai(self):
        with open(f"{ROOT}/web/screens/list-photo.js", encoding="utf-8") as f:
            code = f.read()
        self.assertRegex(code, r"\$\('new-item'\)\.addEventListener\('paste'")
        with open(f"{ROOT}/web/markup/home-and-list.html", encoding="utf-8") as f:
            button = re.search(r'<button[^>]*id="text-btn"', f.read())[0]
        self.assertNotIn("only-ai", button, "sem a IA, o Colar mensagem também aparece")


if __name__ == "__main__":
    unittest.main()
