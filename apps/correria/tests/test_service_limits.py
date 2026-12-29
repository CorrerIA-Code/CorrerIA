"""O tamanho que cada serviço de fora aceita: a tabela, o que ela recusa e o número novo valendo na hora em cada um."""
import importlib
import unittest
import unittest.mock as mock

importlib.import_module("tests.test_server")  # abre o servidor de teste, com o app no caminho

from data import tables
from integrations import alexa, notebook, telegram, whatsapp
from services import service_limits as L


def lower(**changes):
    """A tabela com estes números: lower(alexa={"letras": 300})."""
    data = {service: {**fields, **changes.get(service, {})} for service, fields in tables.OTHERS.data(L.TABLE).items()}
    return mock.patch.object(tables, "service_limit", lambda service, field: data[service][field])


class TestTable(unittest.TestCase):
    def test_a_limit_that_makes_no_sense_does_not_enter(self):
        good = tables.OTHERS.data(L.TABLE)
        L.check_table(good)
        for service, fields in L.RANGES.items():
            for field, (low, high) in fields.items():
                for value in (0, low - 1, high + 1, -1, None, str(low), float(low), True):
                    with self.subTest(service=service, field=field, value=value), self.assertRaisesRegex(ValueError, f"{service}.{field}"):
                        L.check_table({**good, service: {**good[service], field: value}})
        for bad in ([], None, {}, {**good, "telegram": []}, {k: v for k, v in good.items() if k != "alexa"}):
            with self.assertRaises(ValueError):
                tables.OTHERS.valid[L.TABLE](bad)

    def test_a_service_with_one_more_field_still_enters(self):
        good = tables.OTHERS.data(L.TABLE)
        L.check_table({**good, "outro": {"letras": 1}, "alexa": {**good["alexa"], "novo": 0}})


class TestUsed(unittest.TestCase):
    def test_the_new_number_is_used_at_once(self):
        wa, bot = whatsapp.WhatsApp("1", "t"), telegram.Bot("1:x", "http://127.0.0.1:9")
        self.assertEqual((wa._size("letras"), wa._size("letras_com_botoes"), bot.max_text), (4000, 1024, 4096))
        with lower(whatsapp={"letras": 2096, "letras_com_botoes": 600}, telegram={"letras": 2000}, alexa={"letras": 300, "letras_por_fala": 120, "letras_do_item": 60}):
            self.assertEqual((wa._size("letras"), wa._size("letras_com_botoes"), bot.max_text), (2000, 600, 2000))
            self.assertTrue(all(len(p) <= 120 for p in alexa._partes("Uma frase inventada. " * 40)))
            with self.assertRaisesRegex(alexa.ErroAlexa, "grande demais para a Alexa falar"):
                alexa.Alexa._fala("x" * 301)
            with self.assertRaisesRegex(alexa.ErroAlexa, "grande demais para a lista"):
                alexa.Alexa._texto_do_item("x" * 61)

    def test_the_notebook_says_the_number(self):
        with lower(notebook={"texto_bytes": 1_500_000, "arquivo_mb": 0}):
            nb = notebook.Notebook.__new__(notebook.Notebook)
            with self.assertRaisesRegex(notebook.ErroNotebook, r"^O texto passa de 1,5 MB"):
                nb.mandar("T", "x" * 1_500_001)
            with self.assertRaisesRegex(notebook.ErroNotebook, r"^O arquivo passa de 0 MB"):
                nb.mandar("T", b"x")


if __name__ == "__main__":
    unittest.main()
