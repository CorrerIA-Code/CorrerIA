"""O imposto dos investimentos (services/investment_tax.py), a tabela que muda por fora (data/tables.py) e quem usa: as contas do calc.py, as ferramentas
do CorrerIA, a leitura por IA e as rotas da tela. Valores, bancos e pessoas inventados."""
import copy
import json
import os
import unittest
import unittest.mock as mock
from datetime import date

from tests.base import INDICES, RAIZ, Servidor, ServidorFalso, importar_servidor
S = importar_servidor()
from ai import chat  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from ai import prompts  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402
from data import tables  # noqa: E402
from services import cash_or_installments  # noqa: E402
from services import calc  # noqa: E402
from services import financing  # noqa: E402
from services import investment_tax as tax  # noqa: E402
from services import emergency_fund  # noqa: E402

BEFORE, AFTER = date(2026, 12, 29), date(2027, 1, 4)
with open(os.path.join(RAIZ, "app", "tables", "investment-tax.json"), encoding="utf-8") as f:
    BUNDLED = json.load(f)


def table():
    return copy.deepcopy(BUNDLED["data"])


class TestTable(unittest.TestCase):
    def test_the_bundled_one_is_right(self):
        tax.check_table(table())
        more = table()
        more["fixa"]["cri"] = [{"desde": "2028-01-01", "aliquota": 7.5}]
        tax.check_table(more)  # Um tipo que este módulo ainda não usa não derruba a tabela

    def test_a_broken_one_is_refused(self):
        def rules(**new):
            return lambda d: d["fixa"].update(new)
        bad = {
            "sem a regressiva": lambda d: d.pop("regressiva"), "a regressiva vazia": lambda d: d.update(regressiva=[]),
            "sem as fixas": lambda d: d.pop("fixa"), "as fixas numa lista": lambda d: d.update(fixa=[]),
            "sem um tipo que a conta usa": lambda d: d["fixa"].pop("fii"),
            "o tipo sem regra": rules(fii=[]), "a regra que não é um objeto": rules(fii=[20]), "sem a data": rules(fii=[{"aliquota": 20}]),
            "a data que não existe": rules(fii=[{"desde": "2027-02-30", "aliquota": 20}]), "a data de outro jeito": rules(fii=[{"desde": "01/01/2027", "aliquota": 20}]),
            "a data em número": rules(fii=[{"desde": 2027, "aliquota": 20}]), "sem a alíquota": rules(fii=[{"desde": "2027-01-01"}]),
            "a alíquota em texto": rules(fii=[{"desde": "2005-01-01", "aliquota": "20"}]), "a alíquota negativa": rules(fii=[{"desde": "2005-01-01", "aliquota": -1}]),
            "a alíquota absurda": rules(fii=[{"desde": "2005-01-01", "aliquota": 200}]), "a alíquota verdadeira": rules(fii=[{"desde": "2005-01-01", "aliquota": True}]),
            "as datas fora de ordem": lambda d: d["fixa"]["lci"].reverse(), "a data repetida": lambda d: d["fixa"]["lci"].append(d["fixa"]["lci"][1]),
            "sem as faixas": lambda d: d["regressiva"][0].pop("faixas"), "as faixas vazias": lambda d: d["regressiva"][0].update(faixas=[]),
            "a faixa pela metade": lambda d: d["regressiva"][0]["faixas"].append([1]), "as faixas fora de ordem": lambda d: d["regressiva"][0]["faixas"].reverse(),
            "sem a última": lambda d: d["regressiva"][0]["faixas"].pop(), "os dias repetidos": lambda d: d["regressiva"][0]["faixas"].insert(0, [180, 25]),
            "os dias em texto": lambda d: d["regressiva"][0]["faixas"].insert(0, ["90", 25]), "a alíquota da faixa": lambda d: d["regressiva"][0]["faixas"][0].__setitem__(1, 90),
        }
        for why, spoil in bad.items():
            with self.subTest(why):
                d = table()
                spoil(d)
                self.assertRaises(ValueError, tax.check_table, d)
        for d in (None, [], "x", {}):
            self.assertRaises(ValueError, tax.check_table, d)


