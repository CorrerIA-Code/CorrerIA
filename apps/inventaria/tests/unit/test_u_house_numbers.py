"""Os números das Opções que cada casa escolhe: a antecedência dos avisos da garantia e do devolver, a janela do gráfico e o item valioso. Dados inventados."""
import os
import re
import unittest
from datetime import date, timedelta

from _boot import UnitBase, server as S
from support import ROOT
from routes import options
from services import charts_inventaria as charts, number_options, warranty
from shared import kept_copies

TODAY = date(2026, 11, 4)


class TestNumbers(UnitBase):
    def test_a_faixa_e_o_padrao(self):
        self.assertEqual(number_options.all_numbers(), {"garantia_dias": 30, "devolver_dias": 2, "garantia_grafico": 90, "valioso_reais": 1000,
                                                        "backup_dias": 7, "backup_guardar": 10, "backup_livre": 2000, "versoes_guardar": 3, "uso_ia_dias": 120, "apagados_dias": 30, "google_pct": 90, "falar_minutos": 2, "foto_lado": 1600}, "o de sempre")
        options.apply_settings({"garantia_dias": 60, "valioso_reais": 800})
        self.assertEqual((number_options.number("garantia_dias"), number_options.number("valioso_reais")), (60, 800))
        for bad in ({"garantia_dias": 0}, {"garantia_dias": 366}, {"garantia_dias": "30"}, {"devolver_dias": True}, {"garantia_grafico": 29}, {"valioso_reais": 1.5}):
            self.assertApiError(400, options.apply_settings, bad)
        self.assertEqual(number_options.number("garantia_dias"), 60, "o que não vale não muda nada")

    def test_a_tela_oferece_a_mesma_faixa(self):
        with open(os.path.join(ROOT, "web", "screens", "settings-news.js"), encoding="utf-8") as f:
            source = f.read()
        for key, spec in number_options.NUMBERS.items():
            if key in {**kept_copies.NUMBERS, **kept_copies.DELETED_NUMBERS, "google_pct": 0, "falar_minutos": 0, "foto_lado": 0}:  # as das cópias vêm da tabela comum da tela (o shared/tests/test_kept_copies.py confere a faixa)
                self.assertIn(f'copies("{key}")', source)
                continue
            entry = next(x for x in re.split(r'\n  (?="[\w-]+": \{)', source) if f'houseNumber("{key}")' in x)
            low, high = re.search(r"\bmin: (\d+)", entry), float(re.search(r"\bmax: ([\de]+)", entry)[1])
            self.assertEqual((int(low[1]) if low else 1, int(high)), (spec.low, spec.high), key)
            self.assertIn(spec.start, [int(n) for n in re.search(r"prontos: \[([\d, ]+)\]", entry)[1].split(",")], "o padrão é um dos botões")

    def test_o_aviso_da_garantia_com_60_dias(self):
        it = next(i for i in self.store.data["items"] if not self.store.is_cons(i["room"]))
        self.store.settings["garantia"] = True
        for x in self.store.data["items"]:
            x.pop("warranty", None)
        it["warranty"] = (TODAY + timedelta(days=45)).isoformat()
        self.assertEqual(S.warranties_logo(TODAY, number_options.number("garantia_dias")), [], "com 30 dias, ainda não")
        self.store.settings["garantia_dias"] = 60
        self.assertEqual([n for n, _ in S.warranties_logo(TODAY, number_options.number("garantia_dias"))], [45])
        self.assertEqual(S.warranties_logo(TODAY), [], "o sensor dos 30 dias continua com 30")
        it.pop("warranty")
        it["arrived"] = (TODAY - timedelta(days=2)).isoformat()
        self.assertEqual(warranty.return_logo(TODAY), [])
        self.store.settings["devolver_dias"] = 6
        self.assertEqual(len(warranty.return_logo(TODAY)), 1)

    def test_o_grafico_e_o_valioso(self):
        items = [{"id": "a", "name": "Bicicleta", "value": 800}, {"id": "b", "name": "Notebook", "value": 5000, "photos": ["x.jpg"]}]
        value = lambda it: it["value"]  # noqa: E731
        self.assertEqual(charts.valuables(items, value)["frase"], "O item de R$ 1 mil ou mais tem foto.")
        self.assertEqual(charts.valuables(items, value, minimum=800)["frase"], "Bicicleta, de R$ 800, está sem foto.")
        self.assertEqual(charts.valuables(items[1:], value, minimum=2500)["frase"], "O item de R$ 2.500 ou mais tem foto.")
        days = {"a": 120, "b": 20}
        self.assertEqual([x["nome"] for x in charts.warranties(items, TODAY, lambda it: days[it["id"]], until_of=lambda it: "2027-01-01")["linhas"]], ["Notebook"])
        g = charts.warranties(items, TODAY, lambda it: days[it["id"]], until_of=lambda it: "2027-01-01", window=180)
        self.assertEqual((len(g["linhas"]), g["janela"]), (2, 180))
        self.assertIn("nos próximos 180 dias", g["frase"])


if __name__ == "__main__":
    unittest.main()
