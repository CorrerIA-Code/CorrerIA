"""O ano da casa: o que passou pelo caixa num ano (o ano.py) e a ferramenta indicadores com o ano; os valores só com dinheiro: true. A casa inventada
dos gráficos, hoje 13/12/2026."""
import copy
import json
import unittest
from datetime import date

from tests import casa_graficos
from tests.base import importar_servidor
S = importar_servidor()
from services import calc  # noqa: E402
from ai import ferramentas  # noqa: E402
from assistant import definitions  # noqa: E402

A = S.ano_da_casa
HOJE = date(2026, 12, 13)


def dados():
    d = S.vazio()
    d.update(copy.deepcopy(casa_graficos.listas()))
    d["ajustes"].update(casa_graficos.AJUSTES)
    return d


class TestAno(unittest.TestCase):
    def test_o_ano(self):
        d = dados()
        r = A.da_casa(d, 2026, False, HOJE)
        self.assertEqual((r["app"], r["ano"], r["ate"], r["pessoas"], "dinheiro" in r), ("gerencia", 2026, "2026-12-13", {}, False))
        self.assertEqual(r["feito"]["n"], sum(r["meses"].values()))
        self.assertGreater(r["feito"]["n"], 0)
        self.assertEqual(r["desde"], min(str(l["data"])[:10] for m in r["meses"] for l in calc.ocorrencias_da_data(d, m)
                                         if calc.conta_no_mes(dict(l, tipo="despesa"), m)))
        self.assertRegex(r["mais"][0], r"^Sobrou dinheiro em \d+ de \d+ meses\.$")
        self.assertRegex(r["mais"][1], r"^A categoria com mais gastos foi [^:]+\.$")
        self.assertNotIn("R$", json.dumps(r, ensure_ascii=False), "sem os valores")

    def test_com_o_dinheiro(self):
        d = S.vazio()
        d["lancamentos"] = [casa_graficos.l("a", "receita", "Salário", 5000, "2026-07-05", "c-salario"), casa_graficos.l("b", "despesa", "Feira", 1200, "2026-07-08", "c-mercado"),
                            casa_graficos.l("c", "despesa", "Feira", 800, "2026-08-08", "c-mercado"), casa_graficos.l("e", "despesa", "Depois", 99, "2026-12-20", "c-mercado")]
        r = A.da_casa(d, 2026, True, HOJE)
        self.assertEqual((r["meses"], r["desde"]), ({"2026-07": 2, "2026-08": 1}, "2026-07-05"), "o de depois de hoje não conta")
        self.assertEqual([x.replace("\u00a0", " ") for x in r["dinheiro"]], ["Entraram R$ 5.000 e saíram R$ 2.000.", "O mês com mais gastos foi julho: R$ 1.200."])

    def test_o_ano_que_passou_e_o_vazio(self):
        r = A.da_casa(S.vazio(), 2025, True, HOJE)
        self.assertEqual((r["feito"]["n"], r["desde"], r["ate"], r["mais"], r["dinheiro"]), (0, "2025-12-31", "2025-12-31", [], []))
        self.assertEqual(A.da_casa(S.vazio(), 2027, False, HOJE)["meses"], {})

    def test_pela_ferramenta(self):
        antes = S.ler()
        self.addCleanup(lambda: S.salvar(antes, versao=False))
        S.salvar(dados(), versao=False)
        pede = lambda **a: json.loads(S.usar_ferramenta({"nome": "indicadores", "argumentos": a, "cliente": "CorrerIA"})["texto"])  # noqa: E731
        self.assertNotIn("dinheiro", pede(ano=2026))
        self.assertIn("dinheiro", pede(ano=2026, dinheiro=True))
        for x in (26, "2026", True):
            with self.assertRaisesRegex(definitions.ErroFerramenta, "4 números"):
                pede(ano=x)


if __name__ == "__main__":
    unittest.main()