class TestRate(unittest.TestCase):
    def rate(self, days=0, today=AFTER, **inv):
        return tax.tax_rate(tax.tax_bands(inv, today), days)

    def test_regressive_by_days(self):
        for kind in ("cdb", "tesouro", "caixinha", "fundo", "outro", None):
            got = [self.rate(days, tipo=kind) for days in (0, 180, 181, 360, 361, 720, 721, 5000)]
            self.assertEqual(got, [0.225, 0.225, 0.2, 0.2, 0.175, 0.175, 0.15, 0.15], kind)

    def test_one_rate_by_kind(self):
        self.assertEqual({k: self.rate(tipo=k) for k in ("acoes", "fii", "ouro", "poupanca", "dinheiro", "bens", "previdencia")},
                         {"acoes": 0.15, "fii": 0.2, "ouro": 0.15, "poupanca": 0, "dinheiro": 0, "bens": 0, "previdencia": 0})
        self.assertIsNone(tax.tax_bands({"tipo": "previdencia"}), "não se sabe, e não «isento»")

    def test_lci_by_the_day_it_was_applied(self):
        self.assertEqual([self.rate(tipo="lci", aplicado_em=d) for d in ("2024-03-01", "2026-12-31", "2027-01-01", "2028-05-05")], [0, 0, 0.05, 0.05])
        self.assertEqual(self.rate(tipo="lci", aplicado_em="1999-01-01"), 0, "antes da primeira regra, vale a primeira")
        self.assertEqual(self.rate(tipo="lci", criado_em="2026-10-01T09:00:00", data_valor="2027-03-01"), 0, "o saldo atualizado em 2027 não muda o dia da aplicação")
        self.assertEqual(self.rate(tipo="lci", criado_em="2027-03-02T09:00:00", data_valor="2026-12-10"), 0)
        self.assertEqual(self.rate(tipo="lci", aplicado_em="lixo", data_valor="2027-03-01"), 0.05)
        self.assertEqual([self.rate(today=t, produto="lca") for t in (BEFORE, AFTER)], [0, 0.05], "a oferta é a do dia")

    def test_the_rate_the_person_told(self):
        self.assertEqual([self.rate(tipo=k, aliquota=12.5) for k in ("cdb", "lci", "fii", "previdencia")], [0.125] * 4)
        self.assertEqual(self.rate(tipo="fii", aliquota=0), 0)
        self.assertEqual([self.rate(tipo="fii", aliquota=x) for x in (None, "", "10", True, -1, 80)], [0.2] * 6, "o que não vale fica fora")

    def test_words(self):
        words = [(tax.brief(b), tax.describe(b)) for b in (tax.tax_bands({"tipo": k}, AFTER) for k in ("cdb", "lci", "poupanca", "previdencia"))]
        self.assertEqual(words, [("22,5% a 15%", "22,5% até 180 dias, 20% até 360 dias, 17,5% até 720 dias e 15% depois"), ("5%", "5%"), ("isento", "isento"),
                                 ("não entra na conta", "não entra na conta")])
        text = tax.describe_table()
        for piece in ("LCI, LCA, CRI e CRA: isento; aplicado a partir de 01/01/2027, 5%", "fundo imobiliário: 20%", "ações, ETF e BDR: 15%", "poupança: isento"):
            self.assertIn(piece, text)

    def test_a_new_table_changes_the_math(self):
        self.addCleanup(tax.use_table, table())
        new = table()
        new["regressiva"].append({"desde": "2028-01-01", "faixas": [[None, 18]]})
        tax.check_table(new)
        tax.use_table(new)
        self.assertEqual([self.rate(10, tipo="cdb", aplicado_em=d) for d in ("2027-12-31", "2028-01-01")], [0.225, 0.18])


