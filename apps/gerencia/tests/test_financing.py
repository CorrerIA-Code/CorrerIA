"""O financiamento, as contas (financing.py). Valores inventados; as tabelas conferidas com a fórmula."""
import json
import unittest
from datetime import date

from tests.base import import_server
S = import_server()
from services import calc  # noqa: E402
from ai import chat  # noqa: E402
from ai import tools_gerencia as T  # noqa: E402
from services import financing as F  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

TODAY = date(2026, 6, 20)


def fin(**x):
    return F.clear([{"id": "fi-1", "nome": "Carro", "tipo": "carro", "valor": 48000, "juros": 1.5, "juros_em": "mes", "vezes": 48, "primeira": "2026-01-10", **x}])[0]


def home(**x):
    return fin(**{"nome": "Casa", "tipo": "casa", "valor": 240000, "juros": 10.5, "juros_em": "ano", "vezes": 240, "sac": True, **x})


class TheTable(unittest.TestCase):
    def test_as_iguais(self):
        before, ps = F.installments(fin())
        self.assertEqual((before, len(ps)), (0, 48))
        self.assertEqual({p["valor"] for p in ps[:-1]}, {1410.0}, "48.000 a 1,5% ao mês em 48 vezes")
        self.assertAlmostEqual(ps[-1]["valor"], 1410, delta=0.5, msg="os centavos caem na última")
        self.assertEqual((ps[0]["juros"], ps[0]["saldo"], ps[1]["saldo"]), (720.0, 48000, 47310.0))
        self.assertEqual((ps[0]["data"], ps[1]["data"], ps[-1]["data"]), ("2026-01-10", "2026-02-10", "2029-12-10"))
        self.assertAlmostEqual(sum(p["valor"] - p["juros"] for p in ps), 48000, places=2)

    def test_as_que_diminuem(self):
        _, ps = F.installments(home())
        i = 1.105 ** (1 / 12) - 1
        self.assertEqual((len(ps), ps[0]["valor"]), (240, round(1000 + 240000 * i, 2)))
        self.assertAlmostEqual(ps[0]["valor"] - ps[1]["valor"], 1000 * i, delta=0.011)
        self.assertAlmostEqual(sum(p["valor"] - p["juros"] for p in ps), 240000, places=2)

    def test_sem_juros_e_o_dia_31(self):
        _, ps = F.installments(fin(valor=1000, juros=0, vezes=3, primeira="2026-01-31"))
        self.assertEqual([(p["data"], p["valor"]) for p in ps], [("2026-01-31", 333.33), ("2026-02-28", 333.33), ("2026-03-31", 333.34)])

    def test_o_que_falta_hoje(self):
        r = F.summary(fin(), TODAY)
        self.assertEqual((r["pagas"], r["faltam"], r["proxima"], r["fim"]), (6, 42, {"data": "2026-07-10", "valor": 1410.0}, "2029-12-10"))
        self.assertAlmostEqual(r["falta"], 1410 * (1 - 1.015 ** -42) / 0.015, delta=0.5)
        self.assertAlmostEqual(r["soma"] - r["juros"], r["falta"], places=2)
        self.assertEqual(F.summary(fin(), date(2026, 7, 10))["faltam"], 42, "a que vence hoje ainda se paga")
        self.assertEqual(F.summary(fin(), date(2030, 1, 1)), {"falta": 0.0, "faltam": 0, "pagas": 48, "soma": 0.0, "juros": 0.0, "proxima": None, "fim": "", "resta": []})

    def test_o_que_o_banco_disse(self):
        """A correção pela TR ou uma antecipação de antes: a conta parte do que o banco mostrou."""
        r = F.summary(home(banco={"valor": 231500, "faltam": 228, "data": "2026-06-15"}, extras=[{"id": "a", "data": "2026-05-02", "valor": 9000, "corta": "parcelas"}]), TODAY)
        self.assertEqual((r["falta"], r["faltam"], r["pagas"], r["proxima"]["data"]), (231500, 228, 6, "2026-07-10"), "a antecipação de antes já está no número do banco")
        # acertou pelo banco hoje e quer saber se vale antecipar: a simulação conta
        of_today = F.simulate({"ajustes": {"financia": True}, "indices": {"cdi": 10}, "investimentos": []}, home(banco={"valor": 231500, "faltam": 228, "data": TODAY.isoformat()}), 20000, "parcelas", TODAY)
        self.assertGreater(of_today["menos"], 0)
        self.assertGreater(of_today["economia"], 1000)
        after = home(banco={"valor": 231500, "faltam": 228, "data": "2026-06-15"}, extras=[{"id": "a", "data": "2026-06-18", "valor": 9000, "corta": "valor"}])
        self.assertEqual((F.summary(after, TODAY)["falta"], F.summary(after, TODAY)["faltam"]), (222500, 228))


