"""A consulta da nota em cada estado: a peça que o CorrerIA e o InventarIA usam (python/receipt_portals.py) e o robô que lê a lista do ENCAT (tools/tables/robot/receipt_portals.py),
com um trecho guardado da página."""
import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from shared import receipt_portals as portals

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import fetch  # noqa: E402
import links  # noqa: E402
import update  # noqa: E402
robot = update.receipt_portals


def table():
    with open(os.path.join(ROOT, "shared", "tables", "receipt-portals.json"), encoding="utf-8") as f:
        return json.load(f)


def page():
    with open(os.path.join(HERE, "pages", "encat-nfce.html"), encoding="utf-8") as f:
        return f.read()


class Visitor:
    """Só o que está em opens abre."""

    def __init__(self, *opens):
        self.opens = opens

    def look(self, url):
        return (links.OPENED, "") if url in self.opens else (links.UNKNOWN, "sem resposta")


class ModuleTest(unittest.TestCase):
    def test_the_portal_of_each_state(self):
        data = table()["data"]
        portals.check_table(data)
        portals.use_table(data)
        self.assertEqual(len({portals.of_state(code) for code in portals.STATES}), 27, "o Amapá também tem a dele")
        self.assertEqual(portals.of_state("42"), "https://sat.sef.sc.gov.br/nfce/consulta")
        self.assertEqual((portals.of_state("99"), portals.national()), (data["nacional"],) * 2)

    def test_only_the_government_of_the_state(self):
        for change in (lambda d: d["estados"].pop("SC"), lambda d: d["estados"].update(XX={"consulta": "https://x.xx.gov.br/"}), lambda d: d["estados"]["SC"].update(consulta="https://sat.sef.sc.gov.br.exemplo.com/nfce"),
                       lambda d: d["estados"]["SC"].update(consulta="https://www.sefaz.rs.gov.br/nfce"), lambda d: d["estados"]["SC"].update(consulta="javascript:alert(1)"), lambda d: d["estados"]["SC"].update(consulta="https://ana@sat.sef.sc.gov.br/"),
                       lambda d: d["estados"].update(SC="https://sat.sef.sc.gov.br/"), lambda d: d.update(nacional="https://nfe.exemplo.com.br/"), lambda d: d.pop("nacional")):
            data = copy.deepcopy(table()["data"])
            change(data)
            with self.assertRaises(ValueError):
                portals.check_table(data)
        for data in (None, [], {}):
            with self.assertRaises(ValueError):
                portals.check_table(data)


class RobotTest(unittest.TestCase):
    def update(self, text, *opens):
        return robot.update(table(), "2027-01-06", lambda url: text, Visitor(*opens))

    def test_the_page_of_today(self):
        found = robot.read_page(page())
        self.assertEqual((len(found), found["SP"], found["BA"]), (27, "https://www.nfce.fazenda.sp.gov.br/consulta", "www.sefaz.ba.gov.br/nfce/consulta"), "nada da tabela de homologação")
        self.assertEqual(self.update(page()), (None, [], {}), "o que o ENCAT já dizia não muda nada")
        self.assertEqual(robot.dump(table()), Path(os.path.join(ROOT, "shared", "tables", "receipt-portals.json")).read_text(encoding="utf-8"))

    def test_a_state_that_moved(self):
        text = page().replace(">www.sefaz.ba.gov.br/nfce/consulta<", ">nota.sefaz.ba.gov.br/nova<")
        new, changed, refused = self.update(text, "https://nota.sefaz.ba.gov.br/nova")
        self.assertEqual((changed, refused, new["updated"]), (["BA: https://nota.sefaz.ba.gov.br/nova"], {}, "2027-01-06"))
        self.assertEqual(new["data"]["estados"]["BA"], {"consulta": "https://nota.sefaz.ba.gov.br/nova", "encat": "nota.sefaz.ba.gov.br/nova"})
        self.assertEqual(self.update(text)[0]["data"]["estados"]["BA"]["consulta"], "http://nota.sefaz.ba.gov.br/nova", "sem abrir com https, vai com http")
        portals.check_table(new["data"])

    def test_what_does_not_fit_stays_out(self):
        for wrong in ("nota.sefaz.rs.gov.br/nova", "nota-bahia.exemplo.com/nfce", "sefaz.ba.gov.br.exemplo.com/nfce", "em manutenção", "www.sefaz.ba.gov.br/nfce/a?b=c", "http://ana@www.sefaz.ba.gov.br/"):
            with self.subTest(wrong):
                self.assertEqual(self.update(page().replace(">www.sefaz.ba.gov.br/nfce/consulta<", f">{wrong}<")), (None, [], {"BA": wrong}))

    def test_the_page_that_is_not_understood(self):
        for text, why in (("<html>", "achei 0"), (page().replace("PRODUÇÃO", "PRODUTO"), "achei 0"), (page().replace("<td>Bahia</td>", "<td>Baía</td>"), "não entendi a linha"), (page().replace("<td>Goiás</td>", "<td>Bahia</td>"), "não entendi a linha")):
            with self.assertRaisesRegex(fetch.WrongPage, why):
                robot.read_page(text)

    def test_the_round(self):
        with tempfile.TemporaryDirectory() as folder:
            update.write(os.path.join(folder, "receipt-portals.json"), robot.dump(table()))

            def run(result):
                def answer(*_):
                    if isinstance(result, Exception):
                        raise result
                    return result
                return update.run_receipt_portals(folder, "2027-01-06", True, answer)
            self.assertEqual(run(fetch.FetchError("sem resposta")), ([], ["Consulta da nota em cada estado: sem resposta"], ""))
            self.assertIn("não entendi a lista do ENCAT", run(fetch.WrongPage("achei 3 dos 27 estados"))[0][0]["title"])
            (issue,), failed, message = run((None, [], {"BA": "nota.exemplo.com"}))
            self.assertEqual((failed, message), ([], ""))
            self.assertIn("BA não é do governo do estado", issue["title"])
            self.assertIn("nota.exemplo.com", issue["body"])
            self.assertEqual(run(({**table(), "updated": "2027-01-06"}, ["BA: https://x.ba.gov.br/"], {}))[2], "Consulta da nota em cada estado: BA: https://x.ba.gov.br/")
            self.assertEqual(update.load(folder, "receipt-portals")["updated"], "2027-01-06")


if __name__ == "__main__":
    unittest.main()