class TestMath(unittest.TestCase):
    """As contas do calc.py, do cash_or_installments.py e do financing.py com o imposto da tabela."""

    def lci(self, **more):
        return {"id": "i", "nome": "LCI Sol", "tipo": "lci", "indexador": "cdi_pct", "taxa": 100, "valor": 1000, "liquidez": "diaria", **more}

    def house(self, *invs):
        return {"indices": INDICES, "ajustes": {}, "investimentos": list(invs)}

    def test_where_the_money_would_yield(self):
        cdb = {"id": "c", "nome": "CDB", "tipo": "cdb", "indexador": "cdi_pct", "taxa": 120, "valor": 1000, "liquidez": "diaria"}
        old, new = (calc.renda_reserva(self.house(self.lci(aplicado_em=d), cdb), AFTER) for d in ("2026-05-01", "2027-01-02"))
        self.assertEqual((old["tax"], old["r"]), ([[None, 0]], 0.1365), "a isenta de 100% ganha do CDB de 120% com 20% de imposto")
        self.assertAlmostEqual(new["r"], 0.1365 * 1.2, msg="com 5%, o CDB passa na frente")
        self.assertEqual(calc.renda_reserva(self.house(), AFTER)["tax"][0], [180, 22.5])
        self.assertGreater(calc.economia_real(50, 500, new)["real"], 0)

    def test_cash_or_installments_and_prepaying(self):
        d = {**self.house(self.lci(aplicado_em="2027-01-02")), "lancamentos": [], "recorrencias": [], "categorias": [], "bancos": []}
        exempt = {**d, "investimentos": [self.lci(aplicado_em="2026-01-02")]}
        self.assertGreater(cash_or_installments.comparar(d, 1000, 12, 90, AFTER)["dif"], cash_or_installments.comparar(exempt, 1000, 12, 90, AFTER)["dif"], "rendendo menos, parcelar vale menos")
        loan = financing.limpar([{"id": "f", "nome": "Carro", "tipo": "carro", "valor": 30000, "juros": 1.2, "juros_em": "mes", "vezes": 36, "primeira": "2027-02-01"}])[0]
        self.assertLess(financing.simular(d, loan, 5000, hoje=AFTER)["renderia"], financing.simular(exempt, loan, 5000, hoje=AFTER)["renderia"])

    def test_as_a_cdb(self):
        value = lambda inv, today=AFTER: calc.equivalente(inv, INDICES, today)["valor"]  # noqa: E731
        self.assertEqual([value(self.lci(aplicado_em=d)) for d in ("2026-05-01", "2027-01-02")], [round(100 / 0.85, 2), round(95 / 0.85, 2)])
        self.assertEqual(value({**self.lci(), "tipo": "previdencia"}), 100, "sem saber o imposto, a taxa fica como é")
        self.assertEqual(value({**self.lci(), "tipo": "cdb", "aliquota": 0}), round(100 / 0.85, 2), "a alíquota da pessoa vale")

    def test_reits_stay_out_of_the_emergency_fund(self):
        self.assertEqual(emergency_fund.investimentos({"investimentos": [self.lci(), {**self.lci(), "tipo": "fii"}, {**self.lci(), "tipo": "acoes"}]}), [self.lci()])

    def test_the_first_day_survives_a_balance_update(self):
        inv = self.lci(data_valor="2026-06-01")
        calc.definir_valor(inv, 1100, AFTER, INDICES, True, AFTER)
        self.assertEqual((inv["data_valor"], inv["aplicado_em"]), ("2027-01-04", "2026-06-01"))
        known = self.lci(data_valor="2026-06-01", criado_em="2026-05-01T10:00:00")
        calc.definir_valor(known, 1100, AFTER, INDICES, True, AFTER)
        self.assertNotIn("aplicado_em", known, "o dia do cadastro já diz")