class Prepay(unittest.TestCase):
    D = {"indices": {"cdi": 10.0}, "ajustes": {}, "investimentos": []}

    def test_corta_parcelas(self):
        r = F.simulate(self.D, fin(), 5000, "parcelas", TODAY)
        with_ = F.summary(fin(extras=[{"id": "x", "data": "2026-06-20", "valor": 5000, "corta": "parcelas"}]), TODAY)
        self.assertEqual((r["menos"], with_["faltam"], r["quita"], r["de"], r["para"]), (6, 36, False, 1410.0, 1410.0))
        self.assertAlmostEqual(r["economia"], F.summary(fin(), TODAY)["soma"] - with_["soma"] - 5000, places=2)
        self.assertEqual(r["melhor"], "antecipar", "1,5% ao mês é mais que o CDI")
        self.assertGreater(r["economia"], r["renderia"] * 1.5)

    def test_baixa_a_parcela(self):
        r = F.simulate(self.D, fin(), 5000, "valor", TODAY)
        self.assertEqual(r["menos"], 0)
        self.assertLess(r["para"], 1410 - 150)
        self.assertGreater(F.simulate(self.D, fin(), 5000, "parcelas", TODAY)["economia"], r["economia"], "cortar as parcelas economiza mais")

    def test_investir_rende_mais(self):
        r = F.simulate(self.D, home(juros=5), 5000, "parcelas", TODAY)
        self.assertEqual(r["melhor"], "investir")
        self.assertGreater(r["renderia"], r["economia"])

    def test_quase_na_mesma(self):
        """Os juros do contrato iguais ao rendimento já sem o imposto."""
        r = F.simulate({"indices": {}, "ajustes": {}, "investimentos": [{"id": "i", "tipo": "lci", "indexador": "pre", "taxa": 10.5, "valor": 9000, "liquidez": "diaria", "data_valor": "2026-06-20"}]},
                      home(), 5000, "parcelas", TODAY)
        self.assertEqual(r["melhor"], "tanto_faz")

    def test_quitar(self):
        f = F.summary(fin(), TODAY)
        r = F.simulate(self.D, fin(), 90000, "parcelas", TODAY)
        self.assertEqual((r["valor"], r["quita"], r["menos"], r["para"]), (f["falta"], True, 42, 0.0))
        self.assertAlmostEqual(r["economia"], f["juros"], delta=0.02)
        self.assertIsNone(F.simulate(self.D, fin(), 5000, "parcelas", date(2030, 1, 1)))
        self.assertIsNone(F.simulate(self.D, fin(), 0, "parcelas", TODAY))

    def test_depois_de_cortar_baixar_a_parcela(self):
        """As duas em seguida: a segunda conta as parcelas que sobraram da primeira."""
        f = fin(extras=[{"id": "a", "data": "2026-06-11", "valor": 5000, "corta": "parcelas"}, {"id": "b", "data": "2026-06-12", "valor": 5000, "corta": "valor"}])
        r = F.summary(f, TODAY)
        self.assertEqual(r["faltam"], 36)
        self.assertLess(r["proxima"]["valor"], 1300)
        self.assertEqual(F.summary(fin(extras=[{"id": "a", "data": "2026-06-11", "valor": 99000}]), TODAY)["faltam"], 0, "a que quita")


