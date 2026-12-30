"""As frases e os nomes que valem para os 8 apps, conferidos no código: o que falhou («Não consegui…», nunca «Não deu para»), «o» para todo app, a
falta de conexão, a busca sem nada, o microfone, o ZIP sem as chaves, o gráfico do valor daqui a um ano e o repositório com o nome de quem mantém."""
import os
import re
import unittest

from _boot import UnitBase, facade, server as S

from _boot import helpers

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def le(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class TestSentences(UnitBase):
    def test_nao_consegui(self):
        """Nenhum texto do app diz «Não deu para»: na família é «Não consegui». A da resposta da IA que o app não lê é a única (o texts.md da ui-writing)."""
        for file, source in (("o servidor", facade.source(os.path.join(ROOT, "app"))), ("app.js", helpers.screen_source()), ("index.html", le("app", "web", "index.html"))):
            did_find = [l.strip()[:120] for l in source.splitlines() if re.search(r"[\"'`>«(]N[ãa]o deu para (?!ler a resposta da IA\. Tente de novo\.)", l)]
            self.assertEqual(did_find, [], file)

    def test_o_app(self):
        """Todo app da família é «o»: o CronologIA, o MemorIA, o EconomIA…"""
        wrong = re.compile(r"\b(?:[Aa]|[Dd]a|[Nn]a|[Pp]ela|[Àà]) (?:CronologIA|MemorIA|EconomIA|OdisseIA|GerencIA|ResolvIA|InventarIA|CorrerIA)\b(?! Code)")
        for name, text in (("a tela", helpers.screen_source()), ("requests_inventaria.py", le("app", "ai", "requests_inventaria.py")), ("DOCS.md", le("DOCS.md")), ("README.md", le("README.md"))):
            self.assertEqual([m.group(0) for m in wrong.finditer(text)], [], name)

    def test_sem_conexao_e_busca(self):
        js = helpers.screen_source()
        for sentence in ('"Home Assistant"}.`, "Tente de novo."]', 'app: ["O InventarIA não respondeu.", "Espere um pouco e tente de novo."]',
                      "Nada com esse nome. Tente outra palavra.", "Não consegui abrir o microfone. Tente de novo.", "As chaves das Integrações não vão junto."):
            self.assertIn(sentence, js)
        # o campo de busca das listas mora num lugar só (o procurar); à parte, o da barra lateral e o da foto na internet
        fields = [l for l in js.splitlines() if re.search(r'<input[^>]*type="search"', l)]
        self.assertEqual([next((n for n in ("const searchFor", "side-search", 'id="wq"') if n in l), l.strip()[:80]) for l in fields], ["side-search", "const searchFor", 'id="wq"'])
        self.assertEqual(js.count("Nada com esse nome"), 1, "a frase de quando nada casa mora num lugar só")

    def test_zip_sem_chaves(self):
        """O README do ZIP avisa que as chaves ficam de fora."""
        self.assertIn("As chaves das Integrações não vão junto", S.README_ZIP)

    def test_grafico_do_valor(self):
        """O nome diz o que o gráfico mostra; o código dele (o que a casa já guardou) não muda."""
        self.assertIn("Valor dos bens daqui a um ano", le("app", "services", "charts_inventaria.py"))
        self.assertIn("Valor dos bens daqui a um ano", le("app", "reports", "report_inventaria.py"))
        self.assertIn('"id": "depreciacao", "titulo": "Valor dos bens daqui a um ano"', le("app", "services", "charts_inventaria.py"))

    def test_repositorio(self):
        y = le("..", "..", "repository.yaml")  # um só, na raiz
        self.assertRegex(y, r'(?m)^maintainer: CorrerIA Code$')
        self.assertRegex(y, r'(?m)^url: "https://github\.com/')


if __name__ == "__main__":
    unittest.main()
