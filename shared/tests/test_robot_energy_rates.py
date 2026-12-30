"""A conferência semanal dos preços da luz, com as páginas e os arquivos da ANEEL de mentira."""
import ast
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import energy_rates  # noqa: E402
import fetch  # noqa: E402
import update  # noqa: E402

TODAY = "2026-12-30"
IDS = {"tarifas": "1" * 8 + "-1111-1111-1111-" + "1" * 12, "adicional": "2" * 8 + "-2222-2222-2222-" + "2" * 12, "acionamento": "3" * 8 + "-3333-3333-3333-" + "3" * 12}
ADDRESSES = {energy_rates.RATES: f"{energy_rates.SITE}/dataset/tarifas", energy_rates.FLAGS: f"{energy_rates.SITE}/dataset/bandeiras"}
RATE_NAMES = ["_id", "SigAgente", "NumCNPJDistribuidora", "DatInicioVigencia", "DatFimVigencia", "DscBaseTarifaria", "DscSubGrupo", "DscModalidadeTarifaria", "DscClasse", "DscSubClasse", "DscDetalhe", "NomPostoTarifario",
              "SigAgenteAcessante", "VlrTUSD", "VlrTE"]
HOURS = {"distribuidoras": {f"LUZ {n:02d}": {} for n in range(60)}}


def price(plan, period, **more):
    row = {"_id": "1", "SigAgente": "LUZ 00", "NumCNPJDistribuidora": "11222333000181", "DatInicioVigencia": "2026-08-22", "DatFimVigencia": "2027-08-21", "DscBaseTarifaria": "Tarifa de Aplicação", "DscSubGrupo": "B1",
           "DscModalidadeTarifaria": plan, "DscClasse": "Residencial", "DscSubClasse": "Residencial", "DscDetalhe": "Não se aplica", "NomPostoTarifario": period, "SigAgenteAcessante": "Não se aplica", "VlrTUSD": "400,00", "VlrTE": "300,00"}
    return {**row, **more}


def as_csv(names, rows):
    return "\n".join([",".join(names), *(",".join(f'"{row.get(n, "")}"' for n in names) for row in rows)]).encode("utf-8-sig")


class EnergyRatesTest(unittest.TestCase):
    def setUp(self):
        self.waits, self.asked = [], []
        self.companies = [f"LUZ {n:02d}" for n in range(60)]
        self.names = {"tarifas": RATE_NAMES, "adicional": ["_id", "DatVigencia", "NomBandeiraAcionada", "VlrAdicionalBandeiraRSMWh"], "acionamento": ["_id", "DatCompetencia", "NomBandeiraAcionada", "VlrAdicionalBandeira"]}
        self.prices = [price("Convencional", "Não se aplica"), price("Branca", "Ponta"), price("Branca", "Intermediário"), price("Branca", "Fora ponta"), price("Convencional", "Não se aplica", DscSubClasse="Baixa Renda")]
        self.months = ["2026-12-01", "2026-11-01"]

    def get(self, url, limit=0):
        self.asked.append(url)
        parts = urllib.parse.urlsplit(url)
        if parts.path.startswith("/dataset/"):
            files = ("tarifas",) if parts.path.endswith("tarifas") else ("adicional", "acionamento")
            return "".join(f'<a href="{energy_rates.SITE}/dataset/x/resource/{IDS[f]}/download/{f}.csv">Baixar</a><a href="/dataset/x/resource/{IDS[f]}">Ver</a>' for f in files).encode()
        name = next(n for n, i in IDS.items() if parts.path == f"/datastore/dump/{i}")
        question = dict(urllib.parse.parse_qsl(parts.query))
        if question["limit"] == "1":
            return as_csv(self.names[name], [])
        if name != "tarifas":
            return as_csv(self.names[name], [{"DatCompetencia": m, "NomBandeiraAcionada": "Verde", "VlrAdicionalBandeira": ",00"} for m in self.months])
        if "distinct" in question:
            return as_csv(["SigAgente", "DatFimVigencia"], [{"SigAgente": c, "DatFimVigencia": "2027-08-21"} for c in self.companies] + [{"SigAgente": "ANTIGA", "DatFimVigencia": "2026-01-01"}, {"SigAgente": "Não Informado", "DatFimVigencia": "2027-01-01"}])
        return as_csv(self.names[name], self.prices)

    def run_it(self, get=None):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            update.write(os.path.join(folder, "service-addresses.json"), json.dumps({"data": ADDRESSES}))
            update.write(os.path.join(folder, "peak-hours.json"), json.dumps({"data": HOURS}))
            return update.WEEKLY[energy_rates.NAME](folder, TODAY, True, review=lambda f, day: energy_rates.review(update.load(f, "service-addresses")["data"], update.load(f, "peak-hours")["data"], day, get or self.get, self.waits.append))[:2]

    def test_everything_in_place(self):
        self.assertEqual(self.run_it(), ([], []))
        self.assertEqual((set(self.waits), len(self.waits)), ({energy_rates.PAUSE}, len(self.asked) - 1), "uma pausa entre dois pedidos")
        self.assertFalse([u for u in self.asked if "/api/" in u], "a /api/ não aceita robô")

    def test_a_new_company_becomes_an_issue(self):
        self.companies.append("LUZ `NOVA` @alguem")
        (issue,), failed = self.run_it()
        self.assertEqual((issue["mark"], failed), ("energy-company LUZ NOVA alguem", []))
        self.assertIn("LUZ NOVA alguem", issue["title"])

    def test_what_changed_becomes_one_issue(self):
        for change, said in ((lambda: self.names.update(tarifas=[n for n in RATE_NAMES if n != "VlrTUSD"]), "faltam: wires"), (lambda: self.names.update(acionamento=["_id", "Mes", "Cor"]), "nenhum arquivo de"),
                             (lambda: self.companies.clear(), "só tem 0 distribuidoras"), (lambda: self.prices.pop(1), "faltam: branca ponta"), (lambda: self.months.__setitem__(slice(None), ["2026-09-01"]), "é a de 09/2026"),
                             (lambda: self.months.clear(), "não diz mais o mês")):
            self.setUp()
            change()
            with self.subTest(said):
                (issue,), failed = self.run_it()
                self.assertEqual((issue["title"], failed), ("Preços da luz: não entendi a página", []))
                self.assertIn(said, issue["body"])
        self.assertIn("não mostra nenhum CSV", self.run_it(lambda *_a: b"<html></html>")[0][0]["body"])

    def test_a_site_that_did_not_answer(self):
        def offline(*_a):
            raise fetch.FetchError("sem resposta (TimeoutError)")
        self.assertEqual(self.run_it(offline), ([], ["Preços da luz: sem resposta (TimeoutError)"]))

    def test_the_columns_are_the_ones_the_module_reads(self):
        with open(os.path.join(ROOT, "apps", "gerencia", "app", "services", "aneel.py"), encoding="utf-8") as f:
            tree = ast.parse(f.read())
        def value(name):
            return next(n.value for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == name)
        module = {key.id: ast.literal_eval(columns) for key, columns in zip(value("COLUMNS").keys, value("COLUMNS").values)}
        self.assertEqual({"RATES": energy_rates.COLUMNS[energy_rates.RATES], "FLAGS": energy_rates.COLUMNS[energy_rates.FLAGS]}, module)
        self.assertEqual(ast.literal_eval(value("HOME")), energy_rates.HOME)


if __name__ == "__main__":
    unittest.main()