class Stash(unittest.TestCase):
    def test_o_que_nao_serve_sai(self):
        bom = {"id": "a", "nome": " Casa  da praia ", "valor": "1000", "juros": 1, "vezes": 10, "primeira": "2026-01-10"}
        bad = [dict(bom, **x) for x in ({"id": ""}, {"nome": " "}, {"valor": 0}, {"juros": -1}, {"juros": 101}, {"vezes": 0}, {"vezes": 601}, {"primeira": "ontem"})]
        self.assertEqual(F.clear([bom, *bad]), [{"id": "a", "nome": "Casa da praia", "tipo": "outro", "valor": 1000.0, "juros": 1.0, "juros_em": "ano", "vezes": 10,
                                                    "primeira": "2026-01-10", "sac": False, "extras": []}])
        x = F.clear([dict(bom, extras=[{"data": "2026-02-01", "valor": 10}, {"data": "", "valor": 1}, 3, {"data": "2026-02-01", "valor": 0}], banco={"valor": 5, "faltam": 0, "data": "2026-02-01"})])[0]
        self.assertEqual((x["extras"], "banco" in x), ([{"id": "fx-0", "data": "2026-02-01", "valor": 10.0, "corta": "parcelas"}], False))

    def test_o_total(self):
        d = {"ajustes": {"financia": True}, "financiamentos": [fin(), home()]}
        self.assertAlmostEqual(F.missing_total(d, TODAY), F.summary(fin(), TODAY)["falta"] + F.summary(home(), TODAY)["falta"], places=2)
        self.assertEqual(F.missing_total(dict(d, ajustes={}), TODAY), 0)


