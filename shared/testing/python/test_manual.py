"""«Como faço para…?»: o manual.py, igual nos apps em Python, com um manual de mentira e com o de verdade deste app: a pergunta de
como usar, a busca pelas palavras, os caminhos da tela e o que vai no pedido à IA. Arquivo igual nos cinco."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
NAME = {"gerencia": "GerencIA", "inventaria": "InventarIA", "economia": "EconomIA", "odisseia": "OdisseIA", "correria": "CorrerIA"}[APP.parent.name]
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))
from shared import manual  # noqa: E402
from shared.text import fold_keep_spaces

DOC = """# O app

Este app cuida da casa.

## Avisos

Em **Configurações › Opções › Avisos**, ligue **Avisar no celular** (desligado de início; 1.20.0). Veja [o site](https://site.exemplo).

- **Horário**: a hora em que o aviso chega.
- Cada pessoa recebe no celular dela,
  o que está ligado a ela.

```yaml
aviso: nada disto entra
```

### Tocar alto

O aviso toca alto, como um despertador. Abra **Mais › Família** e toque na pessoa.

## Lista de compras

No ResolvIA, em **Mais › Configurações › Opções › Listas**, escolha a lista. Ligado lá, em **Mais › Lojas**.

1. Toque em **Pôr na lista**.
2. Escolha a quantidade.

## Comprido

""" + "Uma frase sobre a varanda e o jardim da casa. " * 60 + "\n"


class TheManual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = Path(tempfile.mkdtemp(prefix="manual-"))
        cls.addClassCleanup(shutil.rmtree, cls.folder, True)
        cls.file = cls.folder / "DOCS.md"
        cls.file.write_text(DOC, encoding="utf-8")
        cls.nothing_val = str(cls.folder / "nada.md")
        cls.m = manual.Manual("CronologIA", [cls.nothing_val, str(cls.file)])

    def test_a_pergunta_de_como_usar(self):
        for q in ("Como faço para avisar o remédio?", "onde ligo isso?", "dá pra tirar foto?", "Tem como dividir?", "e como apago?", "cadê o botão?", "para que serve o placar?", "não acho a lista"):
            self.assertTrue(manual.how(q), q)
        for q in ("Como está a casa hoje?", "como foi a semana?", "O que está atrasado?", "Quanto gastei?", "Põe leite na lista", "onde está a furadeira?", "", None):
            self.assertFalse(manual.how(q), str(q))

    def test_as_palavras_sem_o_fim(self):
        self.assertEqual(len({manual.root(p) for p in ("aviso", "avisar", "avisos", "notificacao", "alerta")}), 1)
        self.assertEqual(manual.root("mercado"), manual.root("mercados"))
        self.assertEqual(manual.root("por"), manual.root("adicionar"))
        self.assertEqual(manual.root("luz"), "luz")
        self.assertEqual(fold_keep_spaces("Configurações"), "configuracoes")

    def test_os_trechos(self):
        ts = manual.separate(DOC)
        notice = next(t for t in ts if t["texto"].startswith("Em **Configurações"))
        self.assertEqual((notice["titulo"], notice["onde"]), ("Avisos", ""))
        self.assertEqual(notice["texto"], "Em **Configurações › Opções › Avisos**, ligue **Avisar no celular** (desligado de início). Veja o site.")
        self.assertTrue(next(t for t in ts if "Horário" in t["texto"])["onde"].startswith("Em **Configurações › Opções › Avisos"))
        self.assertIn("- Cada pessoa recebe no celular dela, o que está ligado a ela.", [t["texto"] for t in ts])
        self.assertIn("Avisos › Tocar alto", [t["titulo"] for t in ts])
        self.assertFalse([t for t in ts if "yaml" in t["texto"] or "nada disto" in t["texto"]])
        long = [t for t in ts if t["titulo"] == "Comprido"]
        self.assertGreaterEqual(len(long), 3)
        self.assertTrue(all(len(t["texto"]) <= 1100 for t in long))
        self.assertEqual(manual.separate(""), [])
        self.assertEqual(manual.separate("### Só isto\n\nTexto.")[0]["titulo"], "Só isto")
        self.assertEqual(manual.separate('<h1 align="center">GerencIA</h1>\n\nTexto.')[0]["titulo"], "GerencIA", "o título centralizado")

    def test_acha_pelas_palavras(self):
        m = self.m
        self.assertEqual(m.search_for("como recebo uma notificação no telefone?")[0]["titulo"], "Avisos")
        self.assertEqual(m.search_for("como faço tocar alto?")[0]["titulo"], "Avisos › Tocar alto")
        self.assertEqual((m.search_for("submarino nuclear"), m.search_for("como?")), ([], []))
        self.assertEqual(len(m.search_for("a varanda e o jardim", 7, 1200)), 1, "não passa do tamanho")
        self.assertEqual(manual.Manual("ResolvIA", [self.nothing_val]).search_for("aviso"), [], "sem o arquivo, nada")

    def test_os_caminhos_da_tela(self):
        m, av, fa = self.m, ["Mais", "Configurações", "Opções", "Avisos"], ["Mais", "Família"]
        self.assertEqual([list(c) for c in m.known_items()], [av, av[:3], fa])
        self.assertEqual([list(c) for c in m.paths("Abra **Mais › Família**. Antes, ligue em Configurações > Opções > Avisos.")], [fa, av])
        for txt, n in (("Abra Mais › Família", 0), ("Toque em Mais › Foguetes.", 2), (None, 2)):
            self.assertEqual(m.paths(txt, n), [])
        # o manual escreve até a chave: a resposta que para no cartão dela também abre
        background = self.file.with_name("fundo.md")
        background.write_text("# App\n\n## Receita\n\nLigue em **Mais › Configurações › Opções › Nova folha › Receita da internet**.", encoding="utf-8")
        self.assertEqual([list(c) for c in manual.Manual("MemorIA", [str(background)]).paths("Ligue em Mais › Configurações › Opções › Nova folha.")],
                         [["Mais", "Configurações", "Opções", "Nova folha"]])
        self.assertEqual([list(c) for c in m.paths("Fica em Mais › Configurações › Opções.")], [av[:3]], "a que para na aba abre a aba")
        self.assertIn("Listas", [c[-1] for c in manual.Manual("ResolvIA", [str(self.file)]).known_items()], "no próprio app, o caminho é dele")

    def test_o_que_vai_no_pedido(self):
        m = self.m
        b = m.block(["oi", "Como faço para avisar no celular?"], '{"avisar":false}')
        self.assertTrue(b.startswith("A pessoa pode estar perguntando como usar o CronologIA"))
        self.assertIn("Manual do CronologIA:\n[Avisos]\nEm **Configurações › Opções › Avisos**", b)
        self.assertIn("«Não achei isso no manual do CronologIA.»", b)
        self.assertTrue(b.endswith('O que está ligado agora: {"avisar":false}'))
        self.assertEqual([m.block(["O que está atrasado?"]), m.block([]), manual.Manual("ResolvIA", [self.nothing_val]).block(["como faço isso?"])], ["", "", ""])
        self.assertIn("[Avisos › Tocar alto]", m.block(["Como faço para tocar alto?", "e onde liga?"]), "a pergunta curta vale com a de antes")
        self.assertIn("(nenhum trecho fala disso)", m.block(["Como monto um submarino?"]))
        self.assertNotIn("ligado agora", m.block(["Como faço para tocar alto?"]))

    def test_a_ferramenta(self):
        r = self.m.response("avisar no celular", "{}")
        self.assertTrue(r.startswith("O que o manual do CronologIA diz."))
        self.assertIn("\nTelas: Mais › Configurações › Opções › Avisos", r)
        self.assertTrue(r.endswith("\nO que está ligado agora: {}"))
        self.assertNotIn("Telas:", self.m.response("quantidade"))
        self.assertIn("não fala disso", self.m.response("submarino"))
        self.assertIn("«como faço para…»", self.m.description())

    def test_o_manual_deste_app(self):
        my_one = manual.Manual(NAME)
        self.assertGreater(len(my_one.excerpts()), 60)
        self.assertGreater(len(my_one.known_items()), 10)
        for file in sorted(APP.parent.glob("Dockerfile*")):  # o CorrerIA tem um só para o amd64
            self.assertRegex(file.read_text(encoding="utf-8"), r"(?m)^COPY DOCS\.md /app/DOCS\.md$", f"o DOCS.md vai na imagem do {file.name}")


if __name__ == "__main__":
    unittest.main()