class TestAssistant(unittest.TestCase):
    def house(self):
        d = S.vazio()
        d["investimentos"] = [{"id": "i1", "nome": "LCI Sol", "tipo": "lci", "valor": 1000, "data_valor": "2026-11-01", "indexador": "cdi_pct", "taxa": 90},
                              {"id": "i2", "nome": "Papel CASA11", "tipo": "acoes", "valor": 500, "data_valor": "2026-11-01", "indexador": "estimado", "taxa": 10, "ticker": "CASA11", "qtd": 5}]
        return d

    def call(self, name, args, d):
        return F.chamar(name, args, d, AFTER)[0]

    def test_the_list_says_the_tax(self):
        d = self.house()
        d["investimentos"][1]["aliquota"] = 12
        got = json.loads(self.call("investimentos", {}, d))
        self.assertEqual([i["imposto_de_renda"] for i in got["investimentos"]], ["isento", "12% (informado pela pessoa)"])
        self.assertIn("a partir de 01/01/2027, 5%", got["imposto_de_renda"])

    def test_a_new_one_with_the_day_and_the_rate(self):
        d = self.house()
        self.assertIn("Fundo imobiliário", self.call("novo_investimento", {"nome": "Fundo Sol", "tipo": "fii", "codigo": "SOLL11", "quantidade": 3}, d))
        text = self.call("novo_investimento", {"nome": "LCA Lua", "tipo": "lci", "valor": 100, "aplicado_em": "2026-10-10", "aliquota": 3.5}, d)
        self.assertIn("LCI/LCA, imposto de renda: 3,5%", text)
        new = d["investimentos"][-1]
        self.assertEqual((new["aplicado_em"], new["aliquota"]), ("2026-10-10", 3.5))

    def test_changing_the_details(self):
        d = self.house()
        lci, paper = d["investimentos"]
        self.assertEqual(self.call("atualizar_investimento", {"id": "i2", "tipo": "fii"}, d), "Atualizado: Papel CASA11: Fundo imobiliário, imposto de renda: 20%.")
        self.assertEqual((paper["tipo"], paper["ticker"]), ("fii", "CASA11"), "o código continua")
        self.assertEqual(self.call("atualizar_investimento", {"id": "i1", "aplicado_em": "2027-01-02", "saldo": 1500}, d),
                         f"Atualizado: LCI Sol: {calc.fmt_brl(calc.valor_hoje({**self.house()['investimentos'][0]}, d['indices'], True, AFTER))} → R$ 1.500,00 "
                         f"(aporte de {calc.fmt_brl(1500 - round(calc.valor_hoje({**self.house()['investimentos'][0]}, d['indices'], True, AFTER), 2))}). LCI/LCA, imposto de renda: 5%.")
        self.call("atualizar_investimento", {"id": "i1", "aliquota": 10}, d)
        self.assertEqual(lci["aliquota"], 10)
        self.assertIn("5%", self.call("atualizar_investimento", {"id": "i1", "aliquota_da_tabela": True}, d))
        self.assertNotIn("aliquota", lci)
        self.call("atualizar_investimento", {"id": "i2", "tipo": "cdb"}, d)
        self.assertNotIn("ticker", paper, "um CDB não tem código na bolsa")
        for args, why in (({"aliquota": 80}, "de 0 a 50"), ({"aplicado_em": "2027-05-01"}, "até hoje"), ({"tipo": "dinheiro"}, "não dá para trocar"), ({}, "Mande um só")):
            with self.subTest(why), self.assertRaisesRegex(definitions.ErroFerramenta, why):
                self.call("atualizar_investimento", {"id": "i1", **args}, d)

    def test_the_chat_knows_the_table(self):
        text = chat.resumo(self.house(), AFTER)
        self.assertIn("| isento", text)
        self.assertIn("LCI, LCA, CRI e CRA: isento; aplicado a partir de 01/01/2027, 5%", text)

    def test_the_reading_keeps_the_kind_and_the_day(self):
        got = prompts.ia_limpar({"itens": [{"nome": "Fundo Sol", "tipo": "fii", "valor": 10, "aplicado_em": "2027-01-05"}, {"nome": "LCA", "tipo": "lci", "valor": 10, "aplicado_em": "ontem"}]},
                                self.house())
        self.assertEqual([(i["tipo"], i["aplicado_em"]) for i in got], [("fii", "2027-01-05"), ("lci", "")])


class TestRoutes(unittest.TestCase):
    def test_the_screen_gets_the_table_and_updates_it(self):
        s = Servidor()
        self.addCleanup(s.parar)
        state = s.get("/api/state")[2]
        self.assertEqual(state["investment_tax"], table())
        self.assertIn({"nome": "Imposto dos investimentos", "conferida": BUNDLED["updated"], "fonte": BUNDLED["source"]}, state["tables"])
        self.assertEqual([t["nome"] for t in state["tables"]], ["Imposto dos investimentos", "Limite da educação no Imposto de renda", "Avisos dos bancos", "Feriados nacionais", "Hora mais cara da luz"])
        self.assertEqual({k: s.post("/api/tables/refresh", {})[2][k] for k in ("changed", "failed")}, {"changed": [], "failed": len(state["tables"])}, "sem internet, fica a que estava")

    def test_a_newer_one_is_used_at_once(self):
        old = tables.TABLES.table(tables.TAX)
        new = {**BUNDLED, "updated": "2027-06-01", "data": {**table(), "fixa": {**table()["fixa"], "fii": [{"desde": "2005-01-01", "aliquota": 17}]}}}
        others = [name for name in tables.TITLES if name != tables.TAX]  # as outras chegam como estão
        site = ServidorFalso({"/investment-tax.json": (200, new), **{f"/{name}.json": (200, tables.TABLES.table(name)) for name in others}})

        def restore():
            site.fechar()
            tables.TABLES._tables[tables.TAX] = old
            tax.use_table(old["data"])
            for name in tables.TITLES:
                os.remove(os.path.join(tables.TABLES.saved, f"{name}.json"))
        self.addCleanup(restore)
        with mock.patch.object(tables.TABLES, "base", site.url), mock.patch.object(tables.TABLES, "clock", lambda: 1811851200):  # 01/06/2027
            got = tables.refresh_now()
        self.assertEqual((got["changed"], got["failed"], got["tables"][0]["conferida"]), (["Imposto dos investimentos"], 0, "2027-06-01"))
        self.assertEqual(tax.tax_bands({"tipo": "fii"}), [[None, 17]])


if __name__ == "__main__":
    unittest.main()