class NoApp(unittest.TestCase):
    """O patrimônio, o relatório, o sensor, a Conversa e as ferramentas do CorrerIA."""

    def home(self, *fs, is_enabled=True):
        d = S.empty()
        d["ajustes"]["financia"] = is_enabled
        d["investimentos"] = [{"id": "i-1", "nome": "CDB do Azul", "tipo": "cdb", "banco": "", "indexador": "cdi_pct", "taxa": 100, "valor": 60000, "liquidez": "diaria", "data_valor": "2026-06-20", "titular": "meu"}]
        d["financiamentos"] = json.loads(json.dumps(fs))
        return d

    def uses(self, d, tool, **a):
        t, changed = T.call_fn(tool, a, d, TODAY)
        return t if changed else json.loads(t)

    def deny(self, d, tool, says, **a):
        with self.assertRaisesRegex(definitions.ToolError, says):
            T.call_fn(tool, a, d, TODAY)

    def test_o_patrimonio_e_a_conversa(self):
        d, missing = self.home(fin()), F.summary(fin(), TODAY)["falta"]
        p = calc.wealth(d, TODAY)
        self.assertEqual((p["patrimonio"], p["falta_pagar"]), (round(60000 - missing, 2), missing))
        self.assertEqual(calc.wealth(self.home(fin(), is_enabled=False), TODAY)["patrimonio"], 60000)
        r = json.loads(T.call_fn("investimentos", {}, d, TODAY)[0])["patrimonio"]
        self.assertEqual(r["falta_dos_financiamentos"], missing)
        t = chat.summary(d, TODAY)
        self.assertIn(f"Carro | {calc.fmt_brl(missing)} | 42 | R$ 1.410,00 em 2026-07-10 | 2029-12-10 | ", t)
        self.assertIn("- o que falta dos financiamentos", t)
        self.assertIn("Carro | R$ 0,00 | 0 | tudo pago", chat.summary(d, date(2030, 1, 1)))
        self.assertNotIn("Financiamentos", chat.summary(self.home(fin(), is_enabled=False), TODAY))

    def test_o_relatorio(self):
        r = dict(S.report_data(self.home(fin()))["resumo"])
        self.assertAlmostEqual(r["Patrimônio"], r["Investido"] - r["Falta pagar"], places=2)
        self.assertNotIn("Falta pagar", dict(S.report_data(self.home(fin(), is_enabled=False))["resumo"]))

    def test_ao_gravar(self):
        d = S.normalize(dict(self.home(fin(), {"id": "x"}), ajustes={"financia": "sim"}))
        self.assertEqual((len(d["financiamentos"]), d["ajustes"]["financia"]), (1, False))
        self.assertIs(S.features(d)["financiamentos"], False)
        many = [fin(id=f"f{k}", nome=f"Empréstimo {k}") for k in range(60)]
        self.assertEqual([f["id"] for f in S.normalize(self.home(*many))["financiamentos"]], [f["id"] for f in many], "o 21º aparecia criado e sumia ao gravar")
        self.assertNotIn("financiamentos", [f["nome"] for f in definitions.item_list(S.features(d))])

    def test_as_de_ler(self):
        d = self.home(fin(), home(id="fi-2"))
        r = self.uses(d, "financiamentos")["financiamentos"]
        self.assertEqual([(x["nome"], x["parcelas_que_faltam"], x["parcelas"]) for x in r], [("Carro", 42, "iguais"), ("Casa", 234, "vão diminuindo")])
        x = self.uses(d, "financiamentos", financiamento="carro", antecipar=5000)["financiamentos"][0]["antecipar"]
        self.assertEqual((x["parcelas_a_menos"], x["vale_mais"], x["quita"]), (6, "antecipar", False))
        self.assertLess(self.uses(d, "financiamentos", financiamento="fi-1", antecipar=5000, corta="valor")["financiamentos"][0]["antecipar"]["parcela_para"], 1300)
        self.deny(d, "financiamentos", "Diga qual financiamento. Os daqui: Carro, Casa", antecipar=5000)
        self.deny(d, "financiamentos", "Não achei o financiamento barco", financiamento="barco")
        self.assertEqual(self.uses(self.home(fin(vezes=2)), "financiamentos", antecipar=100)["financiamentos"][0]["antecipar"], "Já está tudo pago.")
        self.deny(self.home(is_enabled=False), "financiamentos", "desligados")
        self.deny(self.home(is_enabled=False), "mudar_financiamento", "desligados", acao="novo")
        self.deny(self.home(), "mudar_financiamento", "Nenhum cadastrado", acao="apagar")

    def test_as_de_mudar(self):
        d = self.home()
        t = self.uses(d, "mudar_financiamento", acao="novo", nome="Carro", tipo="carro", valor=48000, juros=1.5, juros_em="mes", parcelas=48, primeira_parcela="10/01/2026")
        self.assertEqual(t, f"Carro: faltam {calc.fmt_brl(F.summary(fin(), TODAY)['falta'])}, em 42 parcelas.")
        f = d["financiamentos"][0]
        self.assertEqual({k: v for k, v in f.items() if k != "id"}, {k: v for k, v in fin().items() if k != "id"})
        self.assertIn("em 36 parcelas", self.uses(d, "mudar_financiamento", acao="antecipei", valor=5000))
        self.deny(d, "mudar_financiamento", "É mais do que falta", acao="antecipei", valor=99000)
        self.deny(d, "mudar_financiamento", "depois de hoje", acao="antecipei", valor=10, data="2026-12-01")
        self.deny(d, "mudar_financiamento", "Não achei essa antecipação", acao="tirar_antecipacao", antecipacao="zz")
        self.assertIn("em 42 parcelas", self.uses(d, "mudar_financiamento", acao="tirar_antecipacao", antecipacao=f["extras"][0]["id"]))
        self.deny(d, "mudar_financiamento", "quantas parcelas faltam", acao="banco", valor=40000)
        self.assertEqual(self.uses(d, "mudar_financiamento", acao="banco", financiamento="Carro", valor=43000, parcelas=41), "Carro: faltam R$ 43.000,00, em 41 parcelas.")
        self.assertIn("pelo_banco", self.uses(d, "financiamentos")["financiamentos"][0])
        self.deny(d, "mudar_financiamento", "Diga o que muda", acao="editar")
        self.deny(d, "mudar_financiamento", "Falta algum dado", acao="editar", parcelas=900)
        self.deny(d, "mudar_financiamento", "Falta algum dado", acao="novo", nome="Casa")
        self.deny(d, "mudar_financiamento", "acao:", acao="pagar")
        self.uses(d, "mudar_financiamento", acao="editar", nome="Carro novo", diminuem=True)
        self.assertEqual((f["nome"], f["sac"], f["banco"]["faltam"]), ("Carro novo", True, 41))
        self.assertIn("tudo pago", self.uses(self.home(fin()), "mudar_financiamento", acao="antecipei", valor=F.summary(fin(), TODAY)["falta"]))
        self.assertEqual(self.uses(d, "mudar_financiamento", acao="apagar"), "Financiamento apagado: Carro novo.")
        self.assertEqual(d["financiamentos"], [])


if __name__ == "__main__":
    unittest.main()
