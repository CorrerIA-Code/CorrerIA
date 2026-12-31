"""As novidades da versão no Sobre (release_notes.py): o que sai do CHANGELOG.md."""
import os
import tempfile
import unittest

from shared import release_notes

TEXT = """# Mudanças

## 1.2.0

- **Lista**: agora em duas
  colunas, com o `código` e o [guia](https://exemplo.com).
- **Fotos**: maiores.

Um parágrafo solto.

## 1.1.1

  - Um item recuado.

## 1.1.0

## 0.8.0 a 0.8.5

- As primeiras.
"""


class NewsItems(unittest.TestCase):
    def test_o_real_nao_fica_sozinho_no_fim_da_linha(self):
        v = release_notes.separate("## 1.0.0\n\n- **Preço**: de R$ 1.250 por US$ 900, sem o R$ solto.\n")
        self.assertEqual(v[0]["itens"], ["**Preço**: de R$\u00a01.250 por US$\u00a0900, sem o R$ solto."])

    def test_cada_versao_com_os_itens_numa_linha(self):
        v = release_notes.separate(TEXT)
        self.assertEqual([x["versao"] for x in v], ["1.2.0", "1.1.1", "0.8.0"])  # a sem linhas não aparece
        self.assertEqual(v[0]["itens"], ["**Lista**: agora em duas colunas, com o código e o guia.", "**Fotos**: maiores.", "Um parágrafo solto."])
        self.assertEqual(v[1]["itens"], ["Um item recuado."])

    def test_so_as_ultimas(self):
        t = "\r\n".join(f"## 1.{n}.0\r\n\r\n- item {n}\r\n" for n in range(20, 0, -1))
        self.assertEqual([x["versao"] for x in release_notes.separate(t)], ["1.20.0", "1.19.0", "1.18.0", "1.17.0", "1.16.0", "1.15.0"])
        self.assertEqual(release_notes.separate(t, 1), [{"versao": "1.20.0", "itens": ["item 20"]}])

    def test_sem_o_arquivo_ou_vazio(self):
        self.assertEqual(release_notes.separate(None), [])
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(release_notes.read((os.path.join(d, "nada.md"),)), [])
            file = os.path.join(d, "CHANGELOG.md")
            with open(file, "w", encoding="utf-8") as f:
                f.write(TEXT)
            self.assertEqual(release_notes.read((os.path.join(d, "nada.md"), file))[0]["versao"], "1.2.0")
