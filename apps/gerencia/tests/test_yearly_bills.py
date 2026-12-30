"""Quanto guardar por mês para as contas do ano (yearly_bills.py) e as ferramentas do CorrerIA. Contas e números inventados."""
import json
import unittest
from datetime import date

from tests.base import import_server
S = import_server()
from services import yearly_bills as C  # noqa: E402
from ai import tools_gerencia as F  # noqa: E402
from assistant import definitions_gerencia as definitions  # noqa: E402

TODAY = date(2026, 11, 2)


def recurring(id, desc, value, day, start, each=12, **more):
    return dict({"id": id, "tipo": "despesa", "descricao": desc, "valor": value, "dia": day, "inicio": start, "fim": None, "categoria": "", "conta": "",
                 "cartao": False}, **({"freq": "anual"} if each == 12 else {"freq": "meses", "cada": each} if each > 1 else {}), **more)


IPVA, IPTU = recurring("r-ipva", "IPVA", 1800, 20, "2026-01"), recurring("r-iptu", "IPTU", 960, 10, "2026-02")
INSURANCE, CLUB = recurring("r-seg", "Seguro do carro", 1200, 25, "2025-11"), recurring("r-clube", "Taxa do clube", 300, 15, "2026-10", 3)
THIRTEENTH = recurring("r-13", "13º salário", 3000, 20, "2026-12", tipo="receita", descontos=[{"id": "x", "descricao": "INSS", "modo": "pct", "valor": 10, "base": ""}])
SAFE_BOX = {"id": "i-cofre", "nome": "Poupança da casa", "tipo": "outro", "valor": 1500, "indexador": "nenhum", "data_valor": "2026-11-02"}


def home(*recurrings, entry_list=(), invs=(SAFE_BOX,), **settings):
    d = S.empty()
    d.update(lancamentos=list(entry_list), recorrencias=[dict(x) for x in recurrings], investimentos=[dict(x) for x in invs])
    d["ajustes"].update(settings)
    return d


def paid(fx, comp, **more):
    return dict({"id": "l-" + fx["id"], "tipo": fx["tipo"], "descricao": fx["descricao"], "valor": fx["valor"], "data": f"{comp}-10", "pago": True,
                 "recorrencia": fx["id"], "competencia": comp}, **more)


class Accounts(unittest.TestCase):
    def test_so_o_que_nao_vence_todo_mes(self):
        self.assertIsNone(C.summary(home(), TODAY))
        outside = [recurring("r-net", "Internet", 100, 5, "2026-01", 1), recurring("r-ap", "Aporte", 500, 5, "2026-01", aporte=True), recurring("r-v", "Plano", 90, 5, "2026-01", vinculo="r-sal"),
                recurring("r-fim", "Curso", 700, 5, "2025-03", fim="2026-03"), recurring("r-zero", "Taxa", 0, 5, "2026-03"), recurring("r-sem", "Sem mês", 10, 5, None)]
        self.assertIsNone(C.summary(home(*outside), TODAY))
        self.assertIsNone(C.summary(home(THIRTEENTH, ano_conta=["r-13"]), TODAY), "só com o que entra não há conta")

    def test_quanto_por_mes_e_a_ordem(self):
        r = C.summary(home(IPVA, IPTU, INSURANCE, CLUB), TODAY)
        self.assertEqual((r["mes"], r["ano"], r["entra"], r["inv"], r["falta_mes"]), (430, 5160, 0, None, 430))
        self.assertEqual([(x["descricao"], x["data"], x["id"]) for x in r["itens"]],
                         [("Seguro do carro", "2026-11-25", "v:r-seg:2026-11"), ("Taxa do clube", "2027-01-15", "v:r-clube:2027-01"),
                          ("IPVA", "2027-01-20", "v:r-ipva:2027-01"), ("IPTU", "2027-02-10", "v:r-iptu:2027-02")])
        self.assertNotIn("falta", r["itens"][0], "sem onde guardar, não há o que comparar")

    def test_o_guardado_cobre_na_ordem_das_datas(self):
        r = C.summary(home(IPVA, IPTU, INSURANCE, CLUB, ano_inv="i-cofre"), TODAY)
        self.assertEqual((r["guardado"], r["guarda"], [x["falta"] for x in r["itens"]]), (1500, 0, [0, 0, 1800, 960]))

    def test_o_13_ajuda_pelo_que_cai_na_conta(self):
        r = C.summary(home(IPVA, IPTU, INSURANCE, CLUB, THIRTEENTH, ano_inv="i-cofre", ano_conta=["r-13", "r-sumiu"]), TODAY)
        self.assertEqual((r["mes"], r["entra"]), (205, 2700), "o líquido: 3.000 menos os 10%")
        self.assertEqual([(x["descricao"], x.get("falta")) for x in r["itens"]],
                         [("Seguro do carro", 0), ("13º salário", None), ("Taxa do clube", 0), ("IPVA", 0), ("IPTU", 60)])
        r = C.summary(home(IPVA, THIRTEENTH, ano_conta=["r-13"]), TODAY)
        self.assertEqual((r["mes"], r["falta_mes"]), (0, 0), "a entrada cobre tudo")

    def test_o_que_ja_foi_pago_ou_pulado_vai_para_a_proxima(self):
        r = C.summary(home(INSURANCE, entry_list=[paid(INSURANCE, "2026-11")]), TODAY)
        self.assertEqual(r["itens"][0]["data"], "2027-11-25")
        r = C.summary(home(INSURANCE, entry_list=[paid(INSURANCE, "2026-11", pago=False, pulado=True)]), TODAY)
        self.assertEqual(r["itens"][0]["data"], "2027-11-25")
        r = C.summary(home(INSURANCE, entry_list=[paid(INSURANCE, "2026-11", pago=False, valor=1350)]), TODAY)
        self.assertEqual([(x["id"], x["data"], x["valor"]) for x in r["itens"]], [("l-r-seg", "2026-11-10", 1350)], "o valor deste ano")

    def test_os_aportes_para_o_mesmo_lugar_contam(self):
        ap = recurring("r-ap", "Contas do ano", 100, 6, "2026-10", 1, aporte=True, investimento="i-cofre")
        r = C.summary(home(IPVA, ap, dict(ap, id="r-outro", investimento="i-x"), dict(ap, id="r-velho", fim="2026-10"), ano_inv="i-cofre"), TODAY)
        self.assertEqual((r["mes"], r["guarda"], r["falta_mes"]), (150, 100, 50))
        self.assertEqual(C.summary(home(IPVA, dict(ap, valor=149.5), ano_inv="i-cofre"), TODAY)["falta_mes"], 1, "em reais inteiros, para cima")

    def test_o_investimento_de_outra_pessoa_ou_apagado_nao_vale(self):
        for invs, which in (((dict(SAFE_BOX, titular="terceiros"),), "i-cofre"), ((SAFE_BOX,), "i-sumiu")):
            self.assertIsNone(C.summary(home(IPVA, invs=invs, ano_inv=which), TODAY)["inv"])

    def test_os_ajustes_que_chegam_estragados(self):
        aj = {"ano_inv": 3, "ano_conta": "x"}
        C.clean_settings(aj)
        self.assertEqual(aj, {"ano_inv": "", "ano_conta": []})
        aj = {"ano_inv": "i" * 60, "ano_conta": ["a", "a", 4, "", "b" * 41] + [f"r{k}" for k in range(30)]}
        C.clean_settings(aj)
        self.assertEqual((len(aj["ano_inv"]), aj["ano_conta"][:2], len(aj["ano_conta"])), (40, ["a", "r0"], C.INPUTS_MAX))
        self.assertEqual(S.normalize({"ajustes": {"ano_conta": ["r-13"], "ano_inv": "i-cofre"}})["ajustes"]["ano_conta"], ["r-13"])


