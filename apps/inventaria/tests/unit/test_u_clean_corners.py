"""O que se aceita de cada campo no limite (as cores, os anos, as datas, a duração, o tipo de arquivo) e o que fica guardado e escrito no Registro
quando o banco não abre. Casa de teste."""
import os
import unittest
from unittest import mock

from _boot import UnitBase, helpers, server as S

from data import clean, files, store
import settings


class Fields(unittest.TestCase):
    def test_the_last_number_of_a_room(self):
        """O maior número já usado vale a partir do 1."""
        self.assertEqual(clean.clean_brands({"sal": 1, "coz": 0, "qua": -1, "esc": True, "": 5}), {"SAL": 1})

    def test_the_palette_starts_again(self):
        """Da 12ª categoria em diante a paleta recomeça do vermelho e dá a volta nas 11, sem usar o grafite, que é o de Outros."""
        colors = [c["cor"] for c in clean.with_colors([{"id": f"c{n}"} for n in range(23)] + [{"id": "outros"}])]
        eleven = ["vermelho", "coral", "laranja", "ouro", "verde", "menta", "turquesa", "azul", "indigo", "lilas", "rosa"]
        self.assertEqual(colors, eleven + eleven + ["vermelho", "grafite"])

    def test_how_long_it_lasts(self):
        """Um tipo de item dura de 1 a 100 anos; um consumível, de 1 a 3650 dias."""
        self.assertEqual([clean.anos_ok(v) for v in (0, 1, 100, 101)], [False, True, True, False])
        self.assertEqual([clean.clean_dur(v) for v in (0, 1, 3650, 3651)], [0, 1, 3650, 0])

    def test_the_years_of_a_date(self):
        """De 2000 a 2100, os dois valem."""
        good, bad = ("2000-01-01", "2100-12-31"), ("1999-12-31", "2101-01-01")
        self.assertEqual([clean.clean_warranty(d) for d in good], list(good))
        for d in bad:
            self.assertRaises(settings.ApiError, clean.clean_warranty, d)
        self.assertEqual([clean.attachment_day(d) for d in good + bad], [*good, "", ""])

    def test_a_vehicle_has_a_year(self):
        """O 32000 da FIPE (zero quilômetro) não é o ano de um carro da casa."""
        self.assertEqual(clean.clean_fipe("001234-5 2020"), ("001234-5", 2020))
        for args in (("001234-5 32000",), ("001234-5", 32000)):
            self.assertRaises(settings.ApiError, clean.clean_fipe, *args)

    def test_a_webp(self):
        """Só é WebP com as duas marcas: um som WAV também começa com RIFF."""
        self.assertEqual([clean.file_kind(b) for b in (b"RIFF0000WEBPVP8 ", b"RIFF0000WAVEfmt ", b"XXXX0000WEBPVP8 ")], ["image/webp", "", ""])

    def test_a_date_with_the_hour(self):
        """Com a hora e o fuso, no tamanho que o app grava; sem o fuso, não."""
        self.assertEqual([clean.with_hour(v) for v in ("2026-11-04T10:00:00-03:00", "2026-11-04T10:00:00", "2026-11-04T10:00Z", "x" * 41, None)],
                         ["2026-11-04T10:00:00-03:00", "", "", "", ""])
        self.assertEqual(clean.with_hour("2026-11-04T10:00:00Z"), "2026-11-04T10:00:00Z")


class Disk(UnitBase):
    def setUp(self):
        super().setUp()
        self.log = []
        for level in ("error", "warning"):
            p = mock.patch.object(settings.log, level, lambda text, *a: self.log.append(text % a))
            p.start()
            self.addCleanup(p.stop)

    def copies(self):
        return [n for n in os.listdir(settings.DATA_DIR) if ".corrompido-" in n]

    def test_the_versions_left_out(self):
        """Cada versão que ficou de fora guarda o motivo, e a de antes não perde o dela."""
        for _ in range(2):
            store._left_out('{"rooms": [], "items": []}')
        reasons = files.read_json(os.path.join(settings.HISTORY_DIR, settings.HISTORY_REASONS))
        self.assertEqual(list(reasons.values()), ["ficou-de-fora"] * 2)

    def test_a_room_that_is_not_one(self):
        """Um pedaço torto na lista dos cômodos não impede a casa de abrir."""
        self.store.data["rooms"].insert(0, "torto")
        files.write_json_atomic(settings.DATA_FILE, self.store.data)
        st = S.Store()
        st.load()
        self.assertFalse(st.bad)
        self.assertEqual(len(st.data["items"]), 38)

    def test_the_options_do_not_open(self):
        """As opções que não abrem ficam guardadas numa cópia com o nome que a faxina das fotos conhece."""
        files.write_json_atomic(settings.SETTINGS_FILE, {"garantia": True})
        real = files.read_json
        with mock.patch.object(files, "read_json", lambda f, *a: 5 if f == settings.SETTINGS_FILE else real(f, *a)):
            st = S.Store()
            st.load()
        self.assertEqual((st.settings, len(self.copies())), ({}, 1))
        self.assertTrue(any("As opções não abriram" in x and self.copies()[0] in x for x in self.log), self.log)

    def test_the_register_says_it_once(self):
        """Com o disco sem ler, o Registro diz uma vez só, e não a cada tentativa."""
        st = S.Store()
        with mock.patch.object(files, "read_json", side_effect=OSError("disco")):
            st.load()
            first = list(self.log)
            st.reopen()
        self.assertEqual([sum("os dados não abriram" in x for x in log) for log in (first, self.log)], [1, 1])

    def test_the_register_when_it_comes_back(self):
        """O Registro diz onde ficou a cópia do que não abriu e a que versão a casa voltou."""
        self.store.save()
        version = self.store.history_list()[0]["name"]
        helpers.write_file(S.DATABASE.file, "torto")
        st = S.Store()
        st.load()
        said = "\n".join(self.log)
        self.assertEqual((st.bad, said.count("os dados não abriram")), (False, 1))
        self.assertIn(self.copies()[0], said)
        self.assertIn("inventário de volta à " + version, said)
        self.assertNotIn("não deu para guardar", said)

    def test_the_register_when_it_can_not_come_back(self):
        """Não deu para voltar: o Registro diz a que versão, e nada é gravado por cima."""
        self.store.save()
        version = self.store.history_list()[0]["name"]
        helpers.write_file(S.DATABASE.file, "torto")
        st = S.Store()
        with mock.patch.object(store.DATABASE, "restock", side_effect=OSError("disco cheio")):
            st.load()
        self.assertEqual((st.bad, st.came_back), (True, ""))
        self.assertIn(f"não deu para voltar à {version}: disco cheio", "\n".join(self.log))


if __name__ == "__main__":
    unittest.main()