class Tools(unittest.TestCase):
    def asks(self, name, d, **a):
        return F.call_fn(name, a, d, TODAY)

    def test_ler(self):
        t, changed = self.asks("contas_do_ano", home(IPVA, INSURANCE, THIRTEENTH, ano_inv="i-cofre", ano_conta=["r-13"]))
        r = json.loads(t)
        self.assertFalse(changed)
        self.assertEqual((r["guardar_por_mes"], r["contas_por_ano"], r["onde_guarda"]["guardado"]), (25, 3000, 1500))
        self.assertEqual([(x["descricao"], x["repete"], x.get("falta"), x.get("entra")) for x in r["proximas"]],
                         [("Seguro do carro", "todo ano", 0, None), ("13º salário", "todo ano", None, True), ("IPVA", "todo ano", 0, None)])
        self.assertEqual([(x["fixo"], x["conta"]) for x in r["entradas_que_podem_ajudar"]], [("r-13", True)])
        r = json.loads(self.asks("contas_do_ano", home(IPVA))[0])
        self.assertEqual((r["onde_guarda"], "falta" in r["proximas"][0]), ("não escolhido", False))
        self.assertIn("Nenhuma conta", self.asks("contas_do_ano", home())[0])

    def test_ajustar(self):
        d = home(IPVA, THIRTEENTH)
        t, changed = self.asks("guardar_contas_do_ano", d, investimento="i-cofre")
        self.assertTrue(changed)
        self.assertRegex(t, r"^Guardado\. Para as contas do ano, R\$.150,00 por mês\. Em Poupança da casa já há R\$.1\.500,00\.$")
        self.asks("guardar_contas_do_ano", d, entradas=["13º salário", "r-13"])
        self.assertEqual((d["ajustes"]["ano_inv"], d["ajustes"]["ano_conta"]), ("i-cofre", ["r-13"]))
        self.asks("guardar_contas_do_ano", d, investimento="nenhum", entradas=[])
        self.assertEqual((d["ajustes"]["ano_inv"], d["ajustes"]["ano_conta"]), ("", []))
        self.assertIn("Falta cadastrar", self.asks("guardar_contas_do_ano", home(THIRTEENTH), entradas=["r-13"])[0])

    def test_o_que_a_ferramenta_recusa(self):
        d = home(IPVA, invs=(dict(SAFE_BOX, titular="terceiros"),))
        for a, msg in (({}, "Diga o investimento"), ({"investimento": "i-x"}, "não encontrado"), ({"investimento": "i-cofre"}, "é de outra pessoa"),
                       ({"entradas": ["r-ipva"]}, "IPVA não é um recebimento"), ({"entradas": ["r-x"]}, "Fixo não encontrado")):
            with self.assertRaises(definitions.ToolError) as e:
                self.asks("guardar_contas_do_ano", d, **a)
            self.assertIn(msg, str(e.exception))


if __name__ == "__main__":
    unittest.main()
